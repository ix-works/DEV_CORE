#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""lib_ad_kapisi — nesne YARATAN/YAZAN kütüphane katmanında ADR 0005-A müşteri ad alanı kapısı (reçete B119).

NEDEN
  PR #465 (#453) ad kapısını yalnız push yoluna koydu (`push_object.py` · `SAPClient.push_object` ·
  `SAPClient.push_class_include`). Lib'deki `_validate_object_name` namespace'siz adda yalnız BİÇİM
  denetliyordu (`MARA`, `BAPIRET2` geçiyordu); `create_object` · `create_dataelement` ·
  `create_type_group` · `create_function_group` · `create_function_module` ·
  `set_function_module_source` · `push_class_include` · `lock_object` · `set_object_source` ·
  `delete_object` hiç denetlemiyordu; `sap_client`'ın lib'e delege etmeyen üç metodu ve çıplak
  session'la yazan altı betik de öyle.

KATMANLAR (savunma derinliği — katman başına ayrı vektör + ayrı mutasyon):
  U*  URL → ad çözümü `object_types.yazma_url_adlari` — KAHİN: `get_object_url` / `get_source_url` /
      `get_class_include_url` / `get_fugr_include_url` gidiş-dönüşü + `get_adt_type_from_url` tip eşliği
  K*  URL kararı `object_types.url_ad_alani_hatasi` (karar `push_ad_alani_hatasi`'ya devredilir)
  L*  `SAPADTClient` metotları — red ⇒ SIFIR session olayı (CSRF dahil); kontrol ⇒ session'a varılır
  V*  modül düzeyi `validate_object_name` (üretimde çağıranı yok; tek kaynağa bağlandı)
  S*  `SAPClient` çıplak üç metot + delege eden bir temsilci
  B*  çıplak session'lı altı betik ALT SÜREÇTE (gerçek giriş noktası): red ⇒ exit 2 + istemci KURULMAZ;
      parti kuralı: tek kötü ad ⇒ partinin hiçbir satırı yazılmaz (istemci hiç kurulmaz)

Kullanım:
  python tests/fixtures/lib_ad_kapisi/run.py                 # taban
  python tests/fixtures/lib_ad_kapisi/run.py --mutasyon-<ad> # kipler: KIPLER listesi
Mutasyon çıkışı (CORE-07): 1 = ilan edilen küme TAM (eşitlik) düştü · 2 = SAPMA · 3 = KURULAMADI.
Yazma: yalnız tempfile.mkdtemp() altına; SAP'ye istek YOK (sahte session / sahte istemci).
"""
from __future__ import annotations

import ast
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
_KUM = tempfile.mkdtemp(prefix="lib_ad_kapisi_")
os.environ["CLAUDE_PROJECT_DIR"] = _KUM          # .conn_adt YOK ⇒ namespace kabulü KAPALI (fail-closed)
for _v in ("CLAUDE_CWD", "INIT_CWD", "COPILOT_CWD"):
    os.environ.pop(_v, None)
for _v in [k for k in os.environ if k.startswith("ADT_")]:
    os.environ.pop(_v, None)                     # sahte istemci dışında canlı kimlik ÇÖZÜLMESİN
sys.path.insert(0, str(REPO / "scripts"))

S: list = []


def ekle(ad, kosul, detay=""):
    S.append((ad, bool(kosul), str(detay)[:300]))


class _Dur(RuntimeError):
    pass


class _Yanit:
    def __init__(self, kod=201, metin="", basliklar=None):
        self.status_code = kod
        self.text = metin
        self.content = metin.encode("utf-8")
        self.headers = basliklar or {}
        self.cookies = {}


class _SahteOturum:
    """requests.Session yerine: HER öznitelik erişimi bir SAP olayıdır; çağrı kaydedilir, sıradaki
    yanıt döner, yanıt kalmadıysa akış DURUR."""

    def __init__(self, yanitlar=()):
        object.__setattr__(self, "olaylar", [])
        object.__setattr__(self, "cagrilar", [])
        object.__setattr__(self, "_y", list(yanitlar))

    def __getattr__(self, ad):
        if ad.startswith("__"):
            raise AttributeError(ad)
        self.olaylar.append(ad)

        def _cagri(*a, **k):
            self.cagrilar.append((ad, a, k))
            if self._y:
                return self._y.pop(0)
            raise _Dur("SAHTE_DUR")
        return _cagri


def _lib_istemci(L, yanitlar=()):
    class _LibSahte(L.SAPADTClient):
        def __init__(self, oturum):   # noqa: D401 — bağlantı kurmaz
            self.__dict__.update(session=oturum, url="https://sahte.invalid", csrf_token="T",
                                 debug_enabled=False, user="<SAP_USER>", client="000",
                                 language="TR", _last_lock_effective_transport=None,
                                 max_retries=1, retry_delay=0, timeout=5)

        def __getattr__(self, ad):     # eksik veri özniteliği → None (yalnız sahte kurulum için)
            if ad.startswith("__"):
                raise AttributeError(ad)
            return None
    oturum = _SahteOturum(yanitlar)
    return _LibSahte(oturum), oturum


def _dene(fn, *a, **k):
    eski = sys.stdout
    sys.stdout = io.StringIO()
    try:
        try:
            return fn(*a, **k), None, sys.stdout.getvalue()
        except BaseException as exc:                # noqa: BLE001 — istisna ÖLÇÜLÜR
            return None, exc, sys.stdout.getvalue()
    finally:
        sys.stdout = eski


def _adr_red(exc):
    return exc is not None and type(exc).__name__ == "SAPValidationError" and "ADR 0005-A" in str(exc)


def _lib_red(L, metot, *a, **k):
    c, o = _lib_istemci(L)
    _, exc, _ = _dene(getattr(c, metot), *a, **k)
    return _adr_red(exc) and not o.olaylar, f"exc={exc!r} olaylar={o.olaylar[:4]}"


def _lib_gecer(L, metot, *a, **k):
    c, o = _lib_istemci(L)
    _, exc, _ = _dene(getattr(c, metot), *a, **k)
    return (not _adr_red(exc)) and bool(o.olaylar), f"exc={exc!r} olaylar={o.olaylar[:4]}"


# ── U: URL → ad (KAHİN) ───────────────────────────────────────────────────────────────────────
def bolum_u(OT):
    adlar = ["ZSD001_X", "/NSPC/SD001_X", "MARA"]
    fark, fark_tip, n = [], [], 0
    for tip, bilgi in OT.OBJECT_TYPES.items():
        if not bilgi.get("url_path"):
            continue
        islem = "kilit" if bilgi.get("generic_islemler") else None
        for ad in adlar:
            urller = [OT.get_object_url(ad, tip, islem=islem)]
            if not bilgi.get("islem_ret", {}).get("kaynak") and not bilgi.get("generic_islemler"):
                urller.append(OT.get_source_url(ad, tip))
            for u in urller:
                n += 1
                r = OT.yazma_url_adlari(u)
                if r != [(ad, tip)]:
                    fark.append((u, r))
                if OT.get_adt_type_from_url(u) != OT.OBJECT_TYPES[(r or [("", tip)])[0][1]]["adt_type"]:
                    fark_tip.append(u)
    ekle(f"U1 ⭐ KAHIN get_object_url/get_source_url gidis-donusu ({n} URL) fark 0", n > 40 and not fark, fark[:4])
    ekle("U1b KAHIN get_adt_type_from_url tip esligi fark 0", not fark_tip, fark_tip[:4])
    fark = []
    for tur in OT.CLASS_INCLUDE_TYPES:
        for ad in ("ZCL_SD001_X", "/NSPC/CL_X"):
            r = OT.yazma_url_adlari(OT.get_class_include_url(ad, tur))
            if r != [(ad, "class")]:
                fark.append((tur, ad, r))
    ekle("U2 sinif alt-include URL'i -> ana sinif adi (tum turler)", not fark, fark[:3])
    r = OT.yazma_url_adlari(OT.get_fugr_include_url("ZSD001_FG", "LZSD001_FGF01") + "/source/main")
    ekle("U3 FUGR include -> [grup, include]",
         r == [("ZSD001_FG", "functiongroup"), ("LZSD001_FGF01", "include")], r)
    r = OT.yazma_url_adlari("/sap/bc/adt/functions/groups/zsd001_fg/fmodules/z_sd001_fm/source/main")
    ekle("U3b FM ucu -> [grup, FM]", r == [("ZSD001_FG", "functiongroup"), ("Z_SD001_FM", "function")], r)
    r = OT.yazma_url_adlari("https://sahte.invalid:44300/sap/bc/adt/oo/classes/zcl_x/source/main?lockHandle=A#x")
    ekle("U4 mutlak URL + sorgu + parca -> ad", r == [("ZCL_X", "class")], r)
    bos = ["/sap/bc/adt/bilinmeyen/koleksiyon/zx", "oo/classes/zcl_x", "/sap/bc/adt/", "",
           "/sap/bc/adt/oo/classes//zcl_x", "/sap/bc/adt/functions/groups/zfg/fmodules/",
           "/sap/bc/adt/oo/classes"]
    r = {u: OT.yazma_url_adlari(u) for u in bos}
    ekle("U5 ⭐ cozulemeyen URL -> None (tanınmayan koleksiyon · onek yok · bos parca · adsiz)",
         all(v is None for v in r.values()), r)
    beklenen = {
        "/sap/bc/adt/textelements/programs/zsd001_p": [("ZSD001_P", "program")],
        "/sap/bc/adt/textelements/classes/zcl_sd001_x": [("ZCL_SD001_X", "class")],
        "/sap/bc/adt/textelements/classes/zcl_sd001_x/source/symbols": [("ZCL_SD001_X", "class")],
        "/sap/bc/adt/textelements/classes/%2fnspc%2fcl_x/source/symbols": [("/NSPC/CL_X", "class")],
        "/sap/bc/adt/textelements/functiongroups/zsd001_fg": [("ZSD001_FG", "functiongroup")],
        "/sap/bc/adt/textelements/functiongroups/zsd001_fg/source/symbols": [("ZSD001_FG", "functiongroup")],
        "/sap/bc/adt/ddic/lockobjects/sources/ezsd001_x": [("EZSD001_X", "lock")],
        "/sap/bc/adt/bo/behaviordefinitions/zsd001_i_x/source/main": [("ZSD001_I_X", "behaviordefinition")],
        "/sap/bc/adt/businessservices/bindings/zsd001_ui_x_o2": [("ZSD001_UI_X_O2", "servicebinding")],
        "/sap/bc/adt/behaviorimplementations/zbp_sd001_x": [("ZBP_SD001_X", "class")],
        "/sap/bc/adt/ddic/typegroups/zsd01": [("ZSD01", "typegroup")],
        "/sap/bc/adt/messageclass/zsd001": [("ZSD001", "messageclass")],
        "/sap/bc/adt/ddic/ddlx/sources/zsd001_c_x": [("ZSD001_C_X", "metadataextension")],
    }
    r = {u: OT.yazma_url_adlari(u) for u in beklenen}
    ekle("U6 ek yazma koleksiyonlari ", r == beklenen,
         {u: v for u, v in r.items() if v != beklenen[u]})
    kol = [y.split("/") for y, _ in OT._yazma_koleksiyonlari()]
    cakisan = [("/".join(a), "/".join(b)) for i, a in enumerate(kol) for j, b in enumerate(kol)
               if i != j and b[:len(a)] == a]
    ekle(f"U7 DEGISMEZ: {len(kol)} koleksiyonun hicbiri digerinin parca oneki degil (ilk eslesme = tek eslesme)",
         len(kol) > 20 and not cakisan, cakisan[:4])


_TE = "/sap/bc/adt/textelements/"
_TE_NS = ("classes/%2fnspc%2fcl_x/source/symbols", "functiongroups/%2fnspc%2ffg_x/source/symbols")


_NOKTA_DUZ = ("oo/classes/zcl_x/../cl_std", "textelements/programs/zx/../../classes/cl_std",
              "oo/classes/zcl_x/source/../../cl_std/source/main", "oo/classes/zcl_x/./source/main",
              "oo/classes/zcl_x/..", "functions/groups/zfg/includes/lzfgf01/../../../svim")
_NOKTA_KODLU = ("oo/classes/zcl_x/%2e%2e/cl_std", "oo/classes/zcl_x/.%2E/cl_std", "oo/classes/zcl_x/%252e%252e/cl_std",
                "oo/classes/zcl_x/a%2f..%2f..%2fcl_std", "oo/classes/zcl_x/a\\..\\..\\cl_std",
                "oo/classes/zcl_x/..;a=b/cl_std")


# ── K: URL kararı ─────────────────────────────────────────────────────────────────────────────
def bolum_k(OT, AP):
    h = OT.url_ad_alani_hatasi
    ekle("K1 Z sinif URL'i -> gecer", h("/sap/bc/adt/oo/classes/zcl_x/source/main") is None)
    r = h("/sap/bc/adt/oo/classes/cl_gui_alv_grid") or ""
    ekle("K2 ⭐ standart sinif URL'i -> RED (ADR 0005-A)", "ADR 0005-A" in r and "CL_GUI_ALV_GRID" in r, r)
    ekle("K3 ⭐ standart grubun include'u LSVIMF01 -> RED",
         h("/sap/bc/adt/functions/groups/svim/includes/lsvimf01") is not None)
    ekle("K4 ⭐ standart gruba Z FM -> RED (grup da musteri olmali)",
         h("/sap/bc/adt/functions/groups/v45a/fmodules/z_sd001_x") is not None)
    ekle("K5 Z grubun L-include'u -> gecer (L-grup istisnasi tek kaynaktan)",
         h("/sap/bc/adt/functions/groups/zsd001_fg/includes/lzsd001_fgf01") is None)
    ekle("K6 kilit nesnesi EZ… lockobjects -> gecer (tip 'lock')",
         h("/sap/bc/adt/ddic/lockobjects/sources/ezsd001_x") is None)
    r = h("/sap/bc/adt/bilinmeyen/zx") or ""
    ekle("K7 ⭐ tanınmayan koleksiyon -> RED (fail-closed) + 'cozulemedi'", "cozulemedi" in r, r)
    ekle("K8 bildirimsiz /NSPC/ URL'i -> RED", h("/sap/bc/adt/oo/classes/%2fnspc%2fcl_x") is not None)
    eski = AP.musteri_namespaceleri
    AP.musteri_namespaceleri = lambda root=None: ("/NSPC/",)
    try:
        ekle("K9 bildirilmis /NSPC/ URL'i (%2f kodlu) -> gecer",
             h("/sap/bc/adt/oo/classes/%2fnspc%2fcl_x/source/main") is None)
        r = [h(_TE + y) for y in _TE_NS]
        ekle("K15 bildirilmis /NSPC/ sinif + FG metin havuzu (%2f kodlu) -> gecer", r == [None, None], r)
    finally:
        AP.musteri_namespaceleri = eski
    # ── metin havuzu uclari (DEV_CORE #495): sinif ve fonksiyon grubu koleksiyonu ──
    def adiyla_red(metin, ad):
        # 'cozulemedi' reddi URL'yi basar, adi COZMEZ: ayni imzayla (ADR 0005-A) gelen red yetmez.
        return ("ADR 0005-A" in (metin or "") and "cozulemedi" not in metin
                and re.search(rf"Verilen: {re.escape(ad)}(?:\.| ·)", metin) is not None)
    akt = OT.aktivasyon_ad_alani_hatasi
    alt = ("", "/source/symbols")
    r = [h(_TE + "classes/zcl_sd001_x" + a) for a in alt]
    ekle("K10 ⭐ Z sinif metin havuzu (kok + /source/symbols) -> gecer", r == [None, None], r)
    r = [h(_TE + "classes/cl_gui_alv_grid" + a) for a in alt]
    ekle("K11 ⭐ standart sinif metin havuzu -> ADIYLA RED ('cozulemedi' degil)",
         all(adiyla_red(x, "CL_GUI_ALV_GRID") for x in r), r)
    r = [h(_TE + "functiongroups/zsd001_fg" + a) for a in alt]
    ekle("K12 ⭐ Z fonksiyon grubu metin havuzu (kok + /source/symbols) -> gecer", r == [None, None], r)
    r = [h(_TE + "functiongroups/sugl" + a) for a in alt]
    ekle("K13 ⭐ standart fonksiyon grubu metin havuzu -> ADIYLA RED ('cozulemedi' degil)",
         all(adiyla_red(x, "SUGL") for x in r), r)
    r = [h(_TE + y) for y in _TE_NS]
    ekle("K14 bildirimsiz /NSPC/ sinif + FG metin havuzu -> ADIYLA RED",
         adiyla_red(r[0], "/NSPC/CL_X") and adiyla_red(r[1], "/NSPC/FG_X"), r)
    r = akt("ZCL_SD001_X", _TE + "classes/cl_gui_alv_grid")
    ekle("K16 ⭐ aktivasyon: Z ad + standart SINIF metin havuzu URL'i -> ADIYLA RED (eski: URL cozulmez, ad gecer)",
         adiyla_red(r, "CL_GUI_ALV_GRID"), r)
    r = akt("ZSD001_FG", _TE + "functiongroups/sugl")
    ekle("K17 ⭐ aktivasyon: Z ad + standart FG metin havuzu URL'i -> ADIYLA RED", adiyla_red(r, "SUGL"), r)
    r = [akt("ZCL_SD001_X", _TE + "classes/zcl_sd001_x"), akt("ZSD001_FG", _TE + "functiongroups/zsd001_fg")]
    ekle("K18 KONTROL aktivasyon: Z sinif + Z FG metin havuzu -> gecer", r == [None, None], r)
    # ── `.` / `..` parcasi: istemci adresi istekten once cozer, kapi ilk parcayi gorur ──
    def nokta_red(metin):
        return "ADR 0005-A" in (metin or "") and "'.' / '..' parcasi" in metin
    kok = "/sap/bc/adt/"
    r = {u: h(kok + u) for u in _NOKTA_DUZ}
    ekle("K19 ⭐ `.`/`..` parcali yazma URL'i -> RED", all(nokta_red(x) for x in r.values()), r)
    r = {u: h(kok + u) for u in _NOKTA_KODLU}
    ekle("K19k ⭐ kodlu / ters bolulu / `;` ekli nokta parcasi -> RED", all(nokta_red(x) for x in r.values()), r)
    r = {u: akt("ZCL_SD001_X", kok + u) for u in _NOKTA_DUZ + _NOKTA_KODLU + ("oo/classes/cl_std/..",)}
    ekle("K20 ⭐ aktivasyon: Z ad + nokta parcali URL -> RED (ad denetimine DUSMEZ)",
         all(nokta_red(x) for x in r.values()), r)
    import requests
    cozulen = [requests.Request("GET", "https://sahte.invalid" + kok + u).prepare().path_url for u in _NOKTA_DUZ[:3]]
    ekle("K21 KAHIN requests `..`'yi istekten once cozer (kusurun on kosulu)",
         cozulen == [kok + "oo/classes/cl_std", kok + "textelements/classes/cl_std",
                     kok + "oo/classes/cl_std/source/main"], cozulen)
    duz = ("oo/classes/zcl_x/source/main?a=x/../b", "oo/classes/zcl_x#x/../y", "programs/programs/z..x",
           "oo/classes/zcl_x/includes/implementations/m.x")
    r = {u: h(kok + u) for u in duz}
    ekle("K22 KONTROL sorguda / parcada / adin icinde nokta -> nokta reddi YOK",
         not any(nokta_red(x) for x in r.values()), r)


# ── L: SAPADTClient ───────────────────────────────────────────────────────────────────────────
_PKG = "ZSD001_CLC"
_PP = "/sap/bc/adt/packages/zsd001_clc"


def bolum_l(L):
    ok, d = _lib_red(L, "create_object", "CLAS/OC", "CL_GUI_ALV_GRID", _PKG, "d", _PP)
    ekle("L1 ⭐ create_object standart sinif -> RED + 0 olay", ok, d)
    ok, d = _lib_gecer(L, "create_object", "CLAS/OC", "ZCL_SD001_X", _PKG, "d", _PP)
    ekle("L1k KONTROL create_object ZCL_SD001_X -> session'a varilir", ok, d)
    ok, d = _lib_red(L, "create_object", "PROG/I", "LSVIMF01", _PKG, "d", _PP)
    ekle("L2 ⭐ create_object PROG/I standart grup include'u -> RED", ok, d)
    ok, d = _lib_gecer(L, "create_object", "PROG/I", "LZSD001_FGF01", _PKG, "d", _PP)
    ekle("L2k KONTROL create_object PROG/I LZSD001_FGF01 -> gecer (L-grup istisnasi)", ok, d)
    ok, d = _lib_red(L, "create_dataelement", "MATNR", "CHAR40", "d", _PKG)
    ekle("L3 ⭐ create_dataelement MATNR -> RED", ok, d)
    ok, d = _lib_gecer(L, "create_dataelement", "ZSD001_E_X", "CHAR40", "d", _PKG)
    ekle("L3k KONTROL create_dataelement Z -> gecer", ok, d)
    tablo = [
        ("L4a", "create_domain", ("MATNR", "CHAR", 10, "d", _PKG), ("ZSD001_D_X", "CHAR", 10, "d", _PKG), {}),
        ("L4b", "create_structure", ("BAPIRET2", [{"name": "A", "type": "char10"}], "d", _PKG),
         ("ZSD001_S_X", [{"name": "A", "type": "char10"}], "d", _PKG), {}),
        ("L4c", "create_table", ("MARA", "d", _PKG), ("ZSD001_T_X", "d", _PKG, [{"name": "ID", "type": "char10", "key": True}]), {}),
        ("L4d", "create_cds_view", ("I_PRODUCT", "define view entity I_PRODUCT as select from mara { key matnr }", "d", _PKG),
         ("ZSD001_I_X", "define view entity ZSD001_I_X as select from mara { key matnr }", "d", _PKG), {}),
        ("L4e", "create_metadata_extension", ("C_PRODUCT", "x", "d", _PKG), ("ZSD001_C_X", "x", "d", _PKG), {}),
        ("L4f", "create_access_control", ("I_PRODUCT", "x", "d", _PKG), ("ZSD001_I_X", "x", "d", _PKG), {}),
        ("L4g", "create_behavior_definition", ("I_PRODUCTTP", "I_PRODUCTTP", "managed", _PKG),
         ("ZSD001_I_X", "ZSD001_I_X", "managed", _PKG), {}),
        ("L4h", "create_behavior_implementation", ("BP_PRODUCT", "I_PRODUCTTP", _PKG),
         ("ZBP_SD001_X", "ZSD001_I_X", _PKG), {}),
    ]
    kontrol = []
    for vid, metot, red_a, gec_a, kw in tablo:
        ok, d = _lib_red(L, metot, *red_a, **kw)
        ekle(f"{vid} ⭐ {metot} standart ad {red_a[0]} -> RED (_validate_object_name) + 0 olay", ok, d)
        ok, d = _lib_gecer(L, metot, *gec_a, **kw)
        if not ok:
            kontrol.append((metot, d))
    ekle("L4k KONTROL 8 _validate_object_name cagirani Z adla -> session'a varilir", not kontrol, kontrol[:2])
    ok, d = _lib_gecer(L, "create_table", "ZSD001_T_X", "d", _PKG, ref_structure="BAPIRET2")
    ekle("L5 ⭐ KONTROL create_table ref_structure=BAPIRET2 (baslvuru, G6) -> RED DEGIL", ok, d)
    ok, d = _lib_red(L, "create_type_group", "ABAP", "", "d", _PKG, transport="<TR>")
    ekle("L6 ⭐ create_type_group ABAP -> RED", ok, d)
    ok, d = _lib_gecer(L, "create_type_group", "ZSD01", "", "d", _PKG, transport="<TR>")
    ekle("L6k KONTROL create_type_group ZSD01 -> gecer", ok, d)
    ok, d = _lib_red(L, "create_function_group", "V45A", "d", _PKG, transport="<TR>")
    ekle("L7 ⭐ create_function_group V45A -> RED", ok, d)
    ok, d = _lib_gecer(L, "create_function_group", "ZSD001_FG", "d", _PKG, transport="<TR>")
    ekle("L7k KONTROL create_function_group Z -> gecer", ok, d)
    ok, d = _lib_red(L, "create_function_module", "Z_SD001_X", "V45A", "d", transport="<TR>")
    ekle("L8 ⭐ create_function_module standart gruba Z FM -> RED (grup)", ok, d)
    ok, d = _lib_red(L, "create_function_module", "BAPI_X", "ZSD001_FG", "d", transport="<TR>")
    ekle("L8b ⭐ create_function_module Z gruba standart ad -> RED (ad)", ok, d)
    ok, d = _lib_gecer(L, "create_function_module", "Z_SD001_X", "ZSD001_FG", "d", transport="<TR>")
    ekle("L8k KONTROL create_function_module Z_SD001_X/ZSD001_FG -> gecer", ok, d)
    ok, d = _lib_red(L, "set_function_module_source", "Z_SD001_X", "V45A", "x", transport="<TR>")
    ekle("L9 ⭐ set_function_module_source standart grup -> RED (kilit ham POST'tan once)", ok, d)
    ok, d = _lib_red(L, "set_function_module_source", "BAPI_X", "ZSD001_FG", "x", transport="<TR>")
    ekle("L9b ⭐ set_function_module_source standart FM adi -> RED", ok, d)
    ok, d = _lib_gecer(L, "set_function_module_source", "Z_SD001_X", "ZSD001_FG", "x", transport="<TR>")
    ekle("L9k KONTROL set_function_module_source Z -> gecer", ok, d)
    ok, d = _lib_red(L, "push_class_include", "CL_GUI_ALV_GRID", "ccimp", "x", transport="<TR>")
    ekle("L10 ⭐ lib push_class_include standart sinif -> RED", ok, d)
    ok, d = _lib_gecer(L, "push_class_include", "ZCL_SD001_X", "ccimp", "x", transport="<TR>")
    ekle("L10k KONTROL lib push_class_include Z -> gecer", ok, d)
    ok, d = _lib_red(L, "lock_object", "/sap/bc/adt/oo/classes/cl_gui_alv_grid", transport="<TR>")
    ekle("L11 ⭐ lock_object standart sinif URL'i -> RED + 0 olay", ok, d)
    ok, d = _lib_gecer(L, "lock_object", "/sap/bc/adt/oo/classes/zcl_sd001_yok", transport="<TR>")
    ekle("L11k KONTROL lock_object VAR OLMAYAN Z nesnesi -> gecer (varlik sorgusu yok)", ok, d)
    ok, d = _lib_gecer(L, "lock_object", _TE + "classes/zcl_sd001_x", transport="<TR>")
    ekle("L18 ⭐ KONTROL lock_object Z sinif metin havuzu -> session'a varilir (DEV_CORE #495)", ok, d)
    ok, d = _lib_gecer(L, "lock_object", _TE + "functiongroups/zsd001_fg", transport="<TR>")
    ekle("L18f ⭐ KONTROL lock_object Z fonksiyon grubu metin havuzu -> session'a varilir", ok, d)
    ok, d = _lib_red(L, "lock_object", "/sap/bc/adt/bilinmeyen/zx", transport="<TR>")
    ekle("L11b lock_object tanınmayan koleksiyon -> RED (fail-closed)", ok, d)
    nok = "/sap/bc/adt/oo/classes/zcl_sd001_x/../cl_std"
    ok, d = _lib_red(L, "delete_object", nok, "H", transport="<TR>")
    ekle("L19 ⭐ delete_object `..` parcali URL -> RED + 0 olay", ok, d)
    ok, d = _lib_red(L, "activate_object", "ZCL_SD001_X", nok)
    ekle("L20 ⭐ activate_object Z ad + `..` parcali URL -> RED + 0 olay", ok, d)
    # Yaratma akisi: create_structure POST 201 -> (nesne SAP'de yeni) lock_object -> kapidan GECER
    c, o = _lib_istemci(L, yanitlar=[_Yanit(201)])
    _, exc, _ = _dene(c.create_structure, "ZSD001_S_YENI", [{"name": "A", "type": "char10"}], "d", _PKG,
                      transport="<TR>")
    kilit = [k for k in o.cagrilar[1:] if "zsd001_s_yeni" in str(k[1:]).lower()]
    ekle("L11y ⭐ KONTROL yaratma akisi: create_structure -> POST sonrasi lock_object kapidan gecer, "
         "kilit istegi SAP'ye gider", len(o.cagrilar) >= 2 and kilit and not _adr_red(exc),
         f"cagri={[(k[0], str(k[1:])[:60]) for k in o.cagrilar]} exc={exc!r}")
    ok, d = _lib_red(L, "lock_object_with_retry", "/sap/bc/adt/oo/classes/cl_gui_alv_grid", transport="<TR>",
                     max_retries=2, retry_delay=0)
    ekle("L14 ⭐ lock_object_with_retry standart URL -> RED dogrudan yukselir, yeniden deneme YOK, 0 olay (PR #466 Ö2)",
         ok, d)
    ok, d = _lib_gecer(L, "lock_object_with_retry", "/sap/bc/adt/oo/classes/zcl_sd001_yok", transport="<TR>",
                       max_retries=2, retry_delay=0)
    ekle("L14k KONTROL lock_object_with_retry Z URL -> session'a varilir", ok, d)
    ok, d = _lib_red(L, "set_object_source", "/sap/bc/adt/programs/programs/rsparam/source/main", "x", "H",
                     transport="<TR>")
    ekle("L12 ⭐ set_object_source standart program -> RED + 0 olay", ok, d)
    ok, d = _lib_gecer(L, "set_object_source", "/sap/bc/adt/programs/programs/zsd001_p", "x", "H",
                       transport="<TR>")
    ekle("L12k KONTROL set_object_source Z -> gecer", ok, d)
    ok, d = _lib_red(L, "delete_object", "/sap/bc/adt/ddic/tables/mara", "H", "<TR>")
    ekle("L13 ⭐ delete_object MARA -> RED + 0 olay", ok, d)
    ok, d = _lib_gecer(L, "delete_object", "/sap/bc/adt/ddic/tables/zsd001_t_x", "H", "<TR>")
    ekle("L13k KONTROL delete_object Z -> gecer", ok, d)
    # ── aktivasyon (kullanıcı kararı 2026-11-30: aktivasyon yazmadır) ──
    _CLS = "/sap/bc/adt/oo/classes/"
    ok, d = _lib_red(L, "activate_object", "CL_GUI_ALV_GRID", _CLS + "cl_gui_alv_grid")
    ekle("L15 ⭐ lib activate_object standart sinif -> RED + 0 olay", ok, d)
    ok, d = _lib_red(L, "activate_object", "ZCL_SD001_X", _CLS + "cl_gui_alv_grid")
    ekle("L15u ⭐ lib activate_object Z ad + URL'den cozulen standart ad -> RED", ok, d)
    ok, d = _lib_red(L, "activate_object", "CL_GUI_ALV_GRID", _CLS + "zcl_sd001_x")
    ekle("L15n ⭐ lib activate_object standart ad + Z URL (govde adtcore:name tasir) -> RED", ok, d)
    ok, d = _lib_gecer(L, "activate_object", "ZCL_SD001_X", _CLS + "zcl_sd001_x")
    ekle("L15k KONTROL lib activate_object Z -> session'a varilir", ok, d)
    ok, d = _lib_gecer(L, "activate_object", "EZSD001_X", "/sap/bc/adt/ddic/lockobjects/sources/ezsd001_x")
    ekle("L15e KONTROL lib activate_object kilit EZ… (URL'nin tipiyle) -> gecer", ok, d)
    ok, d = _lib_red(L, "activate_object", "CL_GUI_ALV_GRID", "bimpl")
    ekle("L15c ⭐ lib activate_object URL cozulemez + standart ad -> ad tipsiz denetlenir, RED", ok, d)
    ok, d = _lib_gecer(L, "activate_object", "ZBP_SD001_X", "bimpl")
    ekle("L15b KONTROL lib activate_object URL yerine tip belirteci (create_behavior_implementation) -> ad tipsiz, gecer",
         ok, d)
    from utils import ad_politikasi as AP
    eski = AP.musteri_namespaceleri
    AP.musteri_namespaceleri = lambda root=None: ("/NSPC/",)
    try:
        ok, d = _lib_gecer(L, "activate_object", "/NSPC/CL_SD001_X", _CLS + "%2fnspc%2fcl_sd001_x")
    finally:
        AP.musteri_namespaceleri = eski
    ekle("L15s KONTROL lib activate_object bildirilmis /NSPC/ -> gecer", ok, d)
    # Toplu faz: faz-1 yanıtı SAP'nin inaktif listesi (ioc) — biri standart ⇒ toplu POST GİTMEZ
    def _ioc(*refler):
        g = "".join('<ioc:entry><ioc:object><ioc:ref adtcore:uri="%s" adtcore:type="%s" adtcore:name="%s"/>'
                    '</ioc:object></ioc:entry>' % r for r in refler)
        return ('<?xml version="1.0" encoding="utf-8"?><ioc:inactiveObjects xmlns:ioc="http://www.sap.com/'
                'abapxml/inactiveCtsObjects" xmlns:adtcore="http://www.sap.com/adt/core">' + g +
                '</ioc:inactiveObjects>')
    _met = (_CLS + "zcl_sd001_x/source/main#type=CLAS%2FOM;name=HESAPLA", "CLAS/OM", "HESAPLA")
    c, o = _lib_istemci(L, yanitlar=[_Yanit(200, _ioc((_CLS + "zcl_sd001_x", "CLAS/OC", "ZCL_SD001_X"), _met,
                                                        (_CLS + "cl_gui_alv_grid", "CLAS/OC", "CL_GUI_ALV_GRID")))])
    _, exc, _ = _dene(c.activate_object, "ZCL_SD001_X", _CLS + "zcl_sd001_x")
    ekle("L16 ⭐ toplu faz: inaktif listede standart sinif -> RED, yalniz faz-1 gitti (toplu POST YOK)",
         _adr_red(exc) and len(o.cagrilar) == 1, f"exc={exc!r} cagri={len(o.cagrilar)}")
    c, o = _lib_istemci(L, yanitlar=[_Yanit(200, _ioc((_CLS + "zcl_sd001_x", "CLAS/OC", "ZCL_SD001_X"), _met))])
    _, exc, _ = _dene(c.activate_object, "ZCL_SD001_X", _CLS + "zcl_sd001_x")
    ekle("L16k KONTROL toplu faz: hepsi Z (metot alt nesnesi name=HESAPLA — Z/Y ile baslamaz) -> toplu POST gider",
         not _adr_red(exc) and len(o.cagrilar) >= 2, f"exc={exc!r} cagri={len(o.cagrilar)}")
    ok, d = _lib_red(L, "syntax_check_via_activation", "CL_GUI_ALV_GRID", _CLS + "cl_gui_alv_grid")
    ekle("L17 ⭐ lib syntax_check_via_activation (temiz surumu AKTIVE eder) standart -> RED + 0 olay", ok, d)
    ok, d = _lib_gecer(L, "syntax_check_via_activation", "ZCL_SD001_X", _CLS + "zcl_sd001_x")
    ekle("L17k KONTROL lib syntax_check_via_activation Z -> session'a varilir", ok, d)


# ── V: modül düzeyi validate_object_name ──────────────────────────────────────────────────────
def bolum_v(L):
    def red(*a):
        try:
            L.validate_object_name(*a)
            return False
        except L.SAPValidationError:
            return True
    ekle("V1 ⭐ validate_object_name SAP_CL_X class -> RED (eski: '_CL_' musteri kontrolunden once True)",
         red("SAP_CL_X", "class"))
    ekle("V2 KONTROL ZSD001_CL_X class + ZSD001_X program -> gecer",
         not red("ZSD001_CL_X", "class") and not red("ZSD001_X", "program"))
    ekle("V3 MARA program -> RED", red("MARA", "program"))


# ── S: SAPClient ──────────────────────────────────────────────────────────────────────────────
class _SahteAdt:
    """Her öznitelik erişimi bir SAP olayıdır (B115 deseni)."""

    def __init__(self):
        object.__setattr__(self, "olaylar", [])

    def __getattr__(self, ad):
        if ad.startswith("__"):
            raise AttributeError(ad)
        self.olaylar.append(ad)
        if ad in ("url",):
            return "https://sahte.invalid"

        def _cagri(*a, **k):
            raise _Dur("SAHTE_DUR")
        return _cagri


def _sc(SC, adt):
    c = object.__new__(SC.SAPClient)
    c.adt_client = adt
    c.debug_enabled = False
    c.debug_log_path = None
    return c


def bolum_s(SC, L):
    vakalar = [
        ("S1", "create_table_type", ("BAPIRET2_T", "BAPIRET2", "d", _PKG), ("ZSD001_TT_X", "BAPIRET2", "d", _PKG)),
        ("S2", "create_message_class", ("V1", "d", _PKG), ("ZSD001", "d", _PKG)),
        ("S3", "create_lock_object", ("EMARAE", "MARA", "d", _PKG, ["MATNR"]),
         ("EZSD001_X", "ZSD001_T_X", "d", _PKG, ["ID"])),
    ]
    for vid, metot, red_a, gec_a in vakalar:
        adt = _SahteAdt()
        r, exc, log = _dene(getattr(_sc(SC, adt), metot), *red_a, transport="<TR>")
        ekle(f"{vid} ⭐ SAPClient.{metot} standart ad -> False + [BLOCK] + 0 SAP olayi",
             r is False and exc is None and "[BLOCK]" in log and not adt.olaylar,
             f"r={r} exc={exc!r} olaylar={adt.olaylar[:3]}")
        adt = _SahteAdt()
        r, exc, log = _dene(getattr(_sc(SC, adt), metot), *gec_a, transport="<TR>")
        ekle(f"{vid}k KONTROL SAPClient.{metot} Z ad -> SAP'ye varilir", bool(adt.olaylar) and "[BLOCK]" not in log,
             f"olaylar={adt.olaylar[:3]} exc={exc!r}")
    lib, oturum = _lib_istemci(L)
    r, exc, log = _dene(_sc(SC, lib).create_domain, "MATNR", "CHAR", 10, "d", _PKG, transport="<TR>")
    ekle("S4 delege eden SAPClient.create_domain MATNR -> lib kapisi (0 session olayi, ADR metni)",
         r is not True and not oturum.olaylar and "ADR 0005-A" in log, f"r={r} olay={oturum.olaylar[:3]} {log[-160:]}")
    # ── aktivasyon (B119, kullanıcı kararı 2026-11-30) ──
    for vid, a, k in (("S5", ("CL_GUI_ALV_GRID", "class"), {}),
                      ("S6", ("LSVIMF01", "fugr_include"), {"group": "SVIM"})):
        adt = _SahteAdt()
        r, exc, log = _dene(_sc(SC, adt).activate_object, *a, **k)
        ekle(f"{vid} ⭐ SAPClient.activate_object {a[0]} ({a[1]}) -> False + [BLOCK] + 0 SAP olayi (FUGR grup GET'i dahil)",
             r is False and exc is None and "[BLOCK]" in log and "ADR 0005-A" in log and not adt.olaylar,
             f"r={r} exc={exc!r} olaylar={adt.olaylar[:3]} {log[-160:]}")
    for vid, a, k in (("S5k", ("ZCL_SD001_X", "class"), {}),
                      ("S6k", ("LZSD001F01", "fugr_include"), {"group": "ZSD001"})):
        adt = _SahteAdt()
        r, exc, log = _dene(_sc(SC, adt).activate_object, *a, **k)
        ekle(f"{vid} KONTROL SAPClient.activate_object {a[0]} -> SAP'ye varilir", bool(adt.olaylar) and "[BLOCK]" not in log,
             f"olaylar={adt.olaylar[:3]} exc={exc!r}")
    adt = _SahteAdt()
    r, exc, log = _dene(_sc(SC, adt).syntax_check, "CL_GUI_ALV_GRID", "class")
    ekle("S7 ⭐ SAPClient.syntax_check standart (aktivasyon ucu) -> valid None (OLCULMEDI, hata degil) + 0 olay",
         isinstance(r, dict) and r.get("valid") is None and r.get("ad_kapisi") is True and not adt.olaylar,
         f"r={r} exc={exc!r} olaylar={adt.olaylar[:3]}")
    # Ö-2 (PR #466 kapı-3): CLI'ın ÖLÇÜLMEDİ sebebini basan GERÇEK fonksiyonu (`syntax_check.olculemedi_sebebi`)
    # red sözlüğüyle çağrılır. Modül içe aktarılmaz (Windows'ta stdout'u yeniden sarar) — fonksiyon AST'den alınır.
    _ag = ast.parse((REPO / "scripts" / "syntax_check.py").read_text(encoding="utf-8"))
    _fn = next(d for d in _ag.body if isinstance(d, ast.FunctionDef) and d.name == "olculemedi_sebebi")
    _ns = {}
    exec(compile(ast.Module(body=[_fn], type_ignores=[]), "syntax_check.py", "exec"), _ns)
    sebep = _ns["olculemedi_sebebi"](r) if isinstance(r, dict) else None
    ekle("S7s ⭐ syntax_check.olculemedi_sebebi(red sozlugu) -> 'ad_kapisi' (eski: 'not reported')",
         sebep == "ad_kapisi", f"sebep={sebep!r}")
    adt = _SahteAdt()
    r, exc, log = _dene(_sc(SC, adt).syntax_check, "ZCL_SD001_X", "class")
    ekle("S7k KONTROL SAPClient.syntax_check Z -> SAP'ye varilir", bool(adt.olaylar) and "[BLOCK]" not in log,
         f"olaylar={adt.olaylar[:3]} exc={exc!r}")


# ── R: create_rap_service aktivasyon yardımcıları (MCP `adt_activate` de çağırır) ─────────────
def bolum_r():
    import create_rap_service as CRS
    _C = "/sap/bc/adt/oo/classes/"

    class _Ist:
        def __init__(self):
            self.session = _SahteOturum()
            self.url = "https://sahte.invalid"

    c = _Ist()
    _, exc, log = _dene(CRS.activate_and_verify, c, "T",
                        [(_C + "zcl_sd001_x", "ZCL_SD001_X"), (_C + "cl_gui_alv_grid", "CL_GUI_ALV_GRID")])
    ekle("R1 ⭐ activate_and_verify partide 1 standart ad -> RuntimeError 'parti YAZILMADI' + 0 olay (Z de aktive EDILMEZ)",
         isinstance(exc, RuntimeError) and "parti YAZILMADI" in str(exc) and not c.session.olaylar,
         f"exc={exc!r} olaylar={c.session.olaylar[:3]}")
    c = _Ist()
    _, exc, log = _dene(CRS.activate_and_verify, c, "T", [(_C + "zcl_sd001_x", "ZCL_SD001_X")])
    ekle("R1k KONTROL activate_and_verify hepsi Z -> POST'a varilir", bool(c.session.olaylar) and "[BLOCK]" not in log,
         f"exc={exc!r} olaylar={c.session.olaylar[:3]}")
    c = _Ist()
    r, exc, log = _dene(CRS.activate, c, "T", "CL_GUI_ALV_GRID", _C + "cl_gui_alv_grid")
    ekle("R2 ⭐ create_rap_service.activate standart ad -> False + [BLOCK] + 0 olay",
         r is False and exc is None and "[BLOCK]" in log and not c.session.olaylar,
         f"r={r} exc={exc!r} olaylar={c.session.olaylar[:3]}")
    c = _Ist()
    r, exc, log = _dene(CRS.activate, c, "T", "ZCL_SD001_X", _C + "zcl_sd001_x")
    ekle("R2k KONTROL create_rap_service.activate Z -> POST'a varilir", bool(c.session.olaylar) and "[BLOCK]" not in log,
         f"exc={exc!r} olaylar={c.session.olaylar[:3]}")


# ── B: çıplak session'lı betikler ALT SÜREÇTE ─────────────────────────────────────────────────
_SURUCU = r'''
import runpy, sys
sys.path.insert(0, sys.argv[1])
import sap_adt_lib as L
class _Kayitci:
    def __init__(self, *a, **k):
        print("OLAY:SAPADTClient", flush=True)
        raise SystemExit(97)
L.SAPADTClient = _Kayitci
betik = sys.argv[2]
sys.argv = [betik] + sys.argv[3:]
runpy.run_path(betik, run_name="__main__")
'''


def _betik(ad, argv, kum=None):
    kum = kum or _KUM
    surucu = Path(kum) / "_surucu.py"
    surucu.write_text(_SURUCU, encoding="utf-8", newline="")
    env = dict(os.environ, PYTHONIOENCODING="utf-8", CLAUDE_PROJECT_DIR=str(kum))
    p = subprocess.run([sys.executable, "-I", str(surucu), str(REPO / "scripts"), str(REPO / "scripts" / ad)] + argv,
                       cwd=str(kum), env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=120)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def _ns_kum():
    """Namespace'i BİLDİRİLMİŞ ayrı kum: project.yaml + sahte `.conn_adt` (kabul bağlantı dizinini ister;
    gerçek bağlantı dosyası OKUNMAZ, istemci sürücüde sahte kayıtçıdır)."""
    d = Path(_KUM) / "ns_proje"
    if not d.is_dir():
        d.mkdir()
        (d / "project.yaml").write_bytes(
            b'sap_profile: s4_private\ncustomer_namespaces: ["/NSPC/", "/AB_I_C/"]\n')
        (d / ".conn_adt").write_bytes(b"ADT_SAP_URL=https://sahte.invalid\nADT_SAP_CLIENT=000\n")
    return d


def _c_red(rc, o):
    """Tekil aktivasyon CLI reddi: exit 2 + [BLOCK] + istemci kurulmadı + çökme yok."""
    return rc == 2 and "[BLOCK]" in o and "ADR 0005-A" in o and "OLAY:" not in o and "Traceback" not in o


def _csv(ad, metin):
    p = Path(_KUM) / ad
    p.write_text(metin, encoding="utf-8", newline="")
    return str(p)


def _b_red(rc, o):
    return rc == 2 and "[BLOCK]" in o and "parti YAZILMADI" in o and "OLAY:" not in o and "Traceback" not in o


def bolum_b():
    ortak = ["--package", _PKG, "--transport", "<TR>"]
    dom = "name,datatype,length,decimals,description\n"
    rc, o = _betik("populate_domains.py", ortak + ["--csv", _csv("d1.csv", dom + "ZSD001_D_X,CHAR,10,0,Ad\nMATNR,CHAR,40,0,Ad\n")])
    ekle("B1 ⭐ populate_domains parti icinde 1 standart ad -> exit 2, istemci KURULMAZ (Z satiri da yazilmaz)",
         _b_red(rc, o), f"rc={rc} {o[-200:]}")
    rc, o = _betik("populate_domains.py", ortak + ["--csv", _csv("d2.csv", dom + "ZSD001_D_X,CHAR,10,0,Ad\n")])
    ekle("B1k KONTROL populate_domains Z parti -> istemci kurulur", rc == 97 and "OLAY:SAPADTClient" in o, f"rc={rc} {o[-200:]}")
    tab = "table_name,table_desc,delivery_class,data_maint,field_name,is_key,type,description\n"
    rc, o = _betik("populate_tables.py", ortak + ["--csv", _csv("t1.csv", tab + "ZSD001_T_X,T,A,ALLOWED,MANDT,Y,MANDT,C\n"
                                                                 "MARA,T,A,ALLOWED,MANDT,Y,MANDT,C\n")])
    ekle("B2 ⭐ populate_tables parti icinde MARA -> exit 2, istemci KURULMAZ", _b_red(rc, o), f"rc={rc} {o[-200:]}")
    rc, o = _betik("populate_tables.py", ortak + ["--csv", _csv("t2.csv", tab + "ZSD001_T_X,T,A,ALLOWED,MANDT,Y,MANDT,C\n")])
    ekle("B2k KONTROL populate_tables Z parti -> istemci kurulur", rc == 97 and "OLAY:" in o, f"rc={rc} {o[-200:]}")
    kil = "name,description,primary_table,lock_mode,allow_rfc,field_names\n"
    rc, o = _betik("populate_lock_objects.py", ortak + ["--csv", _csv("l1.csv", kil + "EMARAE,K,MARA,E,false,MATNR\n")])
    ekle("B3 ⭐ populate_lock_objects EMARAE -> exit 2", _b_red(rc, o), f"rc={rc} {o[-200:]}")
    rc, o = _betik("populate_lock_objects.py", ortak + ["--csv", _csv("l2.csv", kil + "EZSD001_X,K,ZSD001_T_X,E,false,ID\n")])
    ekle("B3k KONTROL populate_lock_objects EZSD001_X (kilit tipi) -> istemci kurulur", rc == 97 and "OLAY:" in o,
         f"rc={rc} {o[-200:]}")
    msj = ortak + ["--description", "d", "--messages-csv", _csv("m.csv", "msgno,text\n001,x\n")]
    rc, o = _betik("populate_message_class.py", ["--name", "V1"] + msj)
    ekle("B4 ⭐ populate_message_class V1 (CSV yazma kipi) -> exit 2", _b_red(rc, o), f"rc={rc} {o[-200:]}")
    rc, o = _betik("populate_message_class.py", ["--name", "ZSD001"] + msj)
    ekle("B4k KONTROL populate_message_class ZSD001 -> istemci kurulur", rc == 97 and "OLAY:" in o, f"rc={rc} {o[-200:]}")
    rc, o = _betik("populate_message_class.py", ["--name", "V1", "--verify-only"])
    ekle("B4v KONTROL populate_message_class --verify-only V1 (salt okuma) -> kapi uygulanmaz",
         rc == 97 and "OLAY:" in o and "[BLOCK]" not in o, f"rc={rc} {o[-200:]}")
    rc, o = _betik("populate_message_class.py", ["--name", "V1", "--delete", "001", "--transport", "<TR>"])
    ekle("B4d ⭐ populate_message_class --delete kipi standart ad -> exit 2, istemci KURULMAZ", _b_red(rc, o),
         f"rc={rc} {o[-200:]}")
    rc, o = _betik("populate_message_class.py", ["--name", "V1", "--verify-only", "--delete", "001", "--transport", "<TR>"])
    ekle("B4vd ⭐ populate_message_class --verify-only --delete (delete dali ONCE secilir) -> exit 2 (PR #466 F1)",
         _b_red(rc, o), f"rc={rc} {o[-200:]}")
    rc, o = _betik("populate_message_class.py", ["--name", "ZSD001", "--verify-only", "--delete", "001",
                                                  "--transport", "<TR>"])
    ekle("B4vdk KONTROL populate_message_class --verify-only --delete Z ad -> istemci kurulur",
         rc == 97 and "OLAY:" in o, f"rc={rc} {o[-200:]}")
    rc, o = _betik("push_bo_atomic.py", ["--transport", "<TR>", "--ddls", "ZSD001_I_X=a.asddls",
                                         "--bdef", "I_PRODUCTTP=b.asbdef"])
    ekle("B5 ⭐ push_bo_atomic parti icinde standart BDEF -> exit 2, istemci KURULMAZ", _b_red(rc, o), f"rc={rc} {o[-200:]}")
    rc, o = _betik("push_bo_atomic.py", ["--transport", "<TR>", "--ddls", "ZSD001_I_X=a.asddls",
                                         "--bdef", "ZSD001_I_X=b.asbdef"])
    ekle("B5k KONTROL push_bo_atomic Z parti -> istemci kurulur", rc == 97 and "OLAY:" in o, f"rc={rc} {o[-200:]}")
    rc, o = _betik("create_rap_service.py", ["--step", "srvd", "--srvd-name", "UI_PRODUCT", "--transport", "<TR>"])
    ekle("B6 ⭐ create_rap_service --step srvd standart ad -> exit 2", _b_red(rc, o), f"rc={rc} {o[-200:]}")
    rc, o = _betik("create_rap_service.py", ["--step", "all", "--srvb-name", "UI_PRODUCT_O2", "--transport", "<TR>"])
    ekle("B6b ⭐ create_rap_service --step all, yalniz SRVB standart -> exit 2 (hicbir adim kosmaz)",
         _b_red(rc, o), f"rc={rc} {o[-200:]}")
    rc, o = _betik("create_rap_service.py", ["--step", "srvd", "--srvd-name", "ZSD001_UI_X", "--transport", "<TR>"])
    ekle("B6k KONTROL create_rap_service --step srvd Z -> istemci kurulur", rc == 97 and "OLAY:" in o, f"rc={rc} {o[-200:]}")
    rc, o = _betik("create_rap_service.py", ["--step", "bactivate", "--bdef-name", "I_PRODUCTTP",
                                             "--bclass-name", "ZBP_SD001_X"])
    ekle("B6c ⭐ create_rap_service --step bactivate standart BDEF (aktive edilen ad) -> exit 2 (PR #466 F2)",
         _b_red(rc, o), f"rc={rc} {o[-200:]}")
    rc, o = _betik("create_rap_service.py", ["--step", "bactivate", "--bdef-name", "ZSD001_I_X",
                                             "--bclass-name", "ZBP_SD001_X"])
    ekle("B6ck KONTROL create_rap_service --step bactivate Z BDEF -> istemci kurulur", rc == 97 and "OLAY:" in o,
         f"rc={rc} {o[-200:]}")
    rc, o = _betik("create_rap_service.py", ["--step", "pbactivate", "--bdef-name", "I_PRODUCTTP",
                                             "--bclass-name", "ZBP_SD001_X"])
    ekle("B6d ⭐ create_rap_service --step pbactivate standart BDEF -> exit 2", _b_red(rc, o), f"rc={rc} {o[-200:]}")
    rc, o = _betik("create_rap_service.py", ["--step", "pbactivate", "--bdef-name", "ZSD001_I_X",
                                             "--bclass-name", "ZBP_SD001_X"])
    ekle("B6dk KONTROL create_rap_service --step pbactivate Z BDEF (projeksiyon ZSD001_C_X) -> istemci kurulur",
         rc == 97 and "OLAY:" in o, f"rc={rc} {o[-200:]}")
    # Projeksiyon adı (`_I_`→`_C_`) DAVRANIŞLA ölçülür: ret çıktısı reddedilen HER adı basar
    # (`Verilen: <ad>`) ⇒ projeksiyon adı kapı listesindeyse çıktıda görünür.
    rc, o = _betik("create_rap_service.py", ["--step", "pbactivate", "--bdef-name", "S_I_X",
                                             "--bclass-name", "ZBP_SD001_X"])
    ekle("B6p ⭐ create_rap_service --step pbactivate S_I_X -> RED + ret ciktisinda projeksiyon S_C_X (kapi listesinde)",
         _b_red(rc, o) and "Verilen: S_C_X" in o, f"rc={rc} {o[-300:]}")
    # `_` içeren bildirilmiş namespace: `.replace('_I_','_C_')` ÖNEKİ de değiştirir
    # (`/AB_I_C/SD_I_X` → `/AB_C_C/SD_C_X`, bildirimsiz namespace) ⇒ arayüz kabul, projeksiyon RED.
    rc, o = _betik("create_rap_service.py", ["--step", "pbactivate", "--bdef-name", "/AB_I_C/SD_I_X",
                                             "--bclass-name", "ZBP_SD001_X"], kum=_ns_kum())
    ekle("B6n ⭐ bildirilmis /AB_I_C/ arayuz BDEF kabul, turetilen projeksiyon /AB_C_C/SD_C_X (onek bozuldu) -> RED",
         _b_red(rc, o) and "/AB_C_C/SD_C_X" in o and "Verilen: /AB_I_C/SD_I_X" not in o, f"rc={rc} {o[-300:]}")
    # ── aktivasyon CLI'ları (B119, kullanıcı kararı 2026-11-30: aktivasyon yazmadır) ──
    rc, o = _betik("activate_object.py", ["--name", "CL_GUI_ALV_GRID", "--type", "class"])
    ekle("B7 ⭐ activate_object.py standart sinif -> exit 2 + [BLOCK], istemci KURULMAZ", _c_red(rc, o),
         f"rc={rc} {o[-200:]}")
    rc, o = _betik("activate_object.py", ["--name", "ZCL_SD001_X", "--type", "class"])
    ekle("B7k KONTROL activate_object.py Z sinif -> istemci kurulur", rc == 97 and "OLAY:" in o, f"rc={rc} {o[-200:]}")
    rc, o = _betik("activate_object.py", ["--name", "/NSPC/CL_SD001_X", "--type", "class"], kum=_ns_kum())
    ekle("B7n KONTROL activate_object.py bildirilmis /NSPC/ sinif -> istemci kurulur", rc == 97 and "OLAY:" in o,
         f"rc={rc} {o[-200:]}")
    rc, o = _betik("syntax_check.py", ["--name", "CL_GUI_ALV_GRID", "--type", "class"])
    ekle("B8 ⭐ syntax_check.py standart sinif (aktivasyon ucu) -> exit 2, istemci KURULMAZ", _c_red(rc, o),
         f"rc={rc} {o[-200:]}")
    rc, o = _betik("syntax_check.py", ["--name", "ZCL_SD001_X", "--type", "class"])
    ekle("B8k KONTROL syntax_check.py Z sinif -> istemci kurulur", rc == 97 and "OLAY:" in o, f"rc={rc} {o[-200:]}")
    rc, o = _betik("syntax_check.py", ["--name", "MATNR", "--type", "domain"])
    ekle("B8d KONTROL syntax_check.py DDIC (salt okuma yolu) standart ad -> kapi uygulanmaz",
         rc == 97 and "OLAY:" in o and "[BLOCK]" not in o, f"rc={rc} {o[-200:]}")


def main() -> int:
    import object_types as OT
    import sap_adt_lib as L
    import sap_client as SC
    from utils import ad_politikasi as AP
    for ad, fn in (("U", lambda: bolum_u(OT)), ("K", lambda: bolum_k(OT, AP)), ("L", lambda: bolum_l(L)),
                   ("V", lambda: bolum_v(L)), ("S", lambda: bolum_s(SC, L)), ("R", bolum_r),
                   ("B", bolum_b)):
        try:
            fn()
        except Exception as exc:   # noqa: BLE001 — çöken bölüm FAIL'dir, sessiz düşmez (Z0)
            ekle(f"Z0-{ad} bolum coktu", False, repr(exc))
    for ad, ok, detay in S:
        print(f"  [{'PASS' if ok else 'FAIL'}] {ad}" + ("" if ok else f"\n         -> {detay}"))
    gecen = sum(1 for _, ok, _ in S if ok)
    print(f"{gecen}/{len(S)} OK")
    shutil.rmtree(_KUM, ignore_errors=True)
    return 0 if gecen == len(S) else 1


_LIB = "scripts/sap_adt_lib.py"
_OT = "scripts/object_types.py"
_SC = "scripts/sap_client.py"
_PM_KOSUL = "    if args.delete is not None or not args.verify_only:\n"
_NOKTA_IF = "    if _nokta_parcasi_var(object_url):\n        return _nokta_hatasi(object_url)\n"
_TE_SINIF = {"K10", "K11", "K14", "K15", "K16", "L18"}
_TE_FG = {"K12", "K13", "K14", "K15", "K17", "L18f"}
_L4 = {"L4a", "L4b", "L4c", "L4d", "L4e", "L4f", "L4g", "L4h"}
MUTASYONLAR = {
    # URL kararı her URL'i kabul ederse: K red vektörleri + lib URL ailesi düşer
    "--mutasyon-url-karar": (_OT, "    adlar = yazma_url_adlari(object_url)\n    if adlar is None:",
                             "    adlar = []\n    if adlar is None:",
                             {"K2", "K3", "K4", "K7", "K8", "K11", "K13", "K14", "L11", "L11b", "L12", "L13", "L14"}),
    # çözücü fonksiyon grubunu atlarsa (yalnız son parçayı alırsa): grup kontrolü kaybolur
    "--mutasyon-url-grup": (_OT, "        adlar = [(_ap.url_parcasindan_ad(parca[2]), 'functiongroup')]\n",
                            "        adlar = []\n", {"U1", "U3", "U3b", "K4"}),
    # ek koleksiyon tablosu boşalırsa: textelements/lock/bdef… kilitleri RED (FP) — kontrol vektörleri düşer
    "--mutasyon-ek-koleksiyon": (_OT, "    yield from _YAZMA_EK_KOLEKSIYONLARI.items()\n", "    yield from ()\n",
                                 {"U6", "U7", "K6", "L15e"} | _TE_SINIF | _TE_FG),
    # tek satır sökülürse (DEV_CORE #495): tablo dolu kalır, yalnız o koleksiyonun vektörleri düşer
    "--mutasyon-te-sinif": (_OT, "    'textelements/classes': 'class',", "", {"U6"} | _TE_SINIF),
    "--mutasyon-te-fugr": (_OT, "    'textelements/functiongroups': 'functiongroup',", "", {"U6"} | _TE_FG),
    # nokta parcasi denetimi (karar basina bir) + kodlu bicim cozumu
    "--mutasyon-nokta-yazma": (_OT, _NOKTA_IF + "    adlar = yazma_url_adlari(object_url)\n",
                               "    adlar = yazma_url_adlari(object_url)\n", {"K19", "K19k", "L19"}),
    "--mutasyon-nokta-akt": (_OT, _NOKTA_IF + "    adlar = yazma_url_adlari(object_url) if",
                             "    adlar = yazma_url_adlari(object_url) if", {"K20", "L20"}),
    "--mutasyon-nokta-sorgu": (_OT, "    yol = str(object_url or '').split('?', 1)[0].split('#', 1)[0]\n",
                               "    yol = str(object_url or '')\n", {"K22"}),
    "--mutasyon-nokta-kodlu": (_OT, "        yol = cozuk\n", "        break\n", {"K19k", "K20"}),
    "--mutasyon-validate": (_LIB, "        if not referans:\n            _ad_kapisi(name)\n", "", _L4 | {"S4"}),
    "--mutasyon-referans": (_LIB, "        if not referans:\n            _ad_kapisi(name)\n",
                            "        _ad_kapisi(name)\n", {"L5"}),
    "--mutasyon-create-object": (_LIB, "        _ad_kapisi(name, 'include' if str(obj_type or '').upper().startswith('PROG/I') else None)\n",
                                 "", {"L1", "L2"}),
    "--mutasyon-include-tipi": (_LIB, "'include' if str(obj_type or '').upper().startswith('PROG/I') else None",
                                "None", {"L2k"}),
    "--mutasyon-dtel": (_LIB, "        _ad_kapisi(name, 'dataelement')\n", "", {"L3"}),
    "--mutasyon-typegroup": (_LIB, "        _ad_kapisi(name)\n        if not transport:\n            raise ValueError(\"Transport request is required for type group",
                             "        if not transport:\n            raise ValueError(\"Transport request is required for type group",
                             {"L6"}),
    "--mutasyon-fugr": (_LIB, "        _ad_kapisi(name, 'functiongroup')\n", "", {"L7"}),
    "--mutasyon-fm-grup": (_LIB, "        _ad_kapisi(function_group, 'functiongroup')\n        _ad_kapisi(name, 'function')\n        if not transport:",
                           "        _ad_kapisi(name, 'function')\n        if not transport:", {"L8"}),
    "--mutasyon-fmsrc": (_LIB, "        _ad_kapisi(function_group, 'functiongroup')\n        _ad_kapisi(name, 'function')\n        fg = ",
                         "        fg = ", {"L9", "L9b"}),
    "--mutasyon-class-include": (_LIB, "        _ad_kapisi(class_name, 'class')\n", "", {"L10"}),
    "--mutasyon-lock": (_LIB, "        _url_ad_kapisi(object_url)\n        if self.debug_enabled:\n            self._debug(f\"[DEBUG] lock_object",
                        "        if self.debug_enabled:\n            self._debug(f\"[DEBUG] lock_object", {"L11", "L11b", "L14"}),
    "--mutasyon-set-source": (_LIB, "        _url_ad_kapisi(object_url)\n        # Ensure /source/main suffix",
                              "        # Ensure /source/main suffix", {"L12"}),
    "--mutasyon-delete": (_LIB, "        _url_ad_kapisi(object_url)\n        from urllib.parse import quote\n",
                          "        from urllib.parse import quote\n", {"L13", "L19"}),
    # eski sıra: `_CL_` sınıf erken dönüşü müşteri kontrolünden ÖNCE ⇒ SAP_CL_X kabul (V1 düşer)
    "--mutasyon-vo-sira": (_LIB, "\n    if not _ap.musteri_adi_mi(name_upper, root=_explicit_working_dir):\n",
                           "\n    if object_type and object_type.lower() == 'class' and '_CL_' in name_upper:\n"
                           "        return True\n"
                           "    if not _ap.musteri_adi_mi(name_upper, root=_explicit_working_dir):\n", {"V1"}),
    "--mutasyon-sc-tt": ("scripts/sap_client.py", "ad_red = push_ad_alani_hatasi(name, 'tabletype', root=get_explicit_working_dir())",
                         "ad_red = None", {"S1"}),
    "--mutasyon-sc-msag": ("scripts/sap_client.py", "ad_red = push_ad_alani_hatasi(name, 'messageclass', root=get_explicit_working_dir())",
                           "ad_red = None", {"S2"}),
    "--mutasyon-sc-kilit": ("scripts/sap_client.py", "ad_red = push_ad_alani_hatasi(name, 'lock', root=get_explicit_working_dir())",
                            "ad_red = None", {"S3"}),
    "--mutasyon-sc-kilit-tipi": ("scripts/sap_client.py", "ad_red = push_ad_alani_hatasi(name, 'lock', root=get_explicit_working_dir())",
                                 "ad_red = push_ad_alani_hatasi(name, None, root=get_explicit_working_dir())", {"S3k"}),
    "--mutasyon-parti": (_OT, "    hatalar = toplu_ad_alani_hatalari(adlar, root=root)\n",
                         "    hatalar = []\n", {"B1", "B2", "B3", "B4", "B4d", "B4vd", "B5", "B6", "B6b", "B6c", "B6d", "B6p", "B6n"}),
    "--mutasyon-parti-ilk": (_OT, "        if h:\n            hatalar.append(h)\n    return hatalar\n",
                             "        if h:\n            hatalar.append(h)\n        break\n    return hatalar\n", {"B1", "B2", "B5", "B6b", "B6p", "B6n"}),
    "--mutasyon-pd": ("scripts/populate_domains.py", "if not parti_ad_kapisi([(r['name'], 'domain') for r in rows], root=_b119_kok()):",
                      "if not parti_ad_kapisi([], root=_b119_kok()):", {"B1"}),
    "--mutasyon-pt": ("scripts/populate_tables.py", "if not parti_ad_kapisi([(t, 'table') for t in tables], root=_b119_kok()):",
                      "if not parti_ad_kapisi([], root=_b119_kok()):", {"B2"}),
    "--mutasyon-pl": ("scripts/populate_lock_objects.py", "[(r['name'], 'lock') for r in rows]", "[(r['name'], None) for r in rows]",
                      {"B3k"}),
    "--mutasyon-pm": ("scripts/populate_message_class.py", _PM_KOSUL, "    if False:\n", {"B4", "B4d", "B4vd"}),
    "--mutasyon-pm-okuma": ("scripts/populate_message_class.py", _PM_KOSUL, "    if True:\n", {"B4v"}),
    # eski B119 koşulu (PR #466 F1): `--verify-only --delete` kapıyı atlar
    "--mutasyon-pm-sira": ("scripts/populate_message_class.py", _PM_KOSUL, "    if not args.verify_only:\n", {"B4vd"}),
    "--mutasyon-pb": ("scripts/push_bo_atomic.py", "                            for ad, _ in _parse_pairs(pairs)], root=_b119_kok()):",
                      "                            for ad, _ in _parse_pairs(pairs)][:1], root=_b119_kok()):", {"B5"}),
    "--mutasyon-rap": ("scripts/create_rap_service.py", "    if _yazilan:\n        from object_types import parti_ad_kapisi",
                       "    if False:\n        from object_types import parti_ad_kapisi",
                       {"B6", "B6b", "B6c", "B6d", "B6p", "B6n"}),
    "--mutasyon-rap-aktive": ("scripts/create_rap_service.py",
                              '        "bactivate": [(BDEF_NAME, "behaviordefinition"), (BCLASS_NAME, "class")],\n',
                              '        "bactivate": [(BCLASS_NAME, "class")],\n', {"B6c"}),
    "--mutasyon-rap-proj": ("scripts/create_rap_service.py",
                            '                       (_projeksiyon_bdef_adi(BDEF_NAME), "behaviordefinition"), (BCLASS_NAME, "class")],\n',
                            '                       (BCLASS_NAME, "class")],\n', {"B6p", "B6n"}),
    "--mutasyon-retry": (_LIB, "            except SAPValidationError:\n", "            except ():\n", {"L14"}),
    # ── aktivasyon kapısı (B119, kullanıcı kararı 2026-11-30): kapı noktası başına bir mutasyon ──
    "--mutasyon-akt-ad": (_OT, "    if ad_da and object_name and adlar:\n        return push_ad_alani_hatasi(object_name, adlar[-1][1], root=root)\n",
                          "", {"L15n"}),
    "--mutasyon-akt-cozulemez": (_OT, "    if adlar is None:\n        return push_ad_alani_hatasi(object_name, None, root=root)\n",
                                 "    if adlar is None:\n        return None\n", {"L15c"}),
    "--mutasyon-akt-parti": (_OT, "for uri, ad in refs)\n    return [h for h in sonuc if h]\n",
                             "for uri, ad in refs[:1])\n    return [h for h in sonuc if h]\n", {"L16", "R1"}),
    "--mutasyon-lib-akt": (_LIB, "        _aktivasyon_kapisi([(object_url, object_name)])\n        sonuc = self._activate_object_iki_faz",
                           "        sonuc = self._activate_object_iki_faz", {"L15", "L15u", "L15n", "L15c", "L20"}),
    "--mutasyon-lib-toplu": (_LIB, "        _aktivasyon_kapisi([(a['uri'], a['name']) for a in ref_attrs], ad_da=False)\n",
                             "", {"L16"}),
    "--mutasyon-lib-toplu-ad": (_LIB, "for a in ref_attrs], ad_da=False)\n", "for a in ref_attrs], ad_da=True)\n", {"L16k"}),
    "--mutasyon-lib-sc": (_LIB, "        _aktivasyon_kapisi([(object_url, object_name)])\n        # Determine object type from URL\n",
                          "        # Determine object type from URL\n", {"L17"}),
    "--mutasyon-sc-akt": (_SC, "            if _aktivasyon_ad_reddi(object_name, object_url):   # B119: aktivasyon yazmadır\n",
                          "            if False:\n", {"S5"}),
    "--mutasyon-sc-akt-fugr": (_SC, "            if _aktivasyon_ad_reddi(object_name, object_url):   # B119: grup GET'inden de ÖNCE\n",
                               "            if False:\n", {"S6"}),
    "--mutasyon-sc-syntax": (_SC, "        ad_red = _aktivasyon_ad_reddi(object_name, object_url)\n        if ad_red:\n            return {'valid': None",
                             "        ad_red = None\n        if ad_red:\n            return {'valid': None", {"S7", "S7s"}),
    # Ö-2: red sözlüğü ÖLÇÜLMEDİ sebebini taşımazsa CLI 'not reported' basar
    "--mutasyon-sc-sebep": (_SC, "'ad_kapisi': True,\n                    'sozdizimi_sebep': 'ad_kapisi'}",
                            "'ad_kapisi': True}", {"S7s"}),
    "--mutasyon-cli-akt": ("scripts/activate_object.py", "    if _b119_red:\n", "    if False:\n", {"B7"}),
    "--mutasyon-cli-syntax": ("scripts/syntax_check.py", "    if args.type.lower() not in _DDIC_TIPLERI:\n", "    if False:\n", {"B8"}),
    "--mutasyon-cli-syntax-ddic": ("scripts/syntax_check.py", "    if args.type.lower() not in _DDIC_TIPLERI:\n", "    if True:\n",
                                   {"B8d"}),
    "--mutasyon-crs-toplu": ("scripts/create_rap_service.py", "    if _ad_red:\n        print(f\"[BLOCK] {_ad_red[0]}\")\n",
                             "    if False:\n        print(f\"[BLOCK] {_ad_red[0]}\")\n", {"R1"}),
    "--mutasyon-crs-tekil": ("scripts/create_rap_service.py", "    if _ad_red:\n        print(f\"[BLOCK] {_ad_red}\")\n        return False\n",
                             "    if False:\n        print(f\"[BLOCK] {_ad_red}\")\n        return False\n", {"R2"}),
}
KIPLER = list(MUTASYONLAR)


def _mutasyon(kip) -> int:
    yol, eski, yeni, beklenen = MUTASYONLAR[kip]
    kok = Path(tempfile.mkdtemp(prefix="lib_ad_kapisi_kum_"))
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
                           encoding="utf-8", errors="replace", timeout=900, cwd=str(kok))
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
