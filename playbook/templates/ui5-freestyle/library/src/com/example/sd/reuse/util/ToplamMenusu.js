sap.ui.define([
  "sap/ui/base/Object",
  "sap/ui/core/Fragment"
], function (BaseObject, Fragment) {
  "use strict";

  // ============================================================================================
  // ToplamMenusu — Toplam / ara toplam menüsü sarmalayıcısı (kütüphane TS'i §5.7). Bugün her tüketicinin BaseController'ında kopya duran
  // `onToplam / onTotGt / onTotSeviye1 / onTotSeviye2 / onTotKaldir / onExitToplam` (+ fragment yükleme) tek modülde toplanır; YENİ MANTIK içermez.
  //
  //   new ToplamMenusu({ view: oView, toplam: oToplamYoneticisi, onek?: "<önek>" })
  //   onek          İsteğe bağlı kimlik öneki: aynı view'da birden çok menü (her biri kendi yöneticisiyle) için — popover kimlikleri
  //                 `<viewId>--<onek>--totPopover` … olur (duplicate ID olmaz). Verilmezse fragment kimlik öneki = view.getId() (bugünkü).
  //   ac(oButon)    Popover'ı bir kez `Fragment.load` ile yükler (denetleyici = bu modülün kendisi), `tm` modelini popover'a KENDİ yöneticisinden
  //                 bağlar (`setModel(toplam.getModel(), "tm")` — view'daki tm'ye bağımlılık yok) ve `oView.addDependent` ile view'a bağlar
  //                 (`ortak` / `i18n` ResourceModel'leri view bağlamından gelir); açıksa kapatır; açmadan önce
  //                 `toplam.secenekleriYenile()` ile seçenekleri görünür kolonlardan kurar.
  //   destroy()     Popover'ı yok eder (ToplamYoneticisi'ni YOK ETMEZ — tüketici ayrıca destroy eder).
  //
  // Tüketici: Toplam düğmesi / `tm>/ilerleme` / `tm>/asiriMetin` şeridi için `tm` modeli = `yonetici.getModel()` (view ya da tablo düzeyinde
  // setModel); `ortak` ResourceModel'i manifest'te (K-T11). Popover'ın kendi `tm`'si menüden gelir.
  // ============================================================================================

  return BaseObject.extend("com.example.sd.reuse.util.ToplamMenusu", {

    constructor: function (opts) {
      BaseObject.call(this);
      this._view = opts.view;
      this._toplam = opts.toplam;
      this._onek = opts.onek || "";                          // boş = fragment kimlik öneki view.getId() (bugünkü)
      this._pop = null;                                      // Promise<ResponsivePopover> (bir kez yüklenir)
    },

    ac: function (oButon) {
      var oView = this._view;
      if (!this._pop) {
        this._pop = Fragment.load({
          id: this._onek ? oView.createId(this._onek) : oView.getId(),
          name: "com.example.sd.reuse.fragment.ToplamPopover",
          controller: this
        }).then(function (oPop) {
          oPop.setModel(this._toplam.getModel(), "tm");
          oView.addDependent(oPop);
          return oPop;
        }.bind(this));
      }
      this._pop.then(function (oPop) {
        if (oPop.isOpen()) { oPop.close(); return; }
        this._toplam.secenekleriYenile();                    // seçenekler görünür + sıralanabilir + toplanmayan kolonlardan
        oPop.openBy(oButon);
      }.bind(this));
    },

    // ── fragment işleyicileri (denetleyici = bu modül) ──
    onTotGt: function (oEvent) { this._toplam.setGenel(oEvent.getParameter("selected")); },
    onTotSeviye1: function (oEvent) { this._toplam.setSeviye(0, oEvent.getParameter("selectedItem").getKey()); },
    onTotSeviye2: function (oEvent) { this._toplam.setSeviye(1, oEvent.getParameter("selectedItem").getKey()); },
    onTotKaldir: function () { this._toplam.seviyeKaldir(); },
    onTotDuzey: function (oEvent) { this._toplam.setDuzey(oEvent.getParameter("selectedIndex")); },

    destroy: function () {
      if (this._pop) {
        this._pop.then(function (oPop) { oPop.destroy(); });
        this._pop = null;
      }
      BaseObject.prototype.destroy.apply(this, arguments);
    }
  });
});
