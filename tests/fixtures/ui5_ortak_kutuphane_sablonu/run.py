#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""UI5 ORTAK KÜTÜPHANE ŞABLONU (B120, 2026-11-30) — kütüphane şablonu tutarlı + tüketici app onu BAĞLAR (kopyalamaz).

=== NEYI OLCER ===
`playbook/templates/ui5-freestyle/library/` projenin ortak ekran kütüphanesinin (UI5 reuse library) arındırılmış tam
şablonudur; `app/` onu tüketen rapor uygulamasıdır. Bu koşucu ikisini SENTETİK bir projeye kopyalar
(`<kum>/SOURCE_CODES/SD/ZSD001_CLC/ui/{ui_lib,rapor}/`) ve:

  K1  KİMLİK      kütüphane kimliği altı yerde AYNI: `.library` <name> · library.js `name:` · src ns yolu ·
                  ui5.yaml / ui5-deploy.yaml metadata.name · package.json name
  K2  SÜRÜM       `.library` <version> == library.js `version:` == util/Surum `SURUM` == package.json version
  K3  METİN       messagebundle.properties ↔ _tr aynı anahtar kümesi; kütüphane kodunun/fragment'ının andığı her
                  anahtar (`"tot.x"` dizgisi · `{ortak>x}` · dinamik önek `"kfp.op." +`) iki dilde VAR. Önek kümesi
                  flt · kfp · tot · var · exp · cols · sv (seçim varyantı; 2026-12-10'a kadar `sv` önek kümesinde YOKTU ⇒
                  23 sv.* anahtarı ölçülmüyordu)
  K4  MODÜL       kütüphane içi her define bağımlılığı (`./X`, `<ns-yolu>/…`) ve fragment adı dosyaya çözülür
  K5  BAĞIMLILIK  `.library` <dependencies> == library.js `dependencies` ve kodun kullandığı her `sap/<lib>/…`
                  modülünün kütüphanesi bildirilmiş
  A1  MANIFEST    app manifest `sap.ui5.dependencies.libs` kütüphane kimliğini `minVersion` ile içerir (minVersion ≤
                  kütüphane sürümü — bağımlılığın belgesi; eski kütüphanede UI5'in minVersion davranışı ÖLÇÜLMEDİ, asıl
                  önlem reçete §1 modül kontrolü; SINIR: minVersion'ın app'in kullandığı modülleri getiren sürüme EŞİT
                  olduğu ölçülmez) · `ortak` ResourceModel
                  bundleName = `<kimlik>.messagebundle`
  A2  BOOTSTRAP   app index.html resource-roots kütüphane kimliğini içerir (yoksa kütüphane CDN'de aranır) · kebab
  A3  YEREL       app ui5.yaml servestatic yolu == index.html kütüphane kökü; proxy bloğundan SONRA + beforeMiddleware
                  proxy · package.json `build-lib` betiği var
  A4  ⭐ KOPYA YOK app webapp'ta kütüphane util/fragment modülüyle AYNI ADLI dosya YOK (kopya util = kütüphane atlanmış;
                  Config.js hariç — app'in kendi ayar noktası)
  A5  ÇÖZÜM       app'in her `<kütüphane-ns-yolu>/…` bağımlılığı kütüphane src'de dosya · her `<app-ns-yolu>/…`
                  bağımlılığı app'te dosya · view controllerName → dosya · view ".onX" → controller/BaseController
  A6  PARÇA       app util/SurumParca.js == surum/1.120/webapp/util/SurumParca.js (satır sonu normalize) — tek tanım
  A7  ⭐ TOPLAM    List.view grid'i `visibleRowCountMode="Auto"` taşır, `rowMode`/`rowmodes` YOK, `rowsUpdated` bağlı;
                  List.controller `SurumParca.satirModu` ÇAĞIRMAZ ve `rowsGuncellendi()` çağırır (rowMode Genel Toplam
                  satırının sabitlenmesini bozar — std/03 §10.0.2)
  A8  METİN       app'in kullandığı i18n anahtarları iki dilde var; iki dosya aynı küme; `{ortak>x}` kütüphanede var
  A9  ⭐ EXCEL     List.controller `_secimFiltreleri` ("Uygulanan Filtre" sayfası) tarih aralığını da yazar: gövdede
                  `dateFrom` + `dateTo` + seçim ekranındaki tarih alanının etiket anahtarı (Filter.view'da
                  DateRangeSelection'ı taşıyan FormElement'in `{i18n>x}`'i — koddan türetilir). Vaka K7 (2026-12-05):
                  şablonu kopyalayan iki rapor sayfaya tarihi elle ekledi. SINIR: sözdizimsel; biçim/gün doğruluğu
                  tarayıcıda ölçüldü (changelog), burada değil
  A10 ⭐ TUTAR     para birimine bağlı toplanan kolon (TOPLANAN'da birim kolonu `Currency`) hücresi `parts` [tutar, para
                  birimi] + `type: 'Currency'` + `showMeasure: false` taşır ve view core:require `Currency` →
                  `sap/ui/model/type/Currency`; MİKTAR hücresi (birim kolonu para birimi DEĞİL) kısıtsız `type: 'Decimal'`
                  kalır (FE-35: "14.000" → "14"). Kısıtsız Decimal tutarda sondaki sıfırı düşürür ("12.50" → "12,5",
                  1.120.50 tarayıcı ölçümü 2026-12-05)
  A11 ⭐ SEÇİM VARYANTI (std/03 §10.0.2 madde 6) app Config `SECIM_KIMLIGI` BÜYÜK harf (≤ 40) ve `PERSO_KEY`'den harf duyarsız karşılaştırmada farklı ·
                  Filter.controller `new SecimVaryanti(` + `raporKimligi: Config.SECIM_KIMLIGI` + `kirliMi:` + `.baslat()` ·
                  `_secimUygula`
                  gövdesinde liste isteği / navTo YOK (★ yalnız doldurur) · `onClear` → `.standart()` · Filter.view düğmesi
                  `.onSecimVaryanti` + `{ortak>sv.btn}` + etiket `{sv>/etiket}`. SINIR: sözdizimsel; tarayıcı davranışı ilk
                  tüketicide kullanıcı testiyle ölçüldü, burada değil
  T1  ⭐ TARİH     kütüphane `util/TarihKurali.js` + `util/Config.js` node'da (sap.ui.define saplaması) GERÇEK kodla koşulur:
                  7 kural (T = 10.12.2026) + sınırlar (Pazar/Pazartesi haftası · Ocak→geçen yıl Aralık · N=1/366 · N 0/367
                  ve bilinmeyen tip istisna · taşan gün null) + `?ortak-bugun=` test anahtarı (geçerli / taşan) + YAZ SAATİ:
                  saat dilimi süreç içinde America/Los_Angeles yapılır, 08.03.2026 geçişinde "son 7 gün" 04.03'ten başlar
                  (milisaniye aritmetiği 03.03 verir). Dilimin gerçekten değiştiği ayrıca ölçülür (değişmezse FAIL — kör
                  koşu yeşil sayılmaz). node yoksa [ATLA] (ÖLÇÜLMEDİ)
  I1  ⭐ KİMLİK İZİ şablon dosyalarında (library · app · backend-referans) örnek dışı ad alanı (`com.<x>.` x≠example),
                  demo dışı ZSD0NN adı (NN 02–99), transport no deseni, örnek dışı https host YOK (desenler jeneriktir —
                  gerçek ad listesi PUBLIC çekirdeğe yazılmaz; ad taraması lider/precommit işidir)
  V1  GATE        üç UI validator'ı GERÇEK giriş noktasından (alt süreç, CLAUDE_PROJECT_DIR=kum) exit 0 + kapsam N > 0
  E1  BUILD       ui5 CLI varsa: kütüphane şablonunun KENDİ build komutu (package.json) exit 0 + Flat dist
                  (`library-preload.js` · `resources.json` · `messagebundle_tr.properties` kökte) · E2 app `ui5 build` exit 0.
                  CLI yoksa [ATLA] (ÖLÇÜLMEDİ) — ortam: `UI5_CLI=<…>/node_modules/@ui5/cli/bin/ui5.cjs` ya da PATH'te `ui5`

=== MUTASYON KIPLERI (kum kopyasını bozar; İLAN edilen kontrol(ler) düşmeli, başkası DÜŞMEMELİ) ===
  --mutasyon-kopya-util      app webapp/util'e kütüphanenin TablePersonalizer.js'i kopyalanır → A4
  --mutasyon-libs-yok        app manifest libs'ten kütüphane çıkarılır → A1
  --mutasyon-minversion-yok  app manifest kütüphane bağımlılığından YALNIZ `minVersion` çıkarılır → A1
  --mutasyon-resource-root   app index.html resource-roots'tan kütüphane kökü çıkarılır → A2 + A3
  --mutasyon-vrcm-yok        YALNIZ view'dan visibleRowCountMode="Auto" silinir → A7 (tek değişken)
  --mutasyon-satirmodu-cagri YALNIZ List.controller SurumParca.satirModu çağırır (view aynen) → A7 (tek değişken)
  --mutasyon-rowmode-ekle    YALNIZ view grid'ine <table:rowMode> aggregation eklenir (vrcm duruyor) → A7 (tek değişken)
  --mutasyon-ns-ayrisik      kütüphane ui5.yaml metadata.name başka ad → K1
  --mutasyon-bundle-anahtar  kütüphane messagebundle_tr'den kullanılan bir anahtar silinir → K3
  --mutasyon-kimlik-izi      app manifest'e örnek dışı ad alanı (`com.acme.sd.reuse`) yazılır → I1 + A1
  --mutasyon-parca-ayrisik   app util/SurumParca.js'e satır eklenir → A6
  --mutasyon-secim-tarihsiz  `_secimFiltreleri`'nden tarih bloğu silinir (K7 öncesi hâl) → A9
  --mutasyon-tutar-decimal   tutar hücresi kısıtsız Decimal'e döner (K7 öncesi hâl; core:require aynen) → A10
  --mutasyon-secim-kimlik-ayni app Config SECIM_KIMLIGI = PERSO_KEY değeri (iki varyant türü karışır) → A11
  --mutasyon-secim-navto     YALNIZ `_secimUygula` sonuna `this.navTo("list")` eklenir (★ listeyi getirir) → A11
  --mutasyon-secim-kirlimi-yok YALNIZ SecimVaryanti kurucusundan `kirliMi:` satırı silinir (★ Enter'lanmamış metni
                             sessizce ezer) → A11
  --mutasyon-sv-anahtar      kütüphane messagebundle_tr'den YALNIZ kütüphane kodunun andığı `sv.err.dateN` silinir → K3
  --mutasyon-tarih-ms        TarihKurali "son N gün" milisaniye aritmetiğine döner (yaz saati kayması) → T1
Çıkış: 0 taban yeşil · 1 mutasyon İLAN edilen kümeyle düştü · 2 SAPMA (fazla/eksik düşen) · 3 KURULAMADI.
TAMAMEN ÇEVRİMDIŞI (SAP / CDN isteği YOK). Yazma yalnız tempfile.mkdtemp altına.
Koşum: python tests/fixtures/ui5_ortak_kutuphane_sablonu/run.py [--mutasyon-...]
"""
from __future__ import annotations

import atexit
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:
        pass

ILAN = {
    "--mutasyon-kopya-util": {"A4"},
    "--mutasyon-libs-yok": {"A1"},
    "--mutasyon-minversion-yok": {"A1"},
    "--mutasyon-resource-root": {"A2", "A3"},
    "--mutasyon-vrcm-yok": {"A7"},
    "--mutasyon-satirmodu-cagri": {"A7"},
    "--mutasyon-rowmode-ekle": {"A7"},
    "--mutasyon-ns-ayrisik": {"K1"},
    "--mutasyon-bundle-anahtar": {"K3"},
    "--mutasyon-kimlik-izi": {"I1", "A1"},
    "--mutasyon-parca-ayrisik": {"A6"},
    "--mutasyon-secim-tarihsiz": {"A9"},
    "--mutasyon-tutar-decimal": {"A10"},
    "--mutasyon-secim-kimlik-ayni": {"A11"},
    "--mutasyon-secim-navto": {"A11"},
    "--mutasyon-secim-kirlimi-yok": {"A11"},
    "--mutasyon-sv-anahtar": {"K3"},
    "--mutasyon-tarih-ms": {"T1"},
}
for _a in sys.argv[1:]:
    if _a not in ILAN:
        print(f"[DURDU] bilinmeyen kip: {_a!r} — gecerli: {sorted(ILAN)}")
        sys.exit(3)
KIP = set(sys.argv[1:])

CORE = Path(__file__).resolve().parents[3]
SABLON = CORE / "playbook" / "templates" / "ui5-freestyle"
VALIDATORS = CORE / "scripts" / "validators"
LIB_ID = "com.example.sd.reuse"
LIB_YOL = LIB_ID.replace(".", "/")
APP_ID = "com.example.alan.uygulama"
APP_YOL = APP_ID.replace(".", "/")

SONUC: list[tuple[str, bool, str]] = []
ATLANAN: list[tuple[str, str]] = []


def kontrol(ad: str, kosul: bool, detay: str = "") -> None:
    SONUC.append((ad, bool(kosul), detay))


def dur(neden: str) -> None:
    print(f"[DURDU] KURULAMADI: {neden}")
    sys.exit(3)


def oku(p: Path) -> str:
    return p.read_bytes().decode("utf-8")


def yaz(p: Path, s: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(s.encode("utf-8"))


def degistir(p: Path, eski: str, yeni: str) -> None:
    # Çapa ve yeni metin `\n` ile yazılır; dosya CRLF ise (`.gitattributes` `text=auto` → Windows çalışma ağacı CRLF,
    # Linux CI LF) ikisi de dosyanın satır sonuna çevrilir. Dosyanın geri kalanı DEĞİŞMEZ (tek değişken: yalnız çapa).
    # Vaka (K7, 2026-12-05): `--mutasyon-vrcm-yok` çapası Windows'ta 0 kez bulundu → KURULAMADI (rc 3); CI'da LF olduğu
    # için aynı kip yeşildi.
    s = oku(p)
    if "\r\n" in s:
        eski, yeni = eski.replace("\n", "\r\n"), yeni.replace("\n", "\r\n")
    if s.count(eski) != 1:
        dur(f"mutasyon çapası {p.name} içinde {s.count(eski)} kez: {eski[:70]!r}")
    yaz(p, s.replace(eski, yeni))


def yorumsuz_js(s: str) -> str:
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    return re.sub(r"(^|\s)//[^\n]*", r"\1", s)


def define_bagimliliklari(js: str) -> list[str]:
    m = re.search(r"sap\.ui\.define\(\s*\[(.*?)\]", js, flags=re.S)
    return re.findall(r"""["']([^"']+)["']""", yorumsuz_js(m.group(1))) if m else []


def anahtarlar(p: Path) -> set[str]:
    out = set()
    for ln in oku(p).splitlines():
        t = ln.strip()
        if t and not t.startswith("#") and "=" in t:
            out.add(t.split("=", 1)[0].strip())
    return out


for _gerekli in (SABLON / "library" / "src" / LIB_YOL / ".library", SABLON / "app" / "webapp" / "manifest.json",
                 SABLON / "surum" / "1.120" / "webapp" / "util" / "SurumParca.js"):
    if not _gerekli.is_file():
        dur(f"şablon dosyası yok: {_gerekli}")

KOK = Path(tempfile.mkdtemp(prefix="ui5ortak_"))
atexit.register(shutil.rmtree, KOK, True)
KUM = KOK / "proje"
UI = KUM / "SOURCE_CODES" / "SD" / "ZSD001_CLC" / "ui"
LIB = UI / "ui_lib"
APP = UI / "rapor"
_HARIC = shutil.ignore_patterns("node_modules", "dist")
shutil.copytree(SABLON / "library", LIB, ignore=_HARIC)
shutil.copytree(SABLON / "app", APP, ignore=_HARIC)
LS = LIB / "src" / LIB_YOL
W = APP / "webapp"

# ── mutasyonlar (yalnız kum kopyası) ─────────────────────────────────────────────────────────
if "--mutasyon-kopya-util" in KIP:
    shutil.copy2(LS / "util" / "TablePersonalizer.js", W / "util" / "TablePersonalizer.js")
# Kütüphane bağımlılığının DEĞERİ (`{ "minVersion": "x.y.z" }`) sürümle değişir → çapa değere değil anahtara bağlı (regex).
_LIB_BAG = re.compile(r',\r?\n\s*"' + re.escape(LIB_ID) + r'":\s*\{[^{}]*\}')
if "--mutasyon-libs-yok" in KIP:
    s = oku(W / "manifest.json")
    if len(_LIB_BAG.findall(s)) != 1:
        dur("libs-yok çapası tek değil")
    yaz(W / "manifest.json", _LIB_BAG.sub("", s))
if "--mutasyon-minversion-yok" in KIP:
    s = oku(W / "manifest.json")
    yeni = re.sub(r'("' + re.escape(LIB_ID) + r'":\s*)\{[^{}]*"minVersion"[^{}]*\}', r"\1{}", s)
    if yeni == s:
        dur("minversion-yok çapası yok")
    yaz(W / "manifest.json", yeni)
if "--mutasyon-resource-root" in KIP:
    s = oku(W / "index.html")
    yeni = re.sub(r',\s*"' + re.escape(LIB_ID) + r'":\s*"[^"]*"', "", s)
    if yeni == s:
        dur("resource-root çapası yok")
    yaz(W / "index.html", yeni)
# A7'nin üç bağımsız ayağı ayrı kiplerle: her kip TEK değişken bozar (bir kip iki ayağı birden bozarsa
# ayaklardan birinin kontrolü ölü olsa da kip yine düşer — ölü ayak görünmez).
if "--mutasyon-vrcm-yok" in KIP:
    degistir(W / "view" / "List.view.xml", '                   visibleRowCountMode="Auto"\n', "")
if "--mutasyon-satirmodu-cagri" in KIP:
    degistir(W / "controller" / "List.controller.js", "      SurumParca.bosDurum(oTable, {",
             "      SurumParca.satirModu(oTable, 10);\n      SurumParca.bosDurum(oTable, {")
if "--mutasyon-rowmode-ekle" in KIP:
    degistir(W / "view" / "List.view.xml", "        <table:extension>",
             '        <table:rowMode><rowmodes:Auto xmlns:rowmodes="sap.ui.table.rowmodes" minRowCount="5"/></table:rowMode>\n'
             "        <table:extension>")
if "--mutasyon-ns-ayrisik" in KIP:
    degistir(LIB / "ui5.yaml", f"  name: {LIB_ID}", "  name: com.example.sd.baska")
if "--mutasyon-bundle-anahtar" in KIP:
    p = LS / "messagebundle_tr.properties"
    _once = oku(p)
    # keepends: dosyanın satır sonu korunur (yalnız bir satır düşer — degistir ile aynı tek değişken ilkesi)
    _sonra = "".join(ln for ln in _once.splitlines(keepends=True) if not ln.startswith("tot.grandLabel="))
    if _sonra.count("\n") == _once.count("\n"):
        dur("bundle mutasyonu: tot.grandLabel satırı yok")
    yaz(p, _sonra)
if "--mutasyon-kimlik-izi" in KIP:
    degistir(W / "manifest.json", f'"{LIB_ID}": {{', '"com.acme.sd.reuse": {')
if "--mutasyon-parca-ayrisik" in KIP:
    p = W / "util" / "SurumParca.js"
    yaz(p, oku(p) + "// ayrisik\n")
if "--mutasyon-secim-tarihsiz" in KIP:
    p = W / "controller" / "List.controller.js"
    _s = oku(p)
    _m = re.search(r"\n[ \t]*var dFrom = this\.utcGun\(f\.dateFrom\), dTo = this\.utcGun\(f\.dateTo\);\r?\n"
                   r"[ \t]*if \(dFrom && dTo\) \{\r?\n[ \t]*var oFmt[^\n]*\n[ \t]*aOut\.push[^\n]*\n[ \t]*\}", _s)
    if not _m or _s.count("aOut.push(") < 2:
        dur("secim-tarihsiz: _secimFiltreleri tarih bloğu çapası yok")
    yaz(p, _s[:_m.start()] + _s[_m.end():])
if "--mutasyon-tutar-decimal" in KIP:
    degistir(W / "view" / "List.view.xml",
             "text=\"{ parts: [{ path: 'NetAmount' }, { path: 'Currency' }], type: 'Currency', formatOptions: { showMeasure: false } }\"",
             "text=\"{ path: 'NetAmount', type: 'Decimal' }\"")
if "--mutasyon-secim-kimlik-ayni" in KIP:
    degistir(W / "util" / "Config.js", 'SECIM_KIMLIGI: "ZSD001LISTSEL"', 'SECIM_KIMLIGI: "ZSD001_LIST"')
if "--mutasyon-secim-kirlimi-yok" in KIP:
    degistir(W / "controller" / "Filter.controller.js", "        kirliMi: this._secimKirliMi.bind(this),\n", "")
if "--mutasyon-secim-navto" in KIP:
    degistir(W / "controller" / "Filter.controller.js", "      return aTanimsiz;\n    },",
             "      this.navTo(\"list\");\n      return aTanimsiz;\n    },")
if "--mutasyon-sv-anahtar" in KIP:
    p = LS / "messagebundle_tr.properties"
    _once = oku(p)
    _sonra = "".join(ln for ln in _once.splitlines(keepends=True) if not ln.startswith("sv.err.dateN="))
    if _sonra.count("\n") == _once.count("\n"):
        dur("sv mutasyonu: sv.err.dateN satırı yok")
    yaz(p, _sonra)
if "--mutasyon-tarih-ms" in KIP:
    degistir(LS / "util" / "TarihKurali.js",
             "        return { from: new Date(y, m, d - (n - 1)), to: new Date(y, m, d) };",
             "        return { from: new Date(T.getTime() - (n - 1) * 86400000), to: new Date(y, m, d) };")

# ── K: kütüphane şablonu ─────────────────────────────────────────────────────────────────────
dotlib = oku(LS / ".library")
libjs = oku(LS / "library.js")
pkg = json.loads(oku(LIB / "package.json"))


def _ad(y: Path):
    m = re.search(r"^metadata:\s*\n\s+name:\s*(\S+)", oku(y), flags=re.M)
    return m.group(1) if m else None


def _ilk(rx: str, s: str):
    m = re.search(rx, s)
    return m.group(1) if m else None


kimlikler = {
    ".library": _ilk(r"<name>([^<]+)</name>", dotlib),
    "library.js": _ilk(r'name:\s*"([^"]+)"', libjs),
    "src-yolu": ".".join(LS.relative_to(LIB / "src").parts),
    "ui5.yaml": _ad(LIB / "ui5.yaml"),
    "ui5-deploy.yaml": _ad(LIB / "ui5-deploy.yaml"),
    "package.json": pkg.get("name"),
}
kontrol("K1 kütüphane kimliği altı yerde aynı", set(kimlikler.values()) == {LIB_ID}, repr(kimlikler))

surumler = {
    ".library": _ilk(r"<version>([^<]+)</version>", dotlib),
    "library.js": _ilk(r'version:\s*"([^"]+)"', libjs),
    "Surum.js": _ilk(r'SURUM:\s*"([^"]+)"', oku(LS / "util" / "Surum.js")),
    "package.json": pkg.get("version"),
}
kontrol("K2 sürüm dört yerde aynı", len(set(surumler.values())) == 1 and None not in surumler.values(), repr(surumler))

b_en, b_tr = anahtarlar(LS / "messagebundle.properties"), anahtarlar(LS / "messagebundle_tr.properties")
lib_anahtar, lib_onek = set(), set()
for p in list(LS.rglob("*.js")) + list(LS.rglob("*.xml")):
    s = oku(p)
    if p.suffix == ".js":
        s = yorumsuz_js(s)
    for k in re.findall(r"""["']((?:flt|kfp|tot|var|exp|cols|sv)\.[A-Za-z0-9_.]*)["']""", s):
        (lib_onek if k.endswith(".") else lib_anahtar).add(k)
    lib_anahtar |= set(re.findall(r"\{ortak>([A-Za-z0-9_.]+)\}", s))
eksik = sorted(k for k in lib_anahtar if k not in b_en or k not in b_tr)
onek_eksik = sorted(o for o in lib_onek if not any(k.startswith(o) for k in b_tr) or not any(k.startswith(o) for k in b_en))
kontrol(f"K3 messagebundle iki dil aynı küme ({len(b_tr)}) + kütüphanenin andığı {len(lib_anahtar)} anahtar ve "
        f"{len(lib_onek)} önek iki dilde var",
        b_en == b_tr and len(lib_anahtar) > 50 and not eksik and not onek_eksik,
        f"fark={sorted(b_en ^ b_tr)[:5]} eksik={eksik[:5]} önek={onek_eksik}")

cozulmeyen = []
for p in LS.rglob("*.js"):
    s = oku(p)
    for d in define_bagimliliklari(s):
        if d.startswith("./"):
            hedef = p.parent / (d[2:] + ".js")
        elif d.startswith(LIB_YOL + "/"):
            hedef = LS / (d[len(LIB_YOL) + 1:] + ".js")
        else:
            continue
        if not hedef.is_file():
            cozulmeyen.append(f"{p.name}:{d}")
    for f in re.findall(r'name:\s*"' + re.escape(LIB_ID) + r'\.fragment\.([A-Za-z0-9_]+)"', s):
        if not (LS / "fragment" / f"{f}.fragment.xml").is_file():
            cozulmeyen.append(f"{p.name}:fragment.{f}")
kontrol("K4 kütüphane içi define bağımlılıkları + fragment adları dosyaya çözülür", not cozulmeyen, repr(cozulmeyen[:5]))

dot_dep = set(re.findall(r"<libraryName>([^<]+)</libraryName>", dotlib))
_dep_m = re.search(r"dependencies:\s*\[([^\]]*)\]", libjs)
js_dep = set(re.findall(r'"([a-z.]+)"', _dep_m.group(1) if _dep_m else ""))
ONEK_LIB = (("sap/m/", "sap.m"), ("sap/ui/table/", "sap.ui.table"), ("sap/ui/layout/", "sap.ui.layout"),
            ("sap/ui/unified/", "sap.ui.unified"), ("sap/ui/export/", "sap.ui.export"), ("sap/ui/core/", "sap.ui.core"),
            ("sap/ui/model/", "sap.ui.core"), ("sap/ui/base/", "sap.ui.core"), ("sap/base/", "sap.ui.core"))
kullanilan = set()
for p in LS.rglob("*.js"):
    for d in define_bagimliliklari(oku(p)):
        for on, lib in ONEK_LIB:
            if d.startswith(on):
                kullanilan.add(lib)
                break
kontrol("K5 .library bağımlılıkları == library.js dependencies ⊇ kodun kullandığı kütüphaneler",
        bool(dot_dep) and dot_dep == js_dep and kullanilan <= dot_dep,
        f".library={sorted(dot_dep)} js={sorted(js_dep)} kullanilan={sorted(kullanilan)}")

# ── A: tüketici app ──────────────────────────────────────────────────────────────────────────
try:
    man = json.loads(oku(W / "manifest.json"))
except ValueError as e:
    dur(f"app manifest JSON değil: {e}")
libs = man.get("sap.ui5", {}).get("dependencies", {}).get("libs", {})
ortak = man.get("sap.ui5", {}).get("models", {}).get("ortak", {})


def _surum_t(v):
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", v or "")
    return tuple(int(x) for x in m.groups()) if m else None


_minv = (libs.get(LIB_ID) or {}).get("minVersion") if isinstance(libs.get(LIB_ID), dict) else None
_lib_surum = surumler.get("Surum.js")
_minv_ok = _surum_t(_minv) is not None and _surum_t(_lib_surum) is not None and _surum_t(_minv) <= _surum_t(_lib_surum)
kontrol("A1 manifest libs kütüphaneyi minVersion (≤ kütüphane sürümü) ile içerir + ortak model bundleName kütüphanenin messagebundle'ı",
        LIB_ID in libs and _minv_ok and ortak.get("settings", {}).get("bundleName") == LIB_ID + ".messagebundle"
        and ortak.get("type") == "sap.ui.model.resource.ResourceModel",
        f"libs={sorted(libs)} minVersion={_minv!r} kütüphane={_lib_surum!r} ortak={ortak}")

idx = oku(W / "index.html")
rr_m = re.search(r"data-sap-ui-resource-roots='([^']*)'", idx)
try:
    rr = json.loads(rr_m.group(1)) if rr_m else {}
except ValueError:
    rr = {}
lib_kok = rr.get(LIB_ID, "")
kontrol("A2 index.html resource-roots kütüphane kökünü taşır (/sap/bc/ui5_ui5/sap/<bsp>/) + kebab öznitelikler",
        lib_kok.startswith("/sap/bc/ui5_ui5/sap/") and lib_kok.endswith("/") and APP_ID in rr
        and "data-sap-ui-on-init=" in idx and "data-sap-ui-compat-version=" in idx,
        f"resource-roots={rr}")

y = oku(APP / "ui5.yaml")
ss_m = re.search(r"- name: fiori-tools-servestatic\s*\n\s+beforeMiddleware: fiori-tools-proxy\s*\n"
                 r"\s+configuration:\s*\n\s+paths:\s*\n\s+- path: (\S+)\s*\n\s+src: (\S+)", y)
app_pkg = json.loads(oku(APP / "package.json"))
_bl = app_pkg.get("scripts", {}).get("build-lib", "")
kontrol("A3 ui5.yaml servestatic yolu == index.html kütüphane kökü · proxy bloğundan sonra · build-lib betiği",
        bool(ss_m) and bool(lib_kok) and ss_m.group(1) == lib_kok.rstrip("/")
        and 0 <= y.find("- name: fiori-tools-proxy") < y.find("- name: fiori-tools-servestatic")
        and "run build" in _bl,
        f"servestatic={ss_m.group(1) if ss_m else None} kök={lib_kok!r} build-lib={_bl!r}")

# Config.js HARİÇ: her app'in kendi ayar noktası (ENTITY/FIELDS) vardır — kütüphanenin Config'i başka roldür.
lib_moduller = ({p.name for p in (LS / "util").glob("*.js")} | {p.name for p in (LS / "fragment").glob("*.xml")}) - {"Config.js"}
kopya = sorted(p.relative_to(W).as_posix() for p in W.rglob("*") if p.is_file() and p.name in lib_moduller)
kontrol(f"A4 app'te kütüphane modülüyle aynı adlı dosya YOK ({len(lib_moduller)} modül adı)",
        not kopya and len(lib_moduller) > 10, repr(kopya))

cozul_a, lib_dep_say = [], 0
for p in W.rglob("*.js"):
    for d in define_bagimliliklari(oku(p)):
        if d.startswith(LIB_YOL + "/"):
            lib_dep_say += 1
            if not (LS / (d[len(LIB_YOL) + 1:] + ".js")).is_file():
                cozul_a.append(f"{p.name}:{d}")
        elif d.startswith(APP_YOL + "/"):
            if not (W / (d[len(APP_YOL) + 1:] + ".js")).is_file():
                cozul_a.append(f"{p.name}:{d}")
for v in (W / "view").glob("*.view.xml"):
    s = oku(v)
    cn = _ilk(r'controllerName="([^"]+)"', s)
    if cn:
        cdos = W / (cn[len(APP_ID) + 1:].replace(".", "/") + ".controller.js")
        if not cdos.is_file():
            cozul_a.append(f"{v.name}:controller")
            continue
        govde = oku(cdos) + oku(W / "controller" / "BaseController.js")
        for h in set(re.findall(r'="\.(on[A-Za-z0-9_]+)"', s)):
            if not re.search(r"\b" + h + r"\s*:\s*function", govde):
                cozul_a.append(f"{v.name}:.{h}")
kontrol(f"A5 app bağımlılıkları çözülür ({lib_dep_say} kütüphane bağımlılığı) + view controller/işleyicileri",
        not cozul_a and lib_dep_say >= 4, repr(cozul_a[:6]))


def norm(s: str) -> str:
    return s.replace("\r\n", "\n")


kontrol("A6 app util/SurumParca.js == surum/1.120 parçası (tek tanım)",
        norm(oku(W / "util" / "SurumParca.js")) == norm(oku(SABLON / "surum" / "1.120" / "webapp" / "util" / "SurumParca.js")))

lv = oku(W / "view" / "List.view.xml")
lv_kod = re.sub(r"<!--.*?-->", "", lv, flags=re.S)
lc = yorumsuz_js(oku(W / "controller" / "List.controller.js"))
kontrol("A7 Toplam'lı grid: visibleRowCountMode=Auto, rowMode yok, rowsUpdated bağlı; satirModu çağrısı yok + rowsGuncellendi",
        'visibleRowCountMode="Auto"' in lv_kod and "rowMode" not in lv_kod and "rowmodes" not in lv_kod
        and 'rowsUpdated=".onUpdateFinished"' in lv_kod and "satirModu(" not in lc and "rowsGuncellendi()" in lc,
        f"vrcm={'visibleRowCountMode' in lv_kod} satirModu={'satirModu(' in lc}")


def _govde(js: str, ad: str) -> str:
    """`ad: function (...) {` gövdesi (parantez sayarak; yorumsuz metinde)."""
    m = re.search(re.escape(ad) + r"\s*:\s*function\s*\([^)]*\)\s*\{", js)
    if not m:
        return ""
    d, i = 1, m.end()
    while i < len(js) and d:
        d += {"{": 1, "}": -1}.get(js[i], 0)
        i += 1
    return js[m.end():i - 1]


fv = re.sub(r"<!--.*?-->", "", oku(W / "view" / "Filter.view.xml"), flags=re.S)
_tm = re.search(r'<f:FormElement\s+label="\{i18n>([A-Za-z0-9_.]+)\}">(?:(?!</f:FormElement>).)*<DateRangeSelection\b',
                fv, flags=re.S)
tarih_lbl = _tm.group(1) if _tm else None
sec = _govde(lc, "_secimFiltreleri")
kontrol("A9 Excel 'Uygulanan Filtre' (_secimFiltreleri) tarih aralığını yazar: dateFrom + dateTo + seçim ekranı tarih etiketi",
        bool(sec) and bool(tarih_lbl) and "f.dateFrom" in sec and "f.dateTo" in sec
        and re.search(r"""i18n\(\s*["']""" + re.escape(tarih_lbl or "-") + r"""["']\s*\)""", sec) is not None,
        f"govde={bool(sec)} tarih_etiketi={tarih_lbl!r} dateFrom={'f.dateFrom' in sec} dateTo={'f.dateTo' in sec}")

_toplanan_m = re.search(r"var TOPLANAN\s*=\s*\{([^}]*)\}", lc)
toplanan = dict(re.findall(r'(\w+)\s*:\s*"([^"]+)"', _toplanan_m.group(1))) if _toplanan_m else {}
_req_m = re.search(r'core:require="(\{[^"]*\})"', lv)
_req = dict(re.findall(r"(\w+)\s*:\s*'([^']+)'", _req_m.group(1))) if _req_m else {}


def _hucre(prop: str):
    m = re.search(r'<table:Column\b[^>]*sortProperty="' + re.escape(prop) + r'"(?:(?!</table:Column>).)*?<Text\b[^>]*?text="(\{[^"]*\})"',
                  lv_kod, flags=re.S)
    return m.group(1) if m else None


a10_hata, a10_tutar, a10_miktar = [], 0, 0
for _olcu, _birim in toplanan.items():
    if _birim == "-":
        continue
    _b = _hucre(_olcu) or ""
    if _birim == "Currency":
        a10_tutar += 1
        if not (re.search(r"parts:\s*\[\s*\{\s*path:\s*'" + _olcu + r"'\s*\}\s*,\s*\{\s*path:\s*'" + _birim + r"'\s*\}\s*\]", _b)
                and re.search(r"type:\s*'Currency'", _b) and re.search(r"showMeasure:\s*false", _b)):
            a10_hata.append(f"tutar {_olcu}: {_b[:70]}")
    else:
        a10_miktar += 1
        if not re.fullmatch(r"\{\s*path:\s*'" + _olcu + r"'\s*,\s*type:\s*'Decimal'\s*\}", _b):
            a10_hata.append(f"miktar {_olcu}: {_b[:70]}")
kontrol(f"A10 tutar hücresi ({a10_tutar}) para birimine bağlı Currency tipi · miktar ({a10_miktar}) kısıtsız Decimal · core:require",
        a10_tutar > 0 and a10_miktar > 0 and not a10_hata and _req.get("Currency") == "sap/ui/model/type/Currency",
        f"hata={a10_hata[:3]} core:require Currency={_req.get('Currency')!r}")

# ── A11: seçim varyantı bağlantısı (std/03 §10.0.2 madde 6) ─────────────────────────────────
fc = yorumsuz_js(oku(W / "controller" / "Filter.controller.js"))
app_cfg = yorumsuz_js(oku(W / "util" / "Config.js"))
secim_id = _ilk(r'SECIM_KIMLIGI:\s*"([^"]*)"', app_cfg)
perso_id = _ilk(r'PERSO_KEY:\s*"([^"]*)"', app_cfg)
_uyg = _govde(fc, "_secimUygula")
_clr = _govde(fc, "onClear")
_kurucu = re.search(r"new SecimVaryanti\(\{(.*?)\}\);", fc, flags=re.S)
_kirli_ad = _ilk(r"\bkirliMi:\s*this\.(\w+)", _kurucu.group(1)) if _kurucu else None
a11 = {
    "kimlik BÜYÜK harf ≤40": bool(secim_id) and re.fullmatch(r"[A-Z0-9_/]{1,40}", secim_id or "") is not None,
    "kimlik ≠ PERSO_KEY": bool(secim_id) and bool(perso_id) and secim_id.upper() != perso_id.upper(),
    "kurucu + Config.SECIM_KIMLIGI + baslat()": "new SecimVaryanti(" in fc
    and re.search(r"raporKimligi:\s*Config\.SECIM_KIMLIGI\b", fc) is not None and ".baslat()" in fc,
    # ★ Enter'lanmamış metni ezmesin diye kurucuya `kirliMi` verilmesi ZORUNLU (std/03 §10.0.2 madde 6 · FE-58 ④).
    "kurucuda kirliMi: → tanımlı metot": bool(_kirli_ad) and bool(_govde(fc, _kirli_ad)),
    "_secimUygula liste isteği/navTo yok": bool(_uyg) and re.search(r"navTo\(|onList\(|\.bindRows\(|\.read\(", _uyg) is None,
    "onClear → standart()": ".standart()" in _clr,
    "view düğmesi + etiket": 'press=".onSecimVaryanti"' in fv and "{ortak>sv.btn}" in fv and "{sv>/etiket}" in fv,
}
kontrol("A11 seçim varyantı: kimlik BÜYÜK harf ≠ PERSO_KEY (harf duyarsız) · kurucu + kirliMi + baslat · uygula liste isteği yok · Temizle standart() · view düğmesi",
        all(a11.values()), f"kimlik={secim_id!r} perso={perso_id!r} düşen={[k for k, v in a11.items() if not v]}")

a_en, a_tr = anahtarlar(W / "i18n" / "i18n.properties"), anahtarlar(W / "i18n" / "i18n_tr.properties")
kul, ortak_kul = set(), set()
for p in list(W.rglob("*.js")) + list(W.rglob("*.xml")):
    s = oku(p)
    kul |= set(re.findall(r"i18n>([A-Za-z0-9_.]+)", s))
    kul |= set(re.findall(r"""i18n\(\s*["']([A-Za-z0-9_.]+)["']""", s))
    kul |= set(re.findall(r"""(?:lbl|i18n):\s*["']([A-Za-z0-9_.]+)["']""", s))
    kul |= set(re.findall(r"""["'](fld\.[A-Za-z0-9_.]+)["']""", s))
    ortak_kul |= set(re.findall(r"ortak>([A-Za-z0-9_.]+)", s))
kontrol(f"A8 app {len(kul)} anahtar iki dilde + aynı küme + {len(ortak_kul)} ortak> anahtarı kütüphanede",
        bool(kul) and kul <= a_en and kul <= a_tr and a_en == a_tr and bool(ortak_kul) and ortak_kul <= b_tr,
        f"EN eksik={sorted(kul - a_en)[:4]} TR eksik={sorted(kul - a_tr)[:4]} fark={sorted(a_en ^ a_tr)[:4]} "
        f"ortak eksik={sorted(ortak_kul - b_tr)[:4]}")

# ── I1: kimlik izi (jenerik desenler) ───────────────────────────────────────────────────────
DESEN = (("örnek dışı ad alanı", re.compile(r"\bcom\.(?!example\b)[a-z0-9]+\.[a-z]")),
         ("demo dışı ZSD0NN", re.compile(r"\bZSD0(?:0[2-9]|[1-9][0-9])", re.I)),
         ("transport no", re.compile(r"\b[A-Z0-9]{3}K9[0-9]{5}\b")),
         ("örnek dışı https host", re.compile(r"https://(?!ui5\.sap\.com|<)[A-Za-z0-9.-]+\.[A-Za-z]{2,}")))
izler, i1_say = [], 0
for kok, ad in ((LIB, "library"), (APP, "app"), (SABLON / "backend-referans", "backend-referans")):
    for p in kok.rglob("*"):
        if not p.is_file() or p.suffix.lower() in {".png", ".jpg"}:
            continue
        i1_say += 1
        s = oku(p)
        for etiket, rx in DESEN:
            for m in rx.finditer(s):
                izler.append(f"{ad}/{p.relative_to(kok).as_posix()}: {etiket} {m.group(0)!r}")
kontrol(f"I1 şablonda kimlik izi yok (jenerik desenler, {i1_say} dosya)", not izler and i1_say > 40, "; ".join(izler[:4]))


# ── V1: gerçek validator giriş noktaları ────────────────────────────────────────────────────
def validator(ad: str) -> tuple[int, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("IX_")}
    env["CLAUDE_PROJECT_DIR"] = str(KUM)
    env["PYTHONIOENCODING"] = "utf-8"
    r = subprocess.run([sys.executable, str(VALIDATORS / f"{ad}.py")], cwd=str(KUM), env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


for ad in ("check_ui5_freestyle_traps", "check_list_view_grid", "check_filter_search_pattern"):
    rc, out = validator(ad)
    n = re.findall(r"\((\d+)\s[^()]*tarandı\)", out)
    kontrol(f"V1 {ad} exit 0 + kapsam N>0", rc == 0 and bool(n) and int(n[-1]) > 0 and "Traceback" not in out,
            f"rc={rc} N={n[-1] if n else None} · {out.strip().splitlines()[-1][:140] if out.strip() else ''}")

# ── T1: TarihKurali GERÇEK kodla (node; sap.ui.define saplaması) ────────────────────────────
# Saat dilimi süreç İÇİNDE değiştirilir (`process.env.TZ`): Windows'ta ortam değişkeni TZ node'a etkisiz (ölçüldü 2026-12-10,
# node 24: TZ=America/Los_Angeles ile ofset -180 kaldı; süreç içinde 480/420). Dilim değişmediyse yaz saati ekseni kör
# kalır ⇒ `dst` alanı ayrıca kontrol edilir.
T1_JS = r"""
process.env.TZ = "America/Los_Angeles";
const fs = require("fs"), path = require("path");
const util = process.argv[2];
function yukle(ad, bag, arama) {
  global.window = { location: { search: arama || "" } };
  let mod;
  const sap = { ui: { define: (deps, fn) => { mod = fn.apply(null, deps.map((d) => bag[d])); } } };
  new Function("sap", fs.readFileSync(path.join(util, ad + ".js"), "utf8"))(sap);
  return mod;
}
const Log = { warning() {}, error() {} };
function kur(arama) {
  const Config = yukle("Config", { "sap/base/Log": Log }, arama);
  return yukle("TarihKurali", { "./Config": Config }, arama);
}
const K = kur("");
const D = (y, m, d) => new Date(y, m - 1, d);
const s = (r) => K.dizeye(r.from) + ".." + K.dizeye(r.to);
const T = D(2026, 12, 10);
const vaka = [];
const esit = (ad, gercek, beklenen) => vaka.push({ ad, ok: gercek === beklenen, gercek, beklenen });
const atar = (ad, fn) => { let ok = false; try { fn(); } catch (e) { ok = true; } vaka.push({ ad, ok, gercek: ok ? "istisna" : "istisna yok", beklenen: "istisna" }); };
esit("bugun", s(K.hesapla("bugun", undefined, T)), "2026-12-10..2026-12-10");
esit("dun", s(K.hesapla("dun", undefined, T)), "2026-12-09..2026-12-09");
esit("buHafta (Perşembe)", s(K.hesapla("buHafta", undefined, T)), "2026-12-07..2026-12-13");
esit("buHafta (Pazar)", s(K.hesapla("buHafta", undefined, D(2026, 12, 13))), "2026-12-07..2026-12-13");
esit("buHafta (Pazartesi)", s(K.hesapla("buHafta", undefined, D(2026, 12, 7))), "2026-12-07..2026-12-13");
esit("buAy", s(K.hesapla("buAy", undefined, T)), "2026-12-01..2026-12-31");
esit("gecenAy", s(K.hesapla("gecenAy", undefined, T)), "2026-11-01..2026-11-30");
esit("gecenAy (Ocak)", s(K.hesapla("gecenAy", undefined, D(2027, 1, 15))), "2026-12-01..2026-12-31");
esit("buYil", s(K.hesapla("buYil", undefined, T)), "2026-01-01..2026-12-31");
esit("sonNGun 7", s(K.hesapla("sonNGun", 7, T)), "2026-12-04..2026-12-10");
esit("sonNGun 1", s(K.hesapla("sonNGun", 1, T)), "2026-12-10..2026-12-10");
esit("sonNGun 366", s(K.hesapla("sonNGun", 366, D(2026, 12, 31))), "2025-12-31..2026-12-31");
esit("sonNGun 7 yaz saati (08.03.2026)", s(K.hesapla("sonNGun", 7, D(2026, 3, 10))), "2026-03-04..2026-03-10");
atar("sonNGun 0", () => K.hesapla("sonNGun", 0, T));
atar("sonNGun 367", () => K.hesapla("sonNGun", 367, T));
atar("bilinmeyen tip", () => K.hesapla("xyz", undefined, T));
esit("diziden taşan gün", K.diziden("2026-02-30"), null);
esit("diziden ↔ dizeye", K.dizeye(K.diziden("2026-12-10")), "2026-12-10");
esit("gecerliN 1.5", K.gecerliN(1.5), false);
esit("uygunTipler tek", K.uygunTipler("tek").join(","), "bugun,dun");
esit("ortak-bugun geçerli", K.dizeye(kur("?ortak-bugun=2026-03-10").bugun()), "2026-03-10");
esit("ortak-bugun taşan → gerçek bugün", K.dizeye(kur("?ortak-bugun=2026-02-30").bugun()), K.dizeye(K.bugun()));
const dst = D(2026, 3, 8).getTimezoneOffset() !== D(2026, 3, 9).getTimezoneOffset();
console.log(JSON.stringify({ dst, vaka }));
"""
_node = shutil.which("node")
if not _node:
    ATLANAN.append(("T1 TarihKurali node koşusu", "node yok — ÖLÇÜLMEDİ"))
else:
    _t1 = KOK / "t1_tarih.js"
    yaz(_t1, T1_JS)
    r = subprocess.run([_node, str(_t1), str(LS / "util")], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=60)
    try:
        _o = json.loads((r.stdout or "").strip().splitlines()[-1])
    except (ValueError, IndexError):
        _o = None
    # rc ≠ 0 ya da çıktı ayrıştırılamazsa FAIL (çökme yeşil sayılmaz); vaka sayısı sabittir (kısmi koşu yeşil sayılmaz).
    _dus = [] if not _o else [f"{v['ad']}: {v['gercek']!r} ≠ {v['beklenen']!r}" for v in _o["vaka"] if not v["ok"]]
    kontrol("T1 TarihKurali 7 kural + sınırlar + ortak-bugun + yaz saati (node, America/Los_Angeles)",
            r.returncode == 0 and bool(_o) and _o.get("dst") is True and len(_o["vaka"]) == 22 and not _dus,
            f"rc={r.returncode} dst={_o and _o.get('dst')} vaka={_o and len(_o['vaka'])} düşen={_dus[:3]} "
            f"stderr={(r.stderr or '')[-200:]!r}")

# ── E: gerçek ui5 build (CLI varsa) ─────────────────────────────────────────────────────────
UI5_CLI = os.environ.get("UI5_CLI") or shutil.which("ui5")
if not UI5_CLI:
    ATLANAN.append(("E1/E2 gerçek ui5 build", "ui5 CLI yok (UI5_CLI env ya da PATH'te `ui5`) — ÖLÇÜLMEDİ"))
elif KIP:
    ATLANAN.append(("E1/E2 gerçek ui5 build", "mutasyon kipinde koşmaz (yalnız taban)"))
else:
    komut = ["node", UI5_CLI] if UI5_CLI.endswith((".cjs", ".js")) else [UI5_CLI]
    kabuk = os.name == "nt" and len(komut) == 1
    EL = KOK / "build" / "lib"
    shutil.copytree(LIB / "src", EL / "src")
    shutil.copy2(LIB / "ui5.yaml", EL / "ui5.yaml")
    yaz(EL / "package.json", json.dumps({"name": LIB_ID, "version": pkg.get("version"), "private": True}))
    arg = pkg.get("scripts", {}).get("build", "").split()
    if arg[:2] != ["ui5", "build"]:
        dur(f"kütüphane şablonu build betiği 'ui5 build …' değil: {arg}")
    r1 = subprocess.run([*komut, *arg[1:]], cwd=str(EL), capture_output=True, text=True, encoding="utf-8",
                        errors="replace", shell=kabuk, timeout=600)
    d = EL / "dist"
    kontrol("E1 kütüphane şablonu kendi build komutuyla exit 0 + Flat dist (library-preload · resources.json · messagebundle_tr)",
            r1.returncode == 0 and (d / "library-preload.js").is_file() and (d / "resources.json").is_file()
            and (d / "messagebundle_tr.properties").is_file() and not (d / "resources").exists(),
            f"rc={r1.returncode} {(r1.stdout + r1.stderr)[-300:]!r}")
    EA = KOK / "build" / "app"
    shutil.copytree(APP / "webapp", EA / "webapp")
    # Yer tutucular build'den önce doldurulur (surum/1.120/README tablosu): ui5 CLI `_version`ı semver olarak okur —
    # `<MANIFEST_SURUMU>` ile kütüphanesiz gövde de aynı şekilde düşer (kontrol grubu, B120).
    _m = EA / "webapp" / "manifest.json"
    yaz(_m, oku(_m).replace('"<MANIFEST_SURUMU>"', '"1.60.0"').replace('"<BACKEND_UI5_SURUMU>"', '"1.120.0"'))
    shutil.copy2(APP / "ui5.yaml", EA / "ui5.yaml")
    yaz(EA / "package.json", json.dumps({"name": APP_ID, "version": "0.0.1", "private": True}))
    r2 = subprocess.run([*komut, "build", "--config=ui5.yaml", "--clean-dest", "--dest", str(EA / "dist")], cwd=str(EA),
                        capture_output=True, text=True, encoding="utf-8", errors="replace", shell=kabuk, timeout=600)
    kontrol("E2 tüketici app ui5 build exit 0 + Component-preload.js",
            r2.returncode == 0 and (EA / "dist" / "Component-preload.js").is_file(),
            f"rc={r2.returncode} {(r2.stdout + r2.stderr)[-300:]!r}")

# ── özet ────────────────────────────────────────────────────────────────────────────────────
for ad, ok, detay in SONUC:
    print(f"  [{'PASS' if ok else 'FAIL'}] {ad}" + ("" if ok else f"\n         → {detay}"))
for ad, neden in ATLANAN:
    print(f"  [ATLA] {ad} — {neden}")
dusen = {ad.split()[0] for ad, ok, _d in SONUC if not ok}
gecen = sum(1 for _a, ok, _d in SONUC if ok)
print(f"\nui5_ortak_kutuphane_sablonu: {gecen}/{len(SONUC)} PASS" + (f" · kip {sorted(KIP)}" if KIP else "")
      + (f" · {len(ATLANAN)} ATLA" if ATLANAN else ""))
if not KIP:
    sys.exit(0 if not dusen else 1)
beklenen = set().union(*(ILAN[k] for k in KIP))
if dusen == beklenen:
    print(f"[DUSTU] ilan edilen küme düştü: {sorted(beklenen)}")
    sys.exit(1)
print(f"[SAPMA] düşen {sorted(dusen)} ≠ ilan edilen {sorted(beklenen)}")
sys.exit(2)
