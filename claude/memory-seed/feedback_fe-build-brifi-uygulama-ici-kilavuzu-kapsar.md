---
name: feedback_fe-build-brifi-uygulama-ici-kilavuzu-kapsar
description: "Ekran davranışını değiştiren FE build'inde uygulama içi kılavuz (webapp/help) KD'nin kopyasıdır — build brifine ve deploy planına girmezse doküman turunda üç paket birden bayat çıkar"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

Kullanıcının gördüğü bir ekranı değiştiren FE build'i bittiğinde **uygulama içi kılavuz**
(`webapp/help/kullanici-kilavuzu.html` + `help/screenshots`) KD'nin birebir kopyası olduğu için **bayatlar**.
Kod kapıları (bug-checklist FE) ve `deploy_ui` buna bakmaz (deploy_ui statik varlığa kördür —
[[feedback_deploy-ui-statik-varlik-korlugu]]).

**Vaka (2026-11-26, bir test-dönüşü turunun üç partisi):** üç uygulamanın FE build brifinde kılavuz
güncellemesi yoktu. Kod + DEV + deploy bitti, kullanıcıya "hazır" denecek noktada doküman turunda üç
uygulamanın kılavuzu da eski ekranı anlatıyordu. Sonuç: her uygulama için ek yazar + kapı + düzeltme
turu + yeniden deploy. Doküman turu, kod turundan uzun sürdü.

**Why:** Kılavuz ayrı bir dosya gibi görünür ama kullanıcının uygulamada açtığı belgedir. Yayın
canlıya deploy ile çıkar, yani kod deploy'undan sonra bir kez daha deploy gerekir.

**How to apply:**
- Ekran metnini, düğmeyi, kolonu ya da akışı değiştiren her FE build planında ayrı bir satır olsun:
  "KD .md + uygulama içi kılavuz (KD'den üretici aracıyla) + help/screenshots".
- Doküman turu "donmuş kod" ister ([[feedback_dokuman-turu-donmus-kod-ister-paralel-kosturma]]).
  Bu yüzden kılavuz kod kapısından sonra, **aynı partinin** doküman adımında üretilir. Ertelenmez.
- Doküman kapısı geçince kılavuzu yeniden deploy et. Ardından `verify_ui_static_assets --subdir help`
  ve `help/screenshots` koş. HTML'de bir içerik sondası yap (md5 değil; SAP `<head>` içine meta ekler).
- Partinin "TAMAM" ölçütüne "canlı help = KD" satırını ekle.

Son-doğrulama: 2026-11-26 · Applies-to: freestyle UI5 + BSP, in-app help taşıyan app'ler (s4_private)
prior-art: bulundu [[feedback_deploy-ui-statik-varlik-korlugu]] (doğrulama yüzü) — plan/brif yüzü yoktu.
