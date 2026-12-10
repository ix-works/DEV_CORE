---
applies_to: [s4_private]
layer: L3
scope: project-wide
type: template
---
# Varyant servisi — backend referansı (RAP, S/4HANA)

Ortak kütüphanenin `library/src/<ns-yolu>/util/VaryantServisi.js`'i (kullananlar: `TablePersonalizer` düzen varyantı ·
`SecimVaryanti` seçim ekranı varyantı) ve kütüphanesiz gövdenin `app-bagimsiz/webapp/util/TablePersonalizer.js`'i
varyantları bir OData V2 servisinde saklar: düzen varyantı (kolon görünürlüğü + genişlik + sıra + kolon filtreleri +
toplam/ara toplam düzeni) ve seçim varyantı (seçim ekranı değerleri + dinamik tarih kuralı — std/03 §10.0.2 madde 6).
İki tür **aynı tabloda, farklı `ReportId` ile** durur; `config` sunucuda yorumlanmaz ⇒ seçim varyantı yeni backend
nesnesi gerektirmez. Bu klasör, o servisin **çalışan bir
kurulumundan alınmış** kaynak kopyasıdır (demo adlandırma `ZSD000_*`; B120 ile kişisel + **genel (paylaşılan)**
varyant kurallarını taşıyan son hâline tazelendi, 2026-11-30). Yeni bir sistemde objeler **kopyalanmaz**, bu dosyalar
referans alınarak o sistemin paketinde ve adlandırmasında yaratılır (ADR 0005-D: etiketler projenin
`master_language`'inde, tam).

| Dosya | Obje | Not |
|---|---|---|
| `ZSD000_T_UIVAR.tabl.abap` | şeffaf tablo | anahtar `variant_uuid` (`sysuuid_x16`); `config` = `abap.string(0)` (JSON düzen); `is_shared` (genel varyant) + `changed_by` |
| `ZSD000_I_UI_VARIANT.ddls.cds` | kök view entity | `where username = $session.user or is_shared = 'X'` ⇒ kullanıcı kendi varyantlarını + herkesin genel varyantlarını görür · `ChangedAt` ETag alanı (`@Semantics.systemDateTime.lastChangedAt`) · `IsOwner` yalnız gösterim (`case when username = $session.user`) |
| `ZSD000_I_UI_VARIANT.bdef` | managed BDEF | `numbering : managed` · `etag master ChangedAt` · `determination setAdmin on save` · üç doğrulama (aşağıda) · `mapping` |
| `ZSD000_C_UI_VARIANT.ddls.cds` + `.bdef` | projeksiyon | `use create/update/delete` |
| `ZCL_SD000_UI_VARIANT.clas.abap` + `.ccimp.abap` | davranış sınıfı | `setAdmin`: oluşturmada kullanıcı + zaman damgaları, güncellemede `ChangedBy`; `mt_done` koruması determinasyonun kendi `MODIFY`'ıyla yeniden tetiklenmesini keser · `valOwnerChange` · `valOwnerDelete` · `valNameUnique` |

### Sahiplik ve ad kuralları (sunucu tarafı — UI'a güvenilmez)

| Kural | Doğrulama | Davranış |
|---|---|---|
| Başkasının **özel** varyantına dokunulmaz | `valOwnerChange on save { create; update; }` | eski değer DB'den, yeni değer tampondan; sahip değilse hata |
| Başkasının **genel** varyantında yalnız `Config` değişir | aynı | ad / genel bayrağı / varsayılan / rapor değişirse hata ("Yalnız kaydeden … değiştirebilir") |
| Silme yalnız kaydeden | `valOwnerDelete on save { delete; }` | silinen satır tampondan okunamaz → sahip DB'den |
| Ad tekilliği (aynı `ReportId` içinde, harf duyarsız) | `valNameUnique on save { create; field VariantName, IsShared, ReportId; }` | özel ad: sahibin kendi özelleri + tüm genellerle; genel ad: o rapordaki TÜM varyantlarla çakışmaz. Ad anahtarı dil ayarından bağımsız (`to_upper` + `İıi → I`) |

Hatalar `reported` + `failed` ile döner (HTTP 400, gövdede ileti) — kütüphane iletiyi kullanıcıya gösterir.
**Varsayılan varyant** sunucuda değil tarayıcıda tutulur (kullanıcı başına, `<persoKey>_defVar`): genel varyantı
herkes kendine varsayılan yapabilir, başkasının satırını değiştirmeden.

## UI ile sözleşme

| UI tarafı (kütüphane `util/Config.js` → `VARYANT_SERVISI`; kütüphanesiz gövdede `app-bagimsiz` `util/Config.js` → `VARIANT`) | Backend |
|---|---|
| `serviceUrl` = `/sap/opu/odata/sap/<SRVB_ADI>/` | servis bağlaması (OData V2, UI) |
| `entitySet` = `/<C_VIEW_ADI>` | projeksiyon view adı |
| `nameMaxLen` = `14` | `variant_name` tipi `variant` (CHAR 14) |
| okuma süzgeci `ReportId eq <persoKey>` (düzen) · `ReportId eq <seçim varyantı kimliği>` (seçim; düzen kimliğinden harf duyarsız karşılaştırmada FARKLI, BÜYÜK harf) | `report` alanı (`programm`, CHAR 40). Kaynak kurulumun `$metadata`'sında `ReportId` `MaxLength 40` + `sap:display-format="UpperCase"`; mevcut düzen kayıtları büyük harfle saklı ⇒ seçim varyantı kimliği baştan büyük harf yazılır |
| `config` (düzen ya da seçim JSON'u; seçimde `{"v":1,"sel":{…},"dyn":{…}}`) | `config` (`abap.string(0)`; OData `Edm.String`, `MaxLength` yok — sunucu tarafı fiili boyut sınırı ÖLÇÜLMEDİ) |

## Backend sürüm sınırı

Bu kaynaklar iki sözdizimine dayanır: **CDS view entity** (`define root view entity … as select from`, I-katmanı)
ve **BDEF strict modu** (`strict ( 2 );`, iki BDEF'in 2. satırı). İkisi de her S/4HANA sürümünde YOKTUR.

| Backend | Durum | Kanıt |
|---|---|---|
| S/4HANA 2025 | kaynaklar bu sözdizimiyle çalışan bir kurulumdan alındı | bu klasörün alındığı kurulum (§ilk paragraf) |
| S/4HANA 1909 (`SAP_BASIS 754`) | **derlenmez** — `define view entity … as select from` → `Keyword ENTITY not allowed` · `strict ( 2 );` → `Unexpected character "2"`, `strict;` → `"internal \| with" expected` | ADT checkrun, kaydetmeden inline içerik (DEV_CORE Issue #384, 2026-11-02). ⚠ Ölçüm **vekil objelerde**: DDL `root`'suz bir view entity (`as select from t000`), `strict` sistemdeki bir **unmanaged** BDEF'te — şablonun kendi I-DDL'i, managed I-BDEF'i ve `projection;` C-BDEF'i denenmedi |
| 2020 – 2023 | **ÖLÇÜLMEDİ** — hangi sürümde view entity ve `strict ( 2 )` geldiği burada doğrulanmadı | — |

**1909 uyarlaması (ölçülen: reddedilen biçimler + C-projeksiyonunun kabulü; uyarlanmış kaynakların kendisi ve
uçtan uca kurulum ÖLÇÜLMEDİ):**
- I-katmanı: klasik DDIC tabanlı görünüm — `@AbapCatalog.sqlViewName: '<SQL_GORUNUM_ADI>'` +
  `@AbapCatalog.preserveKey: true` + `define root view <AD> as select from …` (`preserveKey` yoksa
  checkrun `"@AbapCatalog.preserveKey: true" missing for entity in BO structure` verir).
- C-katmanı: `define root view entity … as projection on …` **aynen kalır** (1909'da kabul edildi;
  `define root view … as projection on` ise `Keyword ENTITY expected` ile reddedildi).
- İki BDEF'ten `strict ( 2 );` satırı çıkarılır.
- 1909'da **ÖLÇÜLMEDİ:** managed ve `projection;` BDEF'te `strict` reddi (yalnız unmanaged'da ölçüldü) ·
  `preserveKey`'li I-DDL ile `strict`'siz iki BDEF'in temiz derlenmesi · `numbering : managed`,
  `determination … on save`, `authorization master ( global )`, `use create/update/delete` · SRVD/SRVB + OData V2 bağlama.

## Doğrulanmamış kısımlar

- **Servis tanımı (SRVD) ve servis bağlaması (SRVB) bu klasörde YOK** — kaynağı alınan kurulumun deposunda
  da bulunmuyordu. Tanım: projeksiyon entity'sini açığa çıkaran tek satırlık bir SRVD + OData V2 UI bağlaması.
  Adlar ve yayınlama adımı **DOĞRULANMADI**; yaratırken `playbook/` altındaki RAP servis reçetesine bakılır.
- **ECC / UI5 1.71:** RAP ve CDS view entity S/4HANA ister (sürüm sınırı: yukarıdaki §Backend sürüm sınırı —
  1909'da kaynaklar uyarlamasız derlenmez). 1.71 UI'ı ECC üzerinde koşuyorsa varyant servisi
  başka yolla (ör. SEGW) kurulmalıdır — bu yol **DOĞRULANMADI**.
- **Servis yokken davranış iki gövdede FARKLIDIR:** ortak kütüphane (`VaryantServisi` üzerinden hem düzen hem seçim
  varyantı) varyant işlemlerini kapatır ve iletiyle söyler (`var.err.noService`) — tarayıcıya sessiz yedek YOKTUR. Kütüphanesiz gövde
  (`app-bagimsiz/`) açılışta `Log.warning` yazar ve varyantları tarayıcının `localStorage`'ında tutar (cihaza özel).
- **Genel varyant kurallarında ölçülen / ölçülmeyen:** kaynakların alındığı kurulumda canlı ölçülen = ad tekilliği
  (harf duyarsız; aynı ad ikinci kez 400 + ileti) · görünürlük süzgeci (başkasının özel varyantı görünmez) · ETag.
  **Sahip OLMAYAN ikinci gerçek kullanıcıyla** değiştirme/silme senaryoları orada **ÖLÇÜLMEDİ** (ikinci test
  kullanıcısı yoktu; kullanıcı testine bırakıldı) ⇒ yeni sistemde kurulum sırasında iki kullanıcıyla denenir.
- **ETag:** I-BDEF `etag master ChangedAt` taşır, projeksiyon BDEF'inde `use etag` **YOKTUR** ⇒ servisin `$metadata`'sında
  `ConcurrencyMode` yok, eşzamanlı güncellemede son kaydeden geçer. Kütüphanenin 412/428 dalı yalnız projeksiyonda
  `use etag` açılırsa çalışır (kaynak kurulumda kapalı bırakıldı).
