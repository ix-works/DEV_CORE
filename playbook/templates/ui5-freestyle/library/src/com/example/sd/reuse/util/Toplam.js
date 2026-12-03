sap.ui.define([], function () {
  "use strict";

  // ============================================================================================
  // Toplam / ara toplam motoru (FS KR-018…KR-021, ilk tüketici TS'i B4.5 §2.2, §2.4, §2.5; kütüphane TS §5.8). İki ek özellik:
  //   · BİRİMSİZ aile (`sum: "-"`): ölçünün birim kolonu yoktur (ör. adet / koli sayısı) — tek satırlık toplam, prop'a birim yazılmaz.
  //   · `birimsizAtla`: gerçek birimli ailede (miktar / ağırlık / tutar) birimi BOŞ satır toplama katılmaz — sunucu boş decimal'i "0.00"
  //     gönderir (FE-52); tutarı olmayan satır (para birimi boş) toplamda sahte "0,00" birim satırı üretmesin.
  // SAF modül: DOM'suz, UI5 bağımlılığı yok.
  //
  //  · dec.*        OData ondalığı DİZE gelir ("45600.00"); JS Number toplamı 15,3 hanede × 20.000 satırda 2^53'ü aşar ve ikili
  //                 kayan nokta hatası verir ⇒ değerler BigInt (ölçek 6) olarak toplanır, çıktı gözlenen ondalık hane sayısıyla yazılır.
  //  · karsilastirici(sTur)   sıralama karşılaştırıcısı (grid'in yerleşik JSON sıralamasına güvenilmez: dize sıralaması 1000 < 250 verir).
  //  · hesapla(aDetay, o)     süzülmüş + sıralanmış detay dizisi → gösterim dizisi (detay + ara toplam + genel toplam satırları).
  //
  // columnsMeta satırı: { key, path, type: "string"|"numeric"|"date"|"time", sum?: "<birim kolonu key'i>", ek?: ["<key>"…] }.
  //   ek: kolonun hücre binding'i başka alanları da okuyorsa (çok parçalı formatter) ara toplam satırı bunları grubun ilk satırından alır (`_ek`).
  //   `sum` olan kolon TOPLANAN ölçüdür; aynı `sum` değerini paylaşan ölçüler bir AİLE'dir (miktar / tutar / ağırlık).
  //
  // Toplam satırı nesnesi: { _rt: "SUB"|"GT", _lvl: 1|2 (SUB; 1 = dış, 2 = iç), _ilk: true (grubun ilk satırı),
  //   _sg: [key…] (Σ etiketi hücre yoluyla yazılacak kırılım kolonları), <ölçü + birim prop'ları>, <kırılım prop'ları> }.
  //   Detay satırında `_rt` yoktur; detay nesneleri PAYLAŞILIR (kopya yok, değiştirilmez).
  // ============================================================================================

  var OLCEK = 6;
  var CARPAN = BigInt("1000000");
  var SIFIR = BigInt(0);
  var BIRIMSIZ = "-";             // columnsMeta `sum` değeri: ölçünün birim kolonu yok

  // ── ondalık (dize) ──────────────────────────────────────────────────────────────────────────
  var RE_DEC = /^([+-])?(\d+)(?:\.(\d+))?$/;

  // "123.450" → BigInt (ölçek 6) | null (boş / ayrıştırılamadı). 6 haneden uzun kesir KESİLİR (OData ondalıkları ≤ 6 hanedir).
  function buyuk(v) {
    if (v === null || v === undefined || v === "") { return null; }
    var m = RE_DEC.exec(String(v).trim());
    if (!m) { return null; }
    var sKesir = (m[3] || "");
    sKesir = (sKesir + "000000").substring(0, OLCEK);
    var b = BigInt(m[2] + sKesir);
    return m[1] === "-" ? -b : b;
  }

  // Gözlenen ondalık hane sayısı ("1.50" → 2); ayrıştırılamazsa 0.
  function hane(v) {
    var m = RE_DEC.exec(String(v).trim());
    return m && m[3] ? Math.min(m[3].length, OLCEK) : 0;
  }

  // BigInt (ölçek 6) → "-1250.50" (iHane ondalık hane; iHane ≤ 6)
  function yaz(b, iHane) {
    var bNeg = b < SIFIR;
    var s = (bNeg ? -b : b).toString();
    while (s.length <= OLCEK) { s = "0" + s; }
    var sTam = s.substring(0, s.length - OLCEK);
    var sKesir = s.substring(s.length - OLCEK).substring(0, iHane);
    return (bNeg ? "-" : "") + sTam + (iHane > 0 ? "." + sKesir : "");
  }

  // Ondalık dizelerin karşılaştırması (-1/0/1); boş/ayrıştırılamayan en küçük sayılır.
  function ondalikKar(a, b) {
    var x = buyuk(a), y = buyuk(b);
    if (x === null || y === null) { return x === y ? 0 : (x === null ? -1 : 1); }
    return x === y ? 0 : (x < y ? -1 : 1);
  }

  // ── Edm.Time yardımcıları: JSON modunda ham değer {ms, __edmType} nesnesi ya da dize olabilir ──
  function zamanMs(v) {
    if (v && typeof v === "object" && typeof v.ms === "number") { return v.ms; }
    if (typeof v === "string") {
      var m = /^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$/.exec(v);
      if (m && v.length > 2) { return ((+m[1] || 0) * 3600 + (+m[2] || 0) * 60 + (+m[3] || 0)) * 1000; }
      m = /^(\d{1,2}):(\d{2})(?::(\d{2}))?$/.exec(v.trim());
      if (m) { return ((+m[1]) * 3600 + (+m[2]) * 60 + (+m[3] || 0)) * 1000; }
    }
    return null;
  }

  // ── karşılaştırıcı + grup anahtarı (kolon türüne göre) ────────────────────────────────────────
  var oCollator = null;
  function collator() {
    if (!oCollator) { oCollator = new Intl.Collator("tr"); }
    return oCollator;
  }

  function boslukMu(v) { return v === null || v === undefined || v === ""; }

  // Metin: Intl.Collator("tr"); eşit çıkarsa kod birimi karşılaştırması (aynı değerler komşu kalsın, aksi halde grup sınırı bölünür).
  function metinKar(a, b) {
    var sa = boslukMu(a) ? "" : String(a), sb = boslukMu(b) ? "" : String(b);
    var c = collator().compare(sa, sb);
    if (c !== 0) { return c; }
    return sa === sb ? 0 : (sa < sb ? -1 : 1);
  }

  function tarihZamani(v) {
    return (v instanceof Date && !isNaN(v.getTime())) ? v.getTime() : null;
  }

  function sayiKar(x, y) {
    if (x === null || y === null) { return x === y ? 0 : (x === null ? -1 : 1); }
    return x === y ? 0 : (x < y ? -1 : 1);
  }

  function karsilastirici(sTur) {
    if (sTur === "numeric") { return ondalikKar; }
    if (sTur === "date") { return function (a, b) { return sayiKar(tarihZamani(a), tarihZamani(b)); }; }
    if (sTur === "time") {
      return function (a, b) {
        var x = zamanMs(a), y = zamanMs(b);
        return (x !== null || y !== null) ? sayiKar(x, y) : metinKar(a, b);
      };
    }
    return metinKar;
  }

  // Grup sınırı anahtarı: aynı değer ⇔ aynı anahtar (sıralama karşılaştırıcısıyla tutarlı).
  function anahtar(v, sTur) {
    if (sTur === "numeric") { var b = buyuk(v); return b === null ? "" : b.toString(); }
    if (sTur === "date") { var t = tarihZamani(v); return t === null ? "" : String(t); }
    if (sTur === "time") { var z = zamanMs(v); return z === null ? (boslukMu(v) ? "" : String(v)) : String(z); }
    return boslukMu(v) ? "" : String(v);
  }

  // ── toplayıcı ───────────────────────────────────────────────────────────────────────────────
  // top = { aile: { <birimKey>: { <birim>: { t: {<olcuKey>: BigInt}, h: {<olcuKey>: gözlenen hane} } } } }
  function yeniTop() { return { aile: Object.create(null) }; }

  function ekle(oTop, oRow, mAile, bBirimsizAtla) {
    var sBirimKey, aOlcu, i, oB, sU, oE, mk, v, b, h;
    for (sBirimKey in mAile) {
      aOlcu = mAile[sBirimKey];
      oB = oTop.aile[sBirimKey] || (oTop.aile[sBirimKey] = Object.create(null));
      sU = (sBirimKey === BIRIMSIZ || boslukMu(oRow[sBirimKey])) ? "" : String(oRow[sBirimKey]);
      if (bBirimsizAtla && sBirimKey !== BIRIMSIZ && sU === "") { continue; }   // birimi boş satır (tutarsız satır, birimsiz ağırlık) toplama girmez
      oE = oB[sU] || (oB[sU] = { t: Object.create(null), h: Object.create(null) });
      for (i = 0; i < aOlcu.length; i++) {
        mk = aOlcu[i];
        v = oRow[mk];
        b = buyuk(v);
        if (b === null) { continue; }
        oE.t[mk] = (oE.t[mk] === undefined ? SIFIR : oE.t[mk]) + b;
        h = hane(v);
        if (!(oE.h[mk] >= h)) { oE.h[mk] = h; }
      }
    }
  }

  // KR-019: her aile birimlerini koduna göre artan (boş birim en başta) alt alta dizer; satır sayısı = en çok birimli aile.
  // Biten ailenin hücreleri sonraki satırlarda BOŞ (prop yok). Dönüş: satır nesneleri (>= 1).
  function yerlestir(oTop, mAile, sTur, iLvl) {
    var aUnitKeys = Object.keys(mAile);
    var mBirimler = {}, k = 1;
    aUnitKeys.forEach(function (sKey) {
      var a = Object.keys(oTop.aile[sKey] || {}).sort();
      mBirimler[sKey] = a;
      if (a.length > k) { k = a.length; }
    });
    var aRows = [];
    for (var i = 0; i < k; i++) {
      var o = { _rt: sTur };
      if (iLvl) { o._lvl = iLvl; }
      if (i === 0) { o._ilk = true; }
      aUnitKeys.forEach(function (sKey) {
        var sU = mBirimler[sKey][i];
        if (sU === undefined) { return; }
        var oE = oTop.aile[sKey][sU];
        if (sKey !== BIRIMSIZ) { o[sKey] = sU; }
        mAile[sKey].forEach(function (mk) {
          if (oE.t[mk] !== undefined) { o[mk] = yaz(oE.t[mk], oE.h[mk] || 0); }
        });
      });
      aRows.push(o);
    }
    return aRows;
  }

  function aileleri(aMeta) {
    var m = {};
    aMeta.forEach(function (c) {
      if (c.sum) { (m[c.sum] || (m[c.sum] = [])).push(c.key); }
    });
    return m;
  }

  // Σ etiketi yolu: yalnız düz metin kolonu (birim kolonu DEĞİL: birim hücresi formatter'a para birimi/ölçü birimi olarak girer)
  // doğrudan prop'a "Σ " + değer yazar; tipli (tarih/sayı/saat) ve birim kolonları hücre yoluyla (`_sg`) etiketlenir.
  function dogrudanEtiket(oMeta, mAile) {
    return oMeta.type === "string" && !mAile[oMeta.key];
  }

  // aDetay: süzülmüş + sıralanmış ham satırlar. o: { meta, seviyeler: [key…] (≤ 2), genel: boolean }
  // Dönüş: { satirlar, gtSayisi (genel toplam satır sayısı k), detay }
  function hesapla(aDetay, o) {
    var aMeta = o.meta, mMeta = {}, mAile = aileleri(aMeta), L = (o.seviyeler || []).length;
    aMeta.forEach(function (c) { mMeta[c.key] = c; });
    var aLv = (o.seviyeler || []).map(function (sKey) { return mMeta[sKey]; });
    var bGt = o.genel === true, bAtla = o.birimsizAtla === true;

    if (!aDetay.length || (!L && !bGt)) {
      return { satirlar: aDetay.slice(), gtSayisi: 0, detay: aDetay.length };
    }

    var aOut = [], oGt = yeniTop(), aAcc = [], aCur = [], aRaw = [], aIlkSatir = [], i, lv, r;
    // Σ metni (i18n `tot.sigmaSub` "Σ {0}") çağıranca verilir; saf util bundle bilmez. Verilmezse eski sabit önek.
    var fnSigma = (typeof o.sigma === "function") ? o.sigma : function (sDeger) { return "Σ " + sDeger; };

    function sub(iLv) {            // iLv: 0 tabanlı seviye indeksi
      var aSub = yerlestir(aAcc[iLv], mAile, "SUB", iLv + 1);
      var oFirst = aSub[0], aSg = [];
      for (var j = 0; j <= iLv; j++) {
        var oM = aLv[j];
        if (dogrudanEtiket(oM, mAile)) { oFirst[oM.key] = fnSigma(boslukMu(aRaw[j]) ? "" : String(aRaw[j])); }
        else {
          oFirst[oM.key] = aRaw[j]; aSg.push(oM.key);
          // Çok parçalı formatter'lı kolon (ör. İndirim Oranı: parts [DiscountCode, DiscountRate]): ek alanlar grubun İLK satırından
          // alınır ve SATIRA DEĞİL `_ek`'e yazılır — satıra yazılsaydı o alanın kendi kolonu (İndirim Kodu) toplam satırında dolu görünürdü.
          if (oM.ek && oM.ek.length) {
            var oEk = oFirst._ek || (oFirst._ek = {});
            oM.ek.forEach(function (sEk) { oEk[sEk] = aIlkSatir[j][sEk]; });
          }
        }
      }
      if (aSg.length) { oFirst._sg = aSg; }
      for (var q = 0; q < aSub.length; q++) { aOut.push(aSub[q]); }
    }

    for (i = 0; i < aDetay.length; i++) {
      r = aDetay[i];
      if (L) {
        var aKeys = [];
        for (lv = 0; lv < L; lv++) { aKeys.push(anahtar(r[aLv[lv].key], aLv[lv].type)); }
        var iChg = 0;
        if (i > 0) {
          iChg = -1;
          for (lv = 0; lv < L; lv++) { if (aKeys[lv] !== aCur[lv]) { iChg = lv; break; } }
          if (iChg >= 0) { for (lv = L - 1; lv >= iChg; lv--) { sub(lv); } }
        }
        if (iChg >= 0) {
          for (lv = iChg; lv < L; lv++) { aAcc[lv] = yeniTop(); aCur[lv] = aKeys[lv]; aRaw[lv] = r[aLv[lv].key]; aIlkSatir[lv] = r; }
        }
        for (lv = 0; lv < L; lv++) { ekle(aAcc[lv], r, mAile, bAtla); }
      }
      if (bGt) { ekle(oGt, r, mAile, bAtla); }
      aOut.push(r);
    }
    for (lv = L - 1; lv >= 0; lv--) { sub(lv); }

    var iGt = 0;
    if (bGt) {
      var aGt = yerlestir(oGt, mAile, "GT", 0);
      iGt = aGt.length;
      for (i = 0; i < aGt.length; i++) { aOut.push(aGt[i]); }
    }
    return { satirlar: aOut, gtSayisi: iGt, detay: aDetay.length };
  }

  return {
    dec: { buyuk: buyuk, hane: hane, yaz: yaz, kar: ondalikKar },
    zamanMs: zamanMs,
    karsilastirici: karsilastirici,
    anahtar: anahtar,
    hesapla: hesapla
  };
});
