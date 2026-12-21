---
name: feedback_makine-tasinmasi-yol-kaymasi
description: "Klasör/makine taşımasında SESSİZ kırılan üç yüzey: worktree işaretçileri (iki uçtan birden) · mutlak hedefli junction'lar · Claude Code proje-HAFIZA klasörü (yol-hash'li → taşınmazsa split-brain); taşımada ölçülen dört kol + yan tuzaklar"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

Klasör ya da makine taşımasından sonra üç yüzey **hata vermeden** kırılır: worktree işaretçileri · mutlak hedefli
junction'lar · Claude Code proje-hafıza klasörü. Eski yolu gören her kayıt/brif ŞÜPHELİDİR. Ölçülen iki taşıma:
2026-09-16 (OneDrive altına) ve 2026-09-20 (OneDrive dışına, kısa köke), aynı makinede türetilmiş bir depo, bir proje ve DEV_CORE.

## 1. Worktree işaretçileri

**Why:** Worktree, repo ile worktree arasında **iki yönlü** işaretçi tutar: `<worktree>/.git` → admin dizini, `.git/worktrees/<ad>/gitdir` → worktree. Klasör taşınınca **ikisi de** eski mutlak yolu gösterir. Git bunu hata olarak bağırmaz — `git worktree list` satırı `prunable` diye işaretler, komutlar `fatal: not a git repository: (NULL)` verir ve worktree'deki **commit'siz iş erişilemez** hâle gelir. Kimse o worktree'ye dokunmadıkça fark edilmez. Ölçülen iki vaka: türetilmiş deponun iki worktree'si (fark edildi, onarıldı) ve **DEV_CORE'un `infra/2026-09-14-ajan-bekcisi` worktree'si** — iki gün boyunca kimse bakmadığı için sessizce kırık kaldı; onarınca **6 değişmiş + 2 yeni dosyalık commit'siz iş** ortaya çıktı.

**How to apply:**
- Makine/klasör taşımasından sonra HER repoda: `git worktree list` → `prunable` var mı bak; varsa `git worktree repair "<yeni-worktree-yolu>"`. `prune` DEĞİL — `prune` kaydı siler, iş kaybolur (istisna: aşağıda ④).
- Onarımdan sonra `git status --short` + dalın içerik karşılaştırması (`team_setup.py --wt-denetim`; `git cherry` yalnız ek sinyal, `--is-ancestor` squash-merge'de yanıltır — CLAUDE.core §1.1 WORKTREE 3) ile içeride bekleyen iş olup olmadığını ÖLÇ.
- Kod içindeki eski yolları körlemesine değiştirme: 2026-09-16 taraması 4 repoda 172 eşleşme buldu, koddakilerin **hepsi** ya yorum ya sentetik test verisiydi (slug/deny-kuralı fixture'ları) — işlevsel kırılma YOKTU. Değiştirilseydi testler bozulurdu.
- ⚠ Yeni yol **boşluk içeriyorsa** (ör. `OneDrive - <KURUM>`) kabuk komutlarında DAİMA tırnakla; `cmd /c <betik> <arg>` biçiminde betik yolu VE argüman ikisi birden boşlukluysa cmd.exe ilk/son tırnağı atar ve **betik hiç başlamaz** → `call` ekle.

## 2. Proje-HAFIZA klasörü (yol-hash'li)

Claude Code'un proje-hafıza klasörü **yol-hash'li**: `C:\<ÜST>\<PROJE>` → `C--<ÜST>-<PROJE>` ·
`<EV-DİZİNİ>\<KÖK>\<ÜST>\<PROJE>` → `C--Users-<KULLANICI>-OneDrive---<KURUM>-<KÖK>-<ÜST>-<PROJE>`
(kural: `:` `\` `_` ve boşluk → `-`).

**Why:** klasör taşınıp hafıza dizini YENİ ada taşınmazsa oturum **hafızasız** açılır (MEMORY.md
ve JIT-recall indeksi yüklenmez) **ve** o oturumda yazılan her ders YENİ boş klasöre düşer ⇒
iki hafıza dizini ayrışır (**split-brain**). "Sonraki oturumda eski klasörden okurum" ÇÖZÜM DEĞİL:
① açılışta otomatik yüklenen yüzey yine boştur, ② yazma yine yeni klasöre gider.

**How to apply:**
- Taşımanın parçası olarak proje klasörünü **yeniden adlandır** (kopyalama değil — iki kopya ayrışır):
  `Rename-Item "<eski-hash-ad>" "<yeni-hash-ad>"`, Claude Code KAPALIYKEN.
- Açılışta **ölç**: `memory` dosya sayısı beklenenle aynı mı (2026-09-20: 279).
- Kurtarma ucuz: memory dizininin kendi PRIVATE remote'u var (`<KULLANICI>/<proje>-memory`) —
  eksikse klonla. Gün-sonu **memory push'u** bu sınıfın sigortasıdır.
- Aynı turda **junction'lar** da kırılır: <PROJE>'da 4 tane (`core`, `.claude\agents`,
  `.claude\skills`, `.claude\commands`), hepsi mutlak hedefli. Çare `team_setup.py
  --repair-junctions`; elle `mklink` YASAK (D16).

## 3. 2026-09-20 taşımasında ölçülen — öngörülen çare YETMEDİ (4 kol)

Yukarıdaki "How to apply" *"junction'lar kırılır → `--repair-junctions`"* diyordu. **Taşıma
yapıldı ve çare tek başına çalışmadı.** Ölçülen gerçek:

**① `Move-Item` junction'ı ÖLÜ BIRAKMAZ — BOŞ GERÇEK KLASÖRE çevirir.**
4 junction'ın (`core`, `.claude\agents`, `.claude\skills`, `.claude\commands`) dördü de
hedefsiz *junction* değil, **0 dosyalı gerçek dizin** olarak geldi. `team_setup.py
--repair-junctions` bunları görünce fail-safe davranıp **DOKUNMADI**:
`[FAIL] … junction DEĞİL gerçek klasör — elle incele, DOKUNMADIM`. Doğru sıra:
① boş olduklarını ÖLÇ ② **`rmdir`** ile sil (özyinelemesiz — doluysa hata verir, kendi kontrol
grubudur; `rm -rf`/`Remove-Item -Recurse` KULLANMA) ③ `--repair-junctions`.

**② Guard kilidi: kopuk `core` junction'ı TÜM Bash'i kapatır (kendi kendini onaramaz).**
`pre_tool_guard` fail-closed: `core\scripts\hooks\pre_tool_guard.py` yoksa `ls` bile
reddedilir ⇒ onarım komutu da koşamaz. **Çıkış yolu kullanıcının kendi terminalidir** ve
`core/...` göreli yolu ölüdür — DEV_CORE'un MUTLAK yolu verilir:
`python "C:\<KÖK>\<ÜST>\DEV_CORE\scripts\team_setup.py" --project "<proje>" --repair-junctions`

**③ Hafıza klasörü: RENAME değil COPY yapılırsa 3 klon doğar (gizli split-brain).**
Taşıma sonrası `C--<KÖK>-<ÜST>-<PROJE>` · `C--<ÜST>-<PROJE>` · `C--Users-…-<ÜST>-<PROJE>` üçü de **279 md,
aynı HEAD `a1de5d6`, üçü de temiz** çıktı. Bugün ayrışma YOK ama biri yanlışlıkla açılırsa
başlar. Silmeden önce ölç:
`diff -rq --exclude=.git <klon> <aktif>` + `git status --short` + `rev-list --left-right --count`;
üçü de sıfırsa fazlalık klon silinir, **transkriptler (`*.jsonl`) bırakılır**.

**④ `git worktree prune` MEŞRU olabilir — ama üç kanıtla.**
Taşıma-öncesi denetim *"0 açık worktree"* demişti; DEV_CORE'da yine de `prunable` bir kayıt
çıktı (`…\.wt\DEV_CORE\2026-09-14-ajan-bekcisi`). `repair` İMKÂNSIZDI: hedef dizin hiç yok.
`prune` yasağı mutlak değil, **ölçülmemiş prune** yasaktır. Üç kanıt: ⓐ çalışma dizini yok
(commit'siz iş fiziksel olarak imkânsız) ⓑ `git cherry -v main <dal>` **boş** ⓒ dal main'in
gerisinde (ⓑ ve ⓒ yalnız **ek sinyal** — hüküm `team_setup.py --wt-denetim` içerik karşılaştırmasıdır, CLAUDE.core §1.1 WORKTREE 3). `prune` **kaydı** siler, **dalı silmez** — doğrulandı, dal duruyor.

**Yan tuzaklar (aynı turlarda ölçüldü):**
- OneDrive altında çalışmak: placeholder `ReadOnly` özniteliği `--wt-kapat`'ı kilitliyordu (DEV_CORE#284) · MSYS `find`
  placeholder dizinini symlink sanıp sahte "0 dosya" ölçümü üretiyordu. İkisi de repoları OneDrive dışına taşıyınca
  **yapısal olarak** biter (yol 67 → 11 karakter).
- Claude Code'un `!` ön-ekli kabuğu **Git Bash'tir, PowerShell değil** — PowerShell sözdizimi
  `syntax error near unexpected token` verir.
- Git Bash'te **`cmd /c` MSYS tarafından bozulur** (`/c` → `C:\` yola çevrilir, cmd etkileşimli
  açılır ve komut SESSİZCE koşmaz). Doğrusu **`cmd //c`**.
- ⛔ **Windows yolunu Python string'ine yazarken kaçış tuzağı** — bu turda **3 kez** ısırıldı. `\\a` → **BEL (0x07)**, `\\t` → TAB, `\\2026` → oktal kaçış. En sinsisi `\\a`: **geçerli** bir kaçış olduğu için `SyntaxWarning` BİLE ÇIKMAZ, dosyaya sessizce kontrol karakteri yazar (`C:\\arsiv` → `C:<BEL>rsiv`). Kural: Windows yolu yazarken **ham string** (`r"..."`) ya da `chr(92)` kullan; yazdıktan sonra **DAİMA doğrula**: `[hex(c) for c in p.read_bytes() if c < 9 or 0x0e <= c < 0x20]` boş olmalı.
- Taşıma runbook'undaki *"önce `.tmp`'yi sil"* adımı atlandı ⇒ **7668 dosya / 85 MB / 4 artık
  git deposu** taşımaya dahil oldu. Silmek zararsız: hook'lar gerekeni yeniden üretti
  (JIT-recall indeksi 61 ms).

Son-doğrulama: 2026-12-21
Applies-to: taşınan makinedeki tüm repolar (türetilmiş depolar, projeler, DEV_CORE), worktree'leri ve Claude Code proje-hafıza klasörleri; Windows

İlgili: [[feedback_izole-tmp-git-reposu-disinda]] · [[feedback_ajan-bekcisi-her-zaman]]
