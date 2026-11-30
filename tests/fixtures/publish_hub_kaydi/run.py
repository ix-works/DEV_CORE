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

Namespace'li binding (PR #464 bug kapısı) — SRH→SRG zinciri BOŞKEN geçerli eski yol: birincil
`/<NS>/X_<VER>` bulunursa hüküm yalnız ondan; Z adlı artık (`X_<VER>`, bildirimde gözlendi, B121
ölçümünde yeniden üretilemedi) `bilgi`ye düşer. IWOM adı türetilemez (emsal `…_MDL_<VER>_BE`,
IWSG+_BE DEĞİL) ⇒ o eksen ÖLÇÜLEMEDİ, tahmin YOK (H8/H8b/H8c).
B121 (#455 2. faz): IWSG/IWOM adı `/IWFND/I_MED_SRH` → `/IWFND/I_MED_SRG` zincirinden OKUNUR (Z1–Z13,
C4): zincir kaydı varsa okunan HER ad zorunlu (çok aktif model), `IS_ACTIVE='I'` model hükme girmez,
boş/bilinmeyen `IS_ACTIVE` SIKI yönde zorunlu, hepsi `I` ise hepsi zorunlu (domain A/I, canlı ölçüm; Z13), eksik model
ÖLÇÜLEMEDİ ve notice yalnız bulunamayan adı yazar (Z12), sürüm SRH `SERVICE_VERSION`
kolonundan süzülür (boşsa `_<VER>` eki), okunan ad da SQL süzgecinden geçer; zincir okunamaz/boşsa eski
yol aynen — `ad_kaynagi` `turetildi_bos` / `turetildi_okunamadi` ayrı, ad reddi `ad_gecersiz`.

⛔ KONTROL satırları SİLİNMEZ: H2 (sağlıklı servis + OA2S `$TMP` → uyarı YOK — korpusta OA2S 30/30
`$TMP`) · H8b (Issue'nun ölçtüğü biçim zincirsiz: doğru kayıt paketli + Z artığı `$TMP` → uyari DEĞİL,
bilinçli `olculemedi`) · Z1 (zincir türetilenle aynı adı verince hüküm aynı) · Z7 (zincir tablosu
okunamazsa eski yol: Z sağlıklı servis yine `tasinabilir`) · A2 · A4 (hub ölçümü düşse de yayın `ok`'u
değişmez) · C2.

Sahte istemci veritabanını taklit eder: sorgunun `OBJECT IN (...)` + `OBJ_NAME IN (...)` literallerini
(SRH: `OBJECT_NAME = '...'`, SRG: `SRV_IDENTIFIER IN (...)`) okuyup tablo satırlarını SÜZER (SQL'in
kendisi gibi); hükmü TAŞIMAZ. Dosya yazmaz, yol üretmez.

KOŞUM:   python tests/fixtures/publish_hub_kaydi/run.py                 (36/36, exit 0)
MUTASYON (reddedilen tasarım kaynağa METİN olarak enjekte edilir; gerçek dosya DEĞİŞMEZ).
CORE-07: düşen küme `_BEKLENEN_DUSEN` ile EŞİTLİKLE kıyaslanır — exit 1 beklenen kümeyle düştü ·
2 SAPMA · 3 KURULAMADI (çapa tam 1 kez değil / mutant derlenmedi):
  --mutasyon-oa2s        OA2S hükme girer                          -> H2/A2/C2/C4/Z1/Z3/Z6/Z7/Z10
  --mutasyon-istek       E071 bakılmaz                             -> H1/H3
  --mutasyon-yerel       `$` paket bakılmaz                        -> H1/H4/A1/Z5/Z11/Z13
  --mutasyon-yok-basari  bulunamayan/türetilemeyen = taşınabilir   -> H5/H7/H8b/H8c/Z12
  --mutasyon-ns          namespace'siz aday ad yok                 -> H8/H8b/Z3
  --mutasyon-ns-iwom     namespace'li IWOM = IWSG+_BE tahmini      -> H8/H8b/H8c
  --mutasyon-artik       birincil bulunsa da artık hükme girer     -> H8b
  --mutasyon-ns-yol      namespace uyarısında elle yol yok         -> H8/Z4
  --mutasyon-ayristirma  kolonsuz+sayısız gövde = boş sonuç        -> H10
  --mutasyon-ad          ad süzgeci yok (tırnak SQL'e girer)       -> H12/Z9
  --mutasyon-cli         CLI ölçmez                                -> C1/C2/C4
  --mutasyon-basarisiz   yayın başarısızken de ölçer               -> C3
  --mutasyon-atom        atom ölçmez                               -> A1/A2/A4/A6
  --mutasyon-atom-stdout atom ölçümü stdout'u yakalamaz            -> A6
  --mutasyon-z-yol       Z uyarısında SE03 elle yol yok            -> H1
  --mutasyon-tmp-tasarim `$TMP` = SAP tasarımı gerekçesi yok       -> H1/Z4
  --mutasyon-zincir-yok  zincir OKUNMAZ, ad türetilir (eski tasarım) -> H13/Z1/Z2/Z3/Z4/Z5/Z7/Z9/Z10/Z11/Z12/Z13/C4
  --mutasyon-zorunlu     okunan adlarda yalnız ilki hükme girer    -> Z5/Z11/Z12
  --mutasyon-aktif       1. tur süzgeci `IS_ACTIVE == "X"` (canlıda hiç X yok) -> Z6
  --mutasyon-aktif-sikilik yalnız `A` zorunlu, boş değer düşer      -> Z11
  --mutasyon-srh-surum   SRH sürüm süzgeci yok                     -> Z8
  --mutasyon-surum-ek    sürüm kolondan değil ad ekinden           -> Z8/Z10
  --mutasyon-kaynak-ayrimi okunamadı = boş (ad_kaynagi ayrımı yok) -> Z7/Z9
  --mutasyon-kayip      zorunlu kümede biri bulunduysa yeter     -> Z12
  --mutasyon-hepsi-pasif hepsi `I` ise hiçbiri zorunlu değil     -> Z13
  --mutasyon-zincir-ad   SRH/SRG'den okunan ad süzülmez            -> Z9
  --mutasyon-zincir-dusus zincir okunamazsa eski yol yerine ÖLÇÜLEMEDİ -> H10/Z7/Z9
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
    "--mutasyon-yok-basari": (CRS_YOL, [('    elif eksik or turetilemez:\n        out["hukum"] = "olculemedi"',
                                         '    elif False:\n        out["hukum"] = "olculemedi"')]),
    "--mutasyon-ns": (CRS_YOL, [("    if ns:\n        kokler.append(", "    if False:\n        kokler.append(")]),
    "--mutasyon-ns-iwom": (CRS_YOL, [('    iwom = [] if ns else [iwsg[0] + "_BE"]',
                                      '    iwom = [a + "_BE" for a in iwsg]')]),
    "--mutasyon-artik": (CRS_YOL, [("        hukme = birincil or bulunan ", "        hukme = bulunan ")]),
    "--mutasyon-ns-yol": (CRS_YOL, [('        out["notice"] += (_NS_ELLE_YOL % ns if ns else _Z_ELLE_YOL)',
                                     '        out["notice"] += ("" if ns else _Z_ELLE_YOL)')]),
    # ── B121 (#455 2. faz): SRH → SRG zinciri ──
    "--mutasyon-z-yol": (CRS_YOL, [('        out["notice"] += (_NS_ELLE_YOL % ns if ns else _Z_ELLE_YOL)',
                                    '        out["notice"] += (_NS_ELLE_YOL % ns if ns else "")')]),
    "--mutasyon-tmp-tasarim": (CRS_YOL, [("            out[\"notice\"] += _HUB_TMP_TASARIM\n",
                                          "            out[\"notice\"] += \"\"\n")]),
    "--mutasyon-zincir-yok": (CRS_YOL, [("        zincir = hub_zinciri_oku(adt, srvb, version)\n",
                                         "        zincir = {\"IWSG\": [], \"IWOM\": []}\n")]),
    "--mutasyon-zorunlu": (CRS_YOL, [("        if tur in zorunlu:", "        if False:")]),
    # aktif: 1. tur kodunun `IS_ACTIVE == "X"` süzgeci (canlı değer kümesi A/I ⇒ hiç çalışmaz)
    "--mutasyon-aktif": (CRS_YOL, [(" not in _SRG_PASIF] or ilgili", " == \"X\"] or ilgili")]),
    "--mutasyon-aktif-sikilik": (CRS_YOL, [(" not in _SRG_PASIF] or ilgili", " == \"A\"] or ilgili")]),
    "--mutasyon-srh-surum": (CRS_YOL, [(" and _srh_surumu_uyar(s, ver)})", "})")]),
    "--mutasyon-surum-ek": (CRS_YOL, [("    if sv:\n        return sv.isdigit()",
                                       "    if False:\n        return sv.isdigit()")]),
    "--mutasyon-kaynak-ayrimi": (CRS_YOL, [("        kaynak = \"turetildi_okunamadi\"\n",
                                            "        kaynak = \"turetildi_bos\"\n")]),
    # kapı-2 F2: zorunlu kümede "bir tanesi bulunduysa yeter" (kapının yeniden üretimi)
    "--mutasyon-kayip": (CRS_YOL, [("            kayip = sorted(set(zorunlu[tur]) - {s.get(\"OBJ_NAME\") for s in hukme})",
                                    "            kayip = [] if hukme else [tur]")]),
    # kapı-2 F3: "hepsi I ise hepsi zorunlu" dalı yok
    "--mutasyon-hepsi-pasif": (CRS_YOL, [(" not in _SRG_PASIF] or ilgili", " not in _SRG_PASIF]")]),
    "--mutasyon-zincir-ad": (CRS_YOL, [("    if not _HUB_AD_RE.match(a):\n        raise ValueError(\"SRH/SRG",
                                        "    if False:\n        raise ValueError(\"SRH/SRG")]),
    "--mutasyon-zincir-dusus": (CRS_YOL, [("        notu = (\"SRH→SRG zinciri OKUNAMADI",
                                           "        return {\"hukum\": \"olculemedi\", \"nesneler\": [], \"bilgi\": []}\n"
                                           "        notu = (\"SRH→SRG zinciri OKUNAMADI")]),
    "--mutasyon-ayristirma": (CRS_YOL, [('        if toplam is not None and (toplam.text or "").strip() == "0":\n'
                                         '            return []\n',
                                         "        return []\n")]),
    "--mutasyon-ad": (CRS_YOL, [('_HUB_AD_RE = re.compile(r"^[A-Z0-9_/]{1,40}$")',
                                 '_HUB_AD_RE = re.compile(r"^.{1,40}$")')]),
    "--mutasyon-cli": (CRS_YOL, [('    if hukum["published"] is True:\n        # #455',
                                  '    if False:\n        # #455')]),
    "--mutasyon-basarisiz": (CRS_YOL, [('    if hukum["published"] is True:\n        # #455',
                                        '    if True:\n        # #455')]),
    "--mutasyon-atom": (ATOM_YOL, [('        if hukum["published"] is True:\n            with _capture_stdout() as out_hub:',
                                    '        if False:\n            with _capture_stdout() as out_hub:')]),
    "--mutasyon-atom-stdout": (ATOM_YOL, [("            with _capture_stdout() as out_hub:",
                                           "            with contextlib.nullcontext(io.StringIO()) as out_hub:")]),
}

# CORE-07: her kipin DÜŞMESİ BEKLENEN vektör kümesi PİNLİDİR ve EŞİTLİKLE kıyaslanır.
# Çıkış: 0 taban yeşil · 1 mutasyon BEKLENEN kümeyle düştü · 2 SAPMA (fazlası da eksiği de) ·
# 3 KURULAMADI (çapa tam 1 kez değil / mutant derlenmedi) — run_battery `mutasyon_karari` tablosu.
_BEKLENEN_DUSEN = {
    "--mutasyon-oa2s": {"H2", "A2", "C2", "C4", "Z1", "Z3", "Z6", "Z7", "Z10"},
    "--mutasyon-istek": {"H1", "H3"},
    "--mutasyon-yerel": {"H1", "H4", "A1", "Z5", "Z11", "Z13"},
    "--mutasyon-yok-basari": {"H5", "H7", "H8b", "H8c", "Z12"},
    "--mutasyon-ns": {"H8", "H8b", "Z3"},
    "--mutasyon-ns-iwom": {"H8", "H8b", "H8c"},
    "--mutasyon-artik": {"H8b"},
    "--mutasyon-ns-yol": {"H8", "Z4"},
    "--mutasyon-ayristirma": {"H10"},
    "--mutasyon-ad": {"H12", "Z9"},
    "--mutasyon-cli": {"C1", "C2", "C4"},
    "--mutasyon-basarisiz": {"C3"},
    "--mutasyon-atom": {"A1", "A2", "A4", "A6"},
    "--mutasyon-atom-stdout": {"A6"},
    # B121 (#455 2. faz) — SRH → SRG zinciri
    "--mutasyon-z-yol": {"H1"},
    "--mutasyon-tmp-tasarim": {"H1", "Z4"},
    "--mutasyon-zincir-yok": {"H13", "Z1", "Z2", "Z3", "Z4", "Z5", "Z7", "Z9", "Z10", "Z11", "Z12", "Z13", "C4"},
    "--mutasyon-zorunlu": {"Z5", "Z11", "Z12"},
    "--mutasyon-aktif": {"Z6"},
    "--mutasyon-aktif-sikilik": {"Z11"},
    "--mutasyon-surum-ek": {"Z8", "Z10"},
    "--mutasyon-kaynak-ayrimi": {"Z7", "Z9"},
    "--mutasyon-kayip": {"Z12"},
    "--mutasyon-hepsi-pasif": {"Z13"},
    "--mutasyon-srh-surum": {"Z8"},
    "--mutasyon-zincir-ad": {"Z9"},
    "--mutasyon-zincir-dusus": {"H10", "Z7", "Z9"},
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
    try:
        kod = compile(kaynak, str(yol), "exec")
    except SyntaxError as exc:
        print(f"[KURULAMADI] {KIP}: mutant derlenmedi: {exc}")
        raise SystemExit(3)
    m = types.ModuleType(modul_adi)
    m.__file__ = str(yol)
    sys.modules[modul_adi] = m
    exec(kod, m.__dict__)                                    # noqa: S102 — test mutantı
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
    """srh/srg boşsa SRH→SRG zinciri kayıt döndürmez (eski yol). `srh_hata` yalnız zincir
    sorgularında fırlar (TADIR/E071 çalışır) — "zincir okunamadı → eski yol" vektörü için."""
    def __init__(self, tadir=(), e071=(), hata=None, ham=None, srh=(), srg=(), srh_hata=None):
        self.tadir, self.e071, self.hata, self.ham = list(tadir), list(e071), hata, ham
        self.srh, self.srg, self.srh_hata = list(srh), list(srg), srh_hata
        self.sorgular: list[str] = []

    def run_query(self, sql_query, row_number=100, decode=False):
        self.sorgular.append(sql_query)
        if self.hata:
            raise self.hata
        if self.ham is not None:
            return self.ham
        kolonlar = [k.strip() for k in re.match(r"\s*SELECT\s+(.*?)\s+FROM", sql_query).group(1).split(",")]
        if " FROM /IWFND/I_MED_SRH " in sql_query or " FROM /IWFND/I_MED_SRG " in sql_query:
            if self.srh_hata:
                raise self.srh_hata
            if "I_MED_SRH" in sql_query:
                m = re.search(r"OBJECT_NAME\s*=\s*'([^']*)'", sql_query)
                secilen = [s for s in self.srh if m and s["OBJECT_NAME"] == m.group(1)]
            else:
                ids = _in_liste(sql_query, "SRV_IDENTIFIER")
                secilen = [s for s in self.srg if s["SRV_IDENTIFIER"] in ids]
            return _xml(kolonlar, secilen)
        tablo = self.tadir if " FROM TADIR " in sql_query else self.e071
        turler, adlar = _in_liste(sql_query, "OBJECT"), _in_liste(sql_query, "OBJ_NAME")
        secilen = [s for s in tablo if s["OBJECT"] in turler and s["OBJ_NAME"] in adlar]
        return _xml(kolonlar, secilen)


def _t(ob, ad, paket):
    return {"OBJECT": ob, "OBJ_NAME": ad, "DEVCLASS": paket}


def _e(ob, ad, tr="SAHTE_TR_1"):
    return {"TRKORR": tr, "OBJECT": ob, "OBJ_NAME": ad}


def _srh(srvb, srv_id, surum="0001"):
    return {"SRV_IDENTIFIER": srv_id, "OBJECT_NAME": srvb, "SERVICE_VERSION": surum}


# IS_ACTIVE domain /IWFND/MED_MDL_ACTIVE_FLAG (DD07T, canlı ölçüm): A = Active, I = Inactive.
def _srg(srv_id, model, aktif="A"):
    return {"SRV_IDENTIFIER": srv_id, "MODEL_IDENTIFIER": model, "IS_ACTIVE": aktif}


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
    kontrol("H1 ⭐ IWSG+IWOM $TMP + istekte degil -> uyari + notice ($TMP ve E071 adli; $TMP = SAP "
            "tasarimi publish_locally; Z elle yol SE03)",
            o.get("hukum") == "uyari" and "yerel pakette ($TMP)" in n and "istekte" in n
            and "publish_locally" in n and "SE03" in n and "unpublish" not in n, _oz(o))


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


NSB = "/NSPC/" + B                       # namespace'li binding
NSG = "/NSPC/" + G                       # birincil IWSG adı
NSM = "/NSPC/" + B + "_MDL_0001_BE"      # Issue #455'in ölçtüğü model biçimi (IWSG+_BE DEĞİL)
NSPK = "/NSPC/SD001_CLC"


def h8_namespace():
    db = SahteDb(tadir=[_t("IWSG", G, "$TMP"), _t("IWOM", M, "$TMP")])
    o = CRS.hub_kaydi_olc(db, NSB, "0001")
    sorgu = next((q for q in db.sorgular if " FROM TADIR " in q), "")
    n = o.get("notice", "")
    kontrol("H8 ⭐ namespace'li binding + YALNIZ Z adli artik $TMP (Issue #455 kusurlu durum) -> uyari; "
            "sorguda iki IWSG adayi; notice Z→NS reddi + elle yol + IWOM turetilemez",
            o.get("hukum") == "uyari" and f"'{NSG}'" in sorgu and f"'{G}'" in sorgu
            and "Z→NS" in n and "MAINT_SERVICE" in n and "/NSPC/" in n and "türetilemez" in n, _oz(o))


def h8b_namespace_kontrol():
    # Issue #455'in ölçtüğü biçim: doğru kayıt namespace'li + paketli + istekli; Z artığı $TMP'de.
    # BİLİNÇLİ HÜKÜM = olculemedi: IWSG doğrulandı ama IWOM adı türetilemediği için ÖLÇÜLMEDİ
    # (tasinabilir demek ölçülmeyeni onaylamaktır; uyari demek doğru kayda sahte uyarıdır).
    db = SahteDb(tadir=[_t("IWSG", NSG, NSPK), _t("IWOM", NSM, NSPK),
                        _t("IWSG", G, "$TMP"), _t("IWOM", M, "$TMP")],
                 e071=[_e("IWSG", NSG), _e("IWOM", NSM)])
    o = CRS.hub_kaydi_olc(db, NSB, "0001")
    n = o.get("notice", "")
    artik = [b["obj_name"] for b in o.get("bilgi", []) if b.get("artik")]
    kontrol("H8b ⛔ KONTROL namespace'li dogru kayit paketli+istekli + Z artigi $TMP -> olculemedi "
            "(uyari DEGIL), hukum yalniz birincil IWSG, artik bilgide, IWOM turetilemez",
            o.get("hukum") == "olculemedi" and "TAŞINAMAZ" not in n and "türetilemez" in n
            and [x["obj_name"] for x in o.get("nesneler", [])] == [NSG] and artik == [G], _oz(o))


def h8c_namespace_artik_paketli():
    # Z artığı da paketli + istekli: `IWSG+_BE` tahmini artığın IWOM'unu bulup "tasinabilir" derdi —
    # oysa gerçek model (`…_MDL_0001_BE`) hiç ölçülmedi.
    db = SahteDb(tadir=[_t("IWSG", NSG, NSPK), _t("IWSG", G, "ZSD001_CLC"), _t("IWOM", M, "ZSD001_CLC")],
                 e071=[_e("IWSG", NSG), _e("IWSG", G), _e("IWOM", M)])
    o = CRS.hub_kaydi_olc(db, NSB, "0001")
    kontrol("H8c namespace'li + Z artigi IWSG/IWOM paketli -> olculemedi (IWOM tahminle 'tasinabilir' YOK)",
            o.get("hukum") == "olculemedi" and "türetilemez" in o.get("notice", ""), _oz(o))


def h10_kolonsuz_govde():
    ham = f'<?xml version="1.0"?><dataPreview:tableData {_NS}></dataPreview:tableData>'
    o = CRS.hub_kaydi_olc(SahteDb(ham=ham), B, "0001")
    kontrol("H10 kolonsuz + totalRows'suz yanit -> olculemedi 'olcumu dustu' (bos sonuc SAYILMAZ)",
            o.get("hukum") == "olculemedi" and "düştü" in o.get("notice", ""), _oz(o))


def h12_ad_suzgeci():
    db = kusurlu_db()
    o = CRS.hub_kaydi_olc(db, "ZSD001_X'O2", "0001")
    kontrol("H12 tirnakli ad -> olculemedi + SQL GONDERILMEZ (0 sorgu)",
            o.get("hukum") == "olculemedi" and len(db.sorgular) == 0 and o.get("ad_kaynagi") == "ad_gecersiz",
            f"{_oz(o)} sorgu={len(db.sorgular)} kaynak={o.get('ad_kaynagi')!r}")


def h13_surum_ve_salt_okur():
    db = kusurlu_db()
    o = CRS.hub_kaydi_olc(db, B.lower(), "1")
    # zincir boş: SRH (1) + TADIR + E071 = 3 sorgu; SRH boşsa SRG SORGULANMAZ
    kontrol("H13 kucuk harf ad + surum '1' -> _0001 adi bulunur; tum sorgular SELECT; zincir bos -> 3 sorgu",
            o.get("hukum") == "uyari" and all(q.lstrip().startswith("SELECT ") for q in db.sorgular)
            and len(db.sorgular) == 3 and "I_MED_SRH" in db.sorgular[0]
            and "'ZSD001_UI_X_O2'" in db.sorgular[0] and o.get("ad_kaynagi") == "turetildi_bos",
            f"{_oz(o)} sorgular={db.sorgular!r}"[:300])


# =============================================================================
# Z — SRH → SRG zinciri (B121, #455 2. faz): IWSG/IWOM adı OKUNUR, türetilmez
# =============================================================================
def z1_zincir_z_saglikli():
    # Z servis, zincir türetilenle AYNI adları döndürür: hüküm aynı, kaynak "zincir".
    db = SahteDb(tadir=saglikli_db().tadir, e071=saglikli_db().e071,
                 srh=[_srh(B, G)], srg=[_srg(G, M)])
    o = CRS.hub_kaydi_olc(db, B, "0001")
    kontrol("Z1 ⛔ KONTROL Z zincir bulundu + paketli/istekli -> tasinabilir, ad_kaynagi=zincir, SRG sorgulandi",
            o.get("hukum") == "tasinabilir" and o.get("ad_kaynagi") == "zincir"
            and any("I_MED_SRG" in q and f"'{G}'" in q for q in db.sorgular), _oz(o))


ZMDL = B + "_MDL_0001_BE"                # türetilen `_BE`'den FARKLI model adı (ayırt edici)


def z2_zincir_z_farkli_model():
    # Zincir modeli `…_MDL_0001_BE` diyor ve o $TMP'de; türetilen `…_0001_BE` hiç yok.
    # Türetme "IWOM bulunamadı → olculemedi" derdi; okuma gerçek kaydı bulup uyari verir.
    db = SahteDb(tadir=[_t("IWSG", G, "ZSD001_CLC"), _t("IWOM", ZMDL, "$TMP")],
                 e071=[_e("IWSG", G)], srh=[_srh(B, G)], srg=[_srg(G, ZMDL)])
    o = CRS.hub_kaydi_olc(db, B, "0001")
    kontrol("Z2 ⭐ Z zincir modeli turetilenden farkli + $TMP -> uyari (IWOM okunan adla olculdu)",
            o.get("hukum") == "uyari" and ZMDL in o.get("notice", "")
            and [x["obj_name"] for x in o.get("nesneler", [])] == [G, ZMDL], _oz(o))


def z3_zincir_ns_saglikli():
    # Issue #455'in ölçtüğü biçim + zincir kaydı: namespace'li IWSG/IWOM (`_MDL_`) paketli + istekli,
    # Z artığı $TMP'de. Zincirle IWOM ÖLÇÜLÜR ⇒ tasinabilir; artık yalnız bilgi.
    db = SahteDb(tadir=[_t("IWSG", NSG, NSPK), _t("IWOM", NSM, NSPK), _t("IWSG", G, "$TMP")],
                 e071=[_e("IWSG", NSG), _e("IWOM", NSM)], srh=[_srh(NSB, NSG)], srg=[_srg(NSG, NSM)])
    o = CRS.hub_kaydi_olc(db, NSB, "0001")
    artik = [b["obj_name"] for b in o.get("bilgi", []) if b.get("artik")]
    kontrol("Z3 ⭐ namespace'li zincir bulundu (_MDL_ IWOM) paketli+istekli + Z artigi $TMP -> tasinabilir, "
            "nesneler = NS IWSG + _MDL_ IWOM, artik bilgide",
            o.get("hukum") == "tasinabilir" and o.get("ad_kaynagi") == "zincir"
            and sorted(x["obj_name"] for x in o.get("nesneler", [])) == sorted([NSG, NSM]) and artik == [G],
            _oz(o))


def z4_zincir_ns_tmp():
    db = SahteDb(tadir=[_t("IWSG", NSG, "$TMP"), _t("IWOM", NSM, "$TMP")],
                 srh=[_srh(NSB, NSG)], srg=[_srg(NSG, NSM)])
    o = CRS.hub_kaydi_olc(db, NSB, "0001")
    n = o.get("notice", "")
    kontrol("Z4 ⭐ namespace'li zincir kaydi $TMP -> uyari; notice: $TMP SAP tasarimi + unpublish→MAINT_SERVICE "
            "+ /NSPC/ teknik ad + 403; IWOM 'turetilemez' YOK (okundu)",
            o.get("hukum") == "uyari" and "publish_locally" in n and "unpublish" in n and "MAINT_SERVICE" in n
            and "/NSPC/" in n and "403" in n and "türetilemez" not in n and NSM in n, _oz(o))


M2 = B + "_0001_EK_BE"


def z5_srg_coklu_aktif():
    # İki AKTİF model: ikisi de zorunlu. Biri paketli+istekli, öbürü $TMP ⇒ uyari (ilkine bakıp geçme YOK).
    db = SahteDb(tadir=[_t("IWSG", G, "ZSD001_CLC"), _t("IWOM", M, "ZSD001_CLC"), _t("IWOM", M2, "$TMP")],
                 e071=[_e("IWSG", G), _e("IWOM", M), _e("IWOM", M2)],
                 srh=[_srh(B, G)], srg=[_srg(G, M), _srg(G, M2)])
    o = CRS.hub_kaydi_olc(db, B, "0001")
    kontrol("Z5 SRG cok aktif model -> HEPSI zorunlu: biri $TMP -> uyari (notice ikinci modeli adlar)",
            o.get("hukum") == "uyari" and M2 in o.get("notice", "")
            and sorted(x["obj_name"] for x in o.get("nesneler", [])) == sorted([G, M, M2]), _oz(o))


def z6_srg_pasif_model():
    # Aktif model paketli+istekli; PASİF (eski) model $TMP'de ⇒ pasif hükme girmez ⇒ tasinabilir.
    db = SahteDb(tadir=[_t("IWSG", G, "ZSD001_CLC"), _t("IWOM", M, "ZSD001_CLC"), _t("IWOM", M2, "$TMP")],
                 e071=[_e("IWSG", G), _e("IWOM", M)],
                 srh=[_srh(B, G)], srg=[_srg(G, M2, aktif="I"), _srg(G, M)])
    o = CRS.hub_kaydi_olc(db, B, "0001")
    kontrol("Z6 SRG pasif (I) model $TMP + aktif (A) model saglikli -> tasinabilir (IS_ACTIVE suzgeci)",
            o.get("hukum") == "tasinabilir"
            and sorted(x["obj_name"] for x in o.get("nesneler", [])) == sorted([G, M]), _oz(o))


def z7_zincir_okunamadi():
    db = SahteDb(tadir=saglikli_db().tadir, e071=saglikli_db().e071,
                 srh_hata=SAPADTError("Failed to run query", status_code=400, response_text="x"))
    o = CRS.hub_kaydi_olc(db, B, "0001")
    kontrol("Z7 ⛔ KONTROL zincir sorgusu duser (ic tablo yok/degisti) -> ESKI yol: Z turetilmis ad "
            "saglikli -> tasinabilir; ad_kaynagi=turetildi_okunamadi + notu 'OKUNAMADI' + 'released'",
            o.get("hukum") == "tasinabilir" and o.get("ad_kaynagi") == "turetildi_okunamadi"
            and "OKUNAMADI" in o.get("ad_kaynagi_notu", "") and "released" in o.get("ad_kaynagi_notu", ""),
            f"{_oz(o)} notu={o.get('ad_kaynagi_notu', '')[:80]!r}")


def z8_srh_baska_surum():
    # SRH'de iki satır da SERVICE_VERSION = 0002: biri `_0002` adlı, öbürünün adı `_0001` ile BİTİYOR.
    # Kolon dolu ⇒ sürüm kolondan okunur ⇒ `_0001` için zincir BOŞ ⇒ eski yol (Z türetme).
    db = SahteDb(tadir=kusurlu_db().tadir,
                 srh=[_srh(B, B + "_0002", "0002"), _srh(B, G, "0002")],
                 srg=[_srg(B + "_0002", B + "_0002_BE"), _srg(G, M)])
    o = CRS.hub_kaydi_olc(db, B, "0001")
    kontrol("Z8 SRH yalniz SERVICE_VERSION=0002 (biri _0001 adli) -> zincir bos, eski yol: uyari, "
            "ad_kaynagi=turetildi_bos, SRG sorgulanmaz",
            o.get("hukum") == "uyari" and o.get("ad_kaynagi") == "turetildi_bos"
            and not any("I_MED_SRG" in q for q in db.sorgular), _oz(o))


ZSRV = B + "_SRV"                        # sürüm eki TAŞIMAYAN hub servis kimliği (ayırt edici)


def z10_srh_surum_kolonu():
    # SRV_IDENTIFIER `_0001` ile bitmiyor, sürüm yalnız SERVICE_VERSION kolonunda ⇒ zincir okunur.
    db = SahteDb(tadir=[_t("IWSG", ZSRV, "ZSD001_CLC"), _t("IWOM", ZSRV + "_BE", "ZSD001_CLC")],
                 e071=[_e("IWSG", ZSRV), _e("IWOM", ZSRV + "_BE")],
                 srh=[_srh(B, ZSRV, "1")], srg=[_srg(ZSRV, ZSRV + "_BE")])
    o = CRS.hub_kaydi_olc(db, B, "0001")
    kontrol("Z10 SRH SERVICE_VERSION='1' + ad sürüm ekisiz -> zincir okunur (kolon, ek DEGIL): tasinabilir",
            o.get("hukum") == "tasinabilir" and o.get("ad_kaynagi") == "zincir"
            and sorted(x["obj_name"] for x in o.get("nesneler", [])) == sorted([ZSRV, ZSRV + "_BE"]), _oz(o))


def z11_srg_bos_aktiflik():
    # IS_ACTIVE BOŞ (bilinmeyen) model $TMP + A model sağlıklı ⇒ boş değer SIKI yönde zorunlu ⇒ uyari.
    db = SahteDb(tadir=[_t("IWSG", G, "ZSD001_CLC"), _t("IWOM", M, "ZSD001_CLC"), _t("IWOM", M2, "$TMP")],
                 e071=[_e("IWSG", G), _e("IWOM", M), _e("IWOM", M2)],
                 srh=[_srh(B, G)], srg=[_srg(G, M), _srg(G, M2, aktif="")])
    o = CRS.hub_kaydi_olc(db, B, "0001")
    kontrol("Z11 SRG IS_ACTIVE bos (bilinmeyen) model $TMP -> SIKI yon: zorunlu -> uyari",
            o.get("hukum") == "uyari" and M2 in o.get("notice", ""), _oz(o))


def z12_srg_iki_aktif_biri_yok():
    # Z5'in kardeşi: iki A model zorunlu, TADIR'da yalnız biri (sağlıklı) var ⇒ eksik model ÖLÇÜLEMEDİ.
    # Notice yalnız BULUNAMAYAN adı yazar (bulunan M aday listesi olarak tekrar edilmez).
    db = SahteDb(tadir=[_t("IWSG", G, "ZSD001_CLC"), _t("IWOM", M, "ZSD001_CLC")],
                 e071=[_e("IWSG", G), _e("IWOM", M)],
                 srh=[_srh(B, G)], srg=[_srg(G, M), _srg(G, M2)])
    o = CRS.hub_kaydi_olc(db, B, "0001")
    n = o.get("notice", "")
    kontrol("Z12 SRG iki A model, TADIR'da yalniz biri -> olculemedi (tasinabilir DEGIL), notice yalniz eksik adi yazar",
            o.get("hukum") == "olculemedi" and f"IWOM={M2}" in n and f"{M}|" not in n and f"|{M2}" not in n, _oz(o))


def z13_srg_tek_pasif_model():
    # Tek model ve `I`: "hepsi I ise hepsi zorunlu" dalı. Model adı türetilenden FARKLI (ZMDL) ve $TMP'de;
    # türetilen `…_0001_BE` yok ⇒ dal silinirse IWOM eski yola düşer, bulunamaz, hüküm olculemedi olur.
    db = SahteDb(tadir=[_t("IWSG", G, "ZSD001_CLC"), _t("IWOM", ZMDL, "$TMP")],
                 e071=[_e("IWSG", G), _e("IWOM", ZMDL)],
                 srh=[_srh(B, G)], srg=[_srg(G, ZMDL, aktif="I")])
    o = CRS.hub_kaydi_olc(db, B, "0001")
    kontrol("Z13 SRG tek model IS_ACTIVE=I -> SIKI yon: yine zorunlu (okunan ad) -> uyari, ZMDL hukumde",
            o.get("hukum") == "uyari" and ZMDL in [x["obj_name"] for x in o.get("nesneler", [])], _oz(o))


def z9_srh_tirnakli_ad():
    # SAP'den okunan ad da SQL'e literal girer: tırnaklı değer süzgeçten geçmez ⇒ zincir okunamadı.
    kotu = "ZSD001_X'_0001"
    db = SahteDb(tadir=kusurlu_db().tadir, srh=[_srh(B, kotu)], srg=[_srg(kotu, "ZSD001_Y_BE")])
    o = CRS.hub_kaydi_olc(db, B, "0001")
    kontrol("Z9 SRH'den tirnakli ad -> SQL'e GIRMEZ (hicbir sorguda yok), eski yol: uyari",
            o.get("hukum") == "uyari" and o.get("ad_kaynagi") == "turetildi_okunamadi"
            and not any("X'_" in q for q in db.sorgular), f"{_oz(o)} sorgular={len(db.sorgular)}")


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
            and "yerel pakette ($TMP)" in r.get("hub_kaydi_notice", "") and "publish_notice" not in r, _aoz(r))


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


class _SohbetliDb(SahteDb):
    """Gerçek SAPClient gibi stdout'a yazan sorgu ucu (MCP stdio'da protokol kanalı)."""
    def run_query(self, sql_query, row_number=100, decode=False):
        print("SAHTE_SOHBET sorgu kosuyor")
        return super().run_query(sql_query, row_number, decode)


def a6_arac_stdout_kirletmez():
    db = _SohbetliDb(tadir=kusurlu_db().tadir)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        r = _arac(db)
    kontrol("A6 hub olcumunun stdout sohbeti MCP stdout'una SIZMAZ (client_log'a gider)",
            "SAHTE_SOHBET" not in buf.getvalue() and "SAHTE_SOHBET" in r.get("client_log", "")
            and (r.get("hub_kaydi") or {}).get("hukum") == "uyari", f"{_aoz(r)} stdout={buf.getvalue()[:80]!r}")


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


def c4_cli_zincir():
    db = SahteDb(tadir=saglikli_db().tadir, e071=saglikli_db().e071, srh=[_srh(B, G)], srg=[_srg(G, M)])
    rc, c = _cli(db)
    kontrol("C4 CLI zincirli saglikli -> exit 0 + '[OK] hub kaydı' + 'ad kaynağı' satiri (SRH zincirinden OKUNDU)",
            rc == 0 and "[OK] hub kaydı" in c and "ad kaynağı:" in c and "I_MED_SRH" in c,
            f"rc={rc} cikti={c[-240:]!r}")


def main() -> int:
    if KIP:
        print(f"[MUTASYON] {KIP} — reddedilen tasarim metin olarak enjekte edildi (gercek kaynak DEGISMEDI)")
    atom.get_active_tier = lambda: "DEV"                     # type: ignore[assignment]
    atom._get_client = lambda: ARAC["client"]                # type: ignore[assignment]
    CRS.csrf = lambda a: "TOK"                               # type: ignore[assignment]
    for bolum in (h1_kusur, h2_saglikli_kontrol, h3_istekte_degil, h4_yerel_ama_istekte,
                  h5_bulunamadi, h6_sql_hatasi, h7_iwom_eksik, h8_namespace, h8b_namespace_kontrol,
                  h8c_namespace_artik_paketli, h10_kolonsuz_govde,
                  h12_ad_suzgeci, h13_surum_ve_salt_okur,
                  z1_zincir_z_saglikli, z2_zincir_z_farkli_model, z3_zincir_ns_saglikli, z4_zincir_ns_tmp,
                  z5_srg_coklu_aktif, z6_srg_pasif_model, z7_zincir_okunamadi, z8_srh_baska_surum,
                  z9_srh_tirnakli_ad, z10_srh_surum_kolonu, z11_srg_bos_aktiflik,
                  z12_srg_iki_aktif_biri_yok, z13_srg_tek_pasif_model,
                  a1_arac_kusur, a2_arac_saglikli_kontrol, a3_arac_yayin_basarisiz,
                  a4_arac_sorgusuz_istemci_kontrol, a5_tek_kaynak, a6_arac_stdout_kirletmez,
                  c1_cli_kusur, c2_cli_saglikli_kontrol, c3_cli_yayin_basarisiz, c4_cli_zincir):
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
        dusen = {ad.split()[0] for ad, ok, _ in SONUC if not ok}
        beklenen = _BEKLENEN_DUSEN[KIP]
        if dusen != beklenen:
            print(f"[SAPMA] {KIP}: beklenen={sorted(beklenen)} dusen={sorted(dusen)} "
                  f"fazla={sorted(dusen - beklenen)} eksik={sorted(beklenen - dusen)} -> exit 2")
            return 2
        print(f"[BEKLENEN] {KIP}: dusen kume = beklenen {sorted(beklenen)}")
        return 1
    return 0 if gecen == len(SONUC) else 1


if __name__ == "__main__":
    sys.exit(main())
