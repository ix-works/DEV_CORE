---
name: turkce-oturumda-muhatap-rolu-sv-ag-yazma
description: "Türkçe SAP oturumunda kullanıcıya muhatap rolü verirken DAHİLİ kodu (AG) değil Türkçe ekran kodunu (SV) söyle — \"AG\" yazılırsa TU (yük aktarımı yapan) kaydolur"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

Türkçe oturumda (master_language=TR) muhatap rolleri ekranda TPAUM dönüşümüyle girilir. Kullanıcıya ekrana yazacağı değeri verirken dahili kodu (tablodaki PARVW) değil **o dilin ekran kodunu** ver.

- `<SYS>` TPAUM (ölçüldü 2026-11-19, tek sistem — kendi sisteminde yeniden ölç): SPRAS=T · dahili `AG` (Sipariş veren) = ekran **`SV`** · dahili `TU` (Yük aktarımı yapan) = ekran **`AG`**. (EN: AG=SP.)
- Vaka (bir müşterinin DELINS partner profili, WE20): kullanıcıya "muhatap rolü AG" dendi → EDP21-SNDPFC = **TU** kaydoldu. Fark edilmeseydi CPI'ın SNDPFC='AG' gönderdiği IDoc'lar partner profili bulamayacaktı (E0 332). Silinip `SV` ile yeniden girildi → SNDPFC=AG ölçüldü.

**Why:** dönüşüm sessizdir; kayıt başarılı görünür, hata ancak IDoc gelince çıkar.
**How to apply:** Türkçe oturumda rol/kod alanı içeren her talimatta (WE20, XD02 muhataplar, VOPA, OVA9…) TPAUM'u `SPRAS='T'` ile ölç ve ekran kodunu ver; mümkünse "F4'ten '<metin>'i seç" de. Kayıttan sonra tabloyu (EDP21/KNVP) okuyup DAHİLİ kodu doğrula.

Son-doğrulama: 2026-11-19 · Applies-to: TR oturumlu tüm SAP sistemleri (PARVW konverteri)
prior-art: yok (memory'de TPAUM araması 0)
