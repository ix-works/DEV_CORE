---
name: _indeks-terfi-2026-12-21
description: 2026-12-21 tohum terfisi (25 ders, Issue #486) — konu başlıklarıyla gruplu tam indeks
metadata:
  node_type: memory
  type: reference
---

# 2026-12-21 tohum terfisi — tohum indeksi

> Önceki terfi hub'larına EKLENMEDİ: kurulu bir makinede o hub yerelde düzenlenmişse tohumlama onu
> ezmez ⇒ eklenen satır o makineye ulaşmaz (`tohum_yayilim_m4` M5 bunu ölçtü). Yeni hub dosyası her
> makineye kopyalanır ve `MEMORY.md`'deki tek satırını `seed_memory` indekse ekler.

**25 ders.** Kanıt 6 · CI 4 · Ajan 4 · Test 3 · Git 3 · Süreç 2 · SAP/UI 2 · Windows 1

## Kanıt · ölçüm

- [Canlı ölçümde kanıt model beyanı değil motor izi](feedback_canli-olcumde-model-beyani-kanit-degil.md) — model araç çağırmadan sonuç uydurabilir; kanıt log satırı / yan etki + negatif kontrol
- [Ölçüm aracı kendini kanıtlamasın](feedback_olcum-araci-kendini-kanitlamasin.md) — dilim aranan iddiayı içerirse araç körleşir; bilinen doğru-pozitif + doğru-negatifle kalibre et
- [Ölçülen ama bütçesiz sayı sessizce büyür](feedback_olculen-ama-butcesiz-sayi-sessizce-buyur.md) — maliyet sayısını tabanla kaydet; kat eşiği bulgudur, ölçülemeyen kota "ÖLÇÜLEMEDİ"
- [Lab yalıtım değişkeni ölçülen yolu maskeler](feedback_lab-yalitim-degiskeni-olculen-yolu-maskeler.md) — varsayılan yolu değişken TANIMSIZ kontrol koluyla ayrıca ölç
- [Taşınan davranış notu hedefin koduyla doğrulanır](feedback_sablon-cekirdek-notu-hedef-koduyla-dogrulanir.md) — iki repo aynı aracı farklı guardrail'le taşıyabilir
- [Testleri de taşıyan güncellemede önce/sonra turu geçersiz](feedback_once-sonra-turu-testler-degisirken-gecersiz.md) — iki uçta iki şey değişir; taban CI hükmünden, ölçülemedi ≠ yeşil

## Test · mutasyon

- [Mutasyon geri alma repo dışı kopyadan](feedback_mutasyon-geri-alma-git-checkout-yasak.md) — commit'siz işte `git checkout --` işi siler; asıl çare erken commit
- [Mutasyonda kanıt rc değil kırılan testin adı](feedback_mutasyon-rc-degil-kirilan-testin-adi.md) — unittest özeti STDERR'e gider; rc=2/124 asla geçti sayılmaz
- [İzole TMP git reposu dışında olmalı](feedback_izole-tmp-git-reposu-disinda.md) — repo içindeki TMP "git reposu değil" testlerini yanlış FAIL ettirir

## Ajan · talimat

- [Talimat koşulu doğrulanabilir olgu olsun](feedback_talimat-kosulu-dogrulanabilir-olgu-olsun.md) — yorum koşulu atlanır; kuralı cevabı üreten adıma ve sapılan satıra koy
- [Kaynak metni model yeniden yazmasın](feedback_kaynak-metni-model-yeniden-yazmasin.md) — mekanik çıkar + kaynakla sayı karşılaştır
- [Ajan bekçisi her zaman — ölçülmüş tuzaklar](feedback_ajan-bekcisi-her-zaman.md) — ad karışıklığı · TaskStop yetim süreç · CPU artışıyla meşgul/takılı · UTC damga
- [Arka plan işini bekleyen ajan bekçiye görünmez](feedback_arka-plan-isi-bekleyen-ajan-bekciye-gorunmez.md) — süreç tablosu + transkript mtime; `tasklist | grep -c` sahibini göstermez

## Süreç · düzeltme döngüsü

- [Aynı sınıf 2. kapıda delinirse modeli değiştir](feedback_duzeltme-inceleme-dongusunde-model-degistir.md) — "doğrula ve ilet" yerine "ayrıştır ve yeniden kur"; süre bütçesini baştan söyle
- [Koruma koşulu sınıfın tanımıyla yazılır](feedback_koruma-kosulu-vekil-sinyalle-degil-sinifin-tanimiyla-yazilir.md) — vekil sinyal her turda bir kol kaçırır

## Git

- [Lane yeşili birleşim yeşili değil](feedback_lane-yesili-birlesim-yesili-degil.md) — entegrasyon dalı ERKEN kurulur; aşırı-belirtilmiş assertion + çoğaltılmış liste
- [Arka plan testi varken dal değiştirme](feedback_arka-plan-testi-varken-dal-degistirme.md) — `switch` ara durum yazar, koşan test geçersiz olur
- [Makine taşımasında yol kayması](feedback_makine-tasinmasi-yol-kaymasi.md) — worktree işaretçisi · junction · proje-hafıza klasörü sessiz kırılır

## CI · GitHub

- [0 adımlı CI failure = hesap duvarı](feedback_ci-0-adim-failure-billing-duvari.md) — tanı check-run annotation'ında; `rerun` deneme
- [Legacy `/status` hayalet pending](feedback_github-legacy-status-hayalet-pending.md) — CI yetkisi `/check-runs`
- [gh jq boş conclusion "bitti" sanılır](feedback_gh-jq-bos-conclusion-bitti-sanilir.md) — `//` boş metni düşürmez; `.status=="COMPLETED"` ile kur
- [Ruleset `pull_request` bypass'ı CI'yi de atlar](feedback_ruleset-bypass-pull-request-ci-yi-de-otomatik-atlar.md) — `--admin` yazmadan; CI kontrolü disiplindir (CLAUDE.core §1.1 MERGE)

## SAP · UI

- [Fiori/RAP ≠ Fiori Elements](feedback_fiori-rap-demek-fiori-elements-demek-degil.md) — UI türünü varsayma; hafıza + `project.yaml` + standart ara, yazılı değilse sor
- [Bağımsız Z DDIC adını AI önerir — sistemden kontrol + onay](feedback_z-ddic-ad-oner-canli-kontrol-onay.md) — her ad canlıda aranır; append alanı ve onun Z DTEL/domain'i hariç (ADR 0005 A12-EK)

## Windows

- [Ad karşılaştırması takma adla delinir](feedback_windows-ad-karsilastirmasi-takma-ad-delinir.md) — sondaki nokta / 8.3 / harf farkı; gerçek girdi adıyla birebir eşleştir

<!-- makine-okunur erişilebilirlik çapası (C-MEM-01): indeks bütünlüğü kapısı
     cift-koseli-parantez linki arar, markdown link saymaz. Liste yukarıdakiyle AYNI olmalı. -->
[[feedback_canli-olcumde-model-beyani-kanit-degil]] [[feedback_olcum-araci-kendini-kanitlamasin]] [[feedback_olculen-ama-butcesiz-sayi-sessizce-buyur]] [[feedback_lab-yalitim-degiskeni-olculen-yolu-maskeler]] [[feedback_sablon-cekirdek-notu-hedef-koduyla-dogrulanir]] [[feedback_once-sonra-turu-testler-degisirken-gecersiz]]
[[feedback_mutasyon-geri-alma-git-checkout-yasak]] [[feedback_mutasyon-rc-degil-kirilan-testin-adi]] [[feedback_izole-tmp-git-reposu-disinda]]
[[feedback_talimat-kosulu-dogrulanabilir-olgu-olsun]] [[feedback_kaynak-metni-model-yeniden-yazmasin]] [[feedback_ajan-bekcisi-her-zaman]] [[feedback_arka-plan-isi-bekleyen-ajan-bekciye-gorunmez]]
[[feedback_duzeltme-inceleme-dongusunde-model-degistir]] [[feedback_koruma-kosulu-vekil-sinyalle-degil-sinifin-tanimiyla-yazilir]]
[[feedback_lane-yesili-birlesim-yesili-degil]] [[feedback_arka-plan-testi-varken-dal-degistirme]] [[feedback_makine-tasinmasi-yol-kaymasi]]
[[feedback_ci-0-adim-failure-billing-duvari]] [[feedback_github-legacy-status-hayalet-pending]] [[feedback_gh-jq-bos-conclusion-bitti-sanilir]] [[feedback_ruleset-bypass-pull-request-ci-yi-de-otomatik-atlar]]
[[feedback_fiori-rap-demek-fiori-elements-demek-degil]] [[feedback_z-ddic-ad-oner-canli-kontrol-onay]]
[[feedback_windows-ad-karsilastirmasi-takma-ad-delinir]]
