---
name: durum-satiri-turunda-tum-statu-ifadelerini-tara
description: "Belge durum turunda yalnız kapaktaki Durum satırı değil gövdedeki Statü blokları, sürüm satırları ve bölüm başlıkları da taranır"
metadata:
  type: feedback
  seed: evet
---

Yayın / test OK sonrası belge durum turu yapılırken yalnız kapaktaki `| Durum |` satırı değiştirilmez: gövdedeki `> **Statü: …**` blokları, sürüm geçmişi satırları ve bölüm başlıklarındaki "yayınlanmadı / testi bekliyor" ifadeleri de **metinle** aranır (`grep -i "yayınlanmadı\|testi bekl"`, tüm FS/TS/KD).

**Why:** 29.11.2026 yayın durum turu kapak satırlarını güncelledi ama bir FS'in ve iki TS'in gövdedeki statü bloklarını, iki TS'in de kapak satırının sondaki parçasını kaçırdı; test listesi hazırlanırken tesadüfen görüldü. Aynı belge iki yerde zıt durum söylüyordu.

**How to apply:** Durum turunun son adımı: eski ifadeyi tüm belgelerde grep et, her eşleşmeyi tek tek değerlendir (tarihsel kayıt olan eski satırlar — ör. başka bir turun karar satırı — bırakılır), değiştirme script'inde her desen tam 1 eşleşme şartıyla uygulanır.

Son-doğrulama: 2026-11-29
Applies-to: FS/TS/KD belge durum güncellemeleri
