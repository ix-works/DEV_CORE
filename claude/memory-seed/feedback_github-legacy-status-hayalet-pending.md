---
name: feedback_github-legacy-status-hayalet-pending
description: "GitHub legacy /commits/<sha>/status ucunun toplu `state` alanı, repoda hiç legacy status yokken bile \"pending\" döner; CI yetkisi /check-runs'tır"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

**CI yeşil mi sorusunu `GET /repos/<O>/<R>/commits/<sha>/status` ile cevaplama.** O ucun **toplu `state`** alanı, repoda hiç legacy commit status yokken bile (`total_count: 0`) **`"pending"`** döner. Yetki `GET /repos/<O>/<R>/commits/<sha>/check-runs`'tır; legacy uç yalnız `statuses` **dizisi** için okunur, `state` alanı için değil.

**Why:** Ölçüldü 2026-09-16 (`<KULLANICI>/<TÜRETİLMİŞ-DEPO>`; çekirdek deposunda yeniden ölçüldü 2026-12-21: `state: "pending"`, `total_count: 0`, aynı commit'te check-run'lar 7/7 success). Bu alanı okuyan bir merge aracı, yalnız GitHub Actions check-run'ı kullanan bir repoda **sonsuza dek** "bekleyen kontrol var" der — ve bu **sessiz kilitlenmedir**: araç hata vermez, sadece hiç merge etmez. [[feedback_arac-basarisizligini-zararsiz-sayma]] ile aynı sınıf.

**How to apply:** Fail-closed merge kontrolünde check-run'ları oku; iki ucu birleştiriyorsan legacy taraftan yalnız `statuses` dizisini dönüştür. Vakadaki depoda merge aracı bu kuralla yazılıp bir testle çivilendi; çekirdeğin `scripts/merge_pr.py`'si legacy ucu hiç okumaz (`gh pr view --json statusCheckRollup`).

Son-doğrulama: 2026-12-21 · Applies-to: GitHub REST v3, check-run tabanlı CI kullanan her repo
