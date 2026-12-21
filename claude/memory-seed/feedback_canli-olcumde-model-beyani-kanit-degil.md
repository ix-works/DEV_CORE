---
name: feedback_canli-olcumde-model-beyani-kanit-degil
description: "Bir ajan/model'e canlı ölçüm yaptırırken kanıt modelin çıktısı DEĞİL motorun kendi izidir (log satırı, işaret dosyası); model araç çağırmadan sonuç uydurabilir"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

Bir LLM aracına (bir ajan motoru, Claude Code, herhangi bir ajan) **canlı davranış ölçümü** yaptırırken —
"şu komut deny ediliyor mu", "şu kural tetikleniyor mu" — **kanıt modelin çıktısı DEĞİLDİR.**
Kanıt, ölçülen motorun kendi bıraktığı **yan etkidir**: log satırı, işaret dosyası, oluşan/oluşmayan
dosya, exit kodu. Model, hiç araç çağırmadan makul görünen bir sonuç tablosu **uydurabilir**.

**Why:** 2026-09-17, türetilmiş bir depoda deny-deseni ölçümü. Bir alt-ajanın ilk toplu koşumunda model hiçbir
bash aracı çağırmadan `01: RED … 09: RED` diye eksiksiz bir sonuç listesi yazdı. Ajan bunu kanıt
saymadı, çünkü **kontrol ölçütü motordaydı**: `<AJAN-MOTORU>` günlük dosyasında `BgJob started`
satırı YOKTU ve komutun yaratması gereken işaret dosyası da yoktu. Ölçüm baştan kuruldu; ikinci
turda çalışan 19 komutun tam metni logda göründü, reddedilenlerin hiçbiri logda yoktu. Yani doğru
sonuç ancak motor izine bakılınca çıktı; modelin beyanı doğru olsaydı bile **kanıt değeri sıfırdı**.

**How to apply:**
- Canlı ölçüm brifinginde **kanıt kaynağını komut olarak yaz**: "kanıt = `<log dosyası>` içinde
  `<işaret>` satırı + `<dosya>` varlığı", "modelin RED/OK demesi kanıt değildir".
- **Negatif kontrol şart:** çalışması beklenen bir komut gerçekten çalıştı mı (log + yan etki),
  reddedilmesi beklenen gerçekten yok mu. İkisi yoksa elinde yalnız bir anlatı vardır.
- **Config'i cwd dışına al:** model, ölçülen kural dosyasını çalışma dizininde görürse sonucu
  "okuyup" üretebilir. Kuralları motorun yapılandırma dizini değişkeniyle (Claude Code'da
  `CLAUDE_CONFIG_DIR` — `governance/infra-test-recipes.md`) ölçüm dizininin dışına taşı; ⚠ bu değişken
  ölçülen varsayılan yolu da değiştirir: [[feedback_lab-yalitim-degiskeni-olculen-yolu-maskeler]].
- ⚠ **Kontrol grubu komutları GERÇEKTEN ÇALIŞIR** (deny edilmedikleri için): lab dizini tek
  kullanımlık ve repo dışında olsun, kontrol komutu çalışsa da zararsız olsun (`--dry-run`, `status`,
  `echo`). Gerçek yıkıcı bir komutu "kontrol" diye koşturma.
- Bu, [[feedback_arac-basarisizligini-zararsiz-sayma]] ve [[feedback_ajan-olumsuz-donusu-kanitla-sorgula]]
  derslerinin ölçüm tarafındaki karşılığıdır: orada "araç başarısız dedi"ye, burada "model başarılı
  dedi"ye güvenilmiyor.

Son-doğrulama: 2026-12-21
Applies-to: LLM aracının davranışını canlı ölçen her iş; tüm projeler
