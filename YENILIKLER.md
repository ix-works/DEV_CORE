# YENİLİKLER — çekirdeği kullananların bilmesi gereken değişiklikler

Bu dosya **tüketici-görünür** değişikliklerin kaydıdır: yeni komut, yeni prosedür, kullanıcının
çalışma biçimini değiştiren kural, elle yapılması gereken bir kurulum adımı. Altyapı ayrıntısı
`governance/infra-changelog.md`'de kalır.

**Nasıl görünür:** `/core-guncelle` raporu, güncelleme öncesi ve sonrası arasında bu dosyaya eklenen
girdileri listeler (`python core/scripts/cekirdek_yenilikler.py --once <sha>`); çekirdek origin'in
gerisindeyken oturum açılışı da gelecek yenilikleri tek satırda söyler.

**Biçim (araç bu başlığı ayrıştırır — değiştirme):** en yeni en üstte;
`## YYYY-MM-DD — <başlık>` + madde işaretli gövde: ne geldi · kimin için · nasıl kullanılır ·
elle yapılacak adım (varsa).

---

## 2026-12-13 — Oturum komutları: `/basla` · `/gunsonu` · `/otonom`

- **Ne geldi:** günlük çalışmanın üç ucu prosedüre bağlandı. Komut adını yazmak şart değil —
  "nerede kaldık", "gün sonu yap", "ben kalkıyorum devam et" aynı prosedürü başlatır. Katalog: [`KOMUTLAR.md`](KOMUTLAR.md).
  - `/basla [PAKET]` — açılış raporu: depolar, önceki gün sonu tamam mı, aktif paket, üç kovada açık işler.
  - `/gunsonu` — sırası sabit gün sonu; iş listesi ayrı adım ve **önce→sonra tablosu**; sonda kapanış tablosu.
  - `/otonom [hedef | bitir]` — kalkmadan sözleşme + tüm sorular; yokken bütçeli çalışma; dönüşte tur raporu.
    Mod kullanıcının ilk mesajıyla kapanır. Varsayılan: PR açılır, merge edilmez.
- **Yeni araçlar:** `oturum_durumu.py --acilis | --kapanis` (salt okur durum tablosu) ·
  `gecici_temizlik.py` (`.tmp` listeleme; `--sil` tek onaylı silme) · `cekirdek_yenilikler.py`.
- **Geçici dosya düzeni:** oturum işi `.tmp/is/<YYYY-MM-DD>-<konu>/` altına; `.tmp/` kökü araç durum dosyalarına ait.
- **Kural değişikliği:** CLAUDE.core §1.1'deki uzun gün sonu maddesi [`playbook/howto-gun-sonu.md`](playbook/howto-gun-sonu.md)'ye taşındı (içerik korunarak).
- **Elle yapılacak (mevcut projeler):** silme aracı yalnız şu kural projede varsa siler — `.claude/settings.json`
  `permissions.ask` listesine ekleyin: `"Bash(python core/scripts/gecici_temizlik.py --sil:*)"` (ve aynı biçimde
  `python3` · `py` · `py -3` önekli üç satır — şablondaki dört satır).
  Yeni kurulumlar şablondan alır. Kural yoksa araç silmeyi reddeder, listeleme çalışır.
