#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gecici_temizlik.py — proje `.tmp/` klasöründe biriken geçici iş dosyalarını LİSTELER;
`--sil` ile yalnız SON listelemenin planını uygular (kullanıcı kararı 2026-12-13: "araç + tek onay").

ÇAĞRI (proje kökünden; proje kökü = env CLAUDE_PROJECT_DIR → cwd):
  python core/scripts/gecici_temizlik.py [--gun N] [--json | --ozet] [--plan-yok]
      LİSTELE (varsayılan) — hiçbir şey silmez. Sonda plan dosyası yazar:
      `.tmp/gecici-temizlik-plan.json` (aday yolları + boyut + en-yeni-mtime + zaman damgası).
      `--plan-yok`: plan yazılmaz (ölçüm/test kipi; `--sil` bu koşudan plan bulamaz).
  python core/scripts/gecici_temizlik.py --sil [--json]
      SON planı uygular (plan ≤120 dk eski olmalı). Önce plandaki her yolu basar; her adayı
      silmeden önce YENİDEN doğrular: hâlâ izinli silme alanında mı · hâlâ aday ölçütünde mi
      (KORU değil, çapa yok, ona işaret eden bağ yok, eşikten eski) · plan dışı HİÇBİR şeyi silmez.

SİLME ALANI (tek sabit: `IZINLI_SILME_KOKLERI`) — yalnız `<proje>/.tmp/` in DOĞRUDAN alt girdileri
  ve `<proje>/.tmp/is/` in DOĞRUDAN alt klasörleri aday olabilir. `.tmp` ve `.tmp/is` kendileri
  asla silinmez. Plan dosyasında bu alan dışında TEK yol varsa (elle düzenlenmiş plan) silmenin
  TAMAMI reddedilir. Her çıktının başında "SİLME ALANI" + "ASLA" satırları basılır.
  TAKMA AD (Issue #485): plan adı `.tmp`'deki gerçek girdi adıyla BİREBİR (harf duyarlı, `os.scandir`)
  eşleşmeli. Birebir değil ama bir girdiye çözülüyorsa (Windows: sonda nokta/boşluk · 8.3 kısa ad ·
  harf farkı) plan elle düzenlenmiştir ⇒ silmenin TAMAMI reddedilir; KORU/çapa/ters bağ kararları
  böylece gerçek adla verilir. Windows'ta adı GERÇEKTEN sonda '.' ya da ' ' ile biten girdi
  (`\\\\?\\` ile yaratılabilir) normal yolla başka girdiye çözülür ⇒ o girdi tek tek ATLANIR.

ÖN KOŞUL REDDİ (exit 2, listele dahil): proje kökü sürücü kökü ya da kullanıcı ev dizini ·
  proje kökü kanıtlanamıyor (`.git` ya da `project.yaml` yok) · `.tmp` bir bağ (junction/symlink)
  · `.tmp` realpath'i proje kökü dışında.

⛔ `--sil` NEDEN argv[1] OLMAK ZORUNDA (başka konumda → exit 2):
  Kullanıcının izin kuralı ÖNEK eşleşmesiyle çalışır:
  `Bash(python core/scripts/gecici_temizlik.py --sil:*)` `permissions.ask`'tadır. `--sil` başka
  yerde olsaydı (`... --json --sil`) komut metni öneke uymaz, onay penceresi açılmadan silinirdi.
  Aynı sınıfın iki komşu biçimi de kapatılır: ① betik yolu argv[0]'da tam olarak
  `core/scripts/gecici_temizlik.py` yazılmalı (mutlak yol / ters eğik çizgi / `./` öneki kural
  metnine uymaz) ② argparse KULLANILMAZ — argparse `--si` kısaltmasını `--sil` sayardı ve `--si`
  kural önekine uymaz. Bilinen sınır (araç ÖLÇEMEZ): yorumlayıcı sözcüğü (`python3`, `py`) ve
  komut metnindeki fazladan boşluk argv'de görünmez; kural bunları kapsamıyorsa pencere açılmaz.
⛔ İZİN KURALI ÖN KOŞULU: `--sil`, projenin `.claude/settings.json` (ya da `settings.local.json`)
  `permissions.ask` listesinde yukarıdaki kural ya da onu kapsayan daha geniş bir
  `gecici_temizlik` kuralı (ör. `Bash(python core/scripts/gecici_temizlik.py:*)`) yoksa silmeyi
  REDDEDER (exit 2). Böylece silme her projede yalnız kullanıcı onayıyla koşar.

ADAY ÖLÇÜTÜ
  (a) yeni düzen: `.tmp/is/<YYYY-MM-DD>-<konu>/` — en-yeni-mtime (özyinelemeli, bağ takip
      EDİLMEDEN) N günden eski. `is/` altında ad desenine uymayan girdi BİÇİM-DIŞI, dokunulmaz.
  (b) eski düzen: `.tmp/` kökündeki diğer her girdi — KORU değilse ve en-yeni-mtime N günden eskiyse.
  KORU (asla aday değil): araçların kendi durum dosyaları — `SINIFLAMA` tablosu. Tablo TAHMİNLE
  değil `.tmp` literali TARAMASIYLA (`koru_taramasi`) doğrulanır: `scripts/` · `mcp_servers/` ·
  `tests/*.py` altında `.tmp/<ad>` ya da `".tmp" / "<ad>"` olarak geçen her ad tabloda sınıflı
  olmak ZORUNDA (fixture `gecici_temizlik` T1; liste bayatlarsa FAIL).
  AÇIK İŞ ÇAPASI: `governance/*-RESUME.md` (archive hariç) · `governance/deferred-triggers.md` ·
  `governance/OTONOM-*.md` içinde `.tmp/<ad>` olarak anılan girdi aday değildir.
  ATIF OKUMASI (Issue #493; çapa ve belge bağı aynı `_atiflar`ı kullanır) — iki yol, biri yeterse atıftır:
  ① `CAPA_RE` metinden ad okur (joker `fnmatch` ile) ama boşluk ve ( ) [ ] , ; ' gibi karakterde
  keser ② adayın GERÇEK adı `.tmp/` ardında düz metin olarak aranır (harf · NFC/NFD · boşluk koşusu ·
  ayraç yönü farksız) ve adın orada BİTTİĞİ denetlenir (`AD_DEVAM_RE`). ②, süslü parantez listesini
  (`{x,y}*`), jokerden sonra boşluk/ayraç taşıyan deseni, `%20` ve ters eğik çizgi kaçışını, tırnaklı
  adı (`.tmp/"<ad>"`) ve satır sonunda boşluktan bölünen adı da çözer.
  Bilinen sınır (okunmaz): `.tmp/` öneki olmadan anılan ad · `.TMP/` · `.tmp/./<ad>` · üç satıra bölünen
  ad ya da `{x,y}` listesi · `{1..5}` aralığı · `[12]` karakter sınıfı · tırnağı `.tmp`den önce açılıp jokerden
  önce kapanan yazım (`".tmp/<ad>"*`) · tırnak içinde jokerle başlayan (`.tmp/"* <ad>"`) ya da ikilenmiş
  tırnaklı (`.tmp/""<ad>""`) yazım · `?` ile eşlenen `İ` (iki karakter sayılır) · HTML varlığı (`&amp;`) ·
  ada bitişik yazılan metin (`<ad>+…`, `<ad>=…`, `<ad>...sonra`: daha uzun bir ad sayılır). Joker yalnız
  çapada geçerlidir, belge bağı uyarısı üretmez. Şüphede yön KORUMAKTIR.
  TERS BAĞ: proje ağacında (derinlik `TERS_DERINLIK`, bağ izlenmeden, `.git`/`node_modules`
  içine girilmeden, aday alt ağaçları hariç) ve `<proje.parent>/.wt/<proje>/` worktree'lerinde
  hedefi bir adayın İÇİNDE olan bağ varsa aday KORUNUR (silmek o bağı kırardı). Tarama
  `TERS_GIRDI_TAVANI`'na takılırsa `--sil` TAMAMEN reddedilir (kısmi tarama = kanıt yok).
  BELGE BAĞI: git'te izlenen `*.md` dosyalarında adayın `.tmp/<ad>` yolu geçiyorsa aday SİLİNEBİLİR
  ama "kırılacak referans: dosya:satır" listelenir (silmeden önce görünsün diye).
  ÖLÇÜLEMEYEN (alt ağaç okunamadı) girdi aday değildir — mtime bilinmiyorsa silinmez.

⛔⛔ BAĞ GÜVENLİĞİ (junction / symlink / reparse point; dangling dahil): hiçbir bağın İÇİNE
  girilmez; bağ olan girdi yalnız BAĞ olarak kaldırılır (Windows'ta dizin bağı `os.rmdir`, diğerleri
  `os.unlink`), hedef çözülmez ve silinmez. Bağ tespiti YALNIZ `lstat` ile: POSIX `S_ISLNK` +
  Windows `FILE_ATTRIBUTE_REPARSE_POINT`. Ölçüldü (Python 3.11.9, Windows, 2026-12-13): junction'da
  `os.path.islink` False · `DirEntry.is_dir(follow_symlinks=False)` True · `lstat` S_ISDIR True ·
  reparse bayrağı True; hedefi silinmiş junction'da `os.path.exists`/`isdir` False, `lexists` True
  ⇒ `exists`/`isdir`/`islink`'e güvenilmez. `shutil.rmtree` KULLANILMAZ (davranışı sürüme bağlı);
  yürüyüş bu dosyadadır. Kapsam denetimi bağın HEDEFİYLE değil bağın KENDİ yoluyla yapılır
  (ebeveyn realpath + ad): dangling bağın realpath'i keyfi bir yere çözülebilir.

ÇIKIŞ: 0 iş tamam (aday 0 da olabilir) · 2 kullanım / ön koşul reddi · 1 beklenmeyen hata.
KAPSAM BEYANI her çıktıda basılır (en çok sıfır-aday anında): neye BAKMADIĞI dahil.
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import stat
import subprocess
import sys
import time
import unicodedata
from pathlib import Path
from typing import Iterator
from urllib.parse import unquote

for _akis in (sys.stdout, sys.stderr):
    try:
        _akis.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:
        pass

PLAN_ADI = "gecici-temizlik-plan.json"
PLAN_OMRU_DK = 120
VARSAYILAN_GUN = 7
TMP_DIZINI = ".tmp"
IS_DIZINI = "is"
# ⛔ SİLME ALANI — TEK SABİT: aday yalnız bu köklerin DOĞRUDAN alt girdisi olabilir (proje köküne
# göre parça listesi). `.tmp` ve `.tmp/is` kendileri asla aday değildir.
IZINLI_SILME_KOKLERI: tuple[tuple[str, ...], ...] = ((TMP_DIZINI,), (TMP_DIZINI, IS_DIZINI))
IS_AD_RE = re.compile(r"^\d{4}-\d{2}-\d{2}-.+$")
BETIK_ARGV0 = "core/scripts/gecici_temizlik.py"
SIL_KOMUTU = "python " + BETIK_ARGV0 + " --sil"
# İzin kuralı bu biçimlerden birinin ÖNEKİ olmalı (şablon + proje `permissions.ask` dördünü
# de taşır — lider 2026-12-13); yorumlayıcı sözcüğü argv'de görünmediği için araç bunu ayırt edemez.
SIL_KOMUT_BICIMLERI = tuple(f"{y} {BETIK_ARGV0} --sil" for y in ("python", "python3", "py", "py -3"))
ONERILEN_KURAL = "Bash(" + SIL_KOMUTU + ":*)"
TERS_DERINLIK = 8
TERS_GIRDI_TAVANI = 400_000
TERS_ATLANAN_DIZIN = (".git", "node_modules")
_REPARSE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
_DIZIN_ATTR = getattr(stat, "FILE_ATTRIBUTE_DIRECTORY", 0x10)

# ── SINIFLAMA — `.tmp` kökündeki adların sınıfı (desen, sınıf, gerekçe) ────────────────────
# KORU        = araç durumu/önbelleği; asla aday değil.
# YASA-BAGLI  = araç tanıyor ama durum taşımıyor; normal aday kuralına (yaş) tabi.
# Kaynak: `koru_taramasi()` çıktısı (2026-12-13) + lider kararları (aynı gün). Tarama yeni bir
# ad bulursa fixture FAIL verir — buraya sınıfıyla ekle.
SINIFLAMA: tuple[tuple[str, str, str], ...] = (
    ("recall-index.json", "KORU", "build_recall_index / recall_inject JIT-recall indeksi"),
    ("recall-index.status", "KORU", "recall_inject görünürlük kaydı (gün-sonu gözlemi okur)"),
    ("recall-index.lock", "KORU", "recall_inject eşzamanlılık kilidi"),
    ("recall-shown", "KORU", "recall_inject oturum bastırma kaydı"),
    ("instructions-loaded.log", "KORU", "instructions_loaded_log; session_start + inspector okur"),
    ("config-changes.log", "KORU", "config_change_guard denetim izi"),
    ("sapgui-audit.jsonl", "KORU", "init_project sap-gui MCP denetim izi"),
    (".core_fetch_cache.json", "KORU", "session_start fetch throttle önbelleği"),
    ("inspector-*", "KORU", "inspector baseline + rapor (session_start 'detay şurada' der)"),
    ("watchdog-*", "KORU", "watchdog izleri (brif kararı)"),
    ("claude_watchdog", "KORU", "watchdog heartbeat dizini (brif kararı)"),
    ("sap_scratch", "KORU", "sap_client yerel kopya alanı"),
    ("brifing-lint-debug.log", "KORU", "watchdog_launch teşhis günlüğü"),
    (PLAN_ADI, "KORU", "bu aracın kendi plan dosyası"),
    (IS_DIZINI, "KORU", "yeni düzenin kökü; yalnız alt klasörleri aday olur"),
    (".hook_docstd_*", "YASA-BAGLI",
     "post_validate oturum işaretçisi; eski = ölü oturum (lider kararı 2026-12-13)"),
    (".hook_infraexpress_*", "YASA-BAGLI",
     "post_validate oturum işaretçisi; eski = ölü oturum (lider kararı 2026-12-13)"),
    ("parity-*.json", "YASA-BAGLI", "/core-guncelle her turda yeniden üretir (lider kararı 2026-12-13)"),
    ("battery", "YASA-BAGLI", "tests/run_battery ham çıktısı; her koşumda yeniden yazılır (lider onayı)"),
    ("fm_okuma_where_used_kum", "YASA-BAGLI", "fixture kumu (run_battery yorumunda atıf); her koşumda kurulur"),
    ("ix_doctor_smoke.txt", "YASA-BAGLI", "ix_doctor smoke çıktısı; her koşumda üzerine yazılır, durum taşımaz"),
    ("classrun-research.md", "YASA-BAGLI", "yalnız sap_client docstring'inde kanıt atfı; araç yazmaz"),
    ("x", "YASA-BAGLI", "guard_conformance test yükü literali (`rm -rf .tmp/x`); gerçek dosya değil"),
    ("node_modules", "YASA-BAGLI",
     "yalnız muaf-segment düz yazısı (fetch_ui_source `ref_docs/docs/.tmp/node_modules`); "
     "hiçbir araç .tmp altına node_modules kurmaz (tarama 2026-12-13)"),
    ("legacy", "YASA-BAGLI", "yalnız muaf-segment düz yazısı (_pbe_ui `ref_docs/docs/.tmp/legacy/…`)"),
)


class Red(Exception):
    """Kullanım / ön koşul reddi → exit 2."""


# ── yardımcılar ──────────────────────────────────────────────────────────────────────────────
def proje_koku() -> Path:
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def _nc(s: str) -> str:
    return os.path.normcase(os.path.normpath(s))


def _altinda(yol: str, kok: str) -> bool:
    """normcase'li `yol`, `kok`un altında ya da ona eşit mi."""
    try:
        return os.path.commonpath([yol, kok]) == kok
    except ValueError:  # farklı sürücü
        return False


def sinif(ad: str) -> tuple[str, str] | None:
    """`.tmp` kökündeki ad için (sınıf, gerekçe) — tabloda yoksa None."""
    a = ad.casefold()
    for desen, snf, gerekce in SINIFLAMA:
        if fnmatch.fnmatchcase(a, desen.casefold()):
            return snf, gerekce
    return None


def koru_mu(ad: str) -> str | None:
    s = sinif(ad)
    return s[1] if s and s[0] == "KORU" else None


def koru_desenleri() -> list[str]:
    return [d for d, s, _ in SINIFLAMA if s == "KORU"]


def _bag_mi_st(st: os.stat_result) -> bool:
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & _REPARSE)


def bag_mi(p: str | os.PathLike) -> bool:
    try:
        return _bag_mi_st(os.lstat(p))
    except OSError:
        return False


def bag_konumu(p: str | os.PathLike) -> str:
    """Bağın KENDİ yolu: ebeveyn realpath + ad (bağın kendisi çözülmez)."""
    p = os.fspath(p)
    return _nc(os.path.join(os.path.realpath(os.path.dirname(os.path.abspath(p))),
                            os.path.basename(p)))


def bag_hedefi(p: str) -> str:
    """Bağın hedef metni (çözülmeden; `\\\\?\\` öneki atılır). Okunamazsa '?'."""
    try:
        h = os.readlink(p)
    except (OSError, ValueError):
        return "?"
    for on in ("\\\\?\\", "\\??\\"):
        if h.startswith(on):
            h = h[len(on):]
    if not os.path.isabs(h):
        h = os.path.join(os.path.dirname(p), h)
    return h


def icinde_mi(p: str | os.PathLike, kok_rp: str) -> bool:
    """`p` (bağsa bağın KONUMU) `kok_rp` altında mı (eşit değil)."""
    yol = bag_konumu(p)
    kok = _nc(kok_rp)
    return yol != kok and _altinda(yol, kok)


def izinli_mi(parca: list[str]) -> bool:
    """`.tmp`'ye göre parça listesi izinli silme alanında mı (IZINLI_SILME_KOKLERI)."""
    tam = (TMP_DIZINI, *parca)
    if any(x in ("", ".", "..") or "/" in x or "\\" in x or ":" in x for x in parca):
        return False
    for kok in IZINLI_SILME_KOKLERI:
        if len(tam) == len(kok) + 1 and tuple(x.casefold() for x in tam[:-1]) == kok:
            son = tam[-1]
            if son.casefold() == IS_DIZINI and kok == (TMP_DIZINI,):
                return False  # `.tmp/is` kendisi
            if kok == (TMP_DIZINI, IS_DIZINI) and not IS_AD_RE.match(son):
                return False
            return True
    return False


def olc(p: str) -> dict:
    """En-yeni mtime + boyut — bağların İÇİNE girmeden. Okunamayan alt ağaç → hata sayılır."""
    st = os.lstat(p)
    sonuc = {"mtime": st.st_mtime, "boyut": 0, "dosya": 0, "bag": 0, "hata": 0,
             "tur": "dosya"}
    if _bag_mi_st(st):
        sonuc.update(bag=1, tur="bag")
        return sonuc
    if not stat.S_ISDIR(st.st_mode):
        sonuc.update(boyut=st.st_size, dosya=1)
        return sonuc
    sonuc["tur"] = "klasor"
    yigin = [p]
    while yigin:
        d = yigin.pop()
        try:
            with os.scandir(d) as it:
                girdiler = list(it)
        except OSError:
            sonuc["hata"] += 1
            continue
        for e in girdiler:
            try:
                est = e.stat(follow_symlinks=False)
            except OSError:
                sonuc["hata"] += 1
                continue
            sonuc["mtime"] = max(sonuc["mtime"], est.st_mtime)
            if _bag_mi_st(est):
                sonuc["bag"] += 1
            elif stat.S_ISDIR(est.st_mode):
                yigin.append(e.path)
            else:
                sonuc["boyut"] += est.st_size
                sonuc["dosya"] += 1
    return sonuc


# ── ön koşullar ──────────────────────────────────────────────────────────────────────────────
def on_kosul(proj: Path) -> None:
    rp = _nc(os.path.realpath(proj))
    if os.path.dirname(rp) == rp:
        raise Red(f"proje kökü bir sürücü kökü: {proj}")
    try:
        ev = _nc(os.path.realpath(Path.home()))
    except Exception:
        ev = None
    if ev and rp == ev:
        raise Red(f"proje kökü kullanıcı ev dizini: {proj}")
    if not (os.path.lexists(proj / ".git") or (proj / "project.yaml").is_file()):
        raise Red(f"proje kökü kanıtlanamıyor (.git ya da project.yaml yok): {proj}")
    tmp = proj / TMP_DIZINI
    if os.path.lexists(tmp):
        if bag_mi(tmp):
            raise Red(f"{tmp} bir bağ (junction/symlink) — araç bağ hedefinde çalışmaz")
        trp = _nc(os.path.realpath(tmp))
        if trp == rp or not _altinda(trp, rp):
            raise Red(f"{tmp} realpath'i proje kökü dışında: {trp}")
        if not tmp.is_dir():
            raise Red(f"{tmp} dizin değil")


# ── çapa · belge referansı · ters bağ ────────────────────────────────────────────────────────
CAPA_RE = re.compile(r"\.tmp[/\\]+([^\s`'\"()\[\]<>|,;]+)")


def _atif_anahtari(grup: str) -> str | None:
    """`.tmp/<…>` atfının aday anahtarı: kök ad ya da `is/<ad>` (casefold)."""
    parca = [x for x in re.split(r"[/\\]+", grup) if x]
    if not parca:
        return None
    ilk = parca[0].rstrip(".:")
    if not ilk:
        return None
    if ilk.casefold() == IS_DIZINI:
        if len(parca) > 1 and parca[1].rstrip(".:"):
            return IS_DIZINI + "/" + parca[1].rstrip(".:").casefold()
        return None
    return ilk.casefold()


# Issue #493: CAPA_RE adı metinden okur ve ayraçta keser (`benim rapor` → `benim`). Aşağıdaki ikinci yol
# adayın gerçek adını metinde arar; birinciye EKTİR — birincinin koruduğu hiçbir şeyi düşürmez.
ATIF_RE = re.compile(r"\.tmp[/\\]+")
# Adın ardından bunlar geliyorsa metindeki ad daha uzundur (`a` ↔ `a-b`, `a.txt`). Cümle sonu noktası,
# `dosya:satır` iki noktası, boşluk ve ayraçlar adı bitirir.
AD_DEVAM_RE = re.compile(r"[-._+=@$%&~^]*(?:[^\W_]|[\u0300-\u036f])")
# Desende ayrıca `{` ve `*` adı sürdürür (`*-*.md` → `*` orada bitmez); `?` cümle sonu da olabilir.
_DESEN_DEVAM_RE = re.compile(r"[-._+=@$%&~^?]*(?:[^\W_]|[\u0300-\u036f*{])")
_SUSLU_DEVAM_RE = re.compile(r"[-._+=@$%&~^]*(?:[^\W_]|[\u0300-\u036f{])")
_KACIS_RE = re.compile(r"\\([^\w/\\]|_)")
# Tırnağın ardında yalnız joker varsa (`".tmp/"*`) tırnaksız biçim bütün `.tmp`yi korurdu — üretilmez.
_TIRNAK_RE = re.compile(r"((?:is[/\\]+)?)([\"'])(?![\s\"']|[*?]+[.:]?(?:[\s\"'`,;)\]|<>/\\]|$))(.*?)(\2|$)", re.I | re.S)
_BOLGE_RE = re.compile(r"[{}/\\`\"<>|]")
_KUYRUK_TAVANI = 2400   # en uzun ad 255 karakter; %XX kodlu UTF-8 dahil sığar
_BOLGE_TAVANI = 20_000  # `{x,y}` listesi uzun olabilir; aşılırsa kesilen yer `*` sayılır (korur)
_SUSLU_DERINLIK = 20
_BITTI = {-1}  # `_ilerle`: ad, `{x/f.txt,y}` seçeneğinin içinde bitti


def _sade(s: str) -> str:
    """Karşılaştırma biçimi: NFC + casefold, boşluk koşusu → tek boşluk, ayraç koşusu → `/`."""
    s = unicodedata.normalize("NFC", unicodedata.normalize("NFC", s).casefold())
    return re.sub(r"[/\\]+", "/", re.sub(r"\s+", " ", s))


def _desen_bolgesi(t: str) -> str:
    """`.tmp/` ardındaki metnin joker / `{x,y}` aranacak kısmı: adın (`is/` altında ikinci parçanın) bittiği yere dek."""
    derin = 0
    for m in _BOLGE_RE.finditer(t):
        c, i = m[0], m.start()
        if c == "{":
            derin += 1
        elif c == "}":
            derin = max(0, derin - 1)
        elif c == "`" or (not derin and not (c in "/\\" and t[:i].rstrip("/\\").casefold() == IS_DIZINI)):
            return t[:i]
    return t


def _parcala(bolge: str, kesik: bool) -> list:
    """Desen bölgesi → [(parça, bölgedeki bitiş)]; parça tek karakter ya da `{x,y}` seçenek listesidir.

    Süslü parantez metne AÇILMAZ (açılım üsteldir); eşleme `_ilerle` ile parçalar üzerinde yürür."""
    yigin: list[list[tuple[int, list]]] = [[(0, [])]]  # düzey → seçenekler (başlangıç, parçalar)

    def duz_yaz(secenekler: list[tuple[int, list]]) -> None:  # grup değilmiş: `{` ve `,` karakter olarak kalır
        for bas, parcalar in secenekler:
            yigin[-1][-1][1].extend([(bolge[bas - 1], bas), *parcalar])

    for i, c in enumerate(bolge, 1):
        if c == "{" and len(yigin) <= _SUSLU_DERINLIK:
            yigin.append([(i, [])])
        elif c == "," and len(yigin) > 1:
            yigin[-1].append((i, []))
        elif c == "}" and len(yigin) > 1:
            secenekler = yigin.pop()
            if len(secenekler) > 1:
                yigin[-1][-1][1].append(([s for _b, p in secenekler for s in (p, _kirp(p))], i))
            else:
                duz_yaz(secenekler)
                yigin[-1][-1][1].append((c, i))
        else:
            yigin[-1][-1][1].append((c, i))
    if kesik:
        return [*yigin[0][0][1], ("*", len(bolge))]
    while len(yigin) > 1:
        duz_yaz(yigin.pop())
    return yigin[0][0][1]


def _kirp(parcalar: list) -> list:
    """Seçeneğin başındaki/sonundaki boşluk ve tırnak atılmış hâli (`{x, "y z"}`); ham hâli de seçenektir."""
    b, s = 0, len(parcalar)
    while b < s and parcalar[b][0] in (" ", '"', "'"):
        b += 1
    while s > b and parcalar[s - 1][0] in (" ", '"', "'"):
        s -= 1
    return parcalar[b:s]


def _ilerle(ad: str, konumlar: set[int], parca: str | list, joker: bool, bolge: str) -> set[int]:
    """Adın `konumlar`ından bu parça okunduktan sonra varılabilen konumlar; ad seçenek içinde bittiyse `_BITTI`."""
    if isinstance(parca, list):
        varilan: set[int] = set()
        devam = _DESEN_DEVAM_RE if joker else _SUSLU_DEVAM_RE
        for secenek in parca:
            k = konumlar
            for i, (p, son) in enumerate(secenek):
                if len(ad) in k and isinstance(p, str) and (i or p == "/") and not devam.match(bolge, son - 1):
                    return _BITTI
                k = _ilerle(ad, k, p, joker, bolge)
                if k is _BITTI:
                    return k
                if not k:
                    break
            varilan |= k
        return varilan
    if parca == "*" and joker:
        return set(range(min(konumlar), len(ad) + 1))
    return {k + 1 for k in konumlar if k < len(ad) and (ad[k] == parca or (parca == "?" and joker))}


def _desene_uyar(sade_ad: str, desen: tuple[str, list], joker: bool) -> bool:
    """Ad, desen bölgesinin başındaki bir parça dizisine uyuyor ve orada bitiyor mu."""
    bolge, parcalar = desen
    devam = _DESEN_DEVAM_RE if joker else _SUSLU_DEVAM_RE
    konumlar = {0}
    for parca, son in parcalar:
        konumlar = _ilerle(sade_ad, konumlar, parca, joker, bolge)
        if konumlar is _BITTI:
            return True
        if not konumlar:
            return False
        if len(sade_ad) in konumlar and not devam.match(bolge, son):
            return True
    return False


def _kuyruk_bicimleri(ham: str) -> set[str]:
    """`.tmp/` ardındaki metnin okunabileceği biçimler: olduğu gibi · kaçışsız · %XX çözülmüş · tırnaksız."""
    bicim = {ham, _KACIS_RE.sub(r"\1", ham)}
    bicim |= {unquote(t) for t in bicim}
    tirnakli = [t for t in bicim if _TIRNAK_RE.match(t)]  # `"ad"/f` (kapanış adı bitirir) · `"ad"*` (kapanış da düşer)
    return bicim | {_TIRNAK_RE.sub(y, t, count=1) for t in tirnakli for y in (r"\1\3\4", r"\1\3")}


def _atiflar(metin: str) -> Iterator[tuple[int, str | tuple[str, list], str]]:
    """Metindeki `.tmp/<…>` atıfları → (satır no, desen, kuyruk).

    `desen` metinse CAPA_RE'nin okuduğu ad (fnmatch), demetse joker / `{x,y}` parçaları; boşsa yalnız kuyruk aranır."""
    satirlar = metin.splitlines()
    for no, satir in enumerate(satirlar, 1):
        for m in CAPA_RE.finditer(satir):
            a = _atif_anahtari(m.group(1))
            if a:
                yield no, a, ""
        for m in ATIF_RE.finditer(satir):
            ham = satir[m.end():m.end() + _BOLGE_TAVANI]
            kesik = len(satir) - m.end() > _BOLGE_TAVANI
            if not kesik and no < len(satirlar):  # ad satır sonunda boşluktan bölünmüş olabilir (alıntı `>` atılır)
                ham += "\n" + satirlar[no][:_KUYRUK_TAVANI].lstrip(" \t>")
            for t in _kuyruk_bicimleri(ham):
                bolge = _desen_bolgesi(t)
                desen: str | tuple[str, list] = ""
                if re.search(r"[*?{]", bolge):
                    bolge_kesik = kesik and len(bolge) == len(t)
                    bolge = re.sub(r"\*+", "*", _sade(bolge))
                    desen = (bolge, _parcala(bolge, bolge_kesik))
                yield no, desen, _sade(t[:_KUYRUK_TAVANI])


def _kuyrukta(sade_ad: str, kuyruk: str) -> bool:
    """Ad kuyruğun başında mı ve orada bitiyor mu (`_sade` biçimleri)."""
    if not kuyruk.startswith(sade_ad):
        return False
    return not AD_DEVAM_RE.match(kuyruk, len(sade_ad))


def capa_dosyalari(proj: Path) -> tuple[list[Path], list[str]]:
    gov = proj / "governance"
    bulunan: list[Path] = []
    if gov.is_dir():
        bulunan += sorted(gov.glob("*-RESUME.md"))
        bulunan += sorted(gov.glob("OTONOM-*.md"))
        d = gov / "deferred-triggers.md"
        if d.is_file():
            bulunan.append(d)
    yok = []
    if not any(p.name.endswith("-RESUME.md") for p in bulunan):
        yok.append("governance/*-RESUME.md")
    if not (gov / "deferred-triggers.md").is_file():
        yok.append("governance/deferred-triggers.md")
    if not any(p.name.startswith("OTONOM-") for p in bulunan):
        yok.append("governance/OTONOM-*.md")
    return bulunan, yok


def capa_desenleri(proj: Path) -> tuple[list[tuple], list[str], list[str]]:
    """Çapa dosyalarındaki `.tmp/<ad>` atıfları → [(desen, kaynak, kuyruk)] (`_atiflar`) + okunan + yok."""
    dosyalar, yok = capa_dosyalari(proj)
    desenler: list[tuple] = []
    for f in dosyalar:
        try:
            metin = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            yok.append(f"{f.name} (okunamadı)")
            continue
        desenler += [(d, f.name, kuyruk) for _no, d, kuyruk in _atiflar(metin)]
    return desenler, [str(f.relative_to(proj)).replace("\\", "/") for f in dosyalar], yok


def capali_mi(anahtar: str, desenler: list[tuple]) -> str | None:
    a, sade = anahtar.casefold(), _sade(anahtar)
    for d, kaynak, kuyruk in desenler:
        if (_desene_uyar(sade, d, joker=True) if isinstance(d, tuple) else a == d or fnmatch.fnmatchcase(a, d)) \
                or (kuyruk and _kuyrukta(sade, kuyruk)):
            return kaynak
    return None


def belge_referanslari(proj: Path, anahtarlar: list[str]) -> tuple[dict[str, list[str]], str]:
    """git'te İZLENEN `*.md` dosyalarında adaylara `.tmp/<ad>` atfı → {anahtar: [dosya:satır]}."""
    if not anahtarlar:
        return {}, "belge bağları: aday yok, bakılmadı"
    try:
        r = subprocess.run(["git", "-C", str(proj), "ls-files", "-z", "--", "*.md"],
                           capture_output=True, timeout=30)
    except Exception as e:
        return {}, f"belge bağları ÖLÇÜLEMEDİ (git çalışmadı: {type(e).__name__})"
    if r.returncode != 0:
        return {}, "belge bağları ÖLÇÜLEMEDİ (git deposu değil ya da ls-files hata)"
    adaylar = [(a, a.casefold(), _sade(a)) for a in anahtarlar]
    sonuc: dict[str, list[str]] = {}
    dosyalar = [x for x in r.stdout.decode("utf-8", "replace").split("\0") if x]
    for rel in dosyalar:
        try:
            metin = (proj / rel).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if ".tmp" not in metin:
            continue
        for no, desen, kuyruk in _atiflar(metin):
            for asil, ad, sade in adaylar:
                if (_desene_uyar(sade, desen, joker=False) if isinstance(desen, tuple) else desen == ad) \
                        or (kuyruk and _kuyrukta(sade, kuyruk)):
                    liste = sonuc.setdefault(asil, [])
                    if f"{rel}:{no}" not in liste:  # aynı satırda iki atıf tek referanstır
                        liste.append(f"{rel}:{no}")
    return sonuc, f"belge bağları: git'te izlenen {len(dosyalar)} .md tarandı"


def ters_bag_taramasi(proj: Path, aday_yollari: dict[str, str]) -> tuple[dict[str, list[str]], dict]:
    """Hedefi bir adayın İÇİNDE olan bağlar → {anahtar: ["<bag> → <hedef>"]} + kapsam bilgisi.

    Kökler: proje kökü + `<proje.parent>/.wt/<proje.name>/*` worktree'leri. Bağ izlenmez,
    `.git`/`node_modules` içine girilmez, aday alt ağaçlarına girilmez (onlar zaten silinecek)."""
    # Adayın KENDİ konumu (bağ olan adayda hedefi DEĞİL): bağ adayın realpath'i dışarıyı
    # gösterir; oraya işaret eden ilgisiz bir bağ (ör. proje `core` bağı) adayı yanlışlıkla korurdu.
    aday_rp = {k: bag_konumu(v) for k, v in aday_yollari.items()}
    aday_konum = list(aday_rp.values())
    koklar = [str(proj)]
    wt = proj.parent / ".wt" / proj.name
    if wt.is_dir() and not bag_mi(wt):
        try:
            koklar += sorted(e.path for e in os.scandir(wt)
                             if not bag_mi(e.path) and os.path.isdir(e.path))
        except OSError:
            pass
    bilgi = {"koklar": koklar, "derinlik": TERS_DERINLIK, "girdi": 0, "bag": 0, "kismi": False,
             "okunamayan": 0}
    sonuc: dict[str, list[str]] = {}
    if not aday_yollari:
        return sonuc, bilgi
    for kok in koklar:
        yigin = [(kok, 0)]
        while yigin:
            d, derin = yigin.pop()
            try:
                with os.scandir(d) as it:
                    girdiler = list(it)
            except OSError:
                bilgi["okunamayan"] += 1
                continue
            for e in girdiler:
                bilgi["girdi"] += 1
                if bilgi["girdi"] > TERS_GIRDI_TAVANI:
                    bilgi["kismi"] = True
                    return sonuc, bilgi
                try:
                    est = e.stat(follow_symlinks=False)
                except OSError:
                    bilgi["okunamayan"] += 1
                    continue
                konum = None
                if _bag_mi_st(est):
                    bilgi["bag"] += 1
                    konum = bag_konumu(e.path)
                    if any(konum == a or _altinda(konum, a) for a in aday_konum):
                        continue  # bağın kendisi bir adayın içinde: birlikte gider
                    hedef = bag_hedefi(e.path)
                    hedefler = {_nc(hedef)} if hedef != "?" else set()
                    try:
                        hedefler.add(_nc(os.path.realpath(e.path)))
                    except (OSError, ValueError):
                        pass
                    for k, a in aday_rp.items():
                        if any(h == a or _altinda(h, a) for h in hedefler):
                            sonuc.setdefault(k, []).append(f"{e.path} → {hedef}")
                    continue
                if stat.S_ISDIR(est.st_mode) and derin + 1 < TERS_DERINLIK \
                        and e.name not in TERS_ATLANAN_DIZIN:
                    konum = _nc(e.path)
                    if any(konum == a or _altinda(konum, a) for a in aday_konum):
                        continue
                    yigin.append((e.path, derin + 1))
    return sonuc, bilgi


# ── tarama ───────────────────────────────────────────────────────────────────────────────────
def tara(proj: Path, gun: int, simdi: float) -> dict:
    tmp = proj / TMP_DIZINI
    esik = simdi - gun * 86400
    desenler, capa_okunan, capa_yok = capa_desenleri(proj)
    r = {"proje": str(proj), "tmp": str(tmp), "gun": gun, "esik": esik, "adaylar": [],
         "korunan": [], "capa_okunan": capa_okunan, "capa_yok": capa_yok, "tmp_var": False,
         "ters": {}, "belge_kapsam": "belge bağları: aday yok, bakılmadı"}
    if not os.path.lexists(tmp):
        return r
    r["tmp_var"] = True
    yollar: dict[str, str] = {}

    def degerlendir(yol: str, anahtar: str, duzen: str) -> None:
        kaynak = capali_mi(anahtar, desenler)
        if kaynak:
            r["korunan"].append({"yol": anahtar, "sebep": "capa", "ayrinti": kaynak})
            return
        try:
            o = olc(yol)
        except OSError as e:
            r["korunan"].append({"yol": anahtar, "sebep": "olculemedi", "ayrinti": str(e)})
            return
        if o["hata"]:
            r["korunan"].append({"yol": anahtar, "sebep": "olculemedi",
                                 "ayrinti": f"{o['hata']} alt girdi okunamadı"})
            return
        if o["mtime"] >= esik:
            r["korunan"].append({"yol": anahtar, "sebep": "yeni",
                                 "ayrinti": time.strftime("%Y-%m-%d", time.localtime(o["mtime"]))})
            return
        a = {"yol": anahtar, "tur": o["tur"], "boyut": o["boyut"], "dosya": o["dosya"],
             "en_yeni_mtime": o["mtime"], "duzen": duzen, "referans": []}
        if o["tur"] == "bag":
            a["hedef"] = bag_hedefi(yol)
        r["adaylar"].append(a)
        yollar[anahtar] = yol

    for e in sorted(os.scandir(tmp), key=lambda x: x.name.casefold()):
        ad = e.name
        if ad.casefold() == IS_DIZINI:
            if bag_mi(e.path) or not os.path.isdir(e.path):
                r["korunan"].append({"yol": ad, "sebep": "arac",
                                     "ayrinti": "is/ bağ ya da dizin değil — girilmedi"})
                continue
            for c in sorted(os.scandir(e.path), key=lambda x: x.name.casefold()):
                anahtar = IS_DIZINI + "/" + c.name
                if not IS_AD_RE.match(c.name):
                    r["korunan"].append({"yol": anahtar, "sebep": "bicim-disi",
                                         "ayrinti": "ad <YYYY-MM-DD>-<konu> değil"})
                    continue
                degerlendir(c.path, anahtar, "is")
            continue
        gerekce = koru_mu(ad)
        if gerekce:
            r["korunan"].append({"yol": ad, "sebep": "arac", "ayrinti": gerekce})
            continue
        degerlendir(e.path, ad, "kok")

    ters, bilgi = ters_bag_taramasi(proj, yollar)
    r["ters"] = bilgi
    if ters:
        kalan = []
        for a in r["adaylar"]:
            if a["yol"] in ters:
                r["korunan"].append({"yol": a["yol"], "sebep": "ters-bag",
                                     "ayrinti": "şu bağ buraya işaret ediyor: "
                                                + " · ".join(ters[a["yol"]][:3])})
            else:
                kalan.append(a)
        r["adaylar"] = kalan
    refs, r["belge_kapsam"] = belge_referanslari(proj, [a["yol"] for a in r["adaylar"]])
    for a in r["adaylar"]:
        a["referans"] = refs.get(a["yol"], [])
    return r


# ── silme ────────────────────────────────────────────────────────────────────────────────────
def _bag_kaldir(p: str, st: os.stat_result) -> None:
    if os.name == "nt" and getattr(st, "st_file_attributes", 0) & _DIZIN_ATTR:
        os.rmdir(p)  # junction / dizin symlink'i: yalnız bağ kalkar, hedefe dokunulmaz
    else:
        os.unlink(p)


def _yazilabilir_yap(p: str, st: os.stat_result) -> None:
    """Silinecek GERÇEK dizini yazılabilir yapar (bağ için ÇAĞRILMAZ — `os.chmod` bağı izler).
    Windows: `R` niteliğindeki dizin `os.rmdir`'de WinError 5 verir · POSIX: yazma biti olmayan
    dizindeki çocuk silinemez. Mevcut bitler korunur (`| S_IWRITE`); içerik silinmez.
    Desen: team_setup `_agac_sil` (Issue #284). Vaka 2026-12-13: 43 klasör iskeleti kaldı."""
    if os.name == "nt":
        salt_okur = bool(getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_READONLY)
    else:
        salt_okur = not (st.st_mode & stat.S_IWUSR)
    if salt_okur:
        os.chmod(p, st.st_mode | stat.S_IWRITE)


def kaldir(p: str, kok_rp: str, hatalar: list[str], baglar: list[str] | None = None) -> int:
    """Bağ-güvenli özyinelemeli silme; silinen bayt sayısını döndürür. Hata → listeye, devam.
    `baglar`: kaldırılan her bağ için "<bag> → <hedef>" eklenir."""
    if not icinde_mi(p, kok_rp):
        hatalar.append(f"{p}: .tmp dışına çözülüyor — dokunulmadı")
        return 0
    try:
        st = os.lstat(p)
    except OSError as e:
        hatalar.append(f"{p}: {e}")
        return 0
    try:
        if _bag_mi_st(st):
            hedef = bag_hedefi(p)
            _bag_kaldir(p, st)
            if baglar is not None:
                baglar.append(f"{p} → {hedef}")
            return 0
        if stat.S_ISDIR(st.st_mode):
            silinen = 0
            _yazilabilir_yap(p, st)  # salt okunur dizin: çocuk silme + rmdir için (bağ değil — yukarıda ayrıldı)
            with os.scandir(p) as it:
                cocuklar = [c.path for c in it]
            for c in cocuklar:
                silinen += kaldir(c, kok_rp, hatalar, baglar)
            os.rmdir(p)
            return silinen
        try:
            os.unlink(p)
        except PermissionError:
            os.chmod(p, stat.S_IWRITE | stat.S_IREAD)  # salt-okunur dosya (ör. .git paketleri)
            os.unlink(p)
        return st.st_size
    except OSError as e:
        hatalar.append(f"{p}: {e}")
        return 0


# ── izin kuralı ön koşulu ────────────────────────────────────────────────────────────────────
def izin_kurali(proj: Path) -> tuple[str | None, list[str]]:
    """`permissions.ask`'ta `--sil`i kapsayan gecici_temizlik kuralı → (kaynak, notlar)."""
    notlar: list[str] = []
    for ad in ("settings.json", "settings.local.json"):
        f = proj / ".claude" / ad
        if not f.is_file():
            continue
        try:
            veri = json.loads(f.read_text(encoding="utf-8-sig"))
        except Exception as e:
            notlar.append(f".claude/{ad} okunamadı: {e}")
            continue
        ask = ((veri or {}).get("permissions") or {}).get("ask") or []
        for kural in ask if isinstance(ask, list) else []:
            if not isinstance(kural, str):
                continue
            m = re.fullmatch(r"\s*Bash\((.*)\)\s*", kural, re.S)
            if not m:
                continue
            ic = m.group(1).strip()
            if ic.endswith(":*"):
                onek = ic[:-2]
            elif ic.endswith("*"):
                onek = ic[:-1]
            else:
                continue
            onek = onek.rstrip()
            if "gecici_temizlik" in onek and any(b.startswith(onek) for b in SIL_KOMUT_BICIMLERI):
                return f".claude/{ad}: {kural}", notlar
    return None, notlar


# ── plan ─────────────────────────────────────────────────────────────────────────────────────
def plan_yolu(proj: Path) -> Path:
    return proj / TMP_DIZINI / PLAN_ADI


def plan_yaz(proj: Path, r: dict, simdi: float) -> Path:
    p = plan_yolu(proj)
    veri = {"surum": 1, "zaman": simdi,
            "zaman_iso": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(simdi)),
            "proje": _nc(os.path.realpath(proj)), "gun": r["gun"],
            "adaylar": [{k: a[k] for k in ("yol", "tur", "boyut", "en_yeni_mtime", "duzen")}
                        for a in r["adaylar"]]}
    gecici = p.with_name(f"{PLAN_ADI}.{os.getpid()}.yaz")
    gecici.write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(gecici, p)
    return p


def _rel_dogrula(rel: object) -> list[str]:
    """Plan yolu → `.tmp`'ye göre parça listesi; izinli silme alanı dışındaysa Red."""
    if not isinstance(rel, str) or not rel or rel.startswith("/"):
        raise Red(f"plan yolu izinli silme alanı dışında: {rel!r}")
    parca = rel.split("/")
    if not izinli_mi(parca):
        raise Red(f"plan yolu izinli silme alanı dışında: {rel!r}")
    return parca


WIN32_ADRESLENEMEZ = "Win32 yolu başka girdiye çözülür"


def gercek_ad_denetimi(kok_rp: str, parcalar: list[list[str]]) -> tuple[list[str], set[str]]:
    """Plan yollarını `.tmp`'deki GERÇEK girdi adlarıyla BİREBİR (harf duyarlı) karşılaştırır.

    Issue #485: KORU / çapa / ters bağ kararları plan METNİYLE verilir; Windows ise sonda nokta ya da
    boşluk taşıyan adı, 8.3 kısa adı ve harf farkını GERÇEK bir girdiye çözer (`lexists` True) ⇒
    elle yazılmış takma ad korumaları atlatıp gerçek girdiyi siliyordu. Burada her son parça,
    ebeveyn dizinin `os.scandir` ad listesinde birebir aranır; birebir sonrasında plan metni = gerçek
    ad olduğundan sonraki korumalar gerçek adla çalışır. Ara parça yalnız `is` olabilir (izinli_mi);
    `plan_yaz` onu daima `IS_DIZINI` olarak yazar.

    Döner: (takma, adreslenemez)
      takma        birebir değil ama bir girdiye çözülen yollar → çağıran TÜM silmeyi reddeder
      adreslenemez Windows'ta birebir var ama adı sonda '.' / ' ' ile biten girdiler (`\\\\?\\` ile
                   yaratılabilir): normal yol Win32'de normalleşip BAŞKA girdiye çözülür → tek tek
                   atlanır (listeleme bu adı kendisi plana koyabildiği için ret değil)
    Hiçbir girdiye çözülmeyen yol iki listede de yoktur (çağıran "artık yok" der).
    Ad listesi okunamazsa ad birebir sayılamaz → `lexists` True ise takma (fail-closed)."""
    onbellek: dict[str, set[str] | None] = {}

    def adlar(d: str) -> set[str] | None:
        if d not in onbellek:
            try:
                with os.scandir(d) as it:
                    onbellek[d] = {e.name for e in it}
            except OSError:
                onbellek[d] = None
        return onbellek[d]

    takma: list[str] = []
    adreslenemez: set[str] = set()
    for parca in parcalar:
        rel = "/".join(parca)
        dizin = kok_rp
        for ad in parca[:-1]:
            if ad != IS_DIZINI and os.path.lexists(os.path.join(dizin, ad)):
                takma.append(rel)
                break
            dizin = os.path.join(dizin, ad)
        else:
            son = parca[-1]
            mevcut = adlar(dizin)
            if mevcut is not None and son in mevcut:
                if os.name == "nt" and son != son.rstrip(". "):
                    adreslenemez.add(rel)
            elif os.path.lexists(os.path.join(dizin, son)):
                takma.append(rel)
    return takma, adreslenemez


def sil(proj: Path, simdi: float, kip: str) -> dict:
    kaynak, notlar = izin_kurali(proj)
    if not kaynak:
        raise Red("izin kuralı YOK — silme yalnız kullanıcı onayıyla koşar. Projenin "
                  f".claude/settings.json `permissions.ask` listesine ekle: \"{ONERILEN_KURAL}\""
                  + (" · " + " · ".join(notlar) if notlar else ""))
    tmp = proj / TMP_DIZINI
    pf = plan_yolu(proj)
    if not pf.is_file():
        raise Red("plan yok — önce listele: python " + BETIK_ARGV0)
    try:
        plan = json.loads(pf.read_text(encoding="utf-8"))
    except Exception as e:
        raise Red(f"plan okunamadı: {e}")
    if not isinstance(plan, dict) or plan.get("surum") != 1:
        raise Red("plan biçimi tanınmıyor")
    if plan.get("uygulandi"):
        raise Red("plan zaten uygulandı — yeniden listele")
    try:
        yas_dk = (simdi - float(plan["zaman"])) / 60
        gun = int(plan["gun"])
    except Exception:
        raise Red("plan zaman/gün alanı geçersiz")
    if yas_dk > PLAN_OMRU_DK or yas_dk < -5:
        raise Red(f"plan {yas_dk:.0f} dk eski (sınır {PLAN_OMRU_DK} dk) — yeniden listele")
    if gun < 1:
        raise Red("plan gün eşiği geçersiz")
    if plan.get("proje") != _nc(os.path.realpath(proj)):
        raise Red("plan başka bir projeye ait")
    adaylar = plan.get("adaylar")
    if not isinstance(adaylar, list):
        raise Red("plan aday listesi geçersiz")
    # ⛔ Silmeden ÖNCE: tek yol izinli alan dışındaysa TÜM silme reddedilir (elle düzenlenmiş plan).
    parcalar = [_rel_dogrula(a.get("yol") if isinstance(a, dict) else None) for a in adaylar]
    kok_rp = os.path.realpath(tmp)
    # ⛔ Silmeden ÖNCE: plan adı .tmp'deki gerçek adla birebir değil ama bir girdiye çözülüyorsa
    # (sonda nokta/boşluk · 8.3 · harf farkı — Issue #485) TÜM silme reddedilir (elle düzenlenmiş plan).
    takma, adreslenemez = gercek_ad_denetimi(kok_rp, parcalar)
    if takma:
        raise Red("plan yolu .tmp'deki gerçek adla birebir eşleşmiyor (takma ad — elle düzenlenmiş "
                  f"plan): {', '.join(repr(t) for t in takma[:5])}"
                  + (f" (+{len(takma) - 5})" if len(takma) > 5 else "") + " — hiçbir şey silinmedi")
    if kip != "json":
        print(f"PLAN ({len(parcalar)} yol, {pf.name}):")
        for parca in parcalar:
            print(f"  .tmp/{'/'.join(parca)}")

    esik = simdi - gun * 86400
    desenler, capa_okunan, capa_yok = capa_desenleri(proj)
    yollar = {"/".join(p): os.path.join(kok_rp, *p) for p in parcalar
              if "/".join(p) not in adreslenemez and os.path.lexists(os.path.join(kok_rp, *p))}
    ters, bilgi = ters_bag_taramasi(proj, yollar)
    if bilgi["kismi"]:
        raise Red(f"ters bağ taraması {TERS_GIRDI_TAVANI} girdi tavanına takıldı — kanıt yok, "
                  "silme yapılmadı")
    refs, belge_kapsam = belge_referanslari(proj, list(yollar))
    r = {"proje": str(proj), "tmp": str(tmp), "gun": gun, "izin": kaynak, "silinen": [],
         "kismi": [], "atlanan": [], "silinen_bayt": 0, "capa_okunan": capa_okunan,
         "capa_yok": capa_yok, "ters": bilgi, "belge_kapsam": belge_kapsam,
         "plan": ["/".join(p) for p in parcalar], "tmp_var": True}
    for parca in parcalar:
        rel = "/".join(parca)
        p = os.path.join(kok_rp, *parca)
        if rel in adreslenemez:
            r["atlanan"].append({"yol": rel, "sebep": WIN32_ADRESLENEMEZ})
            continue
        if not os.path.lexists(p):
            r["atlanan"].append({"yol": rel, "sebep": "artık yok"})
            continue
        if len(parca) == 2 and bag_mi(os.path.join(kok_rp, IS_DIZINI)):
            r["atlanan"].append({"yol": rel, "sebep": "is/ bir bağ"})
            continue
        if not icinde_mi(p, kok_rp):
            r["atlanan"].append({"yol": rel, "sebep": ".tmp dışına çözülüyor"})
            continue
        if len(parca) == 1 and koru_mu(parca[0]):
            r["atlanan"].append({"yol": rel, "sebep": "KORU"})
            continue
        kaynak_capa = capali_mi(rel, desenler)
        if kaynak_capa:
            r["atlanan"].append({"yol": rel, "sebep": f"açık iş çapası ({kaynak_capa})"})
            continue
        if rel in ters:
            r["atlanan"].append({"yol": rel, "sebep": "şu bağ buraya işaret ediyor: "
                                                      + " · ".join(ters[rel][:3])})
            continue
        try:
            o = olc(p)
        except OSError as e:
            r["atlanan"].append({"yol": rel, "sebep": f"ölçülemedi: {e}"})
            continue
        if o["hata"]:
            r["atlanan"].append({"yol": rel, "sebep": "ölçülemedi (alt girdi okunamadı)"})
            continue
        if o["mtime"] >= esik:
            r["atlanan"].append({"yol": rel, "sebep": "plan sonrası değişti (eşikten yeni)"})
            continue
        hatalar: list[str] = []
        baglar: list[str] = []
        bayt = kaldir(p, kok_rp, hatalar, baglar)
        r["silinen_bayt"] += bayt
        kayit = {"yol": rel, "boyut": bayt, "tur": o["tur"], "baglar": baglar,
                 "referans": refs.get(rel, [])}
        if hatalar:
            kayit.update(hata=len(hatalar), ilk=hatalar[0])
            r["kismi"].append(kayit)
        else:
            r["silinen"].append(kayit)
    try:
        plan["uygulandi"] = simdi
        pf.write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError as e:
        r.setdefault("not", []).append(f"plan işaretlenemedi: {e}")
    return r


# ── çıktı ────────────────────────────────────────────────────────────────────────────────────
def _mb(b: int) -> str:
    return f"{b / 1048576:.1f} MB"


def silme_alani(proj: Path) -> list[str]:
    tmp = os.path.join(os.path.abspath(proj), TMP_DIZINI)
    return [f"SİLME ALANI: {tmp}{os.sep}* ve {os.path.join(tmp, IS_DIZINI)}{os.sep}<YYYY-MM-DD>-<konu> "
            "— başka yere dokunulmaz",
            "ASLA: .tmp dışındaki her şey · .tmp ve .tmp/is'in kendisi · KORU sınıfları ("
            + ", ".join(koru_desenleri()) + ") · açık iş çapasında anılanlar · kendisine bağ "
            "işaret eden adaylar · bağların HEDEFLERİ (bağ yalnız bağ olarak kaldırılır)"]


def kapsam(r: dict) -> str:
    capa = (f"çapa dosyaları {len(r['capa_okunan'])} okundu"
            + (f" (yok: {', '.join(r['capa_yok'])})" if r["capa_yok"] else ""))
    bakti = (".tmp kökü + .tmp/is/<YYYY-MM-DD>-<konu>/ (bağların içine girilmedi; bağ yalnız "
             "bağ olarak aday)") if r.get("tmp_var", True) else ".tmp YOK — bakılacak bir şey yok"
    t = r.get("ters") or {}
    if t.get("koklar"):
        ters = (f"ters bağ: {len(t['koklar'])} kök (proje + .wt worktree'leri), derinlik "
                f"{t['derinlik']}, {t['girdi']} girdi / {t['bag']} bağ"
                + (" — KISMİ (tavan)" if t.get("kismi") else "")
                + (f", {t['okunamayan']} okunamadı" if t.get("okunamayan") else "")
                + f", {'/'.join(TERS_ATLANAN_DIZIN)} içine girilmedi")
    else:
        ters = "ters bağ: aday yok, taranmadı"
    return (f"KAPSAM: BAKTI: {bakti} · {capa} · {ters} · {r.get('belge_kapsam', '')} · BAKMADI: "
            ".tmp dışındaki dosyaların silinmesi (hiç), OS TEMP, harness scratchpad'i (~/.claude "
            f"altı), ters bağda derinlik {TERS_DERINLIK} ötesi ve proje/.wt dışındaki bağlar, "
            "izlenmeyen .md'lerdeki atıflar, `.tmp/` öneki olmadan ya da `{1..5}` aralığıyla "
            "yazılmış atıflar, .tmp içeriğinin git'te izlenip izlenmediği")


def _korunan_ozet(r: dict) -> dict:
    oz = {"arac": 0, "capa": 0, "ters-bag": 0, "yeni": 0, "bicim-disi": 0, "olculemedi": 0}
    for k in r["korunan"]:
        oz[k["sebep"]] = oz.get(k["sebep"], 0) + 1
    return oz


def _tur_metni(tur: str) -> str:
    return {"klasor": "klasör", "dosya": "dosya", "bag": "bağ"}.get(tur, tur)


def listele_yaz(r: dict, kip: str, plan: Path | None, proj: Path) -> None:
    toplam = sum(a["boyut"] for a in r["adaylar"])
    oz = _korunan_ozet(r)
    plan_metin = str(plan) if plan else "yazılmadı (--plan-yok)"
    if kip == "json":
        cikti = {"kip": "listele", "silme_alani": silme_alani(proj), "proje": r["proje"],
                 "tmp": r["tmp"], "gun": r["gun"], "tmp_var": r["tmp_var"],
                 "aday_sayisi": len(r["adaylar"]), "aday_boyut": toplam, "adaylar": r["adaylar"],
                 "korunan": r["korunan"], "korunan_ozet": oz, "plan": str(plan) if plan else None,
                 "capa_okunan": r["capa_okunan"], "capa_yok": r["capa_yok"], "ters": r["ters"],
                 "kapsam": kapsam(r)}
        print(json.dumps(cikti, ensure_ascii=False, indent=1))
        return
    oz_metin = " · ".join(f"{k} {v}" for k, v in oz.items())
    if kip == "ozet":
        ref = sum(1 for a in r["adaylar"] if a["referans"])
        print(f"gecici_temizlik: SİLME ALANI yalnız {r['tmp']}{os.sep}* + is{os.sep}* · "
              f"{len(r['adaylar'])} aday · {_mb(toplam)} · korunan {len(r['korunan'])} ({oz_metin}) · "
              f"belge referanslı aday {ref} · eşik {r['gun']} gün · plan: "
              f"{'yazıldı' if plan else 'yazılmadı'} · kapsam: yalnız .tmp (bağ içi yok)")
        return
    print(f"[gecici_temizlik] LİSTELE — proje: {r['proje']} · eşik: {r['gun']} gün "
          f"(hiçbir şey silinmedi)")
    print(f"ADAY: {len(r['adaylar'])} · toplam {_mb(toplam)}")
    for a in r["adaylar"]:
        tarih = time.strftime("%Y-%m-%d", time.localtime(a["en_yeni_mtime"]))
        ek = f" → {a['hedef']} (yalnız bağ kalkar)" if a["tur"] == "bag" else ""
        print(f"  {a['duzen']:<3} {_tur_metni(a['tur']):<6} {_mb(a['boyut']):>10}  {tarih}  "
              f".tmp/{a['yol']}{ek}")
        if a["referans"]:
            print(f"      kırılacak referans: {', '.join(a['referans'][:5])}"
                  + (f" (+{len(a['referans']) - 5})" if len(a["referans"]) > 5 else ""))
    print(f"KORUNAN: {len(r['korunan'])} ({oz_metin})")
    for k in r["korunan"]:
        if k["sebep"] in ("capa", "olculemedi", "bicim-disi", "ters-bag"):
            print(f"  {k['sebep']:<10} .tmp/{k['yol']}  — {k['ayrinti']}")
    print(f"PLAN: {plan_metin}" + (f" ({PLAN_OMRU_DK} dk geçerli) — silmek için: {SIL_KOMUTU}"
                                   if plan else ""))
    print(kapsam(r))


def sil_yaz(r: dict, kip: str) -> None:
    if kip == "json":
        print(json.dumps({"kip": "sil", **r, "kapsam": kapsam(r)}, ensure_ascii=False, indent=1))
        return
    print(f"[gecici_temizlik] SİL — proje: {r['proje']} · izin: {r['izin']}")
    print(f"SİLİNEN: {len(r['silinen'])} · {_mb(r['silinen_bayt'])}")
    for k in r["silinen"] + r["kismi"]:
        durum = "SİLİNDİ" if "hata" not in k else f"KISMİ ({k['hata']} hata, ilki: {k['ilk']})"
        print(f"  {durum}  .tmp/{k['yol']} · {_mb(k['boyut'])} · {_tur_metni(k['tur'])}")
        for b in k["baglar"][:20]:
            print(f"      BAĞ kaldırıldı, hedef korunarak: {b}")
        if len(k["baglar"]) > 20:
            print(f"      (+{len(k['baglar']) - 20} bağ daha)")
        if k["referans"]:
            print(f"      kırılan referans: {', '.join(k['referans'][:5])}")
    print(f"ATLANDI: {len(r['atlanan'])}")
    for a in r["atlanan"]:
        print(f"  .tmp/{a['yol']}  — {a['sebep']}")
    print(kapsam(r))


# ── giriş ────────────────────────────────────────────────────────────────────────────────────
KULLANIM = (f"kullanım: python {BETIK_ARGV0} [--gun N] [--json | --ozet] [--plan-yok]\n"
            f"          {SIL_KOMUTU} [--json]   (--sil argv[1] olmak ZORUNDA)")


def _argv_coz(argv: list[str]) -> dict:
    a = {"sil": False, "gun": VARSAYILAN_GUN, "kip": "metin", "plan": True, "gun_verildi": False}
    if "--sil" in argv[2:]:
        raise Red("--sil yalnız ilk argüman olabilir (izin kuralı önek eşleşmesiyle çalışır): "
                  + SIL_KOMUTU)
    kalan = list(argv[1:])
    if kalan and kalan[0] == "--sil":
        a["sil"] = True
        kalan.pop(0)
    while kalan:
        x = kalan.pop(0)
        if x in ("-h", "--help"):
            print(__doc__)
            raise SystemExit(0)
        if x == "--json" or x == "--ozet":
            if a["kip"] != "metin":
                raise Red("--json ve --ozet birlikte verilemez")
            a["kip"] = x[2:]
        elif x == "--plan-yok":
            a["plan"] = False
        elif x == "--gun":
            if not kalan or not kalan[0].isdigit() or int(kalan[0]) < 1:
                raise Red("--gun pozitif tam sayı ister (≥1)")
            a["gun"] = int(kalan.pop(0))
            a["gun_verildi"] = True
        else:
            raise Red(f"bilinmeyen argüman: {x!r}\n{KULLANIM}")
    if a["sil"]:
        if a["gun_verildi"] or not a["plan"] or a["kip"] == "ozet":
            raise Red("--sil yalnız --json alır (eşik plandan gelir)")
        if argv[0] != BETIK_ARGV0:
            raise Red(f"--sil yalnız `{SIL_KOMUTU}` biçiminde çağrılır (proje kökünden; "
                      f"betik yolu tam olarak `{BETIK_ARGV0}`) — başka yazım izin kuralına "
                      f"uymaz. Verilen: {argv[0]!r}")
    return a


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    try:
        a = _argv_coz(argv)
        proj = proje_koku()
        if a["kip"] == "metin":  # her koşumun BAŞINDA (ön koşul reddinden de önce)
            for s in silme_alani(proj):
                print(s)
        on_kosul(proj)
        simdi = time.time()
        if a["sil"]:
            sil_yaz(sil(proj, simdi, a["kip"]), a["kip"])
            return 0
        r = tara(proj, a["gun"], simdi)
        plan = plan_yaz(proj, r, simdi) if (a["plan"] and r["tmp_var"]) else None
        listele_yaz(r, a["kip"], plan, proj)
        return 0
    except Red as e:
        print(f"[RED] {e}", file=sys.stderr)
        return 2
    except SystemExit:
        raise
    except Exception as e:  # beklenmeyen
        print(f"[HATA] beklenmeyen: {type(e).__name__}: {e}", file=sys.stderr)
        return 1


# ── KORU taraması (fixture `gecici_temizlik` T1 kullanır) ───────────────────────────────────
_TARAMA_YOL_RE = re.compile(r"\.tmp[/\\]+([A-Za-z0-9_.\-]+)")
# `/` biçimi (pathlib) her yerde; `,` biçimi YALNIZ `join(` içinde — yoksa küme literalleri
# (`{"node_modules", ".tmp", "core"}` budama listeleri) sahte ad üretir.
_TARAMA_JOIN_RE = re.compile(
    r"""(?:["']\.tmp["']\s*/|join\([^()\n]*["']\.tmp["']\s*,)\s*\(?\s*f?["']([^"'\n]*)["'](\s*\+)?""")
_TARAMA_AD_RE = re.compile(r"^[A-Za-z0-9_.\-]+\*?$")


def koru_taramasi(core_kok: Path) -> list[tuple[str, str]]:
    """`scripts/` · `mcp_servers/` · `tests/*.py` altında `.tmp/<ad>` / `".tmp" / "<ad>"`
    literalleri → [(ad ya da önek*, kaynak dosya:satır)]. Değişken dolaylı yollar GÖRÜNMEZ
    (bilinen sınır)."""
    dosyalar: list[Path] = []
    for alt in ("scripts", "mcp_servers"):
        kok = core_kok / alt
        if kok.is_dir():
            for uz in ("*.py", "*.sh", "*.ps1", "*.js", "*.mjs"):
                dosyalar += [p for p in kok.rglob(uz)
                             if "node_modules" not in p.parts and "__pycache__" not in p.parts]
    dosyalar += sorted((core_kok / "tests").glob("*.py"))
    bulunan: list[tuple[str, str]] = []
    for f in sorted(set(dosyalar)):
        try:
            metin = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rel = str(f.relative_to(core_kok)).replace("\\", "/")
        for m in _TARAMA_YOL_RE.finditer(metin):
            ad = m.group(1).rstrip(".")
            if ad:
                bulunan.append((ad, f"{rel}:{metin.count(chr(10), 0, m.start()) + 1}"))
        for m in _TARAMA_JOIN_RE.finditer(metin):
            s = m.group(1)
            if "{" in s:
                ad = s[:s.index("{")] + "*"
            elif m.group(2):
                ad = s + "*"
            else:
                ad = s
            ad = re.split(r"[/\\]", ad)[0]
            if ad != "*" and _TARAMA_AD_RE.match(ad):
                bulunan.append((ad, f"{rel}:{metin.count(chr(10), 0, m.start()) + 1}"))
    return bulunan


def siniflanmamis(bulunan: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Taramada bulunup SINIFLAMA'da karşılığı olmayan adlar (önek* desenleri birebir aranır)."""
    desenler = {d.casefold() for d, _, _ in SINIFLAMA}
    eksik = []
    for ad, kaynak in bulunan:
        if ad.endswith("*"):
            if ad.casefold() not in desenler:
                eksik.append((ad, kaynak))
        elif sinif(ad) is None:
            eksik.append((ad, kaynak))
    return eksik


if __name__ == "__main__":
    sys.exit(main())
