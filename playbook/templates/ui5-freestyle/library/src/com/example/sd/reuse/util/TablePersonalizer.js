sap.ui.define([
  "sap/ui/base/Object",
  "sap/ui/model/Filter",
  "sap/m/CheckBox",
  "sap/m/Button",
  "sap/m/Dialog",
  "sap/m/HBox",
  "sap/m/VBox",
  "sap/m/SearchField",
  "sap/m/ScrollContainer",
  "sap/m/MessageToast",
  "sap/base/Log",
  "./ColumnFilterParser",
  "sap/ui/unified/MenuItem",
  "./KolonFiltrePenceresi",
  "sap/ui/core/Lib",
  "./VaryantServisi",
  "./VaryantPenceresi"
], function (BaseObject, Filter, CheckBox, Button, Dialog, HBox, VBox,
             SearchField, ScrollContainer, MessageToast,
             Log, ColumnFilterParser, MenuItem, KolonFiltrePenceresi, Lib, VaryantServisi, VaryantPenceresi) {
  "use strict";

  // ============================================================================================
  // TablePersonalizer — sap.ui.table.Table (grid / ALV-tarzı) kişiselleştirme (std/03 §10.0 + §16, ADR 0008)
  // Çekirdek şablondan göç (kütüphane TS §5.1): kolon filtresi ColumnFilterParser (KR-025…KR-029). Metinler kütüphane bundle'ından gelir.
  //  - Sort/Filter: GRID'in NATIVE kolon menüsünden (sortProperty/filterProperty) → custom kolon menüsü YOK.
  //    Kolon menüsüne yalnız "Filtre…" öğesi eklenir (kolon filtresi seçim penceresi, FR-023): bkz. _onMenuAc.
  //  - "Kolonlar" göster/gizle penceresi (arama + tümünü seç/kaldır + kaydırma) + varyant bölümü (1.4.0: util/VaryantServisi + util/VaryantPenceresi'ne çıkarıldı;
  //    TablePersonalizer yalnız düzen (cols/tot) yükünü sağlar: configUret / configUygula).
  //  - DB varyant: Config = TAM layout { cols: [ {key, visible, width, index} ] }.
  //  - Excel export için kolon listesi (getColumnsForExport).
  //
  // Kullanım:
  //   new TablePersonalizer({
  //     table: oGrid, persoKey: "<RAPOR_ANAHTARI>",
  //     columns: [{ key, path, colId, text, type: "string"|"numeric"|"date"|"time" }],
  //     baseFilters: function () { return [ ...seçim ekranı süzgeçleri... ]; },
  //     defaultHidden: ["<key>"],                       // isteğe bağlı: başlangıçta gizli kolonlar
  //     onColumnFilterChange: function (sProp, oFilter|null) → boolean|void   // isteğe bağlı: Filtre…/kutudan uygulama (Filter) ya da kaldırma (null) sonrası,
  //                                                     // süzme ÖNCESİ çağrılır; `true` → kütüphane süzmeyi ATLAR (tüketici zaten yeniden bağladı); `false`/yok → bugünkü akış;
  //                                                     // kanca hata fırlatırsa Log.error + süzme normal uygulanır. resetColumnFilters / refreshFilters / varyant yükleme çağırmaz.
  //   columns[] ek (isteğe bağlı) alanlar: int: true (numeric — kesirli kolon filtresi reddedilir),
  //     etiketEki: "(%)" (Excel başlığı = text + " " + etiketEki; ekran başlığı değişmez). `type` ∉ {string,numeric,date,time,boolean} olan kolon Excel'e girmez.
  //     (1.3.0) type: "boolean" (H8: Excel Boolean hücresi, görünüm Evet/Hayır — ekran başka metin gösteriyorsa boolMetin: [doğruMetni, yanlışMetni]; kolon filtresi YOK) · filterExpand: function(sTerim): string[] (H9: kolon filtresi İÇERİR koşulunu terim kümesine OR'lar) ·
  //     scale: <n> (H12: Excel Number kolonunda ondalık hane; yoksa General) · excel: [{label, property, kind, scale?}] (H13: yığılı hücre → Excel'de ayrık kolonlar) ·
  //     araToplamYok: true (ToplamYoneticisi'ne — ara toplam kırılımı/Genel Toplam etiketi için uygun değil).
  //     variantService: { serviceUrl, entitySet, nameMaxLen }   // isteğe bağlı: kütüphane varsayılanı (Config.VARYANT_SERVISI) alan alan ezilir; localStorage yedeği YOK
  //   });
  //
  // VARYANT SERVİSİ (ZSD000_UI_VARIANT_O2) — "Bana özel / genel varyant":
  //   Sunucu: kendi varyantlarım + tüm genel varyantlar. Kurallar SUNUCUDA (kaydeden dışı ad/Bana özel/silme reddi ve ad çakışması
  //   HTTP 400 (BE on-save; 403 yalnız genel yedek)); ekrandaki pasif düğmeler yalnız kolaylıktır. ETAG bugün KAPALI (canlı
  //   $metadata'da ConcurrencyMode yok) ⇒ eşzamanlı değişiklik koruması YOK (son kaydeden geçer); 412/428 dalı yalnız BE etag'i
  //   yeniden açarsa çalışır. Ad BE'de BÜYÜK harfle saklanır (UpperCase). Sunucu reddi/hatası MESAJ olarak
  //   gösterilir; localStorage'a sessiz düşüş YOKTUR. Varsayılan varyant TARAYICIDA (localStorage, UUID) tutulur;
  //   sunucudaki IsDefault bu uygulamada kullanılmaz.
  //
  // Sürüm: kütüphane tabanı ≥ 1.120 (1.114.10'da `Lib.getResourceBundleFor` YOK — std/03 §10.0.2); kütüphanesiz gövdenin 1.71 kuralı
  // (şablon README §4) burada GEÇERLİ DEĞİLDİR. Ana modelin `aUrlParams` / `mMetadataUrlParams`
  // alanları UI5-özel alanlardır (std/03 §18.5b "bilinçli istisna") — tip korumalı okunur; alan kaybolursa eski
  // davranışa (çereze) düşer, patlamaz.
  // ============================================================================================

  var LOG_BILESEN = "com.example.sd.reuse.TablePersonalizer";

  // Excel'e girebilen kolon türleri (ExcelAktar.kindToEdm bunların dışını tanımaz): başka `type` (ör. "spark" görsel kolon) Excel sütunu üretmez.
  // H8 (1.3.0): "boolean" Excel'e girer (EdmType.Boolean, trueValue/falseValue = kolonun boolMetin'i, yoksa exp.true/exp.false → Evet/Hayır); kolon filtresi kutusu/penceresi YOK (view'da `filterProperty` verilmez — Edm.Boolean'a metin süzgeci geçersiz).
  var EXCEL_TURLERI = ["string", "numeric", "date", "time", "boolean"];

  // Kolon filtresi KUTUSU doğrulama hatası (ColumnFilterParser.kutuDugumu neden) → [önceki filtre yokken, önceki filtre korunurken] i18n anahtarı.
  // Kept varyantı {1} (önceki filtre) taşır; "zaman" saat kolonunda geçersiz saat; "kosulYazimi" kutuya koşul yazımıdır (AK-7: koşullar yalnız Filtre… penceresinden).
  var HATA_MESAJ = {
    "sayi":   ["flt.numberInvalid", "flt.numberInvalidKept"],
    "tamsayi": ["kfp.intOnly", "kfp.intOnlyKept"],
    "tarih":  ["flt.dateInvalid", "flt.dateInvalidKept"],
    "zaman":  ["flt.timeInvalid", "flt.timeInvalidKept"],
    "kosulYazimi": ["flt.boxCondition", "flt.boxConditionKept"]
  };

  return BaseObject.extend("com.example.sd.reuse.util.TablePersonalizer", {

    constructor: function (opts) {
      this._t = opts.table;                      // sap.ui.table.Table
      this._key = opts.persoKey;
      this._cols = opts.columns;                 // [{key,path,colId,text,type}]
      // Metin kaynağı = kütüphane bundle'ı (TS §5, K-T07): kalkan `bundle` / `itemsPath` seçenekleri verilirse yok sayılır + uyarı.
      if (opts.bundle || opts.itemsPath) {
        Log.warning("`bundle` / `itemsPath` seçenekleri kütüphanede yok sayılır (metinler kütüphane bundle'ından gelir; itemsPath okunmuyordu); tüketici satırlarını silin.",
          "persoKey=" + opts.persoKey, LOG_BILESEN);
      }
      this._t18 = Lib.getResourceBundleFor("com.example.sd.reuse");
      this._baseFilters = opts.baseFilters || function () { return []; };
      this._kolonFiltreKanca = (typeof opts.onColumnFilterChange === "function") ? opts.onColumnFilterChange : null;

      // Varyant servisi + penceresi (1.4.0: VaryantServisi / VaryantPenceresi'ne çıkarıldı; davranış 1.3.0 ile aynı).
      // Servis parametresi: kütüphane varsayılanı (Config.VARYANT_SERVISI) + `opts.variantService` alan alan ezmesi (TS §5.1.5).
      var that = this;
      this._varServis = new VaryantServisi({
        sahip: this._t, reportId: this._key, servis: opts.variantService,
        configCoz: function (sConfig) { return { cols: that._configToLayout(sConfig), tot: that._configToTot(sConfig) }; }
      });
      this._varPen = new VaryantPenceresi({
        sahip: this._t, servis: this._varServis,
        configUret: function () { return that._layoutToConfig(that._readCurrentLayout()); },
        configUygula: function (v) { that._applyLayout(v && v.cols ? v.cols : [], v ? v.tot : null); },
        meshgul: function () { return that._colDlg; }
      });
      // key → sap.ui.table.Column eşlemesi
      this._colById = {};
      var aC = this._t.getColumns();
      this._cols.forEach(function (m) {
        this._colById[m.key] = aC.filter(function (c) {
          return c.getId().split("--").pop() === m.colId;
        })[0];
      }, this);

      // Başlangıçta gizli kolonlar: kayıtlı durum/varyant yoksa ve "Standart" varyantta gizli kalır.
      this._defHidden = {};
      (opts.defaultHidden || []).forEach(function (k) { this._defHidden[k] = true; }, this);

      var st = this._load();
      this._hidden = (st && st.hidden) || Object.assign({}, this._defHidden);     // { key:true }

      // Aktif kolon-başlığı filtreleri: { <filterProperty>: sap.ui.model.Filter }
      this._colFilters = {};
      // Uygulanmakta olan kolon filtresinin kullanıcı metni: { <filterProperty>: "<metin>" } (geçersiz girişte geri çekilir)
      this._colFilterText = {};
      // Aynı kolon filtrelerinin türü + ANLAMSAL imzası: { <filterProperty>: { tur, metin } } — yalnız imza (kolonImzasi) için kullanılır:
      // metin = ColumnFilterParser.imza(düğüm) (yazılan metin DEĞİL: aynı anlamlı girişler aynı imzayı verir). JSON modunda yükleme
      // imzasıyla karşılaştırılır (değişen kümede sunucudan yeniden yükleme); OData Filter nesnesiyle HER ZAMAN birlikte güncellenir.
      this._colNodes = {};
      // Kolon filtresi koşulu: { <filterProperty>: { kosul:{op,v,v2}, tur } } — Filtre… penceresinin DOLU açılması için (kutu düz araması da
      // buraya yazılır: metin → İçerir, sayı/tarih/saat → Eşittir). Varyanta YAZILMAZ (lider kararı D1, 15.11.2026).
      this._colKosul = {};
      // Toplam / ara toplam yöneticisi (util/ToplamYoneticisi; isteğe bağlı). Varsa süzgeç/varyant/kolon görünürlüğü ona bildirilir.
      this._toplam = null;


      this._applyVisibility();

      // Kolon menüsüne "Filtre…" öğesi (kolon filtresi seçim penceresi): menü her açılmadan ÖNCE columnMenuOpen ateşlenir (_onMenuAc).
      this._cols.forEach(function (m) {
        var oCol = this._colById[m.key];
        if (oCol) { oCol.attachColumnMenuOpen(this._onMenuAc, this); }
      }, this);

      // Grid NATIVE kolon filtresi → util/ColumnFilterParser (substringof ailesi backend'de harf-duyarsız).
      // caseSensitive parametresi VERİLMEZ (FE-32: gateway toupper/tolower'ı reddeder, HTTP 400).
      this._t.attachFilter(this._onColumnFilter, this);

      // Varyantları servisten yükle; bu tarayıcıda varsayılan işaretli varyant varsa uygula (async).
      this._varPen.baslat();
    },

    // ── kolon menüsüne "Filtre…" öğesi (FR-023) ──
    // Menü UI5'in yerleşik sap.ui.table.ColumnMenu'sudur (LegacyColumnMenuAdapter kurar; AnalyticalTable'da AnalyticalColumnMenu — ortak
    // _addFilterMenuItem). Öğe, kutunun (MenuTextFieldItem "Filtre") HEMEN ALTINA eklenir: menünün `_addFilterMenuItem` metodu bu menü
    // örneğinde sarılır. Sarma `columnMenuOpen` olayında (menü açılmadan önce, ilk açılışta öğeler henüz kurulmamıştır) bir kez yapılır;
    // menü yeniden kurulduğunda (_invalidate) sarılmış metot yeniden çağrılır ⇒ öğe kalıcıdır.
    // ⚠ ÖZEL UI5 metodu (`_addFilterMenuItem`, `_invalidate`): yama sürümünde değişirse "Filtre…" görünmez ve kolon filtresinde KOŞULA
    // ERİŞİLEMEZ (kutu yalnız düz aramadır, AK-7) — bu yüzden sürüm ilk açılışta loglanır ve öğenin menüde olup olmadığı açılıştan sonra
    // denetlenir (yoksa Log.error). TS risk R-1.
    _onMenuAc: function (oEvent) {
      var that = this, oCol = oEvent.getSource(), oMenu = oEvent.getParameter("menu");
      var sSurum = (window.sap && window.sap.ui) ? window.sap.ui.version : "?";
      if (!this._surumLoglandi) {
        this._surumLoglandi = true;
        Log.info("UI5 sürümü: " + sSurum + " — kolon menüsü 'Filtre…' öğesi kuruluyor.", "persoKey=" + this._key, LOG_BILESEN);
      }
      if (!oMenu) { return; }
      if (!oMenu.__kfpSarildi) {
        var fnOrj = oMenu._addFilterMenuItem;
        if (typeof fnOrj !== "function") {
          Log.error("Kolon menüsünde _addFilterMenuItem yok — 'Filtre…' öğesi KURULAMADI; kolon filtresinde koşul seçilemez. UI5 " + sSurum,
            "persoKey=" + this._key, LOG_BILESEN);
          return;
        }
        oMenu._addFilterMenuItem = function () {
          fnOrj.apply(this, arguments);
          if (oCol.getFilterProperty() && oCol.getShowFilterMenuEntry()) {      // = kutunun görünme koşulu (Column.isFilterableByMenu)
            this.addItem(new MenuItem(this.getId() + "-kfp", {
              text: that._txt("kfp.menuItem"),
              icon: "sap-icon://filter",
              select: function () { that._penceredeAc(oCol); }
            }));
          }
        };
        oMenu.__kfpSarildi = true;
        if (typeof oMenu._invalidate === "function") { oMenu._invalidate(); }
      }
      // Menü açılışı bu olayın hemen ardından senkron kurulur: sonra öğenin gerçekten orada olduğunu doğrula.
      var sId = oMenu.getId() + "-kfp";
      setTimeout(function () {
        if (!oCol.getFilterProperty() || !oCol.getShowFilterMenuEntry()) { return; }
        var bVar = oMenu.getItems().some(function (oI) { return oI.getId() === sId; });
        if (!bVar) {
          Log.error("Kolon menüsünde 'Filtre…' öğesi YOK (kolon: " + oCol.getId() + "); koşul seçilemez. UI5 " + sSurum,
            "persoKey=" + that._key, LOG_BILESEN);
        }
      }, 0);
    },

    _metaByPath: function (sProp) {
      return this._cols.filter(function (m) { return m.path === sProp; })[0] || {};
    },

    // "Filtre…" → pencere. Pencere yalnız {op,tur,deger,deger2} düğümü üretir; süzgeç mevcut toFilter → _applyAllFilters akışından geçer.
    _penceredeAc: function (oCol) {
      var that = this, sProp = oCol.getFilterProperty();
      var oMeta = this._metaByPath(sProp), sTur = oMeta.type || "string";
      var oK = this._colKosul[sProp];
      KolonFiltrePenceresi.ac({
        sahip: this._t,
        bundle: this._t18,
        baslik: oMeta.text || sProp,
        tur: sTur,
        tamsayi: oMeta.int === true,
        mevcut: oK ? oK.kosul : null,
        uygula: function (oKosul, oDugum) {
          that._kosulUygula(oCol, sProp, sTur, oDugum, oKosul, that._kosulGosterim(oKosul, sTur));
        },
        kaldir: function () { that._filtreKaldir(oCol, sProp); }
      });
    },

    // Kutuda görünen okunur metin: "Eşit değil: 1010" · "Arasında: 01.11.2026 ile 30.11.2026" (tarih GG.AA.YYYY).
    _kosulGosterim: function (oKosul, sTur) {
      function deger(v) { return sTur === "date" ? String(v).split("-").reverse().join(".") : v; }
      var sOp = this._txt("kfp.op." + oKosul.op);
      return (oKosul.op === "BT")
        ? this._t18.getText("kfp.showBT", [sOp, deger(oKosul.v), deger(oKosul.v2)])
        : this._t18.getText("kfp.show", [sOp, deger(oKosul.v)]);
    },

    // Bir koşulu kolon filtresi olarak uygula (pencere ve kutu ortak yolu). sGosterim = kutuda görünecek metin.
    _kosulUygula: function (oColumn, sProp, sTur, oDugum, oKosul, sGosterim) {
      this._colFilters[sProp] = ColumnFilterParser.toFilter(sProp, oDugum, this._metaByPath(sProp).filterExpand);   // H9: meta `filterExpand` yoksa undefined ⇒ bugünkü yol
      this._colFilterText[sProp] = sGosterim;
      this._colKosul[sProp] = { kosul: oKosul, tur: sTur };
      this._colNodes[sProp] = { tur: sTur, metin: ColumnFilterParser.imza(oDugum) };
      oColumn.setFiltered(true);
      oColumn.setFilterValue(sGosterim);
      if (!this._kolonFiltreKancasi(sProp, this._colFilters[sProp])) { this._applyAllFilters(); }
    },

    _filtreKaldir: function (oColumn, sProp) {
      delete this._colFilters[sProp];
      delete this._colFilterText[sProp];
      delete this._colKosul[sProp];
      delete this._colNodes[sProp];
      oColumn.setFiltered(false);
      oColumn.setFilterValue("");
      if (!this._kolonFiltreKancasi(sProp, null)) { this._applyAllFilters(); }
    },

    // Tüketici kancası (opts.onColumnFilterChange): `true` dönerse süzme tüketicidedir (_applyAllFilters atlanır). Kanca yoksa / false / undefined → false.
    // Kanca hata fırlatırsa kullanıcının filtresi kaybolmasın: Log.error + false (süzme normal uygulanır).
    _kolonFiltreKancasi: function (sProp, oFilter) {
      if (!this._kolonFiltreKanca) { return false; }
      try {
        return this._kolonFiltreKanca(sProp, oFilter) === true;
      } catch (e) {
        Log.error("onColumnFilterChange kancası hata verdi; süzme normal uygulanıyor.", String(e && e.message || e), LOG_BILESEN);
        return false;
      }
    },

    // Kolonda (filterProperty = meta path) aktif kolon filtresi var mı.
    hasColumnFilter: function (sProp) { return !!this._colFilters[sProp]; },

    // ── grid native kolon-filtresi KUTUSU (FS KR-025/026/027; ayrıştırma util/ColumnFilterParser.kutuDugumu) ──
    // Kutu DÜZ ARAMADIR (AK-7): metinde içerir · sayı/tarih/saatte eşittir. Koşul yazımı (`=` `!` `<` `>` `*` ile başlayan, `..` ya da
    // `*` içeren) uyarı verir, filtre uygulanmaz, önceki filtre korunur. Koşullar yalnız Filtre… penceresinden verilir.
    // Kutudaki metin pencereden verilmiş koşulun gösterim metniyle aynıysa (kullanıcı değiştirmeden Enter'a bastı) HİÇBİR ŞEY yapılmaz;
    // farklı bir değer yazılırsa düz arama koşulun YERİNE geçer.
    _onColumnFilter: function (oEvent) {
      oEvent.preventDefault();
      var oColumn = oEvent.getParameter("column");
      var sValue  = oEvent.getParameter("value");
      var sProp   = oColumn.getFilterProperty();
      if (!sProp) { return; }

      var v = (sValue === null || sValue === undefined ? "" : String(sValue)).trim();
      if (v !== "" && v === this._colFilterText[sProp]) { return; }
      var oMeta = this._metaByPath(sProp), sType = oMeta.type || "string";
      var oSonuc = ColumnFilterParser.kutuDugumu(v, sType, oMeta.int === true);
      // Ayrıştırılamayan metin: kolonun ÖNCEKİ geçerli filtresi KORUNUR (binding'e dokunulmaz) ve mesaj bunu söyler.
      // Menüdeki filtre metni de uygulanmakta olan filtreye geri çekilir.
      if (!oSonuc.ok) {
        var aAnahtar = HATA_MESAJ[oSonuc.neden] || HATA_MESAJ["kosulYazimi"];
        var aGecersiz = [this._txt(aAnahtar[0]), this._txt(aAnahtar[1])];   // [önceki filtre yok, önceki filtre korundu]
        var sOnceki = this._colFilterText[sProp];
        if (this._colFilters[sProp] && sOnceki) {
          // fonksiyonlu replace: metindeki "$&" / "$1" özel değiştirme deseni sayılmasın. {1} ÖNCE: geçersiz
          // metin "{1}" içeriyorsa ikinci replace onu değiştirmesin (önceki metin geçerli olduğundan süslü parantez taşımaz).
          MessageToast.show(aGecersiz[1].replace("{1}", function () { return sOnceki; })
            .replace("{0}", function () { return v; }));
          oColumn.setFilterValue(sOnceki);
        } else {
          MessageToast.show(aGecersiz[0].replace("{0}", function () { return v; }));
          oColumn.setFilterValue("");
        }
        return;
      }
      if (oSonuc.dugum) {
        this._kosulUygula(oColumn, sProp, sType, oSonuc.dugum, oSonuc.kosul, v);
      } else {
        this._filtreKaldir(oColumn, sProp);
      }
    },

    // Base filtreler + tüm aktif kolon filtreleri → AND (tek Filter | null).
    // ⛔ Düz dizi `oBinding.filter([...])`'e verilirse UI5 AYNI path'li filtreleri OR'lar: seçim ekranı token'ı ile
    //   kolon başlığı filtresi aynı alanı süzünce süzgeç daralmak yerine GENİŞLER (bir tüketici projede canlı ölçüldü).
    //   Çözüm: tüm grupları tek AÇIK `and:true` multi-filter'a sarmak (path-bazlı otomatik gruplama uygulanmaz).
    tumSuzgec: function () {
      var aGroups = (this._baseFilters() || []).slice();
      Object.keys(this._colFilters).forEach(function (k) {
        aGroups.push(this._colFilters[k]);
      }, this);
      if (!aGroups.length) { return null; }
      return (aGroups.length === 1) ? aGroups[0] : new Filter({ filters: aGroups, and: true });
    },

    // Süzgeç değişti: toplam yöneticisi varsa (mod makinesi: OData ↔ JSON) ona devredilir, yoksa OData binding'e uygulanır.
    _applyAllFilters: function () {
      if (this._toplam) { this._toplam.suzgecDegisti(); return; }
      var oBinding = this._t.getBinding("rows");
      if (!oBinding) { return; }
      var oF = this.tumSuzgec();
      oBinding.filter(oF ? oF : [], "Application");
    },

    // ── toplam / ara toplam köprüsü (TS §2.7-d/e) ──
    setToplam: function (oToplam) { this._toplam = oToplam; },

    _imza: function (k) { return k + "\u0001" + this._colNodes[k].tur + "\u0001" + this._colNodes[k].metin; },

    // Aktif kolon filtrelerinin imzası (tam yüklemede uygulananla karşılaştırılır: "yalnız ekleme/daraltma" mı).
    kolonImzasi: function () {
      return Object.keys(this._colNodes).sort().map(function (k) { return this._imza(k); }, this);
    },

    _toplamGorunurluk: function () {
      if (this._toplam) { this._toplam.kolonGorunurlukDegisti(); }
    },

    _txt: function (s) { return this._t18 ? this._t18.getText(s) : s; },
    _txtA: function (s, a) { return this._t18 ? this._t18.getText(s, a) : s; },

    _load: function () {
      try {
        var o = JSON.parse(window.localStorage.getItem(this._key));
        return (o && typeof o.hidden === "object") ? o : null;
      } catch (e) { return null; }
    },
    _save: function () {
      try {
        window.localStorage.setItem(this._key, JSON.stringify({ hidden: this._hidden }));
      } catch (e) {
        Log.warning("Kolon görünürlüğü localStorage'a yazılamadı.", String(e), LOG_BILESEN);
      }
    },

    _applyVisibility: function () {
      this._cols.forEach(function (m) {
        var oCol = this._colById[m.key];
        if (oCol) { oCol.setVisible(!this._hidden[m.key]); }
      }, this);
    },

    // Seçim ekranı süzgeci değişince çağrılır — base + aktif kolon filtreleri birlikte.
    refreshFilters: function () {
      this._applyAllFilters();
    },

    // Grid rows yeniden bağlanırken önceki aramanın bayat kolon filtrelerini temizle. filter() ÇAĞIRMAZ
    // (rebind base filtreleri zaten taşır); iç durum + kolon "filtered" işaretini sıfırlar.
    resetColumnFilters: function () {
      var that = this;
      Object.keys(this._colFilters).forEach(function (k) { delete that._colFilters[k]; });
      this._colFilterText = {};
      this._colNodes = {};
      this._colKosul = {};
      (this._t.getColumns() || []).forEach(function (oCol) {
        if (oCol.getFiltered && oCol.getFiltered()) { oCol.setFiltered(false); }
        if (oCol.getFilterValue && oCol.getFilterValue()) { oCol.setFilterValue(""); }
      });
    },

    // Excel "Uygulanan Filtre" sayfası için aktif kolon-başlığı filtreleri: [{ etiket: <kolon başlığı>, deger: <kutuda görünen metin> }]
    // (kutu metni = _colFilterText; Filtre… penceresi ve kutu düz araması aynı alana yazar). Aktif filtre yoksa boş dizi.
    kolonFiltreleri: function () {
      return Object.keys(this._colKosul).map(function (sProp) {
        return { etiket: this._metaByPath(sProp).text || sProp, deger: this._colFilterText[sProp] || "" };
      }, this);
    },

    // Excel export için kolon listesi (bAll=true → gizliler dahil): [{label, property, kind, etiketEki?, scale?, boolMetin?}].
    // `type` ∉ EXCEL_TURLERI olan kolon (ör. "spark") listeye GİRMEZ (Kolonlar listesinde ve varyantta kalır). etiketEki yalnız meta'da varsa taşınır.
    // H12: meta `scale` (sayı) varsa taşınır (ExcelAktar `EdmType.Number` kolonuna basar); yoksa alan YOK.
    // H13: meta `excel: [{ label, property, kind, scale? }]` varsa (yığılı hücre) kolon TEK satır yerine dizinin öğelerini verir (gizlilik/kapsam meta'nın `key`'ine
    // bağlıdır); öğe türü EXCEL_TURLERI dışındaysa o öğe girmez (Log.warning — sessiz kayıp olmasın). `excel` dizisi boşsa kolon Excel'e girmez.
    getColumnsForExport: function (bAll) {
      var aOut = [];
      this._cols.forEach(function (m) {
        if (!bAll && this._hidden[m.key]) { return; }
        if (Array.isArray(m.excel)) {
          m.excel.forEach(function (e) {
            var sKind = (e && e.kind) || "string";
            if (!e || EXCEL_TURLERI.indexOf(sKind) < 0) {
              Log.warning("meta.excel öğesi Excel'e girmedi: tanınmayan tür.", "key=" + m.key + " kind=" + (e && e.kind), LOG_BILESEN);
              return;
            }
            var o = { label: e.label, property: e.property, kind: sKind };
            if (typeof e.scale === "number") { o.scale = e.scale; }
            aOut.push(o);
          });
          return;
        }
        if (EXCEL_TURLERI.indexOf(m.type || "string") < 0) { return; }
        var o2 = { label: m.text, property: m.path, kind: m.type || "string" };
        if (m.etiketEki) { o2.etiketEki = m.etiketEki; }
        if (typeof m.scale === "number") { o2.scale = m.scale; }
        if (Array.isArray(m.boolMetin) && m.boolMetin.length === 2) { o2.boolMetin = m.boolMetin; }   // H8: Boolean kolonun Excel metni (ekranla aynı)
        aOut.push(o2);
      }, this);
      return aOut;
    },


    // ── Layout (cols: visible+width+index) ↔ Config JSON ──
    _readCurrentLayout: function () {
      var that = this;
      return this._cols.map(function (m) {
        var oCol = that._colById[m.key];
        return {
          key: m.key,
          visible: oCol ? oCol.getVisible() : !that._hidden[m.key],
          width: oCol ? oCol.getWidth() : "",
          index: oCol ? that._t.indexOfColumn(oCol) : -1
        };
      });
    },
    // Config JSON'u: { cols:[…], tot:{ gt, lvl:[key…], dz } } — `tot` isteğe bağlı (AK-2, TS §5); eski kod yalnız `cols` okur.
    _layoutToConfig: function (aCols) {
      var o = { cols: aCols || [] };
      if (this._toplam) { o.tot = this._toplam.durum(); }
      return JSON.stringify(o);
    },
    // Config'teki toplam durumu; yoksa null (eski varyant → varsayılan: gt=true, lvl=[] — AS-13).
    _configToTot: function (sConfig) {
      try {
        var o = JSON.parse(sConfig || "{}");
        return (o && o.tot && typeof o.tot === "object") ? o.tot : null;
      } catch (e) { return null; }
    },
    _configToLayout: function (sConfig) {
      try {
        var o = JSON.parse(sConfig || "{}");
        if (o && Array.isArray(o.cols)) { return o.cols; }
        if (o && o.hidden && typeof o.hidden === "object") {           // eski { hidden:{} } biçimi
          return Object.keys(o.hidden).filter(function (k) { return o.hidden[k]; })
            .map(function (k) { return { key: k, visible: false }; });
        }
        return [];
      } catch (e) { return []; }
    },

    // Bir layout'u (cols) grid'e uygula: visible + width + sıra (index).
    // oTot: varyanttaki toplam durumu ({gt, lvl}) ya da null (eski/Standart varyant → gt=true, lvl=[]).
    _applyLayout: function (aCols, oTot) {
      var that = this;
      if (!aCols || !aCols.length) {
        this._hidden = Object.assign({}, this._defHidden);
        this._cols.forEach(function (m) {
          var oCol = that._colById[m.key];
          if (oCol) { oCol.setVisible(!that._hidden[m.key]); }
        });
        this._syncCheckBoxes();
        this._save();
        if (this._toplam) { this._toplam.durumUygula(oTot || null); }
        return;
      }
      // Varyantta listelenmeyen kolon başlangıç görünürlüğüne döner (defaultHidden) — ekran, onay kutusu ve Excel aynı kümeyi görür.
      this._hidden = Object.assign({}, this._defHidden);
      var oListed = {};
      aCols.forEach(function (c) {
        var oCol = that._colById[c.key];
        if (!oCol) { return; }
        oListed[c.key] = true;
        var bVisible = (c.visible !== false);
        oCol.setVisible(bVisible);
        if (bVisible) { delete that._hidden[c.key]; } else { that._hidden[c.key] = true; }
        if (c.width) { oCol.setWidth(c.width); }
      });
      this._cols.forEach(function (m) {
        var oCol = that._colById[m.key];
        if (oCol && !oListed[m.key]) { oCol.setVisible(!that._hidden[m.key]); }
      });
      var aOrdered = aCols.filter(function (c) { return typeof c.index === "number" && c.index >= 0; })
        .sort(function (a, b) { return a.index - b.index; });
      aOrdered.forEach(function (c, i) {
        var oCol = that._colById[c.key];
        if (!oCol) { return; }
        if (that._t.indexOfColumn(oCol) !== i) {
          that._t.removeColumn(oCol);
          that._t.insertColumn(oCol, i);
        }
      });
      this._syncCheckBoxes();
      this._save();
      if (this._toplam) { this._toplam.durumUygula(oTot || null); }
    },

    _syncCheckBoxes: function () {
      var that = this;
      if (!this._colCheckBoxes) { return; }
      this._cols.forEach(function (m) {
        var oCb = that._colCheckBoxes[m.key];
        if (oCb) { oCb.setSelected(!that._hidden[m.key]); }
      });
    },

    // ── "Kolonlar" göster/gizle penceresi ──
    openColumns: function () {
      var that = this;

      if (this._colDlg) {
        this._varPen.yenidenOku();
        if (this._colSearch) { this._colSearch.setValue(""); }
        this._filterColumnCheckBoxes("");
        this._syncCheckBoxes();
        this._colDlg.open();
        return;
      }

      // 1) Varyant bölümü (VaryantPenceresi): okuma hatası şeridi + varyant listesi + düğmeler + bilgi satırı.
      var oVarBox = this._varPen.olustur();

      // 2) Arama
      this._colSearch = new SearchField({
        width: "100%",
        liveChange: function (oEv) { that._filterColumnCheckBoxes(oEv.getParameter("newValue") || ""); }
      }).addStyleClass("sapUiTinyMarginBottom");

      // 3) Tümünü seç / kaldır
      var oSelectAllBar = new HBox({
        items: [
          new Button({
            text: this._txt("var.selectAll"),
            press: function () {
              that._hidden = {};
              that._cols.forEach(function (m) {
                var oCol = that._colById[m.key];
                if (oCol) { oCol.setVisible(true); }
              });
              that._syncCheckBoxes();
              that._save();
              that._toplamGorunurluk();
            }
          }),
          new Button({
            text: this._txt("var.deselectAll"),
            press: function () {
              that._cols.forEach(function (m) {
                that._hidden[m.key] = true;
                var oCol = that._colById[m.key];
                if (oCol) { oCol.setVisible(false); }
              });
              that._syncCheckBoxes();
              that._save();
              that._toplamGorunurluk();
            }
          }).addStyleClass("sapUiTinyMarginBegin")
        ]
      }).addStyleClass("sapUiTinyMarginBottom");

      // 4) Kolon onay kutuları (tam metin)
      this._colCheckBoxes = {};
      var oListBox = new VBox({
        items: this._cols.map(function (m) {
          var oCb = new CheckBox({
            text: m.text,
            selected: !that._hidden[m.key],
            wrapping: true,
            width: "100%",
            select: function (oEv) {
              if (oEv.getParameter("selected")) { delete that._hidden[m.key]; }
              else { that._hidden[m.key] = true; }
              var oCol = that._colById[m.key];
              if (oCol) { oCol.setVisible(!that._hidden[m.key]); }
              that._save();
              that._toplamGorunurluk();
            }
          });
          that._colCheckBoxes[m.key] = oCb;
          return oCb;
        })
      });
      var oScroll = new ScrollContainer({
        vertical: true, horizontal: false, height: "16rem", width: "100%", content: [oListBox]
      });

      this._colDlg = new Dialog({
        title: this._txt("cols.title"),
        contentWidth: "46rem",
        draggable: true,
        resizable: true,
        content: [ new VBox({ items: [oVarBox, this._colSearch, oSelectAllBar, oScroll] }).addStyleClass("sapUiSmallMargin") ],
        endButton: new Button({ text: this._txt("flt.close"), press: function () { that._colDlg.close(); } })
      });
      this._t.addDependent(this._colDlg);

      this._varPen.yenile();
      this._varPen.yenidenOku();
      this._colDlg.open();
    },

    _filterColumnCheckBoxes: function (sQuery) {
      var that = this;
      var q = (sQuery || "").toLowerCase();
      if (!this._colCheckBoxes) { return; }
      this._cols.forEach(function (m) {
        var oCb = that._colCheckBoxes[m.key];
        if (!oCb) { return; }
        oCb.setVisible(!q || (m.text || "").toLowerCase().indexOf(q) !== -1);
      });
    },

    destroy: function () {
      if (this._t) {
        this._t.detachFilter(this._onColumnFilter, this);
        this._cols.forEach(function (m) {
          var oCol = this._colById[m.key];
          if (oCol) { oCol.detachColumnMenuOpen(this._onMenuAc, this); }
        }, this);
      }
      if (this._varServis) { this._varServis.destroy(); this._varServis = null; }
      if (this._colDlg) { this._colDlg.destroy(); this._colDlg = null; }
      if (this._varPen) { this._varPen.destroy(); this._varPen = null; }
      BaseObject.prototype.destroy.apply(this, arguments);
    }
  });
});
