---
name: feedback_sablon-cekirdek-notu-hedef-koduyla-dogrulanir
description: "Kaynak çekirdekteki bir davranış notu (ör. '$TMP'de transport ister') türetilmiş bir depoya aktarılırken hedef deponun KENDİ koduyla doğrulanır — iki repo aynı aracı farklı guardrail'le taşıyabilir; kopyalanan not tersini söyleyebilir"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

Uyum turu 7'de (2026-10-28) kaynak çekirdeğin `$TMP` notu türetilmiş deponun `known-errors-adt.md` G-1'ine aktarıldı:
"`$TMP`'de de transport ister". Bağımsız inceleme (bug gate F1, MEDIUM) bunun türetilmiş depoda **tersi** olduğunu
gösterdi: türetilmiş deponun `guardrails.py` `TMP_MUAF_ARACLAR` = `adt_post_shell` · `adt_domain_create` · `adt_dtel_create` ·
`adt_ttyp_create` `$TMP`'de transportsuz geçer; çekirdeğin guardrail'i paket adına bakmıyordu. Not çekirdekte
doğruydu, türetilmiş depoda yanlıştı.

Aynı turun ikinci örneği: çekirdekten birebir alınan metot bloğu modülü o dönem çekirdekte de var olan bir kusuru taşıdı
(`ENDMETHOD. ENDCLASS.` satırı bitiş sayılıyor → `ENDCLASS.` metot include'una PUT; çekirdekte sonradan kapandı —
Issue #362 + #379, `scripts/utils/abap_metot_blok.py`). Türetilmiş deponun eski regex'i bunu dışarıda tutuyordu ⇒
"çekirdekle birebir" aktarım türetilmiş depoda **gerileme** üretti. Bulan yine inceleme oldu.

**Why:** türetilmiş depo ile kaynak çekirdek aynı aracın iki ayrı evrimi. Davranış cümlesi (hangi araç transport ister,
hangi durumda yazılır) kodun bir özelliğidir; cümleyi taşımak kodu taşımaz. "Çekirdek böyle diyor" türetilmiş depo için
kanıt değil, yalnız bir hipotez.

**How to apply:**
- Bir davranış iddiası (transport, kilit, tekrar, yazma koşulu) taşıyan notu aktarmadan önce hedef depoda o iddiayı
  belirleyen kodu bul ve oku (`grep` ile guardrail/araç). Not çelişiyorsa notu hedef deponun koduna göre yaz, farkı belirt.
- Çekirdekten birebir alınan bir modül, hedef depoda değiştirdiği eski kodla aynı girdilerle karşılaştırılır (eski davranışın
  kapsadığı vaka yeni modülde de kapsanıyor mu). "Çekirdekle birebir" testlerin geçmesi hedef depoya özgü eski korumanın
  kaybolmadığını göstermez.
- Kaynakta da bulunan kusuru hedef depoda düzeltirsen eşleme notuna "hedef depo eki — sonraki turda korunmalı" yaz; yoksa bir
  sonraki birebir kopya düzeltmeyi siler.

Son-doğrulama: 2026-12-21
Applies-to: türetilmiş depo uyum turları (kaynak çekirdek → türetilmiş depo aktarımı); genel olarak bir repodan diğerine kural/not taşıma.
İlgili: [[feedback_iddia-yazma-aninda-kanit-kurallari]]
prior-art: yok (aktarım/çeviri dersleri ölçüm iddiası üzerine; "hedef repo kodu" ekseni ilk kez)
