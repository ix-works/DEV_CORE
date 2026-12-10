sap.ui.define([
  "sap/ui/base/Object",
  "sap/m/Label",
  "sap/m/Input",
  "sap/m/CheckBox",
  "sap/m/Button",
  "sap/m/Dialog",
  "sap/m/HBox",
  "sap/m/VBox",
  "sap/m/ScrollContainer",
  "sap/m/ToggleButton",
  "sap/m/MessageBox",
  "sap/m/MessageToast",
  "sap/m/MessageStrip",
  "sap/m/Table",
  "sap/m/Column",
  "sap/m/ColumnListItem",
  "sap/m/Text",
  "sap/ui/model/json/JSONModel",
  "sap/ui/core/Lib"
], function (BaseObject, Label, Input, CheckBox, Button, Dialog, HBox, VBox, ScrollContainer, ToggleButton,
             MessageBox, MessageToast, MessageStrip, Table, Column, ColumnListItem, Text, JSONModel, Lib) {
  "use strict";

  // ============================================================================================
  // VaryantPenceresi — varyant listesi + düğmeler + ad penceresi (kütüphane TS'i §21.3 S2).
  // TablePersonalizer'dan ÇIKARILDI (1.4.0, refaktör — davranış 1.3.0 ile aynı). YÜK-BAĞIMSIZDIR: varyantın içeriğini (düzen / seçim)
  // bilmez; tüketici iki işlev verir. Servis çağrıları VaryantServisi'ndedir.
  //
  //   var oPen = new VaryantPenceresi({
  //     sahip: <sap.ui.core.Control>,        // ad penceresi bunun bağımlısı olarak açılır (addDependent)
  //     servis: <VaryantServisi>,
  //     configUret: function (vMevcut|null, ekDeger) → string,   // Kaydet / Farklı Kaydet'te sunucuya yazılacak Config (JSON metni).
  //                                          // vMevcut = üzerine yazılan kayıt (Kaydet / aynı adlı kendi varyantı) ya da null (yeni); ekDeger = ekAlanlar.oku().deger
  //                                          // (ad penceresi açıldıysa; Kaydet'te undefined). Düzen tüketicisi argümanları yok sayar.
  //     configUygula: function (v|null),     // varyant uygulanınca (v = kayıt; null = Standart) — Yeniden Uygula / liste seçimi / silme sonrası Standart.
  //                                          // `false` dönerse varyant UYGULANMADI demektir: etkin varyant eski hâlinde kalır (ör. bozuk Config); başka değer = uygulandı.
  //     meshgul: function () → Control,      // yazma sırasında meşgul gösterilecek pencere (isteğe bağlı; tembel okunur)
  //     metinler: { "<mantıksal anahtar>": "<bundle anahtarı>" },  // isteğe bağlı; varsayılan = aynı anahtar (`var.*`)
  //     ekAlanlar: {                         // isteğe bağlı (1.4.0, seçim varyantı: "tarih davranışı" bölümü) — Farklı Kaydet / Düzenle ad penceresine ek bölüm
  //       olustur: function (vMevcut|null) → { icerik: Control|null, oku: function () → { gecerli: bool, deger: * } },
  //       duzenleConfig: function (vMevcut, ekDeger) → string|null    // Düzenle: kayıtlı Config'in ek bölüm kısmını yeniden yazar; null = Config değişmedi
  //     },
  //     aktifDegisti: function (v|null),     // isteğe bağlı: etkin varyant (ya da adı) değişince — etiket güncellemesi için; null = Standart
  //     varsayilanKapi: function () → bool   // isteğe bağlı: ★ varsayılanı uygulamadan hemen önce sorulur; false → ★ uygulanmaz (kullanıcı bu arada ekrana yazdı)
  //     (Farklı Kaydet'te `ekAlanlar.olustur` ETKİN varyantla (yoksa null) çağrılır; Düzenle'de düzenlenen varyantla)
  //   });
  //   var oKutu = oPen.olustur();   // varyant bölümü (VBox) — tüketicinin penceresine konur;  oPen.yenile() · oPen.yenidenOku() · oPen.baslat()
  //
  // Standart varyant anahtarı `__std__`. Düğme durumları YALNIZ kolaylıktır: kurallar sunucuda.
  // ============================================================================================

  return BaseObject.extend("com.example.sd.reuse.util.VaryantPenceresi", {

    constructor: function (opts) {
      this._t = opts.sahip;
      this._svc = opts.servis;
      this._configUret = opts.configUret;
      this._configUygula = opts.configUygula;
      this._meshgul = (typeof opts.meshgul === "function") ? opts.meshgul : function () { return null; };
      this._metinler = opts.metinler || {};
      this._ek = opts.ekAlanlar || null;
      this._aktifDegisti = (typeof opts.aktifDegisti === "function") ? opts.aktifDegisti : null;
      this._varsayilanKapi = (typeof opts.varsayilanKapi === "function") ? opts.varsayilanKapi : null;
      this._t18 = Lib.getResourceBundleFor("com.example.sd.reuse");
      // O an uygulanmış varyantın UUID'i (null = Standart).
      this._aktifVaryant = null;
      var that = this;
      this._svc.yenilemeDinle(function () { that.yenile(); });
    },

    _txt: function (s) { return this._t18 ? this._t18.getText(this._metinler[s] || s) : s; },
    _txtA: function (s, a) { return this._t18 ? this._t18.getText(this._metinler[s] || s, a) : s; },

    // Pencere sahibi, varyantları servisten yükler; bu tarayıcıda varsayılan işaretli varyant varsa uygular (async). Promise döner (tüketici beklemek
    // zorunda değil; düzen tüketicisi yok sayar).
    baslat: function () {
      var that = this, oSvc = this._svc;
      if (!oSvc.servisVar()) { return Promise.resolve(); }
      return oSvc.oku().then(function (map) {
        if (!map) {
          MessageToast.show(that._txtA("var.err.read", [oSvc.hata()]), { duration: 6000 });
          that.yenile();
          return;
        }
        // Varsayılan varyant = bu tarayıcıda işaretlenen; listede (görünür kümede) yoksa yok sayılır.
        var sDef = oSvc.varsayilanOku();
        var oDef = sDef ? map[sDef] : null;
        // Kapı (isteğe bağlı): okuma sürerken kullanıcı ekrana yazdıysa ★ onun girdisini EZMEZ (TS §21.8-3).
        if (oDef && (!that._varsayilanKapi || that._varsayilanKapi())) {
          that._aktifAyarla(oDef.uuid);             // seçim listesi bunu gösterir (_seciliAnahtar); uygula() ile aynı sıra (önce etkin, sonra uygula)
          if (that._configUygula(oDef) === false) { that._aktifAyarla(null); }   // uygulanamadı (bozuk Config): Standart kalır
        }
        that.yenile();
      });
    },

    // Etkin varyantı değiştir + (isteğe bağlı) tüketiciye bildir. null = Standart.
    _aktifAyarla: function (sUuid) {
      this._aktifVaryant = sUuid || null;
      this._etiketBildir();
    },
    _etiketBildir: function () {
      if (this._aktifDegisti) { this._aktifDegisti(this._seciliVaryant()); }
    },
    // Tüketici ekranı kendisi Standart'a döndürdüğünde (ör. Temizle) etkin varyantı da Standart yap; ★ (localStorage) DOKUNULMAZ.
    aktifiTemizle: function () {
      this._aktifAyarla(null);
      this.yenile();
    },

    // Pencere yeniden açılırken: sunucudan yeniden oku, listeyi tazele.
    yenidenOku: function () {
      var that = this;
      return this._svc.oku().then(function () { that.yenile(); });
    },

    // Pencere açılınca listede seçili görünecek anahtar: o an UYGULANMIŞ varyant (açılışta varsayılan), yoksa Standart.
    _seciliAnahtar: function () {
      var sKey = this._aktifVaryant;
      return (sKey && this._svc.varyantlar()[sKey]) ? sKey : "__std__";
    },
    _seciliVaryant: function () {
      var sKey = this._seciliAnahtar();
      return sKey === "__std__" ? null : this._svc.varyantlar()[sKey];
    },

    // ── Varyant listesi (tablo) ──
    _listeSatirlari: function () {
      var that = this, sDef = this._svc.varsayilanOku(), o = this._svc.varyantlar();
      var a = [{ key: "__std__", ad: this._txt("var.standard"), tur: "", kaydeden: "", degistiren: "" }];
      Object.keys(o).map(function (k) { return o[k]; })
        .sort(function (x, y) { return String(x.name).localeCompare(String(y.name), "tr"); })
        .forEach(function (v) {
          a.push({
            key: v.uuid,
            ad: v.uuid === sDef ? (v.name + " ★") : v.name,        // ★ = bu tarayıcıda varsayılan
            tur: that._txt(v.shared ? "var.typeShared" : "var.typePrivate"),
            kaydeden: v.owner,
            degistiren: v.changedBy
          });
        });
      return a;
    },

    yenile: function () {
      this._etiketBildir();                       // pencere hiç açılmamış olsa da etiket güncel kalır (yeniden adlandırma / silinme sonrası)
      if (!this._listeModel || !this._varTable) { return; }
      this._listeModel.setProperty("/items", this._listeSatirlari());
      var sKey = this._seciliAnahtar();
      this._varTable.getItems().forEach(function (oIt) {
        var oCtx = oIt.getBindingContext("vl");
        if (oCtx && oCtx.getProperty("key") === sKey) { this._varTable.setSelectedItem(oIt); }
      }, this);
      if (this._varStrip) {
        this._varStrip.setVisible(!!this._svc.hata());
        this._varStrip.setText(this._svc.hata() ? this._txtA("var.err.read", [this._svc.hata()]) : "");
      }
      this._dugmeleriGuncelle();
    },

    // Düğme durumları — YALNIZ kolaylık: kurallar sunucuda; ekran reddi önceden göstermek için pasifler.
    _dugmeleriGuncelle: function () {
      if (!this._btnKaydet) { return; }
      var v = this._seciliVaryant(), bYaz = this._svc.yazilabilir();      // ilk okuma bitmeden / okuma hatasında yazma yok
      var bBenim = v ? this._svc.benimMi(v) : null;
      this._btnKaydet.setEnabled(bYaz && !!v);                          // Standart seçiliyken pasif
      this._btnFarkli.setEnabled(bYaz);
      this._btnDuzenle.setEnabled(bYaz && !!v && bBenim !== false);     // ad + Bana özel yalnız kaydedene (sahiplik kuralı sunucuda)
      this._btnSil.setEnabled(bYaz && !!v && bBenim !== false);         // silme yalnız kaydedene
      this._defaultBtn.setEnabled(!!v);
      this._defaultBtn.setPressed(!!v && this._svc.varsayilanOku() === v.uuid);
      var sInfo = "";
      if (v && v.shared && bBenim === false) { sInfo = this._txtA("var.info.foreign", [v.owner]); }
      this._varBilgi.setText(sInfo);
      this._varBilgi.setVisible(!!sInfo);
    },

    // Bir varyantı uygula (sKey = uuid | "__std__"); null/Standart → configUygula(null).
    uygula: function (sKey) {
      var v = (sKey && sKey !== "__std__") ? this._svc.varyantlar()[sKey] : null;
      var sOnce = this._aktifVaryant;
      this._aktifAyarla(v ? v.uuid : null);
      if (this._configUygula(v) === false) {      // uygulanamadı (ör. bozuk Config): etkin varyant DEĞİŞMEZ, liste eski seçime döner
        this._aktifAyarla(sOnce);
        this.yenile();
        return;
      }
      this._dugmeleriGuncelle();
    },

    // "Kaydet" → SEÇİLİ varyantın düzenini (Config) güncelle. Genel varyantta kaydeden olmayan da yapabilir (kural sunucuda).
    _kaydet: function () {
      var that = this, v = this._seciliVaryant();
      if (!v) { return; }
      var sConfig = this._configUret(v);
      this._svc.yaz(function () { return that._svc.guncelle(v, { Config: sConfig }); }, function () {
        MessageToast.show(that._txtA("var.savedToast", [v.name]));
      }, this._meshgul());
    },

    // Ad + "Bana özel" giriş penceresi (Farklı Kaydet ve Düzenle ortak). mO: {title, ad, ozel, v?, onSave(sAd, bOzel, oDlg, ekDeger)}.
    // `ekAlanlar` verilmişse (seçim varyantı) ad/"Bana özel"in altına ek bölüm konur; geçersizse pencere kapanmaz (bölüm kendi hatasını gösterir).
    _adDialogu: function (mO) {
      var that = this, iMax = this._svc.adUzunluk();
      var oInput = new Input({ width: "100%", value: mO.ad || "", placeholder: this._txt("var.name"), maxLength: iMax });
      var oCb = new CheckBox({ text: this._txt("var.private"), selected: mO.ozel !== false });
      var oEk = this._ek ? this._ek.olustur(mO.v || null) : null;
      var aOge = [
        new Label({ text: this._txt("var.name") }), oInput, oCb,
        new Text({ text: this._txt("var.privateHint") }).addStyleClass("sapUiTinyMarginTop")
      ];
      if (oEk && oEk.icerik) { aOge.push(oEk.icerik); }
      var oDlg = new Dialog({
        title: mO.title,
        contentWidth: oEk && oEk.icerik ? "30rem" : "24rem",
        content: [ new VBox({ items: aOge }).addStyleClass("sapUiSmallMargin") ],
        beginButton: new Button({
          text: this._txt("var.save"),
          type: "Emphasized",
          press: function () {
            var sName = (oInput.getValue() || "").trim();
            if (!sName || sName === "__std__" || sName.length > iMax) {
              oInput.setValueState("Error");
              oInput.setValueStateText(that._txt("var.nameInvalid"));
              return;
            }
            oInput.setValueState("None");
            var oEkSonuc = oEk ? oEk.oku() : null;
            if (oEkSonuc && !oEkSonuc.gecerli) { return; }
            mO.onSave(sName, oCb.getSelected(), oDlg, oEkSonuc ? oEkSonuc.deger : undefined);
          }
        }),
        endButton: new Button({ text: this._txt("flt.close"), press: function () { oDlg.close(); } }),
        afterClose: function () { oDlg.destroy(); }
      });
      this._t.addDependent(oDlg);
      oDlg.open();
    },

    // "Farklı Kaydet" → yeni varyant (Config = MEVCUT düzen). "Bana özel" varsayılan İŞARETLİ.
    // Aynı ad benim varyantım ise üzerine yazılır (onayla); ad çakışması kuralı SUNUCUDA — mesajı gösterilir.
    _openSaveVariantDialog: function () {
      var that = this, oSvc = this._svc;
      this._adDialogu({
        // `v` = etkin varyant: ek bölüm (seçim varyantında tarih davranışı) onun kuralıyla AÇILIR — kendi dinamik varyantının üzerine yazınca kural
        // sessizce "Sabit"e dönmesin. Etkin varyant yoksa (Standart) `null` → bölüm "Sabit" ile açılır. `ekAlanlar` yoksa kullanılmaz.
        title: this._txt("var.saveAs"), ad: "", ozel: true, v: this._seciliVaryant(),
        onSave: function (sName, bOzel, oDlg, oEk) {
          var oMevcut = oSvc.adlaBul(sName);
          if (oMevcut && oSvc.benimMi(oMevcut) === false) { oMevcut = null; }   // başkasının varyantı ezilemez: yeni kayıt dene, sunucu reddeder
          var sConfig = that._configUret(oMevcut, oEk);
          var fnKaydet = function () {
            var fnIstek = oMevcut
              // Üzerine yazmada mevcut varyantın TÜRÜ (özel/genel) KORUNUR: IsShared gönderilmez, yalnız Config. Tür değişimi Düzenle'nin işi.
              ? function () { return oSvc.guncelle(oMevcut, { Config: sConfig }); }
              : function () { return oSvc.yarat(sName, bOzel, sConfig); };
            oSvc.yaz(fnIstek, function () {
              var v = oSvc.adlaBul(sName);
              if (v) { that._aktifAyarla(v.uuid); }                                     // kaydedilen = şu anki düzen
              oDlg.close();
              MessageToast.show(that._txtA("var.savedToast", [v ? v.name : sName]));   // BE adı BÜYÜK harfle saklar → sunucudaki ad
            }, oDlg);
          };
          if (oMevcut) {
            MessageBox.confirm(that._txtA("var.overwrite", [sName]) + "\n\n" + that._txt("var.overwriteKeep"), {
              title: that._txt("var.saveAs"),
              onClose: function (a) { if (a === MessageBox.Action.OK) { fnKaydet(); } }
            });
          } else {
            fnKaydet();
          }
        }
      });
    },

    // "Düzenle" → yalnız kaydedene açık: ad + "Bana özel". Yalnız DEĞİŞEN alanlar gönderilir.
    _openEditVariantDialog: function () {
      var that = this, oSvc = this._svc, v = this._seciliVaryant();
      if (!v) { return; }
      this._adDialogu({
        title: this._txt("var.editTitle"), ad: v.name, ozel: !v.shared, v: v,
        onSave: function (sName, bOzel, oDlg, oEk) {
          var oPayload = {};
          if (sName !== v.name) { oPayload.VariantName = sName; }
          if (!bOzel !== v.shared) { oPayload.IsShared = !bOzel; }
          if (that._ek && oEk !== undefined) {                                       // ek bölüm (tarih davranışı) değiştiyse Config yeniden yazılır
            var sYeni = that._ek.duzenleConfig(v, oEk);
            if (sYeni !== null && sYeni !== undefined && sYeni !== v.config) { oPayload.Config = sYeni; }
          }
          if (!Object.keys(oPayload).length) { oDlg.close(); return; }
          oSvc.yaz(function () { return oSvc.guncelle(v, oPayload); }, function () {
            oDlg.close();
            var vYeni = oSvc.adlaBul(sName);
            MessageToast.show(that._txtA("var.editedToast", [vYeni ? vYeni.name : sName]));
          }, oDlg, function () { oDlg.close(); });                                   // 404: varyant yok → düzenlenecek bir şey kalmadı, pencere kapanır
        }
      });
    },

    // "Varsayılan Yap" → bu tarayıcıda varsayılan (localStorage). Basılı varyantta tekrar basmak varsayılanı kaldırır.
    _varsayilanDegistir: function () {
      var v = this._seciliVaryant();
      if (!v) { this._dugmeleriGuncelle(); return; }
      var bKaldir = (this._svc.varsayilanOku() === v.uuid);
      if (this._svc.varsayilanYaz(bKaldir ? null : v.uuid)) {
        MessageToast.show(this._txtA(bKaldir ? "var.defaultCleared" : "var.defaultSet", [v.name]));
      } else {
        MessageBox.error(this._txt("var.err.defaultStore"), { title: this._txt("var.err.title") });
      }
      this.yenile();
    },

    _deleteVariant: function () {
      var that = this, oSvc = this._svc, v = this._seciliVaryant();
      if (!v) { return; }
      MessageBox.confirm(this._txtA("var.deleteConfirm", [v.name]), {
        title: this._txt("var.delete"),
        onClose: function (a) {
          if (a !== MessageBox.Action.OK) { return; }
          oSvc.yaz(function () { return oSvc.sil(v); }, function () {
            if (oSvc.varsayilanOku() === v.uuid) { oSvc.varsayilanYaz(null); }
            that.uygula("__std__");
            MessageToast.show(that._txtA("var.deletedToast", [v.name]));
          }, that._meshgul(), function () {
            // 404: varyant zaten silinmiş → başarıdaki son durumun aynısı (varsayılanı temizle + Standart düzen); liste yaz()'da yenilenir
            if (oSvc.varsayilanOku() === v.uuid) { oSvc.varsayilanYaz(null); }
            that.uygula("__std__");
          });
        }
      });
    },

    // Varyant bölümü: (okuma hatası şeridi) + varyant listesi (SAP "varyant seç" listesi gibi: ad · tür · kaydeden · son
    // değiştiren) + düğmeler (Yeniden Uygula · Kaydet · Farklı Kaydet · Düzenle · Sil · Varsayılan Yap) + bilgi satırı.
    // Dönen VBox tüketicinin penceresine konur; pencere yaratıldıktan sonra yenile() + yenidenOku() çağrılır.
    olustur: function () {
      var that = this;
      this._listeModel = new JSONModel({ items: [] });
      this._varStrip = new MessageStrip({ type: "Error", showIcon: true, visible: false }).addStyleClass("sapUiTinyMarginBottom");
      this._varTable = new Table({
        mode: "SingleSelectMaster",
        includeItemInSelection: true,
        fixedLayout: false,
        sticky: ["ColumnHeaders"],
        columns: [
          new Column({ width: "36%", header: new Text({ text: this._txt("var.col.name") }) }),
          new Column({ width: "18%", header: new Text({ text: this._txt("var.col.type") }) }),
          new Column({ width: "23%", header: new Text({ text: this._txt("var.col.owner") }) }),
          new Column({ width: "23%", header: new Text({ text: this._txt("var.col.changedBy") }) })
        ],
        selectionChange: function (oEv) {
          var oIt = oEv.getParameter("listItem");
          if (oIt) { that.uygula(oIt.getBindingContext("vl").getProperty("key")); }
        }
      });
      this._varTable.setModel(this._listeModel, "vl");
      this._varTable.bindItems({
        path: "vl>/items",
        template: new ColumnListItem({
          cells: [
            new Text({ text: "{vl>ad}" }), new Text({ text: "{vl>tur}" }),
            new Text({ text: "{vl>kaydeden}" }), new Text({ text: "{vl>degistiren}" })
          ]
        })
      });
      // Yeniden uygula (kardeş uygulama deseni): seçili satırı AYNEN yeniden seçmek `selectionChange` doğurmaz ⇒ düzen elle bozulduktan sonra geri
      // getirilemezdi. Düğme seçili anahtarı KOŞULSUZ yeniden uygular (Standart dahil); varyant kaydı yazılmaz; toplam durumu değişirse toplam/liste yeniden okunabilir.
      this._btnYenidenUygula = new Button({
        icon: "sap-icon://refresh", text: this._txt("var.reapply"), tooltip: this._txt("var.reapply"),
        press: function () { that.uygula(that._seciliAnahtar()); }
      }).addStyleClass("sapUiTinyMarginEnd");
      this._btnKaydet = new Button({
        icon: "sap-icon://save", text: this._txt("var.save"), tooltip: this._txt("var.saveTip"), enabled: false,
        press: function () { that._kaydet(); }
      }).addStyleClass("sapUiTinyMarginEnd");
      this._btnFarkli = new Button({
        icon: "sap-icon://duplicate", text: this._txt("var.saveAs"), tooltip: this._txt("var.saveAs"), enabled: false,
        press: function () { that._openSaveVariantDialog(); }
      }).addStyleClass("sapUiTinyMarginEnd");
      this._btnDuzenle = new Button({
        icon: "sap-icon://edit", text: this._txt("var.edit"), tooltip: this._txt("var.editTip"), enabled: false,
        press: function () { that._openEditVariantDialog(); }
      }).addStyleClass("sapUiTinyMarginEnd");
      this._btnSil = new Button({
        icon: "sap-icon://delete", text: this._txt("var.delete"), tooltip: this._txt("var.deleteTip"), enabled: false,
        press: function () { that._deleteVariant(); }
      }).addStyleClass("sapUiTinyMarginEnd");
      this._defaultBtn = new ToggleButton({
        icon: "sap-icon://favorite", text: this._txt("var.setDefault"), tooltip: this._txt("var.setDefaultTip"), enabled: false,
        press: function () { that._varsayilanDegistir(); }
      });
      this._varBilgi = new Text({ visible: false }).addStyleClass("sapUiTinyMarginTop");
      return new VBox({
        items: [
          this._varStrip,
          new Label({ text: this._txt("var.label") }),
          new ScrollContainer({ vertical: true, horizontal: false, height: "10rem", width: "100%", content: [this._varTable] }),
          new HBox({
            wrap: "Wrap",                            // dar pencerede düğmeler kesilmesin
            items: [this._btnYenidenUygula, this._btnKaydet, this._btnFarkli, this._btnDuzenle, this._btnSil, this._defaultBtn]
          }).addStyleClass("sapUiTinyMarginTop"),
          this._varBilgi
        ]
      }).addStyleClass("sapUiTinyMarginBottom");
    },

    destroy: function () {
      if (this._listeModel) { this._listeModel.destroy(); this._listeModel = null; }
      BaseObject.prototype.destroy.apply(this, arguments);
    }
  });
});
