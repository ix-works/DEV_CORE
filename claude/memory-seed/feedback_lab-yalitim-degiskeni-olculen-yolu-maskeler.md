---
name: feedback_lab-yalitim-degiskeni-olculen-yolu-maskeler
description: "Lab'ı yalıtan ortam değişkeni (XDG_CONFIG_HOME vb.) ölçülen davranışın varsayılan yolunu da değiştirir — gerçek kurulumun yolu hiç ölçülmemiş olur; varsayılan yolu ayrıca, yalıtımsız kontrol koluyla ölç"
metadata:
  node_type: memory
  type: feedback
  seed: evet
---

Lab'ı gerçek kullanıcı dizininden ayırmak için verilen ortam değişkeni (ör. `XDG_CONFIG_HOME`), aracın dizin çözümünü
de değiştirir. Lab'da "çalıştı" sonucu, gerçek kurulumun (değişken TANIMSIZ) yolunu hiç ölçmemiş olur.

**Vaka (2026-11-17, bir ajan motoru):** özel ajanlar lab'da (`XDG_CONFIG_HOME` tanımlı) `agent list`'te 5/5 `user`
göründü → yayınlandı. Gerçek kurulumda (XDG yok, Windows) motor ajanları `<MOTOR-AJAN-DİZİNİ>`'nden (`%LOCALAPPDATA%` altı)
okuyor, kurulum XDG varsayılanına (`~/.config/…`) yazıyordu → 0 ajan; güncelleme komutu "AJANLAR: TAMAM", doctor PASS dedi.
Fark, kullanıcının gerçek güncellemesinden sonra motorun `dirs` komutu + üç kollu kontrol (XDG yok / XDG / motorun ajan dizini değişkeni)
ile ölçüldü.

**Why:** yalıtım değişkeni ölçülen sistemin girdisidir; onu sabitleyen her ölçüm yalnız o dalı kanıtlar.
**How to apply:** dizin/yol çözen bir özelliği lab'da ölçerken, yalıtım değişkeninin varsayılanı değiştirip
değiştirmediğini motorun kendi çıktısıyla (`dirs` benzeri) bir kez de değişken TANIMSIZ ölç; kurulumun "TAMAM"ı yerine
tüketicinin gördüğü uç noktayı (`agent list`) doğrula. İlgili: [[feedback_canli-olcumde-model-beyani-kanit-degil]];
test yalıtımının kanonik kuralı `claude/agents/infra-expert.md` ÖZ-KAPI 4 (yazma kalkanı).

Son-doğrulama: 2026-12-21 · Applies-to: ajan motorları / dizin çözen kurulum araçları, lab ölçümleri
