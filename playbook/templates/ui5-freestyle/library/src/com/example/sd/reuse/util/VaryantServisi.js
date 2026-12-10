sap.ui.define([
  "sap/ui/base/Object",
  "sap/ui/model/Filter",
  "sap/ui/model/FilterOperator",
  "sap/m/MessageBox",
  "sap/ui/model/odata/v2/ODataModel",
  "sap/ui/core/Component",
  "sap/base/Log",
  "sap/ui/core/Lib",
  "./Config"
], function (BaseObject, Filter, FilterOperator, MessageBox, ODataModel, Component, Log, Lib, Config) {
  "use strict";

  // ============================================================================================
  // VaryantServisi — ortak varyant servisi (Config.VARYANT_SERVISI; BE sözleşmesi: şablon backend-referans/README.md) istemcisi (kütüphane TS'i §21.3 S1).
  // TablePersonalizer'dan ÇIKARILDI (1.4.0, refaktör — davranış 1.3.0 ile aynı): okuma / yaratma / güncelleme / silme, ad normali,
  // "benim mi", SAP hata mesajı, ★ varsayılan (localStorage `<anahtar>_defVar`), ana modelin istemci parametrelerini (sap-client) devralan lazy model.
  // YÜK-BAĞIMSIZDIR: `Config` metni kayıtta HAM tutulur (`config`); düzen/seçim gibi iş içeriğini tüketici `configCoz` ile çıkarır.
  //
  //   new VaryantServisi({
  //     sahip: <sap.ui.core.Control>,               // ana modeli (sap-client / metadataUrlParams) bu kontrolün sahip bileşeninden alır
  //     reportId: "<RAPOR_ANAHTARI>",               // ReportId süzgeci + yaratmada ReportId + ★ anahtarı `<reportId>_defVar`
  //     servis: { serviceUrl, entitySet, nameMaxLen },   // isteğe bağlı: Config.VARYANT_SERVISI alan alan ezilir
  //     configCoz: function (sConfig) → {..},       // isteğe bağlı: kayda eklenecek alanlar (ör. { cols, tot })
  //     metinler: { "<mantıksal anahtar>": "<bundle anahtarı>" }   // isteğe bağlı: varsayılan = aynı anahtar (`var.err.*`)
  //   });
  //
  // Kayıt: { uuid, isOwner, name, shared, owner, changedBy, etag, config, ...configCoz(config) }.
  // Kurallar SUNUCUDA (sahiplik · ad tekilliği BE'de); bu sınıf yalnız kolaylık sağlar. localStorage varyant yedeği YOKTUR (yalnız ★ UUID'si).
  // Sürüm: kütüphane tabanı ≥ 1.120 (1.114.10'da `Lib.getResourceBundleFor` YOK — std/03 §10.0.2); kütüphanesiz gövdenin 1.71 kuralı
  // (şablon README §4) burada GEÇERLİ DEĞİLDİR. Ana modelin `aUrlParams` / `mMetadataUrlParams` alanları UI5-özel alanlardır
  // (std/03 §18.5b "bilinçli istisna") — tip korumalı okunur; alan kaybolursa eski davranışa (çereze) düşer, patlamaz.
  // ============================================================================================

  var LOG_BILESEN = "com.example.sd.reuse.VaryantServisi";

  return BaseObject.extend("com.example.sd.reuse.util.VaryantServisi", {

    constructor: function (opts) {
      this._t = opts.sahip;
      this._key = opts.reportId;
      this._configCoz = (typeof opts.configCoz === "function") ? opts.configCoz : null;
      this._metinler = opts.metinler || {};
      this._t18 = Lib.getResourceBundleFor("com.example.sd.reuse");

      // Varyant servisi: kütüphane varsayılanı (Config.VARYANT_SERVISI) + `opts.servis` alan alan ezmesi (TS §5.1.5).
      var vs = Object.assign({}, Config.VARYANT_SERVISI, opts.servis || {});
      this._varSvc = (vs && vs.serviceUrl && vs.entitySet) ? vs : null;
      this._varNameMax = (vs && vs.nameMaxLen) || 14;

      // DB varyant durumu: { <uuid>: { uuid, name, shared, owner, changedBy, etag, config, ... } } — null = servis yok / okunamadı
      this._variants = null;
      // Okunamama nedeni (SAP mesajı); null = sorun yok. Varyant servisi YOKSA da dolu (yazma düğmeleri pasif, yedek YOK).
      this._varHata = null;
      // İlk okuma tamamlanana kadar yazma düğmeleri pasif (okuma bitmeden yazılırsa bayat/boş listeye karşı çalışırdı).
      this._okundu = false;
      // $metadata hatası (401/403/500): UI5 isteği hiç göndermez ve callback çağırmaz → ayrı izlenir (_varModel).
      this._metaHatasi = null;
      this._metaBekleyen = [];
      // Oturum kullanıcısı (özel varyant satırından / yeni yaratılan satırdan öğrenilir; bilinmiyorsa null).
      this._ben = null;
      // Liste değişti bildirimi (VaryantPenceresi bağlar): _yaz sonunda çağrılır.
      this._yenileKanca = null;
      if (!this._varSvc) {
        this._varHata = this._txt("var.err.noService");
        Log.warning("Varyant servisi parametresi verilmedi — varyant işlemleri kullanılamaz (localStorage yedeği YOK).",
          "persoKey=" + this._key, LOG_BILESEN);
      }
    },

    _txt: function (s) { return this._t18 ? this._t18.getText(this._metinler[s] || s) : s; },
    _txtA: function (s, a) { return this._t18 ? this._t18.getText(this._metinler[s] || s, a) : s; },

    // ── durum okuyucuları (VaryantPenceresi kullanır) ──
    reportId: function () { return this._key; },
    servisVar: function () { return !!this._varSvc; },
    adUzunluk: function () { return this._varNameMax; },
    hata: function () { return this._varHata; },
    okundu: function () { return this._okundu; },
    // Yazma düğmeleri için: servis var, okuma hatası yok, ilk okuma bitti.
    yazilabilir: function () { return !!this._varSvc && !this._varHata && this._okundu; },
    // Liste değişince (yazma sonrası yeniden okuma) çağrılacak işlev (tek dinleyici).
    yenilemeDinle: function (fn) { this._yenileKanca = fn; },

    // Aktif varyant kaynağı: yalnız SUNUCU (okunamadıysa boş). localStorage varyant yedeği YOKTUR.
    varyantlar: function () {
      return this._variants || {};
    },

    // ── Varyant modeli ana (manifest) modelin istemci parametrelerini taşır (std/03 §18.5b, FE-48) ──
    //    `sap-client`'sız istek tarayıcının tek `sap-usercontext` çerezine göre yönlenir; aynı tarayıcıda iki client
    //    açıkken yanlış client'a gider. Ana model SAHİP BİLEŞENDEN alınır (onInit'te tablonun modeli henüz yok).
    _mainModel: function () {
      var oOwner = Component.getOwnerComponentFor(this._t);
      return (oOwner && oOwner.getModel()) || this._t.getModel();
    },
    _mainModelClientParams: function () {
      var oMain = this._mainModel();
      var aParams = (oMain && Array.isArray(oMain.aUrlParams)) ? oMain.aUrlParams : [];
      var aFlat = [];
      aParams.forEach(function (s) {
        (String(s || "").split("&")).forEach(function (p) { if (p) { aFlat.push(p); } });
      });
      return aFlat.filter(function (s) { return !/^sap-statistics=/i.test(s); });
    },

    // Lazy OData V2 varyant modeli (backend kullanıcıya göre süzer). Servis parametresi yoksa null.
    _varModel: function () {
      if (!this._varSvc) { return null; }
      if (!this._oVarModel) {
        var aClientParams = this._mainModelClientParams();
        var sUrl = this._varSvc.serviceUrl + (aClientParams.length ? ("?" + aClientParams.join("&")) : "");
        // FE-43 (std/03 §18.5a): ana modelin metadataUrlParams'ı devralınır.
        var oMain = this._mainModel();
        var oMeta = (oMain && oMain.mMetadataUrlParams && typeof oMain.mMetadataUrlParams === "object")
          ? oMain.mMetadataUrlParams : undefined;
        this._oVarModel = new ODataModel(sUrl, {
          useBatch: false,
          defaultBindingMode: "TwoWay",
          metadataUrlParams: oMeta
        });
        // $metadata alınamazsa (401/403/500) UI5 1.120 okuma/yazma isteğini HİÇ göndermez ve callback'leri çağırmaz → bekleyen
        // okumalar burada hata ile bitirilir (şerit + pasif düğmeler); bir sonraki okuma modeli yeniden kurar (yeniden dene).
        var that = this;
        this._oVarModel.attachMetadataFailed(function (oEv) {
          that._metaHatasi = oEv.getParameters() || { statusCode: 0 };
          that._metaBekleyen.splice(0).forEach(function (fn) { fn(that._metaHatasi); });
        });
      }
      return this._oVarModel;
    },

    // ── Varsayılan varyant: TARAYICIDA (localStorage), varyantın UUID'i olarak ──
    // Sunucudaki IsDefault bu uygulamada KULLANILMAZ (ne okunur ne yazılır). Başka tarayıcıda/bilgisayarda varsayılan
    // yeniden seçilir. UUID tutulur: varyant yeniden adlandırılsa da varsayılan kalır; listede olmayan UUID yok sayılır.
    _defKey: function () { return this._key + "_defVar"; },
    varsayilanOku: function () {
      try { return window.localStorage.getItem(this._defKey()) || null; } catch (e) { return null; }
    },
    varsayilanYaz: function (sUuid) {
      try {
        if (sUuid) { window.localStorage.setItem(this._defKey(), sUuid); }
        else { window.localStorage.removeItem(this._defKey()); }
        return true;
      } catch (e) {
        Log.warning("Varsayılan varyant localStorage'a yazılamadı.", String(e), LOG_BILESEN);
        return false;
      }
    },

    // ── Sunucu hatası → kullanıcıya SAP mesajı (sessiz yutma YOK) ──
    // OData V2 hata gövdesi: { error: { message: { value }, innererror: { errordetails: [{ message, code, severity }] } } }.
    // Dönen: { status: <sayı>, text: <SAP mesaj metni (birden çoksa satır satır)> }.
    _sapMesaj: function (e) {
      var iSt = parseInt(e && e.statusCode, 10) || 0, sMsg = "", aDet = [];
      var sBody = (e && e.responseText) ? String(e.responseText) : "";
      try {
        var oEr = JSON.parse(sBody).error;
        if (oEr) {
          sMsg = (oEr.message && (oEr.message.value || oEr.message)) || "";
          var aD = (oEr.innererror && oEr.innererror.errordetails) || [];
          aD.forEach(function (d) {
            var m = d && d.message;
            if (m && m !== sMsg && !/^\/IWBEP\//.test(d.code || "") && aDet.indexOf(m) < 0) { aDet.push(m); }
          });
        }
      } catch (x) {
        var aM = /<message[^>]*>([^<]+)<\/message>/.exec(sBody);       // XML gövde (Accept başlığı JSON değilse)
        if (aM) { sMsg = aM[1]; }
      }
      if (typeof sMsg !== "string") { sMsg = String(sMsg); }
      return { status: iSt, text: [sMsg].concat(aDet).filter(Boolean).join("\n") };
    },
    // Yazma işleminde sunucu reddi/hatası: mesaj kutusu. 412/428 YALNIZ BE etag açıksa gelir (bugün KAPALI) = varyant
    // okunduktan sonra başkası değiştirdi; şimdilik uykuda.
    _sunucuHatasi: function (e) {
      var o = this._sapMesaj(e), sMsg;
      if (o.status === 404) {
        // Canlı gateway (DEV ölçümü): silinmiş varyanta MERGE/DELETE → 404 + İngilizce anlamsız "An exception was raised" gövdesi.
        // SAP metni GÖSTERİLMEZ; durum kodu yorumlanır. Liste _yaz tarafından yeniden okunur ("Liste yenilendi").
        sMsg = this._txt("var.err.notFound");
      } else if (o.status === 412 || o.status === 428) {
        sMsg = this._txt("var.err.changed") + (o.text ? "\n\n" + o.text : "");
      } else if (o.text) {
        sMsg = o.text;
      } else if (o.status === 0) {
        sMsg = this._txt("var.err.noConn");
      } else {
        sMsg = this._txtA("var.err.generic", [String(o.status)]);
      }
      // Beklenen ret (4xx: yetki/ad/etag) uyarı; sunucu hatası (5xx) ya da bağlantı yok hata düzeyinde loglanır.
      ((o.status >= 500 || o.status === 0) ? Log.error : Log.warning)("Varyant servisi isteği reddedildi/başarısız (HTTP " + o.status + ").", o.text, LOG_BILESEN);
      MessageBox.error(sMsg, { title: this._txt("var.err.title") });
    },
    // Okuma hatası: varyant listesi BOŞALIR, yazma düğmeleri pasif, dialogda uyarı şeridi (localStorage yedeği YOK).
    _okumaHatasi: function (e) {
      var o = this._sapMesaj(e);
      this._variants = null;
      this._varHata = o.text || (o.status ? this._txtA("var.err.generic", [String(o.status)]) : this._txt("var.err.noConn"));
      Log.error("Varyant servisi: okunamadı (HTTP " + o.status + ").", this._varHata, LOG_BILESEN);
    },

    // IsShared / IsOwner: canlı $metadata'da Edm.Boolean (DEV, 26.11.2026) — olduğu gibi okunur/yazılır; dönüştürme YOK.
    // (IsOwner salt-okur: istek gövdesine asla yazılmaz.)

    // Servisten ReportId eq reportId ile varyantları oku: kendi varyantlarım + tüm genel varyantlar (süzgeç SUNUCUDA).
    // Promise → { <uuid>: {uuid,name,shared,owner,changedBy,etag,config,...} } ya da (okunamadı) null + hata().
    oku: function () {
      var that = this;
      return new Promise(function (resolve) {
        var oModel;
        try {
          oModel = that._varModel();
        } catch (e) {
          that._okumaHatasi(e);
          that._okundu = true;
          resolve(null);
          return;
        }
        if (!oModel) { that._variants = null; that._okundu = true; resolve(null); return; }
        if (that._metaHatasi) {                      // önceki $metadata hatası: modeli at, temiz model ile yeniden dene
          try { oModel.destroy(); } catch (x) { /* yok say */ }
          that._oVarModel = null; that._metaHatasi = null;
          oModel = that._varModel();
        }
        var bBitti = false;
        var fnBekle = function (p) {
          if (bBitti) { return; }
          bBitti = true;
          that._okumaHatasi(p);
          that._okundu = true;
          resolve(null);
        };
        // Okuma (başarı/hata) bitince bekleyen kaydı listeden çıkar — başarılı okumalarda liste büyümesin.
        var fnTemizle = function () {
          var i = that._metaBekleyen.indexOf(fnBekle);
          if (i >= 0) { that._metaBekleyen.splice(i, 1); }
        };
        that._metaBekleyen.push(fnBekle);
        oModel.read(that._varSvc.entitySet, {
          filters: [new Filter("ReportId", FilterOperator.EQ, that._key)],
          success: function (oData) {
            fnTemizle();
            if (bBitti) { return; }
            bBitti = true;
            var map = {};
            (oData && oData.results ? oData.results : []).forEach(function (r) {
              var bShared = r.IsShared === true;
              // IsOwner (BE'de salt-okur, hesaplanan: Username = oturum kullanıcısı; Edm.Boolean) — alan gelmezse null (yedek: _ben)
              var bOwner = (r.IsOwner === undefined || r.IsOwner === null) ? null : (r.IsOwner === true);
              map[r.VariantUuid] = Object.assign({
                uuid: r.VariantUuid,
                isOwner: bOwner,
                name: r.VariantName,
                shared: bShared,
                owner: r.Username || r.CreatedBy || "",
                changedBy: r.ChangedBy || "",
                etag: (r.__metadata && r.__metadata.etag) || null,     // yalnız BE etag döndürürse (canlıda KAPALI) — yoksa If-Match gönderilmez
                config: r.Config
              }, that._configCoz ? that._configCoz(r.Config) : {});
              // Sunucu yalnız KENDİ özel varyantlarımı döndürür ⇒ özel satırın sahibi = oturum kullanıcısı.
              if (!bShared && r.Username) { that._ben = r.Username; }
            });
            that._variants = map;
            that._varHata = null;
            that._okundu = true;
            resolve(map);
          },
          error: function (e) {
            fnTemizle();
            if (bBitti) { return; }
            bBitti = true;
            that._okumaHatasi(e);
            that._okundu = true;
            resolve(null);
          }
        });
      });
    },

    // Varyant benim mi? Öncelik: sunucunun salt-okur IsOwner alanı (kesin). Alan gelmezse yedek: özel satırdan öğrenilen kimlik;
    // o da yoksa null (özel satır hep benimdir; genel satırda sahip belirsiz → ekran engellemez, sunucu karar verir).
    benimMi: function (v) {
      if (v.isOwner === true || v.isOwner === false) { return v.isOwner; }          // sunucu söylüyor (IsOwner) → kesin
      if (this._ben) { return String(v.owner).toUpperCase() === String(this._ben).toUpperCase(); }
      return v.shared ? null : true;
    },

    // BE norm_name ile AYNI normal (ZCL_SD000_UI_VARIANT): boşlukları daralt + büyük harf + İ/ı/i → I (dil ayarından bağımsız).
    // Aynı normal ad "aynı varyant"tır ("Liste" = "LİSTE" = "liste").
    normAd: function (sAd) {
      return String(sAd || "").replace(/\s+/g, " ").trim().replace(/[İıi]/g, "I").toUpperCase();
    },

    // Ad (BE normalıyla harf duyarsız) → görünür kümedeki varyant; birden çoksa benimki öncelikli.
    adlaBul: function (sAd) {
      var o = this.varyantlar(), s = this.normAd(sAd), that = this, aBul = [];
      Object.keys(o).forEach(function (k) { if (that.normAd(o[k].name) === s) { aBul.push(o[k]); } });
      aBul.sort(function (a, b) { return (that.benimMi(b) === true ? 1 : 0) - (that.benimMi(a) === true ? 1 : 0); });
      return aBul[0] || null;
    },

    // ── Servis CRUD yardımcıları (her biri Promise döner; hata çağırana iletilir — sessiz düşüş YOK) ──
    _varEntityPath: function (sUuid) {
      return this._varSvc.entitySet + "(guid'" + sUuid + "')";
    },
    // Yeni varyant: ReportId = reportId; Username dönerse oturum kullanıcısı olarak öğrenilir (yaratan = oturum kullanıcısı).
    yarat: function (sAd, bOzel, sConfig) {
      var that = this;
      return new Promise(function (resolve, reject) {
        that._varModel().create(that._varSvc.entitySet, {
          ReportId: that._key, VariantName: sAd, IsDefault: false, IsShared: !bOzel, Config: sConfig
        }, { success: resolve, error: reject });
      }).then(function (oData) {
        if (oData && oData.Username) { that._ben = oData.Username; }
        return oData;
      });
    },
    // update/remove: BE etag döndürürse okunan satırın ETag'i If-Match olarak AÇIKÇA verilir; bugün etag KAPALI ⇒ v.etag = null,
    // If-Match gönderilmez (ağ izinde ölçüldü).
    guncelle: function (v, oPayload) {
      var that = this;
      return new Promise(function (resolve, reject) {
        that._varModel().update(that._varEntityPath(v.uuid), oPayload, {
          merge: true, eTag: v.etag || undefined, success: resolve, error: reject
        });
      });
    },
    sil: function (v) {
      var that = this;
      return new Promise(function (resolve, reject) {
        that._varModel().remove(that._varEntityPath(v.uuid), { eTag: v.etag || undefined, success: resolve, error: reject });
      });
    },

    // Yazma işlemi şablonu: istek → başarıda listeyi sunucudan yeniden oku + fnBasari; hatada SAP mesajı + listeyi yeniden oku.
    // oBusy (isteğe bağlı): meşgul gösterilecek kontrol (dialog). fn404 (isteğe bağlı): varyant sunucuda bulunamadı (HTTP 404 = başka
    // yerden silinmiş) ise, liste yeniden okunduktan sonra ve liste çizilmeden önce çağrılır. Dönen Promise<boolean> (başarı).
    yaz: function (fnIstek, fnBasari, oBusy, fn404) {
      var that = this;
      var fnBitir = function (bOk, res, bYok) {
        return that.oku().then(function () {
          if (oBusy) { oBusy.setBusy(false); }
          if (bOk && fnBasari) { fnBasari(res); }
          else if (bYok && fn404) { fn404(); }
          if (that._yenileKanca) { that._yenileKanca(); }
          return bOk;
        });
      };
      if (oBusy) { oBusy.setBusy(true); }
      return fnIstek().then(function (res) { return fnBitir(true, res); }, function (e) {
        if (oBusy) { oBusy.setBusy(false); }
        that._sunucuHatasi(e);
        return fnBitir(false, undefined, that._sapMesaj(e).status === 404);
      });
    },

    destroy: function () {
      if (this._oVarModel) { this._oVarModel.destroy(); this._oVarModel = null; }
      this._yenileKanca = null;
      BaseObject.prototype.destroy.apply(this, arguments);
    }
  });
});
