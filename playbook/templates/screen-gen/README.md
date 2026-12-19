---
applies_to: [s4_private]
layer: L3
scope: project-wide
type: template
---
# Ekran üreteci — çekirdek kurulum paketi (`ZSD000_FM_SCREEN_GEN`)

Klasik bir programa Dynpro ekranı + GUI status üreten RFC fonksiyonu `ZSD000_FM_SCREEN_GEN`'in
(kullanım: [`../../howto-dynpro-gui-status-generation.md`](../../howto-dynpro-gui-status-generation.md))
**boş bir S/4HANA sistemine kurulması** için gereken her şey bu klasördedir. Kaynak, çalışan bir
S/4HANA 2025 kurulumunun **2026-12-19 aktif sürümünden** alınmıştır (demo adlandırma `ZSD000_*`);
kaynaktan farkı yalnız aşağıdaki **Bilinçli farklar** tablosundadır.

**Ne zaman okunur:** üreteci çağırmadan önce FM'in hedef sistemde olmadığı görüldüğünde
(howto'nun baş notu). ⛔ Kurulum SAP'ye yazar: **DUR → kullanıcıya bu paketi kurmayı öner →
paketi ve AÇIK transport isteğini (K) KULLANICIDAN iste → onayla kur.** Transport ya da paket
YARATILMAZ (ADR 0005-C); paket yoksa kullanıcı yaratır.

## Objeler (kurulum sırası = bağımlılık sırası)

| # | Obje | Tür | Açıklama (TR, kaynak kurulumdan) | Dosya | Nasıl kurulur |
|---|---|---|---|---|---|
| 1 | `ZSD000_S_SCREEN_BUTTON` | yapı | Ekran ureteci: app-toolbar buton tanimi | `ZSD000_S_SCREEN_BUTTON.tabl.abap` | araç |
| 2 | `ZSD000_S_SCREEN_FIELD` | yapı | Ekran ureteci: dynpro alan tanimi | `ZSD000_S_SCREEN_FIELD.tabl.abap` | araç |
| 3 | `ZSD000_TT_SCREEN_BUTTON` | tablo tipi | Ekran ureteci: app-toolbar buton listesi | `kurulum.json` | araç (SE11 yedeği §Tablo tipleri) |
| 4 | `ZSD000_TT_SCREEN_FIELD` | tablo tipi | Ekran ureteci: dynpro alan listesi — **ÖNERİ**: kaynak kurulumda bu tipin açıklaması BOŞTU; kurulumdan önce kullanıcı onaylar ya da `--tt-field-aciklama "<metin>"` ile kendi metnini verir (ADR 0005-D) | `kurulum.json` | araç (SE11 yedeği §Tablo tipleri) |
| 5 | `ZSD000_FG_SCREEN_GEN` | fonksiyon grubu | Ekran/GUI status ureteci (screen-gen) | `LZSD000_FG_SCREEN_GENTOP.abap` · `SAPLZSD000_FG_SCREEN_GEN.abap` (yalnız karşılaştırma) | araç |
| 6 | `ZSD000_FM_SCREEN_GEN` | fonksiyon modülü | Dynpro ekran + GUI status ureteci (C1, RFC) | `ZSD000_FM_SCREEN_GEN.func.abap` | araç (kaynak + aktivasyon) |
| 7 | `ZSD000_FG_SCREEN_GEN` metin havuzu | metin sembolleri M01–M07 | — | `textpool/symbols.txt` | **elle** (§Metin havuzu) |
| 8 | `ZSD000_FM_SCREEN_GEN` RFC özelliği | Remote-Enabled | — | — | **elle** (§RFC) |
| 9 | `/sap/bc/soap/rfc` | SICF hizmeti | standart SAP hizmeti — kurulmaz, **etkin olmalı** | — | kullanıcı / Basis (§SOAP-RFC) |

Yapı ve tablo tipi tanımları kaynak kurulumdan birebir alınmıştır: yapı alanlarının tipleri
standart SAP veri elemanlarıdır (`gui_func`, `scrfname` …); tablo tipleri satır tipi = yapı,
standart tablo, standart anahtar, benzersiz olmayan. Fonksiyon grubunun TOP include'u ve ana
programı fonksiyon grubu yaratılınca SAP'nin kendi iskeletiyle oluşur; buradaki iki dosya
yalnız kurulumdan sonra karşılaştırmak içindir (kullanıcı include'u yoktur). Dosyalar depoda LF
saklanır; Windows checkout'unda CRLF görünebilir — araç dosyayı satır sonu normalize ederek okur
(SAP'ye LF gider). ABAP içinde Türkçe karakter yalnız yorumlarda ve metin havuzundadır.

## Kurulum

```
# 1) Plan — SAP'ye dokunmaz; paket dosyalarını ve proje dilini de doğrular
python core/scripts/deploy_common_package.py --kaynak cekirdek --package <HEDEF_PAKET> --dry-run
# 2) Kurulum — <HEDEF_PAKET> ve <TR> (açık K isteği) KULLANICIDAN gelir
python core/scripts/deploy_common_package.py --kaynak cekirdek --package <HEDEF_PAKET> --transport <TR>
# 3) Elle adımlardan sonra doğrulama — SALT-OKUR, hiçbir şey yazmaz
python core/scripts/deploy_common_package.py --kaynak cekirdek --dogrula
```

`--kaynak cekirdek` **yalnız bu klasördeki objeleri** kurar; projenin dizinine hiç bakmaz ve
`--package` yalnız **hedef SAP paketidir** (proje CDS'i, programı ya da projenin FM kaynağı
yazılmaz). Planda görünen satırlar yazılacak objelerin tam listesidir. `--kaynak` verilmezse
araç eski davranışla projenin ortak paketini kurar (`--kaynak proje`, varsayılan).
Sıra: yapılar (yarat + aktive) → tablo tipleri (yarat + aktive) → fonksiyon grubu → FM kabuğu →
FM kaynağı (kilit → PUT → aktivasyon) → metin havuzunu **okur** → RFC özelliğini **okur**.

**Araç yazmadan önce durur (`[DUR]`, çıkış 4, hiçbir obje yazılmaz):**
- Altı objeden (iki yapı, iki tablo tipi, fonksiyon grubu, FM) **biri bile SAP'de zaten varsa**
  — projenin kendi kopyası otoritedir (§Bilinçli farklar); başka pakette duran bir fonksiyon
  grubuna FM yazıp "TAMAM" demek de böylece önlenir. Varlık salt-okur ölçülür (FM:
  `read_function_module`; diğerleri: `object_exists`). Kontrol için `--dogrula`; çekirdek
  kopyasını bilerek yazmak için kullanıcı onayıyla `--uzerine-yaz`. Varlık okunamazsa da durur.
  `--uzerine-yaz` **yalnız iki yapıyı ve FM'i yeniden yazar**; var olan tablo tipine ve fonksiyon
  grubuna dokunmaz (tanımı ve paketi değişmez, çıktı "önceden vardı — yaratılmadı" der). Yarıda
  kalmış bir kurulumu yeniden koşmak da (ör. FM aktivasyonu FAIL → düzelt → tekrar) bu bayrağı
  ister, çünkü ilk koşu yapıları ve fonksiyon grubunu yaratmıştır.
  Dry-run SAP'ye bağlanmaz, bu yüzden varlığı ÖLÇMEZ — planda bunu söyleyen satır vardır.
- Projenin `master_language`'i **TR değilse** (§Dil). Bilerek TR kurmak için `--tr-metin-kabul`.

**Çıkış kodu:** `0` = kurulum TAMAM · `1` = en az bir obje kurulamadı, paket bozuk ya da
`--package`/`--transport` eksik · `3` = objeler var ama **EKSİK ADIM** kaldı (metin havuzu, RFC,
etkin olmayan obje) — kurulum **TAMAM DEĞİL** · `4` = DUR (yukarıdaki ön koşullar).
Dry-run planı iki elle adımı `[ MANUEL] … EKSİK ADIM` satırı olarak zaten gösterir.

**TAMAM ölçütü (üçü birden):** ① `--dogrula` `0` döndü — tüm objeler SAP'de var ve etkin, metin
havuzu paketle aynı, `processingType="rfc"` ② duman testi `EV_RC=302` döndü (§Duman testi)
③ hiçbir adım "ÖLÇÜLEMEDİ" kalmadı. Biri eksikse kurulum bitmiş sayılmaz ve kullanıcıya bu adımla
raporlanır.

### Dil (kayıtlı karar, 2026-12-19)

Bu paketin metinleri — obje açıklamaları, metin havuzu (M01–M07) ve FM içindeki sabit metinler —
**yalnız Türkçedir.** ADR 0005-D Z'li objenin metnini projenin `master_language`'inde ister; bu
yüzden araç `project.yaml` `master_language`'ini okur ve TR değilse (ya da alan yoksa) durur.
TR dışı bir projede kullanıcıya iki yol sunulur: ① TR kurulumu kabul edip (`--tr-metin-kabul`)
metinlerin hedef dil çevirisini sonradan SE63'te eklemek ② objeleri hedef dilde oturum açarak
SE11/SE37'de elle yaratmak, FM kaynağını bu klasörden almak. İki yolun da sonucu **ÖLÇÜLMEDİ**;
karar kullanıcınındır, ajan TR dışı metin uydurmaz.

### Tablo tipleri — araç kuramazsa SE11 yedeği

SE11 → *Veri türü* `ZSD000_TT_SCREEN_BUTTON` (sonra `ZSD000_TT_SCREEN_FIELD`) → **Yarat** →
**Tablo tipi** → kısa açıklama (yukarıdaki tablo) → *Satır tipi*: `ZSD000_S_SCREEN_BUTTON`
(`ZSD000_S_SCREEN_FIELD`) → *Başlatma ve erişim*: **Standart tablo** → *Anahtar*: **Standart
anahtar**, **Benzersiz değil** → Kaydet (paket + K isteği) → Etkinleştir. Değerler `kurulum.json`
ile aynıdır. SE11 ekran adlarının Türkçe karşılıkları **ÖLÇÜLMEDİ**.

### Metin havuzu (elle — araç YAZAMAZ)

Fonksiyon grubu metin havuzuna ADT'den yazma yolu ölçülmedi (`push_textpool.py` yalnız
program yazar). Metinler **yalnız MENU ve CUA_READ kiplerinin** mesajlarıdır; WRITE / READ /
DELETE metin havuzu kullanmaz.

1. SE37 → `ZSD000_FM_SCREEN_GEN` → **Değiştir**.
2. Menü **Git → Metin öğeleri** (İngilizce arayüz: *Goto → Text Elements*) → **Metin sembolleri** sekmesi.
3. Aşağıdaki yedi satırı gir — Sembol, Metin, en büyük uzunluk (`mLen`) tablodaki gibi:

| Sembol | Metin (kopyalanabilir) | mLen |
|---|---|---|
| `M01` | `Mevcut CUA okunamadı; hiçbir veri yazılmadı.` | 44 |
| `M02` | `MENU: Request ve başlık dolu, tek status ve mevcut menü tabloları boş olmalıdır; yazılmadı.` | 91 |
| `M03` | `MENU: İstenen GUI durumu bulunamadı; yazılmadı.` | 47 |
| `M04` | `MENU: Program verilen request içinde kayıtlı değil; yazılmadı.` | 62 |
| `M05` | `MENU: En az 1, en çok 15 mevcut fonksiyon desteklenir; yazılmadı.` | 65 |
| `M06` | `MENU: CUA yazımı başarısız.` | 27 |
| `M07` | `Menü eklendi; fonksiyon sayısı` | 30 |

4. **Kaydet** (transport sorulursa aynı K isteği) → **Etkinleştir**.
5. `--dogrula` koş: `metin havuzu doğrulandı (7 sembol)` satırı görünmeli.

**Yedek yol (ÖLÇÜLMEDİ):** SE37 menüsü metin öğelerine götürmezse SE38 → program
`SAPLZSD000_FG_SCREEN_GEN` → **Metin öğeleri** → **Değiştir** aynı fonksiyon grubu havuzunu açar;
3.–5. adımlar aynıdır.

Aynı metinler makine-okunur biçimde `textpool/symbols.txt`'tedir (`push_textpool` symbols biçimi:
`@MaxLength:NN` + `SYM=metin`, boş satır ayraç).

**Metin havuzu yoksa ne olur:** FM çalışır, yalnız şu dönüşlerde `EV_MESSAGE` boş ya da yarım gelir
(`EV_RC` yine doğrudur): `311–313` (M01) · `314` (M02) · `315` (M03) · `316` (M04) · `317` (M05) ·
`321–323` (M06) · MENU başarısı `0` (M07 öneki boş, `: <sayı> (<ad>); generate=0.`). `318` ve
WRITE/READ/DELETE mesajları kodda sabit metindir, etkilenmez.

### RFC (elle — araç YAZAMAZ)

ADT'den RFC özelliğini yazma yolu ölçülmedi. SE37 → `ZSD000_FM_SCREEN_GEN` → **Değiştir** →
**Özellikler** sekmesi → İşlem türü: **Uzaktan çağrılabilir modül** (*Remote-Enabled Module*) →
Kaydet → Etkinleştir. **Doğrulama:** `--dogrula` koş → `RFC doğrulandı
(processingType=rfc)`; ya da SQL ile `SELECT funcname, fmode FROM tfdir WHERE funcname =
'ZSD000_FM_SCREEN_GEN'` → `FMODE = 'R'`. Kaynak kurulumdaki değerler: `processingType="rfc"`,
`rfcScope="notClassified"`, `rfcVersion="any"`, `releaseState="notReleased"`.

### SOAP-RFC hizmeti

Üreteç `/sap/bc/soap/rfc` üzerinden **dialog bağlamında** çağrılır (neden: howto §1). Hizmet
standart SAP'dir; SICF'te etkin değilse çağrı 403/404 döner. Etkinleştirmek bir sistem
ayarıdır — **kullanıcıya / Basis'e bildirilir**, ajan yapmaz. Doğrulama: duman testi.

### Duman testi (hiçbir şey YAZMAZ)

Tam zarf — yalnız `IV_PROGRAM` ve `IV_MODE` gönderilir; `IV_TRANSPORT` gönderilmez (bu çağrı
yazmaz). Howto §1 iskeletinin `WRITE` guard'ı burada YOKTUR, çünkü bu zarf WRITE değildir;
`<<` guard'ı aynen durur. Kopyalayıp `<CORE>`'u çekirdek yoluyla değiştir:

```python
import re, sys; sys.path.insert(0, r"<CORE>\scripts")
import sap_adt_lib as L
c = L.SAPADTClient()                       # bağlantı .conn_adt'den; URL/kullanıcı GÖMÜLMEZ

CALL = {"IV_PROGRAM": "ZSD000_YOKPROBE", "IV_MODE": "HAYIR"}   # 2. satır için IV_MODE = "READ"
inner = "".join(f"<{k}>{v}</{k}>" for k, v in CALL.items())
body = ('<?xml version="1.0" encoding="utf-8"?>'
        '<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"'
        ' xmlns:urn="urn:sap-com:document:sap:rfc:functions"><soapenv:Body>'
        f'<urn:ZSD000_FM_SCREEN_GEN>{inner}<IT_FIELDS></IT_FIELDS><IT_BUTTONS></IT_BUTTONS>'
        '</urn:ZSD000_FM_SCREEN_GEN></soapenv:Body></soapenv:Envelope>')
assert "<<" not in body, "placeholder KALDI — DUR"
assert "<IV_TRANSPORT>" not in body and "<IV_MODE>WRITE<" not in body   # duman testi yazmaz
r = c.session.post(f"{c.url}/sap/bc/soap/rfc?sap-client={c.client}&sap-language=TR",
                   data=body.encode("utf-8"),
                   headers={"Content-Type": "text/xml; charset=utf-8", "SOAPAction": ""},
                   timeout=120)
m = re.search(r"<EV_RC>\s*(\d+)\s*</EV_RC>", r.text)
print(r.status_code, "EV_RC =", m.group(1) if m else "YOK", "|", r.text[:300])
```

| Çağrı | Beklenen | Neyi kanıtlar |
|---|---|---|
| `IV_PROGRAM='ZSD000_YOKPROBE'`, `IV_MODE='HAYIR'` | HTTP 200 + `EV_RC=302` | hizmet etkin + FM RFC + bu sürüm (IV_MODE beyaz listesi). Z/Y guard'ı (`301`) beyaz listeden ÖNCE koşar ⇒ program adı Z ile başlamalı |
| `IV_PROGRAM='ZSD000_YOKPROBE'`, `IV_MODE='READ'` | `EV_RC≠0` (`RPY_DYNPRO_READ` `not_found` ⇒ `2` beklenir — **ÖLÇÜLMEDİ**) | okuma kipi; program yok |
| `IV_PROGRAM=<GUI status'u olan bir Z program>`, `IV_MODE='CUA_READ'` | `EV_RC=0`, `EV_MESSAGE` = CUA'nın XML'i | CUA okuma (sistemde böyle bir program yoksa atlanır) |

HTTP 403/404 → SOAP-RFC hizmeti etkin değil (§SOAP-RFC) · `EV_RC` yok + SOAP hatası "function
not found / not remote" → FM yok ya da RFC değil (`--dogrula`). Zarfın kendisi bu kurulumda koşulmadı;
§1 iskeletinden türetildi (**ÖLÇÜLMEDİ**).

## Varsayılan donör ve `EV_RC=120`

`IV_SRC_PROG` **boş** verilirse donör `SAPLKKBL`, `IV_SRC_STATUS` boş ya da imza varsayılanı
`'STATUS_0100'` ise `STANDARD` olur (FM, *DONÖR COZUMLEMESI* bloğu). `SAPLKKBL/STANDARD` "legacy
donör"dür: `l_legacy_donor` yalnız `iv_src_prog = c_legacy_prog AND iv_src_status =
c_legacy_status` iken `abap_true` olur ⇒ `IV_NAV_REMAP=' '` (otomatik) bu donörde remap'i açar
ve F3 / Shift+F3 / F12 → `BACK` / `EXIT` / `CANCEL` üretilir — çekirdek şablonlarının
(`../classic-alv-list.prog.abap`, `../classic-dynpro-dialog.prog.abap`) PAI'si bunu bekler.

**Bilinen sınır:** `IV_SRC_PROG` boşken **açıkça** `IV_SRC_STATUS='STATUS_0100'` gönderen çağrı
imza varsayılanından ayırt edilemez ve `STANDARD`'a çekilir. Hangi ikilinin uygulandığı her
WRITE çağrısında `EV_MESSAGE`'ın `donor=<program>/<status>` token'ında görünür — kanıt odur.

**`EV_RC=120` ne zaman:** donör program+status ikilisi bulunamadığında (CUA'ya hiçbir şey
yazılmaz). Örnek: `IV_SRC_PROG=<hedefin kendisi>` + varsayılan status (`STATUS_0100` ≠ üretilen
`STAT<dynnr>`), ya da sistemde olmayan bir donör. Donörsüz çağrı bu kurulumda `120` VERMEZ
(`SAPLKKBL/STANDARD` standart ALV liste status'üdür; kaynak kurulumda ölçüldü, başka sistemde
**ÖLÇÜLMEDİ** — duman testinden sonra ilk WRITE'ın `donor=SAPLKKBL/STANDARD` + `rc` değerine bak).

**MENU kipi bu donörle üretilen ekranda ÇALIŞMAZ.** `IV_MODE='MENU'` yalnız fonksiyon geçerlilik
listesi (`act`) **boş**, tek status'lü programa menü ekler; aksi hâlde yazmadan `EV_RC=314` döner
(FM *MENU* ön koşulu, `act IS NOT INITIAL`). `SAPLKKBL/STANDARD` kökenli status'ün `act` tablosu
doludur (kaynak kurulumda `ACT 116/117` ölçüldü — howto §2.1), yani çekirdek varsayılan donörüyle
üretilen ekrana MENU uygulanamaz. MENU için `act` tablosu boş bir donör gerekir; çekirdek böyle bir
donör tanımlamaz — kullanıcıyla belirlenir. Bu sonuç koddan ve ölçülen `act` sayısından
türetildi; SAPLKKBL kökenli bir ekrana MENU çağrısı **ÖLÇÜLMEDİ**.

## Bilinçli farklar (kaynak kurulum ↔ bu kopya)

| Yer | Kaynak kurulum | Bu kopya | Neden |
|---|---|---|---|
| `c_def_src_prog` | kaynak kurulumun bir müşteri raporu (`&F2..&F5`, 4 fonksiyon) | `'SAPLKKBL'` | o rapor başka sistemde yok ⇒ donörsüz çağrı `120` verirdi (kullanıcı kararı 2026-12-19) |
| `c_def_src_status` · `c_sig_src_status` + *DONÖR COZUMLEMESI* içindeki status çekimi | yok | `'STANDARD'` · `'STATUS_0100'` | yalnız program atanırsa `SAPLKKBL/STATUS_0100` aranırdı ⇒ remap kapalı + `120` riski. İmza DEĞİŞMEDİ (16 parametre) |
| Yorumlar | müşteri obje/paket/kişi adları | nötr tarif + kopya başlığı | çekirdek PUBLIC'tir |

Başka hiçbir satır farklı değildir (davranış, imza, `EV_RC` bantları, metin sembolleri aynı).
Projede üretecin kendi kaynağı varsa o otoritedir — kurulum aracı kit objelerinden biri SAP'de varken `--uzerine-yaz`
olmadan yazmaz; bu kopya projeninkine göre **güncellenmez** — iki
kopya arasında eşlik kapısı bilinçli olarak YOKTUR (ADR 0019). Kopyayı tazelemek: yeni aktif
kaynağı al, yukarıdaki üç farkı yeniden uygula, `tests/fixtures/screen_gen_kurulum` koş.

## Sürüm sınırı

Ölçüldü: S/4HANA 2025 (`s4_private`, TR oturum). Başka sürüm ve profil **ÖLÇÜLMEDİ**. FM standart
ama yayınlanmamış SAP_BASIS fonksiyonları çağırır (`RPY_DYNPRO_*`, `RS_CUA_INTERNAL_*`,
`RS_SCRP_DELETE`) ve klasik Dynpro/SAP GUI ister ⇒ `s4_public` / `btp_abap`'ta kurulamaz. Yapı
kaynağı `define structure` ADT kaynak düzenleyicisi ister; sistem bunu sunmuyorsa iki yapı SE11'de
dosyadaki alan listesiyle elle yaratılır, kalan adımlar aynıdır.

## Doğrulanmamış kısımlar

- FG metin havuzu okuma ucunda `?version=active` ölçülmedi — araç parametresiz okur; SE80'de
  etkinleştirilmeden kaydedilmiş metinler bu okumada görünebilir (kurulum adım 4'te Etkinleştir).
- SE37 menü etiketlerinin Türkçe karşılıkları bu kurulumda ölçülmedi (İngilizce karşılıklar verildi).
- Metin havuzu ve RFC özelliği için ADT yazma yolu ölçülmedi — bu yüzden elle.
- `ZSD000_TT_SCREEN_FIELD` açıklaması bir öneridir (kaynakta boştu); `--tt-field-aciklama` ile
  kullanıcının metni verilir.
- `--dogrula`'nın etkinlik denetimi `/activation/inactiveobjects` listesini ad + tip ile süzer;
  bu dört obje türünün listede hangi tip koduyla göründüğü canlıda ölçülmedi (ad + ana tip
  karşılaştırılır).
- Metin havuzunun SE38 yedek yolu ve SE11 tablo tipi ekran adları ölçülmedi.
- **Bilinçli farklar satırları (donör çözümleme IF bloğu + iki yeni sabit; FM kopyasının kaynaktan
  yorum dışı farkı yalnız bu 7 satırdır) hiçbir sistemde derlenmedi.** İlk kurulumda FM aktivasyonu
  bu satırların ilk sözdizimi kontrolüdür (inline sözdizimi kontrolü denendi, SAP'ye
  ulaşılamadı — ÖLÇÜLMEDİ). Aktivasyon FAIL olursa: ① araç çıktısındaki / SE37'deki hata satırını
  oku ② hata bu 7 satırdaysa (`c_def_src_status`, `c_sig_src_status`, *DONÖR COZUMLEMESI*
  içindeki iç `IF iv_src_status …`) iç IF bloğunu ve iki sabiti kaldırıp `c_def_src_prog`'u
  bırakmak kaynak kurulumun davranışına döner; bu durumda üreteç çağrılarında `IV_SRC_PROG` ve
  `IV_SRC_STATUS` **açıkça** verilir (howto §2.1 zaten bunu ister) ③ hata başka satırdaysa kopya
  ile kaynak kurulum aynıdır — sürüm farkıdır (§Sürüm sınırı), kullanıcıya bildir.
- Duman testi 2. satırının `EV_RC` değeri ölçülmedi.
- Kurulum aracının çekirdek dalı SAP'ye karşı uçtan uca koşulmadı; sahte istemciyle çağrı sırası,
  transport ve kaynak bütünlüğü ölçüldü (`tests/fixtures/screen_gen_kurulum`). İlk gerçek kurulum
  sonucu bu bölüme yazılır.
