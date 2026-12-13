---
name: feedback_brif-dogrulama-kadansini-ezme-sure-patlar
description: "FE brifinde gerekçesiz ağır doğrulama (eski↔yeni karşılaştırmalı tarayıcı turu) istemek süreyi katlar — kadans ajan tanımından gelir; ağır tur gerekiyorsa tek eksene daralt ve süreyi kullanıcıya baştan söyle"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

Brifteki doğrulama satırı ajan tanımının kadansını gerekçesiz ezmez. Kural `claude/templates/spawn-brief.md` §2'de yazılı (*"DOĞRULAMA KADANSI ajan tanımından gelir — brif onu EZMEZ"*, Issue #417); bu ders o kural varken uygulanmadığı vakadır.

**Why:** Vaka 2026-12-10: lider, FE ajanının varsayılan HAFİF doğrulamasını ezip "eski ↔ yeni build, iki mock sunucu, gerçek tarayıcı, tüm senaryolar" istedi. Refaktör partisi 42 dk sürdü (önceki dalgada rapor başına FE build 21–28 dk); ayrı refaktör partisi ve ayrı TS turuyla tek pilot rapor ~2 saati geçti. Kullanıcı *"basit bir düzenleme, bu kadar sürmesi normal değil"* dedi. Ağır doğrulama her partiye ve her kapı turuna çarpan olarak biner; kullanıcı süreyi iş büyüklüğüyle ölçer.

**How to apply:** Brife test/doğrulama satırı yazarken:
1. Önce ajan tanımının kadansını kullan.
2. Ağır tur gerekiyorsa (ör. paylaşılan kütüphane refaktörü) tek eksene daralt (ör. yalnız ağ izi, 1 uygulama) ve gerekçeyi brife yaz.
3. Tahmini süreyi kullanıcıya baştan söyle. Paylaşılan kodu değiştiren ön-refaktör ayrı süre kalemidir.

Kalite ödünü değildir: kanıt derinliği işe orantılanır. İlgili: [[feedback_kalite-hizdan-once-tasarim-olcutu]].

prior-art: bulundu `claude/templates/spawn-brief.md` §2 (kural) — bu kayıt vaka + daraltma yöntemidir
Son-doğrulama: 2026-12-10 · Applies-to: FE build brifleri (tüm profiller)
