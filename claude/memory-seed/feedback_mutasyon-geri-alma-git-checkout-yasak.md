---
name: feedback_mutasyon-geri-alma-git-checkout-yasak
description: "Mutasyon turunda geri alma DAİMA repo dışı kopyadan yapılır; commit'siz işte `git checkout -- <dosya>` tüm işi yok eder — çare: lider lane işini biter bitmez commit'ler"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

Mutasyon turunda (kasıtlı bozma → testin kırmızı olduğunu gör → geri al) geri alma **DAİMA**
mutasyondan önce alınmış **repo dışı bir kopyadan** yapılır, sonra hash ile doğrulanır.
⛔ `git checkout -- <dosya>` · `git restore` · `git stash` **KULLANILMAZ**: iş henüz
commit'lenmemişse bu komutlar dosyayı `origin/main` hâline döndürür ve **o lane'in tüm işini
yok eder.**

**Why:** 2026-09-17, türetilmiş bir depo. Lider, bug gate brifinglerine *"mutasyon sonrası `git checkout --
<dosya>` ile geri al"* yazdı. O sırada lane'lerin hiçbiri commit'lenmemişti (`HEAD ==
origin/main`), yani komut bir lane'de 211, diğerinde 230 satırlık işi silecekti. Birinci lane'in gate'i tuzağı
kendi fark edip scratchpad kopyası kullandı; ikinci lane'in gate'i zamanında uyarıldı. **Kayıp yaşanmadı
ama tamamen gate ajanının dikkatine kalmıştı** — brifing yanlıştı.

**How to apply:**
- Brifingde geri alma yöntemini **açıkça yaz**: "mutasyondan ÖNCE dosyayı scratchpad'e kopyala,
  geri yazmayı O KOPYADAN yap, `sha256sum` ile öncesi=sonrası doğrula, `git diff --stat
  origin/main` satır sayısının değişmediğini raporuna koy."
- ⭐ **Asıl çare brifing değil, COMMIT:** lider, bir lane'in işi biter bitmez o dala commit'ler.
  Kalıcı koruma budur; brifing metni yalnız ikinci savunma hattıdır.
- **CI tetikleyicilerini önce ölç:** türetilmiş bir depoda CI yalnız `push`/`pull_request` → `main` üzerinde
  tetikleniyor ⇒ feature dalına commit **hiç CI koşturmaz**. Yani "her değişiklikte CI koşmasın"
  isteği ile "işi commit'le" güvenliği **çelişmez**. Bu ölçülmeden commit'ten kaçınmak boşuna
  risk almaktır.
- Gate/inceleme ajanı raporunda geri almanın **kanıtını** istemeli: hash eşitliği +
  `git status --short`. "Geri aldım" beyanı kanıt değildir
  ([[feedback_canli-olcumde-model-beyani-kanit-degil]]).
- İlgili: [[feedback_lane-yesili-birlesim-yesili-degil]] (aynı turda, erken commit + erken
  entegrasyon birlikte çalışır).

Son-doğrulama: 2026-09-17 · Terfi: 2026-12-21
Applies-to: mutasyon turu / adversarial gate koşturan her iş; commit'siz worktree'de çalışan her ajan
