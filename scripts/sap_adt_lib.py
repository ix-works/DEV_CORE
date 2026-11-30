#!/usr/bin/env python3
"""
SAP ADT API Library
Common functions for SAP ADT (ABAP Development Tools) API operations
"""
import re
import time
import html
import xml.etree.ElementTree as ET
import requests
import base64
import os
import json
import sys
from pathlib import Path
from typing import Optional, Dict, Any
from urllib3.exceptions import InsecureRequestWarning
from dotenv import load_dotenv

# Windows konsolu/pipe'i cp1252'dir: non-ASCII basmak UnicodeEncodeError ile COKER
# (exit 1 -> gercek FAIL'den ayirt edilemez). C-ENC-01 / check_console_utf8.py
for _akis in (sys.stdout, sys.stderr):
    try:
        _akis.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:
        pass

# Ensure scripts directory is in path for imports
_scripts_dir = Path(__file__).parent
if str(_scripts_dir) not in sys.path:
    sys.path.insert(0, str(_scripts_dir))
from utils.ad_politikasi import url_segmenti as _adt_seg  # noqa: E402 — Q393 P2a: ADT yol parcasi tek kaynak
from utils.cds_metin import cds_kod_metni  # noqa: E402,F401 — #412 düzeltme 4: yeniden dışa açım (tek kaynak)

# Import auth providers for BTP cloud support
try:
    from auth.i_auth_provider import IAuthProvider
    from auth.basic_auth_provider import BasicAuthProvider
    from auth.jwt_auth_provider import JWTAuthProvider
    from auth.service_key_auth_provider import ServiceKeyAuthProvider
    from auth.saml_auth_provider import SAMLAuthProvider, detect_saml_system
    from auth import create_auth_provider
    AUTH_PROVIDERS_AVAILABLE = True
except ImportError:
    # If auth providers are not available, fall back to basic auth
    AUTH_PROVIDERS_AVAILABLE = False
    detect_saml_system = lambda x: False
    IAuthProvider = None  # type: ignore
    BasicAuthProvider = None  # type: ignore
    JWTAuthProvider = None  # type: ignore
    ServiceKeyAuthProvider = None  # type: ignore
    SAMLAuthProvider = None  # type: ignore
    create_auth_provider = None  # type: ignore

# Suppress SSL warnings for self-signed certs (default: verify=false)
if os.getenv('ADT_SAP_SSL_VERIFY', 'false').lower() not in ('true', '1', 'yes'):
    requests.packages.urllib3.disable_warnings(category=InsecureRequestWarning)


# =============================================================================
# Custom Exception Classes
# =============================================================================

class SAPADTError(Exception):
    """Base exception for all SAP ADT errors"""

    def __init__(self, message, status_code=None, response_text=None, endpoint=None,
                 t100_degiskenleri=None, **kwargs):
        self.message = message
        self.status_code = status_code
        self.response_text = response_text
        self.endpoint = endpoint
        # PR #427 F1: T100KEY-* değerleri. Çağıran KESİLMİŞ gövde veriyorsa TAM gövdeden
        # ayrıştırıp burada verir (409 CTS_WBO_API 019'da V3/V4 ~600. karakterden sonradır);
        # verilmezse elindeki gövdeden ayrıştırılır. Ağ yok, istisna atmaz.
        self.t100_degiskenleri = (t100_degiskenleri if t100_degiskenleri is not None
                                  else t100_degiskenleri_oku(response_text))
        super().__init__(self.message)

    def __str__(self):
        if self.status_code:
            return f"[{self.status_code}] {self.message}"
        return self.message


_T100_GIRDI_RE = re.compile(r"<entry\s+key=[\"'](T100KEY-[A-Z0-9]+)[\"']\s*>\s*([^<]*?)\s*</entry>")


def t100_degiskenleri_oku(govde):
    """SAP hata gövdesindeki `T100KEY-*` girdileri → {'T100KEY-V3': ..., ...}. Yoksa {}.

    PR #427 F1: istisna gövdesi `[:500]` kesilince 409 `CTS_WBO_API 019`'un V3/V4'ü kayboluyordu
    (gerçekçi gövde ~719 kr, V3 ~618.). Değerler istisna ANINDA tam gövdeden okunur. Ağ yok,
    istisna atmaz; gövde XML değilse de düz desenle çalışır (bozuk gövde = boş sözlük)."""
    if not govde:
        return {}
    try:
        return {k: v for k, v in _T100_GIRDI_RE.findall(str(govde))}
    except Exception:  # noqa: BLE001
        return {}


class SAPConnectionError(SAPADTError):
    """Error connecting to SAP system"""
    pass


class SAPAuthenticationError(SAPADTError):
    """Authentication failed (401/403)"""
    pass


class SAPObjectNotFoundError(SAPADTError):
    """Object not found (404)"""
    pass


class SAPObjectExistsError(SAPADTError):
    """Object already exists"""
    pass


class SAPLockError(SAPADTError):
    """Object is locked by another user"""

    def __init__(self, message, lock_owner=None, **kwargs):
        super().__init__(message, **kwargs)
        self.lock_owner = lock_owner


class SAPActivationError(SAPADTError):
    """Object activation failed"""

    def __init__(self, message, errors=None, **kwargs):
        super().__init__(message, **kwargs)
        self.errors = errors or []


class SAPValidationError(SAPADTError):
    """Invalid input or configuration"""
    pass


class SAPTransportError(SAPADTError):
    """Transport-related error"""
    pass


# ── Q359 (2026-10-12): kilit BIRAKILAMADI uyarısı — TEK KAYNAK ────────────────────────────
# `unlock_object` artık tüm stratejiler düşünce `False` döner. Her çağıran AYNI metni basar
# (çağıran başına ayrı metin = ayrışan ikinci gerçek). ⛔ Metin SM12'de kilidi SİLMEYİ /
# BIRAKMAYI ÖNERMEZ: enqueue kilidi silmek ajanın işi değildir (ADR 0005-C) — yalnız
# "kontrol et" der; karar kullanıcıdadır. Akış kesilmez, yeniden deneme yapılmaz.
KILIT_BIRAKILAMADI_IMZA = "[WARN] KILIT BIRAKILAMADI"


def kilit_birakilamadi_uyarisi(obje: str = '') -> str:
    """`unlock_object` False döndüğünde basılacak tek satırlık uyarı (yazma sonucu DEĞİŞMEZ)."""
    ad = obje or '<OBJE>'
    return (f"      {KILIT_BIRAKILAMADI_IMZA}: {ad} — tum unlock stratejileri basarisiz; "
            f"kilit acik kalmis olabilir (lock_released=False). Yazma sonucu DEGISMEDI. "
            f"SM12'de bu objenin kilidini KONTROL ET; silme/birakma karari kullanicidadir "
            f"(ADR 0005-C). Bir sonraki push 409/423 verirse sebep bu olabilir.")


# ── ADT datapreview/freestyle: SATIR BAŞINA 255 KARAKTER SINIRI ──────────────────────────
# ÖLÇÜLDÜ (2026-10-03, DEV, yalnız T000 SELECT; kontrol gruplu): SAP freestyle ucu sorgu
# metnini satır satır okur ve 255 karakterden uzun satırın devamını KESER. 309 karakterlik
# tek satır → 400 `A Boolean expression was expected in "MTEX"` (kesim tam 255. karakterde,
# `mtext` kelimesinin ortasında); aynı sorgu çok satırlı yazılınca 200; 213 karakter tek
# satır 200. Hata mesajı kesilen kelimeyi gösterir — SEBEBİ değil. Eski "5'ten fazla OR /
# WHERE terim sayısı → 400" teşhisi büyük olasılıkla bu sınırın yansımasıydı (uzun WHERE =
# uzun satır). ⚠ Her 400 bu değildir: kısa ama 400 veren vakalar ayrı sebeplidir
# (playbook/adt-mcp.md "adt_sql_query" bölümü).
SQL_SATIR_SINIRI = 255


class SQLSatirKirilamadi(SAPValidationError):
    """255'ten uzun bir satır, literal/yorum bölünmeden kırılamıyor — sorgu GÖNDERİLMEDİ."""
    pass


def _sql_satir_parcalari(satir):
    """Bir satırı (boşluk, atom) çiftlerine ayır; literal ve yorum TEK atomdur.

    Atom = boşluk içermeyen ardışık metin; ama `'...'` (iç `''` kaçışlı), `` `...` `` (iç
    ```` `` ```` kaçışlı) ve satır-sonu yorumu (literal dışındaki `"` → satır sonuna kadar)
    içlerindeki boşlukla BÖLÜNMEZ. Kapanmamış literal satır sonuna kadar atom sayılır.
    Doner: [(onceki_bosluk, atom), ...] + son kuyruk boşluğu (atılır).
    """
    parcalar = []
    i, n = 0, len(satir)
    while i < n:
        j = i
        while j < n and satir[j] in ' \t':
            j += 1
        bosluk = satir[i:j]
        if j >= n:
            break
        k = j
        while k < n and satir[k] not in ' \t':
            c = satir[k]
            if c == '"':                      # satır-sonu yorumu: geri kalanın tamamı tek atom
                k = n
                break
            if c in ("'", '`'):
                k += 1
                while k < n:
                    if satir[k] == c:
                        if k + 1 < n and satir[k + 1] == c:   # '' / `` kaçışı
                            k += 2
                            continue
                        k += 1
                        break
                    k += 1
                continue
            k += 1
        parcalar.append((bosluk, satir[j:k]))
        i = k
    return parcalar


def _sql_devam_satiri_basi(atom):
    """Kırılan satırın devamı `*` ile başlayacaksa önüne TEK boşluk koy.

    Freestyle ucu sütun-1 `*`'ı tam-satır yorumu sayar (ölçüldü 2026-10-03: `COUNT(` ⏎
    `* )` → 400 "INTO is invalid here"; ` * )` → 200).
    """
    return (' ' + atom) if atom.startswith('*') else atom


def sql_satirlarini_kir(sorgu, sinir=SQL_SATIR_SINIRI):
    """ADT freestyle'a gidecek sorguda `sinir`dan uzun HER satırı boşluk noktasından kır.

    · Satır ≤ `sinir` ise DOKUNULMAZ; hiçbir satır uzun değilse girdi AYNEN döner (satır sonu
      biçimi dahil — CRLF girdi kısaysa CRLF kalır).
    · Kırma yalnız literal/backtick/yorum DIŞINDAKİ boşlukta olur; kırılan boşluk satır
      sonuna dönüşür (SQL'de ikisi de ayırıcıdır). Eklenen satır sonu, girdide ilk görülen
      satır sonudur (yoksa `\\n`).
    · ⚠ TEK İSTİSNA — sütun-1 `*`: freestyle ucu satır başındaki `*`'ı TAM-SATIR YORUMU
      sayar (ölçüldü 2026-10-03, DEV T000: `COUNT(` ⏎ `* ) AS cnt …` → 400 "INTO is invalid
      here"; aynı metin `*` önünde tek boşlukla → 200). Bu yüzden `*` ile başlayan her devam
      satırına TEK BOŞLUK öneki eklenir (uzunluk hesabına dahil). Bu önek olmadan kırma
      anlamı DEĞİŞTİRİRDİ; önekle anlam korunur.
    · Tek bir atom (literal, yorum ya da boşluksuz ifade) tek başına `sinir`ı aşıyorsa kırma
      YAPILMAZ: `SQLSatirKirilamadi` fırlar ve sorgu gönderilmez. (Literalin ortadan
      bölünmesi değeri değiştirir; satırın gönderilmesi SAP'de kesilip başka bir hata
      mesajıyla 400 döner — ikisi de sessiz yanlışa daha yakındır.)
    · `*` ile başlayan tam-satır yorumu bölünemez (ikinci parça kod olurdu) → aynı hata.
    · Uzunluk KARAKTER cinsindendir; ölçüm ASCII sorgularla yapıldı (çok baytlı karakterde
      sınırın bayt mı karakter mi olduğu ÖLÇÜLMEDİ).
    """
    if not sorgu:
        return sorgu
    satirlar = re.split(r'(\r\n|\r|\n)', sorgu)
    if all(len(s) <= sinir for s in satirlar[0::2]):
        return sorgu
    ayiricilar = satirlar[1::2]
    yeni_ss = ayiricilar[0] if ayiricilar else '\n'
    cikti = []
    for idx, satir in enumerate(satirlar):
        if idx % 2 == 1:                      # ayırıcı: aynen
            cikti.append(satir)
            continue
        if len(satir) <= sinir:
            cikti.append(satir)
            continue
        if satir.startswith('*'):
            raise SQLSatirKirilamadi(
                f"SQL satırı {len(satir)} karakter (sınır {sinir}) ve '*' tam-satır yorumu — "
                f"bölünemez. Yorumu kısalt ya da sil. Sorgu GÖNDERİLMEDİ.")
        parcalar = _sql_satir_parcalari(satir)
        parcalar_kirik, cur = [], ''
        for bosluk, atom in parcalar:
            # İlk atom: satır başı girintisi korunur; sığmıyorsa girinti atılır.
            aday = (cur + bosluk + atom) if cur else (bosluk + atom)
            if not cur and len(aday) > sinir:
                aday = _sql_devam_satiri_basi(atom)
            if len(aday) <= sinir:
                cur = aday
                continue
            if len(_sql_devam_satiri_basi(atom)) > sinir:
                tur = ('literal' if atom[:1] in ("'", '`') else
                       'yorum' if atom[:1] == '"' else 'boşluksuz ifade')
                onek = (f" (`*` ile başladığı için tek boşluk önekiyle "
                        f"{len(_sql_devam_satiri_basi(atom))}; freestyle sütun-1 `*`'ı tam-satır "
                        f"yorumu sayar)" if atom.startswith('*') else "")
                raise SQLSatirKirilamadi(
                    f"SQL satırı kırılamadı: tek bir {tur} {len(atom)} karakter{onek} (satır sınırı "
                    f"{sinir}; ADT freestyle uzun satırı keser). Başı: {atom[:60]!r}. "
                    f"Literali kısalt/böl (LIKE, ayrı koşul) ya da ifadeye boşluk ekle. "
                    f"Sorgu GÖNDERİLMEDİ.")
            parcalar_kirik.append(cur)
            cur = _sql_devam_satiri_basi(atom)
        if cur:
            parcalar_kirik.append(cur)
        cikti.append(yeni_ss.join(parcalar_kirik))
    return ''.join(cikti)


# ── ADT lock yanıtı: MODIFICATION_SUPPORT sözleşmesi (known-errors.md §12.7 + §12.7b) ──
# Alan adı + sarmalayıcı yol CANLI ÖLÇÜLDÜ (2026-08-09, DDLS kilidi):
#   asx:abap / asx:values / DATA / MODIFICATION_SUPPORT   (alan adları BÜYÜK HARF)
#
# 🔴 DEĞER SÖZLEŞMESİ ÖLÇÜLDÜ VE DÜZELTİLDİ (2026-08-10; 8 obje / 2 paket / 2 tip):
#   · DDLS → alan BOŞ (3/3)
#   · CLAS → `NoModification` (5/5) — ve bu 5 sınıfın hepsi o gün BAŞARIYLA push edildi
# ⇒ Değer OBJE TİPİNE bağlıdır (paket/transport eksenine değil) ve CLAS için **NORMAL**dir.
#   Sağlıklı sınıf da, transport'a kayıtlı olmayan sınıf da aynı değeri döndürür ⇒ değerin
#   AYIRT EDİCİ GÜCÜ YOK: tek başına ne "engel" ne de "sorun var" anlamına gelir.
#
# ⛔ ÖNCEKİ SÜRÜMÜN HATASI (aynı gün, #99 — ders olarak DURUYOR): değerin anlamı DIŞ
#   REFERANSTAN (abap-adt-api `AdtLock`) alınmıştı, kodun kendi notu *"bizde CANLI ÖRNEĞİ
#   YOK"* diye itiraf ediyordu ve buna rağmen o değere göre `SAPLockError` fırlatan bir KAPI
#   kuruldu. Sonuç: TÜM class-push yolu kapandı (2026-07-28'e kadar sorunsuz çalışıyordu).
#   DERS: ölçülmemiş bir değere göre KAPI KURMA — ölç, ölçemiyorsan yalnız KAYDET.
#
# Değer bugün yalnız TEŞHİS BAĞLAMI olarak taşınır (`_last_lock_modification_support`);
# akışı kesmez. §12.7'nin gerçek vakası PUT'un 423'ünde yakalanır (set_object_source).
# Karşılaştırma harf-durumundan bağımsız ama TAM EŞİTLİK ile yapılır:
#   · alt-dizge arama YASAK → 'NoModificationAllowed' gibi bilinmeyen bir değer eşleşmez
#   · casefold → sürüm/sistem farkı yalnız harf-durumundaysa sinyal kaçmaz
# Bilinmeyen/boş/eksik değer de aynı şekilde nötrdür (fail-safe).
LOCK_MODIFICATION_SUPPORT_FIELD = 'MODIFICATION_SUPPORT'
LOCK_NO_MODIFICATION = 'nomodification'   # casefold edilmiş karşılaştırma değeri


OTURUM_IZI_ONEKI = '[ADT-OTURUM]'
_OTURUM_CEREZ_RE = re.compile(r'^(SAP_SESSIONID|sap-contextid|MYSAPSSO2)', re.IGNORECASE)


def _oturum_izi_ozeti(cerez_basligi):
    """`Cookie:` başlığı → 'ad=sha8,…' (yalnız oturum çerezleri; ham değer DÖNMEZ)."""
    import hashlib
    parca = []
    for kv in (cerez_basligi or '').split(';'):
        ad, _, deger = kv.strip().partition('=')
        if ad and _OTURUM_CEREZ_RE.match(ad):
            parca.append('%s=%s' % (ad, hashlib.sha256(deger.encode('utf-8', 'replace')).hexdigest()[:8]))
    return ','.join(sorted(parca)) or '-'


def _oturum_izi_kancasi(nesil):
    """`ADT_SESSION_TRACE` yanıt kancası (Q364②). Kanca hatası isteği ASLA bozmaz."""
    def _kanca(yanit, *a, **k):
        try:
            istek = yanit.request
            yol = (istek.path_url or '').split('?', 1)[0]
            set_adlari = sorted({c.name for c in yanit.cookies if _OTURUM_CEREZ_RE.match(c.name)})
            print('%s nesil=%d %s %s -> %s istek-cerez=%s yanit-set=%s' % (
                OTURUM_IZI_ONEKI, nesil, istek.method, yol, yanit.status_code,
                _oturum_izi_ozeti(istek.headers.get('Cookie')), ','.join(set_adlari) or '-'),
                file=sys.stderr)
        except Exception:
            pass
        return yanit
    return _kanca


# T-ADT-OTURUM-LOGOFF (2026-10-29) — SAHİPSİZ OTURUM KAPATMA (best-effort).
# Sorun: istemci stateful ADT oturumu (`x-sap-adt-sessiontype: stateful`) açar ama hiçbir yerde
# kapatmaz; süreç bitince ya da `new_session()` eski kavanozu atınca SAP tarafında oturum
# zaman aşımına kadar yaşar (uzun ömürlü MCP sürecinin oturumu süreç başından beri açık kalır).
# ⛔ DARALTMA: bu, sahipsiz oturum BİRİKİMİNİ keser; bir DEV'de görülen "400 Session not found"
#    vakasının kök nedeni DOĞRULANMADI — kapatmanın o vakayı çözdüğü İDDİA EDİLMEZ.
# YÖNTEM (canlı ölçüldü 2026-10-29, on-prem S/4 DEV, salt-okur GET; ölçüt = eski çerezlerle jar
# DIŞINDAN yeniden oynatılan istek eski bağlamı buluyor mu):
#   · kontrol (kapatma yok)                  → yeniden oynatma 200, yeni `sap-contextid` SET YOK
#   · `GET /sap/public/bc/icf/logoff`         → 200, `SAP_SESSIONID_*` silinir; oynatma 400 "Session Timed Out"
#   · aynı çerezle `x-sap-adt-sessiontype: stateless` → `sap-contextid` silinir; oynatma 400
#   · `?sap-sessioncmd=close`                 → ETKİSİZ (oynatma 200) — KULLANILMAZ
# ⇒ Basic/JWT: ICF logoff (güvenlik oturumu + bağlamı birlikte biter); başarısızsa bağlam düşürme.
# ⇒ SAML: güvenlik oturumu çerez DOSYASINDAN gelir ve süreçler arasında PAYLAŞILIR — ICF logoff
#    öbür süreçlerin oturumunu da öldürür ⇒ YALNIZ bu sürecin stateful bağlamı düşürülür.
# Ağ adımı TEK deneme (`max_retries=0`, kısa zaman aşımı): süreç çıkışını bekletmez. Hata
# yutulur, stderr'e tek satır; çerez/parola/token değeri ASLA basılmaz.
ICF_LOGOFF_YOLU = '/sap/public/bc/icf/logoff'
OTURUM_BAGLAM_DUSURME_YOLU = '/sap/bc/adt/compatibility/graph'
OTURUM_KAPATMA_ZAMAN_ASIMI = (3, 5)
_KAPATMA_GEREKEN_CEREZ_RE = re.compile(r'^(SAP_SESSIONID|sap-contextid)', re.IGNORECASE)


def _oturumu_kapat(sess, url, saml, neden):
    """`sess`'in SAP oturumunu kapat (best-effort). Dönüş: kısa durum etiketi (test/iz için).

    Etiketler: `oturum-yok` (kavanozda oturum çerezi yok → AĞ ÇAĞRISI YAPILMAZ) ·
    `icf-logoff` · `baglam-dusuruldu` · `basarisiz:<sebep>`. İstisna FIRLATMAZ.
    """
    try:
        if sess is None or not url:
            return 'oturum-yok'
        try:
            adlar = {c.name for c in sess.cookies}
        except Exception:   # çerez kavanozu olmayan (sahte/yerine konmuş) oturum: kapatılacak şey yok
            return 'oturum-yok'
        if not any(_KAPATMA_GEREKEN_CEREZ_RE.match(a) for a in adlar):
            return 'oturum-yok'
        baglam_var = any(a.lower().startswith('sap-contextid') for a in adlar)
        from requests.adapters import HTTPAdapter
        from requests.hooks import dispatch_hook
        adapter = HTTPAdapter(max_retries=0)

        def _gonder(yol, ek_baslik):
            istek = sess.prepare_request(requests.Request('GET', url.rstrip('/') + yol,
                                                          headers=ek_baslik))
            yanit = adapter.send(istek, timeout=OTURUM_KAPATMA_ZAMAN_ASIMI, verify=sess.verify)
            try:
                dispatch_hook('response', sess.hooks, yanit)   # ADT_SESSION_TRACE açıksa iz düşer
            except Exception:
                pass
            return yanit

        sonuc = None
        try:
            if not saml:
                y = _gonder(ICF_LOGOFF_YOLU, {'Accept': '*/*'})
                if 200 <= y.status_code < 400:
                    sonuc = 'icf-logoff'
                else:
                    sonuc = 'basarisiz:icf-logoff-%d' % y.status_code
            if sonuc != 'icf-logoff' and baglam_var:
                y = _gonder(OTURUM_BAGLAM_DUSURME_YOLU, {'Accept': 'application/xml',
                                                         'x-sap-adt-sessiontype': 'stateless'})
                if 200 <= y.status_code < 400:
                    sonuc = 'baglam-dusuruldu'
                else:
                    sonuc = 'basarisiz:baglam-%d' % y.status_code
            elif sonuc is None:
                sonuc = 'oturum-yok'
        finally:
            try:
                adapter.close()
            except Exception:
                pass
    except Exception as hata:   # ağ hatası / zaman aşımı / kapanmış yorumlayıcı
        sonuc = 'basarisiz:%s' % type(hata).__name__
    if sonuc.startswith('basarisiz'):
        try:
            print('%s oturum kapatilamadi (%s): %s — SAP tarafinda zaman asimina kadar yasar'
                  % (OTURUM_IZI_ONEKI, neden, sonuc.split(':', 1)[1]), file=sys.stderr)
        except Exception:
            pass
    return sonuc


def _sonlandirici_kapat(kutu):
    """`weakref.finalize` geri çağrısı — istemci toplanınca YA DA yorumlayıcı çıkarken bir kez koşar."""
    sess = kutu.get('sess')
    kutu['sess'] = None
    if sess is None:
        return
    kutu['son'] = _oturumu_kapat(sess, kutu.get('url'), kutu.get('saml'), 'surec-sonu')
    try:
        sess.close()
    except Exception:
        pass


_KIMLIK_AUTH_RE = re.compile(r'(Authorization\s*[:=]\s*["\']?)(Basic|Bearer)\s+[A-Za-z0-9+/=._~-]+',
                             re.IGNORECASE)
_KIMLIK_PAROLA_ALAN_RE = re.compile(r'((?:sap-|ADT_SAP_)?password\s*[=:]\s*)[^\s&"\'<]+', re.IGNORECASE)
SAP_SEBEP_SINIRI = 300


def kimlik_maskele(metin, parola=None, kullanici=None):
    """Hata/teşhis metninden kimlik bilgisini GİZLE (Q363③, 2026-10-12). İstisna atmaz.

    Gizlenen: verilen PAROLA değerinin kendisi (≥3 karakter; daha kısası her eşleşmeyi
    bozacağı için atlanır) · `Authorization: Basic|Bearer <...>` · `password=` / `sap-password=` /
    `ADT_SAP_PASSWORD=` alan değerleri · (verildiyse) KULLANICI adı (harf-durumundan bağımsız,
    yalnız BAĞIMSIZ kelime olarak — başka bir adın/kelimenin parçasıysa dokunulmaz).
    Metinde bunların hiçbiri yoksa metin BAYT BAYT aynı döner.
    """
    if not metin:
        return metin
    t = str(metin)
    try:
        if parola and len(str(parola)) >= 3:
            t = t.replace(str(parola), '<PAROLA>')
        t = _KIMLIK_AUTH_RE.sub(lambda m: m.group(1) + m.group(2) + ' <GIZLENDI>', t)
        t = _KIMLIK_PAROLA_ALAN_RE.sub(lambda m: m.group(1) + '<GIZLENDI>', t)
        if kullanici and len(str(kullanici)) >= 2:
            # Kelime sınırı: `_` ve harf/rakam kelime İÇİ sayılır (`\w`) ⇒ `DEV` kullanıcısı
            # `ZCL_DEV_TOOL` / `DEVELOPMENT` içinde MASKELENMEZ (tanı alanı bozulmaz, RİSK ③).
            t = re.sub(r'(?<!\w)' + re.escape(str(kullanici)) + r'(?!\w)', '<KULLANICI>', t,
                       flags=re.IGNORECASE)
    except Exception:  # noqa: BLE001 — maskeleme hatası metni AÇIĞA çıkarmaz
        return '<MASKELENEMEDI>'
    return t


def sap_hata_sebebi(govde):
    """SAP ADT hata gövdesinden KISA sebep: {'metin', 't100', 'tip'} | None. Ağ yok, istisna atmaz.

    Okunan biçim: `exc:exception` XML — `localizedMessage` (yoksa `message`) + `T100KEY-ID/NO`
    + `type id`. Gövde YOK / XML değil / bozuk / sebep düğümü yok ⇒ None (çağıran eski metni
    AYNEN kullanır — tahminle sebep uydurulmaz). Metin `SAP_SEBEP_SINIRI` karaktere kısaltılır.
    """
    if not govde:
        return None
    try:
        kok = ET.fromstring(str(govde))
    except Exception:  # noqa: BLE001 — bozuk/HTML gövde: sebep YOK
        return None
    yerel = mesaj = tip = None
    girdiler = {}
    for el in kok.iter():
        ad = el.tag.split('}')[-1]
        if ad == 'localizedMessage' and (el.text or '').strip() and yerel is None:
            yerel = el.text.strip()
        elif ad == 'message' and (el.text or '').strip() and mesaj is None:
            mesaj = el.text.strip()
        elif ad == 'type' and el.get('id') and tip is None:
            tip = el.get('id')
        elif ad == 'entry' and el.get('key'):
            girdiler[el.get('key')] = (el.text or '').strip()
    metin = yerel or mesaj
    if not metin:
        return None
    metin = ' '.join(metin.split())
    if len(metin) > SAP_SEBEP_SINIRI:
        metin = metin[:SAP_SEBEP_SINIRI - 1] + '…'
    t100 = None
    if girdiler.get('T100KEY-ID'):
        t100 = '%s/%s' % (girdiler.get('T100KEY-ID'), girdiler.get('T100KEY-NO') or '?')
    return {'metin': metin, 't100': t100, 'tip': tip}


# ── DEV_CORE Issue #423 (2026-11-12): PUT TRANSPORT-BİÇİM DÖNGÜSÜ YALNIZ BİÇİM REDDİNDE SÜRER ──
# `set_object_source` dört transport biçimini sırayla dener. Eskiden 2xx ve 423-NO_LOCK dışındaki
# HER yanıt bir sonraki biçime düşüyor, yalnız SONUNCUNUN yanıtı raporlanıyordu. Ölçülen vaka
# (tüketici, on-prem, global sınıf): biçim 1-2 → 400 `OO_SOURCE_BASED 011` (kayıt-anı tarama
# reddi = KAYNAK İÇERİĞİ), biçim 3-4 → kendi kilidimize çarpan 409 `CTS_WBO_API 019`; araç yalnız
# 409'u bastı, teşhis üç tur kilit yönünde yürüdü. İçerik reddini biçim değiştirmek çözmez.
# Sonraki biçime GEÇİLEN sinyaller (gerekçesi yazılı olanlar, başka hiçbiri):
#   · "Parameter … could not be found" — sistem `corrNr`'ı tanımıyor (orijinal yedek sebebi)
#   · 409 — known-errors §12.7c eki 2026-10-12: yalnız header → 409, aynı handle'la `corrNr` →
#     200 ölçüldü ⇒ 409 biçime bağlı olabilir (fixture `transport_yaklasim_sirasi` T3 sözleşmesi)
#   · 412 — inaktif-ETag dalı yeni ETag'i "sonraki denemeler için" günceller; dal DEĞİŞMEDİ
# Geri kalan her yanıt (400 · 403 · 404 · 423 · 5xx …) döngüyü DURDURUR ve O yanıt raporlanır.
PUT_DENEME_OZU_SINIRI = 160


def transport_bicim_reddi_mi(status_code, govde):
    """PUT yanıtı transport BİÇİMİNİN reddi mi (sonraki biçim denenmeli mi)? Ağ yok, istisna atmaz."""
    t = govde or ''
    if 'Parameter' in t and 'could not be found' in t:
        return True
    return status_code in (409, 412)


def put_deneme_ozu(govde):
    """PUT denemesi yanıtından tek satırlık öz: `T100: metin` | gövdenin ilk N karakteri | (gövde yok)."""
    sebep = sap_hata_sebebi(govde)
    if sebep:
        return f"{sebep['t100']}: {sebep['metin']}" if sebep.get('t100') else sebep['metin']
    duz = ' '.join(str(govde or '').split())
    if not duz:
        return '(gövde yok)'
    return duz if len(duz) <= PUT_DENEME_OZU_SINIRI else duz[:PUT_DENEME_OZU_SINIRI - 1] + '…'


def put_denemeleri_metni(denemeler):
    """[(biçim, kod, öz)] → `  1. biçim -> kod -> öz` satırları (hata metni + push_object ipucu)."""
    return '\n'.join(f"  {i}. {d} -> {k} -> {o}" for i, (d, k, o) in enumerate(denemeler or [], 1))


# ── Q383② (2026-11-07): KİLİT HATA ÖZETİ SAP SEBEBİNİ TAŞIR ────────────────────────────
# `lock_object` tüm stratejileri düşünce özet eskiden `strateji -> 403` idi; gövdedeki T100
# mesajı ATILIYOR, çare olarak koşulsuz "yetki (S_DEVELOP)" öneriliyordu. Ölçülen vaka: FUGR
# include'u `programs/includes` (R3TR PROG) yolundan kilitlemek → `403 TK/103 "Nesne adı için
# sözdizim olanaksız"` — yetkiden söz etmiyor, yanlış obje tipi/URL. Yetki önerisi artık yalnız SAP
# metni gerçekten yetkiden söz ediyorsa basılır; sebep okunamadıysa ÖLÇÜLEMEDİ yazılır.
_KILIT_YETKI_RE = re.compile(r'yetki|authori[sz]|berechtig|autoris|no authority|not authorized',
                             re.IGNORECASE)


def kilit_deneme_ozeti(sebepler):
    """[(strateji, statü, sap_hata_sebebi|None)] -> `strateji -> 403 [TK/103: metin]; ...`."""
    parcalar = []
    for ad, statu, sebep in sebepler or []:
        satir = f"{ad} -> {statu}"
        if sebep:
            etiket = sebep.get('t100') or sebep.get('tip') or 'SAP'
            satir += f" [{etiket}: {sebep.get('metin')}]"
        parcalar.append(satir)
    return "; ".join(parcalar)


def kilit_403_onerisi(sebepler):
    """403 denemelerinin SAP sebebine göre öneri satırı (yetki yalnız metin yetki diyorsa)."""
    y403 = [(ad, sb) for ad, st, sb in (sebepler or []) if st == 403]
    if not y403:
        return "Yanıt 403 değil: yukarıdaki SAP mesajlarını oku."
    metinler = [sb for _, sb in y403 if sb]
    if any(_KILIT_YETKI_RE.search(sb.get('metin') or '') for sb in metinler):
        return ("SAP 403 mesajı YETKİDEN söz ediyor: yetki (S_DEVELOP) ve transport "
                "sahipliğini kontrol et")
    if metinler:
        satir = ("SAP 403 mesajı yetkiden söz etmiyor (yetki deseni eşleşmedi: " + "; ".join(
            f"{sb.get('t100') or sb.get('tip') or 'SAP'}: {sb.get('metin')}" for sb in metinler[:2])
            + ") — mesajın kendisini izle; yetki ne doğrulandı ne dışlandı, varsayma")
        if any((sb.get('t100') or '').upper() == 'TK/103' for sb in metinler):
            satir += ("\n     TK/103 = obje adı bu tip/URL için geçersiz: ör. fonksiyon grubu "
                      "include'u (FUGR/I) `programs/includes` yolundan kilitlenemez — "
                      "push_object.py --name <INCL> --type fugr-include --group <FG> --source-file <dosya>")
        return satir
    return ("403 gövdesi okunabilir bir SAP mesajı taşımıyordu — sebep ÖLÇÜLEMEDİ; yetki "
            "VARSAYMA, ham yanıtı ADT_SAP_DEBUG=1 ile al")


# ── Q360 (2026-10-12): SALT-OKUR sözdizimi denetimi — ADT checkrun ─────────────────────
# Canlı ölçüm (DEV, 4 tip: sınıf · FM · tablo · CDS, ayrı Z deneme objeleri):
#   · `version="inactive"` aktivasyon ön denetimiyle AYNI kök hatayı verir (metin + satır/kolon).
#   · `version="active"` hatalı İNAKTİF sürümü GÖRMEZ (0 mesaj) ⇒ varsayılan inactive.
#   · Yan etkisiz: temiz-ama-farklı inaktif sürüm checkrun sonrası aktive OLMADI (readback).
#   · ⛔ İnaktif sürümü OLMAYAN tabloda `status="notProcessed"` + 0 mesaj ⇒ bu "temiz" DEĞİLDİR.
CHECKRUN_UC = '/sap/bc/adt/checkruns'
CHECKRUN_REPORTER = 'abapCheckRun'
CHECKRUN_NS = 'http://www.sap.com/adt/checkrun'
CHECKRUN_BILINEN_TIPLER = {'E': 'hata', 'W': 'uyari', 'I': 'bilgi'}
CHECKRUN_KAPSAM_METNI = (
    "Yalniz ADT checkrun sozdizimi denetimi (reporter=abapCheckRun) — ATC, ABAP Unit, "
    "aktivasyon bagimliliklari (co-activation) ve yetki denetimi DEGIL. Denetlenen surum "
    "`version` alaninda; 'inactive' diskte bekleyen surumu, 'active' calisan surumu denetler.")


def checkrun_govdesi(object_uri, version='inactive'):
    """checkrun istek gövdesi (canlıda ölçülen biçim). `object_uri` objenin KÖK URI'si."""
    uri = (object_uri or '').split('?')[0]
    if uri.endswith('/source/main'):
        uri = uri[:-len('/source/main')]
    return ('<?xml version="1.0" encoding="UTF-8"?>'
            '<chkrun:checkObjectList xmlns:chkrun="%s" xmlns:adtcore="http://www.sap.com/adt/core">'
            '<chkrun:checkObject adtcore:uri="%s" chkrun:version="%s"/></chkrun:checkObjectList>'
            % (CHECKRUN_NS, html.escape(uri, quote=True), html.escape(version, quote=True)))


def _checkrun_konum(uri):
    """`...#start=21,25` → (21, 25); bulunamazsa (None, None)."""
    m = re.search(r'#start=(\d+),(\d+)', uri or '')
    return (int(m.group(1)), int(m.group(2))) if m else (None, None)


def checkrun_ayristir(govde, beklenen_uri=None, version='inactive'):
    """checkrun yanıtı → TEK hüküm sözlüğü. Ağ yok, istisna atmaz.

    hukum: 'temiz' | 'hatali' | 'OLCULEMEDI'. Belirsiz her durum (boş/bozuk gövde, rapor yok,
    reporter farklı, beklenen obje raporlanmadı, status≠processed, tanınmayan mesaj tipi)
    'OLCULEMEDI'dir — ASLA 'temiz' değildir. `kapsam` her dönüşte basılır (KAPSAM BEYANI).
    """
    sonuc = {'hukum': 'OLCULEMEDI', 'sebep': '', 'hatalar': [], 'uyarilar': [],
             'status': None, 'status_text': None,
             'kapsam': {'version': version, 'reporter': CHECKRUN_REPORTER,
                        'bakilan': CHECKRUN_KAPSAM_METNI}}
    if not govde or not str(govde).strip():
        sonuc['sebep'] = 'bos_govde'
        return sonuc
    try:
        kok = ET.fromstring(str(govde))
    except Exception as exc:  # noqa: BLE001
        sonuc['sebep'] = 'bozuk_xml:%s' % type(exc).__name__
        return sonuc
    ns = '{%s}' % CHECKRUN_NS
    raporlar = [r for r in kok.iter(ns + 'checkReport')]
    if not raporlar:
        sonuc['sebep'] = 'rapor_yok'
        return sonuc
    bizim = [r for r in raporlar if r.get(ns + 'reporter') == CHECKRUN_REPORTER]
    if not bizim:
        sonuc['sebep'] = 'reporter_yok:%s' % ','.join(sorted({r.get(ns + 'reporter') or '?' for r in raporlar}))
        return sonuc
    if beklenen_uri:
        hedef = beklenen_uri.split('?')[0].replace('/source/main', '').rstrip('/').lower()
        bizim = [r for r in bizim
                 if (r.get(ns + 'triggeringUri') or '').rstrip('/').lower() == hedef] or []
        if not bizim:
            sonuc['sebep'] = 'obje_raporlanmadi'
            return sonuc
    for r in bizim:
        durum = r.get(ns + 'status')
        sonuc['status'], sonuc['status_text'] = durum, r.get(ns + 'statusText')
        if durum != 'processed':
            sonuc['sebep'] = 'status=%s: %s' % (durum, r.get(ns + 'statusText') or '')
            return sonuc
        for m in r.iter(ns + 'checkMessage'):
            tip = (m.get(ns + 'type') or '').upper()
            satir, kolon = _checkrun_konum(m.get(ns + 'uri'))
            t100 = m.find(ns + 't100Key')
            kayit = {'type': tip, 'message': m.get(ns + 'shortText') or '',
                     'line': satir, 'column': kolon, 'href': m.get(ns + 'uri') or '',
                     't100': ('%s/%s' % (t100.get(ns + 'msgid'), t100.get(ns + 'msgno'))
                              if t100 is not None else None)}
            if tip not in CHECKRUN_BILINEN_TIPLER:
                sonuc['sebep'] = 'taninmayan_mesaj_tipi:%s' % (tip or '<bos>')
                sonuc['hatalar'], sonuc['uyarilar'] = [], []
                return sonuc
            (sonuc['hatalar'] if tip == 'E' else sonuc['uyarilar']).append(kayit)
    sonuc['hukum'] = 'hatali' if sonuc['hatalar'] else 'temiz'
    sonuc['sebep'] = 'processed'
    return sonuc


def parse_sap_error(response):
    """
    Parse SAP ADT error response and return appropriate exception.

    Args:
        response: requests.Response object

    Returns:
        Appropriate SAPADTError subclass instance
    """
    status = response.status_code
    text = response.text

    # Extract message from XML if possible
    message = text
    try:

        msg_match = re.search(r'<message[^>]*>([^<]+)</message>', text)
        if msg_match:
            message = msg_match.group(1)
    except Exception:
        pass

    # Map status codes to exception types
    if status == 401:
        return SAPAuthenticationError(
            "Authentication failed. Check SAP_USER and SAP_PASSWORD.",
            status_code=status, response_text=text
        )
    elif status == 403:
        if 'locked' in text.lower():
            # Try to extract lock owner
            owner = None
            try:
        
                owner_match = re.search(r'locked by[:\s]+(\w+)', text, re.IGNORECASE)
                if owner_match:
                    owner = owner_match.group(1)
            except Exception:
                pass
            return SAPLockError(
                f"Object is locked by another user{': ' + owner if owner else ''}",
                lock_owner=owner, status_code=status, response_text=text
            )
        return SAPAuthenticationError(
            f"Access denied: {message}",
            status_code=status, response_text=text
        )
    elif status == 404:
        return SAPObjectNotFoundError(
            f"Object not found: {message}",
            status_code=status, response_text=text
        )
    elif status == 400:
        if 'already exist' in text.lower():
            return SAPObjectExistsError(
                f"Object already exists: {message}",
                status_code=status, response_text=text
            )
        return SAPValidationError(
            f"Invalid request: {message}",
            status_code=status, response_text=text
        )
    elif status == 500:
        return SAPADTError(
            f"Server error: {message}",
            status_code=status, response_text=text
        )
    else:
        return SAPADTError(
            f"Request failed: {message}",
            status_code=status, response_text=text
        )


# =============================================================================
# Utility Functions
# =============================================================================

def retry_on_failure(max_retries=3, delay=1, backoff=2, exceptions=(Exception,)):
    """
    Decorator to retry a function on failure.

    Args:
        max_retries: Maximum number of retry attempts
        delay: Initial delay between retries (seconds)
        backoff: Multiplier for delay after each retry
        exceptions: Tuple of exception types to catch

    Usage:
        @retry_on_failure(max_retries=3, exceptions=(SAPConnectionError,))
        def some_api_call():
            ...
    """

    from functools import wraps

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            current_delay = delay
            last_exception = None

            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_retries - 1:
                        time.sleep(current_delay)
                        current_delay *= backoff

            raise last_exception

        return wrapper
    return decorator


def validate_object_name(name, object_type='class'):
    """
    Validate SAP object name follows naming conventions.

    Args:
        name: Object name to validate
        object_type: Type of object ('class', 'table', 'structure', etc.)

    Raises:
        SAPValidationError if name is invalid
    """
    if not name:
        raise SAPValidationError("Object name cannot be empty")

    name_upper = name.upper()

    # Check length (max 30 characters for most objects)
    if len(name) > 30:
        raise SAPValidationError(f"Object name '{name}' exceeds 30 characters")

    # Müşteri ad alanı kararı TEK KAYNAK: `utils.ad_politikasi` (Q393, Issue #397) — Z/Y ya da
    # projede `customer_namespaces` ile bildirilmiş `/<NS>/`. Namespace'li adda sınıf kuralı
    # namespace'ten SONRAKİ parçaya uygulanır (`/NS/CL_X` ↔ `ZCL_X`); Z/Y yolu aşağıda AYNEN.
    from utils import ad_politikasi as _ap  # lazy: object_types deseni
    ns = _ap.ad_namespace(name_upper)
    if ns is not None or name_upper.startswith('/'):
        if not _ap.musteri_adi_mi(name_upper, root=_explicit_working_dir):
            raise SAPValidationError(
                f"Object name '{name}' must start with Z or Y or a declared customer namespace "
                f"/<NS>/ (customer namespace){_ap.red_gerekcesi(name_upper, root=_explicit_working_dir)}"
            )
        govde = name_upper[len(ns):]
        if object_type and object_type.lower() == 'class':
            if govde.startswith('CL_') or '_CL_' in govde:
                return True
            if govde.startswith('CL') or '_CL' in govde:
                raise SAPValidationError(
                    f"Class name '{name}' must use {ns}CL_ or {ns}*_CL_ prefix"
                )
        return True

    # Check for valid characters (alphanumeric and underscore)

    # `\Z` (`$` DEĞİL): `$` sondaki tek `\n`'i kabul eder (Q363②, 2026-10-12).
    if not re.match(r'^[A-Z][A-Z0-9_]*\Z', name_upper):
        raise SAPValidationError(
            f"Object name '{name}' must start with a letter and contain only "
            "letters, numbers, and underscores"
        )

    # Check for customer namespace — TEK KAYNAK (B119): eskiden burada ayrı bir
    # `startswith(('Z', 'Y'))` kopyası vardı; karar artık `ad_politikasi.musteri_adi_mi`.
    # Üretimde çağıranı yok (rg -L --no-ignore, 2026-11-29); fixture'lar (ad_kabul_tam_dize
    # L1 · q393 L1/L4) API'yi ölçer ⇒ kaldırılmadı, karar kopyası söküldü. Sınıf kuralından ÖNCE:
    # eski sırada `_CL_` içeren HER ad (`SAP_CL_X`) müşteri kontrolüne varmadan `return True` alıyordu.
    if not _ap.musteri_adi_mi(name_upper, root=_explicit_working_dir):
        raise SAPValidationError(
            f"Object name '{name}' must start with Z or Y (customer namespace)"
        )

    # Class names should follow ZCL_/YCL_ or {PACKAGE}_CL_ naming
    if object_type and object_type.lower() == 'class':
        if name_upper.startswith(('ZCL_', 'YCL_')) or '_CL_' in name_upper:
            return True
        if name_upper.startswith(('ZCL', 'YCL')) or '_CL' in name_upper:
            raise SAPValidationError(
                f"Class name '{name}' must use ZCL_/YCL_ or *_CL_ prefix"
            )

    return True


def _ad_kapisi(name, object_type=None):
    """ADR 0005-A lib ad kapısı (B119): müşteri adı değilse SAPValidationError — SAP'ye istek YOK.

    Karar TEK kaynakta: `object_types.push_ad_alani_hatasi` (→ `ad_politikasi.musteri_adi_mi`;
    Z/Y ya da bildirilmiş `/<NS>/`, include'da L-grup istisnası). Çağıranlar ağ isteğinden
    (CSRF dahil) ve sorumlu çözümünden ÖNCE çağırır: `create_object` · `create_dataelement` ·
    `create_type_group` · `create_function_group` · `create_function_module` ·
    `set_function_module_source` · `push_class_include` · `_validate_object_name` (8 create_*).
    """
    from object_types import push_ad_alani_hatasi  # lazy: object_types deseni
    hata = push_ad_alani_hatasi(name, object_type, root=_explicit_working_dir)
    if hata:
        raise SAPValidationError(hata, field='name', value=name)


def _url_ad_kapisi(object_url):
    """ADR 0005-A URL ad kapısı (B119): `lock_object` · `set_object_source` · `delete_object`.

    Değiştirme ailesinin EN ALT ortak noktası: mevcut nesneye her yazma kilitle başlar, PUT ve
    DELETE kilit tutamacıyla gider. URL'den ad `object_types.yazma_url_adlari` ile çözülür;
    çözülemezse RED. Varlık sorgusu YAPMAZ (yaratma akışındaki kilit yanlış RED almaz).
    """
    from object_types import url_ad_alani_hatasi  # lazy: object_types deseni
    hata = url_ad_alani_hatasi(object_url, root=_explicit_working_dir)
    if hata:
        raise SAPValidationError(hata, field='object_url', value=object_url)


def _aktivasyon_kapisi(refs, *, ad_da=True):
    """ADR 0005-A aktivasyon ad kapısı (B119, kullanıcı kararı 2026-11-30: aktivasyon da yazmadır).

    `refs` = `[(uri, ad), ...]`; karar `object_types.aktivasyon_ad_alani_hatasi` (tek kaynak).
    Parti kuralı: tek RED ⇒ hiçbir nesne aktive edilmez (istek gitmeden SAPValidationError).
    """
    from object_types import toplu_aktivasyon_ad_hatalari  # lazy: object_types deseni
    hatalar = toplu_aktivasyon_ad_hatalari(refs, ad_da=ad_da, root=_explicit_working_dir)
    if hatalar:
        ek = f" (+{len(hatalar) - 1} ad daha; parti AKTIVE EDILMEDI)" if len(hatalar) > 1 else ""
        raise SAPValidationError(hatalar[0] + ek, field='name', value=[a for _, a in refs])


def validate_package_name(package):
    """
    Validate SAP package name.

    Args:
        package: Package name to validate

    Raises:
        SAPValidationError if package name is invalid
    """
    if not package:
        raise SAPValidationError("Package name cannot be empty")

    package_upper = package.upper()

    if package != package_upper:
        raise SAPValidationError(
            f"Package name '{package}' must be uppercase"
        )

    # Namespace'li paket (`/NS/SD001`, Q393): yalnız projede bildirilmiş müşteri namespace'i.
    from utils import ad_politikasi as _ap  # lazy: object_types deseni
    if package_upper.startswith('/'):
        if not _ap.musteri_adi_mi(package_upper, root=_explicit_working_dir):
            raise SAPValidationError(
                f"Package name '{package}' contains invalid characters"
                f"{_ap.red_gerekcesi(package_upper, root=_explicit_working_dir)}"
            )
        return True

    # Check for valid characters

    if not re.match(r'^[A-Z$][A-Z0-9_$]*\Z', package_upper):   # `\Z`: Q363②
        raise SAPValidationError(
            f"Package name '{package}' contains invalid characters"
        )

    return True


# =============================================================================
# Environment and Configuration
# =============================================================================

# Module-level variable to store explicit working directory (set via --cwd)
# This is checked BEFORE searching for .conn_adt
_explicit_working_dir = None


# `cds_kod_metni` (CDS yorum/string ayıklayıcı) `utils/cds_metin.py`'ye taşındı (#412 düzeltme 4):
# bağımlılıksız tüketici (`gen_field_table`) bu modülü açmadan kullanabilsin diye. Yukarıda
# yeniden dışa açılır; `sap_adt_lib.cds_kod_metni` aynen çalışır.


def set_explicit_working_dir(path: str) -> None:
    """
    Set an explicit working directory for finding .conn_adt.

    This should be called before any SAP operations if you want to override
    the automatic directory discovery. Useful when scripts are run from
    plugin cache directories.

    Args:
        path: Path to the directory containing .conn_adt

    Example:
        set_explicit_working_dir('C:\\Users\\<USER>\\<proje>')
    """
    global _explicit_working_dir, conn_path, ADT_SAP_URL, ADT_SAP_USER, ADT_SAP_PASSWORD, ADT_SAP_CLIENT, ADT_SAP_LANGUAGE

    _explicit_working_dir = Path(path).resolve()

    # Re-discover and reload .conn_adt from the new location
    conn_path = find_conn_file()

    # Clear and reload environment variables
    ADT_SAP_URL = None
    ADT_SAP_USER = None
    ADT_SAP_PASSWORD = None
    ADT_SAP_CLIENT = None
    ADT_SAP_LANGUAGE = 'EN'

    if conn_path.exists():
        # FIX 2026-05-14: load_dotenv default override=False → mevcut env var'lar
        # yenisini ezmez. set_explicit_working_dir farklı sisteme switch etmek için
        # override=True şart (örn. <PROJECT_NAME>→<LEGACY_SOURCE> geçişi).
        # Önce os.environ'dan temizle, sonra override=True ile yükle.
        for k in ('ADT_SAP_URL', 'ADT_SAP_USER', 'ADT_SAP_PASSWORD',
                  'ADT_SAP_CLIENT', 'ADT_SAP_LANGUAGE', 'ADT_SAP_SSL_VERIFY'):
            os.environ.pop(k, None)
        load_dotenv(dotenv_path=conn_path, override=True)
        ADT_SAP_URL = os.getenv('ADT_SAP_URL')
        ADT_SAP_USER = os.getenv('ADT_SAP_USER')
        ADT_SAP_PASSWORD = os.getenv('ADT_SAP_PASSWORD')
        ADT_SAP_CLIENT = os.getenv('ADT_SAP_CLIENT')
        ADT_SAP_LANGUAGE = os.getenv('ADT_SAP_LANGUAGE', 'EN')


def get_explicit_working_dir() -> Optional[Path]:
    """
    Get the explicit working directory if set.

    Returns:
        Path to explicit working directory, or None if not set
    """
    return _explicit_working_dir


def find_conn_file():
    """Find .conn_adt file for SAP ADT credentials.

    Uses .conn_adt (not .env) to avoid conflicts with other tools that use
    generic SAP_* environment variables. All variables are prefixed with ADT_
    to ensure isolation.

    IMPORTANT: The .conn_adt file should be in the directory where Claude Code is opened.
    This supports folder structures like:
        sap_work/
          client_a/.conn_adt  (credentials for client A)
          client_b/.conn_adt  (credentials for client B)

    NOTE: Some runners set PWD to the plugin's scripts folder even when your real
    working directory is your project folder. We therefore search multiple candidate
    working directories and pick the first one that actually contains a .conn_adt.

    Returns: Path to .conn_adt file (may not exist yet - will be created with template)
    """

    # CRITICAL: If explicit working directory was set, use it FIRST
    if _explicit_working_dir:
        conn_file = _explicit_working_dir / '.conn_adt'
        if conn_file.exists():
            return conn_file
        # Return the path even if it doesn't exist (for template creation)
        return conn_file

    def iter_candidate_dirs():
        # CRITICAL: Check environment variables that point to Claude Code's working directory FIRST
        # These are set by Claude Code to indicate the real project directory
        for env_var in ['CLAUDE_PROJECT_DIR', 'CLAUDE_CWD', 'INIT_CWD', 'COPILOT_CWD']:
            value = os.getenv(env_var)
            if value:
                p = Path(value)
                if p.exists():
                    yield p.resolve()

        # Use the process working directory (where Claude Code was opened)
        # This should be the user's project directory, NOT the plugin scripts directory
        cwd = Path.cwd().resolve()

        # If cwd is inside a plugin cache or scripts directory, it's likely wrong
        # (happens when skill uses 'cd' before running the script)
        # In that case, try to find a better parent directory
        if '.claude' in str(cwd) or 'plugins' in str(cwd):
            # Look for parent directories that might contain .conn_adt
            # Search up to 5 levels up
            for i in range(1, 6):
                parent = cwd.parents[i-1] if len(cwd.parents) >= i else None
                if parent and (parent / '.conn_adt').exists():
                    yield parent.resolve()
                    break

        yield cwd

        # PWD last (often incorrect on Windows)
        value = os.getenv('PWD')
        if value:
            p = Path(value)
            if p.exists():
                yield p.resolve()

    for base_dir in iter_candidate_dirs():
        conn_file = base_dir / '.conn_adt'
        if conn_file.exists():
            return conn_file

    # Default create location: the actual process cwd (not PWD)
    return Path.cwd().resolve() / '.conn_adt'


# Find .conn_adt file path in user's project (not plugin directory)
conn_path = find_conn_file()

# Load .conn_adt if it exists (uses ADT_ prefixed variables to avoid conflicts)
if conn_path.exists():
    load_dotenv(dotenv_path=conn_path)

# SAP Connection Configuration - uses ADT_ prefix to avoid conflicts with other SAP tools
# These will ONLY be set if loaded from .conn_adt file, not from system environment
ADT_SAP_URL = os.getenv('ADT_SAP_URL')
ADT_SAP_USER = os.getenv('ADT_SAP_USER')
ADT_SAP_PASSWORD = os.getenv('ADT_SAP_PASSWORD')
ADT_SAP_CLIENT = os.getenv('ADT_SAP_CLIENT')
ADT_SAP_LANGUAGE = os.getenv('ADT_SAP_LANGUAGE', 'EN')

# SAP BTP Cloud Configuration
ADT_BTP_SERVICE_KEY_PATH = os.getenv('ADT_BTP_SERVICE_KEY_PATH')  # Path to service key JSON file
ADT_BTP_AUTH_TYPE = os.getenv('ADT_BTP_AUTH_TYPE', 'basic')  # 'basic', 'jwt', or 'service_key'


def get_conn_path():
    """Return the path where .conn_adt should be located."""
    return conn_path


def debug_conn_discovery():
    """
    Debug function to show where .conn_adt was found and what was loaded.
    Useful for diagnosing credential issues.

    Returns:
        dict with debug information
    """
    return {
        'conn_path': str(conn_path),
        'conn_exists': conn_path.exists() if conn_path else False,
        'working_dir_sources': {
            'CLAUDE_CWD': os.getenv('CLAUDE_CWD'),
            'INIT_CWD': os.getenv('INIT_CWD'),
            'PWD': os.getenv('PWD'),
            'cwd()': str(Path.cwd()),
        },
        'loaded_config': {
            'ADT_SAP_URL': ADT_SAP_URL,
            'ADT_SAP_USER': ADT_SAP_USER,
            'ADT_SAP_PASSWORD': '***' if ADT_SAP_PASSWORD else None,
            'ADT_SAP_CLIENT': ADT_SAP_CLIENT,
        }
    }


def check_sap_config():
    """
    Check SAP configuration status.

    Supports both On-Premise (basic auth) and BTP Cloud (service key) configurations.

    Returns:
        dict with keys:
        - 'configured': bool - True if valid config exists
        - 'conn_exists': bool - True if .conn_adt file exists
        - 'conn_path': str - Path where .conn_adt is/should be
        - 'missing': list - Missing required fields
        - 'placeholders': list - Fields with placeholder values
        - 'auth_type': str - 'basic', 'service_key', or None
    """
    placeholder_values = [
        'your-sap-server.com', 'YOUR_USERNAME', 'YOUR_PASSWORD',
        'https://your-sap-server.com:44300'
    ]

    # Check for BTP service key configuration
    service_key_path = os.getenv('ADT_BTP_SERVICE_KEY_PATH')
    auth_type = os.getenv('ADT_BTP_AUTH_TYPE', '').lower()

    # Determine auth type
    if service_key_path:
        auth_type = 'service_key'
        # Check if service key file exists
        sk_path = Path(service_key_path)
        if not sk_path.is_absolute() and conn_path:
            sk_path = conn_path.parent / service_key_path

        if sk_path.exists():
            # Service key exists - validate URL
            if not ADT_SAP_URL:
                return {
                    'configured': False,
                    'conn_exists': conn_path.exists(),
                    'conn_path': str(conn_path),
                    'missing': ['ADT_SAP_URL'],
                    'placeholders': [],
                    'auth_type': 'service_key'
                }
            # Service key auth is valid
            return {
                'configured': True,
                'conn_exists': conn_path.exists(),
                'conn_path': str(conn_path),
                'missing': [],
                'placeholders': [],
                'auth_type': 'service_key'
            }

    # Basic auth configuration (default)
    config = {
        'ADT_SAP_URL': ADT_SAP_URL,
        'ADT_SAP_USER': ADT_SAP_USER,
        'ADT_SAP_PASSWORD': ADT_SAP_PASSWORD,
        'ADT_SAP_CLIENT': ADT_SAP_CLIENT
    }

    missing = []
    placeholders = []

    for key, value in config.items():
        if not value:
            missing.append(key)
        elif any(pv in str(value) for pv in placeholder_values):
            placeholders.append(key)

    return {
        'configured': len(missing) == 0 and len(placeholders) == 0,
        'conn_exists': conn_path.exists(),
        'conn_path': str(conn_path),
        'missing': missing,
        'placeholders': placeholders,
        'auth_type': 'basic'
    }


def _yaz_conn(path, metin):
    """`.conn_adt` yazan TEK nokta — DAİMA açık `encoding="utf-8"`.

    ⛔ 2026-08-01 (KAYIT S6): iki yazıcı da `write_text(metin)` diyordu, yani kodlamayı
    İŞLETİM SİSTEMİ LOCALE'İNE bırakıyordu. Windows-TR'de bu **cp1252**'dir. Şablon metni
    bir em-dash (U+2014) içerir → cp1252'de tek bayt **0x97** olarak yazılır. Dosyanın
    TÜKETİCİLERİ ise (sap_adt_lib'in kendi `load_dotenv`'i, `mcp _conn`, `pre_tool_guard`,
    `project_config` — AV-02'den beri) **utf-8/utf-8-sig** okur:

        UnicodeDecodeError: 'utf-8' codec can't decode byte 0x97 in position 388

    `load_dotenv(conn_path)` bu modülün İMPORT ANINDA koştuğu için sonuç, o dizinden
    yapılan **her `import sap_adt_lib` çağrısının çökmesidir** → canlı-SAP kontrolü yapan
    validator'lar "guard atlandı" yoluna düşer. Ölçüldü: 1085 baytlık bozuk dosya, üç
    okuyucuda da aynı hata (kontrol grubu: aynı metin utf-8 yazılınca üçü de OK).

    SINIF: "üretici taraf, tüketicinin sözleşmesine uymuyor." Okuyucular AV-02'de
    utf-8-sig'e taşınmıştı; YAZAN taraf geride kalmıştı. Kodlama VARSAYILANA bırakılmaz.
    ⚠ Şablondaki em-dash bilerek KORUNUYOR: bu fonksiyonun kanaryasıdır (metin ASCII'ye
    indirgenirse regresyon testi sessizce boşalır — bkz. tests/fixtures/conn_yazici_encoding).
    """
    Path(path).write_text(metin, encoding='utf-8')


def create_conn_file(sap_url, sap_user, sap_password, sap_client, sap_language='EN',
                     sap_tier='DEV'):
    """
    Create .conn_adt file with provided SAP credentials.

    Args:
        sap_url: SAP server URL (e.g., https://server.com:44300)
        sap_user: SAP username
        sap_password: SAP password
        sap_client: SAP client number (e.g., 100)
        sap_language: Language code (default: EN)
        sap_tier: ADR 0010 tier (DEV|QA|PRD, default DEV). Written EXPLICITLY —
            a missing line means "unknown tier" and every mutation is refused
            (fail-closed, 2026-08-01 KAYIT-1). Pass QA/PRD for read-only systems.

    Returns:
        str: Path to created .conn_adt file
    """
    conn_content = f"""# SAP ADT Connection Configuration
# Generated by ABAP Developer Plugin
# Uses ADT_ prefix to avoid conflicts with other SAP tools

ADT_SAP_URL={sap_url}
ADT_SAP_USER={sap_user}
ADT_SAP_PASSWORD={sap_password}
ADT_SAP_CLIENT={sap_client}
ADT_SAP_LANGUAGE={sap_language}
# ZORUNLU (ADR 0010): DEV|QA|PRD. Satir YOKSA tier cozulemez ve MCP guard
# MUTASYONU REDDEDER (fail-closed, 2026-08-01 KAYIT-1). Degistirmek icin
# scripts/switch_tier.py kullan. Onek varyanti (ADT_SAP_TIER_OLD=..) SAYILMAZ.
ADT_SAP_TIER={sap_tier}
"""
    _yaz_conn(conn_path, conn_content)

    # Reload environment variables
    load_dotenv(dotenv_path=conn_path, override=True)

    # Update module-level variables
    global ADT_SAP_URL, ADT_SAP_USER, ADT_SAP_PASSWORD, ADT_SAP_CLIENT, ADT_SAP_LANGUAGE
    ADT_SAP_URL = sap_url
    ADT_SAP_USER = sap_user
    ADT_SAP_PASSWORD = sap_password
    ADT_SAP_CLIENT = sap_client
    ADT_SAP_LANGUAGE = sap_language

    return str(conn_path)


def create_conn_template():
    """
    Create .conn_adt template file with placeholder values.

    Returns:
        str: Path to created .conn_adt file
    """
    template = """# SAP ADT Connection Configuration
# Please update these values with your SAP system credentials
# Uses ADT_ prefix to avoid conflicts with other SAP tools

# === On-Premise SAP System (Basic Auth) ===
ADT_SAP_URL=https://your-sap-server.com:44300
ADT_SAP_USER=YOUR_USERNAME
ADT_SAP_PASSWORD=YOUR_PASSWORD
ADT_SAP_CLIENT=100
ADT_SAP_LANGUAGE=EN
# ZORUNLU (ADR 0010): DEV|QA|PRD — bu satir YOKSA tier cozulemez ve her mutasyon
# REDDEDILIR (fail-closed, 2026-08-01 KAYIT-1). QA/PRD = salt-okunur.
# Onek varyanti (ADT_SAP_TIER_OLD=...) SAYILMAZ; tam anahtar aranir.
ADT_SAP_TIER=DEV

# === SAP BTP Cloud (Service Key Auth) ===
# For BTP cloud systems, use service key instead of username/password:
# 1. Download service key from your BTP subaccount (XSUAA)
# 2. Save it as a JSON file (e.g., .conn_btp_cloud.json)
# 3. Update ADT_BTP_SERVICE_KEY_PATH to point to that file
# ADT_BTP_SERVICE_KEY_PATH=.conn_btp_cloud.json
# ADT_BTP_AUTH_TYPE=service_key

# Optional: SSL certificate verification (default: false for self-signed certs)
# ADT_SAP_SSL_VERIFY=false
"""
    _yaz_conn(conn_path, template)
    return str(conn_path)


def validate_sap_config():
    """
    Validate SAP configuration and provide helpful error messages.
    If .conn_adt doesn't exist, creates a template file for the user to fill in.

    Returns:
        tuple: (is_valid: bool, error_message: str or None)
    """
    status = check_sap_config()

    if status['configured']:
        return True, None

    # If .conn_adt doesn't exist, create a template
    if not status['conn_exists']:
        create_conn_template()
        msg = f"\n[SAP ADT] Configuration Required!\n"
        msg += f"[SAP ADT] Created .conn_adt template at: {status['conn_path']}\n"
        msg += "\n[SAP ADT] Please configure your SAP connection:\n\n"
        msg += "For On-Premise SAP (Basic Auth):\n"
        msg += "  - ADT_SAP_URL: SAP server URL (e.g., https://server.com:44300)\n"
        msg += "  - ADT_SAP_USER: Your SAP username\n"
        msg += "  - ADT_SAP_PASSWORD: Your SAP password\n"
        msg += "  - ADT_SAP_CLIENT: SAP client number (e.g., 100)\n\n"
        msg += "For SAP BTP Cloud (Service Key):\n"
        msg += "  - ADT_SAP_URL: Your BTP system URL\n"
        msg += "  - ADT_BTP_SERVICE_KEY_PATH: Path to service key JSON file\n"
        msg += "  - ADT_BTP_AUTH_TYPE: service_key\n"
        msg += "\n[SAP ADT] Then retry your operation.\n"
        return False, msg

    # .conn_adt exists but has issues
    msg = f"\n[SAP ADT] Configuration Incomplete!\n"
    msg += f"[SAP ADT] .conn_adt location: {status['conn_path']}\n"
    msg += f"[SAP ADT] Auth type: {status.get('auth_type', 'unknown')}\n"

    if status['missing']:
        msg += f"[SAP ADT] Missing values: {', '.join(status['missing'])}\n"
    if status['placeholders']:
        msg += f"[SAP ADT] Placeholder values need updating: {', '.join(status['placeholders'])}\n"

    msg += "\n[SAP ADT] Please update your .conn_adt file with valid SAP credentials.\n"
    return False, msg


def set_session_credentials(sap_url, sap_user, sap_password, sap_client, sap_language='EN'):
    """
    Set SAP credentials as session environment variables.

    This allows credentials to be provided programmatically (e.g., by LLM agent)
    without creating a .conn_adt file. Credentials are valid for the current
    Python process only and are not persisted to disk.

    Args:
        sap_url: SAP server URL (e.g., https://server.com:44300)
        sap_user: SAP username
        sap_password: SAP password
        sap_client: SAP client number (e.g., 100)
        sap_language: Language code (default: EN)

    Returns:
        dict with keys:
            - success: bool
            - message: str

    Example:
        set_session_credentials(
            "https://sap.example.com:44300",
            "DEVELOPER",
            "secret123",
            "100"
        )
    """
    global ADT_SAP_URL, ADT_SAP_USER, ADT_SAP_PASSWORD, ADT_SAP_CLIENT, ADT_SAP_LANGUAGE

    try:
        # Set environment variables for current process
        os.environ['ADT_SAP_URL'] = sap_url
        os.environ['ADT_SAP_USER'] = sap_user
        os.environ['ADT_SAP_PASSWORD'] = sap_password
        os.environ['ADT_SAP_CLIENT'] = sap_client
        os.environ['ADT_SAP_LANGUAGE'] = sap_language

        # Update module-level variables
        ADT_SAP_URL = sap_url
        ADT_SAP_USER = sap_user
        ADT_SAP_PASSWORD = sap_password
        ADT_SAP_CLIENT = sap_client
        ADT_SAP_LANGUAGE = sap_language

        return {
            'success': True,
            'message': 'Session credentials set successfully'
        }
    except Exception as e:
        return {
            'success': False,
            'message': f'Failed to set session credentials: {str(e)}'
        }


def clear_session_credentials():
    """
    Clear session SAP credentials from environment.

    This removes the ADT_* environment variables from the current process.
    Useful for testing or when switching between different SAP systems.

    Returns:
        bool: True if credentials were cleared, False otherwise
    """
    global ADT_SAP_URL, ADT_SAP_USER, ADT_SAP_PASSWORD, ADT_SAP_CLIENT, ADT_SAP_LANGUAGE

    cleared = False

    for key in ['ADT_SAP_URL', 'ADT_SAP_USER', 'ADT_SAP_PASSWORD', 'ADT_SAP_CLIENT', 'ADT_SAP_LANGUAGE']:
        if key in os.environ:
            del os.environ[key]
            cleared = True

    # Reset module-level variables
    ADT_SAP_URL = None
    ADT_SAP_USER = None
    ADT_SAP_PASSWORD = None
    ADT_SAP_CLIENT = None
    ADT_SAP_LANGUAGE = 'EN'

    return cleared

    return False, msg


# ══════════════════════════════════════════════════════════════════════════════
# AKTIVASYON HUKMUNUN TEK KAYNAGI — Q187 + Q188 + Q231 (2026-09-13)
# ══════════════════════════════════════════════════════════════════════════════
# NEDEN VAR: aktivasyon yaniti GOVDESINDEN "basari" hukmu cikaran noktalar birbirinden
# bagimsiz, KOPYA sozlesmeler tasiyordu ve ayrismislardi (olculdu 2026-09-13):
#   · `SAPADTClient._parse_activation_response`: `activationExecuted=false` +
#     `generationExecuted=true` -> BASARI (Q187'nin gercek kaynagi) · bos govde -> BASARI
#   · `create_rap_service._activation_failures`: ayni govde -> BASARISIZ · bayraksiz chkl -> BASARI
#   · `push_bo_atomic.activate_many`: BOS govde -> OK (fail-open)
#   · `populate_lock_objects.activate_lock_object`: dizi eslesmesi
# CANLI KANIT (DEV, FUGR, adt-gateway 2026-09-13): 2. faz toplu gövde
# `checkExecuted="false" activationExecuted="false" generationExecuted="true"`, 0 mesaj ⇒
# alt katman "[OK] Object activated"; ayni anda worklist'te FUGR/F + FUGR/FF DURUYORDU.
# Ölçülen 11 aktivasyon gövdesinin hiçbiri boş değildi ve hepsi `chkl:properties` taşıyordu.
#
# SOZLESME (uc degerli; cagiran-ozel esleme YOK):
#   True  -> `activationExecuted="true"` ve E/A mesaji yok
#   False -> E/A mesaji var · `activationExecuted="false"` (generation yok) · bos govde ·
#            ADT yaniti olmayan govde · `ioc:inactiveObjects` (SAP birlikte-aktivasyon istedi)
#   None  -> GOVDE HUKUM TASIMIYOR: yalniz generation calisti ya da bayrak hic yok ⇒
#            karari BAGIMSIZ worklist sondasi (`aktivasyon_worklist_sondasi`) verir;
#            sonda kurulamazsa sonuc BASARI DEGIL, DOGRULANAMADI'dir.
# ⛔ Yeni bir aktivasyon cagri yeri hukmunu BURADAN alir; `activationExecuted`/
#    `generationExecuted` dizgesine kendi basina dayanmaz (fixture `aktivasyon_govde_hukmu`
#    SINIF bolumu AST ile zorlar).

AKTIVASYON_WORKLIST_UC = '/sap/bc/adt/activation/inactiveobjects'
_AKT_IOC_NS = 'http://www.sap.com/abapxml/inactiveCtsObjects'
_AKT_ADTCORE_NS = 'http://www.sap.com/adt/core'
_AKT_ADT_IMLERI = ('chkl:', '<msg', 'adtcore:', '<messages')

# ⚠GEVSETME HUCRESI (lider karari 2026-09-13; kullanici onayi MERGE ONCESI alinir):
# bayraksiz ADT/checklist govdesi. Eskiden lib -> BASARISIZ, create_rap_service -> BASARI idi.
# Tek sozlesme: None (worklist sondasi karar verir). Canlida bayraksiz govde ornegi 0
# (11 aktivasyon govdesi + Q175 govdeleri). Onay cikmazsa bu sabit `False` yapilir — baska
# hicbir yere dokunulmaz.
_BAYRAKSIZ_GOVDE_HUKMU = None


def aktivasyon_govde_hukmu(text):
    """Aktivasyon yaniti govdesinden TEK kanonik hukum. Ag cagrisi YOK, istisna atmaz.

    Doner: {'hukum': True|False|None, 'sebep': str, 'activation_executed': bool,
            'check_executed': bool, 'generation_executed': bool, 'bayrak_var': bool,
            'ioc': bool, 'errors': [..], 'warnings': [..]}
    Sozlesme ve gerekce: bu fonksiyonun ustundeki blok.
    """
    t = text or ''
    sonuc = {'hukum': False, 'sebep': '', 'activation_executed': False,
             'check_executed': False, 'generation_executed': False,
             'bayrak_var': False, 'ioc': False, 'errors': [], 'warnings': []}
    if not t.strip():
        sonuc['sebep'] = 'govde_bos'
        return sonuc
    if 'inactiveObjects' in t:
        sonuc['ioc'] = True
        sonuc['sebep'] = 'ioc_inaktif_liste'
        return sonuc

    def _bayrak(ad):
        m = re.search(r'\b%s="(true|false)"' % ad, t)
        return None if m is None else (m.group(1) == 'true')

    ae = _bayrak('activationExecuted')
    ce = _bayrak('checkExecuted')
    ge = _bayrak('generationExecuted')
    sonuc['activation_executed'] = ae is True
    sonuc['check_executed'] = ce is True
    sonuc['generation_executed'] = ge is True
    sonuc['bayrak_var'] = ae is not None

    try:
        root = ET.fromstring(t)
        for elem in root.iter():
            if elem.tag.split('}')[-1] != 'msg':
                continue
            tip = (elem.get('type') or elem.get('severity') or 'W').upper()
            metin = ''
            for cocuk in elem.iter():
                if cocuk.tag.split('}')[-1] == 'txt' and cocuk.text:
                    metin = cocuk.text
                    break
            bilgi = {'type': tip, 'message': metin, 'object': elem.get('objDescr', ''),
                     'line': elem.get('line', '0'), 'href': elem.get('href', '')}
            if tip in ('E', 'A'):
                sonuc['errors'].append(bilgi)
            elif tip == 'W':
                sonuc['warnings'].append(bilgi)
    except ET.ParseError:
        for m in re.finditer(r'<(?:\w+:)?msg\b[^>]*\b(?:type|severity)="([EA])"[^>]*>(.*?)'
                             r'</(?:\w+:)?msg>', t, re.S):
            mt = re.search(r'<(?:\w+:)?txt>([^<]*)<', m.group(2))
            sonuc['errors'].append({'type': m.group(1), 'message': mt.group(1) if mt else '',
                                    'object': '', 'line': '0', 'href': ''})
    if not sonuc['errors'] and re.search(r'\b(?:type|severity)="[EA]"', t):
        sonuc['errors'].append({'type': 'E', 'message': '(metinsiz E/A isareti)',
                                'object': '', 'line': '0', 'href': ''})

    if sonuc['errors']:
        sonuc['sebep'] = 'hata_mesaji'
    elif ae is True:
        sonuc['hukum'], sonuc['sebep'] = True, 'activation_executed'
    elif ae is False:
        if ge is True:
            sonuc['hukum'], sonuc['sebep'] = None, 'yalniz_generation'
        else:
            sonuc['sebep'] = 'activation_not_executed'
    elif any(im in t for im in _AKT_ADT_IMLERI):
        sonuc['hukum'], sonuc['sebep'] = _BAYRAKSIZ_GOVDE_HUKMU, 'bayrak_yok'
    else:
        sonuc['sebep'] = 'govde_taninmadi'
    return sonuc


def _akt_uri_norm(uri):
    """Worklist/aktivasyon URI'sini karsilastirma bicimine indir (fragman/sorgu/host/kasa)."""
    from urllib.parse import unquote
    u = (uri or '').strip()
    for ayrac in ('#', '?'):
        u = u.split(ayrac, 1)[0]
    u = unquote(u).lower()
    if '://' in u:
        u = '/' + u.split('://', 1)[1].split('/', 1)[-1]
    u = u.rstrip('/')
    if u.endswith('/source/main'):
        u = u[:-len('/source/main')]
    return u


def aktivasyon_worklist_ayristir(govde):
    """`/activation/inactiveobjects` govdesi -> [{'name','type','uri','parent_uri',
    'user','deleted','transport'}].

    ⛔ Govde bir `ioc:inactiveObjects` belgesi DEGILSE ValueError atar: HTML/bos/baska bir
    XML'i "aktive bekleyen yok" diye okumak tam da korunulan sahte-yesildir.
    Q310 (2026-09-13): `user` (ioc:object/@ioc:user) · `deleted` (ioc:object/@ioc:deleted
    == 'true'; BEKLEYEN TASLAGIN turu, objenin silinmis olup olmadigi DEGIL) · `transport`
    (girdinin ioc:transport/ioc:ref adi, yoksa '') EKLENDI — MCP `adt_inactive_objects` ve
    `worklist_audit.py` ayni ucu bu fonksiyonla okur. Liste/eleme davranisi DEGISMEDI.
    """
    root = ET.fromstring(govde or '')
    if root.tag != '{%s}inactiveObjects' % _AKT_IOC_NS:
        raise ValueError('worklist_govdesi_degil:%s' % root.tag.split('}')[-1])
    girdiler = []
    for entry in root.findall('{%s}entry' % _AKT_IOC_NS):
        obj = entry.find('{%s}object' % _AKT_IOC_NS)
        ref = obj.find('{%s}ref' % _AKT_IOC_NS) if obj is not None else None
        if ref is None:
            continue                      # transport-seviyesi girdi (bos ioc:object)
        tr_ref = entry.find('{%s}transport/{%s}ref' % (_AKT_IOC_NS, _AKT_IOC_NS))
        girdiler.append({
            'name': (ref.get('{%s}name' % _AKT_ADTCORE_NS) or '').strip(),
            'type': (ref.get('{%s}type' % _AKT_ADTCORE_NS) or '').strip(),
            'uri': ref.get('{%s}uri' % _AKT_ADTCORE_NS) or '',
            'parent_uri': ref.get('{%s}parentUri' % _AKT_ADTCORE_NS) or '',
            'user': obj.get('{%s}user' % _AKT_IOC_NS) or '',
            'deleted': (obj.get('{%s}deleted' % _AKT_IOC_NS) or '').lower() == 'true',
            'transport': ((tr_ref.get('{%s}name' % _AKT_ADTCORE_NS) or '')
                          if tr_ref is not None else ''),
        })
    return girdiler


def aktivasyon_worklist_kalan(girdiler, hedefler):
    """Worklist girdilerinden HEDEF objelere ait olanlar (= hala inaktif kalanlar).

    hedef = {'uri': .., 'name': .., 'type': ..} (her alan istege bagli). Eslesme:
      · URI: girdi URI'si hedef URI'sine esit ya da onun ALT kaynagi (`<hedef>/...`,
        yol SINIRIYLA — `zfg_a` `zfg_ab`'yi yakalamaz) ya da girdinin parentUri'si hedef.
        (FUGR/FF `.../groups/<fg>/fmodules/<fm>` · CLAS/OM `.../classes/<c>/source/main#..`)
      · AD+TIP: ad (buyuk/kucuk harf duyarsiz) esit VE tip esit: hedef tipi alt tip
        tasiyorsa (`FUGR/FF`) TAM tip, tasimiyorsa (`FUGR`) yalniz ana parca karsilastirilir.
        ⛔ Alt tip varken ana parcaya indirgemek YASAK: canlida FM adi grup adiyla AYNI
        olabiliyor (FUGR/F + FUGR/FF ayni ad, 2026-09-13 olculdu) -> FF hedefi F'yi "kalan"
        sanardi. Hedefte URI VARSA ve tip YOKSA ad tek basina eslemez (ayni adli baska tip,
        ör. BDEF ile kok DDLS, sahte "kalan" uretmesin).
    """
    kalan = []
    for g in girdiler or []:
        gtip_tam = (g.get('type') or '').upper()
        if gtip_tam.startswith('/RQ'):
            continue
        gu, gp = _akt_uri_norm(g.get('uri')), _akt_uri_norm(g.get('parent_uri'))
        gad, gtip = (g.get('name') or '').strip().upper(), gtip_tam.split('/')[0]
        for h in hedefler or []:
            hu = _akt_uri_norm(h.get('uri'))
            had = (h.get('name') or '').strip().upper()
            htip_tam = (h.get('type') or '').strip().upper()
            uri_es = bool(hu) and (gu == hu or gu.startswith(hu + '/') or (bool(gp) and gp == hu))
            if htip_tam:
                tip_es = (gtip_tam == htip_tam) if '/' in htip_tam else (gtip == htip_tam)
                ad_es = bool(had) and gad == had and tip_es
            else:
                ad_es = bool(had) and not hu and gad == had
            if uri_es or ad_es:
                kalan.append(dict(g))
                break
    return kalan


def aktivasyon_worklist_sondasi(adt, hedefler):
    """BAGIMSIZ aktivasyon sondasi: hedefler aktive-bekleyen worklist'inde mi?

    Doner (dogrulandi, sebep, kalan): True (hicbiri listede yok) · False (kalan dolu) ·
    None (OLCULEMEDI — `sebep` 'unavailable:..'; "dogrulandi" DEGIL).
    ⚠ SINIR: obje aktivasyondan ONCE worklist'te degilse "listede yok" ayirt edici degildir
    (on-snapshot alinmaz; her aktivasyona ek HTTP maliyeti — lider karari 2026-09-13).
    """
    if not hedefler:
        return None, 'unavailable:hedef_yok', []
    try:
        r = adt.session.get(adt.url + AKTIVASYON_WORKLIST_UC,
                            headers={'Accept': 'application/*'}, verify=False, timeout=45)
        if getattr(r, 'status_code', None) != 200:
            return None, 'unavailable:http_%s' % getattr(r, 'status_code', '?'), []
        girdiler = aktivasyon_worklist_ayristir(r.text)
    except Exception as exc:  # noqa: BLE001 — sonda kurulamadi = OLCULEMEDI
        return None, 'unavailable:%s' % type(exc).__name__, []
    kalan = aktivasyon_worklist_kalan(girdiler, hedefler)
    return (not kalan), ('checked_inactive' if kalan else 'checked_active'), kalan


def aktivasyon_hedefleri_govdeden(istek_govdesi):
    """Aktivasyon ISTEK govdesindeki `adtcore:objectReference`'lardan sonda hedefleri.

    Istegi kendi kuran cagiranlar (create_rap_service `step_*`, push_bo_atomic) icin: hedef
    listesi ikinci kez elle yazilmaz, gonderilen govdeden turetilir. Ayristirilamazsa [] doner
    (sonda 'unavailable:hedef_yok' der — "dogrulandi" DEGIL).
    """
    try:
        root = ET.fromstring(istek_govdesi or '')
    except ET.ParseError:
        return []
    hedefler = []
    for elem in root.iter('{%s}objectReference' % _AKT_ADTCORE_NS):
        h = {'uri': elem.get('{%s}uri' % _AKT_ADTCORE_NS) or '',
             'name': elem.get('{%s}name' % _AKT_ADTCORE_NS) or '',
             'type': elem.get('{%s}type' % _AKT_ADTCORE_NS) or ''}
        if h['uri'] or h['name']:
            hedefler.append(h)
    return hedefler


class SAPADTClient:
    """SAP ADT API Client with support for On-Premise and BTP Cloud authentication"""

    def __init__(self, url=None, user=None, password=None, client=None, language=None,
                 auth_provider=None, auth_type=None):
        """
        Initialize SAP ADT Client

        Args:
            url: SAP system URL
            user: Username (for basic auth)
            password: Password (for basic auth)
            client: SAP client number
            language: Language code
            auth_provider: Optional IAuthProvider instance for custom auth
            auth_type: Optional auth type hint ('basic', 'jwt', 'service_key')
        """
        # Validate configuration if using defaults from .conn_adt
        if not any([url, user, password, client, auth_provider]):
            is_valid, error_msg = validate_sap_config()
            if not is_valid:
                raise SAPConnectionError(error_msg)

        self.url = url or ADT_SAP_URL
        self.user = user or ADT_SAP_USER
        self.password = password or ADT_SAP_PASSWORD
        self.client = client or ADT_SAP_CLIENT
        self.language = language or ADT_SAP_LANGUAGE
        self.csrf_token = None
        self.cookies = None

        # Debug logging - initialize before auth provider (used in error handling)
        self.debug_enabled = (os.getenv('ADT_SAP_DEBUG') == '1') or (os.getenv('SAP_ADT_DEBUG') == '1')
        self.debug_log_path = None
        if self.debug_enabled:
            explicit_dir = get_explicit_working_dir()
            log_dir = explicit_dir if explicit_dir else Path.cwd()
            self.debug_log_path = log_dir / "sap_adt_debug.log"
            try:
                self.debug_log_path.parent.mkdir(parents=True, exist_ok=True)
            except Exception:
                pass  # Fail silently if debug log can't be created

        # Initialize auth provider
        self._auth_provider = auth_provider or self._create_auth_provider(auth_type)

        # Connection pooling via requests.Session
        # ⚠ Kurulum `_build_session()`'da — `new_session()` ile AYNI kodu paylaşır.
        #   Buraya inline kurulum YAZMA: iki kopya sessizce ayrışır (ör. biri
        #   `sap-language` alır diğeri almaz → master-dil ADR 0005-D ihlali).
        self.session = self._build_session()

        # Apply SAML cookies if using SAML auth provider
        if self._auth_provider and self._auth_provider.auth_type == 'saml':
            self._apply_saml_cookies()

        # T-ADT-OTURUM-LOGOFF: istemci toplanınca ya da süreç çıkarken (weakref.finalize →
        # atexit=True) GÜNCEL oturum best-effort kapatılır. Kutu `self`e değil oturuma bakar
        # (sonlandırıcı istemciyi canlı tutmamalı); `new_session()` kutudaki oturumu değiştirir.
        # ⚠ Süreç zorla öldürülürse (TerminateProcess / SIGKILL) hiçbir Python kodu koşmaz.
        import weakref
        self._oturum_kutusu = {
            'sess': self.session, 'url': self.url,
            'saml': bool(self._auth_provider
                         and getattr(self._auth_provider, 'auth_type', '') == 'saml'),
        }
        self._oturum_sonlandirici = weakref.finalize(self, _sonlandirici_kapat, self._oturum_kutusu)

        # Configurable timeouts (seconds) - override via environment variables
        self.timeout_short = int(os.getenv('ADT_TIMEOUT_SHORT', '30'))
        self.timeout_default = int(os.getenv('ADT_TIMEOUT_DEFAULT', '60'))
        self.timeout_long = int(os.getenv('ADT_TIMEOUT_LONG', '120'))

        # Retry configuration
        self.max_retries = 3
        self.retry_delay = 1.0  # Initial delay in seconds
        self.retry_on_timeout = True
        self.retry_on_csrf_fail = True
        self.retry_on_5xx = True
        self.retry_on_lock_conflict = False  # Lock conflicts need manual intervention

        # Last lock CORRNR returned by SAP in the lock response XML.
        # SAP's CORRNR in the lock response is authoritative — it may differ from
        # the corrNr we sent on the LOCK request if stale E071 entries exist.
        self._last_lock_corrnr = None

        # IS_LINK_UP flag from lock response: 'X' means SAP already linked the object
        # to an S-type task under the workbench request. In that case CORRNR holds the
        # S-type task number, not the K-type workbench request — not a conflict.
        self._last_lock_is_link_up = None

        # Effective transport to use for the PUT after a successful lock.
        # Normally equals the user-requested transport, but when IS_LINK_UP=X the
        # S-type task number (CORRNR) should be passed to set_object_source().
        self._last_lock_effective_transport = None

        # Q362: CORRNR uyuşmazlığında okunan istek sahibi (E070.AS4USER); None = okunamadı.
        self._last_lock_istek_sahibi = None

    def _detect_system_type(self) -> str:
        """Detect if this is a SAP BTP Cloud or On-Premise system"""
        if not self.url:
            return 'onprem'

        url_lower = self.url.lower()

        # BTP Cloud indicators
        btp_indicators = [
            '.hana.ondemand.com',
            '.abap.eu10.hana.ondemand.com',
            '.abap.us10.hana.ondemand.com',
            '.abap.ap10.hana.ondemand.com',
            '.abap.jp10.hana.ondemand.com',
            '.authentication.',
            '.cloud.sap',           # S/4HANA Cloud
            '.s4hana.cloud.sap',    # S/4HANA Cloud specific
        ]

        for indicator in btp_indicators:
            if indicator in url_lower:
                return 'cloud'

        return 'onprem'

    def _build_session(self) -> requests.Session:
        """Yeni bir `requests.Session` kur (pooling + auth + ADT default header'ları).

        `__init__` ve `new_session()` **bu tek kaynağı** paylaşır — kurulum kodu
        kopyalanmaz (iki kopya sessizce ayrışır: biri `sap-language` alır diğeri
        almaz → ADR 0005-D master-dil ihlali doğar).
        """
        from requests.adapters import HTTPAdapter
        from urllib3.util.retry import Retry as _Retry

        sess = requests.Session()
        ssl_verify = os.getenv('ADT_SAP_SSL_VERIFY', 'false').lower()
        sess.verify = ssl_verify in ('true', '1', 'yes')

        _adapter = HTTPAdapter(
            pool_connections=4,
            pool_maxsize=10,
            max_retries=_Retry(
                total=3,
                backoff_factor=0.3,
                # ⛔ 500 BU LİSTEDE DEĞİL (2026-08-19, ölçülmüş iki vaka).
                # SAP'nin 500'ü genelde GEÇİCİ DEĞİL, *kalıcı* bir reddin gövdesidir
                # (ör. `CTS_WBO_API 019/020` — "obje şu kullanıcının şu talebinde bloke").
                # Retry o cevabı 3 kez tekrarlar ve **gövdeyi atar**: çağırana
                # `MaxRetryError('too many 500 error responses')` gider, SAP'nin anlattığı
                # sebep KAYBOLUR. 18.08.2026'da iki push'ta (ekran üreteci FM + DESADV FM)
                # kök sebep ancak retry sökülüp (`max_retries=0`) ham cevap okunarak bulundu;
                # bir ajan bu yüzden "kaynak limiti" hipotezine saptı.
                # ⇒ Tekrar denemek 500'ü ÇÖZMEZ, yalnız TEŞHİSİ SİLER. 429/502/503/504
                # kalır — onlar gerçekten geçicidir.
                status_forcelist=(429, 502, 503, 504),
                allowed_methods=('GET', 'HEAD', 'PUT', 'POST', 'DELETE'),
            ),
        )
        sess.mount('https://', _adapter)
        sess.mount('http://', _adapter)
        sess.headers.update({'Accept-Encoding': 'gzip, deflate'})

        # Set initial headers with auth from provider
        sess.headers.update(self._get_auth_headers())
        is_saml_init = (self._auth_provider
                        and getattr(self._auth_provider, 'auth_type', '') == 'saml')
        if not is_saml_init:
            sess.headers.update({
                'sap-client': self.client,
                # ADR 0005-D: logon dilini session-genelinde master dile sabitle. SAP,
                # obje master dilini session'ın logon diline göre belirler (body
                # masterLanguage tek başına yetmez). sap-language'ı session default
                # header yapınca İLK auth dahil tüm istekler o dilde logon olur.
                # (gap-analysis #20; feedback_mcp-post-shell-en-master-lang)
                'sap-language': self.language,
                'x-sap-adt-sessiontype': 'stateful',
            })
        else:
            sess.headers.update({
                'sap-language': self.language,
                'x-sap-adt-sessiontype': 'stateful',
            })
        # Q364② (2026-10-12) — OTURUM İZİ, YALNIZ ÖLÇÜM, varsayılan KAPALI.
        # Hipotez: uzun süreçte yeni objede 400 → oturum (`sap-contextid`) bayatlığı. Önce
        # ÖLÇÜLÜR; `new_session()` davranışına DOKUNULMAZ (kilit/CSRF oturuma bağlı: kilit →
        # PUT → bırakma ortasında oturum yenilenirse kilit sahipsiz kalır).
        # `ADT_SESSION_TRACE=1` → her yanıtta stderr'e TEK satır: oturum NESLİ (her
        # `_build_session` +1) · metot · yol (sorgu dizesi ATILIR: kilit tutamacı/transport
        # taşır) · durum · oturum çerezleri **yalnız sha256 ilk 8** (ham değer ASLA basılmaz).
        # Kapalıyken kanca HİÇ eklenmez ⇒ davranış bayt-bayt eskisi.
        self._oturum_nesli = getattr(self, '_oturum_nesli', 0) + 1
        if os.getenv('ADT_SESSION_TRACE', '').strip().lower() in ('1', 'true', 'yes', 'on'):
            sess.hooks['response'].append(_oturum_izi_kancasi(self._oturum_nesli))
        return sess

    def tek_post_onekini_bagla(self, onek: str) -> None:
        """`onek` ile başlayan istekleri TEK-POST adapter'ına bağla (yalnız bağlantı kurulamazsa tekrar).

        NİÇİN (DEV_CORE Issue #325, 2026-10-18 ölçümü): `_build_session`'ın oturum geneli
        Retry'ı POST dahil 429/502/503/504'te **ve okuma zaman aşımında** isteği yeniden
        gönderir. Yan etkili bir çağrıda (ör. mail gönderen classrun) bu, işi birden çok kez
        koşturur: sahte sunucuda 502/503/504/okuma zaman aşımı → sunucuya **4 POST** ulaştı.
        Oturum geneli listeye DOKUNULMAZ (GET/PUT çağrıları geçici hatada onu istiyor); yan
        etkili uç kendi önekini buraya bağlar.

        Tekrar YALNIZ urllib3'ün "sunucu isteği ALMADI" sınıfında yapılır
        (`Retry._is_connection_error` = `ConnectTimeoutError` ve alt sınıfı
        `NewConnectionError`). Okuma hatası (`read=False` → özgün istisna çağırana gider),
        durum kodu (`status_forcelist` boş, `Retry-After` dikkate alınmaz) ve diğer hatalar
        (`other=0`) tekrar ETTİRMEZ. ⛔ `allowed_methods`'u boş küme yapma: urllib3 boş kümeyi
        "her metot" sayar.

        İdempotent: önek zaten bu tür bir adapter'a bağlıysa dokunmaz. `new_session()` yeni
        bir oturum kurar ⇒ çağıran, reset sonrasında bu metodu YENİDEN çağırmalıdır.
        """
        sess = self.session
        if getattr(sess.get_adapter(onek), '_tek_post', False):
            return
        from requests.adapters import HTTPAdapter
        from urllib3.util.retry import Retry as _Retry

        _adapter = HTTPAdapter(
            pool_connections=1,
            pool_maxsize=2,
            max_retries=_Retry(
                total=3,
                connect=3,
                read=False,
                status=0,
                other=0,
                redirect=0,
                status_forcelist=(),
                respect_retry_after_header=False,
                raise_on_status=False,
                backoff_factor=0.3,
            ),
        )
        _adapter._tek_post = True
        sess.mount(onek, _adapter)

    def new_session(self) -> None:
        """HTTP oturumunu SIFIRLA → yeni cookie kavanozu = **yeni ABAP oturumu**.

        NİÇİN GEREKLİ (2026-07-31, canlı-kanıtlı): bu istemci süreç ömrü boyunca TEK
        `requests.Session` tutar ve header'ı `x-sap-adt-sessiontype: stateful`'dur.
        Bir obje **başka bir süreçte** (ör. `push_object.py`) aktive edildiğinde, bu
        sürecin SAP oturumu o aktivasyonu GÖRMEZ ve bellekteki eski class-load'a bağlı
        kalır → `classrun` **aktif** bir sınıfa bile *"does not implement
        if_oo_adt_classrun~main"* der.

        KANIT (ölçüm; aynı sınıf, aktifliği `adt_inactive_objects == 0` ile doğrulanmış):
        mevcut oturum → hata · **taze süreç/oturum → ÇALIŞTI**, tam konsol çıktısı geldi.
        Süreç-içi retry ELENDİ: `run_classrun` zaten aynı oturumda iki kez POST ediyordu,
        ikisi de aynı hatayı verdi → çare retry değil, **RESET**. Aynı desen
        `jfilak/sapcli` `d223ed3c`'de de var: `activate() → new_session() → execute()`.

        ⚠ Bu bir *önbellek ısıtma* numarası DEĞİL: oturum kimliği (`sap-contextid`)
        değişmeden SAP yeni class-load'u vermiyor. CSRF token'ı oturuma bağlı olduğu
        için geçersizleşir; bir sonraki istekte yeniden alınır.
        """
        old = getattr(self, 'session', None)
        self.session = self._build_session()
        if self._auth_provider and getattr(self._auth_provider, 'auth_type', '') == 'saml':
            self._apply_saml_cookies()
        kutu = getattr(self, '_oturum_kutusu', None)
        if kutu is not None:
            kutu['sess'] = self.session
        # CSRF token oturuma bağlıdır → yeni oturumda geçersiz. Disk cache'i de
        # düşür, yoksa bayat token'la 403 alıp gereksiz retry turu döneriz.
        self.csrf_token = None
        try:
            self._invalidate_csrf_cache()
        except Exception:
            pass
        if old is not None:
            # T-ADT-OTURUM-LOGOFF: atılan kavanozun SAP oturumu kapatılır (best-effort; hata
            # yutulur). Eskiden yalnız yerel bağlantı havuzu kapanıyor, SAP oturumu zaman
            # aşımına kadar sahipsiz kalıyordu. Kilit o bağlamdaysa onu da bırakır — bağlam
            # zaten bu satırdan sonra kullanılamaz (B74 RİSK ②: kilit→PUT arasına reset sokulmaz).
            saml = bool(kutu.get('saml')) if kutu is not None else bool(
                self._auth_provider and getattr(self._auth_provider, 'auth_type', '') == 'saml')
            _oturumu_kapat(old, self.url, saml, 'new_session')
            try:
                old.close()
            except Exception:
                pass

    def _create_auth_provider(self, auth_type_hint=None) -> Optional[IAuthProvider]:
        """
        Create the appropriate auth provider based on configuration

        Args:
            auth_type_hint: Optional hint for auth type ('basic', 'jwt', 'service_key', 'saml')

        Returns:
            IAuthProvider instance or None (falls back to basic auth)
        """
        if not AUTH_PROVIDERS_AVAILABLE:
            return None

        # Explicit auth type from environment
        env_auth_type = os.getenv('ADT_BTP_AUTH_TYPE', '').lower()

        # Service key path from environment
        service_key_path = os.getenv('ADT_BTP_SERVICE_KEY_PATH')

        # SAML cookies file path for session persistence
        saml_cookies_file = os.getenv('ADT_SAML_COOKIES_FILE')

        # OAuth2/IAS config (headless token auth for BTP Cloud)
        ias_token_url = os.getenv('ADT_IAS_TOKEN_URL', '')
        ias_client_id = os.getenv('ADT_IAS_CLIENT_ID', '')
        ias_client_secret = os.getenv('ADT_IAS_CLIENT_SECRET', '')
        has_ias_config = bool(ias_token_url and ias_client_id and ias_client_secret)

        # Determine auth type — priority: hint > explicit env > config presence > auto-detect
        if auth_type_hint:
            auth_type = auth_type_hint.lower()
        elif env_auth_type:
            auth_type = env_auth_type
        elif service_key_path:
            auth_type = 'service_key'
        elif saml_cookies_file:
            auth_type = 'saml'
        elif has_ias_config:
            auth_type = 'jwt'
        elif self._detect_system_type() == 'cloud':
            if detect_saml_system(self.url):
                auth_type = 'saml'
            else:
                auth_type = 'basic'
        else:
            auth_type = 'basic'

        try:
            if auth_type == 'service_key' and service_key_path:
                service_key_path_obj = Path(service_key_path)
                if not service_key_path_obj.is_absolute():
                    base_dir = conn_path.parent if conn_path else Path.cwd()
                    service_key_path_obj = base_dir / service_key_path
                if service_key_path_obj.exists():
                    return ServiceKeyAuthProvider(service_key_path=str(service_key_path_obj))
                if self.debug_enabled:
                    self._debug(f"[DEBUG] Service key file not found: {service_key_path_obj}, using basic auth")

            elif auth_type == 'jwt':
                # OAuth2 client credentials via IAS (headless, no browser needed)
                # Requires in .conn_adt:
                #   ADT_IAS_TOKEN_URL=https://<tenant>.accounts.ondemand.com/oauth2/token
                #   ADT_IAS_CLIENT_ID=<client_id>
                #   ADT_IAS_CLIENT_SECRET=<client_secret>
                if has_ias_config:
                    return JWTAuthProvider(
                        token_url=ias_token_url,
                        client_id=ias_client_id,
                        client_secret=ias_client_secret,
                    )
                if self.debug_enabled:
                    self._debug('[DEBUG] jwt auth requested but ADT_IAS_TOKEN_URL/CLIENT_ID/CLIENT_SECRET not set')

            elif auth_type == 'saml' and self.url:
                cookies_file = saml_cookies_file
                if not cookies_file:
                    explicit_dir = get_explicit_working_dir()
                    base_dir = explicit_dir if explicit_dir else Path.cwd()
                    cookies_file = base_dir / f".saml_cookies_{self.url.replace('https://', '').replace('http://', '').replace('/', '_')}.json"
                else:
                    cf_path = Path(cookies_file)
                    if not cf_path.is_absolute():
                        explicit_dir = get_explicit_working_dir()
                        base_dir = explicit_dir if explicit_dir else (conn_path.parent if conn_path and conn_path.exists() else Path.cwd())
                        cookies_file = str((base_dir / cf_path).resolve())
                return SAMLAuthProvider(
                    base_url=self.url,
                    username=self.user,
                    password=self.password,
                    cookies_file=str(cookies_file)
                )

            # Default to Basic Auth
            return BasicAuthProvider(
                username=self.user,
                password=self.password
            )

        except Exception as e:
            # If auth provider creation fails, log and fall back to None
            if self.debug_enabled:
                self._debug(f"[DEBUG] Auth provider creation failed: {e}, using basic auth")
            return None

    def _get_auth_headers(self) -> Dict[str, str]:
        """
        Get authentication headers from the auth provider

        Returns:
            Dict with Authorization header (and other auth-related headers)
            For SAML, returns empty dict (cookies handle auth)
        """
        if self._auth_provider:
            # Refresh credentials if needed (for JWT tokens)
            try:
                if not self._auth_provider.is_valid():
                    self._auth_provider.refresh_credentials()
                headers = self._auth_provider.get_auth_headers()
                # For SAML, don't add fallback auth - cookies handle it
                if self._auth_provider.auth_type == 'saml':
                    return {}
                return headers
            except Exception as e:
                if self.debug_enabled:
                    self._debug(f"[DEBUG] Auth provider error: {e}, falling back to basic auth")

        # Fallback to basic auth
        auth_string = f"{self.user}:{self.password}"
        try:
            auth_bytes = auth_string.encode('ascii')
        except UnicodeEncodeError:
            # Q363③ (2026-10-12, ölçüldü): ham UnicodeEncodeError metni parolanın bir KARAKTERİNİ
            # ve KONUMUNU, `.object`'i ise "kullanıcı:parola"nın TAMAMINI taşıyordu; MCP bunu
            # `message` olarak döndürüyordu. Gönderilen kodlama DEĞİŞMEDİ (ascii) — yalnız hata
            # metni kimliksiz kuruldu ve zincir (`from None`) koparıldı.
            raise SAPAuthenticationError(
                "Temel kimlik basligi kurulamadi: parola (ya da kullanici) ASCII disi karakter "
                "iceriyor — karakter ve konumu GIZLENDI.") from None
        base64_auth = base64.b64encode(auth_bytes).decode('ascii')
        return {'Authorization': f'Basic {base64_auth}'}

    def _get_auth_header(self):
        """Generate Basic Authentication header (legacy, for backward compatibility)"""
        headers = self._get_auth_headers()
        return headers.get('Authorization', '')

    def _debug(self, message: str) -> None:
        """Write debug message to log file if debug mode is enabled."""
        if not hasattr(self, 'debug_enabled') or not self.debug_enabled:
            return
        if not hasattr(self, 'debug_log_path') or not self.debug_log_path:
            return
        try:
            with open(self.debug_log_path, "a", encoding="utf-8") as log_file:
                log_file.write(f"{message}\n")
        except Exception:
            pass  # Fail silently

    def _get_cookie_safe(self, name: str, default: str = '') -> str:
        """Safely get a cookie value without crashing on duplicates.

        After multiple stateful session calls, requests.cookiejar accumulates
        multiple entries for cookies like 'sap-contextid' with different path values.
        Calling .get(name) raises CookieConflictError. This method iterates
        and returns the first match.

        Args:
            name: Cookie name to retrieve
            default: Value to return if cookie not found

        Returns:
            Cookie value or default
        """
        for cookie in self.session.cookies:
            if cookie.name == name:
                return cookie.value
        return default

    def _set_cookie_dedup(self, name: str, value: str, domain: str = '', path: str = '/'):
        """Set a cookie with deduplication - removes existing entries first.

        Prevents CookieConflictError by clearing all existing entries with
        the given name before setting the new one.

        Args:
            name: Cookie name
            value: Cookie value
            domain: Cookie domain
            path: Cookie path (default: /)
        """
        # Clear all existing entries with this name
        # Note: cookiejar.clear() only accepts domain/path as kwargs, not name
        to_remove = [c for c in self.session.cookies
                     if c.name == name and (not domain or c.domain == domain) and c.path == path]
        for c in to_remove:
            self.session.cookies.clear(c.domain, c.path)
        # Set the new cookie
        self.session.cookies.set(name, value, domain=domain, path=path)

    def _update_cookies(self, response):
        """Merge response cookies into session to maintain SAP stateful session.

        Bug Fix: sap-contextid cookies accumulate with different path values,
        causing CookieConflictError. Use deduplication for known problematic cookies.
        """
        if response is None or not hasattr(response, 'cookies') or not response.cookies:
            return

        # Cookies that require deduplication (accumulate with different paths)
        dedup_cookies = {'sap-contextid'}

        for cookie in response.cookies:
            if cookie.name in dedup_cookies:
                # Use dedup to prevent CookieConflictError
                self._set_cookie_dedup(
                    cookie.name,
                    cookie.value,
                    domain=cookie.domain or '',
                    path=cookie.path or '/'
                )
            else:
                # Normal update for other cookies
                self.session.cookies.set(cookie.name, cookie.value,
                                         domain=cookie.domain or '',
                                         path=cookie.path or '/')

        # Keep self.cookies in sync for backward compatibility
        if self.cookies is None:
            self.cookies = response.cookies
        else:
            self.cookies.update(response.cookies)

    def _apply_saml_cookies(self):
        """Apply SAML session cookies from the auth provider to the requests session."""
        if not self._auth_provider or self._auth_provider.auth_type != 'saml':
            return

        if not self._auth_provider.is_valid():
            if self.debug_enabled:
                self._debug("[DEBUG] No valid SAML session cookies available")
            return

        # Apply cookies from the SAML provider to the session
        for cookie_dict in self._auth_provider.session_cookies:
            self.session.cookies.set(
                name=cookie_dict['name'],
                value=cookie_dict['value'],
                domain=cookie_dict.get('domain', ''),
                path=cookie_dict.get('path', '/'),
                secure=cookie_dict.get('secure', True)
            )

        if self.debug_enabled:
            session_id = self._auth_provider.get_sap_session_id()
            if session_id:
                self._debug(f"[DEBUG] Applied SAML session cookies: SAP_SESSIONID=...{session_id[-20:]}")

    def set_saml_cookies(self, cookies: Dict[str, str]) -> None:
        """
        Set SAML session cookies from external source (e.g., browser automation).

        Args:
            cookies: Dict of cookie name -> value
        """
        if self._auth_provider and self._auth_provider.auth_type == 'saml':
            self._auth_provider.set_cookies(cookies)
            self._apply_saml_cookies()
        else:
            if self.debug_enabled:
                self._debug("[DEBUG] Cannot set SAML cookies: auth provider is not SAML type")

    def is_saml_session_valid(self) -> bool:
        """
        Check if SAML session is valid and has cookies.

        Returns:
            True if SAML session has valid cookies
        """
        return (
            self._auth_provider and
            self._auth_provider.auth_type == 'saml' and
            self._auth_provider.is_valid()
        )

    def _get_headers(self, accept_type="application/vnd.sap.adt.core.v1+xml", content_type=None):
        """Generate standard SAP ADT headers.

        For SAML sessions (BTP Cloud Public Edition), sap-client is intentionally
        omitted: the client is embedded in the session cookie (sap-usercontext) and
        the BTP reverse proxy ignores the sap-client URL/header parameter anyway.
        """
        is_saml = self._auth_provider and getattr(self._auth_provider, 'auth_type', '') == 'saml'
        headers = {
            'Authorization': self._get_auth_header(),
            'Accept': accept_type,
            'x-sap-adt-sessiontype': 'stateful'
        }
        if not is_saml:
            headers['sap-client'] = self.client

        if content_type:
            headers['Content-Type'] = content_type

        if self.csrf_token:
            headers['X-CSRF-Token'] = self.csrf_token

        return headers

    def _should_retry(self, response, attempt, operation=''):
        """Determine if a request should be retried based on response

        Args:
            response: requests.Response object
            attempt: Current attempt number
            operation: Description of operation for logging

        Returns:
            tuple: (should_retry: bool, reason: str)
        """
        # ⛔ SON DENEME = TEKRAR YOK (DEV_CORE Issue #363, 2026-10-27). `attempt` 0-tabanlıdır ve
        # `_retry_request` `range(self.max_retries)` döner ⇒ son deneme `max_retries - 1`.
        # Eski koşul `attempt >= self.max_retries` HİÇ doğru olmuyordu: son denemede de
        # bekleyip `continue` ediliyor, döngü bitince yanıt ATILIP "Request failed after 3
        # retries: Unknown error" fırlatılıyordu ⇒ SAP'nin gövdesi çağırana ULAŞMIYORDU.
        # Şimdi son yanıt (gövdesiyle) çağırana döner; çağıranlar 2xx dışını zaten yanıttan işler.
        if attempt >= self.max_retries - 1:
            return False, "Max retries exceeded"

        status = response.status_code

        # Timeout errors - retry
        if status == 408 or status == 504:
            if self.retry_on_timeout:
                return True, f"Timeout (attempt {attempt + 1})"

        # CSRF reddi - taze token ile tekrar. #411 (2026-11-08): eskiden YALNIZ İngilizce
        # 'CSRF token validation failed' gövdesine bakıyordu; kardeş yol
        # (`_request_with_csrf_retry`) dilden bağımsızdı. Tanıma artık TEK yüklemde
        # (`_csrf_reddi_mi`): 403 + (gövdede 'CSRF' VEYA `x-csrf-token: Required` başlığı).
        if self._csrf_reddi_mi(response):
            if self.retry_on_csrf_fail:
                return True, f"CSRF token expired (attempt {attempt + 1})"

        # 5xx server errors - retry with backoff — 500 HARİÇ (Issue #363). Gerekçe aynı dosyada
        # `_build_session` `status_forcelist` yorumunda (2026-08-19): SAP'nin 500'ü genelde
        # kalıcı bir reddin gövdesidir (ör. `CTS_WBO_API 019`); tekrar denemek çözmez, yalnız
        # teşhisi geciktirir/siler. Bağdaştırıcı düzeltilmişti, bu uygulama katmanı kalmıştı.
        # 502/503/504 (+408 ve CSRF dalı yukarıda) tekrar edilir; 501/505+ bilinçli dokunulmadı.
        if status >= 500 and status != 500:
            if self.retry_on_5xx:
                return True, f"Server error {status} (attempt {attempt + 1})"

        # Lock conflicts - don't retry (requires manual intervention)
        if 'is locked by' in response.text.lower() or 'lock' in response.text.lower():
            return False, "Object locked - manual intervention required"

        # Network/connection errors
        if hasattr(response, 'connection_error'):
            if self.retry_on_timeout:
                return True, f"Connection error (attempt {attempt + 1})"

        return False, None

    def _retry_request(self, request_func, operation='API request'):
        """Execute a request with retry logic for transient failures

        Args:
            request_func: Callable that performs the request
            operation: Description for logging

        Returns:
            requests.Response object

        Raises:
            SAPConnectionError: If connection fails after retries
            SAPADTError: If API returns non-retryable error
        """
    

        last_error = None

        for attempt in range(self.max_retries):
            try:
                response = request_func()

                # Check if we should retry
                should_retry, reason = self._should_retry(response, attempt, operation)

                if should_retry:
                    # Calculate exponential backoff delay
                    delay = self.retry_delay * (2 ** attempt)
                    print(f"  [RETRY] {operation} - {reason}, retrying in {delay}s...")
                    time.sleep(delay)

                    # For CSRF failures, force-fetch a FRESH token (skip cache).
                    # A cached token within TTL can be stale server-side — this is
                    # exactly the 403 we just saw, so trusting the cache again
                    # would loop forever.
                    if 'CSRF' in reason:
                        self.fetch_csrf_token(force_refresh=True)

                    continue

                # Success or non-retryable error
                return response

            except requests.exceptions.Timeout as e:
                last_error = e
                if attempt < self.max_retries - 1 and self.retry_on_timeout:
                    delay = self.retry_delay * (2 ** attempt)
                    print(f"  [RETRY] {operation} - Timeout (attempt {attempt + 1}), retrying in {delay}s...")
                    time.sleep(delay)
                    continue
                else:
                    raise SAPConnectionError(
                        f"Connection timeout after {attempt + 1} attempts: {str(e)}",
                        url=self.url
                    )

            except requests.exceptions.ConnectionError as e:
                last_error = e
                if attempt < self.max_retries - 1 and self.retry_on_timeout:
                    delay = self.retry_delay * (2 ** attempt)
                    print(f"  [RETRY] {operation} - Connection error (attempt {attempt + 1}), retrying in {delay}s...")
                    time.sleep(delay)
                    continue
                else:
                    raise SAPConnectionError(
                        f"Connection failed after {attempt + 1} attempts: {str(e)}",
                        url=self.url
                    )

        # Should not reach here, but just in case
        raise SAPConnectionError(
            f"Request failed after {self.max_retries} retries: {str(last_error) if last_error else 'Unknown error'}",
            url=self.url
        )

    def _csrf_cache_path(self) -> Optional[Path]:
        """Return path to on-disk CSRF token cache, or None if not determinable."""
        try:
            explicit_dir = get_explicit_working_dir()
            base_dir = explicit_dir if explicit_dir else conn_path.parent if conn_path and conn_path.exists() else None
            if base_dir:
                return Path(base_dir) / '.csrf_token.json'
        except Exception:
            pass
        return None

    def _load_csrf_from_cache(self) -> Optional[str]:
        """Load CSRF token from disk cache if still fresh (< 6h)."""
        cache_path = self._csrf_cache_path()
        if not cache_path or not cache_path.exists():
            return None
        try:
            # encoding AÇIK (KAYIT S6 sınıfı): locale'e bırakılan okuma/yazma, makine
            # değişince sessizce ayrışır. Burada iki uç da try/except içinde olduğu için
            # hata GÖRÜNMEZ olurdu (token cache sessizce hep ıskalar → her çağrı yeni CSRF).
            data = json.loads(cache_path.read_text(encoding='utf-8'))
            age = time.time() - float(data.get('fetched_at', 0))
            if age < 21600:
                return data.get('token')
        except Exception:
            pass
        return None

    def _save_csrf_to_cache(self, token: str) -> None:
        """Persist CSRF token to disk cache with timestamp."""
        cache_path = self._csrf_cache_path()
        if not cache_path:
            return
        try:
            cache_path.write_text(json.dumps({'token': token, 'fetched_at': time.time()}),
                                  encoding='utf-8')
        except Exception:
            pass

    def _invalidate_csrf_cache(self) -> None:
        """Delete on-disk CSRF cache (called on 403 CSRF failure)."""
        cache_path = self._csrf_cache_path()
        if cache_path and cache_path.exists():
            try:
                cache_path.unlink()
            except Exception:
                pass

    def fetch_csrf_token(self, force_refresh: bool = False):
        """Fetch CSRF token for write operations.

        For BTP Cloud (SAML) systems: uses /sap/bc/adt/compatibility/graph which
        requires authentication (unlike /discovery which is publicly accessible).
        Also checks/updates an on-disk cache so short-lived CLI processes reuse
        the same token across invocations (valid for the SAML session lifetime).

        Args:
            force_refresh: If True, skip the cache and fetch a new token from
                SAP. Callers that have just seen a 403 "CSRF token validation
                failed" response MUST pass True — a cached token within its TTL
                can still be invalid server-side (session killed, app server
                restart, etc.) and reading it back would cause the same 403 to
                repeat indefinitely.

        Raises:
            SAPConnectionError: If connection fails
            SAPAuthenticationError: If authentication fails
        """
        if force_refresh:
            self._invalidate_csrf_cache()
            self.csrf_token = None
        else:
            cached = self._load_csrf_from_cache()
            if cached:
                self.csrf_token = cached
                return cached

        is_saml = self._auth_provider and getattr(self._auth_provider, 'auth_type', '') == 'saml'
        csrf_endpoint = '/sap/bc/adt/compatibility/graph' if (is_saml or self._is_btp_cloud_url()) else '/sap/bc/adt/discovery'

        headers = self._get_headers()
        headers['X-CSRF-Token'] = 'Fetch'

        try:
            response = self.session.get(
                f"{self.url}{csrf_endpoint}",
                headers=headers,
                timeout=self.timeout_short
            )

            if response.status_code == 401 or response.status_code == 403:
                raise SAPAuthenticationError(
                    f"Authentication failed for {self.url}. Check credentials."
                )
            elif response.status_code >= 500:
                raise SAPConnectionError(
                    f"SAP server error at {self.url}",
                    url=self.url,
                    status_code=response.status_code
                )

            self.csrf_token = response.headers.get('X-CSRF-Token')
            self.cookies = response.cookies
            self.session.cookies.update(response.cookies)

            if not self.csrf_token:
                raise SAPConnectionError(
                    "Failed to obtain CSRF token from SAP",
                    url=f"{self.url}{csrf_endpoint}"
                )

            self._save_csrf_to_cache(self.csrf_token)
            return self.csrf_token

        except requests.exceptions.Timeout:
            raise SAPConnectionError(
                f"Connection timeout to {self.url}",
                url=self.url
            )
        except requests.exceptions.ConnectionError as e:
            raise SAPConnectionError(
                f"Cannot connect to SAP at {self.url}: {str(e)}",
                url=self.url
            )

    @staticmethod
    def _csrf_reddi_mi(response):
        """Yanıt bir CSRF reddi mi? TEK yüklem (#411, 2026-11-08) — dört çağıran paylaşır:
        `_should_retry` · `_request_with_csrf_retry` · `lock_object` · `create_object`.

        Ölçüt (kaynağı `_request_with_csrf_retry`'nin 2026-07 yüklemi, değiştirilmeden taşındı):
        HTTP 403 VE (gövdede 'CSRF' geçer VEYA `x-csrf-token` başlığı 'Required').
        Canlı ölçüm (2026-11-08, salt-okur uç, geçersiz token): sap-language TR/EN/DE üçünde
        de 403 + `x-csrf-token: Required`, gövde hep İngilizce. Almanca gövdeli sunucu
        ÖLÇÜLMEDİ — başlık dalı gövde dilinden bağımsız tanır. 403 OLMAYAN yanıt CSRF reddi
        SAYILMAZ (CSRF dışı 403 — ör. yetki hatası, başlıksız — retry ETMEZ).
        Başlık adı büyük/küçük harften bağımsız aranır (`requests` zaten öyle; sahte
        yanıtlardaki düz dict için de aynı sonuç).
        """
        if getattr(response, 'status_code', None) != 403:
            return False
        if 'CSRF' in (getattr(response, 'text', '') or ''):
            return True
        basliklar = getattr(response, 'headers', None) or {}
        try:
            ogeler = basliklar.items()
        except AttributeError:
            return False
        return any(str(k).lower() == 'x-csrf-token' and str(v).lower() == 'required'
                   for k, v in ogeler)

    def _request_with_csrf_retry(self, method, url, headers=None, timeout=None, **kwargs):
        """Execute HTTP request with CSRF token management and automatic retry.

        Ensures a CSRF token exists before the request.  If the server responds
        with 403 + CSRF validation error, refreshes the token and retries once.

        Args:
            method: HTTP method string ('get', 'post', 'put', 'delete')
            url: Full URL to request
            headers: Pre-built headers dict (will be mutated on retry to
                     inject fresh CSRF token).  If *None*, ``_get_headers()``
                     is called automatically.
            timeout: Request timeout in seconds.  Defaults to
                     ``self.timeout_default``.
            **kwargs: Extra keyword arguments forwarded to
                      ``self.session.request()`` (e.g. ``data``, ``params``).

        Returns:
            ``requests.Response``
        """
        if not self.csrf_token:
            self.fetch_csrf_token()

        if headers is None:
            headers = self._get_headers()
        elif self.csrf_token and headers.get('X-CSRF-Token') != self.csrf_token:
            # KÖK-FIX (2026-07-28): çağıranların çoğu (14+ yer) header'ı BU çağrıdan
            # ÖNCE `_get_headers()` ile kuruyor. Soğuk session'da o an token YOKTU →
            # `_get_headers()` `X-CSRF-Token` anahtarını HİÇ eklemiyor (bkz. §1228) ve
            # yukarıdaki `fetch_csrf_token()` çağıranın ELİNDEKİ dict'i güncellemiyordu.
            # Sonuç: ilk istek CSRF'siz gider. Bazı ADT uçları buna 403 DEĞİL,
            # **200 + yanıltıcı gövde** döndürür (ör. classrun: "Class does not implement
            # if_oo_adt_classrun~main!") → aşağıdaki 403'e bakan retry HİÇ tetiklenmez,
            # iki deneme de aynı çıkar ve hata "obje bozuk / tooling bozuk" gibi görünür.
            # Token'ı burada enjekte et; kopya al ki çağıranın dict'i mutasyona uğramasın.
            headers = dict(headers)
            headers['X-CSRF-Token'] = self.csrf_token
        if timeout is None:
            timeout = self.timeout_default

        response = self.session.request(method, url, headers=headers, timeout=timeout, **kwargs)
        self._update_cookies(response)

        # Retry once on CSRF token expiry — self-healing: zehirli on-disk cache'i
        # temizle + SAP'den force-refresh (elle .csrf_token.json silmek gerekmesin).
        # 'CSRF token validation failed' (403) ya da X-CSRF-Token: Required başlığı.
        csrf_rejected = self._csrf_reddi_mi(response)
        if csrf_rejected:
            if self.debug_enabled:
                self._debug(f"[DEBUG] CSRF token rejected on {method.upper()} {url}, force-refresh + retry")
            self.fetch_csrf_token(force_refresh=True)
            headers['X-CSRF-Token'] = self.csrf_token
            response = self.session.request(method, url, headers=headers, timeout=timeout, **kwargs)
            self._update_cookies(response)

        return response

    def _is_btp_cloud_url(self):
        """Return True if the configured URL looks like a BTP Cloud / S/4HANA Cloud Public Edition host."""
        if not self.url:
            return False
        url_lower = self.url.lower()
        return any(pattern in url_lower for pattern in (
            '.s4hana.cloud.sap',
            '.hana.ondemand.com',
        ))

    @staticmethod
    def _response_is_html(response):
        """Return True if the response body appears to be an HTML login/redirect page instead of ADT XML."""
        ctype = response.headers.get('Content-Type', '').lower()
        if 'html' in ctype:
            return True
        body_start = response.text[:200].lstrip().lower()
        return body_start.startswith('<html') or body_start.startswith('<!doctype')

    def check_logon(self):
        """Lightweight connectivity/auth check.

        Tries multiple ADT endpoints in order (some SAP systems don't have
        the discovery service fully activated). Returns success if any
        endpoint is reachable with valid auth.

        BTP Cloud note: /sap/bc/adt/discovery is publicly reachable and returns
        HTTP 200 even without authentication. This method detects HTML SAML-redirect
        responses and reports them as auth failures rather than false successes.

        Returns:
            dict: {success: bool, status_code: int|None, message: str, btp_cloud: bool}
        """
        is_btp = self._is_btp_cloud_url()

        # Define endpoints with their required Accept headers
        endpoints_to_try = [
            ("/sap/bc/adt/discovery", "application/atomsvc+xml"),
            ("/sap/bc/adt", "application/vnd.sap.adt.core.v1+xml"),
            ("/sap/bc/adt/repository/nodestructure", "application/vnd.sap.adt.core.v1+xml"),
        ]

        for endpoint, accept_type in endpoints_to_try:
            try:
                response = self.session.get(
                    f"{self.url}{endpoint}",
                    headers=self._get_headers(accept_type=accept_type),
                    timeout=self.timeout_short,
                    allow_redirects=False
                )

                # Detect SAML redirect HTML masquerading as a 200 success
                if response.status_code == 200 and self._response_is_html(response):
                    return {
                        'success': False,
                        'status_code': 200,
                        'btp_cloud': is_btp,
                        'message': (
                            'Received HTML login page instead of ADT XML. '
                            'This system requires SAML SSO authentication. '
                            'Run login_saml_sso.py first to obtain session cookies, '
                            'then set ADT_SAML_COOKIES_FILE in .conn_adt.'
                        )
                    }

                # Success — but for BTP Cloud /discovery warn it may be a public endpoint
                if response.status_code in (200, 302):
                    if is_btp and endpoint == '/sap/bc/adt/discovery':
                        # /discovery is publicly reachable on BTP Cloud — do a second
                        # authenticated probe to confirm real session
                        try:
                            probe = self.session.get(
                                f"{self.url}/sap/bc/adt/compatibility/graph",
                                headers=self._get_headers(accept_type='application/xml'),
                                timeout=self.timeout_short,
                                allow_redirects=False
                            )
                            if self._response_is_html(probe):
                                return {
                                    'success': False,
                                    'status_code': 200,
                                    'btp_cloud': True,
                                    'message': (
                                        '[BTP Cloud] /discovery returned 200 but authenticated ADT probe returned '
                                        'HTML login page. Basic Auth is NOT supported on this BTP Cloud system. '
                                        'Run login_saml_sso.py to obtain SAML session cookies, '
                                        'then set ADT_SAML_COOKIES_FILE=.saml_cookies.json in .conn_adt.'
                                    )
                                }
                        except Exception:
                            pass
                    return {
                        'success': True,
                        'status_code': response.status_code,
                        'btp_cloud': is_btp,
                        'message': f'Logon successful (endpoint: {endpoint})'
                    }

                # Auth failures are definitive
                if response.status_code in (401, 403):
                    return {
                        'success': False,
                        'status_code': response.status_code,
                        'btp_cloud': is_btp,
                        'message': 'Authentication failed (check ADT_SAP_USER/ADT_SAP_PASSWORD)'
                    }

                # 404/406 — try next endpoint
                if response.status_code in (404, 406):
                    continue

                continue

            except requests.exceptions.Timeout:
                return {'success': False, 'status_code': None, 'btp_cloud': is_btp,
                        'message': f'Connection timeout to {self.url}'}
            except requests.exceptions.ConnectionError as e:
                return {'success': False, 'status_code': None, 'btp_cloud': is_btp,
                        'message': f'Cannot connect to SAP at {self.url}: {str(e)}'}
            except Exception as e:
                return {'success': False, 'status_code': None, 'btp_cloud': is_btp,
                        'message': str(e)}

        return {
            'success': False,
            'status_code': None,
            'btp_cloud': is_btp,
            'message': 'No working ADT endpoints found'
        }

    def get_object_source(self, object_url, return_etag=False, version=None):
        """Get ABAP object source code

        Args:
            object_url: Object URL (e.g., '/sap/bc/adt/oo/classes/zcl_my_class')
            return_etag: If True, returns tuple (source, etag) for use with set_object_source
            version: Optional version to fetch — 'active' or 'inactive'.
                     When None, SAP returns the most recent version (inactive if one exists).
                     Use version='active' for post-activation verification (Bug 14 fix).

        Returns:
            str: ABAP source code (if return_etag=False)
            tuple: (source, etag) if return_etag=True - etag is required for PUT operations

        Raises:
            SAPADTObjectNotFoundError: If object doesn't exist
            SAPConnectionError: If connection fails

        ⛔ `/source/main` eki KOSULSUZ DEGILDIR (Q217/Q229, 2026-09-03): sinif
        alt-include uclari (`/oo/classes/<CLS>/includes/<seg>`) kaynak ucunun KENDISIDIR;
        oraya `/source/main` eklemek **404** verir ve cagiran bunu "obje canlida YOK" diye
        okur. Karar `object_types.ensure_source_url()`e devredildi (TEK KAYNAK; kural zaten
        `get_class_include_url` docstring'inde yaziliydi, kod uymuyordu).
        """
        from object_types import ensure_source_url, object_name_from_source_url
        object_url = ensure_source_url(object_url)

        params = {}
        if version:
            params['version'] = version

        try:
            response = self.session.get(
                f"{self.url}{object_url}",
                headers=self._get_headers('text/plain'),
                params=params,
                timeout=self.timeout_short
            )

            if response.status_code == 404:
                # `split('/')[-2]` VAR OLMAYAN bir ad uretiyordu ('source' / 'includes');
                # mesaj yanlis obje ILAN edip teshisi saptiriyordu (olculdu 2026-09-03).
                object_name = object_name_from_source_url(object_url)
                raise SAPObjectNotFoundError(
                    message=f"Object not found: {object_name} (GET {object_url})",
                    status_code=404,
                    endpoint=object_url
                )
            elif response.status_code == 200:
                # Fix SAP's double line breaks (\r\r\n -> \n)
                source = response.text.replace('\r\r\n', '\n').replace('\r\n', '\n').replace('\r', '\n')

                if return_etag:
                    # ETag is REQUIRED for PUT operations (SAP checks If-Match header)
                    etag = response.headers.get('ETag') or response.headers.get('etag')
                    if self.debug_enabled:
                        self._debug(f"[DEBUG] get_object_source - ETag from response: {etag}")
                    return source, etag
                return source
            else:
                raise SAPADTError(
                    f"Failed to get source for {object_url}",
                    status_code=response.status_code,
                    endpoint=object_url
                )

        except requests.exceptions.Timeout:
            raise SAPConnectionError(
                f"Timeout getting source from {object_url}",
                url=object_url
            )

    def get_object_revisions(self, object_url):
        """Get object revision history.

        Returns a list of revisions for an object, including version, date, author, etc.
        Based on abap-adt-api revisions functionality.

        Args:
            object_url: URL of the object (e.g., /sap/bc/adt/oo/classes/zcl_my_class)

        Returns:
            List of revision dicts with keys: uri, date, author, version, versionTitle.
            Empty list ONLY when the object has no versions link or the feed has no entries.

        Raises:
            SAPObjectNotFoundError: object does not exist (404).
            SAPADTError: object or feed could not be read (non-200, network error) —
                "could not read" is NOT reported as "no revisions" (Issue #302).
        """
        # Obje yapısından sürüm bağlantısını bul. Ölçüm (Issue #302, s4_private DEV): obje GET'i
        # `objectstructure+xml` ve `application/xml` ile 406, `*/*` ile 200 döner; bağlantı
        # `<atom:link>` önekli ve GÖRELİ gelir (`source/main/versions`, sınıfta `includes/<ad>/versions`
        # × 4 — ana kaynak `includes/main/versions`; sınıfta `source/main/versions` 404).
        headers = self._get_headers()
        headers['Accept'] = '*/*'
        try:
            response = self.session.get(
                f"{self.url}{object_url}",
                headers=headers,
                timeout=self.timeout_short
            )
        except requests.exceptions.RequestException as e:
            raise SAPADTError(
                f"Object could not be read for revisions: {object_url} ({type(e).__name__})",
                endpoint=object_url
            ) from e

        if response.status_code == 404:
            raise SAPObjectNotFoundError(
                f"Object not found: {object_url}",
                status_code=404,
                endpoint=object_url
            )
        if response.status_code != 200:
            raise SAPADTError(
                f"Object could not be read for revisions: {object_url} (HTTP {response.status_code})",
                status_code=response.status_code,
                endpoint=object_url,
                response_text=response.text[:500]
            )
        # 200 ama XML olmayan gövde (ör. HTML giriş sayfası) "bağlantı yok" DEĞİLDİR — okunamadı.
        if not re.match(r'\s*<(?:\?xml\b|[A-Za-z_][\w.-]*:[A-Za-z_])', response.text):
            raise SAPADTError(
                f"Object could not be read for revisions: {object_url} (HTTP 200, body is not ADT XML)",
                status_code=response.status_code,
                endpoint=object_url,
                response_text=response.text[:500]
            )

        # rel/href sırasından ve `atom:` önekinden bağımsız
        hrefs = []
        for attrs in re.findall(r'<(?:atom:)?link\b([^>]*)>', response.text):
            if 'rel="http://www.sap.com/adt/relations/versions"' not in attrs:
                continue
            href_match = re.search(r'\bhref="([^"]+)"', attrs)
            if href_match:
                hrefs.append(href_match.group(1))

        if not hrefs:
            # Gövde sürüm ilişkisini ANIYOR ama bağlantı ayrıştırılamadı (tek tırnaklı öznitelik,
            # başka öznitelikte `>`, `atom:` dışı önek …) → "bağlantı yok" DEĞİL, okunamadı.
            if 'relations/versions' in response.text:
                raise SAPADTError(
                    f"Object could not be read for revisions: {object_url} "
                    f"(versions relation present but link not recognized)",
                    status_code=response.status_code,
                    endpoint=object_url,
                    response_text=response.text[:500]
                )
            return []

        main_hrefs = [h for h in hrefs if h.rstrip('/').endswith('/main/versions')]
        revisions_href = main_hrefs[0] if main_hrefs else hrefs[0]
        # Göreli href çözümü İKİ biçimlidir (ölçüm, Issue #302 — 6 tip, hiçbirinde `xml:base` yok):
        #   · `./<obje_adı>/source/main/versions` (BDEF · tablo `blue:blueSource` · SRVD) → RFC 3986
        #     çözümü, EBEVEYN-göreli: `urljoin(object_url, href)` = `<obje>/source/main/versions`
        #   · diğer göreli (`source/main/versions` · sınıf `includes/main/versions` · DDLS `versions`)
        #     → obje URL'inin ALTINA (obje = dizin); RFC çözümü burada YANLIŞ (ebeveyne düşer → 404)
        if revisions_href.startswith(('http://', 'https://')):
            revisions_url = revisions_href
        elif revisions_href.startswith('/'):
            revisions_url = f"{self.url}{revisions_href}"
        elif revisions_href.startswith('./'):
            from urllib.parse import urljoin
            # sondaki `/` (`--url …/zdemo_r_ornek/`) urljoin'i obje DİZİNİNE çözdürür → ad iki kez
            revisions_url = f"{self.url}{urljoin(object_url.rstrip('/'), revisions_href)}"
        else:
            revisions_url = f"{self.url}{object_url.rstrip('/')}/{revisions_href}"

        # Get revisions feed
        headers = self._get_headers()
        headers['Accept'] = 'application/atom+xml;type=feed'
        try:
            response = self.session.get(
                revisions_url,
                headers=headers,
                timeout=self.timeout_short
            )
        except requests.exceptions.RequestException as e:
            raise SAPADTError(
                f"Revisions feed could not be read: {revisions_url} ({type(e).__name__})",
                endpoint=revisions_url
            ) from e

        if response.status_code != 200:
            raise SAPADTError(
                f"Revisions feed could not be read: {revisions_url} (HTTP {response.status_code})",
                status_code=response.status_code,
                endpoint=revisions_url,
                response_text=response.text[:500]
            )

        # Parse Atom feed for revisions
        revisions = []
        # öznitelikli `<atom:entry xml:lang="…">` da tanınır (eski desen yalnız çıplak etiketi alıyordu)
        entries = re.findall(r'<atom:entry\b[^>]*>(.*?)</atom:entry>', response.text, re.DOTALL)

        for entry in entries:
            # Extract revision information from each entry
            uri_match = re.search(r'<atom:content[^>]*src="([^"]+)"', entry)
            version_match = re.search(r'<atom:link[^>]*type="application/vnd\.sap\.adt\.transportrequests\.v1\+xml"[^>]*adtcore:name="([^"]+)"', entry)
            if not version_match:
                version_match = re.search(r'<atom:link[^>]*adtcore:name="([^"]+)"', entry)
            title_match = re.search(r'<atom:title>([^<]+)</atom:title>', entry)
            date_match = re.search(r'<atom:updated>([^<]+)</atom:updated>', entry)
            author_match = re.search(r'<atom:name>([^<]+)</atom:name>', entry)

            revision = {
                'uri': uri_match.group(1) if uri_match else '',
                'version': version_match.group(1) if version_match else '',
                'versionTitle': title_match.group(1) if title_match else '',
                'date': date_match.group(1) if date_match else '',
                'author': author_match.group(1) if author_match else 'Unknown'
            }
            revisions.append(revision)

        # Sıfır kayıt yalnız GERÇEKTEN boş bir Atom feed'inde "sürüm yok"tur: feed öğesi yoksa
        # (HTML/başka gövde) ya da entry var ama bu ayrıştırıcı tanımıyorsa → okunamadı (Issue #302).
        if not revisions:
            if not re.search(r'<(?:[\w.-]+:)?feed\b', response.text):
                raise SAPADTError(
                    f"Revisions feed could not be read: {revisions_url} (HTTP 200, body is not an Atom feed)",
                    status_code=response.status_code,
                    endpoint=revisions_url,
                    response_text=response.text[:500]
                )
            if re.search(r'<(?:[\w.-]+:)?entry\b', response.text):
                raise SAPADTError(
                    f"Revisions feed could not be read: {revisions_url} (entries in unrecognized format)",
                    status_code=response.status_code,
                    endpoint=revisions_url,
                    response_text=response.text[:500]
                )

        return revisions

    def fetch_source_etag(self, object_url):
        """`source/main` ETag'ini döndür — **LOCK'TAN ÖNCE çağrılmak üzere**.

        NEDEN AYRI METOT (2026-07-30, sınıf push'u 423 vakası):
        `set_object_source()` ETag'i kendi içinde çekiyordu; `lock_handle` bir parametre
        olduğu için bu GET **DAİMA lock alındıktan SONRA** koşuyordu. Stateful ADT
        oturumunda lock ile PUT arasına giren GET, lock context'ini bozuyor →
        `423 ExceptionResourceInvalidLockHandle` ("Resource CLASS ... is not locked").

        Emsal (playbook): `adt-fugr-functions.md` §4 aynı sınıfı FM'ler için kaydetmiş
        (*"Retry/ETag stateful lock'u bozuyor"*) ve çözümü sıkı `lock→PUT→unlock` olan
        `set_function_module_source()` idi — sınıfların muadili yoktu.
        ⚠ MSAG/DTEL/Z-tablo çözümü (`If-Match` GÖNDERME) **sınıflara UYGULANAMAZ**:
        `CL_KU_CLASS_REST_HANDLER.put()` ETag yoksa `cx_adt_res_invalid_etag` fırlatır.
        Bu yüzden fix `If-Match`'i kaldırmaz, yalnız **GET'i lock penceresinden çıkarır**.

        Neden DDLS/CDS push'ları etkilenmiyordu: DDIC source PUT'u `If-Match` istemez →
        lock ile PUT arasına GET girmez → lock hayatta kalır. Aynı gün 3 CDS sorunsuz
        geçip ilk sınıf push'unun anında ölmesi bu açıklamayla tutarlı.

        "Stale inactive" seçimi KORUNDU: inaktif sürüm varsa SAP onun ETag'ini doğrular,
        o yüzden önce inactive denenir, yoksa active'e düşülür.
        """
        if not object_url.endswith('/source/main'):
            object_url = object_url.rstrip('/') + '/source/main'
        etag = None
        try:
            try:
                resp_inactive = self.session.get(
                    f"{self.url}{object_url}",
                    headers=self._get_headers('text/plain'),
                    params={'version': 'inactive'},
                    timeout=self.timeout_short
                )
                if resp_inactive.status_code == 200:
                    etag = (resp_inactive.headers.get('ETag')
                            or resp_inactive.headers.get('etag'))
            except Exception as e_inactive:
                if self.debug_enabled:
                    self._debug(f"[DEBUG] fetch_source_etag - inactive check failed: {str(e_inactive)[:100]}")
            if not etag:
                base_url = object_url.replace('/source/main', '')
                _, etag = self.get_object_source(base_url, return_etag=True)
        except Exception as e:
            if self.debug_enabled:
                self._debug(f"[DEBUG] fetch_source_etag - failed: {str(e)[:100]}")
            return None
        if self.debug_enabled:
            self._debug(f"[DEBUG] fetch_source_etag - pre-lock ETag: {etag}")
        return etag

    def set_object_source(self, object_url, source_code, lock_handle, transport=None, etag=None, max_retries=5):
        """Push ABAP object source code to SAP with fallback strategies.

        ⚠ `etag` VERİLMEZSE bu metot onu kendisi çeker — ama o GET **lock alındıktan
        sonra** koşar ve sınıflarda `423 InvalidLockHandle` üretir. Çağıranlar ETag'i
        **lock'tan ÖNCE** `fetch_source_etag()` ile alıp buraya geçirmelidir.
        İç fetch yalnız geriye-dönük uyumluluk için duruyor.

        Note: Automatically retries with different transport parameter approaches.
        Sıra: `corrNr` query param ÖNCE (ölçülen çalışan biçim), header yalnız geride yedek.
        Also handles implicit locking when explicit lock endpoints are not available.

        IMPORTANT: SAP requires If-Match header with ETag for PUT operations on classes.
        If etag is not provided, this method will fetch it automatically.

        Updated to match abap-adt-api pattern: lockHandle is passed as query parameter.
        """
        # ADR 0005-A ad kapısı (B119) — URL'deki ad müşteri değilse SAP'ye istek GİTMEZ (`_url_ad_kapisi`).
        _url_ad_kapisi(object_url)
        # Ensure /source/main suffix
        if not object_url.endswith('/source/main'):
            object_url = object_url.rstrip('/') + '/source/main'

        # CRITICAL: Get ETag if not provided - SAP requires If-Match header for class updates!
        # See CL_KU_CLASS_REST_HANDLER.put() which raises cx_adt_res_invalid_etag if missing
        # BUG FIX: When an inactive version exists (e.g. from interrupted push+activate),
        # SAP validates against the INACTIVE version's ETag, not the active one.
        # We must try the inactive ETag first, then fall back to active.
        if not etag:
            if self.debug_enabled:
                self._debug("[DEBUG] set_object_source - ETag not provided, fetching from server...")
            try:
                source_url_for_etag = object_url
                # Try inactive version first (has the most recent ETag when stale inactive exists)
                try:
                    resp_inactive = self.session.get(
                        f"{self.url}{source_url_for_etag}",
                        headers=self._get_headers('text/plain'),
                        params={'version': 'inactive'},
                        timeout=self.timeout_short
                    )
                    if resp_inactive.status_code == 200:
                        inactive_etag = resp_inactive.headers.get('ETag') or resp_inactive.headers.get('etag')
                        if inactive_etag:
                            if self.debug_enabled:
                                self._debug(f"[DEBUG] set_object_source - Inactive ETag found: {inactive_etag}")
                            # Also get active ETag to compare
                            resp_active = self.session.get(
                                f"{self.url}{source_url_for_etag}",
                                headers=self._get_headers('text/plain'),
                                params={'version': 'active'},
                                timeout=self.timeout_short
                            )
                            active_etag = None
                            if resp_active.status_code == 200:
                                active_etag = resp_active.headers.get('ETag') or resp_active.headers.get('etag')
                            if active_etag and inactive_etag != active_etag:
                                if self.debug_enabled:
                                    self._debug(f"[DEBUG] set_object_source - STALE INACTIVE detected! "
                                                f"Active ETag: {active_etag}, Inactive ETag: {inactive_etag}. Using inactive.")
                                etag = inactive_etag
                            else:
                                etag = inactive_etag  # Same or only inactive exists
                except Exception as e_inactive:
                    if self.debug_enabled:
                        self._debug(f"[DEBUG] set_object_source - Inactive version check failed: {str(e_inactive)[:100]}")
                # Fall back to active version ETag if inactive didn't yield one
                if not etag:
                    base_url = object_url.replace('/source/main', '')
                    _, etag = self.get_object_source(base_url, return_etag=True)
                if self.debug_enabled:
                    self._debug(f"[DEBUG] set_object_source - Final ETag for If-Match: {etag}")
            except Exception as e:
                if self.debug_enabled:
                    self._debug(f"[DEBUG] set_object_source - Failed to get ETag: {str(e)[:100]}")
                # Continue without ETag - some systems may not require it

        # Define different transport approaches to try
        # Format: (use_header, use_param, description)
        # SIRA = PARAM-ÖNCE (2026-10-12). Eskiden yaklaşım-1 "yalnız header"dı; bu sıranın
        # yazılı bir gerekçesi bulunamadı (ilk içe aktarımdan beri; changelog/removed-controls/
        # lessons-learned'de kayıt yok). Ölçülen: on-prem bir sistemde, tek sınıf, ham
        # LOCK→PUT→UNLOCK — yalnız header (geçerli istekle bile) → 409, yalnız `corrNr` → 200;
        # aynı handle'da header-409 sonrası `corrNr` → 200 (o sistemde handle yanmadı).
        # known-errors §12.7c'deki vaka ise yaklaşım-1'in handle'ı YAKTIĞINI (sonraki 3'ü 423)
        # gösterdi. Her iki durumda da çalışan biçim `corrNr` query'si ⇒ ilk o denenir; header
        # yalnız param'ın REDDEDİLDİĞİ sistem için geride yedek kalır.
        transport_approaches = [
            (False, True, 'corrNr query parameter only'),
            (True, True, 'both header and parameter'),
            (True, False, 'X-sap-adt-transport header only'),
            (False, False, 'no transport (object may not need it)'),
        ]

        # Try each transport approach — Issue #423: yalnız `transport_bicim_reddi_mi` doğruysa
        # sonraki biçime geçilir; her deneme (biçim, kod, öz) olarak kaydedilir ve hata metnine girer.
        denemeler = []
        for attempt_num, (use_header, use_param, desc) in enumerate(transport_approaches, 1):
            if self.debug_enabled:
                self._debug(f"[DEBUG] set_object_source - approach {attempt_num}: {desc}")

            headers = self._get_headers('text/plain', 'text/plain')

            # CRITICAL: Add If-Match header with ETag - required by SAP for class updates!
            if etag:
                headers['If-Match'] = etag
                if self.debug_enabled:
                    self._debug(f"[DEBUG] set_object_source - Adding If-Match header: {etag}")

            # Build query parameters - lockHandle is always passed as query param (abap-adt-api pattern)
            params = {}

            # Add lock handle as query parameter (abap-adt-api pattern)
            # This is the CORRECT way - NOT as a header!
            if lock_handle and lock_handle not in ['NO_LOCK_SUPPORT', 'IMPLICIT_LOCK', None, '']:
                params['lockHandle'] = lock_handle

            # Set transport parameters
            if transport:
                if use_header:
                    headers['X-sap-adt-transport'] = transport
                if use_param:
                    params['corrNr'] = transport

            if self.debug_enabled and lock_handle:
                self._debug(f"[DEBUG] set_object_source - using lockHandle as query param: {lock_handle[:50]}...")

            response = self._request_with_csrf_retry(
                'put', f"{self.url}{object_url}",
                headers=headers,
                data=source_code.encode('utf-8'),
                params=params,
            )

            # Check for 423 lock error when we have NO_LOCK_SUPPORT
            if (response.status_code == 423 and
                lock_handle == 'NO_LOCK_SUPPORT' and
                ('lockHandle' in response.text or 'invalid lock' in response.text.lower())):

                if self.debug_enabled:
                    self._debug("[DEBUG] set_object_source - Got 423 lock error with NO_LOCK_SUPPORT")
                    self._debug("[DEBUG] set_object_source - SAP requires explicit lock but endpoint unavailable")
                    self._debug("[DEBUG] set_object_source - This is a fundamental limitation, cannot proceed via ADT")

                # This is a hard error - SAP requires locks but we can't get them via ADT
                raise SAPLockError(
                    f"Cannot edit object via ADT on this SAP system. "
                    f"The system requires explicit locking but doesn't support ADT lock endpoints. "
                    f"Please use SAP GUI (SE24/SE80) to edit this object. "
                    f"Error: {response.text[:200]}",
                    status_code=response.status_code,
                    response_text=response.text[:500]
                )

            if response.status_code in [200, 201, 204]:
                if self.debug_enabled:
                    self._debug(f"[DEBUG] set_object_source - SUCCESS with approach {attempt_num}")
                return True

            denemeler.append((desc, response.status_code, put_deneme_ozu(response.text)))

            # Handle 412 Precondition Failed (ETag mismatch) - retry with inactive ETag
            if response.status_code == 412:
                if self.debug_enabled:
                    self._debug(f"[DEBUG] set_object_source - 412 ETag mismatch, attempting inactive ETag retry")
                try:
                    resp_inact = self.session.get(
                        f"{self.url}{object_url}",
                        headers=self._get_headers('text/plain'),
                        params={'version': 'inactive'},
                        timeout=self.timeout_short
                    )
                    if resp_inact.status_code == 200:
                        retry_etag = resp_inact.headers.get('ETag') or resp_inact.headers.get('etag')
                        if retry_etag and retry_etag != etag:
                            if self.debug_enabled:
                                self._debug(f"[DEBUG] set_object_source - Retrying with inactive ETag: {retry_etag}")
                            headers['If-Match'] = retry_etag
                            etag = retry_etag  # Update for subsequent attempts
                            retry_resp = self._request_with_csrf_retry(
                                'put', f"{self.url}{object_url}",
                                headers=headers,
                                data=source_code.encode('utf-8'),
                                params=params,
                            )
                            if retry_resp.status_code in [200, 201, 204]:
                                if self.debug_enabled:
                                    self._debug("[DEBUG] set_object_source - SUCCESS with inactive ETag retry")
                                return True
                            denemeler.append((f"{desc} [412 sonrasi inaktif ETag tekrari]",
                                              retry_resp.status_code, put_deneme_ozu(retry_resp.text)))
                            # PR #427 F3: durma kararı ve rapor TEKRARIN yanıtına bakar. Eskiden
                            # ilk 412'ye bakılıyordu ⇒ "412 → tekrar 400" (içerik reddi) yine
                            # sonraki biçime düşüyordu. Tekrar da biçim reddiyse (412/409/
                            # Parameter) aşağıdaki karar sonraki biçime geçmeyi sürdürür (L4b).
                            response = retry_resp
                except Exception as e_retry:
                    if self.debug_enabled:
                        self._debug(f"[DEBUG] set_object_source - 412 retry failed: {str(e_retry)[:100]}")

            # Issue #423: sonraki biçime YALNIZ transport-biçimi reddinde geçilir (yukarıdaki
            # `transport_bicim_reddi_mi` gerekçesi). Son biçimde de reddedilirse aşağıda raporlanır —
            # eskiden son biçimdeki "Parameter … could not be found" döngüyü bitirip `True`
            # döndürüyordu (yazılmamış kaynak için sahte başarı).
            _son = attempt_num == len(transport_approaches)
            if transport_bicim_reddi_mi(response.status_code, response.text) and not _son:
                if self.debug_enabled:
                    self._debug(f"[DEBUG] set_object_source - transport-format rejection "
                                f"({response.status_code}) with approach {attempt_num}, trying next")
                continue  # Try next approach

            # DUR: bu yanıt (içerik/sunucu reddi ya da son biçim) çağırana raporlanır.
            if self.debug_enabled:
                self._debug(f"[DEBUG] set_object_source - stopping at approach {attempt_num} "
                            f"({response.status_code})")
            # ADT hata yanıtı ÇOK-MESAJLI XML olabilir (headline + satır-numaralı asıl
            # hata). Eskiden response.text[:300] ile kesiliyordu → gerçek (line-no) hata
            # gizleniyordu (ZSD001 C4 patinajı: "unknown comments" headline'dı, asıl hata
            # truncate'liydi). Artık TAM yanıt yakalanır. (Fix 2026-06-15, kullanıcı içgörüsü.)
            _full = response.text or ''
            _liste = put_denemeleri_metni(denemeler)
            print(f"[set_object_source] DENEMELER ({len(denemeler)}):\n{_liste}")
            print(f"[set_object_source] FULL ERROR RESPONSE ({response.status_code}), "
                  f"{len(_full)} chars:\n{_full}")

            # ── 423 = §12.7'nin SEMPTOMU: teşhis TAM BURADA basılır ────────────────
            _tani = ''
            if response.status_code == 423:
                _tani = self.put_423_diagnosis(object_url, transport)
                print(_tani)

            if _son:
                _bas = f"Failed to set source after {attempt_num} attempts."
            else:
                _bas = (f"Failed to set source: transport-bicim denemesi {attempt_num}/"
                        f"{len(transport_approaches)}'de DURDU — HTTP {response.status_code} "
                        f"transport-bicimi reddi degil (icerik/sunucu yaniti); sonraki "
                        f"bicimler DENENMEDI.")
            _hata = SAPADTError(
                f"{_bas}\nDENEMELER ({len(denemeler)}):\n{_liste}\n"
                f"Response ({response.status_code}), FULL:\n{_full}{_tani}",
                status_code=response.status_code,
                response_text=_full
            )
            _hata.denemeler = list(denemeler)
            raise _hata

        # Döngü ya başarıyla döner ya da son biçimde raporlayıp fırlatır; buraya düşmek bir
        # kod kusurudur ⇒ sahte başarı (`True`) yerine fail-closed.
        raise SAPADTError("set_object_source: transport-bicim dongusu sonuc uretmedi "
                          f"(denemeler={len(denemeler)})")

    def set_include_source(self, include_url, source_code, lock_handle, transport=None, etag=None):
        """PUT source code directly to a method-level include URL.

        Unlike set_object_source(), this method does NOT append '/source/main'.
        Use for method-include fallback when activation fails with "Implementation missing".

        The include_url should point to the specific include endpoint, e.g.:
            /sap/bc/adt/oo/classes/ZCL_FOO/includes/implementations/MY_METHOD

        Args:
            include_url: ADT path to the include (no base URL, no /source/main suffix)
            source_code: Method body to PUT (full METHOD...ENDMETHOD block)
            lock_handle: Active lock handle from lock_object()
            transport: Transport corrNr (same transport as for source/main PUT)
            etag: If-Match ETag; fetched automatically from include URL if None
        """
        # Auto-fetch ETag from the include URL if not provided
        if not etag:
            try:
                resp = self.session.get(
                    f"{self.url}{include_url}",
                    headers=self._get_headers('text/plain'),
                    timeout=self.timeout_short
                )
                if resp.status_code == 200:
                    etag = resp.headers.get('ETag') or resp.headers.get('etag')
                    if self.debug_enabled:
                        self._debug(f"[DEBUG] set_include_source - Fetched ETag: {etag}")
            except Exception as e:
                if self.debug_enabled:
                    self._debug(f"[DEBUG] set_include_source - ETag fetch failed: {str(e)[:80]}")

        headers = self._get_headers('text/plain', 'text/plain; charset=utf-8')
        headers['X-sap-adt-sessiontype'] = 'stateful'
        if etag:
            headers['If-Match'] = etag

        params = {'lockHandle': lock_handle}
        if transport:
            params['corrNr'] = transport

        if self.debug_enabled:
            self._debug(f"[DEBUG] set_include_source - PUT {include_url}, transport={transport}, etag={etag}")

        response = self.session.put(
            f"{self.url}{include_url}",
            headers=headers,
            params=params,
            data=source_code.encode('utf-8'),
            timeout=self.timeout_default
        )
        self._update_cookies(response)

        if response.status_code in (200, 204):
            return True
        else:
            raise SAPADTError(
                f"Method include PUT failed ({response.status_code}): {response.text[:300]}",
                status_code=response.status_code,
                response_text=response.text[:500]
            )

    def _extract_lock_handle(self, response):
        """Extract lock handle from a lock response (header or XML body).

        Args:
            response: requests.Response from a lock endpoint

        Returns:
            Lock handle string or None
        """
        # Priority 1: Check response header
        lock_handle = response.headers.get('X-sap-adt-lockHandle')
        if lock_handle:
            return lock_handle

        # Priority 2: Regex on XML body
        match = re.search(r'<LOCK_HANDLE>([^<]+)</LOCK_HANDLE>', response.text)
        if match:
            return match.group(1)

        # Priority 3: Full XML parse
        try:
            root = ET.fromstring(response.text)
            for elem in root.iter():
                if 'LOCK_HANDLE' in elem.tag and elem.text:
                    return elem.text
        except ET.ParseError:
            pass

        return None

    def _extract_lock_xml_field(self, response, field_name):
        """Extract a named field from a lock response XML body (e.g. CORRNR, LOCK_HANDLE).

        Args:
            response: requests.Response from a lock endpoint
            field_name: XML element name to extract (e.g. 'CORRNR')

        Returns:
            Field value string or None
        """
        # Regex on XML body (fast path)
        match = re.search(rf'<{re.escape(field_name)}>([^<]+)</{re.escape(field_name)}>', response.text)
        if match:
            return match.group(1).strip()

        # Full XML parse (handles namespace prefixes)
        try:
            root = ET.fromstring(response.text)
            for elem in root.iter():
                local = elem.tag.split('}')[-1] if '}' in elem.tag else elem.tag
                if local == field_name and elem.text:
                    return elem.text.strip()
        except ET.ParseError:
            pass

        return None

    def _extract_modification_support(self, response):
        """MODIFICATION_SUPPORT'u lock yanıtından oku — ÜÇ DEĞERLİ, tahmin YOK.

        Returns (deger, durum):
            ('NoModification', 'value')  — alan dolu bir değer taşıyor
            (None, 'empty')              — alan VAR, değer YOK (`<MODIFICATION_SUPPORT/>`)
            (None, 'absent')             — alan yanıtta hiç yok
            (None, 'unparsable')         — gövde XML olarak çözülemedi

        'empty'/'absent' HATA DEĞİLDİR — 2026-08-09 canlı ölçümünde sağlıklı bir DDLS
        kilidi tam da self-closing BOŞ alan döndürdü. 'unparsable' da hata değildir ama
        GÖRÜNÜR kalmalıdır: "doğrulama koşamadı" ≠ "doğrulandı" (infra-changelog §127 sınıfı).

        Not: paylaşılan `_extract_lock_xml_field` (CORRNR/IS_LINK_UP) bu dört hâli TEK bir
        None'a katlar; onun sözleşmesi değiştirilmedi (blast-radius) — bu yüzden ayrı okuyucu.
        """
        alan = re.escape(LOCK_MODIFICATION_SUPPORT_FIELD)
        govde = getattr(response, 'text', None)
        if not isinstance(govde, str) or not govde.strip():
            return None, 'unparsable'

        # 1) Hızlı yol: <ALAN>değer</ALAN> (boş çift de buraya düşer)
        m = re.search(rf'<(?:\w+:)?{alan}\s*>([^<]*)</(?:\w+:)?{alan}\s*>', govde)
        if m:
            deger = m.group(1).strip()
            return (deger, 'value') if deger else (None, 'empty')

        # 2) Self-closing — CANLI ölçtüğümüz şekil budur: <MODIFICATION_SUPPORT/>
        if re.search(rf'<(?:\w+:)?{alan}(\s[^<>]*)?/>', govde):
            return None, 'empty'

        # 3) Tam XML parse (namespace / attribute'lu / biçimlendirilmiş gövde)
        try:
            root = ET.fromstring(govde)
        except Exception:
            return None, 'unparsable'
        for elem in root.iter():
            local = elem.tag.split('}')[-1] if '}' in elem.tag else elem.tag
            if local == LOCK_MODIFICATION_SUPPORT_FIELD:
                deger = (elem.text or '').strip()
                return (deger, 'value') if deger else (None, 'empty')
        return None, 'absent'

    def _object_name_from_url(self, object_url):
        """ADT obje URL'inden obje adını türet (E071 teşhis sorgusu için).

        '/sap/bc/adt/oo/classes/zcl_foo' -> 'ZCL_FOO'
        '/sap/bc/adt/oo/classes/%2fns%2fcl_x/source/main' -> '/NS/CL_X'  (namespace tesisatı G4,
        2026-11-15: eski `.upper()` `%2FNS%2FCL_X` basıyordu ⇒ E071 teşhis sorgusu 0 satır)
        Çözülemezse '<OBJE>' yer tutucusu döner — yer tutucu dürüsttür, tahmin edilen ad değil.
        Ayrıştırma TEK yerde: `utils.ad_politikasi.url_adi`.
        """
        try:
            from utils.ad_politikasi import url_adi
            return url_adi(object_url) or '<OBJE>'
        except Exception:
            return '<OBJE>'

    def put_423_diagnosis(self, object_url, transport=None):
        """PUT `423` düştüğünde basılacak teşhis metni (playbook/known-errors.md §12.7).

        ⚠ ORTAK HELPER — ÜÇ ayrı PUT yolu bunu kullanır (`set_object_source`,
        `push_textpool.py`, `sap_set_object_description.py`). Metni kopyalama: §12.7'nin
        bedeli zaten "aynı teşhis bir yerde var, kullanılan yolda yok" olmasıydı.

        NEDEN LOCK ANINDA DEĞİL DE BURADA (2026-08-10):
          Teşhis bir zamanlar lock yanıtındaki `MODIFICATION_SUPPORT`'a bağlıydı ve orada
          bir KAPI'ya dönüşmüştü (#99). Ölçüm o kapının %100 yanlış-pozitif olduğunu
          gösterdi: bu sistemde CLAS'ın HEPSİ `NoModification` döndürüyor (5/5, hepsi
          başarıyla push edildi). Karar semptomu GERÇEKTEN gördüğümüz yere ertelendi —
          burada yanlış-pozitif üretme riski yoktur, çünkü PUT zaten düşmüştür.

        İKİ KÖK BİRLİKTE VERİLİR — tek kök dayatmak, 2026-08-09'da bir saat kaybettiren
        "transport kovalama" sapmasının ta kendisiydi.
        """
        obje = self._object_name_from_url(object_url)
        mod = getattr(self, '_last_lock_modification_support', None)
        return (
            f"\n[423 TEŞHİSİ — playbook/known-errors.md §12.7]\n"
            f"  SAP kilidi VERDİ ama PUT'u reddetti. İki olası kök var:\n"
            f"  1) {obje} kullanılan transport'a"
            f"{(' (' + str(transport) + ')') if transport else ''} KAYITLI DEĞİL.\n"
            f"     Tek sorgu, kesin:\n"
            f"       SELECT trkorr, pgmid, object, obj_name FROM e071 "
            f"WHERE obj_name = '{obje}'\n"
            f"     Kullandığın corrNr o listede YOKSA sebep budur "
            f"(SE01/SE09 → kaydı taşı ya da o transport'u kullan).\n"
            f"  2) lock handle bayat/geçersiz (oturum düştü ya da lock'tan sonra araya "
            f"GET girdi) → TAZE lock al.\n"
            f"  ⛔ CSRF/oturum teorisi KOVALAMA — §12.7 o yanlış teşhisi belgeler.\n"
            f"  ℹ Lock yanıtındaki MODIFICATION_SUPPORT={mod!r} bu ayrımı YAPMAZ: "
            f"CLAS'ta sağlıklı objede de 'NoModification' döner (§12.7b)."
        )

    def _istek_sahibi_metni(self, trkorr):
        """Q362 (2026-10-12): istek sahibini (E070.AS4USER) oku → metin parçası.

        Döner: ``"sahibi <KULLANICI>"`` ya da ``"sahip okunamadı: <sebep>"``.
        ⛔ ASLA istisna fırlatmaz — çağıran bir HATA dalıdır (SAPLockError'ı fırlatmak
        üzeredir); sahip sorgusu düşerse (500/ağ/bozuk XML) o dalın kendisi bozulmamalı.
        Salt-okur tek SELECT; çağıran kilidi bu çağrıdan ÖNCE bırakır. Okunan değer
        `self._last_lock_istek_sahibi`'ye yazılır (None = okunamadı) — `sap_client`
        Bug-11 uyarısı sahibi buradan adlandırır.
        """
        self._last_lock_istek_sahibi = None
        try:
            t = str(trkorr or '').strip().upper()
            if not re.fullmatch(r'[A-Z0-9]{10}', t):
                return "sahip okunamadı: istek numarası biçimi tanınmadı"
            xml = self.run_query(f"SELECT AS4USER FROM E070 WHERE TRKORR = '{t}'", row_number=1)
            ns = '{http://www.sap.com/adt/dataPreview}'
            root = ET.fromstring(xml)
            for col in root.iter(f'{ns}columns'):
                meta = col.find(f'{ns}metadata')
                if meta is None or (meta.get(f'{ns}name') or '').upper() != 'AS4USER':
                    continue
                for d in col.iter(f'{ns}data'):
                    deger = (d.text or '').strip()
                    if deger:
                        self._last_lock_istek_sahibi = deger
                        return f"sahibi {deger}"
            return "sahip okunamadı: E070 yanıtında AS4USER yok"
        except Exception as e:
            return f"sahip okunamadı: {type(e).__name__}"

    def _release_lock_after_failure(self, object_url, lock_handle, ok_message):
        """Hemen ardından raise edeceğimiz kilidi bırak (stale enqueue bırakma).

        Kilidi bırakmazsak teşhis edilebilir tek hata, bir sonraki çağıran için ikinci ve
        ALAKASIZ bir hataya (stale lock) dönüşür.
        """
        try:
            actual_handle = lock_handle or 'IMPLICIT_LOCK'
            if actual_handle and actual_handle != 'IMPLICIT_LOCK':
                # Q359: dönüş OKUNUR — eskiden `False`'ta da `ok_message` ("Lock released")
                # basılıyordu (dönüş hep True'ydu, okunması gerekmiyordu).
                if self.unlock_object(object_url, actual_handle) is False:
                    print(kilit_birakilamadi_uyarisi(self._object_name_from_url(object_url)))
                else:
                    print(ok_message)
        except Exception:
            print(kilit_birakilamadi_uyarisi(self._object_name_from_url(object_url)))

    def _verify_and_return_lock(self, response, object_url, transport, label='', access_mode='MODIFY'):
        """Extract lock handle + CORRNR + IS_LINK_UP from a successful (200) lock response.

        Stores:
          self._last_lock_corrnr          — SAP-assigned transport (authoritative)
          self._last_lock_is_link_up      — 'X' if object is in a FOREIGN transport
          self._last_lock_effective_transport — transport caller should use for PUT
          self._last_lock_modification_support / _state — MODIFICATION_SUPPORT (üç değerli)

        MODIFICATION_SUPPORT semantics (known-errors.md §12.7 + §12.7b):
          - HİÇBİR değer akışı KESMEZ. Değer yalnız kaydedilir + tek satır iz bırakılır.
            Ölçüm (2026-08-10): CLAS 5/5 'NoModification' (hepsi başarıyla push edildi),
            DDLS 3/3 boş ⇒ değer obje-tipine bağlı NORMAL bir çıktıdır, "engel" değil.
          - Bir zamanlar (#99, aynı gün) 'NoModification' SAPLockError fırlatıyordu; bu
            ölçülmemiş bir varsayımdı ve TÜM class-push yolunu kapattı → geri alındı.
          - Gövde parse edilemezse → GÖRÜNÜR uyarı ("doğrulanmadı" ≠ "temiz"), yine blok yok.

        CORRNR semantics (confirmed from SAP source: CL_ADT_CTS_MANAGEMENT.get_transport_info):
          - SAP always returns the K-type WORKBENCH REQUEST number (e.g. NPLK900001)
          - NOT the S-type child task (SAP handles that internally)
          - In the normal case CORRNR == the transport we requested

        IS_LINK_UP semantics (confirmed from SAP source: is_obj_recorded_in_foreign_req):
          - IS_LINK_UP='X' means the object is recorded in a FOREIGN transport request
            where the current user has NO task (another developer's transport)
          - IS_LINK_UP=empty means the current user HAS a task in the transport (safe)
          - IMPORTANT: IS_LINK_UP='X' is NOT "S-type child task" — that was incorrect
            (an S-type task yields IS_LINK_UP=empty; the difference surfaces in CORRNR)
          - ⛔ 2026-09-03 (Q219) — the previous wording drew a FALSE conclusion from a
            true premise: it said an S-type task returns a K-type CORRNR that therefore
            never differs. The premise holds, the conclusion does NOT. CORRNR is ALWAYS
            the K-type WORKBENCH REQUEST, so passing an S-type TASK as `transport`
            ALWAYS mismatches and fail-fasts below. Pass the REQUEST (K), never the
            TASK (S). A caller that only knows the task must resolve it first
            (`sap_client._find_existing_transport` → E070.STRKORR = parent request).
            Cost of the old sentence: three burned agent turns in this house.

        If CORRNR != transport:
          - IS_LINK_UP='X' → FOREIGN transport (another developer's) → fail fast
          - IS_LINK_UP=empty → the current user has a TASK under that request; the
            request ITSELF may belong to someone else (Q362) → fail fast, owner named

        Returns:
            lock_handle string, or 'IMPLICIT_LOCK' when SAP omits it.
        """
        lock_handle = self._extract_lock_handle(response)
        corrnr_actual = self._extract_lock_xml_field(response, 'CORRNR')
        is_link_up = self._extract_lock_xml_field(response, 'IS_LINK_UP')

        self._last_lock_corrnr = corrnr_actual
        self._last_lock_is_link_up = is_link_up
        self._last_lock_effective_transport = corrnr_actual or transport

        prefix = f"[DEBUG] lock_object{(' ' + label) if label else ''}"
        if self.debug_enabled:
            self._debug(
                f"{prefix} - lock_handle: {(lock_handle or '')[:50]}... "
                f"CORRNR: {corrnr_actual}, IS_LINK_UP: {is_link_up}"
            )

        if corrnr_actual and transport and corrnr_actual.upper() != transport.upper():
            # CORRNR mismatch: SAP assigned a different transport than requested.
            # Fail fast in both cases — no PUT attempted, no ghost E071 entry written.
            print(f"\n[TRANSPORT MISMATCH] SAP assigned transport: {corrnr_actual}")
            print(f"[TRANSPORT MISMATCH] Requested transport  : {transport}")
            self._release_lock_after_failure(
                object_url, lock_handle,
                f"[OK] Lock released to prevent ghost transport.")

            if is_link_up == 'X':
                # IS_LINK_UP='X': object is in a FOREIGN transport — another developer's.
                # Source: CL_ADT_CTS_MANAGEMENT.is_obj_recorded_in_foreign_req() returns
                # abap_true when current user has NO task in the transport holding the lock.
                sahip_metni = self._istek_sahibi_metni(corrnr_actual)
                raise SAPLockError(
                    f"Object is recorded in FOREIGN transport {corrnr_actual} (IS_LINK_UP=X).\n"
                    f"Istek {corrnr_actual} ({sahip_metni}).\n\n"
                    f"This transport belongs to another developer — pushing to it would\n"
                    f"inject your changes without the owner's knowledge.\n\n"
                    f"Fix:\n"
                    f"  1. SE01/SE09 → open transport {corrnr_actual} → remove object entry\n"
                    f"     (only if authorised — coordinate with the transport owner)\n"
                    f"  2. SM12'de bu objenin kilidini KONTROL ET (silme/birakma karari\n"
                    f"     kullanicidadir — ADR 0005-C; ajan kilit silmez)\n"
                    f"  3. Retry the push with transport {transport}\n\n"
                    f"[ACTION REQUIRED] STOP. Do NOT retry automatically. Report to user.",
                    status_code=409,
                    response_text=response.text[:500]
                )
            else:
                # IS_LINK_UP=empty: object is in a DIFFERENT transport of the same user.
                # (Stale E071 entry from an older workbench request, or user has
                #  multiple active transports for the same package/layer.)
                # ⛔ Q362 (2026-10-12): eski metin "The object is in your own transport <K>"
                # diyordu. IS_LINK_UP=boş'un anlamı "o istek altında SENİN GÖREVİN var"dır —
                # isteğin KENDİSİ başkasına ait olabilir (dış kaynakta ölçülmüş vaka: istek
                # başkasının, görev bizimdi). Sahip artık ADIYLA söylenir; okunamazsa
                # "sahip okunamadı" der ve dal AYNEN çalışır (aynı istisna sınıfı/kodu).
                # Fix metninden SM12 kilit bırakma önerisi ÇIKARILDI (ADR 0005-C).
                sahip_metni = self._istek_sahibi_metni(corrnr_actual)
                raise SAPLockError(
                    f"SAP assigned transport {corrnr_actual} but {transport} was requested.\n\n"
                    f"Istek {corrnr_actual} ({sahip_metni}), altinda gorevin var (IS_LINK_UP bos).\n"
                    f"Bu 'senin istegin' demek DEGILDIR — istegin sahibi baskasi olabilir.\n"
                    f"A stale E071 entry or transport layer mismatch caused SAP to override\n"
                    f"the corrNr hint.\n\n"
                    f"Fix:\n"
                    f"  1. SE01/SE09 → open transport {corrnr_actual} → move/delete object entry\n"
                    f"     (istek baskasinin ise sahibiyle koordine et)\n"
                    f"  2. SM12'de bu objenin kilidini KONTROL ET (silme/birakma karari\n"
                    f"     kullanicidadir — ADR 0005-C; ajan kilit silmez)\n"
                    f"  3. Retry the push with transport {transport}\n\n"
                    f"  Or: use transport {corrnr_actual} instead of {transport}"
                    f" (yalniz istek sahibi uygunsa).\n"
                    f"  Diagnostic: SELECT STRKORR, AS4USER FROM E070 WHERE TRKORR = '{corrnr_actual}'\n"
                    f"  (STRKORR shows parent K-type request if {corrnr_actual} is a task)",
                    status_code=409,
                    response_text=response.text[:500]
                )
        else:
            if corrnr_actual:
                print(f"      [INFO] SAP-assigned transport (CORRNR): {corrnr_actual}")
            else:
                print(f"      [INFO] SAP did not return CORRNR in lock response (cannot verify transport assignment)")

        # ── MODIFICATION_SUPPORT: "kilit verildi ama obje değiştirilemez" (§12.7) ──
        # ⚠ CORRNR boşluğu BİLEREK hata sayılmaz (DDLS'te normal; DTEL/DOMA bu modeli hiç
        # kullanmıyor) — ayırt edici sinyal yalnızca bu alandır.
        mod_deger, mod_durum = self._extract_modification_support(response)
        self._last_lock_modification_support = mod_deger
        self._last_lock_modification_support_state = mod_durum
        self._debug(f"{prefix} - MODIFICATION_SUPPORT: {mod_deger!r} (durum={mod_durum})")

        if mod_durum == 'unparsable':
            # "Doğrulama koşamadı" sessizce "sorun yok"a katlanmaz — iz bırak, ama BLOKLAMA.
            print("      [WARN] MODIFICATION_SUPPORT could not be read (lock response is not "
                  "parsable XML) — modifiability NOT verified (this is not a clean bill of health).")

        if (mod_durum == 'value'
                and mod_deger.casefold() == LOCK_NO_MODIFICATION
                and str(access_mode or '').upper() == 'MODIFY'):
            # ⛔ BU DAL BLOKLAMAZ — 2026-08-10 REGRESYON DÜZELTMESİ (öncesi: SAPLockError).
            # Ölçüldü: bu sistemde CLAS kilitleri 5/5 `NoModification` döndürüyor ve o 5
            # sınıfın hepsi aynı gün BAŞARIYLA push edildi ⇒ değer sağlıklı objede de var,
            # yani AYIRT EDİCİ DEĞİL. Fırlatan sürüm tüm class-push yolunu kapattı ve mesajı
            # §12.7'ye atıf yaptığı için teşhisi 5 deneme boyunca transport'a saptırdı.
            # Değer teşhis BAĞLAMI olarak yukarıda saklandı; §12.7'nin gerçek vakası PUT
            # 423'ünde yakalanır (set_object_source, "423 TEŞHİSİ" bloğu) — yani KARAR,
            # semptomu GERÇEKTEN gördüğümüz yere ertelendi. Burada yalnız tek satır iz.
            print(f"      [INFO] MODIFICATION_SUPPORT={mod_deger} — bu sistemde CLAS kilitleri "
                  f"için NORMAL (ölçüm 2026-08-10: 5/5 sağlıklı sınıf; DDLS'te alan boş).")
            print(f"             Tek başına engel DEĞİL, akış sürüyor. PUT 423 ile düşerse "
                  f"teşhis orada basılır → known-errors.md §12.7 + §12.7b.")

        return lock_handle or 'IMPLICIT_LOCK'

    def lock_object(self, object_url, access_mode='MODIFY', transport=None, max_attempts=4, allow_no_transport=False):
        """
        Lock an ABAP object with multiple fallback strategies.

        Tries different locking mechanisms in order:
        1. Standard REST lock endpoint (/sap/bc/adt/locks)
        2. Core object lock endpoint (/sap/bc/adt/core/objectlock)
        3. Object-specific lock (via object URL with _action=LOCK)
        4. Implicit locking (no explicit lock, relies on stateful session)
        5. Return 'NO_LOCK_SUPPORT' if all attempts fail

        Note: Some SAP systems may not support the explicit lock endpoint.
        In those cases, this function returns a placeholder lock handle
        and operations proceed without explicit locking.

        IMPORTANT: Always pass the target transport so SAP CTS registers the lock
        under the correct transport (corrNr). Without corrNr, SAP auto-creates a
        new transport which causes 409 deadlock conflicts on subsequent pushes.

        Args:
            object_url: URL of the object to lock
            access_mode: 'MODIFY' or 'READ'
            transport: Transport request number (corrNr). If provided, the lock is
                       registered under this transport, preventing SAP from creating
                       a ghost transport automatically.
            max_attempts: Maximum number of lock strategies to try

        Returns:
            Lock handle string, or 'NO_LOCK_SUPPORT' if locks not available
        """
        # ADR 0005-A ad kapısı (B119) — URL'deki ad müşteri değilse SAP'ye istek GİTMEZ (`_url_ad_kapisi`).
        _url_ad_kapisi(object_url)
        if self.debug_enabled:
            self._debug(f"[DEBUG] lock_object - URL: {object_url}, access_mode: {access_mode}")

        # WORKFLOW GUARD: Hard stop when transport is missing.
        # Without corrNr, SAP CTS auto-creates a ghost transport during lock which
        # causes 409 deadlocks on the subsequent set_object_source()/delete call.
        # allow_no_transport=True is reserved for cleanup-only callers (clear_enqueue_lock)
        # that do lock→unlock with no write in between and therefore won't trigger a CTS entry.
        if not transport and not allow_no_transport:
            raise SAPADTError(
                "[TRANSPORT REQUIRED] lock_object() must be called with a transport (corrNr).\n"
                "\n"
                "Without corrNr, SAP CTS auto-creates a ghost transport and registers the lock\n"
                "under it. The subsequent set_object_source() with the real transport gets 409.\n"
                "\n"
                "Fix — resolve transport BEFORE locking, then pass it:\n"
                "    transport = 'TRXXXXXX'\n"
                "    lock_handle = client.lock_object(object_url, transport=transport)\n"
                "\n"
                "See references/WORKFLOWS.md -> Low-Level Pattern for the full correct template."
            )

        # Ensure we have CSRF token
        if not self.csrf_token:
            if self.debug_enabled:
                self._debug("[DEBUG] lock_object - fetching CSRF token")
            self.fetch_csrf_token()

        # Build lock request body (used for strategies 1-3)
        lock_body = f'''<?xml version="1.0" encoding="UTF-8"?>
<adtcore:objectReferences xmlns:adtcore="http://www.sap.com/adt/core">
  <adtcore:objectReference adtcore:uri="{object_url}" adtcore:name=""/>
</adtcore:objectReferences>'''

        # Define lock strategies to try in order
        # Format: (endpoint, use_query_param, description)
        lock_strategies = [
            ('/sap/bc/adt/locks', True, 'Standard REST lock endpoint'),
            ('/sap/bc/adt/core/objectlock', True, 'Core object lock endpoint'),
            (None, False, 'Object-specific lock via URL'),
        ]

        # 2026-08-10: her denemenin SONUCU toplanır. Aşağıdaki döngü-sonu kararı buna
        # dayanır; eskiden hiçbir yerde tutulmuyordu (bkz. döngü sonundaki açıklama).
        # Öğe biçimi: (strateji_adı, sonuç) — sonuç int HTTP statüsü ya da 'exc:<Ad>'.
        self._last_lock_attempts = []
        deneme_sonuclari = self._last_lock_attempts
        # Q383② (2026-11-07): her non-404 denemenin SAP SEBEBİ (T100 + metin) de toplanır.
        # Eskiden yalnız statü tutuluyordu ⇒ sondaki özet `strateji -> 403` diyor, gövdedeki
        # T100 mesajını (ölçülen vaka: FUGR include'u `programs/includes` yolundan kilitlemek
        # → `TK/103 "Nesne adı için sözdizim olanaksız"`) ATIYOR ve koşulsuz "yetki (S_DEVELOP)"
        # öneriyordu — teşhis yanlış yöne gidiyordu. Öğe: (strateji, statü, sap_hata_sebebi|None).
        # `deneme_sonuclari` 2'li biçimini KORUR (404-ayrımı ona dayanır).
        self._last_lock_sebepler = []
        kilit_sebepleri = self._last_lock_sebepler

        def _deneme_kaydet(ad, statu, govde=None):
            deneme_sonuclari.append((ad, statu))
            kilit_sebepleri.append((ad, statu, sap_hata_sebebi(govde) if govde else None))

        # Try each lock strategy
        for attempt_num, (endpoint, use_query_param, description) in enumerate(lock_strategies, 1):
            if self.debug_enabled:
                self._debug(f"[DEBUG] lock_object attempt {attempt_num}/{len(lock_strategies)}: {description}")

            try:
                if endpoint:
                    # Strategy 1 & 2: REST endpoint based locking
                    headers = self._get_headers(
                        'application/vnd.sap.as+xml;charset=UTF-8;dataname=com.sap.adt.lock.result;q=0.8, application/vnd.sap.as+xml;charset=UTF-8;dataname=com.sap.adt.lock.result2;q=0.9',
                        'application/xml'
                    )
                    headers['X-sap-adt-sessiontype'] = 'stateful'

                    params = {}
                    if use_query_param:
                        params['_action'] = 'LOCK'
                        params['accessMode'] = access_mode
                        if transport:
                            params['corrNr'] = transport

                    response = self.session.post(
                        f"{self.url}{endpoint}",
                        headers=headers,
                        data=lock_body,
                        params=params,
                        timeout=self.timeout_short
                    )
                    self._update_cookies(response)
                else:
                    # Strategy 3: Object-specific lock via object URL with _action=LOCK
                    # This matches abap-adt-api pattern: POST to object URL with _action=LOCK
                    # NO body, just query parameters
                    headers = self._get_headers()
                    # Use the correct Accept header for lock response (abap-adt-api pattern)
                    headers['Accept'] = 'application/*,application/vnd.sap.as+xml;charset=UTF-8;dataname=com.sap.adt.lock.result'
                    headers['X-sap-adt-sessiontype'] = 'stateful'

                    lock_params = {'_action': 'LOCK', 'accessMode': access_mode}
                    if transport:
                        lock_params['corrNr'] = transport
                    response = self.session.post(
                        f"{self.url}{object_url}",
                        headers=headers,
                        params=lock_params,
                        timeout=self.timeout_short
                    )
                    self._update_cookies(response)

                if self.debug_enabled:
                    self._debug(f"[DEBUG] lock_object attempt {attempt_num} - status: {response.status_code}")

                # Success!
                if response.status_code == 200:
                    if self.debug_enabled:
                        self._debug(f"[DEBUG] lock_object - locked successfully with strategy {attempt_num}")

                    return self._verify_and_return_lock(response, object_url, transport, label=f'strategy {attempt_num}', access_mode=access_mode)

                # 404 - This endpoint doesn't exist, try next strategy
                elif response.status_code == 404:
                    _deneme_kaydet(description, 404)
                    if self.debug_enabled:
                        self._debug(f"[DEBUG] lock_object attempt {attempt_num} - endpoint not found (404), trying next strategy")
                    continue

                # 403 - CSRF token might be expired, refresh and retry this strategy once
                elif self._csrf_reddi_mi(response):
                    if self.debug_enabled:
                        self._debug(f"[DEBUG] lock_object attempt {attempt_num} - CSRF error, refreshing token and retrying")
                    try:
                        # Bug 18a: force-refresh the token (bypasses the disk cache
                        # which can hold a stale-but-in-TTL token). Also update the
                        # `headers` dict that was built before the fetch since it
                        # still carries the old `X-CSRF-Token`.
                        self.fetch_csrf_token(force_refresh=True)
                        headers['X-CSRF-Token'] = self.csrf_token

                        # Retry the same strategy with fresh token
                        if endpoint:
                            retry_params = {'_action': 'LOCK', 'accessMode': access_mode}
                            if transport:
                                retry_params['corrNr'] = transport
                            response = self.session.post(
                                f"{self.url}{endpoint}",
                                headers=headers,
                                data=lock_body,
                                params=retry_params,
                                timeout=self.timeout_short
                            )
                            self._update_cookies(response)
                        else:
                            # Strategy 3: object-specific lock (no body) — rebuild headers
                            # so they pick up the freshly fetched token via _get_headers()
                            headers = self._get_headers()
                            headers['Accept'] = 'application/*,application/vnd.sap.as+xml;charset=UTF-8;dataname=com.sap.adt.lock.result'
                            headers['X-sap-adt-sessiontype'] = 'stateful'
                            retry_params = {'_action': 'LOCK', 'accessMode': access_mode}
                            if transport:
                                retry_params['corrNr'] = transport
                            response = self.session.post(
                                f"{self.url}{object_url}",
                                headers=headers,
                                params=retry_params,
                                timeout=self.timeout_short
                            )
                            self._update_cookies(response)

                        # Check if retry succeeded
                        if response.status_code == 200:
                            if self.debug_enabled:
                                self._debug(f"[DEBUG] lock_object - locked successfully after CSRF refresh with strategy {attempt_num}")

                            return self._verify_and_return_lock(response, object_url, transport, label=f'strategy {attempt_num} after CSRF refresh', access_mode=access_mode)
                        else:
                            _deneme_kaydet(f"{description} (CSRF yenileme sonrası)",
                                           response.status_code, response.text or '')
                            if self.debug_enabled:
                                self._debug(f"[DEBUG] lock_object attempt {attempt_num} - retry after CSRF refresh failed with status {response.status_code}")
                            continue
                    except Exception as retry_ex:
                        _deneme_kaydet(f"{description} (CSRF yenileme sonrası)",
                                       f"exc:{type(retry_ex).__name__}")
                        if self.debug_enabled:
                            self._debug(f"[DEBUG] lock_object attempt {attempt_num} - CSRF refresh retry failed: {str(retry_ex)[:50]}")
                        continue

                # Handle 403 errors - could be lock conflict or stale lock from same user
                elif response.status_code == 403:
                    response_text = response.text if response.text else ''

                    # Try to extract lock owner from the 403 response
                    # SAP returns: <message>User X is already editing object Y</message>
                    # Also check T100KEY-V1 for the user
            
                    lock_owner = None
                    current_user = self.user.upper() if hasattr(self, 'user') and self.user else ''

                    # Try multiple patterns to find the lock owner
                    owner_patterns = [
                        r'<T100KEY-V1>\s*([A-Z0-9_]+)\s*</T100KEY-V1>',
                        r'user\s+([A-Z0-9_]+)\s+is\s+already\s+editing',
                        r'kullanıcı\s+([A-Z0-9_]+)\s+zaten',
                        r'benutzer\s+([A-Z0-9_]+)\s+bearbeitet',
                        r'utilisateur\s+([A-Z0-9_]+)\s+modifie',
                    ]

                    for pattern in owner_patterns:
                        match = re.search(pattern, response_text, re.IGNORECASE)
                        if match:
                            lock_owner = match.group(1).upper()
                            break

                    if self.debug_enabled:
                        self._debug(f"[DEBUG] lock_object attempt {attempt_num} - 403 detected, lock_owner={lock_owner}, current_user={current_user}")

                    # Check if the lock is held by the SAME user (stale lock from previous session)
                    if lock_owner and lock_owner == current_user:
                        if self.debug_enabled:
                            self._debug("[DEBUG] lock_object - Same user has stale lock")

                        # Try to recover from stale lock
                        try:
                            # Try object-specific unlock
                            unlock_headers = self._get_headers()
                            unlock_headers['Accept'] = 'application/xml'
                            unlock_headers['X-sap-adt-sessiontype'] = 'stateful'

                            unlock_resp = self.session.post(
                                f"{self.url}{object_url}",
                                headers=unlock_headers,
                                params={'_action': 'UNLOCK', 'accessMode': access_mode},
                                timeout=self.timeout_short
                            )
                            self._update_cookies(unlock_resp)

                            if self.debug_enabled:
                                self._debug(f"[DEBUG] lock_object - Unlock response: {unlock_resp.status_code}")

                            # Add a small delay to allow SAP to process the unlock
                        
                            time.sleep(0.5)

                            # Try lock again after unlock
                            self.fetch_csrf_token()
                            headers = self._get_headers()
                            headers['Accept'] = 'application/*,application/vnd.sap.as+xml;charset=UTF-8;dataname=com.sap.adt.lock.result'
                            headers['X-sap-adt-sessiontype'] = 'stateful'

                            relock_params = {'_action': 'LOCK', 'accessMode': access_mode}
                            if transport:
                                relock_params['corrNr'] = transport
                            response = self.session.post(
                                f"{self.url}{object_url}",
                                headers=headers,
                                params=relock_params,
                                timeout=self.timeout_short
                            )
                            self._update_cookies(response)

                            if response.status_code == 200:
                                if self.debug_enabled:
                                    self._debug(f"[DEBUG] lock_object - Successfully recovered from stale lock")
                                return self._verify_and_return_lock(response, object_url, transport, label='after stale lock recovery', access_mode=access_mode)

                        except Exception as unlock_ex:
                            if self.debug_enabled:
                                self._debug(f"[DEBUG] lock_object - Unlock/retry failed: {str(unlock_ex)[:50]}")

                        # Unlock failed, but SAP allows same-user edits even with stale enqueue lock
                        # Return NO_LOCK_SUPPORT and let PUT proceed - it should work
                        #
                        # ⚠ BU DAL BİLİNÇLİ BİR KURTARMADIR ve DAVRANIŞI DEĞİŞMEDİ.
                        # Ama dönen sentinel, "uç bu sistemde YOK" ile AYNI dizgeydi →
                        # çağıran ikisini ayırt edemiyordu. Artık sebep ayrıca kaydedilir
                        # (2026-08-10): teşhis "lock endpoint yok" sanılıp yanlış yere
                        # gitmesin diye.
                        _deneme_kaydet(description, 403, response_text)
                        self._last_lock_no_support_reason = 'STALE_SAME_USER'
                        print("      [INFO] Kendi bayat enqueue kilidin var, unlock denemesi tutmadı — "
                              "kilitsiz devam ediliyor (SAP aynı kullanıcının edit'ine izin verir).")
                        print("      [INFO] Bu 'bu sistemde lock ucu YOK' DEMEK DEĞİLDİR; PUT 423 verirse SM12'ye bak.")
                        if self.debug_enabled:
                            self._debug("[DEBUG] lock_object - Stale lock from same user, returning NO_LOCK_SUPPORT (PUT will likely work)")
                        return 'NO_LOCK_SUPPORT'

                    # If DIFFERENT user has the lock, raise exception
                    if lock_owner:
                        raise SAPLockError(
                            f"Object is locked by user '{lock_owner}'.\n\n"
                            f"Options:\n"
                            f"  1. Wait for them to finish editing\n"
                            f"  2. Ask {lock_owner} to close their SAP session\n"
                            f"  3. SM12'de 'EADT_LOCK' kilidini KONTROL ET (silme/birakma karari kullanicidadir, ADR 0005-C)\n\n"
                            f"Object: {self._object_name_from_url(object_url)}",
                            lock_owner=lock_owner,
                            status_code=403,
                            response_text=response_text[:500]
                        )

                    # Other 403 — sebep GÖVDEDEDİR (yetki olmayabilir: TK/103 vakası, Q383②);
                    # bir sonraki stratejiyi dene.
                    _deneme_kaydet(description, 403, response_text)
                    if self.debug_enabled:
                        self._debug(f"[DEBUG] lock_object attempt {attempt_num} - 403 authorization issue, trying next strategy")
                    continue

                # 409 - Transport conflict: object locked under a different transport
                elif response.status_code == 409:
                    response_text = response.text if response.text else ''
                    # Try to extract the conflicting transport number from XML
                    conflict_transport = None
                    import re as _re
                    t_match = _re.search(r'transport\s+([A-Z]{3}\d+K\d+|[A-Z0-9]{8,})', response_text, _re.IGNORECASE)
                    if t_match:
                        conflict_transport = t_match.group(1)
                    if self.debug_enabled:
                        self._debug(f"[DEBUG] lock_object - 409 transport conflict, conflicting transport: {conflict_transport}")
                    msg = (
                        f"Object is locked under transport {conflict_transport or 'unknown'} "
                        f"(target was {transport or 'not specified'}).\n\n"
                        f"This usually means a previous push locked the object under a different transport.\n\n"
                        f"Fix:\n"
                        f"  1. SM12 -> bu objenin enqueue kilidini KONTROL ET (silme karari kullanicidadir, ADR 0005-C)\n"
                        f"  2. Go to SE01/SE09 -> find transport {conflict_transport or conflict_transport} -> move object to {transport or 'your target transport'}\n"
                        f"  3. Retry the push"
                    )
                    # PR #427 F1: gövde [:500] kesilir AMA T100KEY-V3/V4 (çakışan istek + kullanıcı)
                    # gerçek gövdede ~600. karakterden sonradır ⇒ TAM gövdeden ayrıştırılıp taşınır.
                    raise SAPLockError(msg, status_code=409, response_text=response_text[:500],
                                       t100_degiskenleri=t100_degiskenleri_oku(response_text))

                # Other errors - try next strategy
                else:
                    _deneme_kaydet(description, response.status_code, response.text or '')
                    if self.debug_enabled:
                        self._debug(f"[DEBUG] lock_object attempt {attempt_num} - failed with status {response.status_code}")
                    # Try next strategy
                    continue

            except SAPLockError:
                raise
            except Exception as e:
                _deneme_kaydet(description, f"exc:{type(e).__name__}")
                if self.debug_enabled:
                    self._debug(f"[DEBUG] lock_object attempt {attempt_num} - exception: {str(e)[:100]}")
                # Check if this is our custom lock conflict exception
                if 'locked by user' in str(e):
                    raise  # Re-raise lock conflict exceptions
                # Try next strategy
                continue

        # ── TÜM REST kilit stratejileri başarısız — ŞİMDİ SEBEBİ SORUYORUZ ──────────
        #
        # ⛔ 2026-08-10: bu blok BİR YALAN TAŞIYORDU. Hemen yukarıdaki yorum yıllardır
        # *"Only return NO_LOCK_SUPPORT if we got 404 (endpoint not found). If we got
        # other errors, the lock endpoint exists but has issues"* diyordu — ama kod
        # statüleri HİÇ TOPLAMIYORDU ve KOŞULSUZ `'NO_LOCK_SUPPORT'` döndürüyordu.
        # Yani 403-yetki, 500, timeout, bağlantı kopması… hepsi "bu sistemde kilit ucu
        # yok" sentinel'ine dönüşüyor, çağıran KİLİTSİZ yazmaya devam ediyordu.
        # Bu, dokümanın kodu yalanladığı bir SAHTE-YETENEK sınıfıdır (kaldırılmış R9/R10
        # gate'lerinin kardeşi) ve 2026-08-10 turunda lideri yanlış teşhise götürdü.
        #
        # Artık yorumun ZATEN DEKLARE ETTİĞİ kural İCRA EDİLİYOR:
        #   · her deneme 404 → uç GERÇEKTEN yok → NO_LOCK_SUPPORT (davranış AYNEN eski;
        #     bu FP çapasıdır: kilit ucu olmayan sistemlerde push'lar çalışmaya devam eder)
        #   · en az bir non-404 kanıt → uç VAR ama kilit ALINAMADI → sessiz sentinel yerine
        #     SAPLockError (kanıt listesiyle). "Kilitsiz devam" bir karardır, varsayılan değil.
        if self.debug_enabled:
            self._debug("[DEBUG] lock_object - All REST lock strategies failed")

        yalniz_404 = bool(deneme_sonuclari) and all(s == 404 for _, s in deneme_sonuclari)
        ozet = kilit_deneme_ozeti(kilit_sebepleri) or "(hiç deneme kaydedilmedi)"

        if yalniz_404:
            self._last_lock_no_support_reason = 'ENDPOINT_ABSENT_404'
            if self.debug_enabled:
                self._debug("[DEBUG] lock_object - returning NO_LOCK_SUPPORT (all strategies 404: endpoint absent)")
            return 'NO_LOCK_SUPPORT'

        self._last_lock_no_support_reason = 'LOCK_FAILED_NOT_404'
        raise SAPLockError(
            "Kilit ALINAMADI ve sebep 'bu sistemde kilit ucu yok' DEĞİL.\n\n"
            f"Deneme sonuçları: {ozet}\n\n"
            "Tüm denemeler 404 verseydi uç gerçekten yok sayılır ve kilitsiz devam edilirdi.\n"
            "Burada en az bir non-404 yanıt var: uç VAR, kilit verilmedi (yetki/sunucu/ağ).\n"
            "Kilitsiz PUT denemek objeyi yanlış transport'a yazabilir ya da 423 ile döner.\n\n"
            "Yapılacak:\n"
            "  1. SM12 -> objede bekleyen enqueue kilidi var mı bak\n"
            f"  2. {kilit_403_onerisi(kilit_sebepleri)}\n"
            "  3. Yanıt 500 ise: uç geçici arızalı olabilir, tekrar dene; sürerse operatöre bildir\n\n"
            "[ACTION REQUIRED] Otomatik tekrar deneme YAPMA. Durumu kullanıcıya raporla.",
            response_text=ozet[:500]
        )

    def unlock_object(self, object_url, lock_handle):
        """
        Unlock an ABAP object with fallback strategies.

        Updated to match abap-adt-api pattern: POST to object URL with _action=UNLOCK
        and URL-encoded lockHandle parameter.

        Args:
            object_url: URL of the object to unlock
            lock_handle: Lock handle from lock_object()

        Returns:
            True if unlocked successfully or no lock was held.
            False if EVERY unlock strategy failed (Q359) — the lock may still be held.
            Never raises for an unlock failure; callers keep their result and only
            report `lock_released=False` (see `kilit_birakilamadi_uyarisi`).
        """
        # Skip if locks not supported on this system or implicit lock
        if lock_handle in ['NO_LOCK_SUPPORT', 'IMPLICIT_LOCK', None, '']:
            if self.debug_enabled:
                self._debug(f"[DEBUG] unlock_object - skipping unlock for lock_handle: {lock_handle}")
            return True

        # Strategy 1: Try object-specific unlock (abap-adt-api pattern)
        # POST to object URL with _action=UNLOCK and URL-encoded lockHandle
        if self.debug_enabled:
            self._debug(f"[DEBUG] unlock_object - trying object-specific unlock (abap-adt-api pattern)")

        try:
            from urllib.parse import quote

            headers = self._get_headers()
            headers['X-sap-adt-sessiontype'] = 'stateful'

            # URL-encode the lock handle (abap-adt-api pattern)
            response = self.session.post(
                f"{self.url}{object_url}",
                headers=headers,
                params={'_action': 'UNLOCK', 'lockHandle': quote(lock_handle)},
                timeout=self.timeout_short
            )
            self._update_cookies(response)

            if response.status_code in [200, 204]:
                if self.debug_enabled:
                    self._debug(f"[DEBUG] unlock_object - unlocked successfully via object-specific unlock")
                return True
            else:
                if self.debug_enabled:
                    self._debug(f"[DEBUG] unlock_object - object-specific unlock failed: {response.status_code}")
        except Exception as e:
            if self.debug_enabled:
                self._debug(f"[DEBUG] unlock_object - object-specific unlock exception: {str(e)[:100]}")

        # Strategy 2 & 3: Fallback to REST endpoints (legacy)
        unlock_strategies = [
            ('/sap/bc/adt/locks', 'Standard REST lock endpoint'),
            ('/sap/bc/adt/core/objectlock', 'Core object lock endpoint'),
        ]

        for endpoint, description in unlock_strategies:
            if self.debug_enabled:
                self._debug(f"[DEBUG] unlock_object - trying: {description}")

            try:
                headers = self._get_headers()

                response = self.session.delete(
                    f"{self.url}{endpoint}",
                    headers=headers,
                    params={'_action': 'UNLOCK', 'lockHandle': lock_handle},
                    timeout=self.timeout_short
                )
                self._update_cookies(response)

                if response.status_code in [200, 204]:
                    if self.debug_enabled:
                        self._debug(f"[DEBUG] unlock_object - unlocked successfully via {description}")
                    return True
                elif response.status_code == 404:
                    # This endpoint doesn't exist, try next strategy
                    if self.debug_enabled:
                        self._debug(f"[DEBUG] unlock_object - {description} not found (404)")
                    continue
                else:
                    # Try next strategy for other errors
                    if self.debug_enabled:
                        self._debug(f"[DEBUG] unlock_object - {description} failed: {response.status_code}")
                    continue

            except Exception as e:
                if self.debug_enabled:
                    self._debug(f"[DEBUG] unlock_object - {description} exception: {str(e)[:100]}")
                continue

        # ⛔ Q359 (2026-10-12): TÜM stratejiler düştü ⇒ kilit BIRAKILMADI. Eskiden burada
        # `return True` vardı ("kilit zaman aşımıyla düşer, kritik değil"): çağıran "bırakıldı"
        # ile "bırakılamadı"yı AYIRT EDEMİYORDU; sızan kilit sonraki push'ta 409/423 ya da
        # hayalet görev kaydı olarak, alakasız bir hata gibi geri dönüyordu.
        # Sözleşme: istisna YOK (akış kesilmez) — yalnız dönüş `False`. Çağıran push
        # sonucunu BAŞARILI bırakır, `lock_released=False` + uyarı yazar; YENİDEN DENEMEZ.
        # Uyarı SM12'de kilit SİLMEYİ önermez (ADR 0005-C) — yalnız "kontrol et" der.
        # Korpus: tests/fixtures/kilit_birakma_durustlugu
        if self.debug_enabled:
            self._debug("[DEBUG] unlock_object - all strategies failed, lock NOT released")
        return False

    def is_object_locked(self, object_url):
        """
        Check if an object is currently locked.

        ⛔ 2026-08-10 — HTTP 404 ARTIK "kilitli DEĞİL" DEMEK DEĞİLDİR.
        Eskiden 404 dalı `{'locked': False}` döndürüyordu. Ama `/sap/bc/adt/locks`
        ucunun 404'ü **ucun kendisinin yokluğudur** — bu dosyanın KENDİSİ aynı statüyü
        başka yerde tam böyle okur:
            · `lock_object()` 404 → *"endpoint not found, try next strategy"*
            · `lock_object()` sonu → *"Only return NO_LOCK_SUPPORT if we got 404
              (endpoint not found)"*
        Yani AYNI dosyada aynı statünün İKİ KARŞIT yorumu vardı ve kilit-sorgusu tarafı
        bir uç-yokluğunu POZİTİF BİR İDDİAYA (*"obje kilitli değil"*) çeviriyordu.
        Bedeli ölçüldü (2026-08-10 bağlama turu): `adt_lock_check` ısrarla `locked:false`
        dedi, obje gerçekte kilitliydi, lider yanlış teşhise yönlendirildi.

        Üst katman (`adt_lock_check`) ZATEN üç değerlidir: dict → iddia, `None` →
        `locked: null` + `ok:false`. Dolayısıyla çözüm ÜST katmanda değil BURADADIR:
        cevap kurulamadıysa dict UYDURMA, `None` dön.

        Sebep `self._last_lock_check_reason`'a yazılır (teşhis için; akışı etkilemez).

        Returns:
            dict {locked, lock_owner, lock_handle} — YALNIZCA uç GERÇEKTEN cevap verdiyse
                (HTTP 200). `locked: False` burada DÜRÜST bir olumsuzlamadır.
            None — durum ÇÖZÜLEMEDİ (404/500/403/ağ hatası). "Kilitli değil" DEĞİLDİR.
        """
        try:
            headers = self._get_headers()

            response = self.session.get(
                f"{self.url}/sap/bc/adt/locks",
                headers=headers,
                params={'objectRef': object_url},
                timeout=self.timeout_short
            )

            if response.status_code == 200:
                # Check if locked by parsing response
                text = response.text
                if 'LOCK_HANDLE' in text or 'lockHandle' in text:

                    owner_match = re.search(r'LOCK_OWNER>([^<]+)</', text)
                    handle_match = re.search(r'LOCK_HANDLE>([^<]+)</', text)

                    self._last_lock_check_reason = 'http_200_locked'
                    return {
                        'locked': True,
                        'lock_owner': owner_match.group(1) if owner_match else 'unknown',
                        'lock_handle': handle_match.group(1) if handle_match else None
                    }
                # DÜRÜST OLUMSUZLAMA — uç cevap verdi ve kilit YOK. Bu dal KORUNUR:
                # kaldırılırsa araç hiçbir zaman "kilitli değil" diyemez (aşırı sıkılaşma).
                self._last_lock_check_reason = 'http_200_no_lock'
                return {'locked': False, 'lock_owner': None, 'lock_handle': None}
            else:
                # 404 DAHİL: uç yok / sunucu hatası / yetki — hiçbiri "kilitli değil" DEĞİL.
                self._last_lock_check_reason = f'http_{response.status_code}'
                return None
        except Exception as exc:
            self._last_lock_check_reason = f'{type(exc).__name__}: {str(exc)[:160]}'
            return None

    # ── SINIF ALT-INCLUDE'U YAZMA (ccau/ccimp/ccdef/ccmac) ─────────────────────
    #: POST'un yarattığı BOŞ iskeletin ÖLÇÜLEN boyutu 56 bayttır (2026-07-29,
    #: playbook/adt-classes.md §24.8). Eşik bilerek geniş: amaç bayt saymak değil,
    #: "gövde hiç yazılmamış" hâlini yakalamak.
    CLASS_INCLUDE_SKELETON_MAX_BYTES = 400

    @staticmethod
    def _include_karsilastirma_normali(metin) -> str:
        """Readback kıyası için gürültü temizliği (satır-sonu + satır-sonu boşlukları)."""
        if not isinstance(metin, str):
            return ''
        metin = metin.replace('\r\n', '\n').replace('\r', '\n')
        return '\n'.join(satir.rstrip() for satir in metin.split('\n')).strip()

    def _class_include_exists(self, tam_url):
        """Alt-include CANLIDA var mı? True / False / None(çözülemedi).

        ⚠ Burada 404 → False MEŞRUDUR ve `is_object_locked`'un düzeltilen 404 hatasıyla
        AYNI ŞEY DEĞİLDİR. Fark: orada 404 NİHAİ CEVAPTI (*"kilitli değil"* diye
        raporlanıyordu, yanlışlanacak ikinci adım yoktu). Burada 404 yalnızca bir
        YÖNLENDİRME kararıdır ("önce POST at") ve hemen ardından gelen POST yanlışsa
        GÜRÜLTÜLÜ patlar. Yani iddia değil, hipotez — ve bir sonraki adım onu sınar.
        Çözülemeyen durumlar (500/403/ağ) yine None döner: POST mu PUT mu bilinmiyorsa
        körlemesine POST atmak var olan bir include'a 500 yedirir (KUSUR-6).
        """
        try:
            r = self.session.get(tam_url,
                                 headers=self._get_headers('text/plain'),
                                 timeout=self.timeout_short)
        except Exception as exc:
            self._last_class_include_probe = f'exc:{type(exc).__name__}'
            return None
        self._last_class_include_probe = f'http_{r.status_code}'
        if r.status_code == 200:
            return True
        if r.status_code == 404:
            return False
        return None

    def push_class_include(self, class_name, include_kind, source,
                           lock_handle=None, transport=None):
        """Sınıf alt-include'una (ccau/ccimp/ccdef/ccmac) kaynak yaz — POST ≠ PUT.

        ⛔ 2026-08-10 KUSUR-5 + KUSUR-6'nın kapatıldığı yer. Ölçülen davranış
        (playbook/adt-classes.md §24.8, 2026-07-29):

            include YOKSA :  PUT  -> HTTP 500 (yazılacak inactive sürüm yok)
                             POST -> 201, AMA GÖVDEYİ YOK SAYAR
                                     (11.639 bayt gönderildi -> 56 bayt yazıldı)
            include VARSA :  POST -> HTTP 500 ("could not be created")
                             PUT  -> 200 OK

        Yani doğru akış TEK BİR ÇAĞRI DEĞİL, duruma bağlı bir SIRADIR — ve bu sıra
        bugüne kadar hiçbir yerde implement edilmemişti (yalnız playbook'ta anlatılıyordu),
        o yüzden her seferinde elle HTTP atılıyor ve iki uçtan birine çarpılıyordu.

        En pahalı yüzü SESSİZLİĞİDİR: POST'un 201'ine "başarı" denip durulursa include
        56 baytlık iskelet olarak kalır, `adt_unit_run` HTTP 200 + `method_count = 0`
        döner ve bu *"test altyapısı kapalı"* gibi okunur. Bu yüzden readback burada
        OPSİYONEL DEĞİLDİR: yazılan gövde canlıdan geri okunup kıyaslanır.

        Args:
            class_name: Ana sınıf adı (ZCL_*).
            include_kind: 'testclasses'/'ccau'/'implementations'/'ccimp'/...
            source: Include'un TAM kaynağı.
            lock_handle: ANA SINIF üzerinden alınmış kilit (yoksa None).
            transport: corrNr.

        Returns:
            dict {kind, url, created, bytes_sent, bytes_live, verified: True}

        Raises:
            SAPADTError: varlık çözülemedi · POST/PUT reddedildi · readback UYUŞMADI
                (56-baytlık iskelet vakası dahil — sessiz sahte-yeşil burada ölür).
        """
        # ADR 0005-A ad kapısı (B119) — ağ isteğinden ÖNCE; karar tek kaynakta (`_ad_kapisi`).
        _ad_kapisi(class_name, 'class')
        from object_types import (CLASS_INCLUDE_TYPES, get_class_include_url,
                                  normalize_class_include)

        kind = normalize_class_include(include_kind)
        bilgi = CLASS_INCLUDE_TYPES[kind]
        url = get_class_include_url(class_name, kind)
        tam = f"{self.url}{url}"
        gonderilen = source.encode('utf-8')

        if not bilgi.get('olculdu'):
            print(f"      [WARN] '{kind}' segment adı ({bilgi['abap_include']}) bu evde "
                  f"CANLI ÖLÇÜLMEDİ — yalnız 'testclasses' ölçülü. Sonucu doğrula ve "
                  f"object_types.CLASS_INCLUDE_TYPES['{kind}']['olculdu'] alanını güncelle.")

        if not self.csrf_token:
            self.fetch_csrf_token()

        params = {}
        if lock_handle and lock_handle not in ['NO_LOCK_SUPPORT', 'IMPLICIT_LOCK', None, '']:
            params['lockHandle'] = lock_handle
        if transport:
            params['corrNr'] = transport

        # ── 1) VARLIK: POST mu PUT mu? Bilinmeden ikisi de yanlış olabilir ─────
        var = self._class_include_exists(tam)
        if var is None:
            raise SAPADTError(
                f"Alt-include VARLIĞI ÇÖZÜLEMEDİ ({url}); sonda: "
                f"{getattr(self, '_last_class_include_probe', '?')}. "
                f"Var-yok bilinmeden POST atmak var olan include'a 500 yedirir, "
                f"PUT atmak yok olana 500 yedirir — TAHMİN EDİLMEZ."
            )

        sonuc = {'kind': kind, 'url': url, 'created': False,
                 'bytes_sent': len(gonderilen), 'bytes_live': None, 'verified': False}

        # ── 2) YOKSA ÖNCE İSKELET YARAT (POST) ────────────────────────────────
        if not var:
            print(f"      [1/3] Alt-include yok — iskelet yaratılıyor (POST {url})")
            r = self._request_with_csrf_retry(
                'post', tam,
                headers=self._get_headers('text/plain', 'text/plain'),
                data=gonderilen, params=params,
            )
            if r.status_code not in (200, 201):
                raise SAPADTError(
                    f"Alt-include YARATILAMADI (POST {url}): HTTP {r.status_code}",
                    status_code=r.status_code, response_text=(r.text or '')[:500])
            sonuc['created'] = True
            # ⚠ BURADA DURMAK KUSUR-5'TİR. 201 "yaratıldı" der, "yazıldı" DEMEZ.
            print(f"      [1/3] iskelet yaratıldı (HTTP {r.status_code}) — "
                  f"gövde HENÜZ YAZILMADI (POST gövdeyi yok sayar)")
        else:
            print(f"      [1/3] Alt-include zaten var — POST ATLANIYOR "
                  f"(var olana POST HTTP 500 verir)")

        # ── 3) GÖVDEYİ YAZ (PUT) — her iki dalda da KOŞAR ─────────────────────
        print(f"      [2/3] Gövde yazılıyor (PUT {url}, {len(gonderilen)} bayt)")
        r = self._request_with_csrf_retry(
            'put', tam,
            headers=self._get_headers('text/plain', 'text/plain'),
            data=gonderilen, params=params,
        )
        if r.status_code not in (200, 201, 204):
            raise SAPADTError(
                f"Alt-include GÖVDESİ YAZILAMADI (PUT {url}): HTTP {r.status_code}"
                + ("\n[İPUCU] include yeni yaratıldıysa SAP inactive sürümü henüz "
                   "kurmamış olabilir." if sonuc['created'] else ""),
                status_code=r.status_code, response_text=(r.text or '')[:500])

        # ── 4) READBACK — "yazdım" demek yazmış olmak DEĞİLDİR ────────────────
        print(f"      [3/3] Canlıdan geri okunuyor (readback)")
        try:
            rb = self.session.get(tam, headers=self._get_headers('text/plain'),
                                  timeout=self.timeout_short)
            canli = rb.text if rb.status_code == 200 else None
        except Exception as exc:
            canli = None
            print(f"      [WARN] readback okunamadı: {type(exc).__name__}")

        if canli is None:
            raise SAPADTError(
                f"Alt-include yazıldı ama READBACK OKUNAMADI ({url}). Bu 'yazıldı' "
                f"DEĞİLDİR — 56 baytlık POST iskeleti tam burada gizlenir. "
                f"adt_get ile elle doğrula.")

        sonuc['bytes_live'] = len(canli.encode('utf-8'))

        if (self._include_karsilastirma_normali(canli)
                != self._include_karsilastirma_normali(source)):
            # İSKELET TEŞHİSİ: canlı içerik hem KÜÇÜK hem GÖNDERİLENDEN AZ ise
            # "POST iskeleti kaldı" vakasıdır.
            # ⚠ İlk yazımda şart `bytes_sent > EŞİK` idi — yani teşhis, GÖNDERİLENİN
            # büyük olmasına bağlıydı. 249 bayt gönderip 57 bayt (iskelet) alan vaka
            # o şarttan kaçıyor ve genel "gövde farklı" mesajına düşüyordu; oysa küçük
            # bir test include'u da tam olarak bu tuzağa düşer. Fixture V8b yakaladı.
            iskelet = (sonuc['bytes_live'] <= self.CLASS_INCLUDE_SKELETON_MAX_BYTES
                       and sonuc['bytes_live'] < sonuc['bytes_sent'])
            raise SAPADTError(
                f"Alt-include READBACK UYUŞMADI ({url}): gönderilen "
                f"{sonuc['bytes_sent']} bayt, canlıda {sonuc['bytes_live']} bayt."
                + ("\n⛔ BU TAM OLARAK 'POST GÖVDEYİ YOK SAYDI' VAKASIDIR (ölçülen: "
                   "11.639 -> 56 bayt). Include BOŞ kaldı; `adt_unit_run` bu hâlde "
                   "HTTP 200 + method_count=0 döner ve SAHTE-YEŞİL görünür.\n"
                   "Çare: PUT'u tekrarla; sürerse playbook/adt-classes.md §24.8."
                   if iskelet else
                   "\nGövde farklı — başka bir oturum yazmış ya da PUT kısmi uygulanmış "
                   "olabilir. Üzerine yazmadan ÖNCE canlıyı incele."))

        sonuc['verified'] = True
        print(f"      [OK] Alt-include yazıldı ve DOĞRULANDI "
              f"({sonuc['bytes_live']} bayt, readback eşit)")
        return sonuc

    def lock_object_with_retry(self, object_url, access_mode='MODIFY', transport=None, max_retries=3, retry_delay=2, allow_no_transport=False):
        """
        Lock an object with retry logic for transient failures.

        Args:
            object_url: URL of the object to lock
            access_mode: 'MODIFY' or 'READ'
            transport: Transport request number (corrNr). Always pass this to prevent
                       SAP CTS from auto-creating a ghost transport during lock.
            max_retries: Maximum number of retry attempts
            retry_delay: Seconds to wait between retries

        Returns:
            lock_handle if successful

        Raises:
            SAPValidationError: ADR 0005-A ad kapısı (B119) — ilk denemede, yeniden denenmez,
                SAP'ye istek gitmez.
            Exception with details if lock fails after all retries
        """
    

        last_error = None
        for attempt in range(max_retries):
            try:
                return self.lock_object(object_url, access_mode, transport=transport, allow_no_transport=allow_no_transport)
            except SAPValidationError:
                # ADR 0005-A ad kapısı reddi (B119) geçici hata DEĞİL: yeniden deneme / CSRF tazeleme /
                # kilit sorgusu ağ isteği atar ⇒ doğrudan yükselt (PR #466 kapısı Ö2).
                raise
            except Exception as e:
                last_error = e
                error_text = str(e)

                # Check for stale lock (403 or specific error messages)
                if '403' in error_text or 'locked by' in error_text.lower() or 'stale' in error_text.lower():
                    # Check who has the lock
                    lock_info = self.is_object_locked(object_url)
                    if lock_info and lock_info.get('locked'):
                        raise SAPLockError(
                            f"Object is locked by user '{lock_info.get('lock_owner', 'unknown')}'. "
                            f"Please unlock it manually or wait for the lock to expire.",
                            lock_owner=lock_info.get('lock_owner')
                        )

                # Retry for transient errors
                if attempt < max_retries - 1:
                    time.sleep(retry_delay)
                    # Refresh CSRF token before retry
                    self.fetch_csrf_token()

        raise SAPLockError(f"Failed to lock object after {max_retries} attempts: {last_error}")

    def safe_unlock(self, object_url, lock_handle):
        """
        Safely unlock an object, ignoring errors.

        Use this in finally blocks to ensure cleanup.

        Returns:
            True if unlocked successfully, False otherwise
        """
        if not lock_handle:
            return True
        try:
            # Q359: `unlock_object` False dönebilir (tüm stratejiler düştü) — eskiden
            # dönüş okunmadan True veriliyordu.
            if self.unlock_object(object_url, lock_handle) is False:
                print(kilit_birakilamadi_uyarisi(self._object_name_from_url(object_url)))
                return False
            return True
        except Exception:
            return False

    def object_lock(self, object_url, access_mode='MODIFY'):
        """
        Context manager for safe object locking.

        Usage:
            with client.object_lock('/sap/bc/adt/oo/classes/zcl_test') as lock_handle:
                # Do modifications
                client.update_source(...)
            # Object is automatically unlocked

        Returns:
            Context manager that yields the lock_handle
        """
        from contextlib import contextmanager

        @contextmanager
        def lock_context():
            lock_handle = None
            try:
                lock_handle = self.lock_object_with_retry(object_url, access_mode)
                yield lock_handle
            finally:
                self.safe_unlock(object_url, lock_handle)

        return lock_context()

    def syntax_check_via_activation(self, object_name, object_url):
        """Check syntax via the SAP ADT activation endpoint (preaudit mode requested).

        !! NOT READ-ONLY. Real semantics: "activate if clean."

        Measured on this system (2026-07-31): 'preauditRequested=true' is NOT
        honoured. When the object has a pending INACTIVE version that compiles
        cleanly, this call ACTIVATES it -- 'adt_inactive_objects' went 1 -> 0 and
        the '?version=active' source became identical to the pushed source. When
        the pending version has errors, nothing is activated ("Activation was
        cancelled") and the errors are returned. So 'activationExecuted' is NOT
        reliably false here; do not treat this call as side-effect free.

        Note the request carries only the object NAME/URI -- no source is sent.
        SAP activates whatever version is pending server-side, so calling this
        while an activation is being deliberately held back (co-activation order,
        def/impl include pairs) reorders that activation.

        Callers: treat this as a WRITE operation (single-writer / gateway only).

        Returns:
            dict with 'valid' (True / False / None), 'sozdizimi_sebep', 'hukum_sebep',
            'errors' (list), 'warnings' (list).
            'valid' is None when SAP did NOT run the check (Q307): empty/short body,
            generation-only body, flagless body, inactiveObjects list. None is NOT
            "valid" and NOT "syntax errors" -- it means "not measured".
        """
        # ADR 0005-A ad kapısı (B119): bu çağrı temiz inaktif sürümü AKTİVE EDER (yukarıda) ⇒ yazmadır.
        _aktivasyon_kapisi([(object_url, object_name)])
        # Determine object type from URL
        object_type = self._extract_object_type(object_url)
        parent_uri = self._extract_parent_uri(object_url)

        # Build activation request (preauditRequested=true, but the server does NOT honour it as
        # check-only: a clean inactive version IS ACTIVATED). Earlier comment said "syntax check
        # only" -- that was WRONG (measured 2026-07-31, inactive 1->0; B119 gate-4).
        activation_body = f'''<?xml version="1.0" encoding="UTF-8"?>
<adtcore:objectReferences xmlns:adtcore="http://www.sap.com/adt/core">
  <adtcore:objectReference adtcore:uri="{object_url}" adtcore:type="{object_type}" adtcore:name="{object_name}" adtcore:parentUri="{parent_uri}"/>
</adtcore:objectReferences>'''

        headers = self._get_headers(
            'application/xml',
            'application/vnd.sap.adt.objectactivation.result.v1+xml'
        )

        # Preaudit is REQUESTED but not honoured here (measured 2026-07-31):
        # a clean pending version gets ACTIVATED. See docstring.
        response = self._request_with_csrf_retry(
            'post', f"{self.url}/sap/bc/adt/activation",
            headers=headers,
            data=activation_body,
            params={'method': 'activate', 'preauditRequested': 'true'},
        )

        if response.status_code == 403:
            # Object is locked - parse lock owner for actionable error
            lock_user = 'another user'
            try:
                user_match = re.search(r'<entry key="T100KEY-V1">([^<]+)</entry>', response.text)
                if not user_match:
                    user_match = re.search(r"<entry key='T100KEY-V1'>([^<]+)</entry>", response.text)
                if user_match:
                    lock_user = user_match.group(1).strip()
            except Exception:
                pass
            return {
                'valid': False,
                'errors': [{'message': f'Object locked by {lock_user}. SM12 kilidini KONTROL ET (silme karari kullanicidadir) ya da diger oturumlari kapat.'}],
                'warnings': [],
                'locked': True,
                'lock_user': lock_user,
                'activation_executed': False,
                'check_executed': False
            }

        if response.status_code != 200:
            raise SAPADTError(
                f"Syntax check failed: HTTP {response.status_code}",
                status_code=response.status_code,
                response_text=response.text[:500]
            )

        # ⛔ Q307 (2026-09-13): `valid` UC DEGERLIDIR — True · False · None (OLCULEMEDI).
        # Eskiden iki dal kontrol KOSMADAN "gecerli" diyordu: (a) govde bos/<50 karakter ->
        # "Assume valid" (b) mesaj yok + SAP kontrolu atladi -> "already clean / generation
        # only" (yorum; kaniti yoktu). Canli ayni gövde (`checkExecuted=false` +
        # yalniz generation, 0 mesaj) FUGR'da GERCEK BASARISIZLIKTI (Q187).
        # Govde hukmu TEK KAYNAKTAN: `aktivasyon_govde_hukmu` (bayrak/mesaj ayristirmasi burada
        # YENIDEN yazilmaz — Q188). Sozdizimi izdusumu:
        #   False -> SAP'nin kendi E/A mesaji (her kayit `type` tasir)
        #   True  -> mesaj yok VE SAP kontrolu ya da aktivasyonu GERCEKTEN kosturdu
        #   None  -> geri kalan her sey (bos/kisa govde · yalniz generation · bayraksiz ·
        #            ioc:inactiveObjects · tanınmayan govde): sozdizimi HIC olculmedi
        # ⚠ Iki davranis BILEREK korunur: HTTP 403 (kilit) ve >=50 karakterlik AYRISTIRILAMAYAN
        # govde `valid:False` + yerel mesaj doner (`sap_client.push_object` on-kontrolu bunlarda
        # aktivasyonu durdurmaya devam eder; MCP `_gecerlilik` yerel mesaji zaten None okur).
        text = response.text or ''
        if len(text.strip()) < 50:
            return {
                'valid': None,
                'sozdizimi_sebep': 'govde_bos_veya_kisa',
                'hukum_sebep': 'govde_bos',
                'errors': [],
                'warnings': [],
                'activation_executed': False,
                'check_executed': False,
                'generation_executed': False,
            }

        try:
            ET.fromstring(text)
        except ET.ParseError as e:
            return {
                'valid': False,
                'sozdizimi_sebep': 'govde_ayristirilamadi',
                'hukum_sebep': '',
                'activation_executed': False,
                'check_executed': False,
                'generation_executed': False,
                'errors': [{'message': f'Could not parse syntax check response: {e}'}],
                'warnings': [],
            }

        hk = aktivasyon_govde_hukmu(text)
        result = {
            'valid': None,
            'sozdizimi_sebep': '',
            'hukum_sebep': hk['sebep'],
            'activation_executed': hk['activation_executed'],
            'check_executed': hk['check_executed'],
            'generation_executed': hk['generation_executed'],
            'errors': hk['errors'],
            'warnings': hk['warnings'],
        }
        if hk['errors']:
            result['valid'], result['sozdizimi_sebep'] = False, 'sap_hata_mesaji'
        elif hk['check_executed'] or hk['activation_executed']:
            result['valid'], result['sozdizimi_sebep'] = True, 'sap_kontrol_kostu'
        else:
            result['valid'], result['sozdizimi_sebep'] = None, 'kontrol_kosmadi:' + hk['sebep']
        return result

    def clear_enqueue_lock(self, object_url, transport=None):
        """Clear a stale SAP enqueue lock by acquiring and releasing it.

        When the same user holds a leftover enqueue lock from a previous session,
        this performs a lock→unlock cycle to clear it.

        Args:
            object_url: URL of the object whose enqueue lock should be cleared
            transport: Optional transport corrNr. Pass this when known to avoid
                       SAP CTS auto-creating a ghost transport during the lock step.

        Returns:
            True if the cycle succeeded, False otherwise
        """
        if self.debug_enabled:
            self._debug(f"[DEBUG] clear_enqueue_lock - attempting lock→unlock cycle for {object_url}")

        try:
            # allow_no_transport=True: this is a cleanup-only lock→unlock, no write follows,
            # so no CTS entry is triggered even without corrNr.
            lock_handle = self.lock_object(object_url, transport=transport, allow_no_transport=True)
            if lock_handle and lock_handle not in ['NO_LOCK_SUPPORT', 'IMPLICIT_LOCK']:
                # Q359: bu döngü KENDİ aldığı kilidi bırakamazsa temizlik değil yeni sızıntıdır.
                if self.unlock_object(object_url, lock_handle) is False:
                    print(kilit_birakilamadi_uyarisi(self._object_name_from_url(object_url)))
                    return False
                if self.debug_enabled:
                    self._debug("[DEBUG] clear_enqueue_lock - lock→unlock cycle succeeded")
                return True
            elif lock_handle in ['NO_LOCK_SUPPORT', 'IMPLICIT_LOCK']:
                # Lock endpoint doesn't support explicit locks, nothing to clear
                if self.debug_enabled:
                    self._debug(f"[DEBUG] clear_enqueue_lock - no explicit lock to clear ({lock_handle})")
                return True
        except Exception as e:
            if self.debug_enabled:
                self._debug(f"[DEBUG] clear_enqueue_lock - failed: {str(e)[:150]}")
            return False

        return False

    def find_ghost_transports(self, user=None, lookback_seconds=60):
        """Query E070 for empty K-type transports created recently by the current user.

        Called after a SAPLockError on 409 to surface ghost transports the failed
        lock attempt may have created so the user knows which ones to delete in SE10.

        Args:
            user: SAP user to filter by (default: self.user)
            lookback_seconds: How far back in seconds to look (default: 60)

        Returns:
            list of transport numbers (strings). Empty list ONLY for a valid
            datapreview response with no matching rows.

        Raises:
            SAPADTError: the list could NOT be read (non-200, network error,
                body that is not XML, no column metadata, no TRKORR column).
                "Could not read" is never reported as "no ghosts" (Q350; same
                contract as get_object_revisions, Issue #302).
        """
        from datetime import datetime, timedelta

        target_user = (user or self.user).upper()
        now = datetime.now()
        cutoff = now - timedelta(seconds=lookback_seconds)
        date_str = cutoff.strftime('%Y%m%d')
        time_str = cutoff.strftime('%H%M%S')
        today_str = now.strftime('%Y%m%d')

        query = (
            f"SELECT TRKORR, AS4TEXT FROM E070 WHERE MANDT = '{self.client}' "
            f"AND AS4USER = '{target_user}' AND TRSTATUS = 'D' AND TRFUNCTION = 'K' "
            f"AND AS4TEXT = 'Generated Request for Change Recording' "
            f"AND AS4DATE >= '{date_str}' AND AS4DATE <= '{today_str}' "
            f"AND AS4TIME >= '{time_str}'"
        )

        endpoint = '/sap/bc/adt/datapreview/freestyle'
        okunamadi = "Ghost transport list could not be read (E070 query)"
        try:
            if not self.csrf_token:
                self.fetch_csrf_token()

            headers = self._get_headers('application/vnd.sap.adt.datapreview.table.v1+xml')
            headers['Content-Type'] = 'text/plain'

            response = self.session.post(
                f"{self.url}{endpoint}",
                headers=headers,
                params={'rowNumber': 50},
                data=sql_satirlarini_kir(query).encode('utf-8'),   # 255 satır sınırı
                timeout=self.timeout_default
            )
        except SAPADTError:
            raise
        except requests.exceptions.RequestException as e:
            raise SAPADTError(f"{okunamadi}: {type(e).__name__}: {e}", endpoint=endpoint)

        if response.status_code != 200:
            raise SAPADTError(okunamadi, status_code=response.status_code,
                              response_text=(response.text or '')[:500], endpoint=endpoint)

        try:
            root = ET.fromstring(response.text)
        except ET.ParseError as e:
            raise SAPADTError(f"{okunamadi}: response is not XML ({e})",
                              status_code=response.status_code,
                              response_text=(response.text or '')[:500], endpoint=endpoint)
        ns = {'dp': 'http://www.sap.com/adt/dataPreview'}
        columns = root.findall('.//dp:columns', ns)
        if not columns:
            # 0 satırlı yanıtın kolonsuz gelip gelmediği canlıda ÖLÇÜLMEDİ ⇒ açıkça
            # `totalRows` = 0 diyen gövde meşru boştur; kolonsuz VE sayısız gövde
            # "boş sonuç" değil, tanınmayan yanıttır.
            toplam = root.find('.//dp:totalRows', ns)
            if toplam is not None and (toplam.text or '').strip() == '0':
                return []
            raise SAPADTError(f"{okunamadi}: no column metadata in response",
                              status_code=response.status_code,
                              response_text=(response.text or '')[:500], endpoint=endpoint)

        col_map = {}
        for col in columns:
            meta = col.find('dp:metadata', ns)
            if meta is not None:
                name = meta.get('{http://www.sap.com/adt/dataPreview}name', '')
                col_map[name] = col

        trkorr_col = col_map.get('TRKORR')
        if trkorr_col is None:
            raise SAPADTError(f"{okunamadi}: TRKORR column missing in response",
                              status_code=response.status_code,
                              response_text=(response.text or '')[:500], endpoint=endpoint)

        # Değer `<dataSet><data>X</data></dataSet>` ELEMAN METNİNDEDİR — kardeş
        # ayrıştırıcılarla aynı biçim (sap_client `_find_existing_transport`). Eski kod
        # doğrudan-çocuk `data` + `value` özniteliği okuyup dolu yanıtta da [] dönüyordu.
        ghosts = []
        for cell in trkorr_col.findall('.//dp:data', ns):
            val = (cell.text or '').strip()
            if val:
                ghosts.append(val)

        return ghosts

    def _parse_activation_response(self, response, object_name):
        """Parse a chkl: or ioc: activation response and return a result dict.

        Handles three response shapes (Bug 13/15 fix):
          1. Empty body (len < 50)  → immediate success
          2. <ioc:inactiveObjects>  → SAP refused; returns list of refs that must be activated
          3. <chkl:messages>        → normal check result; parse activationExecuted / errors

        Returns dict with keys:
          success (bool), activation_executed (bool), check_executed (bool),
          generation_executed (bool), errors (list), warnings (list),
          response (str), ioc_refs (list of (uri, type, name) tuples),
          ioc_ref_detay (list of dicts incl. parent_uri),
          aktivasyon_hukmu (True|False|None), hukum_sebep (str)

        ⛔ Q187 (2026-09-13): hukum artik `aktivasyon_govde_hukmu`'ndan (modul duzeyi, TEK
        KAYNAK) gelir. Eskiden (1) bos govde -> BASARI, (2) `activationExecuted=false` +
        `generationExecuted=true` -> BASARI idi; (2) canlida FUGR'da sahte-yesil uretti.
        `aktivasyon_hukmu is None` (govde hukum tasimiyor) iken `success` FALSE'tur; karari
        `activate_object` bagimsiz worklist sondasiyla kesinlestirir.
        """
        IOC_NS = _AKT_IOC_NS
        ADT_CORE_NS = _AKT_ADTCORE_NS
        text = response.text or ''
        hk = aktivasyon_govde_hukmu(text)

        result = {
            'success': hk['hukum'] is True,
            'aktivasyon_hukmu': hk['hukum'],
            'hukum_sebep': hk['sebep'],
            'activation_executed': hk['activation_executed'],
            'check_executed': hk['check_executed'],
            'generation_executed': hk['generation_executed'],
            'errors': list(hk['errors']),
            'warnings': list(hk['warnings']),
            'response': response.text,
            'ioc_refs': [],
            'ioc_ref_detay': [],
        }

        # ioc:inactiveObjects — SAP rejected single-object activation,
        # returns list of all sub-objects that must be activated together (Bug 13/15)
        if hk['ioc']:
            try:
                root = ET.fromstring(text)
                for entry in root.iter(f'{{{IOC_NS}}}entry'):
                    ref = entry.find(f'{{{IOC_NS}}}object/{{{IOC_NS}}}ref')
                    if ref is None:
                        ref = entry.find(f'{{{IOC_NS}}}ref')
                    if ref is not None:
                        uri = ref.get(f'{{{ADT_CORE_NS}}}uri') or ref.get('uri', '')
                        atype = ref.get(f'{{{ADT_CORE_NS}}}type') or ref.get('type', '')
                        name = ref.get(f'{{{ADT_CORE_NS}}}name') or ref.get('name', object_name)
                        if atype and '/RQ' not in atype:
                            result['ioc_refs'].append((uri, atype, name))
                            result['ioc_ref_detay'].append({
                                'uri': uri, 'type': atype, 'name': name,
                                'parent_uri': ref.get(f'{{{ADT_CORE_NS}}}parentUri') or ''})
            except ET.ParseError:
                pass
            return result

        if hk['hukum'] is None:
            result['warnings'].append({
                'type': 'W',
                'message': (f"Aktivasyon govdesi hukum TASIMIYOR ({hk['sebep']}): "
                            f"activationExecuted={hk['activation_executed']} "
                            f"generationExecuted={hk['generation_executed']} — bagimsiz worklist "
                            f"sondasi karar verecek."),
                'object': object_name, 'line': '0', 'href': ''})
        elif hk['hukum'] is False and not result['errors']:
            if hk['sebep'] == 'activation_not_executed':
                result['errors'].append({
                    'type': 'W',
                    'message': 'SAP returned activationExecuted=false with no errors and no generation. '
                               'Object may be inactive. Please verify in SE24 or activate manually.',
                    'object': object_name, 'line': '0', 'href': ''})
            else:
                result['errors'].append({
                    'type': 'E',
                    'message': (f"Aktivasyon yaniti KANIT TASIMIYOR ({hk['sebep']}) — "
                                f"'aktive edildi' SAYILMAZ."),
                    'object': object_name, 'line': '0', 'href': ''})

        return result

    def activate_object(self, object_name, object_url, object_type=None):
        """Activate an ABAP object — two-phase flow + TEK KANONIK hukum (Q187/Q188/Q231).

        `object_type` (istege bagli, #413): istek govdesindeki `adtcore:type`. Verilmezse
        URL'den `_extract_object_type` cozer (eski davranis BIREBIR). Kayit defterinde
        (`object_types`) olmayan bir tipi yazan arac kendi tipini buradan gecirir.

        Iki faz `_activate_object_iki_faz`'dadir (pre-audit + toplu). Donen sonucun
        `aktivasyon_hukmu`'u `None` ise (govde hukum tasimiyor — ör. yalniz generation),
        hukum BAGIMSIZ worklist sondasiyla kesinlestirilir:
          · hedefler listede yok -> success True  (`aktivasyon_dogrulama.sonda=checked_active`)
          · hedefler listede     -> success False + `kalan_inaktif` (kismi etki gorunur)
          · sonda kurulamadi     -> success False + `dogrulanamadi=True` (BASARI DEGIL)

        Returns:
            dict with 'success' (bool), 'errors' (list), 'warnings' (list), 'response' (str),
            'aktivasyon_hukmu' (True|False|None), 'aktivasyon_dogrulama' (varsa)

        Raises:
            SAPValidationError: ADR 0005-A ad kapısı (B119) — nesne müşteri ad alanında değil;
                SAP'ye istek gitmez. Toplu fazda SAP'nin döndürdüğü alt nesnelerden biri müşteri
                ad alanında değilse toplu faz da durur (`_activate_object_iki_faz`).
        """
        # ADR 0005-A ad kapısı (B119): aktivasyon yazmadır — istek GİTMEDEN, ad + URL tek kaynaktan.
        _aktivasyon_kapisi([(object_url, object_name)])
        sonuc = self._activate_object_iki_faz(object_name, object_url, object_type=object_type)
        return self._aktivasyon_hukmunu_kesinlestir(sonuc, object_name, object_url)

    def _aktivasyon_hukmunu_kesinlestir(self, p, object_name, object_url):
        """`aktivasyon_hukmu is None` sonucunu bagimsiz worklist sondasiyla kesinlestir."""
        if not isinstance(p, dict):
            return p
        hedefler = p.pop('_hedefler', None)
        if p.get('aktivasyon_hukmu', 'yok') is not None:
            return p
        if not hedefler:
            try:
                tip = self._extract_object_type(object_url)
            except Exception:  # noqa: BLE001
                tip = ''
            hedefler = [{'uri': object_url, 'name': object_name,
                         'type': '' if tip in (None, 'UNKNOWN') else tip}]
        ok, sonda, kalan = aktivasyon_worklist_sondasi(self, hedefler)
        p['aktivasyon_dogrulama'] = {'kaynak': 'worklist', 'sonda': sonda, 'kalan_inaktif': kalan}
        p.setdefault('errors', [])
        if ok is True:
            p['success'], p['aktivasyon_hukmu'] = True, True
        elif ok is False:
            p['success'], p['aktivasyon_hukmu'] = False, False
            p['errors'].append({
                'type': 'E',
                'message': ("Aktivasyon GERCEKLESMEDI: govde hukum tasimiyordu (%s) ve bagimsiz "
                            "worklist sondasi hedefleri HALA inaktif gordu: %s"
                            % (p.get('hukum_sebep'),
                               ', '.join('%s (%s)' % (k['name'], k['type']) for k in kalan))),
                'object': object_name, 'line': '0', 'href': ''})
        else:
            p['success'] = False
            p['dogrulanamadi'] = True
            p['errors'].append({
                'type': 'E',
                'message': ("Aktivasyon DOGRULANAMADI: govde hukum tasimiyordu (%s) ve worklist "
                            "sondasi kurulamadi (%s) — 'aktive edildi' SAYILMAZ. "
                            "`adt_inactive_objects` ile elle olc." % (p.get('hukum_sebep'), sonda)),
                'object': object_name, 'line': '0', 'href': ''})
        return p

    _FUGR_GRUP_RE = re.compile(r'^(?:https?://[^/]+)?(/sap/bc/adt/functions/groups/[^/?#]+)', re.I)

    def _fugr_grup_uri(self, object_url, refs):
        """Aktivasyon bir fonksiyon grubuna (ya da onun FM'ine) mi ait? -> grup URI'si | None."""
        for u in [object_url] + [r[0] for r in (refs or [])]:
            m = self._FUGR_GRUP_RE.match(u or '')
            if m:
                return m.group(1)
        return None

    def _fugr_faz2_referanslari(self, grup_uri, object_url, object_type, object_name, p1):
        """Q231-a: FUGR toplu aktivasyonunun objectReference listesi — OLCULEN CALISAN istek.

        CANLI (2026-09-13, iki grup): 1. faz `ioc:inactiveObjects` yanitinda FUGR/FF YOKTU
        (yalniz FUGR/F iki kez: grup URI'si + parentUri'li `.../source/main`); FF'siz toplu
        govde `activationExecuted=false`+`generationExecuted=true` dondu ve worklist'te
        F + FF KALDI. Calisan istek: `preauditRequested=true`, govdede FUGR/F (grup URI'si) +
        parentUri'li FUGR/FF -> HTTP 200 `activationExecuted=true`, worklist temiz.
        FF'ler SAP 1. fazda vermedigi icin aktive-bekleyen worklist'inden TURETILIR.
        Doner (referanslar, bilgi).
        """
        gn = _akt_uri_norm(grup_uri)
        f_ad, digerleri = None, []
        for d in (p1.get('ioc_ref_detay') or []):
            tip = (d.get('type') or '').upper()
            if tip == 'FUGR/F' and _akt_uri_norm(d.get('uri')) == gn:
                f_ad = f_ad or d.get('name')
                continue
            if tip == 'FUGR/FF':
                continue                               # worklist'ten parentUri'li gelir
            digerleri.append({'uri': d.get('uri', ''), 'type': d.get('type', ''),
                              'name': d.get('name', ''), 'parent_uri': d.get('parent_uri', '')})
        if f_ad is None and (object_type or '').upper() == 'FUGR/F' and _akt_uri_norm(object_url) == gn:
            f_ad = object_name
        bilgi = {'grup_uri': grup_uri, 'ff_kaynak': 'worklist', 'ff': []}
        ff = []
        try:
            r = self.session.get(self.url + AKTIVASYON_WORKLIST_UC,
                                 headers={'Accept': 'application/*'}, verify=False, timeout=45)
            if getattr(r, 'status_code', None) != 200:
                raise ValueError('http_%s' % getattr(r, 'status_code', '?'))
            for g in aktivasyon_worklist_ayristir(r.text):
                gt = g['type'].upper()
                altinda = (_akt_uri_norm(g['parent_uri']) == gn
                           or _akt_uri_norm(g['uri']).startswith(gn + '/'))
                if gt == 'FUGR/FF' and altinda:
                    ff.append({'uri': g['uri'], 'type': g['type'], 'name': g['name'],
                               'parent_uri': g['parent_uri'] or grup_uri})
                elif gt == 'FUGR/F' and _akt_uri_norm(g['uri']) == gn and f_ad is None:
                    f_ad = g['name']
        except Exception as exc:  # noqa: BLE001 — FF turetilemedi: eski ref'lerle devam, IZLI
            bilgi['ff_kaynak'] = 'unavailable:%s' % type(exc).__name__
        bilgi['ff'] = [a['name'] for a in ff]
        refs = []
        if f_ad:
            refs.append({'uri': grup_uri, 'type': 'FUGR/F', 'name': f_ad})
        refs.extend(ff)
        refs.extend(digerleri)
        if not refs:
            refs = [{'uri': object_url, 'type': object_type, 'name': object_name}]
        return refs, bilgi

    def _activate_object_iki_faz(self, object_name, object_url, object_type=None):
        """Activate an ABAP object using two-phase pre-audit + batch activation.

        Phase 1 (pre-audit): POST with preauditRequested=true on the seed object.
          - If SAP returns ioc:inactiveObjects → collect all sub-object refs (Bug 15 fix)
          - If SAP returns chkl:messages with errors → fail fast (syntax errors in source)
          - If SAP returns empty or success → object is already active, nothing to do

        Phase 2 (batch activate): POST all collected refs with no preaudit flag.
          - Empty response body → activation succeeded
          - chkl:messages with type="E" → syntax/semantic errors in sub-objects
          - ioc:inactiveObjects → still more deps (report remaining list to user)

        This replaces the old single-shot activation that only sent the CLAS/OC root ref
        and failed silently when the class had inactive method includes (CLAS/OM/*) or
        setup objects (CLAS/OSU). (Bug 13 + Bug 15 fix)

        Returns:
            dict with 'success' (bool), 'errors' (list), 'warnings' (list), 'response' (str)
        """
        object_type = object_type or self._extract_object_type(object_url)
        parent_uri = self._extract_parent_uri(object_url)

        ADT_CORE_NS = 'http://www.sap.com/adt/core'

        headers = self._get_headers(
            'application/xml',
            'application/vnd.sap.adt.objectactivation.result.v1+xml'
        )

        seed_body = (
            f'<?xml version="1.0" encoding="UTF-8"?>'
            f'<adtcore:objectReferences xmlns:adtcore="{ADT_CORE_NS}">'
            f'<adtcore:objectReference adtcore:uri="{object_url}" adtcore:type="{object_type}"'
            f' adtcore:name="{object_name}" adtcore:parentUri="{parent_uri}"/>'
            f'</adtcore:objectReferences>'
        )

        # ── Phase 1: pre-audit ──────────────────────────────────────────────────
        if self.debug_enabled:
            self._debug(f"[DEBUG] activate_object phase 1 (pre-audit): {object_name} ({object_type})")

        r1 = self._request_with_csrf_retry(
            'post', f"{self.url}/sap/bc/adt/activation",
            headers=headers,
            data=seed_body,
            params={'method': 'activate', 'preauditRequested': 'true'},
        )

        if r1.status_code == 403:
            return self._handle_activation_403(r1, object_name, object_url, seed_body, headers)

        if r1.status_code != 200:
            return {
                'success': False, 'activation_executed': False, 'check_executed': False,
                'generation_executed': False,
                'errors': [{'message': f'HTTP {r1.status_code} - Activation pre-audit failed',
                            'type': 'E', 'object': object_name, 'line': '0', 'href': ''}],
                'warnings': [], 'response': r1.text[:500]
            }

        p1 = self._parse_activation_response(r1, object_name)

        if self.debug_enabled:
            self._debug(f"[DEBUG] activate_object phase 1 result: success={p1['success']}, "
                        f"ioc_refs={len(p1['ioc_refs'])}, errors={len(p1['errors'])}")

        # Phase 1 returned hard errors (syntax errors) — no point proceeding
        if p1['errors'] and any(e.get('type') == 'E' for e in p1['errors']):
            return p1

        # Phase 1 succeeded outright (activationExecuted=true with no ioc_refs). Q187: bos govde
        # artik E ile yukarida durur; yalniz-generation (hukum None) BURADAN donmez, toplu faza gecer.
        if p1['success'] and not p1['ioc_refs']:
            return p1

        # ── Phase 2: batch activate ─────────────────────────────────────────────
        # Collect refs: start from ioc_refs if SAP returned them, else use seed ref
        if p1['ioc_refs']:
            refs = p1['ioc_refs']
            if self.debug_enabled:
                self._debug(f"[DEBUG] activate_object phase 2: activating {len(refs)} refs from ioc:inactiveObjects")
        else:
            refs = [(object_url, object_type, object_name)]

        # Q231-a (2026-09-13): FUGR icin OLCULEN calisan istek kurulur (F + parentUri'li FF,
        # preauditRequested=true). FUGR DISI tiplerin govdesi BIREBIR eskisi gibidir
        # (parentUri eklenmez — olculmemis bir degisiklik yapilmaz).
        faz2_params = {'method': 'activate'}
        fugr_bilgi = None
        grup_uri = self._fugr_grup_uri(object_url, refs)
        if grup_uri:
            ref_attrs, fugr_bilgi = self._fugr_faz2_referanslari(
                grup_uri, object_url, object_type, object_name, p1)
            faz2_params['preauditRequested'] = 'true'
        else:
            ref_attrs = [{'uri': u, 'type': t, 'name': n} for u, t, n in refs]
        hedefler = [{'uri': object_url, 'name': object_name,
                     'type': '' if object_type in (None, 'UNKNOWN') else object_type}] + \
                   [{'uri': a['uri'], 'type': a['type'], 'name': a['name']} for a in ref_attrs]

        batch = ''.join(
            '<adtcore:objectReference adtcore:uri="%s" adtcore:type="%s" adtcore:name="%s"%s/>'
            % (a['uri'], a['type'], a['name'],
               (' adtcore:parentUri="%s"' % a['parent_uri']) if a.get('parent_uri') else '')
            for a in ref_attrs
        )
        batch_body = (
            f'<?xml version="1.0" encoding="UTF-8"?>'
            f'<adtcore:objectReferences xmlns:adtcore="{ADT_CORE_NS}">'
            f'{batch}'
            f'</adtcore:objectReferences>'
        )
        # ADR 0005-A ad kapısı (B119), TOPLU faz: referanslar SAP'nin inaktif listesinden gelir ⇒
        # her URI denetlenir (`name` alt nesne adı olabilir ⇒ ad_da=False); tek RED ⇒ toplu faz
        # GİTMEZ (parti kuralı). Faz 1 yalnız müşteri tohumuyla koştu (activate_object kapısı).
        _aktivasyon_kapisi([(a['uri'], a['name']) for a in ref_attrs], ad_da=False)

        r2 = self._request_with_csrf_retry(
            'post', f"{self.url}/sap/bc/adt/activation",
            headers=headers,
            data=batch_body,
            params=faz2_params,
        )

        if r2.status_code == 403:
            return self._handle_activation_403(r2, object_name, object_url, batch_body, headers)

        if r2.status_code != 200:
            return {
                'success': False, 'activation_executed': False, 'check_executed': False,
                'generation_executed': False,
                'errors': [{'message': f'HTTP {r2.status_code} - Batch activation failed',
                            'type': 'E', 'object': object_name, 'line': '0', 'href': ''}],
                'warnings': [], 'response': r2.text[:500]
            }

        p2 = self._parse_activation_response(r2, object_name)
        p2['_hedefler'] = hedefler
        if fugr_bilgi is not None:
            p2['fugr_faz2'] = fugr_bilgi

        if self.debug_enabled:
            self._debug(f"[DEBUG] activate_object phase 2 result: success={p2['success']}, "
                        f"ioc_refs={len(p2['ioc_refs'])}, errors={len(p2['errors'])}")

        # If phase 2 still returned ioc:inactiveObjects, activation is incomplete
        # ⚠ FUGR İSTİSNASI (2026-10-12, canlı ölçüm: bir fonksiyon grubu): 2. faz yine
        # `ioc:inactiveObjects` (yalnız FUGR/F, grup adı iki kez) döndü; oysa obje `version=active`
        # ve aktive-bekleyen worklist BOŞTU ⇒ bu gövde FUGR'da hüküm TAŞIMIYOR. Hüküm Q187
        # tasarımındaki gibi BAĞIMSIZ worklist sondasına bırakılır (sonda kurulamazsa
        # DOĞRULANAMADI — başarı DEĞİL). FUGR dışı tipler BİREBİR eskisi gibi (ölçülmedi).
        if p2['ioc_refs'] and fugr_bilgi is not None:
            remaining = [n for _, _, n in p2['ioc_refs']]
            p2['success'] = False
            p2['aktivasyon_hukmu'] = None
            p2['hukum_sebep'] = 'fugr_faz2_ioc_yeniden: ' + ', '.join(remaining)
            p2['warnings'].append({
                'type': 'W',
                'message': ('FUGR toplu aktivasyonu yine ioc:inactiveObjects dondu (%s) — govde '
                            'hukum tasimiyor, karar bagimsiz worklist sondasinda' % ', '.join(remaining)),
                'object': object_name, 'line': '0', 'href': ''})
            return p2
        if p2['ioc_refs']:
            remaining = [n for _, _, n in p2['ioc_refs']]
            p2['success'] = False
            p2['errors'].append({
                'type': 'E',
                'message': (f'Activation incomplete — SAP still reports inactive sub-objects after batch activate: '
                            f'{", ".join(remaining)}. Activate manually in SE24 or Eclipse ADT.'),
                'object': object_name, 'line': '0', 'href': ''
            })

        return p2

    def _handle_activation_403(self, response, object_name, object_url, activation_body, headers):
        """Handle 403 during activation (stale enqueue lock). Clears lock and retries once."""
        error_msg = f'HTTP 403 - Activation failed'
        try:
            text = response.text or ''
            if 'zaten' in text or 'already editing' in text or 'T100KEY-V1' in text:
                user_match = re.search(r'<entry key="T100KEY-V1">([^<]+)</entry>', text)
                if not user_match:
                    user_match = re.search(r"<entry key='T100KEY-V1'>([^<]+)</entry>", text)
                lock_user = user_match.group(1).strip() if user_match else 'another user'
                current_user = self.user.upper() if hasattr(self, 'user') and self.user else ''
                if lock_user.upper() == current_user:
                    if self.debug_enabled:
                        self._debug(f"[DEBUG] _handle_activation_403 - same user ({lock_user}) has lock, clearing")
                    if self.clear_enqueue_lock(object_url):
                        self.fetch_csrf_token()
                        retry = self.session.post(
                            f"{self.url}/sap/bc/adt/activation",
                            headers=headers,
                            data=activation_body,
                            params={'method': 'activate'},
                            timeout=self.timeout_default
                        )
                        self._update_cookies(retry)
                        if retry.status_code == 200:
                            return self._parse_activation_response(retry, object_name)
                        error_msg = (f'Object locked by {lock_user} (same user). '
                                     f'Enqueue lock cleared but activation still failed (HTTP {retry.status_code}).')
                    else:
                        error_msg = (f'Object locked by {lock_user} (same user). '
                                     f'Failed to clear enqueue lock. SM12\'de "EADT_LOCK" kilidini KONTROL ET (silme karari kullanicidadir).')
                else:
                    error_msg = (f'Object locked by {lock_user}. '
                                 f'Please close other SAP sessions; SM12\'de "EADT_LOCK" kilidini KONTROL ET (silme karari kullanicidadir).')
        except Exception:
            pass
        return {
            'success': False, 'activation_executed': False, 'check_executed': False,
            'generation_executed': False,
            'errors': [{'message': error_msg, 'type': 'E', 'object': object_name, 'line': '0', 'href': ''}],
            'warnings': [], 'response': response.text[:500]
        }

    # Uc-noktanin OLCULEN sinirlari (2026-07-28, canli probe):
    #   * maxResults ust siniri = 550 (1000 istensе 550 doner) -> MAX_SEARCH_RESULTS
    #   * siralama ALFABETIK -> gec-alfabetik adlar (ZSD001_T_* gibi) kirpilan sayfaya DUSER
    #   * `objectType` parametresi NATIVE DESTEKLENIYOR (objectType=TABL/DT -> yalniz TABL)
    # Bu ucu VERMEDEN tip filtresini istemci tarafinda uygulamak = kirpilmis sayfayi suzmek
    # = SESSIZ 0 (bkz. sap_client.search_objects basligi).
    MAX_SEARCH_RESULTS = 550

    def search_objects(self, query, max_results=100, obj_type=None):
        """Search for ABAP objects.

        Args:
            query: ad/wildcard (ör. 'ZSD001*')
            max_results: ust sinir; uc-nokta 550'de doyar (MAX_SEARCH_RESULTS)
            obj_type: ADT tipi ('TABL', 'TABL/DT', 'CLAS', ...). VERILDIGINDE
                      SUNUCU tarafinda filtrelenir — istemci tarafinda degil.
                      Bu, alfabetik kirpma yuzunden olusan sessiz-0'i onler.
        """
        headers = self._get_headers('application/xml')

        params = {
            'operation': 'quickSearch',
            'query': query,
            'maxResults': max_results
        }
        if obj_type:
            # Sunucu tarafi filtre: kirpma FILTREDEN SONRA uygulanir -> dogru sonuc.
            params['objectType'] = obj_type

        response = self.session.get(
            f"{self.url}/sap/bc/adt/repository/informationsystem/search",
            headers=headers,
            params=params,
            timeout=self.timeout_short
        )

        if response.status_code == 200:
            return response.text
        else:
            raise SAPADTError(
                f"Search failed",
                status_code=response.status_code,
                response_text=response.text[:500]
            )

    def get_package_contents(self, package_name):
        """Get package contents"""
        headers = self._get_headers('application/vnd.sap.as+xml', 'application/vnd.sap.adt.core.v1+xml')

        response = self._request_with_csrf_retry(
            'post', f"{self.url}/sap/bc/adt/repository/nodestructure",
            headers=headers,
            params={
                'parent_type': 'DEVC/K',
                'parent_name': package_name,
                'withShortDescriptions': 'true'
            },
            data='',
            timeout=self.timeout_short,
        )

        if response.status_code == 200:
            return response.text
        else:
            raise SAPADTError(
                f"Failed to get package contents",
                status_code=response.status_code,
                response_text=response.text[:500]
            )

    def register_object_in_transport(self, object_name, transport, object_type='class'):
        """Pre-register object as an R3TR catch-all entry in the target transport.

        Without an R3TR CLAS/INTF/PROG entry, SAP CTS records each touched
        class-pool include (CLSD, CPUB, CPRI, CPRO, CCDEF, CCIMP, CM0xx) as a
        separate LIMU entry. When SAP activation touches an include NOT already
        owned by any transport, CTS auto-creates a new K+S pair ("Generated
        Request for Change Recording") — one ghost transport per touched
        include. A single push that adds a new method declaration can spawn
        2–3 ghost transports this way.

        This call ASKS SAP to add an R3TR <type> <name> catch-all entry so CTS
        attributes every subsequent include change to the caller's transport.
        HTTP 200 = the request was ACCEPTED; whether the E071 entry was created is
        NOT measured here (DEV_CORE #453②). The earlier text "Idempotent — SAP
        accepts a duplicate add as a no-op" was an unmeasured claim and is
        withdrawn: in a consumer project a 2xx answer left no E071 entry at all.

        Tries multiple REST endpoint patterns because SAP ADT doesn't document
        this operation consistently across NetWeaver / S/4HANA versions. Returns
        status dict; never raises — the push should proceed even if
        registration fails, with a clear WARN + SE09 fallback instruction.

        Args:
            object_name: ABAP object name (e.g., 'ZSD000_CL_MM_TOOLS')
            transport: K-type workbench transport (e.g., 'NPLK900004')
            object_type: Normalized object type ('class'/'clas'/'interface'/
                         'intf'/'program'/'prog'/'functiongroup'/'fugr')

        Returns:
            dict with keys:
                registered (bool): True = SAP POST'u 2xx ile KABUL etti. E071 OKUNMAZ ⇒
                    kaydin olustugunu KANITLAMAZ (DEV_CORE #453②: bir tuketici projede 2xx'e
                    ragmen E071'de kayit yoktu). Cagiran bunu "kayitli" diye basmaz.
                method (str|None): REST path that succeeded
                status_code (int): HTTP status from the last attempt
                error (str): Error text on failure
        """
        type_map = {
            'class': 'CLAS', 'clas': 'CLAS',
            'interface': 'INTF', 'intf': 'INTF',
            'program': 'PROG', 'prog': 'PROG', 'report': 'PROG',
            'functiongroup': 'FUGR', 'fugr': 'FUGR',
        }
        otype = type_map.get((object_type or '').lower())
        if not otype:
            return {'registered': False, 'method': None, 'status_code': 0,
                    'error': f'Unsupported object type for R3TR registration: {object_type}'}
        if not transport:
            return {'registered': False, 'method': None, 'status_code': 0,
                    'error': 'transport is required'}

        name_upper = object_name.upper()
        trkorr = transport.upper()

        if not self.csrf_token:
            self.fetch_csrf_token()

        # SAP CTS standard namespace payload
        xml_body = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<tm:root xmlns:tm="http://www.sap.com/cts/adt/tm" '
            'xmlns:adtcore="http://www.sap.com/adt/core">\n'
            f'  <tm:request tm:number="{trkorr}">\n'
            f'    <tm:object tm:pgmid="R3TR" tm:type="{otype}" tm:name="{name_upper}"/>\n'
            '  </tm:request>\n'
            '</tm:root>'
        )

        # Verified endpoint (live-tested on INDEX S/4HANA 2026-04-15):
        #   POST /sap/bc/adt/cts/transportrequests/<TRKORR>
        #   Content-Type: application/xml
        #   Body: <tm:root><tm:request tm:number><tm:object tm:pgmid tm:type tm:name/>
        # 200 = istek kabul edildi; E071 kaydi OLCULMEDI (#453②). Eski "200 on success.
        # Creates an R3TR CLAS entry" metni yanlisti: 2xx'e ragmen kayit olusmayan vaka olculdu.
        target_url = f'{self.url}/sap/bc/adt/cts/transportrequests/{trkorr}'

        # Context-scoped CSRF prefetch (critical).
        # Tokens fetched from /sap/bc/adt/discovery are scoped to that context;
        # SAP rejects them on /cts/* with a misleading "CSRF token validation
        # failed" 403. Fetching a fresh token from the target URL binds it to
        # the CTS context.
        try:
            fetch_headers = self._get_headers(accept_type='*/*')
            fetch_headers['X-CSRF-Token'] = 'Fetch'
            fetch_resp = self.session.get(
                target_url, headers=fetch_headers, timeout=self.timeout_short
            )
            ctx_token = fetch_resp.headers.get('X-CSRF-Token')
            if ctx_token and ctx_token.lower() not in ('required', 'fetch'):
                self.csrf_token = ctx_token  # re-use for subsequent CTS calls
        except Exception as e:
            if self.debug_enabled:
                self._debug(f'[DEBUG] register_object_in_transport - CSRF prefetch failed: {str(e)[:150]}')

        try:
            headers = self._get_headers(accept_type='*/*', content_type='application/xml')
            if self.debug_enabled:
                self._debug(f'[DEBUG] register_object_in_transport - POST {target_url}')
            response = self.session.post(
                target_url, data=xml_body, headers=headers, timeout=self.timeout_short
            )
            if response.status_code in (200, 201, 204):
                if self.debug_enabled:
                    self._debug('[DEBUG] register_object_in_transport - success')
                return {'registered': True, 'method': 'transportrequests',
                        'status_code': response.status_code, 'error': ''}
            return {'registered': False, 'method': None,
                    'status_code': response.status_code,
                    'error': f'HTTP {response.status_code}: {(response.text or "")[:200]}'}
        except Exception as e:
            return {'registered': False, 'method': None, 'status_code': 0,
                    'error': f'{type(e).__name__}: {str(e)[:200]}'}

    def get_transport_info(self, object_url, dev_class=None, operation=None):
        """Get transport information for an object"""
        headers = self._get_headers()

        params = {}
        if dev_class:
            params['DEVCLASS'] = dev_class
        if operation:
            params['OPERATION'] = operation

        # Build request URL
        request_url = f"{self.url}{object_url}"
        if not request_url.endswith('/source/main'):
            request_url = request_url.rstrip('/') + '/source/main'

        response = self.session.get(
            request_url,
            headers=headers,
            params=params,
            timeout=self.timeout_short
        )

        # Transport info might be in headers
        transport = response.headers.get('X-sap-adt-transport')
        return transport or "No transport info available"

    def _extract_object_type(self, object_url):
        """Extract ADT object type from URL using centralized registry."""
        from object_types import get_adt_type_from_url
        return get_adt_type_from_url(object_url)

    def _extract_parent_uri(self, object_url):
        """Extract parent URI from object URL"""
        if '/source/main' in object_url:
            return object_url.replace('/source/main', '')
        return object_url.rsplit('/', 1)[0] if '/' in object_url else ''

    def create_object(self, obj_type, name, package_name, description, package_path, responsible=None, transport=None, max_retries=10):
        """Create a new ABAP object (class, interface, or program)

        Note: Automatically retries with different namespaces/media types based on error responses.
        Different SAP versions may require different combinations.
        """
        # ADR 0005-A ad kapısı (B119) — ağ isteğinden ÖNCE; karar tek kaynakta (`_ad_kapisi`). PROG/I = include (L-grup istisnası).
        _ad_kapisi(name, 'include' if str(obj_type or '').upper().startswith('PROG/I') else None)


        # adtcore:responsible + description öznitelik değeridir → `attr_escape` (Issue #339).
        # Çözülemeyen sorumlu ağ çağrısından ÖNCE durdurulur: eskiden `None` f-string'e
        # `"None"` diye yazılıyordu (sessiz yer tutucu).
        from utils.xml_kacis import attr_escape, sorumlu_coz  # lazy: object_types deseni
        sorumlu = sorumlu_coz(responsible, self)
        if sorumlu is None:
            raise SAPValidationError(
                'adtcore:responsible cozulemedi: responsible verilmedi ve baglanti '
                'kullanicisi (ADT_SAP_USER) bos', field='responsible')
        responsible_xml = attr_escape(sorumlu)
        description_xml = attr_escape(description or '')

        # Ensure we have CSRF token
        if not self.csrf_token:
            self.fetch_csrf_token()

        name_upper = name.upper()
        package_upper = package_name.upper()

        # Define creation attempts with different namespace/media type combinations
        # Format: (object_type_key, namespace, media_type, xml_element_name, object_path)
        attempts = []

        if obj_type == 'PROG/P':
            # Program creation attempts - namespace and media types may vary by SAP version
            attempts = [
                ('programs', 'http://www.sap.com/adt/programs/programs',
                 'application/vnd.sap.adt.programs.programs.v2+xml', 'programs', 'programs/programs'),
                ('programs_alt', 'http://www.sap.com/adt/programs',
                 'application/vnd.sap.adt.programs.programs', 'programs', 'programs/programs'),
                ('programs_v2', 'http://www.sap.com/adt/programs',
                 'application/vnd.sap.adt.program.v2+xml', 'programs', 'programs/programs'),
            ]
        elif obj_type == 'PROG/I':
            # Include creation attempts
            attempts = [
                ('includes', 'http://www.sap.com/adt/programs/includes',
                 'application/vnd.sap.adt.programs.includes.v2+xml', 'include', 'programs/includes'),
                ('includes_alt', 'http://www.sap.com/adt/programs/includes',
                 'application/vnd.sap.adt.programs.includes+xml', 'include', 'programs/includes'),
                ('includes_v3', 'http://www.sap.com/adt/programs/includes',
                 'application/vnd.sap.adt.programs.includes.v3+xml', 'include', 'programs/includes'),
            ]
        elif obj_type == 'CLAS/OC':
            attempts = [
                ('class', 'http://www.sap.com/adt/oo/classes',
                 'application/vnd.sap.adt.oo.classes.v4+xml', 'class', 'oo/classes'),
            ]
        elif obj_type == 'INTF/OI':
            attempts = [
                ('interface', 'http://www.sap.com/adt/oo/interfaces',
                 'application/vnd.sap.adt.oo.interfaces.v4+xml', 'interface', 'oo/interfaces'),
            ]
        else:
            raise ValueError(f"Unsupported object type: {obj_type}")

        # Track tried combinations to avoid infinite loops
        tried_combinations = set()
        retry_queue = list(attempts)
        attempt_num = 0

        while retry_queue and attempt_num < max_retries:
            attempt_key, namespace, media_type, xml_element, object_path = retry_queue.pop(0)
            attempt_key_with_media = f"{attempt_key}|{media_type}"

            if attempt_key_with_media in tried_combinations:
                continue
            tried_combinations.add(attempt_key_with_media)
            attempt_num += 1

            # Build XML body
            if obj_type == 'PROG/P':
                creation_body = f'''<?xml version="1.0" encoding="UTF-8"?>
<{xml_element}:abapProgram xmlns:{xml_element}="{namespace}"
                      xmlns:adtcore="http://www.sap.com/adt/core"
                      adtcore:description="{description_xml}"
                      adtcore:name="{name_upper}"
                      adtcore:responsible="{responsible_xml}"
                      adtcore:masterLanguage="{self.language}">
  <adtcore:packageRef adtcore:name="{package_upper}" adtcore:uri="{package_path}"/>
</{xml_element}:abapProgram>'''
            elif obj_type == 'PROG/I':
                creation_body = f'''<?xml version="1.0" encoding="UTF-8"?>
<{xml_element}:abapInclude xmlns:{xml_element}="{namespace}"
                      xmlns:adtcore="http://www.sap.com/adt/core"
                      adtcore:type="{obj_type}"
                      adtcore:description="{description_xml}"
                      adtcore:name="{name_upper}"
                      adtcore:responsible="{responsible_xml}"
                      adtcore:masterLanguage="{self.language}">
  <adtcore:packageRef adtcore:name="{package_upper}" adtcore:uri="{package_path}"/>
</{xml_element}:abapInclude>'''
            elif obj_type == 'INTF/OI':
                # Interface
                creation_body = f'''<?xml version="1.0" encoding="UTF-8"?>
<{xml_element}:abapInterface xmlns:{xml_element}="{namespace}"
                            xmlns:adtcore="http://www.sap.com/adt/core"
                            adtcore:type="{obj_type}"
                            adtcore:description="{description_xml}"
                            adtcore:name="{name_upper}"
                            adtcore:responsible="{responsible_xml}"
                            adtcore:masterLanguage="{self.language}">
  <adtcore:packageRef adtcore:name="{package_upper}" adtcore:uri="{package_path}"/>
</{xml_element}:abapInterface>'''
            else:
                # Class
                creation_body = f'''<?xml version="1.0" encoding="UTF-8"?>
<{xml_element}:abapClass xmlns:{xml_element}="{namespace}"
                            xmlns:adtcore="http://www.sap.com/adt/core"
                            adtcore:type="{obj_type}"
                            adtcore:description="{description_xml}"
                            adtcore:name="{name_upper}"
                            adtcore:responsible="{responsible_xml}"
                            adtcore:masterLanguage="{self.language}">
  <adtcore:packageRef adtcore:name="{package_upper}" adtcore:uri="{package_path}"/>
</{xml_element}:abapClass>'''

            headers = self._get_headers(media_type, media_type)

            params = {}
            if transport:
                params['corrNr'] = transport

            response = self.session.post(
                f"{self.url}/sap/bc/adt/{object_path}",
                headers=headers,
                data=creation_body.encode('utf-8'),
                params=params,
                timeout=self.timeout_default
            )

            # 403 CSRF: the cached token can be stale server-side. Force-refresh
            # and retry this attempt ONCE with a new token before falling through
            # to the media-type/namespace retry queue.
            if self._csrf_reddi_mi(response):
                self.fetch_csrf_token(force_refresh=True)
                headers = self._get_headers(media_type, media_type)
                response = self.session.post(
                    f"{self.url}/sap/bc/adt/{object_path}",
                    headers=headers,
                    data=creation_body.encode('utf-8'),
                    params=params,
                    timeout=self.timeout_default
                )

            if response.status_code in [200, 201]:
                # Success
                object_url = response.headers.get('Location', f'/sap/bc/adt/{object_path}/{_adt_seg(name)}')
                return {
                    'success': True,
                    'object_url': object_url,
                    'message': f'{xml_element.capitalize()} {name} created successfully'
                }

            # Check for media type error (415) - extract suggested type
            if response.status_code == 415:
                match = re.search(r'Supported Media Types: ([^\s<]+)', response.text)
                if match:
                    suggested_type = match.group(1)
                    new_key = f"{attempt_key}|{suggested_type}"
                    if new_key not in tried_combinations:
                        retry_queue.append((attempt_key, namespace, suggested_type, xml_element, object_path))

            # Check for namespace error (400) - extract suggested namespace
            if response.status_code == 400:
                # Look for namespace pattern in error
                match = re.search(r'\{([^\}]+)\}' + re.escape(xml_element) + r'[:\s]', response.text)
                if not match:
                    match = re.search(r'\{([^\}]+)\}', response.text)
                if match:
                    suggested_ns = match.group(1)
                    new_key = f"{attempt_key}_ns|{media_type}"
                    if new_key not in tried_combinations and suggested_ns != namespace:
                        retry_queue.append((new_key, suggested_ns, media_type, xml_element, object_path))

        # All retries exhausted
        raise SAPADTError(
            f"Failed to create {obj_type} after {attempt_num} attempts",
            status_code=response.status_code,
            response_text=response.text[:500]
        )

    # NOTE: The old syntax_check() method has been removed because the SAP ADT
    # source endpoint does not support POST for syntax checking (returns 405).
    # Use syntax_check_via_activation() instead, which uses the activation
    # endpoint in pre-audit mode to perform syntax checks.

    def get_object_structure(self, object_url, version='active'):
        """Get object structure and metadata"""
        accept_types = [
            'application/vnd.sap.adt.oo.classes.v2+xml',
            'application/vnd.sap.adt.oo.classes.v4+xml',
            'application/vnd.sap.adt.core.v1+xml',
            'application/xml',
            '*/*'
        ]

        params = {'version': version}
        last_error = None

        for accept_type in accept_types:
            headers = self._get_headers(accept_type)
            response = self.session.get(
                f"{self.url}{object_url}",
                headers=headers,
                params=params,
                timeout=self.timeout_short
            )

            if response.status_code == 200:
                return response.text

            if response.status_code in (406, 415):
                last_error = response
                continue

            last_error = response
            break

        status = last_error.status_code if last_error is not None else 'N/A'
        text = last_error.text if last_error is not None else ''
        raise SAPADTError(
            f"Failed to get object structure",
            status_code=status if isinstance(status, int) else None,
            response_text=text[:500] if text else None
        )

    def user_transports(self, user=None, include_targets=False, modifiable_only=False):
        """Get transport requests from Transport Organizer

        Uses the /cts/transportrequests endpoint which returns all
        modifiable and released transports visible to the user.

        Args:
            user: Filter by owner (default: current user)
            include_targets: Include target system information
            modifiable_only: Return only modifiable transports (requestStatus=D)

        Tries multiple Accept headers to support different SAP system versions.
        Falls back through headers on 406 (Not Acceptable) responses.
        """
        # CSRF token dene — AMA transport listesi bir GET'tir; geçici CSRF hatası
        # tüm listeyi abort etmesin (gözlemlendi 2026-06-02: "Failed to obtain CSRF
        # token" → count 0). GET CSRF'siz de çoğunlukla çalışır.
        if not self.csrf_token:
            try:
                self.fetch_csrf_token()
            except Exception as _csrf_exc:
                self._debug(f'[DEBUG] user_transports CSRF prefetch failed (non-fatal): {str(_csrf_exc)[:120]}')

        # Try different Accept headers - different SAP systems support different types
        # Ordered by most common/standard first
        accept_types = [
            'application/vnd.sap.adt.transportorganizer.v1+xml',           # Most common
            'application/vnd.sap.adt.transportorganizer.trrequests.v1+xml', # Some systems
            'application/vnd.sap.adt.transportorganizertree.v1+xml',       # Older systems
            'application/vnd.sap.adt.transportorganizer.v2+xml',           # v2 API
            'application/vnd.sap.adt.transportorganizer.requests.v1+xml',  # Requests variant
            'application/vnd.sap.adt.transportorganizer.requests+xml',     # Requests no version
            'application/vnd.sap.adt.cts.transportrequests.v1+xml',        # CTS namespace
            'application/vnd.sap.adt.cts.transporttree.v1+xml',            # CTS tree variant
            'application/vnd.sap.adt.cts.transportorganizer.v1+xml',       # CTS organizer
            'application/vnd.sap.adt.core.v1+xml',                         # Generic ADT
            'application/xml',                                              # Fallback
            '*/*'                                                          # Last resort
        ]

        params = {}
        if user:
            params['user'] = user
        if include_targets:
            params['targets'] = 'true'
        if modifiable_only:
            # Use requestStatus parameter (not 'status') to filter modifiable transports
            # D = Modifiable, L = Modifiable Protected
            params['requestStatus'] = 'D'

        last_error = None
        for i, accept_type in enumerate(accept_types):
            headers = self._get_headers(accept_type)

            response = self.session.get(
                f"{self.url}/sap/bc/adt/cts/transportrequests",
                headers=headers,
                params=params,
                timeout=self.timeout_short
            )

            if response.status_code == 200:
                if i > 0:  # Log if fallback was used
                    print(f"Note: Used fallback Accept header: {accept_type}")
                # 2026-08-10: HANGİ Accept header'ın cevapladığı ÇAĞIRANA taşınır.
                # Gövdenin ŞEKLİ Accept'e göre değişir; ayrıştırıcı sıfır bulduğunda
                # "hangi şekli okumaya çalıştım" sorusu teşhisin yarısıdır. Eskiden bu
                # bilgi yalnız stdout'a basılıyordu ve yapılandırılmış yanıtta yoktu.
                self._last_transport_accept = accept_type
                self._last_transport_accept_index = i
                return response.text

            last_error = (
                f"Failed to get transport requests "
                f"(Accept: {accept_type}): {response.status_code} - {response.text[:200]}"
            )

            # Log fallback attempts
            if response.status_code == 406 and i < len(accept_types) - 1:
                print(f"Transport endpoint rejected '{accept_type}', trying next header...")

            if response.status_code != 406:  # 406 = Not Acceptable, try next type
                break  # Non-406 error, don't retry

        raise SAPTransportError(last_error or "Failed to get transport requests: All Accept types rejected")

    def user_transports_from_table(self, user=None, status_filter=None, include_released=False):
        """Get transport requests by querying E070 table directly (fallback method)

        This method queries the SAP transport table E070 directly when the ADT endpoint
        doesn't return modifiable transports. This is a last-resort fallback.

        Args:
            user: Filter by owner (default: current user)
            status_filter: Filter by status (D=Modifiable, R=Released, None=All)
            include_released: Include released transports in results (default: False)

        Returns:
            XML string compatible with ADT endpoint format

        Transport Table E070 Fields:
            TRKORR: Transport number
            AS4USER: Owner
            AS4TEXT: Description
            TRFUNCTION: Type (K=Workbench, W=Customizing, etc.)
            TRSTATUS: Status (D=Modifiable, R=Released, N=Released w/o consolidation)
            STRKORR: Parent transport (for tasks)
            AS4DATE: Created date
            AS4TIME: Created time
            TARSYSTEM: Target system
        """

        from datetime import datetime

        # Build SQL query. ⚠ "Tek satır ŞART" DEĞİL (eski yorum yanlıştı): freestyle ucu çok
        # satırlı sorguyu kabul eder; sınır SATIR BAŞINA 255 karakterdir (SQL_SATIR_SINIRI,
        # ölçüldü 2026-10-03) — gönderimde sql_satirlarini_kir uygulanır.
        user_filter = f"AND AS4USER = '{user.upper()}'" if user else f"AND AS4USER = '{self.user}'"

        # Status filter: D=Modifiable, R=Released, O=Released (with consolidation)
        status_conditions = []
        if status_filter:
            if status_filter.upper() == 'D':
                status_conditions.append("TRSTATUS = 'D'")
            elif status_filter.upper() == 'R':
                status_conditions.append("TRSTATUS IN ('R', 'N', 'O')")
        elif include_released:
            status_conditions.append("TRSTATUS IN ('D', 'R', 'N', 'O')")
        else:
            # Default to modifiable only
            status_conditions.append("TRSTATUS = 'D'")

        status_clause = f"AND ({' OR '.join(status_conditions)})" if status_conditions else ""

        # Query E070 table (tek satır yazıldı; >255 olursa gönderimde kırılır)
        query = f"SELECT TRKORR, AS4USER, AS4TEXT, TRFUNCTION, TRSTATUS, STRKORR, AS4DATE, AS4TIME, TARSYSTEM FROM E070 WHERE MANDT = '{self.client}' {user_filter} {status_clause} ORDER BY AS4DATE DESC, AS4TIME DESC"

        # Execute SQL query
        url = f'{self.url}/sap/bc/adt/datapreview/freestyle'
        headers = {
            'Authorization': self._get_auth_header(),
            'sap-client': self.client,
            'X-CSRF-Token': self.csrf_token if self.csrf_token else '',
            'Content-Type': 'text/plain',
            'Accept': 'application/vnd.sap.adt.datapreview.table.v1+xml'
        }

        if not self.csrf_token:
            self.fetch_csrf_token()
            headers['X-CSRF-Token'] = self.csrf_token

        response = self.session.post(
            url,
            headers=headers,
            params={'rowNumber': 100},
            data=sql_satirlarini_kir(query),   # 255 satır sınırı (ölçüldü 2026-10-03)
            timeout=self.timeout_default
        )

        if response.status_code != 200:
            raise SAPADTError(
                f"SQL query on E070 failed",
                status_code=response.status_code,
                response_text=response.text[:500]
            )

        # Parse SQL result and convert to ADT-compatible XML format
        root = ET.fromstring(response.text)
        ns = {'dp': 'http://www.sap.com/adt/dataPreview'}

        # Extract data
        columns = root.findall('.//dp:columns', ns)
        if not columns:
            return '<?xml version="1.0" encoding="utf-8"?><tm:root xmlns:tm="http://www.sap.com/cts/adt/tm" xmlns:adtcore="http://www.sap.com/adt/core"></tm:root>'

        # Get column metadata to find field positions
        col_map = {}
        for col in columns:
            meta = col.find('dp:metadata', ns)
            col_name = meta.get('{http://www.sap.com/adt/dataPreview}name') if meta is not None else ''
            data_elements = col.findall('.//dp:data', ns)
            col_map[col_name] = [d.text for d in data_elements]

        # Build XML in ADT format
        ns_tm = 'http://www.sap.com/cts/adt/tm'
        ns_adtcore = 'http://www.sap.com/adt/core'

        xml_parts = ['<?xml version="1.0" encoding="utf-8"?>']
        xml_parts.append(f'<tm:root adtcore:name="{self.user}" xmlns:tm="{ns_tm}" xmlns:adtcore="{ns_adtcore}">')
        xml_parts.append(f'  <tm:workbench tm:category="Workbench">')

        # Group by status
        modifiable_requests = []
        released_requests = []

        num_rows = len(next(iter(col_map.values()), []))
        for i in range(num_rows):
            try:
                trkorr = col_map.get('TRKORR', [''])[i] if i < len(col_map.get('TRKORR', [])) else ''
                as4user = col_map.get('AS4USER', [''])[i] if i < len(col_map.get('AS4USER', [])) else ''
                as4text = col_map.get('AS4TEXT', [''])[i] if i < len(col_map.get('AS4TEXT', [])) else ''
                trfunction = col_map.get('TRFUNCTION', [''])[i] if i < len(col_map.get('TRFUNCTION', [])) else ''
                trstatus = col_map.get('TRSTATUS', [''])[i] if i < len(col_map.get('TRSTATUS', [])) else ''
                tarssystem = col_map.get('TARSYSTEM', [''])[i] if i < len(col_map.get('TARSYSTEM', [])) else ''
                as4date = col_map.get('AS4DATE', [''])[i] if i < len(col_map.get('AS4DATE', [])) else ''
                as4time = col_map.get('AS4TIME', [''])[i] if i < len(col_map.get('AS4TIME', [])) else ''

                if not trkorr or trfunction != 'K':  # Only workbench requests
                    continue

                # Format timestamp
                if as4date and as4time:
                    timestamp = f"{as4date.replace('-', '')}{as4time.replace(':', '')}"
                else:
                    timestamp = ''

                # XML for this request
                request_xml = f'''        <tm:request tm:number="{trkorr}" tm:parent="" tm:owner="{as4user}" tm:desc="{as4text}" tm:type="K" tm:status="{trstatus}" tm:target="{tarssystem}" tm:target_desc="" tm:cts_project="" tm:cts_project_desc="" tm:lastchanged_timestamp="{timestamp}" tm:uri="/sap/bc/adt/cts/transportrequests/{trkorr}">
          <tm:long_desc/>
        </tm:request>'''

                if trstatus == 'D':
                    modifiable_requests.append(request_xml)
                else:
                    released_requests.append(request_xml)
            except (IndexError, KeyError):
                continue

        # Add modifiable section
        if modifiable_requests:
            xml_parts.append('    <tm:modifiable tm:status="Modifiable">')
            xml_parts.extend(modifiable_requests)
            xml_parts.append('    </tm:modifiable>')

        # Add released section if requested
        if include_released and released_requests:
            xml_parts.append('    <tm:released tm:status="Released (From Table)">')
            xml_parts.extend(released_requests)
            xml_parts.append('    </tm:released>')

        xml_parts.append('  </tm:workbench>')
        xml_parts.append('</tm:root>')

        return '\n'.join(xml_parts)

    @staticmethod
    def _xml_escape(text):
        """Escape special characters for XML attribute values."""
        return (str(text)
                .replace('&', '&amp;')
                .replace('<', '&lt;')
                .replace('>', '&gt;')
                .replace('"', '&quot;')
                .replace("'", '&apos;'))

    @staticmethod
    def _extract_transport_from_location(location):
        """Extract transport number from Location header.

        Location example: /sap/bc/adt/cts/transportrequests/<TRANSPORT>
        Also handles trailing slashes, query strings, and absolute URLs.
        """
        if not location:
            return None
        from urllib.parse import urlparse
        parsed = urlparse(location)
        path = parsed.path.rstrip('/')
        candidate = path.split('/')[-1].upper() if path else ''
        if re.match(r'^[A-Z0-9]{10,}$', candidate):
            return candidate
        match = re.search(r'/transportrequests/([A-Z0-9]{10,})', location, re.IGNORECASE)
        if match:
            return match.group(1).upper()
        return None

    def create_transport(self, description, package_name=None, transport_layer=None,
                         request_type='K', task_type='S', target=''):
        """Create new transport request.

        Supports both On-Premise and BTP Cloud Public Edition.

        BTP Cloud notes:
        - Endpoint: POST /sap/bc/adt/cts/transportrequests
        - Content-Type: application/vnd.sap.adt.transportrequests.v1+xml
        - Accept: application/vnd.sap.adt.transportorganizer.v1+xml
        - XML: tm:useraction='newrequest' on <tm:root>, tm:desc on <tm:request>
        - HTTP 406 = SUCCESS on BTP Cloud; transport number is in Location header
        """
        desc_escaped = self._xml_escape(description)
        target_escaped = self._xml_escape(target)

        transport_body = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<tm:root xmlns:tm="http://www.sap.com/cts/adt/tm"'
            ' tm:useraction="newrequest">\n'
            f'  <tm:request tm:desc="{desc_escaped}"'
            f' tm:type="{request_type}"'
            f' tm:target="{target_escaped}"'
            ' tm:cts_project="">\n'
            f'    <tm:task tm:desc="{desc_escaped}" tm:type="{task_type}"/>\n'
            '  </tm:request>\n'
            '</tm:root>'
        )

        headers = self._get_headers(
            'application/vnd.sap.adt.transportrequests.v1+xml',
            'application/vnd.sap.adt.transportorganizer.v1+xml'
        )

        response = self._request_with_csrf_retry(
            'post', f"{self.url}/sap/bc/adt/cts/transportrequests",
            headers=headers,
            data=transport_body.encode('utf-8'),
        )

        location = response.headers.get('Location', '')

        if response.status_code in (200, 201):
            trkorr = self._extract_transport_from_location(location)
            if not trkorr:
                match = re.search(r'<tm:number[^>]*>([^<]+)</tm:number>', response.text)
                if match:
                    trkorr = match.group(1)
            if trkorr:
                return {'success': True, 'transport': trkorr,
                        'message': f'Transport {trkorr} created successfully'}
            return {'success': True, 'response': response.text}

        elif response.status_code == 406:
            # BTP Cloud Public Edition: 406 = SUCCESS, transport number in Location header
            trkorr = self._extract_transport_from_location(location)
            if trkorr:
                return {'success': True, 'transport': trkorr,
                        'message': f'Transport {trkorr} created successfully (BTP Cloud)'}
            raise SAPTransportError(
                'Transport creation returned HTTP 406 (BTP Cloud success) but no '
                f'transport number found in Location header: "{location}"',
                status_code=406,
                response_text=response.text[:500]
            )

        else:
            raise SAPTransportError(
                'Failed to create transport',
                status_code=response.status_code,
                response_text=response.text[:500]
            )

    def table_contents(self, table_name, row_number=100, decode=False, sql_query=None, row_limit=None):
        """Get contents of a database table

        Args:
            table_name: Table name
            row_number: Maximum rows to return (primary parameter name)
            decode: Whether to decode response
            sql_query: Optional SQL query
            row_limit: Alias for row_number (for compatibility)
        """
        # Support both row_number and row_limit parameter names
        if row_limit is not None:
            row_number = row_limit

        headers = self._get_headers('application/xml')

        params = {
            'rowNumber': row_number
        }

        if decode:
            params['decode'] = 'true'

        if sql_query:
            params['sqlQuery'] = sql_query

        response = self.session.get(
            f"{self.url}/sap/bc/adt/datapreview/freestyle/{_adt_seg(table_name).upper()}",   # #10: /NS/T -> %2FNS%2FT
            headers=headers,
            params=params,
            timeout=self.timeout_default
        )

        if response.status_code == 200:
            return response.text
        else:
            raise SAPADTError(
                f"Failed to get table contents",
                status_code=response.status_code,
                response_text=response.text[:500]
            )

    def run_query(self, sql_query, row_number=100, decode=False):
        """Execute SQL query on SAP database

        IMPORTANT: Query should be plain SELECT without 'UP TO' clause.
        Use row_number parameter to limit results instead.

        255 karakterden uzun satırlar gönderimden önce otomatik kırılır
        (`sql_satirlarini_kir`); literal/yorum tek başına sınırı aşıyorsa
        `SQLSatirKirilamadi` fırlar ve istek GİTMEZ.
        """
        # Use correct Accept header for freestyle data preview
        headers = self._get_headers('application/vnd.sap.adt.datapreview.table.v1+xml')
        headers['Content-Type'] = 'text/plain'

        # Send query as plain text (not XML!)
        # Remove 'UP TO X ROWS' if present - use rowNumber parameter instead
        clean_query = sql_query.strip()
        # 255 karakter satır sınırı (ölçüldü 2026-10-03): uzun satır boşluktan kırılır;
        # kırılamıyorsa SQLSatirKirilamadi (SAPADTError) — sorgu gönderilmez.
        clean_query = sql_satirlarini_kir(clean_query)

        params = {'rowNumber': row_number}
        if decode:
            params['decode'] = 'true'

        response = self._request_with_csrf_retry(
            'post', f"{self.url}/sap/bc/adt/datapreview/freestyle",
            headers=headers,
            data=clean_query.encode('utf-8'),
            params=params,
        )

        if response.status_code == 200:
            return response.text
        else:
            # Gövde KIRPILMADAN taşınır (2026-10-03, ölçüldü): 255-satır vakasının 400 gövdesi
            # 563 bayttı; [:500] XML'i bozuyordu → `sap_client.sap_hata_govdesi` <message>'ı
            # ayrıştıramayıp ham ilk satırı döndürüyordu (sebep "O is invalid here" GÖRÜNMÜYORDU).
            # Kısaltma tüketicide yapılır (`SAP_HATA_GOVDE_SINIRI`).
            raise SAPADTError(
                f"Failed to run query",
                status_code=response.status_code,
                response_text=response.text
            )

    def delete_object(self, object_url, lock_handle, transport=None):
        """Delete an ABAP object.

        Bug 18b: INDEX (and other CL4/S4 systems) reject the `X-sap-adt-lockHandle`
        header form with HTTP 423 — the lockHandle must be passed as a URL query
        parameter (mirroring `unlock_object()`). Try the query-param approach first,
        then fall back to the header-based variants for older SAP releases.
        """
        # ADR 0005-A ad kapısı (B119) — URL'deki ad müşteri değilse SAP'ye istek GİTMEZ (`_url_ad_kapisi`).
        _url_ad_kapisi(object_url)
        from urllib.parse import quote

        if self.debug_enabled:
            self._debug(f"[DEBUG] delete_object - URL: {object_url}, lock_handle: {lock_handle[:50] if lock_handle else 'None'}..., transport: {transport}")

        has_lock = bool(lock_handle) and lock_handle != 'NO_LOCK_SUPPORT'

        def try_delete(lock_as_param: bool, lock_as_header: bool, corr_as_param: bool):
            headers = self._get_headers()
            params = {}

            if lock_as_header and has_lock:
                headers['X-sap-adt-lockHandle'] = lock_handle
            if lock_as_param and has_lock:
                params['lockHandle'] = quote(lock_handle)
            if corr_as_param and transport:
                params['corrNr'] = transport

            if self.debug_enabled:
                self._debug(
                    f"[DEBUG] delete_object attempt - lock_as_param: {lock_as_param}, "
                    f"lock_as_header: {lock_as_header}, corr_as_param: {corr_as_param}, corrNr: {transport}"
                )

            response = self._request_with_csrf_retry(
                'delete', f"{self.url}{object_url}",
                headers=headers,
                params=params,
                timeout=self.timeout_short,
            )

            if self.debug_enabled:
                self._debug(f"[DEBUG] delete_object response - status: {response.status_code}, text: {response.text[:500]}")

            return response

        # Approach tuple: (lock_as_param, lock_as_header, corr_as_param, description)
        # Query-param lockHandle goes first — matches unlock_object() and works on
        # INDEX (HTTP 423 with header-only form on that system).
        delete_approaches = [
            (True,  False, True,  'lockHandle query + corrNr query'),
            (True,  False, False, 'lockHandle query only'),
            (False, True,  False, 'lock header only (legacy)'),
            (False, False, True,  'corrNr query only'),
            (False, True,  True,  'lock header + corrNr query (legacy)'),
        ]
        if not has_lock:
            # NO_LOCK_SUPPORT or missing lock_handle: don't send any lockHandle variant
            delete_approaches = [(False, False, cp, desc) for (_, _, cp, desc) in delete_approaches]
            delete_approaches.insert(0, (False, False, False, 'no lock, no transport'))
        if not transport:
            delete_approaches = [(lp, lh, cp, desc) for (lp, lh, cp, desc) in delete_approaches if not cp]
        # Deduplicate while preserving order (happens after filtering above)
        seen = set()
        delete_approaches = [a for a in delete_approaches if not (a[:3] in seen or seen.add(a[:3]))]

        if self.debug_enabled:
            self._debug(f"[DEBUG] delete_object - will try {len(delete_approaches)} approaches")

        last_response = None
        for lock_as_param, lock_as_header, corr_as_param, desc in delete_approaches:
            if self.debug_enabled:
                self._debug(f"[DEBUG] delete_object - trying approach: {desc}")
            response = try_delete(lock_as_param, lock_as_header, corr_as_param)
            last_response = response
            if response.status_code in [200, 204]:
                if self.debug_enabled:
                    self._debug(f"[DEBUG] delete_object - success with approach: {desc}")
                return {'success': True, 'message': 'Object deleted successfully'}

        status = last_response.status_code if last_response else 'unknown'
        text = last_response.text if last_response else 'no response'
        if self.debug_enabled:
            self._debug(f"[DEBUG] delete_object - all approaches failed, final status: {status}")

        if lock_handle == 'NO_LOCK_SUPPORT' and status in [400, 403]:
            raise SAPLockError(
                f"Failed to delete object: {status}. "
                "This SAP system requires a lock handle for deletion, but the lock endpoint is not supported.",
                status_code=status,
                response_text=text[:500] if text else None
            )
        raise SAPADTError(
            f"Failed to delete object",
            status_code=status if isinstance(status, int) else None,
            response_text=text[:500] if text else None
        )

    # ===== DDIC Object Creation Methods =====

    def _get_domain_typeinfo(self, domain_name):
        """Read a domain's active type information (datatype, length, decimals).

        Needed for the dtel:dataElement payload — SAP requires these in the DTEL
        body even when bound to a domain (playbook adt-domain-dtel.md §26.2).

        Returns:
            (datatype:str, length:str, decimals:str) — length/decimals as plain
            integers (leading zeros stripped). Falls back to ('CHAR','0','0') if
            the domain cannot be read, so the caller can still attempt create.
        """
        import re
        if not self.csrf_token:
            self.fetch_csrf_token()
        try:
            headers = self._get_headers()
            headers['Accept'] = 'application/vnd.sap.adt.domains.v2+xml, application/*'
            r = self.session.get(
                f"{self.url}/sap/bc/adt/ddic/domains/{_adt_seg(domain_name)}",
                headers=headers,
                params={'sap-client': self.client, 'sap-language': self.language},
                timeout=self.timeout_default,
            )
            if r.status_code != 200:
                return ('CHAR', '0', '0')
            txt = r.text
            dt = re.search(r'<doma:datatype>([^<]+)</doma:datatype>', txt)
            ln = re.search(r'<doma:length>([^<]+)</doma:length>', txt)
            dc = re.search(r'<doma:decimals>([^<]+)</doma:decimals>', txt)
            datatype = dt.group(1).strip() if dt else 'CHAR'
            length = str(int(ln.group(1))) if ln else '0'
            decimals = str(int(dc.group(1))) if dc else '0'
            return (datatype, length, decimals)
        except Exception:
            return ('CHAR', '0', '0')

    def create_dataelement(self, name, domain_name, description, package_name,
                          short_label=None, medium_label=None, long_label=None,
                          heading_label=None, transport=None):
        """Create a data element

        Args:
            name: Data element name (e.g., 'ZSD000_E_MODEL')
            domain_name: Domain name (e.g., 'CHAR200')
            description: Description text
            package_name: Package name
            short_label: Short field label (max 10 chars, default: description[:10])
            medium_label: Medium field label (max 20 chars, default: description[:20])
            long_label: Long field label (max 40 chars, default: description[:40])
            heading_label: Heading label (max 55 chars, default: description[:55])
            transport: Transport request number

        Returns:
            dict with success status and object URL
        """
        # ADR 0005-A ad kapısı (B119) — ağ isteğinden ÖNCE; karar tek kaynakta (`_ad_kapisi`).
        _ad_kapisi(name, 'dataelement')
        # Öznitelikler `attr_escape`, eleman metinleri `xml_escape` (Issue #339): `&`/`<`/`"`
        # içeren açıklama ya da etiket gövdeyi iyi biçimli olmaktan çıkarıyordu.
        from xml.sax.saxutils import escape as _xe
        from utils.xml_kacis import attr_escape, sorumlu_coz  # lazy: object_types deseni
        sorumlu = sorumlu_coz(None, self)
        if sorumlu is None:
            raise SAPValidationError(
                'adtcore:responsible cozulemedi: baglanti kullanicisi (ADT_SAP_USER) bos',
                field='responsible')

        # Ensure we have CSRF token
        if not self.csrf_token:
            self.fetch_csrf_token()

        # Default labels from description
        short_label = short_label or description[:10]
        medium_label = medium_label or description[:20]
        long_label = long_label or description[:40]
        heading_label = heading_label or description[:55]

        # Resolve underlying domain's data type / length / decimals — required in
        # the dtel:dataElement block (SAP rejects/ignores otherwise → "No domain
        # or data type was defined" on activate). Read the domain's active metadata.
        dom_datatype, dom_length, dom_decimals = self._get_domain_typeinfo(domain_name)

        # Build XML body — playbook adt-domain-dtel.md §26.2 ÇALIŞAN payload.
        # Eski `dtel:wbobj` (http://www.sap.com/wbobj/dictionary/dtel) namespace'i
        # SAP parser tarafından YOK SAYILIYOR → typeName/labels yazılmıyordu.
        # Doğru kök: blue:wbobj + nested dtel:dataElement; TÜM zorunlu adtcore
        # attribute'lar (responsible/abapLanguageVersion/language) dolu olmalı.
        dtel_xml = f'''<?xml version="1.0" encoding="utf-8"?>
<blue:wbobj adtcore:responsible="{attr_escape(sorumlu)}"
            adtcore:masterLanguage="{self.language}"
            adtcore:abapLanguageVersion="standard"
            adtcore:name="{name.upper()}"
            adtcore:type="DTEL/DE"
            adtcore:description="{attr_escape(description)}"
            adtcore:language="{self.language}"
            xmlns:blue="http://www.sap.com/wbobj/dictionary/dtel"
            xmlns:adtcore="http://www.sap.com/adt/core">
  <adtcore:packageRef adtcore:uri="/sap/bc/adt/packages/{_adt_seg(package_name)}"
                      adtcore:type="DEVC/K"
                      adtcore:name="{package_name.upper()}"/>
  <dtel:dataElement xmlns:dtel="http://www.sap.com/adt/dictionary/dataelements">
    <dtel:typeKind>domain</dtel:typeKind>
    <dtel:typeName>{domain_name.upper()}</dtel:typeName>
    <dtel:dataType>{dom_datatype}</dtel:dataType>
    <dtel:dataTypeLength>{dom_length}</dtel:dataTypeLength>
    <dtel:dataTypeDecimals>{dom_decimals}</dtel:dataTypeDecimals>
    <dtel:shortFieldLabel>{_xe(short_label)}</dtel:shortFieldLabel>
    <dtel:shortFieldLength>{len(short_label)}</dtel:shortFieldLength>
    <dtel:shortFieldMaxLength>10</dtel:shortFieldMaxLength>
    <dtel:mediumFieldLabel>{_xe(medium_label)}</dtel:mediumFieldLabel>
    <dtel:mediumFieldLength>{len(medium_label)}</dtel:mediumFieldLength>
    <dtel:mediumFieldMaxLength>20</dtel:mediumFieldMaxLength>
    <dtel:longFieldLabel>{_xe(long_label)}</dtel:longFieldLabel>
    <dtel:longFieldLength>{len(long_label)}</dtel:longFieldLength>
    <dtel:longFieldMaxLength>40</dtel:longFieldMaxLength>
    <dtel:headingFieldLabel>{_xe(heading_label)}</dtel:headingFieldLabel>
    <dtel:headingFieldLength>{len(heading_label)}</dtel:headingFieldLength>
    <dtel:headingFieldMaxLength>55</dtel:headingFieldMaxLength>
    <dtel:searchHelp/>
    <dtel:searchHelpParameter/>
    <dtel:setGetParameter/>
    <dtel:defaultComponentName/>
    <dtel:deactivateInputHistory>false</dtel:deactivateInputHistory>
    <dtel:changeDocument>false</dtel:changeDocument>
    <dtel:leftToRightDirection>false</dtel:leftToRightDirection>
    <dtel:deactivateBIDIFiltering>false</dtel:deactivateBIDIFiltering>
  </dtel:dataElement>
</blue:wbobj>'''

        params = {'sap-language': self.language}
        if transport:
            params['corrNr'] = transport

        def do_request():
            # Rebuild headers inside the closure so CSRF-refresh retries pick up
            # the fresh token (see fetch_csrf_token force_refresh path).
            headers = self._get_headers(
                'application/vnd.sap.adt.dataelements.v2+xml',
                'application/vnd.sap.adt.dataelements.v2+xml'
            )
            return self.session.post(
                f"{self.url}/sap/bc/adt/ddic/dataelements",
                headers=headers,
                data=dtel_xml.encode('utf-8'),
                params=params,
                timeout=self.timeout_default
            )

        response = self._retry_request(do_request, f'Create data element {name}')

        if response.status_code in [200, 201]:
            object_url = response.headers.get('Location', f'/sap/bc/adt/ddic/dataelements/{_adt_seg(name)}')
            return {
                'success': True,
                'object_url': object_url,
                'message': f'Data element {name} created successfully'
            }
        if response.status_code == 405 and 'AlreadyExists' in response.text:
            object_url = f'/sap/bc/adt/ddic/dataelements/{_adt_seg(name)}'
            return {
                'success': True,
                'object_url': object_url,
                'message': f'Data element {name} already exists'
            }
        raise SAPADTError(
            f"Failed to create data element {name}",
            status_code=response.status_code,
            response_text=response.text,
            endpoint='/sap/bc/adt/ddic/dataelements'
        )

    # Validation Helpers
    def _validate_object_name(self, name, object_type='Object', referans=False):
        """Validate object name follows SAP naming conventions

        Args:
            name: Object name to validate
            object_type: Type description for error message
            referans: True = ad YARATILAN nesnenin değil, BAŞVURULAN nesnenin adıdır (ör. tabloya
                `include` edilen yapı). G6 (2026-11-15): başvuru OKUMA niteliğindedir — müşteri
                ad alanı kararı (ADR 0005-A) YALNIZ yaratılan nesneye uygulanır; başvuruda yalnız
                BİÇİM denetlenir. Eski kod `/SCWM/S_X` gibi SAP namespace'li standart yapıyı
                reddediyor, namespace'siz standart yapıyı (`BAPIRET2`) kabul ediyordu (tutarsız).
                B119 (2026-11-29): `referans=False` iken namespace'siz adda da müşteri kararı
                (`_ad_kapisi`) — eskiden yalnız biçim denetleniyordu (`MARA` geçiyordu).

        Raises:
            SAPValidationError: If name is invalid
        """
        if not name:
            raise SAPValidationError(
                f"{object_type} name cannot be empty",
                field='name'
            )

        if not isinstance(name, str):
            raise SAPValidationError(
                f"{object_type} name must be a string",
                field='name',
                value=type(name).__name__
            )

        # Check length (SAP names max 30 chars for most objects)
        if len(name) > 30:
            raise SAPValidationError(
                f"{object_type} name too long (max 30 characters): {len(name)}",
                field='name',
                value=name
            )

        # Namespace'li ad (Q393): yalnız projede bildirilmiş müşteri namespace'i (büyük harf).
        if name.startswith('/'):
            from utils import ad_politikasi as _ap  # lazy: object_types deseni
            if referans and name == name.upper() and _ap.ad_gecerli_mi(name):
                return   # G6: başvuru — yalnız biçim (namespace dahil tam gramer), müşteri kararı YOK
            if name == name.upper() and _ap.musteri_adi_mi(name, root=_explicit_working_dir):
                return
            raise SAPValidationError(
                f"{object_type} name must start with letter and contain only A-Z, 0-9, underscore "
                f"(or a declared customer namespace /<NS>/): {name}"
                f"{_ap.red_gerekcesi(name.upper(), root=_explicit_working_dir)}",
                field='name',
                value=name
            )

        # Check for invalid characters

        if not re.match(r'^[A-Z][A-Z0-9_]*\Z', name):   # `\Z`: Q363②
            raise SAPValidationError(
                f"{object_type} name must start with letter and contain only A-Z, 0-9, underscore: {name}",
                field='name',
                value=name
            )
        # B119: namespace'siz YARATILAN adda da müşteri kararı (eskiden yalnız biçim — `MARA`,
        # `BAPIRET2` geçiyordu). Başvuru (`referans=True`, G6) okuma niteliğindedir: yalnız biçim.
        if not referans:
            _ad_kapisi(name)

    def _validate_package_name(self, package_name):
        """Validate package name exists and is properly formatted

        Args:
            package_name: Package name

        Raises:
            SAPValidationError: If package name is invalid
        """
        if not package_name:
            raise SAPValidationError(
                "Package name is required",
                field='package'
            )

        if len(package_name) > 30:
            raise SAPValidationError(
                f"Package name too long (max 30 characters): {len(package_name)}",
                field='package',
                value=package_name
            )

    def _validate_transport(self, transport):
        """Validate transport request number format

        Args:
            transport: Transport request number

        Raises:
            SAPValidationError: If transport format is invalid
        """
        if transport and not isinstance(transport, str):
            raise SAPValidationError(
                "Transport must be a string",
                field='transport'
            )

    def _validate_datatype(self, datatype, length=None, decimals=None):
        """Validate DDIC datatype parameters

        Args:
            datatype: Data type (CHAR, NUMC, INT4, etc.)
            length: Field length
            decimals: Number of decimal places

        Raises:
            SAPValidationError: If parameters are invalid
        """
        valid_types = ['CHAR', 'NUMC', 'INT4', 'INT8', 'INT1', 'INT2', 'CURR', 'QUAN', 'FLTP', 'DATS', 'TIMS', 'ACCP', 'RAW', 'CLNT', 'LANG', 'LCHR', 'STRG', 'DEC', 'D16D34', 'D34D34S', 'DF16_DEC', 'DF34_DEC']
        datatype_upper = datatype.upper() if datatype else ''

        if datatype_upper not in valid_types:
            raise SAPValidationError(
                f"Invalid datatype: {datatype}. Valid types: {', '.join(valid_types[:10])}...",
                field='datatype',
                value=datatype
            )

        # Type-specific validation
        if datatype_upper in ['CHAR', 'NUMC', 'RAW', 'LCHR']:
            if not length or length <= 0:
                raise SAPValidationError(
                    f"Length must be positive for {datatype}",
                    field='length',
                    value=length
                )
            if length > 1333:
                raise SAPValidationError(
                    f"Length too long for {datatype} (max 1333): {length}",
                    field='length',
                    value=length
                )

        if datatype_upper in ['CURR', 'QUAN', 'DEC']:
            if decimals is not None and decimals < 0:
                raise SAPValidationError(
                    f"Decimals cannot be negative: {decimals}",
                    field='decimals',
                    value=decimals
                )

    def create_domain(self, name, datatype, length, description, package_name,
                     decimals=0, lowercase=False, fixed_values=None, transport=None):
        """Create a domain

        Args:
            name: Domain name (e.g., 'ZSD000_D_MODEL')
            datatype: Data type (e.g., 'CHAR', 'NUMC', 'INT4')
            length: Length (e.g., 200 for CHAR200)
            description: Description text
            package_name: Package name
            decimals: Number of decimal places (default: 0)
            lowercase: Allow lowercase (default: False)
            fixed_values: List of dicts with 'value' and 'text' keys, e.g.:
                         [{'value': 'A', 'text': 'Option A'}, {'value': 'B', 'text': 'Option B'}]
            transport: Transport request number

        Returns:
            dict with success status and object URL

        Raises:
            SAPValidationError: If parameters are invalid
            SAPConnectionError: If connection fails
            SAPADTError: If SAP API returns error
        """
        # Validate inputs
        self._validate_object_name(name, 'Domain')
        self._validate_package_name(package_name)
        self._validate_datatype(datatype, length, decimals)
        self._validate_transport(transport)

        # Ensure we have CSRF token
        if not self.csrf_token:
            self.fetch_csrf_token()

        # Format length and decimals with leading zeros
        length_str = str(length).zfill(6)
        decimals_str = str(decimals).zfill(6)

        # Build fixed values XML
        fix_values_xml = ''
        if fixed_values:
            fix_values_xml = '<doma:fixValues>'
            for idx, fv in enumerate(fixed_values, start=1):
                value = fv.get('value', '')
                text = fv.get('text', value)
                fix_values_xml += f'''<doma:fixValue>
      <doma:position>{str(idx).zfill(4)}</doma:position>
      <doma:low>{value}</doma:low>
      <doma:high/>
      <doma:text>{text}</doma:text>
    </doma:fixValue>'''
            fix_values_xml += '</doma:fixValues>'
        else:
            fix_values_xml = '<doma:fixValues/>'

        # Build XML body
        domain_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<doma:domain adtcore:name="{name.upper()}"
             adtcore:type="DOMA/DD"
             adtcore:description="{description}"
             adtcore:masterLanguage="{self.language}"
             xmlns:doma="http://www.sap.com/dictionary/domain"
             xmlns:adtcore="http://www.sap.com/adt/core">
  <adtcore:packageRef adtcore:uri="/sap/bc/adt/packages/{_adt_seg(package_name)}"
                      adtcore:type="DEVC/K"
                      adtcore:name="{package_name.upper()}"/>
  <doma:content>
    <doma:typeInformation>
      <doma:datatype>{datatype.upper()}</doma:datatype>
      <doma:length>{length_str}</doma:length>
      <doma:decimals>{decimals_str}</doma:decimals>
    </doma:typeInformation>
    <doma:outputInformation>
      <doma:length>{length_str}</doma:length>
      <doma:style>00</doma:style>
      <doma:conversionExit/>
      <doma:signExists>false</doma:signExists>
      <doma:lowercase>{"true" if lowercase else "false"}</doma:lowercase>
      <doma:ampmFormat>false</doma:ampmFormat>
    </doma:outputInformation>
    <doma:valueInformation>
      <doma:valueTableRef/>
      <doma:appendExists>false</doma:appendExists>
      {fix_values_xml}
    </doma:valueInformation>
  </doma:content>
</doma:domain>'''

        params = {}
        if transport:
            params['corrNr'] = transport

        # Use retry logic for the POST request
        def do_request():
            # Rebuild headers inside the closure so CSRF-refresh retries pick up
            # the fresh token.
            headers = self._get_headers(
                'application/vnd.sap.adt.domains.v2+xml',
                'application/vnd.sap.adt.domains.v2+xml'
            )
            return self.session.post(
                f"{self.url}/sap/bc/adt/ddic/domains",
                headers=headers,
                data=domain_xml.encode('utf-8'),
                params=params,
                timeout=self.timeout_default
            )

        response = self._retry_request(do_request, f'Create domain {name}')

        if response.status_code in [200, 201]:
            object_url = response.headers.get('Location', f'/sap/bc/adt/ddic/domains/{_adt_seg(name)}')
            return {
                'success': True,
                'object_url': object_url,
                'message': f'Domain {name} created successfully'
            }
        if response.status_code == 405 and 'AlreadyExists' in response.text:
            object_url = f'/sap/bc/adt/ddic/domains/{_adt_seg(name)}'
            return {
                'success': True,
                'object_url': object_url,
                'message': f'Domain {name} already exists'
            }
        else:
            raise SAPADTError(
                f"Failed to create domain {name}",
                status_code=response.status_code,
                response_text=response.text,
                endpoint='/sap/bc/adt/ddic/domains'
            )

    def _validate_structure_fields(self, fields):
        """Validate structure field definitions

        Args:
            fields: List of field definitions

        Raises:
            SAPValidationError: If fields are invalid
        """
        if not fields or not isinstance(fields, list):
            raise SAPValidationError(
                "Fields must be a non-empty list",
                field='fields'
            )

        for idx, field in enumerate(fields):
            if 'name' not in field:
                raise SAPValidationError(
                    f"Field at index {idx} missing 'name' attribute",
                    field='fields'
                )
            if 'type' not in field:
                raise SAPValidationError(
                    f"Field '{field.get('name')}' missing 'type' attribute",
                    field='fields'
                )

    def _field_type_to_ddl(self, field_type):
        """Bir field 'type' kısayolunu DDL structure-source biçimine çevirir.

        Structure /source/main kanonik DDL bekler:
          - built-in : abap.char(10), abap.numc(8), abap.dec(15,2), abap.int4, ...
          - dictionary (data element / alt-struct) : olduğu gibi (küçük harf)

        Bilinmeyen tip → data element/alt-struct referansı sayılır (pass-through).
        Yanlışsa AKTİVASYON patlar (sessiz shell DEĞİL) → composite content-verify yakalar.
        """
        import re
        t = (field_type or '').strip()
        if not t:
            return 'abap.char(1)'
        tl = t.lower()
        if tl.startswith('abap.'):
            return t
        m = re.fullmatch(r'(?:char|c)(\d+)', tl)
        if m:
            return f'abap.char({int(m.group(1))})'
        m = re.fullmatch(r'(?:numc|n)(\d+)', tl)
        if m:
            return f'abap.numc({int(m.group(1))})'
        m = re.fullmatch(r'raw(\d+)', tl)
        if m:
            return f'abap.raw({int(m.group(1))})'
        m = re.fullmatch(r'curr(\d+)[_,.](\d+)', tl)
        if m:
            return f'abap.curr({int(m.group(1))},{int(m.group(2))})'
        m = re.fullmatch(r'quan(\d+)[_,.](\d+)', tl)
        if m:
            return f'abap.quan({int(m.group(1))},{int(m.group(2))})'
        m = re.fullmatch(r'(?:dec|p)(\d+)[_,.](\d+)', tl)
        if m:
            return f'abap.dec({int(m.group(1))},{int(m.group(2))})'
        m = re.fullmatch(r'(?:dec|p)(\d+)', tl)
        if m:
            return f'abap.dec({int(m.group(1))},0)'
        _scalar = {
            'i': 'abap.int4', 'int1': 'abap.int1', 'int2': 'abap.int2',
            'int4': 'abap.int4', 'int8': 'abap.int8',
            'd': 'abap.dats', 'dats': 'abap.dats',
            't': 'abap.tims', 'tims': 'abap.tims',
            'f': 'abap.fltp', 'fltp': 'abap.fltp',
            'string': 'abap.string', 'xstring': 'abap.rawstring',
            'rawstring': 'abap.rawstring',
            'decfloat16': 'abap.decfloat16', 'decfloat34': 'abap.decfloat34',
            'clnt': 'abap.clnt', 'lang': 'abap.lang',
        }
        if tl in _scalar:
            return _scalar[tl]
        return tl

    def create_structure(self, name, fields, description, package_name, transport=None):
        """Create a structure (INTTAB) using blue source format

        Args:
            name: Structure name (e.g., 'ZSD000_S_CUSTOMER')
            fields: List of field definitions. Each field is a dict with:
                - 'name': Field name
                - 'type': ABAP type (e.g., 'char10', 'numc8', 'ZSD000_E_STATUS' for data elements)
                - 'description': Field description (optional, used for comments)
            description: Structure description text
            package_name: Package name
            transport: Transport request number

        Returns:
            dict with success status and object URL

        Raises:
            SAPValidationError: If parameters are invalid
            SAPConnectionError: If connection fails
            SAPADTError: If SAP API returns error

        Examples:
            # Simple structure with predefined types
            create_structure('ZSD000_S_TEST', [
                {'name': 'FIELD1', 'type': 'char10'},
                {'name': 'FIELD2', 'type': 'numc8'}
            ], 'Test structure', 'ZSD000')

            # Structure with data elements
            create_structure('ZSD000_S_STATUS', [
                {'name': 'STATUS', 'type': 'ZSD000_E_STATUS'}
            ], 'Status info', 'ZSD000')
        """
        # Validate inputs
        self._validate_object_name(name, 'Structure')
        self._validate_package_name(package_name)
        self._validate_structure_fields(fields)
        self._validate_transport(transport)

        # Ensure we have CSRF token
        if not self.csrf_token:
            self.fetch_csrf_token()

        # Build canonical DDL structure source: define structure NAME { field : abap.type; }
        # KÖK-NEDEN: create-POST'un blue:source'u SAP'de GÜVENİLMEZ (flaky) — bazen inline
        # source YOK SAYILIP shell (component_to_be_changed:abap.string) bırakır; aynı kod
        # bir objede çalışıp diğerinde shell bırakabilir. Bu yüzden create-POST'tan SONRA
        # source/main'e DETERMİNİSTİK ham PUT yapılır (set_object_source blue-DDIC'i sessizce
        # persist ETMEZ = false-OK → ham PUT şart).
        field_lines = []
        for field in fields:
            field_name = (field.get('name') or '').strip()
            field_desc = field.get('description', '')
            ddl_type = self._field_type_to_ddl(field.get('type', 'char10'))
            if field_desc:
                field_lines.append(f'  // {field_desc}')
            field_lines.append(f'  {field_name.lower()} : {ddl_type};')
        fields_source = '\n'.join(field_lines)

        _label = (description or '').replace("'", "''")
        ddl_source = (
            f"@EndUserText.label : '{_label}'\n"
            f"@AbapCatalog.enhancement.category : #NOT_EXTENSIBLE\n"
            f"define structure {name.lower()} {{\n"
            f"{fields_source}\n"
            f"}}"
        )

        # Build XML with blueSource format (shell create; source deterministik PUT ile yazılır)
        structure_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<blue:blueSource xmlns:blue="http://www.sap.com/wbobj/blue"
                  xmlns:adtcore="http://www.sap.com/adt/core"
                  adtcore:name="{name.upper()}"
                  adtcore:description="{description}"
                  adtcore:masterLanguage="{self.language}">
  <adtcore:packageRef adtcore:uri="/sap/bc/adt/packages/{_adt_seg(package_name)}"
                      adtcore:type="DEVC/K"
                      adtcore:name="{package_name.upper()}"/>
  <blue:source>{ddl_source}</blue:source>
</blue:blueSource>'''

        params = {}
        if transport:
            params['corrNr'] = transport

        # Use retry logic
        def do_request():
            # Rebuild headers inside the closure so CSRF-refresh retries pick up
            # the fresh token.
            headers = self._get_headers(
                'application/vnd.sap.adt.structures.v2+xml',
                'application/vnd.sap.adt.structures.v2+xml'
            )
            return self.session.post(
                f"{self.url}/sap/bc/adt/ddic/structures",
                headers=headers,
                data=structure_xml.encode('utf-8'),
                params=params,
                timeout=self.timeout_default
            )

        response = self._retry_request(do_request, f'Create structure {name}')

        object_url = f'/sap/bc/adt/ddic/structures/{_adt_seg(name)}'
        if response.status_code in [200, 201]:
            object_url = response.headers.get('Location', object_url)
        elif response.status_code == 405 and 'AlreadyExists' in response.text:
            pass  # zaten var → source'u yine deterministik PUT ile (yeniden) yaz
        else:
            raise SAPADTError(
                f"Failed to create structure {name}",
                status_code=response.status_code,
                response_text=response.text,
                endpoint='/sap/bc/adt/ddic/structures'
            )

        # DETERMİNİSTİK source yazımı — create-POST shell bırakmış olsa da düzeltir.
        src_url = f'/sap/bc/adt/ddic/structures/{_adt_seg(name)}'
        lock_handle = self.lock_object(src_url, transport=transport)
        try:
            put_params = {'lockHandle': lock_handle}
            if transport:
                put_params['corrNr'] = transport
            put_resp = self.session.put(
                f"{self.url}{src_url}/source/main",
                headers={
                    'X-CSRF-Token': self.csrf_token,
                    'Content-Type': 'text/plain; charset=utf-8',
                },
                params=put_params,
                data=ddl_source.encode('utf-8'),
                timeout=self.timeout_default,
            )
        finally:
            kilit_birakildi = False
            try:
                # Q359: dönüş okunur; False → uyarı + sonuçta lock_released=False.
                kilit_birakildi = self.unlock_object(src_url, lock_handle) is not False
            except Exception:
                kilit_birakildi = False
            if not kilit_birakildi:
                print(kilit_birakilamadi_uyarisi(name))

        if put_resp.status_code not in [200, 201]:
            raise SAPADTError(
                f"Structure {name} shell yaratıldı ama source PUT başarısız "
                f"(shell/placeholder riski — activate ETME)",
                status_code=put_resp.status_code,
                response_text=put_resp.text,
                endpoint=f'{src_url}/source/main'
            )

        return {
            'success': True,
            'object_url': object_url,
            'message': f'Structure {name} created + source deterministik PUT ile yazıldı',
            'lock_released': kilit_birakildi,   # Q359: False = kilit açık kalmış olabilir
        }

    def create_table(self, name, description, package_name, fields=None,
                     ref_structure=None, transport=None, table_category='TRANSP',
                     delivery_class='A', data_maintenance='RESTRICTED',
                     include_mandt=True):
        """Create a database table using blue source format with annotations

        Technical Settings (defaults - applied automatically by SAP):
            - Datenart (Data Class): APPL0
            - Größenkategorie (Size Category): 0
            - Pufferung (Buffering): nicht erlaubt (not allowed)
            - Protokollierung (Logging): ausgeschaltet (off)

        Args:
            name: Table name (e.g., 'ZSD000_T_CUSTOMER')
            description: Table description text
            package_name: Package name
            fields: List of field definitions (mutually exclusive with ref_structure)
                Each field is a dict with:
                - 'name': Field name
                - 'type': ABAP type (e.g., 'char10', 'numc8', or data element name)
                - 'key': True if this is a key field (default: False)
                - 'null': True if null allowed (default: False)
                - 'description': Field description (optional, for comments)
                Note: MANDT is auto-added as first key field unless include_mandt=False
            ref_structure: Name of existing structure to reference (optional)
                If provided, fields parameter is ignored
            transport: Transport request number
            table_category: Table type - 'TRANSP' (transparent), 'POOL', 'CLUSTER' (default: 'TRANSP')
            delivery_class: Delivery class (default: 'A')
                - 'A': Application table (master/transaction data)
                - 'C': Customizing table
                - 'L': Temporary data, delivered empty
                - 'G': Customizing table, protected against SAP update
                - 'E': Control table, SAP and customer have separate key areas
                - 'S': System table, maintained only by SAP
                - 'W': System table, contents transportable via own TR objects
            data_maintenance: Data Browser/Table View Editing (default: 'RESTRICTED')
                - 'ALLOWED': Display/Maintenance Allowed (space in SE11)
                - 'RESTRICTED': Display/Maintenance Allowed with Restrictions
                - 'NOT_ALLOWED': Display/Maintenance Not Allowed
                - 'LIMITED': Only Display, No Maintenance
            include_mandt: Auto-add MANDT as first key field (default: True)
                Set to False only for client-independent tables

        Returns:
            dict with success status and object URL

        Examples:
            # Table with direct field definitions (MANDT auto-added)
            create_table('ZSD000_T_CUSTOMER', 'Customer table', 'ZSD000',
                        fields=[
                            {'name': 'ID', 'type': 'char10', 'key': True},
                            {'name': 'NAME', 'type': 'char50'}
                        ],
                        transport='TRXXXXXX')

            # Table referencing existing structure (recommended)
            create_table('ZSD000_T_DATA', 'Data table', 'ZSD000',
                        ref_structure='ZSD000_S_CUSTOMER',
                        transport='TRXXXXXX')
        """
        # Validate inputs
        self._validate_object_name(name, 'Table')
        self._validate_package_name(package_name)
        self._validate_transport(transport)

        # Validate table parameters
        if fields and ref_structure:
            raise SAPValidationError(
                "Cannot specify both 'fields' and 'ref_structure'",
                field='fields'
            )

        if not fields and not ref_structure:
            raise SAPValidationError(
                "Must specify either 'fields' or 'ref_structure'",
                field='fields'
            )

        # Validate table category
        valid_categories = ['TRANSP', 'POOL', 'CLUSTER', 'VIEW']
        if table_category.upper() not in valid_categories:
            raise SAPValidationError(
                f"Invalid table_category '{table_category}'. Valid: {', '.join(valid_categories)}",
                field='table_category',
                value=table_category
            )

        # Validate delivery class
        valid_delivery = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'K', 'L', 'P', 'R', 'S', 'W']
        if delivery_class.upper() not in valid_delivery:
            raise SAPValidationError(
                f"Invalid delivery_class '{delivery_class}'. Valid: {', '.join(valid_delivery)}",
                field='delivery_class',
                value=delivery_class
            )

        # Validate data maintenance
        valid_maintenance = ['ALLOWED', 'RESTRICTED', 'NOT_ALLOWED', 'LIMITED']
        if data_maintenance.upper() not in valid_maintenance:
            raise SAPValidationError(
                f"Invalid data_maintenance '{data_maintenance}'. Valid: {', '.join(valid_maintenance)}",
                field='data_maintenance',
                value=data_maintenance
            )

        # Map table category to annotation format
        category_map = {
            'TRANSP': 'TRANSPARENT',
            'TRANSPARENT': 'TRANSPARENT',
            'POOL': 'POOL',
            'CLUSTER': 'CLUSTER',
            'VIEW': 'VIEW'
        }
        table_category_annotation = category_map.get(table_category.upper(), 'TRANSPARENT')

        # Ensure we have CSRF token
        if not self.csrf_token:
            self.fetch_csrf_token()

        if ref_structure:
            # Validate structure name format
            self._validate_object_name(ref_structure, 'Referenced Structure', referans=True)   # G6
            # Reference mode: use include structure syntax
            fields_source = f'  include {ref_structure.upper()};'
        else:
            # Direct field definitions
            # Auto-add MANDT as first key field if include_mandt=True
            if include_mandt:
                has_mandt = any(f.get('name', '').upper() == 'MANDT' for f in fields)
                if not has_mandt:
                    fields = [{'name': 'MANDT', 'type': 'mandt', 'key': True}] + list(fields)

            field_lines = []
            for field in fields:
                field_name = field.get('name', '')
                field_type = field.get('type', 'char10')
                is_key = field.get('key', False)
                is_null = field.get('null', False)
                field_desc = field.get('description', '')

                # Add comment if description provided
                if field_desc:
                    field_lines.append(f'  "// {field_desc}')

                # Build field definition
                key_part = 'key ' if is_key else ''
                null_part = 'not null' if not is_null else ''
                null_part = f' {null_part}' if null_part else ''

                field_lines.append(f'  {key_part}{field_name}: {field_type}{null_part};')

            fields_source = '\n'.join(field_lines)

        # Build DDL source with annotations
        ddl_source = f'''@EndUserText.label : '{description}'
@AbapCatalog.tableCategory : #{table_category_annotation}
@AbapCatalog.deliveryClass : #{delivery_class.upper()}
@AbapCatalog.dataMaintenance : #{data_maintenance.upper()}
define table {name.lower()} {{
{fields_source}
}}'''

        # Build XML with blueSource format
        # IMPORTANT: adtcore:type="TABL/DT" is required to create a database table
        # Without it, SAP creates a structure (TABL/DS) instead
        table_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<blue:blueSource xmlns:blue="http://www.sap.com/wbobj/blue"
                  xmlns:adtcore="http://www.sap.com/adt/core"
                  adtcore:name="{name.upper()}"
                  adtcore:type="TABL/DT"
                  adtcore:description="{description}"
                  adtcore:masterLanguage="{self.language}">
  <adtcore:packageRef adtcore:uri="/sap/bc/adt/packages/{_adt_seg(package_name)}"
                      adtcore:type="DEVC/K"
                      adtcore:name="{package_name.upper()}"/>
  <blue:source>{ddl_source}</blue:source>
</blue:blueSource>'''

        params = {}
        if transport:
            params['corrNr'] = transport

        def make_request():
            # #411 (2026-11-08): header'lar closure İÇİNDE kurulur. Eskiden dışarıda bir
            # kez kuruluyordu ⇒ `_retry_request` CSRF reddinde token'ı tazelese de tekrar
            # isteği ESKİ token'la gidiyordu (kardeş DTEL/domain/yapı/CDS yolları zaten
            # closure içinde kuruyordu; tablo tek istisnaydı).
            headers = self._get_headers(
                'application/vnd.sap.adt.tables.v2+xml',
                'application/vnd.sap.adt.tables.v2+xml'
            )
            return self.session.post(
                f"{self.url}/sap/bc/adt/ddic/tables",
                headers=headers,
                data=table_xml.encode('utf-8'),
                params=params,
                timeout=self.timeout_default
            )

        response = self._retry_request(make_request, operation=f'create table {name}')

        if response.status_code in [200, 201]:
            object_url = response.headers.get('Location', f'/sap/bc/adt/ddic/tables/{_adt_seg(name)}')
            return {
                'success': True,
                'object_url': object_url,
                'message': f'Table {name} created successfully'
            }
        else:
            raise SAPADTError(
                f"Failed to create table {name}",
                status_code=response.status_code,
                response_text=response.text,
                endpoint='/sap/bc/adt/ddic/tables'
            )

    def _validate_cds_source(self, cds_source):
        """Validate CDS source code

        Args:
            cds_source: CDS DDL source code

        Raises:
            SAPValidationError: If CDS source is invalid
        """
        if not cds_source or not isinstance(cds_source, str):
            raise SAPValidationError(
                "CDS source code must be a non-empty string",
                field='cds_source'
            )

        # ── Q277 (2026-09-13): ALT-DİZE değil SÖZCÜK DİZİSİ ─────────────────────
        # ESKİ KUSUR: `'SELECT FROM' in cds_upper` + `'DEFINE VIEW'|'VIEW ENTITY' in ...`.
        # (a) CDS dilbilgisinde `select` ile `from` arasına `distinct` girer ⇒ geçerli
        #     `as select distinct from` ASLA eşleşmiyordu (tüketici korpusunda 7 dosya).
        # (b) `define [root] abstract entity` tanımı gereği SELECT taşımaz (54 dosya).
        # (c) Arama yorum/string ayırt etmiyordu ⇒ yorumunda "select … from" geçen bozuk
        #     kaynak 1. kontrolü GEÇİYORDU (korpusta ölçülmüş örnek: bir table function).
        # Mesaj "kaynağını düzelt" diyordu, oysa kaynak doğruydu ⇒ çalışan CDS'i bozmaya
        # davet (`distinct`i silmek / abstract entity'ye sahte select eklemek).
        # KABUL KÜMESİ KORPUS KANITLIDIR (kanıtsız genişletme YOK): view · view entity ·
        # root view entity (select [distinct] from | projection on) · [root] abstract entity.
        # `transient view entity` (analitik sorgu) korpusta YOK ama ESKİ kapı onu kabul
        # ediyordu (`VIEW ENTITY` + `PROJECTION ON` alt-dizeleri) ⇒ KORUNUR; reddetmek
        # geçerli bir biçimde yeni bir yanlış-red üretirdi (fixture B9 çapası).
        # BİLİNÇLİ RED (doğru mesajla, "düzelt" demeden): table function (AMDP sınıfı ister,
        # bu araçla yaratılması ölçülmedi — lider kararı 2026-09-13) · diğer tanım türleri.
        # ── #410 (2026-11-08, ⚠GEVŞETME, kullanıcı onaylı): `define [root] custom entity`
        # [`with parameters <liste>`] `{ ... }` KABUL. Eski ret dalının gerekçesi ("korpusta
        # örnek yok") tüketici korpusu içindi; bir S/4HANA geliştirme sisteminde ölçüldü:
        # DDDDLSRC SOURCE_TYPE='Q' 1.137 aktif custom entity (177 root, 72 with parameters).
        # Nesne tipi view/abstract ile aynı (DDLS/DF, tür kaynaktan çıkar). Gövde kuralı
        # abstract entity'ninkiyle aynıdır (select/projection ARANMAZ — veri sorgu
        # sınıfından gelir); tek fark başlıktan sonra isteğe bağlı parametre listesi.
        # ⛔ abstract entity dalı DEĞİŞMEDİ (onun `with parameters` biçimi hâlâ RED; ayrı
        # karar). Canlı yaratma/aktivasyon reçetesi: playbook/adt-rap.md (ölçülünce).

        def _parametre_sonrasi_eleman_listesi(govde):
            # Custom entity: başlık adından sonra ya hemen `{` ya da
            # `with parameters <liste>` ve ardından `{` gelmeli. Parametre listesinde
            # annotation değeri `{...}` / `[...]` olabilir (`@X: { a: 1 }`) — `:`'dan
            # hemen sonra gelen `{` ve parantez/köşeli içindekiler eleman listesi
            # SAYILMAZ. Liste `as`/`returns`/`implemented` taşırsa (view / table function
            # karışımı) RED. Sınır: bu bir dilbilgisi ayrıştırıcısı DEĞİL, akıl sağlığı
            # kapısıdır — kesin hüküm SAP aktivasyonundadır.
            if re.match(r'\s*\{', govde):
                return True
            pm = re.match(r'\s*with\s+parameters\b', govde, re.IGNORECASE)
            if not pm:
                return False
            derinlik, onceki = 0, ''
            for i in range(pm.end(), len(govde)):
                c = govde[i]
                if c in '([':
                    derinlik += 1
                elif c in ')]':
                    derinlik -= 1
                elif c == '{':
                    if derinlik == 0 and onceki != ':':
                        liste = govde[pm.end():i]
                        return (':' in liste and not re.search(
                            r'\b(?:as|returns|implemented)\b', liste, re.IGNORECASE))
                    derinlik += 1
                elif c == '}':
                    derinlik -= 1
                if not c.isspace():
                    onceki = c
            return False

        # Ayıklayıcı modül düzeyinde TEK kopya (`cds_kod_metni`; #410 K3 — populate_cds_views
        # başlık tespiti de aynı fonksiyonu kullanır).
        _kod_metni = cds_kod_metni

        kod = _kod_metni(cds_source)
        bicimler = ("define view <name> / define [root|transient] view entity <name> "
                    "(as select [distinct] from | as projection on) · "
                    "define [root] abstract entity <name> { ... } · "
                    "define [root] custom entity <name> [with parameters ...] { ... }")
        baslik = re.search(
            r'\bdefine\s+((?:root\s+|transient\s+)?view\s+entity|view|(?:root\s+)?abstract\s+entity'
            r'|table\s+function|(?:root\s+)?custom\s+entity)\s+([A-Za-z_/][\w/]*)',
            kod, re.IGNORECASE)
        if not baslik:
            raise SAPValidationError(
                "CDS source has no recognized definition header in code (comments and "
                f"string literals are ignored). Recognized forms: {bicimler}. If the "
                "source is valid CDS of another kind, this tool does not create it - "
                "do NOT rewrite a valid source to satisfy this check; report it.",
                field='cds_source'
            )
        tur = ' '.join(baslik.group(1).lower().split())
        govde = kod[baslik.end():]
        if tur == 'table function':
            raise SAPValidationError(
                "CDS table function is not created by this tool (it needs its AMDP "
                "class; creation via this path is unmeasured). No measured creation "
                "recipe exists in the playbook (activation gotchas: "
                "playbook/checklists/bug-checklist-backend.md BE-28). The source is not "
                "necessarily wrong - do NOT rewrite it; report it.",
                field='cds_source'
            )
        if tur.endswith('custom entity'):
            if not _parametre_sonrasi_eleman_listesi(govde):
                raise SAPValidationError(
                    f"CDS '{tur}' must be followed (after an optional 'with parameters ...' "
                    "list) by its element list '{ ... }' (a custom entity has no "
                    "select/projection; its data comes from the query class).",
                    field='cds_source'
                )
            return
        if tur.endswith('abstract entity'):
            if not re.match(r'\s*\{', govde):
                raise SAPValidationError(
                    f"CDS '{tur}' must be followed by its element list '{{ ... }}' "
                    "(an abstract entity has no select/projection).",
                    field='cds_source'
                )
            return
        # view / [root] view entity
        if not re.search(r'\bas\s+(?:select\s+(?:distinct\s+)?from|projection\s+on)\b',
                         govde, re.IGNORECASE):
            raise SAPValidationError(
                f"CDS '{tur}' has no 'as select [distinct] from' or 'as projection on' "
                "clause in code (comments and string literals are ignored).",
                field='cds_source'
            )

    def create_cds_view(self, name, cds_source, description, package_name, transport=None):
        """Create a CDS (Core Data Services) view using DDL source

        Args:
            name: CDS view name (e.g., 'ZSD000_C_CUSTOMER')
            cds_source: CDS DDL source code (SQL-like syntax with annotations)
            description: View description text
            package_name: Package name
            transport: Transport request number

        Returns:
            dict with success status and object URL

        Examples:
            Simple CDS view:
            ```python
            cds_source = '''@AbapCatalog.sqlViewName: 'ZSD000_C_CUSTOMER'
            @AccessControl.authorizationCheck: #CHECK

            define view ZSD000_C_CUSTOMER as
            select from zai_t_customer
            {
              key customer_id,
              customer_name,
              status
            }'''
            ```

            CDS view with WHERE clause:
            ```python
            cds_source = '''@AbapCatalog.sqlViewName: 'ZSD000_C_ACTIVE'
            @EndUserText.label: 'Active Customers'

            define view ZSD000_C_ACTIVE as
            select from zai_t_customer
            {
              key customer_id,
              customer_name
            }
            where status = 'A'
            '''
            ```
        """
        # Validate inputs
        self._validate_object_name(name, 'CDS View')
        self._validate_package_name(package_name)
        self._validate_transport(transport)
        self._validate_cds_source(cds_source)

        # Ensure we have CSRF token
        if not self.csrf_token:
            self.fetch_csrf_token()

        # Build XML with DDL source format
        cds_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<ddl:ddlSource xmlns:ddl="http://www.sap.com/adt/ddic/ddlsources"
                 xmlns:adtcore="http://www.sap.com/adt/core"
                 adtcore:name="{name.upper()}"
                 adtcore:description="{description}"
                 adtcore:masterLanguage="{self.language}">
  <adtcore:packageRef adtcore:uri="/sap/bc/adt/packages/{_adt_seg(package_name)}"
                      adtcore:type="DEVC/K"
                      adtcore:name="{package_name.upper()}"/>
  <ddl:sourceMainArtifact>
    <ddl:artifactType>ddlSource</ddl:artifactType>
    <ddl:source>{html.escape(cds_source, quote=False)}</ddl:source>
  </ddl:sourceMainArtifact>
</ddl:ddlSource>'''

        params = {}
        if transport:
            params['corrNr'] = transport

        def make_request():
            # Rebuild headers inside the closure so CSRF force-refresh on retry
            # picks up the FRESH token (self.csrf_token). Eskiden headers dış
            # kapsamda 1 kez kuruluyordu → her retry AYNI bayat token'ı yolluyordu
            # → 3x 403 patinaj (spike vakası). Fix 3.
            headers = self._get_headers(
                'application/vnd.sap.adt.ddlSource+xml',
                'application/vnd.sap.adt.ddlSource+xml'
            )
            return self.session.post(
                f"{self.url}/sap/bc/adt/ddic/ddl/sources",
                headers=headers,
                data=cds_xml.encode('utf-8'),
                params=params,
                timeout=self.timeout_default
            )

        response = self._retry_request(make_request, operation=f'create CDS view {name}')

        if response.status_code in [200, 201]:
            object_url = response.headers.get('Location', f'/sap/bc/adt/ddic/ddl/sources/{_adt_seg(name)}')
            return {
                'success': True,
                'object_url': object_url,
                'message': f'CDS view {name} created successfully'
            }
        if response.status_code == 405 and 'AlreadyExists' in response.text:
            object_url = f'/sap/bc/adt/ddic/ddl/sources/{_adt_seg(name)}'
            return {
                'success': True,
                'object_url': object_url,
                'message': f'CDS view {name} already exists'
            }
        else:
            raise SAPADTError(
                f"Failed to create CDS view {name}",
                status_code=response.status_code,
                response_text=response.text,
                endpoint='/sap/bc/adt/ddic/ddl/sources'
            )

    def get_ddic_object(self, object_type, name):
        """Get DDIC object XML

        Args:
            object_type: Type ('dataelement', 'domain', 'table', 'structure', 'tabletype')
            name: Object name

        Returns:
            XML string
        """
        type_map = {
            'dataelement': ('application/vnd.sap.adt.dataelements.v2+xml', 'dataelements'),
            'domain': ('application/vnd.sap.adt.domains.v2+xml', 'domains'),
            'table': ('application/vnd.sap.adt.tables.v2+xml', 'tables'),
            'structure': ('application/vnd.sap.adt.structures.v2+xml', 'structures'),
            'tabletype': ('application/vnd.sap.adt.tabletype.v1+xml', 'tabletypes')
        }

        if object_type not in type_map:
            raise ValueError(f"Unsupported DDIC object type: {object_type}")

        accept_type, endpoint = type_map[object_type]
        headers = self._get_headers(accept_type)

        response = self.session.get(
            f"{self.url}/sap/bc/adt/ddic/{endpoint}/{_adt_seg(name)}",
            headers=headers,
            timeout=self.timeout_short
        )

        if response.status_code == 200:
            return response.text
        else:
            raise SAPADTError(
                f"Failed to get {object_type}",
                status_code=response.status_code,
                response_text=response.text[:500]
            )

    def create_type_group(self, name, types_and_constants, description, package_name, transport=None):
        """Create a Type Group (TYPE)

        Type groups are legacy ABAP constructs for defining reusable types and constants.
        They use the TYPE-POOLS statement.

        Args:
            name: Type group name (e.g., 'ZSD000_TYPES')
            types_and_constants: ABAP source code containing TYPES and CONSTANTS definitions
                               (should NOT include 'type-pool' statement - that's added automatically)
            description: Short description
            package_name: Development class/package
            transport: Transport request (optional)

        Returns:
            dict with success status and object URL

        Example:
            types_consts = '''
types:
  zai_status_type type c length 1.

constants:
  zai_status_active type zai_status_type value 'A',
  zai_status_inactive type zai_status_type value 'I'.
'''
            create_type_group('ZSD000_TYPES', types_consts, 'ZSD000 Type Definitions', 'ZSD000', 'NPLK900002')
        """
        # ADR 0005-A ad kapısı (B119) — ağ isteğinden ÖNCE; karar tek kaynakta (`_ad_kapisi`).
        _ad_kapisi(name)
        if not transport:
            raise ValueError("Transport request is required for type group creation")

        # Build the ABAP source code
        # Type groups must start with 'type-pool name.'
        source_code = f"type-pool {name.lower()} .\n\n"
        source_code += f"************************************************************************\n"
        source_code += f"* {description}\n"
        source_code += f"************************************************************************\n\n"
        source_code += types_and_constants.strip()

        # Type groups use atypgr:abapTypeGroup namespace format
        # The source code is uploaded separately
        typegroup_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<atypgr:abapTypeGroup xmlns:atypgr="http://www.sap.com/adt/ddic/typegroups"
                       xmlns:adtcore="http://www.sap.com/adt/core"
                       adtcore:name="{name.upper()}"
                       adtcore:description="{description}"
                       adtcore:masterLanguage="{self.language}">
  <adtcore:packageRef adtcore:uri="/sap/bc/adt/packages/{_adt_seg(package_name)}"
                      adtcore:type="DEVC/K"
                      adtcore:name="{package_name.upper()}"/>
</atypgr:abapTypeGroup>'''

        self.fetch_csrf_token()

        headers = self._get_headers(
            accept_type="application/vnd.sap.adt.ddic.typegroups.v2+xml",
            content_type="application/vnd.sap.adt.ddic.typegroups.v2+xml"
        )

        params = {}
        if transport:
            params['corrNr'] = transport

        # Create type group metadata first
        response = self.session.post(
            f"{self.url}/sap/bc/adt/ddic/typegroups",
            headers=headers,
            data=typegroup_xml.encode('utf-8'),
            params=params,
            timeout=self.timeout_default
        )

        if response.status_code not in [200, 201]:
            if response.status_code == 403 and 'already exists' in response.text.lower():
                object_url = f'/sap/bc/adt/ddic/typegroups/{_adt_seg(name)}'
                return {
                    'success': True,
                    'object_url': object_url,
                    'message': f'Type group {name} already exists'
                }
            raise SAPADTError(
                f"Failed to create type group {name}",
                status_code=response.status_code,
                response_text=response.text,
                endpoint='/sap/bc/adt/ddic/typegroups'
            )

        # Now upload the source code
        # The URL is constructed from the type group name (lowercase)
        object_url = f'/sap/bc/adt/ddic/typegroups/{_adt_seg(name)}'
        source_url = f"{self.url}{object_url}/source/main"

        source_headers = self._get_headers(
            accept_type="text/plain",
            content_type="text/plain"
        )

        source_response = self.session.put(
            source_url,
            headers=source_headers,
            data=source_code.encode('utf-8'),
            timeout=self.timeout_default
        )

        if source_response.status_code not in [200, 201, 204]:
            raise SAPADTError(
                f"Failed to upload source code",
                status_code=source_response.status_code,
                response_text=source_response.text[:500]
            )

        return {
            'success': True,
            'object_url': object_url,
            'message': f'Type group {name} created successfully'
        }

    def create_function_group(self, name, description, package_name, transport=None):
        """Create a Function Group (FUGR)

        Function groups are containers for function modules. A function group must
        exist before creating function modules within it.

        Args:
            name: Function group name (e.g., 'ZSD000_FG_CUSTOMER')
            description: Short description
            package_name: Development class/package
            transport: Transport request (optional)

        Returns:
            dict with success status and object URL

        Example:
            create_function_group('ZSD000_FG_CUSTOMER', 'Customer Function Modules', 'ZSD000', 'TRXXXXXX')
        """
        # ADR 0005-A ad kapısı (B119) — ağ isteğinden ÖNCE; karar tek kaynakta (`_ad_kapisi`).
        _ad_kapisi(name, 'functiongroup')
        if not transport:
            raise ValueError("Transport request is required for function group creation")

        fugr_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<group:abapFunctionGroup xmlns:group="http://www.sap.com/adt/functions/groups"
                         xmlns:adtcore="http://www.sap.com/adt/core"
                         adtcore:name="{name.upper()}"
                         adtcore:description="{description}"
                         adtcore:masterLanguage="{self.language}">
  <adtcore:packageRef adtcore:uri="/sap/bc/adt/packages/{_adt_seg(package_name)}"
                      adtcore:type="DEVC/K"
                      adtcore:name="{package_name.upper()}"/>
</group:abapFunctionGroup>'''

        headers = self._get_headers(
            accept_type="application/vnd.sap.adt.functions.groups.v2+xml",
            content_type="application/vnd.sap.adt.functions.groups.v2+xml"
        )

        params = {}
        if transport:
            params['corrNr'] = transport

        # Use CSRF-retry wrapper: a stale/expired CSRF token returns 403 and was
        # the observed root cause of FG/FM creation failures (deferred-trigger C1).
        response = self._request_with_csrf_retry(
            'post',
            f"{self.url}/sap/bc/adt/functions/groups",
            headers=headers,
            data=fugr_xml.encode('utf-8'),
            params=params,
            timeout=self.timeout_default
        )

        if response.status_code in [200, 201]:
            object_url = f'/sap/bc/adt/functions/groups/{_adt_seg(name)}'
            return {
                'success': True,
                'object_url': object_url,
                'message': f'Function group {name} created successfully'
            }
        if response.status_code == 405 and 'AlreadyExists' in response.text:
            object_url = f'/sap/bc/adt/functions/groups/{_adt_seg(name)}'
            return {
                'success': True,
                'object_url': object_url,
                'message': f'Function group {name} already exists'
            }
        raise SAPADTError(
            f"Failed to create function group {name}",
            status_code=response.status_code,
            response_text=response.text,
            endpoint='/sap/bc/adt/functions/groups'
        )

    def create_function_module(self, name, function_group, description, import_params=None,
                              export_params=None, changing_params=None, tables=None,
                              exceptions=None, transport=None):
        """Create a Function Module shell within a Function Group.

        Notes (verified live on <SYSTEM_ID>, ADR 0005 / C1):
          * The ADT create endpoint accepts ONLY name + description + masterLanguage.
            Adding ``fmodule:processingType`` as a create attribute is rejected with
            HTTP 400 "Unexpected Case in Branch" — so RFC-enabling ('Remote-Enabled
            Module') is NOT a create attribute; it is a one-time SE37 toggle.
          * The interface (IMPORTING/EXPORTING/CHANGING/TABLES/EXCEPTIONS) IS set via
            source push — but as INLINE ABAP clauses after the FUNCTION line, NOT the
            SE37-style *" comment block (which ADT rejects). So the full flow is:
            create shell (here) -> push full source incl. inline signature via
            set_function_module_source() -> activate. (ZSD001_FM_SO_CREATE pattern.)

        Args:
            name: Function module name (e.g., 'ZSD000_GET_CUSTOMER')
            function_group: Parent function group name (must exist)
            description: Short description
            import_params/export_params/changing_params/tables/exceptions: reserved
                (signature is written as inline clauses in the pushed source).
            transport: Transport request (required for Z objects)

        Returns:
            dict with success status and object URL
        """
        # ADR 0005-A ad kapısı (B119) — ağ isteğinden ÖNCE; karar tek kaynakta (`_ad_kapisi`). FM VE grubu: standart gruba FM eklemek de standart nesne değişikliğidir.
        _ad_kapisi(function_group, 'functiongroup')
        _ad_kapisi(name, 'function')
        if not transport:
            raise ValueError("Transport request is required for function module creation")

        # ADR 0005 D: Z objects must carry masterLanguage so SAP stores the short text
        # under the TR login language (not the EN default).  No processingType here —
        # it is rejected at create time (see docstring); RFC-enable is a SE37 step.
        fm_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<fmodule:abapFunctionModule xmlns:fmodule="http://www.sap.com/adt/functions/fmodules"
                            xmlns:adtcore="http://www.sap.com/adt/core"
                            adtcore:name="{name.upper()}"
                            adtcore:description="{description}"
                            adtcore:masterLanguage="{self.language}">
</fmodule:abapFunctionModule>'''

        headers = self._get_headers(
            accept_type="application/vnd.sap.adt.functions.fmodules.v2+xml",
            content_type="application/vnd.sap.adt.functions.fmodules+xml"
        )

        params = {}
        if transport:
            params['corrNr'] = transport

        # CSRF-retry wrapper: stale CSRF token -> 403 was the FM-create root cause.
        response = self._request_with_csrf_retry(
            'post',
            f"{self.url}/sap/bc/adt/functions/groups/{_adt_seg(function_group)}/fmodules",
            headers=headers,
            data=fm_xml.encode('utf-8'),
            params=params,
            timeout=self.timeout_default
        )

        object_url = f'/sap/bc/adt/functions/groups/{_adt_seg(function_group)}/fmodules/{_adt_seg(name)}'

        if response.status_code in [200, 201]:
            return {
                'success': True,
                'object_url': object_url,
                'message': f'Function module {name} created (shell; push full source incl. '
                           f'inline signature via set_function_module_source, then activate)'
            }
        # Already-exists is reported as 405 (AlreadyExists) on some releases and as
        # 400 ExceptionResourceAlreadyExists on this system — treat both as idempotent.
        already = (
            (response.status_code == 405 and 'AlreadyExists' in response.text) or
            (response.status_code == 400 and 'AlreadyExists' in response.text)
        )
        if already:
            return {
                'success': True,
                'object_url': object_url,
                'message': f'Function module {name} already exists'
            }
        raise SAPADTError(
            f"Failed to create function module {name}",
            status_code=response.status_code,
            response_text=response.text[:500],
            endpoint=f'/sap/bc/adt/functions/groups/{_adt_seg(function_group)}/fmodules'
        )

    def set_function_module_source(self, name, function_group, source_code,
                                   transport=None, activate=False):
        """Push the full source of a function module and (optionally) activate it.

        Uses the proven FM push pattern (playbook adt-foundation.md §3.2): a tight
        stateful LOCK -> PUT /source/main -> activate -> UNLOCK in ONE session with a
        single CSRF token.  The generic set_object_source() is NOT used here — its
        ETag pre-fetch + 4 transport-approach retries break the stateful lock and the
        PUT fails with 423 InvalidLockHandle (verified live 2026-06-02).

        Args:
            name: Function module name
            function_group: Parent function group name
            source_code: Full FUNCTION ... ENDFUNCTION source. The interface MUST be
                written as inline ABAP clauses (IMPORTING/EXPORTING/CHANGING/TABLES/
                EXCEPTIONS) directly after the FUNCTION line — NOT as the SE37-style
                *" comment block, which ADT rejects ("Parameter comment blocks are not
                allowed"). The signature is set from these inline clauses on push, so
                no SE37 signature step is needed. (Verified: ZSD001_FM_SO_CREATE.)
                NOTE: RFC-enabling ('Remote-Enabled Module') is a separate one-time
                SE37 toggle — it is NOT an ADT create attribute.
            transport: Transport request. Pass the K-type WORKBENCH REQUEST, not an
                S-type task. The value is only a HINT: the LOCK response's CORRNR is
                authoritative and is what the PUT uses (2026-09-03, Q215). A mismatch
                is reported with [WARN]; a FOREIGN transport (IS_LINK_UP='X') aborts
                before the PUT. Empty CORRNR is not an error — the requested value is
                used and the fact that it was NOT verified is printed.
            activate: When True, activate the function module after the push

        Returns:
            dict with success status, object_url and (if activated) activation result
        """
        # ADR 0005-A ad kapısı (B119) — ağ isteğinden ÖNCE; karar tek kaynakta (`_ad_kapisi`). FM VE grubu (kilit bu metotta ham POST ile alınır, lock_object'e uğramaz).
        _ad_kapisi(function_group, 'functiongroup')
        _ad_kapisi(name, 'function')
        fg = _adt_seg(function_group)
        fm = _adt_seg(name)
        fm_url = f'/sap/bc/adt/functions/groups/{fg}/fmodules/{fm}'
        base = f"{self.url}{fm_url}"

        # Stateful session so the lock survives across LOCK -> PUT in the same session.
        prev_sessiontype = self.session.headers.get('X-sap-adt-sessiontype')
        self.session.headers['X-sap-adt-sessiontype'] = 'stateful'
        self.fetch_csrf_token(force_refresh=True)
        csrf = self.csrf_token

        lock_handle = None
        try:
            lock = self.session.post(
                base,
                params={'_action': 'LOCK', 'accessMode': 'MODIFY'},
                headers={'X-CSRF-Token': csrf,
                         'Content-Type': 'application/vnd.sap.as+xml',
                         'Accept': 'application/vnd.sap.adt.lock.v1+xml',
                         'X-sap-adt-corrNr': transport or ''},
                data='', timeout=self.timeout_default)
            if lock.status_code != 200:
                raise SAPADTError(f"FM lock failed for {name}",
                                  status_code=lock.status_code,
                                  response_text=lock.text[:500], endpoint=fm_url)
            lock_handle = next(
                (e.text for e in ET.fromstring(lock.text).iter()
                 if e.tag.endswith('LOCK_HANDLE')), None)
            if not lock_handle:
                raise SAPADTError(f"FM lock returned no handle for {name}",
                                  status_code=lock.status_code,
                                  response_text=lock.text[:500], endpoint=fm_url)

            # ── CORRNR OTORİTEDİR (Q215, 2026-09-03) ─────────────────────────────
            # Bu yol LOCK yanıtından YALNIZ `LOCK_HANDLE` okuyor, `CORRNR`'ı görmezden
            # gelip PUT'a çağıranın verdiği transport'u yolluyordu. Ölçülmüş sonuç
            # (2026-08-30, bir FM imza push'u, kontrol deneyli): S-tipi GÖREV numarasıyla
            # PUT → `500 / CTS_WBO_API 020` ("nesne … talebinde bloke edildi"); **birebir
            # aynı bayt** ikinci denemede de aynı 500 (içerikten bağımsız); LOCK yanıtındaki
            # `CORRNR` (K-tipi istek) ile PUT → **200**.
            # Aynı ders bu depoda iki yerde ZATEN uygulanmıştı — `populate_tables.py:395-405`
            # (9/9 görev → `CTS_WBO_API 020`; 9/9 istek → geçti) ve 2026-08-09'da
            # `push_textpool.py` + `sap_set_object_description.py` (`_last_lock_effective_
            # transport or args.transport`). FM helper'ı o süpürmenin ATLADIĞI üyeydi.
            #
            # ⚠ GEVŞETME SINIRI — bu blok tek başına bir KURTARMA açar (dün sert düşen
            # PUT bugün yürür), o yüzden yanına bir KAPI konuldu: `IS_LINK_UP='X'`
            # (obje BAŞKA geliştiricinin transport'unda, bizim orada görevimiz yok) →
            # PUT HİÇ ATILMAZ. Bugün bu yolda böyle bir kontrol HİÇ yoktu; sınıf yolunun
            # (`_verify_and_return_lock`) yabancı-transport fail-fast'iyle simetri kuruldu.
            # ⚠ BOŞ `CORRNR` HATA DEĞİLDİR (2026-08-09 kararı, DDLS/DTEL/DOMA aileleri):
            # istenen transport'la devam edilir, ama GÖRÜNÜR bir uyarı bırakılır.
            # ⚠ DOĞRULANAMADI: FM lock yanıtının `IS_LINK_UP` alanını CANLI ölçmedik;
            # alan yoksa değer boş kalır ⇒ kapı ateşlemez (fail-open, sınıf yoluyla aynı).
            corrnr_actual = self._extract_lock_xml_field(lock, 'CORRNR')
            is_link_up = self._extract_lock_xml_field(lock, 'IS_LINK_UP')
            self._last_lock_corrnr = corrnr_actual
            self._last_lock_is_link_up = is_link_up
            self._last_lock_effective_transport = corrnr_actual or transport

            uyusmazlik = bool(corrnr_actual and transport
                              and corrnr_actual.upper() != transport.upper())
            if uyusmazlik and is_link_up == 'X':
                raise SAPADTError(
                    f"FM {name}: object is recorded in FOREIGN transport {corrnr_actual} "
                    f"(IS_LINK_UP=X) but {transport} was requested — PUT NOT attempted.\n"
                    f"That transport belongs to another developer (you have no task in it); "
                    f"writing into it would inject your changes without the owner's knowledge.\n"
                    f"Fix: coordinate with the owner (SE01/SE09) or push with a transport "
                    f"of your own. [ACTION REQUIRED] Do NOT retry automatically.",
                    status_code=409, response_text=lock.text[:500], endpoint=fm_url)
            if uyusmazlik:
                print(f"      [WARN] İSTENEN TRANSPORT KABUL EDİLMEDİ: {transport} "
                      f"— SAP CORRNR={corrnr_actual} (PUT bununla yapılacak).")
                print(f"      [WARN] Tipik sebep: araca GÖREV (S) numarası verildi; "
                      f"CORRNR daima K-tipi İSTEĞİ döner. Araca İSTEK verilir.")
                print(f"      [WARN] Bu bir DÜZELTMEDİR — girdinin doğru olduğunun "
                      f"kanıtı DEĞİLDİR (brifi/`.rules.md`'yi düzelt).")
            elif not corrnr_actual and transport:
                print(f"      [WARN] FM {name}: lock yanıtında CORRNR YOK "
                      f"→ istenen transport kullanılıyor ({transport}), DOĞRULANMADI.")
            etkin_transport = corrnr_actual or transport

            put = self.session.put(
                base + '/source/main',
                params={'lockHandle': lock_handle, 'corrNr': etkin_transport},
                headers={'X-CSRF-Token': csrf,
                         'Content-Type': 'text/plain; charset=utf-8'},
                data=source_code.encode('utf-8'), timeout=self.timeout_default)
            if put.status_code not in (200, 201):
                raise SAPADTError(f"FM source push failed for {name}",
                                  status_code=put.status_code,
                                  response_text=put.text[:500],
                                  endpoint=fm_url + '/source/main')
        finally:
            if lock_handle:
                try:
                    self.session.post(base, params={'_action': 'UNLOCK',
                                                    'lockHandle': lock_handle},
                                      headers={'X-CSRF-Token': csrf},
                                      timeout=self.timeout_short)
                except Exception:
                    pass
            # Restore prior session type.
            if prev_sessiontype is None:
                self.session.headers.pop('X-sap-adt-sessiontype', None)
            else:
                self.session.headers['X-sap-adt-sessiontype'] = prev_sessiontype

        out = {'success': True, 'object_url': fm_url,
               'message': f'Function module {name} source pushed'}

        # Activate via activate_object() — its CSRF-retry handles the fresh-token
        # requirement (the in-session token 403s on the activation endpoint).
        if activate:
            out['activation'] = self.activate_object(name.upper(), fm_url)
            act = out['activation']
            # Q188 (2026-09-13): hukum `activate_object`'in (kanonik) `success`'inden gelir;
            # anahtar YOKSA ya da sonuc dict DEGILSE "aktive edildi" VARSAYILMAZ
            # (eski: `act.get('success', True)` / dict-disi -> True = fail-open).
            out['success'] = isinstance(act, dict) and act.get('success') is True

        return out

    def where_used(self, object_url):
        """Find where an object is used (Where-Used List)

        Args:
            object_url: Object URL (e.g., '/sap/bc/adt/oo/classes/zcl_my_class')

        Returns:
            list of dicts with 'name', 'type', 'uri', 'description'
        """
        headers = self._get_headers('application/*')
        headers['Content-Type'] = 'application/*'

        # URI goes as query parameter, XML body contains empty affectedObjects
        body = '''<?xml version="1.0" encoding="ASCII"?>
<usagereferences:usageReferenceRequest xmlns:usagereferences="http://www.sap.com/adt/ris/usageReferences">
  <usagereferences:affectedObjects/>
</usagereferences:usageReferenceRequest>'''

        response = self._request_with_csrf_retry(
            'post',
            f"{self.url}/sap/bc/adt/repository/informationsystem/usageReferences",
            headers=headers,
            params={'uri': object_url},
            data=body.encode('utf-8')
        )

        if response.status_code != 200:
            raise SAPADTError(
                "Where-used search failed",
                status_code=response.status_code,
                response_text=response.text[:500]
            )

        results = []
        try:
            root = ET.fromstring(response.text)
            # Walk referencedObject elements and extract child adtObject info
            for ref_obj in root.iter():
                ref_tag = ref_obj.tag.split('}')[-1] if '}' in ref_obj.tag else ref_obj.tag
                if ref_tag != 'referencedObject':
                    continue
                ref_attrs = {k.split('}')[-1] if '}' in k else k: v for k, v in ref_obj.attrib.items()}
                ref_uri = ref_attrs.get('uri', '')
                # Find child adtObject (first child, not packageRef)
                for child in ref_obj:
                    child_tag = child.tag.split('}')[-1] if '}' in child.tag else child.tag
                    if child_tag != 'adtObject':
                        continue
                    child_attrs = {k.split('}')[-1] if '}' in k else k: v for k, v in child.attrib.items()}
                    name = child_attrs.get('name', '')
                    obj_type = child_attrs.get('type', '')
                    desc = child_attrs.get('description', '')
                    if name and obj_type:
                        results.append({
                            'name': name,
                            'type': obj_type,
                            'uri': ref_uri,
                            'description': desc
                        })
                    break  # Only first adtObject child per referencedObject
        except ET.ParseError as e:
            # ⛔ "DOĞRULAMA KOŞAMADI = DOĞRULANDI" sınıfı (2026-08-01 bug-avı).
            # Eskiden `pass` vardı → ayrıştırılamayan yanıtta BOŞ LİSTE dönüyordu ve
            # çağıran bunu "bu objenin tüketicisi YOK" diye okuyordu. Where-used'ın tek
            # kullanım amacı SİLMEDEN/DEĞİŞTİRMEDEN önce etki ölçmek; boş-liste yanlış
            # okunduğunda sonuç geri alınamaz (orphan-sweep komşuyu siler). Aynı ders
            # 2026-07-09'da "obje yok ≠ tüketicisi yok" olarak alınmıştı; bu, o dersin
            # AYRIŞTIRMA katmanındaki ikizi. Boş liste ancak GEÇERLİ ve boş yanıttan üretilir.
            raise SAPADTError(
                "Where-used yanıtı AYRIŞTIRILAMADI (bozuk/kısmi XML) — sonuç 'tüketicisi yok' "
                "DEĞİLDİR. Bu cevaba dayanıp obje SİLME/DEĞİŞTİRME; tekrar ölç.",
                response_text=(response.text or "")[:500],
            ) from e

        return results

    def pretty_print(self, object_url, source):
        """Format ABAP source code using SAP Pretty Printer

        Args:
            object_url: Object URL for context (unused by API but kept for interface)
            source: ABAP source code to format

        Returns:
            Formatted source code string
        """
        headers = self._get_headers(
            'text/plain',
            'text/plain'
        )
        headers['Content-Type'] = 'text/plain; charset=utf-8'

        response = self._request_with_csrf_retry(
            'post',
            f"{self.url}/sap/bc/adt/abapsource/prettyprinter",
            headers=headers,
            data=source.encode('utf-8')
        )

        if response.status_code != 200:
            raise SAPADTError(
                "Pretty printer failed",
                status_code=response.status_code,
                response_text=response.text[:500]
            )

        return response.text

    def check_run(self, object_url, version='inactive'):
        """SALT-OKUR sözdizimi denetimi — `POST /sap/bc/adt/checkruns?reporters=abapCheckRun` (Q360).

        Aktivasyon ucuna GİTMEZ (kilit/transport/aktivasyon YOK). Varsayılan `inactive`:
        diskte bekleyen sürümü denetler (canlı ölçüm: `active` hatalı inaktif sürümü görmez).
        Doner: `checkrun_ayristir` sözlüğü (+ `http_status`). Ağ hatası / 2xx dışı yanıt ⇒
        `hukum='OLCULEMEDI'` (istisna FIRLATMAZ; "temiz" de DEMEZ).
        """
        if version not in ('inactive', 'active'):
            raise SAPValidationError("check_run version 'inactive' ya da 'active' olmali: %r" % (version,))
        govde = checkrun_govdesi(object_url, version)
        headers = self._get_headers('application/vnd.sap.adt.checkmessages+xml',
                                    'application/vnd.sap.adt.checkobjects+xml')
        try:
            r = self._request_with_csrf_retry(
                'post', f"{self.url}{CHECKRUN_UC}",
                headers=headers,
                data=govde.encode('utf-8'),
                params={'reporters': CHECKRUN_REPORTER},
            )
        except Exception as exc:  # noqa: BLE001 — ölçülemedi, "temiz" değil
            sonuc = checkrun_ayristir('', object_url, version)
            sonuc['sebep'] = 'istisna:%s' % type(exc).__name__
            sonuc['http_status'] = None
            return sonuc
        kod = getattr(r, 'status_code', None)
        if kod != 200:
            sonuc = checkrun_ayristir('', object_url, version)
            sonuc['sebep'] = 'http_%s' % kod
            sonuc['http_status'] = kod
            return sonuc
        sonuc = checkrun_ayristir(r.text, object_url, version)
        sonuc['http_status'] = kod
        return sonuc

    def run_atc_check(self, object_url, variant='DEFAULT', max_verdicts=100):
        """Run ATC (ABAP Test Cockpit) check - 3-step workflow

        Args:
            object_url: Object URL to check
            variant: ATC check variant name
            max_verdicts: Maximum number of findings to return

        Returns:
            dict with 'findings' list, each containing 'priority', 'message', 'location', 'checkId'
        """
        # Step 1: Create worklist with check variant
        headers1 = self._get_headers('text/plain')
        response1 = self._request_with_csrf_retry(
            'post',
            f"{self.url}/sap/bc/adt/atc/worklists",
            headers=headers1,
            params={'checkVariant': variant}
        )

        if response1.status_code not in [200, 201]:
            raise SAPADTError(
                "ATC worklist creation failed",
                status_code=response1.status_code,
                response_text=response1.text[:500]
            )

        worklist_id = response1.text.strip()
        if not worklist_id:
            raise SAPADTError("ATC worklist creation returned empty ID")

        self._debug(f"ATC worklist created: {worklist_id}")

        # Step 2: Create ATC run with the worklist ID
        run_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<atc:run maximumVerdicts="{max_verdicts}" xmlns:atc="http://www.sap.com/adt/atc">
  <objectSets xmlns:adtcore="http://www.sap.com/adt/core">
    <objectSet kind="inclusive">
      <adtcore:objectReferences>
        <adtcore:objectReference adtcore:uri="{object_url}"/>
      </adtcore:objectReferences>
    </objectSet>
  </objectSets>
</atc:run>'''

        headers2 = self._get_headers(
            'application/xml',
            'application/xml'
        )

        response2 = self._request_with_csrf_retry(
            'post',
            f"{self.url}/sap/bc/adt/atc/runs",
            headers=headers2,
            params={'worklistId': worklist_id},
            data=run_xml.encode('utf-8')
        )

        if response2.status_code not in [200, 201]:
            raise SAPADTError(
                "ATC run creation failed",
                status_code=response2.status_code,
                response_text=response2.text[:500]
            )

        # Extract result worklist ID from run response
        result_worklist_id = worklist_id
        worklist_parse_fallback = False
        try:
            root = ET.fromstring(response2.text)
            for elem in root.iter():
                wl_id = elem.get('worklistId', '') or elem.get('id', '')
                if wl_id:
                    result_worklist_id = wl_id
                    break
        except ET.ParseError:
            # Burada TANIMLI bir fallback var (ilk worklist_id) → istisna atmıyoruz; ama
            # SESSİZ de kalmıyoruz: yanlış worklist okunursa sonuç "0 bulgu" = sahte-temiz
            # olur. İşaret dönüş sözlüğüne konur, MCP katmanı yüzeye çıkarır (2026-08-01).
            worklist_parse_fallback = True
            self._debug("ATC run yanıtı ayrıştırılamadı — ilk worklist_id ile devam "
                        "(sonuç 'temiz' görünürse şüphelen)")

        self._debug(f"ATC run completed, result worklist: {result_worklist_id}")

        # Step 3: Get ATC results from worklist
        headers3 = self._get_headers('application/atc.worklist.v1+xml')
        response3 = self._request_with_csrf_retry(
            'get',
            f"{self.url}/sap/bc/adt/atc/worklists/{result_worklist_id}",
            headers=headers3,
            params={'includeExemptedFindings': 'false'}
        )

        if response3.status_code != 200:
            # Fallback: try with generic application/xml
            headers3b = self._get_headers('application/xml')
            response3 = self._request_with_csrf_retry(
                'get',
                f"{self.url}/sap/bc/adt/atc/worklists/{result_worklist_id}",
                headers=headers3b
            )
            if response3.status_code != 200:
                raise SAPADTError(
                    "ATC results retrieval failed",
                    status_code=response3.status_code,
                    response_text=response3.text[:500]
                )

        # Parse findings - attributes are namespaced, strip namespace prefixes
        findings = []
        try:
            root2 = ET.fromstring(response3.text)
            for finding in root2.iter():
                tag = finding.tag.split('}')[-1] if '}' in finding.tag else finding.tag
                if tag == 'finding':
                    # Strip namespace from attribute keys for reliable access
                    attrs = {k.split('}')[-1] if '}' in k else k: v
                             for k, v in finding.attrib.items()}
                    findings.append({
                        'priority': attrs.get('priority', ''),
                        'message': attrs.get('messageTitle', '') or attrs.get('message', ''),
                        'location': attrs.get('location', '') or attrs.get('uri', ''),
                        'checkId': attrs.get('checkId', '') or attrs.get('checkTitle', '')
                    })
        except ET.ParseError as e:
            # ⛔ Aynı sınıf: ayrıştırılamayan ATC yanıtı eskiden BOŞ findings → "kod TEMİZ"
            # (Priority-1 zorunluluğu sessizce atlanırdı). Kanıt üretilemediyse temizlik
            # BEYAN EDİLMEZ.
            raise SAPADTError(
                "ATC sonuç yanıtı AYRIŞTIRILAMADI (bozuk/kısmi XML) — sonuç 'temiz' "
                "DEĞİLDİR (0 bulgu SANMA). ATC'yi tekrar çalıştır.",
                response_text=(response3.text or "")[:500],
            ) from e

        out = {'findings': findings}
        if worklist_parse_fallback:
            out['worklist_parse_fallback'] = True
        return out

    def get_inactive_objects(self):
        """Get list of inactive objects for current user

        Returns:
            list of dicts with 'name', 'type', 'uri', 'user'
        """
        headers = self._get_headers(
            'application/vnd.sap.adt.inactivectsobjects.v1+xml, application/xml;q=0.8'
        )

        response = self._request_with_csrf_retry(
            'get',
            f"{self.url}/sap/bc/adt/activation/inactiveobjects",
            headers=headers
        )

        if response.status_code != 200:
            raise SAPADTError(
                "Failed to get inactive objects",
                status_code=response.status_code,
                response_text=response.text[:500]
            )

        results = []
        try:
            root = ET.fromstring(response.text)
            for elem in root.iter():
                name = elem.get('{http://www.sap.com/adt/core}name', '') or elem.get('name', '')
                obj_type = elem.get('{http://www.sap.com/adt/core}type', '') or elem.get('type', '')
                uri = elem.get('{http://www.sap.com/adt/core}uri', '') or elem.get('uri', '')
                user = elem.get('user', '') or elem.get('{http://www.sap.com/adt/core}responsibleUser', '')
                if name and (obj_type or uri):
                    results.append({
                        'name': name,
                        'type': obj_type,
                        'uri': uri,
                        'user': user
                    })
        except ET.ParseError as e:
            # ⛔ Aynı sınıf: boş liste = "aktive bekleyen obje YOK" = commit/gün-sonu için
            # sahte-YEŞİL (AV-13'ün kardeşi). Ayrıştırılamadıysa iddia edilmez.
            raise SAPADTError(
                "Inactive-objects yanıtı AYRIŞTIRILAMADI — 'bekleyen obje yok' DEĞİLDİR.",
                response_text=(response.text or "")[:500],
            ) from e

        return results

    def get_system_info(self):
        """Get SAP system information via ADT discovery

        Returns:
            dict with system properties including SID, available services
        """
        info = {
            'connection_url': self.url,
            'client': self.client,
            'user': self.user,
            'language': self.language
        }

        # Extract system ID from session cookies (sap-contextid contains SID)
        import urllib.parse
        for cookie in self.session.cookies:
            if cookie.name == 'sap-contextid':
                decoded = urllib.parse.unquote(cookie.value)
                # Format: SID:ANON:Fiori2Dev_FID_00:...
                parts = decoded.split(':')
                if len(parts) >= 3:
                    sid_part = parts[2]  # e.g. 'Fiori2Dev_FID_00'
                    sid_tokens = sid_part.split('_')
                    if len(sid_tokens) >= 2:
                        info['system_id'] = sid_tokens[-2]

        # Fetch discovery document for available services catalog
        try:
            headers = self._get_headers('application/atomsvc+xml')
            headers['Accept'] = 'application/atomsvc+xml'
            response = self._request_with_csrf_retry(
                'get',
                f"{self.url}/sap/bc/adt/discovery",
                headers=headers
            )
            if response.status_code == 200:
                root = ET.fromstring(response.text)
                services = []
                for elem in root.iter():
                    tag = elem.tag.split('}')[-1] if '}' in elem.tag else elem.tag
                    if tag == 'collection':
                        href = elem.get('href', '')
                        title = ''
                        for child in elem:
                            child_tag = child.tag.split('}')[-1] if '}' in child.tag else child.tag
                            if child_tag == 'title' and child.text:
                                title = child.text
                                break
                        if href:
                            services.append({'href': href, 'title': title})
                info['available_services'] = services
                info['service_count'] = len(services)
        except Exception:
            pass

        return info

    def create_metadata_extension(self, name, source, description, package_name, transport=None):
        """Create a CDS Metadata Extension (DDLX)

        Args:
            name: Metadata extension name
            source: DDLX source code
            description: Description text
            package_name: Package name
            transport: Transport request number

        Returns:
            dict with success status
        """
        self._validate_object_name(name, 'Metadata Extension')
        self._validate_package_name(package_name)
        self._validate_transport(transport)

        if not self.csrf_token:
            self.fetch_csrf_token()

        ddlx_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<ddlx:ddlxSource xmlns:ddlx="http://www.sap.com/adt/ddic/ddlxsources"
                xmlns:adtcore="http://www.sap.com/adt/core"
                  adtcore:name="{name.upper()}"
                  adtcore:description="{description}"
                  adtcore:masterLanguage="{self.language}">
  <adtcore:packageRef adtcore:uri="/sap/bc/adt/packages/{_adt_seg(package_name)}"
                      adtcore:type="DEVC/K"
                      adtcore:name="{package_name.upper()}"/>
</ddlx:ddlxSource>'''

        headers = self._get_headers(
            'application/vnd.sap.adt.ddlxSource+xml',
            'application/vnd.sap.adt.ddlxSource+xml'
        )

        params = {}
        if transport:
            params['corrNr'] = transport

        response = self.session.post(
            f"{self.url}/sap/bc/adt/ddic/ddlx/sources",
            headers=headers,
            data=ddlx_xml.encode('utf-8'),
            params=params,
            timeout=self.timeout_default
        )

        if response.status_code not in [200, 201]:
            raise SAPADTError(
                f"Failed to create metadata extension",
                status_code=response.status_code,
                response_text=response.text[:500]
            )

        object_url = f'/sap/bc/adt/ddic/ddlx/sources/{_adt_seg(name)}'

        # Upload the source (pass transport so SAP registers write under correct CTS entry)
        try:
            self.set_object_source(f"{object_url}/source/main", source, lock_handle=None, transport=transport)
        except Exception as e:
            if self.debug_enabled:
                self._debug(f"[DEBUG] DDLX source upload note: {e}")

        return {
            'success': True,
            'object_url': object_url,
            'message': f'Metadata extension {name} created'
        }

    def create_access_control(self, name, source, description, package_name, transport=None):
        """Create a CDS Access Control (DCL)

        Args:
            name: Access control name
            source: DCL source code
            description: Description text
            package_name: Package name
            transport: Transport request number

        Returns:
            dict with success status
        """
        self._validate_object_name(name, 'Access Control')
        self._validate_package_name(package_name)
        self._validate_transport(transport)

        # force_refresh: cached token bağlanan oturuma ait — yeni CLI process'in
        # cookie'siyle uyuşmaz → 403 "CSRF token validation failed". Taze al.
        self.fetch_csrf_token(force_refresh=True)

        dcl_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<acm:dclSource xmlns:acm="http://www.sap.com/adt/acm/dclsources"
               xmlns:adtcore="http://www.sap.com/adt/core"
               adtcore:name="{name.upper()}"
               adtcore:description="{description}"
               adtcore:masterLanguage="{self.language}">
  <adtcore:packageRef adtcore:uri="/sap/bc/adt/packages/{_adt_seg(package_name)}"
                      adtcore:type="DEVC/K"
                      adtcore:name="{package_name.upper()}"/>
</acm:dclSource>'''

        headers = self._get_headers(
            'application/vnd.sap.adt.dclSource+xml',
            'application/vnd.sap.adt.dclSource+xml'
        )

        params = {}
        if transport:
            params['corrNr'] = transport

        response = self.session.post(
            f"{self.url}/sap/bc/adt/acm/dcl/sources",
            headers=headers,
            data=dcl_xml.encode('utf-8'),
            params=params,
            timeout=self.timeout_default
        )

        if response.status_code not in [200, 201]:
            raise SAPADTError(
                f"Failed to create access control",
                status_code=response.status_code,
                response_text=response.text[:500]
            )

        object_url = f'/sap/bc/adt/acm/dcl/sources/{_adt_seg(name)}'

        # Upload the source (pass transport so SAP registers write under correct CTS entry)
        try:
            self.set_object_source(f"{object_url}/source/main", source, lock_handle=None, transport=transport)
        except Exception as e:
            if self.debug_enabled:
                self._debug(f"[DEBUG] DCL source upload note: {e}")

        return {
            'success': True,
            'object_url': object_url,
            'message': f'Access control {name} created'
        }

    def create_behavior_definition(self, name, root_entity, implementation_type,
                                    package_name, description='', transport='',
                                    source=None, activate=True):
        """Create an ABAP Behavior Definition (BDEF)

        Args:
            name: Behavior Definition name (e.g., 'ZI_MY_BDEF')
            root_entity: Root Entity name (CDS view entity, e.g., 'ZI_MY_ENTITY')
            implementation_type: Implementation type ('Managed', 'Unmanaged', 'Abstract', 'Projection')
            package_name: Package name
            description: Description text
            transport: Transport request number
            source: BDEF source code (optional)
            activate: Activate after creation

        Returns:
            dict with success status
        """
        self._validate_object_name(name, 'Behavior Definition')
        self._validate_package_name(package_name)

        if not self.csrf_token:
            self.fetch_csrf_token()

        # BDEF, blue/blueSource ailesindendir (adtcore:type="BDEF/BDO"), endpoint
        # /sap/bc/adt/bo/behaviordefinitions, content-type blues.v1+xml.
        # KANITLI reçete: playbook/adt-rap.md §32.6c + create_rap_service.py.
        # ESKİ (bozuk) payload: bdef:behaviorDefinition + yanlış ns + yanlış
        # endpoint (/behaviordefinitions, /bo eksik) → 404, hiç çalışmıyordu.
        from xml.sax.saxutils import escape as _xe
        bdef_base = '/sap/bc/adt/bo/behaviordefinitions'
        bdef_ct = 'application/vnd.sap.adt.blues.v1+xml'
        object_url = f'{bdef_base}/{_adt_seg(name)}'

        shell_xml = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<blue:blueSource xmlns:blue="http://www.sap.com/wbobj/blue"\n'
            '                 xmlns:adtcore="http://www.sap.com/adt/core"\n'
            f'                 adtcore:name="{name.upper()}"\n'
            f'                 adtcore:description="{_xe(description or name)}"\n'
            '                 adtcore:type="BDEF/BDO"\n'
            f'                 adtcore:masterLanguage="{self.language}">\n'
            f'  <adtcore:packageRef adtcore:uri="/sap/bc/adt/packages/{_adt_seg(package_name)}"\n'
            '                      adtcore:type="DEVC/K"\n'
            f'                      adtcore:name="{package_name.upper()}"/>\n'
            '</blue:blueSource>'
        )

        shell_headers = self._get_headers(bdef_ct, bdef_ct)
        params = {}
        if transport:
            params['corrNr'] = transport

        # CSRF self-healing: bare session.post 403'lerde patinaj yapıyordu (poison
        # cache). _request_with_csrf_retry 403+CSRF'de cache temizle + force-refresh
        # + tek retry yapar (Fix 3).
        response = self._request_with_csrf_retry(
            'post', f"{self.url}{bdef_base}",
            headers=shell_headers,
            data=shell_xml.encode('utf-8'),
            params=params,
        )

        # 'AlreadyExists' (400) → mevcut shell'i kullan, source'u güncelle
        already = response.status_code == 400 and 'AlreadyExists' in response.text
        if response.status_code not in [200, 201] and not already:
            raise SAPADTError(
                f"Failed to create behavior definition",
                status_code=response.status_code,
                response_text=response.text[:500],
                endpoint=bdef_base
            )

        # Upload source via LOCK + PUT (text/plain, NO If-Match) + UNLOCK — SRVD/CDS
        # ile aynı 2-step pattern (create_rap_service.py step_bdef).
        if source:
            lock_handle = self.lock_object(object_url, transport=transport)
            try:
                put_url = f"{self.url}{object_url}/source/main"
                put_params = {'lockHandle': lock_handle}
                if transport:
                    put_params['corrNr'] = transport
                put_headers = self._get_headers()
                put_headers['Content-Type'] = 'text/plain; charset=utf-8'
                put_headers['Accept'] = '*/*'
                pr = self._request_with_csrf_retry(
                    'put', put_url, headers=put_headers, params=put_params,
                    data=source.encode('utf-8'),
                )
                if pr.status_code not in (200, 201, 204):
                    raise SAPADTError(
                        f"Failed to upload BDEF source for {name}",
                        status_code=pr.status_code,
                        response_text=pr.text[:500],
                        endpoint=object_url + '/source/main'
                    )
            finally:
                try:
                    # Q359: dönüş okunur (False = tüm stratejiler düştü) — akış değişmez.
                    if self.unlock_object(object_url, lock_handle) is False:
                        print(kilit_birakilamadi_uyarisi(name))
                except Exception as e:
                    print(kilit_birakilamadi_uyarisi(name))
                    if self.debug_enabled:
                        self._debug(f"[DEBUG] BDEF unlock note: {e}")

        # Activate if requested. NOT: managed BDEF + behavior class RAP circular
        # dependency → genellikle ikisi BİRLİKTE aktive edilmeli (bkz.
        # create_rap_service.py step_bactivate). Tek-BDEF aktivasyonu behavior
        # class henüz yoksa "BEHAVIOR cannot be implemented" verebilir; bu durumda
        # çağıran BDEF+class'ı birlikte aktive etmeli.
        if activate:
            try:
                self.activate_object(name, object_url)
            except Exception as e:
                if self.debug_enabled:
                    self._debug(f"[DEBUG] BDEF activation note: {e}")

        return {
            'success': True,
            'object_url': object_url,
            'name': name.upper(),
            'message': f'Behavior definition {name} created'
        }

    def create_behavior_implementation(self, name, behavior_definition,
                                       package_name, description='', transport='',
                                       source=None, activate=True):
        """Create an ABAP Behavior Implementation (BIMP)

        Args:
            name: Behavior Implementation name (e.g., 'ZBP_MY_ENTITY')
            behavior_definition: Behavior Definition name (e.g., 'ZI_MY_BDEF')
            package_name: Package name
            description: Description text
            transport: Transport request number
            source: BIMP source code (optional)
            activate: Activate after creation

        Returns:
            dict with success status
        """
        self._validate_object_name(name, 'Behavior Implementation')
        self._validate_package_name(package_name)

        if not self.csrf_token:
            self.fetch_csrf_token()

        # Build BIMP XML
        bimp_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<bimpl:behaviorImplementation xmlns:bimpl="http://www.sap.com/adt/behaviorImplementations"
                               xmlns:adtcore="http://www.sap.com/adt/core"
                               adtcore:name="{name.upper()}"
                               adtcore:description="{description or name}"
                               adtcore:masterLanguage="{self.language}">
  <adtcore:packageRef adtcore:uri="/sap/bc/adt/packages/{_adt_seg(package_name)}"
                      adtcore:type="DEVC/K"
                      adtcore:name="{package_name.upper()}"/>
  <bimpl:behaviorDefinitionRef adtcore:uri="/sap/bc/adt/behaviordefinitions/{_adt_seg(behavior_definition)}"
                                adtcore:name="{behavior_definition.upper()}"/>
</bimpl:behaviorImplementation>'''

        headers = self._get_headers(
            'application/vnd.sap.adt.behaviorImplementation+xml',
            'application/vnd.sap.adt.behaviorImplementation+xml'
        )

        params = {}
        if transport:
            params['corrNr'] = transport

        response = self.session.post(
            f"{self.url}/sap/bc/adt/behaviorimplementations",
            headers=headers,
            data=bimp_xml.encode('utf-8'),
            params=params,
            timeout=self.timeout_default
        )

        if response.status_code not in [200, 201]:
            raise SAPADTError(
                f"Failed to create behavior implementation",
                status_code=response.status_code,
                response_text=response.text[:500]
            )

        object_url = f'/sap/bc/adt/behaviorimplementations/{_adt_seg(name)}'

        # Upload source if provided
        if source:
            try:
                self.set_object_source(f"{object_url}/source/main", source, lock_handle=None, transport=transport)
            except Exception as e:
                if self.debug_enabled:
                    self._debug(f"[DEBUG] BIMP source upload note: {e}")

        # Activate if requested
        if activate:
            try:
                self.activate_object(name, 'bimpl')
            except Exception as e:
                if self.debug_enabled:
                    self._debug(f"[DEBUG] BIMP activation note: {e}")

        return {
            'success': True,
            'object_url': object_url,
            'name': name.upper(),
            'message': f'Behavior implementation {name} created'
        }

    # ── Enhancement spot (ENHS/XSB) + BAdI tanimi — DEV_CORE #413 (olculdu 2026-11-08) ─────
    # Recete + tuzaklar: playbook/adt-enhancement-spot-badi.md. Saf yardimcilar (ayristir /
    # kur / uygula / kiyasla / ad denetimi) sinifin ALTINDA modul seviyesindedir.
    # ⛔ PUT TAM BELGEDIR: gonderilmeyen filtre/tanim SUNUCUDA SILINIR (olculdu) ⇒ yazilan belge
    #    daima taze GET'ten kurulur; cagiran yalniz degisen alani verir.

    def get_enhancement_spot(self, spot, version=None):
        """GET spot belgesi -> requests.Response.

        ⚠ `version='active'` AKTIFLIK KANITI DEGILDIR: hic aktive edilmemis spotta da 200 +
        `adtcore:version="active"` + inaktif icerik doner (olculdu, 20/20 okumada "active").
        Aktiflik = `activate_enhancement_spot` (aktivasyon `success` + worklist sondasi +
        surumsuz GET).
        """
        params = {'version': version} if version else None
        return self.session.get(self.url + enhs_spot_url(spot), headers=self._get_headers(ENHS_CT),
                                params=params, verify=False, timeout=self.timeout_default)

    def create_enhancement_spot(self, spot, description, package, transport, root=None):
        """BOS kabuk spot yarat (POST koleksiyon `?corrNr=`) -> {'ok','status','location','text'}.

        Icerik bu cagrida GONDERILMEZ: tanimlar ayrica `write_enhancement_spot` ile (kilit ->
        PUT -> unlock) yazilir. Icerikli tek POST da kaydediyor (olculdu) ama birincil yol
        bos kabuktur — kilit/transport zinciri tek yerde kalir.
        """
        hatalar = enhs_ad_denetimi(spot, (), root=root)
        if hatalar:
            raise SAPValidationError('ENHS yaratma reddedildi (ADR 0005-A): ' + '; '.join(hatalar))
        if not transport:
            raise SAPValidationError('ENHS yaratma: transport (corrNr) zorunlu')
        govde = enhs_bos_kabuk_govdesi(spot, description, package, self.language)
        r = self._request_with_csrf_retry(
            'post', self.url + ENHS_KOLEKSIYON, headers=self._get_headers(ENHS_CT, ENHS_CT),
            params={'corrNr': transport}, data=govde.encode('utf-8'))
        return {'ok': r.status_code == 201, 'status': r.status_code,
                'location': r.headers.get('Location'), 'text': (r.text or '')[:500]}

    def _enhs_yazilabilir_oku(self, spot, root):
        """Yazma oncesi okuma: GET -> (model, None) | (None, hata). Ayni denetim iki kez kosar:
        kilitten ONCE (standart obje kilitlenmez) ve kilit ALTINDA (TOCTOU)."""
        try:
            r = self.get_enhancement_spot(spot)
        except Exception as exc:  # noqa: BLE001 — okunamadi: yazma YOK
            return None, 'get_istisna:%s' % type(exc).__name__
        if r.status_code != 200:
            return None, 'get_http_%s' % r.status_code
        try:
            m = enhs_belgesi_ayristir(r.content)
        except (ValueError, ET.ParseError) as exc:
            return None, 'get_ayristirilamadi:%s' % exc
        if (m['spot'].get('masterSystem') or '').upper() == 'SAP':
            return None, 'standart_obje: masterSystem=SAP (ADR 0005-A)'
        if (m['spot'].get('name') or '').upper() != (spot or '').upper():
            return None, 'get_ad_uyusmuyor:%s' % m['spot'].get('name')
        hatalar = enhs_ad_denetimi(spot, [t.get('name') for t in m['tanimlar']], root=root)
        if hatalar:
            return None, 'mevcut_belge_ad_denetimi: ' + '; '.join(hatalar)
        if m['modellenmeyen']:
            # TAM-belge PUT modelin tasimadigi alani SUNUCUDA SILER — yazma YOK.
            return None, 'modellenmeyen_alan: ' + ', '.join(m['modellenmeyen'])
        return m, None

    def write_enhancement_spot(self, spot, model, transport, taban, root=None):
        """Tam belgeyi yaz: ad denetimi -> on GET (kilitsiz) -> kilit -> KILIT ALTINDA GET ->
        PUT -> unlock(finally).

        `taban` = cagiranin `model`'i kurarken okudugu belgenin modeli (`enhs_belgesi_ayristir`).
        Kilit altindaki GET'te ① modellenmeyen alan varsa ② modellenen alanlar `taban`dan farkliysa
        (okuma ile kilit arasinda baskasi yazdi) YAZMA YOK (`kilit_alti:` / `taban_degisti:`).
        Yeniden kurma YAPILMAZ: lib degisikligi degil sonuc modelini alir; ustune yazmak araya
        giren degisikligi siler. Cagiran yeniden okuyup tekrar dener.
        Doner {'ok','put_status','hata','lock_released','gonderilen'}. `Exception` sinifindan
        istisna ATMAZ (hata alaninda raporlanir); KeyboardInterrupt/SystemExit gecer, kilit yine
        `finally`de birakilir. `lock_released` False ise kilit acik kalmis olabilir —
        `kilit_birakilamadi_uyarisi`.
        """
        sonuc = {'ok': False, 'put_status': None, 'hata': None, 'lock_released': None,
                 'gonderilen': None}
        if not transport:
            sonuc['hata'] = 'transport_yok'
            return sonuc
        if not isinstance(taban, dict) or 'tanimlar' not in taban or 'spot' not in taban:
            sonuc['hata'] = 'taban_yok: cagiranin okudugu belge modeli zorunlu'
            return sonuc
        hatalar = enhs_ad_denetimi(spot, [t.get('name') for t in model.get('tanimlar') or []],
                                   root=root)
        if hatalar:
            sonuc['hata'] = 'ad_denetimi: ' + '; '.join(hatalar)
            return sonuc
        # 2. katman, kilitten ONCE: standart spot'a (masterSystem SAP) ya da standart adli tanim
        # tasiyan spot'a kilit bile alinmaz.
        mevcut, hata = self._enhs_yazilabilir_oku(spot, root)
        if hata:
            sonuc['hata'] = hata
            return sonuc
        _, sira_hatasi = enhs_govde_sirasi(model.get('tanimlar') or [],
                                           [t.get('name') for t in mevcut['tanimlar']])
        if sira_hatasi:                       # kilitsiz erken red; kilit altinda yeniden hesaplanir
            sonuc['hata'] = sira_hatasi
            return sonuc
        url = enhs_spot_url(spot)
        try:
            el = self.lock_object(url, transport=transport)
        except Exception as exc:  # noqa: BLE001 — kilit alinamadi: yazma YOK
            sonuc['hata'] = 'kilit_istisna:%s: %s' % (type(exc).__name__, str(exc)[:200])
            return sonuc
        if el in ('NO_LOCK_SUPPORT', 'IMPLICIT_LOCK', None, ''):
            # Kilitsiz PUT 400 `lockHandle` doner (olculdu) — denenmez.
            sonuc['hata'] = 'kilit_alinamadi:%s' % el
            sonuc['lock_released'] = True
            return sonuc
        try:
            # KILIT ALTINDA yeniden oku: okuma ile kilit arasinda belgeye giren alan korunur.
            taze, hata = self._enhs_yazilabilir_oku(spot, root)
            if hata:
                sonuc['hata'] = 'kilit_alti:' + hata
                return sonuc
            fark = enhs_kiyasla(taban, taze)
            if fark:
                sonuc['hata'] = 'taban_degisti: ' + '; '.join(fark[:5])
                return sonuc
            sirali, sira_hatasi = enhs_govde_sirasi(model.get('tanimlar') or [],
                                                    [t.get('name') for t in taze['tanimlar']])
            if sira_hatasi:
                sonuc['hata'] = sira_hatasi
                return sonuc
            govde = enhs_belgesi_kur(dict(model, tanimlar=sirali))
            sonuc['gonderilen'] = govde
            try:
                r = self._request_with_csrf_retry(
                    'put', self.url + url, headers=self._get_headers(ENHS_CT, ENHS_CT),
                    params={'corrNr': getattr(self, '_last_lock_effective_transport', None) or transport,
                            'lockHandle': el},
                    data=govde.encode('utf-8'))
            except Exception as exc:  # noqa: BLE001 — PUT istisnasi raporlanir, sizmaz
                sonuc['hata'] = 'put_istisna:%s' % type(exc).__name__
                return sonuc
            sonuc['put_status'] = r.status_code
            if not 200 <= r.status_code < 300:
                sonuc['hata'] = 'put_http_%s: %s' % (r.status_code, (r.text or '')[:300])
                return sonuc
            sonuc['ok'] = True
            return sonuc
        finally:
            sonuc['lock_released'] = bool(self.unlock_object(url, el))

    def activate_enhancement_spot(self, spot):
        """Spot'u aktive et; hukum = aktivasyon sonucu + worklist sondasi + SURUMSUZ GET.

        Uc kosul birlikte: `activate_object` sonucu `success` True (`activationExecuted` DEGIL —
        olculdu: success=true + activationExecuted=false iken spot aktifti) · worklist'te yok
        (ad + ana tip ENHS) · surumsuz GET `adtcore:version="active"`. `?version=active`
        HUKUMDE KULLANILMAZ — istenen surumu yankilar (20/20 okumada "active", 11'i inaktifken).
        Sonda ya da surumsuz GET kurulamazsa sonuc AKTIF DEGIL, `dogrulanamadi=True`'dur.
        Doner {'aktif','dogrulanamadi','worklist_sonda','kalan_inaktif','surumsuz_surum',
               'aktivasyon','errors'}.
        """
        url = enhs_spot_url(spot)
        akt = self.activate_object((spot or '').upper(), url, object_type=ENHS_TIP)
        akt = akt if isinstance(akt, dict) else {'success': False, 'errors': [{'message': repr(akt)}]}
        hedef = enhs_worklist_hedefi(spot)
        ok, sonda, kalan = aktivasyon_worklist_sondasi(self, hedef)
        surum = enhs_surumsuz_surum(self, spot)
        if surum is None and ok is not False:
            ok = None                         # surumsuz GET okunamadi: aktif DENEMEZ
        elif surum != 'active' and ok is True:
            ok = False                        # bekleyen inaktif surum var
        return {'aktif': akt.get('success') is True and ok is True,
                'dogrulanamadi': ok is None, 'worklist_sonda': sonda, 'kalan_inaktif': kalan,
                'surumsuz_surum': surum,
                'aktivasyon': {k: akt.get(k) for k in ('success', 'aktivasyon_hukmu', 'hukum_sebep',
                                                       'activation_executed')},
                'errors': akt.get('errors') or []}


# =============================================================================
# Enhancement spot (ENHS/XSB) + BAdI tanimi — saf yardimcilar (DEV_CORE #413)
# =============================================================================
# CANLI OLCUM (2026-11-08, bir gelistirme sistemi SAP_BASIS 758; recete
# playbook/adt-enhancement-spot-badi.md): koleksiyon `/enhancements/enhsxsb`, icerik tipi
# `application/vnd.sap.adt.enh.enhs.v2+xml`, nesne kilidi nesne URL'inde `_action=LOCK`.
ENHS_KOLEKSIYON = '/sap/bc/adt/enhancements/enhsxsb'
ENHS_CT = 'application/vnd.sap.adt.enh.enhs.v2+xml'
ENHS_TIP = 'ENHS/XSB'
ENHS_SPOT_AD_SINIRI = 30      # OLCULDU: validation 400 InvalidObjName, T100 SWB_TOOL 017 V1=30
ENHS_BADI_AD_SINIRI = 30      # AFF semasi — canli sinir OLCULMEDI
ENHS_FILTRE_TIPLERI = ('C', 'I')   # yeni filtrede OLCULEN tipler; okunan belgedeki tip korunur
_ENHS_NS = 'http://www.sap.com/adt/enhancements/enhs'
_ENHCORE_NS = 'http://www.sap.com/abapsource/enhancementscore'
_XSI_NS = 'http://www.w3.org/2001/XMLSchema-instance'
_ATOM_NS = 'http://www.w3.org/2005/Atom'
_ENHS_TANIM_OZN = ('name', 'shorttext', 'singleUse', 'useFallbackClass', 'filterLimitation',
                   'contextMode', 'amdp', 'internalUse')
# Sunucunun okumada ekledigi, yazmada GONDERILMEYEN oznitelikler (olculdu: PUT'ta yoktu,
# readback'te `customLogicRegistered="false"` + `documentationId=""`). Dolu documentationId
# modellenmez (yazinca ne olacagi OLCULMEDI) ⇒ fail-closed.
_ENHS_TANIM_SUNUCU_OZN = ('customLogicRegistered',)
# Yeni tanimin varsayilanlari = olculen ilk PUT'un degerleri (K1).
ENHS_TANIM_VARSAYILAN = {'singleUse': 'true', 'useFallbackClass': 'false',
                         'filterLimitation': 'false', 'contextMode': 'N', 'amdp': 'false',
                         'internalUse': 'false'}


def enhs_spot_url(spot):
    """Spot nesne URL'i (yol parcasi `utils.ad_politikasi.url_segmenti` — kucuk harf, kodlu)."""
    return '%s/%s' % (ENHS_KOLEKSIYON, _adt_seg(spot))


def enhs_worklist_hedefi(spot):
    """Aktivasyon worklist sondasi hedefi: AD + ANA TIP `ENHS`, URI'siz.

    ⛔ Worklist spot'u `adtcore:type="ENHS/XS"` + `.../enhancements/enhsxs/<ad>` URI'siyle
    listeler (olculdu); aktivasyon istegi ise `ENHS/XSB` + `.../enhsxsb/<ad>` kullanir. URI ya
    da tam tip verilirse `aktivasyon_worklist_kalan` HIC eslesmez ⇒ inaktif spot "aktif"
    gorunur (sahte-yesil). Ana parca `ENHS` ad ile birlikte eslesir.
    """
    return [{'name': (spot or '').upper(), 'type': 'ENHS'}]


def enhs_surumsuz_surum(adt, spot):
    """SURUMSUZ GET'in `adtcore:version`'i ('active'/'inactive') | None (okunamadi).

    Hukmun okudugu yuzey budur. Olcum (bir gelistirme sistemi, 20 okuma): surumsuz GET 10 yazma
    sonrasi okumanin 10'unda + hic aktive edilmemis spot okumasinda `inactive`, 9 aktivasyon
    sonrasi okumanin 9'unda `active`. `?version=active` 20/20 `active` (YANKI — aktiflik kaniti
    degil). `?version=inactive` 20/20 surumsuz GET ile ayni degeri verdi; arac yine surumsuz GET'i
    kullanir (tek yuzey).
    """
    try:
        r = adt.get_enhancement_spot(spot)
        if getattr(r, 'status_code', None) != 200:
            return None
        return enhs_belgesi_ayristir(r.content)['spot'].get('version') or None
    except Exception:  # noqa: BLE001 — okunamadi = OLCULEMEDI
        return None


def enhs_govde_sirasi(tanimlar, canli_adlar):
    """PUT govdesindeki tanim SIRASI -> (sirali_liste, hata|None).

    ⛔ SAP kaynagi (`CL_ENH_ADT_BADI_DEF_CONT_SVC->SET_DATA_TO_TOOL`, okundu; canlida
    TETIKLENMEDI): eski tanimlari silen dongu calisma alaninda SON eski tanimi birakir; gövdedeki
    tanim icin `READ TABLE ... INTO` bulamazsa calisma alani degismez, `CLEAR` yalniz dongu
    sonunda ⇒ govdenin ILK tanimi canlida yoksa yeni tanim son eski tanimin metin kimliklerini
    (filtre metin kimligi dahil) devralir. Kural: once canlida OLAN tanimlar (canli sirasiyla),
    yeniler SONA (`add_badi_def` append eder; sira yalniz gosterim). Canlida tanim varken
    govdedeki tanimlarin HICBIRI canlida yoksa tuzak kacinilmaz ⇒ RED (iki adimda yap: once ekle,
    sonra `--remove-badi`).
    """
    canli = [(a or '').upper() for a in canli_adlar or []]
    ad = lambda t: (t.get('name') or '').upper()  # noqa: E731
    mevcutlar = sorted([t for t in tanimlar if ad(t) in canli], key=lambda t: canli.index(ad(t)))
    yeniler = [t for t in tanimlar if ad(t) not in canli]
    if canli and tanimlar and not mevcutlar:
        return None, ('sira_tuzagi: canlida tanim var (%s) ama govdedeki tanimlarin hicbiri canlida '
                      'yok — SAP calisma alani tuzagi; iki adimda yap (once yenileri ekle, sonra '
                      'eskileri --remove-badi ile kaldir)' % ', '.join(canli))
    return mevcutlar + yeniler, None


def enhs_coklu_kullanim(deger):
    """'evet'/'hayir' (coklu kullanim) -> `enhs:singleUse` degeri. TERS esleme: coklu = 'false'.

    `singleUse="true"` = TEK kullanim (`BADI_MAIN-SINGLE_USE = X`, olculdu); "coklu kullanim:
    evet" -> `singleUse="false"` (standart spot'larin canli XML'iyle olculdu).
    """
    d = (deger or '').strip().lower()
    if d == 'evet':
        return 'false'
    if d == 'hayir':
        return 'true'
    raise ValueError('coklu_kullanim evet|hayir olmali: %r' % deger)


def enhs_spec_uygula(model, spec):
    """Spec (`{'tanimlar': [..]}`) -> (yeni_model, yapilanlar). Her oge EKLE/GUNCELLE'dir;
    spec'te olmayan tanim canlidaki haliyle KALIR; silme spec'te YOKTUR (yalniz acik bayrak).

    Oge anahtarlari: badi (zorunlu), interface, shorttext, coklu_kullanim (evet|hayir),
    fallback, ornek [..], filtreler [{'ad','tip','kisa','dtel'}]. Bilinmeyen anahtar ValueError.
    """
    izinli = {'badi', 'interface', 'shorttext', 'coklu_kullanim', 'fallback', 'ornek', 'filtreler'}
    ogeler = (spec or {}).get('tanimlar')
    if not isinstance(ogeler, list) or not ogeler:
        raise ValueError("spec 'tanimlar' bos olmayan liste olmali")
    yap = []
    for o in ogeler:
        fazla = set(o) - izinli
        if fazla:
            raise ValueError('spec ogesinde bilinmeyen anahtar(lar): %s' % ', '.join(sorted(fazla)))
        filtreler = o.get('filtreler') or []
        d = {'badi': o.get('badi'), 'interface': o.get('interface'), 'shorttext': o.get('shorttext'),
             'singleUse': (enhs_coklu_kullanim(o['coklu_kullanim'])
                           if o.get('coklu_kullanim') is not None else None),
             'fallback': o.get('fallback'), 'ornek_ekle': o.get('ornek') or [],
             'filtre_ekle': [{'name': f.get('ad'), 'type': f.get('tip'), 'shorttext': f.get('kisa')}
                             for f in filtreler],
             'filtre_kontrol': {(f.get('ad') or '').upper(): f['dtel'] for f in filtreler if f.get('dtel')}}
        model, y = enhs_tanim_uygula(model, d)
        yap.extend('%s: %s' % ((o.get('badi') or '').upper(), x) for x in y)
    return model, yap


def enhs_ad_denetimi(spot, badi_adlari=(), root=None):
    """ADR 0005-A + ad uzunlugu: [] = yazilabilir, aksi hata metinleri listesi.

    Musteri karari TEK kaynaktan: `utils.ad_politikasi.musteri_karari` (Z/Y ya da projede
    `customer_namespaces` ile bildirilmis `/<NS>/`). Yeni kural ICAT EDILMEZ (ADR 0019).
    """
    from utils.ad_politikasi import musteri_karari, red_gerekcesi
    hatalar = []
    for tur, ad, sinir in ([('spot', spot, ENHS_SPOT_AD_SINIRI)]
                           + [('BAdI', a, ENHS_BADI_AD_SINIRI) for a in badi_adlari or ()]):
        a = (ad or '').strip().upper()
        karar = musteri_karari(a, root=root)
        if karar != 'musteri':
            hatalar.append('%s adi %r musteri ad alaninda degil (%s)%s'
                           % (tur, a, karar, red_gerekcesi(a, root=root)))
        if len(a) > sinir:
            hatalar.append('%s adi %r %d karakter > %d' % (tur, a, len(a), sinir))
    return hatalar


def _enhs_q(deger):
    """XML oznitelik degeri: &, <, >, " kacisli, cift tirnakli."""
    from xml.sax.saxutils import escape as _esc
    return '"%s"' % _esc('' if deger is None else str(deger), {'"': '&quot;'})


def enhs_bos_kabuk_govdesi(spot, description, package, language):
    """Bos spot yaratma govdesi (olculen POST bicimi; `<enhs:badiDefinitions/>`)."""
    return enhs_belgesi_kur({'spot': {'name': (spot or '').upper(), 'description': description,
                                      'language': language, 'masterLanguage': language,
                                      'package': package},
                             'tanimlar': []})


def _enhs_ref(ad, yol, tip, etiket):
    return '<enhs:%s adtcore:uri=%s adtcore:type="%s" adtcore:name=%s/>' % (
        etiket, _enhs_q('/sap/bc/adt/oo/%s/%s' % (yol, _adt_seg(ad))), tip, _enhs_q(ad.upper()))


def enhs_belgesi_kur(model):
    """Model -> PUT/POST tam belgesi (olculen bicim, UTF-8 metin). Sunucu ozniteligi YAZILMAZ."""
    s = model['spot']
    p = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<enhs:objectData xmlns:enhs="%s" xmlns:adtcore="%s" xmlns:enhcore="%s" adtcore:name=%s '
         'adtcore:type="%s" adtcore:description=%s adtcore:language=%s adtcore:masterLanguage=%s>'
         % (_ENHS_NS, _AKT_ADTCORE_NS, _ENHCORE_NS, _enhs_q((s.get('name') or '').upper()), ENHS_TIP,
            _enhs_q(s.get('description')), _enhs_q(s.get('language') or s.get('masterLanguage')),
            _enhs_q(s.get('masterLanguage') or s.get('language'))),
         '<adtcore:packageRef adtcore:name=%s/>' % _enhs_q(s.get('package')),
         '<enhs:contentCommon enhs:toolType="BADI_DEF"/>',
         '<enhs:contentSpecific><enhs:badiTechnology>']
    tanimlar = model.get('tanimlar') or []
    if not tanimlar:
        p.append('<enhs:badiDefinitions/>')
    else:
        p.append('<enhs:badiDefinitions>')
        for t in tanimlar:
            p.append('<enhs:badiDefinition %s>' % ' '.join(
                'enhs:%s=%s' % (k, _enhs_q(t.get(k))) for k in _ENHS_TANIM_OZN))
            p.append(_enhs_ref(t['interface'], 'interfaces', 'INTF/OI', 'interface'))
            if t.get('defaultClass'):
                p.append(_enhs_ref(t['defaultClass'], 'classes', 'CLAS/OC', 'defaultClass'))
            if t.get('sampleClasses'):
                p.append('<enhs:sampleClasses>%s</enhs:sampleClasses>' % ''.join(
                    _enhs_ref(c, 'classes', 'CLAS/OC', 'sampleClass') for c in t['sampleClasses']))
            if t.get('filters'):
                p.append('<enhs:filters>')
                for f in t['filters']:
                    bas = '<enhs:filter enhs:filterName=%s enhs:filterType=%s enhs:shorttext=%s' % (
                        _enhs_q(f['name']), _enhs_q(f['type']), _enhs_q(f.get('shorttext')))
                    if f.get('onlyConstant') == 'true':   # okunan degeri korunur (PUT kabulu OLCULMEDI)
                        bas += ' enhs:onlyConstantFilterValues="true"'
                    if f.get('check'):
                        p.append(bas + '><enhs:filterCheck xsi:type="enhcore:DictionaryCheck" '
                                 'xmlns:xsi="%s" xmlns:enhcore="%s"><enhcore:checkObject '
                                 'adtcore:uri=%s adtcore:type="DTEL/DE" adtcore:name=%s/>'
                                 '</enhs:filterCheck></enhs:filter>'
                                 % (_XSI_NS, _ENHCORE_NS,
                                    _enhs_q('/sap/bc/adt/ddic/dataelements/%s' % _adt_seg(f['check'])),
                                    _enhs_q(f['check'].upper())))
                    else:
                        p.append(bas + '/>')
                p.append('</enhs:filters>')
            p.append('</enhs:badiDefinition>')
        p.append('</enhs:badiDefinitions>')
    p.append('</enhs:badiTechnology></enhs:contentSpecific></enhs:objectData>')
    return ''.join(p)


def _enhs_yerel(etiket):
    return etiket.split('}')[-1]


def _enhs_ref_adi(e, beklenen_tip, yol, m):
    tip = e.get('{%s}type' % _AKT_ADTCORE_NS) or ''
    ad = e.get('{%s}name' % _AKT_ADTCORE_NS) or ''
    if tip.upper() != beklenen_tip:
        m.append('%s@type=%s' % (yol, tip))
    return ad.upper()


def _enhs_filtre_ayristir(f, yol, m):
    sonuc = {'name': f.get('{%s}filterName' % _ENHS_NS), 'type': f.get('{%s}filterType' % _ENHS_NS),
             'shorttext': f.get('{%s}shorttext' % _ENHS_NS), 'check': None}
    yol = '%s/filter[%s]' % (yol, sonuc['name'])
    for k, v in f.attrib.items():
        y = _enhs_yerel(k)
        if y in ('filterName', 'filterType', 'shorttext'):
            continue
        # "Yalniz sabit filtre degerleri" (BADI_FILTER-CONSTANT): GET'te yalniz `="true"` bicimi
        # OLCULDU (standart spot okumasi, 3/3 filtre); bayraksiz filtrede oznitelik YOK. Baska
        # deger bicimi OLCULMEDI ⇒ modellenmeyen (yazma yok).
        if y == 'onlyConstantFilterValues' and v == 'true':
            sonuc['onlyConstant'] = v
            continue
        m.append('%s@%s=%s' % (yol, y, v) if y == 'onlyConstantFilterValues' else '%s@%s' % (yol, y))
    for c in f:
        if c.tag != '{%s}filterCheck' % _ENHS_NS:
            m.append('%s/%s' % (yol, _enhs_yerel(c.tag)))
            continue
        if (c.get('{%s}type' % _XSI_NS) or '').split(':')[-1] != 'DictionaryCheck':
            m.append('%s/filterCheck@xsi:type=%s' % (yol, c.get('{%s}type' % _XSI_NS)))
            continue
        nesneler = [o for o in c if o.tag == '{%s}checkObject' % _ENHCORE_NS]
        if len(nesneler) != 1 or len(list(c)) != 1:
            m.append('%s/filterCheck(cocuk=%d)' % (yol, len(list(c))))
            continue
        sonuc['check'] = _enhs_ref_adi(nesneler[0], 'DTEL/DE', yol + '/filterCheck', m)
    return sonuc


def _enhs_tanim_ayristir(bd, m, ek=None):
    ek = [] if ek is None else ek
    t = {k: bd.get('{%s}%s' % (_ENHS_NS, k)) for k in _ENHS_TANIM_OZN}
    yol = 'badiDefinition[%s]' % t['name']
    for k, v in bd.attrib.items():
        y = _enhs_yerel(k)
        if y in _ENHS_TANIM_OZN:
            continue
        if y in _ENHS_TANIM_SUNUCU_OZN or (y == 'documentationId' and not v):
            ek.append('%s@%s' % (yol, y))
            continue
        m.append('%s@%s' % (yol, y))
    t.update({'interface': None, 'defaultClass': None, 'sampleClasses': [], 'filters': []})
    for c in bd:
        y = _enhs_yerel(c.tag)
        if c.tag == '{%s}link' % _ATOM_NS:
            ek.append('%s/atom:link' % yol)
            continue
        if c.tag == '{%s}interface' % _ENHS_NS:
            t['interface'] = _enhs_ref_adi(c, 'INTF/OI', yol + '/interface', m)
        elif c.tag == '{%s}defaultClass' % _ENHS_NS:
            t['defaultClass'] = _enhs_ref_adi(c, 'CLAS/OC', yol + '/defaultClass', m)
        elif c.tag == '{%s}sampleClasses' % _ENHS_NS:
            for s in c:
                if s.tag == '{%s}sampleClass' % _ENHS_NS:
                    t['sampleClasses'].append(_enhs_ref_adi(s, 'CLAS/OC', yol + '/sampleClass', m))
                else:
                    m.append('%s/sampleClasses/%s' % (yol, _enhs_yerel(s.tag)))
        elif c.tag == '{%s}filters' % _ENHS_NS:
            for f in c:
                if f.tag == '{%s}filter' % _ENHS_NS:
                    t['filters'].append(_enhs_filtre_ayristir(f, yol, m))
                else:
                    m.append('%s/filters/%s' % (yol, _enhs_yerel(f.tag)))
        else:
            m.append('%s/%s' % (yol, y))
    if not t['interface']:
        m.append('%s/interface(yok)' % yol)
    return t


def enhs_belgesi_ayristir(govde):
    """GET govdesi -> {'spot': {..}, 'tanimlar': [..], 'modellenmeyen': [..], 'sunucu_ek': [..]}.

    `sunucu_ek` = tolere edilen sunucu eklentileri (yazilmaz, readback kiyasina GIRMEZ).

    ⛔ `modellenmeyen` BOS DEGILSE belge YAZILMAZ: PUT tam belgedir, modelin tasimadigi her
    alan (bilinmeyen eleman/oznitelik, Dictionary disi filtre kontrolu, dolu documentationId)
    yazinca SUNUCUDA SILINIR. Sunucunun salt-okunur eklentileri (atom:link, enhs:usages,
    adtcore meta oznitelikleri, `customLogicRegistered`, bos `documentationId`) tolere edilir.
    Govde `enhs:objectData` degilse ValueError.
    """
    root = ET.fromstring(govde if isinstance(govde, (bytes, bytearray)) else (govde or '').encode('utf-8'))
    if root.tag != '{%s}objectData' % _ENHS_NS:
        raise ValueError('enhs_belgesi_degil:%s' % _enhs_yerel(root.tag))
    a = lambda k: root.get('{%s}%s' % (_AKT_ADTCORE_NS, k))  # noqa: E731
    spot = {k: a(k) for k in ('name', 'type', 'description', 'language', 'masterLanguage',
                              'masterSystem', 'version')}
    spot['package'] = None
    m, tanimlar, arac, ek = [], [], None, []
    for k in root.attrib:
        if not k.startswith('{%s}' % _AKT_ADTCORE_NS):
            m.append('objectData@%s' % _enhs_yerel(k))
    for c in root:
        if c.tag == '{%s}link' % _ATOM_NS:
            ek.append('objectData/atom:link')
            continue
        if c.tag == '{%s}packageRef' % _AKT_ADTCORE_NS:
            spot['package'] = c.get('{%s}name' % _AKT_ADTCORE_NS)
        elif c.tag == '{%s}contentCommon' % _ENHS_NS:
            arac = c.get('{%s}toolType' % _ENHS_NS)
            if (c.get('{%s}internal' % _ENHS_NS) or 'false') != 'false':
                m.append('contentCommon@internal=%s' % c.get('{%s}internal' % _ENHS_NS))
            for k in c.attrib:
                if _enhs_yerel(k) in ('internal', 'internalFlagEditable'):
                    ek.append('contentCommon@%s' % _enhs_yerel(k))
            for u in c:
                if u.tag != '{%s}usages' % _ENHS_NS:
                    m.append('contentCommon/%s' % _enhs_yerel(u.tag))
                else:
                    ek.append('contentCommon/usages')   # sunucu doldurur; GONDERILMEZ
        elif c.tag == '{%s}contentSpecific' % _ENHS_NS:
            for bt in c:
                if bt.tag != '{%s}badiTechnology' % _ENHS_NS:
                    m.append('contentSpecific/%s' % _enhs_yerel(bt.tag))
                    continue
                for bl in bt:
                    if bl.tag != '{%s}badiDefinitions' % _ENHS_NS:
                        m.append('badiTechnology/%s' % _enhs_yerel(bl.tag))
                        continue
                    for bd in bl:
                        if bd.tag == '{%s}badiDefinition' % _ENHS_NS:
                            tanimlar.append(_enhs_tanim_ayristir(bd, m, ek))
                        else:
                            m.append('badiDefinitions/%s' % _enhs_yerel(bd.tag))
        else:
            m.append('objectData/%s' % _enhs_yerel(c.tag))
    if arac != 'BADI_DEF':
        m.append('contentCommon@toolType=%s' % arac)
    return {'spot': spot, 'tanimlar': tanimlar, 'modellenmeyen': m, 'sunucu_ek': ek}


def enhs_tanim_uygula(model, degisiklik):
    """Modele TEK tanim degisikligi uygula -> (yeni_model, yapilanlar). Girdi modeli DEGISMEZ.

    degisiklik: {'badi': AD (zorunlu), 'kaldir': bool, 'shorttext', 'interface', 'singleUse'
    ('true'/'false'), 'fallback': SINIF, 'fallback_kaldir': bool, 'ornek_ekle': [..],
    'ornek_kaldir': [..], 'filtre_ekle': [{'name','type','shorttext'}], 'filtre_kontrol':
    {FILTRE: DTEL}, 'filtre_kaldir': [..]}. Verilmeyen her alan GET'teki degeriyle KALIR.
    Gecersiz istek (olmayani kaldirmak, arabirimsiz yeni tanim, olculmemis filtre tipi) ValueError.
    """
    import copy
    yeni = copy.deepcopy(model)
    d = degisiklik or {}
    ad = (d.get('badi') or '').strip().upper()
    if not ad:
        raise ValueError('badi adi zorunlu')
    yap = []
    tanimlar = yeni['tanimlar']
    sira = [i for i, t in enumerate(tanimlar) if (t.get('name') or '').upper() == ad]
    if d.get('kaldir'):
        if not sira:
            raise ValueError('kaldirilacak BAdI tanimi yok: %s' % ad)
        del tanimlar[sira[0]]
        return yeni, ['tanim kaldirildi: %s' % ad]
    if sira:
        t = tanimlar[sira[0]]
    else:
        if not d.get('interface') or not d.get('shorttext'):
            raise ValueError('yeni BAdI tanimi %s icin --interface ve --shorttext zorunlu' % ad)
        t = dict(ENHS_TANIM_VARSAYILAN, name=ad, shorttext=None, interface=None,
                 defaultClass=None, sampleClasses=[], filters=[])
        tanimlar.append(t)
        yap.append('yeni tanim: %s' % ad)
    if d.get('shorttext') is not None:
        t['shorttext'] = d['shorttext']
        yap.append('shorttext')
    if d.get('interface'):
        t['interface'] = d['interface'].upper()
        yap.append('interface')
    if d.get('singleUse') is not None:
        t['singleUse'] = d['singleUse']
        yap.append('singleUse')
    if d.get('fallback') and d.get('fallback_kaldir'):
        raise ValueError('fallback hem verildi hem kaldiriliyor')
    if d.get('fallback'):
        t['defaultClass'], t['useFallbackClass'] = d['fallback'].upper(), 'true'
        yap.append('fallback')
    if d.get('fallback_kaldir'):
        if not t.get('defaultClass'):
            raise ValueError('kaldirilacak fallback sinifi yok (%s)' % ad)
        t['defaultClass'], t['useFallbackClass'] = None, 'false'
        yap.append('fallback kaldirildi')
    for c in d.get('ornek_kaldir') or []:
        c = c.upper()
        if c not in t['sampleClasses']:
            raise ValueError('kaldirilacak ornek sinif yok: %s' % c)
        t['sampleClasses'].remove(c)
        yap.append('ornek kaldirildi: %s' % c)
    for c in d.get('ornek_ekle') or []:
        if c.upper() not in t['sampleClasses']:
            t['sampleClasses'].append(c.upper())
            yap.append('ornek: %s' % c.upper())
    for fa in d.get('filtre_kaldir') or []:
        fa = fa.upper()
        konum = [i for i, f in enumerate(t['filters']) if (f.get('name') or '').upper() == fa]
        if not konum:
            raise ValueError('kaldirilacak filtre yok: %s' % fa)
        del t['filters'][konum[0]]
        yap.append('filtre kaldirildi: %s' % fa)
    for f in d.get('filtre_ekle') or []:
        fa, tip = (f.get('name') or '').strip().upper(), (f.get('type') or '').upper()
        if not fa:
            raise ValueError('filtre adi bos (SAP e037)')
        mevcut =[x for x in t['filters'] if (x.get('name') or '').upper() == fa]
        if mevcut:
            if tip and tip != (mevcut[0].get('type') or '').upper():
                raise ValueError('filtre %s tipi degistirilemez (%s -> %s; OLCULMEDI)'
                                 % (fa, mevcut[0].get('type'), tip))
            mevcut[0]['shorttext'] = f.get('shorttext')
            yap.append('filtre guncellendi: %s' % fa)
            continue
        if tip not in ENHS_FILTRE_TIPLERI:
            raise ValueError('filtre tipi %r OLCULMEDI (olculen: %s)' % (tip, ', '.join(ENHS_FILTRE_TIPLERI)))
        t['filters'].append({'name': fa, 'type': tip, 'shorttext': f.get('shorttext'), 'check': None})
        yap.append('filtre: %s' % fa)
    for fa, dtel in (d.get('filtre_kontrol') or {}).items():
        konum = [x for x in t['filters'] if (x.get('name') or '').upper() == fa.upper()]
        if not konum:
            raise ValueError('kontrolu verilen filtre yok: %s' % fa)
        konum[0]['check'] = dtel.upper() if dtel else None
        yap.append('filtre kontrolu: %s' % fa.upper())
    return yeni, yap


def enhs_kiyasla(beklenen, okunan):
    """Gonderilen model <-> readback modeli: modellenen alanlarda farklar listesi ([] = esit)."""
    fark = []
    for k in ('name', 'description', 'package'):
        b, o = beklenen['spot'].get(k), okunan['spot'].get(k)
        if k == 'name':
            b, o = (b or '').upper(), (o or '').upper()
        if b != o:
            fark.append('spot.%s: gonderilen=%r okunan=%r' % (k, b, o))
    bt = {(t.get('name') or '').upper(): t for t in beklenen['tanimlar']}
    ot = {(t.get('name') or '').upper(): t for t in okunan['tanimlar']}
    for ad in sorted(set(bt) | set(ot)):
        if ad not in ot:
            fark.append('tanim %s okunanda YOK' % ad)
            continue
        if ad not in bt:
            fark.append('tanim %s gonderilmedi ama okunanda VAR' % ad)
            continue
        for k in _ENHS_TANIM_OZN + ('interface', 'defaultClass', 'sampleClasses', 'filters'):
            if bt[ad].get(k) != ot[ad].get(k):
                fark.append('tanim[%s].%s: gonderilen=%r okunan=%r' % (ad, k, bt[ad].get(k), ot[ad].get(k)))
    return fark


# =============================================================================
# Source DRIFT guard (ADR 0016) — repo ↔ canlı SAP senkron
# =============================================================================

# srvd/srvb/bdef object_types.py'de merkezi DEĞİL (create_rap_service.py elle path
# kullanır). get_source_url bunlara ValueError verir → drift guard'ın bu tipleri de
# kapsaması için fallback REST-path map. Kaynak: create_rap_service.py SRVD_BASE +
# check_source_drift._TYPE_TO_ADT_PATH (tek doğruluk burada tutulur, validator kopyalar).
_DRIFT_FALLBACK_PATHS = {
    'srvd': 'ddic/srvd/sources',
    'srvb': 'ddic/srvb/services',
    'bdef': 'bo/behaviordefinitions',
}


def _resolve_source_url(object_name, object_type):
    """Obje için /source/main URL'i çöz; bilinmeyen tip → fallback map; yoksa None.

    Önce object_types.get_source_url (merkezi); ValueError ise srvd/srvb/bdef
    fallback. Hiçbiri yoksa None (çağıran drift kıyasını atlar)."""
    try:
        from object_types import get_source_url
        return get_source_url(object_name, object_type)
    except Exception:
        pass
    seg = _DRIFT_FALLBACK_PATHS.get((object_type or '').lower())
    if seg:
        return f'/sap/bc/adt/{seg}/{_adt_seg(object_name)}/source/main'
    return None


def detect_source_drift(object_url, object_name, object_type, client=None):
    """Repo dosyası ile canlı SAP AKTİF source ayrışıyor mu? (ADR 0016 M1)

    Push'tan ÖNCE çağrılır. Canlıdaki aktif source'u çeker (version='active'),
    objenin repo dosyasını bulur, normalize edip kıyaslar. Drift varsa push'u
    HARD-BLOCK etmek için is_drift=True döner (çağıran taraf push'u durdurur).

    Obje canlıda YOKsa (404) → yeni yaratım, drift YOK (GEÇ).
    Repo'da dosya yoksa → kıyas yapılamaz, drift YOK (GEÇ).
    Bağlantı/fetch hatası → GÜVENLİ tarafta drift YOK (push'u bricklememek için;
    asıl koruma push'un kendi hata yolu).

    Args:
        object_url: ADT obje URL'i (örn. /sap/bc/adt/ddic/srvd/sources/zsd001_ui_booking).
                    None ise object_name+object_type'tan türetilir.
        object_name: SAP obje adı (Z*/Y* ya da projede bildirilmiş /<NS>/).
        object_type: ADT obje tipi (srvd, ddls, cds, class, prog, ...).
        client: Mevcut SAPADTClient (yeniden bağlanmamak için). None → yeni yaratılır.

    Returns:
        (is_drift: bool, repo_path: str|None, diff_summary: str)
    """
    from source_drift import detect_drift_with_fetch  # lazy: hafif modül

    def _fetch_active():
        nonlocal client
        if client is None:
            client = SAPADTClient()
        url = object_url or _resolve_source_url(object_name, object_type)
        if not url:
            # tip hiçbir yolla çözülemedi → drift kıyası atlanır (üstte yakalanır)
            raise SAPADTError(f"source URL resolve edilemedi: type={object_type}")
        try:
            return client.get_object_source(url, version='active')
        except SAPObjectNotFoundError:
            return None  # canlıda yok → yeni yaratım

    result = detect_drift_with_fetch(object_name, _fetch_active, object_type=object_type)
    return result["is_drift"], result.get("repo_path"), result.get("diff_summary", "") or result.get("reason", "")


def sync_repo_from_live(object_url, object_name, object_type, client=None, force=False,
                        repo_file=None):
    """Pull-before-edit REPO SYNC: canlı aktif source'u repo dosyasına yaz.

    repo_file (Q352): hedef dosya açıkça biliniyorsa (kapının verdiği `--file`, sınıf
    alt-include'u, `--type auto`) ad-eşlemesi yapılmaz; verilmezse eski davranış.

    Repo dosyası yoksa yazmaz (yol tahmini yapmaz; yeni obje normal akışla eklenir).
    force=False iken yereldeki commit'lenmemiş değişikliği EZMEZ (FIX-B; write_repo_from_live
    uncommitted-local koruması → blocked_dirty). force=True bilerek canlıya döner.

    Returns:
        dict: {"written": bool, "repo_path": str|None, "reason": str, "blocked_dirty"?: bool}
              veya {"written": False, "reason": "..."} (fetch başarısızsa).
    """
    from source_drift import write_repo_from_live

    if client is None:
        client = SAPADTClient()
    url = object_url or _resolve_source_url(object_name, object_type)
    if not url:
        return {"written": False, "repo_path": None,
                "reason": f"source URL türetilemedi (type={object_type})"}
    try:
        live = client.get_object_source(url, version='active')
    except SAPObjectNotFoundError:
        return {"written": False, "repo_path": None,
                "reason": "canlı obje yok (404) — post-sync atlandı"}
    except Exception as exc:
        return {"written": False, "repo_path": None,
                "reason": f"canlı source çekilemedi ({exc}) — post-sync atlandı"}

    if repo_file is not None:
        return write_repo_from_live(object_name, live, object_type=object_type, force=force,
                                    repo_file=repo_file)
    return write_repo_from_live(object_name, live, object_type=object_type, force=force)
