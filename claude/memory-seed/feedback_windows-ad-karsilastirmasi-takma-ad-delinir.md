---
name: feedback_windows-ad-karsilastirmasi-takma-ad-delinir
description: "Silme/koruma kararını ad METNİYLE veren araç Windows'ta takma adla (sondaki nokta, 8.3 kısa ad, harf farkı) delinir — gerçek dizin girdisinin adıyla birebir eşleştir"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

Bir araç "bu girdi korunuyor mu / çapalı mı / bağ hedefi mi" kararını kullanıcıdan ya da plandan gelen ad METNİYLE verip silmeyi dosya sistemine bırakırsa, Windows'ta takma ad korumayı atlatır:
- Windows sondaki noktayı atar (`sap_scratch.` → `sap_scratch`).
- 8.3 kısa adı çözer (`SAP_SC~1`).
- Harf farkını aynı girdiye çözer.

`os.path.lexists(takma_ad)` True döner, koruma listesi ise metni tanımaz ve gerçek girdi silinir.

**Why:** 2026-12-15'te türetilmiş bir depodaki `gecici_temizlik.py`'nin bağımsız incelemesinde ölçüldü. Plana elle yazılan `sap_scratch.`, `keepme.`, `target.` ve `SAP_SC~1`, KORU / açık iş çapası / ters bağ korumalarını atlatıp silindi. Birebir ad kontrol grubu ise korundu. Silme `.tmp` dışına çıkmadı. Aynı desen çekirdek aracında da delindi (çekirdek Issue #485). Yazar ve yazarın kendi testleri yalnız birebir adı denemişti.

**How to apply:** ad tabanlı koruma kararı veren her araçta adı önce gerçek girdi kümesiyle (`{e.name for e in os.scandir(dizin)}`, büyük/küçük harf duyarlı) BİREBİR eşleştir.
- Birebir değil ama bir girdiye çözülüyorsa: reddet. Elle düzenlenmiş girdi ise işlemin tamamını reddet.
- Testlere sondaki nokta, büyük harf ve 8.3 (`GetShortPathNameW`; birimde kapalıysa açık SKIP) vakalarını kontrol grubuyla koy.
- İncelemede "plana elle eklenen korunan ad silinmez" testini gördüğünde takma ad varyantını sor.

Son-doğrulama: 2026-12-21 · Applies-to: Windows'ta dosya silen/koruyan her betik (türetilmiş depolar, çekirdek, proje araçları). Linux/macOS'ta sondaki nokta ayrı ad sayılır — ÖLÇÜLMEDİ.
