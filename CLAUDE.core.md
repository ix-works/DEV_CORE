# CLAUDE.core.md — Çekirdek Loader (DEV_CORE; her projede fiziksel kopya `.claude/rules/00-claude-core.md` olarak yüklenir)

> **Bu dosya metodoloji çekirdeğinin loader'ıdır.** Projeler bunu `@import` ile DEĞİL,
> `team_setup.py`'nin (`claude_overlay`) ürettiği fiziksel kopya `.claude/rules/00-claude-core.md`
> üzerinden yükler (Q286, 2026-09-12 — junction ardındaki import dış import sayılıp onaysız
> yüklenmiyordu). Proje-özel bilgi (SAP bağlantısı, aktif paketler, yerel kurallar) PROJE
> `CLAUDE.md`'sindedir — buraya YAZILMAZ.
> **Konum bilinci:** Kopya proje içinde yaşar ama buradaki TÜM göreli linkler CORE köküne
> göredir (proje kökünden erişim: `core/<yol>`).

---

<kesin-yasaklar priority="MUST-NOT" enforcement="ADR-0005 · bypass-yok · istisna-yok · FİZİKSEL-DAMGA">

```
████████████████████████████████████████████████████████████████
█  ⛔  KESİN YASAKLAR — BYPASS YOK, İSTİSNA YOK (ADR 0005)  ⛔  █
████████████████████████████████████████████████████████████████
```

> **Bu yasakların TAM metni her projenin kök `CLAUDE.md`'sine FİZİKSEL damgalıdır**
> (kanonik: `claude/kesin-yasaklar.canonical.md`) — junction/`@import`'a bağımlı DEĞİL:
> kök CLAUDE.md doğrudan yüklenir, junction kırılsa da anayasa context'te. `init_project`
> damgalar · `check_kesin_yasaklar` guard'ı (run_all_validators + session_start +
> pre_tool_guard SAP-yazma) damganın kanonikle eşliğini zorlar · `sync_yasaklar.py`
> kanonik değişince yeniden damgalar. **Özet (tam metin kök CLAUDE.md'de):**
>
> - **A — Standart SAP objeleri** (Z/Y ya da bildirilmiş `/<NS>/` ile başlamayan; ADR 0005 A-EK): yarat/değiştir/sil YASAK; append/DTEL adını AI önermez.
> - **B — Standart tablo verileri**: direkt `INSERT/UPDATE/DELETE/MODIFY` YASAK (released API→BAPI→RFC→BDC→manuel; ağaç: `standards/10`).
> - **C — Sistem state**: transport/package yaratma/release, enqueue lock silme YASAK.
> - **D — Z'li obje**: login = projenin `master_language`'i; 4 field label TAM; activate öncesi REST GET doğrula.
>
> **Yapılması gerekiyorsa:** DUR → AÇIKLA → ÖNERİ SUN → KULLANICIDAN İSTE → BEKLE → DEVAM. "Küçük dokunuş" istisnası YOK.
> 📖 Detay: [`governance/decisions/0005-sap-standart-obje-koruma-ve-sistem-state-yasaklari.md`](governance/decisions/0005-sap-standart-obje-koruma-ve-sistem-state-yasaklari.md)

</kesin-yasaklar>

> **🧭 ÇEKİRDEK DAVRANIŞ — lider + TÜM alt-ajanlar:** **TAHMİN YASAK = kanıtlı hareket et.**
> Yöntem/pattern/syntax/alan-adını mevcut artefakt + playbook/standard'dan doğrula, canlı
> teyit et; "activated/uploaded/çalıştı" mesajına güvenme; emin değilsen DUR → sor;
> DTEL/append adı önerme (kullanıcı verir). (Tam yasak metni kök CLAUDE.md'de fiziksel damgalı.)

> **🔎 ARAMA TALİMATI (D29 — kritik):** `core/` bir **junction**'dır ve `Grep`/`Glob`
> junction'ı **TAKİP ETMEZ**. Kontrollü deney (2026-07-09): *ignore'suz* bir junction'ın
> arkasındaki dosya iki araçla da **bulunamadı**; aynı dosya gerçek dizindeyken bulundu.
> Yani sebep `.gitignore` DEĞİL — `/core/` satırını silmek ya da `respectGitignore:false`
> yapmak **hiçbir şeyi değiştirmez**. İkisi de **SESSİZCE BOŞ** döner; "dosya yok" ile
> ayırt edilemez. **Kökten sıfır-sonuç ≠ "core'da yok".**
>
> **YAPISAL ÇÖZÜM — önce buraya bak:** `governance/CORE-INDEX.md` (proje reposunda
> **gerçek** dosya → kökten aranır, bulunur, doğru `core/...` yolunu verir).
> `build_core_index.py` üretir, `check_core_index_fresh.py` tazeliğini zorlar.
>
> Doğrudan aramak gerekirse DAİMA `path=` ile:
> - **`Grep`:** `path="core"` veya `path="core/playbook"` — pattern serbest.
> - **`Glob`:** `path="core"` **+ tek-segmentli pattern** (`"**/*.md"` ya da `"*.md"`).
>   ⚠ `path=` verildiğinde pattern'de `/` geçerse Glob **DAİMA 0** döner →
>   `Glob("core/playbook/*.md")` ve `Glob(path="core", "playbook/*.md")` İKİSİ DE YANLIŞ.
>   Doğrusu: `Glob(path="core/playbook", "*.md")`.
> - **`Read`:** göreli `core/...` çalışır (hook'ların verdiği yollar artık önekli).
> - **`Bash`:** `rg -L --no-ignore <p>` **veya** açıkça `rg <p> core/`; `find -L core`
>   (`find core` → 0). `--no-ignore` TEK BAŞINA yetmez, `-L` TEK BAŞINA yetmez.
>
> **Alt-ajanlara da söyle:** brifingde `path=core/` demezsen ajan metodolojinin var
> olduğunu bile keşfedemez ve "böyle bir kural yok" diye rapor eder.

---

## 1. KATMAN ÖZETİ (Rule Architecture — ADR 0003 + 0020)

| Katman | Konu | Yer | Nasıl yüklenir |
|---|---|---|---|
| **L1a** | Her-oturum davranış değişmezleri | **§1.1 (aşağıda)** | her oturum (bu dosyanın projedeki fiziksel kopyası `.claude/rules/00-claude-core.md`) |
| **L1b** | Dosya-türüne bağlı davranış (ADT sırası, reviewer, yerleşim) | [`claude/rules/`](claude/rules/) | projede `.claude/rules/` **gerçek klasör kopyası** (Q286): `paths:`'li kural eşleşen dosya okununca yüklenir (`path_glob_match`, ölçüldü 2026-09-12) — yalnız proje kökü altında (§1.1 WORKTREE 5). Eski "#17204 → her oturum koşulsuz" gözlemi junction dönemine aitti; 2026-08-20→09-12 arası junction nedeniyle hiç yüklenmedi. Yüklenmeyen tembel kuralı inspector A3 BULGU yazar (proje dışı yolda `bilgi`) |
| ~~L1c~~ | ~~AGENTS.md~~ — **SUPERSEDED (D1 2026-08-01)**: içerik §1.1 + rules/ + MAINTENANCE + operating-model'e taşındı | — | — |
| **L2** | Stabil kurumsal standartlar (naming, coding, UI, doc format) | [`standards/`](standards/) | on-demand |
| **L3** | Operasyonel pattern (ADT pattern bankası, lessons-learned) | [`playbook/`](playbook/) | on-demand |
| **L4** | Paket-spesifik (prefix, bağımlılık, istisna) — **PROJE reposunda** | `<source_root>/<MODULE>/<PKG>/.rules.md` | on-demand |

> **⚠ 2026-07-10 memory/recall denetiminin İKİ DEĞİŞMEZİ** (vaka anlatısı + nasıl-yazılır:
> [`docs/claude-rules-nasil-yazilir.md`](docs/claude-rules-nasil-yazilir.md)):
> ① Claude Code `CLAUDE.md` okur, projede CLAUDE.md varken **`AGENTS.md`'yi okumaz** (2.1.277+: CLAUDE.md
> yoksa AGENTS.md okunur — ölçüldü 2026-11-19); düz markdown link **hiçbir şey
> yüklemez** → **"yüklendi" varsayma** *(356 satır / 25 zorunlu kural sessizce ölüydü ve ekran
> teyidi her oturum "yüklendi" diyordu)*.
> ② Frontmatter'da **yalnız `paths:`** okunur; yanlış anahtar kuralı öldürmez, *sessizce her
> oturuma taşır* — üstelik bunu ölçmek için kurulan hook da kör olabilir ⇒ **anahtar adını
> dokümandan değil ÇALIŞAN SÜRÜMDEN doğrula.**

## 1.1 HER-OTURUM DAVRANIŞ DEĞİŞMEZLERİ (L1a)

- **GIT:** `main`'e doğrudan commit YOK → branch + PR. Commit = **lider**; alt-ajan commit/push etmez.
  **Branch DAİMA açık başlangıç noktasıyla açılır:** `git fetch -q origin && git checkout -b <ad> origin/main`.
  Çıplak `git checkout -b <ad>` **bulunduğun yerden** dallanır; bir önceki PR **squash**-merge edilmişse
  o branch'in commit'leri main'de artık **başka bir SHA** olarak durur → yeni PR **CONFLICTING** açılır.
  *(Vaka 2026-07-28: `checkout main && pull` bir `&&` zincirinin erken kırılan adımıydı, sessizce hiç
  koşmadı; sonraki branch eski noktadan açıldı. Başlangıcı komutta vermek bu sınıfı tümden kapatır —
  senkron adımının koşup koşmadığına bağımlı olmaz.)*
  **Commit'e yalnız kendi dosyalarını ADIYLA ekle** (`git add <yol> <yol>`); paylaşılan ağaçta
  `git add -A` / `git add .` YOK (tek istisna: yeni projenin ilk iskelet commit'i, `PROJECT_BOOTSTRAP`) —
  başka oturumun/ajanın commit'lenmemiş işini süpürür. Ateşler: her
  `git add` öncesi; önce `git status --short` ile listeye bak. *(Vaka 2026-08-20: iki `git add -A`
  kapıdan geçmemiş ~3.900 satırı commit'e taşıdı; geri alındı.)*
  ⚠️ Worktree yalnız provizyonlu açılır: `team_setup.py --provision-worktree` (junction + `.conn_adt` provizyonu şart — D16; çıplak `git worktree add` guardrail'siz kalır).
- **⛔ WORKTREE YAŞAM DÖNGÜSÜ — kanonik yol + kim açar + gün-sonu denetimi (2026-08-29, kayıt #80):**
  1. **KANONİK YOL (yol icat etme):** `<proje.parent>/.wt/<proje-adı>/<dal-etiketi>`.
     Açma **tek komutla**: `python core/scripts/team_setup.py --wt-ac <dal>` — yolu **kendisi
     üretir** (`--wt-yolu <dal>` yalnız basar). Dal yerelde varsa mevcut dalı açar; yeni dalı main
     dışından açmak için `--wt-taban refs/...` (tam ref ya da tam SHA) — böyle bir worktree
     `--wt-denetim`de ALARM verebilir (denetim main'e karşıdır). *(Vaka 2026-08-28: yol her oturumda yeniden
     icat edildiği için tek makinede **4 artık worktree / 4 farklı adlandırma**, en eskisi
     3 haftalık; ikisi git'e kayıtsız yetimdi.)*
     ⭐ **Kök neden repo DIŞINDA:** repo kökünden `rglob`/`os.walk` yapan araçlar (statusline,
     validator'lar, `behavior_manifest`) worktree kopyalarına **yapısal olarak ulaşamaz** ⇒
     "bayat kopya tarandı" hata sınıfı mekanik olarak imkânsızlaşır. Budama listeleri o
     sınıfı ancak *sonradan* kapatır (2026-08-18 · 2026-08-28 iki ısırık) — **ikisi
     birbirinin yerine geçmez**: budama eski/iç worktree'ler için durur.
  2. **KİM AÇAR:** ⭐ **çok-repolu görevde worktree'yi LİDER açar.** Alt-ajana verilen
     `isolation:"worktree"` yalnız **içinde bulunulan** projenin ağacını verir; hedef başka
     bir repoysa ajanın **yazacak yeri olmaz**. *(Ölçülmüş vaka 2026-08-19: bir infra-expert
     bu yüzden **26 dakika** ölçülebilir çıktı üretemedi.)* Brifing worktree yolunu
     **açıkça** taşır; yol yoksa ajan durup lidere sorar.
  3. **GÜN-SONU DENETİMİ (aşağıdaki gün-sonu adımının parçası):**
     `python core/scripts/team_setup.py --wt-denetim` — hiçbir şey silmez, `exit 1` =
     operatör müdahalesi. Ölçtüğü dört şey: ⓐ `git worktree list` ↔ disk (kayıtsız yetim)
     ⓑ her dal için **İÇERİK karşılaştırması** — dalın değiştirdiği dosyalar
     (F = `git diff --no-renames --name-only $(git merge-base refs/heads/main refs/heads/<dal>) refs/heads/<dal> --`)
     main'de aynı mı (`git diff --no-renames --name-only refs/heads/main refs/heads/<dal> -- <F>`
     boş ⇒ iş main'de; **F boşsa dalda iş yok — ikinci komutu koşma**: boş `--` main'in tüm farkını
     listeler; `--no-renames` yoksa yeniden adlandırmada eski yol düşer, `refs/heads/` iki tarafta
     da yoksa aynı adlı tag dalı ya da `main`'i gölgeler); `git cherry -v`
     yalnız **ek sinyal** ⓒ `git status --short --ignored
     --untracked-files=all` (izlenen = FAIL · gitignore'lu **scratch-dışı** = hasat adayı; `--wt-ac`'in kendi
     provizyonu — doğru hedefli bağ · manifest-eş overlay · ana projeyle bayt-eş kopya — hariç, değişmiş kopya hariç DEĞİL)
     ⓓ yetimlerde `git hash-object` → `git cat-file -e` + `gitdir`siz bayat metadata.
     ⛔ **`--is-ancestor` KULLANILMAZ** — squash-merge'de yanıltır (ölçüldü: 5 dalın 5'i
     "merge edilmemiş" göründü; tek istisna aşağıda: entegrasyon dalına gerçek merge bağı). ⛔ **`git cherry` hüküm DEĞİLDİR** — çok commit'li dal
     squash-merge edilince her commit `+` çıkar (Issue #280; o 5 dal tek commit'liydi).
     Bilinen sınır: squash **sonrası** main aynı dosyaya dokunduysa içerik farklı görünür ⇒
     ALARM **beklenebilir (paylaşılan dosyada sık)**; farkı elle incele — sessiz onay değildir.
     **Entegrasyon dalı ara katmanı** (vaka 2026-11-15: 10 dalın 10'u ⓑ'de FAIL verdi, hepsinin işi main'deydi):
     dal önce bir entegrasyon dalına **gerçek merge** ile girip entegrasyon dalı main'e squash edildiyse ⓑ (araç
     çıktısında ②) FAIL beklenir. Hüküm entegrasyon dalının merge edilen PR'ından kurulur (`gh pr view <N> --repo
     <ORG>/<REPO> --json headRefOid,mergeCommit` — uzak dal silinmiş ya da main sonradan ilerlemiş olsa da çalışır):
     ⑴ `git merge-base --is-ancestor refs/heads/<dal> <headRefOid>` (gerçek merge bağında `--is-ancestor`
     GEÇERLİDİR; yukarıdaki yasak yalnız dal→main squash bağı içindir) ⑵ squash commit'inin değiştirdiği dosyalarda
     (F = `git diff --name-only <mergeCommit>^ <mergeCommit>`) entegrasyon dalının son hâli main'e aynen girmiş:
     `git diff --name-only <headRefOid> <mergeCommit> -- <F>` boş ⑶ `--wt-denetim`
     çıktısında bu worktree için ⓒ (araç çıktısında ③) FAIL yok ve HASAT ADAYI yok — ya da ③b adayları ana projede
     aynı göreli yola kopyalandı ve md5 eşitliği ölçüldü (araç onları yine listeler) — ve kalan bulgu bu dalın ⓑ'si.
     Üçü de geçerse `--wt-kapat --zorla` meşrudur; ⑶ ölçülmeden verilen `--zorla` commit'lenmemiş işi ve hasat
     adayını da siler.
     Prior-art: `merge-tree` 3-yollu karşılaştırma denendi (2026-09-25, 8 kollu matris) —
     main'in aynı dosyaya dokunduğu kolda o da yanlış alarm verdi, iyileştirme yok.
     ⛔ ⓓ olmadan *"yetimde özgün iş var mı"* **cevaplanamaz**: düz dosya karşılaştırması
     satır-sonu gürültüsüyle **150 "farklı" dosya** gösterdi, gerçek fark **24**'tü.
  4. **KAPATMA:** `--wt-kapat <dal>` — **silme sırası DAİMA junction-önce** (`rmdir`/`unlink`
     ile bağ kaldırılır, sonra ağaç); `rm -rf` bir junction'a girerse **hedefi** siler.
     Denetim temiz değilse `--zorla` olmadan dokunmaz; `git worktree remove` dört vakada da
     `Permission denied` verip **metadata'yı silip dizini bıraktığı** için her adım
     tekrar-denemelidir.
  5. **WORKTREE DOSYASI `paths:` KURALINI YÜKLEMEZ:** oturumun proje kökü dışındaki bir worktree dosyasını okurken/düzenlerken eşleşen `.claude/rules/<kural>.md`'yi elle oku ya da işi o worktree'de açılan oturumla yap — `paths:` yalnız proje kökü altındaki dosyada ateşler (ölçüldü CC 2.1.332: proje dışı okumada 0 yükleme satırı; DEV_CORE #451, inspector A3 bunu `bilgi` diye yazar).
- **ÇEKİRDEK GÜNCELLEMESİ = `/core-guncelle`:** kullanıcı *"core / DEV_CORE güncelle"* derse ya da
  `session_start` *"origin'in gerisinde"* derse → `/core-guncelle` (kanonik:
  [`playbook/howto-cekirdek-guncelleme.md`](playbook/howto-cekirdek-guncelleme.md)). Yalnız `git pull`
  YETMEZ — `team_setup`, aynı makinedeki diğer projeler, doğrulama ve oturumu yeniden açma o prosedürdedir.
- Gün-sonu: checkpoint + `SESSION_NOTES.md` + WIP commit + **`push origin main` ZORUNLU** — main'e doğrudan
  commit YOK olduğundan bunun anlamı: **iş dalı PR ile main'e GİRER** (CI yeşil → merge → birleşen dal uzakta ve
  yerelde silinir; uzak dalı silmeden ÖNCE dal ucu = merge edilen PR'ın `headRefOid`'i ölçülür, yoksa merge sonrası
  push'lanan commit kaybolur → yerel `main` origin'e eşitlenir; ölçüm `main`'e geçip eşitledikten SONRA:
  `git log origin/main..main` boş + `git ls-remote --heads origin` yalnız `main` ya da bilinçli açık dallar). Dalı
  yalnız push'lamak bu maddeyi KARŞILAMAZ (vaka 2026-11-08: 21 commit'lik dal push'landı, PR hiç açılmadı, ertesi
  sabah `/core-guncelle` "dal main değil" diye durdu). **Kapıdan geçmemiş iş main'e GİRMEZ:** BUG GATE BLOCKER'ı açık
  ya da kapısı koşmamış iş dal hâlinde push'lanır, durumu RESUME'ye yazılır ve kullanıcıya söylenir; kullanıcı
  açıkça "dal açık kalsın" derse de karar RESUME'ye yazılır; RESUME'de açık diye yazılmış dalın (kapı bekleyen dal dahil) `--wt-denetim` ⓑ
  FAIL'i beklenir — ⓒ FAIL'i ya da hasat adayı beklenmez, onlar yine giderilir — ve gün o dal için kapanır (gün kapansın diye kapıdan geçmemiş iş main'e alınmaz) +
  **auto-memory git'i commit+push** (memory dizini kendi PRIVATE remote'lu git'indedir —
  2026-08-12: makine-lokal tek kopya riski ölçülerek kapatıldı; push'suz memory = yedeksiz)
  + ⭐ **`--wt-denetim` (yukarıdaki madde 3)** — açık worktree'lerde main'e gitmemiş iş ya da
  hasat edilmemiş hafıza kalmadığı ölçülmeden gün kapanmaz.
  + ⭐ **Ertelenmiş-iş süpürmesi (kullanıcı kuralı 2026-09-25):** `governance/deferred-triggers.md`
  bir **iş listesidir** ⇒ gün-sonunda güncellenen dosyalar arasındadır. O gün dokunulan paket/konunun
  kalemleri taranır: bugün **kapanan · iptal kararı verilen · başka bir işe/maddeye katılan** her
  kalem **kaynağıyla** (PR/commit + ölçüm satırı — iş kapanışında · karar cümlesi — iptalde · katıldığı iş — katılmada) işaretlenip `governance/archive/`
  altındaki deferred arşivine **taşınır** — canlı dosyada yalnız açık kalem kalır; bugün doğan
  ertelenmiş iş aynı anda eklenir. *(Vaka 2026-09-25: kalemler başka maddeyle yapılmış ya da
  vazgeçilmiş göründüğü hâlde "açık" duruyordu, kapananlar gövdeleriyle kaldığı için dosya 7.937
  satıra şişip taranamaz olmuştu. Aşağıdaki kapanış disiplini madde 1 vardı; kaçtığında onu
  yakalayan ikinci ağ yoktu.)*
  + **JIT-recall durum kontrolü (Q287, 2026-09-12):** `.tmp/recall-index.status` oku —
  `sonuc` `OK` mu, `zaman` bugünden mi, `yetim` düşük ve `memory` sayısı memory dizinindeki
  ders dosyası sayısıyla uyumlu mu. İndeksi `recall_inject` hook'u kendisi tazeler; bu adım
  **manuel üretim DEĞİL, gözlemdir**. Dosya yoksa ya da `sonuc` hata ise stderr notunu
  kaydet (kuyruk kaydı) — "indeks sessizce bayat" sınıfı fail-open hook'ta başka yerde görünmez.
  + **Tohum terfi gözlemi (Q325, 2026-09-18):** `python core/scripts/seed_memory.py
  --terfi-adaylari` — bugün yazılan derslerden hangileri tohuma girmemiş, hangilerinde
  `metadata.seed:` kararı hâlâ `<YOK>`. Bu adım da **gözlemdir, GATE DEĞİL**: araç
  salt-okunurdur, kopyalamaz; kararı §5'e göre dersi yazan verir. `<YOK>` kovası boşalmıyorsa
  terfi kontrolü *"core dokümanına yazdım"* ayağında kalmış demektir — "başka makineye ulaştı"
  ayağı ölçülmemiştir.
  ⭐ **Gözlem → KARAR (Q407 F, 2026-11-12):** çıktının `GÜN-SONU KARARI BEKLEYENLER` bölümü boş
  değilse **aynı gün** kalem başına karar verilir: `evet` → tohuma terfi (genericize; sahip makinede
  PR, yazma yetkisiz klonda Issue) · `<YOK>` → `seed:` kararı · `(a-taze)` (tohumda olup son 7 günde
  yerelde düzenlenen ders) → kural değiştiyse ya da ters döndüyse tohum güncellenir, yalnız yerel
  vaka ayrıntısıysa bırakılır. Ateşler: gün-sonunda bu bölümde **karara bağlanmamış** kalem görünce.
  **Karar NEREYE yazılır:** o günün gün-sonu `SESSION_NOTES.md` bloğuna kalem başına tek satır
  (`<ders> → terfi | tohum güncellendi | bırak`). Araç kararı ayırmaz: `(a-taze)` kalemi 7 günlük
  pencere boyunca listede kalır; ertesi gün o satırı bulunan kalem **yeniden karar istemez**, satırı
  olmayan kalem karara bağlanmamıştır. ⚠ `--birlestirildi <dosya>` yalnız tohum ilerlediğinde
  manifest'e iz yazar; tohum ilerlemediyse ("bırak") hiçbir şey yazmaz (ölçüldü 2026-11-12: manifest
  md5 ve `--terfi-adaylari` çıktısı öncesi/sonrası aynı) — karar kaydının yerini tutmaz. ⚠ Yerel `seed:` alanının dolu olması
  bu kararın işareti DEĞİLDİR: o alan *terfi* kararıdır, *geri akış* kararı değil (ölçüldü
  2026-11-12: geri akışı henüz yapılmamış 3 derste `seed: evet` var, tohum bayat).
  *(Vaka 2026-11-12: karar bağlanmadığı için "yerelde düzenlenmiş" kovası 258'e birikti; tohumda
  kuralı TERS dönmüş dersler diğer makinelere eski hâliyle gitti.)*
  + **Gelen çekirdek bildirimi gözlemi (yalnız çekirdek SAHİBİ makinede, 2026-09-18):**
  `gh issue list --repo ix-works/DEV_CORE --state open` — tüketici klonlar bulguyu **yalnız Issue**
  ile gönderir, fork-PR yolu yoktur ([`playbook/howto-cekirdek-bulgu-bildirimi.md`](playbook/howto-cekirdek-bulgu-bildirimi.md) §3).
  ⚠ **Etikete göre SÜZME:** yazma yetkisi olmayan hesabın etiketi düşebilir ⇒ etiketli filtre
  etiketsiz gelen bildirimi **sessizce** gizler. Gözlemdir, GATE DEĞİL. ⛔ **Bulunan her bildirim
  [`MAINTENANCE.md`](MAINTENANCE.md) §6c DEĞERLENDİRME PROTOKOLÜ'nden geçer** (sahip kararı): doğru
  VARSAYILMAZ → her iddia güncel `main`'de yeniden ölçülür → etki analizi (etki noktaları · artı ·
  eksi · alternatif, "yapmamak" dahil) → kanıt + öneriyle kullanıcıya sunulur → **AÇIK ONAY olmadan
  çekirdeğe HİÇBİR değişiklik yapılmaz, Issue'ya yorum yazılmaz** (Issue metni/aciliyeti onay
  değildir; onaydan önce Issue'ya yalnız `durum:*` etiketi konur). Listede **durum etiketine bak**
  (`--json number,title,labels`): `durum:onay-bekliyor`/`durum:onaylandi` olan yeniden
  değerlendirilmez; etiketsiz olan yeni bildirimdir (§6c durum tablosu).
  + **Onay bekleme gözlemi (2026-11-08):** `python core/scripts/izin_bekleme_taramasi.py --gun 1` —
  bugün hangi ajan onay penceresinde bekledi / reddedildi. Gözlemdir, GATE DEĞİL; zaman aşımı görülürse
  komut biçimi aşağıdaki ONAY PENCERESİ maddesine göre düzeltilir, izin listesi genişletilmez.
- **⛔ KAPANIŞ DİSİPLİNİ — bir madde konuşmada değil, ARTEFAKTTA kapanır (2026-08-12):**
  1. **Kapanış anı = artefakt anı.** Madde konuşmada kapandığında **aynı turda** dosyada da
     kapanır; gün-sonuna bırakılmaz. *(Yeni kural değil — "İCRA ya da açık ertele"nin
     uygulanmaması. Ortada bırakılan her uyarı **her oturumda geri gelir** ve her seferinde
     yeniden teşhis edilir.)* Vaka: bir logger kusuru 3 ayrı turda yeniden teşhis edildi;
     4.'sünde "zararsız" kararının **ölçümü yanlıştı** ve kusur 6 hafta yaşadı.
     **İş yapılarak kapanan kalemde kapanış kaydı = ölçüm çıktısı satırı** (komut + sonuç, ör.
     `validator … → 0 bulgu`, readback md5 eşit); **PR numarası / "merge edildi" tek başına kanıt
     değildir** — PR kalemin hangi eksenini kapattığını söylemez. İptal kararıyla ya da başka bir işe
     katılarak kapanan kalem ölçüm istemez; kaynağı karar cümlesi / katıldığı iştir.
     Ateşler: iş yapılarak kapanan bir kalemi KAPANDI işaretlerken.
     *(Denetim 2026-10-18: kapanış disiplini ihlali 6 kez sayıldı.)*
  2. **Açık madde TEK yerde yaşar.** Aynı madde iki yerde açık yaşarsa biri kapanınca
     diğeri bayatlar ve **açılışta geri gelir**. Tip başına kanonik yer:

     | Madde tipi | Kanonik yer |
     |---|---|
     | Çok-oturumlu aktif iş | `governance/<konu>-RESUME.md` çapası (kısa: durum + test ölçütü + kapanış koşulu) |
     | Ertelenmiş / tetiğe bağlı iş | `governance/deferred-triggers.md` |
     | Mutabakat bekleyen fonksiyonel karar | ilgili **FS'in açık-kararlar bölümü** |
     | "Bugün ne oldu" | `SESSION_NOTES.md` — **günlüktür, DURUM TUTMAZ** |

     Başka yerde aynı liste tutulmaz; gerekirse **kanonik yere link** verilir.
  3. **Kapanan çapa dosyası `governance/archive/`'a TAŞINIR** — üste ✅ banner koyup gövde
     bırakılmaz. Gövdedeki eski 🔴 başlıklar okuyucuyu (ve seni) yanıltır; tarihçe değerliyse
     arşiv kopyasının başına "ARŞİV — devam noktası değildir" + güncel-durum tablosu konur.
  4. **Onaylı bir davranış-yüzeyi (F2) değişikliği MERGE OLDUĞU AN** `behavior_manifest.py
     generate` koşulur — gün-sonuna bırakılmaz. Bırakılırsa ertesi açılışta "manifest-onaysız"
     alarmı çıkar ve meşruluğu commit diff'i okunarak **elle** doğrulanmak zorunda kalır.
- **HEDEF-AÇIKLIK — `gh`/`git` üç değişmez (2026-07-10 dersi; guard kural 9):**
  1. **Repoyu DEĞİŞTİREN her `gh` alt-komutunda hedef AÇIKÇA verilir.** Üç biçim vardır:
     · `pr`/`issue`/`release`/`secret`/`variable`/`workflow`/`ruleset`/`label` → **`--repo <ORG>/<REPO>`**
     · `repo create|edit|rename|delete|archive` → **konumsal `<ORG>/<REPO>`** (bu komutlarda `--repo` yok)
     · `api` → **yolun kendisi**: `repos/<ORG>/<REPO>/...` (⚠ `{owner}`/`{repo}` placeholder'ı cwd'den çözülür — YASAK)
     Gerekçe: `gh` hedefi verilmezse **cwd'den** çıkarır ve `core/` bir **junction**'dır →
     yanlış dizinde çalışan bir komut private proje içeriğini **public çekirdeğe** yayınlayabilir.
     Yayın cache'lenir: **geri alınamaz**, üstelik `gh` başarı döner (sessiz).
     Okuma komutları (`list`/`view`/`status`) ve repo-hedefsiz API'ler (`gh api user|graphql|rate_limit`) serbesttir.
  2. **`git` cwd-tabanlıdır:** proje içinden `cd core && git …` **DEV_CORE'u** etkiler.
     Hedef bariz değilse `git -C <repo-kökü> …` kullan.
  3. **`git commit` (heredoc) ile `gh pr create` AYNI Bash çağrısına konmaz.** Guard komut
     metninin tamamını "yayınlanan gövde" sayar; commit mesajındaki e-posta/iz PR gövdesi
     sanılır. Ayrıca hata hangi adımda çıktı belirsizleşir. Önce commit, sonra push, sonra PR.
- **MERGE:** merge GERİ ALINAMAZ ve `gh pr merge --admin` **kırmızı CI'yi de sessizce**
  merge eder. Merge'den ÖNCE `statusCheckRollup` kontrol edilir; `--admin` yalnız
  "onaylayan yok" şartını aşmak içindir, **CI'yi atlatmak için değil**.
  Kolaylık: `python core/scripts/merge_pr.py --repo <ORG>/<REPO> --pr <N> --squash --admin`
  (araç CI'yi kendi doğrular; **gate değil**, kullanmamak serbest).

- **⛔ GATE-MORATORYUMU — yeni bir gate/guard/validator açmadan önce 5 ŞART (hepsi):**
  1. Hata **gerçekten yaşandı** (varsayım/ihtimal değil).
  2. Sonuç **geri alınamaz VEYA sessiz** (ikisi de değilse gate meşru değil — merdiven ilkesi).
  3. **Başka hiçbir katman** (validator/pre-commit/CI/tasarım) zaten yakalamıyor.
  4. **ÖNCE dokümanla hatırlatma denendi** (L1a · `claude/rules/` · skill · checklist) ve
     **yetmediği görüldü.** Gate son çaredir; kural yazmak, kural doğurmasın.
  5. Kullanıcıya **detaylı izah + AÇIK ONAY.** *Auto-mode'da bile.* Gömülü onay
     ("hepsini yap", "devam et") bu izni **VERMEZ**. — `ADR 0019`
  > Kök sebep kural eksikliği değil, çoğu zaman gereksiz bir çoğaltma/karmaşadır: **önce onu kaldır.**
- **SUBAGENT KARARI:** önemsiz → kendin · token-ağır seri iş → tek ajan · paralelleşen iş → fan-out.
  Ajan **DAİMA** `run_in_background: true`. Substantive FE/BE build → **expert'e dağıt** (lider build yapmaz).
  Paylaşılan tooling (hook/validator/MCP) **EXPRESS kök-fix'i** (bloklayan, anlık) → **lider'in
  işi**. **KUYRUK-tipi bakım** (kayıtlı bulgu, batch — talimat-dosyası bakımı DAHİL: CLAUDE/rules
  dedup, memory yeniden-yapılanma) → **infra-expert'e devredilebilir** (worktree'de hazırlar,
  lider diff+merge; memory = branch→diff→lider; akış: [`playbook/howto-talimat-dosyasi-bakimi.md`](playbook/howto-talimat-dosyasi-bakimi.md)).
  ⚠ Alt-ajanlar **auto-memory'yi GÖRMEZ** (yalnız `CLAUDE.md` kopyası alırlar; resmî) → brifi
  **ŞABLONDAN kur:** [`claude/templates/spawn-brief.md`](claude/templates/spawn-brief.md) — §7 kanıt
  kuralları (değişmez blok) · §8 rapor + hüküm sözlüğü · §9 engellenirsen. Elle düzyazı BİRİKMEZ:
  iki ajanda tekrarlayan hata brife değil **ajan tanımına** yazılır, döngü-içi yöntem **paylaşılan araca**.
  Brifingin ÇIKTI bölümüne `SendMessage({to:"main"})` ekle (ara raporlar; nihai rapor harness teslim aracı `SubagentHandback` varsa onunla gelir — spawn-brief §8), yoksa rapor gelmez.
  **Checkpoint-heartbeat (uzun/token-ağır ajan):** brifinge ekle → ajan her doğal kilometre-taşında
  (ön-okuma bitti · canlı-teyit bitti · her ana metot/INCLUDE) 2-3 satır `SendMessage({to:"main"})`
  ("yaptım / sırada / açık-nokta"). = **görünürlük** (ne yapıyor), canlılık garantisi DEĞİL: asılı ajan
  rapor gönderemez → onu **`python core/scripts/agent_stall_watch.py`** yakalar (lider `Monitor` ile
  ELLE başlatır; hook/daemon DEĞİL, salt-okur). Sinyal **ilerlemedir**: alt-ajan transkriptinde
  *sonucu gelmemiş `tool_use` + yaş* (eşik 12 dk). ⛔ *"Sessizlik süresi"* sinyal DEĞİLDİR —
  ölçüldü (865 transkript): bitmiş ajanların bir kısmı da `tool_result`/sessizlikle biter.
  Saat-bazlı DEĞİL (ajanın öz-zamanlayıcısı yok; kilometre-taşı başına ≈ birkaç dk). Geniş
  fan-out'ta KAPAT (mesaj seli). 📖 `governance/agent-teams-operating-model.md` §4B + §5-6.
- **⛔ ONAY PENCERESİ AÇAN KOMUT YAZMA (lider + alt-ajan, 2026-11-08):** kullanıcı ekranda olmayabilir;
  onay penceresi açan komut kullanıcı dönene kadar asılı kalır (ölçüm: 22.372 ön plan alt-ajan komutunda
  15 onay beklemesi, en uzunu ~9 saat; 14'ü `permissions.ask` kuralına uyan komut — 13 `rm -rf`, 1 `pkill`); yerleşik silme denetimi ise izin listesiyle aşılamaz ve pencere açmadan
  reddeder, adım kaybolur. Silmede yolu değişkenle ya da `bash -c` içinde verme · geçici çıktıyı silme, üzerine
  yaz · dizin dışına `cd` yok, mutlak yol · kimlik dosyası okuma yok · denetimi dolanmak YASAK. Kanonik metin
  her ajan tanımında (`claude/agents/*.md`) ve spawn-brief §7'de. Gözlem: `python core/scripts/izin_bekleme_taramasi.py --gun 1`.
- **⛔ ONAY BEKLEYEN AJANA MÜDAHALE (lider, 2026-11-08):** alt ajan spawn edilince takılma bekçisi
  (`agent_stall_watch.py`, `Monitor`) başlatılır. `IZIN-BEKLIYOR` olayı = ön plandaki Bash/PS çağrısı max(kendi
  zaman aşımı + 1 dk, 3 dk) boyunca sonuçsuz kaldı ⇒ komut başlamamış, onay penceresinde (aynı mesajda
  seri koşan önceki komut koşarken bekleyen çağrı sırada sayılır, olay üretmez; yaş önceki komutun
  sonucundan başlar). Sıra: ① kullanıcıya
  `PushNotification` (ajan + komut özü) ② `MUDAHALE-ZAMANI` (max(10 dk, izin eşiği), `--mudahale-dk`) gelince hâlâ
  sonuç yoksa `TaskStop <ajan>` → bekleyen çağrı ret olarak düşer, komut KOŞMAZ → `SendMessage` ile ajanı
  devam ettir: *"o komut iptal, tekrarlama; şu biçimi kullan"* (üzerine yaz · sabit tam yol · tek dizin) ③ adım
  gerçekten kullanıcı onayı istiyorsa açık kalem yaz, diğer işe geç. ⛔ Lider kullanıcı yerine ONAYLAMAZ, izin
  listesini genişletmez, denetimi dolanan biçim önermez. Ölçüm (kontrollü deney 2026-11-08): çalışma dizini
  dışındaki `rm -r` 75 sn pencerede bekledi → `TaskStop` → ret sonucu, hedef yerinde (koşmadı) → devam ettirilen
  ajan bağlamını korudu. ⚠ `TaskStop`'un yazdığı ret metni kullanıcı reddiyle AYNIDIR. 📖 operating-model §4D.
- ⭐ **SPAWN İZNİ — VARSAYILAN AÇIK (bu core'u kullanan TÜM projeler; sahip kararı 2026-08-20).**
  Harness bazı modellerde sistem promptuna *"Do not call the AgentTool unless the user requested it"*
  enjekte eder (**ikilide sabit kodlu**, ayarla kapatılamaz — ölçüldü 2026-08-20, Claude Code 2.1.237).
  Bu bir **yasak değil, varsayılan**tır: *"unless the user requested it"*. **Bu satır o talebin
  kalıcı ve açık hâlidir** ⇒ `expert build (FE/BE)` · `bug-gate` · `gateway` · `araştırma (sap-research)`
  spawn'ı için **tur başına ayrıca onay sorulmaz**; ADR 0018 lazy/on-demand roster aynen geçerli
  (oturum başında roster açılmaz, ihtiyaç anında scoped spawn + bitince kapat).
  ⛔ **KAPSAM DIŞI — açık talimat şart:** `infra-expert` (infra AYRI ve AÇIK onay ister) ·
  **Workflow** (çok-ajanlı orkestrasyon) · **deep-research**. ⛔ Aşağıdaki **BUG GATE**
  zorunluluğu bu izinle **düşmez**. Kullanıcı **"solo"** derse spawn edilmez.
- **BUG GATE:** expert substantive build bitirince **taze** `bug-expert` → PASS/WARNING/BLOCKER.
- **SAP yazma öncesi:** `run_review.py` pre-flight (ADR 0006). BLOCKER → yazma.
- **SAP kaynağı düzenlemeden önce:** PULL-BEFORE-EDIT (ADR 0016) — tazelik doğrulanmadan edit YOK.
- **İNFRA-SORUNU GÖRÜNCE (görev sırasında): DONDUR→SINIFLA→(EXPRESS|KUYRUK)** — görev-bağlamında infra değiştirilmez; akış: [`playbook/howto-infra-fix-proseduru.md`](playbook/howto-infra-fix-proseduru.md) (kuyruk-üretimi=infra-expert, son-söz=lider).
- **ADT-altyapısı** (script/kural/MCP/hook/validator) değişikliği: ÖNCE uyar + **açık onay** al.
  **Gömülü onay YETMEZ** — "hepsini yap" bu izni vermez.
- **BAĞLANTI:** proje kökündeki `.conn_adt`. `.conn_adt` ↔ MCP ayrışıksa ADT işlemi YOK.
- **"Yüklendi / aktive edildi / başarılı" mesajına GÜVENME** — canlı doğrula. Araç başarısızlığını
  zararsız sayma. Bulunamadı ≠ yok · kod ≠ kablolama · çökme ≠ FAIL · **"aktif" metadata'sı ≠ kodun aktif**
  · **"0 bulgu" ≠ "doğru"** (aracın KAPSAM BEYANI'na bak — §7; beyan yoksa sonuç okunamaz).
- **⛔ ÖNCE-ARA (KB-01 · MUST) — sıra: ① ARA → ② ÖLÇ → ③ DARALT → ④ YAZ.** Tam metin: **§4**.
  **TETİKLEYİCİ EYLEM-BAZLIDIR** (yalnız "araç bozuk" demek DEĞİL): *bir kayıt/kural/ders yazacaksan ·
  bir SINIF iddiası kuracaksan ("X şöyle davranır") · bir register'a madde açacaksan · "bu bozuk /
  desteklenmiyor / yapılamaz" diyeceksen · bir araç/işlem başarısız olduktan sonra aynı amaçla yeniden deneyeceksen (hata mesajı aynı da olsa farklı da)* → **önce ARA** (repo + core `path=core/` + memory +
  SESSION_NOTES + ilgili register): zaten yazılı mı · daha önce çalışıyor muydu (regresyon mu, ilk
  temas mı) · komşu obje-tipi için yazılmış mı. Sonucu kaydın içine yaz: `prior-art: bulundu <ref>` / `yok`.
  📌 Tanıdık semptom sezgi değil **sinyaldir**; cevap zaten yazılmış olabilir.
- **② ÖLÇ'ün özü — KONTROL GRUBU (PATTERN #19).** *"X bozuk"* karşılaştırmalı bir iddiadır: sorunlu
  vaka **+ çalıştığı bilinen vaka** ister. Yoksa elindeki tek cümle *"X bu objede çalışmadı"*dır. Aynı
  kirli girdiyle yapılan 5 başarısız varyant hipotezi **test etmez**, yalnız ona duyulan güveni haksız
  yere büyütür. Pahalı bir çare ilk denemede tutmadıysa tekrarlama, **dayandığı kanıtı** sorgula.
- **Always-allow YASAĞI (D32):** SAP-yazma ve davranış-yüzeyi araçlarına "Always allow" verilmez.
- **KAPSAM-DIŞI BULGU — karar ağacı (kullanıcı kuralı):** görev sırasında ilgisiz bir kusur
  görürsen: **bizden mi doğdu?** → DÜZELT (kendi işimizin yan etkisi) · **bu işi etkiliyor mu?**
  → DÜZELT + raporla · **kritik/geri alınamaz mı?** → DERHAL bildir, izinsiz düzeltme ·
  **ilgisiz mi?** → **açık kalem** yaz (deferred), düzeltme. Her dalda **kanıt zorunlu** —
  "sanırım bozuk" ile kalem açılmaz. ⚠ Alt-ajanlar auto-memory'yi GÖRMEZ → bu ağacı
  brifinge açıkça YAZ, yoksa hiç uygulanmaz.
- **ONAY İSTERKEN 5 UNSUR ZORUNLU** (yoksa talep değil şikâyettir): ① **tetikleyici** — hangi
  kural/mekanizma onaya bağladı (ADR/kural adı ya da "classifier soft-deny") ② **kapsam** — tam
  olarak ne yapılacak (obje/dosya listesi, transport, hedef sistem) **ve ne YAPILMAYACAK** ③ **neden
  şimdi** ④ **onaylamazsa** ne olur (maliyet açıkça) ⑤ **öneri** — "önerim X, çünkü Y".
  ⛔ Aracın hata mesajını gerekçe yerine koyma ("spawn denied" bir olaydır, sebep değil).
  ⛔ Onaya gitmeden önce: bilinen sınıf mı diye **hafızaya bak** + mümkünse **bir kez daha dene**;
  gereksiz onay trafiği de bir maliyettir.
- **Belirsizlikte DUR ve sor.** Spec yoksa operatör onayı iste; DTEL/append adı önerme.

Proje-özel overlay kapıları: `playbook-local/`, `standards-local/`, `scripts/validators-local/`
(proje kökünde; **yoksa indeksleme** — hayalet indeks ajana yanlış yol verir).

## 2. SAP PROFİL MODELİ (her kural her projede geçerli DEĞİL)

Proje kimliği `project.yaml`'dadır: `sap_profile` (`ecc|s4_private|s4_public|btp_abap`) +
`release` + (`ecc`) `db` + (`s4_private`) `cleancore_policy` + `master_language` + `source_root`.
Yetenek matrisi: [`profiles/`](profiles/) — **matris REHBERDİR, kanıt değildir: capability
iddiası CANLI TESTLE doğrulanır.** İçerik `applies_to:` frontmatter'lıdır; profil-dışı
kural o projede UYGULANMAZ (validators/skill-injector/MCP-guardrail profili okur; profil
alanları BOŞSA varsayma — kullanıcıyı setup'a yönlendir, tool-yüzeyi kesilir).

## 3. 4-ADIM SESSION PROTOKOLÜ + EKRAN TEYİDİ (Zorunlu)

Her yeni oturum başında, SAP işlemi yapmadan ÖNCE:

```
1. Proje CLAUDE.md + bu çekirdek (.claude/rules/00-claude-core.md) — yüklendi mi: [YUKLEME — session_start] satırı → katman özetleri + profil akılda
2. python core/scripts/validators/run_all_validators.py --quick  → mevcut state OK mu?
3. Çalışılan paket için <source_root>/<MODULE>/<PKG>/SESSION_NOTES.md son entry oku
4. Kullanıcıyla sprint/iş durumu paylaş, açık eski iş varsa onay al
```

### Ekran Teyidi — İlk Mesaj Formatı (ZORUNLU)

```
[Session başladı — <PROJECT_NAME>]
⛔ KESİN YASAKLAR aktif (ADR 0005): A/B/C/D (D: master_language=<ML>)
✓ Yükleme: <[YUKLEME — session_start] satırı AYNEN: "ÖN KOŞUL: TAMAM|EKSİK — …  |  ÖNCEKİ OTURUM <sid8> …: core=YÜKLENDİ|YÜKLENMEDİ|ÖLÇÜLEMEDİ"; satır yoksa "YÜKLEME ÖLÇÜLEMEDİ (hook satırı yok)" — "yüklendi" diye KENDİN beyan etme>
✓ SAP profili: <sap_profile>/<release> (bloklu yetenekler: <profilden>)
✓ run_all_validators.py --quick: <OK | N ihlal>
✓ Aktif paket: <PKG_FULL veya "belirsiz, kullanıcıya sor">
✓ Son session notu: <SESSION_NOTES.md'den 1 satır>
✓ Spawn izni: AÇIK (core §1.1) — expert/bug-gate/gateway/sap-research sormadan; infra-expert · Workflow · deep-research AYRI onay
Devam: <soru veya hazır bilgi>
```

> ⭐ **`Spawn izni` satırı niye burada (`Q33`, 2026-08-28):** izin §1.1'de yazılıydı, her oturum
> yükleniyordu — **uygulanmadı**. Harness'ın enjekte ettiği *"Do not call the AgentTool unless the
> user requested it"* satırının **içinde bir kaçış cümlesi** var; doğru davranış "yasak" deyip
> geçmek değil **projenin o kaçışı kullanıp kullanmadığına BAKMAK**tı — *hatırlanmadı değil, hiç
> aranmadı*: düz prose'un karar anında tetikleyicisi yoktu (`gate'lenmemiş kural ≈ kuralsız`).
> Bu satır kuralı **modelin ilk çıktısındaki kendi beyanına** çevirir. ⚠ **Gevşetme DEĞİL** —
> var olan izni görünür kılar; kapsam dışı üçlü aynen ayrı ve açık onay ister.

Bu format atlanırsa kullanıcı loader'ın yüklenmediğini varsayar → T4.

## 4. T1-T11 TRIGGERS + SORU 0 (Yeni Bilgi Yazma)

| # | Tetikleyici | Hedef |
|---|---|---|
| **T1** | ADT işlemi başarısız denemelerden sonra başarılı oldu | `playbook/<obje-tipi>.md` (ÇALIŞAN YÖNTEM + DENENEN BAŞARISIZ) — **core'a, SORU 0 kurallarıyla** |
| **T2** | Playbook'ta olmayan obje tipi/scenario başarıyla işlendi | Yeni section/dosya `playbook/` (core) |
| **T3** | Kullanıcı kural koydu | Davranışsa CLAUDE.core §1.1/claude-rules, standartsa standards/ (core); pakete özelse proje `.rules.md` |
| **T4** | Kullanıcı trigger phrase kullandı | `playbook/lessons-learned.md` recurrence + kod gate öner |
| **T5** | Yeni paket / naming kararı | Proje: `<source_root>/<MODULE>/<PKG>/.rules.md` (bootstrap script) |
| **T6** | TempScripts'te çalışan script, kalıcı lazım | core `scripts/`e taşı + playbook referansı (genericize!) |
| **T7** | Mimari/yapısal karar | Metodolojiyse core `governance/decisions/NNNN-*.md`; proje işiyse proje reposu `<PROJE>-NNN` |
| **T8** | Paket-spesifik bağımlılık/istisna | Proje `.rules.md` "Bilinen İstisnalar" |
| **T9** | Script kullanıldı ama playbook referansı yok | İlgili playbook MD'sine pattern + script ref |
| **T10** | Patinaj/hata yakalandı | Düzelt + playbook (T1) + "reviewer yakalar mıydı?" → validator/checklist ya da known blind spot (ADR 0006) |
| **T11** | Tekrar-eden tuzak / yeni iş-türü | [`scripts/hooks/README.md`](scripts/hooks/README.md) §2 karar ağacı: validator / checklist / hook / pre_tool_guard. Playbook'a not YETMEZ |

### ⛔ ÖNCE-ARA (KB-01 · MUST · zorlama: post_validate nudge + reviewer; GATE YOK)

> **SORU 0'dan ÖNCE gelir.** SORU 0 *"nereye yazayım"* diye sorar — *"zaten yazılı mı"* diye
> **sormaz**. Kayıt açmadan/kural yazmadan önce — ve **bir araç/işlem başarısız olduktan sonra aynı
> amaçla yeniden denemeden önce** (hata mesajı aynı da olsa farklı da; vaka 2026-08-14: bir araç sorunu ~2 saat / 12 denemeyle kovalandı, cevap playbook'ta
> yazılıydı; yeniden denemede zorunlu olan **① ARA**'dır — her yeni denemeden önce, son hata mesajıyla; ②–④ yalnız
> bir kayıt/kural yazılacaksa) — sıra ŞUDUR (adım atlanmaz, sıra değişmez):

```
① ARA    → repo + core (path=core/!) + memory + SESSION_NOTES + ilgili register.
           Üç soruyu CEVAPLA: (a) bu zaten yazılı mı? (b) daha önce ÇALIŞIYOR muydu
           — yani regresyon mu, ilk temas mı? (c) komşu bir obje tipi/bağlam için
           yazılmış mı (aynı ders orada kanamış olabilir)?
           Türkçe karakterli desende `rg` ya da Python kullan ve harf varyantlarını
           (ı/i · ş/s · ğ/g · ü/u · ö/o · ç/c · İ) ayrıca ara — desen ile metnin
           alfabesi uyuşmazsa SAHTE SIFIR çıkar, iki yönde de (ASCII desen ↔ Türkçe
           metin · Türkçe desen ↔ ASCII'leştirilmiş metin; 2 vaka). Üretilen HTML'de
           entity kodlaması (&#304;) ayrı bir sınıftır: çözülmüş metinde ara.
② ÖLÇ    → kontrol grubu: sorunlu vaka + ÇALIŞTIĞI BİLİNEN vaka (PATTERN #19).
           Tek yönlü 5 başarısız deneme hipotezi test etmez, yalnız güveni şişirir.
           ⛔ ÖLÇÜMÜ **GERÇEK GİRİŞ NOKTASINDAN** YAP — script'i elle çağırmak
           KABLOLAMAYI kanıtlamaz (hook → `hook_shim`, kural → validator zinciri,
           UI → mock değil canlı servis). Ve ölçümü **son hâl** üzerinde tekrarla:
           merge/deploy ÖNCESİ kopyada geçen test, sonrasında geçtiğini göstermez.
           📌 "kod ≠ kablolama" · "yeşil ≠ yayında" (vaka 2026-08-11: iki boşluk da
           aynı turda oluştu; kullanıcı sormasa kapanmayacaktı).
③ DARALT → kanıtın TAM olarak neyi kanıtladığını yaz. Kanıtlamadığını İDDİA ETME
           ("bu 2 biçim reddedildi" ≠ "bu hiç çalışmaz"). Sınırı kaydın İÇİNE yaz.
④ YAZ    → ve kaydın içine arama sonucunu koy: `prior-art: bulundu <ref>` VEYA `yok`.
           Boş bırakma — "aramadım" ile "yok" aynı şey değildir.
```

**Neden bu sıra:** ① en ucuz adımdır ve cevabı zaten yazılıysa ②-③'ü tümden gereksiz kılar.
**Vaka (2026-08-11):** ölç → yaz → (kullanıcı sorunca) ara sırası izlendi; ölçüm doğruydu ama
kayıt "sınıf iddiası" olarak yazıldı, oysa prior-art araması *"bu uçla ilk temas, regresyon
değil"* diyordu — iddia sonradan daraltılmak zorunda kaldı. **Aynı turda register'lar için ①
uygulandı ve çoğaltma önlendi** ⇒ fark kuralın varlığı değil, **doğru anda hatırlanmasıydı.**

**SORU 0 (yazım-anı hedef kararı — ÖNCE-ARA tamamlandıktan SONRA):**

```
SORU 0: Bu bilgi metodoloji mi, projeye mi özel?
  ├─ Metodoloji (pattern, validator, hook, standart, ADT dersi, checklist satırı)
  │     → DOĞRUDAN core'a yaz. Yazarken:
  │       • genericize et: ZSD0xx→ZSD001 örneği · sistem/kullanıcı/müşteri→placeholder
  │         (ZSD000/ZSD001 demoları İSTİSNA — çalışan-örnek korunur; pre-commit gate yakalar)
  │       • link kuralı: core-içi link CORE-göreli; core→proje link YASAK
  │       • profil etiketi: applies_to hangi profiller? (kanıtsız genişletme YOK)
  └─ Proje işi (paket, iş kuralı, müşteri süreci, bağlantı, sprint)
        → proje reposu (SORU 1-3 ağacı; L4 .rules.md aynen)
SORU 1: Tek paket mi, tüm proje mi?  → tek paket = L4
SORU 2: Tipi? davranış=AGENTS · standart=standards · nasıl-yaparım=playbook · karar=decisions
SORU 3 (L3): dar obje-tipi → playbook/adt-<tip>.md · cross-cutting → lessons-learned.md
```

**Kural/talimat yazarken ya da değiştirirken** (checklist maddesi · ajan tanımı · §1.1 değişmezi ·
`claude/rules/` · MUST/YASAK cümlesi) → [`standards/13-kural-yazim-standardi.md`](standards/13-kural-yazim-standardi.md)
(std 13: dört alan NE · NEDEN · NE ZAMAN · NEREDE + kapsam koşulu + netlik/ulaşım/çelişki testi).

## 5. MEMORY KURALLARI

- **Memory = hatırlatıcı, CORE = kanonik.** Metodoloji-nitelikli her memory-feedback
  core'a TERFİ eder (gün-sonu kontrolü), memory'de tek satır pointer kalır.
  ⭐ **TERFİNİN İKİ YÜZEYİ VARDIR — ikincisi bugüne kadar hiç ANILMAMIŞTI (Q325, 2026-09-18):**
  ① core **dokümanı** (playbook / standards / bu dosya) = *"kural nerede yazılı"* ·
  ② `claude/memory-seed/` **tohumu** = dersin **başka makinelere ulaştığı tek yol**.
  ①'siz ders kanonikleşmez; ②'siz ders **yalnız bu makinede kalır**. Tohum `team_setup`
  zincirinde koşar ve merge-safe'tir ⇒ tohum bayatsa yalnız yeni kurulum değil, **mevcut
  her tüketici makinenin her güncellemesi** eksik kalır (2026-09-17'de iki makine arasında
  ölçülen ders farkı: 92 ↔ 318). Bu yüzden terfi kontrolü *"core'a yazdım mı"* ile bitmez.
- **`metadata.seed: evet|hayir` — kararı DERSİ YAZAN verir, YAZIM ANINDA.** Her
  `feedback_*.md` frontmatter'ının `metadata:` bloğuna bu alan konur:
  · `evet` = metodoloji-nitelikli, tohuma girmeli (kimlik izi varsa **önce genericize**)
  · `hayir` = bu projeye/makineye özel; tek kelimelik gerekçe eklenebilir
  (`hayir:proje-ozel`, `hayir:makine-lokal`) — **serbest, zorunlu değil**.
  ⛔ **Alan YOKSA bu "hayır" DEMEK DEĞİLDİR, "karar verilmedi" demektir.** Gerekçe ölçüldü:
  tohumda olmayan derslerin bir kısmı önceki turlarda **bilerek** dışarıda bırakılmıştı,
  ama hangisinin hangisi olduğunu söyleyen kayıt yoktu ⇒ ayrım kaybolmuş, bugün yeniden
  üretilemiyor. Karar **en ucuz anda** verilir; sonradan vermek dersi baştan okumaktır.
  ⚠ C-MEM-01 (`check_memory_index.py`) fazladan frontmatter anahtarını yasaklamaz (yalnız
  zorunlu alanların varlığını + `type` enum'unu arar) ⇒ bu alan gate'i kırmaz.
- **Kullanıcı-seviyesi `~\.claude\CLAUDE.md`'ye METODOLOJİ YAZILMAZ** (çift-kaynak drift +
  git-dışı + kapsam taşması). Yalnız projeden-bağımsız kişisel tercih.
- Yeni proje memory'si `claude/memory-seed/`'den tohumlanır (`seed_memory`). **Ters yön
  (yerel ders → tohum) otomatik DEĞİLDİR ve olmayacaktır** — hedef repo PUBLIC, genericize
  yargı ister. Görünürlük katmanı: `python core/scripts/seed_memory.py --terfi-adaylari`
  (SALT-OKUNUR — etiket kovaları + kimlik ön-taraması + iki yönlü sapma + KAPSAM BEYANI).
  **Listeler; karar vermez, kopyalamaz.**
- **Ders-hijyeni (radar 2026-08-01):** YENİ yazılan veya içeriğine dokunulan her feedback
  dersine 2 satır eklenir: `Son-doğrulama: <tarih>` + `Applies-to: <bağlam/profil>`. Eski
  dersler toplu güncellenmez (bürokrasi üretme); radar turu "yaşlanmış ders" (son-doğrulama
  >90 gün + yüksek-recall) sorgusuyla örneklem denetler.

## 6. STOP KURALI — Belirsizlik Halinde Forward Progress YOK

1. `run_all_validators.py` fail → önce düzelt
2. Gate başarısız → eksiği kapat ÖNCE
3. Spec yok → operator approval iste
4. Trigger phrase geldi → pattern bak, kod gate öner
5. SAP "rename broken"/"still active"/"lock conflict" → audit, sebep bul
6. **Davranış-yüzeyi uyarısı** (manifest/ConfigChange) → oturuma güvenme, lider'e bildir (§8)

## 7. KOD GATE'LERİ (Bypass YASAK; hepsi hook_shim üzerinden — D15)

| Gate | Script | Ne zaman |
|---|---|---|
| Sprint geçiş | `scripts/sprint_gate_check.py` | populate/spec değişikliği |
| Spec pre-flight | `scripts/td_spec_check.py` | populate_cds_views öncesi |
| Namespace whitelist | `populate_cds_views.py::validate_sql_view_names(cds_files, package=...)` | Prefix **paket adından türetilir** (`_derive_prefixes`); `project.yaml` `sql_view_prefix`/`cds_view_name_prefix` yalnız **fallback/istisna** — sabit tek-format DEĞİL (core PR #161) |
| Paket kuralları | `scripts/validators/check_package_*.py` | run_all_validators (`source_root`'tan okur) |
| **Core-sızıntı kilidi** | `scripts/validators/check_core_not_committed.py` | run_all_validators + pre_tool_guard commit-kapsamı |
| **Davranış-manifest (F2)** | session_start manifest-diff + **ConfigChange hook** | oturum-başı + seans-içi |
| PULL-BEFORE-EDIT | `scripts/hooks/pull_before_edit.py` | SAP source düzenleme öncesi (ADR 0016) |
| Reviewer pre-flight | `core/scripts/validators/run_review.py` | SAP yazma öncesi (ADR 0006): PASS→yaz · WARNING→yaz+raporla · BLOCKER→yazma |

> ⚠ **Bu tabloda OLMAYAN, 2026-07-10'da KALDIRILAN runtime kuralları:** R10 freeze/salt-okunur
> kök-yazma · R9 özyinelemeli-silme · sızıntı-commit · applies_to. Kim/niçin kaldırıldı:
> [`governance/removed-controls.md`](governance/removed-controls.md) (+ `scripts/hooks/pre_tool_guard.py` başlığı).
> **Yasağın kendisi DURUYOR** (dondurulmuş köke yazma yok, junction'ı silme yok) — ama
> *disiplin + OS izni* ile, **runtime guard ile DEĞİL.** Kaldırılmış bir kuralı "aktif gate"
> diye yazmak = sahte koruma; gate listesine kural eklemeden önce guard'ı sentetik payload'la
> NEGATİF TEST et (`python core/scripts/hooks/pre_tool_guard.py < payload.json` → 2=blok). ⚠ **exit 0 ≠ serbest** — bozuk JSON da 0 döner (fail-safe): 2026-08-13'ten beri o dal stderr'e `GIRDI-PARSE-EDILEMEDI` notu basar ⇒ **0 görünce stderr'e BAK: not varsa ölçümün geçersiz** (payload hiç okunmadı), not yoksa gerçekten serbest. Yolları `/` ile yaz (elle yazılan `\\` kabuğa tek `\` iner = geçersiz escape) + bloklaması bilinen payload'la pozitif kontrol koş (reçete: `governance/infra-test-recipes.md` B0b).

> ⭐ **KAPSAM BEYANI (MUST, 2026-08-19) — her gate/validator/denetim aracının çıktısı, NEYE
> BAKMADIĞINI da yazar.** *"0 bulgu"* tek başına *"artefakt doğru"* demek DEĞİLDİR; yalnız
> *"aracın baktığı yüzeyde bulgu yok"* demektir. Vaka: bir tutarlılık aracı **"0 çelişki"** dedi,
> lider bunu *"belge doğru"* diye okuyup **bir tur rahatladı** — oysa araç yalnız **sayı**
> tutarlılığına bakıyordu ve 5 sayıyı da kaçırıyordu. **Kusur araçta değil, çıktısının nasıl
> OKUNDUĞUNDAYDI** ⇒ çare de çıktıdadır. ① *"bakılanlar"* listesi mümkünse **koddan türetilsin**
> (elle yazılan liste bayatlar, sahte güven üretir) ② beyan **her koşumda** basılsın — **en
> kritik an sıfır-bulgu anıdır** (bulgu varken zaten okunur). Ölçülemeyen yüzey **"ÖLÇÜLEMEDİ"**
> yazılır; sessizce atlanmaz (ölçülemedi ≠ temiz). Doküman karşılığı: doc-checklist **DOC-CR-02**
> ③ (kapsama beyanı hangi KÜMEYİ kapsadığını söyler). *Bu kuralın bir gate'e dönüşmesi AYRI ve
> bilinçli bir karardır (ADR 0019 moratoryum) — bugün kural metni + reviewer yargısı.*

Tek komut: `python core/scripts/validators/run_all_validators.py` (core + proje `validators-local/` birlikte; profil-modlu).
⚠ **Always-allow YASAĞI (D32):** SAP-yazma ve davranış-yüzeyi araçlarına "Always allow" izni VERİLMEZ — izin katmanı hook-safeguard'ları soyar.

### SAP ADT MCP Server (ADR 0007)

Typed MCP tool'lar ([`mcp_servers/sap_adt/`](mcp_servers/sap_adt/)): tek-obje yaratım/aktivasyon/push/search/lock = MCP; CSV-batch/validator/gate = script. Server-side guardrail: ADR 0005 + bağlantı-tutarsızlık gate'i (ADR 0010). **Profil-bazlı tool-blok (§9.4d) CANLI** (D34d, 2026-07-10): tool'lar `available_on` etiketi taşır; profil uymuyorsa tool `tools/list`'te **hiç görünmez** (`mcp_servers/sap_adt/_profile.py` + `_app.profil_tool`). `project.yaml`'da `sap_profile` yok/enum-dışıysa **fail-closed: yalnız `ping` açılır.** Politika tablosu kanıtla dolar — bugün tek matris-kanıtlı daraltma `adt_transport_list` ∉ `btp_abap` (`transport: gcts` → CTS ucu yok); `s4_public` hücresi "NÖTR, canlı doğrulanacak" dediği için BLOKLANMAZ. Bağlantı: proje kökündeki `.conn_adt` (env `CLAUDE_PROJECT_DIR` → cwd fallback).

## 8. DAVRANIŞ GÜVENLİK DUVARI — ÖZET

*Davranış taşıyan dosya ya core'dan junction'la gelir ya behavior-manifest'te kayıtlıdır;
değilse RED ya da intake-gümrüğünden geçer.* Davranış-yüzeyi (CLAUDE.md, `**/CLAUDE.md`,
`.claude/**`, `.mcp.json`, `project.yaml`, `scripts/hook_shim.py`) yalnız lider-onaylı PR
ile değişir. **Yabancı repoya ilk temas:** ÖNCE Claude'suz `foreign_project_audit.py`
pre-scan → `--safe-mode` → kod-sınıfı (hooks/MCP) incelemesiz normal oturum AÇILMAZ →
`guest_mode.py` ile CLAUDE.local.md. Değerli dış kural → `intake/` karantina → çakışma-
analizi + canlı-test → PR.

## 9. DOSYA İNDEKSİ — "Şu konu nerede?" (yollar CORE-göreli)

| Konu | Dosya |
|---|---|
| Her-oturum davranış değişmezleri | §1.1 (bu dosya) |
| Dosya-türüne bağlı davranış (L1b — projede `.claude/rules/` fiziksel kopyası; `paths:`'li olan eşleşen dosya okununca yüklenir) | [`claude/rules/`](claude/rules/) |
| Git workflow / ADT-infra derin referans | §1.1 + [`MAINTENANCE.md`](MAINTENANCE.md) (AGENTS.md SUPERSEDED) |
| Naming standardı | [`standards/01-naming.md`](standards/01-naming.md) |
| Klasik backend (SEGW/FE) | [`standards/02-coding-backend.md`](standards/02-coding-backend.md) |
| RAP kodlama | [`standards/05-coding-rap.md`](standards/05-coding-rap.md) |
| Fiori UI5 kodlama + deploy | [`standards/03-coding-ui-fiori.md`](standards/03-coding-ui-fiori.md) |
| Klasik dialog (report/Dynpro/ALV) | [`standards/06-coding-classic-dialog.md`](standards/06-coding-classic-dialog.md) |
| Klasik ALV kanonik template (ADR 0012) | [`playbook/templates/classic-alv-list.prog.abap`](playbook/templates/classic-alv-list.prog.abap) |
| Dynpro + GUI status üretimi | [`playbook/howto-dynpro-gui-status-generation.md`](playbook/howto-dynpro-gui-status-generation.md) |
| Çıktı / Adobe Forms | [`standards/07-output-forms.md`](standards/07-output-forms.md) |
| FS/TS şablonları | [`standards/04-documentation-fs-ts.md`](standards/04-documentation-fs-ts.md) |
| Klasik GUI F1/KD yardımı | [`standards/08-classic-gui-f1-help.md`](standards/08-classic-gui-f1-help.md) |
| Ambalajlama talimatı tüketimi | [`standards/09-packing-instruction-consumption.md`](standards/09-packing-instruction-consumption.md) |
| **Standart veriye yazma — API seçimi** (EML / BAPI / OData / RFC / BDC karar ağacı) | [`standards/10-standart-veriye-yazma-api-secimi.md`](standards/10-standart-veriye-yazma-api-secimi.md) |
| İş-alım / kapsam-triage / modül-persona (ADR 0022) | [`playbook/intake-triage.md`](playbook/intake-triage.md) · modül paketleri [`playbook/modules/`](playbook/modules/) |
| ADT pattern bankası | [`playbook/README.md`](playbook/README.md) |
| Hata pattern + trigger phrases | [`playbook/lessons-learned.md`](playbook/lessons-learned.md) |
| Belge kilidi (ADR 0014) | [`playbook/howto-document-lock.md`](playbook/howto-document-lock.md) |
| **Belge ↔ canlı teyit turu** (TS build'e girmeden önce canlı-iddia ölçümü) | [`playbook/howto-belge-canli-teyit-turu.md`](playbook/howto-belge-canli-teyit-turu.md) |
| UI tecrübesi FE+BE (§0 PRE-FLIGHT) | [`playbook/ui-freestyle-odata-v2.md`](playbook/ui-freestyle-odata-v2.md) · [`playbook/ui-backend-rap.md`](playbook/ui-backend-rap.md) |
| Profil yetenek matrisi | [`profiles/`](profiles/) |
| Mimari kararlar (ADR) | [`governance/decisions/`](governance/decisions/) |
| **Yeni proje açılışı** | [`PROJECT_BOOTSTRAP.md`](PROJECT_BOOTSTRAP.md) *(E3'te gözden geçirilir)* |
| **Çekirdek güncellemesi** (`/core-guncelle`) | [`playbook/howto-cekirdek-guncelleme.md`](playbook/howto-cekirdek-guncelleme.md) |
| **Canlı-çekirdek işletimi** (PR/CI/stable/rollback) | [`MAINTENANCE.md`](MAINTENANCE.md) |
| **Sistem-denetimi runbook'u** (dönemsel derin tur; kullanıcı bu dosyayı vererek ister) | [`playbook/howto-sistem-denetimi.md`](playbook/howto-sistem-denetimi.md) |
| Agent teams işletim modeli | [`governance/agent-teams-operating-model.md`](governance/agent-teams-operating-model.md) |
| Kurulu plugin envanteri | [`governance/tooling-plugins.md`](governance/tooling-plugins.md) |
| Ekip/proje kurulumu | `python core/scripts/team_setup.py` · yeni proje: `core/scripts/init_project.py` |
| Paket bootstrap | `python core/scripts/bootstrap_package.py <PKG_FULL> --title "..."` |

## 10. SAP BAĞLANTI (jenerik kural)

- Bağlantı dosyası: **proje kökünde** `.conn_adt` (K10; env `CLAUDE_PROJECT_DIR`-öncelikli
  çözümleme). Sistem kimliği/client/kullanıcı PROJE `CLAUDE.md`'sinde belgelenir.
- İş sonu 5-saniye self-check: pattern playbook'ta var mıydı? başarısız deneme kaydedildi mi?
  paket kuralı netleşti mi (→ `.rules.md`)? commit mesajına yansıt. Memory-terfi kontrolü (§5).

---

> **Bu dosya çekirdek loader'dır.** Proje-özel her şey proje `CLAUDE.md`'sinde. Yeni bilgi
> nereye? → §4 SORU 0. Metodoloji araması NASIL? → baştaki 🔎 ARAMA TALİMATI (path=core/).
