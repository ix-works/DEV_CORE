---
name: feedback_z-ddic-ad-oner-canli-kontrol-onay
description: "Standarda EKLENMEYEN bağımsız Z DDIC objesinin (domain, DTEL, yapı, tablo, tablo tipi, arama yardımı, kilit objesi, SE11 görünümü) ADINI AI önerir — yalnız SİSTEMDEN KONTROL ETTİKTEN SONRA (yeniden kullanım + ad standardı + her ad canlıda aranır) ve kullanıcı AÇIK onayıyla; standarda eklenecek append alanı ve onun Z DTEL/domain'i hariç (ADR 0005 A12-EK)"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

Kullanıcı kuralı (2026-09-21): *"sadece dtel için v.s. değil tüm ddic objeler için öneri sunabilir, ama sistemden kontrol
ederek varsa başka önermeli, ama benim onaylamam gerek. sende bu şekilde çalışıyorsun şimdiye kadar"* +
*"tabi standartlara ve kurallara uygun şekilde"*.

Vaka: bir ajan motoru bir RAP intake'inde 6 DTEL + 2 domain adı önerdi; lider bunu o depodaki "DTEL / append alanı adı — AI
önermez" satırına dayanarak ihlal saydı ve adları kaldırttı. Kullanıcı düzeltti: yazılı metin gerçek çalışma biçimini
yansıtmıyordu. Kural 2026-12-21'de çekirdeğe kanonik olarak işlendi: ADR 0005 A12-EK
(`governance/decisions/0005-sap-standart-obje-koruma-ve-sistem-state-yasaklari.md`).

**Why:** Adı kullanıcıya bırakmak her objede bir tur bekleme yaratır; asıl korunan şey çakışma + standart dışı ad +
onaysız yaratma. Bunları canlı kontrol + onay karşılar — ama yalnız kontrol GERÇEKTEN yapıldıysa: canlıda aranmamış bir ad
öneri değil tahmindir.

**How to apply:** standarda EKLENMEYEN bağımsız Z DDIC (domain, DTEL, yapı, tablo, tablo tipi, arama yardımı, kilit objesi, SE11 görünümü) için sıra:
① önce yeniden kullanım — aynı işi gören standart ya da mevcut Z DDIC objesi var mı (sistemde ara); varsa o da listede onaya sunulur
② değilse ad üret — ad standardına uygun (`standards/01-naming.md`, paket `.rules.md` önek/regex, uzunluk sınırları:
tablo ≤16, NR objesi ≤10)
③ her adı kullanıcıya sunmadan ÖNCE canlıda ara: `adt_search_objects` **tip süzgeçsiz** zorunlu (aynı adda başka tipte obje de
çakışmadır), `adt_get` tamamlayıcı, tek başına yetmez; "ulaşılamadı"/belirsiz sonuç "yok" sayılmaz (o ad önerilmez, kullanıcıya "kontrol edilemedi" diye raporlanır); varsa başka ad seç ve onu da ara —
⛔ canlıda aranmamış ad önerilmez
④ kanıtıyla (arama sonucu) liste halinde sun; **açık onay** olmadan yaratma.
⛔ Standarda eklenecek **append alanının adı ve onun Z DTEL'i/domain'i** bu kuralın DIŞINDA — AI önermez, yaratmaz (yasak A).
Aynı şekilde **standart objeye eklenen her ek** (append yapısı, append arama yardımı, append görünüm, CDS extend) ve onun
Z alt objeleri bağımsız sayılmaz — A12 uygulanır.

**Daraltma (kullanıcı, 2026-09-24):** *"Z DTEL'i AI yaratmasın. STANDART HİÇ BİR DDIC OBJESİNE VEYA PROGRAMINA EKLEME, SİLME, DEĞİŞTİRME V.S. BİŞEY YAPAMAZ. SADECE OKUYABİLİR."* ⇒ Standart objeler (DDIC, program, FM, sınıf, BAdI, CDS, mesaj sınıfı; enhancement dahil) YALNIZ OKUNUR. Standarda eklenecek append alanının **Z DTEL'ini/domain'ini de AI yaratmaz** — kullanıcı yaratır. Yukarıdaki "Z DDIC adı öner + kontrol + onay" yalnız standarda EKLENMEYEN bağımsız Z DDIC için geçerli.

Son-doğrulama: 2026-12-21
Applies-to: tüm SAP profilleri · Z DDIC objesi yaratan her iş (kanonik: ADR 0005 A12-EK)
