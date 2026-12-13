# KOMUTLAR — çekirdeğin slash komut kataloğu

Bu çekirdeği kullanan her projede aşağıdaki komutlar `/` menüsünde görünür (`claude/commands/`
projeye `.claude/commands` bağıyla gelir; çekirdek güncellenince yeni komut kendiliğinden düşer).
**Komut adını yazmak şart değildir:** "Doğal dil" sütunundaki istekler aynı prosedürü başlatır
(CLAUDE.core §1.1 OTURUM KOMUTLARI). Her komut ince bir yürütme sırasıdır; kanonik prosedür
"Prosedür" sütunundaki howto'dadır ve çakışmada howto kazanır.

| Komut | Doğal dil | Ne yapar | Prosedür |
|---|---|---|---|
| `/basla [PAKET]` | "nerede kaldık", "en son ne yaptık", "hatırla", "başlayalım" | Depolar · önceki gün sonu tamam mı · aktif paket son durum · açık işler üç kovada · önerilen adım. Salt okur; kullanıcı seçmeden iş başlamaz. Argümanla aktif paketi üç yerde değiştirir | [`playbook/howto-oturum-baslangici.md`](playbook/howto-oturum-baslangici.md) |
| `/gunsonu` | "gün sonu yap", "günü kapat", "iş listelerini güncelle" | Envanter · günlük · iş listeleri (önce→sonra tablosu) · hafıza · gözlemler · PR→CI→merge · geçici dosyalar · kapanış tablosu | [`playbook/howto-gun-sonu.md`](playbook/howto-gun-sonu.md) |
| `/otonom [hedef \| bitir]` | "ben kalkıyorum devam et", "ben yokken bitir", "gece çalış" | Kalkmadan: sözleşme + varsayılan izinler + tüm sorular · yokken: bütçeli çalışma, durum defteri · dönüşte: tur raporu. Kullanıcının ilk mesajı ya da `bitir` modu kapatır | [`playbook/howto-otonom-mod.md`](playbook/howto-otonom-mod.md) |
| `/core-guncelle` | "core güncelle", "çekirdeği güncelle" | Çekirdeği çeker, bu makinedeki tüm projeleri hizalar, doğrular, **neler geldiğini** raporlar | [`playbook/howto-cekirdek-guncelleme.md`](playbook/howto-cekirdek-guncelleme.md) |
| `/onboard` | "kurulumu doğrula" (ilk kurulum sonrası) | `team_setup` sonrası ortamı repo sahibiyle paralel hâle getirir ve doğrular | [`ONBOARDING.md`](ONBOARDING.md) |

Bir günün tipik akışı: `/basla` → iş → (kalkarken `/otonom`) → `/gunsonu`.

## Yeni komut eklerken

1. Kanonik prosedür `playbook/howto-<konu>.md` (komut onun kopyası değil, yürütme sırası).
2. `claude/commands/<ad>.md` — frontmatter `description:` (tırnaklı), gerekiyorsa `argument-hint:`. Dosya adı Türkçe karaktersiz.
3. Bu tabloya satır (doğal dil karşılıklarıyla).
4. [`YENILIKLER.md`](YENILIKLER.md)'ye tarihli girdi — tüketiciler `/core-guncelle` raporunda görür.
   Girdi unutulsa da `cekirdek_yenilikler.py` git farkından yeni komutu listeler; girdi yine de yazılır
   (ne işe yaradığını ve nasıl kullanıldığını yalnız girdi söyler).
