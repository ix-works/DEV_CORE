---
name: ui5-deploy-yaml-transport-release-edilmis-olabilir
description: "Eski bir app'i yeniden yayınlamadan önce ui5-deploy.yaml'daki transport E070'te ölçülür — release edilmiş isteği gösterebilir"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

Eski bir UI5 uygulamasını yeniden yayınlamadan önce `ui5-deploy.yaml` içindeki `transport` değeri E070'te ölçülür (`TRSTATUS` `D` = açık, `R` = release edilmiş). Uygulamanın ilk kurulduğu istek çoktan release edilmiş olabilir.

**Why:** 29.11.2026'da üç rapor dalga yayınına girerken yaml'ları ilk kurulumdaki isteği (`<TR>`) gösteriyordu; E070 ölçümü `R` çıktı. Yayından önce dalganın açık isteğine çevrildi. Ölçülmeseydi yayın ya hata verecek ya da değişiklik dalga isteğinin dışına düşecekti.

**How to apply:** Dalga/çoklu yayın öncesi her app'in yaml transport'u listelenir, `adt_sql_query` ile E070 `TRSTATUS` okunur, gerekirse dalga isteğine çevrilip commit edilir — sonra deploy. Bağlantılı: [[feedback_ui-deploy-noninteractive]] · [[feedback_transport-numarasi-istek-mi-gorev-mi-rules-md-otoritedir]].

Son-doğrulama: 2026-11-29
Applies-to: UI5 BSP deploy (fiori deploy / deploy_ui.py), tüm profiller
