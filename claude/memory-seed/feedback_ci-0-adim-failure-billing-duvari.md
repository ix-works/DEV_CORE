---
name: feedback_ci-0-adim-failure-billing-duvari
description: "GitHub Actions'ta saniyeler içinde SIFIR adımla 'failure' = kod değil HESAP duvarı (ödeme/limit); tanı check-run annotation'ında, iş loglarında DEĞİL"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

**Bir CI işi 3-5 saniyede ve `steps: 0` ile "failure" dönüyorsa bu bir test hatası değildir.**
İş hiç başlamamıştır. En olası sebep hesap düzeyinde bir duvardır: ödeme başarısız ya da harcama
limiti dolmuş. Tanı **iş loglarında YOKTUR** (`gh run view --log-failed` → "log not found",
çünkü log hiç üretilmemiştir); mesaj **check-run annotation'ındadır**:
`gh api repos/<O>/<R>/check-runs/<id>/annotations` →
*"The job was not started because recent account payments have failed or your spending limit
needs to be increased."*

**Why:** ölçüldü 2026-09-20 (`<KULLANICI>/<TÜRETİLMİŞ-DEPO>`). Önce "geçici altyapı arızası" diye teşhis edildi
ve `gh run rerun` denendi — **yanlış sınıf**: duvar deterministiktir, yeniden koşum da aynı
saniyede düşer. Doğru soruyu ancak *ikinci* bir PR'ın da (yalnız bir .md değiştiren) 5/5 aynı
imzayla düşmesi sordurdu. Maliyet aritmetiği de ölçüldü: PRIVATE repo + `windows-latest` (2×
çarpan) + kök takımı **2411 sn ≈ 40 dk** × 2 Python sürümü ⇒ koşum başına ≈ **190 faturalanabilir
dakika**; 2000 dk'lık ücretsiz kota ayda ~10 koşumda biter.

**How to apply:** "CI kırmızı" gördüğünde ÖNCE **iş süresi + adım sayısına** bak (`gh run view
<id> --json jobs --jq '.jobs[]|"\(.name) \(.conclusion) adim:\(.steps|length)"'`). 0 adım =
altyapı/hesap; >0 adım = kod. 0 adımsa annotation'ı oku, `rerun` deneme. Çare seçenekleri (hepsi
kullanıcı kararı, maliyet farkları açıkça sunulur): harcama limitini yükselt · repoyu public yap
(public repo'da standart runner ücretsiz) · `windows-latest` → `ubuntu-latest` (2× çarpan düşer
ama **ölçülen platform değişir** — Windows'a özgü tuzaklar artık ölçülmez) · matris/tur sayısını
daralt · aylık sıfırlanmayı bekle.
⚠ Bir "CI yeşil mi" hükmüne dayanan her mekanizma (ör. güncelleme tabanını CI'dan alma,
[[feedback_once-sonra-turu-testler-degisirken-gecersiz]]) bu duvarda **fail-safe'e düşer** ve
beklenen hızlanma HİÇ gelmez — kotayı o mekanizmanın ön koşulu olarak yaz.
İlgili: [[feedback_github-legacy-status-hayalet-pending]] · [[feedback_monitor-sessiz-oldu-bash-background-ile-dogrula]]

Son-doğrulama: 2026-09-20 · Terfi: 2026-12-21 · Applies-to: GitHub Actions (private repo/ücretsiz kota); imza ("0 adım = altyapı") sağlayıcıdan bağımsız geçerli
