---
name: feedback_paralel-pr-guncel-main-gh-pr-update-branch
description: "Ortak dosyaya dokunan paralel PR'ı güncel main'le CI'dan geçirmek için yerel rebase + force-push DEĞİL `gh pr update-branch` — auto mod force-push'u reddeder; sunucu tarafı merge commit'i CI'ı yeniden koşturur"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

İki PR aynı dosyaya (ör. `governance/infra-changelog.md`) dokunuyorsa ve biri merge edildiyse, ikincisinin
**güncel main'le birleşmiş hâli** CI'dan geçmeden merge edilmez. Bunun için yerel `git rebase origin/main` +
`git push --force-with-lease` YAPMA: auto modda sınıflandırıcı force-push'u "yıkıcı eylem" diye REDDEDER
(2026-11-19 ölçüldü). Bunun yerine:

```
gh pr update-branch <N> --repo <ORG>/<REPO>     # sunucu main'i dala merge eder, force yok
gh pr view <N> --repo <ORG>/<REPO> --json headRefOid   # birkaç sn sonra YENİ uç SHA'yı oku
```

Ardından CI'ı **yeni uç SHA'ya** bağlı izle; `gh pr checks` kayda geçmeden boş döner ⇒ "pending yok" tek
başına "bitti" demek değildir (bekçi en az beklenen kontrol sayısını görmeden bitmemeli).

**Why:** 2026-11-19 — iki paralel PR'dan ilki merge edilince ikincisinde yerel rebase yapıldı, force-push
reddedildi; `gh pr update-branch` ile çözüldü. Bu adımda kurulan ilk CI bekçisi kontroller kayda geçmeden
"bitti" dedi.
**How to apply:** paralel PR'ın ilki merge edildiğinde önce `mergeable` oku; CLEAN olsa bile ortak dosya varsa
`update-branch` → yeni SHA → CI → merge. Yerel dal sonradan uzakla ayrışır; squash merge sonrası yerel dal
silinir, sorun değildir.

Son-doğrulama: 2026-11-19 · Applies-to: GitHub PR akışı, auto mod (tüm projeler)
