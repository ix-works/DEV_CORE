sap.ui.define([
  "sap/ui/base/Object",
  "sap/ui/model/json/JSONModel",
  "sap/ui/model/type/Float",
  "sap/ui/table/Column",
  "sap/m/Text",
  "sap/m/Label",
  "sap/base/Log",
  "./PanelVeri",
  "./Config"
], function (BaseObject, JSONModel, FloatType, Column, Text, Label, Log, PanelVeri, Config) {
  "use strict";

  // ============================================================================================
  // ToplamPaneli — Toplamlar paneli okuma + kolon üretimi (FS FR-021, KR-022; ilk tüketici TS'i B4 "Sorgu sözleşmesi", B4.5 §2.8, B6).
  //
  // Panel, liste tavanını (Config.TOPLAM_TAVAN) aşan kümede ToplamYoneticisi PANEL modundayken sunucu toplamıyla (analitik V2 servis
  // <toplam servisi>, model `tot`, useBatch) doldurulur. Aile (miktar / tutar / ağırlık) × seviye (genel / 1. / 2.) başına ayrı
  // okuma, hepsi TEK `$batch`'te; üst seviye toplamı istemcide alt satırlardan türetilmez. Kesim + kesişim kuralları PanelVeri'dedir.
  //
  // Panel kolonları ana tablonun kolonlarından KLONLANIR (aynı hücre şablonu + biçimleyici: tutar fmtAmount, miktar/ağırlık fmtQty/fmtWeight, adet fmtCount, tarih
  // tipi …) — panel satırı ana satırla aynı prop adlarını taşıdığı için şablonlar değişmeden çalışır. Hata: `$batch`'in tümü ya da içindeki
  // herhangi bir okuma hata verirse kısmi sonuç GÖSTERİLMEZ (durum "hata").
  //
  // opts: { table (sap.ui.table.Table), model: fn → tot ODataModel, entitySet ("/<ToplamEntitySet>"), bundle, birimsizAtla? }
  // ============================================================================================

  var LOG_BILESEN = "com.example.sd.reuse.ToplamPaneli";
  var GRUP = "ortakTotPanel";                       // deferred batch grubu

  return BaseObject.extend("com.example.sd.reuse.util.ToplamPaneli", {

    constructor: function (opts) {
      BaseObject.call(this);
      this._o = opts;
      this._t = opts.table;
      this._pm = new JSONModel({ satirlar: [] });
      this._pm.setDefaultBindingMode("OneWay");
      this._t.setModel(this._pm);
      this._t.attachRowsUpdated(this._satirSiniflari, this);
      this._token = 0;
      this._handles = [];
      this._coz = null;               // süren guncelle() söz'ünü "iptal" ile sonlandıran işlev
      this._metaOlay = null;          // tot modelinde dinlenen metadataFailed işleyicisi (süren okuma için)
    },

    // Süren okumayı iptal et (sonucu yok sayılır; HTTP isteği abort edilir; bekleyen söz "iptal" ile çözülür).
    iptal: function () {
      this._token++;
      this._handles.forEach(function (h) { try { if (h && typeof h.abort === "function") { h.abort(); } } catch (e) { /* yok say */ } });
      this._handles = [];
      this._metaBirak();
      if (this._coz) { var f = this._coz; this._coz = null; f({ durum: "iptal" }); }
    },

    _metaBirak: function () {
      if (this._metaOlay) {
        try { this._metaOlay.model.detachMetadataFailed(this._metaOlay.fn); } catch (e) { /* yok say */ }
        this._metaOlay = null;
      }
    },

    temizle: function () {
      this.iptal();
      this._pm.setData({ satirlar: [] });
      this._t.setFixedBottomRowCount(0);
    },

    destroy: function () {
      this.iptal();
      if (this._t) { this._t.detachRowsUpdated(this._satirSiniflari, this); }
      BaseObject.prototype.destroy.apply(this, arguments);
    },

    // p: { kolonlar: [{col, meta}] (ana tablo kolonları, tablo sırasıyla), gt, seviyeler: [key…], yonler: [desc?…] (seviyelerle hizalı; kullanıcı yönü), filter: sap.ui.model.Filter|null }
    // Dönüş: Promise → { durum: "ok"|"hata"|"iptal", kesildi, bos }
    guncelle: function (p) {
      var that = this;
      this.iptal();                                       // önceki okumayı abort et (bayat yanıt yeni isteklerin handle'larını silmesin)
      var iTok = ++this._token;
      // `istemci` ölçüler (ör. adet: sunucu toplam servisinde YOK) panele girmez; yalnız JSON modunda satır arası toplanır.
      var aSum = p.kolonlar.filter(function (x) { return x.meta.sum && !x.meta.istemci && x.col.getVisible(); }).map(function (x) { return x.meta; });
      var aAile = PanelVeri.aileler(aSum);
      var mMeta = {};
      p.kolonlar.forEach(function (x) { mMeta[x.meta.key] = x; });
      var aKirMeta = p.seviyeler.map(function (k) { return mMeta[k].meta; });

      if (!aAile.length || (!p.gt && !aKirMeta.length)) {
        this._pm.setData({ satirlar: [] });
        this._kolonlariKur(p.kolonlar, aKirMeta, aAile, false);
        this._t.setFixedBottomRowCount(0);
        return Promise.resolve({ durum: "ok", kesildi: false, bos: true });
      }

      var aQ = PanelVeri.sorgular({
        aileler: aAile, kirilim: p.seviyeler, yon: p.yonler || [], genel: p.gt,
        max: Config.PANEL_GRUP_MAX, l0Top: Config.PANEL_L0_MAX + 1
      });
      var oM = this._o.model();
      // tot $metadata yüklenemediyse (403/404, yetki/servis yok) V2 okumayı metadata.loaded() arkasına asar ve success/error hiç koşmaz:
      // istek atmadan hata durumuna düş (kısmi sonuç yok). Sayfa yenilenmeden toparlanmaz (model metadata'yı bir kez yükler).
      if (oM.isMetadataLoadingFailed && oM.isMetadataLoadingFailed()) {
        Log.error("Toplamlar paneli: tot servisinin $metadata'sı yüklenemedi", undefined, LOG_BILESEN);
        this._pm.setData({ satirlar: [] });
        this._t.setFixedBottomRowCount(0);
        return Promise.resolve({ durum: "hata" });
      }
      var aDef = oM.getDeferredGroups() || [];
      if (aDef.indexOf(GRUP) < 0) { oM.setDeferredGroups(aDef.concat([GRUP])); }

      return new Promise(function (resolve) {
        var mSonuc = {}, iBekle = aQ.length, bHata = false, bBitti = false;
        function bitir(o) {
          if (bBitti) { return; }
          bBitti = true;
          if (iTok === that._token) { that._handles = []; that._coz = null; that._metaBirak(); }   // bayat okuma yeni okumanın durumunu silmesin
          resolve(o);
        }
        that._coz = bitir;
        // okuma sürerken $metadata başarısız olursa istekler hiç gitmez: panel hata durumuna düşsün, askıda kalmasın
        var fnMeta = function () {
          if (iTok !== that._token || bBitti) { return; }
          Log.error("Toplamlar paneli: tot servisinin $metadata'sı yüklenemedi (okuma sürerken)", undefined, LOG_BILESEN);
          that._handles.forEach(function (h) { try { if (h && typeof h.abort === "function") { h.abort(); } } catch (e) { /* yok say */ } });
          that._pm.setData({ satirlar: [] });
          that._t.setFixedBottomRowCount(0);
          bitir({ durum: "hata" });
        };
        that._metaBirak();
        oM.attachMetadataFailed(fnMeta);
        that._metaOlay = { model: oM, fn: fnMeta };
        function say() {
          iBekle--;
          if (iBekle > 0 || bBitti) { return; }
          if (iTok !== that._token) { bitir({ durum: "iptal" }); return; }
          if (bHata) { that._pm.setData({ satirlar: [] }); that._t.setFixedBottomRowCount(0); bitir({ durum: "hata" }); return; }
          var oR = PanelVeri.birlestir({
            sorgular: aQ, sonuc: mSonuc, kirilim: aKirMeta.map(function (m) { return { key: m.key, type: m.type }; }),
            max: Config.PANEL_GRUP_MAX, l0Max: Config.PANEL_L0_MAX, etiket: that._o.bundle.getText("tot.grandLabel"),
            birimsizAtla: that._o.birimsizAtla === true
          });
          if (oR.hata) {
            Log.error("Toplamlar paneli sözleşmesi bozuk: " + oR.neden, undefined, LOG_BILESEN);
            that._pm.setData({ satirlar: [] });
            that._t.setFixedBottomRowCount(0);
            bitir({ durum: "hata" });
            return;
          }
          that._kolonlariKur(p.kolonlar, aKirMeta, aAile, p.gt);
          that._pm.setData({ satirlar: oR.satirlar });
          that._gtSabitle(oR.gtSayisi);
          bitir({ durum: "ok", kesildi: oR.kesildi, bos: oR.bos });
        }

        aQ.forEach(function (q) {
          var oH = oM.read(that._o.entitySet, {
            groupId: GRUP,
            filters: p.filter ? [p.filter] : [],
            urlParameters: q.orderby ? { "$select": q.select, "$orderby": q.orderby, "$top": q.top } : { "$select": q.select, "$top": q.top },   // birimsiz aile + genel toplam: sıralanacak alan yok
            success: function (oData) {
              if (iTok !== that._token) { say(); return; }
              if (oData && oData.__next) {                           // açık $top'a rağmen sunucu sayfaladı: sözleşme dışı ⇒ hata
                bHata = true;
                Log.error("Toplamlar paneli: yanıtta __next var (açık $top'a rağmen)", q.id, LOG_BILESEN);
              } else {
                mSonuc[q.id] = (oData && oData.results) || [];
              }
              say();
            },
            error: function (oErr) {
              if (iTok === that._token) {
                bHata = true;
                Log.error("Toplamlar paneli okuması başarısız", JSON.stringify({
                  okuma: q.id, statusCode: oErr && oErr.statusCode, mesaj: oErr && oErr.message,
                  responseText: oErr && oErr.responseText ? String(oErr.responseText).slice(0, 300) : undefined
                }), LOG_BILESEN);
              }
              say();
            }
          });
          that._handles.push(oH);
        });
        oM.submitChanges({ groupId: GRUP });
      });
    },

    // ── kolonlar ─────────────────────────────────────────────────────────────────────────────
    // [etiket sütunu (genel toplam varsa)] [kırılım kolonları] [her aile: görünür ölçüler + birim]. Hücre şablonu ana kolondan klonlanır.
    // Kırılım kolonu bir ailenin birim kolonunun kendisiyse birim sütunu tekrarlanmaz.
    _kolonlariKur: function (aKolon, aKirMeta, aAile, bGenel) {
      var oT = this._t, mX = {}, mKir = {};
      aKolon.forEach(function (x) { mX[x.meta.key] = x; });
      aKirMeta.forEach(function (m) { mKir[m.key] = true; });
      oT.destroyColumns();

      if (bGenel) {
        oT.addColumn(new Column({
          width: "9rem", label: new Label({ text: "" }),
          template: new Text({ text: "{_etiket}", wrapping: false })
        }));
      }
      var that = this;
      function ekle(sKey) {
        var x = mX[sKey];
        if (!x) { return; }
        oT.addColumn(that._klon(x));
      }
      aKirMeta.forEach(function (m) { ekle(m.key); });
      aAile.forEach(function (f) {
        f.olcu.forEach(ekle);
        if (!mKir[f.unit]) { ekle(f.unit); }
      });
    },

    _klon: function (x) {
      var oCol = x.col, oM = x.meta, oTpl;
      if (oM.ek && oM.ek.length) {
        // Çok parçalı hücre (İndirim Oranı: kod boşsa hücre boş) — panelde kod okunmaz (toplam servisinde kırılım değil): oranın kendisi
        oTpl = new Text({
          text: { path: oM.path, type: new FloatType({ minFractionDigits: 2, maxFractionDigits: 2, groupingEnabled: false }) },
          wrapping: false, textAlign: "End", width: "100%"
        });
      } else {
        oTpl = oCol.getTemplate().clone();
      }
      var oLbl = oCol.getLabel();
      return new Column({
        width: oCol.getWidth(), hAlign: oCol.getHAlign(),
        label: oLbl && typeof oLbl.clone === "function" ? oLbl.clone() : new Label({ text: oM.text }),
        template: oTpl
      });
    },

    // Genel toplam satırları (k) panelin altında SABİT: yalnız k görünür satırdan küçükse (UI5 setFixedBottomRowCount aksi halde Log.error).
    _gtSabitle: function (iK) {
      var oT = this._t, iHedef = (iK > 0 && iK < oT.getVisibleRowCount()) ? iK : 0;
      if (oT.getFixedBottomRowCount() !== iHedef) { oT.setFixedBottomRowCount(iHedef); }
    },

    _satirSiniflari: function () {
      this._t.getRows().forEach(function (oRow) {
        var oCtx = oRow.getBindingContext(), o = oCtx ? oCtx.getObject() : null, sRt = o && o._rt;
        [oRow.getDomRef(), document.getElementById(oRow.getId() + "-fixed")].forEach(function (el) {
          if (!el) { return; }
          el.classList.toggle("ortakTotSub", sRt === "SUB");
          el.classList.toggle("ortakTotGt", sRt === "GT");
        });
      });
    }
  });
});
