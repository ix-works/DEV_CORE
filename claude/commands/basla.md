---
description: "Oturum açılışı — nerede kaldık; depolar, önceki gün sonu, aktif paket, açık işler (üç kova) ve önerilen adım. Argümanla aktif paketi değiştirir."
argument-hint: "[PAKET]"
---

Kullanıcı oturumu açıyor ve *nerede kaldığımızı* soruyor. **Kanonik prosedür:
`core/playbook/howto-oturum-baslangici.md`** — bu komut onun yürütme sırasıdır; çakışmada howto kazanır.
Howto'yu oku, sonra sırayla yürüt:

1. Ekran teyidi verilmediyse ver (CLAUDE.core §3) · `python core/scripts/validators/run_all_validators.py --quick`.
2. `python core/scripts/oturum_durumu.py --acilis` — üç depo, önceki gün sonu, aktif paket, açık iş adayları, çekirdek.
   Araç yoksa howto §2–§5 ölçümlerini elle yap.
3. Önceki gün sonunda eksik varsa (main'e girmemiş iş · push'suz hafıza · **kapanmamış otonom defteri**) raporun İLK maddesi.
4. Aktif paketin günlük son bloğu + RESUME çapasının en üst bloğu.
5. Açık işleri üç kovaya ayır: bizde · kullanıcı/müşteri bekliyor · tetik bekliyor.
6. Howto §7 rapor biçimiyle raporla, kısa kapanış tablosu ekle ve **dur** — kullanıcı seçmeden iş başlamaz.

Argüman verildiyse (`$ARGUMENTS` boş değil): kullanıcı aktif paketi `$ARGUMENTS` yapmak istiyor —
howto §6: üç yer birlikte (proje `CLAUDE.md` aktif paket satırı · `project.yaml:active_package` ·
`.claude/active_package`), dal + PR ile. Değişikliği raporun başında söyle.

Bu komut hiçbir işi başlatmaz ve (paket değişimi dışında) hiçbir dosyayı değiştirmez.
