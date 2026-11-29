---
name: sorulari-tek-tek-sor-oneriyle
description: "Soru sorma disiplininin TEK evi — her soru ayrı karar (bağlam + seçenek + öneri, önerilen ilk); bağımlı sorular TEK TEK, bağımsızlar bir turda en çok 4'lü; mesajda düz soru listesi YOK"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: bb92f72d-6a10-4b58-95d6-286b1fa3c84a
---

**Kural:** Kullanıcıdan karar ya da onay istediğinde her soru **ayrı bir karardır**: kısa bağlam + neden önemli + seçenekler + öneri. Önerilen seçenek ilk sırada durur ve "(Önerilen)" etiketini taşır. Biçim AskUserQuestion'dır. Mesaj metninde soru/onay düz listesi YOK ("sizden beklenen kararlar: 1… 2… 3…" ihlaldir — açık soruları hatırlatırken ve onay isterken de).
- **Bağımlı sorular TEK TEK, sırayla sorulur.** Bağımlı = birinin cevabı ötekinin seçeneklerini ya da sorulup sorulmayacağını değiştirir. Öncülün cevabı gelmeden ardılı sorulmaz.
- **Bağımsız sorular** aynı soru turunda **en çok 4'lü** gruplanabilir (AskUserQuestion bir çağrıda en çok 4 soru taşır). Her biri yine ayrı sorudur ve kendi seçeneklerini ve önerisini taşır. 4'ten fazlaysa en kritik ya da işi bloke eden 4'ü önce sorulur, kalanlar sonraki turda.
- Makul varsayılan varsa hiç sorulmaz: [[feedback_karar-verimliligi-asiri-kapi-yok]].

**Why:** Toplu düz liste kullanıcının dikkatini dağıtıyor. Ayrı soru + öneri hızlı onay sağlıyor. Bağımsız soruları ayrı turlara bölmek de süre kaybettiriyor: bir projede 18 soru tek tek soruldu, kullanıcı 12,6 dk bekledi ve her soru ayrı bir lider turu (~30 sn) aldı. 2026-11-16'da iki projenin yerel kopyası birbiriyle çelişiyordu: biri "her zaman tek tek", öteki "bağımsızlar 3–4'lü" diyordu. Kullanıcı ikisini birleştiren yukarıdaki hükmü seçti. Hükümdeki "3–4'lü" ifadesi 2026-11-29'da AskUserQuestion sınırına göre "en çok 4" olarak yazıldı.

**How to apply (NE ZAMAN):** Kullanıcıya karar ya da onay sorusu soracağın her an: FS ister toplama, tasarım kararı, açık soruyu hatırlatma, onay talebi.
1. Soruları önce bağımlılığa göre ayır.
2. Bağımsızları en kritik önce olmak üzere 4'lük turlara koy.
3. Bağımlı soruyu öncülünün cevabı geldikten sonra sor.

Bu dosya soru sorma biçiminin **kanonik evidir**. Öteki dersler kuralı tekrar yazmaz, buraya atıf verir. İlgili: [[feedback_kararlari-once-topla-sonra-dispatch]] (kararları dispatch'ten önce topla) · [[feedback_soru-once-tartis-act-etme]] · [[feedback_karar-verimliligi-asiri-kapi-yok]] (makul varsayılan varken sorma) · [[feedback_onay-isteme-formati]] (onay talebinin 5 unsuru).

**Tekrar (2026-11-10):** mesaj sonunda "sizden beklenen kararlar: 1… 2… 3…" listesi bu kuralın İHLALİDİR. Açık soruları hatırlatırken bile liste yapma; onay talepleri de buna dahildir. Cevap gelince sıradaki tek soruya geç.
(2026-11-29 birleşik kuralla: "sıradaki" = sıradaki bağımlı soru ya da sıradaki bağımsız soru grubu.)
Son-doğrulama: 2026-11-29 (DEV_CORE #452, kullanıcı kararı 2026-11-16) · Applies-to: tüm projeler · kullanıcıya karar/onay sorusu sorulan her an
