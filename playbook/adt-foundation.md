---
applies_to: [s4_private]
layer: L3
scope: project-wide
type: playbook
applies-to: backend
last-updated: 2026-05-14
status: active
---

# ADT Foundation — Logon, Download, Push, Lock, SQL, Paket, Transport, Search, Where-Used, ATC, OData Metadata

## 1. BAĞLANTI KONTROLÜ (LOGON)

**Script:** `run_check_logon.py`

```powershell
python "<PROJECT_ROOT>\scripts\run_check_logon.py" --cwd "<PROJECT_ROOT>"
```

**Başarı göstergesi:** `Logon successful` veya `200 OK`

---

## 2. OBJE İNDİRME (download_object)

**Script:** `download_object.py`

### 2.1 ABAP Class (CLAS)

```powershell
python "<PROJECT_ROOT>\scripts\download_object.py" --cwd "<PROJECT_ROOT>" --name ZCL_ORNEK_CLASS --type class --output-dir "<PROJECT_ROOT>\ERP\ZPKG_ADI\classes"
```

**⚠ Klasör kuralı:** Package adıyla eşleşen klasör altına kaydet.
- Class → `ERP\{PACKAGE}\classes\`
- CDS → `ERP\{PACKAGE}\cds\`
- Function Group → `ERP\{PACKAGE}\functions\`

### 2.2 CDS View (DDLS) — ⛔ `download_object.py` BUNU YAPMAZ

> **OLCULDU (2026-09-03):** `download_object.py --type` secenek listesi **`ddls`/`cds` ICERMEZ**
> (`class clas interface intf program prog report include incl functiongroup fugr dataelement dtel
> domain doma table tabl structure tabletype ttyp`). Bu bolum daha once `--object-type DDLS` diye
> bir ornek veriyordu; o ornek **iki kez yanlisti** — hem bayrak adlari bugunku betikte yok
> (`--name`/`--type` var), hem de tip **hic desteklenmiyor**. Kopyalayan `invalid choice` alir.
> Var olmayan bir yetenegi vaat eden dokuman, eksik dokumandan beterdir: okuyan araci degil
> kendini suclar ve deneme turu yakar.

**CDS kaynagi icin dogru yol** — MCP araci:

```text
adt_get(object_name="ZSD001_C_SO_ITEM", object_type="ddls")
```

Kaydetmen gerekiyorsa donen kaynagi `ERP\{PACKAGE}\cds\` altina kendin yaz (klasor kurali 2.1).

### 2.3 Function Group (FUGR)

```powershell
python "<PROJECT_ROOT>\scripts\download_object.py" --cwd "<PROJECT_ROOT>" --name ZSD001_FM_GROUP --type fugr --output-dir "<PROJECT_ROOT>\ERP\ZSD001_CLC\functions"
```

---

## 3. KAYNAK YÜKLEME VE AKTİVASYON (push_object)

### 3.0a ABAP Include + Ana Program Tam Akışı — ZORUNLU KURAL (11 Mayıs 2026)

**YANLIŞ YÖNTEM:** `programs/programs` endpoint'ine `programType="I"` göndermek.
SAP bu parametreyi sessizce görmezden gelir, obje `executableProgram` tipinde yaratılır.
Aktivasyonda `"The REPORT/PROGRAM statement is missing, or the program type is INCLUDE"` hatası alırsın.

#### ⚠ ZORUNLU KURAL — TITLE (Başlık)

Yeni program yaratmadan önce kullanıcıdan **TITLE** bilgisini iste.
- Ana program `adtcore:description` alanına TITLE yaz (örn. `"Teslimat Plan Kalemleri Raporu"`)
- Her include'un `adtcore:description` alanına TITLE + include suffix'i yaz:
  - TOP include → `"Teslimat Plan Kalemleri Raporu - TOP"`
  - SEL include → `"Teslimat Plan Kalemleri Raporu - SEL"`
  - F01 include → `"Teslimat Plan Kalemleri Raporu - F01"`
  - ALV include → `"Teslimat Plan Kalemleri Raporu - ALV"`
- TITLE olmadan program yaratma — kullanıcıya sor.

**DOĞRU SIRALAMA:**
1. Kullanıcıdan TITLE al
2. Önce tüm include'ları `programs/includes` endpoint'i ile boş yarat (description = TITLE + suffix)
3. Sonra ana programı `programs/programs` endpoint'i ile boş yarat (description = TITLE)
4. Sonra include'lara boş source push et (`*INCLUDE_ADI` tek satır yorum yeterli)
5. Sonra ana programa boş source push et (`REPORT prog_adi.` tek satır yeterli)
6. Hepsini tek aktivasyon isteğinde birlikte aktive et (önce include'lar, sonra ana program)
7. Aktivasyon başarılı olduktan sonra gerçek source'ları push edip tekrar aktive et

---

#### ⚠ ZORUNLU KURAL — masterLanguage = TR (11 Mayıs 2026)

SAP, `adtcore:masterLanguage="TR"` body attribute'unu ve `sap-language` header'ını **görmezden gelir**.
Objenin TR dilde yaratılması için tek çalışan yöntem:

**Login isteğinde (`/sap/bc/adt/discovery`) `sap-client` ve `sap-language` parametrelerini birlikte URL query param olarak vermek:**

```python
s = requests.Session()
s.auth = (user, pw)
s.verify = False
# KRITIK: sap-client ve sap-language ayni istekte, query param olarak
r_login = s.get(url + '/sap/bc/adt/discovery',
    params={'sap-client': '100', 'sap-language': 'TR'},
    headers={'X-CSRF-Token': 'Fetch'})
csrf = r_login.headers.get('X-CSRF-Token', '')
```

**Ek kural — isim daha önce hiç yaratılmamış olmalı:**
SAP, daha önce EN olarak yaratılıp silinmiş bir isim için tekrar EN atar (metadata önbelleği).
Eğer obje daha önce EN olarak yaratılmışsa, **farklı bir isim kullan** (test ismiyle yarat, sil, asıl isimle yarat).
Örnek: `ZSD001_P_SCHED_ITEMS` → önce `ZSD001_P_SCHED_ITEMSs` ile TR doğrulandı, sonra asıl isim TR çıktı.

**Her CREATE isteği için yeni session açmak gerekebilir** — aynı session'da arka arkaya yaratılan objelerde SAP ilk yaratmayı TR, sonrakileri EN yapabilir. Her obje için ayrı session açmak en güvenli yöntemdir.

---

#### Adım 1 — Include Yarat (`PROG/I`)

```python
def create_include(name, desc):
    s = requests.Session()
    s.auth = (user, pw)
    s.verify = False
    r_login = s.get(url + '/sap/bc/adt/discovery',
        params={'sap-client': '100', 'sap-language': 'TR'},
        headers={'X-CSRF-Token': 'Fetch'})
    csrf = r_login.headers.get('X-CSRF-Token', '')
    body = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<include:abapInclude xmlns:include="http://www.sap.com/adt/programs/includes"'
        ' xmlns:adtcore="http://www.sap.com/adt/core"'
        ' adtcore:description="' + desc + '"'
        ' adtcore:name="' + name + '"'
        ' adtcore:responsible="<SAP_USER>">'
        '<adtcore:packageRef adtcore:name="' + PACKAGE + '"/>'
        '</include:abapInclude>'
    )
    r = s.post(url + '/sap/bc/adt/programs/includes',
        params={'corrNr': TRANSPORT},
        headers={'X-CSRF-Token': csrf,
                 'Content-Type': 'application/vnd.sap.adt.programs.include.v2+xml; charset=utf-8',
                 'Accept': 'application/vnd.sap.adt.programs.include.v2+xml'},
        data=body.encode('utf-8'), verify=False)
    return r.status_code  # 200/201 = basarili
```

#### Adım 2 — Ana Program Yarat (`PROG/P`)

```python
def create_program(name, desc):
    csrf = get_csrf()
    body = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<program:abapProgram xmlns:program="http://www.sap.com/adt/programs/programs"'
        ' xmlns:adtcore="http://www.sap.com/adt/core"'
        ' adtcore:description="' + desc + '"'
        ' adtcore:name="' + name + '"'
        ' adtcore:responsible="<SAP_USER>">'
        '<adtcore:packageRef adtcore:name="' + PACKAGE + '"/>'
        '</program:abapProgram>'
    )
    r = ac.session.post(
        ac.url + '/sap/bc/adt/programs/programs',
        params={'corrNr': TRANSPORT},
        headers={'X-CSRF-Token': csrf,
                 'Content-Type': 'application/vnd.sap.adt.programs.program.v2+xml; charset=utf-8',
                 'Accept': '*/*'},
        data=body.encode('utf-8'), verify=False)
    return r.status_code  # 200/201 = basarili
```

#### Adım 3 & 4 — Boş Source Push

Include için endpoint `programs/includes`, ana program için `programs/programs`:

```python
def push_source(name, source, is_include=False):
    csrf = get_csrf()
    ep = 'includes' if is_include else 'programs'
    src_get = ac.session.get(
        ac.url + f'/sap/bc/adt/programs/{ep}/{name.lower()}/source/main',
        headers={'Accept': 'text/plain'}, verify=False)
    etag = src_get.headers.get('ETag', '').strip('"')
    r = ac.session.put(
        ac.url + f'/sap/bc/adt/programs/{ep}/{name.lower()}/source/main',
        params={'corrNr': TRANSPORT},
        headers={'X-CSRF-Token': csrf, 'Content-Type': 'text/plain; charset=utf-8',
                 'If-Match': etag},
        data=source.encode('utf-8'), verify=False)
    return r.status_code  # 200 = basarili

# Include icin boş source: '*INCLUDE_ADI\n'
# Ana program icin boş source: 'REPORT prog_adi.\n'
push_source('ZSD001_I_TOP', '*ZSD001_I_TOP\n', is_include=True)
push_source('ZSD001_P_SCHED_ITEMS', 'REPORT zsd001_p_sched_items.\n', is_include=False)
```

#### Adım 5 — Tek Aktivasyon (önce include'lar, sonra ana program)

```python
def activate(obj_list):
    # obj_list: [(name, adt_type, endpoint), ...]
    # ornek: [('ZSD001_I_TOP','PROG/I','includes'), ('ZSD001_P_SCHED_ITEMS','PROG/P','programs')]
    csrf = get_csrf()
    refs = ''.join([
        f'<adtcore:objectReference adtcore:uri="/sap/bc/adt/programs/{ep}/{n.lower()}"'
        f' adtcore:type="{t}" adtcore:name="{n}"/>'
        for n, t, ep in obj_list
    ])
    act_body = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<adtcore:objectReferences xmlns:adtcore="http://www.sap.com/adt/core">'
        + refs +
        '</adtcore:objectReferences>'
    )
    r = ac.session.post(
        ac.url + '/sap/bc/adt/activation',
        params={'method': 'activate', 'preauditRequested': 'true'},
        headers={'X-CSRF-Token': csrf,
                 'Content-Type': 'application/vnd.sap.adt.activation.request+xml; charset=utf-8',
                 'Accept': 'application/vnd.sap.adt.activation.result+xml'},
        data=act_body.encode('utf-8'), verify=False)
    return r  # type="E" varsa hata
```

#### Adım 6 — Gerçek Source Push + Tekrar Aktivasyon

Boş aktivasyon başarılı olduktan sonra gerçek `.abap` dosyalarını aynı `push_source` fonksiyonu ile push et, ardından aynı `activate` fonksiyonu ile tekrar aktive et.

**Bilinen Hatalar:**
- `programs/programs` ile `programType="I"` → sessizce `executableProgram` olur → KULLANMA
- Include aktivasyonunda `"REPORT/PROGRAM statement missing"` → include yanlış tipte yaratılmış demektir, sil ve `programs/includes` ile yeniden yarat
- Ana program aktivasyonunda include'lar da listeye ekle, yoksa `"Include not found"` alırsın

#### 3.0a-2 — EXIT/CUSTOMER include aktivasyonu (STANDART programa bağlı, ör. SAPMV50A) — DERS 2026-06-22

**Senaryo (yukarıdakinden FARKLI):** Include DOĞRU tipte (`PROG/I`) yaratılmış ve standart bir
programa bağlı (ör. `ZSD000_I_50MOVE_FIELD_TO_LIPS`, kullanıcı MV50AFZ1 `USEREXIT_MOVE_FIELD_TO_LIPS`
içine INCLUDE etmiş). `adt_get` metadata → `include:contextRef ... name="SAPMV50A" type="PROG/P"`.

**Belirti:** `adt_activate(object_type="include"/"prog")` → `"REPORT/PROGRAM statement is missing,
or the program type is INCLUDE"`. Bu **sil-yeniden-yarat vakası DEĞİL** (include zaten doğru) →
gateway'in "include doğası, beklenen, zararsız" diye GEÇİŞTİRMESİ YANLIŞ (push ≠ aktif;
[[feedback_arac-basarisizligini-zararsiz-sayma]]). Include tek başına derlenemez.

**DOĞRU yol — bağlam programı üzerinden aktive et:**
- Source PUT kalıcıdır (`programs/includes/<name>/source/main`), ama "aktif sürüm" = bağlam
  programının (SAPMV50A) yeniden derlenmesi.
- Aktivasyon objectReference'ını **include yerine bağlam programına** ver:
  `POST /sap/bc/adt/activation?method=activate`, uri=`/sap/bc/adt/programs/programs/sapmv50a`,
  name=`SAPMV50A`, type=`PROG/P`. (MCP: `adt_activate(name="SAPMV50A", object_type="program")`.)
- ⚠️ **ADR 0005-A gri bölge:** Standart programın **source'una YAZMIYORUZ** (yalnız derletiyoruz),
  ama yine de standart-obje-aktivasyonu → **lider/kullanıcı onayı ile, bilinçli** yapılır; sessiz
  otomasyon YOK. Include source-PUT'u serbest (Z obje); aktivasyon adımı flag'lenir.
- Alternatif: tek-obje yolu (`also` olmadan, include URI) bağlam programını çözmez → kullanma.
- Acil durumda kullanıcı SE80/ADT GUI'den bağlam programını aktive edebilir (kanıtlı çözüm).

**KARŞI GÖZLEM — ENHO üzerinden bağlı include (2026-11-06, tek ölçüm):** Standart bir user-exit
include'una (MV45AFZZ) **doğrudan değil**, bir enhancement implementation içinden
(`INCLUDE <z_include> IF FOUND.`) bağlanan Z include, **kendi URI'siyle tek başına** aktive edildi:
`activationExecuted=true` + `generationExecuted=true`, E/A 0; standart program (SAPMV45A) aktivasyonu
GEREKMEDİ ve yapılmadı. Ardından ana program için salt-okur `checkruns` (version=active) temiz.
⇒ Yukarıdaki "bağlam programı üzerinden aktive et" kuralı **doğrudan INCLUDE edilen** exit include'u
için ölçülmüştür; ENHO yolunda önce include URI'sini dene, hata alırsan yukarıdaki yola geç.
⚠ **Ölçüm tuzağı:** inaktif sürümü olmayan ana program için `checkruns` `version=inactive` →
`"REPORT/PROGRAM statement is missing"` (1,0) döner — bu **artefakttır**, sözdizimi hatası değil;
kararı aktivasyonun kendi kontrolüne ve `version=active` checkrun'a bırak.
prior-art: bu bölüm (2026-06-22 dersi) — çelişki değil, bağlanma biçimine göre daraltma.

**`contextRef` NASIL KURULUR (yaratma XML'i ile DEĞİL) — 2026-07-31:** Include ↔ ana program
bağı, include'un **yaratma gövdesinde taşınmaz**; **ana programdaki `INCLUDE <ad>.` deyiminden**
doğar ve **aktivasyonda** kurulur. Kanıt: `create_object`'in `PROG/I` dalı yaratma XML'ine
`<include:contextRef>` **koymaz** (`scripts/sap_adt_lib.py`, `abapInclude` gövdesi = yalnız
`adtcore:*` öznitelikleri + `packageRef`), buna karşın canlı include'un metadata'sında
`contextRefCount="1"` görülür. **Pratik sonuç:** yeni include'a "bağlam ver" diye yaratma
XML'ine alan eklemeye çalışma — bağı kuran şey **ana programa `INCLUDE` satırını yazıp
programı aktive etmektir**; `contextRef` bunun **sonucudur, girdisi değil**.

---

### 3.0 ABAP Program (PROG/P) Yaratma ve Push — CALISTIRILMIS YONTEM

`create_object.py` ve `push_object.py` bu sistemde PROG/P icin 403/404 veriyor. Calistirilmis yontem:

**Adim 1 — Program Yarat (POST):**
```python
import sys, urllib3, xml.etree.ElementTree as ET
urllib3.disable_warnings()
sys.path.insert(0, r'<PROJECT_ROOT>\scripts')
from sap_adt_lib import set_explicit_working_dir
set_explicit_working_dir(r'<PROJECT_ROOT>')
from sap_client import SAPClient

client = SAPClient()
ac = client.adt_client
safe = lambda t: t.encode('ascii', 'replace').decode('ascii') if isinstance(t, str) else str(t)

PROG_NAME = 'ZPROG_ADIN'
PACKAGE   = 'ZPKG_ADIN'
TRANSPORT = '<TRANSPORT>'
DESC      = 'Aciklama'

csrf_resp = ac.session.get(
    ac.url + '/sap/bc/adt/discovery',
    headers={'X-CSRF-Token': 'Fetch'},
    verify=False
)
csrf = csrf_resp.headers.get('X-CSRF-Token', '')

create_body = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<program:abapProgram xmlns:program="http://www.sap.com/adt/programs/programs"'
    ' xmlns:adtcore="http://www.sap.com/adt/core"'
    ' adtcore:description="' + DESC + '"'
    ' adtcore:name="' + PROG_NAME + '"'
    ' adtcore:responsible="<SAP_USER>">'
    '<adtcore:packageRef adtcore:name="' + PACKAGE + '"/>'
    '</program:abapProgram>'
)

create_resp = ac.session.post(
    ac.url + '/sap/bc/adt/programs/programs',
    params={'corrNr': TRANSPORT},
    headers={
        'X-CSRF-Token': csrf,
        'Content-Type': 'application/vnd.sap.adt.programs.program.v2+xml; charset=utf-8',
        'Accept': 'application/vnd.sap.adt.programs.program.v2+xml'
    },
    data=create_body.encode('utf-8'),
    verify=False
)
print('Create status:', create_resp.status_code)  # 200 veya 201 = basarili
```

> **UYARI:** Program create edilince SAP otomatik enqueue lock koyar ve lock handle'i disariya vermez.
> Bu kilit birakilmadan push yapilamaz. create_resp sonrasi HEMEN asagidaki push adimina gecme —
> once Adim 2 (kilidi BIRAK; SILME ajanin isi degildir — ADR 0005-C).

**Adim 2 — Create-sonrasi kilidi birak (ajan SILMEZ):**
- Kilit bu kullanıcının **kendi** create oturumundan kalır → kendi oturumunda **unlock ile bırak** (yalnız create-sonrası, AYNI oturumda tutulan kilit için kütüphanedeki lock→unlock döngüsü `clear_enqueue_lock(<obje_url>, transport=...)`; `False` = bırakılamadı → DUR. Önceki oturumdan kalmış bayat kilidi programatik temizlemek ADR 0005-C sınırındadır — `lessons-learned.md` PATTERN #13; create-sonrası kilitte bu döngü ÖLÇÜLMEDİ) ya da oturum kapanınca düşmesini bekle.
- Kilit **başkasınınsa** ya da bırakılamıyorsa: **DUR → kullanıcıya bildir.** SM12'de kilidi SİLME kararı ve eylemi kullanıcınındır; ajan silmeyi önermez, yapmaz (ADR 0005-C · komşu: `adt-classes.md` §24.7 `409` satırı).

**Adim 3 — Source Push + Aktivasyon:**
```python
# (ayni session'da devam)

with open(r'C:\yol\ZPROG_ADIN.abap', 'r', encoding='utf-8') as f:
    source = f.read()

# Source ETag'ini al (program obje ETag'inden FARKLI)
src_get = ac.session.get(
    ac.url + '/sap/bc/adt/programs/programs/' + PROG_NAME.lower() + '/source/main',
    headers={'Accept': 'text/plain'},
    verify=False
)
etag = src_get.headers.get('ETag', '').strip('"')

# PUT with ETag + corrNr as query param
put_resp = ac.session.put(
    ac.url + '/sap/bc/adt/programs/programs/' + PROG_NAME.lower() + '/source/main',
    params={'corrNr': TRANSPORT},
    headers={
        'X-CSRF-Token': csrf,
        'Content-Type': 'text/plain; charset=utf-8',
        'If-Match': etag,
    },
    data=source.encode('utf-8'),
    verify=False
)
print('Push status:', put_resp.status_code)  # 200 = basarili

# Aktivasyon
act_body = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<adtcore:objectReferences xmlns:adtcore="http://www.sap.com/adt/core">'
    '<adtcore:objectReference'
    ' adtcore:uri="/sap/bc/adt/programs/programs/' + PROG_NAME.lower() + '"'
    ' adtcore:type="PROG/P"'
    ' adtcore:name="' + PROG_NAME + '"/>'
    '</adtcore:objectReferences>'
)
act_resp = ac.session.post(
    ac.url + '/sap/bc/adt/activation',
    params={'method': 'activate', 'preauditRequested': 'true'},
    headers={
        'X-CSRF-Token': csrf,
        'Content-Type': 'application/vnd.sap.adt.activation.request+xml; charset=utf-8',
        'Accept': 'application/vnd.sap.adt.activation.result+xml'
    },
    data=act_body.encode('utf-8'),
    verify=False
)
print('Activate status:', act_resp.status_code)
if 'type="E"' in act_resp.text:
    print('ERRORS:', safe(act_resp.text[:3000]))
else:
    print('[OK] Activated')
```

**Bilinen Hatalar:**
- `412 PreconditionFailed`: Yanlis ETag — program obje ETag'i degil, `source/main` ETag'ini kullan
- `423 InvalidLockHandle`: create-sonrasi kilit birakilmamis — Adim 2'ye don (kendi oturumunda birak; birakilamiyorsa DUR → kullaniciya bildir, SM12 silme karari kullanicinindir)
- `400 Parameter corrNr not found`: `corrNr`'i header degil query param olarak gonder
- `TEXT-xxx cannot be modified`: Kod icinde `TEXT-xxx = '...'` yazma — selection screen title/comment icin `tit1`, `com01` gibi serbest degisken kullan (`INITIALIZATION` blogunda atanabilir)

---

**Script:** `push_object.py`

### 3.1 Class Method Push (Genel Akış)

```powershell
python "<PROJECT_ROOT>\scripts\push_object.py" --cwd "<PROJECT_ROOT>" --name ZCL_ORNEK_CLASS --type class --source-file "<PROJECT_ROOT>\ERP\ZPKG\classes\ZCL_ORNEK_CLASS.abap" --transport <TRANSPORT>
```

### 3.2 Function Module Push (FUNC/FF)

> 📌 **FM işine başlamadan [`adt-fugr-functions.md`](adt-fugr-functions.md)'i de oku** (FM-özgü create+imza+RFC+başarısız-yollar). Kanonik helper: `sap_adt_lib.set_function_module_source()` (aşağıdaki sıkı lock→PUT→activate→unlock pattern'ini sarar). **İmza satır-içi ABAP cümleleriyle yazılır (`*"` comment-block DEĞİL — reddedilir). `set_object_source()` FM'de 423 verir, kullanma.**

`push_object.py` FUNC tipini desteklemiyor. `SAPADTClient` ile doğrudan ADT endpoint kullanılır:

```python
import sys, xml.etree.ElementTree as ET
sys.path.insert(0, r'<PROJECT_ROOT>\scripts')
from sap_adt_lib import set_explicit_working_dir, SAPADTClient
set_explicit_working_dir(r'<PROJECT_ROOT>')
client = SAPADTClient()
safe = lambda t: t.encode('ascii', 'replace').decode('ascii')
FM_NAME = 'zsd001_fm_baglanti_bakiye'   # küçük harf
TRANSPORT = '<TRANSPORT>'
with open(r'<PROJECT_ROOT>\ERP\ZSD001\functions\ZSD001_FM_BAGLANTI_BAKIYE.abap', 'r', encoding='utf-8') as f:
    source = f.read()
csrf = client.session.get(client.url + '/sap/bc/adt/discovery',
    headers={'X-CSRF-Token': 'Fetch'}, verify=False).headers.get('X-CSRF-Token', '')
lock_url = client.url + f'/sap/bc/adt/functions/groups/{FM_NAME}/fmodules/{FM_NAME}'
lock_resp = client.session.post(lock_url,
    params={'_action': 'LOCK', 'accessMode': 'MODIFY'},
    headers={'X-CSRF-Token': csrf, 'Content-Type': 'application/vnd.sap.as+xml',
             'Accept': 'application/vnd.sap.adt.lock.v1+xml', 'X-sap-adt-corrNr': TRANSPORT},
    data='', verify=False)
handle = next((e.text for e in ET.fromstring(lock_resp.text).iter() if e.tag.endswith('LOCK_HANDLE')), None)
push_resp = client.session.put(
    client.url + f'/sap/bc/adt/functions/groups/{FM_NAME}/fmodules/{FM_NAME}/source/main',
    params={'lockHandle': handle, 'corrNr': TRANSPORT},
    headers={'X-CSRF-Token': csrf, 'Content-Type': 'text/plain; charset=utf-8'},
    data=source.encode('utf-8'), verify=False)
client.session.post(lock_url, params={'_action': 'UNLOCK', 'lockHandle': handle},
    headers={'X-CSRF-Token': csrf}, verify=False)
act_body = f'''<?xml version="1.0" encoding="utf-8"?>
<adtcore:objectReferences xmlns:adtcore="http://www.sap.com/adt/core">
  <adtcore:objectReference adtcore:uri="/sap/bc/adt/functions/groups/{FM_NAME}/fmodules/{FM_NAME}"
                            adtcore:type="FUNC/FF" adtcore:name="{FM_NAME.upper()}"/>
</adtcore:objectReferences>'''
act_resp = client.session.post(client.url + '/sap/bc/adt/activation',
    params={'method': 'activate', 'preauditRequested': 'true'},
    headers={'X-CSRF-Token': csrf,
             'Content-Type': 'application/vnd.sap.adt.activation.request+xml; charset=utf-8',
             'Accept': 'application/vnd.sap.adt.activation.result+xml'},
    data=act_body.encode('utf-8'), verify=False)
print('Activate:', act_resp.status_code)
if 'type="E"' in act_resp.text:
    print(safe(act_resp.text[:3000]))
else:
    print('[OK] Activated successfully')
```

**Kritik notlar:**
- `FM_NAME` küçük harf olmalı (endpoint URL'de)
- Lock endpoint: `.../fmodules/{FM_NAME}` (source/main değil)
- Lock header: `X-sap-adt-corrNr` (query param değil)
- Aktivasyon type: `FUNC/FF`

### 3.3 CDS View Yeni Oluşturma + Push (ÇALIŞAN YÖNTEM — 21 Nisan 2026)

**Durum:**
- `create_cds_view.py` script'i → CSRF token expired hatası veriyor (çalışmıyor)
- `push_object.py` DDLS için çalışıyor — AMA sadece obje SAP'ta zaten varsa
- Yeni obje için önce ADT REST ile create, sonra `push_object` ile push yapılmalı

**Kritik Notlar:**
- Endpoint: `POST /sap/bc/adt/ddic/ddl/sources` (`/ddlsources` değil — 404 verir)
- Content-Type: `application/vnd.sap.adt.ddlSource+xml` (v2 değil)
- CDS source XML'de `saxutils.escape()` ile escape edilmeli
- Create HTTP 201 → başarılı; 409/AlreadyExists → zaten var, push'a devam et
- Create sonrası `push_object(..., object_type='DDLS')` çalışıyor ve aktive ediyor

**Tam Çalışan Script Şablonu:**

```python
import sys
import xml.sax.saxutils as saxutils
sys.path.insert(0, r'<PROJECT_ROOT>\scripts')
from sap_adt_lib import set_explicit_working_dir
set_explicit_working_dir(r'<PROJECT_ROOT>')
from sap_client import SAPClient

client  = SAPClient()
ac      = client.adt_client
PACKAGE   = 'ZSD001_CLC'
TRANSPORT = '<TRANSPORT>'

def get_csrf():
    r = ac.session.get(ac.url + '/sap/bc/adt/discovery', headers={'X-CSRF-Token': 'Fetch'}, verify=False)
    return r.headers.get('X-CSRF-Token', '')

def create_cds(name, desc, source):
    csrf = get_csrf()
    cds_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<ddl:ddlSource xmlns:ddl="http://www.sap.com/adt/ddic/ddlsources"'
        ' xmlns:adtcore="http://www.sap.com/adt/core"'
        ' adtcore:name="' + name + '"'
        ' adtcore:description="' + desc + '"'
        ' adtcore:masterLanguage="TR">'
        '<adtcore:packageRef adtcore:uri="/sap/bc/adt/packages/' + PACKAGE.lower() + '"'
        ' adtcore:type="DEVC/K" adtcore:name="' + PACKAGE + '"/>'
        '<ddl:sourceMainArtifact>'
        '<ddl:artifactType>ddlSource</ddl:artifactType>'
        '<ddl:source>' + saxutils.escape(source) + '</ddl:source>'
        '</ddl:sourceMainArtifact>'
        '</ddl:ddlSource>'
    )
    resp = ac.session.post(
        ac.url + '/sap/bc/adt/ddic/ddl/sources',
        params={'corrNr': TRANSPORT},
        headers={
            'X-CSRF-Token': csrf,
            'Content-Type': 'application/vnd.sap.adt.ddlSource+xml; charset=utf-8',
            'Accept': '*/*',
        },
        data=cds_xml.encode('utf-8'),
        verify=False
    )
    return resp.status_code, resp.text[:300]

name = 'ZSD001_I_ORNEK_VH'
src  = r'<PROJECT_ROOT>\ERP\ZSD001_CLC\cds\ZSD001_I_ORNEK_VH.cds'

with open(src, 'r', encoding='utf-8') as f:
    source = f.read()

status, body = create_cds(name, 'Ornek VH CDS', source)
if status in (200, 201):
    print('[OK] Created')
elif 'AlreadyExists' in body or status == 409:
    print('[INFO] Already exists, pushing source...')
else:
    print('[FAIL] ' + str(status) + ': ' + body)
    exit(1)

result = client.push_object(object_name=name, object_type='DDLS', source_file=src, transport=TRANSPORT)
print(result)
```

Script'i `<PROJECT_ROOT>\TempScripts\_push_cds.py` olarak kaydet, çalıştır, sonra sil.

**Sadece Güncelleme (var olan CDS'e):**
Obje zaten SAP'ta varsa create adımı gerekmez, direkt `push_object` yeterli:
```python
result = client.push_object(object_name='ZSD001_C_SO_ITEM', object_type='DDLS',
    source_file=r'...cds\ZSD001_C_SO_ITEM.cds', transport='<TRANSPORT>')
print(result)
```

### 3.3 Aktivasyon

Push başarılı olduktan sonra aktivasyon:

```powershell
python "<PROJECT_ROOT>\scripts\activate_object.py" --cwd "<PROJECT_ROOT>" --name ZCL_ORNEK_CLASS --type class
```

**⚠ Aktivasyon Önemli Notlar:**
- `syntax_check.py` **tek-otorite değil**: bazen yanlış hata raporlar (özellikle CDS/class interaksiyonlarında), gerçek aktivasyon başarılı olabilir → aktivasyon ile **çapraz-doğrula**. AMA `parser_error`/"Statement does not exist"i körü körüne false-positive sayma — gerçek RAP syntax hatası olabilir (hafıza: `feedback_abaplint-parser-error-gercek-olabilir`); çalışan referansla kıyas + `adt_syntax_check` pre-audit.
- Aktivasyon sonrası SAP GUI'de kontrol et veya OData metadata'yı refresh et.
- Class için önce LOCAL TYPES, sonra PUBLIC, PROTECTED, PRIVATE section sırasıyla push edilmeli.

---

## 4. LOCK / UNLOCK

### 4.1 Lock Alma

Push işlemi öncesinde lock otomatik alınır (`push_object.py` içinde).

### 4.2 409 Conflict — KESİN KURAL

**409 geldiğinde ASLA retry yapma.**
Her retry SAP'de yeni bir boş K-type transport yaratır.

**409 sonrası yapılacaklar:**
1. Kullanıcıya bildir
2. Kullanıcıdan SM12'de kilit durumunu KONTROL etmesini iste — kilidi silme kararı ve eylemi kullanıcınındır; ajan silmeyi önermez (ADR 0005-C). Kilit ajanın kendi oturumunun kalıntısıysa önce kendi oturumunda bırakılır (bkz. Program create Adım 2)
3. Kullanıcı SE10'dan objeyi doğru transport'a assign etsin
4. Sonra tek bir retry yap

---

## 5. SQL SORGUSU (run_data_preview / run_sql_query)

**Script:** `run_sql_query.py` veya `run_data_preview.py`

```powershell
python "<PROJECT_ROOT>\scripts\run_sql_query.py" --cwd "<PROJECT_ROOT>" --query "SELECT * FROM ZSD001_C_SO_ITEM WHERE VKORG = '1500' UP TO 10 ROWS"
```

**Alternatif — CDS data preview:**
```powershell
python "<PROJECT_ROOT>\scripts\run_data_preview.py" --cwd "<PROJECT_ROOT>" --entity-name ZSD001_C_SO_ITEM --max-rows 10
```

**⚠ Bilinen sorunlar:**
- ⛔ **`--max-rows` varsayılanı 100 ve kırpma SESSİZDİR** — uyarı yok, çıktı geçerli görünür.
  Kırpılmış çekim *"kayıt yok"* bulgusundan ayırt edilemez. **Ölçülmüş vaka (2026-09-07):**
  limitsiz bir muhatap-tablosu çekimi 551 satırın ilk 100'ünü getirdi ⇒ *"119 belgenin 80'inde
  başlık muhatabı yok"* + *"10 satır mükerrer riski"* diye **yanlış bulgu** üretildi; limit
  büyütülünce 17/17 belgede muhatap VAR, gerçek risk 3 satır çıktı. ⇒ **`--max-rows`'u DAİMA
  açıkça ver**; dönen satır sayısı limite **eşitse kırpılmış varsay** (önce `SELECT COUNT(*)` ile
  beklenen büyüklüğü ölç).
- Bazı CDS view'lar data preview'da hata verir (authorization / SADL kısıtı) — SQL sorgusu dene
- JOIN içeren sorgularda alias kullan

### 5.1 LCHR / uzun-metin alanları (`EDID4.SDATA` vakası) — **`400` = yanlış BİÇİM, "okunamaz" DEĞİL**

⭐ **Kural:** `LCHR` tipindeki bir alan ADT SQL yüzeyinden **tek başına okunamaz**; **kendisinden
önce gelen `INT2` uzunluk alanıyla BİRLİKTE** ve **açık alan listesiyle** seçilmelidir.
(`EDID4`'te bu uzunluk alanı `DTINT2`'dir.)

```sql
-- ✅ ÇALIŞIR
SELECT segnum, segnam, dtint2, sdata FROM edid4 WHERE docnum = '<IDOC>'
```

**Ölçülen sınırlar (canlı DEV, 2026-08-19; 2026-08-28'de 53 IDoc üzerinde yeniden doğrulandı):**

| Deneme | Sonuç |
|---|---|
| `SELECT *` | ⛔ **400** |
| `SELECT ... sdata ...` (`DTINT2` olmadan) | ⛔ **400** |
| `SUBSTRING( sdata, 1, 20 )` | ⛔ **400** — LCHR SQL **ifadesinde** kullanılamaz |
| `SELECT segnum, segnam, dtint2, sdata` (açık liste) | ✅ **çalışır** |

- ⛔ **Z sınıfı / `adt_classrun` / `IDOC_READ_COMPLETELY` GEREKMEZ.** Bu kayıt bir kez
  *"ADT bu tipi veremiyor"* diye yanlış teşhis edildi ve üzerine gereksiz bir Z sınıfı yaratıldı.
- ⚠ `adt_table_read` bu alanda düşer — **`SELECT *` yaptığı için** (LCHR'ı `DTINT2` eşliğinde
  vermiyor). Araç sınırı; SQL sorgusunu elle yaz.
- 📌 **IDoc segment AĞACI için `SDATA`'ya HİÇ gerek yok:** `segnum` / `segnam` / `psgnum` yeter.
  `SDATA` yalnız alan **değerleri** gerekince okunur.
- 🔪 **`SDATA`'yı alanlara kesmek için offset kaynağı = `EDSAPPL`** (segment alan tanımları:
  `{pos, name, rollname, leng}`). ⚠ **`EDSAPPL`'i sorgularken kolon adlarını TAHMİN ETME** —
  `extlen` / `offset` diye kolon **YOKTUR**, uydurursan **400** alırsın. Projeler bu tabloyu bir kez
  çekip yerel bir JSON'a türetiyor olabilir; varsa **önce ona bak** (canlıdan üretilmiştir).
- 🧭 **Genel ders:** ADT `400`'lerinde sebep **gövdededir**. Ham gövdeyi okumadan
  *"araç bu tipi vermiyor"* sonucuna varma — dört ardışık 400'ün dördü de "yanlış biçim" demişti.

---

## 6. PAKET İÇERİĞİ LISTELEME

```powershell
python "<PROJECT_ROOT>\scripts\list_package_contents.py" --cwd "<PROJECT_ROOT>" --package ZSD001_CLC
```

---

## 7. TRANSPORT İŞLEMLERİ

**Aktif Transport:** `<TRANSPORT>`

### 7.1 Transport Listesi

```powershell
python "<PROJECT_ROOT>\scripts\list_transports.py" --cwd "<PROJECT_ROOT>"
```

### 7.2 Yeni Transport Yaratma

Yeni transport yaratma gerektiğinde kullanıcıdan numara iste — otomatik yaratma.

---

## 8. OBJE ARAMA

```powershell
python "<PROJECT_ROOT>\scripts\search_objects.py" --cwd "<PROJECT_ROOT>" --query "ZSD001*" --type CLAS
```

---

## 9. WHERE-USED

```powershell
python "<PROJECT_ROOT>\scripts\where_used.py" --cwd "<PROJECT_ROOT>" --object-type CLAS --object-name ZCL_ZSD_ORDER_DPC_EXT
```

### 9.1 Blast-radius / "çağıranı var mı" — **kanonik enstrüman: `CROSS` tablosu**

⚠ **FM (fonksiyon modülü) çağıranı ararken `adt_where_used` ve `adt_grep_source`'un İKİSİ de kördür**
(2026-08-18 kontrol-gruplu ölçüm). Bu iki aracın **boş sonucu yokluk kanıtı DEĞİLDİR**:

| Enstrüman | Ölçülen körlük |
|---|---|
| `adt_where_used(type='func')` | Çağıranı **bilinen** bir Z FM için de `OBJECT_NOT_FOUND` döndü ⇒ `0`/hata ayırt edilemiyor. ⭐ **2026-09-13 (Q261): KANAL AÇILDI** — araç fonksiyon grubunu arama indeksinden çözer; üç sonuç ayrıktır: yok → `OBJECT_NOT_FOUND` + `probe` · var ama çağıransız → `ok:true, count:0, existence_verified:true` · arama/usageReferences hatası → `ok:false` (var olmayan FM ucunda usageReferences 500 döner, 0'a çevrilmez). ⚠ `count` DEVC paket satırlarını da sayar (ölçüldü: "4" = 1 çağıran + 3 paket) — `references[].type`'a bak. *(Tarihçe: 2026-09-04'e kadar `OBJECT_NOT_FOUND`/`ValueError` dönüyordu.)* |
| `adt_grep_source(package=…)` | FUGR'ın yalnız iskelet ana include'unu çeker; **FM gövdesini okumaz**. Yine de `truncated:false` + `scope_verified:true` basar — *"taradım, temiz"* diyor, **taramamış** |

> ⭐ **2026-08-28 güncellemesi (C-04) — körlük KALKMADI, ama artık GÖRÜNÜR.** `adt_grep_source`
> kapsamdan düşen her objeyi `skipped_objects[{object, type, reason}]` ile, okunup içeriği
> eksik kalanları (FUGR iskeleti) `partial_objects: fugr_skeleton_only` ile bildirir ve
> `coverage_complete: false` basar. **Okuma kuralı:** `match_count: 0` ancak
> `coverage_complete: true` iken "geçmiyor" anlamına gelir; aksi hâlde **DOĞRULANAMADI**'dır
> ve `skipped_objects` tek tek doğrulanmalıdır. FM gövdesi hâlâ taranmıyor — çözüm yine
> include indirmektir (`adt-fugr-functions.md §4.1`).
| repo `git grep` | Geçerli, ama **canlı sistemi temsil etmez** (repo'da olmayan/ECC-only kod) |

⭐ **İLK BAŞVURULACAK YER — statik çapraz-referans tablosu `CROSS`** (sistem geneli; FM/PROG/CLASS):

```sql
SELECT * FROM cross WHERE type = 'F' AND name = '<FM_ADI>'
```

- `type='F'` = fonksiyon modülü. **Sınıf metotlarındaki çağrıları da yakalar** (grep'in FUGR körlüğünü kapatır).
- **Pozitif kontrol ZORUNLU:** sıfır sonucu rapora yazmadan önce, **çağıranı bilinen** bir objeyle
  aynı sorguyu koş (ölçülen kalibrasyon: bilinen bir Z FM → **3 satır**, üçü de doğru; ikinci kontrol
  grubu → 1'er satır). Tablonun dolu olduğunu da doğrula: `type='F' AND name LIKE 'Z%'` → 130 kayıt ölçüldü.
- ⛔ **Kalıntı sınır (dürüst):** `CROSS` yalnız **statik** `CALL FUNCTION '<literal>'` kaydeder.
  **Dinamik çağrı** (`CALL FUNCTION lv_name`) görünmez ve salt-okunur araçlarla **dışlanamaz** →
  bu senaryo için sonuç **DOĞRULANAMADI**'dır, "yok" değil.
- 🧭 **Kural:** *"çağıranı yok"* negatif iddiası **tek enstrümana** dayandırılamaz; en az bir
  **pozitif kontrol** (çağıranı bilinen obje) ile kalibre edilmeden yazılmaz.

---

## 10. ATC KONTROLÜ

```powershell
python "<PROJECT_ROOT>\scripts\run_atc_check.py" --cwd "<PROJECT_ROOT>" --object-type CLAS --object-name ZCL_ZSD_ORDER_DPC_EXT
```

---

## 11. OData METADATA OKUMA

OData servis metadata'sını okumak için doğrudan HTTP GET (ADT script yok, proxy üzerinden):

```
GET /sap/opu/odata/SAP/ZSD_ORDER_SRV/$metadata
Host: <SYSTEM_ID>.SAP.EXAMPLE.COM.TR:44300
```

Lokal geliştirmede `http://localhost:8080/sap/opu/odata/SAP/ZSD_ORDER_SRV/$metadata` (ui5-middleware-simpleproxy aktifken)

### 11.1 Python ile Metadata Doğrulama (ÇALIŞAN YÖNTEM — 21 Nisan 2026)

SEGW'de yeni ComplexType / Function Import ekledikten sonra metadata'da var mı kontrol etmek için:

```python
import ssl, urllib.request, base64

SAP_URL    = 'https://<SYSTEM_ID>.SAP.EXAMPLE.COM.TR:44300'
SAP_USER   = '<SAP_USER>'
SAP_PASS   = 'Oy87918791.!.!.!'
SAP_CLIENT = '100'
SERVIS     = 'ZSD_ORDER_SRV'   # kontrol edilecek servis adı

url = SAP_URL + '/sap/opu/odata/SAP/' + SERVIS + '/$metadata'

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

req = urllib.request.Request(url)
creds = base64.b64encode((SAP_USER + ':' + SAP_PASS).encode()).decode()
req.add_header('Authorization', 'Basic ' + creds)
req.add_header('sap-client', SAP_CLIENT)

with urllib.request.urlopen(req, context=ctx) as resp:
    content = resp.read().decode('utf-8')

# Aranacak string'leri buraya ekle
for token in ['CreateDeliveryAddress', 'CreateDeliveryAddressResult', 'AddressText']:
    if token in content:
        print('[OK] ' + token + ' found in metadata')
    else:
        print('[FAIL] ' + token + ' NOT found in metadata')
```

**Kritik notlar:**
- `SAPClient` nesnesinin `base_url`, `config`, `user`, `password` gibi attribute'ları YOK — direkt `.conn_adt` değerlerini kullan
- `ssl_verify=false` için `ctx.check_hostname = False` + `ctx.verify_mode = ssl.CERT_NONE` gerekli
- Script'i `<PROJECT_ROOT>\TempScripts\` altına yaz, işten sonra sil
- SEGW'de Generate + Activate yapılmadan metadata güncellenmez

---

**⚠️ `populate_*.py` çağrılarında `--cwd` argümanı VERME.** Bash'ten path geçerken backslash escape bozulur (`C:\IX\<PROJECT_NAME>` → script'te `C:IX<PROJECT_NAME>` olur, yanlış path). CWD zaten doğru olduğu için argüman gereksiz.
- Bağlantı testi: `GET /sap/bc/adt/discovery` + `auth=(user, pw)`, `headers={'sap-client':'100','X-CSRF-Token':'Fetch'}`, `verify=False`

## `deploy_common_package.py` — ortak paketi (ZSD000_CLC) toplu deploy

> **Ne zaman:** ortak paketin içeriğini (value-help CDS'leri · ekran-üreteç FUGR/FM ·
> ALV template program'ları) bağımlılık sırasıyla SAP'ye taşırken. Tek tek push yerine
> bu script sırayı garanti eder.

```bash
python core/scripts/deploy_common_package.py --dry-run           # once PLANI gor (SAP'ye dokunmaz)
python core/scripts/deploy_common_package.py --transport <TR>
```
- ⛔ **PAKET YARATMAZ** (ADR 0005-C): paket SAP'de yoksa operatöre yarattır, script onu yapmaz.
- Ekran üreteci FM'i (`ZSD000_FM_SCREEN_GEN`) sistemde yoksa ve projede kaynağı da yoksa:
  `--kaynak cekirdek` → [`templates/screen-gen/README.md`](templates/screen-gen/README.md).
- RFC-enable etmez: FM'i SE37'den "Remote-Enabled" işaretlemek elle bir adımdır (adt-fugr §3).
- **Doğrulama:** deploy sonrası her obje için `adt_get` readback — "activated" mesajı kanıt değildir.
- 2026-08-01 bug-avı notu: çağrılmayan/belgesiz script'ti; ölü-kod taramasında incelendi ve
  **paket yaratmadığı için SİLİNMEDİ**, belgelendi (T9).
