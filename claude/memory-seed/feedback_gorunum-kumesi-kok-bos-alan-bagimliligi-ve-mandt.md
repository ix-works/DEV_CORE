---
name: feedback_gorunum-kumesi-kok-bos-alan-bagimliligi-ve-mandt
description: "SE54 görünüm kümesi (VCLS): alt küme nesnesi BAKIM GÖRÜNÜMÜ + anahtar alanı S özelliği (tablo konursa alan açık/boş gelir); kök nesneye de BOŞ alan bağımlılığı satırı gerekir; alt nesnede anahtar + MANDT; SE93 alanı VCLDIR-VCLNAME; ölçüm SQL ile (VCLDIR/VCLSTRUC/VCLSTRUDEP)"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

İki seviyeli görünüm kümesi (kök R + alt küme S) kurulurken:

1. **Kökün de alan bağımlılığı satırı olmalı.** Kök için tek satır: nesne = önceki nesne = kendisi, alan sütunları BOŞ. GUI'de kök satır seçilip "Alan bağımlılıkları" açılınca üretilir. Yoksa etkinleştirme *"Nesne <kök> için alan bağlılığı tanımlanmadı"* hatası verir.
2. **Alt nesne (S) üst nesneye anahtar alanıyla VE `MANDT` ile bağlanır.** Kontrol grubu: ölçülen kardeş Z kümelerinin 10/10'unda iki satır da var. Kaydet/etkinleştir turunda `MANDT` satırı kaybolabilir; her turdan sonra yeniden ölç.
3. ⛔ **Alt küme (S) nesnesi BAKIM GÖRÜNÜMÜ olmalı, tablo DEĞİL.** Tablo konunca küme etkinleşir ve çalışır, ama üstten gelen anahtar alan alt ekranda AÇIK ve BOŞ gelir (kullanıcı ekranında ölçüldü). Alanı gizleyip dolduran şey, bakım görünümünde o alanın bakım özelliğinin **`S`** olmasıdır (DD27S `RDONLY = 'S'`). Kontrol grubu: S bağımlılıklı Z kümelerinin 36/36'sı alt nesnede görünüm kullanıyordu. Kök (R) nesne tablo olabilir.
4. **Kümeyi açan SE93 parametre işleminde ekran alanı `VCLDIR-VCLNAME`'dir, `VIEWNAME` değil** (`VIEWNAME` SM30'un alanıdır). Yanlış alan → *"İşlem X tutarlı değil"* (EU203). Doğru TSTCP değeri: `/*SM34 VCLDIR-VCLNAME=<küme>;UPDATE=X;`.

**Ölçüm (salt-okur SQL):**
- `VCLDIR.CHANGEDATE`: `00000000` = taslak, dolu = etkin.
- `VCLSTRUC`: nesne, önceki nesne, bağımlılık, seviye · `VCLSTRUDEP`: alan bağımlılıkları.
- `VCLDIRT` / `VCLSTRUCT`: metinler, giriş dilinde · `OBJH` tip `C`: üretilmiş bakım nesnesi.
- Tanımı hiç kaydedilmemiş kümede yalnız TADIR + E071 izi kalır.

**Araç sınırı:** `adt_get` / `adt_delete` VIEW ve VCLS tiplerini tanımaz (`scripts/object_types.py`'de karşılıkları yok; `adt_get` açıklamasında 'view' geçse de); ADT keşif belgesinde de koleksiyonları yok. Kümeyi GUI'de kullanıcı kurar.
- Başsız kurulum adayı (araştırma, prototiplenmedi): RFC-enabled Z sarmalayıcıdan `VIEWCLUSTER_SAVE_DEFINITION` + `OBJ_GENERATE('C','I')`. Bu FM'ler released değil.
- `OBJ_GENERATE 'D'` kümeyi değil, bakım nesnesini (TOBJ) siler.
- Standart tablolara doğrudan yazan hazır araç adımları (ör. abapGit VCLS/TOBJ/VIEW) ADR 0005-B'ye göre örnek alınmaz.

**Why:** Vaka 2026-12-03 (hiyerarşik bakım kümesi): kök bağımlılığı eksikti, etkinleştirme hata verdi; alt nesneye tablo konduğu için anahtar alan boş geldi; SE93'te yanlış alan işlemi açtırmadı. İlk kayıtta "görünüm şart değil" yazıyordu: ölçüm bağımlılık tipine bakmıyordu.

**How to apply:** Kullanıcıya küme tarif ederken dördünü de açıkça yaz: kök satırın "Alan bağımlılıkları" adımı · alt nesnede bakım görünümü + anahtar alanda `S` · alt nesnede `MANDT` · SE93'te `VCLDIR-VCLNAME`. Her etkinleştirmeden sonra VCLSTRUDEP'i ölç.

prior-art: yakın [[feedback_fugr-include-push-fugr-i-yolu-tmg-olay]] (TMG olay include'u); küme kurulum dersi yoktu
Son-doğrulama: 2026-12-04 · Applies-to: s4_private (SE54 klasik bakım; tek sistemde ölçüldü)
