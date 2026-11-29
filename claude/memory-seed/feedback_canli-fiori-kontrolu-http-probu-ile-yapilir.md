---
name: canli-fiori-kontrolu-http-probu-ile-yapilir
description: "Canlıda (PRD) \"Fiori uygulamaları çalışıyor mu\" kontrolü tablo varlığıyla değil, her servisin $metadata'sına ve her BSP'nin index.html'ine salt-okunur GET ile yapılır"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

Canlıda Fiori/OData kontrolü istendiğinde TADIR, O2PAGDIR, ICFSERVLOC ve /IWFND/I_MED_SRH tablolarına bakıp "aktif" demek YETMEZ. Her servis için `/sap/opu/odata/sap/<SRV>/$metadata`, her uygulama için `/sap/bc/ui5_ui5/sap/<bsp>/index.html` adresine salt-okunur GET at, HTTP durum kodunu raporla. Aynı probu DEV'de kontrol grubu olarak da koş.

**Why:** 2026-11-16'da canlıda yalnız tablolara bakıldı: objeler var, BSP dosyaları aynı, SICF düğümleri açık, gateway kaydı `IS_ACTIVE=A`. Kullanıcıya yalnız bir SICF düğümü kapalı diye raporlandı. Oysa kullanıcı bir OData servisini (`ZSD001_UI_ORDER_O2` örneği) canlıda pasif buldu ve kendisi aktive etti; tablo kontrolü bunu hiç göstermedi. Kullanıcının sözü: "sen neden bunları bana söylemedin aktif değil diye". Aktivasyondan önceki durum sonradan ölçülemedi.

**How to apply:** "canlıda var mı / çalışıyor mu" sorusunda önce HTTP probu (servis + uygulama) koş, tablo karşılaştırması ikinci katman olsun. Probu yapamadığın katmanı raporda "ÖLÇÜLEMEDİ" diye yaz; "aktif" deme. Kanıt araçları: `sap_adt_lib.SAPADTClient().session` ile GET, PRD için `set_explicit_working_dir(<PRD .conn_adt kopyası olan dizin>)`.

Son-doğrulama: 2026-11-16 · Applies-to: s4_private, freestyle UI5 + RAP OData V2, PRD salt-okur kontrolü
