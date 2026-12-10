---
applies_to: [s4_private]
layer: L3
scope: project-wide
type: template
---
# Freestyle UI5 şablonu — seçim ekranı → grid liste → değişiklik ekranı (OData V2)

Yeni bir freestyle uygulama **bu şablondan kopyalanarak** başlar (std/03 + `playbook/ui-freestyle-odata-v2.md`
kurallarının çalışan hâli). Şablonun içindeki her parça, çalışan uygulamalardan alınıp jenerikleştirildi;
hangi sürüm API'sine dayandığı aşağıdaki §4'te kanıtıyla yazılıdır.

**İki gövde vardır — seçim §1 adım 0'daki tabloyla yapılır:**

- **`app/` — ORTAK KÜTÜPHANE TÜKETİCİSİ** (rapor ekranının varsayılanı; backend UI5 ≥ 1.120). Varyant penceresi,
  seçim varyantı, kolon filtresi, toplam / ara toplam ve Excel **projenin ortak kütüphanesinden** gelir (manifest
  `sap.ui5.dependencies.libs`); uygulamaya util kopyası konmaz. Projede kütüphane yoksa (backend ≥ 1.120 — bu
  gövdenin koşulu) önce `library/`'den kurulur. Kurulum + tüketim reçetesi: `playbook/howto-ui5-ortak-kutuphane.md` ·
  kural: std/03 §10.0.2 · §8.
- **`app-bagimsiz/` — KÜTÜPHANESİZ GÖVDE** — iki kullanım: **(1) rapor ekranı, backend UI5 < 1.120** · **(2) işlem
  ekranı, her sürümde** (rapor ↔ işlem ayrımı: std/03 §10.0.2 KAPSAM). Backend ≥ 1.120'de kütüphanesi olmayan
  projenin rapor ekranı bu gövdeye DÜŞMEZ — önce kütüphane kurulur (std/03 §10.0.2 madde 2). Varyant + kolon filtresi
  uygulamanın kendi `util/`'indedir, toplam / ara toplam ve seçim varyantı YOKTUR — rapor ekranında (kullanım 1)
  toplam, varyant ve seçim varyantı kararı FS'te gerekçesiyle yazılır (std/03 §10.0.2 madde 4). §0–§6 bu gövdeyi anlatır.

```
ui5-freestyle/
├── app/                     ORTAK KÜTÜPHANE TÜKETİCİSİ (UI5 >= 1.120) — kendi index.html + util/SurumParca (1.120 parçası)
│   ├── package.json (build-lib) · ui5.yaml (fiori-tools-servestatic) · ui5-deploy.yaml
│   └── webapp/  manifest (libs + "ortak" modeli) · controller/ · view/ (Toplam'lı grid) · util/Config · i18n/
├── app-bagimsiz/            KÜTÜPHANESİZ GÖVDE — her sürümde aynı (sürüme bağlı API KULLANMAZ)
│   ├── package.json · ui5.yaml · ui5-deploy.yaml
│   └── webapp/  Component.js · manifest.json · controller/ · view/ · util/ · i18n/ · model/ · css/
├── surum/                   SÜRÜM PARÇASI (yalnız app-bagimsiz/ için) — webapp/index.html + webapp/util/SurumParca.js
│   ├── 1.120/webapp/        backend UI5 >= 1.120 (bootstrap öznitelikleri kebab: on-init, resource-roots …)
│   └── 1.71/webapp/         backend UI5 < 1.120, ölçülen 1.71.x (bootstrap öznitelikleri tek kelime: oninit …)
├── library/                 ORTAK EKRAN KÜTÜPHANESİ (UI5 reuse library) — tam, çalışan, jenerik gövde — §7
│   ├── package.json · ui5.yaml · ui5-deploy.yaml
│   └── src/com/example/sd/reuse/  .library · library.js · util/ · fragment/ · themes/ · messagebundle*.properties
└── backend-referans/        varyant servisi (RAP) kaynak kopyası + sözleşme (iki gövde de aynı servisi kullanır)
```

## 0. Bilinen sınırlar — ilk kullanımda ZORUNLU doğrulama

> §0–§6 **kütüphanesiz gövdeyi** (`app-bagimsiz/` + `surum/`) anlatır. Kütüphane tüketicisinin (`app/`) sınırları
> ve ölçümü §8'de, kütüphanenin kendisi §7'de.

⛔ **Bu şablon gerçek bir backend'de tarayıcıda açılarak DENENMEDİ.** Kanıtı: üç UI5 validator'ı + şablon
testi (`tests/fixtures/ui5_freestyle_sablon/run.py`) + modüllerin ui5.sap.com'da (1.71.85 · 1.120.52) var
olduğunun ölçümü. Bunlar **statik** kanıttır; ekranın çalıştığını göstermez. Şablondan üretilen ilk
uygulama, aşağıdaki adımlar koşulup çıktıları kayda geçmeden **"çalışıyor" diye teslim edilmez**:

1. **Sürüm + tema backend'den ölçüldü** (§1 adım 1 · §3) — ölçüm çıktısı (sürüm + iki md5) kayıtta.
2. **Tarayıcı turu, kimlikli yerel sunucuda** (`npx fiori run`, std/03 §2.4.3 — kimliksiz sunucu `busy`de
   asılı kalıp sahte hata üretir): seçim ekranı → Listele → grid dolu · **boş sonuç** → CTA'lı boş durum
   görünür · satır modu ekran yüksekliğine uyar · kolon sort/filtre/gizle + varyant kaydet/yükle ·
   değişiklik ekranında kaydet → başarı mesajı + listeye dönüş · konsolda hata yok ·
   **tarih aralığı:** kaydı OLAN günü ve ERTESİ günü ayrı ayrı seç → ertesi gün o kaydı getirmemeli
   (FE-45 kontrol grubu; ağ sekmesinde `$filter` sınırı `…T00:00:00` olmalı, `…T21:00:00` değil) ·
   kolon başlığından sırala → Listele'yi yeniden çalıştır → sıralama korunur, sıralanmamış kolon sorter almaz ·
   **tarih kolonu başlık filtresi:** gridde görünen biçimle (ör. kaydı olan gün) yaz → yalnız o günün kayıtları
   (ağ sekmesinde `$filter=… eq datetime'…T00:00:00'`, ay/gün yer değiştirmemiş) · olmayan gün (`31.11.2026`)
   ya da anlamsız metin yaz → filtre uygulanmaz + mesaj (bir sonraki aya KAYMAZ) · **sayı kolonu başlık filtresi:**
   oturum dilinin biçimiyle yaz (TR `1.250` / `1.250,5`) → ağ sekmesinde `$filter=… eq 1250m` (Decimal; `1.250m`
   DEĞİL) · TR'de `1.25` (gruplaması tutmayan) → filtre uygulanmaz + mesaj · **geçersiz metin, kolonda geçerli
   bir filtre varken:** önceki filtre etkin KALIR, mesaj bunu söyler, ağ sekmesinde yeni istek YOK ·
   **kolon filtresi penceresi:** kolon menüsünde kutunun hemen altında **Filtre…** görünür (her kolon türünde) →
   pencerede koşul listesi türe uyar (metin 13 · sayı/tarih 7 · saat yalnız Eşittir) → koşul seç + değer → Uygula →
   ağ sekmesinde `$filter` seçilen koşulu ve değeri taşır (şablon turunda yalnız binding'e giden `Filter` ölçüldü) · geçersiz
   değerde pencere KAPANMAZ · dolu açılış + **Filtreyi Kaldır** · **kutuya koşul yazımı** (`x*`, `!=x`, `>5`, `a..b`)
   → filtre UYGULANMAZ, uyarı + önceki filtre korunur, ağ sekmesinde yeni istek YOK · konsolda `Log.error`
   "'Filtre…' öğesi YOK/KURULAMADI" satırı ÇIKMAMALI (çıkarsa backend sürümünde menünün özel metodu değişmiştir —
   `SurumParca.filtreMenusuneEkle`) · **Excel:** kolon filtresi + sıralama aktifken "Tüm kolonlar" → dosyadaki satır sayısı ve
   sırası grid başlığındaki sayıyla/sırayla aynı (ağ sekmesinde Excel isteğinin URL'inde `$filter` + `$orderby` +
   `sap-client`).
3. **1.71 parçası kullanıldıysa:** grid boş durumunun `noData` içinde `VBox`{`Text` + CTA `Button`} olarak
   göründüğü ve `visibleRowCountMode="Auto"` satır sayısının ekrana uyduğu **gözle** doğrulanır — bu iki
   davranış 1.71 çalışma zamanında ÖLÇÜLMEDİ (yalnız API metadata'sı ölçüldü).
4. **Varyant servisi:** servis varsa varyant kaydı tabloya yazılır (servis GET ile görülür); servis yoksa
   konsolda `Log.warning` satırı görülür ve varyant yalnız tarayıcıda saklanır — **sessiz düşme kabul edilmez**.

**Doğrulanamayan / ölçülmeyen kalemler** (kendi sisteminde ölç; sonuç buradakinden farklıysa çekirdeğe
Issue aç — `playbook/howto-cekirdek-bulgu-bildirimi.md`):

| Kalem | Durum | Ayrıntı |
|---|---|---|
| 1.72–1.119 arası backend'de 1.71 parçası (bant tanımı: < 1.120 → 1.71 · ≥ 1.120 → 1.120) | parçanın dayandığı sekiz davranış 1.84.62 · 1.96.51 · 1.108.57 · 1.114.10 (CDN yolu; çalışma zamanı `sap.ui.version` 1.84.59 · 1.96.49 · 1.108.55 · 1.114.13 bildirir)'da CDN kaynağı + tarayıcıda ölçüldü: 1.84.62 · 1.96.51 · 1.114.10'da sekizi, 1.108.57'de yedisi 1.71.85 ile AYNI; **validator metni 1.108.57'de KAÇIŞLI** (1.71 parçası çözmez → `{`·`}` içeren yazılı değer token'a kaçışlı geçer). Bu dört sürüm dışındaki ara sürümler ve uygulamanın bütün olarak açılması ÖLÇÜLMEDİ | `surum/1.71/README.md` §Ara sürümler |
| 1.71 için manifest `_version` | `1.12.0` — 1.71.85 demokit örnekleriyle aynı; çalışma zamanı okumuyor (ölçüldü) | `surum/1.71/README.md` |
| 1.120 altı backend'de manifest `_version` | ÖLÇÜLMEDİ | `surum/1.120/README.md` |
| Backend ICF'nin olmayan temayı `base`'e düşürmesi | 1.71.5 backend ICF'de ölçüldü: CDN 1.71.85 ile aynı davranış (diğer backend sürümleri ÖLÇÜLMEDİ) | §3 |
| Varyant servisinin SRVD/SRVB adları + yayınlama | DOĞRULANMADI | `backend-referans/README.md` |
| ECC / SEGW ile varyant servisi | DOĞRULANMADI | `backend-referans/README.md` |
| View özniteliklerinin 1.71'de özellik düzeyinde varlığı | yalnız modül düzeyi ölçüldü (istisna: §4'te adı geçen olay/özellikler tek tek ölçüldü) | §4 |
| Kayıt sayısı başlığı (`dataReceived`) · tarih sınırı (`utcGun`, UTC-doğu + UTC-batı dilimi) · kısmi kaydetme sonrası yeniden okuma · varsayılan varyant sırası · grid hata süzgeci · sıralı kolon yüklemi · validator metni | mantık ölçüldü (sahte modüllerle yerel sonda), **tarayıcıda ÖLÇÜLMEDİ** | §5 |
| Kolon tarih/sayı filtresinin hangi metinleri kabul ettiği | `util/Tarih` + `util/Sayi` + `TablePersonalizer` kolon filtresi **tarayıcıda** (CDN 1.71.85 · 1.120.52; `tr` ve `en`; gerçek `sap.ui.table.Table` + `Column.filter`) ölçüldü — ölçülen metinler §4 `DateFormat`/`NumberFormat` satırlarında. Gerçek backend'e giden `$filter` ÖLÇÜLMEDİ (literal `ODataUtils.formatValue` ile ölçüldü) | §0 adım 2 |
| Kolon filtresi penceresi (`util/KolonFiltrePenceresi` + `util/ColumnFilterParser` + menü öğesi) | **tarayıcıda** ölçüldü (2026-11-15; CDN 1.71.85 · 1.120.52 → çalışma zamanı 1.71.81 · 1.120.50; `tr`; gerçek `sap.ui.table.Table` + kolon başlığına tıklama + menü kutusuna yazıp Enter; binding `JSONModel` ve `filter` çağrısı casuslandı): öğe kutunun altında dört kolon türünde görünür, pencere koşul listesi/ikinci değer/hata/dolu açılış/kaldır, kutuda koşul yazımı reddi + önceki filtre korunur, iki sürümde AYNI. **OData `$filter` metni ve gerçek backend ÖLÇÜLMEDİ** (binding'e giden `Filter` nesnesi ölçüldü). 1.72–1.119 ara sürümleri ve `AnalyticalTable` menüsü ÖLÇÜLMEDİ | §0 adım 2 · §4 `_addFilterMenuItem` |
| Sayı hücresinin (`sap/ui/model/odata/type/Decimal`) gösterimi | **tarayıcıda** ölçüldü (2026-12-05; CDN 1.71.85 · 1.84.62 · 1.96.51 · 1.108.57 · 1.114.10 · 1.120.52, `tr`; tip programatik `sap.m.Text` bağlamasında): **kısıtsız** Decimal 1.71.81 ve 1.84.59'da kesri ATAR (`"12.50"` → `12`, `"0.005"` → `0`), 1.96.49+'da atmaz ama sondaki sıfırı düşürür (`12,5`). `constraints: { scale: 'variable' }` 1.71/1.84'ü 1.96+ ile aynı yapar, 1.96+ çıktısını değiştirmez ⇒ `app-bagimsiz/` sayı hücresi bu kısıtı taşır (fixture V11). Para birimli tutar: `app/` List.view'daki `Currency` tipi (para biriminin hanesi; 6 sürümde `"12.50"` EUR/TRY → `12,50`, JPY `"1250"` → `1.250`). **Sınır:** 1.71/1.84'te para biriminden FAZLA haneli tutar (`"1234.567"` EUR) `1.234,56`'ya kesilir (1.96+ `1.234,567`). XMLView içinde `core:require`'lı hücre 1.120 öncesinde ÖLÇÜLEMEDİ (ölçüm düzeneği tüm tipli hücreleri boş verdi — düzenek sınırı mı davranış mı ayrılamadı) | §0 adım 2 |
| Excel dışa aktarımının 1.71'de ve 1.120'de dosya üretmesi | yalnız kaynak okundu (§4 `Spreadsheet` · `getDownloadUrl` satırları), **çalışma zamanında ÖLÇÜLMEDİ** | §0 adım 2 |
| Sürüm yüzeyi kontrolünün (fixture V2) kapsamı | V2 bir **ad listesidir**: yalnız bir sürümde VAR OLMAYAN API adlarını yakalar. İki sürümde de var olan bir API'nin **farklı girdi kabul etmesini / farklı varsayılanını** göremez — `Spreadsheet` `dataSource: <binding>` (1.71'de binding dalı yok) bu yüzden V2'den geçti ve bug-gate'te bulundu. Bilinen vakalara ayrı kural var (V2 `getSortOrder() "None"` · `_addFilterMenuItem`, V8 `dataSource`, V9 kolon filtresi: `getDateInstance` `strictParsing: true` · `getFloatInstance` `parseAsString: true` · ham metin filtre değeri yok, V10 kolon kutusu = düz arama + Filtre… penceresi kablolu). V9/V10 da sözdizimseldir: ayrıştırıcının DOĞRU sonucu verdiğini ölçmez (o ölçüm tarayıcıdadır, §4). Yeni bir ortak API kullanırken iki sürümdeki **gövdesini** oku | §4 |

## 1. Kopyalama (sıra önemli)

0. **Gövdeyi seç** (ekran türü + backend sürümü + projede kütüphane var mı):

   | Ekran | Backend UI5 | Gövde | Toplam / varyant |
   |---|---|---|---|
   | Rapor (grid liste) | ≥ 1.120 | `app/` (+ projede yoksa önce `library/` kurulumu) — §8 | kütüphaneden; toplam: tutar/miktar kolonu varsa yöntem A, yoksa FS kararı (std/03 §10.0.2) |
   | Rapor (grid liste) | 1.114 – 1.119 | `app-bagimsiz/` + `surum/1.71` | kütüphane ÇALIŞMAZ: taban ≥ 1.120 (1.114.10: `sap/ui/core/Lib` var ama `Lib.getResourceBundleFor` YOK — kütüphane bunu 7 modülde çağırır); 1.115–1.119 CDN'de yok ⇒ FS'te gerekçeli karar |
   | Rapor (grid liste) | < 1.114 (ECC / 1.71 dahil) | `app-bagimsiz/` + `surum/1.71` | kütüphane yüklenemez (`sap/ui/core/Lib` 1.71.85 + 1.108.57'de 404) ⇒ FS'te gerekçeli karar |
   | İşlem ekranı (giriş / onay / değişiklik) | her sürüm | `app-bagimsiz/` + `surum/<v>` | kapsam dışı (kullanıcı kararı, std/03 §10.0.2) |

   `app/` seçildiyse aşağıdaki adımlar yerine **§8**'i izle (adım 3'teki sürüm parçası `app/`'e UYGULANMAZ — `app/`
   kendi `index.html`'ini ve 1.120 parçasının bayt kopyası `util/SurumParca.js`'i taşır).

1. Backend UI5 sürümünü **ölç**: `GET https://<DEV_HOST>:<PORT>/sap/public/bc/ui5_ui5/resources/sap-ui-version.json`
   → `version`. Tahmin etme; bootstrap backend'den yapılır (std/03 §2.5), uygulama o sürümle koşar.
2. `app-bagimsiz/` içeriğini `<source_root>/<MODÜL>/<PAKET>/ui/<uygulama>/` altına kopyala.
3. Sürüme uyan `surum/<v>/webapp/` içeriğini kopyanın `webapp/` dizininin **üstüne** kopyala
   (iki dosya: `index.html` + `util/SurumParca.js`). Bu adım atlanırsa `index.html` hiç olmaz ve uygulama
   `util/SurumParca` modülünü bulamaz — açılmaz. `index.html` sürüme bağlıdır çünkü bootstrap öznitelik
   adlarının yazımı sürüme bağlıdır: 1.71.85 yalnız küçük harfe çevirir (`jquery.sap.global-dbg.js:381-382`,
   `sap/ui/core/Configuration-dbg.js:304-307`) ⇒ `data-sap-ui-on-init` 1.71'de TANINMAZ; 1.120.52 tireli adı
   camelize eder ve küçük harf takma adı da tanır (`ui5loader-autoconfig-dbg.js:181,213`).
   Bant: backend < 1.120 → `surum/1.71` · ≥ 1.120 → `surum/1.120` (std/03 ile aynı tanım). 1.72–1.119 arasında
   1.71 parçasının dayandığı davranışlar dört ara sürümde ölçüldü, biri farklı çıktı (`surum/1.71/README.md`
   §Ara sürümler) — kendi backend sürümünü o tabloyla karşılaştır.
4. Yer tutucuları değiştir (§2) ve `util/Config.js`'i servisin entity/alan adlarıyla doldur.
5. Ekran alanlarını (kolonlar, seçim alanları, değişiklik ekranı alanları) uygulamanın kendi tasarımına göre
   yeniden yaz — şablondaki alanlar örnektir. Tekrar kullanılan şey **akış ve altyapıdır**, alan kümesi değil.

## 2. Yer tutucular

| Yer tutucu | Nerede | Değer |
|---|---|---|
| `com.example.alan.uygulama` / `com/example/alan/uygulama` | tüm `webapp/`, `package.json`, `ui5*.yaml` | uygulama namespace'i (std/03 §2 adlandırma). Noktalı ve eğik çizgili iki biçimin İKİSİ de değiştirilir |
| `<TEMA>` | `index.html`, `ui5.yaml` | §3 tema kuralı |
| `<UYGULAMA_BASLIGI>` | `index.html` `<title>` | tarayıcı sekmesi başlığı (uygulama başlığı i18n `appTitle`'dan ayrı, düz metin) |
| `<MANIFEST_SURUMU>` | `manifest.json` `_version` | `surum/<v>/README.md` |
| `<BACKEND_UI5_SURUMU>` | `manifest.json` `minUI5Version` | 1. adımda ölçülen `version` |
| `<SERVIS_ADI>` | `manifest.json` `dataSources` | OData V2 servis adı |
| `<DEV_HOST>` · `<PORT>` · `<CLIENT>` | `ui5.yaml`, `ui5-deploy.yaml` | `.conn_adt` ile birebir aynı host (std/03 §2.4) |
| `<BSP_ADI>` · `<SAP_PAKET>` · `<TRANSPORT_NO>` · `<UYGULAMA_ACIKLAMASI>` | `ui5-deploy.yaml`, `package.json` | deploy hedefi (deploy yalnız `deploy_ui.py` ile). `<BSP_ADI>` doldurulmadan kalırsa ad çözülmez: `deploy_ui.py --all` / `verify_ui_static_assets.py --all` app'i atlamaz, `[FAIL]` sayar (çıkış 1) |
| `ZSD001_*` adları | `util/Config.js`, `view/*.xml`, `controller/List.controller.js` | demo entity/VH adları — servisin gerçek adlarıyla değişir |
| `ZSD000_UI_VARIANT_O2` · `ZSD000_C_UI_VARIANT` | `app-bagimsiz`: `util/Config.js` `VARIANT` · kütüphane: `library/src/<ns-yolu>/util/Config.js` `VARYANT_SERVISI` | varyant servisi (`backend-referans/`) |
| `PERSO_KEY` `ZSD001_LIST` · `SECIM_KIMLIGI` `ZSD001LISTSEL` | `app/webapp/util/Config.js` | düzen varyantı ve seçim varyantı rapor kimlikleri (servisteki `ReportId`) — İKİSİ harf duyarsız karşılaştırmada FARKLI olmak zorunda; seçim kimliği BÜYÜK harf, ≤ 40 (std/03 §10.0.2 madde 6; şablon testi A11) |
| `"minVersion": "1.1.0"` (kütüphane bağımlılığı) | `app/webapp/manifest.json` `sap.ui5.dependencies.libs` | projedeki kütüphanenin `util/Surum.js` `SURUM`'u — kütüphane `1.1.0`'dan farklı sürümle kurulduysa değeri ona eşitle |
| `com.example.sd.reuse` / `com/example/sd/reuse` | `library/` her dosya · `app/` manifest + index.html + `define` yolları | **kütüphane** kimliği (projede tek; adlandırma std/03 §2). İki biçimin İKİSİ de değiştirilir |
| `Example Company` | `library/src/<ns-yolu>/.library` `<vendor>` + `<copyright>` | kurum adı |
| `<KUTUPHANE_BSP_KUCUK>` | `app/webapp/index.html` resource-roots · `app/ui5.yaml` servestatic `path` | kütüphane BSP adı **küçük harf** (ICF yolu `/sap/bc/ui5_ui5/sap/<bsp>/`) |
| `<KUTUPHANE_DIZINI_GORELI>` | `app/ui5.yaml` servestatic `src` · `app/package.json` `build-lib` | tüketici app dizininden kütüphane dizinine göreli yol (ör. `../../../<KUTUPHANE_PAKETI>/ui/ui_lib`) |

Değiştirme sonrası kontrol: kopyada `<[A-Z_]+>` ve `com.example` araması **0 sonuç** vermeli.

## 3. Tema kuralı

`GET <backend>/sap/public/bc/ui5_ui5/resources/sap/ui/core/themes/sap_horizon/library.css` **200 döner VE içeriği
`.../themes/base/library.css` ile aynı DEĞİLSE** (md5 farklı) → `sap_horizon`; değilse → `sap_fiori_3`.

Neden yalnız "200" yetmez (ölçüldü 2026-11-02, CDN): 1.71.85'te `sap_horizon/library.css` **200** döner ama
md5'i `base/library.css` ile **aynıdır** (tema yok, temel stile düşüyor); 1.120.52'de farklıdır.
Backend ICF'de de aynı davranış ölçüldü (UI5 1.71.5, DEV_CORE Issue #384): `sap_horizon/library.css` 200 ve
md5'i `base/library.css` ile **aynı**, `sap_fiori_3/library.css` farklı ⇒ kural `sap_fiori_3` verir. Diğer
backend sürümleri ÖLÇÜLMEDİ — kural iki durumu da kapsar.

## 4. Sürüm yüzeyi — hangi API nerede (kanıt)

Kural: **kütüphanesiz gövde (`app-bagimsiz/`) yalnız 1.71.85'te DE var olan public API'yi kullanır.** Sürüme bağlı ya da
UI5-özel (alt çizgili) API `surum/<v>/webapp/util/SurumParca.js`'te yaşar.
Ölçüm kaynağı: `https://ui5.sap.com/<sürüm>/resources/<modül>-dbg.js` (1.71.85 ve 1.120.52, 2026-11-02).

| API | 1.71.85 | 1.120.52 | Yer |
|---|---|---|---|
| `sap.ui.table.rowmodes.Auto` · `Table.rowMode` | modül 404; aggregation `hidden` | var (`@since 1.119`) | `SurumParca.satirModu` |
| `Table.visibleRowCountMode` + `minAutoRowCount` | var | deprecated (1.119) | `SurumParca.satirModu` (yalnız 1.71); kütüphane tüketicisi `app/`'in Toplam'lı grid'i 1.120'de de bunu view'da yazar (§8, std/03 §10.0.2 madde 5) |
| `sap.m.IllustratedMessage` | 404 | var (`@since 1.98`) | `SurumParca.bosDurum` |
| `sap.ui.core.IAsyncContentCreation` | yok (core `library-dbg.js` 0 eşleşme) | var (`@since 1.89`) | `SurumParca.bilesenArayuzleri` |
| `MultiInput.addValidateToken` (public) | yok (yalnız iç `_tokenizer._addValidateToken`) | var | **kullanılmaz** — ortak gövde `addValidator` + `addToken` |
| MultiInput `_validateOnPaste` olayı (özel) | var | var | `SurumParca.yapistirmaBagla` (alt çizgili ⇒ ortakta değil) |
| Bootstrap öznitelik adları (`data-sap-ui-…`) | yalnız küçük harfe çevrilir — `oninit`, `resourceroots` (`jquery.sap.global-dbg.js:381-382`) | tireli ad camelize + küçük harf takma ad (`ui5loader-autoconfig-dbg.js:181,213`) | `surum/<v>/webapp/index.html` |
| Manifest `sap.app.i18n` nesne (`bundleUrl`…) | YOK — `Manifest-dbg.js:278-279` `new URI(sI18n)` | var (`Manifest-dbg.js:284`) | ortak gövde DİZGİ kullanır |
| ResourceModel `supportedLocales` · `fallbackLocale` | YOK (ResourceModel/ResourceBundle 0 eşleşme; kurucu yalnız `bundle`/`bundleName`/`bundleUrl`'ü okur ⇒ yok sayılır) | var | ortak (`models.i18n.settings`, 1.71'de etkisiz) |
| `Table` olayı `rowsUpdated` | YOK (yalnız özel `_rowsUpdated`, `Table-dbg.js:4064`) | var (`@since 1.86`) | **kullanılmaz** — kayıt sayısı satır binding'inin `dataReceived` olayından (`bindRows({events})`) |
| Aggregation binding bilgisi `events` (`dataReceived`) | var (`sap/ui/base/ManagedObject-dbg.js:3731` `bindAggregation` belgesi · `:3887` `_bindAggregation` → `attachEvents`) | var (`sap/ui/model/ManagedObjectBindingSupport-dbg.js:842` `_bindAggregation` → `attachEvents`; modül 1.71.85'te 404) | ortak |
| `Column` sıralı mı | `sorted` varsayılan `false`, `sortOrder` varsayılan `Ascending`, enum'da `None` YOK (`Column-dbg.js:131,138`) | `sortOrder` varsayılan `None`, `sorted` deprecated (`Column-dbg.js:130,136`) | `SurumParca.siraliMi` |
| MultiInput validator'ına gelen yazılı metin | HAM (`MultiInput-dbg.js:1147-1148` `_validateCurrentText` → `_addValidateToken({text})`) | KAÇIŞLI (`MultiInput-dbg.js:1992` `escapeSettingsValue`) | `SurumParca.dogrulayiciMetni` → ortak gövde HAM metinle çalışır, token'ı setter'la kurar |
| `MultiInput.addValidator` · `Tokenizer` validator `{text}` · `Token` `setKey`/`setText` | var | var | ortak |
| `Component.getOwnerComponentFor` · ODataModel `metadataUrlParams` · `requestFailed` parametreleri `url`/`method` | var | var | ortak |
| `Table` `getSortedColumns` · `attachFilter` · `enableColumnFreeze` · `threshold` · `extension` · `noData` (Control) | var | var | ortak |
| `ValueHelpDialog` `getTableAsync` · `setRangeKeyFields` · `supportRangesOnly` · `FilterBar` `advancedMode`/`basicSearch` | var | var | ortak |
| `sap.ui.export.Spreadsheet` modülü (`worker:false`) · `Dialog` `draggable`/`resizable` | var | var | ortak |
| Spreadsheet `dataSource` kabul ettiği girdi | URL dizgisi · dizi · `{dataUrl, …}` nesnesi — ListBinding dalı YOK (`sap/ui/export/Spreadsheet-dbg.js:431-444`) | + `ListBinding`/`TreeBinding` (`processDataSource` `@since 1.73`, `:612`) | ortak gövde iki sürümde geçerli biçimi kurar: `{type:"odata", dataUrl: binding.getDownloadUrl("json"), headers, count, useBatch:false}` — fixture V8 binding verilmesini yakalar |
| `ODataListBinding.getDownloadUrl(sFormat)` | var — `$format` + aktif `$orderby`/`$filter` + model URL parametreleri (`ODataListBinding-dbg.js:1128-1150`) | var — aynı + `Filter.NONE`'da `null` (`:1473-1501`) | ortak (`null` korumalı) |
| `DateFormat.getDateInstance({strictParsing: true})` ayrıştırma | varsayılan `medium` + yedek `short`·`medium`·`yyyy-MM-dd`·`yyyyMMdd` (`DateFormat-dbg.js:62-70`); `strictParsing` yedek biçimlere de geçer (`:2019-2020`, `:2085` `fallback.parse(…, bStrict)`) | aynı (`:90-98` · `:2895-2896`, `:2968`) | ortak (`util/Tarih.metindenGun`). **Tarayıcıda ölçüldü** (2026-11-02, `tr`): `strictParsing`'siz `31.11.2026`→1 Ara · `29.02.2026`→1 Mar · `00.11.2026`→1 Kas · `32.13.2026`→1 Şub 2027 (iki sürüm); sıkı ayrıştırmada dördü `null`, `02.11.2026` · `2 Kas 2026` · `2.11.26` · `2026-11-02` · `29.02.2028` doğru gün; `en`: `11/31/26`·`2/29/26`·`13/32/26` `null`, `11/2/26`·`Nov 2, 2026`·`2026-11-02`·`20261102` doğru |
| `NumberFormat.getFloatInstance({parseAsString: true})` ayrıştırma | var (`parseAsString` `@since 1.28.2`, `NumberFormat-dbg.js:311`); gruplama ayırıcısının YERİ denetlenmez (desen `[0-9<grup>]+`, `:1315`); `strictGroupingValidation` YOK (0 eşleşme; 1.84.62'de de yok, 1.96.51'de var) | aynı + `strictGroupingValidation` | ortak (`util/Sayi.metindenSayi` — gruplamayı aynı biçimle yeniden yazıp karşılaştırır, iki sürümde aynı davranış). **Tarayıcıda ölçüldü** (`tr`): `1.250`→`1250` · `1.250,5`→`1250.5` · `1,25`→`1.25` · `-1.250,5`→`-1250.5` · `12345678901234567890` kayıpsız; `1.25` · `12.34` · `1.2.3` · `01.250` · `12%` · `1e3` · `abc` → `null` (`en`: `1,250`→`1250`, `1,25`→`null`) |
| V2 `$filter` sayı literali (`ODataUtils.formatValue`) | dizgi birleştirme: Decimal `v+"m"` · Int64 `v+"l"` · Double `v+"d"` · Single `v+"f"` · Int32/16/Byte `String(v)` (`ODataUtils-dbg.js:535-553`) | aynı (`:559-577`) | ortak gövde kanonik dizgi (`"1250"`) verir; tarayıcıda `1250m`/`1250`/`1250l`/`1250d` ölçüldü. Ham TR metni `"1.250"` → `1.250m` (eski kod, ölçüldü) |
| Kolon menüsü `ColumnMenu._addFilterMenuItem` · `_invalidate` (ÖZEL) — "Filtre…" öğesi | var — `_addFilterMenuItem` :238 · `_invalidate` :141 yalnız bayrak · `open()` bayraklıysa `destroyItems` + `_addMenuItems` (:176-190) · olay `Column._openMenu` → `fireColumnMenuOpen({menu})` → `oMenu.open` (:731-740) | var — `_addFilterMenuItem` :211 · `_invalidate` :138 `destroyItems` + bayrak · `open()` :149-166 · olay `menus/LegacyColumnMenuAdapter._openMenu` (:214-227; modül 1.71.85'te 404) | `SurumParca.filtreMenusuneEkle` (alt çizgili ⇒ ortakta DEĞİL; iki parçada aynı gövde — emsal `yapistirmaBagla`). Menü örneğinde sarma iki sürümde **tarayıcıda ölçüldü** (§0 tablosu). `Column` `columnMenuOpen` olayı (`menu` parametresi) iki sürümde public (`@since 1.33.0`) |
| Kolon filtresi penceresinin modülleri (`sap.m.Select` · `DatePicker` `displayFormat`/`valueFormat` · `MessageStrip` · `sap.ui.layout.form.Form`/`ColumnLayout` · `sap.ui.unified.MenuItem`) | var | var | ortak (`util/KolonFiltrePenceresi` · `TablePersonalizer`); iki sürümde tarayıcıda yüklenip çalıştı (§0 tablosu) |
| `ListBinding.getCount()` | YOK (`@since 1.93.0`) | var — V2 `isLengthFinal() ? getLength() − inaktif` (`ODataListBinding-dbg.js:2259-2266`); Excel `getCountFromBinding` önce bunu okur (`ExportUtils-dbg.js:1408-1418`) | **kullanılmaz** — ortak `isLengthFinal() ? getLength()` |

**Ortak gövdede bulunmaması gereken desenler** (fixture V2 zorlar, 12 desen; yorumlar hariç): `IllustratedMessage` ·
`rowmodes` · `sap/m/VariantManagement` · `sap.m.VariantManagement` · `IAsyncContentCreation` · `addValidateToken` ·
`_validateOnPaste` · `data-sap-ui-` · `"bundleUrl"` · `rowsUpdated` · `getSortOrder()` ile `"None"` karşılaştırması ·
`_addFilterMenuItem`.
Fixture ayrıca `index.html`'in sürüm parçasından geldiğini ve öznitelik biçiminin sürüme uyduğunu (V6),
`sap.app.i18n`'in dizgi olduğunu (V7) ve ortak gövdedeki her Spreadsheet `dataSource`'unun `dataUrl` anahtarlı bir
nesne değişmezi olduğunu (V8 — değişken/binding verilirse FAIL; nesnenin içeriğinin doğruluğunu ÖLÇMEZ) ve kolon
filtresinin metni ham filtre değeri yapmadığını (V9 — `strictParsing`/`parseAsString` taşıyan çağrı + ayrıştırıcı
çağrısı; sözdizimsel) ve kolon kutusunun düz arama olup koşul yazımını değer ayrıştırmadan önce reddettiğini, menü
öğesi ile pencerenin kablolu olduğunu (V10 — sözdizimsel) zorlar.

**Bilinçli istisna (ortakta kalan UI5-özel alan):** `util/TablePersonalizer.js` ana modelin `aUrlParams` /
`mMetadataUrlParams` alanlarını okur (sap-client'ı varyant servisine taşımak için, std/03 §18.5b). Alanlar
tip korumalı okunur; yoksa çereze düşer, patlamaz. İki sürümde de var (ölçüldü).

## 5. Şablonun taşıdığı kurallar (nerede)

| Davranış | Dosya | Kaynak kural |
|---|---|---|
| Liste = `sap.ui.table.Table` grid, native kolon menüsü | `view/List.view.xml` | std/03 §10.0, ADR 0008, `check_list_view_grid` |
| SELECT-OPTIONS paritesi, harf duyarsız arama, `caseSensitive` YOK | `controller/Filter.controller.js`, `util/TokenValidator.js` | std/03 §10.0.1, `check_filter_search_pattern` |
| Yazılı metin token'a dönüşmeden Listele YOK | `Filter.controller.js` `_untokenizedFields` | std/03 §10.0.1 |
| Kolon kişiselleştirme + kullanıcı varyantı (servis yoksa uyarı + yerel) | `util/TablePersonalizer.js` | std/03 §16, checklist `UI-PERSO-01` |
| sap-client'ın varyant servisine taşınması | `util/TablePersonalizer.js` | std/03 §18.5b |
| Grid veri hatası görünür (sessiz boş liste YOK); yalnız grid'in kendi GET isteği — kaydetme hatası ikinci kutuda çıkmaz | `List.controller.js` `_gridIstegiMi` · `_onRequestFailed` | playbook `ui-freestyle-odata-v2.md` |
| Tarih-yalnız alan: takvim gününün UTC gece yarısı — seçim ekranı sınırları, grid kolon başlığı tarih filtresi (metin oturum dilinin biçimiyle SIKI ayrıştırılır — olmayan gün bir sonraki aya kaymaz), gönderilen gövde (backend'den okunan UTC gece yarısı korunur) | `util/Tarih.js` (`BaseController.utcGun` · `TablePersonalizer` · `Change._pick`) | bug-checklist FE-45 |
| Sayı kolonu başlık filtresi: metin oturum dilinin sayı biçimiyle ayrıştırılır, OData'ya kanonik dizgi gider (ham `1.250` → `1.250m` YOK) | `util/Sayi.js` · `ColumnFilterParser.degerCoz` | §4 `NumberFormat` |
| Kolon filtresi = **Filtre… penceresi** (koşul açılır listeden SEÇİLİR; liste türe göre: metin 13 · sayı/tarih 7 · saat yalnız Eşittir; "Arasında" ikinci değer; kolon başına tek koşul; geçersiz değerde pencere kapanmaz; Filtreyi Kaldır) + menüdeki **kutu yalnız düz arama** (metin İçerir · sayı/tarih/saat Eşittir); Türkçe i/İ/ı/I varyantları yalnız İçerir/İle başlar/İle biter ailesi ve Eşittir/Eşit değil'de (metinde Büyüktür/Küçüktür/Arasında varyantsız), `caseSensitive` YOK | `util/KolonFiltrePenceresi.js` · `util/ColumnFilterParser.js` · `TablePersonalizer._onMenuAc` · `_penceredeAc` · `SurumParca.filtreMenusuneEkle` | std/03 §10.0.1 *Kolon filtresi*, bug-checklist FE-32 (e) |
| Kolon filtresine ayrıştırılamayan metin ya da kutuya **koşul yazımı** (`=` `!` `<` `>` `*` ile başlayan, `..` ya da `*` içeren): kolonun önceki geçerli filtresi KORUNUR (binding'e dokunulmaz, menü metni geri çekilir), mesaj bunu söyler; önceki yoksa "uygulanmadı" — tarih, sayı, saat ve koşul yazımı dalı aynı | `TablePersonalizer._onColumnFilter` · `ColumnFilterParser.kutuDugumu` | — |
| Kaydetme: JSON tampon, sıralı çağrılar, gerçek SAP mesajı, `MessageBox.success` sonrası navigasyon; yarıda kalan kaydetmede kayıt yeniden okunur (çift POST / tekrar DELETE YOK) | `controller/Change.controller.js` `_runSeq` · `_err` · `_load` | playbook §B/§K1, std/03 §7.6, bug-checklist FE-38/FE-29 |
| Kolon penceresi açılışta uygulanmış varyantı gösterir | `util/TablePersonalizer.js` `_seciliAnahtar` | std/03 §16 |
| Excel: filtreye uyan tüm satırlar (aktif seçim + kolon filtresi + sıralama, `getDownloadUrl`), kapsam sorusu; URL üretilemezse `Log.warning` + mesaj (sessiz dönüş YOK) | `List.controller.js` `onExportExcel` · `_doExport` | std/03 §16 |
| Varsayılan varyant değişimi SIRALI (önce eski kapatılır, sonra yeni açılır; kısmi hatada iki varsayılan kalmaz) | `util/TablePersonalizer.js` `_setVariantAsDefault` | bug-checklist FE-38 |

## 6. Kopyadan sonra ölçüm

```
python core/scripts/validators/check_ui5_freestyle_traps.py
python core/scripts/validators/check_list_view_grid.py
python core/scripts/validators/check_filter_search_pattern.py
python core/scripts/check_ui_odata_refs.py --app <source_root>/<MODÜL>/<PAKET>/ui/<uygulama>
```

İlk üçü proje kökünü `CLAUDE_PROJECT_DIR`'den alır ve **kaç dosya taradığını** yazar — `0 dosya` görürsen
kopya yanlış yerdedir, sonuç okunamaz. Dördüncüsü canlı servisin `$metadata`'sına karşı entity/alan
adlarını doğrular (SAP bağlantısı ister). Checklist: `playbook/checklists/ui-freestyle-creation.md`.
Şablonun kendi testleri: `tests/fixtures/ui5_freestyle_sablon/run.py` (kütüphanesiz gövdeyi iki sürüm parçasıyla
sentetik projeye kopyalar, üç validator'ı koşar, sürüm yüzeyi kuralını zorlar) · `tests/fixtures/ui5_ortak_kutuphane_sablonu/run.py`
(kütüphane + tüketici app; §8).

## 7. Ortak ekran kütüphanesi (`library/`) — UI5 reuse library

`library/` projenin **ortak ekran kütüphanesinin tam, çalışan, jenerik gövdesidir** (B120, 2026-11-30): çalışan bir
kurulumun 1.3.0 sürümünden alınıp arındırıldı, sürümü `1.0.0`'a çekildi; seçim varyantı ve varyant kodunun
`VaryantServisi` + `VaryantPenceresi`'ne ayrılması aynı kurulumun 1.4.0'ından aynı yolla eklendi (2026-12-10 —
şablon sürümü `1.1.0`'a çıktı, şablon `app/` manifest'i kütüphaneyi `"minVersion": "1.1.0"` ile bağlar; yorumları çıkarılmış kod kaynağıyla satır satır aynı). Kütüphane kendi ui-root'unda tek başına
durur (`<paket>/<ui-root>/<lib-dizini>/`), `webapp/` taşımaz; kaynak `src/<ns-yolu>/` altındadır.

| Modül (`src/<ns-yolu>/util/`) | Görev |
|---|---|
| `TablePersonalizer` | kolon penceresi + düzen varyantları (kişisel / **genel**, varyant servisinde) + kolon filtresi menü öğesi · varsayılan varyant (`<persoKey>_defVar`) ve son kolon görünürlüğü (`<persoKey>`) tarayıcıda · servis yoksa varyant işlemleri kapanır + ileti (sessiz yerel yedek YOK) |
| `VaryantServisi` · `VaryantPenceresi` | varyant servisi istemcisi (okuma/yaratma/güncelleme/silme, ad normu, "benim mi", ★ tarayıcıda, ana modelin `sap-client`'ını devralan model — std/03 §18.5b) + varyant listesi penceresi (kaydet / farklı kaydet / genel yap / sil / ★); yükten bağımsız — düzen varyantı (`TablePersonalizer`) ve seçim varyantı (`SecimVaryanti`) ikisi de kullanır |
| `SecimVaryanti` · `TarihKurali` | rapor **seçim ekranı varyantı** (std/03 §10.0.2 madde 6): seçim değerlerini ayrı rapor kimliğiyle kaydeder/uygular, ★ yalnız doldurur; tarih alanı sabit ya da 7 dinamik kural (yerel yıl/ay/gün aritmetiği) · `Config.BUGUN_TEST` = URL `?ortak-bugun=YYYY-MM-DD` (sınır günü testi) |
| `KolonFiltrePenceresi` · `ColumnFilterParser` · `Sayi` · `Tarih` | kolon filtresi penceresi + kutu ayrıştırma; sayı/tarih oturum dilinin biçimiyle |
| `ToplamYoneticisi` · `Toplam` · `TumSatir` · `PanelVeri` · `ToplamMenusu` · `ToplamPaneli` | toplam / ara toplam (yöntem A satır arası + B panel); kipler OData / yükleniyor / JSON / panel · `fragment/ToplamPopover` · `fragment/ToplamPaneli` |
| `ExcelAktar` | kapsam sorusu · filtreye uyan tüm satırlar · toplam görünürken düzey özeti · "Uygulanan Filtre" sayfası |
| `Config` | `VARYANT_SERVISI` · `TOPLAM_TAVAN` · `PANEL_GRUP_MAX` · `SEVIYE_MAX` (proje başına bir kez ayarlanır) · `BUGUN_TEST` (URL'den, yalnız test) |
| `Surum` | `SURUM` — her yayında artırılır (`.library` + `library.js` + `package.json` ile aynı; fixture K2) |

Metinler `messagebundle(_tr).properties` (136 anahtar; seçim varyantının 23 `sv.*` anahtarı dahil — 2026-12-10'a kadar
113); tüketici bunları manifest `ortak` modeliyle okur. Yorumlardaki
`K-…` / `H…` / `F…` / `TS §…` etiketleri kaynak kurulumun karar ve tasarım kayıtlarıdır — yeni projede karşılığı yoktur,
gerekçe metni yanlarında yazılıdır. Yorumlardaki ve `messagebundle*.properties` başlığındaki `1.3.0` / `1.4.0` sürüm
notları kaynak kurulumun tarihçesidir.

Build + deploy (ölçülmüş üç fark, 2026-11-27, @ui5/cli 4.0.61 · @sap/ux-ui5-tooling 1.30.0):

1. **Build `--output-style Flat` İLE** (`package.json` `build`). `deploy_ui.py` `fiori deploy`u koşar ve o
   CLI `dist/`'i olduğu gibi yükler; varsayılan Namespace düzeni (`dist/resources/<ns-yolu>/`) BSP'ye
   `resources/…` altında gider. `deploy_ui.py` Flat olmayan library dist'inde deploy'u **koşturmaz**.
   `--include-task generateResourcesJson` library'nin `resources.json`'unu üretir (düz build üretmez).
2. **`afterTask: generateLibraryPreload`** (`ui5-deploy.yaml`). Uygulamadaki `generateCachebusterInfo`
   görevi library'de yoktur; `ui5 build --config ui5-deploy.yaml` onunla durur.
3. **Paket `library-preload.js`**: `deploy_ui.py` canlı doğrulamayı bu dosyayla yapar;
   `verify_ui_static_assets.py` kaynak kökü olarak `src/<ns-yolu>`'yu, PULL-BEFORE-EDIT kapısı
   `<lib>/src/<ns-yolu>/**`'yi kullanır (komut: `fetch_ui_source.py … --karsilastir "<lib>/src/<ns-yolu>" --damgala`).

Deploy yine **yalnız** `python core/scripts/deploy_ui.py --app <lib-dizini> --ui-root <ui-root>` ile (std/03 §2.4.1).
Şablonun kendisi `ui5 build` ile derlendi (fixture E1, `UI5_CLI` verildiğinde); gerçek BSP'ye yayın ve launchpad'de
yükleme kaynak kurulumda ölçüldü (S/4HANA, UI5 1.120.23) — **bu şablondan kurulan yeni bir kütüphanede ilk yayın canlı
turla yeniden doğrulanır** (reçete §2). Testler: `tests/fixtures/ui5_library_kipi/run.py` (araç zinciri) ·
`tests/fixtures/ui5_ortak_kutuphane_sablonu/run.py` (şablon tutarlılığı).

## 8. Kütüphane tüketicisi (`app/`) — rapor ekranı

Tam akış (kütüphane kurulumu dahil): `playbook/howto-ui5-ortak-kutuphane.md`. Özet:

1. Backend UI5 sürümünü ölç (§1 adım 1) — **≥ 1.120 değilse `app/` KULLANILMAZ** (§1 adım 0 tablosu).
2. Projede kütüphane var mı: `<source_root>/**/ui/*/src/**/.library`. Yoksa önce `library/`'den kur (reçete §2).
3. `app/` içeriğini `<source_root>/<MODÜL>/<PAKET>/ui/<uygulama>/` altına kopyala; **`surum/` parçası UYGULANMAZ**.
4. Yer tutucuları değiştir (§2): uygulama ns'i + kütüphane ns'i (projedeki kütüphanenin GERÇEK kimliği) +
   `<KUTUPHANE_BSP_KUCUK>` + `<KUTUPHANE_DIZINI_GORELI>`.
5. Kolonları yaz; toplanacak kolonları `List.controller.js` `TOPLANAN` tablosunda işaretle (tutar → para birimi kolonu,
   miktar → ölçü birimi kolonu, birimsiz adet → `"-"`). Tutar/miktar kolonu yoksa ya da FS "toplam yok" dediyse
   tabloyu boşalt ve Toplam düğmesini + `ToplamYoneticisi`/`ToplamMenusu`'nu kaldır (varyant + kolon filtresi kalır).
   Grid artık toplamsızdır, satır modu da değişir: view'dan `visibleRowCountMode` + `minAutoRowCount` kalkar,
   `onInit`'te `SurumParca.satirModu` çağrılır (reçete §3.1 "Toplam yok kararı" — std/03 §2.6).

| Sözleşme maddesi | Dosya |
|---|---|
| `sap.ui5.dependencies.libs["<kütüphane>"] = {}` (lazy DEĞİL) + `ortak` ResourceModel (`<kütüphane>.messagebundle`) | `webapp/manifest.json` |
| resource-roots kütüphane kökü (`/sap/bc/ui5_ui5/sap/<bsp-küçük>/`) — yoksa kütüphane CDN'de aranır, uygulama açılmaz | `webapp/index.html` |
| Yerelde kütüphane: `fiori-tools-servestatic` proxy bloğundan SONRA + `beforeMiddleware: fiori-tools-proxy`; önce `npm run build-lib` | `ui5.yaml` · `package.json` |
| Yaşam döngüsü: `TablePersonalizer` → `ToplamYoneticisi` → `perso.setToplam` → `setModel(…, "tm")` → `ToplamMenusu`; girişte `baslat()`, başka rotada `durdur()`, `onExit` üçünü de `destroy` | `controller/List.controller.js` |
| `rowsUpdated=".onUpdateFinished"` → `rowsGuncellendi()` (tüketici yükümlülüğü) | `view/List.view.xml` · `List.controller.js` |
| Seçim varyantı: `new SecimVaryanti({ view, raporKimligi: Config.SECIM_KIMLIGI, tarihAlanlari, al, kirliMi, uygula, sifirla })` + `baslat()` (★ yalnız doldurur — `_secimUygula` liste isteği / `navTo` YOK) · başlık düğmesi `.onSecimVaryanti` + etiket `{sv>/etiket}` · Temizle → `standart()` · `onExit` → `destroy()` (reçete §3.3) | `controller/Filter.controller.js` · `view/Filter.view.xml` · `util/Config.js` |
| ⭐ **Toplam'lı grid'de satır modu `visibleRowCountMode="Auto"`** — `rowMode` / `SurumParca.satirModu` DEĞİL (aşağıda); "toplam yok" kararında `SurumParca.satirModu` (adım 5) | `view/List.view.xml` |
| Σ satırı (`_rt` = `SUB`/`GT`) vurgusu + gezinme yok | `view/List.view.xml` `rowSettingsTemplate` · `List.controller.js` `onOpen` |

**Toplam'lı grid satır modu (ölçüldü, UI5 1.120.23):** Genel Toplam satırı `fixedBottomRowCount` ile tablonun altına
sabitlenir. Grid `rowMode` (`sap.ui.table.rowmodes.Auto`) ile kurulursa 1.120.23 bu sabitlemeyi yok sayar ⇒ GT satırı
yalnız kaydırınca görünür. Bu yüzden `app/` view'da `visibleRowCountMode="Auto"` + `minAutoRowCount` yazar ve
`SurumParca.satirModu`'yu ÇAĞIRMAZ (1.120 parçası `rowMode` kurar). `visibleRowCountMode` 1.119'da deprecated'dır
ama 1.120'de çalışır. Kütüphanesiz gövde (`app-bagimsiz/`) satır modunu `SurumParca.satirModu` ile kurmaya devam
eder — o gövdede toplam satırı YOKTUR, çatışma yoktur. **Geçerlilik:** kütüphaneli (≥ 1.120) her Toplam'lı grid'de;
gerekçe 1.120.23'te ölçüldü — sonraki sürümde `rowMode` davranışı ölçülüp reçete §8'e
(`playbook/howto-ui5-ortak-kutuphane.md`) işlenene kadar geçerli (std/03 §10.0.2 madde 5).

Ölçüm: §6'daki üç validator + `tests/fixtures/ui5_ortak_kutuphane_sablonu/run.py`. Sınır: `app/` şablonu tarayıcıda
açılarak DENENMEDİ (statik kanıt: validator'lar + `ui5 build` + bağımlılık çözümü); aynı tüketim deseni kaynak
kurulumda rapor uygulamalarında kullanıcı testinden geçti. İlk uygulamada §0 adım 2 tarayıcı turu + Toplam menüsü
(ara toplam aç/kapat, GT satırı kaydırmadan görünür, çok birimli kolonda birim başına Σ) koşulur.
