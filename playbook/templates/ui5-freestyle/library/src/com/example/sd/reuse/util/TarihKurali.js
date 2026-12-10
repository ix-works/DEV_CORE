sap.ui.define([
  "./Config"
], function (Config) {
  "use strict";

  // ============================================================================================
  // TarihKurali — seçim varyantı DİNAMİK TARİH kuralları (kütüphane TS'i §21.7 S4). SAF işlev: DOM / model / servis bilmez.
  //   TarihKurali.hesapla(tip, n, bugun) → { from: Date, to: Date }     (yerel gece yarısı; tip: bugun · dun · buHafta · buAy · gecenAy · buYil · sonNGun)
  //   TarihKurali.bugun() → Date            referans gün = tarayıcının YEREL takvim günü (saat atılır); `?ortak-bugun=yyyy-MM-dd` yalnız test için değiştirir (Config)
  //   TarihKurali.uygunTipler(tur) → string[]   "aralik" → 7 tip · "tek" → bugun, dun · "donem" → buAy, gecenAy, buYil
  //   TarihKurali.gecerliN(n) → bool         tam sayı 1…366
  //   TarihKurali.dizeye(d) / diziden(s)     saklama biçimi "yyyy-MM-dd" (YEREL yıl/ay/gün parçaları — FE-45; toISOString / Date.UTC YOK)
  // Hesap yalnız yerel yıl/ay/gün aritmetiğidir (`new Date(y, m, d + k)`). Milisaniye ekleme (`getTime() + k * 86400000`) YASAK: yaz saati geçiş
  // gününde 24 saatlik gün bir önceki/sonraki güne taşar (kütüphane TS'i §21.7). `Tarih.js` (UTC gün yardımcıları) bu dosyadan BAĞIMSIZDIR, değişmez.
  // ============================================================================================

  var TIPLER = ["bugun", "dun", "buHafta", "buAy", "gecenAy", "buYil", "sonNGun"];
  var TUR_TIPLER = {
    aralik: TIPLER,
    tek: ["bugun", "dun"],
    donem: ["buAy", "gecenAy", "buYil"]
  };
  var N_MAX = 366;

  function pad(n, w) { var s = String(n); while (s.length < w) { s = "0" + s; } return s; }

  // Yerel takvim günü (saat atılmış kopya).
  function gun(d) { return new Date(d.getFullYear(), d.getMonth(), d.getDate()); }

  function dizeye(d) {
    if (!(d instanceof Date) || isNaN(d.getTime())) { return null; }
    return pad(d.getFullYear(), 4) + "-" + pad(d.getMonth() + 1, 2) + "-" + pad(d.getDate(), 2);
  }

  // "yyyy-MM-dd" → yerel gece yarısı Date; biçim ya da takvim günü geçersizse null (ör. "2026-02-30" taşar → null).
  function diziden(s) {
    var m = (typeof s === "string") ? /^([0-9]{4})-([0-9]{2})-([0-9]{2})$/.exec(s) : null;
    if (!m) { return null; }
    var y = parseInt(m[1], 10), mo = parseInt(m[2], 10), d = parseInt(m[3], 10);
    var t = new Date(y, mo - 1, d);
    return (t.getFullYear() === y && t.getMonth() === mo - 1 && t.getDate() === d) ? t : null;
  }

  function bugun() {
    var t = Config.BUGUN_TEST ? diziden(Config.BUGUN_TEST) : null;
    return t || gun(new Date());
  }

  function gecerliN(n) {
    return typeof n === "number" && isFinite(n) && Math.floor(n) === n && n >= 1 && n <= N_MAX;
  }

  function uygunTipler(sTur) {
    return (TUR_TIPLER[sTur] || []).slice();
  }

  function hesapla(sTip, n, dBugun) {
    var T = gun(dBugun instanceof Date && !isNaN(dBugun.getTime()) ? dBugun : bugun());
    var y = T.getFullYear(), m = T.getMonth(), d = T.getDate();
    switch (sTip) {
      case "bugun":    return { from: new Date(y, m, d), to: new Date(y, m, d) };
      case "dun":      return { from: new Date(y, m, d - 1), to: new Date(y, m, d - 1) };
      case "buHafta":  {                                         // TR: hafta Pazartesi başlar (getDay: Pazar=0)
        var iPzt = (T.getDay() + 6) % 7;
        return { from: new Date(y, m, d - iPzt), to: new Date(y, m, d - iPzt + 6) };
      }
      case "buAy":     return { from: new Date(y, m, 1), to: new Date(y, m + 1, 0) };
      case "gecenAy":  return { from: new Date(y, m - 1, 1), to: new Date(y, m, 0) };
      case "buYil":    return { from: new Date(y, 0, 1), to: new Date(y, 11, 31) };
      case "sonNGun":                                            // bugün DAHİL N takvim günü
        if (!gecerliN(n)) { throw new Error("TarihKurali: sonNGun için N 1…" + N_MAX + " tam sayı olmalı (verilen: " + n + ")"); }
        return { from: new Date(y, m, d - (n - 1)), to: new Date(y, m, d) };
      default:
        throw new Error("TarihKurali: bilinmeyen tarih kuralı '" + sTip + "'");
    }
  }

  return {
    TIPLER: TIPLER.slice(),
    N_MAX: N_MAX,
    hesapla: hesapla,
    bugun: bugun,
    uygunTipler: uygunTipler,
    gecerliN: gecerliN,
    dizeye: dizeye,
    diziden: diziden
  };
});
