#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cekirdek_yenilikler — iki çekirdek ref'i arasında kullanıcıya görünen yenilikleri özetler.

    python core/scripts/cekirdek_yenilikler.py --once <ref> [--sonra <ref>] [--ozet | --json]

Repo = bu dosyanın çekirdek kökü (`git -C`); `--repo <yol>` yalnız test ve özel kullanım
içindir. `--sonra` verilmezse `HEAD`. Ağ kullanılmaz: yalnız yerel ref'ler okunur.

NE ÖLÇER
  ① `YENILIKLER.md` girdileri — `--sonra`da olup `--once`de olmayan `## YYYY-MM-DD — <başlık>`
     başlıkları (çoklu küme farkı; aynı başlık iki kez yazılırsa iki girdi sayılır). Dosya iki
     ref'ten birinde yoksa o ref için BOŞ sayılır (`git cat-file --batch` "missing" der).
     Ayraç `—` `–` `-` üçü de kabul edilir. Kod çiti (``` / ~~~) içindeki satırlar başlık
     DEĞİLDİR. SÖZLEŞME (lider kararı 2026-12-13): girdi = belgenin ÜST DÜZEYİNDEKİ ATX
     satırı (sütun 0-3'te `## `). Satır tabanlı okunur, markdown ayrıştırıcısı DEĞİLDİR —
     kâhin (markdown-it commonmark) ile ölçülen bilinçli ayrışmalar: setext başlık, alıntı/
     liste içi `## ` girdi sayılmaz; HTML bloğu içindeki `## ` satırı girdi sayılır.
     Tarihsiz `## ` başlıkları ile tarih taşıyan ama sözleşme dışı biçimler (setext · alıntı ·
     liste · 4+ boşluk girinti) girdi SAYILMAZ ama "biçim dışı" diye adıyla raporlanır
     (yazım hatası sessiz sıfıra dönmesin).
     ⚠ Girdi kimliği başlık metnidir: başlığı sonradan düzeltilen girdi "yeni" görünür;
     gövdesi değişen girdi görünmez (bilinçli sınır).
  ② `claude/commands` · `claude/skills` · `claude/agents` değişiklikleri —
     `git diff --name-status -z --no-renames <once>...<sonra>` (üç nokta = ortak atadan
     sonra), ortak ata yoksa iki nokta. Gerekçe: `once` yerelde önde olan commit taşırsa
     iki nokta o commit'in eklediği komutu "silinen" diye gösterirdi.
       komut  = `claude/commands/**/<ad>.md`  → `/<ad>`
       skill  = `claude/skills/<ad>/…` — `SKILL.md` eklendiyse yeni, silindiyse silinen,
                başka her değişiklik değişen
       ajan   = `claude/agents/**/<ad>.md`    → `<ad>`
     Bu kurala uymayan yollar (ör. `claude/commands/README.txt`) sayılmaz, KAPSAM'da sayıyla yazılır.
  ③ `--ozet` tek satır: `N yenilik · yeni komut: /a /b · değişen komut: /c · …`
     `--json` tüm alanlar + kapsam.

ÇIKIŞ: 0 tamam · 2 kullanım hatası / ref çözülemedi · 1 beklenmeyen hata
SÜRE: `ozetle(..., sure=<sn>)` toplam bir süre sınırı uygular — her git çağrısı kalan süreyi
alır, aşılırsa `TimeoutError`. session_start bu fonksiyonu süreç içinde ~1 sn sınırla çağırır.
"""
from __future__ import annotations

import json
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

DOSYA = "YENILIKLER.md"
KOMUT_KOKU = "claude/commands/"
SKILL_KOKU = "claude/skills/"
AJAN_KOKU = "claude/agents/"
YOLLAR = ("claude/commands", "claude/skills", "claude/agents")
OZET_AD_TAVANI = 6

BASLIK_RE = re.compile(r"^ {0,3}##(?:[ \t]+(.*?))?[ \t]*$")
GIRDI_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})[ \t]+[—–-][ \t]+(\S.*)$")
CIT_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
KAPANIS_RE = re.compile(r"(?:^|[ \t]+)#+[ \t]*$")
GOMULU_RE = re.compile(r"^[ \t]*(?:>[ \t]*)*(?:(?:[-*+]|\d{1,9}[.)])[ \t]+)?(?:>[ \t]*)*##[ \t]+"
                       r"(\d{4}-\d{2}-\d{2}[ \t]+[—–-][ \t]+\S.*)$")
SETEXT_RE = re.compile(r"^ {0,3}(?:-+|=+)[ \t]*$")


class KullanimHatasi(Exception):
    """exit 2 — kullanıcı girdisi ya da ref sorunu."""


def cekirdek_koku() -> Path:
    return Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------- git (süre sınırlı)
class _Saat:
    def __init__(self, sure: float | None):
        self.son = None if sure is None else time.monotonic() + sure

    def kalan(self) -> float | None:
        if self.son is None:
            return 60.0
        k = self.son - time.monotonic()
        if k <= 0:
            raise TimeoutError("sure siniri asildi")
        return k


def _git(repo: Path, saat: _Saat, *args: str, girdi: bytes | None = None) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(["git", "-C", str(repo), *args], input=girdi, capture_output=True,
                              timeout=saat.kalan())
    except subprocess.TimeoutExpired as e:
        raise TimeoutError(f"git {args[0]} sure siniri asildi") from e


def _ref_coz(repo: Path, saat: _Saat, ref: str) -> str:
    if not ref or ref.startswith("-") or any(c in ref for c in "\0\n\r"):
        raise KullanimHatasi(f"gecersiz ref: {ref!r}")
    r = _git(repo, saat, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    sha = r.stdout.decode("ascii", "replace").strip()
    if r.returncode != 0 or not re.fullmatch(r"[0-9a-f]{40,64}", sha):
        raise KullanimHatasi(f"ref commit'e cozulemedi: {ref!r} (repo {repo})")
    return sha


def _dosyalar(repo: Path, saat: _Saat, shalar: list[str]) -> list[str | None]:
    """`<sha>:YENILIKLER.md` içerikleri tek `cat-file --batch` çağrısıyla; yoksa None."""
    girdi = "".join(f"{s}:{DOSYA}\n" for s in shalar).encode("ascii")
    r = _git(repo, saat, "cat-file", "--batch", girdi=girdi)
    if r.returncode != 0:
        raise RuntimeError(f"git cat-file --batch rc={r.returncode}: "
                           f"{r.stderr.decode('utf-8', 'replace').strip()[:200]}")
    veri, i, sonuc = r.stdout, 0, []
    for _ in shalar:
        j = veri.index(b"\n", i)
        bas = veri[i:j].decode("utf-8", "replace").split()
        i = j + 1
        if len(bas) == 3 and bas[1] == "blob":
            n = int(bas[2])
            sonuc.append(veri[i:i + n].decode("utf-8", "replace"))
            i += n + 1
        elif bas and bas[-1] == "missing":
            sonuc.append(None)
        else:
            raise RuntimeError(f"cat-file beklenmeyen yanit: {' '.join(bas)[:120]}")
    return sonuc


def _degisiklikler(repo: Path, saat: _Saat, once: str, sonra: str) -> tuple[list[tuple[str, str]], str]:
    temel = ["diff", "--name-status", "-z", "--no-renames", "--no-ext-diff"]
    r = _git(repo, saat, *temel, f"{once}...{sonra}", "--", *YOLLAR)
    kip = "ortak-ata"
    if r.returncode != 0:
        r = _git(repo, saat, *temel, once, sonra, "--", *YOLLAR)
        kip = "iki-nokta (ortak ata yok)"
    if r.returncode != 0:
        raise RuntimeError(f"git diff rc={r.returncode}: "
                           f"{r.stderr.decode('utf-8', 'replace').strip()[:200]}")
    parca = r.stdout.decode("utf-8", "replace").split("\0")
    cikti = []
    k = 0
    while k + 1 < len(parca):
        durum, yol = parca[k], parca[k + 1]
        if not durum:
            break
        cikti.append((durum[:1], yol))
        k += 2
    return cikti, kip


# ---------------------------------------------------------------- ayrıştırma
def basliklar(metin: str | None) -> tuple[list[tuple[str, str]], list[str]]:
    """(girdiler[(tarih, başlık)], biçim-dışı başlık metinleri)."""
    if not metin:
        return [], []
    girdi, disi = [], []
    cit: str | None = None
    son_satir = ""
    for satir in metin.lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        m = CIT_RE.match(satir)
        if m:
            isaret = m.group(1)
            if cit is None:
                cit = isaret
                continue
            if isaret[0] == cit[0] and len(isaret) >= len(cit) and not satir.strip()[len(isaret):].strip():
                cit = None
            continue
        if cit is not None:
            continue
        onceki, son_satir = son_satir, satir
        b = BASLIK_RE.match(satir)
        if not b:
            # Sözleşme dışı ama tarih taşıyan biçimler girdi DEĞİL — sessiz kalmasın diye adıyla.
            g = GOMULU_RE.match(satir)
            if g:
                disi.append(f"{g.group(1).strip()} (üst düzey ATX değil: alıntı/liste/girinti)")
            elif SETEXT_RE.match(satir) and GIRDI_RE.match(onceki.strip()):
                disi.append(f"{onceki.strip()} (setext)")
            continue
        ic = KAPANIS_RE.sub("", (b.group(1) or "")).strip()
        g = GIRDI_RE.match(ic)
        if g:
            girdi.append((g.group(1), g.group(2).strip()))
        else:
            disi.append(ic)
    return girdi, disi


def _cikar(sonra: list, once: list) -> list:
    kalan: dict = {}
    for x in once:
        kalan[x] = kalan.get(x, 0) + 1
    yeni = []
    for x in sonra:
        if kalan.get(x, 0):
            kalan[x] -= 1
        else:
            yeni.append(x)
    return yeni


def sinifla(degisen: list[tuple[str, str]]) -> tuple[dict, int]:
    grup = {t: {"yeni": [], "degisen": [], "silinen": []} for t in ("komut", "skill", "ajan")}
    disi = 0

    def ekle(tur: str, kova: str, ad: str) -> None:
        if ad not in grup[tur][kova]:
            grup[tur][kova].append(ad)

    skill_durum: dict[str, set] = {}
    for durum, yol in degisen:
        kova = {"A": "yeni", "D": "silinen"}.get(durum, "degisen")
        if yol.startswith(KOMUT_KOKU) and yol.endswith(".md"):
            ekle("komut", kova, "/" + yol.rsplit("/", 1)[-1][:-3])
        elif yol.startswith(AJAN_KOKU) and yol.endswith(".md"):
            ekle("ajan", kova, yol.rsplit("/", 1)[-1][:-3])
        elif yol.startswith(SKILL_KOKU) and yol.count("/") >= 3:
            ad, ic = yol[len(SKILL_KOKU):].split("/", 1)
            s = skill_durum.setdefault(ad, set())
            s.add("yeni" if ic == "SKILL.md" and durum == "A" else
                  "silinen" if ic == "SKILL.md" and durum == "D" else "degisen")
        else:
            disi += 1
    for ad, s in skill_durum.items():
        ekle("skill", "yeni" if "yeni" in s else "silinen" if "silinen" in s else "degisen", ad)
    for t in grup.values():
        for v in t.values():
            v.sort()
    # Bir ad hem yeni hem silinen kovasına giremez: aynı yol tek durum taşır (--no-renames).
    return grup, disi


# ---------------------------------------------------------------- ana fonksiyon
def ozetle(repo: Path, once: str, sonra: str = "HEAD", sure: float | None = None) -> dict:
    saat = _Saat(sure)
    repo = Path(repo)
    s_once = _ref_coz(repo, saat, once)
    s_sonra = _ref_coz(repo, saat, sonra)
    m_once, m_sonra = _dosyalar(repo, saat, [s_once, s_sonra])
    g_once, _ = basliklar(m_once)
    g_sonra, disi = basliklar(m_sonra)
    yeni = _cikar(g_sonra, g_once)
    degisen, kip = _degisiklikler(repo, saat, s_once, s_sonra)
    grup, kapsam_disi = sinifla(degisen)
    return {
        "once": once, "sonra": sonra, "once_sha": s_once, "sonra_sha": s_sonra,
        "yenilikler": [{"tarih": t, "baslik": b} for t, b in yeni],
        **grup,
        "kapsam": {
            "yenilikler_dosyasi": {"once": m_once is not None, "sonra": m_sonra is not None},
            "girdi_sayisi": {"once": len(g_once), "sonra": len(g_sonra)},
            "bicim_disi_baslik": disi,
            "diff_kipi": kip,
            "diff_yollari": list(YOLLAR),
            "kurala_uymayan_yol": kapsam_disi,
        },
    }


_ETIKET = (("komut", "yeni", "yeni komut"), ("komut", "degisen", "değişen komut"),
           ("komut", "silinen", "silinen komut"), ("skill", "yeni", "yeni skill"),
           ("skill", "degisen", "değişen skill"), ("skill", "silinen", "silinen skill"),
           ("ajan", "yeni", "yeni ajan"), ("ajan", "degisen", "değişen ajan"),
           ("ajan", "silinen", "silinen ajan"))


def ozet_satiri(s: dict) -> str:
    parca = [f"{len(s['yenilikler'])} yenilik"]
    for tur, kova, etiket in _ETIKET:
        adlar = s[tur][kova]
        if adlar:
            gor = " ".join(adlar[:OZET_AD_TAVANI])
            if len(adlar) > OZET_AD_TAVANI:
                gor += f" +{len(adlar) - OZET_AD_TAVANI}"
            parca.append(f"{etiket}: {gor}")
    if len(parca) == 1:
        parca.append("komut/skill/ajan değişikliği yok")
    k = s["kapsam"]
    if k["bicim_disi_baslik"]:
        parca.append(f"biçim dışı başlık: {len(k['bicim_disi_baslik'])}")
    return " · ".join(parca)


def kapsam_satiri(s: dict) -> str:
    k = s["kapsam"]
    d = k["yenilikler_dosyasi"]
    return (f"KAPSAM: {DOSYA} `## YYYY-MM-DD — başlık` girdileri (once "
            f"{'var' if d['once'] else 'YOK'} {k['girdi_sayisi']['once']} · sonra "
            f"{'var' if d['sonra'] else 'YOK'} {k['girdi_sayisi']['sonra']}; kod çiti içi sayılmaz; "
            f"biçim dışı ## başlık {len(k['bicim_disi_baslik'])}) + git diff "
            f"[{k['diff_kipi']}] {' '.join(k['diff_yollari'])} (kurala uymayan yol "
            f"{k['kurala_uymayan_yol']}, sayılmadı). BAKILMAYAN: girdi gövdesi değişiklikleri · "
            f"başka klasörlerdeki davranış değişiklikleri · uzak depo (ağ yok, yalnız yerel ref).")


def metin_yaz(s: dict) -> str:
    sat = [f"ÇEKİRDEK YENİLİKLERİ {s['once']} ({s['once_sha'][:7]}) → {s['sonra']} ({s['sonra_sha'][:7]})", ""]
    sat.append(f"① {DOSYA}: {len(s['yenilikler'])} yeni girdi")
    sat += [f"   {y['tarih']} — {y['baslik']}" for y in s["yenilikler"]]
    for b in s["kapsam"]["bicim_disi_baslik"]:
        sat.append(f"   [biçim dışı başlık, sayılmadı] ## {b}")
    sat.append("② komut / skill / ajan:")
    hic = True
    for tur, kova, etiket in _ETIKET:
        if s[tur][kova]:
            hic = False
            sat.append(f"   {etiket}: {' '.join(s[tur][kova])}")
    if hic:
        sat.append("   değişiklik yok")
    sat += ["", kapsam_satiri(s)]
    return "\n".join(sat)


def _arguman(argv: list[str]) -> dict:
    a: dict = {"once": None, "sonra": "HEAD", "repo": None, "ozet": False, "json": False}
    i = 0
    while i < len(argv):
        x = argv[i]
        if x in ("--once", "--sonra", "--repo"):
            if i + 1 >= len(argv):
                raise KullanimHatasi(f"{x} bir deger ister")
            a[x[2:]] = argv[i + 1]
            i += 2
            continue
        if x in ("--ozet", "--json"):
            a[x[2:]] = True
        elif x in ("-h", "--help"):
            print(__doc__)
            raise SystemExit(0)
        else:
            raise KullanimHatasi(f"bilinmeyen arguman: {x!r} (gecerli: --once --sonra --repo --ozet --json)")
        i += 1
    if not a["once"]:
        raise KullanimHatasi("--once <ref> zorunlu")
    if a["ozet"] and a["json"]:
        raise KullanimHatasi("--ozet ile --json birlikte verilmez")
    return a


def main(argv: list[str] | None = None) -> int:
    try:
        a = _arguman(sys.argv[1:] if argv is None else argv)
        repo = Path(a["repo"]) if a["repo"] else cekirdek_koku()
        if not (repo / ".git").exists():
            raise KullanimHatasi(f"git deposu degil: {repo}")
        s = ozetle(repo, a["once"], a["sonra"])
    except KullanimHatasi as e:
        print(f"[RED] {e}", file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001
        print(f"[HATA] {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    if a["json"]:
        print(json.dumps(s, ensure_ascii=False, indent=2))
    elif a["ozet"]:
        print(ozet_satiri(s))
    else:
        print(metin_yaz(s))
    return 0


if __name__ == "__main__":
    sys.exit(main())
