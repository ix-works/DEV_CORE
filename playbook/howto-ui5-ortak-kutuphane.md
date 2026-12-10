---
applies_to: [s4_private]
---
# How-To: Rapor ekranını projenin ORTAK EKRAN KÜTÜPHANESİNE bağla (varyant + seçim varyantı + kolon filtresi + toplam / ara toplam)

> **Kural (NE / NEDEN / KAPSAM / sürüm tabanı):** [`standards/03-coding-ui-fiori.md`](../standards/03-coding-ui-fiori.md) §10.0.2 — burada tekrar
> edilmez. Bu dosya **nasıl** yapılacağını anlatır: kütüphane yoksa kurulum, tüketim, uygulamaya özel farklar, yayın
> sırası, geri dönüş ve tuzaklar. Şablon: [`templates/ui5-freestyle/`](templates/ui5-freestyle/README.md) `library/` (kütüphane) +
> `app/` (tüketici rapor) + `backend-referans/` (varyant servisi).
>
> **Neden ayrı dosya (ui-freestyle-odata-v2.md'ye bölüm değil):** o dosya HER freestyle uygulamanın PRE-FLIGHT'ıdır
> (işlem ekranları dahil); kütüphanenin yaşam döngüsü (kurulum · sürüm · yayın sırası · geri dönüş) yalnız rapor
> ekranlarını ve kütüphaneye dokunan işi ilgilendirir, kendi tetikleyicisi vardır. PRE-FLIGHT buraya tek satırla bağlanır.

**prior-art:** çekirdekte kütüphane yalnız araç zinciri olarak vardı (`templates/ui5-freestyle/library/` yapılandırması —
B113; kütüphane FE denetimleri — B114); kurulum/tüketim/yayın reçetesi YOKTU (aranan: `playbook/` · `standards/` ·
`claude/rules/` · memory-seed, 2026-11-30). Kaynak: çalışan bir kurulumun kütüphane TS'i (yayın · geri dönüş · yerel servis ölçümleri).

**Ne zaman:** yeni rapor (seçim → grid liste) ekranı kurulurken · rapora tutar/miktar kolonu eklenirken · mevcut
rapora toplam eklenirken · rapor kütüphaneye taşınırken · rapora seçim varyantı bağlanırken ya da seçim varyantlı rapora seçim alanı
eklenirken (§3.3) · rapor FS taslağı yazılırken · kütüphanenin kendisi değiştirilirken (§5).

## 0. Önce sürüm ve ekran türü

| Soru | Cevap → |
|---|---|
| Ekran **işlem ekranı** mı (giriş / onay / değişiklik)? Ölçüt: std/03 §10.0.2 KAPSAM | bu reçete UYGULANMAZ (kullanıcı kararı) → `app-bagimsiz/` |
| Backend UI5 (`/sap/public/bc/ui5_ui5/resources/sap-ui-version.json` → `version`) ≥ 1.120 mi? | evet → §1 · hayır → `app-bagimsiz/` + **FS'te toplam, varyant ve seçim varyantı için gerekçeli karar** (1.114.10'da `Lib.getResourceBundleFor` yok, 1.115–1.119 CDN'de yok; < 1.114 `sap/ui/core/Lib` yok) |

## 1. Projede kütüphane var mı? (sıfır kurulum vakası)

```
rg --files -g "**/ui/*/src/**/.library" <source_root>     # Windows'ta core/ junction'ı değil, PROJE kökünde ara
```

- **Bir sonuç** → o kütüphaneyi kullan: kimliği `.library` `<name>`'den, BSP adı `ui5-deploy.yaml`
  `app.name`'den, sürümü `util/Surum.js` `SURUM`'dan oku. **Şablon `app/`'ı kopyalayacaksan önce** kütüphanede
  `util/SecimVaryanti.js` · `util/TarihKurali.js` · `util/VaryantServisi.js` var mı bak — yoksa kütüphane şablondan
  eskidir (seçim varyantı şablon kütüphanesine 1.1.0 ile geldi) ve kopyalanan app açılışta `SecimVaryanti`'yi yükleyemez
  (modül isteği 404): önce modülleri §5 madde 3'e göre kütüphaneye ekle ve kütüphaneyi yayınla, sonra §3. Varsa §3'e geç.
- **Sonuç yok** → §2 (kurulum). Kopya util ile "şimdilik" rapor yazılmaz (std/03 §10.0.2 madde 2).
- **Birden fazla** → DUR, kullanıcıya sor (projede tek ortak kütüphane beklenir; hangisinin kanonik olduğu iş kararıdır).

## 2. Kurulum — projede kütüphane yoksa (ilk kez; yalnız backend UI5 ≥ 1.120 — §0)

1. **Yer:** ortak paketin ui-root'u altında tek başına dizin — `<source_root>/<MODÜL>/<ORTAK_PAKET>/ui/ui_lib/`.
   `templates/ui5-freestyle/library/` içeriğini buraya kopyala (kaynak `src/<ns-yolu>/` altında; `webapp/` YOK).
2. **Kimlik** (projede bir kez, sonra değişmez): `com.example.sd.reuse` → projenin kütüphane ns'i (noktalı + eğik
   çizgili iki biçim, `src/` dizin yolu dahil); `Example Company` → kurum adı. Kimlik altı yerde aynı olmalı:
   `.library` `<name>` · `library.js` `name` · `src/` yolu · `ui5.yaml` + `ui5-deploy.yaml` `metadata.name` ·
   `package.json` `name` (şablon testi K1 bunu ölçer).
3. **Varyant servisi:** `backend-referans/README.md`'deki objeler bu sistemde yoksa önce onlar (tablo → I/C CDS →
   BDEF → davranış sınıfı → SRVD/SRVB OData V2). Adlar `util/Config.js` `VARYANT_SERVISI`'ne (`serviceUrl` ·
   `entitySet` · `nameMaxLen`). Servis kurulmadan kütüphane varyant işlemlerini kapatır ve iletiyle söyler —
   tarayıcıya yedek YOK. ⛔ SAP objelerini kullanıcının verdiği paket/transport'ta yarat (ADR 0005-C/D).
4. **Build:** `npm run build` (= `ui5 build --config=ui5.yaml --include-task generateResourcesJson --output-style Flat --clean-dest --dest dist`).
   Flat + `resources.json` + `library-preload.js` kökte olmalı (deploy_ui Flat olmayan dist'i koşturmaz).
5. **Yayın:** `ui5-deploy.yaml` yer tutucuları (`<BSP_ADI>` · `<SAP_PAKET>` · `<TRANSPORT_NO>` · host) — BSP adı,
   paket ve **transport kullanıcıdan** alınır (ADR 0005-C: AI transport yaratmaz). Komut yalnız
   `python core/scripts/deploy_ui.py --app ui_lib --ui-root <ORTAK_PAKET_UI_KOKU>` (std/03 §2.4.1).
6. **Canlı doğrulama:** `deploy_ui` `library-preload.js` canlı = dist ölçümü · `GET /sap/bc/ui5_ui5/sap/<bsp-küçük>/library-preload.js`
   200 · `/UI5/APPIDX` (ya da `ui5_app_info_json`) kütüphane satırında token + güncelleme zamanı deploy anına geçti.
7. **Etiket:** `git tag ui-lib-<SURUM>` (geri dönüşün dayanağı, §5).

## 3. Tüketim — rapor uygulaması

`templates/ui5-freestyle/app/`'i `ui/<uygulama>/`'ya kopyala (**`surum/` parçası UYGULANMAZ** — `app/` kendi
`index.html`'ini ve 1.120 parçasının bayt kopyası `util/SurumParca.js`'i taşır). Yer tutucular: uygulama ns'i ·
kütüphane ns'i (§1'de okunan GERÇEK kimlik) · `<KUTUPHANE_BSP_KUCUK>` · `<KUTUPHANE_DIZINI_GORELI>` (şablon README §2).

### 3.1 Toplanan kolonları işaretle (yöntem A)

`List.controller.js` → `TOPLANAN` tablosu: `<ölçü kolonu key> → <birim kolonu key>` ya da `"-"`.

| Kolon türü | `sum` değeri | Örnek |
|---|---|---|
| Tutar | para birimi kolonunun key'i | `NetAmount: "Currency"` |
| Miktar | ölçü birimi kolonunun key'i | `OrderQuantity: "OrderQuantityUnit"` |
| Birimsiz sayı (adet, kalem sayısı) | `"-"` (birimsiz aile) | `ItemCount: "-"` |
| Birim kolonunun kendisi | işaretlenmez (toplanmaz) | `Currency` |

- **Farklı birimler ayrı Σ satırı alır** (aile × birim); birim kolonu gridde görünmüyorsa da gruplama yapılır — birim
  kolonu `columnsMeta`'da olmalıdır (gizli olabilir).
- **Birimi boş satır:** varsayılan ayrı "birimsiz" Σ alır. Hiç toplanmasın isteniyorsa `ToplamYoneticisi`'ne
  `birimsizAtla: true`.
- **Yalnız istemcide toplanabilen ölçü** (sunucu toplamı sorgulanamayan, ör. hesaplanmış adet): kolon meta'sına
  `istemci: true` — JSON modunda toplanır, panel modunda sorgulanmaz, panel altında not görünür.
- **Ara toplam kırılımına uygun olmayan kolon** (hücresi metin taşımayan, ör. ikon/grafik): `araToplamYok: true`.
- **Tam sayı kolonu:** `int: true` (kolon filtresi kesirli değeri reddeder).
- **Hücre biçimi:** tutar hücresi para birimine bağlanır — `parts: [{ path: '<tutar>' }, { path: '<para birimi>' }]` +
  `type: 'Currency'` (view `core:require` `Currency: 'sap/ui/model/type/Currency'`) + `formatOptions: { showMeasure: false }`
  (para birimi kendi kolonunda). Kısıtsız `Decimal` tutarda sondaki sıfırı düşürür (`"12.50"` → `12,5`; JPY gibi
  ondalıksız para biriminde Currency `1.250` verir — UI5 1.120.50'de ölçüldü, 2026-12-05). Miktar hücresi kısıtsız
  `type: 'Decimal'` kalır (`"14.000"` → `14`, FE-35). Σ satırı para birimini de taşır ⇒ aynı hane.
- **Toplam yok kararı** (tutar/miktar kolonu yok ya da FS gerekçesi): `TOPLANAN`'ı boşalt, view'dan Toplam düğmesini,
  controller'dan `ToplamYoneticisi`/`ToplamMenusu`'nu kaldır; `rows` bağlamasını view'a geri yaz. Varyant + kolon
  filtresi + Excel kütüphaneden kalır. **Satır modu da değişir** — grid artık toplamsızdır ve std/03 §2.6
  (`rowmodes.Auto` satırı) ≥ 1.119 backend'de toplamsız grid'de `visibleRowCountMode`'u yasaklar: view'dan
  `visibleRowCountMode="Auto"` + `minAutoRowCount`'u kaldır, `List.controller.js` `onInit`'te
  `SurumParca.satirModu(oTable, <en az satır>)` çağır (`app/`'in `util/SurumParca.js`'i 1.120 parçasının kopyasıdır,
  `rowMode` + `rowmodes.Auto` kurar) ve oradaki "satirModu BURADA ÇAĞRILMAZ" yorumunu sil (o yorum Toplam'lı grid içindir).
- **Yöntem B (gerekçeli istisna):** `ToplamYoneticisi`'ne `panelTable` + `panelModel` (`tot` OData modeli) +
  `panelEntity` (sunucu toplam entity set'i) verilir; satır sayısı `Config.TOPLAM_TAVAN`'ı aşınca da toplam panelde
  gösterilir. Panel entity'si backend'de ayrıca tasarlanır (toplam CDS'i) — FS'te gerekçe yazılı olmadan kurulmaz.

### 3.2 Sözleşme (şablonda hazır — silme)

manifest `sap.ui5.dependencies.libs["<kütüphane>"] = {}` (**`lazy` verme**: kütüphane yüklenmeden ekran açılmamalı)
+ `ortak` ResourceModel · index.html resource-root · `ui5.yaml` servestatic + `package.json` `build-lib` · yaşam
döngüsü (`onInit` kurulum sırası, rota girişinde `baslat()`, başka rotada `durdur()`, `onExit` destroy) ·
`rowsUpdated=".onUpdateFinished"` → `rowsGuncellendi()` · Σ satırında gezinme yok (`_rt`) · Excel "Uygulanan Filtre"
sayfası `List.controller` `_secimFiltreleri`'nden gelir: seçim alanlarının token'ları + tarih aralığı (iki sınır doluysa,
`_buildFilters` ile aynı gün; seçim ekranına alan eklersen buraya da ekle). Ayrıntı: şablon README §8.

### 3.3 Seçim varyantı (std/03 §10.0.2 madde 6 — raporda zorunlu)

Şablon `app/` bağlantıyı hazır taşır; kopyadan sonra yalnız şu üçü rapora göre yazılır:

1. **Kimlik:** `util/Config.js` `SECIM_KIMLIGI` — **BÜYÜK harf**, ≤ 40, düzen `PERSO_KEY`'inden **harf duyarsız karşılaştırmada** FARKLI (sunucu büyük harf saklar: `<önek>_list` ile
   `<ÖNEK>_LIST` aynı kimliktir; öneri
   `<PERSO_KEY öneki>SEL`). Aynı kimlik iki varyant türünü tek listeye karıştırır. Büyük harf: servisin `ReportId`
   alanı büyük harf biçimlidir (kaynak kurulum `$metadata`: `sap:display-format="UpperCase"`); düzen kimlikleri
   istemciden karışık harfle gidip sunucuda büyük saklanıyor — seçim kimliği bu çeviriye dayanmaz, baştan büyük
   yazılır (kaynak kurulum kararı). Küçük harfli kimlikle okuma süzgecinin davranışı ÖLÇÜLMEDİ.
2. **Ekran durumu (`Filter.controller.js`):** `_secimAl` seçim ekranının her alanını düz JSON'a çevirir (MultiInput →
   `SecimVaryanti.tokenDizisi(oMI)`, değer **kontrolden** okunur; tarih → `{from, to}`) · `_secimUygula` aynı anahtarları
   geri kurar (`SecimVaryanti.tokenKur(oMI, dizi, keyField)` + model ile kontrolü birlikte yaz + VH alanında
   `setValueState("None")`, FE-34) ve tanımadığı anahtarları döndürür (kullanıcıya "uygulanmadı" iletisi) ·
   `_secimKirliMi` (**verilmesi ZORUNLU** — kütüphanede isteğe bağlı; verilmezse ★ Enter'lanmamış yazıyı sessizce siler)
   Enter'lanmamış yazı var mı (MultiInput DOM değeri ya da tarih kutusunun metni `getValue()`'dan farklı).
   Seçim ekranına alan eklersen üçüne de ekle (Excel "Uygulanan Filtre" sayfası gibi — §3.2).
3. **Tarih alanları:** `tarihAlanlari: [{ ad, tur: "aralik", etiket }]` — dinamik kural (Bugün … Son N gün) alacak
   her tarih aralığı. Şablon kütüphanesi yalnız `"aralik"` türünü kodlar (tek tarih / dönem alanı: kütüphaneye geriye
   uyumlu tür eklenir — §5). Tür kümesi kütüphane sürümüyle genişleyebilir: projedeki kütüphanenin `SecimVaryanti`
   başlığındaki tür listesine bak.

Değişmezler (şablonda hazır — silme): `onInit` sonunda `new SecimVaryanti({...})` (`kirliMi` dahil) + `baslat()` (★ varsa yalnız
DOLDURUR — `_secimUygula` liste isteği atmaz, `navTo` yapmaz) · başlık düğmesi `press=".onSecimVaryanti"` → `ac()` ·
etiket `{sv>/etiket}` · Temizle → `standart()` · `onExit` → `destroy()`. Şablon testi bunları A11'de, tarih kurallarını
T1'de (gerçek kodla, yaz saati dahil) ölçer.

## 4. Uygulamaya özel farklar — seçenek ve kanca, KOPYA DEĞİL

Kütüphane kodunu uygulamaya kopyalayıp değiştirmek yasaktır (std/03 §10.0.2 madde 1). Fark şu yüzeylerden verilir;
yüzey yoksa **kütüphaneye geriye uyumlu yeni seçenek** eklenir (§5 kuralları), tüketicide yama yapılmaz.

| İhtiyaç | Yüzey |
|---|---|
| Başlangıçta gizli kolon | `TablePersonalizer` `defaultHidden: [key]` |
| Kolon filtresi değişince kendi yeniden bağlaman | `onColumnFilterChange(sProp, oFilter|null)` → `true` dönerse kütüphane süzmeyi atlar |
| İÇERİR filtresini kod listesine genişletme | kolon meta `filterExpand(sTerim) → string[]` |
| Excel: ondalık hane · boolean metni · yığılı hücreyi ayrık kolona açma · başlık eki | kolon meta `scale` · `type: "boolean"` + `boolMetin` · `excel: [...]` · `etiketEki` |
| Varyant servisini bu raporda ezmek | `variantService: { serviceUrl, entitySet, nameMaxLen }` (alan alan) · seçim varyantında `SecimVaryanti` `varyantServisi: {…}` |
| Veri OData entity set'i değil, bellekteki dizi (function import çıktısı) | `ToplamYoneticisi` `kaynak: function(): Array` (+ adlı modelde `modelAdi`) — **istemci kipi**, aşağıdaki harf tuzağına bak |
| Yol çalışma anında değişiyor | `entityPath: function(): string` + değişince `baslat()` |
| Gösterilen satır kümesi değişince kendi alanını sıfırlama | `onDegisti()` |
| Liste okuma hatasının iletisini uygulama verecek | `onListeHatasi()` (yöneticinin toast'ı geri çekilir) |

## 5. Yayın sırası · regresyon · geri dönüş

1. **Kütüphane ÖNCE:** `util/Surum.js` `SURUM` artır (+ `.library` · `library.js` · `package.json` aynı değer) →
   Flat build → `deploy_ui.py` → canlı `library-preload.js` = dist → `/UI5/APPIDX` token deploy anına geçti.
   **Tüketiciyi yeniden yayınlamak token için GEREKMEZ** (ölçüldü: token kütüphane deploy'unda değişir, tüketicinin
   app-index ipucu yeni token'a geçer); tüketici yalnız kendi kodu değiştiyse yayınlanır.
2. **Taşıma (PRD):** önce kütüphane (BSP + SICF), sonra tüketiciler — kütüphane index'e girmeden tüketici açılmaz.
3. **Değişiklik kuralları:** geriye uyumlu (yeni `opts` anahtarı / yeni metot serbest; mevcut seçenek silinmez,
   anlamı değişmez — kırıcı gerekiyorsa yeni modül adı) · her yayında `SURUM` artar · **metin değişikliği de
   değişikliktir** (tek yerden bütün raporlara gider). **Mevcut bir kütüphaneye yeni modül** (ör. seçim varyantı:
   `SecimVaryanti` + `TarihKurali`, varyant kodunun `VaryantServisi` + `VaryantPenceresi`'ne ayrılması) aynı kurallarla
   gelir: `SURUM` artar, kütüphane önce yayınlanır, yeni modüle bağlanan tüketicinin manifest'inde kütüphane satırına
   `"minVersion": "<SURUM>"` yazılır (kaynak kurulumda yapıldı — bağımlılığın belgesi; sürümü tutmayan kütüphanede
   UI5'in davranışı ÖLÇÜLMEDİ). Ortak modülü bölen refaktör tüm tüketicileri etkiler ⇒ adım 4'teki regresyon
   listesi refaktörden önce ve sonra ağ iziyle karşılaştırılır (kaynak kurulumda 4 ekran, fark 0).
4. **Regresyon listesi** (her kütüphane yayınından önce, kimlikli yerel sunucuda): ilk iki tüketici (pilot) + her
   ekran türünden bir rapor (OData kipi · `kaynak` kipi · panel/B kullanan · çok birimli tutar). Her birinde: varyant
   kaydet/yükle/genel yap · kolon filtresi penceresi · Toplam aç/kapat + ara toplam + GT kaydırmadan görünür · Excel ·
   seçim varyantı bağlı raporda: kaydet (sabit + dinamik tarih) → ★ yap → yeniden aç → ekran dolu, liste isteği YOK
   (ağ sekmesi) · Temizle → "(Standart)".
5. **Geri dönüş:** `git restore --source=ui-lib-<eski SURUM> -- <kütüphane>/src` → aynı yayın adımları (eski sürümü
   yeniden yayınla). Ölçüldü: geri yayın canlı `SURUM`'u eski değere döndürür, **token eski değere DÖNMEZ (yeni
   token)** ⇒ tarayıcı bayat önbelleği sunmaz. Tüketici yeni bir seçeneğe bağlandıysa kütüphaneyle birlikte geri alınır.

## 6. Tuzaklar (ölçülmüş)

### 6.1 Toplam'lı grid'de `rowMode` — GT satırı kaybolur

```xml
<!-- YANLIŞ (Toplam'lı grid) — UI5 1.120.23: fixedBottomRowCount yok sayılır, GT satırı yalnız kaydırınca görünür -->
<table:Table id="listTable" rowsUpdated=".onUpdateFinished">
  <table:rowMode><rowmodes:Auto minRowCount="10"/></table:rowMode>
  ...
<!-- controller'da da aynı etki: SurumParca.satirModu(oTable, 10)  (1.120 parçası rowMode kurar) -->

<!-- DOĞRU -->
<table:Table id="listTable" visibleRowCountMode="Auto" minAutoRowCount="10" rowsUpdated=".onUpdateFinished">
```

`visibleRowCountMode` 1.119'da deprecated'dır ama 1.120'de çalışır. **Hangisi nerede:** kütüphaneyi tüketen
Toplam'lı grid → `visibleRowCountMode="Auto"`; toplamsız grid (kütüphanesiz gövde ya da kütüphaneli raporda "toplam
yok" kararı, §3.1) → `SurumParca.satirModu` (1.120 hattında `rowMode`, std/03 §2.6). Şablon testi A7 bunu `app/` için
zorlar. **Geçerlilik:** kütüphaneli (≥ 1.120) her Toplam'lı grid'de; gerekçe 1.120.23'te ölçüldü — sonraki sürümde
`rowMode` davranışı ölçülüp §8'e işlenene kadar geçerli (std/03 §10.0.2 madde 5).

### 6.2 Kütüphane yayını görünmüyor — önbellek / app-index token

Tarayıcı kütüphaneyi app-index token'lı URL'den önbellekler. Yayından sonra eski davranış görülüyorsa önce
`/UI5/APPIDX` satırındaki token ve güncelleme zamanının deploy anına geçtiğini ölç; geçmediyse sorun yayındadır
(tüketici yeniden yayını çözüm değildir). Yerelde: `servestatic` yerel `dist`'i sunar — kütüphane kodu değiştiyse
önce `npm run build-lib`, sonra tarayıcıyı yenile (`dist` gitignore'lu, her makinede ayrı build). Canlı kütüphaneyle
kıyas için servestatic satırı geçici yorumlanır.

### 6.3 Harf duyarlılığı KİPE bağlı

| Kip | Süzgeç nerede | Harf |
|---|---|---|
| `entityPath` (OData) | sunucuda (`$filter`) | **Eşittir harfe DUYARLI** (backend EQ); İçerir için şablonun harf varyantları |
| `kaynak` (bellekteki dizi) | istemcide | **duyarsız** (Türkçe `i → İ` / `ı → I` eşlemesiyle) |

Aynı kolon iki kipte farklı sonuç verebilir — ölçerken tek değişken (kipi sabit tut), kullanıcı testinde iki kipten
birer rapor dene.

### 6.4 Varyant adı çakışması — sahip kuralı (sunucuda)

Ad tekilliği aynı rapor kimliği (`ReportId` = `persoKey`) içinde, harf duyarsız: **özel** ad, sahibin kendi özel
varyantları + tüm genel varyantlarla; **genel** ad, o rapordaki TÜM varyantlarla (kimin olursa olsun) çakışmaz —
başkasının özel varyantıyla çakışan genel ad "başka kullanıcıda var" iletisiyle reddedilir (ad görünmese de).
Başkasının genel varyantında yalnız düzen (`Config`) değişir; ad / genel bayrağı / silme yalnız kaydedendedir. Ad
büyük harfle saklanır, uzunluk `nameMaxLen` (şablon tablosunda 14). **Varsayılan varyant tarayıcıdadır**
(`<persoKey>_defVar`) — iki kullanıcının aynı genel varyantı varsayılan yapması çakışma değildir. Ret HTTP 400 +
ileti olarak gelir; kütüphane iletiyi gösterir (backend-referans README §Sahiplik). Tekillik `ReportId` başına
olduğundan seçim varyantının adı aynı raporun düzen varyantı adıyla çakışmaz (ayrı kimlik — §3.3; kod okuması,
canlıda ÖLÇÜLMEDİ); seçim varyantının ★'ı da ayrı anahtardadır (`<SECIM_KIMLIGI>_defVar`).

### 6.5 Yerel sunucu

`servestatic` bloğu proxy bloğundan **sonra** yazılır ve `beforeMiddleware: fiori-tools-proxy` alır (önce yazılınca
sunucu başlamadı — gözlem). `ui5-mock.yaml`'da proxy yoktur ⇒ `afterMiddleware: compression`. Blok build'e ve
`ui5-deploy.yaml`'a girmez. Tarayıcı turu kimlikli sunucuda (std/03 §2.4.3).

### 6.6 Kalkan seçenekler

`bundle` / `itemsPath` kütüphanede yok sayılır (metinler kütüphane bundle'ından) — tüketici satırı uyarı üretir,
silinir. Tüketici kendi i18n'ine kütüphane anahtarlarını (`var.*` · `sv.*` · `kfp.*` · `tot.*` · `exp.*`) kopyalamaz.

## 7. FS taslağına yazılacak üç karar

```
Toplam / ara toplam: A (grid içi) | B (panel) — gerekçe: … | yok — gerekçe: …
  Toplanan kolonlar: <kolon> → <birim kolonu> ; <kolon> → birimsiz ; …
Varyant: mekanizma = projenin ortak kütüphanesi (kişisel + genel) — rapor kimliği (persoKey/ReportId): <ANAHTAR>
Seçim varyantı: mekanizma = projenin ortak kütüphanesi (SecimVaryanti; kişisel + genel) — seçim varyantı kimliği
  (ReportId, persoKey'den harf duyarsız farklı, BÜYÜK harf): <ANAHTAR>SEL — dinamik tarih kuralı: <tarih alanı> | yok
```

Kütüphanesiz gövde seçildiyse (sürüm < 1.120) aynı üç satır **gerekçesiyle** yazılır (ör. "toplam yok — backend
1.71, kütüphane yüklenemez; kullanıcı onayı …"); varyant satırında mekanizma kullanılan alternatiftir:

```
Varyant: mekanizma = uygulamanın kendi varyant penceresi (kişisel + genel) — gerekçe: backend <sürüm>, kütüphane
  yüklenemez — rapor kimliği (persoKey/ReportId): <ANAHTAR>
Seçim varyantı: yok — gerekçe: backend <sürüm>, kütüphane yüklenemez; kütüphanesiz şablon seçim varyantı taşımaz
  (ya da kullanılan alternatif + gerekçe)
```

Mevcut kopya util'li raporun taşınmayan revizyonunda (rapora tutar/miktar kolonu ekleniyor; kütüphaneye taşıma ayrı
iştir — std/03 §10.0.2 KAPSAM) üç satır yine yazılır — toplam kütüphane bağı olmadan gelmediği için toplam satırı "yok" + gerekçedir; varyant satırında mekanizma uygulamanın mevcut varyant mekanizmasıdır; seçim varyantı da taşımayla gelir:

```
Varyant: mekanizma = uygulamanın mevcut varyant penceresi (kopya util; kütüphaneye taşıma ayrı iş) — rapor kimliği
  (persoKey/ReportId): <ANAHTAR>
Seçim varyantı: yok — gerekçe: kopya util'li rapor, kütüphaneye taşımayla gelir
```

İşlem ekranı FS'i bu satırları taşımaz; işlem ekranına seçim varyantı ancak kullanıcıya sorulup onaylanırsa eklenir
(std/03 §10.0.2 madde 6) — eklenirse FS'e aynı biçimde "Seçim varyantı:" satırı yazılır.

Satırların öğe listesi kanonik olarak std/03 §10.0.2 madde 4'tedir; bir öğe eksikse (ör. mekanizması yazılmamış
varyant satırı) doc-checklist DOC-FS-09 EKSİK der.

## 8. Ölçülmeyen / sınırlar

- Tüketici şablonu (`app/`) tarayıcıda açılarak DENENMEDİ — statik kanıt (3 validator + `ui5 build` + bağımlılık
  çözümü, `tests/fixtures/ui5_ortak_kutuphane_sablonu/`). Aynı tüketim deseni kaynak kurulumda rapor uygulamalarında
  kullanıcı testinden geçti (UI5 1.120.23).
- UI5 1.114.10'da kütüphane ÇALIŞMAZ (ölçüldü: `Lib.getResourceBundleFor` yok); 1.115–1.119 CDN'de olmadığından ÖLÇÜLEMEDİ; 1.120 dışındaki 1.12x/1.13x sürümlerinde `rowMode` ↔
  `fixedBottomRowCount` davranışı ÖLÇÜLMEDİ (6.1 yalnız 1.120.23).
- Genel varyant sahiplik kurallarının ikinci gerçek kullanıcıyla senaryoları kaynak kurulumda ÖLÇÜLMEDİ
  (backend-referans README).
- **Seçim varyantı (§3.3):** kaynak kurulumda pilot raporda kullanıcı testinden geçti (UI5 1.120.23); şablonun
  `app/` bağlantısı tarayıcıda DENENMEDİ (statik: A11 + T1). ÖLÇÜLMEDİ: `Config` alanının sunucu tarafı fiili boyut
  sınırı (`$metadata`'da `MaxLength` yok; 10 KB'lık sentetik `Config` yalnız yerel sahte serviste denendi) ·
  istemci saati yanlışsa "bugün" de yanlıştır (sunucu günü kullanılmaz — bilinçli sınır) · tek tarih / dönem (YYYYMM)
  türündeki alanlar (kütüphane yalnız `"aralik"` kodlar) · başka kullanıcının genel seçim varyantı canlıda iki gerçek
  kullanıcıyla.
- `servestatic`in mock kipinde (`ui5-mock.yaml`) yerel kütüphaneyi sunduğu tek ölçümde geçersiz çıktı (port çakışması)
  — ilk kullanımda ölç: `GET /sap/bc/ui5_ui5/sap/<bsp>/library-preload.js` gövdesi yerel `dist` ile aynı mı.
