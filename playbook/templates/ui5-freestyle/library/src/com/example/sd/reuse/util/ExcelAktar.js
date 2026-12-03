sap.ui.define([
  "sap/m/MessageToast",
  "sap/m/MessageBox",
  "sap/ui/export/Spreadsheet",
  "sap/ui/export/library",
  "sap/ui/core/Lib",
  "sap/base/Log"
], function (MessageToast, MessageBox, Spreadsheet, exportLibrary, Lib, Log) {
  "use strict";

  // ============================================================================================
  // ExcelAktar — ortak Excel dışa aktarma (kütüphane TS'i §5.9, K-T08/K-T17). Taban: ilk tüketicinin `BaseController._exportExcel / _doExport / _kindToEdm`
  // gövdeleri BİREBİR; ekler: `Spreadsheet.build()` zincirinde `.catch` (Log.error; MessageBox.error(exp.fail) YALNIZ UI5'in pencere açmadığı redde —
  // `UI5_PENCERESIZ_RED`; işleme hatasında pencere tektir, UI5'inki; iptalde hata nesnesi boş → ne log ne mesaj — TS §5.9.2 satır 13),
  // "Uygulanan Filtre" sayfası (§5.9.6) ve kapsam diyaloğu `contentWidth`.
  //
  //   ExcelAktar.aktar({ table, perso, toplam?, dosyaAdi, secimFiltreleri?, veri? })
  //     table    sap.ui.table.Table  — `rows` binding'i yoksa SESSİZ dönüş; veri kümesi BOŞSA da SESSİZ dönüş (kapsam diyaloğu/toast/dosya YOK; aşağıdaki sıfır satır notu)
  //     perso    TablePersonalizer   — `getColumnsForExport(bAll)` → [{label, property, kind, etiketEki?, scale?, boolMetin?}]
  //                                    (etiketEki: Excel başlığı `label + " " + etiketEki`)
  //     toplam   ToplamYoneticisi    — isteğe bağlı: `toplamGorunur()` (bilgi mesajı) · `duzey()` · `excelVeri()` (JSON modunda hazır dizi, aksi null)
  //     dosyaAdi string              — `.xlsx` adı
  //     veri     function(bAll)      — isteğe bağlı: satırları dizi olarak veren işlev (ör. JSON `ClientListBinding` — süzülmüş + sıralı TÜM satırlar:
  //                                    `getContexts(0, getLength()).map(c => c.getObject())`). Öncelik: `toplam.excelVeri()` > `veri()` > `rows` binding. bAll = kolon kapsamı
  //                                    (satır kümesi ondan bağımsızdır).
  //     satirIsle function(r): obj   — (1.3.0, H11) isteğe bağlı: dizi kaynağında (`toplam.excelVeri()` ya da `veri()`) her DETAY satırının SIĞ KOPYASI verilir, dönen nesne yazılır
  //                                    (ekrandaki satır değişmez; koşullu boş hücre gibi kurallar). Toplam satırında (`_rt`) ve OData binding'de ÇAĞRILMAZ.
  //     secimFiltreleri              — isteğe bağlı: seçim ekranı süzgeçleri, [{ etiket, deger }] (dizi ya da dizi döndüren işlev). Kütüphane buna
  //                                    perso.kolonFiltreleri() (aktif kolon-başlığı filtreleri) ekler; toplam boş değilse dosyaya "Uygulanan Filtre"
  //                                    sayfası yazılır (`workbook.context.metainfo` + `metaSheetName` — Spreadsheet'in dokümante alanı; süzgeç yoksa
  //                                    sayfa hiç oluşmaz). Veri kaynağı değişmez (aşağıdaki not).
  //
  // Akış: sıfır satır koruması (boşsa SESSİZ dönüş) → bilgi mesajı (toplam görünürken) → kapsam sorusu (Görünür / Tüm kolonlar / İptal) → Spreadsheet.
  // Veri kaynağı = `(toplam && toplam.excelVeri()) || veri() || oRowBinding`: JSON modunda hazır DİZİ (Spreadsheet `{data,type:"array"}` nesnesini kabul etmez —
  // null döner; JSON binding verilseydi toplam satırları da dosyaya girerdi), aksi halde OData binding'in kendi istekleri (model/XHR YARATILMAZ — FE-48).
  // Sıfır satır (tek standart, tüm tüketiciler): sayım aynı öncelikle yapılır — dizi kaynaklarında `length === 0`, OData binding'de uzunluk KESİN
  // (`isLengthFinal()`) ve `getLength() === 0`; uzunluk henüz kesin değilse koruma devreye girmez.
  // ============================================================================================

  var EdmType = exportLibrary.EdmType;
  var LOG_BILESEN = "com.example.sd.reuse.ExcelAktar";

  function kindToEdm(k) {
    return k === "date" ? EdmType.Date
         : k === "time" ? EdmType.Time
         : k === "numeric" ? EdmType.Number
         : k === "boolean" ? EdmType.Boolean       // H8 (1.3.0)
         : EdmType.String;
  }

  // "Uygulanan Filtre" sayfası: seçim ekranı süzgeçleri (tüketici) + aktif kolon filtreleri (perso). Hiç süzgeç yoksa undefined ⇒ workbook.context set edilmez.
  function baglam(oPerso, vSecim, oB) {
    var aSecim = (typeof vSecim === "function" ? vSecim() : vSecim) || [];
    var aKolon = (oPerso && oPerso.kolonFiltreleri) ? oPerso.kolonFiltreleri() : [];
    var aItems = aSecim.concat(aKolon)
      .filter(function (o) { return o && o.etiket && o.deger !== undefined && o.deger !== null && String(o.deger) !== ""; })
      .map(function (o) { return { key: String(o.etiket), value: String(o.deger) }; });
    if (!aItems.length) { return undefined; }
    var sAd = oB.getText("exp.appliedFilter");
    return { metaSheetName: sAd, metainfo: [{ name: sAd, items: aItems }] };
  }

  // Veri kaynağı önceliği: toplam.excelVeri() > veri() > null (⇒ rows binding). bAll yalnız `veri`ye iletilir.
  function veriDizisi(oToplam, fnVeri, bAll) {
    return (oToplam ? oToplam.excelVeri() : null) || (typeof fnVeri === "function" ? fnVeri(bAll) : null);
  }

  // Sıfır satır: diyalog açılmadan ÖNCE. Dizi kaynağı → length === 0; yoksa OData binding → uzunluk kesinse getLength() === 0.
  function veriBosMu(oRowBinding, oToplam, fnVeri) {
    var aVeri = veriDizisi(oToplam, fnVeri, false);
    if (aVeri) { return aVeri.length === 0; }
    return oRowBinding.isLengthFinal() && oRowBinding.getLength() === 0;
  }

  // H11 (1.3.0): dizi kaynağında her DETAY satırı `satirIsle(kopya)`'dan geçer; `kopya` satırın SIĞ kopyasıdır (ekrandaki/yöneticideki nesne değişmez), dönen nesne yazılır.
  // Toplam satırına (`_rt` dolu: Düzey özeti açıkken `excelVeri()` Σ/GT satırlarını verir) UYGULANMAZ — toplamı 0 olan Σ "veri yok" değildir.
  // İşlev nesne döndürmezse kopya yazılır. İşlev atarsa dosya YAZILMAZ (yarım işlenmiş veri Excel'e girmesin): Log.error + exp.fail.
  function satirlariIsle(aVeri, fnIsle) {
    return aVeri.map(function (r) {
      if (!r || r._rt) { return r; }
      var oKopya = Object.assign({}, r);
      var oSonuc = fnIsle(oKopya);
      return (oSonuc && typeof oSonuc === "object") ? oSonuc : oKopya;
    });
  }

  function dosyaYaz(oRowBinding, oPerso, oToplam, bAll, sFileName, oB, vSecim, fnVeri, fnSatirIsle) {
    var aVeri = veriDizisi(oToplam, fnVeri, bAll);
    if (aVeri && typeof fnSatirIsle === "function") {     // OData binding'de çağrılmaz (Spreadsheet koşullu boş üretemez)
      try { aVeri = satirlariIsle(aVeri, fnSatirIsle); }
      catch (e) {
        Log.error("Excel satirIsle işlevi hata verdi; dosya yazılmadı.", String(e && e.message || e), LOG_BILESEN);
        MessageBox.error(oB.getText("exp.fail"));
        return;
      }
    }
    var aCols = oPerso.getColumnsForExport(bAll).map(function (c) {
      var o = { label: c.etiketEki ? c.label + " " + c.etiketEki : c.label, property: c.property, type: kindToEdm(c.kind) };
      // Excel hücre format kodu (locale-bağımsız) — tüm tarihler dd/mm/yyyy
      if (c.kind === "date") { o.format = "dd/mm/yyyy"; }
      if (c.kind === "numeric" && typeof c.scale === "number") { o.scale = c.scale; }   // H12: ondalık hane (sayaç → 0); yoksa alan YOK ⇒ General
      if (c.kind === "boolean") {   // H8: hücre 1/0 kalır, görünüm biçim kodu "<doğru>";;"<yanlış>" — kolonun boolMetin'i (ekrandaki metin) yoksa Evet/Hayır
        o.trueValue = c.boolMetin ? c.boolMetin[0] : oB.getText("exp.true");
        o.falseValue = c.boolMetin ? c.boolMetin[1] : oB.getText("exp.false");
      }
      return o;
    });
    var oWorkbook = { columns: aCols };
    var oCtx = baglam(oPerso, vSecim, oB);
    if (oCtx) { oWorkbook.context = oCtx; }
    var oSheet = new Spreadsheet({
      workbook: oWorkbook,
      dataSource: aVeri || oRowBinding,
      fileName: sFileName,
      worker: false
    });
    oSheet.build()
      .then(function () { MessageToast.show(oB.getText("exp.done")); })
      .catch(function (e) {
        if (!e) { return; }                                                           // iptal (satır sınırı uyarısı) → ne log ne mesaj
        Log.error("Excel dışa aktarma başarısız", String(e.message || e), LOG_BILESEN);
        if (UI5_PENCERESIZ_RED(e)) {                                                  // işleme hatasında UI5 kendi hata penceresini açar → ikinci kutu yok
          MessageBox.error(oB.getText("exp.fail"));
        }
      })
      .finally(function () { oSheet.destroy(); });
  }

  // UI5 1.120 `Spreadsheet.build()` red yolları (kaynak: createBuildPromise): işleme hatası (dizgi) → UI5 `ExportDialog.showErrorMessage`
  // pencereyi KENDİSİ açar; aşağıdakilerde pencere açmaz → kullanıcıya `exp.fail` gösterilir. Kod kapısı-3 F1 (çift pencere ölçüldü).
  function UI5_PENCERESIZ_RED(e) {
    if (e instanceof Error) { return true; }                                        // ayar doğrulama / beklenmeyen istisna
    var s = String(e);
    return s === "No columns to export." || s.indexOf("Cannot start export") === 0;
  }

  function aktar(o) {
    var oRowBinding = o.table.getBinding("rows");
    if (!oRowBinding) { return; }
    if (veriBosMu(oRowBinding, o.toplam || null, o.veri)) { return; }                  // sıfır satır: sessiz dönüş (diyalog/toast/dosya YOK)
    var oB = Lib.getResourceBundleFor("com.example.sd.reuse");
    var oToplam = o.toplam || null;
    if (oToplam && oToplam.toplamGorunur()) {
      // Düzey özeti açıkken Excel'e ekrandaki toplam satırları gider (detay yok) — farklı bilgi notu
      var sNot = (oToplam.jsonModu() && oToplam.duzey() > 0) ? "exp.totalsNoteDuzey" : "exp.totalsNote";
      MessageToast.show(oB.getText(sNot), { duration: 5000, width: "30em" });
    }
    MessageBox.show(oB.getText("exp.scopeMsg"), {
      icon: MessageBox.Icon.QUESTION,
      title: oB.getText("exp.title"),
      actions: [oB.getText("exp.visible"), oB.getText("exp.all"), MessageBox.Action.CANCEL],
      contentWidth: "30rem",                                                          // 3 TR etiketli buton tek satırda (varsayılan genişlikte ••• menüsüne düşüyordu — kardeş uygulama E2E 2026-09-26)
      onClose: function (sAction) {
        if (sAction === MessageBox.Action.CANCEL || !sAction) { return; }
        dosyaYaz(oRowBinding, o.perso, oToplam, sAction === oB.getText("exp.all"), o.dosyaAdi, oB, o.secimFiltreleri, o.veri, o.satirIsle);
      }
    });
  }

  return { aktar: aktar };
});
