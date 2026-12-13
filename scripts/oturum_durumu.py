#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""oturum_durumu.py — oturum AÇILIŞI ve GÜN SONU için veri toplayıcı (SALT-OKUR, GATE DEĞİL).

NEDEN: açılış (`/basla`) ve gün sonu (`/gunsonu`) adımları modelin istemi nasıl yorumladığına
bağlıydı. Ölçüm (2026-12-13, bir tüketici projede 22 gün-sonu + 15 açılış koşumu): gün sonunda
çekirdek Issue kontrolü 15/22, PR→merge adımı 17/22 koşulmuş; dört kısa istemli koşumda dört
gözlem birden atlanmış. Açılışta iş listesi okuma 5/15, açık PR 6/15, "önceki gün sonu tamam
mı" 0/15. Bu araç veri toplamayı istemden bağımsız kılar: istem ne kadar kısa olursa olsun AYNI
tablo çıkar. Karar VERMEZ; adayları ve ölçümleri dizer, kararı okuyan verir.

KULLANIM (proje kökünden):
    python core/scripts/oturum_durumu.py --acilis  [--json] [--no-fetch] [--cikti DOSYA]
    python core/scripts/oturum_durumu.py --kapanis [--tarih YYYY-MM-DD] [--json] [--no-fetch]
                                                   [--hizli] [--cikti DOSYA]

    --no-fetch : `git fetch` ve `git ls-remote` yapılmaz (ağsız); uzak ref'ler yerel önbellekten
                 okunur ve satırda "bayat olabilir" yazar. `gh` çağrıları yine yapılır.
    --hizli    : (yalnız --kapanis) K4 alt araçları koşulmaz, satırları ÖLÇÜLEMEDİ yazar.
    --cikti    : rapor bu dosyaya yazılır, ekrana tek satır basılır.

DEPOLAR: proje (kök = CLAUDE_PROJECT_DIR → cwd) · çekirdek (`<proje>/core`'un GERÇEK yolu;
junction çözülür) · hafıza (`utils.claude_paths.auto_memory_dizini`; git deposu değilse
ÖLÇÜLEMEDİ). `gh` hedefi daima `--repo <ORG>/<REPO>` ile AÇIK verilir — repo her deponun
`git remote get-url origin`'inden türetilir (cwd'den çıkarılmaz: junction yanlış repoya götürür).

YAN ETKİ: tek izinli yan etki `git fetch -q origin` (üç depoda; `--no-fetch` kapatır). Hiçbir
dosya yazılmaz (yalnız `--cikti` verilirse o dosya). Çekirdeğin fetch önbelleği
(`<proje>/.tmp/.core_fetch_cache.json`) yalnız OKUNUR — `session_start._origin_kontrol` o
dosyayı yazdığı için ÇAĞRILMAZ; gerilik sayımı `session_start._core_geri_sayisi`'nden gelir.

ÇIKIŞ KODU: daima 0 (gate DEĞİL — ADR 0019); yalnız kullanım hatası 2.
Satır işaretleri: `✓` · `✗` · `⚠` · `ÖLÇÜLEMEDİ: <sebep>`. Her koşumda sonda KAPSAM BEYANI
basılır (bakılan yüzeyler koşan ölçümlerden türetilir; bakılmayanlar açıkça yazılır).

ORTAM DEĞİŞKENİ: `OTURUM_DURUMU_GH` — `gh` yerine kullanılacak program (`.py` ise geçerli
Python yorumlayıcısıyla koşulur). Test ve gh'sız makine içindir.

İŞ LİSTESİ (`governance/deferred-triggers.md`) KALEM BİÇİMLERİ — üçü de kalem tanımıdır
(ölçüldü 2026-12-13, bir tüketici projede: `### T-X` 60 · `## … (T-X)` başlığı 33 ·
`- **T-X — …:**` maddesi 121). Yalnız `### T-` okunsaydı aktif paketin `##` başlıklı kalemi
görünmezdi (sahte sıfır). Kalem ↔ paket eşlemesi ve üç kova anahtar kelimeyle ADAY
sınıflamasıdır (sezgisel); KAPSAM BEYANI bunu her koşumda söyler.
"""
from __future__ import annotations

import argparse
import concurrent.futures as _cf
import datetime as _dt
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

for _akis in (sys.stdout, sys.stderr):
    try:
        _akis.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:
        pass

_BURASI = Path(__file__).resolve().parent
if str(_BURASI) not in sys.path:
    sys.path.insert(0, str(_BURASI))

OK, FAIL, UYARI, OLC = "✓", "✗", "⚠", "ÖLÇÜLEMEDİ"

ZA_GIT = 10          # sn — yerel git okuma
ZA_AG = 20           # sn — fetch / ls-remote / gh
ZA_ARAC = 60         # sn — alt araç (seed_memory, izin taraması, wt-denetim, geçici temizlik)

T_KOD = r"T-[A-Z0-9](?:[A-Z0-9-]*[A-Z0-9])?"
_T_KOD_RE = re.compile(r"(?<![A-Za-z0-9-])" + T_KOD)
_TARIH_BASLIK_RE = re.compile(r"^##\s+(\d{4}-\d{2}-\d{2})\b")

# Kova anahtar kelimeleri — Türkçe harf varyantları AYRICA yazılır (ASCII'leştirilmiş metin).
_KOVA_KULLANICI = re.compile(
    r"kullanıcı|kullanici|müşteri|musteri|test dönüş|test donus|teyit|cevab|cevap bekl|"
    r"onay bekl|kullanıcıda|kullanicida|test eden", re.I)
_KOVA_TETIK = re.compile(r"tetik|olunca|park|⏸|ertelen", re.I)


# ───────────────────────────── yardımcılar ─────────────────────────────
class Bolum:
    def __init__(self, kod: str, baslik: str):
        self.kod, self.baslik = kod, baslik
        self.satirlar: list[dict] = []

    def ekle(self, isaret: str, metin: str, yuzey: str, sebep: str = "") -> None:
        self.satirlar.append({"isaret": isaret, "metin": metin, "yuzey": yuzey,
                              "sebep": sebep})

    def olc(self, metin: str, yuzey: str, sebep: str) -> None:
        self.ekle(OLC, metin, yuzey, sebep)


def _kos(cmd: list[str], cwd: Path | None = None, timeout: float = ZA_GIT,
         env: dict | None = None) -> tuple[int | None, str, str]:
    """(rc, stdout, stderr). rc None = başlatılamadı / zaman aşımı (sebep stderr'de)."""
    try:
        r = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout, env=env)
        return r.returncode, r.stdout or "", r.stderr or ""
    except subprocess.TimeoutExpired:
        return None, "", f"zaman aşımı ({timeout:g} sn)"
    except (OSError, ValueError) as e:
        return None, "", f"başlatılamadı: {e}"


def _git(repo: Path, *args: str, timeout: float = ZA_GIT) -> tuple[int | None, str, str]:
    return _kos(["git", "-c", "core.quotepath=off", "-C", str(repo), *args], timeout=timeout)


def _git_ok(repo: Path, *args: str, timeout: float = ZA_GIT) -> str | None:
    rc, out, _ = _git(repo, *args, timeout=timeout)
    return out if rc == 0 else None


def _hata(rc: int | None, err: str) -> str:
    ilk = (err or "").strip().splitlines()
    return (ilk[0][:160] if ilk else "") or f"rc={rc}"


def _gh_komutu() -> list[str]:
    ozel = os.environ.get("OTURUM_DURUMU_GH")
    if ozel:
        return [sys.executable, ozel] if ozel.lower().endswith(".py") else [ozel]
    return ["gh"]


def _gh_json(args: list[str]) -> tuple[object | None, str]:
    rc, out, err = _kos(_gh_komutu() + args, timeout=ZA_AG)
    if rc != 0:
        return None, f"gh {args[0]} {args[1]}: {_hata(rc, err)}"
    try:
        return json.loads(out or "null"), ""
    except ValueError as e:
        return None, f"gh çıktısı JSON değil: {e}"


def _cocuk_env(proj: Path) -> dict:
    return dict(os.environ, CLAUDE_PROJECT_DIR=str(proj), PYTHONIOENCODING="utf-8",
                PYTHONUTF8="1")


def _tr_ascii(s: str) -> str:
    return s.translate(str.maketrans("İIıŞşĞğÜüÖöÇç", "IIiSsGgUuOoCc")).upper()


def _oku(p: Path) -> str | None:
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


# ───────────────────────────── depolar ─────────────────────────────
class Depo:
    def __init__(self, ad: str, yol: Path | None, sebep: str = ""):
        self.ad, self.yol, self.sebep = ad, yol, sebep
        self.slug: str | None = None
        self.fetch_durum = "yapılmadı"
        if yol is not None and not sebep:
            kok = _git_ok(yol, "rev-parse", "--show-toplevel")
            if kok is None:
                self.yol, self.sebep = None, f"git deposu değil: {yol}"
            elif Path(os.path.realpath(kok.strip())) != Path(os.path.realpath(yol)):
                self.yol, self.sebep = None, f"kendi git deposu değil (üst depo {kok.strip()})"
            else:
                url = (_git_ok(yol, "remote", "get-url", "origin") or "").strip()
                m = re.search(r"github\.com[:/]+([^/\s]+)/([^/\s]+?)(?:\.git)?/?$", url)
                self.slug = f"{m.group(1)}/{m.group(2)}" if m else None
                self.url = url

    @property
    def var(self) -> bool:
        return self.yol is not None


def _depolar(proj: Path) -> list[Depo]:
    out = [Depo("proje", proj)]
    core = proj / "core"
    if core.exists():
        out.append(Depo("çekirdek", Path(os.path.realpath(core))))
    else:
        out.append(Depo("çekirdek", None, f"{core} yok"))
    try:
        from utils.claude_paths import auto_memory_dizini  # type: ignore
        m = auto_memory_dizini(proj)
        out.append(Depo("hafıza", m) if m.is_dir() else Depo("hafıza", None, f"{m} yok"))
    except Exception as e:
        out.append(Depo("hafıza", None, f"claude_paths yüklenemedi: {e}"))
    return out


def _fetch_hepsi(depolar: list[Depo], ag: bool) -> None:
    if not ag:
        for d in depolar:
            d.fetch_durum = "yapılmadı (--no-fetch)"
        return

    def _f(d: Depo) -> str:
        rc, _, err = _git(d.yol, "fetch", "-q", "origin", timeout=ZA_AG)
        return "yapıldı" if rc == 0 else f"BAŞARISIZ ({_hata(rc, err)})"

    hedef = [d for d in depolar if d.var]
    with _cf.ThreadPoolExecutor(max_workers=max(1, len(hedef))) as ex:
        for d, s in zip(hedef, ex.map(_f, hedef)):
            d.fetch_durum = s


def _uzak_dallar(d: Depo, ag: bool) -> tuple[list[str] | None, str]:
    """main dışı uzak dallar. Ağ açıksa ls-remote (otorite: prune'suz fetch silinmiş dalı tutar)."""
    if ag:
        rc, out, err = _git(d.yol, "ls-remote", "--heads", "origin", timeout=ZA_AG)
        if rc != 0:
            return None, f"ls-remote: {_hata(rc, err)}"
        adlar = [s.split("refs/heads/", 1)[1] for s in out.splitlines() if "refs/heads/" in s]
        return [a for a in adlar if a != "main"], "ls-remote"
    out = _git_ok(d.yol, "for-each-ref", "--format=%(refname)", "refs/remotes/origin")
    if out is None:
        return None, "for-each-ref başarısız"
    adlar = [s[len("refs/remotes/origin/"):] for s in out.split()]
    return [a for a in adlar if a not in ("main", "HEAD")], "yerel uzak-ref (fetch yok — bayat olabilir)"


def _ileri_geri(d: Depo) -> tuple[int, int] | None:
    out = _git_ok(d.yol, "rev-list", "--left-right", "--count",
                  "refs/remotes/origin/main...HEAD")
    if out is None:
        return None
    try:
        geri, ileri = (int(x) for x in out.split())
        return geri, ileri
    except ValueError:
        return None


def _a1_depolar(depolar: list[Depo], ag: bool, pr_sonuc: dict) -> Bolum:
    b = Bolum("A1", "Depolar")
    for d in depolar:
        if not d.var:
            b.olc(f"{d.ad}: depo", f"{d.ad} deposu", d.sebep)
            continue
        dal = (_git_ok(d.yol, "rev-parse", "--abbrev-ref", "HEAD") or "?").strip()
        kirli_out = _git_ok(d.yol, "status", "--porcelain")
        kirli = len([s for s in (kirli_out or "").splitlines() if s.strip()])
        ig = _ileri_geri(d)
        parca = [f"dal {dal if dal != 'HEAD' else 'AYRIK HEAD (detached)'}",
                 f"kirli {kirli if kirli_out is not None else '?'}",
                 f"fetch {d.fetch_durum}"]
        if ig is None:
            parca.append("origin/main kıyası ÖLÇÜLEMEDİ (ref yok)")
        else:
            parca.append(f"origin/main'e göre geri {ig[0]} · ileri {ig[1]}")
        temiz = dal == "main" and kirli == 0 and ig is not None and ig == (0, 0)
        b.ekle(OK if temiz else UYARI, f"{d.ad} ({d.yol}): " + " · ".join(parca),
               f"{d.ad}: dal/kirli/ileri-geri")
        dallar, kaynak = _uzak_dallar(d, ag)
        if dallar is None:
            b.olc(f"{d.ad}: uzak dallar", f"{d.ad}: uzak dallar", kaynak)
        else:
            b.ekle(OK if not dallar else UYARI,
                   f"{d.ad}: uzakta main dışı dal {len(dallar)}"
                   + (f" ({', '.join(dallar[:10])}{' …' if len(dallar) > 10 else ''})" if dallar else "")
                   + f" [{kaynak}]", f"{d.ad}: uzak dallar")
        _pr_satiri(b, d, pr_sonuc.get(d.ad))
    return b


def _pr_cagir(d: Depo, rollup: bool) -> tuple[object | None, str]:
    if not d.var:
        return None, d.sebep
    if not d.slug:
        return None, f"origin GitHub deposu değil ({getattr(d, 'url', '') or 'origin yok'})"
    alan = "number,title,headRefName,isDraft" + (",statusCheckRollup" if rollup else "")
    return _gh_json(["pr", "list", "--repo", d.slug, "--state", "open", "--json", alan,
                     "--limit", "50"])


def _rollup_ozet(r: object) -> str:
    if not isinstance(r, list) or not r:
        return "CI: kontrol yok"
    say: dict[str, int] = {}
    for c in r:
        if not isinstance(c, dict):
            continue
        s = (c.get("conclusion") or c.get("state") or c.get("status") or "?").upper()
        say[s] = say.get(s, 0) + 1
    return "CI: " + " ".join(f"{k} {v}" for k, v in sorted(say.items()))


def _pr_satiri(b: Bolum, d: Depo, sonuc: tuple[object | None, str] | None) -> None:
    if sonuc is None:
        return
    veri, sebep = sonuc
    if veri is None or not isinstance(veri, list):
        b.olc(f"{d.ad}: açık PR", f"{d.ad}: açık PR (gh)", sebep or "gh çıktısı liste değil")
        return
    if not veri:
        b.ekle(OK, f"{d.ad}: açık PR 0 (gh --repo {d.slug})", f"{d.ad}: açık PR (gh)")
        return
    b.ekle(UYARI, f"{d.ad}: açık PR {len(veri)} (gh --repo {d.slug})", f"{d.ad}: açık PR (gh)")
    for p in veri[:15]:
        if not isinstance(p, dict):
            continue
        ek = f" · {_rollup_ozet(p.get('statusCheckRollup'))}" if "statusCheckRollup" in p else ""
        b.ekle(UYARI, f"    #{p.get('number')} {'[taslak] ' if p.get('isDraft') else ''}"
               f"{str(p.get('title', ''))[:90]} ({p.get('headRefName')}){ek}",
               f"{d.ad}: açık PR (gh)")


# ───────────────────────────── proje dosyaları ─────────────────────────────
def _yaml_deger(proj: Path, anahtar: str) -> str | None:
    """Üst düzey `anahtar: değer`. KAHİN (PyYAML, 14 vaka, 2026-12-13) ile eşlendi: yinelenen
    anahtarda SON değer · değer karakter kümesiyle KESİLMEZ (boşluk/Unicode tam okunur — kesmek
    "ZSD001 X"'i "ZSD001" gösterip drift'i gizlerdi) · satır sonu yorumu ve tırnak soyulur."""
    t = _oku(proj / "project.yaml")
    if t is None:
        return None
    ms = re.findall(r"^%s:[ \t]*(.*)$" % re.escape(anahtar), t.replace("\r\n", "\n"), re.M)
    if not ms:
        return None
    v = re.sub(r"(^|[ \t])#.*$", "", ms[-1]).strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        v = v[1:-1]
    return v or None


def _claude_md_aktif(proj: Path) -> tuple[str | None, str]:
    t = _oku(proj / "CLAUDE.md")
    if t is None:
        return None, "CLAUDE.md yok"
    satirlar = t.splitlines()
    for i, s in enumerate(satirlar):
        m = re.match(r"^(#{2,4})\s+Aktif paket\b", s, re.I)
        if not m:
            continue
        seviye = len(m.group(1))
        for s2 in satirlar[i + 1:i + 40]:
            h = re.match(r"^(#{1,6})\s", s2)
            if h and len(h.group(1)) <= seviye:
                break
            p = re.search(r"\*\*([A-Za-z0-9_/]+)\*\*", s2)
            if p:
                return p.group(1), ""
        return None, "'Aktif paket' başlığı var, altında **<PAKET>** yok"
    return None, "CLAUDE.md'de 'Aktif paket' başlığı yok"


def _aktif_paket(proj: Path) -> dict:
    cm, cm_sebep = _claude_md_aktif(proj)
    py = _yaml_deger(proj, "active_package")
    st_t = _oku(proj / ".claude" / "active_package")
    st = (st_t or "").strip() or None
    return {"CLAUDE.md": (cm, cm_sebep), "project.yaml:active_package":
            (py, "" if py else "project.yaml yok ya da alan yok"),
            ".claude/active_package": (st, "" if st else "dosya yok ya da boş")}


def _paket_anahtarlari(pkg: str) -> list[str]:
    ad = pkg.strip("/").split("/")[-1]
    out = [pkg]
    taban = ad.split("_")[0] if "_" in ad else ad
    if taban != pkg:
        out.append(taban)
    if len(taban) > 3 and taban[0] in "ZY":
        out.append(taban[1:])
    return list(dict.fromkeys(out))


def _paket_re(pkg: str | list[str]) -> re.Pattern:
    pkgs = [pkg] if isinstance(pkg, str) else pkg
    anahtar = list(dict.fromkeys(k for p in pkgs for k in _paket_anahtarlari(p)))
    return re.compile("|".join(r"(?<![A-Za-z0-9])" + re.escape(k) + r"(?![0-9])"
                               for k in anahtar))


def _source_root(proj: Path) -> str:
    return _yaml_deger(proj, "source_root") or "SOURCE_CODES"


def _paket_notlari(proj: Path, pkg: str) -> Path | None:
    sr = proj / _source_root(proj)
    ad = pkg.strip("/").split("/")[-1]
    if not sr.is_dir():
        return None
    for p in sorted(sr.glob(f"*/{ad}/SESSION_NOTES.md")):
        return p
    return None


def _son_tarihli_baslik(p: Path) -> tuple[str | None, str | None]:
    t = _oku(p)
    if t is None:
        return None, None
    en: tuple[str, str] | None = None
    for s in t.splitlines():
        m = _TARIH_BASLIK_RE.match(s)
        if m and (en is None or m.group(1) >= en[0]):
            en = (m.group(1), s.strip())
    if en:
        return en
    son = [s.strip() for s in t.splitlines() if s.startswith("## ")]
    return None, (son[-1] if son else None)


def _resume_dosyalari(proj: Path) -> list[Path]:
    g = proj / "governance"
    return sorted(g.glob("*-RESUME.md")) if g.is_dir() else []


def _aktif_bolumu(proj: Path, kod: str) -> tuple[Bolum, list[str]]:
    """Döner: (bölüm, paket listesi). Kaynaklar ayrışırsa liste HER farklı değeri taşır —
    tek birini "doğru" seçmek drift'i sonraki bölümlere taşırdı (tarihte 7+ drift vakası; hangi
    kaynağın doğru olduğunu araç bilemez). Sıra: CLAUDE.md · project.yaml · state dosyası."""
    b = Bolum(kod, "Aktif paket — üç kaynak")
    kaynaklar = _aktif_paket(proj)
    degerler = {k: v for k, (v, _) in kaynaklar.items() if v}
    for k, (v, sebep) in kaynaklar.items():
        if v:
            b.ekle(OK, f"{k} = {v}", f"aktif paket: {k}")
        else:
            b.ekle(UYARI, f"{k}: yok ({sebep})", f"aktif paket: {k}")
    farkli = sorted(set(degerler.values()))
    if not degerler:
        b.ekle(OK, "aktif paket tanımlı değil (üç kaynak da boş) — gerekmedi", "aktif paket: tutarlılık")
        return b, []
    if len(farkli) > 1:
        b.ekle(FAIL, "üç kaynak TUTARSIZ: " + " · ".join(f"{k}={v}" for k, v in degerler.items()),
               "aktif paket: tutarlılık")
    elif len(degerler) < 3:
        b.ekle(UYARI, f"kaynakların {len(degerler)}/3'ü dolu, dolu olanlar aynı ({farkli[0]})",
               "aktif paket: tutarlılık")
    else:
        b.ekle(OK, f"üç kaynak tutarlı: {farkli[0]}", "aktif paket: tutarlılık")
    pkgs = list(dict.fromkeys(degerler.values()))
    for pkg in pkgs:
        notlar = _paket_notlari(proj, pkg)
        if notlar is None:
            b.ekle(UYARI, f"{pkg}: SESSION_NOTES.md bulunamadı ({_source_root(proj)}/*/{pkg}/)",
                   "aktif paket: SESSION_NOTES")
        else:
            _, baslik = _son_tarihli_baslik(notlar)
            b.ekle(OK if baslik else UYARI, f"{pkg} SESSION_NOTES son blok: {baslik or '(## başlık yok)'}"
                   f" [{notlar.relative_to(proj).as_posix()}]", "aktif paket: SESSION_NOTES")
    rx = _paket_re(pkgs)
    adli = [p for p in _resume_dosyalari(proj) if rx.search(_oku(p) or "")]
    b.ekle(OK, f"adı geçen RESUME: {len(adli)}"
           + (f" ({', '.join(p.name for p in adli)})" if adli else ""), "aktif paket: RESUME adı")
    return b, pkgs


# ───────────────────────────── iş listesi (deferred-triggers) ─────────────────────────────
def _kalemler(metin: str) -> list[dict]:
    """Üç biçimi de kalem tanımı sayar; her kalem: kod, bicim, satir (1-tabanlı), son, baslik,
    blok (metin), ust (üst ## başlığı), durum."""
    satirlar = metin.splitlines()
    kalemler: list[dict] = []
    ust_baslik, ust_durum, ust_i = "", "", 0
    for i, s in enumerate(satirlar):
        if s.startswith("## "):
            ust_baslik, ust_durum, ust_i = s.strip(), "", i
            for s2 in satirlar[i + 1:i + 6]:
                if s2.startswith("#"):
                    break
                m = re.search(r"\*\*DURUM:\*\*\s*(.*)", s2)
                if m:
                    ust_durum = m.group(1).strip()
                    break
            for kod in dict.fromkeys(_T_KOD_RE.findall(s)):
                kalemler.append({"kod": kod, "bicim": "##", "satir": i + 1, "baslik": s.strip(),
                                 "ust": s.strip(), "durum": ust_durum})
        elif s.startswith("### "):
            m = re.match(r"^###\s+(" + T_KOD + r")", s)
            if m:
                kalemler.append({"kod": m.group(1), "bicim": "###", "satir": i + 1,
                                 "baslik": s.strip(), "ust": ust_baslik, "durum": ust_durum})
        else:
            m = re.match(r"^\s*[-*]\s+\*\*(" + T_KOD + r")\b", s)
            if m:
                kalemler.append({"kod": m.group(1), "bicim": "madde", "satir": i + 1,
                                 "baslik": s.strip(), "ust": ust_baslik, "durum": ust_durum})
    # blok sınırları
    for k in kalemler:
        bas = k["satir"] - 1
        son = len(satirlar)
        for j in range(bas + 1, len(satirlar)):
            s = satirlar[j]
            if k["bicim"] == "##" and s.startswith("## "):
                son = j
                break
            if k["bicim"] == "###" and re.match(r"^#{1,3}\s", s):
                son = j
                break
            if k["bicim"] == "madde" and (re.match(r"^#{1,6}\s", s) or re.match(r"^\s*[-*]\s+\S", s)):
                son = j
                break
        k["son"] = son
        k["blok"] = "\n".join(satirlar[bas:son])
        if k["bicim"] == "###":
            m = re.search(r"\*\*DURUM:\*\*\s*(.*)", k["blok"])
            if m:
                k["durum"] = m.group(1).strip()
    return kalemler


def _kova(k: dict) -> str:
    """Anahtar kelimeyle ADAY kova — karar değil. Bakılan metin: DURUM + kalemin başlık satırı."""
    metin = f"{k.get('durum', '')} {k['baslik']}"
    # Metinde ÖNCE geçen anahtar kazanır: "AÇIK — tetik: … kullanıcıdan şikâyet" bir TETİK
    # kalemidir (ölçüldü 2026-12-13: "kullanıcı önce" sırası onu yanlış kovaya koyuyordu).
    ku, te = _KOVA_KULLANICI.search(metin), _KOVA_TETIK.search(metin)
    if ku and (not te or ku.start() < te.start()):
        return "kullanıcı/müşteri/test dönüşü bekliyor"
    if te:
        return "tetik bekliyor"
    return "bizde"


def _kapali_mi(k: dict) -> bool:
    d = _tr_ascii(k.get("durum", ""))
    return bool(re.match(r"\s*(KAPANDI|IPTAL|KATILDI)", d)) or "~~" + k["kod"] in k["baslik"]


def _degisen_satirlar(repo: Path, dosya_rel: str, taban: str | None,
                      bas: str | None = None) -> tuple[set[int] | None, str]:
    """`taban`dan (yoksa boş ağaç) çalışma ağacına (bas None) ya da `bas` commit'ine dek
    değişen YENİ-dosya satır numaraları. Silme-yalnız hunk'ı bulunduğu satırı işaretler."""
    hedef = [taban or "4b825dc642cb6eb9a060e54bf8d69288fbee4904"]
    if bas:
        hedef.append(bas)
    rc, out, err = _git(repo, "diff", "--unified=0", "--no-color", "--no-ext-diff", *hedef,
                        "--", dosya_rel, timeout=ZA_GIT * 3)
    if rc != 0:
        return None, _hata(rc, err)
    sat: set[int] = set()
    for m in re.finditer(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", out, re.M):
        c, n = int(m.group(1)), int(m.group(2) or 1)
        sat.update(range(c, c + n) if n > 0 else (max(c, 1),))
    return sat, ""


def _commit_once(repo: Path, an: str) -> str | None:
    out = _git_ok(repo, "rev-list", "-1", f"--before={an}", "HEAD")
    return (out or "").strip() or None


def _a4_isler(proj: Path, pkgs: list[str], simdi: _dt.datetime) -> Bolum:
    b = Bolum("A4", "Açık işler — ADAY listesi (karar değil)")
    dosya = proj / "governance" / "deferred-triggers.md"
    metin = _oku(dosya)
    if metin is None:
        b.ekle(OK, "governance/deferred-triggers.md yok — gerekmedi", "iş listesi: kalemler")
    elif not pkgs:
        b.ekle(OK, "aktif paket yok — pakete ait kalem süzülmedi", "iş listesi: kalemler")
    else:
        kalemler = _kalemler(metin)
        rx = _paket_re(pkgs)
        ad = " / ".join(pkgs)
        ait = [k for k in kalemler if rx.search(k["blok"]) or rx.search(k["ust"])]
        taban = _commit_once(proj, (simdi - _dt.timedelta(days=7)).strftime("%Y-%m-%d %H:%M"))
        degisen, sebep = _degisen_satirlar(proj, "governance/deferred-triggers.md", taban)
        b.ekle(OK, f"kalem tanımı {len(kalemler)} (### {sum(k['bicim'] == '###' for k in kalemler)}"
               f" · ## {sum(k['bicim'] == '##' for k in kalemler)} · madde "
               f"{sum(k['bicim'] == 'madde' for k in kalemler)}) · {ad}'e ait {len(ait)}",
               "iş listesi: kalemler")
        if degisen is None:
            b.olc("son 7 günde dokunulan kalemler", "iş listesi: 7 gün dokunuşu", sebep)
            dokunulan, eski = ait, []
        else:
            dokunulan = [k for k in ait if any(k["satir"] <= x <= k["son"] for x in degisen)]
            eski = [k for k in ait if k not in dokunulan]
        acik = [k for k in dokunulan if not _kapali_mi(k)]
        if not acik:
            b.ekle(OK, f"{ad}'e ait ve son 7 günde dokunulan açık kalem 0", "iş listesi: aday tablo")
        for k in acik[:30]:
            b.ekle(UYARI, f"{k['kod']} · kova: {_kova(k)} · DURUM: {k.get('durum') or '—'} · "
                   f"satır {k['satir']} · {k['baslik'][:110]}", "iş listesi: aday tablo")
        if eski:
            b.ekle(OK, f"{ad}'e ait, son 7 günde dokunulmamış {len(eski)} kalem (yalnız kod): "
                   + ", ".join(k["kod"] for k in eski[:25]) + (" …" if len(eski) > 25 else ""),
                   "iş listesi: 7 gün dışı")
    for p in _resume_dosyalari(proj):
        t = _oku(p) or ""
        ilk = next((s.strip() for s in t.splitlines() if s.startswith("## ")), "(## başlık yok)")
        b.ekle(OK, f"RESUME {p.name}: en üst blok → {ilk[:120]}", "RESUME: en üst blok")
    if not _resume_dosyalari(proj):
        b.ekle(OK, "governance/*-RESUME.md yok — gerekmedi", "RESUME: en üst blok")
    return b


# ───────────────────────────── A2 / A5 ─────────────────────────────
def _yerel_dallar(d: Depo) -> list[str] | None:
    out = _git_ok(d.yol, "for-each-ref", "--format=%(refname:short)", "refs/heads")
    return None if out is None else [x for x in out.split() if x != "main"]


def _main_disi_commit(d: Depo) -> int | None:
    out = _git_ok(d.yol, "rev-list", "--count", "refs/remotes/origin/main..refs/heads/main")
    try:
        return int(out.strip()) if out is not None else None
    except ValueError:
        return None


def _a2_gun_sonu(proj: Path, depolar: list[Depo], pkgs: list[str]) -> Bolum:
    b = Bolum("A2", "Önceki gün sonu sağlığı")
    for d in depolar:
        if not d.var:
            b.olc(f"{d.ad}: yerel dallar / main dışı commit", f"{d.ad}: gün sonu", d.sebep)
            continue
        dallar = _yerel_dallar(d)
        say = _main_disi_commit(d)
        if dallar is None:
            b.olc(f"{d.ad}: yerel dallar", f"{d.ad}: yerel dallar", "for-each-ref başarısız")
        else:
            b.ekle(OK if not dallar else UYARI, f"{d.ad}: main dışı yerel dal {len(dallar)}"
                   + (f" ({', '.join(dallar[:10])})" if dallar else ""), f"{d.ad}: yerel dallar")
        if say is None:
            b.olc(f"{d.ad}: origin/main..main", f"{d.ad}: push'suz main commit",
                  "refs/heads/main ya da refs/remotes/origin/main yok")
        else:
            b.ekle(OK if say == 0 else FAIL, f"{d.ad}: origin/main..main = {say} commit "
                   "(main'e girmemiş/push'lanmamış)", f"{d.ad}: push'suz main commit")
    haf = next((d for d in depolar if d.ad == "hafıza"), None)
    if haf and haf.var:
        kirli = len([s for s in (_git_ok(haf.yol, "status", "--porcelain") or "").splitlines() if s.strip()])
        out = _git_ok(haf.yol, "rev-list", "--count", "@{u}..HEAD")
        ileri = out.strip() if out is not None else "ÖLÇÜLEMEDİ (upstream yok)"
        b.ekle(OK if kirli == 0 and ileri == "0" else FAIL,
               f"hafıza deposu: commit'siz {kirli} dosya · push'suz commit {ileri}",
               "hafıza: commit/push")
    for d in depolar:
        if d.ad == "hafıza" or not d.var:
            continue
        out = _git_ok(d.yol, "worktree", "list", "--porcelain")
        if out is None:
            b.olc(f"{d.ad}: worktree listesi", f"{d.ad}: worktree", "git worktree list başarısız")
            continue
        yollar = [s[len("worktree "):] for s in out.splitlines() if s.startswith("worktree ")]
        ek = yollar[1:]
        b.ekle(OK if not ek else UYARI, f"{d.ad}: ana dışı worktree {len(ek)}"
               + (f" ({'; '.join(ek[:8])}{' …' if len(ek) > 8 else ''})" if ek else ""),
               f"{d.ad}: worktree")
    _otonom(b, proj)
    son_commit = (_git_ok(proj, "log", "-1", "--format=%cs") or "").strip() or None
    for pkg in pkgs:
        notlar = _paket_notlari(proj, pkg)
        tarih = _son_tarihli_baslik(notlar)[0] if notlar else None
        if not tarih or not son_commit:
            b.olc(f"{pkg}: SESSION_NOTES son tarih ↔ son commit tarihi", "SESSION_NOTES ↔ commit",
                  ("SESSION_NOTES.md yok" if notlar is None else "SESSION_NOTES tarihli başlık yok")
                  if not tarih else "proje git log boş")
        else:
            b.ekle(OK if tarih >= son_commit else UYARI,
                   f"{pkg}: SESSION_NOTES son blok {tarih} · projenin son commit'i {son_commit}"
                   + ("" if tarih >= son_commit else " — son commit günü için not bloğu yok"),
                   "SESSION_NOTES ↔ commit")
    if not pkgs:
        b.ekle(OK, "aktif paket yok — SESSION_NOTES ↔ commit kıyası gerekmedi", "SESSION_NOTES ↔ commit")
    return b


def _otonom(b: Bolum, proj: Path) -> None:
    g = proj / "governance"
    dosyalar = sorted(g.glob("OTONOM-*.md")) if g.is_dir() else []
    if not dosyalar:
        b.ekle(OK, "otonom defteri yok (governance/OTONOM-*.md)", "otonom defteri")
        return
    for p in dosyalar:
        t = _oku(p) or ""
        durum = None
        for s in t.splitlines()[:40]:
            m = re.match(r"^[\s>*_\-]*durum[\s*_]*:[\s*_]*([^\s*_]+)", s, re.I)
            if m:
                durum = m.group(1)
                break
        n = _tr_ascii(durum or "")
        if durum is None:
            b.ekle(UYARI, f"{p.name}: 'durum:' satırı yok — kapanıp kapanmadığı okunamadı", "otonom defteri")
        elif n in ("ACIK", "BITTI-RAPOR-BEKLIYOR"):
            b.ekle(FAIL, f"{p.name}: durum {durum} — KAPANMAMIŞ otonom tur (raporun ilk maddesi)",
                   "otonom defteri")
        elif n == "KAPANDI":
            b.ekle(OK, f"{p.name}: durum KAPANDI", "otonom defteri")
        else:
            b.ekle(UYARI, f"{p.name}: tanınmayan durum '{durum}'", "otonom defteri")


def _issue_cagir(core: Depo) -> tuple[object | None, str]:
    if not core.var:
        return None, core.sebep
    if not core.slug:
        return None, "çekirdek origin'i GitHub deposu değil"
    return _gh_json(["issue", "list", "--repo", core.slug, "--state", "open",
                     "--json", "number,title,labels", "--limit", "100"])


def _issue_satirlari(b: Bolum, core: Depo, sonuc: tuple[object | None, str]) -> None:
    veri, sebep = sonuc
    if not isinstance(veri, list):
        b.olc("çekirdek açık Issue'lar", "çekirdek Issue (gh)", sebep or "gh çıktısı liste değil")
        return
    b.ekle(OK if not veri else UYARI, f"çekirdek açık Issue {len(veri)} (gh --repo {core.slug}; "
           "etiket süzmesi YOK)", "çekirdek Issue (gh)")
    for i in veri[:20]:
        if not isinstance(i, dict):
            continue
        et = [str(x.get("name")) for x in (i.get("labels") or []) if isinstance(x, dict)]
        durum = [e for e in et if e.startswith("durum:")]
        b.ekle(UYARI, f"    #{i.get('number')} {str(i.get('title', ''))[:90]} · etiket: "
               f"{', '.join(et) or '—'}" + ("" if durum else " · durum etiketi YOK = yeni bildirim"),
               "çekirdek Issue (gh)")


def _session_start_modulu():
    yol = _BURASI / "hooks" / "session_start.py"
    spec = importlib.util.spec_from_file_location("_ss_oturum_durumu", yol)
    if spec is None or spec.loader is None:
        raise ImportError(f"yüklenemedi: {yol}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _a5_cekirdek(proj: Path, core: Depo, issue: tuple[object | None, str]) -> Bolum:
    b = Bolum("A5", "Çekirdek")
    if not core.var:
        b.olc("çekirdek gerilik", "çekirdek gerilik", core.sebep)
    else:
        dal = (_git_ok(core.yol, "symbolic-ref", "-q", "HEAD") or "").strip()
        try:
            mod = _session_start_modulu()
            mod.CORE = core.yol
            geri = mod._core_geri_sayisi()
            if not dal:
                b.ekle(UYARI, "çekirdek AYRIK HEAD'de (stable-rollback olabilir) — gerilik "
                       f"main'e göre değil HEAD'e göre: {geri}", "çekirdek gerilik")
            else:
                b.ekle(OK if geri == 0 else UYARI,
                       f"çekirdek origin/main'in {geri} commit gerisinde"
                       + (" — /core-guncelle" if geri else "") + f" (fetch {core.fetch_durum})",
                       "çekirdek gerilik")
        except Exception as e:
            b.olc("çekirdek gerilik", "çekirdek gerilik",
                  f"session_start._core_geri_sayisi yüklenemedi: {e}")
        cache = proj / ".tmp" / ".core_fetch_cache.json"
        try:
            ts = float(json.loads(cache.read_text(encoding="utf-8")).get("ts", 0))
            b.ekle(OK, "session_start son fetch: "
                   + _dt.datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M"),
                   "çekirdek fetch önbelleği (salt-okur)")
        except Exception:
            b.ekle(OK, "session_start fetch önbelleği yok/okunamadı (bilgi)",
                   "çekirdek fetch önbelleği (salt-okur)")
    _issue_satirlari(b, core, issue)
    return b


# ───────────────────────────── kapanış ─────────────────────────────
def _gun_araligi(tarih: _dt.date) -> tuple[str, str]:
    return f"{tarih.isoformat()} 00:00", f"{(tarih + _dt.timedelta(days=1)).isoformat()} 00:00"


def _gunun_commitleri(d: Depo, tarih: _dt.date) -> list[str] | None:
    bas, son = _gun_araligi(tarih)
    out = _git_ok(d.yol, "log", "--branches", f"--since={bas}", f"--until={son}",
                  "--format=%h %s", timeout=ZA_GIT * 2)
    return None if out is None else [s for s in out.splitlines() if s.strip()]


def _gunun_dosyalari(d: Depo, tarih: _dt.date, bugun: bool) -> set[str] | None:
    bas, son = _gun_araligi(tarih)
    out = _git_ok(d.yol, "log", "--branches", f"--since={bas}", f"--until={son}",
                  "--name-only", "--format=", timeout=ZA_GIT * 2)
    if out is None:
        return None
    dosyalar = {s.strip() for s in out.splitlines() if s.strip()}
    if bugun:
        st = _git_ok(d.yol, "status", "--porcelain", "-uall") or ""
        for s in st.splitlines():
            yol = s[3:].strip()
            if " -> " in yol:
                yol = yol.split(" -> ", 1)[1]
            if yol:
                dosyalar.add(yol.strip('"'))
    return dosyalar


def _dokunulan_paketler(proj: Path, dosyalar: set[str]) -> list[str]:
    sr = _source_root(proj).strip("/") + "/"
    pk = set()
    for f in dosyalar:
        f = f.replace("\\", "/")
        if f.startswith(sr):
            parca = f[len(sr):].split("/")
            if len(parca) >= 3:
                pk.add(f"{parca[0]}/{parca[1]}")
    return sorted(pk)


def _k1(proj: Path, depolar: list[Depo], tarih: _dt.date, bugun: bool) -> tuple[Bolum, list[str], set[str]]:
    b = Bolum("K1", f"Envanter — {tarih.isoformat()}")
    proje_dosya: set[str] = set()
    for d in depolar:
        if not d.var:
            b.olc(f"{d.ad}: günün commit'leri", f"{d.ad}: günün commit'leri", d.sebep)
            continue
        c = _gunun_commitleri(d, tarih)
        if c is None:
            b.olc(f"{d.ad}: günün commit'leri", f"{d.ad}: günün commit'leri", "git log başarısız")
            continue
        b.ekle(OK, f"{d.ad}: günün commit'i {len(c)} (yerel dallar)", f"{d.ad}: günün commit'leri")
        for s in c[:12]:
            b.ekle(OK, f"    {s[:110]}", f"{d.ad}: günün commit'leri")
        if len(c) > 12:
            b.ekle(OK, f"    … +{len(c) - 12}", f"{d.ad}: günün commit'leri")
        if d.ad == "proje":
            proje_dosya = _gunun_dosyalari(d, tarih, bugun) or set()
    paketler = _dokunulan_paketler(proj, proje_dosya)
    b.ekle(OK, f"o gün dokunulan paket {len(paketler)}"
           + (f": {', '.join(paketler)}" if paketler else "")
           + (" (commit + çalışma ağacı)" if bugun else " (commit; çalışma ağacı yalnız bugün için)"),
           "dokunulan paketler")
    return b, paketler, proje_dosya


def _gunun_metni(proj: Path, tarih: _dt.date) -> tuple[str | None, int]:
    """O günün commit mesajları + diff'lerin +/- satırları + o günün SESSION_NOTES blokları."""
    bas, son = _gun_araligi(tarih)
    rc, out, _ = _git(proj, "log", "--branches", f"--since={bas}", f"--until={son}",
                      "--format=%s%n%b", "-p", "--unified=0", "--no-color", "--no-ext-diff",
                      timeout=ZA_GIT * 4)
    if rc != 0:
        return None, 0
    parca = [s for s in out.splitlines()
             if not s.startswith(("+++", "---", "diff ", "index ", "@@"))]
    blok_say = 0
    sr = proj / _source_root(proj)
    if sr.is_dir():
        for p in sr.glob("*/*/SESSION_NOTES.md"):
            t = _oku(p) or ""
            ic = False
            for s in t.splitlines():
                if s.startswith("## "):
                    ic = s.startswith(f"## {tarih.isoformat()}")
                    blok_say += ic
                if ic:
                    parca.append(s)
    return "\n".join(parca), blok_say


def _k2(proj: Path, tarih: _dt.date, paketler: list[str], dosyalar: set[str]) -> Bolum:
    b = Bolum("K2", "İş listesi adayları (karar değil)")
    dosya = proj / "governance" / "deferred-triggers.md"
    metin = _oku(dosya)
    gunun, blok_say = _gunun_metni(proj, tarih)
    if metin is None:
        b.ekle(OK, "governance/deferred-triggers.md yok — gerekmedi", "iş listesi: aday tablo")
    else:
        kalemler = _kalemler(metin)
        neden: dict[str, list[str]] = {}
        kalem_by: dict[str, dict] = {}
        for k in kalemler:
            kalem_by.setdefault(k["kod"], k)
        for pk in paketler:
            rx = _paket_re(pk.split("/")[-1])
            for k in kalemler:
                if rx.search(k["blok"]) or rx.search(k["ust"]):
                    neden.setdefault(k["kod"], []).append(f"dokunulan paket {pk.split('/')[-1]}")
        if gunun is None:
            b.olc("günün commit/diff/SESSION_NOTES metnindeki T-kodları", "iş listesi: günün T-kodları",
                  "git log -p başarısız")
        else:
            for kod in dict.fromkeys(_T_KOD_RE.findall(gunun)):
                neden.setdefault(kod, []).append("günün commit/diff/notunda adı geçiyor")
        bas, _ = _gun_araligi(tarih)
        taban = _commit_once(proj, bas)
        degisen, _s = _degisen_satirlar(proj, "governance/deferred-triggers.md", taban)
        if degisen is not None:
            for k in kalemler:
                if any(k["satir"] <= x <= k["son"] for x in degisen):
                    neden.setdefault(k["kod"], []).append("satırı o gün değişti")
        b.ekle(OK, f"aday {len(neden)} kalem · o günün SESSION_NOTES bloğu {blok_say}",
               "iş listesi: aday tablo")
        b.ekle(OK, "| kalem | başlık | neden aday |", "iş listesi: aday tablo")
        for kod, nd in list(neden.items())[:40]:
            k = kalem_by.get(kod)
            bas_metin = (k["baslik"][:90] if k else "(iş listesinde tanımı YOK — arşive taşınmış ya da yeni)")
            b.ekle(UYARI, f"| {kod} | {bas_metin} | {'; '.join(dict.fromkeys(nd))} |",
                   "iş listesi: aday tablo")
        if len(neden) > 40:
            b.ekle(UYARI, f"… +{len(neden) - 40} aday", "iş listesi: aday tablo")
    resume = sorted({f for f in dosyalar if re.search(r"(^|/)governance/(archive/)?[^/]*-RESUME\.md$", f)})
    if gunun:
        for p in _resume_dosyalari(proj):
            if p.name in gunun:
                resume.append(f"governance/{p.name} (adı geçiyor)")
    b.ekle(OK, f"o gün değişen/adı geçen RESUME {len(resume)}"
           + (f": {', '.join(dict.fromkeys(resume))}" if resume else ""), "RESUME: günün dokunuşu")
    cm = _oku(proj / "CLAUDE.md")
    for pk in paketler:
        ad = pk.split("/")[-1]
        if cm is None:
            b.olc(f"{ad}: CLAUDE.md paket haritası satırı", "CLAUDE.md paket haritası", "CLAUDE.md yok")
            continue
        var = any(s.lstrip().startswith("|") and re.search(r"(?<![A-Za-z0-9])" + re.escape(ad), s)
                  for s in cm.splitlines())
        b.ekle(OK if var else UYARI, f"{ad}: CLAUDE.md paket haritasında satır "
               + ("var" if var else "YOK"), "CLAUDE.md paket haritası")
    return b


def _frontmatter_seed_var(t: str) -> bool:
    m = re.match(r"^---\r?\n(.*?)\r?\n---", t, re.S)
    return bool(m and re.search(r"^\s+seed\s*:", m.group(1), re.M))


def _k3(haf: Depo, tarih: _dt.date, bugun: bool) -> Bolum:
    b = Bolum("K3", "Hafıza")
    if not haf.var:
        b.olc("hafıza: günün ders dosyaları", "hafıza: günün dersleri", haf.sebep)
        return b
    dosyalar = _gunun_dosyalari(haf, tarih, bugun)
    if dosyalar is None:
        b.olc("hafıza: günün ders dosyaları", "hafıza: günün dersleri", "git log başarısız")
        return b
    for p in haf.yol.glob("*.md"):
        try:
            if _dt.date.fromtimestamp(p.stat().st_mtime) == tarih:
                dosyalar.add(p.name)
        except OSError:
            pass
    md = sorted(f for f in dosyalar if f.endswith(".md"))
    b.ekle(OK, f"o gün yazılan/değişen .md {len(md)} (git + çalışma ağacı + mtime)"
           + (f": {', '.join(md[:15])}{' …' if len(md) > 15 else ''}" if md else ""),
           "hafıza: günün dersleri")
    seedsiz = []
    for f in md:
        if not Path(f).name.startswith("feedback_"):
            continue
        t = _oku(haf.yol / f)
        if t is not None and not _frontmatter_seed_var(t):
            seedsiz.append(Path(f).name)
    b.ekle(OK if not seedsiz else UYARI, f"metadata.seed alanı OLMAYAN günün dersi {len(seedsiz)}"
           + (f": {', '.join(seedsiz)}" if seedsiz else ""), "hafıza: metadata.seed")
    kirli = len([s for s in (_git_ok(haf.yol, "status", "--porcelain") or "").splitlines() if s.strip()])
    out = _git_ok(haf.yol, "rev-list", "--count", "@{u}..HEAD")
    ileri = out.strip() if out is not None else "ÖLÇÜLEMEDİ (upstream yok)"
    b.ekle(OK if kirli == 0 and ileri == "0" else FAIL,
           f"hafıza deposu: commit'siz {kirli} dosya · push'suz commit {ileri}", "hafıza: commit/push")
    return b


def _alt_arac(proj: Path, core: Depo, betik: str, args: list[str]) -> tuple[int | None, str, str]:
    if not core.var:
        return None, "", core.sebep
    yol = core.yol / "scripts" / betik
    if not yol.is_file():
        return None, "", f"{betik} yok"
    return _kos([sys.executable, str(yol), *args], cwd=proj, timeout=ZA_ARAC, env=_cocuk_env(proj))


def _k4(proj: Path, haf: Depo, alt: dict, core: Depo, issue: tuple[object | None, str],
        hizli: bool) -> Bolum:
    b = Bolum("K4", "Gözlemler (alt araçlar)")
    st = proj / ".tmp" / "recall-index.status"
    try:
        j = json.loads(st.read_text(encoding="utf-8"))
        ders = None
        if haf.var:
            ders = len([p for p in haf.yol.glob("*.md")
                        if p.name != "MEMORY.md" and not p.name.startswith("_indeks")])
        zaman = str(j.get("zaman", ""))
        taze = zaman[:10] == _dt.date.today().isoformat()
        iyi = j.get("sonuc") == "OK" and taze and not j.get("yetim")
        b.ekle(OK if iyi else UYARI,
               f"recall-index: sonuc {j.get('sonuc')} · zaman {zaman}{'' if taze else ' (bugünden DEĞİL)'}"
               f" · yetim {j.get('yetim')} · memory {j.get('memory')} · dizindeki ders .md "
               f"{ders if ders is not None else '?'}", "recall-index.status")
    except FileNotFoundError:
        b.olc("recall-index.status", "recall-index.status", ".tmp/recall-index.status yok")
    except Exception as e:
        b.olc("recall-index.status", "recall-index.status", f"okunamadı: {e}")

    if hizli:
        for ad in ("seed_memory --terfi-adaylari", "izin_bekleme_taramasi --gun 1",
                   "team_setup --wt-denetim"):
            b.olc(ad, ad, "--hizli: koşulmadı")
    else:
        rc, out, err = alt["seed"]
        if rc is None:
            b.olc("seed_memory --terfi-adaylari", "seed_memory --terfi-adaylari", err)
        else:
            sec = out.split("GÜN-SONU KARARI BEKLEYENLER", 1)
            if len(sec) < 2:
                b.olc("seed_memory --terfi-adaylari", "seed_memory --terfi-adaylari",
                      f"'GÜN-SONU KARARI BEKLEYENLER' bölümü yok (rc={rc})")
            else:
                g = sec[1]
                evet = re.search(r"'evet' kovası (\d+)", g)
                yok = re.search(r"'<YOK>' kovası (\d+)", g)
                taze = re.search(r"\(a-taze\) (\d+|ÖLÇÜLEMEDİ)", g)
                say = {"evet": evet.group(1) if evet else "?", "<YOK>": yok.group(1) if yok else "?",
                       "(a-taze)": taze.group(1) if taze else "?"}
                bos = all(v == "0" for v in say.values())
                b.ekle(OK if bos else UYARI, "seed_memory GÜN-SONU KARARI BEKLEYENLER: "
                       + " · ".join(f"{k} {v}" for k, v in say.items()) + f" (rc={rc})",
                       "seed_memory --terfi-adaylari")
        rc, out, err = alt["izin"]
        if rc is None:
            b.olc("izin_bekleme_taramasi --gun 1", "izin_bekleme_taramasi --gun 1", err)
        else:
            oz = next((s for s in out.splitlines() if s.startswith("[izin] OZET")), None)
            olc = [s for s in out.splitlines() if s.startswith("[izin] OLCULEMEDI")]
            if oz is None:
                b.olc("izin_bekleme_taramasi --gun 1", "izin_bekleme_taramasi --gun 1",
                      (olc[0][:150] if olc else f"OZET satırı yok (rc={rc}) {_hata(rc, err)}"))
            else:
                olay = re.search(r"olay=(\d+)", oz)
                b.ekle(OK if olay and olay.group(1) == "0" else UYARI,
                       oz[len("[izin] "):][:260] + f" (rc={rc})", "izin_bekleme_taramasi --gun 1")
        rc, out, err = alt["wt"]
        if rc is None:
            b.olc("team_setup --wt-denetim", "team_setup --wt-denetim", err)
        else:
            sat = [s.strip() for s in out.splitlines() if s.strip()]
            # Bulgu = `[FAIL]` önekli satır (team_setup `say(FAIL, …)`); "0 HASAT ADAYI" gibi bilgi
            # satırları sayılmaz. Hüküm rc'dedir (1 = operatör müdahalesi).
            bulgu = sum(1 for s in sat if re.match(r"^\[\s*FAIL\s*\]", s))
            hukum = next((s for s in reversed(sat) if "worktree denetimi" in s), sat[-1] if sat else "")
            b.ekle(OK if rc == 0 else FAIL, f"wt-denetim rc={rc} · [FAIL] satırı {bulgu} · {hukum[:150]}",
                   "team_setup --wt-denetim")
    _issue_satirlari(b, core, issue)
    return b


def _k5(depolar: list[Depo], ag: bool, pr_sonuc: dict) -> Bolum:
    b = Bolum("K5", "Git")
    for d in depolar:
        if not d.var:
            b.olc(f"{d.ad}: git durumu", f"{d.ad}: git", d.sebep)
            continue
        dallar = _yerel_dallar(d)
        b.ekle(OK if not dallar else UYARI, f"{d.ad}: main dışı yerel dal "
               f"{'?' if dallar is None else len(dallar)}"
               + (f" ({', '.join(dallar[:10])})" if dallar else ""), f"{d.ad}: yerel dallar")
        uz, kaynak = _uzak_dallar(d, ag)
        if uz is None:
            b.olc(f"{d.ad}: uzak dallar", f"{d.ad}: uzak dallar", kaynak)
        else:
            b.ekle(OK if not uz else UYARI, f"{d.ad}: uzakta main dışı dal {len(uz)}"
                   + (f" ({', '.join(uz[:10])})" if uz else "") + f" [{kaynak}]", f"{d.ad}: uzak dallar")
        out = _git_ok(d.yol, "log", "--oneline", "refs/remotes/origin/main..refs/heads/main")
        if out is None:
            b.olc(f"{d.ad}: git log origin/main..main", f"{d.ad}: origin/main..main",
                  "main ya da origin/main ref'i yok")
        else:
            c = [s for s in out.splitlines() if s.strip()]
            b.ekle(OK if not c else FAIL, f"{d.ad}: git log origin/main..main → {len(c)} commit"
                   + (f" ({'; '.join(x[:60] for x in c[:5])})" if c else ""), f"{d.ad}: origin/main..main")
        _pr_satiri(b, d, pr_sonuc.get(d.ad))
    return b


def _k6(alt: dict) -> Bolum:
    b = Bolum("K6", "Geçici dosyalar")
    rc, out, err = alt["gecici"]
    if rc is None:
        b.olc("gecici_temizlik --ozet", "gecici_temizlik --ozet", err)
    else:
        ilk = next((s.strip() for s in out.splitlines() if s.strip()), "")
        if not ilk:
            b.olc("gecici_temizlik --ozet", "gecici_temizlik --ozet", f"boş çıktı (rc={rc}) {_hata(rc, err)}")
        else:
            b.ekle(OK if rc == 0 else UYARI, f"{ilk[:200]} (rc={rc})", "gecici_temizlik --ozet")
    return b


# ───────────────────────────── çıktı ─────────────────────────────
BAKILMAYANLAR_ORTAK = [
    "SAP sistemi / ADT bağlantısı (bu araç SAP'ye bağlanmaz)",
    "kalemin İÇERİĞİNİN doğruluğu — iş listesi kalemleri yalnız ADAY olarak dizilir; kova ve "
    "paket eşlemesi anahtar kelimeyle SEZGİSELDİR (kova: DURUM + başlık satırı; paket: kalem "
    "bloğu + üst ## başlığı, paket adı / önek-siz kısa adı)",
    "'main'e girmiş mi' hükmü (squash-merge'de git cherry/--is-ancestor yanıltır) — yalnız "
    "origin/main..main ve dal listeleri raporlanır",
    "arşiv dosyaları (governance/archive/) — iş listesi ve RESUME taramasında",
]
BAKILMAYANLAR = {
    "acilis": BAKILMAYANLAR_ORTAK + [
        "iş listesinde aktif pakete ait OLMAYAN kalemler (yalnız aktif paketinkiler)",
        "gün-sonu alt araçları (seed_memory, izin taraması, wt-denetim) — yalnız --kapanis",
    ],
    "kapanis": BAKILMAYANLAR_ORTAK + [
        "uzak dallardaki (yalnız origin'de duran) commit'ler — K1 yerel dalları sayar",
        "SESSION_NOTES dışındaki not dosyalarında geçen T-kodları",
        "hafıza dışındaki makine-lokal yüzeyler (~/.claude ayarları, plugin'ler)",
    ],
}


def _kapsam(bolumler: list[Bolum], mod: str) -> dict:
    bakilan: dict[str, dict[str, int]] = {}
    olc: list[str] = []
    for b in bolumler:
        for s in b.satirlar:
            d = bakilan.setdefault(s["yuzey"], {})
            d[s["isaret"]] = d.get(s["isaret"], 0) + 1
            if s["isaret"] == OLC:
                olc.append(f"{b.kod} {s['metin']}: {s['sebep']}")
    return {"bakilan": bakilan, "olculemedi": olc, "bakilmayan": BAKILMAYANLAR[mod]}


def _markdown(rapor: dict) -> str:
    out = [f"# OTURUM DURUMU — {rapor['mod_ad']} · {rapor['tarih']} · proje: {rapor['proje']}",
           f"_salt-okur · gate değil · süre {rapor['sure_sn']} sn · ağ: {rapor['ag']}_", ""]
    for b in rapor["bolumler"]:
        out.append(f"## {b['kod']} {b['baslik']}")
        for s in b["satirlar"]:
            if s["isaret"] == OLC:
                out.append(f"- {OLC}: {s['sebep']} — {s['metin']}")
            else:
                out.append(f"- {s['isaret']} {s['metin']}")
        out.append("")
    k = rapor["kapsam"]
    out.append("## KAPSAM BEYANI")
    out.append(f"Bakılan yüzeyler ({len(k['bakilan'])}; bu koşumda ölçülenlerden türetildi):")
    for y, say in k["bakilan"].items():
        out.append(f"- {y}: " + " ".join(f"{i}{n}" if i != OLC else f"{OLC} {n}" for i, n in say.items()))
    out.append(f"ÖLÇÜLEMEDİ ({len(k['olculemedi'])}):" + ("" if k["olculemedi"] else " yok"))
    for s in k["olculemedi"]:
        out.append(f"- {s}")
    out.append("Bakılmayanlar (bu araç ölçmez):")
    for s in k["bakilmayan"]:
        out.append(f"- {s}")
    return "\n".join(out) + "\n"


def calistir(mod: str, tarih: _dt.date, ag: bool, hizli: bool, proj: Path) -> dict:
    t0 = time.perf_counter()
    simdi = _dt.datetime.now()
    depolar = _depolar(proj)
    core = depolar[1]
    _fetch_hepsi(depolar, ag)
    rollup = mod == "kapanis"
    bugun = tarih == simdi.date()
    with _cf.ThreadPoolExecutor(max_workers=8) as ex:
        f_pr = {d.ad: ex.submit(_pr_cagir, d, rollup) for d in depolar}
        f_issue = ex.submit(_issue_cagir, core)
        f_alt = {}
        if mod == "kapanis":
            if not hizli:
                f_alt["seed"] = ex.submit(_alt_arac, proj, core, "seed_memory.py", ["--terfi-adaylari"])
                f_alt["izin"] = ex.submit(_alt_arac, proj, core, "izin_bekleme_taramasi.py", ["--gun", "1"])
                f_alt["wt"] = ex.submit(_alt_arac, proj, core, "team_setup.py", ["--wt-denetim"])
            f_alt["gecici"] = ex.submit(_alt_arac, proj, core, "gecici_temizlik.py", ["--ozet"])
        bolumler: list[Bolum] = []
        if mod == "acilis":
            pr = {k: f.result() for k, f in f_pr.items()}
            bolumler.append(_a1_depolar(depolar, ag, pr))
            ab, pkgs = _aktif_bolumu(proj, "A3")
            bolumler.append(_a2_gun_sonu(proj, depolar, pkgs))
            bolumler.append(ab)
            bolumler.append(_a4_isler(proj, pkgs, simdi))
            bolumler.append(_a5_cekirdek(proj, core, f_issue.result()))
        else:
            k1, paketler, dosyalar = _k1(proj, depolar, tarih, bugun)
            bolumler.append(k1)
            bolumler.append(_k2(proj, tarih, paketler, dosyalar))
            bolumler.append(_k3(depolar[2], tarih, bugun))
            alt = {k: f.result() for k, f in f_alt.items()}
            bolumler.append(_k4(proj, depolar[2], alt, core, f_issue.result(), hizli))
            pr = {k: f.result() for k, f in f_pr.items()}
            bolumler.append(_k5(depolar, ag, pr))
            bolumler.append(_k6(alt))
            bolumler.append(_aktif_bolumu(proj, "K7")[0])
    kapsam = _kapsam(bolumler, mod)
    return {
        "mod": mod, "mod_ad": "AÇILIŞ" if mod == "acilis" else "GÜN SONU",
        "tarih": tarih.isoformat(), "proje": str(proj),
        "ag": "açık (fetch + ls-remote)" if ag else "kapalı (--no-fetch)",
        "sure_sn": round(time.perf_counter() - t0, 1),
        "bolumler": [{"kod": b.kod, "baslik": b.baslik, "satirlar": b.satirlar} for b in bolumler],
        "kapsam": kapsam,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Oturum açılışı / gün sonu veri toplayıcı "
                                 "(salt-okur; gate DEĞİL — çıkış daima 0, kullanım hatası 2)")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--acilis", action="store_true", help="oturum açılışı raporu (A1-A5)")
    g.add_argument("--kapanis", action="store_true", help="gün sonu raporu (K1-K7)")
    ap.add_argument("--tarih", help="--kapanis günü YYYY-MM-DD (varsayılan bugün, yerel saat)")
    ap.add_argument("--json", action="store_true", help="JSON çıktı")
    ap.add_argument("--no-fetch", action="store_true", help="git fetch / ls-remote yapma")
    ap.add_argument("--hizli", action="store_true", help="--kapanis: K4 alt araçlarını koşma")
    ap.add_argument("--cikti", metavar="DOSYA", help="raporu dosyaya yaz")
    a = ap.parse_args(argv)
    try:
        tarih = _dt.date.fromisoformat(a.tarih) if a.tarih else _dt.date.today()
    except ValueError:
        ap.error(f"--tarih YYYY-MM-DD olmalı: {a.tarih!r}")
    if a.tarih and not a.kapanis:
        ap.error("--tarih yalnız --kapanis ile kullanılır")
    if a.hizli and not a.kapanis:
        ap.error("--hizli yalnız --kapanis ile kullanılır")
    proj = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    rapor = calistir("acilis" if a.acilis else "kapanis", tarih, not a.no_fetch, a.hizli, proj)
    metin = (json.dumps(rapor, ensure_ascii=False, indent=1) + "\n") if a.json else _markdown(rapor)
    if a.cikti:
        Path(a.cikti).write_text(metin, encoding="utf-8")
        print(f"[oturum_durumu] rapor yazıldı: {a.cikti} ({rapor['sure_sn']} sn)")
    else:
        sys.stdout.write(metin)
    return 0


if __name__ == "__main__":
    sys.exit(main())
