#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""inspector_a3_proje_disi — A3 tembel-kural teşhisi proje DIŞI yolu ayırır + dosya adı FP'si (DEV_CORE #451, reçete B117).

KUSUR (bir tüketici projede ölçüldü, 2026-11): oturum `.wt/` altındaki (proje kökü DIŞI) bir `.abap`
dosyasını okudu; `paths:` kuralı yüklenmedi; inspector A3 bunu "junction kusuru → --repair-junctions"
diye yazdı. Kontrollü deney (CC 2.1.332): proje dışı okumada InstructionsLoaded 0 satır, proje içinden
2 satır ⇒ tasarım gereği. Ayrıca eşleme dosya ADI koluyla (`fnmatch(Path(y).name, Path(p).name)`)
`**/webapp/**/*.js` desenini `*.js`'e indiriyordu ⇒ webapp DIŞI her `.js` yanlış pozitif.

VEKTÖRLER (`a3_tembel_yukleme(core, satirlar, okunanlar, sid, proj=)`)
  A1 proje İÇİ `.abap` + tetik yok → gerçek bulgu (bilgi DEĞİL) + `--repair-junctions` ipucu
  A2 ⭐ proje DIŞI `.abap` + tetik yok → `bilgi` + "elle oku / worktree" ipucu, `--repair-junctions` YOK
  A3 içi + dışı birlikte → tek bulgu, proje içi sınıfı (junction ipucu)
  A4 ⭐ proje içi `tools/build.js` → `**/webapp/**/*.js` EŞLEMEZ (eski kod: FP bulgu)
  A5 ⭐ proje içi `app/webapp/Component.js` (sıfır ara dizin) → eşler (dosya adı kolu kalkınca recall korunur)
  A6 `proj` verilmezse eski davranış: dış yol da proje içi sayılır (geri uyum, sürücü çağrısı)
  A7 `..` ile proje dışına çıkan yol → dışı
  A8 ⭐ önek kardeşi `<proj>2/x.abap` → dışı (metin öneki DEĞİL, yol bileşeni kıyası)
  A9 harf farkı: Windows'ta `<PROJ>` büyük harf → İÇİ (normcase) · POSIX'te → DIŞI
  A10 Windows: başka sürücü `Q:/x/y.abap` → dışı, çökme yok (POSIX'te atlanır)
  A11 tetik görülen oturum → sessiz (iki sınıfta da)
  A12 ⭐ köke bağlı desen `SOURCE_CODES/**/*.ddls`: `SOURCE_CODES/SD/x.ddls` eşler, `x/SOURCE_CODES/y.ddls`
      EŞLEMEZ (PR #465 Ö2; eski fnmatch kökü bilmiyordu)
  A13 `*` `/` GEÇMEZ: `webapp/*.xml` → `webapp/a.xml` eşler, `webapp/b/a.xml` EŞLEMEZ
  W1 KABLOLAMA (AST): `denetle` `a3_tembel_yukleme(..., proj=proj)` geçirir
  C3 GERÇEK çekirdek kuralları (repo `claude/rules`) + gerçek tmp dizini dışı okuma → `bilgi`

MUTASYON (çapa tam 1 kez bulunmazsa exit 2):
  --mutasyon-sinif-yok    `_proje_goreli` her yolu içi sayar           → A2 · A3 · A7 · A8 · A10 · A12 · A13 · C3 düşer (mutlak yol köke bağlı desene uymaz)
  --mutasyon-ad-kolu      dosya adı kolu geri gelir                    → A4 · A12 · A13 düşer
  --mutasyon-sifir-dizin  `**/` en az bir dizin ister                  → A5 · A9 düşer (A9 kök dizindeki dosya)
  --mutasyon-yildiz-gecer `*` `/`'yi geçer (fnmatch anlamı)            → A13 düşer
  --mutasyon-kok-yok      baştaki `/` atılmaz (köke bağlı desen ölür)  → A12 · A13 düşer
  --mutasyon-onek         içi/dışı metin öneki kıyası                   → A8 düşer
  --mutasyon-kablosuz     `denetle` proj geçirmez                      → W1 düşer
  --mutasyon-bilgi-yok    dış sınıf gerçek bulgu (bilgi=False) yazılır  → A2 · A7 · A8 · A10 · C3 düşer
Çıkış: 0 beklendiği gibi · 1 sapma · 2 KURULAMADI
"""
from __future__ import annotations

import ast
import os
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
INSP = REPO / "scripts" / "inspector.py"
WINDOWS = os.name == "nt"

GECERLI_KIP = ("--mutasyon-yildiz-gecer", "--mutasyon-kok-yok",
               "--mutasyon-sinif-yok", "--mutasyon-ad-kolu", "--mutasyon-sifir-dizin",
               "--mutasyon-onek", "--mutasyon-kablosuz", "--mutasyon-bilgi-yok")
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
    m = INSP.read_text(encoding="utf-8")
    if "--mutasyon-sinif-yok" in KIP:
        m = _degistir(m, "    if proj is None or not os.path.isabs(yol):\n",
                      "    if True:\n", "sinif-yok")
    if "--mutasyon-ad-kolu" in KIP:
        m = _degistir(m, "    return any(_glob_regex(p).match(y) for p in desenler)",
                      "    return any(_glob_regex(p).match(y) for p in desenler) "
                      "or any(fnmatch.fnmatch(Path(yol).name, Path(p).name) for p in desenler)", "ad-kolu")
    if "--mutasyon-sifir-dizin" in KIP:
        m = _degistir(m, 'out.append("(?:.*/)?")', 'out.append("(?:.*/)")', "sifir-dizin")
    if "--mutasyon-yildiz-gecer" in KIP:
        m = _degistir(m, 'out.append("[^/]*")', 'out.append(".*")', "yildiz-gecer")
    if "--mutasyon-kok-yok" in KIP:
        m = _degistir(m, '    y = yol[1:] if yol.startswith("/") else yol\n', '    y = yol\n', "kok-yok")
    if "--mutasyon-onek" in KIP:
        m = _degistir(m, "        if os.path.commonpath([kok, ay]) != kok:",
                      "        if not ay.startswith(kok):", "onek")
    if "--mutasyon-kablosuz" in KIP:
        m = _degistir(m, "onceki.stem if onceki is not None else None, proj=proj)",
                      "onceki.stem if onceki is not None else None)", "kablosuz")
    if "--mutasyon-bilgi-yok" in KIP:
        m = _degistir(m, '(CLAUDE.core.md §1.1 WORKTREE)", bilgi=True))',
                      '(CLAUDE.core.md §1.1 WORKTREE)", bilgi=False))', "bilgi-yok")
    return m


def _yukle() -> dict:
    g = {"__name__": "inspector_a3", "__file__": str(INSP), "__builtins__": __builtins__}
    exec(compile(_kaynak(), str(INSP), "exec"), g)
    return g


def _yaz(p: Path, s: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(s, encoding="utf-8")


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="insp_a3_"))
    try:
        g = _yukle()
        a3 = g["a3_tembel_yukleme"]
        core = tmp / "core"
        _yaz(core / "claude" / "rules" / "abap-kural.md", '---\npaths: "**/*.abap"\n---\n\nABAP\n')
        _yaz(core / "claude" / "rules" / "ui5-kural.md", '---\npaths: "**/webapp/**/*.js, **/manifest.json"\n---\n\nUI5\n')
        _yaz(core / "claude" / "rules" / "kok-kural.md", '---\npaths: "SOURCE_CODES/**/*.ddls, webapp/*.xml"\n---\n\nKOK\n')
        proj = tmp / "a3p"
        proj.mkdir()
        log_yok = [{"ts": "t", "reason": "session_start", "type": "Project", "path": str(proj / "CLAUDE.md"),
                    "ek": "", "sid": "s1"}]
        ic = str(proj / "SOURCE_CODES" / "SD" / "ZSD001" / "zcl_x.clas.abap")
        dis = str(tmp / ".wt" / "a3p" / "dal" / "SOURCE_CODES" / "zcl_x.clas.abap")

        def kos(okunan, p=proj, satir=None):
            try:
                return a3(core, satir if satir is not None else log_yok, okunan, "s1", proj=p)
            except Exception as e:  # noqa: BLE001 — çökme ÖLÇÜLÜR
                return [("COKTU", f"{type(e).__name__}: {e}")]

        def ozet(b):
            return [(getattr(x, "bilgi", None), "--repair-junctions" in getattr(x, "kanit", ""),
                     getattr(x, "mesaj", str(x))[:60]) for x in b]

        b = kos([ic])
        kontrol("A1 proje ICI .abap + tetik yok -> gercek bulgu + --repair-junctions",
                len(b) == 1 and b[0].bilgi is False and "--repair-junctions" in b[0].kanit, str(ozet(b)))
        b = kos([dis])
        kontrol("A2 ⭐ proje DISI .abap -> bilgi + 'elle oku', --repair-junctions YOK",
                len(b) == 1 and getattr(b[0], "bilgi", None) is True and "--repair-junctions" not in b[0].kanit
                and "elle oku" in b[0].kanit and "proje DIŞI" in b[0].mesaj, str(ozet(b)))
        b = kos([dis, ic])
        kontrol("A3 dis + ic birlikte -> tek bulgu, proje ICI sinifi",
                len(b) == 1 and b[0].bilgi is False and ic in b[0].kanit, str(ozet(b)))
        b = kos([str(proj / "tools" / "build.js")])
        kontrol("A4 ⭐ proje ici tools/build.js -> ui5 deseni EŞLEMEZ (eski kod FP)", b == [], str(ozet(b)))
        b = kos([str(proj / "app" / "webapp" / "Component.js")])
        kontrol("A5 ⭐ app/webapp/Component.js (sifir ara dizin) -> eşler (recall korunur)",
                len(b) == 1 and "ui5-kural.md" in b[0].mesaj and b[0].bilgi is False, str(ozet(b)))
        b = kos([dis], p=None)
        kontrol("A6 proj verilmezse eski davranis: dis yol junction sinifinda (geri uyum)",
                len(b) == 1 and b[0].bilgi is False and "--repair-junctions" in b[0].kanit, str(ozet(b)))
        b = kos([str(proj) + os.sep + ".." + os.sep + "baska" + os.sep + "y.abap"])
        kontrol("A7 '..' ile proje disina cikan yol -> DISI (bilgi)",
                len(b) == 1 and b[0].bilgi is True, str(ozet(b)))
        b = kos([str(proj) + "2" + os.sep + "y.abap"])
        kontrol("A8 ⭐ onek kardesi <proj>2/y.abap -> DISI (yol bileseni kiyasi)",
                len(b) == 1 and b[0].bilgi is True, str(ozet(b)))
        b = kos([str(proj).upper() + os.sep + "x.abap"]) if WINDOWS else kos([str(proj).swapcase() + "/x.abap"])
        beklenen = False if WINDOWS else True
        kontrol(f"A9 harf farki -> {'ICI (Windows normcase)' if WINDOWS else 'DISI (POSIX harf duyarli)'}",
                len(b) == 1 and b[0].bilgi is beklenen, str(ozet(b)))
        if WINDOWS:
            surucu = "Q:" if not str(proj).upper().startswith("Q:") else "R:"
            b = kos([surucu + "/x/y.abap"])
            kontrol("A10 baska surucu -> DISI, cokme yok", len(b) == 1 and getattr(b[0], "bilgi", None) is True,
                    str(ozet(b)))
        else:
            print("  [BILGI] A10 atlandi: surucu harfi POSIX'te yok")
        tetik = log_yok + [{"ts": "t", "reason": "path_glob_match", "type": "Project",
                            "path": str(core / "claude" / "rules" / "abap-kural.md"), "ek": "", "sid": "s1"}]
        kontrol("A11 tetik goruldu -> sessiz (ici ve disi)",
                kos([ic], satir=tetik) == [] and kos([dis], satir=tetik) == [])

        b1 = kos([str(proj / "SOURCE_CODES" / "SD" / "x.ddls")])
        b2 = kos([str(proj / "x" / "SOURCE_CODES" / "y.ddls")])
        kontrol("A12 ⭐ koke bagli SOURCE_CODES/**/*.ddls: SOURCE_CODES/SD/x.ddls eşler, x/SOURCE_CODES/y.ddls EŞLEMEZ",
                len(b1) == 1 and "kok-kural.md" in b1[0].mesaj and b2 == [], f"{ozet(b1)} | {ozet(b2)}")
        b1 = kos([str(proj / "webapp" / "a.xml")])
        b2 = kos([str(proj / "webapp" / "b" / "a.xml")])
        kontrol("A13 '*' '/' GECMEZ: webapp/*.xml -> webapp/a.xml eşler, webapp/b/a.xml EŞLEMEZ",
                len(b1) == 1 and "kok-kural.md" in b1[0].mesaj and b2 == [], f"{ozet(b1)} | {ozet(b2)}")

        agac = ast.parse(_kaynak())
        dn = next((n for n in agac.body if isinstance(n, ast.FunctionDef) and n.name == "denetle"), None)
        kablo = dn is not None and any(
            isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "a3_tembel_yukleme"
            and any(k.arg == "proj" and isinstance(k.value, ast.Name) and k.value.id == "proj" for k in n.keywords)
            for n in ast.walk(dn))
        kontrol("W1 KABLOLAMA: denetle a3_tembel_yukleme(..., proj=proj) gecirir", kablo)

        # C3: GERCEK cekirdek kurallari + gercek (proje disi) tmp yolu
        gb = a3(REPO, log_yok, [dis], "s1", proj=proj)
        kontrol("C3 GERCEK claude/rules + proje disi .abap -> yalniz bilgi satirlari, junction ipucu YOK",
                len(gb) >= 1 and all(x.bilgi is True and "--repair-junctions" not in x.kanit for x in gb),
                str(ozet(gb)))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    ok = sum(1 for _, k, _ in SONUC if k)
    etiket = f" [{' '.join(sorted(KIP))}]" if KIP else ""
    print(f"\ninspector_a3_proje_disi{etiket}: {ok}/{len(SONUC)} PASS")
    return 0 if ok == len(SONUC) else 1


if __name__ == "__main__":
    sys.exit(main())
