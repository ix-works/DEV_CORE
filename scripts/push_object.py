#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Push local object changes to SAP (complete workflow: lock -> upload -> activate -> unlock).

Usage:
    python push_object.py --name ZCL_MY_CLASS --type class --transport TRXXXXX --cwd /path/to/project

With explicit source file:
    python push_object.py --name ZCL_MY_CLASS --type class --source-file /path/to/ZCL_MY_CLASS.abap --transport TRXXXXX --cwd /path/to/project
"""
import argparse
import re
import sys
from pathlib import Path

# Force UTF-8 output on Windows
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# Add scripts directory to path
script_dir = Path(__file__).parent
sys.path.insert(0, str(script_dir))

from sap_adt_lib import set_explicit_working_dir, get_explicit_working_dir
from sap_client import SAPClient
from object_types import is_class_include, is_fugr_include_type, push_ad_alani_hatasi

# ── #30③ (2026-08-29) — REDDEDİLEN TİP İÇİN YÖNLENDİRME ──────────────────────
# ⛔ `--type` choices GEVŞETİLMEDİ ve gevşetilmemeli. DDIC tiplerinin listede
# olmaması KUSUR DEĞİL, KORUYUCU: push_object source-based bir yoldur
# (lock → PUT .../source/main + If-Match). DDIC objelerinin bir kısmı XML-ZARF'tır
# (`dataelement`=.dtel.xml, `table`/`structure`=.tabl.xml) — `source/main` ucu YOKTUR;
# üstelik DTEL'de PUT bu sistemde bozuktur (`populate_dataelements.py` başlığı:
# "Update gerekirse: DELETE + tekrar CREATE (PUT bu sistemde broken)").
# Değişen TEK ŞEY: ret mesajı. Eskiden argparse çıplak "invalid choice" basıp exit 2
# veriyordu; operatör NEDEN reddedildiğini ve NEREYE gideceğini bilmiyordu.
# Aşağıdaki eşleme ÖLÇÜLDÜ (her script açılıp doğrulandı), tahmin değildir.
TIP_YONLENDIRME = {
    'dataelement':       'populate_dataelements.py',
    'domain':            'populate_domains.py',
    'table':             'populate_tables.py',
    'structure':         'create_structure.py',
    'cds':               'populate_cds_views.py',
    'function':          'create_function_module.py (yalnız SHELL) + '
                         'sap_adt_lib.set_function_module_source()',
    'servicedefinition': 'create_rap_service.py --step srvd',
}

# ── Q268② (2026-09-09) — YARATMA aracı ≠ GÜNCELLEME yolu ─────────────────────
# ⛔ Yukarıdaki tablo tek bir soruya cevap veriyordu: *"bu tipi NE YARATIR?"*.
# Operatörün elindeki soru ise çoğu zaman *"bu tipi NASIL GÜNCELLERİM?"*tir ve
# `cds` için bu İKİSİ AYNI ŞEY DEĞİLDİR — ölçülmüş vaka (2026-09-08, bir proje
# CDS'i): `--type ddls` reddedildi, not operatörü `populate_cds_views.py`'a
# gönderdi, o araç MEVCUT view'ı `[ATLANDI]` deyip hiçbir şey yazmadı. Yani
# yönlendirme "yanlış araç" değil **YANLIŞ İŞ İÇİN DOĞRU ARAÇ** öneriyordu;
# Q268'in yazma-tarafı onarımı (`populate_cds_views.py` sonuç kovaları) bu
# satırın YERİNE GEÇMEZ — o, sessizliği bozar; bu, operatörü en baştan doğru
# yola koyar. İkisi AYRI değişmezdir.
# OTORİTE, bu dosyanın tahmini değil playbook'un yazılı sınır cümlesidir:
#   `playbook/adt-cds.md:178` → "Batch (çok CDS): populate_cds_views.py.
#                                Mevcut CDS güncelle: doğrudan adt_push_source."
#   `playbook/adt-cds.md:198` → "…/ SAPClient.push_object(object_type='ddls',
#                                source_file=<yerel .cds>) — kaynağı DİSKTEN okut"
# ⚠ NİTELEYİCİ: bu tabloda BUGÜN tek üye var. "Diğer tiplerin güncelleme yolu
# yaratma yoluyla aynıdır" DEMİYORUZ — onlar ÖLÇÜLMEDİ (bulunamadı ≠ yok).
# Yeni üye eklerken playbook'ta yazılı bir sınır cümlesi göster; tahminle ekleme.
# ⚠ Degerler BILEREK ASCII: bu metin argparse HATA yolundan stderr'e gider ve
# `--type` reddi komsu notlarla ayni yuzeydedir (onlar da aksansiz yazilmistir).
# Aksanli yazmak, konsol kodlamasi UTF-8 olmayan bir kosumda notu kaybettirir —
# ve notun tek isi ZATEN goruntulenmek.
TIP_GUNCELLEME_YOLU = {
    'cds': ("MEVCUT view'i GUNCELLEMEK icin o araca GITME: batch uretici "
            "mevcut view'i ATLAR (yazmaz). Guncelleme yolu: "
            "mcp__sap-adt__adt_push_source (object_type='ddls') ya da "
            "SAPClient.push_object(object_type='ddls', source_file=<.cds>). "
            "Kaynak: playbook/adt-cds.md 17 (satir 178 ve 198)."),
}
# `source/main` ucu OLMAYAN, XML zarfı ile yazılan tipler (yukarıdakilerin alt kümesi).
# ⚠ `cds`/`function`/`servicedefinition` BU KÜMEDE DEĞİL — onlar source-based'dir,
# yalnızca kendi kanonik araçları vardır. Gerekçeyi karıştırma.
TIP_XML_ZARF = ('dataelement', 'domain', 'table', 'structure', 'tabletype')
# Kayıtlı ADT tipi ama bu repoda kanonik YARATMA aracı bulunmayanlar (ölçüldü:
# yalnız okuma/description yollarında geçiyorlar).
TIP_YAZICISI_YOK = ('metadataextension', 'accesscontrol', 'tabletype')


def tip_yonlendirme_notu(istenen):
    """Reddedilen `--type` için operatöre yol gösteren not (boş string = not yok)."""
    t = (istenen or '').strip().lower()
    # Esanlamli tipler de yonlendirilsin: olculdu 2026-09-03 -> `--type func`
    # ciplak "invalid choice" aliyordu (tabloda yalniz 'function' anahtari var),
    # yani operator NEREYE gidecegini yine ogrenemiyordu. Esanlamli tablosu
    # object_types'tan okunur; burada IKINCI bir kopya acilmaz.
    try:
        from object_types import OBJECT_TYPE_ALIASES
        t = OBJECT_TYPE_ALIASES.get(t, t)
    except Exception:
        pass
    if t == 'package':
        return ("[YONLENDIRME] 'package' bu araca EKLENMEZ: paket YARATMA ADR 0005-C ile "
                "YASAKTIR (create_package.py 2026-08-01'de silindi, geri eklenmez).")
    if t in TIP_YONLENDIRME:
        satir = (f"[YONLENDIRME] '{t}' push_object'e KASTEN kablolanmadi. "
                 f"Kanonik YARATMA araci: {TIP_YONLENDIRME[t]}")
        if t in TIP_XML_ZARF:
            satir += ("\n              Sebep: bu tip XML-ZARF objesidir ('source/main' ucu "
                      "YOK); push_object ise lock -> PUT source/main + If-Match yolundan gider.")
        # Q268②: yaratma aracına yönlendirmek, GÜNCELLEME isteğini karşılamaz.
        # Not TEK satırda birleşmez — operatör iki yolu AYIRT ETMELİDİR.
        if t in TIP_GUNCELLEME_YOLU:
            satir += f"\n[GUNCELLEME]  {TIP_GUNCELLEME_YOLU[t]}"
        return satir
    if t in TIP_YAZICISI_YOK:
        return (f"[YONLENDIRME] '{t}' kayitli bir ADT tipidir ama bu repoda kanonik bir "
                f"YARATMA araci YOK. Once playbook/adt-*.md oku; ad-hoc REST ile yazma.")
    return ''


# ── Q222② (2026-09-09) — PUSH'TA KAYNAK İZLENEBİLİRLİĞİ ──────────────────────
# ⛔ ESKİDEN: başarıda tek satır vardı — "[OK] Push completed successfully: <ad>".
# HANGİ dosyanın gittiği çıktıda YOKTU (`--source-file` verilmediğinde yol
# `sap_client` içinde TÜRETİLİR) ve `md5` bu dosyanın hiçbir yerinde geçmiyordu
# ⇒ "staging ↔ repo" kıyası yapılamıyordu. Bu deponun ölçülmüş dersi:
# **push ara-kopyası BAYATLAR ve readback bunu yapısal olarak GÖREMEZ** — readback
# canlıyı GÖNDERİLENLE kıyaslar, gönderilen yanlış dosyaysa ikisi de tutar.
# Değerleri alt katman üretir (`sap_client.kaynak_kimligi`), burası yalnız BASAR:
# ikinci bir md5 hesabı = ikinci bir doğruluk kaynağı = bayatlayacak kopya.
def kaynak_izi_satirlari(result, istenen_source_file=None):
    """result dict'inden `[KAYNAK] <yol> md5 <x>` satırlarını üret.

    ⚠ "ölçülemedi" ≠ "yok": alt katman yol/md5 üretmediyse SESSİZ KALINMAZ,
    açıkça `DOĞRULANAMADI` basılır (sessizlik, kanıtın var olduğu izlenimini verir).
    """
    if not isinstance(result, dict):
        result = {}
    yol = result.get('source_path') or istenen_source_file
    md5 = result.get('source_md5')
    md5s = result.get('source_md5_sent')
    satirlar = []
    if yol:
        satirlar.append(f"[KAYNAK] {yol}")
    else:
        satirlar.append("[KAYNAK] DOĞRULANAMADI — alt katman kaynak yolunu "
                        "bildirmedi (hangi dosyanın push edildiği ÇIKTIDAN "
                        "KURULAMAZ).")
    if md5:
        satirlar.append(f"         md5(dosya)      = {md5}")
    elif yol:
        satirlar.append("         md5(dosya)      = DOĞRULANAMADI "
                        "(dosya baytları okunamadı)")
    if md5s and md5s != md5:
        satirlar.append(f"         md5(gönderilen) = {md5s}"
                        f"  (satır sonu çevrimi CRLF->LF)")
    return satirlar


# ── DEV_CORE Issue #423 (2026-11-12) — 409 UYARISI GERÇEK YANITI ÖRTMESİN ─────
# Ölçülen vaka: biçim-1 PUT'u 400 `OO_SOURCE_BASED 011` (içerik reddi) aldı, sonraki biçimler
# kendi kilidimize çarpıp 409 `CTS_WBO_API 019` aldı; çıktı yalnız 409'u ve "başka geliştiricinin
# transport'u" uyarısını gösterdi, teşhis kilit yönünde yürüdü. İki kural:
#   ① denemelerden biri 409-DIŞI bir hata aldıysa önce O yanıt gösterilir;
#   ② 409 gövdesindeki T100KEY-V3 (transport) + V4 (kullanıcı) bu push'un transport'u ve
#      oturum kullanıcısıysa "başka geliştirici" iddiası BASILMAZ (kullanıcı adı basılmaz).
#   Biri okunamazsa eski (muhafazakâr) uyarı aynen basılır.
def onceki_farkli_hatalar(denemeler):
    """[(biçim, kod, öz)] içinde 409 ve 2xx DIŞI kodlu denemeler (sıra korunur)."""
    out = []
    for d in denemeler or []:
        try:
            kod = int(d[1])
        except Exception:
            continue
        if kod != 409 and not (200 <= kod < 300):
            out.append(d)
    return out


_KULLANICI_MASKESI = '<KULLANICI>'   # sap_adt_lib.kimlik_maskele'nin oturum kullanıcısı yerine yazdığı


def kendi_kilidimiz_mi(t100, transport, kullanici):
    """409'un T100KEY-V3'ü == bu transport VE V4 == oturum kullanıcısı mı? Biri yoksa False.

    `t100` = sonuçtaki `error_t100` (istisna ANINDA TAM gövdeden ayrıştırılmış; PR #427 F1 —
    eskiden `[:500]` kesilmiş gövdeden okunuyordu, gerçek 409'da V3/V4 kesimin ötesindeydi).
    Değerler maskelidir (F7): oturum kullanıcısı `<KULLANICI>` olur ⇒ V4 bu maskeyse ya da
    (maskelenmemişse) kullanıcı adıyla aynıysa eşleşir. Kullanıcı bilinmiyorsa False (muhafazakâr)."""
    t100 = t100 if isinstance(t100, dict) else {}
    v3, v4 = t100.get('T100KEY-V3'), t100.get('T100KEY-V4')
    if not (v3 and v4 and transport and kullanici):
        return False
    v4 = str(v4).strip()
    return str(v3).strip().upper() == str(transport).strip().upper() and \
        (v4 == _KULLANICI_MASKESI or v4.upper() == str(kullanici).strip().upper())


class _YonlendirenParser(argparse.ArgumentParser):
    """`--type` reddini AYNEN korur (exit 2), yalnız mesaja yönlendirme ekler."""

    def error(self, message):
        if '--type' in message and 'invalid choice' in message:
            m = re.search(r"invalid choice: '([^']*)'", message)
            not_ = tip_yonlendirme_notu(m.group(1) if m else '')
            if not_:
                message = f"{message}\n\n{not_}"
        super().error(message)          # usage + mesaj -> stderr, exit 2 (DEĞİŞMEDİ)


def main():
    parser = _YonlendirenParser(
        description='Push local object changes to SAP (lock -> upload -> activate -> unlock)'
    )
    parser.add_argument('--name', required=True,
                       help='Object name (e.g., ZCL_MY_CLASS)')
    parser.add_argument('--type', default='class',
                       choices=['class', 'clas', 'interface', 'intf', 'program', 'prog',
                               'report', 'include', 'incl', 'functiongroup', 'fugr',
                               # 2026-08-10 KUSUR-4: sinif ALT-INCLUDE'lari bu listede
                               # HIC YOKTU -> `--type ccau` argparse tarafindan reddediliyor,
                               # operator ham HTTP atmak zorunda kaliyor ve POST/PUT
                               # asimetrisine (KUSUR-5/6) carpiyordu.
                               'testclasses', 'ccau', 'implementations', 'ccimp',
                               'definitions', 'ccdef', 'macros', 'ccmac',
                               # Q383 (2026-11-07): fonksiyon grubu include'u (FUGR/I, ör. SE54
                               # TMG olay include'u). `include` (PROG/I) yolu bunu KILITLEYEMEZ
                               # (403 TK/103); grup adi --group ile ACIK verilir.
                               'fugr-include', 'fugr_include'],
                       help='Object type (default: class). ccau/ccimp/ccdef/ccmac = '
                            'sinif alt-include (--name ANA SINIF adidir). fugr-include = '
                            'fonksiyon grubu include-u (--name INCLUDE adi, --group ZORUNLU, '
                            '--source-file ZORUNLU)')
    parser.add_argument('--group',
                       help='Fonksiyon grubu (yalniz --type fugr-include; include adindan '
                            'TURETILMEZ)')
    parser.add_argument('--transport',
                       help='Transport request number (e.g., TRXXXXXX)')
    parser.add_argument('--source-file',
                       help='Full path to local source file (optional, auto-detected if not provided)')
    parser.add_argument('--cwd', help='Working directory containing .conn_adt')
    args = parser.parse_args()

    if args.cwd:
        set_explicit_working_dir(args.cwd)

    # Q383: grup YALNIZ fugr-include'da anlamlidir; eksik/yersiz grup argparse diliyle reddedilir
    # (exit 2) — sessizce yok sayilip `programs/includes` yoluna dusulmez.
    if is_fugr_include_type(args.type):
        if not args.group:
            parser.error("--type fugr-include icin --group <FG> ZORUNLU (grup include adindan "
                         "turetilmez)")
        if not args.source_file:
            parser.error("--type fugr-include icin --source-file ZORUNLU (FUGR include'u icin "
                         "yerel dosya adi konvansiyonu yok)")
    elif args.group:
        parser.error("--group yalniz --type fugr-include ile kullanilir")

    # ADR 0005-A (#453): ad kapisi baglanti/transport/kilit adimlarindan ONCE. Karar ve red metni
    # TEK kaynakta (`object_types.push_ad_alani_hatasi` -> `ad_politikasi.musteri_adi_mi`); SAPClient
    # katmani ayni kapiyi yeniden kosar (CLI disi cagiranlar icin). fugr-include: grup + include
    # kapisi `push_fugr_include` icindedir (`fugr_include_ad_alani_hatasi`) — burada ikinci kopya YOK.
    # Sinif alt-include'unda (ccau/ccimp/...) --name ANA SINIF adidir.
    if not is_fugr_include_type(args.type):
        ad_hatasi = push_ad_alani_hatasi(
            args.name, 'class' if is_class_include(args.type) else args.type,
            root=get_explicit_working_dir())
        if ad_hatasi:
            print(f"[BLOCK] {ad_hatasi}")
            return 2

    if not args.transport:
        print("[FAIL] --transport is required.")
        print("[INFO] You MUST run list_transports.py --modifiable-only and ASK the user which transport to use.")
        print("[INFO] NEVER assume, fabricate, or reuse a transport number from memory.")
        return 1

    try:
        client = SAPClient()
        # Sinif alt-include'u (ccau/ccimp/...) AYRI bir yoldur: bagimsiz obje degildir,
        # URL'i ana sinifin adini gerektirir ve yazimi POST-then-PUT sirasi ister
        # (playbook/adt-classes.md 24.8). --name burada ANA SINIF adidir.
        if is_fugr_include_type(args.type):
            result = client.push_fugr_include(
                include_name=args.name,
                group=args.group,
                transport=args.transport,
                source_file=args.source_file
            )
        elif is_class_include(args.type):
            result = client.push_class_include(
                class_name=args.name,
                include_kind=args.type,
                transport=args.transport,
                source_file=args.source_file
            )
        else:
            result = client.push_object(
                object_name=args.name,
                object_type=args.type,
                transport=args.transport,
                source_file=args.source_file
            )
    except Exception as e:
        print("")
        print("=" * 60)
        print(f"[FAIL] PUSH FAILED - object {args.name} was NOT pushed to SAP")
        print("=" * 60)
        print(f"[ERROR] {type(e).__name__}: {e}")
        print("")
        print("[ACTION REQUIRED] Do NOT tell the user the push succeeded.")
        print("[ACTION REQUIRED] Report this failure to the user and ask how to proceed.")
        print("[ACTION REQUIRED] Do NOT call push_object.py again without user confirmation.")
        print("[ACTION REQUIRED] Each retry creates new SAP transport tasks (ghost transports).")
        print("=" * 60)
        return 1

    # result is a dict with 'success' key (or True/False for backward compat)
    success = result.get('success') if isinstance(result, dict) else bool(result)

    kaynak_izi = kaynak_izi_satirlari(result, args.source_file)

    # ⛔ Q312 (2026-09-13): aktivasyon-öncesi sözdizimi ön-kontrolü ÖLÇÜLEMEDİYSE hükmün
    # YANINA basılır (alt katmanın satırı akışın çok yukarısında kalır). Push'u DURDURMAZ.
    onkontrol_izi = []
    if isinstance(result, dict) and result.get('syntax_precheck') == 'olculemedi':
        onkontrol_izi.append(
            "[UNVERIFIED] PUSH SOZDIZIMI ON-KONTROLU OLCULEMEDI (%s) -- 'sozdizimi temiz' DEGILDIR; "
            "aktivasyon hukmu ayri kapidir." % (result.get('sozdizimi_sebep') or 'sebep bildirilmedi'))

    if success:
        print(f"[OK] Push completed successfully: {args.name}")
        # Q222②: NE gittiğini yazmayan bir "[OK]" doğrulanamaz. Yol + md5 BAŞARI
        # dalında da basılır — asıl kıyas (staging ↔ repo) tam burada yapılır.
        for satir in kaynak_izi:
            print(satir)
        for satir in onkontrol_izi:
            print(satir)
        return 0
    else:
        error = result.get('error', '') if isinstance(result, dict) else ''
        error_type = result.get('error_type', '') if isinstance(result, dict) else ''
        print("")
        print("=" * 60)
        print(f"[FAIL] PUSH FAILED - object {args.name} was NOT pushed to SAP")
        print("=" * 60)
        if error:
            print(f"[ERROR] {error}")
        if error_type:
            print(f"[ERROR TYPE] {error_type}")
        # Q222②: hata dalında da HANGİ dosyanın denendiği yazılır — "yanlış dosyayı
        # push ediyordum" teşhisi aksi hâlde çıktıdan KURULAMAZ.
        for satir in kaynak_izi:
            print(satir)
        for satir in onkontrol_izi:
            print(satir)
        print("")
        print("[ACTION REQUIRED] Do NOT tell the user the push succeeded.")
        print("[ACTION REQUIRED] Report this failure to the user and ask how to proceed.")
        print("[ACTION REQUIRED] Do NOT call push_object.py again without user confirmation.")
        print("[ACTION REQUIRED] Each retry may create new SAP transport tasks (ghost transports).")
        if error_type in ('SAPTransportError', 'SAPAuthenticationError'):
            print("[HINT] Run list_transports.py --modifiable-only and ask the user to pick a valid transport.")
        # Issue #423 ①: 409-dışı hata alan deneme varsa ÖNCE o gösterilir (409 türev olabilir).
        _denemeler = result.get('put_denemeleri') if isinstance(result, dict) else None
        _farkli = onceki_farkli_hatalar(_denemeler)
        if _farkli and str(_denemeler[-1][1]) == '409':
            print("[HINT] Son yanit 409 olsa da su deneme(ler) 409-DISI hata aldi -- ONCE O YANITA BAK:")
            for d in _farkli:
                print(f"         {d[0]} -> {d[1]} -> {d[2]}")
            print("[HINT] Sonraki 409, ilk denemenin biraktigi duruma (kendi kilidimiz) carpmis olabilir.")
        # PR #427 F1: PUT 409'u (set_object_source → SAPADTError, son deneme 409) da AYNI 409
        # kararından geçer — eskiden yalnız kilit-adımı 409'u (SAPLockError) bu dala giriyordu,
        # PUT 409'da ne "kendi kilidimiz" ne de "baska gelistiricinin transport'unu kullanma" uyarısı basılıyordu.
        _put_409 = bool(_denemeler) and str(_denemeler[-1][1]) == '409'
        if error_type == 'SAPLockError' or _put_409:
            _t100 = result.get('error_t100') if isinstance(result, dict) else None
            _kullanici = getattr(getattr(client, 'adt_client', None), 'user', None)
            if ('409' in error or _put_409) and kendi_kilidimiz_mi(_t100, args.transport, _kullanici):
                # Issue #423 ②: çakışan transport + kullanıcı bu push'un kendisi.
                print("[HINT] 409 govdesindeki transport (V3) bu push'un transport'u, kullanici (V4) "
                      "bu oturumun kullanicisi -- cakisma KENDI kilidimizle; baska gelistirici YOK.")
                print("[HINT] Once ayni push'un onceki/paralel denemesine bak (yukaridaki denemeler, "
                      "acik kalmis oturum). SM12'de kilidi KONTROL ET; silme karari kullanicidadir "
                      "(ADR 0005-C).")
            elif '409' in error or _put_409 or 'transport' in error.lower() or 'CORRNR' in error:
                print("[HINT] Transport conflict: object is locked under a different transport.")
                print("")
                print("=" * 60)
                print("[CRITICAL] DO NOT re-push using the transport number from this error message.")
                print("[CRITICAL] That transport may belong to ANOTHER developer (different owner).")
                print("[CRITICAL] Using it would silently inject your changes into their transport request.")
                print("")
                print("[ACTION REQUIRED] STOP. Report the conflict to the user.")
                print("[ACTION REQUIRED] Run list_transports.py --modifiable-only and SHOW the list.")
                print("[ACTION REQUIRED] ASK the user which transport to use. Wait for their answer.")
                print("[ACTION REQUIRED] NEVER pick a transport yourself.")
                print("")
                # ADR 0005-C (Q362 kardeşi): enqueue kilidi SİLMEK ajanın işi değildir —
                # metin yalnız "KONTROL ET" der, silme kararı kullanıcıdadır.
                print("[MANUAL FIX] If object is stuck (user decides; agent does NOT act):")
                print("  1. SM12 -> CHECK the enqueue lock for this object "
                      "(KONTROL ET; silme karari kullanicida, ADR 0005-C)")
                print("  2. SE01/SE09 -> move object from conflicting transport to the correct one")
                print("  3. Retry push only after user confirms which transport to use")
                print("=" * 60)
            else:
                print("[HINT] Object may be locked by another user. Ask user to check SM12.")
        if error_type == 'SAPActivationError':
            print("[HINT] Run syntax_check.py --name %s to diagnose." % args.name)
        print("=" * 60)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
