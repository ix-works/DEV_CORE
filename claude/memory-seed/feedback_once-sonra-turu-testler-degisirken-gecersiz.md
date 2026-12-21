---
name: feedback_once-sonra-turu-testler-degisirken-gecersiz
description: "Güncelleme öncesi/sonrası test turu, güncelleme `tests/**`'ı da taşıyorsa regresyon sinyali ÜRETMEZ — `once` eski, `sonra` yeni test kodunu koşar; taban CI hükmünden alınır"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

**"Önce ölç / uygula / sonra ölç" turu, güncellemenin kendisi TEST KODUNU değiştiriyorsa
kurulmuş bir karşılaştırma DEĞİLDİR.** `once` **eski** test kodunu eski ürüne karşı, `sonra`
**yeni** test kodunu yeni ürüne karşı koşar. İki uçta değişen iki şey vardır ⇒ ortaya çıkan
farkın "ürün bozuldu" mu yoksa "test değişti" mi olduğu **ayırt edilemez**. Fark yokken bile
güvence sahtedir: yeni test eski hatayı hiç aramıyor olabilir.

**Why:** ölçüldü (türetilmiş bir deponun güncelleme komutu, 2026-09-20): 40 dosyalık planın 12'si `tests/test_*.py`
idi; iki tur toplam ~80 dk sürüyordu ve tur başına 18 test komutunun 6'sı zaten daha geniş bir
komutun öz alt kümesiydi. Yani pahalı turun hem **fiyatı** hem **geçerliliği** yanlıştı. Asıl
soru "hızlandıralım mı" değil, *"bu ölçüm neyi kanıtlıyor"*du — cevap: yerel değişiklik yoksa
hiçbir şeyi, çünkü uygulama sonrası ağaç **yayınlanan ağacın aynısıdır** ve onu CI zaten ölçtü.

**How to apply:** Yerel değişiklik (yargı vakası) YOKSA `once` turunu koşma, tabanı **yayının CI
hükmünden** al (yayınla birlikte kaydedilen "tüm işler yeşil" kaydı); yargı vakası varsa ağaç
yayınlanandan farklıdır ⇒ ölçüm ZORUNLU. Her belirsizlikte (kayıt yok · etiket tutmuyor · tek
takım kırmızı · CI hâlâ koşuyor) normal ölçüme dön — *ölçülemedi ≠ yeşil*.
⛔ İki tuzak: ① CI tabanında `once["testler"]` **boştur**; kimliğe göre eşleyen "yeni kırmızı"
mantığı bu dalda hiçbir şey bulamaz ve **sessiz sahte-yeşil** verir → o dalda `sonra`'daki HER
kırmızı yeni sayılmalı. ② CI tabanı **yerel ortamı ölçmez** (uzun yol, antivirüs, eksik araç) —
onu yalnız `sonra` turu yakalar; bunu KAPSAM BEYANI'na yaz.
Ayrıca: aynı `cwd`'de hem tam test komutu hem aynı komutun süzgeçli hâli (`-k <desen>`) seçiliyse
süzgeçli olan **kapsanmıştır** (süzgeç yalnız seçer) — koşturmak saf tekrardır.
İlgili: [[feedback_olcum-araci-kendini-kanitlamasin]] · [[feedback_canli-olcumde-model-beyani-kanit-degil]]

Son-doğrulama: 2026-12-21 · Applies-to: sürüm/güncelleme akışları (ölçülen: türetilmiş bir deponun güncelleme komutu); genel olarak testleri de taşıyan her "öncesi/sonrası" karşılaştırması
