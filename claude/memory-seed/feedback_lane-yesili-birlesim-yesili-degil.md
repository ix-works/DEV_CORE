---
name: feedback_lane-yesili-birlesim-yesili-degil
description: "Paralel lane'ler tek tek yeşilken birleşimleri kırmızı olabilir; entegrasyon dalı işin SONUNDA değil ERKEN kurulur — çakışmasız merge, çakışmasız test demek değildir"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

Paralel çalışan lane'lerin her biri kendi dalında yeşil olması, **birleştiklerinde yeşil olacakları
anlamına GELMEZ.** Git'in "çakışma yok" demesi yalnız **metinsel** çakışma olmadığını söyler;
bir lane'in eklediği veri, başka bir lane'in testindeki bir **varsayımı** sessizce çürütebilir.
⇒ Entegrasyon dalı, bütün lane'ler bitince değil, **ilk lane'ler biter bitmez** kurulur ve
etkilenen test süzgeçleri orada koşulur.

**Why:** 2026-09-17, türetilmiş bir depo. Altı lane paralel koştu; lane A (izin desenleri) ve lane B (doctor
override WARN) **tek başlarına yeşildi** ve `integrasyon/2026-09-17` dalına **metinsel çakışma
olmadan** birleştiler. Ama birleşik ağaçta `-k doctor` → 67 test, **1 failure**
(`test_ezme_uzun_ask_deny_ezebilir_warn`). Sebep: lane B'nin testi WARN satırında
"**tam olarak TEK** deny listelenir" varsayımına çivilenmişti (beklenen metin deny'dan hemen
sonra `—` ile bitiyordu); lane A'nın eklediği `*git reset *--hard*` deseni aynı komuta uyan
**ikinci** bir template deny'ı yarattı. Davranış DOĞRUydu, çivi kırılgandı. Kullanıcının planı
"en sonda tek toplu CI" olduğu için, entegrasyon dalı erken kurulmasa bu kırılma **tek CI
koşumunda ve merge anında** ortaya çıkacaktı.

**How to apply:**
- Lane'ler bitince **hemen** bir entegrasyon dalı aç (`git worktree add -b integrasyon/<tarih>
  <yol> origin/main`) ve biten dalları oraya merge et. Kalan lane'leri **entegrasyon dalından**
  türet — böylece her lane diğerlerinin işini görür.
- Merge'ün çakışmasız geçmesi **kanıt değildir**: birleşik ağaçta etkilenen test süzgeçlerini
  koş. Ucuz alt küme yeter (dokunulan modüllerin `-k` filtreleri); tam takım CI'ya kalır.
- Düzeltmeyi **entegrasyon dalında değil, kusuru SAHİPLENEN lane'in dalında** yap, sonra o dalı
  yeniden merge et — yoksa lane'in kendi tarihçesi eksik kalır ve düzeltme merge'de kaybolur.
- Bu sınıfın tipik kaynağı **aşırı-belirtilmiş (over-specified) assertion**'dır: "tam olarak N
  tane", "listenin tamamı şu", "hemen ardından şu karakter". Testin asıl iddiasını koru,
  yan koşulu gevşet (ör. "ad geçiyor **ve** özet satırına düşmüyor").
- Bu, `git cherry`'nin squash-merge körlüğüyle (CLAUDE.core §1.1 WORKTREE 3) aynı aileden: git'in yapısal cevabı
  ("merge edildi", "çakışma yok") **içeriğin doğruluğu hakkında bir şey söylemez**.

- **2. kaynak — çoğaltılmış fixture listesi (2026-09-23, türetilmiş bir depo):** bir iş kalemi yeni zorunlu dosyayı üretim listesine ve BİR test fixture'ına ekledi, lane yeşildi; aynı listenin ikinci kopyası (`test_yayin_surumleri`) 8 testi kırdı — birleşimde hedefli koşumda yakalandı. Listeye öğe eklerken listenin TÜM kopyalarını ara (`grep` son öğeyle), yalnız bildiğini değil.

Son-doğrulama: 2026-09-23 · Terfi: 2026-12-21
Applies-to: çok-lane paralel çalışılan her repo; özellikle "sonda tek toplu CI" stratejisi
