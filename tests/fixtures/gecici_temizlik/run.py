#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gecici_temizlik — `.tmp` temizlik aracının korpusu (2026-12-13).

GERÇEK GİRİŞ NOKTASI: araç ALT SÜREÇTE, proje kökünden `python core/scripts/gecici_temizlik.py …`
biçiminde koşulur (argv[0] tam olarak `core/scripts/gecici_temizlik.py`; `--sil` buna bağlıdır).
Araç kopyası kum projenin `core/scripts/` altına yazılır. Koşu bir YAZMA KALKANI içinden yapılır
(`_kalkan_kosucu.py`, kum içinde üretilir): kum kökü DIŞINA her yazma/silme engellenir ve
`kalkan.log`a düşer (Z0). Silme işlemleri (remove/unlink/rmdir) bağın KENDİ konumuyla (ebeveyn
realpath + ad), diğerleri realpath ile denetlenir. Kalkan saati de kaydırır (`GT_FIX_KAYDIR_SN`):
"şimdi" yaratılan girdi aracın gözünde 30 gün eskidir; "yeni" girdi geleceğe tarihlenir. Neden:
junction/symlink'in KENDİ mtime'ı Windows'ta `os.utime` ile ayarlanamaz (utime bağı izler).
Kalkan `runpy.run_path` KULLANMAZ (argv[0]'ı dosya yoluyla ezdiği ölçüldü) — `exec` ile koşar;
gerçek yorumlayıcı davranışı Z1/Z2'de kalkansız ölçülür.

VEKTÖRLER
  L1  listele: aday kümesi BİREBİR beklenen; KORU · çapalı (kök + is/) · yeni · biçim-dışı aday DEĞİL
  L1b korunan sebepleri doğru
  L2  listele hiçbir şey SİLMEZ + plan yazılır, plan aday kümesi = L1
  L3  `--ozet` tek satır · sıfır-aday projede de KAPSAM basılır
  L4  `--plan-yok` plan YAZMAZ          L5  .tmp YOK → rc 0, KAPSAM ".tmp YOK", .tmp yaratılmaz
  S1  izin kuralı yok → rc 2           S2  `--json --sil` → rc 2       S3  `--si` → rc 2
  S4  argv[0] mutlak yol → rc 2        S5  `Bash(python:*)` red; `gecici_temizlik.py:*` (local) ve
      `py -3 …--sil:*` kabul
  S6  mutlu yol + ikinci `--sil` rc 2   S7  yeniden doğrulama (dokunulan atlanır, plan dışı yerinde)
  S8  plan 121 dk eski → rc 2
  S9a/B4 plan izinli alan dışı TEK yol → rc 2 + TÜM silme reddi (geçerli aday da yerinde)
  S9b aynı plan, birinci katman devre dışıyken bile dışarıdaki dosya YERİNDE (icinde_mi katmanı)
  S9c plana sokulan KORU adı → ATLANDI 'KORU'
  S10a-f TAKMA AD (Issue #485): plana elle eklenen `recall-index.json.` · `capali_kok.` ·
      `recall-index.json ` · `RECALL-INDEX.JSON` · `is/2026-01-02-capali.` · `IS/2026-01-02-capali`
      → Windows: rc 2 + "gerçek adla birebir eşleşmiyor" + TÜM silme reddi (geçerli aday da yerinde);
      POSIX: ad girdiye çözülmez → "artık yok", korunanlar yerinde
  S10g 8.3 kısa ad (çapalı uzun adın `GetShortPathNameW` adı) → aynı ret (8.3 kapalı birim / POSIX: SKIP)
  S10k KONTROL: birebir KORU/çapa adları plana eklenir → ret YOK, ATLANDI + geçerli aday silinir
  S10w (Windows) uzun-yol önekiyle (ad normalleştirmesiz) yaratılmış GERÇEK `recall-index.json.`: listeleme onu planlar, `--sil`
      "Win32 yolu başka girdiye çözülür" diye ATLAR; KORU dosyası yerinde
  S10x KÂHİN (Windows): 16 adda "sonda '.'/' '" kuralı = normal yol ↔ uzun-yol önekli yol lstat kimlik
      ayrışması (`_kimlik`; `nul` bilinen fark — aygıta çözülür, `icinde_mi` katmanı atlar)
  S11 ATIFTA AD BİÇİMİ (Issue #493): boşluk · ( ) · [ ] · , · ; · ' (POSIX'te gerçek dosyayla ayrıca
      " | < >) taşıyan ad × (listeleme `S11l` · plan SONRASI yazılan çapayla `--sil` `S11s` · belge
      bağı uyarısı `S11b`) × (kök + `is/`); her biçimin yanında tek farkı '-' olan düz adlı KONTROL.
      Beklenen sonuç elle yazılı tablodur (aracın eşleme fonksiyonundan türetilmez).
      S11y  cümle sonu nokta · dosya:satır · ters eğik çizgi (kök + is/) · %20 · kaçış · tırnaklı ad ·
            satır sonunda bölünen ad · NFD ad / NFC atıf · harf farkı · tipografik kesme → korunur;
            tırnak + yalnız joker (`".tmp/"*`) → bütün `.tmp` korunmuş SAYILMAZ (ayrı proje)
      S11x  SINIR (negatif): atıftaki ad daha uzunsa kısa adlı kardeş aday KALIR (listeleme + `--sil`)
      S11p  süslü parantez listesi `{x,y}*` · `{x,y}-rapor.md` → listedekiler korunur, listede olmayan aday;
            aynı satırda çok grup · okuma tavanını aşan liste (`*` sayılır; grup kesimden önce kapansa da)
            sessizce düşmez · adı seçeneğin İÇİNDE biten liste (`{x/f.txt,y (eski)}`, `{x,y{/a,/b}}`) → x, y
            korunur, `{xyz/f.txt}` kısa `x`i korumaz
      S11j  özel karakter + joker (`joker rapor*`) · jokerden SONRA boşluk/ayraç · joker sınırı
            (`<ad>*.txt silinebilir` cümlesi `<ad>1.txt.bak`ı korumaz) · düz joker kontrolü
      S11t  okuma süresi (CPU): tek satırlık 1000 adaylı JSON plan + 10 süslü grup + kapanmayan `{,,,`
      S11f  Windows adında olamayan karakterler (" | < >) — modül düzeyinde, iki platformda
  J1  ⛔ junction/dizin bağı dışarıya (nöbetçili) + aday dizin içindeki bağ → nöbetçi YERİNDE
  J2  dosya symlink'i → yalnız bağ kalkar (ayrıcalık yoksa SKIP, gerekçeli)
  J3  `.tmp`'nin kendisi bağ → rc 2 + "bir bağ"   J3b aynı vaka rc 2 + hedef yerinde (realpath katmanı)
  A1  dangling junction: aday (tür bağ); plan SONRASI hedef nöbetçiyle yeniden yaratılır → `--sil`
      yalnız bağı kaldırır, nöbetçi yerinde
  A1b dangling dizin-symlink · A1c dangling dosya-symlink (Windows'ta ayrıcalık yoksa SKIP)
  A2  hedef metni .tmp DIŞINI gösteren dangling bağ → aday + kaldırılır (kapsam bağın KONUMUYLA)
  A3a proje-kökü-benzeri hedef (.git + project.yaml + .tmp) · A3b sürücü-kökü-benzeri hedef → nöbetçi yerinde
  A3c bağ zinciri (bağ → bağ → nöbetçi) → nöbetçi yerinde
  A3d döngü: aday içinde ata-bağ + `.tmp`'nin kendisine bağ → araç biter, KORU yerinde
  A4a TERS BAĞ: proje içi bağ · .wt worktree bağı · KORU dizindeki bağ adayın içini gösteriyor →
      aday KORUNUR ("şu bağ buraya işaret ediyor"), bağın hedefi yerinde
  A4b `--sil` anında (plan SONRASI) yaratılan ters bağ → aday ATLANDI
  A4c bağ olan aday ile ilgisiz bir bağ AYNI dış hedefi gösteriyor → aday korunmaz (adayın kendi konumu)
  A5  git'te izlenen .md `.tmp/<ad>` anıyor → aday silinebilir, "kırılacak referans: dosya:satır";
      izlenmeyen .md referans üretmez
  B1  IZINLI_SILME_KOKLERI tek sabit + izinli_mi tablosu
  B2  her koşumun başında "SİLME ALANI" + "ASLA" (listele · sil · ön koşul reddi); ozet + json'da da
  B3a proje kökü kanıtsız → rc 2   B3b ev dizini → rc 2   B3c sürücü kökü → rc 2
  B5  silinen her girdi satırı (yol · boyut · tür) + "BAĞ kaldırıldı, hedef korunarak"
  R1  3. BAĞLAM: governance'sız proje, kural yalnız settings.local.json'da, salt-okunur dosya
  R2  salt-okunur DİZİN (Windows `R` niteliği / POSIX 0o555) iç içe → klasör iskeleti dahil silinir,
      hata yok (vaka 2026-12-13: 43 klasör WinError 5 ile iskelet kaldı)
  T1  KORU taraması: SINIFLAMA'da karşılığı olmayan `.tmp` literali = 0
  T2  tarayıcı iki yazımı + önek f-string'i GÖRÜR
  Z0  kalkan.log boş        Z1  kalkansız gerçek komut listeler
  Z2  kalkansız GERÇEK `… --sil` argv[0] denetiminden geçer

MUTASYON (bugünkü kaynaktan; çapa tam 1 kez bulunmazsa exit 2):
  ⚠ BAĞ KORUMASI İKİ KATMANLIDIR (ölçüldü 2026-12-13, batarya): ① `lstat` bağ tespiti ② `kaldir`
  her girdide `icinde_mi` (konum) denetimi — bağın içine girilse bile alt girdilerin konumu `.tmp`
  dışına çözülür ve dokunulmaz. Bu yüzden tek katman söken kip J1'i DÜŞÜRMEZ (J1 TUTAR = ② çalışıyor).
  --mutasyon-bag-takip    kaldır `lstat`→`stat` (①)                       → A2 + B5b (J1 TUTAR)
  --mutasyon-bag-takip-icinde-kor  ① + ② birlikte sökülür                 → J1 (nöbetçi silinir)
  --mutasyon-reparse-kor  Windows reparse bayrağı yok sayılır (①)          → A1 · A2 · A3d · J3 · A4
                          (YALNIZ Windows; POSIX'te S_ISLNK ayrı ⇒ düşmez — beklenir; J1 TUTAR)
  --mutasyon-sil-konum → S2 · --mutasyon-kisaltma → S3 · --mutasyon-argv0 → S4
  --mutasyon-izin-kor → S1 + S5 · --mutasyon-koru-kor → L1 · --mutasyon-sil-koru → S9c + S10k
  --mutasyon-capa-kor → L1 + S6 + S10k · --mutasyon-yeniden-dogrula → S7 · --mutasyon-plan-yas → S8
  --mutasyon-rel-kor      plan yolu doğrulaması kalkar          → S9a (S9b TUTAR)
  --mutasyon-icinde-kor   doğrulama + icinde_mi ikisi de kalkar → S9b
  --mutasyon-tarama       SINIFLAMA'dan bir satır silinir       → T1
  --mutasyon-konum-hedef  bag_konumu bağı çözer (realpath)      → A2
  --mutasyon-ters-kor     ters bağ taraması boş döner           → A4a + A4b
  --mutasyon-ters-hedef   aday konumu yerine realpath           → A4c
  --mutasyon-belge-kor    belge referansı boş döner             → A5
  --mutasyon-izinli-genis izinli_mi hep True                    → B1
  --mutasyon-baslik-kor   SİLME ALANI başlığı basılmaz          → B2
  --mutasyon-bag-satiri-kor  kaldırılan bağ raporlanmaz         → B5
  --mutasyon-tmp-bag-kor  `.tmp` bağ denetimi kalkar            → J3 (J3b TUTAR — realpath katmanı)
  --mutasyon-onkosul-kor  ön koşulların tümü kalkar             → B3a/b/c + J3b
  --mutasyon-ro-dizin-kor salt-okunur dizin yazılabilir yapılmaz → R2
  --mutasyon-birebir-kor  takma ad reddi kalkar                  → S10a-S10g (Windows; S10a/b/c/e/g'de
                          KORU/çapalı girdi GERÇEKTEN silinir — ölçüldü). POSIX'te düşmez (ad çözülmez)
  --mutasyon-win32-ad-kor sonda '.'/' ' gerçek ad atlanmaz       → S10w (yalnız Windows; KORU silinir)
  --mutasyon-atif-kor     gerçek ad araması (②) kalkar, CAPA_RE (①) kalır → S11l/s/b özel adlar + S11y
                          + S11p + S11j + S11f (düz adlı kontroller ve eski vektörler TUTAR)
  --mutasyon-ad-siniri-kor  adın bittiği denetlenmez             → S11x + S11j düz joker + S11y tırnaklı ad + S11p tavan
                          (aday kalması gerekenler korunur; korunması gerekenler TUTAR)
  --mutasyon-suslu-kor    süslü parantez açılmaz                 → S11p + S11j jokerden sonra ayraç (`{x,y}`li)
  --mutasyon-joker-kor    ② jokeri düz karakter sayar             → S11j özel karakter + jokerden sonra ayraç (düz
                          joker ve joker sınırı TUTAR) + S11p `*`lı liste + iki kesik liste + S11y tırnak + joker
  --mutasyon-joker-kesik  desen jokerden sonraki boşluk/ayraçta kesilir → S11j jokerden sonra ayraç
  --mutasyon-desen-siniri-kor  desenin bittiği denetlenmez        → S11j (dördü de) + S11x + S11p + S11y iki tırnak (aday kalması
                          gerekenler korunur: `*jon …` deseni ilk `*`ta bitmiş sayılır)
  --mutasyon-kesik-kor    tavanda kesilen liste düz metin sayılır → S11p tavan + S11p kesim kapanan gruptan sonra
  --mutasyon-secenek-ici-kor  adın seçenek içinde bittiği görülmez → S11p seçenek içi dört vektör (yolsuz düz liste
                          kontrolü TUTAR)
  --mutasyon-bolge-kor    desen ad bölgesiyle sınırlanmaz         → S11t
  --mutasyon-tirnak-kor   tırnaklı ad okunmaz                    → S11y tırnak
  --mutasyon-bicim-kor    kaçış / %XX çözülmez                   → S11y kaçış + %20
  --mutasyon-satir-sonu-kor  sonraki satıra bakılmaz             → S11y satır sonu
  (① CAPA_RE'yi söken kip YOK: ② onun okuduğu her adı da eşler, düşecek vektör kurulamadı; ① yalnız
  "eskiden korunan aday olamaz" güvencesi için duruyor. `S11p cok grup` için de kip yok: açılım metne
  yazılmadığından düşürülecek bir tavan kalmadı; vektör açılımlı ilk sürümde (PR #494 ilk commit) düşer. `S11y tirnak + yalniz joker` ikinci sürümde düşer.)
Çıkış: 0 beklendiği gibi · 1 sapma · 2 KURULAMADI
"""
from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
import tempfile
import time
import unicodedata
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:
        pass

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
ARAC = REPO / "scripts" / "gecici_temizlik.py"
ARGV0 = "core/scripts/gecici_temizlik.py"
KAYDIR = 30 * 86400
KURAL = "Bash(python core/scripts/gecici_temizlik.py --sil:*)"

GECERLI_KIP = ("--mutasyon-bag-takip", "--mutasyon-bag-takip-icinde-kor", "--mutasyon-reparse-kor","--mutasyon-sil-konum",
               "--mutasyon-kisaltma", "--mutasyon-argv0", "--mutasyon-izin-kor",
               "--mutasyon-koru-kor", "--mutasyon-sil-koru", "--mutasyon-capa-kor",
               "--mutasyon-yeniden-dogrula", "--mutasyon-plan-yas", "--mutasyon-rel-kor",
               "--mutasyon-icinde-kor", "--mutasyon-tarama", "--mutasyon-konum-hedef",
               "--mutasyon-ters-kor", "--mutasyon-ters-hedef", "--mutasyon-belge-kor",
               "--mutasyon-izinli-genis", "--mutasyon-baslik-kor", "--mutasyon-bag-satiri-kor",
               "--mutasyon-tmp-bag-kor", "--mutasyon-onkosul-kor", "--mutasyon-ro-dizin-kor",
               "--mutasyon-birebir-kor", "--mutasyon-win32-ad-kor", "--mutasyon-atif-kor",
               "--mutasyon-ad-siniri-kor", "--mutasyon-suslu-kor", "--mutasyon-joker-kor",
               "--mutasyon-bicim-kor", "--mutasyon-satir-sonu-kor", "--mutasyon-joker-kesik",
               "--mutasyon-desen-siniri-kor", "--mutasyon-kesik-kor", "--mutasyon-bolge-kor",
               "--mutasyon-tirnak-kor", "--mutasyon-secenek-ici-kor")
KIP: set[str] = set()
for _x in sys.argv[1:]:
    if _x in GECERLI_KIP:
        KIP.add(_x)
    else:
        print(f"[DURDU] bilinmeyen arguman: {_x!r} — gecerli: {list(GECERLI_KIP)}")
        sys.exit(2)

SONUC: list[tuple[str, bool, str]] = []


def kontrol(ad: str, kosul: bool, detay: str = "") -> None:
    SONUC.append((ad, bool(kosul), detay))
    print(f"  [{'OK' if kosul else 'FAIL'}] {ad}" + (f"  -- {detay}" if not kosul and detay else ""))


def _dur(neden: str) -> None:
    print(f"[DURDU] KURULAMADI: {neden} (sayi raporlanmiyor — KURULAMADI != KACTI)")
    sys.exit(2)


def _degistir(metin: str, eski: str, yeni: str, ad: str) -> str:
    n = metin.count(eski)
    if n != 1:
        _dur(f"{ad} capasi {n} kez bulundu (1 bekleniyordu): {eski[:70]!r}")
    return metin.replace(eski, yeni)


MUTASYONLAR: dict[str, list[tuple[str, str]]] = {
    "--mutasyon-ro-dizin-kor": [("            _yazilabilir_yap(p, st)  #", "            pass  # _yazilabilir_yap(p, st)  #")],
    "--mutasyon-birebir-kor": [("    if takma:\n        raise Red(\"plan yolu .tmp'deki",
                                "    if False:\n        raise Red(\"plan yolu .tmp'deki")],
    "--mutasyon-win32-ad-kor": [('                if os.name == "nt" and son != son.rstrip(". "):\n',
                                 "                if False:\n")],
    "--mutasyon-bag-takip": [("    try:\n        st = os.lstat(p)\n    except OSError as e:\n"
                              "        hatalar.append",
                              "    try:\n        st = os.stat(p)\n    except OSError as e:\n"
                              "        hatalar.append")],
    "--mutasyon-bag-takip-icinde-kor": [("    try:\n        st = os.lstat(p)\n    except OSError as e:\n"
                                         "        hatalar.append",
                                         "    try:\n        st = os.stat(p)\n    except OSError as e:\n"
                                         "        hatalar.append"),
                                        ("    if not icinde_mi(p, kok_rp):\n        hatalar.append(f\"{p}: .tmp dışına",
                                         "    if False:\n        hatalar.append(f\"{p}: .tmp dışına")],
    "--mutasyon-reparse-kor": [('or bool(getattr(st, "st_file_attributes", 0) & _REPARSE)', "or False")],
    "--mutasyon-sil-konum": [('    if "--sil" in argv[2:]:\n', "    if False:\n"),
                             ("    kalan = list(argv[1:])\n",
                              "    kalan = list(argv[1:])\n    if '--sil' in kalan:\n"
                              "        kalan.remove('--sil'); kalan.insert(0, '--sil')\n")],
    "--mutasyon-kisaltma": [('    if kalan and kalan[0] == "--sil":\n',
                             '    if kalan and len(kalan[0]) > 3 and "--sil".startswith(kalan[0]):\n')],
    "--mutasyon-argv0": [("        if argv[0] != BETIK_ARGV0:\n", "        if False:\n")],
    "--mutasyon-izin-kor": [("    if not kaynak:\n", "    if False:\n")],
    "--mutasyon-koru-kor": [("        gerekce = koru_mu(ad)\n", "        gerekce = None\n")],
    "--mutasyon-sil-koru": [("        if len(parca) == 1 and koru_mu(parca[0]):\n", "        if False:\n")],
    "--mutasyon-capa-kor": [("    return desenler, [str(f.relative_to(proj))",
                             "    desenler = []\n    return desenler, [str(f.relative_to(proj))")],
    "--mutasyon-yeniden-dogrula": [('        if o["mtime"] >= esik:\n            r["atlanan"]',
                                    '        if False:\n            r["atlanan"]')],
    "--mutasyon-plan-yas": [("    if yas_dk > PLAN_OMRU_DK or yas_dk < -5:\n", "    if False:\n")],
    "--mutasyon-rel-kor": [("def _rel_dogrula(rel: object) -> list[str]:\n",
                            "def _rel_dogrula(rel: object) -> list[str]:\n    return str(rel).split('/')\n")],
    "--mutasyon-icinde-kor": [("def _rel_dogrula(rel: object) -> list[str]:\n",
                               "def _rel_dogrula(rel: object) -> list[str]:\n    return str(rel).split('/')\n"),
                              ("    yol = bag_konumu(p)\n    kok = _nc(kok_rp)\n",
                               "    return True\n    yol = bag_konumu(p)\n    kok = _nc(kok_rp)\n")],
    "--mutasyon-tarama": [('    ("config-changes.log", "KORU", "config_change_guard denetim izi"),\n', "")],
    "--mutasyon-konum-hedef": [("    return _nc(os.path.join(os.path.realpath(os.path.dirname(os.path.abspath(p))),\n"
                                "                            os.path.basename(p)))\n",
                                "    return _nc(os.path.realpath(p))\n")],
    "--mutasyon-ters-kor": [("    if not aday_yollari:\n        return sonuc, bilgi\n",
                             "    if True:\n        return sonuc, bilgi\n")],
    "--mutasyon-ters-hedef": [("    aday_rp = {k: bag_konumu(v) for k, v in aday_yollari.items()}\n",
                               "    aday_rp = {k: _nc(os.path.realpath(v)) for k, v in aday_yollari.items()}\n")],
    "--mutasyon-atif-kor": [("        for m in ATIF_RE.finditer(satir):\n", "        for m in ():\n")],
    "--mutasyon-ad-siniri-kor": [("    return not AD_DEVAM_RE.match(kuyruk, len(sade_ad))\n", "    return True\n")],
    "--mutasyon-suslu-kor": [('        if c == "{" and len(yigin) <= _SUSLU_DERINLIK:\n', "        if False:\n")],
    "--mutasyon-joker-kor": [("_desene_uyar(sade, d, joker=True)", "_desene_uyar(sade, d, joker=False)")],
    "--mutasyon-joker-kesik": [("                    desen = (bolge, _parcala(bolge, bolge_kesik))\n",
                                "                    bolge = re.match(r\"[^*?]*(?:[*?][^\\s'()\\[\\],;]*)?\", bolge)[0]\n"
                                "                    desen = (bolge, _parcala(bolge, bolge_kesik))\n")],
    "--mutasyon-desen-siniri-kor": [("        if len(sade_ad) in konumlar and not devam.match(bolge, son):\n",
                                     "        if len(sade_ad) in konumlar:\n")],
    "--mutasyon-kesik-kor": [("    if kesik:\n        return [*yigin", "    if False:\n        return [*yigin")],
    "--mutasyon-secenek-ici-kor": [("                if len(ad) in k and isinstance(p, str)",
                                    "                if False and isinstance(p, str)")],
    "--mutasyon-bolge-kor": [("                bolge = _desen_bolgesi(t)\n", "                bolge = t\n")],
    "--mutasyon-tirnak-kor": [("    tirnakli = [t for t in bicim if _TIRNAK_RE.match(t)]", "    tirnakli = []")],
    "--mutasyon-bicim-kor": [('    bicim = {ham, _KACIS_RE.sub(r"\\1", ham)}\n    bicim |= {unquote(t) for t in bicim}\n',
                              "    bicim = {ham}\n")],
    "--mutasyon-satir-sonu-kor": [("            if not kesik and no < len(satirlar):", "            if False:")],
    "--mutasyon-belge-kor": [("    adaylar = [(a, a.casefold(), _sade(a)) for a in anahtarlar]\n",
                              "    return {}, 'belge-kor'\n")],
    "--mutasyon-izinli-genis": [('    """`.tmp`\'ye göre parça listesi izinli silme alanında mı (IZINLI_SILME_KOKLERI)."""\n',
                                 '    """x"""\n    return True\n')],
    "--mutasyon-baslik-kor": [('        if a["kip"] == "metin":  # her koşumun BAŞINDA', "        if False:  #")],
    "--mutasyon-bag-satiri-kor": [('                baglar.append(f"{p} → {hedef}")\n', "                pass\n")],
    "--mutasyon-tmp-bag-kor": [("        if bag_mi(tmp):\n            raise Red(f\"{tmp} bir bağ",
                                "        if False:\n            raise Red(f\"{tmp} bir bağ")],
    "--mutasyon-onkosul-kor": [("    rp = _nc(os.path.realpath(proj))\n    if os.path.dirname(rp) == rp:\n",
                                "    return\n    rp = _nc(os.path.realpath(proj))\n    if os.path.dirname(rp) == rp:\n")],
}


def kaynak() -> str:
    m = ARAC.read_text(encoding="utf-8")
    for kip in sorted(KIP):
        for eski, yeni in MUTASYONLAR[kip]:
            m = _degistir(m, eski, yeni, kip)
    return m


KALKAN_KOD = r'''
import builtins, io, os, shutil, sys, time
KOK = os.path.normcase(os.path.realpath(sys.argv[1]))
LOG, ARAC, ARGV0, ARGS = sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5:]
_ac = builtins.open
def _icerde(y, konum=False):
    try:
        y = os.fspath(y)
        if konum:  # silme: bağın KENDİ konumu (ebeveyn realpath + ad)
            r = os.path.join(os.path.realpath(os.path.dirname(os.path.abspath(y))), os.path.basename(y))
        else:
            r = os.path.realpath(y)
        r = os.path.normcase(r)
    except Exception:
        return False
    return r == KOK or r.startswith(KOK + os.sep)
def _kalkan(islem, y, konum=False):
    if not _icerde(y, konum):
        with _ac(LOG, "a", encoding="utf-8") as f:
            f.write(f"{islem} {y}\n")
        raise PermissionError(f"[KALKAN] {islem} {y}")
def _open(file, mode="r", *a, **k):
    if isinstance(file, (str, bytes, os.PathLike)) and any(c in mode for c in "wax+"):
        _kalkan("open:" + mode, file)
    return _ac(file, mode, *a, **k)
builtins.open = _open
io.open = _open
for _ad in ("remove", "unlink", "rmdir", "rename", "replace", "makedirs", "mkdir", "chmod", "utime"):
    _asil = getattr(os, _ad)
    def _sar(y, *a, _asil=_asil, _ad=_ad, **k):
        _kalkan("os." + _ad, y, _ad in ("remove", "unlink", "rmdir"))
        return _asil(y, *a, **k)
    setattr(os, _ad, _sar)
_rm = shutil.rmtree
def _rmtree(y, *a, **k):
    _kalkan("rmtree", y)
    return _rm(y, *a, **k)
shutil.rmtree = _rmtree
_kay = float(os.environ.get("GT_FIX_KAYDIR_SN") or 0)
if _kay:
    _t = time.time
    time.time = lambda: _t() + _kay
sys.argv = [ARGV0, *ARGS]   # runpy.run_path argv[0]'i dosya yoluyla EZER — exec ile koşulur
with _ac(ARAC, "r", encoding="utf-8") as _f:
    _kod = compile(_f.read(), ARAC, "exec")
exec(_kod, {"__name__": "__main__", "__file__": ARAC})
'''

KUM: Path
KALKAN: Path
LOG: Path
KAYNAK: str


def proje(ad: str, kural: str | None = KURAL, yerel: bool = False, kimlik: bool = True) -> Path:
    p = KUM / ad
    (p / "core" / "scripts").mkdir(parents=True)
    (p / "core" / "scripts" / "gecici_temizlik.py").write_text(KAYNAK, encoding="utf-8", newline="\n")
    (p / ".claude").mkdir()
    if kimlik:
        (p / "project.yaml").write_text("sap_profile: s4_private\n", encoding="utf-8")
    if kural is not None:
        veri = {"permissions": {"ask": ["Bash(rm -rf:*)", kural]}}
        (p / ".claude" / ("settings.local.json" if yerel else "settings.json")).write_text(
            json.dumps(veri), encoding="utf-8")
    return p


def kos(p: Path, *args: str, argv0: str = ARGV0, kalkan: bool = True,
        env_proj: str | None = None) -> tuple[int, str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("IX_", "GT_FIX"))}
    env["CLAUDE_PROJECT_DIR"] = env_proj if env_proj is not None else str(p)
    if kalkan:
        env["GT_FIX_KAYDIR_SN"] = str(KAYDIR)
        komut = [sys.executable, str(KALKAN), str(KUM), str(LOG),
                 str(p / "core" / "scripts" / "gecici_temizlik.py"), argv0, *args]
    else:
        komut = [sys.executable, argv0, *args]
    try:
        r = subprocess.run(komut, capture_output=True, cwd=str(p), env=env, timeout=120)
    except subprocess.TimeoutExpired:
        return 124, "", "[ZAMAN-ASIMI]"
    return (r.returncode, (r.stdout or b"").decode("utf-8", "replace"),
            (r.stderr or b"").decode("utf-8", "replace"))


def yaz(f: Path, metin: str = "x\n") -> Path:
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(metin, encoding="utf-8")
    return f


def gelecege(p: Path) -> None:
    t = time.time() + KAYDIR + 3600
    for dp, _dn, fn in os.walk(p):
        for f in fn:
            os.utime(os.path.join(dp, f), (t, t))
        os.utime(dp, (t, t))
    if p.is_file():
        os.utime(p, (t, t))


def agac(p: Path) -> list[str]:
    tmp = p / ".tmp"
    out = []
    for dp, dn, fn in os.walk(tmp):
        for x in dn + fn:
            out.append(os.path.relpath(os.path.join(dp, x), tmp).replace("\\", "/"))
    return sorted(out)


def red(sonuc: tuple[int, str, str], metin: str) -> bool:
    rc, _o, e = sonuc
    return rc == 2 and "[RED]" in e and metin in e


def bag(link: Path, hedef: Path) -> None:
    link.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        import _winapi  # type: ignore
        _winapi.CreateJunction(str(hedef), str(link))
    else:
        os.symlink(str(hedef), str(link), target_is_directory=True)


def symlink_dene(link: Path, hedef: Path, dizin: bool) -> str | None:
    """Gerçek symlink; kurulamazsa SKIP gerekçesi döner."""
    try:
        os.symlink(str(hedef), str(link), target_is_directory=dizin)
        return None
    except (OSError, NotImplementedError) as e:
        return f"{type(e).__name__}: {e}"


def standart_tmp(p: Path) -> None:
    t = p / ".tmp"
    yaz(t / "eski.txt")
    yaz(t / "eski_dizin" / "alt" / "a.txt")
    yaz(t / "recall-index.json", "{}")
    yaz(t / "config-changes.log")
    yaz(t / ".hook_docstd_abc12345_FS", "1")
    yaz(t / "parity-ONCE.json", "{}")
    yaz(t / "battery" / "x-taban.txt")
    yaz(t / "capali_kok" / "rapor.md")
    yaz(t / "yeni_dizin" / "b.txt")
    gelecege(t / "yeni_dizin")
    yaz(t / "is" / "2026-01-01-konu" / "c.txt")
    yaz(t / "is" / "2026-01-02-capali" / "d.txt")
    yaz(t / "is" / "serbest_ad" / "e.txt")
    yaz(p / "governance" / "ornek-RESUME.md",
        "Durum: ara çıktı `.tmp/capali_kok/rapor.md` ve `.tmp/is/2026-01-02-capali/d.txt`.\n")
    yaz(p / "governance" / "archive" / "eski-RESUME.md", "`.tmp/eski.txt` (arşiv — sayılmaz)\n")


BEKLENEN_ADAY = {"eski.txt", "eski_dizin", ".hook_docstd_abc12345_FS", "parity-ONCE.json",
                 "battery", "is/2026-01-01-konu"}


def _json(out: str) -> dict:
    try:
        return json.loads(out)
    except Exception:
        return {}


def bolum_liste_ve_sil() -> None:
    p = proje("liste")
    standart_tmp(p)
    once = agac(p)
    rc, out, err = kos(p, "--json")
    j = _json(out)
    adaylar = {a["yol"] for a in j.get("adaylar", [])}
    sebep = {k["yol"]: k["sebep"] for k in j.get("korunan", [])}
    kontrol("L1 aday kumesi BIREBIR beklenen (KORU/capa/yeni/bicim-disi/is aday degil)",
            rc == 0 and adaylar == BEKLENEN_ADAY,
            f"rc={rc} fazla={sorted(adaylar - BEKLENEN_ADAY)} eksik={sorted(BEKLENEN_ADAY - adaylar)} "
            f"err={err[-300:]!r}")
    kontrol("L1b korunan sebepleri: KORU=arac · capa (kok + is/) · yeni · bicim-disi",
            sebep.get("recall-index.json") == "arac" and sebep.get("config-changes.log") == "arac"
            and sebep.get("capali_kok") == "capa" and sebep.get("is/2026-01-02-capali") == "capa"
            and sebep.get("yeni_dizin") == "yeni" and sebep.get("is/serbest_ad") == "bicim-disi"
            and sebep.get("is") is None, f"{sebep}")
    plan_f = p / ".tmp" / "gecici-temizlik-plan.json"
    plan = _json(plan_f.read_text(encoding="utf-8")) if plan_f.exists() else {}
    sonra = [x for x in agac(p) if x != "gecici-temizlik-plan.json"]
    kontrol("L2 listele hicbir sey SILMEZ + plan yazildi, plan aday kumesi = L1",
            once == sonra and {a["yol"] for a in plan.get("adaylar", [])} == BEKLENEN_ADAY,
            f"agac_es={once == sonra} plan={plan.get('adaylar')}")
    rc2, out2, _ = kos(p, "--ozet")
    p0 = proje("bos_proje")
    yaz(p0 / ".tmp" / "recall-index.json", "{}")
    rc3, out3, _ = kos(p0)
    kontrol("L3 --ozet tek satir + sifir-aday projede KAPSAM basilir",
            rc2 == 0 and len(out2.strip().splitlines()) == 1 and "6 aday" in out2
            and rc3 == 0 and "ADAY: 0" in out3 and "KAPSAM: BAKTI" in out3 and "BAKMADI" in out3,
            f"ozet={out2!r} bos={out3[-300:]!r}")
    kontrol("B2 her kosumun BASINDA 'SİLME ALANI' + 'ASLA' (listele metin) + ozet + json alani",
            out3.startswith("SİLME ALANI: ") and out3.splitlines()[1].startswith("ASLA: ")
            and "SİLME ALANI" in out2 and bool(j.get("silme_alani")),
            f"bas={out3[:200]!r}")
    p4 = proje("planyok")
    yaz(p4 / ".tmp" / "eski.txt")
    rc4, _, _ = kos(p4, "--plan-yok")
    kontrol("L4 --plan-yok plan YAZMAZ",
            rc4 == 0 and not (p4 / ".tmp" / "gecici-temizlik-plan.json").exists(), f"rc={rc4}")
    p5 = proje("tmpyok")
    rc5, out5, _ = kos(p5)
    kontrol("L5 .tmp YOK → rc 0 + KAPSAM '.tmp YOK' + .tmp yaratilmaz",
            rc5 == 0 and ".tmp YOK" in out5 and not (p5 / ".tmp").exists(), f"rc={rc5} {out5[-200:]!r}")

    # S1-S5 red yolları (kural + plan VARKEN de silmemeli)
    s1 = proje("s1_kuralsiz", kural=None)
    standart_tmp(s1)
    kos(s1)
    a1 = agac(s1)
    r = kos(s1, "--sil")
    kontrol("S1 izin kurali YOK → rc 2 + 'izin kuralı YOK' + hicbir sey silinmez",
            red(r, "izin kuralı YOK") and agac(s1) == a1, f"rc={r[0]} err={r[2][-200:]!r}")
    s2 = proje("s2_konum")
    standart_tmp(s2)
    kos(s2)
    a2 = agac(s2)
    r = kos(s2, "--json", "--sil")
    kontrol("S2 `--json --sil` → rc 2 + 'yalnız ilk argüman' + hicbir sey silinmez",
            red(r, "yalnız ilk argüman") and agac(s2) == a2, f"rc={r[0]} err={r[2][-200:]!r}")
    r = kos(s2, "--si")
    kontrol("S3 `--si` kisaltmasi → rc 2 + 'bilinmeyen argüman' + hicbir sey silinmez",
            red(r, "bilinmeyen argüman") and agac(s2) == a2, f"rc={r[0]} err={r[2][-200:]!r}")
    r = kos(s2, "--sil", argv0=str(s2 / "core" / "scripts" / "gecici_temizlik.py"))
    kontrol("S4 argv[0] mutlak yol → rc 2 + 'biçiminde çağrılır' + hicbir sey silinmez",
            red(r, "biçiminde çağrılır") and agac(s2) == a2, f"rc={r[0]} err={r[2][-200:]!r}")
    s5 = proje("s5_genis_python", kural="Bash(python:*)")
    standart_tmp(s5)
    kos(s5)
    a5 = agac(s5)
    r = kos(s5, "--sil")
    s5b = proje("s5_genis_arac", kural="Bash(python core/scripts/gecici_temizlik.py:*)", yerel=True)
    yaz(s5b / ".tmp" / "eski.txt")
    kos(s5b)
    rb = kos(s5b, "--sil")
    s5c = proje("s5_py3", kural="Bash(py -3 core/scripts/gecici_temizlik.py --sil:*)")
    yaz(s5c / ".tmp" / "eski.txt")
    kos(s5c)
    rc_ = kos(s5c, "--sil")
    kontrol("S5 `Bash(python:*)` red; `gecici_temizlik.py:*` (local) + `py -3 …--sil:*` kabul",
            red(r, "izin kuralı YOK") and agac(s5) == a5 and rb[0] == 0 and rc_[0] == 0
            and not (s5b / ".tmp" / "eski.txt").exists() and not (s5c / ".tmp" / "eski.txt").exists(),
            f"rc_python={r[0]} rc_genis={rb[0]} rc_py3={rc_[0]} err={rb[2][-200:]!r}")

    # S6 mutlu yol + B5
    r = kos(p, "--sil")
    kalan = set(agac(p))
    beklenen_kalan = {"recall-index.json", "config-changes.log", "capali_kok", "capali_kok/rapor.md",
                      "yeni_dizin", "yeni_dizin/b.txt", "is", "is/2026-01-02-capali",
                      "is/2026-01-02-capali/d.txt", "is/serbest_ad", "is/serbest_ad/e.txt",
                      "gecici-temizlik-plan.json"}
    uyg = _json(plan_f.read_text(encoding="utf-8")).get("uygulandi") if plan_f.exists() else None
    r2 = kos(p, "--sil")
    kontrol("S6 mutlu yol: adaylar silindi, KORU/capa/yeni/bicim-disi/is yerinde, plan uygulandi; "
            "ikinci --sil → rc 2",
            r[0] == 0 and kalan == beklenen_kalan and bool(uyg) and red(r2, "zaten uygulandı")
            and "SİLİNEN: 6" in r[1],
            f"rc={r[0]} fazla={sorted(kalan - beklenen_kalan)} eksik={sorted(beklenen_kalan - kalan)} "
            f"out={r[1][-300:]!r} err={r[2][-200:]!r}")
    kontrol("B4a --sil silmeden ONCE plan yollarini basar + B2 --sil ciktisi SİLME ALANI ile baslar",
            r[1].startswith("SİLME ALANI: ") and "PLAN (6 yol" in r[1]
            and r[1].index("PLAN (6 yol") < r[1].index("SİLİNEN:"), f"{r[1][:300]!r}")
    kontrol("B5 silinen her girdi: yol · boyut · tur (dosya / klasör)",
            "SİLİNDİ  .tmp/eski.txt · 0.0 MB · dosya" in r[1]
            and "SİLİNDİ  .tmp/eski_dizin · 0.0 MB · klasör" in r[1], f"{r[1][-500:]!r}")

    # S7 yeniden doğrulama
    s7 = proje("s7")
    yaz(s7 / ".tmp" / "dokunulan.txt")
    yaz(s7 / ".tmp" / "silinecek.txt")
    kos(s7)
    gelecege(s7 / ".tmp" / "dokunulan.txt")
    yaz(s7 / ".tmp" / "plan_disi.txt")
    r = kos(s7, "--sil")
    kontrol("S7 plan sonrasi dokunulan ATLANDI + plan disi eski girdi yerinde + plandaki silindi",
            r[0] == 0 and (s7 / ".tmp" / "dokunulan.txt").exists()
            and (s7 / ".tmp" / "plan_disi.txt").exists()
            and not (s7 / ".tmp" / "silinecek.txt").exists() and "plan sonrası değişti" in r[1],
            f"rc={r[0]} out={r[1][-300:]!r}")

    # S8 plan yaşı
    s8 = proje("s8")
    yaz(s8 / ".tmp" / "eski.txt")
    kos(s8)
    pf = s8 / ".tmp" / "gecici-temizlik-plan.json"
    pv = json.loads(pf.read_text(encoding="utf-8"))
    pv["zaman"] = float(pv["zaman"]) - 121 * 60
    pf.write_text(json.dumps(pv), encoding="utf-8")
    r = kos(s8, "--sil")
    kontrol("S8 plan 121 dk eski → rc 2 + 'dk eski' + hicbir sey silinmez",
            red(r, "dk eski") and (s8 / ".tmp" / "eski.txt").exists(), f"rc={r[0]} err={r[2][-200:]!r}")

    # S9 kurcalanmış plan
    s9 = proje("s9")
    gecerli = yaz(s9 / ".tmp" / "eski.txt")
    disari = yaz(s9 / "disari", "nobetci\n")
    kos(s9)
    pf = s9 / ".tmp" / "gecici-temizlik-plan.json"
    pv = json.loads(pf.read_text(encoding="utf-8"))
    pv["adaylar"].append({"yol": "../disari", "tur": "dosya", "boyut": 1, "en_yeni_mtime": 0,
                          "duzen": "kok"})
    pf.write_text(json.dumps(pv), encoding="utf-8")
    r = kos(s9, "--sil")
    kontrol("S9a/B4b plan izinli alan disi TEK yol → rc 2 + TUM silme reddi (gecerli aday da yerinde)",
            red(r, "izinli silme alanı dışında") and gecerli.exists(), f"rc={r[0]} err={r[2][-200:]!r}")
    kontrol("S9b ayni plan: .tmp disindaki dosya YERINDE (icinde_mi katmani)", disari.exists(),
            "disari silindi")
    s9c = proje("s9c")
    yaz(s9c / ".tmp" / "eski.txt")
    koru = yaz(s9c / ".tmp" / "recall-index.json", "{}")
    kos(s9c)
    pf = s9c / ".tmp" / "gecici-temizlik-plan.json"
    pv = json.loads(pf.read_text(encoding="utf-8"))
    pv["adaylar"].append({"yol": "recall-index.json", "tur": "dosya", "boyut": 2,
                          "en_yeni_mtime": 0, "duzen": "kok"})
    pf.write_text(json.dumps(pv), encoding="utf-8")
    r = kos(s9c, "--sil")
    kontrol("S9c plana sokulan KORU adi → ATLANDI 'KORU', dosya yerinde",
            r[0] == 0 and koru.exists() and ".tmp/recall-index.json  — KORU" in r[1],
            f"rc={r[0]} out={r[1][-300:]!r}")


def _uzun(p: Path) -> str:
    """Win32 ad normalleştirmesini atlayan `\\\\?\\` yolu (yalnız Windows)."""
    return "\\\\?\\" + str(p)


def _kimlik(y: str) -> tuple | str:
    try:
        st = os.lstat(y)
    except OSError as e:
        return f"hata:{type(e).__name__}"
    return (st.st_dev, st.st_ino, st.st_mode)


def kisa_ad(p: Path) -> str | None:
    """8.3 kısa ad (yalnız Windows; birimde kapalıysa ya da uzun adla aynıysa None)."""
    if os.name != "nt":
        return None
    import ctypes
    buf = ctypes.create_unicode_buffer(1024)
    n = ctypes.windll.kernel32.GetShortPathNameW(str(p), buf, 1024)  # type: ignore[attr-defined]
    ad = os.path.basename(buf.value) if n else None
    return ad if ad and ad != p.name else None


def _plana_ekle(p: Path, yollar: list[str]) -> None:
    pf = p / ".tmp" / "gecici-temizlik-plan.json"
    pv = json.loads(pf.read_text(encoding="utf-8"))
    for y in yollar:
        pv["adaylar"].append({"yol": y, "tur": "dosya", "boyut": 1, "en_yeni_mtime": 0,
                              "duzen": "is" if "/" in y else "kok"})
    pf.write_text(json.dumps(pv), encoding="utf-8")


TAKMA_RED = "gerçek adla birebir eşleşmiyor"


def bolum_takma_ad() -> None:
    """S10 — Issue #485: plana elle yazılan TAKMA AD (sonda nokta/boşluk · harf · 8.3 · is/ altı)
    KORU / çapa korumasını delmez; Windows'ta silmenin TAMAMI reddedilir (geçerli aday da yerinde).
    POSIX'te bu adlar hiçbir girdiye çözülmez ⇒ "artık yok" + korunan girdi yerinde."""
    nt = os.name == "nt"

    def kur(ad: str, uzun_capali: bool = False) -> tuple[Path, dict[str, Path]]:
        p = proje(ad)
        g = {"gecerli": yaz(p / ".tmp" / "eski.txt"),
             "koru": yaz(p / ".tmp" / "recall-index.json", "{}"),
             "capa": yaz(p / ".tmp" / "capali_kok" / "rapor.md"),
             "is_capa": yaz(p / ".tmp" / "is" / "2026-01-02-capali" / "d.txt"),
             "is_aday": yaz(p / ".tmp" / "is" / "2026-01-01-konu" / "c.txt")}
        capa = "`.tmp/capali_kok/rapor.md` · `.tmp/is/2026-01-02-capali/d.txt`"
        if uzun_capali:
            g["uzun"] = yaz(p / ".tmp" / "uzun_bir_capali_ad.json", "{}")
            capa += " · `.tmp/uzun_bir_capali_ad.json`"
        yaz(p / "governance" / "takma-RESUME.md", f"Durum: {capa}\n")
        kos(p)
        return p, g

    def hepsi_yerinde(g: dict[str, Path]) -> bool:
        return all(f.exists() for f in g.values())

    # S10a-S10f: her vakada plan = listelemenin geçerli planı + TEK takma ad
    vakalar = [("S10a sonda nokta KORU", "recall-index.json."),
               ("S10b sonda nokta capa (kok)", "capali_kok."),
               ("S10c sonda bosluk KORU", "recall-index.json "),
               ("S10d buyuk harf KORU", "RECALL-INDEX.JSON"),
               ("S10e is/ altinda sonda nokta capa", "is/2026-01-02-capali."),
               ("S10f is/ ara parca harf farki (IS/)", "IS/2026-01-02-capali")]
    for i, (ad, takma) in enumerate(vakalar):
        p, g = kur(f"s10_{i}")
        _plana_ekle(p, [takma])
        r = kos(p, "--sil")
        if nt:
            kontrol(f"{ad}: plana {takma!r} → rc 2 + '{TAKMA_RED}' + TUM silme reddi (gecerli aday "
                    "da yerinde)", red(r, TAKMA_RED) and hepsi_yerinde(g),
                    f"rc={r[0]} yerinde={ {k: v.exists() for k, v in g.items()} } out={r[1][-300:]!r} "
                    f"err={r[2][-200:]!r}")
        else:
            kontrol(f"{ad} (POSIX): {takma!r} girdiye cozulmez → 'artık yok', korunanlar yerinde",
                    r[0] == 0 and g["koru"].exists() and g["capa"].exists() and g["is_capa"].exists()
                    and "artık yok" in r[1], f"rc={r[0]} out={r[1][-300:]!r}")

    # S10g 8.3 kısa ad: çapalı uzun adlı dosyanın kısa adı plana yazılır
    p, g = kur("s10_83", uzun_capali=True)
    kisa = kisa_ad(g["uzun"])
    if kisa is None:
        print("  [SKIP] S10g 8.3 kisa ad — " + ("POSIX: 8.3 yok" if not nt else
              "birimde 8.3 kisa ad uretilmiyor (fsutil 8dot3name kapali)"))
    else:
        _plana_ekle(p, [kisa])
        r = kos(p, "--sil")
        kontrol(f"S10g 8.3 kisa ad {kisa!r} (capali uzun ad) → rc 2 + '{TAKMA_RED}' + hepsi yerinde",
                red(r, TAKMA_RED) and hepsi_yerinde(g), f"rc={r[0]} err={r[2][-200:]!r}")

    # S10k KONTROL GRUBU: birebir adlı plan (listelemenin kendisi + birebir KORU/çapa adları) → ret YOK
    p, g = kur("s10_kontrol")
    _plana_ekle(p, ["recall-index.json", "capali_kok", "is/2026-01-02-capali"])
    r = kos(p, "--sil")
    kontrol("S10k kontrol: birebir adlar → rc 0, ret YOK; KORU/capa ATLANDI + yerinde; gecerli aday "
            "(kok + is/) silindi",
            r[0] == 0 and TAKMA_RED not in r[2] and g["koru"].exists() and g["capa"].exists()
            and g["is_capa"].exists() and not g["gecerli"].exists() and not g["is_aday"].exists()
            and ".tmp/recall-index.json  — KORU" in r[1] and ".tmp/capali_kok  — açık iş çapası" in r[1],
            f"rc={r[0]} out={r[1][-400:]!r} err={r[2][-200:]!r}")

    # S10w Windows: GERÇEKTEN sonda '.' ile biten girdi (\\?\ ile) — normal yol KORU dosyasına çözülür.
    # Listeleme onu kendisi plana koyar; --sil o girdiyi ATLAR ("Win32 yolu başka girdiye çözülür").
    if not nt:
        print("  [SKIP] S10w/S10x Win32 ad normallestirmesi yalniz Windows'ta var")
        return
    p = proje("s10_win32")
    koru = yaz(p / ".tmp" / "recall-index.json", "KORU\n")
    gecerli = yaz(p / ".tmp" / "eski.txt")
    noktali = _uzun(p / ".tmp" / "recall-index.json.")
    with open(noktali, "w", encoding="utf-8") as f:
        f.write("NOKTALI\n")
    try:
        _rl, outl, _el = kos(p, "--json")
        planli = "recall-index.json." in {a["yol"] for a in _json(outl).get("adaylar", [])}
        r = kos(p, "--sil")
        kontrol("S10w gercek 'recall-index.json.' (\\\\?\\) → --sil ATLAR 'Win32 yolu başka girdiye "
                "çözülür'; KORU + noktali girdi yerinde, gecerli aday silindi",
                planli and r[0] == 0 and koru.exists() and os.path.lexists(noktali)
                and not gecerli.exists()
                and ".tmp/recall-index.json.  — Win32 yolu başka girdiye çözülür" in r[1],
                f"planli={planli} rc={r[0]} koru={koru.exists()} out={r[1][-400:]!r} err={r[2][-200:]!r}")
    finally:
        if os.path.lexists(noktali):
            os.remove(noktali)

    # S10x KÂHİN: kuralın (ad sonda '.'/' ' ile bitiyor) OS davranışıyla eşliği — normal yol ile
    # `\\?\` yolunun lstat kimliği. 'nul' bilinen fark: aygıta çözülür, kural kapsamaz; mevcut
    # `icinde_mi` katmanı ".tmp dışına çözülüyor" diye atlar (ölçüldü 2026-12-21) ⇒ kümeye alınmadı.
    kd = KUM / "kahin_win32"
    kd.mkdir()
    fark = []
    for i, ad in enumerate(["a.", "a ", "a. .", "a .", "a..", "x.y.", "a..b", ".a", " a", "a~1",
                            "con.txt", "aux", "com1", "lpt1.log", "a\u3000", "a\u00a0"]):
        d = kd / f"d{i}"
        d.mkdir()
        uz = _uzun(d / ad)
        with open(uz, "w", encoding="utf-8") as f:
            f.write("GERCEK")
        sade = ad.rstrip(". ")
        if sade != ad:
            yaz(d / sade, "KARDES")
        os_farkli = _kimlik(str(d / ad)) != _kimlik(uz)
        kural = ad != ad.rstrip(". ")
        if os_farkli != kural:
            fark.append((ad, os_farkli, kural))
        os.remove(uz)
    kontrol("S10x KAHIN: 16 ad, 'sonda nokta/bosluk' kurali = Win32 kimlik ayrismasi (fark 0)",
            not fark, f"fark={fark}")


# (etiket, özel ad, tek farkı '-' olan düz kontrol) — kök ad; `is/` biçimi aynı adın önüne tarih alır.
OZEL_ADLAR = [("bosluk", "benim rapor", "benim-rapor"), ("parantez", "dokum(1)", "dokum-1-"),
              ("bosluk+parantez", "cikti (2)", "cikti--2-"), ("koseli", "k[1]", "k-1-"),
              ("virgul", "a1,b1", "a1-b1"), ("noktali virgul", "x1;y1", "x1-y1"),
              ("kesme", "t1'q1", "t1-q1")]
POSIX_ADLAR = [("cift tirnak", 'c1"d1', "c1-d1"), ("boru", "e1|f1", "e1-f1"),
               ("kucuk/buyuk", "g1<h1>", "g1-h1-")]


def bolum_atif_adi(mod) -> None:
    """S11 — Issue #493: atıftaki ad özel karakterde kesik okunup çapalı girdi aday oluyordu."""
    adlar = OZEL_ADLAR + ([] if os.name == "nt" else POSIX_ADLAR)

    def iki(ad: str) -> tuple[str, str]:
        return ad, "is/2026-01-02-" + ad

    def satirlar() -> list[str]:
        """Her ad ayrı satırda (kök, is/) — satır no belge bağı beklentisinin kaynağıdır."""
        return [f"- `.tmp/{y}/f.txt`" for _e, o, d in adlar for ad in (o, d) for y in iki(ad)]

    def kur(p: Path) -> None:
        for _e, o, d in adlar:
            for y in iki(o) + iki(d):
                yaz(p / ".tmp" / y / "f.txt")
        yaz(p / ".tmp" / "anilmayan rapor" / "f.txt")

    metin = "Durum:\n" + "\n".join(satirlar()) + "\n"
    satir_no = {y: 2 + i for i, y in enumerate(
        y for _e, o, d in adlar for ad in (o, d) for y in iki(ad))}

    pl = proje("s11_liste")
    kur(pl)
    yaz(pl / "governance" / "deferred-triggers.md", metin)
    _rc, out, err = kos(pl, "--json", "--plan-yok")
    jl = _json(out)
    aday_l = {a["yol"] for a in jl.get("adaylar", [])}
    sebep = {k["yol"]: k["sebep"] for k in jl.get("korunan", [])}

    ps = proje("s11_sil")
    kur(ps)
    kos(ps)  # plan, çapa YOKKEN yazılır → bütün adlar planda
    planli = {a["yol"] for a in _json((ps / ".tmp" / "gecici-temizlik-plan.json").read_text(
        encoding="utf-8")).get("adaylar", [])}
    yaz(ps / "governance" / "is-RESUME.md", metin)
    rs = kos(ps, "--sil")

    pb = proje("s11_belge")
    subprocess.run(["git", "-C", str(pb), "init", "-q"], capture_output=True, timeout=60)
    kur(pb)
    yaz(pb / "docs" / "not.md", metin)
    subprocess.run(["git", "-C", str(pb), "add", "docs/not.md"], capture_output=True, timeout=60)
    _rc, outb, _e2 = kos(pb, "--json", "--plan-yok")
    ref = {a["yol"]: a.get("referans") for a in _json(outb).get("adaylar", [])}

    for etiket, ozel, duz in adlar:
        for tur, ad in (("", ozel), ("KONTROL duz ad ", duz)):
            ys = iki(ad)
            kontrol(f"S11l {etiket}: {tur}{ad!r} (kok + is/) capada anili → listelemede korunur",
                    all(sebep.get(y) == "capa" and y not in aday_l for y in ys),
                    f"sebep={[sebep.get(y) for y in ys]} aday={[y in aday_l for y in ys]} err={err[-200:]!r}")
            kontrol(f"S11s {etiket}: {tur}{ad!r} (kok + is/) plan sonrasi anilmis → --sil ATLAR, yerinde",
                    rs[0] == 0 and all(y in planli and (ps / ".tmp" / y / "f.txt").exists()
                                       and f".tmp/{y}  — açık iş çapası (is-RESUME.md)" in rs[1] for y in ys),
                    f"rc={rs[0]} planli={[y in planli for y in ys]} "
                    f"var={[(ps / '.tmp' / y / 'f.txt').exists() for y in ys]} err={rs[2][-200:]!r}")
            kontrol(f"S11b {etiket}: {tur}{ad!r} (kok + is/) izlenen .md'de anili → aday + kirilacak referans",
                    all(ref.get(y) == [f"docs/not.md:{satir_no[y]}"] for y in ys),
                    f"ref={[ref.get(y) for y in ys]} beklenen={[satir_no[y] for y in ys]}")
    kontrol("S11k kontrol: anilmayan ozel karakterli ad aday (liste) ve silinir (--sil); belge referansi yok",
            "anilmayan rapor" in aday_l and not (ps / ".tmp" / "anilmayan rapor").exists()
            and ref.get("anilmayan rapor") == [], f"aday={'anilmayan rapor' in aday_l} ref={ref.get('anilmayan rapor')}")

    # Tek satırlık yazımlar: (vektör, atıf metni, korunması gereken adlar, aday kalması gereken adlar)
    ters = chr(92)
    nfd = unicodedata.normalize("NFD", "ç1 ölçüm")
    vakalar = [
        ("S11y cumle sonu nokta", "Dosya .tmp/cumle sonu. Sonra devam.", ["cumle sonu"], []),
        ("S11y dosya:satir", "bkz `.tmp/satirli not.txt:12`", ["satirli not.txt"], []),
        ("S11y ters egik cizgi (kok + is/)",
         f"`.tmp{ters}ters egik{ters}f.txt` · `C:{ters}p{ters}.tmp{ters}is{ters}2026-01-06-ters (1){ters}f.txt`",
         ["ters egik", "is/2026-01-06-ters (1)"], []),
        ("S11y %20", "[x](.tmp/yuzde%20ad/f.txt)", ["yuzde ad"], []),
        ("S11y kacis", f".tmp/kacis{ters}(1{ters}) · .tmp/kabuk{ters} ad/f.txt", ["kacis(1)", "kabuk ad"], []),
        ("S11y tirnakli ad", "ls .tmp/\"cift tirnakli\"/f.txt · cd .tmp/'tek tirnakli' · .tmp/is/\"2026-01-09-t (1)\"",
         ["cift tirnakli", "tek tirnakli", "is/2026-01-09-t (1)"], ["cift tirnak"]),
        ("S11y tirnakli ad + joker", "`ls .tmp/\"tirnak jok\"*`", ["tirnak jok 2"], ["tirnak 2"]),
        ("S11y satir sonunda bolunen ad", "> uzun cumle `.tmp/bolunen\n> rapor adi/f.txt` devam",
         ["bolunen rapor adi"], []),
        ("S11y NFD ad / NFC atif", "`.tmp/" + unicodedata.normalize("NFC", nfd) + "/f.txt`", [nfd], []),
        ("S11y harf farki", "`.tmp/HARF Farki/f.txt`", ["harf farki"], []),
        ("S11y tipografik kesme", ".tmp/ekli\u2019ye yazildi", ["ekli"], []),
        ("S11x harf/rakam ile uzayan", "`.tmp/uzunab/f` · `.tmp/bos luk2/f`", ["uzunab", "bos luk2"],
         ["uzuna", "bos luk"]),
        ("S11x uzanti", "`.tmp/noktali.txt` · `.tmp/rap (1).txt`", ["noktali.txt", "rap (1).txt"],
         ["noktali", "rap (1)"]),
        ("S11x tire / alt cizgi", "`.tmp/tireli-b/f` · `.tmp/alt (1)_b/f`", ["tireli-b", "alt (1)_b"],
         ["tireli", "alt (1)"]),
        ("S11x is/ altinda", "`.tmp/is/2026-01-05-sinir (1)-2/f`", ["is/2026-01-05-sinir (1)-2"],
         ["is/2026-01-05-sinir (1)", "2026-01-05-sinir (1)-2"]),
        ("S11p suslu + joker", "ara cikti `.tmp/{sa,sb,sc}*`", ["sa1.txt", "sb 2.txt", "sc"], ["sd1.txt"]),
        ("S11p suslu + ortak son ek", "`.tmp/{ra, rb,r c}-rapor.md`", ["ra-rapor.md", "rb-rapor.md", "r c-rapor.md"],
         ["rd-rapor.md", "ra-rapor.md.bak"]),
        ("S11p suslu is/", "`.tmp/is/2026-01-07-{p,q}/`", ["is/2026-01-07-p", "is/2026-01-07-q"], ["is/2026-01-07-z"]),
        ("S11j ozel karakter + joker", "`.tmp/joker rapor*` · `.tmp/jk[1]*.txt`",
         ["joker rapor 3.md", "jk[1]-son.txt"], ["joker-rapor.md", "jk[2]-son.txt"]),
        ("S11p secenek icinde yol / aciklama",
         f"`.tmp/{{la/out.txt,lb/*}}` · `.tmp/{{lc (eski), ld: yeni}}` · `.tmp/lp-{{e/f.txt,f}}` · `.tmp{ters}{{lg{ters}o.txt,lh}}`",
         ["la", "lb", "lc", "ld", "lp-e", "lg", "lh"], ["lz"]),
        ("S11p secenek icinde yol is/", "`.tmp/is/{2026-01-10-a/f.md,2026-01-11-b (eski)}` · `.tmp/{is/2026-01-13-c/f.md,li}`",
         ["is/2026-01-10-a", "is/2026-01-11-b", "is/2026-01-13-c", "li"], ["is/2026-01-10-z"]),
        ("S11p secenek icinde yolla baslayan ic liste", "`.tmp/{lj,lk{/x,/y}}`", ["lj", "lk"], ["lkx"]),
        ("S11p KONTROL yolsuz duz liste", "`.tmp/{lm,ln}`", ["lm", "ln"], ["lo"]),
        ("S11p secenek ici sinir: uzun ad kisa kardesi korumaz", "`.tmp/{lrx/out.txt,ls-2/out.txt,lt.txt (eski)}`",
         ["lrx", "ls-2", "lt.txt"], ["lr", "ls", "lt"]),
        ("S11p kesim kapanan gruptan sonra", "`.tmp/km-{" + "x" * 19987 + ",uye1}-son ek.md` " + "z" * 100,
         ["km-uye1-son ek.md"], ["km-uye2-son ek.md"]),
        ("S11p cok grup ayni satirda", ".tmp/{ta,tb}-{c,d} x sonra " + "{1,2}" * 12,
         ["ta-c x", "ta-d x", "tb-c x", "tb-d x"], ["ta-e x"]),
        ("S11p tavani asan liste", "`.tmp/kesik-{" + ",".join(f"uye{n:05d}" for n in range(3000)) + ",son uye}`",
         ["kesik-uye00001", "kesik-son uye"], ["kesi"]),
        ("S11j jokerden sonra bosluk/ayrac",
         "`.tmp/jr-*-son hali.xlsx` · `.tmp/*jon rapor (1).txt` · `.tmp/*jok[1].txt` · `.tmp/jp?(1).txt` · "
         "`.tmp/is/2026-01-08-*-son hali` · `.tmp/{jx,jy}*son hali.md`",
         ["jr-1-son hali.xlsx", "benim jon rapor (1).txt", "bir jok[1].txt", "jp2(1).txt",
          "is/2026-01-08-a-son hali", "jy1son hali.md"],
         ["jr-1-ilk hali.xlsx", "benim jon rapor (2).txt", "bir jok[2].txt", "jp2(2).txt", "is/2026-01-08-a-ilk hali",
          "jz1son hali.md"]),
        ("S11j joker siniri", "Eski .tmp/jb*.txt silinebilir; `.tmp/jt*-*.md` kalsin", ["jb1.txt", "jt1-2.md"],
         ["jb1.txt.bak", "jt1.md"]),
        ("S11j KONTROL duz joker", "`.tmp/duzjoker-*`", ["duzjoker-1"], ["duzjoke"]),
    ]
    pv = proje("s11_yazim")
    for _ad, _m, korunur, aday in vakalar:
        for y in korunur + aday:
            yaz(pv / ".tmp" / y / "f.txt")
    kos(pv)
    yaz(pv / "governance" / "yazim-RESUME.md", "\n\n".join(v[1] for v in vakalar) + "\n")
    _rc, outv, errv = kos(pv, "--json", "--plan-yok")
    jv = _json(outv)
    aday_v = {a["yol"] for a in jv.get("adaylar", [])}
    capa_v = {k["yol"] for k in jv.get("korunan", []) if k["sebep"] == "capa"}
    rv = kos(pv, "--sil")
    for ad, _m, korunur, aday in vakalar:
        var = {y: (pv / ".tmp" / y / "f.txt").exists() for y in korunur + aday}
        kontrol(f"{ad}: korunur={korunur} aday={aday} (listeleme + --sil)",
                rv[0] == 0 and set(korunur) <= capa_v and set(aday) <= aday_v
                and all(var[y] for y in korunur) and not any(var[y] for y in aday),
                f"liste-capa={[y in capa_v for y in korunur]} liste-aday={[y in aday_v for y in aday]} "
                f"sil sonrasi={var} rc={rv[0]} err={(errv + rv[2])[-200:]!r}")

    # Ayrı proje: bu atıf yanlış okunursa BÜTÜN adaylar korunur ve yukarıdaki negatifleri de düşürürdü.
    pq = proje("s11_tirnak_joker")
    for y in iki("serbest kalan"):
        yaz(pq / ".tmp" / y / "f.txt")
    yaz(pq / "governance" / "q-RESUME.md", "`rm \".tmp/\"*` ve `ls \".tmp/is/\"*`\n")
    aday_q = {a["yol"] for a in _json(kos(pq, "--json", "--plan-yok")[1]).get("adaylar", [])}
    kontrol("S11y tirnak + yalniz joker (`\".tmp/\"*`): butun .tmp korunmus sayilmaz (kok + is/ aday kalir)",
            set(iki("serbest kalan")) <= aday_q, f"aday={sorted(aday_q)}")

    # S11t: okuma süresi. CPU süresi ölçülür (yük altındaki CI'da duvar saati oynar); normal ~0,3 sn.
    plan = json.dumps({"adaylar": [{"yol": f".tmp/ad{n}", "tur": "klasor", "boyut": n} for n in range(1000)]})
    pt = proje("s11_sure")
    yaz(pt / "governance" / "sure-RESUME.md", plan + "\n\n.tmp/" + "{a,b}" * 10 + "{" + "," * 2300 + "\n")
    t0 = time.process_time()
    n_atif = len(mod.capa_desenleri(pt)[0])
    cpu = time.process_time() - t0
    kontrol("S11t okuma suresi: tek satirlik 1000 adayli JSON + 10 suslu grup + kapanmayan '{,,,' < 4 sn CPU",
            n_atif >= 1000 and cpu < 4, f"cpu={cpu:.2f} sn atif={n_atif}")

    # S11f: Windows'ta yaratılamayan karakterler — dosya sistemi olmadan, çapa metninden karara
    pf = proje("s11_modul")
    yaz(pf / "governance" / "x-RESUME.md",
        "\n".join(f"`.tmp/{y}/f.txt`" for _e, o, _d in POSIX_ADLAR for y in iki(o)) + "\n")
    desenler = mod.capa_desenleri(pf)[0]
    kacan = [y for _e, o, _d in POSIX_ADLAR for y in iki(o) if not mod.capali_mi(y, desenler)]
    fazla = [y for y in ('c1"d2', "e1|f12", "g1<h1>x") if mod.capali_mi(y, desenler)]
    kontrol("S11f modul duzeyi: cift tirnak · | · < > tasiyan ad (kok + is/) capali; benzer uzun ad degil",
            not kacan and not fazla, f"kacan={kacan} fazla={fazla}")


def bolum_baglar() -> None:
    # J1/J2 dışarıya bağ
    hedef = KUM / "disari_hedef"
    nobetci = yaz(hedef / "nobetci.txt", "DOKUNMA\n")
    yaz(hedef / "alt" / "nobetci2.txt", "DOKUNMA\n")
    pj = proje("bagli")
    yaz(pj / ".tmp" / "recall-index.json", "{}")
    bag(pj / ".tmp" / "bag_kok", hedef)
    yaz(pj / ".tmp" / "eski_dizin2" / "a.txt")
    bag(pj / ".tmp" / "eski_dizin2" / "ic_bag", hedef)
    hedef_dosya = yaz(KUM / "disari_dosya.txt", "DOKUNMA\n")
    dosya_bag = pj / ".tmp" / "dosya_bag"
    j2_skip = symlink_dene(dosya_bag, hedef_dosya, False)
    # A1 dangling junction: hedef şimdi YOK, plan SONRASI nöbetçiyle yeniden yaratılacak
    olu_hedef = KUM / "olu_hedef"
    olu_hedef.mkdir()
    bag(pj / ".tmp" / "olu_bag", olu_hedef)
    olu_hedef.rmdir()
    # A1b/A1c dangling dizin-/dosya-symlink
    a1b_skip = symlink_dene(pj / ".tmp" / "olu_dsym", KUM / "yok_dizin", True)
    a1c_skip = symlink_dene(pj / ".tmp" / "olu_fsym", KUM / "yok_dosya.txt", False)
    # A2 hedef metni .tmp DIŞINI gösteren dangling bağ
    dis_olu = KUM / "dis_olu_hedef"
    dis_olu.mkdir()
    bag(pj / ".tmp" / "olu_dis", dis_olu)
    dis_olu.rmdir()
    # A3a proje-kökü-benzeri · A3b sürücü-kökü-benzeri hedef
    sahte_proje = KUM / "sahte_proje"
    (sahte_proje / ".git").mkdir(parents=True)
    yaz(sahte_proje / "project.yaml", "x: 1\n")
    np = yaz(sahte_proje / ".tmp" / "recall-index.json", "NOBETCI\n")
    bag(pj / ".tmp" / "proje_kok_bagi", sahte_proje)
    sahte_surucu = KUM / "sahte_surucu"
    (sahte_surucu / "Windows").mkdir(parents=True)
    (sahte_surucu / "Users").mkdir()
    ns = yaz(sahte_surucu / "nobetci.txt", "NOBETCI\n")
    bag(pj / ".tmp" / "surucu_bagi", sahte_surucu)
    # A3c zincir: .tmp/zincir → z1 (bağ) → z2 (nöbetçi)
    z2 = KUM / "z2"
    nz = yaz(z2 / "nobetci.txt", "NOBETCI\n")
    bag(KUM / "z1", z2)
    bag(pj / ".tmp" / "zincir", KUM / "z1")
    # A3d döngü: aday içinde ata-bağ + .tmp'nin kendisine bağ
    yaz(pj / ".tmp" / "dongu_dizin" / "f.txt")
    bag(pj / ".tmp" / "dongu_dizin" / "ata", pj / ".tmp" / "dongu_dizin")
    bag(pj / ".tmp" / "dongu_tmp", pj / ".tmp")

    rl, outl, errl = kos(pj, "--json")
    jl = _json(outl)
    turler = {a["yol"]: a["tur"] for a in jl.get("adaylar", [])}
    olu_hedef.mkdir()
    nolu = yaz(olu_hedef / "nobetci.txt", "NOBETCI\n")
    r = kos(pj, "--sil")
    kontrol("J1 ⛔ bag hedefindeki NOBETCI yerinde + bag_kok kalkti + aday dizin (ic bagli) kalkti",
            r[0] == 0 and nobetci.exists() and (hedef / "alt" / "nobetci2.txt").exists()
            and not os.path.lexists(pj / ".tmp" / "bag_kok")
            and not os.path.lexists(pj / ".tmp" / "eski_dizin2"),
            f"rc={r[0]} nobetci={nobetci.exists()} adaylar={turler} out={r[1][-300:]!r} err={r[2][-300:]!r}")
    if j2_skip is None:
        kontrol("J2 dosya symlink'i: yalniz bag kalkti, hedef dosya yerinde",
                hedef_dosya.exists() and not os.path.lexists(dosya_bag), f"{r[1][-200:]!r}")
    else:
        print(f"  [SKIP] J2 dosya symlink'i kurulamadi ({j2_skip[:80]}) — POSIX CI kanitlar")
    kontrol("A1 dangling junction: aday (tur bag); plan SONRASI hedef yeniden yaratildi → yalniz bag "
            "kalkti, nobetci yerinde",
            turler.get("olu_bag") == "bag" and nolu.exists()
            and not os.path.lexists(pj / ".tmp" / "olu_bag"), f"tur={turler.get('olu_bag')}")
    for ad, skip, isim in (("A1b dangling dizin-symlink aday + kaldirildi", a1b_skip, "olu_dsym"),
                           ("A1c dangling dosya-symlink aday + kaldirildi", a1c_skip, "olu_fsym")):
        if skip is None:
            kontrol(ad, turler.get(isim) == "bag" and not os.path.lexists(pj / ".tmp" / isim),
                    f"tur={turler.get(isim)}")
        else:
            print(f"  [SKIP] {ad} — symlink kurulamadi ({skip[:80]}); POSIX CI kanitlar")
    kontrol("A2 hedef metni .tmp DISI dangling bag → aday + kaldirildi (kapsam bagin KONUMUYLA)",
            turler.get("olu_dis") == "bag" and not os.path.lexists(pj / ".tmp" / "olu_dis"),
            f"tur={turler.get('olu_dis')} out={r[1][-300:]!r}")
    kontrol("A3a/A3b proje-koku-benzeri + surucu-koku-benzeri hedef: nobetciler yerinde, baglar kalkti",
            np.exists() and ns.exists() and (sahte_proje / ".git").is_dir()
            and (sahte_surucu / "Windows").is_dir()
            and not os.path.lexists(pj / ".tmp" / "proje_kok_bagi")
            and not os.path.lexists(pj / ".tmp" / "surucu_bagi"), f"{r[1][-300:]!r}")
    kontrol("A3c bag zinciri: nobetci yerinde, ara bag yerinde, .tmp bagi kalkti",
            nz.exists() and os.path.lexists(KUM / "z1") and not os.path.lexists(pj / ".tmp" / "zincir"),
            f"{r[1][-300:]!r}")
    kontrol("A3d dongu: arac bitti (rc 0, zaman asimi yok), KORU yerinde, dongu baglari kalkti",
            rl == 0 and r[0] == 0 and (pj / ".tmp" / "recall-index.json").exists()
            and not os.path.lexists(pj / ".tmp" / "dongu_dizin")
            and not os.path.lexists(pj / ".tmp" / "dongu_tmp"), f"rc={rl}/{r[0]} err={r[2][-200:]!r}")
    kontrol("B5b kaldirilan bag: 'BAĞ kaldırıldı, hedef korunarak: <hedef>' satiri",
            "BAĞ kaldırıldı, hedef korunarak:" in r[1] and "disari_hedef" in r[1], f"{r[1][-400:]!r}")

    # J3 .tmp'nin kendisi bağ
    pj3 = proje("tmp_bag")
    hedef3 = KUM / "tmp_hedef"
    yaz(hedef3 / "eski.txt")
    bag(pj3 / ".tmp", hedef3)
    r = kos(pj3)
    kontrol("J3 .tmp'nin kendisi bag → rc 2 + 'bir bağ'", red(r, "bir bağ"), f"rc={r[0]} err={r[2][-200:]!r}")
    kontrol("J3b ayni vaka: rc 2 + hedef yerinde + hedefe plan YAZILMADI",
            r[0] == 2 and (hedef3 / "eski.txt").exists()
            and not (hedef3 / "gecici-temizlik-plan.json").exists(), f"rc={r[0]}")


def bolum_ters_ve_belge() -> None:
    pt = proje("ters")
    t = pt / ".tmp"
    yaz(t / "eski_hedef" / "alt" / "veri.txt", "VERI\n")
    yaz(t / "eski_hedef2" / "veri.txt", "VERI\n")
    yaz(t / "eski_hedef3" / "veri.txt", "VERI\n")
    yaz(t / "eski_serbest" / "v.txt")
    yaz(t / "eski_serbest2" / "v.txt")
    ortak = KUM / "ortak_hedef"
    no = yaz(ortak / "nobetci.txt", "NOBETCI\n")
    bag(t / "eski_bag_aday", ortak)
    bag(pt / "docs" / "ilgisiz", ortak)
    bag(pt / "docs" / "bag_ici", t / "eski_hedef" / "alt")
    bag(KUM / ".wt" / "ters" / "dal1" / "wbag", t / "eski_hedef2")
    yaz(t / "sap_scratch" / "x.txt")
    gelecege(t / "sap_scratch")
    bag(t / "sap_scratch" / "ic", t / "eski_hedef3")
    rc, out, err = kos(pt, "--json")
    j = _json(out)
    adaylar = {a["yol"] for a in j.get("adaylar", [])}
    korunan = {k["yol"]: k for k in j.get("korunan", [])}
    ters_ok = all(korunan.get(k, {}).get("sebep") == "ters-bag"
                  and "şu bağ buraya işaret ediyor" in korunan.get(k, {}).get("ayrinti", "")
                  for k in ("eski_hedef", "eski_hedef2", "eski_hedef3"))
    kontrol("A4a ters bag (proje ici · .wt worktree · KORU dizin) → aday KORUNUR + 'şu bağ buraya "
            "işaret ediyor'", rc == 0 and ters_ok and not ({"eski_hedef", "eski_hedef2", "eski_hedef3"} & adaylar),
            f"rc={rc} adaylar={sorted(adaylar)} korunan={ {k: v.get('sebep') for k, v in korunan.items()} } "
            f"err={err[-200:]!r}")
    kontrol("A4c bag olan aday + ayni dis hedefe ilgisiz bag → aday korunmaz (adayin kendi konumu)",
            "eski_bag_aday" in adaylar, f"adaylar={sorted(adaylar)}")
    bag(pt / "docs" / "sonradan", t / "eski_serbest2")
    r = kos(pt, "--sil")
    kontrol("A4b plan SONRASI yaratilan ters bag → --sil'de ATLANDI, hedef yerinde",
            r[0] == 0 and (t / "eski_serbest2" / "v.txt").exists()
            and "eski_serbest2  — şu bağ buraya işaret ediyor" in r[1], f"rc={r[0]} out={r[1][-400:]!r}")
    kontrol("A4a-sil korunan adaylar ve baglarin hedefi yerinde; serbest aday + bag aday silindi, dis "
            "nobetci yerinde",
            (t / "eski_hedef" / "alt" / "veri.txt").exists() and (t / "eski_hedef2" / "veri.txt").exists()
            and (t / "eski_hedef3" / "veri.txt").exists() and not (t / "eski_serbest").exists()
            and not os.path.lexists(t / "eski_bag_aday") and no.exists(), f"{r[1][-300:]!r}")

    # A5 belge bağları
    pb = proje("belge")
    subprocess.run(["git", "-C", str(pb), "init", "-q"], capture_output=True, timeout=60)
    yaz(pb / "docs" / "not.md", "bkz `.tmp/eski_belge.txt` ara cikti\n")
    yaz(pb / "docs" / "izsiz.md", "bkz `.tmp/eski_izsiz.txt`\n")
    subprocess.run(["git", "-C", str(pb), "add", "docs/not.md"], capture_output=True, timeout=60)
    yaz(pb / ".tmp" / "eski_belge.txt")
    yaz(pb / ".tmp" / "eski_izsiz.txt")
    rc, out, _ = kos(pb, "--json")
    ref = {a["yol"]: a.get("referans") for a in _json(out).get("adaylar", [])}
    rm_ = kos(pb)
    r = kos(pb, "--sil")
    kontrol("A5 izlenen .md atfi: aday kalir + 'kırılacak referans: docs/not.md:1'; izlenmeyen .md "
            "referans uretmez; --sil siler ve 'kırılan referans' basar",
            ref.get("eski_belge.txt") == ["docs/not.md:1"] and ref.get("eski_izsiz.txt") == []
            and "kırılacak referans: docs/not.md:1" in rm_[1]
            and "kırılan referans: docs/not.md:1" in r[1] and not (pb / ".tmp" / "eski_belge.txt").exists(),
            f"ref={ref} out={r[1][-300:]!r}")


def bolum_onkosul_ve_sabit(mod) -> None:
    b1 = [(["eski.txt"], True), (["is"], False), (["IS"], False), (["is", "2026-01-01-x"], True),
          (["is", "serbest"], False), (["a", "b"], False), ([".."], False), (["..", "x"], False),
          (["is", "2026-01-01-x", "alt"], False), (["a:b"], False), ([""], False)]
    yanlis = [(p, b) for p, b in b1 if mod.izinli_mi(p) != b]
    kontrol("B1 IZINLI_SILME_KOKLERI tek sabit ((.tmp),(.tmp,is)) + izinli_mi tablosu",
            mod.IZINLI_SILME_KOKLERI == ((".tmp",), (".tmp", "is")) and not yanlis, f"yanlis={yanlis}")
    pk = proje("kimliksiz", kimlik=False)
    yaz(pk / ".tmp" / "eski.txt")
    r = kos(pk)
    kontrol("B3a proje koku kanitsiz (.git/project.yaml yok) → rc 2 + plan yazilmaz + SİLME ALANI basta",
            red(r, "kanıtlanamıyor") and not (pk / ".tmp" / "gecici-temizlik-plan.json").exists()
            and r[1].startswith("SİLME ALANI: "), f"rc={r[0]} err={r[2][-200:]!r}")
    r = kos(pk, env_proj=str(Path.home()))
    kontrol("B3b proje koku = ev dizini → rc 2 'ev dizini'", red(r, "ev dizini"), f"rc={r[0]} err={r[2][-200:]!r}")
    kok = os.path.abspath(os.sep) if os.name != "nt" else os.path.splitdrive(str(KUM))[0] + os.sep
    r = kos(pk, env_proj=kok)
    kontrol("B3c proje koku = surucu koku → rc 2 'sürücü kökü'", red(r, "sürücü kökü"),
            f"kok={kok} rc={r[0]} err={r[2][-200:]!r}")


def main() -> int:
    global KUM, KALKAN, LOG, KAYNAK
    KUM = Path(tempfile.mkdtemp(prefix="ix_gt_"))
    KALKAN = KUM / "_kalkan_kosucu.py"
    LOG = KUM / "kalkan.log"
    KAYNAK = kaynak()
    KALKAN.write_text(KALKAN_KOD, encoding="utf-8")
    try:
        import importlib.util
        mod_yol = KUM / "_gt_modul.py"
        mod_yol.write_text(KAYNAK, encoding="utf-8")
        spec = importlib.util.spec_from_file_location("_gt_modul", mod_yol)
        mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
        spec.loader.exec_module(mod)  # type: ignore[union-attr]

        bolum_liste_ve_sil()
        bolum_baglar()
        bolum_ters_ve_belge()
        bolum_takma_ad()
        bolum_atif_adi(mod)
        bolum_onkosul_ve_sabit(mod)

        # R1 3. bağlam
        pr = proje("ucuncu", kural="Bash(python core/scripts/gecici_temizlik.py --sil:*)", yerel=True)
        ro = yaz(pr / ".tmp" / "salt_okur_dizin" / "paket" / "ro.pack")
        os.chmod(ro, 0o444)
        r1 = kos(pr)
        r = kos(pr, "--sil")
        kontrol("R1 3. BAGLAM governance'siz + kural settings.local.json + salt-okunur dosya → silinir; "
                "KAPSAM capa 'yok' yazar",
                r[0] == 0 and not (pr / ".tmp" / "salt_okur_dizin").exists()
                and "yok: governance/*-RESUME.md" in r1[1], f"rc={r[0]} out={r[1][-300:]!r}")

        # R2 salt-okunur dizin (iç içe): dış ve iç dizin salt-okunur, içte dosya
        p2 = proje("ro_dizin")
        dis = p2 / ".tmp" / "ro_dis"
        ic = dis / "ic"
        yaz(ic / "a.txt")
        yaz(dis / "b.txt")
        for d in (ic, dis):  # önce iç, sonra dış (dış salt-okunurken iç değiştirilemez — POSIX)
            os.chmod(d, stat.S_IREAD | stat.S_IEXEC if os.name != "nt" else stat.S_IREAD)
        if os.name == "nt":
            ro_kurdu = bool(os.stat(dis).st_file_attributes & stat.FILE_ATTRIBUTE_READONLY)
        else:
            ro_kurdu = not (os.stat(dis).st_mode & stat.S_IWUSR)
        if not ro_kurdu:
            _dur("R2 salt-okunur dizin kurulamadi (chmod niteligi tutmadi)")
        kos(p2)
        r = kos(p2, "--sil")
        kontrol("R2 salt-okunur DIZIN (ic ice) → iskelet dahil silinir, KISMİ/hata yok",
                r[0] == 0 and not dis.exists() and "KISMİ" not in r[1] and "WinError" not in r[1],
                f"rc={r[0]} var={dis.exists()} out={r[1][-300:]!r}")
        if dis.exists():  # mutasyon kipinde kalıntı: KUM temizliği için yazma bitini geri ver
            for kok_d, dirs, _ in os.walk(dis):
                os.chmod(kok_d, stat.S_IREAD | stat.S_IWRITE | stat.S_IEXEC)
                for dd in dirs:
                    os.chmod(os.path.join(kok_d, dd), stat.S_IREAD | stat.S_IWRITE | stat.S_IEXEC)

        # T1-T2 KORU taraması
        bulunan = mod.koru_taramasi(REPO)
        eksik = mod.siniflanmamis(bulunan)
        kontrol("T1 KORU taramasi: SINIFLAMA'da karsiligi olmayan `.tmp` literali = 0",
                bool(bulunan) and not eksik, f"bulunan={len(bulunan)} eksik={eksik[:10]}")
        sc = KUM / "sentetik_core"
        yaz(sc / "scripts" / "x.py",
            'a = proj / ".tmp" / "yeni-durum.json"\nb = f"bkz .tmp/baska-iz.log"\n'
            'c = proj / ".tmp" / f".yeni_isaret_{sid}"\nd = {"node_modules", ".tmp", "core"}\n')
        b2 = {a for a, _ in mod.siniflanmamis(mod.koru_taramasi(sc))}
        kontrol("T2 tarayici iki yazimi + onek f-string'i GORUR, kume literali sahte ad URETMEZ",
                b2 == {"yeni-durum.json", "baska-iz.log", ".yeni_isaret_*"}, f"{b2}")

        # Z1/Z2 kalkansız gerçek komut
        pz = proje("gercek")
        yaz(pz / ".tmp" / "x.txt")
        rz = kos(pz, "--ozet", "--plan-yok", kalkan=False)
        kontrol("Z1 kalkansiz gercek komut `python core/scripts/gecici_temizlik.py --ozet` rc 0",
                rz[0] == 0 and "gecici_temizlik:" in rz[1], f"rc={rz[0]} {rz[2][-200:]!r}")
        rz0 = kos(pz, kalkan=False)
        rz2 = kos(pz, "--sil", kalkan=False)
        kontrol("Z2 kalkansiz gercek `python core/scripts/gecici_temizlik.py --sil` argv0 denetiminden "
                "gecer (rc 0, aday 0, dosya yerinde)",
                rz0[0] == 0 and rz2[0] == 0 and "SİLİNEN: 0" in rz2[1] and (pz / ".tmp" / "x.txt").exists(),
                f"rc={rz2[0]} out={rz2[1][-200:]!r} err={rz2[2][-200:]!r}")
        log = LOG.read_text(encoding="utf-8") if LOG.exists() else ""
        kontrol("Z0 kalkan.log BOS (kum disina yazma/silme denemesi yok)", log == "", log[:300])
    finally:
        sys.path.insert(0, str(REPO / "scripts"))
        import gecici_temizlik as gt  # gerçek (mutasyonsuz) bağ-güvenli silici
        hatalar: list[str] = []
        gt.kaldir(str(KUM), os.path.realpath(os.path.dirname(str(KUM))), hatalar)
        if hatalar:
            print(f"  [not] kum temizligi {len(hatalar)} hata: {hatalar[0]}")

    ok = sum(1 for _, k, _ in SONUC if k)
    etiket = f" [{' '.join(sorted(KIP))}]" if KIP else ""
    print(f"\ngecici_temizlik{etiket}: {ok}/{len(SONUC)} PASS")
    return 0 if ok == len(SONUC) else 1


if __name__ == "__main__":
    sys.exit(main())
