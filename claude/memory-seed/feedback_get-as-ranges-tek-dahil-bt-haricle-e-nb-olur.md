---
name: feedback_get-as-ranges-tek-dahil-bt-haricle-e-nb-olur
description: "get_as_ranges (CL_SADL_COND_TO_RANGES) aynı alanda TEK dahil BT + hariç koşulunu AND'lerken `E NB` üretebilir — seçenek CASE'i NB'yi tanımayan custom entity sağlayıcısı 500 verir; CASE 10 seçeneğe karşı sayılır, ölçüm matrisine «tek dahil BT + hariç» ekseni konur"
metadata:
  type: feedback
  seed: evet
---

**Kural (NE):** Custom entity sağlayıcısı `io_request->get_filter( )->get_as_ranges( )` aralıklarını kendi CASE'iyle SQL'e çeviriyorsa, CASE çerçevenin üretebildiği **10 seçeneğin hepsini** kapsar: EQ · NE · GT · GE · LT · LE · BT · NB · CP · NP. Hiçbiri `WHEN OTHERS` hata dalına bırakılmaz. Özellikle `NB` (`NOT BETWEEN`) çerçevenin kendi dönüşümüyle de gelebilir; UI "Arasında hariç" seçeneği sunmasa bile.

**NEDEN (mekanizma + vaka):** `CL_SADL_COND_TO_RANGES` aynı alandaki koşulları birleştirirken işaret ve seçeneği ters çeviren bir yardımcı kullanır. Bir tüketici bildirimine göre (DEV_CORE #454, BASIS 816):
- `_combine_with_and`, aynı alanda **tek** dahil `I BT a b`'yi bir hariç koşulla AND'lerken onu `E NB a b`'ye çevirir (`ne c` → `E EQ c`).
- `_combine_with_or`, tek `E BT`'den `I NB` üretir.
- Vaka 2026-11-16: `$filter` «(K ge 'A' and K le 'B') and K ne 'C'» ile UI'daki «Arasında + hariç Eşittir» → HTTP 500 «<alan> geçersiz: NB».
- Kusur sağlayıcının ilk sürümünden beri vardı. Önceki ölçümde «BT or StartsWith and NE» geçmişti, çünkü sol tarafta iki dahil koşul olunca ters çevirme olmuyor. Matriste bu eksen yoktu.
- Tüketici düzeltmesi: `WHEN 'NB'` → `NOT ( col BETWEEN lo AND hi )`. Sonrasında 18/18 GET varyantı istemci tarafında hesaplanan beklenen sonuçla eşit çıktı.

**SINIR (ölçülen / ölçülmeyen):** Çekirdek tarafında 2026-11-29'da bir S/4HANA 2025 geliştirme sisteminde çerçeve kaynağı salt okur arandı (BASIS sürümü bu turda okunmadı):
- `METHODS invert_sign_and_option` ile `_combine_with_and` / `_combine_with_or` sınıfta VAR.
- Test sınıfında `( sign = 'I' option = 'NB' … )` aralıkları VAR. Yani çerçevenin NB ürettiği kaynaktan görülüyor.
- **Tetik koşulunun tamamı İZLENMEDİ**: hangi birleşimlerin ters çevirmeye girdiği, kaynağın tam okumasıyla doğrulanmadı.
- Mekanizma `CL_SADL_COND_TO_RANGES` içinde görüldü. Yukarıdaki iki birleşim tüketicinin canlı ölçümüdür.
- ÖLÇÜLMEDİ: 7.58 · sayısal/tarih anahtar alan · çok kolonlu birleşim · managed BO'nun kendi SADL okuması.

**NE ZAMAN (How to apply):** `get_as_ranges` kullanan bir custom entity sağlayıcısı yazarken, değiştirirken ya da incelerken:
1. Seçenek CASE'ini 10 seçeneğe karşı say.
2. Canlı ölçüm matrisine şu satırları koy: tek dahil BT ∧ hariç EQ/GT/GE/LT/LE · tek hariç BT ∨ … (I NB).
3. Semantik: `E NB` = `NOT ( NOT BETWEEN )` = aralık içi.

Komşu madde: core `playbook/checklists/bug-checklist-backend.md` **BE-89** (alanlar arası `or` → `CX_RAP_QUERY_FILTER_NO_RANGE`). Bu ders BE-89'un kardeş eksenidir.

prior-art: BE-89 alanlar arası `or`'u kapsar, bu ekseni kapsamaz. Çekirdek araması (2026-11-29, `rg COND_TO_RANGES|invert_sign`): 0 eşleşme.
Son-doğrulama: 2026-11-29 (çerçeve kaynağında yöntem varlığı; tetik koşulu izlenmedi)
Applies-to: s4_private / RAP custom entity query provider (`get_as_ranges`)
