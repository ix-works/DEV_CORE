sap.ui.define(["sap/base/Log"], function (Log) {
  "use strict";

  // ============================================================================================
  // Ortak Ekran Kütüphanesi — iş parametreleri (kütüphane TS'i §5.6). Taban: toplam / ara toplam sabitleri
  // (ilk tüketici TS'i B4.5 "Toplam / Ara Toplam", §2.1, §2.3, Ek A AS-11).
  // Tavan ve sayfa/paralellik sabitleri TEK yerdedir; başka dosyada 20000 / 5000 yazılmaz (bilgi metinleri {0} ile alır).
  // ============================================================================================
  // ── YEREL/TEST ANAHTARI (TS B4.5 §2.8, TB-13/AS-B12; kütüphane TS K-T06) ───────────────────────────────────
  // DEV verisi 20.000 tavanına hiç ulaşmaz; Toplamlar panelini uçtan uca görmek için URL parametresi tavanı / grup sınırını
  // DÜŞÜRÜR: `index.html?ortak-tavan=100&ortak-grup=10#/list`. Yalnız yerel/test amaçlıdır. Prod'da zararsızdır: yalnız tam sayı
  // 1…varsayılan arası kabul edilir (değer ARTIRILAMAZ); geçersiz / boş / sınır dışı değer YOK SAYILIR (varsayılan kalır).
  // Kod ya da bu dosya değiştirilmeden anahtar kaldırılınca varsayılanlar geri gelir. Anahtar TÜKETİCİ sayfasının adresinden okunur.
  var TAVAN_VARSAYILAN = 20000;
  var GRUP_VARSAYILAN = 5000;

  function urlSayisi(sAd, iUst) {
    try {
      var s = new URLSearchParams(window.location.search).get(sAd);
      if (s === null || !/^[0-9]{1,6}$/.test(s)) { return null; }
      var n = parseInt(s, 10);
      return (n >= 1 && n <= iUst) ? n : null;
    } catch (e) { return null; }
  }

  // `ortak-bugun=yyyy-MM-dd` (seçim varyantı, kütüphane TS'i §21.7 S6): seçim varyantının DİNAMİK TARİH kurallarının referans gününü (bugün)
  // değiştirir — yalnız yerel/test amaçlıdır ("bu hafta / geçen ay" sınır günleri). Yalnız gerçek bir takvim günü kabul edilir (2026-02-30 gibi
  // taşan gün reddedilir); geçersiz / boş değer YOK SAYILIR (gerçek bugün kalır). Etkisi tek kullanıcının kendi ekranındaki tarih hesabıdır —
  // sunucuya gitmez, başkasını etkilemez; kullanıcı aynı tarihi elle de yazabilirdi ⇒ prod'da zararsızdır. Hesap TarihKurali.js'dedir.
  function urlGunu(sAd) {
    try {
      var s = new URLSearchParams(window.location.search).get(sAd);
      var m = (s === null) ? null : /^([0-9]{4})-([0-9]{2})-([0-9]{2})$/.exec(s);
      if (!m) { return null; }
      var y = parseInt(m[1], 10), mo = parseInt(m[2], 10), d = parseInt(m[3], 10);
      var t = new Date(y, mo - 1, d);
      return (t.getFullYear() === y && t.getMonth() === mo - 1 && t.getDate() === d) ? s : null;
    } catch (e) { return null; }
  }

  var TAVAN = urlSayisi("ortak-tavan", TAVAN_VARSAYILAN) || TAVAN_VARSAYILAN;
  var GRUP = urlSayisi("ortak-grup", GRUP_VARSAYILAN) || GRUP_VARSAYILAN;
  var BUGUN = urlGunu("ortak-bugun");
  if (TAVAN !== TAVAN_VARSAYILAN || GRUP !== GRUP_VARSAYILAN) {
    Log.warning("Ortak kütüphane test anahtarı etkin: tavan=" + TAVAN + ", grup=" + GRUP + " (varsayılan " + TAVAN_VARSAYILAN + " / " + GRUP_VARSAYILAN + ")",
      undefined, "com.example.sd.reuse.Config");
  }
  if (BUGUN) {
    Log.warning("Ortak kütüphane test anahtarı etkin: bugün=" + BUGUN + " (seçim varyantı dinamik tarih kuralları bu günü referans alır)",
      undefined, "com.example.sd.reuse.Config");
  }

  return {
    // Satır arası gösterim sınırı (FS KR-022, AK-3): filtre sonrası satır sayısı bunu aşarsa satır arası toplam yapılmaz.
    // ⚠ Bu değer değişirse tüketicilerin kullanıcı kılavuzlarındaki "20.000 satır" ifadeleri de güncellenir.
    TOPLAM_TAVAN: TAVAN,

    // Toplamlar paneli grup sınırı (FS KR-022, AS-11): L1/L2 sorgularında $top = PANEL_GRUP_MAX + 1 (gözcü satır). Test anahtarı: `ortak-grup`.
    // ⚠ Bu değer değişirse tüketicilerin kullanıcı kılavuzlarındaki "5.000 grup" ifadeleri de güncellenir.
    PANEL_GRUP_MAX: GRUP,

    // Genel toplam (L0) okumasının satır eşiği: grup sınırı test anahtarından BAĞIMSIZDIR (L0 birim başına birkaç satırdır; kesilmez, aşılırsa
    // panel hata durumuna düşer). L0 okuması $top = PANEL_L0_MAX + 1 taşır (sunucu $top'suz istekte 100'de keser).
    PANEL_L0_MAX: GRUP_VARSAYILAN,

    // Test anahtarı etkinse modül yüklenirken bir kez Log.warning yazılır (yukarıda).

    // Seçim varyantı dinamik tarih kurallarının TEST referans günü: "yyyy-MM-dd" dizesi ya da null (= gerçek bugün). Yalnız `?ortak-bugun=` anahtarı koyar.
    BUGUN_TEST: BUGUN,

    // Tüm-satır yükleme (TS §2.3): BAŞLANGIÇ TAHMİNİ (MODEL). Ölçüm yapılana kadar bu değerler kalır; ölçüm sonucu burada güncellenir.
    YUKLE_SAYFA: 2000,
    YUKLE_PARALEL: 3,

    // En çok ara toplam seviyesi (FS KR-020)
    SEVIYE_MAX: 2,

    // Ortak DB-varyant servisi (TS §5.1.5): bugün her uygulama aynı sabiti yazıyor; kütüphane varsayılanı burada tutar,
    // `TablePersonalizer` `opts.variantService` alanlarıyla alan alan ezebilir. `nameMaxLen` = BE alan uzunluğu (14).
    VARYANT_SERVISI: {
      serviceUrl: "/sap/opu/odata/sap/ZSD000_UI_VARIANT_O2/",
      entitySet: "/ZSD000_C_UI_VARIANT",
      nameMaxLen: 14
    }
  };
});
