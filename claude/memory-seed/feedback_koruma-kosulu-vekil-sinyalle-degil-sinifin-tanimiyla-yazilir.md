---
name: feedback_koruma-kosulu-vekil-sinyalle-degil-sinifin-tanimiyla-yazilir
description: "Bir 'bu kullanıcının, dokunma' koşulunu vekil sinyalle (karar alanı, eski yol duruyor mu) yazma — sınıfın TANIMINDAKİ sinyali kullan; vekil her turda bir kol kaçırır ve her düzeltme yeni gerileme açar"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

**Koruma koşulunu, korunan sınıfı TANIMLAYAN sinyalle yaz; vekil (proxy) sinyalle değil.** Vekil sinyal sınıfla
çoğu vakada örtüşür ama örtüşmediği her kol ayrı bir sızıntıdır — ve o kolu kapatmak için eklenen yeni vekil bir
sonraki kolu açar.

Ölçülen vaka (2026-09-18/19, türetilmiş bir deponun güncelleme komutundaki kapanış süzgeci — "kullanıcının izlenmeyen dosyası commit'e girmez"):
dört bağımsız bug-gate turu, her biri bir önceki düzeltmenin açtığı kolu buldu:
1. vekil `karar == yerel` + `hedef_yol` → yeniden adlandırmalı V7'de yanlış yolu koruyordu (sızıntı)
2. vekil "motor yazmadı" → fazla geniş, V4R `birlesik`→`ertelendi`'de **yarım taşıma** (iki yol da HEAD'de yok)
3. vekil "eski yol duruyor mu" → V4R `birlesik`→`yerel` düzeldi
4. ama kullanıcı eski yolu önceden silmişse aynı vekil "taşındı" dedi → V7 dosyası yine sızdı (gerileme)
Çözüm: V7'nin **tanımı** zaten içeriktir (`yeni yoldaki disk ≠ template blob'u`) ⇒ koruma = aynı karşılaştırma;
motor yeni yola yalnız yazdığında disk = blob olur. Ölçülemezse koru (fail-closed).

**Nasıl uygula:**
- "X ise dokunma" yazmadan önce sor: X'i sınıflandırıcı NEYLE tanımlıyor? Koşulu o ifadeyle yaz (aynı fonksiyonu çağır).
- Vekil kullanmak zorundaysan, vekilin sınıftan AYRIŞTIĞI durumları listele (kullanıcı önceden sildi, karar sonradan
  değişti, motor önce yazdı sonra karar değişti) ve her birini teste çevir.
- Aynı süzgeç iki turdur düzeltiliyorsa DUR: sorun yama değil sinyal seçimi — tanıma dön.
- Her tur gate'i ÖNCEKİ turların tüm senaryolarıyla koştur (senaryo tablosu), yalnız son deltayla değil.

İlgili: [[feedback_olcum-araci-kendini-kanitlamasin]] · [[feedback_lane-yesili-birlesim-yesili-degil]]

Son-doğrulama: 2026-09-19 · Terfi: 2026-12-21 · Applies-to: koruma/süzgeç koşulu yazan her kod (türetilmiş bir deponun güncelleme kapanışı ölçüldü)
