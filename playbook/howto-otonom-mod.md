---
applies_to: [all]
---

# HOWTO — Otonom mod: kullanıcı ekranda değilken çalışma (`/otonom`)

> **Ne zaman:** kullanıcı *"ben kalkıyorum devam et"*, *"ben yokken şunları bitir"*, *"gece çalış"*
> dediğinde ya da `/otonom <hedef>` yazdığında. Komut adı yazılmasa da bu prosedür yürür.
> `/otonom bitir` modu açıkça kapatır (§5).
> **Kim:** lider; ajanlar lider brifinin OTONOMİ maddesiyle çalışır.
>
> **Neden bir prosedür:** kullanıcı yokken çalışma her seferinde farklı ifadeyle istendi ve farklı
> yürüdü. Ölçüm (bir projede 5 vaka): takılma bekçisi 4/5 · ajan brifinde "kullanıcı ekranda değil"
> maddesi bir vakada 0/3, birinde 1/14, birinde 8/11 brifte · telefon bildirimi 1/4 · dönüşte iki
> vakada kullanıcının ilk isteği durum raporuydu. Bir gece turunda verilen 9 çalışma kararı yalnız o
> günün defterinde kaldı. Ayrıca auto modda `permissions.ask` kuralları yine onay penceresi açar
> (ölçülen 15 onay beklemesinin 14'ü bundan) — auto mod tek başına çözüm değildir.

## 0. Modun yaşam döngüsü

```
AÇIK  ──(hedef bitti · bütçe doldu · her şey kilitlendi)──►  BİTTİ-RAPOR-BEKLİYOR
  │                                                                │
  └──────(kullanıcının ilk mesajı · /otonom bitir)──────────────────┴──►  KAPANDI
```

- Mod **kullanıcının ekranda olmamasıdır**; kullanıcı yazdığı anda koşul ortadan kalkar ⇒ **kullanıcının
  ilk mesajı modu kapatır** (§5). Ayrıca "kapat" demesi gerekmez.
- Mod kapanmadan kalırsa (oturum kapandı, bağlam sıkıştı) defter açık kalır; ertesi `/basla` bunu
  ilk madde olarak raporlar ve turu kapatır ([`howto-oturum-baslangici.md`](howto-oturum-baslangici.md) §3).
- Kapanmayan mod zararlıdır: soru sormama, merge etmeme, onay penceresi açmama kuralları kullanıcı
  dönünce de sürerse işi yavaşlatır, bekleyen kararlar kullanıcıya hiç sorulmaz.

## 1. Açılış — kullanıcı kalkmadan (kısa etkileşim, atlanmaz)

**1a. Sözleşme** — lider taslağı doldurur, kullanıcı onaylar ya da düzeltir:

```
Hedef:        <ne bitmiş olacak>
Bitti ölçütü: <ölçülebilir: hangi komut/çıktı/PR>
Kapsam:       <iş listesi, sırasıyla — değere göre sıralı>
Kapsam dışı:  <dokunulmayacaklar>
Bütçe:        <süre> · kalem başına <süre/deneme> · <tahmini dönüş saati>
DUR koşulları:<ne olursa her şeyi bırakıp bildirir>
Bitişte:      <yalnız rapor | /gunsonu (merge ve silme hariç)>
İzin farkları:<varsayılanlardan sapma; yoksa "varsayılan">
```

**1b. Varsayılan izinler** (sözleşmede kalem kalem değiştirilebilir; değiştirilmeyen aynen geçerli):

| Varsayılan | Neden |
|---|---|
| PR açılır, **merge edilmez** — merge kararı dönüşte kullanıcının | merge geri alınamaz |
| İzin ayarlarına dokunulmaz | izin denetimi kullanıcının |
| Çok riskli / geri alınamaz işe başlanmaz; açık kalem yazılır | kimse düzeltemez |
| Kesin yasaklar (ADR 0005) aynen | — |
| Dışarıya mail, yayın, Issue yorumu yok | geri alınamaz |
| SAP yazımı yalnız onaylı planın içindekiler | kapsam kayması |
| Geçici dosya silinmez, yalnız listelenir | silme tek onaylı adımdır ([`howto-gun-sonu.md`](howto-gun-sonu.md) §8) |
| Değer sırası: önce en değerli kalem; vazgeçilmez değilse ek iş açılmaz | bütçe |
| Tur içinde doğan yeni kalem kapsama alınmaz, defterde listelenir; yalnız mutlaka yapılması gereken bildirilir | kuyruk yakınsar |

**1c. Tüm sorular şimdi.** Plandaki her belirsizlik, tek bir soru turunda toplanıp sorulur. Tur
başladıktan sonra kullanıcıya soru sorulmaz; doğan soru defterde "BEKLİYOR: kullanıcı" olur.

**1d. Onay penceresi ön taraması.** Planda onay penceresi açabilecek her adım (`permissions.ask`
kurallarına uyan komut — `rm -r*`, `kill`/`pkill`, `git push --force`, `git reset --hard`… — ya da
yerleşik silme denetimine takılan komut) plandan çıkarılır ya da biçimi değiştirilir (üzerine yaz ·
sabit tam yol · tek dizin). Kullanıcı onayı gerçekten gereken adım sözleşmede "dönüşte" diye işaretlenir.

**1e. Durum defteri** — proje reposunda `governance/OTONOM-<YYYY-MM-DD>.md` (aynı gün ikinci tur: `-2`):

```
# OTONOM TUR <tarih> <başlangıç saati>
durum: AÇIK
<1a sözleşmesi>

## Kalemler
| # | Kalem | Durum | Kanıt / PR | Not |

## Bekleyenler (kullanıcı kararı)
## Park edilenler (engel + denenenler)
## Tur içinde doğan kalemler
## Zaman çizelgesi
```

Defter bağlam sıkışırsa devam noktasıdır ve dönüş raporunun kaynağıdır; her kalem bitince güncellenir.

## 2. Çalışma — kullanıcı yokken

- **Ajan spawn edildiyse takılma bekçisi zorunlu** (`agent_stall_watch.py`, `Monitor`) ve **her** brife
  OTONOMİ maddesi girer: *"kullanıcı ekranda değil; soru sorma · onay penceresi açan komut yazma ·
  reddedilen çağrıyı bir kez başka biçimde dene, olmazsa 'BEKLİYOR: kullanıcı' yaz ve sonraki kaleme geç"*.
  Onay bekleyen ajana müdahale: CLAUDE.core §1.1 ONAY BEKLEYEN AJANA MÜDAHALE.
- **Aynı engelde bütçe:** kalem başına sözleşmedeki süre; aynı engelde **2 denemeden** sonra kalem
  park edilir (engel + denenenler deftere), sıradakine geçilir. Aralıklı hata avına bütçe konur;
  "koşuyor ama karara yaklaşmıyor" lider tarafından izlenir.
- **Kapılar atlanmaz:** BUG GATE, validator, pre-flight aynen. Kapıdan geçmemiş iş dal olarak kalır.
- **Telefon bildirimi (`PushNotification`) yalnız üç durumda:** iş bitti · her şey kilitlendi ·
  geri alınamaz bir karar gerekiyor. Ara durum bildirilmez.
- Lider bloke olmaz: uzun iş arka planda, lider defteri günceller.

## 3. Erken bitiş — BİTTİ-RAPOR-BEKLİYOR

Hedef bittiğinde, bütçe dolduğunda ya da kalan her kalem kilitlendiğinde:

1. Yeni iş **başlatılmaz** (sözleşme dışı "ek iyileştirme" yok).
2. Sözleşme bitişte gün sonu istediyse [`howto-gun-sonu.md`](howto-gun-sonu.md) yürür — **merge ve silme hariç**.
3. Defter `durum: BİTTİ-RAPOR-BEKLİYOR`, dönüş raporu deftere yazılır.
4. `PushNotification`: tek satır özet.
5. Bekçi kapatılır, ajan kalmadığı doğrulanır, oturum boşta bekler.

## 4. Dönüş raporu (kullanıcının ilk mesajına ilk cevap)

```
## Otonom tur raporu (<başlangıç>–<bitiş>)
Hedef: <…> → <bitti / kısmen / bitmedi>

| # | Kalem | Sonuç | Kanıt |
Açık PR'lar (merge kararınız): #N <başlık> — CI <durum>
Kararınızı bekleyenler: <liste — artık soru olarak>
Park edilenler: <kalem — engel — denenen>
Tur içinde doğan: <liste>
Gün sonu: <koştu (merge/silme hariç) | koşmadı>
```

Kullanıcının mesajı başka bir şey istese bile önce bu rapor (kısa) verilir, sonra istenen yapılır.

## 5. Kapanış — normal çalışma düzenine dönüş

**Tetikler:** ① kullanıcının ekrandan ilk mesajı ② `/otonom bitir` ③ `/basla`'nın kapanmamış defter bulması.

1. Dönüş raporu (§4) — `BİTTİ-RAPOR-BEKLİYOR`'da defterdekini ver, `AÇIK`'ta önce çalışan işi durdur
   (ajandan checkpoint), sonra raporu kur.
2. Çalışan ajanlara `SendMessage`: *"kullanıcı döndü; OTONOMİ maddesi kalktı — soru gerekiyorsa lidere sor"*.
3. Takılma bekçisi kapatılır (normal çalışmada ajan varsa yeniden başlatılır).
4. "BEKLİYOR: kullanıcı" kalemleri ve açık PR'lar kullanıcıya **soru olarak** sunulur.
5. Defter `durum: KAPANDI` + kapanış saati → `governance/archive/`'a taşınır (KAPANIŞ DİSİPLİNİ madde 3);
   açık kalan kalemler kanonik yerlerine (deferred / RESUME) aktarılır, defterde açık iş kalmaz.
6. Bundan sonra normal kurallar: soru sorulabilir, merge kullanıcı onayıyla, onaylı silme serbest.

Kullanıcı "devam et, yine çıkıyorum" derse: kapanış yapılır, **yeni sözleşmeyle** yeni tur açılır
(eski sözleşme kendiliğinden uzamaz).

## 6. Pilot — `/goal`

Claude Code'un resmî `/goal` özelliği her tur sonunda bir koşulu değerlendirip koşul sağlanana kadar
çalışmayı sürdürür; sözleşmenin "bitti ölçütü"nü mekanik yapabilir. **Bu ortamda canlı
DOĞRULANMADI** — kullanılmadan önce küçük bir turda ölçülür; ölçülene kadar §2'deki bütçe kuralları geçerlidir.
Alınmayanlar (gerekçe): oturum kapanış kancaları asistanı çalıştıramaz · bulut zamanlanmış görevlerin
yerel dosya/SAP erişimi yok · `claude --bg` worktree kuralıyla çakışır · ralph tipi sonsuz döngü
(yalnız tur sınırı + devre kesici fikri alındı: §2 bütçe).

## 7. İlgili

- [`howto-gun-sonu.md`](howto-gun-sonu.md) · [`howto-oturum-baslangici.md`](howto-oturum-baslangici.md) · [`../KOMUTLAR.md`](../KOMUTLAR.md)
- [`../governance/agent-teams-operating-model.md`](../governance/agent-teams-operating-model.md) §4B (bekçi) · §4D (onay bekleyen ajan)
- CLAUDE.core §1.1 — ONAY PENCERESİ AÇAN KOMUT YAZMA · ONAY BEKLEYEN AJANA MÜDAHALE · MERGE
