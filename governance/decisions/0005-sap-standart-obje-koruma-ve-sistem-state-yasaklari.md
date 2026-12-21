---
adr: 0005
title: SAP Standart Obje Koruma + Sistem State Müdahale Yasakları
status: accepted
date: 2026-05-14
priority: KRİTİK — BYPASS EDİLEMEZ
deciders: <SAP_USER>
supersedes: —
superseded-by: —
---

# ADR 0005 — SAP Standart Obje Koruma + Sistem State Müdahale Yasakları

> ⛔ **Bu ADR'deki kurallar HİÇBİR şekilde bypass edilemez.** İstisna yok. Şüphe varsa kullanıcıya sor, kendi başına işlem yapma.

## Bağlam

AI agent'lar (Claude Code dahil) SAP ADT REST API üzerinden hızlıca obje yaratma/değiştirme/silme yapabiliyor. Bu güç, dikkatsiz kullanılırsa **SAP sisteminin temelini bozar**:

- Standart objeye dokunulması → SAP upgrade'lerde değişikliklerin kaybı, customizing çakışması, sistem destek dışı kalma
- Standart tablo verisine direkt insert/update/delete → tutarsız master/transactional data, business logic bypass
- Transport request manipülasyonu → upstream sistemlere yanlış değişiklik akışı, release karmaşası
- Package yaratma → namespace karmaşası, NTTDATA standardı bozulması

Bu kuralları **doküman olarak söylemek yetmez** (LESSONS_LEARNED #4); **kurallar her yerde, her oturumun en üstünde, en görünür yerde** olmalı.

## Karar — Kesin Yasaklar Listesi

### KATEGORİ A — SAP Standart Objelere Müdahale (müşteri ad alanında OLMAYAN TÜM objeler — tanım: A-EK)

**Operasyon türünden bağımsız YASAK:**

| # | Yasak |
|---|---|
| A1 | Standart **tablo** yaratma/değiştirme/silme (örn. LIKP, LIPS, VBAK, VBAP, VBPA, MARA, MARC, KNA1, KNVP, T100, vb.) |
| A2 | Standart tabloya **append struct** ekleme veya append struct alan değiştirme |
| A3 | Standart **struct/view/data element/domain** değiştirme veya alan ekleme |
| A4 | Standart **program/include/class/method/FM/BAdI/enhancement spot** değiştirme |
| A5 | Standart **function module** implementasyonunu değiştirme veya enhancement implementation yazma |
| A6 | Standart **BAdI**'nin **standart implementasyonunu** değiştirme/yazma = YASAK. *(Yeni **Z\* BAdI** implementasyonu serbesttir = izin verilir — bu satır YALNIZ standart impl'i kapsar; Z\* prefix + kendi enhancement implementation'ın.)* |
| A7 | Standart **customizing tablosu (T-tables)** değişiklik (örn. T001, T024, T077Y, vb.) |
| A8 | Standart **message class** değişikliği veya yeni mesaj ekleme |
| A9 | Standart **CDS view** veya **DDIC view** değiştirme |
| A10 | Standart **transaction code** değiştirme |
| A11 | Bu değişiklikleri yapan **script yazma veya çalıştırma** — script aracılığıyla bypass YASAK |
| A12 | Standarda eklenecek append struct, custom field ve bu alanın Z DTEL/domain adı **AI tarafından önerilmez, yaratılmaz ve uygulanmaz**. Kullanıcı SAP GUI'den belirler ve uygular, sonucu (field adı, DTEL adı, domain) AI'a bildirir. AI sadece bu sonucu Z'li objelerinde kullanır. Standarda eklenmeyen bağımsız Z DDIC için: A12-EK. |
| A13 | "Geçici", "test için", "bir kerelik" istisna **YASAK** — standart objeye dokunma kararı her zaman kullanıcının |

#### A12-EK — Bağımsız Z DDIC adı (2026-12-21, DEV_CORE Issue #486 ders #32 — kullanıcı onayı)

Standart bir objeye **eklenmeyen** müşteri ad alanındaki DDIC objesinin (domain, DTEL, yapı, tablo, tablo tipi, arama yardımı, kilit objesi, SE11 görünümü) **adını AI önerir — ama yalnız sistemden kontrol ettikten sonra**. Şartlar (hepsi, bu sırayla):

1. Önce yeniden kullanım aranır: aynı işi gören standart ya da mevcut Z DDIC objesi varsa yeni obje önerilmez (`standards/01-naming.md` reuse-first).
2. Ad, adlandırma standardına (`standards/01-naming.md`, paketin `.rules.md` öneki, uzunluk sınırları) uyar.
3. Her ad, kullanıcıya **sunulmadan ÖNCE** canlı sistemde aranır: `adt_search_objects` **tip süzgeçsiz** zorunludur (aynı adda başka tipte obje de **politika olarak** çakışma sayılır — SAP her tip çiftinde reddetmez, ör. `MATNR` hem DTEL hem domain), `adt_get` tamamlayıcıdır, tek başına yetmez; "ulaşılamadı" ya da belirsiz sonuç "yok" sayılmaz — o ad önerilmez, kullanıcıya "kontrol edilemedi" diye raporlanır. Varsa başka ad seçilip o da aranır. **Canlıda aranmamış ad önerilmez** — kontrol önerinin ön şartıdır, sonraki adımı değildir.
4. Adlar, canlı kontrol sonucuyla ("sistemde yok" kanıtı) birlikte liste hâlinde kullanıcıya sunulur; şart 1'de bulunan, yeniden kullanılacak mevcut obje de aynı listede onaya sunulur; **kullanıcının AÇIK onayı olmadan obje yaratılmaz**.

**Kapsam dışı (A12 aynen geçerli):** standart objeye eklenecek append alanı, append yapısı ve o alanın Z DTEL/domain'i — adını da objesini de kullanıcı belirler ve yaratır. Append alanının DTEL/domain'i kendisi Z objesi olsa da **bağımsız sayılmaz**: bir standart objeye eklenecek alan için yaratılıyorsa A12 uygulanır. Aynı şekilde **standart objeye eklenen her ek** — append yapısı, append arama yardımı, append görünüm, CDS extend (kapalı liste: DDIC/CDS ekleri; Z BAdI implementasyonu A6'ya tabidir) — ve onun Z alt objeleri bağımsız sayılmaz; A12 uygulanır (kullanıcı, 2026-09-24: *"standart hiçbir DDIC objesine veya programına ekleme, silme, değiştirme yapamaz; sadece okuyabilir"*). Standart objeler (DDIC, program, FM, sınıf, BAdI, CDS, mesaj sınıfı; enhancement dahil) yalnız okunur.

**Gerekçe:** Eski metin bağımsız Z DDIC adını da yasaklıyordu, ama fiilî çalışma biçimi "AI önerir, kullanıcı onaylar" idi (kullanıcı beyanı 2026-09-21 ve 2026-12-21). Yazılı kuralla uygulamanın ayrışması kuralı sessizce delinen bir metne çevirir. Korunan şeyler — ad çakışması, standart dışı ad, onaysız yaratma — 1–4 numaralı şartlarla korunur. Z obje **metinleri** (açıklama, 4 etiket, mesaj metni) bu eklentinin konusu değildir; onlar için kategori D ve ilgili standartlar geçerlidir.

#### A-EK — "Müşteri ad alanı" tanımı (2026-11-08, DEV_CORE Issue #397 — kullanıcı onayı)

Bu ADR'de **"Z'li obje"**, **"Z\* obje"** ve **"Z/Y ile başlayan"** ifadeleri aynı şeyi anlatır:
**müşteri ad alanındaki obje**. Müşteri ad alanı şunlardır:

1. **Z** ya da **Y** ile başlayan ad. Kilit nesnesinde (ENQU) SAP `E` öneki ister: **EZ… / EY…**.
2. Projenin `project.yaml` dosyasında **`customer_namespaces: ["/<NS>/"]`** ile bildirilmiş
   namespace ile başlayan ad (`/<NS>/<AD>`; namespace eğik çizgiler dahil en çok 10 karakter).
   Fonksiyon grubunda include `/<NS>/L<GRUP>…`, ana program `/<NS>/SAPL<GRUP>` adını taşır.

**Standart sayılanlar:** geri kalan her ad. SAP'nin kendi namespace'leri (`/SCWM/`, `/SAPAPO/`
gibi) **standarttır** ve bu kategorinin bütün yasakları onlar için geçerlidir. Bildirilmemiş
namespace de standart sayılır (fail-closed). Liste yoksa, boşsa ya da biçimi bozuksa yalnız
Z/Y geçerlidir.

**Kimin işi:**
- Namespace'i **SAP'ye kaydetmek** (SE03 / TRNSPACE kaydı, geliştirici ya da onarım lisans
  anahtarı girmek) **sistem state** değişikliğidir → **KATEGORİ C kapsamında**, AI yapmaz.
  Lisans anahtarı hiçbir dosyaya yazılmaz.
- `customer_namespaces` listesine bir namespace eklemek **kullanıcının beyanıdır**. AI listeye
  kendiliğinden namespace eklemez; eklemeden önce kullanıcıdan onay alır. Çekirdek hangi
  namespace'in SAP'ye ait olduğunu bilmez, bu yüzden yanlış bir bildirimi yakalayamaz.
  SAP namespace'ini listeye yazmak bu kategorinin ihlalidir.

**Uygulama (tek kaynak):** karar `scripts/utils/ad_politikasi.py` içindedir. MCP guardrail'i
(`mcp_servers/sap_adt/guardrails.py`) ve yazma yolundaki script'ler bu modülü çağırır; ad
kuralını kendi içlerinde yeniden yazmazlar.

### KATEGORİ B — Standart Tablo Verilerine Direkt Müdahale

| # | Yasak |
|---|---|
| B1 | Standart tablo'ya direkt **INSERT** (örn. `INSERT INTO VBAK VALUES ...`) |
| B2 | Standart tablo'ya direkt **UPDATE** (SAP standart fonksiyonu bypass eden) |
| B3 | Standart tablo'dan direkt **DELETE** veya **MODIFY** |
| B4 | SQL/ABAP üzerinden standart business logic'i bypass ederek veri yazma |
| B5 | **Z'li programda yazdığın ABAP kodunda** standart tabloya direkt INSERT/UPDATE/MODIFY/DELETE — kendi yazdığın Z* programı içinde olsa bile YASAK |
| B6 | Aşağıdaki **ZORUNLU akış** (released API→BAPI→RFC FM→BDC) tükendiyse direkt-SQL / business-logic-bypass **İCAT ETME** → kullanıcıdan manuel iste. *(BDC/RFC aramak "icat" DEĞİL — kanonik akışın parçası; "icat" = akış-dışı bypass çözüm.)* |

**ZORUNLU akış:** Önce **released API** ara — released RAP BO (EML, `I_*TP`), released BAPI ya da released OData API (`API_*_SRV`; released RAP BO'nun canlı teyitlerinden biri tutmazsa ve released BAPI yoksa, ya da uzak tüketimde — release edilmemiş BAPI'den ÖNCE); released RAP BO ancak canlı teyitleri geçerse (operasyon açık, alanlar yazılabilir) kullanılır. Yoksa SAP standart **BAPI** ara (`BAPI_*_CREATE`, `BAPI_*_CHANGE`), bulamazsan **RFC FM** ara (release edilmemiş resmi FM — RFC-enabled olmayan dahil; iç FM değil — tanım std/10 ADIM 4), bulamazsan **transaction (BDC)** ara, hâlâ bulamazsan kullanıcıdan manuel yapmasını iste. Asla direkt SQL yazma.
Ayrıntılı karar ağacı (bağlam/commit kuralı, adım başına canlı teyitler, profil ayarı, TS gerekçe tablosu): [`standards/10-standart-veriye-yazma-api-secimi.md`](../../standards/10-standart-veriye-yazma-api-secimi.md).
> **Revizyon 2026-09-25 (sahip kararı):** eski sıra *BAPI → RFC FM → BDC → manuel* released API/EML'i anmıyordu; SD modül paketi (SD-K3) ise onu BAPI'nin ÖNÜNE koyuyordu ve std/05 kendi içinde tutarsızdı (§2 sıra vermeden "released BAPI/EML", §6 eski sıra). Yasak GEVŞEMEDİ — değişen yalnız izinli yolların sırası.

### KATEGORİ C — Sistem State Yönetimi

| # | Yasak |
|---|---|
| C1 | **Transport request yaratma** (`/sap/bc/adt/cts/transportrequests` POST veya benzeri) |
| C2 | Var olan **transport request'i release etme** (CTS_API_RELEASE_REQUEST vb.) |
| C3 | **Package yaratma** — SE21/ADT POST ya da paket yaratan HERHANGİ bir script/tool çağrısı. *(Not: `scripts/create_package.py` 2026-08-01'de SİLİNDİ — tek işi bu yasak fiili yapmaktı; yokluğu kuralın parçasıdır, geri eklenmez.)* |
| C4 | **Username/lock** silme (kullanıcının enqueue lock'ları) |
| C5 | **System change option** değiştirme |

### KATEGORİ D — Z'li Obje Yaratırken/Değiştirirken Zorunlular

Z* (custom) objelerle — müşteri ad alanındaki her objeyle, namespace'li olanlar dahil (A-EK) — çalışırken **zorunlu davranışlar**:

| # | Zorunlu |
|---|---|
| D1 | SAP'ye **TR (Türkçe) login** ol — `sap-language=TR` (yoksa metinler boş kalır, downstream'de hatalar) |
| D2 | Obje'nin **deskripsiyonu/title'ı TR olarak DOLU** yarat |
| D3 | Tüm **label/heading/short/medium/long** field text'leri **TR olarak TAM** yaz (4 label) |
| D4 | Message class mesajları **TR olarak yaz** (selfexplanatory veya açıklamalı) |
| D5 | DTEL'in 4 field label'ı (short=10, medium=20, long=40, heading=55) **boş bırakılmaz** |
| D6 | CDS view'ın `@EndUserText.label` annotation'ı **TR olarak DOLU** |
| D7 | Class/method dokümantasyonu (varsa) TR |
| D8 | Activate ÖNCE doğrula: label'lar gerçekten kaydedildi mi? (REST GET ile kontrol) |

## Yapılması GEREKİYORSA Operatöre Sorma Protokolü

Bir geliştirme için yukarıdaki yasaklardan birini yapma ihtiyacı doğarsa:

1. **DURDUR** — Otomatik yapma
2. **AÇIKLA** — Neden gerekli? Hangi obje? Hangi alan?
3. **ÖNERİ SUN** — Alternatifler var mı? (Append yerine custom field, custom tablo, vb.)
4. **KULLANICIDAN İSTE** — "X yapmam gerekiyor çünkü Y, alternatif Z ama uygun değil. SAP GUI'den siz yapar mısınız?"
5. **SONUCU BEKLE** — Kullanıcı yapınca obje adını/değişiklik notunu sana iletir
6. **DEVAM ET** — Yeni durum üzerine kendi (Z'li) işine devam et

**AI HİÇBİR ŞEKİLDE** "küçük bir dokunuş, kullanıcı fark etmez" şeklinde standart objeye dokunmaz.

## Gerekçe

- **Standart objeler upgrade-safe** olmalı — değişiklik → upgrade sırasında kayıp veya çakışma
- **Standart verilerin business logic'i** vardır — bypass etmek tutarsızlık yaratır (numara aralıkları, status update'leri, accounting belgeleri)
- **TR not enforcement** olmadığı için unutuluyor — sistemde İngilizce/boş label'lar kalıyor, EUM (End User Maintenance) sırasında SAP "label yok" diyor, kullanıcı manuel girmek zorunda kalıyor
- **Transport/Package yaratma** projeye özel kararlar — AI her gördüğüne bir paket/TR açarsa karmaşa olur

## Sonuçlar

- ✅ AGENTS.md ve CLAUDE.md başına KESİN YASAKLAR bloğu eklenmeli (her oturum ilk gördüğü)
- ✅ README.md "Önemli Kurallar" bölümünde belirgin yer
- ✅ Session başlangıç teyidi template'ine "yasaklar aktif" satırı
- ✅ Bu ADR'ye AGENTS.md ve CLAUDE.md'den link
- ❌ Tek seferlik istisnaya kapı açan dil kullanılmaz ("genelde", "çoğunlukla", vb.)
- ❌ Validator/script bu yasakları otomatik enforce edemez (SAP-side detection gerekir) — sadece doküman + AI disiplini

## Enforcement

| Katman | Mekanizma |
|---|---|
| **Doküman** | AGENTS.md §0 (en üst), CLAUDE.md §0 (en üst), README.md |
| **Session loader** | Ekran teyidi template'inde "⛔ KESİN YASAKLAR aktif" satırı |
| **AI davranışı** | Trigger phrase yakalama (lessons-learned.md): "standart objeye dokunabilir misin", "tabloya alan ekle", vb. → STOP |
| **SAP-side (operatör)** | Standart objeler için SAP'de değişiklik yetkisi vermeme (RFC kullanıcısı) |

## İlgili

- [`../../AGENTS.md`](../../AGENTS.md) §0 — kesin yasaklar
- [`../../CLAUDE.core.md`](../../CLAUDE.core.md) §0 — session ilk yüklenen
- [`../../playbook/lessons-learned.md`](../../playbook/lessons-learned.md) — Pattern #5 (Trust without Verify) ile ilgili
- [`0003-layered-rule-architecture.md`](0003-layered-rule-architecture.md) — L1 katmanda yer
