---
name: feedback_atil-obje-kod-birakma
description: "Revizyon/geçişte ATIL bırakma — bu değişikliğin VEYA başka değişikliklerin bıraktığı kullanılmayan kod, i18n, DDIC, Z nesne, uygulama taranır; silme listesi kullanıcı onayıyla"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

Kullanıcı kuralı (2026-11-28, aynen): *"bu revizyonları yaparken dikkat etmen gereken diğer bir konu, atıl, kullanılmayan kod, ddic, obje, uygulama v.s. bişey bırakma bu değişikliklerin sebep olduğu, veya başka değişikliklerin"*.

**Why:** ortak bir ekran kütüphanesine geçişte yerel util kopyaları, ölü i18n anahtarları (iki pilot raporun `op.*`, `status.*` anahtarları), terk edilen yönteme ait BE parçaları gibi artıklar oluşuyor; geçmiş değişikliklerden kalanlar da aynı yükü taşıyor. Kural yalnız "bu iş" değil, tarama sırasında görülen önceki artıkları da kapsıyor.

**How to apply:** her geçiş/dalga kapanışında (KOD DONDU öncesi) atıl taraması: FE (util, fragment, i18n anahtarı, CSS, mock/localService, manifest route/model) + BE (`adt_where_used` boş Z nesnesi, servis bağı yok, varyant ReportId) + uygulama (tile/menü bağı yok). "Kullanılmıyor" hükmü kanıtla (dinamik referans ara); emin değilse ŞÜPHELİ. Silme listesi kullanıcıya sunulur — SAP nesnesi silme onaysız yapılmaz. İlgili: [[feedback_kapsam-disi-bulgu-protokolu]].

Son-doğrulama: 2026-11-28 · Applies-to: SAP UI5/ABAP revizyon ve geçiş işleri · prior-art: yok (yakın: kapsam-dışı bulgu ağacı — o "ilgisizse kalem aç" der; bu kural atıl artıklar için DÜZELT yönünde)
