#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ix_doctor_pyright_lsp — pyright-lsp eklentisi açıkken dil sunucusu programı var mı (DEV_CORE #462, reçete B116).

KUSUR (bir tüketici makinede ölçüldü, 2026-11): `setup_plugins` `pyright-lsp` eklentisini GEREKLİ diye
kurdu; `pyright-langserver` programını hiçbir adım kurmadı. `team_setup TAMAM` + ix_doctor FAIL 0 iken
Claude Code açılışta "program pyright-langserver wasn't found" dedi.

⛔ TASARIM ÇİVİLERİ: (a) 1d2 FAIL ÜRETMEZ (ölçüm, gate değil — ADR 0019) (b) okunamayan ayar
ÖLÇÜLEMEDİ'dir, sahte SKIP değil (c) proje `.claude/settings.json` değeri kullanıcınınkini ezer
(d) sürüm dizesi TEK: ix_doctor `PYRIGHT_PIN` == team_setup `npm_clis` == howto §5d.

VEKTÖRLER
  D1 açık + program yok → WARN + `npm install -g pyright@<pin>` ipucu
  D2 açık + program var → PASS (+ kapsam notu)
  D3 kapalı (false) → SKIP · D4 enabledPlugins'te yok → SKIP · D5 ayar dosyası yok → SKIP
  D6 bozuk JSON → WARN ÖLÇÜLEMEDİ (SKIP DEĞİL)
  D7 proje false + kullanıcı true → SKIP (proje ezer) · D8 proje anahtarsız + kullanıcı true → WARN
  Z  hiçbir vektörde FAIL etiketi yok
  W1 KABLOLAMA (AST): `katman1` `_pyright_lsp_kontrol()`u çağırır
  T1 team_setup `npm_clis` listesinde (`pyright-langserver`, `pyright@<pin>`) girdisi VAR
  T2 pin TEK KAYNAK: ix_doctor `PYRIGHT_PIN` == team_setup girdisi == howto-cekirdek-guncelleme §5d sürümü
  C3 GERÇEK platform (3. bağlam): gerçek `shutil.which` ile D1 düzeneği → PASS ya da WARN, asla FAIL/çökme
  N1 ⭐ npm_clis: npm başlatma hatası (FileNotFoundError = Windows'ta çıplak `npm`) → istisna YOK, WARN
     (PR #465 bug kapısı F1: team_setup bu dalda `main()`'e kadar düşüyordu)
  N2 ⭐ npm_clis: kurulum argv[0] = `shutil.which("npm")` TAM YOLU (çıplak "npm" DEĞİL)
  N3 npm PATH'te yok → "npm YOK" WARN, subprocess HİÇ çağrılmaz
  N4 GERÇEK platform (yalnız Windows + PATH'te npm.CMD): çıplak `["npm","--version"]` FileNotFoundError
     verir (sınıfın kanıtı; komut başlamadığı için yan etkisi yok) — başka platformda atlanır

MUTASYON (bugünkü kaynaktan; çapa tam 1 kez bulunmazsa exit 2):
  --mutasyon-kablosuz    katman1 1d2'yi çağırmaz                 → W1 düşer
  --mutasyon-sessiz      program yokken PASS döner                → D1 · D8 düşer
  --mutasyon-olculemedi  okunamayan ayar SKIP sayılır              → D6 düşer
  --mutasyon-sira        kullanıcı ayarı projeninkinden önce okunur → D7 düşer (D8'de ikisi aynı sonucu verir)
  --mutasyon-fail        program yokken FAIL döner                → D1 · D8 · Z düşer
  --mutasyon-npm-ciplak  team_setup kurulumu çıplak "npm" ile çağırır → N2 düşer
  --mutasyon-npm-yakalama team_setup başlatma hatasını yakalamaz   → N1 düşer
Çıkış: 0 beklendiği gibi · 1 sapma · 2 KURULAMADI
"""
from __future__ import annotations

import ast
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:
        pass

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DOCTOR = REPO / "scripts" / "ix_doctor.py"
TEAM = REPO / "scripts" / "team_setup.py"
HOWTO = REPO / "playbook" / "howto-cekirdek-guncelleme.md"

GECERLI_KIP = ("--mutasyon-kablosuz", "--mutasyon-sessiz", "--mutasyon-olculemedi",
               "--mutasyon-sira", "--mutasyon-fail", "--mutasyon-npm-ciplak", "--mutasyon-npm-yakalama")
KIP: set[str] = set()
for x in sys.argv[1:]:
    if x in GECERLI_KIP:
        KIP.add(x)
    else:
        print(f"[DURDU] bilinmeyen arguman: {x!r} — gecerli: {list(GECERLI_KIP)}")
        sys.exit(2)

SONUC: list[tuple[str, bool, str]] = []


def kontrol(ad: str, kosul: bool, detay: str = "") -> None:
    SONUC.append((ad, bool(kosul), detay))
    print(f"  [{'OK' if kosul else 'FAIL'}] {ad}" + (f"  -- {detay[:300]}" if not kosul and detay else ""))


def _degistir(metin: str, eski: str, yeni: str, ad: str) -> str:
    n = metin.count(eski)
    if n != 1:
        print(f"[DURDU] KURULAMADI: {ad} capasi {n} kez bulundu (1 bekleniyordu): {eski[:70]!r}")
        sys.exit(2)
    return metin.replace(eski, yeni)


def _kaynak() -> str:
    m = DOCTOR.read_text(encoding="utf-8")
    if "--mutasyon-kablosuz" in KIP:
        m = _degistir(m, "    r += _pyright_lsp_kontrol()\n", "", "kablosuz")
    if "--mutasyon-sessiz" in KIP:
        m = _degistir(m, "    return [(WARN, f\"pyright-lsp eklentisi AÇIK (",
                      "    return [(PASS, f\"pyright-lsp eklentisi AÇIK (", "sessiz")
    if "--mutasyon-fail" in KIP:
        m = _degistir(m, "    return [(WARN, f\"pyright-lsp eklentisi AÇIK (",
                      "    return [(FAIL, f\"pyright-lsp eklentisi AÇIK (", "fail")
    if "--mutasyon-olculemedi" in KIP:
        m = _degistir(m, "            return [(WARN, f\"pyright-lsp eklenti durumu ÖLÇÜLEMEDİ",
                      "            return [(SKIP, f\"pyright-lsp eklenti durumu ÖLÇÜLEMEDİ", "olculemedi")
    if "--mutasyon-sira" in KIP:
        m = _degistir(m, "    for ayar in (proje_ayar, kullanici_ayar):",
                      "    for ayar in (kullanici_ayar, proje_ayar):", "sira")
    return m


def _ts_kaynak() -> str:
    m = TEAM.read_text(encoding="utf-8")
    if "--mutasyon-npm-ciplak" in KIP:
        m = _degistir(m, '            r = subprocess.run([npm, "install", "-g", pkg],',
                      '            r = subprocess.run(["npm", "install", "-g", pkg],', "npm-ciplak")
    if "--mutasyon-npm-yakalama" in KIP:
        m = _degistir(m, "        except (OSError, subprocess.SubprocessError, ValueError) as e:",
                      "        except ZeroDivisionError as e:", "npm-yakalama")
    return m


class _SahteShutil:
    def __init__(self, harita):
        self.harita = harita

    def which(self, ad):
        return self.harita.get(ad)


class _SahteSubprocess:
    SubprocessError = __import__("subprocess").SubprocessError

    def __init__(self, hata=None):
        self.cagrilar, self.hata = [], hata

    def run(self, argv, *a, **k):
        self.cagrilar.append(list(argv))
        if self.hata is not None:
            raise self.hata
        return type("R", (), {"returncode": 0, "stderr": "", "stdout": ""})()


def _npm_kos(sh, sp):
    """team_setup.npm_clis'i sahte which/subprocess ile koşar → (istisna, say satırları, çağrılar)."""
    g = {"__name__": "team_setup_npm", "__file__": str(TEAM), "__builtins__": __builtins__}
    sys.path.insert(0, str(TEAM.parent))
    try:
        exec(compile(_ts_kaynak(), str(TEAM), "exec"), g)
    finally:
        sys.path.remove(str(TEAM.parent))
    satir = []
    g["say"] = lambda lv, msg: satir.append((lv, msg))
    g["shutil"], g["subprocess"] = sh, sp
    try:
        g["npm_clis"]()
        return None, satir, sp.cagrilar
    except BaseException as e:  # noqa: BLE001 — istisna ÖLÇÜLÜR
        return e, satir, sp.cagrilar


def _yukle(proje: Path) -> dict:
    os.environ["CLAUDE_PROJECT_DIR"] = str(proje)
    g = {"__name__": "ix_doctor_pyright", "__file__": str(DOCTOR), "__builtins__": __builtins__}
    exec(compile(_kaynak(), str(DOCTOR), "exec"), g)
    return g


def _ayar(p: Path, icerik) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(icerik if isinstance(icerik, str) else json.dumps(icerik), encoding="utf-8")
    return p


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="ix_pyright_"))
    try:
        (tmp / "proje").mkdir()
        g = _yukle(tmp / "proje")
        f = g.get("_pyright_lsp_kontrol")
        pin = g.get("PYRIGHT_PIN")
        if f is None or not pin:
            kontrol("K0 _pyright_lsp_kontrol + PYRIGHT_PIN var", False, "yok (eski kod)")
            return 1
        yok = lambda ad: None                                  # noqa: E731
        var = lambda ad: f"/sahte/bin/{ad}"                    # noqa: E731
        acik = {"enabledPlugins": {"pyright-lsp@claude-plugins-official": True}}
        kapali = {"enabledPlugins": {"pyright-lsp@claude-plugins-official": False}}
        anahtarsiz = {"enabledPlugins": {"baska@x": True}}
        bos_proje = tmp / "yok" / "settings.json"
        tum = []

        def kos(ad, kul, proj, which):
            r = f(kullanici_ayar=kul, proje_ayar=proj, which=which)
            tum.extend(r)
            return r

        r = kos("D1", _ayar(tmp / "u1" / "settings.json", acik), bos_proje, yok)
        kontrol("D1 ⭐ acik + program yok -> WARN + npm install -g <pin> ipucu",
                [t for t, _ in r] == ["WARN"] and f"npm install -g {pin}" in r[0][1], str(r))
        r = kos("D2", _ayar(tmp / "u2" / "settings.json", acik), bos_proje, var)
        kontrol("D2 KONTROL acik + program var -> PASS (+ kapsam notu)",
                [t for t, _ in r] == ["PASS"] and "kapsam" in r[0][1], str(r))
        r = kos("D3", _ayar(tmp / "u3" / "settings.json", kapali), bos_proje, yok)
        kontrol("D3 kapali -> SKIP", [t for t, _ in r] == ["SKIP"], str(r))
        r = kos("D4", _ayar(tmp / "u4" / "settings.json", anahtarsiz), bos_proje, yok)
        kontrol("D4 enabledPlugins'te yok -> SKIP", [t for t, _ in r] == ["SKIP"], str(r))
        r = kos("D5", tmp / "u5" / "settings.json", bos_proje, yok)
        kontrol("D5 ayar dosyasi yok -> SKIP", [t for t, _ in r] == ["SKIP"], str(r))
        r = kos("D6", _ayar(tmp / "u6" / "settings.json", "{bozuk json"), bos_proje, yok)
        kontrol("D6 ⭐ bozuk JSON -> WARN OLCULEMEDI (sahte SKIP degil)",
                [t for t, _ in r] == ["WARN"] and "ÖLÇÜLEMEDİ" in r[0][1], str(r))
        r = kos("D7", _ayar(tmp / "u7" / "settings.json", acik),
                _ayar(tmp / "p7" / "settings.json", kapali), yok)
        kontrol("D7 ⭐ proje false + kullanici true -> SKIP (proje ezer)",
                [t for t, _ in r] == ["SKIP"], str(r))
        r = kos("D8", _ayar(tmp / "u8" / "settings.json", acik),
                _ayar(tmp / "p8" / "settings.json", anahtarsiz), yok)
        kontrol("D8 proje anahtarsiz + kullanici true -> kullaniciya duser -> WARN",
                [t for t, _ in r] == ["WARN"], str(r))
        kontrol("Z hicbir vektorde FAIL etiketi yok", all(t != "FAIL" for t, _ in tum),
                str([t for t, _ in tum]))

        # W1 kablolama (AST: katman1 govdesinde _pyright_lsp_kontrol cagrisi)
        agac = ast.parse(_kaynak())
        k1 = next((n for n in agac.body if isinstance(n, ast.FunctionDef) and n.name == "katman1"), None)
        cagri = k1 is not None and any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                                       and n.func.id == "_pyright_lsp_kontrol" for n in ast.walk(k1))
        kontrol("W1 KABLOLAMA: katman1 _pyright_lsp_kontrol()'u cagirir", cagri)

        # T1/T2 tek kaynak
        team = TEAM.read_text(encoding="utf-8")
        t1 = re.search(r'\(\s*"pyright-langserver"\s*,\s*"(pyright@[0-9.]+)"', team)
        kontrol("T1 team_setup npm_clis: (pyright-langserver, pyright@<pin>) girdisi var", bool(t1))
        howto = HOWTO.read_text(encoding="utf-8")
        h = re.search(r"^\| `pyright` \(`pyright-langserver`\) \| \*\*([0-9.]+)\*\*", howto, re.M)
        kontrol("T2 ⭐ pin TEK: ix_doctor PYRIGHT_PIN == team_setup == howto §5d",
                bool(t1 and h) and t1.group(1) == pin and h.group(1) == pin.split("@", 1)[1],
                f"doctor={pin} team={t1 and t1.group(1)} howto={h and h.group(1)}")

        # N1-N4 team_setup.npm_clis (PR #465 F1) — gercek `npm install -g` KOSULMAZ
        tam = str(tmp / "nodejs" / "npm.CMD")
        sp = _SahteSubprocess(hata=FileNotFoundError(2, "Sistem belirtilen dosyayi bulamiyor"))
        e, sat, cag = _npm_kos(_SahteShutil({"npm": tam}), sp)
        kontrol("N1 ⭐ npm baslatma hatasi (FileNotFoundError) -> istisna YOK, eksik her arac icin WARN",
                e is None and len(cag) >= 1 and sum(1 for lv, _ in sat if "WARN" in str(lv).upper()) == len(cag),
                f"e={e!r} sat={sat[-2:]} cag={len(cag)}")
        sp = _SahteSubprocess()
        e, sat, cag = _npm_kos(_SahteShutil({"npm": tam}), sp)
        kontrol("N2 ⭐ kurulum argv[0] = shutil.which('npm') TAM YOLU (ciplak 'npm' degil)",
                e is None and len(cag) >= 1 and all(c[0] == tam and c[1:3] == ["install", "-g"] for c in cag)
                and any(c[3].startswith("pyright@") for c in cag), f"e={e!r} cag={cag[:2]}")
        sp = _SahteSubprocess()
        e, sat, cag = _npm_kos(_SahteShutil({}), sp)
        kontrol("N3 npm PATH'te yok -> 'npm YOK' WARN, subprocess HIC cagrilmaz",
                e is None and cag == [] and any("npm YOK" in m for _, m in sat), f"e={e!r} sat={sat}")
        gercek_npm = shutil.which("npm")
        if os.name == "nt" and gercek_npm and gercek_npm.lower().endswith(".cmd"):
            import subprocess as _sp
            try:
                _sp.run(["npm", "--version"], capture_output=True, timeout=30)
                ciplak = "basladi"
            except FileNotFoundError:
                ciplak = "FileNotFoundError"
            kontrol("N4 GERCEK Windows: ciplak ['npm','--version'] FileNotFoundError (sinifin kaniti)",
                    ciplak == "FileNotFoundError", ciplak)
        else:
            print("  [BILGI] N4 atlandi: Windows + npm.CMD yok")

        # C3 gercek platform: gercek which
        r = f(kullanici_ayar=_ayar(tmp / "c3" / "settings.json", acik), proje_ayar=bos_proje)
        kontrol("C3 GERCEK shutil.which: acik eklenti -> PASS ya da WARN, FAIL/cokme yok",
                len(r) == 1 and r[0][0] in ("PASS", "WARN"), str(r))
        print(f"  [BILGI] bu makine: {r[0][0]} {r[0][1][:90]}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    ok = sum(1 for _, k, _ in SONUC if k)
    etiket = f" [{' '.join(sorted(KIP))}]" if KIP else ""
    print(f"\nix_doctor_pyright_lsp{etiket}: {ok}/{len(SONUC)} PASS")
    return 0 if ok == len(SONUC) else 1


if __name__ == "__main__":
    sys.exit(main())
