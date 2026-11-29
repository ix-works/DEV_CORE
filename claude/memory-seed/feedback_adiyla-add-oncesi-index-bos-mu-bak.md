---
name: feedback_adiyla-add-oncesi-index-bos-mu-bak
description: "`git add <yol> && git commit` ADIYLA ekleme bile korumaz — index'te başkasının (ajanın `git rm`'i) staged işi varsa o da commit'e girer; commit öncesi `git diff --cached --name-only` ölç"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

Dosyaları adıyla eklemek (`git add <yol>`) yalnız EKLEDİĞİN dosyayı seçer; index'te zaten staged duran başka değişiklik (ör. bir alt-ajanın `git rm` ile hazırladığı silmeler) aynı `git commit`'e sessizce girer.

**Why:** 2026-11-28 bir ortak kütüphane turunda lider `git add governance/CORE-INDEX.md && git commit` yaptı; doküman ajanının staged bıraktığı 4 görüntü silmesi "chore: CORE-INDEX" commit'ine karıştı. Son hâl doğruydu, commit atfı yanlış; doküman kapısı yakaladı (LOW).

**How to apply:** paylaşılan ağaçta her commit'ten ÖNCE `git diff --cached --name-only` — boş olmalı (ya da yalnız senin dosyaların). Alt-ajana `git rm` yaptırdıysan onun commit'ini AYRI ve ilk yap. İlgili: [[feedback_paralel-oturum-ayni-calisma-agacinda-degisikligi-tasir]].

Son-doğrulama: 2026-11-28 · Applies-to: paylaşılan çalışma ağacında lider commit'i (alt-ajan ağaçta çalışırken) · prior-art: yakın — core §1.1 "commit'e yalnız kendi dosyalarını ADIYLA ekle" (index'teki staged işi kapsamıyor)
