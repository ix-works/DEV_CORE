---
name: feedback_fiori-rap-demek-fiori-elements-demek-degil
description: "\"Fiori/RAP\" demek Fiori Elements demek DEĞİL — UI türü sektör çağrışımıyla varsayılmaz; hafıza + project.yaml + UI standardı aranır, yazılı değilse sorulur"
metadata:
  type: feedback
  seed: evet
---

Kullanıcı "kapsam yalnız Fiori/RAP" dedi; lider bunu kendiliğinden "Fiori Elements (V4 List Report/Object Page)"
diye genelledi ve bu varsayım tasarıma, 3 build ajanının brifine ve bir ajan motoruna önerilen RAP istemine girdi.
Kullanıcı düzeltti (2026-09-21): *"biz fiori element kullanmıyoruz, free-style yapıyoruz, şimdiye kadar bu şekilde ilerledik"*.

**Why:** Ekip kuralı hafızada yazılıydı ve çekirdeğin UI yığını freestyle odaklıdır (freestyle UI PRE-FLIGHT, `ui-freestyle-odata-v2`,
`ui-backend-rap` §SRVB `_O2`, grid liste standardı, ortak belge UI şablonu); `standards/03-coding-ui-fiori.md` ise UI yaklaşımını
proje kararına bırakır (Fiori Elements / Freestyle / Hybrid).
Arama yapılmadı; "RAP ise Fiori Elements" genel-sektör çağrışımı ekip kuralının yerine geçti.

**How to apply:** UI teknolojisi/OData sürümü geçen her tasarım ya da brifte UI türünü VARSAYMA: ÖNCE hafıza +
`project.yaml` (profil/sürüm) + `core/standards/03-coding-ui-fiori.md` + `core/playbook/ui-*` ara. Ekip/proje kararı yazılıysa
onu uygula (vakadaki ekipte: freestyle SAPUI5 + OData V2; Fiori Elements / V4 yalnız kullanıcı açıkça isterse); yazılı
değilse kullanıcıya sor. Brife teknoloji satırını açık yaz (ajanlar hafızayı görmez).

Son-doğrulama: 2026-12-21
Applies-to: UI5/RAP işleri, tüm profiller (ölçülen vaka: s4_private)
