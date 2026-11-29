#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""publish_hub_kaydi — #455 1. faz: yayın sonrası Gateway hub kaydı paket + istek ölçümü.

KUSUR (DEV_CORE #455, tüketici ölçümü 2026-11-29): ADT publish SEVERITY=OK + `$metadata` 200 döner,
ama hub kaydı (TADIR R3TR IWSG `<SRVB>_<VER>` + IWOM `<SRVB>_<VER>_BE`) `$TMP`'de ve hiçbir istekte
olmayabilir ⇒ paketten kurulan taşıma servisi götürmez. Araçlar (`adt_publish_service`,
`create_rap_service.py --step publish`) bunu ölçmüyordu = sessiz başarı.
FIX: `create_rap_service.hub_kaydi_olc` (TEK KAYNAK; atom `_hub_kaydi_olc` ince sarmalayıcı) yayın
başarılıysa TADIR + E071'i salt okur SELECT ile ölçer → `tasinabilir | uyari | olculemedi`.
Uyarı `ok`'u DÜŞÜRMEZ (`hub_kaydi_notice` / CLI `[UYARI]`).

⛔ KONTROL satırları SİLİNMEZ: H2 (sağlıklı servis + OA2S `$TMP` → uyarı YOK — korpusta OA2S 30/30
`$TMP`) · H8b · A2 · A4 (hub ölçümü düşse de yayın `ok`'u değişmez) · C2.

Sahte istemci veritabanını taklit eder: sorgunun `OBJECT IN (...)` + `OBJ_NAME IN (...)` literallerini
okuyup tablo satırlarını SÜZER (SQL'in kendisi gibi); hükmü TAŞIMAZ. Dosya yazmaz, yol üretmez.

KOŞUM:   python tests/fixtures/publish_hub_kaydi/run.py                 (exit 0)
MUTASYON (reddedilen tasarım kaynağa METİN olarak enjekte edilir; gerçek dosya DEĞİŞMEZ; çapa
tam 1 kez bulunmazsa [KURULAMADI] exit 3):
  --mutasyon-oa2s        OA2S hükme girer                    -> H2/H8b/A2/C2 düşer
  --mutasyon-istek       E071 bakılmaz                       -> H1/H3 düşer
  --mutasyon-yerel       `$` paket bakılmaz                  -> H1/H4/A1 düşer
  --mutasyon-yok-basari  bulunamayan = taşınabilir           -> H5/H7 düşer
  --mutasyon-ns          namespace'siz aday ad yok           -> H8 düşer
  --mutasyon-ayristirma  kolonsuz+sayısız gövde = boş sonuç  -> H10 düşer
  --mutasyon-ad          ad süzgeci yok (tırnak SQL'e girer) -> H12 düşer
  --mutasyon-cli         CLI ölçmez                          -> C1/C2 düşer
  --mutasyon-basarisiz   yayın başarısızken de ölçer         -> C3 düşer
  --mutasyon-atom        atom ölçmez                         -> A1/A2/A4 düşer
Koşucu: tests/run_fixture_tests.py (OZEL_TESTLER)
"""
from __future__ import annotations

import contextlib
import io
import os
import re
import sys
import types
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:
        pass

REPO = Path(__file__).resolve().parents[3]
if not (REPO / "mcp_servers").is_dir():
    raise SystemExit(f"[fixture-hatasi] repo koku yanlis cozuldu: {REPO}")
for p in (REPO, REPO / "scripts", REPO / "scripts" / "utils"):
    sys.path.insert(0, str(p))
os.environ.setdefault("CLAUDE_PROJECT_DIR", str(REPO))

CRS_YOL = REPO / "scripts" / "create_rap_service.py"
ATOM_YOL = REPO / "mcp_servers" / "sap_adt" / "tools" / "atom.py"

# kip -> (hedef dosya, [(eski, yeni), ...])
MUTASYONLAR = {
    "--mutasyon-oa2s": (CRS_YOL, [('HUB_HUKUM_TURLERI = ("IWSG", "IWOM")',
                                   'HUB_HUKUM_TURLERI = ("IWSG", "IWOM", "OA2S")'),
                                  ('HUB_BILGI_TURLERI = ("OA2S",)', 'HUB_BILGI_TURLERI = ()')]),
    "--mutasyon-istek": (CRS_YOL, [("            if not ist:\n                sorunlar.append(",
                                    "            if False:\n                sorunlar.append(")]),
    "--mutasyon-yerel": (CRS_YOL, [('            if kayit["yerel_paket"]:\n',
                                    "            if False:\n")]),
    "--mutasyon-yok-basari": (CRS_YOL, [('    elif eksik:\n        out["hukum"] = "olculemedi"',
                                         '    elif False:\n        out["hukum"] = "olculemedi"')]),
    "--mutasyon-ns": (CRS_YOL, [("    if ns:\n        kokler.append(", "    if False:\n        kokler.append(")]),
    "--mutasyon-ayristirma": (CRS_YOL, [('        if toplam is not None and (toplam.text or "").strip() == "0":\n'
                                         '            return []\n',
                                         "        return []\n")]),
    "--mutasyon-ad": (CRS_YOL, [('_HUB_AD_RE = re.compile(r"^[A-Z0-9_/]{1,40}$")',
                                 '_HUB_AD_RE = re.compile(r"^.{1,40}$")')]),
    "--mutasyon-cli": (CRS_YOL, [('    if hukum["published"] is True:\n        # #455',
                                  '    if False:\n        # #455')]),
    "--mutasyon-basarisiz": (CRS_YOL, [('    if hukum["published"] is True:\n        # #455',
                                        '    if True:\n        # #455')]),
    "--mutasyon-atom": (ATOM_YOL, [('        if hukum["published"] is True:\n            olcum = _hub_kaydi_olc(',
                                    '        if False:\n            olcum = _hub_kaydi_olc(')]),
}
KIP = None
for _a in sys.argv[1:]:
    if _a in MUTASYONLAR:
        KIP = _a
    else:
        print(f"[KULLANIM] bilinmeyen kip: {_a} (gecerli: {sorted(MUTASYONLAR)})")
        raise SystemExit(2)

# ── MCP SDK KOPRUSU (desen: yazma_hukmu_durustlugu) ─────────────────────────────────────
try:  # pragma: no cover - ortam kosullu
    import mcp.server.fastmcp  # type: ignore  # noqa: F401
except Exception:
    _mcp, _srv, _fast = (types.ModuleType("mcp"), types.ModuleType("mcp.server"),
                         types.ModuleType("mcp.server.fastmcp"))

    class _FastMCP:
        def __init__(self, *a, **k):
            pass

        def tool(self, *a, **k):
            def _dek(fn):
                return fn
            return _dek

    _fast.FastMCP = _FastMCP                                 # type: ignore[attr-defined]
    _srv.fastmcp = _fast                                     # type: ignore[attr-defined]
    _mcp.server = _srv                                       # type: ignore[attr-defined]
    sys.modules.setdefault("mcp", _mcp)
    sys.modules.setdefault("mcp.server", _srv)
    sys.modules.setdefault("mcp.server.fastmcp", _fast)

import logging                                                # noqa: E402
logging.disable(logging.CRITICAL)


def _metin_mutanti(yol: Path, modul_adi: str, degisimler) -> types.ModuleType:
    """Kaynağı oku, çapaları değiştir, AYNI modül adıyla sys.modules'a koy (atom'un fonksiyon içi
    `import create_rap_service`'i mutantı alır). Çapa tam 1 kez değilse KURULAMADI (exit 3)."""
    kaynak = yol.read_text(encoding="utf-8")
    for eski, yeni in degisimler:
        n = kaynak.count(eski)
        if n != 1:
            print(f"[KURULAMADI] {KIP}: capa {n} kez bulundu (1 olmali): {eski[:60]!r}")
            raise SystemExit(3)
        kaynak = kaynak.replace(eski, yeni)
    m = types.ModuleType(modul_adi)
    m.__file__ = str(yol)
    sys.modules[modul_adi] = m
    exec(compile(kaynak, str(yol), "exec"), m.__dict__)     # noqa: S102 — test mutantı
    return m


try:
    if KIP and MUTASYONLAR[KIP][0] == CRS_YOL:
        CRS = _metin_mutanti(CRS_YOL, "create_rap_service", MUTASYONLAR[KIP][1])
    else:
        import create_rap_service as CRS                      # type: ignore[no-redef]
    if KIP and MUTASYONLAR[KIP][0] == ATOM_YOL:
        import mcp_servers.sap_adt.tools as _tools_pkg  # noqa: F401
        atom = _metin_mutanti(ATOM_YOL, "mcp_servers.sap_adt.tools.atom", MUTASYONLAR[KIP][1])
    else:
        from mcp_servers.sap_adt.tools import atom            # type: ignore[no-redef]
    from sap_adt_lib import SAPADTError
except SystemExit:
    raise
except Exception as exc:                                    # pragma: no cover
    raise SystemExit(f"[fixture-hatasi] modul yuklenemedi (sessiz gecme YOK): {exc}")

SONUC: list[tuple[str, bool, str]] = []


def kontrol(ad: str, kosul: bool, detay: str = "") -> None:
    SONUC.append((ad, bool(kosul), detay))


# =============================================================================
# SAHTE VERİTABANI (datapreview/freestyle taklidi)
# =============================================================================
_NS = 'xmlns:dataPreview="http://www.sap.com/adt/dataPreview"'


def _xml(kolonlar: list[str], satirlar: list[dict]) -> str:
    govde = ""
    for k in kolonlar:
        veri = "".join(f"<dataPreview:data>{xml_escape(s.get(k, ''))}</dataPreview:data>" for s in satirlar)
        govde += (f'<dataPreview:columns><dataPreview:metadata dataPreview:name="{k}"/>'
                  f"<dataPreview:dataSet>{veri}</dataPreview:dataSet></dataPreview:columns>")
    return (f'<?xml version="1.0" encoding="utf-8"?><dataPreview:tableData {_NS}>'
            f"<dataPreview:totalRows>{len(satirlar)}</dataPreview:totalRows>{govde}"
            "</dataPreview:tableData>")


def _in_liste(sorgu: str, alan: str) -> set[str]:
    m = re.search(alan + r"\s+IN\s*\((.*?)\)", sorgu)
    return set(re.findall(r"'([^']*)'", m.group(1))) if m else set()


class SahteDb:
    def __init__(self, tadir=(), e071=(), hata=None, ham=None):
        self.tadir, self.e071, self.hata, self.ham = list(tadir), list(e071), hata, ham
        self.sorgular: list[str] = []

    def run_query(self, sql_query, row_number=100, decode=False):
        self.sorgular.append(sql_query)
        if self.hata:
            raise self.hata
        if self.ham is not None:
            return self.ham
        kolonlar = [k.strip() for k in re.match(r"\s*SELECT\s+(.*?)\s+FROM", sql_query).group(1).split(",")]
        tablo = self.tadir if " FROM TADIR " in sql_query else self.e071
        turler, adlar = _in_liste(sql_query, "OBJECT"), _in_liste(sql_query, "OBJ_NAME")
        secilen = [s for s in tablo if s["OBJECT"] in turler and s["OBJ_NAME"] in adlar]
        return _xml(kolonlar, secilen)


def _t(ob, ad, paket):
    return {"OBJECT": ob, "OBJ_NAME": ad, "DEVCLASS": paket}


def _e(ob, ad, tr="SAHTE_TR_1"):
    return {"TRKORR": tr, "OBJECT": ob, "OBJ_NAME": ad}


B = "ZSD001_UI_X_O2"
G, M = B + "_0001", B + "_0001_BE"


def kusurlu_db():
    return SahteDb(tadir=[_t("IWSG", G, "$TMP"), _t("IWOM", M, "$TMP"), _t("OA2S", G, "$TMP")])


def saglikli_db():
    return SahteDb(tadir=[_t("IWSG", G, "ZSD001_CLC"), _t("IWOM", M, "ZSD001_CLC"), _t("OA2S", G, "$TMP")],
                   e071=[_e("IWSG", G), _e("IWOM", M), _e("IWSG", G, "SAHTE_TR_2")])


def _oz(o: dict) -> str:
    return f"hukum={o.get('hukum')!r} notice={str(o.get('notice', '-'))[:110]!r}"


# =============================================================================
# H — saf ölçüm (create_rap_service.hub_kaydi_olc)
# =============================================================================
def h1_kusur():
    o = CRS.hub_kaydi_olc(kusurlu_db(), B, "0001")
    n = o.get("notice", "")
    kontrol("H1 ⭐ IWSG+IWOM $TMP + istekte degil -> uyari + notice ($TMP ve E071 adli)",
            o.get("hukum") == "uyari" and "$TMP" in n and "istekte" in n, _oz(o))


def h2_saglikli_kontrol():
    o = CRS.hub_kaydi_olc(saglikli_db(), B, "0001")
    kontrol("H2 ⛔ KONTROL paketli + istekte (OA2S $TMP) -> tasinabilir, notice YOK, OA2S bilgide",
            o.get("hukum") == "tasinabilir" and "notice" not in o
            and [b["object"] for b in o.get("bilgi", [])] == ["OA2S"], _oz(o))


def h3_istekte_degil():
    db = SahteDb(tadir=[_t("IWSG", G, "ZSD001_CLC"), _t("IWOM", M, "ZSD001_CLC")])
    o = CRS.hub_kaydi_olc(db, B, "0001")
    kontrol("H3 paketli ama E071'de yok -> uyari 'istekte degil'",
            o.get("hukum") == "uyari" and "istekte" in o.get("notice", ""), _oz(o))


def h4_yerel_ama_istekte():
    db = SahteDb(tadir=[_t("IWSG", G, "$TMP"), _t("IWOM", M, "$TMP")], e071=[_e("IWSG", G), _e("IWOM", M)])
    o = CRS.hub_kaydi_olc(db, B, "0001")
    kontrol("H4 $TMP ama istekte -> uyari 'yerel pakette'",
            o.get("hukum") == "uyari" and "yerel pakette" in o.get("notice", ""), _oz(o))


def h5_bulunamadi():
    o = CRS.hub_kaydi_olc(SahteDb(), B, "0001")
    kontrol("H5 ⭐ hub kaydi bulunamadi -> olculemedi + 'ÖLÇÜLEMEDİ' (tasinabilir DEGIL)",
            o.get("hukum") == "olculemedi" and "ÖLÇÜLEMEDİ" in o.get("notice", ""), _oz(o))


def h6_sql_hatasi():
    db = SahteDb(hata=SAPADTError("Failed to run query", status_code=400, response_text="x"))
    try:
        o = CRS.hub_kaydi_olc(db, B, "0001")
    except BaseException as exc:                             # noqa: BLE001
        o = {"hukum": f"ISTISNA {type(exc).__name__}"}
    kontrol("H6 SQL hatasi -> olculemedi, istisna FIRLAMAZ", o.get("hukum") == "olculemedi", _oz(o))


def h7_iwom_eksik():
    db = SahteDb(tadir=[_t("IWSG", G, "ZSD001_CLC")], e071=[_e("IWSG", G)])
    o = CRS.hub_kaydi_olc(db, B, "0001")
    kontrol("H7 IWSG saglikli + IWOM yok -> olculemedi (eksik tur tasinabilir SAYILMAZ)",
            o.get("hukum") == "olculemedi" and "IWOM" in o.get("notice", ""), _oz(o))


def h8_namespace():
    nsb = "/NSPC/" + B
    db = SahteDb(tadir=[_t("IWSG", G, "$TMP"), _t("IWOM", M, "$TMP")])
    o = CRS.hub_kaydi_olc(db, nsb, "0001")
    sorgu = db.sorgular[0] if db.sorgular else ""
    kontrol("H8 ⭐ namespace'li binding + Z adli hub $TMP (Issue #455 gozlemi) -> uyari; sorguda iki aday",
            o.get("hukum") == "uyari" and f"'/NSPC/{G}'" in sorgu and f"'{G}'" in sorgu, _oz(o))
    db2 = SahteDb(tadir=[_t("IWSG", "/NSPC/" + G, "/NSPC/SD001_CLC"), _t("IWOM", "/NSPC/" + M, "/NSPC/SD001_CLC")],
                  e071=[_e("IWSG", "/NSPC/" + G), _e("IWOM", "/NSPC/" + M)])
    o2 = CRS.hub_kaydi_olc(db2, nsb, "0001")
    kontrol("H8b ⛔ KONTROL namespace'li hub namespace paketinde + istekte -> tasinabilir",
            o2.get("hukum") == "tasinabilir", _oz(o2))


def h10_kolonsuz_govde():
    ham = f'<?xml version="1.0"?><dataPreview:tableData {_NS}></dataPreview:tableData>'
    o = CRS.hub_kaydi_olc(SahteDb(ham=ham), B, "0001")
    kontrol("H10 kolonsuz + totalRows'suz yanit -> olculemedi 'olcumu dustu' (bos sonuc SAYILMAZ)",
            o.get("hukum") == "olculemedi" and "düştü" in o.get("notice", ""), _oz(o))


def h12_ad_suzgeci():
    db = kusurlu_db()
    o = CRS.hub_kaydi_olc(db, "ZSD001_X'O2", "0001")
    kontrol("H12 tirnakli ad -> olculemedi + SQL GONDERILMEZ (0 sorgu)",
            o.get("hukum") == "olculemedi" and len(db.sorgular) == 0, f"{_oz(o)} sorgu={len(db.sorgular)}")


def h13_surum_ve_salt_okur():
    db = kusurlu_db()
    o = CRS.hub_kaydi_olc(db, B.lower(), "1")
    kontrol("H13 kucuk harf ad + surum '1' -> _0001 adi bulunur; tum sorgular SELECT",
            o.get("hukum") == "uyari" and all(q.lstrip().startswith("SELECT ") for q in db.sorgular)
            and len(db.sorgular) == 2, f"{_oz(o)} sorgular={db.sorgular!r}"[:300])


# =============================================================================
# A — MCP aracı (atom.adt_publish_service)
# =============================================================================
class _Yanit:
    def __init__(self, status_code: int, text: str):
        self.status_code, self.text = status_code, text


class _Oturum:
    def __init__(self, yanit):
        self.yanit, self.post_sayisi = yanit, 0

    def post(self, url, params=None, headers=None, data=None, verify=False, timeout=None):
        self.post_sayisi += 1
        return self.yanit


GOVDE_OK = ('<?xml version="1.0" encoding="utf-8"?><asx:abap xmlns:asx="http://www.sap.com/abapxml">'
            "<asx:values><DATA><SEVERITY>OK</SEVERITY><SHORT_TEXT>activated locally</SHORT_TEXT>"
            "</DATA></asx:values></asx:abap>")
GOVDE_ERROR = GOVDE_OK.replace("<SEVERITY>OK", "<SEVERITY>ERROR")


class _AdtIstemci:
    """Yayın ucu (session.post) + salt okur sorgu ucu (run_query -> SahteDb)."""
    def __init__(self, db, govde=GOVDE_OK, status=200):
        self.url = "https://sap-a.test"
        self.session = _Oturum(_Yanit(status, govde))
        self.db = db
        if db is not None:
            self.run_query = db.run_query


ARAC = {"client": None}


def _arac(db, govde=GOVDE_OK):
    ARAC["client"] = _AdtIstemci(db, govde)
    return atom.adt_publish_service(name=B)


def _aoz(r: dict) -> str:
    return (f"ok={r.get('ok')!r} pub={r.get('published')!r} hub={(r.get('hub_kaydi') or {}).get('hukum')!r} "
            f"hub_notice={'hub_kaydi_notice' in r} pub_notice={'publish_notice' in r} err={r.get('error', '-')}")


def a1_arac_kusur():
    r = _arac(kusurlu_db())
    kontrol("A1 ⭐ adt_publish_service OK + hub $TMP -> ok:true KALIR + hub_kaydi uyari + hub_kaydi_notice",
            r.get("ok") is True and r.get("published") is True
            and (r.get("hub_kaydi") or {}).get("hukum") == "uyari"
            and "$TMP" in r.get("hub_kaydi_notice", "") and "publish_notice" not in r, _aoz(r))


def a2_arac_saglikli_kontrol():
    r = _arac(saglikli_db())
    kontrol("A2 ⛔ KONTROL saglikli hub -> ok:true + tasinabilir + hub_kaydi_notice YOK",
            r.get("ok") is True and (r.get("hub_kaydi") or {}).get("hukum") == "tasinabilir"
            and "hub_kaydi_notice" not in r, _aoz(r))


def a3_arac_yayin_basarisiz():
    db = kusurlu_db()
    r = _arac(db, GOVDE_ERROR)
    kontrol("A3 yayin SEVERITY=ERROR -> hub OLCULMEZ (0 sorgu, hub_kaydi anahtari yok)",
            r.get("ok") is False and "hub_kaydi" not in r and len(db.sorgular) == 0,
            f"{_aoz(r)} sorgu={len(db.sorgular)}")


def a4_arac_sorgusuz_istemci_kontrol():
    r = _arac(None)                                          # run_query YOK (eski sahte istemciler gibi)
    kontrol("A4 ⛔ KONTROL sorgu ucu olmayan istemci -> yayin ok:true DEGISMEZ + hub olculemedi",
            r.get("ok") is True and (r.get("hub_kaydi") or {}).get("hukum") == "olculemedi", _aoz(r))


def a5_tek_kaynak():
    asil = CRS.hub_kaydi_olc
    isaret = {"hukum": "isaret"}
    try:
        CRS.hub_kaydi_olc = lambda a, n, v: isaret           # type: ignore[assignment]
        d = atom._hub_kaydi_olc(None, B, "0001")
    finally:
        CRS.hub_kaydi_olc = asil                             # type: ignore[assignment]
    kontrol("A5 atom._hub_kaydi_olc -> create_rap_service.hub_kaydi_olc + atom'da yerel kopya YOK",
            d is isaret and not any(hasattr(atom, a) for a in
                                    ("HUB_HUKUM_TURLERI", "_datapreview_satirlari", "hub_kaydi_hukmu")),
            f"donus={d!r}")


# =============================================================================
# C — CLI giriş noktası (create_rap_service.main --step publish) — ÜÇÜNCÜ BAĞLAM
# =============================================================================
def _cli(db, govde=GOVDE_OK):
    ist = _AdtIstemci(db, govde)
    eski = (sys.argv, CRS.SAPADTClient, CRS.csrf)
    sys.argv = ["create_rap_service.py", "--step", "publish", "--srvb-name", B]
    CRS.SAPADTClient = lambda: ist                           # type: ignore[assignment]
    CRS.csrf = lambda c: "TOK"                               # type: ignore[assignment]
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            rc = CRS.main()
    finally:
        sys.argv, CRS.SAPADTClient, CRS.csrf = eski
    return rc, buf.getvalue()


def c1_cli_kusur():
    rc, c = _cli(kusurlu_db())
    kontrol("C1 ⭐ CLI publish OK + hub $TMP -> exit 0 (degismez) + '[UYARI] HUB KAYDI' ciktida",
            rc == 0 and "[UYARI] HUB KAYDI" in c, f"rc={rc} cikti={c[-200:]!r}")


def c2_cli_saglikli_kontrol():
    rc, c = _cli(saglikli_db())
    kontrol("C2 ⛔ KONTROL CLI saglikli -> exit 0 + '[OK] hub kaydı' + [UYARI] YOK",
            rc == 0 and "[OK] hub kaydı" in c and "[UYARI]" not in c, f"rc={rc} cikti={c[-200:]!r}")


def c3_cli_yayin_basarisiz():
    db = kusurlu_db()
    rc, c = _cli(db, GOVDE_ERROR)
    kontrol("C3 CLI yayin ERROR -> exit 1 + hub OLCULMEZ (0 sorgu)",
            rc == 1 and len(db.sorgular) == 0, f"rc={rc} sorgu={len(db.sorgular)}")


def main() -> int:
    if KIP:
        print(f"[MUTASYON] {KIP} — reddedilen tasarim metin olarak enjekte edildi (gercek kaynak DEGISMEDI)")
    atom.get_active_tier = lambda: "DEV"                     # type: ignore[assignment]
    atom._get_client = lambda: ARAC["client"]                # type: ignore[assignment]
    CRS.csrf = lambda a: "TOK"                               # type: ignore[assignment]
    for bolum in (h1_kusur, h2_saglikli_kontrol, h3_istekte_degil, h4_yerel_ama_istekte,
                  h5_bulunamadi, h6_sql_hatasi, h7_iwom_eksik, h8_namespace, h10_kolonsuz_govde,
                  h12_ad_suzgeci, h13_surum_ve_salt_okur,
                  a1_arac_kusur, a2_arac_saglikli_kontrol, a3_arac_yayin_basarisiz,
                  a4_arac_sorgusuz_istemci_kontrol, a5_tek_kaynak,
                  c1_cli_kusur, c2_cli_saglikli_kontrol, c3_cli_yayin_basarisiz):
        try:
            bolum()
        except BaseException as exc:                         # noqa: BLE001 — cokme != FAIL: adiyla FAIL
            kontrol(f"[BOLUM COKTU] {bolum.__name__}", False, f"{type(exc).__name__}: {str(exc)[:160]}")
    gecen = sum(1 for _, ok, _ in SONUC if ok)
    for ad, ok, detay in SONUC:
        print(f"  [{'OK' if ok else 'FAIL'}] {ad}")
        if not ok or os.environ.get("IX_FIXTURE_VERBOSE"):
            print(f"         -> {detay}")
    print(f"\n{gecen}/{len(SONUC)} OK")
    if KIP:
        print("[MUTASYON] beklenti: skor taban kosumundan DUSUK olmali")
        return 0 if gecen < len(SONUC) else 1
    return 0 if gecen == len(SONUC) else 1


if __name__ == "__main__":
    sys.exit(main())
