#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Production tool: Create multiple SAP Z Tables via ADT REST in one batch.

Çözüm referansı: scripts/sap_adt_lib.py create_table() pattern'i + CSV-driven batch.

Pattern özet:
- Endpoint: POST /sap/bc/adt/ddic/tables
- Content-Type: application/vnd.sap.adt.tables.v2+xml
- Body: <blue:blueSource> root + <blue:source> ile DDL annotations + define table block
- adtcore:type="TABL/DT" (DİKKAT: "TABL/DS" → Structure olur)

Kullanım:
    python populate_tables.py \\
        --package ZSD001_CLC \\
        --transport <TRANSPORT> \\
        --csv <source_root>/ZSD001_CLC/table_fields.csv \\
        --cwd <PROJECT_ROOT>

CSV format (UTF-8, header'lı, satır başına bir alan):

    ZORUNLU 8 kolon:
        table_name,table_desc,delivery_class,data_maint,field_name,is_key,type,description
    OPSİYONEL 2 kolon (varsa okunur, yoksa eski davranış aynen sürer):
        unit_field,unit_kind

    Aynı table_name'li satırlar gruplandırılır → bir tablo olur.

    `type`      : DTEL adı (`MANDT`, `KUNNR`, `ZSD001_E_VOYNO`) ya da built-in
                  (`char10`, `numc5`). ⚠ ABAP veri tipi (CURR/QUAN) DEĞİLDİR.
    `description`: alan açıklaması — SADECE belgeleme amaçlı, DDL'e yazılmaz
                  (DDIC alan etiketlerini DTEL'den alır). Tablo açıklaması
                  `table_desc` kolonudur.
    `unit_field`: bu alan bir miktar/tutar ise, birim/para-birimi alanının adı.
    `unit_kind` : `quantity` | `currency` | boş.
                  Boş bırakılırsa DTEL sözlüğünden otomatik çıkarılır
                  (`utils/ddic_semantics.py` — denetçi validator ile AYNI sözlük).
                  Çıkarılamazsa `quantity` varsayılır ve UYARI basılır.
                  ⚠ `type` kolonuna bakarak CURR/QUAN ayrımı YAPILAMAZ — orada
                  DTEL adı vardır, ABAP tipi değil (B-13).

Örnek satır:
    ZSD001_T_ORDER,Sefer Başlık,A,ALLOWED,MANDT,Y,MANDT,Client,,
    ZSD001_T_ORDER,Sefer Başlık,A,ALLOWED,ORDER_NO,Y,ZSD001_E_VOYNO,Sefer no,,
    ZSD001_T_ORDER,Sefer Başlık,A,ALLOWED,MENGE,N,MENGE_D,Miktar,MEINS,quantity
    ZSD001_T_ORDER,Sefer Başlık,A,ALLOWED,MEINS,N,MEINS,Birim,,
    ZSD001_T_ORDER,Sefer Başlık,A,ALLOWED,NETWR,N,NETWR,Tutar,WAERS,currency
    ZSD001_T_ORDER,Sefer Başlık,A,ALLOWED,WAERS,N,WAERS,Para birimi,,
"""

import argparse
import csv
import re
import sys
import io
import urllib3
from pathlib import Path
from collections import OrderedDict
from xml.sax.saxutils import escape as xml_escape

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

sys.path.insert(0, str(Path(__file__).parent))
from sap_adt_lib import set_explicit_working_dir, SAPADTClient
from utils.ad_politikasi import url_segmenti as _adt_seg  # noqa: E402 — Q393 P2a: ADT yol parcasi tek kaynak
from utils.ddic_aktivasyon import aktivasyon_notu   # "yaratildi != aktif" kapanis notu (tek kaynak)
from utils.ddic_semantics import (
    classify_unit_kind, normalize_unit_kind, UnitKindError,
    UNIT_KIND_CURRENCY, UNIT_KIND_QUANTITY,
)

# CSV sözleşmesi — TEK KAYNAK (docstring ile kodun ayrışmasını önler, B-9)
REQUIRED_CSV_COLUMNS = (
    'table_name', 'table_desc', 'delivery_class', 'data_maint',
    'field_name', 'is_key', 'type', 'description',
)
OPTIONAL_CSV_COLUMNS = ('unit_field', 'unit_kind')

# Kolon BASLIKTA olmali (yukarisi) ile HUCRE dolu olmali (asagisi) AYRI kurallardir.
# ⛔ `description` BILEREK DISARIDA: bu kolon SADECE belgeleme icindir, DDL'e YAZILMAZ
#    (build_ddl docstring'i) ve canli korpusta 3 gercek `table_fields.csv` / **359
#    satirin 175'i** (bir paketin TAMAMI) bos birakmis. Guard'a alinsaydi 175 FP verir
#    ve calisan bir paketi kirardi — "bos girdi gecerli degere donusuyor mu?" sorusunun
#    cevabi burada HAYIR: bos aciklama zaten hicbir seye donusmuyor.
ROW_REQUIRED_FIELDS = tuple(c for c in REQUIRED_CSV_COLUMNS if c != 'description')
IS_KEY_GECERLI = ('Y', 'N')


def build_ddl(table_name: str, description: str, delivery_class: str,
              data_maint: str, fields: list, unit_refs: dict = None,
              unit_kinds: dict = None, warn=None) -> str:
    """Build the DDL source for a table (Playbook §28).

    Kritik kurallar:
    - @AbapCatalog.enhancement.category : #NOT_EXTENSIBLE ZORUNLU
    - Key field'lara `not null`, non-key'lere yok
    - Quantity (QUAN) field'lar → @Semantics.quantity.unitOfMeasure : 'TABLE.UNIT_FIELD'
    - Currency (CURR) field'lar → @Semantics.amount.currencyCode : 'TABLE.WAERS_FIELD'
    - Unit field'lar (UNIT/MEINS) → @Semantics.unitOfMeasure : true marker
    - Currency code field'lar (CUKY/WAERS) → @Semantics.currencyCode : true marker

    Args:
        fields: list of dicts: {name, is_key, type, description}
                build_ddl YALNIZ name/is_key/type okur. `description` alan-bazlı
                açıklamadır ve DDL'e YAZILMAZ — DDIC alan etiketlerini DTEL'den alır
                (bu bir eksiklik değil, DDIC davranışı). Tablo açıklaması ise ayrı
                `description` PARAMETRESİDİR (@EndUserText.label).
        unit_refs: dict mapping quantity_or_amount_field_name → unit_or_currency_field_name
                   örn: {'volum': 'voleh', 'netwr': 'waers'}
        unit_kinds: dict mapping quantity_or_amount_field_name → 'quantity'|'currency'|None
                   CSV `unit_kind` kolonundan gelir (opsiyonel). None/eksik ise DTEL
                   sözlüğünden otomatik çıkarılır (utils.ddic_semantics).
        warn: opsiyonel callable(str) — sınıflandırma belirsizse uyarı basar.

    ⚠ B-13 (2026-08-19): eskiden karar `type == 'CURR'` ile veriliyordu. CSV'nin `type`
    kolonu ABAP veri tipi DEĞİL, DTEL adıdır ('netwr', 'menge_d') → koşul HİÇ tutmuyordu
    ve currency dalı ULAŞILAMAZ ölü koddu. Karar artık açık `unit_kind` + DTEL sözlüğü
    ile veriliyor ve denetçi `check_cds_currency_reference.py` ile AYNI sözlüğü kullanır.
    """
    table_name = table_name.lower()
    unit_refs = unit_refs or {}
    unit_kinds = unit_kinds or {}

    # Field DTEL lookup (lowercase) — CSV 'type' kolonu = DTEL adı ya da built-in
    type_by_name = {f['name'].lower(): f['type'].strip().lower() for f in fields}

    # Her referans için TEK karar noktası: hem tutar/miktar alanının annotation'ı
    # hem de referans alanın marker'ı bu tek karardan türer (ikisi ASLA ayrışamaz).
    kind_by_value_field = {}   # tutar/miktar alanı  → 'currency' | 'quantity'
    unit_field_markers = {}    # referans alan       → 'currency' | 'quantity'
    for value_field, ref_field in unit_refs.items():
        kind = unit_kinds.get(value_field)
        if kind is None:
            kind = classify_unit_kind(
                type_by_name.get(value_field, ''),
                type_by_name.get(ref_field, ''),
            )
        if kind is None:
            # Ne açık değer ne de tanınan DTEL → ESKİ davranış (quantity) korunur,
            # ama SESSİZ kalmaz: yanlış annotation'ın maliyeti aktivasyon hatasıdır.
            kind = UNIT_KIND_QUANTITY
            if warn:
                warn(
                    "%s.%s: unit_kind belirlenemedi (DTEL '%s' sozlukte yok) -> "
                    "'quantity' varsayildi. Tutar alaniysa CSV'ye unit_kind=currency yaz."
                    % (table_name.upper(), value_field.upper(),
                       type_by_name.get(value_field, ''))
                )
        kind_by_value_field[value_field] = kind
        unit_field_markers[ref_field] = kind

    field_lines = []
    for f in fields:
        name = f['name'].lower()
        ftype = f['type'].strip().lower()
        is_key = (f['is_key'].strip().upper() == 'Y')

        # Annotation: unit/currency code field marker
        if name in unit_field_markers:
            if unit_field_markers[name] == UNIT_KIND_CURRENCY:
                field_lines.append('  @Semantics.currencyCode : true')
            else:
                field_lines.append('  @Semantics.unitOfMeasure : true')

        # Annotation: quantity → unit OR amount → currency referansı
        if name in unit_refs:
            ref_field = unit_refs[name]
            if kind_by_value_field[name] == UNIT_KIND_CURRENCY:
                # Amount → Currency Code
                field_lines.append(f"  @Semantics.amount.currencyCode : '{table_name}.{ref_field}'")
            else:
                # Quantity → Unit of Measure
                field_lines.append(f"  @Semantics.quantity.unitOfMeasure : '{table_name}.{ref_field}'")

        # Field line — key has not null, non-key doesn't
        key_part = 'key ' if is_key else ''
        not_null_part = ' not null' if is_key else ''
        field_lines.append(f'  {key_part}{name} : {ftype}{not_null_part};')

    fields_src = '\n'.join(field_lines)

    return f'''@EndUserText.label : '{description}'
@AbapCatalog.enhancement.category : #NOT_EXTENSIBLE
@AbapCatalog.tableCategory : #TRANSPARENT
@AbapCatalog.deliveryClass : #{delivery_class.upper()}
@AbapCatalog.dataMaintenance : #{data_maint.upper()}
define table {table_name} {{
{fields_src}
}}'''


def build_xml(table_name: str, description: str, package: str,
              master_lang: str, ddl: str) -> str:
    """Build shell XML for POST — DDL gönderilmez (source/main PUT ayrıca yapılır)."""
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<blue:blueSource xmlns:blue="http://www.sap.com/wbobj/blue"
                 xmlns:adtcore="http://www.sap.com/adt/core"
                 adtcore:name="{table_name.upper()}"
                 adtcore:type="TABL/DT"
                 adtcore:description="{xml_escape(description)}"
                 adtcore:masterLanguage="{master_lang}">
  <adtcore:packageRef adtcore:uri="/sap/bc/adt/packages/{_adt_seg(package)}"
                      adtcore:type="DEVC/K"
                      adtcore:name="{package.upper()}"/>
</blue:blueSource>'''


def table_varlik_sondasi(client: SAPADTClient, name: str) -> tuple:
    """Tablo var mi? UC-DEGERLI: (True,'checked_found') · (False,'checked_absent') ·
    (None,'unavailable:<sebep>').

    ⛔ `None` "YOK" DEGILDIR. Eskiden govde tek satirdi — `return r.status_code == 200`
    — ve GET **500**/403/timeout False donuyordu; cagiran bunu "obje yok" okuyup
    dogrudan **CREATE** dalina sapiyordu. Burada sonuc okuma degil YAZMA'dir:
    yanlis "yok" karari, canlida DURAN bir tablonun uzerine CREATE denemesidir.
    "bakamadim" ile "yok" ayni sonuca DUSEMEZ.

    Ayni dosyadaki `readback_dogrula` bu ayrimi ZATEN yapiyordu ('OLCULEMEDI' ucuncu
    degeri); varlik sondasi ondan geri kalmisti — tutarsizlik bu fonksiyondaydi.
    Kanonik sozluk: `mcp_servers/sap_adt/tools/atom.py` `_varlik_sondasi`
    (`checked_absent` / `unavailable:http_500`) — yeni sozluk ICAT EDILMEDI.
    """
    try:
        r = client.session.get(
            client.url + f'/sap/bc/adt/ddic/tables/{_adt_seg(name)}',
            verify=False, timeout=10
        )
    except Exception as exc:            # noqa: BLE001 — teshis bozulmasin
        return None, 'unavailable:%s' % type(exc).__name__
    kod = getattr(r, 'status_code', None)
    if kod == 200:
        return True, 'checked_found'
    if kod == 404:
        return False, 'checked_absent'
    return None, 'unavailable:http_%s' % kod


# Bir DDL ALAN satiri: `  [key ]<ad> : <tip>[ not null];`
# Annotation (`@...`), baslik (`define table ...`) ve suslu parantez ELENIR.
_ALAN_SATIRI_RE = re.compile(r'^\s*(?:key\s+)?[A-Za-z_]\w*\s*:\s*[^;]+;\s*$')


def ddl_alan_sayisi(ddl: str) -> int:
    """DDL govdesindeki ALAN tanimlarinin sayisi (annotation/baslik/paranteZ haric).

    Neden alan SAYISI: playbook `adt-tables-structures.md` §12
    (*"Kesin kanit: DD03L'den alan sayisi oku"*). Metin birebir kiyasi
    KULLANILMAZ — SAP kaynagi normalize eder (girinti, yorum atma, gereksiz
    annotation silme) ve her normalizasyon sahte "FARKLI" uretirdi.
    """
    n = 0
    for ln in (ddl or '').splitlines():
        s = ln.strip()
        if not s or s.startswith('@') or s.startswith('//') or s.startswith('define'):
            continue
        if _ALAN_SATIRI_RE.match(ln):
            n += 1
    return n


def readback_dogrula(client: SAPADTClient, table_name: str, beklenen_alan: int):
    """Canlidaki tablonun KAYNAGINI oku ve alan sayisini kiyasla.

    ⛔ Bu fonksiyon `[SKIP] zaten var -> return True` SAHTE YESILININ panzehiridir.
    Olculmus vaka (2026-08-19): yarim shell uzerinde kosuldu, ekrana *"1 basarili,
    0 hatali"* yazdi ve **exit 0** verdi; `adt_get` readback'i **tek satirlik shell**
    gosterdi => HICBIR SEY yazilmamisti. "Obje var" ile "obje DOGRU" ayni sey degildir.

    Doner: (durum, detay, canli_alan_sayisi)
      durum: 'AYNI' | 'FARKLI' | 'OLCULEMEDI'
    ⚠ 'OLCULEMEDI' cagirana **temiz** diye donmez — "olculemedi != temiz".
    """
    url = client.url + f'/sap/bc/adt/ddic/tables/{_adt_seg(table_name)}/source/main'
    try:
        r = client.session.get(url, headers={'Accept': 'text/plain'},
                               verify=False, timeout=30)
    except Exception as e:
        return 'OLCULEMEDI', f'kaynak GET hatasi: {e.__class__.__name__}: {e}', None
    if r.status_code != 200:
        return 'OLCULEMEDI', f'kaynak GET status={r.status_code}', None

    canli = ddl_alan_sayisi(r.text)
    if canli == 0:
        return ('FARKLI',
                f'canlida 0 alan (BOS/YARIM SHELL), beklenen {beklenen_alan}', canli)
    if canli != beklenen_alan:
        return ('FARKLI',
                f'canli {canli} alan != CSV {beklenen_alan} alan', canli)
    return 'AYNI', f'{canli} alan eslesti', canli


def create_one(client: SAPADTClient, csrf: str, table_name: str,
               description: str, delivery_class: str, data_maint: str,
               fields: list, package: str, transport: str,
               master_lang: str = 'TR',
               unit_refs: dict = None,
               unit_kinds: dict = None,
               force_recreate: bool = False,
               dry_run: bool = False) -> bool:
    table_name = table_name.upper()
    if dry_run:
        exists = False
    else:
        var, sonda = table_varlik_sondasi(client, table_name)
        if var is None:
            # "olculemedi" != "yok" — ne CREATE ne DELETE denenir (fail-closed).
            print(f'  [FAIL] {table_name} varlik kontrolu OLCULEMEDI — {sonda}')
            print(f'         "olculemedi" != "yok": CREATE/DELETE DENENMEDI (fail-closed).')
            return False
        exists = var

    if exists and not force_recreate:
        # ⛔ ESKIDEN: `print('[SKIP] zaten var'); return True` — obje VAR sanilip
        # icerigi HIC dogrulanmiyordu (sahte yesil). Idempotans KORUNUR: gercekten
        # ayni olan obje yine True doner ve hicbir yazma yapilmaz; degisen tek sey
        # "ayni" iddiasinin artik OLCULMESI.
        durum, detay, canli = readback_dogrula(client, table_name, len(fields))
        if durum == 'AYNI':
            print(f'  [SKIP] {table_name} zaten var — readback DOGRULANDI ({detay})')
            return True
        if durum == 'FARKLI':
            print(f'  [FAIL] {table_name} var AMA icerik farkli — {detay}')
            # Q315: `--force-recreate` global bayraktir (tum CSV tablolarina
            # uygulanir); kapsami yalniz `--only` daraltir => oneri TEK tabloya
            # daraltilir. DELETE transport'ta silme kalintisi birakir
            # (playbook/adt-tables-structures.md, 2026-08-19 canli olcum).
            print(f'         Yazma YAPILMADI. Icerigi guncellemek icin: '
                  f'--force-recreate --only {table_name} (DELETE+CREATE yapar, '
                  f'transport\'ta silme kalintisi birakir; bagimli objesi olan '
                  f'tabloda KULLANMA)')
            return False
        print(f'  [FAIL] {table_name} var ama readback DOGRULANAMADI — {detay}')
        print(f'         "olculemedi" != "temiz" (fail-closed).')
        return False

    ddl = build_ddl(table_name, description, delivery_class, data_maint, fields,
                    unit_refs, unit_kinds,
                    warn=lambda m: print(f'  [WARN] {m}'))
    xml_payload = build_xml(table_name, description, package, master_lang, ddl)

    if dry_run:
        print(f'\n--- DRY-RUN: {table_name} ({len(fields)} fields) ---')
        print(ddl)
        return True

    if force_recreate and exists:
        del_resp = client.session.delete(
            client.url + f'/sap/bc/adt/ddic/tables/{_adt_seg(table_name)}',
            params={'corrNr': transport},
            headers={'X-CSRF-Token': csrf, 'Accept': 'application/xml'},
            verify=False, timeout=30
        )
        if del_resp.status_code not in (200, 204):
            print(f'  [WARN] DELETE {table_name} failed: {del_resp.status_code}')

    # Step 1: POST shell create — body içinde DDL var ama bu sistemde SAP body DDL'i ignore ediyor.
    # SAP sadece metadata kullanır (name, package, desc, type) ve default DDL koyar.
    # GERÇEK DDL'i ayrıca /source/main'a PUT etmek gerek (Step 2).
    r = client.session.post(
        client.url + '/sap/bc/adt/ddic/tables',
        params={'corrNr': transport},
        headers={
            'X-CSRF-Token': csrf,
            'Content-Type': 'application/vnd.sap.adt.tables.v2+xml; charset=utf-8',
            'Accept': 'application/vnd.sap.adt.tables.v2+xml',
            'sap-client': '100',
            'sap-language': 'TR',
        },
        data=xml_payload.encode('utf-8'),
        verify=False, timeout=60
    )
    if r.status_code not in (200, 201):
        print(f'  [FAIL] {table_name} CREATE status={r.status_code}')
        print(f'         Body: {r.text[:600]}')
        return False

    # Step 2: Manual LOCK + PUT /source/main + UNLOCK
    # Library'nin set_object_source() If-Match gönderiyor (412 mismatch). Manual gidiyoruz.
    object_url = f'/sap/bc/adt/ddic/tables/{_adt_seg(table_name)}'

    # LOCK
    lr = client.session.post(
        client.url + object_url,
        params={'_action':'LOCK', 'accessMode':'MODIFY', 'corrNr':transport},
        headers={
            'X-CSRF-Token': csrf,
            'X-sap-adt-sessiontype': 'stateful',
            'Accept': 'application/*,application/vnd.sap.as+xml;dataname=com.sap.adt.lock.result',
        },
        verify=False, timeout=15
    )
    m = re.search(r'<LOCK_HANDLE[^>]*>([^<]+)</LOCK_HANDLE>', lr.text)
    handle = m.group(1) if m else None
    if not handle:
        print(f'  [FAIL] {table_name} LOCK failed: {lr.status_code}')
        return False

    # ②(a) CORRNR — SAP'nin lock yanitindaki deger OTORITEDIR (`sap_adt_lib.py`:
    # *"SAP's CORRNR in the lock response is authoritative"*). Eskiden yalniz
    # LOCK_HANDLE okunuyordu ve PUT, KULLANICININ verdigi `transport` ile
    # gidiyordu. Olculmus sonuc (2026-08-19, kontrol gruplu): S-tipi **gorev**
    # verilince 9/9 tablo `CTS_WBO_API 020` (409); K-tipi **istek** verilince
    # 9/9 DDL pushed, 409 YOK. SAP her zaman K-tipi istegi dondurur => onu kullan.
    mc = re.search(r'<CORRNR[^>]*>([^<]*)</CORRNR>', lr.text)
    corrnr_actual = (mc.group(1).strip() if mc else '') or None
    etkin_transport = transport
    if corrnr_actual and corrnr_actual != transport:
        etkin_transport = corrnr_actual
        print(f'  [INFO] {table_name}: SAP CORRNR={corrnr_actual} '
              f'(istenen {transport}) -> PUT CORRNR ile yapilir')
    elif not corrnr_actual:
        # ⚠ Bosluk BLOK DEGIL: bazi obje tiplerinde CORRNR hic donmez. Ama
        # SESSIZ de kalmaz — 409 gelirse teshis buradan baslasin.
        print(f'  [WARN] {table_name}: lock yanitinda CORRNR yok '
              f'-> istenen transport kullanilyor ({transport}), dogrulanamadi')

    try:
        # PUT source/main — If-Match GÖNDERME!
        pr = client.session.put(
            client.url + object_url + '/source/main',
            params={'corrNr': etkin_transport, 'lockHandle': handle},
            headers={
                'X-CSRF-Token': csrf,
                'Content-Type': 'text/plain; charset=utf-8',
                'Accept': '*/*',
            },
            data=ddl.encode('utf-8'),
            verify=False, timeout=60
        )
        if pr.status_code in (200, 201, 204):
            print(f'  [OK]   {table_name}  ({len(fields)} fields, DDL pushed)')
            success = True
        else:
            print(f'  [FAIL] {table_name} PUT source/main status={pr.status_code}')
            print(f'         Body: {pr.text[:600]}')
            success = False
    finally:
        # UNLOCK garantili
        try:
            client.session.post(
                client.url + object_url,
                params={'_action':'UNLOCK', 'lockHandle':handle},
                headers={'X-CSRF-Token':csrf, 'X-sap-adt-sessiontype':'stateful'},
                verify=False, timeout=10
            )
        except Exception:
            pass

    return success


def main():
    parser = argparse.ArgumentParser(
        description='Batch-create SAP Z Tables from CSV'
    )
    parser.add_argument('--package', required=True)
    parser.add_argument('--transport', required=True)
    parser.add_argument('--csv', required=True)
    parser.add_argument('--cwd')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--force-recreate', action='store_true')
    parser.add_argument('--only', help='Comma-separated list of table names to process (rest skipped)')
    args = parser.parse_args()

    if args.cwd:
        set_explicit_working_dir(args.cwd)

    csv_path = Path(args.csv)
    if not csv_path.exists():
        print(f'[FAIL] CSV bulunamadı: {csv_path}')
        return 1

    only_set = None
    if args.only:
        only_set = {x.strip().upper() for x in args.only.split(',')}

    # Group rows by table_name
    tables = OrderedDict()
    with open(csv_path, encoding='utf-8') as f:
        reader = csv.DictReader(f)

        # B-9: kolon sözleşmesi ERKEN ve AÇIK doğrulanır. Eskiden eksik kolon
        # `r.get(..., '')` ile sessizce boşa düşüyordu → hatalı DDL, sebebi görünmez.
        header = [(h or '').strip() for h in (reader.fieldnames or [])]
        missing = [c for c in REQUIRED_CSV_COLUMNS if c not in header]
        if missing:
            print(f'[FAIL] CSV zorunlu kolon(lar) eksik: {", ".join(missing)}')
            print(f'       Bulunan header: {", ".join(header) or "(bos)"}')
            print(f'       Beklenen (zorunlu): {", ".join(REQUIRED_CSV_COLUMNS)}')
            print(f'       Opsiyonel        : {", ".join(OPTIONAL_CSV_COLUMNS)}')
            return 1
        for opt in OPTIONAL_CSV_COLUMNS:
            if opt not in header:
                print(f'[INFO] CSV opsiyonel kolon yok: {opt} (eski davranis surer)')
        unknown = [h for h in header
                   if h and h not in REQUIRED_CSV_COLUMNS and h not in OPTIONAL_CSV_COLUMNS]
        if unknown:
            print(f'[WARN] CSV taninmayan kolon(lar) yok sayiliyor: {", ".join(unknown)}')

        satir_ihlalleri = []          # (satir_no, tablo, alan, sebep)
        for row_no, r in enumerate(reader, start=2):
            # ⚠ HAM alanlar, NORMALIZASYONDAN ONCE okunur (kardes kusur
            # populate_message_class #41 Y-1: bos girdi sessizce GECERLI bir degere
            # donusuyordu). Burada ikizleri: bos `is_key` -> `!= 'Y'` testinden gecip
            # sessizce NON-KEY olur; bos `delivery_class` -> DDL'e `#` yazilir; bos
            # `field_name`/`type` -> `  : ;` gibi BOZUK bir alan satiri uretir; bos
            # `table_desc` -> @EndUserText.label bos kalir (ADR 0005-D).
            ham = {k: str(r.get(k) or '').strip() for k in REQUIRED_CSV_COLUMNS}
            if not any(ham.values()):
                continue                          # dolgu/ayirac satiri — hata DEGIL
            tname = ham['table_name'].upper()
            if only_set and tname and tname not in only_set:
                continue                          # --only ile elenen satir denetlenmez
            bos = [a for a in ROW_REQUIRED_FIELDS if not ham[a]]
            if bos:
                for a in bos:
                    satir_ihlalleri.append((row_no, tname or '?', a, 'BOS'))
                continue                          # <- FAIL-CLOSED: satir ISLENMEZ
            if ham['is_key'].upper() not in IS_KEY_GECERLI:
                # 'Yes'/'X'/'1' gibi bir yazim `== 'Y'` testinden gecemez ve alan
                # SESSIZCE non-key olur -> yanlis birincil anahtar, hata mesaji YOK.
                satir_ihlalleri.append((row_no, tname, 'is_key',
                                        'yalniz Y/N kabul edilir (gorulen: %r)'
                                        % ham['is_key']))
                continue
            if tname not in tables:
                tables[tname] = {
                    'description': ham['table_desc'],
                    'delivery_class': ham['delivery_class'],
                    'data_maint': ham['data_maint'],
                    'fields': [],
                    'unit_refs': {},   # quantity_or_amount_field → unit_field
                    'unit_kinds': {},  # quantity_or_amount_field → 'quantity'|'currency'
                }
            fname = ham['field_name']
            unit_field = r.get('unit_field', '').strip()
            tables[tname]['fields'].append({
                'name': fname,
                'is_key': ham['is_key'],
                'type': ham['type'],
                # `description` GUARD DISI (yukaridaki gerekce): bos olabilir,
                # zaten DDL'e yazilmaz — yalniz belgeleme icin tasinir.
                'description': ham['description'],
            })
            if unit_field:
                tables[tname]['unit_refs'][fname.lower()] = unit_field.lower()
                # FAIL-CLOSED: yazım hatası sessizce quantity'ye düşerse B-13 geri gelir.
                try:
                    kind = normalize_unit_kind(r.get('unit_kind'))
                except UnitKindError as e:
                    print(f'[FAIL] CSV satir {row_no} ({tname}.{fname}): {e}')
                    return 1
                if kind:
                    tables[tname]['unit_kinds'][fname.lower()] = kind
            elif (r.get('unit_kind') or '').strip():
                # unit_kind var ama unit_field yok → referans kurulamaz, sessiz yutma.
                print(f'[WARN] CSV satir {row_no} ({tname}.{fname}): unit_kind verilmis '
                      f'ama unit_field bos — yok sayildi')

        if satir_ihlalleri:
            # TUM ihlaller tek seferde (tur tur kesif YOK) ve SAP'ye HIC gidilmeden.
            print(f'[FAIL] {len(satir_ihlalleri)} CSV alani YARIM/GECERSIZ '
                  f'— HICBIR tablo yazilmadi (fail-closed).')
            for sn, tn, alan, sebep in satir_ihlalleri:
                print(f'    satir {sn} ({tn}): `{alan}` {sebep}')
            print('  ⚠ Yazilsaydi: bos `is_key` sessizce NON-KEY olur (yanlis birincil '
                  'anahtar), bos `delivery_class`/`data_maint` DDL\'e `#` yazar, bos '
                  '`field_name`/`type` BOZUK alan satiri uretir, bos `table_desc` ise '
                  'ADR 0005-D ihlali olan ACIKLAMASIZ tablo yaratir.')
            print('  (Not: `description` kolonu BOS BIRAKILABILIR — DDL\'e yazilmaz.)')
            return 1

    print(f'[INFO] CSV → {len(tables)} tablo yüklendi')
    for tname, t in tables.items():
        print(f'  {tname:25} fields={len(t["fields"]):3}  desc={t["description"]}')

    if not tables:
        print('[FAIL] CSV boş veya filtre eşleşmedi')
        return 1

    # ADR 0005-A parti ad kapısı (B119): istemci KURULMADAN ÖNCE tüm parti denetlenir; tek bir
    # müşteri dışı ad ⇒ HİÇBİR satır yazılmaz (yarım parti yok). Karar: object_types.push_ad_alani_hatasi.
    from object_types import parti_ad_kapisi
    from sap_adt_lib import get_explicit_working_dir as _b119_kok
    if not parti_ad_kapisi([(t, 'table') for t in tables], root=_b119_kok()):
        return 2

    client = SAPADTClient()

    csrf = ''
    if not args.dry_run:
        client._invalidate_csrf_cache()
        r = client.session.get(
            client.url + '/sap/bc/adt/discovery',
            params={'sap-client': '100', 'sap-language': 'TR'},
            headers={'X-CSRF-Token': 'Fetch'},
            verify=False
        )
        csrf = r.headers.get('X-CSRF-Token', '')
        if not csrf:
            print('[FAIL] CSRF token alınamadı')
            return 1
        print(f'\n[OK] CSRF: {csrf[:24]}...')

    ok = 0
    fail = 0
    islenenler = []
    print('\n=== Creating tables ===')
    for tname, t in tables.items():
        if create_one(client=client, csrf=csrf, table_name=tname,
                      description=t['description'],
                      delivery_class=t['delivery_class'],
                      data_maint=t['data_maint'],
                      fields=t['fields'],
                      package=args.package, transport=args.transport,
                      unit_refs=t.get('unit_refs', {}),
                      unit_kinds=t.get('unit_kinds', {}),
                      force_recreate=args.force_recreate, dry_run=args.dry_run):
            ok += 1
            islenenler.append(tname)
        else:
            fail += 1

    print(f'\n=== Sonuç: {ok} başarılı, {fail} hatalı ===')
    # "exit 0 != kanit": obje islendi ama AKTIF DEGIL. Sessiz [OK] kabul edilemez.
    if not args.dry_run:
        print(aktivasyon_notu('table', islenenler, args.cwd))
    return 0 if fail == 0 else 1


if __name__ == '__main__':
    raise SystemExit(main())
