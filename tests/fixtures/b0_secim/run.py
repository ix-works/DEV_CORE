#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""b0_secim — `run_fixture_tests.py --degisen` iş-özel seçim modunun korpusu.

KÖK (2026-08-13 kuyruk kaydı "infra B0 tam-süite kuralı"): süite 12 → 113 vektöre
büyüdü (TAM koşum **169,7 sn** ölçüldü) ama B0 reçetesi "tam süiteyi koş" diyordu.
İnfra-expert bir fix-seansında bunu 2× koşuyordu (~6 dk sabit vergi) — üstelik CI
aynı süiteyi TAM koşuyor ve lider merge öncesi bir kez daha koşuyor: **aynı sigorta
3-4×**. Seçim modu ARA adımların vergisini düşürür; sigortayı KALDIRMAZ.

⚠ BU KORPUSUN SINIRI (bilinçli): seçim **MANTIĞINI** ölçer, süitenin kendisini
KOŞMAZ (koşsaydı ölçtüğü verimi yerdi). Tek istisna V12/V13: seçimin gerçekten
KOŞUMA bağlandığını kanıtlamak için koşucu iki kez subprocess olarak çağrılır —
`kod ≠ kablolama` (bir "seçim listesi" doğru olabilir ve yine de hiçbir şeyi
etkilemiyor olabilir).

TASARIM — FAIL-CLOSED ÇAPALARI OMURGADIR: bir seçim mekanizmasının tehlikeli
hâli yanlış seçmesi değil, **sessizce daraltmasıdır**. Bu yüzden N vektörleri
(bilinmeyen dosya · boş liste · tanınmayan fixture dizini · repo dışı yol) P
vektörleri kadar ağırlıklıdır ve iki MUTASYON ikisini de ayrı ayrı çivilir.

MUTASYON (D2 mutasyon-dostu; `git show <sha>` YOK — gerekçe aşağıda):
    python tests/fixtures/b0_secim/run.py --mutasyon-failopen
        → `_eslesme` bilinmeyen dosyada None yerine BOŞ küme döndürür ("sessiz
          daraltma" tasarımı). Beklenen: N1/N4/N5 düşer, P vektörleri AYAKTA.
    python tests/fixtures/b0_secim/run.py --mutasyon-tamlik
        → `harita_tamlik` her zaman "ok" döndürür (kontrolün sökülmüş hâli).
          Beklenen: N2/N3 düşer, gerisi AYAKTA.
    python tests/fixtures/b0_secim/run.py --mutasyon-tam-birimsiz     (Q413, 2026-12-05)
        → TAM'a düşen dosyanın satırı haritadaki açık birimleri basmaz (eski biçim).
          Beklenen: YALNIZ F3b düşer.
    python tests/fixtures/b0_secim/run.py --mutasyon-kip-zaman        (Q413, 2026-12-05)
        → `kip_kosabilirligi` ZAMAN-ASIMI'yı yine "koşabildi" sayar (kaynak metninden
          mutant modül; çapa tutmazsa exit 3). Beklenen: YALNIZ K1 düşer.
    python tests/fixtures/b0_secim/run.py --mutasyon-kip-sonucsuz     (Q414, 2026-12-05)
        → `kip_kosabilirligi` OLDURULDU/SONUCSUZ'u "koşabildi" sayar (aynı yöntem).
          Beklenen: YALNIZ K2 düşer.
⚠ Neden SHA'ya pinlenmiş `git show` mutasyonu YOK: bu kod tabanda (0b3fff4) HİÇ
yoktu — mutasyonun hedefi geçmiş bir commit değil, **reddedilen tasarım kararının
kendisidir** (fail-open + törensel tamlık kontrolü). O yüzden mutasyon burada
enjekte edilir; koşucunun kaynağı EZİLMEZ, çalışma ağacı kirlenmez.

Koşum:  python tests/fixtures/b0_secim/run.py      (exit 0 = hepsi beklendiği gibi)
Koşucu: tests/run_fixture_tests.py (OZEL_TESTLER)
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:
        pass

KOK = Path(__file__).resolve().parents[3]
KOSUCU = KOK / "tests" / "run_fixture_tests.py"
if not KOSUCU.is_file():
    raise SystemExit(f"[fixture-hatasi] koşucu bulunamadı: {KOSUCU}")

# Koşucuyu AYRI adla yükle: `tests/` sys.path'e girmesin, isim çakışması olmasın.
_spec = importlib.util.spec_from_file_location("rft_fx", KOSUCU)
R = importlib.util.module_from_spec(_spec)                    # type: ignore[arg-type]
sys.modules["rft_fx"] = R
_spec.loader.exec_module(R)                                   # type: ignore[union-attr]

# ⛔ BILINMEYEN KIP SESSIZCE YESIL GECMESIN (2026-08-22): `--mutasyon-ZIRVA` gibi bir yazim
# hatasi eskiden HIC mutasyon kurmadan TAM PUAN uretiyordu (exit 0) — yani "mutasyon
# yakalandi" sanilan sonuc aslinda mutasyonsuz kosumdu. Kardes desen: atc_p1_sonuc/run.py.
_GECERLI_KIP = {"--mutasyon-failopen", "--mutasyon-tamlik", "--mutasyon-tam-birimsiz",
                "--mutasyon-kip-zaman", "--mutasyon-kip-sonucsuz"}
for _a in sys.argv[1:]:
    if _a.startswith("--mutasyon") and _a not in _GECERLI_KIP:
        raise SystemExit(f"[KULLANIM] bilinmeyen mutasyon kipi: {_a} — gecerli: "
                         + ", ".join(sorted(_GECERLI_KIP)))

MUT_FAILOPEN = "--mutasyon-failopen" in sys.argv
MUT_TAMLIK = "--mutasyon-tamlik" in sys.argv
MUT_TAM_BIRIMSIZ = "--mutasyon-tam-birimsiz" in sys.argv
MUT_KIP_ZAMAN = "--mutasyon-kip-zaman" in sys.argv
MUT_KIP_SONUCSUZ = "--mutasyon-kip-sonucsuz" in sys.argv

if MUT_KIP_ZAMAN:
    # Q413 (2026-12-05): kaynak METNİNDEN mutant modül — `kip_kosabilirligi` içindeki etiket
    # demeti satır içidir, modül düzeyinde yamanamaz. Çapa tam 1 kez değilse SAYI RAPORLAMADAN
    # dur (exit 3 = KURULAMADI, run_battery karar tablosu).
    import types
    _kaynak = KOSUCU.read_text(encoding="utf-8")
    _capa = ('if etiket in ("COKTU", "KIP-RED", "KURULAMADI", "ZAMAN-ASIMI", "OLDURULDU", '
             '"SONUCSUZ"):')
    if _kaynak.count(_capa) != 1:
        print(f"[DURDU] KURULAMADI: --mutasyon-kip-zaman çapası {_kaynak.count(_capa)} kez")
        sys.exit(3)
    R = types.ModuleType("rft_fx_mut")
    R.__file__ = str(KOSUCU)
    sys.modules["rft_fx_mut"] = R
    exec(compile(_kaynak.replace(_capa, 'if etiket in ("COKTU", "KIP-RED", "KURULAMADI", '
                                        '"OLDURULDU", "SONUCSUZ"):'),
                 str(KOSUCU), "exec"), R.__dict__)

if MUT_KIP_SONUCSUZ:
    # Q414 (2026-12-05): aynı demetten yalnız dış sonlandırma etiketleri sökülür ⇒ YALNIZ K2 düşer.
    import types
    _kaynak = KOSUCU.read_text(encoding="utf-8")
    _capa = ('if etiket in ("COKTU", "KIP-RED", "KURULAMADI", "ZAMAN-ASIMI", "OLDURULDU", '
             '"SONUCSUZ"):')
    if _kaynak.count(_capa) != 1:
        print(f"[DURDU] KURULAMADI: --mutasyon-kip-sonucsuz çapası {_kaynak.count(_capa)} kez")
        sys.exit(3)
    R = types.ModuleType("rft_fx_mut2")
    R.__file__ = str(KOSUCU)
    sys.modules["rft_fx_mut2"] = R
    exec(compile(_kaynak.replace(_capa, 'if etiket in ("COKTU", "KIP-RED", "KURULAMADI", '
                                        '"ZAMAN-ASIMI"):'),
                 str(KOSUCU), "exec"), R.__dict__)

if MUT_TAM_BIRIMSIZ:
    # Eski satır biçimi: TAM'a düşen dosyanın haritadaki açık birimleri basılmaz.
    R._tam_notu = lambda rel, br, gerekce: f"{rel} → TAM süite ({gerekce})"

if MUT_FAILOPEN:
    _asil_eslesme = R._eslesme

    def _mutant_eslesme(rel: str):
        br, gerekce = _asil_eslesme(rel)
        # "Bilmiyorsan hiçbir şey koşma" — sessiz daraltma tasarımı.
        return (set(), gerekce) if br is None else (br, gerekce)

    R._eslesme = _mutant_eslesme

if MUT_TAMLIK:
    R.harita_tamlik = lambda: [("HARİTA-TAMLIK/kapsam", "sökülmüş", True, ""),
                               ("HARİTA-TAMLIK/hayalet", "sökülmüş", True, "")]

SONUC: list[tuple[str, bool, str]] = []


def kontrol(ad: str, ok: bool, detay: str = "") -> None:
    SONUC.append((ad, bool(ok), detay))


def sec(*dosyalar: str):
    return R.birimleri_sec(list(dosyalar))


def kos_kosucu(*args: str) -> tuple[int, str]:
    p = subprocess.run([sys.executable, str(KOSUCU), *args],
                       cwd=str(KOK), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=300)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


# ══════════════════════════════════════════════════════════════════════════════
# P — DOĞRU ALT-KÜME
# ══════════════════════════════════════════════════════════════════════════════
# P1: bilinen dosya → TAM DEĞİL, tam olarak beklenen alt-küme. "Alt-küme boş
#     değil" demek yetmez: fazla seçmek vergiyi geri getirir, eksik seçmek
#     korumayı sessizce kaldırır → EŞİTLİK ölçülür.
secim, _ = sec("scripts/build_core_index.py")
# ⚠ KÜME HARİTAYA PİNLİ (P3'teki notun aynısı): 2026-08-28'de `build_core_index.py`ye
# `--ci-check` eklendi (DG-03) ve onu ölçen korpus `sap_gate_skip_sozlesmesi` HARİTA'ya
# yazıldı → küme 1'den 2'ye çıktı; 2026-09-02'de Q214 (sıralama determinizmi) korpusu
# `core_index_siralama` eklendi → 3; 2026-10-03 F12c (içerik aynıysa yazma) korpusu
# `team_setup_sablon_sapmasi` → 4. Gevşetmek (`<=` / `in`) çapayı öldürür.
kontrol("P1 bilinen dosya → yalnız ilgili fixture'lar (indeks kapsamı + sıralama + --ci-check + yazım)",
        secim == {"O:core_index_kapsam", "O:core_index_siralama",
                  "O:sap_gate_skip_sozlesmesi", "O:team_setup_sablon_sapmasi"},
        f"alınan={secim}")

# ⚠ SAYI HARİTAYA PİNLİ: 2026-10-18 ortak checklist programı bu validator'ın iç adını
#   (`tara`) çağırıyor → `O:checklist_check` eklendi (2 → 3). HARİTA ile birlikte güncellenir.
#   2026-11-08 DEV_CORE #402: `validator_ad_deseni` (B1 `*.asbdef` yürüyüş/süzgeç) + her validator'ı
#   AST'le tarayan `validator_ad_grameri` (`scripts/validators/*.py` satırı) → 3 → 5.
secim, _ = sec("scripts/validators/check_bdef_backtick.py")
kontrol("P1b bölüm-1 validator → kendi bad/good çifti + K1 payda korpusu + checklist programı",
        secim == {"V:check_bdef_backtick", "O:validator_kapsam_paydasi", "O:checklist_check",
                  "O:validator_ad_deseni", "O:validator_ad_grameri"},
        f"alınan={secim}")

# P2: BİRLEŞİM — iki dosya verildiğinde kümeler toplanır (biri diğerini yutmaz).
# ⚠ SAYI HARİTAYA PİNLİ (P3 ile aynı sözleşme): `check_ui5_freestyle_traps` korpusu
#   2026-08-28'de 4'ten 5'e çıktı (`O:ui5_blok_yorumu` — B2-06 blok-yorumu FP'si).
#   Sayıyı gevşetmek (`>=` / alt-küme) çapayı öldürür; HARİTA ile BU SATIR birlikte
#   güncellenir. 2026-10-18: ortak checklist programı `_T1_PATTERNS`/`_T4_*` kullanıyor →
#   `O:checklist_check` (8 → 9). 2026-11-02 (Q386): XML yorum maskesi korpusu
#   `O:ui5_xml_yorumu` (9 → 10). 2026-11-08 (#402): her validator `O:validator_ad_grameri`
#   AST korumasına girer (10 → 11). 2026-11-28: UI5 kütüphane tanımı korpusu `O:ui5_kutuphane` (11 → 12).
secim, _ = sec("scripts/build_core_index.py",
               "scripts/validators/check_ui5_freestyle_traps.py")
kontrol("P2 çok dosya → BİRLEŞİM (12 birim)",
        secim == {"O:core_index_kapsam", "O:core_index_siralama",
                  "O:sap_gate_skip_sozlesmesi", "O:team_setup_sablon_sapmasi",
                  "O:ui5_t1_tirnak_sinifi", "O:ui5_blok_yorumu", "O:ui5_xml_yorumu",
                  "V:check_ui5_freestyle_traps", "O:validator_kapsam_paydasi",
                  "O:checklist_check", "O:validator_ad_grameri", "O:ui5_kutuphane"},
        f"alınan={secim}")

# P3: bir dosya birden çok fixture'ı besliyorsa hepsi seçilir (tek-fixture varsayımı
#     seçim modunun en olası sessiz-daraltma kaynağıdır).
secim, _ = sec("scripts/sap_adt_lib.py")
# ⚠ SAYI HARİTAYA PİNLİ: bu modüle yeni bir korpus eklenirse (2026-08-19: `retry_500_govde`
# → 6'dan 7'ye · 2026-09-03: `transport_gorev_istek_cevrimi` → 7'den 8'e · 2026-09-04:
# `adt_uc_url_cozumu` → 8'den 9'a · 2026-09-13: `cds_kaynak_kapisi` → 9'dan 10'a ·
# 2026-09-13 Q187/Q188/Q231: `aktivasyon_govde_hukmu` (kanonik hüküm) + `aciklama_412_retry`
# (gerçek `activate_object` koşar) + `mcp_sahte_sonuc_uclusu` (atom readback'i artık lib
# sondasına delege eder) → 10'dan 13'e · 2026-09-13 Q304/Q305/Q306/Q310:
# `sorgu_araclari_durustlugu` (kanonik `aktivasyon_worklist_ayristir` user/deleted/transport
# alanları + iki worklist tüketicisi) → 13'ten 14'e · 2026-09-25 Issue #302: `revizyon_okuma`
# (`get_object_revisions` + gerçek çağıran list_revisions) → 14'ten 15'e · 2026-10-03:
# `sql_satir_kirma` (freestyle 255-satır sınırı `sql_satirlarini_kir`) → 15'ten 16'ya ·
# 2026-10-12 dış repo turu Part A: `kilit_birakma_durustlugu` + `istek_sahibi_metni` + `transport_yaklasim_sirasi` + `fugr_faz2_ioc_sondasi` → 16'dan 20'ye · aynı tur ikinci dalga: `ad_kabul_tam_dize` + `hata_sebebi_ve_maskeleme` + `checkrun_sozdizimi` + `oturum_izi_ve_ddl_accept` → 20'den 24'e · 2026-10-18 Issue #325: `classrun_tek_post` (`tek_post_onekini_bagla`) → 24'ten 25'e · 2026-10-18 Issue #339: `responsible_kacis` → 25'ten 26'ya · 2026-10-29 T-ADT-OTURUM-LOGOFF: `adt_oturum_kapatma` → 26'dan 27'ye · 2026-11-07 Q383: `fugr_include_yazim` → 27'den 28'e · 2026-11-08 Q393: `q393_namespace_ad_politikasi` → 28'den 29'a · 2026-11-08 #411: `csrf_tanima_ortak` → 29'dan 30'a · 2026-11-08 #412 düzeltme 2: `cds_paket_kapsami` (`cds_kod_metni`) → 30'dan 31'e · 2026-11-08 #412 düzeltme 3: `cds_entity_baslik_kardesleri` (`cds_kod_metni` `string_icerigini_koru=True`, gen_field_table) → 31'den 32'ye · 2026-11-08 DEV_CORE #413: `enhs_badi_spot` → 32'den 33'e · 2026-11-12 DEV_CORE #423: `set_object_source_bicim_durdurma` → 33'ten 34'e · 2026-11-29 B119: `lib_ad_kapisi` → 34'ten 35'e) HARİTA ile BU SATIR birlikte güncellenir. Sayıyı
# gevşetmek (`>=`) çapayı öldürür — sessiz daraltma tam olarak burada görünür.
kontrol("P3 çok-tüketicili kaynak → 35 korpusun hepsi",
        secim is not None and len(secim) == 35
        and {"O:lock_modification_support", "O:conn_cift_anahtar",
             "O:retry_500_govde", "O:transport_gorev_istek_cevrimi",
             "O:adt_uc_url_cozumu", "O:cds_kaynak_kapisi",
             "O:aktivasyon_govde_hukmu", "O:aciklama_412_retry",
             "O:mcp_sahte_sonuc_uclusu", "O:sorgu_araclari_durustlugu",
             "O:sql_satir_kirma",
             "O:revizyon_okuma",
             "O:kilit_birakma_durustlugu", "O:istek_sahibi_metni",
             "O:transport_yaklasim_sirasi", "O:fugr_faz2_ioc_sondasi",
             "O:ad_kabul_tam_dize", "O:hata_sebebi_ve_maskeleme",
             "O:checkrun_sozdizimi", "O:oturum_izi_ve_ddl_accept",
             "O:classrun_tek_post", "O:responsible_kacis",
             "O:adt_oturum_kapatma", "O:fugr_include_yazim",
             "O:q393_namespace_ad_politikasi",
             "O:csrf_tanima_ortak", "O:cds_paket_kapsami",
             "O:cds_entity_baslik_kardesleri",
             "O:enhs_badi_spot", "O:set_object_source_bicim_durdurma"} <= secim,
        f"alınan={sorted(secim) if secim else secim}")

# P4: mutlak yol + ters-bölü (Windows'ta ajanın vereceği gerçek biçim) aynı sonucu verir.
mutlak = str(KOK / "scripts" / "build_core_index.py")
secim, _ = sec(mutlak)
kontrol("P4 mutlak/Windows yolu göreli yolla AYNI kararı verir",
        secim == {"O:core_index_kapsam", "O:core_index_siralama",
                  "O:sap_gate_skip_sozlesmesi", "O:team_setup_sablon_sapmasi"},
        f"girdi={mutlak} alınan={secim}")

# P5: fixture DİZİNİNE dokunmak o fixture'ı seçer (bölüm-2/3 dâhil).
s1, _ = sec("tests/fixtures/tier_fail_closed/run.py")
s2, _ = sec("tests/fixtures/av02_project_config_bom/bomlu.yaml")
s3, _ = sec("tests/fixtures/pre_tool_guard/agac/x.md")
kontrol("P5 fixture dizini → kendi birimi (OZEL / R:AV-02 / G)",
        s1 == {"O:tier_fail_closed"} and s2 == {"R:AV-02"} and s3 == {"G"},
        f"{s1} | {s2} | {s3}")

# ══════════════════════════════════════════════════════════════════════════════
# N — FAIL-CLOSED (bu korpusun asıl işi)
# ══════════════════════════════════════════════════════════════════════════════
# N1: haritada olmayan dosya → TAM süite + GÖRÜNÜR satır. Sessizce "0 birim"
#     seçilmesi en tehlikeli sonuçtur: koşum yeşil yanar, hiçbir şey ölçülmez.
secim, notlar = sec("scripts/hic_boyle_bir_dosya_yok.py")
kontrol("N1 bilinmeyen dosya → TAM süite kararı (fail-closed)",
        secim is None, f"alınan={secim}")
kontrol("N1b kararın GÖRÜNÜR gerekçesi basılıyor (sessiz daraltma yok)",
        any("bilinmeyen dosya" in n and "TAM" in n for n in notlar), f"notlar={notlar}")

# N2: yeni fixture eklenip harita güncellenmezse TAM koşum FAIL vermeli.
#     (Fixture-dizin kuralı bu fixture'ı "kapsıyor" görünürdü — tamlık kontrolü
#     onu bilerek saymaz; yoksa kontrol törenden ibaret olurdu.)
_asil_ozel = R.OZEL_TESTLER
try:
    R.OZEL_TESTLER = list(_asil_ozel) + [("sentetik_haritasiz_fixture", "sentetik")]
    vekt = R.harita_tamlik()
    kapsam_ok = next(ok for kisa, _, ok, _ in vekt if kisa.endswith("kapsam"))
    detay = next(d for kisa, _, _, d in vekt if kisa.endswith("kapsam"))
finally:
    R.OZEL_TESTLER = _asil_ozel
kontrol("N2 haritasız yeni fixture → HARİTA-TAMLIK FAIL",
        kapsam_ok is False and "sentetik_haritasiz_fixture" in detay,
        f"ok={kapsam_ok} detay={detay}")

# N3: haritada TANIMSIZ birim (yazım hatası) → FAIL. Yazım hatası sessiz kalırsa
#     o desen hiçbir zaman hiçbir şey seçmez ve kimse fark etmez.
_asil_harita = R.HARITA
try:
    R.HARITA = list(_asil_harita) + [("scripts/sentetik.py", ("O:boyle_bir_fixture_yok",), "s")]
    vekt = R.harita_tamlik()
    hayalet_ok = next(ok for kisa, _, ok, _ in vekt if kisa.endswith("hayalet"))
finally:
    R.HARITA = _asil_harita
kontrol("N3 haritada tanımsız birim → HARİTA-TAMLIK FAIL", hayalet_ok is False,
        f"ok={hayalet_ok}")

# N4: repo DIŞI yol → TAM (ajan yanlış worktree'den yol verirse daraltma olmaz).
secim, notlar = sec(str(Path(KOK.anchor) / "hicbir" / "yerde" / "x.py"))
kontrol("N4 repo dışı yol → TAM süite", secim is None,
        f"alınan={secim} notlar={notlar}")

# N5: tanınmayan fixture DİZİNİ → TAM (dizin kuralı "her tests/ yolu güvenli" demez).
secim, _ = sec("tests/fixtures/boyle_bir_fixture_yok/run.py")
kontrol("N5 tanınmayan fixture dizini → TAM süite", secim is None, f"alınan={secim}")

# N6: AÇIKÇA boş bildirilmiş desen (bugün HARITA'da örneği yok — dal ölü kalmasın diye
#     sentetik ölçülür). Boş bildirim `None` DEĞİLDİR: TAM'a düşmez ama kararı GÖRÜNÜR
#     satır olarak yazar. Bu ayrım kaybolursa "bilmiyorum" ile "ilgisiz" karışır.
try:
    R.HARITA = list(_asil_harita) + [("sentetik/ilgisiz_alan/**", (), "korpus dışı alan")]
    secim, notlar = sec("sentetik/ilgisiz_alan/x.txt")
finally:
    R.HARITA = _asil_harita
kontrol("N6 açıkça boş bildirilmiş desen → daraltma GÖRÜNÜR satırla (TAM değil)",
        secim == set() and any("ilgili fixture YOK" in n for n in notlar),
        f"alınan={secim} notlar={notlar}")

# ══════════════════════════════════════════════════════════════════════════════
# FP ÇAPALARI — "aşırı sıkılaşmadı" kanıtı
# ══════════════════════════════════════════════════════════════════════════════
# F1: ARGÜMANSIZ davranış BİREBİR eski hâl — mevcut tüketiciler (CI, lider) etkilenmez.
kontrol("F1 argümansız çağrı → seçim YOK (TAM süite yolu)",
        R._argumanlari_coz([]) == (None, False), f"alınan={R._argumanlari_coz([])}")

# F2: gerçek harita BUGÜN tam — kontrol hem FAIL üretebiliyor (N2/N3) hem de
#     doğru durumda SESSİZ (yoksa her koşumda gürültü = alarm yorgunluğu).
vekt = R.harita_tamlik()
kontrol("F2 mevcut harita TAM (pozitif kontrol: kontrol sahte-alarm vermiyor)",
        all(ok for _, _, ok, _ in vekt), f"detay={[d for _, _, ok, d in vekt if not ok]}")

# F3: koşucunun KENDİSİ değişirse TAM (seçim mantığının kıyas tabanı kaybolmasın).
secim, notlar = sec("tests/run_fixture_tests.py")
kontrol("F3 koşucunun kendisi → TAM süite", secim is None, f"alınan={secim}")

# F3b (Q413, 2026-12-05): TAM kararı DEĞİŞMEZ, ama satır haritadaki AÇIK birimleri de basar —
# B0-KADANS kardeş listesini `--listele` satırlarından okur; birimsiz TAM satırı boş kardeş
# listesi üretirdi. Beklenen küme HARITA'dan türetilir (pin yok, tek kaynak).
_acik = sorted(b for d, br, _ in R.HARITA if d == "tests/run_fixture_tests.py"
               for b in br if b != R.TAM)
_satir = next((n for n in notlar if n.startswith("tests/run_fixture_tests.py →")), "")
kontrol("F3b TAM satırı haritadaki açık birimleri BASAR (karar yine TAM)",
        secim is None and bool(_acik) and all(b in _satir for b in _acik),
        f"acik={_acik} satir={_satir[:160]!r}")

# K1 (Q413): kip koşabilirliğinde ZAMAN-ASIMI "koşabildi" SAYILMAZ. Sentetik iki koşucu
# TEMP altında; R.FIXTURES ve zaman aşımı yalnız bu çağrı için değiştirilir, sonra geri alınır.
import tempfile                                                    # noqa: E402
_kum = Path(tempfile.mkdtemp(prefix="b0_secim_k1_"))
(_kum / "asili").mkdir()
(_kum / "asili" / "run.py").write_text(
    'import sys, time\n_GECERLI_KIP = {"--mutasyon-h"}\n'
    'if len(sys.argv) > 1:\n    time.sleep(30)\nprint("1/1 OK")\n', encoding="utf-8")
(_kum / "normal").mkdir()
(_kum / "normal" / "run.py").write_text(
    'import sys\n_GECERLI_KIP = {"--mutasyon-n"}\nprint("0/1 OK" if len(sys.argv) > 1 else "1/1 OK")\n'
    'sys.exit(1 if len(sys.argv) > 1 else 0)\n', encoding="utf-8")
_eski = (R.FIXTURES, R.KIP_ZAMAN_ASIMI)
R.FIXTURES, R.KIP_ZAMAN_ASIMI = _kum, 10   # asılı kip 30 sn uyur; 10 sn eşik yükte hızlı kipe pay bırakır (Ö-2)
try:
    k_gecen, k_toplam, k_hata = R.kip_kosabilirligi()
finally:
    R.FIXTURES, R.KIP_ZAMAN_ASIMI = _eski
    import shutil                                                  # noqa: E402
    shutil.rmtree(_kum, ignore_errors=True)   # K1 kumu TEMP'te birikmesin (bug-gate Ö-1)
kontrol("K1 kip zaman aşımı → koşabildi SAYILMAZ (ZAMAN-ASIMI hata satırı; hızlı kip geçer)",
        (k_gecen, k_toplam) == (1, 2) and any("asili" in h and "ZAMAN-ASIMI" in h for h in k_hata),
        f"gecen={k_gecen} toplam={k_toplam} hata={k_hata}")

# K2 (Q414): raporunu basmadan rc=1 ile biten kip (Windows'ta dış öldürme biçimi) ve sözleşme
# dışı kodla biten kip (sinyal/NTSTATUS) "koşabildi" SAYILMAZ; sayı raporlayıp rc=1 dönen kip geçer.
_kum = Path(tempfile.mkdtemp(prefix="b0_secim_k2_"))
for _ad, _govde in (
        ("raporsuz", 'import sys\n_GECERLI_KIP = {"--mutasyon-r"}\n'
                     'if len(sys.argv) > 1:\n    print("### MUTASYON --mutasyon-r")\n    sys.exit(1)\n'
                     'print("1/1 OK")\n'),
        ("kodlu", 'import sys\n_GECERLI_KIP = {"--mutasyon-s"}\n'
                  'if len(sys.argv) > 1:\n    print("ara 1/2")\n    sys.exit(9)\nprint("1/1 OK")\n'),
        ("normal", 'import sys\n_GECERLI_KIP = {"--mutasyon-n"}\n'
                   'print("0/1 OK" if len(sys.argv) > 1 else "1/1 OK")\n'
                   'sys.exit(1 if len(sys.argv) > 1 else 0)\n')):
    (_kum / _ad).mkdir()
    (_kum / _ad / "run.py").write_text(_govde, encoding="utf-8")
_eski = R.FIXTURES
R.FIXTURES = _kum
try:
    k_gecen, k_toplam, k_hata = R.kip_kosabilirligi()
finally:
    R.FIXTURES = _eski
    shutil.rmtree(_kum, ignore_errors=True)
kontrol("K2 raporsuz rc=1 (SONUCSUZ) + sözleşme dışı kod (OLDURULDU) → koşabildi SAYILMAZ",
        (k_gecen, k_toplam) == (1, 3)
        and any("raporsuz" in h and "SONUCSUZ" in h for h in k_hata)
        and any("kodlu" in h and "OLDURULDU" in h for h in k_hata),
        f"gecen={k_gecen} toplam={k_toplam} hata={k_hata}")

# F4: indekslenen doküman alanı → yalnız CORE-INDEX korpusu (doküman değişikliği
#     TAM süite tetiklerse mod işe yaramaz; hiçbir şey tetiklemezse indeks çürür).
#     ⚠ 2026-10-03 (K2): örnek `infra-test-recipes.md` idi; o dosya artık kimlik TANIMI
#     taşıdığı için `id_tekilligi` korpusuna da bağlı ⇒ F4'ün örneği tanım taşımayan bir
#     governance dokümanına alındı, eski dosyanın İKİ korpusa gittiği F4b'de pinlendi.
secim, _ = sec("governance/removed-controls.md")
kontrol("F4 governance dokümanı → yalnız O:core_index_kapsam",
        secim == {"O:core_index_kapsam"}, f"alınan={secim}")
secim, _ = sec("governance/infra-test-recipes.md")
kontrol("F4b kimlik tanımı taşıyan doküman → CORE-INDEX + id_tekilligi (birleşim, TAM değil)",
        secim == {"O:core_index_kapsam", "O:id_tekilligi"}, f"alınan={secim}")

# ══════════════════════════════════════════════════════════════════════════════
# KABLOLAMA — seçim gerçekten KOŞUMU değiştiriyor mu (kod ≠ kablolama)
# ══════════════════════════════════════════════════════════════════════════════
if MUT_FAILOPEN or MUT_TAMLIK or MUT_TAM_BIRIMSIZ or MUT_KIP_ZAMAN or MUT_KIP_SONUCSUZ:
    # Mutasyonlar modül-içi enjeksiyondur; subprocess onları GÖRMEZ → koşmak
    # yanıltıcı "PASS" üretirdi (sahte-PASS). Açıkça atlanır.
    kontrol("V12/V13 KABLOLAMA — mutasyon modunda ATLANDI (subprocess mutasyonu görmez)",
            True, "bilinçli atlama")
else:
    rc, cikti = kos_kosucu("--degisen", "scripts/build_core_index.py")
    kontrol("V12 KABLOLAMA: seçili koşum yalnız seçilen fixture'ı KOŞAR",
            rc == 0 and "core_index_kapsam" in cikti
            and "tier_fail_closed" not in cikti
            # HARİTA'ya pinli: +sap_gate_skip_sozlesmesi (DG-03, 2026-08-28)
            # +core_index_siralama (Q214, 2026-09-02) → 2/2 idi, 3/3 oldu.
            # +team_setup_sablon_sapmasi (F12c, 2026-10-03) → 4/4.
            and "TOPLAM: 4/4 PASS" in cikti,
            f"exit={rc} son={cikti.strip()[-200:]!r}")
    kontrol("V12b seçili koşum kendini TAM sanmıyor (görünür uyarı satırı)",
            "TAM SÜİTE SONUCU DEĞİLDİR" in cikti, f"çıktı={cikti[-200:]!r}")

    rc, cikti = kos_kosucu("--degisen", "scripts/hic_yok.py", "--listele")
    kontrol("V13 KABLOLAMA: bilinmeyen dosya kararı CLI'da da TAM (fail-closed)",
            rc == 0 and "TAM süite koşulacak" in cikti, f"exit={rc} çıktı={cikti[:200]!r}")

# ── rapor ──────────────────────────────────────────────────────────────────────
gecen = sum(1 for _, ok, _ in SONUC if ok)
for ad, ok, detay in SONUC:
    print(f"  [{'PASS' if ok else 'FAIL'}] {ad}")
    if not ok:
        print(f"         -> {detay}")
mod = ("  [MUTASYON: fail-open]" if MUT_FAILOPEN else
       "  [MUTASYON: tamlık sökülü]" if MUT_TAMLIK else
       "  [MUTASYON: TAM satırı birimsiz]" if MUT_TAM_BIRIMSIZ else
       "  [MUTASYON: kip zaman aşımı koştu sayılır]" if MUT_KIP_ZAMAN else "")
print(f"\n{gecen}/{len(SONUC)} OK{mod}")
sys.exit(0 if gecen == len(SONUC) else 1)
