#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""team_setup.py — Geliştirici/proje kurulumu ve onarımı (ADR 0020; canlı-çekirdek modeli).

CORE içinde yaşar; hedef PROJE cwd'den veya --project ile alınır (D24: kökler
__file__-türetimli, sabit sürücü/klasör varsayımı YOK).

Yaptıkları:
  1. Python >= 3.10 + pip install (MCP requirements)
  2. CORE reposunda `core.hooksPath scripts/git-hooks` (D19 — pre-commit gate'leri)
  3. PROJE'de 4 JUNCTION kur/doğrula (admin gerektirmez, mklink /J; D25: tek tek rapor):
       core / .claude\\agents / .claude\\skills / .claude\\commands
  4. Eksik proje-lokal dosyaları template'ten tamamla (settings.json, hook_shim.py) +
     MEVCUT kopyaların şablon sapmasını raporla (D7 imzası; gözlem, exit kodunu değiştirmez)
     + `.gitignore` YÖNETİLEN BLOK: şablonda olup projede olmayan satırları dosyanın BAŞINDAKİ
       işaretli bloğa yazar; proje satırları bayt-eş ve bloktan sonra (Q365④; `--no-gitignore`)
  --tazele-shim / --tazele-precommit : sapmış kopyayı AÇIK onayla tazele (fark + yedek + sha)
  --tazele-settings : settings.json'a YALNIZ EKSİK şablon kancalarını ekle (ezmez; Q406)
  5. Claude Code plugin'leri (setup_plugins.py; non-fatal) + seed_memory (--no-seed ile atla)
  6. Smoke: statusline + MCP import
  --repair-junctions      : yalnız junction kur/onar + rapor (session_start'ın önerdiği komut)
  --provision-worktree [P]: D16 — worktree'ye junction'lar + izlenmeyen runtime dosyaları
                            (.conn_adt, conn/, settings.local.json → hardlink/kopya).
                            P OPSİYONEL: verilmezse içinde bulunulan worktree provizyonlanır.

WORKTREE YAŞAM DÖNGÜSÜ (2026-08-29 — kayıt #80):
  KANONİK KÖK = `<proje.parent>/.wt/<proje.adı>/<dal-etiketi>` (sürücü/klasör sabiti YOK, D24).
  ⭐ Kök her reponun DIŞINDADIR: repo kökünden `rglob`/`os.walk` yapan araçlar (statusline,
     validator'lar, behavior_manifest) worktree kopyalarına YAPISAL olarak ulaşamaz — aynı
     hata sınıfı (bayat kopya taranması) mekanik olarak imkânsızlaşır.
  --wt-ac DAL             : kanonik yolda worktree aç + provizyonla (çağıran PATH üretmez).
                            Dal yerelde VARSA mevcut dal açılır; yoksa tabandan yeni dal.
                            Mevcut dal origin/main'i içermiyorsa [UYARI] (bayat olabilir;
                            bloklamaz — yeni iş için yeni dal adı).
  --wt-taban REF          : --wt-ac yeni dal tabanı (TAM ref/tam SHA; varsayılan
                            refs/remotes/origin/main). --wt-denetim main'e karşı ölçer ⇒
                            main dışı tabandan açılan worktree denetimde ALARM verebilir.
  --wt-yolu DAL           : kanonik yolu yalnız BAS (script'ler için)
  --wt-denetim            : GÜN-SONU süpürgesi — kayıtsız yetim · İÇERİK karşılaştırmasıyla
                            main'e gitmemiş iş (`git cherry` yalnız ek sinyal; Issue #280)
                            · kirli ağaç · `gitdir`siz bayat metadata.
                            HİÇBİR ŞEY SİLMEZ; exit 1 = operatör müdahalesi gerek.
  --wt-kapat DAL|PATH     : kapat — silme sırası DAİMA junction-önce; denetim temiz değilse
                            `--zorla` ister; her adım tekrar-denemeli.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import time
from pathlib import Path

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

CORE_ROOT = Path(__file__).resolve().parent.parent          # D24
MIN_PY = (3, 10)
REQ_FILE = CORE_ROOT / "mcp_servers" / "sap_adt" / "requirements.txt"

OK, WARN, FAIL, INFO = "[ OK ]", "[WARN]", "[FAIL]", "[INFO]"


def say(lv: str, msg: str) -> None:
    print(f"{lv} {msg}")


def junction_hedefi(link: Path) -> Path | None:
    """Junction/symlink hedefini döndür; değilse None.
    Windows readlink '\\\\?\\' extended-length öneki döndürür — kıyas için soyulur
    (soyulmazsa sağlam junction 'YANLIŞ hedefe' sanılıp gereksiz yeniden kurulur)."""
    try:
        ham = str(os.readlink(link))
        if ham.startswith("\\\\?\\"):
            ham = ham[4:]
        return Path(ham)
    except (OSError, ValueError):
        return None


def _bag_kaldir(link: Path) -> None:
    """Bagi kaldir, HEDEFE DOKUNMA. Platform-guvenli (silme-matrisi kanitli).

    Windows junction = dizin reparse point => `rmdir` (icerige GIRMEZ).
    POSIX symlink   = dosya girdisi        => `unlink` (`rmdir` `NotADirectoryError` verir).
    Sira ONEMLI: once `is_symlink()` sorulur; Windows'ta junction `is_symlink()` False
    dondurur ve dogru sekilde `rmdir` dalina duser.
    """
    if link.is_symlink():
        link.unlink()
    else:
        link.rmdir()


def junction_kur(link: Path, hedef: Path) -> bool:
    """Windows: junction (`mklink /J`, admin gerektirmez) · POSIX: symlink. True=sağlam.

    ⚠ PLATFORM DALI (2026-08-29): eskiden `cmd /c mklink` KOSULSUZ cagriliyordu =>
    core POSIX'te (Linux gelistirici / konteyner / CI) kurulursa `FileNotFoundError: 'cmd'`.
    Bugune kadar zararsizdi cunku `team_setup.py` CI'da KOSMUYOR; ilk POSIX kurulumunda patlardi.
    Emsal desen ICAT EDILMEDI, repoda calisir halde duran iki kardesten alindi:
    `tests/fixtures/fs_docstd/run.py::_junction` (:213-222) ve
    `scripts/tests/guard_conformance.py::_core_link` (:59-70).
    Olculen sey her iki platformda AYNI: "<proje>/core baska bir agaca cozuluyor mu"
    (`os.readlink`/`resolve()`) — symlink bu olcum icin junction'in esdegeridir.
    """
    if link.exists() or link.is_symlink():   # kirik symlink `exists()` False dondurur
        mevcut = junction_hedefi(link)
        if mevcut and mevcut.resolve() == hedef.resolve():
            say(OK, f"junction sağlam: {link} → {hedef}")
            return True
        if mevcut:
            say(WARN, f"junction YANLIŞ hedefe: {link} → {mevcut}; yeniden kuruluyor")
            try:
                _bag_kaldir(link)  # linki kaldırır, HEDEFE DOKUNMAZ (silme-matrisi kanıtlı)
            except OSError as exc:
                # Aynı sınıf, Q30 (2026-08-27): Windows'ta dizin/bağ kaldırma dışarıdan
                # tutulan bir handle yüzünden ANLIK olarak WinError 5 verebilir. Eskiden
                # istisna main()'e kadar çıkıp kurulumun kalan adımlarını atlatıyordu.
                say(FAIL, f"junction kaldirilamadi: {link} — {type(exc).__name__}: {exc}")
                return False
        else:
            say(FAIL, f"{link} junction DEĞİL gerçek klasör — elle incele, DOKUNMADIM")
            return False
    link.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        r = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(hedef)],
                           capture_output=True, text=True)
        if r.returncode == 0:
            say(OK, f"junction kuruldu: {link} → {hedef}")
            return True
        say(FAIL, f"mklink başarısız: {(r.stderr or r.stdout).strip()}")
        return False
    try:
        os.symlink(str(hedef), str(link), target_is_directory=True)
    except OSError as exc:
        say(FAIL, f"symlink başarısız: {type(exc).__name__}: {exc}")
        return False
    say(OK, f"symlink kuruldu (POSIX): {link} → {hedef}")
    return True


def junctions(proje: Path, overlay_onayli: bool = False) -> bool:
    """4 junction + zorunlu `rules` kopyası (D25: her biri TEK TEK raporlanır — kopuk agents/skills
    SESSİZ semptom verir). Junction: core · .claude/agents · .claude/skills · .claude/commands.
    `.claude/rules` (L1b, 2026-07-10) 2026-09-12'den beri junction DEĞİL — aşağıdaki ZORUNLU
    OVERLAY ile gerçek dizindir ve ayrı bir `overlay .claude/rules` satırı basar (Q243/Q286).

    OVERLAY (opt-in, 2026-07-09): `claude-local/<tip>/*.md` varsa o tip için junction YERİNE
    gerçek dizin üretilir (core + proje override). Yoksa davranış aynen junction — mevcut
    projeler etkilenmez. Detay: utils/claude_overlay.py

    ⛔ ZORUNLU OVERLAY (2026-09-12, Q286): `rules` claude-local OLMASA DA daima gerçek dizindir
    (core/claude/rules + `CLAUDE.core.md` → `00-claude-core.md`). Junction'daki talimat
    dosyaları harness'ta "dış import" sayılıp YÜKLENMİYORDU (ölçüldü). Mevcut bir rules
    junction'ı bu çağrıda kaldırılıp kopyaya çevrilir (`--overlay-onayli` GEREKMEZ: junction'da
    ezilecek proje emeği yoktur). `provision_worktree` bu fonksiyonu çağırır ⇒ worktree'de de kopya.
    """
    import sys as _sys
    _sys.path.insert(0, str(CORE_ROOT / "scripts"))
    from utils import claude_overlay as ov  # type: ignore

    ok = junction_kur(proje / "core", CORE_ROOT)
    for tip in ov.TIPLER:
        # ⚠ TİP-BAŞINA YALITIM (2026-08-27, Q30): tek bir tipte fırlayan istisna eskiden
        # main()'e kadar çıkıyordu ⇒ döngünün KALAN tipleri + dosya_tamamla + hookspath_*
        # + _core_index_yenile HİÇ koşmuyordu. Ölçülmüş vaka: `materyalize`
        # `PermissionError [WinError 5]` verdi, `.claude/agents` boş kaldı ve kurulumun
        # geri kalan 5 adımı sessizce atlandı. Yalıtım SUSTURMAZ: FAIL satırı basılır ve
        # ok=False ile main() 1 döner.
        try:
            if ov.overlay_gerekli(proje, tip):
                basarili, mesaj = ov.materyalize(proje, CORE_ROOT, tip, onayli=overlay_onayli)
                print(f"  [{'OK' if basarili else 'FAIL'}] overlay .claude/{tip} — {mesaj}")
            else:
                basarili = junction_kur(proje / ".claude" / tip, CORE_ROOT / "claude" / tip)
        except Exception as exc:  # noqa: BLE001
            say(FAIL, f".claude/{tip} KURULAMADI — {type(exc).__name__}: {exc} "
                      f"(diger tipler denenmeye DEVAM ediyor; kurulum yine de BASARISIZ sayilir)")
            basarili = False
        ok = ok and basarili
    return ok


def _core_index_yenile(proje: Path) -> None:
    """`governance/CORE-INDEX.md`'i tazele — core/ junction'i Grep/Glob'a gorunmez oldugu
    icin metodolojinin TEK kokten-aranabilir giris noktasi budur (2026-07-09 denetimi)."""
    uretici = CORE_ROOT / "scripts" / "build_core_index.py"
    if not uretici.is_file():
        return
    r = subprocess.run([sys.executable, str(uretici)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace",
                       env=dict(os.environ, CLAUDE_PROJECT_DIR=str(proje)))
    print(f"  [{'OK' if r.returncode == 0 else 'FAIL'}] CORE-INDEX: "
          f"{(r.stdout or r.stderr).strip().splitlines()[-1] if (r.stdout or r.stderr).strip() else '?'}")


def _sha(yol: Path) -> str:
    return hashlib.sha256(yol.read_bytes()).hexdigest()


# Onaylı tazeleme yolu OLAN D7 çiftleri: proje-göreli kopya -> bayrak. Şablon yolu BURADA
# YAZILMAZ — `utils.drift_imzasi.D7_CIFTLERI`den okunur (Q245② tek kaynak; d7_drift_imzasi
# V27 tüketicide şablon yolu literalini yakalar — ölçüldü: ilk yazımda burada vardı, düştü).
# ⛔ `.claude/settings.json` BİLİNÇLİ OLARAK YOK (2026-10-03, F12b): projeye özgü ek
# `allow`/hook satırları meşrudur (ölçüldü: bir tüketicide şablonun sonuna eklenmiş 3 ek
# allow) — tam-dosya tazeleme onları silerdi. settings için yalnız `sablon_sapmasi` raporu.
TAZELENEBILIR = {
    "scripts/hook_shim.py": "--tazele-shim",
    "scripts/git-hooks/pre-commit": "--tazele-precommit",
}


def _d7_sablonu(rel_yerel: str) -> str | None:
    """`D7_CIFTLERI`den core-göreli şablon yolu (tek kaynak); okunamazsa None + FAIL satırı.

    ⛔ PR #321 inceleme (2026-10-03): import eskiden KORUMASIZDI — modül yüklenemezse
    `--tazele-*` ham traceback ile çıkıyordu; kardeş `sablon_sapmasi` aynı durumda
    "ÖLÇÜLEMEDİ" diyor. Artık aynı sözleşme: FAIL + ÖLÇÜLEMEDİ, hiçbir dosyaya YAZILMAZ.
    """
    try:
        sys.path.insert(0, str(CORE_ROOT / "scripts"))
        from utils.drift_imzasi import D7_CIFTLERI  # type: ignore
    except Exception as e:  # noqa: BLE001
        say(FAIL, f"{rel_yerel}: şablon yolu ÖLÇÜLEMEDİ — utils.drift_imzasi yüklenemedi "
                  f"({type(e).__name__}: {e}); tazeleme YAPILMADI, dosyaya DOKUNULMADI")
        return None
    for rel_y, rel_t, _ad, _yok, _sapma in D7_CIFTLERI:
        if rel_y == rel_yerel:
            return rel_t
    say(FAIL, f"{rel_yerel}: D7_CIFTLERI'nde çift YOK (tek kaynak) — tazeleme ÖLÇÜLEMEDİ, "
              f"dosyaya DOKUNULMADI")
    return None


def shim_tazele(proje: Path) -> bool:
    """`--tazele-shim` — `kopya_tazele`nin hook_shim çifti (geriye uyum sarmalayıcısı)."""
    return kopya_tazele(proje, "scripts/hook_shim.py")


def kopya_tazele(proje: Path, rel_yerel: str) -> bool:
    """Proje kopyasını şablondan TAZELE — AÇIK ONAYLA (`--tazele-shim` / `--tazele-precommit`).

    2026-10-03 (F12b): eskiden yalnız `hook_shim.py` için vardı (`shim_tazele`); pre-commit
    kopyası şablonun gerisinde kalınca onaylı bir tazeleme yolu YOKTU (D7 yalnız "sapmış"
    diyordu, operatör elle kopyalıyordu). Aynı güvenlik semantiği `TAZELENEBILIR` çiftlerine
    genelleştirildi; aşağıdaki gerekçe ve TERS YÖN uyarısı her çift için AYNEN geçerlidir.

    NİÇİN VAR (2026-08-22, kullanıcı kararı: "araç yazsın, rol değil"):
    prosedür *"META-İNFRA (hook_shim) = yalnız LİDER"* der; `infra_write_guard` ise
    *"muaf yalnız infra-expert"* der ⇒ **kesişim BOŞ, kimse meşru yazamıyordu.**
    `dosya_tamamla` idempotenttir ve mevcut dosyayı EZMEZ ⇒ sürüklenen bir shim'i
    tazeleyecek onaylı yol YOKTU. Bu fonksiyon o yolu açar; **rolü değiştirmez.**

    ⛔ VARSAYILAN DAVRANIŞ DEĞİŞMEZ: bayraksız koşumda bu fonksiyon HİÇ çağrılmaz,
    `dosya_tamamla` bugünkü gibi idempotent kalır ve hiçbir dosya ezilmez.

    ⚠⚠ TERS YÖN — ASIL TEHLİKE (ölçülmüş, 2026-08-22): proje kopyası şablondan
    **İLERİDE** olabilir. Tam bugün yaşandı: `infra_write_guard` projedeki shim'de
    kabloluydu, şablonda YOKTU ⇒ körlemesine tazeleme AKTİF BİR KORUMAYI **sessizce
    fail-open** yapardı. Bu yüzden tazeleme **farkı ekrana basmadan YAPILMAZ** ve
    proje-özel satırlar ADEDİYLE + gürültülü bir uyarıyla bildirilir. Aynı ders
    `claude_overlay` kapısında da kayıtlı (elle düzeltmeyi sessizce ezme).
    """
    rel_sablon = _d7_sablonu(rel_yerel)
    if rel_sablon is None:
        return False
    hedef = proje.joinpath(*rel_yerel.split("/"))
    kaynak = CORE_ROOT.joinpath(*rel_sablon.split("/"))
    ad = hedef.name
    if not kaynak.is_file():
        say(FAIL, f"şablon YOK: {kaynak} — tazeleme yapılamaz")
        return False
    if not hedef.is_file():
        say(WARN, f"{hedef} YOK — tazelenecek bir kopya yok; normal üretim yolu "
                  f"(dosya_tamamla) zaten oluşturur")
        return False

    onceki_sha, sablon_sha = _sha(hedef), _sha(kaynak)
    if onceki_sha == sablon_sha:
        say(OK, f"{ad} ZATEN şablonla aynı (sha256 {onceki_sha[:12]}) — "
                f"tazeleme gereksiz, dosyaya DOKUNULMADI")
        return True

    eski = hedef.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
    yeni = kaynak.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
    fark = list(difflib.unified_diff(yeni, eski, fromfile="ŞABLON (core)",
                                     tofile="PROJE kopyası", n=2))
    # `fromfile=ŞABLON`, `tofile=PROJE` ⇒ "+" = YALNIZ PROJEDE olan satır (proje İLERİDE),
    # "-" = yalnız şablonda olan satır (proje GERİDE). Yön okunmadan tazeleme YAPILMAZ.
    proje_ozel = [l for l in fark if l.startswith("+") and not l.startswith("+++")]
    sablon_ozel = [l for l in fark if l.startswith("-") and not l.startswith("---")]

    print(f"\n  --- {ad} FARK RAPORU (tazelemeden ÖNCE) ---")
    print(f"  şablon sha256 : {sablon_sha}")
    print(f"  proje   sha256: {onceki_sha}")
    for satir in fark:
        print("  " + satir.rstrip("\n"))
    print(f"  --- yalnız PROJEDE: {len(proje_ozel)} satır · "
          f"yalnız ŞABLONDA: {len(sablon_ozel)} satır ---")
    if not fark:
        say(INFO, f"{ad}: metin farkı YOK, yalnız BAYT farkı (satır sonu / BOM) — "
                  f"tazeleme baytları şablonla eşitler")
    if proje_ozel:
        say(WARN, f"⚠ TERS YÖN: proje kopyası şablondan İLERİDE görünüyor "
                  f"({len(proje_ozel)} satır YALNIZ projede). Tazeleme bu satırları "
                  f"SİLER. Ölçülmüş vaka: projede kablolu bir hook şablonda yoktu ⇒ "
                  f"körlemesine tazeleme aktif korumayı SESSİZCE fail-open yapardı. "
                  f"Devam ediliyor (bayrak AÇIK onaydır) ama önce yedek alınır.")

    # `with_name`: uzantısız `pre-commit` için de çalışır (hook_shim için ad AYNI kalır:
    # `hook_shim.py.yedek-<sha8>`). git hooksPath yalnız `pre-commit` ADLI dosyayı koşar.
    yedek = hedef.with_name(f"{hedef.name}.yedek-{onceki_sha[:8]}")
    shutil.copyfile(hedef, yedek)
    say(OK, f"yedek alındı: {yedek.name} (tazeleme GERİ ALINABİLİR)")

    shutil.copyfile(kaynak, hedef)
    sonraki_sha = _sha(hedef)
    if sonraki_sha != sablon_sha:
        say(FAIL, f"tazeleme DOĞRULANAMADI: sonuç sha256 {sonraki_sha[:12]} != "
                  f"şablon {sablon_sha[:12]}")
        return False
    say(OK, f"{ad} TAZELENDİ — doğrulandı: sonuç sha256 == şablon sha256 "
            f"({sonraki_sha[:12]})")
    return True


def settings_tazele(proje: Path) -> bool:
    """`--tazele-settings` — `.claude/settings.json`a YALNIZ EKSİK şablon kancalarını ekler (Q406).

    NEDEN: `settings.json` `TAZELENEBILIR`de BİLİNÇLİ OLARAK yok (F12b, 2026-10-03): tam-dosya
    tazeleme proje eklerini (ek `allow`, proje-özel kanca) silerdi. Ama bu, eski kurulumda
    EKSİK kalan bir şablon kancası (ör. 2026-08-01 öncesi kurulumda `recall_inject`) için de
    onarım yolu bırakmıyordu — `dosya_tamamla` var olan dosyayı ezmez, howto "elle birleştir"
    diyordu ve `ix_doctor` eksikliği ad vermeden WARN'lıyordu.
    ⛔ EZMEZ: hiçbir öğe silinmez/değiştirilmez; yalnız (olay, eşleyici, kanca) bağlantısı
    şablonda olup projede olmayan kanca eklenir (`utils.kanca_kablolari.eksikleri_ekle`).
    "Eşleyici farklı" bağlantı EKLENMEZ (karar kullanıcının). Ters yön (2026-08-22: projede
    kablolu kanca şablonda yoktu) bu yüzden zararsızdır — proje eki KORUNUR ve raporda görünür.
    Sıra: FARK RAPORU (önce) → yedek `settings.json.yedek-<sha8>` → yaz → doğrula (eksik 0 +
    eski bağlantıların TAMAMI yerinde + kanca dışı alanlar bayt-eş JSON) → doğrulanamazsa
    yedekten GERİ YÜKLE. Bayrak = açık onay (`--tazele-shim` ile aynı sözleşme).
    """
    try:
        sys.path.insert(0, str(CORE_ROOT / "scripts"))
        from utils import kanca_kablolari as KK  # type: ignore
    except Exception as e:  # noqa: BLE001
        say(FAIL, f"settings.json: kanca okuyucusu ÖLÇÜLEMEDİ — utils.kanca_kablolari yüklenemedi "
                  f"({type(e).__name__}: {e}); dosyaya DOKUNULMADI")
        return False
    hedef = proje / ".claude" / "settings.json"
    kaynak = CORE_ROOT / "claude" / "settings.template.json"
    if not hedef.is_file():
        say(WARN, f"{hedef} YOK — tazelenecek bir kopya yok; normal üretim yolu "
                  f"(python core/scripts/team_setup.py) şablondan üretir")
        return False
    try:
        ham = hedef.read_bytes()
        eski = json.loads(ham.decode("utf-8"))
        sablon = json.loads(kaynak.read_text(encoding="utf-8"))
        k = KK.kiyas(eski, sablon)
        yeni, eklenen = KK.eksikleri_ekle(eski, sablon)
    except Exception as e:  # noqa: BLE001
        say(FAIL, f"settings.json/şablon okunamadı ya da işlenemedi ({type(e).__name__}: {e}) — "
                  f"dosyaya DOKUNULMADI")
        return False

    print("\n  --- settings.json KANCA FARK RAPORU (tazelemeden ÖNCE) ---")
    print(f"  şablon: core/claude/settings.template.json · {k['sablon_sayisi']} bağlantı "
          f"({len(k['sablon_kanca'])} kanca)")
    for b in k["eksik"]:
        print(f"  + EKLENECEK      {KK.bicim(b)}")
    for b, p_eslik in k["eslesik_farki"]:
        print(f"  ~ DOKUNULMAYACAK {KK.bicim(b)} — projede eşleyici `{p_eslik or '-'}` (karar kullanıcının)")
    for b in k["kapsanan"]:
        print(f"  = KAPSANIYOR     {KK.bicim(b)} — projede birleşik eşleyiciyle ZATEN kablolu "
              f"(yeniden eklenmez: çift koşum olurdu)")
    for b, komut in k["bicim_farki"]:
        print(f"  ~ DOKUNULMAYACAK {KK.bicim(b)} — projede TANINMAYAN biçimde var: `{komut[:100]}` "
              f"(yeniden eklenmez: çift koşum olurdu; karar kullanıcının)")
    for b in k["ek"]:
        print(f"  = KORUNACAK      {KK.bicim(b)} (proje eki)")
    if KK.hepsi_kapali(eski):
        say(WARN, "settings.json `disableAllHooks: true` — eklenen kancalar da KOŞMAZ; anahtara "
                  "DOKUNULMADI (kullanıcı kararı)")
    if not eklenen:
        say(OK, "settings.json: eksik şablon kancası YOK — dosyaya DOKUNULMADI")
        return True

    onceki_sha = hashlib.sha256(ham).hexdigest()
    yedek = hedef.with_name(f"{hedef.name}.yedek-{onceki_sha[:8]}")
    shutil.copyfile(hedef, yedek)
    say(OK, f"yedek alındı: {yedek.name} (ekleme GERİ ALINABİLİR)")
    metin = json.dumps(yeni, indent=2, ensure_ascii=False) + "\n"
    if b"\r\n" in ham:
        metin = metin.replace("\n", "\r\n")
    hedef.write_bytes(metin.encode("utf-8"))

    try:
        okunan = json.loads(hedef.read_bytes().decode("utf-8"))
        kalan = KK.kiyas(okunan, sablon)["eksik"]
        from collections import Counter
        kayip = Counter(KK.baglantilar(eski)) - Counter(KK.baglantilar(okunan))
        dis_esit = ({a: v for a, v in okunan.items() if a != "hooks"}
                    == {a: v for a, v in eski.items() if a != "hooks"})
        hata = (f"eksik kaldı: {[KK.bicim(b) for b in kalan]}" if kalan else
                f"eski bağlantı KAYBOLDU: {[KK.bicim(b) for b in kayip]}" if kayip else
                "kanca dışı alanlar değişti" if not dis_esit else "")
    except Exception as e:  # noqa: BLE001
        hata = f"yazılan dosya okunamadı ({type(e).__name__}: {e})"
    if hata:
        shutil.copyfile(yedek, hedef)
        say(FAIL, f"settings.json tazelemesi DOĞRULANAMADI ({hata}) — yedekten GERİ YÜKLENDİ")
        return False
    say(OK, f"settings.json: {len(eklenen)} şablon kancası EKLENDİ — "
            + ", ".join(KK.bicim(b) for b in eklenen)
            + f" · proje eki {len(k['ek'])} korundu · doğrulandı (eksik 0, eski bağlantılar yerinde)")
    say(INFO, "davranış yüzeyi değişti: projede onaylı değişiklik olarak commit'le + "
              "python core/scripts/behavior_manifest.py generate; oturum içinde ConfigChange "
              "guard'ı uyarabilir (beklenen) — kancalar oturumu KAPAT-AÇ sonrası yüklenir; "
              "doğrula: python core/scripts/ix_doctor.py --layer 4")
    return True


def dosya_tamamla(proje: Path) -> None:
    """Eksik proje-lokal dosyaları template'ten üret (idempotent — var olanı EZMEZ).

    ⛔ BU FONKSİYON DEĞİŞMEDİ (2026-08-22): tazeleme AYRI ve OPT-IN bir yoldur
    (`shim_tazele` + `--tazele-shim`). Buraya "farklıysa ez" eklemek, kurulumun
    rutin bir adımını sessiz bir ezme aracına çevirirdi.
    """
    tpl = CORE_ROOT / "claude"
    hedefler = [
        (proje / ".claude" / "settings.json", tpl / "settings.template.json"),
        (proje / "scripts" / "hook_shim.py",  tpl / "hook_shim.template.py"),
    ]
    for hedef, kaynak in hedefler:
        if hedef.exists():
            say(OK, f"mevcut: {hedef.name} (drift denetimi: session_start D7)")
        else:
            hedef.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(kaynak, hedef)
            say(OK, f"template'ten üretildi: {hedef}")

    # `.claude/active_package` — hook'ların BİRİNCİL kaynağı (statusline · pre_compact ·
    # session_start; `project.yaml` yalnız fallback'tir). Şablondan GELMEZ, `project.yaml`'dan
    # TÜRETİLİR. Eksikse `aktif_paket_drift` alarmı doğar ve hook'lar yanlış pakete yönlendirir
    # (ölçüldü 2026-09-17, taze klonlu ikinci makine: dosya hiç yaratılmamıştı).
    # ⛔ VAR OLANI EZMEZ — bu dosya ile `project.yaml` ayrışabilir ve hangisinin taze olduğunu
    # kurulum betiği bilemez; drift'i ölçmek AYRI bir iştir (git log + RESUME karşılaştırması).
    ap = proje / ".claude" / "active_package"
    if ap.exists():
        say(OK, f"mevcut: active_package = {ap.read_text(encoding='utf-8').strip()[:40]}")
    else:
        deger = ""
        py = proje / "project.yaml"
        if py.exists():
            try:
                sys.path.insert(0, str(CORE_ROOT / "scripts"))
                from utils.project_config import _yaml_lite  # type: ignore
                deger = str(_yaml_lite(str(py)).get("active_package") or "").strip()
            except Exception as e:                       # noqa: BLE001
                say(WARN, f"project.yaml okunamadı ({type(e).__name__}) — active_package atlandı")
        if deger:
            ap.parent.mkdir(parents=True, exist_ok=True)
            ap.write_text(deger + chr(10), encoding="utf-8")
            say(OK, f"project.yaml'dan türetildi: .claude/active_package = {deger}")
        else:
            # ÖLÇÜLEMEDİ ≠ TEMİZ: sessizce geçme, operatör bilsin.
            say(WARN, "active_package YAZILAMADI — project.yaml'da `active_package:` yok; "
                      "paket belirlenince elle yaz (.claude/active_package + project.yaml birlikte)")


# ── .gitignore YÖNETİLEN BLOK (Q365④, 2026-10-12) ───────────────────────────────────
# NEDEN VAR (ölçüldü 2026-10-12, iki tüketici proje): `.gitignore` `init_project` tarafından
# BİR KEZ yazılır ve sonra bayatlar. Q241 (2026-09-02) şablonu `conn/` altını topyekûn kilitledi
# (`conn/*` + açık negasyonlar); Q241'den ÖNCE kurulmuş iki projede `git check-ignore --no-index`
# `conn/.gmail_app_password` · `conn/mail_list.txt` · `conn/<SYS>.conn_adt` için rc=1 verdi —
# yani sır dosyaları commit'e AÇIK. Kökte sır içeren arşiv vakasını kapatan `/*.zip` de yoktu.
# `check_core_not_committed` yalnız `.conn_adt`/core kilidine bakar, `conn/*`ye bakmaz.
# ⛔ BLOK DOSYANIN BAŞINDADIR; projenin kendi satırları bloktan SONRA, sırası ve baytı DEĞİŞMEDEN
#    durur — hiçbir proje satırı yeniden yazılmaz/taşınmaz. Gerekçe gitignore kuralıdır (aynı
#    dosyada SON eşleşen satır kazanır): (1) bir yolu herhangi bir proje satırı eşliyorsa ve yolun
#    üst dizini blok tarafından dışlanmıyorsa karar proje bölümündedir ⇒ öncekiyle aynı (üst dizin
#    dışlanırsa SINIR ②: yol IGNORE olur); (2) hiçbir proje satırı eşlemiyorsa karar bloktan gelir
#    ⇒ yol yalnız IGNORE'a geçebilir; (3) blok bir dizini dışlarsa altı gizlenir ⇒ yine yalnız
#    sıkılaştırma. Blok projenin gizlediği hiçbir yolu AÇAMAZ — iddia ölçüme değil KURALA dayanır.
#    (PR #326 iki bug-gate turu: önceki tasarım bloğu SONA koyup etkiyi geçici bir repoda temsil
#    yollarıyla ÖLÇÜYOR, gerekirse proje negasyonunu bloğun sonuna yeniden yazıyordu; iki tur üst
#    üste sessiz gevşetme bulundu — negasyonu taşımak projenin sonraki satırlarının gizlediği yolu
#    açıyordu, temsil yolu kendi desenine üye değildi, ölçüm global git config'ine bağlıydı.
#    Kök neden karmaşaydı; ölçüm düzeneği bütünüyle KALDIRILDI.)
# ⛔ ÇERÇEVE (SINIR d · KAPSAM ③): yukarıdaki değişmez projenin KENDİ satırlarına (blok çıkarılmış dosya)
#    göre tanımlıdır, dosyanın O ANKİ hâline göre DEĞİL. Eski blok başta değilse (ortada/sonda —
#    önceki tasarımın çıktısı ya da kullanıcı bloğun ÜSTÜNE yazmış) bloğun ÜSTÜNDEKİ bir proje
#    negasyonu (`!conn/x.env`) bugün blokça ezilir; blok başa taşınınca proje satırı sonra gelir ve
#    KAZANIR ⇒ yol açılır. Aynı şekilde şablondan çıkarılan bir satır, yalnız eski bloğun gizlediği
#    (hiçbir proje satırının eşlemediği) yolu açar. Davranış BİLEREK değişmez: ikisinde de kararı
#    projenin kendi açık satırı (ya da satır yokluğu) verir. Görünürlük: izlenmeyen dosya ise
#    "GÖRÜNÜR" WARN'ı eski blok VARSA bu nedeni de söyler. Fixture: S3 · S4.
# ⛔ Gövde = şablonun etkin satırları (şablon sırasıyla) − projede BİREBİR bulunanlar (satır sonu
#    hariç tam metin). Birebir aynı desen proje bölümünde zaten SONRA geldiği için çıkarılması
#    hiçbir yolun kararını değiştirmez. Gövde boşsa blok yazılmaz (varsa kaldırılır).
# ⛔ UTF-8 BOM dosyanın başında KALIR, blok onun arkasına yazılır — git BOM'u yalnız dosya başında
#    atlar; ortaya düşen BOM projenin ilk satırını başka bir desene çevirir (ölçüldü).
# ⛔ Satır sonu korunur (CRLF/LF; `read_text`+`write_text` YOK — bayt düzeyinde).
# ⛔ Şablonun TEK KAYNAĞI `init_project.GITIGNORE` (AST ile okunur, import yan etkisi yok —
#    `utils.mcp_import_denetimi`nin `MCP_JSON` emsali). Kopya liste AÇILMAZ.
GI_BAS = "# >>> IX-CORE GITIGNORE BLOK (team_setup yonetir; elle duzenleme — kaynak: core/scripts/init_project.py GITIGNORE) >>>"
GI_SON = "# <<< IX-CORE GITIGNORE BLOK <<<"
# KAPSAM BEYANI — her koşumda basılır (en kritik an "değişiklik yok" anıdır).
GI_KAPSAM = (".gitignore blok KAPSAMI — GARANTİ (kurala dayalı, ölçüm değil): blok dosyanın BAŞINDA, "
             "proje satırları bayt-eş ve sonra ⇒ bir proje satırının eşlediği yolun kararı, üst "
             "dizini blok tarafından dışlanmadıkça değişmez; blok projenin KENDİ satırlarının gizlediği "
             "yolu AÇAMAZ, yalnız sıkılaştırır; proje negasyonu sır yolunu açıyorsa blok onu kapatmaz. "
             "ÖLÇÜLMEYEN/SINIR: ① bloktaki "
             "şablon negasyonu (`!conn/README.md` …) `.git/info/exclude` ya da global `core.excludesFile` "
             "ile gizlenen yolu açabilir (yalnız MEVCUT izlenmeyen dosyalar yazım öncesi/sonrası "
             "ölçülür) ② projenin `!x` satırı bloğun dışladığı bir dizinin altındaysa git onu yeniden "
             "dahil EDEMEZ (yol IGNORE olur) ③ garanti dosyanın O ANKİ hâline göre DEĞİL: eski blok "
             "başta değilse ÜSTÜNDEKİ proje negasyonu blok başa taşınınca kazanır ve yolu açar; şablondan "
             "çıkarılan satır yalnız eski bloğun gizlediği yolu açar (projenin kendi kararı)")


def gitignore_sablonu() -> str | None:
    """`init_project.GITIGNORE` metni (AST, import yok); okunamazsa None."""
    import ast
    try:
        agac = ast.parse((CORE_ROOT / "scripts" / "init_project.py").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None
    for d in agac.body:
        if (isinstance(d, ast.Assign) and any(isinstance(h, ast.Name) and h.id == "GITIGNORE"
                                              for h in d.targets)
                and isinstance(d.value, ast.Constant) and isinstance(d.value.value, str)):
            return d.value.value
    return None


def gitignore_blok_hesapla(mevcut: str, sablon: str,
                           source_root: str | None) -> tuple[str | None, list[str], str]:
    """(yeni metin | None, bloktaki satırlar, not). Projeye YAZMAZ.

    yeni metin None ⇒ yazılacak bir şey yok (güncel) YA DA blok işaretleri bozuk (not'ta
    `BOZUK`; çağıran WARN'a çevirir). Proje satırları = işaretler arası HARİÇ her satır,
    bayt-eş ve aynı sırada bloğun ARKASINA konur."""
    bom = "\ufeff" if mevcut.startswith("\ufeff") else ""
    satirlar = mevcut[len(bom):].splitlines(keepends=True)
    eol = "\r\n" if "\r\n" in mevcut else "\n"
    bas = [i for i, s in enumerate(satirlar) if s.rstrip("\r\n") == GI_BAS]
    son = [i for i, s in enumerate(satirlar) if s.rstrip("\r\n") == GI_SON]
    if (len(bas), len(son)) not in ((0, 0), (1, 1)) or (bas and son[0] < bas[0]):
        return None, [], (f"blok işaretleri BOZUK (başlangıç {len(bas)} · bitiş {len(son)}) — "
                          f"hiçbir şey yazılmadı; işaret satırlarını elle düzelt")
    proje = satirlar if not bas else satirlar[:bas[0]] + satirlar[son[0] + 1:]
    var = {s.rstrip("\r\n") for s in proje}
    blok: list[str] = []
    notlar: list[str] = []
    for ham in sablon.splitlines():
        if not ham.strip() or ham.startswith("#"):
            continue
        if "{source_root}" in ham:
            if not source_root:
                notlar.append(f"`{ham}` atlandı (project.yaml source_root yok)")
                continue
            ham = ham.replace("{source_root}", source_root)
        if ham not in var:
            blok.append(ham)
    govde = "".join(s + eol for s in (GI_BAS, *blok, GI_SON)) if blok else ""
    yeni = bom + govde + "".join(proje)
    return (None if yeni == mevcut else yeni), blok, "; ".join(notlar)


def _gorunen_izlenmeyenler(proje: Path) -> set[str] | None:
    try:
        r = subprocess.run(["git", "-C", str(proje), "ls-files", "-o", "--exclude-standard", "-z"],
                           capture_output=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    return {p.decode("utf-8", "replace") for p in r.stdout.split(b"\0") if p}


def gitignore_senkron(proje: Path) -> bool:
    """Proje `.gitignore`'unun BAŞINDAKİ yönetilen bloğu şablonla hizala. Dönüş: yazıldı mı.

    GÖZLEM + SIKILAŞTIRMA: çıkış kodunu DEĞİŞTİRMEZ; okunamayan/bozuk durumda YAZMAZ (WARN);
    yazılamayan dosyada (OSError) WARN + geçici dosya silinir + False — istisna dışarı yayılmaz.
    Her koşumda KAPSAM satırını basar (ne garanti edilir, ne ölçülmez)."""
    try:
        return _gitignore_senkron(proje)
    finally:
        say(INFO, GI_KAPSAM)


def _gitignore_senkron(proje: Path) -> bool:
    gi = proje / ".gitignore"
    git_var = (proje / ".git").exists()
    if not gi.exists() and not git_var:
        say(INFO, ".gitignore yönetilen blok atlandı — proje git reposu değil ve .gitignore yok")
        return False
    sablon = gitignore_sablonu()
    if sablon is None:
        say(WARN, ".gitignore yönetilen blok ÖLÇÜLEMEDİ — init_project.GITIGNORE okunamadı "
                  "(temiz demek DEĞİL)")
        return False
    try:
        ham = gi.read_bytes() if gi.exists() else b""
        mevcut = ham.decode("utf-8")
    except Exception as e:  # noqa: BLE001
        say(WARN, f".gitignore okunamadı ({type(e).__name__}) — yönetilen blok YAZILMADI")
        return False
    sr = None
    try:
        sys.path.insert(0, str(CORE_ROOT / "scripts"))
        from utils.project_config import _yaml_lite  # type: ignore
        py = proje / "project.yaml"
        if py.exists():
            sr = str(_yaml_lite(str(py)).get("source_root") or "").strip() or None
    except Exception:  # noqa: BLE001
        sr = None
    yeni, blok, notlar = gitignore_blok_hesapla(mevcut, sablon, sr)
    eski_blok = any(s.rstrip("\r") == GI_BAS for s in mevcut.lstrip("﻿").split("\n"))
    ek = f" ({notlar})" if notlar else ""
    if yeni is None:
        if "BOZUK" in notlar:
            say(WARN, f".gitignore yönetilen blok: {notlar}")
        elif blok:
            say(OK, f".gitignore yönetilen blok güncel — blokta {len(blok)} satır, değişiklik yok{ek}")
        else:
            say(OK, f".gitignore şablonla hizalı — eksik satır yok{ek}")
        return False
    once = _gorunen_izlenmeyenler(proje) if git_var else None
    # YAZMA YOLU KORUNUR (PR #326 bug-gate 3. tur): salt-okunur `.gitignore` (Windows: os.replace
    # PermissionError) ya da yazılamayan dizin `main`'i çökertip sonraki kablolama adımlarını
    # (hookspath · sablon_sapmasi · CORE-INDEX) düşürüyordu ve `.gitignore.ix-tmp` arkada kalıyordu.
    # os.replace atomiktir ⇒ hata yolunda `.gitignore` DEĞİŞMEMİŞTİR; geçici dosya silinir.
    gecici = gi.with_name(".gitignore.ix-tmp")
    try:
        gecici.write_bytes(yeni.encode("utf-8"))
        os.replace(gecici, gi)
    except OSError as e:
        kalan = ""
        try:
            gecici.unlink(missing_ok=True)
        except OSError:
            kalan = f" · geçici dosya SİLİNEMEDİ: {gecici}"
        say(WARN, f".gitignore YAZILAMADI ({type(e).__name__}: {e}) — yönetilen blok UYGULANMADI, "
                  f"dosya değişmedi{kalan}; izni düzelt ya da `--no-gitignore`")
        return False
    say(OK, f".gitignore yönetilen blok dosyanın BAŞINA yazıldı — {len(blok)} satır (proje satırları "
            f"bayt-eş, sırası değişmedi): "
            + (" · ".join(blok) if blok else "(blok kaldırıldı — projede tüm şablon satırları var)") + ek)
    sonra = _gorunen_izlenmeyenler(proje) if git_var else None
    if git_var and (once is None or sonra is None):
        say(WARN, "izlenmeyen dosya görünürlüğü ÖLÇÜLEMEDİ (`git ls-files -o` koşmadı) — "
                  "yeni gizlenen/açılan dosya listesi YOK, temiz demek DEĞİL")
    elif once is not None and sonra is not None:
        gizlenen, acilan = sorted(once - sonra), sorted(sonra - once)
        if gizlenen:
            say(WARN, f"blok sonrası artık IGNORE edilen izlenmeyen dosya ({len(gizlenen)}): "
                      + ", ".join(gizlenen[:5]) + (" …" if len(gizlenen) > 5 else "")
                      + " — commit'lenmesi gerekiyorsa `git add -f`")
        if acilan:
            # Olası nedenler (SINIR ① ve d); hangisi olduğu ÖLÇÜLMEZ (ölçüm düzeneği yok) —
            # ama (d) yalnız dosyada ESKİ blok varken mümkündür, o yüzden metin ona göre kurulur.
            # (d)'nin iki alt nedeni BAĞIMSIZDIR: (1a) yalnız eski blok başta DEĞİLKEN doğar,
            # (1b) blok başta dururken de doğar ⇒ metin (1b)'yi (1a)'nın öncülüne BAĞLAMAZ.
            neden = ("bloktaki şablon negasyonu `.git/info/exclude` ya da global excludesFile "
                     "(daha düşük öncelikli kaynak) ile gizlenen yolu açtı")
            if eski_blok:
                neden = ("olası nedenler — (1a) eski blok dosyanın başında DEĞİLSE: üstündeki "
                         "proje negasyonu (`!x`) artık blokça ezilmiyor (SINIR d) · (1b) eski "
                         "blokta olup şablondan çıkarılan satırın gizlediği yol artık gizlenmiyor "
                         "(projenin kendi kararı, SINIR d) · (2) " + neden)
            say(WARN, f"blok sonrası GÖRÜNÜR olan izlenmeyen dosya ({len(acilan)}): "
                      + ", ".join(acilan[:5]) + (" …" if len(acilan) > 5 else "")
                      + f" — {neden}; commit'lenmemesi gerekiyorsa incele")
    return True


def sablon_sapmasi(proje: Path) -> int:
    """F12a (2026-10-03): mevcut proje kopyaları şablondan SAPMIŞ mı — kurulum ANINDA söyle.

    NEDEN: `dosya_tamamla` var olan dosyaya `[ OK ] mevcut` basıp geçiyordu; kum projede
    `settings.json`'a çekirdekten kaldırılmış bir hook eklenince bile `team_setup TAMAM` +
    exit 0 çıkıyordu, sapma ancak SONRAKİ oturumda `session_start` D7'de görünüyordu.

    ⛔ YENİ KIYAS İCAT EDİLMEZ: çift listesi `D7_CIFTLERI`, hüküm `anlamli_imza` (D7'nin
    TEK KAYNAĞI, `utils/drift_imzasi.py`). Yön/adet açıklaması `ayrisma`dan gelir.
    ⛔ GÖZLEMDİR, GATE DEĞİL (ADR 0019): çıkış kodunu DEĞİŞTİRMEZ, hiçbir dosyaya YAZMAZ.
    Dönüş = WARN sayısı (yalnız test/rapor için; `main` kullanmaz).

    YÖN AYRIMI (lider kararı 2026-10-03 — uyarı körlüğü):
      · `settings.json`: yalnız-ŞABLONDA öğe > 0 ⇒ WARN (proje GERİDE). Yalnız-PROJEDE öğelerin
        TAMAMI `permissions.allow` eki ve şablonun her öğesi kapsanıyorsa ⇒ INFO (ölçüldü: bir
        tüketicide 3 ek `allow` vardı — her koşumda WARN basmak gerçek sapmayı gömerdi).
        Allow DIŞI her yalnız-projede öğe (`hooks.*` · `disableAllHooks` · `env.*` ·
        `defaultMode` · `deny`/`ask`) ⇒ WARN, adediyle (PR #321 inceleme, 2026-10-03).
        ⚠ Bu ayrım YALNIZ bu satır içindir; `session_start` D7 hükmü (her imza farkı =
        SAPMIŞ) DEĞİŞMEDİ.
      · `hook_shim.py` · `pre-commit`: HER fark WARN — proje İLERİDE de olabilir (TERS YÖN:
        körlemesine tazeleme aktif korumayı sessizce fail-open yapar), önerilen komut fark
        basan + yedek alan `--tazele-*` yoludur.
    """
    try:
        sys.path.insert(0, str(CORE_ROOT / "scripts"))
        from utils.drift_imzasi import (D7_CIFTLERI, anlamli_imza, ayrisma,  # type: ignore
                                        OKUNAMADI, ALLOW_ONEKI)
    except Exception as e:  # noqa: BLE001
        say(WARN, f"şablon kıyası ÖLÇÜLEMEDİ — utils.drift_imzasi yüklenemedi "
                  f"({type(e).__name__}: {e}); proje kopyalarının şablon sapması BU KOŞUMDA "
                  f"bilinmiyor (temiz demek DEĞİL). session_start D7 oturum açılışında ölçer.")
        return 1

    def _ornek(liste: list[str]) -> str:
        return " | ".join(s[:90] for s in liste[:3]) + (" | …" if len(liste) > 3 else "")

    sayac = {"eş": 0, "ek": 0, "sapmış": 0, "yok": 0, "ölçülemedi": 0}
    for rel_y, rel_t, ad, _yok, sapma_onarim in D7_CIFTLERI:
        yerel = proje.joinpath(*rel_y.split("/"))
        sablon = CORE_ROOT.joinpath(*rel_t.split("/"))
        if not yerel.exists():
            sayac["yok"] += 1          # YOK onarımı dosya_tamamla / hookspath_proje satırında
            continue
        if not sablon.is_file():
            sayac["ölçülemedi"] += 1
            say(WARN, f"{ad}: şablon YOK (core/{rel_t}) — sapma ÖLÇÜLEMEDİ (temiz demek DEĞİL)")
            continue
        y, t = anlamli_imza(yerel), anlamli_imza(sablon)
        if OKUNAMADI in (y, t):
            sayac["ölçülemedi"] += 1
            say(WARN, f"{ad}: imza çıkarılamadı (bozuk/okunamaz) — sapma ÖLÇÜLEMEDİ")
            continue
        if y == t:
            sayac["eş"] += 1
            continue
        ayr = ayrisma(yerel, sablon)
        proje_ozel, sablon_ozel = ayr if ayr is not None else ([], [])
        birim = "öğe" if yerel.suffix == ".json" else "satır"
        yon = (f"yalnız PROJEDE {len(proje_ozel)} {birim} · yalnız ŞABLONDA "
               f"{len(sablon_ozel)} {birim}" if ayr is not None else "yön ÖLÇÜLEMEDİ")
        if ayr is not None and not proje_ozel and not sablon_ozel:
            yon = "öğeler aynı, yalnız SIRA farklı"
        if rel_y in TAZELENEBILIR:
            komut = (f"önce farkı gör + yedekli tazele: python core/scripts/team_setup.py "
                     f"{TAZELENEBILIR[rel_y]} (proje İLERİDE olabilir — fark raporunu oku)")
        elif rel_y == ".claude/settings.json":
            # Q406 F3: onarım metni TEK KAYNAKTA (`D7_CIFTLERI` settings çifti — eksik kanca →
            # --tazele-settings, diğer farklar → git diff + elle birleştir); burada kopyalanmaz.
            komut = sapma_onarim
        else:
            komut = (f"{sapma_onarim} · fark: git diff --no-index core/{rel_t} {rel_y} "
                     f"(otomatik tazeleme YOK — proje ekleri meşru)")
        # INFO YALNIZ settings çiftinde ve yalnız-projede öğelerin TAMAMI `permissions.allow`
        # EKİYSE (PR #321 inceleme, kullanıcı kararı 2026-10-03): `disableAllHooks`, `hooks.*`
        # (ör. çekirdekten kaldırılmış bir hook'un geri eklenmesi), `env.*`, `defaultMode`,
        # `deny`/`ask` davranış DEĞİŞTİRİR ⇒ WARN. İlk sürümde her yalnız-ek INFO'ydu.
        allow_disi = [o for o in proje_ozel if not o.startswith(ALLOW_ONEKI)]
        if (rel_y == ".claude/settings.json" and ayr is not None and proje_ozel
                and not sablon_ozel and not allow_disi):
            sayac["ek"] += 1
            say(INFO, f"{ad}: {len(proje_ozel)} proje eki (yalnız permissions.allow), şablonun "
                      f"tüm öğeleri kapsanıyor (D7 imzası {y} ≠ {t}; ekler: {_ornek(proje_ozel)})")
            continue
        if rel_y == ".claude/settings.json" and allow_disi:
            yon += f" · yalnız-projede öğelerin {len(allow_disi)}'i permissions.allow DIŞI"
        sayac["sapmış"] += 1
        say(WARN, f"{ad} şablondan SAPMIŞ (D7 imzası {y} ≠ {t}; {yon}) — {komut}")
        if sablon_ozel:
            print(f"        yalnız şablonda: {_ornek(sablon_ozel)}")
        if allow_disi and rel_y == ".claude/settings.json":
            print(f"        allow DIŞI    : {_ornek(allow_disi)}")
        elif proje_ozel:
            print(f"        yalnız projede : {_ornek(proje_ozel)}")
    # KAPSAM BEYANI (her koşumda — en kritik an sıfır-bulgu anıdır)
    say(INFO, f"şablon kıyası (D7_CIFTLERI, {len(D7_CIFTLERI)} çift): "
              f"{sayac['eş']} eş · {sayac['ek']} yalnız-proje-eki · {sayac['sapmış']} sapmış · "
              f"{sayac['yok']} yok · {sayac['ölçülemedi']} ölçülemedi. BAKILMAYAN: "
              f".claude/active_package (şablonsuz) · .claude/rules|agents (overlay kapısı) · "
              f"CLAUDE.md yasak damgası (check_kesin_yasaklar)")
    return sayac["sapmış"] + sayac["ölçülemedi"]


def hookspath_core() -> None:
    """D19: core reposunda versiyonlanan git-hook'ları etkinleştir."""
    gh = CORE_ROOT / "scripts" / "git-hooks"
    if not gh.is_dir():
        say(WARN, "core scripts/git-hooks henüz yok (B11) — hooksPath atlandı")
        return
    r = subprocess.run(["git", "-C", str(CORE_ROOT), "config",
                        "core.hooksPath", "scripts/git-hooks"], capture_output=True, text=True)
    say(OK if r.returncode == 0 else FAIL, f"core.hooksPath=scripts/git-hooks ({CORE_ROOT})")


def _precommit_yok_onarimi() -> str:
    """pre-commit YOK onarım metni — TEK KAYNAK `utils.drift_imzasi.D7_CIFTLERI` (Q303).

    ⛔ Burada eskiden "init_project --force ile üret" yazıyordu (2026-09-13 ölçümü, kum
    projede): `--force` üretilen HER dosyayı ezer — CLAUDE.md · README.md · project.yaml ·
    governance/infra-findings.md dahil (proje-özel içerik 4/4 dosyada gitti). Tek eksik
    dosya için doğru yol D7'nin çift başına onarım metnidir (şablondan KOPYALA → bu
    kurulumu yeniden koş); aynı metni `session_start` ile `ix_doctor` de basar. Literal
    KOPYALANMAZ: kopya-tanım iki kapıyı ayrıştırır (Q212/Q245② sınıfı).
    """
    import sys as _sys
    _sys.path.insert(0, str(CORE_ROOT / "scripts"))
    from utils.drift_imzasi import D7_CIFTLERI  # type: ignore
    for rel_yerel, _sablon, _ad, yok_onarim, _sapma in D7_CIFTLERI:
        if rel_yerel == "scripts/git-hooks/pre-commit":
            return yok_onarim
    # Çift listeden çıkarılırsa GÜRÜLTÜLÜ dur: sessiz boş metin operatörü onarımsız bırakır.
    raise RuntimeError("D7_CIFTLERI'nde scripts/git-hooks/pre-commit çifti yok (Q303 tek kaynağı)")


def hookspath_proje(proje: Path) -> None:
    """PROJE reposunda pre-commit gate'ini kabla (2026-07-10 template provası).

    `init_project` `scripts/git-hooks/pre-commit`i üretir; ama `core.hooksPath` set
    edilmezse git onu ASLA çalıştırmaz — dosya var, gate yok. TD'de bu boşluk aylarca
    açık kaldı ve pre-commit elle kuruldu. Kod ≠ kablolama.
    """
    hook = proje / "scripts" / "git-hooks" / "pre-commit"
    if not (proje / ".git").exists():
        say(WARN, "proje git reposu değil — pre-commit kablolaması atlandı (repo_mode=none)")
        return
    if not hook.is_file():
        say(WARN, f"proje scripts/git-hooks/pre-commit yok — {_precommit_yok_onarimi()}")
        return
    try:
        os.chmod(hook, os.stat(hook).st_mode | 0o111)  # POSIX'te çalıştırılabilir olmalı
    except OSError:
        pass
    r = subprocess.run(["git", "-C", str(proje), "config",
                        "core.hooksPath", "scripts/git-hooks"], capture_output=True, text=True)
    say(OK if r.returncode == 0 else FAIL, f"proje core.hooksPath=scripts/git-hooks ({proje})")


# Provizyonun ana projeden worktree'ye TASIDIGI dosyalar/dizinler — TEK KAYNAK: hem
# `provision_worktree` (uretir) hem `_provizyon_siniflayici` (`--wt-denetim` ③'te tanir)
# bunu okur (Q334). Listeye eklenen yol denetimde de OTOMATIK taninir.
PROVIZYON_DOSYALARI = (".conn_adt", ".claude/settings.local.json")
PROVIZYON_DIZINLERI = ("conn",)


def provision_worktree(worktree: Path, proje: Path) -> bool:
    """D16: worktree'de junction'lar + git'in getirmediği runtime dosyaları."""
    say(INFO, f"worktree provizyonu: {worktree} (ana proje: {proje})")
    ok = junctions(worktree)
    for rel in PROVIZYON_DOSYALARI:
        src, dst = proje / rel, worktree / rel
        if not src.exists():
            say(WARN, f"kaynakta yok, atlandı: {rel}")
            continue
        if dst.exists():
            say(OK, f"zaten var: {rel}")
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(src, dst)  # hardlink: aynı volume, admin istemez
            say(OK, f"hardlink: {rel}")
        except OSError:
            shutil.copyfile(src, dst)
            say(OK, f"kopya (hardlink olmadı): {rel}")
    for rel in PROVIZYON_DIZINLERI:
        src_d, dst_d = proje / rel, worktree / rel
        if src_d.is_dir() and not dst_d.exists():
            shutil.copytree(src_d, dst_d)
            say(OK, f"{rel}/ kopyalandı")
    return ok


# ===========================================================================
# WORKTREE YASAM DONGUSU (2026-08-29) — kanonik kok · gun-sonu denetimi · kapatma
# ---------------------------------------------------------------------------
# NEDEN: `--provision-worktree PATH` worktree'yi PROVIZYONLAR ama NEREDE acilacagini
# SOYLEMEZ. Yol her oturumda yeniden icat edildi; temizlik kimsenin gorevi degildi.
# Olculdu 2026-08-28: tek makinede DORT artik worktree, DORT farkli adlandirma
# (`<proje>/.claude/worktrees/agent-<id>` · `<kok>/.wt/core-<konu>` · `<kok>/_wt/<konu>` ·
# `<kok>/DEV_CORE-<dal>`); ikisi git'e kayitli, ikisi KAYITSIZ YETIM; en eskisi 3 haftalik.
#
# ⭐ KANONIK KOK REPO'NUN DISINDADIR — bu bir kolaylik degil, YAPISAL bir koruma:
# repo kokunden `rglob`/`os.walk` yapan araclar (statusline, validator'lar, behavior_manifest)
# oraya ULASAMAZ. Ic worktree'lerde ayni sinif iki kez isirdi (2026-08-18: 8 validator bayat
# kopyayi taradi · 2026-08-28: statusline Sprint/Transport'u donmus kopyadan cozdu).
# Budama listesi o hatalari SONRADAN kapatir; kokun disarida olmasi onlari MEKANIK olarak
# imkansizlastirir. Ikisi birbirinin yerine gecmez: budama ESKI/IC worktree'ler icin durur.
# ===========================================================================

WT_KOK_ADI = ".wt"


def wt_kok(proje: Path) -> Path:
    """KANONIK worktree koku: `<proje.parent>/.wt/<proje.adi>`.

    Olculdu 2026-08-29: bu kokte 7 worktree acildi ve calisti. Surucu/klasor SABIT
    VARSAYIMI YOK (D24) — kok proje yolundan turetilir, `C:\\...` gomulmez.
    """
    return proje.parent / WT_KOK_ADI / proje.name


def wt_ad(dal: str) -> str:
    """Dal adindan dizin etiketi: son '/'-segmenti (`infra/2026-08-29-x` -> `2026-08-29-x`)."""
    return dal.strip("/").split("/")[-1] or dal


def wt_yolu(proje: Path, dal: str) -> Path:
    """`<kanonik-kok>/<dal-etiketi>` — cagiranin PATH uretmesine gerek YOK."""
    return wt_kok(proje) / wt_ad(dal)


def _git(proje: Path, *arg: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(proje), *arg],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")


def _kayitli_worktreeler(proje: Path) -> list[tuple[Path, str]]:
    """`git worktree list --porcelain` -> [(yol, dal), ...] (ana agac HARIC)."""
    r = _git(proje, "worktree", "list", "--porcelain")
    sonuc, yol, dal = [], None, ""
    for satir in (r.stdout or "").splitlines():
        if satir.startswith("worktree "):
            yol, dal = Path(satir[9:].strip()), ""
        elif satir.startswith("branch "):
            dal = satir[7:].strip().replace("refs/heads/", "")
        elif not satir.strip() and yol is not None:
            sonuc.append((yol, dal)); yol, dal = None, ""
    if yol is not None:
        sonuc.append((yol, dal))
    ana = proje.resolve()
    return [(p, d) for p, d in sonuc if p.resolve() != ana]


def _disk_worktreeleri(proje: Path) -> list[Path]:
    """Kanonik kok + ESKI (repo-ici) konum: `<proje>/.claude/worktrees/`."""
    bulunan: list[Path] = []
    for kok in (wt_kok(proje), proje / ".claude" / "worktrees"):
        if kok.is_dir():
            bulunan += [d for d in kok.iterdir() if d.is_dir()]
    return bulunan


def _yetimde_ozgun_icerik(proje: Path, yetim: Path) -> list[str]:
    """④ git'siz yetimde OZGUN is var mi — icerik NESNE-VERITABANINDA var mi diye sorulur.

    ⛔ Duz dosya karsilastirmasi YETMEZ: olculdu 2026-08-28, satir-sonu gurultusu
    **150 "farkli" dosya** gosterdi, gercek fark **24**'tu. `git hash-object` icerigi
    normalize eder; `git cat-file -e` o nesnenin depoda olup olmadigini KESIN soyler.
    """
    ozgun: list[str] = []
    atla = {".git", "node_modules", "__pycache__", ".tmp", "dist", "core",
            ".claude", "worktrees"}
    for dirpath, dirnames, filenames in os.walk(yetim):
        dirnames[:] = [d for d in dirnames
                       if d not in atla and junction_hedefi(Path(dirpath) / d) is None]
        for ad in filenames:
            f = Path(dirpath) / ad
            h = _git(proje, "hash-object", str(f))
            sha = (h.stdout or "").strip()
            if not sha:
                continue
            if _git(proje, "cat-file", "-e", sha).returncode != 0:
                ozgun.append(str(f.relative_to(yetim)).replace("\\", "/"))
    return ozgun


def _bayat_wt_metadata(proje: Path) -> list[Path]:
    """`gitdir` dosyasi OLMAYAN `.git/worktrees/<ad>/` kalintilari.

    Olculdu 2026-08-28: `git worktree remove` dizini birakip metadata'yi yarim biraktiginda
    geriye yalniz `ORIG_HEAD` + bos `refs`/`logs` kalir ve **`git fetch` HER KOSUDA hata verir**.
    `git worktree prune` bunlari her zaman toplamaz => ayrica raporlanir.
    """
    r = _git(proje, "rev-parse", "--git-common-dir")
    kok = Path((r.stdout or "").strip() or (proje / ".git"))
    if not kok.is_absolute():
        kok = (proje / kok).resolve()
    d = kok / "worktrees"
    return [x for x in d.iterdir() if x.is_dir() and not (x / "gitdir").is_file()] \
        if d.is_dir() else []


ICERIK_FARKI_NOTU = ("icerik farkli — main bu dosyaya sonradan dokunduysa BEKLENEBILIR "
                     "(paylasilan dosyada sik); farki elle incele (sessiz onay degildir)")
# Kiyas YEREL `main`e karsidir (bilincli: `origin/main` denetimi fetch'e bagimli kilardi).
# Yerel main bayatsa squash'lanmis is de FARKLI gorunur — guvenli yonde gurultu.
BAYAT_MAIN_NOTU = ("kiyas YEREL main'e karsi — yerel main BAYAT olabilir: once `git fetch` "
                   "+ main'i guncelle (pull), sonra yeniden denetle")


def _z_liste(cikti: str) -> list[str]:
    """`git ... -z` ciktisi -> yol listesi (NUL ayrik; CRLF/tirnaklama tuzagi YOK)."""
    return [p for p in (cikti or "").split("\0") if p]


def _dal_icerik_farki(proje: Path, dal: str) -> tuple[list[str], list[str], str]:
    """② HUKUM: dalin degistirdigi dosyalar main'de AYNI icerikte mi?

    = `git diff --no-renames --name-only $(git merge-base refs/heads/main refs/heads/<dal>)
      refs/heads/<dal> --` dosyalari ∩ `git diff --no-renames --name-only refs/heads/main
      refs/heads/<dal> --`  (bos kesisim => dalin isi main'de).
    Kesisim, `git diff refs/heads/main refs/heads/<dal> -- <dosyalar>` ile AYNI sonuctur;
    dosya listesini komut satirina tasimaz (cok dosyali dalda Windows komut satiri
    sinirina takilmaz). Dalin dosyalari BOSSA ikinci diff KOSULMAZ (elle recetede bos
    `-- <dosyalar>` main'in TUM farkini listelerdi => sahte ALARM).
    `--no-renames`: yeniden adlandirmada ESKI yol da listelenir (silinen yol main'de
    duruyorsa fark sayilir). Donus: (dal_dosyalari, farkli_dosyalar, hata_metni).
    ⛔ Dal `refs/heads/<dal>` olarak verilir: ayni adda bir TAG varsa git kisa adi TAG'e
    cozer (`refname is ambiguous`) => tag main'deyse sonuc `([], [], '')` = SAHTE "is
    main'de" (olculdu 2026-09-25, PR #300 bug-gate F1). `--` revizyonlari yollardan ayirir
    (dal adi = dosya adi belirsizligi).
    ⛔ `main` tarafi da `refs/heads/main`: `main` ADLI bir tag dal ucundaysa kisa ad ona
    cozulur => merge-base = dal ucu => ayni SAHTE "is main'de" (PR #300 bug-gate 2 B1).
    Yerel main dali yoksa once de simdi de hata kolu: kisa `main` `origin/main`e
    cozulmez (olculdu 2026-09-25: ikisi de rc=128 `Not a valid object name`).
    """
    ref = f"refs/heads/{dal}"
    mb = _git(proje, "merge-base", "refs/heads/main", ref)
    taban = (mb.stdout or "").strip()
    if mb.returncode != 0 or not taban:
        return [], [], (f"merge-base refs/heads/main {dal}: "
                        f"{(mb.stderr or 'ortak ata yok').strip()}")
    d1 = _git(proje, "diff", "--no-renames", "--name-only", "-z", taban, ref, "--")
    if d1.returncode != 0:
        return [], [], f"git diff {taban[:10]} {dal}: {(d1.stderr or '').strip()}"
    dal_dosyalari = sorted(set(_z_liste(d1.stdout)))
    if not dal_dosyalari:
        return [], [], ""
    d2 = _git(proje, "diff", "--no-renames", "--name-only", "-z", "refs/heads/main", ref, "--")
    if d2.returncode != 0:
        return dal_dosyalari, [], f"git diff main {dal}: {(d2.stderr or '').strip()}"
    farkli = sorted(set(dal_dosyalari) & set(_z_liste(d2.stdout)))
    return dal_dosyalari, farkli, ""


def _dal_hukmu_bas(proje: Path, dal: str) -> int:
    """② tek dal icin hukmu BASAR; 1 = operator mudahalesi (ALARM ya da hata), 0 = OK.

    Ayri fonksiyon cunku ②'nin her kolu `return` ile biter — cagiranda `continue`
    GEREKMEZ ve ③ (kirli agac) hicbir ② kolunda atlanamaz (PR #300 bug-gate F4:
    hata/detached kolundaki `continue` ③'u o worktree icin hic kosturmuyordu).
    """
    dal_dosyalari, farkli, hata = _dal_icerik_farki(proje, dal)
    if hata:
        say(WARN, f"② icerik karsilastirmasi hata ({dal}): {hata[:160]}")
        return 1
    c = _git(proje, "cherry", "-v", "refs/heads/main", f"refs/heads/{dal}")  # EK SINYAL — hukme girmez
    c_sat = [s for s in (c.stdout or "").splitlines() if s.strip()] \
        if c.returncode == 0 else []
    c_arti = sum(1 for s in c_sat if s.startswith("+"))
    sinyal = (f"ek sinyal `git cherry`: +{c_arti}/{len(c_sat)}"
              if c.returncode == 0 else "ek sinyal `git cherry`: KOSULAMADI")
    if not farkli:
        say(OK, f"② {dal}: icerik main'de — dalin degistirdigi {len(dal_dosyalari)} "
                f"dosyanin 0'i main'den farkli · {sinyal}"
                + (" (cok commit'li squash'ta '+' BEKLENIR)" if c_arti else ""))
        return 0
    say(FAIL, f"② {dal}: dalin degistirdigi {len(dal_dosyalari)} dosyanin "
              f"{len(farkli)}'i main'den FARKLI · {sinyal}")
    say(WARN, f"② {dal}: {ICERIK_FARKI_NOTU}")
    say(WARN, f"② {dal}: {BAYAT_MAIN_NOTU}")
    for s in farkli[:5]:
        print(f"        {s}")
    return 1


# Hook'larin worktree'de oturum acilinca yazdigi CALISMA ZAMANI isaretleri — provizyon
# urunu DEGIL ama ozgun is de DEGIL (DEV_CORE `.gitignore`: "calisma zamani artefakti,
# commit edilmez"; yazan: `hooks/intake_triage.py` + `hooks/itg_backstop.py`). Q334 olcumu:
# iki gercek worktree'de ③b'nin tek provizyon-disi hasat adayi buydu.
CALISMA_ZAMANI_DURUMU = (".claude/.itg_shown.json",)


def _provizyon_siniflayici(yol: Path, proje: Path):
    """Q334: `--wt-ac`'in KENDI urettigi yollari taniyan yuklem -> `f(rel) -> sinif | None`.

    NEDEN: DEV_CORE worktree'sinde ③ provizyon urunlerini (junction icerikleri, `rules`
    overlay kopyasi, `.conn_adt` hardlink'i) "izlenmeyen / hasat adayi" sayiyordu ⇒ her
    kapatma `--zorla` istiyordu (olculdu 2026-09-18 · 09-25 · 11-02: 28-33 kaydin TAMAMI
    provizyon). `--zorla` aliskanligi GERCEK hasat adayini da gomer.
    ⛔ Liste ELLE YAZILMAZ — provizyonu YAPAN koddan turetilir ve her sinif ICERIKLE kanitlanir:
      · bag     : `junctions()` ile ayni kume (`core` + `.claude/<ov.TIPLER>`); yol GERCEKTEN
                  junction/symlink VE hedefi `junction_kur`un kuracagi hedef (`CORE_ROOT[/claude/<tip>]`)
                  ise altindaki her sey. Gercek klasor ya da baska hedef => taninmaz (raporlanir).
      · overlay : gercek dizin olan tip (`rules` zorunlu overlay) icin
                  `claude_overlay.el_degmemis_core_kopyalari` — manifestte, `kaynak=core` ve diskte
                  `uretilen_hash` ile BAYT-ES olanlar (+ gecerli manifest). Elle degismis kopya
                  ya da fazladan dosya taninmaz.
      · kopya   : `PROVIZYON_DOSYALARI` / `PROVIZYON_DIZINLERI` — ana projedeki kaynakla BAYT-ES
                  ise. Elle degismis `.conn_adt` taninmaz => hasat adayi olarak KALIR.
      · calisma-zamani : `CALISMA_ZAMANI_DURUMU` (yukarida; yol esitligi).
    Bu bir HARIC TUTMA'dir, silme degil; cagiran yalniz `??`/`!!` kayitlarina uygular
    (degismis IZLENEN dosya ` M` asla taninmaz).
    """
    tanimli: dict[str, str] = {}      # tam yol -> sinif
    bag_onekleri: dict[str, str] = {}
    try:
        if str(CORE_ROOT / "scripts") not in sys.path:
            sys.path.insert(0, str(CORE_ROOT / "scripts"))
        from utils import claude_overlay as ov  # type: ignore
        tipler = tuple(ov.TIPLER)
    except Exception:  # noqa: BLE001 — overlay modulu yoksa YALNIZ o sinif taninmaz (muhafazakar)
        ov, tipler = None, ()
    adaylar = [("core", CORE_ROOT)] + [(f".claude/{t}", CORE_ROOT / "claude" / t) for t in tipler]
    for rel, hedef in adaylar:
        p = yol.joinpath(*rel.split("/"))
        h = junction_hedefi(p)
        if h is not None:
            try:
                if h.resolve() == hedef.resolve():
                    bag_onekleri[rel] = "bag"
            except OSError:
                pass
        elif ov is not None and p.is_dir():
            for ad in (ov.el_degmemis_core_kopyalari(p) or ()):
                tanimli[f"{rel}/{ad}"] = "overlay"

    def _es(a: Path, b: Path) -> bool:
        try:
            return a.is_file() and b.is_file() and a.read_bytes() == b.read_bytes()
        except OSError:
            return False

    for rel in PROVIZYON_DOSYALARI:
        if _es(yol.joinpath(*rel.split("/")), proje.joinpath(*rel.split("/"))):
            tanimli[rel] = "kopya"
    for rel in PROVIZYON_DIZINLERI:
        kok = yol / rel
        if not kok.is_dir() or junction_hedefi(kok) is not None:
            continue
        for dp, dn, fn in os.walk(kok):
            dn[:] = [d for d in dn if junction_hedefi(Path(dp) / d) is None]
            for ad in fn:
                f = Path(dp) / ad
                r = f.relative_to(yol).as_posix()
                if _es(f, proje / r):
                    tanimli[r] = "kopya"
    for rel in CALISMA_ZAMANI_DURUMU:
        tanimli[rel] = "calisma-zamani"

    def _dosya(rel: str) -> str | None:
        for on, sinif in bag_onekleri.items():
            if rel == on or rel.startswith(on + "/"):
                return sinif
        return tanimli.get(rel)

    def sinifla(rel: str) -> str | None:
        rel = rel.strip().strip('"').rstrip("/")
        s = _dosya(rel)
        if s is not None:
            return s
        d = yol.joinpath(*rel.split("/"))
        # Dizin kaydi (`!! conn/` gibi daraltilmis): ICINDEKI HER dosya taninirsa taninir.
        # Ic bag / bos dizin / tek taninmayan dosya => None (muhafazakar).
        if not d.is_dir() or junction_hedefi(d) is not None:
            return None
        siniflar: set[str] = set()
        for dp, dn, fn in os.walk(d):
            if any(junction_hedefi(Path(dp) / x) is not None for x in dn):
                return None
            for ad in fn:
                s = _dosya((Path(dp) / ad).relative_to(yol).as_posix())
                if s is None:
                    return None
                siniflar.add(s)
        return "+".join(sorted(siniflar)) if siniflar else None

    return sinifla


def wt_denetim(proje: Path) -> int:
    """GUN-SONU WORKTREE SUPURGESI (`CLAUDE.core.md §1.1` gun-sonu adimi).

    Cikis: 0 = temiz · 1 = OPERATOR MUDAHALESI gerek (yetim / main'e gitmemis is / kirli agac).
    ⛔ Hicbir sey SILMEZ — silme ayri ve acik bir komuttur (`--wt-kapat`).
    ② hukmu BILINCLI olarak `refs/heads/main`e karsidir: `--wt-taban` ile main DISI bir
    tabandan (entegrasyon dalindan) acilan worktree burada ALARM verebilir (Issue #437).
    """
    say(INFO, f"worktree denetimi — proje={proje}  kanonik kok={wt_kok(proje)}")
    bulgu = 0

    kayitli = _kayitli_worktreeler(proje)
    kayitli_yollar = {p.resolve() for p, _ in kayitli}
    diskte = _disk_worktreeleri(proje)

    # ① kayit <-> disk karsilastirmasi (kayitsiz yetim = fark)
    yetimler = [d for d in diskte if d.resolve() not in kayitli_yollar]
    say(INFO, f"① git'e kayitli: {len(kayitli)} · diskte: {len(diskte)} · KAYITSIZ YETIM: {len(yetimler)}")

    # ② her dal icin ICERIK karsilastirmasi: dalin degistirdigi dosyalar main'de AYNI mi?
    # ⛔ `--is-ancestor` KULLANILMAZ: squash-merge'de YANILTIR. Olculdu 2026-08-28:
    #    bes dalin BESI de "merge edilmemis" gorundu, besi de `git cherry` ile `-` cikti.
    # ⛔ `git cherry` HUKUM DEGIL, yalniz EK SINYAL (Issue #280, 2026-09-25): squash tek
    #    commit uretir; dal BIRDEN COK commit tasiyorsa hicbirinin patch-id'si eslesmez =>
    #    birlesmis is "+" (main'de yok) gorunur. 2026-08-28 olcumu yanlis degildi, KOLU
    #    DARDI (bes dal da tek commit'liydi). 8 kollu matriste icerik karsilastirmasi
    #    squash (tek/cok commit) · squash-sonrasi-main-baska-dosya · dolayli-merge ·
    #    rebase-merge kollarinin HEPSINDE dogru; `merge-tree` 3-yollu karsilastirma
    #    iyilestirme GETIRMEDI (main'in ayni dosyaya dokundugu kolda o da alarm verdi).
    # Bilinen sinir: squash SONRASI main ayni dosyaya dokunduysa icerik farkli gorunur =>
    #    ALARM + "BEKLENEBILIR" notu; sessiz onay DEGIL, fark elle incelenir.
    for yol, dal in kayitli:
        # ⛔ Bu dongude `continue` YOK: ③ (kirli agac) HER kayitli worktree icin kosar —
        # detached HEAD ve ② hata kolu dahil (olculdu: once OK kolunda V5, sonra
        # detached/hata kolunda PR #300 F4 yakaladi; `--zorla` commit'lenmemis isi silerdi).
        if not dal:
            say(WARN, f"② {yol} — detached HEAD, dal yok; icerik karsilastirmasi kosulamadi")
            bulgu = 1
        elif _dal_hukmu_bas(proje, dal):
            bulgu = 1

        # ③ calisma agaci kirli mi — SIDDET AYRILIR (korpusa karsi olculdu 2026-08-29)
        # `--ignored` VAZGECILMEZ: hasat edilmemis is gitignore'lu dizinlerde yasar
        # (olculmus vaka: 3 worktree'de commit'lenmemis infra-expert hafizasi, kayit #39 I-4).
        # ⛔ AMA `!!`yi FAIL saymak kapiyi KALICI KIRMIZI yapar: 6 canli worktree'de
        # 122 kaydin **104'u** (%85) yok-sayilan `.tmp/` scratch ve `__pycache__` idi
        # => uyari korlugu. Bu yuzden: izlenen/izlenmeyen degisiklik FAIL uretir,
        # yok-sayilanlar SCRATCH ELENDIKTEN sonra ayrica HASAT ADAYI olarak raporlanir.
        st = _git(yol, "-c", "core.quotePath=false", "status", "--short", "--ignored", "--untracked-files=all")
        satir3 = [s for s in (st.stdout or "").splitlines() if s.strip()]
        # Q334: `--wt-ac`'in KENDI provizyon urunleri (yalniz `??`/`!!` kayitlari) haric —
        # tanima kurali provizyonu yapan koddan + icerik esitliginden (`_provizyon_siniflayici`).
        sinifla = _provizyon_siniflayici(yol, proje)
        provizyon: dict[str, int] = {}
        kalan3 = []
        for s in satir3:
            sinif = sinifla(s[3:]) if s[:2] in ("??", "!!") else None
            if sinif is None:
                kalan3.append(s)
            else:
                provizyon[sinif] = provizyon.get(sinif, 0) + 1
        satir3 = kalan3
        say(INFO, f"③ {yol.name}: provizyon urunu {sum(provizyon.values())} kayit HARIC "
                  f"({', '.join(f'{k} {v}' for k, v in sorted(provizyon.items())) or '-'}) — "
                  f"taninan: bag (core/.claude/<tip>, beklenen hedefe) · overlay (manifestle "
                  f"bayt-es) · kopya ({'/'.join(PROVIZYON_DOSYALARI + PROVIZYON_DIZINLERI)}, "
                  f"ana projeyle bayt-es) · {'/'.join(CALISMA_ZAMANI_DURUMU)}; "
                  f"degismis izlenen dosya ve icerigi farkli kopya HARIC TUTULMAZ")
        izlenen = [s for s in satir3 if not s.startswith("!!")]
        yoksayilan = [s for s in satir3 if s.startswith("!!")]
        hasat = [s for s in yoksayilan
                 if not any(g in s.replace("\\", "/")
                            for g in ("/.tmp/", " .tmp/", "__pycache__", ".pyc"))]
        say(OK if not izlenen else FAIL,
            f"③ {yol.name}: izlenen/izlenmeyen {len(izlenen)} kayit "
            f"(+{len(yoksayilan)} yok-sayilan, bunlarin {len(hasat)}'i HASAT ADAYI)")
        if izlenen:
            bulgu = 1
            for s in izlenen[:5]:
                print(f"        {s}")
        if hasat:
            bulgu = 1
            say(WARN, f"③b {yol.name}: gitignore'lu ama SCRATCH DEGIL — silmeden ONCE hasat et")
            for s in hasat[:5]:
                print(f"        {s}")

    # ④ git'siz yetimlerde ozgun icerik var mi
    for y in yetimler:
        ozgun = _yetimde_ozgun_icerik(proje, y)
        say(FAIL if ozgun else WARN,
            f"④ YETIM {y}: yalnizca-yetimde {len(ozgun)} dosya "
            f"({'SILME — once hasat et' if ozgun else 'icerigin tamami git nesne-veritabaninda'})")
        bulgu = 1
        for s in ozgun[:5]:
            print(f"        {s}")

    # ⑤ yarim kalan `.git/worktrees/<ad>` metadata'si (`git fetch`'i her koşuda bozar)
    bayat = _bayat_wt_metadata(proje)
    if bayat:
        bulgu = 1
        say(FAIL, f"⑤ `gitdir`siz metadata kalintisi: {len(bayat)} "
                  f"(git fetch'i bozar; `git worktree prune` denendikten sonra elle silinir)")
        for b in bayat[:5]:
            print(f"        {b}")

    say(OK if bulgu == 0 else FAIL,
        "worktree denetimi TEMIZ" if bulgu == 0 else "worktree denetimi: OPERATOR MUDAHALESI gerek")
    return bulgu


SILME_SINIFI_SALT_OKUNUR = "ReadOnly OZNITELIGI/IZNI (yazilabilir yapma da kaldiramadi)"
SILME_SINIFI_HANDLE = "HANDLE KILIDI (baska bir surec dosyayi acik tutuyor)"


def _salt_okunur_mu(p: Path) -> bool:
    """Windows: FILE_ATTRIBUTE_READONLY · POSIX: sahibin yazma biti yok. Okunamazsa False."""
    try:
        st = os.stat(p, follow_symlinks=False)
    except OSError:
        return False
    if os.name == "nt":
        return bool(getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_READONLY)
    return not (st.st_mode & stat.S_IWUSR)


def _silme_hatasi_sinifi(p: str, exc: BaseException) -> str:
    """Kalan silme hatasini SINIFLA: ReadOnly-oznitelik ↔ handle-kilidi AYRI teshislerdir.

    Handle kilidi = WinError 32/33 (paylasim/kilit ihlali) — beklemek/sureci kapatmak cozer.
    ReadOnly = yol ya da ebeveyni hala salt-okunur — beklemek HICBIR SEY degistirmez.
    """
    if getattr(exc, "winerror", None) in (32, 33):
        return SILME_SINIFI_HANDLE
    yp = Path(p)
    if isinstance(exc, PermissionError) and (_salt_okunur_mu(yp) or _salt_okunur_mu(yp.parent)):
        return SILME_SINIFI_SALT_OKUNUR
    return f"DIGER ({type(exc).__name__}: {exc})"[:160]


def _silme_teshisi(kalan: list[tuple[str, BaseException]]) -> str:
    if not kalan:
        return "bilinmiyor (rmtree hata bildirmedi)"
    return " + ".join(sorted({_silme_hatasi_sinifi(p, e) for p, e in kalan}))


def _agac_sil(yol: Path) -> list[tuple[str, BaseException]]:
    """`rmtree` + ONARICI hata isleyici (Issue #284) -> onarilamayan (yol, istisna) listesi.

    Hata veren girdi ve EBEVEYNI yazilabilir yapilir (`| S_IWRITE` — mevcut bitler korunur),
    islem BIR KEZ yeniden denenir. Windows'ta ReadOnly OZNITELIGINI kaldirir; POSIX'te salt-
    okunur ebeveyn dizinin cocuk silmeyi engellemesini kaldirir. Yine de basarisizsa hata
    YUTULMAZ, siniflandirilmak uzere doner. ⚠ Junction-once sirasi DEGISMEDI: bu cagri baglar
    kaldirildiktan SONRA kosar; `chmod` yalniz yazma bitini ACAR, hicbir icerigi silmez.
    """
    kalan: list[tuple[str, BaseException]] = []

    def _onar(fn, p, hata) -> None:
        ilk = hata[1] if isinstance(hata, tuple) else hata      # onerror: exc_info · onexc: exc
        if fn not in (os.rmdir, os.unlink, os.remove):
            # os.open/os.scandir/os.lstat vb. tek argumanla YENIDEN CAGRILAMAZ -> kaydet, gec
            kalan.append((str(p), ilk))
            return
        for hedef in (p, os.path.dirname(p)):
            try:
                os.chmod(hedef, os.stat(hedef).st_mode | stat.S_IWRITE)
            except OSError:
                pass
        try:
            fn(p)
        except FileNotFoundError:
            pass
        except OSError as exc:
            kalan.append((str(p), exc))

    if sys.version_info >= (3, 12):
        shutil.rmtree(yol, onexc=_onar)       # 3.12+: `onerror` deprecated
    else:
        shutil.rmtree(yol, onerror=_onar)     # MIN_PY 3.10
    return kalan


def wt_kapat(proje: Path, hedef: str, zorla: bool = False) -> bool:
    """Worktree'yi KAPAT — silme sirasi DAIMA junction-once.

    ⛔ SIRA HAYATIDIR: junction/symlink bir reparse point'tir; `rm -rf`/`rmtree` icine
    GIRERSE HEDEFI (canli core agacini) siler. Once baglar `rmdir`/`unlink` ile kaldirilir,
    SONRA agac silinir.
    ⚠ `git worktree remove` 2026-08-28'de DORT vakada da `Permission denied` verdi ve
    metadata'yi silip DIZINI BIRAKTI (kismi basarisizlik) => her adim TEKRAR DENENIR.
    ⛔ Once `wt_denetim` kosar; main'e gitmemis is ya da kirli agac varsa `--zorla` olmadan
    DOKUNMAZ (yikim-once/insa-sonra sinifi: kismi basarisizlikta kayip TOPLAM olur).
    """
    yol = Path(hedef)
    if not yol.is_absolute():
        yol = wt_yolu(proje, hedef)
    if not yol.exists():
        say(FAIL, f"worktree yok: {yol}"); return False

    if not zorla and wt_denetim(proje) != 0:
        say(FAIL, "denetim TEMIZ degil — kapatma YAPILMADI. Once hasat et ya da --zorla ver.")
        return False

    # 1) BAGLAR (junction/symlink) — hedefe DOKUNMADAN
    for rel in ("core", ".claude/agents", ".claude/skills", ".claude/commands", ".claude/rules"):
        bag = yol / rel
        if bag.is_symlink() or (bag.exists() and junction_hedefi(bag) is not None):
            try:
                _bag_kaldir(bag); say(OK, f"bag kaldirildi: {rel}")
            except OSError as exc:
                say(FAIL, f"bag KALDIRILAMADI: {rel} — {type(exc).__name__}: {exc}")
                return False                      # ⛔ bag dururken agaca DOKUNMA

    # 2) AGAC — once git'in kendi yolu, sonra rmtree; ikisi de TEKRAR DENEMELI
    #    ⛔ `ignore_errors=True` KULLANILMAZ (Issue #284): ReadOnly oznitelikli tek bir alt
    #    dizin silmeyi KALICI bloklar, hata yutulur ve arac "handle kilidi?" diye YANLIS
    #    teshis koyar — bekleme ozniteligi degistirmez. `_agac_sil` onarip yeniden dener
    #    ve kalan hatalari SINIFLI dondurur.
    kalan: list[tuple[str, BaseException]] = []
    for deneme in (1, 2, 3):
        if _git(proje, "worktree", "remove", "--force", str(yol)).returncode == 0 \
                and not yol.exists():
            break
        if yol.exists():
            kalan = _agac_sil(yol)
        if not yol.exists():
            break
        say(WARN, f"silme {deneme}. denemede tamamlanmadi — neden: "
                  f"{_silme_teshisi(kalan)} — tekrar")
        time.sleep(1.0)

    _git(proje, "worktree", "prune")
    if yol.exists():
        say(FAIL, f"worktree DIZINI KALDI: {yol} — neden: {_silme_teshisi(kalan)} "
                  f"— elle incele (baglar kaldirildi, hedef guvende)")
        for p, exc in kalan[:5]:
            print(f"        {p} — {type(exc).__name__}: {exc}")
        return False
    say(OK, f"worktree kapatildi: {yol}")
    return True


_TAM_SHA = re.compile(r"[0-9a-f]{40}([0-9a-f]{24})?\Z")


def wt_ac(proje: Path, dal: str, taban: str = "refs/remotes/origin/main",
          taban_verildi: bool = False) -> bool:
    """Kanonik yolda worktree AC + provizyonla. Cagiran PATH vermez — yol turetilir.

    Q349: taban TAM ref adiyla. `origin/main` ADLI bir tag varsa kisa ad belirsizlesir
    (olculdu 2026-11-02, git 2.54: `worktree add ... origin/main` → `fatal: ambiguous
    object name`, exit 255; tam ref ile upstream izleme `refs/heads/main` aynen kurulur).

    Issue #437 (2026-11-15):
      · `--wt-taban REF` → `taban` (varsayilan AYNI). Yalniz TAM ref (`refs/...`) ya da tam
        SHA kabul edilir (Q349 gerekcesi: kisa ad tag'le golgelenir) ve `REF^{commit}`
        cozulmezse hicbir sey yaratilmaz.
      · Dal YERELDE zaten varsa `-b`'siz acilir (mevcut dal worktree'ye alinir). Eskiden
        `-b` kosulsuzdu → `fatal: a branch named '<dal>' already exists` (entegrasyon dalinin
        KENDISI icin worktree acilamiyordu). Dal varken `--wt-taban` da verilmisse ⇒ FAIL
        (mevcut dal tabandan yeniden dallanmaz; sessizce yok saymak yaniltirdi).
        Mevcut dal acildiktan sonra `_bayat_dal_uyarisi` (PR #445 kapisi F2): ucu origin/main'i
        icermiyorsa [UYARI] — bloklamaz.
        Mevcut dal KISA adla verilir: `refs/heads/<dal>` verilseydi git HEAD'i AYIRIRDI
        (olculdu git 2.54: detached). Ayni adli tag varken de kisa ad DALI secer (olculdu:
        HEAD = refs/heads/<dal> ucu); yine de sonrasinda HEAD dogrulanir (fail-closed).
      ⚠ `--wt-denetim` ② hukmu bilincli olarak `refs/heads/main`e karsidir: main DISI bir
        tabandan (entegrasyon dalindan) acilan worktree denetimde ALARM verebilir.
    """
    yol = wt_yolu(proje, dal)
    if yol.exists():
        say(FAIL, f"zaten var: {yol}"); return False
    _git(proje, "fetch", "-q", "origin")
    dal_ref = f"refs/heads/{dal}"
    dal_var = _git(proje, "rev-parse", "--verify", "-q", f"{dal_ref}^{{commit}}").returncode == 0
    if dal_var and taban_verildi:
        say(FAIL, f"dal '{dal}' yerelde ZATEN VAR — --wt-taban yalniz YENI dal icindir "
                  f"(mevcut dali acmak icin --wt-taban'siz kos)"); return False
    if not dal_var:
        if not (taban.startswith("refs/") or _TAM_SHA.match(taban)):
            say(FAIL, f"--wt-taban TAM ref olmali (refs/heads/<dal> · refs/remotes/origin/<dal>) "
                      f"ya da tam SHA: {taban!r} (kisa ad ayni adli tag'le golgelenir — Q349)")
            return False
        if _git(proje, "rev-parse", "--verify", "-q", f"{taban}^{{commit}}").returncode != 0:
            say(FAIL, f"taban cozulemedi: {taban} (rev-parse --verify {taban}^{{commit}})"); return False
    yol.parent.mkdir(parents=True, exist_ok=True)
    if dal_var:
        r = _git(proje, "worktree", "add", str(yol), dal)
    else:
        r = _git(proje, "worktree", "add", "-b", dal, str(yol), taban)
    if r.returncode != 0:
        say(FAIL, f"git worktree add: {(r.stderr or r.stdout).strip()[:200]}"); return False
    bas = _git(yol, "symbolic-ref", "-q", "HEAD").stdout.strip()
    if bas != dal_ref or (_git(yol, "rev-parse", "HEAD").stdout.strip()
                          != _git(proje, "rev-parse", dal_ref).stdout.strip()):
        say(FAIL, f"worktree acildi ama HEAD '{dal_ref}' DEGIL (HEAD={bas or 'AYRIK'}) — elle incele: {yol}")
        return False
    say(OK, f"worktree acildi: {yol} (dal={dal}, "
            + ("MEVCUT dal" if dal_var else f"taban={taban}") + ")")
    if dal_var:
        _bayat_dal_uyarisi(proje, dal_ref)
    return provision_worktree(yol, proje)


_GUNCEL_TABAN = "refs/remotes/origin/main"


def _bayat_dal_uyarisi(proje: Path, dal_ref: str) -> None:
    """Mevcut dal acildiginda ucu `origin/main`i ICERMIYORSA acik UYARI (BLOKLAMAZ).

    PR #445 kapisi F2 (2026-11-15, lider karari): `--wt-kapat` yerel dali SILMEZ ⇒ squash-merge
    edilmis eski bir dal adi yeniden `--wt-ac` ile verilince worktree BAYAT uca oturur (CLAUDE.core
    §1.1 GIT "acik baslangic noktasi" sinifi). Mevcut dali acmak Issue #437'nin istedigi
    davranistir, o yuzden engellenmez; yalniz gorunur kilinir.
    ⚠ Buradaki `merge-base --is-ancestor` SORUSU, `--wt-denetim`'in yasakladigi soru DEGILDIR:
    denetim "dal main'e girdi mi" diye sorar (squash-merge'de yaniltir). Burada sorulan
    "dalin ucu guncel main'i iceriyor mu"dur — squash-merge edilmis eski dal tam da bu soruda
    HAYIR verir (istenen sonuc). main'den yeni acilmis dal EVET verir.
    """
    r = _git(proje, "merge-base", "--is-ancestor", _GUNCEL_TABAN, dal_ref)
    if r.returncode == 0:
        return
    if r.returncode == 1:
        # Ikinci soru (re-gate onerisi ①): GERISINDE (dal ucu origin/main'in atasi — dalin isi
        # zaten main'de, yalniz ilerletilmemis) ile AYRIK (ortak atadan sonra iki yanda da commit —
        # squash-merge edilmis eski dalin imzasi) ayrilir; "YENI dal adi" onerisi YALNIZ ayrikta.
        r2 = _git(proje, "merge-base", "--is-ancestor", dal_ref, _GUNCEL_TABAN)
        if r2.returncode == 0:
            say(WARN, f"[UYARI] dal '{dal_ref}' {_GUNCEL_TABAN}'i ICERMIYOR: GERISINDE (ucu "
                      f"{_GUNCEL_TABAN}'in atasi) — ise baslamadan once dali {_GUNCEL_TABAN}'e ilerlet.")
        elif r2.returncode == 1:
            say(WARN, f"[UYARI] dal '{dal_ref}' {_GUNCEL_TABAN}'i ICERMIYOR: AYRIK (iki yanda da "
                      f"farkli commit) — squash-merge edilmis eski dal olabilir; yeni is icin YENI dal adi kullan.")
        else:
            say(WARN, f"[UYARI] dal '{dal_ref}' {_GUNCEL_TABAN}'i ICERMIYOR; gerisinde/ayrik ayrimi "
                      f"OLCULEMEDI ({(r2.stderr or r2.stdout).strip()[:120]}) — bayat olabilir, elle kontrol et.")
        return
    say(WARN, f"[UYARI] dal tazeligi OLCULEMEDI ({_GUNCEL_TABAN} ↔ {dal_ref}: "
              f"{(r.stderr or r.stdout).strip()[:160]}) — dal bayat olabilir, elle kontrol et.")


def npm_clis() -> None:
    """Token-verimli CLI'ler (governance/tooling-plugins.md; makine-düzeyi, repo'da DEĞİL):
    playwright-cli = ADR 0017 ui-smoke gate'i + tarayıcı-doğrulamanın TEMELİ (skill core'da,
    binary global gerekir). NON-FATAL: yoksa playwright-MCP-plugin'ine düşülür.
    ⚠ npm TAM YOLLA çağrılır (PR #465 bug kapısı F1): Windows'ta `npm` bir `npm.CMD` kabuk
    betiğidir; `subprocess.run(["npm", …])` (shell=False) PATHEXT'i uygulamaz ⇒ WinError 2
    (ölçüldü: `shutil.which('npm')` → `…/nodejs/npm.CMD`, çıplak çağrı FileNotFoundError) ve
    istisna `main()`'e kadar çıkıp team_setup'ı düşürüyordu. Başlatma hatası da WARN'dır (NON-FATAL)."""
    npm = shutil.which("npm")
    if not npm:
        say(WARN, "npm YOK — playwright-cli/ast-grep/mmdc/marp/pyright atlandı "
                  "(node kur, sonra: npm i -g @playwright/cli @ast-grep/cli pyright@1.1.414)")
        return
    clis = [
        ("playwright-cli", "@playwright/cli@latest", "token-verimli tarayıcı doğrulama (ADR 0017 ui-smoke)"),
        ("ast-grep", "@ast-grep/cli@latest", "yapısal kod arama/refactor (AST)"),
        # mmdc PİNLİ (2026-10-03): `@latest` 12.0.0'a (major; mermaid 12 + node>=22.13) geçti,
        # bizim render reçetemiz (doc_tools: -i -o -t -b -s + -p executablePath) yalnız 11
        # hattında ölçüldü — 11.16.0 ↔ 11.17.0 aynı .mmd için bayt-eşit PNG. Bump = bilinçli
        # karar. Aynı sürüm dizesi: doc_tools.py `render_mermaid` hata metni + ix_doctor.py 1d.
        # BUMP 2026-11-19 → 11.17.1 (11.17.0'da düşük şiddetli advisory; radar 2026-11-19). Ölçüm: flowchart
        # PNG+SVG ve sequence SVG iki sürümde bayt-eşit; sequence PNG aynı sürümde de koşudan koşuya
        # değişiyor (11.17.1 bir koşuda 11.17.0 ile aynı md5'i verdi) ⇒ fark render gürültüsü, sürüm değil.
        ("mmdc", "@mermaid-js/mermaid-cli@11.17.1", "Mermaid → SVG/PNG (FS/TS/KD)"),
        ("marp", "@marp-team/marp-cli@latest", "Markdown → slayt (PDF/PPTX)"),
        # pyright PİNLİ (DEV_CORE #462, 2026-11-29): `pyright-lsp` eklentisi setup_plugins'te GEREKLİ ama
        # dil sunucusu programını (`pyright-langserver`) hiçbir adım kurmuyordu ⇒ tüketici makinede LSP
        # "program wasn't found" ile açılmıyordu. Kontrol ikilisi `pyright-langserver`: pip kurulumu
        # (`pip install pyright`) da aynı adı PATH'e koyar ⇒ varsa npm'e dokunulmaz (çakışma yok).
        # Aynı sürüm dizesi: ix_doctor.py `_pyright_lsp_kontrol` ipucu + howto-cekirdek-guncelleme §5d.
        ("pyright-langserver", "pyright@1.1.414", "pyright-lsp eklentisinin dil sunucusu"),
    ]
    for binary, pkg, desc in clis:
        if shutil.which(binary):
            say(OK, f"{binary} kurulu ({desc})")
            continue
        try:
            r = subprocess.run([npm, "install", "-g", pkg], capture_output=True, text=True,
                               encoding="utf-8", errors="replace")
        except (OSError, subprocess.SubprocessError, ValueError) as e:
            say(WARN, f"{binary} KURULAMADI (opsiyonel): npm başlatılamadı ({type(e).__name__}: "
                      f"{str(e)[:100]}) — elle: npm i -g {pkg}")
            continue
        say(OK if r.returncode == 0 else WARN,
            f"{binary} {'kuruldu' if r.returncode == 0 else 'KURULAMADI (opsiyonel): ' + (r.stderr or '')[:120]}")


def alt_arac(proje: Path, ad: str, non_fatal_msg: str) -> None:
    """core scripts/<ad> aracını proje cwd'siyle koş (non-fatal)."""
    script = CORE_ROOT / "scripts" / ad
    if not script.exists():
        return
    # F5 (2026-10-03): `CLAUDE_PROJECT_DIR` SABİTLENİR — alt araçlar proje kökünü env>cwd
    # sırasıyla çözer (`seed_memory.PROJECT_ROOT`, `utils.project_config.project_root`).
    # Ortamda BAŞKA bir projenin değeri varsa (kullanıcı kabuğu / hook bağlamı) `cwd=proje`
    # yetmez: tohum BAŞKA projenin hafızasına giderdi. Ezmek doğru davranıştır; örnek
    # `_core_index_yenile`. (Claude Code Bash aracı ortamında bu değişken YOK — ölçüldü.)
    r = subprocess.run([sys.executable, str(script)], capture_output=True,
                       text=True, encoding="utf-8", errors="replace", cwd=proje,
                       env=dict(os.environ, CLAUDE_PROJECT_DIR=str(proje)))
    say(OK if r.returncode == 0 else WARN,
        f"{ad} (exit {r.returncode}) {(r.stdout or '').strip().splitlines()[-1][:70] if (r.stdout or '').strip() else non_fatal_msg}")


def smoke(proje: Path) -> bool:
    """statusline smoke (WARN-düzeyi) + MCP server import smoke (FAIL-düzeyi).

    Dönüş: MCP import smoke başarılı mı. ⛔ Q335 (Issue #274, 2026-09-18): eskiden import
    smoke'u WARN'dı ve çıktının İLK 60 karakterini basıyordu (`Traceback (most recent ...`);
    kurulum yine `team_setup TAMAM` + exit 0 ile bitiyordu ⇒ MCP sunucusu açılamayan kurulum
    "tamam" görünüyordu. Yöntem artık TEK KAYNAKTA (`utils.mcp_import_denetimi`, ix_doctor
    K5 ile ORTAK); hata satırı SON anlamlı satırdır.
    """
    st = CORE_ROOT / "scripts" / "statusline.py"
    try:
        r = subprocess.run([sys.executable, str(st)], input="{}", capture_output=True,
                           text=True, cwd=proje, timeout=30,
                           env=dict(os.environ, CLAUDE_PROJECT_DIR=str(proje)))  # F5
        say(OK if r.returncode == 0 else WARN, f"statusline smoke (exit {r.returncode})")
    except subprocess.TimeoutExpired:
        say(WARN, "statusline smoke timeout")
    try:
        if str(CORE_ROOT / "scripts") not in sys.path:
            sys.path.insert(0, str(CORE_ROOT / "scripts"))
        from utils.mcp_import_denetimi import (mcp_import_denetimi, mcp_calisma_env,  # type: ignore
                                               onarim_metni, KAPSAM)
    except Exception as e:  # noqa: BLE001
        say(FAIL, f"MCP server import smoke ÖLÇÜLEMEDİ — ortak yardımcı yüklenemedi "
                  f"({type(e).__name__}: {e}); import sağlığı bilinmiyor (temiz demek DEĞİL)")
        return False
    ok, ayrinti = mcp_import_denetimi(CORE_ROOT, proje, timeout=60)
    ortam = mcp_calisma_env(CORE_ROOT, proje)[1]   # denetim ortamının kaynağı (.mcp.json / şablon)
    if ok:
        say(OK, f"MCP server import smoke (import-ok; yorumlayıcı {sys.executable}; ortam {ortam}) [{KAPSAM}]")
    else:
        say(FAIL, f"MCP server import smoke BAŞARISIZ — {ayrinti} · sap-adt MCP sunucusu bu "
                  f"kurulumda AÇILMAZ. Onarım: {onarim_metni(ayrinti, REQ_FILE, sys.executable)}, "
                  f"sonra team_setup'ı yeniden koş (ortam {ortam}) [{KAPSAM}]")
    return ok


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", default=".", help="Proje kökü (default: cwd)")
    ap.add_argument("--repair-junctions", action="store_true")
    ap.add_argument("--overlay-onayli", action="store_true", help="T2.5: overlay fark-raporu onayi — mevcut .claude kopyalari uretilecekten farkliysa ancak bu bayrakla EZILIR")
    ap.add_argument("--tazele-shim", action="store_true",
                    help="scripts/hook_shim.py'yi sablondan TAZELE (ACIK onay). Once FARK "
                         "raporu + sha256 basar, yedek alir, sonra sha esitligini dogrular. "
                         "Bayraksiz kosumda hicbir dosya EZILMEZ (davranis degismez).")
    ap.add_argument("--tazele-precommit", action="store_true",
                    help="scripts/git-hooks/pre-commit'i sablondan TAZELE (ACIK onay) — "
                         "--tazele-shim ile AYNI guvenlik: once FARK + yon sayimi, yedek, "
                         "sha dogrulamasi. settings.json icin tam-dosya tazeleme YOK (proje ekleri mesru).")
    ap.add_argument("--tazele-settings", action="store_true",
                    help=".claude/settings.json'a YALNIZ EKSIK sablon kancalarini ekle (ACIK onay; "
                         "Q406). EZMEZ: proje ekleri/izinler/env dokunulmaz. Once FARK raporu, "
                         "yedek, sonra dogrulama; dogrulanamazsa yedekten geri yukler.")
    # PATH artik OPSIYONEL (2026-08-29): verilmezse icinde bulunulan worktree provizyonlanir.
    # `const` bilerek bos dizge DEGIL bir SENTINEL: `if a.provision_worktree:` truthiness
    # testi bos dizgeyi "verilmedi" sanardi (sessiz NO-OP). Kontrol `is not None` ile yapilir.
    ap.add_argument("--provision-worktree", metavar="PATH", nargs="?", const="<CWD>",
                    help="D16 provizyonu. PATH verilmezse cwd (bir worktree ICINDE olmali).")
    ap.add_argument("--wt-ac", metavar="DAL",
                    help="Kanonik yolda (<proje.parent>/.wt/<proje>/<dal>) worktree AC + provizyonla. "
                         "Dal yerelde varsa MEVCUT dal acilir (origin/main'i icermiyorsa [UYARI] — bayat "
                         "olabilir, bloklamaz); yoksa --wt-taban'dan yeni dal.")
    ap.add_argument("--wt-taban", metavar="REF",
                    help="--wt-ac YENI dal tabani — TAM ref (refs/...) ya da tam SHA "
                         "(varsayilan refs/remotes/origin/main). Uyari: --wt-denetim main'e "
                         "karsi olcer; main disi tabandan acilan worktree denetimde ALARM verebilir.")
    ap.add_argument("--wt-yolu", metavar="DAL",
                    help="Kanonik worktree yolunu BAS (script'ler icin; hicbir sey yaratmaz).")
    ap.add_argument("--wt-denetim", action="store_true",
                    help="GUN-SONU worktree supurgesi: yetim + main'e gitmemis is + kirli agac + bayat metadata. Hicbir sey silmez.")
    ap.add_argument("--wt-kapat", metavar="DAL|PATH",
                    help="Worktree'yi kapat (junction-ONCE silme sirasi). Denetim temiz degilse --zorla ister.")
    ap.add_argument("--zorla", action="store_true", help="--wt-kapat: denetim bulgusuna ragmen sil.")
    ap.add_argument("--no-install", action="store_true")
    ap.add_argument("--no-seed", action="store_true")
    ap.add_argument("--no-plugins", action="store_true")
    ap.add_argument("--no-smoke", action="store_true")
    ap.add_argument("--no-gitignore", action="store_true",
                    help=".gitignore yonetilen blok senkronunu atla (Q365④; varsayilan: eksik "
                         "sablon satirlarini dosyanin BASINDAKI isaretli bloga yazar, proje "
                         "satirlarina dokunmaz)")
    a = ap.parse_args()

    proje = Path(a.project).resolve()
    print(f"team_setup — core = {CORE_ROOT}\n            proje = {proje}\n")

    if a.tazele_shim or a.tazele_precommit or a.tazele_settings:
        # AYRI ve ERKEN dal: tazeleme tek işi yapar, kurulumun geri kalanını koşturmaz
        # (yan etki yüzeyi mümkün olduğunca dar). Bayraklar birlikte verilirse hepsi
        # denenir; biri başarısızsa exit 1.
        ok = True
        if a.tazele_shim:
            ok = shim_tazele(proje) and ok
        if a.tazele_precommit:
            ok = kopya_tazele(proje, "scripts/git-hooks/pre-commit") and ok
        if a.tazele_settings:
            ok = settings_tazele(proje) and ok
        return 0 if ok else 1
    if a.wt_yolu:
        print(wt_yolu(proje, a.wt_yolu)); return 0
    if a.wt_denetim:
        return wt_denetim(proje)
    if a.wt_kapat:
        return 0 if wt_kapat(proje, a.wt_kapat, zorla=a.zorla) else 1
    if a.wt_taban and not a.wt_ac:
        say(FAIL, "--wt-taban yalniz --wt-ac ile kullanilir"); return 2
    if a.wt_ac:
        if a.wt_taban:
            return 0 if wt_ac(proje, a.wt_ac, a.wt_taban, taban_verildi=True) else 1
        return 0 if wt_ac(proje, a.wt_ac) else 1
    if a.provision_worktree is not None:
        if a.provision_worktree == "<CWD>":
            hedef = Path.cwd().resolve()
            gd = subprocess.run(["git", "-C", str(hedef), "rev-parse", "--git-dir"],
                                capture_output=True, text=True)
            if "worktrees" not in (gd.stdout or "").replace("\\", "/"):
                say(FAIL, f"PATH verilmedi ve cwd bir worktree DEGIL: {hedef} "
                          f"(kanonik kok: {wt_kok(proje)})")
                return 1
        else:
            hedef = Path(a.provision_worktree).resolve()
        return 0 if provision_worktree(hedef, proje) else 1
    if a.repair_junctions:
        ok = junctions(proje, overlay_onayli=a.overlay_onayli)
        _core_index_yenile(proje)
        return 0 if ok else 1

    if sys.version_info < MIN_PY:
        say(FAIL, f"Python {MIN_PY[0]}.{MIN_PY[1]}+ gerekli"); return 1
    say(OK, f"Python {sys.version.split()[0]}")

    if not a.no_install and REQ_FILE.exists():
        r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r",
                            str(REQ_FILE)], capture_output=True, text=True)
        say(OK if r.returncode == 0 else WARN, "pip install (MCP requirements)")

    # ⛔ ERKEN DÖNÜŞ KALDIRILDI (E-05, 2026-08-28) — GÜVENLİK KABLOLAMASI BLOKLANMAMALI.
    # Eskiden burada `return 1` vardı. `junctions()` ise overlay farkı ONAY BEKLİYORSA da
    # False döner (`claude_overlay.materyalize`: "FARK VAR — onaysız ezme YOK, T2.5").
    # Yani TAMAMEN NORMAL bir onay kapısı, kendisiyle hiç ilgisi olmayan üç adımı
    # sessizce düşürüyordu: `dosya_tamamla` · `hookspath_core/proje` (pre-commit gate'inin
    # KABLOLAMASI) · `_core_index_yenile`. Sonuç: yeni bir klonda pre-commit gate'leri
    # KURULMAMIŞ oluyordu ve bunu hiçbir şey söylemiyordu — "kod ≠ kablolama"nın tam
    # olarak bu dosyada belgelenmiş sınıfı (bkz. hookspath_proje docstring'i).
    # ⛔ HATA YUTULMUYOR: `kurulum_ok` aşağıda `return 1` üretir; değişen tek şey,
    # başarısızlığın kablolamayı da beraberinde götürmemesidir.
    kurulum_ok = junctions(proje, overlay_onayli=a.overlay_onayli)
    if not kurulum_ok:
        say(FAIL, "junction kurulumu TAMAMLANAMADI — yukarıdaki satırlara bak "
                  "(overlay onay kapısı da bu sonucu verir: --overlay-onayli ile koş). "
                  "Kablolama adımları YİNE DE koşuluyor; kurulum BAŞARISIZ sayılır.")
    dosya_tamamla(proje)
    # Q365④: .gitignore yönetilen blok — eksik şablon satırlarını başa yazar, ortada/sonda duran
    # eski bloğu BAŞA TAŞIR, gövdesi boşalan bloğu KALDIRIR; proje satırlarına dokunmaz. Gözlemdir:
    # çıkış kodunu değiştirmez ve beklenmeyen bir hata sonraki kablolama adımlarını DÜŞÜRMEZ.
    if not a.no_gitignore:
        try:
            gitignore_senkron(proje)
        except Exception as e:  # noqa: BLE001 — gözlem adımı; SystemExit/KeyboardInterrupt geçer
            say(WARN, f".gitignore yönetilen blok beklenmeyen hatayla DURDU ({type(e).__name__}: {e}) "
                      "— .gitignore durumu ÖLÇÜLEMEDİ (temiz demek DEĞİL); kurulum devam ediyor")
    hookspath_core()
    hookspath_proje(proje)
    # F12a (2026-10-03): mevcut kopyalar sablondan sapmis mi — GOZLEM, cikis kodu DEGISMEZ.
    sablon_sapmasi(proje)
    # 2026-07-10 template provası: CORE-INDEX yalnız `--repair-junctions` yolunda
    # üretiliyordu → her YENİ proje C-IDX-01 FAIL ile açılıyordu (ilk `run_all_validators`
    # kırmızı). Kurulumun bir parçası olmalı: junction Grep/Glob'a görünmez, indeks tek
    # kökten-aranabilir giriş noktası (D29).
    _core_index_yenile(proje)

    # E-05: kablolama tamamlandı; ŞİMDİ başarısızlığı bildir. Buradan sonrası (plugin,
    # memory tohumu, smoke) eskiden de koşmuyordu — davranış farkı YALNIZ yukarıdaki
    # dört kablolama adımıdır.
    if not kurulum_ok:
        say(FAIL, "team_setup BAŞARISIZ (junction/overlay) — git-hook kablolaması ve "
                  "CORE-INDEX yenilemesi yine de yapıldı; kalan adımlar atlandı.")
        return 1

    if not a.no_plugins:
        alt_arac(proje, "setup_plugins.py", "plugin kurulumu (claude CLI gerekli)")
        npm_clis()  # playwright-cli + ast-grep + mmdc + marp (non-fatal)
    if not a.no_seed:
        alt_arac(proje, "seed_memory.py", "memory tohumu")

    if not (proje / ".conn_adt").exists():
        say(WARN, ".conn_adt YOK — SAP için doldurulmalı (PROJECT_BOOTSTRAP STEP 4)")
    # Q335: MCP import smoke başarısızsa kurulum TAMAM DEĞİLDİR — E-05 bloğundaki mevcut
    # sözleşme (FAIL satırı + `return 1`) aynen; yeni çıkış kodu/biçim icat edilmedi.
    if not a.no_smoke and not smoke(proje):
        say(FAIL, "team_setup BAŞARISIZ (MCP server import smoke) — sap-adt MCP sunucusu "
                  "açılamaz; yukarıdaki FAIL satırındaki onarımı uygula ve yeniden koş.")
        return 1
    say(OK, "team_setup TAMAM — kabul gate'i: oturum aç → ekran-teyidi + MCP ping + validators")
    return 0


if __name__ == "__main__":
    sys.exit(main())
