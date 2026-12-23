#!/usr/bin/env python3
"""
SAP ABAP Object Types Helper
Centralized mapping of object types to URLs and metadata
"""
import sys

# Windows konsolu/pipe'i cp1252'dir: non-ASCII basmak UnicodeEncodeError ile COKER
# (exit 1 -> gercek FAIL'den ayirt edilemez). C-ENC-01 / check_console_utf8.py
for _akis in (sys.stdout, sys.stderr):
    try:
        _akis.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:
        pass

# Object type mappings
OBJECT_TYPES = {
    'class': {
        'adt_type': 'CLAS/OC',
        'url_path': 'oo/classes',
        'xml_namespace': 'class',
        'description': 'ABAP Class',
        'supports_create': True,
        'file_extension': '.clas.abap'
    },
    'interface': {
        'adt_type': 'INTF/OI',
        'url_path': 'oo/interfaces',
        'xml_namespace': 'interface',
        'description': 'ABAP Interface',
        'supports_create': True,
        'file_extension': '.intf.abap'
    },
    'program': {
        'adt_type': 'PROG/P',
        'url_path': 'programs/programs',
        'xml_namespace': 'program',
        'description': 'ABAP Program (Report)',
        'supports_create': True,
        'file_extension': '.prog.abap'
    },
    'include': {
        'adt_type': 'PROG/I',
        'url_path': 'programs/includes',
        'xml_namespace': 'include',
        'description': 'ABAP Include',
        'supports_create': True,
        'file_extension': '.prog.abap'
    },
    'functiongroup': {
        'adt_type': 'FUGR/F',
        'url_path': 'functions/groups',
        'xml_namespace': 'functiongroup',
        'description': 'Function Group',
        'supports_create': True,
        'file_extension': '.fugr.abap'
    },
    # GENERIC URL YOK -- `url_path: None` BILINCLIDIR (Q221/Q228; canli olculdu
    # 2026-09-03, DEV, salt-GET):
    #     /sap/bc/adt/functions/modules/<fm>                           -> HTTP 404 (26 bayt)
    #     /sap/bc/adt/functions/groups/<fg>/fmodules/<fm>              -> HTTP 406 (obje VAR)
    #     /sap/bc/adt/functions/groups/<fg>/fmodules/<fm>/source/main  -> HTTP 200 (27721 bayt)
    # ⚠ 406 UCUN değil ACCEPT başlığının sonucudur (Q261, 2026-09-13): çıplak uç core.v1 /
    # application/xml ile 406, `application/vnd.sap.adt.functions.fmodules.v3+xml` ile 200.
    # ÇALIŞAN OKUMA KANALI: `SAPClient.resolve_function_module` / `read_function_module`
    # (grup, arama indeksinden okunur) — MCP `adt_get`/`adt_where_used` `func` dalı bunu kullanır.
    # Bu tablo eskiden birinci satiri uretiyordu; 404 "obje YOK" diye okunuyordu (sessiz
    # yanlis teshis). url_path'i 'functions/groups' YAPMAK COZUM DEGIL: dogru uc FONKSIYON
    # GRUBUNU icerir ve grup adi FM adindan TURETILEMEZ -> tek-parametreli
    # get_object_url(name, type) onu URETEMEZ. Ayni yapisal gerekce sinif alt-include'larinda
    # da vardir (bkz. CLASS_INCLUDE_TYPES basligi); orada cozum "tabloya KOYMA + yonlendiren
    # ValueError" idi. Burada girdi KALIR (adt_type/file_extension/_TYPE_TO_SUBDIR tuketicileri
    # var) ama URL uretimi FAIL-CLOSED: yanlis adres uretmektense anlasilir ret.
    'function': {
        'adt_type': 'FUNC/FF',
        'url_path': None,
        'xml_namespace': 'function',
        'description': 'Function Module',
        'supports_create': False,  # Use create_function_module() instead (requires function group)
        'file_extension': '.func.abap',
        'generic_url_ret': (
            "FM'in ADT ucu fonksiyon grubunu ICERIR "
            "(/sap/bc/adt/functions/groups/<FG>/fmodules/<FM>[/source/main]) ve grup adi FM "
            "adindan TURETILEMEZ. Yaz: sap_adt_lib.SAPADTClient.set_function_module_source(); "
            "yarat: scripts/create_function_module.py; oku / where-used: MCP adt_get / "
            "adt_where_used (object_type='func'; grubu SAPClient.resolve_function_module "
            "cozer); ATC: adt_search_objects ile GERCEK URI'yi al ve o URI ile cagir. "
            "Bkz. playbook/adt-fugr-functions.md."
        ),
    },
    # DDIC types
    'dataelement': {
        'adt_type': 'DTEL/DE',
        'url_path': 'ddic/dataelements',
        'xml_namespace': 'dataelement',
        'description': 'Data Element',
        'supports_create': True,
        'file_extension': '.dtel.xml'
    },
    'domain': {
        'adt_type': 'DOMA/DD',
        'url_path': 'ddic/domains',
        'xml_namespace': 'domain',
        'description': 'Domain',
        'supports_create': True,
        'file_extension': '.doma.xml'
    },
    'table': {
        'adt_type': 'TABL/DT',
        'url_path': 'ddic/tables',
        'xml_namespace': 'table',
        'description': 'Database Table',
        'supports_create': True,
        'file_extension': '.tabl.xml'
    },
    'structure': {
        'adt_type': 'TABL/DS',
        'url_path': 'ddic/structures',
        'xml_namespace': 'structure',
        'description': 'Structure',
        'supports_create': True,
        'file_extension': '.tabl.xml'
    },
    'tabletype': {
        'adt_type': 'TTYP/DA',
        'url_path': 'ddic/tabletypes',
        'xml_namespace': 'tabletype',
        'description': 'Table Type',
        'supports_create': True,
        'file_extension': '.ttyp.xml'
    },
    'cds': {
        'adt_type': 'DDLS/DF',
        'url_path': 'ddic/ddl/sources',
        'xml_namespace': 'ddl',
        'description': 'CDS View (DDL Source)',
        'supports_create': True,
        'file_extension': '.ddls.asddls'
    },
    'metadataextension': {
        'adt_type': 'DDLX/EX',
        'url_path': 'ddic/ddlx/sources',
        'xml_namespace': 'ddlx',
        'description': 'CDS Metadata Extension (DDLX)',
        'supports_create': True,
        'file_extension': '.ddlx.asddlxs'
    },
    'accesscontrol': {
        'adt_type': 'DCLS/DL',
        'url_path': 'acm/dcl/sources',
        'xml_namespace': 'dcl',
        'description': 'CDS Access Control (DCL)',
        'supports_create': True,
        'file_extension': '.dcls.asdcls'
    },
    # RAP service definition — source-based DDL (/source/main), CDS gibi push/get/activate.
    'servicedefinition': {
        'adt_type': 'SRVD/SRV',
        'url_path': 'ddic/srvd/sources',
        'xml_namespace': 'srvd',
        'description': 'Service Definition',
        'supports_create': True,
        'file_extension': '.srvd'
    },
    'package': {
        'adt_type': 'DEVC/K',
        'url_path': 'packages',
        'xml_namespace': 'package',
        'description': 'ABAP Package',
        'supports_create': True,
        'file_extension': ''
    },
    # BAdI enhancement spot (ENHS/XSB) — Q402 / DEV_CORE #415. URL `sap_adt_lib.enhs_spot_url`
    # ile AYNI bicim (`/enhancements/enhsxsb/<kucuk harf, %2f kodlu>`). ⛔ ISLEM-IZINLI GIRDI:
    # `generic_islemler` listesi DISINDAKI her cagiran (`islem` vermeyen ya da baska islem veren)
    # `get_object_url`'den ValueError alir — yeni tip bir yolu ISTEMEDEN "destekleniyor"a
    # cevirmesin. Olculen gerekce (2026-11-11, salt-okur, SAP_BASIS 758):
    #   · aktivasyon: `adt_activate` tek-obje yolu worklist'i tip `ENHS/XSB` ile sorar, worklist spot'u
    #     `ENHS/XS` olarak listeler (#413) ⇒ inaktif spot "dogrulandi" gorunurdu (sahte-yesil).
    #     Kanonik yol: `populate_badi_spot.py` / `SAPADTClient.activate_enhancement_spot`.
    #   · kaynak: spot'un `/source/main` ucu YOK (belge XML'dir) — yazma `populate_badi_spot.py`.
    #   · atc: var olan bir Z spot'u, standart bir spot, VAR OLMAYAN spot ve VAR OLMAYAN sinif
    #     dordu de AYNI sonucu verdi (`FINDING_STATS 0,0,0`, bos `objects`); kontrol grubu
    #     bulgulu bir Z sinif `0,0,1` + 1 obje ⇒ ENHS'te "0 bulgu" yokluktan AYIRT EDILEMEZ.
    #   · metadata: GET 200 yalniz `Accept: */*` ile (classes v2/v4, core.v1, application/xml 406);
    #     var olmayan spot `*/*` ile 404 ⇒ varlik/yokluk okunur.
    #   · kilit: `GET /sap/bc/adt/locks?objectRef=` bu sistemde SINIFTA DA 404 ⇒ `adt_lock_check`
    #     spot'u tanir ama `kilit_belirsiz` doner (durust; ENHS'e ozgu degil).
    #   · silme: kilit (nesne URL'i `_action=LOCK`) -> DELETE 200 — #413'te 816'da olculdu; core
    #     `delete_object` yolunun ENHS'teki canli kosusu Q402 olcum betigiyle (lider/adt-gateway).
    'enhancementspot': {
        'adt_type': 'ENHS/XSB',
        'url_path': 'enhancements/enhsxsb',
        'xml_namespace': 'enhs',
        'description': 'BAdI Enhancement Spot',
        'supports_create': False,  # yarat/yaz/aktive: scripts/populate_badi_spot.py
        'file_extension': '',
        'generic_islemler': ('silme', 'kilit', 'metadata'),
        'generic_url_ret': (
            "BAdI enhancement spot (ENHS/XSB) genel ADT yolunda YALNIZ silme / kilit sorgusu / "
            "metadata okumasi icin adreslenir. Yaratma, tanim yazma, aktivasyon ve okuma: "
            "scripts/populate_badi_spot.py (lib: SAPADTClient.get/create/write/"
            "activate_enhancement_spot). Bkz. playbook/adt-enhancement-spot-badi.md."
        ),
        'islem_ret': {
            'kaynak': (
                "BAdI enhancement spot'un kaynak (/source/main) ucu YOKTUR — belge XML'dir "
                "(application/vnd.sap.adt.enh.enhs.v2+xml). Okuma/yazma: "
                "scripts/populate_badi_spot.py --show / --spec. "
                "Bkz. playbook/adt-enhancement-spot-badi.md."
            ),
            'atc': (
                "ENHS icin ATC KAPSAM DISI: SAP bir spot icin 'FINDING_STATS 0,0,0' + bos obje "
                "listesi dondurur ve bu sonuc VAR OLMAYAN bir objeninkiyle AYNIDIR (olculdu "
                "2026-11-11) — '0 bulgu' TEMIZ anlamina gelmez, ATC istegi gonderilmedi. Spot "
                "dogrulamasi: populate_badi_spot.py readback + aktivasyon hukmu; BAdI arabirimi ve "
                "siniflari icin ATC'yi o objelerde (class/interface) kos."
            ),
        },
    },
}

#: `get_object_url(..., islem=...)` icin bilinen islem adlari (yalniz belgeleme + yazim hatasi
#: denetimi). Bir tip `generic_islemler` TASIMIYORSA islem YOK SAYILIR (eski davranis birebir).
GENERIC_ISLEM_ADLARI = ('silme', 'kilit', 'metadata', 'atc', 'kaynak')

# Aliases for convenience
OBJECT_TYPE_ALIASES = {
    'clas': 'class',
    'intf': 'interface',
    'prog': 'program',
    'fugr': 'functiongroup',
    'func': 'function',
    'incl': 'include',
    'report': 'program',
    # DDIC aliases
    'dtel': 'dataelement',
    'doma': 'domain',
    'tabl': 'table',
    'ttyp': 'tabletype',
    # CDS aliases
    'ddls': 'cds',
    'ddl': 'cds',
    'cdsview': 'cds',
    'ddlx': 'metadataextension',
    'mde': 'metadataextension',
    'dcls': 'accesscontrol',
    'dcl': 'accesscontrol',
    # Service definition aliases
    'srvd': 'servicedefinition',
    'srv': 'servicedefinition',
    # Package alias
    'devc': 'package',
    # BAdI enhancement spot (Q402) — #415'te kullanici `enhs` yazdi
    'enhs': 'enhancementspot',
    'enhsxsb': 'enhancementspot',
    'enhs/xsb': 'enhancementspot',
}


def normalize_object_type(object_type):
    """Normalize object type string to canonical form"""
    if not object_type:
        return 'class'  # Default

    obj_type = object_type.lower().strip()

    # Check aliases first
    if obj_type in OBJECT_TYPE_ALIASES:
        return OBJECT_TYPE_ALIASES[obj_type]

    # Check direct match
    if obj_type in OBJECT_TYPES:
        return obj_type

    # Fonksiyon grubu include'u mu? (Q383) — URL'i GRUBU icerir, grup adi include adindan
    # TURETILEMEZ ⇒ tek-parametreli get_object_url() onu uretemez (FM ile ayni gerekce).
    if obj_type in FUGR_INCLUDE_TYPES:
        raise ValueError(
            f"'{object_type}' bir FONKSIYON GRUBU INCLUDE'udur (FUGR/I). get_object_url() onu "
            f"uretemez: URL grubu icerir (/functions/groups/<FG>/includes/<INCL>) ve grup adi "
            f"include adindan TURETILEMEZ. Kullan: get_fugr_include_url(<FG>, <INCL>) / "
            f"SAPClient.push_fugr_include() / push_object.py --type fugr-include --group <FG>."
        )

    # Sinif ALT-INCLUDE'u mu? (ccau/ccimp/...) — bunlar bagimsiz obje DEGILDIR, bu
    # yuzden OBJECT_TYPES'a KOYULMAZ (URL'leri ana sinifin adini gerektirir; tek
    # parametreli get_object_url() onlari uretemez). Ayri bir yol vardir; hata
    # mesaji cagirani oraya gondersin ki "desteklenmiyor" diye okunmasin.
    if obj_type in CLASS_INCLUDE_TYPES or obj_type in CLASS_INCLUDE_ALIASES:
        raise ValueError(
            f"'{object_type}' bir SINIF ALT-INCLUDE'udur (bagimsiz obje degil). "
            f"get_object_url() onu uretemez: URL ana sinifin adini gerektirir "
            f"(/oo/classes/<CLS>/includes/<seg>). "
            f"Kullan: get_class_include_url(<CLS>, '{obj_type}') / "
            f"SAPClient.push_class_include(). Bkz. playbook/adt-classes.md 24.8."
        )

    # Unknown type
    raise ValueError(f"Unsupported object type: {object_type}. Supported: {', '.join(OBJECT_TYPES.keys())}")


# =============================================================================
# SINIF ALT-INCLUDE'LARI (ccau / ccimp / ccdef / ccmac) — TEK KAYNAK
# =============================================================================
# NEDEN AYRI TABLO: bunlar bagimsiz SAP objesi DEGILDIR. ADT'de ana sinifin ALTINDA
# yasarlar (/oo/classes/<CLS>/includes/<segment>) ve URL'leri IKI ad ister. OBJECT_TYPES
# girdileri tek-parametreli `get_object_url(name, type)` ile uretildigi icin buraya
# konamazlar; ayri tablo + ayri URL uretici bilincli.
#
# ⛔ 2026-08-10 KUSUR-4: bu tablo HIC YOKTU. Sonuc: `push_object.py` testclasses'i
# TANIMIYORDU (--type choices'ta yok), `normalize_object_type` ValueError firlatiyordu
# ve operator el yordamiyla ham HTTP atmak zorunda kaldi -> dogrudan KUSUR-5/6'ya
# (POST govdeyi yok sayiyor / var olana POST 500) carpti. Yani uc kusur TEK SINIFTIR:
# *push zinciri sinif alt-include'unu bir kavram olarak tanimiyordu.*
#
# 'olculdu' alani DURUSTLUK ICINDIR — hangi segment adinin bu evde CANLI dogrulandigi:
#   testclasses    : ÖLÇÜLDÜ (playbook/adt-classes.md 24.8; 2026-07-29 201/500/56-bayt
#                    olcumu + 2026-08-10'da bir Z sinifinin .ccau include'u canliya girdi)
#   implementations: ÖLÇÜLDÜ (Q283) — 2026-09-11 YAZMA yolu (PUT 82411 bayt + readback ETag +
#                    ATC bulgu konumu `includes/implementations`) ve 2026-09-13 salt-GET
#                    HTTP 200 (iki Z sinifi: 1914 / 2006 bayt, ETag var)
#   definitions    : ÖLÇÜLDÜ (Q283) — 2026-09-13 salt-GET HTTP 200, 165 bayt (iki Z sinifi, ETag var)
#   macros         : ÖLÇÜLDÜ (Q283) — 2026-09-13 salt-GET HTTP 200, 106 bayt (iki Z sinifi, ETag var)
#   ⚠ definitions/macros icin olculen SEGMENT ADIDIR (uc cozuluyor + icerik donuyor);
#     bu iki segmentte YAZMA (PUT) yolu bu evde OLCULMEDI.
#   KONTROL GRUBU (ayni tur, ayni siniflar): sinif metadata'sinin `includeType` listesinde
#     OLMAYAN `testclasses` -> HTTP 404 · uydurma segment adi -> HTTP 400 (404 DEGIL) ⇒ 200
#     her segmente donmuyor. Yeni segment eklersen ayni yontemle olc (tahmini "olculdu" yazma).
#   Q352 (2026-09-26) salt-GET YENIDEN olculdu (`?version=active`, iki Z sinifi): implementations
#     200 (repo dosyasiyla normalize-esit) · testclasses 200 (esit) · definitions 200 · macros 200 ·
#     testclasses'i OLMAYAN sinifta 404 · uydurma segment 400 · include + `/source/main` 404.
#
# `abapgit_extension`: ayni include'un abapGit adlandirmasi (`.clas.locals_imp.abap` ...).
# Repo dosya adindan include TURUNU cozen tek yer `class_include_kind_from_filename()`dir;
# `source_drift._CLASS_SUBSOURCE_MARKERS` ve `pull_before_edit` bu tablodan TURETIR (Q352:
# eskiden iki ayri literal vardi — biri buyuyunce digeri sessizce eksik kalirdi).
CLASS_INCLUDE_TYPES = {
    'testclasses': {
        'segment': 'testclasses',
        'abap_include': 'CCAU',
        'file_extension': '.ccau.abap',
        'abapgit_extension': '.clas.testclasses.abap',
        'description': 'Class test include (ABAP Unit)',
        'olculdu': True,
    },
    'implementations': {
        'segment': 'implementations',
        'abap_include': 'CCIMP',
        'file_extension': '.ccimp.abap',
        'abapgit_extension': '.clas.locals_imp.abap',
        'description': 'Class local implementations include',
        'olculdu': True,     # 2026-09-11 PUT 82411 B + 2026-09-13 GET 200 (Q283)
    },
    'definitions': {
        'segment': 'definitions',
        'abap_include': 'CCDEF',
        'file_extension': '.ccdef.abap',
        'abapgit_extension': '.clas.locals_def.abap',
        'description': 'Class local definitions include',
        'olculdu': True,     # 2026-09-13 GET 200, 165 B (Q283; yazma yolu olculmedi)
    },
    'macros': {
        'segment': 'macros',
        'abap_include': 'CCMAC',
        'file_extension': '.ccmac.abap',
        'abapgit_extension': '.clas.macros.abap',
        'description': 'Class macros include',
        'olculdu': True,     # 2026-09-13 GET 200, 106 B (Q283; yazma yolu olculmedi)
    },
}


def class_include_markers() -> tuple:
    """Repo'da sinif alt-include'u tasiyan TUM dosya son-ekleri (ADT + abapGit adlandirmasi).

    Tablodan TURETILIR (ikinci literal YOK). Sira: tablo sirasi, her girdide ADT adi once.
    """
    out = []
    for v in CLASS_INCLUDE_TYPES.values():
        for anahtar in ('file_extension', 'abapgit_extension'):
            ext = v.get(anahtar)
            if ext and ext not in out:
                out.append(ext)
    return tuple(out)


def class_include_kind_from_filename(file_name):
    """Repo dosya adi bir sinif alt-include'u mu? -> kanonik tur ('implementations' ...) | None.

    `ZCL_X.ccimp.abap` ve `ZCL_X.clas.locals_imp.abap` AYNI ture cozulur. Ana sinif
    (`.clas.abap`) ve alt-include olmayan her ad None doner (ValueError FIRLATMAZ).
    """
    n = str(file_name or '').lower()
    for tur, v in CLASS_INCLUDE_TYPES.items():
        for anahtar in ('file_extension', 'abapgit_extension'):
            ext = v.get(anahtar)
            if ext and n.endswith(ext):
                return tur
    return None

#: Evde kullanilan dosya-uzantisi adlari (.ccau.abap ...) kanonik ada esler.
CLASS_INCLUDE_ALIASES = {
    'ccau': 'testclasses',
    'ccimp': 'implementations',
    'ccdef': 'definitions',
    'ccmac': 'macros',
    'testclass': 'testclasses',
    'locals_imp': 'implementations',
    'locals_def': 'definitions',
}


# =============================================================================
# ADT ARAMA TIPI -> cekme tipi (Q352, `sap_sync_pull --type auto`)
# =============================================================================
# `--type auto` tipi ADAN TAHMIN ETMEZ: ADT quickSearch'in TAM-AD sonucundaki `adtcore:type`
# ve `adtcore:uri` kullanilir; uri OBJENIN KENDI ADRESIDIR (PROG/I -> programs/includes,
# TABL/DS -> ddic/structures, FUGR/FF -> functions/groups/<FG>/fmodules/<FM>).
# Canli olcum 2026-09-26 (DEV, salt-GET): program `.abap` -> PROG/P · include `.abap` ve
# `.prog.abap` -> PROG/I · yapi `.ddls.asddls` -> TABL/DS (DDLS ucu 404, yapilar ucu 200) ·
# tablo `.abap` -> TABL/DT · FM `.func.abap` -> FUGR/FF · ayni adli CDS -> DDLS/DF + BDEF/BDO +
# STOB/DO (dosya AILESI suzgeci olmadan COK ADAYLI).
# Aile = repo dosyasinin son eki (source_drift.pbe_siniflandir). Ailede OLMAYAN arama sonucu
# aday SAYILMAZ; birden fazla aday ya da sifir aday -> TAHMIN YOK, acik hata.
AUTO_AILE_ADT_TIPLERI = {
    'abap': {
        'CLAS/OC': 'class', 'PROG/P': 'program', 'PROG/I': 'include',
        'INTF/OI': 'interface', 'FUGR/FF': 'function',
        'TABL/DT': 'table', 'TABL/DS': 'structure',
    },
    'ddl': {
        'DDLS/DF': 'ddls', 'TABL/DT': 'table', 'TABL/DS': 'structure',
    },
}


def is_class_include(kind) -> bool:
    """`kind` bir sinif alt-include tipi mi? (ValueError FIRLATMAZ.)"""
    if not kind:
        return False
    k = str(kind).lower().strip()
    return k in CLASS_INCLUDE_TYPES or k in CLASS_INCLUDE_ALIASES


def normalize_class_include(kind) -> str:
    """'ccau' / '.ccau.abap' / 'testclasses' -> 'testclasses'."""
    if not kind:
        raise ValueError("Sinif alt-include tipi bos olamaz")
    k = str(kind).lower().strip().lstrip('.')
    if k.endswith('.abap'):                     # '.ccau.abap' gibi verilirse
        k = k[:-len('.abap')].rsplit('.', 1)[-1]
    if k in CLASS_INCLUDE_ALIASES:
        return CLASS_INCLUDE_ALIASES[k]
    if k in CLASS_INCLUDE_TYPES:
        return k
    raise ValueError(
        f"Bilinmeyen sinif alt-include tipi: {kind}. "
        f"Desteklenen: {', '.join(sorted(CLASS_INCLUDE_TYPES))} "
        f"(esanlamli: {', '.join(sorted(CLASS_INCLUDE_ALIASES))})"
    )


def get_class_include_url(class_name, kind) -> str:
    """Sinif alt-include'unun ADT URL'i.

    ⚠ Bu URL AYNI ZAMANDA KAYNAK UCUDUR — sonuna `/source/main` EKLENMEZ
    (siradan objelerden ayrilan nokta; ekleyen 404 alir).
    """
    from urllib.parse import quote
    seg = CLASS_INCLUDE_TYPES[normalize_class_include(kind)]['segment']
    cls = quote(str(class_name).lower(), safe='')
    return f'/sap/bc/adt/oo/classes/{cls}/includes/{seg}'


def is_class_include_url(object_url) -> bool:
    """URL bir SINIF ALT-INCLUDE ucu mu? (`.../oo/classes/<CLS>/includes/<segment>`)

    /programs/includes/<INCL> (KLASIK program include'u) BU DEGILDIR: o siradan bir
    objedir ve kaynagi `/source/main` altindadir. Kaba bir `'/includes/' in url` kontrolu
    ikisini karistirir ve klasik include okumasini KIRAR -- bu yuzden kontrol YAPISALDIR
    (`oo/classes/<ad>/includes/<segment>`) ve segment listesi CLASS_INCLUDE_TYPES'tan
    okunur (ikinci literal ACILMAZ).
    """
    if not object_url:
        return False
    parcalar = [p for p in str(object_url).split('?')[0].split('/') if p]
    if len(parcalar) < 5:
        return False
    if parcalar[-2].lower() != 'includes':
        return False
    if parcalar[-4].lower() != 'classes' or parcalar[-5].lower() != 'oo':
        return False
    return parcalar[-1].lower() in {v['segment'] for v in CLASS_INCLUDE_TYPES.values()}


# =============================================================================
# FONKSIYON GRUBU INCLUDE'U (FUGR/I) — TEK KAYNAK (Q383, 2026-11-07)
# =============================================================================
# NEDEN AYRI: SE54 TMG olay include'u gibi `L<FG>F01` include'lari FUGR/I tipidir. `include`
# tipi (PROG/I) daima `programs/includes` yoluna gider; o yoldan KILIT R3TR PROG ister ve SAP
# `403 TK/103 "Nesne adi icin sozdizim olanaksiz"` dondurur. Dogru uc grubu icerir:
#   /sap/bc/adt/functions/groups/<fg>/includes/<incl>[/source/main]
# CANLI OLCUM 2026-11-07 (DEV, salt-GET, bir TMG olay include'u):
#   functions/groups/<fg>/includes/<incl>              -> 200 `adtcore:type="FUGR/I"`,
#        `adtcore:containerRef type="FUGR/F" name=<FG>`, ETag var
#   .../source/main                                     -> 200 text/plain
#   programs/includes/<incl>                            -> 200 `PROG/I`, ama
#        `include:contextRef type="FUGR/I" uri=/sap/bc/adt/functions/groups/<fg>/source/main`
#   ⇒ OKUMA iki yoldan da calisir; YAZMA (kilit) yalniz FUGR/I yolundan. contextRef, `include`
#     tipiyle gelen bir FUGR include'unu kilitten ONCE ayirt etmenin DETERMINISTIK sinyalidir.
# ⛔ CANLI OLCUM 2026-11-08 (DEV, salt-GET negatif kontrol, adt-gateway): SAP URL GRUBUNU GERI
#   YANSITIR, 200 DONER — `functions/groups/<g>/includes/<incl>` dort grubun dordunde 200 verdi
#   (baska var olan Z grup · var olmayan grup · onek kuralini gecen var olmayan kisaltma · dogru
#   grup) ve `containerRef` adi/uri'si HER SEFERINDE URL'deki grubun aynisiydi. Tek fark
#   `packageName` (var olmayan grupta alan yok). ⇒ FUGR/I `containerRef`'i GRUP KANITI DEGILDIR.
#   Grup kaniti = `programs/includes/<incl>` `include:contextRef` (type FUGR/I, name SAPL<GRUP>):
#   bu URL grup TASIMAZ, SAP yansitacak bir sey bulamaz (`fugr_include_grup_kaniti`).
# Grup adi include adindan TURETILMEZ (L<FG>F01 desenine guvenmek tahmindir): acik parametre.
FUGR_INCLUDE_TYPES = {'fugr_include', 'fugr-include', 'fugr/i'}
FUGR_INCLUDE_ADT_TYPE = 'FUGR/I'


def is_fugr_include_type(object_type) -> bool:
    """Tip bir fonksiyon grubu include'u mu (`fugr_include`/`fugr-include`/`fugr/i`)?"""
    return (str(object_type or '').lower().strip()) in FUGR_INCLUDE_TYPES


def get_fugr_include_url(group, include_name) -> str:
    """FUGR/I objesinin ADT URL'i. Grup ZORUNLU (bos -> ValueError; tahmin yok)."""
    from urllib.parse import quote
    g = (group or '').strip()
    i = (include_name or '').strip()
    if not g:
        raise ValueError("Fonksiyon grubu include'u icin grup adi ZORUNLU (--group / group=). "
                         "Grup include adindan turetilmez.")
    if not i:
        raise ValueError("Include adi bos olamaz")
    return (f"/sap/bc/adt/functions/groups/{quote(g.lower(), safe='')}"
            f"/includes/{quote(i.lower(), safe='')}")


def _adtcore_ref(xml_text, etiket):
    """Metadata XML'inde `<*:etiket adtcore:uri/type/name>` ilk dugumu -> dict | None."""
    import xml.etree.ElementTree as ET
    try:
        kok = ET.fromstring(xml_text or '')
    except Exception:  # noqa: BLE001 — okunamayan govde: sinyal YOK
        return None
    ns = '{http://www.sap.com/adt/core}'
    for el in kok.iter():
        if el.tag.split('}')[-1] == etiket:
            return {'uri': el.get(ns + 'uri') or '', 'type': (el.get(ns + 'type') or '').upper(),
                    'name': el.get(ns + 'name') or ''}
    return None


def include_fugr_baglami(metadata_xml):
    """`programs/includes/<incl>` metadata'si bir FUGR include'una mi ait? -> grup adi | None.

    Sinyal SAP'nin kendi `include:contextRef`'idir (type FUGR/*, uri .../functions/groups/<fg>/...);
    ad deseni KULLANILMAZ. Govde okunamazsa / contextRef yoksa / FUGR degilse None.
    """
    ref = _adtcore_ref(metadata_xml, 'contextRef')
    if not ref or not ref['type'].startswith('FUGR'):
        return None
    parcalar = [p for p in ref['uri'].split('?')[0].split('/') if p]
    for i, p in enumerate(parcalar[:-1]):
        if p.lower() == 'groups' and i > 0 and parcalar[i - 1].lower() == 'functions':
            from utils.ad_politikasi import url_parcasindan_ad  # lazy (Q393 P2a)
            return url_parcasindan_ad(parcalar[i + 1])  # `%2fns%2ffg` -> `/NS/FG`
    return None


def _adtcore_reflar(xml_text, etiket):
    """`<*:etiket>` dugumlerinin HEPSI -> list | None (govde okunamazsa None)."""
    import xml.etree.ElementTree as ET
    try:
        kok = ET.fromstring(xml_text or '')
    except Exception:  # noqa: BLE001 — okunamayan govde: sinyal YOK
        return None
    ns = '{http://www.sap.com/adt/core}'
    return [{'uri': el.get(ns + 'uri') or '', 'type': (el.get(ns + 'type') or '').upper(),
             'name': (el.get(ns + 'name') or '').upper()}
            for el in kok.iter() if el.tag.split('}')[-1] == etiket]


def _kok_oznitelik(xml_text, yerel_ad):
    """Kok dugumun `*:yerel_ad` ozniteligi (ad alanindan bagimsiz) -> str | None."""
    import xml.etree.ElementTree as ET
    try:
        kok = ET.fromstring(xml_text or '')
    except Exception:  # noqa: BLE001
        return None
    for anahtar, deger in kok.attrib.items():
        if anahtar.split('}')[-1] == yerel_ad:
            return deger
    return None


def fugr_include_grup_kaniti(progs_metadata_xml, group, *, root=None):
    """`programs/includes/<incl>` metadata'si include'un `group`'a ait oldugunu KANITLIYOR mu?

    -> (ok: bool, sebep: str). Kanit (Q393 — ad kurali tek kaynak `utils.ad_politikasi`):
    TAM OLARAK TEK bir `FUGR/*` `include:contextRef` VE o referans:
      · namespace'siz grup (`ZFG`): type `FUGR/I`, name == ana program `SAPL<GRUP>`
      · musteri namespace'i olarak bildirilmis grup (`/NS/FG`): type `FUGR/I` name ==
        `/NS/SAPLFG` YA DA type `FUGR/F` name == grubun kendisi (canli bicim, asagida)
    Govde okunamazsa / contextRef yoksa / tip ya da ad farkliysa / `include:contextRefCount` > 1
    ya da birden cok FARKLI `FUGR/*` contextRef varsa (FUGR/I+FUGR/F karisik dahil — bug-gate F3)
    -> False (fail-closed; coklu baglamda "hangisi" sorusu tahmin olur). `root`: namespace
    listesinin okunacagi proje koku (verilmezse baglanti dosyasinin dizini — ad_politikasi).
    CANLI OLCUM 2026-11-08 (DEV salt-GET, bir TMG olay include'u): `contextRefCount="1"`, tek
    contextRef FUGR/I SAPL<GRUP>; dogru grup + bosluklu/kucuk harfli dogru grup -> True; baska
    var olan Z grup, var olmayan grup, onek kuralini gecen var olmayan grup -> False. ⛔ FUGR/I ucunun `containerRef`'i KANIT DEGILDIR: SAP URL
    grubunu geri yansitir (2026-11-08 canli olculdu — yukaridaki blok).
    """
    g = (group or '').strip().upper()
    if not g:
        return False, "grup bos"
    reflar = _adtcore_reflar(progs_metadata_xml, 'contextRef')
    if reflar is None:
        return False, "programs/includes metadatasi okunamadi"
    if not reflar:
        return False, "include:contextRef yok (FUGR include'u degil ya da govde eksik)"
    sayac = _kok_oznitelik(progs_metadata_xml, 'contextRefCount')
    if sayac is not None and sayac.strip() != '1':
        return False, f"include:contextRefCount={sayac} (tekil baglam degil — fail-closed)"
    # TAM OLARAK TEK `FUGR/*` baglam (bug-gate F3, 2026-11-08): yalniz FUGR/I saymak iki FUGR/F'yi
    # ya da FUGR/I + FUGR/F karisimini gecirir ⇒ iki grup birden "kanitlanirdi".
    fugr_baglamlari = sorted({(r['type'], r['name']) for r in reflar if r['type'].startswith('FUGR')})
    if len(fugr_baglamlari) > 1:
        return False, (f"birden cok FUGR contextRef {fugr_baglamlari} "
                       f"(tekil baglam degil — fail-closed)")
    from utils import ad_politikasi as _ap  # lazy: object_types deseni
    beklenen = _ap.fugr_ana_program(g)
    for ref in reflar:
        if ref['type'] == 'FUGR/I' and ref['name'] == beklenen:
            return True, f"contextRef FUGR/I {beklenen}"
    # NAMESPACE'LI GRUP (Q393, canli olcum 2026-11-08 DEV salt-GET): `/NS/FG` include'larinda
    # contextRef type `FUGR/F`, name = GRUBUN KENDISI (3 namespace grubunun 3'unde, TOP/U01/UXX;
    # namespace'siz 2 grubun 2'sinde FUGR/I SAPL<GRUP>). Bu URL grup TASIMAZ (yansima yok).
    # Yalniz namespace'li VE musteri namespace'i olarak bildirilmis grupta kabul; Z grupta
    # FUGR/F kanit DEGILDIR (eski kural birebir).
    if _ap.ad_namespace(g) and _ap.musteri_adi_mi(g, root=root):
        for ref in reflar:
            if ref['type'] == 'FUGR/F' and ref['name'] == g:
                return True, f"contextRef FUGR/F {g} (namespace'li grup)"
    gorulen = ', '.join(f"{r['type'] or '?'} {r['name'] or '?'}" for r in reflar)
    return False, f"contextRef {gorulen} != FUGR/I {beklenen}"


def fugr_include_konteyneri(metadata_xml):
    """FUGR/I metadata'sindaki `adtcore:containerRef` (FUGR/F) grup adi | None.

    ⛔ GRUP KANITI OLARAK KULLANMA: SAP bu alani istek URL'indeki gruptan doldurur (2026-11-08
    canli olculdu). Kanit `fugr_include_grup_kaniti`'dir; bu yalniz bilgi/teshis icindir.
    """
    ref = _adtcore_ref(metadata_xml, 'containerRef')
    if not ref or ref['type'] != 'FUGR/F':
        return None
    return ref['name'].upper() or None


def fugr_include_ad_alani_hatasi(group, include_name, *, root=None):
    """ADR 0005-A, FUGR/I: grup musteri adi olmali VE include grubun onekini tasimali -> hata | None.

    Musteri adi + onek kurali tek kaynak `utils.ad_politikasi` (Q393): `ZFG` -> `LZFG...`,
    bildirilmis namespace'li `/NS/FG` -> `/NS/LFG...`.

    MCP `_fugr_include_guardrail` ile AYNI kural (CLI `push_fugr_include` yolu bunu kullanir).
    Grup include adindan TURETILMEZ; yalniz verilen grupla tutarlilik olculur. Grup/include
    eslesmesinin KANITI bu degil, `fugr_include_grup_kaniti`'dir (`programs/includes` contextRef
    FUGR/I SAPL<GRUP>, namespace'li grupta FUGR/F <GRUP>); bu yalniz ad alani on-elemesi. ⚠ onceki metin containerRef diyordu, YANLISTI: SAP URL grubunu yansitir, olcum 2026-11-08.
    """
    g = (group or '').strip().upper()
    i = (include_name or '').strip().upper()
    if not g:
        return "fonksiyon grubu adi bos olamaz"
    from utils import ad_politikasi as _ap  # lazy: object_types deseni (tek kaynak, Q393)
    if not _ap.musteri_adi_mi(g, root=root):
        return (f"Standart obje degistirme yasak (ADR 0005-A) — fonksiyon grubu '{g}' Z/Y ya da "
                f"bildirilmis musteri namespace'i ile baslamali (customer namespace)"
                f"{_ap.red_gerekcesi(g, root=root)}")
    onek = _ap.fugr_include_oneki(g)
    if not i.startswith(onek):
        return (f"FUGR include '{i}' verilen grubun include oneki '{onek}' ile baslamiyor — "
                f"grup/include eslesmesi dogrulanamadi (ADR 0005-A)")
    return None


def push_ad_alani_hatasi(object_name, object_type=None, *, root=None):
    """ADR 0005-A: push edilecek ad musteri ad alaninda mi? -> hata metni | None (DEV_CORE #453).

    Cagiranlar: `SAPClient.push_object` · `SAPClient.push_class_include` (ana sinif adi) ·
    `push_object.py` CLI (baglantidan ONCE) · B119: `sap_adt_lib._ad_kapisi` (lib create_* ailesi +
    `_validate_object_name`) · `url_ad_alani_hatasi` (lib `lock_object`/`set_object_source`/
    `delete_object`) · `toplu_ad_alani_hatalari`/`parti_ad_kapisi` (populate_* · push_bo_atomic ·
    create_rap_service) · `SAPClient.create_table_type`/`create_message_class`/`create_lock_object`.
    Kardesi `fugr_include_ad_alani_hatasi` (FUGR/I yolu).
    Karar TEK kaynakta: `utils.ad_politikasi.musteri_adi_mi` (Z/Y ya da projede
    `customer_namespaces` ile bildirilmis `/<NS>/`); red metni `musteri_adi_red_metni` (Git Bash
    yol donusumu icin `MSYS_NO_PATHCONV=1` ipucu dahil). Desen burada YENIDEN YAZILMAZ.
    Olculen vaka (bir tuketici projede, 2026-11-16): Git Bash `/<NS>/CL_X` argumanini
    `C:/Program Files/Git/<NS>/CL_X` yapti; push yolu adi denetlemedigi icin istek SAP'ye gitti
    (404 ile dondu — dolayli ag, kapi degil).
    TEK ISTISNA — `include` tipinde NAMESPACE'SIZ musteri fonksiyon grubunun include'u: `L` + `Z|Y`
    ile baslayan ve `L` atilinca musteri adi olan ad (`LZFG…`, `LYFG…`). Sebep: Q383 yonlendirmesi
    (`FugrIncludeTypeError`, kilitten ONCE) bu adlari yakalar; kapi onu ezmemeli. Standart grubun
    include'u (`LSVIM…`) ve bozuk `L/NS/X` (PR #465 Ö1) GECMEZ. Namespace'li grubun include'u
    (`/NS/LFG…`) istisnaya ihtiyac duymaz: bildirilmis `/NS/` ile basladigi icin ilk kontrolde
    gecer, bildirilmemisse RED'dir.
    Burada sinanmaz: grup gercekten var mi (Q383 metadata GET'i ve kilit yaniti olcer).
    """
    from utils import ad_politikasi as _ap  # lazy: object_types deseni (tek kaynak)
    # strip YOK (bilerek): bosluk/satir sonu tasiyan ad asagi akista AYNEN kullanilir ⇒ kapi da
    # ayni metne karar verir (`\Z`, Q363② ile ayni ilke — fail-closed).
    ad = '' if object_name is None else str(object_name)
    if _ap.musteri_adi_mi(ad, object_type, root=root):
        return None
    try:
        kanonik = normalize_object_type(object_type) if object_type else None
    except Exception:  # noqa: BLE001 — tip reddi cagiranin isi; burada yalniz ad karari
        kanonik = None
    if kanonik == 'include':
        a = ad.upper()
        if len(a) > 2 and a[0] == 'L' and a[1] in 'ZY' and _ap.musteri_adi_mi(a[1:], root=root):
            return None
    return (f"Standart obje degistirme yasak (ADR 0005-A) — {_ap.musteri_adi_red_metni(ad, root=root)}"
            f". YAZILMADI (SAP'ye istek gitmedi).")


def toplu_ad_alani_hatalari(adlar, *, root=None):
    """Parti (CSV/argüman listesi) ad kapısı (B119): [(ad, tip), ...] -> hata metinleri listesi.

    Karar `push_ad_alani_hatasi`'dadır (tek kaynak). Toplu yazan betikler (populate_domains ·
    populate_tables · populate_lock_objects · push_bo_atomic · create_rap_service) bunu SAP
    istemcisini KURMADAN önce çağırır ve liste boş değilse partinin HİÇBİR satırını yazmaz:
    yarım yazılmış parti, standart ada çarpan satırdan sonra durmaktan daha kötüdür (hangi
    satırların SAP'ye gittiğini çağıran ayrıca ölçmek zorunda kalır).
    """
    hatalar = []
    for ad, tip in adlar or ():
        h = push_ad_alani_hatasi(ad, tip, root=root)
        if h:
            hatalar.append(h)
    return hatalar


def parti_ad_kapisi(adlar, *, root=None) -> bool:
    """`toplu_ad_alani_hatalari` + ortak red cikisi: True = parti yazilabilir · False = RED
    (her hata `[BLOCK]` satiri + ozet basildi; cagiran istemci KURMADAN sifirdan farkli cikar)."""
    hatalar = toplu_ad_alani_hatalari(adlar, root=root)
    for h in hatalar:
        print(f"[BLOCK] {h}")
    if hatalar:
        print(f"[BLOCK] parti YAZILMADI: {len(hatalar)} ad musteri ad alaninda degil — partinin "
              f"HICBIR satiri SAP'ye gitmedi (ADR 0005-A). Adi duzelt ya da satiri cikar, yeniden kos.")
    return not hatalar


# Yazma (kilit / kaynak PUT / silme) uclarinda URL'den nesne adi cozumu (B119). OBJECT_TYPES
# `url_path`'lerine EK, repo taramasiyla (2026-11-29, `rg "/sap/bc/adt/..."` scripts + mcp_servers)
# bulunan yazilabilir koleksiyonlar. Tip yalniz ad kararinin tipine gider (kilit nesnesi `E` onekli
# Z/Y kurali `lock` ister); tanınmayan koleksiyon RED'dir (fail-closed — ad cozulemeyen URL'e yazma yok).
_YAZMA_EK_KOLEKSIYONLARI = {
    'ddic/typegroups': 'typegroup',
    'ddic/lockobjects/sources': 'lock',
    'bo/behaviordefinitions': 'behaviordefinition',
    'behaviordefinitions': 'behaviordefinition',
    'behaviorimplementations': 'class',
    'businessservices/bindings': 'servicebinding',
    'messageclass': 'messageclass',
    'textelements/programs': 'program',
    'textelements/classes': 'class',                 # DEV_CORE #495
    'textelements/functiongroups': 'functiongroup',  # DEV_CORE #495: ad karari; metin YAZIMI canlida denenmedi
}
_ADT_KOK = '/sap/bc/adt/'


def _yazma_koleksiyonlari():
    for tip, bilgi in OBJECT_TYPES.items():
        if bilgi.get('url_path'):
            yield bilgi['url_path'], tip
    yield from _YAZMA_EK_KOLEKSIYONLARI.items()


def _nokta_parcasi_var(object_url) -> bool:
    """URL yolunda `.` / `..` parcasi var mi? HTTP istemcisi (requests/urllib3) bunlari istek
    gitmeden COZER: `.../classes/zcl_x/../cl_std` -> `.../classes/cl_std`; ad kapisi ise `zcl_x`'i
    gorur. Hicbir arac boyle bir URL uretmez ⇒ iki karar da RED eder (yalniz `None` donmek
    aktivasyonda ad denetimine duserdi). Kodlu ve benzeri bicimler de sayilir:
    istemci `%2e`'yi `.` yapip sunucuya duz `..` gonderir; `%252e`, `%2f`, `\\` ve `..;x`
    cozulmeden gider (telde olculdu). Sunucunun bunlari cozup cozmedigi OLCULMEDI."""
    from urllib.parse import unquote
    yol = str(object_url or '').split('?', 1)[0].split('#', 1)[0]
    while (cozuk := unquote(yol)) != yol:
        yol = cozuk
    return any(p.split(';', 1)[0] in ('.', '..') for p in yol.replace('\\', '/').split('/'))


def _nokta_hatasi(object_url) -> str:
    return (f"Standart obje degistirme yasak (ADR 0005-A) — URL'de '.' / '..' parcasi var, istek "
            f"baska bir nesneye gidebilir: {object_url!r}. YAZILMADI (SAP'ye istek gitmedi).")


def yazma_url_adlari(object_url):
    """Yazma ucunun URL'inden [(SAP adi, tip), ...] | None (cozulemedi — cagiran RED sayar).

    `/sap/bc/adt/<koleksiyon>/<ad>[/<alt kaynak>...]`: ad koleksiyondan HEMEN sonraki parcadir,
    sonraki parcalar (`source/main`, sinif `includes/<tur>`, `includes/implementations/<M>`) ayni
    nesnenin alt kaynagidir. Fonksiyon grubu ozel: `functions/groups/<G>/fmodules/<F>` ve
    `.../includes/<I>` iki ad dondurur (grup VE FM/include; ikisi de musteri olmali). Host, sorgu
    ve parca atilir; ad `url_parcasindan_ad` ile cozulur (`%2Fns%2Fx` -> `/NS/X`). Eslesme PARCA
    bazlidir ve hicbir koleksiyon digerinin parca oneki DEGILDIR (fixture U7 bu degismezi olcer;
    ilk eslesme tek eslesmedir). Kahin: `get_object_url` /
    `get_source_url` / `get_class_include_url` / `get_fugr_include_url` gidis-donusu
    (`tests/fixtures/lib_ad_kapisi` U*).
    """
    from utils import ad_politikasi as _ap  # lazy: object_types deseni
    s = str(object_url or '').split('?', 1)[0].split('#', 1)[0]
    i = s.find(_ADT_KOK)
    if i < 0:
        return None
    parca = s[i + len(_ADT_KOK):].split('/')
    while parca and parca[-1] == '':
        parca.pop()
    if not parca or any(p == '' for p in parca):
        return None
    kucuk = [p.lower() for p in parca]
    if kucuk[:2] == ['functions', 'groups']:
        if len(parca) < 3:
            return None
        adlar = [(_ap.url_parcasindan_ad(parca[2]), 'functiongroup')]
        if len(parca) >= 5 and kucuk[3] in ('fmodules', 'includes'):
            adlar.append((_ap.url_parcasindan_ad(parca[4]),
                          'function' if kucuk[3] == 'fmodules' else 'include'))
        elif len(parca) == 4 and kucuk[3] in ('fmodules', 'includes'):
            return None
        return adlar
    for yol, tip in _yazma_koleksiyonlari():
        y = yol.split('/')
        if kucuk[:len(y)] == y and len(parca) > len(y):
            return [(_ap.url_parcasindan_ad(parca[len(y)]), tip)]
    return None


def url_ad_alani_hatasi(object_url, *, root=None):
    """ADR 0005-A, URL tabanli yazma (`SAPADTClient.lock_object` · `set_object_source` ·
    `delete_object`): URL'deki nesne ad(lar)i musteri ad alaninda mi? -> hata metni | None.

    Karar `push_ad_alani_hatasi`'dadir (tek kaynak, L-grup include istisnasi dahil). Ad URL'den
    cozulemezse ya da yolda `.`/`..` varsa RED (fail-closed).
    Nesnenin VAR OLUP OLMADIGINA bakmaz (saf metin) ⇒ yaratma akisinda henuz olmayan musteri nesnesinin kilidi yanlis RED almaz.
    """
    if _nokta_parcasi_var(object_url):
        return _nokta_hatasi(object_url)
    adlar = yazma_url_adlari(object_url)
    if adlar is None:
        return (f"Standart obje degistirme yasak (ADR 0005-A) — yazma URL'inden nesne adi "
                f"cozulemedi: {object_url!r} (tanınmayan ADT koleksiyonu). YAZILMADI (SAP'ye istek gitmedi).")
    for ad, tip in adlar:
        h = push_ad_alani_hatasi(ad, tip, root=root)
        if h:
            return h
    return None


def aktivasyon_ad_alani_hatasi(object_name, object_url, *, ad_da=True, root=None):
    """ADR 0005-A, AKTIVASYON (aktivasyon da yazmadir — bekleyen inaktif surumu canliya alir):
    aktive edilecek nesne musteri ad alaninda mi? -> hata metni | None. Karar `push_ad_alani_hatasi`.

    Aktivasyon govdesi hem `adtcore:uri` hem `adtcore:name` tasir:
      · URL cozulurse URL'deki ad(lar) denetlenir; `ad_da=True` ise verilen ad da URL'nin SON
        nesnesinin tipiyle denetlenir (kilit `EZ…`, include `LZ…` dogru tipte karar alir).
        `ad_da=False`: SAP'nin dondurdugu alt nesne referanslari — `name` alt nesne adidir
        (ör. sinif metodu `CLAS/OM;name=<METOT>`), musteri adi degildir; yalniz URI denetlenir.
      · URL cozulemezse (ör. URL yerine tip belirteci verilmis) ad tipsiz denetlenir; ad da
        bossa RED (fail-closed).
      · URL yolunda `.`/`..` varsa ada bakilmaksizin RED (`_nokta_parcasi_var`).
    Varlik sorgusu YOK (saf metin).
    """
    if _nokta_parcasi_var(object_url):
        return _nokta_hatasi(object_url)
    adlar = yazma_url_adlari(object_url) if object_url else None
    if adlar is None:
        return push_ad_alani_hatasi(object_name, None, root=root)
    for ad, tip in adlar:
        h = push_ad_alani_hatasi(ad, tip, root=root)
        if h:
            return h
    if ad_da and object_name and adlar:
        return push_ad_alani_hatasi(object_name, adlar[-1][1], root=root)
    return None


def toplu_aktivasyon_ad_hatalari(refs, *, ad_da=True, root=None):
    """Parti aktivasyonu: `[(uri, ad), ...]` -> `aktivasyon_ad_alani_hatasi` hata metinleri
    listesi (bos = hepsi musteri). Parti kurali cagiranda: tek hata ⇒ HICBIR nesne aktive edilmez."""
    sonuc = (aktivasyon_ad_alani_hatasi(ad, uri, ad_da=ad_da, root=root) for uri, ad in refs)
    return [h for h in sonuc if h]


def ensure_source_url(object_url) -> str:
    """Kaynak ucunu garanti et: gerekiyorsa sonuna `/source/main` EKLE.

    SINIF ALT-INCLUDE uclarina EKLENMEZ -- o URL kaynak ucunun KENDISIDIR
    (`get_class_include_url` docstring'i bunu 2026-08-10'dan beri yaziyordu, kod uymuyordu:
    Q217/Q229). CANLI OLCUM 2026-09-03 (DEV, salt-GET): ciplak include ucu HTTP 200
    (154609 bayt), ayni uc + `/source/main` HTTP 404; kontrol grubu ayni sinifin ANA
    kaynagi 200. Yani 404 baglanti/yetki degil, URL kurulusu.

    TANINMAYAN bir include segmenti (ornegin `.../includes/beklenmeyen`) icin `/source/main`
    YINE eklenir: muafiyet TAHMINLE genisletilmez (bu evde canli olculmus segmentler
    CLASS_INCLUDE_TYPES'ta beyanlidir).
    """
    url = str(object_url or '').rstrip('/')
    if url.endswith('/source/main'):
        return url
    if is_class_include_url(url):
        return url
    return url + '/source/main'


def object_name_from_source_url(object_url) -> str:
    """ADT URL'inden insan-okunur obje adi (hata mesajlari icin).

    `url.split('/')[-2]` YAZMA: `/source/main` eklenmis bir uctan 'source', alt-include
    ucundan 'includes' dondurur -- yani hata mesaji VAR OLMAYAN bir obje adi ILAN EDER.
    Olculdu 2026-09-03: include okumasi `[404] Object not found: source` diyordu; okuyan
    bunu "obje yok" diye okur ve teshis "aracin yanlis adresi"nden UZAKLASIR.
    """
    parcalar = [p for p in str(object_url or '').split('?')[0].split('/') if p]
    if len(parcalar) >= 3 and parcalar[-1].lower() == 'main' and parcalar[-2].lower() == 'source':
        parcalar = parcalar[:-2]
    if not parcalar:
        return ''
    if len(parcalar) >= 3 and parcalar[-2].lower() == 'includes':
        return f"{parcalar[-3]} ({parcalar[-1]} include'u)"
    return parcalar[-1]


# =============================================================================
# DDIC OKUMA-YOLU — TEK KAYNAK (2026-08-09)
# =============================================================================
# Bes DDIC tipi ADT'de AYNI degildir: ikisinin GERCEK bir `/source/main` DDL ucu
# vardir, ucunun YOKTUR. Bu ayrim tek yerde tanimlanir cunku iki ayri tuketici
# (`mcp_servers/sap_adt/tools/atom.py::adt_get` ve `scripts/sap_sync_pull.py`) daha
# once AYNI kurali BAGIMSIZ birer literal olarak tasiyordu; biri duzeltilip digeri
# unutuldugunda `adt_get` DDL, `sap_sync_pull` XML donduruyordu (okuma tutarsizligi).
#
# CANLI OLCUM (2026-08-09, s4_private DEV, salt-okuma GET; Z + STANDART objelerle):
#   table       ZSD001_T_*                 XML 200 · /source/main 200 (duz DDL)
#   table       MARA / VBAK / T156         XML 200 · /source/main 200  <- standartta da calisir
#   structure   ZSD001_S_* (2 obje)        XML 200 · /source/main 200
#   structure   BAPIRET2 / SYST            XML 200 · /source/main 200  <- standartta da calisir
#   dataelement ZSD001_E_* (2 obje)        XML 200 · /source/main 404
#   domain      ZSD001_D_*                 XML 200 · /source/main 404
#   tabletype   ZSD001_TT_* (3) / BAPIRET2_T  XML 200 · /source/main 404
# Yani DDL ucu TIPE baglidir, Z-olup-olmamaya DEGIL. Bir tipi asagi tasimadan once
# AYNI olcumu yap (en az bir Z + bir standart obje); playbook/adt-domain-dtel.md ve
# playbook/adt-tables-structures.md ayni ayrimi belgeler.

#: `/source/main` ucu OLMAYAN DDIC tipleri — yalniz obje XML'i okunur (get_ddic_object).
#: Bunlara `/source/main` eklemek 404 verir ve obje YANLISLIKLA "yok" gorunur.
#: ⚠ DUZ KUME LITERALI olarak birakildi (frozenset(...) DEGIL): `reviewer_tip_kapsam`
#: fixture'i bu tablolari `ast.literal_eval` ile OKUR (MCP SDK'siz CI icin) ve bir
#: cagri ifadesini cozemez -> tablo "okunamadi" diye FAIL eder.
DDIC_XML_ONLY_TYPES = {'dataelement', 'domain', 'tabletype'}

#: GERCEK `/source/main` DDL ucu OLAN DDIC tipleri — kaynak olarak duz DDL okunur.
#: (Repo konvansiyonu da DDL'dir: source_drift._TYPE_TO_EXTENSIONS table/structure ->
#: .asddls/.ddls/.cds, ve create yolu DDL'i `PUT /source/main` ile yazar.)
DDIC_DDL_SOURCE_TYPES = {'table', 'structure'}


def ddic_read_mode(object_type):
    """DDIC okuma-yolunu sinifla: `'ddl'` | `'xml'` | `None` (DDIC degil/bilinmiyor).

    Esanlamlilar (tabl/ttyp/dtel/doma) `normalize_object_type` ile cozulur; boylece
    cagiranlar kendi takma-ad tablolarini TASIMAZ (o kopyalar ayrisma kaynagiydi).

    Returns:
        (mode, canonical_type): mode `'ddl'`/`'xml'` ise canonical_type kanonik DDIC
        tipidir (`table`/`structure`/`dataelement`/`domain`/`tabletype`).
        DDIC olmayan ya da cozulemeyen tipte `(None, None)`.
    """
    try:
        canonical = normalize_object_type(object_type)
    except Exception:
        return (None, None)
    if canonical in DDIC_DDL_SOURCE_TYPES:
        return ('ddl', canonical)
    if canonical in DDIC_XML_ONLY_TYPES:
        return ('xml', canonical)
    return (None, None)


def islem_reddi(object_type, islem=None):
    """Tip bu `islem` icin genel ADT yolunda REDDEDILIYOR mu? -> ret mesaji | None.

    Yalniz `generic_islemler` TASIYAN tiplerde (bugun: `enhancementspot`) karar verir; diger
    her tipte None (islem yok sayilir — eski davranis). Cozulemeyen tip adinda da None doner:
    ret karari o durumda `normalize_object_type`'ta kalir (cagiran oraya zaten carpar).
    Tip cozumunde ValueError FIRLATMAZ; yalniz bilinmeyen `islem` adinda firlatir (U8) —
    cagiran istek gondermeden ONCE sorabilsin diye var (Q402).
    """
    if islem is not None and islem not in GENERIC_ISLEM_ADLARI:
        raise ValueError(f"Bilinmeyen islem adi: {islem!r} (gecerli: {', '.join(GENERIC_ISLEM_ADLARI)})")
    try:
        obj_type = normalize_object_type(object_type)
    except ValueError:
        return None
    info = OBJECT_TYPES[obj_type]
    izinli = info.get('generic_islemler')
    if izinli is None or islem in izinli:
        return None
    ozel = (info.get('islem_ret') or {}).get(islem)
    return (f"'{object_type}' ({info['adt_type']}) icin "
            f"{('islem=' + repr(islem)) if islem else 'islem belirtilmeyen cagri'} genel "
            f"ADT yolunda REDDEDILDI (izinli: {', '.join(izinli)}). "
            + (ozel or info.get('generic_url_ret') or ''))


def get_object_url(object_name, object_type='class', islem=None):
    """Generate SAP ADT object URL for any object type

    Her tipin tek-parametreli generic bir ucu YOKTUR. `url_path` bos olan tip
    FAIL-CLOSED reddedilir (ValueError + kanonik yolu SOYLEYEN mesaj): yanlis bir adres
    uretmek 404 dogurur ve 404 "obje YOK" diye okunur -- sessiz yanlis teshis. Bugun bu
    durumda olan tek tip `function` (FM); gerekce tablodaki yorumda.

    `islem` (Q402): `generic_islemler` tasiyan tipte (ENHS) URL YALNIZ listedeki islem icin
    uretilir; `islem` vermeyen ya da baska islem veren cagiran ValueError alir (fail-closed
    varsayilan — gelecekteki cagiranlar da kapali kalir). Diger tiplerde yok sayilir.
    """
    from urllib.parse import quote
    obj_type = normalize_object_type(object_type)
    type_info = OBJECT_TYPES[obj_type]
    ret = islem_reddi(object_type, islem)
    if ret:
        raise ValueError(ret)
    if not type_info.get('url_path'):
        raise ValueError(
            f"'{object_type}' icin generic ADT URL'i URETILEMEZ "
            f"(get_object_url tek-parametrelidir). "
            + (type_info.get('generic_url_ret') or
               "Bu tipin ADT ucu obje adindan turetilemiyor; kanonik aracini kullan.")
        )
    # Namespaced objects (e.g. /SCWM/DE_HUIDENT) carry slashes in the name; ADT
    # expects these encoded as %2f in the path segment. quote(safe='') leaves
    # plain names (letters/digits/_.-~) untouched and only encodes the slashes.
    name_lower = quote(object_name.lower(), safe='')

    return f'/sap/bc/adt/{type_info["url_path"]}/{name_lower}'


def is_function_module_type(object_type):
    """Tip bir fonksiyon modülü mü (`func`/`function`)? (Q261)

    FM'in generic URL'i YOKTUR (bkz. `OBJECT_TYPES['function']` yorumu) — çağıran bu
    tipte `get_object_url` yerine `SAPClient.resolve_function_module` kanalına gider.
    Çözülemeyen tip adı FM DEĞİLDİR (False); ret kararı `normalize_object_type`'ta kalır.
    """
    try:
        return normalize_object_type(object_type) == 'function'
    except Exception:
        return False


def get_source_url(object_name, object_type='class'):
    """Generate source URL with /source/main suffix

    Q402: kaynak ucu olmayan tip (ENHS) `islem='kaynak'` ile REDDEDILIR — mesaj kanonik araci
    soyler (`push_object` / `download_object` / pretty-print bu kapiya carpar).
    """
    base_url = get_object_url(object_name, object_type, islem='kaynak')
    return f'{base_url}/source/main'


def get_adt_type(object_type):
    """Get ADT type identifier (e.g., CLAS/OC)"""
    obj_type = normalize_object_type(object_type)
    return OBJECT_TYPES[obj_type]['adt_type']


def get_file_extension(object_type):
    """Get recommended file extension"""
    obj_type = normalize_object_type(object_type)
    return OBJECT_TYPES[obj_type]['file_extension']


def supports_creation(object_type):
    """Check if object type can be created via API"""
    obj_type = normalize_object_type(object_type)
    return OBJECT_TYPES[obj_type]['supports_create']


def supports_generic_url(object_type, islem=None):
    """Tip tek-parametreli `get_object_url()` ile adreslenebilir mi?

    TEK GERCEKTEN turer (`url_path` + Q402 `islem_reddi`); ikinci bir bayrak TUTULMAZ -- iki
    alan ayrisirsa biri bayatlar. Cagiran `get_object_url`u cagirmadan ONCE sorabilsin diye var.
    ENHS: `islem` verilmezse False (get_object_url da reddeder), izinli islemle True.
    """
    obj_type = normalize_object_type(object_type)
    return bool(OBJECT_TYPES[obj_type].get('url_path')) and not islem_reddi(obj_type, islem)


def list_supported_types():
    """List all supported object types"""
    return list(OBJECT_TYPES.keys())


def get_type_description(object_type):
    """Get human-readable description of object type"""
    obj_type = normalize_object_type(object_type)
    return OBJECT_TYPES[obj_type]['description']


def get_adt_type_from_url(object_url):
    """Reverse-lookup ADT type from an object URL path.

    This is the single source of truth for URL-to-type mapping, used by
    activation and syntax-check XML builders.

    Args:
        object_url: URL path like '/sap/bc/adt/oo/classes/zcl_test'

    Returns:
        ADT type string (e.g., 'CLAS/OC') or 'UNKNOWN' if not matched
    """
    # Build reverse map from url_path -> adt_type
    for obj_type_info in OBJECT_TYPES.values():
        url_segment = obj_type_info.get('url_path')
        if not url_segment:          # generic ucu olmayan tip (bkz. 'function') -- atla
            continue
        if f'/{url_segment}/' in object_url:
            return obj_type_info['adt_type']
    return 'UNKNOWN'


# Map of type -> local subdirectory for workspace file storage
_TYPE_TO_SUBDIR = {
    'class': 'classes', 'clas': 'classes',
    'interface': 'classes', 'intf': 'classes',
    'program': 'progs', 'prog': 'progs', 'report': 'progs',
    'include': 'progs', 'incl': 'progs',
    'functiongroup': 'fugr', 'fugr': 'fugr',
    'function': 'fugr', 'func': 'fugr',
    'dataelement': 'ddic', 'dtel': 'ddic',
    'domain': 'ddic', 'doma': 'ddic',
    'table': 'ddic', 'tabl': 'ddic',
    'structure': 'ddic',
    'tabletype': 'ddic', 'ttyp': 'ddic',
    'cds': 'cds', 'ddls': 'cds', 'ddl': 'cds', 'cdsview': 'cds',
    'metadataextension': 'cds', 'ddlx': 'cds', 'mde': 'cds',
    'accesscontrol': 'cds', 'dcls': 'cds', 'dcl': 'cds',
    'servicedefinition': 'cds', 'srvd': 'cds', 'srv': 'cds',
    'package': 'packages', 'devc': 'packages',
    'enhancementspot': 'enhs', 'enhs': 'enhs', 'enhsxsb': 'enhs', 'enhs/xsb': 'enhs',
}


def get_local_subdir(object_type):
    """Get local subdirectory name for storing files of this object type.

    Args:
        object_type: Object type string (canonical or alias)

    Returns:
        Subdirectory name like 'classes', 'progs', 'fugr', 'ddic'
    """
    return _TYPE_TO_SUBDIR.get(object_type.lower(), 'classes')


def format_object_name(name, object_type='class'):
    """Format object name with type prefix for display"""
    obj_type = normalize_object_type(object_type)
    desc = OBJECT_TYPES[obj_type]['description']
    return f"{desc}: {name}"


if __name__ == '__main__':
    # Test/demo
    print("Supported SAP Object Types:")
    print("=" * 70)
    for obj_type in OBJECT_TYPES:
        info = OBJECT_TYPES[obj_type]
        print(f"\n{obj_type.upper()}")
        print(f"  Description: {info['description']}")
        print(f"  ADT Type:    {info['adt_type']}")
        print(f"  URL Path:    {info['url_path'] or '(generic URL YOK -- kanonik arac gerekir)'}")
        print(f"  Extension:   {info['file_extension']}")
        print(f"  Can Create:  {info['supports_create']}")

    print("\n" + "=" * 70)
    print("\nAliases:")
    for alias, target in OBJECT_TYPE_ALIASES.items():
        print(f"  {alias} -> {target}")
