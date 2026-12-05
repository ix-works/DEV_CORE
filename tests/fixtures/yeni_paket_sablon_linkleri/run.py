#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""yeni_paket_sablon_linkleri — `bootstrap_package` çıktısındaki göreli Markdown linkleri ÇÖZÜLÜR mü.

KUSUR (şablon kabul testi K7, 2026-12-05): `templates/new-package/*.tmpl` göreli linkleri bir seviye kısaydı.
Bootstrap dosyaları `<proje>/<source_root>/<MODÜL>/<PAKET>/` altına yazar (`bootstrap_package.py` `pkg_dir =
erp_root / args.module / pkg_klasor`, `target = pkg_dir / rel`) ⇒ proje kökü `../../../`'tür; `../../` kaynak
köküne (`SOURCE_CODES/`) çıkar. Ayrıca çekirdek dokümanları (standards, çekirdek ADR'leri) projede `core/`
altındadır — `../../../standards/` projede YOKTUR. Ölçülen etki: bir tüketici projenin paket kopyalarında
71 kırık link (package-registry 29 · 01-naming 15 · 04-fs-ts 14 · ADR 0013 13), elle düzeltilmiş tek kopya
bugünkü biçimle aynı.

NEYİ ÖLÇER (GERÇEK giriş noktası: `python scripts/bootstrap_package.py …` alt süreç, kum projede):
  L1  SD / SOURCE_CODES / ZSD001_CLC: üretilen HER .md'deki her göreli link (http/mailto/#çapa hariç) proje
      içinde VAR olan bir dosyaya çözülür; `<proje>/core/…` hedefi çekirdek köküne eşlenir (projede `core/`
      junction'dır). Paket DIŞINA çıkan link sayısı ≥ 5 (kapsam: package-registry ×2, 01-naming, 04-fs-ts,
      ADR 0013) — sıfır kapsam PASS sayılmaz.
  L2  ÜÇÜNCÜ BAĞLAM: başka kaynak kökü adı (`ERP`), başka modül (`MM`), Y önekli paket (`YSD001_CLC`) — aynı ölçüt.
  L3  `governance/package-registry.md` PROJE hedefidir (çekirdekte o dosya yok — hedefin proje/çekirdek ayrımı).
KAPSAM BEYANI: yalnız `templates/new-package/**` çıktısındaki `](…)` biçimli Markdown linkleri. Backtick içindeki
düz yol metni (ör. `core/standards/...`) link değildir, ölçülmez. Kaynak kökü TEK segmentli varsayılır
(`source_root: SOURCE_CODES`); iç içe kök (`a/b`) ÖLÇÜLMEDİ — linkler o durumda bir seviye kısa kalır.

MUTASYON (yalnız kumdaki şablon KOPYASI bozulur; İLAN edilen küme düşmeli, başkası DÜŞMEMELİ):
  --mutasyon-bir-seviye-kisa  linkler düzeltme öncesi biçime döner (`../../…`, ref_docs `../../../governance`) → L1 + L2 + L3
                              (registry `SOURCE_CODES/governance/`'a çözülür — L3 de düşer)
  --mutasyon-core-oneksiz     `../../../core/standards/` → `../../../standards/` (derinlik doğru, hedef yanlış) → L1 + L2
  --mutasyon-registry-core    package-registry linki `../../../core/governance/` (proje dosyası çekirdekte aranır) → L1 + L2 + L3
Çıkış: 0 taban yeşil · 1 mutasyon İLAN edilen kümeyle düştü · 2 SAPMA · 3 KURULAMADI.
Yazma yalnız tempfile.mkdtemp altına; alt süreç CLAUDE_PROJECT_DIR + cwd = kum proje (varsayılan kaynak kökü de kuma çözülür).
Koşum: python tests/fixtures/yeni_paket_sablon_linkleri/run.py [--mutasyon-...]
"""
from __future__ import annotations

import atexit
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:
        pass

ILAN = {
    "--mutasyon-bir-seviye-kisa": {"L1", "L2", "L3"},
    "--mutasyon-core-oneksiz": {"L1", "L2"},
    "--mutasyon-registry-core": {"L1", "L2", "L3"},
}
for _a in sys.argv[1:]:
    if _a not in ILAN:
        print(f"[DURDU] bilinmeyen kip: {_a!r} — gecerli: {sorted(ILAN)}")
        sys.exit(3)
KIP = set(sys.argv[1:])

CORE = Path(__file__).resolve().parents[3]
BOOT = CORE / "scripts" / "bootstrap_package.py"
TPL = CORE / "templates" / "new-package"
SONUC: list[tuple[str, bool, str]] = []


def kontrol(ad: str, kosul: bool, detay: str = "") -> None:
    SONUC.append((ad, bool(kosul), detay))


def dur(neden: str) -> None:
    print(f"[DURDU] KURULAMADI: {neden}")
    sys.exit(3)


def _sil(d: Path) -> None:
    """Şablon kopyası salt-okur öznitelik taşıyabilir (bootstrap_modul_klasoru._sil ile aynı desen)."""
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


for _g in (BOOT, TPL / "README.md.tmpl"):
    if not _g.is_file():
        dur(f"gerekli dosya yok: {_g}")

KOK = Path(tempfile.mkdtemp(prefix="yeni_paket_link_"))
atexit.register(_sil, KOK)

# ── şablon kopyası + mutasyonlar (yalnız kopya) ─────────────────────────────────────────────
TK = KOK / "tpl"
shutil.copytree(TPL, TK)
for _p in TK.rglob("*"):
    if _p.is_file():
        os.chmod(_p, stat.S_IWRITE | stat.S_IREAD)


def mutasyon(degisim: list[tuple[str, str]], ad: str) -> None:
    toplam = 0
    for p in TK.rglob("*.tmpl"):
        s = p.read_bytes().decode("utf-8")
        y = s
        for eski, yeni in degisim:
            toplam += y.count(eski)
            y = y.replace(eski, yeni)
        if y != s:
            p.write_bytes(y.encode("utf-8"))
    if toplam == 0:
        dur(f"{ad}: çapa şablonda 0 kez")


if "--mutasyon-bir-seviye-kisa" in KIP:
    mutasyon([("../../../../core/governance/", "../../../governance/"),
              ("../../../core/standards/", "../../standards/"),
              ("../../../governance/package-registry.md", "../../governance/package-registry.md")], "bir-seviye-kisa")
if "--mutasyon-core-oneksiz" in KIP:
    mutasyon([("../../../core/standards/", "../../../standards/")], "core-oneksiz")
if "--mutasyon-registry-core" in KIP:
    mutasyon([("../../../governance/package-registry.md", "../../../core/governance/package-registry.md")],
             "registry-core")

LINK = re.compile(r"\]\(([^)\s]+)\)")


def bagla(ad: str, kaynak_adi: str, modul: str, paket: str):
    """Kum projede gerçek bootstrap'ı koşar; (rc, çıktı, paket_dizini, proje) döner."""
    proje = KOK / ad / "proje"
    (proje / kaynak_adi).mkdir(parents=True)
    (proje / "governance").mkdir()
    (proje / "governance" / "package-registry.md").write_text("# Paket kaydı (kum)\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith("IX_")}
    env["CLAUDE_PROJECT_DIR"] = str(proje)
    env["PYTHONIOENCODING"] = "utf-8"
    r = subprocess.run([sys.executable, str(BOOT), paket, "--title", "Fixture", "--module", modul,
                        "--templates-root", str(TK), "--source-root", str(proje / kaynak_adi)],
                       cwd=str(proje), env=env, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=120)
    return r.returncode, (r.stdout or "") + (r.stderr or ""), proje / kaynak_adi / modul / paket, proje


def coz(proje: Path, dosya: Path, href: str):
    """Göreli linki çöz: (var_mi, hedef, proje_disi_mi). `<proje>/core/…` → çekirdek kökü."""
    yol = href.split("#", 1)[0]
    hedef = Path(os.path.normpath(str(dosya.parent / yol)))
    try:
        rel = hedef.relative_to(proje)
    except ValueError:
        return False, hedef, True
    if rel.parts and rel.parts[0] == "core":
        hedef = CORE.joinpath(*rel.parts[1:])
    return hedef.is_file(), hedef, False


def linkleri_olc(etiket: str, kaynak_adi: str, modul: str, paket: str) -> list[str]:
    rc, out, pdir, proje = bagla(etiket.lower(), kaynak_adi, modul, paket)
    if rc != 0 or not pdir.is_dir():
        dur(f"{etiket}: bootstrap rc={rc} paket={pdir.is_dir()} · {out.strip()[-200:]!r}")
    kirik, dis, toplam, registry = [], 0, 0, []
    for md in sorted(pdir.rglob("*.md")):
        for href in LINK.findall(md.read_text(encoding="utf-8")):
            if re.match(r"^(?:[a-z]+:|#)", href):
                continue
            toplam += 1
            var, hedef, kacti = coz(proje, md, href)
            if not hedef.is_relative_to(pdir):
                dis += 1
            if "package-registry.md" in href:
                registry.append(hedef)
            if not var:
                kirik.append(f"{md.relative_to(pdir).as_posix()}: {href}" + (" (proje dışı)" if kacti else ""))
    kontrol(f"{etiket} {kaynak_adi}/{modul}/{paket}: {toplam} göreli link çözülür ({dis} paket dışı ≥ 5)",
            not kirik and dis >= 5, f"kırık={kirik[:4]} dış={dis}")
    return [str(h) for h in registry] + [str(proje)]


_r1 = linkleri_olc("L1", "SOURCE_CODES", "SD", "ZSD001_CLC")
linkleri_olc("L2", "ERP", "MM", "YSD001_CLC")
_proje1 = Path(_r1[-1])
_reg = [Path(h) for h in _r1[:-1]]
kontrol(f"L3 package-registry linki ({len(_reg)}) PROJE dosyasına çözülür (çekirdekte değil)",
        len(_reg) >= 2 and all(h == _proje1 / "governance" / "package-registry.md" for h in _reg),
        f"hedefler={[str(h) for h in _reg]}")

for ad, ok, detay in SONUC:
    print(f"  [{'PASS' if ok else 'FAIL'}] {ad}" + ("" if ok else f"\n         → {detay}"))
dusen = {ad.split()[0] for ad, ok, _d in SONUC if not ok}
gecen = sum(1 for _a, ok, _d in SONUC if ok)
print(f"\nyeni_paket_sablon_linkleri: {gecen}/{len(SONUC)} PASS" + (f" · kip {sorted(KIP)}" if KIP else ""))
if not KIP:
    sys.exit(0 if not dusen else 1)
beklenen = set().union(*(ILAN[k] for k in KIP))
if dusen == beklenen:
    print(f"[DUSTU] ilan edilen küme düştü: {sorted(beklenen)}")
    sys.exit(1)
print(f"[SAPMA] düşen {sorted(dusen)} ≠ ilan edilen {sorted(beklenen)}")
sys.exit(2)
