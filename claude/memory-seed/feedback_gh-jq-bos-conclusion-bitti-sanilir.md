---
name: feedback_gh-jq-bos-conclusion-bitti-sanilir
description: "gh pr view statusCheckRollup'ta koşan işin conclusion'ı null değil BOŞ METİN gelir — jq `.conclusion // .status` bekleme döngüsünü hemen \"bitti\" diye çıkarır"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

`gh pr view <N> --json statusCheckRollup` çıktısında koşan bir check-run'ın `conclusion` alanı `null` değil, `""` (boş metin) geliyor. jq'nun `//` operatörü yalnız `null` ve `false` için devreye girer. Bu yüzden `.conclusion // .status` boş metni döndürür ve "IN_PROGRESS içeriyor mu" diye bakan bekleme döngüsü ilk turda çıkar.

**Why:** 2026-12-15'te bir PR'ın CI bekleyicisi hemen `:14` yazıp "tamamlandı" dedi; 14 işin hepsi hâlâ IN_PROGRESS'ti. Bekleyicinin sessiz başarısı, CI bitti sanılıp merge'e geçilmesine yol açabilirdi. Çapraz kontrolle yakalandı: işler `name status conclusion` biçiminde ayrıca listelendi.

**How to apply:**
- Bekleme koşulunu `if .status=="COMPLETED" then .conclusion else .status end` ile kur.
- Döngü bitince sonucu bir kez `name status conclusion` listesiyle doğrula.
- Merge kararını bekleyicinin çıktısına değil, `statusCheckRollup`'ın doğrudan okunmasına dayandır.

Son-doğrulama: 2026-12-21 · Applies-to: `gh` ile CI bekleyen her betik/Monitor. İlgili: [[feedback_monitor-sessiz-oldu-bash-background-ile-dogrula]].
