sap.ui.define([
  "sap/ui/base/Object",
  "sap/ui/model/Filter",
  "sap/ui/model/FilterOperator",
  "sap/m/Label",
  "sap/m/Input",
  "sap/m/CheckBox",
  "sap/m/Button",
  "sap/m/Dialog",
  "sap/m/HBox",
  "sap/m/VBox",
  "sap/m/SearchField",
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
  "sap/ui/model/odata/v2/ODataModel",
  "sap/ui/core/Component",
  "sap/base/Log",
  "./ColumnFilterParser",
  "sap/ui/unified/MenuItem",
  "./KolonFiltrePenceresi",
  "sap/ui/core/Lib",
  "./Config"
], function (BaseObject, Filter, FilterOperator, Label, Input, CheckBox, Button, Dialog, HBox, VBox,
             SearchField, ScrollContainer, ToggleButton, MessageBox, MessageToast, MessageStrip, Table, Column, ColumnListItem, Text,
             JSONModel, ODataModel, Component, Log, ColumnFilterParser, MenuItem, KolonFiltrePenceresi, Lib, Config) {
  "use strict";

  // ============================================================================================
  // TablePersonalizer — sap.ui.table.Table (grid / ALV-tarzı) kişiselleştirme (std/03 §10.0 + §16, ADR 0008)
  // Çekirdek şablondan göç (kütüphane TS §5.1): kolon filtresi ColumnFilterParser (KR-025…KR-029). Metinler kütüphane bundle'ından gelir.
  //  - Sort/Filter: GRID'in NATIVE kolon menüsünden (sortProperty/filterProperty) → custom kolon menüsü YOK.
  //    Kolon menüsüne yalnız "Filtre…" öğesi eklenir (kolon filtresi seçim penceresi, FR-023): bkz. _onMenuAc.
  //  - "Kolonlar" göster/gizle penceresi (arama + tümünü seç/kaldır + kaydırma) + varyant çubuğu.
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

      // Varyant servisi: kütüphane varsayılanı (Config.VARYANT_SERVISI) + `opts.variantService` alan alan ezmesi (TS §5.1.5).
      var vs = Object.assign({}, Config.VARYANT_SERVISI, opts.variantService || {});
      this._varSvc = (vs && vs.serviceUrl && vs.entitySet) ? vs : null;
      this._varNameMax = (vs && vs.nameMaxLen) || 14;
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

      // DB varyant durumu: { <uuid>: { uuid, name, shared, owner, changedBy, etag, cols:[...], tot } } — null = servis yok / okunamadı
      this._variants = null;
      // Okunamama nedeni (SAP mesajı); null = sorun yok. Varyant servisi YOKSA da dolu (yazma düğmeleri pasif, yedek YOK).
      this._varHata = null;
      // İlk okuma tamamlanana kadar yazma düğmeleri pasif (okuma bitmeden yazılırsa bayat/boş listeye karşı çalışırdı).
      this._okundu = false;
      // $metadata hatası (401/403/500): UI5 isteği hiç göndermez ve callback çağırmaz → ayrı izlenir (_varModel).
      this._metaHatasi = null;
      this._metaBekleyen = [];
      if (!this._varSvc) {
        this._varHata = this._txt("var.err.noService");
        Log.warning("Varyant servisi parametresi verilmedi — varyant işlemleri kullanılamaz (localStorage yedeği YOK).",
          "persoKey=" + this._key, LOG_BILESEN);
      }
      // O an grid'e uygulanmış varyantın UUID'i (null = Standart).
      this._aktifVaryant = null;
      // Oturum kullanıcısı (özel varyant satırından / yeni yaratılan satırdan öğrenilir; bilinmiyorsa null).
      this._ben = null;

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
      this._initVariantsFromService();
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
    _varsayilanOku: function () {
      try { return window.localStorage.getItem(this._defKey()) || null; } catch (e) { return null; }
    },
    _varsayilanYaz: function (sUuid) {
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

    // IsShared / IsOwner: canlı $metadata'da Edm.Boolean (DEV, 26.11.2026) — olduğu gibi okunur/yazılır; dönüştürme YOK.
    // (IsOwner salt-okur: istek gövdesine asla yazılmaz.)

    // Servisten ReportId eq persoKey ile varyantları oku: kendi varyantlarım + tüm genel varyantlar (süzgeç SUNUCUDA).
    // Promise → { <uuid>: {uuid,name,shared,owner,changedBy,etag,cols,tot} } ya da (okunamadı) null + this._varHata.
    _readVariantsFromService: function () {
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
              map[r.VariantUuid] = {
                uuid: r.VariantUuid,
                isOwner: bOwner,
                name: r.VariantName,
                shared: bShared,
                owner: r.Username || r.CreatedBy || "",
                changedBy: r.ChangedBy || "",
                etag: (r.__metadata && r.__metadata.etag) || null,     // yalnız BE etag döndürürse (canlıda KAPALI) — yoksa If-Match gönderilmez
                cols: that._configToLayout(r.Config),
                tot: that._configToTot(r.Config)
              };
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

    _initVariantsFromService: function () {
      var that = this;
      if (!this._varSvc) { return; }
      this._readVariantsFromService().then(function (map) {
        if (!map) {
          MessageToast.show(that._txtA("var.err.read", [that._varHata]), { duration: 6000 });
          that._listeYenile();
          return;
        }
        // Varsayılan varyant = bu tarayıcıda işaretlenen; listede (görünür kümede) yoksa yok sayılır.
        var sDef = that._varsayilanOku();
        var oDef = sDef ? map[sDef] : null;
        if (oDef) {
          that._applyLayout(oDef.cols, oDef.tot);
          that._aktifVaryant = oDef.uuid;           // seçim listesi bunu gösterir (_seciliAnahtar)
        }
        that._listeYenile();
      });
    },

    // Pencere açılınca listede seçili görünecek anahtar: o an UYGULANMIŞ varyant (açılışta varsayılan), yoksa Standart.
    _seciliAnahtar: function () {
      var sKey = this._aktifVaryant;
      return (sKey && this._variantSource()[sKey]) ? sKey : "__std__";
    },
    _seciliVaryant: function () {
      var sKey = this._seciliAnahtar();
      return sKey === "__std__" ? null : this._variantSource()[sKey];
    },

    // Aktif varyant kaynağı: yalnız SUNUCU (okunamadıysa boş). localStorage varyant yedeği YOKTUR.
    _variantSource: function () {
      return this._variants || {};
    },

    // Varyant benim mi? Öncelik: sunucunun salt-okur IsOwner alanı (kesin). Alan gelmezse yedek: özel satırdan öğrenilen kimlik;
    // o da yoksa null (özel satır hep benimdir; genel satırda sahip belirsiz → ekran engellemez, sunucu karar verir).
    _benimMi: function (v) {
      if (v.isOwner === true || v.isOwner === false) { return v.isOwner; }          // sunucu söylüyor (IsOwner) → kesin
      if (this._ben) { return String(v.owner).toUpperCase() === String(this._ben).toUpperCase(); }
      return v.shared ? null : true;
    },

    // BE norm_name ile AYNI normal (ZCL_SD000_UI_VARIANT): boşlukları daralt + büyük harf + İ/ı/i → I (dil ayarından bağımsız).
    // Aynı normal ad "aynı varyant"tır ("Liste" = "LİSTE" = "liste").
    _normAd: function (sAd) {
      return String(sAd || "").replace(/\s+/g, " ").trim().replace(/[İıi]/g, "I").toUpperCase();
    },

    // Ad (BE normalıyla harf duyarsız) → görünür kümedeki varyant; birden çoksa benimki öncelikli.
    _varyantAdla: function (sAd) {
      var o = this._variantSource(), s = this._normAd(sAd), that = this, aBul = [];
      Object.keys(o).forEach(function (k) { if (that._normAd(o[k].name) === s) { aBul.push(o[k]); } });
      aBul.sort(function (a, b) { return (that._benimMi(b) === true ? 1 : 0) - (that._benimMi(a) === true ? 1 : 0); });
      return aBul[0] || null;
    },

    // ── Varyant listesi (tablo) ──
    _listeSatirlari: function () {
      var that = this, sDef = this._varsayilanOku(), o = this._variantSource();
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

    _listeYenile: function () {
      if (!this._listeModel || !this._varTable) { return; }
      this._listeModel.setProperty("/items", this._listeSatirlari());
      var sKey = this._seciliAnahtar();
      this._varTable.getItems().forEach(function (oIt) {
        var oCtx = oIt.getBindingContext("vl");
        if (oCtx && oCtx.getProperty("key") === sKey) { this._varTable.setSelectedItem(oIt); }
      }, this);
      if (this._varStrip) {
        this._varStrip.setVisible(!!this._varHata);
        this._varStrip.setText(this._varHata ? this._txtA("var.err.read", [this._varHata]) : "");
      }
      this._dugmeleriGuncelle();
    },

    // Düğme durumları — YALNIZ kolaylık: kurallar sunucuda; ekran reddi önceden göstermek için pasifler.
    _dugmeleriGuncelle: function () {
      if (!this._btnKaydet) { return; }
      var v = this._seciliVaryant(), bYaz = !!this._varSvc && !this._varHata && this._okundu;      // ilk okuma bitmeden / okuma hatasında yazma yok
      var bBenim = v ? this._benimMi(v) : null;
      this._btnKaydet.setEnabled(bYaz && !!v);                          // Standart seçiliyken pasif
      this._btnFarkli.setEnabled(bYaz);
      this._btnDuzenle.setEnabled(bYaz && !!v && bBenim !== false);     // ad + Bana özel yalnız kaydedene (sahiplik kuralı sunucuda)
      this._btnSil.setEnabled(bYaz && !!v && bBenim !== false);         // silme yalnız kaydedene
      this._defaultBtn.setEnabled(!!v);
      this._defaultBtn.setPressed(!!v && this._varsayilanOku() === v.uuid);
      var sInfo = "";
      if (v && v.shared && bBenim === false) { sInfo = this._txtA("var.info.foreign", [v.owner]); }
      this._varBilgi.setText(sInfo);
      this._varBilgi.setVisible(!!sInfo);
    },

    _applyVariant: function (sKey) {
      var v = (sKey && sKey !== "__std__") ? this._variantSource()[sKey] : null;
      this._aktifVaryant = v ? v.uuid : null;
      this._applyLayout(v && v.cols ? v.cols : [], v ? v.tot : null);
      this._dugmeleriGuncelle();
    },

    // ── Servis CRUD yardımcıları (her biri Promise döner; hata çağırana iletilir — sessiz düşüş YOK) ──
    _varEntityPath: function (sUuid) {
      return this._varSvc.entitySet + "(guid'" + sUuid + "')";
    },
    _svcCreateVariant: function (oPayload) {
      var that = this;
      return new Promise(function (resolve, reject) {
        that._varModel().create(that._varSvc.entitySet, oPayload, { success: resolve, error: reject });
      });
    },
    // update/remove: BE etag döndürürse okunan satırın ETag'i If-Match olarak AÇIKÇA verilir; bugün etag KAPALI ⇒ v.etag = null,
    // If-Match gönderilmez (ağ izinde ölçüldü).
    _svcUpdateVariant: function (v, oPayload) {
      var that = this;
      return new Promise(function (resolve, reject) {
        that._varModel().update(that._varEntityPath(v.uuid), oPayload, {
          merge: true, eTag: v.etag || undefined, success: resolve, error: reject
        });
      });
    },
    _svcDeleteVariant: function (v) {
      var that = this;
      return new Promise(function (resolve, reject) {
        that._varModel().remove(that._varEntityPath(v.uuid), { eTag: v.etag || undefined, success: resolve, error: reject });
      });
    },

    // Yazma işlemi şablonu: istek → başarıda listeyi sunucudan yeniden oku + fnBasari; hatada SAP mesajı + listeyi yeniden oku.
    // oBusy (isteğe bağlı): meşgul gösterilecek kontrol (dialog). fn404 (isteğe bağlı): varyant sunucuda bulunamadı (HTTP 404 = başka
    // yerden silinmiş) ise, liste yeniden okunduktan sonra ve liste çizilmeden önce çağrılır. Dönen Promise<boolean> (başarı).
    _yaz: function (fnIstek, fnBasari, oBusy, fn404) {
      var that = this;
      var fnBitir = function (bOk, res, bYok) {
        return that._readVariantsFromService().then(function () {
          if (oBusy) { oBusy.setBusy(false); }
          if (bOk && fnBasari) { fnBasari(res); }
          else if (bYok && fn404) { fn404(); }
          that._listeYenile();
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

    // "Kaydet" → SEÇİLİ varyantın düzenini (Config) güncelle. Genel varyantta kaydeden olmayan da yapabilir (kural sunucuda).
    _kaydet: function () {
      var that = this, v = this._seciliVaryant();
      if (!v) { return; }
      var sConfig = this._layoutToConfig(this._readCurrentLayout());
      this._yaz(function () { return that._svcUpdateVariant(v, { Config: sConfig }); }, function () {
        MessageToast.show(that._txtA("var.savedToast", [v.name]));
      }, this._colDlg);
    },

    // Ad + "Bana özel" giriş penceresi (Farklı Kaydet ve Düzenle ortak). mO: {title, ad, ozel, onSave(sAd, bOzel, oDlg)}.
    _adDialogu: function (mO) {
      var that = this;
      var oInput = new Input({ width: "100%", value: mO.ad || "", placeholder: this._txt("var.name"), maxLength: this._varNameMax });
      var oCb = new CheckBox({ text: this._txt("var.private"), selected: mO.ozel !== false });
      var oDlg = new Dialog({
        title: mO.title,
        contentWidth: "24rem",
        content: [ new VBox({
          items: [
            new Label({ text: this._txt("var.name") }), oInput, oCb,
            new Text({ text: this._txt("var.privateHint") }).addStyleClass("sapUiTinyMarginTop")
          ]
        }).addStyleClass("sapUiSmallMargin") ],
        beginButton: new Button({
          text: this._txt("var.save"),
          type: "Emphasized",
          press: function () {
            var sName = (oInput.getValue() || "").trim();
            if (!sName || sName === "__std__" || sName.length > that._varNameMax) {
              oInput.setValueState("Error");
              oInput.setValueStateText(that._txt("var.nameInvalid"));
              return;
            }
            oInput.setValueState("None");
            mO.onSave(sName, oCb.getSelected(), oDlg);
          }
        }),
        endButton: new Button({ text: this._txt("flt.close"), press: function () { oDlg.close(); } }),
        afterClose: function () { oDlg.destroy(); }
      });
      this._t.addDependent(oDlg);
      oDlg.open();
    },

    // "Farklı Kaydet" → yeni varyant (Config = MEVCUT grid düzeni). "Bana özel" varsayılan İŞARETLİ.
    // Aynı ad benim varyantım ise üzerine yazılır (onayla); ad çakışması kuralı SUNUCUDA — mesajı gösterilir.
    _openSaveVariantDialog: function () {
      var that = this;
      this._adDialogu({
        title: this._txt("var.saveAs"), ad: "", ozel: true,
        onSave: function (sName, bOzel, oDlg) {
          var sConfig = that._layoutToConfig(that._readCurrentLayout());
          var oMevcut = that._varyantAdla(sName);
          if (oMevcut && that._benimMi(oMevcut) === false) { oMevcut = null; }   // başkasının varyantı ezilemez: yeni kayıt dene, sunucu reddeder
          var fnKaydet = function () {
            var fnIstek = oMevcut
              // Üzerine yazmada mevcut varyantın TÜRÜ (özel/genel) KORUNUR: IsShared gönderilmez, yalnız Config. Tür değişimi Düzenle'nin işi.
              ? function () { return that._svcUpdateVariant(oMevcut, { Config: sConfig }); }
              : function () {
                return that._svcCreateVariant({
                  ReportId: that._key, VariantName: sName, IsDefault: false, IsShared: !bOzel, Config: sConfig
                }).then(function (oData) {
                  if (oData && oData.Username) { that._ben = oData.Username; }          // yaratan = oturum kullanıcısı
                  return oData;
                });
              };
            that._yaz(fnIstek, function () {
              var v = that._varyantAdla(sName);
              if (v) { that._aktifVaryant = v.uuid; }                                   // kaydedilen = şu anki düzen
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
      var that = this, v = this._seciliVaryant();
      if (!v) { return; }
      this._adDialogu({
        title: this._txt("var.editTitle"), ad: v.name, ozel: !v.shared,
        onSave: function (sName, bOzel, oDlg) {
          var oPayload = {};
          if (sName !== v.name) { oPayload.VariantName = sName; }
          if (!bOzel !== v.shared) { oPayload.IsShared = !bOzel; }
          if (!Object.keys(oPayload).length) { oDlg.close(); return; }
          that._yaz(function () { return that._svcUpdateVariant(v, oPayload); }, function () {
            oDlg.close();
            var vYeni = that._varyantAdla(sName);
            MessageToast.show(that._txtA("var.editedToast", [vYeni ? vYeni.name : sName]));
          }, oDlg, function () { oDlg.close(); });                                   // 404: varyant yok → düzenlenecek bir şey kalmadı, pencere kapanır
        }
      });
    },

    // "Varsayılan Yap" → bu tarayıcıda varsayılan (localStorage). Basılı varyantta tekrar basmak varsayılanı kaldırır.
    _varsayilanDegistir: function () {
      var v = this._seciliVaryant();
      if (!v) { this._dugmeleriGuncelle(); return; }
      var bKaldir = (this._varsayilanOku() === v.uuid);
      if (this._varsayilanYaz(bKaldir ? null : v.uuid)) {
        MessageToast.show(this._txtA(bKaldir ? "var.defaultCleared" : "var.defaultSet", [v.name]));
      } else {
        MessageBox.error(this._txt("var.err.defaultStore"), { title: this._txt("var.err.title") });
      }
      this._listeYenile();
    },

    _deleteVariant: function () {
      var that = this, v = this._seciliVaryant();
      if (!v) { return; }
      MessageBox.confirm(this._txtA("var.deleteConfirm", [v.name]), {
        title: this._txt("var.delete"),
        onClose: function (a) {
          if (a !== MessageBox.Action.OK) { return; }
          that._yaz(function () { return that._svcDeleteVariant(v); }, function () {
            if (that._varsayilanOku() === v.uuid) { that._varsayilanYaz(null); }
            that._applyVariant("__std__");
            MessageToast.show(that._txtA("var.deletedToast", [v.name]));
          }, that._colDlg, function () {
            // 404: varyant zaten silinmiş → başarıdaki son durumun aynısı (varsayılanı temizle + Standart düzen); liste _yaz'da yenilenir
            if (that._varsayilanOku() === v.uuid) { that._varsayilanYaz(null); }
            that._applyVariant("__std__");
          });
        }
      });
    },

    // ── "Kolonlar" göster/gizle penceresi ──
    openColumns: function () {
      var that = this;

      if (this._colDlg) {
        this._readVariantsFromService().then(function () { that._listeYenile(); });
        if (this._colSearch) { this._colSearch.setValue(""); }
        this._filterColumnCheckBoxes("");
        this._syncCheckBoxes();
        this._colDlg.open();
        return;
      }

      // 1) Varyant bölümü: (okuma hatası şeridi) + varyant listesi (SAP "varyant seç" listesi gibi: ad · tür · kaydeden · son
      //    değiştiren) + düğmeler (Kaydet · Farklı Kaydet · Düzenle · Sil · Varsayılan Yap) + bilgi satırı.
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
          if (oIt) { that._applyVariant(oIt.getBindingContext("vl").getProperty("key")); }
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
        press: function () { that._applyVariant(that._seciliAnahtar()); }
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
      var oVarBox = new VBox({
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

      this._listeYenile();
      this._readVariantsFromService().then(function () { that._listeYenile(); });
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
      if (this._oVarModel) { this._oVarModel.destroy(); this._oVarModel = null; }
      if (this._colDlg) { this._colDlg.destroy(); this._colDlg = null; }
      if (this._listeModel) { this._listeModel.destroy(); this._listeModel = null; }
      BaseObject.prototype.destroy.apply(this, arguments);
    }
  });
});
