sap.ui.define([
  "sap/ui/model/odata/v2/ODataModel",
  "sap/base/Log",
  "./Config"
], function (ODataModel, Log, Config) {
  "use strict";

  // ============================================================================================
  // Tüm-satır yükleyici (ilk tüketici TS'i B4.5 §2.3). kardeş uygulama ODataLoader.readAll deseninden türetilmiştir:
  //   ilk sayfa $inlinecount=allpages ile → toplam bilinir → kalan sayfalar PARALEL işçilerle $skip → sayı doğrulama →
  //   eksik varsa SIRALI yedek; sayı tavanı aşarsa yükleme BAŞLAMADAN reddedilir.
  // Taban ilk tüketici TS'i B4.5 §2.3; farklar: $select YOK (sanal kolonlar da dönsün) · ayrı GEÇİCİ model (ana modelin varlık önbelleği şişmesin) ·
  //   $orderby anahtar (sayfa kayması/tekrar olmasın) · iptal (loadToken) · ilerleme geri çağrısı.
  //
  // ⛔ FE-48: geçici model ana modelin istemci parametrelerini (sap-client) AÇIKÇA devralır — manifest dışı model bunu
  //   kendiliğinden taşımaz (TablePersonalizer._mainModelClientParams ile aynı desen).
  // UI5 1.120.23: ODataModel yanıtı önbelleğe DERİN KOPYA olarak alır (ODataModel.js `merge({}, oResultData)`), success'e
  //   ORİJİNAL nesne gider ⇒ `__metadata` success nesnesinden yerinde atılabilir. Önbellek kopyası model destroy()'una kadar yaşar.
  //
  // oku(o) → Promise<{ satirlar: [...], sayi }> | reject({ kod, ... })
  //   kod: "TAVAN" (sayi > maxRows; {sayi}) · "IPTAL" · "SAYI" (eksik/fazla satır) · "KESIM" (sunucu sessiz kesti) · "HATA" ({hata})
  // SESSİZ KESİM (canlı DEV pilot ölçümü 14.11.2026): $top verilmeyen istekte sunucu 100 satırda keser ve `__next`
  //   ($skiptoken) döndürür. Her istek AÇIK $top/$skip taşır; yanıtta `__next` VAR ve dönen satır sayısı istenenden azsa
  //   sunucu kesmiştir ⇒ "KESIM" ile reddedilir (eksik satırla toplam gösterilmez; sıralı yedek ile 100'er satır sürünmez).
  //   Seçilen sayfa boyunda (Config.YUKLE_SAYFA) sunucunun ayrıca kesip kesmediği ÖLÇÜLMEDİ (DOĞRULANMADI) — kesim
  //   olursa bu denetim yakalar.
  //   o: { anaModel, yol:"/<EntitySet>", suzgec: sap.ui.model.Filter|null, siralama:"A,B",
  //        maxRows, sayfa?, paralel?, ilerleme?: fn(alinan, toplam), iptalMi?: fn() → boolean }
  // ============================================================================================

  var LOG_BILESEN = "com.example.sd.reuse.TumSatir";

  function istemciParametreleri(oAnaModel) {
    var aParams = (oAnaModel && Array.isArray(oAnaModel.aUrlParams)) ? oAnaModel.aUrlParams : [];
    var aFlat = [];
    aParams.forEach(function (s) {
      String(s || "").split("&").forEach(function (p) { if (p) { aFlat.push(p); } });
    });
    return aFlat.filter(function (s) { return !/^sap-statistics=/i.test(s); });
  }

  function geciciModel(oAnaModel) {
    var aClient = istemciParametreleri(oAnaModel);
    var sUrl = oAnaModel.sServiceUrl + (aClient.length ? ("?" + aClient.join("&")) : "");
    var oMeta = (oAnaModel.mMetadataUrlParams && typeof oAnaModel.mMetadataUrlParams === "object")
      ? oAnaModel.mMetadataUrlParams : undefined;
    return new ODataModel(sUrl, { useBatch: false, defaultCountMode: "Inline", metadataUrlParams: oMeta });
  }

  function sayfaOku(oModel, sYol, oFiltre, mParam) {
    return new Promise(function (resolve, reject) {
      oModel.read(sYol, {
        filters: oFiltre ? [oFiltre] : [],
        urlParameters: mParam,
        success: function (oData) { resolve(oData || {}); },
        error: function (oErr) { reject({ kod: "HATA", hata: oErr }); }
      });
    });
  }

  function temizle(aRows) {
    for (var i = 0; i < aRows.length; i++) { delete aRows[i].__metadata; }
    return aRows;
  }

  // Sunucu sessiz kesimi: `__next` var ve istenen aralıktan az satır döndü.
  function kesildiMi(d, iSkip, iSayfa, iToplam) {
    var iIstenen = Math.min(iSayfa, iToplam - iSkip);
    return !!d.__next && (d.results || []).length < iIstenen;
  }

  function oku(o) {
    var iSayfa = o.sayfa || Config.YUKLE_SAYFA, iParalel = o.paralel || Config.YUKLE_PARALEL;
    var oModel = geciciModel(o.anaModel);
    var bBitti = false, iBeklenenToplam = null;

    function bitir() {
      if (!bBitti) { bBitti = true; try { oModel.destroy(); } catch (e) { Log.warning("Geçici model kapatılamadı.", String(e), LOG_BILESEN); } }
    }
    function iptal() { return typeof o.iptalMi === "function" && o.iptalMi() === true; }
    function kontrol() { return iptal() ? Promise.reject({ kod: "IPTAL" }) : Promise.resolve(); }
    function parametre(iSkip, bSayi) {
      var m = { "$top": iSayfa, "$skip": iSkip };
      if (bSayi) { m["$inlinecount"] = "allpages"; }
      if (o.siralama) { m["$orderby"] = o.siralama; }
      return m;
    }
    function ilerle(n, t) { if (typeof o.ilerleme === "function") { o.ilerleme(n, t); } }

    var oSonuc = sayfaOku(oModel, o.yol, o.suzgec, parametre(0, true)).then(function (d0) {
      if (iptal()) { return Promise.reject({ kod: "IPTAL" }); }
      var aIlk = temizle(d0.results || []);
      var iToplam = parseInt(d0.__count, 10);
      if (isNaN(iToplam)) { return Promise.reject({ kod: "SAYI", neden: "sayi-yok" }); }
      iBeklenenToplam = iToplam;
      if (o.maxRows !== undefined && o.maxRows !== null && iToplam > o.maxRows) {
        return Promise.reject({ kod: "TAVAN", sayi: iToplam });
      }
      if (kesildiMi(d0, 0, iSayfa, iToplam)) { return Promise.reject({ kod: "KESIM", sayfa: 0, alinan: aIlk.length }); }
      ilerle(aIlk.length, iToplam);

      // Sıralı devam: skip = ALINAN satır sayısı (sunucu $top'tan küçük sayfa verebilir; sabit adım satır atlatır).
      function sirali(aAcc) {
        if (aAcc.length >= iToplam) { return Promise.resolve(aAcc); }
        return kontrol().then(function () {
          return sayfaOku(oModel, o.yol, o.suzgec, parametre(aAcc.length, false));
        }).then(function (d) {
          if (kesildiMi(d, aAcc.length, iSayfa, iToplam)) { return Promise.reject({ kod: "KESIM", sayfa: aAcc.length, alinan: (d.results || []).length }); }
          var r = temizle(d.results || []);
          if (!r.length) { return aAcc; }                       // boş sayfa: bitir, sayı doğrulaması aşağıda
          aAcc = aAcc.concat(r);
          ilerle(aAcc.length, iToplam);
          return sirali(aAcc);
        });
      }

      if (iToplam <= aIlk.length) { return aIlk; }
      if (aIlk.length < iSayfa) { return sirali(aIlk); }       // ilk sayfa kısa: sunucu sınırı — paralel $skip satır atlatır

      var aSkip = [];
      for (var s = iSayfa; s < iToplam; s += iSayfa) { aSkip.push(s); }
      var aParca = new Array(aSkip.length), iSonraki = 0, iAlinan = aIlk.length;
      function isci() {
        if (iSonraki >= aSkip.length) { return Promise.resolve(); }
        var idx = iSonraki++;
        return kontrol().then(function () {
          return sayfaOku(oModel, o.yol, o.suzgec, parametre(aSkip[idx], false));
        }).then(function (d) {
          if (kesildiMi(d, aSkip[idx], iSayfa, iToplam)) { return Promise.reject({ kod: "KESIM", sayfa: aSkip[idx], alinan: (d.results || []).length }); }
          aParca[idx] = temizle(d.results || []);
          iAlinan += aParca[idx].length;
          ilerle(iAlinan, iToplam);
          return isci();
        });
      }
      var aIsciler = [];
      for (var w = 0; w < Math.min(iParalel, aSkip.length); w++) { aIsciler.push(isci()); }
      return Promise.all(aIsciler).then(function () {
        var aAcc = aIlk;
        for (var k = 0; k < aParca.length; k++) {
          var iBeklenen = Math.min(iSayfa, iToplam - aSkip[k]);
          aAcc = aAcc.concat(aParca[k]);
          if (aParca[k].length !== iBeklenen) { return sirali(aAcc); }   // kısa sayfa: kalanı atma, bu noktadan sıralı oku
        }
        return aAcc;
      });
    }).then(function (aSatir) {
      // sayı doğrulaması (TS §2.3-d): eksik / fazla satırla toplam GÖSTERİLMEZ (çağıran bir kez yeniden dener)
      if (aSatir.length !== iBeklenenToplam) {
        return Promise.reject({ kod: "SAYI", neden: "sayi-uyusmuyor", beklenen: iBeklenenToplam, alinan: aSatir.length });
      }
      return aSatir;
    });

    return oSonuc.then(function (aSatir) {
      bitir();
      return { satirlar: aSatir, sayi: aSatir.length };
    }, function (e) {
      bitir();
      return Promise.reject(e && e.kod ? e : { kod: "HATA", hata: e });
    });
  }

  return { oku: oku };
});
