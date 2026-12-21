---
name: feedback_olculen-ama-butcesiz-sayi-sessizce-buyur
description: "Her koşumda ÖLÇÜLEN ama BÜTÇESİ olmayan bir sayı (CI süresi, artefakt boyutu, alt-süreç adedi) sessizce büyür; ölçüldü: kök takımı 4 günde 275 sn → 2411 sn (8.8x), kimse fark etmedi ve fatura duvarı olarak patladı"
metadata:
  type: feedback
  seed: evet
---

**CI süresi her koşumda ekrana basılıyordu ve 4 günde 8.8 kat büyüdü — kimse fark etmedi.**
Ölçüm: türetilmiş bir deponun kök test takımı `275/293 sn` (koşum #14, 2026-09-16, workflow yorumunda kayıtlı)
→ `2411 sn` (2026-09-20). Aynı runner sınıfı, aynı komut ⇒ karşılaştırma geçerli.

**Neden görünmedi:** sayı *görünürdü* ama **eşiği yoktu**. Her koşumda biraz büyüdü, hiçbir
koşumda "bu artık fazla" diyen bir şey olmadı. Fark ancak **ikinci dereceden bir sonuç**
patlayınca anlaşıldı: private repo + `windows-latest` (2× çarpan) × 2 sürüm kolu ⇒ koşum
başına ≈190 faturalanabilir dakika ⇒ 2000 dk'lık kota ~10 koşumda bitti ve CI **tümden**
durdu ([[feedback_ci-0-adim-failure-billing-duvari]]).

**Asıl kusur büyümenin kendisi değil**, büyümenin *ücretsiz* olmasıydı: maliyeti taşıyan
(kota) ile onu üreten (yeni testler) arasında hiçbir geri besleme yoktu.

**Why:** "ölçülüyor" ile "izleniyor" aynı şey değildir. Bir sayının basılması onu kimsenin
okuduğunu göstermez; okunduğu tek an **bir eşiği geçtiğini söylediği** andır. Bu, KAPSAM
BEYANI kuralının zaman eksenindeki karşılığıdır: *"0 bulgu ≠ doğru"* nasıl çıktının nasıl
OKUNDUĞUYLA ilgiliyse, *"süre basılıyor ≠ süre izleniyor"* da öyle.

**How to apply:**
- Tekrarlayan bir işin maliyet sayısını (süre · boyut · adet · faturalanabilir dakika)
  **bir tabanla birlikte** kaydet: `<bugün> / <taban> = <kat>`. Taban yoksa ilk ölçüm tabandır.
- Kat belli bir eşiği (ör. 2×) geçince bu bir **bulgudur**, iyileştirme fikri değil: açık
  kalem yaz. ⚠ Bu bir GATE ÖNERİSİ DEĞİL (ADR 0019 moratoryumu): önce kayıt + okuma
  disiplini; gate ancak hatırlatma yetmediği ÖLÇÜLDÜKTEN sonra tartışılır.
- Ücretli/kotalı bir kaynağa bağlı sayıda **kotanın kendisini de ölç**. Ölçülemiyorsa
  (`billing` ucu 404 verdi — 2026-09-16'da tam olarak bu oldu) bunu "risk yok" diye değil
  **"ÖLÇÜLEMEDİ"** diye yaz; o gün ölçülemeyen risk 4 gün sonra gerçekleşti.
- Büyümeyi *kaynağında* ara: burada sebep test SAYISI değil, **her testin kendi git klonunu
  kurması**ydı (154 test / 242 alt-süreç). Paralelleştirme duvar saatini böler, **toplam iş
  yükünü bölmez** — yani kotaya olan etkisi paralellikten değil işin kendisini ucuzlatmaktan gelir.

Son-doğrulama: 2026-09-20 · Terfi: 2026-12-21 · Applies-to: her profil; CI/kotalı koşum ve tekrarlayan yerel tur
prior-art: yok (memory + türetilmiş deponun iş listesi tarandı; en yakın komşu [[feedback_ci-0-adim-failure-billing-duvari]] sonucu anlatıyor, sebebi değil)
