#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_fixture_tests.py — bozuk-girdi (negatif-test) korpuslarinin TEK giris noktasi.

BOLUM 1 — validator bad/good fixture ciftleri (G1/T3.6).
BOLUM 2 — pre_tool_guard PAYLOAD korpusu (2026-08-01 bug-avi AV-16/17/18/18b/21;
          detay + mutasyon-testi: tests/run_guard_fixture_tests.py).
BOLUM 4 — KIP KOSABILIRLIGI (2026-08-29, kayit Q210): her kipli kosucunun ILK mutasyon
          kipi COKMEDEN kosuyor mu. KAPSAM DAR ve BILINCLIDIR (kosucu basina 1 kip,
          olcut yalniz "kostu mu") — gerekce + olculen maliyet `kip_kosabilirligi()`
          fonksiyonunun ustundeki blokta.
OZEL    — kendi kosucusunu tasiyan fixture'lar (tier_fail_closed, changelog_gate)
          ayni tabloya raporlanir.
Hepsi CI'da bu tek komutla kosar (core-ci.yml "Validator fixture testleri").

Her validator icin tests/fixtures/<validator>/{bad,good}/ altinda gercekci bir mini
"proje koku" bulunur (SOURCE_CODES/... veya docs/...). Bu dizin CLAUDE_PROJECT_DIR
olarak validator subprocess'ine verilir; validator boylece kendi normal (argumansiz,
repo-geneli tarama) modunda calisir:

  - bad/  -> validator FAIL vermeli (exit != 0)
  - good/ -> validator PASS vermeli (exit == 0)

Herhangi bir cift beklenenin tersini verirse (ya da fixture eksikse) NIHAI exit 1.

OZEL_TESTLER (2026-08-01, bug-avi): bazi infra kusurlari "bad/good proje dizini" seklinde
ifade EDILEMEZ (ornegin tier cozumleme = kod-yolu; changelog gate = gercek git reposu).
Bunlar `tests/fixtures/<ad>/run.py` olarak yasar, kendi P/N senaryolarini icinde tasir ve
exit 0/1 doner. Burada ayni tabloya raporlanirlar (tek kosucu = CI'da tek adim).

Kullanim:
    python tests/run_fixture_tests.py                         # TAM suite (CI + lider)
    python tests/run_fixture_tests.py --degisen <dosya> ...    # ISE-OZEL secim (infra-expert)
    python tests/run_fixture_tests.py --degisen <dosya> --listele   # kuru kosum (ne kosardim)
    python tests/run_fixture_tests.py --parca 2/4 [--parca-rapor <json>]   # CI PARCASI (Q354)
    python tests/run_fixture_tests.py --parca 2/4 --listele          # parcanin birim listesi
    python tests/run_fixture_tests.py --parca-birlestir 4 <dizin>    # CI toplayici: TAMLIK
Cikis: 0 -- hepsi beklendigi gibi, 1 -- en az bir sapma.

`--parca i/N` (Q354, 2026-09-26): evren KAYITTAN turetilir (VALIDATORS + OZEL_TESTLER +
REGRESYON + guard + harita-tamlik + kipli kosucular), sure agirligiyla deterministik
bolunur; parca TAM SUIT DEGILDIR. Tamligi `--parca-birlestir` olcer: parcalarin KOSTUGU
birimlerin birlesimi evrenle BIREBIR (eksik yok, cift yok) degilse FAIL. Sozlesme:
asagidaki PARCALAMA blogu.

`--degisen` FAIL-CLOSED'dir: verilen dosyalardan BIRI bile haritada yoksa TAM suite
kosar (gorunur satirla). Sozlesme + gerekce: asagidaki HARITA blogu.
"""
from __future__ import annotations

import os
import re
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

HERE = Path(__file__).resolve().parent
FIXTURES = HERE / "fixtures"
VALIDATORS_DIR = HERE.parent / "scripts" / "validators"

# G1/T3.6 ilk-10: hepsi CLAUDE_PROJECT_DIR + argumansiz repo-geneli tarama modunu
# destekler (proje_root()/source_dir() -> env). ATLANDI: check_rap_byassoc_keys_only
# (bolum-1 bad/good kalibi ARGUMANSIZ kosar; bu gate ADVISORY'dir -> default exit 0, `bad`
# dizini FAIL uretemez. 2026-08-20'den beri fixture'LANABILIR: opt-in `--bulguda-exit1`
# bayragi eklendi ve korpus `O:byassoc_advisory` olarak bolum-1 DISINDA kosuyor -- bayragi
# gecirebilmek icin kendi run.py'si var. Eski not "SOFT, fixture'la FAIL uretilemez"
# diyordu; artik uretilebilir, yalniz bolum-1 kalibina girmiyor) ve check_console_utf8
# (CORE = Path(__file__).resolve().parents[2] hard-code -- kendi scripts/ agacini tarar,
# CLAUDE_PROJECT_DIR/cwd'den BAGIMSIZ -- fixture ile izole edilemez).
VALIDATORS = [
    "check_bdef_backtick",
    "check_cds_srvd_comment_syntax",
    "check_list_view_grid",
    "check_ui5_freestyle_traps",
    "check_filter_search_pattern",
    "check_decimal_write_to",
    "check_method_param_type_c",
    "check_no_rap_commit",
    "check_amdp_comment_apostrophe",
    "check_dtel_creation_labels",
    "check_kd_no_raw_mermaid",
]

# Kendi kosucusunu tasiyan fixture'lar: tests/fixtures/<ad>/run.py (exit 0 = tum senaryolar OK).
# Her biri kendi icinde HEM bozuk->BLOK HEM temiz->SERBEST senaryolarini kosar.
OZEL_TESTLER = [
    ("tier_fail_closed", "ADR 0010 tier: fail-closed + tam-anahtar (KAYIT-1)"),
    ("changelog_gate", "pre-commit 4. kontrol: infra-changelog gate (KAYIT-2)"),
    ("instruction_budget", "C-BUD-01: talimat-butcesi warn-first (soyma+tekrar, 7 vektor)"),
    ("sir_gate", "pre-commit 5. kontrol: sir-dosyasi (canli ihlalle bulundu)"),
    ("reviewer_tip_kapsam", "ADR 0006 pre-flight: push-tipi <-> reviewer haritasi senkronu"),
    ("conn_cift_anahtar", "ADR 0010: cift-anahtarli .conn_adt (guard <-> baglanti ayrismasi)"),
    ("adtget_yokluk_kaniti", "BULUNAMADI != YOK: adt_get DDIC dalinda hata <-> yokluk"),
    ("aktivasyon_sahte_ok", "HTTP hatasi da KANIT DEGIL: aktivasyon sahte-OK'i"),
    ("mcp_sahte_sonuc_uclusu", "MCP atom: sahte exists:false / sahte activated / sahte ok:false uclusu"),
    ("aktivasyon_govde_hukmu", "Q187/Q188/Q231: aktivasyon hukmu TEK KAYNAK (uc degerli govde hukmu + "
                               "ayirt edici worklist sondasi + FUGR FF toplu istek; 19 mutasyon)"),
    ("ix_doctor_kablolama", "ix_doctor kablolama: korunan tool kumesi pre_tool_guard'in "
                            "AST'inden TURETILIR (elle kopya = ikinci gercek, bayatlar); "
                            "turetme kirilirsa PASS DEGIL 'OLCULEMEDI'"),
    ("cds_qty_in_expression", "C-CDS-QTYEXPR-01: miktar/tutar alani `coalesce()`a HAM "
                              "giremez; korpusla olculmus PRECISION (263 .cds: genis varyant "
                              "49 bulgu + dogru-emsal FP'si -> dar varyant 11 bulgu, 0 FP)"),
    ("worktree_yasam_dongusu",
     "worktree yasam dongusu: kanonik kok (D24) + gun-sonu denetimi (ICERIK karsilastirmasi; "
     "`git cherry` yalniz ek sinyal, `--is-ancestor` DEGIL — Issue #280) + silme sirasi "
     "junction-ONCE + ReadOnly oznitelikli agac silme (Issue #284) + statusline budamasi "
     "+ hook yol oneki + Q334 provizyon urunleri denetim 3. adimda haric (gercek is hala yakalanir) "
     "+ Q349 --wt-ac tabani tam ref (45 vektor + 29 mutasyon)"),
    ("worktree_blocklist", "kimlik blocklist'i worktree'de de bulunmali (commit-blogu)"),
    ("negatif_test_harness", "hook parse-fail gorunurlugu: exit 0 KORUNUR + stderr'de not (bozuk girdi ARTIK ayirt edilebilir)"),
    ("tembel_desen", "sizinti deseni TEMBEL kurulur: hiz kazanci korumayi OLU'ye cevirmiyor"),
    ("infra_write_guard", "infra yuzeyine ANA-OTURUM yazimi BLOK; infra-expert MUAF (kimlik olculdu)"),
    ("abaplint_failopen", "check_abaplint: OLCEMEDIM != TEMIZ (ozet satiri zorunlu kanit, 9 senaryo)"),
    ("prior_art_kb01", "KB-01 ONCE-ARA tur-ici: brifingde adi gecen script'in recetesi SPAWN aninda yuzeye cikar (metin-izi DEGIL arama)"),
    ("worktype_alt_tur", "worktype hatirlaticisi ALT-TURE bakar: artefaktin kendi bildirimi (`define abstract entity`) -> AYRI recete bolumu; belirsizse SUSAR"),
    ("session_start_compact_dali",
     "session_start `source` dali: compact YENI OTURUM DEGIL -> oturum-basi TALEBI "
     "dusurulur (harness celiskisi) + git'ten DETERMINISTIK durum capasi (state "
     "dosyasindan DEGIL: `active_package` bayatlar). Fail-safe yon = bugunku davranis"),
    ("run_battery",
     "batarya kosucusu (tests/run_battery.py): kip KESFI uc katmanli (BEYAN>AST>DOKUMAN; "
     "DOKUMAN SART -- uc kosucu kiplerini yalniz docstring'de beyan eder) + sonuc "
     "SINIFLAMASI (KACTI / OLCULEMEDI / KURULAMADI / KIP-RED / COKTU AYRI etiketler; "
     "'mutasyon exit!=0 vermeli' naif kurali canli korpusta 33 kipin 15'inde SAHTE-FAIL "
     "uretirdi -- olculdu)"),
    ("run_all_ozet_kipi",
     "Q203: run_all_validators --ozet (pre-commit kipi) rc=0 govdesini gizler ama FAIL "
     "detayini / OLCULEMEDI-KAPSAM SIFIR satirlarini (stdout+stderr) / exit kodunu YUTMAZ; "
     "bayraksiz kip BAYT-ES format pin'i; sablon gercek sh+git ile kosulur"),
    # ⚠ 2026-08-01: `adtget_yokluk_kaniti` bir ara bu listede IKI KEZ yaziliydi (PR birlesme
    # artigi) -> ayni fixture iki kez kosuyor ve TOPLAM sayiyi sisiriyordu. "N/N PASS"
    # sayisina guvenmenin bedeli: sayaci degil SATIRLARI oku.
    # ⛔ 2026-08-10: yukaridaki not GECMIS ZAMANLA yazilmisti ama MUKERRER SATIR DURUYORDU
    # (dersin kendi fix'i eksik kalmis; yorum "duzelttik" demiyor, "olmustu" diyor ve
    # okuyan onu duzelmis saniyor). Satir bugun SILINDI. Artik bir korpus vektoru bunu
    # bekliyor: tests/fixtures/sessiz_olumsuzlama_2026_08_10 E1 -> mukerrer kayit = FAIL.
    ("dogrulama_kosamadi", "DOGRULAMA KOSAMADI != DOGRULANDI (5 kayit, tek kok)"),
    ("aktivasyon_baseline_tazeligi",
     "Q271: readback baseline'i UPLOAD aninda yazilir (`ok` degil — aktivasyonu patlayan "
     "push SAP'deki kaynagi DEGISTIRIR) + baseline KAYNAK/ZAMAN/KAPSAM tasir; belirsiz ya "
     "da baska-binding baseline KIRMIZI iddia ETMEZ (ucuncu deger + `content_probe`). "
     "KONTROL GRUBU omurga: gercek uyusmazlik HALA blocker (V4a/V4b/V5f)"),
    ("yazma_hukmu_durustlugu",
     "Q278+Q273 (+Q292/Q293 kardesler: create_rap_service publish, adt_struct_create post-check): MCP yazma araclarinin hukmu SAP'nin hukmunden ayrismaz — publish basarisi "
     "HTTP kodundan degil govdedeki SEVERITY'den (ERROR->ok:false, hukumsuz->ok:false+None); "
     "post_check WARNING/olculemeyen kapi push `ok`unu DUSURMEZ ama gorunur kalir. KONTROL "
     "omurga: SEVERITY=OK hala ok:true (P2) · BLOCKER/taninmayan verdict hala ok:false (R3/R4)"),
    ("publish_hub_kaydi",
     "#455 1. faz: yayin sonrasi Gateway hub kaydi (TADIR IWSG/IWOM + E071) salt okur olculur — "
     "`$TMP`/istekte degil -> uyari (`hub_kaydi_notice`, CLI [UYARI]; `ok` DUSMEZ), bulunamadi -> "
     "olculemedi (tasinabilir SAYILMAZ). TEK KAYNAK `create_rap_service.hub_kaydi_olc`, atom sarmalar. "
     "KONTROL omurga: saglikli servis + OA2S `$TMP` -> uyari YOK (H2/A2/C2) · sorgu ucu yoksa yayin ok degismez (A4) · "
     "namespace'li dogru kayit + Z artigi (zincirsiz) -> uyari DEGIL, IWOM adi turetilemez -> olculemedi (H8b; PR #464 bug kapisi) · "
     "B121: IWSG/IWOM adi /IWFND/I_MED_SRH -> I_MED_SRG zincirinden OKUNUR (Z1-Z9, C4), zincir okunamaz/bossa eski yol (Z7 KONTROL), IS_ACTIVE A/I (I duser, bos SIKI, hepsi I ise hepsi), eksik model -> olculemedi, surum SERVICE_VERSION kolonundan "
     "(36 vektor + 27 mutasyon, CORE-07 beklenen kume)"),
    ("d7_drift_imzasi",
     "Q212: AYNI olguyu (settings.json/hook_shim template-drift'i) olcen IKI kapi IKI "
     "AYRI tanim kullaniyordu -- `session_start` DAVRANISSAL imza, `ix_doctor` HAM sha "
     "=> her ix_doctor kosumunda sahte WARN (uyari korlugu). Korpus tek cevabi degil "
     "IKI KAPININ ANLASMASINI olcer; cift yonlu: davranis TASIMAYAN fark sessiz, "
     "davranis TASIYAN fark HALA WARN (asiri-gevseme capasi). Q245②: ucuncu cift "
     "`scripts/git-hooks/pre-commit` (G-blogu) — cift listesi + onarim metni TEK KAYNAK, "
     "satir sonu farki ES, fail-open sapma SAPMIS, YOK'ta dogru onarim yolu"),
    ("bos_seans_markeri",
     "Q253: cozulemeyen oturum kimligi BOS DIZE olarak dedup anahtarina yazilirsa "
     "kapi SESSIZCE ve KALICI OLARAK oluyor (`\"\" == \"\"` daima True). Sinif "
     "envanteri 3 okuyucu (itg_backstop/sap_worktype_hint/intake_triage) + beyaz "
     "listede 1 yazar (session_start); ic kontrol grubu post_validate gun-damgasi"),
    # 2026-08-28 fail-open/sahte-yesil turu (bug-avi B3-01 · B2-13 · E-05):
    ("sap_gate_skip_sozlesmesi",
     "B3-01: SAP-bagimli BLOCKER ailesi baglanti YOKken PASS DEGIL SKIP uretir "
     "(IX-GATE-STATUS URETICI ucu; tuketici run_review 2026-08-29'da hazirdi ama "
     "bu aile ona hic baglanmamisti) + POZITIF KONTROL: baglanti varken gate HALA "
     "olcuyor ('hepsini SKIP yap' gevsetmesi --mutasyon-hepsi-skip ile civilendi) + "
     "B2-13 `--strict` beyan/mekanik durustlugu"),
    ("mcp_import_denetimi",
     "Q335 (Issue #274): mcp 2.x SHIM'i (`mcp.server.fastmcp` import aninda ModuleNotFoundError) "
     "— requirements `<2` + team_setup smoke FAIL/exit1/TAMAM-yok + ix_doctor K5 import satiri "
     "(.conn_adt'den bagimsiz) + SON anlamli satir; denetim ortami == .mcp.json ortami "
     "(kullanici PYTHONPATH'i EZILIR; sablon init_project MCP_JSON); sahte mcp + GERCEK zincir"),
    ("ix_doctor_repo_mode",
     "Q336 (Issue #275) ⚠GEVSETME siniri: repo_mode local|none'da K3 ruleset+CI SKIP; "
     "anahtar yok/full/taninmayan deger BUGUNKU ile BAYT-ES; 3c sizinti LITE'ta da kosar"),
    # Yeni-proje akisi paket-1 (#320, 2026-10-03) koşuculari 2026-12-05'e dek KAYITSIZDI (K7 turu
    # envanteri: 205 run.py / 202 kayit) ⇒ CI tabani hic kosmuyordu, bolum 4 yalniz ilk kipi.
    ("bootstrap_modul_klasoru",
     "F1: modul klasoru yoksa GECERLI_MODULLER'de yaratilir, liste disi ad RED, VAR olan klasor "
     "listeden bagimsiz kabul; kaynak koku yoksa hicbir sey yaratilmaz (gercek main(), kum agac)"),
    ("guard_check_adlari",
     "F2: ruleset required_status_checks adlari `<cagiran> / <job>` bicimi workflow'lardan TURETILIR; "
     "PROJECT_BOOTSTRAP STEP 6 esligi; okunamayan/yorumlu job satiri None (sessiz yanlis ad yok)"),
    ("ix_doctor_memory_git",
     "F4: K7a2 memory git+remote GOZLEMI (WARN, FAIL yok — ADR 0019); CLAUDE_CONFIG_DIR kuma "
     "yonlenir, gercek ~/.claude okunmaz"),
    ("ix_doctor_ps_politika",
     "Q339 (Issue #278): K1 1e PowerShell yurutme politikasi KAYIT DEFTERINDEN (alt surec YOK — "
     "surec kapsamli Bypass yanlis PASS verir) × npm .ps1 shim'i → WARN; okunamazsa OLCULEMEDI"),
    ("ix_doctor_surum_yorumlayici",
     "Q365①: K1 1f Claude Code surumu ↔ OLCULMUS taban (bilinen/bozuk dizgi → sahte FAIL yok, "
     "taninmayan = OLCULEMEDI) + 1g hook yorumlayicisi settings'teki komutun PATH COZUMUYLE "
     "(sys.executable DEGIL) `-c` probu — Store yonlendiricisi/PATH'te yok/eski surum → WARN"),
    ("kanca_kablolama",
     "Q406/Q408 IP-2 K1 matrisi (M1 eski settings · M2 proje eki/ters yon · M3 recall YOK/bozuk/bayat/sessiz · "
     "M5 yorumlayici/cekirdekte-yok/cokme/sessiz fail-open): ix_doctor 4h ad duzeyi FAIL+onarim · 4i tum "
     "kancalara GERCEK shim smoke · 4j recall icerik sondasi + team_setup --tazele-settings EZMEZ (fark/yedek/"
     "dogrulama/geri yukleme) + parity_probe kanca_sablondan_eksik"),
    ("team_setup_gitignore_blok",
     "Q365④: .gitignore YONETILEN BLOK dosyanin BASINDA, proje satirlari bayt-es ve SONRA "
     "(son eslesen kazanir ⇒ projenin gizledigi yol ACILMAZ; gercek check-ignore, global config "
     "yalitilmis), BOM/CRLF korunur, idempotent, bozuk isarette yazmaz, KAPSAM satiri her "
     "kosumda, yeni gizlenen/acilan izlenmeyen dosya GORUNUR; sablon tek kaynak init_project.GITIGNORE"),
    ("session_start_origin_geriligi",
     "Q337 (Issue #276): core gerilik sayisi onbellekten degil HER cagrida yerel rev-list; "
     "pull sonrasi olmayan gerilik bildirilmez; fetch throttle (saatte 1) KORUNDU; "
     "Q349 `origin/main` ADLI tag sayimi golgelemez (S9)"),
    ("gecici_temizlik",
     ".tmp temizlik araci: listele silmez + plan; --sil yalniz argv[1] + kanonik argv0 + ask "
     "kurali + plan<=120 dk + yeniden dogrulama; KORU/capa/yeni/bicim-disi korunur; junction/"
     "symlink HEDEFI silinmez (nobetci); KORU taramasi SINIFLAMA'yi bayatlatmaz"),
    ("cekirdek_yenilikler",
     "cekirdek ref arasi yenilik ozeti: YENILIKLER.md ust duzey ATX girdileri (coklu kume, kod citi, "
     "BOM/CRLF, bicim disi gorunur) + komut/skill/ajan diff (ortak ata, yeniden adlandirma kapali) + "
     "sure siniri; session_start gerilik satirinin altina ozet, hata fail-open (SystemExit dahil)"),
    ("team_setup_hook_kablolama",
     "E-05: overlay ONAY kapisi (normal T2.5 fark-onayi) git-hook kablolamasini DURDURMAMALI "
     "— eskiden erken `return 1` yuzunden yeni klonda `core.hooksPath` set edilmiyor "
     "ve pre-commit gate'leri SESSIZCE kurulmamis kaliyordu (kod != kablolama)"),
    ("veri_yetki_guardlari", "ADR 0011 PII normalizasyonu + guard'siz mutasyon tool'u (K-1/2/3)"),
    # 2026-08-01 kuyruk-turu (scripts/ + run_review):
    ("reviewer_skip_sozlesmesi", "run_review SKIP sozlesmesi: cokme + sahte-PASS (S1+S2)"),
    # 2026-09-25 (Issue #285): 'validator YOK' teshisi uzun-yol olasiligini anar, HUKUM AYNI.
    ("reviewer_uzun_yol_ipucu",
     "run_review 'bulunamadi' mesaji: Windows'ta >259 karakterlik aranan yolda uzun-yol ipucu "
     "(+ uzun-yol onekli varlik sondasi); kisa yol/POSIX'te gurultu YOK; verdict+exit "
     "uzun/kisa yolda AYNI (7 vektor + 3 mutasyon)"),
    ("core_index_kapsam", "CORE-INDEX governance duz dosyalari GORUYOR mu (S3)"),
    ("core_index_siralama",
     "Q214: CORE-INDEX SIRASI platformdan bagimsiz mi — anahtarsiz sorted(Path) "
     "Windows'ta casefold, Linux'ta degil ⇒ Windows'ta uretilen indeks Linux CI'da "
     "'BAYAT' cikiyordu (C-IDX-01 bayatlik degil URETICININ PLATFORMUNU olcuyordu)"),
    ("paket_indeks_siralama",
     "Q248: package-registry SIRASI platformdan bagimsiz mi — `collect_packages` IKI yerde "
     "anahtarsiz `sorted(Path)` yapiyordu (Q214'un kardesi, ayni anahtar ilkesi `p.name`). "
     "⚠ Tek-segmentli adlarda kusur yalniz Windows'ta GORUNUR; mutasyonun iki platformda da "
     "olmesini V4 (sahte Windows-flavour koku) saglar"),
    ("proje_slug_tek_kaynak", "Claude Code proje-slug'i: tek sozlesme, tek kaynak (S4)"),
    ("git_sorgu_sessiz_bos", "deploy_ui --all-changed: git arizasi != 'degisiklik yok' (S5)"),
    ("ui_dogrulama_satir_sonu_kacis",
     "Q281+Q285: deploy_ui --verify-only kacisli \\r\\n yanlis STALE ([OK~] ayri kova, JS kodu/"
     ".js modulu/deploy kipi KATI) + verify_ui_static_assets taban=dist, .properties \\uXXXX "
     "cozulmus kaynak kiyasi (webapp'te build edilmemis degisiklik HALA FAIL)"),
    ("fetch_ui_source",
     "Issue #304: BSP kaynagini geri kurma (-dbg kurali, metin LF/ikili ham, kaynak haritasi "
     "sondasi) + karsilastirma (YALNIZ olculmus build donusumleri) + --eslik (preload + tam liste; "
     "sahte ui5 CLI alt sureci)"),
    # 2026-11-15 Issue #440: BSP adi ad_politikasi'ndan (Z/Y + kayitli /NS/, kucuk harf) + canli ICF
    # yolu tek yardimcidan (bsp_icf_yolu); 4 tuketici ayni cozum. PR #445 3. kapi: ad GERCEK YAML
    # ayristiriciyla (node `yaml` / PyYAML yedegi) fiori'nin okudugu deploy-to-abap gorevinden.
    ("bsp_adi_namespace",
     "Issue #440: bsp_name musteri_adi_mi (Z/Y/kayitli NS; kayitsiz NS RED) + bsp_icf_yolu "
     "(Z aynen /sap/bc/ui5_ui5/sap/, /NS/APP -> /sap/bc/ui5_ui5/<ns>/<app>/, bicimsiz ad fail-closed) "
     "+ iki URL kurucusu + 4 tuketici kablolamasi (verify/fetch/_pbe_ui) + ad YALNIZ "
     "deploy-to-abap gorevinin configuration.app.name'i (gercek ayristirici, metadata dususu YOK, "
     "yinelenen anahtar RED) + 74 kapi vakasi (G00-G74) node-yaml ve PyYAML ekseninde ayri "
     "(eksen yoksa OLCULEMEDI) + ayristiricisiz ortamda '' + [UYARI] (PR #445 3. kapi); 14 mutasyon"),
    ("conn_yazici_encoding", ".conn_adt YAZICI tarafi acik encoding tasir (S6)"),
    # 2026-08-01 kuyruk-turu (validator ailesi, V1-V6):
    ("cds_curr_satir_yorumu", "CURR/QUAN: satir-sonu // yorumu alani/degeri gizliyordu (V1)"),
    ("cds_curr_kaynak_tipi",
     "CURR/QUAN kaynak-tipi: 'define root view entity' alt-diziye takilmiyordu -> rc=0 SESSIZ (V2)"),
    ("populate_tables_unit_kind",
     "B-13: CSV 'type' kolonu ABAP tipi saniliyordu -> CURR dali ULASILAMAZ olu koddu"),
    ("cds_curr_referans_tipi",
     "Issue #399: C-TBL-CUR referans alani - sozluk disi CUKY DTEL (konwa/Z) ve baska tabloya "
     "qualified basvuru 'tabloda yok' BLOCKER aliyordu; alan-yok BLOCKER korunur"),
    ("cds_paket_kapsami",
     "CDS kapilari TEK PAKETE kilitliydi: namespace prefix'i paketten turetilir + "
     "spec yol-kesfi iki seviye/ref_docs (whitelist dalina giren klasik CDS'lerin bir kismi "
     "yapisal FAIL veriyordu, RAP view/abstract entity muaf)"),
    ("msgtext_uzunluk_guard",
     "T100-TEXT CHAR 73: uzunluk guard'i YOKTU -> SESSIZ KIRPMA (fail-closed, karakter!=bayt)"),
    ("msag_mesaj_silme",
     "MSAG tek tek mesaj silme (--delete): tam PUT gövdeden çıkarılanı SİLMEZ -> deletedmessages + korumalar (boş msgno 000'ı siler) + önce/sonra kapısı + tırnak kaçışı"),
    ("populate_ddic_fail_closed",
     "#41 Y-1 SINIF TARAMASI (kardes ureticiler) + table_exists 500->CREATE: bos girdi "
     "GECERLI degere donusuyordu (domains/dtel/tables) ve 'bakamadim' == 'yok' sayiliyordu. "
     "FP capalari CANLI korpustan: acik decimals=0 53/55 · bos fixed_values 41/55 · "
     "bos table description 175/359 -> UCU DE KABUL"),
    ("ddic_aktivasyon_notu",
     "populate_* AKTIVE ETMIYOR ama sessizce exit 0: kapanis notu + uretici<->tuketici tip sozlesmesi"),
    ("cikti_iddiasi_durustlugu",
     "arac ciktisi kodunun YAPTIGINDAN FAZLASINI iddia etmez (pretty_printer 'applied to' + sync_pull alt-include)"),
    # Q352 (2026-09-26): PULL-BEFORE-EDIT kapsami — damga DOSYA anahtarli, sinif alt-include'lari
    # kendi ucundan, tipi adindan kesin olmayan dosyada `--type auto` (canli ADT aramasi).
    ("pbe_kapsam",
     "pull_before_edit + sap_sync_pull: damga ADA degil DOSYAYA (ana sinif .ccimp'i, CDS ayni "
     "adli BDEF'i taze saymaz) + alt-include/include/FM/yapi/Z tablo kapsamda + auto 0/>1 aday DUR"),
    ("pbe_ui",
     "Q352-B: PULL-BEFORE-EDIT UI eklentisi (webapp/**, deploy exclude muafiyeti, fail-closed desen) + "
     "fetch_ui_source --damgala/--offline (damga yalniz taze+temiz; GERCEK kapi alt sureci + GERCEK store)"),
    ("pbe_msag_textpool",
     "Q352-C: PBE eklentisi msag CSV + textpool: salt-okur pull birlestirme (sira/tirnak/BOM/satir sonu KORUNUR, "
     "yalniz-yerel dokunulmaz) + damga YALNIZ tam karsilastirmada (paket/ortak-anahtar/calisma!=active -> OLCULEMEDI) "
     "+ gercek kapi uctan uca"),
    ("pbe_worktree_damga",
     "#435: worktree cwd'sinden env bos kosan cekicinin damgasi kapiya ULASIR (git'ten ana agac + "
     "dosyanin agaci store'u; baska seansin store'u korunur) — 3 cekici + GERCEK kapi alt sureci"),
    ("cds_curr_eksik_annotation",
     "DERINLIK: EKSIK @Semantics hic aranmiyordu (rc=0 bilgi tasimiyordu) + yesilin PAYDASI + WARNING siddeti"
     " + Q234/Q237: cok-satirli ifade ve `union` 2.+ dali YANLIS POZITIF uretiyordu"),
    ("transport_sifir_kaniti",
     "adt_transport_list 'count:0' KANIT DEGIL: uc-degerli zero_verified + curutulmus docstring kalkti"),
    ("precommit_junction_failclosed",
     "proje pre-commit sablonu: core/ cozulemezse SESSIZCE atlamaz, BLOKLAR (fail-open kapandi)"),
    ("precommit_coreleak_failclosed",
     "Q199(1): core-sizinti kapisinin KENDI olcumu cokerse 'temiz' sayilmaz — "
     "'eslesme yok' != 'komut coktu' (uctan uca: eski desende sizintili commit GECIYORDU)"),
    ("precommit_kopya_surum_esligi",
     "Q245: SABLON sertlesti != KOPYA sertlesti — dogum yuzeyi (init_project uretimi "
     "sablonla bayt-es) + iki sertlestirmenin BIRLESIK sokumu (canli kopyalarda yasayan "
     "surum) fail-open verir; kardes iki korpus bu birlesimi olcmez"),
    ("guard_f1_taban_failclosed",
     "Q199(2): CI `behavior-surface` F1 — erisilemez `github.event.before` (force-push) "
     "'dokunus yok' SAYILMAZ; taban `$AFTER^`e duser ve GORUNUR ::notice:: ile bildirilir, "
     "hicbiri yoksa fail-closed (gercek bare origin + `clone --no-local`)"),
    ("suite_ortam_hijyeni",
     "suit kendi urettigi .conn_adt kalintisini temizler; kullanicininkine DOKUNMAZ (idempotans)"),
    ("sablon_zorunlu_maddeler",
     "sablon kusuru = her yeni paket/brif miras alir: .rules.md.tmpl DTEL/Domain oneki + brifing ENGELLENIRSEN ekseni"),
    ("manifest_secici_onay",
     "behavior_manifest I-1 cerrahi onay (--only) + I-2 worktree/CRLF sahte pozitifi (pozitif kontrollu)"),
    ("gevsetme_pozitif_kontrol",
     "PARTI-3 iki gevsetme: itg_signoff BICIM toleransi + worktree dislama — her biri POZITIF KONTROLLU"),
    ("byassoc_advisory",
     "K5: advisory gate sozlesmesi (default exit 0 KORUNUR) + opt-in `--bulguda-exit1` + "
     "`--strict` kazara-terfi yasagi + coverage `B bloklayici · A advisory` ozeti"),
    # 2026-08-20 PARTI-4 (K3): yabanci-proje on-taramasi JSON'u REGEX ile okuyordu ->
    # kacisli hook komutu raporda KESIK (guvenlik korlugu; arac bir ONAY kararini besler).
    ("yabanci_proje_json_kacisi",
     "foreign_project_audit: JSON kacisi komutu KESIYORDU; parse-fail SESSIZ degil GORUNUR"),
    # 2026-08-20 PARTI-4 (K1): 12 validator (6'si HARD) 0 dosya tarayip "temiz" diyordu —
    # "ihlal yok" ile "bakacak dosya yok" ayirt edilemiyordu. Ortak payda sozlesmesi.
    # ⛔ X1/M3 SILINEMEZ: bu bir gate sertlestirmesi DEGIL (0 dosya FAIL uretmez).
    ("validator_kapsam_paydasi",
     "validator ailesi: taranan DOSYA SAYISI (payda) gorunur; 0 dosya SESSIZ gecmez, FAIL de degil"),
    # 2026-09-04 (Q232+Q250+Q254): AYNI SINIFIN uc vakasi — bir kapi hicbir sey
    # olcmediginde "temiz" diye raporluyordu. Fix yeni mekanizma ICAT ETMEDI: mevcut
    # iki ev sozlesmesini (kapsam_eki payda · _gate_status measured) kablolar, batarya
    # icin ucuncu isaret (ATLA) ekler. ⛔ X1/X2 SILINEMEZ: X1 "ATLA cikis kodunu
    # degistirmez", X2 "kapsam_eki(0) hala FAIL degil" sinirlarini civiler — ikisi de
    # bu turun BILINCLI olarak yapmadigi seyi korur.
    ("olcum_yoklugu_sozlesmesi",
     "olcum yoklugu != ihlal yoklugu: check_ui_odata_refs (0 dosya) · run_battery "
     "--precommit (izlenmeyen dosya) · check_hook_injected_paths (payda 0)"),
    # 2026-09-13 (Q284): ayni aracin BIR KAT ASAGISI — dosya VAR ama binding GORULMUYOR
    # (tek tirnakli XML path + degiskendeki entity yolu) -> yine "TEMIZ" diyordu.
    # ⛔ V3/V5 SILINEMEZ: degisken yolu UYARI (KIRMIZI degil) ve JSON-model literalleri
    # KIRMIZI URETMEZ — ikisi de olculmus FP sinirlaridir (korpus: 67 JSON yolu, 2/16 baska servis).
    ("ui_odata_refs_kapsami",
     "check_ui_odata_refs: tek/cift tirnak sinifi + degisken yolu + bos eksen 'TEMIZ' degil OLCULMEDI"),
    # 2026-08-20 PARTI-4 (K2): C-ENC-01 gate'inin kokU `parents[2]`e civiliydi ->
    # sentetik agaca yoneltilemiyordu, yani YAKALAMA GUCU hic olculmemisti.
    ("console_utf8_kok_izolasyonu",
     "check_console_utf8: kok enjekte edilebilir (--kok/IX_CORE_ROOT); VARSAYILAN core kalir"),
    # 2026-08-20 PARTI-4 (K4): conn fixture'i KUM DISINA yaziyordu — kalinti degil
    # VERI KAYBI (78 B gercek .conn_adt -> 522 B sentetik TEST_USER ile EZILDI; repro).
    ("conn_kum_sizintisi",
     "conn fixture izolasyonu: yazmadan ONCE hedef kumda mi + suit EZILMEYI bildirir (2 katman)"),
    # 2026-08-20 PARTI-4 (K6): _ACTIVATION_URI_SEG + profil fail-closed'in tek kaniti
    # CANLI kosumdu -> CI'da hic olculmuyordu. Ikisi de saf mantik: offline olculur.
    ("mcp_profil_aktivasyon_offline",
     "SAP'siz: _activation_uri sozlesmesi + profil fail-closed cebiri + register KABLOLAMASI"),
    # 2026-08-20 PARTI-4 (K7): ui-smoke CI'da HIC kosmuyordu -> lockout-safe on-dogrulama
    # (401'de DUR) hic olculmuyordu. Sahte http.server + PATH'e konan sahte `npx` izi.
    ("ui_smoke_sapsiz",
     "run_ui_smoke: 401->DUR + playwright KOSMAZ (iz dosyasiyla olculur); TAM 1 istek"),
    # 2026-08-20 PARTI-4 (K8-1/2): Bash duzenlemesi nudge'i tetiklemiyordu (arac degisti,
    # tetik degismedi) + C-HOOK-01 stderr nudge'larini GORMUYORDU (kapsam 4->8 yol, kirik 0).
    ("hook_bash_ve_stderr_kapsami",
     "post_validate Bash tetigi (matcher META-INFRA: RAPORLANDI) + C-HOOK-01 stderr kapsami"),
    ("paket_uzanti_kapsami", "paket naming + paket-siniri: .bdef/.srvd allow-list'te YOKTU (V2)"),
    ("itg_alan_dolulugu", "ITG S2: bos sablon + [x] BLOCKER gate'ini geciyordu (V3)"),
    ("gitignore_tam_satir", "core-sizinti kilidi: yorumlu/negatif satir 'kilit var' saniliyordu (V4)"),
    ("init_project_iskelet",
     "jeneratorden cikan iskelet KAPIDAN geciyor mu: (1) `governance/infra-findings.md` "
     "tohumu -- post_validate o yolu enjekte eder, yoksa ilk commit C-HOOK-01 ile FAIL "
     "(olculdu: 1/8 -> 0/8 kirik) (2) `conn/` TOPYEKUN kilit + acik negasyon (dar kilitte "
     "`.gmail_app_password`/`mail_list.txt` IZLENIYORDU). Iki degismez -> IKI mutasyon"),
    ("proje_koku_varyantlari", "__file__-koku: glob/joinpath/str-concat/transitive kaciyordu (V5)"),
    ("ui5_t1_tirnak_sinifi", "UI5 T1: template-literal `_X` tirnak sinifindan kaciyordu (V6)"),
    # 2026-08-01 amend-FP (kullanici-onayli GEVSETME — kiyas birimi commit -> dal):
    ("changelog_amend", "INFRA-CHANGELOG gate: amend/cok-commit dalinda FP; taze dalda birebir-eski; "
                        "Q349 `origin/main` ADLI tag tabani kaydirip sessiz GECIS uretmez (T1)"),
    # 2026-08-09 DDIC okuma-yolu (table/structure `/source/main` VAR; diger uc tipte YOK):
    ("ddic_okuma_yolu", "adt_get + sap_sync_pull: DDIC tipi basina dogru uc (XML vs DDL)"),
    # 2026-08-09 lock yaniti: NoModification -> acik hata; BOS/eksik/taninmayan -> AYNEN eski:
    ("lock_modification_support", "lock MODIFICATION_SUPPORT: 423'un sinyali (fail-safe)"),
    # 2026-08-10 arac-kusurlari turu (7 kusur, 2 kok):
    ("sessiz_olumsuzlama_2026_08_10",
     "aracin false/0'i gormedigi katman icin 'hayir' DEGIL (transport/lock/deploy_ui)"),
    ("class_include_push",
     "sinif alt-include'u (ccau/ccimp): POST != PUT ve 201 != 'yazildi'"),
    # 2026-09-03 transport turu (Q219+Q207+Q220+Q215 — dordu tek kok):
    ("transport_gorev_istek_cevrimi",
     "gorev(S)->istek(K) cevrimi UC yazma yolunda da: LOCK-CORRNR otoritedir"),
    # 2026-08-10 ui-smoke proje-koku (arac + gate ayni sinifin iki yuzu):
    ("conn_adt_proje_koku",
     ".conn_adt PROJE kokundedir: run_ui_smoke kok cozumlemesi + CORE-01 dedektoru"),
    # 2026-08-12 talimat-bakim turu (K2): C-MEM-01 olcum modeli + SKIP gorunurlugu:
    ("memory_yukleme_butcesi",
     "C-MEM-01: butce HAM bayti degil YUKLENEN govdeyi olcer (+ KOSMADI != TEMIZ)"),
    # 2026-08-13 guard CI cift-tetik: dalsiz `push:` + `pull_request` AYNI SHA'yi iki kez
    # dogruluyordu (PR basina 3 job israf). Fixture sablonun DOSYASINI okur (kablolama).
    ("workflow_tetik_dupe",
     "guard tetigi: dalsiz push + pull_request = ayni SHA iki kosuda (sablon capasi)"),
    # 2026-08-13 overlay ezme-kapisinin KIYAS TABANI: kopya-simdi <-> en son URETILEN
    # (manifest `uretilen_hash`). Eski taban "bugun uretilecek" idi -> core her degistiginde
    # elle-duzeltme yokken de kapi kapaniyordu (kurt masali). Iki mutasyon modu tasir:
    #   --mutasyon (taban SHA) -> P vektorleri duser · --mutasyon-gevsek -> N capalari duser.
    ("overlay_kiyas_tabani",
     "claude_overlay T2.5: 'core degisti' ile 'kopya elle duzeltildi' ayrisir"),
    # 2026-08-13 ikinci yari: kiyas tabani "fark yok" diyebildigi ICIN senkron artik
    # kullanici komutuna bagli degil -- session_start her acilista otomatik tazeler,
    # fark DOLU iken dokunmaz ve her iki dal da GORUNUR satir basar (sessiz tazeleme yok).
    #   --mutasyon (taban SHA, oto_tazele yok) -> P duser · --mutasyon-gevsek -> N capalari duser.
    ("overlay_oto_tazeleme",
     "overlay bayatligi komutsuz kapanir; elle duzeltme varken DOKUNMAZ"),
    # 2026-08-27 (Q30): ELLE yolun (`materyalize`) YIKIM PENCERESI. `rmtree` icerigi silip
    # dizini silerken WinError 5 aldi -> `.claude/agents` BOS kaldi (7/7 ajan tanimi gitti,
    # dizin gitignored oldugu icin `git status` sustu). Iki degismez AYRI olculur:
    #   --mutasyon (taban SHA) -> P+D duser · --mutasyon-gevsek -> yalniz D duser.
    ("overlay_materyalize_atomik",
     "materyalize: yikim yok (dizin BOSALMAZ) + eksik/bozuk uretim BASARILI sayilmaz"),
    # 2026-09-12 (Q286): harness JUNCTION'daki talimati dis import sayip YUKLEMIYORDU (08-20'den
    # beri core/rules yuklenmedi). rules ZORUNLU kopya + CLAUDE.core.md kopyasi + YUKLEME satiri
    # (ON KOSUL / ONCEKI OTURUM / BU OTURUMUN ACILISI) + ⚠GEVSETME behavior_manifest muafiyeti.
    #   8 mutasyon kipi (docstring); eski kod: --agac <git archive 8e8feef>.
    ("core_fiziksel_kopya",
     "rules+CLAUDE.core.md fiziksel kopya, yukleme satiri olculur, K1 muafiyeti yalniz el degmemis kopya"),
    # 2026-08-13 B0 is-ozel secim modu: `--degisen` haritasinin KENDI korpusu
    # (secim MANTIGI olculur — suite gercekten kosulmaz; kuru-kosum `--listele`).
    ("b0_secim",
     "--degisen: dogru alt-kume, birlesim, bilinmeyen->TAM (fail-closed), harita-tamlik"),
    # 2026-08-14: patinaj-kesici hook'un BASH yuzeyi. Hook mcp__sap-adt__.* matcher'ina
    # bagliydi; 12 push denemesi Bash'ten kostu ve hook HIC atesle(n)medi. Iki degismez:
    # ATESLEME (SAP komutu + hata imzasi) ve SESSIZLIK (diger her sey).
    # 2026-11-19: ayni hook PostToolUseFailure olayina da bagli (exit!=0 Bash/PowerShell + hata
    # donen MCP araci o olaya gider; payload'da tool_response YOK, metin `error`da).
    ("post_tool_failure_bash",
     "Bash yuzeyi: iki kapi (komut imzasi + hata imzasi); FP capalari + MCP dali regresyonu; "
     "PostToolUseFailure olayi (error alani, hookEventName, sablon kablosu K1)"),
    # 2026-08-17: FS dokuman-standardi UCLUSU (validator + post_validate doc-fs dali +
    # denklik araci). Iki yon ayni korpusta: YAKALAMA (analiz-gunlugu izi) ve SESSIZLIK
    # (belgenin kendi kimlik satiri / mesru hata kodu / katman-2 dosyasi). FP capalari
    # olculmus bir vakadan gelir: gate ilk halinde 21 dokumanin 16'sini kirli gosteriyordu.
    ("fs_docstd",
     "DOC-FS-05/06a/07 uclusu: yakalama + FP capalari + hook kablolamasi + komsu dal regresyonu"),
    # 2026-08-18: paylasilan ABAP uretecinin imzasi <-> kilavuzu. Iki yon ayni korpusta:
    # YAKALAMA (EKSIK/HAYALET/OLCULEMEDI) ve SESSIZLIK (blok DISI API token'lari, markdown
    # bicim varyantlari, farkli imza sekilleri). "Bakamadim" ile "temiz" AYRI exit'e duser.
    ("fm_imza_doc_sync",
     "CLC-SCR7: FM imzasi <-> kilavuz senkronu; 3 durum ayrimi + FP capalari + "
     "`fm_doc_sync_sources` beyani (bos env / yalniz ayrac env / cift kayit-id; CORE-07 beklenen-kume) (20 vektor, 11 mutasyon)"),
    # 2026-12-19: ekran ureteci cekirdek kurulum paketi + deploy_common_package --kaynak.
    ("screen_gen_kurulum",
     "ekran ureteci cekirdek kurulum paketi: dry-run iki kaynak (proje dali eski ciktiyla BIREBIR) + "
     "sahte istemciyle kurulum sirasi/EKSIK ADIM (metin havuzu, RFC) + KAHIN yapi DDL + imza/metin/"
     "sizinti/donor degismezleri + FM aktivasyon hukmu kutuphaneden + DUR (FM var / dil) + "
     "--dogrula salt-okur + plan==yazim + belgelerde tek kurulum komutu + on-varlik DUR + uzerine-yaz FG/TT dokunmaz (36 vektor, 29 mutasyon)"),
    # 2026-10-18: proje-lokal naming kapisi core'a tasindi; gomulu harita yerine sablon okunur.
    ("rules_naming_standard",
     "C-RULES-NAME-01: paket .rules.md naming tablosu <-> sablon (tek kaynak); bootstrap "
     "ciktisi + eski sablon ciktisi + ALT KUME/PKG_NOZ FP capalari + KAPSAM SIFIR + tip "
     "anahtari bicimden bagimsiz + OLCULMEDI beyani + kok yok exit 2 + iki seviye paket "
     "kesfi + kardes rules_present + rules.md-siz paket dizini; CORE-07 beklenen-kume (20 vektor, 12 mutasyon)"),
    # 2026-08-19 ADT teshis gorunurlugu (iki kalem, tek tema: SAP'nin SEBEBI cagirana ulasmali)
    ("retry_500_govde",
     "retry adapter'i SAP'nin 500 GOVDESINI yutuyordu (429/502/503/504 tekrar KORUNDU)"),
    # 2026-11-08 (#411): CSRF reddi TEK yuklemde (dil/başlık) + create_table retry'da TAZE token
    ("csrf_tanima_ortak",
     "_csrf_reddi_mi: 403 + ('CSRF' gövde | x-csrf-token: Required) dort cagiranda; "
     "CSRF disi 403 retry ETMEZ; create_table tekrar istegi taze token tasir; 5 kip ilanli"),
    ("sorgu_basarisizligi_gorunur",
     "adt_sql_query/adt_table_read: alt katman None -> ok:false (ok:true + 0 satir = sahte yesil)"),
    # 2026-10-03: ADT freestyle SATIR BASINA 255 karakter keser (olculdu, T000) -> otomatik kirma
    ("sql_satir_kirma",
     "freestyle 255-satir siniri: uzun satir literal/yorum bolunmeden kirilir, >255 atom -> istek "
     "gitmez + 4 POST noktasi (AST sinif taramasi) + 400 govdesi kirpilmadan (sebep gorunur)"),
    # 2026-10-03 (K4): ST22 dump govdesi okuma + arac gurultusu etiketi + baska client PII
    ("dump_okuma",
     "adt_dump_read/adt_dump_list: yapilandirilmis okuma, 404 != sessiz bos, formatted bayt "
     "tavani, SUBPOOL∧ADT-SQL gurultu etiketi, baska/bilinmeyen client varsayilan gizli/okunmaz"),
    # 2026-09-03: ayni sinifin 7. uyesi, bu kez CLI tani aracinda (scripts/ altinda oldugu
    # icin 2026-08-01 ve 2026-08-19 supurgelerinin ikisi de atlamisti).
    ("doctor_baglanti_kaniti",
     "sap_doctor canli probe: ulasilamadi -> FAIL (eskiden 'baglanti + auth OK' + exit 0)"),
    # 2026-08-21: ATC Priority-1 SONUC ekseni (ayni hook, YENI degismez sinifi). Tetik
    # BASARISIZLIK degil, BASARILI bir cagrinin politika-ilgili SONUCU: `priority_1_count>0`.
    # Dort degismez, dort mutasyon: atesleme-sayi · atesleme-bayrak · SESSIZLIK (esik) ·
    # UTF-8 stdin (tasinan `policy` METNI bozulmadan ulasir).
    ("atc_p1_sonuc",
     "ATC P1 sonuc kapisi: yapisal alan tetigi + policy TASINIR (uretilmez) + FP capalari"),
    # 2026-08-21 AKSAM: `brifing_lint_d2` korpusu KALDIRILDI — olctugu iki kanca (T3-KIMLIK,
    # DEPLOY) geri alindi (precision 0 / recall 0; governance/removed-controls.md).
    # ⛔ DERS (yeniden kurarken oku): o korpus 18/18 YESIL idi ve KUSURU GORMEDI, cunku
    # vektorleri SENTETIK'ti ve tek FP capasi "fren YAZILMIS -> sessiz" idi. Gercek korpusta
    # HICBIR salt-okur brifi "fren" dili kullanmiyor => bastirici hic devreye girmiyordu.
    # Bir eksenin fixture'i, ateslemeyi degil ISABETI (precision) olcmelidir.
    # 2026-08-21: modul-ipucu regex'i ile METODOLOJI SOZLUGU carpismasi (recete/kusur).
    # ⛔⛔ B* POZITIF KONTROL vektorleri SILINEMEZ: bu bir DARALTMA'dir, "artik atesLEMIYOR"
    # kaniti tek basina yetmez -- `--mutasyon-asiri-dar` tam da o borcu sinar.
    ("intake_modul_carpismasi",
     "intake modul-ipucu: 'recete'/'kusur' metodoloji sozlugu carpismasi (FP 141->90, "
     "218->6 gercek korpusta) + POZITIF KONTROL (gercek PP/QM HALA yakalanir)"),
    # 2026-10-03 (Q-ITG-PEER): ajan/oturum mesaji teslim onekleri ("Another Claude
    # session sent a message" · "<agent-message from=") intake_triage + skill_injector'u
    # yanlis atesliyordu (1450 ITG ateslemesinin 1186'si). hook_shim uzerinden kosulur.
    ("ajan_mesaji_onek",
     "UPS nudge hook'lari: ajan mesaji oneki BASTA -> sessiz; insan talebi/alintisi "
     "HALA atesler (intake_triage + kardes skill_injector)"),
    # 2026-08-21: JIT-recall indeksi ozetsiz memory satirlarini GORMUYORDU (90/147) VE
    # ozetsiz satir bir SONRAKI satirin metnini `oz` diye yutuyordu (42/90 kirlenmisti).
    ("recall_index_ozetsiz",
     "recall-index: ozetsiz satirlar frontmatter `description`ine duser (90->163) + "
     "satir-atlamali kirlenme kapandi + UYDURMA yasagi (kaynak yoksa kayit yok)"),
    # 2026-10-03 (K1): JIT-recall ayni dersi ayni baglam penceresinde her prompt'ta yeniden
    # basiyordu (radar: karakterlerin %41'i pencere-ici tekrar). Oturum kaydi + compact sifirlama.
    ("recall_tekrar_bastirma",
     "recall_inject: ayni pencerede tekrar bastirilir + compact_boundary (manual/auto) sonrasi "
     "yeniden basilir + kacisli/ic ice sahte sinir sifirlamaz + fail-open + hook_shim"),
    # 2026-09-12 (Q289): seed_memory "indekste var" icin yalniz MEMORY.md `](x.md)` goruyordu;
    # hub'a tasinmis 45 satiri her kurulumda MEMORY.md'ye geri ekliyordu.
    ("seed_memory_hub_indeks",
     "seed_memory: indekste-var = MEMORY.md + `_indeks-*.md`, iki link bicimi (builder'dan "
     "PAYLASILIR) + yetim 'var' DEGIL + dry-run yazmaz + idempotent"),
    # 2026-08-22: ADR 0019 uc-kademesi YALNIZ validator'lari sayiyordu; 17 hook'un
    # 0'inda `# ENFORCES:` beyani vardi ve "kablolanmamis hook" hic olculmuyordu.
    # ⛔ ORPHAN sinifi olculmus bir dersin gate'idir (pre_tool_guard PowerShell vakasi:
    # 29 senaryo yesil, matcher yanlis oldugu icin hook HIC tetiklenmiyordu).
    ("hook_gate_coverage",
     "hook katmani coverage (MISSING/ORPHAN/UNDECLARED) + `# ENFORCES:` satir-basi "
     "capasi (duzyazidaki anis BEYAN sayilmaz) + OLCULEMEDI != TEMIZ + MATCHER-KAPSAMI "
     "(kablolu ama YANLIS ADRESE: PowerShell vakasi) + OPT_OUT muaf-giris PASS"),
    # ⛔ KILITLENME: "META-INFRA = yalniz LIDER" ile "muaf yalniz infra-expert" kesisimi
    # BOSTU; `dosya_tamamla` idempotent oldugu icin suruklenen shim'i tazeleyecek onayli
    # yol YOKTU. Korpus IKI degismezi civiller: varsayilan EZMEZ · ters yon GORUNUR.
    ("shim_tazeleme",
     "team_setup --tazele-shim: varsayilan kosum EZMEZ (kontrol grubu) + bayrakli yol "
     "FARKI basar/yedek alir/SHA duyurur + proje SABLONDAN ILERIDE ise gurultulu uyari"),
    # 2026-10-03 yeni-proje akisi paket 2 (F12a/b/c + F5): mevcut kopyalar kurulumda SESSIZCE
    # "OK" geciyordu; pre-commit'in tazeleme yolu yoktu; CORE-INDEX her kosumda yalniz
    # damga farki uretiyordu; alt surecler ortamdaki BASKA projenin CLAUDE_PROJECT_DIR'ini
    # miras aliyordu (tohum yanlis hafizaya).
    ("team_setup_sablon_sapmasi",
     "team_setup sablon sapmasi (D7 imzasi, gozlem; settings yalniz-ek=INFO / eksik=WARN) + "
     "--tazele-precommit (fark/yedek/sha/TERS YON) + CORE-INDEX icerik+core-commit ayniysa "
     "YAZILMAZ (core-commit farkinda yazar) + alt surec CLAUDE_PROJECT_DIR sabit (gercek seed zinciri)"),
    # 2026-08-29 (kayit #66): KNA1 sahte-pozitifi. `include si_kna1 not null;` satirindaki
    # DDL kisit-eki INCLUDE_LINE'in kuyruk demirini kiriyordu => include HIC GORULMUYOR =>
    # `cozulemeyen`e de dusmuyor => 2026-07-30'un "cozulemezse DOGRULANAMADI" garantisi
    # devreye girmiyor => 5 alan dogrudan [BULGU]. "Gormedim" != "cozemedim".
    ("std_tablo_include_kapsami",
     "check_standard_table_fields INCLUDE kapsami: DDL kisit-ekli include (`not null`) "
     "goruluyor + REDDEDILEN genis varyantin FP capasi (yerel korpusta 124 yanlis "
     "eslesme olculdu) + `cozulemeyen`/DOGRULANAMADI yolu ayakta"),
    # 2026-08-29 statusline token segmenti (kullanici istegi): yuzdenin YANINDA mutlak
    # token, KENDI esikleriyle. Sinir degerleri (249_999/250_000/300_000/300_001) ancak
    # fonksiyon dogrudan cagrilarak olculur -> bad/good dizin kalibina girmez.
    ("statusline_token_esikleri",
     "ctx token segmenti: 250k/300k sinirlari DAHIL sari + yokluk 0'a DUSMEZ (None) + "
     "kisa bicim FLOOR (round olsa yesil renkte sari-bandi sayisi cikardi) + iki katmanli "
     "kablolama (segment ve build_line ayri mutasyonla) + yuzde esiklerinin REGRESYONU"),
    # ── 2026-08-28 adversarial bug-avi B2 ailesi: icerik-validator'lari kaynagi HAM SATIR
    #    olarak goruyordu. UC hata sinifi tek kokten: (1) satir-kapsami = cok-satirli dil
    #    ifadesi kaciyor, (2) yorum-durumu = blok yorumunun ICI kod sayiliyor (FP),
    #    (3) literal-durumu = literal ici anahtar ihlal saniliyor / literal ici tirnak
    #    satirin gerisini yutuyor. Ortak cozum: `scripts/utils/kaynak_tarama.py`.
    #    ⛔ Her fixture'in FP capalari (N*) ve POZITIF KONTROL'leri (K*/E*) SILINEMEZ:
    #    onlar olmadan "FP'yi duzeltirken gercek pozitifi kaybetmedim" iddiasi kanitsizdir.
    ("rap_commit_ifade_kapsami",
     "check_no_rap_commit: `COMMIT`/`WORK.` cok-satirli ifade (B2-07, BLOCKER kacisi) + "
     "literal ici `'COMMIT WORK'` FP'si (B2-08); IKI KUME AYRI normalize edilir — "
     "`BAPI_TRANSACTION_COMMIT` literal ICINDE yazilir, literal temizligi ona UYGULANMAZ (K2)"),
    ("amdp_satir_sonu_yorumu",
     "check_amdp_comment_apostrophe: `^\\s*--` satir-basi capasi satir-SONU yorumunu "
     "kaciriyordu (B2-09, KRITIK); yeni tarama AMDP GOVDESIYLE sinirli (N2/N3 = ABAP "
     "yorumlari mesru) + literal ici `--` yorum degil (N4)"),
    ("cds_uzanti_kapsami",
     "check_cds_srvd_comment_syntax: `.ddls/.asddls/.ddl` HIC taranmiyordu (B2-10) — "
     "tuketici korpusta 41 dosya; 280->321, 0 yeni bulgu. `.dcl`/`.bdef` BILINCLI DISARIDA"),
    ("filtre_yorum_ve_tirnak",
     "check_filter_search_pattern: tirnakli anahtar `\"caseSensitive\": false` kaciyordu "
     "(B2-03) + cok-satirli `/* */` icindeki olu kod BLOCKER uretiyordu (B2-02); E1 = blok "
     "KAPANDIKTAN sonra korlesme YOK"),
    ("ui5_blok_yorumu",
     "check_ui5_freestyle_traps: `startswith('*')` yalniz hizali JSDoc'u atliyordu -> "
     "yildizsiz blok yorumu T1 ERROR (build DURDURAN yanlis-pozitif, B2-06); "
     "`_T1_PATTERNS` DEGISMEDI (S1)"),
    ("ui5_xml_yorumu",
     "check_ui5_freestyle_traps: XML `<!-- -->` yorumu T2/T3/T4 taramasindan ONCE satir "
     "korunarak maskelenir (Q386; yorumdaki `<f:fields>` T4 ERROR yanlis-pozitifi); "
     "K*/E* gercek ihlal + satir no, U1 kapanmamis yorum SINIRI, 3. baglam fragment+CRLF"),
    ("imza_cok_satirli_type_c",
     "check_method_param_type_c: `TYPE c` \\n `LENGTH 100` sarili imza kaciyordu (B2-11) — "
     "gate'in var olus sebebi olan satirsiz-400 senaryosunun ta kendisi; N1 = nokta ile "
     "ayrilan IKI ifade birlesmez"),
    # 2026-08-28 BUG-AVI (MCP+script parti). Uc kalem, tek tema: SESSIZ DUSUS.
    # E-02: damga yazimi kilitsizdi -> eszamanli kosumda "cekildi" bilgisi KAYBOLUYORDU.
    ("damga_yarisi",
     "seans-tazelik damgasi (Q352'den beri source_drift._stamp/tazelik_damgala): kilit + "
     "ATOMIK yazim; kilit alinamazsa GORUNUR uyari "
     "(sessiz kayip YOK) + bayat kilit KIRILIR + Windows `PermissionError` ikizi"),
    # C-08: ABAP KOSTURAN tek guard'siz tool + `dangerous/critical` bandi varsayilan ACIK.
    ("unit_run_guard_riski",
     "adt_unit_run: namespace kapisi (ADR 0005-A, aile simetrisi) + riskli test bandi "
     "VARSAYILAN KAPALI + 'method_count=0' icin risk_notice (sessiz sifir YOK)"),
    # C-04: okunamayan obje sessizce dusuyordu -> "eslesme yok" ile "okuyamadim" ayni cikti
    # (Q106'nin grep ayagi; playbook/adt-fugr-functions.md §4.1 korlugu de raporlanir).
    # 2026-09-04 (Q206/Q106①/Q226): AYNI bayrak, OTEKI giris dali — `objects=` dali tipi
    # `_GREP_TYPE_MAP`ten gecirmiyordu, iskelet muhafizi `"fugr"` yazimini kaciriyordu.
    ("grep_kapsam_gorunurlugu",
     "adt_grep_source: dusen her obje ad+SEBEP ile (`skipped_objects`), FUGR iskeleti "
     "`partial_objects`, `coverage_complete` AYRI eksen (scope_verified bozulmadan) + "
     "IKI giris dali (`package=`/`objects=`) AYNI tip sozlugunu konusur (yazim varyanti) + "
     "2026-09-13 (Q282) sinif alt-include'lari (CCIMP) metadata listesinden okunup taranir, "
     "okunamayan `class_includes_not_scanned`"),
    # 2026-09-13 (Q230): nodestructure `description` SUNUCUDA kayiyor (hata dugumu) —
    # istemcide duzeltilemez; arac KOSULSUZ `description_verified: false` + dogrulama yolu basar.
    ("paket_aciklama_dogrulanmadi",
     "adt_package_contents: `description_verified: false` (iki dalda da, kosulsuz) + uyari "
     "dogrulama yolunu soyler; arac aciklamayi DUZELTMEYE calismaz (sinir capasi)"),
    # 2026-09-04 (Q217=Q229 + Q221=Q228): generic URL tablosu ile ozel yolun ayrismasi.
    ("adt_uc_url_cozumu",
     "ADT uc URL'i: sinif alt-include'una `/source/main` EKLENMEZ (canli: ciplak 200 / "
     "ekli 404) + `func` generic yola girerse ANLASILIR RET (grup adi turetilemez); "
     "11 FP capasi mutasyonda da GECER"),
    # 2026-09-13 (Q261): FM okuma kanali + where-used "yok" <-> "0 cagiran" ayrimi.
    ("fm_okuma_where_used",
     "Q261: FM okuma kanali (grup arama indeksinden cozulur, FUGR/FF) + where-used "
     "'obje yok' (probe) ile 'var, 0 cagiran' (existence_verified) AYRI; arama/500 ok:false"),
    # 2026-09-13 (Q304/Q305/Q306/Q310): MCP okuma/sorgu araclarinin durustlugu.
    ("sorgu_araclari_durustlugu",
     "Q304 SAP govdesi sap_error + truncated KESIN (row_limit+1) · Q305 TADIR 5'erli parca, "
     "basarisiz/kirpik parca yalniz kendi adlarini null yapar · Q306 FM takma adi FUGR/FF + "
     "where-used paket dugumu sayilmaz · Q310 worklist ayristirmasi kanonik (iki yol ayni liste)"),
    # 2026-09-13 (Q277): create_cds_view kapisi duz alt-dize ariyordu.
    ("cds_kaynak_kapisi",
     "create_cds_view kapisi: `select distinct from` + abstract entity KABUL (korpus 63->2 red), "
     "yorum/string/yazim hatasi anahtar sozcuk SAYILMAZ, table function dogru mesajla RED "
     "('duzelt' demez); #410 [root] custom entity [with parameters] KABUL + govde kurali; "
     "eski uc red + giris noktasi POST 0/1; her kip ilan edilen kumeyle duser"),
    # 2026-11-08 (#410): ayni CDS entity baslik deseninin iki kardes yuzeyi.
    ("cds_entity_baslik_kardesleri",
     "check_sap_active_version ad cikarimi `define root abstract|custom entity` + "
     "gen_field_table custom entity basligi; taban 3353fca + iki mutasyon ilan edilen kumeyle"),
    # 2026-09-09 (Q268 + Q222(2)): "push/yukleme akisi sahte basari raporluyor" sinifi.
    ("push_atlandi_ve_kaynak_izi",
     "ATLANAN != BASARILI: populate_cds_views uc baglami (yazildi/atlandi/gercek hata) + "
     "cikis kodu politikasi (0 idempotans / 3 --fail-on-skip / 1 hata) GERCEK main()'den; "
     "push kaynak izi: yol + IKI md5 (dosya baytlari vs gonderilen; CRLF->LF) ve "
     "iki push yolunun AST KABLOLAMASI; ayrica YARATMA araci != GUNCELLEME yolu "
     "(`--type ddls` reddi mevcut view icin adt_push_source'a yollar; olculmemis tip "
     "icin yol UYDURULMAZ) — 3. baglam ayri surecte gercek CLI"),
    # 2026-09-13 (Q175): aciklama PUT'u 412 + PUT sonrasi obje sessizce INAKTIF kaliyordu.
    ("aciklama_412_retry",
     "sap_set_object_description: 412 govdesindeki ETag ile TEK retry (yeni lock) + PUT sonrasi "
     "aktive-bekleyen listesi -> aktivasyon -> liste YENIDEN + aktif surum readback; sahte ADT "
     "sunucusu ETag kuralini modeller, gercek activate_object/get_inactive_objects kosar "
     "+ GEVSETME SINIRI: envelope degismisse retry YOK (17 vektor + 12 mutasyon; eski kod 4/17)"),
    # 2026-09-13 (Q312): push on-kontrolu kosmadiginda (valid None / kontrol istisnasi) iz yoktu.
    ("push_onkontrol_olculemedi",
     "SAPClient.push_object sozdizimi on-kontrolu OLCULEMEDI (valid None · istisna yutuldu · cagri "
     "istisnasi) -> push DEVAM + syntax_precheck='olculemedi' + sozdizimi_sebep + [UNVERIFIED]; MCP "
     "adt_push_source ust seviye + CLI push_object.py hukum satiri; KONTROL: E/403 durdurur, temiz "
     "isaretsiz, prog kapsam disi (15 vektor + 9 mutasyon; eski kod 8/15)"),
    # 2026-09-18 (Q325): tohum TEK YONLUYDU; yerelde dogan dersin tohuma girip girmedigini
    # soyleyen yuzey yoktu. `--terfi-adaylari` bir KAPI DEGIL, gorunurluk katmanidir.
    ("tohum_terfi_gorunurlugu",
     "seed_memory --terfi-adaylari: SALT-OKUNUR (md5 once==sonra, dizin yaratmaz) + "
     "`metadata.seed:` kovalari (etiket YOK = 'karar verilmedi', 'hayir' DEGIL) + kimlik "
     "on-taramasi govde VE dosya adi (D5) + iki yonlu sapma ve CRLF-only GURULTU ayrimi "
     "(canli olcumde 26 hayali kalem) + KAPSAM BEYANI (+ yazma yetkisiz klonun Issue "
     "kanali, #286); 29 vektor + 5 mutasyon"),
    # 2026-10-03 (S1): merge-safe kopya var olan HER dosyayi atliyordu (govde guncellemesi
    # makineye ulasmiyordu) ve manifest atlanana yeni sha yaziyordu ((b) -> (a) kaymasi).
    ("tohum_govde_guncelleme",
     "seed_memory govde guncellemesi: dokunulmamis (yerel == manifest eski sha) + tohum "
     "ilerlemis -> GUNCELLENIR · duzenlenmis/ayirt-edilemez -> dokunulmaz + 'elle birlestir' "
     "(Her sey guncel DENMEZ) · atlanan dosyaya ESKI sha · dry-run yazmaz · CRLF ham sha + "
     "bilgi satiri · terfi (b) kovasi kosumdan sonra dogru · #322 `--birlestirildi` elle "
     "birlestirme sonrasi uyariyi kapatir (tohum ilerleyince geri gelir; gecersiz ad/--force/"
     "--terfi-adaylari exit 2); 48 vektor + 18 mutasyon (pinli kume, CORE-07); HEAD-oncesi kod 34/48"),
    # 2026-11-12 (Q407 M4): "tohumda duruyor" != "kurulu makineye ulasti". GERCEK eski tohum
    # (pinli git tabani) ile kurulu sahte makineye yeni tohum uygulanir; ulasan/ulasmayan olculur.
    ("tohum_yayilim_m4",
     "tohum yayilimi (sahte MEVCUT makine, pinli eski tohum -> calisma agaci tohumu): evrilmis "
     "dokunulmamis ders yeni govdeyi alir · duzenlenmis ders ezilmez + uyarida adi · yeni ders + "
     "tarihli hub eklenir ve MEMORY.md'den ERISILIR (gercek _butunluk) · dokunulmamis hub'a sonda "
     "ULASIR, duzenlenmis hub'a sonda ULASMAZ (negatif kontrol) · manifest'siz makine (3. baglam); "
     "12 vektor + 2 kip (pinli kume, CORE-07); git tabani yoksa DOGRULANAMADI exit 3"),
    # 2026-09-18 (Q326/D7): desen 3. kez genisledi; 2 harfle sinirli desen 3-4 harfli
    # modul kodunu KACIRIYORDU (kontrol grubu: 2 harfli yakalaniyordu).
    ("z_obje_desen_kapsami",
     "genericize Z_OBJ_PAT kapsami: 3-4 harfli modul kodu YAKALANIR, D3/D4 eksenleri "
     "bozulmaz, ORNEK_Z'de olu satir yok ve GERCEK proje paketi allowlist'e GIRMEZ; "
     "kablolama gercek `core_precommit` staged yolunda olculur (16 vektor + 2 mutasyon)"),
    # 2026-09-18 (Q329): sizinti kapisinin MUAFIYETI dosya-bazliydi; gerekcesi desen
    # LITERALLERI icin dogruydu ama muafiyet UST-KUMEYE (dosyanin tamami) yazildigi
    # icin duz-yazi yorumlar da muafti -> 8 gercek kimlik izi bu yoldan gecti.
    ("genericize_muafiyet_satir_bazli",
     "genericize muafiyeti SATIR bazli + gerekce ZORUNLU: isaretci yalniz kendi satirini "
     "muaf tutar (blok/dosya muafiyeti yok), gerekcesiz isaretci YOK SAYILIR, dosya ADI "
     "taramasi (D5) muafiyet DISI, muaf sayisi HER kosumda basilir (KAPSAM BEYANI) ve "
     "muaf token CI gunlugune BASILMAZ; ters yon tarihi `SCAN_EXEMPT` kopyasiyla olculur "
     "(24 vektor + 4 mutasyon)"),
    # 2026-10-12 (Q361 + Q365⑤): tenant host + transport no BICIMI hicbir katmanca
    # gorulmuyordu; desenler WARN-FIRST, --ref/--msg yeni giris noktalari.
    ("genericize_tenant_transport",
     "genericize uyari desenleri (tenant host · transport no) WARN-FIRST: pozitif + "
     "negatif (yer tutucu/bolge/sahte SID) vektorler, bloklayici yol degismez, token "
     "basilmaz; kablolama staged · --all · --ref · --msg · gercek git commit (hook shim) "
     "AYRI olculur; --msg ajan atif trailer muafiyeti dar, atif satirinda yalniz adres "
     "maskelenir (65 vektor + 15 mutasyon)"),
    # 2026-10-12 (Part E kardesi): pre_tool_guard commit-mesaji gate'i trailer anahtarli
    # her satiri adresten bagimsiz dusuruyordu => baska kisinin e-postasi sessizce geciyordu.
    ("git_imza_ayiklama_dar",
     "pre_tool_guard commit-mesaji imza ayiklamasi DAR: yalniz ajan atif/oturum/uretici "
     "satiri muaf, baska adresli Signed-off-by/Reviewed-by/Cc/Co-authored-by GERCEK "
     "tarayiciyla bloklanir; muaf satirin tarayiciya takildigi kontrol grubu + tek kaynak "
     "(genericize_common) AST capasi + PowerShell/-F/CRLF 3. baglam; bug-gate 2026-10-14: "
     "son capalar, atif ad bolumu taranir (adres maskelenir), -m/--body \"$(cat <<'EOF' …)\" "
     "ham metinden cozulur, cozulemeyen ikame fail-closed (38 vektor + 10 mutasyon)"),
    # 2026-10-14 (repo-maskeleme turu): sizinti gate'leri hedefi METINDEKI ilk `--repo`/`cd`/
    # `git -C`'den cozuyordu => tirnak ici private hedef gercek PUBLIC hedefi maskeliyordu.
    ("guard_hedef_maskeleme",
     "pre_tool_guard hedef repo METINDEN cozulmez: sizinti gate'lerinde aday kumesi = eski "
     "ilk-eslesme (main'e gore gevseme 0) + gercek token (--repo/-R/-RX/-dR, gh api yolu, "
     "git -C/--git-dir/--work-tree/GIT_DIR, son gercek cd), biri public ise public; aday "
     "tavani fail-closed; GH-HEDEF acik hedef yalniz pflag cozumlemesinin gercek --repo/-R "
     "degerinden (gh bayrak tablosu; bayat tablo/taninmayan bayrak = blok); kabuk lehcesi "
     "Bash '\\'' / $'...' / PowerShell backtick kacisi taranir (203 vektor + 35 mutasyon; bitisik -R<deger> GH-HEDEF'te acik hedef DEGIL — tur-5 GERI ALINDI, sizinti adayi kalir)"),
    # 2026-09-17 (Q322): alt-ajan takilma bekcisi — GOZLEMCI, kapi DEGIL.
    ("agent_stall_watch",
     "agent_stall_watch: sinyal ILERLEMEDIR (eslesmemis tool_use + yas), canlilik degil; "
     "uc sessiz kusur sinifi civilenir — sahte-ASILI (genc/bitmis/kalinti cagri) · sessiz "
     "KACIS (kimliksiz blok) · sessiz TEMIZ (kok-yok/kapsam-sifir -> OLCULEMEDI + exit 2). "
     "Taban filtresi CIFT YONLU olculur (S4a/S4b); satir bolme capasi GERCEK korpustan "
     "dogdu (splitlines Unicode sinirlarini boluyordu); ozet satiri olay token'ini "
     "tekrarlamaz (grep uyari korlugu); 2026-11-08 izin kanali: on plan Bash/PS yas >= "
     "limit + 1 dk -> IZIN-BEKLIYOR, >= mudahale esigi -> MUDAHALE-ZAMANI, ask kurali "
     "eslesmesi, cagri basina bir kez; ayni message.id'de sirada bekleyen cagri izin "
     "sayilmaz, onceki kardes bekliyorsa o cagri izin alir (bug-gate #403) — 65 vektor + 24 mutasyon"),
    # 2026-11-08: izin/onay olaylari gun-sonu gozlemi — GOZLEMCI, kapi DEGIL.
    ("izin_bekleme_taramasi",
     "izin_bekleme_taramasi: oturum kayitlarindan onay olaylari IKI KATMANLA (metin imzasi + "
     "toolDenialKind/permissionDecision) siniflanir; katman basina ayri vektor; GEC-ONAY = on plan "
     "Bash/PS bosluk > komut limiti + 1 dk; sahte olay (is_error yok / arac kostu / api-request-blob "
     "kopyasi / OS Permission denied / komut zaman asimi) · sessiz kacis (SINIFLANMADI dusurulmez) · "
     "sessiz temiz (kok-yok/kapsam-sifir -> OLCULEMEDI + exit 2) civilenir; sira beklemesi onceki "
     "kardesin sonucundan, config kabulu GEC-OTOKABUL, user_permanent GEC-ONAY kalir (bug-gate #403) — 53 vektor + 24 mutasyon"),
    # 2026-12-13: oturum acilisi / gun sonu veri toplayici — GOZLEMCI, kapi DEGIL, salt-okur.
    ("oturum_durumu",
     "oturum_durumu: is listesi UC kalem bicimi (## (T-X) · ### T-X · - **T-X) + 7 gun suzgeci + "
     "kova sirasi · aktif paket uc kaynak drift'i · gh daima --repo · salt-okur (.git disi md5) · "
     "OLCULEMEDI + KAPSAM sifir-bulguda da · git'siz/gh'siz kok cokmez · ag acik ls-remote — "
     "38 vektor + 10 mutasyon (project.yaml okuyucusu PyYAML kahiniyle esli)"),
    # 2026-09-25 (DEV_CORE Issue #302): get_object_revisions sinif/include/arayuzde surum
    # gecmisini okuyamiyor (obje GET 406, atom: onekli GORELI baglanti) ve her hatayi [] yapiyordu.
    ("revizyon_okuma",
     "get_object_revisions: 'okuyamadim' != 'surum yok' — obje GET Accept */*, atom:link rel/href "
     "sira-bagimsiz, goreli href obje altina ('./<ad>/...' BDEF/tablo/SRVD bicimi RFC-cozumlu), "
     "sinifta includes/main/versions; 404 -> NotFound, "
     "200-disi/ag/XML-olmayan govde/ayristirilamayan surum baglantisi/taninmayan entry -> "
     "SAPADTError; KONTROL: baglanti yok + bos feed (onekli/oneksiz) mesru []. Gercek cagiran "
     "list_revisions.py ayri surecte; Q350 find_ghost_transports okuyamama -> SAPADTError, [] yalniz "
     "gecerli bos (kolonlu bos dataSet / kolonsuz totalRows=0), deger <data> metninden + gercek cagiran "
     "push_object 409 dali 'okunamadi' satiri, push sonucu degismez; Q351 list_revisions table/tabl -> "
     "ddic/tables (41 vektor + 34 mutasyon, ilan edilen hedef vektor; taban b5b8040 28/41)"),
    # 2026-09-26 (Q354 Faz 1): CI'da suit N parcaya bolunur; bir birimin HICBIR parcada
    # kosmamasi sessiz olmasin diye toplayici tamlik denetimi.
    ("parca_tamlik",
     "Q354: --parca i/N deterministik bolme (evren KAYITTAN) + --parca-birlestir TAMLIK "
     "(eksik/cift/fazla/plan-sapmasi/planlanan!=kosulan/evren-ozeti/rc) + ATLA ozet ayristirici; "
     "bozuk bolme (birim dusuren/cogaltan parcala) FAIL'e cevrilir"),
    # 2026-10-03 (K2, CORE-08): elle verilen kimlik iki kez tanimlaninca atif sessizce
    # belirsizlesir (BE-58 · Q270 FE-36/FE-37/BE-63 · B18d/B18e). HARD gate'in korpusu.
    ("id_tekilligi",
     "CORE-08 check_id_uniqueness: B-no / checklist ID (dosyalar arasi) / PATTERN # / ADR no "
     "TANIM tekilligi; pinli c7d8b75'te gercek B18d+B18e cifti TAM yakalanir; alt-etiket "
     "(`B0-SECIM`) · kod blogu · harf eki · metin ici atif FP capalari; bos aile -> rc 2 "
     "OLCULEMEDI; argumansiz alt-surec gercek core'u tarar (16 vektor + 6 mutasyon)"),
    # 2026-10-12 (dis repo turu Part A, Q359/Q358/Q362): kilit birakma durustlugu.
    ("kilit_birakma_durustlugu",
     "Q359/Q358: unlock_object tum stratejiler basarisizsa False doner; yazma sonucu "
     "DEGISMEZ, lock_released=False + KONTROL ET uyarisi (SM12 silme onerisi yok, retry yok); "
     "sap_client 9 cagri tek yardimcidan; populate_cds_views UNLOCK != 2xx gorunur (taban 6b6c11d kontrol)"),
    ("istek_sahibi_metni",
     "Q362: IS_LINK_UP='' hata metni istek K + sahibi (E070.AS4USER) / 'sahip okunamadi'; "
     "'own transport' iddiasi yok; ayni istisna sinifi + akis; sap_client Bug 11 WARN sahibi adlandirir"),
    ("transport_yaklasim_sirasi",
     "set_object_source PUT transport sirasi PARAM-ONCE (corrNr -> ikisi -> header -> transportsuz); "
     "olculen sistemde bosa 409 yok, header yedegi duruyor (taban 6b6c11d kontrol)"),
    # 2026-11-12 DEV_CORE #423: icerik reddi (400) transport-bicim yedeklerine dusup 409 ile ortulmesin
    ("set_object_source_bicim_durdurma",
     "#423: set_object_source sonraki bicime YALNIZ bicim reddinde (Parameter-not-found/409/412) "
     "gecer; 400/404/423/500 TEK PUT + o yanit; DENEMELER listesi; push_object.main gercek giris "
     "(ONCE O YANITA BAK + kendi-kilit 409'da 'baska gelistirici' yok); 7 mutasyon (taban 8565c9d bilgi)"),
    ("fugr_faz2_ioc_sondasi",
     "FUGR toplu aktivasyonunda 2. faz ioc = hukum DEGIL -> bagimsiz worklist sondasi "
     "(temiz/kalan/kurulamaz); FUGR disi birebir eski (taban 6b6c11d sahte-negatif kontrol)"),
    ("fugr_include_yazim",
     "Q383: FUGR/I include yazma+aktivasyon (push_fugr_include, grup ZORUNLU + grup kaniti "
     "programs/includes contextRef FUGR/I SAPL<GRUP>, tekil baglam — FUGR/I containerRef KANIT "
     "DEGIL, SAP URL grubunu yansitir 2026-11-08; include+FUGR contextRef kilitten once red) + "
     "lock_object ozeti T100 tasir, yetki onerisi kosullu, CSRF yenilemesi olculur + MCP group "
     "parametresi + adt_lock_check fugr_include (27 mutasyon kipi)"),
    ("ad_kabul_tam_dize",
     "Q363②: izin-listesi ad desenleri `\\Z` (sondaki satir sonu kabul edilmez); RED tarafi "
     "desenler DEGISMEDI (sondaki LF guvenli tarafta kalir) — taban 6b6c11d kontrol"),
    ("hata_sebebi_ve_maskeleme",
     "Q363③ + SAP sebebi: _err_from_exc kisa sap_reason (T100/localizedMessage) + parola/"
     "kullanici/Authorization maskesi; govdesiz/bozuk govde -> eski metin BIRE BIR; ASCII-disi "
     "parola karakter/konum sizdirmaz (taban kontrol)"),
    ("checkrun_sozdizimi",
     "Q360: salt-okur checkrun (lib check_run + ayristirici) temiz/hatali/OLCULEMEDI + KAPSAM; "
     "notProcessed/baska reporter/hedef raporlanmadi = OLCULEMEDI; adt_syntax_check checkrun "
     "baglamasi (geri alinabilir sabit); genericlesmis canli ornekler"),
    ("mcp_salt_okur_araclar",
     "Q363①: adt_get_method / adt_revisions / adt_pretty_print salt-okur + KAPSAM; govdede "
     "yazma/kilit cagrisi yok (AST); profil_tool kaydi (alt-surec tools/list)"),
    ("mcp_arac_sinifi",
     "Q369④: her MCP araci ya require_writable_tier ya SALT_OKUR_ARACLAR (siniflanmamis/bayat = "
     "FAIL); QA tier'da TUM yazma araclari ADR_0010_TIER + istemciye ulasmaz, DEV kontrol"),
    ("oturum_izi_ve_ddl_accept",
     "Q364②: ADT_SESSION_TRACE (varsayilan kapali, maskeli) + lock/PUT/unlock TEK oturum "
     "(new_session sokma mutasyonu FAIL); Q364①: tablo/yapi DDL GET Accept text/plain kilidi"),
    ("adlandirma_uyarisi",
     "Q369⑤: DDIC yaratiminda standards/01 §4.4.5 onek UYARISI (yalniz uyari, ok degismez); "
     "adt_post_shell davranis + 3 composite AST; --korpus ile yerel FP olcumu"),
    # 2026-10-12 (Q366 / Q371): dis repo turu Part B. P*/O* vektorleri node+playwright+msedge+
    # markdown+PyMuPDF / openpyxl ister; yoksa ATLANDI basar (CI bu paketleri KURMAZ).
    ("pdf_sayfa_no_yer_imi",
     "Q366 html_to_pdf --sayfa-no/--yer-imi: bayraksiz == taban (sayfa+metin), her sayfada "
     "'Sayfa i / N', yer imi = baslik sayisi, satira kayan baslikta bosluk, @page{margin:0} -> exit 2 "
     "(16 vektor + 5 mutasyon; bagimlilik yoksa P* ATLANDI)"),
    ("atc_toplu_ayiklama",
     "Q371-1 ATC toplu: satir kaymasinda parmak izi AYNI, kume = GUID + mesaj sekli, obje = bulgu "
     "konumu, tavan esitligi KESILMIS OLABILIR (cikis 4), ortam zaman asimi ezilmez, canli bicim "
     "(;start= / SINIF=>METOT) (27 vektor + 7 mutasyon)"),
    ("xlsx_yardimci",
     "Q371-2 xlsx: goreli iliski hedefi (kok/workbook/sayfa ../), External dokunulmaz, bastaki sifir "
     "round-trip, SAYI hucre raporlanir, anahtarli kiyas (9 vektor + 3 mutasyon; openpyxl yoksa O* ATLANDI)"),
    ("parity_probe_diff",
     "Q371-5 parity_probe --diff: _zaman yok sayilir, OLCULEMEDI fark/temiz degil (cikis 3), "
     "skaler liste kume farki, gercek iki kosum + Q349 tag golgesi B2 (14 vektor + 5 mutasyon)"),
    ("checklist_check",
     "ortak checklist programi: her A maddesine pozitif+negatif (K0 map'ten turetir), BE-10b "
     "olculmus/olculmemis konumlar, tohum paketi (7 hata), --verify-report, exit 0/1/2, "
     "--harita-denetim, --reach, run_review class_push zinciri, diff kipi duzeltme turu, BE-50 SELECT/AT/ic-DATA, BE-16 alt sureci (sahte ADT ucu), bos --ids "
     "(223 vektor + 39 mutasyon)"),
    # 2026-11-07 (DEV_CORE Issue #389): html_to_pdf yol kodlamasi + dizin listesi + yalniz-PDF
    # yerlesim. Y* vektorleri node+playwright+msedge+markdown+PIL+PyMuPDF ister (CI KURMAZ -> ATLANDI).
    ("pdf_yerlesim",
     "Issue #389 html_to_pdf: '#'li klasor dogru PDF (pathToFileURL), dizin listesi -> exit 2 PDF FAIL, "
     "basliksiz gorsel/genis pre/tablo ici kod/uzun sozcuk sayfaya sigar (govde 10,5 pt), siganda "
     "tabanla ayni, duzeltilemeyen tasma -> PDF UYARILI; build_kd_pdf 3. baglam; bug-gate F1/F3/F4: "
     "sigan tablo (ikon/hucre pre) + orani bozuk sigan gorsel tabanla ayni, w/h'li genis gorselde oran "
     "korunur, tasan tablonun hucre ici pre/gorseli kademeyle sarilir, \\\\localhost UNC (27 vektor + 20 mutasyon)"),
    # 2026-10-18 (B85): build_kd_pdf arguman sozlesmesi. G/E vektorleri markdown+PIL ister
    # (CI KURMAZ -> ATLANDI); kullanim sozlesmesi vektorleri bagimliliksiz kosar.
    ("build_kd_pdf_arguman",
     "B85 build_kd_pdf: --help/-h exit 0 + hicbir dosya degismez, argumansiz/olmayan girdi/cikti/"
     "kirp/yardim dizini/bilinmeyen-kisaltilmis bayrak exit 2 + degisiklik yok, import yan etkisiz, "
     "bagimliliksiz kullanim yolu, sabit KD adi yok, eski kodla HTML/md/help/PNG bayt-esdegerligi "
     "(16 vektor + 6 mutasyon; taban 998e739)"),

    # 2026-10-18 (DEV_CORE Issue #325): yan etkili classrun 500'de 2, 502/503/504 + okuma
    # zaman asiminda 4 kez sunucuya ulasiyordu (mail iki kez gider).
    ("classrun_tek_post",
     "run_classrun TEK POST: tekrar yalniz baglanti kurulamadi + 200/TAM imza (bayat oturum); "
     "5xx/okuma zaman asimi/kopan baglanti -> 1 POST + islenmis_olabilir + uyari; gevsek "
     "'does not implement' alt metni reset/ok/teshis tetiklemez; KONTROL: oturum geneli Retry "
     "(classrun disi yol 504 -> 4 POST) degismedi; MCP adt_classrun (20 vektor + 13 mutasyon; eski kod 6/20)"),

    # Issue #339 (2026-10-18): responsible yer tutucusu + oznitelik kacisi (B86).
    ("responsible_kacis",
     "Issue #339: populate_* --responsible varsayilani '<SAP_USER>' yer tutucusuydu ve "
     "kacissiz yaziliyordu (argumansiz = iyi bicimli olmayan XML) -> baglanti kullanicisi + "
     "exit 2 + attr_escape; kardes: DTEL/DOMA description + sap_adt_lib create_object/"
     "create_dataelement (24 vektor + 20 mutasyon; --eski-kod <ref> negatif kosu)"),
    # 2026-10-18 (PR #347 vakasi): tirnaksiz `description:` icindeki `: ` CRLF checkout'ta 4 ajani
    # SESSIZCE dusurdu; Linux CI (LF) gormedi.
    ("frontmatter_lint",
     "tanim dosyasi frontmatter kapisi: tek kaynak modul (ENGEL/UYARI, duzey 1 bagimliliksiz + "
     "PyYAML) x {LF,CRLF} x {yaml,noyaml} + PyYAML esligi + gercek agac + tarihi a5e3c4a^ + "
     "core_precommit gercek giris (staged/--all, eski kapi 3d22d7b GECIRIRDI) + ix_doctor 4g "
     "(CEKIRDEK/kopya/PROJE ayrimi, katman4 kablolamasi); 6 mutasyon"),
    # 2026-10-29 T-ADT-OTURUM-LOGOFF: stateful ADT oturumu hic kapatilmiyordu.
    ("adt_oturum_kapatma",
     "new_session/toplama/atexit'te best-effort oturum kapatma (ICF logoff; 404'te stateless "
     "baglam dusurme; SAML'de yalniz baglam) + oturumsuz istemcide 0 ag cagrisi + erisilemezde "
     "istisnasiz tek stderr satiri + gercek run_sql_query.py alt sureci; 6 mutasyon"),
    # 2026-10-29: run_sql_query sure etiketi saniye diyordu, SAP dp:queryExecutionTime ms.
    ("sql_sure_birimi",
     "Execution time ms etiketi (gercek run_sql_query.py alt sureci) + execution_time_ms + eski "
     "execution_time anahtari geriye uyumlu + alan yoksa 0; 3 mutasyon"),
    # 2026-11-02 Issue #381: freestyle UI5 kopyalama sablonu (app/ ortak govde + surum/<v>/ parcasi).
    ("ui5_freestyle_sablon",
     "sablon iki surum parcasiyla sentetik projeye kopyalanir: 3 UI validator exit 0 + kapsam N == "
     "kopyadaki dosya sayisi; ortak govdede surume bagli API yok; parca imzasi; manifest/view/"
     "controller/define/i18n tamligi; Excel dataSource {dataUrl} nesnesi; kolon filtresi tarih strictParsing + "
     "sayi getFloatInstance, ham metin filtre degeri yok; kopyaya sokulan kusuru 3 validator yakalar; 14 mutasyon"),
    # 2026-11-27: UI5 reuse library (ui5.yaml type: library) kipi — deploy_ui/verify/PBE/fetch.
    ("ui5_library_kipi",
     "library: Flat dist → library-preload.js canli dogrulamasi · Namespace dist (dist/resources/) deploy KOSMAZ · tipi okunamayan library fail-closed · changed_apps src yalniz library · verify kaynak koku src/<ns> · PBE library src kapida (exclude ns kokune gore, src'li uygulama disarida) · fetch geri kurma library-preload atar + manifest/resources.json BUILD + --damgala ns koku; uygulama kontrol gruplari; gercek ui5 build UI5_CLI varsa (yoksa ATLA); sablon library/; KAHIN @ui5/project getType; 21 mutasyon"),
    # 2026-11-30 B120: ortak ekran kutuphanesi sablonu (library/ tam govde) + onu BAGLAYAN tuketici app/.
    ("ui5_ortak_kutuphane_sablonu",
     "library sablonu kimlik 6 yerde + surum 4 yerde ayni · messagebundle iki dil + kullanilan anahtarlar · ic define/"
     "fragment cozulur · .library bagimliliklari; app: manifest libs + ortak model · index resource-root · servestatic + "
     "build-lib · kutuphane util kopyasi YOK · bagimliliklar cozulur · SurumParca 1.120 parcasiyla bayt-es · Toplam'li grid "
     "visibleRowCountMode=Auto (rowMode yok) + rowsGuncellendi · i18n; jenerik kimlik izi taramasi; 3 UI validator "
     "gercek giris + N>0; gercek ui5 build library+app UI5_CLI varsa (yoksa ATLA); 10 mutasyon (A7 uc tek-degiskenli kip)"),
    # 2026-12-05 K7: yeni paket sablonu goreli linkleri bootstrap ciktisinda cozulur (bir seviye kisaydi).
    ("yeni_paket_sablon_linkleri",
     "gercek bootstrap_package alt sureci kum projede: uretilen her .md'nin goreli linki proje icinde var olan "
     "dosyaya cozulur (<proje>/core/ -> cekirdek koku), paket disi link >= 5; ucuncu baglam ERP/MM/YSD001_CLC; "
     "package-registry PROJE hedefi; 3 mutasyon"),
    # 2026-11-28: UI5 reuse library kaynağını tanıyan TEK tanım + onu kullanan iki validator.
    ("ui5_kutuphane",
     "utils/ui5_kutuphane: aday kokler yalniz src alti · .library tam ad · src disi .library kok degil · en yakin kok; "
     "check_ui5_freestyle_traps kutuphane fragment T4 ERROR (src/<ns>/.library) + .library'siz src taranmaz; "
     "check_filter_search_pattern ui/ disindaki kutuphane JS caseSensitive BLOCKER + .library'siz taranmaz; 3 mutasyon"),
    # 2026-11-07 Issue #391: namespace'li paket — yaml-lite tirnakli `#` + paket siniri .rules.md kabulu.
    ("issue391_ns_yaml_yorum",
     "project_config `#` yalniz tirnak DISINDA yorum (satir ici/blok repro, satir sonu yorumu, "
     "BOM+CRLF; tirnaksiz `#` ve kelime ici kesme isareti eski gibi) + check_object_in_correct_pkg "
     "namespace'li pakette ayni namespace oneki + .rules.md Naming regex'i ile kabul (yanlis "
     "namespace / tabloya uymayan ad / .rules.md yok / Z paketi red; kucuk harfli paket klasoru; durum makinesi kurallari Y15-Y22); 13 mutasyon"),
    # 2026-11-08 Q393 (Issue #397 Parti 1): musteri ad alani karari TEK KAYNAK (utils/ad_politikasi).
    ("q393_namespace_ad_politikasi",
     "customer_namespaces (project.yaml, fail-closed; env OKUNMAZ) -> guardrail/sap_adt_lib/"
     "object_types/atom/sap_set_object_description ayni karar; kayitsiz /NS/ red; yapilandirmasiz "
     "Z/Y karari tabanla AYNI (b0bcfac kontrol); NS FUGR grup kaniti FUGR/F (canli bicim), Z'de "
     "eski kural; 13 mutasyon"),
    # 2026-11-08 DEV_CORE #402: "ad deseni tutmadi => kapsam disi / OK" SINIFI (Faz A + B-2 tek ad grameri).
    ("validator_ad_deseni",
     "namespace'li / gramer disi ad (`/AB/`) validator'da ya DENETLENIR ya OLCULEMEDI (ad-cozulemedi / "
     "namespace-kayitsiz), sessiz 'kapsam disi' YOK: managed_etag EK-1/EK-2 + reuse_gate + readonly + "
     "active_version + struct_consistency + struct_field_dtel_active + table_field_drop + "
     "standard_table_fields + cds_currency + checklist BE-01; taban e52ad6f tam agac 13/45; ASCII kilidi U1; 20 mutasyon"),
    ("validator_ad_grameri",
     "TEK AD GRAMERI geri donus korumasi (AST): scripts/validators/*.py'de nesne-adi baglaminda kendi "
     "ad deseni (kelime sinifi / [a-z][a-z0-9_]* / Z...) = FAIL; istisna `# ad-grameri: <gerekce>` isaretiyle "
     "koddan turetilir; dedektor kontrolu (kotu/iyi ornek); taban e52ad6f 29 ihlal; 3 mutasyon"),
    # 2026-11-08 DEV_CORE #405: kapsam bosluklari (kullanici onayli) — namespace'li dosya adi + 4 validator.
    ("q405_kapsam_bosluklari",
     "namespace'li dosya adi (#ns#x / %23ns%23x / (ns)x) SAP adina cozulur: sap_sync_pull --file kabulu "
     "(M1 farkli ad reddi KORUNUR) + kapi/tekrar komutu kabukta guvenli (Z bayt-ayni) + pbe/drift/bulucular + "
     "master_language; package_naming cds/ .asddls/.asdcls + KAPSAM + OLCULEMEDI; objpkg .asdcls/.asbdef; "
     "managed_etag blok duzeyi (kok etag master, salt-okunurluk BDEF duzeyinde, cocuk OLCULMEDI); cds_currency takma adsiz eleman + group by; "
     "run_review DCL OLCULMEDI; taban 3353fca 28/75; 32 mutasyon"),
    # 2026-11-08 DEV_CORE #406: DDIC tablo/yapi YARATIMINDA DTEL'siz (yerlesik abap.*) alan listesi.
    ("ddic_builtin_fields",
     "check_ddic_builtin_fields: DTEL'siz alan LISTELENIR (rc 1, run_review table_creation/"
     "struct_creation WARNING; bildirilen ornek VERDICT PASS -> WARNING), istisna kardes "
     "`<GOVDE>.README.md` `dtel-istisna: <ALAN> — <gerekce>` (gerekcesiz/baska ayirici uyari kalir; "
     "kaynak ici `// dtel-istisna` SAYILMAZ; bayat istisna bilgi; harf duyarsiz; namespace'li govde), "
     "DTEL'li/include alan sayilmaz, xml/append/cozulemeyen deyim measured=false, uyari+olculemeyen "
     "= KISMI; dtel_active kapsam beyani; 15 mutasyon"),
    # 2026-11-11 DEV_CORE #408 (Q399): table_field_drop alan tipi TAM metin + fiziksel tip kiyasi.
    ("table_field_drop_tip",
     "check_table_field_drop: yerlesik tip daralmasi/tur degisikligi BLOCKER (eski: `abap` diye kesilip "
     "gorunmuyordu), DTEL ADT meta verisinden fiziksel tipe cozulur; ayni fiziksel tip INFO (GEVSETME), "
     "genisleme WARNING rc 0, cozulemeyen DTEL BLOCKER + measured=false YALNIZ tek neden oyken; "
     "--ack-drop tipi kapsamaz; namespace + CRLF/BOM ucuncu baglam; run_review + checklist BE-16 "
     "tuketici sonuclari; taban d85de77 5/28; 12 mutasyon"),
    # 2026-11-08 DEV_CORE #413: BAdI enhancement spot (ENHS/XSB) + BAdI tanimi yazma araci.
    ("enhs_badi_spot",
     "populate_badi_spot + sap_adt_lib enhs_*: olculen readback -> model -> PUT bayt-esit; ADR 0005-A "
     "(spot/BAdI adi, CLI + lib + sunucu belgesi katmani, masterSystem=SAP) + spot 30 karakter; TAM "
     "belge (fallback/ornek/filtre/ikinci tanim korunur) + acik kaldirma; kilit finally (PUT 400/istisna); "
     "aktivasyon hukmu worklist ENHS/XS (surum alani tuzagi, DOGRULANAMADI basari degil); kacis + UTF-8; "
     "modellenmeyen alan -> yazma yok; readback kiyasi; coklu tanim + govde sirasi (canli once, hepsi "
     "yeni -> sira_tuzagi) + spec; surumsuz GET aktiflik hukmu; coklu-kullanim ters esleme; usages "
     "kiyas disi; kilit alti yeniden okuma (TOCTOU) + taban kiyasi; onlyConstantFilterValues; --cwd "
     "sirasi; 43 mutasyon"),
    # 2026-11-11 DEV_CORE #415 (Q402): ENHS genel tip tablosunda — ISLEM-IZINLI girdi.
    ("enhs_tip_yuzeyi",
     "object_types ENHS (enhancementspot/enhs): URL == enhs_spot_url; generic_islemler silme/kilit/"
     "metadata, islem vermeyen her cagiran ValueError (fail-closed); get_source_url/push acik red; "
     "ATC kapsam disi (adt_atc_check atc_kapsam_disi SIFIR istek — 0 bulgu yokluktan ayirt edilemez, "
     "olculdu); adt_delete kilit nesne URL'inde -> DELETE + delete_verified; adt_lock_check "
     "kilit_belirsiz (GET /locks 404, durust); adt_activate/syntax/where-used ENHS'te kapali "
     "(sahte-yesil yolu); diger tipler islem'den etkilenmez; 10 mutasyon"),
    # 2026-11-11 Q403 / DEV_CORE #416: sabit Z/Y onek kontrolu yapan araclar ad_politikasi'na baglandi.
    ("q403_ns_ad_kardesleri",
     "push_textpool / pull_msag_textpool / scaffold_classic_program musteri_adi_mi + ortak red metni "
     "(Git Bash MSYS ipucu); scaffold dosya adi dosya_adi (#ns#x, disari kacis yok); build_cbo_inventory "
     "onek duzeyi (Z/Y aynen + bildirilmis NS; bosluklu IWSV/SICF adi korunur); PBE kancasi #ns#x dosya "
     "adini tanir (kayitsiz NS tanimaz); yapilandirmasiz Z/Y tabanla ayni, fark yalniz gramer disi Z/Y "
     "adlarda kabul->red (taban d85de77); 11 mutasyon"),
    # 2026-11-15 namespace tesisati: /<NS>/ ve Y adlarinin eski tesisat noktalari (G1-G6 + #9-#14).
    ("namespace_tesisat",
     "yerel dosya yolu yazma yonu yerel_ad (#ns#x, surucu kokune kacis/silme yok; Z/Y dosya adi tabanla ayni) · "
     "bootstrap #ns# klasoru · gen_field_table/program_to_spec AD_ADAYI · OData /sap/opu/odata/<ns>/ koku · "
     "URL->ad %2f cozumu · paket/RAP ad kalibi Z/Y/bildirilmis NS (Z ayni) · ref_structure yalniz bicim · "
     "table_contents/paket aramasi/kilit uyarisi · sizinti kapisi Y + /<NS>/ govde (FP 0); surec geneli yazma kalkani (Z0); taban 4323bba; 30 mutasyon"),
    # 2026-11-29 DEV_CORE #453/#462/#451 (B115-B117)
    ("push_ad_kapisi",
     "push yolu ADR 0005-A ad kapisi TEK kaynak (object_types.push_ad_alani_hatasi -> ad_politikasi): "
     "SAPClient.push_object + push_class_include red -> GuardrailViolation + SIFIR SAP olayi; CLI alt surecte "
     "exit 2 + MSYS ipucu (Git Bash bozdugu ad); include L-grup istisnasi musteri grubuna sinirli (LSVIM/MV45 RED); "
     "R3TR 2xx satiri 'E071 DOGRULANMADI' (#453②); L-istisnasi yalniz NS'siz L+Z|Y (PR #465 Ö1); 25 vektor + 8 mutasyon"),
    ("ix_doctor_pyright_lsp",
     "ix_doctor 1d2: pyright-lsp acik + pyright-langserver yok -> WARN (FAIL degil), okunamayan ayar OLCULEMEDI, "
     "proje ayari kullaniciyi ezer; katman1 kablolamasi (AST) + pin TEK kaynak team_setup/howto §5d; "
     "+ team_setup.npm_clis npm TAM YOLLA + baslatma hatasi WARN (PR #465 F1, gercek npm install KOSMAZ); 17 vektor + 7 mutasyon"),
    ("inspector_a3_proje_disi",
     "inspector A3: proje kok DISI okuma ayri 'bilgi' sinifi (junction ipucu YOK) · yol bileseni kiyasi (onek "
     "kardesi, '..', surucu, harf) · dosya adi kolu FP'si kalkti, ** sifir-dizin recall'u korundu; denetle "
     "proj kablolamasi; _glob_regex koke bagli desen + * derinligi (PR #465 Ö2); 15 vektor + 8 mutasyon"),
    # 2026-11-29 B119: ADR 0005-A ad kapisi nesne YARATAN/YAZAN kutuphane katmaninda.
    ("lib_ad_kapisi",
     "lib create_*/_validate_object_name/lock_object/set_object_source/delete_object/FM/FUGR/typegroup + "
     "SAPClient cıplak 3 metot + 6 cıplak-session betik (parti: tek kotu ad -> hicbir satir) ad kapisi TEK "
     "kaynak push_ad_alani_hatasi; red -> SIFIR session olayi / istemci kurulmaz; URL->ad kahini "
     "get_object_url gidis-donusu; yaratma akisi kilidi gecer (L11y); PR #466 kapisi: msag --verify-only --delete (B4vd) + bactivate/pbactivate aktive edilen BDEF (B6c/B6d/B6p) + lock_object_with_retry red yukselir (L14) + projeksiyon adi davranissal (B6p/B6n namespace `_I_`); aktivasyon da yazmadir (2026-11-30): lib activate_object + toplu faz (ioc) + syntax_check_via_activation + SAPClient activate_object/syntax_check + activate_object.py/syntax_check.py CLI + create_rap_service activate/activate_and_verify (L15-L17/S5-S7/B7-B8/R1-R2) + sozdizimi_sebep ad_kapisi (S7s); taban 09f8259 45/102; 50 mutasyon"),
]


# =============================================================================
# DOSYA → FIXTURE HARİTASI (`--degisen` iş-özel seçim modu, 2026-08-13)
#
# NEDEN: süite 12 → 112+ kontrole büyüdü (ölçüldü 2026-08-13: TAM koşum 169,7 sn /
# 113 vektör). İnfra-expert bir fix-seansında B0'ı 2× koşuyordu (~6 dk sabit vergi),
# üstelik CI aynı süiteyi zaten TAM koşuyor. Bu mod **ARA adımların** vergisini düşürür;
# sigortayı KALDIRMAZ: lider merge-öncesi 1× TAM + CI TAM (bkz.
# `playbook/howto-infra-fix-proseduru.md` ADIM-3 · `governance/infra-test-recipes.md` B0).
#
# SÖZLEŞME (fail-closed):
#   · Harita AÇIK sabittir — fixture docstring'lerinden ÜRETİLMEZ. (Üretilen harita
#     bayatladığında bayatlığı görünmez olur; açık tablo en azından okunabilir.)
#   · Verilen dosyalardan BİRİ bile haritada yoksa → TAM süite + GÖRÜNÜR satır.
#     Sessiz daraltma ASLA.
#   · Birden çok desen eşleşirse BİRLEŞİM koşulur (yön daima genişletme).
#   · TAM koşumda `harita_tamlik()` bir vektör olarak koşar: haritada hiç anılmayan
#     fixture varsa süite FAIL verir (yeni fixture + güncellenmemiş harita = sessizce
#     kapsam dışı kalmasın). Yeni gate DEĞİL — mevcut süitenin içinde bir vektör.
#
# BİRİM KİMLİKLERİ: `V:<validator>` (bölüm-1 bad/good çifti) · `O:<fixture>`
# (OZEL_TESTLER) · `R:<AV-nn>` (bölüm-2 regresyon) · `G` (bölüm-3 guard korpusu) ·
# `TAM` (özel: tam süite).
#
# ⚠ Harita "hangi fixture bu dosyaya BAKIYOR" sorusunun cevabıdır — kanıtı fixture'ın
# kendi kaynağıdır (import/`spec_from_file_location`/subprocess hedefi), docstring'i
# değil. Yeni bir fixture yazarken buraya SATIR EKLE; unutursan TAM koşum FAIL verir.
# =============================================================================
TAM = "TAM"

HARITA: list[tuple[str, tuple[str, ...], str]] = [
    # ── koşucunun kendisi ───────────────────────────────────────────────────
    ("tests/run_fixture_tests.py", (TAM, "O:b0_secim", "O:suite_ortam_hijyeni",
     "O:conn_kum_sizintisi"),
     "seçim mantığı burada yaşar; koşucu değişince kıyas tabanı TAM olmalı; ayrıca ORTAM "
     "HİJYENİ (kendi ürettiği .conn_adt kalıntısı) bu dosyada yaşar"),
    ("tests/run_guard_fixture_tests.py", ("G",), "guard payload korpusunun koşucusu"),
    ("tests/run_battery.py", ("O:run_battery", "O:olcum_yoklugu_sozlesmesi"),
     "batarya aracı: kip keşfi + sonuç sınıflaması burada yaşar. ⛔ Bu araç KAPI DEĞİL; "
     "TAM süitin yerine GEÇMEZ — koşucunun kendisi (`run_fixture_tests.py`) değişmediği "
     "sürece kıyas tabanı TAM olmak zorunda değil, kendi korpusu yeter"),
    # Q354 (2026-09-26): AYRI satır — üstteki koşucu satırının kümesi büyütülmedi
    # (b0_secim F3 çapası: koşucu değişince karar TAM kalır; birleşim yine TAM'dır).
    ("tests/run_fixture_tests.py", ("O:parca_tamlik",),
     "--parca / --parca-birlestir / ATLA özet ayrıştırıcısı burada yaşar"),
    ("tests/fixture_sure_agirlik.json", ("O:parca_tamlik",),
     "parçalama ağırlıkları: yalnız DENGEYİ etkiler, kapsamı değil (tamlık evrenden ölçülür)"),
    (".github/workflows/core-ci.yml", ("O:parca_tamlik",),
     "matris parçaları + `gates` toplayıcısının `--parca-birlestir` çağrısı"),
    (".github/workflows/core-ci.yml", ("O:bsp_adi_namespace", "O:ui_dogrulama_satir_sonu_kacis", "O:pbe_ui"),
     "fixture işlerinin `pip install` satırı: PyYAML (BSP adı ayrıştırıcı yedeği; PR #445 3. kapı). "
     "pbe_ui da bağlı: sentetik ui5-deploy.yaml'ın BSP adı (`deploy_yaml`) bu ayrıştırıcıdan çözülür (4. kapı Ö4)"),
    ("scripts/hooks/post_tool_failure.py",
     ("O:post_tool_failure_bash", "O:atc_p1_sonuc", "O:negatif_test_harness"),
     "patinaj-kesici hook: ATEŞLEME + SESSİZLİK değişmezleri (Bash + MCP dalları) + "
     "ATC P1 SONUÇ ekseni (yapısal alan tetiği, `policy` taşınır) + parse-fail sözleşmesi "
     "(hook stdin'i HAM byte okur → UTF-8; o sözleşme negatif_test_harness'ta yaşar)"),
    ("scripts/validators/check_hook_injected_paths.py",
     ("O:hook_bash_ve_stderr_kapsami", "O:olcum_yoklugu_sozlesmesi"),
     "C-HOOK-01 kapsami: additionalContext + STDERR nudge'lari (POZITIF KONTROL M4) + "
     "payda-0 fail-closed sozlesmesi (Q254)"),
    # 2026-09-04: bu dosya HARITA'da HIC YOKTU — degisikligi hicbir korpusa
    # baglanmiyordu (Q232 tam da bu dosyada yasadi ve TAM suite'e dusuyordu).
    ("scripts/check_ui_odata_refs.py", ("O:olcum_yoklugu_sozlesmesi", "O:ui_odata_refs_kapsami"),
     "UI OData referans araci: KAPSAM kapisi (cozulmeyen --app / 0 dosya) + desen kapsami "
     "(tek/cift tirnak sinifi, degisken yolu, bos eksen OLCULMEDI — Q284) burada yasar"),
    ("scripts/hooks/post_validate.py", ("O:fs_docstd", "O:negatif_test_harness",
                                        "O:hook_bash_ve_stderr_kapsami",
                                        "O:bos_seans_markeri"),
     "doc-fs dalı (OKU-işaretçisi + gate özeti) + komşu dalların regresyonu + parse-fail sözleşmesi"),
    ("scripts/hooks/watchdog_launch.py",
     ("O:prior_art_kb01", "O:negatif_test_harness", "O:sablon_zorunlu_maddeler"),
     "KB-01 prior-art ekseni + brifing-lint regresyonu + parse-fail sözleşmesi + "
     "ENGELLENİRSEN ekseni (dar tutuldu: ölçülmüş %18,4 kapsam / %16,0 ateşleme; "
     "ham 'madde var mı' %86,7 ateşleyip uyarı körlüğü üretirdi)"),
    # sap_worktype_hint.py HARITA'da HIC YOKTU (2026-08-22, Q5 turu bulgusu — `team_setup.py`
    # ile ayni sinif): degisikligi hicbir korpusa eslesmiyordu, tazelik kapisi KORDU.
    ("scripts/hooks/sap_worktype_hint.py",
     ("O:worktype_alt_tur", "O:negatif_test_harness", "O:bos_seans_markeri"),
     "ALT-TUR ekseni (artefaktin kendi bildiriminden recete BOLUMU) + obje-tipi -> checklist "
     "taban satiri + andigi recete yollarinin TAZELIGI; parse-fail sozlesmesi komsu korpusta"),
    # Recete BASLIKLARI eslesme sozlugudur (ayri sozluk YOK): baslik metni degisirse
    # `_alt_tur` sessizce susar ya da baska bolume kayar.
    ("playbook/adt-cds.md", ("O:worktype_alt_tur",),
     "§ABSTRACT ENTITY basligi ALT-TUR eslesmesinin TEK kaynagi (kopya sozluk yok)"),
    ("scripts/foreign_project_audit.py", ("O:yabanci_proje_json_kacisi",),
     "hook/MCP komut ayiklamasi: JSON kacisi + liste ogeleri + parse-fail gorunurlugu"),
    # ⛔ ORTAK KATMAN: bu dosya ALTI validator'ün tarama davranışını taşır. Değişirse
    #    altısının korpusu da koşmalı — tek fixture "yeşil" derse diğer beş sessizce kayar
    #    (2026-08-28 B2 turu; `scripts/utils/kapsam.py` ile aynı sınıf bağımlılık).
    ("scripts/utils/kaynak_tarama.py",
     ("O:rap_commit_ifade_kapsami", "O:amdp_satir_sonu_yorumu", "O:cds_uzanti_kapsami",
      "O:filtre_yorum_ve_tirnak", "O:ui5_blok_yorumu", "O:imza_cok_satirli_type_c",
      "O:ui5_t1_tirnak_sinifi"),
     "ABAP/JS normalize edilmiş tarama: yorum-durumu + literal-durumu + mantıksal metin; "
     "TÜKETİCİLERİN HEPSİ ölçülür (ui5_t1_tirnak_sinifi = komşu regresyon kapısı)"),
    # 2026-09-04: ikinci tuketici eklendi — `check_ui_odata_refs` de artik `kapsam_eki`ye
    # baglidir (Q232). Modul degisirse HER IKI korpus kosmali; tek fixture "yesil" derse
    # oteki sessizce kayar (yukaridaki `kaynak_tarama` ile ayni sinif bagimlilik).
    ("scripts/utils/kapsam.py", ("O:validator_kapsam_paydasi", "O:olcum_yoklugu_sozlesmesi"),
     "12 validator'un ORTAK payda sozlesmesi; SINIR: 0 dosya FAIL URETMEZ (X1/M3)"),
    # K2 (2026-10-03): kimlik tekilligi. X1 vektoru GERCEK dokumanlari tarar (fix sonrasi
    # agac temiz) ⇒ tanim tasiyan dosyalar da bu korpusa baglanir. Dokuman satirlari ust
    # `playbook/**` · `governance/**` glob'larıyla BIRLESIR (yon daima genisletme).
    ("scripts/validators/check_id_uniqueness.py", ("O:id_tekilligi",),
     "CORE-08 dedektoru: aile tablosu + kok onceligi + OLCULEMEDI (rc 2) burada yasar"),
    ("governance/infra-test-recipes.md", ("O:id_tekilligi",), "B-no tanimlari (X1)"),
    ("playbook/checklists/*.md", ("O:id_tekilligi",), "checklist kimlik tanimlari (X1)"),
    # Ortak checklist programi (2026-10-18): map + checklist kimlikleri (--harita-denetim H1) +
    # program YENIDEN YAZMADAN cagirdigi validator ic adlari (`_T1_PATTERNS`, `scan_text` …) —
    # bunlardan biri yeniden adlandirilirsa kontrol COKER → ÖLÇÜLEMEDİ (sessiz PASS degil) ama
    # A vektoru duser; bu satirlar o kirilmayi DEGISEN-kipinde de gorunur kilar.
    ("scripts/validators/checklist_check.py", ("O:checklist_check",),
     "madde kontrolleri + degerlendirme + --verify-report + exit sozlesmesi"),
    ("playbook/checklists/checklist-map.yaml", ("O:checklist_check",), "madde -> kontrol eslemesi"),
    ("playbook/checklists/*.md", ("O:checklist_check",), "checklist kimlikleri (H1: map <-> checklist)"),
    ("scripts/utils/kaynak_tarama.py", ("O:checklist_check",), "js_kod / abap_kod / AMDP araliklari"),
    ("scripts/build_doc_pdf.py", ("O:checklist_check",), "slug_tr (DOC-KD-16 md capasi)"),
    ("governance/reference/released_successors.json", ("O:checklist_check",), "BE-03 halef haritasi"),
    ("scripts/validators/check_released_objects.py", ("O:checklist_check",), "BE-03"),
    ("scripts/validators/check_decimal_write_to.py", ("O:checklist_check",), "BE-04"),
    ("scripts/validators/check_method_param_type_c.py", ("O:checklist_check",), "BE-10a"),
    ("scripts/validators/check_audit_fields_autofill.py", ("O:checklist_check",), "BE-11"),
    ("scripts/validators/check_rap_byassoc_keys_only.py", ("O:checklist_check",), "BE-20 ipucu"),
    ("scripts/validators/check_no_rap_commit.py", ("O:checklist_check",), "BE-26"),
    ("scripts/validators/check_amdp_comment_apostrophe.py", ("O:checklist_check",), "BE-28 (c)"),
    ("scripts/validators/check_package_naming.py", ("O:checklist_check",), "BE-49"),
    ("scripts/validators/check_cds_srvd_comment_syntax.py", ("O:checklist_check",), "BE-61"),
    ("scripts/validators/check_bdef_backtick.py", ("O:checklist_check",), "BE-62"),
    ("scripts/validators/check_ui5_freestyle_traps.py", ("O:checklist_check",), "FE-01 / FE-07 / FE-33"),
    ("scripts/validators/check_list_view_grid.py", ("O:checklist_check",), "FE-13"),
    ("scripts/validators/check_filter_search_pattern.py", ("O:checklist_check",), "FE-32"),
    ("scripts/validators/check_kd_no_raw_mermaid.py", ("O:checklist_check",), "DOC-KD-15"),
    ("scripts/validators/check_docu_itf_line_width.py", ("O:checklist_check",), "DOC-KD-13"),
    ("scripts/validators/check_fs_no_analysis_log.py", ("O:checklist_check",), "DOC-FS-05 / FS-06a"),
    ("scripts/validators/check_table_field_drop.py", ("O:checklist_check",),
     "BE-16 (subprocess; B4 `measured=false` -> OLCULEMEDI · B5/B6 sahte ADT ucuyla rc 0 -> PASS / rc 1 -> FAIL)"),
    ("playbook/lessons-learned.md", ("O:id_tekilligi",), "PATTERN # tanimlari (X1)"),
    ("governance/decisions/*.md", ("O:id_tekilligi",), "ADR numaralari (X1)"),
    ("scripts/validators/check_console_utf8.py", ("O:console_utf8_kok_izolasyonu",),
     "kok cozumlemesi (--kok > IX_CORE_ROOT > __file__); SINIR: varsayilan PROJE kokune KAYMAZ"),
    ("tests/fixtures/conn_yazici_encoding/run.py", ("O:conn_kum_sizintisi",),
     "bu fixture .conn_adt YAZAR: kum izolasyonu + KUM-DISI capasi burada yasar"),
    ("mcp_servers/sap_adt/_profile.py", ("O:mcp_profil_aktivasyon_offline",),
     "fail-closed cebiri (profil None/enum-disi -> hicbir tool) offline olculur"),
    ("scripts/ui-smoke/run_ui_smoke.py", ("O:conn_adt_proje_koku", "O:ui_smoke_sapsiz"),
     "proje-kokU cozumlemesi + lockout-safe on-dogrulama (SAP'siz sahte sunucu)"),
    ("scripts/validators/check_abaplint.py", ("O:abaplint_failopen",),
     "fail-open kilidi: 'ölçemedim' ile 'temiz' AYNI çıkışa düşmemeli (özet satırı zorunlu kanıt)"),
    ("scripts/abaplint/abaplint.json", ("O:abaplint_failopen",),
     "config kapsamı değişirse 'M file(s) analyzed' ölçütü de etkilenir"),
    ("scripts/validators/check_standard_table_fields.py", ("O:std_tablo_include_kapsami",),
     "INCLUDE_LINE kapsamı: DDL kısıt-ekli include görülmeli; desen genişlerse "
     "düzyazı/klasik-ABAP INCLUDE yanlış-pozitifi geri gelir (124 eşleşme ölçüldü)"),

    # ── bölüm-1 validator bad/good çiftleri ─────────────────────────────────
    ("scripts/validators/check_audit_fields_autofill.py", ("O:validator_kapsam_paydasi",),
     "K1 ortak payda sözleşmesi bu dosyada kablolu (taranan dosya sayısı)"),
    ("scripts/validators/check_rap_byassoc_keys_only.py",
     ("O:validator_kapsam_paydasi", "O:byassoc_advisory"),
     "K1 ortak payda sözleşmesi + advisory/opt-in exit sözleşmesi bu dosyada kablolu"),
    ("scripts/validators/check_rule_gate_coverage.py",
     ("O:byassoc_advisory", "O:hook_gate_coverage"),
     "GATE-SEVERITY okuması + `N iddia (B bloklayıcı · A advisory)` özeti burada; "
     "hook katmanı (MISSING/ORPHAN/UNDECLARED) + `# ENFORCES:` çapası da bu dosyada"),
    # team_setup.py HARITA'da HIC YOKTU (2026-08-22 bulgusu): degisikligi hicbir korpusa
    # eslesmiyordu -> tazelik kapisi bu dosyada KORDU.
    ("scripts/team_setup.py", ("O:shim_tazeleme", "O:overlay_materyalize_atomik",
                              "O:worktree_yasam_dongusu", "O:team_setup_hook_kablolama",
                              "O:core_fiziksel_kopya", "O:mcp_import_denetimi",
                              "O:team_setup_sablon_sapmasi", "O:team_setup_gitignore_blok"),
     "shim tazeleme yolu + `dosya_tamamla` idempotansi burada yasar; varsayilanin "
     "degismedigi YALNIZ bu korpusta olculur. `junctions()` tip-basina yalitimi "
     "(Q30: tek tipteki istisna kurulumun kalan 5 adimini atliyordu) atomik korpusta. "
     "E-05: `junctions()` FALSE dondugunde git-hook kablolamasinin YINE DE kosmasi "
     "(ve hatanin yutulMAmasi) team_setup_hook_kablolama korpusunda olculur"),
    # init_project.py HARITA'da HIC YOKTU (2026-09-02, Q213+Q241 turu — `team_setup.py` ile
    # ayni sinif): jeneratorun urettigi ISKELET hicbir korpusa eslesmiyordu, o yuzden
    # "bugun kossa GECEN bir proje uretir mi?" sorusunu yalniz elle template-provasi
    # yanitliyordu (ve iki tur ust uste kacirildi: C-HOOK-01 FAIL'i + dar sir kilidi).
    ("scripts/init_project.py", ("O:init_project_iskelet", "O:gitignore_tam_satir",
                                 "O:precommit_kopya_surum_esligi", "O:mcp_import_denetimi",
                                 "O:team_setup_gitignore_blok", "O:guard_check_adlari"),
     "uretilen iskeletin KAPIDAN gecmesi (C-HOOK-01 kuyruk tohumu) + `.gitignore` sablonunun "
     "sir kilidi/FP dengesi burada yasar; kanonik kilit satirlarinin TAM-SATIR okunmasi "
     "komsu korpusta (gitignore_tam_satir KANONIK bloguyla ayni sablonu tarif eder). "
     "UCUNCUSU (Q245) DOGUM YUZEYI: `uret(... 'pre-commit', precommit, a.force)` cagrisi "
     "kalkarsa/degisirse kopya sablonla bayt-es olmaz — `uret()` mevcut dosyayi ATLAR, "
     "bu yuzden sapma yalniz DOGUMDA kapatilabilir"),
    ("scripts/validators/check_settings_template_sync.py", ("O:hook_gate_coverage",),
     "kablolama okuyucusu (`_kablolu_hooklar`) buradan IMPORT ediliyor — imza değişirse "
     "coverage-gate'in hook ORPHAN dalı sessizce ölür (kopya YOK, tek kaynak)"),
    ("scripts/validators/check_bdef_backtick.py", ("V:check_bdef_backtick", "O:validator_kapsam_paydasi"), "G1 çifti"),
    ("scripts/validators/check_cds_srvd_comment_syntax.py",
     ("V:check_cds_srvd_comment_syntax", "O:validator_kapsam_paydasi",
      "O:cds_uzanti_kapsami"),
     "G1 çifti + uzantı ailesi korpusu (.ddls/.asddls/.ddl aynı gate'te yaşar)"),
    ("scripts/validators/check_list_view_grid.py", ("V:check_list_view_grid", "O:validator_kapsam_paydasi"), "G1 çifti"),
    ("scripts/validators/check_ui5_freestyle_traps.py",
     ("V:check_ui5_freestyle_traps", "O:validator_kapsam_paydasi", "O:ui5_t1_tirnak_sinifi",
      "O:ui5_blok_yorumu", "O:ui5_xml_yorumu", "O:ui5_kutuphane"),
     "G1 çifti + T1 tırnak-sınıfı korpusu + blok-yorumu FP korpusu (üçü de AYNI T1 "
     "desenlerini ölçer: desen/tarama-katmanı ayrımı ancak birlikte kanıtlanır) + XML "
     "yorum maskesi korpusu (T2/T3/T4, Q386)"),
    ("scripts/validators/check_filter_search_pattern.py",
     ("V:check_filter_search_pattern", "O:validator_kapsam_paydasi",
      "O:filtre_yorum_ve_tirnak", "O:ui5_kutuphane"),
     "G1 çifti + anahtar-yazımı/blok-yorumu korpusu (BLOCKER dalı burada ölçülür)"),
    ("scripts/validators/check_decimal_write_to.py", ("V:check_decimal_write_to", "O:validator_kapsam_paydasi"), "G1 çifti"),
    ("scripts/validators/check_method_param_type_c.py",
     ("V:check_method_param_type_c", "O:validator_kapsam_paydasi",
      "O:imza_cok_satirli_type_c"),
     "G1 çifti + çok-satırlı imza korpusu (blok birleştirmenin SINIRI orada yaşar)"),
    ("scripts/validators/check_no_rap_commit.py",
     ("V:check_no_rap_commit", "O:validator_kapsam_paydasi",
      "O:rap_commit_ifade_kapsami"),
     "G1 çifti + ifade-kapsamı/literal-durumu korpusu (İFADE ve KİMLİK kümelerinin AYRI "
     "normalize edildiği yapısal çapa orada)"),
    ("scripts/validators/check_dtel_creation_labels.py", ("V:check_dtel_creation_labels",),
     "DTEL yaratma CSV'si: 4 label + description doluluk + uzunluk + domain bağı (ADR 0005-D)"),
    ("scripts/validators/check_cds_qty_in_expression.py", ("O:cds_qty_in_expression",),
     "FP tuzakları (düz cast · `case` yüklemi · birim alanı) korpusla ölçüldü; kapsam daraltması burada yaşar"),
    ("scripts/ix_doctor.py", ("O:ix_doctor_kablolama", "O:d7_drift_imzasi", "O:core_fiziksel_kopya",
                              "O:mcp_import_denetimi", "O:ix_doctor_repo_mode",
                              "O:ix_doctor_ps_politika", "O:ix_doctor_surum_yorumlayici",
                              "O:ix_doctor_memory_git"),
     "korunan tool kümesi pre_tool_guard AST'inden TÜRETİLİR (elle kopya bayatladı: 6 vs 16) "
     "+ türetme kırılırsa PASS DEĞİL 'ÖLÇÜLEMEDİ'; D7 kolunun ölçütü ise `session_start` ile "
     "ORTAK tanımdan gelir (Q212 — kopya-tanım ayrışması bu korpusta çapalı); K5 import satırı "
     "(Q335) · K3 repo_mode LITE SKIP sınırı (Q336) · K1 1e PowerShell politikası (Q339) · "
     "K1 1f/1g Claude Code sürümü + hook yorumlayıcısı (Q365①)"),
    ("scripts/utils/mcp_import_denetimi.py", ("O:mcp_import_denetimi",),
     "MCP import denetiminin TEK KAYNAĞI (team_setup smoke + ix_doctor K5 ortak; Q335); ortamı "
     "`.mcp.json` sap-adt env'inden, yoksa `init_project.py::MCP_JSON`'dan türetir"),
    ("mcp_servers/sap_adt/requirements.txt", ("O:mcp_import_denetimi",),
     "`mcp<2` üst sınırı (Q335 M1 vektörü)"),
    ("scripts/hooks/pre_tool_guard.py", ("O:ix_doctor_kablolama",),
     "bu dosyanın tool kümesi ix_doctor kablolama kontrolünün PAYDASIDIR (türetilir)"),
    ("scripts/validators/check_amdp_comment_apostrophe.py",
     ("V:check_amdp_comment_apostrophe", "O:validator_kapsam_paydasi",
      "O:amdp_satir_sonu_yorumu"),
     "G1 çifti + satır-sonu `--` korpusu (eski satır-başı deseninin DEĞİŞMEDİĞİ çapası orada)"),
    ("scripts/validators/check_kd_no_raw_mermaid.py", ("V:check_kd_no_raw_mermaid", "O:validator_kapsam_paydasi"), "G1 çifti"),
    ("scripts/validators/check_fs_no_analysis_log.py", ("O:fs_docstd",),
     "DOC-FS-05/06a sayacı: yakalama + kimlik-satırı FP çapaları (fixture kendi sandbox'ını kurar)"),
    ("scripts/validators/check_fm_signature_doc_sync.py", ("O:fm_imza_doc_sync",),
     "imza ayrıştırma + EKSİK/HAYALET + ÖLÇÜLEMEDİ ayrımı (fixture kendi sandbox'ını kurar)"),
    ("playbook/howto-dynpro-gui-status-generation.md", ("O:fm_imza_doc_sync",),
     "kılavuzun FM-IMZA bloğu gate'in girdisidir; blok bozulursa gate ÖLÇÜLEMEDİ vermeli"),
    ("playbook/adt-fugr-functions.md", ("O:fm_imza_doc_sync",),
     "§6 imza bloğu aynı gate'in ikinci belgesidir"),
    ("scripts/validators/check_package_rules_naming_standard.py", ("O:rules_naming_standard",),
     "naming tablosu ↔ şablon: yakalama + ALT KÜME/PKG_NOZ sessizliği + KAPSAM SIFIR/ÖLÇÜLEMEDİ"),
    # 2026-10-18: paket keşfi (`find_packages`) naming kapısıyla ORTAK; kardeşin kök-yok /
    # 0-paket / eksik-.rules.md dalları aynı korpusun V17–V19'unda.
    ("scripts/validators/check_package_rules_present.py", ("O:rules_naming_standard",),
     "`find_packages` naming kapısının paket keşfidir + kardeş kök-yok/KAPSAM SIFIR dalları"),
    # 2026-10-18: SAP kaynak uzantıları TEK KAYNAK (source_drift.SOURCE_EXTENSIONS bu tuple'dır;
    # init_project `.gitattributes` LF bloğunu bundan üretir; izole core iskeletleri utils'i kopyalar).
    ("scripts/utils/sap_kaynak_uzantilari.py",
     ("O:init_project_iskelet", "O:pbe_kapsam", "O:pbe_ui", "O:precommit_kopya_surum_esligi"),
     "SAP kaynak uzantıları tek kaynak: `.gitattributes` LF etkisi (E1/E4) + drift kapısı "
     "uzantı→tip tamlığı (pbe_kapsam L3a) + izole iskeletlerde import"),
    # AYRI satırlar (mevcut şablon/bootstrap satırlarının kümesi büyütülmedi): kapı haritayı
    # şablondan OKUR ve yer tutucuları bootstrap'in kendi fonksiyonlarıyla çözer.
    ("templates/new-package/.rules.md.tmpl", ("O:rules_naming_standard",),
     "naming kapısının kanonik kaynağı bu şablonun naming tablosudur"),
    ("scripts/bootstrap_package.py", ("O:rules_naming_standard",),
     "naming kapısı `pkg_noz_turet`/`substitute`'u buradan import eder"),
    # AYRI satırlar (2026-12-05 K7): şablon çıktısının göreli linkleri — bootstrap'ın yazdığı derinliğe göre çözülür.
    # `templates/new-package/**` joker satırı BİLEREK YOK: şablonu bootstrap/init_project üzerinden dolaylı okuyan
    # koşucular çok (≥15) ⇒ diğer şablon dosyaları bilinmeyen dosya olarak TAM süite düşer (fail-closed, K7 bug-gate F1).
    # Yalnız zaten daraltılmış `.rules.md.tmpl`'e link + bootstrap koşucuları eklenir.
    ("templates/new-package/.rules.md.tmpl", ("O:yeni_paket_sablon_linkleri", "O:bootstrap_modul_klasoru"),
     "bu şablon dosyası daraltılmış (naming satırları); link + bootstrap kopyası da ölçülür"),
    ("scripts/bootstrap_package.py", ("O:yeni_paket_sablon_linkleri", "O:bootstrap_modul_klasoru"),
     "çıktı derinliği `<source_root>/<MODÜL>/<PAKET>/` linklerin ölçüsüdür"),
    ("scripts/doc_equivalence_check.py", ("O:fs_docstd",),
     "DOC-FS-07 denklik ölçümü: kayıplı/kayıpsız çift + TR harf katlaması FP çapası"),

    # ── validator ailesi: kendi koşucusunu taşıyan korpuslar ────────────────
    ("scripts/validators/check_cds_currency_reference.py",
     ("O:cds_curr_satir_yorumu", "O:cds_curr_kaynak_tipi", "O:populate_tables_unit_kind",
      "O:cds_curr_eksik_annotation", "O:cds_curr_referans_tipi"),
     "V1 korpusu bu validator'ı import eder; Issue #399 korpusu referans alanının üç "
     "durumunu (alan yok / tip sözlük dışı / başka tablo) + gerçek run_review girişini ölçer; V2 korpusu CLI'yi subprocess ile koşup "
     "KAYNAK-TİPİ tespitini + çıkış-kodu sözleşmesini (0/1/2) ölçer; B-13 korpusu ise "
     "ÜRETİCİ↔DENETÇİ mutabakatını ölçer (ikisi aynı DTEL sözlüğünü kullanır); "
     "DERİNLİK korpusu EKSİK annotation'ı + yeşilin PAYDASINI + WARNING şiddetini ölçer "
     "ve (2026-09-04) çok-satırlı ifade + `union` miras kuralının YANLIŞ-POZİTİF sınırını çivilller"),
    # 2026-08-27: iki dosya da HARITA'da HIC YOKTU — degisiklikleri hicbir korpusa
    # eslesmiyordu (tazelik kapisi kordu) ve zaten hic fixture'lari yoktu.
    ("scripts/populate_cds_views.py",
     ("O:cds_paket_kapsami", "O:push_atlandi_ve_kaynak_izi"),
     "namespace-gate prefix'i PAKET ADINDAN turetilir (config yalniz fallback): "
     "capraz-paket reddi + config-disi paket + fail-safe; RAP dali ve 14-char siniri "
     "FP capasi olarak ayni korpusta. 2026-09-09 (Q268): AYRICA sonuc kovalari — "
     "`atlandi` basariya KARISMAZ, ozet ayri sayar, cikis kodu politikasi olculur"),
    ("scripts/td_spec_check.py", ("O:cds_paket_kapsami",),
     "spec yol-kesfi: iki seviye (<modul>/<paket>) + ref_docs/ adayi + active_package "
     "onceligi; duz yapi ve modul-seviyesi adaylari GERIYE-UYUM capasi"),
    ("scripts/populate_tables.py",
     ("O:populate_tables_unit_kind", "O:ddic_aktivasyon_notu",
      "O:populate_ddic_fail_closed"),
     "B-13/B-9/B-14: unit_kind kararı + CSV kolon sözleşmesi; ayrıca kapanış notunun "
     "KABLOLAMASI (AST); ayrıca satır-içi boş alan guard'ları (`description` BİLEREK "
     "dışarıda — 175/359 canlı satır boş) + `table_exists` üç-değerli sondası"),
    ("scripts/populate_message_class.py", ("O:msgtext_uzunluk_guard", "O:msag_mesaj_silme"),
     "T100-TEXT (CHAR 73) fail-closed guard'ı: tespit + tamlık + eşik değişmezleri; "
     "korpus GERÇEK giriş noktasından (main --dry-run) da koşar; --delete kipi: "
     "korumalar + önce/sonra kapısı sahte ADT sunucusuna karşı (noop/fazla/değiştir)"),
    ("scripts/utils/ddic_aktivasyon.py", ("O:ddic_aktivasyon_notu",),
     "'işlendi ≠ aktif' kapanış notunun TEK KAYNAĞI: metin + C-ENC-01 (saf ASCII) + "
     "activate_object `--type` sözleşmesi"),
    ("scripts/populate_domains.py",
     ("O:ddic_aktivasyon_notu", "O:populate_ddic_fail_closed"),
     "kapanış notunun KABLOLAMASI (AST: main içinde + dry-run dalı dışında); ayrıca "
     "CSV normalizasyon guard'ları (ham alan) + üç-değerli varlık sondası"),
    ("scripts/populate_dataelements.py",
     ("O:ddic_aktivasyon_notu", "O:populate_ddic_fail_closed"),
     "kapanış notunun KABLOLAMASI (AST: main içinde + dry-run dalı dışında); ayrıca "
     "label/description/type_kind fail-closed guard'ları ve ÜRETİCİ↔DENETÇİ "
     "mutabakatı (`check_dtel_creation_labels` ile AYNI karar)"),
    ("scripts/activate_object.py", ("O:ddic_aktivasyon_notu",),
     "TÜKETİCİ sözleşmesi: `--type` choices değişirse notun bastığı komut geçersizleşir"),
    ("scripts/run_pretty_printer.py", ("O:cikti_iddiasi_durustlugu",),
     "çıktı SUNUCU YAZMASI iddia etmez ('applied to' yasağı) + YAZMA-çağrısı-yok yapısal çapası"),
    ("scripts/sap_sync_pull.py", ("O:cikti_iddiasi_durustlugu", "O:damga_yarisi",
                                  "O:bos_seans_markeri"),
     "sınıf alt-include'ı çekilemezse 'ÇEKİLMEDİ' + damga YOK (Q352'den beri kendi ucundan "
     "çekilir); damga anahtarı source_drift'ten (tek kaynak) + seans-tazelik damgasının EŞZAMANLI YAZIM sözleşmesi (kilit + atomik "
     "`os.replace` + görünür kilit uyarısı) `damga_yarisi`da yaşar"),
    ("scripts/hooks/pull_before_edit.py", ("O:damga_yarisi",),
     "damga store'unun TÜKETİCİSİ: `_is_fresh` okuma sözleşmesi yazıcıyla birlikte ölçülür "
     "(3. bağlam vektörü) — biri değişirse diğeri sessizce boşalır"),
    ("scripts/source_drift.py", ("O:cikti_iddiasi_durustlugu",),
     "`tazelik_anahtari` TEK KAYNAK: sap_sync_pull damgayı bu fonksiyonla yazar"),
    ("mcp_servers/sap_adt/tools/query.py",
     ("O:transport_sifir_kaniti", "O:dogrulama_kosamadi"),
     "`adt_transport_list` sıfır-kanıtı sözleşmesi (zero_verified/zero_notice) + docstring'in "
     "çürütülmüş rehberliği taşımaması"),
    ("claude/git-hooks/pre-commit.template",
     ("O:precommit_junction_failclosed", "O:precommit_coreleak_failclosed",
      "O:precommit_kopya_surum_esligi", "O:run_all_ozet_kipi", "O:d7_drift_imzasi"),
     "İKİ AYRI fail-open ekseni, İKİ AYRI korpus — biri diğerini KAPSAMAZ: adım-2 "
     "`core/` çözülemezse validator zinciri atlanmaz (junction) · adım-1 core-sızıntı "
     "kapısının KENDİ `git diff` ölçümü çökerse 'temiz' sayılmaz (Q199①, coreleak). "
     "ÜÇÜNCÜSÜ (Q245) o ikisinin BİRLEŞİMİNİ + şablon→kopya yayılımını ölçer: iki "
     "sertleştirme AYNI ANDA sökülünce (canlı kopyalarda yaşayan sürüm) ne olur. "
     "DÖRDÜNCÜSÜ (Q203) adım-2'nin ÇIKTI KİPİNİ ölçer: `--ozet` bulguyu yutmuyor mu. "
     "BEŞİNCİSİ (Q245②) D7'nin şablon↔proje kopyası kıyasıdır: G-bloğunun sapma vektörü "
     "şablondaki bir `exit 1`i `exit 0`a çevirerek türetilir (şablon o çapayı taşımalı)"),
    ("scripts/validators/run_all_validators.py", ("O:run_all_ozet_kipi",),
     "Q203 çıktı kipleri: bayraksız/--ayrintili BAYT-EŞ format pin'i (CI + post_validate + "
     "ix_doctor bu biçimi okur) + --ozet'in YUTMAMA değişmezleri (FAIL detayı · ÖLÇÜLEMEDİ/"
     "KAPSAM SIFIR satırları stdout+stderr · exit kodu · --strict iletimi)"),
    ("templates/new-package/.rules.md.tmpl", ("O:sablon_zorunlu_maddeler",),
     "DTEL/Domain öneki `_E_`/`_D_` — kaynak otorite `standards/01-naming.md` §4.4.5; "
     "şablon kusuru HER yeni pakete miras kalır"),
    ("scripts/bootstrap_package.py", ("O:sablon_zorunlu_maddeler",),
     "şablonun yer tutucu haritası (Q193② {PKG_NOZ}) — çözülmeyen yer tutucu üretilen "
     ".rules.md'ye harfiyen yazılır; fixture gerçek main()'i koşar"),
    ("standards/01-naming.md", ("O:sablon_zorunlu_maddeler",),
     "§4.4.5 DDIC önek tablosu ŞABLONUN OTORİTESİDİR — korpus önekleri buradan OKUR"),
    ("claude/templates/spawn-brief.md", ("O:sablon_zorunlu_maddeler",),
     "§9 ENGELLENİRSEN zorunlu maddesi (26 dk sessiz-ajan vakası)"),
    ("scripts/validators/check_itg_signoff.py",
     ("O:itg_alan_dolulugu", "O:gevsetme_pozitif_kontrol"),
     "DEĞER-DOLULUĞU zinciri (2026-08-01 sıkılaştırması) + BİÇİM toleransı (2026-08-20 "
     "gevşetmesi); ⛔ ikisi AYRI korpusla ölçülür — tolerans doluluğu ASLA zayıflatmaz"),
    ("scripts/validators/check_fs_no_analysis_log.py",
     ("O:fs_docstd", "O:gevsetme_pozitif_kontrol"),
     "DOC-FS-05/06a desenleri + worktree dışlama (ölçülmüş 87→174 çiftlenmesi); "
     "pozitif kontrol: ana ağaçtaki gerçek ihlal hâlâ yakalanır"),
    ("scripts/behavior_manifest.py", ("O:manifest_secici_onay", "O:core_fiziksel_kopya"),
     "I-1 seçici onay (`--only`) + I-2 worktree/CRLF; İKİ GEVŞETME pozitif kontrollü "
     "(S2/S4 gerçek ihlalin hâlâ yakalandığını kanıtlar)"),
    ("scripts/utils/ddic_semantics.py",
     ("O:populate_tables_unit_kind", "O:cds_curr_satir_yorumu", "O:cds_curr_referans_tipi"),
     "DTEL sözlüğü TEK KAYNAK: hem üretici hem denetçi bu modülü import eder "
     "(Issue #399: yeni CUKY/UNIT üyeleri iki tüketicide de ölçülür)"),
    ("scripts/validators/check_project_root_resolution.py",
     ("O:proje_koku_varyantlari", "O:conn_adt_proje_koku"),
     "V5 yazım-varyantları + CORE-01 dedektörünün ikinci yüzü"),
    ("scripts/validators/check_package_naming.py",
     ("O:paket_uzanti_kapsami", "O:issue391_ns_yaml_yorum"),
     "V2 korpusu + `parse_rules_md`'nin ikinci tüketicisi (namespace kabulü, Issue #391)"),
    ("scripts/validators/check_object_in_correct_pkg.py",
     ("O:paket_uzanti_kapsami", "O:issue391_ns_yaml_yorum"),
     "V2 korpusu (ikinci gate) + namespace'li paket kabulü (Issue #391)"),
    ("scripts/validators/check_core_not_committed.py",
     ("O:gitignore_tam_satir",), "V4 korpusu"),
    ("scripts/validators/check_itg_signoff.py", ("O:itg_alan_dolulugu",), "V3 korpusu"),
    ("scripts/validators/check_instruction_budget.py",
     ("O:instruction_budget",), "C-BUD-01 korpusu"),
    ("scripts/validators/check_memory_index.py",
     ("O:memory_yukleme_butcesi",), "C-MEM-01 korpusu"),
    ("scripts/validators/_gate_status.py", ("O:sap_gate_skip_sozlesmesi",),
     "IX-GATE-STATUS ÜRETİCİ ucunun tek kaynağı (B3-01)"),
    ("scripts/validators/check_struct_field_dtel_active.py", ("O:sap_gate_skip_sozlesmesi",),
     "B3-01 ailesinin başı: bağlantı yok + kısmi körlük dalları"),
    ("scripts/validators/check_struct_field_dtel_active.py", ("O:ddic_builtin_fields",),
     "#406: \"DTEL'siz alan: BAKILMADI\" kapsam beyanı (T1)"),
    ("scripts/validators/check_ddic_builtin_fields.py", ("O:ddic_builtin_fields",),
     "#406: DTEL'siz alan listesi + istisna isareti + KAPSAM beyani"),
    # 2026-11-11 #408 (Q399): AYRI satirlar (paralel turlarla ortak satir duzenlenmesin).
    ("scripts/validators/check_table_field_drop.py", ("O:table_field_drop_tip",),
     "#408: tip TAM metin + fiziksel tip kiyasi (daralma/tur BLOCKER · ayni INFO · genisleme WARNING)"),
    ("scripts/validators/run_review.py", ("O:table_field_drop_tip",),
     "#408: table_update zinciri drop-guard kaydi (R1 sessiz bulgu · R2/R3 FAIL)"),
    ("scripts/validators/checklist_check.py", ("O:table_field_drop_tip",),
     "#408: BE-16 tuketicisi (K1 PASS · K2 OLCULEMEDI · K3 FAIL)"),
    ("scripts/validators/check_sap_active_version.py", ("O:sap_gate_skip_sozlesmesi",),
     "B3-01: BEŞ ayrı ölçmeyen exit-0 yolu"),
    ("scripts/validators/check_sap_active_version.py", ("O:cds_entity_baslik_kardesleri",),
     "#410: ad cikarimi `define root abstract|custom entity`yi tanir"),
    ("scripts/gen_field_table.py", ("O:cds_entity_baslik_kardesleri",),
     "#410: _body custom entity basligini tanir (ad + govde baslangici) · #412: `--` yorumu, "
     "string koruma, bagimliliksiz acilis (G9/G10)"),
    ("scripts/validators/run_review.py",
     ("O:reviewer_skip_sozlesmesi", "O:reviewer_tip_kapsam", "O:sap_gate_skip_sozlesmesi",
      "O:reviewer_uzun_yol_ipucu", "O:checklist_check", "O:ddic_builtin_fields"),
     "SKIP sözleşmesi + push-tipi/reviewer haritası; ayrıca `gate_durum_beyani` "
     "TÜKETİCİ ucu üretici tarafından sap_gate_skip_sozlesmesi V7 ile çağrılır"),

    # ── git-hooks + guard yüzeyi ────────────────────────────────────────────
    ("scripts/git-hooks/core_precommit.py",
     ("O:changelog_gate", "O:sir_gate", "O:changelog_amend", "O:worktree_blocklist",
      "O:genericize_muafiyet_satir_bazli"),
     "pre-commit kontrollerinin dördü de bu dosyayı subprocess ile koşar; muafiyet "
     "mekanizması (satır-bazlı + KAPSAM BEYANI) ayrı korpusta"),
    ("scripts/genericize_common.py",
     ("O:worktree_blocklist", "O:tembel_desen", "R:AV-03", "G",
      "O:genericize_muafiyet_satir_bazli"),
     "kimlik/sızıntı deseni: guard + precommit + blocklist aynı modülü kullanır; tembel "
     "kurulum korpusu da burada. Muafiyet korpusu bu dosyayı KİRLİ bir kopya olarak "
     "stage'ler (tarihi `SCAN_EXEMPT` karşıtlığı) ⇒ içeriği değişince o eksen de ölçülür"),
    ("scripts/hooks/pre_tool_guard.py",
     ("G", "O:negatif_test_harness", "O:tembel_desen"),
     "payload korpusu + parse-fail görünürlüğü + tembel desen-kurulumu"),
    ("scripts/gecici_temizlik.py", ("O:gecici_temizlik",),
     ".tmp temizlik araci: aday olcutu + KORU SINIFLAMA + bag-guvenli silme + izin on kosulu "
     "burada yasar; fixture araci alt surecte (kalkanli) ve gercek komutla kosar"),
    ("scripts/cekirdek_yenilikler.py", ("O:cekirdek_yenilikler",),
     "cekirdek yenilik ozeti: girdi sozlesmesi + diff siniflamasi + sure siniri burada yasar; "
     "session_start bu dosyayi surec icinde yukler"),
    ("scripts/hooks/session_start.py",
     ("O:overlay_oto_tazeleme", "O:negatif_test_harness", "O:worktree_yasam_dongusu",
      "O:session_start_compact_dali", "O:d7_drift_imzasi", "O:core_fiziksel_kopya",
      "O:session_start_origin_geriligi", "O:cekirdek_yenilikler"),
     "oto-tazeleme kablolaması + parse-fail notu + `source` dalı (compact gövdesi ile "
     "startup gövdesinin AYRIŞMASI; startup tarafı BAYT-EŞ kalmalı) + D7 kolunun ölçütü "
     "`ix_doctor` ile ORTAK (Q212)"),
    # Q286 (2026-09-12): uc dosya bu korpusun DENEGIDIR ama haritada yalniz `scripts/hooks/*.py`
    # glob'u (iki hook) vardi, inspector.py HIC YOKTU -> degisiklik bu korpusu secmezdi.
    ("scripts/inspector.py", ("O:core_fiziksel_kopya",),
     "A3 tembel-tetik bulgusu (bilgi degil) + sid filtresi · B5 kopya->kaynak eslemesi claude_overlay'den"),
    ("scripts/hooks/instructions_loaded_log.py", ("O:core_fiziksel_kopya",),
     "C1 `sid=` kolonu: session_start YUKLEME satirinin ve inspector A3'un veri kaynagi"),
    ("scripts/hooks/config_change_guard.py", ("O:core_fiziksel_kopya",),
     "K1 ⚠GEVSETME muafiyetinin runtime bacagi (el degmemis tazeleme exit 0 / elle duzeltme exit 2)"),
    # Q212 (2026-09-09): D7 "sapma" tanımının tek kaynağı. İKİ tüketicisi var ve İKİSİ de
    # ölçülmeli — yalnız bir kapının korpusu seçilseydi ayrışma (bu turun teşhisi) yine
    # görünmezdi. `utils/infra_yuzeyi.py` (Q209) satırıyla AYNI sınıf.
    ("scripts/utils/drift_imzasi.py", ("O:d7_drift_imzasi", "O:team_setup_sablon_sapmasi"),
     "D7 imzası + ÇİFT LİSTESİ (`D7_CIFTLERI`, Q245②) tek-kaynak: `session_start` (hook) + "
     "`ix_doctor` (CLI) aynı normalizasyonu ve aynı çiftleri okur; kopya-tanım drift'i, "
     "çift-başına onarım metni ve 'ÖLÇÜLEMEDİ != TEMİZ' sözleşmesi bu korpusta çapalı"),
    ("scripts/build_recall_index.py", ("O:recall_index_ozetsiz",),
     "MEMORY.md ayrıştırma sözleşmesi: özetsiz satır → frontmatter `description` + "
     "satır-atlamalı kirlenme + 'kaynak yoksa UYDURMA yok' değişmezi"),
    # Q289 (2026-09-12): builder'ın `indeks_hublari`/`metin_linkleri`/`_satir_linkleri`
    # tanımı seed_memory'nin "indekste var" kümesidir — builder değişince seed korpusu da koşmalı.
    ("scripts/build_recall_index.py", ("O:seed_memory_hub_indeks",),
     "paylaşılan indeks tanımının İKİNCİ tüketicisi: seed_memory `_index_onar`"),
    ("scripts/seed_memory.py", ("O:seed_memory_hub_indeks", "O:proje_slug_tek_kaynak"),
     "indekste-var = MEMORY.md + hub'lar (iki biçim) · yetim 'var' değil · dry-run yazmaz · "
     "slug tek-kaynak çağıranı"),
    ("scripts/hooks/recall_inject.py", ("O:recall_index_ozetsiz", "O:recall_tekrar_bastirma"), "Q287 otomatik tazeleme: YOK/BAYAT → senkron üretim + kilit + status (T* vektörleri) · K1 oturum-içi tekrar bastırma (B* vektörleri); joker satırı negatif_test_harness+hook_gate_coverage'ı ayrıca ekler"),
    # itg_backstop.py HARITA'da HIC YOKTU (2026-09-09, Q253 turu — `sap_worktype_hint`
    # ile ayni sinif): degisikligi yalniz `scripts/hooks/*.py` jokerine dusuyordu, yani
    # ADR 0022 kapisinin KENDI davranisini olcen bir korpus secilemiyordu.
    ("scripts/hooks/itg_backstop.py", ("O:bos_seans_markeri",),
     "oturum kimligi cozulemedigi zaman dedup anahtarinin BOS yazilmasi = kalici "
     "susma; ITG kapisinin ates/sus ayrimi bu korpusta olculur"),
    ("scripts/hooks/intake_triage.py",
     ("O:intake_modul_carpismasi", "O:negatif_test_harness", "O:bos_seans_markeri",
      "O:ajan_mesaji_onek"),
     "modül-ipucu regex'i ↔ metodoloji sözlüğü çarpışması (POZİTİF KONTROL zorunlu: "
     "daraltma gerçek PP/QM talebini hâlâ yakalamalı) + parse-fail sözleşmesi + "
     "ajan mesajı öneki süzgeci (Q-ITG-PEER)"),
    ("scripts/hooks/skill_injector.py", ("O:ajan_mesaji_onek",),
     "ajan mesajı öneki süzgeci — intake_triage ile AYNI sözleşme (kardeş, Q-ITG-PEER)"),
    ("scripts/hooks/*.py", ("O:negatif_test_harness", "O:hook_gate_coverage"),
     "17 hook'un parse-fail sözleşmesi tek korpusta ölçülür + her hook `# ENFORCES:` "
     "beyanı taşımalı ve settings.template.json'a kablolu olmalı (ADR 0019 hook katmanı)"),
    ("scripts/hooks/infra_write_guard.py",
     ("O:infra_write_guard", "O:negatif_test_harness"),
     "kimlik ayrımı + korunan yüzey listesi + fail-closed degrade; parse-fail sözleşmesi"),
    # Q209 (2026-08-29): KOŞUCU yüzeyinin tek kaynağı. İKİ tüketicisi var ve ikisi de
    # ölçülmeli — yalnız guard korpusu seçilseydi nudge kolundaki ayrışma (bu turun
    # teşhisi) yine görünmezdi.
    ("scripts/utils/infra_yuzeyi.py",
     ("O:infra_write_guard", "O:fs_docstd"),
     "koşucu yüzeyi tek-kaynak: BLOK kolu (guard) + NUDGE kolu (post_validate) aynı "
     "deseni okur; kopya-tanım drift'i bu iki korpusta çapalı"),
    ("claude/settings.template.json",
     ("O:infra_write_guard", "O:hook_gate_coverage"),
     "kablolama korpusun K6 vektöründe ölçülür (kod ≠ kablolama); ayrıca bu dosya "
     "coverage-gate'in hook ORPHAN dalının TEK kablolama kaynağıdır"),

    # ── overlay / proje-kurulum yüzeyi ──────────────────────────────────────
    ("scripts/utils/claude_overlay.py",
     ("O:overlay_kiyas_tabani", "O:overlay_oto_tazeleme", "O:overlay_materyalize_atomik",
      "O:team_setup_hook_kablolama", "O:core_fiziksel_kopya"),
     "T2.5 kıyas tabanı + oto-tazeleme + `materyalize` atomikliği (Q30 kayıp vakası); "
     "onay kapısının team_setup kablolamasını düşürMEmesi (E-05)"),
    ("scripts/utils/claude_paths.py", ("O:proje_slug_tek_kaynak",), "slug tek-kaynak korpusu"),
    ("scripts/utils/project_config.py",
     ("R:AV-02", "O:workflow_tetik_dupe", "O:issue391_ns_yaml_yorum"),
     "BOM'lu yaml parse + workflow fixture'ının yaml-lite çözümleyicisi + tırnaklı `#` "
     "yorum ayıklama (Issue #391)"),
    ("mcp_servers/sap_adt/_profile.py", ("R:AV-02",), "AV-02 kablolama ucu (tool yüzeyi)"),

    # ── SAP araç zinciri ────────────────────────────────────────────────────
    ("scripts/sap_adt_lib.py",
     ("O:conn_cift_anahtar", "O:conn_yazici_encoding", "O:dogrulama_kosamadi",
      "O:lock_modification_support", "O:class_include_push",
      "O:sessiz_olumsuzlama_2026_08_10", "O:retry_500_govde",
      "O:transport_gorev_istek_cevrimi", "O:adt_uc_url_cozumu", "O:cds_kaynak_kapisi",
      "O:aktivasyon_govde_hukmu", "O:aciklama_412_retry", "O:mcp_sahte_sonuc_uclusu",
      "O:sorgu_araclari_durustlugu", "O:revizyon_okuma", "O:csrf_tanima_ortak"),
     "on korpus bu modülü import/mutasyon eder (2026-09-03: `set_function_module_source` "
     "LOCK-CORRNR otoritesi + `_verify_and_return_lock` docstring'i · 2026-09-04: "
     "`get_object_source` URL kuruluşu + 404 mesajının obje adı · 2026-09-13 Q277: "
     "`_validate_cds_source` sözcük-dizisi kapısı · 2026-09-13 Q187/Q188/Q231: aktivasyon hükmünün "
     "TEK KAYNAĞI `aktivasyon_govde_hukmu` + worklist sondası + FUGR FF toplu istek · "
     "2026-09-25 Issue #302: `get_object_revisions` okuyamama ≠ sürüm yok)"),
    # 2026-10-03: `adt_sql_query` ayrıntısı (tekrarlanamayan iddialar, D7) docstring'den buraya taşındı.
    ("playbook/adt-mcp.md", ("O:sorgu_basarisizligi_gorunur",),
     "§`adt_sql_query` — ayrıntı: D7 çapası (TEKRARLANAMAYANLAR başlığı) bu dosyada yaşar"),
    # 2026-10-03: AYRI satır; birleşim büyüdü → `b0_secim` P3 pinli sayısı 15→16 BİRLİKTE güncellendi.
    ("scripts/sap_adt_lib.py", ("O:sql_satir_kirma",),
     "`sql_satirlarini_kir` (freestyle 255-satır sınırı) + `run_query` 400 gövdesi kırpılmadan"),
    # 2026-11-08 (#412 düzeltme 2): AYRI satır; populate_cds_views başlık tespiti artık
    # `cds_kod_metni`'ye bağlı → `b0_secim` P3 pinli sayısı 30→31 BİRLİKTE güncellendi.
    ("scripts/sap_adt_lib.py", ("O:cds_paket_kapsami",),
     "`cds_kod_metni` (yorum/string ayıklayıcı) — populate_cds_views RAP başlık tespiti + TD-spec atlaması"),
    # 2026-11-08 (#412 düzeltme 3): AYRI satır; gen_field_table yorum ayıklaması artık
    # `cds_kod_metni(..., string_icerigini_koru=True)` — bu dalı YALNIZ bu korpus koşar.
    # `b0_secim` P3 pinli sayısı 31→32 BİRLİKTE güncellendi.
    ("scripts/sap_adt_lib.py", ("O:cds_entity_baslik_kardesleri",),
     "`cds_kod_metni` `string_icerigini_koru=True` dalı + `--` yorumu — gen_field_table.parse_cds"),
    # 2026-11-08 (#412 düzeltme 4): `cds_kod_metni` gövdesi bağımlılıksız `utils/cds_metin.py`'ye
    # taşındı; `sap_adt_lib` yeniden dışa açar (yukarıdaki üç satır bu yüzden KALIR).
    # `cds_kaynak_kapisi` (`--mutasyon-tire*`) ve `cds_entity_baslik_kardesleri` (`ortak-tiresiz`)
    # yamayı BU dosyaya uygular; `cds_paket_kapsami` davranışı populate üzerinden koşar.
    ("scripts/utils/cds_metin.py",
     ("O:cds_kaynak_kapisi", "O:cds_paket_kapsami", "O:cds_entity_baslik_kardesleri"),
     "`cds_kod_metni` (CDS yorum/string ayıklayıcı, yalnız stdlib) — Q277 kapısı · populate · gen_field_table"),
    # 2026-10-18 (Issue #325): AYRI satırlar; sap_adt_lib birleşimi büyüdü → `b0_secim` P3
    # pinli sayısı 24→25 BİRLİKTE güncellendi.
    ("scripts/sap_adt_lib.py", ("O:classrun_tek_post",),
     "`tek_post_onekini_bagla` (connect-only Retry adapter'ı) + oturum geneli Retry KONTROL"),
    ("scripts/sap_client.py", ("O:classrun_tek_post",),
     "`run_classrun` tek POST + `CLASSRUN_BAYAT_IMZA` + `classrun_istek_gitmedi`"),
    ("mcp_servers/sap_adt/tools/atom.py", ("O:classrun_tek_post",),
     "`adt_classrun` → `run_classrun` (MCP giriş noktası; uyarı client_log'a taşınır)"),
    # list_revisions.py HARITA'da HIC YOKTU (2026-09-25, Issue #302): tek tüketicisi olduğu
    # `get_object_revisions`'ın gerçek çağıranı olarak `revizyon_okuma` onu AYRI süreçte koşar.
    # 2026-11-02 Q350: push_object 409 dalinin hayalet-listesi okuyamama uyarisi `revizyon_okuma`
    # P-vektorlerinde surec ici kosar (b0_secim'de sap_client sayisi pinli DEGIL — olculdu).
    ("scripts/sap_client.py", ("O:revizyon_okuma",),
     "push_object 409 SAPLockError dali: find_ghost_transports okunamazsa 'okunamadi — SE10' satiri"),
    ("scripts/list_revisions.py", ("O:revizyon_okuma",),
     "get_object_revisions'ın tek CLI çağıranı: istisna → [FAIL] rc 1, meşru boş → [INFO] rc 0, "
     "ayırıcı satırında literal `\\n` yok"),
    ("scripts/sap_client.py",
     ("O:adtget_yokluk_kaniti", "O:class_include_push", "O:dogrulama_kosamadi",
      "O:sessiz_olumsuzlama_2026_08_10", "O:veri_yetki_guardlari",
      "O:sorgu_basarisizligi_gorunur", "O:transport_gorev_istek_cevrimi",
      "O:adt_uc_url_cozumu", "O:push_atlandi_ve_kaynak_izi",
      "O:paket_aciklama_dogrulanmadi", "O:fm_okuma_where_used",
      "O:sorgu_araclari_durustlugu", "O:aktivasyon_govde_hukmu", "O:push_onkontrol_olculemedi"),
     "MCP tool'larının alt katmanı (`run_sql_query` None sözleşmesi dahil) + "
     "görev(S)→istek(K) çevriminin İKİ yazma yolundaki simetrisi + `get_object_url` "
     "TÜKETİCİLERİ (push_object / run_atc_check → Q228 kapanış kanıtı)"),
    ("scripts/deploy_common_package.py", ("O:screen_gen_kurulum",),
     "ekran ureteci kurulumu: --kaynak proje|cekirdek, dry-run plani, EKSIK ADIM cikis 3, DUR cikis 4, --dogrula salt-okur"),
    ("playbook/templates/screen-gen/**", ("O:screen_gen_kurulum",),
     "cekirdek kurulum paketi: manifest + FM kopyasi + yapi DDL + metin havuzu + README"),
    ("playbook/howto-dynpro-gui-status-generation.md", ("O:screen_gen_kurulum",),
     "FM-IMZA blogu cekirdek FM kopyasinin imzasiyla esit (S3)"),
    ("playbook/adt-fugr-functions.md", ("O:screen_gen_kurulum",),
     "FM-IMZA blogu cekirdek FM kopyasinin imzasiyla esit (S3) + kurulum komutu (S7)"),
    ("YENILIKLER.md", ("O:screen_gen_kurulum",),
     "ekran ureteci kurulum komutu README ile ayni (S7)"),
    ("MAINTENANCE.md", ("O:screen_gen_kurulum",),
     "fm_doc_sync_sources satirindaki kurulum komutu README ile ayni (S7)"),
    ("scripts/deploy_common_package.py", ("O:transport_gorev_istek_cevrimi",),
     "FM helper'ının tek üretim çağıranı: transport'u HAM geçirir ⇒ helper'daki "
     "CORRNR otoritesini MİRASLA alır (kablolama çapası E3)"),
    ("playbook/adt-fugr-functions.md", ("O:transport_gorev_istek_cevrimi",),
     "FM push reçetesi: `corrNr` otoritesi kodla AYNI şeyi söylemeli (dürüstlük çapası E4)"),
    # sap_doctor.py HARITA'da HİÇ YOKTU (2026-09-03 bulgusu): DNS'te çözülmeyen host'ta
    # `[OK] SAP bağlantı + auth OK` basan sahte-yeşil hiçbir korpusa değmiyordu.
    ("scripts/sap_doctor.py", ("O:doctor_baglanti_kaniti",),
     "canlı probe'un ÜÇ-DEĞERLİ sınıflaması: ulaşılamadı=FAIL · 404=OK · 4xx/5xx=WARN. "
     "Alt katman (`get_object_metadata`) istisnayı YUTAR ⇒ 'kanıt üretemedim' ile "
     "'kanıt olumlu' burada ayrılır"),
    ("scripts/create_rap_service.py", ("O:aktivasyon_sahte_ok", "O:yazma_hukmu_durustlugu",
                                    "O:aktivasyon_govde_hukmu", "O:publish_hub_kaydi"),
     "activate_and_verify + (Q292) publish hükmü TEK KAYNAĞI `publish_hukmu` · `step_publish` üç değerli"
     " + (#455) yayın sonrası hub kaydı ölçümü `hub_kaydi_olc`"),
    # 2026-09-13 (Q188): iki dosya HARİTA'da HİÇ YOKTU — aktivasyon gövdesinden hüküm çıkaran
    # iki bağımsız kopya sözleşme taşıyorlardı (boş gövde → OK · dizi eşleşmesi); artık kanonik yardımcıya bağlı.
    ("scripts/push_bo_atomic.py", ("O:aktivasyon_govde_hukmu",),
     "atomik aktivasyon hükmü TEK KAYNAKTAN (`aktivasyon_govde_hukmu` + worklist sondası)"),
    ("scripts/populate_lock_objects.py", ("O:aktivasyon_govde_hukmu",),
     "kilit objesi aktivasyon hükmü TEK KAYNAKTAN (type=E artık yok sayılmaz)"),
    ("scripts/sap_sync_pull.py", ("O:ddic_okuma_yolu",), "DDIC okuma-yolu ikinci tüketici"),
    # Q352 (2026-09-26): kapı ↔ çekici DOSYA-anahtarı sözleşmesi + PBE sınıflandırması. AYRI
    # satırlar (mevcut satırların kümesi büyütülmedi — b0_secim çapaları).
    ("scripts/sap_sync_pull.py", ("O:pbe_kapsam",),
     "damga DOSYAYA + alt-include çekme + `--type auto` aday seçimi (0/>1 → DUR)"),
    ("scripts/hooks/pull_before_edit.py", ("O:pbe_kapsam",),
     "kapsam (alt-include/include/FM/yapı/Z tablo) + önerilen komut + fail-safe notları"),
    ("scripts/source_drift.py", ("O:pbe_kapsam", "O:damga_yarisi", "O:bos_seans_markeri"),
     "`pbe_siniflandir` + `tazelik_anahtari` (kapı ve çekicinin TEK kaynağı) + store YAZIMI "
     "(`tazelik_damgala`: kilit + atomik — `damga_yarisi` HEDEF'i) + `seans_kimligi` (S14 emsali)"),
    ("scripts/object_types.py", ("O:pbe_kapsam",),
     "alt-include abapGit son-ekleri + `AUTO_AILE_ADT_TIPLERI` (auto aile süzgeci)"),
    ("scripts/validators/check_source_drift.py", ("O:pbe_kapsam",),
     "uzantı→canlı tip tamlığı (`SOURCE_EXTENSIONS` ⊆ `_EXT_TO_TYPES`) + tablo DDL ucu (L3)"),
    ("scripts/hooks/_pbe_ui.py", ("O:pbe_ui", "O:bsp_adi_namespace"), "PBE UI eklentisi: sinifla + deploy exclude"),
    ("scripts/fetch_ui_source.py", ("O:pbe_ui",), "--damgala/--offline: damga_engeli, DEPLOY-DISI"),
    ("scripts/hooks/pull_before_edit.py", ("O:pbe_ui",), "eklenti kaydı → gerçek alt süreç (C)"),
    ("scripts/source_drift.py", ("O:pbe_ui",), "tazelik_damgala/seans_kimligi gerçek store (C)"),
    ("scripts/deploy_ui.py", ("O:pbe_ui", "O:bsp_adi_namespace"),
     "bsp_name — pbe_ui BSP çözümü + (Issue #440) ad_politikasi kararı + bsp_icf_yolu "
     "+ (PR #445 3. kapı) node `yaml`/PyYAML ayrıştırıcısı"),
    ("scripts/pull_msag_textpool.py", ("O:pbe_msag_textpool",), "msag/textpool salt-okur çekici + damga sözleşmesi"),
    ("scripts/hooks/_pbe_msag_textpool.py", ("O:pbe_msag_textpool",), "PBE eklentisi sinifla (msag/textpool)"),
    ("scripts/populate_message_class.py", ("O:pbe_msag_textpool",), "pull `sinif_oku`/`sinif_xml_ayristir` tüketir"),
    ("scripts/push_textpool.py", ("O:pbe_msag_textpool",), "pull `SUB_CTYPE` tüketir"),
    ("scripts/hooks/pull_before_edit.py", ("O:pbe_msag_textpool",),
     "E1: eklenti kaydı + komut/not sözleşmesi → gerçek alt süreç"),
    ("scripts/source_drift.py", ("O:pbe_msag_textpool",),
     "E1 tazelik_damgala/seans_kimligi gerçek store + H11 `_EXCLUDED_DIR_SEGMENTS` tek kaynak"),
    # #435 (2026-11-15): ek damga hedefleri (git ana ağaç + dosyanın ağacı). AYRI satırlar.
    ("scripts/source_drift.py", ("O:pbe_worktree_damga",),
     "`git_agac_kokleri` + `tazelik_ek_hedefleri` + seans korumalı ek damga"),
    ("scripts/fetch_ui_source.py", ("O:pbe_worktree_damga",), "`damga_yeri` ek store + ⚠ koşulu"),
    ("scripts/sap_sync_pull.py", ("O:pbe_worktree_damga",), "--offline --file wt cwd'sinden"),
    ("scripts/pull_msag_textpool.py", ("O:pbe_worktree_damga",), "--offline --file wt cwd'sinden"),
    ("scripts/hooks/pull_before_edit.py", ("O:pbe_worktree_damga",),
     "kapı anahtarı (kök dışı = mutlak) — ek damganın okuyucusu (değişmedi)"),
    ("scripts/push_object.py",
     ("O:class_include_push", "O:adt_uc_url_cozumu", "O:push_atlandi_ve_kaynak_izi",
      "O:push_onkontrol_olculemedi"),
     "ccau/ccimp push sırası + reddedilen tipin YÖNLENDİRME notu (eşanlamlı `func` dahil) "
     "+ 2026-09-09 (Q222②) KAYNAK İZİ: `[KAYNAK] <yol> md5 <x>` HEM başarı HEM hata "
     "dalında basılır; alt katman iz üretmezse SESSİZ kalınmaz (`DOĞRULANAMADI`) "
     "+ (Q268②) YARATMA aracı ≠ GÜNCELLEME yolu: `ddls` reddi mevcut view için "
     "`adt_push_source`'a yollar, ölçülmemiş tip için `[GUNCELLEME]` UYDURULMAZ"),
    ("scripts/push_textpool.py",
     ("O:lock_modification_support", "O:transport_gorev_istek_cevrimi", "O:aktivasyon_govde_hukmu"),
     "lock sinyali tüketicisi (+ kanonik `_last_lock_effective_transport` deseninin "
     "iki bağımsız üyesinden biri — E2 çapası)"),
    ("scripts/sap_set_object_description.py",
     ("O:lock_modification_support", "O:transport_gorev_istek_cevrimi", "O:aciklama_412_retry"),
     "lock sinyali tüketicisi (+ kanonik desenin ikinci üyesi — E2 çapası) + (Q175) 412 tek "
     "retry + PUT sonrası aktivasyon/readback davranış korpusu"),
    ("scripts/object_types.py",
     ("O:class_include_push", "O:reviewer_tip_kapsam", "O:adt_uc_url_cozumu",
      "O:fm_okuma_where_used"),
     "tip normalizasyonu + ADT uç URL'i (`ensure_source_url` / `url_path` fail-closed)"),
    ("scripts/deploy_ui.py",
     ("O:git_sorgu_sessiz_bos", "O:sessiz_olumsuzlama_2026_08_10", "O:ui_dogrulama_satir_sonu_kacis",
      "O:fetch_ui_source"),
     "git sorgusu + sessiz olumsuzlama + (Q281) preload kaçışlı satır sonu sınıfı"),
    # 2026-09-13 (Q285): bu dosya HARİTA'da HİÇ YOKTU ve korpusu da yoktu (canlı BSP gerektirdiği
    # için 2026-08-10'da "fixture YOK" diye bırakılmıştı); ağ/kimlik sahtelenerek artık ölçülüyor.
    ("scripts/verify_ui_static_assets.py",
     ("O:ui_dogrulama_satir_sonu_kacis", "O:fetch_ui_source", "O:bsp_adi_namespace"),
     "taban=dist + .properties çözülmüş kaynak kıyası + help enjekte-meta kontrol grubu"),
    # 2026-09-26 (Issue #304): deploy_ui + verify_ui_static_assets yardımcılarını import eder ⇒
    # o iki dosyadaki değişiklik bu korpusu da koşturur (satırları yukarıda; tüketici burada).
    ("scripts/fetch_ui_source.py", ("O:fetch_ui_source", "O:bsp_adi_namespace"),
     "BSP kaynağını geri kurma + karşılaştırma + eşlik kapısı (sahte ui5 CLI)"),
    ("scripts/worklist_audit.py", ("R:AV-13", "O:sorgu_araclari_durustlugu"),
     "üç-değerli sınıflama + (Q310) worklist ayrıştırması kanonik `aktivasyon_worklist_ayristir`"),
    ("scripts/where_used.py", ("O:sorgu_araclari_durustlugu",),
     "(Q306②) CLI where-used: DEVC paket düğümü kullanım sayılmaz, yalnız paket → exit 1"),
    ("scripts/syntax_check.py", ("O:aktivasyon_govde_hukmu",),
     "syntax_check_via_activation'ın CLI girişi — hüküm kanonik aktivasyon gövdesinden (Q307)"),
    ("scripts/build_core_index.py",
     ("O:core_index_kapsam", "O:core_index_siralama", "O:sap_gate_skip_sozlesmesi",
      "O:team_setup_sablon_sapmasi"),
     "indeks kapsamı + SIRALAMA determinizmi (Q214: anahtarsız `sorted(Path)` "
     "platforma bağlıydı) + `--ci-check` (DG-03: CI backstop'u kendi ürettiğini "
     "doğruluyordu; artık damgadaki core-commit klonla AYNI ise ÖLÇER, değilse "
     "SKIPPED measured=false — üç dalı da sap_gate_skip_sozlesmesi ölçer)"),
    # 2026-09-09 (Q248): bu dosya HARİTA'da HİÇ YOKTU — kardeş üretici `build_core_index.py`
    # yazılıydı, bu değildi. ⚠ NİTELEYİCİ: eşleşmeyen dosya FAIL-CLOSED olarak TAM süiteye
    # düşer (`_eslesme` → None), yani koruma SESSİZCE kalkmıyordu; eksik olan, değişikliği
    # DOĞRUDAN ölçen bir korpustu — ve seçim modu her dokunuşta tam süit koşuyordu.
    ("scripts/build_package_index.py",
     ("O:paket_indeks_siralama",),
     "paket indeksi SIRALAMA determinizmi (Q248: iki anahtarsız `sorted(Path)` platforma "
     "bağlıydı ⇒ C-REG-01 tazelik değil ÜRETİCİNİN PLATFORMUNU ölçüyordu)"),
    # 2026-09-17 (Q322): lider tarafından ELLE başlatılan gözlemci — kapı DEĞİL, hook DEĞİL.
    ("scripts/agent_stall_watch.py", ("O:agent_stall_watch",),
     "takılma sinyalinin TANIMI burada yaşar (eşleşmemiş tool_use + yaş + taban filtresi) "
     "ve üç sessiz kusur sınıfının (sahte-ASILI / sessiz KAÇIŞ / sessiz TEMİZ) çapası "
     "o korpustadır; çıkış kodu hüküm taşımadığı için regresyon YALNIZ olay satırından ölçülür"),
    # 2026-11-08: gün-sonu izin/onay gözlemi — kapı DEĞİL, hook DEĞİL, salt-okur.
    ("scripts/izin_bekleme_taramasi.py", ("O:izin_bekleme_taramasi",),
     "izin olayı imzaları + yapısal alan eşlemesi + GEÇ-ONAY süre ölçütü burada yaşar; çıkış "
     "kodu hüküm taşımadığı için regresyon YALNIZ olay listesinden ölçülür"),
    # 2026-12-13: açılış / gün sonu veri toplayıcı — kapı DEĞİL, salt-okur. Araç
    # `hooks/session_start._core_geri_sayisi`'ni ve `utils/claude_paths`'i İTHAL eder.
    ("scripts/oturum_durumu.py", ("O:oturum_durumu",),
     "iş listesi kalem ayrıştırıcısı (üç biçim) + aktif paket üç kaynak + gh --repo türetimi + "
     "KAPSAM BEYANI burada yaşar; çıkış kodu hüküm taşımadığı için regresyon rapor satırından ölçülür"),
    ("scripts/hooks/session_start.py", ("O:oturum_durumu",),
     "`_core_geri_sayisi` + modül içe-aktarımı oturum_durumu A5'te yeniden kullanılır"),
    ("scripts/utils/claude_paths.py", ("O:oturum_durumu",),
     "hafıza deposu yolu (`auto_memory_dizini`) oturum_durumu'nun üçüncü deposudur"),
    ("scripts/switch_tier.py", ("O:tier_fail_closed",), "tier çözümleme"),
    ("scripts/statusline.py",
     ("O:tier_fail_closed", "O:worktree_yasam_dongusu", "O:statusline_token_esikleri"),
     "tier göstergesi + SESSION_NOTES yürüyüşünde worktree budaması + ctx token eşikleri"),
    ("mcp_servers/sap_adt/_conn.py",
     ("O:tier_fail_closed", "O:conn_cift_anahtar", "O:veri_yetki_guardlari"),
     ".conn_adt okuyucusu"),
    ("mcp_servers/sap_adt/guardrails.py",
     ("O:tier_fail_closed", "O:unit_run_guard_riski"),
     "require_writable_tier + `require_customer_namespace` (ABAP KOŞTURAN tool ailesinin "
     "SINIF çapası `unit_run_guard_riski` G3'te: dördü de iki kapıdan geçmeli)"),
    ("mcp_servers/sap_adt/data_guard.py",
     ("O:veri_yetki_guardlari", "O:tier_fail_closed"), "ADR 0011 PII + yetki"),
    ("mcp_servers/sap_adt/_reviewer.py", ("O:reviewer_tip_kapsam", "O:yazma_hukmu_durustlugu"),
     "push-tipi ↔ reviewer + (Q293) post-check hükmü TEK KAYNAĞI `post_check_ozeti`"),
    ("mcp_servers/sap_adt/tools/composite.py", ("O:yazma_hukmu_durustlugu", "O:aktivasyon_govde_hukmu"),
     "adt_struct_create post-check hükmü (Q293: ok yalnız BLOCKER düşürür, ölçülemeyen kapı "
     "unmeasured+hukum+notice ile görünür)"),
    ("mcp_servers/sap_adt/tools/atom.py",
     ("O:adtget_yokluk_kaniti", "O:ddic_okuma_yolu", "O:dogrulama_kosamadi",
      "O:reviewer_tip_kapsam", "O:mcp_profil_aktivasyon_offline", "O:mcp_sahte_sonuc_uclusu",
      "O:unit_run_guard_riski", "O:grep_kapsam_gorunurlugu",
      "O:doctor_baglanti_kaniti", "O:aktivasyon_baseline_tazeligi",
      "O:yazma_hukmu_durustlugu", "O:fm_okuma_where_used", "O:aktivasyon_govde_hukmu",
      "O:push_onkontrol_olculemedi", "O:publish_hub_kaydi"),
     "adt_get/adt_push/adt_delete uçları + _activation_uri sözleşmesi (offline) + "
     "`adt_classrun`/`adt_post_shell` guard SINIF çapası (AST) + `adt_get` dönüş ŞEKLİ "
     "grep kapsam-muhasebesinin GİRDİSİdir (ok/exists/source → skipped sebebi) + "
     "readback-gate BASELINE'ının tazeliği (Q271: `_LAST_PUSHED` yazım tetikleyicisi = "
     "UPLOAD; künye/binding/üçüncü değer sözleşmesi)"),
    ("mcp_servers/sap_adt/tools/query.py",
     ("O:dogrulama_kosamadi", "O:veri_yetki_guardlari", "O:sorgu_basarisizligi_gorunur",
      "O:atc_p1_sonuc", "O:unit_run_guard_riski", "O:grep_kapsam_gorunurlugu",
      "O:paket_aciklama_dogrulanmadi", "O:fm_okuma_where_used",
      "O:sorgu_araclari_durustlugu", "O:dump_okuma"),
     "where_used/ATC + veri sorgusu + başarısızlık görünürlüğü + ⚠ `adt_atc_check` yanıt "
     "ŞEKLİ (priority_1_count · must_fix · policy) post_tool_failure ATC ekseninin "
     "GİRDİSİDİR: alan adı ya da politika metni değişirse eksen SESSİZCE boşalır"),

    # ── CI / şablon tetikleri ───────────────────────────────────────────────
    ("claude/workflows/*.yml", ("O:workflow_tetik_dupe", "O:guard_check_adlari"), "şablon tetik sözleşmesi"),
    # ⚠ İKİ KORPUS, İKİ AYRI EKSEN: `workflow_tetik_dupe` `on:` bloğunu (TETİK) okur,
    # `guard_f1_taban_failclosed` `behavior-surface` job'ının `run:` GÖVDESİNİ koşar.
    # Biri diğerini kapsamaz; bu dosyaya dokunan tur İKİSİNİ DE koşar (Q199②, 2026-09-02).
    (".github/workflows/*.yml", ("O:workflow_tetik_dupe", "O:guard_f1_taban_failclosed", "O:guard_check_adlari"),
     "core-ci + reusable tetikleri + F1 davranış-yüzeyi ölçümü"),
    ("claude/kesin-yasaklar.canonical.md", ("G", "O:worktree_blocklist"),
     "core kimliğinin İŞARET DOSYASI (AV-21): guard bu dosyadan core'u tanır"),

    # ── indekslenen dokümantasyon ───────────────────────────────────────────
    # `build_core_index.uret()` GERÇEK repo ağacını tarar (ALANLAR + DUZ_ALANLAR) →
    # bu dizinlerdeki bir doküman eklemek/silmek indeksi değiştirir (çiftleme/hariç
    # tutma çapaları). Diğer korpuslar bu .md'lere BAKMAZ (hepsi sentetik ağaç kurar).
    ("governance/**", ("O:core_index_kapsam",), "CORE-INDEX düz + decisions alanı"),
    ("playbook/**", ("O:core_index_kapsam",), "CORE-INDEX alanı"),
    ("standards/**", ("O:core_index_kapsam",), "CORE-INDEX alanı"),
    ("profiles/**", ("O:core_index_kapsam",), "CORE-INDEX alanı"),
    # Q331 (2026-09-18): `claude/templates` doküman alanı + `tests/*.py` KOD İŞARETÇİSİ
    # (docstring'in ilk satırı indekse basılır). ⚠ Bilinçli olarak `claude/templates/**` /
    # `tests/*.py` GLOB'u DEĞİL, bugünkü dosyalar tek tek: glob, haritada olmayan YENİ bir
    # şablonu / `tests/*.py`'yi fail-closed TAM süiteden tek korpusa DARALTIRDI (sessiz
    # daraltma). Yeni dosya TAM'a düşer — TAM zaten core_index_kapsam'ı içerir. Bu satırlar
    # yukarıdaki kendi satırlarıyla BİRLEŞİR (yön daima genişletme).
    ("claude/templates/spawn-brief.md", ("O:core_index_kapsam",),
     "CORE-INDEX alanı (Q331: `claude/templates`)"),
    ("tests/run_battery.py", ("O:core_index_kapsam",),
     "CORE-INDEX kod işaretçisi (Q331: docstring ilk satırı indekste)"),
    ("tests/run_guard_fixture_tests.py", ("O:core_index_kapsam",),
     "CORE-INDEX kod işaretçisi (Q331: docstring ilk satırı indekste)"),
    ("tests/run_fixture_tests.py", ("O:core_index_kapsam",),
     "CORE-INDEX kod işaretçisi (Q331: docstring ilk satırı indekste)"),

    # ── Q325/Q326 (2026-09-18): tohum terfi gorunurlugu + Z-desen kapsami ────
    # `seed_memory.py` satiri YUKARIDA da var (Q289) — `_eslesme` BIRLESIM alir,
    # iki satir birbirini bastirmaz (tek-satir varsayimi sessiz daraltma kaynagidir).
    ("scripts/seed_memory.py", ("O:tohum_terfi_gorunurlugu",),
     "ters yon: `--terfi-adaylari` salt-okunurlugu + kova semantigi + sapma/gurultu ayrimi"),
    ("scripts/seed_memory.py", ("O:tohum_govde_guncelleme",),
     "S1: var olan dosyada karar (_mevcut_dosya_karari) + manifest eski sha korunur"),
    ("scripts/seed_memory.py", ("O:tohum_yayilim_m4",),
     "Q407 M4: gercek tohumun kurulu makineye yayilimi (_index_onar + S1 birlikte)"),
    ("scripts/validators/check_memory_index.py", ("O:tohum_yayilim_m4",),
     "Q407 M4 erisilebilirligi gercek C-MEM-01 `_butunluk` ile olcer"),
    ("scripts/genericize_common.py", ("O:tohum_terfi_gorunurlugu", "O:z_obje_desen_kapsami"),
     "D7 desen kapsami + ORNEK_Z olcutu; ayrica terfi listeleyicisinin kimlik on-taramasi "
     "AYNI modulu cagirir (listeleyici kapidan dar olamaz)"),
    ("scripts/git-hooks/core_precommit.py", ("O:z_obje_desen_kapsami",),
     "D7'nin KABLOLAMA ucu: desen gercek staged commit yolunda olculur"),

    # ── 2026-10-12 dis repo turu Part A (Q359/Q358/Q362): AYRI satirlar; sap_adt_lib.py
    # birlesimi buyudu → `b0_secim` P3 pinli sayisi 16→20 BIRLIKTE guncellendi.
    ("scripts/sap_adt_lib.py", ("O:kilit_birakma_durustlugu", "O:istek_sahibi_metni",
                                "O:transport_yaklasim_sirasi", "O:fugr_faz2_ioc_sondasi"),
     "Q359 unlock_object False sozlesmesi + kilit_birakilamadi_uyarisi · Q362 _istek_sahibi_metni · "
     "transport_approaches param-once sirasi · FUGR 2. faz ioc -> worklist sondasi"),
    # ── 2026-11-12 DEV_CORE #423: PUT bicim dongusu durdurma (lib + sap_client + push_object);
    # sap_adt_lib.py birlesimi buyudu → `b0_secim` P3 pinli sayisi 33→34 BIRLIKTE guncellendi.
    ("scripts/sap_adt_lib.py", ("O:set_object_source_bicim_durdurma",),
     "#423 transport_bicim_reddi_mi / put_deneme_ozu / set_object_source durma + DENEMELER"),
    ("scripts/sap_client.py", ("O:set_object_source_bicim_durdurma",),
     "#423 _hata_ayrintisi_ekle (put_denemeleri + error_response_text)"),
    ("scripts/push_object.py", ("O:set_object_source_bicim_durdurma",),
     "#423 ONCE O YANITA BAK + kendi_kilidimiz_mi (409 'baska gelistirici' suzgeci)"),
    # ── 2026-11-07 Q383: FUGR/I include yazim zinciri (5 kaynak + reviewer haritasi) ──
    ("scripts/sap_adt_lib.py", ("O:fugr_include_yazim",),
     "Q383② lock_object ozeti T100 tasir (kilit_deneme_ozeti / kilit_403_onerisi) + CSRF dali"),
    ("scripts/sap_client.py", ("O:fugr_include_yazim",),
     "Q383① push_fugr_include + include/FUGR contextRef reddi + activate_object(group)"),
    ("scripts/object_types.py", ("O:fugr_include_yazim",),
     "Q383 FUGR_INCLUDE_TYPES / get_fugr_include_url / contextRef grup kaniti (containerRef yalniz teshis)"),
    ("scripts/push_object.py", ("O:fugr_include_yazim",),
     "Q383 --type fugr-include --group (exit 2 sozlesmesi + dagitim)"),
    ("mcp_servers/sap_adt/tools/atom.py", ("O:fugr_include_yazim",),
     "Q383③ adt_push_source/adt_activate group + _activation_uri + _content_readback FUGR/I"),
    ("mcp_servers/sap_adt/tools/query.py", ("O:fugr_include_yazim",),
     "Q383 adt_lock_check fugr_include + group (contextRef grup kaniti, salt-okur sonda)"),
    # ── 2026-11-08 Q393 (Issue #397 P1): musteri ad alani karari tek kaynak + 5 tuketici ──
    ("scripts/utils/ad_politikasi.py", ("O:q393_namespace_ad_politikasi", "O:ad_kabul_tam_dize",
                                        "O:fugr_include_yazim", "O:bsp_adi_namespace"),
     "musteri_adi_mi / namespace_yapilandirmasi / fugr_include_oneki / fugr_ana_program"),
    ("mcp_servers/sap_adt/guardrails.py", ("O:q393_namespace_ad_politikasi",),
     "_is_customer_namespace ad_politikasi'na delege + red_gerekcesi"),
    ("scripts/sap_adt_lib.py", ("O:q393_namespace_ad_politikasi",),
     "validate_object_name / validate_package_name / _validate_object_name namespace dali"),
    ("scripts/object_types.py", ("O:q393_namespace_ad_politikasi",),
     "fugr_include_ad_alani_hatasi + fugr_include_grup_kaniti namespace'li grup (FUGR/F)"),
    ("mcp_servers/sap_adt/tools/atom.py", ("O:q393_namespace_ad_politikasi",),
     "_fugr_include_guardrail onek kurali ad_politikasi.fugr_include_oneki"),
    ("scripts/sap_set_object_description.py", ("O:q393_namespace_ad_politikasi",),
     "Z/Y kapisi ad_politikasi.musteri_adi_mi"),
    # ── 2026-11-08 Q393 P2a: ADT URL yol parcasi ad_politikasi.url_segmenti (U8 AST kalinti taramasi) ──
    *[(y, ("O:q393_namespace_ad_politikasi",), "P2a: URL yol parcasi url_segmenti (U6-U8)")
      for y in ("scripts/sap_client.py", "scripts/create_rap_service.py", "scripts/populate_cds_views.py",
                "scripts/populate_dataelements.py", "scripts/populate_message_class.py",
                "scripts/populate_tables.py", "scripts/populate_lock_objects.py", "scripts/populate_domains.py",
                "scripts/push_textpool.py", "scripts/pull_msag_textpool.py", "scripts/check_package.py",
                "scripts/syntax_check.py", "scripts/list_revisions.py",
                "scripts/validators/check_sap_active_version.py",
                "scripts/validators/check_sap_struct_consistency.py",
                "scripts/validators/check_source_drift.py", "scripts/validators/check_table_field_drop.py",
                "scripts/validators/check_struct_field_dtel_active.py",
                "scripts/validators/check_dtel_creation_labels.py",
                "mcp_servers/sap_adt/tools/composite.py",
                # bug-gate-2 F2: U8 artik /sap/bc/adt/ gecen her .py'yi tarar -> kalan URL dosyalari
                "scripts/push_bo_atomic.py", "scripts/atc_toplu_ayikla.py", "scripts/login_saml_sso.py",
                "scripts/run_pretty_printer.py", "scripts/sprint_gate_check.py", "scripts/worklist_audit.py",
                "scripts/workflows/write_workflow.py", "scripts/hooks/pre_tool_guard.py",
                "scripts/validators/check_standard_table_fields.py", "mcp_servers/sap_adt/_profile.py",
                "mcp_servers/sap_adt/tools/query.py")],
    # ── 2026-11-08 DEV_CORE #402: tek ad grameri (ad_politikasi) + validator baglantilari ──
    ("scripts/utils/ad_politikasi.py", ("O:validator_ad_deseni", "O:validator_ad_grameri"),
     "AD_ADAYI / AD_DESENI / NS_GOVDE / ad_coz / musteri_karari / dosya_adindan_ad"),
    *[(y, ("O:validator_ad_deseni", "O:validator_ad_grameri"), "#402: nesne adi ad_politikasi gramerinden")
      for y in ("scripts/validators/check_reuse_gate.py", "scripts/validators/check_rap_readonly_consumption.py",
                "scripts/validators/check_rap_managed_etag.py", "scripts/validators/check_sap_active_version.py",
                "scripts/validators/check_sap_struct_consistency.py",
                "scripts/validators/check_struct_field_dtel_active.py",
                "scripts/validators/check_table_field_drop.py", "scripts/validators/check_standard_table_fields.py",
                "scripts/validators/check_cds_currency_reference.py", "scripts/validators/checklist_check.py",
                "scripts/validators/check_audit_fields_autofill.py", "scripts/validators/check_bdef_backtick.py",
                "scripts/validators/check_package_naming.py")],
    *[(y, ("O:validator_ad_grameri",), "#402: nesne adi ad_politikasi gramerinden (AST korumasi)")
      for y in ("scripts/validators/check_abaplint.py", "scripts/validators/check_released_objects.py",
                "scripts/validators/check_object_in_correct_pkg.py")],
    ("scripts/validators/check_object_in_correct_pkg.py", ("O:issue391_ns_yaml_yorum",),
     "#402: _NS_RE NS_GOVDE (3-8) — namespace'li paket kabulu"),
    ("scripts/validators/*.py", ("O:validator_ad_grameri",),
     "#402: her validator AST taramasinda (yeni validator dahil)"),
    # ── 2026-11-08 DEV_CORE #405: kapsam bosluklari ──
    *[(y, ("O:q405_kapsam_bosluklari",), "#405: dosya adi -> SAP adi (dosya_adindan_ad) / kapsam beyani")
      for y in ("scripts/sap_sync_pull.py", "scripts/hooks/pull_before_edit.py", "scripts/source_drift.py",
                "scripts/validators/check_source_drift.py", "scripts/validators/check_sap_master_language.py",
                "scripts/validators/check_package_naming.py", "scripts/validators/check_object_in_correct_pkg.py",
                "scripts/validators/check_rap_managed_etag.py",
                "scripts/validators/check_cds_currency_reference.py", "scripts/validators/run_review.py",
                "scripts/utils/ad_politikasi.py")],
    ("scripts/sap_client.py", ("O:fugr_include_yazim",),
     "P2a: include 'L' kontrolu namespace siyrilarak (C14/C15) + grup kaniti root"),
    ("scripts/sap_client.py", ("O:kilit_birakma_durustlugu", "O:istek_sahibi_metni"),
     "_kilit_birak 9 cagri (lock_released=False, retry yok) + Bug 11 WARN istek sahibi"),
    ("scripts/populate_cds_views.py", ("O:kilit_birakma_durustlugu",),
     "Q358: adim-5 UNLOCK yaniti 2xx degilse gorunur uyari + ozet satiri (akis/rc degismez)"),
    ("scripts/push_textpool.py", ("O:kilit_birakma_durustlugu",),
     "unlock False → [UNLOCK] FAILED + ortak uyari (AST: donus degeri atilmaz)"),
    ("scripts/sap_set_object_description.py", ("O:kilit_birakma_durustlugu",),
     "_lock_put_unlock finally: unlock False → ortak uyari"),
    ("mcp_servers/sap_adt/tools/atom.py", ("O:kilit_birakma_durustlugu",),
     "adt_push_source lock_released=False + lock_notice (ok degismez)"),
    # 2026-10-14 bug-gate: E2/E3 SM12 metin taramasi + F5 davranis vektoru bu iki dosyayi da okur
    ("scripts/push_object.py", ("O:kilit_birakma_durustlugu",),
     "409 SAPLockError [MANUAL FIX]: SM12 KONTROL ET, silme onerisi YOK (ADR 0005-C)"),
    ("scripts/hooks/post_tool_failure.py", ("O:kilit_birakma_durustlugu",),
     "REMINDER madde 4: SM12 satiri KONTROL fiili tasir (E3), silme onerisi yok (E2)"),
    # 2026-10-14 re-gate L1: mcp_salt_okur_araclar V-bolumu bu iki dosyanin GERCEK okuma yolunu
    # kosar (V1a atom._read_source_object · V2a SAPClient.pretty_print; M9 atom.py'yi bozar)
    ("mcp_servers/sap_adt/tools/atom.py", ("O:mcp_salt_okur_araclar",),
     "V1a: adt_get_method GERCEK _read_source_object GET'inde `version` YOK · M9 version=active"),
    ("scripts/sap_client.py", ("O:mcp_salt_okur_araclar",),
     "V2a: adt_pretty_print GERCEK SAPClient.pretty_print -> get_object_source `version` vermez"),
    # 2026-10-27 DEV_CORE Issue #362: METHOD..ENDMETHOD blok siniri TEK KAYNAK; iki tuketici
    # (query.adt_get_method G11-G23 · sap_client._push_method_includes F1-F5 YAZMA yolu)
    ("scripts/utils/abap_metot_blok.py", ("O:mcp_salt_okur_araclar",),
     "metot blok siniri: tek satir / satir ortasi ENDMETHOD / sinir_belirsiz; M1 M6 M10-M13"),
    # ── 2026-10-12 Part A ikinci dalga (Q363②③ · Q360 · Q363① · Q369④⑤ · Q364): AYRI
    # satirlar; sap_adt_lib.py birlesimi 20→24 → `b0_secim` P3 BIRLIKTE guncellendi.
    ("scripts/sap_adt_lib.py", ("O:ad_kabul_tam_dize", "O:hata_sebebi_ve_maskeleme",
                                "O:checkrun_sozdizimi", "O:oturum_izi_ve_ddl_accept"),
     "validate_* `\\Z` · kimlik_maskele/sap_hata_sebebi/auth fallback · check_run/checkrun_ayristir · "
     "ADT_SESSION_TRACE kancasi (_build_session)"),
    ("mcp_servers/sap_adt/guardrails.py", ("O:ad_kabul_tam_dize", "O:mcp_arac_sinifi",
                                           "O:mcp_salt_okur_araclar", "O:adlandirma_uyarisi"),
     "_CUSTOMER_PREFIX/_LOCK_PREFIX `\\Z` · SALT_OKUR_ARACLAR · adlandirma_uyarisi"),
    ("mcp_servers/sap_adt/tools/query.py", ("O:ad_kabul_tam_dize", "O:checkrun_sozdizimi",
                                            "O:mcp_salt_okur_araclar", "O:mcp_arac_sinifi"),
     "_TABLO_ADI/_KOLON_ADI `\\Z` · adt_syntax_check checkrun · 3 salt-okur arac · tier kapilari"),
    ("mcp_servers/sap_adt/tools/atom.py", ("O:hata_sebebi_ve_maskeleme", "O:mcp_arac_sinifi",
                                           "O:adlandirma_uyarisi", "O:oturum_izi_ve_ddl_accept"),
     "_err_from_exc sap_reason+maske · yazma araclari tier kapisi · adt_post_shell naming_warning · "
     "_read_source_object Accept text/plain"),
    ("mcp_servers/sap_adt/tools/composite.py", ("O:mcp_arac_sinifi", "O:adlandirma_uyarisi"),
     "DDIC composite araclari tier kapisi + naming_warning"),
    ("mcp_servers/sap_adt/server.py", ("O:mcp_arac_sinifi",),
     "server'da tanimli araclar da siniflandirma taramasina girer"),
    ("mcp_servers/sap_adt/_app.py", ("O:mcp_arac_sinifi", "O:mcp_salt_okur_araclar"),
     "profil_tool kaydi + _app'te tanimli araclar siniflandirma taramasinda"),
    ("mcp_servers/sap_adt/data_guard.py", ("O:ad_kabul_tam_dize",),
     "RED tarafi desenleri bilincli DEGISMEDI — degisirse ad_kabul R bolumu yeniden olcer"),
    # ── Q361 + Q365⑤ (2026-10-12): uyari desenleri + --ref/--msg ────────────
    ("scripts/genericize_common.py", ("O:genericize_tenant_transport",),
     "warn-first tenant host / transport no desenleri + ORNEK_SID/ORNEK_TENANT olcutu"),
    ("scripts/git-hooks/core_precommit.py", ("O:genericize_tenant_transport",),
     "uyari kovasinin kablolamasi (staged/--all) + --ref/--msg modlari + token basmama"),
    # ── Part E kardesi (2026-10-12): ajan imza satiri muafiyeti TEK KAYNAK ──────
    ("scripts/hooks/pre_tool_guard.py", ("O:git_imza_ayiklama_dar",),
     "commit-mesaji gate'inin imza ayiklamasi: yalniz ajan satirlari muaf; commit + PR "
     "yayin metninin `$(cat <<X … X)` cozumu (bug-gate P-1, 2026-10-14)"),
    ("scripts/hooks/pre_tool_guard.py", ("O:guard_hedef_maskeleme",),
     "sizinti gate'lerinin hedef karari (aday birlesimi) + GH-HEDEF acik hedef token'dan "
     "(repo-maskeleme turu, 2026-10-14)"),
    ("scripts/genericize_common.py", ("O:git_imza_ayiklama_dar",),
     "ATIF_SATIRI / AJAN_IMZA_SATIRI tek kaynagi (guard + core_precommit)"),
    ("scripts/git-hooks/core_precommit.py", ("O:git_imza_ayiklama_dar",),
     "`_ATIF_SATIRI` alias'i tek kaynaktan (K2b AST capasi)"),
    # ⚠ `scripts/git-hooks/pre-commit` BILEREK satirsiz: satir eklemek onu fail-closed
    # TAM suitten tek korpusa DARALTIRDI (C bolumu shim'i kullanir ama tek tuketici degil).
    # ── Q366 / Q371 (2026-10-12): dis repo turu Part B yeni araclar ──────────
    ("scripts/html_to_pdf.js", ("O:pdf_sayfa_no_yer_imi",),
     "opt-in --sayfa-no/--yer-imi; bayraksiz secenek literali tabanla AYNI (S1/P1)"),
    ("scripts/build_doc_pdf.py", ("O:pdf_sayfa_no_yer_imi",),
     "PDF bayraklarini html_to_pdf.js'e gecirir; bayraksiz komut ESKISI (S4)"),
    ("scripts/atc_toplu_ayikla.py", ("O:atc_toplu_ayiklama",),
     "ATC toplu ayiklama: satirsiz parmak izi + GUID'li kume + tavan/kesilme + zaman asimi"),
    ("scripts/run_atc_check.py", ("O:atc_toplu_ayiklama",),
     "atc_bulgulari() yeniden kullanim girisi (R1: max_verdicts lib'e AYNEN)"),
    ("scripts/xlsx_yardimci.py", ("O:xlsx_yardimci",),
     "metin-guvenli xlsx + goreli iliski hedefi (cl_fdt_xl CORE005 on kosulu)"),
    # ── Q406 (2026-11-12): kanca kablolamasi ad duzeyi + smoke + recall sagligi + onarim ──
    ("scripts/utils/kanca_kablolari.py", ("O:kanca_kablolama",),
     "(olay, esleyici, kanca) okuyucusu TEK KAYNAK: ix_doctor 4h/4i + team_setup --tazele-settings + parity_probe"),
    ("scripts/utils/kanca_kablolari.py", ("O:d7_drift_imzasi",),
     "V16/V17: `_comment*` elemesi drift_imzasi.yorumsuz'dan ithal (kopya tanim yok)"),
    ("scripts/utils/drift_imzasi.py", ("O:kanca_kablolama",),
     "kanca_kablolari `yorumsuz`u ithal eder — yorum anahtari olay/kanca sayilmamali"),
    ("scripts/ix_doctor.py", ("O:kanca_kablolama",),
     "4h ad duzeyi kablolama · 4i tum kancalara gercek shim smoke · 4j recall icerik sondasi"),
    ("scripts/team_setup.py", ("O:kanca_kablolama",),
     "--tazele-settings: yalniz EKSIK sablon kancasi eklenir, proje eki/izin/env KORUNUR, dogrulanamazsa geri yukler"),
    ("scripts/parity_probe.py", ("O:kanca_kablolama",), "claude_katmani.kanca_sablondan_eksik (P1)"),
    ("scripts/inspector.py", ("O:kanca_kablolama",),
     "I1/I2: 4i smoke'un `ix_doctor_smoke` log satiri A1'i susturmaz (gercek smoke + logger)"),
    ("scripts/hooks/session_start.py", ("O:kanca_kablolama",),
     "I3: _oturum_olcumu smoke satirini oturum saymaz (sid yok)"),
    ("scripts/utils/drift_imzasi.py", ("O:kanca_kablolama",),
     "F3: settings D7 onarim metni --tazele-settings (ix_doctor 4a + team_setup)"),
    ("claude/settings.template.json", ("O:kanca_kablolama",),
     "T1: sablona eklenen her kancanin ix_doctor smoke ornegi olmali"),
    ("claude/settings.template.json", ("O:post_tool_failure_bash",),
     "K1/K2: post_tool_failure PostToolUseFailure + PostToolUse kablosu (kod != kablolama)"),
    ("claude/hook_shim.template.py", ("O:kanca_kablolama",), "4i smoke gercek giris noktasi"),
    ("scripts/hooks/*.py", ("O:kanca_kablolama",), "4i: her kanca zararsiz ornek girdiyle temiz cikmali"),
    ("scripts/parity_probe.py", ("O:parity_probe_diff",),
     "--diff: _zaman yok sayilir, OLCULEMEDI ayri, skaler liste kume farki"),
    # ── B85 (2026-10-18): build_kd_pdf arguman sozlesmesi ───────────────────
    ("scripts/build_kd_pdf.py", ("O:build_kd_pdf_arguman",),
     "argparse + yazmadan once denetim (exit 2) + agir import ayristirmadan sonra + acik yazma hedefleri"),
    ("scripts/build_doc_pdf.py", ("O:build_kd_pdf_arguman",),
     "build_kd_pdf slug_tr'yi import eder; G1/E1 HTML id'leri buna bagli (birlesim genisler)"),
    # ── Issue #389 (2026-11-07): yalniz-PDF yerlesim + yol kodlamasi ───────
    ("scripts/html_to_pdf.js", ("O:pdf_yerlesim",),
     "pathToFileURL + dizin listesi dedektoru + PDF_CSS + tasan tablo kademesi + YERLESIM beyani/uyarisi"),
    ("scripts/build_doc_pdf.py", ("O:pdf_yerlesim",),
     "Y1 gercek giris noktasi (--pdf -> komsu html_to_pdf.js); docstring PDF yerlesim/MSYS notu"),
    ("scripts/build_kd_pdf.py", ("O:pdf_yerlesim",),
     "Y8 3. baglam: eski KD CSS'iyle uretilen HTML'in PDF'i sigar"),

    # ── Issue #339 (2026-10-18, B86): AYRI satirlar; sap_adt_lib.py birlesimi 24→25 →
    # `b0_secim` P3 pinli sayisi BIRLIKTE guncellendi.
    ("scripts/utils/xml_kacis.py",
     ("O:responsible_kacis", "O:msag_mesaj_silme", "O:msgtext_uzunluk_guard"),
     "attr_escape + sorumlu_coz TEK KAYNAK; msag M7/M16 capalari burada, msgtext PMC "
     "import'u uzerinden yukler"),
    ("scripts/populate_message_class.py", ("O:responsible_kacis",),
     "--responsible None -> baglanti kullanicisi / exit 2 + build_xml attr_escape + silme "
     "govdesi HAM responsible (cift kacis yok)"),
    ("scripts/populate_domains.py", ("O:responsible_kacis",),
     "--responsible None -> baglanti kullanicisi / exit 2 + responsible/description attr_escape"),
    ("scripts/populate_dataelements.py", ("O:responsible_kacis",),
     "--responsible None -> baglanti kullanicisi / exit 2 + responsible/description attr_escape"),
    ("scripts/sap_adt_lib.py", ("O:responsible_kacis",),
     "create_object responsible/description + create_dataelement responsible/description/"
     "etiket kacisi; cozulemeyen sorumlu SAPValidationError (ag cagrisindan once)"),
    # 2026-10-18 frontmatter kapisi — AYRI satirlar (mevcut satirlarin kumeleri buyutulmedi).
    ("scripts/utils/frontmatter_lint.py", ("O:frontmatter_lint",),
     "tanim dosyasi frontmatter siniflari (tek kaynak; core_precommit 6. kontrol + ix_doctor 4g)"),
    ("scripts/git-hooks/core_precommit.py", ("O:frontmatter_lint",),
     "6. kontrol: `claude/<tur>/` oneki + ENGEL->exit 1 / UYARI basilir + KAPSAM satiri"),
    ("scripts/ix_doctor.py", ("O:frontmatter_lint",),
     "4g `_frontmatter_kontrol` + katman4 kablolamasi"),
    ("claude/agents/*.md", ("O:frontmatter_lint",), "R1 gercek agac: tanim frontmatter'i gecerli"),
    ("claude/commands/*.md", ("O:frontmatter_lint",), "R1 gercek agac"),
    ("claude/skills/*/SKILL.md", ("O:frontmatter_lint",), "R1 gercek agac"),
    ("claude/rules/*.md", ("O:frontmatter_lint", "O:core_fiziksel_kopya"),
     "R1 gercek agac (UYARI 0: paths tirnakli) + inspector A3 paths ayristirmasi"),
    # 2026-10-29 T-ADT-OTURUM-LOGOFF — AYRI satirlar; sap_adt_lib birlesimi 26→27 ⇒
    # `b0_secim` P3 pinli sayisi BIRLIKTE guncellendi.
    ("scripts/sap_adt_lib.py", ("O:adt_oturum_kapatma",),
     "`_oturumu_kapat` / `_sonlandirici_kapat` / `new_session` eski oturum kapatma / weakref.finalize"),
    ("scripts/run_sql_query.py", ("O:adt_oturum_kapatma", "O:sql_sure_birimi"),
     "gercek giris noktasi: cikista oturum kapatma + Execution time ms etiketi / JSON anahtarlari"),
    ("scripts/sap_client.py", ("O:sql_sure_birimi",),
     "`run_sql_query` execution_time_ms + geriye uyumlu execution_time (ms)"),
    # 2026-11-02 Issue #381. Validator satirlarina BILEREK eklenmedi: b0_secim P2 birlesim
    # sayisi check_ui5_freestyle_traps icin pinli (10; Q386 ile 9->10) — baglanti istenirse ikisi birlikte guncellenir.
    ("playbook/templates/ui5-freestyle/**", ("O:ui5_freestyle_sablon", "O:ui5_ortak_kutuphane_sablonu"),
     "freestyle UI5 sablonu: kutuphanesiz govde (app-bagimsiz/) + surum parcalari + ortak kutuphane (library/) + "
     "tuketici app (app/) + backend referansi"),
    # 2026-11-27 UI5 library kipi: dort aracin library dali + library sablonu (T1/T2 + gercek build E1).
    ("playbook/templates/ui5-freestyle/library/**", ("O:ui5_library_kipi",),
     "library sablonu: build Flat + generateResourcesJson, deploy afterTask library gorevi"),
    # 2026-11-28: kutuphane tanimi (checklist_check FE + traps + filter ortak) — tuketiciler birlikte kosar.
    ("scripts/utils/ui5_kutuphane.py", ("O:ui5_kutuphane", "O:checklist_check", "V:check_ui5_freestyle_traps",
                                        "V:check_filter_search_pattern"),
     "UI5 reuse library kaynak tanimi: src/ alti .library koku"),
    ("scripts/deploy_ui.py", ("O:ui5_library_kipi",),
     "proje_tipi/kutuphane_mi/kutuphane_kaynak_koku/kutuphane_dist_engeli + library-preload canli dogrulama"),
    ("scripts/verify_ui_static_assets.py", ("O:ui5_library_kipi",), "library kaynak koku src/<ns-yolu>"),
    ("scripts/hooks/_pbe_ui.py", ("O:ui5_library_kipi",), "library src/** kapsami + kaynak_kokunden_uygulama"),
    ("scripts/fetch_ui_source.py", ("O:ui5_library_kipi",),
     "library geri kurma + build urunleri + --damgala kaynak koku + --eslik OLCULEMEDI"),
    # 2026-11-08 DEV_CORE #413 — AYRI satirlar; sap_adt_lib birlesimi 32→33 (main #412 sonrasi) ⇒ `b0_secim` P3
    # pinli sayisi BIRLIKTE guncellendi.
    ("scripts/sap_adt_lib.py", ("O:enhs_badi_spot",),
     "enhs_* yardimcilari + get/create/write/activate_enhancement_spot + activate_object object_type"),
    ("scripts/populate_badi_spot.py", ("O:enhs_badi_spot",),
     "CLI: GET -> degistir -> TAM PUT -> aktive -> readback"),
    # 2026-11-11 DEV_CORE #415 (Q402) — AYRI satirlar (b0_secim'de bu dosyalara pinli sayi YOK).
    ("scripts/object_types.py", ("O:enhs_tip_yuzeyi",),
     "ENHS girdisi + generic_islemler + islem_reddi + get_source_url islem='kaynak'"),
    ("scripts/sap_client.py", ("O:enhs_tip_yuzeyi",),
     "delete_object/get_object_metadata/run_atc_check islem + push_object kaynak URL'i once"),
    ("mcp_servers/sap_adt/tools/query.py", ("O:enhs_tip_yuzeyi",),
     "adt_atc_check atc_kapsam_disi on-reddi + adt_lock_check islem='kilit'"),
    ("scripts/run_atc_check.py", ("O:enhs_tip_yuzeyi",), "atc_bulgulari islem='atc'"),
    # 2026-11-11 Q403 / DEV_CORE #416 — AYRI satirlar (paralel PR'larla cakismasin); sap_adt_lib'e satir
    # EKLENMEDI (b0_secim P3 birlesimi degismez).
    *[(y, ("O:q403_ns_ad_kardesleri",), "#416: musteri ad alani karari ad_politikasi (CLI/kanca/envanter)")
      for y in ("scripts/utils/ad_politikasi.py", "scripts/push_textpool.py", "scripts/pull_msag_textpool.py",
                "scripts/scaffold_classic_program.py", "scripts/build_cbo_inventory.py",
                "scripts/hooks/_pbe_msag_textpool.py")],
    # 2026-11-15 namespace tesisati — AYRI satirlar; sap_adt_lib'e satir EKLENMEDI (b0_secim P3 birlesimi
    # degismez; sap_adt_lib degisikligi tam suitte ve ad_politikasi satiriyla secilir).
    *[(y, ("O:namespace_tesisat",), "namespace tesisati: /<NS>/ + Y adlari eski betiklerde (G1-G6, #9-#14)")
      for y in ("scripts/utils/ad_politikasi.py", "scripts/sap_client.py", "scripts/download_object.py",
                "scripts/download_ddic_objects.py", "scripts/bootstrap_package.py", "scripts/populate_cds_views.py",
                "scripts/gen_field_table.py", "scripts/program_to_spec.py", "scripts/check_ui_odata_refs.py",
                "scripts/create_rap_service.py", "scripts/sap_set_object_description.py",
                "scripts/create_lock_object.py", "scripts/init_project.py", "scripts/genericize_common.py")],
    # 2026-11-29 DEV_CORE #453 (B115): push ad kapisi uc katmanda + R3TR satiri. AYRI satirlar.
    ("scripts/object_types.py", ("O:push_ad_kapisi",), "`push_ad_alani_hatasi` karar fonksiyonu + L-grup istisnasi"),
    ("scripts/sap_client.py", ("O:push_ad_kapisi",),
     "push_object / push_class_include ad kapisi (kilitten ONCE) + R3TR 2xx satiri"),
    ("scripts/push_object.py", ("O:push_ad_kapisi",), "CLI ad kapisi exit 2 (baglanti/transport oncesi)"),
    ("scripts/utils/ad_politikasi.py", ("O:push_ad_kapisi",), "musteri_adi_mi + red metni (MSYS ipucu)"),
    # #462 (B116) + #451 (B117)
    ("scripts/ix_doctor.py", ("O:ix_doctor_pyright_lsp",), "1d2 `_pyright_lsp_kontrol` + katman1 kablolamasi"),
    ("scripts/team_setup.py", ("O:ix_doctor_pyright_lsp",), "npm_clis pyright pini (T1/T2) + npm tam yol / baslatma hatasi (N1-N3)"),
    ("playbook/howto-cekirdek-guncelleme.md", ("O:ix_doctor_pyright_lsp",), "§5d pyright surum satiri (T2)"),
    ("scripts/inspector.py", ("O:inspector_a3_proje_disi",), "A3 proje ici/disi sinifi + eslesici"),
    # B119: kutuphane katmani ad kapisi — sap_adt_lib satiri EKLENDI (b0_secim P3 34 -> 35 birlikte).
    *[(y, ("O:lib_ad_kapisi",), "B119 ADR 0005-A ad kapisi (lib/SAPClient/cıplak-session betik)")
      for y in ("scripts/sap_adt_lib.py", "scripts/object_types.py", "scripts/sap_client.py",
                "scripts/populate_domains.py", "scripts/populate_tables.py", "scripts/populate_lock_objects.py",
                "scripts/populate_message_class.py", "scripts/push_bo_atomic.py", "scripts/create_rap_service.py",
                "scripts/utils/ad_politikasi.py", "scripts/activate_object.py", "scripts/syntax_check.py")],
]

# Fixture DİZİNİNE dokunulduğunda o fixture koşar. Bölüm-1/OZEL adları dizin adıyla
# birebirdir; bölüm-2/3 korpuslarının dizin adları farklı olduğu için burada eşlenir.
# ⚠ Bu kural harita-tamlık kontrolünde SAYILMAZ (yoksa kontrol boş bir tören olurdu:
# her fixture kendi dizini üzerinden "kapsanmış" görünürdü).
FIXTURE_DIZIN_BIRIMI: dict[str, tuple[str, ...]] = {
    "av02_project_config_bom": ("R:AV-02",),
    "av03_genericize_sap_user": ("R:AV-03",),
    "av13_worklist_classify": ("R:AV-13",),
    "pre_tool_guard": ("G",),
}


def _desen_regex(desen: str) -> re.Pattern:
    """`**` = herhangi (bölü dahil) · `*` = tek segment içi · gerisi literal."""
    parca, i = [], 0
    while i < len(desen):
        if desen.startswith("**", i):
            parca.append(".*")
            i += 2
        elif desen[i] == "*":
            parca.append("[^/]*")
            i += 1
        else:
            parca.append(re.escape(desen[i]))
            i += 1
    return re.compile("^" + "".join(parca) + "$")


def _repo_goreli(yol: str) -> str | None:
    """Verilen yolu repo-köküne göreli POSIX yoluna çevir; repo dışıysa None."""
    kok = HERE.parent
    try:
        p = Path(yol)
        mutlak = p if p.is_absolute() else (Path.cwd() / p)
        # resolve(): junction/symlink ve `..` normalize edilir. Dosya var olmak
        # ZORUNDA değil (silinmiş dosya da geçerli girdidir) → strict=False.
        return mutlak.resolve().relative_to(kok.resolve()).as_posix()
    except Exception:
        return None


def _eslesme(rel: str) -> tuple[set[str] | None, str]:
    """(birimler | None, gerekçe). None = haritada YOK → çağıran TAM süiteye düşer."""
    parca = rel.split("/")
    if len(parca) >= 3 and parca[0] == "tests" and parca[1] == "fixtures":
        ad = parca[2]
        if ad in {a for a, _ in OZEL_TESTLER}:
            return {f"O:{ad}"}, "fixture dizini"
        if ad in VALIDATORS:
            return {f"V:{ad}"}, "fixture dizini (bölüm-1)"
        if ad in FIXTURE_DIZIN_BIRIMI:
            return set(FIXTURE_DIZIN_BIRIMI[ad]), "fixture dizini (bölüm-2/3)"
        return None, f"tanınmayan fixture dizini: {ad}"

    birimler: set[str] = set()
    gerekceler: list[str] = []
    for desen, br, gerekce in HARITA:
        if _desen_regex(desen).match(rel):
            birimler |= set(br)
            gerekceler.append(gerekce)
    if not gerekceler:
        return None, "haritada desen yok"
    return birimler, " + ".join(dict.fromkeys(gerekceler))


def _tam_notu(rel: str, br: set[str], gerekce: str) -> str:
    """TAM'a düşen ama haritada AÇIK birimleri de olan dosyanın satırı (Q413, 2026-12-05).

    Karar değişmez (fail-closed TAM); satır yalnız haritadaki açık birimleri de BASAR ki
    `--listele` çıktısından kardeş listesi okuyan (B0-KADANS) bu dosyada boş liste
    üretmesin. Kaynak tek: birimler HARITA'dan, ikinci bir liste tutulmaz.
    """
    acik = sorted(b for b in br if b != TAM)
    ek = f" + {', '.join(acik)}" if acik else ""
    return f"{rel} → TAM süite{ek} ({gerekce})"


def birimleri_sec(dosyalar: list[str]) -> tuple[set[str] | None, list[str]]:
    """(seçim | None, görünür notlar). None = TAM süite (fail-closed)."""
    notlar: list[str] = []
    if not dosyalar:
        return None, ["--degisen listesi BOŞ → TAM süite (fail-closed)"]

    secim: set[str] = set()
    tam = False
    for ham in dosyalar:
        rel = _repo_goreli(ham)
        if rel is None:
            notlar.append(f"repo DIŞI/çözülemeyen yol: {ham} → TAM süite")
            tam = True
            continue
        br, gerekce = _eslesme(rel)
        if br is None:
            notlar.append(f"bilinmeyen dosya {rel} → TAM süite ({gerekce})")
            tam = True
            continue
        if TAM in br:
            notlar.append(_tam_notu(rel, br, gerekce))
            tam = True
            continue
        if not br:
            # AÇIKÇA boş bildirilmiş desen (bugün HARITA'da örneği yok — dal, gelecekte
            # "bu korpusu hiç ilgilendirmeyen" bir alan eklenirse diye duruyor ve
            # b0_secim N6'da ölçülüyor). Sessizlik yok: karar satır olarak basılır.
            notlar.append(f"{rel} → bu korpusta ilgili fixture YOK ({gerekce})")
            continue
        notlar.append(f"{rel} → {', '.join(sorted(br))}")
        secim |= br
    return (None, notlar) if tam else (secim, notlar)


def harita_tamlik() -> list[tuple[str, str, bool, str]]:
    """TAM koşumda vektör: (kısa-ad, açıklama, ok, detay).

    Her fixture haritada anılıyor mu (yeni fixture + güncellenmemiş harita = sessiz
    kapsam-dışı) + haritada tanımsız birim var mı (yazım hatası = sessiz seçmeme).
    """
    tanimli = ({f"V:{n}" for n in VALIDATORS}
               | {f"O:{a}" for a, _ in OZEL_TESTLER}
               | {f"R:{k}" for k, _, _ in REGRESYON}
               | {"G"})
    anilan: set[str] = set()
    for _, br, _ in HARITA:
        anilan |= {b for b in br if b != TAM}

    kapsanmayan = sorted(tanimli - anilan)
    hayalet = sorted(anilan - tanimli)
    return [
        ("HARİTA-TAMLIK/kapsam", "her fixture haritada anılıyor", not kapsanmayan,
         f"haritada anılmayan birim(ler)={kapsanmayan} → `--degisen` bunları ASLA seçemez; "
         f"HARITA'ya satır ekle"),
        ("HARİTA-TAMLIK/hayalet", "haritada tanımsız birim yok", not hayalet,
         f"tanımsız birim(ler)={hayalet} (yazım hatası?)"),
    ]


# ── BÖLÜM 4: KİP KOŞABİLİRLİĞİ (2026-08-29, kayıt Q210) ──────────────────────────
# NEDEN VAR (ölçüldü, brif değil): süit koşucuların YALNIZ TABANINI koşuyordu. Mutasyon
# kipleri hiçbir kapıda koşmadığı için SESSİZCE çürüyordu — 34 koşucu / 108 kip tek seferlik
# tarandığında **3 kip Traceback** veriyordu (`fm_imza_doc_sync` çağrı biçimi ·
# `std_tablo_include_kapsami` iki kipi: mutant kopya kardeş modülü bulamıyor). İkisi de
# HAFTALARDIR bozuktu ve reçetedeki "X/Y düşmeli" pinleri o süre boyunca DOĞRULANAMAZDI.
#
# ⚠ KAPSAM BİLİNÇLİ OLARAK DAR — ÜÇ ÖLÇÜLMÜŞ SINIR:
#  1. KOŞUCU-BAŞINA BİR KİP (kip-başına DEĞİL). Ölçüm: tüm 108 kip +378,5 sn (süit
#     283 → 662 sn) ⇒ 600 sn'lik pratik tavanı aşardı (>10 dk koşumlar bu evde SIGTERM
#     yiyor). Koşucu-başına ilk kip **+78,2 sn** (283 → ~361 sn). Bugünkü çöken 3 kip
#     2 koşucudan geliyordu ve ikisi de bu daraltmayla YAKALANIRDI (kurulum/çağrı
#     kusurları koşucu-başınadır, kip-başına değil).
#  2. ÖLÇÜT YALNIZ "KOŞABİLDİ Mİ" — mutasyonun bir şeyi DÜŞÜRÜP düşürmediğine BAKMAZ.
#     Gerekçe ölçüldü: kimi kip sonucu ortama duyarlıdır (`atc_p1_sonuc --mutasyon-stdin`
#     `PYTHONUTF8` set edilmiş kabukta 22/22, edilmemişte 21/22) ⇒ "düşmeli" ölçütü
#     süiti ortama bağlar. Korpus GÜCÜ `run_battery`nin işidir, süitin değil.
#  3. Bu bir GATE DEĞİL, mevcut süitin kapsam satırıdır: yeni kural getirmez, yalnız
#     "var olan kanıt araçları hâlâ çalışıyor mu" sorusunu sorar.
KIP_ZAMAN_ASIMI = 300


def kip_kosabilirligi(secim_kosucu: set[str] | None = None) -> tuple[int, int, list[str]]:
    """(geçen, toplam, hatalar) — her kipli koşucunun İLK kipi çökmeden ve süresinde koşuyor mu?

    `secim_kosucu` (Q354 `--parca`): verilirse YALNIZ bu dizin adlı koşucular. `None` =
    bugünkü davranış (hepsi).
    """
    sys.path.insert(0, str(HERE))
    try:
        import run_battery as RB           # type: ignore  # noqa: N814
    except Exception as exc:               # pragma: no cover
        return 0, 1, [f"run_battery yüklenemedi: {exc} (kip kapsamı ÖLÇÜLEMEDİ)"]

    gecen = toplam = 0
    hatalar: list[str] = []
    for kosucu in sorted(FIXTURES.glob("*/run.py")):
        if secim_kosucu is not None and kosucu.parent.name not in secim_kosucu:
            continue
        _t0 = time.perf_counter()
        try:
            kipler, _kaynak = RB.kipleri_kesfet(kosucu.read_text(encoding="utf-8",
                                                                 errors="replace"))
        except Exception as exc:           # pragma: no cover
            toplam += 1
            hatalar.append(f"{kosucu.parent.name}: keşif hatası {exc}")
            _birim_kostu(f"K:{kosucu.parent.name}", _t0)
            continue
        if not kipler:
            continue                       # kipsiz koşucu bu bölümün konusu değil
        kip = kipler[0]
        toplam += 1
        kod, cikti, _sure = RB.kos([sys.executable, str(kosucu), kip],
                                   HERE.parent, KIP_ZAMAN_ASIMI)
        etiket, _ok = RB.mutasyon_karari(kod, cikti, None, None)
        # "KOŞABİLDİ" = çökmedi · kipi reddetmedi · kurulum yapamadan durmadı · süresinde
        # bitti. ZAMAN-ASIMI (Q413, 2026-12-05): eskiden rc=124 DUSTU sayılıp "koştu" diye
        # geçiyordu; bitmeyen kip koşabilmiş sayılmaz. Ölçüm: son iki CI koşusunda (47500711553
        # · 47134713174) en yavaş K: birimi 160,8 / 160,1 s < KIP_ZAMAN_ASIMI 300 s.
        # OLDURULDU / SONUCSUZ (Q414, 2026-12-05): dışarıdan öldürülen ya da raporunu basmadan
        # rc≠0 ile biten kip de koşabilmiş sayılmaz (etiket tanımı: run_battery.mutasyon_karari).
        if etiket in ("COKTU", "KIP-RED", "KURULAMADI", "ZAMAN-ASIMI", "OLDURULDU", "SONUCSUZ"):
            sebep = " | ".join(s.strip() for s in cikti.splitlines()[-3:])[:300].strip()
            # ⛔ SEBEPSİZ ARIZA RAPORLANMAZ (2026-08-29, CI run 33265820879): iki koşucu
            # `KURULAMADI(rc=2): ` diye BOŞ mesajla düştü (teşhis sebebini kendi stdout
            # swap penceresine basıyorlardı). Koşucu tarafı düzeltildi; bu satır SÜİTİN
            # kendi güvencesidir — çıktı üretmeden ölen HERHANGİ bir koşucuda sebep
            # alanı asla boş kalmaz, yoksa CI logu "arıza var, sebep yok" der.
            if not sebep:
                sebep = ("<KOŞUCU HİÇ ÇIKTI ÜRETMEDİ — sebep bilinmiyor; koşucuyu elle "
                         f"koş: python {kosucu.as_posix()} {kip}>")
            hatalar.append(f"{kosucu.parent.name} {kip} → {etiket}(rc={kod}): {sebep}")
        else:
            gecen += 1
        _birim_kostu(f"K:{kosucu.parent.name}", _t0)
    return gecen, toplam, hatalar


def run_validator(name: str, fixture_dir: Path) -> tuple[int, str]:
    script = VALIDATORS_DIR / f"{name}.py"
    env = os.environ.copy()
    # Sizinti onleme: parent surecten IX_*/CLAUDE_PROJECT_DIR miras alinmaz.
    for k in list(env):
        if k == "CLAUDE_PROJECT_DIR" or k.startswith("IX_"):
            env.pop(k, None)
    env["CLAUDE_PROJECT_DIR"] = str(fixture_dir)
    proc = subprocess.run(
        [sys.executable, str(script)],
        cwd=str(fixture_dir),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def run_ozel(ad: str) -> tuple[int, str]:
    """tests/fixtures/<ad>/run.py — kendi P/N senaryolarini kosan bagimsiz fixture."""
    script = FIXTURES / ad / "run.py"
    env = os.environ.copy()
    for k in list(env):
        if k == "CLAUDE_PROJECT_DIR" or k.startswith("IX_"):
            env.pop(k, None)
    proc = subprocess.run(
        [sys.executable, str(script)],
        cwd=str(HERE.parent),          # repo koku (fixture kendi izolasyonunu kurar)
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")
# =============================================================================
# BÖLÜM 2 — REGRESYON VEKTÖRLERİ (bug-avı 2026-08-01: AV-02 / AV-03 / AV-13)
#
# Bunlar validator DEĞİL, kütüphane-seviyesi davranışlardır (yaml-parser, sızıntı-deseni,
# üç-değerli sınıflama) → yukarıdaki bad/good subprocess kalıbına girmezler. Aynı TEK
# giriş noktasından koşsunlar diye buraya kablolandılar: `python tests/run_fixture_tests.py`.
# =============================================================================
REPO = HERE.parent
for _p in (REPO / "scripts", REPO / "scripts" / "utils"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))


def _sonuc(ad: str, ok: bool, detay: str = "") -> tuple:
    return (ad, ok, detay)


def av02_kontrolleri() -> list[tuple]:
    """BOM'lu project.yaml ilk anahtarı BOZMAMALI (AV-02).

    Kök: `read_text(encoding="utf-8")` BOM'u metnin İÇİNDE bırakır → ilk anahtar
    '\\ufeffsap_profile' olur → cfg("sap_profile") None → MCP profil katmanı fail-closed'a
    düşer ve TÜM SAP tool yüzeyi sessizce yalnız `ping`e iner.
    """
    import tempfile
    from utils import project_config as pc  # type: ignore

    fx = FIXTURES / "av02_project_config_bom"
    out = []

    beklenen = {"sap_profile": "s4_private", "release": "2025",
                "master_language": "TR", "source_root": "SOURCE_CODES"}

    for ad in ("bomsuz.yaml", "bomlu.yaml"):
        pc._yaml_lite.cache_clear()
        d = pc._yaml_lite(str(fx / ad))
        out.append(_sonuc(f"AV-02 parse {ad}", d == beklenen, f"alındı={d}"))

    # En güçlü ifade: BOM'lu ve BOM'suz AYNI sözlüğü vermeli (bayt-eş davranış).
    pc._yaml_lite.cache_clear(); a = pc._yaml_lite(str(fx / "bomsuz.yaml"))
    pc._yaml_lite.cache_clear(); b = pc._yaml_lite(str(fx / "bomlu.yaml"))
    out.append(_sonuc("AV-02 BOM'lu == BOM'suz (regresyon çapası)", a == b, f"{a} vs {b}"))

    # 3. BAĞLAM — CRLF: git `.gitattributes`'ta `*.yaml text eol=lf` olduğu için CRLF'li
    # bir fixture DOSYAYA YAZILAMAZ (commit'te LF'e normalize edilir → test sessizce
    # anlamsızlaşırdı). Bu yüzden CRLF varyantı KOŞUM ANINDA türetilir.
    tmp = Path(tempfile.mkdtemp())
    ham = (fx / "bomlu.yaml").read_bytes().replace(b"\n", b"\r\n")
    (tmp / "crlf.yaml").write_bytes(ham)
    pc._yaml_lite.cache_clear()
    d = pc._yaml_lite(str(tmp / "crlf.yaml"))
    out.append(_sonuc("AV-02 3.bağlam BOM+CRLF (Windows/PowerShell şekli)",
                      d == beklenen, f"alındı={d}"))

    # Yozlaşmış girdiler: çökmemeli, boş sözlük dönmeli.
    for ad in ("yalniz_bom.yaml", "bos.yaml"):
        pc._yaml_lite.cache_clear()
        d = pc._yaml_lite(str(fx / ad))
        out.append(_sonuc(f"AV-02 yozlaşmış {ad} → {{}} (çökme yok)", d == {}, f"alındı={d}"))

    # KABLOLAMA (kod ≠ kablolama): asıl sonuç zinciri — BOM'lu project.yaml ile MCP
    # tool yüzeyi çökmemeli. `_profile.aktif_profil()` None dönerse yalnız `ping` açılır.
    eski = os.environ.get("CLAUDE_PROJECT_DIR")
    try:
        proj = Path(tempfile.mkdtemp())
        (proj / "project.yaml").write_bytes((fx / "bomlu.yaml").read_bytes())
        os.environ["CLAUDE_PROJECT_DIR"] = str(proj)
        pc._yaml_lite.cache_clear()
        prof_okundu = pc.sap_profile()
        sys.path.insert(0, str(REPO / "mcp_servers" / "sap_adt"))
        import _profile  # type: ignore
        aktif = _profile.aktif_profil()
        acik = _profile.uygun_mu(("all",), aktif)
        out.append(_sonuc("AV-02 KABLOLAMA: BOM'lu yaml → MCP tool yüzeyi AÇIK kalır",
                          prof_okundu == "s4_private" and aktif == "s4_private" and acik,
                          f"cfg={prof_okundu!r} aktif_profil={aktif!r} tool_acik={acik}"))
    finally:
        if eski is None:
            os.environ.pop("CLAUDE_PROJECT_DIR", None)
        else:
            os.environ["CLAUDE_PROJECT_DIR"] = eski
        pc._yaml_lite.cache_clear()

    return out


def _av03_vektorler(p: Path) -> list[tuple[int, str]]:
    """`<beklenen-sayı>\\t<metin>` satırlarını oku; {{D}}/{{d}} ikame et."""
    ciftler = []
    for ham in p.read_text(encoding="utf-8-sig").splitlines():
        if not ham.strip() or ham.lstrip().startswith("#"):
            continue
        sayi, _, metin = ham.partition("\t")
        ciftler.append((int(sayi.strip()), metin.replace("{{D}}", "D").replace("{{d}}", "d")))
    return ciftler


def av03_kontrolleri() -> list[tuple]:
    """SAP kullanıcı-adı deseni: küçük harf + rakam soneki YAKALANMALI, placeholder MUAF."""
    import genericize_common as G  # type: ignore

    fx = FIXTURES / "av03_genericize_sap_user"
    out = []
    for dosya, etiket in (("sizinti.txt", "POZİTİF"), ("temiz.txt", "NEGATİF")):
        sapan = []
        for beklenen, metin in _av03_vektorler(fx / dosya):
            bulunan = G.sap_user_sizintilari(metin)
            if len(bulunan) != beklenen:
                sapan.append(f"{metin!r}: beklenen={beklenen} bulunan={bulunan}")
        out.append(_sonuc(f"AV-03 {etiket} vektörler ({dosya})", not sapan,
                          "; ".join(sapan[:4])))

    # ⚠ Bu dosyadaki örnek token'lar da PARÇALI kurulur — bu dosya da taranıyor
    # (ilk taslakta buraya literal yazmıştım; gerçek commit onu ihlal saydı).
    d, U = chr(100), chr(68)
    # KABLOLAMA: desen tek başına değil, gate'in çağırdığı `sizintilari_bul` üzerinden
    # de görünmeli (guard'lar bu fonksiyonu kullanır — kod ≠ kablolama).
    idp = G.id_pattern()
    bulgular = G.sizintilari_bul("kullanici " + d + "_sampleuser sisteme baglandi", idp)
    turler = {tur for _, tur in bulgular}
    out.append(_sonuc("AV-03 KABLOLAMA: sizintilari_bul bağlamlı küçük-harf kimliği raporlar",
                      "SAP kullanıcı adı" in turler, f"bulgular={bulgular}"))

    # ŞİDDET/BAĞLAM AYRIMI — FP'yi 4'ten 0'a indiren tasarım kararının birebir çapası:
    # aynı küçük-harf token bağlamsız satırda SESSİZ, kimlik satırında YAKALANIR.
    baglamsiz = "toplam = " + d + "_total + " + d + "_rows"
    baglamli = "ADT_SAP_USER=" + d + "_svcuser01"
    out.append(_sonuc("AV-03 bağlam ayrımı: bağlamsız SESSİZ / bağlamlı YAKALANIR",
                      G.sap_user_sizintilari(baglamsiz) == []
                      and len(G.sap_user_sizintilari(baglamli)) == 1,
                      f"bağlamsız={G.sap_user_sizintilari(baglamsiz)} "
                      f"bağlamlı={G.sap_user_sizintilari(baglamli)}"))

    # 3. BAĞLAM — placeholder muafiyetinin GERÇEK kaynağı: şablon projesi metni.
    # (2026-07-10 vakası: kendi README şablonumuz FP'ye takılmıştı; muafiyet o yüzden var.)
    sablon = ("ADT_SAP_USER=" + U + "_XXXXXXX\n# ornek: " + U + "_NNNNNN\n"
              "kucuk yazim (user satiri): " + d + "_xxxx\n")
    out.append(_sonuc("AV-03 3.bağlam: şablon placeholder'ları hâlâ MUAF (FP yok)",
                      G.sap_user_sizintilari(sablon) == [],
                      f"bulunan={G.sap_user_sizintilari(sablon)}"))
    return out


def av13_kontrolleri() -> list[tuple]:
    """Üç-değerli sınıflama: okunamayan sürüm ASLA PHANTOM/STALE'e katlanmamalı."""
    import json as _json

    import worklist_audit as W  # type: ignore

    fx = FIXTURES / "av13_worklist_classify" / "siniflama.json"
    veri = _json.loads(fx.read_text(encoding="utf-8-sig"))
    out = []

    # --- sınıflama matrisi (9 vektör) ---
    orijinal_ve, orijinal_op = W._version_exists, W._object_package
    sapan = []
    try:
        W._object_package = lambda *a, **k: None
        for c in veri["siniflama"]:
            sirali = iter([c["has_active"], c["has_inactive"]])
            W._version_exists = lambda adt, uri, ver, _s=sirali: next(_s)
            r = W._classify(None, None, {"uri": "/x", "name": "N", "type": "CLAS/OC"})
            if r["class"] != c["beklenen"]:
                sapan.append(f"({c['has_active']},{c['has_inactive']}) "
                             f"beklenen={c['beklenen']} alınan={r['class']}")
    finally:
        W._version_exists, W._object_package = orijinal_ve, orijinal_op
    out.append(_sonuc("AV-13 sınıflama matrisi (9 vektör)", not sapan, "; ".join(sapan)))

    # --- 3. BAĞLAM: bir alt katman — HTTP durum kodu → üç değer eşlemesi ---
    class _SahteCevap:
        def __init__(self, kod): self.status_code = kod

    class _SahteOturum:
        def __init__(self, kod): self.kod = kod
        def get(self, *a, **k):
            if self.kod == "EXCEPTION":
                raise OSError("ağ koptu")
            return _SahteCevap(self.kod)

    class _SahteAdt:
        def __init__(self, kod): self.session, self.url = _SahteOturum(kod), "http://x"

    sapan = []
    for c in veri["durum_kodlari"]:
        alinan = orijinal_ve(_SahteAdt(c["status"]), "/uri", "active")
        if alinan is not c["beklenen"]:
            sapan.append(f"status={c['status']} beklenen={c['beklenen']} alınan={alinan}")
    out.append(_sonuc("AV-13 3.bağlam: HTTP durum → üç-değer eşlemesi (9 kod)",
                      not sapan, "; ".join(sapan)))

    # --- çıkış-kodu sözleşmesi: bilinmeyen varken "commit güvenli" (0) DENMEZ ---
    sapan = []
    for real, unknown, beklenen in (([], [], 0), ([], ["u"], 2), (["r"], [], 1), (["r"], ["u"], 1)):
        alinan = W._exit_kodu(real, unknown)
        if alinan != beklenen:
            sapan.append(f"real={bool(real)} unknown={bool(unknown)} "
                         f"beklenen={beklenen} alınan={alinan}")
    out.append(_sonuc("AV-13 çıkış-kodu sözleşmesi (0/1/2)", not sapan, "; ".join(sapan)))
    return out


# (birim-kimliği, başlık, fonksiyon) — kimlik `--degisen` haritasında `R:<id>` olarak anılır.
REGRESYON = [
    ("AV-02", "AV-02 project_config BOM", av02_kontrolleri),
    ("AV-03", "AV-03 genericize SAP kullanıcı deseni", av03_kontrolleri),
    ("AV-13", "AV-13 worklist üç-değerli sınıflama", av13_kontrolleri),
]


def regresyon_kos(secim: set[str] | None = None) -> tuple[int, int]:
    """(gecen, toplam) — ayrıntıyı basar. `secim` verilirse yalnız seçili AV'ler koşar."""
    gecen = toplam = 0
    print("\n=== REGRESYON VEKTÖRLERİ (bug-avı 2026-08-01) ===")
    # ⚠ ZORUNLU FLUSH — `worklist_audit` import-ANINDA sys.stdout'u YENİ bir
    # TextIOWrapper ile değiştiriyor (worklist_audit.py:36-40, win32 dalı). Eski
    # wrapper'daki henüz boşaltılmamış çıktı bu sırada KAYBOLUYOR: ilk koşumda bu
    # dosyanın 24 satırlık raporu 6 satıra düşmüş, buna rağmen "24/24 PASS" yazmıştı
    # (sessiz çıktı kaybı — "PASS ≠ baktı"). Import'lardan ÖNCE boşalt.
    sys.stdout.flush()
    sys.stderr.flush()
    for birim, baslik, fn in REGRESYON:
        if secim is not None and f"R:{birim}" not in secim:
            print(f"  [ATLANDI — seçim modu] {baslik}")
            continue
        _t0 = time.perf_counter()
        try:
            sonuclar = fn()
        except Exception as exc:  # noqa: BLE001
            print(f"  [DOĞRULANAMADI] {baslik}: {type(exc).__name__}: {exc}")
            toplam += 1
            _birim_kostu(f"R:{birim}", _t0)
            continue
        _birim_kostu(f"R:{birim}", _t0)
        for ad, ok, detay in sonuclar:
            toplam += 1
            gecen += 1 if ok else 0
            print(f"  [{'PASS' if ok else 'FAIL'}] {ad}")
            if not ok:
                print(f"         -> {detay}")
        # Her blok sonunda boşalt: SONRAKİ bileşenin import'u stdout'u değiştirebilir
        # ve bu bloğun çıktısını yutabilir (yukarıdaki worklist_audit notu).
        sys.stdout.flush()
    return gecen, toplam


# =============================================================================
# PARÇALAMA — `--parca i/N` + `--parca-birlestir N <dizin>` (Q354 Faz 1, 2026-09-26)
#
# NEDEN: CI tek iş, süit sıralı ve CI süresinin ~%95'i (ölçüldü: main run 36257377466
# → süit 302 sn / iş 318 sn). Süit N matris işine bölünür, `gates` toplayıcısı birleştirir.
#
# ⛔ EN ÖNEMLİ DEĞİŞMEZ — TAMLIK: bir birim HİÇBİR parçada koşmazsa bu SESSİZ olmamalı.
#    Parçalar yeşil olsa bile (her biri yalnız KENDİ listesini koşar) eksik birim görünmez;
#    bu yüzden toplayıcı `--parca-birlestir` parçaların KOŞTUĞU (planladığı değil) birim
#    kümelerinin birleşimini KAYITTAN bağımsız türetilen evrenle kıyaslar: eksik · çift ·
#    fazla · plan sapması · planlanan≠koşulan · evren özeti · parça rc → herhangi biri FAIL.
#    Kıyas `parcala()`ya GÜVENMEZ: bölme kusurlu olsa bile (birim düşüren/çoğaltan)
#    evren kıyası yakalar — `parca_tamlik` fixture'ı bunu bozuk bölmeyle ölçer.
#
# EVREN KAYITTAN türetilir (elle liste YOK): VALIDATORS + OZEL_TESTLER + REGRESYON + `G`
# (guard korpusu) + `H` (harita-tamlık) + `K:<koşucu>` (bölüm 4, kipli koşucular — keşif
# `kip_kosabilirligi` ile AYNI fonksiyon). Kayda satır ekleyen PR otomatik bir parçaya girer.
#
# DENGE sürelerle (LPT: ağır birim önce, en hafif parçaya): `fixture_sure_agirlik.json`
# yalnız DENGEYİ etkiler, KAPSAMI DEĞİL — dosya bozuk/eksik olsa bile bölme deterministik
# kalır (tüm parçalar aynı commit'te aynı dosyayı okur) ve tamlık evrenden ölçülür.
# `--parca` verilmezse bu blok HİÇ çağrılmaz (bugünkü TAM koşum birebir).
# =============================================================================
AGIRLIK_DOSYASI = HERE / "fixture_sure_agirlik.json"
# Sınıf varsayılanı (sn) — ÖLÇÜLDÜ, main CI run 36257377466 (ubuntu-latest, 3c4c2bb):
#   bölüm 1+OZEL 132,5 sn / 141 birim ≈ 0,94 · bölüm 4 168,0 sn / 67 koşucu ≈ 2,5 ·
#   bölüm 3 1,5 sn · bölüm 2 < 0,1 sn. O logda birim başına süre BASILMIYORDU; parça
#   modu artık basar (`[SÜRE]` satırları + rapor JSON'u) → ağırlık dosyası oradan tazelenir.
SINIF_VARSAYILAN_SN = {"V": 0.5, "O": 1.0, "R": 0.1, "G": 1.5, "H": 0.1, "K": 2.5}

# Koşulan birim → süre (sn). Her kipte doldurulur (zararsız); yalnız parça raporu okur.
_KOSULAN: dict[str, float] = {}


def _birim_kostu(birim: str, t0: float) -> None:
    _KOSULAN[birim] = round(time.perf_counter() - t0, 2)


def _kipli_kosucular() -> list[str]:
    """Bölüm 4'ün birimleri — `kip_kosabilirligi` ile AYNI keşif (keşif hatası da birimdir)."""
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    import run_battery as RB               # type: ignore  # noqa: N814
    adlar: list[str] = []
    for kosucu in sorted(FIXTURES.glob("*/run.py")):
        try:
            kipler, _ = RB.kipleri_kesfet(kosucu.read_text(encoding="utf-8", errors="replace"))
        except Exception:                  # noqa: BLE001 — bölüm 4 bunu FAIL sayar; evrende kalmalı
            kipler = ["<keşif-hatası>"]
        if kipler:
            adlar.append(kosucu.parent.name)
    return adlar


def parca_evreni() -> list[str]:
    """TAM koşumun koştuğu birimlerin listesi — KAYITTAN (sıra: bölüm sırası)."""
    evren = [f"V:{n}" for n in VALIDATORS]
    evren += [f"O:{a}" for a, _ in OZEL_TESTLER]
    evren += [f"R:{k}" for k, _, _ in REGRESYON]
    evren += ["G", "H"]
    evren += [f"K:{ad}" for ad in _kipli_kosucular()]
    return evren


def evren_ozeti(evren: list[str]) -> str:
    return hashlib.sha1("\n".join(sorted(evren)).encode("utf-8")).hexdigest()[:16]


def agirliklari_yukle(yol: Path | None = None) -> tuple[dict[str, float], str]:
    """(birim→sn, kaynak açıklaması). Okunamazsa BOŞ + görünür açıklama (varsayılanlar)."""
    yol = AGIRLIK_DOSYASI if yol is None else yol
    try:
        veri = json.loads(yol.read_text(encoding="utf-8"))
        sureler = {str(k): float(v) for k, v in (veri.get("sureler") or {}).items()}
        return sureler, f"{yol.name} ({len(sureler)} ölçülmüş birim; gerisi sınıf varsayılanı)"
    except FileNotFoundError:
        return {}, f"{yol.name} YOK → yalnız sınıf varsayılanları"
    except Exception as exc:               # noqa: BLE001
        return {}, f"{yol.name} OKUNAMADI ({type(exc).__name__}) → yalnız sınıf varsayılanları"


def _agirlik_ms(birim: str, sureler: dict[str, float]) -> int:
    sn = sureler.get(birim)
    if sn is None or sn < 0:
        sn = SINIF_VARSAYILAN_SN.get(birim.split(":", 1)[0], 1.0)
    return max(1, int(round(sn * 1000)))    # tamsayı ms: yük toplamı platformdan bağımsız


def parcala(evren: list[str], n: int,
            sureler: dict[str, float]) -> tuple[list[set[str]], list[int]]:
    """Deterministik LPT bölme → (parça kümeleri, parça yükü ms). Girdi SIRASINDAN bağımsız."""
    if n < 1:
        raise ValueError(f"parça sayısı >= 1 olmalı (alınan {n})")
    goruldu: set[str] = set()
    mukerrer = sorted({b for b in evren if b in goruldu or goruldu.add(b)})
    if mukerrer:
        raise ValueError(f"evrende MÜKERRER birim {mukerrer} — kayıt çift satır taşıyor")
    parcalar: list[set[str]] = [set() for _ in range(n)]
    yuk = [0] * n
    for b in sorted(evren, key=lambda x: (-_agirlik_ms(x, sureler), x)):
        j = min(range(n), key=lambda k: (yuk[k], k))
        parcalar[j].add(b)
        yuk[j] += _agirlik_ms(b, sureler)
    return parcalar, yuk


def parca_birlestir(n: int, dizin: Path) -> tuple[bool, list[str], list[str], dict[str, float]]:
    """TOPLAYICI: (ok, bilgi satırları, hatalar, birleşik ölçülen süreler).

    Rapor dosyaları: `<dizin>/**/parca-*.json` (`--parca-rapor` çıktısı).
    """
    hatalar: list[str] = []
    bilgi: list[str] = []
    evren = parca_evreni()
    evren_k = set(evren)
    sureler, _kaynak = agirliklari_yukle()
    plan, _ = parcala(evren, n, sureler)
    ozet = evren_ozeti(evren)

    raporlar: dict[int, dict] = {}
    dosyalar = sorted(dizin.rglob("parca-*.json")) if dizin.is_dir() else []
    for p in dosyalar:
        try:
            r = json.loads(p.read_text(encoding="utf-8"))
        except Exception as exc:           # noqa: BLE001
            hatalar.append(f"{p.name}: rapor OKUNAMADI ({type(exc).__name__})")
            continue
        i = r.get("parca")
        if not isinstance(i, int) or r.get("toplam_parca") != n or not 1 <= i <= n:
            hatalar.append(f"{p.name}: parça kimliği {i}/{r.get('toplam_parca')} ≠ beklenen 1..{n}/{n}")
            continue
        if i in raporlar:
            hatalar.append(f"parça {i}/{n} İKİ raporla geldi ({p.name})")
            continue
        raporlar[i] = r
    for i in range(1, n + 1):
        if i not in raporlar:
            hatalar.append(f"parça {i}/{n} RAPORU YOK (iş koşmadı / çöktü / artifact yüklenmedi)")

    sayac: dict[str, int] = {}
    birlesik: dict[str, float] = {}
    for i in sorted(raporlar):
        r = raporlar[i]
        kos = r.get("kosulan") or {}
        planlanan = set(r.get("planlanan") or [])
        if r.get("evren_ozeti") != ozet:
            hatalar.append(f"parça {i}: evren özeti {r.get('evren_ozeti')} ≠ yerel {ozet} "
                           f"(farklı commit/kayıtla koşmuş)")
        if planlanan != plan[i - 1]:
            hatalar.append(f"parça {i}: plan SAPMASI — rapor {len(planlanan)} birim, yerel plan "
                           f"{len(plan[i - 1])} (farklı ağırlık/evrenle bölünmüş)")
        eksik_i = sorted(planlanan - set(kos))
        fazla_i = sorted(set(kos) - planlanan)
        if eksik_i:
            hatalar.append(f"parça {i}: planlanıp KOŞMAYAN {len(eksik_i)} birim: {eksik_i[:10]}")
        if fazla_i:
            hatalar.append(f"parça {i}: planda olmayıp koşan {len(fazla_i)} birim: {fazla_i[:10]}")
        if r.get("rc") != 0:
            hatalar.append(f"parça {i}: rc={r.get('rc')} (parçanın kendisi kırmızı)")
        for b, s in kos.items():
            sayac[b] = sayac.get(b, 0) + 1
            if isinstance(s, (int, float)):
                birlesik[b] = float(s)
        olculen = sum(s for s in kos.values() if isinstance(s, (int, float)))
        bilgi.append(f"parça {i}/{n}: {len(kos)} birim koştu · ölçülen {olculen:.1f} sn · "
                     f"fixture-içi ATLA {r.get('fixture_ici_atla', '?')}")

    birlesim = set(sayac)
    eksik = sorted(evren_k - birlesim)
    cift = sorted(b for b, c in sayac.items() if c > 1)
    fazla = sorted(birlesim - evren_k)
    if eksik:
        hatalar.append(f"TAMLIK: HİÇBİR parçada koşmayan {len(eksik)} birim: {eksik[:20]}")
    if cift:
        hatalar.append(f"TAMLIK: BİRDEN ÇOK parçada koşan {len(cift)} birim: {cift[:20]}")
    if fazla:
        hatalar.append(f"TAMLIK: evrende OLMAYAN {len(fazla)} birim koştu: {fazla[:20]}")
    bilgi.insert(0, f"evren {len(evren)} birim (özet {ozet}) · rapor {len(raporlar)}/{n} · "
                    f"birleşim {len(birlesim)} · eksik {len(eksik)} · çift {len(cift)} · "
                    f"fazla {len(fazla)}")
    return not hatalar, bilgi, hatalar, birlesik


def _parca_birlestir_kos(n: int, dizin: Path) -> int:
    print(f"=== PARÇA TOPLAYICI — tamlık ({n} parça · {dizin.as_posix()}) ===")
    try:
        ok, bilgi, hatalar, birlesik = parca_birlestir(n, dizin)
    except Exception as exc:               # noqa: BLE001 — ölçemedim ≠ temiz
        print(f"[DOĞRULANAMADI] toplayıcı çöktü: {type(exc).__name__}: {exc}")
        return 1
    for s in bilgi:
        print(f"  {s}")
    for h in hatalar:
        print(f"  [FAIL] {h}")
    if birlesik:
        en_uzun = sorted(birlesik.items(), key=lambda kv: (-kv[1], kv[0]))[:10]
        print("  en uzun 10 birim: " + " · ".join(f"{b} {s:.1f}s" for b, s in en_uzun))
        cikti = dizin / "olculen-sureler.json"
        try:
            cikti.write_text(json.dumps({"_kaynak": "parca-birlestir (CI parça raporları)",
                                         "sureler": dict(sorted(birlesik.items()))},
                                        ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(f"  ölçülen süreler → {cikti.as_posix()} (ağırlık dosyası adayı)")
        except OSError as exc:
            print(f"  ⚠ ölçülen süreler yazılamadı: {exc}")
    print("  KAPSAM BEYANI: tamlık BİRİM düzeyindedir (fixture/validator/koşucu). Bir "
          "birimin İÇİNDEKİ alt senaryoların koşup koşmadığına BAKMAZ — o, birimin kendi "
          "exit kodunun ve ATLA sayısının işidir.")
    print(f"SONUÇ: {'PASS' if ok else 'FAIL'} — parça tamlığı")
    return 0 if ok else 1


_ATLA_OZET_RE = re.compile(r"(\d+)/(\d+)\s+(?:OK|PASS)\s*·\s*(\d+)\s+ATLA\b")
_ATLA_ISARET_RE = re.compile(r"^\s*\[ATLA(?:NDI)?\]", re.MULTILINE)


def ozet_ve_atla(cikti: str) -> tuple[str, int, str]:
    """Özel fixture çıktısı → (tablo özeti, fixture-içi ATLA sayısı, sayım kaynağı).

    Özet: bugünkü `^\\s*N/M OK` satırı (DEĞİŞMEDİ); yoksa `N/M PASS · K ATLA` parçası.
    ATLA: son `N/M OK|PASS · K ATLA` satırının K'si ("ozet"); o biçim yoksa satır başı
    `[ATLA]`/`[ATLANDI]` işaretlerinin sayısı ("isaret"); ikisi de yoksa 0 ("").
    """
    ozet = [s for s in cikti.splitlines() if re.match(r"^\s*\d+/\d+ OK", s)][-1:]
    atla_satiri = [m for m in _ATLA_OZET_RE.finditer(cikti)][-1:]
    ozet_metni = ozet[0].strip() if ozet else (atla_satiri[0].group(0) if atla_satiri else "")
    if atla_satiri:
        return ozet_metni, int(atla_satiri[0].group(3)), "ozet"
    isaret = len(_ATLA_ISARET_RE.findall(cikti))
    return ozet_metni, isaret, ("isaret" if isaret else "")


def _parca_argumanlarini_ayir(argv: list[str]) -> tuple[list[str], dict]:
    """`--parca*` bayraklarını ayır; kalanı `_argumanlari_coz`a gider (imzası DEĞİŞMEDİ)."""
    kalan: list[str] = []
    sec: dict = {"parca": None, "rapor": None, "birlestir": None}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--parca", "--parca-rapor"):
            if i + 1 >= len(argv):
                print(f"[HATA] {a} bir değer ister\n{__doc__}")
                raise SystemExit(2)
            deger = argv[i + 1]
            if a == "--parca":
                m = re.fullmatch(r"(\d+)/(\d+)", deger)
                if not m or not 1 <= int(m.group(1)) <= int(m.group(2)):
                    print(f"[HATA] --parca biçimi i/N (1 <= i <= N) olmalı: {deger!r}")
                    raise SystemExit(2)
                sec["parca"] = (int(m.group(1)), int(m.group(2)))
            else:
                sec["rapor"] = Path(deger)
            i += 2
            continue
        if a == "--parca-birlestir":
            if i + 2 >= len(argv) or not argv[i + 1].isdigit() or int(argv[i + 1]) < 1:
                print("[HATA] --parca-birlestir <N> <dizin> ister")
                raise SystemExit(2)
            sec["birlestir"] = (int(argv[i + 1]), Path(argv[i + 2]))
            i += 3
            continue
        kalan.append(a)
        i += 1
    if sec["birlestir"] is not None and (kalan or sec["parca"] or sec["rapor"]):
        print("[HATA] --parca-birlestir başka bayrakla birlikte kullanılmaz")
        raise SystemExit(2)
    if sec["rapor"] is not None and sec["parca"] is None:
        print("[HATA] --parca-rapor yalnız --parca ile anlamlıdır")
        raise SystemExit(2)
    if sec["parca"] is not None and "--degisen" in kalan:
        print("[HATA] --parca ile --degisen birlikte kullanılmaz (biri kapsam böler, "
              "öbürü daraltır)")
        raise SystemExit(2)
    return kalan, sec


def _argumanlari_coz(argv: list[str]) -> tuple[list[str] | None, bool]:
    """(degisen | None, listele). `None` = argümansız TAM koşum (bugünkü davranış)."""
    degisen: list[str] | None = None
    listele = False
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--degisen":
            degisen = []
            i += 1
            while i < len(argv) and not argv[i].startswith("--"):
                degisen.append(argv[i])
                i += 1
            continue
        if a == "--listele":
            listele = True
        else:
            print(f"[HATA] bilinmeyen argüman: {a}\n{__doc__}")
            raise SystemExit(2)
        i += 1
    if listele and degisen is None:
        # Kuru koşum yalnız seçim modunun anlamlıdır; argümansız kuru koşum "TAM" der.
        degisen = []
    return degisen, listele


# ---------------------------------------------------------------------------
# ORTAM HİJYENİ — süit KENDİ ÖLÇTÜĞÜ ORTAMI KİRLETİYORDU (2026-08-20 fix)
# ---------------------------------------------------------------------------
# ⛔ ÖLÇÜLMÜŞ MEKANİZMA: `populate_tables_unit_kind` korpusu `populate_tables.py`yi
#    exec eder → o da `sap_adt_lib`i import eder → kütüphane repo KÖKÜNE yer-tutucu
#    bir `.conn_adt` YAZAR. Dosya gitignored olduğu için `git status` TEMİZ görünür.
#    İKİNCİ ardışık koşumda `conn_cift_anahtar`ın *"tier YOK → UNKNOWN"* vektörü o
#    dosyadan `tier=DEV` okuyup FAIL verir. Bugün ölçüldü: 1. koşum 130/130,
#    2. ardışık koşum 129/130 — kalıntı silinince yine 130/130. Süit İDEMPOTENT DEĞİLDİ.
#
# ⚠ Bugünkü yön "sahte FAIL" (gürültülü, fark edilir). Ama aynı kirlenme TERS yönde
#    de çalışabilir: kalıntı BEKLENEN değeri sağlıyorsa, gerçekte kırık bir koruma
#    YEŞİL görünür — ve yanılan test bir fail-closed TIER korumasının testidir (ADR 0010).
#
# ⛔ GEVŞETME DEĞİL: vektör kaldırılmadı, beklenen değer değiştirilmedi. Kirlilik
#    giderildi, ölçüt AYNEN duruyor.
_CONN = REPO / ".conn_adt"


# ⛔ İKİNCİ KATMAN (K4, 2026-08-20) — hijyen KALINTIYI görüyordu, EZİLMEYİ değil.
#    Ölçüldü: `conn_yazici_encoding` fixture'ı, repo kökünde ZATEN VAR olan bir
#    `.conn_adt`yi 522 B sentetik `TEST_USER` verisiyle EZİYORDU (78 B gerçek →
#    522 B sentetik). Eski hijyen bunu KURTARMIYORDU: "koşumdan önce vardı" gördüğü
#    için dosyaya dokunmuyordu ⇒ kullanıcının GERÇEK kimlik dosyası sessizce yok
#    olmuş oluyordu (gitignored ⇒ `git status` temiz).
#    Asıl önlem fixture tarafındadır (yazmadan önce hedefin kumda olduğunu kanıtlar);
#    burası SAVUNMA DERİNLİĞİdir: önlem bir gün bozulursa bunu SESSİZ bırakmayız.
def _conn_imza() -> tuple:
    """(var mı, bayt, sha1) — ezilmeyi tespit etmek için koşum öncesi/sonrası kıyas."""
    if not _CONN.exists():
        return False, 0, ""
    ham = _CONN.read_bytes()
    return True, len(ham), hashlib.sha1(ham).hexdigest()


def _ortam_hijyeni_basla() -> tuple:
    """Koşum ÖNCESİ `.conn_adt` durumunu ölç. True = kalıntı ZATEN vardı.

    Vardıysa SESSİZ KALMAZ: o dosya tier vektörlerinin okuduğu girdidir; sessizce
    okumak "temiz ağaç" yanılsaması verir (dosya gitignored).
    """
    imza = _conn_imza()
    if imza[0]:
        print(f"⚠ KİRLİ ORTAM: repo kökünde `.conn_adt` ZATEN VAR ({imza[1]} B).")
        print("  Bu dosya tier vektörlerinin GİRDİSİDİR; sonuç yanıltıcı olabilir "
              "(gitignored ⇒ `git status` temiz gösterir).")
        print("  Temiz ölçüm için: `rm -f .conn_adt` sonra süiti yeniden koş.\n")
    return imza


def _ortam_hijyeni_bitir(onceki: tuple) -> None:
    """Koşum SONRASI: süitin KENDİ yarattığı kalıntıyı temizle (try/finally'den çağrılır).

    Yalnız BİZ yarattıysak sileriz — koşumdan önce var olan bir dosya kullanıcınındır,
    ona DOKUNULMAZ (yoksa gerçek bir `.conn_adt`i sessizce silmiş oluruz).
    ⚠ Ama "dokunmamak" YETMEZ: dosya koşum SIRASINDA ezilmiş olabilir → imza kıyası.
    """
    if onceki[0]:
        simdiki = _conn_imza()
        if simdiki[0] and simdiki[2] != onceki[2]:
            print(f"\n⛔ VERİ KAYBI: repo kökündeki `.conn_adt` koşum SIRASINDA DEĞİŞTİ "
                  f"({onceki[1]} B → {simdiki[1]} B).")
            print("   Bu dosya SENİNDİ; bir fixture üzerine sentetik kimlik yazmış olabilir. "
                  "İçeriğini KONTROL ET (gitignored ⇒ `git status` sessiz kalır).")
            print("   Beklenen: fixture kendi kumuna yazar "
                  "(conn_yazici_encoding `KUM-DIŞI HEDEF` çapası).")
        return
    if not _CONN.exists():
        return
    try:
        boyut = _CONN.stat().st_size
        _CONN.unlink()
        print(f"\n[hijyen] süitin ürettiği `.conn_adt` ({boyut} B) SİLİNDİ — "
              f"ikinci ardışık koşum artık aynı sonucu verir (idempotent).")
    except OSError as exc:
        print(f"\n⚠ [hijyen] süitin ürettiği `.conn_adt` SİLİNEMEDİ ({exc}). "
              f"Bir sonraki koşumdan ÖNCE elle sil — yoksa tier vektörü sahte FAIL verir.")


def main(argv: list[str] | None = None) -> int:
    onceki_conn = _ortam_hijyeni_basla()
    try:
        return _main(argv)
    finally:
        # try/finally: çökmede de temizlenir (yarım koşum kalıntı bırakmasın).
        _ortam_hijyeni_bitir(onceki_conn)


def _main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:]) if argv is None else list(argv)
    argv, parca_sec = _parca_argumanlarini_ayir(argv)
    if parca_sec["birlestir"] is not None:
        return _parca_birlestir_kos(*parca_sec["birlestir"])

    # ── PARÇA MODU (Q354) — `None` ise aşağıdaki akış bugünküyle BİREBİR aynıdır ──
    parca_plan: set[str] | None = None
    parca_evren: list[str] = []
    if parca_sec["parca"] is not None:
        p_i, p_n = parca_sec["parca"]
        parca_listele = "--listele" in argv
        argv = [a for a in argv if a != "--listele"]
        if argv:
            print(f"[HATA] --parca ile bilinmeyen argüman: {argv}\n{__doc__}")
            raise SystemExit(2)
        try:
            parca_evren = parca_evreni()
            p_sureler, p_kaynak = agirliklari_yukle()
            p_parcalar, p_yuk = parcala(parca_evren, p_n, p_sureler)
        except Exception as exc:           # noqa: BLE001 — evren kurulamadıysa koşum YOK
            print(f"[DOĞRULANAMADI] parça evreni kurulamadı: {type(exc).__name__}: {exc}")
            return 1
        parca_plan = p_parcalar[p_i - 1]
        _KOSULAN.clear()                   # rapor YALNIZ bu koşumun birimlerini taşır
        sinif_say: dict[str, int] = {}
        for b in parca_evren:
            sinif_say[b.split(":", 1)[0]] = sinif_say.get(b.split(":", 1)[0], 0) + 1
        print(f"=== PARÇA {p_i}/{p_n} — TAM SÜİTE DEĞİL (tamlık: --parca-birlestir) ===")
        print(f"  evren: {len(parca_evren)} birim ("
              + " · ".join(f"{k} {v}" for k, v in sinif_say.items())
              + f") · özet {evren_ozeti(parca_evren)}")
        print(f"  ağırlık: {p_kaynak}")
        print("  parça yükleri (tahmini sn): "
              + " · ".join(f"{k + 1}:{y / 1000:.1f}" for k, y in enumerate(p_yuk)))
        print(f"  BU PARÇA: {len(parca_plan)} birim")
        for b in sorted(parca_plan, key=parca_evren.index):
            print(f"    · {b}")
        if parca_listele:
            return 0
        print()

    degisen, listele = _argumanlari_coz(argv)

    secim: set[str] | None = None
    if parca_plan is not None:
        # V/O/R/G mevcut seçim süzgecinden geçer; H ve K aşağıda parça planından okunur.
        secim = {b for b in parca_plan if b[:2] in ("V:", "O:", "R:") or b == "G"}
    elif degisen is not None:
        secim, notlar = birimleri_sec(degisen)
        print("=== SEÇİM MODU (--degisen) — TAM SÜİTE DEĞİL ===")
        for n in notlar:
            print(f"  · {n}")
        if secim is None:
            print("  ⇒ KARAR: TAM süite koşulacak (fail-closed)\n")
        else:
            print(f"  ⇒ KARAR: {len(secim)} birim — {', '.join(sorted(secim)) or '(yok)'}")
            print("  ⚠ Bu bir ARA-ADIM koşumudur; merge öncesi 1× TAM süite ZORUNLU.\n")
        if listele:
            return 0

    rows = []  # (name, bad_desc, good_desc, verdict, detail)
    all_ok = True
    atlanan = 0
    # ⛔ TEŞHİS EDİLEBİLİRLİK (2026-08-19): başarısız birimin YAKALANAN çıktısı tablodan
    # sonra TAM basılır. Öncesinde yalnız son 400 karakter tabloya sığdırılıyordu; fixture
    # kendi 38 alt vakasını basıyor olsa da CI logunda GÖRÜNMÜYORDU (kuyruk traceback'e
    # gidiyordu) ⇒ yalnız Windows'ta çalışan bir ekip, Linux runner'da düşen vakayı
    # teşhis EDEMİYORDU. Bu bir fail-open değil, ama ölçüm aletinin kör noktasıydı.
    # ⚠ Yalnız BAŞARISIZLIKTA basılır (yeşil koşumda log şişmez).
    basarisiz_ciktilar: list[tuple[str, str]] = []

    for name in VALIDATORS:
        if secim is not None and f"V:{name}" not in secim:
            atlanan += 1
            continue
        _t0 = time.perf_counter()
        _birim_kostu(f"V:{name}", _t0)     # erken `continue` dalları da "koşuldu" sayılır
        script = VALIDATORS_DIR / f"{name}.py"
        bad_dir = FIXTURES / name / "bad"
        good_dir = FIXTURES / name / "good"

        if not script.is_file():
            rows.append((name, "n/a", "n/a", "DOĞRULANAMADI", f"validator bulunamadı: {script}"))
            all_ok = False
            continue
        if not bad_dir.is_dir() or not good_dir.is_dir():
            rows.append((name, "n/a", "n/a", "DOĞRULANAMADI", "fixture bad/good dizini eksik"))
            all_ok = False
            continue

        try:
            bad_rc, bad_out = run_validator(name, bad_dir)
            good_rc, good_out = run_validator(name, good_dir)
        except Exception as exc:  # pragma: no cover -- gercek calisma-zamani hatasi
            rows.append((name, "n/a", "n/a", "DOĞRULANAMADI", f"çalıştırma hatası: {exc}"))
            all_ok = False
            continue

        bad_ok = bad_rc != 0
        good_ok = good_rc == 0
        ok = bad_ok and good_ok
        all_ok = all_ok and ok

        detail = ""
        if not bad_ok:
            detail += f" | bad BEKLENMEDİK exit={bad_rc} çıktı: {bad_out.strip()[:200]}"
        if not good_ok:
            detail += f" | good BEKLENMEDİK exit={good_rc} çıktı: {good_out.strip()[:200]}"
        if not ok:
            if not bad_ok:
                basarisiz_ciktilar.append((f"V:{name} [bad]", bad_out))
            if not good_ok:
                basarisiz_ciktilar.append((f"V:{name} [good]", good_out))

        rows.append((
            name,
            f"exit={bad_rc} ({'OK' if bad_ok else 'TERS'})",
            f"exit={good_rc} ({'OK' if good_ok else 'TERS'})",
            "PASS" if ok else "FAIL",
            detail,
        ))
        _birim_kostu(f"V:{name}", _t0)

    fx_atla = 0                            # fixture-içi ATLA (ölçülmedi) — özet satırında
    fx_atla_isaret: list[str] = []         # sayıyı özet biçiminde basmayan, işaretli olanlar
    for ad, aciklama in OZEL_TESTLER:
        if secim is not None and f"O:{ad}" not in secim:
            atlanan += 1
            continue
        _t0 = time.perf_counter()
        _birim_kostu(f"O:{ad}", _t0)       # erken `continue` dalları da "koşuldu" sayılır
        script = FIXTURES / ad / "run.py"
        if not script.is_file():
            rows.append((ad, "n/a", "n/a", "DOĞRULANAMADI", f"özel fixture yok: {script}"))
            all_ok = False
            continue
        try:
            rc, out = run_ozel(ad)
        except Exception as exc:  # pragma: no cover
            rows.append((ad, "n/a", "n/a", "DOĞRULANAMADI", f"çalıştırma hatası: {exc}"))
            all_ok = False
            continue
        ok = rc == 0
        all_ok = all_ok and ok
        if not ok:
            basarisiz_ciktilar.append((f"O:{ad}", out))
        _birim_kostu(f"O:{ad}", _t0)
        # Ozel fixture P ve N senaryolarini KENDI icinde tasir → tek exit kodu raporlanir.
        # Q354: `N/M PASS · K ATLA` bicimi de taninir (ATLA sayisi ozet satirina tasinir).
        _ozet_metni, _atla, _atla_kaynak = ozet_ve_atla(out)
        ozet = [_ozet_metni + (f" · {_atla} ATLA" if _atla and "ATLA" not in _ozet_metni
                               else "")]
        fx_atla += _atla
        if _atla_kaynak == "isaret":
            fx_atla_isaret.append(f"{ad}({_atla})")
        rows.append((
            ad,
            f"P+N içeride ({aciklama[:18]}…)",
            f"exit={rc} ({'OK' if ok else 'SAPMA'})",
            "PASS" if ok else "FAIL",
            "" if ok else f" | {out.strip()[-400:]}",
        ))
        if ok:
            rows[-1] = (rows[-1][0], f"P+N içeride: {ozet[0].strip()}", rows[-1][2],
                        rows[-1][3], rows[-1][4])

    # ── HARİTA-TAMLIK (yalnız TAM koşumda; seçim modunda kıyas tabanı yok) ──
    # Parça modunda TAM evrenin bir birimidir (`H`): tam olarak BİR parçada koşar.
    if secim is None or (parca_plan is not None and "H" in parca_plan):
        _birim_kostu("H", time.perf_counter())
        for kisa, aciklama, ok, detay in harita_tamlik():
            all_ok = all_ok and ok
            rows.append((kisa, aciklama, "harita ↔ fixture listesi",
                         "PASS" if ok else "FAIL", "" if ok else f" | {detay}"))

    if rows:
        name_w = max(len(r[0]) for r in rows) + 2
        print(f"{'validator':<{name_w}} {'bad (fail beklenir)':<26} "
              f"{'good (pass beklenir)':<26} sonuç")
        print("-" * (name_w + 26 + 26 + 8))
        for name, bad_s, good_s, verdict, detail in rows:
            print(f"{name:<{name_w}} {bad_s:<26} {good_s:<26} {verdict}")
            if detail:
                print(f"    -> {detail.strip(' |')}")
    else:
        print("(bölüm 1/OZEL: seçim modunda koşulacak birim yok)")

    # ── BAŞARISIZ BİRİMLERİN TAM ÇIKTISI (yalnız FAIL'de) ──────────────────────
    # Kırmızı bir koşum LOGDAN teşhis edilebilir olmalı: hangi alt vaka düştü, hangi
    # ortam varsayımı patladı. Kırpma varsa GÖRÜNÜR ("[KIRPILDI]") — sessiz kesme yok.
    KIRPMA = 20000
    for birim, ciktı in basarisiz_ciktilar:
        gövde = (ciktı or "").rstrip() or "(çıktı YOK — süreç hiçbir şey basmadı)"
        kirpildi = len(gövde) > KIRPMA
        print(f"\n{'=' * 78}\nBAŞARISIZ BİRİM ÇIKTISI (tam): {birim}\n{'=' * 78}")
        print(gövde[-KIRPMA:] if kirpildi else gövde)
        if kirpildi:
            print(f"[KIRPILDI] çıktının ilk {len(gövde) - KIRPMA} karakteri atlandı "
                  f"(toplam {len(gövde)}); yereldeyken fixture'ı doğrudan koş.")
        print("=" * 78)

    n_pass = sum(1 for r in rows if r[3] == "PASS")
    print(f"\n{n_pass}/{len(rows)} PASS  (bölüm 1: validator bad/good"
          f"{' + harita-tamlık' if secim is None else ''})")

    # ── BÖLÜM 2: regresyon vektörleri (AV-02/03/13 — kütüphane seviyesi) ──
    r_gecen, r_toplam = regresyon_kos(secim)
    print(f"\nregresyon vektörleri: {r_gecen}/{r_toplam} PASS  (bölüm 2)")

    # ── BÖLÜM 3: pre_tool_guard payload korpusu (AV-16/17/18/18b/21) ──
    # Ayrı dosyada yaşar (kendi mutasyon-modu var) ama TEK komutla koşsun diye buradan
    # çağrılır: CI adımı zaten bu dosyayı işaret ediyor; ikinci bir CI adımı eklemek
    # "kablolamayı unutma" riskini artırırdı (kod ≠ kablolama dersi — bu turda
    # test_commit_message_leak_gate tam olarak böyle 3 gün kablosuz kalmıştı).
    g_gecen = g_toplam = 0
    g_hatalar: list = []
    if secim is None or "G" in secim:
        sys.path.insert(0, str(HERE))
        try:
            from run_guard_fixture_tests import kosum as guard_kosum
        except Exception as exc:
            print(f"\n[DOĞRULANAMADI] guard payload korpusu yüklenemedi: {exc}")
            return 1
        print("\n" + "-" * 60)
        print("pre_tool_guard payload korpusu (blok + serbest)")
        _t0 = time.perf_counter()
        g_gecen, g_toplam, g_hatalar = guard_kosum(sessiz=True)
        _birim_kostu("G", _t0)
        for h in g_hatalar:
            print(f"  [FAIL] {h}")
        print(f"{g_gecen}/{g_toplam} PASS  (bölüm 3: guard payload)")
    else:
        print("\n[ATLANDI — seçim modu] bölüm 3: pre_tool_guard payload korpusu")

    # ── BÖLÜM 4: kip koşabilirliği (yalnız TAM koşum; ~+78 sn — gerekçe fonksiyonda) ──
    k_gecen = k_toplam = 0
    k_hatalar: list = []
    if secim is None or parca_plan is not None:
        # Parça modunda yalnız bu parçanın `K:<koşucu>` birimleri (boş küme = hiçbiri).
        k_secim = (None if parca_plan is None
                   else {b[2:] for b in parca_plan if b.startswith("K:")})
        print("\n" + "-" * 60)
        print("kip koşabilirliği (koşucu başına İLK kip; ölçüt: çökmeden ve süresinde koştu mu)")
        k_gecen, k_toplam, k_hatalar = kip_kosabilirligi(k_secim)
        for h in k_hatalar:
            print(f"  [FAIL] {h}")
        print(f"{k_gecen}/{k_toplam} PASS  (bölüm 4: kip koşabilirliği — korpus GÜCÜ "
              f"DEĞİL; onun için: python tests/run_battery.py <fixture>)")
    else:
        print("\n[ATLANDI — seçim modu] bölüm 4: kip koşabilirliği")

    # Q354: fixture-içi ATLA (ölçülmedi) özet satırında GÖRÜNÜR — PASS sayısına KATILMAZ.
    print(f"\nTOPLAM: {n_pass + r_gecen + g_gecen + k_gecen}"
          f"/{len(rows) + r_toplam + g_toplam + k_toplam} PASS · {fx_atla} ATLA "
          f"(fixture-içi alt senaryo; ölçülmedi)")
    if fx_atla_isaret:
        print(f"  ⚠ ATLA sayısı `N/M PASS · K ATLA` özetinden değil satır işaretlerinden "
              f"sayıldı: {', '.join(fx_atla_isaret)}")
    rc_son = 0 if (all_ok and r_gecen == r_toplam and not g_hatalar
                   and not k_hatalar) else 1
    if parca_plan is not None:
        print(f"⚠ PARÇA {p_i}/{p_n} ({len(_KOSULAN)}/{len(parca_plan)} birim koştu) — TAM "
              f"SÜİTE SONUCU DEĞİLDİR; tamlık: --parca-birlestir {p_n} <rapor-dizini>")
        for b, s in sorted(_KOSULAN.items(), key=lambda kv: (-kv[1], kv[0])):
            print(f"  [SÜRE] {b} {s:.2f}")
        if parca_sec["rapor"] is not None:
            rapor = {"surum": 1, "parca": p_i, "toplam_parca": p_n,
                     "evren_ozeti": evren_ozeti(parca_evren), "evren_boyu": len(parca_evren),
                     "planlanan": sorted(parca_plan),
                     "kosulan": dict(sorted(_KOSULAN.items())),
                     "rc": rc_son, "fixture_ici_atla": fx_atla}
            parca_sec["rapor"].parent.mkdir(parents=True, exist_ok=True)
            parca_sec["rapor"].write_text(json.dumps(rapor, ensure_ascii=False, indent=1) + "\n",
                                          encoding="utf-8")
            print(f"  parça raporu → {parca_sec['rapor'].as_posix()}")
    elif secim is not None:
        print(f"⚠ SEÇİLİ KOŞUM ({atlanan} fixture atlandı; bölüm-2/3 atlamaları yukarıda "
              f"satır satır) — TAM SÜİTE SONUCU DEĞİLDİR. "
              f"Merge öncesi: python tests/run_fixture_tests.py")
    return rc_son


if __name__ == "__main__":
    sys.exit(main())
