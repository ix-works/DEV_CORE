---
name: feedback_duzeltme-inceleme-dongusunde-model-degistir
description: "Düzeltme→inceleme döngüsünde aynı kusur SINIFI ikinci kez delinirse yamayı bırak, modeli değiştir; kullanıcıya süre bütçesini baştan söyle"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

Bir güvenlik vaadinin (ör. "salt-okur proxy yazma iletmez") düzeltme turu inceleme kapısında **aynı sınıftan**
ikinci kez delindiyse, üçüncü yamayı yazma: **modeli değiştir**. Vaka 2026-09-26 (türetilmiş bir depo, UI5 yerel proxy):
"istemcinin baytlarını doğrula, sonra ilet" modeli 3 kapıda üst üste delindi — her kapı yeni bir ayrıştırıcı farkı
buldu (çift Content-Type, BOM, tek `\r`, harf varyantlı sınır, prolog'da gizli parça). Kalıcı çare "ayrıştır ve
YENİDEN KUR" oldu (SAP'ye yalnız proxy'nin kurduğu kanonik gövde gider) ve 4. kapı yazma yolu bulamadı. Bir tur boşa
gitti; kullanıcı saatler süren döngüden şikâyet etti ("neden ... saatler sürüyor").

**Why:** "Doğrula ve ilet" iki ayrıştırıcının (bizimki ↔ hedef sistem) birebir aynı davranmasına dayanır; hedef
ölçülemiyorsa her fark yeni açıktır ve liste bitmez. Yeniden kurma sınıfı yapısal olarak kapatır.

**How to apply:**
- 2. kapıda aynı sınıf delinirse: model değişikliğini öner/uygula, yeni vaka eklemeyi değil.
- Kapı yalnız güvenli yöne düşen artıklar bulduğunda döngüyü durdur: artıkları açık kaleme yaz, 5. ajan kapısı açma;
  küçük son turu lider kendisi okur.
- Uzun sürecek döngüye girmeden kullanıcıya süre bütçesini ve tur sayısını söyle; "tam takım" ile "hedefli takım"
  koşumlarını ayrı ayrı raporla (kullanıcı UI5'in 40 sn'lik koşumlarını 29 dk'lık tam takım sandı).
- Canlı/gerçek istemci ölçümü (gerçek UI5 tarayıcı baytları) kapıdan önce yapılır: yanlış pozitifi (meşru okumayı
  kesme) yalnız o gösterdi.

Son-doğrulama: 2026-09-26 · Terfi: 2026-12-21 · Applies-to: güvenlik vaadi taşıyan filtre/proxy/gate düzeltmeleri, bug-gate döngüleri.
İlgili: [[feedback_duzeltme-turu-kendi-ciktisina-kapi-ister]], [[feedback_lane-yesili-birlesim-yesili-degil]].
