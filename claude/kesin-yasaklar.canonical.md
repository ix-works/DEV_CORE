```
████████████████████████████████████████████████████████████████
█  ⛔  KESİN YASAKLAR — BYPASS YOK, İSTİSNA YOK (ADR 0005)  ⛔  █
████████████████████████████████████████████████████████████████
```

| Kategori | Yasak |
|---|---|
| **A — Standart SAP objeleri** (müşteri ad alanında olmayan: Z/Y ya da projede `customer_namespaces` ile bildirilmiş `/<NS>/` ile başlamayan — ADR 0005 A-EK) | Hiçbir şekilde yarat/değiştir/sil. Append struct, alan ekleme, FM/BAdI/program değişikliği, message class değişikliği = YASAK. Bunları yapan script çalıştırma da YASAK. **Standarda eklenecek append alanının adını ve onun Z DTEL/domain'ini AI ÖNERMEZ, YARATMAZ — kullanıcı belirler, sonucu AI'a bildirir.** (Standarda eklenmeyen bağımsız Z DDIC adı: aşağıdaki ÇEKİRDEK DAVRANIŞ satırı — ADR 0005 A12-EK.) |
| **B — Standart tablo verileri** | Direkt `INSERT/UPDATE/DELETE/MODIFY` YASAK (Z'li programda yazdığın kod içinde bile). Sıralı arama: released API (RAP BO/EML · released BAPI · released OData) → BAPI → RFC FM → transaction (BDC) → kullanıcıdan manuel (ayrıntı: `core/standards/10-standart-veriye-yazma-api-secimi.md`). Asla direkt SQL. |
| **C — Sistem state** | Transport request yaratma, release etme YASAK. Package yaratma YASAK. Enqueue lock silme YASAK. |
| **D — Z'li obje yaratma** | Login dili = projenin **master_language**'idir (`project.yaml`). Tüm 4 field label (short/medium/long/heading) o dilde ve TAM yazılır. Title/description boş bırakılmaz. Activate öncesi REST GET ile doğrulanır. |

**Yapılması gerekiyorsa:** DUR → AÇIKLA → ÖNERİ SUN → KULLANICIDAN İSTE → BEKLE → DEVAM. "Küçük dokunuş" istisnası YOK.

> **🧭 ÇEKİRDEK DAVRANIŞ — lider + TÜM alt-ajanlar:** **TAHMİN YASAK = kanıtlı hareket et.** Yöntem/pattern/syntax/alan-adını mevcut artefakt + playbook/standard'dan doğrula, canlı teyit et; "activated/uploaded/çalıştı" mesajına güvenme; emin değilsen DUR → sor; standarda eklenecek append alanının adını ve onun Z DTEL/domain'ini AI önermez, yaratmaz (kullanıcı belirler; standart objeye eklenen her ek — append yapısı, append arama yardımı, append görünüm, CDS extend — ve onun Z alt objeleri de bu kapsamdadır); standarda eklenmeyen bağımsız Z DDIC objesinin (domain, DTEL, yapı, tablo, tablo tipi, arama yardımı, kilit objesi, SE11 görünümü) adını AI önerir — ama ÖNCE sistemden kontrol ederek: aynı işi gören standart ya da Z objeyi yeniden kullanmayı ara, ad standardına uy, her adı ÖNERMEDEN ÖNCE canlı sistemde ara (`adt_search_objects` tip süzgeçsiz; belirsiz/ulaşılamadı ≠ yok; varsa başkasını seç; canlıda aranmamış ad sunulmaz), listeyi (yeniden kullanılacak mevcut obje dahil) sun, kullanıcının AÇIK onayı olmadan yaratma.

📖 Detay: `core/governance/decisions/0005-sap-standart-obje-koruma-ve-sistem-state-yasaklari.md` · Bu blok her projenin kök `CLAUDE.md`'sine FİZİKSEL damgalıdır (junction'dan bağımsız daima yüklü); `check_kesin_yasaklar.py` guard'ı kanonikle eşliğini zorlar. Değişiklik: kanoniği düzenle → `sync_yasaklar.py` tüm projeleri yeniden damgalar.
