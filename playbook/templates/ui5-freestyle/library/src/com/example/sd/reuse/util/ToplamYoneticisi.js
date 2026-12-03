sap.ui.define([
  "sap/ui/base/Object",
  "sap/ui/model/json/JSONModel",
  "sap/ui/model/Sorter",
  "sap/m/MessageToast",
  "sap/base/Log",
  "sap/ui/core/Lib",
  "./Toplam",
  "./TumSatir",
  "./ToplamPaneli",
  "./Config"
], function (BaseObject, JSONModel, Sorter, MessageToast, Log, Lib, Toplam, TumSatir, ToplamPaneli, Config) {
  "use strict";

  // ============================================================================================
  // ToplamYoneticisi — toplam / ara toplam mod makinesi (FS FR-018…FR-021, KR-018…KR-024; ilk tüketici TS'i B4.5 §2.1–§2.6).
  //
  //   ODATA      sayfalı OData binding (bugünkü davranış)
  //   YUKLENIYOR tüm satırlar arka planda yükleniyor (tablo busy)
  //   JSON       tüm satırlar istemcide; detay + ara toplam + genel toplam satırları aynı gridde (satır arası)
  //   PANEL      N > Config.TOPLAM_TAVAN: liste sayfalı kalır, satır arası toplam YOK; toplamlar Toplamlar panelinde (sunucu toplamı,
  //              ToplamPaneli: ikinci OData modeli `tot`, FS FR-021 / KR-022; TS B4.5 §2.8)
  //
  // Karar tablosu (§2.1):  (genel toplam ∨ ara toplam seçili) ∧ N ≤ tavan → tam yükleme → JSON
  //                        (genel toplam ∨ ara toplam seçili) ∧ N > tavan → PANEL · aksi halde ODATA (tam yükleme YOK)
  //
  // Tablonun `rows` bağlaması BU sınıfça yönetilir: ODATA/PANEL'de sahip bileşenin OData modeline, JSON'da tablo düzeyindeki
  // JSON modeline (setModel) bağlanır; kolon şablonları aynı kalır. Seçim ekranı süzgeçleri SUNUCUDADIR (yükleme sorgusu);
  // istemcide yalnız SIRALAMA yapılır (kolon filtresi değişince sunucudan yeniden yüklenir — L-1b). Excel'e giden dizi gösterim dizisi DEĞİL,
  // süzülmüş + sıralanmış ham detay dizisidir (toplam satırı sızmaz).
  //
  // opts: { table, perso, columns (columnsMeta: key,path,colId,text,type,sum?), entityPath, orderBy,
  //         entityPath: dizge ("/<EntitySet>") YA DA işlev (function(): string) — işlev her çözümlemede yeniden çağrılır (`_yol`; yan etkisiz olmalı);
  //         yol değişince tüketici `baslat()` çağırır. İşlev boş/dizge-dışı dönerse Log.error + tablo bağlanmaz.
  //         bundle, anaModel: fn → ODataModel, baslikYaz: fn(detaySayisi),
  //         panelTable? (sap.ui.table.Table), panelModel? (fn → `tot` ODataModel), panelEntity? ("/<ToplamEntitySet>"),
  //         birimsizAtla? (true: birimi boş satır toplama katılmaz — Toplam.js),
  //         onListeHatasi? (function(oEvt): liste okunamadığında (binding dataReceived, veri yok) yöneticinin `tot.listLoadFailed` toast'ı yerine bir kez çağrılır;
  //         hata iletisinin sahibi uygulamadır — verilmezse toast aynen çıkar) }
  // Ek özellikler: `columns[].sum === "-"` birimsiz aile (ör. adet) · `columns[].istemci` ölçü (ör. adet) yalnız JSON modunda toplanır,
  // PANEL'de sorgulanmaz ve panel altında bilgi notu görünür.
  //
  // KAYNAK KİPİ (1.3.0, H10 — L-1b'ye AÇIK İSTİSNA): `opts.kaynak: function(): Array<object>` verilirse OData bağlaması / TumSatir / panel YOKTUR;
  // veri uygulamanın belleğindeki dizidir (ör. function import çıktısı). Yönetici tabloyu her zaman kendi JSON modeline bağlar, süzgeci (perso.tumSuzgec())
  // İSTEMCİDE uygular ve her süzgeç/sıra/menü/Düzey değişiminde yeniden hesaplar. `entityPath`, `anaModel`, `panel*`, `orderBy` yok sayılır.
  //   opts.modelAdi?   adlı model (tablo satırları `res>…` gibi adlı modelde bağlıysa; yalnız `kaynak` ile anlamlı)
  //   opts.onDegisti?  function(): gösterilen satır kümesi/sırası değiştiğinde (kaynak kipinde süzgeç · sıra; HER kipte Toplam menüsü · varyant `tot` · Düzey özeti · kolon gizlenince düşen ara toplam seviyesi — seçim/panel sıfırlama yeri). `baslat`'ta ÇAĞRILMAZ.
  //   columns[].araToplamYok  true: kolon ara toplam kırılım menüsüne ve Genel Toplam etiket hücresi seçimine alınmaz (hücresi `setText` taşımayan kolonlar).
  // `modelAdi` yalnız `kaynak` ile okunur; `onDegisti` ve `columns[].araToplamYok` HER kipte okunur; `entityPath` kipi (L-1b: sunucu otorite, yerel süzme yok) aynen çalışır.
  // ============================================================================================

  var LOG_BILESEN = "com.example.sd.reuse.ToplamYoneticisi";

  return BaseObject.extend("com.example.sd.reuse.util.ToplamYoneticisi", {

    constructor: function (opts) {
      BaseObject.call(this);
      this._o = opts;
      this._t = opts.table;
      this._meta = opts.columns;
      // Metin kaynağı = kütüphane bundle'ı (TS §5, K-T07): `opts.bundle` verilirse yok sayılır + uyarı (geçiş kolaylığı).
      if (opts.bundle) {
        Log.warning("`bundle` seçeneği kütüphanede yok sayılır (metinler kütüphane bundle'ından gelir); tüketici satırını silin.", undefined, LOG_BILESEN);
      }
      this._bundle = Lib.getResourceBundleFor("com.example.sd.reuse");
      this._dz = 0;                    // düzey özeti (§5.5.1): 0 = Detayları göster · 1 = yalnız 1. düzey toplamlar · 2 = yalnız 2. düzey toplamlar
      this._gosterim = null;           // son hesaplanan gösterim dizisi (düzey özetinde süzülmüş) — Excel kopyası için
      this._gosterimLvl = [];          // o hesapta kullanılan ara toplam kolonları (key)

      this._byKey = {}; this._byPath = {}; this._byColId = {};
      this._unitKeys = {};
      this._meta.forEach(function (m) {
        this._byKey[m.key] = m; this._byPath[m.path] = m; this._byColId[m.colId] = m;
        if (m.sum) { this._unitKeys[m.sum] = true; }
      }, this);

      this._mod = "ODATA";
      this._gt = true;                 // AK-1: genel toplam varsayılan AÇIK
      this._lvl = [];                  // ara toplam kolonları (key), en çok SEVIYE_MAX
      this._N = null;                  // OData binding'in son bilinen satır sayısı (Inline count)
      this._ham = null;                // yüklenen ham satırlar (JSON modu)
      this._detay = null;              // süzülmüş + sıralanmış ham detay dizisi (Excel girdisi)
      this._yuklemeImzasi = null;      // tam yüklemede uygulanmış kolon filtresi imzaları
      this._hataImza = null;           // yükleme başarısız olduğu durumun imzası (aynı durumda döngüye girme)
      this._token = 0;                 // monoton sayaç: eski yükleme sonucu yeni listeyi bozmasın
      this._suzgecOkumaBekliyor = false; // sıradaki liste yanıtı süzgeç değişiminin okuması mı (PANEL hata dalı için)
      this._okumaHataBildirildi = false; // liste okuma hatası kullanıcıya bildirildi mi (bir binding için bir kez)
      this._aktif = false;             // ekran etkin mi (baslat → true, durdur → false): çıkıştan sonra gelen ilk OData sayfası tam yüklemeyi BAŞLATMASIN
      this._siralama = [];             // kullanıcı sıralaması [{prop, desc}] (iki modda ortak)
      this._levelSort = null;          // PANEL'de OData binding'e uygulanmış ara toplam sıralaması anahtarı
      this._gtK = 0;                   // genel toplam satır sayısı (k) — JSON modunda son hesaplanan
      this._temizlenecek = false;      // JSON'dan çıkıldı: satır sınıfları/Σ etiketleri bir kez temizlenecek

      this._json = new JSONModel({ satirlar: [] });
      this._json.setDefaultBindingMode("OneWay");

      // Popover / araç çubuğu durum modeli ("tm"; "tot" adı Toplamlar paneli servis modeline ayrılmıştır)
      this._tm = new JSONModel({
        gt: true, l1: "", l2: "", secenek1: [], secenek2: [], l2Etkin: false, dz: 0, dzEtkin: false, dz2Etkin: false,
        asiri: false, asiriMetin: "", yukleniyor: false, ilerleme: "",
        panelGorunur: false, panelYukleniyor: false, panelHata: false, panelKesildi: false, panelKesildiMetin: ""
      });
      this._tm.setDefaultBindingMode("OneWay");

      // Toplamlar paneli (Parti C): panelTable verilmediyse panel yoktur (PANEL modunda yalnız bilgi mesajı).
      this._kaynakKipi = typeof opts.kaynak === "function";   // H10: dış-dizi kaynağı (OData bağlaması / panel yok)
      this._kaynakAsiri = false;                              // H10: kaynak N > Config.TOPLAM_TAVAN (yalnız `baslat`'ta, tam kümeden kurulur)
      this._panel = (opts.panelTable && !this._kaynakKipi)
        ? new ToplamPaneli({ table: opts.panelTable, model: opts.panelModel, entitySet: opts.panelEntity, bundle: this._bundle, birimsizAtla: opts.birimsizAtla })
        : null;
      this._panelImza = null;          // son okunan/okunan panel durumunun imzası (aynı durumda yeniden okuma yok → döngü yok)
      this._ps = { goster: false, yukleniyor: false, hata: false, kesildi: false };

      this._t.attachSort(this._onSort, this);
    },

    getModel: function () { return this._tm; },

    // ── yaşam döngüsü ─────────────────────────────────────────────────────────────────────────
    // Liste ekranına (yeniden) girişte ve Yenile'de: veri seti geçersiz, OData modu + güncel süzgeçle yeniden başla.
    baslat: function () {
      this._token++;
      this._aktif = true;
      this._ham = null; this._detay = null; this._yuklemeImzasi = null; this._hataImza = null;
      if (this._kaynakKipi) { this._kaynakBaslat(); return; }   // H10: OData bağlaması yok; dizi kaynaktan okunur (`onDegisti` ÇAĞRILMAZ — çağıran kendi sıfırlamasını yapar)
      this._odataBagla();
    },

    // H10: `kaynak()` → sığ kopya → JSON modu. Dizi değilse / kaynak atarsa Log.error + boş küme. Tavan bayrağı YALNIZ burada, tam kümeden kurulur
    // (kolon süzgeci / hızlı seçim süzülmüş kümeyi küçültse de kaldırmaz; yeni hesap = `baslat` kaldırır).
    _kaynakBaslat: function () {
      var a = null;
      try { a = this._o.kaynak(); }
      catch (e) { Log.error("kaynak işlevi hata verdi; liste boş.", String(e && e.message || e), LOG_BILESEN); }
      if (!Array.isArray(a)) {
        if (a !== null) { Log.error("kaynak işlevi dizi döndürmedi; liste boş.", "dönen: " + typeof a, LOG_BILESEN); }
        a = [];
      }
      this._ham = a.slice();
      this._N = this._ham.length;
      this._kaynakAsiri = this._N > Config.TOPLAM_TAVAN;
      this._kaynakTurDenetle();
      this._jsonaGec();
    },

    // H10 kaynak sözleşmesi (kapı 29.11 F1): `numeric` alan Number|null, `string` alan dize. Dize sayı istemci süzgecinde sözlüksel karşılaştırılır
    // ("10" < "5") — sessiz yanlış küme. Veri DEĞİŞTİRİLMEZ (referans eşitliği korunur); alan başına ilk dolu değere bakılır, uymazsa Log.warning.
    _kaynakTurDenetle: function () {
      var a = this._ham;
      if (!a.length) { return; }
      this._meta.forEach(function (m) {
        var sYol = m.path || m.key, sTur = m.type || "string";
        if (sTur !== "numeric" && sTur !== "string") { return; }
        for (var i = 0; i < a.length; i++) {
          var v = a[i][sYol];
          if (v === null || v === undefined) { continue; }
          if (typeof v !== (sTur === "numeric" ? "number" : "string")) {
            Log.warning("kaynak sözleşmesi: '" + sYol + "' (" + sTur + ") değeri " + typeof v + "; kolon süzgeci yanlış sonuç verebilir.", undefined, LOG_BILESEN);
          }
          return;
        }
      });
    },

    // H10: gösterilen satır kümesi/sırası değişti → uygulamaya bildir (kanca hatası listeyi bozmasın).
    _degistiBildir: function () {
      if (typeof this._o.onDegisti !== "function") { return; }
      try { this._o.onDegisti(); }
      catch (e) { Log.error("onDegisti kancası hata verdi.", String(e && e.message || e), LOG_BILESEN); }
    },

    // H10: tablonun JSON bağlamasını bırak (kaynak kipinde durdur/destroy).
    _kaynakBagiBirak: function () {
      var oT = this._t;
      if (!oT || oT.bIsDestroyed) { return; }
      oT.unbindRows();
      oT.setModel(null, this._o.modelAdi);
    },

    yenile: function () { this.baslat(); },

    // Ekrandan çıkış: süren yüklemeyi iptal et, belleği bırak (dönüşte baslat() yeniden kurar).
    durdur: function () {
      this._token++;
      this._aktif = false;             // bekleyen ilk sayfa (dataReceived) çıkıştan SONRA gelirse _onData yok sayar → tam yükleme zinciri başlamaz
      this._N = null;
      this._panelKapat();
      if (this._mod === "JSON") { this._temizlenecek = true; }   // JSON'dan çıkış: dönüşte yeni küme JSON'a girmezse eski SUB/GT satır sınıfı + Σ etiketi bayat kalmasın
      this._t.setBusy(false);
      this._ham = null; this._detay = null; this._yuklemeImzasi = null;
      this._gosterim = null;
      this._json.setData({ satirlar: [] });
      if (this._kaynakKipi) { this._kaynakAsiri = false; this._kaynakBagiBirak(); }
      this._mod = "ODATA";
      this._tm.setProperty("/yukleniyor", false);
    },

    destroy: function () {
      this._token++;
      if (this._kaynakKipi) { this._kaynakBagiBirak(); }
      if (this._panel) { this._panel.destroy(); this._panel = null; }
      if (this._t) { this._t.detachSort(this._onSort, this); }
      BaseObject.prototype.destroy.apply(this, arguments);
    },

    // ── dışa açık durum ─────────────────────────────────────────────────────────────────────
    jsonModu: function () { return this._mod === "JSON"; },

    // KR-024: o anda ekranda en az bir toplam görünür mü (genel toplam satırı ∨ ara toplam satırı ∨ Toplamlar paneli).
    toplamGorunur: function () {
      if (this._mod === "PANEL" && this._ps.goster) { return true; }
      if (this._kaynakAsiri) { return false; }   // H10 tavan dalı: Σ/GT satırı yok, liste ham detay
      return this._mod === "JSON" && !!this._detay && this._detay.length > 0 && (this._gt || this._lvl.length > 0);
    },

    // Excel girdisi: JSON modunda süzülmüş + sıralı HAM detay dizisi; başka modda null (OData binding kullanılır).
    // Düzey özeti açıkken (`duzey() >= 1`, §5.5.1) EKRANDA GÖRÜNEN toplam satırlarının KOPYASI (detay yok; ekrandaki veri modeli değişmez).
    // Edm.Time ham değeri JSON modunda {ms} nesnesi olabilir; OData modundaki dosyayla aynı hücreyi vermek için ISO süreye çevrilir.
    excelVeri: function () {
      if (this._mod !== "JSON" || !this._detay) { return null; }
      var aTime = this._meta.filter(function (m) { return m.type === "time"; }).map(function (m) { return m.key; });
      var bDuzey = this.duzey() >= 1 && !!this._gosterim;
      var aKaynak = bDuzey ? this._excelToplamSatirlari() : this._detay;
      if (!aTime.length) { return aKaynak; }
      return aKaynak.map(function (r) {
        var o = null;
        aTime.forEach(function (k) {
          var v = r[k];
          if (v && typeof v === "object" && typeof v.ms === "number") {
            if (!o) { o = Object.assign({}, r); }
            var s = Math.round(v.ms / 1000);
            o[k] = "PT" + Math.floor(s / 3600) + "H" + Math.floor(s % 3600 / 60) + "M" + (s % 60) + "S";
          }
        });
        return o || r;
      });
    },

    // Düzey özeti Excel kopyası (§5.5.1, F5): süzülmüş gösterim satırlarının KOPYASI; ekranda `rowsGuncellendi`'nin DOM'a yazdığı etiketlerin
    // veri karşılığı kopyaya yazılır. 1) GT satırı (her biri): etiket kolonu = ilk görünür ∧ toplanmayan ∧ birimsiz ∧ string kolon ← `tot.grandLabel`.
    // 2) SUB satırı: kırılım anahtarı yalnız grubun `_ilk` satırındadır → grubun diğer satırlarına aynı `_lvl` grubunun `_ilk` satırındaki kırılım
    // kolonları (1. seviyede 1. kırılım; 2. seviyede 1. + 2. kırılım) yazılır; string kolonda değer zaten "Σ <değer>", tipli kolonda ham değer kalır.
    _excelToplamSatirlari: function () {
      var that = this, aSatir = this._gosterim, aLvl = this._gosterimLvl;
      var oEtiket = this._kolonlar().filter(function (x) {
        var m = x.meta;
        return x.col.getVisible() && !m.sum && !that._unitKeys[m.key] && !m.araToplamYok && m.type === "string";
      })[0];
      var sEtiketKey = oEtiket ? oEtiket.meta.key : null;
      var bGtVar = aSatir.some(function (r) { return r._rt === "GT"; });
      if (bGtVar && !sEtiketKey) {
        Log.warning("Genel toplam satırına etiket yazılamadı: etiket için uygun (görünür, toplanmayan, birimsiz, metin) kolon yok.", undefined, LOG_BILESEN);
      }
      var sGtEtiket = this._bundle.getText("tot.grandLabel");
      var aIlk = {};                                           // SUB düzeyi (1/2) → o grubun `_ilk` satırı
      return aSatir.map(function (r) {
        if (r._rt === "GT") {
          if (!sEtiketKey) { return r; }
          var oG = Object.assign({}, r);
          oG[sEtiketKey] = sGtEtiket;
          return oG;
        }
        if (r._rt !== "SUB") { return r; }
        if (r._ilk) { aIlk[r._lvl] = r; return r; }
        var oIlk = aIlk[r._lvl];
        if (!oIlk) { return r; }
        var oS = Object.assign({}, r);
        aLvl.slice(0, r._lvl).forEach(function (sKey) { oS[sKey] = oIlk[sKey]; });
        return oS;
      });
    },

    // Varyant (§5): { gt, lvl:[key…], dz }; lvl içindeki GİZLİ kolon düşürülür; `dz` (düzey özeti, §4.2) seviye sayısını aşmaz.
    durum: function () {
      var aL = this._lvl.filter(this._uygunMu, this);
      return { gt: this._gt, lvl: aL, dz: this._dz <= aL.length ? this._dz : 0 };
    },

    // Düzey özeti — ETKİN değer (§5.5.1): yalnız JSON modunda uygulanır; ODATA/YUKLENIYOR/PANEL'de 0 (hatırlanan seçim `_dz` bellekte durur).
    // H10 tavan dalı (`_kaynakAsiri`): Σ/GT satırı yok ⇒ 0 (Excel ham detayı verir).
    duzey: function () { return (this._mod === "JSON" && !this._kaynakAsiri) ? this._dz : 0; },

    // Düzey özetini seç (0/1/2): istemci süzmesi, sunucu isteği YOK; mod makinesine girmez. Geçersiz değer (tamsayı değil / seviye sayısını aşan) → 0.
    // Düzey değişimi gösterilen satır kümesini değiştirir ⇒ `onDegisti` (menü yolundan GEÇMEZ, bu yüzden burada; her kipte — P2c kapısı F2).
    setDuzey: function (i) {
      var n = (typeof i === "number" && isFinite(i) && Math.floor(i) === i) ? i : 0;
      this._dz = (n >= 0 && n <= this._lvl.length) ? n : 0;
      if (this._mod === "JSON") { this._hesapla(); }
      this._modelYayinla();
      this._degistiBildir();
    },

    // Varyant uygula; eski/Standart varyantta (oTot yok) varsayılana SIFIRLANIR (AS-13: gt=true, lvl=[], dz=0).
    // `dz` yoksa / tamsayı değilse / NORMALİZE edilmiş `lvl` sayısından büyükse 0 (§5.5.1; eski varyantlar bozulmaz).
    durumUygula: function (oTot) {
      this._gt = (oTot && typeof oTot.gt === "boolean") ? oTot.gt : true;
      var aL = (oTot && Array.isArray(oTot.lvl)) ? oTot.lvl : [];
      this._lvl = this._normalizeSeviyeler(aL);
      var iDz = oTot ? oTot.dz : 0;
      this._dz = (typeof iDz === "number" && Math.floor(iDz) === iDz && iDz >= 0 && iDz <= this._lvl.length) ? iDz : 0;
      this._menuDegisti();
    },

    kolonGorunurlukDegisti: function () {
      var aYeni = this._normalizeSeviyeler(this._lvl);       // gizlenen kolonun seviyesi kalkar (KR-020)
      if (aYeni.length !== this._lvl.length) {
        this._lvl = aYeni;
        this._menuDegisti();
      } else {
        this._modelYayinla();
        if (this._mod === "PANEL") { this._panelGuncelle(); }  // görünür toplanan kolon kümesi değişti → panel kolonları/sorguları
      }
    },

    // ── menü işlemleri (Toplam ▾) ──────────────────────────────────────────────────────────────
    setGenel: function (b) { this._gt = !!b; this._menuDegisti(); },

    setSeviye: function (iSeviye, sKey) {
      var a = this._lvl.slice();
      if (iSeviye === 0) { a[0] = sKey; if (!sKey) { a = []; } }
      else { if (a.length) { a[1] = sKey; if (!sKey) { a.length = 1; } } }
      this._lvl = this._normalizeSeviyeler(a);
      this._menuDegisti();
    },

    seviyeKaldir: function () { this._lvl = []; this._menuDegisti(); },

    // Popover her açılışta görünür kolonlardan kurulur.
    secenekleriYenile: function () { this._modelYayinla(); },

    // ── süzgeç değişimi (TablePersonalizer'dan) ──────────────────────────────────────────────────
    // Kolon filtresi / seçim ekranı süzgeci değişti. JSON modunda (L-1b, lider kararı): filtre kümesi yükleme anındakiyle AYNI ise hiçbir şey
    // yapılmaz (istek yok); herhangi bir fark (ekleme/değiştirme/kaldırma, her tür ve operatör) → sunucudan yeniden yükleme. Yerel daraltma
    // YOK: sunucu otoritedir (ColumnFilterParser başlığı). Sıralama yerelde kalır (bu yolu kullanmaz).
    //
    // H10 kaynak kipi: sunucu yok ⇒ süzgeç İSTEMCİDE uygulanır; `kolonImzasi` kıyası YOK (hızlı seçim/`baseFilters` aynı kolon imzasıyla bile sonucu değiştirir) —
    // her çağrıda yeniden süzer ve `onDegisti`'yi çağırır.
    suzgecDegisti: function () {
      if (this._kaynakKipi) {
        if (!this._aktif) { return; }
        this._hataImza = null;
        this._hesapla();
        this._modelYayinla();
        this._degistiBildir();
        return;
      }
      this._hataImza = null;
      this._suzgecOkumaBekliyor = true;                      // sıradaki dataReceived süzgeç değişiminin yanıtıdır (hata ise PANEL kapatılır)
      this._okumaHataBildirildi = false;                     // süzgeç değişimi = yeni okuma denemesi: önceki hata bildirimi taşınmaz (aynı binding'de ODATA/PANEL süzgeci)
      if (this._mod === "JSON") {
        var aSimdi = this._o.perso.kolonImzasi();
        var aEski = this._yuklemeImzasi || [];
        var bAyni = aEski.length === aSimdi.length && aEski.every(function (s) { return aSimdi.indexOf(s) >= 0; });
        if (bAyni) { return; }
        this._token++;
        this._ham = null; this._detay = null; this._yuklemeImzasi = null;
        this._odataBagla();                              // dataReceived → N → gerekirse yeniden tam yükleme
        return;
      }
      if (this._mod === "YUKLENIYOR") {
        this._token++;
        this._t.setBusy(false);
        this._mod = "ODATA";
        this._tm.setProperty("/yukleniyor", false);
      }
      var oB = this._t.getBinding("rows");
      if (!oB) { return; }
      var oF = this._o.perso.tumSuzgec();
      oB.filter(oF ? oF : [], "Application");
    },

    // ── OData bağlaması ─────────────────────────────────────────────────────────────────────
    // Varlık yolu: dizge → olduğu gibi; işlev → HER çağrıda yeniden çözülür (saklanmaz). Geçersiz (dizge değil / boş) dönüş → null.
    _yol: function () {
      var e = this._o.entityPath;
      if (typeof e !== "function") { return e; }
      var s = e();
      if (typeof s !== "string" || !s) {
        Log.error("entityPath işlevi geçerli bir yol (boş olmayan dizge) döndürmedi; tablo bağlanmadı.", "dönen: " + typeof s, LOG_BILESEN);
        return null;
      }
      return s;
    },

    _odataBagla: function () {
      if (this._kaynakKipi) { return; }                    // H10: `entityPath` yok ⇒ `_yol()` undefined → bindRows({path: undefined}) bozuk bağlama olurdu
      var oT = this._t;
      this._panelKapat();
      oT.unbindRows();                                     // ÖNCE bağlamayı bırak: model kalkınca eski "/satirlar" bağlaması OData modeline çözülüp bayat istek atıyordu (ölçüldü)
      oT.setModel(null);                                   // tablo düzeyindeki JSON modelini kaldır → sahip bileşenin OData modeli
      var oF = this._o.perso.tumSuzgec();
      var sYol = this._yol();
      if (sYol !== null) {                                 // null = entityPath işlevi geçersiz değer döndü (Log.error yazıldı): tablo bağlanmaz
        oT.bindRows({
          path: sYol,
          parameters: { countMode: "Inline" },
          filters: oF ? [oF] : []
        });
      }
      this._siralamaEsitle();                              // kullanıcı sıralaması (varsa) binding'e + tablonun sıralı kolon listesine birlikte yazılır
      var oB = oT.getBinding("rows");
      this._suzgecOkumaBekliyor = false;                     // yeni binding: panel zaten kapalı (_panelKapat yukarıda)
      this._okumaHataBildirildi = false;                     // yeni binding = yeni istek: önceki bindingin hata bildirimi taşınmaz
      if (oB) { oB.attachDataReceived(this._onData, this); }
      this._gtK = 0;
      this._gtSabitle();
      oT.setBusy(false);
      if (this._mod === "JSON") { this._temizlenecek = true; }
      this._mod = "ODATA";
      this._N = null;
      this._levelSort = null;
      this._tm.setProperty("/yukleniyor", false);
      this._modelYayinla();
    },

    _onData: function (oEvt) {
      if (this._kaynakKipi || !this._aktif) { return; }                        // ekrandan çıkılmış (durdur): bayat ilk sayfa tam yüklemeyi/paneli tetiklemesin
      var oB = oEvt.getSource();
      if (oB !== this._t.getBinding("rows")) { return; }     // bayat binding (süzgeç değişti): eski isteğin hatası da yok sayılır
      var bSuzgecOkumasi = this._suzgecOkumaBekliyor;        // bu yanıt, süzgeç değişiminin başlattığı okuma mı (sayfa kaydırma değil)
      this._suzgecOkumaBekliyor = false;
      if (!oEvt.getParameter("data")) {                      // hata → N bilinmez; kullanıcı BİR kez bilgilendirilir (aynı binding'in sayfa hataları mesaj seli üretmesin)
        // PANEL: süzgeç değişti ama liste okunamadı → panel ESKİ kümenin toplamlarını göstermesin (kapat; sonraki başarılı okuma _modAyarla → _panelGuncelle ile yeni kümeyi okur).
        // Yalnız süzgeç okumasında: kaydırma sayfası hatasında süzgeç aynı kalır, panel toplamları hâlâ doğrudur.
        if (bSuzgecOkumasi) { this._panelKapat(); }
        if (!this._okumaHataBildirildi) {
          this._okumaHataBildirildi = true;
          if (typeof this._o.onListeHatasi === "function") {
            try { this._o.onListeHatasi(oEvt); } catch (e) { Log.error("onListeHatasi kancası hata verdi.", String(e && e.message || e), LOG_BILESEN); }
          }   // iletinin sahibi uygulama (kendi requestFailed iletisi var): toast ÇIKMAZ
          else { MessageToast.show(this._bundle.getText("tot.listLoadFailed")); }
        }
        return;
      }
      this._okumaHataBildirildi = false;                     // başarılı sayfa: sonraki hata yeniden bildirilir
      this._N = oB.getLength();
      this._degerlendir();
    },

    // §2.1 karar tablosu
    _degerlendir: function () {
      if (this._kaynakKipi) { return; }                    // H10: mod makinesi yok (menü yolu `_menuDegisti` kaynak dalına gider)
      var bIste = this._gt || this._lvl.length > 0;
      if (this._mod === "JSON") {
        if (!bIste) { this._ham = null; this._detay = null; this._odataBagla(); }
        return;
      }
      if (this._mod === "YUKLENIYOR") {
        if (!bIste) {
          this._token++;
          this._t.setBusy(false);
          this._mod = "ODATA";
          this._tm.setProperty("/yukleniyor", false);
          this._modelYayinla();
        }
        return;
      }
      // ODATA / PANEL
      if (!this._N || !bIste) { this._modAyarla("ODATA"); return; }
      if (this._N > Config.TOPLAM_TAVAN) { this._modAyarla("PANEL"); return; }
      if (this._hataImza && this._hataImza === this._imza()) { return; }     // aynı durumda yükleme zaten başarısız oldu
      this._yukle(false);
    },

    _modAyarla: function (sMod) {
      this._mod = sMod;
      this._odataSirala();
      if (sMod === "PANEL") { this._panelGuncelle(); } else { this._panelKapat(); }
      this._modelYayinla();
    },

    // ── Toplamlar paneli (PANEL modu) ───────────────────────────────────────────────────────────
    // Panel durumu imzası: kolon filtreleri + genel toplam bayrağı + (geçerli) seviyeler + görünür toplanan kolonlar. Aynı imzada yeniden
    // okuma yapılmaz (sayfalı listenin her dataReceived'ı buraya gelir; başarısız okuma da döngüye girmez). Seçim ekranı süzgeci değişince
    // liste baslat() ile yeniden kurulur (imza sıfırlanır). Süzgeç/seviye/kolon değişince imza değişir → panel yeniden okunur, hata mesajı kalkar.
    _panelGuncelle: function () {
      if (!this._panel) { return; }
      var that = this, aLvl = this._lvl.filter(this._uygunMu, this);
      if (!this._gt && !aLvl.length) { this._panelKapat(); return; }
      var aKol = this._kolonlar();
      var aOlcu = aKol.filter(function (x) { return x.meta.sum && !x.meta.istemci && x.col.getVisible(); }).map(function (x) { return x.meta.key; });
      var aYon = aLvl.map(function (k) { return that._kullaniciYonu(k); });     // K1/K2 grup sırası listedeki kullanıcı yönünü izler (KR-020/KR-022)
      var sImza = JSON.stringify([this._o.perso.kolonImzasi(), this._gt, aLvl, aYon, aOlcu]);
      if (this._panelImza === sImza) { return; }
      this._panelImza = sImza;
      this._ps = { goster: true, yukleniyor: true, hata: false, kesildi: false };
      this._modelYayinla();
      this._panel.guncelle({ kolonlar: aKol, gt: this._gt, seviyeler: aLvl, yonler: aYon, filter: this._o.perso.tumSuzgec() }).then(function (r) {
        if (r.durum === "iptal" || that._panelImza !== sImza) { return; }
        that._ps = { goster: true, yukleniyor: false, hata: r.durum === "hata", kesildi: !!r.kesildi };
        that._modelYayinla();
      }, function (e) {
        if (that._panelImza !== sImza) { return; }
        Log.error("Toplamlar paneli kurulamadı", String(e && e.message || e), LOG_BILESEN);
        that._ps = { goster: true, yukleniyor: false, hata: true, kesildi: false };
        that._modelYayinla();
      });
    },

    _panelKapat: function () {
      if (!this._panel) { return; }
      var bVardi = this._ps.goster || this._ps.yukleniyor || this._panelImza !== null;
      this._panelImza = null;
      if (!bVardi) { return; }
      this._panel.temizle();
      this._ps = { goster: false, yukleniyor: false, hata: false, kesildi: false };
      this._modelYayinla();
    },

    _imza: function () { return JSON.stringify([this._o.perso.kolonImzasi(), this._N]); },

    // ── tam yükleme ─────────────────────────────────────────────────────────────────────────
    _yukle: function (bTekrar) {
      if (this._kaynakKipi) { return; }                    // H10: TumSatir.oku çağrılmaz (veri `kaynak()`'tan)
      var that = this, iTok = ++this._token;
      this._panelKapat();
      var aImza = this._o.perso.kolonImzasi();
      this._mod = "YUKLENIYOR";
      this._t.setBusy(true);
      this._tm.setProperty("/yukleniyor", true);
      this._tm.setProperty("/ilerleme", this._bundle.getText("tot.loading", [0, this._N]));
      this._modelYayinla();

      TumSatir.oku({
        anaModel: this._o.anaModel(),
        yol: this._yol(),
        suzgec: this._o.perso.tumSuzgec(),
        siralama: this._o.orderBy,
        maxRows: Config.TOPLAM_TAVAN,
        ilerleme: function (n, t) {
          if (iTok === that._token) { that._tm.setProperty("/ilerleme", that._bundle.getText("tot.loading", [n, t])); }
        },
        iptalMi: function () { return iTok !== that._token; }
      }).then(function (r) {
        if (iTok !== that._token) { return; }
        that._ham = r.satirlar;
        that._yuklemeImzasi = aImza;
        that._jsonaGec();
      }, function (e) {
        if (iTok !== that._token || (e && e.kod === "IPTAL")) { return; }
        if (e && e.kod === "TAVAN") {
          that._N = e.sayi;
          that._t.setBusy(false);
          that._tm.setProperty("/yukleniyor", false);
          that._modAyarla("PANEL");
          return;
        }
        if (e && e.kod === "SAYI" && !bTekrar) { that._yukle(true); return; }      // §2.3-d: bir kez yeniden dene
        var oH = e && e.hata;       // HATA: ODataModel hata nesnesi (statusCode / responseText)
        Log.error("Tüm satır yüklemesi başarısız", JSON.stringify(e && e.kod ? {
          kod: e.kod, neden: e.neden, beklenen: e.beklenen, alinan: e.alinan, mesaj: oH && oH.message,
          statusCode: oH && oH.statusCode, responseText: oH && oH.responseText ? String(oH.responseText).slice(0, 300) : undefined
        } : String(e)), LOG_BILESEN);
        that._hataImza = that._imza();
        that._t.setBusy(false);
        that._mod = "ODATA";
        that._odataSirala();                                 // PANEL+seviye'den düşüş: tablonun sıralı kolon listesi + binding kullanıcı sıralamasına döner (YB-2)
        that._tm.setProperty("/yukleniyor", false);
        that._modelYayinla();
        MessageToast.show(that._bundle.getText("tot.loadFailed"));
      });
    },

    _jsonaGec: function () {
      var oT = this._t;
      this._mod = "JSON";
      this._temizlenecek = true;
      this._json.setSizeLimit(this._ham.length * 4 + 200);
      this._json.setData({ satirlar: [] });
      oT.unbindRows();                                       // OData bağlaması JSON modeline çözülüp boşuna sorgu üretmesin
      // Tablo düzeyinde model = JSON (şablonlar değişmez). H10 `modelAdi` verilmişse ADLI model (`res>…` şablonları aynı kalır; tablo alt ağacında
      // aynı adlı uygulama modelini gölgeler); verilmezse bugünkü adsız (varsayılan) model.
      var sModelAdi = this._kaynakKipi ? this._o.modelAdi : undefined;
      oT.setModel(this._json, sModelAdi);
      oT.bindRows(sModelAdi ? { path: "/satirlar", model: sModelAdi } : { path: "/satirlar" });
      oT.setBusy(false);
      this._tm.setProperty("/yukleniyor", false);
      this._hesapla();
      this._modelYayinla();
    },

    // H10 yerel süzme (yalnız `kaynak` kipi — L-1b'nin tek istisnası: veri sunucuda sorgulanabilir bir varlık değil, bellekte bir dizi):
    // `_ham` DEĞİŞMEZ; her hesap tam kümeden süzer. Süzgeç = perso.tumSuzgec() (kolon süzgeçleri + baseFilters + seçim süzgeçleri) bir
    // `ClientListBinding`'e verilir; dönen nesneler `_ham`'daki AYNI referanslardır (Σ/GT hesabı ve satır seçimi referans eşitliğine güvenebilir).
    _yerelSuz: function () {
      var oF = this._o.perso.tumSuzgec();
      if (!oF) { return this._ham.slice(); }
      var n = this._ham.length, oM = new JSONModel(this._ham), oL = null;
      try {
        oM.setSizeLimit(n + 200);
        oL = oM.bindList("/", null, null, oF);
        return oL.getContexts(0, n).map(function (c) { return c.getObject(); });
      } catch (e) {                                        // UI5 istemci süzgeci dize olmayan değerde Contains/StartsWith ile ATAR: süzülmemiş kümeyi göstermek yanlış Σ demektir ⇒ boş küme
        Log.error("Yerel süzme başarısız (kaynak sözleşmesi: metin kolonu dize, sayı kolonu Number olmalı); liste boş.", String(e && e.message || e), LOG_BILESEN);
        return [];
      } finally {
        if (oL) { oL.destroy(); }
        oM.destroy();
      }
    },

    // hesap hattı: ham veri (kolon filtreleri YÜKLEMEDE sunucuda uygulandı — yerel süzme yok; H10 `kaynak` kipinde ilk adım yerel süzme) → sıralama [ara toplam kolonları, kullanıcı sıralaması] → toplama → gösterim dizisi
    _hesapla: function () {
      if (this._mod !== "JSON" || !this._ham) { return; }
      var aS = this._kaynakKipi ? this._yerelSuz() : this._ham.slice();   // H10: kaynak kipinde İLK ADIM yerel süzme (aksi halde süzgeç yüklemede sunucuda uygulandı)

      var aK = [], that = this;
      this._lvl.forEach(function (sKey) {
        aK.push({ key: sKey, cmp: Toplam.karsilastirici(that._byKey[sKey].type), desc: that._kullaniciYonu(sKey) });
      });
      this._siralama.forEach(function (s) {
        var m = that._byPath[s.prop];
        if (!m || aK.some(function (x) { return x.key === m.key; })) { return; }
        aK.push({ key: m.key, cmp: Toplam.karsilastirici(m.type), desc: s.desc });
      });
      if (aK.length) {
        aS.sort(function (a, b) {
          for (var i = 0; i < aK.length; i++) {
            var c = aK[i].cmp(a[aK[i].key], b[aK[i].key]);
            if (c) { return aK[i].desc ? -c : c; }
          }
          return 0;
        });
      }
      this._detay = aS;
      // H10 tavan dalı (`_kaynakAsiri`): yalnız süzülmüş + sıralı detay (Σ/GT yok); menü seçimleri (`_gt/_lvl/_dz`) hatırlanır, tavan altına inince yeniden etkin.
      var bAsiri = this._kaynakAsiri === true;
      var oR = Toplam.hesapla(aS, { meta: this._meta, seviyeler: bAsiri ? [] : this._lvl, genel: bAsiri ? false : this._gt, sigma: this._sigmaMetni.bind(this), birimsizAtla: this._o.birimsizAtla === true });
      // Düzey özeti (§5.5.1): satır nesneleri AYNI kalır (kopya yok) ⇒ Σ etiketi + satır vurgusu değişmeden çalışır. `_detay` ve başlık sayısı değişmez.
      var aGosterim = oR.satirlar;
      if (this._dz > 0 && !bAsiri) {                         // tavan dalında düzey filtresi UYGULANMAZ: yalnız toplam satırlarını bırakır ⇒ detay satırlarının hepsi elenirdi
        var iDz = this._dz;
        aGosterim = aGosterim.filter(function (r) {
          return r._rt === "GT" || (r._rt === "SUB" && (iDz === 2 || r._lvl === 1));
        });
      }
      this._gosterim = aGosterim;
      this._gosterimLvl = this._lvl.slice();
      this._json.setData({ satirlar: aGosterim });
      this._gtK = oR.gtSayisi;
      this._gtSabitle();
      this._o.baslikYaz(oR.detay);                           // KR-021: başlık yalnız detay satırlarını sayar
    },

    // Genel toplam satırlarını (k) tablonun altına SABİTLER — yalnız k görünür satır sayısından KÜÇÜKSE. UI5 `setFixedBottomRowCount`,
    // sabit satır ≥ görünür satır olduğunda Log.error yazıp değeri ATAMADAN döner (Table.js:3725; değer bayat kalır). Sığmıyorsa sabitleme
    // 0'a çekilir: GT satırları listenin sonunda normal ama vurgulu (ortakTotGt + RowSettings) satır olarak kalır, hiçbir satır kaybolmaz.
    // Görünür satır sayısı (Auto mod: pencere boyutu) değişince `rowsGuncellendi` bunu yeniden değerlendirir; yalnız değer
    // değiştiğinde atama yapılır (atama yeniden çizim → rowsUpdated döngüsü kurmasın).
    _gtSabitle: function () {
      var oT = this._t, iK = this._mod === "JSON" ? this._gtK : 0, iGorunur = oT.getVisibleRowCount();
      var iHedef = (iK > 0 && iK < iGorunur) ? iK : 0;
      if (oT.getFixedBottomRowCount() !== iHedef) { oT.setFixedBottomRowCount(iHedef); }
    },

    // ── sıralama ───────────────────────────────────────────────────────────────────────────
    _onSort: function (oEvt) {
      if (this._esitleniyor) { return; }                     // _siralamaEsitle'nin kendi Table.sort çağrısı: varsayılan işlem koşsun
      var oCol = oEvt.getParameter("column");
      var sProp = oCol.getSortProperty();
      var sOrder = oEvt.getParameter("sortOrder");
      var bAdd = oEvt.getParameter("columnAdded");
      if (!bAdd) { this._siralama = []; }
      this._siralama = this._siralama.filter(function (s) { return s.prop !== sProp; });
      if (sOrder !== "None") { this._siralama.push({ prop: sProp, desc: sOrder === "Descending" }); }

      if (this._mod === "JSON") {
        oEvt.preventDefault();                               // grid'in yerleşik JSON sıralaması grubu bozar: kendi karşılaştırıcımız
        this._sortGostergeleri();
        this._hesapla();
        if (this._kaynakKipi) { this._degistiBildir(); }        // H10: sıralama gösterilen satır dizilimini değiştirir
      } else if (this._mod === "PANEL" && this._lvl.length) {
        oEvt.preventDefault();                               // KR-020: ara toplam kolonları önce, kullanıcı sıralaması grup içinde
        this._sortGostergeleri();
        this._levelSort = null;
        this._odataSirala();
        this._panelGuncelle();                               // K1/K2 yönü değiştiyse panel o yönde yeniden okunur (imza aynıysa okuma yok)
      }
    },

    // JSON/PANEL+ara toplam'da `sort` olayı bastırıldığı için tablonun sıralı-kolon listesi (`getSortedColumns`) bayat kalır; sonraki
    // tıklamada UI5 eski kolonu "sıralı" sanıp yanlış sorter üretirdi. OData moduna dönerken liste, gösterge ve binding sıralaması
    // `_siralama` ile yeniden kurulur: önce temizle (Table.sort() argümansız), sonra her girdi için Table.sort(kolon, yön, ekle).
    // bZorla: seviye sıralamasından çıkışta true — PANEL'de seviye sıralaması doğrudan binding'e yazıldığı için tablonun sıralı kolon listesi
    // boş olabilir ama binding'de `$orderby` kalmıştır; argümansız `Table.sort()` binding'i her durumda temizler (YB-1).
    _siralamaEsitle: function (bZorla) {
      var oT = this._t, aKolon = oT.getColumns(), that = this;
      if (!bZorla && !this._siralama.length && !oT.getSortedColumns().length) { return; }
      this._esitleniyor = true;
      try {
        oT.sort();
        this._siralama.forEach(function (s, i) {
          var oCol = aKolon.filter(function (c) { return c.getSortProperty() === s.prop; })[0];
          if (oCol) { oT.sort(oCol, s.desc ? "Descending" : "Ascending", i > 0); }
        });
      } finally { that._esitleniyor = false; }
    },

    _sortGostergeleri: function () {
      var that = this;
      this._t.getColumns().forEach(function (c) {
        var s = that._siralama.filter(function (x) { return x.prop === c.getSortProperty(); })[0];
        var sOrder = s ? (s.desc ? "Descending" : "Ascending") : "None";
        if (c.getSortOrder() !== sOrder) { c.setSortOrder(sOrder); }
        if (c.getSorted && c.getSorted() !== !!s) { c.setSorted(!!s); }
      });
    },

    _sorterlar: function (bAraToplamOnce) {
      var a = [], that = this;
      if (bAraToplamOnce) {
        this._lvl.forEach(function (sKey) { a.push(new Sorter(that._byKey[sKey].path, that._kullaniciYonu(sKey))); });
      }
      this._siralama.forEach(function (s) {
        if (bAraToplamOnce && that._lvl.some(function (k) { return that._byKey[k].path === s.prop; })) { return; }
        a.push(new Sorter(s.prop, s.desc));
      });
      return a;
    },

    // Ara toplam kolonunun grup sırası: kullanıcı o kolonun başlığından azalan istediyse gruplar azalan, aksi halde artan (FS KR-020 yönü
    // belirtmez; gösterge ile veri aynı yönü söylesin diye kullanıcı yönü seviye sıralamasına taşınır).
    _kullaniciYonu: function (sKey) {
      var sPath = this._byKey[sKey].path;
      var s = this._siralama.filter(function (x) { return x.prop === sPath; })[0];
      return !!(s && s.desc);
    },

    // PANEL: sayfalı liste de önce ara toplam kolonlarına göre sıralanır (FS KR-020; sunucuya $orderby).
    _odataSirala: function () {
      var oB = this._t.getBinding("rows");
      if (!oB || this._mod === "JSON" || typeof oB.sort !== "function") { return; }
      var sHedef = (this._mod === "PANEL" && this._lvl.length) ? this._lvl.join(",") + "|" + JSON.stringify(this._siralama) : null;
      if (sHedef === this._levelSort) { return; }
      this._levelSort = sHedef;
      if (sHedef) { oB.sort(this._sorterlar(true)); }
      else { this._siralamaEsitle(true); }                 // seviye sıralamasından çıkış: tablonun sıralı kolonları + binding kullanıcı sıralamasına döner
    },

    // ── durum yardımcıları ──────────────────────────────────────────────────────────────────
    _kolonlar: function () {                                  // [{col, meta}] — tablodaki sırayla, meta'sı olanlar
      var that = this, a = [];
      this._t.getColumns().forEach(function (c) {
        var m = that._byColId[c.getId().split("--").pop()];
        if (m) { a.push({ col: c, meta: m }); }
      });
      return a;
    },

    // Görünür `istemci` ölçü kolonu (ör. adet) var mı — PANEL modunda sunucu toplamı bu ölçüyü içermez.
    _istemciOlcuGorunur: function () {
      return this._istemciOlcuAdlari().length > 0;
    },

    // Görünür `istemci` ölçü kolonlarının başlık metinleri (şerit metnindeki {0}; birden çoksa ", " ile).
    _istemciOlcuAdlari: function () {
      return this._kolonlar().filter(function (x) { return x.meta.istemci && x.col.getVisible(); })
        .map(function (x) { return x.meta.text; });
    },

    // KR-020: görünür ∧ sortProperty var ∧ ölçü değil
    _uygunMu: function (sKey) {
      var m = this._byKey[sKey];
      if (!m || m.sum || m.araToplamYok) { return false; }     // H10: araToplamYok → ara toplam kırılım kolonu olamaz
      var oCol = this._kolonlar().filter(function (x) { return x.meta.key === sKey; })[0];
      return !!oCol && oCol.col.getVisible() && !!oCol.col.getSortProperty();
    },

    _normalizeSeviyeler: function (a) {
      var that = this, aOut = [];
      (a || []).forEach(function (k) {
        if (k && aOut.indexOf(k) < 0 && aOut.length < Config.SEVIYE_MAX && that._uygunMu(k)) { aOut.push(k); }
      });
      return aOut;
    },

    _menuDegisti: function () {
      this._hataImza = null;
      if (this._dz > this._lvl.length) { this._dz = 0; }       // seviye düştü (kaldırıldı / kolon gizlendi): düzey özeti geçersiz → Detayları göster (§5.5.1)
      if (this._kaynakKipi) {                                  // H10: mod makinesi / `_odataSirala` yok; menü değişimi gösterilen kümeyi değiştirir
        this._hesapla();
        this._modelYayinla();
        this._degistiBildir();
        return;
      }
      if (this._mod === "JSON" && (this._gt || this._lvl.length)) {
        this._hesapla();
      } else {
        this._degerlendir();
      }
      this._odataSirala();
      this._modelYayinla();
      this._degistiBildir();                                  // P2c kapısı F2: menü/varyant satırları yeniden dizer ⇒ tüketici seçimi/paneli sıfırlasın
    },

    _modelYayinla: function () {
      var that = this;
      var aUygun = this._kolonlar().filter(function (x) {
        return !x.meta.sum && !x.meta.araToplamYok && x.col.getVisible() && !!x.col.getSortProperty();
      }).map(function (x) { return { key: x.meta.key, text: x.meta.text }; });
      var oNone = { key: "", text: this._bundle.getText("tot.none") };
      var sL1 = this._lvl[0] || "", sL2 = this._lvl[1] || "";
      this._tm.setData({
        gt: this._gt,
        l1: sL1, l2: sL2,
        secenek1: [oNone].concat(aUygun),
        secenek2: [oNone].concat(aUygun.filter(function (x) { return x.key !== sL1; })),
        l2Etkin: !!sL1,
        dz: this._dz,                                                         // Görünüm RadioButtonGroup seçimi (hatırlanan; PANEL'de etkisiz kalsa da gösterilir)
        dzEtkin: this._lvl.length > 0 && this._mod !== "PANEL" && !this._kaynakAsiri,               // grup pasif: ara toplam seçili değil ya da PANEL modu (H10: ya da kaynak tavan aşımı)
        dz2Etkin: this._lvl.length === 2 && this._mod !== "PANEL" && !this._kaynakAsiri,            // "Yalnız 2. düzey" ayrıca iki seviye ister
        asiri: this._kaynakAsiri || (this._mod === "PANEL" && (this._ps.goster || !this._panel)),   // H10: kaynak tavan aşımında mod PANEL olmaz → şerit bayrakla. Şerit "toplamlar alttaki panelde" der: panel gerçekten gösterilirken ya da panelsiz kurulumda; liste okunamayıp panel kapanınca (_mod PANEL kalır) gizli
        asiriMetin: this._bundle.getText(this._panel ? "tot.panelInfo" : "tot.noPanel", [that._sayiMetni(Config.TOPLAM_TAVAN)]),   // K6: panelsiz kurulumda olmayan paneli işaret eden metin ÇIKMAZ
        panelGorunur: this._ps.goster,
        panelBaslik: this._panelBasligi(),
        panelYukleniyor: this._ps.yukleniyor,
        panelHata: this._ps.hata,
        panelKesildi: this._ps.kesildi && !this._ps.hata,
        panelKesildiMetin: this._bundle.getText("tot.panelCapped", [that._sayiMetni(Config.PANEL_GRUP_MAX)]),
        panelIstemciNot: this._mod === "PANEL" && this._ps.goster && this._istemciOlcuGorunur(),   // bu ölçü kolonu görünürken panelde toplamı olmadığı söylenir
        panelIstemciMetin: this._bundle.getText("tot.panelIstemciNote", [this._istemciOlcuAdlari().join(", ")]),
        yukleniyor: this._mod === "YUKLENIYOR",
        ilerleme: this._tm.getProperty("/ilerleme") || ""
      });
    },

    // Toplamlar paneli başlığı (FS Ekran 4): ara toplam kolonu seçiliyse "Toplamlar — Ara toplam kolonu: <ad>" (2 seviyede "<ad1> > <ad2>"), değilse "Toplamlar".
    _panelBasligi: function () {
      var that = this;
      var aAd = this._lvl.filter(this._uygunMu, this).map(function (k) { return that._byKey[k].text; });
      return aAd.length ? this._bundle.getText("tot.panelTitleLvl", [aAd.join(" > ")]) : this._bundle.getText("tot.panelTitle");
    },

    _sayiMetni: function (n) {
      return new Intl.NumberFormat("tr-TR").format(n);
    },

    // ── görünüm: satır sınıfı + Σ etiketleri (tablonun rowsUpdated olayından) ─────────────────────
    // Σ etiketi: ara toplam satırında kırılım kolonunun hücresi "Σ <değer>"; düz metin kolonunda veri nesnesindeki prop zaten
    // "Σ …" taşır. Tipli (tarih/sayı/saat) ve birim kolonlarında hücrenin Text'i biçimli değerle yazılır; genel toplamın ilk
    // satırında ilk görünür TOPLANMAYAN kolonun hücresine "Σ Genel toplam" yazılır. Hücre bağlamalı olduğundan her
    // rowsUpdated'de yeniden uygulanır; satır sonradan detay satırı olursa bağlama zorla yenilenir (bayat Σ kalmasın).
    rowsGuncellendi: function () {
      var bJson = this._mod === "JSON";
      if (bJson) { this._gtSabitle(); }                      // görünür satır sayısı değişmiş olabilir (pencere boyutu): k sığıyor mu yeniden bak
      if (!bJson && !this._temizlenecek) { return; }
      var aVis = bJson ? this._kolonlar().filter(function (x) { return x.col.getVisible(); }) : [];
      var iGt = -1, that = this;
      if (bJson) {
        for (var i = 0; i < aVis.length; i++) {
          var m = aVis[i].meta;
          if (!m.sum && !that._unitKeys[m.key] && !m.araToplamYok) { iGt = i; break; }   // H10: araToplamYok hücresi (VBox) `setText` taşımaz
        }
      }
      this._t.getRows().forEach(function (oRow) {
        var oCtx = bJson ? oRow.getBindingContext(that._kaynakKipi ? that._o.modelAdi : undefined) : null;   // H10: adlı model (verilmezse undefined ⇒ adsız, bugünkü)
        var o = oCtx ? oCtx.getObject() : null;
        var sRt = (o && o._rt) || null;
        that._satirSinifi(oRow, sRt);
        that._etiketSifirla(oRow);
        if (!sRt) { return; }
        var aCells = oRow.getCells();
        if (aCells.length !== aVis.length) { return; }          // hücre ↔ görünür kolon eşleşmesi tutmuyorsa Σ yazılmaz (yalnız vurgu)
        if (sRt === "SUB" && o._sg) {
          o._sg.forEach(function (sKey) {
            for (var j = 0; j < aVis.length; j++) {
              if (aVis[j].meta.key === sKey) { that._sigmaYaz(oRow, aCells[j], o._ek); break; }
            }
          });
        }
        if (sRt === "GT" && o._ilk && iGt >= 0) {
          aCells[iGt].setText(that._bundle.getText("tot.grandLabel"));
          (oRow._ortakSigma = oRow._ortakSigma || []).push(aCells[iGt]);
        }
      });
      if (!bJson) { this._temizlenecek = false; }
    },

    _satirSinifi: function (oRow, sRt) {
      [oRow.getDomRef(), document.getElementById(oRow.getId() + "-fixed")].forEach(function (el) {
        if (!el) { return; }
        el.classList.toggle("ortakTotSub", sRt === "SUB");
        el.classList.toggle("ortakTotGt", sRt === "GT");
      });
    },

    _etiketSifirla: function (oRow) {
      var a = oRow._ortakSigma;
      if (!a || !a.length) { return; }
      a.forEach(function (oCell) {
        var oB = oCell.bIsDestroyed ? null : oCell.getBinding("text");
        if (oB) { oB.refresh(true); }
      });
      oRow._ortakSigma = [];
    },

    // i18n `tot.sigmaSub` ("Σ {0}")
    _sigmaMetni: function (sDeger) {
      return this._bundle.getText("tot.sigmaSub", [sDeger === null || sDeger === undefined ? "" : String(sDeger)]);
    },

    // oEk: ara toplam satırının `_ek` haritası (çok parçalı binding'in ek alanları). Çok parçalı binding'de parça değerleri satır
    // verisinden değil gruptan (ek) okunur ve binding'in formatter'ı elle çağrılır — aksi halde ek alan toplam satırında boş
    // olduğundan formatter boş döner (ör. İndirim Kodu boş → İndirim Oranı hücresi "").
    _sigmaYaz: function (oRow, oCell, oEk) {
      var oB = oCell.getBinding("text"), s;
      if (oB && oEk && typeof oB.getBindings === "function" && typeof oB.getFormatter === "function" && oB.getFormatter()) {
        var aParca = oB.getBindings(), aDeger = oB.getCurrentValues();
        aParca.forEach(function (oP, i) {
          var sYol = oP.getPath();
          if (Object.prototype.hasOwnProperty.call(oEk, sYol)) { aDeger[i] = oEk[sYol]; }
        });
        s = oB.getFormatter().apply(oB, aDeger);
      } else {
        s = oB ? oB.getExternalValue() : oCell.getText();
      }
      oCell.setText(this._sigmaMetni(s));
      (oRow._ortakSigma = oRow._ortakSigma || []).push(oCell);
    }
  });
});
