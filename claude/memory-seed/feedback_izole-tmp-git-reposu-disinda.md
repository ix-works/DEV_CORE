---
name: feedback_izole-tmp-git-reposu-disinda
description: "Test/probe için verilen izole TMP bir git reposunun (ör. C:\\<ÜST>\\<PROJE>\\.tmp) içindeyse \"git reposu değil\" tespitli testler yanlış FAIL verir; TMP repo dışında olmalı"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

Test veya probe koşusunda izole TMP/TEMP/TMPDIR ve scratch proje klasörleri **hiçbir git reposunun içinde olmamalı**. <PROJE>'nın `.tmp/` klasörü (bugün `…\<KÖK>\<ÜST>\<PROJE>\.tmp`) reposunun İÇİNDE kalıyor. Git tespiti yapan kod orada üst repoyu buluyor.

**Neden:** 2026-09-15'te türetilmiş bir deponun kök takımı (adim4 dalı) TMP=`C:\<ÜST>\<PROJE>\.tmp\adim4-lider\tmp` ile koşuldu *(o dönemin yolu; 2026-09-16'da taşındı — [[feedback_makine-tasinmasi-yol-kaymasi]])*. Sonuç 217 testte 28 FAIL oldu; hepsi "git reposu değil" tespiti yapan testlerdi (doctor, yeni_proje, behavior_manifest template modu). Aynı kodla ajanın koşusu 0 failure verdi. Kodda hata yoktu, koşu ortamı bozuktu. Kontrol koşusu için TMP scratchpad'e (repo dışı) alındı. Foundation takımı <PROJE> altındaki TMP ile geçiyor; o takım git tespitine dayanmıyor.

**Nasıl uygulanır:**
- Brifte TMP verirken repo dışı bir yol seç: oturum scratchpad'i ya da `%LOCALAPPDATA%\Temp\<ad>`.
- Önce `git -C <yol> rev-parse --show-toplevel` ile repo dışında olduğunu doğrula; hata dönmesi beklenir.
- Koşu sonuçları ajanın koşusuyla çelişirse önce ortam farkına (TMP, cwd, env) bak, sonra koda.

Son-doğrulama: 2026-09-15 · Terfi: 2026-12-21
Applies-to: git tespiti yapan script/test takımları (türetilmiş bir deponun kök takımı, doctor/yeni_proje/new_project/behavior_manifest); izole TMP ile koşulan her doğrulama

İlgili: [[feedback_ajan-bekcisi-her-zaman]]
