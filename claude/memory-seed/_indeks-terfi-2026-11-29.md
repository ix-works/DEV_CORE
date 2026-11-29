---
name: _indeks-terfi-2026-11-29
description: 2026-11-29 tohum terfisi (10 ders) — konu başlıklarıyla gruplu tam indeks
metadata:
  node_type: memory
  type: reference
---

# 2026-11-29 tohum terfisi — tohum indeksi

> Önceki terfi hub'larına EKLENMEDİ: kurulu bir makinede o hub yerelde düzenlenmişse tohumlama onu
> ezmez ⇒ eklenen satır o makineye ulaşmaz (`tohum_yayilim_m4` M5 bunu ölçtü). Yeni hub dosyası her
> makineye kopyalanır ve `MEMORY.md`'deki tek satırını `seed_memory` indekse ekler.

**10 ders.** SAP · UI5 4 · Süreç · doküman 3 · Git · PR 2 · Karar 1

## SAP · UI5 deploy · canlı kontrol

- [Canli Fiori kontrolu HTTP probu ile yapilir](feedback_canli-fiori-kontrolu-http-probu-ile-yapilir.md) — "canlıda aktif mi" tablo varlığıyla değil her servisin `$metadata`'sına + her BSP `index.html`'ine salt-okur GET ile; DEV kontrol grubu
- [UI5 deploy yaml transport release edilmis olabilir](feedback_ui5-deploy-yaml-transport-release-edilmis-olabilir.md) — yeniden yayından önce `ui5-deploy.yaml` transport'u E070 `TRSTATUS` ile ölçülür; ilk kurulum isteği `R` olabilir
- [UI5 deploy E071 PNG R3TR SMIM](feedback_ui5-deploy-e071-png-r3tr-smim.md) — ikili varlıklar E071'e R3TR SMIM (GUID) düşer; `obj_name LIKE '<BSP>%'` yalnız WAPP'ı gösterir, SMIMLOIO klasör zinciriyle eşle
- [Turkce oturumda muhatap rolu SV, AG yazma](feedback_turkce-oturumda-muhatap-rolu-sv-ag-yazma.md) — TR ekranda dahili `AG` = ekran `SV`; "AG" yazılırsa `TU` kaydolur; TPAUM ölç, kayıttan sonra dahili kodu tablodan doğrula

## Süreç · doküman

- [Atil obje/kod birakma](feedback_atil-obje-kod-birakma.md) — revizyonda bu ya da önceki değişikliklerin bıraktığı kullanılmayan kod/i18n/DDIC/Z nesne/uygulama taranır; silme listesi kullanıcı onayıyla
- [Durum satiri turunda tum statu ifadelerini tara](feedback_durum-satiri-turunda-tum-statu-ifadelerini-tara.md) — belge durum turunda kapak satırı yetmez; gövde statü blokları + sürüm satırları + başlıklar metinle grep edilir
- [FE build brifi uygulama ici kilavuzu kapsar](feedback_fe-build-brifi-uygulama-ici-kilavuzu-kapsar.md) — ekranı değiştiren FE build planına "KD + uygulama içi kılavuz + help/screenshots" satırı; aynı partinin doküman adımında üretilip yeniden deploy

## Git · PR akışı

- [Adiyla add oncesi index bos mu bak](feedback_adiyla-add-oncesi-index-bos-mu-bak.md) — adıyla `git add` index'teki başkasının staged işini korumaz; commit öncesi `git diff --cached --name-only`
- [Paralel PR guncel main: gh pr update-branch](feedback_paralel-pr-guncel-main-gh-pr-update-branch.md) — ortak dosyalı paralel PR'da yerel rebase + force-push değil `gh pr update-branch`; CI'ı yeni uç SHA'ya bağlı izle

## Karar · iletişim

- [Fikir sorulunca kullanici tercihinden bagimsiz kanitli oneri](feedback_fikir-sorulunca-kullanici-tercihinden-bagimsiz-kanitli-oneri.md) — "sen olsan" sorusunda öneri kullanıcının beğenisine yaslanmaz; seçim + gerçek zaaflar + karşı seçeneğin kazandığı koşul

<!-- makine-okunur erişilebilirlik çapası (C-MEM-01): indeks bütünlüğü kapısı
     cift-koseli-parantez linki arar, markdown link saymaz. Liste yukarıdakiyle AYNI olmalı. -->
[[feedback_canli-fiori-kontrolu-http-probu-ile-yapilir]] · [[feedback_ui5-deploy-yaml-transport-release-edilmis-olabilir]] · [[feedback_ui5-deploy-e071-png-r3tr-smim]] · [[feedback_turkce-oturumda-muhatap-rolu-sv-ag-yazma]] · [[feedback_atil-obje-kod-birakma]] · [[feedback_durum-satiri-turunda-tum-statu-ifadelerini-tara]] · [[feedback_fe-build-brifi-uygulama-ici-kilavuzu-kapsar]] · [[feedback_adiyla-add-oncesi-index-bos-mu-bak]] · [[feedback_paralel-pr-guncel-main-gh-pr-update-branch]] · [[feedback_fikir-sorulunca-kullanici-tercihinden-bagimsiz-kanitli-oneri]]
