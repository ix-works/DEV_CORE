---
name: ui5-deploy-e071-png-r3tr-smim
description: "UI5 BSP deploy'unda PNG gibi ikili dosyalar E071'e LIMU WAPP değil R3TR SMIM (GUID adlı) satır olarak düşer — `obj_name LIKE '<BSP>%'` süzgeci onları göstermez"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

Freestyle UI5 uygulamasını `deploy_ui` (fiori deploy) ile bir transport görevine yüklerken E071 kaydı iki biçimde düşer: metin varlıkları (js/xml/html/json, uzun yollar hash adlı `UI5<hash>`) **LIMU WAPP `<BSP>  <yol>`**, ikili varlıklar (PNG) ise **R3TR SMIM `<GUID>`**. `E071 WHERE obj_name LIKE '<BSP>%'` yalnız WAPP satırlarını getirir; 14 dosya değişip 4 satır görülünce "transport eksik" sanılabilir.

**Why:** 26.11.2026 iki rapor deploy'unda (bir uygulamada 10, ötekinde 29 PNG) WAPP süzgeci görüntüleri göstermedi; ikinci deploy ajanı SMIMLOIO klasör zincirinden (`screenshots` → `help` → BSP kök klasörü) görevdeki R3TR SMIM satırlarını bulup eşledi. Yalnız WAPP'a bakan ilk ölçüm "DOĞRULANAMADI" yazmıştı.

**How to apply:** Deploy sonrası transport kapsamı ölçülürken WAPP satırlarına ek olarak görevdeki R3TR SMIM satırlarını SMIMLOIO üst-klasör zinciriyle BSP'ye bağla (CREA_TIME deploy anına denk gelir). İçerik doğrulaması yine canlıdan (verify_ui_static_assets + içerik sondası) yapılır; E071 yalnız taşıma kapsamını söyler.

Son-doğrulama: 2026-11-26 · Applies-to: s4_private, UI5 ABAP repository deploy · prior-art: yok (memory + core/playbook'ta "SMIM" 0 eşleşme)
