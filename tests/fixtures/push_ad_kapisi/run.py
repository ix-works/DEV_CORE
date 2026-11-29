#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""push_ad_kapisi — push yolunda müşteri ad alanı kapısı + dürüst R3TR satırı (DEV_CORE #453, reçete B115).

NEDEN
  Bir tüketici projede (2026-11-16) Git Bash `/<NS>/CL_X` argümanını `C:/Program Files/Git/<NS>/CL_X`
  yaptı; `push_object.py` adı denetlemedi, istek SAP'ye gitti (404 döndü — dolaylı ağ, kapı değil).
  Aynı koşumda R3TR ön-kayıt adımı E071'de kayıt OLUŞMADAN `[OK] R3TR entry registered` bastı.

ÜÇ KATMAN, KATMAN BAŞINA AYRI VEKTÖR (savunma derinliği):
  K*  karar fonksiyonu `object_types.push_ad_alani_hatasi` (tek kaynak `ad_politikasi.musteri_adi_mi`)
  P*  `SAPClient.push_object` / `SAPClient.push_class_include` — red ⇒ SIFIR SAP olayı
  C*  `push_object.py` CLI alt süreçte (gerçek giriş noktası) — red ⇒ exit 2, Traceback yok
  R1  R3TR ön-kayıt satırı 2xx'te "kabul edildi — E071 DOGRULANMADI" der, `[OK] … registered` DEMEZ

L-GRUP İSTİSNASI (`include` tipinde NAMESPACE'SİZ `L`+`Z|Y` müşteri grup adı geçer — Q383 ezilmesin):
  K7 geçer · K8 `LSVIMF01` / K9 `MV45AFZZ` / K10 aynı ad `class` tipinde / K14 bozuk `L/NSPC/X`
  (bildirilmiş NS'de bile) RED kalır. K11 `/NSPC/LFG1TOP` istisnaya DEĞİL ilk kontrole (bildirilmiş NS) dayanır.

Kullanım:
  python tests/fixtures/push_ad_kapisi/run.py                 # taban
  python tests/fixtures/push_ad_kapisi/run.py --mutasyon-<ad> # kipler: KIPLER listesi
Mutasyon çıkışı: 1 = ilan edilen küme TAM düştü · 2 = SAPMA · 3 = KURULAMADI.
Yazma: yalnız tempfile.mkdtemp() altına (kaynak dosyası); SAP'ye istek YOK (sahte istemci).
"""
from __future__ import annotations

import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:
        pass

BURASI = Path(__file__).resolve().parent
REPO = BURASI.parents[2]
if not (REPO / "scripts").is_dir():
    raise SystemExit(f"[fixture-hatasi] repo koku yanlis cozuldu: {REPO}")
_KUM = tempfile.mkdtemp(prefix="push_ad_kapisi_")
os.environ["CLAUDE_PROJECT_DIR"] = _KUM          # .conn_adt YOK ⇒ namespace kabulü KAPALI (fail-closed)
for _v in ("CLAUDE_CWD", "INIT_CWD", "COPILOT_CWD"):
    os.environ.pop(_v, None)
sys.path.insert(0, str(REPO / "scripts"))

S: list = []


def ekle(ad, kosul, detay=""):
    S.append((ad, bool(kosul), str(detay)[:300]))


class _Dur(RuntimeError):
    pass


class _SahteAdt:
    """Her öznitelik erişimi bir SAP olayıdır (kayıt). `lock_object` akışı DURDURUR."""

    user = "<SAP_USER>"

    def __init__(self, kayit_sonucu=None):
        object.__setattr__(self, "olaylar", [])
        object.__setattr__(self, "_kayit", kayit_sonucu or {"registered": True, "method": "transportrequests",
                                                            "status_code": 200, "error": ""})

    def __getattr__(self, ad):
        if ad.startswith("__"):
            raise AttributeError(ad)
        self.olaylar.append(ad)

        def _cagri(*a, **k):
            if ad == "lock_object":
                raise _Dur("SAHTE_DUR")
            if ad == "register_object_in_transport":
                return self._kayit
            if ad == "is_object_locked":
                return {"locked": False}
            return None
        return _cagri


def _istemci(SC, adt):
    c = object.__new__(SC.SAPClient)
    c.adt_client = adt
    c.debug_enabled = False
    c.debug_log_path = None
    c.local_base = Path(_KUM) / "src"
    c._find_existing_transport = lambda name, otype, transport: transport
    return c


def _kaynak(ad="kaynak.abap"):
    p = Path(_KUM) / ad
    p.write_text("CLASS zcl_x DEFINITION.\nENDCLASS.\n", encoding="utf-8", newline="")
    return str(p)


def _yakala(fn, *a, **k):
    eski = sys.stdout
    tampon = io.StringIO()
    sys.stdout = tampon
    try:
        try:
            return fn(*a, **k), tampon.getvalue(), None
        except Exception as exc:                       # noqa: BLE001 — istisna ÖLÇÜLÜR
            return None, tampon.getvalue(), exc
    finally:
        sys.stdout = eski


def bolum_k(OT, AP):
    h = OT.push_ad_alani_hatasi
    ekle("K1 ZCL_X class -> gecer", h("ZCL_X", "class") is None)
    r = h("MARA", "class") or ""
    ekle("K2 ⭐ MARA class -> RED (ADR 0005-A metni)", "ADR 0005-A" in r and "MARA" in r, r)
    r = h("C:/Program Files/Git/NSPC/CL_X", "class") or ""
    ekle("K3 ⭐ Git Bash'in bozdugu ad -> RED + MSYS_NO_PATHCONV=1 ipucu", "MSYS_NO_PATHCONV=1" in r, r)
    eski = AP.musteri_namespaceleri
    AP.musteri_namespaceleri = lambda root=None: ("/NSPC/",)
    try:
        ekle("K4 bildirilmis /NSPC/CL_X -> gecer", h("/NSPC/CL_X", "class") is None)
        ekle("K5 bildirilmemis /SCWM/CL_X (yalniz /NSPC/ bildirili) -> RED", h("/SCWM/CL_X", "class") is not None)
        ekle("K11 bildirilmis NS grubun include'u /NSPC/LFG1TOP -> gecer (istisna degil: bildirilmis NS)",
             h("/NSPC/LFG1TOP", "include") is None)
        ekle("K14 ⭐ bozuk 'L/NSPC/X' include (NS bildirili) -> RED (PR #465 Ö1: L-istisnasi Z/Y ister)",
             h("L/NSPC/X", "include") is not None)
        ekle("K15 'L' + bildirilmis NS govdesi olmayan 'LNSPC_X' -> RED", h("LNSPC_X", "include") is not None)
    finally:
        AP.musteri_namespaceleri = eski
    ekle("K6 ⭐ /NSPC/CL_X bildirimsiz (gercek yapilandirma, .conn_adt yok) -> RED",
         h("/NSPC/CL_X", "class") is not None)
    ekle("K11b /NSPC/LFG1TOP bildirimsiz -> RED", h("/NSPC/LFG1TOP", "include") is not None)
    ekle("K7 LZSD001_FGF01 include (musteri grubu) -> gecer (Q383 yonlendirmesine birakilir)",
         h("LZSD001_FGF01", "include") is None)
    ekle("K8 ⭐ LSVIMF01 include (standart grup) -> RED (L-istisnasi sinirlidir)",
         h("LSVIMF01", "include") is not None)
    ekle("K9 MV45AFZZ include (standart kullanici cikisi) -> RED", h("MV45AFZZ", "include") is not None)
    ekle("K10 LZSD001_FGF01 class tipinde -> RED (istisna yalniz include)",
         h("LZSD001_FGF01", "class") is not None)
    ekle("K12a 'ZCL_X\\n' -> RED (strip yok, asagi akis ayni metni kullanir)", h("ZCL_X\n", "class") is not None)
    ekle("K12b 'ZCL_X ' -> RED", h("ZCL_X ", "class") is not None)
    ekle("K13 bos / None -> RED", h("", "class") is not None and h(None, "class") is not None)


def bolum_p(SC):
    adt = _SahteAdt()
    r, log, exc = _yakala(_istemci(SC, adt).push_object, "MARA", "class", "<TR>", _kaynak())
    r = r or {}
    ekle("P1 ⭐ SAPClient.push_object MARA -> GuardrailViolation + SIFIR SAP olayi + kaynak yolu YOK",
         exc is None and r.get("error_type") == "GuardrailViolation" and not adt.olaylar
         and "source_path" not in r, f"r={r.get('error_type')} olaylar={adt.olaylar} exc={exc!r}")
    adt = _SahteAdt()
    r, log, exc = _yakala(_istemci(SC, adt).push_object, "ZCL_X", "class", "<TR>", _kaynak())
    ekle("P2 KONTROL ZCL_X -> kapidan gecer, kilit denenir", "lock_object" in adt.olaylar,
         f"olaylar={adt.olaylar} exc={exc!r}")
    adt = _SahteAdt()
    r, log, exc = _yakala(_istemci(SC, adt).push_class_include, "MARA", "ccau", "<TR>", _kaynak("m.abap"))
    r = r or {}
    ekle("P3 ⭐ SAPClient.push_class_include MARA -> GuardrailViolation + SIFIR SAP olayi",
         r.get("error_type") == "GuardrailViolation" and not adt.olaylar,
         f"r={r.get('error_type')} olaylar={adt.olaylar} exc={exc!r}")
    adt = _SahteAdt()
    r, log, exc = _yakala(_istemci(SC, adt).push_class_include, "ZCL_X", "ccau", "<TR>", _kaynak("z.abap"))
    ekle("P4 KONTROL push_class_include ZCL_X -> kilit denenir", "lock_object" in adt.olaylar,
         f"olaylar={adt.olaylar} exc={exc!r}")


def bolum_r(SC):
    adt = _SahteAdt()
    r, log, exc = _yakala(_istemci(SC, adt).push_object, "ZCL_X", "class", "<TR>", _kaynak())
    satir = [s.strip() for s in log.splitlines() if "R3TR" in s]
    ekle("R1 ⭐ #453② register 2xx -> 'kabul edildi (HTTP 200 …) — E071 kaydi DOGRULANMADI', "
         "'[OK] R3TR entry registered' YOK",
         "register_object_in_transport" in adt.olaylar
         and re.search(r"\[INFO\] R3TR on-kayit istegi kabul edildi \(HTTP 200.*E071 kaydi DOGRULANMADI", log)
         and "[OK] R3TR entry registered" not in log, satir)


def _cli(argv):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", CLAUDE_PROJECT_DIR=_KUM)
    p = subprocess.run([sys.executable, str(REPO / "scripts" / "push_object.py")] + argv, cwd=_KUM, env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def bolum_c():
    rc, o = _cli(["--name", "C:/Program Files/Git/NSPC/CL_X", "--type", "class"])
    ekle("C1 ⭐ CLI bozuk ad -> exit 2 + [BLOCK] + MSYS ipucu, 'Pushing' YOK, Traceback YOK",
         rc == 2 and "[BLOCK]" in o and "MSYS_NO_PATHCONV=1" in o and "Pushing" not in o
         and "Traceback" not in o, f"rc={rc} {o[-240:]}")
    rc, o = _cli(["--name", "ZCL_X", "--type", "class"])
    ekle("C2 KONTROL CLI ZCL_X (transport'suz) -> kapidan gecer, '--transport is required' exit 1",
         rc == 1 and "--transport is required" in o and "[BLOCK]" not in o, f"rc={rc} {o[-200:]}")
    rc, o = _cli(["--name", "MARA", "--type", "ccau"])
    ekle("C3 ⭐ CLI sinif alt-include'u ana sinif MARA -> exit 2 + [BLOCK]",
         rc == 2 and "[BLOCK]" in o and "Traceback" not in o, f"rc={rc} {o[-200:]}")


def main() -> int:
    import object_types as OT
    import sap_client as SC
    from utils import ad_politikasi as AP
    bolum_k(OT, AP)
    bolum_p(SC)
    bolum_r(SC)
    bolum_c()
    for ad, ok, detay in S:
        print(f"  [{'PASS' if ok else 'FAIL'}] {ad}" + ("" if ok else f"\n         -> {detay}"))
    gecen = sum(1 for _, ok, _ in S if ok)
    print(f"{gecen}/{len(S)} OK")
    shutil.rmtree(_KUM, ignore_errors=True)
    return 0 if gecen == len(S) else 1


_HATA_KAPSAMI = {"K2", "K3", "K5", "K6", "K8", "K9", "K10", "K11b", "K12a", "K12b", "K13", "K14", "K15",
                 "P1", "P3", "C1", "C3"}
MUTASYONLAR = {
    # karar fonksiyonu her adi kabul ederse: tum RED vektorleri + uc katmanin red vektorleri duser
    "--mutasyon-karar-yok": ("scripts/object_types.py",
                             "    if _ap.musteri_adi_mi(ad, object_type, root=root):\n        return None\n",
                             "    if True:\n        return None\n", _HATA_KAPSAMI),
    "--mutasyon-sc-push": ("scripts/sap_client.py",
                           "push_ad_red = push_ad_alani_hatasi(object_name, object_type, root=get_explicit_working_dir())",
                           "push_ad_red = None", {"P1"}),
    "--mutasyon-sc-include": ("scripts/sap_client.py",
                              "push_ad_red = push_ad_alani_hatasi(class_name, 'class', root=get_explicit_working_dir())",
                              "push_ad_red = None", {"P3"}),
    "--mutasyon-cli": ("scripts/push_object.py",
                       "        if ad_hatasi:\n            print(f\"[BLOCK] {ad_hatasi}\")",
                       "        if False:\n            print(f\"[BLOCK] {ad_hatasi}\")", {"C1", "C3"}),
    "--mutasyon-l-genis": ("scripts/object_types.py",
                           "len(a) > 2 and a[0] == 'L' and a[1] in 'ZY' and _ap.musteri_adi_mi(a[1:], root=root)",
                           "a[:1] == 'L'", {"K8", "K14", "K15"}),
    # PR #465 Ö1: Z/Y sarti duserse bozuk `L/NSPC/X` (bildirilmis NS) gecer
    "--mutasyon-l-zy": ("scripts/object_types.py", " and a[1] in 'ZY' and ", " and ", {"K14"}),
    "--mutasyon-strip": ("scripts/object_types.py",
                         "ad = '' if object_name is None else str(object_name)\n",
                         "ad = '' if object_name is None else str(object_name).strip()\n", {"K12a", "K12b"}),
    "--mutasyon-r3tr-ok": ("scripts/sap_client.py",
                           "[INFO] R3TR on-kayit istegi kabul edildi (HTTP ",
                           "[OK] R3TR entry registered via (HTTP ", {"R1"}),
}
KIPLER = list(MUTASYONLAR)


def _mutasyon(kip) -> int:
    yol, eski, yeni, beklenen = MUTASYONLAR[kip]
    kok = Path(tempfile.mkdtemp(prefix="push_ad_kapisi_kum_"))
    try:
        shutil.copytree(REPO / "scripts", kok / "scripts",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "node_modules"))
        hedef = kok / "tests" / "fixtures" / BURASI.name
        shutil.copytree(BURASI, hedef, ignore=shutil.ignore_patterns("__pycache__"))
        dosya = kok / yol
        asil = dosya.read_bytes().decode("utf-8")
        if asil.count(eski) != 1:
            print(f"[KURULAMADI] {kip} -> capa {asil.count(eski)} kez ({yol})")
            return 3
        mutant = asil.replace(eski, yeni, 1)
        try:
            compile(mutant, str(dosya), "exec")
        except SyntaxError as exc:
            print(f"[KURULAMADI] {kip} -> mutant derlenmedi: {exc}")
            return 3
        dosya.write_bytes(mutant.encode("utf-8"))
        r = subprocess.run([sys.executable, str(hedef / "run.py")], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=600, cwd=str(kok))
        m = re.search(r"^(\d+)/(\d+) OK$", r.stdout, re.M)
        if not m:
            son = [x for x in (r.stdout + r.stderr).splitlines() if x.strip()][-1:] or ["-"]
            print(f"[ALT-SUREC SAYI VERMEDI] {kip} rc={r.returncode} son={son[0][:160]}")
            return 3
        dusen = {x.split()[1] for x in r.stdout.splitlines() if x.strip().startswith("[FAIL]")}
        print(f"{kip}: {m.group(0)} · dusen={sorted(dusen)} · ilan={sorted(beklenen)}")
        if dusen == beklenen:
            print("MUTASYON DUSTU (ilan edilen kume TAM)")
            return 1
        print(f"[SAPMA] fazla={sorted(dusen - beklenen)} eksik={sorted(beklenen - dusen)}")
        return 2
    finally:
        shutil.rmtree(kok, ignore_errors=True)


if __name__ == "__main__":
    _kipler = [a for a in sys.argv[1:] if a.startswith("--")]
    if _kipler:
        if len(_kipler) != 1 or _kipler[0] not in MUTASYONLAR:
            print(f"[KULLANIM] gecerli kipler: {KIPLER}")
            sys.exit(2)
        sys.exit(_mutasyon(_kipler[0]))
    sys.exit(main())
