sap.ui.define(["./Toplam"], function (Toplam) {
  "use strict";

  // ============================================================================================
  // Toplamlar paneli — sorgu kurucu + sonuç birleştirici (FS FR-021, KR-022; ilk tüketici TS'i B4 "Sorgu sözleşmesi", B4.5 §2.8).
  // SAF modül: DOM'suz, UI5 model/kontrol bağımlılığı yok (yalnız Toplam.anahtar). Sorgu GÖNDERMEZ — adlarını/parametrelerini üretir ve
  // gelen satırlardan panel satır dizisini kurar; okuma + kolon üretimi ToplamPaneli'ndedir.
  //
  //  · sorgular(o)    aile × seviye başına bir okuma tanımı: { id, aile, lv, anahtarlar, select, orderby, top }.
  //                   aile = { unit: <birim kolonu key>, olcu: [<ölçü key>…] } (yalnız GÖRÜNÜR toplanan kolonlar — AS-06).
  //                   L0 = genel toplam (kırılımsız), L1 = 1. seviye, L2 = 1.+2. seviye. Birim alanı DAİMA $select'tedir (INTAKE §3.6);
  //                   kırılım kolonu birim kolonunun kendisiyse alan bir kez yazılır (B4 madde 7). Her okuma açık $top taşır (sunucu $top'suz
  //                   istekte 100 satırda kesip __next döner): L1/L2 için `max + 1` (gözcü satır); L0 için test anahtarından BAĞIMSIZ `l0Top`
  //                   (yoksa max + 1). K1/K2 sırası `yon` (kırılım başına desc bayrağı; listedeki kullanıcı yönü, FS KR-020/KR-022), birim DAİMA asc:
  //                   tüm okumalar aynı K1 sırasını kullandığından kesim/kesişim mantığı yönden bağımsızdır.
  //  · birlestir(o)   okuma sonuçları → { satirlar, kesildi, gtSayisi, bos } | { hata:true, neden }.
  //                   Kesim kuralları (§2.8): her ailenin dönüşünde (max+1). satır (gözcü) varsa o okuma KESİLMİŞTİR; gözcü atılır, kesilmiş
  //                   okumanın SON GÖZLENEN K1 değeri bütünüyle atılır (L2'de yalnız son K2 değil; birim satırları yarım kalmış olabilir).
  //                   Gösterilen K1 kümesi = tüm (aile × seviye) okumalarının eksiksiz K1'lerinin kesişimi.
  //                   L0 kesilemez: gözcü ya da __next gelirse hata (kısmi sonuç GÖSTERİLMEZ).
  //
  // Satır sırası (liste ile aynı, FR-019): 1 seviyede [K1 satırı]…; 2 seviyede her K1 için [K2 grupları…] ardından [K1 (dış ara toplam) satırı]; en sonda GT.
  // Panel satır nesnesi: { _rt: "GT"|"SUB"|undefined, _ilk: true (grubun ilk satırı), _etiket: "…" (yalnız GT ilk satırı),
  //   <kırılım prop'ları> (grubun YALNIZ ilk satırında; 2 seviyede K1 ayrıca her K1 bloğunun ilk iç satırında), <birim + ölçü prop'ları> }. Satır kimliği ID'ye bağlı DEĞİL
  //   (analitik V2 `ID` alanı kullanılmaz; AS-B11): kırılım + birim değerleriyle tanımlanır.
  // ============================================================================================

  var BIRIMSIZ = "-";             // aile birim kolonu yok (ör. adet): $select/$orderby'a birim yazılmaz, satıra birim prop'u konmaz

  function tekil(a) { return a.filter(function (x, i) { return a.indexOf(x) === i; }); }

  // aSumMeta: GÖRÜNÜR toplanan kolon meta'ları (tablo sırasıyla; meta.sum = birim kolonu key'i). → ailelerin ilk görünüşüne göre sırası.
  function aileler(aSumMeta) {
    var aOut = [], mIdx = {};
    aSumMeta.forEach(function (m) {
      if (!(m.sum in mIdx)) { mIdx[m.sum] = aOut.length; aOut.push({ unit: m.sum, olcu: [] }); }
      aOut[mIdx[m.sum]].olcu.push(m.key);
    });
    return aOut;
  }

  // o: { aileler, kirilim: [key…] (0–2), yon: [desc?…] (kırılımla hizalı, yoksa hepsi asc), genel: boolean, max, l0Top? }
  function sorgular(o) {
    var aQ = [], iTop = o.max + 1, K = o.kirilim || [], Y = o.yon || [];
    var iTop0 = o.l0Top || iTop;
    o.aileler.forEach(function (f, iA) {
      var iLvSon = K.length;
      for (var lv = (o.genel ? 0 : 1); lv <= iLvSon; lv++) {
        var aK = K.slice(0, lv);
        aQ.push({
          id: iA + "|" + lv,
          aile: f, lv: lv, anahtarlar: aK,
          select: tekil(aK.concat(f.olcu, f.unit === BIRIMSIZ ? [] : [f.unit])).join(","),
          orderby: tekil(aK.concat(f.unit === BIRIMSIZ ? [] : [f.unit])).map(function (s) {
            var i = K.indexOf(s);
            return s + ((i >= 0 && i < lv && Y[i]) ? " desc" : " asc");
          }).join(","),
          top: lv === 0 ? iTop0 : iTop
        });
      }
    });
    return aQ;
  }

  // ── yardımcılar ─────────────────────────────────────────────────────────────────────────────
  function kirilimAnahtari(oRow, aKir, n) {
    var a = [];
    for (var i = 0; i < n; i++) { a.push(Toplam.anahtar(oRow[aKir[i].key], aKir[i].type)); }
    return JSON.stringify(a);
  }

  function boslukMu(v) { return v === null || v === undefined || v === ""; }

  // Bir grubun (aile başına birim satırları) → panel satırları (KR-019: satır sayısı = en çok birimli aile; biten ailenin hücreleri boş).
  // aGrup: [{ aile, satirlar:[ham satır, birim sırasıyla] }]; oKir: kırılım prop'ları (YALNIZ ilk satır); sRt: _rt.
  function grupSatirlari(aGrup, oKir, sRt, sEtiket) {
    var k = 1, aOut = [], i;
    aGrup.forEach(function (g) { if (g.satirlar.length > k) { k = g.satirlar.length; } });
    for (i = 0; i < k; i++) {
      var o = {};
      if (sRt) { o._rt = sRt; }
      if (i === 0) {
        o._ilk = true;
        if (sEtiket) { o._etiket = sEtiket; }
        Object.keys(oKir).forEach(function (p) { o[p] = oKir[p]; });
      }
      aGrup.forEach(function (g) {
        var r = g.satirlar[i];
        if (!r) { return; }
        if (g.aile.unit !== BIRIMSIZ) { o[g.aile.unit] = boslukMu(r[g.aile.unit]) ? "" : r[g.aile.unit]; }
        g.aile.olcu.forEach(function (p) { if (!boslukMu(r[p])) { o[p] = r[p]; } });
      });
      aOut.push(o);
    }
    return aOut;
  }

  // o: { sorgular (sorgular()'ın çıktısı), sonuc: { <sorgu id>: [ham satır…] }, kirilim: [{key,type}…], max, l0Max? (L0 gözcü eşiği; yoksa max), etiket }
  function birlestir(o) {
    var aKir = o.kirilim || [], nL = aKir.length, bKesildi = false, mRows = {}, mKalan = {};
    var i, q, r;

    for (i = 0; i < o.sorgular.length; i++) {
      q = o.sorgular[i];
      r = (o.sonuc[q.id] || []).slice();
      if (q.lv === 0) {
        if (r.length > (o.l0Max || o.max)) { return { hata: true, neden: "L0-ASIM" }; }   // genel toplam birim başına birkaç satırdır; gözcü gelirse sözleşme bozuk
      } else if (r.length > o.max) {
        bKesildi = true;
        r = r.slice(0, o.max);                                            // gözcü satır atılır
        var sSon = r.length ? kirilimAnahtari(r[r.length - 1], aKir, 1) : null;
        while (r.length && kirilimAnahtari(r[r.length - 1], aKir, 1) === sSon) { r.pop(); }   // son gözlenen K1 bütünüyle atılır
        var mK = {};
        r.forEach(function (x) { mK[kirilimAnahtari(x, aKir, 1)] = true; });
        mKalan[q.id] = mK;
      }
      if (o.birimsizAtla && q.aile.unit !== BIRIMSIZ) {                    // birimi boş grup (tutarsız satır) panelde "0,00" satırı üretmesin
        r = r.filter(function (x) { return !boslukMu(x[q.aile.unit]); });
      }
      mRows[q.id] = r;
    }

    // Gösterilecek K1 kümesi: kesilmiş okumaların eksiksiz K1'lerinin kesişimi (hiç kesik yoksa tümü).
    var mIzin = null;
    Object.keys(mKalan).forEach(function (sId) {
      if (mIzin === null) { mIzin = Object.assign({}, mKalan[sId]); return; }
      Object.keys(mIzin).forEach(function (s) { if (!mKalan[sId][s]) { delete mIzin[s]; } });
    });

    var aSatir = [], aK1 = [], mK1Gor = {}, mK1Ilk = {};
    if (nL > 0) {
      // K1 sırası: L1 okumalarında ilk görünüş sırası (tüm okumalar aynı K1 sıralamasını kullanır).
      o.sorgular.forEach(function (s) {
        if (s.lv !== 1) { return; }
        mRows[s.id].forEach(function (x) {
          var s1 = kirilimAnahtari(x, aKir, 1);
          if (mK1Gor[s1]) { return; }
          mK1Gor[s1] = true;
          if (!mIzin || mIzin[s1]) { aK1.push(s1); }
        });
      });

      var oKirProp = function (x, n) {
        var oK = {};
        for (var j = 0; j < n; j++) { oK[aKir[j].key] = x[aKir[j].key]; }
        return oK;
      };

      aK1.forEach(function (s1) {
        // L1 satırları: aile başına, bu K1'in satırları
        var aG1 = [], oK1 = null;
        o.sorgular.forEach(function (s) {
          if (s.lv !== 1) { return; }
          var a = mRows[s.id].filter(function (x) { return kirilimAnahtari(x, aKir, 1) === s1; });
          if (a.length && !oK1) { oK1 = oKirProp(a[0], 1); }
          aG1.push({ aile: s.aile, satirlar: a });
        });
        var aL1Satir = grupSatirlari(aG1, oK1 || {}, nL > 1 ? "SUB" : undefined);
        mK1Ilk[s1] = true;
        // 1 seviyede L1 satırı grubun tek satırıdır → hemen yazılır. 2 seviyede dış ara toplam (L1) iç grupların (L2) ALTINA gelir:
        // liste (FR-019) ile aynı sıra (detay → iç ara toplam → dış ara toplam); lider kararı L-2, 15.11.2026.
        if (nL === 1) { aL1Satir.forEach(function (x) { aSatir.push(x); }); }

        if (nL > 1) {
          // L2: bu K1'in (K1,K2) grupları — aileler arasında ilk görünüş sırası
          var aK2 = [], mK2 = {}, mOrn = {};
          o.sorgular.forEach(function (s) {
            if (s.lv !== 2) { return; }
            mRows[s.id].forEach(function (x) {
              if (kirilimAnahtari(x, aKir, 1) !== s1) { return; }
              var s2 = kirilimAnahtari(x, aKir, 2);
              if (!mK2[s2]) { mK2[s2] = true; aK2.push(s2); mOrn[s2] = x; }
            });
          });
          aK2.forEach(function (s2, iK2) {
            var aG2 = [];
            o.sorgular.forEach(function (s) {
              if (s.lv !== 2) { return; }
              aG2.push({ aile: s.aile, satirlar: mRows[s.id].filter(function (x) { return kirilimAnahtari(x, aKir, 2) === s2; }) });
            });
            var oKp = oKirProp(mOrn[s2], 2);
            // K1 değeri her K1 bloğunun İLK iç satırında da yazılır (listedeki detay satırı mantığı; dış ara toplam satırı altta kendi K1'ini taşır);
            // bloğun diğer iç satırlarında yalnız K2 durur.
            if (iK2 > 0) { delete oKp[aKir[0].key]; }
            grupSatirlari(aG2, oKp, undefined).forEach(function (x) { aSatir.push(x); });
          });
          aL1Satir.forEach(function (x) { aSatir.push(x); });                // dış ara toplam, iç grupların altında
        }
      });
    }

    // L0 (genel toplam): aile başına birim satırları → GT satırları (listenin sonunda)
    var aG0 = [];
    o.sorgular.forEach(function (s) { if (s.lv === 0) { aG0.push({ aile: s.aile, satirlar: mRows[s.id] }); } });
    var iGt = 0;
    if (aG0.length) {
      grupSatirlari(aG0, {}, "GT", o.etiket).forEach(function (x) { aSatir.push(x); iGt++; });
    }
    return { satirlar: aSatir, kesildi: bKesildi, gtSayisi: iGt, bos: bKesildi && nL > 0 && aK1.length === 0, k1Sayisi: aK1.length };
  }

  return { aileler: aileler, sorgular: sorgular, birlestir: birlestir };
});
