---
name: _indeks-terfi-2026-12-12
description: 2026-12-12 tohum terfisi (4 ders) — konu başlıklarıyla gruplu tam indeks
metadata:
  node_type: memory
  type: reference
---

# 2026-12-12 tohum terfisi — tohum indeksi

> Önceki terfi hub'larına EKLENMEDİ: kurulu bir makinede o hub yerelde düzenlenmişse tohumlama onu
> ezmez ⇒ eklenen satır o makineye ulaşmaz (`tohum_yayilim_m4` M5 bunu ölçtü). Yeni hub dosyası her
> makineye kopyalanır ve `MEMORY.md`'deki tek satırını `seed_memory` indekse ekler.

**4 ders.** SAP 2 · Ajan 1 · Kanıt 1

## SAP · CDS · klasik bakım

- [CDS UNIT cast yok + V2 parametresi veri elemanı](feedback_cds-unit-cast-yok-ve-v2-parametre-veri-elemani.md) — UNIT alan `cast` edilmez, `substring` ile yedeklenir; V2'ye açılan parametre `abap.char( n )` ise yayın `TYPE_NOT_FOUND`
- [Görünüm kümesi: kök boş bağımlılık + MANDT + S özelliği](feedback_gorunum-kumesi-kok-bos-alan-bagimliligi-ve-mandt.md) — alt nesne bakım görünümü + anahtar `S`; kökte boş alan bağımlılığı satırı; SE93 alanı `VCLDIR-VCLNAME`

## Ajan · brif

- [Brifte doğrulama kadansını ezme](feedback_brif-dogrulama-kadansini-ezme-sure-patlar.md) — gerekçesiz ağır tarayıcı turu süreyi katlar; gerekiyorsa tek eksene daralt, süreyi baştan söyle

## Kanıt · ölçüm

- [Kod yorumu kanıt değil, yürütme yolunu oku](feedback_kod-yorumu-kanit-degil-yurutme-yolunu-oku.md) — "X olunca Y olur" yazmadan girişten dala kadar koşulları ve erken dönüşleri oku

<!-- makine-okunur erişilebilirlik çapası (C-MEM-01): indeks bütünlüğü kapısı
     cift-koseli-parantez linki arar, markdown link saymaz. Liste yukarıdakiyle AYNI olmalı. -->
[[feedback_cds-unit-cast-yok-ve-v2-parametre-veri-elemani]] · [[feedback_gorunum-kumesi-kok-bos-alan-bagimliligi-ve-mandt]] · [[feedback_brif-dogrulama-kadansini-ezme-sure-patlar]] · [[feedback_kod-yorumu-kanit-degil-yurutme-yolunu-oku]]
