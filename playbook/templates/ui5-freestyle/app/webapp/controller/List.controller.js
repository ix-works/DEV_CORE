sap.ui.define([
  "com/example/alan/uygulama/controller/BaseController",
  "com/example/alan/uygulama/util/Config",
  "com/example/alan/uygulama/util/SurumParca",
  // ORTAK KÜTÜPHANE (projenin reuse library'si — manifest sap.ui5.dependencies.libs). Varyant penceresi + kolon filtresi +
  // toplam / ara toplam + Excel BURADAN gelir; uygulamaya util KOPYASI konmaz (std/03 §10.0.2, howto-ui5-ortak-kutuphane).
  "com/example/sd/reuse/util/TablePersonalizer",
  "com/example/sd/reuse/util/ToplamYoneticisi",
  "com/example/sd/reuse/util/ToplamMenusu",
  "com/example/sd/reuse/util/ExcelAktar",
  "sap/ui/model/Filter",
  "sap/ui/model/FilterOperator",
  "sap/ui/core/format/DateFormat",
  "sap/m/MessageBox"
], function (BaseController, Config, SurumParca, TablePersonalizer, ToplamYoneticisi, ToplamMenusu, ExcelAktar,
             Filter, FilterOperator, DateFormat, MessageBox) {
  "use strict";

  // VH koşul operatörü → FilterOperator (dahil / hariç). Yazılı ve VH token'ı aynı tablodan geçer.
  var OP_MAP = {
    EQ:         { inc: FilterOperator.EQ,         exc: FilterOperator.NE },
    BT:         { inc: FilterOperator.BT,         exc: FilterOperator.NB },
    Contains:   { inc: FilterOperator.Contains,   exc: FilterOperator.NotContains },
    StartsWith: { inc: FilterOperator.StartsWith, exc: FilterOperator.NotStartsWith },
    EndsWith:   { inc: FilterOperator.EndsWith,   exc: FilterOperator.NotEndsWith },
    GT:         { inc: FilterOperator.GT,         exc: FilterOperator.LE },
    GE:         { inc: FilterOperator.GE,         exc: FilterOperator.LT },
    LT:         { inc: FilterOperator.LT,         exc: FilterOperator.GE },
    LE:         { inc: FilterOperator.LE,         exc: FilterOperator.GT }
  };

  function rangeToFilter(sProp, oR) {
    var oMap = OP_MAP[oR.operation] || OP_MAP.EQ;
    var sOp = oR.exclude ? oMap.exc : oMap.inc;
    var v1 = (oR.value1 !== null && oR.value1 !== undefined) ? oR.value1 : oR.key;
    if (v1 === null || v1 === undefined || v1 === "") { return null; }
    if (sOp === FilterOperator.BT || sOp === FilterOperator.NB) {
      if (oR.value2 === null || oR.value2 === undefined || oR.value2 === "") { return null; }
      return new Filter(sProp, sOp, v1, oR.value2);
    }
    return new Filter(sProp, sOp, v1);   // caseSensitive parametresi YOK (FE-32)
  }

  // TOPLANACAK KOLONLAR: <ölçü kolonu key> → <birim / para birimi kolonu key> ya da "-" (birimsiz aile, ör. adet).
  //  · Tutar → para birimi kolonu, miktar → ölçü birimi kolonu. Birim kolonunun KENDİSİ toplanmaz (sum almaz).
  //  · Farklı birimler ayrı Σ satırı alır (aile × birim; kütüphane util/Toplam). Birimi boş satır ayrı "birimsiz" Σ alır
  //    (birimsizAtla verilmez) — boş birimli satırları toplama hiç katmamak isteniyorsa ToplamYoneticisi'ne birimsizAtla: true.
  //  · Toplam istenmeyen rapor (tutar/miktar kolonu yok ya da FS'te gerekçeli "toplam yok" kararı) bu tabloyu boş bırakır ve
  //    ToplamYoneticisi/ToplamMenusu/Toplam düğmesini kaldırır — varyant + kolon filtresi yine kütüphaneden gelir.
  var TOPLANAN = { NetAmount: "Currency", OrderQuantity: "OrderQuantityUnit", ItemCount: "-" };

  // Kolon meta'sı — List.view.xml kolon id'leriyle (colId) birebir. type: string | numeric | date | time | boolean
  function columnsMeta(t) {
    return [
      ["SalesOrder",        "cSalesOrder",   "fld.salesOrder",   "string"],
      ["SalesOrganization", "cSalesOrg",     "fld.salesOrg",     "string"],
      ["Customer",          "cCustomer",     "fld.customer",     "string"],
      ["CustomerName",      "cCustomerName", "fld.customerName", "string"],
      ["Material",          "cMaterial",     "fld.material",     "string"],
      ["DocumentDate",      "cDocumentDate", "fld.date",         "date"],
      ["NetAmount",         "cNetAmount",    "fld.netAmount",    "numeric"],
      ["Currency",          "cCurrency",     "fld.currency",     "string"],
      ["OrderQuantity",     "cOrderQty",     "fld.quantity",     "numeric"],
      ["OrderQuantityUnit", "cOrderQtyUnit", "fld.quantityUnit", "string"],
      ["ItemCount",         "cItemCount",    "fld.itemCount",    "numeric"]
    ].map(function (r) {
      var o = { key: r[0], path: r[0], colId: r[1], text: t(r[2]), type: r[3] };
      if (TOPLANAN[r[0]]) { o.sum = TOPLANAN[r[0]]; }
      if (r[0] === "ItemCount") { o.int = true; }          // tam sayı kolonu: kolon filtresi kesirli değeri reddeder
      return o;
    });
  }

  return BaseController.extend("com.example.alan.uygulama.controller.List", {

    onInit: function () {
      var that = this;
      var oTable = this.byId("listTable");
      // Satır modu view'da: visibleRowCountMode="Auto" (Toplam'lı grid rowMode KULLANMAZ — std/03 §10.0.2).
      // SurumParca.satirModu BURADA ÇAĞRILMAZ: 1.120 parçası rowMode kurar ve Genel Toplam satırının sabitlenmesini bozar.
      SurumParca.bosDurum(oTable, {
        title: this.i18n("list.emptyTitle"),
        description: this.i18n("list.emptyText"),
        ctaText: this.i18n("btn.changeFilter"),
        onCta: function () { this.navTo("filter"); }.bind(this)
      });

      var aMeta = columnsMeta(this.i18n.bind(this));
      // Varyant servisi kütüphane varsayılanıdır (kütüphane util/Config VARYANT_SERVISI) — burada tekrar yazılmaz.
      // Ezmek gerekirse: variantService: { serviceUrl, entitySet } (alan alan ezer). Servis yoksa varyant işlemleri
      // kapanır + mesaj; tarayıcıya sessiz yedek YOK.
      this._perso = new TablePersonalizer({
        table: oTable,
        persoKey: Config.PERSO_KEY,
        columns: aMeta,
        baseFilters: this._buildFilters.bind(this)
      });
      // `rows` bağlamasını (OData ↔ JSON) YÖNETİCİ kurar — view'da rows binding'i YOK.
      this._toplam = new ToplamYoneticisi({
        table: oTable,
        perso: this._perso,
        columns: aMeta,
        entityPath: Config.ENTITY,
        orderBy: Config.ORDER_BY,                            // anahtar sırası: tam yüklemede sayfa kayması olmasın
        anaModel: function () { return that.getOwnerComponent().getModel(); },
        baslikYaz: function (iDetay) {
          that.getModel("ui").setProperty("/listTitle", that.i18n("list.count", [iDetay]));
        },
        // Liste okuma hatasının iletisi uygulamada (_onRequestFailed, gerçek SAP mesajı) — yöneticinin toast'ı geri çekilir
        // (aynı HTTP hatasına iki ileti çıkmasın).
        onListeHatasi: function () { /* ileti _onRequestFailed'da */ }
      });
      this._perso.setToplam(this._toplam);
      this.getView().setModel(this._toplam.getModel(), "tm");
      this._toplamMenu = new ToplamMenusu({ view: this.getView(), toplam: this._toplam });

      this.getRouter().getRoute("list").attachPatternMatched(this._onMatched, this);
      this.getRouter().attachRouteMatched(this._onRouteMatched, this);

      var oModel = this.getOwnerComponent().getModel();
      if (oModel && oModel.attachRequestFailed) { oModel.attachRequestFailed(this._onRequestFailed, this); }
    },

    onExit: function () {
      this.getRouter().detachRouteMatched(this._onRouteMatched, this);
      if (this._toplamMenu) { this._toplamMenu.destroy(); this._toplamMenu = null; }
      if (this._toplam) { this._toplam.destroy(); this._toplam = null; }
      if (this._perso) { this._perso.destroy(); }
      var oModel = this.getOwnerComponent().getModel();
      if (oModel && oModel.detachRequestFailed) { oModel.detachRequestFailed(this._onRequestFailed, this); }
    },

    // YALNIZ grid'in kendi okuma isteği: GET <servis>/<ENTITY> + (sorgu | son). Değişiklik ekranının anahtarlı okuması ve
    // yazma istekleri kendi ekranlarında raporlanır. 200 + 0 kayıt hata DEĞİLDİR.
    _gridIstegiMi: function (o) {
      var sYol = String(o.url || "").split("?")[0];
      var sSet = Config.ENTITY.replace(/^\//, "");
      if (String(o.method || "GET").toUpperCase() !== "GET") { return false; }
      return sYol.slice(-(sSet.length + 1)) === "/" + sSet;
    },

    _onRequestFailed: function (oEvent) {
      var o = oEvent.getParameters ? oEvent.getParameters() : {};
      if (!this._gridIstegiMi(o)) { return; }
      var oResp = o.response || {};
      var iStatus = parseInt(oResp.statusCode, 10) || 0;
      if (iStatus && iStatus < 400) { return; }
      if (this._bErrorOpen) { return; }
      this._bErrorOpen = true;
      var that = this;
      MessageBox.error(this.i18n("msg.dataError", [this.parseError(oResp)]), {
        onClose: function () { that._bErrorOpen = false; }
      });
    },

    // Liste ekranına (yeniden) giriş: güncel seçim süzgeçleriyle başla. `baslat()` HER girişte çağrılır (çıkışta durdur()).
    _onMatched: function () {
      this._perso.resetColumnFilters();                     // önceki aramanın bayat kolon filtreleri taşınmasın
      if (this._toplam) { this._toplam.baslat(); }
    },

    // Başka ekrana geçiş: süren tam yükleme iptal, bellek bırakılır.
    _onRouteMatched: function (oEvent) {
      if (this._toplam && oEvent.getParameter("name") !== "list") { this._toplam.durdur(); }
    },

    // Tablonun rowsUpdated olayı (view): Σ etiketleri + satır vurgusu yönetici çağrısıyla gelir (TÜKETİCİ YÜKÜMLÜLÜĞÜ).
    onUpdateFinished: function () {
      if (this._toplam) {
        this._toplam.rowsGuncellendi();
        if (this._toplam.jsonModu()) { return; }            // JSON modunda başlığı yönetici yazar (yalnız detay satırı sayısı)
      }
      var oBinding = this.byId("listTable").getBinding("rows");
      this.getModel("ui").setProperty("/listTitle", this.i18n("list.count", [oBinding ? oBinding.getLength() : 0]));
    },

    _tokensToFilter: function (sProp) {
      var aR = this.getModel("ui").getProperty("/filter/ranges/" + sProp) || [];
      var aInc = [], aExc = [];
      aR.forEach(function (oR) {
        var oF = rangeToFilter(sProp, oR);
        if (oF) { (oR.exclude ? aExc : aInc).push(oF); }
      });
      var aParts = [];
      if (aInc.length === 1) { aParts.push(aInc[0]); }
      else if (aInc.length > 1) { aParts.push(new Filter({ filters: aInc, and: false })); }
      aExc.forEach(function (oF) { aParts.push(oF); });
      if (!aParts.length) { return null; }
      return aParts.length === 1 ? aParts[0] : new Filter({ filters: aParts, and: true });
    },

    // Seçim ekranı süzgeçleri (AND). Kütüphane bunları kolon filtreleriyle VE ile birleştirir (perso.tumSuzgec()).
    // Tarih sınırlarının İKİSİ de seçilen takvim gününün UTC gece yarısıdır (BaseController.utcGun, FE-45).
    _buildFilters: function () {
      var aF = [];
      Object.keys(Config.FIELDS).forEach(function (sId) {
        var oF = this._tokensToFilter(Config.FIELDS[sId].prop);
        if (oF) { aF.push(oF); }
      }, this);
      var f = this.getModel("ui").getProperty("/filter") || {};
      var dFrom = this.utcGun(f.dateFrom), dTo = this.utcGun(f.dateTo);
      if (dFrom && dTo) { aF.push(new Filter(Config.DATE_PROP, FilterOperator.BT, dFrom, dTo)); }
      return aF;
    },

    onRefresh: function () {
      if (this._toplam) { this._toplam.yenile(); }
    },

    onColumns: function () { this._perso.openColumns(); },

    // Toplam / ara toplam menüsü — gövde kütüphanede (util/ToplamMenusu); durum modeli view'da "tm" adıyla durur.
    onToplam: function (oEvent) { this._toplamMenu.ac(oEvent.getSource()); },

    onOpen: function (oEvent) {
      var oCtx = oEvent.getSource().getBindingContext();
      if (!oCtx || oCtx.getProperty("_rt")) { return; }    // Σ (SUB/GT) satırı belge değildir — gezinme yok
      this.navTo("change", { key: encodeURIComponent(oCtx.getProperty(Config.CHANGE.key)) });
    },

    // Excel — gövde kütüphanede (util/ExcelAktar): kapsam sorusu, filtreye uyan tüm satırlar, toplam görünürken yalnız detay
    // (düzey özeti açıksa ekrandaki toplam satırları), "Uygulanan Filtre" sayfası.
    onExportExcel: function () {
      var that = this;
      ExcelAktar.aktar({
        table: this.byId("listTable"), perso: this._perso, toplam: this._toplam, dosyaAdi: Config.EXPORT_FILE,
        secimFiltreleri: function () { return that._secimFiltreleri(); }
      });
    },

    // Excel "Uygulanan Filtre" sayfası: seçim ekranında DOLU alanlar [{ etiket, deger }] (listeyi süzen küme ile aynı kaynak).
    // Tarih aralığı da yazılır — _buildFilters ile AYNI koşul (iki sınır dolu) ve AYNI değer (utcGun → UTC gece yarısı, UTC
    // biçimlenir: gönderilen süzgecin günü). Etiket seçim ekranındaki alanınki (fld.date); biçim Filter.view displayFormat'ı.
    _secimFiltreleri: function () {
      var f = this.getModel("ui").getProperty("/filter") || {};
      var aOut = [];
      Object.keys(Config.FIELDS).forEach(function (sId) {
        var c = Config.FIELDS[sId];
        var aT = ((f.ranges || {})[c.prop] || []).map(function (oR) { return oR.text; }).filter(Boolean);
        if (aT.length) { aOut.push({ etiket: this.i18n(c.lbl), deger: aT.join(", ") }); }
      }, this);
      var dFrom = this.utcGun(f.dateFrom), dTo = this.utcGun(f.dateTo);
      if (dFrom && dTo) {
        var oFmt = DateFormat.getDateInstance({ pattern: "dd.MM.yyyy", UTC: true });
        aOut.push({ etiket: this.i18n("fld.date"), deger: oFmt.format(dFrom) + " - " + oFmt.format(dTo) });
      }
      return aOut;
    }
  });
});
