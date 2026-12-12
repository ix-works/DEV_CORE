# Kurulu Plugin Envanteri — <PROJECT_NAME>

> **Amaç:** Aktif Claude Code plugin'lerinin ne işe yaradığı, **bizim hangi işimizde**
> kullanılacağı ve nasıl tetiklendiği. Yeni plugin kurulduğunda/kaldırıldığında bu dosya
> güncellenir. Kapsam = `governance/` (proje-geneli araç kaydı; `package-registry.md` gibi).

**Son güncelleme:** 2026-06-28 · **Kaynak marketplace:** `claude-plugins-official`

---

## 0. KURULUM — gerekli plugin'ler (clone/yeni geliştirici)

> Plugin'ler repo'da DEĞİL, makine/kullanıcı düzeyinde kuruludur → clone otomatik almaz.
> Tek komut (idempotent), `init_project.py`/`team_setup.py`/`/onboard` da çağırır:
>
> ```
> python scripts/setup_plugins.py          # eksik gerekli plugin'leri kur
> python scripts/setup_plugins.py --list   # durum
> ```
>
> **GEREKLİ (8):** `ui5` · `playwright` · `pyright-lsp` · `code-review` · `frontend-design` ·
> `claude-md-management` · `skill-creator` · `plugin-dev` — hepsi `claude-plugins-official`.
> Manuel: `claude plugin install <ad>@claude-plugins-official`. Plugin'ler **yeni oturumda** aktif.
> (Liste değişirse hem bu satırı hem `scripts/setup_plugins.py::REQUIRED`'ı güncelle.)
> ⚠ Eklenti kurmak harici PROGRAMINI kurmaz: `pyright-lsp` → `pyright-langserver` programını
> `team_setup` (`npm_clis`) kurar (DEV_CORE #462). Diğer 7 eklentinin harici program ön koşulu
> taranmadı (ÖLÇÜLMEDİ).

---

## 🔎 Yeni SAP MCP/skill ararken — İLK buraya bak

**Küratörlü katalog:** [`marianfoo/sap-ai-mcp-servers`](https://github.com/marianfoo/sap-ai-mcp-servers) — tüm SAP MCP server'ları + Claude skill'leri, resmi/topluluk ayrımlı, otomatik & güncel (günlük üretiliyor). Yeni bir araç/yetenek ihtiyacında keşif başlangıç noktası. (İncelendi 2026-06-09; Clean Core/ABAP/RAP girişleri değerlendirildi → bkz. aşağıdaki kıyas + `governance/research/`.)

---

## ⛔ ÖNCE — Plugin'ler yasakların ÜSTÜNDE değildir

Hiçbir plugin **ADR 0005 kesin yasaklarını** gevşetmez. UI5/SAP plugin'leri bazen
**CAP (Cloud Application Programming)** veya standart-obje varsayar; biz **ABAP RAP +
freestyle UI5** kullanıyoruz. CAP'e özgü öneriler (cds watch, srv/ db/ klasörü, CAP
annotation'ları) **bizde geçersiz** — ABAP RAP backend + kendi MCP/ADT akışımız esastır.
Plugin çıktısı yasakla çelişirse: DUR → kullanıcıya sun (bkz. `sap-abap-dev` skill TIER 0).

---

## 1. PROJEYE ÖZGÜ (SAP/UI5/Python) — asıl değer

### `ui5` — SAPUI5/OpenUI5 geliştirme
| | |
|---|---|
| **Sağladığı** | `ui5-mcp-server` MCP (npx `@ui5/mcp-server`) + 2 skill: `ui5-best-practices`, `ui5-best-practices-integration-cards` |
| **MCP tool'ları** | UI5 proje yaratma/doğrulama · **API reference sorgulama** (`get_api_reference`) · **UI5 linter** (`run_ui5_linter`) · tooling/versiyon bilgisi |
| **Bizde hangi iş** | Freestyle UI5 ekranları (voyage, container_report, sıradaki BOOKING UI). Control API'sini **tahmin etmeden** doğrulamak, lint ile best-practice kontrolü. ORDER'da yaşanan UI patinajını keser |
| **Ne zaman tetiklenir** | UI5/manifest/controller/view yazarken `ui5-best-practices` skill'i; API/lint gerektiğinde MCP tool |
| **Dikkat** | CAP entegrasyon bölümleri bizde geçersiz (ABAP RAP). Form kuralı (asla `SimpleForm`, hep `Form`+`ColumnLayout`) bizim `standards/03`'e uyumlu — uygula |
| **Sürüm** | ⚠ **SABİTLENMEMİŞ** (ölçüldü 2026-10-03): plugin 0.1.8'in `.mcp.json`'ı `npx -y @ui5/mcp-server` — sürümsüz; npx önbelleğinde **0.3.1** (0.3.0 `roots` yol kısıtını kaldırdı = kırıcı değişiklik sessizce devreye girdi). Sabitleme yolu **ölçülmedi**: tanım plugin önbelleğinde (`~/.claude/plugins/cache/.../ui5/<sürüm>/.mcp.json`) yaşar, plugin güncellemesi üzerine yazar; proje `.mcp.json`'ında aynı adla gölgeleme davranışı DOĞRULANMADI ⇒ politika kararı kullanıcıda (radar 2026-10-03 bulgu 5). |

### `playwright` — tarayıcı otomasyonu / e2e doğrulama

> ⭐ **Yoğun/küçük-fontlu ekranda (bizim ALV-benzeri `sap.ui.table` grid'lerimiz) görsel gerekiyorsa `--hires` / `scale:"device"` kullan** — cihaz-pikseli çözünürlük; varsayılan CSS-pikseli kalır. Maliyet ~0 (zaten kurulu parametre), kazanç yalnız **görsel-gerekli** adımlarda. Adım-5 kuralı değişmedi: görsel ŞARTSA yalnız elementi çek + JPEG. *(radar 2026-08-28 ADOPT; kaynak ikincil — playwright-mcp PR #41465 atfı, resmî release notlarında doğrudan doğrulanamadı ⇒ ilk kullanımda parametrenin varlığını teyit et.)*
| | |
|---|---|
| **Sağladığı** | İKİ kanal: (1) `playwright-cli` skill — terminal CLI (`.claude/skills/playwright-cli/`, `npm i -g @playwright/cli` + `playwright-cli install --skills`); (2) `playwright` MCP (`@playwright/mcp@latest`). |
| **Bizde hangi iş** | UI app'leri **localhost'ta** (`npm start`/`ui5 serve`) çalıştırıp gerçek tarayıcıda doğrulama: navigasyon, filtre, ALV kolonları, Excel export, **layout/hiza**. |
| **Ne zaman tetiklenir** | "UI'ı doğrula / ekran görüntüsü al / tarayıcıda bak / lokalde test" → `skill_injector` hook **token-verimli akış nudge'ı** enjekte eder (aşağıdaki sıra). |
| **Dikkat** | OData backend'e VPN gerekir; basic auth. 401/boş-liste → [[grid-ui lokal-çalıştırma]] reçetesi (lrep vs hesap-kilidi ayır). |

> #### ⚡ TOKEN-VERİMLİ AKIŞ (ZORUNLU sıra — vision-screenshot patinajını keser; ölçüldü: CLI MCP'den ~4x az token, 2026-06-13)
> 1. **ÖNCE tarayıcısız** — UI hatası / control-API / manifest için `ui5-mcp` `run_ui5_linter` · `run_manifest_validation` · `get_api_reference`. Çoğu kontrol tarayıcı gerektirmez; UI patinajının kökü "control API tahmini"dir.
> 2. **Tarayıcı gerekiyorsa `playwright-cli`** (skill) tercih — snapshot'ı **diske YAML** yazar, kısa komut gönderir (MCP tam accessibility ağacını context'e akıtır). MCP'yi yalnız kalıcı-durum/iteratif senaryolarda kullan.
> 3. **Layout'u GÖZLE değil SAYIYLA doğrula** — `snapshot --json` / `eval` ile `getBoundingClientRect` oku, **çakışma/hiza'yı KODLA** karşılaştır. "Alanlar çakışıyor mu / hizalı mı" sorusu deterministik+vision'sız çözülür (bu oturumdaki geo-satırı patinajının dersi).
> 4. **State'i `eval` ile sür** (model/handler'ı doğrudan çağır) — yavaş tıklama zincirini ve bozuk OData/401'i atlar.
> 5. **Görsel ŞARTSA** (grafik/canvas/ARIA'sız kontrol veya son göz kontrolü): yalnız **elementi** çek + **JPEG** (tam-sayfa PNG değil; ~1/5 token). MCP snapshot'a daima `target`+`depth` ver, tam-sayfa alma.
>
> Hatırlatma `scripts/hooks/skill_injector.py::_BROWSER` ile UserPromptSubmit'te otomatik enjekte edilir (SAP sinyalinden bağımsız).

### `pyright-lsp` — Python kod zekası
| | |
|---|---|
| **Sağladığı** | Pyright LSP (diagnostics/type-check). **Önkoşul:** `pyright-langserver` PATH'te — `team_setup` (`npm_clis`) yoksa `npm i -g pyright@1.1.414` kurar (pip kurulumu varsa dokunmaz); kurulu sürümü YÜKSELTMEZ → `playbook/howto-cekirdek-guncelleme.md` §5d. Eklenti açıkken program yoksa `ix_doctor` 1d2 WARN verir (DEV_CORE #462) |
| **Bizde hangi iş** | `scripts/validators/`, `mcp_servers/sap_adt/`, `populate_*.py`, `bootstrap_*.py` düzenlerken tip/hata erken yakalama |
| **Ne zaman tetiklenir** | `.py` dosyası düzenlenince otomatik diagnostics |
| **Dikkat** | Windows: konsol çıktısı ASCII-only kuralı hâlâ geçerli (bkz. `sap-abap-dev` operational-lessons) |

### `ast-grep` — yapısal (AST) kod arama/refactor
| | |
|---|---|
| **Sağladığı** | AST-tabanlı yapısal arama+rewrite, 26+ dil (Python, JS/TS). `npm i -g @ast-grep/cli` (binary: `ast-grep`/`sg`). **CLI seçildi, MCP DEĞİL** — MCP tool-şeması ~35-43× token *(2026-07 ölçümü; bugün MCP tool tanımları varsayılan ertelenir — yalnız ad + sunucu talimatı bağlama girer, resmî costs.md "Prefer CLI tools when available" hâlâ geçerli; oran yeniden ölçülmedi, radar 2026-11-19)*; CLI 0 duran-maliyet (CLI-over-MCP ilkesi, playwright-cli deseni). |
| **Bizde hangi iş** | ripgrep/Grep'in **lexical körlüğü**: "şu imzalı tüm fonksiyon/method", "hatalı-handle'sız async", "tüm `populate_*`'da şu desen", toplu refactor/rename. `scripts/`+`mcp_servers/` (Python), UI5 controller (JS) audit/refactor. ripgrep↔pyright arası eksik orta katman. |
| **Kullanım** | `ast-grep -p '<pattern>' -l <py\|js\|ts> <path>` (meta-var `$X`, `$$$`); toplu rewrite `--rewrite '<yeni>'`. Düz metin yetiyorsa **Grep kalsın**. |
| **Ne zaman tetiklenir** | `skill_injector._STRUCTURAL` → yapısal arama/refactor sinyalinde nudge (recall; kur-bırak değil). 2026-06-13 tooling-radar ADOPT. |

---

## 2. GENEL GELİŞTİRME ARAÇLARI (proje-bağımsız ama faydalı)

| Plugin | Ne işe yarar | Bizde kullanım |
|---|---|---|
| `code-review` | Çok-ajanlı PR/diff review (`/code-review`, ultra=bulut) | Commit/PR öncesi kod kalite + bug taraması |
| `frontend-design` | Generic-olmayan, kaliteli frontend üretimi | UI5 ekran görsel kalitesi/iskelet fikri |
| `claude-md-management` | CLAUDE.md denetim/iyileştirme + oturum öğrenimi | Loader dosyamızın bakımı |
| `skill-creator` | Skill yaratma/iyileştirme/eval | Yeni project-skill (örn. `sap-abap-dev`) |
| `plugin-dev` | Plugin/skill/hook/command/MCP geliştirme (7 skill) | Kendi plugin/skill'lerimizi kurarken |

---

## 3. KARAR — "Bu iş için hangi araç?"

| İş | Araç |
|---|---|
| ABAP/CDS/RAP/DDIC yaz veya değiştir | `sap-abap-dev` skill → MCP `sap-adt` / script (ADR 0005/0006/0007) |
| UI5 control API / best-practice / lint | `ui5` (skill + `ui5-mcp-server`) + `standards/03` |
| UI'ı tarayıcıda çalıştır/doğrula/ekran görüntüsü | `playwright` + `/verify` veya `/run` |
| FS/TS/KD diyagramı (akış/sequence/ER/state) | `mmdc` (Mermaid) via `scripts/doc_tools.py` |
| Eğitim slaytı (canlı-geçiş sunumu) | `marp` via `scripts/doc_tools.py marp deck.md pdf` |
| TS§4.5 / KD§6 alan tablosu | `python scripts/gen_field_table.py <cds>` (CDS'ten, OCR değil) |
| Python script düzenle | `pyright-lsp` diagnostics |
| Commit/PR kalite kontrol | `code-review` |
| CLAUDE.md/skill bakımı | `claude-md-management` / `skill-creator` / `plugin-dev` |

> Yeni plugin kurulursa: kur → bu envantere satır ekle → ilgili katmana (standards/playbook)
> kullanım notu düş → CLAUDE.md §8'de zaten bu dosyaya pointer var.

---

## 4. SETTINGS.JSON HOOK'LARI (harness otomatik-zorlama — ADR 0005/0006)

`.claude/settings.json` (paylaşılan) içinde **deterministik gate** hook'ları aktif.
Amaç: kod gate'lerini "agent elle hatırlasın" yerine harness'in otomatik zorlaması.

| Hook | Tetik | Davranış | Script |
|---|---|---|---|
| **SessionStart** | `source`'a göre İKİ DAL (2026-08-29) | **startup/resume/clear/fork + tanınmayan/eksik `source`:** ADR 0005 yasak özeti + §3 Ekran Teyidi protokolü + ADR 0018 çalışma modeli. **`source="compact"`:** Ekran Teyidi ÇIKARILIR (compact yeni oturum değildir; harness'ın *"özeti anma, kaldığın yerden devam et"* talimatıyla çelişiyordu), yerine **git'ten** türetilen durum çapası gelir (dal · son commit · `git status` özeti; **state dosyasından DEĞİL** — `active_package` bayatlar). Yasaklar/`run_review`/`adt-gateway`/BUG GATE/D29 **her iki dalda** durur. | `scripts/hooks/session_start.py` |
| **PostToolUse** (`Edit\|Write\|MultiEdit`) | governance/standards/validator/spec/`.rules.md`/`populate_*.py` düzenlemesi | `run_all_validators.py --quick` koşar; **OK → sessiz**, **FAIL → stderr özet + exit 2** (CLAUDE.md §6 STOP: önce düzelt) | `scripts/hooks/post_validate.py` |
| **UserPromptSubmit** | güçlü SAP anahtar kelimesi (CDS/RAP/DTEL/ZSDxxx/transport...) | sap-abap-dev skill rehber nudge'ı enjekte (gap-analysis #9) | `scripts/hooks/skill_injector.py` |
| **PreToolUse** (`Bash\|mcp__sap-adt__*`) | her Bash/SAP-MCP çağrısı | transport release/create + package create deseni → **exit 2 blok** (ADR 0005-C 2. katman) | `scripts/hooks/pre_tool_guard.py` |
| **PostToolUse** (`mcp__sap-adt__*` + `Bash`) + **PostToolUseFailure** (`mcp__sap-adt__*` + `Bash` + `PowerShell`; 2026-11-19 — başarısız çağrı yalnız bu olaya düşer) | SAP MCP tool / kabuk SAP aracı sonucu | hata/guardrail/aktivasyon-fail → **patinaj kesici** hatırlatma enjekte (ADR 0006/T10) | `scripts/hooks/post_tool_failure.py` |
| **PreCompact** | context compaction öncesi | SESSION_NOTES/memory flush hatırlatması (uzun oturum güvenliği) | `scripts/hooks/pre_compact.py` |

> Yeni hook eklenirse: script'i `scripts/hooks/`'a yaz → manuel stdin testi → `settings.json` `hooks` bloğuna ekle → bu tabloya satır.

---

## 5. VS CODE EKLENTİLERİ

Editör tarafı (Claude'un yanında): UI5 Language Assistant, Fiori Tools (XML/i18n),
Pylance, ESLint, GitLens, XML/YAML. Kurulum + gerekçe + ⛔ "ABAP doğrudan-edit eklentisi
kurulmaz" kuralı: [`vscode-setup.md`](vscode-setup.md). Öneri listesi: `.vscode/extensions.json`.

---

## 6. ADOPTED TOOLING — provenance kataloğu (kaynak → ne aldık → nerede)

> **Tek doğruluk kaynağı:** dışarıdan araştırıp **aldığımız/aktive ettiğimiz** (kurduğumuz VEYA deseninden kendi yazdığımız) her şey. Keşif → kıyas → adoption metodu: `governance/research/sap-ai-tooling-comparison.md` *(proje reposunda)*. Yeni araç ararken §🔎 (marianfoo katalog). **Yeni bir şey kurunca/aktive edince bu tabloya satır.**

| Öğe | Kaynak (repo/URL) | Ne aldık | Bizde nerede | Durum |
|---|---|---|---|---|
| **sap_adt MCP** | özgün (ilham: abap-adt-api ekosistemi) | ~28 ADT tool + ADR 0005/0010 server-side guardrail. 2026-07-12 ekleme (6-repo ADOPT'lari): `adt_sql_query` (WHERE'li SELECT) · `adt_dump_list` (ST22, PII-guard; 2026-10-03 araç-gürültüsü etiketi + başka-client gizleme) · `adt_dump_read` (2026-10-03, core #314: tek dump gövdesi — özet/formatted, başka client `acknowledge_risk` ister) · `adt_grep_source` · `adt_unit_run` (DEV-tier) · `adt_impact_analysis` (blast-radius) · `adt_inactive_objects` · `adt_feature_probe` · `adt_msgclass_read` · `adt_get(bdef)` · `adt_enhancements`(+`_read`/`_options`) — hepsi read-only, canlı-doğrulanmış | `mcp_servers/sap_adt/` | ✅ aktif |
| **sap-gui MCP** (kts982/mcp-sap-gui) | github.com/kts982/mcp-sap-gui **v0.5.4** (2026-11-19; `fastmcp==3.4.10` + `fastmcp-slim==3.4.10` pinli; `mcp` pinde yok, aralığı `mcp_servers/sap_adt/requirements.txt` belirler) — upstream 0.6.1 (fastmcp 4 + `mcp>=2` ister ⇒ sap_adt `mcp<2` ile ÇAKIŞIR, bekletiliyor) | **⭐ GÜNCEL 2026-11-19 (radar) — aşağıdaki eski metnin ÖNÜNDE gelir:** ① **0.5.2 → 0.5.4 yükseltildi** (güvenlik: fastmcp 3.4.7 GHSA-gpgx-58w2-xwwf kritik — istemci tarafı, düzeltme 3.4.8; mcp 1.27.1 GHSA-hvrp-rf83-w775 high, düzeltme 1.27.2; 0.5.4'ün kendi GHSA-rqrh-r823-7mqf'si yalnız `--transport http`, biz stdio). Kaynak diff 0.5.2↔0.5.4: yeni `strict.py` (hata ara katmanı), başlatma bayraklarımız (`--read-only --profile exploration --audit-log`) aynen var, yeni ağ/subprocess/telemetri importu YOK; `_effective_profile` duruyor. `pip check` temiz. ② **Scripting KALICI DEĞİL:** `sapgui/user_scripting` profil dosyasında (RZ10) YOK, yalnız RZ11 ile dinamik açılıyor ⇒ sistem yeniden başlayınca düşer; değişiklik ancak SAP'den çıkış + yeniden girişle etkili olur. 2026-08-12 "CANLI DOĞRULANDI" kaydı o günün dinamik değeriydi; 08-18 → 11-19 arası ölçümlerde kapalıydı. Kalıcılık = Basis (RZ10). `user_scripting_set_readonly=TRUE` ek bir sunucu kilididir (okuma yine çalışır). ③ Aşağıdaki "Yeni makinede pin YOK" maddesi KAPANDI (`init_project.py` `SAPGUI_PIP_PIN`). | **⭐ YÜKSELTME 2026-10-27 (0.2.2 → 0.5.2) — intake + canlı ölçüm:** kaynak diff'inde yeni ağ / subprocess / telemetri YOK; `--read-only --profile exploration --audit-log` aynı anlamda; **0.2.2'deki açık kapandı** (`sap_set_policy_profile` read-etiketliydi ve oturumdan `full` isteyip görünürlüğü genişletebiliyordu; 0.5.2 `_effective_profile` ile sunucu tabanına kilitliyor — statik okuma). Kurulum sonrası gerçek stdio `tools/list` (SAP'ye bağlanmadan): **29 tool, hepsi okuma** (0.2.2: 26); yeni: `sap_read_list` · `sap_preview` · `sap_set_confirmation_points`. ⚠ **YENİ YAZMA YÜZEYİ:** `sap_screenshot(save_path=…)` read-etiketli ve `--read-only`/exploration onu ENGELLEMEZ; kısıt yalnız `.png` uzantısı + üst dizin mevcut + dosya yoksa (üzerine yazmaz); **yol kısıtı YOK** (mutlak yol / `~` / `..` / UNC). Sunucu tarafında kapatma seçeneği yok ⇒ kural belge düzeyinde: `save_path` yalnız proje `.tmp/` ya da scratch altına verilir. `pip` dry-run önce: pin'siz kurulum `fastmcp`'yi 3.4.11'e çekiyordu (yaması incelenmemiş) ⇒ 3.4.7 pin. ⚠ Yeni makinede pin YOK (`init_project.py` ipucu sürüm vermiyor) ⇒ ayrı karar. Geri alma: `pip install mcp-sap-gui==0.2.2 fastmcp==3.4.4 fastmcp-slim==3.4.4`. 0.5.0 atlanmalı (SAP GUI 8.00 SAP Logon çökmesi 0.5.1'de düzeldi). — Klasik Dynpro/ALV screenshot+read (Playwright'in erisemedigi boslugu kapatir). `--read-only --profile exploration --audit-log`. Intake gumrugu GECTI (network/subprocess/telemetri YOK; guardrail'ler kaynakta). ⚠ shared-env pip install (pip-check temiz); ideal=izole venv. **✅ CANLI DOGRULANDI 2026-08-12** (onceki "DORMANT / Basis onkosulu bekliyor" kaydi BAYATTI): `sap_list_connections` → `sap_connect_existing` → `sap_screenshot` zinciri kosuldu, gercek PNG dondu ⇒ `sapgui/user_scripting` acik + `S_SCR` yetkisi VAR. **Gercek kisit Basis DEGIL, kendi yapilandirmamiz**: `--read-only --profile exploration` ile baslatiliyor ⇒ yalniz okuma/screenshot tool'lari gorunur, GEZINME YOK (kasitli guardrail). Profil yukseltmek (`sap_set_policy_profile`: exploration/operator/full) **davranis-yuzeyi degisikligidir** — lider-onayli PR + F2 manifest + MCP restart ister. ⚠ `sap_screenshot` **DOSYA URETMEZ**, base64 dondurur (gecici dosyayi silar) ⇒ dokuman ekran-goruntusu uretimine dogrudan beslenemez | `.mcp.json` (sap-gui) · paket **shared-env site-packages** (`pip show mcp-sap-gui` → 0.2.2; ⚠ **radar 2026-10-27: upstream 0.5.2** — "latest" ifadesi bayat; 0.4.0'dan beri `sap_screenshot(save_path=…)` PNG YAZAR ⇒ aşağıdaki "DOSYA ÜRETMEZ" kısıtı yalnız bizim 0.2.2 için geçerli; yükseltme = davranış-yüzeyi onayı). ⚠ Karantina yolu `C:\IX\_intake\kts982-mcp-sap-gui` **ARTIK YOK** — `C:\IX\_intake` dizini de yok (radar 2026-08-28 ölçümü); intake tamamlandı, satır güncellendi | ✅ **aktif (salt-okunur)** |
| **ui5** (MCP+2 skill) | UI5/mcp-server (resmi) | proje/validate, API-ref, ui5-linter, best-practice skill'leri | plugin + `standards/03` | ✅ aktif |
| **playwright** | @playwright/mcp (Microsoft) | tarayıcı e2e/doğrulama | plugin + `/verify`,`/run` | ✅ aktif |
| **pyright-lsp** | pyright | Python diagnostics | LSP | ✅ aktif |
| **released-object check** | ClementRingot deseni + **SAP/abap-atc-cr-cv-s4hc** JSON | tablo→released CDS successor (otoriter, 261 tablo) | `check_released_objects.py` + `governance/reference/released_successors.json` (**otoriter kopya CORE'dadır** — `DATA_PATH = parents[2]`; ⚠ ~~proje reposunda git-tracked İKİNCİ bir kopya var~~ — **radar 2026-10-27: ikinci kopya artık YOK** (`git ls-files` boş); core kopyası `_meta.generated` 2026-10-03, kaynak JSON 09-28'den beri değişmedi ⇒ bayat değil. ⛔ **ÖNCEKİ ÖLÇÜM ÇÜRÜK ÇIKTI:** *"koda referansı 0"* hükmü `timeout … rg … 2>/dev/null` ile ölçülmüştü; o komut **hiç koşmamış** (`rc=127` — `rg` bu kabukta shim, `timeout` exec edemiyor, `2>/dev/null` hatayı yutuyor ⇒ **sessiz sıfır**, bkz. proje kuyruğu `Q197`). `find … | xargs grep` ile yeniden ölçüldü: **18 dosya** adı anıyor; bunların hiçbiri dosyayı YÜKLEMİYOR (tek okuyucu `check_released_objects.py` → core kopyası), ama `deferred-triggers.md` proje kökünden `governance/reference/released_successors.json` yolunu yazıyor ⇒ **silme ÖNERİSİ GERİ ÇEKİLDİ**. Doğru iş: iki kopyayı senkronla ya da proje-lokal kopyanın başına *"otoriter kopya core'dadır"* notu koy) + `refresh_released_successors.py` | ✅ aktif (reviewer WARNING) — ⚠ **veri dosyası 2026-07-26'ya kadar HİÇ ÜRETİLMEMİŞTİ** (refresh script çıktı klasörünü yaratmıyordu) → validator boş harita ile sessizce PASS veriyordu. Harita artık repoda (261 tablo/258 FM/24 class/16 intf). **Veri yoksa validator hâlâ fail-open** (`return {}` → exit 0): dosyanın varlığı "gate aktif"in ön koşulu — bkz. `playbook/lessons-learned.md` PATTERN #14 |
| **abaplint** | arc-1 deseni (⚠ repo taşındı: `marianfoo/arc-1` → **`arc-mcp/arc-1`**, ölçüldü 2026-08-28) + `@abaplint/cli` | tuned ABAP lint (class_push gap) | `scripts/abaplint/abaplint.json` + `check_abaplint.py` (`ABAPLINT_PIN = '@abaplint/cli@…'` satırı) | ✅ aktif (reviewer WARNING) — pin **2.120.141** (= npm `latest`, 2026-12-10'da bump'landı: 231 dosya yan yana, bulgu satırı kümesi 36 = 36 birebir; önceki: 2.120.111, 2026-11-19'da bump'landı: 222 dosya yan yana, bulgu satırı kümesi **23 = 23 birebir**, tek FAIL paralel koşum geçicisi — tek başına OK; önceki bump 2026-10-27: 2.120.64 → 2.120.89, 195 dosya, **28 = 28 birebir**, `abaplint_failopen` 21/21; 2.120.84 BDEF parser'ı geldi ama gate `.bdef` almıyor. Önceki bump 2026-10-03: 2.120.38 → 2.120.64; öncesi 2.120.38 = 26 sürüm / 78 commit geride; ondan önce 2026-08-28'de 2.120.5 → 2.120.38). Bump'ın **etkisi ölçüldü, varsayılmadı** (2026-10-03): aynı korpus üzerinde yan-yana koşum, 160 artefakt (74 class + 86 program) + 2 kontrol → **2.120.38: 142 OK / 18 FINDING / 1 FAIL / 1 SKIPPED · 2.120.64: 143 OK / 18 FINDING / 0 FAIL / 1 SKIPPED**, bulgu dörtlüsü **23 = 23 birebir aynı**, **yeni yanlış-pozitif YOK** (tek FAIL paralel koşumda node çökmesiydi, tek başına 6/6 OK); `abaplint_failopen` **21/21** (önce+sonra). Kural seti DEĞİŞMEDİ. Ayrıntı: `governance/infra-changelog.md` 2026-10-03 + 2026-08-28 satırları. ⚠ **AÇIK KALEM (ayrı, aksiyon alınmadı):** `npx --yes @abaplint/cli@X.Y.Z` cache manifest'ine bağımlılığı **`^X.Y.Z`** (caret) diye yazıyor (ölçüldü: `_npx/*/package.json`) — kurulu ağaç varken yeniden çözülmediği için bugün pin tutuyor (2026-10-03: pinli 3 girişin 3'ünde kurulu sürüm = pin), ama cache temizlenirse davranış **ölçülmedi** ⇒ pin *tedarik-zinciri* garantisi olarak **mutlak değil** |
| **RAP BOTD test + troubleshoot** | weiserman/rap-skills | BOTD unit-test pattern + troubleshoot tablosu | `playbook/checklists/rap-troubleshoot.md` | ✅ aktif (rehber) |
| **ATC no-suppress** | matt1as/claude-abap-skills | suppress-yasak + kategori-grupla disiplini | rap-troubleshoot §3 + `feedback_atc-priority-1` | ✅ aktif |
| **CDS-perf kuralları** | secondsky/sap-skills | CompareFilter, join-on-demand, HAVING | `standards/05` §9X | ✅ aktif |
| **Mermaid CLI** (`mmdc`) | @mermaid-js/mermaid-cli | diyagram-as-code (akış/sequence/ER/state) → SVG/PNG; FS/TS/KD görseli | `scripts/doc_tools.py` + `build_kd_pdf.py` (```mermaid fence render) | ✅ aktif — **11.15.0 → 11.16.0 bump 2026-08-28**; kanonik giriş noktasından doğrulandı (`doc_tools.render_mermaid` → 6.895 B PNG). **Pin 11.17.0 (2026-10-03)**: `team_setup` `npm_clis` + `doc_tools` hata metni + `ix_doctor` kurulum ipucu aynı dizeyi taşır (`@latest` 12.0.0 major'a geçmişti). 11.16.0 ↔ 11.17.0 aynı `.mmd` için bayt-eşit PNG. ⚠ Pin yalnız **ikili YOKKEN** kurulumu belirler: `team_setup` mevcut `mmdc`'yi denetlemez/yükseltmez/düşürmez ⇒ elle 12.x kurulmuş bir makine **sessizce 12.x'te kalır** (sürüm denetimi yok) |
| **Marp CLI** (`marp`) | @marp-team/marp-cli | Markdown → eğitim slaytı (PDF/PPTX/HTML) | `scripts/doc_tools.py::marp_build` | ✅ aktif — **4.4.0 → 4.5.0 bump 2026-08-28** (kurulu 4.5.1 = npm latest, radar 2026-12-10); kanonik giriş noktasından doğrulandı (`doc_tools.marp_build` → 108.648 B HTML). ⚠ Sürüm pin'i YOK, global kuruluma bağlı |
| **alan-tablosu üreteci** | özgün | CDS(+iface+bdef+ref_docs csv) → TS§4.5/KD§6 alan tablosu (OCR DEĞİL, metadata) | `scripts/gen_field_table.py` | ✅ aktif (2026-06-14) |
| **`defer_loading` / Tool Search** | Anthropic resmî tool-yüzeyi özelliği | Deferred tool'ların yalnız ad+açıklaması context'e girer; tam şema `ToolSearch` ile ihtiyaç anında yüklenir ⇒ ~30 tool'luk `sap_adt` yüzeyimiz duran-maliyet olmaktan çıkar | `.mcp.json` / harness — kablolama bizde değil, harness tarafında | ✅ **aktif** (radar 2026-08-28'de eklendi — desen **kullanılıyordu ama provenance satırı YOKTU**, T9 açık kalemi). ⚠ Bu, `CLI-over-MCP` doktrinindeki **~35-43x** rakamının defer_loading **ÖNCESİ** ölçülmüş olabileceği anlamına gelir; bağımsız bir benchmark farkı ~2-5k token'a indiriyor. **Doktrin değişmedi — ölçüm tazelenecek.** |
| **araç keşif kataloğu** | marianfoo/sap-ai-mcp-servers | "ilk buraya bak" recall | §🔎 + skill + deferred-triggers | ✅ aktif |
| docs-MCP | marianfoo/mcp-sap-docs | doc-lookup: resmi ABAP keyword-docs offline indeksi (~6000 sayfa, FTS5-BM25; embedding VARSAYILAN KAPALI `EMBEDDING_WEIGHT=0`, açılırsa yalnız lexical adayları yeniden sıralar — radar 2026-11-19 README/HYBRID-SEARCH.md) + released-objects gömülü | — | ⏳ **ADAY (radar 2026-07-08):** pilot=hosted `mcp-abap.marianzeis.de/mcp` (D-efor); kalıcı=self-host Docker (dış-sunucuya obje-adı sızıntısı notu); ⛔ ~~hafif alternatif: naveenkumar sap-help-crawl~~ — **KANITSIZ REFERANS (2026-08-28 ölçümü):** GitHub repo/kod aramasında **bulunamadı**; `sap-help-crawl` kod-aramasında dönen **tek sonuç bu katalog dosyasının kendisi** ⇒ dış dünyada karşılığı yok. Ya hiç var olmadı ya private/silinmiş. Ayrım kesinleştirilemedi (arama API'si private/silinmiş repo görmez). **Bu satıra dayanarak iş planlama** |
| sapcli | jfilak/sapcli | RAP BOTD test-runner (`aunit --output junit4`) | — | ⏳ deferred (test gelince) |
| ai-skills-library | SAP (resmi) | ~~sap-fiori-guidelines (tek skill)~~ — **radar 2026-11-19:** 17 SKILL.md; `plugins/clean-core-skills` (7: data · extensibility · extensibility-atc-assessment · general · integration · operations · processes) + `plugins/aicore-skills` (6) + fiori | — | ⚪ izle |
| **MCP runtime-teşhis paketi** | yzonur/sap-adt-mcp (kanıtlı endpoint) + marcellourbani/abap-adt-api (harita) | 5 read-only tool adayı: `adt_list/get_dump` (ST22, chapter-extraction) · `adt_unit_run` (abapunit/testruns → bug-gate kanıtı) · `adt_list/compare_versions` (aktif↔inaktif/rev diff → ADR 0016 MCP-native) · `adt_sql_query` (SELECT-only guard + ADR 0011 PII geçidi) · `adt_grep_source` (paket/TR-scope) | hedef: `mcp_servers/sap_adt/tools/query.py` | ⏳ **ADAY (radar 2026-07-08; ADT-INFRA HIGH → onaylı pencere)** |
| yazma audit-JSONL + tier-readOnly | yzonur/sap-adt-mcp "Safe by Default" | her push/activate/delete lokal JSONL izi + QA/PRD tier'da readOnly-default | hedef: `mcp_servers/sap_adt/guardrails.py` | ⏳ ADAY (radar 2026-07-08) |
| ATC scope genişletme | yzonur worklist-flow | `adt_atc_check`'e `scope=package\|transport` (atc/worklists+runs) | hedef: `tools/query.py` | ⏳ ADAY (radar 2026-07-08) |
| **U1 JIT-recall enjeksiyonu** | mcp-sap-docs (FTS5+BM25 fikri) + claude-mem index-deseni (**`thedotmack/claude-mem`** — ölçüldü 2026-08-28: canlı, son push 08-26, 92k★) + resmî hooks additionalContext | UserPromptSubmit'te `.tmp/recall-index.json`'a karşı skorlama → eşik üstü top-K ders-İNDEKS-SATIRI `additionalContext` olarak enjekte edilir (tam metin değil) | `scripts/hooks/recall_inject.py` + `settings.template.json` UserPromptSubmit | ✅ **AKTİF** (radar 2026-08-28'de canlı ölçüldü — önceki `⏳ ADAY` etiketi **BAYATTI**). ⚠ **Mekanizma kaynaktan FARKLI:** FTS5/BM25 **DEĞİL** (dosyada 0 eşleşme) — **ağırlıklı token-kesişimi** (`ESIK=5`, başlık-token'ı 3 puan ⇒ tek eşleşme yetmez; `<40` karakterlik prompt'ta sıfır çıktı; LLM yok; fail-open). Türkçe-BM25 zayıflığı bu tasarımla **konu dışı kaldı**. ⚠ `settings.json`'da **TEK kayıt** olmalı — 2026-08-11'e kadar çift kayıtlıydı (token israfı) |
| plan-artifact + Workflow-pilot + ui-smoke teknikleri + ders-hijyeni | radar 2026-08-01 Bulgu-Log satırı | 4 küçük ADOPT-aday (detay Log'da) | operating-model / ui-smoke / memory-şablonu | ⏳ ADAY (2026-08-01) |
| adt_get satır-aralığı | vscode_abap_remote_fs | offset/limit paramı — büyük objede token ekonomisi (kısmi-EDIT alınmadı: ADR 0016 drift-guard'ı deler) | hedef: `tools/atom.py` | ⏳ ADAY (radar 2026-07-08) |
| released_successors kapsam | ClementRingot/ROSA (fikir; server ATLA) | TYPE_SECTION'a DDLS/DTEL/BDEF + `--full-state` release-durum haritası | `refresh_released_successors.py` | ⏳ ADAY (radar 2026-07-08; D-efor) |
| npx sürüm-pin + credential-scan | **secondsky/sap-skills** → `plugins/sap-dependency-security` (⚠ ayrı repo DEĞİL — monorepo alt-klasörü; `secondsky/sap-dependency-security` **404**, doğrulandı 2026-07-26) | pin'siz `npx/uvx @latest` MCP koşumuna RED/uyarı + config credential-literal taraması | hedef: `pre_tool_guard` | ⏳ ADAY (radar 2026-07-08) |
| RAP/ATC mikro-eklemeler | weiserman/rap-skills + matt1as | (a) dynamic feature-control satırı+handler pattern (standards/05+adt-rap) · (b) 3 adlı-dump satırı (CX_RAP_BO_UNKNOWN vb. → rap-troubleshoot §1) · (c) ROLLBACK ENTITIES teardown + test-adlandırma (§2) · (d) ATC fix-disposition triage: auto-apply/ask-before/manual-only + re-run/rollback (§3) | standards/05 · playbook/adt-rap · checklists/rap-troubleshoot | ⏳ ADAY (radar 2026-07-08; S-efor) |
| **SAP RESMÎ ADT MCP server** | `SAPSE.adt-vscode` (VS Code Marketplace) | **⭐ ŞERH 2026-10-27 — VSIX 1.2.0 STATİK ölçüm (eklenti KURULMADI, kod ÇALIŞTIRILMADI):** `com.sap*` jar'larının `plugin.xml`'inde **≥50 `<mcpTool>` kaydı**: ReadFile · EditFile · ResolveFileUris · AffListFiles · DocumentSymbols · ObjectSearch · **Activation** · **Check** · AbapUnitRun · ATC Run/GetResult/**ApplyAiFix**/**ExemptionRequest** · `abap_transport-create`/`-get` · GenerateTransportDiff · Creatable*/GenerateObjects · FetchServices · **RunObjectAction** (SRVB) · Feed* ⇒ aşağıdaki *"generic source-read ve activate tool'u YOK"* hükmü **1.2.0 için ÇÜRÜDÜ**. Sunucu: `adt.mcpServer.enabled` (varsayılan kapalı) → `http://localhost:2236/mcp` + bearer token; `accessRestrictionsEnabled=true` ama **paket kısıtı yalnız obje yaratma/değiştirmeye** uygulanır — transport create, ATC muafiyeti, servis aksiyonu kapsanmaz. ⇒ Claude Code'a doğrudan bağlanırsa bizim sunucu-tarafı guardrail'lerimiz (Z/Y öneki, transport release yok, ADR 0005) **devre dışı kalır**. **ÖLÇÜLEMEDİ:** çalışma zamanı `tools/list` (kurulum + SAP destination + sunucu açma = makine/kimlik değişikliği). Hüküm: göç hâlâ erken, ama gerekçe artık *işlevsel boşluk* değil *guardrail/yönetişim*. — VS Code ADT eklentisi içinde resmi MCP — **doğrulandı 2026-08-28:** eklenti **GA** (Q2 2026 duyurusu; sürüm **1.1.2**, 2026-08-18) ve **on-prem S/4HANA 2025'i RFC ile DESTEKLİYOR** (bizim `s4_private`/2025 profilimiz kapsamda). ⭐ **AMA tool-yüzeyi ayrı bir sorudur:** ölçülen native MCP tool listesi `abap_generators-*` · `abap_transport-get/create` · `abap_business_services-*` · `abap_creation-create_object` — yani **kod-üretim + transport + servis-keşfi** odaklı; **generic source-read ve activate tool'u YOK**. Bağımsız teyit: `arc-mcp/arc1-adt-abap-mcp-ext` projesi tam da bu boşluğu kapatmak için var (*"contributes extra read-only ABAP repository tools"*) ve *"on its own, only exposes SAP's own MCP tools"* diyor. ⚠ SAP resmî blog sayfaları WebFetch'te **403** verdi ⇒ tool listesi **ikincil kaynaklı**, birincil dokümanla çapraz-doğrulanamadı | — | ⚠ **radar 2026-10-27:** eklenti **1.2.0** (2026-10-16) manifestinde `adt.mcpServer.enableEditFileToolForABAPObjects` + `accessRestrictions` (destination/paket) var ⇒ aşağıdaki *"source-read YOK"* hükmü **bayat olabilir**; çalışma zamanı tool listesi ÖLÇÜLEMEDİ (bağlı bir VS Code'da `tools/list` gerekir). ⚪ **İZLE (çeyreklik):** *"source-read YOK"* şerhi **çürütülmedi, GÜÇLENDİ** ⇒ ~30 tool'luk guardrail'li kendi server'ımızın yerini **bugünkü tool-yüzeyiyle alamaz**; göç analizi hâlâ **erken** |
| ADT debugger sınıfı | yzonur debug.js (11 tool, 3-fazlı readOnly-gating) + abap-adt-api debugger* | harici breakpoint/listen/stack/variables — bug-expert'i dönüştürür; stateful listener karmaşık | — | ⚪ İZLE (fizibilite spike'ı ayrı iş; faz-1=salt-oku) |
| sc4sap görüntü-spec pipeline | babamba2/superclaude-for-sap v1.1.0 (2026-11-24; sürüm şeması 0.6.x → 1.x — radar 2026-12-10) | selection-screen/ALV/process-flow metadata→mockup görüntüsü xlsx-spec'e gömme (gap-analizinin atladığı tek madde) | — | ⚪ İZLE (docs/FS-TS işi tetikli EVAL) |
| ui5lint FE-gate | **secondsky/sap-skills** → `plugins/sapui5-linter` (⚠ ayrı repo DEĞİL — monorepo alt-klasörü; `secondsky/sapui5-linter` **404**, doğrulandı 2026-07-26) | resmi `@ui5/linter` FE reviewer zincirine WARNING-validator (abaplint'in FE simetriği) | — | ⚪ İZLE (deneme adayı) |
| refactor-guardrail seti | matt1as clean-abap/refactor | davranış-koruma listesi (exception/SELECT-sırası/auth/COMMIT-sınırı/imza) + diff-first + tek-obje | — | ⚪ İZLE (ilk büyük refactor tetiği → playbook/howto-refactor-abap.md) |

---

## 7. İZLENEN DIŞ KAYNAKLAR — radar 2026-10-03 yeni keşif

> **Ne:** Kataloğumuzda (§6) **henüz olmayan**, 2026-10-03 radar turunda GitHub aramasıyla bulunan
> repolar. Hiçbiri **kurulmadı/aktive edilmedi** ⇒ §6 provenance'a girmez; alınırsa oraya taşınır.
> Değerler `gh api` ile 2026-10-03'te ölçüldü (★ ve son push zamanla değişir). Yalnız ADOPT/pilot/İZLE
> olanlar listelendi; ATLA gerekçeleri tur raporunda. ⚠ Bu turun en değerli SAP repolarından ikisi
> §🔎 marianfoo kataloğunda **yoktu** ⇒ keşifte katalog + doğrudan GitHub araması birlikte kullanılır.

> **Radar 2026-10-27 (referans-repo ek turu):** mevcut 27 satır `gh api` ile yeniden ölçüldü — arşivlenen/taşınan YOK,
> statü değişikliği yok (★/son push sütunları aşağıda hâlâ 10-03 değeri; güncel değerler ve ayrıntı `tooling-radar.md`
> Bulgu Log "2026-10-27 (ek)" satırında). Tablonun SONUNA 8 yeni keşif eklendi (değerler 2026-10-27 ölçümü).

| owner/repo | alan | bizim için ne var | son push | ★ | statü |
|---|---|---|---|---|---|
| williansaez/abap-adt-mcp | SAP ADT MCP | SQL satır reflow (255 kr sınırı), audit JSONL, `deniedTables`, hata nesnesi `kind/hint/nextTools`, `destructiveHint`, FIELD-NOTES | 2026-09-30 | 11 | **DESEN-ADOPT** (araç DEĞİL: transport yaratır, standart obje koruması yok) |
| shrek-abaper/sap-watt (eski adı sap-engineering-skill; radar 2026-12-10: CLI/MCP ürününe dönüştü, transport yazma yüzeyi var) | SAP skill | 9 boyutlu ABAP review, golden-set eval'li TR gate, `REF_ABAP_SECURITY.md` | 2026-09-28 | 41 | **DESEN-ADOPT** (BE güvenlik checklist'i) |
| zernie/vigiles | CC harness testi | skill tetiklenme recall/precision (`measureTriggerRate`), guard felaket bataryası + yazım varyantı üreteci | 2026-10-01 | 15 | **ADOPT-ADAY (pilot)** |
| kts982/sap-odata-explorer | SAP OData | salt-okur V2/V4 CLI + skill, `--json`, Fiori-readiness lint | 2026-10-01 | 7 | **ADAY (pilot; imzasız binary ⇒ intake gümrüğü)** |
| UI5/plugins-coding-agents | UI5 resmî | kurulu `ui5` plugin'inin kaynağı; `ui5-modernization` (linter kör noktaları, table row-mode) | 2026-09-29 | 38 | İZLE (+ §1 `ui5` satırının kaynağı) |
| nerdocs/pydifact | EDI | UNA/release-char destekli EDIFACT ayrıştırıcı — kendi ayrıştırıcıya bağımsız kontrol grubu | 2026-09-29 | 190 | İZLE → pilot |
| PietroMezzaroba/sap-cpi-iflow | CPI | mapping kuyruk/bağlam modeli ("one queue per parent"), ≥2 ebeveynli test payload kuralı | 2026-09-12 | 1 | İZLE (referans) |
| logalitech/logali-mcp-integration-suite | CPI MCP | tamamen salt-okur paket/iFlow/MPL | 2026-08-15 | 0 | İZLE (tenant API erişimi ön koşul) |
| vadimklimov/cpi-mcp-server | CPI MCP | design-time listeleme/arama | 2026-06-30 | 26 | İZLE |
| karthickshiva-png/sap-cpi-mcp-server | CPI MCP | Integration Suite yerel MCP Server artefaktı | 2026-09-11 | 5 | İZLE |
| SAP-samples/integration-mcp-gateway | CPI resmî | MCP Gateway tutorial | 2026-09-27 | 1 | İZLE |
| infinri/Writ | CC governance | onay bütünlüğü ADR'si (onay token'ı yalnız kullanıcı mesajından + "istendi mi" transkript teyidi) | 2026-09-30 | 206 | İZLE (desen; ADR 0019 şartları geçerli) |
| tznthou/ccRecall | CC recall | trigram tokenizer (Türkçe ek A/B fikri) | 2026-09-22 | 1 | İZLE |
| othmarodev/claude-lessons | CC ders yakalama | Stop-hook "rework" sinyali → inbox | 2026-06-21 | 1 | İZLE |
| tillmeier/claude-code-guardrails | CC hook | brifi görmeyen reviewer, oturum başı HEAD tabanı | 2026-09-16 | 45 | İZLE |
| mattschaller/agent-context-lint | CC lint | talimat dosyalarında ölü yol/komut | 2026-08-30 | 1 | İZLE |
| gastownhall/beads | iş takibi | bağımlılık grafı + supersedes/duplicates | 2026-10-02 | 27594 | İZLE |
| yurukusa/cc-safe-setup | CC hook | güvenlik hook'ları + sessiz hata yüzeyleme | 2026-09-25 | 7 | İZLE |
| vercel-labs/agent-browser | tarayıcı | `snapshot --delta`, kalıcı ref, `--if-changed` | 2026-10-01 | 43460 | İZLE (iki araçla token ölçüm turu) |
| ChromeDevTools/chrome-devtools-mcp | tarayıcı | perf izi, Lighthouse, CSS teşhisi | 2026-10-02 | 52889 | İZLE (tetik: perf/CSS sorunu) |
| ui5-community/wdi5 | UI5 test | WebdriverIO + UI5 | 2026-09-11 | 120 | İZLE |
| kennyhml/tree-sitter-abap (+ tree-sitter-acds) | arama | ABAP/CDS tree-sitter grammar (WIP) | 2026-09-24 | 16 | İZLE (ast-grep'e yüklenebilirlik ölçülmedi) |
| DataZooDE/erpl-adt | SAP CLI | tek binary ADT CLI | 2026-09-29 | 21 | İZLE |
| silvius1996/claude-sap-kit | SAP skill | rapor SUBMIT → ALV JSON, NAST PDF önizleme | 2026-09-29 | 17 | İZLE (desen) |
| Gixsy95/abap_wiki | SAP bilgi | `[VERIFIED: path:N-M]` atıf biçimi + adversarial judge | 2026-09-21 | 48 | İZLE |
| Freight-Art/abapsmith | SAP MCP | debugger, "nothing ran ≠ pass" | 2026-09-24 | 6 | İZLE (debugger 2. kaynak) |
| oisee/vibing-steampunk | SAP MCP | DAP debugger (`vsp dap`), read sha256/if-none-match | 2026-10-02 | — | İZLE (debugger) |
| GGGODLIN/gggodlin-cc-harness | CC governance | `compact-guard` (PreCompact kanıt süzme → `SessionStart(source=compact)` geri enjeksiyon; bizim `pre_compact` yalnız nudge) · `gate-authoring` skill'i (threat model) · detect-only ledger deseni (dış LLM yargıcı kısmı ALINMAZ) | 2026-10-19 | 73 | **ÖLÇÜLDÜ 2026-10-27 → BENİMSEME:** 119 compact / 27 oturum (39 transkript) kontrol gruplu tarandı — compact sonrası kullanıcı serzenişi **0/92 mesaj**, karar ihlali bulunmadı; tek sinyal sınırda anlamlı küçük yeniden-okuma fazlası (`Read` tekrarı %7,1 ↔ kontrol %2,4, Fisher p=0,034; ~100 compact'ta 3-4 ek okuma = maliyet, hata değil) ⇒ ADR 0019 şart 1 SAĞLANMADI. Ayrıca desen tool_result'ı almıyor (bizim risk ölçüm detayında) ve desenleri İngilizce/Çince. Mevcut `session_start` `source=compact` dalı geri enjeksiyonu zaten yapıyor. Dar seçenek (açık onay ister): içerik-siz PostCompact gözlem kaydı |
| globalmpc/nomore | CC ders yakalama | transcript'ten tekrar eden talimat madenciliği, CLAUDE.md kural önerisi (yerel; `--apply` ayrı) | 2026-10-27 | 59 | **PİLOT 2026-10-27 → ATLA:** kod temiz (ağ/LLM/telemetri yok, MIT, SHA `32ce6e7`); izole `CLAUDE_CONFIG_DIR` ile rapor kipinde koşuldu: 39 öneri → **yeni kural 0**, bizde zaten var 9 grup (3 davranış), gürültü 28 ("devam et" vb. onay/durum). Türkçe kusurları: olumsuzluk ve soru süzgeci yok, `İ/ı` büyük-küçük harf dönüşümü yerel-bağımsız (token kaybı), kök indirgeme yok, 120 karakter üstü kural adayı olmuyor. Kural karşılaştırması (satır benzerliği) uzun-metin kurallarımızda 5/5 yanlış-pozitif |
| truongfelix/workflow | CC oturum devri | devir notunu git/GitHub/CI gerçeğiyle karşılaştırır ("devir iddiadır, script gerçektir") | 2026-10-14 | 66 | DESEN-ADOPT (düşük öncelik; `session_start` çapa↔gerçek satırı fikri) |
| marianfoo/abap-mcp-server | SAP doc-MCP | `mcp-sap-docs`'un ABAP'a daraltılmış türevi (5 tool; hosted endpoint'e sorgu gider) | 2026-10-23 | 97 | İZLE (docs-MCP kararıyla birlikte) |
| Coaspe/sap-abap-mcp | SAP ADT MCP | çok-objeli yazma yarıda kalırsa saved/uncertain/unattempted raporu · "sıfır test tamamlanma kanıtı değildir" | 2026-10-21 | 7 | İZLE (yalnız desen; transport release + paket yaratma yüzeyi ADR 0005-C ile çakışır ⇒ araç ATLA) |
| mathewzile/abapfmt | ABAP/CDS formatter | yalnız biçim değiştirir, sonucu token token doğrular, abap-cleaner profili okur | 2026-10-27 | 2 | İZLE (olgunlaşma + CDS doğruluğu ölçülmeden yok) |
| falkolab/context-guard | CC hook | bağlam eşiklerinde checkpoint, compact/resume sonrası geri enjeksiyon | 2026-10-14 | 1 | ATLA (2026-10-27, gggodlin ölçümüyle birlikte: kayıp sınırlı; PreCompact stdout'un özetleyiciye ulaştığı bu sürümde ölçülmedi) |
| AlexRyzhikov/sap-se63-translation-mcp | SAP çeviri | SE63 `LXE_*` API'si Z sınıflarla JSON'a açılır | 2026-10-14 | 6 | **İNCELENDİ 2026-10-27 → DESENİNİ AL** (aynen kurma): Node istemci → HTTPS Basic auth → SICF `/sap/bc/zmcp_transl` → 4 Z sınıf (`ZCL_MCP_TRANSL_API/_HTTP/_SAPSCRIPT`, `ZCX_MCP_TRANSL`). Çeviri YAZAR (`write_texts`, varsayılan `dry_run=true`). DB'ye direkt yazma YOK — yazma `LXE_OBJ_TEXT_PAIR_WRITE` · `LXE_OBJ_CREATE_TRANSPORT_ENTRY` · `TRINT_APPEND_COMM` · `SAVE_TEXT`/`SAVE_FORM` ile (bir S/4 private DEV'de canlı: LXE FM'leri `notReleased` ⇒ `standards/10` ADIM 4, üstünde BAPI yok). Engeller: **Z/Y ön-ek korkuluğu YOK** (standart objeye çeviri yazabilir — ADR 0005-A riski) · yetki yalnız `S_TCODE=SE63` · abapGit XML'leri `LANGU=E` (master-dil kuralı) · ICF + Basic auth = ADT'den ayrı ikinci kimlik yolu · ikili transport dosyaları incelenemez · 6★/8 commit tek yazar. Uyarlama: Z/Y denetimi + kendi yetki kontrolü + master-dil açıklamaları + `dry_run` zorlaması; metin onayı kullanıcıda |

> **Template (T12):** Bu katalog + adoption metodolojisi **genericize edilip template repo'ya** taşınmalı (gelecek projeler küratörlü araç setini + "kıyasla, var/yok değil" yöntemini miras alsın). *(EMEKLİ — canlı-çekirdek mimarisinde [ADR 0020] port süreci YOK: katalog zaten core'da yaşar; genericize'ı pre-commit gate korur.)*
