---
applies_to: [all]
layer: L2
scope: project-wide
applies-to: both
version: 1.0
last-updated: 2026-12-25
status: active
---

# Kullanıcı Mesajı Kalitesi — beş soru

> **Ne:** Kullanıcının gördüğü her yeni ya da değişen mesaj aşağıdaki beş sorudan geçer. Metni AI önerir,
> kullanıcı açıkça onaylar, sonra yazılır.
> **Neden:** Eski kurallar mesajın biçimine bakıyordu (73 karakter, envanterde mi, yer tutucu numaralı mı).
> Biçimi doğru bir metin yine de yanlış yönlendirebilir; §6'daki beş vaka bağımsız incelemelerden geçmiş,
> kullanıcı testinde yakalanmıştı.
> **Ne zaman:** mesaj metnini **tasarlarken** (TS mesaj envanteri), **yazarken** (mesaj sınıfı, i18n, mail) ve
> **incelerken** (bug-expert). Mesajın üretildiği koşulu değiştirirken de.
> **Nerede:** kanonik metin bu sayfadır. Atıf veren maddeler: BE-90 (backend) · FE-59 (ekran) · DOC-TS-09 (TS).
> **Güç:** MUST (yargı maddesi; §7). **Prior-art (2026-12-25):** biçim kuralları var (DOC-TS-05, 73 karakter), hatanın
> gizlenmemesi var (BE-53 · FE-21 · BE-74), mailde sayı biçimi var (`playbook/howto-abap-email.md` §3.4); metnin
> içeriğine bakan kural yoktu.

## 1. Kapsam

**Girer:** mesaj sınıfı metni · mail ve bildirim metni · ekran (i18n) mesajı, uyarısı ve onay sorusu · kullanıcının
gördüğü durum metni (domain sabit değeri, kodun ürettiği durum yazısı).

**Girmez:** alan etiketi, kolon başlığı, düğme adı · yalnız geliştiricinin okuduğu teknik günlük · kod yorumu.

| Metnin durumu | Uygulama |
|---|---|
| Yeni ya da bu işte değişti | Beş soru zorunlu; bulgu bağlayıcıdır |
| Metin aynı, ama bu iş onu **yeni bir yerde ya da koşulda** ürettiriyor | 2. ve 3. soru zorunlu: metin yeni koşulda yanlışsa hatayı bu iş doğurmuştur |
| Metin de üretildiği koşullar da aynı | Bulgu yalnız "önceden var" / öneri olarak yazılır, işi bloklamaz |

## 2. Beş soru

1. **Ne oldu ve hangi kayıtta, belli mi?** Mesaj olayı ve kaydı (belge no, malzeme, satır) söyler.
   "İşlem başarısız" yetmez.
2. **Metin, üretildiği HER durumda doğru mu?** Mesaj numarasının ya da i18n anahtarının kodda üretildiği bütün
   yerler bulunur, her birinin koşulu okunur. Bir koşulda bile yanlışsa metin değişir ya da mesaj ikiye ayrılır.
3. **Önerdiği adım o durumda gerçekten yapılabiliyor mu?** Metin bir düğme ya da işlem öneriyorsa o kayıt
   durumunda açık olduğu koddan doğrulanır; birden çok adım varsa sırası da.
4. **Teknik olmayan kullanıcı anlar mı?** Ham durum kodu, sınıf/tablo/alan adı ve kullanıcının dilinde karşılığı
   olan yabancı terim yazılmaz. Sayı ve tarih kullanıcının okuduğu biçimdedir: tam sayı adet "20" yazılır,
   "20,000" değil. Kullanıcının kendi işinde kullandığı terim (ekranda gördüğü belge türü gibi) serbesttir.
5. **Önem derecesi doğru mu?**
   - İşlem **başarılıysa** kullanıcıyı boşuna endişelendiren satır gösterilmez. Standart BAPI/SAP mesajları da buna
     girer: olduğu gibi aktarılmaz, kullanıcının bir şey yapması gereken uyarı kalır, gerisi süzülür.
   - İşlem **hatalıysa** gerçek sebep gizlenmez: SAP'nin hata mesajları gösterilir (BE-53 · FE-21 · BE-74).
     Dördüncü soru bunu iptal etmez; anlaşılır bir cümle öne konur, sistem mesajı ayrıntı olarak yanında durur.
   - Süzülen satır **günlükte her zaman durur**.

## 3. Metni kim yazar

- **AI önerir**, beş soruya göre ve ≤ 73 karakter gibi biçim sınırları içinde. Öneri; metni, üretildiği koşulu ve
  kullanıcının yapacağı işi birlikte gösterir.
- **Kullanıcı açıkça onaylar.** "Devam et" gibi genel bir cümle metin onayı değildir. Onaysız metin SAP'ye, i18n
  dosyasına ya da mail gövdesine yazılmaz; "şimdilik geçici metin" de yazılmaz.
- Öneriler tek listede, tasarım aşamasında onaya gider; build ortasında doğan mesaj işi durdurur.
- Zaten onaylı bir kaynaktan **birebir** alınan metin (onaylı TS/FS) yeniden onaya gitmez; kaynağı yazılır. Beş soru
  yine uygulanır, çünkü başka bir koşulda doğru olan metin burada yanlış olabilir.
- İnceleyenin önerdiği metin de öneridir: düzeltme turunda onay alınmadan yazılmaz.

ADR 0005 ile ilişki: kategori D metnin **dilini, dolu olmasını ve doğrulanmasını** şart koşar; kimin önereceğini
söylemez. A12-EK obje **adlarıyla** ilgilidir, metinleri kategori D'ye bırakır.

## 4. İnceleme (bug-expert) — metin tablosu

Kapsama tablosuna ek olarak, kapsamdaki her metin için bir satır:

| Metin / no | Üretildiği yer ve koşul | Değerlendirme | Önerilen metin |
|---|---|---|---|
| 012 "Kayıt &1 zaten var, önce iptal edin" | `<sınıf>-><metot>` — aynı anahtar bulundu, durum fark etmiyor | F3 (soru 3: tamamlanmış kayıtta iptal kapalı) | "Kayıt &1 zaten işlendi; yeni işlem gerekmez" |

- **Yeri:** kapsama tablosunun altında, kendi başlığıyla ve arada boş satırla. Kapsama tablosundaki BE-90 / FE-59 /
  DOC-TS-09 satırı yine zorunludur; kanıt sütunu buraya gönderir ("metin tablosu: 6 metin, 1 bulgu").
- **Sütun adı `ID` olmaz, ilk hücreye checklist kimliği yazılmaz:** `checklist_check.py --verify-report` böyle bir
  tabloyu kapsama tablosu sanar.
- **Değerlendirme değerleri:** `UYGUN` · `F<n>` (bulgu numarası + hangi soru) · `ÖNCEDEN VAR` · `ÖLÇÜLEMEDİ` + neden.
- **Depoda dosyası olmayan metin:** mesaj sınıfı ve domain metninin çoğu zaman diff'te dosyası yoktur, program da
  bu durumda BE-90'ı listelemez. İşte metin değiştiği biliniyorsa canlıdan okunur (`adt_msgclass_read`; domain için
  `DD07T`) ve tabloya yine girer.

## 5. Şiddet

| Bulgu | Şiddet |
|---|---|
| Üretildiği bir durumda yanlış (soru 2) · yapılamayan adım öneriyor (soru 3) · yanlış okunan sayı ya da tarih · hatayı başarı gibi gösteriyor | HIGH (HATA) |
| Ne olduğu ya da hangi kayıt olduğu anlaşılmıyor · teknik terim, ham kod · başarılı işlemde boşuna endişe veren satır | MEDIUM |
| Doğru ve anlaşılır, ama yazım ya da cümle bozukluğu var | LOW |
| Hatanın gerçek sebebi gizleniyor | BE-53 / FE-21 / BE-74'ün kendi şiddeti (çift bulgu yazılmaz) |

Yalnız zevke dayalı "şöyle daha güzel olurdu" bulgu değildir.

## 6. Ölçülmüş vakalar (2026-12-25, bir projede)

Hepsi bağımsız incelemelerden geçti, kullanıcı testinde yakalandı.

| Soru | Vaka |
|---|---|
| 3 | Mükerrer kayıt bildirimi, eski kayıt tamamlanmışken kapalı olan İptal düğmesini öneriyordu |
| 2 | İptal uyarısı "belgeler otomatik silinir" diyordu; mükerrer kayıtta silinmiyordu |
| 5 | Başarılı işlemin sonuç penceresinde standart "teslimat karşılanamadı" satırı çıktı |
| 4 | Tam sayı adet "20,000" yazıldı, kullanıcı binlik sandı |
| 4 | "PARSE HATASI", "Override" gibi ifadeler son kullanıcıya göründü |

## 7. Zorlama

Otomatik gate **yok** (ADR 0019): beş soru yargı ister. `checklist_check.py` üç maddeyi `ELLE` listeler;
`--verify-report` satırı eksik ya da `ELLE` bırakılmış raporu reddeder. Program metnin içeriğine **bakmaz** ve bu
sayfadaki metin tablosunun varlığını **denetlemez**.
