---
name: feedback_kod-yorumu-kanit-degil-yurutme-yolunu-oku
description: "Belgeye \"kod şunu yapar\" yazmadan / bir kapı önerisini kabul etmeden önce yorumu değil YÜRÜTME YOLUNU oku — bayat bir yorum doğru kılavuz cümlelerini yanlışa çevirtti ve yanlış ertelenmiş kalem açtırdı"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

Bir dalın ne zaman koştuğunu iddia etmeden önce (belge cümlesi, kapı önerisi kabulü, ertelenmiş kalem) **girişten o dala kadar yolu** oku: önceden eleme/doğrulama var mı, erken `return` var mı. Satır içi yorum kanıt değildir; kod sonradan değişmiş olabilir.

**Why:** Vaka 2026-12-10: bir belge kapısı ÖNERİ olarak "bozuk varyantta ekran Standart'a döner" dedi; lider `catch` dalını ve önündeki yorumu ("geçersiz kural → istisna → hata mesajı") okuyup kabul etti. Oysa ayrıştırıcı geçersiz kuralı liste okunurken eliyor, uygulama da sıfırlamadan önce `return false` yapıyordu; `catch` dalına o yoldan hiç ulaşılmıyordu. Sonuç: doğru olan 3 kılavuz cümlesi yanlışa çevrildi ve aynı varsayımla 7 kılavuzu "düzeltecek" ertelenmiş kalem açıldı. İkinci (taze) kapı yakaladı.

**How to apply:** "X durumunda Y olur" cümlesini yazmadan önce:
1. X'in koda girdiği ilk noktayı bul.
2. Oradan Y'ye kadar her koşulu ve erken dönüşü oku.
3. FS/TS'te aynı davranış yazılıysa çelişki var mı bak; çelişki tek başına alarmdır (bu vakada FS doğruydu).

Kapı ÖNERİ'si bağlayıcı değildir; ona da aynı ölçüm uygulanır. Bayat yorumu gördüysen ayrı kalem aç.
İlgili: [[feedback_ajan-bulgusu-dogru-mekanizmasi-yanlis]] · [[feedback_ajan-idle-bildirimi-bayat-durum-yeni-durum-degil]].

prior-art: yakın [[feedback_ajan-bulgusu-dogru-mekanizmasi-yanlis]] (bulgu ekseni); yorum ↔ yürütme yolu ekseni yoktu
Son-doğrulama: 2026-12-10 · Applies-to: tüm profiller; belge (KD/FS/TS) yazımı + kod incelemesi
