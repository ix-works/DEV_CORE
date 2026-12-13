#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OTURUM DURUMU — `scripts/oturum_durumu.py` korpusu (sahte proje + sahte çekirdek + sahte hafıza).

NEDEN BU KORPUS VAR
-------------------
Araç bir GÖZLEMCİDİR: çıkış kodu daima 0 ⇒ kusurları SESSİZDİR. Çivilenen sınıflar:
  · SAHTE SIFIR   : iş listesi kalemi tanınmayan biçimde ise "aday 0" (üç biçim: `## … (T-X)` ·
                    `### T-X` · `- **T-X — …:**`) · aktif paket kaynaklarından biri okunmazsa
                    drift görünmez · 7 gün süzgeci çalışmazsa eski kalem "yeni" görünür
  · YANLIŞ HEDEF  : `gh` `--repo`'suz çağrılırsa cwd'den repo çıkarır (junction → yanlış repo)
  · YAN ETKİ      : araç salt-okurdur — proje ağacına (ör. çekirdek fetch önbelleği) yazmaz
  · SESSİZ TEMİZ  : ölçülemeyen yüzey ÖLÇÜLEMEDİ yazar, KAPSAM BEYANI sıfır-bulgu anında da basılır
Ölçülen şey rapor METNİ ve `--json` satırlarıdır; çıkış kodu yalnız kullanım hatasında anlamlıdır.

BAĞLAMLAR
  kök A : "bozuk" proje — aktif paket drift'i, push'suz main commit'i, kapanmamış otonom defteri,
          kirli+push'suz hafıza, çekirdek origin'in 2 gerisinde, açık PR + Issue (sahte gh)
  kök B : "temiz" proje — hiçbir satır ✗ değil; iş listesi yok → "gerekmedi"
  kök C : ÜÇÜNCÜ BAĞLAM, başka şekil — git'siz/çekirdeksiz/hafızasız kök + gh YOK (çökmez,
          ÖLÇÜLEMEDİ yazar) · ağ AÇIK koşum: origin YEREL çıplak depo (fetch + ls-remote gerçekten
          koşar; prune'suz bayat uzak ref listelenmez; GitHub olmayan origin'de PR ÖLÇÜLEMEDİ)

VEKTÖRLER
  A01 --acilis --json: bölümler A1..A5, rc 0
  A02 aktif paket: CLAUDE.md + project.yaml = ZSD001_CLC, state = ZSD001_ESKI → ✗ TUTARSIZ
  A03 iş listesi `## … (T-X)` biçimli kalem adayda (T-SD001-A)
  A04 iş listesi `### T-X` biçimli kalem adayda (T-SD001-B)
  A05 iş listesi madde biçimli kalem adayda; paket adı yalnız ÜST ## başlıkta (T-SD001-C)
  A06 başka paketin kalemi adayda YOK (T-SD000-X)
  A07 7 günden eski kalem adayda YOK, "dokunulmamış" listesinde VAR (T-SD001-OLD)
  A08 kova: A tetik (DURUM'da önce tetik, sonra "kullanıcı") · B kullanıcı · C bizde
  A09 otonom: BİTTİ-RAPOR-BEKLİYOR → ✗ · KAPANDI → ✓
  A10 proje origin/main..main = 1 → ✗
  A11 hafıza commit'siz + push'suz → ✗
  A12 açık PR (sahte gh) listelenir; hafıza deposunda gh hata → ÖLÇÜLEMEDİ satırı (çökme yok)
  A13 çekirdek origin/main'in 2 commit gerisinde
  A14 çekirdek Issue 2; durum etiketi olmayan "yeni bildirim" diye işaretlenir
  A15 her gh çağrısı `--repo <ORG>/<REPO>` taşır (sahte gh argv günlüğü)
  A16 salt-okur: açılış + kapanış koşumları .git dışında HİÇBİR dosyayı değiştirmez/eklemez
  A17 SESSION_NOTES son bloğu son commit gününden eski → ⚠
  A18 KAPSAM BEYANI: ÖLÇÜLEMEDİ listesinde hafıza PR satırı + Bakılmayanlar
  K01 --kapanis --tarih D: proje günün commit'i 2 · dokunulan paket SD/ZSD001_CLC
  K02 aday tablo: T-SD001-A "satırı o gün değişti" · T-SD777-MSG "tanımı YOK" (yalnız commit mesajı) ·
      T-SD001-NOT (yalnız o günün SESSION_NOTES bloğu)
  K03 hafıza: seed'siz günün dersi listelenir (feedback_a), seed'li (feedback_b) listelenmez
  K04 alt araçlar: seed sayıları · izin olay=2 · wt-denetim rc=1 → ✗
  K05 PR statusCheckRollup özeti (CI: FAILURE 1 SUCCESS 1)
  K06 geçici temizlik --ozet tek satırı
  K07 K7 drift ✗
  K08 --hizli: üç alt araç ÖLÇÜLEMEDİ "--hizli"
  B01 temiz açılış: ✗ satırı YOK
  B02 temiz kapanış: ✗ satırı YOK · K6 ÖLÇÜLEMEDİ "gecici_temizlik.py yok"
  B03 iş listesi yok → "gerekmedi"
  B04 temiz açılışta (ÖLÇÜLEMEDİ 0) KAPSAM BEYANI + Bakılmayanlar YİNE basılır
  C01 git'siz/çekirdeksiz/hafızasız kök + gh yok: iki kip rc 0, ÖLÇÜLEMEDİ satırları, KAPSAM
  C02 ağ açık: fetch "yapıldı" · ls-remote dal-x'i listeler · bayat yerel ref (eski) listelenmez ·
      origin GitHub değil → PR ÖLÇÜLEMEDİ
  C03 project.yaml: yinelenen anahtarda SON değer · boşluklu değer KESİLMEZ · yorum/tırnak soyulur
      (kahin PyYAML, 14 vaka, fark 0; kesilseydi drift gizlenirdi)
  U01 kip yok → rc 2 · U02 bozuk --tarih → rc 2 · U03 --hizli --acilis → rc 2
  U04 --cikti dosyaya yazar, ekrana tek satır
  U05 `_kos` zaman aşımı → (None, "zaman aşımı …")

KOŞUM:
    python tests/fixtures/oturum_durumu/run.py
    ... --mutasyon-<kip>   (kipler + düşmesi İLAN edilen küme: BEKLENEN_DUSUS)
⛔ Mutasyonda düşen küme BEKLENEN_DUSUS ile EŞİTLİKLE kıyaslanır (eksik de fazla da sapma).
⛔ Mutasyon GERÇEK kaynağa yazılmaz: geçici ağaca kurulur; önce aynı konumdaki MUTASYONSUZ ikiz
   koşulur ve gerçek dosyayla aynı JSON'u (süre hariç) vermezse sonuç KURULAMADI'dır.
⛔ Bütün yazımlar `tempfile.mkdtemp()` altındadır; git kimliği/ayarı geçici gitconfig'den gelir,
   sahte depoların origin'i ağa çıkmaz (ağ yalnız C02'de, yerel çıplak depoya).
Çıkış: 0 taban hepsi PASS · 1 taban FAIL ya da mutasyon kümesi AYNEN düştü · 2 mutasyon SAPMASI ·
       3 çapa bayat / kontrol grubu bozuk (KURULAMADI)
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

for _a in (sys.stdout, sys.stderr):
    try:
        _a.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:
        pass

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "scripts"
ARAC = SCRIPTS / "oturum_durumu.py"
_TMP: list[Path] = []
SONUC: list[tuple[str, bool, str]] = []

BUGUN = _dt.date.today()
D = BUGUN - _dt.timedelta(days=1)          # "meşgul gün" (kapanış --tarih)
ESKI = BUGUN - _dt.timedelta(days=30)      # 7 gün penceresinin dışı

# ── mutasyon çapaları: (eski, yeni) çiftleri — her eski metin kaynakta TAM 1 kez ──
CAPA: dict[str, list[tuple[str, str]]] = {
    "--mutasyon-ucluk": [
        ("            for kod in dict.fromkeys(_T_KOD_RE.findall(s)):\n",
         "            for kod in []:\n"),
        ('            m = re.match(r"^\\s*[-*]\\s+\\*\\*(" + T_KOD + r")\\b", s)\n',
         "            m = None\n"),
    ],
    "--mutasyon-tek-kaynak": [
        ("    degerler = {k: v for k, (v, _) in kaynaklar.items() if v}\n",
         "    degerler = {k: v for k, (v, _) in kaynaklar.items() if v and k == "
         "\"project.yaml:active_package\"}\n"),
    ],
    "--mutasyon-repo-yok": [
        ('    return _gh_json(["pr", "list", "--repo", d.slug, "--state", "open", "--json", alan,\n',
         '    return _gh_json(["pr", "list", "--state", "open", "--json", alan,\n'),
    ],
    "--mutasyon-kapsam-yok": [
        ('    out.append("## KAPSAM BEYANI")\n',
         '    if not k["olculemedi"]:\n        return "\\n".join(out) + "\\n"\n'
         '    out.append("## KAPSAM BEYANI")\n'),
    ],
    "--mutasyon-otonom": [
        ('        elif n in ("ACIK", "BITTI-RAPOR-BEKLIYOR"):\n',
         '        elif n in ("ACIK",):\n'),
    ],
    "--mutasyon-yazar": [
        ("            mod.CORE = core.yol\n",
         "            mod.CORE = core.yol\n            mod.PROJ = proj\n"
         "            mod._origin_kontrol()\n"),
    ],
    "--mutasyon-yedigun": [
        ('            dokunulan = [k for k in ait if any(k["satir"] <= x <= k["son"] for x in degisen)]\n',
         "            dokunulan = list(ait)\n"),
    ],
    "--mutasyon-kova-sira": [
        ("    if ku and (not te or ku.start() < te.start()):\n",
         "    if ku:\n"),
    ],
    "--mutasyon-seed": [
        ('    return bool(m and re.search(r"^\\s+seed\\s*:", m.group(1), re.M))\n',
         "    return True\n"),
    ],
    # eski (kahin öncesi) okuyucu: ilk eşleşme + karakter kümesiyle kesme
    "--mutasyon-yaml-kesik": [
        (r'''    v = re.sub(r"(^|[ \t])#.*$", "", ms[-1]).strip()''' + "\n",
         r'''    m0 = re.match(r"[\"']?([A-Za-z0-9_/.\-]+)", ms[0].strip()); v = m0.group(1) if m0 else ""'''
         + "\n"),
    ],
}
GECERLI_KIP = set(CAPA)
BEKLENEN_DUSUS = {
    # A07: "eski" kalem madde biçimlidir → tanınmayınca "dokunulmamış" listesinden de düşer.
    "--mutasyon-ucluk": {"A03", "A05", "A07", "A08", "K02"},
    # C03 de drift ✗'ine dayanır: tek kaynak okununca kök C'nin drift'i de görünmez.
    "--mutasyon-tek-kaynak": {"A02", "C03", "K07"},
    # B04: temiz kökte PR çağrıları da hata verir → "ÖLÇÜLEMEDİ (0)" satırı artık basılmaz.
    "--mutasyon-repo-yok": {"A12", "A15", "B04", "K05"},
    "--mutasyon-kapsam-yok": {"B04"},
    "--mutasyon-otonom": {"A09"},
    "--mutasyon-yazar": {"A16"},
    "--mutasyon-yedigun": {"A07"},
    "--mutasyon-kova-sira": {"A08"},
    "--mutasyon-seed": {"K03"},
    "--mutasyon-yaml-kesik": {"C03"},
}


def kayit(ad: str, ok: bool, not_: str = "") -> None:
    SONUC.append((ad, bool(ok), not_))


def _tmp() -> Path:
    d = Path(tempfile.mkdtemp(prefix="oturumdurumu_"))
    _TMP.append(d)
    return d


def temizle() -> None:
    for d in _TMP:
        shutil.rmtree(d, ignore_errors=True)


# ───────────────────────── ortam ─────────────────────────
def ortam(kok: Path, proj: Path, gh: Path | str | None) -> dict:
    gc = kok / "gitconfig"
    if not gc.exists():
        gc.write_text("[user]\n\tname = Fixture\n\temail = fixture-yerel\n"
                      "[init]\n\tdefaultBranch = main\n[core]\n\tautocrlf = false\n"
                      "[safe]\n\tdirectory = *\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("GIT_", "CLAUDE_", "OTURUM_DURUMU_"))}
    env.update(GIT_CONFIG_GLOBAL=str(gc), GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0",
               CLAUDE_PROJECT_DIR=str(proj), CLAUDE_CONFIG_DIR=str(kok / "cfg"),
               PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    if gh is not None:
        env["OTURUM_DURUMU_GH"] = str(gh)
    return env


def git(repo: Path, *args: str, env: dict, tarih: _dt.datetime | None = None) -> str:
    e = dict(env)
    if tarih is not None:
        t = tarih.strftime("%Y-%m-%dT%H:%M:%S")
        e.update(GIT_AUTHOR_DATE=t, GIT_COMMITTER_DATE=t)
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=e, timeout=60)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} @ {repo}: {r.stderr.strip()[:300]}")
    return r.stdout


def yaz(p: Path, t: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(t, encoding="utf-8", newline="\n")


def commit(repo: Path, msg: str, env: dict, gun: _dt.date, saat: int = 10) -> None:
    git(repo, "add", "-A", env=env)
    git(repo, "commit", "-q", "-m", msg, env=env,
        tarih=_dt.datetime.combine(gun, _dt.time(saat, 0)))


SAHTE_GH = r'''
import json, os, sys
args = sys.argv[1:]
with open(os.environ["SAHTE_GH_LOG"], "a", encoding="utf-8") as f:
    f.write(json.dumps(args) + "\n")
if "--repo" not in args:
    sys.stderr.write("HATA: --repo yok (cwd'den cikarim yapilmaz)\n"); sys.exit(1)
repo = args[args.index("--repo") + 1].replace("/", "_")
yol = os.path.join(os.environ["SAHTE_GH_DIR"], f"{args[0]}-{repo}.json")
if not os.path.exists(yol):
    sys.stderr.write(f"HTTP 404: {repo}\n"); sys.exit(1)
sys.stdout.write(open(yol, encoding="utf-8").read())
'''

STUB_SEED = '''print("ust bilgi")
print("--- GÜN-SONU KARARI BEKLEYENLER (CLAUDE.core §1.1) ---")
print("  · 'evet' kovası 1 → tohuma TERFİ")
print("  · '<YOK>' kovası 2 → dersi yazan karar verir")
print("  · (a-taze) 0 → GERİ AKIŞ kararı")
'''
STUB_IZIN = '''print("[izin] OZET pencere=x (son 1 gun) · olay=2 · zaman_asimi=1")
print("[izin] KAPSAM kok=x")
'''
STUB_WT = '''import sys
print("[ OK ] proje: kayitli worktree 1")
print("[INFO] 0 HASAT ADAYI")
print("[FAIL] dal ozellik: icerik main'de DEGIL")
print("[FAIL] worktree denetimi: OPERATOR MUDAHALESI gerek")
sys.exit(1)
'''
STUB_GECICI = 'print("GECICI: 3 dosya · 12 KB · en eski 9 gun")\n'


def depo_kur(yol: Path, env: dict, slug: str | None) -> None:
    yol.mkdir(parents=True, exist_ok=True)
    git(yol, "init", "-q", "-b", "main", env=env)
    if slug:
        git(yol, "remote", "add", "origin", f"https://github.com/{slug}.git", env=env)


def origin_ref(yol: Path, env: dict, ref: str = "HEAD") -> None:
    sha = git(yol, "rev-parse", ref, env=env).strip()
    git(yol, "update-ref", "refs/remotes/origin/main", sha, env=env)


def hafiza_yolu(kok: Path, proj: Path) -> Path:
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    from utils.claude_paths import proje_slug  # type: ignore
    return kok / "cfg" / "projects" / proje_slug(proj) / "memory"


DEFERRED_ESKI = """# İş listesi

## ⏳ {eski} — ZSD001 eski kalemler
**DURUM:** AÇIK

- **T-SD001-OLD — eski kalem:** gövde
"""

DEFERRED_YENI = """# İş listesi

## ⏳ {d} — ZSD001 (T-SD001-A) · sınanmayan senaryolar
**DURUM:** AÇIK — *tetik: yeni istek gelmesi · kullanıcıdan şikâyet*

- gövde satırı

## ⏳ {d} — Raporlar kapanışından kalanlar
**DURUM:** AÇIK

### T-SD001-B — ZSD001 ekranında düzeltme
**DURUM:** AÇIK — müşteri cevabı bekleniyor

- gövde

## ⏳ {d} — ZSD001 kapanışından kalanlar
**DURUM:** AÇIK

- **T-SD001-C — kolon sırası:** düzeltilecek (paket adı burada YOK)

## ⏳ {d} — ZSD000 kalanları
**DURUM:** AÇIK

- **T-SD000-X — başka paket kalemi:** gövde

## ⏳ {eski} — ZSD001 eski kalemler
**DURUM:** AÇIK

- **T-SD001-OLD — eski kalem:** gövde
"""


def kok_a() -> tuple[Path, Path, dict, Path]:
    """Bozuk proje. Döner: (kök, proje, env, gh günlüğü)."""
    kok = _tmp()
    proj = kok / "proje"
    ghdir = kok / "gh"
    ghdir.mkdir()
    gh = kok / "sahte_gh.py"
    yaz(gh, SAHTE_GH)
    log = kok / "gh.log"
    env = ortam(kok, proj, gh)
    env.update(SAHTE_GH_DIR=str(ghdir), SAHTE_GH_LOG=str(log))
    depo_kur(proj, env, "ORNEK/PROJE")
    yaz(proj / ".gitignore", "core/\n.tmp/\n")
    yaz(proj / "CLAUDE.md", "# Proje\n\n### Aktif paket\n\n**ZSD001_CLC** — örnek paket\n\n"
        "| Paket | durum |\n|---|---|\n| ZSD001_CLC | aktif |\n")
    yaz(proj / "project.yaml", "source_root: SRC\nactive_package: ZSD001_CLC\n")
    yaz(proj / ".claude" / "active_package", "ZSD001_ESKI\n")
    notlar = proj / "SRC" / "SD" / "ZSD001_CLC" / "SESSION_NOTES.md"
    yaz(notlar, f"# Notlar\n\n## {ESKI.isoformat()} — ilk\n- x\n")
    yaz(proj / "governance" / "deferred-triggers.md", DEFERRED_ESKI.format(eski=ESKI.isoformat()))
    yaz(proj / "governance" / "OTONOM-2026-01-01.md", "durum: KAPANDI\n\n# eski tur\n")
    commit(proj, "ilk", env, ESKI)
    origin_ref(proj, env)
    # meşgul gün D: iki commit
    yaz(proj / "governance" / "deferred-triggers.md",
        DEFERRED_YENI.format(d=D.isoformat(), eski=ESKI.isoformat()))
    commit(proj, "iş listesi güncellendi", env, D, 9)
    yaz(notlar, notlar.read_text(encoding="utf-8")
        + f"\n## {D.isoformat()} (2) — gün\n- T-SD001-NOT not bloğunda geçti\n")
    yaz(proj / "SRC" / "SD" / "ZSD001_CLC" / "kod.abap", "REPORT z.\n")
    yaz(proj / "governance" / "zsd001-RESUME.md", "# RESUME\n\n## Son durum — ZSD001\n")
    yaz(proj / "governance" / f"OTONOM-{D.isoformat()}.md", "durum: BİTTİ-RAPOR-BEKLİYOR\n\n# tur\n")
    commit(proj, "ZSD001 kod + T-SD777-MSG commit mesajında", env, D, 11)
    # bugün: SESSION_NOTES'a dokunmayan commit (A17: not bloğu son commit gününden eski)
    yaz(proj / "README.md", "x\n")
    commit(proj, "bugünkü iş", env, BUGUN, 8)
    git(proj, "branch", "ozellik", env=env)
    # origin/main = D'nin 2. commit'i → main 1 ileri
    origin_ref(proj, env, "HEAD~1")
    yaz(proj / "kirli.txt", "kirli\n")
    yaz(proj / ".tmp" / "recall-index.status", json.dumps(
        {"zaman": f"{BUGUN.isoformat()}T09:00:00", "sonuc": "OK", "yetim": 0, "memory": 2}))
    # çekirdek: düz dizin, kendi deposu; origin/main 2 commit ileride
    core = proj / "core"
    depo_kur(core, env, "ORNEK/CORE")
    yaz(core / "scripts" / "seed_memory.py", STUB_SEED)
    yaz(core / "scripts" / "izin_bekleme_taramasi.py", STUB_IZIN)
    yaz(core / "scripts" / "team_setup.py", STUB_WT)
    yaz(core / "scripts" / "gecici_temizlik.py", STUB_GECICI)
    commit(core, "core ilk", env, ESKI)
    git(core, "checkout", "-q", "-b", "ileri", env=env)
    for i in range(2):
        yaz(core / f"yeni{i}.txt", str(i))
        commit(core, f"upstream {i}", env, D)
    origin_ref(core, env)
    git(core, "checkout", "-q", "main", env=env)
    git(core, "branch", "-q", "-D", "ileri", env=env)
    # hafıza: seed'siz + seed'li ders, push'suz commit + kirli
    haf = hafiza_yolu(kok, proj)
    depo_kur(haf, env, "ORNEK/HAFIZA")
    yaz(haf / "MEMORY.md", "# indeks\n")
    commit(haf, "ilk", env, ESKI)
    origin_ref(haf, env)
    git(haf, "config", "branch.main.remote", "origin", env=env)
    git(haf, "config", "branch.main.merge", "refs/heads/main", env=env)
    yaz(haf / "feedback_a.md", "---\nname: a\nmetadata:\n  type: feedback\n---\nders a\n")
    yaz(haf / "feedback_b.md", "---\nname: b\nmetadata:\n  type: feedback\n  seed: evet\n---\nders b\n")
    commit(haf, "dersler", env, D)
    for p in (haf / "feedback_a.md", haf / "feedback_b.md"):
        t = _dt.datetime.combine(D, _dt.time(12, 0)).timestamp()
        os.utime(p, (t, t))
    yaz(haf / "taslak.md", "kirli\n")
    t = _dt.datetime.combine(ESKI, _dt.time(12, 0)).timestamp()
    os.utime(haf / "taslak.md", (t, t))
    os.utime(haf / "MEMORY.md", (t, t))
    # sahte gh yanıtları (hafıza için dosya YOK → gh hata)
    yaz(ghdir / "pr-ORNEK_PROJE.json", json.dumps([{
        "number": 7, "title": "özellik PR", "headRefName": "ozellik", "isDraft": False,
        "statusCheckRollup": [{"conclusion": "SUCCESS"}, {"conclusion": "FAILURE"}]}]))
    yaz(ghdir / "pr-ORNEK_CORE.json", "[]")
    yaz(ghdir / "issue-ORNEK_CORE.json", json.dumps([
        {"number": 11, "title": "bildirim bir", "labels": [{"name": "durum:onaylandi"}]},
        {"number": 12, "title": "bildirim iki", "labels": []}]))
    return kok, proj, env, log


def kok_b() -> tuple[Path, Path, dict]:
    kok = _tmp()
    proj = kok / "proje"
    ghdir = kok / "gh"
    ghdir.mkdir()
    gh = kok / "sahte_gh.py"
    yaz(gh, SAHTE_GH)
    env = ortam(kok, proj, gh)
    env.update(SAHTE_GH_DIR=str(ghdir), SAHTE_GH_LOG=str(kok / "gh.log"))
    depo_kur(proj, env, "ORNEK/PROJE")
    yaz(proj / ".gitignore", "core/\n.tmp/\n")
    yaz(proj / "CLAUDE.md", "# P\n\n## Aktif paket\n\n**ZSD001_CLC**\n\n| ZSD001_CLC | x |\n")
    yaz(proj / "project.yaml", "source_root: SRC\nactive_package: ZSD001_CLC\n")
    yaz(proj / ".claude" / "active_package", "ZSD001_CLC\n")
    yaz(proj / "SRC" / "SD" / "ZSD001_CLC" / "SESSION_NOTES.md",
        f"# N\n\n## {BUGUN.isoformat()} — bugün\n- x\n")
    commit(proj, "ilk", env, BUGUN, 8)
    origin_ref(proj, env)
    yaz(proj / ".tmp" / "recall-index.status", json.dumps(
        {"zaman": f"{BUGUN.isoformat()}T09:00:00", "sonuc": "OK", "yetim": 0, "memory": 1}))
    core = proj / "core"
    depo_kur(core, env, "ORNEK/CORE")
    yaz(core / "scripts" / "seed_memory.py",
        STUB_SEED.replace("kovası 1", "kovası 0").replace("kovası 2", "kovası 0"))
    yaz(core / "scripts" / "izin_bekleme_taramasi.py", STUB_IZIN.replace("olay=2", "olay=0"))
    yaz(core / "scripts" / "team_setup.py", 'print("[ OK ] worktree denetimi TEMIZ")\n')
    commit(core, "core", env, BUGUN, 8)
    origin_ref(core, env)
    haf = hafiza_yolu(kok, proj)
    depo_kur(haf, env, "ORNEK/HAFIZA")
    yaz(haf / "MEMORY.md", "# i\n")
    yaz(haf / "feedback_x.md", "---\nname: x\nmetadata:\n  type: feedback\n  seed: hayir\n---\nx\n")
    commit(haf, "ilk", env, BUGUN, 8)
    origin_ref(haf, env)
    git(haf, "config", "branch.main.remote", "origin", env=env)
    git(haf, "config", "branch.main.merge", "refs/heads/main", env=env)
    for ad in ("pr-ORNEK_PROJE", "pr-ORNEK_CORE", "pr-ORNEK_HAFIZA", "issue-ORNEK_CORE"):
        yaz(ghdir / f"{ad}.json", "[]")
    return kok, proj, env


# ───────────────────────── koşum ─────────────────────────
def kos(arac: Path, args: list[str], env: dict, cwd: Path) -> tuple[int, str]:
    r = subprocess.run([sys.executable, str(arac), *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env, cwd=str(cwd), timeout=240)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def jkos(arac: Path, args: list[str], env: dict, cwd: Path) -> tuple[int, dict | None, str]:
    rc, out = kos(arac, args + ["--json"], env, cwd)
    try:
        return rc, json.loads(out), out
    except ValueError:
        return rc, None, out


def satirlar(j: dict | None, kod: str) -> list[dict]:
    if not j:
        return []
    for b in j.get("bolumler", []):
        if b["kod"] == kod:
            return b["satirlar"]
    return []


def var(j, kod: str, isaret: str | None, *parca: str) -> bool:
    return any((isaret is None or s["isaret"] == isaret)
               and all(p in s["metin"] or p in s["sebep"] for p in parca)
               for s in satirlar(j, kod))


def goruntu(kok: Path) -> dict[str, str]:
    """`.git` dizinleri HARİÇ tüm dosyaların md5'i (git status index'i tazeleyebilir — o meşru)."""
    out = {}
    for p in sorted(kok.rglob("*")):
        if ".git" in p.parts or not p.is_file():
            continue
        out[p.relative_to(kok).as_posix()] = hashlib.md5(p.read_bytes()).hexdigest()
    return out


def senaryolar(arac: Path) -> None:
    # ── kök A ──
    kok, proj, env, log = kok_a()
    once = goruntu(kok)
    rc, j, ham = jkos(arac, ["--acilis", "--no-fetch"], env, proj)
    kodlar = [b["kod"] for b in (j or {}).get("bolumler", [])]
    kayit("A01 --acilis --json bölümler A1..A5, rc 0",
          rc == 0 and kodlar == ["A1", "A2", "A3", "A4", "A5"],
          f"rc={rc} kodlar={kodlar} {ham[-300:] if j is None else ''}")
    kayit("A02 aktif paket drift → ✗ TUTARSIZ", var(j, "A3", "✗", "TUTARSIZ", "ZSD001_ESKI"), "")
    a4 = [s["metin"] for s in satirlar(j, "A4") if s["yuzey"] == "iş listesi: aday tablo"]

    def aday(kod: str) -> str | None:
        return next((m for m in a4 if m.startswith(kod + " ")), None)

    kayit("A03 `## … (T-X)` biçimli kalem adayda", aday("T-SD001-A") is not None, str(a4)[:300])
    kayit("A04 `### T-X` biçimli kalem adayda", aday("T-SD001-B") is not None, str(a4)[:300])
    kayit("A05 madde biçimli kalem (paket adı üst ##'de) adayda", aday("T-SD001-C") is not None,
          str(a4)[:300])
    kayit("A06 başka paketin kalemi adayda YOK", aday("T-SD000-X") is None, str(a4)[:300])
    kayit("A07 7 günden eski kalem adayda YOK, dokunulmamış listesinde VAR",
          aday("T-SD001-OLD") is None and var(j, "A4", None, "dokunulmamış", "T-SD001-OLD"),
          str(a4)[:300])
    ka, kb, kc = aday("T-SD001-A") or "", aday("T-SD001-B") or "", aday("T-SD001-C") or ""
    kayit("A08 kova: A tetik · B kullanıcı · C bizde",
          "kova: tetik" in ka and "kova: kullanıcı" in kb and "kova: bizde" in kc,
          f"{ka[:80]} | {kb[:80]} | {kc[:80]}")
    kayit("A09 otonom: BİTTİ-RAPOR-BEKLİYOR ✗ · KAPANDI ✓",
          var(j, "A2", "✗", f"OTONOM-{D.isoformat()}.md", "KAPANMAMIŞ")
          and var(j, "A2", "✓", "OTONOM-2026-01-01.md", "KAPANDI"), "")
    kayit("A10 proje origin/main..main = 1 → ✗", var(j, "A2", "✗", "proje: origin/main..main = 1"), "")
    kayit("A11 hafıza commit'siz + push'suz → ✗",
          var(j, "A2", "✗", "hafıza deposu: commit'siz 1", "push'suz commit 1"), "")
    kayit("A12 açık PR listelenir; hafıza gh hatası ÖLÇÜLEMEDİ",
          var(j, "A1", "⚠", "proje: açık PR 1") and var(j, "A1", "⚠", "#7", "özellik PR")
          and var(j, "A1", "ÖLÇÜLEMEDİ", "hafıza: açık PR", "HTTP 404"), "")
    kayit("A13 çekirdek origin/main'in 2 gerisinde", var(j, "A5", "⚠", "2 commit gerisinde"), "")
    kayit("A14 çekirdek Issue 2, etiketsiz olan yeni bildirim",
          var(j, "A5", "⚠", "çekirdek açık Issue 2") and var(j, "A5", None, "#12", "durum etiketi YOK")
          and not var(j, "A5", None, "#11", "durum etiketi YOK"), "")
    kayit("A17 SESSION_NOTES son bloğu son commit gününden eski → ⚠",
          var(j, "A2", "⚠", f"SESSION_NOTES son blok {D.isoformat()}",
              f"son commit'i {BUGUN.isoformat()}"), "")
    rc_m, md = kos(arac, ["--acilis", "--no-fetch"], env, proj)
    kayit("A18 KAPSAM BEYANI: ÖLÇÜLEMEDİ listesinde hafıza PR + Bakılmayanlar",
          "## KAPSAM BEYANI" in md and "A1 hafıza: açık PR" in md and "Bakılmayanlar" in md, md[-400:])

    rc, k, ham = jkos(arac, ["--kapanis", "--tarih", D.isoformat(), "--no-fetch"], env, proj)
    kayit("K01 kapanış: günün commit'i 2 · dokunulan paket SD/ZSD001_CLC",
          rc == 0 and var(k, "K1", "✓", "proje: günün commit'i 2") and var(k, "K1", None, "SD/ZSD001_CLC"),
          ham[-300:] if k is None else str(satirlar(k, "K1"))[:300])
    k2 = [s["metin"] for s in satirlar(k, "K2")]

    def k2s(kod: str) -> str:
        return next((m for m in k2 if m.startswith(f"| {kod} |")), "")

    kayit("K02 aday: A satırı o gün değişti · T-SD777-MSG tanımı yok · T-SD001-NOT not bloğundan",
          "satırı o gün değişti" in k2s("T-SD001-A") and "tanımı YOK" in k2s("T-SD777-MSG")
          and "günün commit/diff/notunda" in k2s("T-SD001-NOT"), str(k2)[:400])
    kayit("K03 seed'siz günün dersi feedback_a listelenir, feedback_b listelenmez",
          var(k, "K3", "⚠", "metadata.seed alanı OLMAYAN günün dersi 1", "feedback_a.md")
          and not var(k, "K3", None, "OLMAYAN", "feedback_b.md"), str(satirlar(k, "K3"))[:300])
    kayit("K04 alt araçlar: seed sayıları · izin olay=2 · wt-denetim rc=1 ✗",
          var(k, "K4", "⚠", "evet 1", "<YOK> 2", "(a-taze) 0") and var(k, "K4", "⚠", "olay=2")
          and var(k, "K4", "✗", "wt-denetim rc=1", "[FAIL] satırı 2"), str(satirlar(k, "K4"))[:400])
    kayit("K05 PR statusCheckRollup özeti", var(k, "K5", None, "#7", "CI: FAILURE 1 SUCCESS 1"), "")
    kayit("K06 geçici temizlik --ozet satırı", var(k, "K6", "✓", "GECICI: 3 dosya"), "")
    kayit("K07 K7 drift ✗", var(k, "K7", "✗", "TUTARSIZ"), "")
    rc, kh, _ = jkos(arac, ["--kapanis", "--tarih", D.isoformat(), "--no-fetch", "--hizli"], env, proj)
    kayit("K08 --hizli: üç alt araç ÖLÇÜLEMEDİ",
          sum(1 for s in satirlar(kh, "K4") if s["isaret"] == "ÖLÇÜLEMEDİ" and "--hizli" in s["sebep"]) == 3,
          "")
    sonra = goruntu(kok)
    fark = sorted(set(once.items()) ^ set(sonra.items()))
    kayit("A16 salt-okur: .git dışında hiçbir dosya değişmedi/eklenmedi",
          not [f for f in fark if f[0] != "gh.log"], str(fark)[:300])
    cagri = [json.loads(s) for s in log.read_text(encoding="utf-8").splitlines() if s.strip()]
    repolu = [c for c in cagri if "--repo" in c and "/" in c[c.index("--repo") + 1]]
    kayit("A15 her gh çağrısı --repo <ORG>/<REPO> taşır",
          bool(cagri) and len(repolu) == len(cagri), f"{len(repolu)}/{len(cagri)}")

    # ── kök B ──
    kok, proj, env = kok_b()
    rc, j, _ = jkos(arac, ["--acilis", "--no-fetch"], env, proj)
    capraz = [s["metin"] for b in (j or {}).get("bolumler", []) for s in b["satirlar"] if s["isaret"] == "✗"]
    kayit("B01 temiz açılış: ✗ satırı YOK", rc == 0 and j is not None and not capraz, str(capraz)[:300])
    kayit("B03 iş listesi yok → gerekmedi", var(j, "A4", "✓", "deferred-triggers.md yok", "gerekmedi"), "")
    rc, md = kos(arac, ["--acilis", "--no-fetch"], env, proj)
    kayit("B04 ÖLÇÜLEMEDİ 0 iken KAPSAM BEYANI + Bakılmayanlar basılır",
          "ÖLÇÜLEMEDİ (0): yok" in md and "## KAPSAM BEYANI" in md and "Bakılmayanlar" in md, md[-300:])
    rc, k, _ = jkos(arac, ["--kapanis", "--no-fetch"], env, proj)
    capraz = [s["metin"] for b in (k or {}).get("bolumler", []) for s in b["satirlar"] if s["isaret"] == "✗"]
    kayit("B02 temiz kapanış: ✗ YOK · K6 ÖLÇÜLEMEDİ gecici_temizlik.py yok",
          rc == 0 and k is not None and not capraz and var(k, "K6", "ÖLÇÜLEMEDİ", "gecici_temizlik.py yok"),
          str(capraz)[:300])

    # ── kök C ──
    kok = _tmp()
    proj = kok / "bos"
    proj.mkdir()
    env = ortam(kok, proj, kok / "gh-yok.exe")
    r1, j1, h1 = jkos(arac, ["--acilis", "--no-fetch"], env, proj)
    r2, j2, h2 = jkos(arac, ["--kapanis", "--no-fetch"], env, proj)
    kayit("C01 git'siz/çekirdeksiz/hafızasız kök + gh yok: rc 0, ÖLÇÜLEMEDİ, KAPSAM",
          r1 == 0 and r2 == 0 and var(j1, "A1", "ÖLÇÜLEMEDİ", "git deposu değil")
          and var(j1, "A1", "ÖLÇÜLEMEDİ", "çekirdek") and var(j1, "A3", "✓", "tanımlı değil")
          and bool((j2 or {}).get("kapsam", {}).get("olculemedi")) and "Traceback" not in h1 + h2,
          (h1 + h2)[-400:])
    # ağ açık: origin yerel çıplak depo
    uzak = kok / "uzak.git"
    git(kok, "init", "-q", "--bare", "-b", "main", str(uzak), env=env)
    p2 = kok / "agli"
    depo_kur(p2, env, None)
    git(p2, "remote", "add", "origin", str(uzak), env=env)
    yaz(p2 / "a.txt", "a")
    commit(p2, "ilk", env, BUGUN, 8)
    git(p2, "push", "-q", "origin", "main", env=env)
    git(p2, "push", "-q", "origin", "main:dal-x", env=env)
    git(p2, "update-ref", "refs/remotes/origin/eski", "HEAD", env=env)
    env2 = ortam(kok, p2, kok / "gh-yok.exe")
    r3, j3, h3 = jkos(arac, ["--acilis"], env2, p2)
    kayit("C02 ağ açık: fetch yapıldı · ls-remote dal-x · bayat ref listelenmez · PR ÖLÇÜLEMEDİ",
          r3 == 0 and var(j3, "A1", None, "proje", "fetch yapıldı")
          and var(j3, "A1", "⚠", "uzakta main dışı dal 1", "dal-x", "ls-remote")
          and not var(j3, "A1", None, "uzakta main dışı", "eski")
          and var(j3, "A1", "ÖLÇÜLEMEDİ", "GitHub deposu değil"),
          (h3 if j3 is None else str(satirlar(j3, "A1")))[:400])

    # project.yaml değeri karakter kümesiyle KESİLMEZ (kahin PyYAML ile eşlendi): kesilseydi
    # "ZSD001 X" → "ZSD001" okunur, state "ZSD001" ile tutarlı görünür ve drift GİZLENİRDİ.
    p3 = kok / "yamlli"
    yaz(p3 / "project.yaml", 'active_package: "ZSD001_ESKI"\nactive_package: "ZSD001 X"   # yorum\n')
    yaz(p3 / ".claude" / "active_package", "ZSD001\n")
    _, j4, h4 = jkos(arac, ["--acilis", "--no-fetch"], ortam(kok, p3, kok / "gh-yok.exe"), p3)
    kayit("C03 project.yaml: yinelenen anahtarda SON değer, boşluklu değer kesilmez, yorum/tırnak soyulur",
          var(j4, "A3", "✓", "project.yaml:active_package = ZSD001 X")
          and var(j4, "A3", "✗", "TUTARSIZ"), (h4 if j4 is None else str(satirlar(j4, "A3")))[:300])

    # ── kullanım ──
    rc, _ = kos(arac, [], env, proj)
    kayit("U01 kip yok → rc 2", rc == 2, f"rc={rc}")
    rc, _ = kos(arac, ["--kapanis", "--tarih", "13.12.2026"], env, proj)
    kayit("U02 bozuk --tarih → rc 2", rc == 2, f"rc={rc}")
    rc, _ = kos(arac, ["--acilis", "--hizli"], env, proj)
    kayit("U03 --hizli --acilis → rc 2", rc == 2, f"rc={rc}")
    cikti = kok / "rapor.md"
    rc, out = kos(arac, ["--acilis", "--no-fetch", "--cikti", str(cikti)], env, proj)
    kayit("U04 --cikti dosyaya yazar, ekrana tek satır",
          rc == 0 and cikti.is_file() and "## KAPSAM BEYANI" in cikti.read_text(encoding="utf-8")
          and len(out.strip().splitlines()) == 1, out[:200])
    spec = importlib.util.spec_from_file_location("_od_birim", arac)
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    t0 = _dt.datetime.now()
    r = mod._kos([sys.executable, "-c", "import time; time.sleep(5)"], timeout=1)
    kayit("U05 _kos zaman aşımı → (None, 'zaman aşımı')",
          r[0] is None and "zaman aşımı" in r[2] and (_dt.datetime.now() - t0).total_seconds() < 4, str(r))


def mutant_kur(kip: str) -> Path:
    src = ARAC.read_text(encoding="utf-8")
    yeni = src
    for eski, ye in CAPA[kip]:
        if yeni.count(eski) != 1:
            print(f"[DOGRULANAMADI] mutasyon çapası bayat ({kip}): {yeni.count(eski)} eşleşme "
                  f"(1 bekleniyordu): {eski[:70]!r}", flush=True)
            temizle()
            sys.exit(3)
        yeni = yeni.replace(eski, ye)
    burasi = "_BURASI = Path(__file__).resolve().parent\n"
    if src.count(burasi) != 1:
        print("[DOGRULANAMADI] _BURASI çapası bayat", flush=True)
        temizle()
        sys.exit(3)
    sabit = f"_BURASI = Path({str(SCRIPTS)!r})\n"
    kok = _tmp()
    hedef = kok / "oturum_durumu.py"
    hedef.write_text(yeni.replace(burasi, sabit), encoding="utf-8", newline="\n")
    ikiz = kok / "oturum_durumu__taban.py"
    ikiz.write_text(src.replace(burasi, sabit), encoding="utf-8", newline="\n")
    try:
        compile(hedef.read_text(encoding="utf-8"), str(hedef), "exec")
    except SyntaxError as e:
        print(f"[DOGRULANAMADI] mutant derlenmiyor ({kip}): {e}", flush=True)
        temizle()
        sys.exit(3)
    # KONTROL GRUBU: geçici konumdaki MUTASYONSUZ ikiz, gerçek dosyayla aynı JSON'u vermeli.
    _, proj, env, _ = kok_a()
    _, a, _ = jkos(ARAC, ["--acilis", "--no-fetch"], env, proj)
    _, b, _ = jkos(ikiz, ["--acilis", "--no-fetch"], env, proj)
    for x in (a, b):
        if x:
            x.pop("sure_sn", None)
    if a is None or a != b:
        print("[DOGRULANAMADI] kontrol grubu bozuk: geçici ağaçtaki MUTASYONSUZ kopya gerçek "
              "dosyadan FARKLI davranıyor -> ölçülen şey ORTAM olurdu", flush=True)
        temizle()
        sys.exit(3)
    return hedef


def main() -> int:
    if any(x in ("-h", "--help") for x in sys.argv[1:]):
        print(__doc__)
        return 0
    arg = sys.argv[1:]
    kip = ""
    if arg:
        if arg[0] not in GECERLI_KIP:
            print(f"[KULLANIM] bilinmeyen kip: {arg[0]} (geçerli: {sorted(GECERLI_KIP)})", flush=True)
            return 3
        kip = arg[0]
    arac = mutant_kur(kip) if kip else ARAC
    try:
        senaryolar(arac)
    finally:
        temizle()
    print("=" * 78)
    print(f"OTURUM DURUMU — kip: {kip or 'taban'}")
    print("=" * 78)
    dusen = 0
    for ad, ok, not_ in SONUC:
        print(f"  [{'PASS' if ok else 'FAIL'}] {ad}" + (f"   -> {not_}" if not_ and not ok else ""))
        dusen += 0 if ok else 1
    print(f"{len(SONUC) - dusen}/{len(SONUC)} OK")
    print(f"TOPLAM: {len(SONUC) - dusen} PASS / {dusen} FAIL")
    if not kip:
        return 1 if dusen else 0
    dusen_kume = {ad.split(" ", 1)[0] for ad, ok, _ in SONUC if not ok}
    beklenen = set(BEKLENEN_DUSUS[kip])
    if dusen_kume != beklenen:
        print(f"[DOGRULANAMADI] MUTASYON {kip}: düşen küme BEKLENENDEN FARKLI -> "
              f"eksik={sorted(beklenen - dusen_kume)} fazla={sorted(dusen_kume - beklenen)}")
        return 2
    print(f"  (MUTASYON {kip}: ilan edilen küme {sorted(beklenen)} AYNEN düştü)")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
