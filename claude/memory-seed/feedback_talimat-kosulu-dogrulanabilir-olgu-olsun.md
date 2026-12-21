---
name: feedback_talimat-kosulu-dogrulanabilir-olgu-olsun
description: "Modele yazılan koşullu talimat (\"ilk yanıtsa …\") yorum gerektirirse atlanır; koşulu modelin kendi mesajlarından DOĞRULAYABİLECEĞİ olgu olarak yaz ve kuralı cevabı üreten adımın içine koy"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

Bir ajana koşullu biçim kuralı yazarken (ör. "oturumun ilk yanıtıysa kimlik satırı yaz"), koşul modelin YORUMUNA kalırsa model onu
kendi aleyhine okuyup atlar. Koşulu doğrulanabilir olgu olarak yaz: "bu konuşmada henüz X yazmadıysan (önceki mesajlarına bak)".
Ve kuralı, modelin cevabı ÜRETTİĞİ adımın içine koy — dosyanın başı/sonu/"adım 0"/genel çekirdek metni okunur ama uygulanmaz.

**Why:** türetilmiş bir deponun açılış brief'i lab'ı (2026-09-25, 7 varyant, hüküm oturum DB'sinden; model her varyantta değişikliği OKUDU):
yalnız "cevap adımı içinde + doğrulanabilir koşul" tuttu (1. mesajda geldi, sonrakilerde gelmedi). Aynı yer "ilk yanıtsa"
koşuluyla ❌; koşulsuz ✅ (ama her mesajda gürültü); yalnız çekirdek metni değiştirmek ❌; skill başı/sonu notu ❌.
Rakip sıralama talimatı ("skill'i okumadan işe başlama") açılış kuralının önüne geçiyordu. n=1/varyant.
⭐ Asıl çözüm (8. varyant, 2/2 skill): kuralı modelin SAPTIĞI satıra (rakip talimatın kendisine) eklemek — tek çekirdek satırı,
33 skill'e dokunmadan. Önce "model nerede sapıyor" satırını bul; kuralı oraya koy.

**How to apply:** ajan/skill talimatı yazarken ve "model kuralı atlıyor" teşhisinde önce üç şeye bak: koşul yorum mu olgu mu ·
kural cevabı üreten adımda mı · aynı anda uygulanan rakip bir sıralama talimatı var mı. Ölçümü modelin beyanından değil
oturum kaydından yap ([[feedback_canli-olcumde-model-beyani-kanit-degil]]). Ajanın kendi "neden atladım" açıklaması kanıt değildir ama
rakip talimatı GÖSTEREBİLİR — gösterdiğini kodda doğrula.

Son-doğrulama: 2026-09-25 · Terfi: 2026-12-21
Applies-to: LLM ajan talimatı yazımı (türetilmiş depo skill/çekirdeği, Claude Code kuralları, alt-ajan brifingi)
