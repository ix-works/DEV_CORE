#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Production tool: Create multiple SAP Z Domains via ADT REST in one batch.

Çözüm referansı: SAP_ADT_PLAYBOOK.md §26.1 (Domain yaratma pattern'i)

Kullanım:
    python populate_domains.py \\
        --package ZSD001_CLC \\
        --transport <TRANSPORT> \\
        --csv <source_root>/ZSD001_CLC/domains.csv \\
        --cwd <PROJECT_ROOT>
    (--responsible <SAP_USER> opsiyonel: verilmezse baglanti kullanicisi yazilir;
     o da cozulemezse exit 2 — yer tutucu yazilmaz.)

CSV format (UTF-8, header'lı):
    ZORUNLU 5 kolon: name,datatype,length,decimals,description
    OPSİYONEL 1 kolon: fixed_values
    ⛔ Zorunlu kolonun BAŞLIKTA olmaması ve HÜCRESİNİN boş olması AYRI hatalardır;
       ikisi de yazma başlamadan durdurulur (fail-closed). Boş `decimals` sessizce
       `0` OLMAZ — `0` geçerli bir değerdir (canlı korpus: 55 satırın 53'ü açıkça `0`).

    name,datatype,length,decimals,description,fixed_values
    ZSD001_D_VOYNO,NUMC,10,0,Sefer Numarası,
    ZSD001_D_BOOKDS,CHAR,6,0,Teslim durumu,YOLDA=Yolda;TESLIM=Teslim edildi
    ZSD001_D_TRMODCAT,CHAR,1,0,Taşıma türü,1=Karayolu;2=Demiryolu;3=Denizyolu

fixed_values kolonu:
    - boş → fixed value yok
    - `VAL1=Label1;VAL2=Label2;VAL3=Label3` formatı (noktalı virgül ile ayrılmış)
"""

import argparse
import csv
import re
import sys
import io
import urllib3
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# sap_adt_lib path
sys.path.insert(0, str(Path(__file__).parent))

from sap_adt_lib import set_explicit_working_dir, SAPADTClient
from utils.ad_politikasi import url_segmenti as _adt_seg  # noqa: E402 — Q393 P2a: ADT yol parcasi tek kaynak
from utils.ddic_aktivasyon import aktivasyon_notu   # "yaratildi != aktif" kapanis notu (tek kaynak)
from utils.xml_kacis import attr_escape, sorumlu_coz, SORUMLU_YOK_MESAJI  # oznitelik kacisi + responsible (Issue #339, tek kaynak)


def parse_fixed_values(fv_str: str) -> list:
    """Parse `VAL1=Label1;VAL2=Label2` → [(VAL1, Label1), (VAL2, Label2)]"""
    if not fv_str or not fv_str.strip():
        return []
    result = []
    for pair in fv_str.split(';'):
        pair = pair.strip()
        if '=' in pair:
            val, label = pair.split('=', 1)
            result.append((val.strip(), label.strip()))
    return result


# CSV sozlesmesi — TEK KAYNAK (docstring ile kodun ayrismasini onler; populate_tables B-9)
REQUIRED_CSV_COLUMNS = ('name', 'datatype', 'length', 'decimals', 'description')
OPTIONAL_CSV_COLUMNS = ('fixed_values',)


class DomainCsvKolonEksikError(ValueError):
    """CSV BASLIGINDA zorunlu kolon YOK — yazma BASLAMADAN durdurulur.

    Ayri tip: bos HUCRE ile eksik KOLON farkli kusurlardir ve farkli duzeltme
    ister (satiri doldur / CSV semasini duzelt). Tek tipe indirgenirse iki
    guard'dan biri digerini maskeler ve mutasyonla olculemez hale gelir.
    """


class DomainSatiriEksikError(ValueError):
    """CSV'de YARIM/GECERSIZ doldurulmus satir(lar) var — yazma BASLAMADAN durdurulur."""


def load_domains_from_csv(csv_path: Path) -> list:
    """CSV oku -> [{name, datatype, length, decimals, description, fixed_values}, ...]

    ⛔ FAIL-CLOSED. Guard'lar bilerek BURADA (uretim noktasinda) duruyor: `main()`e
    konsaydi bu fonksiyonu dogrudan import eden bir cagiran onlari atlardi
    ("gate'lenmemis kural ~ kuralsiz"). `--dry-run` da ayni kapiya carpar.

    ⚠ HAM alan okunur, NORMALIZASYONDAN ONCE. Sinif kanidi — kardes kusur
    `populate_message_class` #41 Y-1 (2026-08-29): `''.zfill(3)` == `'000'`
    ve `'000'` GECERLI bir degerdi, yani BOS girdi sessizce GECERLI bir degere
    donusuyordu. Buradaki ikizi: `int(r.get('decimals','0') or '0')` bos
    `decimals`i **0** yapardi ve `0` GECERLI bir degerdir — canli korpusta
    (2 gercek `domains.csv`, 55 satir) **53 satir acikca `0` yaziyor**.
    Normalizasyon SONRASINA bakan bir kontrol "bos" ile "acikca 0"i ayirt EDEMEZ:
    ya sessiz ezme surer ya 53 satir kirilir.

    ⚠ `fixed_values` BILEREK guard DISI: ayni korpusta 55 satirin **41'i** bos ve
    bos olmasi MESRU (sabit degeri olmayan domain). Guard'a alinsaydi 41 FP.

    TAMAMEN bos satir (zorunlu alanlarin hepsi bos) dolgu sayilir, sessizce atlanir.
    """
    rows = []
    eksikler = []                      # (satir_no, ad, alan, sebep)
    with open(csv_path, encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        basliklar = [(h or '').strip() for h in (reader.fieldnames or [])]
        yok = [c for c in REQUIRED_CSV_COLUMNS if c not in basliklar]
        if yok:
            raise DomainCsvKolonEksikError(
                'CSV zorunlu kolon(lar) eksik: %s\n'
                '  Bulunan baslik: %s\n'
                '  Beklenen      : %s   (opsiyonel: %s)\n'
                '  ⚠ Eskiden eksik kolon `r.get(kolon, <varsayilan>)` ile SESSIZCE\n'
                '    varsayilana dusuyordu (length -> 10, datatype -> CHAR): YANLIS\n'
                '    tipte/uzunlukta domain yaratilir ve sebebi ciktida gorunmez.'
                % (', '.join(yok), ', '.join(basliklar) or '(bos)',
                   ', '.join(REQUIRED_CSV_COLUMNS), ', '.join(OPTIONAL_CSV_COLUMNS)))

        for r in reader:
            satir_no = reader.line_num          # CSV'deki GERCEK satir (header dahil)
            ham = {k: str(r.get(k) or '').strip() for k in REQUIRED_CSV_COLUMNS}
            if not any(ham.values()):
                continue                        # dolgu/ayirac satiri — hata DEGIL
            bos = [a for a in REQUIRED_CSV_COLUMNS if not ham[a]]
            if bos:
                for a in bos:
                    eksikler.append((satir_no, ham['name'], a, 'BOS'))
                continue                        # <- FAIL-CLOSED: satir ISLENMEZ
            try:
                uzunluk = int(ham['length'])
                ondalik = int(ham['decimals'])
            except ValueError:
                eksikler.append((satir_no, ham['name'], 'length/decimals',
                                 'SAYI DEGIL (length=%r decimals=%r)'
                                 % (ham['length'], ham['decimals'])))
                continue
            rows.append({
                'name': ham['name'],
                'datatype': ham['datatype'].upper(),
                'length': uzunluk,
                'decimals': ondalik,
                'description': ham['description'],
                'fixed_values': parse_fixed_values(r.get('fixed_values', '')),
            })

    if eksikler:
        # TUM ihlaller tek seferde: yazar CSV'yi tek turda duzeltsin, her kosumda
        # bir sonrakini kesfetmesin (populate_message_class #37 tasarim karari).
        detay = '\n'.join('    satir %d (%s): `%s` %s' % (sn, ad or '?', alan, sebep)
                          for sn, ad, alan, sebep in eksikler)
        raise DomainSatiriEksikError(
            '%d CSV alani YARIM/GECERSIZ — HICBIRI yazilmadi (fail-closed).\n'
            '  ⚠ Yazilsaydi: bos `decimals` sessizce **0**, bos `length` varsayilan\n'
            '    uzunluk olurdu; bos `description` ise ADR 0005-D ihlali olan\n'
            '    ACIKLAMASIZ bir domain yaratirdi ("Title/description bos birakilmaz"),\n'
            '    bos `name` tasiyan satir ise haber verilmeden DUSURULURDU.\n'
            '  Eksik/gecersiz alanlar:\n%s\n'
            '  Cozum: alani doldur, ya da satir domain degilse CSV\'den tumden cikar.\n'
            '  (Not: `0` GECERLI bir decimals degeridir — acikca yazildiginda kabul edilir.)'
            % (len(eksikler), detay))
    return rows


def calculate_output_length(datatype: str, length: int, decimals: int) -> int:
    """SAP'nin domain output length hesabı (SE11 önerisi ile uyumlu).

    Formül:
      CHAR/NUMC/DATS/TIMS/CLNT  → length
      INT1                      → 4   (-128..127)
      INT2                      → 6   (-32768..32767)
      INT4                      → 11  (-2147483648..2147483647)
      INT8                      → 20
      DEC/QUAN/CURR             → length + 4 (sign + decimal nokta + thousand sep'ler için)
    """
    dt = datatype.upper()
    if dt == 'INT1':
        return 4
    if dt == 'INT2':
        return 6
    if dt == 'INT4':
        return 11
    if dt == 'INT8':
        return 20
    if dt in ('DEC', 'QUAN', 'CURR'):
        return length + 4
    return length  # CHAR, NUMC, DATS, TIMS, CLNT, vb.


def build_xml(name: str, description: str, package: str, responsible: str,
              datatype: str, length: int, decimals: int,
              fixed_values: list) -> str:
    """Build domain XML payload with optional fixed values."""
    name = name.upper()
    package = package.upper()
    length_str = f'{length:06d}'
    decimals_str = f'{decimals:06d}'
    output_length = calculate_output_length(datatype, length, decimals)
    output_length_str = f'{output_length:06d}'

    # Fixed values block
    if fixed_values:
        fv_xml_parts = []
        for idx, (val, label) in enumerate(fixed_values, start=1):
            fv_xml_parts.append(
                f'      <doma:fixValue>\n'
                f'        <doma:position>{idx:04d}</doma:position>\n'
                f'        <doma:low>{xml_escape(val)}</doma:low>\n'
                f'        <doma:high/>\n'
                f'        <doma:text>{xml_escape(label)}</doma:text>\n'
                f'      </doma:fixValue>'
            )
        fv_block = '\n'.join(fv_xml_parts)
        fix_values_xml = f'<doma:fixValues>\n{fv_block}\n    </doma:fixValues>'
    else:
        fix_values_xml = '<doma:fixValues/>'

    return f'''<?xml version="1.0" encoding="UTF-8"?>
<doma:domain adtcore:responsible="{attr_escape(responsible)}"
             adtcore:masterLanguage="TR"
             adtcore:abapLanguageVersion="standard"
             adtcore:name="{name}"
             adtcore:type="DOMA/DD"
             adtcore:description="{attr_escape(description)}"
             adtcore:language="TR"
             xmlns:doma="http://www.sap.com/dictionary/domain"
             xmlns:adtcore="http://www.sap.com/adt/core">
  <adtcore:packageRef adtcore:uri="/sap/bc/adt/packages/{_adt_seg(package)}"
                      adtcore:type="DEVC/K"
                      adtcore:name="{package}"/>
  <doma:content>
    <doma:typeInformation>
      <doma:datatype>{datatype}</doma:datatype>
      <doma:length>{length_str}</doma:length>
      <doma:decimals>{decimals_str}</doma:decimals>
    </doma:typeInformation>
    <doma:outputInformation>
      <doma:length>{output_length_str}</doma:length>
      <doma:style>00</doma:style>
      <doma:conversionExit/>
      <doma:signExists>false</doma:signExists>
      <doma:lowercase>false</doma:lowercase>
      <doma:ampmFormat>false</doma:ampmFormat>
    </doma:outputInformation>
    <doma:valueInformation>
      <doma:valueTableRef/>
      <doma:appendExists>false</doma:appendExists>
      {fix_values_xml}
    </doma:valueInformation>
  </doma:content>
</doma:domain>'''


def domain_varlik_sondasi(client: SAPADTClient, name: str) -> tuple:
    """Domain var mi? UC-DEGERLI: (True,'checked_found') · (False,'checked_absent') ·
    (None,'unavailable:<sebep>').

    ⛔ `None` "YOK" DEGILDIR. Eskiden govde tek satirdi — `return r.status_code == 200`
    — ve GET 500/403/timeout **False** donuyordu; cagiran bunu "obje yok" okuyup
    dogrudan **CREATE** dalina sapiyordu. Buradaki sonuc okuma degil YAZMA'dir:
    "bakamadim" ile "yok" ayni sonuca DUSEMEZ.
    Kanonik ayrim: `mcp_servers/sap_adt/tools/atom.py` `_varlik_sondasi`
    (`checked_absent` / `unavailable:http_500`) — yeni sozluk ICAT EDILMEDI.
    """
    try:
        r = client.session.get(
            client.url + f'/sap/bc/adt/ddic/domains/{_adt_seg(name)}',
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


def create_one(client: SAPADTClient, csrf: str, name: str, description: str,
               package: str, responsible: str, transport: str,
               datatype: str, length: int, decimals: int,
               fixed_values: list, dry_run: bool = False) -> bool:
    name = name.upper()

    if not dry_run:
        var, sonda = domain_varlik_sondasi(client, name)
        if var is None:
            # "olculemedi" != "yok" — CREATE denenmez (fail-closed).
            print(f'  [FAIL] {name} varlik kontrolu OLCULEMEDI — {sonda}')
            print(f'         "olculemedi" != "yok": CREATE DENENMEDI (fail-closed).')
            return False
        if var:
            print(f'  [SKIP] {name} zaten var')
            return True

    xml_payload = build_xml(
        name=name, description=description, package=package,
        responsible=responsible, datatype=datatype, length=length,
        decimals=decimals, fixed_values=fixed_values
    )

    if dry_run:
        print(f'\n--- DRY-RUN XML: {name} ---')
        print(xml_payload[:1200])
        return True

    r = client.session.post(
        client.url + '/sap/bc/adt/ddic/domains',
        params={'corrNr': transport},
        headers={
            'X-CSRF-Token': csrf,
            'Content-Type': 'application/vnd.sap.adt.domains.v2+xml; charset=utf-8',
            'Accept': 'application/vnd.sap.adt.domains.v2+xml',
            'sap-client': '100',
            'sap-language': 'TR',
        },
        data=xml_payload.encode('utf-8'),
        verify=False, timeout=30
    )
    if r.status_code in (200, 201):
        fv_note = f' (+ {len(fixed_values)} fixed values)' if fixed_values else ''
        print(f'  [OK]   {name} yaratıldı{fv_note}')
        return True
    else:
        print(f'  [FAIL] {name} status={r.status_code}')
        print(f'         Body: {r.text[:400]}')
        return False


def main():
    parser = argparse.ArgumentParser(
        description='Batch-create SAP Z Domains from CSV (uses SAP_ADT_PLAYBOOK §26.1 pattern)'
    )
    parser.add_argument('--package', required=True, help='Package name (e.g. ZSD001_CLC)')
    parser.add_argument('--transport', required=True, help='Transport (e.g. <TRANSPORT>)')
    parser.add_argument('--responsible', default=None,
                        help='Responsible user (varsayilan: baglanti kullanicisi; '
                             'cozulemezse exit 2)')
    parser.add_argument('--csv', required=True, help='CSV file path')
    parser.add_argument('--cwd', help='Working dir with .conn_adt')
    parser.add_argument('--dry-run', action='store_true',
                        help='Print XML only, do not POST')
    args = parser.parse_args()

    if args.cwd:
        set_explicit_working_dir(args.cwd)

    csv_path = Path(args.csv)
    if not csv_path.exists():
        print(f'[FAIL] CSV bulunamadı: {csv_path}')
        return 1

    # Load CSV — guard'lar load_domains_from_csv ICINDE (uretim noktasi), main()'de DEGIL.
    try:
        rows = load_domains_from_csv(csv_path)
    except (DomainCsvKolonEksikError, DomainSatiriEksikError) as e:
        print(f'[FAIL] {e}')
        return 1

    print(f'[INFO] CSV → {len(rows)} domain yüklendi')

    if not rows:
        print('[FAIL] CSV boş')
        return 1

    # ADR 0005-A parti ad kapısı (B119): istemci KURULMADAN ÖNCE tüm parti denetlenir; tek bir
    # müşteri dışı ad ⇒ HİÇBİR satır yazılmaz (yarım parti yok). Karar: object_types.push_ad_alani_hatasi.
    from object_types import parti_ad_kapisi
    from sap_adt_lib import get_explicit_working_dir as _b119_kok
    if not parti_ad_kapisi([(r['name'], 'domain') for r in rows], root=_b119_kok()):
        return 2

    client = SAPADTClient()

    # Yazmadan ONCE: --responsible verilmezse baglanti kullanicisi; o da bossa DUR
    # (sessiz yer tutucu yok — Issue #339).
    responsible = sorumlu_coz(args.responsible, client)
    if responsible is None:
        print(SORUMLU_YOK_MESAJI)
        return 2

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
        print(f'[OK] CSRF: {csrf[:24]}...')

    ok_count = 0
    fail_count = 0
    yaratilanlar = []
    for row in rows:
        success = create_one(
            client=client, csrf=csrf,
            name=row['name'], description=row['description'],
            package=args.package, responsible=responsible,
            transport=args.transport,
            datatype=row['datatype'], length=row['length'], decimals=row['decimals'],
            fixed_values=row['fixed_values'],
            dry_run=args.dry_run,
        )
        if success:
            ok_count += 1
            yaratilanlar.append(row['name'])
        else:
            fail_count += 1

    print(f'\n=== Sonuç: {ok_count} başarılı, {fail_count} hatalı ===')
    # "exit 0 != kanit": obje YARATILDI ama AKTIF DEGIL. Sessiz [OK] kabul edilemez.
    if not args.dry_run:
        print(aktivasyon_notu('domain', yaratilanlar, args.cwd))
    return 0 if fail_count == 0 else 1


if __name__ == '__main__':
    raise SystemExit(main())
