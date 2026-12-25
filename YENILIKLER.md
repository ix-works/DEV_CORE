# YENİLİKLER — çekirdeği kullananların bilmesi gereken değişiklikler

Bu dosya **tüketici-görünür** değişikliklerin kaydıdır: yeni komut, yeni prosedür, kullanıcının
çalışma biçimini değiştiren kural, elle yapılması gereken bir kurulum adımı. Altyapı ayrıntısı
`governance/infra-changelog.md`'de kalır.

**Nasıl görünür:** `/core-guncelle` raporu, güncelleme öncesi ve sonrası arasında bu dosyaya eklenen
girdileri listeler (`python core/scripts/cekirdek_yenilikler.py --once <sha>`); çekirdek origin'in
gerisindeyken oturum açılışı da gelecek yenilikleri tek satırda söyler.

**Biçim (araç bu başlığı ayrıştırır — değiştirme):** en yeni en üstte;
`## YYYY-MM-DD — <başlık>` + madde işaretli gövde: ne geldi · kimin için · nasıl kullanılır ·
elle yapılacak adım (varsa).

---

## 2026-12-25 — Kullanıcı mesajları beş sorudan geçer; metni AI önerir, siz onaylarsınız

- **Ne geldi:** [`standards/14`](standards/14-kullanici-mesaji-kalitesi.md). Her yeni ya da değişen mesaj, mail, ekran
  uyarısı ve durum metni için: ne oldu ve hangi kayıtta belli mi · üretildiği her durumda doğru mu · önerdiği adım o
  durumda yapılabiliyor mu · teknik olmayan kullanıcı anlar mı · önem derecesi doğru mu.
- **Kimin için:** ekran, mesaj sınıfı ya da mail içeren her geliştirme.
- **Nasıl görünür:** inceleme raporunda değişen her metin için kısa bir tablo olur (metin, üretildiği yer ve koşul,
  değerlendirme, önerilen metin). Yanlış yönlendiren metin işi durdurur; değişmeyen eski metin durdurmaz.
- **Değişen çalışma biçimi:** mesaj metnini artık sizden beklemek yerine AI önerir. Siz açıkça onaylamadan hiçbir metin
  yazılmaz.
- **Elle yapılacak adım:** yok.

## 2026-12-21 — Kesin yasak A daraltıldı: bağımsız Z DDIC adını AI önerir (canlı kontrol + onay)

- **Ne değişti:** ADR 0005'e A12-EK eklendi. Standarda **eklenmeyen** Z DDIC objesinin (domain, DTEL, yapı,
  tablo, tablo tipi, arama yardımı, kilit objesi, SE11 görünümü) adını AI önerir — ama yalnız sistemden kontrol
  ettikten sonra: önce aynı işi gören standart ya da mevcut Z objeyi arar, ad standardına uyar, her adı canlı sistemde
  arar (`adt_search_objects` tip süzgeçsiz; "ulaşılamadı"/belirsiz sonuç "yok" sayılmaz; canlıda aranmamış ad
  sunulmaz), yeni adları ve yeniden kullanılacak mevcut objeyi kanıtıyla liste hâlinde sunar ve sizin açık
  onayınız olmadan obje yaratmaz.
- **Değişmeyen:** standart objeye eklenecek append alanının adını ve o alanın Z DTEL/domain'ini AI hâlâ önermez
  ve yaratmaz; standart objeye eklenen her ek (append yapısı, append arama yardımı, append görünüm, CDS extend) ve
  onun Z alt objeleri de bu kapsamdadır; standart objeler yalnız okunur. Z obje metinleri (açıklama, etiket, mesaj) bu değişikliğin konusu değildir.
- **Neden:** yazılı yasak bağımsız Z DDIC adını da yasaklıyordu; fiilî çalışma biçimi "AI önerir, kullanıcı onaylar" idi.
- **Elle yapılacak adım:** kesin yasak bloğu her projenin kök `CLAUDE.md`'sine damgalı olduğu için güncellemeden sonra
  `python core/scripts/sync_yasaklar.py` koşulur (`/core-guncelle` bu adımı içerir); koşulmazsa `check_kesin_yasaklar`
  FAIL verir ve SAP yazma araçları kapalı kalır.

## 2026-12-19 — Ekran üreteci kurulum paketi çekirdekte

- **Ne geldi:** klasik Dynpro ekranı + GUI status üreten RFC fonksiyonu `ZSD000_FM_SCREEN_GEN`'in
  tam kurulum paketi: [`playbook/templates/screen-gen/`](playbook/templates/screen-gen/README.md) — FM kaynağı,
  iki yapı + iki tablo tipi, metin havuzu, kurulum sırası, duman testi. Eskiden kaynak yalnız onu
  geliştiren projede vardı; üreteci taşımayan bir sistemde ajan FM'i kuramıyordu.
- **Kimin için:** klasik rapor/diyalog programına ekran üretecek ve sisteminde bu FM olmayan her proje.
- **Nasıl kullanılır:** ajan FM'i sistemde bulamazsa durur ve kurulumu önerir; paket adını ve açık
  transport isteğini (K) sizden ister. Kurulum: `python core/scripts/deploy_common_package.py --kaynak cekirdek --package <HEDEF_PAKET> --transport <TR>`
  (önce aynı komut `--dry-run` ile, elle adımlardan sonra `--kaynak cekirdek --dogrula`). Araç paketin objelerinden
  biri sistemde zaten varsa ya da projenin dili Türkçe değilse hiçbir şey yazmadan durur; paket metinleri yalnız Türkçedir.
- **Davranış:** çekirdek kopyasında donör verilmezse standart `SAPLKKBL/STANDARD` kullanılır (F3/Shift+F3/F12 →
  BACK/EXIT/CANCEL). `IV_MODE` harf duyarsız; tanınmayan kip `EV_RC=302` ile reddedilir. WRITE, programa
  sonradan eklenmiş menüleri korur.
- **Elle yapılacak (kurulumda, iki adım):** ① SE37'de FM'i *Uzaktan çağrılabilir modül* yapın ② fonksiyon
  grubunun metin sembollerini (M01–M07) girin — metinler ve adımlar README'de. Bu ikisi yapılmadan araç
  `exit 3` (TAMAM DEĞİL) döner; `/sap/bc/soap/rfc` hizmeti SICF'te etkin olmalıdır.
- **Sınır:** varsayılan donörle üretilen ekrana `MENU` kipi uygulanamaz (`EV_RC=314`) — README.

## 2026-12-13 — Oturum komutları: `/basla` · `/gunsonu` · `/otonom`

- **Ne geldi:** günlük çalışmanın üç ucu prosedüre bağlandı. Komut adını yazmak şart değil —
  "nerede kaldık", "gün sonu yap", "ben kalkıyorum devam et" aynı prosedürü başlatır. Katalog: [`KOMUTLAR.md`](KOMUTLAR.md).
  - `/basla [PAKET]` — açılış raporu: depolar, önceki gün sonu tamam mı, aktif paket, üç kovada açık işler.
  - `/gunsonu` — sırası sabit gün sonu; iş listesi ayrı adım ve **önce→sonra tablosu**; sonda kapanış tablosu.
  - `/otonom [hedef | bitir]` — kalkmadan sözleşme + tüm sorular; yokken bütçeli çalışma; dönüşte tur raporu.
    Mod kullanıcının ilk mesajıyla kapanır. Varsayılan: PR açılır, merge edilmez.
- **Yeni araçlar:** `oturum_durumu.py --acilis | --kapanis` (salt okur durum tablosu) ·
  `gecici_temizlik.py` (`.tmp` listeleme; `--sil` tek onaylı silme) · `cekirdek_yenilikler.py`.
- **Geçici dosya düzeni:** oturum işi `.tmp/is/<YYYY-MM-DD>-<konu>/` altına; `.tmp/` kökü araç durum dosyalarına ait.
- **Kural değişikliği:** CLAUDE.core §1.1'deki uzun gün sonu maddesi [`playbook/howto-gun-sonu.md`](playbook/howto-gun-sonu.md)'ye taşındı (içerik korunarak).
- **Elle yapılacak (mevcut projeler):** silme aracı yalnız şu kural projede varsa siler — `.claude/settings.json`
  `permissions.ask` listesine ekleyin: `"Bash(python core/scripts/gecici_temizlik.py --sil:*)"` (ve aynı biçimde
  `python3` · `py` · `py -3` önekli üç satır — şablondaki dört satır).
  Yeni kurulumlar şablondan alır. Kural yoksa araç silmeyi reddeder, listeleme çalışır.
