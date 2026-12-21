---
applies_to: [all]
---

# HOWTO — Gün sonu (`/gunsonu`)

> **Ne zaman:** kullanıcı *"gün sonu yap"*, *"günü kapat"*, *"iş listelerini güncelle"* dediğinde ya da
> `/gunsonu` yazdığında · otonom tur sözleşmesi bitişte gün sonu istediyse ([`howto-otonom-mod.md`](howto-otonom-mod.md)).
> Komut adı yazılmasa da **bu prosedür** yürür — istem ne kadar kısa olursa olsun adımlar aynıdır.
> **Kim:** lider. Alt ajan gün sonu yürütmez.
>
> **Neden bir prosedür:** gün sonu adımları eskiden çekirdek kuralına gömülü bir paragraftı ve
> istemin ayrıntısına göre eksik yürüyordu. Ölçüm (bir projede 22 gün sonu koşumu): hafıza push'u
> 22/22, PR→CI→merge 17/22, çekirdek Issue kontrolü 15/22, RESUME yazımı 13/22, paket haritası
> güncellemesi 3/22; 4 kısa koşumda dört gözlem birden atlandı; bir gün hiç koşmadı. İş listesi
> 5.000+ satıra büyüdüğü için "baştan sona tara" talimatı uygulanamaz hâle gelmişti.

## 0. İlkeler

- **Sıra sabittir.** Adım atlanmaz; gereksizse kapanış tablosuna `gerekmedi — <neden>` yazılır.
- **Her adım kanıt bırakır.** "Yaptım" cümlesi kanıt değildir; komut + sonuç satırı ya da dosya:başlık.
- **İş listesi ayrı, görünür bir adımdır** (§4) ve bir **önce → sonra tablosu** üretir.
- **Kapıdan geçmemiş iş main'e GİRMEZ** — gün kapansın diye kapı atlanmaz (§7).
- Veri toplamayı betik yapar (`oturum_durumu.py --kapanis`); model seçmez, betiğin aday listesi üzerinden karar verir.
- ⛔ Onay penceresi açan komut yazılmaz (CLAUDE.core §1.1) — tek istisna §8'deki **bilinçli** tek onaylı temizlik.

## 1. Adım 0 — Çalışan ajan var mı

Arka planda çalışan ajan varsa: checkpoint iste (`SendMessage`), nihai raporunu al, sonra devam et.
Takılma bekçisi (`agent_stall_watch`) açıksa kapat (`TaskStop`). Worktree kapatmadan önce ajanın
nihai raporu alınmış olmalı.

## 2. Adım 1 — Envanter

```bash
python core/scripts/oturum_durumu.py --kapanis
```

Çıktı: üç depo (proje · çekirdek · hafıza) · bugünün commit'leri · bugün dokunulan paketler ·
iş listesi aday kalemleri · hafıza durumu · gözlemler · git · geçici dosyalar · aktif paket tutarlılığı
+ KAPSAM BEYANI. `ÖLÇÜLEMEDİ` satırı elle tamamlanır ya da kapanış tablosunda öyle kalır —
*ölçülemedi ≠ temiz*. Araç yoksa (eski çekirdek) aynı bölümleri elle topla.

## 3. Adım 2 — Günlük (`SESSION_NOTES.md`)

Bugün dokunulan **her** paketin `<source_root>/<MOD>/<PKG>/SESSION_NOTES.md`'sine tarihli blok:
yapılan · ölçüm (komut + sonuç) · karar + gerekçe · açık kalan · sıradaki adım. Günlük **durum
tutmaz**: açık iş §4'teki kanonik yerinde yaşar, günlük ona link verir.

## 4. Adım 3 — İş listeleri (ayrı adım, atlanmaz)

`governance/deferred-triggers.md` bir **iş listesidir**; RESUME çapaları ve proje `CLAUDE.md`
paket haritası da öyle. Kanonik yer tablosu: CLAUDE.core §1.1 KAPANIŞ DİSİPLİNİ madde 2.

**a. Aday listesi** — `oturum_durumu.py --kapanis` K2 bölümü: bugün dokunulan paket/konuların
kalemleri + bugünün commit'lerinde, diff'lerinde, günlük bloklarında adı geçen kalem kodları.
Listeyi model kurmaz; betiğin listesine bugün konuşmada kapanan ama betiğin göremediği kalemler eklenir.

**b. Kalem başına karar** — her aday için tek biri:

| Karar | Kaynak (zorunlu) |
|---|---|
| `KAPANDI` | **ölçüm çıktısı satırı** (komut + sonuç; ör. `validator … → 0 bulgu`, readback md5 eşit). PR numarası / "merge edildi" tek başına kanıt DEĞİLDİR — kalemin hangi eksenini kapattığını söylemez |
| `İPTAL` | karar cümlesi (kim, ne dedi) |
| `KATILDI` | katıldığı iş/madde |
| `AÇIK — güncellendi` | yeni durum satırı (ne değişti) |
| `dokunulmadı` | — (adaydı ama bugün ilerlemedi) |

**c. Taşı ve ekle** — kapanan · iptal edilen · katılan her kalem kaynağıyla işaretlenip
`governance/archive/` altındaki deferred arşivine **taşınır**; canlı dosyada yalnız açık kalem
kalır. Bugün doğan ertelenmiş iş **aynı anda** eklenir.
*(Vaka 2026-09-25: kalemler başka maddeyle yapılmış ya da vazgeçilmiş göründüğü hâlde "açık"
duruyordu; kapananlar gövdeleriyle kaldığı için dosya 7.937 satıra şişip taranamaz olmuştu.)*

**d. RESUME çapaları** — dokunulan çapanın en üst bloğu bugünkü duruma getirilir; kapanan çapa
`governance/archive/`'a taşınır (üste ✅ koyup gövde bırakılmaz).

**e. Proje `CLAUDE.md`** — paket haritası satırı (genel durum) güncel mi; aktif paket değiştiyse
**üç yer birlikte**: `CLAUDE.md` aktif paket satırı · `project.yaml:active_package` · `.claude/active_package`.

**f. Çıktı — iş listesi değişiklik tablosu** (kapanış raporuna girer):

| Kalem | Önce | Sonra | Kanıt |
|---|---|---|---|
| `T-…` | açık | KAPANDI → arşiv | `<komut> → <sonuç>` |
| `T-…` | — | YENİ (açık) | doğduğu iş |

Değişiklik yoksa tabloya `değişiklik yok — <aday sayısı> aday incelendi` yazılır.

## 5. Adım 4 — Hafıza

1. Bugün öğrenilen ders yazıldı mı (feedback dosyası + `metadata.seed: evet|hayir` yazım anında).
2. **Tohum terfi gözlemi:** `python core/scripts/seed_memory.py --terfi-adaylari` — salt-okunur, gate değil.
   ⭐ **Gözlem → KARAR:** çıktının `GÜN-SONU KARARI BEKLEYENLER` bölümü boş değilse **aynı gün**
   kalem başına karar: `evet` → tohuma terfi (genericize; sahip makinede PR, yazma yetkisiz klonda
   Issue) · `<YOK>` → `seed:` kararı · `(a-taze)` (tohumda olup son 7 günde yerelde düzenlenen ders) →
   kural değiştiyse ya da ters döndüyse tohum güncellenir, yalnız yerel vaka ayrıntısıysa bırakılır.
   **Karar nereye yazılır:** o günün günlük bloğuna kalem başına tek satır
   (`<ders> → terfi | tohum güncellendi | bırak`). Araç kararı ayırmaz: `(a-taze)` kalemi 7 gün
   listede kalır; satırı bulunan kalem ertesi gün yeniden karar istemez.
   ⚠ `--birlestirildi <dosya>` yalnız tohum ilerlediğinde iz yazar — karar kaydının yerini tutmaz.
   ⚠ Yerel `seed:` alanının dolu olması geri akış kararının işareti DEĞİLDİR.
   *(Vaka 2026-11-12: karar bağlanmadığı için "yerelde düzenlenmiş" kovası 258'e birikti; kuralı
   ters dönmüş dersler diğer makinelere eski hâliyle gitti.)*
3. `MEMORY.md` satır bütçesi (yeni satır hub'a mı gitmeli).
4. **Hafıza git'i commit + push** — hafıza dizini kendi özel remote'lu deposundadır; push'suz hafıza yedeksizdir.

## 6. Adım 5 — Gözlemler (hepsi gözlemdir, GATE DEĞİL)

`oturum_durumu.py --kapanis` K4 bölümü bunları toplar; araç yoksa tek tek koş:

- **JIT-recall durumu:** `.tmp/recall-index.status` — `sonuc` `OK` mu, `zaman` bugünden mi, `yetim`
  düşük mü, `memory` sayısı ders dosyası sayısıyla uyumlu mu. Bu **manuel üretim değil, gözlemdir**
  (indeksi `recall_inject` tazeler). Dosya yoksa ya da `sonuc` hata ise stderr notu kuyruk kaydına.
- **Gelen çekirdek bildirimi** (yalnız çekirdek SAHİBİ makinede):
  `gh issue list --repo <ORG>/DEV_CORE --state open --json number,title,labels` — ⚠ etikete göre
  SÜZME (yetkisiz hesabın etiketi düşebilir). Bulunan her bildirim [`../MAINTENANCE.md`](../MAINTENANCE.md)
  §6c DEĞERLENDİRME PROTOKOLÜ'nden geçer: doğru varsayılmaz → güncel `main`'de yeniden ölçülür →
  etki analizi → kanıt + öneriyle kullanıcıya sunulur → **açık onay olmadan çekirdeğe hiçbir
  değişiklik yapılmaz, Issue'ya yorum yazılmaz** (onaydan önce yalnız `durum:*` etiketi).
  `durum:onay-bekliyor`/`durum:onaylandi` olan yeniden değerlendirilmez; etiketsiz olan yenidir.
- **Onay bekleme:** `python core/scripts/izin_bekleme_taramasi.py --gun 1` — zaman aşımı görülürse
  komut biçimi düzeltilir, izin listesi genişletilmez.
- **Worktree denetimi:** `python core/scripts/team_setup.py --wt-denetim` — hiçbir şey silmez,
  `exit 1` = müdahale. Ölçüm ayrıntısı ve entegrasyon dalı istisnası: CLAUDE.core §1.1 WORKTREE madde 3.
  Açık worktree'lerde main'e gitmemiş iş ya da hasat edilmemiş hafıza kalmadığı ölçülmeden gün kapanmaz.

## 7. Adım 6 — Git: iş dalı main'e GİRER

main'e doğrudan commit olmadığı için *"push origin main"*in anlamı: **iş dalı PR ile main'e girer.**

1. Commit (dosyalar adıyla; `git diff --cached --name-only` ile index'e bak) → push → PR (`--repo` açık).
2. CI yeşil mi (`statusCheckRollup`) → squash-merge. `--admin` yalnız "onaylayan yok" şartı için, CI'yi atlatmak için değil.
3. Uzak dalı silmeden ÖNCE dal ucu = merge edilen PR'ın `headRefOid`'i ölçülür (yoksa merge
   sonrası push'lanan commit kaybolur) → dal uzakta ve yerelde silinir → yerel `main` origin'e eşitlenir.
4. Ölçüm (`main`'e geçip eşitledikten SONRA): `git log origin/main..main` boş + `git ls-remote --heads origin`
   yalnız `main` ya da bilinçli açık dallar.

Dalı yalnız push'lamak bu adımı KARŞILAMAZ *(vaka 2026-11-08: 21 commit'lik dal push'landı, PR hiç
açılmadı, ertesi sabah `/core-guncelle` "dal main değil" diye durdu)*.

**Kapıdan geçmemiş iş:** BUG GATE BLOCKER'ı açık ya da kapısı koşmamış iş dal hâlinde push'lanır,
durumu RESUME'ye yazılır ve kullanıcıya söylenir; kullanıcı açıkça "dal açık kalsın" derse karar
RESUME'ye yazılır. RESUME'de açık yazılmış dalın `--wt-denetim` ⓑ FAIL'i beklenir — ⓒ FAIL'i ya da
hasat adayı beklenmez, onlar yine giderilir.

Onaylı bir davranış-yüzeyi değişikliği merge olduysa `behavior_manifest.py generate` **o an** koşulur (KAPANIŞ DİSİPLİNİ madde 4).

## 8. Adım 7 — Geçici dosyalar

**Düzen:** oturum işinin geçici dosyaları `.tmp/is/<YYYY-MM-DD>-<konu>/` altına yazılır; `.tmp/`
kökü araçların durum dosyalarına aittir (recall indeksi, yükleme logu vb.) — oraya gevşek dosya
bırakılmaz. Geçici çıktı silinmez, **üzerine yazılır**.

**Silme alanı (araçta sabit; her koşumun çıktısının başında basılır):**

| | Yol |
|---|---|
| ✅ Silinebilir | `<proje>/.tmp/` klasörünün **doğrudan** alt girdileri · `<proje>/.tmp/is/` klasörünün **doğrudan** alt klasörleri |
| ⛔ Asla | `.tmp` ve `.tmp/is` klasörlerinin kendisi · `.tmp` dışındaki her yol (proje dosyaları, `core/`, worktree'ler, işletim sistemi geçici klasörü, harness scratchpad) · araç durum dosyaları (recall indeksi, yükleme/ayar logları, fetch önbelleği, denetim çıktıları…) · açık RESUME / deferred / otonom defterinde `.tmp/<ad>` diye anılan girdi · dışarıdan bir bağın (junction/symlink) işaret ettiği girdi |

Araç şu durumlarda **hiçbir şey yapmadan** durur: proje kökü kanıtlanamıyor (`.git` / `project.yaml` yok) ·
`.tmp` kendisi bir bağ · `.tmp` proje kökü dışına çözülüyor · proje kökü sürücü kökü ya da ev dizini ·
plan dosyasında izinli alan dışında bir yol var (elle düzenlenmiş plan → silmenin tamamı reddedilir) ·
plandaki bir ad `.tmp`'deki gerçek adla birebir eşleşmiyor ama Windows'ta bir girdiye çözülüyor (sonda nokta
ya da boşluk, 8.3 kısa ad, harf farkı — takma ad; silmenin tamamı reddedilir). Windows'ta adı gerçekten nokta ya da
boşlukla biten girdi (Windows yolu başka bir girdiye çözülür) silinmez, tek tek atlanır; POSIX'te normal aday gibi silinir.

**Bağlar (junction / symlink) — kırık bağ dahil:** hiçbir bağın içine girilmez; bağ yalnız **bağ olarak**
kaldırılır, hedefi silinmez (çıktıda `BAĞ kaldırıldı, hedef korunarak: <hedef>`). Hedefi olmayan
(kırık) bağ "yok" sanılıp atlanmaz ve özyinelemeli silmeye düşmez; kapsam kontrolü bağın hedefine göre
değil kendi yoluna göre yapılır. Ters yön: proje içinden ya da worktree'lerden `.tmp` içine işaret eden
bir bağ varsa hedef girdi silinmez (silinse o bağ kırılırdı). İzlenen belgelerde (`.md`) adı geçen girdi
silinebilir ama **kırılacak referanslar** (`dosya:satır`) listede gösterilir.

1. Listele (hiçbir şey silmez; plan dosyası yazar):
   ```bash
   python core/scripts/gecici_temizlik.py
   ```
   Aday: `.tmp/is/` altındaki ve eski düzenden kalan `.tmp/` girdileri, en yeni dosyası N günden
   (vars. 7) eski olanlar. Korunanlar: araç durum dosyaları · açık bir RESUME / deferred / otonom
   defterinde `.tmp/<ad>` diye anılanlar. Junction/symlink'in içine girilmez.
2. Listeyi kullanıcıya göster: silme alanı satırı · aday sayısı · toplam boyut · ilk satırlar · korunanlar ve nedeni · kırılacak referanslar.
3. Kullanıcı ekrandaysa sil — **tek onay penceresi açar, bilinçli olarak:**
   ```bash
   python core/scripts/gecici_temizlik.py --sil
   ```
   `--sil` her zaman **ilk argümandır** ve bu biçimde yazılır: proje izin ayarında
   `Bash(python core/scripts/gecici_temizlik.py --sil:*)` kuralı `permissions.ask`'tadır; kuralı
   olmayan projede araç silmeyi reddeder. Silme yalnız son listelemenin planını uygular. Aynı kural
   `python3` · `py` · `py -3` biçimleri için de vardır; komut **Bash aracıyla** ve yukarıdaki biçimde koşulur —
   betik yolu mutlak ya da ters eğik çizgili yazılırsa araç reddeder (kural önekine uymaz). PowerShell aracı
   üzerinden onay penceresinin açıldığı ÖLÇÜLMEDİ; o yoldan koşulmaz.
   ⛔ `rm -rf` / `Remove-Item -Recurse` ile elle temizlik yapılmaz; araç reddettiyse sebebi kullanıcıya
   söylenir, silme komutu kullanıcıya **komut olarak verilmez**.
4. Kullanıcı ekranda değilse (otonom tur) yalnız listelenir, silme sabaha kalır.

`.tmp/` dışı (işletim sistemi geçici klasörü, harness scratchpad) bu adımın kapsamı dışındadır.

## 9. Adım 8 — Kapanış tablosu

Gün sonu çıktısının son bölümü budur; kullanıcı "eksiksiz yapıldı mı" sorusunun cevabını burada görür.

| # | Adım | Durum | Kanıt |
|---|---|---|---|
| 0 | Çalışan ajan / bekçi | ✓ / gerekmedi | … |
| 1 | Envanter | ✓ | `oturum_durumu.py --kapanis` (ÖLÇÜLEMEDİ: …) |
| 2 | Günlük | ✓ | `<paket>/SESSION_NOTES.md` — `## <başlık>` |
| 3 | İş listeleri | ✓ | değişiklik tablosu: N kapandı · M yeni · K güncellendi |
| 4 | Hafıza | ✓ | push `<sha>` · tohum kararları N satır |
| 5 | Gözlemler | ✓ | recall OK · Issue N · izin bekleme N · wt-denetim rc |
| 6 | Git | ✓ | PR #N merge · `origin/main..main` boş · uzakta yalnız main |
| 7 | Geçici dosyalar | ✓ | N aday / X MB — silindi / listelendi |

Altına: **açık kalanlar** (dal, kapı bekleyen iş, kullanıcı kararı) ve **yarın ilk iş** (tek satır).
`✗` olan her satırın nedeni yazılır; `✗` varken "gün kapandı" denmez.

## 10. İlgili

- [`howto-oturum-baslangici.md`](howto-oturum-baslangici.md) — ertesi açılış bu gün sonunun tamamlandığını ölçer
- [`howto-otonom-mod.md`](howto-otonom-mod.md) — kullanıcı yokken gün sonu (merge ve silme hariç)
- [`../KOMUTLAR.md`](../KOMUTLAR.md) — komut kataloğu
- CLAUDE.core §1.1 — WORKTREE YAŞAM DÖNGÜSÜ · KAPANIŞ DİSİPLİNİ · MERGE · ONAY PENCERESİ
