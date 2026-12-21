---
name: feedback_kaynak-metni-model-yeniden-yazmasin
description: Bir kaynak belgenin metnini başka bir ajana/adıma aktarırken modele yeniden YAZDIRMA — sessizce kısaltır; mekanik çıkar + kaynakla sayı karşılaştır
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

Kaynak belgenin (docx/pdf/xlsx) metni bir inceleyiciye ya da sonraki adıma aktarılacaksa metin **mekanik** çıkarılır (betik: zip → `document.xml` paragrafları → dosya); model metni okuyup `write` ile yeniden yazmaz.

**Neden (ölçüldü 2026-11-17, gerçek FS oturumu):** ana oturum kaynak FS'in metnini inceleyici için dosyaya kendisi yazdı (84 sn, tek çağrı) — kaynakta 21 test senaryosu satırı vardı, dosyada 13; "standart yapıda değiştirilen nesneler" başlığı tamamen düştü. Düşen kısımlar tam olarak incelemenin bakması gereken yerlerdi ⇒ inceleme o noktalarda **kör ama "kaynakla karşılaştırdım" diyerek** çıkacaktı. Ayrıca uzun yeniden yazım ağ geçidi zaman aşımı riski taşır.

**Nasıl uygula:**
- Brifinge ikili kaynak YOL olarak verilmez (alt ajan okuyamayabilir); proje içine mekanik metin dosyası yazılır, yolu verilir.
- Çıkarımdan sonra kaynakla en az bir **sayı** karşılaştır (başlık / tablo / test satırı sayısı) — "dosya yazıldı" kanıt değil.
- Aynı ders benim için de geçerli: alt ajana belge "özeti" verirken özet = kayıp; inceleme işinde ham metin verilir. Bkz. [[feedback_brifinge-koydugun-yolu-once-kendin-kos]].

prior-art: yok (aranan: memory "kısalt / yeniden yaz / mekanik çıkar"; komşu ders brifing yolu üzerine, metin sadakati üzerine değil).
Son-doğrulama: 2026-11-17 · Terfi: 2026-12-21 · Applies-to: belge karşılaştırmalı inceleme (FS/TS/KD), alt ajan brifingi, türetilmiş depolar ve çekirdek
