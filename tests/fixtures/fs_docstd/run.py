#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FIXTURE — FS doküman-standardı üçlüsü (2026-08-17, infra-expert F1-F5 turu).

KAPSAM (üç artefakt, tek korpus — üçü aynı kuralı üç yüzeyde uygular):
  ① `scripts/validators/check_fs_no_analysis_log.py`  — DOC-FS-05/06a sayacı (warn-first)
  ② `scripts/hooks/post_validate.py` `doc-fs` dalı    — edit-anı OKU-işaretçisi + özet
  ③ `scripts/doc_equivalence_check.py`                — DOC-FS-07 veri-kaybı ölçümü

NİÇİN VAR (ölçülmüş): gate ilk hâlinde 21 FS/EK dokümanının 16'sını "kirli" gösteriyordu ve
işaretlerin 31'i **belgenin kendi kimlik bilgisiydi** — kapak satırı (`| Versiyon | v1.3 |`),
başlıksız §1.1 versiyon tablosu (21 dokümanın 8'inde tablo ayrı başlık OLMADAN duruyor;
tek başına 37 işaret), §1.3 ilgili-doküman satırı, altbilgi ve belgenin KENDİ tanımladığı
`H-1` gap ID'leri. Bunlar temizlenemez ⇒ yeşil ERİŞİLEMEZ ⇒ uyarı duvar kâğıdına döner
("gürültü yapan hook ölü hooktur"). Aynı turda üç sessiz kusur daha kapandı: okunamayan
dosya "temiz" sayılıyordu · komşu-dizin yolu `relative_to` ile ÇÖKÜYORDU · denklik aracı
yol hatasını "KAYIP VAR" ile AYNI exit'e (1) düşürüyordu.

İKİ YÖN AYNI KORPUSTA (biri diğerinin kontrol grubudur):
  • YAKALAMA  — gerçek analiz-günlüğü izi (sürüm anlatısı, doc-gate ID, süreç ifadesi,
                kullanıcı alıntısı, uzun §1.1 satırı) İŞARETLENİR.
  • SESSİZLİK — kimlik/metadata satırı, meşru hata kodu, ileriye dönük "TS'te ölçülür",
                katman-2 dosyası İŞARETLENMEZ. (FP çapaları mutasyonlarda AYAKTA kalır.)

Koşum:  python tests/fixtures/fs_docstd/run.py
Mutasyonlar (DÖRDÜ DE koşulur — hiçbiri diğerini kapsamaz):
  --mutasyon-desen        C-sınıfı deseni körelt        → P vektörleri DÜŞMELİ
  --mutasyon-katman0      kimlik-satırı muafiyetini sök → N-kimlik vektörleri DÜŞMELİ
  --mutasyon-failclosed   okunamayan dosya = sessiz atla→ A6 DÜŞMELİ
  --mutasyon-strict       --strict yine hard yapsın      → A10 DÜŞMELİ
  --mutasyon-esinifi      E sınıfı desenini körelt        → A1 DÜŞMELİ
  --mutasyon-baslik       başlık taramasını kapat         → A11 DÜŞMELİ
  --mutasyon-express      infra-EXPRESS nudge'ını sök     → X1/X3/X4/X10/X11 DÜŞMELİ,
                          X5/X6b/X7/X9/X12/X13 AYAKTA
  --mutasyon-kosucu       core koşucu istisnasını sök (1/3)  → X10/X10b DÜŞMELİ, FP'ler AYAKTA
  --mutasyon-kosucu2      core koşucu sınıflandırmasını sök (2/3) → X10/X10b DÜŞMELİ
  --mutasyon-kosucu3      PROJE koşucu dalını sök (3/3)      → X11 DÜŞMELİ
                          (ÜÇ ayrı mutasyon: her parça tek başına NO-OP'tur — kayıt Q209)
  --mutasyon-onek         `core/` önekini sök             → Y1/Y2 DÜŞMELİ (yol çözülmez)
  --mutasyon-hook         doc-fs dalını sök             → B1-B3 · B5 · B8 · B9 · B9b · B11 · B12 · B13 ·
                          Y2 · Y3 DÜŞMELİ (ölçüldü 2026-09-13, 55/67), R1-R3 AYAKTA
  --mutasyon-kapanmis     nudge'dan `--kapanmis-karar`ı sök → Y3 DÜŞMELİ (öğretilen komut
                          ile aracın yüzeyi ayrışır; Y1/Y2 AYAKTA — ayrı değişmez)
  --mutasyon-boskapsam    `n_docs == 0` dalını sök (Q262)  → A12/A12b DÜŞMELİ,
                          A13 (dolu korpus HÂLÂ "temiz" der) AYAKTA — FP çapası
  --mutasyon-altagac      `docs` alt ağacını eski "yalnız ad==docs" süzgecine döndür (Q275)
                          → A14/A15/A16/A16b DÜŞMELİ; A14b (doğrudan docs/) · A14c · A18 AYAKTA
  --mutasyon-beyan        KAPSAM satırını sök (Q275) → A15/A15b/A16/A16b/A19 DÜŞMELİ
  --mutasyon-tur          `--tur`u yok say (hep FS/EK) (Q275) → A16/A16b DÜŞMELİ, A16c AYAKTA
  --mutasyon-hookagac     hook kök çözümünü sök → her yol eski "yalnız doğrudan docs/" ölçütüne
                          düşer (Q294) → B9/B9b/B12 DÜŞMELİ; B1-B8 · B10 · B11 · B13 AYAKTA
  --mutasyon-hookmutlak   hook `docs`u KÖKE GÖRELİ değil MUTLAK yolda arasın (Q294)
                          → B11 DÜŞMELİ (3. bağlam FP çapası); B9/B12/B13 AYAKTA
Herhangi biri tam puan verirse korpus O DEĞİŞMEZ için BOŞTUR.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

for _akis in (sys.stdout, sys.stderr):
    try:
        _akis.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

KOK = Path(__file__).resolve().parents[3]
VALIDATOR = KOK / "scripts" / "validators" / "check_fs_no_analysis_log.py"
HOOK = KOK / "scripts" / "hooks" / "post_validate.py"
DENKLIK = KOK / "scripts" / "doc_equivalence_check.py"
SHIM_SABLON = KOK / "claude" / "hook_shim.template.py"

# ── SANDBOX DOKÜMANLARI ───────────────────────────────────────────────────────
KIRLI_FS = """# FS-XX-999 — Örnek (Fonksiyonel Spesifikasyon)

## B1. Doküman Kontrolü
| Versiyon | Tarih | Yazar | Açıklama |
|---|---|---|---|
| v1.0 | 01.01.2026 | X | İlk sürüm |
| v1.2 | 02.01.2026 | X | %s |

## BÖLÜM 3: SÜREÇ (canlı-doğrulanmış — reuse/blast-radius)
Fatura tipi ZM12 seçilir (R-22 — DEV TVAK canlı ölçüldü; ilk turda alan adı yanlış yazılmıştı).
Kontrol Et butonu v1.5'te eklendi (doc-gate H-C netleşme).
Kullanıcı: "fiyat koşulumuz Z001 olmalı" — kullanıcı kararı 17.08.
Müşteri Malzeme No artık kalem satırında gösterilmez (R-6 revizyonu).
Şekil 1 — düz oklar koddan doğrulanmıştır; ön koşullar canlı S/4 DEV ölçümüyle doğrulanmış.
ÖK-05 bu revizyonla eklendi: kontrol edilmedi, build öncesi ayrıca doğrulanmalı.
""" % ("uzun anlatı " * 40)

TEMIZ_FS = """# FS-XX-998 v1.2 — Örnek (Fonksiyonel Spesifikasyon)

## B1. Doküman Kontrolü
| Versiyon | v1.2 |
| Durum | Onaylandı |

| Versiyon | Tarih | Yazar | Açıklama |
|---|---|---|---|
| v1.0 | 01.01.2026 | X | İlk sürüm |
| v1.2 | 02.01.2026 | X | Kolon eklendi |

### 1.3 İlgili Dokümanlar
| KD-XX-998 | Kullanıcı Kılavuzu | Yazıldı (v0.9) |
| RESEARCH-02 | S/4 DEV canlı teyit | ref_docs/RESEARCH-02.md |

## BÖLÜM 3: SÜREÇ
Fatura tipi ZM12'dir; teslimata bağlı fatura üretilir. Alan eşlemesi TS'te canlı ölçülür.
Miktar sıfırdan büyük olmalıdır; aksi halde L-01 hatası verilir ve kayıt M-02 ile kapatılır.
Bu kural standartta yazılmıştır ve değişmez.

<!-- E/C sınıfının FP KONTROL GRUBU — hepsi MEŞRU iş cümlesi, işaretlenmemeli -->
Bölünmeyen artık miktar hesaba katılır: artık = ana miktar − bölünme satırlarının toplamı.
Bakiye artık sayılmaz; kalan miktar HAZIR durumuna geçer.
Daha önce tahsis edilmiş bir lotun CEDNO'su sonradan değiştirilir; tahsis işaretlenir.
Sipariş ve mal çıkışı kontrolleri bu turda da ayrıca çalışır (ikinci güvenlik).
Alan eşlemesi build öncesi doğrulanmış olmalı.

*Doküman sonu — FS-XX-998 v1.2*
"""

# İÇ KONTROL GRUBU: aynı dosyada aynı sinyalin iki karşıt hâli.
IC_KONTROL_FS = """# FS-XX-997 — Örnek

## BÖLÜM 2: MEVCUT DURUM EKSİKLERİ
| **H-1** | Hareket sınıflandırması eksik. |
| **H-2** | Eşleşme üretilmiyor. |

## BÖLÜM 3: ÇÖZÜM
Sınıflandırma listesi eklenir (H-1 düzeltmesi) ve kolon ikiye ayrılır (H-2).
Buton matrisi netleştirildi (doc-gate M-6 netleşme).
"""

KATMAN2_EK = """# EK-B — Karar ve Kanıt Günlüğü

## R-22
(doc-gate v1.5 H-C) canlı ölçüldü, kullanıcı: "x" — ilk turda yanlış okunmuştu.
"""

# ⚠ Başlık YAZIM VARYANTI bilerek `| Ver. |` (canlı korpusta FS-EWM-000 böyle yazıyor;
# tek yazıma bağlanan atlama sınıfın yarısını ıskalar).
BASLIKSIZ_UZUN_FS = """# FS-XX-996 — Örnek

## B1. Doküman Kontrolü
| Ver. | Tarih | Yazar | Açıklama |
|---|---|---|---|
| v1.3 | 03.01.2026 | X | %s |

| v1.4 | 04.01.2026 | X | Kısa satır |

| Alan | Değer |
|---|---|
| Fatura tipi | v1.5'te ZM12 olarak değiştirildi (doc-gate H-1) |

## BÖLÜM 3: SÜREÇ
Sipariş kaydedilir ve teslimat oluşturulur.
""" % ("çok uzun sürüm anlatısı " * 30)

# Tek ihlali BAŞLIK satırında olan doküman: başlıklar eskiden hiç taranmıyordu.
BASLIK_FS = """# FS-XX-995 — Örnek

## 6. ETKİLENEN OBJELER (canlı-doğrulanmış — reuse/yeni/blast-radius)
Sipariş kaydedilir ve teslimat oluşturulur; kalemler tek tek işlenir.
"""

DQ_ESKI = """# FS-XX-001

| FR-001 | Kullanıcı malzeme kodunu ZSD001_T_HEAD tablosundan seçer ve miktarı girer. |
| FR-002 | Sistem 4500001234 numaralı referansı kontrol eder, uygun değilse P-01 verir. |

Kullanıcı teslimat tarihini 01.02.2026 girdiğinde sistem termin kontrolü yapar ve kaydeder.
"""
DQ_YENI_TAM = DQ_ESKI
DQ_YENI_KAYIPLI = """# FS-XX-001

| FR-001 | Kullanıcı malzeme kodunu ZSD001_T_HEAD tablosundan seçer ve miktarı girer. |
"""
DQ_ESKI_BUYUK = "Bu kural ZORUNLUDUR ve KESİNLİKLE uygulanır, aksi halde işlem REDDEDİLİR.\n"
DQ_YENI_KUCUK = "Bu kural zorunludur ve kesinlikle uygulanır, aksi halde işlem reddedilir.\n"


def _kur(sb: Path) -> None:
    (sb / "docs").mkdir(parents=True, exist_ok=True)
    (sb / "ref_docs").mkdir(parents=True, exist_ok=True)
    (sb / "scripts").mkdir(parents=True, exist_ok=True)
    (sb / "ui" / "app" / "webapp").mkdir(parents=True, exist_ok=True)
    (sb / "standards").mkdir(parents=True, exist_ok=True)
    (sb / "project.yaml").write_text("sap_profile: s4_private\nsource_root: SOURCE_CODES\n", encoding="utf-8")
    (sb / "docs" / "FS-XX-999_kirli.md").write_text(KIRLI_FS, encoding="utf-8")
    (sb / "docs" / "FS-XX-998_temiz.md").write_text(TEMIZ_FS, encoding="utf-8")
    (sb / "docs" / "FS-XX-997_ickontrol.md").write_text(IC_KONTROL_FS, encoding="utf-8")
    (sb / "docs" / "FS-XX-996_basliksiz.md").write_text(BASLIKSIZ_UZUN_FS, encoding="utf-8")
    (sb / "docs" / "FS-XX-995_baslik.md").write_text(BASLIK_FS, encoding="utf-8")
    (sb / "docs" / "EK-B-KARAR-GUNLUGU.md").write_text(KATMAN2_EK, encoding="utf-8")
    (sb / "governance").mkdir(parents=True, exist_ok=True)
    (sb / "governance" / "infra-findings.md").write_text("# kuyruk\n", encoding="utf-8")
    (sb / "scripts" / "validators-local").mkdir(parents=True, exist_ok=True)
    (sb / "scripts" / "validators-local" / "check_yerel.py").write_text("x = 1\n", encoding="utf-8")
    (sb / "docs" / "KD-XX-998_kilavuz.md").write_text(TEMIZ_FS, encoding="utf-8")
    (sb / "ref_docs" / "FS-benzeri-not.md").write_text(KIRLI_FS, encoding="utf-8")
    (sb / "ui" / "app" / "webapp" / "manifest.json").write_text("{}", encoding="utf-8")
    (sb / "scripts" / "sade.py").write_text("x = 1\n", encoding="utf-8")
    (sb / "standards" / "99-deneme.md").write_text("Bu kural ZORUNLU olarak uygulanır.\n", encoding="utf-8")
    if SHIM_SABLON.exists():
        shutil.copy2(SHIM_SABLON, sb / "scripts" / "hook_shim.py")


def _junction(sb: Path) -> bool:
    """<sandbox>/core → core kökü. **TAŞINABİLİR** (2026-08-19).

    Windows: junction (`mklink /J`) — yönetici YETKİSİ İSTEMEZ.
    POSIX:   symlink — junction kavramı YOKTUR; ölçülen şey "<proje>/core başka bir ağaca
             çözülüyor mu" olduğu için symlink eşdeğerdir (`os.readlink`/`resolve()`/
             `is_relative_to` her iki biçimi de çözer; `session_start`in junction kontrolü de
             `os.readlink` kullanır).

    ⛔ NEDEN: burada `subprocess.run(["cmd", ...])` KOŞULSUZDU ⇒ Linux'ta `cmd` bulunamayınca
    `FileNotFoundError` fırlatıyor ve fixture **kurulum aşamasında ÇÖKÜYORDU** — 38 alt vakanın
    HİÇBİRİ koşmuyordu. Windows'ta 38/38 OK olduğu için aylarca görünmedi; CI'da (Ubuntu)
    `exit 1`. Kanıt: CI koşumu 32236015054, `run.py:198` traceback.

    ⚠ DESEN UYDURULMADI: aynı işi CI'da yıllardır sorunsuz yapan kardeş artefakt
    `scripts/tests/guard_conformance.py::_core_link` (win32 → junction, aksi halde
    `symlink_to`) — bu fonksiyon o desenin aynısıdır. (Kardeş CI'da koşuyor: core-ci
    "Guard konformans matrisi" adımı.)
    """
    hedef = sb / "core"
    if hedef.is_symlink() or hedef.exists():
        return True
    if os.name == "nt":
        r = subprocess.run(["cmd", "/c", "mklink", "/J", str(hedef), str(KOK)],
                           capture_output=True, text=True)
        return r.returncode == 0 and hedef.exists()
    try:
        os.symlink(str(KOK), str(hedef), target_is_directory=True)
    except OSError as exc:                       # yetki/dosya-sistemi kısıtı — SESSİZ GEÇME
        print(f"  ⚠ NOT: symlink kurulamadı ({exc}) → kablolama vektörleri doğrudan çağrıyla koşar.")
        return False
    return hedef.exists()


def _bagi_kaldir(hedef: Path) -> None:
    """`<sandbox>/core` bağını kaldır — HEDEFİN İÇERİĞİNE DOKUNMADAN.

    Windows junction: `rmdir` bağı siler, hedefi DEĞİL (`shutil.rmtree` junction'ın İÇİNE
    girip core ağacını silebilir — bu satır o yüzden var). POSIX symlink: `os.unlink`.
    ⚠ Bu temizlik de eskiden koşulsuz `cmd` çağırıyordu: Linux'ta istisna fırlatıp
    `shutil.rmtree`e HİÇ gelinmiyordu ⇒ geçici dizinler sızıyordu.
    """
    try:
        if hedef.is_symlink():
            hedef.unlink()
        elif hedef.exists() and os.name == "nt":
            subprocess.run(["cmd", "/c", "rmdir", str(hedef)], capture_output=True)
    except Exception:
        pass


# ── KOŞUCULAR ─────────────────────────────────────────────────────────────────
def _val(validator: Path, *args, env=None) -> tuple:
    p = subprocess.run([sys.executable, str(validator), *args], cwd=str(KOK),
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env)
    return p.returncode, (p.stdout or ""), (p.stderr or "")


def _hook(sb: Path, hook_adi: str, payload, shim: bool, proje_env: bool = True,
          proje: Path = None, tmp: Path = None) -> tuple:
    """`proje`: CLAUDE_PROJECT_DIR'i sb yerine başka köke kur (Q294 3. bağlam) ·
    `tmp`: TMP/TEMP'i kum içine al (işaretsiz kökte OKU marker'ı gettempdir'e düşer — kum DIŞINA
    yazılmasın)."""
    ham = payload if isinstance(payload, str) else json.dumps(payload)
    env = dict(os.environ)
    env.pop("CLAUDE_PROJECT_DIR", None)
    if proje_env:
        env["CLAUDE_PROJECT_DIR"] = str(proje or sb)
    if tmp is not None:
        for anahtar in ("TMP", "TEMP", "TMPDIR"):
            env[anahtar] = str(tmp)
    if shim:
        cmd = [sys.executable, str(sb / "scripts" / "hook_shim.py"), hook_adi]
    else:
        cmd = [sys.executable, str(KOK / "scripts" / "hooks" / (hook_adi + ".py"))]
    p = subprocess.run(cmd, input=ham, cwd=str(sb), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env)
    return p.returncode, (p.stdout or ""), (p.stderr or "")


def _edit(yol: Path, sid: str) -> dict:
    return {"session_id": sid, "tool_name": "Edit",
            "tool_input": {"file_path": str(yol), "new_string": "x"}}


# ── MUTASYONLAR ───────────────────────────────────────────────────────────────
def _mutant(kip: str) -> tuple:
    """(validator_yolu, hook_adi) — mutant KOMŞULARININ yanına yazılır (import kırılmasın)."""
    v_yol, h_adi = VALIDATOR, "post_validate"
    if kip in ("hook", "express", "onek", "kapanmis", "kosucu", "kosucu2", "kosucu3",
               "hookagac", "hookmutlak"):
        kaynak = HOOK.read_text(encoding="utf-8")
        if kip in ("hookagac", "hookmutlak"):
            # ⛔ İKİ DEĞİŞMEZ, İKİ MUTASYON (Q294): (1) alt ağaç KAPSAMA girer · (2) `docs`
            # KÖKE GÖRELİ aranır. Biri tek başına diğerini ölçmez.
            if kip == "hookagac":
                yeni, n = re.subn(r"        kok = _docs_koku\(norm\)\n",
                                  "        kok = None\n", kaynak, count=1)
            else:
                yeni, n = re.subn(r"        parcalar = Path\(norm\)\.parent\.relative_to\(kok\)\.parts\n",
                                  "        parcalar = Path(norm).parent.parts\n", kaynak, count=1)
            _capa(n, kip)
            hedef = HOOK.parent / "_mutant_post_validate.py"
            hedef.write_text(yeni, encoding="utf-8")
            return v_yol, "_mutant_post_validate"
        if kip == "kapanmis":
            # #12③ — nudge'ın ÖĞRETTİĞİ komuttan `--kapanmis-karar` sökülür.
            yeni, n = re.subn(r'\n\s*"--kapanmis-karar <[^"]*"', "", kaynak, count=1)
            _capa(n, kip)
            hedef = HOOK.parent / "_mutant_post_validate.py"
            hedef.write_text(yeni, encoding="utf-8")
            return v_yol, "_mutant_post_validate"
        if kip == "onek":
            yeni, n = re.subn(r"        return core_onekle\(metin\)",
                              "        return metin", kaynak, count=1)
            _capa(n, kip)
            hedef = HOOK.parent / "_mutant_post_validate.py"
            hedef.write_text(yeni, encoding="utf-8")
            return v_yol, "_mutant_post_validate"
        if kip in ("kosucu", "kosucu2", "kosucu3"):
            # ⛔ İKİ MUTASYON, İKİ DEĞİŞMEZ (kayıt Q209): koşucu tanıma İKİ PARÇALIDIR ve
            # her parça TEK BAŞINA NO-OP'tur — biri sökülünce X10/X10b/X11 düşer, X6b/X12/X13
            # FP çapaları AYAKTA kalır. Tek mutasyon yazılsaydı yarısının ölü olduğu
            # görülmezdi (guard'ın 2026-08-29 üç-parçalı NO-OP tuzağının aynısı).
            if kip == "kosucu":     # (1) `_INFRA_HARIC` istisnası sökülür
                yeni, n = re.subn(
                    r"    if _INFRA_HARIC\.search\(norm\) and not \(_KOSUCU and _KOSUCU\.search\(norm\)\):",
                    "    if _INFRA_HARIC.search(norm):", kaynak, count=1)
            elif kip == "kosucu2":  # (2) `_INFRA_REL` koşucu sınıflandırması sökülür
                yeni, n = re.subn(
                    r"    if _INFRA_REL_KOSUCU is not None and _INFRA_REL_KOSUCU\.match\(rel\):",
                    "    if False:", kaynak, count=1)
            else:                   # (3) PROJE koşucu dalı sökülür (ad değil KONUM)
                yeni, n = re.subn(
                    r'    if re\.search\(r"/scripts/validators-local/fixtures/\.\+\\\.py\$", norm, re\.IGNORECASE\):',
                    "    if False:", kaynak, count=1)
            _capa(n, kip)
            hedef = HOOK.parent / "_mutant_post_validate.py"
            hedef.write_text(yeni, encoding="utf-8")
            return v_yol, "_mutant_post_validate"
        if kip == "express":
            yeni, n = re.subn(r"    _sinif = _paylasilan_infra\(norm, path\)",
                              "    _sinif = None", kaynak, count=1)
            _capa(n, kip)
            hedef = HOOK.parent / "_mutant_post_validate.py"
            hedef.write_text(yeni, encoding="utf-8")
            return v_yol, "_mutant_post_validate"
        # Q294: çapa `m_doc = re.search(r"/docs/…")` satırından tür-çözücü çağrısına taşındı.
        yeni, n = re.subn(r"    kind = _doc_turu\(norm\)\n", "    kind = None\n", kaynak, count=1)
        _capa(n, kip)
        hedef = HOOK.parent / "_mutant_post_validate.py"
        hedef.write_text(yeni, encoding="utf-8")
        return v_yol, "_mutant_post_validate"

    kaynak = VALIDATOR.read_text(encoding="utf-8")
    if kip == "desen":
        yeni, n = re.subn(r'    "C süreç ifadesi": re\.compile\(', '    "C süreç ifadesi": re.compile(\n        r"ZZZ-ESLESMEYEN-DESEN") or re.compile(', kaynak, count=1)
    elif kip == "katman0":
        yeni, n = re.subn(r'def _metadata_satiri\(s: str\) -> bool:\n(    """[^"]*"""\n)',
                          r'def _metadata_satiri(s: str) -> bool:\n\1    return False\n', kaynak, count=1)
    elif kip == "esinifi":
        yeni, n = re.subn(r'    "E önceden→şimdi": re\.compile\(',
                          '    "E önceden→şimdi": re.compile(\n        r"ZZZ-ESLESMEYEN") or re.compile(',
                          kaynak, count=1)
    elif kip == "baslik":
        yeni, n = re.subn(r'            if not in_log and not in_version and not in_code and level > 1:',
                          '            if False:', kaynak, count=1)
    elif kip == "strict":
        yeni, n = re.subn(r'    bulguda_exit1 = "--bulguda-exit1" in argv',
                          '    bulguda_exit1 = "--bulguda-exit1" in argv or "--strict" in argv',
                          kaynak, count=1)
    elif kip == "failclosed":
        yeni, n = re.subn(r'            okunamadi \+= 1\n', '            okunamadi += 0\n', kaynak, count=1)
    elif kip == "boskapsam":
        # Q262: sıfır-kapsam dalı sökülür → 0 doküman yine TEMİZ VERDİCT'i alır (eski kusur).
        yeni, n = re.subn(r'        if n_docs == 0:', '        if False:', kaynak, count=1)
    elif kip == "altagac":
        # Q275 ①: alt ağaç → eski "yalnız adı TAM docs olan klasör" süzgeci.
        yeni, n = re.subn(r'        if not _docs_agacinda\(dirpath, root\):',
                          '        if Path(dirpath).name.lower() != "docs":', kaynak, count=1)
    elif kip == "beyan":
        # Q275 ⭐: KAPSAM satırı sökülür (eski sessizlik).
        yeni, n = re.subn(r'\n    print\(beyan\)\n', '\n    pass\n', kaynak, count=1)
    elif kip == "tur":
        # Q275 ②: `--tur` doğrulanır ama YOK SAYILIR (hep varsayılan küme).
        yeni, n = re.subn(r'        turler = tuple\(t for t in _TURLER if t in istenen\)',
                          '        turler = _VARSAYILAN_TURLER', kaynak, count=1)
    else:
        raise SystemExit(f"bilinmeyen mutasyon: {kip}")
    _capa(n, kip)
    hedef = VALIDATOR.parent / "_mutant_check_fs.py"
    hedef.write_text(yeni, encoding="utf-8")
    return hedef, h_adi


def _capa(n: int, kip: str) -> None:
    if n != 1:
        raise SystemExit(f"[KOSUCU DURDU] mutasyon capasi bulunamadi (kip={kip}) — "
                         "kaynak degismis olabilir; SAYI RAPORLAMIYORUM.")


def main() -> int:
    kip = None
    for a in sys.argv[1:]:
        if a.startswith("--mutasyon-"):
            kip = a.replace("--mutasyon-", "")

    validator, hook_adi = (VALIDATOR, "post_validate")
    sb = Path(tempfile.mkdtemp(prefix="fs_docstd_"))
    sonuc = []

    def ekle(ad, ok, detay):
        sonuc.append((ad, ok, detay))

    try:
        if kip:
            validator, hook_adi = _mutant(kip)
            print(f"  (MUTASYON: {kip} — ayirt edici vektorler DUSMELI)\n")
        _kur(sb)
        d = sb / "docs"
        env = dict(os.environ, CLAUDE_PROJECT_DIR=str(sb))

        # ── ① VALIDATOR ────────────────────────────────────────────────────
        rc, out, _ = _val(validator, "--file", str(d / "FS-XX-999_kirli.md"), "--bulguda-exit1", env=env)
        siniflar = sum(x in out for x in ("A sürüm-etiketi", "B gate-bulgu ID",
                                          "C süreç ifadesi", "D kullanıcı alıntı",
                                          "E önceden→şimdi"))
        ekle("A1 kirli FS → BEŞ sınıfın hepsi + exit 1", rc == 1 and siniflar == 5,
             f"exit={rc} sinif={siniflar}/5")
        ekle("A1b kirli FS'te uzun §1.1 satırı da raporlanıyor", "§1.1" in out,
             f"uzun_satir={'VAR' if '§1.1' in out else 'YOK'}")

        # FP ÇAPASI — kimlik/metadata/meşru kod: temiz FS gerçekten TEMİZ olabilmeli
        rc, out, _ = _val(validator, "--file", str(d / "FS-XX-998_temiz.md"), "--bulguda-exit1", env=env)
        ekle("A2 temiz FS (kapak+versiyon tablosu+ilgili dok.+altbilgi+L-01) → exit 0 temiz",
             rc == 0 and "temiz" in out, f"exit={rc} out={out.strip()[:70]}")

        rc, out, _ = _val(validator, "--file", str(d / "EK-B-KARAR-GUNLUGU.md"), "--bulguda-exit1", env=env)
        ekle("A3 katman-2 EK (Karar ve Kanıt Günlüğü) → taranmaz, exit 0",
             rc == 0 and "temiz" in out, f"exit={rc}")

        rc, out, _ = _val(validator, "--file", str(d / "FS-XX-996_basliksiz.md"), "--bulguda-exit1", env=env)
        # DURUM SIZMASI ÇAPASI: versiyon tablosundan SONRAKİ tablo yine GÖVDEDİR
        # (boş satır tabloyu kapatır) — aksi hâlde §1.1 muafiyeti belgeye yayılırdı.
        ekle("A4 BAŞLIKSIZ versiyon tablosu (`| Ver. |`): satırları gövde DEĞİL + uzunluk İŞLER, "
             "AMA sonraki tablo yine taranır",
             rc == 1 and "§1.1" in out and "A sürüm-etiketi" in out and "B gate-bulgu ID" in out,
             f"exit={rc} uzun={'VAR' if '§1.1' in out else 'YOK'} "
             f"sonraki_tablo={'TARANDI' if 'B gate-bulgu ID' in out else 'KAÇTI'}")

        rc, out, _ = _val(validator, "--file", str(d / "FS-XX-997_ickontrol.md"), "--bulguda-exit1", env=env)
        b_sayi = 0
        m = re.search(r"B gate-bulgu ID: (\d+)", out)
        if m:
            b_sayi = int(m.group(1))
        ekle("A5 İÇ KONTROL: belge-içi H-1/H-2 atfı sayılmaz, 'doc-gate M-6' SAYILIR",
             rc == 1 and b_sayi == 1 and "doc-gate" in out, f"exit={rc} B={b_sayi} (beklenen 1)")

        rc, out, err = _val(validator, "--file", str(d / "YOK-DOSYA-FS-1.md"), "--bulguda-exit1", env=env)
        # ⚠ ÇAPA "temiz" KELİMESİ DEĞİL, TEMİZ-VERDİCT cümlesidir: fail-closed mesajının
        # kendisi ("bu 'temiz' ANLAMINA GELMEZ") kelimeyi taşıyor — kelime çapası sahte FAIL verdi.
        temiz_verdict = "): temiz" in out
        ekle("A6 FAIL-CLOSED: okunamayan dosya TEMİZ VERDİCT'i vermez (exit 2)",
             rc == 2 and "ÖLÇÜLEMEDİ" in out and not temiz_verdict,
             f"exit={rc} olcemedi={'VAR' if 'ÖLÇÜLEMEDİ' in out else 'YOK'} temiz_verdict={'VAR' if temiz_verdict else 'YOK'}")

        # komşu-dizin tuzağı: str-prefix eşleşir ama relative_to ATAR → çökme
        komsu = Path(str(sb) + "2")
        (komsu / "docs").mkdir(parents=True, exist_ok=True)
        (komsu / "docs" / "FS-XX-995.md").write_text(KIRLI_FS, encoding="utf-8")
        rc, out, err = _val(validator, "--file", str(komsu / "docs" / "FS-XX-995.md"), "--bulguda-exit1", env=env)
        ekle("A7 KOMŞU dizin (…2) yolu → çökme YOK, bulgu raporlanır",
             rc == 1 and "işaretli satır" in out and "Traceback" not in err,   # Q414: bulgu izi
             f"exit={rc} traceback={'VAR' if 'Traceback' in err else 'YOK'}")

        rc, out, err = _val(validator, "--file", env=env)
        ekle("A8 --file değersiz → net hata, çökme YOK", rc == 2 and "Traceback" not in err,
             f"exit={rc} traceback={'VAR' if 'Traceback' in err else 'YOK'}")

        # doc-gate v2.0: BAŞLIK satırındaki süreç izi de gövdedir
        rc, out, _ = _val(validator, "--file", str(d / "FS-XX-995_baslik.md"), "--bulguda-exit1", env=env)
        ekle("A11 tek ihlal BAŞLIK satırında → yakalanır (başlıklar eskiden hiç taranmıyordu)",
             rc == 1 and "C süreç ifadesi" in out, f"exit={rc}")

        # WARN-FIRST SÖZLEŞMESİ: run_all_validators --strict bu gate'i hard'a TERFİ ETTİRMEZ
        rc, out, _ = _val(validator, "--file", str(d / "FS-XX-999_kirli.md"), "--strict", env=env)
        ekle("A10 warn-first: --strict bulgu VARKEN bile exit 0 (kazara hard'a terfi YOK)",
             rc == 0 and "analiz-günlüğü işareti" in out, f"exit={rc} (beklenen 0)")

        rc, out, _ = _val(validator, "--selftest", env=env)
        ekle("A9 --selftest OK", rc == 0 and "OK" in out, f"exit={rc}")

        # ── Q262 (2026-09-09): SIFIR KAPSAM ≠ TEMİZ ────────────────────────
        # "0 doküman tarandı" ile "21 doküman tarandı, işaret yok" AYNI cümleye
        # düşüyordu. Ölçüm KORPUS düzeyindedir (tek dosya değil): `--file` verilince
        # n_docs her zaman 1'dir, kusur yalnız TAM TARAMADA görünür.
        # ⚠ ÇAPA "temiz" KELİMESİ DEĞİL, TEMİZ-VERDİCT cümlesidir (A6 ile aynı sözleşme).
        bos = Path(str(sb) + "3")
        (bos / "scripts").mkdir(parents=True, exist_ok=True)   # proje var, FS/EK YOK
        rc, out, err = _val(validator, "--bulguda-exit1",
                            env=dict(os.environ, CLAUDE_PROJECT_DIR=str(bos)))
        temiz_verdict = "): temiz" in out
        ekle("A12 SIFIR KAPSAM: 0 doküman → TEMİZ VERDİCT'i YOK, ayırt edilebilir mesaj "
             "(exit 0 KORUNUR — sıfır kapsam meşru)",
             rc == 0 and not temiz_verdict and "BULUNAMADI" in out and "KAPSAM SIFIR" in out,
             f"exit={rc} temiz_verdict={'VAR' if temiz_verdict else 'YOK'} "
             f"bulunamadi={'VAR' if 'BULUNAMADI' in out else 'YOK'} "
             f"kapsam_sifir={'VAR' if 'KAPSAM SIFIR' in out else 'YOK'}")
        ekle("A12b sıfır-kapsam satırı EYLEME DÖNÜŞÜR: çözülen kök + IX_SOURCE_ROOT yazılı "
             "(K1 `kapsam_eki` sözleşmesi)",
             "kök=" in out and "IX_SOURCE_ROOT" in out,
             f"kok={'VAR' if 'kök=' in out else 'YOK'} out={out.strip()[:90]}")

        # FP ÇAPASI / POZİTİF KONTROL — gerçekten denetlenmiş TEMİZ korpus hâlâ "temiz"
        # demeli: fix "her yeşili şüpheliye çevirme" yönünde gevşemedi/sertleşmedi.
        dolu = Path(str(sb) + "4")
        (dolu / "docs").mkdir(parents=True, exist_ok=True)
        (dolu / "docs" / "FS-XX-990_temiz.md").write_text(TEMIZ_FS, encoding="utf-8")
        rc, out, _ = _val(validator, "--bulguda-exit1",
                          env=dict(os.environ, CLAUDE_PROJECT_DIR=str(dolu)))
        ekle("A13 FP ÇAPASI: DOLU ve temiz korpus (1 doküman) → HÂLÂ 'temiz' verdict'i + payda",
             rc == 0 and "): temiz" in out and "1 FS/EK dokümanı" in out,
             f"exit={rc} out={out.strip()[:90]}")
        out_dolu = out

        # ── Q275 (2026-09-13): KAPSAM = `docs` ALT AĞACI + TÜR BEYANI ──────
        # Kusur: yalnız adı TAM `docs` olan klasörün doğrudan FS/EK'si taranıyordu
        # (alt klasör görünmüyordu) ve TS/KD'nin taranmadığı HİÇ söylenmiyordu.
        # Sandbox bilinçli KARIŞIK: ayırt edici (alt klasör) + kontrol grubu (doğrudan) +
        # FP çapaları (_SKIP, docs DIŞI, öneksiz, TS/KD varsayılanda) aynı ağaçta.
        agac = Path(str(sb) + "5")
        pk = agac / "SOURCE_CODES" / "SD" / "ZSD001_CLC"
        for alt in (pk / "docs" / "alt" / "node_modules", pk / "docs" / "alt" / "ts-parts",
                    pk / "ref_docs"):
            alt.mkdir(parents=True, exist_ok=True)
        yaz = {
            pk / "docs" / "FS-XX-980_dogrudan.md": KIRLI_FS,          # kontrol grubu
            pk / "docs" / "alt" / "FS-XX-981_altklasor.md": KIRLI_FS,  # ⭐ ayırt edici
            pk / "docs" / "alt" / "EK-A-XX-981.md": TEMIZ_FS,          # alt klasör, temiz
            pk / "docs" / "TS-XX-980.md": KIRLI_FS,                    # TS doğrudan
            pk / "docs" / "alt" / "ts-parts" / "TS-XX-981-p1.md": KIRLI_FS,
            pk / "docs" / "alt" / "KD-XX-981.md": KIRLI_FS,
            pk / "docs" / "alt" / "node_modules" / "FS-XX-982_paket.md": KIRLI_FS,  # _SKIP
            pk / "ref_docs" / "FS-XX-983_not.md": KIRLI_FS,            # docs DIŞI
            pk / "docs" / "alt" / "notlar.md": KIRLI_FS,               # öneksiz
        }
        for yol, metin in yaz.items():
            yol.write_text(metin, encoding="utf-8")
        env_agac = dict(os.environ, CLAUDE_PROJECT_DIR=str(agac))

        def _warn_adlari(out):
            return {re.split(r"[\\/]", ln[7:].split(": gövde")[0])[-1]
                    for ln in out.splitlines() if ln.startswith("[WARN] ")}

        rc, out, err = _val(validator, "--bulguda-exit1", env=env_agac)
        w = _warn_adlari(out)
        ekle("A14 ⭐ AYIRT EDİCİ: docs/<alt>/FS-*.md TARANIR (önce: görünmüyordu)",
             rc == 1 and "FS-XX-981_altklasor.md" in w and "(3 doküman)" in out,
             f"exit={rc} warn={sorted(w)}")
        ekle("A14b KONTROL GRUBU: doğrudan docs/FS-*.md HÂLÂ taranır",
             "FS-XX-980_dogrudan.md" in w, f"warn={sorted(w)}")
        yasak = {"FS-XX-982_paket.md", "FS-XX-983_not.md", "notlar.md",
                 "TS-XX-980.md", "TS-XX-981-p1.md", "KD-XX-981.md"}
        ekle("A14c FP ÇAPASI: _SKIP (node_modules) · docs DIŞI (ref_docs) · öneksiz · TS/KD "
             "varsayılanda TARANMAZ", not (w & yasak) and "Traceback" not in err,
             f"sizan={sorted(w & yasak)}")
        rx_beyan = "KAPSAM: FS/EK 3 tarandı · TS 2 / KD 1 TARANMADI (--tur fs,ek,ts,kd ile aç)"
        ekle("A15 ⭐ KAPSAM BEYANI: taranan FS/EK + TARANMAYAN TS/KD sayısı (koddan türetilir)",
             rx_beyan in out, f"beyan={[l for l in out.splitlines() if l.startswith('KAPSAM')]}")

        _, out_bos, _ = _val(validator, env=dict(os.environ, CLAUDE_PROJECT_DIR=str(bos)))
        ekle("A15b KAPSAM satırı SIFIR-BULGU anında da basılır (temiz korpus + sıfır kapsam)",
             "KAPSAM: FS/EK 1 tarandı · TS 0 / KD 0 TARANMADI" in out_dolu
             and "KAPSAM: FS/EK 0 tarandı · TS 0 / KD 0 TARANMADI" in out_bos
             and "): temiz" in out_dolu,
             f"dolu={'VAR' if 'KAPSAM:' in out_dolu else 'YOK'} bos={'VAR' if 'KAPSAM:' in out_bos else 'YOK'}")

        rc, out, err = _val(validator, "--bulguda-exit1", "--tur", "fs,ek,ts,kd", env=env_agac)
        w = _warn_adlari(out)
        ekle("A16 ⭐ OPT-IN `--tur fs,ek,ts,kd`: TS (alt klasör dahil) + KD taranır, beyan 'taranmayan yok'",
             rc == 1 and {"TS-XX-980.md", "TS-XX-981-p1.md", "KD-XX-981.md",
                          "FS-XX-981_altklasor.md"} <= w
             and not (w & {"FS-XX-982_paket.md", "FS-XX-983_not.md", "notlar.md"})
             and "KAPSAM: FS/EK/TS/KD 6 tarandı · taranmayan tür yok" in out,
             f"exit={rc} warn={sorted(w)}")

        rc, out, _ = _val(validator, "--tur=TS", env=env_agac)
        w = _warn_adlari(out)
        ekle("A16b `--tur=TS` yalnız TS: FS/EK/KD TARANMADI diye sayılır + warn-first exit 0 KORUNUR",
             rc == 0 and w == {"TS-XX-980.md", "TS-XX-981-p1.md"}
             and "KAPSAM: TS 2 tarandı · FS 2 / EK 1 / KD 1 TARANMADI" in out,
             f"exit={rc} warn={sorted(w)}")

        rc1, out1, err1 = _val(validator, "--tur", "zz", env=env_agac)
        rc2, out2, err2 = _val(validator, "--tur", env=env_agac)
        rc3, out3, err3 = _val(validator, "--tur", "--bulguda-exit1", env=env_agac)
        ekle("A16c `--tur` bilinmeyen/değersiz → net hata exit 2, çökme YOK, sessiz varsayılana DÜŞMEZ",
             (rc1, rc2, rc3) == (2, 2, 2) and all("[HATA]" in o for o in (out1, out2, out3))
             and not any("Traceback" in e for e in (err1, err2, err3)),
             f"exit={(rc1, rc2, rc3)}")

        # 3. BAĞLAM — proje kökünün ÜSTÜNDE `docs` adlı dizin: kapsam genişlememeli.
        ust = Path(str(sb) + "6") / "docs" / "proje"
        (ust / "ref_docs").mkdir(parents=True, exist_ok=True)
        (ust / "notlar").mkdir(parents=True, exist_ok=True)
        (ust / "ref_docs" / "FS-XX-984.md").write_text(KIRLI_FS, encoding="utf-8")
        (ust / "notlar" / "FS-XX-985.md").write_text(KIRLI_FS, encoding="utf-8")
        rc, out, _ = _val(validator, "--bulguda-exit1",
                          env=dict(os.environ, CLAUDE_PROJECT_DIR=str(ust)))
        # ⚠ Çapa `BULUNAMADI` DEĞİL, payda: sıfır-dal METNİNE bağlanırsa `--mutasyon-boskapsam`
        # bu FP çapasını da düşürür (ölçüldü) ve A18 kendi değişmezinden başka bir şeyi ölçer.
        ekle("A18 3.BAĞLAM FP ÇAPASI: kökün ÜST dizini `docs` → proje 'docs ağacı' SAYILMAZ (0 doküman)",
             rc == 0 and re.search(r"(?<!\d)0 FS/EK dokümanı", out) is not None
             and not _warn_adlari(out),
             f"exit={rc} warn={sorted(_warn_adlari(out))}")

        rc, out, _ = _val(validator, "--file", str(d / "FS-XX-999_kirli.md"), env=env)
        ekle("A19 --file kipinde de KAPSAM satırı: ağacın TARANMADIĞI söylenir",
             rc == 0 and "KAPSAM: --file tek doküman" in out, f"exit={rc}")

        # ── ② HOOK (GERÇEK KABLOLAMA: hook_shim) ───────────────────────────
        shim_var = (sb / "scripts" / "hook_shim.py").exists() and _junction(sb)
        if not shim_var:
            print("  ⚠ NOT: hook_shim/junction kurulamadı → hook vektörleri DOĞRUDAN "
                  "çağrıyla koşuyor (kablolama KANITLANMADI, davranış kanıtlanıyor).\n")

        rc, _, err = _hook(sb, hook_adi, _edit(d / "FS-XX-999_kirli.md", "oturum-1"), shim_var)
        ekle("B1 kirli FS ilk dokunuş → exit 2 + ÖNCE OKU + UYARI",
             rc == 2 and "ÖNCE OKU" in err and "UYARI" in err,
             f"exit={rc} oku={'VAR' if 'ÖNCE OKU' in err else 'YOK'} uyari={'VAR' if 'UYARI' in err else 'YOK'}")

        rc, _, err = _hook(sb, hook_adi, _edit(d / "FS-XX-999_kirli.md", "oturum-1"), shim_var)
        ekle("B2 aynı oturum 2. dokunuş → OKU TEKRARLAMAZ, UYARI sürer",
             rc == 2 and "ÖNCE OKU" not in err and "UYARI" in err,
             f"exit={rc} oku={'VAR' if 'ÖNCE OKU' in err else 'YOK'}")

        rc, _, err = _hook(sb, hook_adi, _edit(d / "FS-XX-998_temiz.md", "oturum-2"), shim_var)
        ekle("B3 temiz FS yeni oturum → yalnız OKU (UYARI YOK)",
             rc == 2 and "ÖNCE OKU" in err and "UYARI" not in err,
             f"exit={rc} uyari={'VAR' if 'UYARI' in err else 'YOK'}")

        rc, _, err = _hook(sb, hook_adi, _edit(d / "FS-XX-998_temiz.md", "oturum-2"), shim_var)
        ekle("B4 temiz FS aynı oturum 2. dokunuş → exit 0 TAM SESSİZ",
             rc == 0 and not err.strip(), f"exit={rc} stderr={len(err.strip())}b")

        rc, _, err = _hook(sb, hook_adi, _edit(d / "KD-XX-998_kilavuz.md", "oturum-3"), shim_var)
        ekle("B5 KD dokümanı → OKU var, FS/EK gate'i KOŞMAZ (UYARI yok)",
             rc == 2 and "ÖNCE OKU" in err and "UYARI" not in err, f"exit={rc}")

        rc, _, err = _hook(sb, hook_adi, _edit(sb / "ref_docs" / "FS-benzeri-not.md", "oturum-4"), shim_var)
        ekle("B6 docs/ DIŞI md (ref_docs) → exit 0 sessiz", rc == 0 and not err.strip(),
             f"exit={rc} stderr={len(err.strip())}b")

        rc, _, err = _hook(sb, hook_adi, "{bozuk-json", shim_var)
        ekle("B7 bozuk JSON → exit 0 + GIRDI-PARSE-EDILEMEDI (fail-safe korundu)",
             rc == 0 and "GIRDI-PARSE-EDILEMEDI" in err, f"exit={rc}")

        # CLAUDE_PROJECT_DIR YOK: marker kökü dosyadan çözülmeli (yoksa dedup ölür)
        rc1, _, e1 = _hook(sb, hook_adi, _edit(d / "FS-XX-998_temiz.md", "oturum-5"), shim_var, proje_env=False)
        rc2, _, e2 = _hook(sb, hook_adi, _edit(d / "FS-XX-998_temiz.md", "oturum-5"), shim_var, proje_env=False)
        ekle("B8 CLAUDE_PROJECT_DIR YOK → marker proje kökünden bulunur (2. dokunuş sessiz)",
             "ÖNCE OKU" in e1 and "ÖNCE OKU" not in e2,
             f"1.={'OKU' if 'ÖNCE OKU' in e1 else '-'} 2.={'OKU' if 'ÖNCE OKU' in e2 else '-'}")

        # ── Q294 (2026-09-13): doc-fs dalının evreni = `docs` ALT AĞACI (validator Q275 hizası) ──
        # Kusur: hook yalnız DOĞRUDAN `docs/` çocuğunda ateşliyordu (A14'ün hook kardeşi).
        # Kontrol grubu B1-B5 (doğrudan docs/) · FP çapaları B6/B10/B11 · daraltma çapası B13.
        (d / "alt" / "derin").mkdir(parents=True, exist_ok=True)
        (d / "alt" / "FS-XX-981_altklasor.md").write_text(KIRLI_FS, encoding="utf-8")
        (d / "alt" / "derin" / "TS-XX-981.md").write_text(KIRLI_FS, encoding="utf-8")
        (sb / "mydocs" / "alt").mkdir(parents=True, exist_ok=True)
        (sb / "mydocs" / "alt" / "FS-XX-982.md").write_text(KIRLI_FS, encoding="utf-8")

        rc, _, err = _hook(sb, hook_adi, _edit(d / "alt" / "FS-XX-981_altklasor.md", "oturum-q294a"), shim_var)
        ekle("B9 ⭐ AYIRT EDİCİ: docs/<alt>/FS-*.md → exit 2 + ÖNCE OKU + UYARI (önce: sessiz)",
             rc == 2 and "ÖNCE OKU" in err and "UYARI" in err,
             f"exit={rc} oku={'VAR' if 'ÖNCE OKU' in err else 'YOK'} uyari={'VAR' if 'UYARI' in err else 'YOK'}")

        rc, _, err = _hook(sb, hook_adi, _edit(d / "alt" / "derin" / "TS-XX-981.md", "oturum-q294b"), shim_var)
        ekle("B9b docs/<alt>/<derin>/TS-*.md → OKU var, FS/EK gate'i KOŞMAZ (TS kapsamı B5 ile aynı)",
             rc == 2 and "ÖNCE OKU" in err and "UYARI" not in err,
             f"exit={rc} oku={'VAR' if 'ÖNCE OKU' in err else 'YOK'} uyari={'VAR' if 'UYARI' in err else 'YOK'}")

        rc, _, err = _hook(sb, hook_adi, _edit(sb / "mydocs" / "alt" / "FS-XX-982.md", "oturum-q294c"), shim_var)
        ekle("B10 FP ÇAPASI: adı `docs` OLMAYAN klasör (mydocs/alt) → exit 0 sessiz",
             rc == 0 and not err.strip(), f"exit={rc} stderr={len(err.strip())}b")

        # 3. BAĞLAM — kökün ÜST dizini `docs` (A18'in hook kardeşi). ⚠ İç kontrol grubu AYNI
        # env ile: kök altındaki gerçek `docs/` ateşlemeli — yoksa sessizlik "hook hiç koşmadı"
        # (shim/env kırığı) ile ayırt edilemez. ⚠ DOĞRUDAN çağrı (shim DEĞİL): shim core'u
        # `CLAUDE_PROJECT_DIR/core`tan bulur, bu kökte core bağı yok. Kablolama B1-B9'da kanıtlı.
        ust = Path(str(sb) + "6") / "docs" / "proje"
        (ust / "docs").mkdir(parents=True, exist_ok=True)
        (ust / "docs" / "FS-XX-987.md").write_text(KIRLI_FS, encoding="utf-8")
        rc_n, _, err_n = _hook(sb, hook_adi, _edit(ust / "notlar" / "FS-XX-985.md", "oturum-q294d"),
                               False, proje=ust)
        rc_k, _, err_k = _hook(sb, hook_adi, _edit(ust / "docs" / "FS-XX-987.md", "oturum-q294e"),
                               False, proje=ust)
        ekle("B11 3.BAĞLAM FP ÇAPASI: kökün ÜSTÜ `docs` → kök/notlar/FS sessiz; iç kontrol kök/docs/FS ateşler",
             rc_n == 0 and not err_n.strip() and rc_k == 2 and "UYARI" in err_k,
             f"notlar exit={rc_n} stderr={len(err_n.strip())}b · kontrol exit={rc_k} "
             f"uyari={'VAR' if 'UYARI' in err_k else 'YOK'}")

        # Windows ters bölü yazımı (payload'da). POSIX'te dosya bu yazımla okunamaz ⇒ gate
        # ÖLÇEMEDİ notu basabilir; değişmez nudge'ın ATEŞLEMESİDİR, UYARI değil.
        ters = str(d / "alt" / "FS-XX-981_altklasor.md").replace("/", "\\")
        rc, _, err = _hook(sb, hook_adi, {"session_id": "oturum-q294f", "tool_name": "Edit",
                                          "tool_input": {"file_path": ters, "new_string": "x"}}, shim_var)
        ekle("B12 ters bölülü docs\\alt\\FS-*.md → exit 2 + ÖNCE OKU",
             rc == 2 and "ÖNCE OKU" in err, f"exit={rc} oku={'VAR' if 'ÖNCE OKU' in err else 'YOK'}")

        # DARALTMA ÇAPASI — kök ÇÖZÜLEMEYEBİLİR (env yok, kumda project.yaml/.git yok): eski
        # ölçütün ateşlediği doğrudan `docs/` çocuğu yine ateşlemeli. Çapa UYARI'dır (gate
        # sonucu), OKU değil: marker kökü burada TMP'ye düşer, dedup'a bağlanmasın.
        isz = Path(str(sb) + "8")
        (isz / "docs").mkdir(parents=True, exist_ok=True)
        (isz / "docs" / "FS-XX-970.md").write_text(KIRLI_FS, encoding="utf-8")
        rc, _, err = _hook(sb, hook_adi, _edit(isz / "docs" / "FS-XX-970.md", "oturum-q294g"),
                           shim_var, proje_env=False, tmp=isz)
        ekle("B13 DARALTMA ÇAPASI: env + işaret dosyası YOK, doğrudan docs/FS → exit 2 + UYARI (eski davranış)",
             rc == 2 and "UYARI" in err, f"exit={rc} uyari={'VAR' if 'UYARI' in err else 'YOK'}")

        # ── İNFRA-EXPRESS NUDGE (PATTERN #30): EXPRESS mi kuyruk mu? ───────
        def _ifade(err):
            return ("PAYLAŞILAN İNFRA" in err and "EXPRESS" in err
                    and "infra-findings.md" in err)

        rc, _, err = _hook(sb, hook_adi, _edit(KOK / "scripts" / "validators" / "check_x.py", "oturum-infra"), shim_var)
        ekle("X1 core validator .py ilk dokunuş → EXPRESS/kuyruk yol-ayrımı + 4 şart",
             rc == 2 and _ifade(err) and "④" in err, f"exit={rc} nudge={'VAR' if _ifade(err) else 'YOK'}")

        # X2 AYNI ZAMANDA "erken-return YOK" kanıtı: nudge susunca akış TRIGGER/HIZLI_KUME
        # yoluna devam edip validator alt-kümesini koşuyor ve temiz olduğu için exit 0 veriyor.
        rc, _, err = _hook(sb, hook_adi, _edit(KOK / "scripts" / "validators" / "check_y.py", "oturum-infra"), shim_var)
        ekle("X2 aynı oturum 2. validator .py → nudge TEKRARLAMAZ + HIZLI_KUME yolu KOŞUYOR (exit 0)",
             rc == 0 and not _ifade(err), f"exit={rc} nudge={'VAR' if _ifade(err) else 'YOK'}")

        rc, _, err = _hook(sb, hook_adi, _edit(sb / "core" / "scripts" / "hooks" / "yeni_hook.py", "oturum-inf2"), shim_var)
        ekle("X3 junction yazımı (<proje>/core/scripts/hooks/*.py) → nudge",
             _ifade(err), f"exit={rc} nudge={'VAR' if _ifade(err) else 'YOK'}")

        rc, _, err = _hook(sb, hook_adi, _edit(sb / "scripts" / "validators-local" / "check_yerel.py", "oturum-inf3"), shim_var)
        ekle("X4 proje-lokal validators-local/*.py → nudge (overlay gate'i de paylaşılan infra)",
             _ifade(err), f"exit={rc} nudge={'VAR' if _ifade(err) else 'YOK'}")

        rc, _, err = _hook(sb, hook_adi, _edit(sb / "scripts" / "sade.py", "oturum-inf4"), shim_var)
        ekle("X5 FP ÇAPASI: sıradan proje script'i → nudge YOK, exit 0 sessiz",
             rc == 0 and not err.strip(), f"exit={rc} stderr={len(err.strip())}b")

        # ⭐ X6 EMEKLİ (2026-08-29, kayıt Q209). Eski hâli `tests/fixtures/x/run.py` yolunu
        # "fixture ⇒ infra kararı DEĞİL" FP çapası olarak kullanıyordu. Kardeş kol
        # `infra_write_guard` aynı gün AYNI yolu KORUMAYA aldı ⇒ iki artefakt aynı dosya
        # hakkında ZIT şeyler iddia eder oldu. Ölçüm kardeş kolu haklı buldu: KOŞUCU kanıt
        # aracıdır (gate'in doğruluğu = koşucusunun doğruluğu), KORPUS ise veridir.
        # X6'nın ASIL NİYETİ (fixture VERİSİ susmalı) X6b'de yaşıyor — senaryo emekli oldu,
        # değişmez emekli OLMADI.
        rc, _, err = _hook(sb, hook_adi, _edit(KOK / "tests" / "fixtures" / "x" / "bad" / "veri.py",
                                               "oturum-inf5"), shim_var)
        ekle("X6b FP ÇAPASI: fixture KORPUSU (bad/*.py) → nudge YOK (veri, infra KARARI değil)",
             not _ifade(err), f"exit={rc} nudge={'VAR' if _ifade(err) else 'YOK'}")

        # ── KOŞUCU ALT-SINIFI (kayıt Q209): kopya-tanım drift'i kapandı ────
        rc, _, err = _hook(sb, hook_adi, _edit(KOK / "tests" / "fixtures" / "x" / "run.py",
                                               "oturum-inf5b"), shim_var)
        ekle("X10 ⭐ AYIRT EDİCİ: fixture KOŞUCUSU (tests/fixtures/*/run.py) → nudge VAR "
             "(guard ile AYNI cevap; önce: sessiz)",
             _ifade(err), f"exit={rc} nudge={'VAR' if _ifade(err) else 'YOK'}")

        rc, _, err = _hook(sb, hook_adi, _edit(KOK / "tests" / "run_fixture_tests.py",
                                               "oturum-inf5c"), shim_var)
        ekle("X10b süit koşucusu (tests/run_*.py) da KOŞUCUDUR → nudge VAR",
             _ifade(err), f"exit={rc} nudge={'VAR' if _ifade(err) else 'YOK'}")

        # Proje tarafında sınıf AD ile değil KONUM ile tanınır (tüketici projede koşucular
        # `kur_ve_kos.py` / `mutasyon_kosumu.py` gibi adlar taşır — ad-bağımlı desen ıskalar).
        rc, _, err = _hook(sb, hook_adi, _edit(sb / "scripts" / "validators-local" / "fixtures" / "kur_ve_kos.py",
                                               "oturum-inf5d"), shim_var)
        ekle("X11 proje-lokal koşucu (validators-local/fixtures/**.py, AD değil KONUM) → nudge VAR",
             _ifade(err), f"exit={rc} nudge={'VAR' if _ifade(err) else 'YOK'}")

        rc, _, err = _hook(sb, hook_adi, _edit(sb / ".tmp" / "deneme" / "run.py", "oturum-inf5e"), shim_var)
        ekle("X12 FP ÇAPASI: `.tmp/` altındaki run.py → nudge YOK (scratch, koşucu DEĞİL)",
             not _ifade(err), f"exit={rc} nudge={'VAR' if _ifade(err) else 'YOK'}")

        rc, _, err = _hook(sb, hook_adi, _edit(KOK / "tests" / "fixtures" / "x" / "agac" / "scripts" / "arac.py",
                                               "oturum-inf5f"), shim_var)
        ekle("X13 FP ÇAPASI: korpus içindeki SAHTE ağacın scripts/*.py'si → nudge YOK",
             not _ifade(err), f"exit={rc} nudge={'VAR' if _ifade(err) else 'YOK'}")

        # KOMŞU-DİZİN çapası: yol dizgesi str-prefix olarak core köküyle EŞLEŞİR ama
        # `is_relative_to` ile eşleşmez. Dizin YARATILMAZ (resolve() var olmayan yolu da çözer)
        # — worktree DIŞINA yazmadan komşu-FP'si ölçülür.
        rc, _, err = _hook(sb, hook_adi, _edit(Path(str(KOK) + "2") / "scripts" / "validators" / "x.py", "oturum-inf6"), shim_var)
        ekle("X7 FP ÇAPASI: KOMŞU dizin (…_wt_infra2) → nudge YOK (str-prefix tuzağı)",
             not _ifade(err), f"exit={rc} nudge={'VAR' if _ifade(err) else 'YOK'}")

        # X8: BAŞKA bir core checkout'u (kökünde CLAUDE.core.md) — canlı ölçümle bulundu:
        # lider ana oturumdan bir core WORKTREE'sini düzenlerse ② dalı tutmaz.
        sahte_core = sb / "baska_core"
        (sahte_core / "scripts" / "validators").mkdir(parents=True, exist_ok=True)
        (sahte_core / "CLAUDE.core.md").write_text("# core\n", encoding="utf-8")
        rc, _, err = _hook(sb, hook_adi, _edit(sahte_core / "scripts" / "validators" / "x.py", "oturum-inf7"), shim_var)
        ekle("X8 BAŞKA core checkout'u (CLAUDE.core.md işaretli) → nudge",
             _ifade(err), f"exit={rc} nudge={'VAR' if _ifade(err) else 'YOK'}")

        # X9 FP ÇAPASI: aynı şekle sahip ama core OLMAYAN ağaç (işaret dosyası YOK) → SESSİZ
        sahte_degil = sb / "core_degil"
        (sahte_degil / "scripts" / "validators").mkdir(parents=True, exist_ok=True)
        rc, _, err = _hook(sb, hook_adi, _edit(sahte_degil / "scripts" / "validators" / "x.py", "oturum-inf8"), shim_var)
        ekle("X9 FP ÇAPASI: scripts/validators şekli var ama CLAUDE.core.md YOK → nudge YOK",
             not _ifade(err), f"exit={rc} nudge={'VAR' if _ifade(err) else 'YOK'}")

        # ── ENJEKTE EDİLEN YOLLAR ÇÖZÜLÜYOR MU (C-HOOK-01 sınıfı) ──────────
        # "Ajan bu yolu Read edemez → 'dosya yok' sanır → ZORUNLU protokolü ATLAR."
        # Metin eşleşmesi YETMEZ: yolu sandbox proje kökünden GERÇEKTEN çözüyoruz.
        def _yollar_cozuluyor(err):
            yollar = sorted(set(re.findall(r"[\w/\-.]+\.md", err)))
            kirik = [y for y in yollar if not (sb / y).is_file()]
            return yollar, kirik

        rc, _, err = _hook(sb, hook_adi, _edit(KOK / "scripts" / "validators" / "check_z.py", "oturum-yol1"), shim_var)
        yollar, kirik = _yollar_cozuluyor(err)
        ekle("Y1 EXPRESS nudge'ındaki TÜM .md yolları proje kökünden çözülüyor",
             bool(yollar) and not kirik, f"yol={len(yollar)} kirik={kirik}")

        rc, _, err = _hook(sb, hook_adi, _edit(d / "FS-XX-998_temiz.md", "oturum-yol2"), shim_var)
        yollar, kirik = _yollar_cozuluyor(err)
        ekle("Y2 doc-fs OKU nudge'ındaki TÜM .md yolları proje kökünden çözülüyor",
             bool(yollar) and not kirik, f"yol={len(yollar)} kirik={kirik}")

        # ── Y3 (#12③, 2026-08-29): ÖĞRETİLEN KOMUT ile ARACIN YÜZEYİ AYNI MI? ──
        # C partı ters-yön kontrolünü ekledi ama OPT-IN bıraktı; nudge ESKİ komutu
        # öğretmeye devam ediyordu ⇒ kullanan herkes körlüğü olan biçimi çağırıyordu
        # ("çürütülmüş rehberlik aracın kendi metninde yaşar" sınıfı). İki ayrı iddia,
        # ikisi de ölçülür: (a) nudge bayrağı öğretiyor mu, (b) bayrak GERÇEKTEN var mı.
        # ⛔ Metin eşleşmesi TEK BAŞINA yetmez: bayrak yeniden adlandırılırsa nudge
        #    yeşil kalır ve ajana ÇALIŞMAYAN bir komut öğretilir.
        _dq = subprocess.run([sys.executable, str(DENKLIK), "--help"],
                             capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=60)
        _bayraklar = set(re.findall(r"--[a-z0-9][a-z0-9-]+", _dq.stdout or ""))
        _ogretilen = set(re.findall(r"--[a-z0-9][a-z0-9-]+",
                                    " ".join(s for s in err.splitlines()
                                             if "doc_equivalence_check.py" in s)))
        ekle("Y3 ⭐ nudge `--kapanmis-karar`ı ÖĞRETİYOR ve bayrak araçta GERÇEKTEN var",
             "--kapanmis-karar" in _ogretilen and "--kapanmis-karar" in _bayraklar
             and _ogretilen <= _bayraklar,
             f"ogretilen={sorted(_ogretilen)} arac-tanimaz={sorted(_ogretilen - _bayraklar)} "
             f"help-rc={_dq.returncode}")

        # ── KONTROL GRUBU: doc-fs dalı KOMŞU dalları bozmadı ───────────────
        rc, _, err = _hook(sb, hook_adi, _edit(sb / "ui" / "app" / "webapp" / "manifest.json", "oturum-6"), shim_var)
        ekle("R1 REGRESYON manifest.json → eski davranış (exit 2 + UI↔OData)",
             rc == 2 and "OData" in err, f"exit={rc}")

        rc, _, err = _hook(sb, hook_adi, _edit(sb / "scripts" / "sade.py", "oturum-6"), shim_var)
        ekle("R2 REGRESYON tetiksiz .py → exit 0 sessiz", rc == 0 and not err.strip(),
             f"exit={rc} stderr={len(err.strip())}b")

        rc, _, err = _hook(sb, hook_adi,
                           {"session_id": "oturum-6", "tool_name": "Edit",
                            "tool_input": {"file_path": str(sb / "standards" / "99-deneme.md"),
                                           "new_string": "Bu kural ZORUNLU olarak uygulanır."}}, shim_var)
        ekle("R3 REGRESYON standards/*.md + güç-keyword → ONBOARDING nudge sürüyor",
             rc == 2 and "ADR 0019" in err, f"exit={rc}")

        # ── ③ DENKLİK ARACI ────────────────────────────────────────────────
        dq = sb / "dq"
        dq.mkdir(exist_ok=True)
        (dq / "eski.md").write_text(DQ_ESKI, encoding="utf-8")
        (dq / "yeni_tam.md").write_text(DQ_YENI_TAM, encoding="utf-8")
        (dq / "yeni_kayipli.md").write_text(DQ_YENI_KAYIPLI, encoding="utf-8")
        (dq / "buyuk.md").write_text(DQ_ESKI_BUYUK, encoding="utf-8")
        (dq / "kucuk.md").write_text(DQ_YENI_KUCUK, encoding="utf-8")

        def _dq(*args):
            p = subprocess.run([sys.executable, str(DENKLIK), *args], cwd=str(dq),
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
            return p.returncode, (p.stdout or "") + (p.stderr or "")

        rc, out = _dq("--old", "eski.md", "--new", "yeni_kayipli.md")
        ekle("C1 veri kaybı olan çift → exit 1 + KAYIP VAR", rc == 1 and "KAYIP VAR" in out, f"exit={rc}")
        rc, out = _dq("--old", "eski.md", "--new", "yeni_tam.md")
        ekle("C2 kayıpsız çift → exit 0 + DENK", rc == 0 and "DENK" in out, f"exit={rc}")
        rc, out = _dq("--old", "yok.md", "--new", "yeni_tam.md")
        ekle("C3 okunamayan girdi → exit 2 ('KAYIP VAR' ile karışmaz)",
             rc == 2 and "ÖLÇÜLEMEDİ" in out, f"exit={rc}")
        rc, out = _dq("--old", "buyuk.md", "--new", "kucuk.md")
        ekle("C4 FP ÇAPASI: yalnız büyük/küçük harf değişimi → DENK (T3 harf standardı)",
             rc == 0 and "DENK" in out, f"exit={rc}")

        # ── #12: KAPANMIŞ-KARAR körlüğü (2026-08-18'in en pahalı sahte-yeşili) ──
        # Ölçülmüş vaka: `VBKD-IHREZ` FS v2.3'te ELENDİ; ama "elenmiştir" cümlesi
        # içinde geçtiği için token KORUNMUŞ sayıldı ⇒ "değer EKSİK 0" YEŞİL.
        # Aynı değer EK-A'da ÇÖZÜM olarak duruyordu (18 geçiş) ve gate görmedi.
        # İkinci vaka: tahsis kilidi `STACD='X'` (12 geçiş). İkisi de imza
        # paketine giden BLOCKER'dı ve bu körlükten geçtiler.
        kk = dq / "kk"
        kk.mkdir(exist_ok=True)
        (kk / "eski.md").write_text(
            "# FS v2.2\n\nIhracat referansi alani `VBKD-IHREZ` uzerinden tasinir ve"
            " siparise yazilir.\nTahsis kilidi icin `STACD` alani kullanilir ve degeri"
            " `X` olarak set edilir.\n", encoding="utf-8")
        # YENİ gövde cümleleri KORUR (gerçek yeniden-yazımda olduğu gibi) ve
        # sonuna "elenmistir" ekler ⇒ 1-2-3-4 ölçümlerinin DÖRDÜ DE yeşil olur.
        (kk / "yeni.md").write_text(
            "# FS v2.3\n\nIhracat referansi alani `VBKD-IHREZ` uzerinden tasinir ve"
            " siparise yazilir. Bu yaklasim v2.3 kapsaminda elenmistir.\n"
            "Tahsis kilidi icin `STACD` alani kullanilir ve degeri `X` olarak set"
            " edilir. Bu yaklasim v2.3'te elenmistir.\n", encoding="utf-8")
        (kk / "ek-a.md").write_text(
            "# EK-A Cozum tasarimi\n\nCozum: ihracat referansi `VBKD-IHREZ`"
            " alanindan okunur.\nTahsis kilidi `STACD` = `X` olarak yazilir"
            " (cozum adimi).\n", encoding="utf-8")

        def _dqk(*args):
            p = subprocess.run([sys.executable, str(DENKLIK), *args], cwd=str(kk),
                               capture_output=True, text=True,
                               encoding="utf-8", errors="replace")
            return p.returncode, (p.stdout or "") + (p.stderr or "")

        # C5: KÖRLÜĞÜN KENDİSİ — ters yön sorulmazsa araç YEŞİL der.
        # Bu senaryo bir kusuru değil, aracın SINIRINI çivller: yeşilin
        # "belge doğru" anlamına GELMEDİĞİ tam olarak burada görünür.
        rc, out = _dqk("--old", "eski.md", "--new", "yeni.md", "--new", "ek-a.md")
        ekle("C5 #12③ sınır: --kapanmis-karar YOKken elenmiş değer yaşıyor ama sonuç DENK",
             rc == 0 and "DENK" in out and "ters yön HİÇ ölçülmedi" in out,
             f"exit={rc} (yeşilin kapsamı çıktıda yazılı mı: "
             f"{'ters yön HİÇ ölçülmedi' in out})")

        # C6: ⭐ FIX — aynı çift + --kapanmis-karar ⇒ BLOCKER, geçişler listelenir
        rc, out = _dqk("--old", "eski.md", "--new", "yeni.md", "--new", "ek-a.md",
                       "--kapanmis-karar", "VBKD-IHREZ", "--kapanmis-karar", "STACD")
        ekle("C6 #12③ ters yön: kapanmış kararın değeri EK-A'da çözüm olarak yaşıyor → exit 1",
             rc == 1 and "KAPANMIŞ KARAR YAŞIYOR" in out and "ek-a.md" in out,
             f"exit={rc} ek-a geçişi listelendi={'ek-a.md' in out}")

        # C7: FP ÇAPASI — gerçekten elenmiş değer sahte BLOCKER üretmemeli
        rc, out = _dqk("--old", "eski.md", "--new", "yeni.md", "--new", "ek-a.md",
                       "--kapanmis-karar", "ZZZ_HIC_GECMEYEN")
        ekle("C7 #12③ FP ÇAPASI: gerçekten geçmeyen değer → DENK (sahte BLOCKER yok)",
             rc == 0 and "DENK" in out, f"exit={rc}")

        # C8: ①+② kapsam — EK-A verilmedi; araç SUSMAMALI (asıl vakanın kökü:
        # koşum --new = FS + EK-B ile yapıldı, EK-A HİÇ taranmadı ve bildirilmedi)
        rc, out = _dqk("--old", "eski.md", "--new", "yeni.md")
        ekle("C8 #12①②: kapsam satırı + taranmayan komşu .md görünür uyarı",
             "## 0. Kapsam — taranan: 2 dosya" in out and "TARANMAYAN" in out
             and "ek-a.md" in out,
             f"kapsam_satiri={'## 0. Kapsam' in out} uyari={'TARANMAYAN' in out}")

        gecen = sum(1 for _, ok, _ in sonuc if ok)
        for ad, ok, detay in sonuc:
            print(f"  [{'OK' if ok else 'FAIL'}] {ad} -> {detay}")
        print(f"\n{gecen}/{len(sonuc)} OK")
        return 0 if gecen == len(sonuc) else 1
    finally:
        for artik in (VALIDATOR.parent / "_mutant_check_fs.py",
                      HOOK.parent / "_mutant_post_validate.py"):
            try:
                artik.unlink()
            except Exception:
                pass
        for yol in (sb, Path(str(sb) + "2"), Path(str(sb) + "3"), Path(str(sb) + "4"),
                    Path(str(sb) + "5"), Path(str(sb) + "6"), Path(str(sb) + "8")):
            try:
                _bagi_kaldir(yol / "core")
                shutil.rmtree(yol, ignore_errors=True)
            except Exception:
                pass


if __name__ == "__main__":
    sys.exit(main())
