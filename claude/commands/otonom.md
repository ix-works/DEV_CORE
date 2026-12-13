---
description: "Otonom mod — kullanıcı ekrandan kalkmadan sözleşme + tüm sorular, yokken bütçeli çalışma, dönüşte tur raporu. 'bitir' argümanı modu kapatır."
argument-hint: "[hedef | bitir]"
---

**Kanonik prosedür: `core/playbook/howto-otonom-mod.md`** — bu komut onun yürütme sırasıdır; çakışmada howto kazanır. Howto'yu oku.

**`$ARGUMENTS` = `bitir`** → modu kapat (howto §5): dönüş raporu (§4) → çalışan ajanlara "kullanıcı döndü" →
bekçiyi kapat → bekleyen kararları ve açık PR'ları soru olarak sun → defteri `durum: KAPANDI` yapıp arşive taşı →
normal çalışma düzeni. Başka bir şey yapma.

**Aksi hâlde modu AÇ** (`$ARGUMENTS` hedef ipucudur; boşsa hedefi konuşmadan çıkar):

1. **Sözleşme taslağını doldur** (howto §1a: hedef · bitti ölçütü · sıralı kapsam · kapsam dışı · bütçe ·
   DUR koşulları · bitişte rapor mu gün sonu mu · izin farkları) ve **varsayılan izinleri** (§1b — PR açılır
   merge edilmez · izin ayarlarına dokunulmaz · çok riskliye başlanmaz · dışarıya yayın yok · SAP yazımı
   yalnız onaylı plan · geçici dosya silinmez) tablo olarak göster.
2. **Tüm soruları şimdi tek turda sor** (§1c) — sözleşme onayı dahil. Tur başladıktan sonra soru yok.
3. Plandaki onay penceresi açabilecek adımları ayıkla (§1d).
4. Onay gelince defteri aç: `governance/OTONOM-<YYYY-MM-DD>.md`, `durum: AÇIK` (§1e).
5. Çalış (§2): ajan varsa bekçi + her brifte OTONOMİ maddesi · aynı engelde 2 deneme sonra park ·
   kapılar aynen · `PushNotification` yalnız bitti / hepsi kilitli / geri alınamaz karar.
6. Bitince (§3): yeni iş yok · istendiyse gün sonu (merge ve silme hariç) · `durum: BİTTİ-RAPOR-BEKLİYOR` · bildirim · boşta bekle.

⭐ **Mod kullanıcının ilk mesajıyla kapanır** — ayrıca `bitir` denmesi gerekmez: ilk cevap tur raporudur (§4), ardından §5 kapanışı yapılır.
