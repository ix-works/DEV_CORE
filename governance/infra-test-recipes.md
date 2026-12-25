# İNFRA TEST-REÇETELERİ — bileşen-başına "dokunmadan önce/sonra koş" adımları

> **Kaynak:** infra-expert arkeoloji-seansı 2026-08-01 (mevcut test-varlıklarından derlendi;
> `[✓]` = o seansta bizzat koşulup doğrulandı). **Kullanım:** infra-expert **F0/F3** bu dosyanın
> ilgili bölümünü okur ve reçeteyi koşar; lider kapanışta bağımsız tekrarlar. Eksik senaryolar
> `governance/infra-findings.md`'de [ÖNERİ] olarak kayıtlı — varmış gibi gösterilmez.

## B0 — ORTAK TABAN (her bileşen için, atlanmaz)
```bash
python scripts/validators/run_all_validators.py     # CORE modu (CI ile aynı)
python -m compileall -q scripts mcp_servers
python scripts/git-hooks/core_precommit.py --all
python tests/run_fixture_tests.py --degisen <dosyalar>   # SEÇİLİ korpus (yerel); TAM korpusu CI koşar — sayaca değil SATIRLARA bak
python scripts/inspector.py --self-test             # canary    [✓]
```
- ⚠ **`--all` INDEX'i tarar, çalışma ağacını DEĞİL** (`git ls-files` + `git show :<yol>`) →
  **önce `git add`.** Untracked dosya ve unstaged değişiklik hiç görülmez: gate exit 0 der,
  taradığı şey senin yazdığın içerik değildir = **sahte-yeşil.** (Ölçüldü 2026-08-13, 4 vektör:
  untracked→0 · tracked-ama-unstaged→0 · her ikisi `git add` sonrası→1.)
- ⚠ **`--all` CWD-BAĞIMLIDIR — CORE KÖKÜNDEN koş.** Proje kökünden çağrılırsa (junction'lı
  kurulumda tipik: `python core/scripts/git-hooks/core_precommit.py --all`) taradığı ağaç
  **projedir**; projedeki meşru Z-obje adları GENERICIZE-LEAK sanılır ve gate **on binlerce
  sahte ihlalle** exit 1 verir. Bu bir core kusuru DEĞİL, yanlış giriş noktasıdır — ama
  "core bozuk" diye okunur. (Ölçüldü 2026-08-13: proje kökünden `--all` → 25.960 ihlal ·
  core kökünden aynı komut, aynı an → **exit 0**. Ayırt edici: ihlal satırları core'da **var
  olmayan** dosya yollarını gösteriyordu.) Staged-mod (`--all`siz) cwd'den etkilenmez.
- **Verim:** tam korpus **yerelde koşulmaz — CI koşar** (`core-ci.yml`, derin klon; kanonik iş bölümü `playbook/howto-infra-fix-proseduru.md` B0 tablosu). Ara adımlarda yalnız dokunduğun fixture/batarya; geniş dokunuşta `--degisen`. CI kırmızı dönerse yerel tam koşum teşhis için meşrudur.
- ⭐ **BÖLÜM 4 — KİP KOŞABİLİRLİĞİ (2026-08-29, kayıt Q210):** TAM süit artık her kipli
  koşucunun **İLK** mutasyon kipini de koşar ve yalnız **"çöktü mü / kipi reddetti mi /
  kurulamadan durdu mu"** sorusunu sorar. Kapsam DAR ve bilinçlidir:
  · **koşucu-başına 1 kip** — tüm 108 kip **+378,5 sn** (süit 283→662 sn, >10 dk tavanı);
    ilk-kip **+78,2 sn** (283→~361 sn). Bugün bulunan 3 çöken kip **2 koşucudan** geliyordu
    ve ikisi de bu daraltmayla yakalanır (kurulum/çağrı kusuru koşucu-başınadır).
  · **ölçüt "düşmeli" DEĞİL** — kimi kip ortama duyarlıdır (ölçüldü: `atc_p1_sonuc
    --mutasyon-stdin`, `PYTHONUTF8` set edilmiş kabukta 22/22, edilmemişte 21/22) ⇒
    "düşmeli" ölçütü süiti operatörün ortamına bağlardı. Korpus GÜCÜ `run_battery`nin işidir.
  · Yeni bir KURAL getirmez (gate değil, kapsam satırı); `--degisen` seçim modunda ATLANIR.
  ⭐⭐ **BÖLÜM 4'ÜN İLK BULGUSU CI ORTAMIYDI — "kip CI'da HİÇ koşmamıştı" sınıfı
  (2026-08-29 ileri-fix, PR #181 kırmızısı, run 33265820879):** yerel süit **208/208 yeşil**
  iken CI BÖLÜM 4'te **28/34** verdi. Düşen 6 koşucunun tamamı `KURULAMADI(rc=2)` idi ve
  kök **ürün kodunda değil ORTAMDA**ydı: `actions/checkout@v5` parametresiz = **sığ klon**
  (`fetch-depth 1`) ⇒ mutasyon tabanını **pinli SHA**'dan alan koşucular (`git show
  <sha>:<yol>`) blob'u bulamıyordu. Yani kip korpusunun **%17,6'sı (6/34) CI'da hiç
  koşmamıştı**; BÖLÜM 4 olmasa bu görünmezdi. Çözüm: `core-ci.yml` → `fetch-depth: 0`
  (maliyet size-pack **6,93 MiB / 233 commit**; emsal `project-guard.yml`). Sonra derin
  ağaçta **34/34**.
  🔁 **CI İKİZİNİ YERELDE KUR (bu sınıfta İLK komut, tahmin etme):**
  `git clone --depth 1 --branch <dal> file:///<repo-yolu> <tmp>` → doğrula:
  `git -C <tmp> rev-list --count HEAD` = **1** ve `git -C <tmp> cat-file -e <pinli-sha>`
  = **hata**. Sonra `env -u PYTHONUTF8` ile koş. Bu ikiz PR #181 kırmızısını **birebir**
  (28/34, aynı 6 koşucu) yeniden üretti.
  ⛔ **BOŞ SEBEP = AYRI BİR KUSUR, ORTAM DEĞİL:** o 6 FAIL'in **2'si** hiçbir sebep
  yazmıyordu. Kök: `yukle()` `sap_client` import-anı için `sys.stdout/stderr`'i BytesIO ile
  sarmalar, `git_show()` o pencerenin İÇİNDEN çağrılır ⇒ `print()` ile basılan teşhis
  **atılan tampona** gider (`sys.exit(2)` sonrası dışarıya 0 bayt). Ev deseni: teşhis akışı
  swap'tan ÖNCE `_GERCEK_ERR = sys.stderr` diye yakalanır, `print(..., file=_GERCEK_ERR)`.
  **F1 kapsamı ölçüldü:** swap YAPAN 10 koşucudan `exit 2/3` ile de duran **3'ü** riskli;
  `run_battery` fixture'ının exit'leri swap penceresi DIŞINDA ⇒ etkilenen **tam 2 koşucu**.
  ⚠ **Mutasyon çapası "boş değil" OLAMAZ:** süit tarafına eklenen yer-tutucu
  (`<KOŞUCU HİÇ ÇIKTI ÜRETMEDİ …>`) koşucu katmanının mutasyonunu MASKELER. Çapa
  **gerçek metin** olmalı (`git show <sha>:… → fatal`). Negatif kontrol git'siz/ortamsız
  koşar: `--mutasyon --ref 0000000deadbeef` → sebep **218/217 karakter**, exit 2;
  `file=_GERCEK_ERR` sökülürse aynı komut **0 karakter**.

### B0-SEÇİM — `--degisen` (ara adımlar; 2026-08-13)
> Ölçüldü (2026-08-13 — ⚠ BAYAT: korpus büyüdü; 2026-10-18'de 30 birimlik SEÇİM 368 vektör / ≥20 dk sürdü, 20+ birimde yerel koşma kuralı: `playbook/howto-infra-fix-proseduru.md` B0 notları): TAM koşum **169,7 sn / 113 vektör**. Tek-validator değişikliği için seçili
> koşum **0,4 sn**; `claude_overlay` **4,6 sn**; `pre_tool_guard` **32,4 sn** (55-payload
> korpusu dâhil). Kimin-ne-zaman koştuğu: `playbook/howto-infra-fix-proseduru.md` ADIM-3 B0.
```bash
python tests/run_fixture_tests.py --degisen <dosya> [<dosya> ...] --listele   # kuru koşum
python tests/run_fixture_tests.py --degisen scripts/hooks/pre_tool_guard.py   # seçili koşum
python tests/run_fixture_tests.py                                            # TAM (lider/CI)
```
- Harita = `tests/run_fixture_tests.py::HARITA` (**açık sabit**; docstring'lerden üretilmez).
  Yeni fixture yazınca satır ekle — eklemezsen TAM koşum `HARİTA-TAMLIK/kapsam` FAIL verir.
- **FAIL-CLOSED negatif-testi** (fail-open'a kaymadığını böyle ölçersin):
  ```bash
  python tests/run_fixture_tests.py --degisen scripts/hic_yok.py --listele
  # beklenen: "bilinmeyen dosya … → TAM süite" + "⇒ KARAR: TAM süite koşulacak (fail-closed)"
  python tests/run_fixture_tests.py --degisen --listele        # boş liste → aynı karar
  ```
  ⚠ `exit 0` burada da tek başına kanıt değildir — **KARAR satırını oku** (seçili koşum
  sonunda `⚠ SEÇİLİ KOŞUM … TAM SÜİTE SONUCU DEĞİLDİR` yazar; o satır varken "süite yeşil"
  denmez).
- Korpus: `python tests/fixtures/b0_secim/run.py` → **24/24** (2026-10-03 K2: F4b eklendi · 2026-12-05 Q413:
  F3b + K1 · 2026-12-05 Q414: K2). Beş mutasyon (hepsi koşulur, biri diğerini kapsamaz; Q414:
  `--mutasyon-kip-sonucsuz` — `kip_kosabilirligi` OLDURULDU/SONUCSUZ'u "koşabildi" sayar → yalnız K2 düşer):
  · `--mutasyon-failopen` (bilinmeyen dosya → sessiz daraltma) → **19/22**; düşen: N1 · N1b · N5.
  · `--mutasyon-tamlik` (harita-tamlık kontrolü sökülü) → **20/22**; düşen: N2 · N3.
  · `--mutasyon-tam-birimsiz` (TAM satırı açık birimleri basmaz) → **21/22**; düşen: F3b.
  · `--mutasyon-kip-zaman` (`kip_kosabilirligi` ZAMAN-ASIMI'yı "koşabildi" sayar; kaynak metninden
    mutant modül, çapa tutmazsa exit 3) → **21/22**; düşen: K1.
  **FP çapaları beş mutasyonda da AYAKTA** (P1-P5 · N6 açık-boş bildirim · F1 argümansız
  davranış · F2 sahte-alarm yok · F4/F4b doküman dalı) ⇒ seçim aşırı-sıkılaşmadı. *(Mutasyon `git show <sha>` ile DEĞİL,
  fixture içi enjeksiyonla yapılır: kod taban SHA'da hiç yoktu — hedef geçmiş bir commit değil,
  reddedilen tasarım kararı.)*

### B0-BATARYA — `run_battery.py` (ara adımların TEK komutu; 2026-08-29)
> **Ölçüldü (30 günlük ajan-transkript denetimi):** bir infra koşusunda batarya
> (taban koşumu · her mutasyon kipi · kardeş fixture · `core_precommit --all`) medyan
> **8 kez** tekrarlanıyor ve her batarya **4-6 ayrı kabuk turu** yiyordu. `run_battery`
> bunu **tek tura** indirir; ham çıktı `.tmp/battery/`e yazılır, ekrana ≤25 satır özet çıkar.
```bash
python tests/run_battery.py <fixture-adi>                       # taban + TÜM mutasyon kipleri
python tests/run_battery.py <fixture> --kardes <ad> [<ad> …]    # + komşu regresyon (yalnız TABAN)
python tests/run_battery.py <fixture> --kardes <ad> --kardes-tam # kardeşin kipleri de koşsun
python tests/run_battery.py <fixture> --precommit                # + core_precommit --all
python tests/run_battery.py <fixture> --liste                    # yalnız keşif (hiçbir şey koşulmaz)
python tests/run_battery.py <fixture> --seri                     # kip paralelliğini kapat (geri dönüş)
```
⛔ **Batarya tam süitin yerine GEÇMEZ ve F3'ü GEVŞETMEZ:** üç-bağlam şartı (bilinen-bozuk→FAIL ·
bilinen-temiz→PASS · görev-DIŞI üçüncü bağlam) aynen durur — batarya onları *koşan* araçtır,
*azaltan* değil. **Tam süit (`run_fixture_tests.py`) yerelde KOŞULMAZ — CI koşar** (KOD DONDU →
lider draft PR; iş bölümü `playbook/howto-infra-fix-proseduru.md` B0 tablosu; yerel koşum yalnız
CI kırmızıyken teşhis için).

#### B0-KADANS — hangi birim, hangi kip, ne zaman (kanonik ev; Q413, 2026-12-05)
Ajan tanımı (`claude/agents/infra-expert.md` TEST KADANSI + ÖZ-KAPI 4) ve
`playbook/howto-infra-fix-proseduru.md` B0 bu bloğa **atıf** yapar; kural yalnız burada tam yazılır.
**NE ZAMAN ateşler:** infra worktree'sinde bir Edit paketini bitirdiğinde (paket = bir sonraki
koşudan önce yapmayı planladığın düzenlemelerin tamamı) ve KOD DONDU'dan önce.
1. **Sıra:** batarya Edit paketi **BİTİNCE** başlar; koşu sürerken Edit yapılmaz. *(Q413 vakası:
   batarya paket bitmeden başlatıldı; koşu ortasında değişen dosya sonucu bayatlattı ve tümü yeniden
   koşuldu.)* Koşu sürerken bir dosya yine de değişirse (lider, paralel iş) yalnız **o dosyanın**
   birimleri (`--degisen <o dosya> --listele`) yeniden koşulur — tamamı değil.
2. **Birimler MEKANİK seçilir, yargıyla değil:** `python <worktree>/tests/run_fixture_tests.py
   --degisen <pakette değişen TÜM dosyalar, MUTLAK yol> --listele`. Göreli yol `repo DIŞI/çözülemeyen
   yol → TAM` satırına düşer (ölçüldü 2026-12-05) — mutlak ver. **Doküman da girer:** mutasyon
   çapası dokümanda yaşayabilir ⇒ yalnız-doküman paketi bataryadan muaf DEĞİLDİR. Birimler çıktının
   dosya başına satırlarından (`· <dosya> → O:<ad>, …`) okunur; `bilinmeyen dosya … → TAM` satırı
   alan dosya için yerel batarya gerekmez (haritada ona bağlı fixture yok; CI tam süiti koşar) —
   fail-closed `⇒ KARAR: TAM` davranışı aynen durur, yalnız yerelde koşulacak birim üretmez.
   Haritada TAM ile birlikte açık birimleri olan dosya (ör. `tests/run_fixture_tests.py`) satırı
   `· <dosya> → TAM süite + O:<ad>, … (gerekçe)` biçimindedir: karar yine TAM (tam süiti CI koşar),
   `+`'dan sonraki `O:` birimleri bataryaya **girer**. *(2026-12-05: bu satır önceden birimleri
   basmıyordu ⇒ satırı mekanik okuyan boş kardeş listesi üretirdi; araç birimleri HARITA'dan basar,
   ikinci liste tutulmaz — korpus `b0_secim` F3b.)*
3. **Komut:** `run_battery <K> --kardes <kalan O: birimleri>`. `K` = turun düzelttiği bileşenin
   fixture'ı (kayıtta/brifte adı geçen; yoksa listedeki ilk `O:` birimi). **Kardeş listesi
   2. adımın çıktısından alınır** — elle ÇIKARILMAZ. Haritada görünmeyen bir bağımlılık
   biliyorsan (fixture değişen dosyayı okuyor ama `· <dosya> →` satırında yok) onu da ekle ve
   HARITA eksiği olarak raporla — liste daralmaz, yalnız genişler. `O:` dışındaki birimler
   (`V:` · `R:` · `G`) bataryaya girmez: onlar için `run_fixture_tests.py --degisen <aynı dosyalar>`
   (20 birim kuralı: playbook B0).
4. **Kipler — iki an, tek metin:** her Edit paketinde `K`'nın TÜM kipleri + kardeşlerin **YALNIZ
   tabanı** (`--kardes-tam` YOK). **`--kardes-tam` ÖZ-KAPI adım 4'te, KOD DONDU'dan önce BİR KEZ
   ve ZORUNLU** — o koşunun kardeş listesi turun TÜM değişen dosyalarından (2. adım) türetilir.
   Yalnız-doküman turunda da bu tek `--kardes-tam` koşusu teslimden önce yapılır (öz-kapının
   1-3. adımları o turda uygulanmaz). *(Neden iki an: #402'de kardeş kipleri KOD DONDU öncesi
   koşulmadı → bir tur kaybı; Q413'te her pakette koşuldu → ~40 dk × 2. Kip bayatlığı yalnız kip
   koşunca görünür; her pakette koşmak ise aynı ölçümü tekrarlar.)*
5. **Maliyet tavanı YOK — kip koşusu CI'a bırakılmaz.** CI tam süitinin kip bölümü (BÖLÜM 4,
   `kip_kosabilirligi`) koşucu başına **yalnız ilk kipi** koşar ve yalnız *çökmeden ve süresinde koştu mu*ya
   bakar; mutasyonun **yakalanıp yakalanmadığını ölçmez** (`run_fixture_tests.py` BÖLÜM 4 yorumu:
   "Korpus GÜCÜ run_battery'nin işidir"). Kip koşusunu CI'a bırakmak ⚠GEVŞETME olurdu. Kardeş
   **tabanları** ise CI'ın da koştuğu ölçümdür: 20 birim kuralı (playbook B0) yalnız onlar için
   geçerlidir. Duvar saati kaldıracı tavan değil **paralelliktir** (aşağıda).
6. **Paralellik:** `run_battery` izin listesindeki (`PARALEL_OLCULDU`) koşucunun kiplerini paralel
   koşar (varsayılan işçi = min(8, çekirdek)); taban, kardeş sırası, `--precommit` seri kalır.
   Listeye üyelik ÖLÇÜMLE girer: aynı koşucu seri ve paralel (paralel ≥2 kez) koşulur, kip başına
   etiket (`DUSTU`/`AYIRDI`/`KACTI`/…) **birebir aynı** çıkmalı; statik taramada kipler arası
   paylaşılan sabit yol (repo `.tmp/` altında sabit ad, sabit port, gerçek repoda git yazma) yoksa.
   Gerekçe: girişim bir mutasyonu düşürürse `DUSTU` = PASS ⇒ sahte-yeşil SESSİZDİR; bu yüzden
   ret listesi değil izin listesi. Bilinen paylaşılan yol taşıyanlar (listeye ALINMAZ):
   `fm_okuma_where_used` (repo `.tmp/fm_okuma_where_used_kum`) · `run_battery` (P5, repo
   `.tmp/battery/statusline_token_esikleri-taban.txt`).
   **Üyelik ölçümü (2026-12-05, Q413; 8 işçi; seri = değişiklik ÖNCESİ araç, paralel = yeni araç;
   kıyas kip başına etiket + rc + skor):**

   | koşucu | kip | seri | paralel-1 | paralel-2 | etiket+skor farkı | paralel ZAMAN-ASIMI |
   |---|---|---|---|---|---|---|
   | `checklist_check` | 75 | 1334,8 s | 478,5 s | 471,3 s | 0 | 0 |
   | ~~`ui5_library_kipi`~~ **ÇIKARILDI** | 21 | 103,3 s | 42,0 s | 41,4 s | 0 (E yolu HARİÇ) | 0 |
   | `ui5_freestyle_sablon` | 16 | 49,9 s | 12,4 s | 19,5 s | 0 | 0 |
   | ~~`ui5_ortak_kutuphane_sablonu`~~ **ÇIKARILDI** | 10 | 14,4 s | 6,1 s | 8,4 s | 0 (E yolu HARİÇ) | 0 |
   | `ui5_kutuphane` | 3 | 3,9 s | 1,8 s | 2,5 s | 0 | 0 |

   ⛔ **E yolu (2026-12-05 düzeltme turu):** tablodaki ölçüm `UI5_CLI`'sızdı — `ui5_library_kipi`
   ve `ui5_ortak_kutuphane_sablonu` gerçek `ui5 build`'i (E1/E2) yalnız `UI5_CLI` verilince koşar,
   ölçümün ham çıktısında `[ATLA] E1/E2 … ui5 CLI yok`. CLI'lı yeniden ölçüm: `ui5_library_kipi`
   seri **196,0 s** tamamlandı (E1/E2 PASS); paralel (8 işçi) koşu ~17 s sonra sistem bellek
   baskısıyla dışarıdan durduruldu (Claude Code arka plan süreç biçmesi) ⇒ E yolunun paralel
   yalıtımı **ÖLÇÜLEMEDİ** ⇒ iki koşucu listeden ÇIKARILDI, kipleri SERİ koşar. Listede kalan üç
   koşucu `UI5_CLI` okumaz (statik tarama: izin listesinde `UI5_CLI`/`which("ui5")` geçen yalnız bu
   ikisiydi). Yeniden girmeleri için: `UI5_CLI` ile seri ↔ paralel×2, bellek izlenerek (işçi sayısı
   düşük başlanır).
   ⚠ Sınırlar: seri koşunun ~8 dk'sı başka bir bataryayla eşzamanlıydı (seri süre biraz şişik;
   kip başına ~17,8 s) · `ui5_ortak_kutuphane_sablonu --mutasyon-vrcm-yok` iki kipte de `KIP-RED`
   (çapa `List.view.xml`'de 0 kez — taban 0dddb97'de de; kip KOŞMADIĞI için onun yalıtımı
   ÖLÇÜLMEDİ; kök satır sonu, B122'de düzeltildi) · etiketlerin tümü `DUSTU` ⇒ ölçüm "girişim etiket/skor DEĞİŞTİRMEDİ"yi gösterir;
   `KACTI` üretecek bir kipin girişimle `DUSTU`ya dönüşmediğini ayrıca göstermez (aynı skor eşliği
   bunu dolaylı destekler). Başka koşucu listeye girecekse aynı ölçüm tekrarlanır.
7. **Maliyet ölçümü (E; 2026-12-05, bu makine, 8 çekirdek)** — 2026-08-29'un "7 birim / 30,1 s"
   ölçümü bayattı. Q413 vakasının bataryası (`ui5_ortak_kutuphane_sablonu` + 4 kardeş
   `--kardes-tam`; 5 taban + 125 kip) seri 1506,3 s (~25 dk; vaka anında ~40 dk raporlandı); kip
   paralelliğiyle 540,8 / 543,1 s (~9 dk; tabanlar dahil, `--precommit` hariç). İki koşucu listeden
   çıkınca (madde 6) beklenen ≈ 610 s (~10 dk; hesap 540,8 − 48,1 + 117,7, UI5_CLI'sız seri sürelerle — UI5_CLI ile `ui5_library_kipi` seri 196,0 s; ayrıca ÖLÇÜLMEDİ). `run_battery`
   koşucusunun kendi bataryası (seri, izin listesinde değil): 12 birim / 355,8 s (kip başına 25-32 s).
- **Kip keşfi üç katmanlı** (`--help`e güvenmez): ① kaynaktaki kip-kümesi literali (ad-bağımsız;
  ⚠ **kıyas operandı beyan sayılmaz** — `set(k) == {"--mutasyon-x"}` başka koşucuyu TARİF eder)
  ② docstring-dışı string sabitleri (yorumlar AST'te yoktur ⇒ `--mutasyon-ZIRVA` örnekleri
  kendiliğinden elenir) ③ **modül docstring'i — bu katman ŞART**: üç koşucu
  (`atc_p1_sonuc` · `fs_docstd` · `post_tool_failure_bash`) kipleri `startswith` + son-ek ile
  çözer, geçerli liste yalnız docstring'dedir. Katman-3 sökülürse **16 kip sessizce** kapsam
  dışı kalır. Ölçüldü (2026-08-29): 90 koşucunun 33'ünde kip var, **33/33 çözülüyor, 0 hayalet**.
- **`exit 0` tek başına anlam taşımaz** — satır etiketleri AYRI: `DUSTU` (exit 1 + skor; Q414 öncesi exit≠0) ·
  `AYIRDI` (exit 0 + skor tabandan farklı = kendi öz-testini koşan koşucu) · `KACTI` (exit 0 +
  AYNI skor) · `OLCULEMEDI` (skor okunamadı) · `KURULAMADI` (**exit 2 VEYA 3**) · `KIP-RED`
  (`[DURDU]`/`[KULLANIM]`) · `COKTU` (Traceback) · `ZAMAN-ASIMI` (rc 124 + `[ZAMAN-ASIMI]` işareti;
  Q413 2026-12-05 öncesi bu hâl `exit≠0` diye **DUSTU = PASS** sayılıyordu — asılı kalan mutasyon
  "yakalandı" görünürdü) · `OLDURULDU` (rc ∉ {0,1,2,3,124}: POSIX sinyali rc<0, kabuk 128+N,
  Windows NTSTATUS ör. 0xC000013A, Windows `os.kill` kodu) · `SONUCSUZ` (rc=1 ama çıktıda skor yok =
  rapor basılmadan bitti). *(Q414 2026-12-05: ikisi de `exit≠0` diye **DUSTU = PASS**'ti. Windows'ta
  dış öldürme — TerminateProcess(…, 1): `taskkill /F`, Node `child.kill()` — **rc=1** verir ⇒ kod
  tek başına ayırt edemez, ayırt eden çıktıdır. Vaka: `ui5_library_kipi` paralel ölçümü bellek
  baskısıyla durduruldu, ham çıktı yalnız `### MUTASYON` başlığıydı, satır DUSTU = PASS yazdı.)*
  `DUSTU` artık **rc=1 + skor** demektir. `run_fixture_tests.py` BÖLÜM 4 (`kip_kosabilirligi`) iki
  etiketi de "koşamadı" sayar. ⛔ *"Mutasyon exit≠0 vermeli"* kuralı **YANLIŞ
  olurdu**: canlı korpusta 33 kipin **15'i exit 0** döner (ölçüldü) ⇒ naif kural %45 sahte-FAIL üretirdi.
- Ölçülen tek-komut maliyeti: güncel ölçüm B0-KADANS 7 (2026-12-05). *(Tarihçe 2026-08-29:
  `infra_write_guard` 8 birim / 26,6 s · `run_battery` 7 birim / 30,1 s · `b0_secim` 3 birim / 6,9 s.)*
- Korpus: `python tests/fixtures/run_battery/run.py` → **33/33**; 13 mutasyon, her biri TEK çapa
  keser: `--mutasyon-kacak-kor`→N2 · `--mutasyon-kurulum-kor`→N4b+N4c · `--mutasyon-red-kor`→N4 ·
  `--mutasyon-cokme-kor`→N5 · `--mutasyon-olcum-kor`→N8 · `--mutasyon-kesif-kor`→P2+P10 ·
  `--mutasyon-uc-kor`→**N4c** (exit-3 kapsamı sökülür) · Q413: `--mutasyon-zaman-kor`→N12 ·
  `--mutasyon-sira-kor`→N14 · `--mutasyon-seri-kor`→N15 · `--mutasyon-paralel-kor`→N16 ·
  Q414: `--mutasyon-sonucsuz-kor`→N17 (+N19 Windows'ta) · `--mutasyon-oldurme-kor`→N18 (+N19 POSIX'te).
  N19 GERÇEK dış öldürmedir (kip PID'ini yazar, fixture onu dışarıdan sonlandırır): Windows'ta
  `ctypes` TerminateProcess(…, 1) → SONUCSUZ, POSIX'te SIGKILL → OLDURULDU (POSIX dalı CI'da koşar,
  yerelde ÖLÇÜLMEDİ). ⛔ Windows'ta `os.kill(pid, 1)` KULLANILMAZ: 1 = `CTRL_BREAK_EVENT` ⇒
  `GenerateConsoleCtrlEvent` pid'i süreç GRUBU sayar ve konsoldaki her süreci (çağıran kabuk dahil)
  öldürür (Q414 turunda yaşandı: kabuk exit 58, çıktı boş). Yalnız kendi başlattığın çocuğun
  handle'ına TerminateProcess.
  Batarya (2026-12-05, son hâl) `run_battery run_battery --kardes core_index_kapsam id_tekilligi
  olcum_yoklugu_sozlesmesi --kardes-tam --precommit` → 37/38 PASS + 1 ATLA (precommit: 33
  izlenmeyen = worktree provizyonu `.claude/` + `core`), 474,3 s; her kip ilan ettiği
  vektör(ler)i düşürür (ham: `.tmp/battery/run_battery-mutasyon-*.txt`). ⚠ N14 dersi: sonuçları
  bitiş sırasıyla toplamak satır ADLARINI değiştirmez, ETİKETLERİ kaydırır — sıra değil kip→etiket
  eşlemesi ölçülür. `run_battery` koşucusu izin listesinde DEĞİL (P5 paylaşılan yol) ⇒ kipleri seri.
- ⭐ **exit 3 = KURULAMADI (2026-08-29, kayıt Q210 — aracın KENDİ sahte-yeşili):** araç
  başlangıçta yalnız exit 2'yi "kurulamadı" sayıyordu; oysa DÖRT koşucu çapası tutmayınca
  `sys.exit(3)` döner (`fm_imza_doc_sync` · `infra_write_guard` · `std_tablo_include_kapsami` ·
  `reviewer_skip_sozlesmesi`). Sonuç: **çapası bayatlamış bir mutasyon `DUSTU(rc=3)` diye
  YEŞİL raporlanıyordu** — bu tur canlı yaşandı (3 bozuk mutasyon PASS geçti). Genişleme
  korpustan ölçüldü: 108 kip taramasında DÜŞEN her mutasyon rc=1 verir, hiçbiri 3 vermez ⇒
  `DUSTU`dan hiçbir gerçek vaka çalınmaz (saf precision düzeltmesi).
- ⭐ **Q414 etki ölçümü (2026-12-05, OLDURULDU/SONUCSUZ kuralının korpustaki karşılığı):** statik —
  143 kipli koşucu / 1415 kip; kip koşucularında sabit çıkış kodu yalnız {0,1,2,3} (AST, `sys.exit` /
  `SystemExit` / `os._exit` sabitleri; dinamik ifadeler `main()` dönüşü ve metin mesajlı
  `SystemExit("[fixture-hatasi] …")` = rc 1). Dinamik — her koşucunun İLK kipi (143 kip = CI BÖLÜM 4
  kümesi, 4 işçi): rc 1 ×110 (hepsi skorlu → DUSTU) · rc 0 ×30 (AYIRDI) · rc 124 ×3 (ZAMAN-ASIMI, 4
  işçi yükünde 300 s; kural öncesi de aynı — seri 900 s yeniden koşumda: `aktivasyon_govde_hukmu --mutasyon` rc 0 skorlu (AYIRDI) · `pdf_sayfa_no_yer_imi --mutasyon-adopted` ve `pdf_yerlesim --mutasyon-dizin` rc 1 skorlu (DUSTU)) ⇒ yeni kuralla **etiket değişen kip 0**. Rastgele örneklem
  (ilk kip DIŞI, tohum 414): 120 kip / 56 koşucu, 3 işçi: DUSTU 111 (rc 1, hepsi skorlu) · AYIRDI 3 · ZAMAN-ASIMI 5 (`pdf_sayfa_no_yer_imi`, yük altında 300 s) · COKTU 1 (`lib_ad_kapisi`: eşzamanlı koşan `team_setup_hook_kablolama`'nın `scripts/` altındaki geçici taban dosyası kopyalanırken `shutil.Error` — ölçüm sırasındaki paralel girişim, kuralla ilgisiz) ⇒ OLDURULDU/SONUCSUZ **0**. Kapsam dışı / ÖLÇÜLMEDİ: kalan kipler; skor deseni gevşek
  olduğundan (`\d+/\d+`) ara satırında `N/M` geçen bir kip rapordan ÖNCE öldürülürse yine DUSTU
  görünür. Daralma (gevşetme) YOK: yalnız eskiden DUSTU = PASS olan iki biçim FAIL'e döner — metin
  mesajlı `SystemExit` ile kurulum hatasında duran kip (`[fixture-hatasi]`, `YAMA TUTMADI`,
  `[DOĞRULANAMADI]` … rc 1, skorsuz) artık SONUCSUZ = FAIL görünür; bu, o kipin "yakaladı" demediğinin
  doğru okunuşudur.
- ⭐ **KURAL — başarısızlığı başarı sayan karar kuralında TERS YÖN de ölçülür (Q413 + Q414, 2026-12-05).**
  · **NE:** bir alt sürecin `rc≠0`'ını "yakaladı / bloklandı / kusur bulundu" diye okuyan her karar
    (batarya etiketi, kip koşabilirliği, fixture'ın RED/ihlal vektörü) **rc ile birlikte sonucun kendi
    izini** arar: koşucunun skor/özet satırı, aracın kendi ihlal/red mesajı (kaynaktan doğrulanmış
    metin). Kararın tasarımında *"hiç çalışmadan bitti / dışarıdan öldürüldü / süresinde bitmedi"*
    vakası bir **fixture vektörü + o vektörü düşüren mutasyon kipi** olarak HER ZAMAN eklenir.
  · **NEDEN:** aynı sınıf iki kez test değil gerçek koşuyla bulundu — Q413 (zaman aşımı rc 124 = DUSTU =
    PASS) ve Q414 (dış öldürme rc 1, ham çıktı yalnız başlık = DUSTU = PASS). Tasarım testleri yalnız
    düşünülen yolları sınıyordu: "108/108 düşen kip rc=1" ölçümü tek yönlüydü (düşen ⇒ rc 1), tersini
    (rc 1 ⇒ düştü) hiç ölçmedi. Windows'ta dış öldürme de rc 1 verir.
  · **NE ZAMAN:** alt süreç çıkış koduna bakan bir karar dalı ya da RED/ihlal vektörü yazarken veya
    değiştirirken. Ölçüm yolu: öldürme taklidi (rc 1 ve −9, boş stdout/stderr) altında koşul KIRMIZI
    olmalı — Q414'te vektörün koşul ifadesi AST'ten alınıp bu değerlerle değerlendirildi (HEAD ↔
    çalışma ağacı: eski koşul taklitte True, yeni False; 17 vektör). Aranacak mesaj tahminle değil
    aracın GERÇEK çıktısından alınır (Q414: `subprocess.run`'ı saran geçici `sitecustomize` sondası
    fixture koşusunda her alt süreç çağrısının argv + rc + çıktısını kaydetti). Süreç İÇİ çağrı (`main()` doğrudan, `redirect_stdout`) bu kurala girmez: ayrı
    süreç yoktur, fixture'ın kendisi ölürse skor basılmaz ve batarya SONUCSUZ der.
  · **NEREDE:** kanonik ev bu madde; ajan tanımındaki ÖZ-KAPI satırı buraya atıf yapar.
- ⚠ **Çocuk ortamına `PYTHONUTF8` ENJEKTE EDİLMEZ** (bilinçli): enjekte edilseydi burada
  yeşil olan koşucu CI'da (env'siz) kırmızı olabilirdi — *lokal yeşil ≠ CI yeşil* sınıfı.
- ⚠ Batarya **bir kapı değildir**: hiçbir kuralı zorlamaz, `run_all_validators`/pre-commit
  yerine geçmez. Çıktısının son satırı bunu her koşumda yazar.

### B0-PARÇA — `--parca i/N` + `--parca-birlestir` (CI matrisi; Q354, 2026-09-26)
> CI süiti `core-ci.yml` `fixture` matrisinde N parçaya böler; `gates` toplayıcısı TAMLIĞI
> ölçer. Ölçüldü (main run 36257377466): süit 302 sn tek işte. Parça TAM SÜİTE DEĞİLDİR.
```bash
python tests/run_fixture_tests.py --parca 2/4 --listele                  # kuru koşum: birim listesi + yükler
python tests/run_fixture_tests.py --parca 2/4 --parca-rapor .tmp/parca/parca-2.json
python tests/run_fixture_tests.py --parca-birlestir 4 .tmp/parca          # tamlık (eksik/çift = FAIL)
python tests/fixtures/parca_tamlik/run.py                                # korpus: 30/30
```
- **Birim kimlikleri:** `V:` validator · `O:` özel fixture · `R:` regresyon · `G` guard
  korpusu · `H` harita-tamlık · `K:<koşucu>` bölüm-4 kip koşabilirliği. Evren KAYITTAN
  türetilir — yeni OZEL_TESTLER satırı / yeni kipli koşucu otomatik bir parçaya girer.
- **TAMLIK negatif testi** (yeşilin kör olmadığını böyle ölçersin): parça raporlarından
  bir birimi sil → `--parca-birlestir` `TAMLIK: HİÇBİR parçada koşmayan 1 birim` + rc 1.
  Rapor dosyası yoksa `RAPORU YOK` + rc 1. ⛔ `exit 0` tek başına kanıt değildir —
  `birleşim N · eksik 0 · çift 0 · fazla 0` satırını oku.
- **Ağırlık tazeleme** (yalnız DENGE; kapsamı etkilemez): CI `gates` işinin
  `olculen-sureler` artifact'ini indir (`gh run download <run-id> --repo ix-works/DEV_CORE
  -n olculen-sureler`) → içindeki `sureler` sözlüğünü `tests/fixture_sure_agirlik.json`
  `sureler`ine koy → `--parca i/4 --listele` ile yükleri gör. Listede olmayan birim sınıf
  varsayılanını alır (`SINIF_VARSAYILAN_SN`).
- ⚠ **ATLA sayısı:** `TOPLAM: … PASS · K ATLA` fixture-İÇİ ölçülmemiş alt senaryolardır
  (`N/M PASS · K ATLA` özet biçiminden; yoksa `[ATLA]`/`[ATLANDI]` satır işaretlerinden —
  o fixture'lar ayrı satırda adıyla basılır). PASS sayısına katılmaz.
- ⚠ TAM süitin komutu argümansız `run_fixture_tests.py`'dir ve olağan akışta CI koşar (B0 tablosu);
  yerel tam koşum yalnız CI kırmızıyken teşhis içindir. Parça modu ara adım aracı DEĞİLDİR
  (ara adım = `--degisen` / batarya).

## B0b — NEGATİF TEST HARNESS'I (hook'a sentetik payload verirken)
> Geçerlidir: `pre_tool_guard` · `pull_before_edit` · stdin'den JSON okuyan HER hook.
- ⛔ **`exit 0` "serbest" DEMEK DEĞİLDİR.** Hook'lar bozuk/yabancı girdide de **0** döner
  (`json.load` → `except: return 0`, bilinçli fail-safe). Yani *"guard bu payload'ı geçirdi"*
  ile *"guard payload'ı hiç okuyamadı"* AYNI çıktıyı verir. 0 gördüğünde **önce payload'ın
  PARSE edildiğini kanıtla** — stderr'de blok mesajı yoksa ölçümün geçersiz olabilir.
- ✅ **KÖK-FIX 2026-08-13 — artık AYIRT EDİLEBİLİR (`exit 0` DURUYOR).** Girdiye dayalı karar
  veren **14 hook** parse-fail dalında stderr'e `GIRDI-PARSE-EDILEMEDI` notu basar (hook adı +
  "KARAR DEGILDIR" + bu reçeteye atıf). **Ölçüm kuralı:** `0` gördüğünde stderr'e bak —
  **not VARSA ölçümün GEÇERSİZ** (payload hiç okunmadı), **not YOKSA gerçekten meşru serbest.**
  Exit davranışı bilerek değişmedi; `2` hâlâ tek blok sinyalidir (not blok imzası SAYILMAZ).
  Not **stderr**'e gider (stdout JSON sözleşmesi kirlenmez) ve **ASCII**'dir (cp1252 tuzağı).
  **Kapsam dışı 2 hook** (`pre_compact`, `tooling_radar_check`): stdin yalnız boşaltılır,
  karara girmez → not basmaz; korpusun **iç kontrol grubudur.**
- **Kök tuzak: elle yazılan `\\` kabuğa TEK `\` olarak ulaşır** → JSON'da geçersiz escape
  (`Invalid \escape`) → parse-fail → 0. Ölçüldü 2026-08-13 (aynı payload, tek fark yol biçimi):
  `\\`→**0** · `/`→**2 BLOK** · `\\\\`→**2** · byte-tam `\\` dosyadan→**2**.
- ✅ **Güvenli yollar:** yolları **`/` ile yaz** (Windows'ta `Path` çözer) · VEYA payload'ı
  **program üretsin** (`json.dumps` → dosya) ve `< payload.json` ile ver.
- ✅ **Pozitif kontrol ZORUNLU (PATTERN #19):** aynı harness'ta **bloklaması bilinen** bir
  payload koş; o da 0 dönüyorsa ölçtüğün şey guard değil, harness'ındır.
- 🔴 **BORU HARNESS'I ORTAM-BAĞIMLIDIR — hiçbirine güvenme (2026-08-13, İKİ ZIT ÖLÇÜM):**
  aynı worktree/aynı makine, farklı süreç-zinciri → bir koşumda PS borusu **exit 2**
  (3 payload) ve kabuk borusu **2**; diğer koşumda PS borusu **0**, kabuk borusu **255**
  (taşıyıcı hiç koşmamış: `cat` yok). ⇒ "PS pipe bozuk" da "PS pipe sağlam" da
  GENELLENEMEZ. Tek güvenilir yol: **payload'ı dosyaya yaz + `<` ile ver + pozitif kontrol.**
  `printf`e geçmek de kurtarmaz — kabuk kadar **payload'daki backslash** da belirleyicidir;
  suçlamadan önce payload'ı `od -c`/`cat -A` ile GÖR ve taşıyıcının KOŞTUĞUNU doğrula
  (255 / "command not found" = guard sonucu DEĞİL).
- Korpus: `python tests/fixtures/negatif_test_harness/run.py` → **15/15**. **İKİ MUTASYON, ikisi de
  koşulur** (biri diğerini KAPSAMAZ — biri exit'i, diğeri notu çivilliyor):
  · `--mutasyon` (EXIT değişmezi: stdin fail-safe `return 0`→`return 2`) → **10/15**; düşen 5:
    V5 · V8 · V9 · V10 · V13. *(Kapsamı `return 0` çapası olan 10 hook; `data = {}` ile devam
    eden 4 hook bu mutasyonun DIŞINDADIR — onları `--mutasyon-notsuz` ölçer.)*
  · `--mutasyon-notsuz` (NOT değişmezi = **fix'in sökümü**) → **9/15**; düşen 6:
    V6 · V7 · V8 · V9 · V13 · V15.
  **FP çapaları HER İKİ mutasyonda da AYAKTA** (V1/V2 blok · **V3 meşru-serbest hâlâ SESSİZ** ·
  V4 pozitif kontrol · V14 stdout · V16 kayıt) ⇒ "doğru vaka bozulmadı" kanıtı korunuyor.
  ⚠ Korpus taşıyıcı exit'lerini BASAR ama EŞİTLİĞİNİ assert ETMEZ (ortam-bağımlı); sözleşme
  yalnız **referans taşıyıcıda** (doğrudan stdin) ölçülür: *imza VAR ⇔ exit 2*.

## B1 — hook_shim (proje-tarafında yaşar!)
- Konum-uyarısı: shim DEV_CORE'da YOK — `<proje>/scripts/hook_shim.py`; test proje-kökünden.
- Mojibake-regresyonu: `printf '%s' '{"prompt":"GÖREV: şu ekrana kolon ekleyelim"}' | python scripts/hook_shim.py intake_triage` → çıktıda `GÖREV` doğru (GA–REV = stdin-reconfigure geriledi).
- Fail-closed değişmezi: junction-kopukken bloklayıcı hook → **exit 2** (1 değil).
- **`printf` kullan, `echo` KULLANMA** — echo backslash bozar → JSON-fail → fail-safe-0 → "geçti" sanılır (5d6b90d'nin yaşadığı tuzak).
  ⚠ **`printf` TEK BAŞINA YETMEZ** (ölçüldü 2026-08-13): elle yazılan `\\` kabuğa zaten tek `\` olarak ulaşır → printf onu sadakatle basar → yine parse-fail/0. Belirleyici olan kabuk değil **payload'daki backslash** — bkz. **B0b**.

## B2 — pre_tool_guard
- Pozitif-kontrol (guard yaşıyor mu; PATTERN#19): hedefsiz `gh pr create` payload'ı → **exit 2** `[✓]`; `gh pr list --repo ...` → exit 0 `[✓]`.
- Konformans META-GATE: `python scripts/tests/guard_conformance.py --self-test-only` `[✓ Z4-öz-test]` + `--project ../template_project`.
- Yüzey: `python scripts/tests/test_pre_tool_guard.py`; canlı-eksen `IX_GUARD_TEST_LIVE=1` (atlanırsa ADIYLA yazdırılır).
- Kablolama≠kod: doğrudan-çağrı kablolamayı ölçmez → `ix_doctor` layer-4 matcher kontrolü.
- Kaldırılmış-kural iddiası öncesi `removed-controls.md` oku (R9/R10 YOK; donmuş-köke Write→exit 0 BEKLENİR).

## B3 — session_start + behavior_manifest + config_change_guard
- `python scripts/behavior_manifest.py` (verify) → temizde sessiz/OK.
- İmza 6'lısı: yorum→AYNI · CRLF→AYNI · hook-sil→**FARKLI** · matcher→**FARKLI** · bozuk-JSON→"?" · sıra→AYNI (ilk-üçü ters = FP geri; 3-4 AYNI = kapsam-kaybı).
- ⭐ **İmza 6'lısı ARTIK İKİ KAPIYA BİRDEN uygulanır (2026-09-09, Q212).** Tanım tek kaynakta:
  `scripts/utils/drift_imzasi.py` (`anlamli_imza`); tüketiciler `session_start._drift_kontrol`
  **ve** `ix_doctor._d7_drift`. Korpus: `python tests/fixtures/d7_drift_imzasi/run.py` → **19/19**
  (~29 sn). Mutasyonlar: `--mutasyon-hamsha` **11/19** · `--mutasyon-korel` **14/19** ·
  `--mutasyon-sessiz` **17/19** · `--mutasyon-modul-sessiz` **17/19**.
  ⛔ **ÇİFT YÖN ZORUNLU:** *"sahte WARN gitti"* ile *"kapı köreldi"* AYNI görünür (ikisinde de
  WARN yok). V4/V5/V9/V13/V15 (hook girdisi silindi · matcher değişti · SHIM_SURUM değişti)
  **SİLİNEMEZ** — `--mutasyon-korel` tam bu borcu sınar; 19/19 verirse korpus BOŞALMIŞTIR.
  ⚠ **V14/V15 sandbox'ı GERÇEK junction ister** (`mklink /J`): `main()` D7'yi yalnız junction'lar
  sağlamken koşar (else-dalı) ⇒ junction'sız sandbox'ta V14 **erişilemez-yeşil** olur.
  ⚠ **Her kapı ölçümü AYRI ALT-SÜREÇTE**: aynı süreçte iki ağaçtan modül yüklenirse `utils`
  `sys.modules`'ta önbelleklenir ve ikinci ağaç birincinin modülünü kullanır (ölçüldü: F-bloğu
  sahte-YEŞİL verdi). Kontrol grubu MUTASYONLU ağaçla kıyaslanmaz; kıyas GERÇEK ağaç ↔ AYRI
  mutasyonsuz geçici ağaç ↔ **beklenen hüküm** (üçlü eşitlik).
  ⚠ **`session_start.py`'ye dokunan HERKES `session_start_compact_dali`yi de koşmalı**: yeni
  import `__file__`ten türer ⇒ o korpusun V3 tabanı `tmp/kum/scripts/hooks/` altında ve yanında
  `scripts/utils` kopyası olmak ZORUNDA (`_kum_hooks`); yoksa V3 KOPYANIN KONUMU yüzünden kırılır.
- ⚠ AÇIK KALEM: `session_start._drift_kontrol` şablon yoksa SESSİZCE atlar, `ix_doctor._d7_drift`
  `{ad} YOK` FAIL'i basar — asimetri BEYAN EDİLDİ, bu turda dokunulmadı.
- config_change_guard: davranış-dosyası sentetik-değişiklik → exit 2 + config-changes.log satırı.
- 4 junction TEK TEK raporlanmalı (toplu-OK tek kırığı gizler).
- **`source` DALI (2026-08-29).** SessionStart girdisindeki `source` (`startup|resume|clear|compact|fork`) gövdeyi ikiye ayırır.
  ⚠ **Ölçüm kuralı: çıktıyı HAM stdout'ta ARAMA** — hook `json.dumps` varsayılanıyla basar (`ensure_ascii=True`) ⇒ Türkçe harfler `\uXXXX` olarak durur; çapayı JSON'dan ÇÖZ (`hookSpecificOutput.additionalContext`), yoksa **sahte-KIRMIZI** alırsın.
  · `source="compact"` → oturum-başı TALEBİ (*"Yeni oturumun ILK yaniti …"*) **YOK** + `[DURUM CAPASI …]` **VAR** (dal · son commit · `git status` özeti).
  · `source="startup"` / alan **YOK** / **tanınmayan** değer / **bozuk girdi** → bugünkü çıktı **BAYT-EŞ** (fail-safe yön = mevcut davranış). `resume`/`clear`/`fork` bu turda **DEĞİŞMEDİ**.
  ⛔ **ÇAPA TERİM DEĞİL, TALEP:** `"Ekran Teyidi"` dizesi compact gövdesinde de geçer (*"… ISTENMIYOR"*) ⇒ o dizeye dayanan assertion **ayırt edici DEĞİLDİR** (ilk koşumda ölçüldü: 3 vektör sahte-KIRMIZI). Çapa: `"Yeni oturumun ILK yaniti"`.
  ⛔ **Çapa GİT'ten türetilir, `.claude/active_package`'tan DEĞİL** — state dosyası sessizce bayatlar (ölçülmüş vaka: state bir paketi, fiilen çalışılan iş BAŞKA bir paketi gösterdi; `pre_compact` yanlış SESSION_NOTES'a yönlendirdi). State'e yaslanan çapa o drift'i compact SONRASINA taşır. **Ayırt edici test:** git dalını değiştir, state dosyasına DOKUNMA → çapa değişmeli (V8).
  · **3. BAĞLAM:** git'siz kök · commit'siz repo → çapa **sessizce düşer**, exit **0**, gövde sağlam (hook birden çok projede koşar; çöken çapa çapanın kendisinden pahalıdır).
  · Sağlık kontrolleri compact dalında da **KOŞAR** (bilinçli karar: temizken zaten sessizdirler ⇒ maliyet ödenmiyor; compact oturumun ORTASINDADIR ve junction/damga/manifest sinyali tam o aralıkta değişir).
  ⛔⛔ **V3'ÜN TABANI GİT'TEN ALINMAZ (2026-08-29, 2. tur — CI kırmızısının kökü).** İlk yazımda
  taban `git show HEAD:scripts/hooks/session_start.py` idi ⇒ fixture **yalnız fix commit'lenmeden
  ÖNCE** geçebiliyordu; commit atılınca taban = fix ⇒ `OLCULEMEDI` (PR #179, run 33258089818).
  **SHA'ya pinlemek de çözüm DEĞİL:** CI `actions/checkout@v5` **sığ klon** yapar (`fetch-depth 1`)
  ⇒ `git show <eski-SHA>:…` blob'u bulamaz (`git clone --depth 1` ile taklit edilip ölçüldü).
  📌 **GÜNCELLEME 2026-08-29 (Q210 ileri-fix) — ORTAM DEĞİŞTİ, KARAR DEĞİŞMEDİ:** `core-ci.yml`
  artık `fetch-depth: 0` kullanıyor ⇒ *sığ klon* gerekçesi core-ci için **artık geçerli değil**
  (pinli, main'den erişilebilir SHA'lar CI'da çözülür). ⛔ Bu, V3'ün tasarımını **geri açmaz**:
  V3'ün tabanı `git show`'dan **zaman bağımlılığı** yüzünden çıkarılmıştı (fix merge edilince
  taban = fix) ve bunu hiçbir checkout ayarı düzeltmez. Sığ-klon yalnızca **ikinci** ve bağımsız
  gerekçeydi. V3 bugünkü hâliyle (kaynaktan türetme) kalır; `git show HEAD:` hâlâ YASAK.
  **Dondurulmuş kopya da REDDEDİLDİ:** tüm dosyayı dondurur ⇒ startup gövdesindeki ilerideki HER
  meşru edit V3'ü kırar, vektör kronik-kırmızıya döner. **Kabul edilen yol** (`fa1adfe`/PR #177
  reçetesinin aynısı): taban BUGÜNKÜ kaynaktan **tek dal satırı** sökülerek türetilir
  (`_taban_kaynak()`; `_DAL_SATIRI` sabiti `--mutasyon-dalsiz` ile ORTAK ⇒ ayrı ayrı bayatlayamaz).
  **İki kurulum çapası, ikisi de `exit 2` + SAYI YOK:** dal satırı 1 kez bulunmazsa `TABAN
  URETILEMEDI` · türetilen taban `compact` girdisinde hâlâ fix gibi davranırsa `TABAN KOZMETIK`
  (trivial-yeşil koruması). Doğrulaması: N1 satırın YAZIMINI değiştir · N2 türetmeyi NO-OP yap.
  **Bir kereye mahsus çapraz kontrol (derin klon):** türetilen taban ↔ gerçek `1746040` blob'u
  → `startup` ve `compact` çıktıları **BAYT-EŞ** (1747 B). ⚠ CI'da bu kontrol YAPILAMAZ (sığ klon);
  fixture git'e HİÇ bağlı değildir, yalnız kendi sahte deposunu kurar.
  Korpus: `python tests/fixtures/session_start_compact_dali/run.py` → **22/22**. **ÜÇ mutasyon** (hiçbiri diğerini kapsamaz): `--mutasyon-dalsiz` → **15/22** (düşen V1·V1b·V2·V8·V8b·V9·V10) · `--mutasyon-capasiz` → **19/22** (V2·V8·V8b) · `--mutasyon-state` → **19/22** (V2·**V7**·V8). FP çapaları (V3 bayt-eşlik · V4/V4b · V5/V6/V6b fail-safe · V11 · V12 · V13 · V14) ÜÇ mutasyonda da **AYAKTA**.

## B4 — pull_before_edit
- Bayat-seans SAP-source Edit-payload → **exit 2** ve mesajdaki komut **`core/scripts/sap_sync_pull.py`** (proje-göreli).
- Taze-seans → 0; SAP-dışı → 0; damga **proje-kökü** `.claude` altında (DEV_CORE'a yazıyorsa d2d326d regresyonu).
- `IX_SOURCE_ROOT` farklı-adla hâlâ yakalıyor (4 fixture).
- **DAMGA EŞZAMANLILIĞI (2026-08-28, E-02):** `python tests/fixtures/damga_yarisi/run.py`
  → **15/15 + 6 mutasyon**, exit 0 (~99 sn; süreç başlatır, en yavaş vektör budur).
  ⭐ **Q266 (2026-09-09) hijyen çapası `H1` eklendi** (14→15): mutant `scripts/` altında
  **artık bırakmaz** + `git status --porcelain -- scripts` temiz kalır. Mutantın **konumu
  bilerek değişmedi** (B24: `utils/` importu kendi konumundan çözülür; tempdir'e taşımak
  HER mutasyonu sahte-"yakalandı" yapar) — bunun yerine ad **pid'li**, döngü dış
  `try/finally` + `atexit` ile sarılı ve **koşum başında bayat artık süpürülür** (görünür
  uyarı: `BAYAT MUTANT ARTIGI SUPURULDU`). Sert ölüm (`taskkill /F`) `finally`yi de
  `atexit`i de koşturmaz ⇒ **asıl savunma başlangıç süpürgesidir**.
  ⚠ Q352 (2026-09-26): yazım mekanizması `source_drift`e AYNEN taşındı (korpus HEDEF'i o
  dosya; public `tazelik_damgala`); `sap_sync_pull` yerel kopya taşımaz (N6 çapası) →
  **16 senaryo + 6 mutasyon**.
  Değişmezler: `_stamp` OKUMA+YAZMA'yı **tek kilidin içinde** yapar (yalnız yazımı kilitlemek
  kayıp-güncellemeyi ÇÖZMEZ — M2 sınır mutasyonu tam bunu sınar) · yazım `os.replace` ile
  **atomik** · kilit alınamazsa **görünür uyarı** (M4: sessizce yutulursa korpus kırmızı) ·
  **bayat** kilit kırılır (M3: kırılmazsa araç kalıcı kilitlenir) · Windows'ta kilit
  `PermissionError` de verir, bu **meşguldür**, çökme değil (M6).
  ⭐ D1 vektörü yarışa DEĞİL `_now_iso` seam'ine dayanır → deterministtir; yük vektörü
  (8×12) yalnız istatistiksel destektir, **tek kanıt sayılmaz**.
  ⛔ 3. bağlam (`pull_before_edit._is_fresh`) SİLİNMEZ: yazıcı ile okuyucu **ayrı modüldür**,
  biri değişirse eksen sessizce boşalır (HARİTA'da o dosya da bu korpusa bağlıdır).

### B4-Q352 — kapsam (alt-include · auto tip · Z tablo) + DOSYA-anahtarlı damga + eklenti arayüzü (2026-09-26)
```bash
python tests/run_battery.py pbe_kapsam --kardes cikti_iddiasi_durustlugu damga_yarisi \
    bos_seans_markeri ddic_okuma_yolu class_include_push adt_uc_url_cozumu --precommit
# ölçüldü 2026-09-26 (son dar tur, 21/21 PASS, ~600 sn) — pbe_kapsam taban 74/74; mutasyonla skor:
#   ad-anahtari 67 · include-muaf 64 · abap-class 67 · tabl-yok 70 · eklenti-yok 61
#   bug gate #306: file-dogrulama-yok 68 · systemexit 72 · eklenti-session 73 · dirty-kok 73
#                  force-tipi 73 · offline-rc 73 · drift-tablo 72
#   takip turu:    kardes-kok 71 (K1+K2+K3) · noktanokta 72 (G1+G2) · session-ez 73 (E15)
#                  yer-tutucu 73 (E19) · not-kirp 73 (E20) · esanlam 72 (F7+F9)
#   son dar tur:   kardes-kok-auto 73 (K3) · kanonik-tip 73 (F9)
# harf-duyarlı TEMP (fsutil setCaseSensitiveInfo): 73/73 + `[ATLANDI] G3`
#   ↑ yukarıdaki satırlar ÖNCEKİ TURUN ölçümüdür (74 vektör) — bu turda YENİDEN koşulmadı.
# kapanış turu (2026-09-26, 75 vektör; F10 eklendi) — yalnız aşağıdakiler AYNI turda koşuldu:
#   taban 75/75 · kanonik-koruma-yok 74 (F10) · kanonik-tip 74 (F9) · kardes-kok-auto 74 (K3)
#   harf-duyarlı TEMP: 74/74 + `[ATLANDI] G3`
# ⚠ vektör eklenince bu sayılar kayar — tabanı ve kip skorunu AYNI koşumdan yaz.
```
- ⭐ **AYIRT EDİCİ ÇİFT (silinmez):** H3 *ana sınıf damgası `.ccimp`'i kapsamaz* + T7 *aynı adlı
  CDS damgası BDEF'i kapsamaz* — ad-anahtarına dönüşü yakalayan bunlardır; P3 uçtan uca
  **yazanın anahtarı = okuyanın anahtarı** (ikisi de `source_drift.tazelik_anahtari`).
- ⛔ `--type auto` **tahmin etmez:** P7 (>1 aday) ve P8 (yalnız önek eşleşmesi) DUR vektörleri
  **yazma YOK + damga YOK** ölçer; yalnız rc'ye bakan kontrol sahte-yeşil verir.
- ⛔ Mutasyon yaması **kaynak metne uymazsa** koşucu `[KURULAMADI]` + exit 3 verir (sahte-kırmızı
  değil). Ölçülmüş tuzak: dosya-ailesi tablosunu sözdizimsel olarak bozan bir mutasyon *her*
  vektörü düşürür (4/41 ölçüldü) — o ayırt edici DEĞİLDİR; mutasyon eski davranışı **yeniden kurmalıdır**
  (eski `_infer_type`: `.prog.abap`→program, `.abap`→class).
- **Eklenti sözleşmesi (E1-E12):** `scripts/hooks/<ad>.py::sinifla(path, root) -> Optional[dict]`
  (`{"nesne","tip","komut"}`). Dosya yok → sessiz · yüklenemez → `EKLENTI-YUKLENEMEDI` + exit 0 ·
  `sinifla()` istisnası → `EKLENTI-HATA: <ad>: <tip>` notu + geçiş (fail-open ama GÖRÜNÜR).
  ⛔ Eklenti dosya adı `_` ile BAŞLAR (`scripts/hooks/_<ad>.py`): `_`siz ad C-TPL-01'de
  kablosuz HOOK sayılır ve CI düşer (E12). Eklenti blok metni "çeker/yazar" DEMEZ (komut
  yalnız karşılaştırıp damgalayabilir) — E2 ölçer, H1b çekirdek metnin korunduğunu ölçer. Yeni eklenti eklenince bu korpusun E
  vektörleri **stub** ile sözleşmeyi ölçmeye devam eder; eklentinin KENDİ korpusu ayrıdır.
- **Bug gate #306 vektörleri (her biri AYRI mutasyonla geri sokulur, hepsi düşer):**
  F1-F5 `--file` ad/tip tutarsızlığı → `[FAIL]` + **yazma YOK + damga YOK** (F6 KONTROL: doğru
  ad + uzantıyı kabul eden açık tip damgalanır — aşırı-red yok) · E16/E17 eklentide `SystemExit`
  (import + çağrı dalı) → not + exit 0 · E13-E15 kapı `--session <hook-sid>` ekler, `not` basılır,
  `not` yokken basılmaz, hazır `--session=` çiftlenmez · N2 kök DIŞI depoda (kanonik `.wt`)
  git-dirty muafiyeti (temiz = BLOK kontrolü) · L1 auto+KORUMA tekrar komutu `--type auto` ·
  L2 `--offline` damga yazılamazsa rc 1 · L3a/L3b `check_source_drift` her `SOURCE_EXTENSIONS`
  uzantısına canlı tip + tablo ucu (sahte istemci). ⛔ L1 satır seçimi: `--force` kelimesi
  KORUMA açıklama satırında da geçer → komut satırını `sap_sync_pull.py` + `--force` ile seç
  (ilk denemede açıklama satırını seçip sahte-kırmızı verdi).
- **Takip turu vektörleri (2026-09-26):** K1/K2 `--file` proje kökü DIŞI (`.wt`) ağaçta
  alt-include'lar AYNI ağaçta çekilir, ANA ağacın include'una dokunulmaz · G1 `docs/..` +
  `DOCS/..` yol BLOK (kontrol: `..`'suz = 2; `docs` GERÇEK boş dizin — POSIX `..`yi fiziksel
  çözer, dizin yoksa ENOENT → vektör ubuntu'da sessizce "yeni dosya" olurdu) · G2 `..`li
  `--file` kabul + damga kanonik anahtarda · G3 harf-farklı yol sözleşme çapası — **FS
  yoklamalı**: harf-duyarlı FS'te görünür `[ATLANDI] G3` (ölçüldü: `fsutil file
  setCaseSensitiveInfo <dir> enable` + TEMP/TMP oraya → G3 ATLANDI; sayılar o turun vektör
  sayısına bağlıdır — güncel skor yukarıdaki reçete bloğunda, bu satır tarihçedir: takip turu
  (72 vektör) 71/71 + G3 ATLANDI · normal TEMP 72/72) ·
  E15/E18 eklenti komutunda farklı `--session` değişir +
  not / aynısı dokunulmaz · E19/E20 komutsuz eklenti yer tutucusuna `--session` yok, `not`
  kırpılır · F7/F8 `--file` eşanlamlıları (`behaviordefinition`/`bdo`) kabul, farklı tip red ·
  **son dar tur:** K3 `--type auto` SINIF dalı da alt-include'ları `--file` ağacında çeker (ana
  daldaki K1/K2 bu dalı KORUMUYORDU — `kardes_koku` auto dalından sökülünce 72/72 kalıyordu) ·
  F9 F7'nin ÇEVRİMİÇİ karşılığı (sahte ADT): eşanlamlı ad kanonik `bdef` ucundan çekilir ·
  **kapanış turu:** F10 `_kanonik_tip` SAF fonksiyon vektörü — ad kümesi KODDAN türetilir
  (`_TYPE_TO_EXTENSIONS` ∪ `OBJECT_TYPES` ∪ takma adlar ∪ sınıf alt-include adları ∪ `auto`;
  ölçüldü 54 ad, `[KAPSAM]` satırı basar); çözülebilen her ad DOKUNULMAZ, yalnız
  `bdo`/`behaviordefinition`→`bdef`, `servicebinding`→`srvb`. Küme <40 ya da bir kaynak boşsa
  FAIL (sessiz geçmez). Dosya sistemine dokunmaz (import + çağrı) ⇒ Linux CI'da da aynı koşar.
  Neden: F9 yalnız eşanlamlıları ölçüyordu; koruma (`normalize_object_type`… `return t`)
  sökülünce `program/include/prog/fugr/interface`→`class` oluyor, korpus 74/74 kalıyordu.
  ⛔ Kapı stderr'i Windows'ta CRLF'tir — satır-sınırlı iddia (`...\n`) kurarken `kapi()`
  çıktısı LF'ye indirgenir (ilk koşuda 4 sahte-kırmızı verdi).
  ⛔ `cikti_iddiasi_durustlugu` M2 (kablolama sökümü) çapası **regex**tir: eski düz-metin çapası
  main()'deki iki çağrıyı ortak son-ek sayesinde birlikte vuruyordu; çağrıya `kardes_koku`
  eklenince girinti farkı son-eki bozdu, yalnız biri söküldü ve M2 **KAÇTI** (bataryada yakalandı).
- **Canlı uç ölçümü (salt-GET) tekrar gerekirse:** `/oo/classes/<c>/includes/<segment>` (include
  yoksa 404 — "segment yanlış" değil; uydurma segment 400) · include + `/source/main` = 404 ·
  quickSearch `?operation=quickSearch&query=<AD>&maxResults=…` tam-ad + `adtcore:type`.

## B5 — skill_injector / worktype_hint / ITG-katmanları
- ⭐ **BOŞ SEANS MARKERİ (2026-09-09, Q253).** `python tests/fixtures/bos_seans_markeri/run.py`
  → **14/14** (~2,6 sn). Tek komut: `python tests/run_battery.py bos_seans_markeri` → **5/5**.
  Mutasyonlar: `--mutasyon` **11/14** · `--mutasyon-worktype` **13/14** · `--mutasyon-intake`
  **12/14** · `--mutasyon-envanter` **13/14**.
  ⛔ **`exit 0` BURADA İKİ ANLAMLIDIR** — *"SAP tool'u değil / zaten gösterildi"* (meşru sessizlik)
  ile *"kapı zehirli marker yüzünden öldü"* aynı değere çöker. Ölçüt çıkış kodu DEĞİL:
  **stdout'ta ITG metni var mı** + **markerın `session` değeri boş mu**.
  ⛔ **S6 hiçbir kipte DÜŞMEZ ve bu DOĞRUDUR** (gün-damgalı markera karşı fix-öncesi kod da
  ateşler); S6 kalıcılık SINIRININ sözleşme çapasıdır, mutasyon hedefi değil.
  ⛔ **S4/S5/S10 SİLİNEMEZ** — dedup'ın (gerçek kimlik varken) bozulmadığını ölçerler; fix bir
  KURTARMA'dır, dedup'ı kaldırmak DEĞİL. **S13** sınıfın sessizce büyümesini engeller.
  ⚠ Kabul edilen SINIR: aynı gün ikinci kez ITG gerekiyorsa kapı yine SUSAR — kapatılan şey
  *kalıcı* susmadır, *hiç* susma değil (bilinçli, kayda geçti).
- ITG A/B/C: regex-tetik→marker, backstop-sessiz · keyword-dışı-talep→ilk SAP-tool'da backstop-enjekte · ping/Bash→sessiz.
- Diyakritik: "gelistir" TETİKLER; "istersen"/"isteğe bağlı" TETİKLEMEZ.
- task-notification payload'ı → sessiz. worktype: tip-başına 1 enjeksiyon (struct/tablo AYNI grup!).
- Sınıf-kuralı: keşif ekleyeceksen NATIVE-description'a, hook-regex'ine DEĞİL.
- ⭐ **MODÜL-İPUCU REGEX'İ ↔ METODOLOJİ SÖZLÜĞÜ (2026-08-21) — `_MODULES`'a dokunmadan önce:**
  ```bash
  python tests/fixtures/intake_modul_carpismasi/run.py                     # 19/19
  python tests/fixtures/intake_modul_carpismasi/run.py --mutasyon-pp-geri   # 14/19
  python tests/fixtures/intake_modul_carpismasi/run.py --mutasyon-qm-geri   # 16/19
  python tests/fixtures/intake_modul_carpismasi/run.py --mutasyon-asiri-dar # 11/19
  ```
  - ⛔ **Tek-kelimelik SAP terimi bu evin sözlüğüyle çakışabilir.** `reçete` = playbook tarifi,
    `kusur` = defect. İkisi de PP/QM kancasıydı ve infra turlarında yanlış ipucu veriyordu.
  - ⛔⛔ **DARALTMA = POZİTİF KONTROL BORCU.** *"Artık ateşlemiyor"* TEK BAŞINA yetmez;
    *"gerçek PP/QM talebini HÂLÂ yakalıyor"* da gösterilmelidir. Çapalar **B1-B8** ve
    **SİLİNEMEZ**; `--mutasyon-asiri-dar` sekizini birden düşürür. 19/19 verirse korpus boştur.
  - ⛔ **Ölçüm DOSYA-GREP'İ DEĞİL, GERÇEK KULLANICI PROMPT KORPUSUDUR** — hook
    `UserPromptSubmit`e bağlıdır. Transcript'lerden `type=="user"` mesajları çıkarılır
    (`utils.claude_paths.transcript_dizini`), eski↔yeni regex AYNI korpusta yan yana koşulur.
    Dosya-grep'i yalnız bir göstergedir.
  - ⚠ **FP vektörünü GERÇEK BİÇİMDE yaz:** eski `\breçete` diyakritik-bağımlıydı ⇒ ASCII
    "recete" içeren bir FP vektörü fix-ÖNCESİ de ateşlemez = **TRIVIAL YEŞİL** (ilk taslakta
    tam bu oldu; mutasyon altında yine PASS verdi).
  - ⚠ **Mutasyon yer-tutucusu `r"|"` OLAMAZ** — boş alternatif regex'i HER ŞEYE eşletir;
    "aşırı-dar" sanılan mutasyon "aşırı-geniş" olur ve ölçüm tersine döner.
  - ⛔ Kapsam dışı (ayrı karar): tetiğin kendisi (*"infra turu geliştirme talebi sayılıyor"*)
    ve skill'in `DO NOT USE FOR` listesi — **İPTAL değil, ERTELENDİ**.
  - ⓘ **Ölçülmüş ama DOKUNULMAMIŞ komşu FP'ler** (aynı sınıf, ayrı karar): PP'de kalan 90
    ateşin **62'si `\bBOM\b`** (= Byte Order Mark, evin PowerShell-BOM tuzağı), 18'i
    `yönlendirme`, 8'i `routing`; QM'de kalan 6'nın 4'ü `kalite kontrol` (= belge kalite
    kontrolü). `BOM` tek başına `reçete`den (51) DAHA BÜYÜK bir FP kaynağıdır.

## B6 — post_validate
- HIZLI_KUME 5 sınıf → hızlı-tur; **tablo-DIŞI → TAM tur** (hızlıya düşerse fail-open'a kaydı).
- Türkçe alt-validator çıktısı relay'de bozulmamalı (capture encoding).

## B7 — recall_inject + build_recall_index
- P: "classrun derdi" → PATTERN#19 · RAP-sorgusu → 3-ders · "validator/hook" → infra-howto ilk-sıra.
- N: kısa-prompt sessiz · bozuk-indeks exit-0 (fail-open) · alakasız sessiz.
- ~~`recall_inject` için fixture bilinçli YOK~~ → **Q287 (2026-09-12): ikisinin de korpusu
  `tests/fixtures/recall_index_ozetsiz`** (sahne 1 MEMORY.md · sahne 2 hub · sahne 3 hook tazeleme,
  gerçek hook CLI'si + hook_shim'in runpy ortamı + 6 eşzamanlı süreç). Sentetik-payload reçetesi
  (howto-sistem-denetimi §3) skorlama için geçerli kalır.
- ⭐ **AYRIŞTIRMA + TAZELEME SÖZLEŞMESİ — bu iki dosyaya dokunmadan önce oku:**
  ```bash
  python tests/run_battery.py recall_index_ozetsiz   # taban + 18 mutasyon kipi TEK komutta
  python tests/fixtures/recall_index_ozetsiz/run.py  # yalnız taban
  ```
  Kip başına düşmesi beklenen vektörler kanonik olarak `infra-changelog.md` Q287 satırında (burada
  tekrarlanmaz). Eski koddaki kırmızılığı yeniden üretmek: `git archive <taban> scripts` → ayrı
  ağaç + yeni `run.py` o ağacın `tests/fixtures/recall_index_ozetsiz/`ine kopyalanır.
  - ⛔ **Kaynak = `MEMORY.md` + `_indeks-*.md` HUB'ları; hub'lar KAYIT DEĞİLDİR** (H3). İki biçim:
    `[Başlık](x.md) — öz` ve `[[slug]] — öz` (H1/H2). Link, liste satırında OLMAK ZORUNDA DEĞİL (H8).
  - ⛔ **Yetim geri-düşüşü mutasyonları MASKELER**: hiçbir indekste geçmeyen dosya description'dan
    YİNE kayıt olur → geri-düşüş/kapsam mutasyonlarını yalnız **P7** (başlık linkten) + **C7**
    (`yetim=0`) öldürür (ilk koşuda bunlar yokken 16/16 KAÇTI). Bu iki vektör SİLİNEMEZ.
  - ⛔ **Tazeleme senkron, kilitli, sessiz**: T1 (YOK → aynı prompt'ta üretim) · T2/T2b (BAYAT) ·
    T3 (taze → üretim YOK) · T4/T4b (canlı kilit → atla; indeks yoksa sessiz exit 0) · T5 (ölü kilit)
    · T6 (hata → status HATA + stderr, stdout boş) · **T10 (stdout yalnız hook JSON'u)** · T8 (eşzamanlı).
  - Canlıda durum: `<proje>/.tmp/recall-index.status` (zaman · tetik · sonuç · kayıt · hub · yetim · ms · hata).
    `sonuc=HATA` ya da eski `zaman` = tazeleme çalışmıyor; indeks dosyasının VARLIĞI kanıt değildir.
- ⭐ **OTURUM-İÇİ TEKRAR BASTIRMA (K1) + ajan-mesajı süzgeci → B66.**
- ⭐ **SKORLAMA AYARI (Q290) — `ESIK`/tavan/ağırlığa dokunmadan önce oku:** korpus SAHNE 4 (G*).
  - ⛔ **Fixture yeşili ayarın doğru olduğunu GÖSTERMEZ** — ayar kararı yalnız **gerçek prompt örneklemi +
    kör etiket + ayrı bekletme örneklemi** ile verilir; ölçüm yöntemi ve eğri `infra-changelog.md` Q290'da.
    Aynı örneklemde hem ayar seçip hem ölçmek aşırı uyumdur.
  - ⛔ "Gürültü" satırını düşüren her ayarda **düşen ALAKALI satırları ayrıca say** — Q290'da en sezgisel
    aday ("en az 2 ayrık token") alakalı satırlı prompt'u yarıya indirdi, precision'ı artırmadı.
  - ⛔ Tavan **ORAN + TABAN**'dır: saf oran küçük indekste her token'ı keser (`--mutasyon-taban-yok`
    sahne 3'ün T* vektörlerini de düşürür), mutlak N büyük indekste içerik kelimesini keser (G4).
- (tarihçe) **MEMORY.md AYRIŞTIRMA SÖZLEŞMESİ (2026-08-21)** — aşağıdaki maddeler geçerliliğini korur:
  - ⛔ **Ayraç deseni `\s*` OLAMAZ** — `\s` satır sonunu kapsar ve özetsiz bir satır bir
    SONRAKİ satırın metnini `oz` diye yutar (kayıt VAR ama özeti BAŞKA DERSE ait).
    Canlı `MEMORY.md`'de mevcut 90 kaydın **42'si** böyleydi. Doğrusu `[ \t]*`. Çapa: **C6**,
    yalnız `--mutasyon-satirasan` altında düşer.
  - ⛔ **Kaynak yoksa UYDURMA yok**: frontmatter yok / `description:` yok / dosya diskte yok
    → **kayıt da yok**. Çapalar **N1/N2/N3**; `--mutasyon-uydur` bunları sınar.
  - ⛔ **Kapsam `^- \[` DEĞİLDİR**: canlı indekste en değerli dersler `- ⭐ [...]` / `- ⛔ [...]`
    biçimindedir ve dar desen onları GÖRMEZ; bir satırda birden çok link olabilir. Çapalar
    **P2/P3/P5**; `--mutasyon-dar-desen` bunları sınar.
  - ⛔ **`anahtar` formülü (`baslik×3 + oz`) DEĞİŞMEZ** — kapsam açılır, skorlama açılmaz (**C3**).
  - Ölçüm hermetiktir: `CLAUDE_CONFIG_DIR` ile `~/.claude` yönlendirilir ve **gerçek CLI**
    koşulur (kod ≠ kablolama). Kanonik sayılar: `governance/infra-changelog.md` (bu bölümde
    tekrarlanmaz — iki yerde yaşayan rakam bayatlar).
  - ⛔ Mutant **derlenmiyorsa** koşucu **exit 2 / DOGRULANAMADI** verir: *"KURULAMADI ≠ KAÇTI"*.

## B8 — watchdog_launch (spawn nudge'ları) / pre_compact / post_tool_failure / instructions_log / radar_check
> ⛔ **2026-08-29: SAP watchdog DAEMON mekanizması KALDIRILDI** (kullanıcı kararı —
> `governance/removed-controls.md`). `watchdog_daemon.sh` + `watchdog_stop.py` **YOK**;
> `watchdog_launch` yalnız **dört nudge dalı**dır ve söylenecek şey yoksa **stdout BOŞ**tur.

- **DONDURMA TEYİDİ dalı (2026-09-06):** ateşleme ölçütü **METİN DEĞİL DETERMİNİSTİK ALAN** —
  `tool_input.subagent_type ∈ _INCELEYICI_ROLLER` **VE** `prompt`ta 32-hex md5. ⛔ *"brif bir
  inceleme/gate brifi gibi mi görünüyor"* diye **ÖLÇME**: bu hook'ta metin-tahmini eden iki
  kanca (`T3-KİMLİK`+`DEPLOY`) **precision 0** ile kaldırıldı (`removed-controls.md`); tetik
  kardeş `_agent_type_tuzagi` gibi payload alanıdır. ⛔ **Bastırıcı EKLEME:** *"donduruldu"*
  kelimesi teyidin kanıtı DEĞİLDİR (`BUG_GATE_READY` md5 taşır ve teyit gibi görünür);
  ölçüldü — ateşleyen 55 brifin **32'sinde (%58,2)** bu dil zaten yazılıydı ve vakalar yine oldu.
  Bir bastırıcı, D2'nin *"hedefle TERS korelasyonlu bastırıcı"* hatasını tekrarlardı.
  **Gürültü tabanı: %6,51 ateşleme / 845 gerçek brif** (ev bandı %13,9'un altında).
  FP çapası şart: üretici roller (`backend-expert`/`adt-gateway`/`frontend-expert`) SESSİZ ·
  md5'siz `bug-expert` SESSİZ · **40-hex git SHA'sı md5 sayılmaz** (hex-dışı sınır çapaları,
  yoksa desen SHA'nın içinden 32 karakter keser) · alan yok/yanlış tip → sessiz + exit 0.
  Mutasyonlar: `--mutasyon-dondurma` (kablolama) · `--mutasyon-dondurma-rol` (**gevşetme yönü**).
  Korpus: `prior_art_kb01` D-bloğu.
- ⭐ **KORPUS ÜRETİMİ (ateşleme/precision ölçmek için — yeniden üretilebilir):** brifler
  `<CLAUDE_HOME>/projects/<slug>/*.jsonl` içindeki `tool_use` bloklarından çıkarılır:
  `name in ("Agent","Task")` → `input.{prompt,subagent_type,name}`, `len(prompt) >= 400`,
  `(subagent_type, prompt)` ile tekilleştir. 2026-09-06 ölçümü: 925 jsonl / 345.253 satır →
  **845 tekil brif**. ⛔ **KORPUS COMMIT EDİLMEZ** (müşteri/proje içeriği taşır) — yalnız
  YÖNTEM burada yaşar; yerel scratchpad'e üretilir. Yöntemin kanonik atası:
  `governance/research/q5-is-turu-olcumu-2026-08-22/olcum.py` docstring'i.
- ⚠ **MATCHER'I DA ÖLÇ, koda bakmakla yetinme:** canlı matcher `PreToolUse`/**`Agent`**
  (4 kurulu projenin dördünde de; `settings.template.json` ile aynı). `Task` **kablolu
  DEĞİLDİR** ⇒ ateşleme oranını `Task` brifleriyle şişirme. 2026-09-06'da korpusta `Task`
  brifi **0** çıktı, oran etkilenmedi (846 `Agent` brifinde 55 = %6,50).
- ⛔ **EMİT TUPLE'I SATIRINI DEĞİŞTİREN HER TUR** (`for _f in (...)` — `_ek_notlar`), o satıra
  çapalanan **tüm** mutasyon kiplerini yeniden koşmak zorundadır. 2026-09-06'da 4. dal
  eklenince `--mutasyon-agent-type` çapası bayatladı ve kip **rc=2 `[DOGRULANAMADI]`** verdi
  (doğru davranış: sessizce yeşil geçmedi). Batarya: `python tests/run_battery.py prior_art_kb01`.
> Aşağıdaki daemon reçetesi **koşulmaz** (kaldırma kaydına çevrildi).
- **watchdog_launch brifing eksenleri (2026-08-19):** `[PRIOR-ART / KB-01]` ateşleme ölçütü **metin değil arama**: brifingde adı geçen + `scripts/`te var olan script, `playbook/`de ≤2 dosyada geçiyor ve o dosyalar brifingde ANILMIYOR. ⛔ *"atıf var mı"* diye ölçme — gerçek korpusta brifinglerin **%98,6'sı** zaten yol atfı taşır (trivial yeşil). Gürültü tabanı: **%13,9** ateşleme / 570 brifing, medyan 1 ms. FP çapası şart: reçete zaten anılmış · var-olmayan script adı · >2 reçetede geçen genel araç · <400 karakter. Fail-open yasağı iki çapa ister (dizin-yok + bozuk-payload → `KOSMADI`). Notlar **TEK emit yolundan** geçer (2026-08-29: daemon dalı kalkınca dört dal bire indi; ~~*4 emit yolunun hepsinde*~~ hükmü tarihseldir). Korpus: `prior_art_kb01`.
- ⛔⛔ **D2 KURATLI KANCALAR (`T3-KİMLİK` + `DEPLOY`) — EKLENDİ ve AYNI GÜN GERİ ALINDI
  (2026-08-21). Bu blok artık bir REÇETE DEĞİL, bir KALDIRMA KAYDIDIR.**
  `tests/fixtures/brifing_lint_d2/` **YOKTUR** (kaldırıldı) — buradaki eski koşum satırları
  (`18/18` · `--mutasyon-kimlik` · `--mutasyon-deploy` · `--mutasyon-fren`) **koşulmaz**.
  Kanonik gerekçe: **`governance/removed-controls.md`** + `infra-changelog.md`
  *2026-08-21 (akşam)* satırı. Burada yalnız **`_brifing_lint`'e eksen eklemeden önce**
  okunması gereken ders durur:
  - ⛔⛔ **ATEŞLEME ORANI TEK BAŞINA KABUL ÖLÇÜTÜ DEĞİLDİR.** Bu iki kanca *"%4,8 + %5,3 =
    bant altı ✅"* diye kabul edildi ve **precision 0** ile merge edildi: 609 gerçek brifte
    `T3-KİMLİK` 30 ateşlemenin **30'u salt-okur**, `DEPLOY` 32 ateşlemenin **0'ı** gerçek
    deploy işi. Ateşlenen *oran* doğruydu, **ateşlediği şey** değil.
  - ⭐ **YENİ KABUL ÖLÇÜTÜ — ÜÇÜ BİRDEN:** ateşleme **<%13,9** (ev bandı gürültü tabanı)
    **VE** precision **≥%70** **VE** recall **≥%50**. Aleti hazır:
    `governance/research/brifing-lint-olcum-2026-08-21/precision_harness.py`
    (yer-gerçeğini brifin METNİNDEN değil **rol + açık beyandan** türetir; tartışmalı
    vakaları `AMBIVALENT` kovasına alıp paydadan çıkarır — ölçüm kendi lehine oynamaz).
  - ⛔ **BASTIRICI DESEN, HEDEFLE TERS KORELASYONLU OLABİLİR — asıl ders bu.** `fren`
    deseni çıplak `DOKUNMA` içeriyordu; o kelime **gerçek yazma briflerinin** kapsam-sınırı
    cümlesidir (*"başka dosyaya dokunma"*) ⇒ tam da hedef sınıfı susturuyordu. Yeni bir
    bastırıcı yazarsan onu **hedef sınıfta ve karşıt sınıfta AYRI AYRI ölç**.
  - ⛔ **Kimlik regex'inde `\d` DEĞİL `\d+`**: `-?\d` ⇒ `D-R42`→`D-R4`, `BT-05`→`BT-0`;
    üretilen not **var olan ama alakasız** bir kararı adlandırır (sessiz yanlış-atıf).
  - ⛔ **Fixture'ın YEŞİL olması "bakıyor" demek değildir.** `brifing_lint_d2` **18/18**
    yeşilken kaldırıldı: vektörleri SENTETİK'ti ve tek FP çapası *"fren YAZILMIŞ → sessiz"*
    idi; gerçek korpusta hiçbir salt-okur brifi o dili kullanmıyor ⇒ **kontrol koştu ama
    BAKMADI**. Yeni korpusta FP çapaları **gerçek korpustan çekilmiş** briflerle kurulur.
  - ⛔ Genel arama-tabanlı memory-nudge **ELENDİ, yeniden önerme**: evin kendi `recall_inject`
    skorlayıcısı ajan briflerinde **%100** ateşleyip hedef dersi **0/7** getiriyor (PLAN §8.1).
  - Notlar **ASCII** yazılır (komşu lint notlarıyla aynı konvansiyon, C-ENC-01) ve çapa **ham
    stdout'ta değil çözülmüş `additionalContext`te** kurulur (`ensure_ascii=True`).
  - Kanonik oranlar `governance/infra-changelog.md`'dedir; burada TEKRARLANMAZ.
- ⛔⛔ **DAEMON REÇETESİ KALDIRILDI (2026-08-29) — bu satır artık bir REÇETE DEĞİL, KALDIRMA KAYDIDIR.**
  Eski hükümler (*probes-yok → yalnız reach · kopuklukta 1 alert (edge) · daemon URL-yoksa
  graceful-exit · launcher proje-kökünü ARG'la geçirir*) **koşulmaz**: `watchdog_daemon.sh` ve
  `watchdog_stop.py` **silindi**. Yerine koşulacak reçete:
  - **KALDIRMANIN KENDİ ÇAPASI:** `python tests/fixtures/prior_art_kb01/run.py` → **22/22**;
    `--mutasyon-daemon-geri` → **21/22** (düşen TEK vektör **P4**). P4 şunu ölçer: hook
    `.tmp/claude_watchdog` **YARATMAZ** · çıktıda **`[WATCHDOG]` izi YOK** · nudge yine çıkar.
    ⛔ Mutasyon *reddedilen tasarımı ENJEKTE eder* (taban artık daemon'suz olduğu için
    `git show <sha>` ile geri alınacak bir taban YOK) — bu çapa olmadan P4 trivial-yeşildir.
  - **SESSİZLİK SÖZLEŞMESİ:** söylenecek not yoksa **stdout tam BOŞ** (eskiden her spawn'da en az
    bir `[WATCHDOG]` satırı basardı). 3.bağlam: proje kökünden `python scripts/hook_shim.py
    watchdog_launch` (gerçek `runpy` yolu) → kısa brifte stdout `''`, exit 0.
  - **ENVANTER KAPILARI:** `check_settings_template_sync` → *"↔ 16 hook script senkron"* ·
    `check_rule_gate_coverage` → `OK=16 · UNDECLARED=0` (hook'un `# ENFORCES:` beyanı
    **boş bırakılamaz** — envanter-güdümlü tarama UNDECLARED verir; id artık `C-SPAWN-01`).
  - ⛔ **YENİDEN AÇMA ÖLÇÜTÜ:** idempotentlik (süreç-kimliği/kilit — heartbeat tazeliği DEĞİL) **VE**
    popup yaşam-döngüsü (kim kapatır) **VE** aksiyon sahibi (alert'i kim okur, ne yapar).
    Üçü de gösterilemeden açılmaz (`removed-controls.md` 2026-08-29).
- pre_compact çıktısı `systemMessage` (additionalContext ŞEMA-GEÇERSİZ — canlı-kanıtlı).
- post_tool_failure: fail-payload'da merdiven(+5b infra-satırı) · başarıda sessiz.
- **post_tool_failure PostToolUseFailure olayı (2026-11-19, Q411):** exit≠0 kabuk komutu ve hata dönen
  MCP aracı YALNIZ bu olaya gider. Payload'da `tool_response` YOKTUR; metin üst düzey `error`dadır
  (kabukta ilk satır `Exit code N`, çıktı karışık, ortadan kesilebilir) + `is_interrupt`. ⛔ Fixture
  payload'ını resmî şemadan kur (`hook_event_name` · `error` · `is_interrupt` · MCP'de `mcp_server`);
  `tool_response`'lu bir "hata" payload'ı bu olayı ÖLÇMEZ (2026-08-14 korpusu boşluğu tam bu yüzden
  görmedi). Çıktının `hookEventName`'i koşan olayın adıdır (O1). Kabukta iki kapı aynen geçerli:
  `grep … push_object.py` exit 1 ile kapı-1'i geçer, sessizliği kapı-2 taşır (FN3). Kablolama da korpusta
  ölçülür (K1: şablon eşleyicisi Bash · PowerShell · sap-adt'yi tutar, Write/Read'i tutmaz). Korpus:
  `post_tool_failure_bash` → **27/27**. Altı kipin her biri İLAN ettiği vektörleri düşürür; sapma exit 2,
  kurulamadı exit 3: `kapi1` N2/N4 · `imza` N5/FN2 · `olaybash` F1/F2/F3/F5/C2 · `olaymcp` FM1/FM2/C3 ·
  `olayadi` O1 · `kablo` K1. Bağ eklenince kardeş envanterler de değişir: C-TPL-01 `GECERLI_OLAYLAR` ·
  `check_rule_gate_coverage._TOOL_OLAYLARI` · `kanca_kablolama` bağlantı sayısı (U2/M1d/C3).
  ⚠ `atc_p1_sonuc --mutasyon-stdin`, ortamda `PYTHONUTF8=1` varken KAÇAR (UTF-8 kipi stdin'i zaten
  UTF-8 okur, mojibake doğmaz). Bu tur kendi değişikliğinin etkisi olmadığını `env -u PYTHONUTF8` ile ayırdı.
  **Canlı tetik testi (lider; kod ≠ kablolama):** proje `.claude/settings.json`'a bağ geldikten
  (`team_setup --tazele-settings`) sonra YENİ oturumda, komut metninde SAP aracı adı geçen ve exit 1 dönen
  zararsız bir komut koş: `python -c "import sys; print('HTTP 423 InvalidLockHandle - is not locked'); sys.exit(1)" # push_object.py`.
  Araç sonucunun yanında merdiven görünmeli. Kontrol grubu: aynı komut `sys.exit(0)` ile (PostToolUse
  yolu, merdiven yine görünür) ve SAP adı geçmeyen bir exit 1 komutu (sessiz kalmalı).
- **post_tool_failure ATC P1 SONUÇ ekseni (2026-08-21):** tetik **yapısal alan** — `priority_1_count > 0` ya da `must_fix: true`. ⛔ `findings[]` içindeki `priority` değerlerini ya da mesaj METNİNİ tarama (aynı doktrin: "client_log PROSE'u taranmaz"); ⛔ `other_priority_count` tek başına ASLA konuşturmaz (Prio 2/3 ev politikası gereği kapsam dışı); ⛔ hook politikayı ÜRETMEZ — aracın `policy` alanını TAŞIR, yoksa UYDURMAZ. **Çapa AŞAMASI ÖNEMLİ:** hook `json.dumps` varsayılanıyla basar (`ensure_ascii=True`) ⇒ HAM stdout'ta Türkçe substring aramak **sahte-KIRMIZI** verir; çapa daima çözülmüş `additionalContext` üzerinde kurulur. Hook stdin'i **ham byte** okur (`hook_shim`'in UTF-8 çevirimi `sys.stderr.encoding` KOŞULUNA bağlı ⇒ garanti değil) — bu değişmezin kendi mutasyonu vardır. Korpus: `atc_p1_sonuc` → **22/22**; dört mutasyon: `sayi` 18/22 · `bayrak` 20/22 · `esik` 19/22 · `stdin` 21/22. Eksenin GİRDİSİ `mcp_servers/sap_adt/tools/query.py::adt_atc_check` yanıt şeklidir: alan adı ya da `policy` metni değişirse eksen **sessizce boşalır** (HARİTA'da o dosya da korpusa bağlıdır).
- instructions_log: 10-eşzamanlı → 10-tam-satır; `SEMA-DEĞİŞTİ` görürsen CC-şeması değişti (sessiz `? ?`e dönme).

## B9 — run_all + validator ailesi
- `--quick` süresi: **sabit sayıya değil ŞEKLE bak** — `IX_VALIDATOR_WORKERS=1` seri = paralel **bayt-eş**; 3-koşum bayt-eş. (Sayı bayatlar: 07-31 ölçümü 2,5sn idi; 08-01 tabanı 3,6-3,9sn, V2 uzantı-genişletmesi sonrası 4,3-4,5sn — 52 dosya daha okunuyor. B11 "donmuş sayı" dersinin aynısı.)
- **Bozuk-girdiyle test ZORUNLU:** run_fixture_tests (2026-08-01: 102/102); yeni validator = fixture-çifti de.
- Sınıf-tuzakları: `Path(__file__)`-kök türetme YASAK (project_config kullan; AST-gate yakalar) · `rglob` YASAK → prune'lu walk (SINIF İKİ KEZ yaşandı) · non-ASCII print → `utf8_konsol()` (C-ENC-01) · yeni hook → template-sync (C-TPL-01).
- Yeni gate açılışı: PATTERN#14 (ilk-koşu ölç → taban-sıfırla → HARD).

### B9a — validator ailesi kuyruk-turu (V1-V6, 2026-08-01)
- Altısı tek komutla: `python tests/run_fixture_tests.py` → **102/102** (sayaca değil SATIRLARA bak — mükerrer OZEL_TESTLER satırı sayıyı şişirir).
- MUTASYON ZORUNLU (taban sha `eec3b77`; **HEAD KULLANMA** — commit sonrası HEAD fix'tir):
  `git show eec3b77:scripts/validators/<ad>.py > scripts/validators/<ad>.py` → fixture koş → `git checkout` ile geri al.
  Beklenen: V1 7/17 · V2 8/15 · V3 7/11 · V4 5/11 · V5 9/16 · V6 10/14.
  **0 FAIL görürsen ÖNCE fixture'ın koştuğunu kanıtla** (exit kodu + `2>&1`) — çökme ≠ FAIL.
  📌 YENİ fixture'da bu elle-ezme yerine **fixture-içi `--mutasyon [--ref]`** tercih edilir
  (çalışma ağacı kirlenmez, sayı tekrar üretilebilir) — kurulumu `playbook/howto-infra-fix-proseduru.md` §D2/3.
- ⚠ Mutasyonda GEÇEN vektörler tam da FP-çapaları + kontrol grubu OLMALI. Başkası geçiyorsa iddia sayıya bakıyordur, bulgunun KİMLİĞİNE değil (V1'de yaşandı: `BLOCKER>=1` iddiası eski kodda BAŞKA alandan PASS verdi → check_id+alan-adına çevrildi).
- ⛔ SİLİNMEZ ÇAPALAR: V2 `S3` (`.srvd` naming-glob'unda YOK — `.rules.md` tablo-satırı önkoşul; eklenirse 15 doğru dosya suçlanır) · V5 `N1`/`N7` (core-içi türetilmiş dizinde `.rglob`/`.glob` MEŞRU — geçişlilik taramaya sızarsa 26 FP) · V6 `S3` (`/_[A-Z]` deseni değişmez) · V3 `N4` (`Prior-art: yok` kısa ama meşru) · V4 `N2` (`core/` eşdeğer yazımı).
- Genişletme yaptıysan CANLI ETKİYİ ÖLÇ (PATTERN#14): `CLAUDE_PROJECT_DIR=<proje> python scripts/validators/run_all_validators.py --quick` → taban 0 değilse HARD YAPMA.

### B9b — FS doküman-standardı üçlüsü (DOC-FS-05/06/07, 2026-08-17)
- Tek komut: `python tests/fixtures/fs_docstd/run.py` → **38/38**. Kendi sandbox projesini
  (docs/ + project.yaml + governance/ + validators-local/ + hook_shim + `core` junction'ı)
  temp'te kurar, `finally` ile siler.
- **DOKUZ MUTASYON, hiçbiri diğerini kapsamaz** — hepsi koşulacak; biri tam puan verirse
  korpus O DEĞİŞMEZ için BOŞTUR: `--mutasyon-desen` (A1+A9+A11) · `--mutasyon-katman0` (A2) ·
  `--mutasyon-failclosed` (A6) · `--mutasyon-strict` (A10) · `--mutasyon-esinifi` (A1) ·
  `--mutasyon-baslik` (A11) · `--mutasyon-hook` (B1/B2/B3/B5/B8; **R1-R3 AYAKTA**) ·
  `--mutasyon-express` (X1/X3/X4/Y1; **X5-X9 FP çapaları AYAKTA**) · `--mutasyon-onek` (Y1/Y2).
- **X8/X9 (2026-08-17, canlı ölçümle bulundu):** paylaşılan-infra tespiti üç kollu — ① `/core/`
  junction yazımı ② hook'un KENDİ core'u (`is_relative_to`) ③ **BAŞKA bir core checkout'u**
  (kökünde `CLAUDE.core.md`). ③ olmadan lider ana oturumdan bir core WORKTREE'sini
  düzenlediğinde nudge SESSİZ kalıyordu (② o yolu "dışarıda" görür). X9 çapası şekli aynı ama
  işaret dosyası olmayan ağacın SESSİZ kaldığını ölçer (kör `scripts/validators/` eşleşmesi yok).
- ⛔ SİLİNMEZ FP ÇAPALARI (hepsi ÖLÇÜLMÜŞ bir yanlış-pozitiften doğdu): **A2** temiz FS
  (kapak `| Versiyon | v1.2 |` · başlıksız §1.1 tablosu · §1.3 ilgili-doküman satırı ·
  altbilgi · meşru `L-01/M-02` · ileriye dönük "TS'te canlı ölçülür" · "yazılmıştır") —
  bunlar temizlenemez satırlardır, işaretlenirse gate'in yeşili ERİŞİLEMEZ olur · **A5**
  belgenin KENDİ tanımladığı `H-1` gap ID'sine atıf sayılmaz ama aynı dosyadaki
  "doc-gate M-6" SAYILIR (iç kontrol grubu) · **C4** yalnız büyük/küçük harf değişimi
  "veri kaybı" DEĞİLDİR (Türkçe `İ`.lower() = `i̇` tuzağı; harf standardı T3 ile çakışırdı).
- **Warn-first sözleşmesi (A10):** `--strict` bu gate'te **NO-OP**. `run_all_validators --strict`
  bayrağı tüm validator'lara iletilir; hard'a terfi ADR 0019 §54 gereği AYRI ve bilinçli
  bir karardır. Bulguda exit 1 isteyen tek tüketici hook'tur → `--bulguda-exit1`.
- **Üçüncü değer:** okunamayan dosya = **exit 2** (`[ÖLÇÜLEMEDİ]`), "temiz" DEĞİL (A6);
  `doc_equivalence_check` yol hatası da exit 2 (C3) — eskiden "KAYIP VAR" ile aynı exit 1'di.
- Hook vektörleri GERÇEK giriş noktasından (`hook_shim` + `core` junction'ı) koşar; junction
  kurulamazsa koşucu bunu GÖRÜNÜR bir NOT ile bildirip doğrudan çağrıya düşer (sessizce değil).
- **Y1/Y2 (C-HOOK-01 sınıfı):** nudge metnindeki HER `.md` yolu sandbox proje kökünden
  GERÇEKTEN açılır (metin eşleşmesi değil `is_file()`). `check_hook_injected_paths` yalnız
  `additionalContext` üreten hook'ları görür; **stderr nudge'ları kapsamı DIŞINDADIR** —
  bu iki vektör o boşluğu kapatır. `--mutasyon-onek` ile kanıtlanır.
- **X1-X7 (infra-EXPRESS nudge'ı):** X2 aynı zamanda *erken-return YOK* kanıtıdır (nudge
  susunca akış TRIGGER/HIZLI_KUME'ye devam edip exit 0 verir). X7 komşu-dizin çapası dizin
  YARATMADAN koşar (`resolve()` var olmayan yolu da çözer) — worktree dışına yazılmaz.

## B10 — run_review
- **Tip-haritası tamlığı (en kritik):** her anahtar+eş-anlamlı için `task_for_push()` non-None (None = sessiz-atlama sınıfı).
- Kirli-.bdef → BLOCKER/is_blocker · temiz → PASS · kapsam-dışı prog → task=None (bilinçli).
- SKIP-görünürlüğü: koşmadıysa "PRE-FLIGHT KOŞMADI (sebep)" satırı OLMALI.
- ⭐ **GÖRÜNÜRLÜK SÖZLEŞMESİ (2026-09-04, Q239+Q238):** *"bir gate'in ÜRETTİĞİ hiçbir metin
  raporlama döngüsünde SESSİZCE DÜŞMEZ."* `python tests/run_battery.py reviewer_skip_sozlesmesi`
  → **13/13** (taban **37/37** + 12 kip). Değişmezler: `rc=0` + stderr DOLU → satır `~` işaretli
  ve bulgu metni BASILI (`✓` DEĞİL) · `FAIL` + stderr BOŞ → stdout'a düşülür · `PASS` stdout'u
  **kırpılmaz** · BOŞ ZİNCİR bildirimi **stdout'ta** (`⊘ [KAPSAM]` + `VERDICT: PASS (ZİNCİR YOK…)`
  + `⊘ COORDINATOR: ÖLÇÜM YAPILMADI`). ⛔ **HÜKÜM ÇAPALARI (V18d/V22c): `PASS` + exit 0 DEĞİŞMEZ** —
  bu tur bilgi ekler, hüküm eklemez; `NOT_MEASURED` verdict'i **reddedilmiş** bir tasarımdır (V6).
  ⚠ Ölçüm yaparken: taban sürümünü **scratch'te** koşturma — `VALIDATORS_DIR = Path(__file__).parent`
  olduğu için tüm gate'ler SKIP'e düşer ve sahte "hüküm değişti" üretir; `scripts/` ağacının izole
  kopyası da yetmez (gate'ler ağaç dışı kaynak okuyor). Geçerli kontrol grubu: **aynı dizinde**
  `_` önekli kardeş dosya (`_` = `run_all_validators` keşfinden de hariç), ölçüm sonrası SİL.
- **SKIP sözleşmesi (2026-08-01):** `python tests/fixtures/reviewer_skip_sozlesmesi/run.py` → 37/37
  (kayıt yazıldığında 11/11 idi; 2026-08-29'da 21, 2026-09-04'te 37).
  Değişmezler: eksik BLOCKER gate → **verdict BLOCKER + exit 1** ("koşmadı" ≠ "temiz"; gate'i
  silmek onu geçmenin yolu OLMAMALI) · eksik WARNING → WARNING/exit 0 · human-mod SKIP'te
  **çökmez ve VERDICT satırını basar** (eski hâli `KeyError: 'stdout'`) · `--json` anahtarları
  `skipped_*`/`failed_*` ile MCP `_reviewer`a taşınır.
  ⚠ **FP çapaları omurgadır:** gate VAR+geçiyor → PASS **ve BOŞ ZİNCİR → PASS**. Boş zincir
  (`dtel_update`, `rap_service_binding`) KAYITLI bir boşluktur; SKIP ile aynı kefeye konursa
  meşru push'lar bloklanır. Kayıtsız eksiklik ≠ kayıtlı boşluk.
  ⚠ Davranış: proje-lokal `check_td_cancelled_fields.py` kurulu DEĞİLSE `struct_creation`
  artık WARNING verir (PASS değil) — kasıtlı görünürlük, bloklamaz.

## B11 — mcp_servers/sap_adt
- Offline: `test_csrf_header_injection` + `test_push_readback_mismatch` + `test_search_objects_type_filter` + import-smoke.
- **READBACK BASELINE TAZELİĞİ (Q271, 2026-09-09):** `python tests/fixtures/aktivasyon_baseline_tazeligi/run.py`
  → **23/23** · MUTASYON (üçü de düşmeli, reddedilen tasarım koda ENJEKTE edilir — `git show`
  kullanılmaz ⇒ sığ klonda/CI'da da koşar): `--mutasyon` **9/23** · `--mutasyon-yalniz-yazim`
  **12/23** · `--mutasyon-yalniz-kiyas` **15/23**.
  **Değişmezler:** `_LAST_PUSHED` baseline'ı **UPLOAD** anında yazılır (`ok` değil — aktivasyonu
  patlayan push SAP'deki kaynağı DEĞİŞTİRİR) · kayıt `ts`/`sira`/`binding`/`aktive`/`belirsiz`
  taşır · KIRMIZI iddia (`content_mismatch`) yalnız baseline kıyasa uygunsa kurulur; başka
  binding ya da belirsiz kaynak → **üçüncü değer** (`content_verified: null` + `content_probe`) ·
  `content_probe` altı sonucu AYIRT EDER (üç `None` yolu tek değere çökerse ayrım kaybolur).
  ⛔ **Kontrol grubu satırları SİLİNMEZ** (aksi hâlde fix bir "kapı susturma"ya döner):
  V4a gerçek uyuşmazlık hâlâ blocker · V4b upload-only baseline'la da yakalanır · V5e belirsiz
  kayıtta eşitlik hâlâ yeşil · V5f upload'ın olmadığı BİLİNEN yolda belirsizlik SAYILMAZ ·
  V8b ad-çarpışmasında (aynı ad ddls+bdef) kaydı olmayan tip için iddia ÜRETİLMEZ.
  ⚠ Koşucu çıktısına ikinci bir `N/M` sayısı yazma — `run_battery` skoru SON eşleşmeden okur.
- **YAZMA HÜKMÜ DÜRÜSTLÜĞÜ (Q278 + Q273, 2026-09-13):** `python tests/fixtures/yazma_hukmu_durustlugu/run.py`
  → ⚠ **güncel skorlar B46'dadır** (korpus 2026-09-13'te Q292/Q293 kardeşleriyle 26 → 53 oldu); bu satırdaki sayılar Q278/Q273 turunun
  tarihsel ölçümüdür: **26/26** · MUTASYON: `--mutasyon` **12/26** · `--mutasyon-publish` **17/26** · `--mutasyon-postcheck` **21/26**
  · ESKİ KOD: `--taban-dosya <git show 6047fa2:…/atom.py>` **12/26**.
  **Değişmezler:** `adt_publish_service` hükmü **gövdedeki `SEVERITY`**'den kurulur, HTTP kodundan değil.
  `ERROR` → `ok:false, published:false` · tüm `OK` → `ok:true` · SEVERITY yok ya da tanınmayan değer →
  `ok:false, published:None` + `publish_notice` "ÖLÇÜLEMEDİ" (belirsiz gövde başarı SAYILMAZ).
  Ayrıştırıcı zarftan bağımsızdır (yerel etiket adı; kırpılmış gövdede regex yolu).
  `adt_push_source` post_check'i push `ok`'unu yalnız BLOCKER / tanınmayan verdict / blocker_count>0 ile
  düşürür; WARNING `post_check.unmeasured|warnings` + `post_check_notice` ile görünür kalır.
  ⛔ **Kontrol satırları SİLİNMEZ:** P2 (OK gövdesi hâlâ başarı) · P5 (HTTP 500) · P8 (guardrail POST'tan önce) ·
  R3/R4/R4b (BLOCKER / tanınmayan verdict / WARNING+blocker hâlâ `ok:false`) · R5/R5b · R6.
  ⚠ Başka bir fixture `adt_publish_service`'i sahte bir 200 ile koşturuyorsa sahte gövde **`SEVERITY=OK` taşımalı**.
  Hükümsüz gövde (`<ok/>`) artık "ölçülemedi"dir. Ölçüldü: `dogrulama_kosamadi` R4 bu yüzden kırıldı ve düzeltildi.
  🔴 Gerçek publish zarfı repoda ham kayıtlı değil (DOĞRULANAMADI). İlk canlı publish'te `body`'yi fixture'ın
  `_zarf` şekliyle karşılaştır; farklıysa vektöre gerçek gövdeyi ekle.
- **ÜÇ-DEĞERLİ DOĞRULAMA (2026-08-01):** `python tests/fixtures/dogrulama_kosamadi/run.py` → **32/32**.
  Değişmezler: silme-readback okunamazsa `delete_verified: null` (**true DEĞİL**) · push readback
  koşamazsa `readback_verified: null` + `readback_notice` (ama `ok` DÜŞMEZ — aşırı-sıkılaşma çapası) ·
  bozuk XML'de `where_used`/ATC/inactive **istisna atar** (boş liste = "temiz" DEĞİL) · `csrf`
  SystemExit ATMAZ (tool `ok:false` döner) · paket-ucu fallback'inde `package_verified:false` +
  `scope_verified:false`. Kontrol grubu satırları (404→verified true, geçerli-boş XML→[],
  biçim-farkı→true, nodestructure→verified true) **silinmez**.
- Profil fail-closed: profil-boz → tools/list yalnız `ping`. ⚠ **Sayı REÇETEDE DONMUŞTU**
  ("19/18/1" = 2026-07-10 ölçümü; yüzey o gün 19 tool'du). 2026-08-01 ölçümü: **s4_private 30 /
  btp_abap 29 / profilsiz 1**. Sabit sayıya değil ŞEKLE bak: `s4_private = btp_abap + 1`
  (`adt_transport_list`) ve profilsiz = yalnız `ping`. ⚠ Ölçüm harness'i: `server.py`'ı import
  etmek TEK BAŞINA yalnız `ping` verir (`_register_all()` `main()` içinde çağrılır) — bu tuzağa
  düşülüp "profil matrisi çöktü" sanıldı; doğrusu `import server; server._register_all()`.
- Varlık-sondası değişmezi: silinmiş-obje → where_used **count-anahtarı DÖNMEZ** (OBJECT_NOT_FOUND).
- unit_run 0-test görürsen ÖNCE KONTROL-GRUBU (SE24); inactive_objects çıktısında `stale_deleted`+`tadir_check` OLMALI — `FAILED`'da "silinmiş değil" VARSAYMA; ⛔ TADIR-DELFLAG satırları silinmez.
- **ABAP KOŞTURAN TOOL AİLESİ — İKİ KAPI (2026-08-28, C-08):**
  `python tests/fixtures/unit_run_guard_riski/run.py` → **11/11 + 5 mutasyon**, exit 0.
  Değişmezler: `adt_unit_run` · `adt_syntax_check` · `adt_classrun` · `adt_post_shell`
  **DÖRDÜ DE** `require_customer_namespace` **ve** `require_writable_tier` çağırır (G3 AST
  çapası — vaka değil SINIF) · kapılar **HTTP'den ÖNCE** (G1b: guardrail dönüşünde POST
  sayısı **0**) · `testRiskLevels` **varsayılan `harmless`**, `dangerous`/`critical` yalnız
  `allow_risky_tests=True` ile · `method_count == 0` + kapalı bant → `risk_notice`
  (⛔ bant AÇIKKEN uyarı YOK — alarm yorgunluğu çapası, R3b silinmez).
  ⚠ `risk_levels`/`risk_notice` alanlarını kaldıran bir "sadeleştirme" bu ekseni **boşaltır**:
  "0 test" ile "0 HARMLESS test" yeniden ayırt edilemez hâle gelir.
  🔴 DOĞRULANAMADI: bandın kapanmasının **canlı** test sayısına etkisi ölçülmedi (fixture
  SAP'ye bağlanmaz). İlk canlı kullanımda `method_count`u SE24 kontrol grubuyla kıyasla.
- **GREP KAPSAM MUHASEBESİ (2026-08-28 C-04 · genişletildi 2026-09-04 Q206/Q106①/Q226):**
  `python tests/fixtures/grep_kapsam_gorunurlugu/run.py` → **21/21 + 7 mutasyon**, exit 0.
  Değişmezler: kapsamdan düşen her obje `skipped_objects` içinde **ad + sebep** ile döner
  (`type_filtered` · `type_unsupported` · `max_objects` · `read_failed` · `not_readable` ·
  `source_empty`) · FUGR okunduğunda `partial_objects: fugr_skeleton_only` (playbook
  `adt-fugr-functions.md §4.1`) · `coverage_complete` **ayrı eksendir**, `scope_verified`in
  anlamını DEĞİŞTİRMEZ (N1/N2 çapaları; `dogrulama_kosamadi` R5 ile birlikte okunur) ·
  tam kapsamda **uyarı YOK** (K2b).
  ⛔ Sebep sınıfları **uydurulmaz**: yeni bir sebep eklemeden önce playbook'ta ölçülmüş
  körlüğü göster (kaynak: `adt-fugr-functions.md §4/§4.1`, `lessons-learned` #19/#20, Q106).
  ⭐ **2026-09-04 eklenen eksen — İKİ GİRİŞ DALI, TEK TİP SÖZLÜĞÜ (K6/K6b/K6c · K7 · N4 · N5):**
  yukarıdaki muhasebe `package=` dalında koşuyordu, `objects=` dalında KOŞMUYORDU —
  tip dizesi ham geçtiği için (`"…:FUGR"` → `at="fugr"`) iskelet muhafızı
  (`at == "functiongroup"`) tutmuyordu ⇒ `coverage_complete` **sahte-yeşil**,
  `coverage_warning` hiç yok. Değişmezler: `objects=<FG>:FUGR` → `partial_objects` +
  uyarı (K6) · `match_count: 0` **sessiz değil** (K6b, Q226 yüzü) · **dört yazım varyantı**
  (`FUGR`/`fugr`/`FuGr`/`functiongroup`) aynı hüküm + `adt_get`e **kanonik** tip gider (K7) ·
  bilinmeyen tip (`func`) **yeniden adlandırılmaz** (N4 — aşırı-geniş `normalize_object_type`
  fix'ini kırmızı yapar) · iki dal aynı FUGR için **aynı hüküm** (N5).
  ⛔ Normalizasyon **TEK NOKTADADIR** (`_grep_tip_normalize`); muhafıza ikinci bir eşanlamlı
  kontrolü (`at in ("functiongroup","fugr")`) EKLEME — M6'yı körleştirir (savunma-derinliği
  mutasyonu kaçırtır).
  📌 **Taban kırmızılığı ölçüldü (yeniden üretilebilir):** `git show 2c5a24b:mcp_servers/sap_adt/tools/query.py`
  çıktısını bir dosyaya yazıp fixture'ın `korpus(<o dosya>, "taban")` fonksiyonuna ver →
  **16/21 PASS, 5 FAIL** (`K6 · K6b · K6c · K7 · N5`); FP çapaları (K1-K5 · N1-N4 · N5b)
  tabanda da **YEŞİL** kalır — yani beş FAIL gürültü değil, ayırt edicidir.
  ⚠ ÖLÇÜM ALETİ NOTU: `object_types` filtresi `_GREP_TYPE_MAP` kontrolünden **ÖNCE** koşar —
  `type_unsupported` dalını ölçmek için filtreye o tipi (ör. TABL) **eklemek** gerekir; yoksa
  iki farklı sınıf tek sebebe (`type_filtered`) düşer ve dal ölçülmemiş kalır.
- **DDIC okuma-yolu (2026-08-09):** `python tests/fixtures/ddic_okuma_yolu/run.py` → **31/31**, exit 0.
  Değişmezler: `table`/`structure` → `/sap/bc/adt/ddic/{tables|structures}/<ad>/source/main`
  **düz DDL** · `dataelement`/`domain`/`tabletype` → XML yolu ve `/source/main` **HİÇ istenmez**
  (o uç bu üç tipte 404 verir → obje YANLIŞLIKLA "yok" görünür) · `adt_get` ile `sap_sync_pull`
  **AYNI** sınıflandırmayı çağırır (tek kaynak: `object_types.ddic_read_mode`) · 404 → `exists:false`
  **ama log'da 404 kanıtı** · 500 → yokluk BEYAN EDİLMEZ · 200+boş gövde → `source_empty`+uyarı.
  ⛔ Yeni bir tipi DDL-uçlu ilan etmeden önce **canlı ölç** (en az bir Z + bir STANDART obje;
  ayrım tipe bağlıdır, Z-olmaya değil). Tip kümesi `scripts/object_types.py`dedir — `atom.py`ye
  ya da `sap_sync_pull.py`ye YEREL KOPYA yazma (fixture AST çapası bunu yakalar; ayrışan iki
  kopya bu kusurun kökündeydi).
  ⚠ Kümeler DÜZ set literali kalmalı (`frozenset(...)` DEĞİL): `reviewer_tip_kapsam` onları
  `ast.literal_eval` ile okur ve çağrı ifadesini çözemez → "tablo okunamadı" FAIL'i verir.
- struct-create sonrası koşulsuz içerik-verify ("activated" shell'i maskeleyemez).
- Canlı-yazma testleri: yalnız gateway + throwaway-Z; eşzamanlı-gateway varken KOŞMA.
- **Tier (ADR 0010) FAIL-CLOSED:** `python tests/fixtures/tier_fail_closed/run.py` → 24/24, exit 0.
  Değişmezler: tier-satırsız `.conn_adt` → `UNKNOWN` (**DEV DEĞİL**) → mutasyon RED ·
  `ADT_SAP_TIER_OLD=DEV` tuzağı (gerçek satırdan ÖNCE **ve** SONRA) tier'ı GASP EDEMEZ ·
  `require_writable_tier(None|"")` REDDEDER (ikinci fail-open katmanı geri gelmesin) ·
  UNKNOWN'da hassas-OLMAYAN okuma SERBEST kalır (salt-okuma kısıtlanmaz) · statusline
  tier-yoksa `TIER-YOK RO` gösterir. Yeni tier kaynağı eklersen fixture'a satır ekle.
- **Veri/yetki guard'ları (ADR 0011 PII + K-2/K-3):** `python tests/fixtures/veri_yetki_guardlari/run.py` → 57/57, exit 0.
  Değişmezler: hassaslık **normalize aday-kümesinde** ölçülür — `KNA1 AS K` / `kna1 k` /
  `SAPABAP1.KNA1` / JOIN'li ifade / `T000, KNA1` / `I_Customer` / `V_KNA1` **BLOK** ·
  alan-seviyesi guard KABLOLU (`columns=STCD1` ve `SELECT stcd1 ...` → BLOK) ·
  **iki tool aynı kararı verir** (`adt_table_read` ↔ `adt_sql_query` eşdeğerlik satırları —
  ayrışma bu kusurun köküydü, yeni tool eklersen o listeye satır ekle) ·
  `adt_syntax_check` PRD/UNKNOWN'da **RED** + standart objede **RED** + özet satırında
  "read-only" YASAK · `adt_lock_check` çözülemezse `locked: null` (**`false` DEĞİL**).
  ⚠ FP-çapaları (T000 · `T000 AS T` · ZSD001_T_* · TADIR · DD02L · /SCWM/AQUA · DEV
  muafiyeti · açık-onay yolu) **omurgadır** — kaldırılırsa guard günlük okumayı bloklar.
  ⚠ Fixture opsiyonel data_guard API'lerini `dg_cagir()` ile çağırır: doğrudan çağrı eski
  sürümde AttributeError → koşucu çöker → mutasyon **0 FAIL** gösterir ("çökme ≠ FAIL").

## B12 — claude_overlay + team_setup + init_project
- **KIYAS TABANI (2026-08-13, en güçlü kapı testi):** `python tests/fixtures/overlay_kiyas_tabani/run.py`
  → **27/27**, exit 0 *(bu satır 23/23 diyordu; korpus V16-V19 ile büyümüştü ve rakam burada
  bayatlamıştı — 2026-08-13'te koşularak düzeltildi. PATTERN #18-h: aynı sayı iki yerde
  yaşarsa biri bayatlar)*. Değişmez: `fark_raporu` **kopya-ŞİMDİ ↔ en son ÜRETİLEN**'i (manifest
  `uretilen_hash`) kıyaslar — "bugün üretilecek içerik"le DEĞİL. Aksi hâlde core'un her
  commit'i, elle düzeltme sıfırken bile kapıyı kapatır (kurt masalı → `--overlay-onayli`
  refleksi → gate kendi koruduğu şeyi ezer).
  ⚠ **Çapaları SİLME:** V3/V4/V6/V7/V9 (elle düzeltme her biçimde DURDURUR) omurgadır;
  V10/V11 **geriye-uyum** çapasıdır (`uretilen_hash`siz veya bozuk manifest → birebir ESKİ
  muhafazakâr davranış; kanıt yoksa gevşeme de yok). K16/K16b/K16c inspector KABLOLAMASI'dır:
  core-bayatlığı TEK bulgu · elle düzeltme hâlâ görünür · **modül import edilemezse SESSİZ
  değil görünür bulgu** (o dal 2026-08-13'e kadar `except: pass` idi — KOŞMADI ≠ TEMİZ).
  ⚠ Fixture'ın sandbox core'u `scripts/utils/claude_overlay.py` iskeletini TAŞIMALI: inspector
  modülü kendisine verilen core kökünden import eder; iskelet yoksa dal hiç koşmaz ve K16b
  **sahte-KIRMIZI** verir (ilk koşumda tam bu oldu). Aynı sınıf: modülü bir kez import ettikten
  sonra dosyayı silmek import'u bozmaz (sys.modules) → K16c önce önbelleği boşaltır.
  ⚠ ÇİFT mutasyon şart (fix eskiyi KORUYUP yeni davranış EKLEDİ; tek mutasyon yarısını sınamaz):
  `--mutasyon` (taban **15e9a51**, ⛔ dal adı değil) → P düşer · `--mutasyon-gevsek` → N düşer.
  ⛔ **ÇIKIŞ KODU SÖZLEŞMESİ — iki modda 0'ın ANLAMI FARKLIDIR** (bu evin `exit 0 ≠ kanıt`
  tuzağı): *normal modda* `0`=tüm vektörler geçti · `1`=en az bir vektör düştü · `2`=alet
  geçersiz (taban alınamadı / mutasyon çapası tutmadı / iki mod birden) — hiçbir sayı basılmaz.
  *Mutasyon modlarında* `0` = **ölçüm GEÇERLİ**, "düşen yok" DEMEK DEĞİLDİR (düşmek zaten
  beklenen sonuçtur) → kararı `N/M OK` satırından ve hangi vektörün düştüğünden oku, exit'ten
  DEĞİL. `2` her iki modda da aynı: ölçüm yapılamadı.
  ⚠ Ş2 çapası **V16**: `kaynak: proje` dosyası silme dalında HER DURUMDA kapıda kalır —
  gevşetme yalnız core-üretimi artıklara uzanır (V16 **her iki mutasyonda da ayakta**, yani
  aşırı-gevşek taban altında bile korunuyor). **V17** üçüncü vaka sınıfının çapasıdır
  ("üretilmiş + bilinçli ÖZELLEŞTİRİLMİŞ", emsal `.github/CODEOWNERS`+`<OWNER_TEAM>`):
  overlay'de özelleştirmenin AYRI doğruluk-kaynağı (`claude-local/`) olduğu için beklenen
  içerik zaten özelleştirilmiş içeriktir → drift sanılmaz, normalizasyona ihtiyaç YOK.
  **V18/V19** normalizasyon sınırını kilitler: taban BAYT-BAYT'tır (kasıtlı — o baytları biz
  yazdık, sapma dışarıdan dokunuş kanıtıdır); saf CRLF gürültüsü bir alt katmanda `_norm`'lu
  içerik-kıyasında emilir (V18), CRLF + kaynak değişimi birlikte gelirse muhafazakâr davranır
  ve `durum()` CRLF'i ayrıca raporlar (V19 = bilinen sınır, yönü güvenli).
- **OTOMATİK TAZELEME (2026-08-13 ikinci yarı):** `python tests/fixtures/overlay_oto_tazeleme/run.py`
  → **33/33**, exit 0. Otomatik yol **yerinde senkron**dur (rmtree YOK; `materyalize` yalnız elle yolda). Değişmez İKİ tanedir ve ayrı ayrı sınanır: **① EYLEM** — fark boşsa
  kopya kullanıcı komutu olmadan üretilir · **② İMTİNA** — fark doluysa hiçbir şeye
  dokunulmaz. Üçüncü değişmez **GÖRÜNÜRLÜK**: her iki dal da satır basar; V19 meta-vektörü
  *"diski değiştiren her dal satır basar"*ı dört senaryoda birden ölçer (sessiz davranış =
  denetlenemeyen davranış).
  ⚠ **ÇİFT mutasyon ŞART:** `--mutasyon` (taban **63e6faa**, ⛔ dal adı değil) → P düşer ·
  `--mutasyon-gevsek` → N çapaları düşer. **Gevşek mutasyon İKİ çapa keser** (`oto_tazele`
  ön-kontrolü + `_yerinde_senkron`'un iç kapısı): kapı iki katmanlıdır, tek-noktalı mutasyon hedefi ıskalar ve
  koşucu sayı BASMAZ (exit 2 — bu doğru davranıştır, alet arızası değil). Çıkış-kodu
  sözleşmesi kıyas-tabanı fixture'ıyla AYNI (yukarı bkz).
  ⚠ **Çapaları SİLME:** V3/V4/V10/V16 (elle düzeltme her biçimde DURDURUR) · **V7** (core
  okunamıyorsa DOKUNMA — otomatik üretim orada tüm kopyaları SİLERDİ) · **V20** (savunma
  derinliği: `materyalize(onayli=False)` kapıyı kendi içinde de tutar) · **V11** (geri-alma:
  `IX_OVERLAY_OTO=0` otomatiği tümüyle kapatır) · **V22** (ATOMİKLİK: `oto_tazele` çağrı zincirinde rmtree/materyalize YOK — AST çapası; olmazsa biri otomatiği tekrar `materyalize`'e bağlar ve SESSİZ olur) · **V21** (ilk materyalizasyon = kurulum işi, otomatiğe dahil DEĞİL) · **V2d** (idempotans — yordam ile üretici
  ayrışırsa her açılışta kendini tetikleyen sonsuz tazeleme olur).
  ⚠ **Sandbox core `scripts/utils/claude_overlay.py` iskeletini TAŞIMALI** (K20-K24 gerçek
  `session_start` alt-sürecini koşar ve hook modülü KENDİNE VERİLEN core kökünden import
  eder). İskelet yoksa import düşer, hook yalnız junction uyarısı basar ve K20/K21
  **sahte-KIRMIZI** verir — ilk koşumda tam bu oldu.
  📌 **İDDİA SINIRI:** tazeleme **bir SONRAKİ oturumdan** itibaren etkilidir (ajan tanımları
  oturum başında okunur; canlı harness'ta 3 koşumla ölçüldü — changelog'daki ÖLÇÜLMÜŞ SINIR
  bloğu). Fixture bunu doğrudan ölçemez (harness gerekir); ölçtüğü şey diskteki sonuç +
  hook çıktısındaki duyurudur.
- **MATERYALIZE ATOMIKLIGI (2026-08-27, Q30 kayip vakasi):**
  `python tests/fixtures/overlay_materyalize_atomik/run.py` → **24/24**, exit 0.
  *(Q295 ek 2026-09-13: **25/25**. Yeni K4, N8'in ölçüt yardımcısını öz-test eder: farklı harfli gerçek dizin False, gerçek junction True. Ölçüt `os.readlink`, üretimdeki `_junction_mu`'dan BAĞIMSIZ. Eski yardımcıyla 24/25, yalnız K4 kırmızı. POSIX'te K4 ATLA.)*
  Degismez IKI tanedir ve AYRI olculur: **① ATOMIKLIK** — `materyalize` dizini SILMEZ
  (uzerine yaz → fazlaligi tek tek sil → manifest en son); en kotu halde eski+yeni karisimi
  kalir, **hicbir noktada BOS kalmaz**. **② DURUSTLUK** — uretim kendi ciktisini olcmeden
  BASARILI demez (kanit kapisi: `core/claude/<tip>` okunamiyorsa DOKUNMA · son-durum
  oz-denetimi: eksik/frontmatter-bozuk dosya varsa `ok=False` + **elden gecirilecek dizin
  adiyla** yazilir).
  ⚠ **CIFT mutasyon SART** (tek mutasyon ikisini ayirt edemez): `--mutasyon` (taban
  **d51ba09**, ⛔ dal adi degil) → **10/24**, P+D+G+K3 duser, **N1-N8 + K1 + K2 ayakta** ·
  `--mutasyon-gevsek` (yalniz ② sokulur) → **19/24**, dusen **P3b/D1/D1b/D2/D3** ⇒ D vektorleri
  atomiklikten BAGIMSIZ olcuyor. Oz-denetim: taban `materyalize`inde rmtree yoksa hicbir sayi
  ⚠⚠ **N8 PLATFORM-BAGIMLIDIR (2026-08-29 ileri-fix 2, CI run 33267199186):** N8 junction->dizin donusumunu olcer. Taban `d51ba09:224` **ciplak `os.rmdir`** cagirir; POSIX'te symlink dizin girdisi DEGILDIR => `NotADirectoryError`. Onceden bu istisna disari cikip **kosucuyu cokertiyor ve 30+ vektorun hepsini siliyordu**; artik `--mutasyon` kipinde `N8 ATLANDI/BILINEN` diye **etiketli PASS**tir => yukaridaki *“N1-N8 ayakta”* pini Windows'ta da Linux'ta da **ayni** okunur. Windows'ta dal hic tetiklenmez (junction = gercek dizin) => kusur yerelde **gorunmez**.
  🔁 **Linux ikizi olmadan dogrula (`--taklit-posix-symlink`; kip DEGIL, batarya kesfi gormez):** `os.rmdir`i yalniz N8 cagrisi boyunca `NotADirectoryError` attirir. Uc kontrol: (1) yakalayici sokulunce `--mutasyon --taklit-posix-symlink` -> **exit 2 + `kosucu coktu`** (CI semptomu birebir; pozitif kontrol SART, yoksa assertion yalanci) (2) fix'li -> **10/24** + etiketli satir (3) **mutasyon DISI** + ayni bayrak -> **24/24**, N8 ATLANMAZ (muafiyetin DAR oldugunun kaniti).
  BASILMAZ (exit 2). Cikis-kodu sozlesmesi kardes overlay korpuslariyla AYNI.
  ⚠ **Capalari SILME:** N5/N6 (T2.5 kapisi + onayin anlami) · N7 (fazlalik `.md` hala silinir
  — atomiklik "hic silme"ye donusmesin) · N8 (junction→gercek dizin donusumu; CORE hedefi
  dokunulmaz) · **K1** (komsu V22'nin ikizi: `oto_tazele` zincirinde `materyalize` YOK —
  iki fonksiyonu "DRY" diye birlestiren biri bu satiri kirar) · **K3** (kablolama:
  `team_setup.junctions` tip-basina yalitim; olculen zarar tek tipteki istisnanin kurulumun
  kalan 5 adimini atlamasiydi).
  ⚠ **D3 = 3.BAGLAM GERCEK SEKIL capasi:** `core/claude/skills` dizin-tabanlidir
  (`<skill>/SKILL.md`), kokunde `*.md` YOKTUR. Overlay mekanizmasi bastan sona `*.md`
  glob'una dayanir ⇒ bir proje `claude-local/skills/` acarsa uretilecek kume core
  skill'lerini icermez. Bu satir silinirse o sessiz kayip yolu geri acilir.
  ⚠ **G1/G1b = GEVSETME capasi:** yeni kod `.md` DISI dosyalari artik SILMIYOR (eski `rmtree`
  siliyordu) ama mesajda **adlariyla listeliyor**. Bu satirlar silinirse daralmanin siniri
  olcusuz kalir.
  ⚠ **Sahte `shutil` GERI ALINABILIR enjekte edilmeli** (`_shutil_enjekte`): taban surumde
  `shutil` GERCEK bir modul niteligidir, korumasizca `delattr` edilirse sonraki vektor
  `NameError` ile coker ve kosucu **KURULAMADI'yi KACTI gibi** gosterir (ilk kosumda tam bu
  oldu).
- **FİZİKSEL KOPYA + YÜKLEME ÖLÇÜMÜ (2026-09-12, Q286):** `python tests/fixtures/core_fiziksel_kopya/run.py`
  → **43/43**, exit 0. `rules` ZORUNLU kopyadır (+ `00-claude-core.md` ← `CLAUDE.core.md`); `session_start`
  YÜKLEME satırı; logger `sid=`; inspector A3/B5; behavior_manifest ⚠GEVŞETME muafiyeti.
  ⚠ **8 mutasyon kipi** (optin · muafiyetsiz · gevsek · sidsiz · durum-naif · coker · a3-bilgi · b5-yol) —
  her biri kum kopyasında tek metin değişikliği; desen 1 kez tutmazsa `[DURDU]` exit 2. Batarya keşfi `BEYAN`.
  ⚠ **KURULUM ≠ DENEK:** materyalize edilmiş durum daima repo kodu ile kurulur, denek kum-core kopyasıdır ⇒
  `--agac <eski ağaç>` ile eski kod KUSURUN KENDİSİNDEN kırmızı olur (8e8feef: **11/43**), kurulum yapılamadığı
  için değil. `--agac` kip DEĞİLDİR (batarya görmez); tek seferlik kanıt adımıdır.
  ⚠ **Kum core `CLAUDE.core.md` taşımalı:** rules tipi o dosyayı kopyalar; yoksa `oto_tazele` tipi ATLANDI ile
  geçer. Aynı sebeple `overlay_oto_tazeleme` V12 kum core'una dosya eklendi (ilk bataryada 32/33).
  ⚠ **GEVŞETME ÇAPALARI (silinmez):** V22 elle düzeltilmiş kopya alarm verir (`KAYITSIZ` — muaf kopya
  manifest'e hiç kaydedilmez, `DEĞİŞMİŞ` değil) · V23 bozuk overlay manifesti muafiyeti düşürür · V24 claude-local
  yüzeyde · V25 manifest dışı dosya yüzeyde · V26b guard exit 2.
  📌 **İDDİA SINIRI:** fixture harness'ın yükleyip yüklemediğini ÖLÇEMEZ (harness yok); ölçtüğü şey diskteki
  kopya + satırın doğruluğudur. Harness davranışı `.tmp` sandbox + `claude -p` ile ölçüldü (changelog Q286 KÖK).
- Bayraksız senkron → fark-listesiyle **RED**; yalnız `--overlay-onayli` ezer.
- FORMAT-GATE: her .md `---` ile başlar + CRLF-yok + name-parse + damga-frontmatter-SONRA ("sayı ≠ yüklenebilirlik" — 6/6 düşüş vakası).
- Drift: core-değişti→WARN · yeni-agent→EKSİK · temiz→PASS.
- **İSKELET KAPIDAN GEÇİYOR MU (2026-09-02, Q213+Q241):**
  `python tests/fixtures/init_project_iskelet/run.py` → **23/23**, exit 0 (~3,6 sn).
  Değişmez İKİ tanedir, AYRI ölçülür ⇒ **ÇİFT mutasyon ŞART**:
  `--mutasyon` (kuyruk tohumu sökülür) → **17/23**, düşen P1/P1b/P1c/P1d/**P2**/U1 ·
  `--mutasyon-gevsek` (sır kilidi tek-tek sayıma döner) → **18/23**, düşen P4/P5/P6/P7/U2.
  İki küme AYRIK — bir mutasyon diğerinin çapasını kesmiyor.
  ⚠ **TABAN `git show <sha>:` DEĞİL:** bugünkü kaynaktan fix SÖKÜLEREK türetilir (sığ klonda
  SHA çözülmez, merge'de bayatlar). Her sökümün ÇAPASI var; çapa tutmazsa koşucu sayı
  BASMAZ → `exit 2 · YAMA TUTMADI` (pozitif kontrol koşuldu: sahte çapa → SystemExit 2).
  ⚠ **Mutant GERÇEK ağaca YAZILMAZ:** izole core iskeleti kurulur (`scripts/utils` + 8
  `claude/` şablonu); `init_project` `CORE_ROOT=__file__.parent.parent`ten okur ve
  `utils.yasaklar_stamp` import eder. **K1** o izolasyonun kablolama çapasıdır (mutasyon
  dışı kipte izole kopya ↔ gerçek dosya md5 EŞİT; mutasyon kipinde FARKLI).
  ⚠ **`git check-ignore` ÇIKIŞ KODUYLA okunur (`-q`), çıktısıyla DEĞİL:** `-v` NEGASYON
  satırını da basar ⇒ "çıktı var ⇒ ignore'lu" çıkarımı `!conn/.gitkeep`i yanlış okur
  (ilk ölçümde tam bu oldu).
  ⚠ **FP çapaları OMURGA (N1-N7):** kilit GENİŞLEDİ, o yüzden "ne kilitlenmemeli" tarafı da
  ölçülür — `conn/*.template` (ADR 0010 slotları) · `conn/README.md` · **`conn/.gitkeep`**
  (yoksa `conn/` dizini repoda hiç doğmaz) · `scripts/hook_shim.py`in kendisi ·
  `docs/paket.zip` (kök-çapalı `/*.zip`) · `check_core_not_committed` rc=0 (SIR satır kilidi
  bozulmadı). Bunlar düşerse jeneratör meşru dosyaları sessizce commit'ten düşürür.
  📌 **KANIT SINIRI:** P2 gerçek C-HOOK-01 kapısını üretilen projeye karşı koşar ama
  YALNIZ kuyruk yolunu sorar (junction'sız provada `core/…` yolları ayrıca düşer, bu
  vektörün konusu değil). Junction'lı tam ölçüm: **fix öncesi `1/8` kırık → fix sonrası
  `[OK] 8/8 çözülüyor`** (elle prova, 2026-09-02).
- **Template-provası (en güçlü):** template_project'i sıfırdan üret → "bugün koşsa geride proje üretir mi?"
  (Artık bu provanın **iki değişmezi** korpusa alındı — yukarıdaki `init_project_iskelet`;
  prova hâlâ daha geniştir, korpus onun yerine GEÇMEZ.)
- Worktree yalnız `--provision-worktree`.

## B13 — core_precommit + pre-commit
- `--all` (CI-eş); zorla-stage `core/leak.md` → exit 1; sır-kilidi 4-senaryo (alt-dizge-tuzağı dahil).
- Kablolama: `git config core.hooksPath` unset ise hook SESSİZCE hiç koşmaz (bunu zorlayan gate YOK — bilinçli-bilinen boşluk).
- Changelog-gate (4. kontrol): `python tests/fixtures/changelog_gate/run.py` → 13/13, exit 0.
  Kapsar: infra-staged+kayıtsız→BLOK · kayıtlı→SERBEST · yalnız-doküman→SERBEST · `IX_NO_CHANGELOG=1`
  kaçışı (SESSİZ değil, uyarı basar) · `tests/fixtures/**` muaf · `--all`/CI'da SUSAR ·
  **GERÇEK commit BLOK + kayıt eklenince GERÇEK commit GEÇER** (sentetik ayrı git reposu).
  ⚠ Tarihçe: bu kapı 2026-08-01'de "eklendi+test edildi" diye YAZILDI ama kodu merge edilmedi
  (`reset --hard` kaybı); 2. denemede fixture'la birlikte geldi. **Fixture'sız gate kaybolur** —
  kapıyı elden geçirirken önce bu fixture'ı koş, "kod duruyor mu" diye BAKMA (`infra-changelog.md`
  → core_precommit bölümü dürüstlük notu).

## B13b — build_core_index (CORE-INDEX kapsamı + sıralama determinizmi)
- **Q214 (2026-09-02) sıralama:** `python tests/fixtures/core_index_siralama/run.py`
  → 12/12 · `--mutasyon` (kaynaktan `key=` sökülür, bellekte exec) → 8/12; düşenler
  **tam olarak V1·V1b·V4·V5** olmalı. Kardeş: `python tests/fixtures/b0_secim/run.py`
  → 20/20 (bu fixture HARİTA'ya **4 yerde** pinlidir: P1 · P2 · P4 kümeleri + V12'nin
  `TOPLAM: 3/3` çapası — yeni bir korpus eklenirse dördü birlikte güncellenir).
- ⛔ Sıralama anahtarını (`rel.as_posix()`) `parts` ya da `lower()` ile değiştirmeden
  ÖNCE `build_core_index._siralama_anahtari` docstring'ini oku: iki alternatif de
  ölçülüp reddedildi (biri ön-ek çakışmasında ayrışıyor, diğeri sırayı Unicode
  büyük/küçük-harf tablosuna bağlıyor = düzeltilen sınıfın sessiz biçimi).
- ⚠ Anahtar değişirse **her projede** `python core/scripts/build_core_index.py`
  yeniden koşulup `governance/CORE-INDEX.md` commit'lenir; koşulmazsa C-IDX-01
  (pre-commit + proje CI) `BAYAT` der — sessiz kalmaz ama yeşil de olmaz.
- **Kapsam (S3 + Q331, 2026-09-18):** `python tests/fixtures/core_index_kapsam/run.py` → **19/19**
  (eskiden 10/10). Batarya: `python tests/run_battery.py core_index_kapsam --kardes
  core_index_siralama b0_secim` → 8 kipin 8'i `DUSTU(rc=1)`. Her kip BEKLENEN vektörünü
  kendisi denetler; düşmezse (ya da çapa `count != 1` / mutant derlenmez / kontrol grubu
  bozuk) `[DOGRULANAMADI]` + **exit 2** — başka vektörün düşmesi yetmez.
  Fix-ÖNCESİ üretici (`e0e58ba`) bu korpusta **12/19**, çökmeden (V9–V11 · V13–V15 düşer).

| Kip | Skor | Düşmesi ZORUNLU | Yan düşüş (bilgi) |
|---|---|---|---|
| `--mutasyon-templates-yok` | 18/19 | V9 | — |
| `--mutasyon-isaretci-yok` | 16/19 | V10 · V10b | V11 |
| `--mutasyon-dokuman-onekli` | 14/19 | V5 · V13 | V10 · V11 · V14 |
| `--mutasyon-ozyineli` | 16/19 | V11 · V12 | V14 |
| `--mutasyon-dar-istisna` | 18/19 | V14 | — |
| `--mutasyon-bos-bolum` | 18/19 | V15 | — |
| `--mutasyon-kirpmasiz` | 18/19 | V14 | — |
| `--mutasyon-sira` | 18/19 | V16 | — |

- Değişmezler: `governance/` DÜZ dosyaları (infra-changelog + infra-test-recipes DAHİL —
  F0'ın zorunlu okuması) indekste · **mükerrer satır YOK** (governance'ı `rglob` ile eklemek
  `decisions/`i çiftler) · üretilmiş `CORE-INDEX.md` kendini listelemez · `scripts/`,
  `mcp_servers/`, `tests/` DOKÜMAN olarak indekse SIZMAZ (kod ≠ doküman) · `core/claude/`
  altında YALNIZ `templates/` doküman alanıdır (V5) · indeksteki her yol diskte var.
- **Q331 kod işaretçisi değişmezleri:** `core/tests/*.py` (DÜZ) AYRI bölümde, `- (kod) `
  önekiyle — doküman sayacına (`\n- [`core/`) GİRMEZ (V13) · `tests/fixtures/<ad>` TEK TEK
  ANILMAZ, fixture sayısı basılmaz (V12 churn çapası: basılsaydı her infra PR'ı tüketen tüm
  projelerde C-IDX-01'i bayata düşürürdü) · bozuk/null-bayt/UTF-8 dışı/docstring'siz `.py`
  satırı YİNE basılır, özet boş kalır, üretim ÇÖKMEZ (V14) · `tests/` ya da
  `claude/templates/` olmayan klonda bölüm sessizce atlanır (V15) · iki çağrı bayt-eş,
  `\r` yok (V16 — tüketici CI'ı Windows'ta üretilen indeksi Linux'ta kıyaslar).
- **Değiştirdiysen `python core/scripts/build_core_index.py` YENİDEN KOŞ** — yoksa
  `check_core_index_fresh` (C-IDX-01) BAYAT der. Damga satırı kıyasta yok sayılır.
- ⚠ Ölçüldü (2026-08-01): DEV_CORE'un KENDİ `governance/CORE-INDEX.md`'si bayat kalabiliyor;
  gate'in core deposunda fiilen koşup koşmadığı ayrı bir denetim kalemidir.

## B17 — Claude Code proje-slug'ı (auto-memory / transcript adresleri)
- `python tests/fixtures/proje_slug_tek_kaynak/run.py` → 7/7. TEK KAYNAK:
  `scripts/utils/claude_paths.py` (`proje_slug`/`transcript_dizini`/`auto_memory_dizini`).
- Kanonik kural: **alfanümerik olmayan HER karakter `-`** — alt çizgi DAHİL
  (`C:\IX\DEV_CORE` → `C--IX-DEV-CORE`).
- ⚠ **Kanıt kuralı:** konvansiyonu `~/.claude/projects/` altındaki dizin ADLARINA bakarak
  doğrulama — orada bizim script'lerimizin yarattığı dizinler de var (dairesel kanıt; bu
  tuzağa bir kez düşüldü). Yer gerçeği `*.jsonl` içindeki `cwd` alanıdır: transcript'i
  OLMAYAN dizini Claude Code yazmamıştır. Ölçüm: A 4/4, B 2/4.
- Yeni bir tüketici eklersen slug'ı YENİDEN TÜRETME; fixture'ın V3/V4 vektörleri yakalar.

## B18 — deploy_ui `--all-changed` (git sorgusu)
- `python tests/fixtures/git_sorgu_sessiz_bos/run.py` → 6/6 (gerçek sentetik git repoları).
- Değişmez: git ARIZASI ("fatal:", exit≠0) **asla** "değişen app yok"a çevrilmez → exit 1 +
  sebep + `--app/--apps/--all` alternatifi. Tetikleyiciler: tek-commit'lik repo, `--depth 1`
  shallow clone, git ağacı olmayan dizin.
- FP çapası: sağlam repoda app bulunur; son commit `ui/` DIŞINDAysa boş liste MEŞRU kalır.

## B18b — deploy_ui `--dry-run` ÖZET SATIRI (koşmayan doğrulamayı beyan etme)
- `python tests/fixtures/sessiz_olumsuzlama_2026_08_10/run.py` → 29/29 (D bölümü).
- **Değişmez:** özet satırı ÜÇ-yollu olmak zorunda (banner zaten öyleydi). `--dry-run`
  canlıya HİÇ bakmaz (`deploy_one`: `if dry: return`) → çıktısında **"doğrulandı"** ve
  **"canlı =="** sözcükleri GEÇMEZ. Bunun yerine ne yapmadığını söyler + `--verify-only`e
  yönlendirir.
- **Neden kritik:** bu script'in var olma sebebi *"'Successful' mesajına güvenme, içeriği
  kanıtla"*dır; kendi özet satırının koşmayan bir doğrulamayı beyan etmesi **kapının
  kendisini yalanlar**. Ölçülen bedel 2026-08-10: app STALE'ken satır "güncel" sanıldı.
- FP çapaları (SİLİNMEZ): gerçek deploy → *"canlı Component-preload == build çıktısı"*
  HÂLÂ basılır (D2) · `--verify-only` → *"canlı == mevcut kaynak"* HÂLÂ basılır (D3).
  İkisi de kalkarsa fix, mesajı düzeltmek yerine SİLMİŞ olur.

## B18d — deploy_ui `--verify-only` kaçışlı satır sonu (Q281) + verify_ui_static_assets taban=dist (Q285)
- `python tests/run_battery.py ui_dogrulama_satir_sonu_kacis --kardes sessiz_olumsuzlama_2026_08_10 git_sorgu_sessiz_bos`
  → taban 25/25 + 10 kip DÜŞER. Eski kod: `run.py --taban d6c9539` → 14/25 (derin klon ister; sığ klonda exit 2).
- **Değişmez (Q281):** fark YALNIZ preload haritasındaki `.js`-DIŞI string modüllerinin kaçışlı `\r\n`'i ise
  verify kipinde `[OK~]` (ayrı kova, özet satırında ayrı sayım). JS kodu · string gömülü `.js` modülü ·
  harita sözleşmesi olmayan paketleyici · ters bölü paritesi (`\\r\n` yazısı) · **gerçek deploy kipi** → STALE kalır.
- **Değişmez (Q285):** eksen ① canlı↔dist (normalize) = FARKLI · eksen ② canlı↔webapp kaynak
  (`.properties` `\uXXXX` çözülmüş sıralı anahtar/değer, diğerleri normalize) = KAYNAK FARKI. dist yoksa taban webapp.
- ⛔ SİLİNEMEZ çapalar: **A6** (yalnız gerçek CR → `[OK]`, `[OK~]` DEĞİL — BSP her preload'a CR ekler, ölçüldü 19/19;
  kalkarsa her app gürültülü kovaya düşer) · **A4/A5/A9** (normalizasyonun global olmadığının tek kanıtı) ·
  **B3/B6** (kaynak ekseni; kalkarsa webapp'te düzenlenip build edilmemiş KD/i18n sessizce yeşil olur) ·
  **B4** (enjekte-meta kontrol grubu).
- Canlı salt-okur tekrar (deploy YOK): `CLAUDE_PROJECT_DIR=<proje> python core/scripts/verify_ui_static_assets.py --all --ui-root <ui> --subdir i18n`
  → eski 38/38 dosya "FARKLI" veren projede 0 FARKLI beklenir; `--subdir help` sonucu DEĞİŞMEMELİ.
  `deploy_ui.py --verify-only` build yapar (dist yeniden üretilir) — aynı ui kökünde statik doğrulamayla EŞ ZAMANLI koşma.

## B18e — fetch_ui_source (Issue #304): BSP kaynağını geri kurma + eşlik + karşılaştırma + deploy listesi
- `python tests/run_battery.py fetch_ui_source --kardes ui_dogrulama_satir_sonu_kacis --precommit` → taban 64/64 + 34 kip DÜŞER.
- **Değişmez:** geri kurma `-dbg` kuralı builder `debugFileRegex` son ekleriyle (uydurma yok) · metin LF, ikili HAM ·
  karşılaştırmada YALNIZ ölçülen iki build dönüşümü gevşer (`.properties` çözülmüş SATIR kıyası, manifest'in iki yolu
  yalnız yerelde yoksa) · eşlik = preload + preload-dışı tam liste + kaynak haritası sondası; biri tutmazsa DUR ·
  `--dist-karsilastir` `YALNIZ-CANLI` → rc 1 · rc 2 = ÖLÇÜLEMEDİ, asla temiz.
- ⛔ SİLİNEMEZ: **B4** (yorum farkı gizlenmez) · **B6/B7/B7b** (manifest ölçülen-liste) · **A6/B11** (ikili normalize
  edilmez) · **D5** (yalnız-preload körlüğü) · **D6** (harita sondası) · **E2** · **C1** (sıfır-fark KAPSAM BEYANI) ·
  **C7** (zip-slip → rc 2 + boş hedef) · **C8-C12** (bozuk girdi/G-Ç → rc 2, çökme değil) · **C14/C15** (`.conn_adt`
  yok/boş → rc 2) · **B12-B15** (tip-duyarlı manifest, katı `.properties`) · **B12b** (`1`↔`1.0` BUILD) ·
  **C16** (atomik yazım: yazım ortası G/Ç → hedef dokunulmaz) · **C17/C18** (harf büyüklüğü çakışması) ·
  **C19/C20/D10/D11** (dizin G/Ç → rc 2 + beyan) · **C21** (AttributeError yutulmaz) · **Z0** (bu fixture'daki
  çağrılarda çökme = FAIL; argparse dışı SystemExit dahil — genel çökmezlik iddiası değil).
- D grubu gerçek alt süreçtir (sahte `ui5` CLI: Windows `.cmd`, POSIX `sh`) — CI'da (ubuntu) de koşar.
- Canlı salt-okur tekrar: `CLAUDE_PROJECT_DIR=<proje> python core/scripts/fetch_ui_source.py --app-dir <ui>/<app>
  --karsilastir <ui>/<app>/webapp` → `GERCEK-FARK=0` beklenir (senkron app'te); eşlik için `--eslik --ui5-cli <ui5>`.

## B18c — transport listesi / kilit sondası / lock sentinel'i (sessiz olumsuzlama)
- `python tests/fixtures/sessiz_olumsuzlama_2026_08_10/run.py` → 29/29 · MUTASYON
  `--mutasyon` (varsayılan `--ref 990f71b`) → **11/29**. 29/29 verirse test BOŞTUR.
  ⚠ `--ref`e DAL ADI VERME (D2/5); taban öz-denetimi yanlış tabanı yakalar → **exit 2**.
- **Üç değişmez:**
  1. `list_user_transports` — parse/ağ hatası `[]`e ÇEVRİLMEZ (`SAPTransportError`);
     eşleşme namespace-BAĞIMSIZ (12 Accept header ⇒ 12 olası şekil); gövde tanınan bir
     tm feed'i değilse **sıfır İDDİA EDİLMEZ**.
  2. `is_object_locked` — **HTTP 404 `locked:False` DEĞİLDİR** (`None` döner). İç kontrol
     grubu: aynı dosya `lock_object`'te 404'ü *"endpoint not found"* okur.
  3. `lock_object` — TÜMÜ 404 ise `NO_LOCK_SUPPORT` (eski davranış); **en az bir non-404
     varsa `SAPLockError`**. Sentinel bir karar olmalı, varsayılan değil.
- ⚠ **FP çapaları OMURGA — özellikle C1** (tümü 404 → `NO_LOCK_SUPPORT`): kaldırılırsa
  kilit ucu OLMAYAN sistemlerde TÜM push'lar kapanır = **#99'un birebir tekrarı**
  (ölçülmüş maliyet: 5 deneme / ~1 saat + kullanıcı boşuna SE24'e yönlendirildi).
  Diğerleri: A5 (geçerli-boş feed → 0, hata yok) · B2 (200 + kilit yok → `locked:False`;
  yoksa araç hiçbir zaman "kilitli değil" diyemez).
- 🔴 **CANLI DOĞRULAMA LİDER/GATEWAY İŞİ:** korpus HTTP katmanını sahteleştirir.
  `/sap/bc/adt/locks` ucunun bu sistemde gerçekten ne döndürdüğü **DOĞRULANAMADI**.
  Fix her iki hâlde de dürüst: uç cevap veremezse `locked:null`, "kilitli değil" DEMEZ.

## B18f — görev(S)→istek(K) çevrimi: `push_class_include` + `set_function_module_source`
- `python tests/fixtures/transport_gorev_istek_cevrimi/run.py` → **23/23** ·
  MUTASYON (`--mutasyon`, taban **`e3484a1`**) → **10/23**.
  ⛔ `--ref`e dal adı/`main`/`HEAD` verme (koşucu öz-denetler → exit 2, sayı raporlamaz).
  ⚠ Mutasyon `git show <sha>:` kullanır ⇒ **sığ klonda (CI) koşmaz** — CI yalnız tabanı koşar.
- **Değişmez 1 (Q207):** `SAPClient.push_class_include` lock'tan ÖNCE `_find_existing_transport`
  çağırır ⇒ S-tipi **görev** numarasıyla alt-include push'u geçer (ana sınıf yoluyla simetri).
- **Değişmez 2 (Q215):** `set_function_module_source` PUT'unun `corrNr`'ı **LOCK yanıtındaki
  `CORRNR`**tır, çağıranın verdiği değer değil. Uyuşmazlık `[WARN]` ile ilan edilir.
- **Değişmez 3 (Q219):** *"CORRNR daima eşleşir"* iddiası **iki dosyada da** yoktur
  (`sap_adt_lib` docstring + `sap_client` yorumu). Metin kusuruydu, bedeli üç ajan turuydu.
- ⚠ **GEVŞETME ÇAPALARI OMURGADIR — silinirse korpus kurtarmanın sınırını ölçmez olur:**
  · **A4** adaylar başka kullanıcınınsa (`foreign_only`) çevrim YAPILMAZ, yol **eskisi gibi
    sert düşer** ve `lock_object` çağrısı **TEKtir** (Bug-11 auto-retry include yoluna
    BİLEREK taşınmadı — `D3` AST çapası bunu çivilliyor).
  · **B4** FM yolunda `IS_LINK_UP='X'` (başka geliştiricinin transport'u) → **PUT HİÇ ATILMAZ**,
    409. Bu, CORRNR'ı otorite almanın açtığı kurtarmanın **pozitif kontrolüdür**.
  · **B5** boş `CORRNR` **hata DEĞİL** (2026-08-09 kararı: DDLS/DTEL/DOMA aileleri) — istenen
    transport'la devam edilir, yalnız *"DOĞRULANMADI"* izi bırakılır.
- ⚠ **ÇAPA DİZELERİ ÜRETİM METNİNİN GERÇEK YAZIMINDAN alınır:** üretim `[WARN]` metinleri
  Türkçe aksanlıdır (`KABUL EDİLMEDİ` / `DOĞRULANMADI`). ASCII yazılırsa **negatif çapa daima
  geçer, pozitif çapa daima düşer**; aksansız alt-dizge kullanılır (`TRANSPORT KABUL ED`).
- ⚠ **AST çapası metin değil DÜĞÜM sayar:** `ast.get_source_segment` yorumları da getirir;
  D3 ilk yazımda kendi açıklama yorumundaki `lock_object` geçişlerini çağrı sandı.
- **KARDEŞ ZORUNLU:** `b0_secim` (P3 `sap_adt_lib.py` → **8 korpus** pinli) ·
  `class_include_push` · `lock_modification_support` · `sessiz_olumsuzlama_2026_08_10`.
- 🔴 **CANLI DOĞRULAMA YAPILMADI (lider/gateway işi):** korpus HTTP'yi sahteleştirir. Bir
  sonraki gerçek `.ccau` push'unda S-görev numarası **geçmeli**; FM push'unda PUT `corrNr`
  LOCK'un döndürdüğü K-istek olmalı. FM kilit yanıtında `IS_LINK_UP` alanının gerçekten
  dönüp dönmediği **DOĞRULANAMADI** (dönmezse yabancı-transport kapısı ateşlemez).
- **AÇIK KALEM (envanter, fix edilmedi):** ham `_action=LOCK` atıp `CORRNR` OKUMAYAN 6 dosya
  (`create_rap_service` · `populate_cds_views` · `populate_message_class` · `push_bo_atomic` ·
  `workflows/_clean_recreate` · `workflows/_full_cycle_v2`). Fixture E1 vektörü bu kümeyi
  **beyan eder**; yeni bir yazma yolu eklenirse o satır düşer.

## B18g — `_find_existing_transport` ("Bug 11 sessiz fallback")
> Kimlik 2026-10-03'e kadar **B18e** idi (fetch_ui_source B18e'siyle ÇİFT tanım; K2 `check_id_uniqueness`).
- `python tests/fixtures/sessiz_olumsuzlama_2026_08_10/run.py` → 40/40 (F bölümü) ·
  MUTASYON → 16/40.
- **Değişmez:** sorgu başarısız olduğunda **fallback KORUNUR ama SESSİZ DEĞİLDİR** —
  görünür `[WARN]` + statü + *"bu bir DOĞRULAMA DEĞİL, VARSAYIMDIR"*. Sonuç ayrıca
  `_last_transport_lookup` ile makine-okunur (`resolved`/`kept`/`no_entry`/`foreign_only`/
  `shape_unrecognized`/`error:<Ad>`).
- ⚠ **F2 FP ÇAPASI OMURGADIR:** hata hâlinde HÂLÂ `requested_transport` döner. Bu vektör
  silinir ya da fix `raise`e çevrilirse **E071 erişimi olmayan her sistemde her push
  kırılır**. Fallback bir kusur değil TASARIMDIR; kusur SESSİZLİĞİYDİ.
- ⚠ **FP ÇAPASI ile AYIRT EDİCİYİ AYNI VEKTÖRDE BİRLEŞTİRME.** İlk yazımda F4-F7'ye
  `durum == ...` şartı da konmuştu; `_last_transport_lookup` fix'le GELDİĞİ için dördü de
  mutasyonda düştü — yani "FP çapası" etiketli oldukları hâlde fiilen ayırt edici
  davranıyorlardı ve *"doğru çalışan vaka bozulmadı"* kanıtı yok olmuştu. Davranış (F4-F7)
  ile teşhis-alanı (F9) **ayrıldı**; geri birleştirme.
- **BİLEREK DÜZELTİLMEYENLER:** `:343` (sütun var, satır yok = yeni obje) ve `:368`
  (adaylar başkasının = transport gaspı yasağı) — ikisi de MEŞRU kurtarma, yanıltıcı
  değil. Triyaj ölçütü: *"cağıran meşru olumsuzdan ayırt edemiyor MU + bu olumsuz bir
  KARARI besliyor MU"*; ikisi birden yoksa dokunma.

## B18h — sınıf alt-include'u push'u (ccau/ccimp/ccdef/ccmac)
> Kimlik 2026-10-03'e kadar **B18d** idi (deploy_ui Q281/Q285 B18d'siyle ÇİFT tanım; K2 `check_id_uniqueness`).
- `python tests/fixtures/class_include_push/run.py` → 15/15 · MUTASYON → **1/15**.
- **Değişmez:** yaratım ve içerik AYRI ADIMLARDIR. include YOK → POST(iskelet)+PUT(gövde);
  include VAR → yalnız PUT (var olana POST **500**). **POST gövdeyi YOK SAYAR** (ölçüldü:
  11.639 → 56 bayt) ⇒ **readback ZORUNLU**, opsiyonel değil.
- Sahte-yeşil bekçisi (V8): tüm HTTP kodları 200/201 olsa BİLE içerik iskeletse readback
  hata verir. Bu vektör kalkarsa `adt_unit_run` `method_count=0` sınıfı geri döner.
- ⚠ **ÇÖKME ≠ FAIL (D2/2) bu fixture'da BİZZAT yaşandı:** detay dizgeleri eagerly kurulur;
  mutasyonda `mevcut=None` → `None.encode()` koşucuyu çökertti ve mutasyon "sonuç yok"
  verdi. `bayt()`/`kirp()` yardımcıları bunun için var — SİLİNMEZ.
- 🔴 **DOĞRULANAMADI:** statüler `playbook/adt-classes.md §24.8`'in 2026-07-29 canlı
  ölçümünden; fixture SAP'yi TAKLİT eder. `testclasses` DIŞINDAKİ segment adları bu evde
  canlı ölçülmedi — `CLASS_INCLUDE_TYPES[...]['olculdu']` bunu beyan eder, **V11 beyanın
  doğruluğunu denetler**. İlk kullanan canlı doğrular ve alanı günceller (tahmini
  "olculdu" YAZMA).
- İlk gerçek kullanımda kabul ölçütü: `adt_get` → include listesinde segment VAR MI ·
  kaynağı **bayt olarak** repo ile kıyasla · `adt_unit_run` → `method_count == beklenen`
  (**0 = FAIL**, "yeşil döndü" yetmez).

## B19 — .conn_adt YAZICI tarafı (encoding)
- `python tests/fixtures/conn_yazici_encoding/run.py` → 7/7 (locale-bağımsız).
- Değişmez: `.conn_adt` yazan her yol AÇIK `encoding="utf-8"` taşır (AST çapası tüm
  `write_text` çağrılarını denetler). Okuyucular utf-8/utf-8-sig; yazıcı locale'e bırakılırsa
  cp1252'de em-dash → `0x97` → **her `import sap_adt_lib` çöker** (1085 baytlık dosya vakası).
- ⚠ Şablondaki non-ASCII karakter KANARYADIR; ASCII'ye indirgersen test sessizce boşalır (V6).
- FP çapası: dosya BOM ile BAŞLAMAZ (BOM eklemek AV-02 sınıfını geri getirir).

## B20 — lock yanıtı `MODIFICATION_SUPPORT` (sap_adt_lib `_verify_and_return_lock`)
- `python tests/fixtures/lock_modification_support/run.py` → **29/29** · MUTASYON:
  `--mutasyon` → **17/29** (12 ayırt edici FAIL). Taban **`b9c1a0b`** (varsayılan).
- 🔴 **MUTASYON REF'İNE DAL ADI VERME — ÖLÇÜLDÜ (2026-08-10).** Reçete eskiden
  `--ref origin/main` diyordu; fix merge edilir edilmez `origin/main` **"fix SONRASI"na kaydı**
  ve aynı komut **17/29 yerine 26/29** döndü: korpus ayırt etmiyormuş gibi göründü, **hata
  vermeden**. Mutasyon tabanı, kusurun CANLI olduğu **SHA'ya çivilenir**. Koşucu artık tabanı
  **öz-denetler** (NoModification gerçekten fırlatıyor mu?) ve geçersizse **exit 2** ile durur —
  `exit 1` (vektör düştü) ile karıştırılmasın; hiçbir sayı raporlanmaz.
  ⇒ Genel kural: **her mutasyon korpusu tabanını pinlemeli ve tabanın kusurlu olduğunu
  doğrulamalı** — yoksa fix merge olduğu gün korpus sessizce ölçmeyi bırakır.
- 🔴 **SÖZLEŞME 2026-08-10'da TERSİNE DÖNDÜ — bu bölümün eski hâli "yalnız `NoModification`
  hata verir" diyordu; O KAPI YANLIŞ-POZİTİFTİ ve tüm class-push'u kapattı.** Bugün:
  **HİÇBİR değer akışı KESMEZ.** Ölçüm: CLAS 5/5 `NoModification` (hepsi başarıyla push
  edildi) · DDLS 3/3 boş ⇒ değer tip-bağımlı NORMAL çıktı, ayırt edici DEĞİL. (§12.7b)
- **Tanıma yine de ölçülür ve TAM EŞİTLİKTİR** — ama artık "hata verdi mi" ile değil,
  **çıktıdaki İZ (`§12.7b`)** ile: `NoModification` + casefold varyantları İZ basar (V1c/V7);
  `NoModificationAllowed` / `PartialNoModification` / `No Modification` / `Something` / boş /
  alan-yok İZ **basmaz** (V4/V6/V8). ⚠ İz kontrolünü kaldırırsan V8 **sessizce anlamsızlaşır**
  (hiçbir şey hata vermediği için "sonuç=ok" testi her koşulda geçer) — alt-dizgeye kayma fark edilmez.
- **Kilit BIRAKILMAZ** (V1b): akış sürüyorsa kilidi bırakmak PUT'u 423'e mahkûm eder.
- **§12.7 teşhisi 423'te basılır**, ortak helper `put_423_diagnosis` (V16/V16b/V20): E071
  sorgusu + **iki kök** (transport kaydı **ve** bayat lock handle). 500'de basılmaz (V17 FP
  çapası). Tek kök dayatmak 2026-08-09'da bir saat kaybettiren sapmanın kendisiydi.
- ⚠ **ÜÇ PUT yolu vardır, `set_object_source` yalnız biridir:** `push_textpool.py` ve
  `sap_set_object_description.py` **kendi PUT'unu atar**. Yeni bir PUT yolu eklersen 423
  dalına helper'ı bağla — V21 (statik) bunu bekçilik eder, V21b metnin kopyalanmasını yasaklar.
  `push_textpool`'da helper'a **`te_url`** ver (`.../source/<altad>` biten URL obje adını
  yanlış çözer → E071 sorgusu yanlış ada bakar).
- ⚠ V21/V21b **STATİK**: "referans var" der, "koştu" demez. Kaynağı modülle aynı yerden okur
  (mutasyonda `git show <ref>`) — çalışma ağacını okusalardı mutasyonda sahte-PASS verirlerdi.
- Bozuk XML dalı **görünür iz** basar ("NOT verified") — sessizleştirmek §127 sınıfına düşmektir.
- ⚠ Gövde şekli 2026-08-09 CANLI ölçümünden alındı (self-closing BOŞ alan = SAĞLIKLI DDLS);
  V15 kanaryası iskeleti korur.
- **3. bağlam = `clear_enqueue_lock` (V19):** ayrı public API + **sessiz başarısızlık** sınıfı
  (istisnayı yutup `False` döner). Fırlatan sürümde bu araç da her sınıfta görünmeden bozuktu.

## B14 — inspector
- `--self-test` 5/5-FAIL-üretmeli `[✓]` (üretmezse ALET bozuk); `--json`; çıplak-✓ YASAK (kesir basılır).
- B5 üçlü-kıyas: kasıtlı-sapma→1, düzelt→0. "guard-koştu-mu" ÖLÇÜLEMEZ kalemi BİLİNÇLİ — heartbeat ekleme.

## B15 — ui-smoke
- SAP'siz: `npx playwright test --config=selftest.config.ts` (helpers 4-test; ana-config'e dokunmaz).
- Canlı: paket-`ui/`den `start-noflp` + `run_ui_smoke.py --port 8099` (lockout-safe auth; ısrarlı-popup+lrep-401=hesap-kilidi).
- **Kök çözümlemesi (2026-08-10):** `.conn_adt` PROJE kökünde → `project_root()` (env→cwd), `__file__` DEĞİL.
  Korpus `tests/fixtures/conn_adt_proje_koku/run.py` → 13/13 · `--mutasyon --ref add889c` → 6/13.
  Sarmalayıcı ölü olsa da playwright'ın kendisi sağlam olabilir → **kontrol grubu**: `SMOKE_BASE_URL`+`SAP_USER`/`SAP_PASS` env'iyle `npx playwright test` doğrudan.
  ⚠ **"Kimlik bulundu" ≠ "gate çalışıyor"** — uçtan uca kanıt şart: app ayaktayken `run_ui_smoke.py --port <N>`
  → `[ok] auth …(401 değil)` + `N passed` + exit 0 (2026-08-10 ölçümü: **6 passed**, `$metadata` 200).
  ⚠ Ayrı checkout'ta (worktree) `node_modules` YOKTUR → `npx` paketi indirmeye kalkar; kurulu kopyayı
  geçici junction'la bağla, ölçüm sonrası **kaldır** (silme hedefe sıçramasın diye).
- UI5: `.click()` tetiklemez → firePress+model-API; basic-auth header'la; app-içi npm-install YASAK.

## B16 — templates + agents
- Brifing-lint 3-varyant (temiz/şablonsuz/kısa-muaf); Türkçe-FP çıkarsa ÖNCE B1-mojibake.
- **Model beyanı ≠ fiilî:** aynı-oturum spawn oturum-modelini kullanır (tanımlar oturum-başı) → fiilî-doğrulama YENİ oturumda, transcript'ten.
- check_settings_template_sync + check_rule_gate_coverage yeşil (çakışan checklist-no böyle yakalandı: FE-38→39).

## B21 — guard TETİK sözleşmesi (`claude/workflows/guard.template.yml` + `.github/workflows/`)
```bash
python tests/fixtures/workflow_tetik_dupe/run.py          # 9/9 beklenir
# MUTASYON (zorunlu): şablondaki `    branches: [main]` satırını SİL → 6/9, exit 1
```
- **Değişmez:** `push:` DALSIZ bırakılmaz. Dalsız `push:` + `pull_request` = PR dalına atılan
  her push'ta AYNI head SHA iki koşuda doğrulanır (2026-08-13'te 5 PR döngüsünde ölçüldü).
- **Kontrol grubu hazır:** DEV_CORE'un kendi `core-ci.yml`'i baştan beri doğru desende →
  fixture V6 onu okur; V6 kırmızıya dönerse fix yanlış yöne genişletilmiştir.
- ⚠ **`import yaml` YAZMA** — repo pyyaml taşımaz (core-ci yalnız requests/urllib3/python-dotenv
  kurar); `on:` çözümleyicisi bu yüzden elde yazılmıştır. PyYAML'lı çapraz kıyas LOKAL kanıttır.
- ⚠ **CI YAML'ı lokalde koşturulamaz** → asıl doğrulama merge SONRASI canlıdır:
  `gh run list --repo <ORG>/<PROJE_REPO> --workflow guard.yml` çıktısında **`ev=push br=<feature>`
  satırı OLMAMALI**; döngü başına 2 koşu (pull_request + main-push) görülmeli.
- ⚠ **Şablon→proje yayılımı GATE'Lİ DEĞİL:** C-TPL-01 (`check_settings_template_sync`) yalnız
  `settings.template.json` hook envanterini denetler; `guard.yml` kopyaları ELLE senkronlanır.
# EKLENECEK REÇETE — `core/governance/infra-test-recipes.md`

> **Lider için:** `## B9 — run_all + validator ailesi` bölümünün altına, `### B9b`'den **sonra**
> ekle (aynı ailenin üçüncü alt-reçetesi).

---

### B9c — FM imzası ↔ kılavuz senkronu (CLC-SCR7, 2026-08-18; güncellendi 2026-10-18)

> → **güncel sözleşme: B83** (kaynak yolu `fm_doc_sync_sources` beyanı, boş env, çift kayıt-id).
> Bu bölüm korpusun çekirdek değişmezlerini taşır; sayılar B83 ile aynıdır.

- **Tek komut:** `python tests/fixtures/fm_imza_doc_sync/run.py` → **20/20**. Her vektör kendi
  sandbox'ını kurar (sahte proje kökü: `project.yaml` + `fm_doc_sync_sources` beyanı +
  `<source_root>/…/*.func.abap`; sahte core kökü: `playbook/*.md`) ve `finally` ile siler.
  Gate GERÇEK dosyasından koşar.
- **ON BİR MUTASYON — hiçbiri diğerini kapsamaz** (biri tam puan verirse korpus o değişmez için
  BOŞTUR; CORE-07: düşen küme `_BEKLENEN_DUSEN` pinine EŞİT olmalı, değilse exit 2). ⚠ **KİP BİÇİMİ 2026-08-29'da DEĞİŞTİ (kayıt Q210):** eski `--mutasyon <ad>` (iki
  argüman) **KALDIRILDI** — batarya keşfi tek-argüman biçimini tanır. Ölçülen pinler
  (2026-10-18 delta kapısı turu, taban 20/20; `python tests/run_battery.py fm_imza_doc_sync` →
  12/12 PASS):

  | kip | sonuç | düşen vektör(ler) |
  |---|---|---|
  | `--mutasyon-capa` | 19/20 | V8 |
  | `--mutasyon-eksik` | 18/20 | V1 + V2 |
  | `--mutasyon-hayalet` | 19/20 | V4 |
  | `--mutasyon-failopen` | 19/20 | V5 |
  | `--mutasyon-blok` | 19/20 | V9 |
  | `--mutasyon-sabityol` | 19/20 | V15 |
  | `--mutasyon-skipok` | 18/20 | V12 + V20 |
  | `--mutasyon-bosenv` | 17/20 | V16 + V19 + V20 |
  | `--mutasyon-ciftid` | 19/20 | V18 |
  | `--mutasyon-ayracenv` | 18/20 | V19 + V20 |
  | `--mutasyon-gerekce` | 18/20 | V12 + V20 |

  Mutasyon **TAM-EŞLEŞMELİ** metin cerrahisidir; çapa 1 kez geçmiyorsa ya da mutant
  derlenmiyorsa koşucu **exit 3 ile DURUR** (sessiz no-op ya da her vektörü düşüren bozuk
  kaynak = sahte "yakalandı"). Beklenen kümeyle düşüş **exit 1**, SAPMA **exit 2**.
  Geçersiz/eski kip → `[KULLANIM]` + **exit 2** (init ile aynı; 1 yalnız "beklenen kümeyle düştü" demektir).
- **DURUM AYRIMI korpusun çekirdeğidir** ("bakamadım" ≠ "temiz"): V5 blok yok → **exit 2** ·
  V6 belge dosyası yok → **exit 2** · V7 beyan VAR ama ABAP kaynağı yok → **exit 2**
  (`beyan ettiği kaynak YOK`; bağ kopuk, "üreteç yok" ile aynı şey değil) · V8 imza ayrıştırma
  **çapası** (`IV_PROGRAM`) düştü → **exit 2** · V12 beyan YOK → **exit 0 + `[SKIP] ATLANDI` +
  `KAPSAM SIFIR`** (sessiz `[OK]` basılmaz) · V13 bozuk beyan / V14 bilinmeyen kayıt-id /
  V18 aynı kayıt-id iki kez → **exit 2**.
- ⛔ **SİLİNMEZ FP ÇAPALARI:** **V9** blok DIŞINDAKİ `IS_LAYOUT`/`IT_OUTTAB` gibi BAŞKA API
  parametreleri HAYALET sayılmaz · **V10** aynı token'ın markdown biçim varyantları
  (`**IV_DYNPRO**`, `` `IV_CUA_MERGE` ``, `### IV_PROGRAM`, `<b>IT_BUTTONS</b>`) **belgeli**
  sayılır · **V11 ÜÇÜNCÜ BAĞLAM** farklı imza ŞEKLİ (`REFERENCE(...)` + `CHANGING` + imza içi
  yorum + karışık harf) · **V15 ÜÇÜNCÜ BAĞLAM** başka `source_root` + başka modül/paket yolu +
  blok-liste beyanı · **V16** boş env (`IX_FM_DOC_SYNC_SOURCES=""`) yaml beyanını EZMEZ ·
  **V17** dolu env yaml'ı ezer (kontrol) — çıktı beyanın kaynağını (`env …` / `project.yaml`) yazar ·
  **V19** yalnız ayraç env (`","`) yaml beyanını EZMEZ ("boş" kararı ayrıştırmadan SONRA) ·
  **V20** ayraç/boşluk env + yaml yok → `[SKIP]` gerekçesi gerçekten bakılan iki kaynağı söyler.
- **Warn-first sözleşmesi:** `--strict` **NO-OP** (`run_all_validators --strict` bayrağı tüm
  validator'lara iletilir; terfi ADR 0019 §54 gereği ayrı karar). Bulguda exit 1 isteyen
  tüketici `--bulguda-exit1` verir (V2 bunu ölçer).
- **Gerçek-bağlam kontrolü (fixture DIŞI, gerekince tekrarlanır):** geçici bir sandbox projeye
  FM kaynağının ilgili sürümünü koy, `project.yaml`'a beyan satırını yaz
  (`fm_doc_sync_sources: ["screen_gen:<MOD>/<PKG>/functions/<FM>.func.abap"]` — yol
  `source_root`-göreli) ya da aynı değeri `IX_FM_DOC_SYNC_SOURCES` ile ver; gate'i
  `--core <belge kökü>` + `CLAUDE_PROJECT_DIR=<sandbox>` ile çağır. Beyan satırı YOKSA gate
  `[SKIP] … KAPSAM SIFIR` basar — bu bir ölçüm DEĞİLDİR. Ad-hoc yöntem, kalıcı betik YOK
  (makine yolu gömmemek için).
- ⚠ **Ad sözleşmesi:** gate adında **"freshness" GEÇMEZ** — `run_all_validators --quick`
  (pre-commit) o deseni atlar. Ad değişirse pre-commit'te sessizce ölür; regresyon çapası:
  `--quick` çıktısında gate satırının GÖRÜNMESİ (aynı koşuda "Playbook freshness" `[SKIP]`).

## B22 — `populate_tables.py` unit_kind kararı (CURR ↔ QUAN) + CSV kolon sözleşmesi
- Korpus: `python tests/fixtures/populate_tables_unit_kind/run.py` → **16 senaryo + 4 mutasyon**,
  exit 0. Suite içinden: `python tests/run_fixture_tests.py` (OZEL_TESTLER üyesi).
- Mutasyonlar korpusun **İÇİNDEDİR** (kaynak metni yamalanır; eski sürümü `git show` ile
  çekmeye gerek YOK) ve koşucu ayrıca **"yama tuttu mu"** kanıtı basar — yama bugünkü kaynağa
  uymazsa `sahte-yesil riski` ile exit 1 (mutasyonun sessizce NO-OP'a dönmesine karşı).
- ⚠ **Fixture'ın kendi dersi (iki tane):**
  1. `populate_tables` import anında `io.TextIOWrapper(sys.stdout.buffer)` kurar. Yalnız
     `sys.stdout`'u geri koymak **YETMEZ** — wrapper GC'ye girince sardığı GERÇEK buffer'ı
     KAPATIR ve sonraki `print` *"I/O operation on closed file"* ile patlar (ölçüldü). Korpus
     import sırasında stdout'u atılabilir bir `BytesIO`'ya bağlar.
  2. İkinci sinyal (referans DTEL) mutasyonu önce **KAÇIYORDU**: sinyal sökülünce sonuç yine
     `quantity` çıkar (varsayılan aynı yön) → annotation'a bakan çapa ayırt edemez. Ayırt edici
     **uyarı-İZİ**dir (çözüldüyse uyarı YOK, varsayılana düşüldüyse VAR) + yön-ikizi `S4b`
     (Z'li tutar DTEL'i + standart CUKY ref → currency).
- **ÜRETİCİ↔DENETÇİ mutabakatı:** DTEL sözlüğü `scripts/utils/ddic_semantics.py`'de TEK
  kaynaktır; `check_cds_currency_reference.py` de oradan import eder. Sözlüğe dokunulursa
  **İKİ** korpus koşulur: `populate_tables_unit_kind` + `cds_curr_satir_yorumu` (HARİTA
  ikisini de bağlar).
- ⚠ **Suite hijyeni (bu turun ürünü DEĞİL, gözlendi):** `run_fixture_tests.py` koşumu repo
  kökünde gitignored bir `.conn_adt` **BIRAKIR**; **ikinci ardışık koşumda**
  `conn_cift_anahtar`'ın "tier YOK → UNKNOWN" vektörü `tier=DEV` okuyup FAIL verir (123/124).
  Temiz ölçüm için koşumdan önce `rm -f .conn_adt`. Ayrı kuyruk kalemi.

## B23 — `infra_write_guard` (infra yüzeyine ana-oturum yazımı BLOK)
- Korpus: `python tests/fixtures/infra_write_guard/run.py` → **47/47**, exit 0. Suite içinden:
  `python tests/run_fixture_tests.py` (OZEL_TESTLER üyesi).
  ⚠ *(Bu blok 2026-08-29'a kadar **26/26 + 2 mutasyon** diyordu — BAYATTI. Kabuk kolu (kayıt #47)
  ve koşucu daraltması eklendiğinde sayı güncellenmemişti; rakam iki yerde yaşarsa biri bayatlar.)*
- **YEDİ mutasyon, yedisi de koşulur** (hiçbiri diğerini kapsamaz; herhangi biri tam puan
  verirse korpus o değişmez için BOŞTUR):
  `--mutasyon-blok` → **33/47** · `--mutasyon-cokme` → **35/48** (düşen: B10 + S4/S7/S9 kaba-ağ
  FP'si + koşucu sınıfı B11/B12/S12b + kabuk kolu; M1 vektörü `GUARD-COKTU` izini arar)
  `--mutasyon-bash-kol` → **42/47** · `--mutasyon-bash-cwd` → **46/47**
  **Koşucu daraltmasının ÜÇ parçası** (her biri TEK BAŞINA daraltmayı NO-OP yapar):
  `--mutasyon-kosucu-haric` → **44/47** (B11·B12·S12b) · `--mutasyon-kosucu-sinif` → **44/47**
  (AYNI üçü) · `--mutasyon-kosucu-proje` → **46/47** (YALNIZ B13; diğer ikisi onu DÜŞÜRMEZ).
- ⭐ **KOŞUCU ↔ KORPUS AYRIMI (2026-08-29 daraltması) — dokunmadan önce oku:** `_HARIC` fixture'ı
  tek parça sayıyordu. Artık **koşucu** (`tests/fixtures/<ad>/run.py` · `tests/run_*.py` · proje
  `scripts/validators-local/fixtures/**.py`) korunan sınıfta, **korpus** (`bad/`·`good/`·sahte
  ağaçlar) serbest. ⛔ **YALNIZ `_HARIC`'i daraltmak NO-OP'tur:** `_HARIC` tamamen kapatılınca
  `tests/` altındaki 139 dosyadan korunan sınıfa giren **1** tanedir ve o bir KORPUS dosyasıdır
  (`…/cekirdek_ikizi/scripts/mevcut.py`); 90 koşucunun hiçbiri yakalanmaz, çünkü `_KORUNAN_CORE`
  desenlerinin tamamı `^scripts/` ile başlar. Üç parça (istisna + core deseni + proje deseni)
  BİRLİKTE gerekir — `_ARACLAR`/Bash NO-OP tuzağının ikizi.
  **Gerçek-korpus ölçüm reçetesi (FP avı, fixture'dan ÖNCE koş):** `_HARIC`'i `re.compile(r"(?!x)x")`
  ile kapat, `tests/**` + proje `validators-local/**` üzerinde `_sinif()` çağır, koşucu/korpus
  ayrımını say. Beklenen: recall 92/92 (core) + 3/3 (proje), FP **0**.
  ⛔ `_KABA` (çökme ağı) BİLEREK genişletilmedi: alt-dizge testidir, `run.py` her projenin
  dosyasını yakalardı ⇒ çökme altında koşucu sınıfı serbest kalır (B10 ile aynı sınıf sınır).
  ⛔ **AÇIK KALEM:** kardeş `post_validate._INFRA_HARIC` (`:102`) hizalanmadı — nudge koşucuları
  hâlâ "infra değil" sayıyor (blok kolu yazımı zaten durdurduğu için canlıda etkisi ölçülmedi).
- Mutasyonlar **korpusun içinde** ve **bugünkü kaynaktan** üretilir (git ref'i YOK → "fix merge
  olunca taban kayar" tuzağı yapısal olarak yok). Desen tutmazsa koşucu **exit 3** verir ve
  **hiçbir sayı raporlamaz**.
- **Kimlik ayrımının kanıt tabanı** (guard'a dokunan HERKESİN bilmesi gereken tek şey): ana
  oturum payload'ında `agent_type`/`agent_id` **YOKTUR**, alt-ajanda **VARDIR**; `agent_type`
  ajan tanımının `name:`idir. Şema değişirse guard sessizce ya herkesi bloklar ya kimseyi —
  ölçüm reçetesi: sandbox proje + `.claude/settings.json`'a stdin'i dosyaya döken bir
  PreToolUse hook'u + `claude -p "... Task ile <ajan-tipi> alt-ajanı Write yapsın"`.
- ⚠ **Korpusun kendi dersleri:** (1) `--mutasyon-cokme`de S4/S7/S9'un düşmesi **kusur değil**,
  fail-closed degrade'in fiyatıdır — kaba ağ marker/istisna okumaz. (2) **B10 çökmede kaçar**
  (`scripts/**/*.py` sınıfı kaba ağda yok); kaba ağı genişletmek her projenin `scripts/*.py`'ını
  bloklardı ⇒ bilinçli sınır. (3) K4 bugün **exit 1** ölçüyor = kopuk junction'da guard devre
  dışı (`hook_shim._FAIL_CLOSED` üyesi değil); vektör `{1,2}` kabul eder, böylece lider bu
  kararı verdiğinde test kırılmaz, yalnız etiketi değişir.
- **Dokunulursa BİRLİKTE koşulacaklar:** `negatif_test_harness` (V13/V16 sınıf kaydı) ·
  `fs_docstd` (aynı yüzeydeki `post_validate` infra-express nudge'ı) · `run_guard_fixture_tests`
  (aynı matcher'daki `pre_tool_guard`).

## B24 — `check_cds_currency_reference` KAYNAK-TİPİ tespiti + çıkış-kodu sözleşmesi
- Korpus: `python tests/fixtures/cds_curr_kaynak_tipi/run.py` → **19/19**, exit 0.
  Mutasyon: `... run.py --mutasyon` → **4/4 ayırt edici**. Suite içinden:
  `python tests/run_fixture_tests.py` (OZEL_TESTLER üyesi; HARİTA satırı validator'a bağlı).
- **ÇIKIŞ-KODU SÖZLEŞMESİ (bu turda yazıldı, tüketicisi `run_review` rc!=0 → FAIL):**
  `0` = DENETLENDİ, BLOCKER yok (WARNING olabilir) veya table-function bilinçli atlandı ·
  `1` = DENETLENDİ, en az 1 BLOCKER · `2` = **ÖLÇÜLEMEDİ** (dosya yok VEYA kaynak tipi
  tespit edilemedi). rc=0 ile "bakmadım"ı ifade etmek YASAK — kusurun kendisi buydu.
- **Korpus CLI üzerinden (subprocess) ölçer**, fonksiyon import ederek DEĞİL: ölçülmek
  istenen değişmez `run_review`'in gördüğü ÇIKIŞ KODU'dur; `main()`'deki dallanma
  fonksiyon-seviyesi testte görünmez.
- ⚠ **Mutant nerede yaşar:** kopya **gerçek `scripts/validators/` dizinine**
  `_mutant_*.py` adıyla yazılır (finally'de silinir). Validator kendi yolundan
  `parents[1]` ile `utils.ddic_semantics`'i import eder → tempdir'e kopyalanırsa import
  ÖLÜR, her mutasyon "yakalandı" görünür (SAHTE-KIRMIZI).
- **İki değişmez → iki mutasyon** (M3/M4 ek kapılar): `M1` eski alt-dizi mantığı geri →
  A-vektörleri düşer · `M2` fail-open (rc=2 yerine 0) → B1/B2/B3 düşer · `M3` abstract
  entity 'table' yoluna → A4 düşer (FP kapısı) · `M4` TF atlaması sökülü → C5 düşer.
- ⚠ **Kill edilemeyen aday, bilerek yazılmadı:** tespit fonksiyonundaki `yorumu_kirp`
  çağrısı savunmacıdır ama ÖLÇÜLEBİLİR etkisi yok (`// define view` satırı zaten
  `^\s*define` anchor'ına uymaz) → onun için mutasyon UYDURULMADI.
- **Dokunulursa BİRLİKTE koşulacaklar:** `cds_curr_satir_yorumu` (V1, aynı denetçi) ·
  `populate_tables_unit_kind` (B-13, aynı DTEL sözlüğü) — HARİTA üçünü de bağlar.
- **Gerçek-korpus regresyon reçetesi (tüketici projede):** validator'ı `<source_root>`
  altındaki tüm `*.cds|*.asddls|*.ddl|*.ddls` dosyalarına koş, rc dağılımını fix ÖNCESİ
  sürümle karşılaştır. Beklenen: yalnız daha önce "tespit edilemedi" diyen dosyaların
  çıktısı değişir, geri kalan **BAYT AYNI** kalır.

## B25 — PARTİ-1 "sessiz veri bozan" dörtlüsü (msgtext guard · aktivasyon notu · çıktı dürüstlüğü)
- Üç korpus, hepsi OZEL_TESTLER üyesi (suite içinden de koşar):
  `python tests/fixtures/msgtext_uzunluk_guard/run.py`     → **8 senaryo + 3 mutasyon**, exit 0
  `python tests/fixtures/ddic_aktivasyon_notu/run.py`      → **9 senaryo + 4 mutasyon**, exit 0
  `python tests/fixtures/cikti_iddiasi_durustlugu/run.py`  → **9 senaryo + 3 mutasyon**, exit 0
  Tam suite: `python tests/run_fixture_tests.py` → **130/130** (⚠ önce `rm -f .conn_adt`, bkz. B22 notu).
- **Mutasyonlar korpusun İÇİNDEDİR** ve BUGÜNKÜ kaynaktan üretilir (git ref'i YOK ⇒ "fix
  merge olunca taban kayar" tuzağı yapısal olarak yok). Her koşucu ayrıca **"yama tuttu mu"**
  kanıtı basar; yama bugünkü kaynağa uymazsa sahte-yeşil yerine FAIL verir.
- ⚠ **stdout gaspı (B22'nin dersi, burada da geçerli):** `populate_message_class`,
  `run_pretty_printer` ve `sap_sync_pull` import anında `io.TextIOWrapper(sys.stdout.buffer)`
  kurar. Yalnız `sys.stdout`'u geri koymak YETMEZ — wrapper GC'ye girince sardığı GERÇEK
  buffer'ı KAPATIR. Üç korpus da import sırasında stdout'u **atılabilir bir BytesIO**'ya
  bağlar ve wrapper'lara referans tutar (`_mod_refs`). Bu satırlar SİLİNMEZ.
- ⭐ **METİN ARAMASI İKİ KEZ YANILDI — çapalar AST'dir, `in` değil** (ilk koşumda ikisi de
  gerçekleşti, kayıt dürüstlük için):
  ① `"push_object" in src` → `run_pretty_printer` **docstring'inde** *"push_object.py ile yaz"*
     yazdığı için "YAZMA çağrısı var" sandı (sahte-KIRMIZI). Çözüm: `ast` ile GERÇEK `Call`
     adları toplanır; yorum/docstring/dize sayılmaz.
  ② `"_alt_include_uyar(obj" in src` → fonksiyonun kendi **`def` satırıyla** eşleşti ve çağrı
     sökülmüş olsa bile True döndü ⇒ **M2 mutasyonu KAÇTI**. Çözüm: `_kablolu_mu()` — `main`
     gövdesinde `ast.Call` arar. **Çağrı ile TANIM metinde birbirine benzer; AST ayırır.**
- **Değişmez ↔ mutasyon eşlemesi** (biri diğerini KAPSAMAZ; herhangi biri tam puan verirse
  korpus o değişmez için BOŞTUR):
  `msgtext`: M1 guard'ı sök (tespit) · M2 yalnız İLK ihlali raporla (tamlık) · M3 eşik 73→200 (değer)
  `aktivasyon`: M1 boş listede de bas (gürültü) · M2 geçersiz `--type` (üretici↔tüketici) ·
                M3 çağrıyı sök (kablolama) · M4 non-ASCII geri koy (C-ENC-01)
  `çıktı`: M1 `applied to` geri (iddia) · M2 uyarıyı sök (sessizlik) · M3 marker'ı yerel
           kopyaya çevir (tek-kaynak)
- ⭐ **ÜRETİCİ↔TÜKETİCİ vektörü (S3, `ddic_aktivasyon_notu`):** notun bastığı `--type` değeri
  `activate_object.py`'nin argparse `choices`'ından **canlı çözülür** (`object_types`
  import edilir), metin kıyası YAPILMAZ. `list_supported_types()`/`OBJECT_TYPE_ALIASES`
  değişirse bu vektör kırılır — istenen davranış: notun bastığı komut geçersizleşmesin.
- **FP çapaları (ayırt edicilerle AYNI vektöre konmaz):** `msgtext` S2/S3/S5/S6/S8 ·
  `aktivasyon` S2 (boş liste sessiz) · `çıktı` B2 (alt-include yoksa sessiz) + B1 içindeki
  komşu-sınıf çapası (`ZCL_BASKA.ccimp.abap` uyarıya KARIŞMAMALI).
- **Dokunulursa BİRLİKTE koşulacaklar:** `populate_tables.py`'ye dokunan her tur
  `populate_tables_unit_kind` (B22) **ve** `ddic_aktivasyon_notu`'nu koşar (HARİTA ikisini de
  bağlar). `source_drift.py`'ye dokunan tur `cikti_iddiasi_durustlugu`'nu koşar
  (`_CLASS_SUBSOURCE_MARKERS` oradan import edilir).
- ⚠ **DOĞRULANAMADI (canlı):** dördü de SAP'ye karşı koşulmadı — fixture'lar SAP'yi taklit
  eder / sahte client kullanır. İlk gerçek kullanımda doğrulanacak: ① uzun metinli CSV'de
  fail-closed'ın CSRF/LOCK/PUT'a **hiç gitmediği** ② `populate_*` kapanış notunun gerçek
  koşumda göründüğü ve komutun **çalıştığı** ③ `run_pretty_printer`'ın yeni metinleri.

## B26 — PARTİ-2 "sahte yeşil" dörtlüsü (cds-derinlik · transport-sıfır · pre-commit · süit hijyeni)
- Dört korpus (hepsi OZEL_TESTLER üyesi):
  `python tests/fixtures/cds_curr_eksik_annotation/run.py`      → **9 senaryo + 5 mutasyon**, exit 0
  `python tests/fixtures/transport_sifir_kaniti/run.py`         → **7 senaryo + 3 mutasyon**, exit 0
  `python tests/fixtures/precommit_junction_failclosed/run.py`  → **8 senaryo + 2 mutasyon**, exit 0
      (⭐ Q247, 2026-09-09: 4→8; H1-H4 **hijyen** çapaları. ⚠ Koşum ORTASINDAKİ
       `-> 4/4 senaryo PASS` satırı yalnız ŞABLON senaryolarını sayar; hijyen çapaları
       mutasyonlardan SONRA koşar ve **kapanış** satırında toplanır — batarya bu ara
       satırı okur, `4/4` görmen NORMALDİR, otorite `PASS — 8 senaryo` satırıdır.)
  `python tests/fixtures/suite_ortam_hijyeni/run.py`            → **5 senaryo + 3 mutasyon**, exit 0
  Tam suite: `python tests/run_fixture_tests.py` → **134/134**.
- ⭐ **İDEMPOTANS ARTIK KORPUS-DIŞI BİR ADIMDIR (elle koş, B22'nin açık kalemi buydu):**
  süiti **arka arkaya İKİ KEZ** koş; ikisi de **134/134** vermeli. Ölçüldü 2026-08-20:
  fix ÖNCESİ 130 → **129** (`conn_cift_anahtar` SAPMA), fix SONRASI 134 → **134**.
  Korpusa konmadı çünkü iki tam koşum ≈ 6 dk; `suite_ortam_hijyeni` bunun yerine
  hijyen fonksiyonlarını + AST kablolamasını ölçer.
- ⚠ **KİRLİ ORTAM SONDASI:** repo kökünde koşumdan ÖNCE `.conn_adt` varsa süit artık
  **görünür uyarı** basar. O uyarıyı gördüğünde sonucu KANIT SAYMA — `rm -f .conn_adt`
  ile temiz ölçüm al. ⛔ Süit, koşum öncesi VAR OLAN dosyayı **SİLMEZ** (kullanıcınındır);
  yalnız kendi ürettiğini siler. `suite_ortam_hijyeni` S4 tam bunu çivilliyor.
- ⚠ **`cds_curr_eksik_annotation` MUTANTI GERÇEK `scripts/validators/` DİZİNİNDE yaşar**
  (`_mutant_cds_curr.py`, finally'de silinir) — B24'ün dersi: validator kendi yolundan
  `parents[1]` ile `utils.ddic_semantics`'i import eder; tempdir'e kopyalanırsa import
  ÖLÜR ve HER mutasyon "yakalandı" görünür (SAHTE-KIRMIZI).
- ⚠ **`transport_sifir_kaniti` iki tuzağı belgeler (ikisi de bu turda YAŞANDI):**
  ① Mutasyon için TÜM modülü `exec` ETME — modül-seviyesi yan etkiler
     `SAPConnectionError` fırlatır ve koşucu bunu *"mutasyon YAKALANDI"* sayar
     (**çökme ≠ FAIL**; üç mutasyonun üçü de böyle sahte-yeşil verdi). Çözüm: AST ile
     yalnız fonksiyon bloğunu ayıkla, **dekoratörü ATLA** (`@profil_tool` profil
     çözümü `.conn_adt`ye gider), globals olarak gerçek modülün namespace'ini ver.
  ② Sahte client stub'ı **fonksiyonun KENDİ globals'ına** uygulanmalı; yalnız
     `query` modülüne uygulanırsa mutant globals KOPYASINDAKİ gerçek `_get_client`i
     görür ve GERÇEK SAP bağlantısı dener.
- ⚠ **`precommit_junction_failclosed` GERÇEK git deposu + GERÇEK kabuk kullanır:**
  şablon `git rev-parse --show-toplevel` çağırır; sahte dizin sessizce BAŞKA bir ağacı
  gösterirdi ("kod ≠ kablolama"nın kabuk yüzü). `sh` yoksa korpus **exit 1** verir
  (sessiz geçme YOK).
- ⭐ **Metin çapası İKİ KEZ daha yanıldı (Parti-1'deki dersin nüksü) — çapa AST'dir:**
  `_alt_include_uyar(` ve `_ortam_hijyeni_bitir(` gibi adlar fonksiyonun kendi `def`
  satırıyla eşleşir; ayrıca docstring'de TARİHÇE olarak alıntılanan çürütülmüş cümle
  "hâlâ öğretiyor" sanılır. ⇒ Çürütülmüş cümle `query.py` docstring'inde **bilerek
  yeniden yazılmıyor** ve kablolama soruları AST ile sorulur.
- **Dokunulursa BİRLİKTE koşulacaklar:** `check_cds_currency_reference.py`'ye dokunan
  tur **dört** korpus koşar: `cds_curr_satir_yorumu` (V1) · `cds_curr_kaynak_tipi` (V2,
  `--mutasyon` dahil) · `populate_tables_unit_kind` (B-13, aynı sözlük) ·
  `cds_curr_eksik_annotation` (derinlik). HARİTA dördünü de bağlar.
- **GERÇEK-KORPUS REGRESYON REÇETESİ (①):** validator'ı `<source_root>` altındaki tüm
  `*.cds` dosyalarına ESKİ ve YENİ sürümle koş, **rc dağılımını** karşılaştır.
  Beklenen: rc dağılımı **DEĞİŞMEZ** (WARNING build'i durdurmaz), yalnız
  `C-CDS-CUR/QUAN-05` satırları eklenir. Ölçüldü: 233 dosya · rc değişen **0** ·
  yeni bulgu **46**.
- ⚠ **DOĞRULANAMADI (canlı):** ② SAP'ye karşı koşulmadı. Sahte-sıfırın KÖK SEBEBİ
  (araç hangi sorguyu koşuyor da `E070`'i ıskalıyor) **gateway'in canlı ölçümüdür**;
  bu tur yalnız SÖZLEŞMEYİ düzeltti. ③ gerçek bir projede junction kırıp commit
  denemesiyle bir kez teyit edilmeli (fixture sentetik depo kullanır).

## B27 — PARTİ-2b şablon + manifest üçlüsü (.rules.md.tmpl · spawn-brief/lint · behavior_manifest)
- İki korpus (ikisi de OZEL_TESTLER üyesi):
  `python tests/fixtures/sablon_zorunlu_maddeler/run.py` → **14 senaryo + 7 mutasyon**, exit 0
    ⚠ *güncellendi 2026-09-13 (Q193②):* bu satır **11 + 5** diyordu. `Class` ekseni KAPANDI; A4/A5 + M4/M5
    kapanışa ve üreticiye (bootstrap `PKG_NOZ`) taşındı, A6–A8 + M6/M7 eklendi — ayrıntı **B44 (b)**.
    ⚠ *güncellendi 2026-08-29:* A4/A5 + M4/M5 `6e4a1ec`'te eklenmişti, reçete o gün güncellenmemişti
    (9+3 yazıyordu — bayat iddia). A4/A5 çapası aynı gün **`Class` eksenine taşındı**: dayandığı
    Message Class çelişkisi kapandı, `Class` çelişkisi (`ZCL_{PKG}_*` ↔ canlı kısaltılmış biçim `ZCL_<PKG#>_*`) açık kaldı.
  `python tests/fixtures/manifest_secici_onay/run.py`    → **9 senaryo + 4 mutasyon**, exit 0
  Dokunulan hook regresyonu: `python tests/fixtures/prior_art_kb01/run.py` → **17/17**.
  Tam suite: `python tests/run_fixture_tests.py` → **136/136**.
- ⭐ **ÖNEKLER KORPUSTA KOPYALANMAZ:** `sablon_zorunlu_maddeler` DDIC öneklerini
  `standards/01-naming.md` **§4.4.5 tablosundan OKUR**. İkinci bir kopya tutulsaydı
  bayatlar ve korpus standardı değil **kendi ezberini** doğrulardı. Standardın tablo
  biçimi değişirse `_std_ddic_onekleri()` boş döner → A1 kırmızı (fail-loud, sessiz
  geçme yok).
- ⚠ **Şablon mutasyonu DİSKE yazılır** (`.rules.md.tmpl` geçici olarak yamalanır) ve
  `finally` ile geri alınır; koşucu ayrıca **kalıntı kontrolü** basar. Mutasyon artığı
  kalırsa süit FAIL verir — çünkü kalıntı bir sonraki koşumda **sessiz bozulma** olurdu.
- ⭐ **`brifing-lint` yeni ekseni DAR — genişletmeden ÖNCE TABANI ÖLÇ.** Ölçüm
  (587 gerçek brif, transcript korpusu, `utils.claude_paths.transcript_dizini`):
  | Eksen | Ateşleme |
  |---|---|
  | ham *"ENGELLENIRSEN maddesi var mı?"* | **%86,7** ⇒ KULLANILAMAZ (uyarı körlüğü) |
  | **DAR** (başka-ağaç **+** yazma işi, madde yok) | **%16,0** (kapsam %18,4) |
  | mevcut `GOREV` ekseni (kıyas tabanı) | %25,0 |
  | KB-01 ekseninin ölçülmüş gürültü tabanı | %13,9 |
  | ⛔ `T3-KİMLİK` (2026-08-21, **GERİ ALINDI aynı gün**) | %4,8 — *bant altı* ama **precision 0** |
  | ⛔ `DEPLOY` (2026-08-21, **GERİ ALINDI aynı gün**) | %5,3 — *bant altı* ama **precision 0** |

  ⛔⛔ **BU TABLONUN KENDİSİ YANILTTI — son iki satır o yüzden burada.** Tablo yalnız
  *ateşleme* ölçüyor; 2026-08-21'de iki eksen bu tabloya bakılarak (*"%4,8 ve %5,3, bant
  altı ✅"*) kabul edildi ve **isabetleri sıfır** olduğu için aynı gün geri alındı (609
  gerçek brif: `T3-KİMLİK` 30 ateşlemenin 30'u salt-okur; `DEPLOY` 32 ateşlemenin 0'ı
  gerçek deploy işi). **Düşük ateşleme, doğru ateşleme demek değildir** — bir eksen
  ancak ateşleme **<%13,9** *ve* precision **≥%70** *ve* recall **≥%50** ile kabul edilir.
  Alet: `governance/research/brifing-lint-olcum-2026-08-21/precision_harness.py`.
  Kaldırma kaydı: `governance/removed-controls.md` (B8 bölümündeki ders bloğu da oku).
  ⛔ Ekseni gevşetmek (ör. `yazma` şartını kaldırmak) korpusta **M3 mutasyonudur** ve
  B3 (yalnız-okuma FP çapası) onu kırar.
- ⭐⭐ **`ŞABLON` ekseni GERÇEK POZİTİFTİR — oranına bakıp GEVŞETME (ölçüm 2026-08-21).**
  Tüm korpusta ateşleme **%55,5** görünür ve bu, yukarıdaki bandın (**<%13,9**) çok
  üstünde olduğu için *"gürültülü eksen, gevşetelim"* diye okunmaya AÇIKTIR. **Yanlış
  okumadır.** Kontrol grubu: aynı gün öğleden sonra R2 şablonu **tam doldurulan 3 brifin
  3'ünde de ateşleme %0,0**. Yani eksen gürültü üretmiyor — **başlıksız brifi doğru
  işaretliyor**; yüksek oran korpusun çoğunun şablonsuz yazılmış olmasından geliyor,
  eksenin isabetsizliğinden değil.
  📌 Kabul ölçütü **üç ayaklıdır** (ateşleme · precision · recall); bir eksen yalnız
  ateşleme oranına bakılarak ne kabul edilir ne reddedilir. Yukarıdaki iki ⛔ satırı
  *düşük oranın* yanılttığı vakadır; bu satır *yüksek oranın* yanıltabileceği ters
  vakadır. **İkisinin dersi aynı: oran tek başına karar vermez.**
  ⛔ Bu ekseni gevşetmek, 2026-08-21'de geri aldığımız hatanın **tersten tekrarı** olur.
- ⚠⚠ **`behavior_manifest`te İKİ GEVŞETME var — dokunmadan önce POZİTİF KONTROLLERİ oku:**
  (a) `worktrees` prune'da → FP çapası **S1**, pozitif kontrol **S2** (ana ağaçtaki gerçek
      nested `CLAUDE.md` hâlâ taranır).
  (b) `_hash` satır-sonunu normalize eder → FP çapası **S3**, pozitif kontrol **S4**
      (**tek karakterlik** gerçek değişiklik hâlâ yakalanır).
  ⛔ S2/S4 **SİLİNMEZ**: onlar olmadan iki gevşetmenin "kapıyı körletmediği" iddiası
  kanıtsız kalır. Mutasyonlar M1/M2 tam da bu iki değişmezi sınar.
- **`--only` sözleşmesi:** `generate --only <yol>` / `--only a,b` / tekrarlı `--only`.
  Fail-closed iki dal: bilinmeyen yol → `SystemExit` · manifest yokken `--only` →
  `SystemExit` (önce tam `generate`). ⛔ `verify` ile `generate` **tek** kıyas fonksiyonu
  (`_sapmalar`) kullanır — ayrışan iki kıyas mantığı bu evde daha önce kusur üretti.
- ⓘ `behavior-manifest.json` **gitignore'dadır** (makine-lokal) ⇒ değişikliği PR'da kimse
  göremez. Tek denetim yüzeyi `generate`in ÇIKTISIDIR; bu yüzden "ONAYLANAN / BEKLEMEDE"
  listeleri ve TOPLU ONAY uyarısı **çözümün parçasıdır**, kozmetik değil (S7 + M4).
- ⚠ **DOĞRULANAMADI:** yeni lint ekseninin **canlı bir spawn'da** ateşlediği ölçülmedi
  (hook kablolaması oturum başında yüklenir); kanıt sentetik payload + gerçek
  `_brifing_lint` fonksiyonudur. İlk gerçek spawn'da teyit et.
- ⚠ **AÇIK (bu turda dokunulmadı):** şablonun **Message Class** satırı üç kaynakta üç
  farklı (standart `MC` · şablon çıplak `{PKG}` · gerçek kullanım `{PKG}_MSG`) ve
  **Search Help** satırı hiç yok. İkisi de **kural kararıdır (K4)**, mekanik fix değil.

## B28 — PARTİ-3 iki GEVŞETME (itg_signoff biçim toleransı · worktree dışlama)
```bash
python tests/fixtures/gevsetme_pozitif_kontrol/run.py   # 11 senaryo + 5 mutasyon, exit 0
python tests/fixtures/itg_alan_dolulugu/run.py          # 11/11  (2026-08-01 sıkılaştırması)
python tests/fixtures/fs_docstd/run.py                  # 38/38  + 9 mutasyon (B9b)
python tests/run_fixture_tests.py                       # 137/137
```
- ⛔⛔ **BU KORPUSTA SİLİNEMEZ VEKTÖRLER VAR.** İki gevşetme **kullanıcı onaylı** ve onay
  *"kapıyı körletmediğini KANITLA"* şartıyla alındı. Kanıt şunlardır:
  | Vektör | Ne kanıtlar |
  |---|---|
  | **A2** boş şablon + `MUTABAKAT:[x]` → BLOCKER | doluluk denetimi ayakta |
  | **A3** tolere edilen başlık ama **BÖLÜM BOŞ** → BLOCKER | tolerans doluluğu yemedi |
  | **A4** prior-art **düzyazı** (referans izi yok) → BLOCKER | arama zorunluluğu ayakta |
  | **B2** ana ağaçtaki **gerçek** ihlal yakalanır | dışlama dedektörü öldürmedi |
  Bunlardan biri silinirse ilgili gevşetme **kanıtsız** kalır — geri al ya da yeniden kanıtla.
- ⭐ **SINIR MUTASYONU M3** (`_dolu_mu` hep `True`) korpusun en önemli vektörüdür: doluluk
  zinciri sökülünce **A3 kırmızı** olmalı. Yeşil kalırsa tolerans doluluğu yemiş demektir.
- **TOLERANSIN SINIRI ÖLÇÜLÜDÜR:** `_ARA = r"[^\n:]{0,24}"` — satır-sonu ve `:` dışlanır,
  en fazla 24 karakter. Sınırsız `.*` iki AYRI alanın başlığını birbirine bağlar ve **alan
  karışması** üretir. **A7** bu sınırı denetler ⇒ genişletmek isteyen A7'yi güncellemek
  ZORUNDA (sessizce genişletilemez).
- ⚠ **`check_itg_signoff`te İKİ DEĞER-ÇIKARMA BİÇİMİ var** (`_ALAN_BASLIK` = `Alan: değer`
  satırı · `_ALAN_MD_BASLIK` = markdown bölüm başlığı). ⛔ Markdown biçiminde **başlık
  satırının kendisi değere DAHİL EDİLMEZ** — edilseydi boş bir bölüm bile "dolu" görünürdü
  ve doluluk denetimi **sessizce ölürdü**. A3 tam bunu ölçer.
- ⚠ **Mutant GERÇEK `scripts/validators/` dizininde yaşar** (`_mutant_itg.py`, `finally`de
  silinir) — B24 dersi: validator kendi yolundan komşu modülleri çözer; tempdir'e
  kopyalanırsa import ölür ve HER mutasyon "yakalandı" görünür (SAHTE-KIRMIZI).
- ⭐ **WALK-PRUNE SINIFINI ADA GÖRE ARAMA.** Aynı küme repoda **üç farklı adla** sekiz
  validator'da yaşıyor: `_SKIP_SEGMENTS` ×4 · `_SKIP` ×1 · `_prune` ×3 (+ `behavior_manifest`
  yerel `prune`). `rg _SKIP_SEGMENTS` sınıfın **yarısını ıskalar** — doğru arama
  `rg "dirnames\[:\]"`. **B4** vektörü bu taramayı ad-bağımsız yapar ve yeni bir walk-pruner
  eklenip `worktrees` unutulursa kırılır.
  ⛔ Kümeleri TEK kümede birleştirme AYRI bir karardır: bilinçli olarak farklılar
  (ui5 dar · fs_docstd `archive` taşır).
- ⚠ **DOĞRULANAMADI:** worktree çiftlenmesi (ölçülmüş 87→174) bugün **canlı repro
  edilemedi** — projede şu an **sıfır** worktree var. FP sentetik ağaçla yeniden üretildi
  (B1) ve M4/M5 onu geri getirdi. Gerçek ortamda ilk worktree açıldığında sayının
  tekilleştiği bir kez teyit edilmeli.
- **Dokunulursa BİRLİKTE koşulacaklar:** `check_itg_signoff.py` → `itg_alan_dolulugu`
  **VE** `gevsetme_pozitif_kontrol` (biri doluluğu, öteki toleransı ölçer; HARİTA ikisini
  de bağlar). `check_fs_no_analysis_log.py` → `fs_docstd` (9 mutasyonuyla) **VE**
  `gevsetme_pozitif_kontrol`.

## B29 — PARTİ-4 son parti (kapsam paydası · kök izolasyonu · JSON kaçışı · kum sızıntısı · offline MCP · SAP'siz ui-smoke · Bash tetiği)
- Yedi korpus (hepsi OZEL_TESTLER üyesi), tek tek koşum:
  `python tests/fixtures/validator_kapsam_paydasi/run.py`        → **31 senaryo + 4 mutasyon**, exit 0
  `python tests/fixtures/console_utf8_kok_izolasyonu/run.py`     → **7 + 3**, exit 0
  `python tests/fixtures/yabanci_proje_json_kacisi/run.py`       → **10 + 4**, exit 0
  `python tests/fixtures/conn_kum_sizintisi/run.py`              → **7 + 4**, exit 0
  `python tests/fixtures/mcp_profil_aktivasyon_offline/run.py`   → **15 + 4**, exit 0
  `python tests/fixtures/ui_smoke_sapsiz/run.py`                 → **8 + 3**, exit 0
  `python tests/fixtures/hook_bash_ve_stderr_kapsami/run.py`     → **11 + 5**, exit 0
    (2026-09-04'e kadar **9 + 4** idi; Q249 ile B1c/B1d vektörleri + M5 mutasyonu eklendi —
     bkz. aşağıdaki **B36**. ⚠ Bu satır ile B36 AYNI sayıyı taşır; birini güncelleyip
     ötekini unutmak bayat pin üretir.)
  Tam süit: `python tests/run_fixture_tests.py` → **144/144**, **İKİ ARDIŞIK KOŞUM AYNI**
  (⚠ süit sayısı bugün **145/145** — B30 ile `byassoc_advisory` korpusu eklendi; bu
  korpusun kendi sayısı **9 + 4** olarak DEĞİŞMEDİ, A3 yeniden kuruldu ama bölünmedi.)

- ⛔⛔ **PLATFORM, DEĞİŞKENİ GİZLİCE İKİLEŞTİRİR — `[YAKALANDI]` Windows'ta, `[KACTI]`
  Linux'ta (ölçüldü 2026-08-20, `DEV_CORE#150` CI kırmızısı).** Bir korpus Bash payload'ına
  yolu `str(Path)` ile gömerse Windows'ta komut metni `C:\…\docs\KD-X.md` olur. Tüketicinin
  yol-çıkarımı `/` üzerinden çalışır (normalizasyon hook'un İÇİNDEDİR, komut metninde
  değil) ⇒ ters-bölü, çıkarımı **son bileşende keser**. Sonuç: mutasyon Windows'ta
  **yanlış sebeple** yakalanır, Linux'ta kaçar. ⇒ **Kural: Bash `command` metnindeki yol
  DAİMA `Path.as_posix()`; `file_path` payload'ında NATIVE (`str`) — ikisi ayrı yüzeydir.**
  Yapısal koruma: `_bash()` yardımcı fonksiyonu ters-bölülü komutu `AssertionError` ile
  REDDEDER (regresyon Windows'ta gürültülü çöker, sessiz platform-sapması olmaz).
  ⭐ **Yerelde Linux yoksa repro böyle yapılır** (WSL/Docker gerekmez): vektörün yolunu
  `as_posix()`e çevir — bu, regex/eşleme açısından Linux'un gördüğü metnin birebir aynısıdır
  (`C:` öneki hiçbir desende eşleşmez). Ölçüldü: aynı mutasyonda `str` → nudge YOK,
  `as_posix()` → nudge VAR.

- ⛔⛔ **MUTASYON GERÇEK KAYNAĞA YAZILMAZ — bu turda ÜRETİLEN ve yakalanan kirlenme:**
  İlk sürümde dört korpus mutasyonu gerçek dosyaya yazıp `finally`de geri alıyordu.
  Art arda koşumlarda kalıntı BİRİKTİ; bir noktada `_profile.py` **fail-closed enum
  doğrulaması SÖKÜLMÜŞ** hâlde diskte kaldı ve komşu korpus `fs_docstd` bu kalıntıyı
  gerçek ihlal sanıp FAIL verdi (süit 143→142, idempotans kırık). ⇒ Üç güvenli desen:
    ① **izole ağaç kopyası** — import zinciri gerektiğinde (`utils.*` `parents[1]`den
       çözülür): `shutil.copytree` ile `scripts/` (+ gerekirse `mcp_servers/`) kopyala,
       mutasyonu KOPYAYA yaz, tüketiciyi kopyadan koş. ⚠ Yalnız mutasyona uğrayan
       dosyayı kopyalamak YETMEZ: import ÖLÜR ve **her mutasyon "yakalandı" görünür**.
    ② **kardeş `_mutant_*.py`** — tüketici dosyayı YOLDAN alıyorsa (hook, script).
       Aynı dizinde durmalı ki `parents[N]` derinliği ve komşu import'lar değişmesin.
    ③ **bellekte `exec`** — mutasyona uğrayan şey KOŞMAKTA OLAN koşucunun kendisiyse
       (`run_fixture_tests.py`): diske yazmak koşan süiti bozar.
  ⭐ **Her korpusa `F1 İZOLASYON` vektörü ZORUNLU:** koşum sonunda gerçek dosyaların
  hash'i başlangıçtakiyle AYNI olmalı **ve** kardeş mutant dosya KALMAMIŞ olmalı.
  Bu bir "temizlik kontrolü" değil, korpusun kendi DEĞİŞMEZİdir.

- ⭐ **BOŞ-SANDBOX SONDASI (K1'in ölçüm yöntemi — yeniden kullanılabilir):** bir
  validator ailesinin *"yeşilinin paydası"* şöyle ölçülür: `project.yaml` + BOŞ
  `SOURCE_CODES/` içeren geçici bir proje kur, `CLAUDE_PROJECT_DIR`i oraya çevir,
  aileyi koş. `[OK]/temiz` diyen ama dosya sayısı basmayan her üye **sessiz kapsam
  kaybı** adayıdır. Kontrol grubu ŞART: aynı üyeler DOLU sandbox'ta ihlali yakalamalı
  (yakalamıyorsa sorun görünürlük değil, dedektördür).
  ⚠ **Regex ile "sayı basıyor mu" ARAMA** — bu turda ilk deneme `rg "(taran|scanned)"`
  idi ve kelime parçalarına takılıp yanlış sınıf verdi. **Davranışı koş, çıktıyı oku.**

- ⛔ **K1 SINIRI (silinemez):** `n==0` **FAIL ÜRETMEZ**. `validator_kapsam_paydasi`
  **X1** bunu ölçer (boş sandbox'ta 12'sinin de çıkış kodu 0) ve **M3** ("0 dosyayı
  FAIL yap") onu kırmızı yakar. Sıfır kapsam MEŞRU olabilir; sertleştirme AYRI bir
  karardır (ADR 0019 + gate-moratoryumu).

- ⛔ **K8② SINIRI (silinemez):** kapsam genişlemesinin pozitif kontrolü **M4**'tür —
  bir nudge'a çıplak `playbook/...md` konur ve gate'in **FAIL** vermesi beklenir.
  Yol sayısının artması (4→8) *"yakalıyor"* demek DEĞİLDİR.

- ⚠ **"Koştu mu" sorusu ÇIKTI METNİYLE cevaplanmaz (K7 dersi):** `[DUR]` görmek
  playwright'ın koşmadığını KANITLAMAZ (mesaj basılıp yine koşulabilirdi). PATH'e
  sahte bir `npx` kabuğu konur, kabuk bir **İZ DOSYASI** yazar; ölçüt o dosyanın
  varlığıdır. Aynı desen "gerçekten alt-süreç başlattı mı" sorularının hepsinde geçerli.

- ⚠ **DEDUP MARKER'LI nudge'ı ölçerken TEMİZ kök kullan (K8② dersi):** `post_validate`
  doc-fs nudge'ı bir OKU-işaretçisi tutar; gerçek proje kökünde yoklarsan sonuç GÜNE
  göre değişir (bugün 4 yol, yarın 0) ve gate **sessizce boşalır**. `_stderr_ciktisi`
  her çağrıda taze sandbox kurar; `B2` vektörü ardışık iki koşumun AYNI toplamı
  vermesini çivilendirir.

- ⚠ **ÖLÜ VEKTÖR TUZAĞI (K4'te yaşandı):** savunma derinliği varken tek katmanı söken
  mutasyon ISKALAR; `P1` (veri kaybı olmaz) hiçbir mutasyonla kırılamıyordu ⇒ pratikte
  **hiç düşmeyen bir yeşil**di. Çözüm `M4`: ÜÇ katmanı (explicit-dir · PWD temizliği ·
  KUM-DIŞI çapası) BİRDEN sök → P1 kırmızı. **Kural: her ⭐ vektörün onu kıran EN AZ
  BİR mutasyonu olmalı; yoksa vektör dekordur.**

- ⚠ **Çapayı YANLIŞ ŞEYE bağlama (K8'de yaşandı):** A2 önce bir FS dokümanıyla
  yazıldı ve FAIL verdi — sebep ölçülen şey (Bash yol çıkarımı) değil, o yolun FS
  nudge'ını hiç tetiklememesiydi. Nudge'ı ATEŞLEDİĞİ BİLİNEN bir doküman tipi seçilerek
  değişken tek başına bırakıldı. Aynı sınıf K6/A2'de de çıktı (segment çok parçalı
  olduğu için `/` SAYMAK yanıltıcıydı → tam eşitlik).

- **Dokunulursa BİRLİKTE koşulacaklar:** `kapsam.py`ye ya da 12 validator'dan birine
  dokunan tur `validator_kapsam_paydasi` + o validator'ın `V:` çiftini koşar (HARİTA
  bağladı). `run_fixture_tests.py` hijyen fonksiyonlarına dokunan tur **hem**
  `suite_ortam_hijyeni` **hem** `conn_kum_sizintisi` koşar (imza sözleşmesi ikisinde
  de tüketiliyor — bu turda imza `bool`→demet olunca `suite_ortam_hijyeni` ÇÖKTÜ;
  ters-yön kontrolü olmasaydı sessiz kalırdı).

- ⛔ **KORPUS CI'DA KOŞACAK MI? — `mcp` TUZAĞI (K6'da yakalandı):** `atom.py` modül
  seviyesinde `_app`i, o da `mcp.server.fastmcp`i çeker. **CI'da `mcp` KURULU DEĞİL**
  (`core-ci.yml` yalnız `requests urllib3 python-dotenv` kurar) ⇒ onu import eden korpus
  CI'da ImportError ile KIRMIZI yanar. Prior-art zaten vardı: `reviewer_tip_kapsam`
  docstring'i *"Neden import değil: atom.py MCP SDK'sini çeker; CI'da o paket YOK"*
  diyor. ⇒ Yeni korpus yazarken **CI'nın kurduğu bağımlılıkları ÖLÇ**; gerekiyorsa B26
  reçetesiyle AST'den ayıkla (dekoratörü ATLA). `_profile.py` güvenlidir (yalnız
  `utils.project_config`). Canlı ölçüm gereken vektör `mcp` varsa koşar, yoksa
  **`[OLCULEMEDI]`** satırı basar — sessiz SKIP değil, üçüncü değer; kapsamı AST vektörü taşır.
  **Simülasyon reçetesi:** `PYTHONPATH=<tmp>` altına `mcp/__init__.py` → `raise ImportError`
  koy, korpusu koş; A/B vektörleri hâlâ ölçmeli.

- ⛔ **`KURULAMADI` ≠ `KACTI` (çökme ≠ FAIL — kendi korpusumda yaşandı):** mutasyon
  KURULAMAZSA (ör. kardeş mutant dosya yazıldıktan sonra kayboldu → `FileNotFoundError`)
  eski kalıp `yakalandi=False` atayıp bunu *"mutasyon KAÇTI"* diye raporluyordu — yani
  **aracın bozulmasını korpusun zayıflığı** sanıyordu. Üçüncü değer şart: ayrı
  `kurulamadi` listesi + ayrı FAIL satırı. Ayrıca kardeş mutant **yazımdan sonra
  OKUNARAK doğrulanır** (yazımın hatasız dönmesi dosyanın orada olduğunu kanıtlamaz).

- ⛔ **TIER VEKTÖRLERİ İMPORT-ANINDA KİRLENİR (K4 sınıfının İKİNCİ üyesi, ölçüldü):**
  `conn_cift_anahtar` `sal.get_conn_path`i yönlendiriyordu ama **geç kalıyordu**:
  `import sap_adt_lib` İMPORT ANINDA `find_conn_file()` + `load_dotenv()` koşar; repo
  kökünde bir `.conn_adt` varsa `ADT_SAP_TIER=DEV` `os.environ`a yazılır ve yönlendirme
  kurulmadan tier ZATEN kirlenir ⇒ *"tier YOK → UNKNOWN"* vektörü **DEV** okur.
  Süit koşum ORTASINDA (ölçüldü: ~39. saniye, 1087 B) repo köküne yazdığı için bu
  **aralıklı** bir kırmızıydı: fixture önce koşarsa geçer, sonra koşarsa düşer.
  Fix: import ÖNCESİ `CLAUDE_PROJECT_DIR`i kuma çevir. Kanıt (kirli kök varken):
  fix öncesi **5/6** (`tier=DEV`), fix sonrası **6/6**; süit **3 ardışık koşum 144/144**.
  ⚠ Ders: *"monkeypatch ile yönlendirdim"* yetmez — **import anındaki yan etki** daha
  erken koşar. Yönlendirmenin İMPORT'TAN ÖNCE mi sonra mı kurulduğunu ölç.

- ⚠ **DOĞRULANAMADI:** K6 canlı `/activation` kabulü (B11) · K7 gerçek UI5/playwright
  doğruluğu (B15) · K8① canlı Bash düzenlemesinde ateşleme (matcher META-İNFRA,
  kurulmadı — `settings.template.json` kararı lider/kullanıcıda).

## B30 — PARTİ-4b: advisory gate sözleşmesi (K5) + DOC-FS-06 → 06a/06b bölünmesi (K8③)
```bash
python tests/fixtures/byassoc_advisory/run.py           # 10 senaryo + 6 mutasyon, exit 0
python scripts/validators/check_rap_byassoc_keys_only.py --selftest   # gömülü kırmızı/yeşil
python scripts/validators/check_rule_gate_coverage.py   # 62 iddia (59 bloklayıcı · 3 advisory)
python tests/run_fixture_tests.py                       # 145/145
```
- ⛔⛔ **SİLİNEMEZ VEKTÖRLER (POZİTİF KONTROL BORCU).** K5'te değişen şey bir *gevşetme
  değil* **dürüstlük düzeltmesidir** (default `exit 0` AYNEN korundu), ama yeni bir opt-in
  yol açıldı ⇒ "kapıyı körletmedim" iddiası kanıt ister:
  | Vektör | Ne kanıtlar |
  |---|---|
  | **S1** bulgu VARKEN default exit 0 | canlı 2 **meşru** kod hâlâ bloklanmıyor (davranış değişmezliği) |
  | **S2** aynı korpus `--bulguda-exit1` → exit 1 | gate artık gerçekten **fixture'lanabilir** (eski engel kalktı) |
  | **S3** `--strict` → exit 0 | **kazara terfi** yolu kapalı |
  | **S4a/S4b** temiz korpus her iki modda 0 | bayrak "her şeyi kırmıyor" |
  | **S8** coverage kendini advisory İLAN ETMEZ | sahte-beyan çapası (aşağıya bak) |
- ⭐ **SINIR MUTASYONU M2** (`--strict` de exit 1 versin) korpusun en önemli vektörüdür:
  bayrağın ADI bir tasarım kararıdır. `run_all_validators --strict` bayrağı **TÜM**
  validator'lara iletir; gate'i oradan hard'a terfi ettirmek terfi kararını kazara bir
  ÇAĞIRANIN eline verirdi (ADR 0019 §54 shakeout dersi). M2 yeşil kalırsa ad yeniden
  `--strict`e kaymış demektir. **M3** (default'u hard yap) davranış-değişmezliği çivisidir.
- ⚠ **`# GATE-SEVERITY:` SATIR-BAŞI ÇAPASI ZORUNLU** (`^[ \t]*#`, MULTILINE). İlk sürüm
  çıplak `#\s*GATE-SEVERITY:` idi ve **düz metin içindeki anışı da beyan sandı**: bu
  markörü TARİF eden `check_rule_gate_coverage`'ın **kendi docstring'i**, HARD olan o
  gate'i "advisory" ilan etti (ölçüldü: özet "2 advisory" derken biri sahteydi).
  Sınıf: *bir markörü tarif eden metin, onu beyan etmiş sayılamaz.* **S8 + M6** çivi.
- ⭐ **SAFE DESENİNİ SINAYAN TEK VEKTÖR** `ok_all_fields_but_from_kelimesi_var`
  (`ALL FIELDS WITH CORRESPONDING #( lt_keys FROM lt_source )`). İlk korpusta YOKTU ve
  **M5 (SAFE'i sök) hiçbir senaryoyu kırmadı** — yani korpus SAFE'i hiç sınamıyordu.
  Sebep: temiz vektörlerin hiçbirinde `FROM` **kelimesi** geçmiyordu, dolayısıyla
  `USES_FROM` tek başına eliyordu. Gerçek işi gören ayrım ancak ikisi bir aradayken görülür.
- ⚠ **MUTANT KARDEŞ ADI FIXTURE ADIYLA ÖNEKLENİR** (`_mutant_byassoc_advisory.py` /
  `_mutant_byassoc_coverage.py`). Gerekçe ölçüldü: repoda `_mutant_post_validate.py` adını
  **İKİ ayrı fixture** (`fs_docstd` + `hook_bash_ve_stderr_kapsami`) paylaşıyor — o
  çarpışma sınıfına katılmamak için ad benzersiz tutuldu (bkz. kuyruk kaydı).
- **DOC-FS-06 → 06a/06b:** `06a` = §1.1 satır uzunluğu (**ölçülebilir**, gate'li, ≤400
  karakter) · `06b` = 11-B birikmemesi + yayılım tablosunun tamlığı (**reviewer yargısı**,
  script YOK ve olamaz). Gate `# ENFORCES: DOC-FS-05, DOC-FS-06a` beyan eder; `06b`
  checklist'te gate kolonu OLMADAN durur ⇒ coverage onu auto-gate saymaz (iddia 61→**62**,
  şişme değil **doğru yönde artış**: 06a gerçekten gate'li).
- **Dokunulursa BİRLİKTE koşulacaklar:** `check_rap_byassoc_keys_only.py` →
  `byassoc_advisory` **VE** `validator_kapsam_paydasi` (biri exit sözleşmesini, öteki
  payda sözleşmesini ölçer; HARİTA ikisini de bağlar). `check_rule_gate_coverage.py` →
  `byassoc_advisory`. `check_fs_no_analysis_log.py` → `fs_docstd` **VE**
  `gevsetme_pozitif_kontrol` (B9b/B28 zaten bağlıyor).

## B31 — `hook_gate_coverage` korpusu (ADR 0019 coverage'ın ÜÇ katmanı: hook · matcher · id)

> ⚠ **Bu reçete 2026-08-22'de GEÇ yazıldı.** Korpus iki tur boyunca büyüdü ama `infra-test-recipes`'e
> hiç girmedi; bir infra-expert **F0 adımında arayıp bulamadı** ve bunu bulgu olarak raporladı.
> ⛔ **Ders:** fixture yazmak, reçetesini yazmadan **yarım iştir** — F0 okuması reçeteye bakar,
> fixture'ın kendi docstring'ine değil.

**Koşum:** `python tests/fixtures/hook_gate_coverage/run.py` → **18 vektör**, exit 0.
Süitten: `python tests/run_fixture_tests.py` (OZEL_TESTLER üyesi).

### Neyi koruyor — üç ayrı katman, biri diğerini KAPSAMAZ

| Katman | Soru | Anahtar vektör |
|---|---|---|
| **hook** | Hook dosyası var mı · şablona kablolu mu · `# ENFORCES:` beyanlı mı | `S5` MISSING (`hayalet.py`) · `S4` ORPHAN · `S3`/`S16` UNDECLARED |
| **matcher** | Kodda **adı geçen** her tool, şablondaki matcher'la o hook'a **yönleniyor** mu | `S13` temiz · **`S14`** delik · **`S18`** ölü-dışlama |
| **id** | `# ENFORCES:` satırından **hangi token'lar** id sayılıyor | `S11` aşırı-dar · `S12` sınırsız |

⛔ **`S14` niçin ayrı bir dalı gerektiriyor (silinemez gerekçe):** vektör **kablolu** bir hook kurar
(⇒ `ORPHAN=0`) ama matcher'ı kodun işlediği tool'u yönlendirmez. Yani **ORPHAN dalı bu sınıfı
YAKALAYAMAZ**. Tarihsel vaka: bir guard'a PowerShell desteği eklendi, **29 senaryoluk test yeşil
verdi, PR merge edildi**, hook PowerShell'de **hiç tetiklenmedi** (`playbook/lessons-learned.md`
PATTERN #12 — *"kod-seviyesi koruma ≠ korunuyor"*).

### ⚖ ŞİDDET AYRIMI — `ÖLÇÜLEMEDİ`nin üç kaynağı AYNI SINIF DEĞİL

| Kaynak | Kusur nerede | `rc` |
|---|---|---|
| Bozuk `settings.template.json` (`S7`) | ölçüm imkânsız, gate işlevsiz | **1** |
| Ayrıştırılamayan hook dosyası (`S15`) | **hook'un kendisi bozuk** | **1** |
| Gate hook'un tool kümesini **okuyamıyor** (`S17`) | **hook DOĞRU, gate sınırlı** | **0** ⚠ |

⛔ **Üçüncüsü BİLEREK bloklamaz (karar 2026-08-22).** `frozenset({...})` · ters karşılaştırma ·
fonksiyon-içi sabit · sabit-birleştirme gate tarafından **çözülemez** ve bu **kalıcı bir sınırdır**
(tanıma yeteneği bilerek genişletilmedi — *tamlık değil dürüstlük*). Bloklasaydı tek "onarım"
*"geçerli Python'unu gate okuyabilsin diye tuple'a çevir"* olurdu — aracın kuyruğunun köpeği
sallaması. `frozenset` bu evde **yerleşik deyim** (`infra_write_guard` · `pre_tool_guard`).
⇒ Kör hook **`[ÖLÇÜLEMEDİ]` satırında adıyla görünür**, ama commit'i durdurmaz.
⛔ Bu **gevşetme DEĞİLDİR**: kör hook düne kadar **hiç görünmüyordu** ve *"tool ayrımı yapmıyor"*
kovasına düşüp **yanlış biçimde temiz** sayılıyordu (`--mutasyon-kor-kovada` tam bunu çiviler).

### Mutasyonlar — **14 kip**, hiçbiri diğerini kapsamıyor

> ⚠ Sayı ve harita **araçtan** alınmıştır (`--mutasyon-ZIRVA` geçerli kip listesini basar), elle yazılmamıştır.

| Kip | Düşürdüğü vektör(ler) | Neyi çiviliyor |
|---|---|---|
| `--mutasyon-optout-genis` | `S16` | Muafiyet **yalnız** kablolamayı kapsar, `UNDECLARED`'ı **değil** |
| `--mutasyon-optout-yok` | `S10` `S16` | Muaf giriş PASS etmeli (gate merdiveni **adım-6**) |
| `--mutasyon-kor-sessiz` | `S17` | Kör-yazım **görünmeli** |
| `--mutasyon-kor-kovada` | `S17` | Kör-yazım **doğru kovaya** düşmeli (ayrı değişmez — `exit=0` ile düşer) |
| **`--mutasyon-kor-bloklar`** | `S17` | ⭐ **Kör-yazım BLOKLAYICIYA terfi etmesin** (`exit=1` ile düşer). **Turun merkezî şiddet kararının tek çivisi** — bu satır silinirse karar sessizce geri alınabilir |
| `--mutasyon-mesaj-tek-secenek` | `S18` | Bulgu **İKİ** onarım seçeneği vermeli |
| `--mutasyon-id-sinirsiz` | `S12` | Yeterince daralttık mı |
| `--mutasyon-id-asiri-dar` | `S11` | **Fazla mı** daralttık (ters yön — ayrı değişmez) |
| `--mutasyon-capa-yok` | `S6` | `ENFORCES` satır-başı çapası |
| `--mutasyon-hook-katmani-yok` | `S3` `S4` `S5` `S6` `S16` | Hook katmanının tamamı |
| `--mutasyon-hook-parse-sessiz` | `S15` | Ayrıştırılamayan hook **bloklamalı** |
| `--mutasyon-olcum-sessiz` | `S7` | Bozuk şablon **bloklamalı** (ölçüm hatası sessiz geçmesin) |
| `--mutasyon-matcher-katmani-yok` | `S14` `S15` `S18` | Matcher katmanının tamamı |
| `--mutasyon-matcher-adi-uydur` | `S13` `S14` `S18` | Tool adı **uydurulmasın** |

⚠ **Bu harita ÖLÇÜLDÜ** (14 mutasyon tek tek koşuldu, `DOĞRULANAMADI=0`), elle yazılmadı.
İlk yazımında **elle** yazılmıştı ve **beş noktada yanlıştı** — kapı ölçüp düzeltti.
⛔ **Ders:** reçete, koruduğu korpusun *"tek kaynağı"* olduğunu iddia ediyorsa (F0 okuması buraya
bakar), yanlışlığı **azami kaldıraçtadır**. Reçete satırı yazarken aracın kendi çıktısını kopyala.

⛔ **Bilinmeyen `--mutasyon-*` kipi REDDEDİLİR** (`raise SystemExit(<str>)` ⇒ **`rc=1`**) — sessiz tam-puan yok.
⚠ Kip adları **tam** yazılır (`--mutasyon-olcum-sessiz`); kısaltılmış hâli (`--olcum-sessiz`) reddedilir.

### ⚠ Bu korpusa dokunmadan önce

1. **`OPT_OUT` canlıda BOŞ.** `S4`↔`S10` ve **`S3`↔`S16`** **ikizdir**: biri muafiyetsiz, öteki muafiyetli
   aynı ağacı kurar. Birini silmek ötekini **anlamsız** kılar.
2. **`REPO = Path(__file__).resolve().parents[2]` MEŞRUDUR** (CORE-03: core'un kendi varlıkları).
   ⛔ `project_config.project_root()`'a **çevirme** — gate **sessizce boş tarar**.
3. Beklenen tool kümesi **AST'den türetilir, elle tablo YOKTUR.** Elle tablo denenmişti ve
   **yanlıştı** (5 sabitten 3'ünün adı yok, 2 hook atlanmış) ⇒ gate iki sabiti bulamayıp
   sessizce boş tarardı. **Envanteri yapıdan türet, metin deseninden değil.**

## B32 — `worktype_alt_tur` korpusu (worktype hatırlatıcısı ALT-TÜRE bakar)

**Ne koruyor:** `sap_worktype_hint`, SAP-yazma anında obje-tipinden checklist hatırlatır.
Obje tipi **iş türünü bitirmez**: aynı `ddls` altında `abstract entity` ile `view entity`
FARKLI reçetelerdir ve `adt-cds.md` §ABSTRACT ENTITY, kanonik bölümün önerdiği araçların
abstract'ta **çalışmadığını** yazar. Eksen artefaktın **kendi bildirimini** okur (brifing
metnini DEĞİL — o sınıf bu evde iki kez çürütüldü).

**Ölçülmüş taban (2026-08-22, gerçek artefakt korpusu — sentetik değil):** 292 canlı
`.cds/.bdef/.srvd` → **precision %100 · recall %100** (42 abstract entity; 250 diğer
artefaktta 0 yanlış işaretçi). Ölçüm sırasında **iki gerçek FP** bulundu ve kapatıldı:
(a) tüm satır taranınca düz view-entity `select from` → §T3 tuzak notu; (b) başlıktaki
KOD PARÇASI yüzünden `define root view entity` → §ABSTRACT ENTITY (292'nin **30'u**).
Ayrıca 60-satır penceresi 2 abstract entity'yi kaçırıyordu (bildirim 92./117. satır).

⛔ **SİLİNMEZ ÇAPALAR:** `N1b` (view-entity §T3'e yollanmaz) · `N2` (`define root view
entity` ABSTRACT'a yollanmaz) — ikisi de GERÇEK korpusta ölçülmüş FP'lerdir, sentetik
değildir. `T1` (hatırlatıcının andığı her reçete yolu açılabilir = tazelik) ve `S1`
(yeni bölüm ELLE sözlüğe eklenmeden çözülür = "ayrı sözlük yok" sözleşmesi) de silinemez.

**Mutasyonlar — 4 kip, hiçbiri diğerini kapsamaz:** `--mutasyon` (alt-tür sök) → 14/18 ·
`--mutasyon-kodspan` → 17/18 (yalnız N2) · `--mutasyon-pencere` → 16/18 (P1/P3) ·
`--mutasyon-dedup` → 17/18 (yalnız D1). ⚠ `_ikili`'nin obje-adı kesmesi bugün **bağımsız
olarak ölçülemiyor** (kod-parçası süzgeci aynı yolu kapatıyor) — savunma-derinliği
örtüşmesi, kaynakta not düşüldü; mutasyon kipi AÇILMADI (kurulamayan mutasyon "kaçtı"
diye raporlanmaz).

**Nasıl koşulur:** `python tests/fixtures/worktype_alt_tur/run.py [--mutasyon…]`.
Gerçek-korpus ölçümünü tekrarlamak için: hook'u import edip `_alt_tur`'ü projelerin
`SOURCE_CODES/**` artefaktlarına uygula; yer-gerçeği = kaynakta `define [root] abstract
entity` regex'i (matcher'dan BAĞIMSIZ).

## B33 — İÇERİK-VALIDATOR NORMALİZE TARAMA KATMANI (`scripts/utils/kaynak_tarama.py` + 6 tüketici)

> 2026-08-28 adversarial bug-avı **B2 ailesi**. Bu bölüm **6 validator'ün ORTAK paydasını**
> anlatır: `check_no_rap_commit` · `check_amdp_comment_apostrophe` ·
> `check_cds_srvd_comment_syntax` · `check_filter_search_pattern` ·
> `check_ui5_freestyle_traps` · `check_method_param_type_c`.

### Neyi koruyor — üç sınıf, biri diğerini KAPSAMAZ
| Sınıf | Belirti | Yön | Nerede ölçülür |
|---|---|---|---|
| **Satır-kapsamı** | çok-satırlı dil ifadesi desene takılmaz | **kaçış** (gate kör) | `rap_commit_ifade_kapsami` P1/P2 · `imza_cok_satirli_type_c` P1/P2 |
| **Yorum-durumu** | `/* */` bloğunun İÇİ kod sayılır | **yanlış-pozitif** (build durur) | `filtre_yorum_ve_tirnak` N1/N2 · `ui5_blok_yorumu` N1/N2/N4 |
| **Literal-durumu** | literal içi anahtar ihlal sanılır / literal içi tırnak satırı yutar | **iki yönlü** | `rap_commit_ifade_kapsami` N1/E1 · `amdp_satir_sonu_yorumu` N4/N6 |

⛔ **DOKUNMADAN ÖNCE:** `kaynak_tarama.py` ALTI gate'in davranışını taşır. Değiştirirsen
`--degisen scripts/utils/kaynak_tarama.py` **altısının korpusunu birden** seçer (HARITA'da
kablolu). Tek fixture'ın yeşili "katman sağlam" DEMEK DEĞİLDİR.

### Koşum
```bash
# 1) ORTAK katmanın tüm tüketicileri (HARITA üzerinden seçilir)
python tests/run_fixture_tests.py --degisen scripts/utils/kaynak_tarama.py

# 2) Tek tek (her biri kendi P/K/E/N vektörlerini içeride koşar)
python tests/fixtures/rap_commit_ifade_kapsami/run.py     # 16/16
python tests/fixtures/amdp_satir_sonu_yorumu/run.py       # 11/11
python tests/fixtures/cds_uzanti_kapsami/run.py           #  9/9
python tests/fixtures/filtre_yorum_ve_tirnak/run.py       # 12/12
python tests/fixtures/ui5_blok_yorumu/run.py              #  9/9
python tests/fixtures/imza_cok_satirli_type_c/run.py      #  9/9

# 3) MUTASYON — taban sürüme karşı (tüm fixture'lar `B2_GATE_KOK` env'ini destekler)
mkdir -p /tmp/eski && cp -r scripts /tmp/eski/scripts
rm -f /tmp/eski/scripts/utils/kaynak_tarama.py
for v in check_no_rap_commit check_amdp_comment_apostrophe check_cds_srvd_comment_syntax \
         check_filter_search_pattern check_ui5_freestyle_traps check_method_param_type_c; do
  git show <taban-sha>:scripts/validators/$v.py > /tmp/eski/scripts/validators/$v.py
done
B2_GATE_KOK=/tmp/eski/scripts/validators python tests/fixtures/<ad>/run.py
```
⚠ Mutasyon **gerçek kaynağa yazılmaz** — izole ağaç kurulur (kalıntı komşuyu kirletmesin).
`kaynak_tarama.py` izole ağaçtan SİLİNİR: eski validator'lar onu import etmiyordu; dursaydı
"taban" iddiası yalan olurdu.

**Beklenen mutasyon sonuçları** (2026-08-28 taban `b2ab7f1`; hiçbiri diğerini kapsamaz):
`rap_commit_ifade_kapsami` **8/16** (düşen: P1·P2·E1·E2·N1·N6 + S1/S2 yapısal) ·
`amdp_satir_sonu_yorumu` **9/11** (P1·E1) · `cds_uzanti_kapsami` **5/9** (P1·P2·P3 + S1) ·
`filtre_yorum_ve_tirnak` **6/12** (P1·P2·E2·N1·N2 + S1) · `ui5_blok_yorumu` **6/9**
(N1·N2·N4) · `imza_cok_satirli_type_c` **5/9** (P1·P2·E1·N3).

### ⛔ SİLİNEMEZ ÇAPALAR (her biri ÖLÇÜLMÜŞ bir sınırı temsil eder)
- `rap_commit_ifade_kapsami` **K2** — `CALL FUNCTION 'BAPI_TRANSACTION_COMMIT'`: FM adı
  ABAP'ta **zaten literal içinde** yazılır. Literal temizliği bu kümeye uygulanırsa gerçek
  pozitif KAYBOLUR. İFADE/KİMLİK ayrımının tek kanıtı budur (+ S1/S2 yapısal çapa).
- `rap_commit_ifade_kapsami` **N5** (`COMMIT.` + `work = 1.`) ve
  `imza_cok_satirli_type_c` **N1** (`TYPE c.` + ayrı ifadede `LENGTH`) — mantıksal
  birleştirmenin SINIRI. Düşerse gate her komşu token'a bağırır.
- `amdp_satir_sonu_yorumu` **N2/N3** — AMDP gövdesi DIŞINDAKİ ABAP yorumlarında apostrof
  MEŞRUDUR. Gövde sınırı olmadan gate her Türkçe ABAP yorumuna bağırırdı.
  **K2** ise eski satır-başı kuralının KALDIRILMADIĞINI çiviler (ekleme, değiştirme değil).
- `filtre_yorum_ve_tirnak` **E1** / `ui5_blok_yorumu` **E1** — blok yorumu KAPANDIKTAN
  sonraki gerçek ihlal. Blok durumu "açık kalırsa" dosyanın gerisi sessizce körelir;
  bu, düzelttiğimiz FP'den DAHA KÖTÜ bir kaçış olurdu.
- `cds_uzanti_kapsami` **S2** — `.dcl`/`.bdef` BİLİNÇLİ olarak kapsam dışıdır. Ölçüldü
  (0 bulgu) ama ayrı artefakt sınıflarıdır; emsal: 2026-08-01 `check_package_naming` turunda
  `.srvd` 15 FP nedeniyle EKLENMEMİŞTİ. Genişletme kanıtla yapılır, refleksle değil.

### ⚠ Bilinen SINIRLAR (bu turda KAPATILMADI — "ölçüldü ama dokunulmadı")
1. → **KAPANDI 2026-11-02 B91 (Q386)** — XML yorum maskesi T2/T3/T4'te. *(Eski metin:)* `check_ui5_freestyle_traps` **XML dalı** (T2/T3) hâlâ ham satır bazlıdır: `<!-- -->`
   içindeki `type="Number"` / `<core:Title` WARN üretir. WARN build durdurmaz ⇒ öncelik
   düşük, ama sınıf aynıdır.
2. `check_filter_search_pattern` `_CASE_SENS` alt-dizge eşleşir: `notCaseSensitive: false`
   **hem eski hem yeni** desende yakalanır. Düzeltmesi desen DARALTMASI = ayrı gevşetme
   kararı gerektirir.
3. `js_kod` string durumunu **satır sonunda sıfırlar** (template literal dahil). Dengesiz
   tırnak (ör. regex literali içindeki `'`) yalnız O SATIRI etkiler — hasarı sınırlı tutmak
   için bilinçli seçim; tam JS ayrıştırıcısı DEĞİLDİR.
4. ABAP tam-satır yorumu tespiti mevcut davranışla aynı bırakıldı
   (`lstrip().startswith("*")`); ABAP'ın gerçek kuralı "sütun 1'de `*`"tır.

### Canlı korpus tabanı (tüketici projede, 2026-08-28)
`check_no_rap_commit` 0 ERROR / **6 WARN** · `check_ui5_freestyle_traps` 0 ERROR / **7 WARN** ·
diğer dördü **0 bulgu**. Kapsam paydaları: 81 · 321 (eskiden 280) · 124 · 283.
**Fix öncesi/sonrası çıktı BAYT AYNI** (tek istisna: cds/srvd payda satırı 280→321).

## B34 — `pre-commit.template` core-sızıntı kapısı: ÖLÇÜM ÇÖKMESİ ≠ "TEMİZ" (Q199①)

```
python tests/fixtures/precommit_coreleak_failclosed/run.py      # 8 senaryo + 4 mutasyon, exit 0
python tests/fixtures/precommit_junction_failclosed/run.py      # KARDEŞ: 8 senaryo + 2 mutasyon
python tests/run_battery.py precommit_coreleak_failclosed --kardes precommit_junction_failclosed
```

⛔ **İKİ KORPUS, İKİ AYRI EKSEN — biri diğerini KAPSAMAZ.** Aynı dosyanın (`claude/git-hooks/
pre-commit.template`) iki farklı adımını ölçerler; HARİTA satırı bu yüzden **ikisini birden**
taşır ve şablona dokunan tur **ikisini de** koşar:

| Korpus | Adım | Kusur |
|---|---|---|
| `precommit_junction_failclosed` | adım-2 | `core/` çözülemezse validator zinciri **atlanıyordu** (2026-08-20, B26) |
| `precommit_coreleak_failclosed` | adım-1 | core-sızıntı kapısının **kendi `git diff` ölçümü** çökünce *"temiz"* sayılıyordu (2026-09-02) |

Kardeşin `S3`'ü yalnız *"adım-1 hâlâ blokluyor"* diyen bir **FP çapasıdır** — çökme eksenini
HİÇ ölçmez. Bunu kapsam sanmak bu turun ilk yanılgısı olurdu.

### ⚠ Çapa hijyeni — kardeşin mutasyonları ŞABLON METNİNE pinlidir
`precommit_junction_failclosed` M1 `s.index("else\n  echo \"\" >&2")`, M2 ise kapanış
`echo "[pre-commit] OK — …"` satırının **birebir metnine** dayanır. Şablonda o iki metni
değiştiren her tur kardeşi **sessizce bayatlatır** (`YAMA TUTMADI`). 2026-09-02 fix'i bu
yüzden fail-closed dalını `if [ "$SIZ_RC" -ne 0 ]; then` ile açtı (`else` DEĞİL) ve kapanış
satırına **dokunmadı**; ikisi de koşumla doğrulandı (4/4 + 2/2).

### Neden GERÇEK depo + GERÇEK kabuk (kardeşle aynı gerekçe)
Şablon `git rev-parse --show-toplevel` çağırır; sahte dizin sessizce **başka** bir ağacı
gösterir. Ayrıca çökme vektörleri (bozuk `.git/index`, geçersiz pathspec magic) yalnız
gerçek git ile üretilebilir. `sh`/`bash` yoksa korpus **exit 1** verir — sessiz geçme YOK.

### ⭐ Taban ASLA tarihten çekilmez (S8)
`S8 TARİHİ TABAN` fix'i **bugünkü kaynaktan sökerek** üretir (`_fix_sok()`), `git show
<sha>:` KULLANMAZ: pinli SHA sığ klonda çözülmez ve merge sonrası kayar (2026-08-29'da CI'ı
iki kez kırdı). Söküm iki çapaya bağlıdır — `_ESKI_YAKALAMA` bloğu ve `if [ "$SIZ_RC" -ne 0 ]`
dalı; ikisi de bulunamazsa senaryo **KURULAMADI** der, sessizce PASS OLMAZ.

### Pinler (bunlar değişirse SEBEBİNİ yaz)
- Taban: **8/8 senaryo**, exit 0. Mutasyonlar: **M1** → S1/S4/S5/S6 · **M2** → S1/S4/S5/S7 ·
  **M3** → S1/S4/S5/S7 · **M4** → **yalnız S2**.
- ⭐ M4'ün TEK senaryo düşürmesi bir **özelliktir**: S2 pozitif kontroldür (gerçek sızıntı
  hâlâ yakalanıyor mu). Diğer üç mutasyon onu hiç kırmaz ⇒ sertleştirme ile pozitif kontrol
  **ayrı değişmezlerdir**, aynı çapayla ölçülmezler.
- Mutasyon kipi CLI'da YOK (batarya `kesif=YOK` der, kardeşiyle aynı) — mutasyonlar koşucunun
  içindedir, şablon metni bellekte dönüştürülüp **geçici** depoya yazılır (gerçek kaynağa
  ASLA yazılmaz ⇒ komşu korpus kirlenmez).

### ⚠ Kapsam sınırı (ölçüldü, KAPATILMADI)
1. ⭐ **KAPANDI (2026-09-02, aynı gün — kullanıcı kararı: seçenek (c)).** `Q199②`
   (`.github/workflows/project-guard.yml` `list_touched`) aynı sınıftaydı ve fail-open olduğu
   ölçülmüştü (force-push sonrası `github.event.before` erişilemez → `git diff` rc=128 → gate
   *"dokunuş yok"* der). Fix'i ①'in mekanik ikizi DEĞİLDİ (erişilemez taban → `$AFTER^` +
   görünür `::notice::`, ikisi de yoksa fail-closed) ⇒ **ayrı korpus**: **B35**. Bu korpus
   (B34) onu hâlâ **kapsamaz** — iki farklı dosya, iki farklı kapı.
2. Korpus Windows `sh` ile ölçüldü; **CI'da (Linux `bash -e`) koşulmadı**.
3. `core.hooksPath` unset ise şablon DOSYASI hiç çalışmaz — B13'ün ayrı ve bilinen kalemi;
   bu korpus o katmanı ölçmez.

## B35 — CI `behavior-surface` (F1): ERİŞİLEMEZ TABAN ≠ "DOKUNUŞ YOK" (Q199②)

```
python tests/fixtures/guard_f1_taban_failclosed/run.py     # 17 senaryo + 6 mutasyon, exit 0 (~35 sn)
python tests/fixtures/workflow_tetik_dupe/run.py           # KARDEŞ: 9 vektör (AYNI dosya, BAŞKA eksen)
python tests/fixtures/b0_secim/run.py                      # HARİTA satırı değişti → 20/20 pin çapaları
python tests/run_battery.py guard_f1_taban_failclosed --kardes workflow_tetik_dupe --precommit
```

⛔ **İKİ KORPUS, İKİ AYRI EKSEN — biri diğerini KAPSAMAZ.** İkisi de
`.github/workflows/project-guard.yml`i okur; HARİTA satırı bu yüzden **ikisini birden** taşır ve
bu dosyaya dokunan tur **ikisini de** koşar:

| Korpus | Ne okur | Kusur |
|---|---|---|
| `workflow_tetik_dupe` | `on:` bloğu (**TETİK**) | dalsız `push:` + `pull_request` aynı SHA'yı iki koşuda doğruluyordu (2026-08-13, B21) |
| `guard_f1_taban_failclosed` | `behavior-surface` job'ının **`run:` GÖVDESİ** | F1'in **kendi ölçümü** çökünce / taban erişilemez olunca *"dokunuş yok"* sayılıyordu (2026-09-02) |

### Neden GERÇEK force-push + `clone --no-local` (pazarlık dışı)
*"Erişilemez taban"* **sahte SHA ile taklit edilemez**: sahte SHA de `bad object` verir, ama
kurulum yanlışsa bu fark edilmez ve vektör sessizce anlamını yitirir. Dahası `git clone` **yerel**
modda hardlink'le **erişilemez objeleri de** taşır ⇒ taban klonda yine bulunur ve vektör
**sahte-yeşil** olurdu. Korpus bu yüzden: bare `origin` → gerçek `push --force` → `clone
--no-local` (= `actions/checkout@v5` + `fetch-depth: 0` eşdeğeri).

### Öz-denetimler — sayı basmadan ÖNCE aleti doğrula (exit 2 = ALET GEÇERSİZ)
1. `run:` gövdesi iş akışı dosyasından **okunur** (`govde_cikar()`), literal kopyalanmaz;
   çözülemezse **exit 2**. (`import yaml` YOK: repo pyyaml taşımaz ⇒ CI'da çökerdi.)
2. `gh` PATH-stub'u gerçekten çözülüyor mu (`Q199_GH_MERGED=7` → çıktı `7`)? Çözülmezse `S5`
   ölçülemez ⇒ **exit 2**.
3. `fix_sok()` çapaları bugünkü kaynakta tutuyor mu ⇒ tutmazsa **exit 2**.
4. ⭐ **Erişilemezlik KANITLANIR:** 4 senaryonun 4'ünde taze checkout'ta `git cat-file -e
   $BEFORE^{commit}` **başarısız olmalı**; başarılıysa vektör sahtedir ⇒ **exit 2**.
   (*"Doğrulama koşamadı ≠ doğrulandı"* — sayı üretmek doğrulamış olmak değildir.)

### ⭐ Taban ASLA tarihten çekilmez (S9 / S10t / S8t)
Tarihî taban fix'i **bugünkü kaynaktan sökerek** üretilir (`fix_sok()`, **6 adet-kontrollü**
regex çapası); `git show <sha>:` KULLANILMAZ (pinli SHA sığ klonda çözülmez, merge sonrası kayar).
Çapalardan biri bayatlarsa senaryo **KURULAMADI** der, sessizce PASS OLMAZ.

### ⚠ Eski desenin sessizliği İKİ FARKLI biçimdedir (assertion bunu ayırt eder)
- **push yolu:** dokunuş bulunmayınca hiçbir şey basılmaz; adım **çıplak `OK`** ile biter ⇒ `S9`
  eşitlik (`== "OK"`) arar, içerme değil. Kusurun *"payda"* yarısı tam olarak buydu.
- **PR yolu:** kaydın birebir şikâyet ettiği **`OK — davranış-yüzeyi dokunuşu yok`** cümlesi
  kurulur ⇒ `S8t`. İlk yazımda ikisi aynı çapayla ölçüldü ve korpus **sahte-KIRMIZI** verdi;
  hüküm metni yola göre değişir.

### Pinler (bunlar değişirse SEBEBİNİ yaz)
- Taban: **17/17 senaryo**, exit 0, ~35 sn. Mutasyonların kestiği kümeler:
  `M1` {S1,S2,S3,S4a,S4b,S6,S7,S8,S10,S11,S12,S13} · `M2` **{S10}** · `M3` {S1,S4a,S4b,S8} ·
  `M4` **{S1,S2,S5,S7b,S8}** · `M5` {S1,S4b,S8} · `M6` **{S6,S10}**.
- ⭐ `M2` ∩ `M4` = ∅, `M2` ∩ `M3` = ∅ ⇒ **ayrık çiftler**. `M3`'ün `S4a`'sı ve `M6`'nın `S6`'sı
  **tekil** kesimlerdir.
- ⭐ **`S4` bilerek İKİYE bölündü** (`S4a` hüküm · `S4b` görünürlük): `M5` ⊂ `M3` olduğu için
  birleşik bir `S4` kullanılsaydı, kullanıcının şart koştuğu **görünürlük** (`::notice::` ile
  hangi tabanla ölçüldüğünü bildirmek) `M3`'ün arkasına saklanıp **bedava geçerdi**. `M5` bugün
  *"yedek taban DURUYOR ama SESSİZLEŞTİRİLDİ"* geleceğini yakalar.
- ⚠ `M1` altında `S11/S12/S13` yalnız **payda** çapasından düşer (çıplak `OK` → `OK — F1
  kontrolü tamamlandı`), güvenlik ekseninden değil — kesim sayısı şişkin görünmesin diye yazılı.
- `MERGED_PR` **doğru emsali** (`gh api … || echo 0`) DEĞİŞTİRİLMEDİ; `S5` onun hâlâ
  çalıştığını ölçer. Bozulursa `S5` düşer.
- Mutasyon kipi CLI'da YOK (batarya `kesif=YOK` der, B34 kardeşiyle aynı): mutasyonlar
  koşucunun içindedir, betik **bellekte** dönüştürülüp geçici depoya yazılır — **gerçek
  kaynağa ASLA yazılmaz** ⇒ komşu korpus kirlenmez.

### ⚠ Kapsam sınırı / DOĞRULANAMADI
1. Korpus **Git-for-Windows `bash -e`** ile koşar (GitHub Actions varsayılanı `bash -e {0}`).
   İş akışında `shell:`/`defaults:` override **YOK** (ölçüldü: `project-guard.yml` +
   `guard.template.yml`de 0 isabet), ama **gerçek Actions koşumu ölçülmedi** (`act` yok).
2. `EVENT` olarak yalnız `push` ve `pull_request` üretilir — şablon tetik sözleşmesi
   (`push: branches:[main]` + `pull_request`) başkasını tanımlamıyor. `workflow_dispatch` /
   `schedule` **ölçülmedi**.
3. Korpus `leak` ve `validators` job'larını **ölçmez** — yalnız `behavior-surface`.
4. `scripts/agent_watchdog.sh`teki 4 `2>/dev/null` isabeti bu korpusun **dışındadır**
   (kapı değil, operatör izleme betiği; fail-open olup olmadığı ölçülmedi — Q adayı).

---

## B36 — ÖLÇÜM-YOKLUĞU SÖZLEŞMESİ: "0 birim taradım" ≠ "ihlal yok" (Q232 · Q250 · Q254)

**Bileşenler:** `scripts/check_ui_odata_refs.py` · `scripts/validators/check_hook_injected_paths.py` ·
`tests/run_battery.py` (+ tükettikleri ortak katmanlar: `scripts/utils/kapsam.py` ·
`scripts/validators/_gate_status.py`)

```bash
# ① korpus (16 vektör, TAMAMI çevrimdışı — SAP/ağ GEREKMEZ)
python tests/fixtures/olcum_yoklugu_sozlesmesi/run.py            # 16/16 OK

# ② batarya: 5 mutasyon kipinin HEPSİ düşmeli
python tests/run_battery.py olcum_yoklugu_sozlesmesi             # 6/6 PASS

# ③ kardeşler (aynı sözleşmenin diğer tüketicileri — biri yeşil derse öteki sessizce kayar)
python tests/fixtures/validator_kapsam_paydasi/run.py            # kapsam_eki K1 sınırı
python tests/fixtures/run_battery/run.py                         # 25/25 (ATLA işareti eklendi)
python tests/fixtures/b0_secim/run.py                            # 20/20 (HARITA satırları değişti)
python tests/fixtures/hook_bash_ve_stderr_kapsami/run.py         # ⚠ aşağıdaki nota bak
```

**⚠ `hook_bash_ve_stderr_kapsami/B1b` junction'lı worktree'de DÜŞER — ortam artefaktı.**
Atıf yapmadan "benim değişikliğim kırdı" DEME; kontrol grubu **aynı ağaçta** kurulur
(farklı dizin kontrol grubu DEĞİLDİR):
```bash
# pristine HEAD sürümünü ağaca SERMEDEN exec et; __file__ gerçek yola set edilir ki
# `parents[2]` core kökünü doğru çözsün. Fixture'ın kendi ölçümü tekrarlanır.
python - <<'PY'
import importlib.util, io, contextlib, re, subprocess
from pathlib import Path
KOK  = Path.cwd()
GATE = KOK / "scripts" / "validators" / "check_hook_injected_paths.py"
def olc(src, etiket):
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader("_x", loader=None))
    m.__file__ = str(GATE); exec(compile(src, str(GATE), "exec"), m.__dict__)
    def t(mm):
        b = io.StringIO()
        with contextlib.redirect_stdout(b): mm.main()
        e = re.search(r"enjekte edilen (\d+)", b.getvalue()); return int(e.group(1)) if e else 0
    esk = m.STDERR_HOOKLAR; m.STDERR_HOOKLAR = (); a = t(m); m.STDERR_HOOKLAR = esk; b = t(m)
    print(f"[{etiket}] sondasiz={a} sondali={b} B1b={b>a}")
olc(subprocess.run(["git","show","HEAD:scripts/validators/check_hook_injected_paths.py"],
                   capture_output=True).stdout.decode("utf-8"), "PRISTINE HEAD")
olc(GATE.read_text(encoding="utf-8"), "CALISMA AGACI")
PY
# İki satır AYNI ise düşüş ÖN-VARDIR (2026-09-04'te ikisi de `sondasiz=4 sondali=1`).
```
**Kök (teşhis, onarım DEĞİL):** worktree'de `governance/infra-findings.md` proje kökünden
çözülmez ⇒ gate FINDING dalına girer; koşucunun `enjekte edilen (\d+)` regex'i **iki mesaj
biçimini karıştırır** — OK dalında TOPLAM'ı, FAIL dalında `1/8`in **1**'ini okur. Q adayı.

**Ne ölçülür (sınırlar dâhil):**
- `A1-A6` — çözülmeyen `--app` / `webapp` yok / 0 dosya **üçü de AYRI** raporlanır ve
  çıktıları birbirinden FARKLIDIR (eski kusur: bayt-birebir aynıydı).
- `B1-B3` — payda 0 → `measured=false` + exit 1; gerçek koşumda sıfır-dalı girilmez;
  kardeş korpusun bağlı olduğu `enjekte edilen <N>` çapası korunur.
- `C1-C5` — izlenmeyen dosya varken batarya satırı **ATLA** (PASS değil); temiz kurulumda
  yine PASS; gerçek ihlal hâlâ FAIL; git'siz kökte `PAYDA OLCULEMEDI`.
- ⭐ **`X1`/`X2` SİLİNEMEZ** — bu turun BİLİNÇLİ olarak *yapmadığı* iki şeyi korurlar:
  `X1` "ATLA çıkış kodunu değiştirmez", `X2` "`kapsam_eki(0,..)` hâlâ FAIL değil"
  (`kapsam.py` K1 kararı: sıfır kapsam meşru olabilir). Bunlar olmadan sözleşme bir gün
  sessizce ya gevşetilir ya da meşru-boş kapsam kırmızıya çevrilir.

**⚠ Fixture kum ORTAMI da kopyalar:** `kum_repo()` sandbox'a `.gitignore` (`.tmp/`) yazar.
Gerçek repoda `.tmp/` gitignore'ludur (`git check-ignore .tmp/battery/… ` → rc=0) ve batarya
ham çıktılarını oraya yazar; `.gitignore`'suz kumda aracın **kendi artefaktı** "izlenmeyen
dosya" diye sayılır ve C2 (meşru yeşil) SAHTE-KIRMIZI olur. Kusur değil, kum eksiğidir.

**⭐ DÖRDÜNCÜ ÜYE — Q262 (2026-09-09): `check_fs_no_analysis_log.py` sıfır kapsamda "temiz" diyordu.**
Bu gate aynı sözleşmenin kapsamındaydı ama K1 turunda (2026-08-20) **bağlanmamıştı** — gate
08-17'de doğdu, `utils/kapsam.py` yardımcısı 08-20'de yazıldı, arada kaldı. `total == 0` dalı
`n_docs == 0` ile `n_docs == 21`i **AYNI verdict'e** ("temiz") çöküyordu.

```bash
python tests/fixtures/fs_docstd/run.py                  # 51/51 (Q262 öncesi 48)
python tests/run_battery.py fs_docstd                   # 15/15 PASS (14 mutasyon kipi)
# ⚠ TEK KİP: `--kip=` biçimi ZORUNLU (boşluklu yazım argparse'a option gibi görünür ve
#   `unrecognized arguments` verir — run_battery docstring'indeki örnek bu yüzden ÇALIŞMIYOR)
python tests/run_battery.py fs_docstd --kip=--mutasyon-boskapsam   # 2/2 PASS: taban 51/51 +
                                                        # 49/51 (düşen TAM OLARAK A12+A12b, A13 AYAKTA)
```

- `A12` — boş sandbox (proje VAR, FS/EK YOK) → temiz-verdict YOK · `BULUNAMADI` + `KAPSAM SIFIR`
  VAR · **exit 0 KORUNUR** (sıfır kapsam meşrudur; `kapsam.py` K1 kararı, ADR 0019).
- `A12b` — satır EYLEME DÖNÜŞÜR: çözülen `kök=` + `IX_SOURCE_ROOT` yazılı.
- ⭐ **`A13` SİLİNEMEZ (FP çapası / pozitif kontrol)** — DOLU ve temiz korpus (1 doküman)
  HÂLÂ `): temiz` verdict'i + `1 FS/EK dokümanı` paydası vermeli. Onsuz "her yeşili
  şüpheliye çevirmedim" iddiası kanıtsızdır.
- ⚠ **ÇAPA "temiz" KELİMESİ DEĞİL, `"): temiz"` VERDİCT CÜMLESİDİR** (A6 ile aynı sözleşme):
  sıfır dalının metni "temiz" kelimesini BİLEREK kullanmaz.
- ⚠ **ÖLÇÜM KORPUS DÜZEYİNDEDİR:** `--file <yol>` verilince `n_docs` daima 1'dir ⇒ kusur
  yalnız TAM TARAMADA görünür. Tek dosyayla test eden bir vektör bunu göremez.

**⭐ BEŞİNCİ ÜYE — Q275 (2026-09-13): aynı gate payda > 0 iken de KAPSAMI GİZLİYORDU.**
Q262 "0 doküman" sessizliğini kapattı; Q275 "22 doküman tarandı" cümlesinin **neyi saymadığını**
kapatır: alt klasördeki FS/EK (`docs/<alt>/`) hiç görülmüyordu, TS/KD ad süzgecinde düşüyordu
ve çıktı bunu söylemiyordu. Artık kapsam = `docs` alt ağacı, TS/KD `--tur` ile opt-in, her
koşumda `KAPSAM:` satırı (taranmayan türlerin sayısı aynı walk'tan türetilir).

```bash
python tests/fixtures/fs_docstd/run.py                  # 61/61 (Q275 öncesi 51)
python tests/run_battery.py fs_docstd                   # taban + 17 mutasyon kipi
python tests/fixtures/gevsetme_pozitif_kontrol/run.py   # 11 + 5 (_iter_docs uyumu, M5 prune çapası)
python tests/fixtures/run_battery/run.py                # 25/25 (P2 pini = fs_docstd kip sayısı 17)
```

- **ESKİ KOD KIRMIZISI ölçülür, varsayılmaz:** HEAD sürümü `scripts/validators/_taban_check_fs.py`,
  koşucu `tests/fixtures/fs_docstd/_taban_run.py` (yalnız `VALIDATOR` sabiti değişik) olarak AYNI
  dizinlere kopyalanıp koşulur, sonra ikisi de silinir → **54/61**; düşenler TAM OLARAK
  A14 · A15 · A15b · A16 · A16b · A16c · A19. A14b (doğrudan `docs/` kontrol grubu) · A14c
  (`_SKIP` / `ref_docs` / öneksiz / TS-KD varsayılanda FP çapası) · A18 eski kodda da yeşildir.
- ⭐ **A18 SİLİNEMEZ (3. bağlam FP çapası):** kökün ÜST dizini `docs` adlıysa proje "docs ağacı"
  sayılmamalı. `docs` bileşenini MUTLAK yolda arayan bir uygulama bu vektörde düşer.
- **GERÇEK-KORPUS KONTROL GRUBU (her dokunuşta):** tüketici projede eski ve yeni sürümü
  `--max-examples 0` ile koş; yeni çıktıdaki `[WARN]` bloklarından ebeveyni `docs` olanları süz →
  eski çıktının bloklarıyla **birebir eşit** olmalı (2026-09-13: 11 = 11, eşit). Yalnız alt klasör
  blokları eklenir.
- Mutasyonlar: `--mutasyon-altagac` (eski "ad==docs" süzgeci) · `--mutasyon-beyan` (KAPSAM satırı
  sökülür) · `--mutasyon-tur` (`--tur` yok sayılır; A16c hata dalı AYAKTA kalır).

**⭐ HOOK KARDEŞİ — Q294 (2026-09-13): `post_validate` `doc-fs` dalı aynı evreni kullanır.**
Hook eskiden yalnız doğrudan `docs/` çocuğunda ateşliyordu; artık `docs` alt ağacı (köke göreli),
kök çözülemezse eski ölçüt. Sayılar bu bloğun üstündekini GÜNCELLER: korpus **67/67**, batarya
**taban + 19 kip**, `run_battery` P2 pini **19**.

```bash
python tests/fixtures/fs_docstd/run.py      # 67/67
python tests/run_battery.py fs_docstd --kardes hook_bash_ve_stderr_kapsami negatif_test_harness bos_seans_markeri run_battery
# ⚠ core_precommit --all `git ls-files`i ÇAĞRININ cwd'sinde koşar: kabuğun cwd'si tüketici projeyse
#   O REPOYU tarar (2026-09-13: 37746 sahte ihlal, hiçbiri bu dalın dosyası değil). cwd = worktree kökü.
```

- **ESKİ KOD:** HEAD hook'u `scripts/hooks/_taban_post_validate.py`, koşucu `hook_adi="_taban_post_validate"`
  ile `tests/fixtures/fs_docstd/_taban_run.py` → **64/67** (B9 · B9b · B12), ikisi de silinir.
- ⛔ **B11 SİLİNEMEZ:** kökün ÜSTÜ `docs` adlıyken hook susmalı; vektör AYNI env'de iç kontrol
  (kök altındaki `docs/FS` ateşler) taşır ve DOĞRUDAN çağrıyla koşar (shim core'u
  `CLAUDE_PROJECT_DIR/core`tan bulur, o kökte bağ yok). ⛔ **B13 SİLİNEMEZ:** env + işaret dosyası
  yokken doğrudan `docs/FS` yine ateşlemeli (daraltma çapası); marker TMP'ye düşer, vektör
  `TMP/TEMP/TMPDIR`'i kuma alır.
- Mutasyonlar: `--mutasyon-hookagac` (kök çözümü sökülür → her yol eski ölçüt) · `--mutasyon-hookmutlak`
  (`docs` mutlak yolda aranır → B11 düşer).
- ⚠ **Ölçüm betiğinde dedup tuzağı:** işaretsiz kökte hook OKU marker'ını `gettempdir()/.tmp`e
  yazar; eski/yeni kodu aynı `session_id` ile art arda koşarsan ikinci koşum sahte "OKU yok" basar.

## B37 — `check_cds_currency_reference` ÇOK-SATIRLI ifade + `union` dalı (Q234+Q237, ⚠GEVŞETME)
- Korpus (ev genişletildi, yeni dizin YOK):
  `python tests/fixtures/cds_curr_eksik_annotation/run.py` → **19 senaryo + 11 mutasyon**, exit 0.
  Tek komutla: `python tests/run_battery.py cds_curr_eksik_annotation --kardes populate_tables_unit_kind --precommit`.
  ⚠ `run_battery` **tek** `--kardes` kabul eder (son verilen kazanır) — kardeşler ayrıca elle:
  `cds_curr_satir_yorumu` (**19/19**) · `cds_curr_kaynak_tipi` (**19/19**, ayrıca `--mutasyon`
  → **4/4**) · `populate_tables_unit_kind` (**21/21 + 7**).
- ⚠ **BU BİR GEVŞETMEDİR — kabul ölçütü İKİ SAYIDIR, biri yetmez:**
  ① *"susturulan bulguların kanıtsız olanı = 0"* (FP kanıtı) ve
  ② *"karşı-kanıt vektörleri S11/S14/S15 yeşil"* (gerçek bulgu hâlâ yakalanıyor).
  Yalnız ① ile onaylanan bir daraltma, kapıyı sessizce körelten daraltmadır.
- **GERÇEK-KORPUS REGRESYON REÇETESİ (bu turun asıl kanıtı; her dokunuşta tekrarlanmalı):**
  validator'ı tüketici projedeki TÜM `*.cds|*.ddls|*.asddls|*.ddl` dosyalarına **eski** ve
  **yeni** sürümle koş; `(dosya, check_id, satır)` üçlüsü düzeyinde **küme farkı** al. Kabul:
  `YENİ DOGAN = 0` · `rc dağılımı DEĞİŞMEDİ` · susturulan her üçlü için annotation'ın
  **nerede olduğu** gösterilebiliyor. Ölçüldü 2026-09-04: **316 dosya · 52 → 9 bulgu ·
  susturulan 43 (31 çok-satırlı + 12 union 2.+ dal, 1'i her ikisi) · kanıtsız 0 · yeni doğan 0 ·
  rc 311×0 + 5×1 (değişmedi)**.
- ⭐ **KANIT BETİĞİ FIX'İN MANTIĞINI KULLANMAZ** (dairesellik yasağı): kaynağı ham metin olarak
  okur, dosya başından **parantez derinliği haritası** çıkarır, bulgu satırından yukarı yürür.
  ⚠ Bu betiğin KENDİSİ iki kez yanıldı ve düzeltildi — ikisi de aynı sınıf: **derinliksiz**
  yukarı yürüyüş `then a else b end,` gibi satırları *"önceki elemanın sonu"* sanıyordu
  (o virgül `currency_conversion(` argümanının içindedir). Derinlik eklenmeden bulgu kovaları
  20 vakayı *"kanıt yok"* diye işaretledi — yani **ölçüm aleti**, ölçtüğü şeyden önce
  doğrulanmalı.
- ⚠ **TASARIM SINIRI ÖLÇÜMLE SEÇİLDİ — paren-tabanlı sınır YANLIŞTIR:** kusurun iki yazım
  biçimi var. ① `cast( … ` ile başlayan, ilk satırı paren-DENGESİZ biçim. ② `case when x <> ''
  and x is not null` ile başlayan, ilk satırı paren-**DENGELİ** biçim. Yalnız ①'i kapatan bir
  sınır ölçümde **52→24**'te takılır ve kalan 24 *"gerçek bulgu"* sanılır. Doğru sınır CDS
  gramerinden gelir: eleman **derinlik 0'daki ayraçta** (`,` `{` `}` `;`) biter.
- ⭐ **FIX'İN KENDİ EN TEHLİKELİ GERİLEMESİ (S16 bunu çivilller):** select listesinin **SON**
  elemanı **virgülsüzdür**. Birleştirme onu `}` ile kaynaştırırsa `_ELEMAN` deseni kırılır ve
  eleman **sessizce kaybolur** — daraltmanın en sinsi biçimi budur. `_AYRAC_BASI`'nin `}` dalı
  tam bunun içindir; **M9** onu öldürür.
- ⚠ **ÇAPA SATIRLARI BİLEREK BAYT-AYNI BIRAKILDI:** mevcut M1-M5 yamaları
  `'severity': 'WARNING' / 'line': i / 'check_id'` üçlüsüne, `_eleman_tipi` dallarına ve payda
  `print`'ine dokunuyor. Yeni kod bu satırları **aynen korur** (döngü değişkeni `i` adı dahil,
  girinti derinliği dahil). Değişselerdi mutasyonlar `YAMA TUTMADI` verir ve korpus
  **sahte-yeşile** düşerdi.
- ⭐ **MUTASYON SAYISI = KATMAN SAYISI:** fix **altı** bağımsız değişmez getirdi, altı mutasyon
  yazıldı — M6 birleştirme · M7 `union` dal sayacı · M8 miras kuralının GENİŞLİĞİ (sessiz
  yutma yönü) · M9 `}` boşaltması · M10 annotation ayraç birleştirmesi · M11 tırnak-duyarlılık.
  ⚠ **M10 İLK YAZIMDA KAÇTI**: iki satırlık `@UI.lineItem: [ { … } ]` bloğunda arta kalan parça
  bir SONRAKİ elemana yapışıyor ve `bekleyen`i **düşürmüyordu** ⇒ mutasyon gözlenemiyordu.
  Vektöre üçüncü satır (ikinci `lineItem` girdisi) eklendi; parça artık derinlik 0'da
  **virgülle** bitiyor, kendi birimi oluyor ve `_YAPISAL` olmadığı için bloğu SIFIRLIYOR.
  Ders: *"mutasyon KAÇTI"da ilk hipotez 'korpus zayıf' değil, 'o koşula ulaşan bir şekil yok'."*
- **Dokunulursa BİRLİKTE koşulacaklar:** `check_cds_currency_reference.py`'ye dokunan tur
  **dört** korpus koşar (B26 ile aynı liste): `cds_curr_satir_yorumu` (V1) ·
  `cds_curr_kaynak_tipi` (V2, `--mutasyon` dahil) · `populate_tables_unit_kind` (B-13, aynı
  sözlük) · `cds_curr_eksik_annotation` (derinlik + bu tur). HARİTA dördünü de bağlar.
- ⚠ **DOĞRULANAMADI (canlı SAP):** *"`union` 2. dala annotation eklemek aktivasyonu kırar"*
  bu turda canlı sistemde YENİDEN ÜRETİLMEDİ; dayanak `playbook/adt-cds.md` T4-b'nin yazılı,
  aktivasyonda kanıtlanmış kuralıdır. Fix kaynağa dokunmadığı için karar bu dayanağa
  güvenle verilir — ama *"canlı ölçüldü"* DENMEZ.
- ⚠ **ORTAM NOTU:** `b0_secim` bu worktree'de `10 FAIL / exit 1` verir; kontrol grubu
  (dokunulmamış `HEAD` sürümü) **bayt aynı** çıktı üretir ⇒ bu turla ilgisi yok.
## B38 — ADT uç URL'i: `/source/main` nereye eklenir, nereye eklenmez (Q217=Q229 · Q221=Q228)
- `python tests/fixtures/adt_uc_url_cozumu/run.py` → **23/23** · MUTASYON (`--mutasyon`, taban `e3484a1`) → **12/23**.
- **Değişmezler:** ① sınıf alt-include ucu (`/oo/classes/<CLS>/includes/<seg>`) KAYNAK UCUDUR,
  `/source/main` EKLENMEZ (canlı: çıplak **200 / 154609 bayt** ↔ ekli **404 / 26 bayt**);
  ② klasik program include'u (`/programs/includes/<X>`) ve TANINMAYAN segment ek ALIR
  (muafiyet dar); ③ segment listesi `CLASS_INCLUDE_TYPES` — ikinci literal YOK;
  ④ `func` generic URL'e girerse **ValueError** (sessiz 404 değil), mesaj kanonik ucu
  (`/functions/groups/<fg>/fmodules/<fm>`) ve kanonik aracı söyler; ⑤ 404 mesajı VAR OLMAYAN
  obje adı ilan etmez.
- ⛔ **SİLİNMEZ ÇAPALAR** (mutasyonda da GEÇMELİ — 12 vektör): A2 · A3a-c · A4 · A5 · A8 ·
  A11 (istisna sözleşmesi: tip/kod/endpoint) · B4 (altı komşu tipin URL'i) · B5 (`function`
  girdisi silinmedi) · B6 · C2. Bir çapa yardımcı FONKSİYONA bakarsa mutasyonda düşer ve
  **çapa olmaktan çıkar** (ilk yazımda bu yaşandı, düzeltildi).
- ⚠ **KAPSAM SINIRI:** `func` için çalışan generic yol AÇILMADI (grup adı türetilemez);
  yazma yolundaki üç kardeş (`fetch_source_etag` · `set_object_source` · `get_transport_info`)
  `/source/main`'i hâlâ kendi içlerinde ekliyor — bu turda bilinçli DOKUNULMADI.
- Kardeş korpuslar: `class_include_push` (15/15) · `ddic_okuma_yolu` (31/31, DDIC ekseni
  DEĞİŞMEDİ) · `b0_secim` (P3 pini 7→8; HARİTA satırı eklenince BİRLİKTE güncellenir).
## B39 — `hook_bash_ve_stderr_kapsami/B1b` ÖLÇÜM ÇAPASI İKİ ANLAMA BİRDEN UYUYORDU (Q249)

- **Koşum:** `python tests/fixtures/hook_bash_ve_stderr_kapsami/run.py` → **11 senaryo + 5
  mutasyon**, exit 0. (Q249 öncesi 9 + 4; yeni: `B1c` çapa-biçimi · `B1d` iki-dal · `M5`.)
- ⭐ **BU KORPUS ÜÇ TOPOLOJİDE KOŞULUR — tek topolojide yeşil, KANIT DEĞİLDİR.** Değişken
  `CLAUDE_PROJECT_DIR`'dir (gate `project_root()` ile proje kökünü oradan alır); koşucunun
  kendi `KOK`'u DEĞİŞMEZ, bu yüzden üç ölçüm de aynı ağaçtan yapılabilir:

  ```bash
  # (a) DEV_CORE worktree'si  (core/ junction VAR, governance/infra-findings.md YOK)
  CLAUDE_PROJECT_DIR=<worktree>     python tests/fixtures/hook_bash_ve_stderr_kapsami/run.py
  # (b) DEV_CORE ana ağacı    (core/ YOK — core'un kendisi)
  CLAUDE_PROJECT_DIR=<DEV_CORE>     python tests/fixtures/hook_bash_ve_stderr_kapsami/run.py
  # (c) gerçek bir proje      (core/ junction VAR, infra-findings.md VAR)
  CLAUDE_PROJECT_DIR=<proje kökü>   python tests/fixtures/hook_bash_ve_stderr_kapsami/run.py
  ```
  ÜÇÜNÜN DE `exit 0` + `11/11 senaryo` + `5/5 mutasyon YAKALANDI` vermesi gerekir.
  ⚠ Korpusu **bir projenin `core/` junction'ı üzerinden** çağırma (`<proje>/core/tests/...`):
  `Path(__file__).resolve()` junction'ı çözer ⇒ `KOK` yine DEV_CORE olur ve mutant kardeş
  dosyalar **canlı core'a** yazılır. Ölçmek istediğin değişken zaten `CLAUDE_PROJECT_DIR`'dir.

- **NEDEN (ölçüldü 2026-09-04):** `_toplam()` sayıyı gate'in insan-okur çıktısından
  `re.search(r"enjekte edilen (\d+)")` ile kazıyordu. O çapa gate'in **iki dalına birden**
  uyuyor ve iki **ZIT** şeyi okuyor: OK dalında **TOPLAM**, FAIL dalında **KIRIK** sayısı
  (`1/8`in `1`i). Aynı kodla, yalnız proje kökü değiştirilerek ölçülen sonuç:

  | proje kökü | sondasız (çapanın okuduğu) | sondalı (çapanın okuduğu) | eski B1b |
  |---|---|---|---|
  | DEV_CORE worktree'si | `[OK]` dalı → **4 = TOPLAM** | `[FAIL]` dalı → **1 = KIRIK** (toplam 8) | **FAIL** (gürültülü kırmızı) |
  | DEV_CORE ana ağacı | `[FAIL]` dalı → **4 = KIRIK** (toplam 4) | `[FAIL]` dalı → **8 = KIRIK** (toplam 8) | PASS — **SAHTE-YEŞİL** |
  | gerçek proje | `[OK]` dalı → **4 = TOPLAM** | `[OK]` dalı → **8 = TOPLAM** | PASS (doğru) |

  ⇒ Enstrüman yalan söylüyordu, kod değil. Asıl tehlike gürültülü kırmızı DEĞİL, ikinci
  satırdaki **sahte-yeşil**tir: orada vektör "kırık sayısı"nı kıyaslıyor ve ölçmesi
  gereken şeyi hiç ölçmüyor.

- **ÇÖZÜM:** gate `olc() -> (toplam, kirik)` **veri** arayüzü verir; `main()` yalnız sunum
  + exit kararıdır ve **çıktı metni bit düzeyinde değişmedi**. Korpus sayıyı veriden alır.
  `olc()` kaybolursa `B1c` **gürültülü** FAIL verir (çökme değil) — `M5` bunu ölçer.
- **Dokunulursa BİRLİKTE koşulacaklar:** `check_hook_injected_paths.py` → bu korpus
  **VE** `init_project_iskelet` (P2 vektörü aynı gate'i alt-süreç olarak koşar, çıktı
  METNİNE bakar — metin sözleşmesini kıran değişiklik orada patlar).
- ⚠ **SINIR / DOĞRULANAMADI:** üç topoloji de **Windows**'ta ölçüldü; Linux (CI) ayrımı
  bu turda yerel olarak üretilemedi — CI koşumu ayrı kanıttır.

## B40 — `build_package_index` SIRALAMA determinizmi (Q248; B13b/Q214'ün KARDEŞİ)

**Bileşen:** `scripts/build_package_index.py` (tüketici kapı: **C-REG-01**
`--check`, `run_all_validators` PROJE modu).

```bash
python tests/fixtures/paket_indeks_siralama/run.py              # 12/12, exit 0
python tests/fixtures/paket_indeks_siralama/run.py --mutasyon   # 8/12 — düşenler
                                                                # TAM OLARAK V1·V1b·V4·V5
python tests/run_battery.py paket_indeks_siralama --precommit   # taban + mutasyon + precommit
```

- ⛔ **ANAHTARI DEĞİŞTİRMEDEN ÖNCE `build_core_index._siralama_anahtari` DOCSTRING'İNİ OKU.**
  Buradaki `_siralama_anahtari` = `p.name`, oradaki `rel.as_posix()` ilkesinin **tek segmentli
  hâlidir** (sıralanan şey kardeş dizinlerdir; ortak ön-ek sırayı etkilemez). İkinci bir
  sıralama ilkesi İCAT ETME — `parts` ve `as_posix().lower()` alternatifleri Q214'te ölçülüp
  reddedildi. `V6` (`PKG001 < PKG10 < PKG2`) doğal/sayısal sıraya sessiz kayışı ÇİVİLER:
  byte-sırası "yanlış" değil **KARARLIDIR**.
- ⭐ **`V4`/`V4b` SİLİNEMEZ — mutasyonun Linux'ta da ölmesini SADECE onlar sağlar.** Kusur
  tek-segmentli adlarda **yapısal olarak yalnız Windows'ta** görünür (POSIX'te anahtarsız
  `sorted(Path)` zaten byte-sırası verir; Q214'teki `alt/` ↔ `alt-ek.md` ön-ek ekseninin
  buradaki karşılığı YOKTUR). `V4` üreticiye, `iterdir()`'ü `__lt__`'si Windows-flavour
  ile kıyaslayan sahte nesneler veren bir kök verir; `V4b` o sahte kıyası **kalibre eder**
  (V4b olmadan V4 boş törendir). `V2`/`V3` ise korpusun gerçekten ayrıştırıcı olduğunu ve
  simülatörün bu platformun gerçeğini yeniden ürettiğini ölçer.
- **Mutasyon bellekte `exec` edilir, repoya dosya YAZILMAZ** (komşu fixture'ları kirletmez).
  ⛔ Pinli-SHA / `git show HEAD:` tabanı KULLANILMAZ: fix merge edilince taban = fix olur
  ve mutasyon sessizce ölür.
- **Anahtar/sıralama değişirse:** `python core/scripts/build_package_index.py` her projede
  YENİDEN koşulup `governance/package-registry.md` commit'lenir; koşulmazsa **C-REG-01**
  `[FAIL] package-registry.md BAYAT` der. ⚠ Q248 fix'inin kendisi bunu **gerektirmedi**:
  geçiş ölçümünde (`--check`, gerçek proje ağacı: 8 modül / 23 paket, adların tümü BÜYÜK
  harf+rakam) fix ÖNCESİ ve SONRASI **ikisi de `[OK] taze`** ⇒ churn 0.
- ⚠ **BU KAYIT LATENT'TİR** — "bugün ısırmıyor" ≠ "sorun yok". Karışık harf-durumlu tek bir
  modül/paket adı doğduğu an Windows'ta üretilen registry Linux CI'da BAYAT görünür.
- **Dokunulursa BİRLİKTE koşulacaklar:** bu korpus **VE** `python tests/fixtures/core_index_siralama/run.py`
  (kardeş üretici, aynı ilke — biri sessizce sapmasın).

## B41 — run_all_validators çıktı kipi (--ozet / --ayrintili) (Q203)

```
python tests/fixtures/run_all_ozet_kipi/run.py          # 13 senaryo, exit 0
python tests/run_battery.py run_all_ozet_kipi           # + 10 mutasyon kipi (hepsi DÜŞMELİ)
```

- ⛔ Bayraksız kip BAYT-EŞ kalır: CI · post_validate (stdout kuyruğu) · ix_doctor (son 4 satır) bu biçimi okur. S1a/S1c beklenen metni spesifikasyondan kurar — biçim değişirse önce tüketicileri tara.
- ⛔ Özet kipi YALNIZ rc=0 kapıya uygulanır. Görünür-zorunlu listeden işaret ÇIKARMAK gevşetmedir (⚠GEVŞETME + FP kanıtı); eklemek serbesttir.
- ⚠ Süzgeç stdout VE stderr'e ayrı uygulanır: gerçek projede [ÖLÇÜLEMEDİ] ve warn-first [BULGU] satırları stderr'de (ölçüldü). S4b + --mutasyon-stderr-gorunur-yok bu ekseni çiviler.
- ⚠ `bulgu-etiketi` etiket sayımıdır, validator'ın kendi sayımı DEĞİL; etiketsiz çıktı `gizlenen` sayısında görünür.
- Canlı etki ölçümü: `CLAUDE_PROJECT_DIR=<proje> python scripts/validators/run_all_validators.py --quick [--ozet]` → stdout+stderr ayrı say; taban kodu `_` önekli kardeş dosya olarak aynı dizinde koş (utils importu __file__'dan çözülür).
- Şablon çapası: `pre-commit.template` kapanış satırı ve `else` dalı kardeş korpusların (precommit_junction_failclosed M1/M2, precommit_kopya_surum_esligi) çapasıdır; `--ozet` yalnız çağrı satırındadır. Şablona dokunan tur dört korpusu birlikte koşar.
- Fixture/batarya/b0_secim worktree KÖKÜNDEN koşulur; kök dışından b0_secim sahte 12/20 verir.
- **Q296 ek (2026-09-13):** dosyası bulunmayan validator Özet tablosunda `[FAIL]   <label>  · KOŞTURULAMADI: validator dosyası YOK (<script>)` satırıyla görünür (iki kipte). S6 bu satırı iki kipte çiviler; kip sayısı **11** (yeni `--mutasyon-tablo-eksik-yok`). Eski kod karşıtlığı: `Q203_RAV_KAYNAK=<git show 9934ba7:scripts/validators/run_all_validators.py>` → 12/13, yalnız S6 kırmızı.
## B42 — `check_ui_odata_refs` DESEN KAPSAMI: dosya var ama binding görülmüyor ≠ "TEMIZ" (Q284; B36/Q232'nin bir kat aşağısı)

```
python tests/fixtures/ui_odata_refs_kapsami/run.py                     # 14 vektör, TAMAMI çevrimdışı
python tests/run_battery.py ui_odata_refs_kapsami --kardes olcum_yoklugu_sozlesmesi b0_secim
```

- Çevrimdışı mekanizma: araç BELLEKTE exec edilir, `load_conn`/`fetch_metadata` sentetik `$metadata` döndürecek şekilde yamanır, sonra gerçek `main()` + argparse koşar. Yama `main()` çağrısından ÖNCE yapılır (global adlar çağrı anında çözülür).
- ⛔ V3 ve V5 SİLİNEMEZ: değişken yolu metadata'da yoksa `[?] UYARI` (KIRMIZI değil) ve JSON-model `"/Ad"` literalleri KIRMIZI üretmez. İkisi de korpusta ölçülmüş FP sınırıdır (67 JSON yolu · 2/16 başka servis). `--mutasyon-uyari-kirmizi` bu sınırı çiviler.
- ⭐ Eski-kod karşıtlığı: fixture'ı ve `git show <taban>:scripts/check_ui_odata_refs.py`'yi (+ `scripts/utils/kapsam.py`) aynı göreli düzende bir kum ağacına kopyala, fixture'ı oradan koş. Beklenen: yalnız kontrol/sınır vektörleri geçer (V1c · V6 · V6b · V9 = 4/14).
- Canlı önce/sonra (proje kökünde `.conn_adt`, salt-GET): her `ui/*/webapp/manifest.json` için `python scripts/check_ui_odata_refs.py --app <app> --cwd <proje>` → `[X]`/`[!]` satır kümesini önce/sonra kıyasla. Ölçüt: KIRMIZI kümesi AYNI; farklar yalnız `[OK]` binding + `[?]` uyarı satırlarında.
- ⚠ Mutasyon çapaları satır ÖNEKİyle bulunur (`RE_PATH = ` …) ve her biri TAM 1 kez olmalı. Desen satırını yeniden adlandıran tur `KURULAMADI` görür (KACTI değil).
- ⚠ Satır sonu/CR ölçümünü kabukta `grep -c $'\r'` ile iç içe `$(…)` içinde YAPMA: 2026-09-13'te her satırı saydı (sahte "CRLF"). Bayttan ölç + `git hash-object --no-filters` == index blob.

## B43 — `populate_cds_views` RAP başlık tespiti (`define [root] view|abstract entity`) (Q298)

```
python tests/fixtures/cds_paket_kapsami/run.py     # 27 senaryo + 14 mutasyon, exit 0
python tests/run_battery.py cds_paket_kapsami --kardes push_atlandi_ve_kaynak_izi worktype_alt_tur --precommit
```

- ⛔ Başlık deseni TEK yerde yaşar (`RAP_BASLIK_DESENI`): tespit (`RAP_VIEW_ENTITY_RE`) ve ad yakalama ondan türer. İkinci bir literal yazma — M12 ikisinin ayrışmasını yakalar.
- ⛔ Muafiyetin kapsamı = TD-spec kapısı + klasik sqlViewName/`define view` kuralı. RAP dalının ad kalıbı ve sqlViewName **yasağı** root abstract'ta da işler: P10c/P10d bunu çiviler, SİLİNMEZ. P10e klasik dalın pozitif kontrolüdür (M14 aşırı geniş tespiti onunla yakalar).
- Eski kod karşıtlığı: `git show afae4be:scripts/populate_cds_views.py > scripts/_taban_populate_cds_views.py` + `PCV_PATH`'i ona çeviren `tests/fixtures/cds_paket_kapsami/_taban_run.py` → **23/27** (P10a · P10c · P10d · RA1). İkisini koşum sonrası sil. Mutasyonlar bellekte `exec` edilir, pinli SHA yok ⇒ sığ klonda (CI) da koşar.
- Desen genişletilecekse (ör. `transient view entity`): önce gerçek bir `.cds` korpusunda eski/yeni **dal geçişini** say (çapraz geçiş = kapsam değişikliği = ⚠GEVŞETME) ve Q277 kapısıyla (`sap_adt_lib._validate_cds_source`) aynı biçim kümesini hedefle.
- Bilinen sınır (ölçüldü, değiştirilmedi): ad `{` ile bitişikse `(\S+)` `{`'yi yutar → sahte RAP ad hatası (düz ve root abstract'ta aynı). Çok satırlı `define root\n abstract entity` tanınır.

## B47 — `check_ui_odata_refs` ÇOK SERVİS + ÖLÇEMEDİM (Q299 + Q300; B42'nin devamı)

```
python tests/fixtures/ui_odata_refs_kapsami/run.py                     # 31 vektör, TAMAMI çevrimdışı
python tests/run_battery.py ui_odata_refs_kapsami --kardes olcum_yoklugu_sozlesmesi b0_secim --precommit
```

- Çevrimdışı mekanizma B42 ile aynı. `kos(app, md=dict, conn=…, session=…)`: `md` servis başına gövde ya da istisna; `session` verilirse `fetch_metadata` YAMANMAZ, gerçek fonksiyon sahte `requests.Session` ile koşar (N5 `timeout` kwarg'ını bu yolla çiviler).
- ⛔ W2b · W3 · W5 SİLİNEMEZ: "birleşime karşı ölçme yok" · "çözülemeyen referans ana servise karşı KIRMIZI kalır" · "ikincil ölçülemezse exit 2". Üçü de gevşetme sınırıdır; `--mutasyon-birlesim` · `--mutasyon-alici` · `--mutasyon-kismi-yesil` bunları çiviler.
- ⭐ Eski-kod karşıtlığı: B42'deki kum yöntemi (`git show <taban>:` araç + `utils/kapsam.py` + fixture kopyası). Beklenen: yalnız V vektörleri geçer (14/31). ⚠ Kum dizinini `rm -rf` ile temizlemeye çalışma (izin katmanı soru çıkarır); her koşuma YENİ dizin adı ver.
- Canlı önce/sonra (salt-GET, proje kökünde `.conn_adt`): taban kodu `_` önekli kardeş dosya olarak `scripts/`e yaz (utils importu `__file__`dan çözülür), her `ui/*/webapp/manifest.json` için iki sürümü koş, KIRMIZI satırlarını `(servis X)` son ekini atarak kıyasla. Ölçüt: yeni ⊆ eski (yeni KIRMIZI yok). Kalan her KIRMIZI için adın app'in TÜM servislerindeki varlığını ayrıca ölç — kalanın sahte mi gerçek mi olduğu buradan okunur. Bitince `_` dosyayı sil.
- Ağ/HTTP davranışı: yerel `http.server` sahte sunucusu (servis adına göre 401/404/500/HTML-200/asılı) + boş port (bağlantı reddi) + `.conn_adt`'siz cwd. ⛔ Canlıda 401 deneme (hesap kilidi). Beklenen yeni kod: hepsi rc=2, traceback 0; asılı sunucu ≈60 sn'de `ReadTimeout`.
- ⚠ Tam süit çıktısını dosyaya yazıyorsan ZAMAN DAMGASINI oku: aynı scratchpad'de önceki turdan kalan dosya "tamam" gibi okundu (2026-09-13: mtime 01:36, gerçek koşum 11:42).
- ⚠ Batarya `--precommit` satırında `ATLA` + IZLENMEYEN: provizyonlu worktree'de `.claude/` + `core/` izlenmeyendir. Kendi yeni dosyan yoksa ATLA bu sayıdan gelir — `git status --short -uall` ile ayır; provizyon dosyalarını `git add` ETME.

## B45 — FM (`func`) OKUMA KANALI + where-used'da "YOK" ↔ "0 ÇAĞIRAN" (Q261; B38/Q221'in kanal ayağı)

```
python tests/fixtures/fm_okuma_where_used/run.py        # 25 vektör, exit 0
python tests/run_battery.py fm_okuma_where_used --kardes adt_uc_url_cozumu dogrulama_kosamadi mcp_sahte_sonuc_uclusu grep_kapsam_gorunurlugu adtget_yokluk_kaniti --precommit
```

- **Kanal:** `SAPClient.resolve_function_module` (quickSearch `objectType=FUGR/FF` + TAM ad + `/fmodules/` uri) → `read_function_module` (kaynak `<uri>/source/main` text/plain · metadata çıplak uç `fmodules.v3+xml`). Tüketiciler: MCP `adt_get` · `adt_where_used` · `adt_impact_analysis` · `SAPClient.object_exists`/`where_used` (CLI `scripts/where_used.py`).
- ⛔ Generic `get_object_url(func)` ValueError'u DURUR (R10 silinmez çapa). Kanal kapının YANINDADIR; kapıyı "düzeltme" (grup adı FM adından türetilemez — B38).
- ⛔ Resolver filtresi `FUGR/FF`'dir. `FUNC` / `FUNC/FF` VAR OLAN FM için de 0 döner (canlı ölçüldü) — `--mutasyon-func-filtresi` bunu çiviler, R9a emülatörü kalibre eder.
  ⚠ **Düzeltme 2026-09-13 (Q306①, B53):** bu 0 `sap_client.search_objects` katmanının ölçümüdür. Ham quickSearch `FUNC`/`FUNC/FF` FM'i `FUGR/FF` tipiyle DÖNDÜRÜR; 0'ı istemci tip süzgeci (`FUNC≠FUGR`) üretir. Resolver için kural aynen geçerli; MCP `adt_search_objects` artık FM takma adını `FUGR/FF`'ye çevirir.
- ⛔ 406 ucun değil ACCEPT'in sonucudur: çıplak FM ucu `core.v1`/`application/xml` ile 406, `fmodules.v3+xml` ile 200. 406 görünce gövdeyi oku (kabul tipi orada yazar).
- **Üç ayrık sonuç:** bulundu · kanıtlı yok (`probe`) · bakamadım (`ok:false`). Arama ya da usageReferences hatasını "yok"a veya 0'a ÇEVİRME (`--mutasyon-bakamadim-yok` → R5·W5·C3). Var olmayan FM ucunda usageReferences **500** döner (sınıfta 200+[] — PATTERN #11), bu yüzden FM'de varlık önce çözülür.
- **7 mutasyon kipi** bellekte `exec` edilir (repoya yazmaz). Çapa dizesi tam 1 kez eşleşmezse `[KURULAMADI]` exit 2 — fix satırı yeniden yazılırsa ÖNCE `MUTASYONLAR` çapasını güncelle. Silinmez çapalar R9a · R10 · W6a; W6b yalnız `where-used-ayrim-sokuk`ta düşer (sınıf/FM "yok" dalı ortak).
- **Eski kod karşıtlığı:** dört modülün `git show 4b05609:<yol>` çıktısı aynı dizine `_` önekli kardeş (`scripts/_object_types.py`, `scripts/_sap_client.py`, `mcp_servers/sap_adt/tools/_atom.py`, `.../_query.py`) + `Q261_TABAN_ONEK=_` → **11/25**. Eski kodda geçen 11'in 4'ü kontrol (R9a·R10·W6a·W6b); 7'si (R4b·R5·R6·R8·W4·W5·C3) eski kod fail-closed olduğu için geçer — onların ayırt ediciliği MUTASYONA karşıdır, eski koda karşı değil. Kardeşleri koşum sonrası SİL.
- **Canlı teyit (salt-okur, 3. bağlam):** var olan FM · çağıransız FM (ör. IDoc inbound FM) · var olmayan ad · kontrol grubu sınıf (var/yok) üzerinde `adt_get` / `adt_where_used` / `adt_impact_analysis` func. ⚠ Canlı MCP sunucusu yeniden başlatılana kadar ESKİ kodu koşar — worktree kodunu Python import ile ölç.
- ⚠ **Bilinen sınırlar (bu turda değiştirilmedi):** usageReferences `references` listesi DEVC paket satırlarını da sayar (`count` şişer) · `adt_atc_check`/`adt_lock_check` func için kanal yok (ValueError) · `adt_search_objects(object_type='FUNC')` sahte 0 · resolver'ın yokluk kanıtı arama indeksidir (tam ad, `max_results=50`).

## B46 — Yazma hükmü kardeşleri: `create_rap_service.step_publish` gövde hükmü + `adt_struct_create` post-check üç durumu (Q292 + Q293; B11'deki Q278/Q273'ün kardeşi)

```
python tests/fixtures/yazma_hukmu_durustlugu/run.py     # 53/53, exit 0
python tests/run_battery.py yazma_hukmu_durustlugu --kardes aktivasyon_baseline_tazeligi dogrulama_kosamadi b0_secim mcp_sahte_sonuc_uclusu reviewer_tip_kapsam aktivasyon_sahte_ok unit_run_guard_riski transport_gorev_istek_cevrimi mcp_profil_aktivasyon_offline --precommit
```

- ⛔ TEK KAYNAK: publish hükmü `scripts/create_rap_service.py::publish_hukmu`'dadır; atom yalnız sarmalar (K5). Post-check hükmü `mcp_servers/sap_adt/_reviewer.py::post_check_ozeti`'dedir; atom ve composite aynı nesneyi kullanır (R8 · C10). İkinci bir kopya yazma. SEVERITY kümesi genişletilecekse `PUBLISH_SEVERITY_*` tek yerdedir.
- ⛔ `step_publish` ÜÇ DEĞERLİDİR: True / False / **None** (ölçülemedi). Çağıran `if ok` ile okur, yani None da zinciri durdurur (K6c → exit 1). None'ı True'ya çeviren bir "sadeleştirme" belirsiz gövdeyi başarı sayar.
- ⛔ SKIP ≠ temiz. `ReviewerResult.passed` SKIP'i geçmiş sayar; pre-flight için bu doğrudur. Post-check'te ise SKIP = zincir KOŞMADI ⇒ `unmeasured` + `hukum: olculemedi` + notice (C3 · C3b · R5c). `ok` değişmez.
- ⛔ KONTROL satırları SİLİNMEZ: K2 · K4 · K6b · C4 · C5 · C6 · C6b · C7 · C8 (+ B11'dekiler). C4/C6/C6b ⚠GEVŞETME sınırıdır.
- Mutasyon kipleri (/53, hepsi düşmeli): `--mutasyon` 36 · `--mutasyon-publish` 43 · `--mutasyon-postcheck` 46 · `--mutasyon-crs` 38 · `--mutasyon-composite` 45 · `--mutasyon-gorunurluk` 43. `--mutasyon-crs` atom P* vektörlerini de düşürür; bu harness kusuru değil, tek kaynağın kanıtıdır.
- Eski kod karşıtlığı (tek seferlik, CI'da koşmaz): `git show 4b05609:scripts/create_rap_service.py > scripts/_create_rap_service.py` + `git show 4b05609:mcp_servers/sap_adt/tools/composite.py > mcp_servers/sap_adt/tools/_composite.py` → `run.py --taban-kardes` → **39/53** (K1×2 · K3×2 · K6a · K6c · C1 · C1b · C2 · C3 · C3b · C8b · C9 · C10). Kopyalar `_` adıyla ayrı modül olarak yüklenir; gerçek modüller `sys.modules`'ta değişmez, çünkü atom onlara bağlıdır. Koşum sonrası SİL: `core_precommit --all` izlenmeyen dosyayı görmez.
- ⚠ Composite sahte istemcisi tek nesnede `session` + `get_object_metadata` + `create_structure` + `activate_object` taşır. `get_object_metadata` yaratmadan önce None dönmeli; aksi hâlde araç `already_exists` döner ve C vektörleri post-check'e hiç ulaşmaz.
- ⚠ MCP restart: `atom.py` / `composite.py` / `_reviewer.py` değişikliği çalışan MCP sürecine yalnız restart'la yansır. `atom._publish_hukmu` her çağrıda `import create_rap_service` yapar ama süreç önbelleği (`sys.modules`) yüzünden yine restart gerekir. CLI (`create_rap_service.py`) anında etkilenir.
- 🔴 Canlı SAP doğrulaması yok (B11 Q278 ile aynı sınır).

## B51 — Sözdizimi kontrolü `valid` üç değerli: `syntax_check_via_activation` kanonik gövde hükmüne bağlı (Q307)

```
python tests/fixtures/aktivasyon_govde_hukmu/run.py                 # 100 vektör (J = Q307), exit 0
python tests/fixtures/aktivasyon_govde_hukmu/run.py --taban eab0180 # Q307 öncesi üretim kodu → 88/100, exit 0 = karşıtlık VAR
python tests/run_battery.py aktivasyon_govde_hukmu --kardes aktivasyon_sahte_ok mcp_sahte_sonuc_uclusu sorgu_basarisizligi_gorunur veri_yetki_guardlari --precommit
```

- J bölümü dört giriş noktasını gerçek kodla koşar: lib `syntax_check_via_activation` (J1–J15) · `SAPClient.syntax_check` basılan metin (J16–J18) · MCP `query.adt_syntax_check` (J19–J21; `_conn.get_active_tier` ve `query._get_client` bölüm içinde yamalanır, `finally` ile geri alınır) · `syntax_check.main` rc + metin (J22–J24; `sys.argv` ve `SAPClient` geri alınır). Sahte sunucu (`_SozSunucu`) yalnız aktivasyon POST'una sabit gövde döner; GET gelirse 599 döner (sözdizimi kontrolü worklist okumaz).
- `--taban eab0180` beklenen: düşenler **tam olarak** J6–J12 · J16 · J19 · J22 · I1 · I2. KONTROL satırlarından biri düşerse vektör ya da harness bozuktur, karşıtlık değildir. `URETIM` artık `sap_client.py` + `syntax_check.py` içerir; taban kopyası üçünü birlikte geri alır.
- ⚠ Çapa tuzağı (bu turda yaşandı): CLI'nin ölçülemedi metni *"does NOT mean the source has syntax errors"* cümlesini içerir. Ayırt edici dizge `[FAIL] SYNTAX CHECK FAILED`'dir, `has syntax errors` DEĞİL.
- ⛔ SİLİNMEZ: J1–J5 · J17/J18 · J20/J21 · J23/J24 (kontrol koştuysa True/False korunur) · J13/J14 + M21 (ayrıştırılamayan gövde ve 403 kilit BİLEREK `valid:False`: `push_object` ön-kontrolü durdurmaya devam eder) · J15 (istek biçimi: tek POST, `method=activate`, `preauditRequested=true`).
- Mutasyon satırında `MUTASYON OZETI: 25/25` satırını oku (B50 uyarısı aynen geçerli).
- Canlı teyit (YAZMA — temiz bekleyen sürümü AKTİVE EDER; kullanıcı onayı + adt-gateway): bekleyen sürümü olmayan, zaten aktif bir Z sınıfında `adt_syntax_check` → gövdede `checkExecuted` değeri ve dönen `valid` / `valid_reason` kaydedilir. `checkExecuted=false` gelirse yeni `sozdizimi_belirsiz` görünürlüğünün gerçek bir vakasıdır (Q aday ② sondası değerlendirilir).

## B50 — Aktivasyon hükmü TEK KAYNAK: `aktivasyon_govde_hukmu` + worklist sondası + FUGR 2. faz FF (Q187 + Q188 + Q231)

```
python tests/fixtures/aktivasyon_govde_hukmu/run.py                 # 100 vektör (A–J; J bölümü = Q307, B51), SAP gerektirmez, exit 0
python tests/fixtures/aktivasyon_govde_hukmu/run.py --taban e34b2b2 # eski üretim kodu (geçici kopya) → 29/100 (J eklenmeden önce 15/75), exit 0 = karşıtlık VAR
python tests/run_battery.py aktivasyon_govde_hukmu --kardes aktivasyon_sahte_ok mcp_sahte_sonuc_uclusu --precommit
python tests/run_battery.py b0_secim                                # HARİTA pini (P3 = 13)
```

- Çevrimdışı mekanizma: sahte sunucu senaryo listesi değil **kural** taşır. 1. aktivasyon POST'u canlı faz-1 ioc gövdesini alır. Toplu gövdede parentUri'li FUGR/FF varsa hepsi-true gövde döner ve FUGR girdileri worklist'ten düşer, yoksa canlı yalnız-generation gövdesi döner. Worklist canlı biçimde (transport girdisi dahil) üretilir. Gerçek `SAPADTClient.activate_object` (alt sınıf yalnız `__init__`/CSRF'i sahteler), `create_rap_service` · `push_bo_atomic.Pusher.activate_many` · `populate_lock_objects.activate_lock_object` · `SAPClient` + `composite._activate_and_verify` · `atom.adt_activate` koşar.
- `canli/` = 2026-09-13 DEV gövdeleri, **maskeli** (grup/FM/sınıf adları `ZSD001_*`, transport `SAHK90000N`, kullanıcı `SAP_USER_A/B`; `<` XML özniteliğinde geçersiz olduğu için `<SAP_USER>` kullanılamadı). Yeni gövde eklerken önce maskele, sonra sızıntı taraması.
- Eşleştirme vektörleri `worklist_*.xml`'yi **fixture-yerel** ayrıştırıcıyla okur (`_canli_girdiler`), üretim ayrıştırıcısını çağırmaz: mutasyon tabanı olmasın.
- Mutasyonlar kopya ağaçta koşar (`scripts/` + `mcp_servers/` + fixture). Çapa parçası TAM 1 kez geçmezse `KURULAMADI` (KAÇTI değil). Koşucu hepsi yakalanınca **exit 0** döner ⇒ batarya satırı `AYIRDI` der; bu beklenen durumdur. ⚠ Tersi tuzak: koşucu kaçan mutasyonda exit 1 döndüğü için batarya onu `DUSTU/PASS` gösterir. Mutasyon satırında **`MUTASYON OZETI: N/N`** satırını ayrıca oku (bu turda M13 böyle gizlendi).
- ⛔ SİLİNMEZ: A12/M17 (⚠GEVŞETME hücresi `_BAYRAKSIZ_GOVDE_HUKMU`; karar değişirse ikisi BİLEREK birlikte güncellenir) · B7 (canlı aynı-ad F/FF; tip indirgemesi FF hedefine F'yi kalan dedirtir) · B4/B9 (FP) · E5/F5 (sonda kurulamadı = FAIL; sonda True/False iken hüküm zaten ezildiği için `is True`→`is not False` mutasyonunun TEK ayırt edicisi) · C4 (FUGR dışı tek POST, worklist GET 0).
- `--taban` beklenen: eski kodda A/B bölümleri adıyla düşer (fonksiyon yok = FAIL, çökme değil) · KONTROL satırları yeşil · C1 ve C5 eski kodun sahte başarısıyla yeşil (C1b/C1c/C1d/C5b düşer).
- Fixture'ı **repo kökünden** koş (b0_secim gibi seçim korpusları cwd'ye göre çözer; yanlış cwd sahte-KIRMIZI verir).
- Canlı teyit (YAZMA — kullanıcı onayı + adt-gateway, en dar kapsam): ① bekleyen FM'i olan bir FUGR'da `adt_activate(object_type="fugr")` → `ok:true` · `activation_verified:true` · bağımsız `adt_inactive_objects`'te grup ve FM yok. ⚠ 2. faz GÖVDESİ ve `hukum_sebep` MCP `client_log`'unda GÖRÜNMEZ (`SAPClient.activate_object` bool döner, yalnız `[OK]`/`[FAIL]` + hata metni basar; `_debug` yalnız `ADT_SAP_DEBUG=1` dosyasına ref SAYISINI yazar). Gövde ekseni için lib doğrudan çağrılır: `SAPADTClient().activate_object(...)` sözlüğünde `aktivasyon_hukmu` · `hukum_sebep` · `fugr_faz2` (`ff` listesi) + istek sarmalayıcısıyla POST params/gövde ② aynı turda zaten aktif bir DDLS'i yeniden aktive et → başarı, tek POST, worklist GET yok (kontrol grubu).

## B48 — `sap_set_object_description` PUT 412 tek retry + PUT sonrası aktivasyon/readback (Q175)

```
python tests/fixtures/aciklama_412_retry/run.py      # 17 vektör + 12 mutasyon, TAMAMI çevrimdışı, exit 0
python tests/run_battery.py aciklama_412_retry --kardes lock_modification_support transport_gorev_istek_cevrimi b0_secim --precommit
```

- Çevrimdışı mekanizma: sahte ADT sunucusu senaryo listesi değil **kural** taşır (`If-Match` == beklenen ETag → 200, değilse 412 gövdesi; 200 objeyi inaktife düşürür; aktive-bekleyen listesi durumdan üretilir). Gerçek `SAPADTClient.activate_object` · `_parse_activation_response` · `get_inactive_objects` · `_request_with_csrf_retry` koşar; yalnız HTTP oturumu, lock/unlock ve 423 teşhisi sahtedir. Script tek alt süreçte bellekte `exec` edilir (`__file__` gerçek yola çivili); her vektörün stdout/stderr'i ayrı bellek tamponuna alınır, script'in win32 akış sarmalaması gerçek akışa dokunmaz.
- Eski kod karşıtlığı: `git show 4b05609:scripts/sap_set_object_description.py > <scratch>/taban.py` → `run.py --kaynak <scratch>/taban.py` → **4/17** (V5 · V10 · V13 · V15). Repoya dosya yazılmaz.
- ⛔ SİLİNMEZ: **V16/M12** (⚠GEVŞETME sınırı: sunucunun ETag'iyle retry `If-Match` korumasını atlar, yalnız envelope bayt-eşitse yapılır) · **M8** (LOCK ile PUT arasına GET = 2026-07-30 423 sınıfı; ölçüt her PUT'tan hemen önce kendi LOCK'u) · **V10/M11** (komşu ad/URI FP çapası, gereksiz aktivasyon yok) · **V9/M6** (liste objeyi görmese de `?version=active` readback yakalar).
- ⚠ Mutasyon çapaları kaynaktaki metin parçalarıdır ve TAM 1 kez geçmelidir; satırı yeniden yazan tur `KURULAMADI` görür (KACTI değil).
- ⚠ Batarya `mutasyon` satırı `KIP YOK` der: mutasyonlar taban koşumunun İÇİNDE koşar (`cds_paket_kapsami` deseni); 12 `YAKALANDI` satırı taban çıktısındadır.
- ⚠ Provizyonlu worktree'de batarya precommit satırı `ATLA` olabilir: izlenmeyenler `.claude/` ve `core/` provizyonudur, kendi dosyalarını `git add` et, junction'ı `git add -A` ile süpürme.
- Canlı teyit (YAZMA — kullanıcı onayı + adt-gateway): açıklaması zaten doğru olan bir DDLS'te `--force-put` (içerik değişmez). Beklenen: `[FORCE-PUT]` → `[RETRY] … 412` (ya da doğrudan 200) → `[INFO] … inaktife düşürdü` → `[OK] … AKTİF sürümde readback DOĞRULANDI`, exit 0; ardından bağımsız olarak `adt_inactive_objects` listede obje yok.

## B44 — `adt_sql_query` ölçülmüş biçim sınırları docstring'de (Q274) · paket şablonu `ZCL_{PKG_NOZ}_*` + `bootstrap_package` `PKG_NOZ` (Q193②)

```
python tests/run_battery.py sorgu_basarisizligi_gorunur --kardes sablon_zorunlu_maddeler veri_yetki_guardlari transport_sifir_kaniti b0_secim --precommit
```

**(a) Q274 — belge çapaları (`sorgu_basarisizligi_gorunur` D1–D7)**
- D1–D7 `adt_sql_query.__doc__`'u **boşluk normalize ederek** okur: docstring satır sarar; ham metinde D1 yanlış paragraftaki özet kopyaya çapalanıyordu (ölçüldü: gövde mutasyonu D1'i de düşürüyordu).
- Kipler: `--mutasyon-q274-sinir` (sınır bölümü söküldü → D1–D5, D7 · **36/42**) · `--mutasyon-q274-govde` (çürük "sebep message/client_log'da" rehberi geri geldi → yalnız D6 · **41/42**). Taban **42/42**. Pinli `--modul` (`ab37296`) lanesi **14/42** (öncesi 14/35).
- ⭐ Docstring = MCP `tools/list` açıklaması. Gerçek SDK ile ölçüldü (2026-09-13): `FastMCP().tool()(Q.adt_sql_query)` + `list_tools()` → açıklamada 7/7 çapa. CI'da SDK yoksa fixture köprüsü yalnız `__doc__` okur; açıklama üretimini ölçmez.
- ⛔ Canlı yeniden ölçüm (yalnız SELECT, DEV): proje kökünün `.conn_adt`'i `CLAUDE_PROJECT_DIR` ile verilir. Worktree kökündeki `.conn_adt` **yer tutucudur** (2026-09-13 ölçüldü); kopyalama.
- ⛔ SAP'nin 400/500 sebep metni MCP aracında görünmez; araç yalnız `[ERROR] SQL query error: [kod] Failed to run query` satırını taşır. Gövde için `client.adt_client.run_query` çağrısının `SAPADTError.response_text` alanını oku.
- ⚠ Bir 500'den hemen sonraki 400 "Session Timed Out" olabilir (2/2 vaka). Biçim hükmü vermeden aynı sorguyu bir kez tekrarla. Tekrarlanamayan kayıt iddiaları docstring'de `TEKRARLANAMAYANLAR` başlığının altında durur; D7 onları kural listesine taşımayı kırmızı yapar.
- ⚠ **2026-10-03 (B64):** MCP açıklama bütçesi (CC 2.1.280+ 2.048 kr'de keser) yüzünden ayrıntı `playbook/adt-mcp.md` "`adt_sql_query` — ayrıntı" bölümüne taşındı. D1–D6 hâlâ docstring'de (kısa biçim); **D7 artık playbook bölümünü okur** + docstring'de o üç iddianın HİÇ geçmediğini ve playbook atfını ister. Mutasyon sayıları değişmedi (36/42 · 41/42).

**(b) Q193② — şablon + üretici birlikte (`sablon_zorunlu_maddeler` A4–A8 · M4–M7)**
- A6/A7 **gerçek** `bootstrap_package.main()`'i geçici ağaçta koşar (argparse; `--templates-root` ve `--source-root` mutlak) ve **gerçek** `check_package_naming.validate_package`'i boş `.clas.abap` dosyalarıyla çağırır. Taban **14 senaryo + 7 mutasyon**.
- M5/M6 bootstrap kaynağını BELLEKTE bozar (diske yazmaz; `__file__` gerçek yolda kalır, yoksa `utils` importu kopar). M4/M7 şablonu diske yazar ve kalıntı kontrolü basar.
- ⭐ Eski-kod karşıtlığı: `git show 4b05609:` ile eski şablon ve bootstrap alınır. Fixture modülü import edilir, `TMPL` globali kum kopyasına çevrilir, `senaryolar(lint, boot_src=<eski>)` koşulur. Beklenen:
  - eski şablon + eski bootstrap **9/14** (A4–A8 düşer)
  - yeni şablon + eski bootstrap **11/14** (A6–A8: yer tutucu harfiyen yazılır)
  - eski şablon + yeni bootstrap **11/14** (A4, A5, A7)
  - ⇒ şablon ve üretici **atomik** değişmeli.
- ⚠ Eski şablon A6'da da düşer: 2026-08-29 notu `{PKG_NOZ}` metnini taşıyordu ve bootstrap onu üretilen `.rules.md`'ye harfiyen yazıyordu (gizli kusur; not kapanınca gitti).
- 3. bağlam (salt-okur): tüketici projedeki her `classes/` paketinin adıyla bootstrap + gerçek validator koşulur. Sonuç: yeni biçimde 20 pakette tek red BAdI implementasyonu `ZCL_IM_*` (eskide de red); eski biçimde 43 gerçek `ZCL_<Z'siz>_*` sınıfı red.
- `scripts/bootstrap_package.py` `run_fixture_tests` HARİTA'sında YOK (2026-09-13) ⇒ yalnız bootstrap değişen bir PR bu korpusu otomatik seçmez; kardeşi elle ver.

## B49 — D7 üçüncü çift: `scripts/git-hooks/pre-commit` ↔ `claude/git-hooks/pre-commit.template` (Q245②; B3'ün devamı)

```
python tests/fixtures/d7_drift_imzasi/run.py        # 28/28 (~16 sn)
python tests/run_battery.py d7_drift_imzasi --kardes session_start_compact_dali ix_doctor_kablolama core_fiziksel_kopya precommit_kopya_surum_esligi b0_secim --precommit
```

- Çift listesi ve çift başına onarım metni TEK KAYNAKTA: `scripts/utils/drift_imzasi.py::D7_CIFTLERI` (+ `d7_ciftleri(proj, core)`). `session_start` ile `ix_doctor` literal liste TUTMAZ (V27). Yeni çift = yalnız bu tuple'a bir satır + G-bloğu benzeri vektörler.
- ⭐ SATIR SONU: pre-commit uzantısız ⇒ imzanın METİN dalı (CRLF→LF + strip). Ham bayt kıyası YAPILMAZ: Windows çalışma kopyası CRLF, blob/CI LF, bazı projelerin çalışma kopyası LF (ölçüldü 2026-09-13: şablon md5 ≠ kopya md5, imza EŞİT). V21 + `--mutasyon-hamsha` bunu çiviler.
- ⛔ ONARIM METNİ settings/shim'den KOPYALANMAZ (V24a/V24b + `--mutasyon-yanlis-onarim`): `team_setup.dosya_tamamla` pre-commit ÜRETMEZ · `init_project --force` tüm üretilen dosyaları ezer · pre-commit behavior-manifest yüzeyinde değil · `tpl.name` `git-hooks/` alt dizinini düşürür.
- ⛔ `hukum(..., "precommit")` tüm satırlara geri DÜŞMEZ: ix_doctor ES'i satırla söyler; satır yoksa `SATIR-YOK` (eski kodda V20 trivial-yeşil olmasın diye).
- Sandbox projesi varsayılan olarak şablonun BAYT-EŞ pre-commit kopyasını taşır (`proje(..., precommit=_SABLON)`); aksi hâlde A/B vektörlerine "pre-commit YOK" gürültüsü girer ve V14'ün sessizlik hükmü pre-commit'i kapsamaz.
- ⭐ Eski-kod karşıtlığı: `git archive <taban> scripts claude tests/fixtures/d7_drift_imzasi | tar -x -C <kum>` → yeni `run.py`'yi kuma kopyala → koş. Beklenen **18/28** (düşen V20·V21·V22·V23·V24a·V24b·V11·V25·V26·V27).
- 3. BAĞLAM (gerçek projeler, SALT-OKUR): `session_start.main()` ve `ix_doctor --layer 4` proje köküne YAZAR (oturum işaretçisi `.tmp`, origin önbelleği + core `git fetch`, hook koşumları) ⇒ başka projede tam giriş noktası koşulmaz. Yerine her kapı AYRI alt-süreçte `CLAUDE_PROJECT_DIR=<proje>` ile import edilip yalnız `_drift_kontrol()` / `_d7_drift()` çağrılır; tam giriş noktası kanıtı sandbox'taki V25/V26'dadır.
- ⚠ D7 ÇALIŞMA AĞACINI ölçer, `main`i değil: bir proje PR dalında checkout durumdaysa hizalanmış görünür. Merge durumu `gh api repos/<ORG>/<REPO>/contents/scripts/git-hooks/pre-commit?ref=main --jq .sha` ile ayrıca okunur (yerel `origin/main` fetch edilmemişse bayattır).

## B52 — `team_setup.hookspath_proje` pre-commit YOK uyarısı: D7 tek-kaynak onarım metni (Q303; B49'un kardeşi)

```
python tests/fixtures/team_setup_hook_kablolama/run.py                           # 14/14 (~8 sn)
python tests/fixtures/team_setup_hook_kablolama/run.py --mutasyon-force-onerisi  # 11/14 · düşer Q1·Q3·Q5
python tests/run_battery.py team_setup_hook_kablolama --kardes d7_drift_imzasi core_fiziksel_kopya shim_tazeleme overlay_materyalize_atomik worktree_yasam_dongusu init_project_iskelet precommit_kopya_surum_esligi session_start_compact_dali ix_doctor_kablolama --precommit
```

- Onarım metni `team_setup.py`'de literal DEĞİL: `_precommit_yok_onarimi()` → `utils.drift_imzasi.D7_CIFTLERI`. Metni değiştirmek = `_PRECOMMIT_YOK`'u değiştirmek. Üç kapı (`session_start` · `ix_doctor` · `team_setup`) birlikte değişir, Q3 bunu çiviler.
- ⛔ Onarım önerisi `init_project --force` OLAMAZ: `--force` üretilen her dosyayı ezer (kum ölçümü: proje-özel içerik 4/4 dosyada gitti). `init_project`'i `--force`'suz koşmak da tek dosyalık onarım değildir: eksik olan her dosyayı ve dizini varsayılanlarla üretir.
- ⭐ Taban (Q2) GÜNCEL `team_setup.py`'den türetilir (`_Q303_CAPA` → eski literal). Çapa bulunamazsa korpus GÜRÜLTÜLÜ durur (`TABAN URETILEMEDI`). Eski-kod karşıtlığı kumda yapılır: `git archive <taban> | tar -x -C <kum>`, yeni `run.py`'yi kopyala, `_q303_sok`'u "eski literal varsa kaynağı aynen döndür" diye KUMDA yamala. Beklenen **11/14** (Q1·Q3·Q5).
- ⭐ Q4 mesajı İZLER: projedeki `core/claude/git-hooks/pre-commit.template` (team_setup'ın kurduğu junction üzerinden) kopyalanır, kurulum yeniden koşulur → hooksPath set + uyarı yok. Mesajdaki bir yol çözülmüyorsa Q4 düşer.
- ⚠ `d7_drift_imzasi` V17 tüketici kümesi TAM eşitliktir: `utils.drift_imzasi`'nı import eden yeni her `scripts/` dosyası V17'yi düşürür. Yeni tüketici = kümeye beyanla ekle + V27 literal taramasına kat.
- ⚠ Satır sonu: bu dört dosyanın HEAD blob'u ve çalışma kopyası LF. Yalnız ham baytla ölç (`open(f,"rb").read().count(b"\r\n")`). Komut ikamesi içindeki `grep -c $'\r$'` bu turda yanlış sonuç verdi (dört dosyayı CRLF sandırdı).
- ⚠ Temizlik `_sil` ile (salt-okur `.git/objects` için chmod + onerror/onexc). `shutil.rmtree(ignore_errors=True)`'e geri dönülürse Q5'in commit'i koşum başına bir `%TEMP%\ix_e05_*` bırakır. Doğrulama: koşumdan önce ve sonra `ix_e05_*` sayısı eşit olmalı.

## B53 — MCP okuma/sorgu araçlarının dürüstlüğü: SAP gövdesi + kesin kırpma · TADIR parçalama · FM arama takma adı · where-used paket düğümü · kanonik worklist (Q304 + Q305 + Q306 + Q310; B45 · B50'nin komşusu)

```
python tests/fixtures/sorgu_araclari_durustlugu/run.py                  # 38 vektör, SAP gerektirmez, exit 0
python tests/fixtures/sorgu_araclari_durustlugu/run.py --taban eab0180  # eski üretim kodu (bellekte) → 11/38, exit 1 = karşıtlık VAR
python tests/run_battery.py sorgu_araclari_durustlugu --kardes sorgu_basarisizligi_gorunur fm_okuma_where_used aktivasyon_govde_hukmu b0_secim --precommit
```

- **Harness:** beş üretim modülü (`sap_adt_lib` · `sap_client` · `query` · `worklist_audit` · `where_used`) diskten okunur, kipin metin yaması uygulanır, `exec` edilir; repoya yazılmaz. Çapa TAM 1 kez geçmezse `[KURULAMADI]` exit 2 (KAÇTI değil). `--taban <ref>` beşini `git show <ref>:`'den yükler; taban fix'i zaten taşıyorsa `[DOGRULANAMADI]` exit 2.
- ⚠ `worklist_audit` ve `where_used` import anında (win32) `sys.stdout`/`stderr`'i aynı buffer üzerine yeniden sarar; ikinci sarma birincisini sahipsiz bırakır, GC buffer'ı kapatır ⇒ **çıktısız rc=1** (`I/O operation on closed file`). Fixture asıl akışları geri koyar ve modülün sarmalayıcısını `detach()` eder. Bu iki modülü import eden yeni harness aynısını yapmalı.
- ⛔ **`truncated` KESİNDİR, tahmin değil:** araç `row_limit+1` satır ister (`_sonda_limiti`), fazlası gelirse `true` + sonda atılır (`_sondayi_kes`). Tam `row_limit` satırlık sonuç kırpık SAYILMAZ (S4b · S8b; `--mutasyon-q304-kirpma-esik` eski `>=` tahminini geri koyar). `totalRows`'tan türetme YOK (S6: aggregate'de alttaki satır sayısı; `--mutasyon-q304-kirpma-tahmin`). Emülatör `rowNumber`'a UYMALI (canlı: limit N → N satır); uymayan sahte sunucu sondayı ölçemez.
- ⛔ **TADIR "kırpık" = yalnız SQL yanıtının `truncated`'ı.** TADIR'da satırı olmayan ad kırpık DEĞİLDİR ve bugün `tadir_deleted:false` alır (T5 eski kodda da yeşil = davranış değişmedi; Q adayı, bilerek dokunulmadı). T6 gerçek `adt_sql_query` yolundan geçer (stub yok).
- ⛔ Başarısız ya da kırpık parça YALNIZ kendi adlarını `null` yapar (T2: 25 ad, 1 parça 400 → 5 null, 20 ölçülü, `ok:false`, `count` YOK). `--mutasyon-q305-sessiz-parca` başarısız parçayı "soruldu" sayar.
- ⭐ **Q306① katman ayrımı:** sahte sıfır istemci süzgecindedir; eşleme MCP katmanında yapılır, `sap_client.search_objects` süzgeci DEĞİŞMEZ (U5 resolver · B45 R9a o katmanı ölçer). Sunucunun GERÇEK sıfırı (`FUGR` → 0) uyarı üretmez (U6). U2'deki `CDS` takma adı SENTETİKTİR (görünürlük dalını ölçmek için), bir SAP iddiası değildir.
- ⭐ **Q306② canlı ağaç biçimi** (V1): obje düğümleri (ENHO/XHB, CLAS/OC) + tipsiz kullanım satırı + zincirli `DEVC/K` ataları. Yalnız paket düğümü (V2/V6) canlıda hiç görülmedi — sentetik, fail-closed dalını ölçer.
- ⭐ **Q310 kablolama** X4'te nöbetçiyle ölçülür: kanonik `aktivasyon_worklist_ayristir` monkeypatch edilince İKİ yol da nöbetçi listeyi döndürmeli. Kopya ayrıştırıcı geri gelirse X4 düşer.
- Komşu çapalar (bu turda kusuru belgeledikleri için güncellendi, yön ölçüldü): `sorgu_basarisizligi_gorunur` D6 · `fm_okuma_where_used` W1 · I1. Eski kodda FAIL, yeni kodda PASS; ölçüm `git archive eab0180 | tar -x -C <kum>` + güncel fixture kopyası.
- Canlı teyit (salt-okur, proje kökü `.conn_adt`, maskeli): `COUNT(*)` ile satır sayısı N bilinen bir filtrede `adt_sql_query` `row_limit` N → `truncated:false` · N−1 → `true` · N+5 → `false` (2026-09-13: N=16). ⚠ Canlı MCP süreci yeniden başlatılmadan eski kodu koşar.
- HARİTA: `sap_adt_lib` (b0_secim P3 = 14) · `sap_client` · `query` · `worklist_audit` · `where_used.py` → `O:sorgu_araclari_durustlugu`; `sap_client` + `syntax_check.py` → `O:aktivasyon_govde_hukmu`. ⚠ `syntax_check.py` girdisi yalnız Q307'li ağaçta anlamlıdır (o korpus orada `syntax_check.py`'yi koşar).

## B54 — `--force-recreate` önerisi TEK objeye daraltılır: `populate_cds_views` `[ATLANDI]` satırı + toplu özet · `populate_tables` readback FARKLI dalı (Q315; B43'ün ve Q268 korpusunun komşusu)

```
python tests/fixtures/push_atlandi_ve_kaynak_izi/run.py   # 32 senaryo + 15 mutasyon, SAP gerektirmez, exit 0
python tests/fixtures/populate_tables_unit_kind/run.py    # 24 senaryo + 9 mutasyon, exit 0
python tests/run_battery.py push_atlandi_ve_kaynak_izi --kardes populate_tables_unit_kind cds_paket_kapsami ddic_aktivasyon_notu populate_ddic_fail_closed adt_uc_url_cozumu class_include_push --precommit
```

- ⛔ **`--force-recreate` global bayraktır**, kapsamı YALNIZ `--only` daraltır. Bu yüzden tek objeyi anan satır başı `[ATLANDI] <ad>` satırı da `--only <ad>` taşımak zorundadır. Satır tek objeye bağlı GÖRÜNÜR, bayrak koşumun tamamına uygulanır.
- ⭐ **Ölçüt çıplak dize değildir.** `_force_onerileri(cikti)`, `--force-recreate(?:\s+--only\s+(\S+))?` ile HER geçişi `(satır, --only değeri | None)` olarak döndürür. Vektör: değer `None` değil · virgül içermiyor · aynı satırda `DELETE` + `KULLANMA` var. `--fail-on-skip` eşleşmez (tam ad).
- Özet kuralı: **1 atlanan → gerçek ad · birden çok → `<ad>` yer tutucusu.** Virgüllü tam liste YASAK (M13 onu geri getirir, F5 ve F7 düşer). `<ad>` kabukta yönlendirme sözdizimidir ⇒ aynen yapıştırılırsa komut koşmaz (güvenli başarısızlık).
- Gürültü ve FP çapaları: **F1** atlanan yok → öneri yok · **F8** karışımda (1 yazıldı + 1 atlandı + 1 hatalı) yalnız atlanan B'nin adı geçer · **S17** tabloda içerik AYNI → öneri yok · **S18** readback ÖLÇÜLEMEDİ → öneri yok (fark kanıtlanmadan DELETE önerilmez; 3. bağlam).
- **3. bağlam F7:** koşum zaten `--only zmod001_ddl_a, ZMOD001_DDL_B` ile daraltılmış (küçük harf + boşluk, ayrıştırma strip+upper). İşlenmeyen C adı çıktıda hiç geçmez.
- Eski-kod karşıtlığı (koşum sonrası iki `_taban_` kopyasını SİL): `git show <taban>:scripts/populate_cds_views.py > scripts/_taban_populate_cds_views.py`, sonra fixture `run.py`'nin `PCV_PATH` satırı `_taban_populate_cds_views.py`'ye çevrilmiş kopyası `tests/fixtures/push_atlandi_ve_kaynak_izi/_taban_run.py` → **25/32** (düşen F2–F8). Tablo için aynı desen: `PT_PATH` → **23/24** (düşen S16). `<taban>` = Q315 merge'ünün ebeveyni (bu tur `18bbe78`). Pinli SHA sığ klonda yoktur ⇒ CI'da koşulmaz, elle.
- ⚠ **Çökme ≠ yakalandı:** F6 ilk yazımda `None` değerleri sıraladı, eski metin mutasyonunda `TypeError` verip M12'yi `KURULAMADI`'ya düşürdü. Değerler `str()` ile sıralanır. Yeni vektör eklerken eski metnin `None` ürettiğini varsay.
- ⚠ Mutasyon çapaları (M11–M15 · M8–M9) üretim kodundaki **tam satırlara** bağlıdır; metni değiştiren her tur `yama-tuttu` bloğunda `degisti` görmelidir. `YAMA TUTMADI` = sahte-yeşil riski.
- Satır sonu: çalışma kopyasında iki script ve iki fixture LF · `playbook/adt-cds.md` CRLF · `playbook/adt-tables-structures.md` LF; indeks blob'larının hepsi LF (`text=auto`). Yalnız ham baytla say ve üç yeri ayrı ölç: çalışma kopyası, `git show HEAD:<dosya>`, `git show :<dosya>`. Bu turda Edit aracı LF olan çalışma kopyasını tümüyle CRLF'e çevirdi. Tüm dosyada churn olup olmadığını `git diff --cached --numstat` gösterir.
- HARİTA (değişmedi): `scripts/populate_cds_views.py` → `O:cds_paket_kapsami`, `O:push_atlandi_ve_kaynak_izi` · `scripts/populate_tables.py` → `O:populate_tables_unit_kind`, `O:ddic_aktivasyon_notu`, `O:populate_ddic_fail_closed`.

## B55 — `push_object` sözdizimi ön-kontrolü ÖLÇÜLEMEDİ işareti: sonuç alanı + MCP üst seviye + CLI hüküm satırı (Q312; B51'in tüketici tarafı)

```
python tests/fixtures/push_onkontrol_olculemedi/run.py                  # 15 vektör, SAP gerektirmez, exit 0
python tests/fixtures/push_onkontrol_olculemedi/run.py --mutasyon       # 9 mutasyon kopya ağaçta, "MUTASYON OZETI: 9/9", exit 0
python tests/fixtures/push_onkontrol_olculemedi/run.py --taban 18bbe78  # Q312 öncesi üretim kodu → 8/15, exit 0 = karşıtlık VAR
python tests/run_battery.py push_onkontrol_olculemedi --kardes dogrulama_kosamadi aktivasyon_baseline_tazeligi yazma_hukmu_durustlugu push_atlandi_ve_kaynak_izi class_include_push adt_uc_url_cozumu aktivasyon_govde_hukmu mcp_sahte_sonuc_uclusu b0_secim --precommit
```

- **Harness:** gerçek `SAPClient.push_object` + `SAPClient.syntax_check` + lib `syntax_check_via_activation` koşar. `SAPADTClient` alt sınıfı yalnız `__init__`/CSRF/çerezi ve push'un yazma uçlarını sahteler (transport bilgisi · kilit · ETag · upload · unlock · `activate_object` SAYACI · aktif kaynak okuma). Sahte HTTP yalnız sözdizimi POST'una sabit (kod, gövde) döner. ② gerçek yoldan kurulur: HTTP 400 → lib `SAPADTError` → `SAPClient.syntax_check` `{'valid': False, 'error': …}`. ③ için örneğe istisna fırlatan `syntax_check` bağlanır. MCP bölümü `atom._get_client` + `atom.get_active_tier`'ı, CLI bölümü `push_object.SAPClient` + `sys.argv`'ı yamalar ve `finally` ile geri alır.
- ⛔ **Çapa tuzağı:** ölçülemedi satırı genel kelimeyle aranmaz. Ayırt edici dizgeler `on-kontrolu OLCULEMEDI` (sap_client) ve `PUSH SOZDIZIMI ON-KONTROLU OLCULEMEDI` (CLI; büyük harf, sap_client satırıyla karışmaz). K12/K15 CLI satırının hüküm satırından (`[OK] Push completed` / `[FAIL] PUSH FAILED`) SONRA geldiğini sırayla ölçer.
- `--taban 18bbe78` beklenen: düşenler **tam olarak** K1–K4 · K9 · K12 · K15. KONTROL satırı düşerse harness bozuktur, karşıtlık değildir. `URETIM` = `sap_client.py` + `atom.py` + `push_object.py`.
- ⛔ SİLİNMEZ: K5 · K6 · K10 · K14 (durdurma aynen) · K7 · K11 · K13 (temiz = işaretsiz) · K1/K9 aktivasyon sayacı (None'da ENGEL yok) · K8 (prog, BE-46 dışlaması ölçülemedi değildir).
- Batarya mutasyon satırı `AYIRDI(rc=0)` görünür (koşucu hepsi yakalanınca exit 0 döner); **`MUTASYON OZETI: 9/9`** satırını ayrıca oku (B50 uyarısı aynen).
- K1–K4 detayındaki `sc_q307_satiri` tanıdır, ölçüt değil: eski ve yeni kodda ① için VAR, ②/③ için YOK (Q307 satırı yalnız None dalında basılır).
- ⚠ MCP restart: `atom.py`/`sap_client.py` değişikliği çalışan MCP sürecine yalnız `/mcp` restart ile yansır; CLI `push_object.py` anında etkilenir.
- 🔴 Canlı teyit bu turda YOK (push yazma yoludur). Yapılacaksa kullanıcı onayı + adt-gateway ile, zaten aktif bir Z sınıfında içerik değiştirmeden `adt_push_source`: yanıtta `syntax_precheck` ya YOK (SAP kontrolü koştu) ya `olculemedi` + `syntax_precheck_notice` olmalı; `failed` gelirse kaynak gerçekten hatalıdır.
- HARİTA: `sap_client` · `push_object.py` · `atom` → `O:push_onkontrol_olculemedi` (b0_secim P3 `sap_adt_lib` pini etkilenmez).

## B56 — DDIC sözdizimi kontrolü `valid` üç değerli: `syntax_check.py::check_ddic_object` aktif sürüm doğrulanmadan `True` demez (Q313; B51'in DDIC kardeşi)

```
python tests/fixtures/aktivasyon_govde_hukmu/run.py                  # 111 vektör (K = Q313), SAP gerektirmez, exit 0
python tests/fixtures/aktivasyon_govde_hukmu/run.py --taban 18bbe78  # Q313 öncesi üretim kodu → 106/111, exit 0 = karşıtlık VAR
python tests/run_battery.py aktivasyon_govde_hukmu --kardes aktivasyon_sahte_ok mcp_sahte_sonuc_uclusu sorgu_basarisizligi_gorunur veri_yetki_guardlari --precommit
```

- K bölümü gerçek `check_ddic_object` (K1–K8) ve `syntax_check.main` (K9–K11) koşar. Sahte olanlar yalnız `requests.get` (fonksiyon çağrı anında `import requests` yapar, bu yüzden modül özniteliği yamalanır), `syntax_check.SAPADTClient` (`csrf_token` · `url` · `cookies` · `_get_headers`) ve CLI için `syntax_check.SAPClient`. Hepsi `finally` ile geri alınır.
- Gövdeler: `canli/ddic_dtel_aktif.xml` + `canli/ddic_tabl_aktif.xml` = 2026-09-13 DEV aktif gövdeleri, **MASKELİ** (ad `ZSD001_*`, paket `zsd001_pkg`, kullanıcı `SAP_USER`, sistem `SYS`, açıklama/etiket `Ornek`). Bölüm, kök `adtcore:version="active"` her gövdede TAM 1 kez geçmezse `[fixture-hatasi]` yazar ve durur.
- ⚠ **İnaktif gövde SENTETİKTİR:** canlıda inaktif DDIC yoktu (worklist 0). Aktif DTEL gövdesinde kök sürüm `inactive` (K3) ve `workingArea` (K4) yapılır. SAP'nin gerçek değeri DOĞRULANAMADI; K4 hükmün değere bağlı olmadığını ölçer.
- `--taban 18bbe78` beklenen: düşenler **tam olarak** K3 · K4 · K5 · K6 · K9. KONTROL satırlarından biri (K1 · K2 · K7 · K8 · K10 · K11) düşerse vektör ya da harness bozuktur, karşıtlık değildir.
- ⚠ Çapa tuzağı (B51 ile aynı): K9 ölçülemedi çıktısı *"does NOT mean the source has syntax errors"* cümlesini taşır. Ayırt edici dizgeler `[FAIL] SYNTAX CHECK FAILED` ve `[OK] Check passed`'tir.
- ⛔ SİLİNMEZ: K1 · K2 · K10 (aktif gövde True / rc 0) · K7 · K8 · K11 (404 ve HTTP≠200 BİLEREK False) · K4/M27.
- Mutasyon satırında `MUTASYON OZETI: 30/30` satırını oku (B50 uyarısı aynen geçerli).
- ⚠ Satır sonu: `.py` `eol=lf` (diskte LF). `.md` ve `.xml` `text=auto`, eol belirsiz ⇒ Windows checkout'unda `.md` diskte CRLF, blob LF. Bu turda "HEAD blob LF ↔ disk CRLF" yanlışlıkla araç dönüşümü sanıldı ve üç `.md` LF'e çevrildi; içerik değişmedi (`git hash-object` == index blob). Ölçüt: ham bayt + dokunulmamış kardeş `.md` + `git check-attr text eol`.
- Canlı teyit (SALT-OKUR, proje kökü `.conn_adt` → `set_explicit_working_dir(<proje kökü>)`, çıktı maskeli): `type_map`'in her ucu için aktif bir Z örnekte `check_ddic_object` → `valid:True` + kök `adtcore:version="active"` (2026-09-13: 9 takma ad / 5 uç, hepsi). Bekleyen inaktif sürümü olan bir DDIC bulunursa (`GET /sap/bc/adt/activation/inactiveobjects` içinde `DTEL`/`DOMA`/`TABL`/`TTYP`) parametresiz GET'in kök sürüm değeri kaydedilir. Bu, B56'nın iki DOĞRULANAMADI maddesini kapatır. LOCK/PUT/POST YOK.

## B57 — `init_project.uret` `[ATLA]` satırı: `--force` önerisi yok, koşum başına tek not (Q314; B52'nin kardeşi)

```
python tests/fixtures/init_project_iskelet/run.py                            # 30/30 (~5 sn)
python tests/fixtures/init_project_iskelet/run.py --mutasyon-force-onerisi   # 28/30 · düşer A2 · U5a
python tests/fixtures/init_project_iskelet/run.py --mutasyon-not-yok         # 28/30 · düşer A3 · U5b
python tests/run_battery.py init_project_iskelet --kardes gitignore_tam_satir precommit_kopya_surum_esligi team_setup_hook_kablolama d7_drift_imzasi --precommit
```

- Not metni `init_project.py`'de TEK sabittir (`ATLA_NOTU`), satır başına tekrarlanmaz. Metni değiştirmek = sabiti değiştirmek. `--force` argparse tanımı ve `PROJECT_BOOTSTRAP.md` tanımı bu kaydın dışındadır.
- ⛔ Ölçüt ANLAMSALDIR, literal değil (`force_onerileri`): öneri = `--force` geçen ve AYNI satırda `KULLANMA` taşımayan satır. Not `--force KULLANMA` uyarısını taşır, "çıktıda `--force` yok" diye bir ölçüt yazılırsa doğru fix KIRMIZI olur (Q303'teki literal vektör dersi). Not metni yeniden düzenlenirken `--force` ile `KULLANMA` aynı satırda kalmalı.
- ⭐ A1 çapası A2/A3'ün boş kümede geçmesini engeller (ikinci koşumda en az bir [ATLA]). A4 notun ilk koşumda basılmadığını ölçer (her koşumda basan fix gürültüdür).
- ⭐ A5 notu İZLER: `.claude/settings.json` taşınır, aynı argümanla yeniden koşulur → yalnız o dosya `[ OK ]`, md5 ilk üretimle eş, CLAUDE.md ve kuyruktaki proje-özel satırlar korunur. Eski ve yeni kodda yeşildir (davranış değil mesaj değişti).
- ⭐ Taban güncel kaynaktan çapayla türetilir (`ATLA_SATIRI_YENI` → 18bbe78'deki eski literal · `NOT_BASKISI` sökülür). Çapa tutmazsa exit 2 `YAMA TUTMADI`. Eski kod karşıtlığı: `git archive <taban> scripts claude tests/fixtures/init_project_iskelet | tar -x -C <kum>` → yeni `run.py`'yi kopyala → koş. Beklenen **26/30** (A2 · A3 · U5a · U5b).
- ⚠ Temizlik `_sil` ile. Kaynaktaki `scripts/utils` dizininin salt-okur özniteliği (attr `0x11`) `copytree` ile kuma taşınır; `rmtree(ignore_errors=True)`'e dönülürse her koşumda bir `%TEMP%\initproj_*` kalır. Doğrulama: koşumdan önce ve sonra `initproj_*` sayısı eşit olmalı. `onexc` Python 3.12+ ister, `_sil` sürüme göre `onerror`'a düşer.
- ⚠ Satır sonu: `init_project.py` ve `run.py` HEAD blob'u ve çalışma kopyası LF. Yalnız ham baytla ölç (`open(f,"rb").read().count(b"\r\n")`).

## B58 — `populate_cds_views --force-recreate` DELETE yanıtı: 2xx/404 → devam · başka kod → o obje HATA, POST yok · istisna → koşum DURUR (Q318; B54'ün ve Q268 korpusunun komşusu)

```
python tests/fixtures/push_atlandi_ve_kaynak_izi/run.py   # 43 senaryo + 20 mutasyon, SAP gerektirmez, exit 0
python tests/run_battery.py push_atlandi_ve_kaynak_izi --kardes populate_tables_unit_kind cds_paket_kapsami ddic_aktivasyon_notu populate_ddic_fail_closed adt_uc_url_cozumu class_include_push --precommit
```

- D bölümü (`senaryolar_delete`) `populate_cds_views.main`'i GERÇEK giriş noktasından koşar. Sahte olan yalnız `SAPADTClient` ve `td_spec_check`. `_SahteSession.delete` `plan["delete_durum"] = {AD: kod | "istisna"}` okur; varsayılan 200 olduğu için C/F senaryoları değişmez.
- ⛔ **Ölçüt çıktı metni değil ADIM listesidir.** `_adimlar(izler, ad)` bir objeye giden `DELETE`/`POST`/`PUT` dizisini verir (GET hariç; LOCK/UNLOCK izlenmez). "POST gönderilmedi" iddiası `== ["DELETE"]` ile ölçülür. `[FAIL]` basıp POST'u yine de gönderen bir fix D4/D5 ile düşer (M18).
- ⭐ **İki dal, iki davranış:** kabul dışı HTTP kodunda silinmediği BİLİNİR → o obje HATA, sonraki objeler işlenir (D8). İstisnada sonuç BİLİNMEZ → koşum durur (D9: B'ye GET dahil HİÇ istek yok + `[DUR]` satırı B'yi anar). İstisna dalını "kalan objelere devam et"e çeviren fix M20 ile düşer. Bu ayrım lider kararıdır; eski kod istisnada çöküp duruyordu, devam etmek yazma yolunu genişletirdi.
- Kabul kümesi iki yönden çapalı: **D3** 404 → devam (M16 "404'ü FAIL say" düşer) · **D4/D6/D8** 403/423 → HATA (M17 "yalnız 5xx FAIL" düşer).
- Gürültü çapaları: **D10** `--force-recreate` ama obje yok → DELETE gönderilmez · **D11** bayraksız mevcut obje → `[ATLANDI]`, DELETE gönderilmez. İkisi eski kodda da yeşildir.
- Eski-kod karşıtlığı (pinli SHA sığ klonda yok ⇒ CI'da değil, elle): `git archive d79cc5e scripts tests/fixtures/push_atlandi_ve_kaynak_izi | tar -x -C <kum>` → yeni `run.py`'yi kuma kopyala → koş. Beklenen **37/43**, düşenler **tam olarak** D4 · D5 · D6 · D7 · D8 · D9; M16–M20 `YAMA TUTMADI` (çapa yok, beklenen). KONTROL satırlarından biri (D1 · D2 · D3 · D10 · D11) düşerse harness bozuktur, karşıtlık değildir. Kum `onerror` chmod'lu `rmtree` ile silinir (`scripts/utils` salt-okur özniteliği taşınır).
- ⚠ Mutasyon çapaları üretim kodundaki tam satırlara bağlıdır: `return 200 <= kod < 300 or kod == 404` · `Obje SİLİNMEDİ — POST/PUT denenmedi.` + `return SONUC_HATA` · `raise SilmeSonucuBilinmiyor(name) from e` · `main` içindeki tek `            break`. Dosyaya yeni bir 12 boşluk girintili `break` eklenirse M20 yanlış satırı yamalar; `yama-tuttu` bloğu bunu göstermez (çapa sayısını elle ölç: her biri tam 1).
- ⚠ Sahte session'ın DELETE/POST yanıtları SENTETİKTİR. SAP'nin mevcut objede POST'a verdiği yanıt ve kilitli/tüketicili view'da DELETE'in döndürdüğü kod DOĞRULANAMADI (yazma yolu, canlı koşulmadı).
- Satır sonu: `populate_cds_views.py` ve `run.py` `eol=lf` (diskte LF) · `playbook/adt-cds.md` ve bu dosya `text=auto`, Windows checkout'unda CRLF. Ham baytla say.
- HARİTA (değişmedi): `scripts/populate_cds_views.py` → `O:cds_paket_kapsami`, `O:push_atlandi_ve_kaynak_izi`.

## B59 — Fixture `%TEMP%` kum artıkları: try/finally + salt-okur girdiyi silen `_sil` (Q319; B57'nin `_sil` dersinin sınıf genişlemesi)

```
python tests/run_fixture_tests.py        # hüküm değişmemeli; ayrıca %TEMP% girdi sayısı önce = sonra (aşağıdaki ölçüm)
```

- **İzole sızıntı ölçümü (kalıcı betik yok, prosedür budur):** her fixture'ı ayrı ve boş bir TMP kökünde koş. `env` = `os.environ` kopyası; `IX_*` ve `CLAUDE_PROJECT_DIR` çıkarılır; `TMP`=`TEMP`=`TMPDIR`=`%TEMP%\q319_olc\<n>`; `cwd` = repo kökü (`run_ozel` ile aynı). Koşumdan sonra o kökteki girdi sayısı = koşum başına sızıntı. Süitin koştuğu kip de ölçülür: `run_battery.kipleri_kesfet(kaynak)[0][:1]`. Global `%TEMP%` farkı ALINMAZ: paralel turlar aynı dizine yazar.
- ⛔ **Ölçüm kökünü silmeden önce reparse say** (`os.walk` followlinks=False + `os.lstat(p).st_file_attributes & FILE_ATTRIBUTE_REPARSE_POINT`). >0 ise önce her bağın hedefini `os.readlink` ile yaz ve hedefin dosya sayısı/boyutunu al. Bağı boşaltmadan `os.rmdir` ile kaldır, hedef önce = sonra doğrula, reparse 0 ölç, sonra sil. d7_drift_imzasi kumunda gerçek junction vardır (`proje/core` + `.claude/{agents,skills,commands}`). ⚠ Hedef kontrolünü heredoc'la yazma: `\\?\` öneki tek `\`'e iner ve karşılaştırma sahte "dışarıda" der (ölçüldü). Betiği dosyaya yaz.
- **Beklenen (2026-09-13):** 26 düzeltilmiş fixture'da taban ve ilk kip → 0 girdi (önce taban 52 · kip 11). HARİÇ üçlü hâlâ 1'er bırakır: `aktivasyon_govde_hukmu` · `sap_gate_skip_sozlesmesi` (`ix_b301_`) · `b0_secim` (çocuk süreç). Bunlar kusur değil, açık Q adayıdır.
- **Negatif test (mutasyon):** fixture dizininde kardeş kopya `_q319mut_run.py` üret. İlk satır `def _sil(d: Path) -> None:` sonrasına `    return None` ekle; kopyayı izole kökte koş → **>0** beklenir (ölçüldü 26/26, 1…27). Kopya `finally` ile silinir; asıl `run.py`'ye dokunulmaz. ⚠ Kopya fixtures dizininde durduğu için bu koşum sırasında süit/batarya koşturma. Bilgi amaçlı ikinci kip `_sil` → `shutil.rmtree(d, ignore_errors=True); return None`: 12 fixture'da hâlâ >0 (changelog_amend · changelog_gate · worktree_blocklist · adt_uc_url_cozumu · conn_adt_proje_koku · core_fiziksel_kopya · seed_memory_hub_indeks · mcp_profil_aktivasyon_offline · validator_kapsam_paydasi · git_sorgu_sessiz_bos · d7_drift_imzasi · sir_gate). `chmod` dalını "gereksiz" diye sadeleştiren fix bu 12'yi geri açar.
- **Hüküm imzası (önce/sonra):** rc + `[OK|PASS|FAIL|YAKALANDI|KACTI|KURULAMADI|ATLA]` sayaçları + son 8 satırdaki `N/M` + `PASS —` / `TOPLAM:` / `MUTASYON OZETI` / `SONUC:` satırları. Kum adları (rastgele sonek) imzaya girmez. Önce kaydı DÜZENLEMEDEN ÖNCE alınır. Q319: 35/35 AYNI.
- **Junction güvenliği (ölçüldü, iddia değil):** `_sil` her `run.py`'den AST ile çıkarılır; modül kodu koşulmaz. `os` yerine `chmod` yollarını kaydeden vekil verilir. Hedef dizin silinen kumun DIŞINDA durur ve salt-okur dosya/alt dizin taşır; ölçüt (dosya sayısı, bayt, RO sayısı, dizin attr) önce = sonra. Python 3.11.9 sonuçları, 26/26:
  - S1 `kum/a/bag → hedef` + kumda RO dosya, `_sil(kum)`: hedef AYNI, kum silindi, chmod bağ içi 0.
  - S3 bağın kendisi `attrib +R /L` (hedef RO değil, harness doğrular), `_sil(kum)`: hedef AYNI, kum silindi, onerror chmod 1 kez bağın kendi yolunda.
  - S2 `_sil(bag)` doğrudan: hedef AYNI ama **bağ kalır** (rmtree link'i reddeder, onerror yalnız bağa chmod). Güvenli ama sızar: `_sil`'i bir junction'a doğrudan çağırma.
  - POZİTİF KONTROL: `os.walk(followlinks=True)` ile silen temizlik S1/S3'te hedefi 5 → 0 götürür, yakalandı 2/2. Bu satır düşerse harness kördür.
  - Python 3.12+'da `_sil` `onexc`'e geçer; junction ölçümü o sürümde tekrarlanmalı (DOĞRULANAMADI: 3.12+ bu makinede ölçülmedi).
- ⭐ **Yeni fixture kum açıyorsa:** aynı `_sil` gövdesini kopyala (26 dosyada docstring hariç AST tek varyant). Yerleşim: fonksiyon-yerel kum → `main` sarmalayıcı `try/finally`; modül seviyesi kum → `atexit.register`; çocuk süreç kumları → çağıranın `finally`'si. `rmtree(ignore_errors=True)` Windows'ta git nesnelerini ve `copytree` ile gelen salt-okur dizinleri sessizce bırakır.
- ⚠ Toplu yama betiği tuzağı: önce `_sil` gövdesini ekleyip sonra `rmtree(d, ignore_errors=True)` satırını değiştirmeye kalkarsan çapa 2 kez eşleşir, çünkü `_sil`'in fallback satırı aynı dizeyi taşır. Değiştirmeyi eklemeden ÖNCE yap ya da çapaya önceki satırı kat.
- ⚠ Satır sonu: 26 `run.py` `eol=lf`, diskte LF; ham baytla ölç. Bu iki `.md` `text=auto`, diskte CRLF.

## B60 — Reviewer haritası FUGR/FM ekseni: `fugr` → `None` kayıtlı istisna, `func` push'u fail-closed (Q308; `reviewer_tip_kapsam` F1–F5)

```
python tests/fixtures/reviewer_tip_kapsam/run.py                              # 15/15, SAP gerektirmez (~5 sn)
python tests/fixtures/reviewer_tip_kapsam/run.py --mutasyon-fugr-class-push   # 14/15 · düşer F1
python tests/fixtures/reviewer_tip_kapsam/run.py --mutasyon-func-anahtar      # 14/15 · düşer F2
python tests/fixtures/reviewer_tip_kapsam/run.py --mutasyon-func-url          # 14/15 · düşer F3
python tests/run_battery.py reviewer_tip_kapsam --kardes adt_uc_url_cozumu mcp_profil_aktivasyon_offline reviewer_skip_sozlesmesi mcp_sahte_sonuc_uclusu --precommit
```

- ⚠ **Taban (Q308 öncesi kod) zaten YEŞİLDİR.** Q308 davranış değiştirmedi, ölçülmüş bir kararı pinledi. Karşıtlık **mutasyondan** gelir; mutasyonlar bellekte uygulanır, dosyaya yazılmaz. F1/F2 haritayı AST ile **okuduktan sonra** mutasyona uğratır (diskten yeniden okuyan vektör mutasyonu göremez). F3 mutasyonu `object_types.OBJECT_TYPES['function']['url_path']`'i doldurur.
- F3: `SAPClient.push_object` `object.__new__` ile kurulur. `adt_client` her erişimi kaydeden sahte istemcidir, ilk çağrıda `_Dur` atar. Beklenen: `func`/`function` → `ValueError` + **0 çağrı** (`get_object_url` `try`'dan önce, `sap_client.py:767`).
- ⛔ SİLİNMEZ: **F4** kontrol grubu. Aynı sahte istemciyle `fugr` push'u `get_transport_info` çağrısına ulaşmalı. Silinirse F3'ün "0 çağrı" hükmü, istemcisi hiç çağrılamayan bir harness'ta da yeşil kalır. **F5** `fugr` kaynak ucu = `/functions/groups/<fg>/source/main` (`fmodules` değil). İstisnanın gerekçesi budur: `fugr` push'u FM gövdesini yazmaz.
- Bir gün `fugr` bir göreve bağlanırsa F1 KIRMIZI olur. Bu doğru davranıştır: önce Q308 ölçümü tekrarlanır (aşağıda), sonra F1 ve `adt-mcp.md` istisna satırı birlikte güncellenir.
- **Uygunluk ölçümünü tekrarlama (SAP'siz, yalnız okuma):** proje `<source_root>/**/functions/*.abap` FM'leri + aynı paketlerden `classes/*.clas.abap` ve `programs/*.prog.abap` kontrol grubu. Her dosya için `CLAUDE_PROJECT_DIR=<proje> python scripts/validators/run_review.py --task class_push --artifact <dosya> --json`. Atom'un temp adıyla da koş (`<ad>.fugr.txt`). 2026-09-13 sonucu: 10 FM/FUGR → BLOCKER 0, 10/10 WARNING (`check_abaplint` `measured=false`), `check_released_objects` 3/10. Diğer dört validator'ın tetikleyici deseni (METHODS · AMDP · DOCU runner · API marker) 10/10 dosyada 0 kez geçti. Çıktıdaki "(1 .clas/.intf.abap tarandı)" bir **birim etiketidir**, kuralın uygulandığını göstermez.
- Geçici dizin: F3 kaynağını `TemporaryDirectory(prefix="q308_")` altına yazar ve `finally` ile siler. Doğrulama: koşumdan önce ve sonra `%TEMP%\q308_*` sayısı eşit (2026-09-13: 0 → 0).
- ⚠ Satır sonu: `run.py` ve `_reviewer.py` LF. Bu dosya ve playbook `.md`'leri diskte CRLF. Ham baytla ölç.

## B61 — Sözdizimi CLI'si ölçülemediyi `has syntax errors` diye basmaz: `olculemedi_sebebi` + DDIC HTTP≠200/404 ve istisna `valid:None` (Q317; B51 + B56'nın CLI tarafı)

```
python tests/fixtures/aktivasyon_govde_hukmu/run.py                  # 117 vektör, SAP gerektirmez, exit 0
python tests/fixtures/aktivasyon_govde_hukmu/run.py --mutasyon       # "MUTASYON OZETI: 37/37", exit 0
python tests/fixtures/aktivasyon_govde_hukmu/run.py --taban cb777ae  # Q317 öncesi üretim kodu → 111/117, exit 0 = karşıtlık VAR
python tests/run_battery.py aktivasyon_govde_hukmu --kardes push_onkontrol_olculemedi sorgu_basarisizligi_gorunur veri_yetki_guardlari aktivasyon_sahte_ok mcp_sahte_sonuc_uclusu --precommit
```

- **Harness:** J25 GERÇEK yoldan kurulur. Sahte sunucu HTTP 400 döner, lib `SAPADTError` fırlatır, `SAPClient.syntax_check` bunu yutup `{'valid': False, 'error': …}` döndürür. Vektör önce sözlüğün biçimini doğrular (errors YOK, `error` VAR), sonra aynı örneği CLI'ye verir. J27 SENTETİKTİR (bugün hiçbir üretim yolu hem `errors` hem `error` döndürmüyor): sınırı çivilemek için vardır, gerçek hata kaydı olduğunda `error` metni yüzünden UNVERIFIED'a düşülmez. K12/K14'te `requests.get` `ConnectionError` fırlatır; K bölümünün `finally`'si onu geri alır.
- `--taban cb777ae` beklenen: düşenler **tam olarak** J25 · K8 · K9 · K12 · K13 · K14. K9 eski kodda yalnız başlık yüzünden düşer (`SAP did not run the check`). KONTROL satırlarından biri (J24 · J26 · J27 · K7 · K10 · K11) düşerse vektör ya da harness bozuktur, karşıtlık değildir.
- ⚠ Çapa tuzağı (B51/B56 ile aynı): UNVERIFIED çıktısı *"does NOT mean the source has syntax errors"* cümlesini taşır. Ayırt edici dizgeler `[FAIL] SYNTAX CHECK FAILED` ve `NOT MEASURED`'dir. K11 404'ün başlığını **tam satırla** çapalar: `[FAIL] SYNTAX CHECK FAILED - <ad> has syntax errors`.
- ⛔ SİLİNMEZ: J24 · J26 · J27 · K11 (errors DOLU False `[FAIL]` kalır; M29/M30'un tek ayırt edicileri) · K7 + M28 (404 False) · K9'daki `SAP did not run` yokluğu (M35). K8'in çapası Q317 ile BİLEREK çevrildi (False → None `ddic_http_500`); geri çevirmek M32'yi kaçırır.
- Mutasyon satırında **`MUTASYON OZETI: 37/37`** satırını ayrıca oku (B50 uyarısı aynen geçerli: koşucu hepsi yakalanınca exit 0, batarya `AYIRDI(rc=0)` gösterir).
- ⚠ MCP yayılımı yok: `syntax_check.py` yalnız CLI'dir, MCP süreci onu import etmez. `sap_client.py` bu turda değişmedi.
- Canlı teyit (SALT-OKUR, proje kökü `.conn_adt` → `set_explicit_working_dir(<proje kökü>)`, çıktı maskeli): `GET /sap/bc/adt/activation/inactiveobjects` içinde `DTEL`/`DOMA`/`TABL`/`TTYP` girdisi olan bir obje varsa parametresiz GET ile `?version=active` ve `?version=inactive` GET'lerinin kök `adtcore:version` değerleri kaydedilir (3 GET). Parametresiz GET aktif gövde döndürürse `check_ddic_object` bekleyen değişikliği ölçmeden `True` der; bu durum ayrı bir Q adayıdır. 2026-09-13 (VPN sonrası, 2 GET): kanonik Accept `application/vnd.sap.adt.inactivectsobjects.v1+xml` → kök `ioc:inactiveObjects`, `aktivasyon_worklist_ayristir` → `CLAS/OC` 2 · `CLAS/OM` 2 · DDIC **0** ⇒ ÖLÇÜLEMEDİ, canlı vaka yok (vaka ÜRETİLMEZ). ⚠ Accept'i yalnız `application/xml` verirsen aynı uç `adtcore:objectReferences` döner (OM girdileri yok); `ioc` ayrıştırıcısı 0 bulur ve sahte "liste boş" hükmü çıkar — sondada lib'in Accept'ini kullan. LOCK/PUT/POST YOK.

## B62 — Issue #274–#278 (Q335–Q339): MCP import denetimi · ix_doctor K3 `repo_mode` · K1 1e PowerShell politikası · session_start gerilik sayısı

```
python tests/fixtures/mcp_import_denetimi/run.py            # 21/21 (~15 sn; ağ/SAP yok)
python tests/fixtures/ix_doctor_repo_mode/run.py            # 10/10
python tests/fixtures/ix_doctor_ps_politika/run.py          # 13/13 (Windows'ta C3 gerçek kayıt defteri)
python tests/fixtures/session_start_origin_geriligi/run.py  # 8/8
python tests/run_battery.py mcp_import_denetimi --kardes ix_doctor_repo_mode ix_doctor_ps_politika session_start_origin_geriligi team_setup_hook_kablolama ix_doctor_kablolama session_start_compact_dali d7_drift_imzasi core_fiziksel_kopya adtget_yokluk_kaniti b0_secim --precommit
```

- **Eski-kod karşıtlığı (tek seferlik, git'e bağlı DEĞİL):** eski dosyaları bir dizine çıkar (`git show <sha>:scripts/team_setup.py` vb.) ve ver: `mcp_import_denetimi --kaynak-dizini <DIR>` (team_setup.py · ix_doctor.py · requirements.txt) · `ix_doctor_repo_mode --kaynak <ix_doctor.py>` · `ix_doctor_ps_politika --kaynak <ix_doctor.py>` · `session_start_origin_geriligi --kaynak <session_start.py>`. `ab68ba9` ile ölçülen: 15/21 · 5/10 · 0/13 · 5/8. ⚠ `mcp_import_denetimi` tabanında M8 Issue senaryosunu ÜRETMEZ (eski smoke PYTHONPATH'i EZİP yardımcıyı çağırmaz ⇒ makinedeki gerçek `mcp` import edilir); M6/M7/M11 5b2 satırı olmadığı için, M12 eski smoke `.mcp.json`'u okumadığı için düşer. Issue'nun gerçek kanıtı en alttaki venv reçetesidir.
- ⛔ **`ix_doctor_repo_mode` R4·R5·R6·R7·R9 eski kodda da GEÇMELİ** — bu, ⚠GEVŞETME'nin (Q336) yalnız `local`/`none`'a sınırlı olduğunun kanıtıdır. Eski kodda bunlardan biri düşüyorsa gevşetme sınırı kaymıştır.
- ⭐ **Hedef GERÇEK `__file__` ile koşulur, repo ağacına bayt yazılmaz:** `mcp_import_denetimi/_kosucu.py` ve `ix_doctor_repo_mode/_senaryo.py` kaynak METNİNİ (gerçek/mutant/taban) `compile(metin, <gerçek yol>)` ile exec eder ⇒ `CORE_ROOT = parents[1]` doğru çözülür. Mutantı `scripts/` altına kardeş dosya olarak YAZMA.
- ⭐ **Sahte `mcp` paketi + GERÇEK zincir:** CI mcp kurmaz. Korpus `mcp` v1 (asgari FastMCP) / v2 (gerçek 2.2.0 shim mesaj kalıbı + `[SAHTE-V2]` çapası) paketlerini yardımcının **YALNIZ-TEST `ek_yol`** parametresiyle "kurulu paket" yerine koyar (`.mcp.json` PYTHONPATH'inin ARKASINA); CLI vektörlerinde `_kosucu.py` bunu `_IX_TEST_EK_YOL`'dan sarar (üretim kodu bu adı okumaz). `mcp_servers.sap_adt.server → _app.py` GERÇEKTİR (sandbox proje `core` bağı → depo).
- ⛔ **Denetim ortamı = `.mcp.json` ortamı — kullanıcı PYTHONPATH'i EZİLİR.** CLI vektörlerinde kullanıcı PYTHONPATH'ine BİLEREK ters sürüm konur; `--mutasyon-one-ekle` (ilk sürümün reddedilen "öne ekle, kullanıcı yolunu koru" davranışı) M4a·M4b·M4c·M6·M7·M8·M9'u düşürür (ölçüldü). Yeni vektörde "kullanıcı yolu" ile "kurulu paket"i aynı sürüm YAPMA — ezme ölçülmemiş olur.
- ⛔ **Şablona düşüş YALNIZ `.mcp.json` HİÇ YOKKEN (bug-gate-2 M1).** Dosya var ama bozuksa (geçersiz JSON · `sap-adt` yok · `env` nesne değil) ⇒ ÖLÇÜLEMEDİ; M4f/M4g/M4h "kurulu" mcp'yi **v1** yapar ⇒ şablona düşülseydi `import-ok` dönerdi (ayırt edici). `--mutasyon-bozuk-sablona` (ilk sürüm) M4f·M4g·M4h'yi düşürür. `env` anahtarı YOKSA `{}` = kullanıcı ortamı (M4i; `--mutasyon-envsiz-sablona` düşürür).
- ⛔ **Çare metni son satırdan (bug-gate-2 L1):** `No module named 'mcp_servers…'` ⇒ `.mcp.json`/`core` bağı çaresi, pip DEĞİL; `mcp` hatası ⇒ pip. M11 (ix_doctor, `core` bağı yok) + M12 (team_setup, `.mcp.json` PYTHONPATH olmayan dizin) + M6/M8 (pip dalı); `--mutasyon-tek-care` M11·M12'yi düşürür.
- ⚠ **`ix_doctor_ps_politika` yamaları `finally`'de GERİ ALINIR.** İlk yazımda W1'in `_kayit_oku` yaması geri alınmıyordu; C3 ("gerçek kayıt defteri") sahte okuyucuyu ölçtü ve YEŞİL geçti. C3 artık `reg query` kontrol grubuyla kıyaslar (GPO varsa kıyası atlar). Yeni vektör eklerken modül globaline yama yapıyorsan geri al.
- ⚠ **`session_start_origin_geriligi` sandbox'ı BAĞ ister:** `core` + `.claude/{agents,skills,commands}` junction/symlink değilse `_junction_kontrol` ⛔ dalına düşer ve `_origin_kontrol` HİÇ çağrılmaz (S2/S5 "0" döner — kurulum hatası, kusur değil). Silme bağ-ÖNCE (`os.rmdir`/`unlink`), hedef = temp klon.
- Gerçek mcp 2.x ile elle 3. bağlam (ağ + pip ister, süite girmez): `python -m venv <v> && <v>/python -m pip install "mcp>=2" requests python-dotenv` → `CLAUDE_PROJECT_DIR=<bos-dizin> <v>/python scripts/ix_doctor.py --layer 5` → `[FAIL] MCP server IMPORT EDİLEMİYOR — exit 1: ModuleNotFoundError: … or pin 'mcp<2' …`; ardından `<v>/python -m pip install -r mcp_servers/sap_adt/requirements.txt` (`--upgrade`'siz) → `mcp 1.x`'e iner.

## B63 — `populate_message_class --delete`: MSAG'dan tek tek mesaj silme (korumalar + önce/sonra kapısı; B25'in komşusu)

```
python tests/fixtures/msag_mesaj_silme/run.py          # 32 senaryo + 16 mutasyon (SAP'siz, ~1 sn)
python tests/fixtures/msgtext_uzunluk_guard/run.py     # 13 senaryo + 6 mutasyon (aynı dosya, CSV kipi)
python tests/fixtures/transport_gorev_istek_cevrimi/run.py   # 23/23 — E1 envanteri bu dosyayı da sayar
python tests/run_battery.py msag_mesaj_silme --kardes msgtext_uzunluk_guard --precommit
```

- ⭐ **Sahte ADT sunucusu SAP'nin ÖLÇÜLMÜŞ davranışını taklit eder:** gövdede olmayan mesaja
  dokunmaz, yalnız `deletedmessages`'ı siler (boş `msgno` → `000`). Üç BOZUK kip (`noop` = eski
  tam-PUT: 200 ama silmez · `fazla` · `degistir`) kapının yakaladığını çiviller. ⛔ `noop` vektörü
  (S9) SİLİNMEZ: "PUT 200 == silindi" varsayan her yazım orada rc 0 verir.
- ⭐ **Korumaların HER BİRİ iki şeyle ölçülür:** rc 2 **ve** sahte sunucuya SIFIR yazma çağrısı
  (LOCK/PUT). Yalnız rc'ye bakan senaryo, yazmadan sonra hata veren bir kodu da geçirirdi.
- ⭐ **Savunma derinliği = ayrı vektör:** biçim koruması iki katmanda (ayrıştırıcı + planlayıcı)
  durur; ikisi aynı girdiyi yakaladığı için ilk yazımda planlayıcı mutasyonu (M2) **KAÇTI**. U2b
  (canlıda boş anahtar varken planlayıcının kendi koruması) bu yüzden eklendi — silinmez.
  Aynı gerekçeyle gövde öz-denetimi (`silme_govdesi_dogrula`) U5'te **tek başına** ölçülür (M13);
  önceden yalnız M7–M9 üzerinden dolaylı ölçülüyordu.
- ⭐ **TOCTOU (S20, M12/M14):** sahte sunucu LOCK anında `002`'nin metnini değiştirir → rc 2,
  **sıfır PUT**, 1 UNLOCK, yeni metin korunur. Koruma yokken (bug-gate ölçümü) rc 0 + `002` ESKİ
  metne dönüyordu. ⚠ **GET sırası:** 1 = ÖNCE · 2 = kilit altında yeniden okuma · 3 = SONRA —
  `get_hata`/`get_istisna` bu numaralarla verilir (S19 = `{3}`, S21 = `{2}`).
- **İstisna sınıfı (S22–S24, M15):** PUT gönderildikten SONRAKİ ağ istisnası → rc 3 + KAPSAM
  (silme gerçekleşmiş olabilir); PUT'tan ÖNCEKİ (LOCK) istisna → rc 1. Ayırt edici
  `iz['put_gonderildi']`dir. Sahte sunucu PUT istisnasında silmeyi UYGULAR (en kötü hâl).
- **TAB/LF/CR (S25, M16):** çok satırlı canlı metinle silme rc 0 olmalı; kaçış yoksa öz-denetim
  yanıltıcı "öznitelik-farkı" ile rc 2 verir.
- **Mutasyon çapaları TAM BİR KEZ eşleşmeli** (CORE-07): koşucu `count != 1` → `DOGRULANAMADI`
  + exit 2. Kaynağa dokunan her değişiklikte çapayı yeniden ölç.
- ⚠ **E1 tuzağı (`transport_gorev_istek_cevrimi`):** envanter, ham `_action=LOCK` atıp görev
  numarasını OKUMAYAN dosyaları sayar; ölçüt dosyada `CORR` + `NR` bitişik dizesinin geçmesidir.
  `populate_message_class.py`'ye bu dize (yorumda bile) yazılırsa dosya kümeden düşer, E1 kırılır.
- **Gerçek veriyle kontrol grubu (tüketici projede, çekirdeğe GİRMEZ):** canlı sınıf GET'ini
  (`sinif_xml_ayristir`) ve canlıda çalışmış gönderilmiş gövdeyi al; `silme_planla` +
  `silme_govdesi` ile aynı silme kümesinin gövdesini üret → **bayt-aynı** olmalı (2026-09-24:
  16'lı silmede bayt-aynı; 1'li silmede fark yalnız gövdeye eklenen DEĞİŞMEMİŞ kalan mesajlardı).
- **DOĞRULANAMADI (bu reçetede):** canlı SAP yazması — korpus SAP'siz koşar; canlı kanıt
  `infra-changelog` kaydındaki tek-seferlik ölçümdür. Başka sürüm/profil ölçülmedi.

## B64 — ADT freestyle 255-satır sınırı (`sql_satirlarini_kir`) + MCP açıklama bütçesi (<2.000 kr)

```
python tests/run_battery.py sql_satir_kirma --kardes sorgu_basarisizligi_gorunur transport_sifir_kaniti b0_secim --precommit
```

- `sql_satir_kirma` **19/19**; sekiz kip, her birinin düşmesi BEKLENEN küme `_BEKLENEN_DUSEN`'de
  pinli ve EŞİTLİKLE kıyaslanır (CORE-07): `--mutasyon-kimlik` (14 vektör) ·
  `--mutasyon-onek-ilk-atom` (K12) · `--mutasyon-onek-uzunluk` (K13) ·
  `--mutasyon-literal-kor` (K4/K5/K6/R2/T2) · `--mutasyon-govde-kirp` (R3) · `--mutasyon-kardes`
  (S1) · `--mutasyon-yildiz-onek` (K10/K12/K13 — yardımcı üç çağrı noktasının hepsini besler) ·
  `--mutasyon-yorum-satiri` (K11). Çıkış: 1 = beklenen
  kümeyle düştü · 2 = SAPMA (batarya bunu KURULAMADI/FAIL gösterir — `[SAPMA]` satırını oku) ·
  3 = çapa tam 1 kez eşleşmedi ya da mutant DERLENMEDİ. Mutantlar kaynak METNİNİN gerçek
  `__file__` ile exec edilmesidir.
- ⭐ **K10 sütun-1 `*`:** freestyle satır başındaki `*`'ı tam-satır yorumu sayar (bug-gate canlı:
  `COUNT(` ⏎ `* )` → 400 "INTO is invalid here"). K3'ün token eşitliği bu kusuru GÖREMEZ (boşluk
  öneki token değiştirmez) — K10 ayrı vektördür, silinmez.
- ⭐ **S1 sınıf vektörü** `scripts/` altında freestyle URL'ini KOD olarak taşıyıp POST eden her
  fonksiyonu AST ile bulur (bugün 4) ve hepsinin `sql_satirlarini_kir` çağırmasını ister. GET ile
  `sqlQuery` URL parametresi kullanan `get_table_contents` ayrı mekanizmadır, taranmaz. `attic/`
  taranmaz (fosil).
- ⭐ **R3 gerçek gövde biçimi:** 255 vakasının SAP 400 gövdesi 563 bayt; `[:500]` XML'i bozar ve
  `sap_client.sap_hata_govdesi` sebep yerine ham XML başını döndürür. Vektör sahte gövdeyle SAP'siz
  koşar.
- **MCP açıklama uzunluğu** kalıcı test DEĞİLDİR (ADR 0019; kalıcılaştırma kararı kullanıcıda).
  Elle ölçüm: `server._register_all()` + `mcp._tool_manager.list_tools()` → `len(t.description)`
  (ham `__doc__`, girinti dahil; `ast.get_docstring` girintiyi silip ~%5 düşük ölçer).
  `CLAUDE_PROJECT_DIR` geçerli `sap_profile`'lı bir projeyi göstermeli — yoksa fail-closed yalnız
  `ping` görünür (ölçüm 1 tool der, sessizce).
- ⛔ **Canlı ölçüm (yalnız T000 SELECT):** worktree `.conn_adt`'i DEV_CORE yer tutucusudur.
  Proje kökünün `.conn_adt`'i `CLAUDE_PROJECT_DIR` ile verilir, `sap_adt_lib.SAPADTClient()`
  doğrudan kurulur (`SAPClient()` proje köküne scratch dizini açar), cwd = scratch. Kontrol
  grubu: aynı sorgu reflow KAPALI (`L.sql_satirlarini_kir = lambda s, *a, **k: s`) → 400
  `"O" is invalid here` · AÇIK → 200 · elle iki satır → 200 · 252 kr / 13 `OR` tek satır → 200.
- **DOĞRULANAMADI:** çok baytlı karakterde sınırın bayt mı karakter mi olduğu; eski
  `E070×E071` JOIN / uzun `IN` 400 vakalarının bu sınırdan doğup doğmadığı (yalnız T000 serbestti).

## B65 — `check_id_uniqueness` (CORE-08, HARD): kimlik TANIMI tekilliği (K2, 2026-10-03)
- `python tests/run_battery.py id_tekilligi --kardes b0_secim run_all_ozet_kipi parca_tamlik core_index_kapsam --precommit`
  → taban **19/19** + 9 kipin hepsi BEKLENEN kümeyle düşer. Kipler ve pinli küme (`_BEKLENEN_DUSEN`, CORE-07 eşitlik):
  `capraz-dosya` {P3} · `alt-etiket` {P1, N2, X1} · `harf-eki` {P1, N4, X1} · `fence` {N3, N3b} ·
  `olculemedi-yok` {S1, S2, S3} · `kalin` {N1, P4, X1} · `tilde-fence` {N3b} · `backtick` {P4b} ·
  `pattern-harf` {P5b}. Çıkış: 0 taban · 1 beklenen düşüş · 2 SAPMA · 3 DOĞRULANAMADI.
  Son üç kip + N3b/P4b/P5b düzeltme turunda (2026-10-03, bug-gate Ö1) eklendi: `~~~` fence, ilk hücrede backtick
  soyma ve `PATTERN` harf eki docstring'de iddia ediliyordu ama 16 vektörün hiçbiri ölçmüyordu (üç mutant da 16/16 yaşadı).
- **Aileler (yalnız TANIM; atıf sayılmaz):** reçete başlığı `#… B<n>[a-z]` · `playbook/checklists/*.md` tablo
  ilk hücresi `<ÖNEK>-<n>[a-z]` (**dosyalar arası** tekillik; `**X**` = `X`) · `lessons-learned.md` `PATTERN #<n>` ·
  `governance/decisions/NNNN-*.md`. Kod bloğu içi atlanır. Çıktının KAPSAM BEYANI aile tablosundan basılır (dosya +
  tanım + tekil sayısı + BAKILMAYAN satırı). 2026-10-03 paydası: B-no 78 · checklist 357 · PATTERN 36 · ADR 22.
- ⭐ **P1 GERÇEK ÇİFT:** pinli `c7d8b75` reçetesi → TAM {B18d :1001/:1110, B18e :1017/:1090}. `HEAD:` DEĞİL (zamana
  bağlı taban merge'de yok olur); sığ klonda `[ATLA]` yazar, sessiz geçmez.
- ⛔ **SİLİNEMEZ FP çapaları:** **N2** (`### B0-SEÇİM` / `B4-Q352` TİRELE BİTİŞİK alt-etiket ayrı kimlik değil; kalkarsa
  gerçek ağaç bugün 4 sahte çift verir) · **N3/N3b** (kod bloğu ``` / `~~~`) · **N4** (`B18`/`B18b`/`B18d` ayrı) · **N5** (metin içi ve
  ikinci kolon atıfı tanım değil).
- ⛔ **S1/S2 — ÖLÇÜLEMEDİ = rc 2:** aile kaynağı yoksa ya da 0 tanım verirse (biçim değişti) "çift yok" DENMEZ. **S3:**
  çift + ölçülemedi birlikte → rc 1, iki satır da basılır.
- **Kablolama (gerçek giriş noktası):** `run_all_validators --quick` (CORE modu) → `[OK] Kimlik tekilliği`; pozitif
  kontrol `IX_CORE_ROOT=<c7d8b75 reçeteli kopya ağaç>` ile aynı komut → `[FAIL] Kimlik tekilliği` + iki çift, başka FAIL yok.
- **Bilinçli KAPSAM DIŞI:** `standards/**` tablo kimlikleri (FR-001..003 şablon örneği + izlenebilirlik matrisinde meşru
  tekrar eder) · infra-changelog `## Q<n>` kayıt başlıkları (`Q352-A/B` alt-etiket) · test vektör kimlikleri (ör.
  `agent_stall_watch` S16, ayrı PR) · proje repoları. İstisna sözdizimi YOK (bugün gerçek "devam başlığı" vakası 0).
- **Çift bulunursa:** SONRAKİ tanım ailenin bir sonraki BOŞ kimliğini alır; eski kimlik başlığın altına şerh edilir; atıflar
  bağlamdan ayrılıp güncellenir (core + tüketici projeler). Paralel PR'larda B-numarasını lider baştan ayırır.

## B67 — ST22 dump okuma (`adt_dump_read`) + liste gürültü etiketi + başka-client guard'ı (`adt_dump_list`)

```
python tests/run_battery.py dump_okuma --kardes sorgu_basarisizligi_gorunur sorgu_araclari_durustlugu b0_secim --precommit
```

- `dump_okuma` **31/31**; 12 kip, her birinin düşmesi BEKLENEN küme `_BEKLENEN_DUSEN`'de pinli ve
  EŞİTLİKLE kıyaslanır (CORE-07; çıkış 1 = beklenen · 2 = SAPMA · 3 = çapa ≠ 1 / derlenmedi).
  Mutant = `query.py` kaynak METNİ gerçek `__file__` ile exec (dosyaya DOKUNULMAZ).
- Kipler ↔ değişmez: `okuma-client-guard` (R6a/R7b/R7d) · `okuma-bilinmeyen-acik` (R7d:
  tespit edilemeyen client fail-closed) · `liste-gizleme-yok` / `liste-bilinmeyen-acik` (L1/L4/L6)
  · `gurultu-veya` (L3a–c: imza VE'dir) · `id-bosluk` (L1/L8/R7e: kimlik sabit genişlik) ·
  `404-sessiz` (R4) · `formatted-tavansiz` (R10a) · `ozet-client-otorite` (R9) ·
  `liste-ozet-otorite` (L1/L7) · `id-uzunluk` (R7e: 71 uzunluk, `[58:61]` rakam → client
  özetten; bug-gate #314 G mutantı) · `nokta-kimlik` (R12b: `.`/`..`/boş → reddedilir, HTTP yok).
- ⛔ SİLİNMEZ FP çapaları: **L3b/L3c** (tek alan eşleşmesi gürültü değil) · **L2/R6b** (ack ile
  başka client görünür) · **R1** (aynı client'ta tek GET, guard engellemez).
- Veri JENERİK (kullanıcı `KULLANICI1`, sistem `XYZ`, host `sapapp01_XYZ_00`); kimlikler
  `kimlik()` ile ölçülmüş sabit genişlikte (70) kurulur.
- ⛔ Canlı yeniden ölçüm (yalnız GET): worktree `.conn_adt` yer tutucudur → proje kökünün
  `.conn_adt`'i `CLAUDE_PROJECT_DIR` ile; `Q._get_client`'i `SimpleNamespace(adt_client=
  sap_adt_lib.SAPADTClient())` ile değiştir (SAPClient bağ-durum dosyası yazar), cwd = scratch.
  Kontrol grubu: aynı dump `acknowledge_risk` ile/ siz · bilinen-yok kimlik → 404.
- Açıklama uzunluğu (kalıcı test DEĞİL — B64 notu): `server._register_all()` +
  `mcp._tool_manager.list_tools()` → `adt_dump_read` 1.096 · `adt_dump_list` 1.432 (2026-10-03).
- **DOĞRULANAMADI:** kimlik genişliği tek sistemde (100/100) ölçüldü; `/unformatted` ucu ölçülmedi.

## B66 — `recall_inject` oturum-içi tekrar bastırma (K1) + otomatik olay / ajan mesajı süzgeci (B7'nin komşusu)

```
python tests/run_battery.py recall_tekrar_bastirma --kardes recall_index_ozetsiz --precommit
python tests/run_battery.py ajan_mesaji_onek --kardes recall_tekrar_bastirma
```

- `recall_tekrar_bastirma` **29/29**; 10 kip, düşen kümeler `BEKLENEN_DUSUS`'te pinli ve EŞİTLİKLE
  kıyaslanır (CORE-07; kip → vektör listesi `infra-changelog.md` K1 satırında, burada tekrarlanmaz).
  Çıkış: 1 = beklenen kümeyle düştü · 2 = sapma / çapa tutmadı / mutant derlenmedi / kontrol grubu
  bozuk / korpus ÇÖKTÜ (çökme FAIL sayılmaz).
- ⛔ **Ölçülen şey BASILAN DERS LİSTESİDİR (sıra dahil), exit kodu değil** — hook her dalda exit 0
  döner; tekrar da kayıp ders de sessizdir.
- ⛔ **Pencere sınırı transkriptten okunur, `session_start`'tan DEĞİL:** SessionStart(`compact`)
  ateşlendiği AN sınır satırı transkriptte henüz yoktur (ölçüldü, `claude -p` 2.1.288, N=1).
  Bu sırayı değiştiren bir Claude Code sürümü B5/B6'yı değil CANLI davranışı bozar — şüphede
  probu tekrarla: scratch proje + payload döken UPS/SessionStart/PreCompact hook'ları, prompt →
  `/compact` → prompt (`--resume <sid>`), her olayda transkriptteki sınır satırı sayısını yaz.
- ⛔ **Kayıt = kırpılmış çıktıda BAŞLIĞI TAM görünen dersler** (#316): `ctx[:900]` 3. dersi yarıda
  kesebilir ya da düşürebilir. B22/B22b bu sahneyi hesaplanmış başlık boylarıyla kurar ve kırpmanın
  GERÇEKTEN oluştuğunu ön-koşul olarak ölçer — başlık metnini ya da çıktı tavanını değiştirirsen
  boyları yeniden hesapla (ön-koşul FAIL'i sahte yeşili önler, onarım değildir).
- ⛔ **Sahte sınır üç katmanlıdır, her katman AYRI vektörle ölçülür:** B7 kaçışlı string (iki
  katman da korur — tek başına hiçbir mutasyonu öldürmez) · B8 iç içe yapısal nesne (yalnız satır
  doğrulaması) · B9 yarım son satır (yalnız tırnaklı desen).
- **Gerçek giriş noktası:** B17 `claude/hook_shim.template.py` kopyası + `core/scripts/` kopyası
  (junction YOK). İndeks doğrudan yazılır ve geleceğe damgalanır (tazeleme koşmaz);
  `CLAUDE_CONFIG_DIR` geçici dizine yönlendirilir (gerçek memory okunmaz).
- **Kardeş süzgeç (ajan_mesaji_onek):** K0 artık ÜÇ hook'un `_AUTO_EVENT_ONEKLER`'ini, K0b
  `_AUTO_EVENT_MARKERS`'ını AST ile eşitler — demetlerden biri değişirse üçü birlikte değişir.
- **Canlıda gözlem:** `<proje>/.tmp/recall-shown/<session_id>.json` (`tp`, `tp_ofs`,
  `gosterilen`). Dosya yoksa ya da `gosterilen` her prompt'ta sıfırlanıyorsa bastırma fail-open
  dalındadır (payload'da `session_id`/`transcript_path` yok ya da transkript okunamıyor).
- **BİLİNEN SINIR (rewind/fork):** Esc-Esc düzenlemesi `compact_boundary` üretmez → terk edilen
  dalda basılan ders yeni dalda bir sonraki compact'a kadar bastırılır (50 transkriptte 1 vaka;
  ayrıntı `infra-changelog.md` K1 Test-senaryosu (8)). Fixture'da vektörü YOK, kod bilinçli değişmedi.
- **ÖLÇÜLMEDİ:** interaktif oturumda compact anındaki hook sırası (yalnız print kipi + gerçek
  transkriptlerde dolaylı) · aynı oturumun eşzamanlı UPS çağrıları (harness prompt'ları sıralı işler).

## B68 — `seed_memory` gövde güncellemesi: dokunulmamış kopya GÜNCELLENİR, düzenlenmiş DOKUNULMAZ, atlanana ESKİ sha (S1, 2026-10-03)

```
python tests/run_battery.py tohum_govde_guncelleme --kardes tohum_terfi_gorunurlugu seed_memory_hub_indeks proje_slug_tek_kaynak b0_secim parca_tamlik --precommit
```

- `tohum_govde_guncelleme` **32/32**; 10 kip, düşmesi BEKLENEN küme `_BEKLENEN_DUSEN`'de pinli ve
  EŞİTLİKLE kıyaslanır (CORE-07; çıkış 0 taban · 1 beklenen düşüş · 2 SAPMA · 3 çapa ≠ 1 / derlenmedi).
  Mutant = sandbox KOPYASI (geçici dizin); canlı dosyaya yazılmaz.
- Kipler ↔ küme: `guncelleme-yok` {G1–G5, D2, T2} · `duzenleneni-ez` {E1–E3, Y1, C1–C3, T4, G2, D2, P1}
  · `manifestsiz-ez` {M1–M3, X1, X2, G2, D2} · `ayni-yok` {A1, P1, G2, D2, R1, X2} ·
  `manifest-hepsi-yeni` {E2, C1, M2, X2} (= eski kusurun 2. yarısı) · `atlanan-eski-sha-yok` {E2, Y2, C1, T4}
  · `dry-yazar` {D1, T3} · `ok-yalan` {E4} · `satir-sonu-uyari` {C2} · `guncelleme-etiketsiz` {G5}.
- **Sahne:** makine V1 tohumuyla kurulur (dosyalar bayt-bayt + manifest), sonra kullanıcı dokunuşları
  (düzenlenmiş · tohumu ilerlemeyen düzenleme · iki CRLF kopya · manifestte olmayan kullanıcı dosyası),
  sonra tohum V2. Bağlamlar: normal koşum · `--dry-run` · `--terfi-adaylari` önce/sonra · ikinci koşum ·
  manifestsiz makine · güncel makine (pozitif kontrol) · `--force`.
- ⛔ **SİLİNEMEZ:** **T1** (kontrol grubu: koşum ÖNCESİ (b) kovası dolu — yoksa T2 boş-yeşil olur) ·
  **Y1** (tohum ilerlemediyse düzenlenmiş dosya uyarı ALMAZ — canlı kopyada terfi `(a)`=224 iken
  uyarı 37; aradaki fark bu sessiz sınıftır) · **P1** (`[OK] Her şey güncel.` hâlâ söylenebiliyor) · **F1** (`--force` bilinçli ezme yolu).
- **Kırmızı-önce:** `git show f81ff74:scripts/seed_memory.py > <scratch>/eski.py` →
  `python tests/fixtures/tohum_govde_guncelleme/run.py --seed-kaynak <scratch>/eski.py` → **16/32** (N2'yi eski kod da geçer: atlanana dahil her dosyaya tohum sha'sı yazıyordu).
- **3. bağlam (gerçek korpus, elle):** `git archive b612469 scripts claude/memory-seed` → o sürümün
  aracıyla scratch makine kur → bir dosyaya yerel not ekle → HEAD aracıyla `--target <scratch>`.
  Beklenen: `Güncellendi 4 · [UYARI] 1 elle birleştir`, terfi `(a)=1 (b)=0` (eski araç: `(a)=5`).
  ⛔ Gerçek memory dizinine `--target` VERME; kopyasını scratch'e al.
- **DOĞRULANAMADI:** ikinci fiziksel makine; zehirlenmiş makinenin kurtarılması (kapsam dışı, howto §4).

## B69 — Yeni-proje akışı paket 1: `bootstrap_package` modül klasörü (F1) · `init_project` ruleset check adları (F2) · `ix_doctor` K2 LITE remote yokluğu (F3) · K7a2 memory git gözlemi (F4)

```
python tests/fixtures/bootstrap_modul_klasoru/run.py   # 6/6 (SAP/ağ yok, ~1 sn)
python tests/fixtures/guard_check_adlari/run.py        # 7/7
python tests/fixtures/ix_doctor_repo_mode/run.py       # 16/16 (K3 R1–R10 + K2a–K2f)
python tests/fixtures/ix_doctor_memory_git/run.py      # 5/5
python tests/run_battery.py ix_doctor_repo_mode --kardes ix_doctor_memory_git bootstrap_modul_klasoru guard_check_adlari sablon_zorunlu_maddeler init_project_iskelet ix_doctor_kablolama ix_doctor_ps_politika b0_secim --precommit
```

- **Eski-kod karşıtlığı (git'e bağlı DEĞİL):** `git show <taban>:scripts/<dosya>` → scratch, sonra `--kaynak <dosya>`. Taban `fadf091` ile ölçülen: `bootstrap_modul_klasoru` **3/6** (M1–M3) · `guard_check_adlari` **2/7** (G1·G2·G3·G5·G6; fonksiyon yok) · `ix_doctor_repo_mode` **14/16** (yalnız K2a·K2b) · `ix_doctor_memory_git` **1/5** (N5 geçer).
- ⛔ **`ix_doctor_repo_mode` K2c·K2d·K2e·K2f eski kodda da GEÇMELİ** (R4–R9 ile aynı ilke): F3 ⚠GEVŞETME'sinin yalnız `local`/`none` + remote YOK'a sınırlı olduğunun kanıtı. K2f (local + remote VAR → PASS, SKIP yok) "yalnız yokluk gevşedi" çivisidir.
- ⛔ **`bootstrap_modul_klasoru` M4 SİLİNMEZ:** liste dışı ama VAR olan modül klasörü kabul edilmeli; `--mutasyon-mevcut-daralt` yalnız onu düşürür.
- ⛔ **`ix_doctor_memory_git` K7a2 FAIL üretmez** (ADR 0019 — gözlem): `--mutasyon-git-fail` N2'yi düşürür. Satırı FAIL'e terfi ettirmek ayrı kullanıcı kararıdır.
- **K2 harness'ı:** `_senaryo.py` 5. argüman `2` ⇒ `katman2()`. CORE_ROOT'a giden her `_git` ve core `_repo_git_kontrol` SAHTE, `git fetch` rc=1 (ağ yok, paylaşılan git dizininin `refs/remotes`'u değişmez); proje tarafı GERÇEK git. `GIT_CEILING_DIRECTORIES=<kum>` — git'siz `none` projesi üst dizinde repo bulmasın. Tüketici yalnız `proje:`/`beklenen` satırlarını okur (global git config satırları makineye bağlı).
- **K7a2 yalıtımı:** `CLAUDE_CONFIG_DIR=<kum>` → `utils.claude_paths.auto_memory_dizini` kuma yönelir; fixture yolun kumda olduğunu doğrulamadan koşmaz (exit 2). Gerçek `~/.claude` okunmaz/yazılmaz. 7b `deploy_ui --help` sahte rc 0.
- **G3 doküman ↔ kod eşliği:** `PROJECT_BOOTSTRAP.md`'deki `required_status_checks = [...]` satırı türetilen listeyle AYNI olmalı. Job eklenirse/yeniden adlandırılırsa önce workflow, sonra bu satır; G1'in `BEKLENEN`'i canlı ruleset ölçümüdür — değişince canlı ruleset'i de (salt-okur `gh api repos/<ORG>/<REPO>/rulesets/<id>`) yeniden ölç.
- **3. bağlam (elle, gerçek CLI):** kısa `%TEMP%` yolu şart — uzun kum yolunda slug + memory yolu MAX_PATH'i aşar, `seed_memory` `FileNotFoundError` verir ve `git remote` rc 128 olur (K7a2 bunu `ÖLÇÜLEMEDİ` WARN'ı olarak gösterir; kusur değil ortam). Adımlar: `init_project <T>/LOC --repo-mode local` + `git init` → `bootstrap_package ZSD001_CLC --module SD` (`[ OK ] Modül klasörü yaratıldı`) → `seed_memory --target <CLAUDE_CONFIG_DIR>/projects/<slug>/memory` → `ix_doctor --layer 7` üç durumda. ⛔ `--layer 2`'yi gerçek CLI'den koşma: core reposunda `git fetch` yapar.
- **HARİTA:** ~~seçim bu turun fixture'larını İÇERMEZ~~ — **2026-12-05 (B122) kapandı:** `bootstrap_modul_klasoru` · `guard_check_adlari` · `ix_doctor_memory_git` o güne dek `OZEL_TESTLER`'de de YOKTU (CI tabanlarını hiç koşmadı; bölüm 4 yalnız ilk kiplerini koşturdu). Üçü kaydedildi ve HARİTA'da `bootstrap_package.py` · `init_project.py` + `claude/workflows/*.yml` + `.github/workflows/*.yml` · `ix_doctor.py` satırlarına bağlandı. b0_secim'in pinli sayısı yalnız `sap_adt_lib.py` seçimidir (P3), bu satırları etkilemez.
- **Bug-gate #320 ekleri:** `bootstrap_modul_klasoru` **8/8** — M7 (kaynak kökü yok → rc 1, hiçbir şey yaratılmaz) + M7b (mesaj kökü söyler); `--mutasyon-kok-yarat` {M7, M7b}; taban `a025226` → **6/8**, `fadf091` → **4/8** (M7 orada GEÇER: eski kod kök yokken de exit 1'di). `guard_check_adlari` **10/10** — G8/G9 geçerli YAML'da kısmi sapma (satır sonu yorumu) → None/ÖLÇÜLEMEDİ, G10 KONTROL (yorumsuz tırnaklı ad türetilir; fail-closed aşırı değil); `--mutasyon-job-sapma-sessiz` {G8} · `--mutasyon-deger-sapma-sessiz` {G9}; taban `a025226` → **8/10**. ⛔ M7'yi gerçek CLI'de de ölç: boş dizini `cwd` ver, `CLAUDE_PROJECT_DIR`'i ortamdan SİL — göreli `--source-root` cwd'ye çözülür (a025226 burada `SOURCE_CODES/SD/ZSD001_CLC` açıyordu). Kum silme chmod'lu `_sil` ile; koşum öncesi/sonrası `%TEMP%/boot_modul_*` sayısı eşit olmalı.

## B70 — Yeni-proje akışı paket 2: `team_setup` şablon sapması (F12a) · `--tazele-precommit` (F12b) · CORE-INDEX yazım atlama (F12c) · alt süreç `CLAUDE_PROJECT_DIR` (F5)

```
python tests/fixtures/team_setup_sablon_sapmasi/run.py   # 33/33 (SAP/ağ yok, ~15 sn)
python tests/run_battery.py team_setup_sablon_sapmasi --kardes shim_tazeleme team_setup_hook_kablolama d7_drift_imzasi b0_secim core_index_kapsam core_index_siralama sap_gate_skip_sozlesmesi mcp_import_denetimi worktree_yasam_dongusu overlay_materyalize_atomik core_fiziksel_kopya --precommit
```

- **Eski-kod karşıtlığı:** `git show <taban>:scripts/team_setup.py > scripts/_zz_taban_ts.py` + aynısı `build_core_index.py` → `_zz_taban_ci.py`; `run.py --ts scripts/_zz_taban_ts.py --ci scripts/_zz_taban_ci.py`; sonra iki dosyayı SİL. Taban `f9dd75f` → **9/28** (düşen A1–A7·A9 · B2–B5 · C2 · C6 · D1–D3). A1/A6 eski kodda KAPSAM satırı olmadığı için düşer (beklenen); A8 · B2d · C1 · C3 · C4 · C5 · C7 · D4 eski kodda da GEÇER (kontrol: yazım/ortam davranışı bozulmadı).
- **Kopya zinciri:** mutasyon/`--ts`/`--ci` kipinde fixture `scripts/_zz_tsss_ts.py` + `_zz_tsss_ci.py` yazar ve kopya team_setup'ın üretici satırını (`CAPA_URETICI`) kopya üreticiye çevirir — C6 uçtan uca AYNI kaynağı ölçer. Çapa `count != 1` ⇒ exit 2.
- ⛔ **A3 ↔ A2 çifti SİLİNMEZ** (lider kararı 2026-10-03): settings'te yalnız proje eki INFO, eksik öğe WARN. `--mutasyon-ek-warn` ve `--mutasyon-eksik-info` iki yönü ayrı çiviler. `session_start` D7 hükmü bu ayrımı TAŞIMAZ (kapsam dışı, değişmedi).
- ⛔ **C4 SİLİNMEZ:** core-commit `--ci-check`in girdisidir; `--mutasyon-index-damga-kor` "zaman damgası gibi core-commit'i de yok say" gevşetmesini yakalar.
- **D1 yalıtımı:** `CLAUDE_CONFIG_DIR=<kum>/cfg`, ortamda `CLAUDE_PROJECT_DIR=<kum>/baska`; `seed_memory` GERÇEK koşar, ölçüt `projects/<slug(proje)>/memory` dolu ve `slug(baska)` YOK. Kum kısa `mkdtemp` (uzun yolda slug MAX_PATH'i aşar). D2/D3 `subprocess.run` sahtesiyle env yakalar (smoke'un MCP denetimi de sahteye düşer — ölçülen yalnız statusline çağrısıdır).
- **Satır sonu:** autocrlf'li Windows checkout'ta `pre-commit.template` CRLF taşır; fixture kopyayı satır-sonundan bağımsız değiştirir ve `B2-kurulum` farkın GERÇEKTEN kurulduğunu doğrular (ilk yazımda `b"#!/bin/sh\n"` eşleşmedi → sahte "ZATEN aynı").
- **Kum silme:** junction'lar (`core`, `.claude/agents|skills|commands`) önce `os.rmdir`, sonra chmod'lu `rmtree`; sonda `[kum-temizligi] … hayir`.
- **PR #321 inceleme eki:** korpus **33/33**, **12 kip**. ⛔ **A3 ↔ A3b/A3c/A3d SİLİNMEZ:** settings INFO YALNIZ saf `permissions.allow` ekidir; `disableAllHooks` / `hooks.*` / karışık ek WARN (`--mutasyon-info-genis`). A10 boş `{}`/`[]` yaprak (`--mutasyon-bos-kap`; mutant `utils/_zz_tsss_dz.py` kopya team_setup'ın CORE_ROOT satırına eklenen ön-ekle `sys.modules`a yüklenir). A11 `sys.modules['utils.drift_imzasi']=None` → `--tazele-shim --tazele-precommit` FAIL×2 + traceback yok + dosyalar aynı (`--mutasyon-import-korumasiz`). 1d8c895 kodu (team_setup + build_core_index + drift_imzasi üçü birden geri alınıp) → **28/33**, düşen yalnız A3b·A3c·A3d·A10·A11. Eski kodda drift_imzasi'yi ölçmek için dosyayı geçici olarak `git show <taban>:` ile değiştir ve koşum sonunda GERİ YÜKLE (`--ts`/`--ci` drift_imzasi'yi kapsamaz).
- **HARİTA:** `team_setup.py` · `build_core_index.py` · `utils/drift_imzasi.py` satırlarına `O:team_setup_sablon_sapmasi` eklendi; `b0_secim` P1/P2/P4 kümeleri ve V12 `TOPLAM: 4/4` pini BİRLİKTE güncellendi.

## B71 — ADT motoru: kilit bırakma dürüstlüğü (Q359/Q358) · istek sahibi metni (Q362) · transport yaklaşım sırası · FUGR 2. faz ioc sondası (2026-10-12)

```
python tests/fixtures/kilit_birakma_durustlugu/run.py     # 31/31  (yerel sahte HTTP 127.0.0.1; SAP yok)
python tests/fixtures/istek_sahibi_metni/run.py           # 12/12
python tests/fixtures/transport_yaklasim_sirasi/run.py    # 5/5
python tests/fixtures/fugr_faz2_ioc_sondasi/run.py        # 6/6
python tests/run_battery.py kilit_birakma_durustlugu --kardes istek_sahibi_metni transport_yaklasim_sirasi fugr_faz2_ioc_sondasi lock_modification_support aciklama_412_retry aktivasyon_govde_hukmu b0_secim --zaman-asimi 900
```

⚠ `--zaman-asimi 900` ŞART (2026-10-14): kilit `--mutasyon` 19 alt-koşudur (kum tabanı + 18 mutant, her biri tam fixture) ve yerelde ~5,5 dk sürer; bataryanın varsayılan 300 sn sınırında `[ZAMAN-ASIMI]` verir (ölçüldü). CI yalnız tabanı koşar (`run_fixture_tests` 300 sn), mutasyonu koşmaz.

- **Mutasyonlar:** kilit 18/18 (M1–M11 + K1–K4b + K6 + K7; 2026-10-14) · istek 7/7 (M6 + M7 2026-10-14) · transport 3/3 · fugr 3/3 (`--mutasyon`). Kilit M1 = `unlock_object` son satırı `return True`'ya geri (RİSK-c); M3 yükleme-istisnası yolunu B7 vektörü yakalar.
- **2026-10-14 bug-gate eki (F bölümü + E2/E3):** ⛔ **M8–M11 SİLİNMEZ** — eski 23 vektör bu dört mutantın hepsini 23/23 yeşil geçiriyordu. F1/F2 `push_textpool.main` (sahte ADT, `--no-activate`) · F3/F4 `sap_set_object_description._lock_put_unlock` · F5 `push_object.main` 409 `SAPLockError` `[MANUAL FIX]`. E2'nin taranan kümesi koddan türetilir: `scripts/`+`mcp_servers/` altında "SM12" geçen her .py ∪ URETIM; listedeki dosya yoksa FAIL. Detay satırı `dosya=N satir=M` basar, sıfır bulgu "bakılmadı" anlamına gelmez. E3 pozitif değişmezdir: SM12 geçen her yorum-dışı satır bir KONTROL fiili taşır (`kontrol|check|bak|doğrula`). Yeni SM12 metni yazan bu fiillerden birini kullanmalı, aksi hâlde E3 FAIL. `_ONERI_RE`'ye ÇIPLAK `clear` EKLENMEZ: lib'deki "Failed to clear enqueue lock" bir durum bildirimidir, eklenirse FP olur.
- **2026-10-14 re-gate Ö1 — eşanlamlı silme fiili:** eski desen, silme fiili ile KONTROL fiili aynı satırdayken ikisini birden kaçırıyordu (E2 öneri görmez, E3 fiil görür). Ek kollar: `(?<!to )clear (the )?(enqueue )?lock` (geri-bakış "Failed to clear …" yazımını dışarıda tutar) · `SM12\s*(→|->)\s*(clear|unlock|remove|drop)` · `kilid[iı] (kaldır|kaldir|temizle)` · kardeş `kilid[iı]n[iı] (sil|bırak|birak|kaldır|kaldir|temizle)` (üretim iyelik ekiyle yazar: "bu objenin kilidini …"; "kilidini sil" eski `kilidi sil` kolundan da kaçıyordu). ⛔ ÇIPLAK `unlock` EKLENMEZ: `push_textpool` "[UNLOCK] FAILED" bir durum satırıdır ve F1 tüm logu bu desenle tarar. **E4** desen birimidir: pozitifler K1–K3 + K6 dizeleri, negatifler üretimin GERÇEK yazımı ("Failed to clear enqueue lock. SM12'de … KONTROL ET" · "[UNLOCK] FAILED" · "bu objenin kilidini KONTROL ET; silme/birakma karari"). Mutasyon kayıtlarında 5. eleman = düşmesi İLAN EDİLEN vektörler; `rc≠0` olsa bile ilan edilen vektör düşmezse sonuç `YANLIS VEKTOR` olur (başka bir vektörün düşmesi kanıt sayılmaz — kırmızı-first koşusunda eski desen E4'ü düşürdüğü için her K mutantı `rc=1` verdi; ayrım yalnız bu beyanla görüldü: eski desenle 6/6 `YANLIS VEKTOR`). Koşucu mutasyondan önce **kum tabanını** koşar; kırmızıysa `KURULAMADI` der ve durur. ⛔ K1–K4b + K6 + K7 SİLİNMEZ. **Kardeş kopya:** `istek_sahibi_metni/run.py` aynı `_ONERI_RE`'yi KOPYA taşır (eskiden dar desendi; Fix metnini tüm gövdesiyle tarayan I2/I5 için gerekli). E5 (kilit) ve S1 (istek) iki deseni AST ile birebir kıyaslar — çift taraflıdır, çünkü `run_fixture_tests --degisen` bir fixture dizinini yalnız KENDİ birimine eşler (o dizin için HARITA satırı okunmaz, ölçüldü) ⇒ hangi kopya düzenlenirse kendi koşusunda kayma görünür. K7 (kilit) ve M7 (istek) kopyayı daraltan mutantlardır; kopyalar birlikte değişir. İki koşucu da mutasyondan önce kum tabanını koşar ve kumdaki kardeş dosyayı kopyalar (yoksa E5/S1 her mutantta düşer, sonuç sahte-YAKALANDI olur). `istek_sahibi_metni` M6 = FOREIGN Fix metninde "then clear the enqueue lock" SM12'siz sonraki satırda (I5 düşer; eski dar desen bu metinde 0 isabet).
- ⚠ **SINIR — E2/E3 SATIR bazlıdır (iki yönde):**
  ① **Kaçırma (Ö1 K5, ölçüldü 2026-10-14):** silme fiili SM12'yi anan satırda değil de bir SONRAKİ satırdaysa (çok satırlı dize, örn. `"… SM12'de kilidi KONTROL ET "` + `"sonra kilidi kaldır …"`) E2 o satırı hiç taramaz. Yalnız metni TÜM çıktısıyla okuyan bir davranış vektörü yakalar: `push_object` (F5 tüm log) → K4 YAKALANDI · lib `kilit_birakilamadi_uyarisi` (A8/B2 tüm uyarı) → K4b YAKALANDI · `hooks/post_tool_failure.py` REMINDER metni için böyle bir vektör YOK → K5 mutantı 30/30 KAÇTI. Lib Q362 istek-sahibi Fix metinlerini `istek_sahibi_metni` I2/I5 tüm gövdesiyle tarar (M6 orada YAKALANDI). Sınır, metnini tüm çıktısıyla okuyan davranış vektörü olmayan diğer SM12 dizeleri için de geçerlidir (örn. `query.py` `adt_lock_check` notu: SM12 geçen fixture yalnız bu ikisidir, ölçüldü). Desenle kapatılamaz (sorun desen değil tarama kapsamıdır); yeni bir SM12 metni yazan, silme önerisi olmadığını o dosyanın davranış vektörüyle ya da gözle doğrular.
  ② **Yanlış pozitif:** E3 fiili yalnız SM12 ile AYNI satırda arar. Çok satırlı bir dizede fiil sonraki satıra düşerse E3 "fiilsiz" der. 2026-10-14 bug-gate'te `query.py` `adt_lock_check` dizesi ("… SM12/SE11 ile " + "doğrula.") yalnız bu yüzden "… " + "SM12/SE11 ile doğrula." diye yeniden kırıldı; metin anlamca doğruydu. Bu durumda dizeyi SM12 ile fiil aynı satırda kalacak şekilde böl, kodu değil.
  ③ **Alt dizi eşleşmesi:** `_KONTROL_RE` (`kontrol|check|\bbak\b|do[gğ]rula`) kelime sınırı aramaz (yalnız `bak` sınırlı) ⇒ "check" alt dizisi "checkrun" / "unchecked" içinde de geçer (ölçüldü: ikisi de True). SM12 satırında yalnız "checkrun" geçen yönsüz bir metin E3'ten geçer. Desen bilinçli olarak değiştirilmedi (re-gate Ö2: yalnız doküman).
- **Taban kontrolü:** transport ve FUGR fixture'ları taban `6b6c11d` sürümünü `git show` ile gerçek `__file__` altında exec eder (`KILIT_FIXTURE_GIT_KOK` ortam değişkeni kumdan git'e erişim verir; CI `fetch-depth: 0`). Taban sürüm transport'ta header-önce sırayı, FUGR'da sahte-negatifi GÖSTERMELİ — göstermiyorsa kontrol grubu çürümüştür.
- ⚠ **FUGR 2. faz gövde biçimi DOĞRULANAMADI:** vektör, canlıda yakalanan 1. faz ioc gövdesinin genericleştirilmiş kopyasından (`canli/faz1_ioc.xml`) kurulur; 2. faz biçimi canlıda yeniden üretilemedi. Hüküm yalnız FUGR'da worklist sondasına devredilir (fail-closed: sonda kurulamazsa `success=False`).
- **Kapsam dışı (bilinçli):** `sap_client.py` 9 çağrı tek `_kilit_birak` yardımcısından geçer — SM12 silme önerisi ve retry YOK; `populate_cds_views` UNLOCK ≠ 2xx yalnız görünür uyarı, akış/rc değişmez.

## B72 — Ad kabul desenleri `\Z` (Q363②) · MCP hata gövdesinde SAP sebebi + kimlik maskesi (Q363③) (2026-10-12)

```
python tests/fixtures/ad_kabul_tam_dize/run.py           # 12/12
python tests/fixtures/hata_sebebi_ve_maskeleme/run.py    # 17/17 · --mutasyon 8/8
python tests/run_battery.py ad_kabul_tam_dize --kardes hata_sebebi_ve_maskeleme veri_yetki_guardlari sorgu_basarisizligi_gorunur mcp_sahte_sonuc_uclusu dogrulama_kosamadi
```

- **İzin-listesi ↔ red-listesi ayrımı:** yalnız KABUL eden desenler (`validate_object_name` · `validate_package_name` · `SAPADTClient._validate_object_name` · guardrails `_CUSTOMER_PREFIX`/`_LOCK_PREFIX` · query `_TABLO_ADI`/`_KOLON_ADI`) `$` → `\Z`. RED tarafı (`_SENSITIVE_TABLE`, `table_candidates`, `_SAP_AD_RE`) DEĞİŞMEDİ — orada `$` sondaki LF'i de yakalar, yani güvenli tarafta; `\Z` gevşetme olurdu. R bölümü bunu kilitler.
- **Taban kontrolü (K1):** taban `6b6c11d` desenleri `"ZSD001_X\n"` kabul ETMELİ (kusurun ölçüldüğü an).
- **Maske:** `kimlik_maskele` parola değeri (≥3 kr), `Authorization Basic|Bearer`, `password=`/`sap-password=`/`ADT_SAP_PASSWORD=` değerleri ve verilen kullanıcı adını (harf-duyarsız, **yalnız bağımsız kelime olarak**: `_` ve harf/rakam kelime içi — 2026-10-14, M6/M7 vektörleri + M8 mutasyonu; `ZCL_DEV_TOOL`/`DEVELOPMENT` içindeki `DEV` korunur) gizler. U5 taban kontrolü: eski fallback ASCII-dışı parolada karakter+konum sızdırıyordu (ve `.object` tam `kullanıcı:parola` taşıyordu).
- **Bayt-bayt eşlik (S5):** gövdesiz / bozuk / HTML gövdeli 5 istisnada `_err_from_exc` çıktısı tabanla AYNI — `sap_reason` yalnız ayrıştırılabilen gövdede eklenir.

## B73 — Salt-okur checkrun (Q360) · üç salt-okur MCP aracı (Q363①) · araç sınıflandırma tamlığı (Q369④) (2026-10-12)

```
python tests/fixtures/checkrun_sozdizimi/run.py      # 28/28 (B119: S2 içerik pinli + S2b/S2d/S2n1/S2n2) · --mutasyon 8/8 (genericleştirilmiş canlı örnekler canli/)
python tests/fixtures/mcp_salt_okur_araclar/run.py   # 63/63 · --mutasyon 21/21 + KUM TABANI 63/63 (2026-10-27, Issue #362 + bug-gate #378 + 206a1c1)
python tests/fixtures/mcp_arac_sinifi/run.py         # 8/8
python tests/run_battery.py mcp_arac_sinifi --kardes checkrun_sozdizimi mcp_salt_okur_araclar veri_yetki_guardlari aktivasyon_govde_hukmu sorgu_basarisizligi_gorunur unit_run_guard_riski mcp_profil_aktivasyon_offline revizyon_okuma tier_fail_closed
```

- **Checkrun hükmü üç değerli:** `temiz` · `hatali` · `OLCULEMEDI`. ÖLÇÜLEMEDİ: boş/bozuk gövde · rapor yok · başka reporter · hedef obje raporlanmamış · `status != processed` (tablo `notProcessed` = sahte-yeşil adayı) · bilinmeyen mesaj tipi · istisna · HTTP ≠ 200. Mutasyon M7 (HTML 500 gövdesi) yalnız hükme değil `sebep == http_500`'e de bakılarak yakalanır.
- **MCP bağlaması geri alınabilir:** `query._SOZDIZIMI_KAYNAGI = "checkrun"`; `"aktivasyon"` eski (yan etkili) yolu açar. Eski yolu test eden 3 komşu fixture bu sabiti `"aktivasyon"`a pinler (`sorgu_basarisizligi_gorunur` · `aktivasyon_govde_hukmu` · `veri_yetki_guardlari`). Tier/namespace kapıları korundu.
- **Sınıflandırma:** AST, `mcp_servers/sap_adt/**` içindeki her `@profil_tool`/`@mcp.tool` fonksiyonunu tarar: ya gövdede `require_writable_tier` ya `guardrails.SALT_OKUR_ARACLAR`. Davranış ayağı QA tier'da TÜM yazma araçlarını sahte argümanla çağırır (ADR_0010_TIER + istemciye ulaşmaz); DEV kontrol grubu (≥5 araç sahte istemciye ulaşır). ⚠ `get_active_tier` atom/composite'te modül düzeyinde AD olarak import edilir — harness her bağı ayrı yamar (yalnız `_conn`u yamamak sahte sızıntı üretir).
- **Yeni araç ekleyen:** sınıflamazsa T1 FAIL — beklenen davranıştır, listeyi gerekçesiyle güncelle.
- **Salt-okur iddiası:** `adt_pretty_print` canlıda ölçüldü (2026-10-12, sınıf + FM, tek koşum: kaynak md5 + aktive-bekleyen listesi önce = sonra); kilit/transport ÖLÇÜLMEDİ.
- **Okunan SÜRÜM (2026-10-14 bug-gate B-2):** `adt_get_method` ve `adt_pretty_print` kaynağı `version` parametresiz okur, yani en güncel sürüm gelir (bekleyen inaktif sürüm varsa o). Scope metni bunu `query._SURUM_NOTU` ile söyler. V1a/V2a GERÇEK isteği yakalar (`_read_source_object` session.get url+params · `SAPClient.pretty_print` → `get_object_source` kwargs) ve `version` olmadığını doğrular. V1b/V2b metni bu isteğe bağlar. M7/M8 eski "aktif" metne, M9 GET'e `version=active` ekler; üçü de düşmelidir. Okuma davranışı değişirse metin de değişmek zorundadır. **Seçim bağı (2026-10-14 re-gate L1):** V1a/V2a/M9 `mcp_servers/sap_adt/tools/atom.py` ve `scripts/sap_client.py`'yi okuduğu için ikisi de HARITA'da `O:mcp_salt_okur_araclar`'a bağlıdır (`--degisen … --listele` ile görünür: sap_client 17 birim, atom 20 birim). Bu iki dosyayı okuyan yeni bir vektör eklersen bağı da kur.
- **Metot blok SINIRI (2026-10-27, DEV_CORE Issue #362):** sınır kararı tek kaynakta, `scripts/utils/abap_metot_blok.py`; iki tüketicisi var: `adt_get_method` ve `sap_client._push_method_includes` (YAZMA yolu). Bitiş, `METHOD`'dan sonraki ilk METHOD/ENDMETHOD deyimidir; tek satırlık blok ve satır ortasındaki `ENDMETHOD.` bu kurala dahildir. Karışık ya da araya METHOD giren durum `sinir_belirsiz` verir. Vektörler: G11–G23 (`_metot_cikar` + MCP) ve F1–F5 (fallback; belirsiz sınırda kilit 0 + PUT 0). Mutasyonlar `--mutasyon` kipinde düşmesi BEKLENEN vektörü ilan eder (M1 M6 M10–M21) ve önce kum tabanını koşar. Düzeltme turu 2 (bug-gate 206a1c1): satır sonunda biten `METHOD b` ⏎ `BY DATABASE …` başlığı deyimdir (G31 G34 F7, M19). Fallback AMDP başlıklı bloğu PUT ETMEZ (F8 F8b, M20/M21; F8c FP çapası), okuma yolu AMDP'yi döndürür (G32 G33). ⛔ `_DEYIM` satırını değiştiren M17/M19 çapasını da günceller. bug-gate #378 düzeltme turu: `|…|` şablonunda `\` kaçışı (G24/F6, M16) · deyim BİÇİMİ, yani `method = …` / `t.method from` / `endmethod = 1.` deyim değildir (G25–G29, M17/M18) · G30 daraltmanın `METHOD b BY …`'yi koruduğunu çiviler. ⛔ M1/M6 çapası artık `query.py` değil ortak modüldür; modülü değiştiren çapayı da günceller (CORE-07: çapa tam 1 kez). Bilinçli sınır (ÖLÇÜLMEDİ): çok satırlı `|…|` şablonunun devam satırları kod sayılır. **#379 (2026-11-07):** üçüncü `sinir_belirsiz` nedeni — bitiş satırında `ENDMETHOD.` deyiminden sonra yorum dışı kod (`ENDMETHOD. ENDCLASS.`, `ENDMETHOD. y = 2.`; tek ve çok satır dalı, `_bitis_sonrasi_kod`). Vektörler G35–G46 (okuma) · F9–F10b (yazma: belirsizde kilit 0 + PUT 0; yorum/ayrı satır `ENDCLASS.` 1 PUT) · mutasyon M22–M26 (M25/M26 FP yönü). Ayrıntı: `infra-changelog.md` "DEV_CORE Issue #379" bölümü.
- **check_run hedef bağlaması (2026-10-14):** B7 başka bir objeyi denetler ama SINIF'ın raporunu döner ⇒ `OLCULEMEDI/obje_raporlanmadi`. M8 (`checkrun_ayristir(r.text, None, …)`) bu vektörle düşer. B3'ün gövdesi zaten hedefi raporladığı için B3 bu mutantı göremezdi.

## B74 — Oturum izi `ADT_SESSION_TRACE` (Q364②) · tablo DDL GET biçim kilidi (Q364①) · DDIC yaratma adlandırma uyarısı (Q369⑤) (2026-10-12)

```
python tests/fixtures/oturum_izi_ve_ddl_accept/run.py   # 16/16 (yerel sahte HTTP; GERÇEK lock→PUT→unlock)
python tests/fixtures/adlandirma_uyarisi/run.py          # 10/10
python tests/fixtures/adlandirma_uyarisi/run.py --korpus <SOURCE_ROOT>   # yerel FP ölçümü (salt-okur; CI'da koşmaz)
python tests/run_battery.py oturum_izi_ve_ddl_accept --kardes adlandirma_uyarisi kilit_birakma_durustlugu ddic_okuma_yolu mcp_arac_sinifi
```

- ⛔ **M1 SİLİNMEZ (RİSK ②):** kilit ile PUT arasına `new_session()` sokan mutasyon O1'i düşürmeli — kilit/CSRF oturuma bağlıdır. İz varsayılan KAPALI (O3: kanca HİÇ eklenmez); açıkken ham çerez / kilit tutamacı / transport iz satırında GÖRÜNMEZ (yalnız sha256 ilk 8, sorgu dizesi atılır).
- **Ölçülmeyen:** uzun oturumda yeni objede 400'ün kendisi (canlı SAP gerektirir) — `ADT_SESSION_TRACE=1` ile yakalanan iz bu hipotezin ilk kanıt aracıdır; `new_session()` davranışı DEĞİŞMEDİ.
- **Adlandırma uyarısı GATE DEĞİL:** `naming_warning` alanı eklenir, `ok` değişmez (M4 bunu çiviler). FP ölçümü 2026-10-12: bir tüketici korpusunda 184 adda uyarı 0 (tablo 18 · yapı 15 · veri öğesi 93 · alan 58); TT korpusta yok ⇒ ölçülmedi; recall korpusta ihlal olmadığı için ölçülemedi.

## B75 — PDF `--sayfa-no` / `--yer-imi` (Q366, `html_to_pdf.js` + `build_doc_pdf.py`)

```
python tests/fixtures/pdf_sayfa_no_yer_imi/run.py      # 63/63 (~3 dk; Edge + Playwright + markdown + PyMuPDF)
python tests/run_battery.py pdf_sayfa_no_yer_imi       # 32 kip DÜŞMELİ (sıralı ≈ 95 dk; paralel koşum CPU çekişmesiyle hızlanmaz — ölçüldü 2026-10-19)
```

- **Kontrol grubu = `_taban_html_to_pdf.js`** (değişiklik öncesi sürümün birebir kopyası). Pinli SHA'ya `git show` sığ klonda yok ⇒ kardeş dosya. `html_to_pdf.js`'in bayraksız yolu değişirse taban DEĞİŞMEZ; S1 (seçenek literali) + P1 (metin) bunu yakalar.
- **Bağımlılık yoksa** tarayıcı isteyen P vektörleri (P1–P14) + B1 `[ATLANDI]` basar (CI bugün kurmuyor); S1–S6 her yerde koşar. `python -S tests/fixtures/pdf_sayfa_no_yer_imi/run.py` CI'yı yerelde benzetir (2026-10-14 ölçümü: 7/7 + 18 ATLANDI; 2. re-gate sonrası 7/7 + 33 ATLANDI; 3. tur sonrası 7/7 + 38 ATLANDI; Issue #360 bug-gate turu sonrası 2026-10-27: 7/7 + 56 ATLANDI).
- **Kipler:** `--mutasyon-bayraksiz` (P1) · `--mutasyon-govde` (alt boşluğu büyütür → P3) · `--mutasyon-bosluk` (pre-wrap söker → P5 + P8) · `--mutasyon-olcum` (etkin alt boşluk kontrolü söker → P7) · `--mutasyon-geri-alma` (yerleşimi değiştiren başlıkta geri almaz → P8) · bug-gate 2026-10-12: `--mutasyon-medya` (`@media` içine girmez → P7b) · `--mutasyon-sayfa-medya` (stil sayfası medyasını süzmez → P7c sahte DURDU) · `--mutasyon-sozde` (`@page :first` en küçüğe katılmaz → P7d) · `--mutasyon-yer-imi-denetim` (üretim sonrası yer imi sayımı uyarmaz → P9) · `--mutasyon-stderr` (`build_doc_pdf.to_pdf` rc 0'da stderr'i yutar → S7; bu kip `build_doc_pdf.py` metnine uygulanır) · bug-gate 2. tur 2026-10-14: `--mutasyon-viewport` (viewport sorgusu ekran `matchMedia`'sıyla karara bağlanır → P7e sessiz geçiş) · `--mutasyon-belirsiz-taban` (belirsiz grubun seçicisiz `@page`'i tabanı ezer, yalnız tek dal → P7g) · 2. re-gate 2026-10-14: `--mutasyon-viewport-dar` (`VIEWPORT_OZELLIK_RE` → `/(?:width)/i` → P7h1-5) · `--mutasyon-yayilim-sayfa|-media|-supports|-layer|-import` (belirsizlik o kabuğun içine yayılmaz → YALNIZ P7g-<kabuk>) · `--mutasyon-okunamayan-sayfa` (okunamayan `<link>` sayılmaz → P7k1-2, dolaylı P10; 3. turdan beri P7k5/P7f-alt de — alternate `<link>` da okunamayan sayfadır) · `--mutasyon-okunamayan-import` (okunamayan `@import` sayılmaz → P7k3-4) · `--mutasyon-okunamayan-durdu` (sayılır ama DURDU yok → P7k1-4) · `--mutasyon-muhafazakar-etiket` (`(muhafazakar)` koşulsuz basılır → P10) · 3. tur 2026-10-14: `--mutasyon-baski-sayfa-okunur` (medyası uymayan sayfa yine okunur, okunamayan sayılır → P7c-link) · `--mutasyon-baski-import-okunur` (aynısı `@import` için → P7c-import; ikisi gate mutantlarının birebir metni) · `--mutasyon-alternatif-atla` (rel'inde `alternate` olan sayfa okunmadan atlanır → P7k5 sessiz geçiş + P7f-alt) · `--mutasyon-adopted` (`adoptedStyleSheets` taranmaz → P7j) · Issue #360 (2026-10-19 / 27): `--mutasyon-alt-ic` (eşik altbilginin sayfa altına uzaklığını saymaz → P11a-d + P12c + P13a/b/d; 2026-10-19 ölçümü, P13e/f ve P14d eklenmeden önce) · `--mutasyon-altbilgi-yalitim` (altbilgi belgenin kendi sayfasında ölçülür → P12a-d) · `--mutasyon-uzunluk-yalitim` (`@page` uzunluğu body'deki düz div'le ölçülür → P13a/b/d + P13e) · `--mutasyon-uzunluk-kok-font` (`:host` kökün yazı tipini miras almaz → P13c + P13e + P13f) · `--mutasyon-uzunluk-satir-yuksekligi` (iç div yalnız yazı boyutunu miras alır → P13f) · `--mutasyon-eski-pdf` (PDF yazmadan çıkışta uyarı yok → P14a-b).
- ⛔ **`@page` hangi koşulda UYGULANIR (ölçüldü 2026-10-12):** betik `emulateMedia("screen")` ile basar ⇒ `@media print{@page{}}` ve `<style media="print">` UYGULANMAZ; `@media screen|all`, `@supports`, `@layer`, `@page :first` UYGULANIR. Ölçüm yöntemi: bayraksız PDF'te ilk metin bloğunun y'si (uygulanan `margin:0` → 11.8 pt, JS margin → 50.8 pt). `altBoslukOlc` bu tabloyu `matchMedia`/`CSS.supports` ile izler; `@page` içi `@bottom-*` kenar kutuları ve özgüllük modellenmez (sınır).
- ⛔ **Viewport'a bağlı medya sorgusu = MUHAFAZAKÂR (bug-gate 2. tur 2026-10-14, lider kararı):** Chromium baskıda `width/height/orientation/aspect-ratio`'yu `evaluate` anındaki ekran viewport'una (1280 px) göre DEĞİL, sayfa kutusuna göre değerlendirir (ölçüldü: A4 + JS margin 14/16/12/12 mm'de **704×1012 px**; belgedeki `@page` margin'i kutuyu değiştirmiyor; `device-*` = ekran, `resolution` = 1dppx) ⇒ `window.matchMedia` burada yanlış cevap verir. Kural: medya metni `width|height|aspect-ratio|orientation|resolution|pixel-ratio` içeriyorsa grup "belirsiz", içindeki her `@page` (seçicisiz de) en küçüğe katılır ⇒ DURDU + `VIEWPORT'A BAGLI … (muhafazakar)`, kaynak etiketi `@media~(…)`. **SINIR (bilinçli):** baskıda UYGULANMAYAN viewport sorgusu da (`(min-width: 1000px)`, `print and (max-width: …)`) margin'i küçükse DURDU verir; baskıda uygulanan ama daha büyük değer veren ya da sırada sonraki koşulsuz kuralca ezilen viewport sorgusu da DURDU verir (iki dalın en küçüğü alınır) — ölçülen iki örnek: `@page{margin:0} @media (max-width:900px){@page{margin:20mm}}` ve `@media (max-width:900px){@page{margin:0}} @page{margin:20mm}`, ikisinde de baskıdaki margin 20 mm (taban ilk y 73.1 pt). Sahte ama yüksek sesli; çare: `@page`'i sorgudan çıkar ya da bayraksız üret. Baskı kutusu modelleme (iframe + ±px ızgara) REDDEDİLDİ (yeni arıza yüzeyi).
- **Belirsizlik iç gruplara YAYILIR (2. re-gate 2026-10-14):** belirsiz bir stil sayfası/`@media`/`@import` içindeki `@media screen`, `@supports`, `@layer`, iç `@import` de belirsizdir. Vektör deseni (P7g-<kabuk>): `@page{margin:0}` + baskıda UYGULANMAYAN `(min-width: 1000px)` kabuğu içinde `@page{margin:20mm}` — yayılım kesilirse araç rc 0 `20.0mm` der, baskıdaki margin 0. `data:` URL'li `@import` OKUNUR (ölçüldü) ⇒ `@import` mirası iç içe `data:` import ile ölçülür (dış import'un medyası belirsiz, iç import medyasız).
- **M1 — özellik listesi çivili (P7h1-5):** `orientation: portrait` · `max-aspect-ratio: 1/1` · `min-height: 900px` · `max-resolution: 1dppx` · `-webkit-max-device-pixel-ratio: 1`, hepsi baskıda UYGULANIR (yer gerçeği). İlk üçünde listeden düşürme SESSİZ GEÇİŞTİR (ekran 1280×720 ≠ baskı kutusu 704×1012). `resolution`/`pixel-ratio`'da baskı = ekran (1dppx; ölçüldü: `max-resolution: 1dppx` uygulanır, `min-resolution: 2dppx` ve `-webkit-min-device-pixel-ratio: 2` uygulanmaz) ⇒ düşürme sonucu DURDU'da bırakır, yalnız `~` etiketini ve kapsam sayısını bozar — vektör bunu çiviler.
- ⛔ **Okunamayan stil sayfası / `@import` = muhafazakâr DURDU (2. re-gate 2026-10-14, lider kararı):** `file://` belgeden `<link href=…>` ve `@import url(…)` ile gelen sayfanın `cssRules`'ı `SecurityError` atar (ölçüldü) ⇒ `@page` görülemez. Eski sürüm sessizce atlayıp js-margin diyordu (4 vaka: `<link>`, `<link media="(max-width:900px)">`, `@import url()`, `@import url() (max-width:900px)` — kural baskıda uygulanırken rc 0 `16.0mm`). Şimdi: `[DURDU] … stil sayfasi okunamadi (N kaynak: …), @page margin'i OLCULEMEDI`, exit 2. Medya türü uymayan (`media="print"`) sayfa okunmadan atlanır (DURDU yok). **Sahte DURDU (bilinçli, yüksek sesli):** var OLMAYAN dosyaya `<link>`/`@import` da aynı hatayı atar (ölçüldü) ve okunamayan sayfanın margin'i yetse bile DURDU verilir. Çare: stili `<style>` içine göm (bugünkü tüketiciler `build_doc_pdf`/`build_kd_pdf` böyle yapar). **3. tur kontrol vektörleri (P7c-link / P7c-import):** `<link media="print" href=sifir.css>` ve `@import url(sifir.css) print` baskıda UYGULANMAZ (taban ilk y = `y_kontrol`) ⇒ rc 0 + `okunamayan … 0`; okunmadan atlama mantığı artık çivili (gate'in iki mutantı 39/39 yaşıyordu).
- ⛔ **Stil sayfası kümesi (title) seçimi MODELLENMEZ = bilinçli sahte DURDU (3. tur 2026-10-14, lider kararı; ÖLÇÜLDÜ):** Chromium `<link rel="alternate stylesheet" title=…>`'ı `document.styleSheets`'te tutar ve `disabled` = **false** der (uygulanmadığını CSSOM söylemez; `<link disabled>` ise listede hiç yoktur). Uygulanmayan küme sayfası okunur ⇒ `@page`'i küçükse ya da okunamıyorsa sahte DURDU. Ölçülen sahte vakalar (taban ilk y = `y_kontrol`): başlıklı/başlıksız alternate (`file://` ve `data:`), büyük harfli `ALTERNATE`; ayrıca iki farklı `title`'lı `rel="stylesheet"`'in ikincisi (`title=t1` 20 mm + `title=t2` 0 → baskıda 20 mm). **Rel/title'a bakıp atlamak YANLIŞ:** `<meta http-equiv="Default-Style" content="alt">` alternate kümeyi seçer ⇒ kural baskıda UYGULANIR (taban 16.1 pt) ⇒ naif atlama sessiz geçiş olurdu (P7k5 + `--mutasyon-alternatif-atla`). Doğrusu HTML tercih edilen küme algoritmasını modellemek — reddedilen iframe/ızgara ile aynı sınıf yeni modelleme yüzeyi. P7f-alt bedeli çiviler. Çare: tek küme kullan ya da bayraksız üret.
- ⛔ **`document.adoptedStyleSheets` TARANIR (3. tur 2026-10-14; ÖLÇÜLDÜ):** JS ile benimsenen sayfanın `@page`'i baskıda UYGULANIR (adopted `@page{margin:0}` → taban 16.1 pt; adopted içi `@media screen` ve `media: '(max-width: 900px)'` da UYGULANIR; `media: 'print'` ve `disabled: true` UYGULANMAZ). Eski sürüm hiç gezmiyordu (rc 0 `16.0mm (js-margin)`, sessiz). Şimdi aynı medya/belirsizlik mantığıyla gezilir, iz öneki `adopted>` (ör. `css-adopted>@page`). **Seçicisiz `@page`'leri tabanı EZMEZ, en küçüğe katılır** (muhafazakâr): kaskatta belge sayfalarından sonra geldikleri modellenmez ⇒ `<style>@page{margin:0}</style>` + adopted 20 mm (taban 73.1 pt = 20 mm) sahte DURDU kalır — bugünkü sonuçla aynı, gevşetme yok. **Shadow root'lar TARANMAZ** (ölçülemedi ≠ temiz). Vektör P7j + `--mutasyon-adopted`.
- **Kapsam beyanı (ALTBILGI satırı):** `medya N sorgu, M viewport'a bagli[ (muhafazakar)] | okunamayan stil sayfasi/import K | adoptedStyleSheets A | shadow root TARANMADI` (taranan yüzeyler: `document.styleSheets` + `document.adoptedStyleSheets`; 3. tur). `(muhafazakar)` yalnız M > 0 VE K = 0 iken basılır (0 sorguda muhafazakârlık yoktur; okunamayan varken ölçüm eksiktir) — P10 ölçer; ayrım yalnız bu satırda yapılır (DURDU mesajları da "(muhafazakar" taşır).
- **Yer gerçeği önkoşulu (P7b/P7c/P7e/P7f/P7g + 2. re-gate: P7g-<kabuk>/P7h1-5/P7k1-4; vektörler 4 iş parçacığında paralel koşar):** her vektörün HTML'i taban betikle bayraksız da basılır; ilk blok y'si `@page`'siz kontrol (`y_kontrol`) ya da `@page{margin:0}` (`y_sifir`) ile eşleşmeli (±0.5 pt; ikisi 10 pt'den fazla ayrık olmalı). Önkoşul tutmazsa vektör FAIL — Chromium davranışı değişmiştir, aracın kararı tek başına kanıt sayılmaz. P7f'nin önkoşulu SINIR'ın kendisini ölçer (kural baskıda uygulanmıyor ⇒ DURDU sahtedir).
- **Yer imi sayımı:** `--yer-imi` üretimden sonra PDF'in ham baytındaki `/Type /Outlines … /Count N`'i okur (Chromium/Skia `ObjStm` yazmıyor — ölçüldü; `ObjStm` görürse `OLCULEMEDI` basar). 0 ya da başlık sayısından farklı ⇒ stderr `⚠ UYARI`, çıkış kodu değişmez.
- ⛔ **P5'in ölçtüğü tuzak:** Chromium yer imi başlığını yerleşim metninden üretir; satıra kayan başlıkta kayma boşluğu düşer. `aria-label` etkisiz (2026-10-12 denendi). Örnek md'deki uzun h1 bu yüzden kasıtlı.
- **Eski doküman yeniden üretilirken bayrak KULLANILMAZ** (md5 değişir, `check_doc_artifact_md5` işaretler) — bayrak yalnız yeni üretimler için.
- ⛔ **Eşik altbilginin sayfa altına uzaklığını sayar (Issue #360, 2026-10-19; ÖLÇÜLDÜ):** gereken = `ALTBILGI_ALT_IC_MM` (5.3) + altbilgi yüksekliği + pay 2 ⇒ bugünkü şablonla **11.3 mm**. Chromium footerTemplate'i alt boşluğun boyundan bağımsız, sayfa altından sabit yükseklikte çizer (8 pt altbilgi metin kutusu alt 5.34 / üst 9.09 mm; `@page` alt 6/18/30 mm'de aynı). Sabitin yeniden ölçüm tarifi `html_to_pdf.js` içindeki `ALTBILGI_ALT_IC_MM` yorumundadır; **yalnız Windows + msedge 155'te ölçüldü, Linux/Chrome ÖLÇÜLMEDİ**. P11a-d yer gerçekli: eşiği sökülmüş kopya (`js_esiksiz`) aynı HTML'i basar, dipteki "SON SATIR" ile "Sayfa 1 / 1" metin kutuları arası aralık ölçülür (6 mm −3.17 · 9 mm −0.26 · 11 mm +1.86 · 12 mm +2.92). Chromium sürümü değişip aralıklar kayarsa vektör FAIL verir — aracın kararı tek başına kanıt değildir.
- ⛔ **Ölçüm elemanları belge CSS'inden YALITILIR (Issue #360 + kardeşi):** altbilgi yüksekliği AYRI boş sayfada (`p.context().newPage()` + `setContent`) ölçülür. Issue'nun önerdiği gölge kök + `:host{all:initial !important}` ÖLÇÜLDÜ, YETMEDİ (ata `html{zoom:0.2}` → 0.79 mm, `*{display:none !important}` → 0). PDF'teki gerçek altbilgi kutusu belge CSS'inden bağımsız 3.75 mm (padding/zoom/yazı boyutu saldırılarında aynı). `@page` uzunluğu (`uzunlukMm`) kökün (html) çocuğu olan gölge kökte ölçülür; baskı ÖLÇÜMÜ: `em`/`rem` KÖK yazı boyutuna göre çözülür (`2em` + `body{font-size:30px}` → baskıda 8.5 mm, eski araç 15.9), `html{zoom}` margin'i ölçekler, `body{zoom}` ölçeklemez. Gölge kök ve iç div iki katmanda da `font:inherit` taşır, `font-size:inherit` DEĞİL (bug-gate 2026-10-27, ÖLÇÜLDÜ). Yalnız yazı boyutu miras alınırsa satır yüksekliği ve yazı ailesi başlangıç değerine döner, `lh`/`ex`/`ch` yanlış ölçülür: `html{line-height:0.5}` + `3lh` için araç 14.3 mm sanıp rc 0 veriyordu; baskıda 6.0 mm ve altbilgi son satıra −4.2 mm biniyor (P13f). Bu vektör glif taşmasıyla 2 sayfa basar ⇒ `aralik()` `Sayfa 1 /` önekiyle arar. Belge zoom'u gölge köke sızmaz (`html > *{zoom:3 !important}` + 6 mm → 6.0 mm, baskı 5.8; vektörsüz ölçüm). P12a-d / P13a-f bu iki ekseni ayrı kiplerle çiviler: `--mutasyon-altbilgi-yalitim` · `--mutasyon-uzunluk-yalitim` · `--mutasyon-uzunluk-kok-font` (`:host` katmanı) · `--mutasyon-uzunluk-satir-yuksekligi` (iç div katmanı).
- **PDF yazmadan çıkış (DURDU exit 2 · ERR exit 1) + hedefte önceki dosya ⇒ stderr `⚠ UYARI: hedefte ONCEKI bir PDF duruyor …`; dosya SİLİNMEZ** (P14a-b). İki kontrol: P14c'de hedef yokken uyarı çıkmaz; P14d'de hedefte önceki PDF varken koşu başarılıysa uyarı çıkmaz ve dosya yenilenir. ERR yolu vektörle ölçülmedi (yalnız kod; tetiklemek tarayıcı hatası ister). Uyarının kapsamadığı çıkışlar: `[KULLANIM]` exit 2 ve modül düzeyindeki `require(playwright-core)` hatası (docstring).

## B76 — ATC toplu ayıklama (Q371①, `atc_toplu_ayikla.py` + `run_atc_check.atc_bulgulari`)

```
python tests/fixtures/atc_toplu_ayiklama/run.py        # 36/36 (SAP'siz, ~3 sn; R1 `requests` ister)
python tests/run_battery.py atc_toplu_ayiklama         # 12 kip DÜŞMELİ
```

- **Kipler:** `--mutasyon-satir` (parmak izine satır → F1/F2/G1) · `--mutasyon-kume-seti` (çoklu-küme → küme; F4) · `--mutasyon-kume-metin` (GUID'siz küme; C1) · `--mutasyon-uye-maske` (G2) · `--mutasyon-hedef-obje` (O1) · `--mutasyon-tavan` (T1) · `--mutasyon-zaman-ezer` (Z1 negatif) · bug-gate 2026-10-12: `--mutasyon-uye` (parmak izinden `name=` düşer → U1) · `--mutasyon-kayitli-iz` (kıyas JSON'daki eski ize güvenir → U3) · `--mutasyon-fallback-kod` (W1) · `--mutasyon-fallback-kiyas` (W2) · `--mutasyon-kosul` (kıyaslanabilirlik söker → Q1/Q2).
- ⚠ **Mutasyon tuzağı (ölçüldü):** satır numarasını MESAJA eklemek NO-OP'tur — parmak izi mesajdaki sayıları maskeler. Mutasyon `konum_coz`'daki üye satırına eklenir: `karsilastir` izleri JSON'dan değil konumdan YENİDEN hesapladığı için `zenginlestir`'e konan bir mutasyon kıyası ETKİLEMEZ.
- **Kıyas sözleşmesi:** `KIYAS EKSIK` + çıkış 1 ⇐ bir hedef koşamadı · kesilmiş olabilir · `worklist_parse_fallback` · iki raporun hedef kümesi / variant / tavan / muaf politikası farklı. `uye_kaymasi` = yalnız üyede (`name=`) ayrışan çözülen+yeni çifti — gerçek "A'da düzeldi C'de doğdu" da, birim başına TEK bulgu veren kontrollerin (Pretty Print) kayması da budur; araç ayırmaz (Pretty Print konumunun `name=` taşıyıp taşımadığı canlıda ÖLÇÜLMEDİ).
- **Canlı kabul (salt-okur, izinle):** `CLAUDE_PROJECT_DIR=<PROJE_KOKU> python scripts/atc_toplu_ayikla.py topla --obje class:<SINIF> --obje class:<KUCUK_KONTROL_SINIFI> --json a.json --csv a.csv` → hedef başına `[OLCULDU] … N bulgu`; sonra JSON'un konum/mesaj satırlarını kaydırıp `karsilastir` → çözülen 0 · yeni 0. Paket ölçeğinde ATC `runs` çağrısı senkron ve uzundur (lib 60 sn yetmedi) — `--zaman-asimi` varsayılanı 900 sn; 500 gelirse gövde `hata` alanında basılır, TEKRAR DENEME otomatik değildir.
- **Çıkış kodları:** 0 tamam · 1 hedef koşamadı · 2 kullanım · 4 kesilmiş olabilir (bulgu = tavan).

## B77 — xlsx yardımcısı (Q371②) + `parity_probe --diff` (Q371⑤)

```
python tests/fixtures/xlsx_yardimci/run.py             # 9/9 (openpyxl yoksa O1-O3+B1 ATLANDI; D1-D5 stdlib)
python tests/run_battery.py xlsx_yardimci              # 3 kip DÜŞMELİ
python tests/fixtures/parity_probe_diff/run.py         # 13/13 (~5 sn; B1 gerçek iki --no-doctor koşumu)
python tests/run_battery.py parity_probe_diff          # 4 kip DÜŞMELİ
```

- **xlsx kipleri:** `--mutasyon-taban` (rels tabanı yok sayılır → D1 + O1 okunamaz) · `--mutasyon-dis` (External korunmaz → D2) · `--mutasyon-sayi` (rakamlı değer sayı yazılır → O1).
- ⛔ **SAP `cl_fdt_xl` okunabilirliği bu reçetede ÖLÇÜLMEZ** — fixture `[ATLANDI] SAP` satırı basar. Ölçülen: yapısal ön koşul (mutlak iç hedef kalmadı). SAP ayağı yalnız kullanıcı onaylı bir SAP okuma turuyla doğrulanır.
- **parity kipleri:** `--mutasyon-zaman` (`_zaman` yok sayılmaz → D1) · `--mutasyon-olculemedi` (OLCULEMEDI fark sayılır → D5) · bug-gate 2026-10-12: `--mutasyon-kisa` (kıyas 110 karaktere kısaltılmış değerle → D9) · `--mutasyon-coklu` (çoklu-küme → küme → D11).
- ⛔ **`_kisa` YALNIZ ekrandadır** — kıyasta kullanılırsa ilk ~109 karakteri aynı, sonu farklı iki eleman "aynı" görünür (`… FAIL=0` ↔ `… FAIL=3`, ölçüldü). Kısaltılmış hâlleri eşit görünen +/- elemanlar ekrana TAM basılır.
- **parity çıkış kodları:** 0 fark yok · 1 fark · 2 girdi/biçim · 3 fark yok AMA ölçülemeyen alan var (temiz DEĞİL).

## B78 — Doküman içerik paketi (dış repo turu Part C): std 11/12 · L1b abap-clean-code · FS/entegrasyon şablonları · ATC/kuyruk-dikiş/ECC sayfaları · PATTERN #42

Doküman değişikliği — fixture yok. Koşum repo kökünden (worktree kökü):

```
python scripts/validators/check_instruction_budget.py --root .     # önce/sonra WARN sayısı aynı (yalnız CLAUDE.core çiftinden); yeni L1b dosyası ≤200 satır
python scripts/validators/check_id_uniqueness.py                   # DOC-FS-08 · DOC-TS-07/08 · DOC-CR-04..06 · BE-82/83 · C-RAP-BD-06 · DOC-TS-06 · PATTERN #42 tekil
python scripts/validators/check_rule_gate_coverage.py              # yeni checklist satırları var olmayan check_*.py adı taşımıyor
python scripts/validators/run_all_validators.py --quick
python tests/run_battery.py id_tekilligi fs_docstd itg_alan_dolulugu --precommit   # çapası bu dosyalara dokunan fixture'lar
```

- **Çapa grep'leri (her biri ≥1):** `PATTERN #42` + tetik satırı (lessons-learned) · `403 kimlik hatası DEĞİLDİR` (PATTERN #24) · `Küme sorgusu reçetesi` (howto-belge-canli-teyit-turu) · `Yeni skill ya da ajan ne zaman açılır` (ADR 0003) · `10.2 İş İstisnaları` + `10.3 Paralel İşleme` + `9.2a` (std 04) · `KDS-5` (kuyruk-dikiş) · `## 27. Türkçe metin` (coding-patterns) · `### 12.10 Git Bash yol dönüşümü` (known-errors).
- **Kimlik taraması (public çekirdek):** değişen/yeni dosyalarda tüketici proje adı, SID, host, kullanıcı, transport = 0. SID için sözcük sınırlı arama playbook/standards/decisions altında 0 dönmeli.
- **Satır sonu:** değişen mevcut dosyalar CRLF kalmalı (karışık 0); yeni dosyalar LF (index normalize eder).
- **FS özet sınırı yeniden ölçümü:** şablonu her bölümü dolu bir örnekle `python scripts/build_doc_pdf.py <md> <html>` + `node scripts/html_to_pdf.js <html> <pdf>` → sayfa sayısı ≤ 2 (2026-10-12: boş 1 · dolu 2). Biçim (CSS) değişirse sınır yeniden ölçülür.
- **PATTERN #42 probu** (Claude Code sürümü değişince): scratch'te üç klasör (exec · kabuk · olmayan yorumlayıcı), her birinde yalnız tek `PreToolUse` prob hook'u (işaret dosyası + `exit 2`); `claude -p "<echo iste>" --max-turns 3 --allowedTools "Bash(echo:*)" --debug-file <log>`; hüküm debug satırı + işaret dosyası + araç çıktısı birlikte. Beklenen (2.1.296): A/B engeller, C koşar.
- **Yayılım:** yeni `claude/rules/abap-clean-code.md` projelere `claude_overlay` fiziksel kopyasıyla iner (`/core-guncelle`); davranış-yüzeyi ⇒ merge sonrası `behavior_manifest.py generate` (lider). Yeni playbook/standards/şablon dosyaları tüketici `CORE-INDEX.md`'yi bayatlatır (`build_core_index.py` yeniden koşulur).

## B79 — `ix_doctor` K1 1f (Claude Code sürümü ↔ ölçülmüş taban) + 1g (hook yorumlayıcısı gerçekten başlıyor mu) — Q365①

```
python tests/fixtures/ix_doctor_surum_yorumlayici/run.py   # 32/32 (SAP/ağ yok, ~2 sn)
python tests/run_battery.py ix_doctor_surum_yorumlayici --kardes ix_doctor_ps_politika ix_doctor_kablolama ix_doctor_repo_mode --precommit
```

- **Eski-kod karşıtlığı:** `git show <taban>:scripts/ix_doctor.py > .tmp/_taban_ix_doctor.py` → `run.py --kaynak .tmp/_taban_ix_doctor.py` ⇒ **0/30** (çökme yok; C3 "fonksiyonlar yok" FAIL'i basar). Taban `6b6c11d`.
- ⛔ **Z SİLİNMEZ:** 1f/1g HİÇBİR vektörde FAIL üretmez (ADR 0019 — ölçüm aracı). `--mutasyon-fail` bunu çiviler.
- ⛔ **S6/S10/S11 SİLİNMEZ:** satırdaki rastgele sayı (node uyarısı, yol) ve tanımsız biçim sürüm SANILMAZ ⇒ ÖLÇÜLEMEDİ. `--mutasyon-gevsek-desen` tam-satır desenini serbest aramaya çevirir.
- ⛔ **Y4/Y5 prob, settings komutunun PATH ÇÖZÜMÜNÜ koşar** — `sys.executable`'ı değil (4d hook smoke'unun kör noktası). `--mutasyon-sys-executable`.
- ⛔ **Y8–Y10 ÖLÇÜLEMEDİ ≠ WARN:** python ailesi dışı yorumlayıcı (`-c` probu uygulanamaz) ve genişletilmemiş değişkenli yol (`${…}`/`$X`/`%X%`) SKIP + "ÖLÇÜLEMEDİ … temiz demek DEĞİL" basar; sahte "BAŞLAMIYOR"/"PATH'te YOK" üretmez (`--mutasyon-aile-yok` · `--mutasyon-degisken-yok`). Aile süzgeci ad tabanlıdır (`*python*`, `py`, `pyw` + `.exe/.cmd/.bat`); PATH'te YOK hükmü aileden ÖNCE ölçülür ve WARN kalır.
- **Sahte yorumlayıcı:** Windows'ta `.cmd` (CRLF, `exit /b <rc>`), POSIX'te `#!/bin/sh` + chmod 755; argümanları yok sayar.
- **C3 gerçek platform:** C3b yalnız Windows + `%LOCALAPPDATA%\Microsoft\WindowsApps\python3.exe` varsa koşar (GERÇEK Store yönlendiricisi, rc=9009); C3c yalnız `claude` PATH'teyse (CI'da atlanır — `[BILGI]` satırı).
- **Taban değişirse:** `CLAUDE_OLCULMUS_TABAN` yalnız yeni bir ölçümle (kaynağıyla) değişir; K2 tabana eşit vektörü `2.1.269`'a pinlidir — birlikte güncellenir.

## B80 — `team_setup` `.gitignore` yönetilen blok (Q365④) + `core-ci` Windows ölçüm işi (Q370①)

```
python tests/fixtures/team_setup_gitignore_blok/run.py   # 44/44 (SAP/ağ yok); 20 mutasyon kipi
python tests/run_battery.py team_setup_gitignore_blok --kardes gitignore_tam_satir init_project_iskelet team_setup_sablon_sapmasi team_setup_hook_kablolama shim_tazeleme b0_secim workflow_tetik_dupe parca_tamlik guard_f1_taban_failclosed --precommit
```

- **TASARIM (PR #326 sadeleştirme turu):** blok dosyanın BAŞINDA, proje satırları bayt-eş ve SONRA. Güvenlik iddiası gitignore kuralına dayanır (aynı dosyada son eşleşen satır kazanır) — çalışma zamanında ÖLÇÜM DÜZENEĞİ YOK. ⛔ Bloğu sona taşıyıp etkisini ölçerek telafi etmeye DÖNME: iki bug-gate turu üst üste sessiz gevşetme buldu (temsil yolu kaçağı · negasyon taşıma · global config bağımlılığı).
- **Eski-kod karşıtlığı:** `git show <taban>:scripts/team_setup.py > .tmp/_taban_team_setup.py` → `run.py --kaynak …` ⇒ 6b6c11d **0/2** (fonksiyon yok + W1); cad3a19 (ölçümlü önceki tasarım) **9/33** — D:K4b `keep-secret.zip` AÇILIR, M1 düşer.
- ⛔ **DEĞİŞMEZ ÜÇLÜSÜ (her `D:` vektörü ayrı):** ① projenin KENDİ satırlarında (blok çıkarılmış taban) IGNORE olan PROBE yollarından açılan 0 (`git check-ignore -v -n --no-index --stdin`) ② `[BOM] + [blok] + <taban>` — proje bölümü bayt-eş, blok yalnız başta ③ ikinci koşum bayt-eş. Mutasyonlar: `--mutasyon-blok-sona` · `--mutasyon-proje-degisir` · `--mutasyon-idempotens`.
- ⛔ **YALITIM:** fixture süreç ortamında `GIT_*` değişkenlerini temizler, `GIT_CONFIG_GLOBAL=os.devnull` · `GIT_CONFIG_NOSYSTEM=1` koyar, depoları `git init --template=` ile kurar (şablon `info/exclude` yok). Yalıtımsız koşum kullanıcının excludesFile'ını ölçüme katar. M1 tersini çiviler: global excludesFile varken blok bayt-eş (makineden bağımsız).
- ⛔ **G14 BOM:** BOM dosya başında kalmalı; blok önüne yazılırsa BOM ortaya düşer ve projenin ilk satırı başka bir desene döner (`--mutasyon-bom`: `benim-ozel.txt` AÇILIR).
- ⛔ **SINIR vektörleri SİLİNMEZ:** S1 — `.git/info/exclude`'un gizlediği README, bloktaki `!conn/README.md` ile açılır ⇒ "GÖRÜNÜR" WARN · S2 — bloğun dışladığı dizin altındaki proje `!x`'i git yeniden dahil EDEMEZ ⇒ IGNORE + "artık IGNORE" WARN. İkisi ölçülen sınırdır, kusur kaydı değil; KAPSAM satırı (KP, `--mutasyon-kapsam-yok`) ikisini her koşumda basar.
- ⛔ **G10 görünürlük:** blok sonrası yeni gizlenen izlenmeyen dosya "artık IGNORE" WARN'ında görünmeli (`--mutasyon-gorunurluk`).
- ⛔ **SINIR d — ÇERÇEVE (3. bug-gate turu):** değişmez ① projenin KENDİ satırlarına göredir, dosyanın o anki hâline göre DEĞİL. S3: bloğun ÜSTÜNDEKİ `!conn/x.env` (o anki hâlde IGNORE) blok başa taşınınca kazanır → AÇIK; S4: eski blokta olup şablonda olmayan satırın gizlediği yol açılır. Davranış bilerek değişmez; beklenen = "GÖRÜNÜR" WARN (d) + excludes nedenleriyle (eski blok varken); (d)'nin iki alt nedeni BAĞIMSIZ yazılır: (1a) yalnız eski blok başta DEĞİLKEN · (1b) şablondan çıkarılan satır — blok BAŞTA dururken de. S3 "(1a)"yı ister; S4'te eski blok BAŞTADIR ⇒ çıktı "başta değildi" öncülünü İÇERMEMELİ, "(1b)" + "şablondan çıkarılan" İÇERMELİ (gate-3 L1; eski metin `--kaynak <fe6a388>` S3+S4'te düşer, 42/44). S1'de (eski blok yok) (d) nedeni metne GİRMEMELİ. Kipler: `--mutasyon-gorunur-tek-neden` (S3/S4 düşer) · `--mutasyon-gorunur-hep-iki` (S1 düşer) · `--mutasyon-acilan-sus`. S5: projenin `!conn/.gmail_app_password`'u açık kalır (blok kapatmaz — KAPSAM'da yazılı).
- ⛔ **G7 bozuk işaret dört biçim:** çift başlangıç · ters sıra (`a\nSON\nx\nBAS\ny\n`) · yalnız başlangıç (1/0) · yalnız bitiş (0/1) — dördünde YAZILMAZ + BOZUK. Kipler: `--mutasyon-ters-isaret` · `--mutasyon-bos-isaret-ok`.
- ⛔ **Y/W yazma yolu:** Y1 GERÇEK salt-okunur — Windows'ta dosya özniteliği (os.replace PermissionError, geçici dosya YAZILMIŞ ⇒ temizlik ölçülür), POSIX'te dosya özniteliği os.replace'i DURDURMAZ ⇒ dizin 0o555 (geçici dosya hiç yazılmaz); koruma etkisizse (root/ACL) KURULAMADI. Y2 `os.replace` OSError enjeksiyonu her platformda temizlik dalını koşar. W2/W3 `main` uçtan uca: adım fonksiyonları kayıt tutucuyla değiştirilir (`--no-install --no-seed --no-plugins --no-smoke`), gitignore adımı başarısızken exit 0 + hookspath_core · hookspath_proje · sablon_sapmasi · _core_index_yenile koşmalı. Koruma iki katmanda ⇒ katman başına ayrı kip: `--mutasyon-yazim-yakalanmaz` (Y1/Y2/W2) · `--mutasyon-gecici-kalir` (Y2/W2 her platform; **Y1 yalnız Windows** — POSIX dalında dizin 0o555 ⇒ geçici dosya hiç doğmaz, unlink'i sökmek Y1'i düşüremez; Y2/W2 `os.replace`'i yamayla patlatır, geçici dosya her platformda YAZILMIŞTIR ⇒ kip hiçbir platformda yeşil kalmaz) · `--mutasyon-main-yakalanmaz` (W3). ⚠ SINIR: Y1 POSIX dalı (dizin 0o555) yerelde koşmadı; kanıt Linux CI `fixture` işidir (CI mutasyon kiplerini koşmaz ⇒ kipin POSIX davranışı kaynaktan türetildi, ölçülmedi).
- ⛔ **OL1 + KP:** `ls-files` zaman aşımı → "görünürlüğü ÖLÇÜLEMEDİ" (`--mutasyon-olculemedi-yok`). KP KAPSAM satırının HER ayağını (8 ifade: ① (a) metni · ② · ③ çerçeve · üst-dizin niteleyicisi · sır-negasyonu cümlesi …) beş koşum yolunda arar (`--mutasyon-kapsam-sinirsiz` · `--mutasyon-kapsam-cercevesiz` · `--mutasyon-kapsam-yok`).
- **3. tur sayıları (2026-10-14):** 44/44; 20 kip DÜŞER; önceki kod 2a906af 37/44; gate'in `.tmp` mutantları (eski kaynak kopyası, `--kaynak`) 34–37/44.
- **Gerçek proje kabulü (lider tekrar edebilir, YAZMADAN):** tüketici `.gitignore` + `project.yaml`'ını geçici bir `git init --template=` dizinine KOPYALA (global config yalıtılmış); yol korpusu = sabit sır yolları + projenin bugün IGNORE ettiği dosyalar (`git -C <proje> ls-files -o -i --exclude-standard`, salt-okur) + izli dosyalar (`git -C <proje> ls-files`); `team_setup.gitignore_senkron(<kopya>)` → açılan 0 · proje bölümü bayt-eş · ikinci koşum bayt-eş. Tüketici projeye yazma — blok ona bir sonraki `team_setup` koşusunda ulaşır.
- **Windows işi (Q370①):** `gh workflow run core-ci.yml --repo <ORG>/<REPO> --ref <dal>` → `windows` işinin süresi + sonucu; aynı koşuda `kapilar`/`fixture`/`gates` da koşar (Linux kıyası). PR koşusunda `windows` = `skipped` olmalı ve `gates` yalnız `kapilar`+`fixture`'a bağlı kalmalı (YAML ayrıştırmasıyla doğrula). Yerel temsilî ölçüm: `python tests/run_fixture_tests.py --parca 1/4 --parca-rapor .tmp/p1.json` → birim süreleri `fixture_sure_agirlik.json` (ubuntu) ile kıyaslanır.

## B81 — genericize uyarı desenleri (tenant host · transport no, WARN-FIRST) + `core_precommit --ref` / `--msg` (Q361 ② + Q365⑤, 2026-10-12)

```
python tests/fixtures/genericize_tenant_transport/run.py      # 71/71 (SAP/ağ yok, ~15 sn)
python tests/run_battery.py genericize_tenant_transport --kardes statusline_token_esikleri b0_secim z_obje_desen_kapsami genericize_muafiyet_satir_bazli worktree_blocklist tembel_desen sir_gate changelog_gate changelog_amend tohum_terfi_gorunurlugu tohum_govde_guncelleme olcum_yoklugu_sozlesmesi --precommit
python scripts/tests/test_commit_message_leak_gate.py         # 19/19 (B82a ile 17'den) — bloklayıcı yol değişmedi
python scripts/tests/test_pre_tool_guard.py ; python scripts/tests/guard_conformance.py
```

- **16 kip, 16'sı DÜŞMELİ** (tam liste: `run.py` mutasyon tablosu) (+ `--mutasyon-atif-muafiyeti-yok` → M7/M8 · `--mutasyon-atif-genis` → M9: muafiyet adrese bağlı kalmalı): `--mutasyon-sid-allowlist-bos` (N7/N8 + K1) · `--mutasyon-bolge-muafiyeti-yok` (N3·N16·N17) · `--mutasyon-ara-etiket-kosulu-yok` (A12–A14 · M14: Issue #357 öncesi filtre) · `--mutasyon-host-bas-sinir` (N4: `.` önekli sonek listesi) · `--mutasyon-host-bas-acili` (A10/A11: `<`/`{` geri-bakışa geri eklenirse sarmal içindeki somut host susar) · `--mutasyon-uyari-kablosuz` (W/R/M/C) · `--mutasyon-bloklayici` (uyarı `hatalar`a girer ⇒ W1/W3/C1 rc≠0) · `--mutasyon-token-basilir` (R4/M3) · `--mutasyon-msg-yorum` (`#` muafiyeti GERİ gelir ⇒ M2 `--msg` + R7 `--ref`) · `--mutasyon-atif-orta-genis` (M10) · `--mutasyon-bos-mesaj-temiz` (M11a–c) · `--mutasyon-mod-dislama-yok` (U1–U4). Çapa `count != 1` ⇒ exit 2 (KURULAMADI, kaçtı değil).
- **Bölge muafiyeti ara etikete bağlı (Issue #357, 2026-10-19):** ilk etiket bölge biçimli (`[a-z]{2}\d{1,3}(-\d{1,3})?`) olsa da ARA ETİKET varsa host tenanttır ⇒ uyarı (A12–A14 birim · M14 `--msg -` ayrı süreç); ara etiketsiz yalın bölge alanı sessiz (N3 · N16 · N17). Kip `--mutasyon-ara-etiket-kosulu-yok` (eski filtre) → A12·A13·A14·M14 düşmeli; `--mutasyon-bolge-muafiyeti-yok` → N3·N16·N17. Taban 71/71, 16 kip. Desen değişirse eşleşme SPAN'ının değişmediğini ayrıca ölç (eski/yeni `finditer` span kıyası takipli korpusta) — filtre düzeltmesi eşleşme kümesini değiştirmemeli.
- ⛔ **`#` satırı TARANIR (bug-gate 2026-10-12):** ÖLÇÜLDÜ — `-m` / `-F <dosya>` / `-F -` ile yazılan mesajda `#` satırı kayıtlı mesajda kalır ve `commit-msg` hook'u görür (varsayılan cleanup editörsüz `whitespace`). Git sürümü değişince ölçümü geçici bir repoda tekrarla (R7 bunu `git log -1 --format=%B` ile her koşumda yeniden doğrular: `kayitli#=True`). Muafiyeti geri getirmek = M2 + R7'yi bilinçli çevirmek.
- **statusline transport (T1–T6, `statusline_token_esikleri`):** desen SID'den bağımsızdır; T1 eski tek-SID biçimi regresyon çapası, T3/T4/T5/T6 FP çapaları. `--mutasyon` turunda M10 (tek SID'e geri sabitle → T2) + M11 (sınırsız → T3/T4) düşmeli. Örnek numaralar fixture'da PARÇADAN kurulur.
- ⛔ **S1–S2 SİLİNMEZ:** `sizintilari_bul` yeni desenleri İÇERMEZ. Bu, warn-first sözleşmesinin kendisidir — o fonksiyonu `pre_tool_guard` (yazım anı + commit mesajı + `gh` yayın) ve `seed_memory` de çağırır; desen oraya girerse ölçülmemiş FP üç kapıda birden BLOKLAR. Terfi = ayrı, kullanıcı onaylı karar (ADR 0019) + bu iki vektörün bilinçli çevrilmesi.
- ⛔ **Token basılmaz (W2 · R4 · M3):** uyarı çıkış kodunu değiştirmediği için iz düzeltilmeden kalabilir; `--all` CI'da her PR'da koşar ve günlük PUBLIC'tir ⇒ token basmak kapıyı sızıntı kanalına çevirirdi (muaf satırın `MUAF` satırıyla aynı gerekçe).
- **Allowlist ölçütü (K1–K2):** `ORNEK_SID` / `ORNEK_TENANT`'a bir değer eklemek o değer için uyarıyı KALICI susturur ⇒ gerçek bir sisteme ait olmadığı ölçülmeden eklenmez (`ORNEK_Z` ile aynı ölçüt). Bugünkü üyeler takipli korpusta yer tutucu olarak ölçülenlerdir; SAP demo SID'i olabilecek bir değer DOĞRULANAMADIĞI için alınmadı (uyarı olarak kalır).
- **Üç giriş noktası AYRI ölçülür:** staged (W1–W5) · `--all` (W6) · `--ref` (R1–R7: ağaç + commit mesajı) · `--msg` (M1–M11: dosya + stdin + boş girdi = rc 2 ÖLÇÜLEMEDİ) · gerçek `git commit` + `core.hooksPath` shim (C1–C2) · modlar birbirini dışlar (U1–U4: ikisi birlikte = `[KULLANIM]` rc 2, tarama yok). Bir yolun gördüğü desen diğerinin gördüğü anlamına gelmez.
- **Commit mesajı muafiyeti (`_ATIF_SATIRI`):** yalnız ajan atıf trailer'ı (ad Claude + üreticinin noreply adresi) tarama dışıdır; ölçüldü: muafiyetsiz `--ref <taban>` bu satırları `kimlik izi` sayıyordu (her ajan commit'inde var ⇒ uyarı körlüğü). Başka ad/adres taşıyan trailer TARANIR (M8/M9) — GitHub'ın squash'ta eklediği insan co-author trailer'ı bu yüzden bulgu olarak kalır.
- **Kapsam beyanı:** `[UYARI-DESENLERI] … N (tür sayıları)` HER koşumda basılır, `0 (bulgu yok)` dahil (W0/R5/M5 kontrol grupları bunu çiviler).
- ⚠ `scripts/git-hooks/pre-commit` HARİTA'da BİLEREK yok: satır eklemek o dosyayı fail-closed TAM'dan bu tek korpusa daraltırdı.
- **Korpus taraması (tekrarlanabilir ölçüm):** `python scripts/git-hooks/core_precommit.py --all` (repo kökünde) → `[UYARI-DESENLERI]` satırı. 2026-10-12 tabanı: 15 satır, hepsi `transport no` (Part A / lider dosyaları + sahipsiz bir örnek betik); bu dosyalar düzeltildikçe sayı düşer — sayıyı vektöre PİNLEME (bayatlar).

## B82 — Kimlik kalıntısı ölçümü: parola · tenant host · transport no (Q361 ①, 2026-10-12)

- **Ölçüm DEĞERİ YAZMADAN yapılır:** değer taban commit'ten (`git show <taban>:<dosya>`) bir betikle okunur, `git grep -F -c --untracked -e <değer> -- . ':!core' ':!.claude'` ile sayılır, ekrana yalnız `dosya:adet` basılır. Değeri komut satırına, reçeteye, rapora, commit mesajına YAZMA (yayın cache'lenir).
- **Varyantlar ayrıca sayılır:** tenant'ın kısa ilk etiketi · transport gövdesi (`K` + 6 rakam, SID'siz) · küçük harf. Gövde başka bir fixture'da SAHTE SID ile geçebilir — bu değer değildir, SID'e bak.
- **Kardeş:** aynı proje SID'iyle kurulmuş başka numaralar + f-string üreticileri (`<SID>K90{…}`) — SID tek başına kimlik izidir; numara değişse de sınıf aynıdır.
- **Fixture çevrimi:** bayt düzeyinde değiştir (satır sonu korunur), sonra `run_battery.py <fixture>` (taban + mutasyon). Mutasyon skorunun DEĞİŞMEDİĞİNİ ve düşen vektör kümesinin aynı kaldığını eski dosyanın `_run_taban.py` kardeş kopyasıyla kıyasla, kopyayı SİL.
- **Kabul:** üç değer için `git grep -F` = 0 (sahibi başka olan dosyalar hariç, raporda adıyla). Public geçmiş YENİDEN YAZILMAZ (kullanıcı kararı) — raporda not.

### B82a — `pre_tool_guard` commit-mesajı imza ayıklamasının DARLIĞI + tek kaynak (Part E kardeşi, 2026-10-12)

```
python tests/fixtures/git_imza_ayiklama_dar/run.py            # 19/19 (ağsız, ~6 sn)
python tests/run_battery.py git_imza_ayiklama_dar --kardes genericize_tenant_transport tembel_desen negatif_test_harness z_obje_desen_kapsami genericize_muafiyet_satir_bazli worktree_blocklist b0_secim --precommit
python tests/run_guard_fixture_tests.py                        # G 56/56
python scripts/tests/test_commit_message_leak_gate.py ; python scripts/tests/guard_conformance.py
```

- **Muaf olan YALNIZ ajanın üç satırı** (`genericize_common.AJAN_IMZA_SATIRI`): atıf trailer'ı · alfasayısal oturum kimlikli `Claude-Session` · sabit bağlantılı üretici satırı. Başka adres/ad taşıyan her trailer TARANIR (P1–P9). Tek kaynak: `core_precommit._ATIF_SATIRI` aynı çekirdeğin alias'ıdır, o uçta oturum/üretici satırı muaf DEĞİLDİR (muafiyet kümesini genişletmek = ayrı karar).
- **5 kip, 5'i DÜŞMELİ:** `--mutasyon-eski-desen` (eski geniş desen birebir → P1–P10) · `--mutasyon-muafiyet-yok` (→ N1–N3, N5, N6) · `--mutasyon-oturum-genis` (P7) · `--mutasyon-uretici-genis` (P8) · `--mutasyon-kopya-desen` (K2b). Çapa `count != 1` ⇒ exit 2.
- ⛔ **K1 SİLİNMEZ:** N vektörlerinin muafiyete BAĞLI olduğunun kanıtıdır (atıf satırı gerçek tarayıcıya tek başına `kimlik izi` olarak takılır). K1 düşerse N'ler bomboş yeşildir.
- **3. bağlam:** PowerShell yüzeyi + `-F <dosya>` / `--file=` + CRLF satır sonlu mesaj dosyası (P10/N5/N6) — satır satır eşleme `\r`'yi `\s*$` ile yutar.
- **Gerçek CLI negatif testi** (görünürlük canlı; payload'ı e-postayı PARÇADAN kuran bir betikle scratch'e yaz — core ağacına yazma, yazım-anı guard'ı reddeder): `python scripts/hooks/pre_tool_guard.py < payload.json` → ajan-dışı trailer rc 2 + `COMMIT-MESAJI SIZINTI GATE` · yalnız ajan satırları rc 0 · pozitif kontrol `git commit -F -` (heredoc'suz, fail-closed) rc 2. rc 0'da stderr'de `GIRDI-PARSE-EDILEMEDI` aranır (B0b).
- **Eski kod kıyası:** `git show <taban>:scripts/hooks/pre_tool_guard.py` → scratch `scripts/hooks/` (yanına GÜNCEL `genericize_common.py`) → `run_guard_fixture_tests.py --guard <kopya>` yalnız yeni blok vakasında, `guard_conformance.py --guard <kopya>` yalnız yeni bloklamali vakasında FAIL vermeli.
- **Korpus ölçümü (tekrarlanabilir):** `git log --all --format=%B` → `co-authored-by: claude` satırlarında dar desene uymayan sayısı (2026-10-12: 630'da 0). Sayıyı vektöre pinleme.

### B82b — yayın metninde `$(cat <<X … X)` çözümü + atıf adres maskesi + son çapalar (bug-gate turu 2, 2026-10-14)

```
python tests/run_battery.py git_imza_ayiklama_dar --kardes genericize_tenant_transport negatif_test_harness --precommit   # 38/38, 10 kip
python tests/run_battery.py genericize_tenant_transport --kardes git_imza_ayiklama_dar tembel_desen worktree_blocklist z_obje_desen_kapsami genericize_muafiyet_satir_bazli b0_secim --precommit   # 65/65, 15 kip
python tests/run_guard_fixture_tests.py                        # G 61/61
python scripts/tests/test_commit_message_leak_gate.py ; python scripts/tests/guard_conformance.py   # 24/24 · 73
```

- ⛔ **`komut`'a DOKUNMA:** `_komut_govdesi` komut-niyeti kurallarının girdisidir (heredoc gövdesi veri sayılır, komut değil). Yalnız iki yayın gate'i (commit mesajı · PUBLIC-PR) `_ikame_cozumlu_komut(ham)`'dan kendi komutunu türetir. Blast-radius ölçütü: `komut` tüketen 6 kural (0005-C · GH-HEDEF · inline aktivasyon · fiori deploy · npm install ×2) değişikliğe girmez.
- **`$(cat)` vektörü İMZA + `kimlik izi` + `FAIL-CLOSED` yok ölçer (`blok_tarandi`):** çözülemeyen ikame aynı imzayla FAIL-CLOSED blokladığı için yalnız imza bakan vektör gövdenin TARANDIĞINI ölçmez. İlk koşumda `--mutasyon-kirpik-komut` P14–P17'yi bu yüzden düşürmedi (yalnız N7 düştü).
- **Kip → düşen:** `--mutasyon-son-capa-yok` (gc `AJAN_IMZA_SATIRI` sonu) → P11/P12 · `--mutasyon-atif-bosalt` (ptg) → P13 · `--mutasyon-kirpik-komut` → P14–P16, P17b, P17c, N7 · `--mutasyon-pr-kirpik-komut` → P18–P20, N8 · `--mutasyon-cozulemez-gecer` → F1–F3. P17 (`<<-` + TAB kapanış) kirpik mutantında da geçer: `_HEREDOC` o biçimi hiç kırpmaz, ham metin taranır (beklenen).
- **Eşdeğer mutant (vektör UYDURMA):** `ATIF_SATIRI` son çapası (`\s*$`) F3 maskelemesinden sonra güvenlik açısından eşdeğerdir, çünkü satırın geri kalanı taranır. Guard tarafı tam eşdeğer: elle kurulan mutant kopyada `git_imza_ayiklama_dar` 38/38 kaldı. `core_precommit` tarafında yalnız KAPSAM sayacı fark eder: `--mutasyon-atif-son-capa-yok` → M12 (`adresi maskelenen 0`).
- **Komşu çapa bayatlığı (F3'ün yan etkisi, ölçüldü):** atıf dalı satırı boşaltmayı bırakınca `--mutasyon-msg-yorum` (`… or _ATIF_SATIRI.match(s)`) sessizce KAÇTI, çünkü `#` satırı yine taranıyordu. Çare: muafiyet ayrı bir boşaltma dalı olarak geri konur. `--mutasyon-atif-orta-genis` çapası `_ATIF_ADRES` ayrılınca KURULAMADI (0 kez bulundu). Atıf desenine dokunan her değişiklikten sonra iki fixture'ın TÜM kiplerini koş.
- **Gerçek CLI** (B0b; payload'ı e-postayı PARÇADAN kuran bir betikle `.tmp/`'ye yaz): `$(cat)` + ajan dışı trailer / düz e-posta / atıf ad bölümünde obje adı → rc 2 · meşru `$(cat)` commit ve meşru `--body "$(cat)"` PR → rc 0 · `$(sed …)` → rc 2 FAIL-CLOSED · `-F -` heredoc'suz → rc 2 (bilinen blok). Her rc 0'da stderr'de `GIRDI-PARSE-EDILEMEDI` ara. Private repoda `$(cat)` + e-posta rc 0 olmalı.
- **FP korpusu:** `git log --all --format=%B%x01` → mesajı ÖNCE `%x01`'den böl, sonra satırla. Satır satır bölünürse son satır `\x01` taşır ve `\s*$` çapasına uymaz, sonuç sahte "ajan satırı takıldı" olur (ölçüldü). Ajan satırlarında maskeli hâlde takılan 0 olmalı. Mesaj düzeyinde eski ve yeni blok kümesi aynı olmalı (2026-10-14: iki repoda 0 yeni aday).
- **Açık sınır (kapsam dışı, bilinçli):** `-m "$(cat dosya)"`, `-m "$(git log …)"` gibi heredoc'suz ikameler hâlâ değer metni olarak taranır; çıktıları ölçülmez. Çıplak `$` yalnız tırnaksız biçimde fail-closed olur.

### B82c — ilk sınırlayıcıda biten `$(cat)` gövdesi + literal işaret kaçışı + `gh api` yol hedefi (bug-gate turu 3, 2026-10-14)

```
python tests/run_battery.py git_imza_ayiklama_dar              # 49/49, 15 kip
python tests/run_battery.py genericize_tenant_transport        # 65/65, 15 kip
python tests/run_guard_fixture_tests.py                        # G 73/73
python tests/run_guard_fixture_tests.py --guard <taban-kopya>  # yalnız 10 yeni ayırt edici vaka FAIL
python scripts/tests/test_commit_message_leak_gate.py ; python scripts/tests/guard_conformance.py
```

- ⛔ **İkinci normalizasyon segment sınırını `_komut_govdesi`'nden FARKLI çizmez:** `_CAT_HEREDOC` gövdesi temperlidir (`(?:(?!^…\3$).)*?`). Bash heredoc'u İLK sınırlayıcı satırında bitirir; o satırdan sonra `)` gelmezse aralık eşleşmez ve olağan kırpma yoluna kalır. Her desen değişikliğinde "ilk `EOF` sonrası `echo)`" vektörü (P22–P25 · G R1/R2/R3/N11) koşulur. `--mutasyon-cat-heredoc-genis` tam bu dördünü düşürmeli.
- **Literal işaret kaçışı:** `_ikame_cozumlu_komut` ham metindeki `<HEREDOC-STRIPPED>` / `<HERESTRING-STRIPPED>` literalini normalizasyondan ÖNCE `\x00CATLIT<n>\x00`'a alır, `_ikame_degerlerini_coz` kararı verdikten sonra geri koyar. "İşaret ham değerde de var mı" kıyası SEÇİLMEDİ: değer listeleri hizalanamaz ve küme kıyası, başka bir değerdeki literal işaretle gerçek ikameyi maskeler. Bunu F5 ölçer (`$(sed)` + başka `-m`'de literal → FAIL-CLOSED kalmalı).
- **Çıplak `$`:** yalnız segment tırnaksız `$` ile bitiyorsa ikamedir (`_CIPLAK_DOLAR_SONU = \$\s*$`). `$`'dan önce boşluk ya da `=` aranmaz, bitişik `-m$(…)` de dahildir (turu 4 G4-1 düzeltmesi; bu turun deseni bitişik biçimi kaçırıyordu, bkz. B82d). `-m '$'` serbesttir (N12), tırnaksız `-m $(git log …)` FAIL-CLOSED kalır (F4). İki yönü iki kip ölçer: `--mutasyon-ciplak-dolar-genis` → N12 · `--mutasyon-ciplak-dolar-dar` → F4.
- **`gh api` hedefi YOLDAN:** `_gh_api_hedef_repo` uç token'ını (değer alan bayraklar atlanarak) okur. `repos/<ORG>/<REPO>` varsa görünürlük o repoya sorulur (`--repo` öneki), yol yoksa ya da `{owner}` yer tutuculuysa eski davranış korunur (GH-HEDEF bloklar). Kardeş: `_gh_api_yayin_mi` bayrak-önce biçimini (`gh api -X POST repos/…/issues`) yayın sayar.
- ⚠ **G korpusunda `gh api` vakası `esleme` ile ÖLÇÜLMEZ:** o mock hay METNİNDE "public" arar ve yoldaki repo adını kendisi okur (sahte-yeşil: HEAD guard'ında N19 `esleme` ile rc 2, gerçekte rc 0). `gh-sahte` kipi `_repo_public_mu`'yu gerçek bırakır, yalnız `gh repo view` alt sürecini taklit eder (repo argümanı yoksa private).
- **Kip → düşen (yeni):** `--mutasyon-cat-heredoc-genis` → P22–P25 · `--mutasyon-gh-api-yer-tutucu-acilmaz` → P21 · `--mutasyon-literal-kacis-yok` → N10, N11, P26 · `--mutasyon-ciplak-dolar-genis` → N12 · `--mutasyon-ciplak-dolar-dar` → F4 · `--mutasyon-cozulemez-gecer` → F1–F5. Eski kiplerin kümeleri genişler: `--mutasyon-kirpik-komut` + P25/N10/P26 · `--mutasyon-pr-kirpik-komut` + N11 (literal kaçış o yolda yaşar).
- **Gerçek CLI:** R1–R3/N11 rc 2 · N19/N20 (`cd`/`--repo` yok) rc 2 · `gh api` private yol rc 0 · `cd <public> && gh api repos/<private>/…` rc 0 (yol kazanır, lider onaylı daraltma) · `{owner}` rc 2 GH-HEDEF · FP14/R8/R6 rc 0 · `$(sed)`/`$(cat|tr)`/tırnaksız `$(` rc 2 FAIL-CLOSED.
- **Açık sınır (kapsam dışı):** `gh api graphql -f query='mutation{…}'` yayın sayılmaz (uç `graphql`, repo yolu yok). Bash `-F /c/…` POSIX yolu FAIL-CLOSED kalır (`-F` yolu `_win_yol`'dan geçmez).

### B82d — bitişik `-m$(` FAIL-CLOSED (bug-gate turu 4, 2026-10-14) · geri alınan iki yol · önceden var olan açıklar

```
python tests/run_battery.py git_imza_ayiklama_dar              # 57/57, 16 kip
python tests/run_battery.py genericize_tenant_transport        # 65/65, 15 kip
python tests/run_guard_fixture_tests.py                        # G 73/73
python scripts/tests/test_commit_message_leak_gate.py ; python scripts/tests/test_pre_tool_guard.py ; python scripts/tests/guard_conformance.py
```

- ⛔ **Muafiyet daraltmasında bitişik biçim de ölçülür:** `-m '$'` FP'sini kapatan desen önce `$`'dan önce boşluk/`=` istiyordu. Bu yüzden `-m$(…)` · `-am$(…)` · `-qam$(…)` · PowerShell `-m$(Get-Content …)` · `-m$((…))` FAIL-CLOSED'u atlıyordu. Eski genişliği sabitleyen vektör (F4) yalnız boşluklu biçimi taşıyordu. Vektörler: F6–F11 FAIL-CLOSED (sebep "komut ikamesi" metniyle doğrulanır, salt imza yetmez) · N13 `-m"$"` · N14 `-am'$'` geçer. Kipler: `--mutasyon-ciplak-dolar-bitisik` (eski desen) → F6–F11 · `--mutasyon-ciplak-dolar-dar` → F4 + F6–F11 · `--mutasyon-ciplak-dolar-genis` → N12–N14 · `--mutasyon-cozulemez-gecer` → F1–F11.
- **SINIR — Bash lehçesi (yer gerçeği, GNU bash 5.3.9(1)-release, Git Bash):** `$(` içinde sınırlayıcıyla BAŞLAYIP aynı satırda daha sonra `)` taşıyan satır da heredoc'u bitirir; satırın kalanı kabuk olarak koşar (uyarı basılır, komut koşar). Biten biçimler: `EOF)` · `EOF )` · `EOF\t)` · `EOFX)` · `EOF x)` · `<<-` + `\tEOF)`. Bitmeyenler: `)`'sız satır, boşluk girintili `  EOF)`, `$(` DIŞINDAKİ `EOF)`. ⚠ Guard bu lehçeyi **bilmez**: `_CAT_HEREDOC` ve `_HEREDOC` gövdesi yalnız `^EOF$` satırında durur (aşağıdaki geri alınan yol 1). Bu lehçeye dokunan her desen değişikliğinde probu yeniden koş: `.sh` dosyasına `x="$(cat <<'EOF'` / `ok` / `EOF)"` / `echo ORTA` yaz; `ORTA` basılıyorsa satır sınırlayıcıdır.
- **Denenen, geri alınan yol 1 (G4-2 → son gate G6-1, HIGH):** yayın yoluna `_KOMSUB_HEREDOC` ön geçişi eklendi (`_komut_govdesi(s, komsub=True)`, yalnız `_ikame_cozumlu_komut`'tan) ve `_CAT_HEREDOC`'a ikinci kapanış biçimi verildi. Ön geçiş yer tutucuyu koyarken başlık grubunu (`$(tr … <<'EOF'`) metinde bıraktı. Ardından `_HEREDOC` aynı başlığı yeniden eşledi ve bir SONRAKİ `^EOF$` satırına kadar yuttu. Gate ölçümü: `$(tr …)` / `$(sed …)` ikamesi + PR iz + sonda ikinci heredoc biçimindeki 5 vektörde (L1/L2/L3/L4/L6) main / `1f2860a` / `b37751f` rc 2, `3220955` rc 0. Bash gizlenen komutu koşturur. ⛔ Ders: bir normalizasyona eklenen ön geçiş, ardından gelen geçişin GİRDİSİNİ değiştirir. İki geçişin bileşimi ayrıca ölçülmeden güvenli sayılmaz.
- **Denenen, geri alınan yol 2 (G4-3 → son gate G6-2, LOW):** `_GH_ADLARI` + `_GH_API_DALI` regex'i, `_yayinlanan_metin`'in api dalını seçmek için. Regex komut KONUMUNA bakmıyordu: başlıkta ya da notta `gh.exe api` metni geçince api dalı seçildi ve `--body-file` / `--notes-file` okunmadı. Gate ölçümü: B1 (`gh pr create --title 'gh.exe api …' --body-file <iz>`) ve B4 (`gh release create --notes 'bkz gh.exe api' --notes-file <iz>`) main / `1f2860a` / `b37751f` rc 2, `3220955` rc 0.
- **Geri almanın kapanış ölçütü** (gate'in iki harness'ı yeni guard kopyasıyla; parse-fail 0, istisna 0): bg6 (25 vektör) — L1/L2/L3/L4/L6 ve B1/B4 rc 2 · `b37751f`'e göre fark 0 · `1f2860a`'ya göre gevşeme yalnız C1/C2 (onaylı a) · main'e göre gevşeme 0. bg4 (63 vektör) — `b37751f`'e göre gevşeme 0 · `1f2860a`'ya göre gevşeme yalnız A5/A5b/L9 (onaylı a) + K1o/K1o2/K1d/K1e (onaylı b) · main'e göre gevşeme yalnız K1o/K1o2/K1d/K1e (onaylı b).
- **Önceden var olan açıklar** (main / `1f2860a` / `b37751f` üçünde de rc 0; bu turda kapatılmadı, kapanış listesinde):
  - `$(…<<EOF…EOF)` lehçesi: `$(` içinde `EOF)` satırı heredoc'u bitirir, guard gövdeyi sonraki `^EOF$` satırına uzatır ve aradaki segmenti taramaz (bg4 H4b · bg6 L7, L7c, L8).
  - `gh.exe api` gövdesi: api dalı yalnız `gh\s+api` ile seçilir ⇒ `/usr/bin/gh.exe api repos/<public>/issues -f body=<iz>` gövdesi okunmaz (bg4 K2k).
  - L5: `<<-` + TAB'lı kapanış ve aynı adlı ikinci heredoc (`$(tr a b <<-EOF … \tEOF\n)` + PR iz + `cat <<EOF … EOF`).
  - B5: `gh.exe pr create --repo <public> --body <iz>` yayın komutu olarak tanınmıyor.
  - B6: `gh api repos/<public>/issues -F body=@<dosya>` dosya gövdesi okunmuyor.
  - C4: `git commit -m "$(cat <dosya>)"` (tırnaklı, heredoc'suz ikame) dosya içeriği okunmuyor.
- **Açık sınır (kapsam dışı, kapanışta lidere sunulan liste aynen):** `-m x$(…)` · tırnaksız backtick · `$VAR`/`${VAR}` · `-b$(…)` bitişik (`_arg_deger_kisa` boşluk ister) · `--input` · graphql · `command gh` · `-i` kümeli `gh api`.

### B82e — hedef repo METİNDEN çözülmez: sızıntı gate'lerinde aday birleşimi + GH-HEDEF açık hedef token'dan (repo-maskeleme turu, 2026-10-14)

```
python tests/fixtures/guard_hedef_maskeleme/run.py             # 203/203 (5. tur), ağsız, <1 sn (tek alt süreç)
python tests/run_battery.py guard_hedef_maskeleme --kardes git_imza_ayiklama_dar --precommit   # 35 kip, 35'i DÜŞMELİ
python tests/run_guard_fixture_tests.py                        # G 73/73
python scripts/tests/test_commit_message_leak_gate.py          # 25/25 (DISPATCHER + PR_DISPATCHER davranışsal)
python scripts/tests/test_pre_tool_guard.py                    # 12 senaryo
python scripts/tests/guard_conformance.py --project <tüketici-proje-kökü>   # project.yaml'lı kök şart
python tests/fixtures/guard_hedef_maskeleme/gh_bayrak_uret.py > tablo.txt   # tablo tazeliği (aşağıda)
```

- ⛔ **Eski adayı birleşimden ÇIKARMA:** `_hedef_public_mu`'nun ilk sorgusu main'in birebir `hay`'idir. Bu, "main'e göre gevşeme 0"ın yapısal garantisidir. Aynı zamanda PATTERN #12 sigortasıdır: token görüşü kelime/segment sınırını eskisinden farklı çizerse sonuç en fazla daha çok tarama olur. Çıkarmak mevcut FP'leri kaldırır, yani ⚠GEVŞETMEdir (`--mutasyon-eski-aday-yok` → K11/K13/K14).
- **Blok vektörü SIZINTI taramasını ölçer:** `blok` kontrolü imza + sentinel bulgu türü (`yapay-kategori`) ister ve `FAIL-CLOSED` / `gorunurluk-sorulamadi` bulunmamasını şart koşar. Görünürlük sorulamadığında da aynı imzayla bloklanır; o durumda yalnız imza bakan vektör maskelemeyi ölçmez.
- **Görünürlük taklidi iki eksenlidir:** repo argümanı "public" içeriyorsa public, argüman yoksa cwd dizin ADI "public" içeriyorsa public. `run_guard_fixture_tests` `gh-sahte` kipi cwd'yi bilmez (argümansız = private). Bu yüzden commit yolunun ②/③ vektörleri (cwd public, metinde private) orada kurulamaz, bu korpus ayrı durur. Geçici yol "public"/"private" ya da boşluk içerirse koşucu `[DOGRULANAMADI]` exit 2 verir.
- **Kip → düşen:** `--mutasyon-eski-tek-aday` → bütün M + T1 · `--mutasyon-eski-aday-yok` → K11/K13/K14 · `--mutasyon-gh-bayrak-adayi-yok` → M1e, M1g–M1i, M2b, M4*, K2/K15, T1 · `--mutasyon-kisa-r-yok` → M1e, M2b, M4–M4e, K11, H5/H6 · `--mutasyon-git-hedef-yok` → M5–M5d, K7 · `--mutasyon-tavan-yok` → T1 · `--mutasyon-ghhedef-metin` → H1/H2/H4/H5/H9/H13/H16, M4b · `--mutasyon-ghhedef-kume` → H7/H8 · `--mutasyon-ghhedef-bosluk` → H16 · `--mutasyon-ghhedef-buyuk-kucuk` → H4, H5, M4b · `--mutasyon-ghhedef-konumsal-metin` → H3.
- ⚠ **M1/M1b/M1c/M1d/M1f `gh-bayrak-adayi-yok`'ta DÜŞMEZ (beklenen):** proje kökleri public olduğu için bayrak adayı yokken cwd adayı yine public çıkar. Bu vektörler maskelemeyi ölçer. Bayrak token'ını ölçen vektörler, proje kökü private olanlardır (M1e, M1g–M1i).
- **main'e göre gevşeme ölçümü (tekrarlanabilir):** taban guard'ı `git show <taban>:scripts/hooks/pre_tool_guard.py` ile scratch `scripts/hooks/`'a al, yanına GÜNCEL `genericize_common.py` koy. E turu korpusunu (bg4 63 + bg6 25 vektör) iki guard'a ayrı alt süreçlerde koş. Ölçüt: taban rc 2 ↔ yeni rc ≠ 2 sayısı 0 olmalı. GH-HEDEF için `_gh_hedef_belirsiz` doğrudan kıyaslanır; farklı çıkan her komut ya gerçekten hedefsiz/metin hedefli (yeni BLOK) ya da bayraklı ⚠GEVŞETME (`-R<değer>`) olmalı. 2026-10-14: 88 vektörde 0 fark · 159 gh komutunda 151 aynı + 6 BLOK + 2 GEVŞETME. ↪ **5. turdan beri GEVŞETME kolu YOK** (bitişik `-R<değer>` GERİ ALINDI): farklı çıkan her komut main GEÇER → yeni BLOK olmalıdır; tersi bulunursa regresyondur.
- **gh lehçesi ağsız ölçülür:** `gh issue list -Rbadvalue` ile `-R badvalue` aynı `expected the "[HOST/]OWNER/REPO" format` hatasını verir (bitişik değer repo değeridir). `-tRbadvalue` ise `-t`'nin değeridir. Ağa çıkmadan biçim hatasında durur. `gh pr create --help` kullanılmaz, çünkü canlı guard GH-HEDEF ile bloklar; `gh help pr create` kullanılır.
- **Açık sınır (kapsam dışı, bilinçli):** `gh` komut konumunda değilse (tırnak içi, `bash -c "…"`, `command gh`, `gh.exe`) iki fonksiyon da eski metin desenine kalır. Değeri tam `org/x` olan bir bayrak (`gh repo edit --description org/x`) hâlâ konumsal hedef sayılır, çünkü değer alan bayrak kümesi modellenmez (eskisiyle aynı). `--title -R` gibi bayrak biçimli tek token değer de açık hedef sayılır. `git -C a -C b` birikimli yolu ayrı adaylar olarak sorulur. Boşluklu `cd "<yol>"` eskisi gibi proje köküne düşer. `GH_REPO=` ortam değişkeni aday değildir; GH-HEDEF bu biçimi zaten bloklar.
  - ↪ **2. turda değişen iki satır:** değeri tam `org/x` olan bayrak (`--description org/x`) artık konumsal hedef SAYILMAZ (B4, bayrak tablosu) · `--title -R` / `-t --repo org/x` biçiminde bayrağın DEĞERİ olan token açık hedef SAYILMAZ (F1h). İkisi de sıkılaşmadır.

**2. tur (bug-gate WARNING F1/F2/F3/P1 + apostrof) ve 3. tur (bitişik muafiyeti token'a bağlı) — 2026-10-14**

- ⛔ **gh bayrak tablosu ÜRETİLİR, elle yazılmaz.** `_GH_BAYRAK_TABLOSU` (`scripts/hooks/pre_tool_guard.py`) alt-komut başına iki alan taşır: değer ALAN bayraklar · değer almayan bayraklar (`<kısa>:<uzun>` ya da `<uzun>`). Üretim reçetesi:
  1. Komut: `python tests/fixtures/guard_hedef_maskeleme/gh_bayrak_uret.py > tablo.txt` (ağsız; yalnız `gh --version` + `gh help <grup> <alt>` koşar). Kaynak: yardım çıktısının FLAGS + INHERITED FLAGS bölümü; tip sütunu olan satır değer alır; `--repo`/`--help` tabloya yazılmaz.
  2. Çıktının ilk satırı `# gh version …`dur. Gövdeyi guard'daki sözlüğün içine yapıştır ve kod yorumundaki `kaynak: gh version …` satırını güncelle. stderr'deki "bayrak bulunamadi" uyarısı bayraksız alt-komutlar için normaldir (gh 2.96.0: `workflow enable/disable`, `repo deploy-key delete`).
  3. **Ne zaman yeniden üretilir:** gh sürümü yükseltildiğinde, `_GH_A`/`_GH_B` alt-komut kümesi değiştiğinde (üretecin `KOMUTLAR` sözlüğü aynı kümeyi taşır — ikisini birlikte güncelle) ya da meşru bir gh komutu "hedef repo ÇÖZÜMLENEMEDİ" bloğu aldığında.
  4. **Tazelik ölçümü:** üreteç çıktısını koddaki tabloyla karşılaştır (ast ile anahtar/alan eşitliği). 2026-10-14 ölçümü: gh 2.96.0, 39 anahtar, metin birebir.
  - **Bayatlık gevşeme ÜRETMEZ (lider koşulu):** tabloda olmayan alt-komut ya da tanınmayan bayrak/harf ⇒ `kesin=False` ⇒ GH-HEDEF blok + sızıntı gate'inde cwd aday kümesine katılır. Yeni gh bayrağı en fazla FP (blok) üretir. Vektörler U1/U2 · kipler `--mutasyon-tablo-disi-kesin` / `--mutasyon-bilinmeyen-bayrak-kesin`.
- ⛔ **Açık hedef üç frenle verilir (`_gh_acik_bayrak`):** ① pflag çözümlemesi `kesin` ② gerçek `--repo`/`-R` değeri boşluksuz ve küme değil ③ main'in metin deseni `_GH_A_ACIK` tutuyor YA DA gerçek token `bitisik` VE metinde birebir `-R<değer>` yazılı. ③ main'e göre gevşemeyi yapısal olarak onaylı tek biçimle sınırlar. 3. tur dersi: bitişik muafiyeti metin deseniyle (`-R[^\s=]` herhangi bir yerde) verildiğinde başlıktaki `-t '-Rx'` metni, başka biçimde verilmiş gerçek hedefin (`"--repo" org/x`, PowerShell ``--re`po``) freni açıyordu. Muafiyet, muafiyeti DOĞURAN token'a bağlanır. Vektörler B5/B6/B7 (BLOK) · B8 (`"-Rorg/x"` GEÇER, kontrol) · kip `--mutasyon-bitisik-metin-freni`. ↪ **5. tur: ③'ün "YA DA bitişik" kolu GERİ ALINDI** — üç fren artık VE ile bağlı: `kesin` VE gerçek değer (biçim `kume`/`bitisik` değil, boşluksuz) VE `_GH_A_ACIK`. B8 BLOK.
- ⛔ **Kabuk lehçesi iki kolda koşar.** Sızıntı gate'leri `_iki_lehce`: önce `eski` model (önceki davranış birebir), sonra aracın lehçesi (`bash` / `ps`). Eski kolu ÇIKARMA: yeni lehçe kelime/segment sınırını farklı çizerse main'in gördüğü bir bulgu kaybolur (PATTERN #12). GH-HEDEF segment kümesi de eski ∪ lehçe. Bash: tırnak dışı `\'` `\"` harftir (`\\` birim — Windows yolu `C:\\IX` eskisi gibi) · `$'…'` ANSI-C · çift tırnakta `\` yalnız `$ \` " \\` önünde kaçış. PowerShell: backtick kaçış · `''`/`""` harf · `\` hiçbir yerde kaçış değil.
- **Kablolama iki katmanda ölçülür:** `test_DISPATCHER_A_BAGLI` / `test_PR_DISPATCHER_A_BAGLI` — kaynak deseni (doğrudan ya da `_iki_lehce(lehce, <fn>, komut, ham)` çağrısı + `if sorun:` → imza → `return 2`) VE `main()` uçtan uca: casus fonksiyon çağrıldı mı, fonksiyon "" döndüğünde blok kalkıyor mu (karşı-olgu: blok başka kuraldan gelmiyor), temiz komut geçiyor mu. Fixture kipleri `--mutasyon-commit-kablosuz` / `--mutasyon-pr-kablosuz` aynı bağı korpus üzerinden ölçer. ⚠ Kaynak-regex testi tek başına refaktörde ya sessizce kırılır ya sessizce geçer (2. tur `_iki_lehce` refaktörü 24/24'ü 23/24'e düşürdü).
- **F3 platform dalı:** Windows'ta erişim hatalı yol `C:/Windows/System32/config/SAM` (WinError 5) ile ölçülür; POSIX dalı `chmod 0` dizinin altıdır ve root olmayan kullanıcıda EACCES verir. Fixture ön-sınaması `is_dir()` istisna atmazsa `[DOGRULANAMADI]` exit 2 verir (sessiz yeşil yok). POSIX dalı yalnız Linux CI'da ölçülür — Windows yeşili onu kanıtlamaz.
- **Kip → düşen (2./3. tur kipleri, ölçülen):** `--mutasyon-cozumleyici-r-yok` → H5, H6, B8 (+ `-R` hedefli M1e, M2b, M4*, K11 imza değiştirir) · `--mutasyon-ghhedef-bagimsiz-tarama` → F1c, F1d, F1h, P1, B5, B6 · `--mutasyon-ghhedef-eski-desen-yok` → B3, B5, B6, B7 · `--mutasyon-bitisik-metin-freni` → B5, B6, B7 · `--mutasyon-ghhedef-kume` → H7b · `--mutasyon-ghhedef-bosluk` → H17 · `--mutasyon-ghhedef-konumsal-metin` → H3, B4 · `--mutasyon-tablo-disi-kesin` → U1 · `--mutasyon-bilinmeyen-bayrak-kesin` → U2 · `--mutasyon-p1-cwd-yok` → P1L · `--mutasyon-yayin-token-yok` → Q2, Q3, Q6, Q10–Q13 · `--mutasyon-iki-lehce-yok` → Q1–Q4, Q6, Q10–Q13 · `--mutasyon-bash-kacis-yok` → Q1–Q3, F2a, F2b, F2d · `--mutasyon-ansi-c-yok` → Q4, F2c · `--mutasyon-ps-tirnak-ici-backtick-yok` → Q6, F2e · `--mutasyon-ps-tirnak-disi-backtick-yok` → Q13, B7 · `--mutasyon-yol-istisnasi-yakalanmaz` → F3, F3c · `--mutasyon-kisa-r-yok` → M6 · `--mutasyon-commit-kablosuz` → M2, M2c, M3*, M5*, K3, K6, K8, K14, Q1, Q4, Q5, F3, F3c · `--mutasyon-pr-kablosuz` → M1*, M2b, M4*, K1, K9, K11, K13, T1, Q2, Q3, Q6, Q7, Q10–Q14, M6 (P1L düşmez: gate'i doğrudan çağırır).
- ⚠ **Hiçbir kipte düşmeyen 22 vektör (ölçüldü, 3. tur):** K2, K4, K5, K10, K12, K15, K16, H7, H8, H10–H12, H14, H15, F1a, F1b, F1e–F1g, F2f, F2g, U3. İki sınıf: (a) KONTROL — sıkılaşmanın FP üretmediğini çiviler (K*, H10–H12, H14, H15, F2f PowerShell `'it''s'`, F2g Windows yolu, U3); düşmemeleri kaçış değildir. (b) ÇİFT KATMANLI — pflag çözümlemesi VE `_GH_A_ACIK` freni birlikte korur (F1a/F1b/F1e–F1g bayrak değeri `"--repo"`/`'-R'`; H7 `-dR` küme; H8 `-tRelease`); tek katman mutantı onları düşürmez. Her katmanın KENDİ vektörü vardır: pflag katmanı F1c/F1d/F1h/P1 · fren katmanı B3/B5–B7 · küme filtresi H7b.
- **1. tur kiplerinin güncel kümesi (3. tur ölçümü):** `--mutasyon-eski-tek-aday` → bütün M + T1 + P1L + M6 · `--mutasyon-eski-aday-yok` → K11, K13, K14 · `--mutasyon-gh-bayrak-adayi-yok` → M1*, M2b, M4*, T1, M6 (M1/M1b–M1d/M1f ARTIK DÜŞER: P1 düzeltmesinden sonra kesin gerçek hedef varken cwd aday eklenmez, mutant aday listesini boşaltınca yalnız eski private aday kalır) · `--mutasyon-git-hedef-yok` → M5–M5d, K7 · `--mutasyon-tavan-yok` → T1 · `--mutasyon-ghhedef-metin` → M4b, H1, H2, H4, H5, H7b, H9, H13, H16, H17, F1h, P1, U1, U2, B8 · `--mutasyon-ghhedef-buyuk-kucuk` → H4.
- ↪ Yukarıdaki 1. tur "Kip → düşen" satırı ve "M1/M1b/… DÜŞMEZ" uyarısı `gh-bayrak-adayi-yok` (K2/K15 artık düşmez, M1* düşer), `kisa-r-yok` (yalnız M6), `ghhedef-kume` (yalnız H7b), `ghhedef-metin`, `ghhedef-buyuk-kucuk` (yalnız H4) için BAYATTIR — güncel küme bu bloktaki listedir; bataryanın ham çıktısı `.tmp/battery/` altında kip başına `[FAIL]` satırlarıdır.
- **main'e göre gevşeme (3. tur ölçümü, tekrarlanabilir — yukarıdaki yöntem):** sızıntı yönü 202 vaka (E korpusu 88 + bu tur 114): main rc 2 ↔ yeni rc ≠ 2 olan 3 vaka, üçü de GH-HEDEF'te literal `-Rorg/x` (onaylı); sızıntı taramasında gevşeme 0. GH-HEDEF 204 gh'li komut: 185 aynı · main BLOK → yeni GEÇER 5 komut, hepsi literal `-R<değer>` (H5, M4b, B1, B8, B9) · kalan 14 fark sıkılaşma. Maliyet: `gh repo view` vaka başına en çok 2 (main 2, 1. tur 4). ↪ 5. tur: bu 5 komut main ile aynı (BLOK); güncel ölçüm aşağıdaki 5. tur bloğunda.
- **Lider canlı sondası W7 (`cd <public> && git commit -m 'bkz --repo <ORG>/<PRIVATE_REPO> temiz'`) rc 2 doğrudur:** mesajdaki private repo adı blocklist'teki kimlik izidir; main'in rc 0'ı Q373 kusurunun kendisidir (metindeki `--repo` hedefi private'a çeviriyordu). ⚠ Sonuç blocklist KEŞFİNE bağlıdır (env `IX_GENERICIZE_BLOCKLIST` → süreç cwd'sinin git-dir'i → proje kökü `.claude/`): guard'ı repo dışı bir konum/cwd'den koşan sonda isim listesini yüklemeyebilir ve aynı kodla 0 görebilir. İki sürümü karşılaştırırken ikisini de AYNI cwd ve ortamla koş.

**4. tur (bug-gate BLOCKER: kabuğun argüman saymadığı metin) — 2026-10-14**

- ⛔ **Kabuk gerçekliği ölçülür, varsayılmaz.** Lehçe modeline dokunan her değişiklikte iki prob yeniden koşulur: bash için `printf '[%s]' "$@"` sarmalayıcısı, PowerShell için yerel bir argv dökücü (`python argdump.py …` — gh gibi yerel komutun gördüğü argv). PS'te `$args` değil yerel komut kullanılır, çünkü guard'ın modellediği şey yerel komuta geçen argv'dir. Ölçülen gerçekler (GNU bash 5.3.9 · Windows PowerShell 5.1.26100):

  | Biçim | bash argv | PowerShell argv |
  |---|---|---|
  | `p x # -Rorg/x` | `[x]` | `[x]` |
  | `p a#b` · `p 'x'#y` · URL içi `#` | `[a#b]` · `[x#y]` · tek kelime | `[a#b]` · — · tek kelime |
  | `p x <# -Rorg/x #> y` | — | `[x][y]` (`x<#` bitişikse kelimedir) |
  | `p -t \ -Rorg/x` | `[-t][ -Rorg/x]` | `[-t][\][-Rorg/x]` (`\` kaçış değil) |
  | `p -t x <<< -Rorg/x` · `< ` · `> ` | `[-t][x]` | `<` ayrıştırma hatası (komut koşmaz) · `>`: `[-t][x]` |
  | `p -t a>f` (kelime ortası) | `[-t][a]` (yönlendirme) | `[-t][a>f]` (yönlendirme DEĞİL) |
  | `p -t 2>x -Rorg/x` · `p x2>y` | `[-t][-Rorg/x]` · `[x2]` | — |
  | `p a >#b` | sözdizimi hatası (komut koşmaz) | — |
  | yorum satırında apostrof + sonraki satır | 2. satır AYRI komut olarak koşar | aynı |

- **Model (yalnız `bash`/`ps` lehçesi; `eski` birebir):** `_kelimeler_ham` → kelime başı tırnaksız `#` segmentin kalanını keser · PS `<#…#>` atlanır · bash `\<boşluk|sekme|#|<|>>` harf · bash her tırnaksız `<`/`>` yönlendirme (önündeki tümü-rakam kelime fd), işlenen kelime ATILIR · PS yönlendirme yalnız kelime başında · işlenensiz operatör eskisi gibi TOKEN kalır (`2>&1` segmentleyicide `&`'de, `<(…)` `(`'de bölünür; atılsaydı `--body-file <(…)` değersiz kalıp FP olurdu). `_segmentler` lehçesi yorumu bilir (yorum metni segmentte kalır, içindeki tırnak/ayraç sınır çizmez).
- ⛔ **Bitişik muafiyeti token'ın KENDİ ham yazımına bağlıdır.** `_gh_bayrak_cozumle` bitişik `-R<değer>`i yalnız ham yazım `-R<değer>` içeriyorsa VE değer `[\w.:/-]+` ise `bitisik` etiketler. 3. turdaki "segmentte birebir" şartı yorum/işlenen/başlık metniyle sağlanıyordu (Y15–Y17); `-R\org/x` / `-R$REPO` ham yazımı kendi değerini içerdiği için geçiyordu (Y18/Y19). İkisi de main'de BLOK. ↪ **5. tur: GERİ ALINDI** — muafiyet kaldırıldı, ham yazım taşıması ve değer sınıfı ölü kod olarak silindi; `--mutasyon-bitisik-segment-metni` / `-deger-serbest` kipleri yok.
- **Vektörler:** Y1–Y12 (Bulgu-1, PowerShell 3. bağlam Y4/Y10–Y12) · Y15–Y19 tuzak + değer sınıfı · Y20/Y21 O3 bash `-R''org/x` / `-R"org/x"` (B7'nin bash eşdeğeri; main ve 0324d2b de BLOK) · Y22–Y25 G10 (main de GEÇİRİYORDU) · Y26 çok satır · Y27–Y32 KATMAN: sızıntı gate'i doğrudan (`Bash:pr-gate` / `PowerShell:pr-gate`), kök public, yorum/işlenen/`\ ` içindeki private hedef cwd adayını engellemez ⇒ gövde TARANIR · Y33 aynı girdinin `main()` ucu (GH-HEDEF önce bloklar) · YK1–YK25 FP kontrolü (brifin §5 listesinin tamamı + onaylı bitişik + yönlendirme + PS blok yorum sonrası gerçek argüman).
- **Kip → düşen (4. tur kipleri):** `--mutasyon-yorum-yok` → Y1 Y4 Y6 Y15 Y22–Y24 Y27 Y28 Y31–Y33 · `--mutasyon-ps-blok-yorum-yok` → YK25 (FP yönü; Y10 düşmez: kelime başı `<` işleci + `#` satır yorumu ikinci katman) · `--mutasyon-kacisli-bosluk-yok` → Y3 Y5 Y29 · `--mutasyon-bash-yonlendirme-yok` → Y2 Y7–Y9 Y17 Y25 Y30 · `--mutasyon-fd-yok` → Y9 · `--mutasyon-ps-yonlendirme-yok` → Y11 Y12 · `--mutasyon-segment-yorum-yok` → Y26 · `--mutasyon-bitisik-segment-metni` → Y15–Y17 · `--mutasyon-bitisik-deger-serbest` → Y18 Y19. ↪ 5. tur: kümeler değişti (bitişik vektörler artık hiçbir kipte açık hedef üretmez) — güncel liste 5. tur bloğunda.
- **Eski kiplerin 4. turda değişen kümeleri (ölçülen):** `bash-kacis-yok` + Y3 Y5 Y29 · `bitisik-metin-freni` + Y15–Y21 · `ghhedef-eski-desen-yok` + Y15–Y21 · `ghhedef-bagimsiz-tarama` → F1a–F1h, P1, B3, B5–B7, Y9, Y15–Y21 (bitişik freni artık çözümleyicide; mutant onu da atlar, F1a/F1b/F1e–F1g bu kipte ARTIK DÜŞER) · `ghhedef-konumsal-metin` + Y24 Y25 · `ghhedef-metin` + Y22 Y23 Y33 YK11–YK13 YK25 · `cozumleyici-r-yok` + YK11–YK13 YK20 YK25 · `eski-tek-aday` + Y27–Y32 · `iki-lehce-yok` + Y27–Y32 · `commit-kablosuz` + YK23 · `pr-kablosuz` + YK22 · `ps-tirnak-disi-backtick-yok` → yalnız Q13 (B7 ARTIK DÜŞMEZ: ``-R`org/x`` token'ı değer sınıfında reddedilir; B7'yi `bitisik-metin-freni` ölçer). Ham liste: koşum sonrası `.tmp/battery/guard_hedef_maskeleme-mutasyon-*.txt` `[FAIL]` satırları.
- **main'e göre gevşeme (4. tur):** Y/YK 56 vektör main / 0324d2b / yeni üçlü kıyas (in-process, `gh repo view` taklit): main BLOK → yeni GEÇER yalnız onaylı bitişik YK11–YK13, YK25. Geniş korpus (yukarıdaki yöntem, 202 sızıntı vakası + 204 gh'li komut) 3. turla BİREBİR (gevşeme yalnız 3 literal `-Rorg/x`; GH-HEDEF 185 aynı / 19 fark). ↪ 5. tur: YK11–YK13/YK25 main gibi BLOK; gevşeme 0.
- **Açık sınır (bu turda değişmedi, ölçüldü):** ① `\<satır sonu>` devamı modellenmez: `gh pr create -t x \` + yeni satırda `--repo org/x` main / 0324d2b / yeni üçünde de BLOK (önceden var olan FP) ② komuttan ÖNCE yönlendirme (`>out gh pr create -t x -b b`): `_KOMUT_BASI` regex'i komutu tanımıyor, üçünde de rc 0 — komut TESPİTİ sorunudur, ayrı kalem ③ bitişik olmayan biçimlerde main'in metin freni (`_GH_A_ACIK`) segment metnine bakar: gerçek hedef `"--repo" org/x` + yorumda `# --repo y` üçünde de GEÇER (gerçek hedef açık; main eşliği korunur) ④ PowerShell `--%` (ayrıştırmayı durdur) modellenmez; `--%` tanınmayan bayrak olduğundan çözümleme `kesin=False` ⇒ `gh pr create -t x -b b --% # -Rorg/x` üçünde de BLOK ⑤ `>|` ve `&>` operatörleri segmentleyicide `|`/`&`'de bölünür (önceden var): `--repo org/x … &> log` / `>| log` üçünde de GEÇER (FP yok), `… >| -Rorg/x` / `&> -Rorg/x` üçünde de BLOK.

**5. tur (GERİ ALMA: bitişik `-R<değer>` GH-HEDEF muafiyeti, kullanıcı zarar-kesme kararı) — 2026-10-14**

- ⛔ **Bitişik `-R<değer>` GH-HEDEF'te açık hedef DEĞİLDİR — GERİ ALINDI.** 4. tur bug-gate BLOCKER: muafiyet, kabuğun/gh'nin `-R` olarak yorumlamadığı token'larda da GH-HEDEF'i açıyordu (main rc 2 → 8d99edf rc 0). Üç alt-sınıf: (1) bash — Python `str.isspace()` 16 karakteri boşluk sayar, bash saymaz (NBSP, CR, VT, FF, `\x1c`–`\x1f`, NEL, U+1680, U+2000…U+200A, U+2028/U+2029, U+202F, U+205F, U+3000); (2) PowerShell 5.1 — CR deyim sonudur, akıllı tırnaklar tırnaktır; (3) PowerShell 5.1 boş argümanı DÜŞÜRÜR (argv dökümü: `-b "" -Rorg/x` → `[-b][-Rorg/x]`). Kullanıcı kararı: gevşeme sınıfında yeni açık çıkarsa yeni tur açılmaz, gevşeme geri alınır. ⚠ Bu muafiyeti yeniden açmak ⚠GEVŞETMEdir ve bu üç sınıfın kapandığının ayrı ayrı ölçülmesini ister (`--mutasyon-bitisik-geri-ac` 49 vektörü düşürür).
- **Sızıntı yönü DEĞİŞMEDİ:** bitişik değer `_gh_repo_degerleri` bağımsız taramasında ve pflag `repolar` listesinde aday kalır (fazla aday = yalnız daha çok tarama). KATMAN vektörü M4g (sızıntı gate'i doğrudan, kök private, `-Rorg/public-core`) TARANIR. main'de bu girdi TEMİZ geçiyordu (main `-R`yi tanımıyordu).
- **Vektörler:** GA-B (bash 16 karakter, `gh pr merge 5 --squash -b y<X>-Rorg/x`) · GA-B2–B5 (NBSP/CR kardeşleri: pr create, release delete, issue close) · GA-P1–P9 (PowerShell CR / NBSP / akıllı tırnak `“…”` `‘…’` karışık `‘…'` `'…’` alt-9 `„…“`) · GA-E1–E4 (PowerShell boş argüman `-b ""` / `--body ""` / `-c ''` / `--notes ""`) · GA-S1/S2 (bitişik tek gerçek hedef + başlıkta `-R y` / `--repo y` metni: main GEÇİRİYORDU → BLOK) · GA-K1–K3 kontrol (`--repo` / `-R ` / PS `--repo=` aynen GEÇER). Karakterler fixture kaynağında `\u` kaçışıyla yazılır. Beklentisi 0 → GH-HEDEF olanlar: H5, B8, YK11–YK13, YK25; M4b PR → GH-HEDEF.
- **Çift katmanın yeni üyeleri:** bitişik filtresi (`b not in ("kume", "bitisik")`) VE main metin freni (`_GH_A_ACIK`). Bitişik vektörlerin çoğunu iki katman birlikte tutar; tek katman mutantı onları düşürmez. Katman başına kendi vektörü: filtre → GA-S1/S2 (`--mutasyon-bitisik-filtre-yok`) · metin freni → B3, B5, B6 (`--mutasyon-ghhedef-eski-desen-yok`). Eskiden bitişik `-R` ile ölçülen model kiplerine `--repo` biçimli kendi vektörleri eklendi: fd → Y9b · PS yönlendirme → Y11b/Y12b · boşluk filtresi → H17b (`"--repo=org/x y"`; H17 artık bitişik filtresine de takılır) · PS blok yorum → YK26 (`<# not #> … --repo org/x` GEÇER).
- **Kip → düşen (5. tur, 35 kip, ölçülen; ham liste `.tmp/battery/guard_hedef_maskeleme-mutasyon-*.txt` `[FAIL]` satırları):** `bitisik-geri-ac` → M4b H5 B7 B8 Y15–Y21 YK11–YK13 YK25 GA-B(×16) GA-B2–B5 GA-P1–P6 GA-P8 GA-P9 GA-E1–E4 GA-S1 GA-S2 (49; GA-P7 düşmez — `'y -Rorg/x’` lehçe modelinde boşluklu tırnaklı değer kalır) · `bitisik-filtre-yok` → GA-S1 GA-S2 · `ghhedef-eski-desen-yok` → B3 B5 B6 · `ghhedef-bagimsiz-tarama` → F1h P1 Y9b GA-S1 GA-S2 · `ghhedef-metin` → H1 H2 H4 H7b H9 H13 H16 H17 H17b F1h P1 U1 U2 Y9b Y11b Y12b Y22 Y23 Y33 GA-S1 GA-S2 · `ghhedef-bosluk` → H17b · `ghhedef-kume` → H7b · `ghhedef-buyuk-kucuk` → H4 · `ghhedef-konumsal-metin` → H3 B4 Y24 Y25 · `cozumleyici-r-yok` → M1e M2b M4 M4c M4d M4e K11 H6 YK20 GA-K2 · `yorum-yok` → Y22–Y24 Y27 Y28 Y31 Y32 · `bash-yonlendirme-yok` → Y9b Y25 Y30 · `fd-yok` → Y9b · `ps-yonlendirme-yok` → Y11b Y12b · `ps-blok-yorum-yok` → YK26 · `kacisli-bosluk-yok` → Y29 · `bash-kacis-yok` → Q1 Q2 Q3 F2a F2b F2d Y29 · `segment-yorum-yok` → Y26 · `eski-tek-aday` → bütün M (M4b hariç, M4g dahil) + T1 P1L M6 Y27–Y32 · `gh-bayrak-adayi-yok` → M1* M2b M4 M4c–M4g T1 M6 · `pr-kablosuz` → M1* M2b M4 M4c–M4f K1 K9 K11 K13 T1 Q2 Q3 Q6 Q7 Q10–Q14 M6 YK22 · `commit-kablosuz` → M2 M2c M3* M5* K3 K6 K8 K14 Q1 Q4 Q5 F3 F3c YK23 · `iki-lehce-yok` → Q1–Q4 Q6 Q10–Q13 Y27–Y32 · kalan kipler 4. turla aynı (`ansi-c-yok` Q4 F2c · `ps-tirnak-ici-backtick-yok` Q6 F2e · `ps-tirnak-disi-backtick-yok` Q13 · `yayin-token-yok` Q2 Q3 Q6 Q10–Q13 · `tablo-disi-kesin` U1 · `bilinmeyen-bayrak-kesin` U2 · `p1-cwd-yok` P1L · `yol-istisnasi-yakalanmaz` F3 F3c · `tavan-yok` T1 · `kisa-r-yok` M6 · `git-hedef-yok` M5–M5d K7 · `eski-aday-yok` K11 K13 K14).
- **main'e göre gevşeme (5. tur, tekrarlanabilir):** üçlü kıyas main (`git show <taban>:scripts/hooks/pre_tool_guard.py` + güncel `genericize_common.py`) / önceki tur / yeni — üçü AYNI cwd ve ortamla, in-process (`gh repo view` taklit, sentinel tarayıcı). Korpus 465 vaka: fixture 203 + bug-gate 4. tur korpusları 257 + PowerShell boş argüman sondası 5. Sonuç: GEVŞEME GH-HEDEF 0 · sızıntı 0 · diğer 0; önceki tur → yeni 141 sıkılaşmanın 141'i bitişik `-R` taşır. KATMAN (`:pr-gate`) vektörleri main'de `main()` dışından çağrılamaz (`_iki_lehce` yok, sürücü çöker) ⇒ main tarafı `_gh_pr_public_leak(_komut_govdesi(k), k)` ile doğrudan ölçülür: 8 vektörde main TEMİZ → yeni TARANDI. Geniş korpus (yukarıdaki yöntem): sızıntı 202 vaka gevşeme 0 · GH-HEDEF 204 gh'li komut 190 aynı / 14 fark, 14'ü main GEÇER → yeni BLOK.
- **Açık sınır (önceden var, main'de de; bu turun kapsamı dışında, lidere bildirildi):** PowerShell 5.1 boş argüman düşürmesi bitişik olmayan biçimleri de etkiler — argv dökümü: `-b "" --repo=org/x` → `[-b][--repo=org/x]` · `-b "" --repo org/x` → `[-b][--repo][org/x]` · `-b '' -R org/x` → `[-b][-R][org/x]`. gh hedefi cwd'den çözer, `--repo=…` gövde değeri olur. main ve yeni ikisi de GEÇİRİR (5/5 vektör, `pr merge` / `pr create` / `issue close`). Bitişik geri alma bunu kapatmaz; ayrı kalemdir.

## B83 — naming kapısı core'da (şablon tek kaynak) · FM imza kapısı `fm_doc_sync_sources` · init_project SAP LF bloğu (2026-10-18; bug-gate düzeltme turu aynı gün)
- ⭐ **CORE-07 (delta kapısı turu, 2026-10-18) — üç koşucu için ortak sözleşme**
  (`rules_naming_standard` · `fm_imza_doc_sync` · `init_project_iskelet`): mutasyon çapası TAM
  1 kez eşleşir · mutant `compile` ile derlenir · her kipin düşmesi beklenen vektör kümesi
  koşucudaki `_BEKLENEN_DUSEN`'de pinlidir ve EŞİTLİKLE kıyaslanır. Mutasyon kipinde **exit 1 =
  beklenen kümeyle düştü** (batarya `DUSTU`) · **2 = SAPMA** (düşen ≠ beklenen; batarya
  `KURULAMADI` = FAIL, süit BÖLÜM 4 ilk kipte de yakalar) · **3 = DOGRULANAMADI** (çapa ≠1 /
  mutant derlenmedi — sayı basılmaz). Aşağıdaki tablolar bu pinlerin ÖLÇÜLMÜŞ hâlidir; küme
  değişirse ölçülen yeni küme hem koşucuya hem buraya yazılır. Negatif kontrol (koşucu
  kaynağı bellekte yamalanır): `if not kok.is_dir(:` gibi derlenmeyen mutant → 3 · başka kipin
  mutasyonunu taşıyan (yanlış vektör düşüren) kip → 2 · birden çok eşleşen çapa → 3.
- **Naming kapısı:** `python tests/fixtures/rules_naming_standard/run.py` → **20/20**, exit 0.
  Batarya: `python tests/run_battery.py rules_naming_standard` → 13/13. Mutasyon pinleri (ölçüldü):

  | kip | sonuç | düşen |
  |---|---|---|
  | `--mutasyon-altkume` | 13/20 | V1 V2 V4 V6 V10 V11 V12 |
  | `--mutasyon-pkgnoz` | 17/20 | V3 V5 V11 |
  | `--mutasyon-kapsamsifir` | 19/20 | V8 |
  | `--mutasyon-sablonfailopen` | 19/20 | V9 |
  | `--mutasyon-istisna` | 18/20 | V7 V13 |
  | `--mutasyon-gomulu` | 19/20 | V10 (tek kaynak değişmezi) |
  | `--mutasyon-tipnorm` | 18/20 | V12 V13 (tip anahtarı harf/biçimden bağımsız) |
  | `--mutasyon-olculmedi` | 19/20 | V14 (`ÖLÇÜLMEDİ: N paket` satırı) |
  | `--mutasyon-kokyok` | 19/20 | V15 (kök yok → exit 2) |
  | `--mutasyon-rglob` | 19/20 | V16 (iki seviye paket keşfi) |
  | `--mutasyon-presentkokyok` | 19/20 | V17 (KARDEŞ `check_package_rules_present` kök yok) |
  | `--mutasyon-rulesvar` | 19/20 | V20 (`.rules.md`'siz paket dizini naming kapısında taranmaz) |

  V20'de mutasyon kapıyı alt süreçte ÇÖKERTİR (var olmayan `.rules.md` okunur); koşucu bunu
  `[ALT-SÜREÇ KAPI ÇÖKTÜ] <son satır>` diye özetler — ham iz basılsaydı batarya satırı koşucu
  çökmesi (`COKTU`) sanırdı (ölçüldü: ilk koşumda COKTU, özetten sonra DUSTU).
  Temizlik `_sil` ile (chmod + yeniden dene): `templates/new-package/ref_docs` Windows'ta R
  özniteliği taşır ve V4'ün kopyası `rmtree(ignore_errors=True)` ile her koşumda
  `%TEMP%\rulesnaming_*` bırakıyordu. Kontrol: koşum öncesi/sonrası `rulesnaming_*` sayısı eşit.

  ⚠ Kapı şablonu `__file__`'dan bulur ve paket keşfini kardeş `check_package_rules_present`
  dosyasından import eder: her vektör kapıyı + kardeşi + şablonu SAHTE core ağacına kopyalar
  (mutasyon gerçek kaynağa yazılmaz). V3/V4/V10 GERÇEK `bootstrap_package.py`'yi alt süreçte koşar.
  V14 `ÖLÇÜLMEDİ` satırının `run_all --ozet`te görünürlüğünü GERÇEK
  `run_all_validators._gorunur_zorunlu_mu` ile ölçer.
  Ters yön (yeni korpus → eski kod kopyası, harness: modül özniteliği eski kopyaya çevrilir):
  11/19 — V12–V18 eski kodda düşer, V19 (kontrol) eski kodda da geçer, V3 yalnız mesaj biçimi
  (bug-gate turu ölçümü; V20 sonradan eklendi ve yalnız korpus kapsamıdır — kapı kodu değişmedi).
- **FM imza kapısı:** `python tests/fixtures/fm_imza_doc_sync/run.py` → **20/20** (V7 yeniden
  tanımlandı: beyan var + kaynak yok = ÖLÇÜLEMEDİ exit 2; V12–V15 beyan; V16–V18 boş env /
  dolu env kaynağı / çift kayıt-id; **V19–V20 yalnız ayraç/boşluk env** — delta kapısı turu).
  Pinler: `capa` V8 · `eksik` V1+V2 · `hayalet` V4 · `failopen` V5 · `blok` V9 · `sabityol` V15 ·
  `skipok` V12+V20 · `bosenv` V16+V19+V20 · `ciftid` V18 · **`ayracenv` V19+V20** (eski kodun
  `strip()`-önce kararı birebir) · **`gerekce` V12+V20** ([SKIP] gerekçesi eski sabit metne döner).
  Ters yön: bug-gate turu kodunda 17/20 (V12 V19 V20 düşer; ölçüm: yeni korpus + HEAD 611facf
  kapı kopyası). Ayrıntı: B9c.
  Elle kontrol: `CLAUDE_PROJECT_DIR=<proje> python scripts/validators/check_fm_signature_doc_sync.py`
  → beyansız `[SKIP] … KAPSAM SIFIR`; `IX_FM_DOC_SYNC_SOURCES="screen_gen:<yol>"` ile ölçüm
  (boş env `""` yaml beyanını ezmez).
- **init_project:** `python tests/fixtures/init_project_iskelet/run.py` → **38/38** (2026-10-27; önce 34/34). Kip pinleri
  (CORE-07, ölçüldü; batarya 9/9 kip satırı): `--mutasyon` P1 P1b P1c P1d P2 U1 · `--mutasyon-gevsek` P4 P5 P6
  P7 U2 · `--mutasyon-force-onerisi` A2 U5a · `--mutasyon-not-yok` A3 U5b · `--mutasyon-eol` E1 E3
  E4 · `--mutasyon-eol-dar` E1 E4 · `--mutasyon-pin-yok` S1 S2 S2b S3 · `--mutasyon-pin-gevsek` S2 (⑤ sap-gui pinli kurulum ipucu; sürüm fixture'a yazılmaz, çapa `SAPGUI_PIP_PIN` satırı). Bilinmeyen kip → `[KULLANIM]` exit 2. `.gitattributes`
  LF bloğu `utils/sap_kaynak_uzantilari.SAP_KAYNAK_UZANTILARI`'dan üretilir (`source_drift.SOURCE_EXTENSIONS`
  aynı tuple). E1 tek kaynaktaki HER uzantı (13) `lf` · E4 `object_types` dosya uzantıları (17, XML
  hariç) `lf`. `--mutasyon-eol` → 31/34 (E1 E3 E4) · `--mutasyon-eol-dar` (ilk sürümün elle 4
  uzantısı) → E1 + E4 düşer (ters yön). Ölçüt `git check-attr eol` etkisidir, şablon metni değil.
- ⚠ `b0_secim` ve `--degisen` seçimini REPO KÖKÜ cwd'siyle koş — başka cwd'den göreli yollar
  "repo DIŞI" sayılır ve sahte FAIL/TAM kararı üretir (ölçüldü: başka cwd 12/21, kökten 21/21).
  `--degisen` listesine `tests/run_fixture_tests.py` koyma: koşucunun kendisi TAM süite eşlenir
  (yerelde tam süit YOK — B0).

## B84 — ortak checklist programı `checklist_check.py` + map + run_review class_push BE-10b BLOCKER (2026-10-18)

```
python tests/fixtures/checklist_check/run.py                   # 212/212 (ağsız; git gerekir, yoksa D/S ATLA)
python tests/run_battery.py checklist_check                    # taban + 32 mutasyon kipi (33/33), pinli _BEKLENEN_DUSEN
python scripts/validators/checklist_check.py --harita-denetim  # run_all'da da koşar
python tests/fixtures/b0_secim/run.py                          # HARİTA satırı değişince pin birlikte güncellenir
```

- **K0 map'ten türer:** her A maddesi ≥1 pozitif + ≥1 negatif vektör taşır; A maddesine kontrol eklenip vektör eklenmezse K0 düşer. Checklist'e madde eklenip map'e satır eklenmezse `--harita-denetim` FAIL.
- **BE-10b konumları ayrı ölçülür:** ölçülmüş (T1/T2) ve ölçülmemiş (T3–T5) ikisi de FAIL; ayrım yalnız mesaj etiketindedir (T8). `--mutasyon-etiket` yalnız T8'i düşürür — T3–T5 demeti değişmez.
- **Verify-report vektörleri (V):** tam → 0 · satır yok / ELLE / A-FAIL↔PASS çelişkisi / kanıtsız ÇÜRÜTÜLDÜ / hükümsüz kelime (BULGU, N/A, BLOCKER) / yalnız `FAIL→F1` → 1 · okunamayan rapor → 2. Kanıtlı ÇÜRÜTÜLDÜ → 0 + kalibrasyon adayı listesi.
- **Gerçek CLI (R4/R5):** adı `.clas.abap` olmayan kirli sınıf `run_review` class_push'ta BLOCKER + "[ölçülmüş konum]" · temiz sınıf PASS. `--ana-sinif` olmadan BE-10b o dosyada sessizce UYGULANMAZ olurdu.
- **Tohumlanmış hata paketi (S):** geçici git deposu, iki commit; 7 bilinen hata 7/7 FAIL exit 1; önceden var olan ihlal diff kipinde WARN "(önceden var)", `--files` kipinde FAIL.
- **Korpus kalibrasyonu tekrarlanabilir ama sayı PİNLENMEZ:** bir tüketici projenin kaynak kökünde `--files` ile koşulur; yeni yanlış pozitif sınıfı bulunursa vektöre çevrilir, kalan gerçek ihlaller kapsam dışıdır (rapora tek satır).
- **`--reach` run_all'da DEĞİL:** ajan tanımlarındaki `yazan_kanali` satırlarına bağlıdır; ajan tanımı değişikliği merge edildikten sonra elle koşulur.
- **Düzeltme turu (2026-10-18, bug-gate WARNING'leri):** her düzeltmenin P vektörü + onu geri alan pinli kip vardır (kip → düşen): `tum-dosya` S9 · `cokme-pass` X10 X11 · `cokme-blok` X10 · `dosya-yok` X7 · `ids` X8 · `izlenmeyen` S6 S7 · `tab` S10 S11 · `fe13-satir1` S8 S8n · `be01-satir1` S8b · `hukum-tum-hucre` V10 V11 · `celiski-pass` V13–V15 · `bagsiz` V16 · `ana-haric-yok` R7 · `ana-capasiz` R6 · `friends` T11 · `deferred` T11 T14 · `pragma` T10 · `bom` T12 · `yapi-satiri` T15 S1 S4 · `birlestirme-yok` T10 T13 · `be50-clear` BE-50/N-clear N-atama · `be50-kosullu` BE-50/P-kosullu · `kardes-disk` S12. Eski kiplerin genişleyen kümeleri: `degisen` +S8n · `blok` +S6 S9 R6 · `girintili` +T10 T11 T13 T14.
- **"Yeni vektör eski kodda düşer" kanıtı tekrarlanabilir:** fixture modülünü yükle, `PROG.read_bytes` yerine `git show <taban>:scripts/validators/checklist_check.py` içeriğini ver (gerçek `__file__` korunur), `main(None)` koş → 1801135'e karşı 183/212 (28 yeni vektör + genişletilen X6 düşer; düşmeyen 9'u kontrol/mutasyon vektörü).
- **Platform sınırı:** `_git_yolu`'nun C-tırnak dalı (`"`, `\`, TAB içeren dosya adı) Windows'ta dosya olarak kurulamaz → yalnız birim vektörü (S11) ölçer; gerçek depo vektörü yalnız boşluklu yolu (S10) kapsar.
- **#433/#432/#439/#438 turu (2026-11-15) — 259 vektör, 56 mutasyon kipi.** Kip → düşmesi İLAN edilen: `id-sutun` V18 · `id-bas` V17 · `birlesik-esle` V19 V20 · `ts05-allow` DOC-TS-05/N-uzun N-degisken P-mesajmetni · `ts05-blok` N-bloksuz · `ts05-baslik` N-bitisik · `a-elle-not` Y1 Y3 · `not-fail` Y4 · `be12-metin` Y2 · `be01-ic-delete` BE-01/N-dellit N-delto · `be01-ic-genis` BE-01/P-delwa P-deltab P-delparam · `be01-screen` BE-01/N-screen.
- **PR #444 kapı düzeltmesi (2026-11-15) — 274 vektör, 61 mutasyon kipi.** Kip → düşmesi İLAN edilen: `kisaltma` V21a–V21f V22 · `blok-devir` V25 · `yabanci-baslik` V24 · `kati-gevsek` V23 V24 V25 · `be01-tire` BE-01/P-deltire; genişleyen eski kümeler: `id-bas` + V21a–V21i V22 · `birlesik-esle` + V21a–V21f V22 · `be01-ic-genis` + P-deltire. V23 (kapsama + şablonun "Sistemde kalan doğrulamalar" tablosu → exit 0) blok sıfırlama ya da yabancı başlık kipinin TEK başına sökülmesiyle düşmez (öbür katman tutar); kip seçimi (`kati-gevsek`) sökülünce düşer. Taban kıyası 43c3554 (PR'ın ilk turu) programıyla yapılır: 4323bba'da `_id_hucresi` yok, V21 birim vektörleri AttributeError verir. Beklenen: 263/274, kırmızı 11 = yalnız yeni vektörler; V21g–V21i ve V26 kontrolleri orada da yeşil.
- **PR #444 re-gate (2026-11-15) — 283 vektör, 65 mutasyon kipi.** Kip → düşmesi İLAN edilen: `kati-birlesik` V27 V27b · `kisa-izleyen` V29a V29b V29c · `kisa-parantez` V29d · `aralik-tavan` V30a. Davranış değişikliği korpusla ölçülür: kapının `korpus.py` betiği (alt-ajan raporları, ≥5 kimlik satırı) iki programla koşulur, kategori toplamları ve farklı raporlar yazılır; beklenen fark yalnız satır yok → birleşik satır.
- **PR #444 dar yeniden kapı (2026-11-15) — 338 vektör, 70 mutasyon kipi.** Kip → düşmesi İLAN edilen: `aralik-grup` V32a · `kisa-kapanis` V32b–e · `kisa-harf` V31d/* · `kisa-hane` V31i/* V31j/* V32g · `kisa-nokta` V29c V33f/* · `kisa-sinir` V32e V32f · `kisa-izleyen` V29a–c V33*/*; `kisa-parantez` kaldırıldı. Biçim vektörleri (V31 grup · V33 tek kimlik) **üç tablo türünde** (ID başlıklı · ID'siz başlıklı · başlıksız) uçtan uca koşulur — birim vektörü katı kipteki farkı göremez. Davranış farkı **hücre düzeyinde** ölçülür (kapının `hucre_tarama.py`'si: alt-ajan jsonl'larındaki ID hücreleri eski/yeni `_id_hucresi` ile, her farklı hücre tek tek gerekçelenir); rapor düzeyi kategori toplamı F3'ü kaçırdı.
  - **Katman başına ayrı vektör (DOC-TS-05):** tablo bloğu iki yolla biter — boş/metin satırı (`ts05-blok`, N-bloksuz: ayraçsız iki blok) ve `|---|` öncesi başlık satırı (`ts05-baslik`, N-bitisik: boş satırsız bitişik ikinci tablo). N-ardisik (Issue biçimi: boş satır + ayraç) iki yolla da korunur, tek kipte düşmez — beklenen.
  - **Kanonik başlık FN koruması:** P-kanonik standards/04 §10.1 başlığını (`Metin (birebir, ≤73 karakter)`) taşır; allow-list değişirse önce bu vektör koşulur.
  - **Eski↔yeni A/B (taban ağacı `git archive <taban> | tar -x`, yalnız `scripts` YETMEZ — map `playbook/checklists`'ten okunur):** Issue girdileri + bir tüketici projenin TS-*.md ve `DELETE|MODIFY|INSERT <ad> FROM` içeren `.abap` dosyaları `--files` ile tek tek; 2026-11-15 ölçümü: TS 26 dosya fark 0 · ABAP 47 dosya fark 1 (`MODIFY SCREEN` WARN → PASS).
  - **BİLEREK YAPILMAYAN (vektörle sabit):** BE-01 parametre/inline ad tanıma (P-delparam WARN kalır) · BE-12 DO/WHILE tarayıcısı (BE-12/N-do ELLE kalır) · birleşik satırı maddelere yaymak (V20).

## B85 — `build_kd_pdf.py` argüman sözleşmesi + davranış eşdeğerliği (2026-10-18)

```
python tests/fixtures/build_kd_pdf_arguman/run.py        # 16/16 (markdown+PIL yoksa 13/13 + G1/E ATLANDI)
python tests/run_battery.py build_kd_pdf_arguman         # taban + 6 mutasyon kipi (7/7)
python tests/fixtures/b0_secim/run.py                    # HARİTA satırı eklendi — REPO KÖKÜNDEN koş (cwd'ye bağlı)
```

- **"Dokunulmadı" ölçütü:** her vektör taze sahte proje ağacında koşar (`project.yaml` kd_docs_dir/kd_help_dir dolu, help/ VAR, kökte ham kd-01-liste.png VAR → eski kodun yazacağı her şey hazır). Ağaçtaki her dosyanın (boyut, mtime_ns, sha256) + dizin kümesi önce == sonra.
- **Kip → düşen:** `sessiz-yardim` Y1 · `girdi-kontrol` H3 (+D1) · `erken-import` D1 (bağımlılıksız ortamda tüm kullanım vektörleri) · `yerinde-varsayilan` G1 E2 · `baslik-yok-sayilir` E1 E2 · `eski-kod` S1 H* Y* B* I1 D1 G1 E2 (E1 geçer = kontrol grubu).
- **Eski kod tabanı** `git show 998e739:scripts/build_kd_pdf.py` (CI fetch-depth 0). Eski başlık ve eski md/html adları taban kaynağından/çıktısından ÇALIŞMA ANINDA okunur; fixture'a tüketici proje adı yazılmaz. Taban okunamazsa `eski-kod` kipi `[KURULAMADI]` exit 3 (KAÇTI değildir).
- **Bağımlılık sınırı:** CI markdown/PIL kurmaz → G1/E1/E2 CI'da ATLANDI (PASS sayılmaz); yerelde ölçülür. CI taklidi: `python -m venv --without-pip <dizin>` ile o yorumlayıcıdan koş. Bu ortamda `eski-kod` kipi vektörleri yazmayla değil PIL import çöküşüyle (rc 1) düşürür — düşüş gerçek ama sebep farklıdır.
- **KAPSAM DIŞI:** PDF adımı (`html_to_pdf.js`) ve mermaid render (`mmdc`) — girdi md'de mermaid bloğu yok.

## B88 — `seed_memory --birlestirildi`: elle birleştirme sonrası uyarı KAPANIR, tohum ilerleyince GERİ gelir (#322, 2026-10-18)

```
python tests/run_battery.py tohum_govde_guncelleme --kardes tohum_terfi_gorunurlugu seed_memory_hub_indeks proje_slug_tek_kaynak b0_secim parca_tamlik --precommit
```

- `tohum_govde_guncelleme` **48/48** (B68'in 32'si + #322'nin 16'sı); **18 kip**, düşmesi BEKLENEN küme `_BEKLENEN_DUSEN`'de pinli (CORE-07).
- **Sahne (Issue #322 reçeti, sentetik):** makine GÜNCEL tohumla (V2) kurulu; `feedback_duzenlenmis.md`'nin manifest kaydı V1'de (tohum o günden beri ilerledi), yerel kopya V2'nin TAMAMI + yerel ek.
- Vektör ↔ brif: 1 sorunlu kol **B1** (bayraksız iki koşum `[UYARI]` + manifest V1'de) · ipucu **B1h** · 2 işaret **B2** · 3 sonraki koşum **B3** · 4 tohum yeniden ilerler (V3) **B4** · 5 kontrol kolu (bayt-aynı) **B5** · 6 geçersiz ad **B6** (yol: `..`, ayırıcı, mutlak, sürücü) / **B7** (tohumda yok, `MEMORY.md` dahil) / **B8** (yerelde yok) / **B9** (dokunulmamış) · 7 frontmatter'a `originSessionId`/`modified` eklenmiş kopya **B10** · etkileşim **B11** `--force` · **B12** `--terfi-adaylari` · **B13** `--dry-run` · **B14** `--prune` · manifestsiz makine **B15**.
- Yeni kipler ↔ küme: `isaret-yok` {B2, B3, B4, B10, B14, B15} · `isaret-eski-manifeste` {B15} · `dokunulmamis-isaretlenir` {B9} · `yol-kabul` {B6} · `yerelde-yok-kabul` {B8} · `force-serbest` {B11} · `terfi-serbest` {B12} · `ipucu-yok` {B1h}. Eski kiplerin kümeleri yeni vektörlerle genişledi; gerekçeleri `_BEKLENEN_DUSEN` yorumlarında.
- ⛔ **SİLİNEMEZ:** **B1** (sorunlu kolun kontrol grubu — bayraksız uyarı SÜRMELİ; yoksa B3 boş-yeşil olur) · **B4** (susturulan uyarı tohum ilerleyince geri gelir — bayrağın gevşetme olmadığının kanıtı) · **B9** (işaret dokunulmamış dosyanın otomatik güncellemesini bastıramaz) · **B15** (karar sözlüğü yetim/prune sözlüğünden AYRI).
- **Geçersiz kullanım vektörleri gerekçe METNİNİ de ölçer:** eski kod `--birlestirildi`'yi argparse ile reddeder (yine exit 2) ⇒ yalnız `rc == 2` kıyası eski koda karşı sahte-yeşil olurdu. `yol-kabul` kipi de tohum-üyelik katmanı yine reddettiği için yalnız gerekçe metninden düşer (savunma derinliği: katman başına ayrı vektör).
- **Kırmızı-önce:** `git show 998e739:scripts/seed_memory.py > <scratch>/eski.py` → `python tests/fixtures/tohum_govde_guncelleme/run.py --seed-kaynak <scratch>/eski.py` → **34/48** (B1 + B5 eski kodda da geçer — kontrol vektörleri).
- **3. bağlam (gerçek tohum, elle):** scratch `--target`'a HEAD tohumuyla kur → bir dersin manifest kaydını `"0"*40` yap + frontmatter'a `originSessionId`/`modified` satırı ekle (checkout CRLF ise CRLF ile — `text=auto`) + yerel not → koş (`[UYARI]`) → `--birlestirildi <ad>` (manifest = tohum sha, `(tohumun tüm satırları yerel kopyada)`) → koş (`[OK] Her şey güncel.`); `--terfi-adaylari` (a) önce/sonra aynı. ⛔ Gerçek memory dizinine `--target` VERME.
- **DOĞRULANAMADI:** ikinci fiziksel makine; `team_setup` özet satırında komut ipucu (alt_arac son satırı 70 karaktere keser — kapsam dışı).

## B87 — `run_classrun` tek POST: yan etkili classrun sunucuya bir kez ulaşır (DEV_CORE Issue #325, 2026-10-18)

```
python tests/fixtures/classrun_tek_post/run.py                  # 20/20 (SAP'siz; 127.0.0.1 sahte sunucu, ~12 sn)
python tests/fixtures/classrun_tek_post/run.py --mutasyon       # 13/13 + KUM TABANI 20/20 (~3,5 dk)
python tests/fixtures/classrun_tek_post/run.py --taban 998e739  # rc 0 = eski kod düşer (6/20)
python tests/fixtures/retry_500_govde/run.py                    # kardeş: oturum geneli 429/502/503/504 tekrarı KORUNDU (22/22 · --mutasyon 2/2 = uygulama katmanı _retry_request + birleşik D1/D2; D2 = gerçek oturumda 503 RetryError, MEVCUT DAVRANIŞ belgesi; Issue #363 2026-10-27)
python tests/fixtures/b0_secim/run.py                           # repo kökünden; P3 pin 25
```

- **Ölçülen tek değişken sunucuya ULAŞAN POST sayısıdır** (sahte sunucu yol başına sayar). İstemci `SAPADTClient.__new__` ile kurulur; auth/CSRF yardımcıları sabittir, `.conn_adt` okunmaz. Gerçek `_build_session` · `new_session` · `_request_with_csrf_retry` · `tek_post_onekini_bagla` · `run_classrun` · MCP `adt_classrun` koşar.
- **Vektör → beklenen:** V1 200 → 1 · V2 200 + sınıfın kendi çıktısında gevşek `does not implement` → 1, `ok` True · V3 200 + tam imza, sonra 200 → 2 (reset gerçekten olur: `_oturum_nesli` 2) · V4 tam imza iki kez → 2, teşhis 1 kez, `islenmis_olabilir` False · V5–V8 500/502/503/504 → 1, durum kodu korunur, belirsiz · V9 503 + `Retry-After` → 1 · V10 okuma zaman aşımı → 1 · V13 istek alındı, yanıt yazılmadan bağlantı kapandı → 1 · V14 500 + gevşek metin → teşhis koşmaz · V15 tam imza, sonra 504 → 2 (reset sonrası da tek-post).
- **Bağlantı reddi (B bölümü):** urllib3 `HTTPConnection._new_conn` sahte `NewConnectionError` atar — istek sunucuya hiç gitmez. V11 3 red + 1 açık → sunucuya 1 POST, `ok` True (tekrar MEŞRU, 4 bağlantı denemesi) · V12 hep red → 0 POST, `islenmis_olabilir` False, uyarı yok.
- **Kontrol grubu (K):** aynı oturumda classrun dışı yol `/sap/bc/adt/activation` 504 → HÂLÂ 4 POST (sayacın tekrarı görebildiğinin kalibrasyonu) · oturum geneli `status_forcelist` (429,502,503,504) + POST değişmedi · classrun öneki ayrı adapter'da.
- **Mutasyon kipi düşmesi gereken vektörü İLAN eder:** yalnız rc ≠ 0 yakalama sayılmaz; ilan edilen vektör düşmezse `ILAN EDILEN VEKTOR DUSMEDI`. Adapter'da durum tekrarını üç katman birlikte kapatır (status=0 · boş `status_forcelist` · POST'suz `allowed_methods`) — tek katmanı açan mutasyon KAÇAR (ölçüldü); MU7 üçünü birden keser.
- **Taban beklentisi:** 998e739'a karşı 14 vektör düşer; düşmeyen 6'sı kontrol (V1 · V3 · V11 · K1 · K2 · M2) — eski kod da bayat-imza ve bağlantı reddinde tekrar ediyordu, bu davranış korunmuştur.
- **Sınır (ÖLÇÜLMEDİ):** canlı SAP'de koşulmadı; 4xx'te SAP'nin handler'a girmediği ölçülmedi (işaret muhafazakâr True); `_request_with_csrf_retry`'ın 403 + CSRF reddinde ikinci POST'u bu turun kapsamı değil (CSRF reddi handler öncesidir varsayımı canlıda ölçülmedi).

## B86 — `adtcore:responsible` yer tutucusu + öznitelik kaçışı (Issue #339, 2026-10-18)

```
python tests/fixtures/responsible_kacis/run.py                        # 24/24 (ağsız; .conn_adt OKUNMAZ, sahte bağlantı dosyalı geçici dizin)
python tests/run_battery.py responsible_kacis --kardes msag_mesaj_silme msgtext_uzunluk_guard b0_secim
python tests/fixtures/responsible_kacis/run.py --eski-kod 998e739     # NEGATİF: eski kodda 4/4 ParseError (git ister)
```

- **Ölçüm yüzeyi:** üç script GERÇEK `main()` üzerinden `--dry-run` ile koşar. İstemci `SAPADTClient.__new__` ile kurulur; `session`'a dokunmak AssertionError verir. Gövde `build_xml` sarmalanarak yakalanır, çünkü önizleme 1200/1500 karakterde kesilir ve kesik gövde ayrıştırılamaz. Lib vektörleri gerçek `create_object` / `create_dataelement`'i koşar; `session.post` gövdeyi kaydeder, `_get_headers` / `_retry_request` / `_get_domain_typeinfo` / `fetch_csrf_token` örnek düzeyinde sahtedir.
- **Vektörler (önek → ilan):** V1 argümansız → bağlantı kullanıcısı · V2 `A&B<x>"y` birebir · V3 kullanıcı None/boşluk → exit 2, gövde yok · V4 tırnaklı açıklama birebir (DTEL/DOMA kardeşi) · V5 silme gövdesi çift kaçış yok · L1–L5 lib. Değer brif örneğine (`A&B<x>`) `"` eklenmiştir; `attr_escape` ile çıplak `xml_escape` arasındaki fark YALNIZ tırnakla görünür.
- **20 mutasyon kipi, her biri düşecek vektörü İLAN eder.** İlan edilen düşmezse exit 3 (KAÇTI), çapa tek eşleşmezse exit 2. Kip → ilan: `pmc/dtel/doma-kacis` V2 · `dtel/doma-aciklama` V4 · `*-varsayilan` V1 · `*-dur` V3 · `coz-sessiz` V3-pmc · `pmc-cift-kacis` V5 · `lib-obje-sorumlu/aciklama` L2 · `lib-obje-dur` L3 · `lib-dtel-sorumlu/aciklama` + `lib-etiket` L4 · `lib-dtel-dur` L5.
- **`xml_kacis` mutasyonu `sys.modules['utils.xml_kacis']` enjeksiyonuyla** yapılır. Script'ler ve lib'in tembel import'u mutasyonlu modülü bağlar, koşum sonunda kayıt silinir. msag M7/M16 da aynı yolla (`load(kacis_mut=…)`) yeni modülü bozar.
- **`--eski-kod` kip DEĞİLDİR (GECERLI_KIP dışında):** `git show` ister. Sığ klonda `[DOGRULANAMADI]` exit 2 verir; `kip_kosabilirligi` yalnız ilk mutasyon kipini koştuğu için CI'ı etkilemez. Taban öz-denetimi: ref'te `sorumlu_coz` geçiyorsa taban geçersizdir (exit 2).
- **ÖLÇÜLMEDİ:** SAP'nin argümansız (eski) gövdeye yanıtı (400 mü, literal kayıt mı?) canlı yazım gerektirir. Lib'de "kullanıcı çözülemedi" dalı yalnız sahte istemciyle ölçüldü; bağlantı doğrulamasından geçmiş gerçek istemcide bu dala ulaşılıp ulaşılmadığı ölçülmedi.

## B89 — ADT oturum kapatma: `new_session` · toplama · atexit (T-ADT-OTURUM-LOGOFF, 2026-10-29)

```
python tests/fixtures/adt_oturum_kapatma/run.py     # 13/13 (yerel sahte SAP; GERÇEK lib + run_sql_query.py alt süreci)
python tests/run_battery.py adt_oturum_kapatma --kardes oturum_izi_ve_ddl_accept classrun_tek_post b0_secim --precommit
```

- **Ölçüt canlı probla AYNI:** eski çerezlerle jar DIŞINDAN yeniden oynatılan istek 400 mü. Sahte sunucu SAP'nin ölçülen davranışını modeller (çerezsiz stateful → yeni bağlam + güvenlik oturumu · `icf/logoff` → ikisi kapanır · `stateless` başlık → bağlam kapanır · kapalı bağlam → 400). K0 kontrol kolu (kapatma yok → 200) ölçütün ayırt edici olduğunu gösterir; K3k kontrol kolu (sonlandırıcı `detach`) atexit vektörünün gerçekten süreç çıkışını ölçtüğünü gösterir.
- **6 mutasyon kipi, her biri düşecek vektörü İLAN eder** (kum `scripts/` kopyası; gerçek kaynak değişmez): `new-session-kapatmaz` K1 · `sonlandirici-yok` K2+K3 · `saml-ayrimi-yok` K7 · `geri-dusus-yok` K5 · `istisna-yutulmaz` K6 · `oturumsuz-ag` K4. Exit: 1 = ilan edilen düştü (DUSTU) · 0 = hiçbir şey düşmedi (KAÇTI) · 2 = yanlış vektör düştü (SAPMA) · 3 = çapa bulunamadı (KURULAMADI).
- ⛔ **K4 SİLİNMEZ:** oturum çerezi olmayan istemci kapanırken sunucuya 0 istek gider. Bu kısa devre kalkarsa her çevrimdışı fixture'ın `SAPADTClient()`'ı süreç çıkışında ağ çağrısı yapar (sahte uç kapanmışsa stderr satırı + gecikme).
- ⛔ **K7 SİLİNMEZ:** SAML'de ICF logoff paylaşılan güvenlik oturumunu (çerez dosyası) öldürür ⇒ aynı makinedeki öbür süreçler oturumsuz kalır.
- **ÖLÇÜLMEDİ:** canlı SAP (changelog ölçüm satırı, elle) · süreç zorla öldürülünce (TerminateProcess/SIGKILL) hiçbir şey koşmaz · MCP stdio sunucusu istemci kapanışında normal çıkıyor mu.

## B90 — `run_sql_query` süre birimi ms + geriye uyumlu anahtar (2026-10-29)

```
python tests/fixtures/sql_sure_birimi/run.py        # 4/4 (S2-S4 gerçek run_sql_query.py alt süreci, sahte SAP)
python tests/run_battery.py sql_sure_birimi --kardes sorgu_araclari_durustlugu sorgu_basarisizligi_gorunur --precommit
```

- 3 mutasyon kipi (ilan: `saniye-etiketi` S2 · `ms-anahtari-yok` S1 · `json-eski-anahtar-yok` S3). ⛔ **S3 SİLİNMEZ:** eski `execution_time` anahtarı JSON tüketicileri için korunur; kaldırmak kırıcı değişikliktir.
- Birimin ms olduğunun kanıtı canlı ölçümdür (changelog satırı: değer 24.407 / duvar 0.224 s); fixture etiketi ve anahtarları kilitler, birimi ÖLÇMEZ.

## B91 — `check_ui5_freestyle_traps` XML yorum maskesi (T2/T3/T4) + bug-checklist tablo bütünlüğü (Q386 + Q347, 2026-11-02)

```
python tests/fixtures/ui5_xml_yorumu/run.py                          # 16/16 (gerçek giriş noktası, alt süreç)
python tests/fixtures/ui5_xml_yorumu/run.py --mutasyon-maske-yok     # rc 1 = yalnız ilan edilen küme düştü
python tests/run_battery.py ui5_xml_yorumu --kardes changelog_gate ui5_blok_yorumu ui5_t1_tirnak_sinifi --precommit
python scripts/validators/checklist_check.py --repo . --reach            # tablo değişikliğinde önce/sonra AYNI çıktı
python scripts/validators/checklist_check.py --repo . --harita-denetim   # map/BE/FE/DOC sayıları AYNI
```

- **Senaryolar:** N0 yorumsuz FP çapası · N4a Q386 kontrol grubu girdisi (yorumda `<f:fields>` + form-dışı `VBox`) · N4b yorumdaki ölü `<f:fields><HBox>` örneği · N2a/N2b yorumdaki `type="Number"` (tek satır / çok-satırlı yorumun orta satırı) · N3 yorumdaki `<core:Title` · K4/K2/K3 gerçek ihlaller · K4b çok-satırlı yorumdan SONRA gerçek ihlal, satır no doğru · E1 yorumla aynı satırda yorum kapandıktan sonra gerçek T2 · E3 yorumda `<f:fields>` + ardından gerçek ihlal → tek ERROR · U1 kapanmamış `<!--` maskelenmez (fail-closed sınır) · S1 temiz çıktı `T1/T2/T3/T4 yok` · **3. bağlam** N4c/K4c fragment dosyası + `form:` öneki + CRLF (bayt olarak yazılır).
- **Mutasyon `--mutasyon-maske-yok`:** gerçek `main()` bir sarmalayıcıdan koşulur, `_xml_yorum_maskele` kimlik fonksiyonuyla değiştirilir. Önce aynı sarmalayıcı YAMASIZ koşulur (kum tabanı tam yeşil değilse rc 3). İlan edilen düşüş: {N2a, N2b, N3, N4a, N4b, N4c} → rc 1; başka küme → rc 2 (SAPMA); yama noktası yoksa rc 3.
- **Kontrol grubu (eski kod, aynı girdi):** `UI5_GATE_KOK=<b5b8040 validators kopyası>` → 9/16 (ilan edilen altı vektör + S1 FAIL). bölüm-1 V-çifti: `good/` view'ı eski kodda rc 1, yeni kodda rc 0.
- ⛔ **K*/E*/U1 SİLİNMEZ:** FP düzeltilirken gerçek pozitifin kaybolmadığını ve maskenin yorumun dışına taşmadığını yalnız onlar gösterir. U1 bilinçli sınırdır; maskeyi kapanmamış yoruma genişletmek dosyanın gerisini kör eder.
- ⚠ **Bilinen sınır (bug-gate 2026-11-02, LOW):** maske CDATA tanımaz — `<![CDATA[ … <!-- … ]]>` ardından gerçek ihlal ve dosyada sonra gelen gerçek bir `-->` varsa aradaki ihlal maskelenir (yanlış NEGATİF; eski kod yakalıyordu). Aynı davranış `checklist_check._xml_kod`'da önceden vardı (ortak regex). UI5 view'da CDATA içinde `<!--` nadir ⇒ düzeltilmedi; düzeltilirse iki otoritede birlikte.
- **Üçüncü otorite:** `checklist_check._xml_kod` (FE-07/FE-33) aynı maskeyi kullanır. İkisinden biri değişirse öbürü de aynı girdiyle ölçülür (aynı dosyada farklı hüküm = Q386'nın ikinci yüzü).
- **Q347 ölçüm reçetesi (render):** markdown-it `commonmark` + `table` ile her checklist'te ① tablo sayısı ② tablo İÇİNDEKİ `| FE-nn |`/`| BE-nn |` satır sayısı = dosyadaki ham ID satırı sayısı ③ başlık satırı olmayan `|` bloğu = 0. Notlar (`>`) tablonun İÇİNE konmaz; tablo bölgesinde boş satır tabloyu böler.
- **ÖLÇÜLMEDİ:** canlı UI korpusunda yeni maskenin T2/T3 WARN sayısını ne kadar düşürdüğü (bu tur yalnız fixture).

## B93 — `find_ghost_transports` okuyamama ≠ hayalet yok + push 409 uyarısı + `list_revisions` tablo ucu (2026-11-02, Q350/Q351)

```
python tests/fixtures/revizyon_okuma/run.py        # PASS — 41 vektor + 34 mutasyon (SAP'siz, sahte oturum)
python tests/run_battery.py revizyon_okuma --kardes changelog_gate --precommit
```

- Eski kod karşıtlığı (üç dosya birlikte): `git show <taban>:scripts/{sap_adt_lib,list_revisions,sap_client}.py` kum dizinine → `run.py --kaynak <kum>/sap_adt_lib.py --lr-kaynak <kum>/list_revisions.py --sc-kaynak <kum>/sap_client.py`. Taban `b5b8040` → **28/41**; kırmızı YALNIZ H2·H3·H4·H4b·H5·H6·H6b·H7·P1·P3·P4·L4·L5.
- ⛔ **KONTROL grubu silinmez:** H1 (kolonlu boş dataSet) · H1b (kolonsuz `totalRows`=0) · P2 (409 + geçerli boş yanıt: ne liste ne "okunamadı") · P5 (409 dışı kilit hatası: sorgu hiç yapılmaz). Meşru boşu istisnaya çeviren bir değişiklik bunları kırar.
- Mutasyonların hedefi İLAN edilir (`MUT_HEDEF`): MG1→H3,P3 · MG2→H5,P4 · MG3→H4b · MG4→H6 · MG5→H7 · MG6/MG7→H2,P1 · MG8→H1b · MG9→H6 · MP1/MP2/MP3→P3,P4 · ML3→L4 · ML4→L5. İlan edilen vektör düşmezse `HEDEF-KACTI` = FAIL (başka bir vektörün kırılması yetmez).
- P-vektörleri GERÇEK çağıranı (`sap_client.push_object`) süreç içinde koşar: kilit sorgusu `SAPLockError(409)` fırlatır, `find_ghost_transports` gerçek gövdeyle sahte POST oturumuna gider. "Push hata akışı değişmedi" ölçütü: P3/P4 `result` çekirdeği (success · error · error_type · source_uploaded · activated · lock_released) P2'ninkiyle BİREBİR aynı.
- KAPSAM BEYANI: freestyle yanıt biçimi canlıda ÖLÇÜLMEDİ (POST); biçim kanıtı kardeş ayrıştırıcı `sap_client._find_existing_transport`. `list_revisions` `view`/`viewd` eşlemesi fixture'da ÖLÇÜLMEZ (karar bekliyor). Canlı tablo ucu dayanağı PR #303 ölçümüdür; bu turda ağ yoktu (`NameResolutionError`).

## B92 — `--wt-denetim` ③ provizyon ürünleri hariç (Q334) · `origin/main` tam ref (Q349) (2026-11-02)

```
git add <kendi dosyaların>      # core_precommit --all INDEX'i tarar
python tests/run_battery.py worktree_yasam_dongusu --kardes changelog_gate changelog_amend session_start_origin_geriligi parity_probe_diff --kardes-tam --precommit
python tests/fixtures/worktree_yasam_dongusu/run.py              # 45/45 (V13-V13h Q334 · V14 Q349)
python tests/fixtures/worktree_yasam_dongusu/run.py --mutasyon   # 29/29 (M24-M28 Q334 · M29 Q349)
```

- Q334 ürünleri GERÇEK `provision_worktree` üretir (V13; `CORE_ROOT` kumdaki sahte core'a çevrilir, gerçek core'a bağ KURULMAZ). Kontrol grubu satırın içinde: INFO satırında bag/overlay/kopya/çalışma-zamanı sınıflarının HEPSİ >0 görünmeli — görünmezse vektör boş ölçer.
- ⛔ Negatif kollar SİLİNMEZ (V13b-V13h): provizyon dışı dosya · elle değişmiş `.conn_adt` · `conn/` içinde değişmiş dosya · elle değişmiş rules kopyası · beklenmeyen hedefe bag · gitignore'lu ajan hafızası · izlenen ` M`. Bunlar "her şeyi hariç tut" diyen bir denetimi yakalayan tek çapadır (M25-M28).
- M24 (hariç tutma tümden kalkar) 7 vektörü düşürür: V13 + sayı çapalı negatifler (her negatif worktree'de provizyon ürünleri de sayılır) — beklenen.
- Q349 her yerde ayrı mutasyon (kısa ada dönüş) yalnız kendi vektörünü düşürür: `changelog_amend --mutasyon-kisa-ad` → T1 · `session_start_origin_geriligi --mutasyon-kisa-ad` → S9 · `parity_probe_diff --mutasyon-kisa-ad` → B2 · M29 → V14. Her vektör kurulumun kısa adı GERÇEKTEN gölgelediğini (`golge=True`) ayrıca ölçer.
- Canlı doğrulama (salt-okur, isteğe bağlı): yeni `team_setup.py` kaynağını `__file__` = canlı `scripts/team_setup.py` ile exec edip `wt_denetim(<DEV_CORE>)` → her provizyonlu worktree'de INFO "provizyon urunu N kayit HARIC" + ③b hasat 0 (provizyon dışı iş yoksa).
- ⚠ Windows'ta ölçüldü (junction). POSIX symlink kolu CI'da koşar.

## B94 — `html_to_pdf.js` yol kodlaması + dizin listesi + yalnız-PDF yerleşim (DEV_CORE Issue #389, 2026-11-07)

```
python tests/fixtures/pdf_yerlesim/run.py                 # 27/27 (~2-4 dk; node + playwright + msedge + markdown + PIL + PyMuPDF)
python tests/run_battery.py pdf_yerlesim --kardes pdf_sayfa_no_yer_imi build_kd_pdf_arguman b0_secim --precommit
```

- **Kontrol grubu = `_taban_html_to_pdf.js`** (f646f36 sürümünün birebir kopyası; `git show` sığ klonda yok). Her kusur vektörü önce TABANDA kusurun gerçekten oluştuğunu ölçer (yer gerçeği): `#`'lı klasörde taban PDF'i gövde işaretini taşımaz ve başlığı `Index of` · dizin girdisinde taban rc 0 · geniş görsel / tablo içi kod / uzun sözcük / 695 px `div` / KD üreticisi vektörlerinde taban gövde puntosu < 10,5 · `pre` satırı tabanda eksik. Tutmazsa vektör FAIL (Chromium davranışı değişmiştir; aracın çıktısı tek başına kanıt değil).
- **Bug-gate F1/F3/F4 vektörleri (2026-11-07):** Y9/Y10/Y11 = KONTROL: taşan öğe yok, sayfa sayfa metin + görsel kutusu tabanla AYNI. Y9 sığan tabloda 260 px ikon, Y10 sığan hücrede kısa `pre`, Y11 öznitelik oranı bilinçli bozuk sığan görsel. Y12 = w/h öznitelikli 1200×300 görsel sığar, oran 4,0 (taban sayfa dışı). Y13/Y14 = taşan tablonun hücre `pre`si / görseli (kademe 1 / 2; taban küçültür). Y16 = yalnız KIRPIK `pre` (300 px kutu, sayfaya sığar). U1 = `dosyaUrl` birimi (kaynaktan çıkarılıp node'da koşulur, 8 vaka; Windows dışı ATLANDI). Y15 = `\\localhost\<sürücü>$\…` uçtan uca (yönetim paylaşımı erişilemiyorsa ATLANDI).
- ⛔ **Görsel kutusu ölçümü** `get_images()` + `get_image_rects(xref)`, özgün boyutla süzülür (w×h). Gölge/zemin bitmap'leri farklı boyuttadır ⇒ ayrılır. `get_image_info` tek başına kullanılmaz.
- ⚠ **Kardeş `b0_secim` cwd'ye bağlıdır** (`_repo_goreli` göreli yolu `Path.cwd()`'ye göre çözer). Repo kökü dışından koşulunca 12/21 FAIL verir, kökten 21/21 (ölçüldü 2026-11-07; mevcut davranış, bu PR'ın değişikliği değil).
- **Gerçek giriş noktası:** `build_doc_pdf.py`, `build_kd_pdf.py`, `doc_tools.py` + (mutasyonlu olabilen) `html_to_pdf.js` kum `scripts/` dizinine kopyalanır; Y1 `build_doc_pdf.py --pdf` ile komşu js'i kullanır. Y8 eski KD üreticisinin (ayrı CSS) HTML'idir = 3. bağlam.
- **Kip → düşen (20 kip, KOŞUMDAN türetildi 2026-11-07; önceki liste bug-gate F5'te eksik çıktı — `pre` Y1/Y1k'yı, `tablo-global` Y5'i, `uyari` Y7b/Y7c'yi yazmıyordu):** `url` S1 Y1 · `unc` U1 Y15 · `dizin` Y2 · `img` Y3 Y8 Y12 · `img-global` S2 Y3 Y9 Y11 Y12 Y14 · `img-oran` Y12 Y14 · `pre` Y1 Y1k Y4 Y8 Y15 Y16 · `pre-global` S2 Y4 Y10 Y13 Y16 · `isaret` Y1 Y1k Y3 Y4 Y8 Y12 Y15 Y16 · `pre-kirpik` Y16 · `isaret-hucre` Y13 Y14 · `govde` Y6 · `tablo-kod` Y5 · `tablo-pre` Y13 · `tablo-gorsel` Y14 · `tablo-hucre` Y5b · `tablo-global` S2 Y5 Y5k · `uyari` Y7 Y7b Y7c · `genislik` Y7b · `kirpik` Y7c Y16.
  - Neden geniş kümeler: Y1/Y1k/Y15 Y4'ün `pre`sini taşır. Y3/Y4/Y12/Y16 öğe işaretini, Y5/Y13/Y14 kademe sayısını beyandan okur ⇒ global kipte öğe işaretsiz sığar ya da tablo kademesiz sığar, beyan tutmaz. Asıl kontrol vektörleri: `img-global` → Y9 Y11, `pre-global` → Y10, `tablo-global` → Y5k. `kirpik` Y16'yı düşürür, çünkü düzeltme öncesi `kirpik 1` beyanı okunur. Ham çıktı: kip başına `[FAIL]` satırları.
- ⛔ **Görsel sığma ölçütü = görsel SAYFA içinde + gövde 10,5 pt; sağ boşluk ölçüt DEĞİL:** PyMuPDF `get_image_info` Skia'nın `box-shadow` bitmap'ini de döndürür; o, görselin ~9 pt dışına taşar (ölçüldü: görsel x1 555,0 · gölge 565,2 · sayfa 595,9) ⇒ "sağ boşluk içinde" ölçütü sahte FAIL verir.
- ⛔ **Baskı genişliği:** üretici CSS'indeki `@page` 14 mm yan boşluk JS margin'ini (12 mm) ezer ⇒ 182 mm ≈ 688 px (JS margin'le hesap 703 px verir — Y7b'nin 695 px kutusu tam bu aralıktadır ve taban gerçekten küçültür).
- **Bağımlılık yoksa** Y* `[ATLANDI]` basar (CI kurmuyor); S1-S3 her yerde koşar.
- **Kardeş `pdf_sayfa_no_yer_imi`:** taban koşumu P1/P3 (bayraksız/bayraklı ↔ taban metin + blok y) yeşil kalmalıdır — o fixture'ın örnek belgesinde taşan/kırpık öğe yoktur ⇒ hiçbir öğe işaretlenmez, P1/P3 bu belge için tabanla eşliği ölçer. Önceki metin "yerleşim CSS'i çıktıyı değiştirmez" diyordu — 2458c17'de YANLIŞTI (global `img`/`pre` kuralı sığan tabloyu da değiştiriyordu; bug-gate F1). Sığan tablo/görsel eşliğinin asıl ölçümü pdf_yerlesim Y5k/Y9/Y10/Y11'dir. 31 mutasyon çapasının yeni kaynakta TEK geçtiği statik sayımla doğrulanır (kipleri ~95 dk; bu turda koşulmadı).
- **KAPSAM DIŞI:** shadow root / iframe içi taşma, sola taşma, koşullu `@page` seçiminin modellenmesi (en büyük yan boşluk alınır), mutlak olmayan birimli `@page` yan boşluğu (sayılır, ölçülmez), mermaid render.

## B99 — `agent_stall_watch` izin kanalı: `IZIN-BEKLIYOR` / `MUDAHALE-ZAMANI` (2026-11-08)

```
python tests/fixtures/agent_stall_watch/run.py               # 65/65 (39 eski + S24–S36b)
python tests/run_battery.py agent_stall_watch --kardes b0_secim --precommit
python scripts/agent_stall_watch.py --tek-atim --baslangic <ISO> --ayar <proje>/.claude/settings.json   # gerçek korpus, salt-okur
```

- **Sinyal:** sonucu gelmemiş, `run_in_background` olmayan Bash/PowerShell `tool_use`; yaş ≥ max(`input.timeout`/60000 (yoksa 2) + 1 dk, `--izin-esik-dk` [3]) → `IZIN-BEKLIYOR` bir kez; yaş ≥ max(`--mudahale-dk` [10], izin eşiği) → `MUDAHALE-ZAMANI` bir kez. **Sıra istisnası:** aynı `message.id`'deki önceki kardeş hâlâ sonuçsuzsa çağrı sırada sayılır, izin kanalına girmez; önceki kardeşler bittiyse yaş en geç kardeş sonucundan başlar (kardeşlerin seri koştuğu varsayılır — paralel salt-okur kardeş kapsam beyanında). `ASILI?` (12 dk) aynı çağrı için ayrıca basılır ve `tool_use` damgasından ölçer.
- **Yeni vektörler:** S24/S24b eşik iki yönü · S25/S25b arka plan (izin yok, ASILI var) · S26/S26b `timeout=600000` (4 dk yok, 12 dk var) · S27 döngü kipinde tekillik · S28/S28b/S28c müdahale eşiği + ASILI korunur · S29a/b/c ask eşleşmesi (önek · bileşik komutta alt komut · yok) · S30/S30b ayar yok / bozuk → `OLCULEMEDI` · S31 Read izin kanalına girmez · S32 lider kontrollü deneyinin kayıt BİÇİMİ (genericize) · S32b PowerShell kuralı · S33 kapsam/özet satırı olay token'ı taşımaz · S34 varsayılan tabanda kalıntı sessiz, taze çağrı var · S35 aynı `message.id`'de önceki kardeş sonuçsuz → sıradaki çağrı izin almaz (korpustaki vakanın biçimi) · S35b kardeş 30 sn önce bitti → yaş oradan başlar, sessiz · S35c kardeş 4 dk önce bitti → izin VAR (kontrol; tek uzun çağrı kontrolü S24) · S35d farklı `message.id` sıra sayılmaz · S36/S36b KORUMA YÖNÜ (bug-gate-2 F1a): aynı mesajda 1. Bash 5 dk sonuçsuz + 2. Bash sırada → 1. çağrı IZIN alır, 2. sessiz (dosyada en az bir olay şartıyla).
- ⛔ **Çapa tekilliği:** izin döngüsü ASILI döngüsünün taban satırını birebir taşır ⇒ `--mutasyon-taban` çapası önceki satırla (`if anahtar in self.bildirilen:` + `continue`) tekilleştirilmiştir; bu satırı kaldırırsan kip 2 eşleşmeyle KURULAMADI verir (ilk koşumda ölçüldü).
- **Mutasyon kipi → düşmesi İLAN edilen küme** (eski 11 kip aynen): `izin` S24 S26b S27 S28b S29a S29b S29c S30 S30b S32 S32b S34 · `izin-limit` S26 · `izin-arkaplan` S25 · `izin-arac` S31 · `izin-tekil` S27 · `mudahale` S28b · `ask` S29a S29b S32 S32b · `ask-olculemedi` S30 S30b · `izin-taban` S34 · `izin-kuyruk` S35 S36b · `izin-kuyruk-yas` S35b · `izin-kuyruk-mesaj` S35d · `izin-kuyruk-yon` S36 S36b (sonraki kardeşleri de sayan kuyruk; S36b boş-temiz korumasıyla birlikte düşer) (`izin` kümesine S35c S35d S36 S36b, `eslestirme` kümesine S35c eklenir).
- ⭐ **Kontrol gruplu gerçek korpus ölçümü (yeniden oynatma, bug-gate #403 F3):** `--tek-atim` yalnız ŞU AN sonuçsuz çağrıyı görür ⇒ "0 olay" yanlış alarm kanıtı DEĞİLDİR. Kanıt: yaşı izin eşiğini aşmış her tamamlanmış ön plan çağrı için kaydın, sonuçtan 1 sn önceki ön eki ayrı köke yazılır ve gerçek CLI `--tek-atim --simdi <sonuç-1 sn> --baslangic 2025-01-01T00:00:00Z` eski ve yeni kodla koşulur; olay karar kaynağıyla (`permissionDecision.source`) çaprazlanır. 2026-11-08 sonucu (bu makine): 16 aday · eski 16 IZIN · yeni 15 IZIN · düşen 1 = config/classifier sıra vakası · kalan 15'in 14'ü kullanıcı kararı, 1 alan yok.
- ⛔ **Bilinen sınır:** eşik 3 dk'dan küçük olamaz (limit + 1 dk) ⇒ lider deneyindeki 75 sn'lik bekleme bu sinyalle görülmez; ask eşleşmesi kaba bölmedir (tırnak içi ayırıcılar da böler; `settings.local.json` ve kullanıcı seviyesi kurallar okunmaz); TaskStop sonrası transkriptteki ret kullanıcı reddiyle aynıdır; sıra yalnız aynı `message.id`'deki kardeşle ölçülür; 180 sn otomatik arka plana alma ve `BASH_*_TIMEOUT_MS` hesaba katılmaz.

## B98 — `izin_bekleme_taramasi` izin/onay olayları gözlemi (2026-11-08)

```
python tests/fixtures/izin_bekleme_taramasi/run.py          # 53/53 (sentetik kayıtlar; ağ/SAP yok)
python tests/run_battery.py izin_bekleme_taramasi --precommit
python scripts/izin_bekleme_taramasi.py --gun 60            # gerçek korpus (salt-okur; makineye özgü sayılar)
```

- **Vektör grupları:** kategori başına METİN-yalnız ve ALAN-yalnız AYRI vektör (V01–V09b; katman başına ayrı vektör — biri sökülünce öbürü tutar, ama katman etiketi değişir ve V01/V06/V34 bunu ölçer) · ONAYLANDI V10 · SINIFLANMADI V11/V11b · sahte olay V12–V16 · GEÇ-ONAY V17–V17f (eşik, `timeout`, arka plan, araç türü, ret ezilmez) · çelişki V19 · eşleşmeyen kimlik V20 · ana oturum V21 · 3. bağlam kök B V22–V25 · pencere çift yön V26a/b · mtime V27a/b · kök yok V28 · olaysız KAPSAM V29 · grep körlüğü V30 · JSON = metin V31 · filtre V32a/b · kullanım V33 · satır biçimi V34 · kök E (her senaryo ayrı dosya): sıra V35 (gerçek vaka biçimi: aynı mesajda 214 sn koşan kardeşin arkasındaki grep, karar config/classifier → GEÇ olayı yok) · V35b (bekleme kardeşin sonucundan: 300 sn, `kuyruk_sn` 30) · V35c (farklı `message.id` sıra sayılmaz) · V36 config/classifier kabulü → GEÇ-OTOKABUL · V36b karar alanı yok → GEÇ-ONAY kalır · V37 KORUMA YÖNÜ (bug-gate-2 F1b): karar `accept/user_permanent` 400 sn → GEÇ-ONAY (GEÇ-OTOKABUL'a kaymaz).
- **Mutasyon kipi → düşmesi İLAN edilen küme** (karar tablosu: tam düştü → 1, sapma → 2, çapa bayat/derlenmez → 3): `zaman-imza` V01 V02 V22 V34 · `zaman-alan` V01 V03 V34 · `kullanici-imza` V04 V19 V21 V23 V32a · `siniflandirici-imza` V06 · `gecici-imza` V07 · `kural-imza` V08 V24 · `hook-imza` V09 · `is-error` V12 · `kabul` V10 V13 · `blob` V14 · `siniflanmadi` V11 V11b · `pencere` V26a · `mtime` V27a · `kapsam` V27a V28 · `satir` (splitlines) V23 V25 · `tz` V22 V23 V24 V25 V32b (kök B koşumu çöker) · `gec-onay` V17 V35b V35c V36 V36b V37 · `gec-limit` V17b · `gec-arkaplan` V17c · `gec-ret` V17e · `kuyruk` V35 V35b · `kuyruk-mesaj` V35c · `otokabul` V36 · `kullanici-kaynak` V37.
- ⛔ **Bilinen sınır (kapsam satırında da):** kullanıcı reddi ↔ liderin TaskStop'u ayırt edilemez (kontrollü deney 2026-11-08); yalnız `the user said:` notu insanı gösterir. GEÇ-ONAY yalnız ön plan Bash/PowerShell'de ölçülür. Pencereyi hangi kuralın açtığı kayıtta çoğu zaman yazmaz.
- **Gerçek korpus, bug-gate #403 düzeltmesi sonrası (bu makine, 2026-11-08, `--gun 120`):** eski kod 21 GEÇ-ONAY → yeni 19 GEÇ-ONAY + 0 GEÇ-OTOKABUL; düşen 2 olay config/classifier sıra vakası (ana + alt).
- **Gerçek korpus sondası (bu makine, 2026-11-08, `--gun 60`, düzeltme ÖNCESİ):** rc 0 · 562 dosya (ana 39 · alt 523) · 92 mtime ile atlandı · 4575 kopya kayıt · 0 bozuk satır · 0 çelişki · 493 olay (onaylandı 362 · hook_bloku 54 · gec_onay 20 · kural_reddi 20 · siniflandirici_reddi 17 · zaman_asimi 11 · kullanici_reddi 7 · gecici 1 · siniflanmadi 1). Sayılar makineye özgüdür; kanıt komuttur.

## B95 — fonksiyon grubu include'u (FUGR/I) yazma + aktivasyon + kilit hata özeti (Q383, 2026-11-07)

```
python tests/fixtures/fugr_include_yazim/run.py                 # 48/48 (offline; sahte ADT oturumu + genericize canlı metadata)
python tests/run_battery.py fugr_include_yazim --kardes kilit_birakma_durustlugu reviewer_tip_kapsam mcp_profil_aktivasyon_offline b0_secim mcp_arac_sinifi --precommit
```

- ⛔ **GRUP KANITI (canlı ÖLÇÜLDÜ 2026-11-08, adt-gateway salt-GET negatif kontrol):** SAP `functions/groups/<g>/includes/<incl>` ucunda URL'deki grubu `containerRef`e GERİ YANSITIR ve 200 döner — dört grubun dördünde (başka var olan Z grup · var olmayan grup · önek kuralını geçen var olmayan kısaltma · doğru grup); tek fark `packageName` (var olmayan grupta yok). ⇒ Kanıt `programs/includes/<incl>` `include:contextRef` type `FUGR/I` + name `SAPL<GRUP>` (`object_types.fugr_include_grup_kaniti`); bu URL grup taşımaz. Sahte oturum yansıtmayı modeller (A9) — "yanlış grup ucu 200 + GERÇEK grup containerRef" varsayan eski kurulum YANLIŞTI.
- ✅ **KANIT KURALI canlıda ÖLÇÜLDÜ (lider, 2026-11-08, DEV salt-GET, `programs/includes/<INCL>`):** `include:contextRefCount="1"`, tek contextRef FUGR/I `SAPL<GRUP>`. Yeni kodla: doğru grup → True · boşluklu/küçük harfli doğru grup → True · başka var olan Z grup · var olmayan grup · önek kuralını geçen var olmayan grup → üçü de False. Kural TEKİL bağlam ister: `contextRefCount` ≠ 1 ya da birden çok farklı FUGR/I contextRef → fail-closed (A10).
- **Vektör grupları:** A = URL/tip yardımcıları (A1 FUGR/I URL'i · A2 grupsuz ValueError · A3 `get_object_url(fugr-include)` fail-closed + kanonik yolu söyler · A4 `include_fugr_baglami` genericize canlı `programs/includes` metadatasından grubu çözer · A5 KONTROL düz program include'u (contextRef PROG/P) → None · A6 `fugr_include_konteyneri` canlı FUGR/I metadatasından grup, bozuk gövde → None · A7 KONTROL `include` tipinin URL'i değişmedi · A8 `fugr_include_grup_kaniti`: yalnız contextRef FUGR/I SAPL<GRUP> kanıttır — başka grup, var olmayan kısaltma, FUGR/F tipi, PROG/P, bozuk gövde, boş grup → False · A9 MODEL: yansıyan metadata eski kanıtla var olmayan grubu da "doğrular", `packageName` yalnız var olan grupta · A10 tekil bağlam: `contextRefCount=2` → False, iki farklı FUGR/I contextRef → False, KONTROL canlı biçim `contextRefCount=1` → True). B = `lock_object` özeti (B1 TK/103 metni `Deneme sonuçları:` satırında + S_DEVELOP önerisi YOK · B1c CSRF 403 → token yenilemesi GERÇEKTEN koşar ve yenileme sonrası 403'ün T100'ü özete girer · B2 gerçek yetki metni → S_DEVELOP önerisi KALIR (kontrol) · B3 gövdesiz 403 → "sebep ÖLÇÜLEMEDİ" · B4 404×3 → NO_LOCK_SUPPORT aynen). C = `push_fugr_include` + `push_object(include)` (C1/C1b sıra: metadata GET → ETag → kilit → PUT `/source/main` → unlock → aktivasyon → active readback · C2 contextRef SAPL<başka grup> (FUGR/I ucu `--group`u yansıtsa da) ve C3 `programs/includes` 404 → kilit ve PUT YOK · C4 readback farkı → başarı değil · C5 `--type include` + FUGR/I contextRef → kilitten ÖNCE `FugrIncludeTypeError` · C6 düz include ve C7 L-öneksiz FUGR-bağlamlı include → eski yol, CMOD regresyonu yok · C8 metadata GET istisnası → ön-kontrol ÖLÇÜLEMEDİ, eski akış · C9 boşluklu/küçük harfli grup normalize · C10/C11 CLI yolunda ADR 0005-A: grup Z/Y değil ya da include `L<GRUP>` önekli değil → `GuardrailViolation`, hiçbir GET/kilit yok · C12 `SAPClient.activate_object`: önek kuralını geçen YANLIŞ grup (`LZSD001_FGF01` + `ZSD001`, SAP yansıtır) → contextRef ≠ SAPLZSD001 → False, aktivasyon POST'u yok; doğru grup aktive · C13 önek kuralını geçen VAR OLMAYAN grup (`ZSD001_F`, SAP 200 + yansıtma) → ETag/kilit/PUT YOK). D = CLI (D1 `--group` eksik → exit 2 · D2 `--type include` ile yersiz `--group` → exit 2 · D3 `--source-file` eksik → exit 2 · D4 `push_fugr_include(group=...)`'a doğru dağıtım). E = MCP (E1 push FUGR/I yolu · E2 grupsuz aktivasyon → `group_required`, SAP'ye hiç istek yok · E3 gruplu aktivasyon FUGR/I ucunda + worklist sondası doğruladı · E4 içerik readback FUGR/I'da da koşar (kayıttaki grupla) · E5 KONTROL `group` + class → `group_not_applicable` · E6 guardrail: include `L<GRUP>` önekli değil ya da grup Z/Y değil → ADR_0005_A, yazma yok · E7 `_activation_uri`: grupsuz None, gruplu FUGR/I URL'i, class aynen · E8 oturumdaki push kaydının grubu farklı → `fugr_group_mismatch` · E9 önek kuralını geçen yanlış grup → `fugr_group_unverified`, aktivasyon POST'u yok · E10 `also` içinde FUGR/I (öğe ya da birincil) → `fugr_include_also_unsupported`, SAP isteği yok · E11 var olmayan önekli grup → `fugr_group_unverified`). L = `adt_lock_check` (L1 `fugr_include` + grup → contextRef kanıtı + sonda FUGR/I URL'iyle · L2 grupsuz → `group_required`, SAP isteği yok · L3 var olmayan önekli grup → `fugr_group_unverified`, kilit ucu SORULMAZ · L4 KONTROL `/adt/locks` 404 → `kilit_belirsiz` `locked: null` (hayır DEĞİL) + grup + class → `group_not_applicable`).
- **Mutasyon kipi → düşmesi İLAN edilen küme** (bataryanın karar tablosu: tam düştü → 1, sapma → 2, çapa ≠ 1 kez ya da derlenmez → 3): `yol` A1 C1 C12 E1 E3 E7 L1 (kanıt `programs/includes`ten geldiği için yanlış FUGR/I URL'i sahte oturumda yazımı durdurmaz; yakalayanlar URL'i ölçen vektörler) · ⭐ `kanit-kaynagi` (eski FUGR/I containerRef kontrolüne dönüş) C2 C3 C12 C13 E9 E11 L1 L3 · `grup-dogrulama` (kanıt yok sayılır) C2 C12 C13 E9 E11 L3 · `varsayilan-kapali` C3 · `kanit-ad` A8 C2 C12 C13 E9 E11 L3 · `kanit-tip` A8 · `kilit-grup-kaniti` L3 · `kilit-url` L1 · `kilit-grup-zorunlu` L2 · `kanit-sayac` A10 · `kanit-coklu` A10 · `grup-strip` C9 · `cli-ad-alani` C10 C11 · `istemci-akt-kaniti` C12 · `mcp-grup-kaniti` E9 E11 · `mcp-push-kaydi` E8 · `mcp-also-red` E10 · `include-red` C5 · `l-onek` C7 · `t100` B1 B1c B2 · `yetki-kosulsuz` B1 B3 · `csrf` B1c · `cli-grup` D1 · `mcp-push-yolu` E1 E4 · `mcp-grup-zorunlu` E2 · `mcp-aktivasyon-yolu` E3 E4 · `mcp-readback` E4.
  - Grup kanıtı iki katmanda (MCP `adt_activate` + `SAPClient.activate_object`) ⇒ katman başına ayrı kip: `mcp-grup-kaniti` kapatılınca istemci yine reddeder ama hata kodu `activation_failed` olur — E9 kodu ölçtüğü için düşer.
  - `yol` gerekçesi (2026-11-08 modeli; önceki "C2/C3 DÜŞMEZ, yanlış URL'de metadata 404" gerekçesi YENİ MODELDE GEÇERSİZ — kanıt artık FUGR/I ucundan değil `programs/includes`ten gelir): yanlış FUGR/I URL'i kanıtı etkilemez, sahte oturumda yazım sürer ⇒ C1b C4 C9 E4 E9 geçer (ölçüldü); yakalayanlar URL'i ölçen vektörler (A1 C1 C12 E1 E3 E7 L1).
  - B1 özet satırının KENDİSİNİ ölçer: öneri satırı da `TK/103` taşıdığı için yalnız "çıktıda TK/103 var" kontrolü `t100` mutasyonunu kaçırıyordu (ilk koşumda sapma 2).
- ⛔ **Kardeş tabanları:** `kilit_birakma_durustlugu` B6 `_kilit_birak` çağrı sayısı 9 → 11 (yeni iki çağrı `push_fugr_include`'da) · `b0_secim` P3 27 → 28 (`O:fugr_include_yazim`) · `reviewer_tip_kapsam` üç eşanlamlı anahtar · `mcp_profil_aktivasyon_offline` `_activation_uri`'yi AST ile ayıklar ⇒ fonksiyon komşu yardımcıya (`_fugr_include_mi`) dayanamaz; satır içi try-import + literal yedek kullanır.
- **Canlı reçete (adt-gateway, yazma onaylı turda; istek numarası kodda/fixture'da SABİT DEĞİL):** `python scripts/push_object.py --name <INCL> --type fugr-include --group <FG> --source-file <dosya> --transport <TR_ISTEK>` ya da MCP `adt_push_source(name=<INCL>, object_type="fugr_include", group=<FG>, ...)` + `adt_activate(..., group=<FG>)`. Dört ölçüm: ① `functions/groups/<fg>/includes/<incl>/source/main?version=active` readback `rstrip` md5'i yerel dosyayla eşit ② ana programda (`SAPL<FG>`) `INCLUDE <INCL>` satırı duruyor ③ inaktif liste o grup için 0 kayıt ④ aktivasyon sondası OK. Ön sonda (salt GET, 2026-11-07 DEV): FUGR/I ucu 200 + ETag · `programs/includes/<incl>` de 200 ama `include:contextRef` FUGR/I ⇒ OKUMA iki yoldan, YAZMA yalnız FUGR/I yolundan. ⚠ ⑥ "kilit kalmadı" `adt_lock_check(..., "fugr_include", group=)` ile ÖLÇÜLEMEZ: 2026-11-08 salt-GET `GET /sap/bc/adt/locks?objectRef=` FUGR/I include URL'i, `programs/includes` URL'i ve FUGR/F grup URL'i (kontrol) için üçünde de 404 ⇒ araç `kilit_belirsiz` (`locked: null`) döner; kilit kalıntısı SM12'de elle doğrulanır. Canlı negatif kontrol için önek kuralını geçen VAR OLMAYAN grup (`<GRUP>_T` tipi kısaltma) kullanılır — öneki geçmeyen grup ADR_0005_A guardrail'inde zaten düşer.
- **DOĞRULANAMADI:** gerçek kimlik akışında 401/302 → login sayfası dönerse grup kanıtı GET'inin sonucu (200 olmayan her kod fail-closed; 200 + HTML login gövdesi contextRef taşımadığı için yine red — sahte oturumla ölçülmedi) · FUGR/I kilidinin hangi stratejiyle alındığı (canlı kilit bu turda yok) · canlı TK/103 gövdesinin birebir biçimi (fixture standart `exc:exception` XML'i kullanır; ham kanıt kayıp) · CMOD `ZX` include'unun `programs/includes` kilidi (eski yol korundu, ölçülmedi) · `_find_existing_transport` ve R3TR ön-kaydı FUGR/I için (bu yolda koşmaz).
- **KAPSAM DIŞI:** FUGR include YARATMA (`create_object` PROG/I denemeleri dokunulmadı) · `get_adt_type_from_url` FUGR/I URL'ini `FUGR/F` sayar (lib `activate_object` tohum tipi; 2026-10-30 canlı elle reçete bununla çalıştı) — lider kararıyla dokunulmadı.

## B96 — `check_cds_currency_reference` tablo/yapı CURR referans alanı: alan yok · tip sözlük dışı · başka tablo (DEV_CORE Issue #399, 2026-11-08)

```
python tests/fixtures/cds_curr_referans_tipi/run.py                 # 43/43 (offline; alt süreç + sahte sap_adt_lib)
python tests/run_battery.py cds_curr_referans_tipi --kardes cds_curr_satir_yorumu cds_curr_kaynak_tipi cds_curr_eksik_annotation populate_tables_unit_kind cds_qty_in_expression id_tekilligi checklist_check b0_secim sap_gate_skip_sozlesmesi reviewer_skip_sozlesmesi core_index_kapsam --precommit
python scripts/validators/check_rule_gate_coverage.py             # rc 0, DELİK 0 (checklist ID/metin değişiminden sonra)
```

- **Taban ölçümü (kontrol grubu):** koşucu `--kok <scripts_dizini>` alır; taban ağacı `git archive <taban_sha> scripts/validators scripts/utils | tar -x -C <scratch>` ile kurulur (repoya yazılmaz; sığ klonda taban SHA yoksa bu adım yalnız yerelde koşar). b0bcfac'ta 7/34; ilk düzeltme turu `99f2454`'e karşı 23/34 (bug-gate F1/F3/F4/F5 vektörlerinin hepsi KIRMIZI). ⚠ Yeni kodda rc 1 bekleyen vektörlerin tabandaki rc'si de 1'dir (R2b R7b R7d S3 B1 K1 R4b S2 R5: BLOCKER başka gerekçe/ID ile) ⇒ rc düzeyinde bug-gate turunda sıkılaştırma YOK; istisnalar Q1 (tabanda rc 0, bilinçli sıkılaştırma: `'.waers'` qualified sayılmaz) ve R5b (tabanda rc 0: ilk turun sözlük genişlemesi — `konwa` CUKY sayılınca başvurulmayan marker'sız alan da BLOCKER). DEV_CORE #402 Faz B-1: taban `f15becb` `--kok` 37/43 — düşen tam küme Y1a Y1b Y2 Y3 Y3b Y5; KONTROL Y1k Y3k ve ÇAPA Y3c tabanda yeşil (Y3c bugünün korumasını taşır: `--` satırındaki `/*` maskeyi açarsa geri kalan ihlal "temiz" olur).
- **Ağaç bağımsızlığı:** her vektör ALT SÜREÇLE koşar (aynı süreçte iki ağaç `sys.modules` önbelleğiyle karışır). Mutasyon kipleri `scripts/validators` + `scripts/utils`'i geçici dizine kopyalayıp yamayı orada uygular — gerçek ağaca `_mutant_*` yazılmaz.
- **Vektör grupları:** R = Issue sınıfı (R1 `konwa` referansı auto + `--type table` · R2 Z'li CUKY DTEL'i → WARNING `tabloda var ama` · R3 `'t001.waers'` → INFO C-TBL-CUR-02 + "temiz" · R4 BÜYÜK harfli tanım + karışık harfli başvuru = aynı tablo · R4b aynı + alan yok → BLOCKER · R5 yeni üye `konwa` marker denetimine girer · R5b başvurulmayan `konwa` alanı marker'sız → BLOCKER (sözlüğü tek başına ölçer) · R6 `konws` · R7 KARDEŞ yerleşik `abap.cuky` alanına başvuru temiz · bug-gate F1: R2b Z'li CUKY marker'sız → C-TBL-CUR-04 BLOCKER · R7b `abap.cuky` marker'sız → BLOCKER · R7c `abap.cuky(5)` marker'lı temiz · R7d `abap.cuky( 5 )` marker'sız, araya boş satır → BLOCKER · F3: Q1 `'.waers'` → C-TBL-CUR-03 qualified değil, INFO YOK · F4: B1 blok yorumdaki `define table <eski_ad> {` kimliği almaz → alan yok BLOCKER). K = korunan BLOCKER'lar (K1 alan yok · K2 CURR annotation eksik · K3 qualified değil · K4 `waers` marker eksik · K5 QUAN annotation eksik · K6 KONTROL temiz, INFO/WARNING yok). S = 3. bağlam `define type` (S1 temiz · S2 alan yok C-STR-CUR-04 BLOCKER · S3 Z'li CUKY marker'sız C-STR-CUR-05 BLOCKER · S4 Z'li CUKY marker'lı C-STR-CUR-04 WARNING). ID'ler: referans tabloda C-TBL-CUR-02 / yapıda C-STR-CUR-04 · marker C-TBL-CUR-04 / C-STR-CUR-05. P = kardeş tüketici `classify_unit_kind` (P1 Z tutar + `konwa` → currency · P2 `kmein` → quantity · P3 KONTROL `waers` · P4 `konms`). RR = gerçek giriş `run_review --json`, geçici kopya + SAHTE `sap_adt_lib` (ağ yok): RR1 table_creation + `konwa` / RR2 struct_creation + `konwa` → currency kapısı PASS **ve stderr'de WARNING/BLOCKER yok** · RR3 Z CUKY → PASS + uyarı stderr'de · RR4 KONTROL alan yok → FAIL. · Y = #402 (PR #400 bug-gate LOW): Y1a/Y1b blok yorum içindeki `@Semantics.currencyCode : true` marker sayılmaz → C-TBL-CUR-04 BLOCKER · Y1k KONTROL yorum arada + gerçek marker temiz · Y2 `'tablo..curr'` → C-TBL-CUR-03 qualified değil, INFO YOK · Y3 `-- … /*` satırı maskeyi açmaz → yerleşik `abap.cuky` görünür, temiz · Y3k KONTROL aynı satır `//` · Y3c ÇAPA `-- … /*` sonrası annotation'sız CURR → BLOCKER · Y3b satır sonu `-- tutar` alanı düşürmez → annotation eksik BLOCKER · Y5 EK-3 CDS `t.curr as Curr` (CUKY) tutar sayılmaz.
- **Mutasyon kipi → düşmesi İLAN edilen küme** (KOŞUMDAN türetildi; çapa ≠ 1 kez → exit 3, EKSİK **ya da FAZLA** düşen → SAPMA 2 (#402 Y4: koşucu önceden yalnız eksiği sayıyordu, ilan kümeleri koşumdan sapmıştı), tam küme düştü → 1): `tip-blocker` R2 S4 RR3 · `alan-yok` R4b B1 K1 S2 RR4 · `baska-tablo` R3 · `harf` R4 R4b · `ad-harf` R4 R4b · `info` R3 · `info-ihlal` R3 · `yerlesik` R7 R7b R7c R7d Y3 Y3k · `marker-yerel` R2b R7b R7d Y1b S3 · `yerlesik-marker` R7 R7c Y3 Y3k · `bos-parca` Q1 Y2 · `blok-yorum` B1 · `id-yapi` S2 S4 · `id-marker` S3 · `sozluk-cuky` R1×2 R4 R5b R6 S1 P1 RR1 RR2 (R5 bug-gate F1 sonrası yerel başvuru yolundan da BLOCKER aldığı için sözlüğü ayırt etmez → yerine başvurulmayan alanlı R5b) · `sozluk-unit` P2 P4 · `y1-maske` Y1a Y1b · `y3-maske` Y3c · `y3-kirp` Y3b · `sozluk-curr` Y5.
  - ⛔ `y3-maske` altında Y3 YEŞİL kalır (ölçüldü): Y1 ile `parse_source` da maskeli okuduğundan hiç alan kalmaz ⇒ boş-temiz. "temiz" bekleyen vektör maskenin AŞIRI açılmasını göremez; çapa ihlal taşıyan Y3c'dir.
  - ⛔ RR1/RR2 yalnız `status == PASS`'a bakarsa `sozluk-cuky` KAÇAR (ölçüldü: ilk koşumda SAPMA 2) — düzeltmeden sonra sözlük boşluğu da WARNING'le PASS verir. Ayırt edici ölçüt stderr'in uyarısız olmasıdır.
- **Tüketici korpusu (salt-okuma, isteğe bağlı):** tüketici projenin `<source_root>` altındaki `define|extend table|structure|type` taşıyan dosyalarda eski ↔ yeni validator; beklenen: fark yalnız Issue sınıfında (rc 1 → 0 · BLOCKER → WARNING/INFO · ya da yeni CUKY üyesi tipli alanda "tabloda yok" yerine "marker eksik" BLOCKER'ı, rc aynı). Ölçüldü 2026-11-08 (bug-gate sonrası): 64 dosya, rc dağılımı eski = yeni (56×0 + 8×1), içerik farkı 1 (yapı, `konwa` tipli alan marker'sız), yalnız-ID farkı 6 (yapı dosyalarında C-TBL-CUR-04 → C-STR-CUR-04/-05). Kıyasta ID'yi maskeleyip içerik farkını ayrı say.
- **DOĞRULANAMADI:** CUKY olmayan alana başvurunun SAP aktivasyonunda reddedildiği (WARNING metni bunu söyler; canlı ölçülmedi) · `lager`'ın başka sürümlerde DTEL olup olmadığı.
- **KAPSAM DIŞI:** canlı DD04L'den tip okuma · `extend type` başvurularının tablo kısmı (kendi adı çözülmez → eski davranış) · QUAN referans alanı varlık denetimi · UNIT marker denetimi · `parse_source` CDS (`ddls`) yolunun blok yorumu maskelememesi (#402 Y1 yalnız tablo/yapı yolu) · yapı yolunda C-TBL-CUR-03 ID'si (checklist C-STR-CUR-02/03).

## B97 — müşteri namespace'i (`/<NS>/`) tek ad politikası (Q393 / DEV_CORE Issue #397 Parti 1, 2026-11-08)

```
python tests/fixtures/q393_namespace_ad_politikasi/run.py      # 59/59 (offline; SAP'ye istek yok)
python tests/run_battery.py q393_namespace_ad_politikasi --kardes b0_secim ad_kabul_tam_dize fugr_include_yazim --kardes-tam --precommit
```

- **Taban ayırt ediciliği (yeniden üretim):** `git archive b0bcfac scripts mcp_servers` → kum; yeni `scripts/utils/ad_politikasi.py` ile fixture klasörünü kuma kopyala; `Q393_GIT_KOK=<repo> python <kum>/tests/fixtures/q393_namespace_ad_politikasi/run.py` → **22/35**, kırmızı: G1 G2 G4 G6 G7 L1 L2 L3 F2 F3 F7 F8 S1. Yeşil kalanlar kontrol ya da yalnız modülü ölçen vektörlerdir (Y*, G3 G5 G8 G9 G10, L4, F1 F4 F5 F6, S2 S3, K*).
- **Vektör grupları:** Y = yapılandırma (yok/boş · satır içi + blok · küçük harf · skaler → hata · geçersiz öğe → TÜM liste kapalı · env okunmaz · okunamayan yaml) · G = MCP guardrail (kayıtlı NS kabul, kilit nesnesi dahil · kayıtsız red + mesaj · boş gövde · LF · `E/NS/` · hatalı yapılandırma · silme · ⭐ G8/G9 kontrol grubu: 27 ad × 5 tip tabanla karşılaştırılır) · L = `sap_adt_lib` üç doğrulayıcı + L4 taban eşliği · F = FUGR önek/ana program, ad alanı, grup kanıtı (canlı biçim genericize: `canli/ns_progs_include_meta.xml`), MCP önek kuralı · S = `sap_set_object_description` kapısı (ağsız: kapı geçerse `_main_url` sentinel'i durdurur) · K = taban kodunun NS'i reddettiğinin kanıtı.
- **Mutasyon kipi → düşmesi İLAN edilen küme:** `ns-kapali` G1 G4 G7 L1 L2 L3 F2 F3 F8 S1 · `ns-dolar` G4 · `ns-bos-govde` G3 L1 · `yapi-kismi` Y5 G6 · `env-okunur` Y6 · `kayitsiz-kabul` G2 G6 G7 G8 L1 L2 L3 L4 F2 F5 S2 · `ff-z-grupta` F4 F5 · `ff-kayit-sarti` F5 · `onek-eski` F1 F2 F8 · `guardrail-eski` G1 G4 G7 F8 · `paket-ns-yok` L2 · `kilit-zy-yok` G8 G9 G10 · `harf-duyarli` G8 G9.
  - G4 iki kipte düşer çünkü pozitif kontrolü (`/NSPC/X` kabul) taşır.
  - `kayitsiz-kabul` G8/L4'ü de düşürür: yapılandırmasızken `/SCWM/X` kabul edilir ⇒ taban eşliği bozulur (beklenen).
- ⛔ **Kardeş tabanları:** `ad_kabul_tam_dize` M1/M2 çapası `guardrails._CUSTOMER_PREFIX/_LOCK_PREFIX` → `utils/ad_politikasi._ZY/_KILIT_ZY` (karar artık orada) · `b0_secim` P3 28 → 29 (`O:q393_namespace_ad_politikasi`).
- **Canlı ölçüm (lider izinli salt-okur, 2026-11-08):** ① kilit nesnesi: TADIR `ENQU` + ad `/%` = 1555; `NOT LIKE '/%/E%'` = 144 (SAP'nin kendi namespace'lerinde E'siz kilit nesnesi var) ⇒ namespace'te ENQU özel kuralı yok. ② `programs/includes/<incl>` contextRef: namespace'li 3 grup (TOP/U01/UXX) → `FUGR/F` + grup adı; namespace'siz 2 grup → `FUGR/I SAPL<GRUP>`; `programs/includes/<ns>sapl<fg>` 404 (ana program include değil).
- **DOĞRULANAMADI:** müşteriye kayıtlı bir namespace'te uçtan uca yazım (ölçülen sistemde kayıtlı müşteri namespace'i ölçülmedi; SAP'ye yazma bu turun kapsamı dışı) · müşteri namespace'inde contextRef biçiminin SAP namespace'leriyle aynı olduğu (ölçülen 3 grup SAP'nin) · TRNSPACE rol/lisans alanları (Parti 3: `NAMESPACE, ROLE, LICENSE, EDITFLAG, SSCRFLAG, SAPFLAG, GEN_ONLY, MT_TYPE`).
- **KAPSAM DIŞI (Parti 2/3):** ADT URL kodlaması (`populate_*` ham `/{name}`), yerel dosya adı `/`↔`#`, tip bazlı uzunluk, `scaffold_classic_program`/`push_textpool`/`pull_msag_textpool`/`_pbe_msag_textpool`/`populate_dataelements`/`check_dtel_creation_labels` · `standards/01-naming.md` namespace bölümü · `ix_doctor` TRNSPACE kontrolü · dynpro FM guard'ı (SAP tarafı ABAP).

### B97-2a — ADT URL yol parçası + Parti 1 bug-gate kapanışı (2026-11-08)

```
python tests/fixtures/q393_namespace_ad_politikasi/run.py      # 59/59 (offline; #402 B-2 +R7c)
python tests/fixtures/fugr_include_yazim/run.py               # 50/50
python tests/run_battery.py q393_namespace_ad_politikasi
python tests/run_battery.py fugr_include_yazim
```

- **Yeni vektör grupları:** R = namespace kökü bağlantı dizini (R1 gerçek `find_conn_file` geri düşüşüyle · R2/R3 `--cwd B` · R4 açık root ayrışması) + önbellek (R5) + yapılandırma sertleştirme (R6 mükerrer anahtar · R7 `/___/` (yalnız `_`) · R7c 2 karakterli namespace (`/AB/`) → TÜM liste kapalı + hata, KONTROL `/NSP/` (3) kabul (#402 Faz B-2: namespace gövdesi TEK gramerden, `ad_politikasi.NS_GOVDE` = 3-8 karakter; eski `{1,8}` yapılandırma katmanı ile validator grameri ayrışıyordu) · R8 ASCII-dışı öğe · R9 gövdede Unicode) + R10 tek FUGR/* · U = URL (U1 Z kontrol · U2 kodlama · U3 çift kodlama YOK · U4 ters · U5 `include_fugr_baglami` · U6/U7 11 kurucu taban eşliği + NS kodlu · U8 AST kalıntı) · D = DTEL kapısı (D1 NS geçer · D2 kayıtsız red · D3 kontrol) · K4 taban `include_fugr_baglami` kodlu dönüyordu.
- ⛔ **Fixture bağlantı yolunu SABİTLER** (`proje()` → `_baglanti(d)`): `sap_adt_lib.conn_path` modül yüklenirken ortamdan çözülür; worktree provizyonunun `.conn_adt`'si ölçüme sızarsa namespace listesi o dizinden okunur ve P1 vektörleri sahte FAIL verir. Kaldırma.
- **Mutasyon kipi → ilan edilen küme (yeni):** `kok-proje` R1 R2 R4 · `kok-ayrisma` R4 · `onbellek-kalici` R3 R5 · `mukerrer-anahtar` R6 · `ns-harfsiz` R7 · `ns-uzunluk` R7c (#402 B-2: `NS_GOVDE` `{3,8}` → `{1,8}`) · `ns-ascii-oge` R8 · `ns-unicode` R9 · `coklu-yalniz-fi` R10 · `url-lower` U2 U3 U7 · `url-cift` U3 · `baglam-kodlu` U5 · `kurucu-geri` U7 U8 · `url-kalinti` U8 · `atama-kalinti` U8 · `dtel-zy` D1. Genişleyen eski kümeler: `ns-kapali` +R3 R5 R9 D1 R7c (#402 B-2) · `kayitsiz-kabul` +R1 R2 R4 R5 D2 · `yapi-kismi` +R7 R8 R7c (#402 B-2) · `ff-z-grupta` +R2 · `ff-kayit-sarti` +R2 · `guardrail-eski` +R3. `fugr_include_yazim`: `include-red` C5 C14 · `l-onek` C7 C15 · `l-onek-ns` C14 · `baglam-kodlu` C14 · `kanit-kaynagi` çapası `root=get_explicit_working_dir()` ile güncellendi.
- ⛔ **Kardeş kum:** `sap_gate_skip_sozlesmesi` validator'ı kuma kopyalar; validator artık `utils.ad_politikasi`'yı import ettiği için kum `scripts/utils`'i de taşır (yoksa ModuleNotFoundError → 39 vektörün çoğu FAIL; `b0_secim` V12 bunu seçili koşumda yakaladı). Ölçüm: değişiklikle 20/21 · iki validator HEAD'e alınınca yeşil · kum düzeltmesiyle 21/21 + `sap_gate_skip_sozlesmesi` 39/39 + 8 kip.
- **Batarya sonuçları (2026-11-08):** `q393_namespace_ad_politikasi` 29/29 (taban 57/57 + 28 kip) · `fugr_include_yazim` taban 50/50 + 29 kip · `sap_gate_skip_sozlesmesi` 9/9.
- **Bug-gate-2 (2026-11-08) eklemeleri:** **R11** `.conn_adt` çözülemedi (gerçek `find_conn_file`, açık dizin, dosya YOK) + env `ADT_SAP_URL` + `CLAUDE_PROJECT_DIR=<listesi /SCWM/ /NSPC/>` → `/SCWM/` `/NSPC/` RED + gerekçe "çözülemedi" · Z/Y ve `EZ…` kilit AYNEN kabul. **U8** dosya listesi koddan türetilir (attic/tests hariç, bugün 35; ≥30 dosya ve `push_bo_atomic` listede olmalı; yoksa vektör düşer — listenin kendisi de ölçülür). Yeni kipler: `baglantisiz-kok` R11 · `bo-atomic-lower` U8; `kok-proje` kümesi R1 R2 R4 **R11** · `kayitsiz-kabul` ve `kilit-zy-yok` +R11; `kok-ayrisma` çapası 4 boşluk girintiye taşındı. ⛔ `proje()` artık dizine sahte `.conn_adt` yazar (`baglanti=False` yalnız R1/R11): bağlantısız süreçte namespace kapalı olduğu için kabul vektörleri gerçek bir bağlantı ister; Y1/Y2 gibi birden çok kök okuyan vektörler `nsy(A, r)` ile bağlantıyı her okumada o köke sabitler.
- **DOĞRULANAMADI:** namespace'li adla uçtan uca SAP yazımı (SAP'ye yazma bu turun dışında; URL biçimi yalnız salt-GET ile ölçüldü) · `checkrun` `triggeringUri`'nin namespace'li nesnede kodlu mu ham mı döndüğü (iki taraf `.lower()` ile kıyaslanır; ölçülmedi).

## B100 — tek ad grameri: validator'lar nesne adını `ad_politikasi`'ndan yakalar (DEV_CORE #402 Faz A + B-2, 2026-11-08)

```
python tests/fixtures/validator_ad_deseni/run.py      # 45/45 (offline; alt süreç, kum; SAP'ye istek yok)
python tests/fixtures/validator_ad_grameri/run.py     # 6/6  (statik AST; KAPSAM satırı her koşumda)
python tests/run_battery.py validator_ad_deseni --kardes validator_ad_grameri q393_namespace_ad_politikasi sap_gate_skip_sozlesmesi cds_curr_referans_tipi --kardes-tam --precommit
# checklist_check.py degisirse ayrica: python tests/run_battery.py checklist_check --precommit  (39 kip; bu PR _std GEVSETME tasir)
```

- **Değişmez:** `/` ile başlayan nesne adı hiçbir validator'da sessizce "kapsam dışı / OK" sayılmaz — ya katı gramerle (`AD_DESENI` = `(?:/[A-Z0-9_]{3,8}/)?[A-Z0-9_]+`, ASCII) ayrıştırılıp DENETLENİR, ya `IX-GATE-STATUS … measured=false reason=ad-cozulemedi|namespace-kayitsiz` (cds_currency: exit 2) verir. Yakalama iki katmanlı: `AD_ADAYI` gevşek (her `/…` belirteci) → `ad_coz` katı. Müşteri kararı `musteri_karari` (`customer_namespaces`, project.yaml; bağlantı dosyasının dizininden — B97).
- **Taban ölçümü (kontrol grubu):** TAM taban ağacı: `git archive e52ad6f | tar -x -C <scratch>` (yalnız `scripts` YETMEZ — checklist_check `playbook/checklists`'i okur; eksik ağaç N7 ailesini sahte düşürür — ilk ölçüm 11/44 bu yüzden yanlıştı); fixture'ı `<scratch>/tests/fixtures/validator_ad_deseni/` altına kopyalayıp oradan koş → **13/45**; yeşil kalanlar: kontrol grubu E1 E6 E7 R1 R3 C1 C3 A0 B0 N1 N5b + N7c + N7e. N7c tabanda da yeşil çünkü eski `startswith(("z","y"))` kayıtsız `/nspc/t01`'i zaten standart sayıyordu — gevşetmenin (`_std` kayıtlı NS) koruma vektörüdür; N7e tabanda yeşil çünkü taban `#ns#` dosya adını hiç çözmüyordu (sessiz geçiş) — `be01-dosya` mutantını yakalayan vektördür. `validator_ad_grameri --kok <scratch>` → G1 + G6 KIRMIZI, 29 işaretsiz ihlal (11 dosya).
- **Vektör grupları (`validator_ad_deseni`):** E/RR/A/B/P = Faz A (managed_etag anahtar sözcük + `managed with … save` + `*.asbdef` taramaları) · R reuse_gate (R2 NS duplicate WARNING — ad AYRIŞTIRILDI · R2b `/AB/` → ad-cozulemedi) · C readonly (C4 kayıtsız NS → namespace-kayitsiz · C4a `/AB/` → ad-cozulemedi · C4b KAYITLI NS + BDEF yok → Kural B BLOCKER · C5 run_review tüketicisi measured=false okur) · N1/N1b active_version · N2/N2b struct_consistency (ad / alan) · N3/N3b struct_field_dtel_active · N4/N4b table_field_drop (K2 / alan) · N5 std_table_fields kayıtsız NS · N5b KONTROL kayıtlı NS müşteri sayılır · N5c `/AB/` · N6 cds_currency alan adı çözülemedi → exit 2 · N6b/N6c NS CURR alanı ayrıştırılır (marker / annotation BLOCKER; taban bu girdide "temiz") · N7… checklist BE-01 (N7 kayıtsız `#nspc#` dosya FAIL · N7b/N7f `#ab#` ÖLÇÜLEMEDİ · N7c kayıtsız NS tabloya UPDATE FAIL · N7d kayıtlı NS tabloya UPDATE PASS · N7e kayıtlı `#nspc#` dosya PASS) · U1 ASCII kilidi (`ı`/`ſ`/KELVIN `K` → geçersiz; IGNORECASE Unicode katlaması `(?a:` olmadan kabul eder).
- ⛔ **Kayıtlı namespace kumu:** `_yeni_kum(ns=True)` `customer_namespaces: ["/NSPC/"]` + SAHTE `.conn_adt` (`https://sahte.invalid`) yazar; `kos()` env'e de `ADT_SAP_*=sahte` zorlar. ad_politikasi listeyi ÇÖZÜLEN bağlantı dosyasının dizininden okur — `.conn_adt`'siz kumda namespace kabulü KAPALI (B97 R11).
- **Mutasyon kipi → düşmesi İLAN edilen küme** (KOŞUMDAN, batarya `--kardes-tam` 2026-11-08: 20/20 kip tam küme; çapa ≠ 1 → 3, eksik/fazla → 2, tam → 1): `managed-ad` E2 E5 RR1 · `managed-ek1` E3 E4 · `managed-capa` E7 · `reuse-k2` R2b · `reuse-eski-desen` R2 · `readonly-k2` C4a · `readonly-asbdef` C2 · `audit-asbdef` A1 · `backtick-yuruyus` B1 · `backtick-suzgec` B1 · `naming-asbdef` P1 · `struct-k2` N2 · `dtel-ns` N3 · `drop-k2` N4 · `drop-alan` N4b · `stdtab-ns` N5 · `curr-alan` N6 · `be01-std` N7d · `be01-dosya` N7 N7e · `ascii` U1 (`AD_DESENI` `(?a:` → `(?:`). `validator_ad_grameri`: `reuse-eski-desen` G1 · `tablo-eski-desen` G1 · `dedektor-kor` G3.
- **Geri dönüş koruması (`validator_ad_grameri`):** `scripts/validators/*.py`'deki her `re.<fonk>(desen)` çağrısının sabit parçaları + adla gömülen değişkenler birleştirilir; nesne anahtar sözcüğünden (define/table/structure/view/entity/class/report/from/join/behavior for/include/update/into/modify/delete/insert/type/function — kaynakta sözcük sınırlı; `CLASS-METHODS`/`TYPES` sayılmaz) sonra 0-40 karakter içinde kendi ad sınıfını yakalayan grup = ihlal. `AD_ADAYI`/`AD_DESENI`/`NS_GOVDE` içeren desen bağlıdır. İSTİSNA koddan türetilir: desen satırında ya da üstündeki 3 satırda `# ad-grameri: <gerekçe>` (gerekçesiz işaret G2'yi düşürür). Bugün 3 işaret (checklist_check be57/be85 yerel tip/değişken adları).
- **BAKILMAYAN (KAPSAM satırı da basar):** `re.*` dışı eşleme (`startswith`/`split`/`fnmatch`) · çalışma zamanında birleştirilen desen parçaları · `scripts/validators` dışı dosyalar · ad grubu anahtar sözcükten 40 karakterden uzakta.
- **Bilinçli bağlanmayanlar (envanter, `--listele` ile yeniden üretilir):** kimlik/ID desenleri (id_uniqueness, rule_gate_coverage, checklist ID'leri) · parametre adları (fm_signature_doc_sync) · XML önekleri (list_view_grid, ui5_traps) · yol desenleri (hook_injected_paths, itg_signoff, project_root_resolution) · öznitelik değerleri (`adtcore:version`, `masterLanguage`) · association adları (rap_byassoc) · cds_qty alan/alias ve `=>` adlı argümanlar · cds_currency `_DEFINITION_RE` (yalnız tür tespiti), `_ELEMAN` alias'ı ve CDS eleman adları (yerel tanımlayıcı; NS eleman adı ÖLÇÜLMEDİ) · checklist_check yerel DATA/TYPES/METHODS · run_review gate-status satırı · abaplint sonuç satırı · std_table_fields alias kısmı.
- **DOĞRULANAMADI:** kayıtlı müşteri namespace'iyle canlı SAP'de uçtan uca validator koşumu (kayıtlı müşteri namespace'i ölçülen sistemde yok) · namespace'li STANDART tablonun ADT source ucunun güvenilirliği (std_table_fields bu yüzden ÖLÇÜLEMEDİ verir, sorgulamaz).
- **KAPSAM DIŞI:** TRNSPACE çapraz kontrolü · paket–namespace uyumu · `sap-client=100` sabit kodlaması (table_field_drop · struct_consistency · struct_field_dtel_active · standard_table_fields — ayrı sınıf, raporlandı) · dosya adı YAZMA yönü `/`→`#` (Parti 2b).
- ⛔ **Mutant ağacı `playbook/checklists`'i de taşır:** checklist_check madde haritasını `CORE/playbook/checklists/checklist-map.yaml`'dan okur; yalnız `scripts` kopyalanınca BE-01 satırı basılmaz ve N7 ailesi (6 vektör) HER kipte FAZLA düşer (ölçüldü: ilk batarya 19/19 SAPMA, kopya eklenince 19/19 DÜŞTÜ).
- ⛔ **Kardeş pinleri:** `b0_secim` P1b (`check_bdef_backtick` → 5 birim: +`validator_ad_deseni` +`validator_ad_grameri`) · P2 10 → 11 (`scripts/validators/*.py` satırı her validator'a `validator_ad_grameri` ekler). `b0_secim` worktree cwd'sinden koşulur (ana proje cwd'sinden 12/21 sahte FAIL).

## B101 — kapsam boşlukları: namespace'li dosya adı · naming/objpkg uzantı · etag blok düzeyi · takma adsız CURR · DCL beyanı (DEV_CORE #405, 2026-11-08)

```
python tests/fixtures/q405_kapsam_bosluklari/run.py     # 75/75 (offline; her vektör alt süreçte, kum; SAP'ye istek yok)
python tests/run_battery.py q405_kapsam_bosluklari --kardes validator_ad_deseni validator_ad_grameri cds_uzanti_kapsami paket_uzanti_kapsami issue391_ns_yaml_yorum sablon_zorunlu_maddeler cds_curr_eksik_annotation cds_curr_kaynak_tipi cds_curr_referans_tipi cds_curr_satir_yorumu cds_qty_in_expression populate_tables_unit_kind reviewer_skip_sozlesmesi sap_gate_skip_sozlesmesi bos_seans_markeri cikti_iddiasi_durustlugu damga_yarisi ddic_okuma_yolu pbe_kapsam post_tool_failure_bash infra_write_guard negatif_test_harness pbe_msag_textpool pbe_ui aktivasyon_baseline_tazeligi init_project_iskelet doctor_baglanti_kaniti yazma_hukmu_durustlugu abaplint_failopen checklist_check itg_alan_dolulugu reviewer_tip_kapsam reviewer_uzun_yol_ipucu session_start_compact_dali worktype_alt_tur b0_secim hook_gate_coverage q393_namespace_ad_politikasi --kardes-tam --precommit
# kardes kumesi = `run_fixture_tests.py --degisen <degisen dosyalar> --listele` birlesimi + #402 ad-grameri komsulari
```

- **Değişmez ⑦:** dosya adı gövdesi → SAP adı YALNIZ `ad_politikasi.dosya_adindan_ad` ile (`#ns#x` · `%23ns%23x` · AFF `(ns)x` → `/NS/X`; yeni dönüşüm yazılmaz). Gevşeyen tek şey `#ns#` ↔ `/NS/` eşdeğerliğidir; **farklı ad / farklı namespace (bug gate M1, 2026-09-26) AYNEN red** — M1 `/XNS/Y` · M2 `/YNS/X` · M3 `ZCL_BASKA` · M4 `#XNS#Y` · K2 Z adı. Önerilen komutta namespace'li ad TIRNAKLI dosya-adı biçimindedir (`"#xns#x"`; ham ad `/` ile başlıyorsa `url_segmenti` → `"%2Fxns%2Fx"`) — Git Bash `/`'yi yola çevirir, `#` tırnaksız YORUMDUR. **Z adında komut metni BAYT-AYNI** (H2 tam satır kıyası · T6 · ML2).
- **Değişmez ①:** `check_package_naming` `cds/` altında `*.asddls`/`*.asdcls`'ı tarar; namespace'li adda adaylar = ham gövde + çözülmüş SAP adı + büyük harfli ham gövde; GEÇERLİ namespace'i tablo hiç anmıyorsa ÖLÇÜLEMEDİ (rc 0), anıyorsa eşleşmeme FAIL; biçimi BOZUK namespace (`#ab#x` 2 harf · `##x`) FAIL kalır (N13 N14 — bug-gate F2, taban davranışı; kip `naming-bozuk-ns-olculemedi`). Küçük harfli Z dosya adı FAIL kalır (G1). KAPSAM satırı her koşumda: `taranan · atlanan (uzantı×sayı) · regex'siz klasör · ÖLÇÜLEMEDİ · BAKILMAYAN`. `check_object_in_correct_pkg.OBJE_UZANTILARI` `.asdcls` + `.asbdef` içerir.
- **Değişmez ②:** `check_rap_managed_etag` her `define behavior for` bloğunu ayrı değerlendirir: `lock master` taşıyan yazmalı blok (KÖK) `etag master <alan>` ister, `etag dependent` kökte geçersiz; çocukta `master|dependent` kabul, etag'siz çocuk DENETLENMEZ ve KAPSAM satırında `ÖLÇÜLMEDİ: çocuk blok etag'i (etag'siz çocuk N, denetlenmez)` yazar (lider kararı C). Salt-okunurluk BDEF DÜZEYİNDE: BDEF'te herhangi bir blok yazıyorsa her `lock master` bloğu kök olarak denetlenir, gövdesi CRUD'suz olsa da (E8 — bug-gate F1: ilk sürüm CRUD'suz kökü salt-okunur sayıp rc 0 veriyordu, taban BLOCKER; kip `etag-kok-salt-okunur`). Yazma operasyonsuz ÇOCUK blok salt-okunur sayılır. ③ docstring ham (`r"""`) — `python -W error` derlemesi W1.
- **Değişmez ④:** select listesi `{…}` içindeki takma adsız sade alan (`kbetr,` · `konp.kbetr,` · `key kbetr,` (C10) · virgülsüz son eleman · namespace'li kaynak) eleman sayılır, şiddet takma adlıyla aynı (WARNING). `}` sonrası `group by x.y,` sayılmaz (C6 — ilk sürüm tüketici korpusunda 2 sahte WARNING üretmişti). Projeksiyon mirası MODELLENMEZ — KAPSAM beyanı her CDS koşumunda (C8 OK yolu · C9 ihlal yolu).
- **Değişmez ⑤:** `run_review` her raporda `BAKILMAYAN — DCL: ÖLÇÜLMEDİ …`; incelenen dosya DCL ise `⚠ İNCELENEN DOSYA BU TÜRDE`; `--json` `bakilmayan` listesi. Yeni denetim BAĞLANMADI.
- **Gerçek giriş noktaları:** H1/H2 `pull_before_edit.py` PreToolUse yükü stdin'den (exit 2 + stderr komutu) · H3/H3b `sap_sync_pull.py … --offline` alt süreç · H4 `sap_sync_pull.main` canlı `auto` dalı, `_ic.py` `sap_client`/`sap_adt_lib`'i `sys.modules`'ta SAHTE modülle değiştirir (aranan ad kaydedilir, ağ yok) · ML1/ML2 `check_sap_master_language` `runpy` ile, aynı sahte istemci · validator'lar `CLAUDE_PROJECT_DIR`=kum alt süreç.
- **Taban ölçümü (kontrol grubu):** `git archive 3353fca scripts` + çalışma ağacının `playbook/checklists` + fixture → **28/75**. Tabanda yeşil kalanlar: kontrol grubu (A1b A5 M1-M4 K1 K2 S2 D2 F1b F1z Fneg H2 H3b T6 ML2 N9 N13 N14 O0 E7 C5a) + tabanın o girdiyi HİÇ taramadığı için yeşil görünenler (N3 N7 N8 — `.asddls` taranmıyordu · C6 C7 — takma adsız eleman sayılmıyordu); bunları öldüren mutantlar `naming-ham-buyuk-yok` (N7) · `naming-cozulen-yok` (N8) · `curr-liste-yok` (C6).
- **Mutasyon kipi → düşmesi İLAN edilen küme** (KOŞUMDAN, 2026-11-08 bug-gate düzeltmesi sonrası: 32/32 tam küme): `pull-ham-ad` A1 A2 A3 A4 H3 H3b H4 · `pull-farkli-kabul` K2 M1 M2 M3 M4 · `pull-obj-ham` H4 · `pbe-ad-ham` H1 H1n S1 · `kaynak-dosya-ham` F1 · `adaylar-ham` F2 F3 · `drift-ham` D1 · `komut-ham` H1 · `komut-not` H1n · `komut-adi-ham` T4 T5 · `komut-adi-url` T2 T5 · `ml-ham` ML1 · `naming-asddls` N1 N10 N12 N2 N4 N5 N6 · `naming-cozulen-yok` N8 · `naming-ham-buyuk-yok` N7 · `naming-zy-buyuk` N9 · `naming-olculemedi-yok` N12 N5 · `naming-bozuk-ns-olculemedi` N13 N14 · `naming-ns-anma-yok` N6 · `naming-kapsam-yok` N12 · `objpkg-asdcls` O1 O2 · `etag-dosya` E1 E3 E4 E5 E6 E7 E8 · `etag-kok-salt-okunur` E8 · `etag-kok-dependent` E3 · `etag-salt-okunur` E6 · `etag-kapsam-yok` E2 E5 E6 · `etag-docstring` W1 · `curr-takmasiz-yok` C1 C10 C2 C3 C4 C5 C9 · `curr-liste-yok` C6 · `curr-key-onek` C10 · `curr-beyan-yok` C8 · `review-dcl-yok` R1 R2 R3
- **Korpus ölçümü (tüketici `<source_root>` ağaçları, taban ↔ yeni, 2026-11-08):** etag 42 BDEF rc {0:40, 1:2} değişmedi (yalnız mesaj metni + KAPSAM satırı) · curr 397 dosya rc {0:393, 1:4} değişmedi; payda 4 dosyada arttı, yeni uyarı tek dosyada 2 WARNING (projeksiyon görünümü, `as projection on` mirası — lider kararı (i): özel durum YOK, rc 0) · naming 4 kök rc değişmedi, yalnız KAPSAM satırı · objpkg 4 kök rc değişmedi (`.asdcls`/`.asbdef` dosyası 0).
- **BAKILMAYAN / DOĞRULANAMADI:** canlı SAP'de namespace'li nesneyle uçtan uca `sap_sync_pull` (ölçülen sistemde kayıtlı müşteri namespace'i yok) · çocuk blok etag'i (bilinçli) · projeksiyon annotation mirası · DCL içerik denetimi · `.srvd`/`.ddlx` naming (FOLDER_FILE_GLOBS notu).
- **KAPSAM DIŞI (raporlandı):** `checklist_check.py` gövde-kesme deseni yalnız alt dize süzgecidir (etkisiz) · yazıcı betikler `deploy_common_package` / `populate_cds_views` (yazma yönü `/`→`#`, Parti 2b).

## B102 — DDIC tablo/yapı YARATIMI: DTEL'siz (yerleşik `abap.*` tipli) alan listesi (DEV_CORE Issue #406, 2026-11-08)

```
python tests/fixtures/ddic_builtin_fields/run.py      # 24/24 (offline; alt süreç, kum; SAP'ye istek yok)
python tests/run_battery.py ddic_builtin_fields --kardes checklist_check reviewer_skip_sozlesmesi reviewer_tip_kapsam reviewer_uzun_yol_ipucu sap_gate_skip_sozlesmesi validator_ad_grameri validator_ad_deseni q393_namespace_ad_politikasi id_tekilligi core_index_kapsam b0_secim frontmatter_lint core_fiziksel_kopya --kardes-tam --precommit
python scripts/validators/checklist_check.py --reach            # BE-13 -> claude/agents/adt-gateway.md PASS
python scripts/validators/checklist_check.py --harita-denetim   # map <-> checklist tutarlı
python scripts/validators/check_rule_gate_coverage.py           # C-STR-FIELD-01 / C-TBL-CRE-01 -> advisory, OK
```

- **Değişmez:** `run_review --task table_creation|struct_creation` DTEL'siz alanı GÖRÜR: istisnasız (ya da gerekçesiz işaretli) DTEL'siz alan ⇒ `check_ddic_builtin_fields` rc 1 ⇒ zincir şiddeti WARNING ⇒ verdict WARNING, run_review exit 0 (bloklamaz). Tümü kardeş `<GÖVDE>.README.md`'de `dtel-istisna: <ALAN> — <gerekçe>` satırıyla istisnaysa ya da DTEL'siz alan yoksa rc 0 / PASS. İstisna KAYNAKTA yaşamaz: kaynak içi `// dtel-istisna` SAYILMAZ (yapı gövdesinde yorum push'ta 400 · tablo yorumları SAP readback'te siliniyor), `[KAYNAK-İÇİ İŞARET]` satırı basılır. Ayırıcı YALNIZ ` — `; gerekçesiz/başka ayırıcılı satır uyarı kalır; DDL'de olmayan README adı `[BİLGİ] bayat istisna` (rc etkisiz). Uyarı + ölçülemeyen kalem birlikteyse `[KISMİ]` + reason `-KISMI` (liste eksik olabilir; measured=true). Ölçülemeyen yüzey (çözülemeyen deyim · `.tabl.xml` · `extend type` · tanım yok) rc 0 + `measured=false` ⇒ run_review SKIP → WARNING (temiz SAYILMAZ). `run_all_validators`'ta YOK (R6 çiviler).
- **Taban (kontrol grubu):** `git archive 3353fca | tar -x -C <scratch>` + fixture'ı `<scratch>/tests/fixtures/ddic_builtin_fields/` altına kopyala → **0/24**; R1 `verdict=PASS` (Issue'nun kendisi), T1 beyan yok. Düzeltme turu 1 kontrol grubu: aynı fixture `dc5c400` ağacında **16/24** (FAIL D1 D3 D4 D11 D15 D16 D17 R2 — kaynak içi işaret tasarımı).
- **Vektör grupları:** D1-D14 doğrudan validator (D2 0-bulgu anında KAPSAM+BAKILMAYAN · D6/D7/D8/D13 measured=false dört kök · D9 `/XNS/` ad grameri · D10 yorum/blok/dize maskesi · D3 README istisnası (`-`/`*`/çıplak satır, harf duyarsız) · D4 gerekçesiz + ` - ` ayırıcı · D11 kaynak içi işaret SAYILMAZ (aynı satırda iki alan) · D12 ardışık annotation · D14 üçüncü bağlam: dizin kipi + CRLF/BOM · D15 bayat istisna · D16 KISMİ (uyarı + çözülemeyen deyim) · D17 namespace'li dosya adının README gövdesi) · R1-R6 gerçek `run_review` (`--json`; R6 zincir haritası modül içe aktarılarak) · T1 `check_struct_field_dtel_active` kapsam beyanı (hüküm aynen).
- **Mutasyon kipi → düşmesi İLAN edilen küme** (koşumdan): `istisna-yok` D3 D17 R2 · `gerekcesiz-gecer` D4 · `dtelli-listele` D1 D2 D3 D4 D5 D6 D9 D10 D11 D12 D14 D15 D16 D17 R2 R3 R5 · `beyan-bastir` D2 · `rc-sifir` D1 D4 D9 D11 D14 D16 R1 R4 · `olculemedi-temiz` D6 D7 D8 D13 R5 · `annot-capa` D12 · `yorum-maskesiz` D10 D11 · `kaynak-ici-gecer` D11 · `harf-duyarli` D3 D17 R2 · `bayat-sessiz` D15 · `kismi-gizle` D16 · `ayirici-gevsek` D4 · `zincirden-cikar` R1 R2 R3 R5 R6 · `dtel-beyan-yok` T1 (15 kip; `yon-genis` düzeltme turu 1'de kaldırıldı — yukarı yürüyüş yok).
- ⛔ **`gerekcesiz-gecer` çapası çağıran daldadır** (`if isaret:`): yardımcı içindeki `if gerekce:` mutasyonu NO-OP'tur (boş gerekçe `""` yine falsy) — ilk kurulumda KAÇTI.
- ⛔ **Mutant kumu `scripts/` ağacının TAMAMINI taşır** (run_review zinciri `scripts/utils`, `_gate_status` ve kardeş validator'ları ister); fixture env'i `ADT_SAP_*` sahte adrese zorlar, girdilerde Z DTEL yok ⇒ dtel_active SAP'ye gitmez.
- **BAKILMAYAN (validator her koşumda basar):** klasik `*.tabl.xml` (DD03P) · append (`extend type`) · canlı DD03L · include edilen yapının alanları · DTEL varlığı/aktifliği · kaynak içi `// dtel-istisna` (desteklenmez). README dosya adının harf eşleşmesi platforma bağlıdır (önce birebir ad, sonra dizinde harf duyarsız arama) — bu eksene mutasyon kurulmadı (Windows/POSIX farklı davranır).
- **DOĞRULANAMADI:** bildirenin canlı vakası · `s4_private` dışı profiller · klasik xml yolu.

## B103 — CDS custom entity kaynak kapısı + başlık deseni kardeşleri (DEV_CORE Issue #410, 2026-11-08)

```
python tests/fixtures/cds_kaynak_kapisi/run.py              # 55/55 (offline; SAP'ye istek yok)
python tests/fixtures/cds_paket_kapsami/run.py              # 42 senaryo + 18 mutasyon (kendi içinde)
python tests/fixtures/cds_entity_baslik_kardesleri/run.py   # 16/16 + 7 kip
python tests/run_battery.py cds_kaynak_kapisi --kardes cds_paket_kapsami cds_entity_baslik_kardesleri push_atlandi_ve_kaynak_izi sap_gate_skip_sozlesmesi worktype_alt_tur b0_secim kilit_birakma_durustlugu q393_namespace_ad_politikasi transport_gorev_istek_cevrimi csrf_tanima_ortak --kardes-tam --precommit
```

- **Değişmez:** `define [root] custom entity <ad> [with parameters …]` ardından `{ … }` eleman listesi gelirse GEÇER. Gövdesiz ya da select/projection/returns ile karışık custom entity RED. `abstract entity` + `with parameters` RED kalır (bu kayıt o dalı açmadı).
- **Vektörler (`cds_kaynak_kapisi`):** C1-C5 kabul (implementedBy annotation'lı · root · `with parameters` (annotation'da `{ }` `[ ]`) · root + parametre + CRLF/BOM/TAB · ad `{` ile bitişik + büyük harf) · R1-R7 red (select karışık · liste yok · parametre + select · parametre + liste yok · abstract + parametre · yorumdaki başlık kurtarmaz · `returns` karışık) · F1 FP çapası · E5 `create_cds_view` root custom → POST 1, gövdede `root custom entity` · E6 gövdesiz → POST 0. Eski T3 (custom entity RED) kabul vektörüne çevrildi. D1-D4 (#412 düzeltme 2, `--` satır yorumu): kesme işaretli `--` yorumlu view / custom entity GEÇER · string içinde `--` yorum sayılmaz · yorumdaki `-- define custom entity` select'siz view entity'yi kurtarmaz.
- **Mutasyon kipi → düşmesi İLAN edilen küme** (koşumdan, 2026-11-08): `--mutasyon` A1-A6 S1-S4 T2 C1-C5 E1 E2 E4 E5 E6 D2 · `-q410-taban` (3353fca) C1-C5 E5 D1 D2 · `-serbest` N3 N5-N11 S1-S4 T1 T2 R1-R7 E3 E4 E6 D4 · `-yorum` A5 B8 S1 S3 S4 · `-govde` N6 N7 N11 S4 R5 R6 E3 D4 · `-tf` T2 E4 · `-ce-ret` C1-C5 E5 D2 · `-ce-rootsuz` C2 C4 E5 · `-ce-param` C3 C4 · `-ce-govdesiz` R1-R4 R7 E6 · `-ce-liste` R3 R7 · `-tire` D1 D2 · `-tire-naif` D3. `-tire*` kipleri #412 düzeltme 4'ten beri `scripts/utils/cds_metin.py`'yi yamalar; yamalı modül kimlik kontrolüyle doğrulanır. ⚠ Pinli SHA kipleri `git show` kullanır; sığ klonda exit 2 (DOĞRULANAMADI).
- **`cds_paket_kapsami`:** P11a-e (custom · root custom · custom + parametre · ad kalıbı dışı → yalnız RAP ad hatası · `sqlViewName` → RAP yasağı) + RA3 (`main()` root custom + parametre: TD-spec atlanır, dry-run rc 0) + M15 (eski başlık deseni geri gelir). P12a-e + RA4 (#410 K3: yorum/string'deki başlık klasik view'i RAP dalına düşürmez, yorumdaki eski ad yakalanmaz, TD-spec atlanmaz) + M16 (validate ham metin) + M17 (TD-spec ham metin). P13a P13b + RA5 (#412 düzeltme 2: `--` satır yorumu) + M18 (ayıklayıcı `--`'yi tanımasın). Gerçek eski ağaç: c17e80d `scripts/` tam ağacıyla 39/42, düşenler tam P13a P13b RA5 (yalnız populate değişse sayı yanılır; kusur `sap_adt_lib`'deydi). **Taban karşıtlığı:** verilen SHA'nın `populate_cds_views.py`'si scratch'e alınıp `PCV_PATH` ona çevrilir, senaryo kümesi `main()` ile aynı (`senaryolar_pcv` + `senaryolar_tsc`). Bugünkü 42 senaryoyla: 3353fca → 33/42 · 98f5466 → 35/42 (P12a-e + RA4 + P13b). Önceki tur (39 senaryo): 3353fca → 30/39 (P11a-e + RA3 + P12c P12d P12e) · 98f5466 → 33/39 (tam P12a-e + RA4). ⚠ Yalnız `senaryolar_pcv` koşulursa sayı küçük çıkar (ilk raporda "21/27" bu yüzden yanlıştı).
- **`cds_entity_baslik_kardesleri`:** V1-V6 `check_sap_active_version.infer_from_artifact` (root custom/abstract ad verir · düz abstract ve root view FP çapası · yorumdaki başlık ad vermez) · G1-G3 `gen_field_table._body` · G4-G8 `gen_field_table.parse_cds` uçtan uca (#412 düzeltme 3: `--` yorumundaki eski başlık ad vermez · `-- yorum`lu alan satırları alan üretir · etiket string'indeki `--` korunur · `//` kontrol grubu · etiket string'indeki `//` korunur). Kipler (koşumdan, 2026-11-08): `asv-rootsuz` {V1,V3} · `gft-customsuz` {G1,G2} · `ortak-tiresiz` (ortak ayıklayıcının `--` dalı; mutasyonlu `utils.cds_metin` `sys.modules`'e önceden konur, kimlik kontrolü yoksa exit 3) {G4,G5} · `gft-string-sil` (`string_icerigini_koru` düşer) {G6,G8} · `gft-naif-tire` (dize-kör `--` ön-geçişi) {G6} · `gft-sapadtlib` (#412 düzeltme 4: gft ayıklayıcıyı yine `sap_adt_lib`'den alır) {G9,G10} · `taban` 3353fca {V1,V3,G1,G2,G4,G5,G8}. G9/G10 gerçek alt süreçtir: G9'da `requests`/`urllib3`/`dotenv` engelli, gft açılır. G10'da sahte `.conn_adt`'li dizinde `ADT_*` yüklenmez ve `sap_adt_lib` import edilmez. Ortak ayıklayıcı `scripts/utils/cds_metin.py`'dedir (yalnız stdlib). Yamalı ya da taban ortak modül `sys.modules`'e önceden konur ve kimlikle doğrulanır; taban kipi ortak modülü AYNI SHA'dan alır. Eski ağaç: 491a895 → 14/16, düşenler tam G9 G10 · 0329ec8 ve c17e80d → 13/16, düşenler tam G4 G5 G8. Son hâlde yukarıdaki batarya komutu (`python tests/run_battery.py cds_kaynak_kapisi --kardes cds_paket_kapsami cds_entity_baslik_kardesleri push_atlandi_ve_kaynak_izi sap_gate_skip_sozlesmesi worktype_alt_tur b0_secim kilit_birakma_durustlugu q393_namespace_ad_politikasi transport_gorev_istek_cevrimi csrf_tanima_ortak --kardes-tam --precommit`) → 85/86 PASS + 1 ATLA (precommit 1078 izlenen dosya tarandı, yeni modül dahil; 33 izlenmeyen yalnız worktree provizyonu), b0_secim 21/21 (P3 = 32).
- **CANLI (adt-gateway, 2026-11-08; bir geliştirme sistemi (SAP_BASIS 758), yerel paket):** üç biçim (implementedBy'sız · root + implementedBy · `with parameters` + implementedBy) `populate_cds_views` → `activate_object --type ddls` ile AKTİF oldu. Kanıt: metadata `adtcore:version=active` + `list_inactive_objects` listesinde yok. `ddl:source_type` üçünde de `custom entity`. Var olmayan implementedBy sınıfı yalnız UYARI üretir. Sınıf-önce sırada `push_object` sözdizimi FAIL verir ama kaynak inaktif yüklenmiş olur. İki sırada da atomik `also` gerekmedi. Tarif: `playbook/adt-rap.md` §32.1d.
- ⛔ **Aktiflik ölçütü:** aktivasyondan önce de `source/main?version=active` GET 200 + inaktif kaynağın içeriğini döndü ⇒ yalnız `adtcore:version` kanıttır.
- **ÖLÇÜLMEDİ:** sorgu sınıfının çalışma zamanı (servis bağlama, sayfalama) · transport'lu pakette yaratma · populate'in POST/PUT HTTP kodları (araç yalnız `[OK]` basar).
- **KAPSAM DIŞI:** `adt_post_shell(ddls)` · namespace'li paket globu · `transient view entity` · `push_object` mesaj doğruluğu.

## B104 — CSRF reddi tek yüklem + retry'da taze token (DEV_CORE Issue #411, 2026-11-08)

```
python tests/fixtures/csrf_tanima_ortak/run.py               # 13/13 (offline; oturum + token sahte)
python scripts/tests/test_csrf_header_injection.py          # 5/5 (başlık enjeksiyonu; çakışma kontrolü)
python tests/run_battery.py csrf_tanima_ortak --kardes cds_kaynak_kapisi retry_500_govde lock_modification_support kilit_birakma_durustlugu aciklama_412_retry transport_yaklasim_sirasi class_include_push --kardes-tam --precommit
```

- **Değişmez:** CSRF reddi TEK yüklemde tanınır (`_csrf_reddi_mi`): 403 + (gövdede `CSRF` VEYA `x-csrf-token: Required`). Gövde araması harfe DUYARLI; başlık adı ve değeri duyarsız. `_retry_request` yolundaki her tekrar isteği başlığını closure İÇİNDE kurar, yani tazelenen token'ı taşır.
- **Vektörler:** S1-S4 `_should_retry` tanır (İngilizce gövde · Almanca gövde · başlık + Almanca gövde · yalnız başlık) · N1-N3 tanımaz (yetki 403 · 200 + CSRF gövde · 500 + İngilizce CSRF metni) · Q1-Q3 `_request_with_csrf_retry` (Almanca gövde 2 istek, 2. istek taze token · yalnız başlık 2 · yetki 403 tek istek) · T1-T2 gerçek `create_table` girişi (CSRF 403 → 2 POST, 2. POST taze token · yetki 403 → 1 POST) · W1 kablolama (tam 4 çağrı, eski İngilizce yüklem kodda yok).
- **Mutasyon kipi → ilan edilen küme** (koşumdan, 2026-11-08): `should-eski` {S2,S3,S4,N3,T1,W1} · `baslik-yok` {S3,S4,Q2} · `403siz` {N2,N3} · `tablo-bayat` {T1} · `taban` 3353fca {N3,S2,S3,S4,T1,W1}.
- ⚠ **N3 = davranış değişikliği kaydı:** 403 dışı yanıttaki CSRF metni artık retry tetiklemez (lider kararı 2026-11-08). Vektör silinmez.
- **Canlı dayanak:** CSRF reddi TR/EN/DE login dilinde 403 + `x-csrf-token: Required` döndü, gövde hep İngilizce. **ÖLÇÜLMEDİ:** Almanca gövde döndüren sunucu (S2/Q1 sentetiktir).
## B106 — BAdI enhancement spot (ENHS/XSB) + BAdI tanımı yazma aracı (DEV_CORE #413, 2026-11-08)

```
python tests/fixtures/enhs_badi_spot/run.py      # 60/60 (SAP yok: gerçek SAPADTClient + oturuma takılan sahte HTTP adaptörü)
python tests/run_battery.py enhs_badi_spot --kardes b0_secim aktivasyon_govde_hukmu aciklama_412_retry kilit_birakma_durustlugu q393_namespace_ad_politikasi sorgu_araclari_durustlugu fugr_faz2_ioc_sondasi mcp_sahte_sonuc_uclusu --kardes-tam --precommit
```

- **Değişmez:** `populate_badi_spot.py` her yazmada GET → yalnız verilen alanı değiştir → TAM belge PUT (kilit → PUT → unlock `finally`) → aktive et → readback kıyası. Çoklu tanım: yalnız verilen tanım(lar) eklenir/güncellenir, öbürleri okunan belgeden aynen taşınır (tanım silme yalnız `--remove-badi`; `--spec` N tanımı tek PUT'ta işler, silme taşımaz). Gövde sırası: canlıda OLAN tanımlar önce (canlı sırasıyla), yeniler sonda; canlıda tanım varken gövdedekilerin HİÇBİRİ canlıda değilse RED (`sira_tuzagi`) — SAP kaynağı `CL_ENH_ADT_BADI_DEF_CONT_SVC->SET_DATA_TO_TOOL` çalışma alanı tuzağı, kaynakta doğrulandı, canlıda tetiklenmedi. Belge GET'ten kurulur (PUT tam belgedir, gönderilmeyen filtre sunucuda silinir — canlı ölçüldü); kaldırma yalnız `--remove-*`. GET belgesinde modellenmeyen alan varsa yazma YOK — lib bunu kilitten ÖNCE (standart obje kilitlenmez) ve kilit ALTINDA yeniden koşar; kilit altındaki belge çağıranın okuduğu `taban`dan modellenen alanlarda farklıysa `taban_degisti` (yeniden kurma yok, çağıran yeniden okur). Filtrenin `enhs:onlyConstantFilterValues="true"`'su modellenir ve korunur (GET'te yalnız bu biçim ölçüldü, başka değer ⇒ modellenmeyen). `write_enhancement_spot` `Exception` sınıfından istisna sızdırmaz. CLI: `--cwd` ad denetiminden önce · `--dry-run` transport istemez (yalnız GET) · var olan spot'ta farklı `--description`/`--package` ⇒ çıkış 2. Aktivasyon hükmü = `activate_object` `success` **VE** worklist sondası (hedef ad + ana tip `ENHS`, URI'siz) **VE** SÜRÜMSÜZ GET `adtcore:version="active"`; `?version=active` hükümde KULLANILMAZ (istenen sürümü yankılar: 20/20 okumada `active`, 11'i inaktifken — ham ölçüm özetlerinden; `?version=inactive` 20/20 sürümsüz GET ile aynı, araç yine sürümsüz GET'i okur); sonda ya da sürümsüz GET kurulamazsa `dogrulanamadi` (başarı değil). `--coklu-kullanim evet` ⇒ `singleUse="false"` (ters eşleme). `enhs:usages` sunucu doldurur: gönderilmez, kıyas dışı (`sunucu_ek`). ADR 0005-A: spot + BAdI adı `ad_politikasi.musteri_karari` (CLI istek göndermeden çıkış 2; lib yazma katmanı ayrıca; yazmadan önceki GET'te `masterSystem=SAP` ya da standart adlı tanım ⇒ yazma yok). Spot adı ≤ 30 (canlı ölçüldü), BAdI adı ≤ 30 (AFF, ÖLÇÜLMEDİ).
- **Canlı dayanak — iki sürümde ölçüldü: bir geliştirme sistemi (SAP_BASIS 758) + bir tüketici sistemi (SAP_BASIS 816).** İki sürümde: kontrolsüz ve DictionaryCheck'li `C` filtre. Yalnız 758: fallback sınıf · `I` filtre · kilitsiz PUT 400 · tek POST · `onlyConstantFilterValues` (standart spot, salt-okur GET). Yalnız 816: silme. Belge dosyaları 758'den: `canli/put_kabul.xml` = sunucunun 200 ile kabul ettiği PUT belgesi, `canli/readback_aktif.xml` = aktivasyon sonrası readback (adlar ZSD001 örneğine, kimlik alanları yer tutucuya çevrildi; yapı/sıra aynen). S2: `kur(ayrıştır(readback)) == put_kabul` bayt-eşit.
- **Vektör grupları:** S1-S2 ayrıştır/kur · G1-G8 ad koruması (CLI · lib yazma · sunucu belgesi · masterSystem iki katman · /ABCD/ bildirilmiş ↔ /QQQ/ bildirilmemiş namespace üçüncü bağlam) · P1-P2 tam belge korunumu · R1-R3 kaldırma · L1-L4 kilit (PUT 400 · PUT istisnası · kilit yok · sıra) · A1-A5 + W1-W2 aktivasyon hükmü (sürüm tuzağı açıkken worklist'te kalan spot AKTİF DEĞİL) · E1-E2 kaçış/UTF-8 · K1 readback · M1 modellenmeyen · F1 ölçülmemiş filtre tipi · C1-C2 yaratma · T1 transport · O1-O3 gövde sırası (canlı önce · lib sıralar · hepsi yeni ⇒ `sira_tuzagi`) · SP1-SP2 spec (iki tanım tek PUT, üçüncü aynen) · U1-U2 çoklu kullanım ters eşleme · U3 `usages` kıyas dışı · A6 sürümsüz GET inaktif ⇒ AKTİF DEĞİL · A7 sürümsüz GET okunamadı ⇒ DOĞRULANAMADI · F2 boş filtre adı · L5 okuma↔kilit arasında modellenmeyen alan (kilit altı GET) · L6 araya giren değişiklik ⇒ `taban_degisti` · L7 lib: canlıda modellenmeyen ⇒ kilit yok · L8 RequestException dışı PUT istisnası sızmaz · L9 `taban` zorunlu · CW1-CW2 `--cwd` sırası (/EFGH/ bildirilmiş ↔ /ABCD/ değil) · CW3 yaratma `SAPValidationError` ⇒ 2 · D1 `--dry-run` transport'suz yalnız GET · D2-D3 var olan spot'ta `--description` · N1 `onlyConstantFilterValues` korunur · N2 başka değer biçimi modellenmeyen. Sahte sunucu sürüm modeli ölçülendir: `?version=active` daima `active`, `?version=inactive` bekleyen yoksa `active`, yalnız sürümsüz GET gerçek durum.
- **Mutasyon kipi → düşmesi İLAN edilen küme** (koşumdan): `ad-politikasi` CW2 G1 G2 G4 G6 G8 · `ad-siniri` G3 · `cli-ad-katmani` CW2 G1 G2 G3 · `yazma-ad-katmani` G4 · `mevcut-ad-katmani` G6 · `lib-master-system` G5b · `cli-master-system` G5a · `tam-belge` K1 N1 P1 R1 R2 · `get-tabani` A1 CW1 D1 D3 E1 E2 K1 L1 L3 L4 L5 L6 N1 O1 P1 P2 R1 R2 U1 U2 U3 · `kaldirma` R1 · `unlock-finally` C1 L1 L2 L4 L5 L6 L8 · `kilitsiz-put` L3 · `surum-hukmu` A1 A2 A3 C1 · `worklist-hedefi` A1 A2 W1 · `dogrulanamadi-basari` A3 A7 · `aktivasyon-tipi` A5 · `kacis` E1 · `utf8` A1 C1 CW1 D3 E1 E2 K1 L4 N1 O1 O2 P1 P2 R1 R2 SP1 U1 U2 U3 · `modellenmeyen` M1 · `bilinmeyen-eleman` L5 L7 M1 · `readback` K1 · `filtre-tipi` F1 · `transport` T1 · `yeni-basa` O1 O2 SP1 · `sira-reddi` O3 · `surumsuz-get` (sürümsüz → `?version=active`) A6 A7 · `surumsuz-hukum` A6 · `surumsuz-okunamadi` A7 · `coklu-kullanim-ters` SP1 U1 U2 · `diger-tanimlar` (güncellenen dışındaki tanımları düşür) CW1 O1 P2 SP1 · `usages-ek` S1 U3 · `filtre-adi-bos` F2 · `kilit-alti-get` L5 L6 · `taban-kiyasi` L6 · `lib-modellenmeyen` L5 L7 · `put-istisna-genis` L8 · `taban-zorunlu` L9 · `cwd-sirasi` CW1 CW2 · `yaratma-reddi` CW3 · `aciklama-sessiz` D2 · `sabit-filtre-kur` N1 · `sabit-filtre-oku` N1 · `sabit-filtre-deger` N2 (43 kip). Düzeltme turu 1'de yeni vektörler 8 eski kipin kümesini genişletti (yalnız fazla, eksik yok — koşumdan). **Eski kod kırmızı:** aynı fixture 1cfe6a8 ağacında 42/60; anlamlı düşenler L5 (rc 0, readback "eşit" — araya giren alan sessizce silindi) · L6 · CW1-CW3 · D1 · D2 · N1; lib vektörleri (G4 G5b G6 L2 L7-L9 O2 O3) yeni `taban` argümanı yüzünden TypeError ile düşer (trivially) · N2 eski kodda da yazmıyordu, yalnız mesaj biçimi farklı.
- ⛔ **Aynı koruma birden çok katmanda ⇒ katman başına ayrı vektör + kip:** ad denetimi CLI'da (G1-G3: SIFIR istek), lib yazmada (G4: SIFIR istek) ve sunucu belgesinde (G6); masterSystem CLI (G5a) ve lib (G5b). Tek ortak mutasyon (`ad-politikasi`) katmanların birbirini örtmesini görmez.
- ⛔ **Sahte sunucu UTF-8 olmayan PUT gövdesini 400 ile reddeder** — ilk kurulumda gövdeyi düz `decode` ediyordu, `utf8` mutantı bölümleri ÇÖKERTTİ (çökme ≠ FAIL; vektörler sayılmadı).
- **Taban kipi YOK:** araç yeni yetenektir (pinli tabanda fonksiyon yok — "eski kod kırmızı" trivially import hatası olurdu); kontrol grubu canlı ölçümdür (S2).
- **ÖLÇÜLMEDİ (araçta ve playbook §6'da yazılı):** fallback kaldırma `true→false` · örnek sınıf kaldırma · son tanımı kaldırma · filtre tipi değiştirme (araç reddeder) · `C`/`I` dışı yeni filtre tipi (araç reddeder) · ters aktivasyon sırası · gövde sırası tuzağının canlıda tetiklenmesi (yalnız kaynak okuması). **KAPSAM DIŞI:** silme (ölçülmüş yol 816'da kilit → `DELETE` → 200; çekirdek `adt_delete` ENHS'i desteklemiyor — açık kalem; **Q402/B108'de kapandı**: `adt_delete` + `adt_lock_check` ENHS'i tanır) · ENHO/implementasyon · `CL_ENH_*` · `adt_enhancement_read` enhoxhb · `adt_lock_check` ENHS · MCP aracı (açık kalem).

## B107 — tablo ALTER: alan TİP değişikliği fiziksel tiple kıyaslanır (DEV_CORE Issue #408, kayıt Q399, 2026-11-11)

```
python tests/fixtures/table_field_drop_tip/run.py      # 41/41 (offline; 127.0.0.1 sahte ADT ucu; canlı SAP'ye istek yok)
python tests/run_battery.py table_field_drop_tip --kardes checklist_check validator_ad_deseni validator_ad_grameri q393_namespace_ad_politikasi b0_secim reviewer_tip_kapsam reviewer_skip_sozlesmesi --kardes-tam --precommit
```

- ⚠ `--kardes` adları TEK bayrağın ardına boşlukla yazılır; bayrağı tekrarlamak (`--kardes a --kardes b`) yalnız SONUNCUYU koşar (`nargs="*"`, `action="extend"` yok).
- **Değişmez:** `check_table_field_drop` tip konumunu TAM metinle alır ve tip metni değişen alanı iki tarafta fiziksel tipe (`dataType`, uzunluk, ondalık) çözer. Tür değişikliği ya da daralma ⇒ rc 1 BLOCKER · genişleme ⇒ rc 0 + stderr `[WARNING]` + `FINDING measured=true` · aynı fiziksel tip ⇒ rc 0 + `[INFO]` · çözülemeyen tip ⇒ rc 1 + `ÖLÇÜLEMEDİ`; `measured=false` YALNIZ tek BLOCKER nedeni çözülemeyen tip iken basılır. `--ack-drop` yalnız adı verilen DROP'u affeder, tipi asla.
- **Taban (kontrol grubu):** `git archive d85de77 scripts | tar -x -C <scratch>` → `run.py --kok <scratch>` → **5/41** (geçen: T11 · T16 · R2 · K1 · K3). Kontrol grupları (aynı fixture, `--kok`, ham çıktı 2026-11-12): `3787037` **29/41** — düşen T17 T17b T18 T19 (eksik/boş/sıfır uzunluk-ondalık öğesi 0 okunuyordu) + T20-T27 · `17bb891` (tur 1) **33/41** — düşen T20 (GEOM_EWKB sahte ÖLÇÜLEMEDİ) · T21 T22 T23 T25 (UTCLONG/DECFLOAT16/DECFLOAT34/DF16_RAW sabit sayılmıyordu ⇒ sahte ÖLÇÜLEMEDİ) · T24 (`²` Traceback) · T26 T27 (gösterim farkı, hüküm aynı) · `78b1db1` (tur 2) **37/41** — düşen T23 T25 (sahte ÖLÇÜLEMEDİ, hüküm farkı) + T26 T27 (tabanda da rc 1 TÜR DEĞİŞTİ; yalnız gösterim `DECFLOAT34(34)`/`DF16_RAW(16)`). T28 (fail-closed çivisi) d85de77 dışındaki üç tabanda geçer. R3: char(100)→char(10) için run_review `verdict=PASS` (Issue'nun kendisi uçtan uca). K2: tabanda FAIL ⇒ yeni ÖLÇÜLEMEDİ = ⚠GEVŞETME 2. hücre.
- **Vektör grupları:** T1-T3b yerleşik daralma/tür · T4/T5/T5b aynı fiziksel tip (DTEL→DTEL, yerleşik→DTEL, sabit uzunluk) · T6/T6b/T15 genişleme (STRING 0 = sınırsız) · T7/T7b çözülemeyen DTEL (404/500) · T8/T9 ölçülmüş BLOCKER + çözülemeyen ⇒ `measured=false` yok · T10/T10b ack · T11 boşluk farkı + DTEL GET 0 · T12 DTEL tür değişikliği · T13a/T13b ÜÇÜNCÜ BAĞLAM (namespace'li tablo + DTEL `%2F` yolu, CRLF+BOM, XML öneki `de:`, boş `dataType`) · T14 KAPSAM beyanı · T17/T17b/T18 DTEL XML'inde uzunluk öğesi YOK / BOŞ, DEC'te ondalık öğesi YOK ⇒ ÇÖZÜLEMEDİ (⚠SIKILAŞTIRMA, düzeltme turu F4) · T19 CHAR uzunluk `000000` ÇÖZÜLEMEDİ · T20 GEOM_EWKB uzunluk 0 = sınırsız ⇒ INFO · T21/T22/T23/T25 SAP'nin tablo DDL yazımı `abap.utclong`/`abap.decfloat16`/`abap.decfloat34`/`abap.df16_raw` ↔ aynı ADT `dataType`'lı DTEL ⇒ INFO · T24 uzunluk `²` ⇒ ÇÖZÜLEMEDİ, Traceback yok · T26/T27 DECFLOAT16 ↔ DECFLOAT34 / DF16_RAW ⇒ TÜR DEĞİŞTİ · T28 `abap.df34_raw` ↔ DF34_RAW (uzunluk ölçülmedi, sabit sayılmaz) ⇒ ÖLÇÜLEMEDİ + `measured=false` (düzeltme turları 2-3) · T16 istekler yalnız sahte uca, kumda `.conn_adt` yok · R1-R3 gerçek `run_review --task table_update --json` · K1-K3 gerçek `checklist_check.k_be16` (alt süreç).
- **Mutasyon kipi → düşmesi İLAN edilen küme** (fixture `MUTASYONLAR` sözlüğünden birebir üretildi): `tip-kesik` T1 T2 T3 T3b T5 T5b T6 T8 T10 T10b T15 T21 T22 T23 T25 T26 T27 T28 K3 R1 R3 · `ayni-blocker` T4 T5 T5b T13a T20 T21 T22 T23 T25 · `genisleme-blocker` T6 T6b T10 T15 K1 R1 · `daralma-gecer` T2 T3 T3b T8 T10b K3 R3 · `olculemedi-gecer` T7 T7b T8 T9 T13b T17 T17b T18 T19 T24 T28 K2 R2 · `measured-genis` T8 T9 K3 · `measured-yok` T7 T7b T13b T17 T28 K2 · `sabit-kor` T5b T21 T22 T23 T25 · `sinirsiz-kor` T15 · `ondalik-kor` T3b · `ack-tip` T10b · `kapsam-yok` T14 · `uzunluk-yok-gecer` T17 T17b T19 T24 · `sifir-uzunluk-gecer` T19 · `geom-kor` T20 · `d34-sabit-yok` T23 T26 · `df16raw-sabit-yok` T25 T27 · `tur-kor` T1 T12 T26 T27 · `utclong-sabit-yok` T21 · `isdigit` T24 · `ondalik-yok-gecer` T18 (21 kip).
- ⛔ **K vektörlerinde ortam:** `k_be16` alt süreci `os.environ`'u devralır ve cwd vermez ⇒ fixture env'i `os.environ.clear()`'dan ÖNCE hesaplar ve cwd'yi kuma alır. İlk kurulumda env clear sonrası hesaplandı: SYSTEMROOT/PATH düştü, alt süreç sokete bağlanamadı ⇒ K1/K3 sahte `measured=false` ÖLÇÜLEMEDİ verdi.
- **ÖLÇÜLDÜ (canlı, salt-okur GET, s4_private, 2026-11-11):** ADT veri öğesi `dataType` = yerleşik adın büyük harfi; `STRINGVAL`→`STRING`, `XSTRINGVAL`→`RAWSTRING` (uzunluk 0); INT4 10 · INT2 5 · INT1 3 · CLNT 3 · CUKY 5 · UNIT 3 · FLTP 16/16 · CURR 15/2 · QUAN 13/3 · DEC 21/7. Düzeltme turu (2026-11-12): bir tüketici sistemde 400 Z DTEL tarandı, 17 ayrı (typeKind, dataType) çiftinin HEPSİNDE `dataTypeLength` + `dataTypeDecimals` dolu; `predefinedAbapType` tipli Z DTEL'ler dahil (CHAR 40 · DEC 5/2 · NUMC 2 · RAWSTRING 0). Eksik öğe canlıda GÖZLENMEDİ ⇒ F4 savunmacıdır, ölçülmüş vaka değildir. Düzeltme turları 2-3 (bağımsız kontroller + bu turun teyidi, 2026-11-12, standart nesneler): tablo DDL yazımı `abap.utclong` · `abap.decfloat16` · `abap.decfloat34` · `abap.df16_raw` · `abap.df34_raw` · `abap.df16_dec(15,0)` · `abap.df34_dec(31,0)` (`ESH_TAU_ALL_DT`, `DEMO_TAB_EVT_LOG`; `abap.d16n`/`abap.d34n`/`abap.utcl` DDL'de YOK); DTEL `dataType`: UTCLONG 27 · DECFLOAT16 16 · DECFLOAT34 34 · DF16_RAW 16 · DF16_SCL 16 · DF16_DEC 15/0 · SSTRING 40 · GEOM_EWKB 0 (DD04L'de leng=0 yalnız STRG/RSTR/GGM1).
- **ÖLÇÜLMEDİ:** ADT adı/uzunluğu — INT8 · DATN · TIMN · ACCP · PREC · DF34_RAW · DF34_SCL · DF34_DEC (DF34_* sabit kümesine ALINMADI ⇒ uzunluksuz yerleşik ↔ DTEL ÖLÇÜLEMEDİ, T28; INT8/DATN/TIMN/ACCP/PREC sabit-uzunluk kümesinde DDIC tanımından — ad farklı çıkarsa sonuç "tür değişti" BLOCKER, gevşemez) · include/append yapıları · klasik `*.tabl.xml` · canlı DD03L · bildirenin canlı tablosu · diğer profiller. DTEL'in fiziksel tipi SAP'deki GÜNCEL tanımdan okunur (DTEL'in kendisi değiştiyse tarihçesi bilinmez).

## B108 — ENHS (BAdI enhancement spot) genel tip tablosunda: işlem-izinli girdi (DEV_CORE #415 · Q402, 2026-11-11)

```
python tests/fixtures/enhs_tip_yuzeyi/run.py      # 21/21 (SAP yok: gerçek SAPADTClient + oturuma takılan sahte HTTP adaptörü)
python tests/run_battery.py enhs_tip_yuzeyi --kardes adt_uc_url_cozumu reviewer_tip_kapsam pbe_kapsam fugr_include_yazim class_include_push atc_toplu_ayiklama dogrulama_kosamadi init_project_iskelet ddic_aktivasyon_notu enhs_badi_spot fm_okuma_where_used b0_secim --kardes-tam --precommit
```

- **Değişmez:** `object_types.OBJECT_TYPES['enhancementspot']` (eş anlamlı `enhs` · `enhsxsb` · `enhs/xsb`) URL'i `sap_adt_lib.enhs_spot_url` ile AYNI (küçük harf, `%2F` kodlu namespace). Girdi **işlem-izinlidir**: `generic_islemler = (silme, kilit, metadata)`; `get_object_url(ad, tip, islem=…)` bu tipte `islem` vermeyen ya da kümede olmayan işlem veren HER çağırana `ValueError` (fail-closed varsayılan — gelecekte eklenecek çağıranlar da kapalı doğar). `islem` yalnız `generic_islemler` taşıyan tipte okunur; diğer 16 tipte yok sayılır (URL birebir, ret yok). `islem_reddi(tip, islem)` istek göndermeden sorulabilen tek karar noktasıdır; bilinmeyen işlem adı `ValueError` (yazım hatası sessiz izin olmaz). `get_source_url` `islem='kaynak'` ile çağırır ⇒ ENHS'te "kaynak (/source/main) ucu YOKTUR" + `populate_badi_spot.py`. `push_object` kaynak URL'ini önce kurar (aynı mesaj). İzinli çağıranlar: `SAPClient.delete_object` (silme) · `SAPClient.get_object_metadata` (metadata — `adt_lock_check` varlığı + `adt_delete` silme sonrası doğrulama) · `adt_lock_check` kilit sondası (kilit). `adt_atc_check` ENHS'te **istek göndermeden** `error: atc_kapsam_disi`, `finding_count: null`; `SAPClient.run_atc_check` / `run_atc_check.atc_bulgulari` `islem='atc'` ⇒ ret.
- **Canlı dayanak (salt-okur, bir geliştirme sistemi SAP_BASIS 758, 2026-11-11):** ① ATC — var olan bir Z spot, bir standart spot, VAR OLMAYAN spot, VAR OLMAYAN sınıf: dördü de `FINDING_STATS 0,0,0` + boş `objects` (worklist yapısı birebir); kontrol grubu bulgulu bir Z sınıf `0,0,1` + 1 obje ⇒ ENHS'te "0 bulgu" yokluktan ayırt edilemez ⇒ kapsam dışı. ② metadata — `Accept` dizisi classes v2/v4 · `core.v1` · `application/xml` 406, `*/*` 200 (`adtcore:type="ENHS/XSB"`, içerik tipi `enh.enhs.v2`); var olmayan spot `*/*` ile 404. ③ `GET /sap/bc/adt/locks?objectRef=` sınıfta, Z spot'ta, standart spot'ta ve var olmayan spot'ta 404 ⇒ `adt_lock_check` = `kilit_belirsiz` (ENHS'e özgü değil). ④ quickSearch `objectType=ENHS/XSB` sonuçları URI'yi `/enhancements/enhsxsb/<ad>` biçiminde verir (tablo URL'iyle aynı). Silme yolu: #413 [816] + 2026-11-09 [758] ölçüm betikleri; çekirdek `adt_delete` ile ENHS'te canlı koşu 2026-11-11 [758] (Q402 ölçüm betiği, `$TMP` sentetik Z spot, adt-gateway): `LOCK` 200 → `DELETE` 200 → `UNLOCK` 200, `delete_verified: true`; silme sonrası GET 404 ×3, TADIR 0, E071 0; `adt_lock_check` → `kilit_belirsiz`, `adt_atc_check` → `atc_kapsam_disi`.
- **Vektör grupları:** U1 URL eşitliği (Z · `/ABCD/` · karışık harf) · U2 eş anlamlılar · U3 islem None/atc/kaynak ⇒ ValueError · U4 `get_source_url` açık red · U5 diğer tipler işlemden etkilenmez (FP) · U6 `get_adt_type_from_url` ENHS/XSB (eskiden `UNKNOWN` — `activate_object`'in tipsiz çağrısı artık `ENHS/XSB` gönderir) · U7 `supports_generic_url` işleme duyarlı · U8 bilinmeyen işlem adı · D1 `delete_object`: kilit sırası `/locks` 404 → `/core/objectlock` 404 → nesne URL'i 200 → `DELETE` (lockHandle + corrNr) → `UNLOCK` · D2 MCP `adt_delete` ok + `delete_verified` · D3 standart spot ⇒ guardrail, SIFIR istek · K1 `adt_lock_check` exists + `locked: null` + `kilit_belirsiz` + sonda URL'i ENHS · K2 var olmayan spot ⇒ `exists: false` · A1 `adt_atc_check` ⇒ `atc_kapsam_disi`, SIFIR istek · A2 `SAPClient.run_atc_check` ⇒ None + KAPSAM DISI log, SIFIR ATC isteği · A3 `atc_bulgulari` ⇒ ValueError · A4 KONTROL: sınıfta ATC isteği gider · V1 `SAPClient.activate_object` ⇒ ValueError, `/activation` isteği yok · V2 MCP `adt_activate` ⇒ ok false, `/activation` isteği yok (**sahte-yeşil yolunun pini**) · V3 `push_object` ⇒ "kaynak ucu YOK", SIFIR istek · V4 `syntax_check` (aktivasyon ön-denetimi) + `object_exists` (where-used) ⇒ ValueError.
- **Mutasyon kipi → düşmesi İLAN edilen küme** (koşumdan): `izin-kumesi-yok` A1 A2 A3 U3 U4 U7 V1 V2 V3 V4 · `atc-izinli` A1 A2 A3 U3 U7 · `ret-yok-sayilir` A2 A3 U3 U4 V1 V2 V3 V4 · `kaynak-islemsiz` U4 V3 · `url-yolu` D1 D2 K1 U1 U2 U6 · `silme-islemsiz` D1 D2 · `metadata-islemsiz` D2 K1 K2 · `kilit-islemsiz` K1 · `atc-on-red-yok` A1 · `cli-atc-islemsiz` A3 (10 kip). İlk ilanda 3 kip dardı (fazla düşen U7 · V3 · D2+U2 — hepsi aynı değişmezin ikinci yüzü); ilan koşumdan güncellendi.
- **Eski kod kırmızı:** aynı fixture d85de77 ağacında (`git archive` → kum) **6/21**. Geçen 6'sı D3 A3 A4 V1 V2 V4 — "kapalı kal" vektörleri; eski kod ENHS'i tümden reddettiği için geçerler, ayırt edicilikleri MUTASYONA karşıdır (`izin-kumesi-yok` · `ret-yok-sayilir`). Fixture yeni sembolleri (`GENERIC_ISLEM_ADLARI`, `islem_reddi`) `getattr` ile okur: eski ağaçta vektör çökmez, FAIL olur.
- ⛔ **Kardeş tuzağı:** `adt_uc_url_cozumu` B4/B5 ve `reviewer_tip_kapsam` F3 bu değişiklikten etkilenmemeli (FM fail-closed; push `func` ValueError) — batarya kardeş listesinde. `enhs_badi_spot --mutasyon-aktivasyon-tipi` bu değişiklikle KURULAMADI(rc=2) döndü: mutasyon `activate_object(..., object_type=ENHS_TIP)` parametresini siliyordu, `get_adt_type_from_url` artık ENHS URL'inden `ENHS/XSB` türettiği için A5 düşmüyordu (iki katman aynı tipi veriyor). Kip, açık parametrenin önceliğini ölçecek biçimde `object_type='ENHS/XS'` (worklist tipi) yazar → A5 düşer; URL katmanı U6'da. Kip adı ve ilan kümesi (A5) değişmedi.
- **KAPSAM DIŞI (deferred T-CORE-ENHS-ARAC-YUZEYI ②④-⑦):** ENHS MCP aracı · `activate_object` yedek worklist körlüğü (`adt_activate` ENHS'te KAPALI tutularak etkisizleştirildi, giderilmedi) · `adt_enhancement_read` · `populate_badi_spot` PUT-sonrası istisna hükmü · ölçülmemiş ENHS kalemleri. Yan bulgu (bizden doğmadı): `adt_atc_check` VAR OLMAYAN sınıf için de `ok: true`, 0 bulgu döner (varlık denetlemiyor) — ayrı kalem.

## B109 — sabit Z/Y önek kontrolleri ortak karara: push_textpool · pull_msag_textpool · scaffold · CBO envanteri · PBE kancası (Q403 / DEV_CORE #416, 2026-11-11)

```
python tests/fixtures/q403_ns_ad_kardesleri/run.py      # 19/19 (SAP yok: GERÇEK main'ler; push SAPClient adımında, scaffold sahte Path ile durdurulur)
python tests/run_battery.py q403_ns_ad_kardesleri --kardes pbe_msag_textpool q393_namespace_ad_politikasi ad_kabul_tam_dize b0_secim hook_gate_coverage negatif_test_harness validator_ad_grameri --kardes-tam --precommit
```

- **Değişmez:** CLI ad kapıları (`push_textpool` · `pull_msag_textpool` · `scaffold_classic_program`) kararı `ad_politikasi.musteri_adi_mi`'den, red metnini `musteri_adi_red_metni`'nden alır — kendi önek kontrolünü YAZMAZ. Yapılandırma (`customer_namespaces`) yoksa Z/Y kararı tabanla aynı; tek fark gramer dışı Z/Y adında kabul→red (S). Envanter ÖNEK düzeyidir (boşluklu IWSV/SICF adı düşmez — B1/B2). Kanca Z/Y dalında `_SAP_AD_RE` aynen; namespace'li dosya adı (`#ns#x`) yalnız bildirilmiş namespace'te tanınır (H4).
- **Vektör grupları:** P1 push kabul/red + ortak metin · T1 MSYS ipucu · Q1 pull · C1-C3 scaffold (dosya `#ns#…`, dizin dışına kaçış yok; Z kontrolü bayt bayt) · B1-B2 envanter · H1-H5 kanca · A1-A2 `dosya_adi` · S sıkılaştırma kontrolü · K1-K3 taban `d85de77` ayırt edicilik.
- **Mutasyon kipi → düşmesi İLAN edilen küme:** `push-eski` P1 S (T1 KALIR — red metni ortak yardımcıda) · `pull-eski` Q1 S · `scaffold-eski` C1 S (C3 KALIR — eski önek de `/SCWM/`i reddeder) · `scaffold-dosya` C1 · `cbo-eski` B1 · `cbo-tam-gramer` B1 B2 · `kanca-ns-yok` H1 H2 H3 · `kanca-kayit-sarti` H4 · `kanca-msys-notu` H1 · `msys-ipucu` T1 · `dosya-adi-ayirac` A2.
- ⛔ **scaffold vektörleri diske YAZMAZ:** `SC.Path` POSIX birleşimli sahte sınıfla değiştirilir — `scaffold-dosya` mutantı gerçek Path'le koşsaydı Windows'ta sürücü köküne (`C:/nspc/…`) yazardı. Sahte sınıf aynı kaçışı (`/cikti` / `"/nspc/x.abap"` → `/nspc/x.abap`) görünür kılar.
- ⛔ **Çıktı yakalama `TextIOWrapper(BytesIO)` + `_TUT`:** scaffold ve envanter içe aktarımda `sys.stdout.buffer`'ı sarar — `StringIO` ile import ÇÖKER; sarmalayıcı GC'de kapanırsa alttaki tampon da kapanır.
- **Canlı dayanak (DEV, YALNIZ GET, 2026-11-11):** SAP'nin kendi `/<SAP_NS>/` programlarında (standart nesne) `textelements/programs/%2f<sap_ns>%2f<ad>/source/{symbols,selections}?version=active` 6/6 → 200, kodlamasız 404; `pull_msag_textpool._program_paketi` + `_tp_oku` 6/6; mesaj sınıfı `sinif_oku` 3/3 → 200, kodlamasız 404. Kontrol: Z program `_tp_oku` 200.
- **ÖLÇÜLMEDİ:** yazma yolu (kilit/PUT/aktivasyon) namespace'li programda — yalnız müşteri namespace'i olan bir sistemde ölçülebilir · ADT'nin namespace'li IWSV adını boşluklu biçimde verdiği · `%23ns%23x` / `(ns)x` dosya adı biçimleri tüketici projede (0 dosya).

## B110 — `ix_doctor` 4h/4i/4j (kanca kablolaması ad düzeyi · tüm kancalara smoke · recall sağlığı) + `team_setup --tazele-settings` + `parity_probe` kanca satırı (Q406 / Q408 İP-2, 2026-11-12)

```
python tests/fixtures/kanca_kablolama/run.py      # 68/68 (SAP/ağ yok; kancalar GERÇEK alt süreçte, ~20-40 sn)
python tests/run_battery.py kanca_kablolama --kardes d7_drift_imzasi frontmatter_lint ix_doctor_kablolama ix_doctor_surum_yorumlayici ix_doctor_repo_mode ix_doctor_ps_politika team_setup_sablon_sapmasi team_setup_hook_kablolama shim_tazeleme parity_probe_diff core_fiziksel_kopya team_setup_gitignore_blok mcp_import_denetimi overlay_materyalize_atomik worktree_yasam_dongusu overlay_oto_tazeleme overlay_kiyas_tabani --kardes-tam --precommit
```

- **Kum = sahte "mevcut proje", boş dizin DEĞİL:** eski durumlu `settings.json` + gerçek `core` bağı (Windows junction / POSIX symlink, `_bag`) + gerçek `scripts/hook_shim.py` (şablondan); kancalar `hook_shim.py <kanca>` alt sürecinde koşar. Kum silinirken ÖNCE bağ kaldırılır (`_sil`) — `rmtree` bağın HEDEFİNE (worktree) inmez.
- **K1 matrisi (Q408 kapanış koşulu):** M1 2026-08-01 öncesi settings (recall_inject + intake_triage YOK) önce/onarım/sonra/idempotent + GERÇEK CLI (`team_setup.py --project <kum> --tazele-settings`, CRLF korunur) · M2 proje eki + pre_compact eksik (ters yön 2026-08-22: proje kancası KORUNUR) + eşleyici farkı WARN/dokunulmaz · V1 doğrulayıcı kayıplı yazımı yedekten geri yükler · M3 recall indeks YOK/BOZUK/BAYAT/öneri dönmüyor (M3b `build_recall_index` GERÇEK alt süreç) · M5 yorumlayıcı başlamıyor (stub rc 49) / kanca çekirdekte yok / kanca çöküyor (PYTHONPATH'te zehirli `datetime.py`) / fail-open SESSİZ (log yolu dizin). C3 ÜÇÜNCÜ BAĞLAM: kabuk biçimli settings (ad + yorumlayıcı komut dizgesinden). P1 `parity_probe --no-doctor` GERÇEK alt süreç.
- **Mutasyon kipi → düşmesi İLAN edilen küme** (mutasyon bellekte, dosyaya yazılmaz): `ad-yok` M1a M2a · `ek-warn` M2b · `ezerek-tazele` U3 M2c · `dogrulama-yok` V1 · `sys-executable` M5a · `exit0-yeter` M5d · `traceback-kor` M5c · `recall-exit0` M3d · `kablosuz` W1 (9 kip).
- **Eski kod kırmızı:** `git show 8565c9d:scripts/ix_doctor.py > .tmp/ix_doctor_taban.py` → `run.py --kaynak .tmp/ix_doctor_taban.py` ⇒ **9/27**, rc 1; ix_doctor vektörlerinin TAMAMI (T1 W1 M1a M1b M1d M2a–M2d M3a–M3d M5a–M5d C3) kırmızı; geçen 9 = team_setup / kanca_kablolari / parity vektörleri (ix_doctor'dan bağımsız).
- ⛔ **Smoke örneği ŞABLONLA birlikte büyür:** şablona yeni kanca eklenirse `ix_doctor._smoke_ornekleri`'ne zararsız örnek girdi eklenmezse T1 kırmızı yanar ve canlı `ix_doctor` 4i FAIL ③ basar (tasarım: ölçülmeyen kanca PASS sayılmaz).
- ⛔ **`_comment*` elemesi `drift_imzasi.yorumsuz`'dan:** `kanca_kablolari` kendi `startswith("_comment")`ını yazarsa `d7_drift_imzasi` V16 kırmızı (tek tanım) — V17 tüketici kümesi `kanca_kablolari`'nı beyan eder.
- **Yan etki (kasıtlı, kapsam beyanında yazılı):** 4i her koşumda `.tmp/instructions-loaded.log` ve `.tmp/config-changes.log`'a birer `ix_doctor_smoke` satırı yazar; 4j indeks YOK/BAYAT ise kancanın kendi tazelemesini tetikler (`.tmp/recall-index.json` + `.status`).
- **ÖLÇÜLMEDİ (yerelde):** POSIX/CI (symlink bağ · `#!/bin/sh` stub · PYTHONPATH zehri) — CI'da görülür · eski bir `hook_shim.py` sürümüyle M1.
- **DÜZELTME TURU (bug-gate PR #429 WARNING, 2026-11-12) — 43 vektör, 19 mutasyon kipi:**
  `run.py` ⇒ **43/43** · `--kaynak .tmp/ix_doctor_head.py` (`git show HEAD:` ilk tur) ⇒ **36/43** (M6 U7b D2 L1 S2 R1 M5a kırmızı) · `--kaynak-inspector .tmp/inspector_taban.py` (`git show HEAD:scripts/inspector.py`) ⇒ **42/43** (I1 kırmızı).
  Yeni kip → düşmesi İLAN edilen: `tirnak-kor` U5 · `ham-ag-yok` U7 · `kapsama-yok` U8 M6 · `tek-kayit` R1 · `kapali-kor` D1 · `dizge-kor` D2 · `smoke-sayilir` I1 · `local-kor` L1 · `shimdisi-sessiz` S2 · `genel-sapma` F3 (settings çiftini `_GENEL_SAPMA`'ya döndürür; `utils.drift_imzasi` bellekte mutasyonlu yüklenir).
  - **F1 smoke ↔ A katmanı — okuyucu ENVANTERİ** (`rg "instructions-loaded|config-changes" --type py`): `instructions-loaded.log` → yazan `hooks/instructions_loaded_log.py`; okuyan `inspector._log_satirlari` (A1–A4 tek giriş — `ix_doctor_smoke` burada elenir, I1/I2) + `session_start._oturum_olcumu` (yalnız `sid=` kolonlu satır; smoke girdisinde `session_id` yok ⇒ sayılmaz, I3 gerçek modülle ölçüldü). `config-changes.log` → yazan `hooks/config_change_guard.py`; çekirdekte OKUYAN YOK (0 eşleşme). Tüketici projelerin kendi betikleri ÖLÇÜLMEDİ.
  - **Ö1 ad ayrıştırma:** shim `sys.argv[1]`i kanca adı sayar ⇒ `hook_shim.py --x ad`'ın adı `--x`tir (4i "çekirdekte YOK" der). Emniyet ağı: adı AYRIŞTIRILAMAYAN (`?…`) kanca komutunun (kapsamı F7'de daraltıldı, aşağıda) ham token'larında şablon kancasının adı geçiyorsa EKSİK sayılmaz → `bicim_farki` (4h WARN, `--tazele-settings` EKLEMEZ).
  - **Ö2 kapsama:** eşleyici `|` ile bölünür, öğeler LİTERAL kıyaslanır (regex çözülmez); `""`/`*` = hepsi. Kısmi kapsamada kapsanmayan şablon bağlantısı yine EKSİK'tir ve eklenir (U9 — süzgecin fazla maskelemediğinin kontrolü).
  - **Ö4:** `disableAllHooks` bool değilse WARN + "ÖLÇÜLMEDİ" — Claude Code'un dizge değeri nasıl yorumladığı ölçülmedi.
- **İKİNCİ DOĞRULAMA KAPISI TURU (F7 + F8, 2026-11-13) — 48 vektör, 24 mutasyon kipi:**
  `run.py` ⇒ **48/48** · `--kaynak .tmp/f7/ix_doctor_8e94e17.py` (`git show 8e94e17:scripts/ix_doctor.py`) ⇒ **45/48** (U7b J1 Y1 kırmızı) · `--kaynak-kk .tmp/f7/kanca_kablolari_8e94e17.py` (`git show 8e94e17:scripts/utils/kanca_kablolari.py`) ⇒ **46/48** (U10 U10b kırmızı).
  Yeni kip → düşmesi İLAN edilen: `ag-taninana` U10 U10b · `zincir-kor` U11 · `bicim-pass` U7b · `recall-bicim-kor` J1 · `path-siniri-yok` Y1. `ham-ag-yok` artık `?…` biçimiyle ölçülür (U7).
  - **F7 — Ö1 ağının KAPSAMI:** ağ yalnız adı AYRIŞTIRILAMAYAN (`?…`) shim komutuna bakar. Adı ayrıştırılmış kanca o adı koşturur ⇒ `hook_shim.py pull_before_edit infra_write_guard` / `hook_shim.py --flag recall_inject` asıl kancayı KOŞTURMAZ → EKSİK + `--tazele-settings` ekler (U10/U10b). Fazla daraltma kontrolü U11: kabuk zincirindeki İKİNCİ shim çağrısı (`… a && … recall_inject`) gerçekten koşar → biçim farkı, eklenmez. 4h: biçim farkı varken özet PASS "tamamı projede" DEMEZ, WARN "tamamı DOĞRULANAMADI" der (U7b). 4j: recall_inject yalnız tanınmayan biçimdeyse onarım ipucu `--tazele-settings` DEĞİL, §6a ② (J1).
  - **F8 — PATH sınırı PASS'te de:** 4i özetindeki yorumlayıcı notu PATH ile çözülmüş yorumlayıcıda `_PATH_SINIRI`'yi taşır (Y1) — `--layer 4` 1g satırını basmaz.
- **ÜÇÜNCÜ DOĞRULAMA KAPISI TURU (F10, 2026-11-13) — 54 vektör, 29 mutasyon kipi:**
  `run.py` ⇒ **54/54** · `--kaynak-kk <git show 8ab2594:scripts/utils/kanca_kablolari.py>` ⇒ **49/54** (U12 U12b U13 U14 U15 kırmızı) · `--kaynak <git show 8ab2594:scripts/ix_doctor.py>` ⇒ **52/54** (U12b U15b) · `--kaynak-kk <8e94e17>` ⇒ **49/54** (U10 U10b U12 U12b U15) · `--kaynak <abd227b ix_doctor>` ⇒ **43/54**. Eski fixture (8ab2594 ağacı) + abd227b ix_doctor ⇒ **39/48** (M6 U7b D2 L1 S2 R1 J1 M5a Y1).
  Yeni kip → düşmesi İLAN edilen: `ag-eslik-kor` U12 U12b U13 U14 (8ab2594 davranışı) · `kesisim-kor` U12 U12b · `ayni-blok-kor` U14 · `kismi-eksik` U15 · `warn-eslik-yok` U12b U15b.
  - **F10 — ağ bağlantısı BLOK EŞLEYİCİSİYLE:** `_ham_iceren` → [(blok eşleyicisi, komut)]. `kiyas` ③ yalnız (a) şablon eşleyicisiyle KESİŞEN ve (b) aynı adın ayrıştırılmış eşleyicileri arasında OLMAYAN blokları sayar. Kesişmeyen bloktaki zincir/`?…` çağrısı o bağlantıyı karşılamaz → EKSİK + onarım (U12: Vaka A + `?…` ikizi). Aynı-ad zinciri sonucu değiştirmez; kıyas zincirsiz ikizle aynı çıkar (U13 Vaka B · U14 kısmi-kesişen). Fazla daraltma kontrolü U15: kapsayan blokta zincir → biçim farkı ×2; kesişen-kapsamayan blokta `(KISMİ: …)` biçim farkı; ikisinde de eklenmez. 4h WARN satırı `KK.bicim(b)` ile şablon eşleyicisini basar (U12b tek WARN, U15b iki AYRI WARN).
  - **Katman başına ayrı vektör:** Vaka B iki süzgeçle de korunur (eşleyici kesişmez + blok aynı adın eşleyicisi) ⇒ tek süzgeci kapatan kip U13'ü düşürmez; ikisini birden kapatan `ag-eslik-kor` düşürür. (a)'yı yalnız U12, (b)'yi yalnız U14 ölçer.
  - **Bilinen sınır (önceden var, F10 değiştirmedi):** ayrıştırılmış bağlantının KISMİ kesişimi tüketilmiş bir eşleyici-farkıyla gelirse kapsanmayan şablon bağlantısı EKSİK sayılır ve eklenir; kesişen araçta kanca iki kez koşar (U14 kurgusu, 8e94e17 ve abd227b'de de aynı).
- **DÖRDÜNCÜ DOĞRULAMA KAPISI TURU (F14, 2026-11-13) — 59 vektör, 35 mutasyon kipi:**
  `run.py` ⇒ **59/59** · `--kaynak-kk <git show 4d6cca6:scripts/utils/kanca_kablolari.py>` ⇒ **55/59** (U16 U16b U17 U18b kırmızı).
  Yeni kip → düşmesi İLAN edilen: `regex-literal` U16 U16b U17 U18b (4d6cca6 davranışı) · `meta-kesisir` U17 U18 U18b (kapının kaba önerisi) · `regex-regex-ayrik` U16 U16b U17 · `eski-ad-yok` U17 · `virgul-yok` U17 · `kismi-iddia` U16 U16b U17. `kismi-eksik` ilanı U15 → U15 U16 U16b U17.
  - **F14 — eşleyici Claude Code'un okumasıyla:** kural 2.1.323 ikilisinden (`Owt`/`r8`, mmap okuması). `""`/`*` = her araç · yalnız `[A-Za-z0-9_|]` → tam ad listesi · araç olaylarında `,` boşluk `-` de liste (`|`/`,` ile bölünür, öğe kırpılır) · başka her karakter → JS RegExp, ÇAPASIZ `test` · liste öğesi eski adla yazılmışsa kanonikleşir (`Task`→`Agent`, `KillBash`→`TaskStop` …; regex eski adlarla da denenir). `,`/boşluk/`-` taşıyan düz eşleyici iki okumayı da alır (liste + regex), biri kesişirse kesişir. ⚠ Beşinci kapıda düzeltildi: geniş liste okuması "araç olaylarında" değil `s8` kümesindeki 21 olayda, ve iki okuma YOK (aşağıda F1).
  - **Şüphe yönü = KESİŞİR:** regex × regex ve Python'un derleyemediği desen "kesişir" sayılır ⇒ biçim farkı, 4h WARN, onarım EKLEMEZ. "Kesişmiyor" yalnız kanıtlanınca döner: liste × liste kesişimi, regex × liste `re.search`.
  - **Vektörler:** U16 regex ekseni (R1 `mcp__sap-adt__.*`↔SWH · R2 `mcp__.*`↔`mcp__sap-adt__.*` · R3 `.*`↔Agent · R3b `*` kontrol) → biçim farkı, eklenmez, "KISMİ ⊉" iddiası yok · U16b gerçek 4h R1: FAIL yok, tek WARN `(KAPSAMA ÖLÇÜLEMEDİ: …)`, özet DOĞRULANAMADI, `settings_tazele` bayt-eş · U17 sözdizimi (eski ad `Task` · `Agent, Read` · parantez içi `mcp__sap-adt__adt_activate` · derlenemeyen `mcp__sap-adt__adt_(`) · U18 fazla genişletme kontrolü (`mcp__.*` blok ↔ `Bash` · harf `agent` ↔ `Agent`) → EKSİK + eklenir · U18b düz `activate` ↔ SWH → EKSİK + eklenir.
  - **Katman başına ayrı vektör:** U18 kanıtlanabilir ayrıklığı ölçer; kaba "meta varsa kesişir" kuralı U16'yı geçer ama U18'i düşürür. U16 regex × regex dalını, U17 liste okumasını (eski ad · virgül) ayrı ayrı ölçer.
  - **Eşleyici matrisi** (`.tmp/f10_eslik_matrisi.py <scratch>`, kk_8e94e17/kk_8ab2594/kk_4d6cca6 kopyaları scratch'te): 13 eski + 17 yeni satır; 01–13 4d6cca6 ile aynı. ⚠ Şüphe yönünden gevşeyen 2 satır (FP kanıtı yok): derlenemeyen desen · `mcp__other__.*` ↔ `mcp__sap-adt__.*`. ⚠ **Beşinci kapı düzeltmesi:** sayım satır bazlıydı; sınıf bazlı beyan ve matrisin ölçmediği iki sınıf (geniş liste × regex, çapalı regex × regex) aşağıdaki BEŞİNCİ bölümde.
  - **ÖLÇÜLMEDİ:** JS ↔ Python regex sözdizimi farkı (`(?<ad>…)`, `\p{…}`) · eski Claude Code sürümlerinin okuma kuralı · `_kapsar` (①) hâlâ literal, regex blok kapsamasını görmez (şüphede "kapsamıyor" der; aynı adın eşleyicisi henüz tüketilmediyse ② eşleyici farkı WARN'ına düşer, tüketildiyse yukarıdaki F10 bilinen sınırı geçerlidir). F14 ③'ün `_kesisir`'ine dokundu, ①'e dokunmadı.
- **BEŞİNCİ DOĞRULAMA KAPISI TURU (F1 · F2 · P9, 2026-11-13) — 68 vektör, 40 mutasyon kipi:**
  `run.py` ⇒ **68/68** · `--kaynak-kk <git show 0c0fd9a:scripts/utils/kanca_kablolari.py>` ⇒ **61/68** (U19 U19c U19d U20 U21 U21b U21c kırmızı) · `--kaynak-kk <4d6cca6>` ⇒ **59/68** (U16 U16b U17 U18b U19b U20b U21 U21b U21c kırmızı).
  Yeni kip → düşmesi İLAN edilen: `iki-okuma` U19 U19d (0c0fd9a) · `olay-kor` U19c · `capali-regex` U20 (0c0fd9a) · `kirp-kume` U21 U21c (0c0fd9a) · `kirp-yorum` U21b (0c0fd9a). İlanı genişleyen: `kismi-eksik` +U19b U20b · `regex-literal` +U19b U20b · `meta-kesisir` +U19 U19b U20 · `regex-regex-ayrik` +U20b · `eski-ad-yok` +U20b · `virgul-yok` +U19 U19b (çapa `genis = olay in _GENIS_LISTE_OLAYLARI` → `False`).
  - **F1 — okuma OLAYA bağlı ve TEK:** `Owt(eşleyici, s8.has(olay))`. `s8` (21 olay, ikiliden olduğu gibi `_GENIS_LISTE_OLAYLARI`) içinde `[A-Za-z0-9_|, -]` → YALNIZ liste; dışında `[A-Za-z0-9_|]` → liste, gerisi YALNIZ regex. Bir eşleyiciye iki okuma verilmez. U19 P2/P3/P3b `s8` geniş liste ↔ regex şablon ayrık → EKSİK + eklenir · U19d gerçek 4h P2 FAIL ADIYLA · **ÜÇÜNCÜ BAĞLAM (sentetik şablon, araç dışı olay):** U19b SessionStart (`s8`) `startup, resume`↔`startup` → biçim farkı (fazla daraltma kontrolü) · U19c StopFailure (`s8` DIŞI) aynı biçim yalnız regex → EKSİK + eklenir.
  - **F2 — çapalı literal = ad listesi:** `^ad$` · `^(a|b)$` · `^(?:a|b)$` (`_CAPALI_LITERAL`, ad = `[A-Za-z0-9_-]+`). `^a|b$` İNDİRGENMEZ (öncelik `(^a)|(b$)`). U20 P1/P1b/`^(?:Read|Grep)$` ↔ regex şablon ayrık → EKSİK + eklenir · U20b kontrol: `^(?:Bash|Edit)$`↔PTG · `^Task$`↔Agent · `^Edit|Bash$`↔PTG → biçim farkı.
  - **P9 — eşleyici KIRPILMAZ:** ikili `matcher`'ı kırpmaz (settings şeması `matcher:o().optional()`, worker şeması "verbatim", `r8` `!n||n==="*"`). `" "` `s8` olayında boş liste = hiçbir araç. U21 Agent bloğu `" "` → KAPSANAN değil, ② eşleyici farkı, eklenmez; `""` kontrolü KAPSANAN · U21b `" "` blokta zincir → EKSİK + eklenir · U21c gerçek 4h WARN, "KAPSANAN" yok. Canlı `claude -p` ÖLÇÜLMEDİ.
  - **Katman başına ayrı vektör:** kırpma iki katmanda yaşıyordu (`_eslik_kumesi` → ① `_kapsar`, `_eslik_yorumlari` → ③ `_kesisir`); `kirp-kume` yalnız U21/U21c'yi, `kirp-yorum` yalnız U21b'yi düşürür.
  - **Eşleyici matrisi** +P1–P9 satırları (`probe_adv`/`probe_p9` kurgusu) ve 0c0fd9a sütunu: 41 satır; 0c0fd9a'ya göre değişen 7 satırın 7'si sıkılaştırma (P1 P1b P2 P3 P3b P7 P9). Gevşetme yokluğu matristen değil analitik gerekçeden: üç değişiklik de `_kesisir`/`_kapsar`'ı yalnız True→False yönünde değiştirebilir (changelog satırı). ⚠ İKİ istisna (GEVŞETME, FP kanıtsız, gerçek projelerde etkisiz; ikisi de P9'un kırpmayı kaldırmasından — ilk yazımdaki "TEK istisna" son doğrulama kapısı F1 ile düzeltildi): `s8` DIŞI olayda kenar boşluklu düz ad (` rate_limit`) ve `s8` olayında liste karakter kümesi DIŞI boşluk karakteriyle (sekme · `\n` · NBSP) çevrili düz ad (`'\tBash'` · `'Edit\t'` · `'Bash\n'` · `'\xa0Edit'`) ↔ regex şablon eskiden kırpılıp liste okunuyordu, şimdi regex ⇒ regex şablonla şüphe yönünde KESİŞİR (biçim farkı WARN, onarım yok). İkinci sınıfta eski EKSİK + onarım ikiliye göre DOĞRUYDU (ölçüm: son kapı `probe_tab` · `probe_mono`); bu sınıf için fixture vektörü YOK.
  - **⚠ GEVŞETME — sınıf bazında (4d6cca6'ya göre, PR-içi):** FP kanıtlı: regex × liste eşleşen (R3 · `Edit.*` · P5 `Task.*`) · eski ad · `s8` geniş liste kesişen · çapalı literal kesişen · parantez içi `|`. FP kanıtsız (şüphe yönü): çapalı literal olmayan regex × regex (ayrık üyesi `mcp__other__.*`↔`mcp__sap-adt__.*`) · derlenemeyen desen. Yukarıdaki F14 bölümündeki "2 satır" sayımı bu sınıf beyanıyla değişir.
  - **ÖLÇÜLMEDİ:** ikilinin aile adları (`_8n` · `jlo` · `Z7t`), `L9` takma adları, `q0e`/`Rqr` alternatifleri, `Eval→REPL` — kod modellemez, regex × liste "kesişmez" bu adlar üzerinden yanlış olabilir · eski adın ikilideki koşulu (`P_n`) · `s8` kümesinin başka sürümlerde değişip değişmediği · eşleşme değeri olmayan olaylar (`Men` undefined: UserPromptSubmit · Stop · TeammateIdle · TaskCreated · TaskCompleted) — ikili bu olaylarda eşleyiciye bakmaz, kod bakar; şablonun bu olaylardaki eşleyicileri boş olduğu için bugün sonuç aynı.

## B111 — namespace tesisatı: `/<NS>/` ve Y önekli adlar eski betiklerde (yerel yol · ad yakalama · OData kökü · URL→ad · paket/RAP kalıbı · başvurulan yapı · sızıntı kapısı) (2026-11-15)

```
python tests/fixtures/namespace_tesisat/run.py      # 57/57 (SAP yok: sahte istemciler; taban 4323bba ile K* ayırt edicilik; Z0 = yazma kalkanı öz-sınaması)
python tests/run_battery.py namespace_tesisat --kardes cds_paket_kapsami ui_odata_refs_kapsami cds_entity_baslik_kardesleri z_obje_desen_kapsami q393_namespace_ad_politikasi q403_ns_ad_kardesleri validator_ad_grameri b0_secim olcum_yoklugu_sozlesmesi --kardes-tam --precommit
```

- **Değişmez:** müşteri ad alanı kararı yalnız `utils/ad_politikasi`'dedir; betik kendi önek kalıbını YAZMAZ. Yeni yardımcılar: `yerel_ad` (namespace'siz ad AYNEN, `/`'lı ad `dosya_adi` → `#ns#x`) · `musteri_govdesi` (Z/Y → (önek, gövde) yapılandırma OKUMADAN; bildirilmiş `/<NS>/` → (ns, gövde); aksi None) · `url_adi` (ADT obje URL'i → ad, `%2f` çözülür) · `odata_servis_yolu` / `odata_uri_servisi` (`/NS/X` ↔ `/sap/opu/odata/ns/X`). **Z ve Y adlarında dosya adı ve URL tabanla bayt bayt aynıdır; hüküm (kabul/red, hangi dosya) aynıdır** — her grupta ayrı Z KONTROL vektörü bunu ölçer (D1z · B1z · F1z · P1z · O3z · U1z · C4/C4b · Z9z). Bilinçli METİN farkları: `populate_cds_views` B-5 ve RAP biçim metni önek-genel (`<önek><MOD><nnn>…`, C4b hükmü kıyaslar) · `program_to_spec` kova başlığı "Z/Y tablolar" (P1z başlığı normalize eder). `program_to_spec` namespace'siz aday HAM kalır (eski Unicode `\w+`; Türkçe sözcük kesilmez — P1z), katı gramer yalnız `/` adayına. `check_ui_odata_refs` ana servis yedeği YALNIZ müşteri namespace'li URI'yi seçer (SAP'nin `/IWFND/…` servisi seçilmez → eski exit 2; O3s).
- **Vektör grupları:** A1-A4 yardımcılar · G1 D1-D4 B1-B3 yerel yol (indir · push · sil · DDIC indirici · bootstrap klasörü) · G2 F1-F3 P1 ad yakalama (`gen_field_table` · `program_to_spec`) · G3 O1-O4 OData kökü (`check_ui_odata_refs` · `create_rap_service`) · G4 U1-U2 URL→ad · G5 C1-C5 paket/RAP kalıbı (`populate_cds_views`) · G6 R1-R5 başvurulan yapı · K10-K14 küçük noktalar · Z9 sızıntı kapısı · K1-K7 taban `4323bba` ayırt edicilik.
- **Mutasyon kipi → düşmesi İLAN edilen küme:** `indir-yol` D1 · `push-yol` D2 · `sil-yol` D3 · `ddic-yol` D4 · `bootstrap-yol` B1 · `yerel-ad-ayirac` A1 A2 D1 D2 D3 B1 B2 F3 · `gft-ad` F1 · `gft-proj` F1 F3 · `gft-iface-yol` F3 · `pts-y-kova` P1 · `pts-ns-kova` P1 · `pts-harf-siniri` P1z · `odata-sap-sabit` O1 O2 O4 · `odata-uri-ns` O1 O3 · `harita-ns` O3 · `anaservis-ns` O3 (çağıran katmanı ayrı vektör) · `anaservis-musteri` O3s · `urlad-quote` U1 A4 · `paket-kok-z` C1 C2 C5 · `rap-ad-z` C1 C2 C5 · `stem-upper` C5 · `govde-kayit` A3 C3 O3s · `ref-musteri` R1 · `ref-gramer` R3 · `ref-cagri` R1 · `tablo-icerik` K10 · `paket-arama` K11 · `sizinti-y` / `sizinti-ns` / `sizinti-allowlist` Z9 kümesi — toplam 30 kip (fixture `MUTASYONLAR` tablosu kanoniktir).
- ⛔⛔ **YAZMA KALKANI (süreç geneli, import anında):** `open`/`io.open` (w/a/x/+) · `Path.mkdir/touch/unlink/rmdir/write_text/write_bytes/rename/replace/open` · `os.makedirs/mkdir/remove/unlink/rmdir/rename/replace` · `shutil.rmtree` geçici dizin kökü DIŞINDA PermissionError + `KACAK` kaydı; mutasyon alt süreci aynı run.py'yi koştuğu için kalkan orada da kurulu. **Neden:** ilk sürümde koruma yalnız TABAN modüle takılıydı; `indir-yol` · `bootstrap-yol` · `yerel-ad-ayirac` mutantları kusuru GERÇEKTEN işletip sürücü köküne `NSPC/CL_X.abap`, `NSPC/SD001_CLC/`, `AB/X_CLC/` açtı (2026-11-15, elle silindi). Köke kalan artık sonraki koşumda B2'yi "zaten var" reddiyle YEŞİL gösterdi ⇒ B2 red NEDENİNİ (`klasör adına çevrilemedi`) ölçer. Kaçan yazma vektörde `KACAK[k0:]` ile FAIL olur (bölüm çökmez); mutasyon satırı `kalkan=<N>` sayısını basar. Koşum öncesi/sonrası ölçüt: `ls -d /c/NSPC /c/AB /c/*_CLC` boş.
- ⛔ **Taban yol vektörleri gerçek sürücü köküne DOKUNMAZ:** taban (kusurlu) kod `Path / "/NS/X.abap"` ile köke kaçar; ölçüm `local_base` yerine verilen `IzPath` (WindowsPath alt sınıfı: kum dışındaki yolda `exists`/`unlink`/`mkdir` kayıt + no-op) ve taban modülün globaline konan sahte `open` ile yapılır. Taban kodu gerçek Path'le koşturmak `C:\NS\X.abap`'ı silebilirdi.
- ⛔ **Import anında `sys.stdout`'u saran betikler** (`program_to_spec`): taban kopyası İKİNCİ kez import edilince sarmalayıcı alttaki tamponu kapatır → import `_akis_koru` ile sahte akışa sarılır.
- **Kardeş çapaları bu turda hizalandı:** `cds_paket_kapsami` M1 (`_derive_prefixes` gövdesi) · `cds_entity_baslik_kardesleri` `gft-customsuz` (ad yakalaması `(\w+)` → `AD_ADAYI`; çapa grubun açılışına) · `q403_ns_ad_kardesleri` `dosya-adi-ayirac` (`yerel_ad`'daki ayıraç denetimi `any(...)` biçiminde yazıldı ki `dosya_adi`'ndaki satır tek çapa kalsın). **İzole kopya kardeşi:** `olcum_yoklugu_sozlesmesi` `check_ui_odata_refs`'i tek başına kopyalıyordu → yeni `from utils.ad_politikasi import` vektörleri Traceback yaptı (CI kırmızı; yerel kontrol grubunda A1-A4 + A6 Traceback, A5 PASS); kopya artık aracın `from utils.<m> import` kapanışını kaynaktan türetir.
- **Tüketici kaynak diferansiyeli (salt-okur, 2026-11-15):** bir tüketici projenin 352 `.abap` + 371 `.cds` dosyasında eski/yeni çıktı (aynı ortamda): `program_to_spec` facts farkı 4 dosya, YALNIZ eklenen `/` adayları (7), çıkan 0 · render farkı 10 dosya = namespace kovası + Y ile başlayan yorum sözcüklerinin (`yok`, `yapar` …) standart kovadan "Z/Y" kovasına geçişi · `gen_field_table` 0/742 · `populate_cds_views` yalnız `Y…_CLC` paket önekinde · sızıntı deseni 4 fark, hepsi `node_modules` metninde (URL `/commit/<hex>` ve küçük harfli `y<3 harf><3 rakam>` metin parçası — çekirdek korpusunda 0; Z9fp bu korpusu her koşumda ölçer, bu satırın ilk sürümü de orada yakalandı).
- **Sızıntı kapısı (`genericize_common.z_obje_sizintilari`, ⚠SIKILAŞTIRMA):** `Z_OBJ_PAT` aynen; `Y_OBJ_PAT` + `NS_OBJ_PAT` (gövde Z/Y ile başlamaz — `/programs/zsd000` iki kez sayılmaz). Allowlist yeni küme AÇMAZ: ad Z biçimine indirgenip `ORNEK_Z`'ye bakılır; Z'ye indirgenemeyen tek metin parçası `ORNEK_DIGER`. FP ölçümü: çekirdek ağacı (izlenen + izlenmeyen, `core/` `.claude/` hariç) 1103 dosya → 0 bulgu.
- **ÖLÇÜLMEDİ:** gerçek namespace'li OData servisi (DEV'de müşteri namespace'i yok; `/sap/opu/odata/<ns>/<AD>` kökü SAP'nin kendi namespace'li servislerinin ICF düğümlerinden çıkarıldı) · namespace'li klasik `sqlViewName` (`/NSPC/SD001_V_` öneki tek başına 14 karakter = `SQL_VIEW_MAX_LEN` ⇒ bu pakette ek gövde sığmaz; 3 harfli namespace + 2 harfli modülde `/NS/SD001_V_` 12 karakter ⇒ 2 karakter kalır; SAP'nin namespace'li SQL view sınırı ölçülmedi, sınıra dokunulmadı) · yazma yolu (kilit/PUT/aktivasyon) namespace'li nesnede.

## B112 — PULL-BEFORE-EDIT damgası worktree cwd'sinden (env boş) kapıya ulaşır: `source_drift.tazelik_damgala` ek hedefleri + `fetch_ui_source.damga_yeri` (DEV_CORE Issue #435, 2026-11-15)

```
python tests/fixtures/pbe_worktree_damga/run.py      # 25/25 (SAP/ağ yok; gerçek git + `git worktree add`, kapı + 3 çekici GERÇEK alt süreç)
python tests/run_battery.py pbe_worktree_damga --kardes damga_yarisi pbe_kapsam pbe_ui pbe_msag_textpool bos_seans_markeri cikti_iddiasi_durustlugu q405_kapsam_bosluklari fetch_ui_source --kardes-tam --precommit
```

- **Kum = gerçek git deposu + ağaç-DIŞI worktree** (`<kum>/proje` + `<kum>/.wt/proje/dal`, kanonik biçim). Ana kökte `.claude/.current_session` = kapının seansı. Kapı `hooks/pull_before_edit.py` alt sürecinde, `CLAUDE_PROJECT_DIR` = ana ya da wt; çekiciler `CLAUDE_PROJECT_DIR`'siz (Bash ortamı) `--offline` ile.
- **Mutasyon kipi → düşmesi İLAN edilen küme** (`scripts/` kuma kopyalanır, mutasyon kopyaya): `yardimci-yok` V1a V1b V1c V1d K2b K3b G1 F1 F1b F3 F3b · `ek-anahtar` V1a V1b V1c K2b K3b F1b · `koruma-yok` G1 · `uyari-eski` U2 · `koruma-store-yok` F1 · `ana-gitdir` F2 · `ana-ayrik-yok` F2 · `proje-kontrol-yok` F2c F3 F3b (ölçüldü 2026-11-15, hepsi rc 1, ilan edilen kümeyle birebir). Kontroller K1 K2 K3 K4 C3 her kipte YEŞİL kalır (eski davranış değişmedi). ⚠ `ana-gitdir` yaması `_yol_kimligi` çıktısını (str, Windows'ta küçük harf) KULLANMAZ — kullanırsa ya çöker (AttributeError → 16 sahte düşüş) ya küçük harfli kök V1d'yi düşürür; iki sahte sonuç da bu turda ölçüldü.
- ⛔ **`damga_yarisi` çapaları:** M1/M2/M5 `_stamp`/`_store_yaz` GÖVDE METNİNE bağlıdır — ek hedef bu yüzden gövdeyi değiştirmeden, `FRESH_STORE` global'i try/finally ile geçici değiştirilerek aynı yazıcıdan geçer. Gövdeyi parametreleştiren bir değişiklik o çapaları KURULAMADI'ya düşürür.
- **Koruma (G1):** ek hedef, o kökün marker'ı BAŞKA seansı gösteriyorsa yazılmaz — `_stamp` başka seansın store'unu sıfırlar. Birincil hedefte davranış AYNEN (orada sıfırlama bugün de vardır).
- **Seans koruması marker'sız (F1/F1b):** ek kökün marker'ı yok/bozuk/`session_id` boşsa ve o kökün store'u boş olmayan BAŞKA bir seansa aitse yazılmaz (`[DAMGA] ek store YAZILMADI`). Sahiplik denetimi kilit DIŞINDA — TOCTOU ÖLÇÜLMEDİ.
- **Ana kök türetimi (F2/F2b/F2c):** `--git-dir` = `--git-common-dir` ⇒ dosya ana ağaçta, ana = kendi ağacı (ayrık git dizininde de doğru). Bağlı worktree ⇒ `git worktree list --porcelain` ilk kaydı (bare ⇒ None; adayda `.git` yoksa None). Ölçüldü (git 2.54, Windows): `--git-common-dir` ana ağacın ALT dizininden de GÖRELİ döner (`../../.git`) — yalnız POSIX'e özgü DEĞİL (U1b). Bilinen sınır, ölçüldü: `--separate-git-dir <X>/.git` deposunun BAĞLI worktree'sinden hem `worktree list` hem `--git-common-dir` ana ağacı `<X>` (git dizininin ebeveyni) sanır; `<X>` proje kökü olmadığından oraya yazılmaz (F2c), o depoda ana ağaç türetilemez.
- **Proje olmayan kök (F3/F3b):** hedef kökte `project.yaml` · `.claude/.current_session` · `.claude/.session_fresh.json`'dan biri yoksa yazılmaz (`[DAMGA] ek store ATLANDI`). Yalnız `.claude/` dizini yetmez (ev dizinindeki `~/.claude` her kapsayan depoyu proje sayardı).
- **ÖLÇÜLMEDİ:** POSIX/CI (göreli yol çözümü + büyük/küçük harf duyarlı yol; CI'da görülür) · git'in PATH'te olmadığı ortam (U2 `git_agac_kokleri` yamalanarak ölçüldü, gerçek git-siz PATH ile değil) · ek store yazımında seans sahipliği yarışı (TOCTOU).

## B113 — UI5 reuse library (`type: library`) kipi: deploy_ui · verify_ui_static_assets · PBE UI eklentisi · fetch_ui_source (2026-11-27)
- `UI5_CLI=<proje>/…/node_modules/@ui5/cli/bin/ui5.cjs python tests/run_battery.py ui5_library_kipi --kardes pbe_ui fetch_ui_source ui_dogrulama_satir_sonu_kacis git_sorgu_sessiz_bos sessiz_olumsuzlama_2026_08_10 bsp_adi_namespace pbe_worktree_damga ui5_freestyle_sablon --kardes-tam --precommit` → taban 38/38 (CLI'sız 35/35 + `[ATLA]`) + 21 kip DÜŞER. `UI5_CLI` yoksa E1–E3 `[ATLA]` (PASS DEĞİL — gerçek build ve KAHİN ölçülmedi); CI'da ui5 CLI yok ⇒ orada yalnız sentetik vektörler koşar.
- **Ayırt edici vektörler:** A1 Flat dist → canlı `library-preload.js` · A2 `dist/resources/` → deploy KOŞMAZ · C1 library `src/<ns-yolu>/**` kapıda, komut ns kökü · C9 ns kökü dışındaki `src/**` kapı dışı (Flat build dağıtmaz) · D4 `--damgala <lib>/src/<ns-yolu>` yalnız AYNI/BUILD ile damgalar · E1 şablonun build komutuyla GERÇEK build geri kurulunca src ile YALNIZ AYNI/BUILD.
- **Kontrol grupları (uygulama davranışı aynen):** A4 (type application + ui5.yaml'sız app → Component-preload, eski özet metni) · A8 · B5 (`webapp` etiketi) · C3 (src'li UYGULAMA kapıda DEĞİL) · C7 · D2 (kökte `.library` yoksa library-preload kalır).
- **Fail-closed:** A5 tipi okunamayan library → uygulama yolu deploy öncesi FAIL + `.library var` ipucu · C4 aynı dizin PBE'de kapıda (yapısal `.library` işareti).
- **Tip okuması (A6 + E3 KAHİN):** beklenen tablo @ui5/project 4.0.17 `graphFromPackageDependencies().getRoot().getType()` ölçümüdür; yeni vaka eklerken önce kahine sor (E3 CLI varsa aynı tabloyu yeniden ölçer). Sondaki `---` boş belge açar → @ui5/project HATA ⇒ None.
- **Kum:** `mkdtemp` + süreç geneli yazma kalkanı (Z0/Z1); `ls -d` sondaları: sürücü kökünde `ui5_lib_kalkan_sondasi.txt`, worktree kökünde `SOURCE_CODES`/`dist`/`project.yaml`, tüketici `ui/dist` — koşu öncesi/sonrası "No such file". Gerçek `ui5 build` alt süreci kalkan DIŞINDADIR, yalnız kum dizinine yazar (`--dest` mutlak kum yolu).
- **ÖLÇÜLMEDİ:** gerçek BSP deploy'u (testMode dahil — lider/spike işi) · `fiori deploy`un Flat library dist'ini BSP'ye yükledikten sonraki SAP tarafı düzeni · `${version}` gibi build yer tutucu değişimi (`library.js`'te literal sürümle ölçüldü) · tema içeren library (`buildThemes`, `themes/`) · birden çok `.library` taşıyan proje (FAIL verilir, düzeni ölçülmedi) · POSIX/CI'da gerçek build.

## B114 — UI5 reuse library kaynağı FE denetimlerine girer: `utils/ui5_kutuphane` tek tanım · checklist_check FE eşlemesi + KAPSAM satırı · check_ui5_freestyle_traps · check_filter_search_pattern · ui5-freestyle `paths:` (2026-11-28)

```
python tests/fixtures/ui5_kutuphane/run.py                      # 12/12 (U aday kökler · D disk tanıma · T traps · F filter · E0)
python tests/run_battery.py ui5_kutuphane                        # taban + 3 kip: src → U1 U2 U3 D3 · traps → T1 · filter → F1
python tests/fixtures/checklist_check/run.py                     # L1–L8 + L7b dahil
python tests/run_battery.py checklist_check                      # + kutuphane-yok · kutuphane-ref · genel-glob · app-koku · messagebundle
python tests/fixtures/b0_secim/run.py                            # P2 pin 12 birim (O:ui5_kutuphane)
```

- **Tanım tek evde:** `src/` ALTINDAKİ `.library`'nin dizini (deploy_ui ile aynı kural). Üç tüketici (checklist_check · traps · filter) aynı fonksiyonu çağırır; varlığın nereden okunduğu çağıranındır (checklist_check `--diff A..B` kipinde B'nin ağacı, L7/L7b).
- **Validator mutasyonları alt süreçte:** önyükleyici mutant kaynağı gerçek `__file__` ile koşar; mutant diske yazılmaz. E0 önyükleyici ↔ doğrudan `python <validator>` eşliğini ölçer.
- **D2 kipi yok (bilerek):** `.library` tam ad eşleşmesi (`os.listdir`) ile `Path.exists` farkı yalnız harf duyarsız dosya sisteminde gözlenir; Linux CI'da mutant tabanla aynı davranır.
- **Gerçek giriş noktası önce/sonra (tüketici farkı, salt-okur):** `python scripts/validators/checklist_check.py --repo <tüketici> --diff <A>..<B> --kind frontend` — kütüphane dosyalarının FE maddelerinin dosya sayısına girdiği ve KAPSAM BEYANI'ndaki iki yeni satır görülür; taban için `git show <taban>:scripts/validators/checklist_check.py` gerçek `__file__` ile exec edilir.
- **`paths:` eşleşmesi ÖLÇÜLMEDİ** (Claude Code yükleyicisi): yalnız YAML ayrıştırma ve yerel ağaçlarda FP sayımı. Ölçmek için: eşleşen bir kütüphane dosyasını okuyan taze `claude -p` oturumunda `InstructionsLoaded` / `path_glob_match` kaydı.

## B115 — push yolu ADR 0005-A ad kapısı (CLI + `SAPClient.push_object` + `push_class_include`) + dürüst R3TR satırı (DEV_CORE #453, 2026-11-29)

```
python tests/fixtures/push_ad_kapisi/run.py                     # 25/25 (K karar · P istemci · R R3TR · C CLI alt süreçte)
python tests/run_battery.py push_ad_kapisi --kardes fugr_include_yazim kilit_birakma_durustlugu class_include_push push_onkontrol_olculemedi q393_namespace_ad_politikasi --kardes-tam --precommit
```

- **Katman başına ayrı vektör + ayrı mutasyon:** karar (`--mutasyon-karar-yok`) · istemci (`--mutasyon-sc-push`, `--mutasyon-sc-include`) · CLI (`--mutasyon-cli`). İstemci kapısı CLI kapısının arkasında olduğu için CLI vektörleri istemci mutasyonunda DÜŞMEZ — bu beklenen sonuçtur, kör nokta değildir.
- **SAP olayı sayacı:** sahte istemcide HER öznitelik erişimi olaydır; red vektörlerinde liste boş olmalıdır (kaynak yolu çözümü dahil). `lock_object` akışı durdurur. Kontrol vektörleri (P2/P4) kilidin denendiğini ölçer, kapı her adı reddediyor olsa da yeşil kalmasın diye.
- **CLI alt süreçte:** `CLAUDE_PROJECT_DIR` = boş kum (`.conn_adt` YOK ⇒ namespace kabulü fail-closed); kontrol grubu `ZCL_X` transport'suz koşar ve `--transport is required` (exit 1) ile kapının geçildiğini gösterir. Koşudan önce ve sonra `ls -d /c/NSPC "/c/Program Files/Git/NSPC"` → ikisi de "No such file".
- **L-grup istisnası sınırı (PR #465 Ö1):** yalnız namespace'siz `L`+`Z|Y` — K7 (`LZSD001_FGF01`) geçer; K8 `LSVIMF01` · K9 `MV45AFZZ` · K10 aynı ad `class` tipinde · K14 bozuk `L/NSPC/X` (NS bildirili) · K15 `LNSPC_X` RED. K11 (bildirilmiş `/NSPC/LFG1TOP`) istisnaya değil ilk kontrole dayanır. `--mutasyon-l-genis` → K8 K14 K15 · `--mutasyon-l-zy` → K14.
- **Kardeş fixture uyarlamaları:** `fugr_include_yazim` C14/C15 namespace'i açıkça bildirir (bildirimsiz hâl C16: GuardrailViolation + 0 olay) · `kilit_birakma_durustlugu` B5 pinli tabanla log kıyasında YALNIZ R3TR satırını normalize eder; B5b yeni satırın basıldığını, tabanda eskisinin olduğunu ölçer.
- **ÖLÇÜLMEDİ:** MCP `adt_push_source` yolu (sunucu tarafı guardrail `mcp_servers/sap_adt/guardrails.py`) bu fixture'da ayrıca koşulmadı; lib katmanı `create_*` / `set_object_source` ad kapısı bu reçetenin kapsamı dışıdır — B119 kapatır (`lib_ad_kapisi`).

## B116 — ix_doctor 1d2: `pyright-lsp` açık + `pyright-langserver` yok → WARN + team_setup `npm_clis` pini (DEV_CORE #462, 2026-11-29)

```
python tests/fixtures/ix_doctor_pyright_lsp/run.py              # 17/17 (D karar matrisi · Z FAIL yok · W1 kablolama · T pin tek kaynak · N npm_clis · C3 gerçek which)
python tests/run_battery.py ix_doctor_pyright_lsp               # 7 kip: kablosuz → W1 · sessiz → D1 D8 · olculemedi → D6 · sira → D7 · fail → D1 D8 Z · npm-ciplak → N2 · npm-yakalama → N1
```

- **Öncelik:** proje `.claude/settings.json` değeri varsa o; yoksa kullanıcı `settings.json` (`CLAUDE_CONFIG_DIR` → `~/.claude`). `--mutasyon-sira`'da D8 düşmez (iki sıra aynı sonucu verir) — bilerek.
- **N1–N4 npm_clis (PR #465 F1):** team_setup modülü exec edilir, `shutil`/`subprocess` sahteyle değiştirilir — gerçek `npm install -g` KOŞMAZ. N1 başlatma hatası (FileNotFoundError) istisna sızdırmaz, eksik her araç için WARN · N2 argv[0] = `shutil.which("npm")` tam yolu · N3 npm yok → subprocess çağrılmaz · N4 yalnız Windows + PATH'te `npm.CMD`: çıplak `["npm","--version"]` FileNotFoundError verir (komut başlamaz, yan etkisiz) — sınıfın kanıtı.
- **T2 tek kaynak:** ix_doctor `PYRIGHT_PIN` == team_setup `npm_clis` girdisi == `playbook/howto-cekirdek-guncelleme.md` §5d sürümü; biri değişip öbürü kalırsa T2 düşer.
- **ÖLÇÜLMEDİ:** LSP'nin Claude Code içinde gerçekten bağlandığı (yalnız PATH varlığı) · `.claude/settings.local.json` ve managed-policy kaynakları · `npm i -g` kurulumunun kendisi (team_setup `npm_clis` döngüsü mevcut davranışla koşar; yeni girdi yalnız listeye eklendi).

## B117 — inspector A3: proje kökü DIŞI okuma ayrı `bilgi` sınıfı + dosya adı kolu FP'si (DEV_CORE #451, 2026-11-29)

```
python tests/fixtures/inspector_a3_proje_disi/run.py            # 15/15 (A1–A13 · W1 · C3 gerçek claude/rules)
python tests/run_battery.py inspector_a3_proje_disi --kardes core_fiziksel_kopya kanca_kablolama --kardes-tam
```

- **İçi/dışı kıyası yol bileşeniyle** (`os.path.commonpath` + `normcase`): önek kardeşi `<proj>2/` (A8) ve `..` (A7) dışıdır; Windows'ta harf farkı içidir, POSIX'te dışıdır (A9 platforma göre beklenti değiştirir); başka sürücü `ValueError` yerine dışı (A10, POSIX'te atlanır). Symlink/junction ÇÖZÜLMEZ (Claude Code'un hangi yolu kıyasladığı ölçülmedi).
- **Eşleyici (PR #465 Ö2) `_glob_regex`:** `**/` sıfır+ dizin · `*`/`?` `/` geçmez · `[..]`/`[!..]` · baştaki `/` atılır ⇒ `**/` ile başlamayan desen KÖKE BAĞLI (A12) · Windows'ta harf duyarsız (eski `fnmatch` normcase davranışı korunur) · `{a,b}` yok. Mutasyonlar: sifir-dizin → A5 A9 · yildiz-gecer → A13 · kok-yok → A12 A13.
- **Eşleyici KAHİN'i:** `minimatch` (npm'in kendi kopyası, `dot:true`) ile 57 yol × 25 desen (çekirdek 19 + köke bağlı/`?`/`[..]` sentetik 6) → fark 2, ikisi tasarım: `/docs/*.md` (minimatch'te mutlak yol, bizde kök çapası) ve `A.ABAP` (Windows harf duyarsız). İlk tur (yalnız çekirdek 19 desen, 42 yol) fark 0; eski kod (dosya adı kolu) 10 yolda ayrışıyordu (`tools/build.js`, `webapp.js`, `mywebapp/a.js` → ui5 kuralı FP).
- **Recall ölçümü (gevşetme sorusu):** `.tmp/instructions-loaded.log` (Claude Code'un InstructionsLoaded olayını `hooks/instructions_loaded_log.py` yazar) her `path_glob_match` satırında `trigger=<dosya>` taşır — Claude Code'un GERÇEKTEN tetiklediği dosyayı veren deterministik yüzeydir. Bir makinede 4 proje günlüğü tarandı; 336 `path_glob_match` satırının TAMAMI tek bir proje günlüğündendi (öbür üçünde `trigger=` satırı 0 — B119 turunda yeniden sayıldı): yeni eşleyici 0 tetiği kaçırdı, 0'ı proje dışıydı. Kontrol grubu: `**/` sıfır-dizin kolu kaldırılmış mutant aynı günlükte 1 tetiği kaçırdı — ölçüm kaçırmayı görebiliyor. Komut: günlükleri ayrıştırıp her `trigger`'ı `_proje_goreli` + `_desen_eslesir` ile kuralın `globs=` değerine karşı sınayan kısa bir Python betiği.
- **Geri uyum:** `proj` verilmezse (eski sürücü çağrısı, `core_fiziksel_kopya` "a3") davranış eskisidir (A6).

## B118 — Yayın sonrası Gateway hub kaydı ölçümü: `create_rap_service.hub_kaydi_olc` (TEK KAYNAK) · `step_publish` · MCP `adt_publish_service` (DEV_CORE #455 1. faz, 2026-11-29)

```
python tests/fixtures/publish_hub_kaydi/run.py      # 22/22, exit 0 (B121'den beri 36/36 — güncel sayım B121'de)
python tests/run_battery.py publish_hub_kaydi --kardes yazma_hukmu_durustlugu dogrulama_kosamadi aktivasyon_sahte_ok aktivasyon_govde_hukmu namespace_tesisat q393_namespace_ad_politikasi mcp_sahte_sonuc_uclusu mcp_profil_aktivasyon_offline mcp_arac_sinifi mcp_salt_okur_araclar --kardes-tam --precommit
```

- **Değişmezler:** ölçüm yalnız `published is True` iken koşar (A3 · C3: başarısız yayında 0 sorgu) · hüküm IWSG + IWOM'dan kurulur, OA2S yalnız `bilgi` (H2/A2/C2 KONTROL) · uyarı `ok`'u ve exit kodunu DEĞİŞTİRMEZ (A1 · C1) · bulunamayan tür `olculemedi`'dir, `tasinabilir` DEĞİL (H5 · H7) · ölçüm istisna fırlatmaz (H6 · A4: sorgu ucu olmayan istemcide yayın hükmü aynen).
- **Kontrol satırları SİLİNMEZ:** H2 · H8b · A2 · A4 · C2. A4, publish'i sahte 200 ile koşan eski fixture'ların (`yazma_hukmu_durustlugu` P2/K2) kırılmadığının çapasıdır: sahte istemcide `run_query` yok ⇒ `olculemedi`, `publish_notice` yine YOK.
- **Namespace'li binding (PR #464 bug kapısı):** H8b Issue #455'in ölçtüğü biçimi kurar: `/<NS>/X_O2_0001` + `/<NS>/X_O2_MDL_0001_BE` paketli ve istekli, `$TMP`'de Z artığı. Beklenen hüküm bilinçli olarak `olculemedi`: IWSG doğrulanır, IWOM adı türetilemediği için ölçülmez. `tasinabilir` ölçülmeyeni onaylamak, `uyari` doğru kayda sahte uyarı olurdu. H8c: Z artığı paketli olsa da `IWSG+_BE` tahmini `tasinabilir` üretmez. Ad biçimi: Z adında `<SRVB>_<VER>_BE` canlı ölçüldü. Namespace'siz Z artığı tek tüketici gözlemidir; namespace'li model emsali `…_MDL_<VER>_BE`'dir.
- **Mutasyonlar (14; kaynağa METİN olarak enjekte):** CORE-07, düşen küme `_BEKLENEN_DUSEN` ile EŞİTLİKLE kıyaslanır. Çıkış kodları: 1 beklenen kümeyle düştü · 2 SAPMA · 3 KURULAMADI (çapa tam 1 kez değil ya da mutant derlenmedi). Kipler: `--mutasyon-oa2s` H2/A2/C2 · `-istek` H1/H3 · `-yerel` H1/H4/A1 · `-yok-basari` H5/H7/H8b/H8c · `-ns` H8/H8b · `-ns-iwom` H8/H8b/H8c · `-artik` H8b · `-ns-yol` H8 · `-ayristirma` H10 · `-ad` H12 · `-cli` C1/C2 · `-basarisiz` C3 · `-atom` A1/A2/A4/A6 · `-atom-stdout` A6. Mutant aynı modül adıyla `sys.modules`'a konur ⇒ atom'un fonksiyon içi `import create_rap_service`'i de mutantı alır. Önceki sözleşmede (düşünce exit 0, kaçınca exit 1) kaçan mutant bataryada DUSTU = PASS görünürdü; CORE-07 bunu kapattı.
- **Sahte veritabanı:** sorgunun `OBJECT IN (...)` + `OBJ_NAME IN (...)` literallerine göre tablo satırlarını süzer (SQL'in yaptığını yapar, hüküm taşımaz). Sahte istek numarası XML-güvenli olmalı (`<TR>` gibi açılı ayraç yanıtı bozar — ilk kurulumda 6 sahte FAIL bu yüzdendi).
- **KAHİN:** `_datapreview_satirlari` ↔ `sap_client.SAPClient.run_sql_query` ayrıştırıcısı (aynı XML). Bilinçli tek fark: kolonsuz + `totalRows`'suz gövde kahinde `[]`, bizde ValueError → ÖLÇÜLEMEDİ (`sap_adt_lib` E070 okuyucusunun kararı).
- **Canlı (salt okur) kontrol grubu reçetesi:** taze süreçte `sap_adt_lib.set_explicit_working_dir(<proje>)` → `create_rap_service.hub_kaydi_olc(SAPADTClient(), "<SRVB>", "0001")`. `$TMP`'de kalmış bilinen bir servis `uyari`, paketli bir servis `tasinabilir` vermeli. Yalnız TADIR/E071 SELECT; publish çağrısı YOK.
- **ÖLÇÜLMEDİ:** gerçek yayının hemen ardından ölçüm (kaydın gecikmeli yazılıp yazılmadığı) · namespace'li binding'in otomatik kayıt yolu ve IWOM model adının hangi tablodan okunacağı (bu turda ad türetilmiyor, eksen ÖLÇÜLEMEDİ) · OData V4 (`odatav4/publishjobs` araçlarda yok) · MCP süreci (atom değişikliği restart ister).

## B119 — ADR 0005-A ad kapısı kütüphane katmanında: lib create_* / lock_object / set_object_source / delete_object / aktivasyon · SAPClient çıplak üç metot + aktivasyon · altı çıplak-session betiği + aktivasyon CLI'ları (2026-11-29; aktivasyon 2026-11-30)

```bash
python -I tests/fixtures/lib_ad_kapisi/run.py                       # 136/136, exit 0
python -I tests/fixtures/lib_ad_kapisi/run.py --mutasyon-lock       # her kip: exit 1 = ilan edilen küme TAM düştü
python tests/run_battery.py lib_ad_kapisi --kardes push_ad_kapisi q393_namespace_ad_politikasi fugr_include_yazim class_include_push kilit_birakma_durustlugu push_onkontrol_olculemedi publish_hub_kaydi inspector_a3_proje_disi lock_modification_support set_object_source_bicim_durdurma populate_ddic_fail_closed populate_tables_unit_kind msag_mesaj_silme msgtext_uzunluk_guard pbe_msag_textpool responsible_kacis ddic_aktivasyon_notu aktivasyon_govde_hukmu namespace_tesisat ad_kabul_tam_dize yazma_hukmu_durustlugu b0_secim aktivasyon_sahte_ok aciklama_412_retry dogrulama_kosamadi mcp_sahte_sonuc_uclusu enhs_badi_spot enhs_tip_yuzeyi fugr_faz2_ioc_sondasi aktivasyon_baseline_tazeligi checkrun_sozdizimi mcp_profil_aktivasyon_offline transport_gorev_istek_cevrimi --kardes-tam --precommit
```

- **Bölümler:** U = URL→ad çözümü (KAHİN `get_object_url`/`get_source_url`/`get_class_include_url`/`get_fugr_include_url` gidiş-dönüşü + `get_adt_type_from_url` tip eşliği; U5 çözülemeyen URL ⇒ None; U7 değişmez: hiçbir koleksiyon diğerinin parça öneki değil, ilk eşleşme tek eşleşmedir) · K = URL kararı · L = `SAPADTClient` metotları sahte session'la (L15-L17 aktivasyon: tekil · toplu faz `ioc` yanıtıyla · `syntax_check_via_activation`) · V = modül `validate_object_name` · S = `SAPClient` (S5-S7 aktivasyon + `syntax_check`; S7s red sözlüğünü CLI'ın gerçek `olculemedi_sebebi`'ne verir → `ad_kapisi`) · R = `create_rap_service.activate` / `activate_and_verify` (MCP `adt_activate` de çağırır) · B = altı betik + `activate_object.py` / `syntax_check.py` ALT SÜREÇTE (gerçek giriş noktası; sürücü `SAPADTClient`'ı kurulunca `OLAY:` basıp 97 ile çıkan kayıtçıyla değiştirir).
- **Hüküm ölçütü:** RED = `SAPValidationError` + metinde `ADR 0005-A` + sahte session olay sayısı 0 (her öznitelik erişimi olaydır, CSRF dahil) · KONTROL = aynı metot müşteri adıyla session'a varır. Betikte RED = exit 2 + `[BLOCK]` + `parti YAZILMADI` + `OLAY:` YOK + Traceback yok; KONTROL = `OLAY:SAPADTClient` (istemci kuruldu).
- **Kontrol satırları SİLİNMEZ:** L11k (var olmayan Z nesnesinin kilidi geçer — varlık sorgusu yok) · L11y (yaratma akışı: `create_structure` POST 201 → `lock_object` kapıdan geçer, kilit isteği gider) · L5 (`ref_structure=BAPIRET2` başvurulan yapı RED DEĞİL) · L2k (`LZSD001_FGF01` L-grup istisnası) · B3k (`EZ…` kilit tipi) · B4v (`--verify-only` salt okuma kapı dışı) · B4vdk · B6ck · B6dk · L14k · S3k · L15k/L15e/L15b/L15s (Z · kilit `EZ…` URL tipiyle · URL yerine tip belirteci · bildirilmiş `/NSPC/`) · L16k (toplu fazda Z metot alt nesnesi `name=HESAPLA` reddedilmez; ad Z/Y ile başlamamalı, yoksa `--mutasyon-lib-toplu-ad` kör kalır — `ad_da=False`) · S5k/S6k/S7k · R1k/R2k · B7k/B7n · B8k · B8d (`syntax_check.py` DDIC yolu salt okur, kapı dışı).
- **Metin havuzu uçları (#495, 2026-12-23):** `textelements/{classes,functiongroups}` için U6 · K10-K18 · L18/L18f. Red vektörleri `Verilen: <ad>` arar ve metinde `cozulemedi` geçerse düşer: çözülemeyen URL de ADR 0005-A imzasıyla reddedilir, yalnız imzaya bakan vektör satır sökülünce yeşil kalırdı. K16/K17 = aktivasyonda Z ad + standart nesnenin URL'i (tek satır sökülünce geçer). Koleksiyon tablosuna satır eklenince o satır için de tek satır söken bir kip eklenir (`te-sinif` / `te-fugr` deseni); `ek-koleksiyon` tabloyu toptan boşaltır, tek satırı ölçmez.
- **Parti kuralı:** tek kötü ad ⇒ partinin hiçbir satırı yazılmaz, istemci hiç kurulmaz (B1/B2/B5/B6b'de ilk satır Z, kötü ad sonra gelir ⇒ `--mutasyon-parti-ilk` yalnız ilk hatayı toplayan kopyayı yakalar).
- **Dal sırası = kapı koşulu (PR #466 F1):** betiğin `main`'i bir yazma dalını kapı koşulundaki bayraktan ÖNCE seçiyorsa (msag: `--delete` → `--verify-only`) kapı koşulu o dağıtım yüklemiyle aynı yazılır; B4vd bunu ölçer. Aktivasyon da yazmadır: aktive edilen ad kapı listesindedir (B6c/B6d; projeksiyon adı B6p'de DAVRANIŞLA — ret çıktısı reddedilen her adı `Verilen: <ad>` diye basar; B6n `_` içeren namespace'te `_I_`→`_C_` önek bozulmasını ölçer: `/AB_I_C/SD_I_X` → `/AB_C_C/SD_C_X`).
- **Nokta parçası (2026-12-23):** URL yolunda `.` / `..` varsa iki karar da RED: K19 (düz) · K19k (kodlu, ters bölü, `;`) · K20 (aktivasyon ada düşmez) · K21 (KAHİN: `requests` `..`'yı istekten önce çözer) · K22 (kontrol: sorguda, `#` sonrasında ya da ad içinde nokta) · L19 · L20. Kipler: `nokta-yazma` · `nokta-akt` · `nokta-kodlu` · `nokta-sorgu`. `yazma_url_adlari`'nın `None` dönmesi YETMEZ: aktivasyon o durumda yalnız verilen adı denetler. İstemci `%2e%2e`'yi telde düz `..` olarak gönderir; ÖLÇÜLMEDİ: sunucunun `..`'yı çözüp çözmediği (kapı yine reddeder).
- **Mutasyonlar (56; kaynağa METİN olarak enjekte; `sc-sebep` (Ö-2) · aktivasyon kapı noktası başına bir: `akt-ad` · `akt-cozulemez` · `akt-parti` · `lib-akt` · `lib-toplu` · `lib-toplu-ad` (ters yön) · `lib-sc` · `sc-akt` · `sc-akt-fugr` · `sc-syntax` · `cli-akt` · `cli-syntax` · `cli-syntax-ddic` (ters yön) · `crs-toplu` · `crs-tekil`):** CORE-07, düşen küme ilan edilen kümeyle EŞİTLİKLE kıyaslanır. Çıkış: 1 düştü · 2 SAPMA · 3 KURULAMADI (çapa tam 1 kez geçmeli, mutant derlenmeli). Aynı `_url_ad_kapisi(object_url)` satırı üç metotta geçer ⇒ çapa ardından gelen satırı da içerir.
- **Taban kontrolü:** fixture 09f8259 `scripts/` kopyasında koşulunca 45/102 (2026-11-30; ilk sürümde 30/72): U/K bölümleri çöker (fonksiyonlar yok, Z0 satırı), düşen vektörlerin tamamı RED vektörüdür; kontrol vektörleri tabanda yeşildir.
- **Kum:** `CLAUDE_PROJECT_DIR` = `mkdtemp` (`.conn_adt` yok ⇒ namespace kabulü kapalı), `ADT_*` ortamı temizlenir; geçici CSV ve sürücü yalnız `mkdtemp` altına yazılır. Koşu öncesi/sonrası `ls -d /c/NSPC "/c/Program Files/Git/NSPC" /c/AB` → üçü de "No such file".
- **ÖLÇÜLMEDİ:** canlı SAP'de gerçek yaratma akışı (yalnız sahte session) · FM (`Z_…`) ve tip grubu için ad_politikasi'nda TİPE ÖZGÜ kural yok — genel `musteri_adi_mi` (Z/Y ya da bildirilmiş `/<NS>/`) uygulanır · MCP sunucu katmanı (`guardrails.py`) bu turda değiştirilmedi: yazan 8 araç (`adt_post_shell` · `adt_push_source` · `adt_delete` · `adt_activate` · `adt_publish_service` · `adt_domain_create` · `adt_dtel_create` · `adt_struct_create`) kendi guardrail çağrısını taşıyor (AST sayımı); MCP'nin lib'i çağırdığı yerlerde lib kapısı ikinci katmandır · `create_transport` ad kapısı almadı (nesne yazmaz). Aktivasyon istisnası 2026-11-30'da KALDIRILDI (kullanıcı kararı: aktivasyon da yazmadır) · toplu fazda SAP'nin döndürdüğü `ioc` referans biçimleri yalnız korpustaki biçimlerle ölçüldü (sınıf + `#type=CLAS%2FOM` parçası, FUGR, FM, arayüz); korpus dışı bir URI biçimi çözülemezse ref adı tipsiz denetlenir (alt nesne adı müşteri biçiminde değilse RED ⇒ fail-closed; Z adlı ref geçer) — canlıda böyle bir biçim ÖLÇÜLMEDİ · `create_rap_service` `bactivate`/`pbactivate`/`cdsactivate` ham POST'ları yalnız `main` kapısının arkasında (modül içi; dış çağıranı yok — AST/grep) · `_projeksiyon_bdef_adi` `_` içeren namespace'te öneki bozar (B6n RED, fail-closed) — türetme kuralının düzeltilmesi ayrı karar.

## B121 — Hub kaydı adı SRH → SRG zincirinden OKUNUR + `$TMP` = SAP tasarımı (DEV_CORE #455 2. faz, 2026-11-30)

```
python tests/fixtures/publish_hub_kaydi/run.py      # 36/36, exit 0
python tests/run_battery.py publish_hub_kaydi --kardes yazma_hukmu_durustlugu dogrulama_kosamadi aktivasyon_sahte_ok aktivasyon_govde_hukmu namespace_tesisat q393_namespace_ad_politikasi mcp_sahte_sonuc_uclusu mcp_profil_aktivasyon_offline mcp_arac_sinifi mcp_salt_okur_araclar --kardes-tam --precommit
```

- **Değişmezler (B118'e ek):** zincir kaydı varsa IWSG/IWOM adı OKUNUR (Z1 · Z2: zincir modeli türetilenden farklıysa okunan ad ölçülür · Z3: namespace'li `_MDL_` IWOM ölçülür → `tasinabilir`) · okunan her ad zorunludur (Z5: çok aktif model) · `IS_ACTIVE` domain'i `/IWFND/MED_MDL_ACTIVE_FLAG` (DD07T `A` = Active, `I` = Inactive; canlıda 838/838 `A`): `I` model hükme girmez (Z6), boş/bilinmeyen değer SIKI yönde zorunlu (Z11), hepsi `I` ise hepsi zorunlu (Z13) · zorunlu modelin biri TADIR'da yoksa `olculemedi` ve notice yalnız bulunamayan adı yazar (Z12) · sürüm SRH `SERVICE_VERSION` kolonundan süzülür, ad eki yalnız kolon boşsa (Z8: ad `_0001` ile bitse de kolon `0002` ⇒ zincir boş · Z10: eksiz ad + kolon `1` ⇒ okunur) · okunan ad da SQL süzgecinden geçer (Z9) · zincir okunamaz/boşsa ESKİ yol aynen (Z7 KONTROL · H1–H13 zincirsiz koşar) · `ad_kaynagi` (`zincir` · `turetildi_bos` · `turetildi_okunamadi` · `ad_gecersiz`) çıktıda, CLI'da `ad kaynağı:` satırı (C4).
- **Kontrol satırları SİLİNMEZ:** B118 listesi + Z1 (zincir = türetilen ad ⇒ hüküm aynı) + Z7 (zincir tablosu okunamaz ⇒ Z sağlıklı servis yine `tasinabilir`). H8/H8b/H8c bilinçli olarak ZİNCİRSİZ kalır: eski yolun namespace sözleşmesini taşırlar.
- **Mutasyonlar (27; CORE-07; kapı-2 sonrası sayım — ayrıntı fixture başlığında):** B118'in 14'ü (bazılarının beklenen kümesi yeni vektörlerle genişledi: `oa2s` +C4/Z1/Z3/Z6/Z7 · `yerel` +Z5 · `ns` +Z3 · `ns-yol` +Z4 · `ad` +Z9 · `cli` +C4) + 11 yeni (kapı-1 sonrası: `oa2s` +Z10 · `yerel` +Z11 · `zincir-yok` +Z9/Z10/Z11 · `zorunlu` +Z11 · `-aktif` = 1. tur `== "X"` süzgeci → Z6 · `-aktif-sikilik` Z11 · `-surum-ek` Z8/Z10 · `-kaynak-ayrimi` Z7/Z9; kapı-2: `-kayip` (zorunlu kümede biri yeter) Z12 · `-hepsi-pasif` (`or ilgili` yok) Z13, ayrıca `yerel` +Z13 · `yok-basari` +Z12 · `zincir-yok` +Z12/Z13 · `zorunlu` +Z12): `-z-yol` H1 · `-tmp-tasarim` H1/Z4 · `-zincir-yok` (zincir okunmaz, ad türetilir = eski tasarım) H13/Z1/Z2/Z3/Z4/Z5/Z7/C4 · `-zorunlu` Z5 · `-aktif` Z6 · `-srh-surum` Z8 · `-zincir-ad` Z9 · `-zincir-dusus` H10/Z7/Z9. H1/A1 çapası `$TMP` yerine `yerel pakette ($TMP)` (notice'teki `$TMP` tasarım cümlesi `-yerel` mutantını maskeliyordu; ilk koşuda `[SAPMA] eksik=['A1','H1']`).
- **Sahte veritabanı:** SRH sorgusu `OBJECT_NAME = '<ad>'`, SRG sorgusu `SRV_IDENTIFIER IN (...)` literaliyle süzülür; `srh_hata` yalnız zincir sorgularında fırlar (TADIR/E071 çalışır).
- **KAHİN:** SRH/SRG yanıtı aynı `_datapreview_satirlari` ayrıştırıcısından geçer (B118 kahini). Üreticinin SAP erişimi yoktu; canlı ölçümleri bug kapısı yaptı (salt okur): `IS_ACTIVE` değer kümesi A/I (kapı-1, 838/838 `A`) · SRH/SRG SQL metni canlıda Z ve namespace'li serviste doğru satırı döndürdü · `SERVICE_VERSION` 4 haneli (`0001`/`0002`) (kapı-2).
- **Canlı (salt okur) kontrol grubu reçetesi:** B118 reçetesi + çıktıda `ad_kaynagi == "zincir"` beklenir (Z servis ve namespace'li servis). SRH'de kaydı olmayan bir servis `turetildi_bos`, zincir sorgusu düşerse `turetildi_okunamadi` verir.
- **ÖLÇÜLMEDİ:** bu modülün `hub_kaydi_olc` uçtan uca canlı koşumu (kapı SQL metnini ayrı koştu) · OData V4.
## B120 — Ortak ekran kütüphanesi şablonu: `library/` + tüketici `app/` + `app-bagimsiz/` ayrımı · std/03 §10.0.2 · FE-58 / DOC-FS-09 (2026-11-30)

```
UI5_CLI=<ui5.cjs yolu> python tests/fixtures/ui5_ortak_kutuphane_sablonu/run.py      # taban (CLI'sız E1/E2 tek [ATLA] satırı)
UI5_CLI=<ui5.cjs yolu> python tests/run_battery.py ui5_ortak_kutuphane_sablonu --kardes ui5_freestyle_sablon ui5_library_kipi ui5_kutuphane checklist_check --kardes-tam --precommit
python scripts/validators/checklist_check.py --harita-denetim     # FE-58 · DOC-FS-09 map ↔ checklist
python scripts/validators/checklist_check.py --reach             # FE-58 → claude/rules/ui5-freestyle.md
```

- **Sonuç (bu PR):** batarya `ui5_ortak_kutuphane_sablonu` + kardeş `ui5_freestyle_sablon` · `ui5_library_kipi` · `ui5_kutuphane` · `checklist_check` (`--kardes-tam --precommit`, `UI5_CLI` ile) → **129/129 PASS** (taban 19/19, E1/E2 gerçek build PASS; 8 kip ilan edilen kümeyle DÜŞTÜ; kardeşler 16+21+3+75 kip) · `core_precommit --all` exit 0 (yeni dosyalarda bulgu yok) · `checklist_check --harita-denetim` [OK] 188 madde · `--reach` FE-58 PASS · b0_secim 21/21 · core_index_kapsam 19/19 · core_fiziksel_kopya 63/63 · frontmatter_lint 194/194
- **Sonuç (kapı-1 düzeltme turu, 2026-12-03):** batarya-1 (aynı kardeş kümesi, `--kardes-tam --precommit`, `UI5_CLI` ile) → **131/131 PASS** (taban 19/19 + 10 kip · kardeş tabanları 45/45 · 40/40 · 12/12 · 347/347 + 16 · 21 · 3 · 75 kip · precommit). Doküman düzenlemeleri koşu sırasında yapıldığından son içerikle yalnız üç taban yeniden koşuldu: `ui5_ortak_kutuphane_sablonu` 19/19 · `ui5_freestyle_sablon` 45/45 · `checklist_check` 347/347 · `core_precommit --all` rc 0 (1210 dosya). Önceki turla sayım farkı: 19 = 17 + E1 + E2 (CLI'sız 17/17 + tek `[ATLA]` satırı); kip 8 → 10 (`-rowmode` üçe bölündü). ⚠ `core_precommit --all` çalışma dizinindeki repoyu tarar; worktree dışından çağrılırsa başka repoyu tarar (bu turda bir kez yaşandı — `frontmatter: 0 tanım dosyası` satırı ele verdi).
- **Sonuç (kapı-2 düzeltme turu-3, 2026-12-03):** yalnız yorum + doküman değişti ⇒ tam kardeşli batarya koşulmadı. `run_fixture_tests --degisen <12 dosya>` ⇒ 6 birim, 6/6 PASS · `run_battery ui5_ortak_kutuphane_sablonu --precommit` (`UI5_CLI` ile) → 12/12 PASS (taban 19/19 + 10 kip, `core_precommit --all` cwd = worktree rc 0, 1210 dosya) · `--reach` DOC-FS-09 → `standards/04-documentation-fs-ts.md` (yazım kanalı değişti: `claude/rules/ui5-freestyle.md` FS yazımında yüklenmez) · `--harita-denetim` [OK] 188. ⚠ `run_fixture_tests --degisen` göreli yolu çalışma dizinine göre çözer: worktree dışından çağrılırken yollar mutlak verilmeli, yoksa "repo DIŞI" sayıp TAM süite düşer (bu turda bir kez yaşandı).
- **Sonuç (netlik düzeltme turu-4, 2026-12-03):** yalnız kural metni değişti (11 doküman; kod/test yok) ⇒ batarya ve mutasyon kipi koşulmadı. `run_fixture_tests --degisen <11 mutlak yol> --listele` ⇒ `claude/memory-seed/*.md` seçim haritasında desensiz → TAM süite (fail-closed) ⇒ yerelde koşulmadı, CI koşar. Tohum hariç 10 dosya ⇒ 7 birim, 7/7 PASS. Tohum ders gövdesi için ayrıca `tests/fixtures/tohum_yayilim_m4/run.py` → 12/12 OK. `--reach` FE-58 → kural satır 25 · DOC-FS-09 → std/04 satır 542 · `--harita-denetim` [OK] 188 · `core_precommit --all` cwd = worktree rc 0 (1210 dosya, ENGEL 0). Netlik okur paketleri: `.tmp/tur4/netlik_paket_tur4.py <worktree>`. Orijinal `.tmp/netlik/netlik_paket.py` gömülü eski beklenen metnini `beklenen.md`'ye YAZAR — lider düzeltmesini ezer, o yüzden koşulmaz.
- **Sonuç (kapı-3 düzeltme turu-5, 2026-12-03):** yalnız kural metni değişti (11 doküman + changelog/recipes; kod/test yok) ⇒ batarya ve mutasyon kipi koşulmadı. `run_fixture_tests --degisen <11 mutlak yol> --listele` ⇒ tohum dosyası → TAM süite (fail-closed; yerelde koşulmadı, CI). Tohum hariç 10 dosya ⇒ 7 birim, 7/7 PASS. `tohum_yayilim_m4` → 12/12 OK. `--reach` FE-58 → kural satır 26 · DOC-FS-09 → std/04 satır 542 · `--harita-denetim` [OK] 188. **Bayat ifade taraması reçetesi** (metin düzeltme turunun kanıtı): her eski ifade için `rg -U -n -o -e "<desen>" standards playbook claude CLAUDE.core.md` — desende kelimeler arasını `\s+` ile yaz (md satır kırılımlıdır: düz boşluklu, satır kipinde desen iki satıra bölünmüş ifadede sahte sıfır verir; ölçüldü 2026-12-03: std/03 §10.0.2 KAPSAM'da "liste içerse de" iki satıra bölünmüş — `rg -c "liste içerse de"` 0 eşleşme (rc 1), `rg -U -c "liste\s+içerse\s+de"` 1 eşleşme); desende Türkçe harfleri `[ıi]` `[şs]` `[öo]` `[çc]` `[üu]` sınıfıyla yaz (ASCII'leştirilmiş metinde sahte sıfır olmasın). "0 sonuç" iddiası kapsamı (taranan dizinler) ve pozitif kontrolü birlikte yazar: düzeltmeden önceki eşleşme listesi + yeni ifadenin eşleşme sayısı/listesi.
- **Sonuç (kapı-4 düzeltme turu-6, 2026-12-03):** yalnız kural metni değişti (7 doküman + changelog/recipes; kod/test/tohum yok) ⇒ batarya ve mutasyon kipi koşulmadı. `run_fixture_tests --degisen <9 mutlak yol> --listele` ⇒ 5 birim (tohum dosyası değişmediği için TAM süite düşmedi) → 5/5 PASS rc 0. `--reach` FE-58 → kural satır 26 · DOC-FS-09 → std/04 satır 542 · `--harita-denetim` [OK] 188 · `core_precommit --all` (cwd = worktree, kabukta dizin değiştirmeden: `subprocess.run(..., cwd=<worktree>)`) rc 0. Bayat ifade taraması yukarıdaki reçeteyle (`rg -U` + `\s+`); pozitif kontrol olarak düzeltmeden önceki okur paketleri (`.tmp/netlik/okur-*.md` anlık kopyası) kullanıldı — kural metnini aynen taşıdıkları için eski ifadenin önceki eşleşmesini verirler.
- **Değişmezler (taban; ayrıntı koşucu docstring'i):** K1 kütüphane kimliği altı yerde aynı (`.library` · `library.js` · src ns yolu · `ui5.yaml` · `ui5-deploy.yaml` · `package.json`) · K2 sürüm dört yerde aynı · K3 messagebundle EN↔TR + kodun andığı her anahtar · K4 kütüphane içi bağımlılık/fragment çözümü · K5 `.library` ↔ `library.js` bağımlılıkları · A1 manifest `libs` + `ortak` modeli · A2 `index.html` resource-roots · A3 `ui5.yaml` servestatic (proxy'den sonra) + `build-lib` · A4 ⭐ `app/webapp`'ta kütüphane modülüyle aynı adlı kopya YOK (`Config.js` hariç) · A5 app bağımlılık çözümü · A6 `app` SurumParca = `surum/1.120` parçası · A7 ⭐ Toplam'lı grid `visibleRowCountMode`, `rowMode`/`satirModu` YOK, `rowsGuncellendi()` · A8 i18n · I1 ⭐ kimlik izi deseni yok · V1 üç UI validator'ı kumda gerçek giriş noktasından · E1/E2 gerçek build.
- **Mutasyonlar (10, düşen küme EŞİTLİKLE; kapı-1 Ö2 sonrası):** `--mutasyon-kopya-util` {A4} · `-libs-yok` {A1} · `-resource-root` {A2,A3} · `-vrcm-yok` {A7} (YALNIZ view'dan `visibleRowCountMode` silinir) · `-satirmodu-cagri` {A7} (YALNIZ controller `SurumParca.satirModu` çağırır, view aynen) · `-rowmode-ekle` {A7} (YALNIZ view'a `<table:rowMode>` eklenir, `visibleRowCountMode` durur) · `-ns-ayrisik` {K1} · `-bundle-anahtar` {K3} · `-kimlik-izi` {I1,A1} · `-parca-ayrisik` {A6}. Çıkış: 0 taban · 1 ilan edilen kümeyle düştü · 2 SAPMA · 3 KURULAMADI.
- **E2 yer tutucu:** şablon `<MANIFEST_SURUMU>` / `<BACKEND_UI5_SURUMU>` taşır; build kopyasında `1.60.0` / `1.120.0` ile doldurulur. Kontrol grubu: doldurmadan `app-bagimsiz/` de aynı `Invalid Version` hatasını verdi ⇒ hata şablon yer tutucusundandır, kütüphane bağından değil.
- **Kum:** `tempfile.mkdtemp` + `atexit`; koşu öncesi/sonrası `ls -d` sondası (sürücü kökü · worktree `SOURCE_CODES`/`dist`) "No such file". Gerçek `ui5 build` yalnız kum dizinine yazar.
- **ÖLÇÜLMEDİ:** taze FE ajanı kabul testi (lider merge sonrası koşar — kanonik tasarım §4) · UI5 1.114–1.119 bandı (kural kütüphanesiz gövdeye yönlendirir) · ikinci kullanıcıyla paylaşılan varyant sahiplik senaryoları (yalnız ad benzersizliği, ETag ve görünürlük canlıda ölçüldü) · CI'da gerçek build (ui5 CLI yok ⇒ E1/E2 `[ATLA]`, ATLA ≠ PASS) · gerçek BSP deploy'u.

## B122 — Şablon kabul testi (K7) dört bulgusu: Excel tarih aralığı · tutar hücresi para birimi · yeni paket linkleri · fixture satır sonu (2026-12-05)

```
python tests/fixtures/yeni_paket_sablon_linkleri/run.py          # taban + --mutasyon-bir-seviye-kisa | -core-oneksiz | -registry-core
python tests/fixtures/ui5_ortak_kutuphane_sablonu/run.py --mutasyon-vrcm-yok   # Windows'ta artık A7 ile DÜŞER (önce KURULAMADI)
UI5_CLI=<ui5.cjs yolu> python tests/run_battery.py ui5_ortak_kutuphane_sablonu --kardes ui5_freestyle_sablon yeni_paket_sablon_linkleri rules_naming_standard sablon_zorunlu_maddeler core_index_kapsam b0_secim parca_tamlik ui5_library_kipi --kardes-tam --precommit
```

- **Yeni değişmezler:** `ui5_ortak_kutuphane_sablonu` A9 (`_secimFiltreleri` gövdesi `f.dateFrom` + `f.dateTo` + Filter.view'da
  DateRangeSelection'ı taşıyan FormElement'in etiket anahtarı) · A10 (TOPLANAN'da birimi `Currency` olan kolonun hücresi
  `parts [tutar, Currency]` + `type: 'Currency'` + `showMeasure: false`, core:require `Currency` → `sap/ui/model/type/Currency`;
  miktar hücresi tam olarak kısıtsız `Decimal`) · `ui5_freestyle_sablon` V11 (her odata Decimal hücre bağlaması
  `scale: 'variable'`) · `yeni_paket_sablon_linkleri` L1/L2 (gerçek `bootstrap_package.py` alt süreci; üretilen her `.md`'nin
  `](…)` göreli linki proje içinde var olan dosyaya çözülür, `<proje>/core/…` çekirdek köküne eşlenir; paket dışı ≥ 5;
  L2 üçüncü bağlam `ERP/MM/YSD001_CLC`) · L3 (package-registry PROJE hedefi).
- **Mutasyonlar (5 yeni, düşen küme EŞİTLİKLE):** `--mutasyon-secim-tarihsiz` {A9} · `--mutasyon-tutar-decimal` {A10} ·
  `--mutasyon-decimal-kisitsiz` (V11; o koşucunun sözleşmesi exit 1) · `--mutasyon-bir-seviye-kisa` {L1,L2,L3} (eski biçim;
  registry `SOURCE_CODES/governance/`'a çözülür) · `--mutasyon-core-oneksiz` {L1,L2} · `--mutasyon-registry-core` {L1,L2,L3}.
- **Davranış ölçümü (fixture DIŞI, çevrimiçi CDN — fixture'lar çevrimdışıdır):** headless chromium (mevcut playwright kabuğu,
  `executablePath`), `page.route` ile sahte origin; `tr`. (a) tip bandı: kısıtsız odata Decimal 1.71.81 · 1.84.59 kesri atar
  (`"12.50"` → `12`), 1.96.49 · 1.108.55 · 1.114.13 · 1.120.50 atmaz, sondaki sıfırı düşürür (`12,5`); `scale: 'variable'`
  eski iki sürümü yenilerle eşitler; Currency parts 6 sürümde `"12.50"` EUR/TRY → `12,50`, JPY `"1250"` → `1.250`, KWD
  `"12.345"` → `12,345`. (b) gerçek şablon modülleri (`app/` List.controller + kütüphane `util/Tarih`, 1.120.52,
  `Europe/Istanbul` + `America/New_York`): `_secimFiltreleri` tarih satırı `01.01.2026 - 31.12.2026` ↔ `_buildFilters` BT
  `2026-01-01Z..2026-12-31Z`; tek sınır / tarihsiz → satır yok; view'dan okunan tutar bağlaması `12,50` · `1.250` ·
  `-1.250,50`, miktar `14`. Kontrol grubu: `git archive ada0f70` taban aynı düzenekte tarih satırı yok, tutar `12,5`.
- **ÖLÇÜLEMEDİ:** XMLView + `core:require`'lı hücre 1.120 öncesinde — düzenek tüm tipli hücreleri `""` verdi (global tip
  adıyla da); iki denemede kontrol grubu kurulamadı, üçüncü kurulmadı (programatik tip ölçümü yukarıda) · Excel dosyasının
  kendisi (Spreadsheet çıktısı) açılıp okunmadı — ölçülen `_secimFiltreleri` dönüşü (ExcelAktar'ın `baglam()` girdisi) ·
  iç içe `source_root` (`a/b`) — linkler o durumda bir seviye kısa kalır.
- **Kayıtsız koşucu envanteri (lider ek kalemi):** `tests/fixtures/*/run.py` 205 ↔ `OZEL_TESTLER` 202 ⇒ kayıtsız 3
  (`bootstrap_modul_klasoru` 8/8 · `guard_check_adlari` 10/10 · `ix_doctor_memory_git` 5/5 — hepsi #320, 2026-10-03; tabanları
  bugün yeşil ⇒ hepsi kaydedildi, kırmızı ya da bilerek dışarıda tutulan yok). Kayıt sonrası `harita_tamlik` kapsam + hayalet
  temiz; seçim: `bootstrap_package.py` → 5 birim · `init_project.py` → 7 · `ix_doctor.py` → 11 · `project-guard.yml` → 3.
  Tekrarını önleyen bir tamlık vektörü (run.py ↔ OZEL_TESTLER) EKLENMEDİ — yeni kontrol, ADR 0019 kararı liderde.
- **Sonuç (bu PR):** batarya-2 `ui5_ortak_kutuphane_sablonu` + 8 kardeş (`--kardes-tam --precommit`, `UI5_CLI` ile) → **90/91 PASS
  + 1 ATLA** (taban 21/21 + 12 kip · `ui5_freestyle_sablon` 47/47 + 17 kip · `yeni_paket_sablon_linkleri` 3/3 + 3 kip; ATLA =
  `core_precommit --all` 33 izlenmeyen dosya — `--wt-ac` provizyonu `.claude/` 32 + `core` 1, bu PR'ın dosyası değil; yeni koşucu
  `git add -N` ile index'te) · batarya-3 (kayıt eki) `bootstrap_modul_klasoru` + `guard_check_adlari` · `ix_doctor_memory_git` ·
  `b0_secim` · `parca_tamlik` `--kardes-tam` → **21/21 PASS** · `run_fixture_tests --degisen <bootstrap/init_project/ix_doctor/
  project-guard>` → 23/23 PASS. Tam süit CI'da (koşucu değişti ⇒ seçim TAM).

## B123 — Rapor seçim ekranı varyantı: kütüphane şablonu (`VaryantServisi` · `VaryantPenceresi` · `SecimVaryanti` · `TarihKurali`) + `app/` bağlantısı · std/03 §10.0.2 madde 6 · FE-58 ④ · DOC-FS-09 (2026-12-10)

```
UI5_CLI=<ui5.cjs yolu> python tests/fixtures/ui5_ortak_kutuphane_sablonu/run.py      # taban 23/23 (CLI'sız E1/E2 tek [ATLA])
UI5_CLI=<ui5.cjs yolu> python tests/run_battery.py ui5_ortak_kutuphane_sablonu --kardes ui5_freestyle_sablon ui5_library_kipi core_index_kapsam --kardes-tam --precommit
python scripts/validators/checklist_check.py --harita-denetim     # FE-58 · DOC-FS-09 map ↔ checklist
python scripts/validators/checklist_check.py --reach             # FE-58 → claude/rules/ui5-freestyle.md · DOC-FS-09 → std/04
```

- **Yeni değişmezler:** K3 önek kümesine `sv` (kodun andığı `sv.*` anahtarları iki dilde; önceden kapalı önek listesi
  `sv`'yi görmüyordu) · **A11** app `Config.SECIM_KIMLIGI` `[A-Z0-9_/]{1,40}` ve `PERSO_KEY`'den harf duyarsız karşılaştırmada farklı (`.upper()`) · Filter.controller
  `new SecimVaryanti(` + `raporKimligi: Config.SECIM_KIMLIGI` + `.baslat()` · `_secimUygula` gövdesinde `navTo(` /
  `onList(` / `.bindRows(` / `.read(` YOK · `onClear` gövdesinde `.standart()` · Filter.view `press=".onSecimVaryanti"` +
  `{ortak>sv.btn}` + `{sv>/etiket}` (sözdizimsel) · **T1** kütüphane `util/TarihKurali.js` + `util/Config.js` node alt
  sürecinde `sap.ui.define` saplamasıyla GERÇEK kodla: 7 kural (T = 10.12.2026; buHafta 07–13.12, gecenAy 01–30.11,
  sonNGun 7 04–10.12) + sınırlar (Pazar/Pazartesi · Ocak → geçen yılın Aralığı · N 1/366 · N 0/367 ve bilinmeyen tip
  istisna · taşan gün `null` · `gecerliN(1.5)` false · `uygunTipler("tek")`) + `?ortak-bugun=` (geçerli / taşan →
  gerçek bugün) + yaz saati (08.03.2026 geçişinde "son 7 gün" 04.03'ten başlar). Vaka sayısı 22 sabit (kısmi koşu
  yeşil sayılmaz); rc ≠ 0 ya da ayrıştırılamayan çıktı FAIL.
- **Düzeltme turu (2026-12-10):** **A1**'e `minVersion` ayağı (şablon `app/` manifest'inde kütüphane bağımlılığı
  `minVersion` taşır ve değeri ≤ kütüphane `SURUM`; şablon sürümü `1.1.0`) · **A11**'e "kurucuda `kirliMi:` → tanımlı
  metot" ayağı (`new SecimVaryanti({…})` gövdesinde `kirliMi: this.<ad>` + controller'da `<ad>: function` gövdesi).
  SINIR: `minVersion`'ın app'in kullandığı modülleri getiren sürüme EŞİT olduğu ölçülmez; eski kütüphanede UI5'in
  `minVersion` davranışı ÖLÇÜLMEDİ (asıl önlem reçete §1 modül kontrolü).
- **Saat dilimi (ölçüldü 2026-12-10, node 24, Git Bash):** ortam değişkeni `TZ=America/Los_Angeles` node'a geçmez
  (ofset −180 kaldı) ⇒ T1 dilimi süreç içinde `process.env.TZ` ile kurar (ofset 480/420) ve dilimin değiştiğini
  `dst` alanıyla ayrıca zorlar — değişmezse T1 FAIL (yaz saati ekseni kör koşu olarak yeşil sayılmaz).
- **Mutasyonlar (16, düşen küme EŞİTLİKLE; 4 yeni):** `--mutasyon-secim-kimlik-ayni` {A11} (SECIM_KIMLIGI = PERSO_KEY
  değeri) · `--mutasyon-secim-navto` {A11} (YALNIZ `_secimUygula` sonuna `this.navTo("list")`) · `--mutasyon-sv-anahtar`
  {K3} (TR bundle'dan YALNIZ `sv.err.dateN`, kütüphane kodunun andığı anahtar) · `--mutasyon-tarih-ms` {T1} ("son N gün"
  milisaniye aritmetiğine döner — yalnız yaz saati vakası düşer). Önceki 12 kip aynen (B120 + B122).
  Düzeltme turunda +2 (toplam 18): `--mutasyon-minversion-yok` {A1} (YALNIZ `minVersion` çıkar, kütüphane libs'te
  kalır) · `--mutasyon-secim-kirlimi-yok` {A11} (YALNIZ kurucudaki `kirliMi:` satırı silinir; metot yerinde kalır).
  `--mutasyon-libs-yok` çapası değere değil anahtara bağlıdır (regex) — `minVersion` değeri sürümle değişir.
- **KAHİN (taşıma eşdeğerliği):** kaynak kurulumun kütüphane commit'i ile şablon — `/* */` ve `//` yorumları çıkarılıp
  kütüphane ad alanı dönüştürülünce 7 modülün kod satırları satır satır EŞİT (VaryantServisi 274 · VaryantPenceresi
  338 · SecimVaryanti 304 · TarihKurali 65 · TablePersonalizer 481 · Config 48 · TumSatir 125); messagebundle(_tr)
  `#` dışı satır kümesi EŞİT. Kaynak kurulumda: refaktör kapısı (4 ekran ağ izi fark 0) + gate PASS + pilot raporda
  kullanıcı testi OK (UI5 1.120.23).
- **Sonuç (bu PR):** batarya → **66/67 PASS + 1 ATLA** [739 s] (taban 23/23 + 16 kip · `ui5_freestyle_sablon` 47/47 +
  17 kip · `ui5_library_kipi` 21 kip · `core_index_kapsam` 8 kip; ATLA = `core_precommit --all` rc 0, 1216 dosya —
  33 izlenmeyen dosyanın 33'ü de `--wt-ac` provizyonu (`.claude/` 32 + `core` 1); bu PR'ın 4 yeni dosyası
  `git add -N` ile index'te). `node --check` 9 JS hata 0. Kum: koşu öncesi/sonrası `ls -d /c/AB /c/NSPC
  <wt>/SOURCE_CODES <wt>/dist <wt>/…/library/dist <wt>/…/app/dist` → hepsi "No such file".
- **ÖLÇÜLMEDİ:** şablon `app/` bağlantısının tarayıcıda açılması (statik: A11 + T1; davranış kaynak kurulumda pilot
  raporda ölçüldü) · `Config` alanının sunucu tarafı fiili boyut sınırı · başka kullanıcının genel seçim varyantı
  canlıda iki gerçek kullanıcıyla · tek tarih / dönem türündeki alanlar (kütüphane yalnız `"aralik"` kodlar) ·
  küçük harfli seçim kimliğiyle okuma süzgecinin davranışı · CI'da gerçek build (ui5 CLI yok ⇒ E1/E2 `[ATLA]`) — T1
  CI'da node varsa koşar, yoksa `[ATLA]` (ATLA ≠ PASS).

## B124 — `gecici_temizlik` (proje `.tmp/` listele + tek onaylı silme) · `cekirdek_yenilikler` + session_start gerilik satırı özeti (2026-12-13)

```
python tests/fixtures/gecici_temizlik/run.py                    # 131/131 (Windows'ta J2 A1b A1c gerçek symlink SKIP — WinError 1314; POSIX CI koşar)
python tests/run_battery.py gecici_temizlik --precommit         # 39 kip; her kip ilan ettiği vektörü düşürür (fixture docstring'i)
python tests/fixtures/cekirdek_yenilikler/run.py                # 24/24 (araç Y1-Y6 · K1-K5 · O1-O2 · R1 · T1-T2 + hook H1-H6)
python tests/run_battery.py cekirdek_yenilikler --kardes session_start_origin_geriligi session_start_compact_dali --precommit   # 9 kip
```

- **gecici_temizlik kum kalkanı:** araç alt süreçte `KALKAN_KOD` sarmalayıcısıyla koşar — KUM dışına her `remove/unlink/rmdir/rename/open(w)` `kalkan.log`a yazılır ve `PermissionError` olur (Z0 vektörü log'un boş olduğunu ölçer). Sarmalayıcı `exec(compile(...))` kullanır: `runpy.run_path` `sys.argv[0]`'ı dosya yoluyla EZER, araç ise `argv[0]`ın kanonik `core/scripts/gecici_temizlik.py` olmasını şart koşar (gerçek komutla Z2 ayrıca ölçer). Koşu öncesi ve sonrası `ls -d C:/.tmp ~/.tmp <worktree>/.tmp/gecici-temizlik-plan.json $TEMP/ix_gt_*` — iki koşuda da "No such file".
- **Bağ koruması İKİ katmanlıdır** (bağ tespiti `lstat` + reparse/`S_ISLNK`, ve `kaldir` içinde her girdide `icinde_mi`). Tek katmanı söken mutasyon J1'i düşürmez; bu yüzden katman başına ayrı kip vardır: `--mutasyon-bag-takip` (A2 B5b), `--mutasyon-bag-takip-icinde-kor` (J1), `--mutasyon-reparse-kor` (yalnız Windows). Junction'da `os.path.islink` False döner (Python 3.11, ölçüldü) — tespit bu yüzden `st_file_attributes & 0x400` ile yapılır.
- **KORU taraması (T1):** `scripts/` + `mcp_servers/` + `tests/*.py` içindeki `.tmp/<ad>` literalleri `SINIFLAMA`'da sınıflanmış olmalı; yeni sınıflanmamış ad T1'i düşürür. HARITA'da `scripts/**` glob'u YOK (b0_secim sayaçları); başka bir betiğe yeni `.tmp` literali eklenmesini yalnız CI TAM yakalar (lider kararı 2026-12-13). Kâhin: Python AST, 243 dosya — regex okuyucu AST'in bulduklarının hepsini bulur (+1 yorum içi ad).
- **Tüketici projede ölçüm:** yalnız `--plan-yok` ile LİSTELE (salt okuma). `--sil` tüketici `.tmp` üzerinde fixture dışında koşulmaz.
- **cekirdek_yenilikler girdi sözleşmesi:** üst düzey ATX `## YYYY-MM-DD — başlık`. Kâhin markdown-it 4.2 (commonmark) ile 21 kenar vakası: setext / alıntı / liste içi h2 bilerek girdi değildir (biçim dışı listesinde görünür), HTML bloğu içi `## ` girdi sayılır. Sözleşme değişirse önce bu kâhin kıyası yeniden koşulur.
- **Diff üç noktalıdır** (`once...sonra`); K4 yerelde önde olan commit'in komutunun "silinen" görünmediğini, K4b ortak atasız geçmişte iki noktaya düşüşü ölçer.
- **Hook tarafı:** fixture, `session_start_origin_geriligi` kurulumunu kopyalar (core + `.claude` bağları, yerel çıplak origin, taze önbellek ⇒ fetch YOK). H3/H4 hook'u KUM'a kopyalar (`scripts/hooks` + `scripts/utils` + araç yok / `raise SystemExit(3)`). Kardeş fixture'ların KUM hook kopyalarında araç bulunmaz → gerilik olan vakada stderr'e "yenilik ozeti atlandi" notu düşer, sonuçları değişmez.
- **ÖLÇÜLMEDİ:** gerçek Claude Code oturumunda hook çıktısının ekranda görünümü (yalnız `additionalContext` metni ölçüldü) · ağlı fetch ile birlikte toplam açılış süresi (özet adımı ağsız, fixture deposunda 0,125 sn).
- **Salt-okunur dizin (2026-12-13 düzeltmesi):** R2 iç içe salt-okunur dizini kurar ve niteliğin tuttuğunu ölçer; `--mutasyon-ro-dizin-kor` yalnız R2'yi düşürmeli. Tüketici projede kanıt: `--sil` çıktısında `KISMİ` satırı yok.
- **Takma ad (Issue #485, 2026-12-21):** S10a-f plana elle takma ad ekler (sonda nokta · sonda boşluk · büyük harf · `is/` altı · `IS/` ara parça) — Windows'ta rc 2 "gerçek adla birebir eşleşmiyor" + TÜM geçerli adaylar yerinde; POSIX'te ad çözülmez → "artık yok". S10g 8.3 kısa ad (`GetShortPathNameW`; birim 8.3 üretmiyorsa SKIP — bu makinede C: TEMP'te AÇIK, gerçek vaka). S10k kontrol grubu (birebir KORU/çapa adı → ret yok). S10w uzun-yol önekiyle yaratılmış GERÇEK sonda noktalı girdi → `--sil` ATLAR, KORU yerinde. S10x KÂHİN: 16 adda "sonda '.'/' '" kuralı = normal yol ↔ uzun-yol lstat kimlik ayrışması; kural değişirse önce bu kâhin genişletilir (`nul` bilinen fark: aygıta çözülür, `icinde_mi` atlar). `--mutasyon-birebir-kor` → S10a-g · `--mutasyon-win32-ad-kor` → S10w; ikisi POSIX'te düşmez (beklenir).
- **Atıfta ad biçimi (Issue #493, 2026-12-22):** S11 her özel karakterli adı tek farkı `-` olan düz adlı kontrolüyle listeleme (S11l), plan SONRASI yazılan çapayla `--sil` (S11s) ve belge bağı uyarısında (S11b), kök + `is/` için ölçer; S11x sınır negatifi (atıftaki ad daha uzunsa kısa kardeş aday KALIR), S11p süslü parantez (çok grup · tavanı aşan liste · adı seçenek içinde biten liste dahil), S11j joker (jokerden sonra ayraç + joker sınırı), S11y diğer yazımlar (tırnak dahil), S11t okuma süresi (CPU süresi; normal ~0,3 sn, sınır 4 sn), S11f Windows adında olamayan karakterler (modül düzeyi). POSIX'te `" | < >` taşıyan adlar gerçek dosyayla da koşar ⇒ toplam sayı platformda farklıdır. Yeni bir atıf yazımı bulunursa önce S11 `vakalar` tablosuna eklenir; `*_DEVAM_RE`, `_kuyruk_bicimleri` ya da `_parcala`/`_ilerle` değişirse rastgele ad kıyası (yazılan ad kaçmamalı, eski desenin koruduğu düşmemeli) ve rastgele joker/süslü desen kıyası (bash'in açılımının verdiği her ad korunmalı) yeniden koşulur; kıyas üreteci seçenek İÇİNDE yol (`{x/f.txt,y}`), açıklama (`{x (eski)}`) ve iç içe grup da üretmeli, sonuç önceki sürümle de karşılaştırılmalıdır (ilk kıyasta bunlar yoktu, ikinci sürümün düşürdüğü sınıf görünmedi). `{x,y}`'yi metne açan bir sürüme dönülmez: açılım üsteldir, tavanı korumayı sessizce düşürür. `CAPA_RE`'yi söken kip bilerek yok: ikinci yol onun okuduğunu da eşler.

## B125 — `oturum_durumu.py` (`/basla` · `/gunsonu` durum tablosu, 2026-12-13)

```
python tests/fixtures/oturum_durumu/run.py                                   # taban 38/38
python tests/run_battery.py oturum_durumu --kardes b0_secim core_index_kapsam --kardes-tam --precommit
CLAUDE_PROJECT_DIR=<proje kökü> python scripts/oturum_durumu.py --acilis --no-fetch     # gerçek proje, salt okur
CLAUDE_PROJECT_DIR=<proje kökü> python scripts/oturum_durumu.py --kapanis --no-fetch --tarih <YYYY-MM-DD>
```

- **Değişmezler:** rc daima 0 (kullanım hatası 2) · tek yan etki `git fetch` (`--no-fetch` kapatır; `_origin_kontrol`
  ÇAĞRILMAZ — fetch önbelleğini yazar, `--mutasyon-yazar` A16'yı düşürür) · iş listesi kalemi ÜÇ biçim (`### T-` ·
  `## … (T-…)` başlığı · `- **T-… — …:**` maddesi) — yalnız birini okumak aktif paket kalemini sahte sıfıra düşürür ·
  aktif paket kaynakları ayrışınca HER değer taşınır (tek değer seçilmez) · KAPSAM BEYANI koşan satırlardan türetilir.
- **Gerçek proje kum kontrolü:** koşu öncesi/sonrası `git status --short` aynı · `.tmp/.core_fetch_cache.json` md5 aynı.
- **Bilinen sınır:** kova ve paket eşlemesi anahtar kelimeyle SEZGİSEL (çıktı bunu yazar).

## B126 — Kullanıcı mesajı kalitesi: std 14 · BE-90 / FE-59 / DOC-TS-09 (2026-12-25)

```
python tests/fixtures/checklist_check/run.py                                # M1 M1n M2-M5 dahil hepsi ok
python tests/fixtures/checklist_check/run.py --mutasyon-verify-elle         # düşen küme = {M4, V3}
python scripts/validators/checklist_check.py --harita-denetim               # map ↔ checklist tutarlı
python scripts/validators/checklist_check.py --repo . --reach               # BE-90 · FE-59 · DOC-TS-09 PASS
```

- **M2 örnek tabloyu std 14 §4'ten OKUR:** tablonun başlığı (`| Metin / no |`) değişirse M2 düşer. Sütun adı `ID` olursa
  ya da ilk hücreye checklist kimliği girerse `--verify-report` onu kapsama satırı sanar (M5 bunu ölçer).
- **Eski hükmün geri gelmediği tarama:** `rg -n -i "yalnız kullanıcı verebilir|AI önermez|metin önermez" standards playbook claude scripts`
  → beklenen: yalnız standarda eklenen append alanı adını anlatan satırlar.
- **Kör nokta:** yalnız mesaj sınıfı ya da domain metni değişip depoda dosyası yoksa program BE-90'ı listelemez;
  std 14 §4 canlıdan okumayı ister. Metin tablosunun varlığını hiçbir araç denetlemez.
