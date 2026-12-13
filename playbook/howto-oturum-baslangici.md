---
applies_to: [all]
---

# HOWTO — Oturum başlangıcı: "nerede kaldık" (`/basla`)

> **Ne zaman:** yeni oturumda ekran teyidinden (CLAUDE.core §3) sonra kullanıcı *"nerede kaldık"*,
> *"en son ne yaptık"*, *"hatırla"*, *"başlayalım"* dediğinde ya da `/basla` yazdığında. Komut adı
> yazılmasa da bu prosedür yürür. `/basla <PAKET>` aktif paketi değiştirir (§6).
> **Compact sonrası DEĞİL** — orada oturum sürer, kaldığın yerden devam edilir.
> **Kim:** lider.
>
> **Neden bir prosedür:** açılış kancası ekran teyidini zorladığı için çekirdek kısım her açılışta
> yapılıyordu; geri kalanı istemin ayrıntısına bağlıydı. Ölçüm (bir projede 15 açılış): iş listesi
> okuma 5/15, açık PR kontrolü 6/15, origin farkı 7/15, worktree 4/15, çekirdek Issue 1/15 ve
> **önceki gün sonunun tamamlandığını kontrol 0/15**.

## 0. İlkeler

- Açılış **salt okur**: bu prosedür hiçbir işi başlatmaz, hiçbir dosyayı değiştirmez (tek istisna §6).
- Rapor biter → **kullanıcı seçer → iş başlar.** Önerilen adım öneridir, onay değildir.
- Veriyi betik toplar (`oturum_durumu.py --acilis`); model betiğin bakmadığını KAPSAM BEYANI'ndan okur.

## 1. Adım 1 — Ekran teyidi + doğrulayıcılar

CLAUDE.core §3 ekran teyidi (zaten ilk mesaj) ve `python core/scripts/validators/run_all_validators.py --quick`.
Validator FAIL → önce o (CLAUDE.core §6 STOP).

## 2. Adım 2 — Zemin gerçeği

```bash
python core/scripts/oturum_durumu.py --acilis
```

Üç depo (proje · çekirdek · hafıza): dal · kirli ağaç · `origin/main` farkı · açık PR · uzakta main
dışı dal. `git fetch` betikte yapılır. Araç yoksa aynı ölçümleri elle yap.

## 3. Adım 3 — Önceki gün sonu tamam mı

Betiğin A2 bölümü. Aşağıdakilerden biri varsa **raporun İLK maddesi** olur (iş başlamadan kapatılması önerilir):

- main'e girmemiş yerel commit ya da dal · açık PR'ı olmayan push'lu dal
- hafıza deposunda commit'siz ya da push'suz değişiklik
- kayıtlı ama işi belirsiz worktree (`--wt-denetim` gün sonunda koşmamış olabilir)
- **kapanmamış otonom tur:** `governance/OTONOM-*.md` defterinde `durum: AÇIK` ya da
  `BİTTİ-RAPOR-BEKLİYOR` → önce o turun dönüş raporu verilir ve defter kapatılır
  ([`howto-otonom-mod.md`](howto-otonom-mod.md) §5)
- son günlük bloğu son commit gününden eski (gün sonu koşmamış olabilir)

## 4. Adım 4 — Aktif paket ve son durum

1. Aktif paket üç kaynakta aynı mı: proje `CLAUDE.md` aktif paket satırı · `project.yaml:active_package`
   · `.claude/active_package`. Ayrışıyorsa hangisinin doğru olduğu ayar dosyasına değil **fiili işe**
   (`git log` + RESUME) bakılarak bulunur ve kullanıcıya sorulur.
2. Paketin `SESSION_NOTES.md` **son bloğu** okunur (tarihe değil konuma güven: en alttaki/en tazesi).
3. Pakete ait `governance/*-RESUME.md` çapasının **en üst bloğu** okunur.

## 5. Adım 5 — Açık işler (üç kova)

Kaynak: RESUME çapaları + `governance/deferred-triggers.md`'nin aktif pakete ait ve son 7 günde
dokunulan kalemleri (betiğin A4 aday listesi; sınıflama anahtar kelimeyle yapıldığı için **adaydır**,
model kalemi okuyup düzeltir).

| Kova | Anlamı |
|---|---|
| **Bizde** | sırası gelmiş, bizim yapacağımız iş |
| **Kullanıcı / müşteri bekliyor** | test dönüşü, onay, bilgi bekleyen |
| **Tetik bekliyor** | bir olay olmadan başlanamayan (sürüm, başka iş, tarih) |

Çekirdek: geride mi (`/core-guncelle` önerilir — [`howto-cekirdek-guncelleme.md`](howto-cekirdek-guncelleme.md))
· çekirdek sahibi makinede açık Issue (değerlendirme MAINTENANCE §6c, açılışta karar verilmez — listelenir).

## 6. `/basla <PAKET>` — aktif paket değişimi

Kullanıcı yeni bir pakete geçiyorsa **üçü birlikte** değişir: proje `CLAUDE.md` aktif paket satırı ·
`project.yaml:active_package` · `.claude/active_package`. Değişiklik dal + PR ile gider (proje
`CLAUDE.md` davranış yüzeyidir). Hook'ların birincil kaynağı `.claude/active_package`'dır; tek
yerde değiştirmek tarihte 7+ kez drift üretti. Paket yoksa `bootstrap_package.py` önerilir, kendiliğinden yaratılmaz.

## 7. Adım 6 — Rapor

```
## Nerede kaldık
<2-3 satır: son yapılan iş + durumu (kaynak: günlük son blok / RESUME)>

⚠ Önce kapatılması gereken: <§3 bulguları; yoksa bu satır yok>

| Kova | Kalem | Durum | Kaynak |
|---|---|---|---|
| Bizde | … | … | `T-…` / RESUME |
| Bekleyen | … | … | … |
| Tetik | … | … | … |

Çekirdek: <güncel | N commit geride → /core-guncelle> · açık Issue: <N | yok>
Depolar: <özet; ÖLÇÜLEMEDİ satırları>

Önerim: <tek adım + neden>. Hangisiyle başlayalım?
```

Kapanış tablosu (kısa): adım 1–5 her biri ✓ / ✗ / ÖLÇÜLEMEDİ + kanıt. Rapor bitince **dur**; kullanıcı seçmeden iş başlamaz.

## 8. İlgili

- [`howto-gun-sonu.md`](howto-gun-sonu.md) — bu açılışın ölçtüğü kapanış
- [`howto-otonom-mod.md`](howto-otonom-mod.md) — kapanmamış otonom tur
- [`../KOMUTLAR.md`](../KOMUTLAR.md) — komut kataloğu
- CLAUDE.core §3 — ekran teyidi biçimi (bu prosedür onun yerini almaz, ardından gelir)
