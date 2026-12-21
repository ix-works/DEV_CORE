---
name: feedback_ruleset-bypass-pull-request-ci-yi-de-otomatik-atlar
description: "GitHub ruleset'te bypass_mode:pull_request olan aktör PR merge ederken ZORUNLU CI kontrollerini de OTOMATİK atlar (--admin yazmadan); tek geliştiricili repoda \"kırmızı CI merge olmaz\" kuralı fiilen ölü. Çekirdek belgelerdeki ters iddia (\"CI atlanamaz\") 2026-12-21'de düzeltildi"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

**Olgu (ölçüldü 2026-09-26, public kişisel repo, GitHub Pro):** ruleset `pull_request` (0 onay) +
`required_status_checks` (5 kontrol, strict=false) + `bypass_actors=[{RepositoryRole admin (id 5), bypass_mode: pull_request}]`.
Admin hesabı, zorunlu kontrollerin HİÇBİRİ koşmamış bir PR'ı `gh pr merge --merge` ile (`--admin` YOK) merge etti.
`rulesets/rule-suites` kaydında sonuç `bypass`; aynı dala doğrudan push / force push / silme denemeleri `fail` (red).
Bypass boşaltılınca aynı PR hem normal hem `--admin` merge'de reddedildi: "5 of 5 required status checks are expected".

**Why:** Bypass "acil durumda bilinçli kullanılan kaçış" diye tasarlandı; GitHub ise bypass hakkı olan aktörün PR
merge'ünde kuralı sessizce ve otomatik atlıyor. Repoda merge eden tek kişi o aktörse kural hiç işlemez — ve bunu
yalnız davranış ölçümü gösterir: `rules/branches/main` kuralı "aktif" listeler (kural var ≠ kural engelliyor).

**How to apply:**
- Tek geliştiricili repoda CI zorunluluğu isteniyorsa `required_status_checks` kural setinde bypass **boş** olsun.
  Acil durum çıkışı = kural setini ayarlardan geçici kapatmak (görünür, bilinçli). Force-push/silme kuralı zaten bypass'sız.
- Ruleset kurduktan sonra davranışı DENEME ref'inde ölç (aynı kurallar, `kural-deneme/*` hedefli geçici ruleset):
  doğrudan push · force push · silme · CI'sız PR merge · `--admin` merge + kuralsız dalda kontrol grubu; sonra temizle.
  Gerçek main'de deneme YAPMA (kural çalışmıyorsa geçmiş bozulur).
- ⚠ Kapsam: yalnız `RepositoryRole` aktörü ölçüldü; `OrganizationAdmin` aktörü (çekirdek modeli) ÖLÇÜLMEDİ —
  aynı davranış beklenir ama kanıt değildir.
- Çekirdek belgeler 2026-12-21'e kadar ters iddia taşıyordu ("CI atlanamaz" `PROJECT_BOOTSTRAP.md:217-218` ve
  `claude/CODEOWNERS.template:17` · "CI bypass edilemez" `docs/ix-works-mimari-kilavuzu.md:1088`); Issue #486 ile düzeltildi.
  Çekirdek ruleset'i (canlı okundu 2026-12-21) `OrganizationAdmin:pull_request` bypass'ını `required_status_checks` ile
  birlikte taşır ⇒ CI kontrolü kural değil DİSİPLİNdir: CLAUDE.core §1.1 MERGE (merge öncesi `statusCheckRollup`, `merge_pr.py`).

prior-art: bulundu — [[feedback_merge-yalniz-ci-yesilse-admin-bypass-yasak]] (`--admin` ile kırmızı merge, 2026-08-29);
bu ders `--admin` YAZMADAN da atlandığını ekler.
Son-doğrulama: 2026-12-21 · Applies-to: GitHub rulesets, tek geliştiricili repolar (türetilmiş depolar, çekirdek ruleset tasarımı).
