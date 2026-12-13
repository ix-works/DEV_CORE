---
description: "Gün sonu — envanter, günlük, iş listeleri (önce→sonra tablosu), hafıza, gözlemler, PR→CI→merge, geçici dosyalar ve kapanış tablosu. Ek talimat gerektirmez."
---

Kullanıcı günü kapatmak istiyor. **Kanonik prosedür: `core/playbook/howto-gun-sonu.md`** — bu komut
onun yürütme sırasıdır; çakışmada howto kazanır. **Ek talimat bekleme**; howto'yu oku ve adımları
**bu sırayla, hiçbirini atlamadan** yürüt. Gereksiz adım kapanış tablosuna `gerekmedi — <neden>` yazılır.

0. Çalışan ajan → checkpoint + nihai rapor; bekçiyi kapat.
1. `python core/scripts/oturum_durumu.py --kapanis` — envanter + iş listesi adayları + gözlemler.
2. Dokunulan her paketin `SESSION_NOTES.md`'sine blok.
3. **İş listeleri (ayrı adım):** aday başına karar (KAPANDI ölçüm satırıyla · İPTAL karar cümlesiyle ·
   KATILDI · AÇIK-güncellendi · dokunulmadı) → kapananlar arşive · yeni kalemler eklenir → RESUME
   çapaları → proje `CLAUDE.md` paket haritası + aktif paket üç yer → **iş listesi değişiklik tablosu**.
4. Hafıza: dersler + `seed:` · `seed_memory.py --terfi-adaylari` kararları (günlüğe kalem başına satır) ·
   `MEMORY.md` bütçesi · hafıza deposu commit + push.
5. Gözlemler: recall durumu · çekirdek Issue (sahip makinede, etiket süzmeden) · `izin_bekleme_taramasi.py --gun 1` · `team_setup.py --wt-denetim`.
6. Git: PR → CI yeşil → squash-merge → `headRefOid` ölçümü → dal sil → main eşitle → `origin/main..main` boş + uzakta yalnız main.
   Kapıdan geçmemiş iş dal olarak kalır, RESUME'ye yazılır, kullanıcıya söylenir.
7. `python core/scripts/gecici_temizlik.py` → listeyi göster → kullanıcı ekrandaysa
   `python core/scripts/gecici_temizlik.py --sil` (tek onay penceresi; `--sil` ilk argüman).
8. Howto §9 **kapanış tablosu** + açık kalanlar + "yarın ilk iş".

⛔ `✗` satırı varken "gün kapandı" deme. ⛔ Elle `rm -rf` ile temizlik yapma; silme komutunu kullanıcıya komut olarak verme.
Otonom turdan çağrıldıysa merge (adım 6'da PR açılır, merge edilmez) ve silme (adım 7'de yalnız listele) yapılmaz.
