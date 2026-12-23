---
applies_to: [s4_private]
layer: L3
scope: project-wide
type: playbook
applies-to: backend
last-updated: 2026-09-24
status: active
---

# ABAP Class — Create, OSQLC ve Push+Activate Tam Akış

## 19. ABAP Class Yaratma ve SAP'a Push

### 24.1 Genel Bakış

`push_object.py` (SAPClient) **var olan** class objesini push ediyor.
Yeni class için önce SAP'ta obje yaratılmalı.

---

### 24.2 Adım 1 — Class Objesini SAP'ta Yarat (POST)

```python
import sys, urllib3
urllib3.disable_warnings()
sys.path.insert(0, r'<PROJECT_ROOT>\scripts')
from sap_adt_lib import set_explicit_working_dir
set_explicit_working_dir(r'<PROJECT_ROOT>')
from sap_client import SAPClient

client = SAPClient()
ac = client.adt_client

CLASS_NAME = 'ZCL_ORNEK_CLASS'
PACKAGE    = 'ZORNEK_CLC'
TRANSPORT  = '<TRANSPORT>'
DESC       = 'Aciklama'

csrf = ac.session.get(
    ac.url + '/sap/bc/adt/discovery',
    headers={'X-CSRF-Token': 'Fetch'}, verify=False
).headers.get('X-CSRF-Token', '')

xml = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<class:abapClass xmlns:class="http://www.sap.com/adt/oo/classes"'
    ' xmlns:adtcore="http://www.sap.com/adt/core"'
    ' adtcore:description="' + DESC + '"'
    ' adtcore:name="' + CLASS_NAME + '"'
    ' class:final="true"'
    ' class:visibility="public">'
    '<adtcore:packageRef adtcore:name="' + PACKAGE + '"/>'
    '</class:abapClass>'
)

resp = ac.session.post(
    ac.url + '/sap/bc/adt/oo/classes',
    params={'corrNr': TRANSPORT},
    headers={
        'X-CSRF-Token': csrf,
        'Content-Type': 'application/vnd.sap.adt.oo.class.v4+xml; charset=utf-8',
        'Accept': 'application/vnd.sap.adt.oo.class.v4+xml',
    },
    data=xml.encode('utf-8'),
    verify=False
)
print('Create:', resp.status_code)
# 200 veya 201 = basarili, 409 = zaten var (her ikisi de OK)
```

> **Önemli:** Create sonrası SAP otomatik lock koyar ama lock handle döndürmez. Push'a geçmeden önce
> kilit BIRAKILIR (§24.3) — SİLMEK ajanın işi değildir (ADR 0005-C).

---

### 24.3 Adım 2 — Create-sonrası kilidi bırak (ajan SİLMEZ)

- Kilit bu kullanıcının **kendi** create oturumundan kalır → kendi oturumunda **unlock ile bırak** (yalnız create-sonrası, AYNI oturumda tutulan kilit için kütüphanedeki lock→unlock döngüsü `clear_enqueue_lock(<obje_url>, transport=...)`; `False` = bırakılamadı → DUR. Önceki oturumdan kalmış bayat kilidi programatik temizlemek ADR 0005-C sınırındadır — `lessons-learned.md` PATTERN #13; create-sonrası kilitte bu döngü ÖLÇÜLMEDİ) ya da oturum kapanınca düşmesini bekle.
- Kilit **başkasınınsa** ya da bırakılamıyorsa: **DUR → kullanıcıya bildir.** SM12'de kilidi SİLME kararı ve eylemi kullanıcınındır; ajan silmeyi önermez, yapmaz (ADR 0005-C · komşu: `adt-classes.md` §24.7 `409` satırı).

---

### 24.4 Adım 3 — Source Push

```python
result = client.push_object(
    object_name='ZCL_ORNEK_CLASS',
    object_type='class',
    source_file=r'<PROJECT_ROOT>\ERP\ZORNEK_CLC\classes\ZCL_ORNEK_CLASS.abap',
    transport='<TRANSPORT>'
)
print(result)
# result['source_uploaded'] == True ise basarili
```

---

### 24.5 Adım 4 — Aktivasyon

```python
client.activate_object('ZCL_ORNEK_CLASS', 'class')
```

veya script ile:
```powershell
python "<PROJECT_ROOT>\scripts\activate_object.py" --cwd "<PROJECT_ROOT>" --name ZCL_ORNEK_CLASS --type class
```

> ⚠ **AKTİVASYON KANITI = `adt_inactive_objects`, metadata DEĞİL.** `adtcore:version="active"`
> **boş kabuk için de "active" der** → tek başına aktivasyon kanıtı değildir. Aktif sürümü
> okuyacaksan **`?version=active` parametresini AÇIKÇA ver** — ADT'nin varsayılanı
> **İNAKTİF** sürümdür ve push ettiğin (henüz aktive edilmemiş) kodu gösterip seni
> "aktifmiş" sanmaya iter. Vaka + ölçüm: §24.9.

---

### 24.6 ExceptionResourceScanDuringSaveFailure — Kök Neden ve Çözüm

**Hata:** `[400] ExceptionResourceScanDuringSaveFailure` — "An error occurred during the save operation. The changes were not stored."

**Sebep:** SAP, kaydetme öncesi bir ön tarama yapıyor. Belirli tip kombinasyonları bu taramada reddediliyor.

**Tespit Yöntemi:** Binary search (bisect) — her seferinde daha küçük kod parçasıyla push dene, hangisinin fail ettiğini bul.

**Bu projede tespit edilen sorunlu kalıplar:**

| Sorunlu Kullanım | Neden | Çözüm |
|------------------|-------|-------|
| `TYPE RANGE OF zz1_price_code` | `zz1_price_code` data element RANGE OF için scan'i geçemiyor | `TYPE RANGE OF char12` kullan |
| `TYPE zz1_price_code` (parametre/field) | Aynı sebep | `TYPE char12` kullan |
| `TYPE zz1_discount_code` | Aynı sebep | `TYPE char3` kullan |
| `RETURNING VALUE(...) TYPE netwr` | `netwr` CURR tipi — method imzasında CURR/P DECIMALS scan tarafından reddediliyor | `TYPE wrbtr` kullan |
| `CONV netwr(...)` / `COND netwr(...)` | Aynı CURR tipi sorunu | `CONV wrbtr(...)` / `COND wrbtr(...)` kullan |
| Metot imzasında türetilmiş RAP tipi (`IMPORTING is_failed TYPE RESPONSE FOR FAILED <bdef>`) | Aynı save-scan reddi (400 `ExceptionResourceScanDuringSaveFailure` gövdesinde `OO_SOURCE_BASED 011`, satır no yok) — DEV_CORE #424; ölçülen: global sınıf · `IMPORTING` · `RESPONSE FOR FAILED/REPORTED` (BASIS 816). `MAPPED` · `TABLE`/`STRUCTURE FOR` · `EXPORTING`/`CHANGING`/`RETURNING` · yerel sınıf · INTF ÖLÇÜLMEDİ; tetik (türetilmiş tip mi `EARLY` eksikliği mi) ayrışmadı | Sınıfta isimli tip: `TYPES ty_failed TYPE RESPONSE FOR FAILED EARLY <bdef>.` → param `TYPE ty_failed` (ölçülen biçimde geçerli çare; öbür biçimlerde de önerilir, orada ayrıca ölçülmedi). Kontrol: `checklist_check` BE-55 — ölçülen biçim FAIL, ölçülmemiş biçimler (yerel sınıf dahil) WARN "ÖLÇÜLMEDİ" |

**Genel Kural:**
- Method imzasında (IMPORTING/EXPORTING/RETURNING) `CURR` tipli data element kullanma — `wrbtr`, `dmbtr` gibi `CURR` olmayan parasal tip kullan
- `RANGE OF` ile kullanacağın data element SAP'ın yerleşik tipi (örn: `kunnr`, `vkorg`, `budat`) olmalı — custom `ZZ1_*` data element'ları `RANGE OF` ile çalışmıyor, bunun yerine `char<n>` kullan
- **Method parametrelerinde (IMPORTING/EXPORTING/RETURNING) mutlaka data element ver** — `TYPE F`, `TYPE P`, `TYPE C LENGTH n` gibi built-in tip kullanma. Her zaman `TYPE wrbtr`, `TYPE matnr` gibi named data element kullan. SAP ADT scan bu kuralı zorunlu tutar.

> **TEK-EV (method-imza save-scan ailesi):** Bu §24.6 = ailenin konsolide evi. Derin reçeteler: **RANGE OF** parametre çözümü (Yol A std table-type / Yol B custom struct+ttyp) → [`coding-patterns.md`](coding-patterns.md) §22 · source-based class `TYPE c LENGTH n` (RAP bağlamı, satır-no'suz 400 bisect) → [`adt-rap.md`](adt-rap.md) §34-A. L2 görünürlük: `standards/05` §9. Gate: `check_method_param_type_c` + `check_abaplint`.

**Bisect Script Şablonu:**
```python
import sys, urllib3, tempfile, os
urllib3.disable_warnings()
sys.path.insert(0, r'<PROJECT_ROOT>\scripts')
from sap_adt_lib import set_explicit_working_dir
set_explicit_working_dir(r'<PROJECT_ROOT>')
from sap_client import SAPClient
client = SAPClient()

def try_push(src, label):
    tmp = tempfile.NamedTemporaryFile(mode='w', suffix='.abap', delete=False, encoding='utf-8')
    tmp.write(src)
    tmp.close()
    result = client.push_object(object_name='ZCL_ORNEK_CLASS', object_type='class',
                                source_file=tmp.name, transport='<TRANSPORT>')
    os.unlink(tmp.name)
    ok = result.get('source_uploaded', False)
    print(f'[{"OK" if ok else "FAIL"}] {label}')
    return ok

# Minimal OK test — önce bunun geçtiğini dogrula
minimal = """CLASS zcl_ornek_class DEFINITION PUBLIC FINAL CREATE PUBLIC.
  PUBLIC SECTION.
    METHODS constructor IMPORTING iv_test TYPE string.
ENDCLASS.
CLASS zcl_ornek_class IMPLEMENTATION.
  METHOD constructor.
  ENDMETHOD.
ENDCLASS.
"""
try_push(minimal, 'minimal baseline')

# Sonra sorunlu satırı izole et — yarısını kes, hangisinin fail ettiğini bul
```

---

### 24.7 Bilinen Hatalar

| Hata | Sebep | Çözüm |
|------|-------|-------|
| `ExceptionResourceScanDuringSaveFailure` | Kodda tarama reddeden tip var | Bisect yap — bkz 24.6 |
| `409 Conflict` (lock, ör. `CTS_WBO_API 019`) | Başka bir kilit — ya da AYNI push'un önceki denemesinin bıraktığı durum (DEV_CORE #423: biçim-1 400 içerik reddinden sonra yedek biçimler kendi kilidimize çarpıp 409 aldı) | ÖNCE ilk denemenin yanıtına bak (`set_object_source` hata metnindeki DENEMELER listesi; `push_object.py` 409-dışı denemeyi "ONCE O YANITA BAK" diye basar) · gövdedeki `T100KEY-V3`/`V4` bu push'un transport'u + kullanıcısı mı (`push_object.py` bunu kilit-adımı VE PUT 409'unda istisna anında TAM gövdeden okunan değerle karşılaştırır, ikisi de eşleşirse "KENDI kilidimizle" basar; biri farklı/okunamazsa "ANOTHER developer" uyarısı aynen) · SM12'de kilidi KONTROL ET — kilidi SİLMEK kullanıcı kararıdır (ADR 0005-C), ajan önermez · retry yapma |
| `412 PreconditionFailed` | Yanlış ETag | `source/main` endpoint'inden ETag al |
| `400 lockHandle not found` | Lock handle eksik | `push_object.py` kullan (SAPClient) — manuel PUT yapma |
| Tüm method bisect'te FAIL | Sorun IMPL'de değil DEFINITION'da | DEFINITION bölümünü bisect et |
| `does not implement if_oo_adt_classrun~main` (classrun, HTTP 200 gövdesinde) | Mesaj DOĞRU: (1) sınıf aktive edilmemiş (aktif sürüm boş kabuk) veya (2) çağıran süreç bayat stateful oturum tutuyor | (1) `adt_activate` + `adt_inactive_objects` doğrula · (2) oturum RESET. ⛔ **taze class adı DEĞİL** — bkz 24.9 |

---

### 24.8 Test include'u (`ccau`) İLK KEZ ekleniyorsa: POST ≠ PUT (İKİ AYRI ADIM)

**Ne zaman ısırır:** canlı class'ta `testclasses` include'u HENÜZ YOKSA (yani sınıfa ilk kez
birim testi ekliyorsun). Var olan bir `ccau`'yu güncellemek sıradan PUT'tur — bu bölüm
yalnız **ilk yaratım** içindir.

> ✅ **2026-08-10 — ARTIK ARACIN İŞİ (elle HTTP atma):**
> ```
> python scripts/push_object.py --name ZCL_ORNEK --type ccau --transport <TR>
> ```
> `push_object.py` alt-include'u tanır (`ccau`/`ccimp`/`ccdef`/`ccmac`; `--name` = **ANA
> SINIF**), varlığı yoklar, gerekiyorsa POST'la iskeleti yaratır, **her hâlde PUT'la gövdeyi
> yazar** ve **readback ile bayt kıyası yapar** — aşağıdaki iki uçtan birine çarpman artık
> mümkün değil. Bu bölüm yine de DURUYOR: aracı okuyan/değiştiren, SAP'nin NEDEN böyle
> davrandığını bilmeli. **Neden gerekti:** bu sıra 2026-08-10'a kadar YALNIZ BURADA
> anlatılıyordu, hiçbir yerde implement edilmemişti (`push_object.py --type` listesinde
> `ccau` yoktu) → her seferinde elle HTTP atılıyor ve tuzağa düşülüyordu.
> Kod: `object_types.CLASS_INCLUDE_TYPES` + `sap_adt_lib.push_class_include` ·
> korpus: `tests/fixtures/class_include_push/` (15 vektör; V8 = sahte-yeşil bekçisi).
> ⚠ `testclasses` dışındaki segment adları bu evde **canlı ölçülmedi** —
> `CLASS_INCLUDE_TYPES[...]['olculdu']` bunu beyan eder; ilk kullanan doğrular ve günceller.

**ÇALIŞAN YÖNTEM — iki adım, sırayla:**

```
1) POST /sap/bc/adt/oo/classes/<cls>/includes/testclasses   → 201 Created  (include'u YARATIR)
2) PUT  /sap/bc/adt/oo/classes/<cls>/includes/testclasses   → 200 OK       (İÇERİĞİ yazar)
```

> ⚠ **POST gövdeyi YOK SAYAR.** 201 döner ama include'u SAP'nin 56 baytlık boş iskeletiyle
> (`*"* use this source file for your ABAP unit test classes`) yaratır — gönderdiğin kaynak
> ne kadar büyük olursa olsun. Ölçüm (2026-07-29): 11.639 bayt gönderildi, 56 bayt yazıldı.
> **201'i "başarı" sayıp durursan `ccau` BOŞ kalır.**

**DENENEN — BAŞARISIZ (tekrar deneme):**

| Deneme | Sonuç |
|---|---|
| `PUT .../includes/testclasses` (include yokken) | **HTTP 500** — `T100 ED 170`: *"... CCAU does not have any inactive version"* |
| `PUT .../includes/testclasses?version=inactive` | HTTP 500 (aynı) |
| `POST .../includes` + `classincludes` XML gövdesi | HTTP 500 — *"could not be created"* |

**Kök sebep:** PUT, var olan bir include'un **inactive kopyasına** yazar. Include hiç yoksa
yazacak inactive sürüm de yoktur → 500. Önce iskeleti yaratmak (POST) şart.

**SAHTE YEŞİL TUZAĞI — bu tuzağın asıl bedeli:** `ccau` boş kalırsa `adt_unit_run`
**`method_count = 0`** döner, HTTP 200 ile ve **hata vermeden** (`<aunit:runResult/>` boş).
Bu, "test altyapısı kapalı" gibi görünür ve saatlerce yanlış yerde aranır — oysa sebep
kendi push'undur. Bu yüzden:

- Aktivasyondan sonra `adt_get` ile **include listesinde `testclasses` VAR MI** doğrula.
- `ccau` kaynağını **bayt olarak** repo ile karşılaştır (mesaja değil bayta bak).
- `adt_unit_run` kabul ölçütüne **`method_count` beklenen sayıya eşit** koşulunu yaz;
  **0 = FAIL** say. "Yeşil döndü" yetmez.

📌 Aynı sınıf tuzak: CDS inline-POST boş-source (bkz. `adt-cds.md`) — POST'un gövdeyi yok
sayması ADT'de tekrar eden bir desendir. **Yaratım ve içerik ayrı adımlardır.**

---

### 24.9 `classrun` → *"does not implement if_oo_adt_classrun~main"* (2026-07-31 kök-fix)

**Semptom:** `adt_classrun <cls>` → HTTP 200 gövdesinde
`Class does not implement if_oo_adt_classrun~main!` — oysa **repo kaynağında** `INTERFACES
if_oo_adt_classrun` açıkça VAR ve `adt_syntax_check` temiz.

> ⛔ **ESKİ REÇETE YANLIŞTI — KULLANMA:** *"`adt_classrun` bu sistemde güvenilmez/bozuk;
> app-server class-load cache'i binding'i bozuyor; çare TAZE (hiç kullanılmamış) bir sınıf
> adıyla yeniden yarat."* Bu reçete **iki kez** denendi, **hiçbirinde çözmedi**, geriye iki
> gereksiz obje bıraktı ve "araç bozuk" yanlış-sonucunu 6 dokümana yaydı. Yeni class adı
> **hiçbir şeyi bust etmez** — aşağıdaki iki sebebin ikisine de dokunmaz.

**SAP'nin mesajı DOĞRUDUR.** Ardında iki bağımsız sebep vardır:

| # | Kök sebep | Nasıl ayırt edilir | Çare |
|---|---|---|---|
| 1 | **Sınıf AKTİVE EDİLMEMİŞ** — push edildi, aktif sürüm hâlâ `adt_post_shell` boş kabuğu. classrun **aktif** sürümü yükler → mesaj gerçekten doğru. | Kaynağı **`?version=active`** ile çek: boş kabuk (birkaç yüz bayt, `INTERFACES` yok). Parametresiz GET seni yanıltır → **İNAKTİF** sürümü döndürür. | `adt_activate` → sonra `adt_inactive_objects` ile **doğrula** |
| 2 | **BAYAT stateful ADT oturumu** — istemci süreç ömrü boyunca TEK `requests.Session` tutar (`x-sap-adt-sessiontype: stateful`). Obje **başka bir süreçte** aktive edildiyse bu sürecin SAP oturumu aktivasyonu görmez, eski class-load'a bağlı kalır. | Sınıfın aktif olduğu kanıtlanmışken (`adt_inactive_objects` = 0) hata **devam ediyorsa** bu sebeptir. Aynı çağrı **taze bir süreçte** anında çalışır. | **Oturum RESET** — `SAPADTClient.new_session()`; `run_classrun` bunu artık otomatik yapar |

> ⛔ **AYNI OTURUMDA RETRY ETKİSİZDİR.** Eski `run_classrun` zaten aynı session'la iki kez
> POST ediyordu; **ikisi de** aynı hatayı verdi. Çare retry değil **reset**: yeni session =
> yeni `sap-contextid` = güncel class-load. Aynı desen `jfilak/sapcli` `d223ed3c`'de:
> `activate() → new_session() → execute()`.

**⚠️ AKTİVASYON KANITI — `version="active"` metadata'sı TEK BAŞINA YETMEZ.**
`adtcore:version="active"` **boş kabuk için de "active" der** (kabuk da bir aktif sürümdür).
Aktivasyonun güvenilir kanıtı **`adt_inactive_objects`**'tir (worklist boş mu?) — ikincil
olarak aktif kaynağın **bayt/içerik** karşılaştırması. *"Aktif dedi"* ≠ *"kodun aktif"*.

**Ölçüm (2026-07-31, aynı sınıf, aynı an):** `source/main` parametresiz GET → **10.659 bayt,
arayüz VAR** · `source/main?version=active` → **192 bayt boş kabuk, arayüz YOK**. Yani
**ADT'nin varsayılan sürümü İNAKTİF'tir** — bir sürüm parametresi vermeyen her doğrulama
"var" der ve seni yanıltır.

**META-DERS (bu vakanın asıl bedeli):** teşhisi üreten fonksiyon (`_diagnose_classrun_binding`)
tam da bu tuzağa düşmüştü — `version=` vermeden okuyup **hiç aktive edilmemiş** sınıfa
"yapısal olarak geçerli" diyordu. Oradan otomatik olarak *"o hâlde tooling bozuk → taze
class adı"* reçetesi doğdu. **Yanlış veri okuyan bir teşhis, güvenle yanlış bir reçete
üretir** — ve o reçete "araç bozuk" diye terfi eder. Bkz. `lessons-learned.md` PATTERN #16
kardeş vakası.

---

#### 24.9-A ⛔ PATİNAJ ANATOMİSİ — asıl ders burada (saatler bu yüzden yandı)

Kök sebep teknikti; **maliyeti üreten şey yöntemdi.** Aynı patinaja düşmemek için:

**① "ARAÇ BOZUK" DEMEDEN ÖNCE KONTROL GRUBU KOŞ. (bu vakayı 2 dakikada bitirirdi)**
Patinaj boyunca `classrun` **yalnız bozuk sanılan objelerle** denendi. *Çalıştığı bilinen*
bir obje üzerinde **hiç koşulmadı.* Bir kontrol grubu (aktifliği `adt_inactive_objects` ile
kanıtlanmış, yan etkisiz bir sınıf) ilk yarım saatte "araç sağlam, sorun objede" derdi.
> **Kural:** *"X aracı bozuk"* bir **karşılaştırmalı** iddiadır. Karşılaştırma yapılmadan
> kurulamaz. Kontrol grubu yoksa elindeki tek şey *"X bu objede çalışmadı"*dır — ki bu
> bambaşka bir cümledir.
> ⚠ Kontrol grubu seçerken **yan etkiye bak**: bu vakada `SEOMETAREL VERSION=1` olan 13 aday
> sınıfın **hepsi** yazma yapıyordu (12'si DOKU üretiyor, biri `DELETE`+`COMMIT`). Adı masum
> diye varsayma — gövdesini oku. Yan etkisiz aday yoksa `out->write('OK')` kadar basit
> birini yaratmak kesin cevap verir — ⚠ **`$TMP` lab yolu araçlarla bugün KOŞULAMAZ** (ölçüldü 2026-10-27, kod): MCP yaratma araçları paket `$TMP` olsa da transport ister (`guardrails.require_transport` paket bağlamı taşımaz) ve `lock_object` transport'suz kilidi reddeder (`[TRANSPORT REQUIRED]`). Geçici objeyi gerçek bir transport'a yazmak transport'ta **E071 artığı** bırakır ⇒ bu yol **kullanıcıya sorulur** (paket + transport + silme sorumluluğu); kendiliğinden açılmaz.

**② TANIDIK SEMPTOMDA ÖNCE HAFIZAYI ARA — cevap zaten vardı.**
Bu sonuca **2026-06-30'da da varılmış** ve aynı gün düzeltilmişti: *"BOZUK YANLIŞTI — kod
bug'ı değil, bayat süreç; çözüm `/mcp` reconnect."* Yani **HATA 2 bir ay önce çözülmüş,
yazılmış ve unutulmuştu.** 2026-07-30'da semptom tekrar geldi, kayıt okunmadı ve **üstüne
yanlış sonuç yazıldı.**
> **Kural:** semptom tanıdık geliyorsa bu bir sezgi değil **sinyaldir** — playbook +
> lessons-learned + memory'de **önce ara**. Aramadan konulan teşhis, var olan doğruyu ezer.

**③ REÇETE PAHALIYSA VE ÇALIŞMADIYSA, İKİNCİ KEZ DENEME — REÇETEYİ SORGULA.**
"Taze class adı" **iki kez** denendi. Birincisi başarısız olduğunda sorgulanması gereken şey
sınıfın adı değil **reçetenin kendisiydi**. Üstelik reçetenin dayanağı bir *ölçüm* değil, bir
*teşhis fonksiyonunun çıktısıydı*.
> **Kural:** bir çare ilk denemede işe yaramadıysa, aynı çareyi tekrarlamadan önce
> **dayandığı kanıtı** doğrula. (`lessons-learned` "no-retry" ilkesi.)

**④ SÜRÜM-DUYARLI UÇTA SÜRÜMÜ AÇIKÇA VER; VARSAYILANI ÖLÇ.**
`.../source/main` gibi `active`/`inactive` ayrımı olan her uçta parametreyi **yaz**. Buradaki
varsayılanın İNAKTİF olduğu **ölçülene kadar bilinmiyordu** ve kimse sormadı.

**⑤ MALİYET (bunu hatırlamak için yazıldı):** 1 eksik query parametresi → 6 dokümana yanlış
bilgi + 1 core PR + auto-memory kaydı + 2 gereksiz Z obje (silindi, postmortem imkânsız) +
bir gün boyunca "Eclipse F9'a bağımlıyız" varsayımıyla planlama + saatlerce yanlış hipotez
kovalama (çok-app-server asimetrisi, CSRF, bare-header, taze isim).

---

### 24.10 YORUM KONUMU — `ENDMETHOD.` ↔ `METHOD` arasına yorum KONULAMAZ (ölçüm 2026-07-31)

**Semptom:** source-based class push → `PUT .../source/main` **HTTP 400** ·
`ExceptionResourceBadRequest` · *"The class contains unknown comments which can't be stored."* ·
`T100KEY OO_SOURCE_BASED-012`. **Satır numarası YOKTUR** — hata hangi yorumun suçlu olduğunu
söylemez, yalnız "bir yerde var" der.

**KURAL — belirleyici olan KONUM'dur, bitişiklik değil.** Ölçülen beş konum (dördü 2026-07-31, `ENDCLASS.`
sonrası 2026-06-15) + ölçülmemiş iki konum:

| Yorumun konumu | Sonuç |
|---|---|
| `CLASS … DEFINITION` bölümü (**`METHODS`↔`METHODS` arası DAHİL**) | ✅ **SERBEST** — 73 satırlık kesintisiz yorum bandı DEFINITION'da bırakıldı → PUT **200** |
| Metot **GÖVDESİ** içi (`METHOD x.` satırının ALTI; `TRY.` öncesi dahil) | ✅ **SERBEST** — PUT **200** |
| `CLASS … IMPLEMENTATION.` ↔ ilk `METHOD` arası | ⛔ **400** |
| `ENDMETHOD.` ↔ sonraki `METHOD` arası | ⛔ **400** |
| IMPLEMENTATION'ı kapatan `ENDCLASS.` sonrası | ⛔ **400** — 2026-06-15 vakası (yetim yorumlar silinince push geçti; tohum `feedback_detached-leading-abapdoc-class-push-400`) |
| Son `ENDMETHOD.` ↔ IMPLEMENTATION'ın `ENDCLASS.`'ı | ⚠ **ÖLÇÜLMEDİ** — mekanizma aynı (yorum bir kod öğesine bağlanamıyor) ⇒ yorum KOYMA (BE-10b) |
| DEFINITION'ın `ENDCLASS.`'ı ↔ `CLASS … IMPLEMENTATION.` | ⚠ **ÖLÇÜLMEDİ** — aynı gerekçe ⇒ yorum KOYMA (BE-10b) |

⛔ **IMPLEMENTATION bölümünde BİTİŞİKLEME ÇÖZMEZ.** Yorum bandı ile sonraki `METHOD` satırı arasındaki boş satırı silmek
sonucu **değiştirmez** — aradaki boşluk değil, bandın IMPLEMENTATION gövdesindeki **yeri** kırar.
"Bitişikle" reçetesi IMPLEMENTATION bölümü için bu ölçümle çürümüştür (bkz. `checklists/bug-checklist-backend.md` BE-10b).

✅ **DOĞRU REÇETE — iki seçenek:**
1. Bandı **SİL** (metot/alan silinince ortada kalan not = en sık sebep), **veya**
2. Bandı `METHOD x.` satırının **ALTINA — gövdenin İÇİNE** taşı (içerik korunur, konum düzelir).

**TEŞHİS YÖNTEMİ — satır-no vermeyen 400'lerde genel reçete (yöntemin kendisi değerlidir):**

```
1. Kaynağın YORUMSUZ sürümünü PUT et.
     → 200 gelirse: suçlu yorumlardadır (kod değil). Bu adım atlanırsa
       yanlış hipotez kovalanır (tip/isim/boyut — bkz. §24.6 confound listesi).
2. N yorum bloğunu TEK TEK geri koyup PUT et (her turda bir blok).
     → 400 veren bloklar suçludur; konumlarına bak, deseni oradan oku.
```

Bu, "hangi satır" bilgisi vermeyen her `400`/save-scan reddinde uygulanabilir; §24.6'nın bisect'i
**kod** için ne ise bu da **yorum** için odur.

**⚠ YEREL GATE'LERİN HİÇBİRİ YAKALAMIYOR (ölçüldü 2026-07-31):** `run_review.py` **PASS** ·
abaplint **temiz** → SAP **400**. Yani "reviewer geçti" bu tuzağa karşı hiçbir şey söylemez;
hata yalnız canlı PUT'ta çıkar.
> **Ön-kapı (2026-10-18, kullanıcı onaylı — ADR 0019 şart 5):** doküman + BE-10b dört olayda yetmedi;
> `scripts/validators/checklist_check.py --ids BE-10b` beş konumu push'tan ÖNCE tarar ve run_review
> `class_push` bunu BLOCKER koşar (ana sınıf kaynağı; `ccimp`/`ccau` include'ları taranmaz → elle).

📌 İlgili: `claude/memory-seed/feedback_detached-leading-abapdoc-class-push-400.md` (yetim-yorum
teşhisi) · BE-10b.

### 24.11 Push'tan ÖNCE okunacak iki sözdizimi sınırı (doküman — araç/gate YOK; 2026-10-12)

Push'tan önce kaynağı **okuyarak** kontrol et; ikisi de yerel kapılarda değil, SAP'nin sözdizimi
denetiminde/kaydetmede çıkar:

1. **`INTO CORRESPONDING FIELDS OF` + satır içi bildirim birlikte YAZILMAZ** —
   `SELECT … INTO CORRESPONDING FIELDS OF TABLE @DATA(lt_x)` geçersizdir: satır içi bildirimde hedef tip
   SELECT listesinden **türetilir**, `CORRESPONDING` ise **var olan** bir hedefin bileşenlerine ad eşlemesi
   ister — ikisi aynı hedefte anlamsızdır. Ya `INTO TABLE @DATA(lt_x)` (tip SELECT listesinden) ya da
   önceden tanımlı hedef + `INTO CORRESPONDING FIELDS OF TABLE @lt_x`.
2. **ABAP tanımlayıcı en çok 30 karakter** — sınıf, arayüz, metot, değişken, tip, yapı bileşeni adları.
   Ad alanlı (`/NS/…`) adlarda sayım **ad alanı dahil toplamdır** (≤30): sınıf adı alanı 30 karakterlik
   tiptir ve ad alanı adın içinde saklanır (ölçüldü 2026-10-12: `DD03L` SEOCLASS-CLSNAME uzunluğu 30; `/` ile başlayan
   sınıflar arasında en uzun ad 30 karakter, ad alanı dahil). Uzun ad genelde ek ve
   ön-ek birleşiminde taşar (`lt_` + açıklayıcı ad + `_tab`); adı kısalt, anlamı yorumda değil adda tut.

⚠ **Kanıt düzeyi:** iki kural da dış bir çekirdeğin push-öncesi tarama fikrinden alındı ve ABAP dil
kuralı olarak bilinir. Madde 2'nin sınıf adı ayağı DDIC'te ölçüldü (yukarıda); madde 1 ve madde 2'nin
diğer tanımlayıcı türleri bu evde **canlı aktivasyonla ayrıca ölçülmedi** (DOĞRULANMADI). Tarama betiği
alınmadı (ADR 0019 — önce doküman; yukarıdaki "Ön-kapı adayı" notuyla aynı merdiven).

### 24.12 Sınıf metin havuzu (`TEXT-nnn` metin sembolleri): okuma ve yazma (2026-12-23, DEV_CORE #495)

Sınıfın metin sembolleri `source/main` içinde değildir; ayrı uçtadır ve `adt_push_source` onları taşımaz.
`scripts/push_textpool.py` ve `scripts/pull_msag_textpool.py` yalnız **program** metin havuzunu destekler
([`adt-programs.md`](adt-programs.md) §23.7); sınıf için hazır araç yoktur.

**Okuma** (s4_private 2025, salt GET, `?version` parametresiz):

| GET | `Accept` | Sonuç |
|---|---|---|
| `/sap/bc/adt/textelements/classes/<cls>` (kök) | `application/vnd.sap.adt.textelements.v1+xml` | 200, tip `CLAS/OCX` |
| `…/source/symbols` | `application/vnd.sap.adt.textelements.symbols.v1` | 200, `ETag` başlığı var |

- Gövde biçimi programdakiyle aynı: `@MaxLength:<n>` satırı, `nnn=metin` satırı, bloklar arası boş satır; satır sonu CRLF.
- **Boş havuz 200 ve boş gövde döner.** Boş gövde "uç yok" ya da "okunamadı" demek değildir.
- Fonksiyon grubunda aynı iki GET `/sap/bc/adt/textelements/functiongroups/<fg>` altında 200 döner (kök tipi `FUGR/PX`).

**Yazma kapısı** (`object_types.yazma_url_adlari`, ADR 0005-A): `textelements/classes` ve
`textelements/functiongroups` tanınan koleksiyonlardır. Müşteri adı geçer; standart ad **adıyla** reddedilir.
Aktivasyonda da URL'deki ad denetlenir: Z ad verilip standart nesnenin metin havuzu URL'i gönderilirse RED.
Kapının geçirmesi yazmanın çalıştığını göstermez.

**Yazma** (tek `$TMP` Z sınıfında, tek sembolle ölçüldü; adımlar elle kurulur):

1. **Oku:** `GET …/textelements/classes/<cls>/source/symbols` → mevcut gövde ve `ETag`. Mevcut sembolleri yeni
   gövdede koru: PUT'un havuzun tamamını değiştirip değiştirmediği ölçülmedi, bu adım ihtiyattır.
2. **Kilitle:** `lock_object('/sap/bc/adt/textelements/classes/<cls>', transport=<TRANSPORT>)`. Hedef sınıfın
   kendisi (`oo/classes/…`) değil, metin kaynağıdır.
3. **Yaz:** `PUT …/source/symbols?lockHandle=<h>&corrNr=<TRANSPORT>` → 200. `Accept`
   `application/vnd.sap.adt.textelements.symbols.v1`, `Content-Type` aynı değer + `; charset=utf-8`, `If-Match` = 1. adımın
   `ETag`'i. Gövde: `@MaxLength:20` CRLF `001=metin`; son satırdan sonra satır sonu YOK
   (§23.7 ile aynı kural; tek sembolde sonda CRLF CRLF de kabul edildi, SAP kırptı). Ham istek gönder: `set_object_source` URL'in sonuna
   `/source/main` ekler, bu uca uymaz. İstek `_get_headers()` + `_request_with_csrf_retry()` ile gider; kilit gerçek handle
   dönmezse (`NO_LOCK_SUPPORT` / `IMPLICIT_LOCK`) PUT atılmaz: §23.7 "6 ZORUNLU CEPHE" madde 1, 3, 4.
4. **Kilidi bırak** (`finally`), sonra **aktive et:** uri `/sap/bc/adt/textelements/classes/<cls>`, tip `CLAS/OCX` → 200,
   `activationExecuted=true`. O ana kadar yeni metin yalnız inaktif sürümdedir.
5. **Doğrula:** `…/source/symbols?version=active` gönderilen gövdeyle aynı olmalı. SAP sondaki boş satırları kırpar;
   kıyasta sondaki satır sonlarını sayma. ATC'de `The text symbol 001 is not defined in the text pool of …` (P3)
   bulgusu 1 → 0 düştü.

**Ölçülen tuzaklar (birer deneme):**
- **`ETag` eşzamanlı değişikliğe karşı koruma değildir:** `If-Match`'siz PUT da, bayat `If-Match` ile PUT da 200 döndü ve
  yazdı. Havuzu PUT'tan hemen önce yeniden oku.
- Yalnız `CLAS/OC` (sınıf) aktivasyonu da yeni metni aktife geçirdi; ama o denemede havuz daha önce bir kez aktive
  edilmişti. **İlk** aktivasyon yalnız `CLAS/OCX` ile ölçüldü ⇒ `CLAS/OCX` kullan.
- Bekleyen havuz inaktif nesne listesinde sınıftan ayrı bir satırdır: tip `PROG/PX`, ad `<cls>` + `=` dolgusu + `CP`,
  adres `textelements/classes/<cls>`.
  Bu satır varken `adt_inactive_objects` `tadir_kontrolu_belirsiz` döner.

**Ölçülmedi:** birden çok sembollü ya da dolu havuz · sembol silme · `@MaxLength` aşımı · fonksiyon grubu metin yazımı
(hiç denenmedi) · transport kaydının biçimi (`$TMP` nesnesi E071'e kayıt yazmadı) · diğer profiller.

---

## 20. ABAP Class — Inline Data / OSQLC Tip Çakışması

### 25.1 `%_##OSQLC_1` / `%_##OSQLC_2` Çakışması

**Hata:**
```
"LS" was already declared with the type "%_##OSQLC_1" and cannot be used with the type "%_##OSQLC_2" here.
```

**Sebep:** Aynı class içinde birden fazla metodda `SELECT ... INTO TABLE @DATA(lt_xxx)` kullanılınca SAP iç tip isimlerine `%_##OSQLC_1`, `%_##OSQLC_2` atar ve class scope'ta çakıştırır.

**Çözüm — her inline `@DATA(lt_xxx)` değişkenine benzersiz isim ver:**
```abap
" YANLIS — farklı metodlarda aynı isim:
SELECT ... INTO TABLE @DATA(lt_raw)   " metod A
SELECT ... INTO TABLE @DATA(lt_raw)   " metod B  <- çakışır

" DOGRU — benzersiz isimler:
SELECT ... INTO TABLE @DATA(lt_musteri_kna1_raw)
SELECT ... INTO TABLE @DATA(lt_lips_teslim_raw)
```

### 25.2 FOR Loop Değişkeni Tip Çakışması

**Hata:**
```
"LS" was already declared with the type "TY_FOO" and cannot be used with the type "TY_BAR" here.
```

**Sebep:** Aynı metod içinde `VALUE #( FOR ls IN lt_a ... )` ve `VALUE #( FOR ls IN lt_b ... )` — `ls` farklı tipte iki kez tanımlanıyor.

**Çözüm — her FOR loop'ta farklı iterasyon değişkeni kullan:**
```abap
VALUE #( FOR lf IN lt_fiyat_raw  ( ... ) )   " lf
VALUE #( FOR li IN lt_indirim_raw ( ... ) )  " li
VALUE #( FOR lm IN lt_iskonto_raw ( ... ) )  " lm
```

### 25.3 CDS `AmountInTransactionCurrency` Tip Uyumsuzluğu

**Hata:**
```
The maximum possible number of places in the expression starting with AMOUNTINTRANSACTIONCURRENCY
is 34 places with 2 decimal places. There can be, however, no more than 31 places and 14 decimal places.
```

**Sebep:** `I_OperationalAcctgDocItem-AmountInTransactionCurrency` CDS tipi CURR(34,2) — `wrbtr` (13,2) veya `p LENGTH 16 DECIMALS 2` (31,2) hedef alana sığmaz.

**Çözüm — `SUM(...)` yerine raw rows çekip ABAP'ta topla:**
```abap
TYPES: BEGIN OF ty_devir_row,
         musteri_no       TYPE kunnr,
         borc_alacak_kodu TYPE c LENGTH 1,
         tutar            TYPE p LENGTH 16 DECIMALS 2,
       END OF ty_devir_row.
DATA lt_devir_rows TYPE STANDARD TABLE OF ty_devir_row WITH EMPTY KEY.

SELECT Customer AS musteri_no,
       DebitCreditCode AS borc_alacak_kodu,
       AmountInTransactionCurrency AS tutar
  FROM i_operationalacctgdocitem
  INTO TABLE @lt_devir_rows
  WHERE ...

" ABAP'ta GROUP BY yerine LOOP + ASSIGN + toplama
LOOP AT lt_devir_rows INTO ls_row.
  ASSIGN ht_result[ musteri_no = ls_row-musteri_no ] TO FIELD-SYMBOL(<acc>).
  IF <acc> IS NOT ASSIGNED.
    INSERT VALUE #( musteri_no = ls_row-musteri_no ) INTO TABLE ht_result ASSIGNING <acc>.
  ENDIF.
  IF ls_row-borc_alacak_kodu = 'S'.
    <acc>-bakiye = <acc>-bakiye + CONV wrbtr( ls_row-tutar ).
  ELSE.
    <acc>-bakiye = <acc>-bakiye - CONV wrbtr( ls_row-tutar ).
  ENDIF.
  UNASSIGN <acc>.
ENDLOOP.
```

### 25.4 SELECTION-SCREEN Kuralları (REPORT/PROG)

| Kural | Max | Not |
|-------|-----|-----|
| SELECT-OPTIONS / PARAMETERS adı | 8 karakter | |
| RADIOBUTTON GROUP adı | 4 karakter | |
| SELECTION-SCREEN COMMENT değişkeni | 8 karakter | SAP implicit tanımlar — `DATA` ile tekrar tanımlama |
| BLOCK adı | 8 karakter | |
| TITLE değişkeni | SAP implicit tanımlar | `DATA` ile tanımlama — çakışır |

> **Enforcement:** isim-uzunluğu kuralları (SEL/PARAM≤8 · RADIOBUTTON GROUP≤4 · BLOCK≤8) `check_abaplint` (ABAP lint, isim-uzunluğu) ile denetlenebilir — her satır bağımsız length-regex.

**TITLE değişkeni için `DATA` tanımlamak YASAK:**
```abap
" YANLIS:
DATA t_bfil TYPE char40.
SELECTION-SCREEN BEGIN OF BLOCK blk_fil WITH FRAME TITLE t_bfil.
" -> "T_BFIL was already declared" hatası

" DOGRU: DATA tanımı YOK, sadece INITIALIZATION'da değer ata:
SELECTION-SCREEN BEGIN OF BLOCK blk_fil WITH FRAME TITLE t_bfil.
...
INITIALIZATION.
  t_bfil = 'Filtre Kriterleri'.
```

**SELECT-OPTIONS'a `VALUE #(` ile değer atama YASAK (bazı versiyonlarda):**
```abap
" YANLIS:
s_vkorg = VALUE #( ( sign='I' option='EQ' low='1500' ) ).  " -> syntax error

" DOGRU — INITIALIZATION'da APPEND kullan:
INITIALIZATION.
  s_vkorg-sign = 'I'. s_vkorg-option = 'EQ'. s_vkorg-low = '1500'. APPEND s_vkorg.
```

**SELECT-OPTIONS `FOR` referansı için tablo alanı yerine global DATA değişkeni kullan:**
```abap
DATA: gv_vkorg TYPE vkorg,
      gv_kunnr TYPE kunnr.

SELECT-OPTIONS s_vkorg FOR gv_vkorg.  " DOGRU
SELECT-OPTIONS s_vkorg FOR vbak-vkorg. " YANLIS — TABLES include olmadan çalışmaz
```

**SELECT-OPTIONS tablosunu typed parametreye geçirirken explicit dönüşüm yap:**
```abap
DATA lt_vkorg TYPE sd_vkorg_ranges.
DATA ls_vkorg TYPE sdsls_vkorg_range.
LOOP AT s_vkorg ASSIGNING FIELD-SYMBOL(<r>).
  ls_vkorg-sign = s_vkorg-sign. ls_vkorg-option = s_vkorg-option.
  ls_vkorg-low  = s_vkorg-low.  ls_vkorg-high   = s_vkorg-high.
  APPEND ls_vkorg TO lt_vkorg.
ENDLOOP.
" Sonra lt_vkorg'u constructor'a geçir
```

---


## 26. Push + Aktivasyon Tam Akış Örneği (MPC_EXT)

Bu projedeki başarılı `ZCL_ZSD_ORDER_MPC_EXT` push + aktivasyon akışı:

1. Lokal dosyayı düzenle: `<PROJECT_ROOT>\ERP\ZSD001_CLC\classes\ZCL_ZSD_ORDER_MPC_EXT.abap`
2. Push:
```powershell
python "<PROJECT_ROOT>\scripts\push_object.py" --cwd "<PROJECT_ROOT>" --name ZCL_ZSD_ORDER_MPC_EXT --type class --source-file "<PROJECT_ROOT>\ERP\ZSD001_CLC\classes\ZCL_ZSD_ORDER_MPC_EXT.abap" --transport <TRANSPORT>
```
3. Aktivasyon:
```powershell
python "<PROJECT_ROOT>\scripts\activate_object.py" --cwd "<PROJECT_ROOT>" --name ZCL_ZSD_ORDER_MPC_EXT --type class
```

---

## `run_pretty_printer.py` — SAP Pretty Printer çıktısını ALIR (sunucuya YAZMAZ)

> **Ne zaman:** bir ABAP kaynağının SAP'nin kendi Pretty Printer'ına göre nasıl görünmesi
> gerektiğini görmek için. **Bu ARACI koşmak zorunlu değildir** (yalnız canlı `source/main`'i okur);
> **biçimlemenin kendisi zorunludur:** teslimden (push / bug-gate) önce bu turda değişen her metot ve
> include, aşağıdaki durumsuz uçla (`pretty_print(None, <kaynak>)`) biçimlenmiş hâliyle aynı olmalı —
> `checklists/bug-checklist-backend.md` **BE-88**. Gerekçe: ATC bulgusunu sonradan kovalamak birim başına
> tur açar (aşağıdaki "ATC 'Incorrect Pretty Print state'" mekanizması).

```bash
python core/scripts/run_pretty_printer.py --object-name ZCL_SD001_ORDER --object-type class --cwd <proje-kökü>
```
- ⛔ **Kaynağı DEĞİŞTİRMEZ.** `POST /sap/bc/adt/abapsource/prettyprinter` durumsuz bir biçimleme
  servisidir: lock / PUT / activate / transport YOK; biçimlenmiş metin ekrana basılır. Kalıcı kılmak
  için metni yerel dosyaya al ve AYRI bir push adımıyla yaz (`push_object.py`). *(Bu bölüm 2026-09-24'e
  kadar "sunucuda çalışır ve kaynağı değiştirir" diyordu — YANLIŞTI; 2026-08-20'de ölçülerek çürütüldü:
  koşum öncesi/sonrası aktif kaynak SHA'sı aynı. Araç çıktısı core#147'de düzeltildi, bu satır bayat kalmıştı.)*
- ⚠ Kapsamı dar: yalnız **canlı** `source/main`'i okur. Yerel (düzenlenmiş) dosyayı ya da sınıf alt
  include'larını (`ccau`/`ccimp`/`ccdef`) biçimlemek için aynı ucu doğrudan çağır — uç kendisine verilen
  her metni biçimler (`object_url` kullanılmaz):
  `SAPClient().adt_client.pretty_print(None, <kaynak metni>)`.
- Uç **kullanıcının ADT Pretty Printer ayarını** kullanır (`GET /sap/bc/adt/abapsource/prettyprinter/settings`
  → ör. `style="keywordUpper"` `indentation="true"`). ATC ise kendi varyant parametrelerini kullanır
  (aşağıda) — ikisi farklıysa sonuç ATC'yi tatmin etmez.

### ATC "Incorrect Pretty Print state" — mekanizma ve nasıl kapatılır

> **Kanıt (s4_private 2025, yerel ATC koşumu; standart sınıf canlı okundu 2026-09-24):** bulgu standart
> check **`CL_CI_TEST_PRETTY_PRINT`** (ATC check tipi `CI_PRETTY_PRINT`) `RUN` metodundan gelir.

**Mekanizma (kaynak kodundan):**
1. Taranan objenin program seviyeleri (`REF_SCAN->LEVELS`, `TYPE = 'P'`) **birim**dir. Sınıfta:
   her metot kendi include'u (`…CM###`) ⇒ **metot başına bir birim**; `ccau` / `ccimp` / `ccdef` /
   `ccmac` ⇒ **include'un tamamı tek birim**. Fonksiyon grubunda `TOP` ve main include'u ayrı birimdir.
2. İsim son eki `CP` / `CU` / `CO` / `CI` / `IP` / `IU` olan seviyeler **dışlanır** (`check … <> 'CU'` vb.)
   ⇒ sınıfın **public/protected/private section tanımları kontrol EDİLMEZ**: `METHODS` parametre hizası
   farklı olsa da orada bulgu çıkmaz.
3. Her birim `PRETTY_PRINTER` FM'iyle biçimlenip satır satır karşılaştırılır; **ilk farklı satırda TEK
   bulgu** (`INFORM`) üretilir ve döngüden `exit` ile çıkılır ⇒ birimdeki diğer farklar **raporlanmaz**.
   Konum, birim içi satırdır (metotta `…#type=CLAS/OM;name=<METOT>;start=<n>`).
4. Biçim ayarı `CASE` / `INDENT` / `KEEP_CASE` = **ATC varyantının check parametreleri** (kişisel tercih değil).

**Sonuç:** bulgunun gösterdiği satırı düzeltmek bulguyu kapatmaz — bir sonraki ATC koşusunda aynı birimin
bir sonraki farkı raporlanır. **Birim bütünüyle** biçimlenmelidir.

**Reçete (ölçülmüş: 10 sınıf / 23 bulgu → 0, yeni bulgu 0):**
1. **Kardeş taraması:** paketteki tüm sınıflarda ATC koş (`run_atc_check.py --variant <ATC_VARIANT>`),
   `Incorrect Pretty Print state` konumlarını topla. Taban ATC çıktısını **sakla** (sonradan küme farkı için).
2. PULL-BEFORE-EDIT: dokunulacak her include'da canlı aktif kaynak == yerel dosya (rstrip kıyas).
3. Yerel dosyayı uçla biçimlet (`pretty_print(None, kaynak)`), farkı birimlere grupla; **yalnız ATC'nin
   işaretlediği birimlere** uygula. İşaretsiz farklara (tanım bölümü hizası, bulgusuz birimler) dokunma.
4. Davranış eşdeğerliğini mekanik kanıtla: kod token'ları küçük harfte eşit; `'…'` · `` `…` `` · `|…|`
   şablon **metni** · yorum ve sözde yorumlar bayt bayt aynı; bir negatif test (kasıtlı bozuk kopya kırmızı).
   Şablon içindeki `{ ifade }` koddur, harfi değişebilir.
5. Push → readback (rstrip) → `adt_inactive_objects` → unit testler → ATC yeniden; Pretty Print sayısı 0
   ve taban↔sonra **küme farkında YENİ bulgu 0**.

**Tipik kök nedenler (aynı turda ölçüldü):** Open SQL'de karışık harfli CDS alan/görünüm adları
(`SELECT SalesDocument …` → `salesdocument`); yerel tanımlayıcılar (`lhc_*`, `FOR ACTION entity~action`, `%param-Field`);
imza/yapı bileşeni `TYPE` hizası; **`CALL FUNCTION … EXPORTING p = x`** gibi parametrenin anahtar kelimeyle
aynı satırda olması (Pretty Printer satıra böler ⇒ dosya satır sayısı artar, `dosya:satır` yorum atıfları kayar).
Sözde yorum `"#…` statement'ın ilk satırında kalır.

**Sınır — ÖLÇÜLMEDİ:**
- `RUN`'ın **uzak** dalı (`SRCID` + hedef sistem, merkezi ATC): `RS_ABAP_PRETTY_PRINT_E` RFC'si çağrılır ve o
  dalda `exit` yoktur ⇒ birim başına birden çok bulgu mümkün olabilir; davranışı doğrulanmadı.
- "Yalnız ilk satırı düzelt → yeniden koş → sıradaki satır çıkar" canlı denenmedi; sonuç kaynak kodun
  zorunlu çıkarımıdır.
- Resmî SAP dokümantasyonunda bu iç davranış bulunamadı.

**Önceki vakalar (prior-art):** 2026-07/08'de bulgular ya muaf tutuldu ya da elle biçimlendirilerek
düşürüldü (bir turda 7/7); biri "yorum hizası mı?" diye nedensellik kanıtlanamadan bırakıldı — bu
mekanizma bilinmediği için. Fonksiyon grubu taramasında `TOP`/main'deki bulgular SAP'nin ürettiği iskelettir
(bizim kodumuz değil).
