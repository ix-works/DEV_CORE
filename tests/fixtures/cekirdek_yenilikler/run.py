#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cekirdek_yenilikler — çekirdek ref'leri arası yenilik özeti + session_start gerilik satırı eki.

Araç (`scripts/cekirdek_yenilikler.py`) gerçek komutla ALT SÜREÇTE, `--repo` ile KUM'daki
sentetik bir depoya karşı koşulur; hook (`scripts/hooks/session_start.py`) mevcut
`session_start_origin_geriligi` fixture'ının kurulumuyla (core + .claude bağları, yerel çıplak
origin, ağ YOK) alt süreçte koşulur. Her şey `tempfile.mkdtemp()` altına yazılır.

VEKTÖRLER — araç
  Y1  ÖNCE→SONRA: 2 yeni girdi + var olan girdinin ikinci kopyası → "3 yenilik"; --ozet satırı
      BİREBİR beklenen metin (komut/skill/ajan dokuz kovası + biçim dışı sayısı)
  Y2  dosya ÖNCE'de yok → SONRA'nın tüm girdileri yeni; KAPSAM "once YOK"
  Y3  kod çiti (``` ve ~~~) içindeki `## tarih — …` girdi SAYILMAZ
  Y4  BOM + CRLF dosya aynı okunur (1 yeni girdi, başlıkta \\r yok)
  Y5  çoklu küme: aynı başlık ÖNCE'de 1, SONRA'da 2 → 1 yeni (Y1 içinde ölçülür, ayrı satır)
  Y6  sözleşme dışı tarihli biçimler (alıntı · liste · setext) girdi değil AMA biçim dışı listede
      adıyla; tarihsiz `## Notlar` da listede
  K1  komut: eklenen/değişen/silinen + unicode ad (/güncelle) + .md olmayan dosya "kurala uymayan"
  K2  skill: SKILL.md eklenen → yeni (references ile birlikte) · yalnız references değişen →
      değişen · SKILL.md silinen → silinen
  K3  ajan: eklenen/değişen/silinen
  K4  ORTAK ATA: ÖNCE yerelde önde bir commit (/yerel komutu) taşıyor → /yerel "silinen" DEĞİL
  K4b ortak atası olmayan geçmiş → iki nokta kipine düşer, rc 0, KAPSAM bunu yazar
  K5  yeniden adlandırma (git mv) → yeni + silinen (yeniden adlandırma algısı kapalı)
  O1  --json ayrıştırılır, alanlar --ozet ile tutarlı; metin kipinde KAPSAM + BAKILMAYAN satırı
  O2  ad tavanı: 8 yeni ajan → "a1 … a6 +2"
  R1  red (exit 2 + [RED]): çözülemeyen ref · `-` ile başlayan ref · bilinmeyen argüman ·
      --once yok · --ozet+--json · git deposu olmayan --repo
  T1  süre sınırı: `ozetle(..., sure=0)` → TimeoutError ilk git çağrısından ÖNCE (`_Saat.kalan`
      katmanı). ⚠ `sure=1e-6` KULLANILMAZ: Windows'ta `time.monotonic` çözünürlüğü ~15 ms olduğu
      için kalan süre pozitif kalır, istisnayı alt süreç zaman aşımı (ikinci katman) üretir ve
      `--mutasyon-sure-yok` KAÇAR (ölçüldü 2026-12-13)
  T2  `ozetle(..., sure=1.0)` fixture deposunda sınır içinde biter ve CLI ile aynı sonucu verir
VEKTÖRLER — hook (session_start)
  H1  core 1 commit geride → gerilik satırının HEMEN ALTINDA `  yenilikler (HEAD..origin/main):
      1 yenilik · yeni komut: /yeni`; rc 0 + geçerli JSON
  H2  geride değil → yenilikler satırı YOK
  H3  araç dosyası YOK → gerilik satırı aynen, yenilikler satırı yok, stderr notu, rc 0
  H4  araç import'ta SystemExit atar → H3 ile aynı (BaseException yakalanır), rc 0
  H5  3. BAĞLAM: `source: compact` girdisi → satır compact dalında da var
  H6  detached HEAD → gerilik satırı yok, özet de yok (mevcut D20b dalı bozulmadı)
MUTASYON (çapa tam 1 kez bulunmazsa exit 2 = KURULAMADI):
  --mutasyon-iki-nokta     diff üç nokta yerine iki nokta     → K4 · K4b düşer
  --mutasyon-cit-kor       kod çiti tanınmaz                  → Y1 Y3 Y4 Y5 Y6 O1b T2 düşer
  --mutasyon-kume-farki    çoklu küme yerine küme farkı        → Y1 · Y5 · O1b · T2 düşer
  --mutasyon-skill-tek     SKILL.md kuralı kalkar (hepsi değişen) → Y1 · K2 · T2 düşer
  --mutasyon-renames       --no-renames yerine -M              → Y1 · K1 · K2 · K5 · T2 düşer
  --mutasyon-sure-yok      süre sınırı uygulanmaz              → T1 düşer
  --mutasyon-gomulu-kor    alıntı/liste içi tarihli satır biçim dışına yazılmaz → Y1 · Y6 · T2 düşer
  --mutasyon-hook-ozet-yok hook özeti çağırmaz                 → H1 · H5 (+ H3 · H4: stderr notu da yok) düşer
  --mutasyon-hook-exception hook `except Exception` (SystemExit kaçar) → H4 düşer

Çıkış: 0 beklendiği gibi · 1 sapma · 2 KURULAMADI
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:
        pass

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
ARAC = REPO / "scripts" / "cekirdek_yenilikler.py"
HOOK = REPO / "scripts" / "hooks" / "session_start.py"
GERI_RE = re.compile(r"DEV_CORE origin'in (\d+) commit GERISINDE")

GECERLI_KIP = ("--mutasyon-iki-nokta", "--mutasyon-cit-kor", "--mutasyon-kume-farki",
               "--mutasyon-skill-tek", "--mutasyon-renames", "--mutasyon-sure-yok",
               "--mutasyon-gomulu-kor", "--mutasyon-hook-ozet-yok", "--mutasyon-hook-exception")
KIP: str | None = None
for _x in sys.argv[1:]:
    if _x in GECERLI_KIP and KIP is None:
        KIP = _x
    else:
        print(f"[DURDU] bilinmeyen/fazla arguman: {_x!r} — gecerli (tek): {list(GECERLI_KIP)}")
        sys.exit(2)

ARAC_MUT: dict[str, list[tuple[str, str]]] = {
    "--mutasyon-iki-nokta": [('f"{once}...{sonra}", "--"', 'once, sonra, "--"')],
    "--mutasyon-cit-kor": [("        m = CIT_RE.match(satir)\n", "        m = None\n")],
    "--mutasyon-kume-farki": [("        if kalan.get(x, 0):\n            kalan[x] -= 1\n",
                               "        if kalan.get(x, 0):\n            pass\n")],
    "--mutasyon-skill-tek": [('"yeni" if ic == "SKILL.md" and durum == "A" else',
                              '"degisen" if True else')],
    "--mutasyon-renames": [('"--no-renames", "--no-ext-diff"]', '"-M", "--no-ext-diff"]')],
    "--mutasyon-sure-yok": [('            raise TimeoutError("sure siniri asildi")\n',
                             "            return 60.0\n")],
    "--mutasyon-gomulu-kor": [("            g = GOMULU_RE.match(satir)\n", "            g = None\n")],
}
HOOK_MUT: dict[str, list[tuple[str, str]]] = {
    "--mutasyon-hook-ozet-yok": [("        ozet = _yenilik_ozeti()\n", "        ozet = None\n")],
    "--mutasyon-hook-exception": [
        ("    except BaseException as e:  # noqa: BLE001\n        try:\n"
         "            sys.stderr.write(f\"[session_start] yenilik",
         "    except Exception as e:  # noqa: BLE001\n        try:\n"
         "            sys.stderr.write(f\"[session_start] yenilik")],
}

SONUC: list[tuple[str, bool, str]] = []


def kontrol(ad: str, kosul: bool, detay: str = "") -> None:
    SONUC.append((ad, bool(kosul), detay))
    print(f"  [{'OK' if kosul else 'FAIL'}] {ad}" + (f"  -- {detay}" if not kosul and detay else ""))


def _dur(neden: str) -> None:
    print(f"[DURDU] KURULAMADI: {neden} (sayi raporlanmiyor — KURULAMADI != KACTI)")
    sys.exit(2)


def _uygula(metin: str, degisimler: list[tuple[str, str]]) -> str:
    for eski, yeni in degisimler:
        n = metin.count(eski)
        if n != 1:
            _dur(f"capa {n} kez bulundu (1 bekleniyordu): {eski[:70]!r}")
        metin = metin.replace(eski, yeni)
    return metin


def _yaz(p: Path, veri: str | bytes) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(veri if isinstance(veri, bytes) else veri.encode("utf-8"))


# ---------------------------------------------------------------- git
def _git(d: Path, *args: str, check: bool = True) -> str:
    r = subprocess.run(["git", "-C", str(d), *args], capture_output=True, timeout=60)
    if check and r.returncode != 0:
        _dur(f"git {' '.join(args)} (rc={r.returncode}): {r.stderr.decode('utf-8', 'replace').strip()[:200]}")
    return r.stdout.decode("utf-8", "replace").strip()


def _yapilandir(d: Path) -> None:
    # ⚠ e-posta BİÇİMLİ değer yazma — GENERICIZE guard'ı kimlik izi sayar.
    for k, v in (("user.email", "fixture"), ("user.name", "fixture"), ("core.autocrlf", "false"),
                 ("core.safecrlf", "false"), ("commit.gpgsign", "false")):
        _git(d, "config", k, v)


def _commit(d: Path, mesaj: str) -> str:
    _git(d, "add", "-A")
    _git(d, "commit", "-q", "--allow-empty", "-m", mesaj)
    return _git(d, "rev-parse", "HEAD")


def _sil_dosya(d: Path, *yollar: str) -> None:
    for y in yollar:
        (d / y).unlink()


# ---------------------------------------------------------------- KUM kopyaları
def arac_yolu(kum: Path) -> Path:
    if KIP in ARAC_MUT:
        p = kum / "arac_mut" / "cekirdek_yenilikler.py"
        _yaz(p, _uygula(ARAC.read_text(encoding="utf-8"), ARAC_MUT[KIP]))
        return p
    return ARAC


def hook_kopyasi(kum: Path, ad: str, arac: str | None) -> Path:
    """KUM'da `scripts/hooks/session_start.py` + `scripts/utils` + araç (arac=None → yok)."""
    kok = kum / ad / "scripts"
    shutil.copytree(REPO / "scripts" / "utils", kok / "utils",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    m = HOOK.read_text(encoding="utf-8")
    if KIP in HOOK_MUT:
        m = _uygula(m, HOOK_MUT[KIP])
    _yaz(kok / "hooks" / "session_start.py", m)
    if arac is not None:
        _yaz(kok / "cekirdek_yenilikler.py", arac)
    return kok / "hooks" / "session_start.py"


def kos(arac: Path, *args: str) -> tuple[int, str, str]:
    r = subprocess.run([sys.executable, str(arac), *args], capture_output=True, timeout=120)
    return (r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace"))


def yukle(arac: Path):
    spec = importlib.util.spec_from_file_location("_fx_cekirdek_yenilikler", arac)
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


# ---------------------------------------------------------------- araç deposu
Y_C0 = ("# Yenilikler\n\nBiçim: `## YYYY-MM-DD — başlık`\n\n"
        "## 2026-12-01 — Sıfırıncı girdi\nmetin\n")
Y_C1 = ("# Yenilikler\n\nBiçim: `## YYYY-MM-DD — başlık`\n\n"
        "## 2026-12-03 — İkinci girdi: çekirdek güncellemesi\nmetin\n\n"
        "## 2026-12-02 – Birinci girdi\nmetin\n\n"
        "## 2026-12-01 — Sıfırıncı girdi\nikinci kopya\n\n"
        "```md\n## 2026-01-01 — kod çitinde\n```\n\n"
        "~~~\n## 2026-01-02 — tilde çitinde\n~~~\n\n"
        "## Notlar\n\n"
        "> ## 2026-01-03 — alıntıda\n\n"
        "- ## 2026-01-04 — listede\n\n"
        "2026-01-05 — setext\n---\n\n"
        "## 2026-12-01 — Sıfırıncı girdi\nilk kopya\n")


def depo_kur(kum: Path) -> dict:
    r = kum / "depo"
    r.mkdir()
    _git(r, "init", "-q", "-b", "main")
    _yapilandir(r)
    c = {}
    _yaz(r / "README.md", "x\n")
    c["init"] = _commit(r, "init")
    _yaz(r / "YENILIKLER.md", Y_C0)
    for y in ("eski", "silinen", "tasinan"):
        _yaz(r / f"claude/commands/{y}.md", f"{y}\n")
    _yaz(r / "claude/commands/README.txt", "a\n")
    _yaz(r / "claude/skills/degisen/SKILL.md", "s\n")
    _yaz(r / "claude/skills/degisen/references/a.md", "a\n")
    _yaz(r / "claude/skills/silinen/SKILL.md", "s\n")
    _yaz(r / "claude/skills/silinen/x.md", "x\n")
    _yaz(r / "claude/agents/eski.md", "e\n")
    _yaz(r / "claude/agents/silinen.md", "s\n")
    c["c0"] = _commit(r, "c0")
    # c1
    _yaz(r / "YENILIKLER.md", Y_C1)
    _yaz(r / "claude/commands/yeni.md", "y\n")
    _yaz(r / "claude/commands/güncelle.md", "g\n")
    _yaz(r / "claude/commands/eski.md", "eski2\n")
    _yaz(r / "claude/commands/README.txt", "b\n")
    _sil_dosya(r, "claude/commands/silinen.md")
    _git(r, "mv", "claude/commands/tasinan.md", "claude/commands/tasindi.md")
    _yaz(r / "claude/skills/yeni/SKILL.md", "s\n")
    _yaz(r / "claude/skills/yeni/references/r.md", "r\n")
    _yaz(r / "claude/skills/degisen/references/a.md", "a2\n")
    _sil_dosya(r, "claude/skills/silinen/SKILL.md", "claude/skills/silinen/x.md")
    _yaz(r / "claude/agents/yeni.md", "y\n")
    _yaz(r / "claude/agents/eski.md", "e2\n")
    _sil_dosya(r, "claude/agents/silinen.md")
    c["c1"] = _commit(r, "c1")
    # c2: BOM + CRLF, aynı girdiler + 1 yeni
    metin = "﻿" + Y_C1.replace("# Yenilikler\n\n", "# Yenilikler\n\n## 2026-12-04 — CRLF girdisi\n\n", 1)
    _yaz(r / "YENILIKLER.md", metin.replace("\n", "\r\n").encode("utf-8"))
    c["c2"] = _commit(r, "c2")
    # c3: 8 yeni ajan
    for i in range(1, 9):
        _yaz(r / f"claude/agents/a{i}.md", "a\n")
    c["c3"] = _commit(r, "c3")
    # yerel: c1'den dal, önde olan commit /yerel ekler
    _git(r, "checkout", "-q", "-b", "yerel", c["c1"])
    _yaz(r / "claude/commands/yerel.md", "l\n")
    c["yerel"] = _commit(r, "yerel")
    # yetim: ortak atasız geçmiş
    _git(r, "checkout", "-q", "--orphan", "yetim")
    _git(r, "rm", "-q", "-rf", ".")
    _yaz(r / "claude/commands/yetim.md", "o\n")
    c["yetim"] = _commit(r, "yetim")
    _git(r, "checkout", "-q", "main")
    c["depo"] = r
    return c


BEKLENEN_OZET = ("3 yenilik · yeni komut: /güncelle /tasindi /yeni · değişen komut: /eski · "
                 "silinen komut: /silinen /tasinan · yeni skill: yeni · değişen skill: degisen · "
                 "silinen skill: silinen · yeni ajan: yeni · değişen ajan: eski · "
                 "silinen ajan: silinen · biçim dışı başlık: 4")


def bolum_arac(kum: Path, arac: Path) -> None:
    c = depo_kur(kum)
    r = str(c["depo"])

    rc, out, err = kos(arac, "--repo", r, "--once", c["c0"], "--sonra", c["c1"], "--json")
    try:
        js = json.loads(out)
    except Exception:
        js = None
    if js is None:
        kontrol("Y1 --json ayrıştırılır", False, f"rc={rc} err={err[-300:]!r}")
        return
    basl = [(y["tarih"], y["baslik"]) for y in js["yenilikler"]]
    rc2, ozet, err2 = kos(arac, "--repo", r, "--once", c["c0"], "--sonra", c["c1"], "--ozet")
    kontrol("Y1 c0→c1 --ozet BIREBIR beklenen satir (3 yenilik + 9 kova + bicim disi 4)",
            rc2 == 0 and ozet.strip() == BEKLENEN_OZET, f"rc={rc2}\n      ALINAN : {ozet.strip()!r}\n      BEKLENEN: {BEKLENEN_OZET!r} {err2[-200:]!r}")
    kontrol("Y5 coklu kume: '2026-12-01 — Sıfırıncı girdi' ONCE 1 / SONRA 2 → 1 yeni",
            basl.count(("2026-12-01", "Sıfırıncı girdi")) == 1 and len(basl) == 3, f"{basl}")
    kontrol("Y3 kod citi (``` + ~~~) icindeki tarihli ## girdi DEGIL",
            not any("çitinde" in b for _, b in basl)
            and not any("çitinde" in d for d in js["kapsam"]["bicim_disi_baslik"]), f"{basl}")
    disi = js["kapsam"]["bicim_disi_baslik"]
    kontrol("Y6 alinti/liste/setext tarihli satirlar girdi degil, bicim disi listede adiyla + 'Notlar'",
            not any(t.startswith("2026-01-0") for t, _ in basl)
            and any("alıntıda" in d for d in disi) and any("listede" in d for d in disi)
            and any("setext" in d for d in disi) and "Notlar" in disi and len(disi) == 4, f"{disi}")
    kontrol("K1 komut: yeni /güncelle /tasindi /yeni · degisen /eski · silinen /silinen /tasinan; "
            "README.txt kurala uymayan 1",
            js["komut"] == {"yeni": ["/güncelle", "/tasindi", "/yeni"], "degisen": ["/eski"],
                            "silinen": ["/silinen", "/tasinan"]}
            and js["kapsam"]["kurala_uymayan_yol"] == 1, f"{js['komut']} {js['kapsam']}")
    kontrol("K2 skill: SKILL.md+references eklenen → yeni · yalniz references → degisen · SKILL.md silinen → silinen",
            js["skill"] == {"yeni": ["yeni"], "degisen": ["degisen"], "silinen": ["silinen"]}, f"{js['skill']}")
    kontrol("K3 ajan: yeni/degisen/silinen",
            js["ajan"] == {"yeni": ["yeni"], "degisen": ["eski"], "silinen": ["silinen"]}, f"{js['ajan']}")
    kontrol("K5 yeniden adlandirma (git mv tasinan→tasindi) → yeni + silinen",
            "/tasindi" in js["komut"]["yeni"] and "/tasinan" in js["komut"]["silinen"], f"{js['komut']}")
    kontrol("O1 --json ↔ --ozet tutarli + once/sonra sha alanlari",
            str(len(basl)) + " yenilik" == ozet.strip().split(" · ")[0]
            and js["once_sha"] == c["c0"] and js["sonra_sha"] == c["c1"], f"{ozet!r}")
    rc, metin, _ = kos(arac, "--repo", r, "--once", c["c0"], "--sonra", c["c1"])
    kontrol("O1b metin kipi: ① ② bolumleri + KAPSAM + BAKILMAYAN satiri",
            rc == 0 and "① YENILIKLER.md: 3 yeni girdi" in metin and "KAPSAM:" in metin
            and "BAKILMAYAN:" in metin and "ortak-ata" in metin, metin[-400:])

    rc, out, _ = kos(arac, "--repo", r, "--once", c["init"], "--sonra", c["c0"], "--json")
    js2 = json.loads(out) if rc == 0 else {}
    kontrol("Y2 dosya ONCE'de yok → SONRA'nin girdileri yeni; kapsam once=YOK",
            rc == 0 and [y["baslik"] for y in js2.get("yenilikler", [])] == ["Sıfırıncı girdi"]
            and js2["kapsam"]["yenilikler_dosyasi"] == {"once": False, "sonra": True}, f"rc={rc} {js2.get('kapsam')}")

    rc, out, _ = kos(arac, "--repo", r, "--once", c["c1"], "--sonra", c["c2"], "--json")
    js4 = json.loads(out) if rc == 0 else {}
    y4 = js4.get("yenilikler", [])
    kontrol("Y4 BOM+CRLF: ayni girdiler okunur, 1 yeni ('CRLF girdisi'), \\r yok",
            rc == 0 and [y["baslik"] for y in y4] == ["CRLF girdisi"]
            and js4["kapsam"]["girdi_sayisi"] == {"once": 4, "sonra": 5}, f"rc={rc} {y4} {js4.get('kapsam')}")

    rc, out, _ = kos(arac, "--repo", r, "--once", c["yerel"], "--sonra", c["c2"], "--json")
    js5 = json.loads(out) if rc == 0 else {}
    kontrol("K4 ONCE yerelde onde (/yerel) → /yerel 'silinen' DEGIL, kip ortak-ata",
            rc == 0 and "/yerel" not in js5["komut"]["silinen"]
            and js5["kapsam"]["diff_kipi"] == "ortak-ata", f"rc={rc} {js5.get('komut')}")
    rc, out, err = kos(arac, "--repo", r, "--once", c["yetim"], "--sonra", c["c0"], "--json")
    js6 = json.loads(out) if rc == 0 else {}
    kontrol("K4b ortak atasiz → iki nokta kipine duser, rc 0, kapsam yazar",
            rc == 0 and js6["kapsam"]["diff_kipi"].startswith("iki-nokta")
            and "/yetim" in js6["komut"]["silinen"], f"rc={rc} {err[-200:]!r}")

    rc, ozet3, _ = kos(arac, "--repo", r, "--once", c["c2"], "--sonra", c["c3"], "--ozet")
    kontrol("O2 ad tavani: 8 yeni ajan → 'a1 a2 a3 a4 a5 a6 +2'",
            rc == 0 and "yeni ajan: a1 a2 a3 a4 a5 a6 +2" in ozet3, f"{ozet3!r}")

    nonrepo = kum / "depo_degil"
    nonrepo.mkdir()
    redler = [
        ("cozulemeyen ref", ("--repo", r, "--once", "yok-boyle-ref"), "cozulemedi"),
        ("- ile baslayan ref", ("--repo", r, "--once", "--output=x"), "gecersiz ref"),
        ("bilinmeyen arguman", ("--repo", r, "--once", c["c0"], "--sil"), "bilinmeyen arguman"),
        ("--once yok", ("--repo", r), "--once <ref> zorunlu"),
        ("--ozet+--json", ("--repo", r, "--once", c["c0"], "--ozet", "--json"), "birlikte"),
        ("git deposu olmayan --repo", ("--repo", str(nonrepo), "--once", "HEAD"), "git deposu degil"),
    ]
    bozuk = []
    for ad, args, metin in redler:
        rc, out, err = kos(arac, *args)
        if not (rc == 2 and "[RED]" in err and metin in err and not out.strip()):
            bozuk.append(f"{ad}: rc={rc} err={err.strip()[:120]!r}")
    kontrol(f"R1 {len(redler)} red vakasi: exit 2 + [RED] + aracin kendi mesaji, stdout bos",
            not bozuk, "; ".join(bozuk))

    mod = yukle(arac)
    try:
        mod.ozetle(c["depo"], c["c0"], c["c1"], sure=0)
        t1 = "TimeoutError atilmadi"
    except TimeoutError:
        t1 = ""
    except Exception as e:  # noqa: BLE001
        t1 = f"{type(e).__name__}: {e}"
    kontrol("T1 sure siniri 0 sn → TimeoutError (kalan-sure katmani)", t1 == "", t1)
    t0 = time.monotonic()
    try:
        s = mod.ozetle(c["depo"], c["c0"], c["c1"], sure=1.0)
        gecen = time.monotonic() - t0
        t2 = mod.ozet_satiri(s) == BEKLENEN_OZET and gecen < 1.0
        d2 = f"{gecen:.3f} sn"
    except Exception as e:  # noqa: BLE001
        t2, d2 = False, f"{type(e).__name__}: {e}"
    kontrol("T2 ozetle(sure=1.0) sinir icinde biter + CLI ile ayni ozet", t2, d2)
    print(f"      (T2 olcum: {d2})")


# ---------------------------------------------------------------- hook
def _bag(link: Path, hedef: Path) -> None:
    link.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        import _winapi  # type: ignore
        _winapi.CreateJunction(str(hedef), str(link))
    else:
        os.symlink(str(hedef), str(link), target_is_directory=True)


def sandbox(kum: Path, ad: str, core_hedef: Path) -> Path:
    p = kum / ad
    (p / ".claude").mkdir(parents=True)
    _bag(p / "core", core_hedef)
    for t in ("agents", "skills", "commands"):
        (kum / f"bos_{ad}_{t}").mkdir()
        _bag(p / ".claude" / t, kum / f"bos_{ad}_{t}")
    c = p / ".tmp" / ".core_fetch_cache.json"
    _yaz(c, json.dumps({"ts": time.time() + 86400}))  # taze: fetch YOK (ağ yok)
    return p


def hook_kos(hook: Path, p: Path, girdi: bytes = b"{}") -> tuple[int, str | None, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("IX_")}
    env["CLAUDE_PROJECT_DIR"] = str(p)
    r = subprocess.run([sys.executable, str(hook)], input=girdi, capture_output=True,
                       cwd=str(p), env=env, timeout=120)
    try:
        ctx = json.loads(r.stdout.decode("utf-8", "replace"))["hookSpecificOutput"]["additionalContext"]
    except Exception:
        ctx = None
    return r.returncode, ctx, r.stderr.decode("utf-8", "replace")


def _alt_satir(ctx: str | None) -> str | None:
    """Gerilik satırının HEMEN ALTINDAKİ satır (yoksa None)."""
    if not ctx:
        return None
    sat = ctx.split("\n")
    for i, s in enumerate(sat):
        if GERI_RE.search(s):
            return sat[i + 1] if i + 1 < len(sat) else ""
    return None


def bolum_hook(kum: Path) -> None:
    origin = kum / "origin.git"
    _git(kum, "init", "-q", "--bare", "-b", "main", str(origin))
    yazar = kum / "yazar"
    _git(kum, "clone", "-q", str(origin), str(yazar), check=False)
    _yapilandir(yazar)
    _git(yazar, "symbolic-ref", "HEAD", "refs/heads/main")
    _yaz(yazar / "YENILIKLER.md", "# Yenilikler\n\n## 2026-12-01 — eski\n")
    _commit(yazar, "c0")
    _git(yazar, "push", "-q", "origin", "HEAD:main")
    core = kum / "core_klon"
    _git(kum, "clone", "-q", "-b", "main", str(origin), str(core))
    _yaz(yazar / "YENILIKLER.md", "# Yenilikler\n\n## 2026-12-02 — yeni girdi\n\n## 2026-12-01 — eski\n")
    _yaz(yazar / "claude/commands/yeni.md", "y\n")
    _commit(yazar, "c1")
    _git(yazar, "push", "-q", "origin", "HEAD:main")
    _git(core, "fetch", "-q", "origin", "main")
    p = sandbox(kum, "proje", core)

    hook = hook_kopyasi(kum, "hook_tam", ARAC.read_text(encoding="utf-8")) if KIP in HOOK_MUT else HOOK
    beklenen = "  yenilikler (HEAD..origin/main): 1 yenilik · yeni komut: /yeni"
    rc, ctx, err = hook_kos(hook, p)
    kontrol("H1 1 commit geride → gerilik satirinin HEMEN ALTINDA yenilikler ozeti; rc 0 + JSON",
            rc == 0 and ctx is not None and _alt_satir(ctx) == beklenen,
            f"rc={rc} alt={_alt_satir(ctx)!r} err={err[-200:]!r}")

    rc, ctx, err = hook_kos(hook, p, b'{"source": "compact"}')
    kontrol("H5 3. BAGLAM source=compact → ozet compact dalinda da var",
            rc == 0 and _alt_satir(ctx) == beklenen, f"rc={rc} alt={_alt_satir(ctx)!r}")

    h3 = hook_kopyasi(kum, "hook_aracsiz", None)
    rc, ctx, err = hook_kos(h3, p)
    alt = _alt_satir(ctx)
    kontrol("H3 arac dosyasi YOK → gerilik satiri aynen, ozet yok, stderr notu, rc 0",
            rc == 0 and ctx is not None and GERI_RE.search(ctx) is not None
            and alt is not None and "yenilikler (" not in alt and "yenilik ozeti atlandi" in err,
            f"rc={rc} alt={alt!r} err={err[-200:]!r}")

    h4 = hook_kopyasi(kum, "hook_sysexit", "raise SystemExit(3)\n")
    rc, ctx, err = hook_kos(h4, p)
    alt = _alt_satir(ctx)
    kontrol("H4 arac SystemExit atar → acilis bozulmaz (rc 0, JSON, gerilik satiri), stderr notu",
            rc == 0 and ctx is not None and GERI_RE.search(ctx) is not None
            and "yenilikler (" not in (alt or "") and "SystemExit" in err,
            f"rc={rc} ctx_var={ctx is not None} err={err[-200:]!r}")

    _git(core, "-c", "advice.detachedHead=false", "checkout", "-q", "--detach", "HEAD")
    rc, ctx, err = hook_kos(hook, p)
    kontrol("H6 detached HEAD → gerilik satiri yok, ozet yok (D20b dali)",
            rc == 0 and ctx is not None and not GERI_RE.search(ctx) and "yenilikler (" not in ctx
            and "DETACHED" in ctx, f"rc={rc}")
    _git(core, "checkout", "-q", "main")

    _git(core, "merge", "-q", "--ff-only", "refs/remotes/origin/main")
    rc, ctx, err = hook_kos(hook, p)
    kontrol("H2 geride degil → gerilik + ozet satiri yok",
            rc == 0 and ctx is not None and not GERI_RE.search(ctx) and "yenilikler (" not in ctx,
            f"rc={rc}")


# ---------------------------------------------------------------- temizlik
def _sil(d: Path) -> None:
    for dp, dns, _ in os.walk(d):                     # önce BAĞLAR (hedefe girilmez)
        for dn in list(dns):
            q = Path(dp) / dn
            try:
                os.readlink(q)
            except (OSError, ValueError):
                continue
            try:
                os.rmdir(q)
            except OSError:
                try:
                    os.unlink(q)
                except OSError:
                    pass
            dns.remove(dn)

    def _ac(func, path, _exc):  # noqa: ANN001
        try:
            os.chmod(path, stat.S_IWRITE)
            func(path)
        except Exception:
            pass
    kw = {"onexc": _ac} if sys.version_info >= (3, 12) else {"onerror": _ac}
    try:
        shutil.rmtree(d, **kw)  # type: ignore[arg-type]
    except Exception:
        shutil.rmtree(d, ignore_errors=True)


def main() -> int:
    kum = Path(tempfile.mkdtemp(prefix="ix_cy_"))
    try:
        arac = arac_yolu(kum)
        print("ARAC")
        bolum_arac(kum, arac)
        print("HOOK")
        bolum_hook(kum)
    finally:
        _sil(kum)
    ok = sum(1 for _, k, _ in SONUC if k)
    etiket = f" [{KIP}]" if KIP else ""
    print(f"\ncekirdek_yenilikler{etiket}: {ok}/{len(SONUC)} PASS")
    return 0 if ok == len(SONUC) else 1


if __name__ == "__main__":
    sys.exit(main())
