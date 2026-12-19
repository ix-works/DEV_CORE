# -*- coding: utf-8 -*-
"""deploy_common_package.py — Ortak paketi (varsayılan ZSD000_CLC) SAP'ye deploy eder.

README Adım 7'nin script'i. `sap_client.SAPClient` (sap_adt_lib wrapper) üzerinden, bağımlılık
sırasıyla deploy eder:
  1) ortak value-help CDS'leri (cds/*.cds)            → create_cds_view + activate
  2) ekran-üreteç FUGR + FM (functions/*.func.abap)   → create_function_group + create_function_module
                                                          + set_function_module_source(activate=True)
  3) ALV template programları (programs/*.prog.abap)  → create_object('program') + push_object (upload+activate)

EKRAN ÜRETECİ ÇEKİRDEK KURULUMU (`--kaynak`, 2026-12-19):
  proje    → (VARSAYILAN) projenin ortak paketi (<source_root>/<MOD>/<PKG>/…) — eski davranış
             BİREBİR (paket dizini yoksa `[FAIL] Paket dizini yok`, çıkış 1).
  cekirdek → YALNIZ çekirdek kurulum paketi `playbook/templates/screen-gen/` (`kurulum.json`
             sırası): yapılar → tablo tipleri → FG → FM (kaynak + aktivasyon) → metin havuzu →
             RFC doğrulaması. Proje dizini HİÇ taranmaz; `--package` yalnız HEDEF SAP paketidir
             (CDS / program / projenin FM kaynağı yazılmaz). Plan satırları = yazım listesi.
  Çekirdek dalının ön koşulları (biri tutmazsa `[DUR]`, çıkış 4, HİÇBİR ŞEY yazılmaz):
    · 6 kit objesinden BİRİ SAP'de zaten VARSA (FM: read_function_module; yapı / tablo tipi / FG:
      object_exists — salt-okur) → projenin kopyası otoritedir; bilerek yazmak için
      `--uzerine-yaz`. Varlık ölçülemezse de DUR. Dry-run SAP'ye bağlanmaz: varlık ÖLÇÜLMEDİ.
    · Projenin `master_language`'i TR değilse → paket metinleri yalnız TR (README §Dil);
      bilerek TR kurmak için `--tr-metin-kabul`. (dry-run da bu nedenle 4 döner.)
  `--tt-field-aciklama "<metin>"`: ZSD000_TT_SCREEN_FIELD açıklaması (verilmezse öneri metni,
  planda "AÇIKLAMA ÖNERİ — kullanıcı onaylar").
  `--dogrula`: SALT-OKUR — hiçbir şey yazmaz; obje varlığı + etkin olmayan nesne listesi +
  metin havuzu kıyası + RFC.
  İki adım ARAÇLA YAZILAMAZ ve plan/sonuçta `EKSİK ADIM` olarak görünür:
    · FG metin havuzu (M01–M07): FG ucuna yazma yolu ölçülmedi → SE37/SE80 metin öğeleri (README).
      `/textelements/functiongroups/<fg>/source/symbols` OKUNUR ve paketteki metinlerle
      kıyaslanır (okunamazsa ÖLÇÜLEMEDİ — "tamam" sayılmaz).
    · RFC (Remote-Enabled): ADT'den yazma yolu ölçülmedi → SE37 tek tık. FM metadata'sı OKUNUR
      (`processingType="rfc"` beklenir).
  Çıkış (cekirdek): 0 = TAMAM · 1 = obje FAIL / paket bozuk / eksik argüman · 3 = EKSİK ADIM
  (TAMAM DEĞİL) · 4 = DUR (ön koşul; açık bayrak gerekir). `--dry-run` SAP'ye dokunmaz.

⛔ PAKET YARATMAZ (ADR 0005-C: paket yaratmayı operatör yapar) — paket SAP'de yoksa önce operatöre yarattır.
⛔ Standart objeye dokunmaz; tüm objeler Z'li (ADR 0005). RFC-enable YAPMAZ
   (SE37 'Remote-Enabled Module' tek-tık manuel; bkz. adt-fugr-functions.md §3) — sonda hatırlatır.

Kullanım:
    python scripts/deploy_common_package.py --transport <TR>
    python scripts/deploy_common_package.py --transport <TR> --package ZSD000_CLC --source-root <source_root>/SD --cwd <conn_dir>
    python scripts/deploy_common_package.py --dry-run        # sadece deploy planını göster (SAP'ye dokunmaz)
    python scripts/deploy_common_package.py --kaynak cekirdek --package <HEDEF_PAKET> --dry-run
    python scripts/deploy_common_package.py --kaynak cekirdek --package <HEDEF_PAKET> --transport <TR>
    python scripts/deploy_common_package.py --kaynak cekirdek --dogrula
"""
import argparse
import json
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

from sap_adt_lib import set_explicit_working_dir
from sap_client import SAPClient
import sys as _pc_sys
from pathlib import Path as _pc_Path
_pc_sys.path.insert(0, str(_pc_Path(__file__).resolve().parents[0]))
from utils.project_config import project_root, cfg, SOURCE_ROOT_NAME  # K12: kaynak-klasor adi config'ten

# Çekirdek kurulum paketi — CORE dosyası olduğu için yolu __file__'dan türetmek meşrudur
# (proje tarafı ASLA __file__'dan türetilmez; o `project_root()`dan gelir).
CEKIRDEK_PAKET = Path(__file__).resolve().parents[1] / "playbook" / "templates" / "screen-gen"
URETEC_FM = "ZSD000_FM_SCREEN_GEN"

# TR açıklamalar (obje adına göre; yoksa generic fallback). ADR 0005-D: TR text zorunlu.
DESCRIPTIONS = {
    "ZSD000_I_BPNAME":      "Ortak VH - Is Ortagi Adi",
    "ZSD000_I_VKORGVH":     "Ortak VH - Satis Organizasyonu",
    "ZSD000_I_SHIPTYPEVH":  "Ortak VH - Sevkiyat Turu",
    "ZSD000_FG_SCREEN_GEN": "Ekran + GUI Status Ureteci (FUGR)",
    "ZSD000_FM_SCREEN_GEN": "Dynpro Ekrani + GUI Status Ureteci (RFC)",
    "ZSD000_P_ALV_TEMP1":   "ALV Template - Docking",
    "ZSD000_P_ALV_TEMP2":   "ALV Template - Custom Container",
    "ZSD000_P_ALV_TEMP3":   "ALV Template - Split (Master-Detail)",
}


def desc(name: str) -> str:
    return DESCRIPTIONS.get(name, f"{name} (ortak paket objesi)")


def _name_from(path: Path, suffix: str) -> str:
    """Dosya adından obje adını çıkar (çok-parçalı uzantıyı sıyır: .func.abap / .prog.abap / .cds)."""
    n = path.name
    return n[: -len(suffix)] if n.endswith(suffix) else path.stem


# --- çekirdek kurulum paketi --------------------------------------------------------------
class PaketHatasi(Exception):
    """Çekirdek kurulum paketi eksik/bozuk — kurulum BAŞLAMAZ (dry-run dahil)."""


_DDL_ETIKET = re.compile(r"^\s*@EndUserText\.label\s*:\s*'((?:[^']|'')*)'\s*$", re.M)
_DDL_BAS = re.compile(r"^\s*define\s+structure\s+([a-z0-9_/]+)\s*\{", re.I | re.M)
_DDL_ALAN = re.compile(r"^\s*([a-z0-9_]+)\s*:\s*([a-z0-9_/]+)\s*;\s*$", re.I)


def yapi_alanlari(metin: str, beklenen_ad: str) -> tuple:
    """`define structure` kaynağı → (etiket, [{'name','type'}]). Biçim dışı satır PaketHatasi.

    Yalnız bu paketin kullandığı biçim desteklenir (veri elemanı tipli düz alanlar); include,
    yorum ya da başka anotasyon görülürse sessizce atlanmaz — PaketHatasi."""
    m_bas = _DDL_BAS.search(metin)
    if not m_bas or m_bas.group(1).upper() != beklenen_ad.upper():
        raise PaketHatasi(f"{beklenen_ad}: `define structure {beklenen_ad.lower()}` satırı yok")
    m_et = _DDL_ETIKET.search(metin)
    if not m_et:
        raise PaketHatasi(f"{beklenen_ad}: @EndUserText.label yok")
    govde = metin[m_bas.end():]
    if "}" not in govde:
        raise PaketHatasi(f"{beklenen_ad}: kapanış `}}` yok")
    alanlar = []
    for satir in govde[:govde.index("}")].splitlines():
        if not satir.strip():
            continue
        m = _DDL_ALAN.match(satir)
        if not m:
            raise PaketHatasi(f"{beklenen_ad}: ayrıştırılamayan alan satırı: {satir.strip()!r}")
        alanlar.append({"name": m.group(1).upper(), "type": m.group(2).lower()})
    if not alanlar:
        raise PaketHatasi(f"{beklenen_ad}: alan yok")
    return m_et.group(1).replace("''", "'"), alanlar


def metin_havuzu(metin: str) -> dict:
    """symbols biçimi (`@MaxLength:NN` + `SYM=metin`, boş satır ayraç) → {SYM: metin}.
    @MaxLength aşımı ya da yinelenen sembol PaketHatasi."""
    out, cur_max = {}, None
    for satir in metin.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        s = satir.rstrip()
        m = re.match(r"@MaxLength:(\d+)$", s)
        if m:
            cur_max = int(m.group(1))
            continue
        m = re.match(r"(\S{1,3})=(.*)$", s)
        if m:
            sym, txt = m.group(1).upper(), m.group(2)
            if cur_max is None or len(txt) > cur_max:
                raise PaketHatasi(f"metin havuzu {sym}: @MaxLength yok ya da aşıldı "
                                  f"({len(txt)} > {cur_max})")
            if sym in out:
                raise PaketHatasi(f"metin havuzu: {sym} iki kez")
            out[sym] = txt
            cur_max = None
    if not out:
        raise PaketHatasi("metin havuzu boş")
    return out


def cekirdek_paketi_yukle(kok: Path = None) -> list:
    """`kurulum.json` → plan satırları. Her satır: (tur, ad, dosya|None, aciklama, ek-sözlük).
    Eksik dosya / bozuk yapı / bilinmeyen tür → PaketHatasi (sessiz atlama YOK)."""
    kok = kok or CEKIRDEK_PAKET
    mf = kok / "kurulum.json"
    if not mf.is_file():
        raise PaketHatasi(f"manifest yok: {mf}")
    try:
        man = json.loads(mf.read_text(encoding="utf-8"))
    except ValueError as e:
        raise PaketHatasi(f"manifest JSON değil: {e}")
    plan = []
    bilinen = {"structure", "tabletype", "function_group", "function_module", "textpool", "rfc"}
    for o in man.get("objeler", []):
        tur, ad = o.get("tur"), (o.get("ad") or "").upper()
        if tur not in bilinen or not ad:
            raise PaketHatasi(f"manifest satırı tanınmıyor: {o}")
        dosya = (kok / o["dosya"]) if o.get("dosya") else None
        if tur in ("structure", "function_module", "textpool") and (dosya is None or not dosya.is_file()):
            raise PaketHatasi(f"{ad}: paket dosyası yok ({o.get('dosya')})")
        if tur in ("structure", "tabletype", "function_group", "function_module") \
                and not (o.get("aciklama") or "").strip():
            raise PaketHatasi(f"{ad}: TR açıklama boş (ADR 0005-D)")
        ek = dict(o)
        if tur == "structure":
            etiket, alanlar = yapi_alanlari(dosya.read_text(encoding="utf-8"), ad)
            if etiket != o["aciklama"]:
                raise PaketHatasi(f"{ad}: manifest açıklaması ≠ kaynak etiketi ({etiket!r})")
            ek["alanlar"] = alanlar
        elif tur == "textpool":
            ek["metinler"] = metin_havuzu(dosya.read_text(encoding="utf-8"))
        elif tur == "function_module":
            if not re.search(rf"^\s*FUNCTION\s+{re.escape(ad)}\b",
                             dosya.read_text(encoding="utf-8"), re.I | re.M):
                raise PaketHatasi(f"{ad}: kaynakta `FUNCTION {ad.lower()}` satırı yok")
        plan.append((tur, ad, dosya, o.get("aciklama", ""), ek))
    if not plan:
        raise PaketHatasi("manifest obje listesi boş")
    return plan


_ETIKET = {"structure": "yapi", "tabletype": "ttyp", "function_group": "fugr",
           "function_module": "fm", "textpool": "MANUEL", "rfc": "MANUEL"}


def _cekirdek_plan_satiri(tur: str, ad: str, aciklama: str, ek: dict) -> str:
    if tur == "textpool":
        return (f"  [{'MANUEL':>7}] {ad} metin havuzu ({len(ek['metinler'])} sembol: "
                f"{', '.join(sorted(ek['metinler']))}) — EKSİK ADIM: araç YAZAMAZ (SE80/SE37 "
                f"metin öğeleri, README); kurulum sonunda okunup doğrulanır")
    if tur == "rfc":
        return (f"  [{'MANUEL':>7}] {ad} Remote-Enabled — EKSİK ADIM: SE37 → Özellikler → "
                f"'Remote-Enabled Module'; kurulum sonunda metadata okunur (processingType=rfc)")
    oneri = "  [AÇIKLAMA ÖNERİ — kullanıcı onaylar]" if ek.get("aciklama_oneri") else ""
    return f"  [{_ETIKET[tur]:>7}] {ad}  — {aciklama}{oneri}"


def _metin_havuzu_oku(client, fg: str) -> tuple:
    """FG metin havuzunu ADT'den OKU. (dict|None, not).

    Uç ölçüldü (2026-12-19, S/4 2025): GET …/textelements/functiongroups/<fg>/source/symbols
    → 200, gövde `push_textpool` symbols biçimi. `?version=active` bu uçta ÖLÇÜLMEDİ (program
    ucunda ölçülü) → parametresiz okunur; SE80'de metinler etkinleştirilmeden kaydedilmişse
    bu okuma etkin olmayan sürümü de görebilir — README 'Doğrulanmamış kısımlar'."""
    from push_textpool import SUB_CTYPE                         # tek kaynak: yazma aracının tip tablosu
    from utils.ad_politikasi import url_segmenti as _adt_seg   # tek kaynak: ADT yol parçası
    adt = client.adt_client
    url = (f"{adt.url.rstrip('/')}/sap/bc/adt/textelements/functiongroups/{_adt_seg(fg)}"
           f"/source/symbols")
    try:
        r = adt._request_with_csrf_retry(
            "get", url, headers=adt._get_headers(accept_type=SUB_CTYPE["symbols"]), timeout=30)
        icerik = getattr(r, "content", None)
        metin = bytes(icerik).decode("utf-8") if isinstance(icerik, (bytes, bytearray)) else (r.text or "")
    except Exception as e:  # okuma koşamadı = ÖLÇÜLEMEDİ (yok DEĞİL)
        return None, f"okuma koşmadı: {type(e).__name__}: {e}"
    if r.status_code != 200:
        return None, f"HTTP {r.status_code}"
    try:
        return metin_havuzu(metin), "okundu"
    except PaketHatasi as e:
        return {}, f"okundu ama boş/biçim dışı ({e})"


def _rfc_oku(client, fm: str) -> tuple:
    """FM metadata → processingType. (deger|None, not)."""
    try:
        sonuc = client.read_function_module(fm, include_source=False)
    except Exception as e:
        return None, f"okuma koşmadı: {type(e).__name__}: {e}"
    if sonuc.get("status") != "found":
        return None, f"FM bulunamadı ({sonuc.get('probe')})"
    m = re.search(r'processingType="([^"]*)"', sonuc.get("metadata") or "")
    return (m.group(1) if m else None), ("okundu" if m else "metadata'da processingType yok")


def _elle_adim_dogrula(client, tur: str, ad: str, ek: dict) -> tuple:
    """Elle adımı (metin havuzu / RFC) OKUYARAK doğrula — kurulum ve --dogrula ORTAK hükmü.
    (sonuc_satiri|None, eksik_mesaji|None)."""
    if tur == "textpool":
        okunan, not_ = _metin_havuzu_oku(client, ad)
        if okunan is None:
            return None, (f"{ad} metin havuzu ÖLÇÜLEMEDİ ({not_}) — SE37/SE80'de M01–M07 var mı "
                          f"bakın (README)")
        if okunan != ek["metinler"]:
            fark = sorted(k for k in set(okunan) | set(ek["metinler"])
                          if okunan.get(k) != ek["metinler"].get(k))
            return None, (f"{ad} metin havuzu EKSİK/FARKLI ({', '.join(fark)}) — "
                          f"README §metin havuzu reçetesi")
        return (ad, True, f"metin havuzu doğrulandı ({len(okunan)} sembol)"), None
    deger, not_ = _rfc_oku(client, ad)
    if deger == "rfc":
        return (ad, True, "RFC doğrulandı (processingType=rfc)"), None
    return None, (f"{ad} RFC DEĞİL (processingType={deger!r}; {not_}) — SE37 → Özellikler → "
                  f"'Remote-Enabled Module' + etkinleştir")


def _onceden_var(client, plan: list) -> tuple:
    """Kit objelerinin SAP'de varlığını SALT-OKUR ölç (yazmadan ÖNCE). (var_olanlar, olculemeyen).
    FM: read_function_module · yapı / tablo tipi / FG: object_exists (404 = yok; başka hata yükselir)."""
    var, olculemeyen = [], []
    for tur, ad, _d, _a, _e in plan:
        if tur not in _DOGRULA_TIP:
            continue
        try:
            if tur == "function_module":
                bulundu = client.read_function_module(ad, include_source=False).get("status") == "found"
            else:
                bulundu = client.object_exists(ad, _DOGRULA_TIP[tur][0])
        except Exception as e:  # ölçülemedi ≠ yok
            olculemeyen.append(f"{ad} ({type(e).__name__}: {e})")
            continue
        if bulundu:
            var.append(ad)
    return var, olculemeyen


def _cekirdek_kur(client, plan: list, paket: str, tr: str, onceden: tuple = ()) -> tuple:
    """Çekirdek planını uygula. (results, eksik_adimlar) — results: (ad, ok, not).
    `onceden`: yazmadan önce SAP'de var olduğu ölçülen objeler (yalnız --uzerine-yaz ile gelinir)."""
    results, eksik = [], []
    for tur, ad, dosya, aciklama, ek in plan:
        try:
            if tur == "structure":
                ok = client.create_structure(ad, ek["alanlar"], aciklama, paket, transport=tr)
                ok = bool(ok) and bool(client.activate_object(ad, "structure"))
                results.append((ad, ok, "yapı create+activate"))
            elif tur in ("tabletype", "function_group") and ad in onceden:
                # --uzerine-yaz: önceden vardı. Create ucu "zaten var"da sisteme göre True (405) ya da
                # False (400) döner — ikisi de yazım DEĞİLDİR. Çağrılmaz; tanımı ve paketi değişmez.
                results.append((ad, True, "önceden vardı — yaratılmadı; tanımı ve paketi DEĞİŞMEDİ"))
            elif tur == "tabletype":
                ok = client.create_table_type(ad, ek["satir_tipi"], aciklama, paket, transport=tr,
                                              access_type=ek.get("erisim", "standard"),
                                              key_kind=ek.get("anahtar", "nonUnique"))
                # create 404'te de True dönebiliyor → kanıt aktivasyondur
                ok = bool(ok) and bool(client.activate_object(ad, "tabletype"))
                results.append((ad, ok, "tablo tipi create+activate"))
            elif tur == "function_group":
                ok = bool(client.create_function_group(ad, aciklama, paket, transport=tr))
                results.append((ad, ok, "FG yaratıldı" if ok else "FG yaratılamadı (create_function_group False)"))
            elif tur == "function_module":
                name, fg, src = ad, ek["grup"], dosya.read_text(encoding="utf-8")
                client.create_function_module(name, fg, aciklama, transport=tr)       # idempotent (shell)
                res = client.adt_client.set_function_module_source(name, fg, src, transport=tr, activate=True)
                # Hüküm kütüphanenin KENDİ `success`'inden (Q188: aktivasyon sonucu yoksa/dict
                # değilse "aktive edildi" VARSAYILMAZ). Proje dalındaki `.get(..., True)` kalıbı
                # bilerek kopyalanmadı.
                ok = isinstance(res, dict) and res.get("success") is True
                results.append((name, ok, f"FG={fg} + source+activate"))
            elif tur in ("textpool", "rfc"):
                satir, mesaj = _elle_adim_dogrula(client, tur, ad, ek)
                results.extend([satir] if satir else [])
                eksik.extend([mesaj] if mesaj else [])
        except Exception as e:  # idempotent-tolerant: logla, devam et
            results.append((ad, False, f"{type(e).__name__}: {e}"))
    return results, eksik


def _hedef_aciklama_uygula(plan: list, ad: str, metin) -> None:
    """`--tt-field-aciklama`: öneri açıklamasını kullanıcının verdiği metinle değiştir."""
    if metin is None:
        return
    metin = metin.strip()
    if not metin:
        raise PaketHatasi(f"{ad}: --tt-field-aciklama boş olamaz (ADR 0005-D)")
    for i, (tur, a, dosya, _acik, ek) in enumerate(plan):
        if a == ad:
            ek = dict(ek, aciklama_oneri=False)
            plan[i] = (tur, a, dosya, metin, ek)
            return
    raise PaketHatasi(f"{ad}: planda yok")


#: `--dogrula` için tür → (object_exists tipi, aktivasyon worklist hedef tipi)
_DOGRULA_TIP = {"structure": ("structure", "TABL"), "tabletype": ("tabletype", "TTYP"),
                "function_group": ("functiongroup", "FUGR"), "function_module": ("function", "FUGR/FF")}


def _cekirdek_dogrula(client, plan: list) -> tuple:
    """SALT-OKUR doğrulama (hiçbir şey yazmaz). (results, eksik)."""
    from sap_adt_lib import aktivasyon_worklist_sondasi
    results, eksik, hedefler = [], [], []
    for tur, ad, _d, _a, ek in plan:
        if tur in _DOGRULA_TIP:
            tip, wl_tip = _DOGRULA_TIP[tur]
            try:
                var = client.object_exists(ad, tip)
            except Exception as e:  # okuma koşamadı = ÖLÇÜLEMEDİ (yok DEĞİL)
                eksik.append(f"{ad} varlık ÖLÇÜLEMEDİ ({type(e).__name__}: {e})")
                continue
            if var:
                results.append((ad, True, "SAP'de var"))
                hedefler.append({"name": ad, "type": wl_tip})
            else:
                eksik.append(f"{ad} SAP'de YOK — kurulum komutunu koşun")
        elif tur in ("textpool", "rfc"):
            satir, mesaj = _elle_adim_dogrula(client, tur, ad, ek)
            results.extend([satir] if satir else [])
            eksik.extend([mesaj] if mesaj else [])
    if hedefler:
        dogru, sebep, kalan = aktivasyon_worklist_sondasi(client.adt_client, hedefler)
        if dogru is True:
            results.append(("aktiflik", True, f"etkin olmayan nesne listesinde yok ({sebep})"))
        elif dogru is False:
            eksik.append("etkin olmayan sürümü bekleyen nesne var: "
                         + ", ".join(sorted({str(k.get('name')) for k in kalan})) + " — etkinleştirin")
        else:
            eksik.append(f"aktiflik ÖLÇÜLEMEDİ ({sebep})")
    return results, eksik


def _cekirdek_main(args) -> int:
    """`--kaynak cekirdek`: YALNIZ kurulum paketi objeleri. Proje dizini HİÇ taranmaz;
    `--package` yalnız hedef SAP paketidir (cds/program/proje FM'i yazılmaz)."""
    try:
        plan = cekirdek_paketi_yukle()
        _hedef_aciklama_uygula(plan, "ZSD000_TT_SCREEN_FIELD", args.tt_field_aciklama)
    except PaketHatasi as e:
        print(f"[FAIL] Çekirdek kurulum paketi bozuk ({CEKIRDEK_PAKET}): {e}", file=sys.stderr)
        return 1

    kip = "DOĞRULAMA (salt-okur)" if args.dogrula else ("dry-run" if args.dry_run else "KURULUM")
    print(f"=== Ekran üreteci çekirdek kurulumu [{kip}] — hedef SAP paketi: "
          f"{args.package or '(verilmedi)'} — kaynak: ÇEKİRDEK ({CEKIRDEK_PAKET}) ===")
    for tur, ad, _d, aciklama, ek in plan:
        print(_cekirdek_plan_satiri(tur, ad, aciklama, ek))
    print("  TAMAM ölçütü: tüm objeler aktif + metin havuzu paketle aynı + processingType=rfc. "
          "Biri eksikse çıkış 3 (TAMAM DEĞİL).")
    if not args.dogrula:
        print("  Varlık: dry-run'da ÖLÇÜLMEDİ (SAP'ye bağlanmaz). Gerçek koşu yazmadan önce 6 objenin "
              "varlığını okur; biri varsa ya da okunamazsa DUR (çıkış 4, hiçbir şey yazılmaz)."
              if args.dry_run else
              "  Varlık: yazmadan önce 6 objenin varlığı okunur; biri varsa ya da okunamazsa DUR.")

    if args.dogrula:
        client = SAPClient()
        results, eksik = _cekirdek_dogrula(client, plan)
        return _sonuc_yaz(results, eksik, dogrula=True)

    # F5 kayıtlı karar: paket metinleri yalnız TR. Proje dili TR değilse açık bayrak ister.
    dil = str(cfg("master_language") or "").strip().upper()
    if dil != "TR" and not args.tr_metin_kabul:
        print(f"[DUR] Projenin master_language'i {dil or '(yok)'} — paket metinleri (açıklamalar, "
              f"metin havuzu, FM içi fonksiyon metinleri) YALNIZ TR. Bilerek TR kurmak için "
              f"--tr-metin-kabul verin; çeviri yolu README §Dil.", file=sys.stderr)
        return 4

    if args.dry_run:
        print("\n(dry-run — SAP'ye dokunulmadı)")
        print("Sonra: aynı komutu --dry-run olmadan --package <HEDEF_PAKET> --transport <TR> ile "
              "koşun; bitince --dogrula.")
        return 0

    if not args.transport or not args.package:
        print("[FAIL] --transport ve --package (hedef SAP paketi) zorunlu. Transport: "
              "list_transports.py --modifiable-only ile öğren, KULLANICIYA SOR (asla uydurma). "
              "Paket YARATILMAZ (ADR 0005-C).", file=sys.stderr)
        return 1

    client = SAPClient()
    # README "proje kopyası otoritedir": kit objelerinden BİRİ bile SAP'de varsa açık bayraksız
    # HİÇBİR obje yazılmaz (başka pakette duran FG'ye FM yazıp "TAMAM" demek dahil).
    var, olculemeyen = _onceden_var(client, plan)
    if olculemeyen:
        print(f"[DUR] SAP'de var mı ÖLÇÜLEMEDİ: {', '.join(olculemeyen)} — hiçbir şey yazılmadı.",
              file=sys.stderr)
        return 4
    if var and not args.uzerine_yaz:
        print(f"[DUR] SAP'de zaten var: {', '.join(var)} — hiçbir şey yazılmadı. Projenin kendi "
              f"kopyası otoritedir (README). Çekirdek kopyasını bilerek yazmak için --uzerine-yaz; "
              f"yalnız kontrol için --dogrula.", file=sys.stderr)
        return 4
    if var:
        print(f"  [UYARI] SAP'de zaten var: {', '.join(var)}; --uzerine-yaz verildi — çekirdek "
              f"kopyası yazılıyor.")
    results, eksik = _cekirdek_kur(client, plan, args.package, args.transport, onceden=tuple(var))
    return _sonuc_yaz(results, eksik, dogrula=False)


def _sonuc_yaz(results: list, eksik: list, dogrula: bool) -> int:
    print("\n=== Sonuç ===")
    fail = 0
    for name, ok, note in results:
        print(f"  {'[OK]  ' if ok else '[FAIL]'} {name}  {('— ' + note) if note else ''}")
        if not ok:
            fail += 1
    for e in eksik:
        print(f"  [EKSİK ADIM] {e}")
    if fail:
        print(f"\n[FAIL] {fail} obje kurulamadı — yukarıyı incele, kullanıcıya raporla "
              "(başarılı deme).", file=sys.stderr)
        return 1
    if eksik:
        print(f"\n[EKSİK] Kurulum TAMAM DEĞİL — {len(eksik)} eksik adım "
              f"(playbook/templates/screen-gen/README.md). Adımları yapıp --dogrula koşun.",
              file=sys.stderr)
        return 3
    print("\n[OK] Ekran üreteci doğrulandı — kurulum TAMAM." if dogrula
          else "\n[OK] Ekran üreteci kuruldu — kurulum TAMAM.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Ortak paketi SAP'ye deploy et")
    ap.add_argument("--transport", help="Transport request (ZORUNLU; --dry-run hariç)")
    ap.add_argument("--package", default=None,
                    help="proje: ortak paket (varsayılan ZSD000_CLC) · cekirdek: hedef SAP paketi (zorunlu)")
    ap.add_argument("--source-root", default=SOURCE_ROOT_NAME + "/SD", help="Paketin bulunduğu kök (varsayılan <source_root>/SD)")
    ap.add_argument("--cwd", help=".conn_adt içeren çalışma dizini")
    ap.add_argument("--kaynak", choices=("proje", "cekirdek"), default="proje",
                    help="proje (varsayılan, eski davranış) · cekirdek: yalnız ekran üreteci kurulum paketi")
    ap.add_argument("--dogrula", action="store_true", help="cekirdek: SALT-OKUR doğrulama, hiçbir şey yazmaz")
    ap.add_argument("--uzerine-yaz", action="store_true", help="cekirdek: kit objelerinden biri SAP'de varken de kur (yapı ve FM yeniden yazılır; TT ve FG dokunulmaz)")
    ap.add_argument("--tr-metin-kabul", action="store_true",
                    help="cekirdek: master_language TR değilken TR metinlerle kur")
    ap.add_argument("--tt-field-aciklama", default=None,
                    help="cekirdek: ZSD000_TT_SCREEN_FIELD açıklaması (verilmezse öneri metni)")
    ap.add_argument("--dry-run", action="store_true", help="Sadece planı göster, SAP'ye dokunma")
    args = ap.parse_args()

    if args.cwd:
        set_explicit_working_dir(args.cwd)

    if args.kaynak == "cekirdek":
        if args.dogrula and args.dry_run:
            ap.error("--dogrula ve --dry-run birlikte verilemez (--dogrula zaten salt-okurdur)")
        return _cekirdek_main(args)
    yalniz_cekirdek = [b for b, v in (("--dogrula", args.dogrula), ("--uzerine-yaz", args.uzerine_yaz),
                                      ("--tr-metin-kabul", args.tr_metin_kabul),
                                      ("--tt-field-aciklama", args.tt_field_aciklama is not None)) if v]
    if yalniz_cekirdek:
        ap.error(f"{', '.join(yalniz_cekirdek)} yalnız --kaynak cekirdek ile geçerlidir")
    args.package = args.package or "ZSD000_CLC"

    # --- PROJE dalı: 2026-12-19 öncesiyle BİREBİR ---
    pkg_dir = (lambda _p: _p if _p.is_absolute() else (project_root() / _p))(Path(args.source_root)) / args.package
    if not pkg_dir.is_dir():
        print(f"[FAIL] Paket dizini yok: {pkg_dir}", file=sys.stderr)
        return 1

    cds_files = sorted((pkg_dir / "cds").glob("*.cds"))
    fm_files = sorted((pkg_dir / "functions").glob("*.func.abap"))
    prog_files = sorted((pkg_dir / "programs").glob("*.prog.abap"))

    # Deploy planı (bağımlılık sırası)
    plan = []
    for f in cds_files:
        plan.append(("cds", _name_from(f, ".cds"), f))
    for f in fm_files:
        plan.append(("fm", _name_from(f, ".func.abap"), f))
    for f in prog_files:
        plan.append(("program", _name_from(f, ".prog.abap"), f))

    print(f"=== Ortak paket deploy planı: {args.package} ({pkg_dir}) ===")
    for kind, name, _ in plan:
        print(f"  [{kind:>7}] {name}  — {desc(name)}")
    if not plan:
        print("[FAIL] Deploy edilecek obje bulunamadı.", file=sys.stderr)
        return 1

    if args.dry_run:
        print("\n(dry-run — SAP'ye dokunulmadı)")
        print("Sonra: --transport <TR> ile çalıştır; bitince SE37'de ZSD000_FM_SCREEN_GEN → Remote-Enabled Module.")
        return 0

    if not args.transport:
        print("[FAIL] --transport zorunlu. list_transports.py --modifiable-only ile öğren, "
              "KULLANICIYA SOR (asla uydurma).", file=sys.stderr)
        return 1

    client = SAPClient()
    tr = args.transport
    results = []  # (name, ok, note)

    for kind, name, f in plan:
        src = f.read_text(encoding="utf-8")
        try:
            if kind == "cds":
                client.create_cds_view(name, src, desc(name), args.package, transport=tr)
                ok = client.activate_object(name, "cds")
                results.append((name, bool(ok), "create+activate"))

            elif kind == "fm":
                fg = name.replace("_FM_", "_FG_")
                client.create_function_group(fg, desc(fg), args.package, transport=tr)       # idempotent
                client.create_function_module(name, fg, desc(name), transport=tr)            # idempotent (shell)
                res = client.adt_client.set_function_module_source(name, fg, src, transport=tr, activate=True)
                ok = bool(res.get("activation", {}).get("success", True)) if isinstance(res, dict) else True
                results.append((name, ok, f"FG={fg} + source+activate"))

            elif kind == "program":
                client.create_object("program", name, args.package, desc(name), transport=tr)  # shell (idempotent)
                res = client.push_object(name, "program", transport=tr, source_file=str(f))     # upload+activate
                ok = bool(res.get("success", False)) if isinstance(res, dict) else bool(res)
                results.append((name, ok, res.get("error", "") if isinstance(res, dict) else ""))

        except Exception as e:  # idempotent-tolerant: zaten-var vb. logla, devam et
            results.append((name, False, f"{type(e).__name__}: {e}"))

    print("\n=== Sonuç ===")
    fail = 0
    for name, ok, note in results:
        print(f"  {'[OK]  ' if ok else '[FAIL]'} {name}  {('— ' + note) if note else ''}")
        if not ok:
            fail += 1

    print("\n⚠️ SON ADIM (manuel): SE37 → ZSD000_FM_SCREEN_GEN → Attributes → "
          "Processing Type = Remote-Enabled Module (SOAP-RFC çağrısı için ŞART). "
          "Bkz. playbook/adt-fugr-functions.md §3.")
    if fail:
        print(f"\n[FAIL] {fail} obje deploy edilemedi — yukarıyı incele, kullanıcıya raporla "
              "(başarılı deme).", file=sys.stderr)
        return 1
    print("\n[OK] Ortak paket deploy edildi.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
