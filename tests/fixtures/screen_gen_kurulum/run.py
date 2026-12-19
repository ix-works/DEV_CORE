# -*- coding: utf-8 -*-
"""screen_gen_kurulum — ekran üreteci çekirdek kurulum paketi + deploy_common_package --kaynak.

Ne ölçülür (2026-12-19, çekirdek kurulum paketi `playbook/templates/screen-gen/`):
  D*  dry-run / argüman (SAP'siz): proje dalı ESKİ çıktıyla BİREBİR (D1) · varsayılan = proje:
      projede FM yokken çekirdek KARIŞMAZ (D2) · varsayılan + paket dizini yok + farklı
      source_root (3. bağlam) → eski `Paket dizini yok` rc 1 (D3) · `--kaynak proje` + dizin
      yok → rc 1 (D4) · `--kaynak cekirdek` proje dizinini taramaz, FM tek (D5) · bozuk paket:
      eksik dosya (D6) / ayrıştırılamayan yapı satırı (D7) → rc 1 · plan satırları == yazım
      çağrıları: çekirdek (D8) + proje (D9) · master_language TR değil/yok → DUR rc 4, bayrakla
      geçer (D10) · çekirdek bayrakları proje kipinde → rc 2 (D11) · --dogrula + --dry-run → rc 2 (D12).
  L*  gerçek koşu, SAHTE istemciyle (SAP'ye bağlanmaz): çağrı SIRASI + transport + FM kaynağı
      md5 (L1, TAMAM → rc 0) · metin havuzu eksik (L2) · RFC değil (L3) · okuma koşamadı =
      ÖLÇÜLEMEDİ (L4) · boş havuz (L5) → rc 3 "TAMAM DEĞİL" · proje dalı çağrıları değişmedi (L6) ·
      FM aktivasyon hükmü yok → rc 1 (L7; Q188) · FM SAP'de var → DUR rc 4, HİÇ yazım yok;
      `--uzerine-yaz` yazar; varlık okunamazsa DUR (L8) · `--tt-field-aciklama` hem planda hem
      yazımda (L9) · `--dogrula` SALT-OKUR: yazım çağrısı 0, tam → 0, eksik/etkin değil → 3 (L10) ·
      dil DUR'u gerçek koşuda (L11) · yapı / tablo tipi aktivasyon hükmü yutulmaz (L12/L13) ·
      gerçek koşuda --package zorunlu (L14) · kit objesi önceden var / okunamadı → DUR + yazım 0
      (L15) · FG yaratılamadı → FAIL (L16) · --uzerine-yaz önceden var olan FG/TT'ye dokunmaz (L17).
  S*  paket içeriği: manifest sırası/bütünlüğü (S1) · KAHİN: kütüphanenin GERÇEK yapı DDL
      üretimi (sap_adt_lib.create_structure, sahte oturum) ↔ kaynak kurulumdan ölçülmüş DDL (S2)
      · FM kopyası imzası ↔ iki kılavuzun FM-IMZA bloğu ↔ ölçülmüş 16 ad (S3) · FM'in TEXT-Mxx
      kullanımı ↔ metin havuzu (S4) · PUBLIC sızıntı deseni yok (S5) · varsayılan donör
      değişmezleri (S6) · belgelerdeki kurulum komutu README ile aynı, `--kaynak oto` yok (S7).

Mutasyon kipleri (tek argüman `--mutasyon-<ad>`; CORE-07: düşen küme beklenene EŞİT olmalı):
  betik: proje-cikti · varsayilan · eksik-yut · metin-kiyas · rfc · atla · dosya · aktivasyon ·
         uzerine · varlik-hata · dil · dogrula-yazar · tt-aciklama · bayrak-proje · dil-gercek ·
         yapi-akt · tt-akt · paket-zorunlu · on-varlik · fg-sonuc · dogrula-dryrun
  paket: kit-sira · kit-ddl · kit-metin · kit-imza · kit-sizinti · kit-donor · kit-komut
Exit: 0 taban yeşil · 1 taban kırmızı / mutasyon beklenen kümeyle düştü · 2 SAPMA/kullanım ·
3 mutant kurulamadı (çapa ≠ 1 kez ya da derlenmedi).

Kum havuzu: her vektör `tempfile.mkdtemp()` altında; sürücü alt süreci süreç geneli YAZMA
KALKANI kurar (TEMP dışına yazma/silme = PermissionError + KACAK → vektör düşer). SAP bağlantısı
yoktur: ADT_* ortamı erişilemez adrese zorlanır, `SAPClient` her koşuda sahteyle değiştirilir.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
if not (REPO / "scripts" / "deploy_common_package.py").is_file():
    raise SystemExit(f"[fixture-hatasi] repo koku yanlis cozuldu: {REPO}")
SCRIPT = REPO / "scripts" / "deploy_common_package.py"
KIT_ASIL = REPO / "playbook" / "templates" / "screen-gen"
BELGELER = (REPO / "playbook" / "howto-dynpro-gui-status-generation.md",
            REPO / "playbook" / "adt-fugr-functions.md")
# S7: kurulum komutunu anan belgeler (README kanonik komutu ile aynı olmalı)
KOMUT_BELGELERI = BELGELER + (REPO / "YENILIKLER.md", REPO / "MAINTENANCE.md")
KANONIK_KOMUT = "--kaynak cekirdek --package <HEDEF_PAKET> --transport <TR>"
FM = "ZSD000_FM_SCREEN_GEN"

# ── Kaynak kurulumdan ÖLÇÜLMÜŞ değerler (2026-12-19, S/4 2025, ADT GET /source/main) ──────────
CANLI_DDL = {
    "ZSD000_S_SCREEN_BUTTON": (
        "@EndUserText.label : 'Ekran ureteci: app-toolbar buton tanimi'\n"
        "@AbapCatalog.enhancement.category : #NOT_EXTENSIBLE\n"
        "define structure zsd000_s_screen_button {\n"
        "  fcode     : gui_func;\n  text      : gui_text;\n  icon      : icon_d;\n"
        "  quickinfo : gui_info;\n  fkey      : cua_pfno;\n}"),
    "ZSD000_S_SCREEN_FIELD": (
        "@EndUserText.label : 'Ekran ureteci: dynpro alan tanimi'\n"
        "@AbapCatalog.enhancement.category : #NOT_EXTENSIBLE\n"
        "define structure zsd000_s_screen_field {\n"
        "  cont_type  : scrctype;\n  cont_name  : scrcname;\n  name       : scrfname;\n"
        "  type       : scrntype;\n  format     : scrftype;\n  length     : scrndeflg;\n"
        "  vislength  : scrnvislg;\n  line       : scrnline;\n  column     : scrncoln;\n"
        "  text       : scrfstxg;\n  from_dict  : scrfdict;\n  input_fld  : scrffein;\n"
        "  output_fld : scrffout;\n  requ_entry : scrffobl;\n  poss_entry : scrfcmbprm;\n"
        "  matchcode  : scrfmtch;\n  conv_exit  : scrfucnv;\n  ref_field  : scrfwaer;\n"
        "  group1     : scrfgrp1;\n}"),
}
CANLI_IMZA = {"IV_PROGRAM", "IV_DYNPRO", "IV_TRANSPORT", "IV_TITLE", "IV_SCREEN_TYPE",
              "IV_CC_NAME", "IV_MODE", "IV_RECREATE", "IV_SRC_PROG", "IV_SRC_STATUS",
              "IV_CUA_MERGE", "IV_NAV_REMAP", "EV_RC", "EV_MESSAGE", "IT_BUTTONS", "IT_FIELDS"}
CANLI_METIN = {"M01", "M02", "M03", "M04", "M05", "M06", "M07"}
BEKLENEN_SIRA = ["structure", "structure", "tabletype", "tabletype", "function_group",
                 "function_module", "textpool", "rfc"]
# PUBLIC çekirdek sızıntı desenleri — YALNIZ jenerik SINIF desenleri (başka ekibin Z obje öneki ·
# ZSD000 dışı ZSD paket/program adı · kişi kullanıcı adı · transport no · e-posta). Belirli bir
# tüketicinin adı/host'u/SID'i burada ANILMAZ (parçalı yazılsa da birleşik hâli sızıntıdır).
# Literal parçalı yazım yalnız bu dosyanın kendisi taranınca eşleşmesin diyedir.
SIZINTI = [re.compile(p) for p in (
    r"\bZ" + r"(PM|PP|MM|FI|CO|QM|HR)\d{3}", r"\bZSD0(0[1-9]|[1-9]\d)", r"\bD_[A-Z]{3,}",
    r"\b[A-Z][A-Z0-9]{2}K9\d{5}\b", r"@[a-z0-9-]+\.(com|net|org)")]


# ══ SÜRÜCÜ (alt süreç) ══════════════════════════════════════════════════════════════════════
def _surucu(parametre_dosyasi: str) -> int:
    p = json.loads(Path(parametre_dosyasi).read_text(encoding="utf-8"))
    izinli = Path(tempfile.gettempdir()).resolve()
    kacak = []

    def _izinli(y):
        try:
            Path(os.fspath(y)).resolve().relative_to(izinli)
            return True
        except Exception:
            return False

    def _kalkan(islem, y):
        if isinstance(y, int) or _izinli(y):
            return
        kacak.append((islem, str(y)))
        raise PermissionError(f"[fixture-kalkani] gecici kok disina {islem}: {y}")

    import builtins
    import io as _io
    import pathlib as _pl
    _ac = builtins.open

    def _open(file, mode="r", *a, **k):
        if any(c in mode for c in "wax+"):
            _kalkan("open:" + mode, file)
        return _ac(file, mode, *a, **k)
    builtins.open = _open
    _io.open = _open
    for ad in ("mkdir", "touch", "unlink", "rmdir", "write_text", "write_bytes", "rename", "replace"):
        asil = getattr(_pl.Path, ad)

        def sar(self, *a, _asil=asil, _ad=ad, **k):
            _kalkan(_ad, self)
            return _asil(self, *a, **k)
        setattr(_pl.Path, ad, sar)
    for ad in ("makedirs", "mkdir", "remove", "unlink", "rmdir", "rename", "replace"):
        asil = getattr(os, ad)

        def sar_os(yol, *a, _asil=asil, _ad=ad, **k):
            _kalkan("os." + _ad, yol)
            return _asil(yol, *a, **k)
        setattr(os, ad, sar_os)

    os.environ["CLAUDE_PROJECT_DIR"] = p["proje"]
    os.environ["ADT_SAP_URL"] = "http://127.0.0.1:9"
    os.environ["ADT_SAP_USER"] = "SAHTE"
    os.environ["ADT_SAP_PASSWORD"] = "SAHTE"
    for k in ("IX_SOURCE_ROOT", "IX_CUSTOMER_NAMESPACES"):
        os.environ.pop(k, None)
    os.chdir(p["proje"])
    sys.path.insert(0, str(REPO / "scripts"))

    cagri = []
    sahte = p.get("sahte")
    durum = {"fm_yazildi": False}

    class _Yanit:
        def __init__(self, kod, govde):
            self.status_code, self.content = kod, govde.encode("utf-8")
            self.text = govde

    class SahteADT:
        url = "http://sahte.invalid"

        def _get_headers(self, accept_type=None, content_type=None):
            return {"Accept": accept_type}

        def _request_with_csrf_retry(self, method, url, headers=None, timeout=None, **kw):
            cagri.append(["GET", url.split("/sap/bc/adt/")[-1], (headers or {}).get("Accept")])
            kip = sahte["metin"]
            if kip == "hata":
                raise ConnectionError("sahte baglanti kopuk")
            havuz = (Path(p["kit"]) / "textpool" / "symbols.txt").read_text(encoding="utf-8")
            if kip == "eksik":
                havuz = havuz.split("@MaxLength:30")[0]
            if kip == "bos":
                havuz = ""
            return _Yanit(200, havuz)

        class session:                                   # aktivasyon worklist sondası (GET)
            @staticmethod
            def get(url, headers=None, verify=None, timeout=None):
                cagri.append(["GET", url.split("/sap/bc/adt/")[-1], (headers or {}).get("Accept")])
                ioc, core = "http://www.sap.com/abapxml/inactiveCtsObjects", "http://www.sap.com/adt/core"
                girdi = ""
                if sahte.get("inaktif"):
                    girdi = (f'<ioc:entry><ioc:object ioc:user="X"><ioc:ref adtcore:name='
                             f'"{sahte["inaktif"]}" adtcore:type="FUGR/FF" adtcore:uri="/x"/>'
                             f'</ioc:object><ioc:transport/></ioc:entry>')
                return _Yanit(200, f'<?xml version="1.0" encoding="utf-8"?><ioc:inactiveObjects '
                                   f'xmlns:ioc="{ioc}" xmlns:adtcore="{core}">{girdi}</ioc:inactiveObjects>')

        def set_function_module_source(self, name, fg, src, transport=None, activate=False):
            durum["fm_yazildi"] = True
            cagri.append(["fm_src", name, fg, transport, activate,
                          hashlib.md5(src.encode("utf-8")).hexdigest()])
            if sahte.get("aktivasyon") == "yok":     # kütüphane: aktivasyon hükmü yok → success False
                return {"success": False, "activation": {}}
            return {"success": True, "activation": {"success": True}}

    class SahteIstemci:
        def __init__(self):
            self.adt_client = SahteADT()

        def create_structure(self, name, fields, description, package, transport=None):
            cagri.append(["structure", name, len(fields), description, package, transport])
            return True

        def create_table_type(self, name, row_type, description, package, transport=None,
                              access_type="standard", key_kind="nonUnique"):
            cagri.append(["tabletype", name, row_type, description, package, transport,
                          access_type, key_kind])
            return True

        def activate_object(self, name, object_type="class", group=None):
            cagri.append(["activate", name, object_type])
            return name not in (sahte.get("akt_yok") or [])

        def create_function_group(self, name, description, package, transport=None):
            cagri.append(["fugr", name, description, package, transport])
            return not sahte.get("fg_red")

        def create_function_module(self, name, function_group, description, transport=None, **k):
            cagri.append(["fm", name, function_group, description, transport])
            return True

        def read_function_module(self, fm, include_source=True):
            cagri.append(["read_fm", fm, include_source])
            if not durum["fm_yazildi"]:                 # kurulum ÖNCESİ varlık sorusu
                if sahte.get("fm_var") == "hata":
                    raise ConnectionError("sahte varlik okumasi")
                if not sahte.get("fm_var"):
                    return {"status": "not_found", "probe": "sahte"}
            if sahte["rfc"] == "hata":
                raise ConnectionError("sahte")
            return {"status": "found", "probe": "sahte",
                    "metadata": f'<fmodule:abapFunctionModule processingType="{sahte["rfc"]}"/>'}

        def object_exists(self, name, object_type="class"):
            cagri.append(["exists", name, object_type])
            if name in (sahte.get("var_hata") or []):
                raise ConnectionError("sahte varlik okumasi")
            if sahte.get("hepsi_var"):                   # --dogrula senaryosu: kurulu sistem
                return name not in (sahte.get("yok") or [])
            return name in (sahte.get("var") or [])     # kurulum senaryosu: boş sistem

        def create_cds_view(self, name, src, desc, package, transport=None):
            cagri.append(["cds", name, package, transport])
            return True

        def create_object(self, kind, name, package, desc, transport=None):
            cagri.append(["create_object", kind, name, package, transport])
            return True

        def push_object(self, name, kind, transport=None, source_file=None):
            cagri.append(["push", name, kind, transport])
            return {"success": True}

    def _yasak():
        raise RuntimeError("fixture: gercek SAPClient yaratilmaya calisildi")

    ns = {"__name__": "dcp_surucu", "__file__": str(SCRIPT)}
    exec(compile(Path(p["betik"]).read_text(encoding="utf-8"), str(SCRIPT), "exec"), ns)
    ns["CEKIRDEK_PAKET"] = Path(p["kit"])
    ns["SAPClient"] = SahteIstemci if sahte else _yasak
    sys.argv = ["deploy_common_package.py"] + p["argv"]
    rc = ns["main"]()
    sys.stdout.flush()
    print("\n@@SONUC@@" + json.dumps({"cagri": cagri, "kacak": kacak}, ensure_ascii=False))
    return rc


# ══ YARDIMCILAR ═════════════════════════════════════════════════════════════════════════════
def _proje(tmp: Path, source_root="SOURCE_CODES", paket=True, fm=True, cds=True, prog=True,
           dil="TR") -> Path:
    pr = tmp / "proje"
    pr.mkdir()
    (pr / "project.yaml").write_text(f"sap_profile: s4_private\nsource_root: {source_root}\n"
                                     + (f"master_language: {dil}\n" if dil else ""), encoding="utf-8")
    if paket:
        pk = pr / source_root / "SD" / "ZSD000_CLC"
        for alt in ("cds", "functions", "programs"):
            (pk / alt).mkdir(parents=True)
        if cds:
            (pk / "cds" / "ZSD000_I_BPNAME.cds").write_text("define view x", encoding="utf-8")
        if fm:
            (pk / "functions" / f"{FM}.func.abap").write_text(
                f"FUNCTION {FM.lower()}.\nENDFUNCTION.", encoding="utf-8")
        if prog:
            (pk / "programs" / "ZSD000_P_ALV_TEMP1.prog.abap").write_text("REPORT x.", encoding="utf-8")
    return pr


def _kos(tmp: Path, betik: Path, kit: Path, proje: Path, argv: list, sahte=None) -> dict:
    prm = tmp / "prm.json"
    prm.write_text(json.dumps({"betik": str(betik), "kit": str(kit), "proje": str(proje),
                               "argv": argv, "sahte": sahte}), encoding="utf-8")
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    env.pop("IX_MASTER_LANGUAGE", None)
    r = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--surucu", str(prm)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=env, timeout=120)
    out, sonuc = r.stdout, {"cagri": None, "kacak": []}
    if "@@SONUC@@" in out:
        out, ham = out.split("\n@@SONUC@@", 1)
        sonuc = json.loads(ham.strip().splitlines()[0])
    return {"rc": r.returncode, "out": out, "err": r.stderr, **sonuc}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


# ══ VEKTÖRLER ═══════════════════════════════════════════════════════════════════════════════
def v_D1(tmp, betik, kit):
    pr = _proje(tmp)
    r = _kos(tmp, betik, kit, pr, ["--dry-run"])
    pk = pr / "SOURCE_CODES" / "SD" / "ZSD000_CLC"
    # 2026-12-19 öncesi sürümün (a6a3c0f) aynı kum havuzundaki çıktısı — ölçüldü, bayt eşit
    beklenen = (f"=== Ortak paket deploy planı: ZSD000_CLC ({pk}) ===\n"
                "  [    cds] ZSD000_I_BPNAME  — Ortak VH - Is Ortagi Adi\n"
                "  [     fm] ZSD000_FM_SCREEN_GEN  — Dynpro Ekrani + GUI Status Ureteci (RFC)\n"
                "  [program] ZSD000_P_ALV_TEMP1  — ALV Template - Docking\n\n"
                "(dry-run — SAP'ye dokunulmadı)\n"
                "Sonra: --transport <TR> ile çalıştır; bitince SE37'de ZSD000_FM_SCREEN_GEN → "
                "Remote-Enabled Module.\n")
    sorun = []
    if r["rc"] != 0:
        sorun.append(f"rc {r['rc']}")
    if r["out"] != beklenen:
        sorun.append(f"çıktı eski sürümden farklı: {r['out'][:300]!r}")
    return sorun, r


def _sira_sorunu(out: str, sira: list) -> list:
    konum = []
    for s in sira:
        i = out.find(s)
        if i < 0:
            return [f"planda YOK: {s!r}"]
        konum.append(i)
    return [] if konum == sorted(konum) else [f"plan sırası yanlış: {list(zip(sira, konum))}"]


_CEK_SIRA = ["[   yapi] ZSD000_S_SCREEN_BUTTON", "[   yapi] ZSD000_S_SCREEN_FIELD",
             "[   ttyp] ZSD000_TT_SCREEN_BUTTON", "[   ttyp] ZSD000_TT_SCREEN_FIELD",
             "[   fugr] ZSD000_FG_SCREEN_GEN", "[     fm] ZSD000_FM_SCREEN_GEN",
             "[ MANUEL] ZSD000_FG_SCREEN_GEN metin havuzu", "[ MANUEL] ZSD000_FM_SCREEN_GEN Remote-Enabled"]


def v_D2(tmp, betik, kit):
    """Varsayılan kip = proje: projede FM kaynağı yokken çekirdek paketi KARIŞMAZ."""
    pr = _proje(tmp, fm=False)
    r = _kos(tmp, betik, kit, pr, ["--dry-run"])
    pk = pr / "SOURCE_CODES" / "SD" / "ZSD000_CLC"
    beklenen = (f"=== Ortak paket deploy planı: ZSD000_CLC ({pk}) ===\n"
                "  [    cds] ZSD000_I_BPNAME  — Ortak VH - Is Ortagi Adi\n"
                "  [program] ZSD000_P_ALV_TEMP1  — ALV Template - Docking\n\n"
                "(dry-run — SAP'ye dokunulmadı)\n"
                "Sonra: --transport <TR> ile çalıştır; bitince SE37'de ZSD000_FM_SCREEN_GEN → "
                "Remote-Enabled Module.\n")
    sorun = [] if r["rc"] == 0 else [f"rc {r['rc']}"]
    if r["out"] != beklenen:
        sorun.append(f"varsayılan kipte çekirdek karıştı / çıktı farklı: {r['out'][:300]!r}")
    return sorun, r


def v_D3(tmp, betik, kit):
    """3. bağlam: farklı source_root ('src') + paket dizini yok + VARSAYILAN kip → eski FAIL."""
    r = _kos(tmp, betik, kit, _proje(tmp, source_root="src", paket=False), ["--dry-run"])
    sorun = [] if r["rc"] == 1 else [f"rc {r['rc']} ≠ 1"]
    if "Paket dizini yok" not in r["err"] or "src" not in r["err"]:
        sorun.append(f"stderr'de 'Paket dizini yok … src' yok: {r['err'][-200:]!r}")
    if "ÇEKİRDEK" in r["out"] or "[   yapi]" in r["out"]:
        sorun.append("varsayılan kipte çekirdek planı basıldı")
    return sorun, r


def v_D4(tmp, betik, kit):
    r = _kos(tmp, betik, kit, _proje(tmp, paket=False), ["--kaynak", "proje", "--dry-run"])
    sorun = [] if r["rc"] == 1 else [f"rc {r['rc']} ≠ 1"]
    if "Paket dizini yok" not in r["err"]:
        sorun.append("stderr'de 'Paket dizini yok' yok")
    return sorun, r


def v_D5(tmp, betik, kit):
    r = _kos(tmp, betik, kit, _proje(tmp), ["--kaynak", "cekirdek", "--package", "ZSD000_TEST",
                                            "--dry-run"])
    sorun = [] if r["rc"] == 0 else [f"rc {r['rc']}"]
    sorun += _sira_sorunu(r["out"], _CEK_SIRA + ["(dry-run — SAP"])
    if r["out"].count(f"] {FM}  —") != 1:
        sorun.append("FM planda tam 1 kez olmalı (proje FM'i çekirdek kipinde planlanmaz)")
    for t_ in ("[    cds]", "[program]", "SOURCE_CODES"):
        if t_ in r["out"]:
            sorun.append(f"--kaynak cekirdek proje dizinine baktı: {t_!r}")
    for t_ in ("ÇEKİRDEK", "hedef SAP paketi: ZSD000_TEST", "TAMAM ölçütü", "AÇIKLAMA ÖNERİ"):
        if t_ not in r["out"]:
            sorun.append(f"çıktıda YOK: {t_!r}")
    if r["out"].count("EKSİK ADIM") != 2:
        sorun.append(f"EKSİK ADIM sayısı {r['out'].count('EKSİK ADIM')} ≠ 2")
    return sorun, r


def _kit_kopya(tmp, kit) -> Path:
    hedef = tmp / "kit"
    shutil.copytree(kit, hedef)
    return hedef


def v_D6(tmp, betik, kit):
    k = _kit_kopya(tmp, kit)
    (k / f"{FM}.func.abap").unlink()
    r = _kos(tmp, betik, k, _proje(tmp, paket=False), ["--kaynak", "cekirdek", "--dry-run"])
    sorun = [] if r["rc"] == 1 else [f"rc {r['rc']} ≠ 1"]
    if "Çekirdek kurulum paketi bozuk" not in r["err"] or "paket dosyası yok" not in r["err"]:
        sorun.append(f"stderr'de paket-bozuk teşhisi yok: {r['err'][-200:]!r}")
    return sorun, r


def v_D7(tmp, betik, kit):
    k = _kit_kopya(tmp, kit)
    y = k / "ZSD000_S_SCREEN_BUTTON.tabl.abap"
    y.write_text(y.read_text(encoding="utf-8").replace(
        "  fkey      : cua_pfno;", "  fkey      : cua_pfno;\n  include zsd000_s_x;"), encoding="utf-8")
    r = _kos(tmp, betik, k, _proje(tmp, paket=False), ["--kaynak", "cekirdek", "--dry-run"])
    sorun = [] if r["rc"] == 1 else [f"rc {r['rc']} ≠ 1"]
    if "ayrıştırılamayan alan satırı" not in r["err"]:
        sorun.append("stderr'de 'ayrıştırılamayan alan satırı' yok")
    return sorun, r


def _canli(tmp, betik, kit, metin, rfc, kaynak="cekirdek", aktivasyon="var", ek=(), **sahte_ek):
    pr = _proje(tmp, fm=(kaynak == "proje"))
    paket = "ZSD000_CLC" if kaynak == "proje" else "ZSD000_TEST"
    return _kos(tmp, betik, kit, pr, ["--kaynak", kaynak, "--transport", "TRK900001",
                                      "--package", paket] + list(ek),
                sahte={"metin": metin, "rfc": rfc, "aktivasyon": aktivasyon, **sahte_ek})


YAZIM = {"structure", "tabletype", "activate", "fugr", "fm", "fm_src", "cds", "create_object", "push"}


def _yazimlar(r) -> list:
    return [c for c in (r["cagri"] or []) if c[0] in YAZIM]


def v_L1(tmp, betik, kit):
    r = _canli(tmp, betik, kit, "esit", "rfc")
    fm_md5 = hashlib.md5((kit / f"{FM}.func.abap").read_text(encoding="utf-8").encode("utf-8")).hexdigest()
    tr, pk = "TRK900001", "ZSD000_TEST"
    beklenen = [
        ["exists", "ZSD000_S_SCREEN_BUTTON", "structure"],
        ["exists", "ZSD000_S_SCREEN_FIELD", "structure"],
        ["exists", "ZSD000_TT_SCREEN_BUTTON", "tabletype"],
        ["exists", "ZSD000_TT_SCREEN_FIELD", "tabletype"],
        ["exists", "ZSD000_FG_SCREEN_GEN", "functiongroup"],
        ["read_fm", FM, False],
        ["structure", "ZSD000_S_SCREEN_BUTTON", 5, "Ekran ureteci: app-toolbar buton tanimi", pk, tr],
        ["activate", "ZSD000_S_SCREEN_BUTTON", "structure"],
        ["structure", "ZSD000_S_SCREEN_FIELD", 19, "Ekran ureteci: dynpro alan tanimi", pk, tr],
        ["activate", "ZSD000_S_SCREEN_FIELD", "structure"],
        ["tabletype", "ZSD000_TT_SCREEN_BUTTON", "ZSD000_S_SCREEN_BUTTON",
         "Ekran ureteci: app-toolbar buton listesi", pk, tr, "standard", "nonUnique"],
        ["activate", "ZSD000_TT_SCREEN_BUTTON", "tabletype"],
        ["tabletype", "ZSD000_TT_SCREEN_FIELD", "ZSD000_S_SCREEN_FIELD",
         "Ekran ureteci: dynpro alan listesi", pk, tr, "standard", "nonUnique"],
        ["activate", "ZSD000_TT_SCREEN_FIELD", "tabletype"],
        ["fugr", "ZSD000_FG_SCREEN_GEN", "Ekran/GUI status ureteci (screen-gen)", pk, tr],
        ["fm", FM, "ZSD000_FG_SCREEN_GEN", "Dynpro ekran + GUI status ureteci (C1, RFC)", tr],
        ["fm_src", FM, "ZSD000_FG_SCREEN_GEN", tr, True, fm_md5],
        ["GET", "textelements/functiongroups/zsd000_fg_screen_gen/source/symbols",
         "application/vnd.sap.adt.textelements.symbols.v1"],
        ["read_fm", FM, False],
    ]
    sorun = [] if r["rc"] == 0 else [f"rc {r['rc']} ≠ 0"]
    if r["cagri"] != beklenen:
        sorun.append(f"çağrı dizisi farklı: {json.dumps(r['cagri'], ensure_ascii=False)[:600]}")
    for t in ("metin havuzu doğrulandı (7 sembol", "RFC doğrulandı", "[OK] Ekran üreteci kuruldu — kurulum TAMAM."):
        if t not in r["out"]:
            sorun.append(f"çıktıda YOK: {t!r}")
    if "[EKSİK ADIM]" in r["out"] or "[EKSİK]" in r["err"]:
        sorun.append("tam kurulumda EKSİK sonucu yazılmamalı")
    return sorun, r


def _eksik_vektoru(r, olmali):
    sorun = [] if r["rc"] == 3 else [f"rc {r['rc']} ≠ 3"]
    for t in ("[EKSİK ADIM]",) + tuple(olmali):
        if t not in r["out"]:
            sorun.append(f"çıktıda YOK: {t!r}")
    if "TAMAM DEĞİL" not in r["err"]:
        sorun.append("stderr'de 'TAMAM DEĞİL' yok")
    if "[OK] " in r["out"].split("=== Sonuç ===")[-1].replace("[OK]  ", ""):
        sorun.append("eksik adımda OK basıldı")
    return sorun


def v_L2(tmp, betik, kit):
    r = _canli(tmp, betik, kit, "eksik", "rfc")
    return _eksik_vektoru(r, ["metin havuzu EKSİK/FARKLI (M07)"]), r


def v_L3(tmp, betik, kit):
    r = _canli(tmp, betik, kit, "esit", "normal")
    return _eksik_vektoru(r, ["RFC DEĞİL (processingType='normal'"]), r


def v_L4(tmp, betik, kit):
    r = _canli(tmp, betik, kit, "hata", "hata")
    return _eksik_vektoru(r, ["metin havuzu ÖLÇÜLEMEDİ", "RFC DEĞİL (processingType=None"]), r


def v_L5(tmp, betik, kit):
    r = _canli(tmp, betik, kit, "bos", "rfc")
    return _eksik_vektoru(r, ["metin havuzu EKSİK/FARKLI (M01, M02"]), r


def v_L6(tmp, betik, kit):
    r = _canli(tmp, betik, kit, "esit", "rfc", kaynak="proje")
    tr, pk = "TRK900001", "ZSD000_CLC"
    turler = [c[0] for c in (r["cagri"] or [])]
    sorun = [] if r["rc"] == 0 else [f"rc {r['rc']} ≠ 0"]
    if turler != ["cds", "activate", "fugr", "fm", "fm_src", "create_object", "push"]:
        sorun.append(f"proje dalı çağrıları değişti: {turler}")
    elif r["cagri"][2] != ["fugr", "ZSD000_FG_SCREEN_GEN", "Ekran + GUI Status Ureteci (FUGR)", pk, tr]:
        sorun.append(f"proje dalı FG açıklaması değişti: {r['cagri'][2]}")
    if "Processing Type = Remote-Enabled Module" not in r["out"]:
        sorun.append("proje dalının SE37 hatırlatması yok")
    return sorun, r


def v_L7(tmp, betik, kit):
    """FM aktivasyon hükmü YOK (kütüphane success False) → çekirdek dalı FAIL (rc 1), OK basılmaz."""
    r = _canli(tmp, betik, kit, "esit", "rfc", aktivasyon="yok")
    sorun = [] if r["rc"] == 1 else [f"rc {r['rc']} ≠ 1"]
    if f"[FAIL] {FM}" not in r["out"]:
        sorun.append("FM satırı [FAIL] değil")
    if "kurulum TAMAM" in r["out"]:
        sorun.append("aktivasyonsuz FM'de TAMAM basıldı")
    return sorun, r


def v_L8(tmp, betik, kit):
    """FM SAP'de VAR → DUR rc 4 + HİÇ yazım yok; --uzerine-yaz yazar; varlık okunamazsa DUR."""
    sorun = []
    r = _canli(tmp, betik, kit, "esit", "rfc", fm_var=True)
    if r["rc"] != 4 or "zaten var" not in r["err"]:
        sorun.append(f"FM varken DUR yok: rc {r['rc']} {r['err'][-150:]!r}")
    if _yazimlar(r):
        sorun.append(f"FM varken yazım yapıldı: {_yazimlar(r)[:3]}")
    t2 = Path(tempfile.mkdtemp(dir=tmp))
    r2 = _canli(t2, betik, kit, "esit", "rfc", ek=["--uzerine-yaz"], fm_var=True)
    if r2["rc"] != 0 or not any(c[0] == "fm_src" for c in _yazimlar(r2)):
        sorun.append(f"--uzerine-yaz ile yazılmadı: rc {r2['rc']}")
    t3 = Path(tempfile.mkdtemp(dir=tmp))
    r3 = _canli(t3, betik, kit, "esit", "rfc", fm_var="hata")
    if r3["rc"] != 4 or "ÖLÇÜLEMEDİ" not in r3["err"] or _yazimlar(r3):
        sorun.append(f"varlık okunamazken DUR yok / yazım var: rc {r3['rc']} yazım={len(_yazimlar(r3))}")
    for rr in (r2, r3):
        r["kacak"] = r.get("kacak", []) + rr.get("kacak", [])
    return sorun, r


def v_L9(tmp, betik, kit):
    """--tt-field-aciklama hem planda hem tablo tipi yazımında; öneri işareti kalkar."""
    metin = "Ekran ureteci: dynpro alanlari (kullanici)"
    r = _canli(tmp, betik, kit, "esit", "rfc", ek=["--tt-field-aciklama", metin])
    sorun = [] if r["rc"] == 0 else [f"rc {r['rc']}"]
    if f"ZSD000_TT_SCREEN_FIELD  — {metin}\n" not in r["out"]:
        sorun.append("planda kullanıcı açıklaması yok / öneri işareti duruyor")
    tt = [c for c in (r["cagri"] or []) if c[:2] == ["tabletype", "ZSD000_TT_SCREEN_FIELD"]]
    if not tt or tt[0][3] != metin:
        sorun.append(f"yazımda açıklama farklı: {tt}")
    return sorun, r


def v_L10(tmp, betik, kit):
    """--dogrula SALT-OKUR: yazım 0; tam → rc 0; eksik obje / etkin olmayan FM → rc 3."""
    sorun = []
    pr = _proje(tmp, paket=False)
    r = _kos(tmp, betik, kit, pr, ["--kaynak", "cekirdek", "--dogrula"],
             sahte={"metin": "esit", "rfc": "rfc", "fm_var": True, "hepsi_var": True})
    if r["rc"] != 0 or "kurulum TAMAM" not in r["out"]:
        sorun.append(f"tam kurulumda doğrulama rc {r['rc']}")
    if not any(c[0] == "GET" and "inactiveobjects" in c[1] for c in (r["cagri"] or [])):
        sorun.append("etkin olmayan nesne listesi okunmadı")
    t2 = Path(tempfile.mkdtemp(dir=tmp))
    r2 = _kos(t2, betik, kit, _proje(t2, paket=False), ["--kaynak", "cekirdek", "--dogrula"],
              sahte={"metin": "esit", "rfc": "rfc", "fm_var": True, "hepsi_var": True,
                     "yok": ["ZSD000_TT_SCREEN_FIELD"], "inaktif": FM})
    if r2["rc"] != 3 or "ZSD000_TT_SCREEN_FIELD SAP'de YOK" not in r2["out"] \
            or "etkin olmayan sürümü bekleyen nesne var: " + FM not in r2["out"]:
        sorun.append(f"eksik/etkin değil yakalanmadı: rc {r2['rc']}")
    for rr in (r, r2):
        if _yazimlar(rr):
            sorun.append(f"--dogrula YAZDI: {_yazimlar(rr)[:3]}")
    r["kacak"] = r.get("kacak", []) + r2.get("kacak", [])
    return sorun, r


def v_L11(tmp, betik, kit):
    """Dil DUR'u GERÇEK koşuda da (yalnız dry-run değil): EN proje → rc 4, SAP'ye hiç gidilmez."""
    pr = _proje(tmp, fm=False, dil="EN")
    r = _kos(tmp, betik, kit, pr, ["--kaynak", "cekirdek", "--package", "ZSD000_TEST",
                                   "--transport", "TRK900001"], sahte={"metin": "esit", "rfc": "rfc"})
    sorun = [] if r["rc"] == 4 and "YALNIZ TR" in r["err"] else [f"gerçek koşuda dil DUR yok: rc {r['rc']}"]
    if r["cagri"]:
        sorun.append(f"dil DUR'undan önce SAP çağrısı: {r['cagri'][:3]}")
    return sorun, r


def _akt_vektoru(tmp, betik, kit, ad):
    r = _canli(tmp, betik, kit, "esit", "rfc", akt_yok=[ad])
    sorun = [] if r["rc"] == 1 else [f"rc {r['rc']} ≠ 1"]
    if f"[FAIL] {ad}" not in r["out"]:
        sorun.append(f"{ad} aktivasyonu başarısızken [FAIL] yok")
    if "kurulum TAMAM" in r["out"]:
        sorun.append("aktivasyonsuz objede TAMAM basıldı")
    return sorun, r


def v_L12(tmp, betik, kit):
    """Yapı aktivasyon hükmü False → FAIL (yutulmaz)."""
    return _akt_vektoru(tmp, betik, kit, "ZSD000_S_SCREEN_FIELD")


def v_L13(tmp, betik, kit):
    """Tablo tipi aktivasyon hükmü False → FAIL (create True dönse de)."""
    return _akt_vektoru(tmp, betik, kit, "ZSD000_TT_SCREEN_FIELD")


def v_L14(tmp, betik, kit):
    """Gerçek koşuda --package zorunlu: yoksa rc 1 ve HİÇ SAP çağrısı yok."""
    pr = _proje(tmp, fm=False)
    r = _kos(tmp, betik, kit, pr, ["--kaynak", "cekirdek", "--transport", "TRK900001"],
             sahte={"metin": "esit", "rfc": "rfc"})
    sorun = [] if r["rc"] == 1 and "--package" in r["err"] else [f"--package yokken rc {r['rc']}"]
    if r["cagri"]:
        sorun.append(f"--package yokken SAP çağrısı: {r['cagri'][:3]}")
    return sorun, r


def v_L15(tmp, betik, kit):
    """Kit objesinden biri (yapı / FG) önceden VAR → DUR rc 4 + yazım 0; okunamazsa da DUR."""
    sorun = []
    rr = []
    for i, sahte_ek in enumerate(({"var": ["ZSD000_S_SCREEN_BUTTON"]}, {"var": ["ZSD000_FG_SCREEN_GEN"]},
                                  {"var_hata": ["ZSD000_TT_SCREEN_BUTTON"]})):
        ti = Path(tempfile.mkdtemp(dir=tmp))
        r = _canli(ti, betik, kit, "esit", "rfc", **sahte_ek)
        rr.append(r)
        ad = (sahte_ek.get("var") or sahte_ek.get("var_hata"))[0]
        if r["rc"] != 4 or ad not in r["err"] or "[DUR]" not in r["err"]:
            sorun.append(f"{sahte_ek}: DUR yok (rc {r['rc']})")
        if _yazimlar(r):
            sorun.append(f"{sahte_ek}: yazım yapıldı {_yazimlar(r)[:2]}")
    r = rr[0]
    for x in rr[1:]:
        r["kacak"] = r.get("kacak", []) + x.get("kacak", [])
    return sorun, r


def v_L16(tmp, betik, kit):
    """FG yaratılamadı (create False, önceden yok) → [FAIL] FG, rc 1 — [OK] basılmaz."""
    r = _canli(tmp, betik, kit, "esit", "rfc", fg_red=True)
    sorun = [] if r["rc"] == 1 else [f"rc {r['rc']} ≠ 1"]
    if "[FAIL] ZSD000_FG_SCREEN_GEN" not in r["out"]:
        sorun.append("FG create False iken [FAIL] yok")
    return sorun, r


def v_L17(tmp, betik, kit):
    """--uzerine-yaz + FG ve TT önceden var → ikisine de create çağrısı YOK, çıktı "önceden vardı";
    yapı ve FM yine yazılır, rc 0 (sahte create "zaten var"da True döner — 405 sözleşmesi)."""
    fg, tt = "ZSD000_FG_SCREEN_GEN", "ZSD000_TT_SCREEN_FIELD"
    r = _canli(tmp, betik, kit, "esit", "rfc", ek=["--uzerine-yaz"], var=[fg, tt])
    sorun = [] if r["rc"] == 0 else [f"rc {r['rc']} ≠ 0"]
    cg = r["cagri"] or []
    if any(c[0] == "fugr" for c in cg):
        sorun.append("önceden var olan FG için create_function_group çağrıldı")
    if any(c[:2] == ["tabletype", tt] for c in cg):
        sorun.append("önceden var olan TT için create_table_type çağrıldı")
    for ad in (fg, tt):
        if not re.search(rf"\[OK\]\s+{ad}\s.*önceden vardı", r["out"]):
            sorun.append(f"{ad}: 'önceden vardı' satırı yok")
    if not any(c[0] == "fm_src" for c in cg):
        sorun.append("--uzerine-yaz ile FM yazılmadı")
    return sorun, r


def v_D12(tmp, betik, kit):
    """--dogrula + --dry-run birlikte → argparse rc 2."""
    r = _kos(tmp, betik, kit, _proje(tmp, paket=False), ["--kaynak", "cekirdek", "--dogrula", "--dry-run"])
    sorun = [] if r["rc"] == 2 and "birlikte verilemez" in r["err"] else [f"rc {r['rc']}"]
    return sorun, r


def _plan_adlari(out: str) -> list:
    return [m.group(2) for m in re.finditer(r"^  \[\s*(yapi|ttyp|fugr|fm|cds|program)\] (\S+)  —",
                                             out, re.M)]


def _yazim_adlari(r) -> list:
    adlar = []
    for c in _yazimlar(r):
        ad = c[2] if c[0] == "create_object" else c[1]
        if c[0] != "activate" and ad not in adlar:
            adlar.append(ad)
    return adlar


def v_D8(tmp, betik, kit):
    """Çekirdek: dry-run plan satırları == gerçek koşunun yazdığı objeler (sıra dahil)."""
    pr = _proje(tmp)
    d = _kos(tmp, betik, kit, pr, ["--kaynak", "cekirdek", "--package", "ZSD000_TEST", "--dry-run"])
    t2 = Path(tempfile.mkdtemp(dir=tmp))
    r = _canli(t2, betik, kit, "esit", "rfc")
    plan, yazim = _plan_adlari(d["out"]), _yazim_adlari(r)
    sorun = [] if plan and plan == yazim else [f"plan {plan} ≠ yazım {yazim}"]
    d["kacak"] = d.get("kacak", []) + r.get("kacak", [])
    return sorun, d


def v_D9(tmp, betik, kit):
    """Proje: plan satırları == yazımlar; tek fark FM'in grubu (plan satırı yok, eski çıktı)."""
    pr = _proje(tmp)
    d = _kos(tmp, betik, kit, pr, ["--dry-run"])
    t2 = Path(tempfile.mkdtemp(dir=tmp))
    r = _canli(t2, betik, kit, "esit", "rfc", kaynak="proje")
    plan = _plan_adlari(d["out"])
    yazim = [a for a in _yazim_adlari(r) if a != FM.replace("_FM_", "_FG_")]
    sorun = [] if plan and plan == yazim else [f"plan {plan} ≠ yazım {yazim}"]
    d["kacak"] = d.get("kacak", []) + r.get("kacak", [])
    return sorun, d


def v_D10(tmp, betik, kit):
    """master_language TR değil / yok → DUR rc 4; --tr-metin-kabul ile plan rc 0."""
    sorun = []
    for i, dil in enumerate(("EN", None)):
        ti = Path(tempfile.mkdtemp(dir=tmp))
        r = _kos(ti, betik, kit, _proje(ti, paket=False, dil=dil), ["--kaynak", "cekirdek", "--dry-run"])
        if r["rc"] != 4 or "[DUR]" not in r["err"] or "YALNIZ TR" not in r["err"]:
            sorun.append(f"dil={dil}: DUR yok (rc {r['rc']})")
    ti = Path(tempfile.mkdtemp(dir=tmp))
    r = _kos(ti, betik, kit, _proje(ti, paket=False, dil="EN"),
             ["--kaynak", "cekirdek", "--dry-run", "--tr-metin-kabul"])
    if r["rc"] != 0:
        sorun.append(f"--tr-metin-kabul ile rc {r['rc']}")
    return sorun, r


def v_D11(tmp, betik, kit):
    """Çekirdek bayrakları proje kipinde sessizce yok sayılmaz → argparse rc 2."""
    sorun = []
    for b in (["--dogrula"], ["--uzerine-yaz"], ["--tr-metin-kabul"], ["--tt-field-aciklama", "x"]):
        ti = Path(tempfile.mkdtemp(dir=tmp))
        r = _kos(ti, betik, kit, _proje(ti), ["--dry-run"] + b)
        if r["rc"] != 2 or "yalnız --kaynak cekirdek" not in r["err"]:
            sorun.append(f"{b[0]}: rc {r['rc']}")
    return sorun, r


def _modul(betik: Path):
    """Betik (taban ya da mutant) modül olarak — yalnız saf fonksiyonlar için (SAP'siz)."""
    sys.path.insert(0, str(REPO / "scripts"))
    ns = {"__name__": "dcp_modul", "__file__": str(SCRIPT)}
    exec(compile(betik.read_text(encoding="utf-8"), str(SCRIPT), "exec"), ns)
    return ns


def v_S1(tmp, betik, kit):
    man = json.loads((kit / "kurulum.json").read_text(encoding="utf-8"))
    objeler = man["objeler"]
    sorun = []
    if [o["tur"] for o in objeler] != BEKLENEN_SIRA:
        sorun.append(f"manifest sırası {[o['tur'] for o in objeler]}")
    yapilar = []
    for o in objeler:
        if o.get("dosya") and not (kit / o["dosya"]).is_file():
            sorun.append(f"dosya yok: {o['dosya']}")
        if o["tur"] == "structure":
            yapilar.append(o["ad"])
        if o["tur"] == "tabletype" and o["satir_tipi"] not in yapilar:
            sorun.append(f"{o['ad']} satır tipi {o['satir_tipi']} kendinden ÖNCE kurulmuyor")
    readme = (kit / "README.md").read_text(encoding="utf-8") if (kit / "README.md").is_file() else ""
    for o in objeler:
        if o["ad"] not in readme:
            sorun.append(f"README'de anılmıyor: {o['ad']}")
    for dosya in ("LZSD000_FG_SCREEN_GENTOP.abap", "SAPLZSD000_FG_SCREEN_GEN.abap"):
        if not (kit / dosya).is_file():
            sorun.append(f"dosya yok: {dosya}")
    return sorun, None


def v_S2(tmp, betik, kit):
    """KAHİN: kütüphanenin GERÇEK yapı DDL üretimi ↔ kaynak kurulumdan ölçülen DDL."""
    sys.path.insert(0, str(REPO / "scripts"))
    import sap_adt_lib
    ns = _modul(betik)
    sorun = []
    for ad, canli in CANLI_DDL.items():
        kaynak = (kit / f"{ad}.tabl.abap").read_text(encoding="utf-8")
        if _norm(kaynak) != _norm(canli):
            sorun.append(f"{ad}: paket dosyası ölçülen DDL'den farklı")
        try:
            etiket, alanlar = ns["yapi_alanlari"](kaynak, ad)
        except Exception as e:
            sorun.append(f"{ad}: ayrıştırılamadı {e}")
            continue
        yakala = {}

        class _Ot:
            def put(self, url, headers=None, params=None, data=None, timeout=None):
                yakala["ddl"] = data.decode("utf-8")
                return type("R", (), {"status_code": 200, "text": ""})()

        c = object.__new__(sap_adt_lib.SAPADTClient)
        c.csrf_token, c.language, c.url, c.timeout_default = "x", "TR", "http://sahte.invalid", 5
        c.session = _Ot()
        c._retry_request = lambda fn, ad_: type("R", (), {"status_code": 201, "headers": {}, "text": ""})()
        c.lock_object = lambda url, transport=None: "KILIT"
        c.unlock_object = lambda url, h: True
        try:
            c.create_structure(ad, alanlar, etiket, "ZSD000_TEST", transport=None)
        except Exception as e:
            sorun.append(f"{ad}: kütüphane çağrısı koşmadı ({type(e).__name__}: {e})")
            continue
        if _norm(yakala.get("ddl", "")) != _norm(canli):
            sorun.append(f"{ad}: kütüphanenin ürettiği DDL ≠ ölçülen: {yakala.get('ddl', '')[:200]!r}")
    return sorun, None


def v_S3(tmp, betik, kit):
    sys.path.insert(0, str(REPO / "scripts" / "validators"))
    import check_fm_signature_doc_sync as g
    sorun = []
    imza = g.imza_parametreleri((kit / f"{FM}.func.abap").read_text(encoding="utf-8"), FM)
    if imza != CANLI_IMZA:
        sorun.append(f"kopya imzası ölçülenden farklı: +{sorted(imza - CANLI_IMZA)} -{sorted(CANLI_IMZA - imza)}")
    for b in BELGELER:
        bp = g.belge_parametreleri(b.read_text(encoding="utf-8"), FM)
        if bp != imza:
            sorun.append(f"{b.name} FM-IMZA ≠ kopya: +{sorted(bp - imza)} -{sorted(imza - bp)}")
    return sorun, None


def v_S4(tmp, betik, kit):
    ns = _modul(betik)
    fm = (kit / f"{FM}.func.abap").read_text(encoding="utf-8")
    kullanilan = {m.upper() for m in re.findall(r"\btext-(m\d\d)\b", fm, re.I)}
    try:
        havuz = set(ns["metin_havuzu"]((kit / "textpool" / "symbols.txt").read_text(encoding="utf-8")))
    except Exception as e:
        return [f"metin havuzu ayrıştırılamadı: {e}"], None
    sorun = []
    if kullanilan != CANLI_METIN:
        sorun.append(f"FM'in kullandığı metinler ölçülenden farklı: {sorted(kullanilan)}")
    if havuz != kullanilan:
        sorun.append(f"havuz ↔ FM: yalnız-havuzda={sorted(havuz - kullanilan)} "
                     f"yalnız-FM'de={sorted(kullanilan - havuz)}")
    return sorun, None


def v_S5(tmp, betik, kit):
    sorun = []
    for f in sorted(kit.rglob("*")):
        if not f.is_file():
            continue
        metin = f.read_text(encoding="utf-8", errors="replace")
        for d in SIZINTI:
            for m in d.finditer(metin):
                sorun.append(f"{f.name}: sızıntı deseni {m.group(0)!r}")
    return sorun, None


def v_S6(tmp, betik, kit):
    fm = _norm((kit / f"{FM}.func.abap").read_text(encoding="utf-8"))
    sorun = []
    for t in ("c_def_src_prog TYPE scrhprog VALUE 'SAPLKKBL',",
              "c_def_src_status TYPE rsmpe_sta-code VALUE 'STANDARD',",
              "c_sig_src_status TYPE rsmpe_sta-code VALUE 'STATUS_0100',",
              "IF iv_src_prog IS INITIAL. iv_src_prog = c_def_src_prog. IF iv_src_status IS "
              "INITIAL OR iv_src_status = c_sig_src_status. iv_src_status = c_def_src_status. ENDIF. ENDIF.",
              "WHEN iv_src_prog = c_legacy_prog AND iv_src_status = c_legacy_status THEN abap_true",
              "c_legacy_prog TYPE scrhprog VALUE 'SAPLKKBL'",
              "c_legacy_status TYPE rsmpe_sta-code VALUE 'STANDARD'",
              "VALUE(iv_src_status) TYPE rsmpe_sta-code DEFAULT 'STATUS_0100'"):
        if t not in fm:
            sorun.append(f"FM kopyasında YOK: {t!r}")
    return sorun, None


def v_S7(tmp, betik, kit):
    """Kurulum komutu: README + dört belge AYNI kanonik komutu taşır; `--kaynak oto` hiçbir yerde yok."""
    sorun = []
    for b in (kit / "README.md",) + KOMUT_BELGELERI:
        if not b.is_file():
            sorun.append(f"belge yok: {b.name}")
            continue
        m = b.read_text(encoding="utf-8")
        if KANONIK_KOMUT not in m:
            sorun.append(f"{b.name}: kanonik komut yok")
        if "--kaynak oto" in m or "kaynak oto" in m:
            sorun.append(f"{b.name}: '--kaynak oto' kalıntısı")
    secimler = re.findall(r"choices=\(([^)]*)\)", betik.read_text(encoding="utf-8"))
    if not secimler or any('"oto"' in s for s in secimler):
        sorun.append(f"betikte --kaynak seçenekleri okunamadı ya da 'oto' duruyor: {secimler}")
    return sorun, None


VEKTORLER = [("D1", v_D1), ("D2", v_D2), ("D3", v_D3), ("D4", v_D4), ("D5", v_D5), ("D6", v_D6),
             ("D7", v_D7), ("D8", v_D8), ("D9", v_D9), ("D10", v_D10), ("D11", v_D11), ("D12", v_D12),
             ("L1", v_L1), ("L2", v_L2), ("L3", v_L3), ("L4", v_L4), ("L5", v_L5),
             ("L6", v_L6), ("L7", v_L7), ("L8", v_L8), ("L9", v_L9), ("L10", v_L10),
             ("L11", v_L11), ("L12", v_L12), ("L13", v_L13), ("L14", v_L14), ("L15", v_L15), ("L16", v_L16), ("L17", v_L17),
             ("S1", v_S1), ("S2", v_S2), ("S3", v_S3), ("S4", v_S4), ("S5", v_S5),
             ("S6", v_S6), ("S7", v_S7)]

# ══ MUTASYONLAR ═════════════════════════════════════════════════════════════════════════════
# (hedef, çapa, yeni) — hedef "betik" ya da paket içi dosya adı.
MUTASYONLAR = {
    "proje-cikti": ("betik", '        print(f"  [{kind:>7}] {name}  — {desc(name)}")\n    if not plan:',
                    '        print(f"  [{kind:>8}] {name}  — {desc(name)}")\n    if not plan:'),
    "varsayilan": ("betik", 'choices=("proje", "cekirdek"), default="proje"',
                   'choices=("proje", "cekirdek"), default="cekirdek"'),
    "uzerine": ("betik", "    if var and not args.uzerine_yaz:", "    if False:"),
    "varlik-hata": ("betik", "    if olculemeyen:\n", "    if False:\n"),
    "dil": ("betik", 'if dil != "TR" and not args.tr_metin_kabul:', "if False:"),
    "dogrula-yazar": ("betik", "results, eksik = _cekirdek_dogrula(client, plan)",
                      "results, eksik = _cekirdek_kur(client, plan, args.package, args.transport)"),
    "tt-aciklama": ("betik", '        _hedef_aciklama_uygula(plan, "ZSD000_TT_SCREEN_FIELD", args.tt_field_aciklama)\n', ""),
    "bayrak-proje": ("betik", "    if yalniz_cekirdek:\n        ap.error(", "    if False:\n        ap.error("),
    "eksik-yut": ("betik", "    if eksik:\n        print(f\"\\n[EKSİK]", "    if False:\n        print(f\"\\n[EKSİK]"),
    "metin-kiyas": ("betik", '        if okunan != ek["metinler"]:', "        if not okunan:"),
    "rfc": ("betik", 'if deger == "rfc":', "if deger is not None:"),
    "atla": ("betik", 'raise PaketHatasi(f"{beklenen_ad}: ayrıştırılamayan alan satırı: {satir.strip()!r}")',
             "continue"),
    "dosya": ("betik", 'if tur in ("structure", "function_module", "textpool") and (dosya is None or not dosya.is_file()):',
              "if False:"),
    "aktivasyon": ("betik", 'ok = isinstance(res, dict) and res.get("success") is True',
                   'ok = bool(res.get("activation", {}).get("success", True)) if isinstance(res, dict) else True'),
    "kit-sira": ("kurulum.json", '    {"tur": "structure", "ad": "ZSD000_S_SCREEN_BUTTON"',
                 '    {"tur": "function_module", "ad": "ZSD000_FM_SCREEN_GEN", "grup": "ZSD000_FG_SCREEN_GEN",\n'
                 '     "dosya": "ZSD000_FM_SCREEN_GEN.func.abap", "aciklama": "Dynpro ekran + GUI status ureteci (C1, RFC)"},\n'
                 '    {"tur": "structure", "ad": "ZSD000_S_SCREEN_BUTTON"'),
    "kit-ddl": ("ZSD000_S_SCREEN_BUTTON.tabl.abap", "  icon      : icon_d;", "  icon      : icon_x;"),
    "kit-metin": ("textpool/symbols.txt", "\n\n@MaxLength:30\nM07=Menü eklendi; fonksiyon sayısı", ""),
    "kit-imza": (f"{FM}.func.abap", "    VALUE(iv_nav_remap) TYPE", "    VALUE(iv_nav_remapx) TYPE"),
    "kit-sizinti": (f"{FM}.func.abap", "ENDFUNCTION.", "* ornek: " + "Z" + "PM042_P_ORNEK\nENDFUNCTION."),
    "dil-gercek": ("betik", 'if dil != "TR" and not args.tr_metin_kabul:',
                   'if dil != "TR" and not args.tr_metin_kabul and args.dry_run:'),
    "yapi-akt": ("betik", 'ok = bool(ok) and bool(client.activate_object(ad, "structure"))', "ok = bool(ok)"),
    "tt-akt": ("betik", 'ok = bool(ok) and bool(client.activate_object(ad, "tabletype"))', "ok = bool(ok)"),
    "paket-zorunlu": ("betik", "if not args.transport or not args.package:", "if not args.transport:"),
    "on-varlik": ("betik", "                bulundu = client.object_exists(ad, _DOGRULA_TIP[tur][0])",
                  "                bulundu = False"),
    "fg-sonuc": ("betik", "ok = bool(client.create_function_group(ad, aciklama, paket, transport=tr))",
                 "client.create_function_group(ad, aciklama, paket, transport=tr); ok = True"),
    "dogrula-dryrun": ("betik", "        if args.dogrula and args.dry_run:", "        if False:"),
    "onceden-dokunma": ("betik", 'elif tur in ("tabletype", "function_group") and ad in onceden:',
                        "elif False:"),
    "kit-komut": ("README.md", KANONIK_KOMUT, "--kaynak cekirdek --transport <TR>"),
    "kit-donor": (f"{FM}.func.abap", "c_def_src_status TYPE rsmpe_sta-code  VALUE 'STANDARD',",
                  "c_def_src_status TYPE rsmpe_sta-code  VALUE 'STATUS_0100',"),
}
GECERLI_KIP = {"--mutasyon-proje-cikti", "--mutasyon-varsayilan", "--mutasyon-eksik-yut",
               "--mutasyon-metin-kiyas", "--mutasyon-rfc", "--mutasyon-atla", "--mutasyon-dosya",
               "--mutasyon-aktivasyon", "--mutasyon-uzerine", "--mutasyon-varlik-hata",
               "--mutasyon-dil", "--mutasyon-dogrula-yazar", "--mutasyon-tt-aciklama",
               "--mutasyon-bayrak-proje", "--mutasyon-kit-komut", "--mutasyon-dil-gercek",
               "--mutasyon-yapi-akt", "--mutasyon-tt-akt", "--mutasyon-paket-zorunlu",
               "--mutasyon-on-varlik", "--mutasyon-fg-sonuc", "--mutasyon-dogrula-dryrun",
               "--mutasyon-kit-sira", "--mutasyon-kit-ddl", "--mutasyon-kit-metin",
               "--mutasyon-kit-imza", "--mutasyon-kit-sizinti", "--mutasyon-kit-donor",
               "--mutasyon-onceden-dokunma"}
# CORE-07: ölçülen düşen küme (EŞİTLİKLE kıyaslanır).
_BEKLENEN_DUSEN = {
    "proje-cikti": {"D1", "D2"},          # iki vektör de proje dalının birebir çıktısını kıyaslar
    "varsayilan": {"D1", "D2", "D3", "D9", "D11"},   # L6 kaynağı açıkça verir
    "uzerine": {"L8", "L15"},             # FM (L8) + yapı/FG (L15) önceden var
    "varlik-hata": {"L8", "L15"},         # FM okuma hatası (L8) + TT okuma hatası (L15)
    "dil": {"D10", "L11"},                 # tek kontrol hem dry-run hem gerçek koşuyu durdurur
    "dogrula-yazar": {"L10"},
    "tt-aciklama": {"L9"},
    "bayrak-proje": {"D11"},
    "kit-komut": {"S7"},
    "dil-gercek": {"L11"},
    "yapi-akt": {"L1", "L12"},            # L1 tam çağrı dizisi aktivasyon çağrısını da sabitler
    "tt-akt": {"L1", "L13"},
    "paket-zorunlu": {"L14"},
    "on-varlik": {"L1", "L15", "L17"},    # L1 ön-varlık okumalarını da sabitler; L17 ölçülen varlığa dayanır
    "fg-sonuc": {"L16"},
    "onceden-dokunma": {"L17"},
    "dogrula-dryrun": {"D12"},
    "eksik-yut": {"L2", "L3", "L4", "L5", "L10"},   # sonuç yazımı kurulum + --dogrula ortak
    "metin-kiyas": {"L2"},
    "rfc": {"L3"},
    "atla": {"D7"},
    "dosya": {"D6"},
    "aktivasyon": {"L7"},
    "kit-sira": {"D5", "D8", "L1", "S1"},   # plan sırası + plan==yazım + çağrı sırası + manifest
    "kit-ddl": {"S2"},
    "kit-metin": {"L1", "L2", "S4"},   # L1 "7 sembol" · L2 sahte "eksik" havuzu M07 kesimine dayanır
    "kit-imza": {"S3"},
    "kit-sizinti": {"S5"},
    "kit-donor": {"S6"},
}


def _kip_capasi():
    beklenen = {"--mutasyon-" + k for k in MUTASYONLAR}
    if beklenen != GECERLI_KIP or set(_BEKLENEN_DUSEN) != set(MUTASYONLAR):
        print(f"[DURDU] kip beyanı / MUTASYONLAR / _BEKLENEN_DUSEN ayrıştı: "
              f"{sorted(beklenen ^ GECERLI_KIP)} {sorted(set(_BEKLENEN_DUSEN) ^ set(MUTASYONLAR))}",
              file=sys.stderr)
        sys.exit(2)


def _mutant_kur(ad: str, kum: Path) -> tuple:
    hedef, capa, yeni = MUTASYONLAR[ad]
    betik, kit = SCRIPT, KIT_ASIL
    if hedef == "betik":
        yol = SCRIPT
    else:
        kit = kum / "mutkit"
        shutil.copytree(KIT_ASIL, kit)
        yol = kit / hedef
    metin = yol.read_text(encoding="utf-8")
    if metin.count(capa) != 1:
        print(f"[DOGRULANAMADI] mutasyon '{ad}' çapası {metin.count(capa)} kez (1 olmalı) — "
              f"sessiz no-op mutasyon sahte YEŞİL üretirdi.", file=sys.stderr)
        sys.exit(3)
    mutant = metin.replace(capa, yeni, 1)
    if hedef == "betik":
        try:
            compile(mutant, str(SCRIPT), "exec")
        except SyntaxError as e:
            print(f"[DOGRULANAMADI] mutant '{ad}' DERLENMEDİ ({e})", file=sys.stderr)
            sys.exit(3)
        betik = kum / "mut_deploy.py"
        betik.write_text(mutant, encoding="utf-8")
    else:
        yol.write_text(mutant, encoding="utf-8")
    return betik, kit


def main() -> int:
    if len(sys.argv) == 3 and sys.argv[1] == "--surucu":
        return _surucu(sys.argv[2])
    _kip_capasi()
    mut = None
    for a in sys.argv[1:]:
        if not a.startswith("--mutasyon"):
            continue
        if a not in GECERLI_KIP:
            print(f"[KULLANIM] gecersiz mutasyon kipi: {a} — gecerli: {', '.join(sorted(GECERLI_KIP))}",
                  file=sys.stderr)
            return 2
        mut = a[len("--mutasyon-"):]
    kum = Path(tempfile.mkdtemp(prefix="sgk_"))
    try:
        betik, kit = _mutant_kur(mut, kum) if mut else (SCRIPT, KIT_ASIL)
        gecen, dusen = 0, []
        for ad, fn in VEKTORLER:
            tmp = Path(tempfile.mkdtemp(prefix=f"sgk_{ad}_", dir=kum))
            try:
                sorun, r = fn(tmp, betik, kit)
            except Exception as e:
                sorun, r = [f"vektör çöktü: {type(e).__name__}: {e}"], None
            if r is not None:
                if r.get("kacak"):
                    sorun.append(f"YAZMA KALKANI: TEMP dışına yazma girişimi {r['kacak']}")
                if "Traceback" in r.get("err", "") and not sorun:
                    sorun.append("alt süreç Traceback")
            if sorun:
                ek = (r or {}).get("err", "")[-200:]
                dusen.append((ad, "; ".join(sorun)[:500], ek))
            else:
                gecen += 1
    finally:
        shutil.rmtree(kum, ignore_errors=True)

    print(f"screen_gen_kurulum — {gecen}/{len(VEKTORLER)}" + (f" [mutasyon: {mut}]" if mut else ""))
    for ad, sorun, ek in dusen:
        print(f"  DÜŞTÜ: {ad}\n         {sorun}" + (f"\n         stderr: {ek!r}" if ek else ""))
    if mut:
        dusen_k, beklenen_k = {a for a, _s, _e in dusen}, _BEKLENEN_DUSEN[mut]
        if not dusen:
            print(f"  [KORPUS ZAYIF] mutasyona rağmen {gecen}/{len(VEKTORLER)}", file=sys.stderr)
        if dusen_k != beklenen_k:
            print(f"  [SAPMA] {mut}: beklenen={sorted(beklenen_k)} düşen={sorted(dusen_k)} → exit 2")
            return 2
        print(f"  [BEKLENEN] {mut}: düşen küme = beklenen {sorted(beklenen_k)}")
        return 1
    return 0 if not dusen else 1


if __name__ == "__main__":
    raise SystemExit(main())
