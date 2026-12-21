---
name: feedback_ajan-bekcisi-her-zaman
description: "Arka plan ajanı çalışırken lider DAİMA takılma bekçisi açık tutar (kural + araç çekirdekte); bu ders bekçiyi kurarken ölçülen tuzakları taşır: ad karışıklığı, TaskStop yetim süreç bırakır, meşgul/takılı ayrımı CPU artışıyla, UTC damga, yanlış alarmın bedeli"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

Arka planda ajan çalışırken lider her zaman bir takılma bekçisi açık tutar. Kural ve araç çekirdektedir: CLAUDE.core
§1.1 SUBAGENT KARARI (checkpoint-heartbeat) + ONAY BEKLEYEN AJANA MÜDAHALE · `scripts/agent_stall_watch.py` (Monitor ile
elle başlatılır; sinyal alt-ajan transkriptinde sonucu gelmemiş `tool_use` + yaş). Bu ders kuralı tekrarlamaz; bekçiyi
kurarken ve işletirken ölçülen tuzakları taşır.

**Why:** Kullanıcı 2026-09-14'te istedi: "çalışan ajanları arasıra kontrol et, uzun süre takılı kalmasınlar". Aynı gün "bugüne özel olmamalı, her zaman bu şekilde çalışıyor olmanı bekliyorum" dedi. Aynı oturumda iki ajan rapor vermeden durmuştu. Biri 45 dk boşta kalmıştı.

**How to apply — ölçülmüş tuzaklar:**
- ⚠ **AD KARIŞIKLIĞI — core'daki `agent_watchdog.sh` BU BEKÇİ DEĞİL** (ölçüldü 2026-09-16). O bir **SAP/ADT sağlık izleyicisi**: `.conn_adt`'ten `ADT_SAP_URL` okur, yoksa *"izleme kapali"* deyip **exit 0** verir ⇒ `.conn_adt`'siz bir projede çalıştırılırsa **sessizce hiçbir şey yapmaz** ve bekçi var sanılır.
- **TaskStop Git Bash süreç ağacını öldürmez (2026-09-23):** bir alt ajan kendi arka plan başlatıcısını TaskStop ile durdurdu; Git Bash'teki çocuk `xargs`/`<AJAN-MOTORU> run` süreçleri YETİM kaldı ve işi sürdürdü, ikinci başlatıcı aynı kopya klasörlerine yazınca 3 ölçüm koşumu çakıştı (kirli kanıt ayıklandı, temiz yeniden koşuldu). Kural: arka plan koşumu durdurulunca çocukları (komut satırıyla doğrulayıp) `taskkill //PID <win> //T //F` ile öldür; paralel ölçüm başlatıcısında her koşuma ayrı, önceden var olmayan çıktı klasörü ver (çakışma sessiz kalmasın). Alt ajan brifinglerine de yaz.
- ⭐ **BEKÇİ CANLILIK DEĞİL İLERLEME ÖLÇMELİ (2026-09-18, aynı oturumda İKİ yanlış alarm).**
  Yalnız `agent-<id>.jsonl` akışına bakan bekçi, **meşru uzun işi bekleyen** ajanı "asılı"
  sanar: ajan bir test bataryasını beklerken **hiç transcript olayı üretmez**. Ölçülen vaka:
  ajan `-k kapanis` bataryasında **2021 sn (33,7 dk)** sessiz kaldı, bekçi `TAKILMA?` bastı,
  ben "kurtarılamaz, TaskStop gerekir" teşhisi koydum — oysa ajan çalışıyordu ve batarya
  **12/12 yeşil** döndü. **AYIRT EDİCİ ÖLÇÜT SÜREÇ TABLOSU + CPU ARTIŞI:**
  · işçi süreç YOK → gerçek takılma · işçi VAR ve CPU **artıyor** → MEŞGUL (alarm değil)
  · işçi VAR ama CPU **iki turdur sabit** → süreç sıkışmış = gerçek takılma.
  ⚠ CPU'nun **artışı** şart: duran bir süreç de "çalışıyor" görünür. Windows'ta
  `Get-CimInstance Win32_Process` → `KernelModeTime + UserModeTime` (100ns tik ÷ 1e7 = sn);
  bekçinin kendi sürecini komut metninden ele. Olay seli olmasın diye **yalnız durum
  geçişlerinde** satır bas (Monitor çok olay üretirse otomatik durduruluyor).
- ⛔ **SAAT DİLİMİ — transcript damgaları UTC `Z`'dir (2026-09-18 ölçüldü).** `datetime.now()`
  (naive, yerel) ile `...Z` damgasını çıkarmak **anlamsız bir "geçen süre"** üretir; benim
  "1821 sn akışsız" teşhisim buydu, gerçek değer **16 sn**'ydi. DAİMA
  `datetime.fromisoformat(ts.replace("Z","+00:00"))` ↔ `datetime.now(timezone.utc)`.
  📌 Bu, "araç kendini kanıtlamasın" ailesinden: bekçi **sayı üretiyordu**, sayı **yanlıştı**
  ve çıktı sağlıklı görünüyordu ⇒ bekçi de [[feedback_olcum-araci-kendini-kanitlamasin]]
  gereği **bilinen doğru-pozitif + doğru-negatifle kalibre edilir**: eşiği 0 yapıp alarm
  ürettiğini, canlı bir işçi varken MEŞGUL dediğini ve kendini işçi saymadığını ÖLÇ.
- **Yanlış alarmın bedeli sıfır değildir:** her yanlış `TAKILMA?` bir düzeltici SendMessage
  doğurur; o mesaj çalışan ajanın turuna girer ve onu **gerçekten** böler. İki kez oldu.

Son-doğrulama: 2026-12-21
Applies-to: tüm projeler, arka plan ajanı kullanan her lider oturumu

İlgili: [[feedback_lider-bloke-olmama-background-dispatch]] · [[feedback_agent-briefing-sendmessage-main]] · [[feedback_arka-plan-isi-bekleyen-ajan-bekciye-gorunmez]]
