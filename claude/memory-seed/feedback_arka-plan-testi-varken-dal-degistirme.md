---
name: feedback_arka-plan-testi-varken-dal-degistirme
description: "Arka planda test koşarken AYNI klonda git switch/checkout yapma — ağaç ara durumdan geçer, koşan testin sonucu geçersiz olur (ff öncesi eski dal yazılır)"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

**Vaka (2026-10-20, türetilmiş bir depoda yayın):** katalog test komutları arka planda koşarken
aynı klonda `git switch main && git merge --ff-only origin/main` yapıldı. Hedef ağaç
koşan dalla birebir aynıydı, yine de `switch` önce **bayat yerel main'i** (167 dosya) yazdı,
ff sonra geri getirdi. O pencerede koşan test 300 sn zaman aşımıyla düştü (rc=1); aynı test
CI'da üç kez yeşildi. Yerel ölçüm geçersiz kaldı ve yeniden koşmak ~30 dk istedi.

**Why:** "Uç noktalar aynı ağaç" ≠ "geçiş sırasında ağaç sabit". `switch` + `merge` iki ayrı
yazımdır; aradaki durum koşan süreçlere görünür. Hata sessizdir: test kırmızı ama sebep kod değil.

**How to apply:**
- Aynı klonda arka plan test/derleme varken dal değiştirme. Ya bitmesini bekle ya da dalı
  `git fetch` + `git branch -f main origin/main` (checkout'suz) ile ilerlet, ya da ayrı worktree kullan.
- Dal değiştirmeden ÖNCE yerel hedef dalın nerede olduğuna bak (`git log -1 main`): bayatsa
  `switch` ara yazım yapar.
- Bu pencerede kırmızı çıkan yerel testi kod hatası sayma; hüküm CI'dan, yerel sonucu "geçersiz" yaz.
- İlgili: [[feedback_paralel-oturum-ayni-calisma-agacinda-degisikligi-tasir]] (orada kaynak paralel oturum, burada kendi arka plan sürecim).

prior-art: yok (paralel-oturum dersi farklı sınıf — commit'siz değişikliğin taşınması)
Son-doğrulama: 2026-10-20 · Terfi: 2026-12-21
Applies-to: tüm git repoları; uzun arka plan test koşan her iş
