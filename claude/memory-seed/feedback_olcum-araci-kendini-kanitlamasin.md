---
name: feedback_olcum-araci-kendini-kanitlamasin
description: Bir ölçüm aracı girdiyi kendi iddiasını içerecek şekilde dilimlerse her vaka kendini kanıtlar ve araç sessizce körleşir; her tarayıcı BİLİNEN doğru-pozitif + BİLİNEN doğru-negatif ile kalibre edilir
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

Bir ölçüm/tarama aracı yazarken **girdiyi, aranan iddiayı da içerecek şekilde dilimleme.**
Aksi hâlde her vaka **kendi vaadini kendi adıyla kanıtlar**, araç sessizce körleşir ve
"0 bulgu" verir. Bu körlük ölçülemez: çıktı sağlıklı görünür.

⇒ Her tarayıcı yayına girmeden **iki kontrol** ile kalibre edilir:
① **bilinen DOĞRU POZİTİF** (elle doğrulanmış gerçek bir kusur) hâlâ yakalanıyor mu
② **bilinen DOĞRU NEGATİF** (elle doğrulanmış sağlam bir vaka) düşüyor mu
Tek kontrol yetmez — biri diğerinin kaçırdığını yakalar.

**Why:** 2026-09-18, türetilmiş bir depo. "Vakum assertion" (yeşil ama hiçbir şey kanıtlamayan test)
taramak için `vakum_tara.py` yazıldı. AD↔GÖVDE boyutu şunu soruyordu: *testin adındaki
kod-benzeri simge (`V6`, `V4c`, `s3`) gövdesinde geçiyor mu?* Gövde dilimi
`satirlar[d.lineno-1 : end]` ile alınıyordu — yani **`def test_V6_...` imza satırı gövdenin
içindeydi.** Her test adını gövdesinde bulduğu için boyut baştan ölüydü.

Hata iki farklı yanlışın birbirini maskelemesiyle gizlenmişti: sözcük sınırı sınıfına `_`
dahil edildiği için `v6_` eşleşmiyordu ve boyut **tesadüfen** doğru sonuç veriyordu. `_`
sınırdan çıkarılınca (başka bir yanlış pozitifi düzeltmek için: `s3` simgesi `s3_cekirdek`
bileşik adının içinde geçtiği hâlde "yok" sayılıyordu) asıl hata açığa çıktı ve
**AD-GÖVDE boyutu 18 bulgudan 0'a düştü.**

Bunu yakalayan şey kontrol grubuydu: elde **elle doğrulanmış gerçek bir bulgu** vardı
(`test_V6_silinir_ama_V6d_silinmez` — adı "V6 silinir" diyor, gövdesi yalnız `V6d`
ölçüyor, V6'nın silindiğine dair tek assert yok). Düzeltmeden sonra o bulgu kaybolunca
düzeltmenin fazla geniş olduğu **anında** görüldü. Kontrol grubu olmasa "s3 yanlış
pozitifini çözdüm" denip 18 gerçek aday çöpe gidecekti ve kimse fark etmeyecekti.

Doğru çözüm iki parçalıydı: (a) imza satırını gövdeden ÇIKAR (b) sınırı `[a-z0-9]` yap —
böylece `s3` bileşik ad içinde ölçülmüş sayılır ama `V6` ≠ `V6d` ayrımı korunur.

**How to apply:**
- Tarayıcı/denetçi yazarken sor: **"aranan şey, arandığı yerin içinde mi?"** Ad↔gövde,
  iddia↔kanıt, beyan↔ölçüm çiftlerinde dilim sınırını açıkça kur ve yoruma yaz.
- **Kalibrasyon kontrollerini komutlaştır** ve her değişiklikten sonra ikisini birden koş.
  Tek bir iyileştirme diğer boyutu sessizce öldürebilir (burada tam olarak bu oldu).
- Bir tarayıcının bulgu sayısı **düştüğünde sevinme, ÖLÇ**: düşüş ya düzeltmedir ya körlük.
  İkisi çıktıda birbirinin aynısı görünür.
- Bu, [[feedback_canli-olcumde-model-beyani-kanit-degil]] ile aynı aileden: orada modelin
  beyanı kanıt sayılmıyordu, burada **aracın kendi çıktısı** kanıt sayılmıyor. İkisinde de
  çare dışarıdan bir iz/kontrol grubudur (PATTERN #19).
- ⚠ Tarayıcı **daraltma aracıdır, kanıt değildir**: "şu 43 teste bak" der, "43'ü bozuk"
  demez. Kusur kararını yalnız **mutasyon** verir (kuralı kaldır → test yeşilse bulgu).

Son-doğrulama: 2026-09-18 · Terfi: 2026-12-21
Applies-to: statik tarayıcı / linter / denetim aracı yazan her iş; tüm projeler
