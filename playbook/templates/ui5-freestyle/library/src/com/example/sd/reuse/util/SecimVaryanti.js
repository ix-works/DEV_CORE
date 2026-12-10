sap.ui.define([
  "sap/ui/base/Object",
  "sap/ui/model/json/JSONModel",
  "sap/m/Dialog",
  "sap/m/Button",
  "sap/m/VBox",
  "sap/m/HBox",
  "sap/m/Label",
  "sap/m/Text",
  "sap/m/Input",
  "sap/m/Select",
  "sap/m/Token",
  "sap/m/MessageBox",
  "sap/m/MessageToast",
  "sap/ui/core/Item",
  "sap/ui/core/Lib",
  "sap/base/Log",
  "./VaryantServisi",
  "./VaryantPenceresi",
  "./TarihKurali"
], function (BaseObject, JSONModel, Dialog, Button, VBox, HBox, Label, Text, Input, Select, Token, MessageBox, MessageToast, Item,
             Lib, Log, VaryantServisi, VaryantPenceresi, TarihKurali) {
  "use strict";

  // ============================================================================================
  // SecimVaryanti — rapor SEÇİM EKRANI varyantı (kütüphane TS'i §21, S3; 1.4.0). Kullanıcı seçim ekranının değerlerini ad vererek kaydeder, sonra
  // seçip uygular; tarih alanları sabit ya da DİNAMİK ("bu ay", "son 7 gün"…) saklanabilir. Düzen varyantıyla (TablePersonalizer) AYNI servis ve
  // pencere (VaryantServisi + VaryantPenceresi), FARKLI ReportId: ayrı kayıt kümesi (TS §21.5).
  //
  // Kütüphane kontrol türünü BİLMEZ: ekran durumunu tüketici okur/yazar (`al` / `uygula` / `sifirla`).
  //
  //   var oSecim = new SecimVaryanti({
  //     view: <sap.ui.core.mvc.View>,                 // pencerenin bağımlı sahibi; `sv` model buna bağlanır (view.setModel(model, "sv"))
  //     raporKimligi: "ZSD001LISTSEL",                // ReportId (≤ 40, BÜYÜK harf — canlı $metadata UpperCase); düzen persoKey'inden harf duyarsız karşılaştırmada FARKLI olmalı
  //     al: function () → object,                     // ekran durumu (düz JSON; token alanları tokenDizisi ile; tarih alanları {from: Date|null, to: Date|null})
  //     uygula: function (sel) → string[]|void,       // sel'i ekrana kurar; tarih alanları HESAPLANMIŞ Date; dönüş = tanımadığı anahtarlar (sv.ignored)
  //     sifirla: function (),                         // ekranı Standart duruma getirir (uygula'dan ÖNCE çağrılır)
  //     tarihAlanlari: [{ ad, tur: "aralik", etiket }],   // isteğe bağlı; bugün yalnız "aralik" kodlu (kütüphane TS'i §21.15)
  //     kirliMi: function () → bool,                  // isteğe bağlı: ekranda henüz token/tarihe dönmemiş (Enter/odak kaybı beklenen) yazı var mı?
  //                                                   //   true → ★ uygulanmaz (`al()` bunu göremez; `sifirla()` o yazıyı silerdi) — TS §21.8-3
  //     varyantServisi: { serviceUrl, entitySet, nameMaxLen }   // isteğe bağlı; yoksa Config.VARYANT_SERVISI
  //   });
  //   oSecim.baslat();   // Promise: varyant listesini okur, ★ varsa ekrana uygular (liste isteği / navTo YOK — ★ yalnız DOLDURUR)
  //   oSecim.ac();       // varyant penceresi         oSecim.standart();   // Temizle: sifirla() + etiket "(Standart)"
  //   oSecim.getModel(); // JSONModel `sv`: /ad (varyant adı ya da "(Standart)") · /etiket ("Varyant: <ad>") · /yazma (yazma düğmeleri açık mı)
  //   oSecim.destroy();  // view yıkılırken
  //   SecimVaryanti.tokenDizisi(oMultiInput) → [{key,text[,op,v1,v2,excl]}]      SecimVaryanti.tokenKur(oMultiInput, aDizi, sKeyField)
  //
  // Config: {"v":1,"sel":{...},"dyn":{"<tarihAlanı>":{"tip":"...","n":7}}} (TS §21.6). `v > 1` ya da bozuk → hiçbir şey uygulanmaz, etkin varyant değişmez.
  // ============================================================================================

  var LOG_BILESEN = "com.example.sd.reuse.SecimVaryanti";
  var SURUM = 1;                      // anlaşılan Config sürümü (v ≤ 1)

  // Tarih kuralı → ad penceresi seçenek metni anahtarı.
  var TIP_METIN = {
    bugun: "sv.date.today", dun: "sv.date.yesterday", buHafta: "sv.date.thisWeek", buAy: "sv.date.thisMonth",
    gecenAy: "sv.date.lastMonth", buYil: "sv.date.thisYear", sonNGun: "sv.date.lastNDays"
  };

  function duzNesne(o) { return (o && typeof o === "object" && !Array.isArray(o)) ? o : {}; }
  function kopya(o) { return JSON.parse(JSON.stringify(o)); }
  function kuralEsit(a, b) {
    if (!a && !b) { return true; }
    if (!a || !b) { return false; }
    return a.tip === b.tip && (a.tip !== "sonNGun" || a.n === b.n);
  }

  // Kayıt `config` metninden seçim bilgisini çıkar (VaryantServisi `configCoz`): {secim:{hata, sel, dyn}}.
  //   hata: null | "config" (JSON bozuk / v yok-sayı değil) | "version" (v > anlaşılan sürüm).
  function configCoz(sConfig) {
    var o;
    try { o = JSON.parse(sConfig); } catch (e) { return { secim: { hata: "config" } }; }
    if (!o || typeof o !== "object" || Array.isArray(o) || typeof o.v !== "number" || Math.floor(o.v) !== o.v || o.v < 1) {
      return { secim: { hata: "config" } };
    }
    if (o.v > SURUM) { return { secim: { hata: "version" } }; }
    // `dyn` içindeki her kural GEÇERLİ olmalı (bilinen tip; sonNGun için 1…366 tam sayı N): geçersizse Config bozuk sayılır ve
    // uygulama `sifirla()`dan ÖNCE reddedilir — ekran ve etkin varyant değişmez (TS §21.6).
    var oDyn = duzNesne(o.dyn);
    var bKuralGecerli = Object.keys(oDyn).every(function (sAd) {
      var k = oDyn[sAd];
      return !!k && typeof k === "object" && !Array.isArray(k) && TarihKurali.TIPLER.indexOf(k.tip) >= 0 && (k.tip !== "sonNGun" || TarihKurali.gecerliN(k.n));
    });
    if (!bKuralGecerli) { return { secim: { hata: "config" } }; }
    return { secim: { hata: null, sel: duzNesne(o.sel), dyn: oDyn } };
  }

  var SecimVaryanti = BaseObject.extend("com.example.sd.reuse.util.SecimVaryanti", {

    constructor: function (opts) {
      BaseObject.call(this);
      this._v = opts.view;
      this._raporKimligi = opts.raporKimligi;
      this._al = opts.al;
      this._uygulaFn = opts.uygula;
      this._sifirlaFn = opts.sifirla;
      this._kirliFn = (typeof opts.kirliMi === "function") ? opts.kirliMi : null;     // isteğe bağlı: `al()`ın göremediği, henüz değere dönmemiş yazı (token/tarih metni)
      this._t18 = Lib.getResourceBundleFor("com.example.sd.reuse");
      // Bugün yalnız "aralik" kodlanır (kütüphane TS'i §21.15): "tek" / "donem" sözleşmede kalır, burada hata verip atlanır.
      this._tarihAlanlari = (opts.tarihAlanlari || []).filter(function (ta) {
        var bOk = ta && typeof ta.ad === "string" && ta.tur === "aralik";
        if (!bOk) { Log.error("tarihAlanlari girdisi desteklenmiyor (yalnız tur 'aralik'): " + JSON.stringify(ta), undefined, LOG_BILESEN); }
        return bOk;
      });
      this._model = new JSONModel({ ad: this._txt("var.standard"), etiket: "", yazma: false });
      this._model.setProperty("/etiket", this._txtA("sv.active", [this._txt("var.standard")]));
      this._v.setModel(this._model, "sv");
      this._anlik = null;
      this._dlg = null;

      var that = this;
      this._svc = new VaryantServisi({
        sahip: this._v, reportId: this._raporKimligi, servis: opts.varyantServisi, configCoz: configCoz
      });
      this._pen = new VaryantPenceresi({
        sahip: this._v,
        servis: this._svc,
        configUret: function (vMevcut, oDyn) { return that._configUret(vMevcut, oDyn); },
        configUygula: function (v) { return that._varyantUygula(v); },
        meshgul: function () { return that._dlg; },
        // Düzen penceresinden farklı olan DÖRT metin (kolon düzeni yerine seçim; tarih davranışı) — TS §21.9.
        metinler: {
          "var.overwriteKeep": "sv.overwriteKeep", "var.saveTip": "sv.saveTip",
          "var.privateHint": "sv.privateHint", "var.info.foreign": "sv.info.foreign"
        },
        ekAlanlar: {
          olustur: function (vMevcut) { return that._ekOlustur(vMevcut); },
          duzenleConfig: function (v, oDyn) { return that._duzenleConfig(v, oDyn); }
        },
        aktifDegisti: function (v) { that._etiketYaz(v); },
        varsayilanKapi: function () { return that._yarisKapisi(); }
      });
    },

    _txt: function (s) { return this._t18 ? this._t18.getText(s) : s; },
    _txtA: function (s, a) { return this._t18 ? this._t18.getText(s, a) : s; },

    getModel: function () { return this._model; },

    // ── açılış (★) ──
    // Varyant listesini okur; bu tarayıcıda ★ varyant varsa ekrana UYGULAR (liste isteği / navTo YOK — ★ yalnız DOLDURUR). Okuma sürerken kullanıcı bir alana
    // yazdıysa ★ uygulanmaz (TS §21.8-3): başlangıç anlık görüntüsü ile okuma sonrası `al()` karşılaştırılır.
    baslat: function () {
      this._anlik = this._anlikAl();
      return this._pen.baslat();
    },
    _anlikAl: function () {
      try { return JSON.stringify(this._al()); } catch (e) { return null; }
    },
    // ★ uygulanabilir mi? (false = uygulanmaz). İki koşul: ① `al()` anlık görüntüsü başlangıçtan beri değişmedi ② tüketici `kirliMi()` diyorsa
    // henüz token/tarihe dönmemiş yazılı metin YOK (`al()` yalnız tamamlanmış değerleri görür; ★ `sifirla()` o metni silerdi).
    _yarisKapisi: function () {
      var bKirli = false;
      if (this._kirliFn) {
        try { bKirli = !!this._kirliFn(); } catch (e) { Log.warning("kirliMi() hata verdi; ★ için kirli sayıldı: " + (e && e.message), undefined, LOG_BILESEN); bKirli = true; }
      }
      return !bKirli && (this._anlik === null || this._anlikAl() === this._anlik);
    },

    // ── pencere ──
    // Pencere BİR KEZ kurulur ve yeniden kullanılır (TablePersonalizer ile aynı desen): kapanınca yok edilirse VaryantPenceresi'nin tuttuğu
    // kontroller (şerit, tablo, düğmeler) ölü kalır ve Temizle / yazma sonrası `yenile()` ölü kontrole yazar. view yıkılınca destroy() temizler.
    ac: function () {
      var that = this;
      if (!this._dlg) {
        var oKutu = this._pen.olustur().addStyleClass("sapUiSmallMargin");
        this._dlg = new Dialog({
          title: this._txt("sv.title"),
          contentWidth: "46rem",
          content: [oKutu],
          endButton: new Button({ text: this._txt("flt.close"), press: function () { that._dlg.close(); } })
        });
        this._v.addDependent(this._dlg);
      }
      this._pen.yenile();
      this._dlg.open();
      this._pen.yenidenOku();
    },

    // Temizle düğmesi: ekranı Standart'a döndürür, etkin varyantı Standart yapar. ★ (localStorage) DOKUNULMAZ.
    standart: function () {
      this._sifirlaFn();
      this._pen.aktifiTemizle();
    },

    // ── etiket ──
    _etiketYaz: function (v) {
      if (!this._model) { return; }                              // destroy sonrası gelen geç yenileme
      var sAd = v ? v.name : this._txt("var.standard");
      this._model.setProperty("/ad", sAd);
      this._model.setProperty("/etiket", this._txtA("sv.active", [sAd]));
      this._model.setProperty("/yazma", this._svc.yazilabilir());
    },

    // ── varyantı ekrana uygula (VaryantPenceresi configUygula) ──
    // v = null → Standart. Dönüş `false` = uygulanmadı (etkin varyant değişmez; ekrana dokunulmadı).
    _varyantUygula: function (v) {
      if (!v) { this._sifirlaFn(); return; }
      var c = v.secim;
      if (!c || c.hata) {
        Log.error("Seçim varyantı uygulanmadı: Config " + (c && c.hata === "version" ? "sürümü yeni" : "bozuk") + " (varyant '" + v.name + "').", undefined, LOG_BILESEN);
        MessageBox.error(this._txt(c && c.hata === "version" ? "sv.err.version" : "sv.err.config"), { title: this._txt("var.err.title") });
        return false;
      }
      var aTarihAd = this._tarihAlanlari.map(function (ta) { return ta.ad; });
      Object.keys(c.dyn).forEach(function (sAd) {
        if (aTarihAd.indexOf(sAd) < 0) { Log.warning("Seçim varyantı '" + v.name + "': dyn içindeki '" + sAd + "' tarih alanı bu ekranda tanımlı değil; yok sayıldı.", undefined, LOG_BILESEN); }
      });
      try {
        this._sifirlaFn();                                       // varyantta olmayan alan, önceki ekran durumunu taşımasın
        var oSel = kopya(c.sel);
        this._tarihAlanlari.forEach(function (ta) {
          var oKural = c.dyn[ta.ad];
          if (oKural) {
            var r = TarihKurali.hesapla(oKural.tip, oKural.n);   // geçersiz kural → istisna → aşağıda sv.err.config
            oSel[ta.ad] = { from: r.from, to: r.to };
          } else if (oSel[ta.ad] && typeof oSel[ta.ad] === "object") {
            oSel[ta.ad] = { from: TarihKurali.diziden(oSel[ta.ad].from), to: TarihKurali.diziden(oSel[ta.ad].to) };
          }
        });
        var aTanimsiz = this._uygulaFn(oSel);
        if (Array.isArray(aTanimsiz) && aTanimsiz.length) {
          MessageToast.show(this._txtA("sv.ignored", [aTanimsiz.join(", ")]), { duration: 6000 });
        }
      } catch (e) {
        Log.error("Seçim varyantı uygulanamadı: " + (e && e.message), undefined, LOG_BILESEN);
        try { this._sifirlaFn(); } catch (x) { /* en iyi çaba: yarım durum bırakma */ }
        this._pen.aktifiTemizle();                               // ekran Standart'a döndü
        MessageBox.error(this._txt("sv.err.config"), { title: this._txt("var.err.title") });
      }
    },

    // ── kaydetme: ekran durumu → Config ──
    // vMevcut: üzerine yazılan kayıt (Kaydet / aynı adlı kendi varyantı) ya da null; oDyn: ad penceresinden gelen tarih kuralları (undefined = Kaydet:
    // mevcut kayıttaki kurallar KORUNUR, ekrandaki tarih o alanlar için `sel`e YAZILMAZ — TS §21.7).
    _configUret: function (vMevcut, oDyn) {
      var oAl = this._al() || {};
      var oSel = kopya(oAl);                                       // Date değerleri dizeye döner; tarih alanları aşağıda yeniden yazılır
      var oKurallar = (oDyn !== undefined) ? kopya(oDyn)
        : ((vMevcut && vMevcut.secim && !vMevcut.secim.hata) ? kopya(vMevcut.secim.dyn) : {});
      this._tarihAlanlari.forEach(function (ta) {
        if (oKurallar[ta.ad]) { delete oSel[ta.ad]; }              // dinamik alan: kural saklanır, ekrandaki tarih değil
        else {
          var t = oAl[ta.ad] || {};
          oSel[ta.ad] = { from: TarihKurali.dizeye(t.from), to: TarihKurali.dizeye(t.to) };   // FE-45: yerel yıl/ay/gün parçaları
        }
      });
      return JSON.stringify({ v: SURUM, sel: oSel, dyn: oKurallar });
    },

    // Düzenle: yalnız tarih kuralları değiştiyse kayıtlı Config yeniden yazılır (kayıtlı `sel` KORUNUR; ekrandaki değerler yazılmaz).
    // Dinamik → Sabit'e geçen alanın sabit değeri ekrandaki tarihtir (ad penceresi etiketi "Sabit (ekrandaki tarih)").
    _duzenleConfig: function (v, oDyn) {
      var c = v && v.secim;
      if (!c || c.hata) { return null; }
      var bEsit = this._tarihAlanlari.every(function (ta) { return kuralEsit(c.dyn[ta.ad], oDyn[ta.ad]); });
      if (bEsit) { return null; }
      var oYeni = JSON.parse(v.config);
      oYeni.sel = duzNesne(oYeni.sel);
      var oKurallar = Object.assign({}, c.dyn);
      var oAl = this._al() || {};
      this._tarihAlanlari.forEach(function (ta) {
        if (oDyn[ta.ad]) { oKurallar[ta.ad] = oDyn[ta.ad]; delete oYeni.sel[ta.ad]; }
        else {
          delete oKurallar[ta.ad];
          var t = oAl[ta.ad] || {};
          oYeni.sel[ta.ad] = { from: TarihKurali.dizeye(t.from), to: TarihKurali.dizeye(t.to) };
        }
      });
      oYeni.dyn = oKurallar;
      return JSON.stringify(oYeni);
    },

    // ── ad penceresi "Tarih alanları" bölümü (VaryantPenceresi ekAlanlar) ──
    _ekOlustur: function (vMevcut) {
      if (!this._tarihAlanlari.length) { return null; }
      if (vMevcut && (!vMevcut.secim || vMevcut.secim.hata)) { return null; }   // Config okunamayan varyantın kuralı düzenlenemez
      var that = this;
      var oKurallar = (vMevcut && vMevcut.secim) ? vMevcut.secim.dyn : {};
      var oKutu = new VBox({
        items: [
          new Label({ text: this._txt("sv.dateSection"), design: "Bold" }).addStyleClass("sapUiSmallMarginTop"),
          new Text({ text: this._txt("sv.dateHint") })
        ]
      });
      var aSatir = [];
      this._tarihAlanlari.forEach(function (ta) {
        var oSec = new Select({ width: "16rem" });
        oSec.addItem(new Item({ key: "sabit", text: that._txt("sv.date.fixed") }));
        TarihKurali.uygunTipler(ta.tur).forEach(function (sTip) {
          oSec.addItem(new Item({ key: sTip, text: that._txt(TIP_METIN[sTip]) }));
        });
        var oN = new Input({ type: "Text", width: "9rem", maxLength: 3, placeholder: that._txt("sv.date.n"), visible: false })
          .addStyleClass("sapUiTinyMarginBegin");
        var oK = oKurallar[ta.ad];
        if (oK && TarihKurali.uygunTipler(ta.tur).indexOf(oK.tip) >= 0) {
          oSec.setSelectedKey(oK.tip);
          if (oK.tip === "sonNGun") { oN.setValue(oK.n === undefined ? "" : String(oK.n)); oN.setVisible(true); }
        }
        oSec.attachChange(function () { oN.setVisible(oSec.getSelectedKey() === "sonNGun"); oN.setValueState("None"); });
        // Sayısal alan: type="Number" YASAK (std/03) → Text + liveChange (yalnız rakam).
        oN.attachLiveChange(function (oEv) {
          var s = oEv.getParameter("value") || "", t = s.replace(/[^0-9]/g, "");
          if (t !== s) { oN.setValue(t); }
          oN.setValueState("None");
        });
        oKutu.addItem(new Label({ text: ta.etiket, labelFor: oSec }).addStyleClass("sapUiTinyMarginTop"));
        oKutu.addItem(new HBox({ items: [oSec, oN] }));
        aSatir.push({ ta: ta, oSec: oSec, oN: oN });
      });
      return {
        icerik: oKutu,
        oku: function () {
          var oDyn = {}, bGecerli = true;
          aSatir.forEach(function (r) {
            var sKey = r.oSec.getSelectedKey();
            if (sKey === "sabit") { return; }
            if (sKey === "sonNGun") {
              var s = (r.oN.getValue() || "").trim();
              var n = /^[0-9]+$/.test(s) ? parseInt(s, 10) : NaN;
              if (!TarihKurali.gecerliN(n)) {
                r.oN.setValueState("Error");
                r.oN.setValueStateText(that._txt("sv.err.dateN"));
                bGecerli = false;
                return;
              }
              oDyn[r.ta.ad] = { tip: sKey, n: n };
            } else {
              oDyn[r.ta.ad] = { tip: sKey };
            }
          });
          return { gecerli: bGecerli, deger: oDyn };
        }
      };
    },

    destroy: function () {
      if (this._dlg && !this._dlg.bIsDestroyed) { this._dlg.destroy(); }
      this._dlg = null;
      if (this._pen) { this._pen.destroy(); this._pen = null; }
      if (this._svc) { this._svc.destroy(); this._svc = null; }
      if (this._model) { this._model.destroy(); this._model = null; }
      BaseObject.prototype.destroy.apply(this, arguments);
    }
  });

  // ── token yardımcıları (rapor seçim ekranlarının ortak deseni) ──
  // MultiInput token'ları → düz dizi: düz token {key,text}; range'li token (VH "Koşulları tanımla" / yazılı joker) {key,text,op,v1,v2,excl}.
  // Değer DAİMA kontrolden okunur (ui>/filter/ranges yalnız _syncTokens'ta yazılır — bayat olabilir; TS §21.4 yükümlülük ①).
  SecimVaryanti.tokenDizisi = function (oMultiInput) {
    return (oMultiInput.getTokens() || []).map(function (oTok) {
      var o = { key: oTok.getKey(), text: oTok.getText() };
      var oR = oTok.data("range");
      if (oR) {
        o.op = oR.operation;
        o.v1 = (oR.value1 === undefined || oR.value1 === null) ? "" : oR.value1;
        o.v2 = (oR.value2 === undefined || oR.value2 === null) ? "" : oR.value2;
        o.excl = !!oR.exclude;
      }
      return o;
    });
  };

  // tokenDizisi çıktısından token'ları kur (eskiler silinir). range'li olanlara data("range") konur — `keyField` ŞART: ValueHelpDialog
  // `setTokens(oMI.getTokens())` ile Koşul sekmesini doğru göstersin. `_syncTokens`'ı ÇAĞIRMAZ (ui>/filter/ranges yazımı uygulamaya özgü).
  SecimVaryanti.tokenKur = function (oMultiInput, aDizi, sKeyField) {
    oMultiInput.removeAllTokens();
    (Array.isArray(aDizi) ? aDizi : []).forEach(function (o) {
      if (!o || typeof o !== "object" || o.key === undefined || o.key === null) {
        Log.warning("Geçersiz token girdisi atlandı: " + JSON.stringify(o), undefined, LOG_BILESEN);
        return;
      }
      var oTok = new Token({ key: String(o.key), text: (o.text === undefined || o.text === null) ? String(o.key) : String(o.text) });
      if (o.op !== undefined) {
        oTok.data("range", { exclude: !!o.excl, operation: o.op, keyField: sKeyField, value1: o.v1, value2: o.v2 });
      }
      oMultiInput.addToken(oTok);
    });
  };

  return SecimVaryanti;
});
