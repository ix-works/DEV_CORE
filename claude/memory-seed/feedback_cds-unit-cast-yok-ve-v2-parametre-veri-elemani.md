---
name: feedback_cds-unit-cast-yok-ve-v2-parametre-veri-elemani
description: "CDS iki tip tuzağı: ölçü birimi (UNIT) tipli alan cast edilmez, char yedeği substring ile üretilir · OData V2'ye açılan CDS parametresi veri elemanı tipli olmalı, adsız abap.char yayında TYPE_NOT_FOUND verir"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

1. **UNIT tipli alan `cast` ile char'a çevrilmedi** (aktivasyon hatası). Birim metni yedeği: `coalesce( u.UnitOfMeasure_E, substring( p.BaseUnit, 1, 3 ) )`.
2. **OData V2 yayınına giren tüketim view'ının parametresi veri elemanı tipli olmalı** (`p_x : char1`). `p_x : abap.char( 1 )` ile view aktif olur, servis yayını `TYPE_NOT_FOUND` verir. Yayına girmeyen alt katman view'larında `abap.char( 1 )` sorun çıkarmadı.

**Why:** İkisi de aktivasyon/yayın anında çıkar; yazarken görünmez ve bir yazım turu kaybettirir.

**How to apply:** View entity yazarken birim alanını metne çevireceksen ya da parametreli view'ı V2 ile yayınlayacaksan.

**Sınır:** tek geliştirme, S/4HANA 2025. V4 yayını ve başka gömülü tipler ölçülmedi.

prior-art: yok (playbook, standards, checklist, tohum tarandı 2026-12-12)
Son-doğrulama: 2026-12-12 · Applies-to: s4_private, CDS view entity + SRVB OData V2
