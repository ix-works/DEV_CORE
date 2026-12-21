---
name: feedback_mutasyon-rc-degil-kirilan-testin-adi
description: Mutasyon turunda "rc≠0" mutantın ÖLDÜĞÜNÜ kanıtlamaz; hangi testin kırıldığının ADI ölçülmeli — ve unittest'in FAIL/ERROR özeti stdout'a değil STDERR'e yazılır
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

Mutasyon turunda **`rc != 0` tek başına "mutant öldü" demek DEĞİLDİR.** Kanıt, kırılan
testin **ADIDIR**: beklediğin test mi kırıldı, yoksa mutasyon bambaşka bir yerde mi
patladı? İkisi çıkış kodunda **birbirinin aynısı** görünür.

⚠ **Ölçülmüş tuzak:** `unittest.TextTestRunner` çıktısını (verbosity satırları + `FAIL:`
/ `ERROR:` özeti) **STDERR**'e yazar. Koşucunun kendi `print()` ettiği `SONUÇ:` satırı ise
**STDOUT**'a gider. Yalnız `stdout`'u ayrıştıran bir mutasyon düzeneği `SONUÇ:` satırını
bulur ama **kırılan test adlarını asla bulamaz** — ve bunu sessizce yapar: her mutasyon
için boş liste döner, tablo "7/7 KIRMIZI" diye sağlıklı görünür, oysa *"doğru test mi
kırıldı"* sorusu **hiç cevaplanmamıştır**.

**Why:** 2026-09-18, türetilmiş bir depo. `vakum_tara.py` için yazdığım mutasyon düzeneği 7 mutasyonun
7'sinde de `rc=1` ölçtü ama `kirilan` listesi her seferinde boştu; düzenek her satıra
`!! BEKLENEN TEST DEGIL` bastı. Bir süre bunu "düzeneğin küçük bir kusuru" sayıp
geçtim — oysa o kusur, turun **tek anlamlı çıktısını** yok ediyordu: elimde yalnız
*"bir şey kırıldı"* vardı. Kök neden `capture_output=True` ile `stdout`/`stderr`'in ayrı
yakalanması ve yalnız `stdout`'un ayrıştırılmasıydı. İkisi birleştirilince tablo tamamlandı:
7 mutasyonun 7'si de **beklenen testi** kırdı (M-A ek olarak 3 test daha, çünkü imza satırı
gövdeye karışınca AD-GÖVDE boyutu tümden körleşiyor — bu da anlamlı bir bilgiydi ve
görülemiyordu).

**How to apply:**
- Mutasyon düzeneğinde **daima** `(stderr + stdout)` birleşik havuzu ayrıştır. Test
  koşucusunun hangi akışa ne yazdığını **dokümandan değil, bir kez koşup ÖLÇEREK** öğren.
- Her mutasyon satırında üç alan bulunsun: `beklenen test` · `gerçekte kırılanlar` ·
  `eşleşti mi`. Eşleşmeyen satır **kırmızı sayılmaz**, "ÖLÇÜLEMEDİ" sayılır.
- **Beklenenden FAZLA test kırılması da veridir**, gürültü değil: mutasyonun kapsamının
  sandığından geniş olduğunu ya da iki kuralın birbirine bağlı olduğunu söyler.
- Bu, [[feedback_olcum-araci-kendini-kanitlamasin]] ile aynı aileden — orada araç kendi
  iddiasını kendi girdisinde bulup körleşiyordu, burada araç **aradığı kanıtın bulunduğu
  akışa hiç bakmıyor**. İkisinde de çıktı sağlıklı görünür.
- Aynı disiplinin ikizi: `rc=2` (hiç test eşleşmedi) ve `rc=124` (zaman aşımı) **asla**
  "geçti" sayılmaz. Çıkış kodu bir **sinyaldir**, ölçüm değil.

Son-doğrulama: 2026-12-21
Applies-to: mutasyon turu / test-kapsamı denetimi yazan her iş; unittest tabanlı her koşucu
