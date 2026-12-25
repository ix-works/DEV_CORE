#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""checklist_check fixture — ortak checklist kontrol programının kalibrasyonu.

Ne ölçülür (vektör aileleri):
  A  her A sınıfı maddenin kontrolü için EN AZ bir pozitif (FAIL/WARN) ve bir negatif
     (PASS/ELLE/UYGULANMAZ) örnek — `degerlendir` gerçek map satırıyla çağrılır. K0 kapsamı
     map'ten TÜRETİR: kontrolü olan her A maddesinin iki yönü de burada yoksa K0 düşer.
  T  BE-10b konumları: ölçülmüş (IMPLEMENTATION başı ↔ ilk METHOD · ENDMETHOD ↔ METHOD) ve
     ölçülmemiş (son ENDMETHOD ↔ ENDCLASS · ENDCLASS sonrası · DEFINITION ↔ IMPLEMENTATION)
     etiketleri + serbest bölgeler (DEFINITION, metot gövdesi, dosya başı) + girintili `"`.
  C  C sınıfı ipucu tarayıcısı aday bulsa da hüküm ELLE · B sınıfı `--sap` yoksa ÖLÇÜLEMEDİ.
     B4-B7 BE-16: `check_table_field_drop` GERÇEK alt süreçle — measured=false → ÖLÇÜLEMEDİ ·
     rc 0 → PASS · rc 1 (DROP) → FAIL; SAP yerine 127.0.0.1 sahte ADT ucu (istek listesi = kanıt).
  S  tohumlanmış hata paketi (geçici git deposu, iki commit, 7 bilinen hata + 1 önceden var)
     → diff kipinde 7'si FAIL, önceden var olan WARN, exit 1; `--files` kipinde önceden var FAIL.
  V  `--verify-report`: tam rapor · satır yok · ELLE · ÇELİŞKİ · ÇÜRÜTÜLDÜ (kanıtlı kabul,
     kanıtsız red) · hükümsüz kelime · yalnız `FAIL→F1` (kanıtsız) · okunamayan rapor (exit 2).
     V17-V20 (#433): açıklamalı/bağlantılı kimlik · önde `#` sütunu · birleşik satır adlandırılır,
     eşlenmez (V20 sahte PASS koruması).
  M  (2026-12-25) kullanıcı mesajı kalitesi (std 14): BE-90 · FE-59 · DOC-TS-09 mesaj taşıyan dosya
     türlerinde ELLE listelenir (M1), taşımayanda listelenmez (M1n) · std 14 §4 metin tablosu
     `--verify-report`'u bozmaz (M2, tablo STANDARTTAN okunur) · BE-90 satırı yok / ELLE → exit 1 (M3 M4) ·
     ilk hücresine kimlik yazılmış, `ID` başlıklı metin tablosu raporu bozar (M5 — yasağın kanıtı).
  Y  (#439) A sınıfı ELLE satırı map `not:` alanını basar (Y1 BE-12 · Y3 DOC-TS-05) · BE-12 ELLE metni
     taranmayan kalıpları adlandırır (Y2) · FAIL satırına `not:` eklenmez (Y4).
  X  exit kodları: kullanım 2 · bozuk/eksik map 2 · beklenmeyen istisna 2 · --help hüküm satırı.
  H  `--harita-denetim`: gerçek map OK · bilinmeyen alan · kontrolsüz A · blok yalnız BE-10b.
  L  (2026-11-28) UI5 reuse library kaynağı: `src/<ns>/.library` kökündeki JS/fragment FE maddelerine
     girer (L1 FE-43 · L4/L5 FE-11 messagebundle · L6 FE-50 kütüphane kökü) · `.library`'siz `src/` JS'i
     (L2) ve `src/` dışı `.library` (L3) kütüphane SAYILMAZ · L7/L7b iki uçlu aralıkta `.library` sağ
     ağaçtan · L8 KAPSAM: özgül maddeye girmeyen JS listelenir (genel `**/*` sayılmaz).
  R  `--reach` (geçici map) PASS/FAIL · mini YAML == PyYAML (yoksa ATLA) ·
     run_review class_push zinciri: kirli sınıf BLOCKER, temiz PASS (gerçek CLI) ·
     `--ana-sinif` çapalı include dışlaması (R6 ana sınıf girer, R7 include girmez).
  D  (düzeltme turu 2026-10-18) diff kipi: izlenmeyen dosya (S6/S7) · FE-13/BE-01 gerçek satır /
     dosya düzeyi (S8/S8n/S8b) · `tum_dosya` (S9) · boşluklu yol TAB'ı (S10/S11) · kardeşler sağ
     ağaçtan (S12/S12n). V10-V16: hüküm yalnız hüküm sütunundan · A-FAIL'i UYGULANMAZ/ÖLÇÜLEMEDİ/WARN
     ile yumuşatmak ÇELİŞKİ · çıplak FAIL bağsız. X7-X11: olmayan dosya / bilinmeyen `--ids` exit 2 ·
     madde kontrolü çökmesi (blok → exit 2, değil → ÖLÇÜLEMEDİ + beyan). T10-T16: pragma · LOCAL FRIENDS
     · BOM · bölünmüş deyim · DEFERRED · bozuk şablon satırı · gövdedeki çok satırlı deyim.

Mutasyon kipleri (program kaynak METNİ değiştirilir, gerçek `__file__` ile exec edilir):
  --mutasyon-literal      ABAP literal içi boşluğa çevrilmez (literaldeki SQL kod sanılır)
  --mutasyon-degisen      diff kipinde değişmeyen satırdaki FAIL → WARN indirimi kapalı
  --mutasyon-blok         `seviye: blok` FAIL'i engelleyici sayılmaz
  --mutasyon-c-hukum      C sınıfı ipucu bulgusu hüküm olur (ELLE'ye zorlanmaz)
  --mutasyon-etiket       ölçülmemiş BE-10b konumları ölçülmüş diye etiketlenir
  --mutasyon-girintili    girintili `"` yorum satırı yorum sayılmaz
  --mutasyon-verify-elle  rapordaki ELLE satırı eksiklik sayılmaz
  --mutasyon-kanitsiz     rapordaki kanıtsız satır eksiklik sayılmaz
  --mutasyon-cokme        beklenmeyen istisna exit 1 döner (2 değil)
  Düzeltme turu (bug-gate 2026-10-18; her biri bir düzeltmeyi GERİ alır):
  --mutasyon-tum-dosya    `tum_dosya` yok sayılır (BE-10b değişmeyen satırda WARN'a iner)
  --mutasyon-cokme-pass   madde kontrolü çökmesi PASS sayılır
  --mutasyon-cokme-blok   blok maddenin çökmesi exit 2 vermez
  --mutasyon-dosya-yok    `--files`'ta olmayan dosya kullanım hatası değil
  --mutasyon-ids          bilinmeyen `--ids` kimliği kullanım hatası değil
  --mutasyon-izlenmeyen   tek ref kipinde izlenmeyen dosyalar alınmaz
  --mutasyon-tab          boşluklu yolda `+++` satırının TAB eki sökülmez
  --mutasyon-fe13-satir1  FE-13 satırı yine 1'e sabit
  --mutasyon-be01-satir1  BE-01 ad bulgusu yine 1. satıra bağlı
  --mutasyon-be55-rap     BE-55 türetilmiş RAP tipi (`TYPE RESPONSE/TABLE/STRUCTURE FOR`) deseni yok (#424)
  --mutasyon-be55-yerel   BE-55 FAIL yerel sınıf/INTF kaynağında da (PR #427 F2: ölçülmedi → WARN olmalı)
  --mutasyon-be55-bolum   BE-55 FAIL IMPORTING dışı bölümde de (PR #427 F2)
  --mutasyon-be55-bicim   BE-55 FAIL TABLE/STRUCTURE/MAPPED/EARLY/LATE biçiminde de (PR #427 F2)
  --mutasyon-be55-ana     BE-55 ana kaynak kararı elle verilen `--ana-sinif`i görmez (FAIL WARN'a iner;
                          run_review yalnız BE-10b koşar, BE-55 class_push'ta koşmaz)
  --mutasyon-hukum-tum-hucre  verify-report hükmü kanıt dahil tüm hücrelerden okunur
  --mutasyon-celiski-pass ÇELİŞKİ yalnız rapor PASS'te (UYGULANMAZ/ÖLÇÜLEMEDİ/WARN kaçar)
  --mutasyon-bagsiz       çıplak FAIL kabul edilir
  --mutasyon-ana-haric-yok    `--ana-sinif` include'ları da ana sınıf sayar
  --mutasyon-ana-capasiz  `--ana-sinif` dışlama regex'i yine çapasız
  --mutasyon-friends      `DEFINITION LOCAL FRIENDS` blok sanılır
  --mutasyon-deferred     DEFERRED/LOAD/LOCAL FRIENDS istisnası tümden kalkar
  --mutasyon-pragma       baştaki pragma deyimden sökülmez
  --mutasyon-bom          BE-10b'de BOM sökülmez
  --mutasyon-yapi-satiri  noktasız (bozuk literal) deyim yapı satırıyla kapanmaz
  --mutasyon-birlestirme-yok  çok satırlı deyim birleştirilmez (satır tabanlı)
  --mutasyon-be50-clear   BE-50 VALUE'da okumadan önce CLEAR/atama dikkate alınmaz
  --mutasyon-be50-kosullu BE-50 IF içindeki CLEAR da sıfırlama sayılır
  --mutasyon-kardes-disk  iki uçlu aralıkta kardeşler yine çalışma ağacından okunur
  B2/B3/Ö1 turu (bug-gate 2026-10-18; her biri bir düzeltmeyi GERİ alır):
  --mutasyon-be50-select  BE-50 `SELECT … ENDSELECT` döngüsü blok sayılmaz
  --mutasyon-be50-select-tumu  her `SELECT` (SINGLE/INTO TABLE/COUNT/SELECT-OPTIONS dahil) blok açar
  --mutasyon-be50-at      BE-50 `AT NEW|FIRST|LAST|END OF … ENDAT` blok sayılmaz
  --mutasyon-be50-ic-data BE-50 tarama derinliği DATA'nın konumundan 0 başlar (IF içindeki DATA)
  --mutasyon-be16-measured  BE-16 alt sürecin `measured=false` beyanı yok sayılır (temiz sanılır)
  --mutasyon-be16-rc      BE-16 alt sürecin rc ≠ 0'ı yok sayılır
  --mutasyon-ids-bos      boş `--ids` listesi (`","`) kullanım hatası değil (filtre kalkar)
  #433/#432/#439/#438 turu (2026-11-15; her biri bir düzeltmeyi GERİ alır):
  --mutasyon-id-sutun     verify-report kimliği yine ilk sütundan (başlıktaki `ID` sütunu yok sayılır)
  --mutasyon-id-bas       verify-report ID hücresi yine tam eşleşme (açıklamalı/bağlantılı kimlik tanınmaz)
  --mutasyon-birlesik-esle  birleşik satır (`BE-47 / BE-35`) ilk kimliğe eşlenir (sahte PASS)
  --mutasyon-ts05-allow   DOC-TS-05 sütunu yine "metin|text" geçen ilk sütun (uzun metin / `&1 … (metin)`
                          seçilir, `Mesaj metni` kaçar)
  --mutasyon-ts05-blok    DOC-TS-05 tablo bloğu boş satırda bitmez (ayraçsız ikinci blok sütunu devralır)
  --mutasyon-ts05-baslik  DOC-TS-05 `|---|` öncesi satır başlık sayılmaz (bitişik ikinci tablo devralır)
  --mutasyon-a-elle-not   A sınıfı ELLE satırına map `not:` basılmaz
  --mutasyon-not-fail     `not:` A sınıfı FAIL/WARN satırına da basılır (yalnız ELLE olmalı)
  --mutasyon-be12-metin   BE-12 ELLE metni taranmayan kalıpları adlandırmaz (eski metin)
  --mutasyon-be01-ic-delete  `DELETE itab FROM <literal>` / `… TO …` iç tablo imzası tanınmaz
  --mutasyon-be01-ic-genis   iç tablo imzası her `DELETE x FROM` (DB biçimi de susar — koruma vektörleri)
  --mutasyon-be01-screen  `MODIFY SCREEN FROM wa` dışlaması yok
  --mutasyon-kisaltma     kısaltılmış birleşik yazım (`BE-10a/b`, `BE-22..25`) açılmaz → ilk kimliğe eşlenir
  --mutasyon-blok-devir   verify-report tablo bloğu bitince kip/indeks sıfırlanmaz (sonraki tablo devralır)
  --mutasyon-yabanci-baslik  ID'siz başlık satırı (kendi `|---|`) tanınmaz → önceki tablonun kipi sürer
  --mutasyon-kati-gevsek  başlıksız/ID'siz tabloda da gevşek kimlik okuma (`BE-47 canlı PUT` eşlenir)
  --mutasyon-be01-tire    `DELETE x FROM ls-to` bileşeni `TO` sayılır (DB DELETE iç tablo diye susar)
  --mutasyon-kati-birlesik  ID'siz/başlıksız tabloda birden çok kimlik 'birleşik satır' sayılmaz (satır yok'a düşer)
  --mutasyon-kisa-izleyen   2c: sonek ardından metin/`(` gelse de hane farkına bakılmadan GRUP (`BE-12, 3 dosya` → BE-3)
  --mutasyon-aralik-tavan   aralık tavanı yok (`BE-01..5000` 5000 kimliğe açılır)
  --mutasyon-aralik-grup    1: aralık (`..` `…`) liste gibi değerlendirilir (`BE-9..12 ortak kanıt` → tek kimlik)
  --mutasyon-kisa-kapanis   2a: kapanış süsü/noktalama/hücre sonu grup kanıtı sayılmaz (`` `BE-12,3` `` → tek kimlik)
  --mutasyon-kisa-harf      2b: harfli sonek grup kanıtı sayılmaz (`BE-10a/b ortak kanıt` → tek kimlik)
  --mutasyon-kisa-hane      2c: eşit hane grup sayılmaz (`BE-01,03 ortak kanıt` → tek kimlik)
  --mutasyon-kisa-nokta     `.` ardından sözcük gelse de kapanış (`FE-12 / 2. tur` → FE-2 grubu)
  --mutasyon-kisa-sinir     sonek sınırı `(?![\w])` — `_` sözcük sayılır (`_BE-10a/b_` → tek kimlik)
  UI5 reuse library turu (2026-11-28; her biri bir düzeltmeyi GERİ alır):
  --mutasyon-kutuphane-yok  `src/<ns>/.library` kökü tanınmaz (kütüphane dosyası FE globlarına girmez)
  --mutasyon-kutuphane-ref  iki uçlu aralıkta `.library` varlığı sağ ağaç yerine diskten okunur
  --mutasyon-genel-glob     kapsam satırı genel `**/*` maddelerini de özgül sayar (yine yapısal 0)
  --mutasyon-app-koku       FE-11/50/51 kardeş kökü kütüphanede yine dosyanın dizini
  --mutasyon-messagebundle  FE-11 kütüphanede `messagebundle*.properties` yerine `i18n/` arar
CORE-07: her kipin DÜŞMESİ BEKLENEN vektör kümesi `_BEKLENEN_DUSEN`'de PİNLİDİR ve EŞİTLİKLE
kıyaslanır. Çıkış: 0 taban yeşil · 1 mutasyon BEKLENEN kümeyle düştü · 2 SAPMA · 3
DOGRULANAMADI (çapa tam 1 kez eşleşmedi ya da mutant derlenmedi — "düştü" SAYILMAZ).

Koşum: python tests/fixtures/checklist_check/run.py [--mutasyon-...]   (exit 0 = PASS)
"""
from __future__ import annotations

import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:
        pass

REPO = Path(__file__).resolve().parents[3]
PROG = REPO / "scripts" / "validators" / "checklist_check.py"
RUN_REVIEW = REPO / "scripts" / "validators" / "run_review.py"
MAP = REPO / "playbook" / "checklists" / "checklist-map.yaml"

_GECERLI_KIP = frozenset({"--mutasyon-literal", "--mutasyon-degisen", "--mutasyon-blok",
                          "--mutasyon-c-hukum", "--mutasyon-etiket", "--mutasyon-girintili",
                          "--mutasyon-verify-elle", "--mutasyon-kanitsiz", "--mutasyon-cokme",
                          "--mutasyon-tum-dosya", "--mutasyon-cokme-pass", "--mutasyon-cokme-blok",
                          "--mutasyon-dosya-yok", "--mutasyon-ids", "--mutasyon-izlenmeyen", "--mutasyon-tab",
                          "--mutasyon-fe13-satir1", "--mutasyon-be01-satir1", "--mutasyon-hukum-tum-hucre",
                          "--mutasyon-celiski-pass", "--mutasyon-bagsiz", "--mutasyon-ana-haric-yok",
                          "--mutasyon-ana-capasiz", "--mutasyon-friends", "--mutasyon-deferred",
                          "--mutasyon-pragma", "--mutasyon-bom", "--mutasyon-yapi-satiri",
                          "--mutasyon-birlestirme-yok", "--mutasyon-be50-clear", "--mutasyon-be50-kosullu",
                          "--mutasyon-kardes-disk", "--mutasyon-be50-select", "--mutasyon-be50-select-tumu",
                          "--mutasyon-be50-at", "--mutasyon-be50-ic-data", "--mutasyon-be16-measured",
                          "--mutasyon-be16-rc", "--mutasyon-ids-bos", "--mutasyon-be55-rap",
                          "--mutasyon-be55-yerel", "--mutasyon-be55-bolum", "--mutasyon-be55-bicim",
                          "--mutasyon-be55-ana",
                          "--mutasyon-id-sutun",
                          "--mutasyon-id-bas",
                          "--mutasyon-birlesik-esle",
                          "--mutasyon-ts05-allow",
                          "--mutasyon-ts05-blok",
                          "--mutasyon-ts05-baslik",
                          "--mutasyon-a-elle-not",
                          "--mutasyon-not-fail",
                          "--mutasyon-be12-metin",
                          "--mutasyon-be01-ic-delete",
                          "--mutasyon-be01-ic-genis",
                          "--mutasyon-be01-screen",
                          "--mutasyon-kisaltma",
                          "--mutasyon-blok-devir",
                          "--mutasyon-yabanci-baslik",
                          "--mutasyon-kati-gevsek",
                          "--mutasyon-be01-tire",
                          "--mutasyon-kati-birlesik",
                          "--mutasyon-kisa-izleyen",
                          "--mutasyon-aralik-tavan",
                          "--mutasyon-aralik-grup",
                          "--mutasyon-kisa-kapanis",
                          "--mutasyon-kisa-harf",
                          "--mutasyon-kisa-hane",
                          "--mutasyon-kisa-nokta",
                          "--mutasyon-kisa-sinir",
                          "--mutasyon-kutuphane-yok",
                          "--mutasyon-kutuphane-ref",
                          "--mutasyon-genel-glob",
                          "--mutasyon-app-koku",
                          "--mutasyon-messagebundle"})

_MUT = {
    "--mutasyon-literal": (
        "            else:\n                kod.append(ch)\n                kodsuz.append(\" \")\n"
        "            i += 1\n            continue\n        if ust == \"T\":",
        "            else:\n                kod.append(ch)\n                kodsuz.append(ch)\n"
        "            i += 1\n            continue\n        if ust == \"T\":"),
    "--mutasyon-degisen": (
        "            if dur == \"FAIL\" and not tum and d.degisen is not None",
        "            if False and dur == \"FAIL\" and not tum and d.degisen is not None"),
    "--mutasyon-blok": (
        "    blok = sonuc == \"FAIL\" and madde.get(\"seviye\") == \"blok\"",
        "    blok = False"),
    "--mutasyon-c-hukum": (
        "        sonuc = \"ELLE\"          # ipucu tarayıcısı hüküm vermez",
        "        pass"),
    "--mutasyon-etiket": (
        "        if kesinlik == OLCULMUS:",
        "        if True:"),
    "--mutasyon-girintili": (
        "    return ham.startswith(\"*\") or ham.lstrip().startswith('\"')",
        "    return ham.startswith(\"*\") or ham.startswith('\"')"),
    "--mutasyon-verify-elle": (
        "        if all(x == \"ELLE\" for x in hk):",
        "        if False:"),
    "--mutasyon-kanitsiz": (
        "        if not any(_kanit_mi(x) for x in diger):",
        "        if False:"),
    "--mutasyon-cokme": (
        "        print(f\"[PROGRAM KOŞMADI] {type(e).__name__}: {e}\")\n        return 2",
        "        print(f\"[PROGRAM KOŞMADI] {type(e).__name__}: {e}\")\n        return 1"),
    # ── düzeltme turu (bug-gate 2026-10-18) ──
    "--mutasyon-tum-dosya": (
        'if dur == "FAIL" and not tum and d.degisen',
        'if dur == "FAIL" and d.degisen'),
    "--mutasyon-cokme-pass": (
        '            cokme += 1\n            durumlar.append("ÖLÇÜLEMEDİ")',
        '            cokme += 1\n            durumlar.append("PASS")'),
    "--mutasyon-cokme-blok": (
        '    if cokme_blok:\n',
        '    if False:\n'),
    "--mutasyon-dosya-yok": (
        '    if args.files and hatalar:\n        raise KullanimHatasi',
        '    if False:\n        raise KullanimHatasi'),
    "--mutasyon-ids": (
        '        if bilinmeyen:\n            raise KullanimHatasi',
        '        if False:\n            raise KullanimHatasi'),
    "--mutasyon-izlenmeyen": (
        '    if not sag:\n        gorulen = set(adlar)',
        '    if False:\n        gorulen = set(adlar)'),
    "--mutasyon-tab": (
        '    if s.endswith("\\t"):\n        s = s[:-1]',
        '    if False:\n        s = s[:-1]'),
    "--mutasyon-fe13-satir1": (
        '    no = x.count("\\n", 0, mt.start()) + 1 if mt else None',
        '    no = 1'),
    "--mutasyon-be01-satir1": (
        '        out.append(F(None, f"dosya standart',
        '        out.append(F(1, f"dosya standart'),
    "--mutasyon-hukum-tum-hucre": (
        '        hk = _hukum_tokenlari(hukum)\n',
        '        hk = [t for x in [hukum, *diger] for t in _hukum_tokenlari(x)]\n'),
    "--mutasyon-celiski-pass": (
        'and "FAIL" not in hk:\n            celiski.append',
        'and "PASS" in hk and "FAIL" not in hk:\n            celiski.append'),
    "--mutasyon-bagsiz": (
        '        if "FAIL" in hk and not _FAIL_BAGLI.search(hukum):',
        '        if False:'),
    "--mutasyon-ana-haric-yok": (
        'if not _ANA_SINIF_INCLUDE.search(ad) and',
        'if not False and'),
    "--mutasyon-ana-capasiz": (
        'if not _ANA_SINIF_INCLUDE.search(ad) and',
        'if not re.search(r"\\.(ccimp|ccau|ccdef|ccmac)\\.abap$|locals_(imp|def)|testclasses|macros", ad) and'),
    "--mutasyon-friends": (
        '(?:LOAD|DEFERRED|LOCAL\\s+FRIENDS)',
        '(?:LOAD|DEFERRED)'),
    "--mutasyon-deferred": (
        '        elif _DEF_BAS.match(kod) and not _DEF_DEFERRED.match(kod):',
        '        elif _DEF_BAS.match(kod):'),
    "--mutasyon-pragma": (
        '    return _PRAGMA_ONEK.sub("", " ".join(kl.split()))',
        '    return " ".join(kl.split())'),
    "--mutasyon-bom": (
        '    metin = metin[1:] if metin.startswith(',
        '    metin = metin or metin[1:] if metin.startswith('),
    "--mutasyon-yapi-satiri": (
        '        if (bekleyen is not None and _YAPI_SATIRI.match(kl.lstrip())',
        '        if (False and _YAPI_SATIRI.match(kl.lstrip())'),
    "--mutasyon-birlestirme-yok": (
        '            bekleyen = kalan if bekleyen is None else bekleyen + " " + kalan',
        '            deyim(kalan)'),
    "--mutasyon-be50-clear": (
        '            if not _be50_okumadan_once_sifirlanir(ifs[idx + 1:], ad, baslangic):',
        '            if True:'),
    "--mutasyon-be50-kosullu": (
        '            if not acar and derin == 0:',
        '            if not acar:'),
    "--mutasyon-kardes-disk": (
        '        if self.ref:\n            try:',
        '        if False:\n            try:'),
    # ── B2/B3/Ö1 turu (bug-gate 2026-10-18) ──
    "--mutasyon-be50-select": (
        '                or _BE50_AT_GRUP.match(k) or _select_dongu_acar(k))',
        '                or _BE50_AT_GRUP.match(k))'),
    "--mutasyon-be50-select-tumu": (
        'def _select_dongu_acar(kl: str) -> bool:\n',
        'def _select_dongu_acar(kl: str) -> bool:\n    return bool(re.match(r"^\\s*SELECT\\b", kl, re.I))\n'),
    "--mutasyon-be50-at": (
        '                or _BE50_AT_GRUP.match(k) or _select_dongu_acar(k))',
        '                or _select_dongu_acar(k))'),
    "--mutasyon-be50-ic-data": (
        '            if not _be50_okumadan_once_sifirlanir(ifs[idx + 1:], ad, baslangic):',
        '            if not _be50_okumadan_once_sifirlanir(ifs[idx + 1:], ad, 0):'),
    # DEV_CORE #424: türetilmiş RAP tipi deseni söküldü (eski k_be55 davranışı)
    "--mutasyon-be55-rap": (
        '            for m in re.finditer(r"\\bTYPE\\s+(RESPONSE|TABLE|STRUCTURE)\\s+FOR\\b", kl, re.I):',
        '            for m in re.finditer(r"(?!x)x", kl, re.I):'),
    # PR #427 F2: FAIL ölçülen biçime daraltıldı — her daraltma koşulu ayrı sökülür (koşul başına vektör)
    "--mutasyon-be55-yerel": (
        '            global_ana = bool(re.search(r"\\.clas\\.abap$", d.eslesme_adi or d.rel, re.I))',
        '            global_ana = True'),
    "--mutasyon-be55-ana": (
        're.search(r"\\.clas\\.abap$", d.eslesme_adi or d.rel, re.I)',
        're.search(r"\\.clas\\.abap$", d.rel, re.I)'),
    "--mutasyon-be55-bolum": (
        '                olculen = global_ana and bolum == "IMPORTING" and bicim',
        '                olculen = global_ana and bicim'),
    "--mutasyon-be55-bicim": (
        '                bicim = bool(_BE55_OLCULEN_RX.match(kl, m.start()))',
        '                bicim = True'),
    "--mutasyon-be16-measured": (
        '    if "measured=false" in (r.stdout or ""):',
        '    if False:'),
    "--mutasyon-be16-rc": (
        '    if r.returncode == 0:\n        return []',
        '    if True:\n        return []'),
    # #433/#432/#439/#438 turu (2026-11-15)
    "--mutasyon-id-sutun": (
        '            id_idx = next(i for i, x in enumerate(h) if _ID_SUTUNU.fullmatch(x))',
        '            id_idx = 0'),
    "--mutasyon-id-bas": (
        '    m = _ID_BAS.match(hucre)',
        '    m = re.fullmatch(r"\**`?((?:BE|FE|DOC)-[0-9A-Za-z-]+)`?\**", hucre)'),
    "--mutasyon-birlesik-esle": (
        '    if len(kimlikler) > 1:\n        return None, kimlikler\n',
        ''),
    "--mutasyon-ts05-allow": (
        'if _TS05_KISA_METIN.match(h)), -1)',
        'if re.search(r"metin|text", h, re.I)), -1)'),
    "--mutasyon-ts05-blok": (
        '            sutun = None        # tablo bloğu bitti',
        '            pass                # tablo bloğu bitti'),
    "--mutasyon-ts05-baslik": (
        '        if sutun is None or (sonraki.startswith("|") and _ts05_ayrac(sonraki)):',
        '        if sutun is None:'),
    "--mutasyon-a-elle-not": (
        '            kanit += _not(madde)',
        '            pass'),
    "--mutasyon-not-fail": (
        '        elif sonuc == "ELLE" and sinif == "A":',
        '        elif sinif == "A":'),
    "--mutasyon-be12-metin": (
        '"statik LOOP AT…ENDLOOP içinde SELECT yok · TARANMADI: DO/WHILE, FOR..IN, çağrılan metot, "\n'
        '                           "SELECT…ENDSELECT içi; öbür ATC P1 bulguları `adt_atc_check` ister"',
        '"statik LOOP-içi-SELECT yok; öbür ATC P1 bulguları `adt_atc_check` ister"'),
    "--mutasyon-be01-ic-delete": (
        '                        or _BE01_DELETE_IC.search(kl))',
        '                        or False)'),
    "--mutasyon-be01-ic-genis": (
        r'r"\s+FROM\s+(?:\d+(?![\w-])|[^.]*?(?<!-)\bTO\b)"',
        r'r"\s+FROM\b"'),
    "--mutasyon-be01-screen": (
        '"value", "screen"))',
        '"value"))'),
    # PR #444 bug-gate düzeltmesi (2026-11-15)
    "--mutasyon-kisaltma": (
        "_kisaltma_ac(m.group(1), hucre, m.end())",
        "[]"),
    "--mutasyon-blok-devir": (
        '            kip, huk_idx, id_idx = "kati", 2, 0          # tablo bloğu bitti',
        '            pass                                     # tablo bloğu bitti'),
    "--mutasyon-yabanci-baslik": (
        '        if sonraki.strip().startswith("|") and _rapor_ayrac(sonraki):',
        '        if False:'),
    "--mutasyon-kati-gevsek": (
        '        if kip == "kati":',
        '        if False:'),
    "--mutasyon-be01-tire": (
        "|[^.]*?(?<!-)" + "\\bTO",
        "|[^.]*?" + "\\bTO"),
    # PR #444 re-gate (2026-11-15)
    "--mutasyon-kati-birlesik": (
        "(None, _id_hucresi(h[0])[1])",
        "(None, [])"),
    # PR #444 F3/F4 (lider kuralı) — kural dalı başına bir kip
    "--mutasyon-kisa-izleyen": (
        "    return len(sonek) == len(onceki_no)",
        "    return True"),
    "--mutasyon-kisa-hane": (
        "    return len(sonek) == len(onceki_no)",
        "    return False"),
    "--mutasyon-aralik-grup": (
        'if ayrac in ("..", "…"):',
        "if False:"),
    "--mutasyon-kisa-kapanis": (
        "if _KISA_KAPANIS.match(hucre, son):",
        "if False:"),
    "--mutasyon-kisa-harf": (
        "if not sonek.isdigit():",
        "if False:"),
    "--mutasyon-kisa-nokta": (
        r"|\.(?!\s*[^\W_]))",
        r"|\.)"),
    "--mutasyon-kisa-sinir": (
        r"[A-Za-z])(?![^\W_])",
        r"[A-Za-z])(?![\w])"),
    "--mutasyon-aralik-tavan": (
        "_ARALIK_TAVAN = 200 ",
        "_ARALIK_TAVAN = 10**6 "),
    "--mutasyon-ids-bos": (
        '    if ids is not None and not ids:',
        '    if False:'),
    # UI5 reuse library kaynağı (2026-11-28) — her biri tek düzeltmeyi GERİ alır
    "--mutasyon-kutuphane-yok": (
        '        if d.rel in kut:\n',
        '        if False:\n'),
    "--mutasyon-kutuphane-ref": (
        '    if ref:\n        try:\n            for i in range(0, len(tum), 200):',
        '    if False:\n        try:\n            for i in range(0, len(tum), 200):'),
    "--mutasyon-genel-glob": (
        '    return all(g in ("*", "**/*")',
        '    return False and all(g in ("*", "**/*")'),
    "--mutasyon-app-koku": (
        '    kok = d.ui5_kok or _app_koku(d.rel)',
        '    kok = _app_koku(d.rel)'),
    "--mutasyon-messagebundle": (
        '    if d.ui5_kok:\n        adlar = ("messagebundle.properties"',
        '    if False:\n        adlar = ("messagebundle.properties"'),
}

# Ölçülerek pinlendi (2026-10-18). Her küme NEDEN o vektörleri içerir:
#  literal      : BE-31/N-lit (literaldeki `FROM kna1` kod sanılır) + BE-01/N-lit (`'UPDATE mara SET'`)
#  degisen      : S2 (önceden var olan BE-47 diff kipinde de FAIL olur)
#  blok         : S1 (seed exit 1 → 0) + S4 (BLOK işareti) — run_review vektörü gerçek CLI'yı koşar, düşmez
#  c-hukum      : C1 · C2 (ipucu bulgusu WARN hüküm olur)
#  etiket       : yalnız T8 — mutasyon MESAJ katmanındadır (k_be10b); T3-T5 konum demetini
#                  (`yorum_bantlari`) ölçer, o katman değişmez (ilk tahmin {T3,T4,T5,T8} idi, ölçüm T8)
#  girintili    : T6 (girintili `"` bandı kaçar)
#  verify-elle  : V3 M4
#  kanitsiz     : V6 · V8 (kanıtsız satırlar geçer)
#  cokme        : X5 (enjekte istisna) + X3 (normal kipte ayrıştırılamayan map ValueError'ı da
#                  aynı genel yakalayıcıdan geçer — ölçüldü, beklenen)
# Düzeltme turu (bug-gate 2026-10-18) — mevcut kiplerde ölçülen GENİŞLEME ve nedeni:
#  degisen      : + S8n (önceden var m.Table indirimsiz FAIL olur)
#  blok         : + S6 · S9 · R6 (yeni vektörler blok BE-10b'nin exit 1'ini de doğrular)
#  girintili    : + T10 · T11 · T13 · T14 (yeni T vektörleri girintili `"` yorum kullanır)
# Yeni kipler: düşen küme = o düzeltmenin P vektörü (+ aynı çıkışı ölçen komşu):
#  tum-dosya S9 · cokme-pass X10 X11 · cokme-blok X10 · dosya-yok X7 · ids X8 · izlenmeyen S6 S7 (girdi 0
#  dosya) · tab S10 S11 · fe13-satir1 S8 S8n (eski tablo da 1. satıra iner) · be01-satir1 S8b ·
#  hukum-tum-hucre V10 V11 · celiski-pass V13 V14 V15 · bagsiz V16 · ana-haric-yok R7 · ana-capasiz R6 ·
#  friends T11 · deferred T11 T14 (LOCAL FRIENDS aynı istisna regex'inde) · pragma T10 · bom T12 ·
#  yapi-satiri T15 S1 S4 (tohum sınıfında BE-47'li bozuk şablon satırı var) · birlestirme-yok T10 T13 ·
#  be50-clear BE-50/N-clear BE-50/N-atama · be50-kosullu BE-50/P-kosullu · kardes-disk S12
# B2/B3/Ö1 turu (bug-gate 2026-10-18) — ölçülen GENİŞLEME ve nedeni:
#  be50-clear   : + BE-50/N-select · N-at · N-icdata (üçü de üst düzey CLEAR'la PASS; mutasyon her
#                  VALUE'yu uyarır → üç negatif de WARN olur)
#  be50-kosullu : + BE-50/P-select · P-at · P-icdata (üçü de CLEAR'ı derinlik>0'da tutar; mutasyon
#                  derinliği yok sayar → CLEAR sıfırlama sayılır, PASS'a düşer)
# Yeni kipler (her biri tek düzeltmeyi geri alır; düşen küme o düzeltmenin vektörü):
#  be50-select P-select · be50-select-tumu N-select (vektör döngü AÇMAYAN üç biçimi taşır: SINGLE ·
#  INTO TABLE · COUNT(*)) · be50-at P-at · be50-ic-data P-icdata · be16-measured B4 ·
#  be16-rc B6 · ids-bos X8b
_BEKLENEN_DUSEN = {
    "--mutasyon-literal": {"BE-31/N-lit", "BE-01/N-lit"},
    "--mutasyon-degisen": {"S2", "S8n"},
    "--mutasyon-blok": {"S1", "S4", "S6", "S9", "R6"},
    "--mutasyon-c-hukum": {"C1", "C2"},
    "--mutasyon-etiket": {"T8"},
    "--mutasyon-girintili": {"T6", "T10", "T11", "T13", "T14"},
    "--mutasyon-verify-elle": {"V3", "M4"},
    "--mutasyon-kanitsiz": {"V6", "V8"},
    "--mutasyon-cokme": {"X3", "X5"},
    "--mutasyon-tum-dosya": {"S9"},
    "--mutasyon-cokme-pass": {"X10", "X11"},
    "--mutasyon-cokme-blok": {"X10"},
    "--mutasyon-dosya-yok": {"X7"},
    "--mutasyon-ids": {"X8"},
    "--mutasyon-izlenmeyen": {"S6", "S7"},
    "--mutasyon-tab": {"S10", "S11"},
    "--mutasyon-fe13-satir1": {"S8", "S8n"},
    "--mutasyon-be01-satir1": {"S8b"},
    "--mutasyon-hukum-tum-hucre": {"V10", "V11"},
    "--mutasyon-celiski-pass": {"V13", "V14", "V15"},
    "--mutasyon-bagsiz": {"V16"},
    "--mutasyon-ana-haric-yok": {"R7"},
    "--mutasyon-ana-capasiz": {"R6"},
    "--mutasyon-friends": {"T11"},
    "--mutasyon-deferred": {"T11", "T14"},
    "--mutasyon-pragma": {"T10"},
    "--mutasyon-bom": {"T12"},
    "--mutasyon-yapi-satiri": {"T15", "S1", "S4"},
    "--mutasyon-birlestirme-yok": {"T10", "T13"},
    "--mutasyon-be50-clear": {"BE-50/N-clear", "BE-50/N-atama", "BE-50/N-select", "BE-50/N-at", "BE-50/N-icdata"},
    "--mutasyon-be50-kosullu": {"BE-50/P-kosullu", "BE-50/P-select", "BE-50/P-at", "BE-50/P-icdata"},
    "--mutasyon-kardes-disk": {"S12"},
    "--mutasyon-be50-select": {"BE-50/P-select"},
    "--mutasyon-be50-select-tumu": {"BE-50/N-select"},
    "--mutasyon-be50-at": {"BE-50/P-at"},
    "--mutasyon-be50-ic-data": {"BE-50/P-icdata"},
    "--mutasyon-be16-measured": {"B4"},
    "--mutasyon-be16-rc": {"B6"},
    "--mutasyon-ids-bos": {"X8b"},
    "--mutasyon-be55-rap": {"BE-55/P-response", "BE-55/W-tablefor", "BE-55/W-early", "BE-55/W-mapped",
                            "BE-55/W-changing", "BE-55/W-yerel", "BE-55/W-intf", "R8"},
    "--mutasyon-be55-yerel": {"BE-55/W-yerel", "BE-55/W-intf", "R8"},
    "--mutasyon-be55-bolum": {"BE-55/W-changing"},
    "--mutasyon-be55-ana": {"R8"},
    "--mutasyon-be55-bicim": {"BE-55/W-tablefor", "BE-55/W-early", "BE-55/W-mapped"},
    # #433/#432/#439/#438 turu (2026-11-15) — ÖLÇÜMLE pinlenecek (ilk değer = ilan edilen beklenti)
    "--mutasyon-id-sutun": {"V18"},
    "--mutasyon-id-bas": {"M5", "V17", "V21a", "V21b", "V21c", "V21d", "V21e", "V21f", "V21g", "V21h", "V21i", "V22",
                          "V27", "V29a", "V29b", "V29c", "V29d", "V30a", "V30b",
        "V31a/id", "V31a/madde", "V31a/basliksiz", "V31b/id", "V31b/madde", "V31b/basliksiz", "V31c/id", "V31c/madde", "V31c/basliksiz", "V31d/id", "V31d/madde", "V31d/basliksiz", "V31e/id", "V31e/madde", "V31e/basliksiz", "V31f/id", "V31f/madde", "V31f/basliksiz", "V31g/id", "V31g/madde", "V31g/basliksiz", "V31h/id", "V31h/madde", "V31h/basliksiz", "V31i/id", "V31i/madde", "V31i/basliksiz", "V31j/id", "V31j/madde", "V31j/basliksiz", "V32a", "V32b", "V32c", "V32d", "V32e", "V32f", "V32g", "V33a/id", "V33b/id", "V33c/id", "V33d/id", "V33e/id", "V33f/id"},   # PR #444: tam eşleşme açıklamalı/kısaltılmış hücreyi tanımaz
    "--mutasyon-birlesik-esle": {"V19", "V20", "V21a", "V21b", "V21c", "V21d", "V21e", "V21f", "V22", "V29d", "V30a", "V30b",
        "V31a/id", "V31b/id", "V31c/id", "V31d/id", "V31e/id", "V31f/id", "V31g/id", "V31h/id", "V31i/id", "V31j/id", "V32a", "V32b", "V32c", "V32d", "V32e", "V32f", "V32g"},   # PR #444: kısaltma açılsa da ilk kimliğe eşlenir
    "--mutasyon-ts05-allow": {"DOC-TS-05/N-uzun", "DOC-TS-05/N-degisken", "DOC-TS-05/P-mesajmetni"},
    "--mutasyon-ts05-blok": {"DOC-TS-05/N-bloksuz"},
    "--mutasyon-ts05-baslik": {"DOC-TS-05/N-bitisik"},
    "--mutasyon-a-elle-not": {"Y1", "Y3"},
    "--mutasyon-not-fail": {"Y4"},
    "--mutasyon-be12-metin": {"Y2"},
    "--mutasyon-be01-ic-delete": {"BE-01/N-dellit", "BE-01/N-delto"},
    "--mutasyon-be01-ic-genis": {"BE-01/P-delwa", "BE-01/P-deltab", "BE-01/P-delparam", "BE-01/P-deltire"},
    "--mutasyon-be01-screen": {"BE-01/N-screen"},
    "--mutasyon-kisaltma": {"V21a", "V21b", "V21c", "V21d", "V21e", "V21f", "V22", "V27", "V29d", "V30a", "V30b",
        "V31a/id", "V31a/madde", "V31a/basliksiz", "V31b/id", "V31b/madde", "V31b/basliksiz", "V31c/id", "V31c/madde", "V31c/basliksiz", "V31d/id", "V31d/madde", "V31d/basliksiz", "V31e/id", "V31e/madde", "V31e/basliksiz", "V31f/id", "V31f/madde", "V31f/basliksiz", "V31g/id", "V31g/madde", "V31g/basliksiz", "V31h/id", "V31h/madde", "V31h/basliksiz", "V31i/id", "V31i/madde", "V31i/basliksiz", "V31j/id", "V31j/madde", "V31j/basliksiz", "V32a", "V32b", "V32c", "V32d", "V32e", "V32f", "V32g"},
    "--mutasyon-blok-devir": {"V25"},
    "--mutasyon-yabanci-baslik": {"V24"},
    "--mutasyon-kati-gevsek": {"V23", "V24", "V25", "V28",
        "V33a/madde", "V33a/basliksiz", "V33b/madde", "V33b/basliksiz", "V33c/madde", "V33c/basliksiz", "V33d/madde", "V33d/basliksiz", "V33e/madde", "V33e/basliksiz", "V33f/madde", "V33f/basliksiz"},   # yan tablo satırı gevşek okunur → hükümsüz
    "--mutasyon-be01-tire": {"BE-01/P-deltire"},
    "--mutasyon-kati-birlesik": {"V27", "V27b",
        "V31a/madde", "V31a/basliksiz", "V31b/madde", "V31b/basliksiz", "V31c/madde", "V31c/basliksiz", "V31d/madde", "V31d/basliksiz", "V31e/madde", "V31e/basliksiz", "V31f/madde", "V31f/basliksiz", "V31g/madde", "V31g/basliksiz", "V31h/madde", "V31h/basliksiz", "V31i/madde", "V31i/basliksiz", "V31j/madde", "V31j/basliksiz"},
    "--mutasyon-kisa-izleyen": {"V29a", "V29b", "V29c", "V33a/id", "V33a/madde", "V33a/basliksiz", "V33b/id", "V33b/madde", "V33b/basliksiz", "V33c/id", "V33c/madde", "V33c/basliksiz", "V33d/id", "V33d/madde", "V33d/basliksiz", "V33e/id", "V33e/madde", "V33e/basliksiz", "V33f/id", "V33f/madde", "V33f/basliksiz"},   # F4 sahte RED
    "--mutasyon-aralik-tavan": {"V30a"},
    "--mutasyon-aralik-grup": {"V32a"},
    "--mutasyon-kisa-kapanis": {"V32b", "V32c", "V32d", "V32e"},
    "--mutasyon-kisa-harf": {"V31d/id", "V31d/madde", "V31d/basliksiz"},
    "--mutasyon-kisa-hane": {"V31i/id", "V31i/madde", "V31i/basliksiz", "V31j/id", "V31j/madde", "V31j/basliksiz", "V32g"},
    "--mutasyon-kisa-nokta": {"V29c", "V33f/id", "V33f/madde", "V33f/basliksiz"},
    "--mutasyon-kisa-sinir": {"V32e", "V32f"},
    # UI5 reuse library (2026-11-28) — ilan edilen beklenti, ölçümle doğrulandı
    #  kutuphane-yok: tanıma kalkar → kütüphane JS/fragment'ı hiçbir FE globuna girmez (L1 L4-L7b)
    #  (`src/` şartı paylaşılan `utils/ui5_kutuphane.py`'dadır → kipi `ui5_kutuphane` fixture'ında: --mutasyon-src)
    #  kutuphane-ref: iki uçlu aralıkta disk okunur → ağaçta olan sayılmaz, diskte olan sayılır (L7 L7b)
    #  genel-glob   : `**/*` maddeleri özgül sayılır → kapsam satırı yine 0 (L8)
    #  app-koku     : kardeş kökü yine dosyanın dizini → messagebundle/addValidator görünmez (L4 L5 L6)
    #  messagebundle: kütüphanede yine `i18n/` aranır → UYGULANMAZ (L4 L5)
    "--mutasyon-kutuphane-yok": {"L1", "L4", "L5", "L6", "L7", "L7b"},
    "--mutasyon-kutuphane-ref": {"L7", "L7b"},
    "--mutasyon-genel-glob": {"L8"},
    "--mutasyon-app-koku": {"L4", "L5", "L6"},
    "--mutasyon-messagebundle": {"L4", "L5"},
}

SONUC: list[tuple[str, bool, str]] = []
ATLA: list[tuple[str, str]] = []


def kontrol(ad: str, ok: bool, detay: str = "") -> None:
    SONUC.append((ad, ok, detay))


def yukle(kaynak: str) -> types.ModuleType:
    """Kaynak METNİNİ gerçek `__file__` ile exec et (dataclass için modül sys.modules'ta olmalı)."""
    ad = "_checklist_check_fx"
    m = types.ModuleType(ad)
    m.__file__ = str(PROG)
    sys.modules[ad] = m
    exec(compile(kaynak, str(PROG), "exec"), m.__dict__)
    return m


def kos(G, argv: list[str]) -> tuple[int, str]:
    rc, out, _err = kos3(G, argv)
    return rc, out


def kos3(G, argv: list[str]) -> tuple[int, str, str]:
    tampon, hata = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(tampon), contextlib.redirect_stderr(hata):
        rc = G.main(argv)
    return rc, tampon.getvalue(), hata.getvalue()


def tablo(cikti: str) -> dict[str, str]:
    out = {}
    for s in cikti.splitlines():
        if s.startswith("| ") and not s.startswith("| ID ") and not s.startswith("|---"):
            h = [x.strip() for x in re.split(r"(?<!\\)\|", s.strip().strip("|"))]
            if len(h) >= 4:
                out[h[0]] = h[2] + " ¦ " + h[3]
    return out


# ═══════════════════════════════════════════════════════════════ A vektörleri ══
# (ad, madde_id, {rel: içerik}, hedef_rel, beklenen_sonuç_kümesi[, eski_metin])
CLS = "p/classes/zcl_t.clas.abap"
PRG = "p/programs/zab_p_t.prog.abap"
LOCIMP = "p/classes/zcl_t.clas.locals_imp.abap"   # PR #427 F2: yerel sınıf kaynağı
INTF = "p/interfaces/zif_t.intf.abap"             # PR #427 F2: arayüz kaynağı
BE55_NEG = (
    "CLASS lhc_x DEFINITION INHERITING FROM cl_abap_behavior_handler.\n"
    "  PRIVATE SECTION.\n"
    "    METHODS get_instance_features FOR INSTANCE FEATURES\n"
    "      IMPORTING keys REQUEST requested_features FOR zi_x RESULT result.\n"
    "    METHODS create FOR MODIFY IMPORTING entities FOR CREATE zi_x.\n"
    "    METHODS read FOR READ IMPORTING keys FOR READ zi_x RESULT result.\n"
    "    METHODS setstatus FOR MODIFY IMPORTING keys FOR ACTION zi_x~setstatus RESULT result.\n"
    "    METHODS validate FOR VALIDATE ON SAVE IMPORTING keys FOR zi_x~validate.\n"
    "    METHODS lock FOR LOCK IMPORTING keys FOR LOCK zi_x.\n"
    "    METHODS get_global_authorizations FOR GLOBAL AUTHORIZATION\n"
    "      IMPORTING REQUEST requested_authorizations FOR zi_x RESULT result.\n"
    "    METHODS on_evt FOR EVENT changed OF lcl_y IMPORTING sender.\n"
    "    METHODS t1 FOR TESTING RAISING cx_static_check.\n"
    "    METHODS g1 IMPORTING it TYPE table.\n"
    "    METHODS g2 IMPORTING it TYPE INDEX TABLE.\n"
    "    CLASS-DATA gs_failed TYPE RESPONSE FOR FAILED EARLY zi_x.\n"
    "    TYPES ty_k TYPE TABLE FOR CREATE zi_x.\n"
    "    TYPES ty_s TYPE STRUCTURE FOR CREATE zi_x.\n"
    "    DATA ms_rep TYPE RESPONSE FOR REPORTED EARLY zi_x.\n"
    "    \" METHODS cm IMPORTING x TYPE TABLE FOR CREATE zi_x.\n"
    "ENDCLASS.\n"
    "CLASS lsc_x DEFINITION INHERITING FROM cl_abap_behavior_saver.\n"
    "  PROTECTED SECTION.\n"
    "    METHODS save_modified REDEFINITION.\n"
    "ENDCLASS.\n")
CDS = "p/cds/zi_t.cds"
BDF = "p/behaviors/zi_t.bdef"
VIEW = "a/webapp/view/Main.view.xml"
JS = "a/webapp/controller/Main.controller.js"
XMLNS = ('<mvc:View xmlns:mvc="sap.ui.core.mvc" xmlns="sap.m" xmlns:core="sap.ui.core" '
         'xmlns:f="sap.ui.layout.form">\n')

SINIF_ARA = ("CLASS zcl_t DEFINITION PUBLIC.\n  PUBLIC SECTION.\n    METHODS m1.\n    METHODS m2.\nENDCLASS.\n"
             "CLASS zcl_t IMPLEMENTATION.\n  METHOD m1.\n  ENDMETHOD.\n{ARA}  METHOD m2.\n    \" gövde yorumu serbest\n"
             "  ENDMETHOD.\nENDCLASS.\n")
TS_MESAJ = "## Mesajlar\n\n| No | Metin |\n|---|---|\n| 001 | {M} |\n"
# #432 (DOC-TS-05 tablo bloğu): 7 sütunlu şemaya yakın kısa metin tablosu + üç komşu tablo biçimi
UZUN81 = "Bu kısa metin gerçekten çok uzun ve T100 alanına sığmaz, yetmiş üç karakteri aşar"   # 81 kr
UZUN_ACIK = ("Bu mesaj, istenen kaydın veri tabanında bulunamadığını bildirir. Kullanıcı girdiği anahtarı "
             "kontrol etmeli, gerekirse yetkili kullanıcıya başvurmalıdır; SE91 uzun metni")      # > 73
TS5_KISA = ("## 10.1 Mesaj Sınıfı Tanımları\n\n| Mesaj Sınıfı | No | Tip | Kısa metin | Üretim noktası |\n"
            "|---|---|---|---|---|\n| ZSD001_MSG | 001 | E | {M} | `ZCL_A->run( )` |\n")
TS5_UZUN = ("\n## 10.2 Mesaj uzun metinleri (SE91)\n\n| Mesaj Sınıfı | No | Tip | Uzun metin (SE91) | Üretim noktası |\n"
            "|---|---|---|---|---|\n| ZSD001_MSG | 001 | E | " + UZUN_ACIK + " | `ZCL_A->run( )` |\n")
# &1 açıklama tablosu: kısa metin sütunu YOK; 4. hücre (öncekinin kısa metin indeksi 3) uzun
TS5_DEGISKEN = ("| Mesaj | Üretici | &1 TR (alan adı) | &1 EN |\n|---|---|---|---|\n"
                "| 001 | ZCL_A | alan adları listesi | " + UZUN_ACIK + " |\n")
# ayraç satırı OLMAYAN iki blok (yalnız boş satır ayırır) — ikincinin başlığı kısa metin sunmaz
TS5_BLOKSUZ = ("## Mesajlar\n\n| No | Metin |\n| 001 | Kayıt &1 bulunamadı |\n\n"
               "| No | Değişken açıklaması |\n| 001 | " + UZUN_ACIK + " |\n")
# başlıkta "metin" geçen ama kısa metin OLMAYAN sütunlar (`&1 açıklaması (metin)`; eski arama bunu seçerdi)
TS5_ACIKLAMA = ("## Mesaj değişkenleri\n\n| No | Tip | &1 açıklaması (metin) | &2 açıklaması (metin) |\n|---|---|---|---|\n"
                "| 001 | E | " + UZUN_ACIK + " | kısa |\n")
TS5_KANONIK = ("## 10.1 Mesaj envanteri\n\n| Mesaj Sınıfı | No | Tip | Metin (birebir, ≤73 karakter) | `&1..&4` anlamı "
               "| Üretim noktası (sınıf/metot) | Kullanıcı aksiyonu |\n|---|---|---|---|---|---|---|\n"
               "| ZSD001_MSG | 001 | E | " + UZUN81 + " | &1 = malzeme | `ZCL_A->run( )` | girdiyi düzelt |\n")
# önce kısa metin sütunsuz tablo, SONRA gerçek kısa metin tablosu: ikinci tablo -1'i devralmamalı (eski FN)
TS5_IKINCI = ("## Mesajlar\n\n| Mesaj | &1 anlamı |\n|---|---|\n| 001 | malzeme |\n\n"
              "| No | Metin |\n|---|---|\n| 001 | Kayıt & bulunamadı |\n")
BDEF_SIL = ("managed implementation in class zbp_t unique;\ndefine behavior for ZI_T alias Kalem\n{\n"
            "  delete;\n  validation valSil on save { delete; }\n}\n")
IMP_SIL = ("CLASS lhc DEFINITION INHERITING FROM cl_abap_behavior_handler.\n  PRIVATE SECTION.\n"
           "    METHODS valsil FOR VALIDATE ON SAVE IMPORTING keys FOR Kalem~valSil.\nENDCLASS.\n"
           "CLASS lhc IMPLEMENTATION.\n  METHOD valsil.\n"
           "    READ ENTITIES OF zi_t IN LOCAL MODE ENTITY {ENT} ALL FIELDS WITH CORRESPONDING #( keys ) RESULT DATA(r).\n"
           "  ENDMETHOD.\nENDCLASS.\n")

VEKTORLER = [
    ("BE-01/P", "BE-01", {CLS: "    UPDATE mara SET matkl = 'X' WHERE matnr = lv_m.\n"}, CLS, {"FAIL"}),
    ("BE-01/N", "BE-01", {CLS: "    UPDATE ztab SET f = 1 WHERE k = 2.\n"}, CLS, {"PASS"}),
    ("BE-01/N-lit", "BE-01", {CLS: "    lv_sql = 'UPDATE mara SET matkl = 1'.\n"}, CLS, {"PASS"}),
    # #438 DARALT: yalnız kesin iç tablo imzaları susar (sayısal literal · `TO`) + `MODIFY SCREEN`
    ("BE-01/N-dellit", "BE-01", {CLS: "    DELETE items FROM 2.\n"}, CLS, {"PASS"}),
    ("BE-01/N-delto", "BE-01", {CLS: "    DELETE result FROM cut_from TO cut_to.\n"}, CLS, {"PASS"}),
    ("BE-01/N-screen", "BE-01", {CLS: "    MODIFY SCREEN FROM ls_screen.\n"}, CLS, {"PASS"}),
    # koruma yönü: DB biçimleri WARN'da KALIR (daraltma bunları susturmamalı)
    ("BE-01/P-delwa", "BE-01", {CLS: "    DELETE mara FROM ls_mara.\n"}, CLS, {"WARN"}),
    ("BE-01/P-deltab", "BE-01", {CLS: "    DELETE mara FROM TABLE lt_mara.\n"}, CLS, {"WARN"}),
    ("BE-01/P-modwa", "BE-01", {CLS: "    MODIFY mara FROM ls_mara.\n"}, CLS, {"WARN"}),
    # bilinen sınır (bilerek): parametre/inline ad tanıma YOK → `DELETE <param> FROM <ad>` WARN kalır
    ("BE-01/P-delparam", "BE-01", {CLS: "    DELETE items FROM cut_from.\n"}, CLS, {"WARN"}),
    ("BE-01/P-deltire", "BE-01", {CLS: "    DELETE mara FROM ls_sel-to.\n"}, CLS, {"WARN"}),
    ("BE-03/P", "BE-03", {CLS: "    SELECT SINGLE * FROM afko INTO @DATA(ls) WHERE aufnr = @lv.\n"}, CLS, {"WARN"}),
    ("BE-03/N", "BE-03", {CLS: "    SELECT SINGLE * FROM zafko INTO @DATA(ls) WHERE aufnr = @lv.\n"}, CLS, {"PASS"}),
    ("BE-04/P", "BE-04", {CLS: "    lv_payload = 'x'.\n    WRITE lv_tutar TO lv_metin.\n"}, CLS, {"FAIL"}),
    ("BE-04/N", "BE-04", {CLS: "    lv_payload = 'x'.\n    lv_metin = |{ lv_tutar }|.\n"}, CLS, {"PASS"}),
    ("BE-05/P", "BE-05", {CDS: "define view entity ZI_T as select from ztab {\n  key cast( f as '/ABC/DTEL' ) as F\n}\n"}, CDS, {"FAIL"}),
    ("BE-05/N", "BE-05", {CDS: "define view entity ZI_T as select from ztab {\n  key cast( f as /abc/dtel ) as F\n}\n"}, CDS, {"PASS"}),
    ("BE-10a/P", "BE-10a", {CLS: "CLASS zcl_t DEFINITION PUBLIC.\n  PUBLIC SECTION.\n    METHODS m IMPORTING iv_x TYPE c LENGTH 10.\nENDCLASS.\n"}, CLS, {"FAIL"}),
    ("BE-10a/N", "BE-10a", {CLS: "CLASS zcl_t DEFINITION PUBLIC.\n  PUBLIC SECTION.\n    METHODS m IMPORTING iv_x TYPE string.\nENDCLASS.\n"}, CLS, {"PASS"}),
    ("BE-10b/P", "BE-10b", {CLS: SINIF_ARA.replace("{ARA}", "* metotlar arası\n")}, CLS, {"FAIL"}),
    ("BE-10b/N", "BE-10b", {CLS: SINIF_ARA.replace("{ARA}", "")}, CLS, {"PASS"}),
    ("BE-11/P", "BE-11", {BDF: "managed;\ndefine behavior for ZI_T\n{\n  field ( readonly ) created_by;\n}\n"}, BDF, {"WARN"}),
    ("BE-11/N", "BE-11", {BDF: "managed;\ndefine behavior for ZI_T\n{\n  field ( readonly ) created_by;\n  determination setAdmin on save { create; }\n}\n"}, BDF, {"PASS"}),
    ("BE-12/P", "BE-12", {CLS: "    LOOP AT lt_a INTO DATA(ls_a).\n      SELECT SINGLE f FROM ztab INTO @DATA(lv) WHERE k = @ls_a-k.\n    ENDLOOP.\n"}, CLS, {"FAIL"}),
    ("BE-12/N", "BE-12", {CLS: "    SELECT f FROM ztab INTO TABLE @DATA(lt).\n    LOOP AT lt INTO DATA(ls).\n    ENDLOOP.\n"}, CLS, {"ELLE"}),
    # #439: DO/WHILE tarayıcısı BİLEREK yok (meşru sınırlı yoklama döngüsü FP yığar) → ELLE, FAIL değil
    ("BE-12/N-do", "BE-12", {CLS: "    DO 5 TIMES.\n      SELECT SINGLE f FROM ztab INTO @DATA(lv) WHERE k = @lv_k.\n"
                                  "      IF sy-subrc = 0.\n        EXIT.\n      ENDIF.\n    ENDDO.\n"}, CLS, {"ELLE"}),
    ("BE-26/P", "BE-26", {"p/classes/zbp_t.clas.locals_imp.abap": "    COMMIT WORK.\n"}, "p/classes/zbp_t.clas.locals_imp.abap", {"FAIL"}),
    ("BE-26/N", "BE-26", {"p/classes/zbp_t.clas.locals_imp.abap": "    lv = 1.\n"}, "p/classes/zbp_t.clas.locals_imp.abap", {"PASS"}),
    ("BE-28/P", "BE-28", {CLS: "  METHOD m BY DATABASE PROCEDURE FOR HDB LANGUAGE SQLSCRIPT.\n    -- açıklama\n    et = select * from ztab;\n  ENDMETHOD.\n"}, CLS, {"FAIL"}),
    ("BE-28/N", "BE-28", {CLS: "  METHOD m BY DATABASE PROCEDURE FOR HDB LANGUAGE SQLSCRIPT.\n    -- aciklama\n    et = select * from ztab;\n  ENDMETHOD.\n"}, CLS, {"ELLE"}),
    ("BE-30/P", "BE-30", {CLS: "    go_grid->set_table_for_first_display( EXPORTING is_layout = ls_l it_outtab = gt_d ).\n"}, CLS, {"FAIL"}),
    ("BE-30/N", "BE-30", {CLS: "    go_grid->set_table_for_first_display( EXPORTING is_layout = ls_l CHANGING it_outtab = gt_d ).\n"}, CLS, {"PASS"}),
    ("BE-31/P", "BE-31", {CLS: "    SELECT SINGLE name1 FROM kna1 INTO @DATA(lv) WHERE kunnr = @lv_k.\n"}, CLS, {"FAIL"}),
    ("BE-31/N", "BE-31", {CLS: "    SELECT SINGLE CustomerName FROM i_customer INTO @DATA(lv) WHERE Customer = @lv_k.\n"}, CLS, {"PASS"}),
    ("BE-31/N-lit", "BE-31", {CLS: "    lv_sql = 'SELECT name1 FROM kna1'.\n"}, CLS, {"PASS"}),
    ("BE-33/P", "BE-33", {CDS: "define view entity ZI_U as select from za { key a as K }\nunion select from zb { key b as K }\n"}, CDS, {"FAIL"}),
    ("BE-33/N", "BE-33", {CDS: "@Metadata.ignorePropagatedAnnotations: true\ndefine view entity ZI_U as select from za { key a as K }\nunion select from zb { key b as K }\n"}, CDS, {"PASS"}),
    ("BE-34/P", "BE-34", {CLS: "    DATA ls_ext TYPE bape_vbak.\n    ls_ext-zz1_f = 'X'.\n"}, CLS, {"FAIL"}),
    ("BE-34/N", "BE-34", {CLS: "* bape_vbak eski yol\n    ls_x-zz1_f = 'X'.\n"}, CLS, {"UYGULANMAZ"}),
    ("BE-35/P", "BE-35", {CLS: "    DATA lv TYPE char50.\n"}, CLS, {"WARN"}),
    ("BE-35/N", "BE-35", {CLS: "    DATA lv TYPE char40.\n"}, CLS, {"PASS"}),
    ("BE-36/P", "BE-36", {CLS: "    lv_r = lv_s+0( strlen( lv_s ) - 1 ).\n"}, CLS, {"FAIL"}),
    ("BE-36/N", "BE-36", {CLS: "    lv_r = lv_s+0(3).\n"}, CLS, {"PASS"}),
    ("BE-37/P", "BE-37", {CLS: "    DATA ls TYPE bape_sdsalesdoc.\n    ls-valuepart1 = lv.\n"}, CLS, {"FAIL"}),
    ("BE-37/N", "BE-37", {CLS: "    DATA ls TYPE bape_sdsalesdoc.\n    cl_cfd_bapi_mapping=>x( ).\n"}, CLS, {"PASS"}),
    ("BE-38/P", "BE-38", {CDS: "@AbapCatalog.sqlViewName: 'ZVT'\ndefine view ZI_K as select from ztab {\n  key f\n} where f in ('A', 'B')\n"}, CDS, {"FAIL"}),
    ("BE-38/N", "BE-38", {CDS: "@AbapCatalog.sqlViewName: 'ZVT'\ndefine view ZI_K as select from ztab {\n  key f\n} where f = 'A' or f = 'B'\n"}, CDS, {"PASS"}),
    ("BE-40/P", "BE-40", {CLS: "    SELECT * FROM zi_tf( p_client = @sy-mandt ) INTO TABLE @DATA(lt).\n"}, CLS, {"FAIL"}),
    ("BE-40/N", "BE-40", {CLS: "    SELECT * FROM zi_tf( p_datum = @sy-datum ) INTO TABLE @DATA(lt).\n"}, CLS, {"PASS"}),
    ("BE-41/P", "BE-41", {PRG: "  PERFORM yaz USING |{ lv_a }-{ lv_b }|.\n"}, PRG, {"FAIL"}),
    ("BE-41/N", "BE-41", {PRG: "  PERFORM yaz USING lv_metin.\n"}, PRG, {"PASS"}),
    ("BE-47/P", "BE-47", {CLS: "    lv = |{ lv_a }|{ lv_b }|.\n"}, CLS, {"FAIL"}),
    ("BE-47/N", "BE-47", {CLS: "    lv = |{ lv_a }\\|{ lv_b }|.\n"}, CLS, {"PASS"}),
    ("BE-48/P", "BE-48", {CLS: "    METHODS m EXPORTING ev TYPE i IMPORTING iv TYPE i.\n"}, CLS, {"FAIL"}),
    ("BE-48/N", "BE-48", {CLS: "    METHODS m IMPORTING iv TYPE i EXPORTING ev TYPE i.\n"}, CLS, {"PASS"}),
    ("BE-49/P", "BE-49", {"q/programs/zab_p_main.prog.abap": "REPORT zab_p_main.\n",
                          "q/programs/zab_i_mn_f01.prog.abap": "FORM x.\nENDFORM.\n"}, "q/programs/zab_i_mn_f01.prog.abap", {"FAIL"}),
    ("BE-49/N", "BE-49", {"q/programs/zab_p_main.prog.abap": "REPORT zab_p_main.\n",
                          "q/programs/zab_i_main_f01.prog.abap": "FORM x.\nENDFORM.\n"}, "q/programs/zab_i_main_f01.prog.abap", {"PASS"}),
    ("BE-50/P", "BE-50", {CLS: "    LOOP AT lt INTO ls.\n      DATA lv_n TYPE i VALUE 0.\n      lv_n = lv_n + 1.\n    ENDLOOP.\n"}, CLS, {"WARN"}),
    ("BE-50/N", "BE-50", {CLS: "    DATA lv_n TYPE i VALUE 0.\n    LOOP AT lt INTO ls.\n      lv_n = lv_n + 1.\n    ENDLOOP.\n"}, CLS, {"PASS"}),
    # BE-50 korpus FP'si (2026-10-18): VALUE'lu bayrak aynı turda okunmadan ÖNCE zincirli CLEAR ile sıfırlanıyor → PASS
    ("BE-50/N-clear", "BE-50", {CLS: "    LOOP AT lt INTO ls.\n      DATA lv_a TYPE abap_bool VALUE abap_false.\n"
                                     "      DATA lv_b TYPE abap_bool VALUE abap_false.\n      CLEAR: lv_a, lv_b.\n"
                                     "      IF ls-k = 1.\n        lv_a = abap_true.\n      ENDIF.\n      lv_c = lv_a.\n    ENDLOOP.\n"},
     CLS, {"PASS"}),
    ("BE-50/N-atama", "BE-50", {CLS: "    LOOP AT lt INTO ls.\n      DATA lv_a TYPE i VALUE 0.\n      lv_a = ls-k.\n"
                                     "      lv_c = lv_a.\n    ENDLOOP.\n"}, CLS, {"PASS"}),
    # okuma CLEAR'dan ÖNCE · CLEAR yalnız IF içinde (her turda koşmaz) → WARN kalır
    ("BE-50/P-oku", "BE-50", {CLS: "    LOOP AT lt INTO ls.\n      DATA lv_a TYPE abap_bool VALUE abap_false.\n"
                                   "      IF lv_a = abap_true.\n        lv_c = 1.\n      ENDIF.\n      CLEAR lv_a.\n    ENDLOOP.\n"},
     CLS, {"WARN"}),
    ("BE-50/P-kosullu", "BE-50", {CLS: "    LOOP AT lt INTO ls.\n      DATA lv_a TYPE abap_bool VALUE abap_false.\n"
                                       "      IF ls-k = 1.\n        CLEAR lv_a.\n      ENDIF.\n      lv_c = lv_a.\n    ENDLOOP.\n"},
     CLS, {"WARN"}),
    # B2 (bug-gate 2026-10-18) — üç YANLIŞ-NEGATİF ekseni; hepsi eski kodda PASS veriyordu:
    # SELECT … ENDSELECT döngüsü (yalnız döngü açan biçim) · AT NEW … ENDAT · DATA bir IF'in içinde
    ("BE-50/P-select", "BE-50", {CLS: "    LOOP AT lt INTO ls.\n      DATA lv_a TYPE i VALUE 0.\n"
                                      "      SELECT f FROM t WHERE k = @ls-k INTO @DATA(ls_t).\n        CLEAR lv_a.\n"
                                      "      ENDSELECT.\n      lv_c = lv_a.\n    ENDLOOP.\n"}, CLS, {"WARN"}),
    ("BE-50/P-at", "BE-50", {CLS: "    LOOP AT lt INTO ls.\n      DATA lv_a TYPE i VALUE 0.\n      AT NEW k.\n"
                                  "        CLEAR lv_a.\n      ENDAT.\n      lv_c = lv_a.\n    ENDLOOP.\n"}, CLS, {"WARN"}),
    ("BE-50/P-icdata", "BE-50", {CLS: "    LOOP AT lt INTO ls.\n      IF ls-k = 1.\n        DATA lv_a TYPE i VALUE 0.\n"
                                      "        CLEAR lv_a.\n      ENDIF.\n      lv_c = lv_a.\n    ENDLOOP.\n"}, CLS, {"WARN"}),
    # NEGATİF: döngü AÇMAYAN SELECT'ler (SINGLE · INTO TABLE · toplama-yalnız) derinlik artırmaz;
    # ENDAT bloğu kapatır; IF'teki DATA'dan sonra ENDIF dışında üst düzey CLEAR → PASS
    ("BE-50/N-select", "BE-50", {CLS: "    LOOP AT lt INTO ls.\n      DATA lv_a TYPE i VALUE 0.\n"
                                      "      SELECT SINGLE f FROM t WHERE k = @ls-k INTO @DATA(lv_f).\n"
                                      "      SELECT f FROM t WHERE k = @ls-k INTO TABLE @DATA(lt_f).\n"
                                      "      SELECT COUNT(*) FROM t WHERE k = @ls-k INTO @DATA(lv_n).\n"
                                      "      CLEAR lv_a.\n      lv_c = lv_a.\n    ENDLOOP.\n"}, CLS, {"PASS"}),
    ("BE-50/N-at", "BE-50", {CLS: "    LOOP AT lt INTO ls.\n      DATA lv_a TYPE i VALUE 0.\n      AT FIRST.\n"
                                  "        lv_d = 1.\n      ENDAT.\n      CLEAR lv_a.\n      lv_c = lv_a.\n    ENDLOOP.\n"}, CLS, {"PASS"}),
    ("BE-50/N-icdata", "BE-50", {CLS: "    LOOP AT lt INTO ls.\n      IF ls-k = 1.\n        DATA lv_a TYPE i VALUE 0.\n"
                                      "      ENDIF.\n      CLEAR lv_a.\n      lv_c = lv_a.\n    ENDLOOP.\n"}, CLS, {"PASS"}),
    ("BE-51/P", "BE-51", {CLS: "  METHOD m.\n    lv_x = 1.\n    DATA lv_x TYPE i.\n  ENDMETHOD.\n"}, CLS, {"FAIL"}),
    ("BE-51/N", "BE-51", {CLS: "  METHOD m.\n    DATA lv_x TYPE i.\n    lv_x = 1.\n  ENDMETHOD.\n"}, CLS, {"PASS"}),
    ("BE-55/P", "BE-55", {CLS: "    METHODS m IMPORTING it_x TYPE STANDARD TABLE OF i.\n"}, CLS, {"FAIL"}),
    ("BE-55/N", "BE-55", {CLS: "    METHODS m IMPORTING it_x TYPE tt_x.\n"}, CLS, {"PASS"}),
    # DEV_CORE #424: türetilmiş RAP tipi imzada (ölçülen biçim: global sınıf + IMPORTING +
    # RESPONSE FOR FAILED/REPORTED, EARLY/LATE'siz) — eski k_be55 PASS veriyordu. PR #427 F2:
    # ölçülmeyen biçimler (TABLE/STRUCTURE FOR · MAPPED · EARLY/LATE · IMPORTING dışı · yerel
    # sınıf · INTF) WARN "ölçülmedi" — A-FAIL değil. NEGATİF: TYPES ile isimli tip + DATA satırı serbest.
    ("BE-55/P-response", "BE-55", {CLS: "    CLASS-METHODS m IMPORTING is_failed TYPE RESPONSE FOR FAILED zi_sd001_demo\n"
                                        "                              is_reported TYPE RESPONSE FOR REPORTED zi_sd001_demo.\n"},
     CLS, {"FAIL"}),
    ("BE-55/W-tablefor", "BE-55", {CLS: "    METHODS m IMPORTING it_k TYPE TABLE FOR CREATE zi_sd001_demo.\n"}, CLS, {"WARN"}),
    ("BE-55/W-early", "BE-55", {CLS: "    METHODS m IMPORTING is_f TYPE RESPONSE FOR FAILED EARLY zi_sd001_demo.\n"}, CLS, {"WARN"}),
    ("BE-55/W-mapped", "BE-55", {CLS: "    METHODS m IMPORTING is_m TYPE RESPONSE FOR MAPPED zi_sd001_demo.\n"}, CLS, {"WARN"}),
    ("BE-55/W-changing", "BE-55", {CLS: "    METHODS: m1 IMPORTING x TYPE i,\n"
                                        "      m2 CHANGING reported TYPE RESPONSE FOR REPORTED zi_sd001_demo.\n"},
     CLS, {"WARN"}),
    ("BE-55/W-yerel", "BE-55", {LOCIMP: "    METHODS m IMPORTING is_failed TYPE RESPONSE FOR FAILED zi_sd001_demo.\n"},
     LOCIMP, {"WARN"}),
    ("BE-55/W-intf", "BE-55", {INTF: "    METHODS m IMPORTING is_failed TYPE RESPONSE FOR FAILED zi_sd001_demo.\n"},
     INTF, {"WARN"}),
    # bug-gate PR #427 doğru-negatif seti (RAP işleyici imzaları · DATA/TYPES/CLASS-DATA · yorum · REDEFINITION)
    ("BE-55/N-rap-imza", "BE-55", {CLS: BE55_NEG}, CLS, {"PASS"}),
    ("BE-55/N-isimli", "BE-55", {CLS: "    TYPES ty_failed TYPE RESPONSE FOR FAILED EARLY zi_sd001_demo.\n"
                                      "    METHODS m IMPORTING is_failed TYPE ty_failed.\n"}, CLS, {"PASS"}),
    ("BE-55/N-data", "BE-55", {CLS: "  METHOD m.\n    DATA ls_failed TYPE RESPONSE FOR FAILED EARLY zi_sd001_demo.\n"
                                    "    DATA lt_k TYPE TABLE FOR CREATE zi_sd001_demo.\n  ENDMETHOD.\n"}, CLS, {"PASS"}),
    ("BE-57/P", "BE-57", {CLS: "    TYPES tt_x TYPE STANDARD TABLE OF i.\n    METHODS m RETURNING VALUE(rt) TYPE tt_x.\n"}, CLS, {"FAIL"}),
    ("BE-57/N", "BE-57", {CLS: "    TYPES tt_x TYPE STANDARD TABLE OF i WITH DEFAULT KEY.\n    METHODS m RETURNING VALUE(rt) TYPE tt_x.\n"}, CLS, {"PASS"}),
    ("BE-58/P", "BE-58", {PRG: "PARAMETERS p_uzunisim TYPE i.\n"}, PRG, {"FAIL"}),
    ("BE-58/N", "BE-58", {PRG: "PARAMETERS p_kisa TYPE i.\n"}, PRG, {"PASS"}),
    ("BE-59/P", "BE-59", {CDS: "define view entity ZI_T as select from ztab as a {\n  key a.k,\n  concat( a.f, ' - ' ) as T\n}\n"}, CDS, {"FAIL"}),
    ("BE-59/N", "BE-59", {CDS: "define view entity ZI_T as select from ztab as a {\n  key a.k,\n  concat_with_space( a.f, '-', 1 ) as T\n}\n"}, CDS, {"PASS"}),
    ("BE-60/P", "BE-60", {BDF: BDEF_SIL, "p/classes/zbp_t.clas.locals_imp.abap": IMP_SIL.replace("{ENT}", "Kalem")},
     "p/classes/zbp_t.clas.locals_imp.abap", {"FAIL"}),
    ("BE-60/N", "BE-60", {BDF: BDEF_SIL, "p/classes/zbp_t.clas.locals_imp.abap": IMP_SIL.replace("{ENT}", "Baslik")},
     "p/classes/zbp_t.clas.locals_imp.abap", {"PASS"}),
    ("BE-61/P", "BE-61", {CDS: "define view entity ZI_T as select from ztab {\n  key f \" açıklama\n}\n"}, CDS, {"FAIL"}),
    ("BE-61/N", "BE-61", {CDS: "define view entity ZI_T as select from ztab {\n  key f // açıklama\n}\n"}, CDS, {"PASS"}),
    ("BE-61/P-srvdsrv", "BE-61", {"p/srvd/zui_t.srvd.srvdsrv": "// yorum\ndefine service ZUI_T {\n  expose ZC_T;\n}\n"},
     "p/srvd/zui_t.srvd.srvdsrv", {"FAIL"}),
    ("BE-61/N-srvdsrv", "BE-61", {"p/srvd/zui_t.srvd.srvdsrv": "define service ZUI_T {\n  expose ZC_T;\n}\n"},
     "p/srvd/zui_t.srvd.srvdsrv", {"PASS"}),
    ("BE-62/P", "BE-62", {BDF: "// `alan` açıklaması\nmanaged;\n"}, BDF, {"FAIL"}),
    ("BE-62/N", "BE-62", {BDF: "// alan açıklaması\nmanaged;\n"}, BDF, {"PASS"}),
    ("BE-63/P", "BE-63", {CLS: "    READ TABLE gt_d INTO gs_d INDEX e_row-index.\n"}, CLS, {"FAIL"}),
    ("BE-63/N", "BE-63", {CLS: "    READ TABLE gt_d INTO gs_d INDEX es_row_no-row_id.\n"}, CLS, {"PASS"}),
    ("BE-71/P", "BE-71", {CLS: "CLASS lcl DEFINITION.\n  PUBLIC SECTION.\n    METHODS m IMPORTING it_x TYPE tt_x.\nENDCLASS.\n"
                                "CLASS lcl IMPLEMENTATION.\n  METHOD m.\n    CALL FUNCTION 'Z_F'\n      TABLES\n        t_x = it_x.\n  ENDMETHOD.\nENDCLASS.\n"}, CLS, {"FAIL"}),
    ("BE-71/N", "BE-71", {CLS: "CLASS lcl DEFINITION.\n  PUBLIC SECTION.\n    METHODS m IMPORTING it_x TYPE tt_x.\nENDCLASS.\n"
                                "CLASS lcl IMPLEMENTATION.\n  METHOD m.\n    DATA(lt_k) = it_x.\n    CALL FUNCTION 'Z_F'\n      TABLES\n        t_x = lt_k.\n  ENDMETHOD.\nENDCLASS.\n"}, CLS, {"PASS"}),
    ("BE-76/P", "BE-76", {CLS: "CLASS lhc DEFINITION INHERITING FROM cl_abap_behavior_handler.\nENDCLASS.\nCLASS lhc IMPLEMENTATION.\n"
                                "  METHOD m.\n    WAIT UP TO 1 SECONDS.\n  ENDMETHOD.\nENDCLASS.\n"}, CLS, {"FAIL"}),
    ("BE-76/N", "BE-76", {CLS: "CLASS lhc DEFINITION INHERITING FROM cl_abap_behavior_handler.\nENDCLASS.\nCLASS lhc IMPLEMENTATION.\n"
                                "  METHOD m.\n    lv = 1.\n  ENDMETHOD.\nENDCLASS.\n"}, CLS, {"PASS"}),
    ("BE-81/P", "BE-81", {CLS: "    FIND PCRE `a b` IN lv.\n"}, CLS, {"FAIL"}),
    ("BE-81/N", "BE-81", {CLS: "    FIND PCRE `a\\sb` IN lv.\n"}, CLS, {"PASS"}),
    ("BE-85/P", "BE-85", {CLS: "    TYPES tt_x TYPE STANDARD TABLE OF i WITH EMPTY KEY.\n    DATA lt_x TYPE tt_x.\n    SORT lt_x.\n"}, CLS, {"FAIL"}),
    ("BE-85/N", "BE-85", {CLS: "    TYPES tt_x TYPE STANDARD TABLE OF i WITH EMPTY KEY.\n    DATA lt_x TYPE tt_x.\n    SORT lt_x BY table_line.\n"}, CLS, {"PASS"}),
    ("BE-86/P", "BE-86", {CLS: "    lv_m = |{ lv_x ALPHA = OUT }|.\n"}, CLS, {"WARN"}),
    ("BE-86/N", "BE-86", {CLS: "    lv_m = condense( |{ lv_x ALPHA = OUT }| ).\n"}, CLS, {"PASS"}),
    ("BE-87/P", "BE-87", {CLS: "  \"! Tür açıklaması\n  TYPES: BEGIN OF ty_s,\n           f TYPE i,\n         END OF ty_s.\n"}, CLS, {"FAIL"}),
    ("BE-87/N", "BE-87", {CLS: "  \"! Metot açıklaması\n  METHODS m.\n"}, CLS, {"PASS"}),
    ("FE-01/P", "FE-01", {JS: "oModel.read(\"/HeaderSet('1')/_Items\", {});\n"}, JS, {"FAIL"}),
    ("FE-01/N", "FE-01", {JS: "oModel.read(\"/HeaderSet('1')/to_Items\", {});\n"}, JS, {"PASS"}),
    ("FE-06/P", "FE-06", {VIEW: XMLNS + "  <VBox>\n    <items>\n      <core:Title text=\"B\"/>\n    </items>\n  </VBox>\n</mvc:View>\n"}, VIEW, {"FAIL"}),
    ("FE-06/N", "FE-06", {VIEW: XMLNS + "  <f:SimpleForm>\n    <f:content>\n      <core:Title text=\"B\"/>\n    </f:content>\n  </f:SimpleForm>\n</mvc:View>\n"}, VIEW, {"PASS"}),
    ("FE-11/P", "FE-11", {"a/webapp/i18n/i18n.properties": "a=A\n", "a/webapp/i18n/i18n_tr.properties": "a=A\n",
                          VIEW: XMLNS + "  <Text text=\"{i18n>b}\"/>\n</mvc:View>\n"}, VIEW, {"FAIL"}),
    ("FE-11/N", "FE-11", {"a/webapp/i18n/i18n.properties": "a=A\n", "a/webapp/i18n/i18n_tr.properties": "a=A\n",
                          VIEW: XMLNS + "  <Text text=\"{i18n>a}\"/>\n</mvc:View>\n"}, VIEW, {"PASS"}),
    ("FE-13/P", "FE-13", {"a/webapp/view/List.view.xml": XMLNS + "  <Table>\n    <columns>\n" + "      <Column/>\n" * 6
                          + "    </columns>\n  </Table>\n</mvc:View>\n"}, "a/webapp/view/List.view.xml", {"FAIL"}),
    ("FE-13/N", "FE-13", {"a/webapp/view/List.view.xml": XMLNS.replace(">\n", ' xmlns:t="sap.ui.table">\n')
                          + "  <t:Table>\n    <t:columns>\n      <t:Column/>\n    </t:columns>\n  </t:Table>\n</mvc:View>\n"},
     "a/webapp/view/List.view.xml", {"PASS"}),
    ("FE-26/P", "FE-26", {"a/webapp/manifest.json": '{"sap.ui5": {"models": {"ui": {"type": "sap.ui.model.json.JSONModel",\n'
                          '  "settings": {"data": {"a": 1}}}}}}\n'}, "a/webapp/manifest.json", {"FAIL"}),
    ("FE-26/N", "FE-26", {"a/webapp/manifest.json": '{"sap.ui5": {"models": {"ui": {"type": "sap.ui.model.json.JSONModel",\n'
                          '  "settings": {"a": 1}}}}}\n'}, "a/webapp/manifest.json", {"PASS"}),
    ("FE-32/P", "FE-32", {JS: "oB.filter(new Filter({ path: 'A', operator: 'Contains', value1: s, caseSensitive: false }));\n"}, JS, {"FAIL"}),
    ("FE-32/N", "FE-32", {JS: "oB.filter(new Filter({ path: 'A', operator: 'Contains', value1: s }));\n"}, JS, {"ELLE"}),
    ("FE-33/P", "FE-33", {VIEW: XMLNS + "  <f:Form>\n    <f:FormElement>\n      <f:fields>\n        <HBox/>\n      </f:fields>\n"
                          "    </f:FormElement>\n  </f:Form>\n</mvc:View>\n"}, VIEW, {"FAIL"}),
    ("FE-33/N", "FE-33", {VIEW: XMLNS + "  <f:Form>\n    <f:FormElement>\n      <f:fields>\n        <Input/>\n      </f:fields>\n"
                          "    </f:FormElement>\n  </f:Form>\n</mvc:View>\n"}, VIEW, {"PASS"}),
    ("FE-35/P", "FE-35", {VIEW: XMLNS + "  <Text text=\"{OpenQty}\"/>\n</mvc:View>\n"}, VIEW, {"FAIL"}),
    ("FE-35/N", "FE-35", {VIEW: XMLNS + "  <Text text=\"{path: 'OpenQty', formatter: '.fmt'}\"/>\n  <Label text=\"{i18n>OpenQty}\"/>\n</mvc:View>\n"},
     VIEW, {"PASS"}),
    ("FE-42/P", "FE-42", {JS: "oModel.callFunction('/Kaydet', { method: 'POST', urlParameters: { Veri: JSON.stringify(aSatir) } });\n"}, JS, {"FAIL"}),
    ("FE-42/N", "FE-42", {JS: "oModel.callFunction('/Kaydet', { method: 'POST', urlParameters: { Id: sId } });\n"}, JS, {"PASS"}),
    ("FE-43/P", "FE-43", {JS: "var o = new sap.ui.model.odata.v2.ODataModel(\"/x/\", { useBatch: false });\n"}, JS, {"FAIL"}),
    ("FE-43/N", "FE-43", {JS: "var o = new sap.ui.model.odata.v2.ODataModel(\"/x/\", { metadataUrlParams: oAna.mMetadataUrlParams });\n"}, JS, {"PASS"}),
    ("FE-46/P", "FE-46", {"a/webapp/index.html": "<script id=\"sap-ui-bootstrap\" src=\"https://ui5.sap.com/resources/sap-ui-core.js\"></script>\n"},
     "a/webapp/index.html", {"FAIL"}),
    ("FE-46/N", "FE-46", {"a/webapp/index.html": "<script id=\"sap-ui-bootstrap\" src=\"/sap/public/bc/ui5_ui5/resources/sap-ui-core.js\"></script>\n"},
     "a/webapp/index.html", {"PASS"}),
    ("FE-47/P", "FE-47", {JS: "oModel.callFunction('/F', { urlParameters: { Tarih: null } });\n"}, JS, {"FAIL"}),
    ("FE-47/N", "FE-47", {JS: "oModel.callFunction('/F', { urlParameters: { Tarih: sTarih } });\n"}, JS, {"PASS"}),
    ("FE-49/P", "FE-49", {JS: "window.addEventListener(\"beforeunload\", function () {\n  var x = new XMLHttpRequest();\n"
                          "  x.open(\"POST\", sUrl, false);\n  x.send();\n});\n"}, JS, {"FAIL"}),
    ("FE-49/N", "FE-49", {JS: "window.addEventListener(\"beforeunload\", function () {\n  var x = new XMLHttpRequest();\n"
                          "  x.open(\"POST\", sUrl, true);\n  x.send();\n});\n"}, JS, {"PASS"}),
    ("FE-50/P", "FE-50", {VIEW: XMLNS + "  <MultiInput id=\"mi\"/>\n</mvc:View>\n"}, VIEW, {"FAIL"}),
    ("FE-50/N", "FE-50", {VIEW: XMLNS + "  <MultiInput id=\"mi\"/>\n</mvc:View>\n",
                          JS: "this.byId('mi').addValidator(function (o) { return o; });\n"}, VIEW, {"ELLE"}),
    ("FE-51/P", "FE-51", {VIEW: XMLNS + "  <Table mode=\"MultiSelect\" enableSelectAll=\"false\"/>\n</mvc:View>\n"}, VIEW, {"FAIL"}),
    ("FE-51/N", "FE-51", {VIEW: XMLNS + "  <Table mode=\"MultiSelect\" enableSelectAll=\"false\"/>\n</mvc:View>\n",
                          JS: "if (oEvent.getParameter(\"selectAll\")) { geriAl(); }\n"}, VIEW, {"PASS"}),
    ("DOC-KD-11/P", "DOC-KD-11", {"d/docs/KD-T.md": "# Kılavuz\n\n![ekran](img/yok.png)\n"}, "d/docs/KD-T.md", {"FAIL"}),
    ("DOC-KD-11/N", "DOC-KD-11", {"d/docs/KD-T.md": "# Kılavuz\n\n![ekran](img/var.png)\n", "d/docs/img/var.png": "x"},
     "d/docs/KD-T.md", {"ELLE"}),
    ("DOC-KD-13/P", "DOC-KD-13", {CLS: "    write_object_doc( ).\n    lo->add( iv_line = '" + "x" * 80 + "' ).\n"}, CLS, {"FAIL"}),
    ("DOC-KD-13/N", "DOC-KD-13", {CLS: "    write_object_doc( ).\n    lo->add( iv_line = 'kısa satır' ).\n"}, CLS, {"PASS"}),
    ("DOC-KD-15/P", "DOC-KD-15", {"d/docs/KD-T.html": "<pre class=\"mermaid\">flowchart TD</pre>\n"}, "d/docs/KD-T.html", {"FAIL"}),
    ("DOC-KD-15/P-md", "DOC-KD-15", {"d/docs/KD-T.md": "```mermaid\nflowchart TD\n```\n"}, "d/docs/KD-T.md", {"WARN"}),
    ("DOC-KD-15/N", "DOC-KD-15", {"d/docs/KD-T.html": "<img src=\"akis.png\">\n"}, "d/docs/KD-T.html", {"PASS"}),
    ("DOC-KD-16/P", "DOC-KD-16", {"d/docs/KD-T.md": "## Genel Bakis\n\n[git](#yok-baslik)\n"}, "d/docs/KD-T.md", {"FAIL"}),
    ("DOC-KD-16/N", "DOC-KD-16", {"d/docs/KD-T.md": "## Genel Bakis\n\n[git](#genel-bakis)\n"}, "d/docs/KD-T.md", {"PASS"}),
    ("DOC-KD-16/P-html", "DOC-KD-16", {"d/docs/KD-T.html": "<a href=\"#x\">x</a>\n"}, "d/docs/KD-T.html", {"FAIL"}),
    ("DOC-KD-16/N-html", "DOC-KD-16", {"d/docs/KD-T.html": "<h2 id=\"x\">X</h2>\n<a href=\"#x\">x</a>\n"}, "d/docs/KD-T.html", {"PASS"}),
    ("DOC-FS-05/P", "DOC-FS-05", {"d/docs/FS-T.md": "# FS\n\nBu kural DEV'de ölçüldü.\n"}, "d/docs/FS-T.md", {"WARN"}),
    ("DOC-FS-05/N", "DOC-FS-05", {"d/docs/FS-T.md": "# FS\n\nSistem siparişi kaydeder.\n"}, "d/docs/FS-T.md", {"ELLE"}),
    ("DOC-FS-06a/P", "DOC-FS-06a", {"d/docs/FS-T.md": "# FS\n\n| Versiyon | Tarih | Açıklama |\n|---|---|---|\n| 1.0 | 01.01.2026 | "
                                    + "a" * 420 + " |\n"}, "d/docs/FS-T.md", {"WARN"}),
    ("DOC-FS-06a/N", "DOC-FS-06a", {"d/docs/FS-T.md": "# FS\n\n| Versiyon | Tarih | Açıklama |\n|---|---|---|\n| 1.0 | 01.01.2026 | ilk |\n"},
     "d/docs/FS-T.md", {"PASS"}),
    ("DOC-FS-07/P", "DOC-FS-07", {"d/docs/FS-T.md": "# FS\n\nFR-01 kuralı.\n"}, "d/docs/FS-T.md", {"FAIL"},
     "# FS\n\nFR-01 ve FR-02 kuralı.\n"),
    ("DOC-FS-07/N", "DOC-FS-07", {"d/docs/FS-T.md": "# FS\n\nFR-01 ve FR-02 kuralı (yeniden yazıldı).\n"}, "d/docs/FS-T.md", {"ELLE"},
     "# FS\n\nFR-01 ve FR-02 kuralı.\n"),
    ("DOC-TS-05/P", "DOC-TS-05", {"d/docs/TS-T.md": TS_MESAJ.replace("{M}", "Kayıt & bulunamadı")}, "d/docs/TS-T.md", {"FAIL"}),
    ("DOC-TS-05/N", "DOC-TS-05", {"d/docs/TS-T.md": TS_MESAJ.replace("{M}", "Kayıt &1 bulunamadı")}, "d/docs/TS-T.md", {"ELLE"}),
    # #432: sütun seçimi TABLONUN KENDİ başlık satırına bağlı (bölüm başlığına değil) + kısa metin allow-list
    ("DOC-TS-05/P-kisa", "DOC-TS-05", {"d/docs/TS-T.md": TS5_KISA.replace("{M}", UZUN81)}, "d/docs/TS-T.md", {"FAIL"}),
    ("DOC-TS-05/N-uzun", "DOC-TS-05", {"d/docs/TS-T.md": TS5_KISA.replace("{M}", "Kayıt &1 bulunamadı") + TS5_UZUN},
     "d/docs/TS-T.md", {"ELLE"}),
    ("DOC-TS-05/N-ardisik", "DOC-TS-05", {"d/docs/TS-T.md": TS5_KISA.replace("{M}", "Kayıt &1 bulunamadı") + "\n" + TS5_DEGISKEN},
     "d/docs/TS-T.md", {"ELLE"}),
    ("DOC-TS-05/N-bitisik", "DOC-TS-05", {"d/docs/TS-T.md": TS5_KISA.replace("{M}", "Kayıt &1 bulunamadı") + TS5_DEGISKEN},
     "d/docs/TS-T.md", {"ELLE"}),
    ("DOC-TS-05/N-bloksuz", "DOC-TS-05", {"d/docs/TS-T.md": TS5_BLOKSUZ}, "d/docs/TS-T.md", {"ELLE"}),
    ("DOC-TS-05/N-degisken", "DOC-TS-05", {"d/docs/TS-T.md": TS5_ACIKLAMA}, "d/docs/TS-T.md", {"UYGULANMAZ"}),
    ("DOC-TS-05/P-ikinci", "DOC-TS-05", {"d/docs/TS-T.md": TS5_IKINCI}, "d/docs/TS-T.md", {"FAIL"}),
    # allow-list standards/04 §10.1 kanonik başlığını (`Metin (birebir, ≤73 karakter)`) kaçırmamalı (FN koruması)
    ("DOC-TS-05/P-kanonik", "DOC-TS-05", {"d/docs/TS-T.md": TS5_KANONIK}, "d/docs/TS-T.md", {"FAIL"}),
    # eski `metin|text` araması `Mesaj metni` başlığını kaçırıyordu ("metni" ⊅ "metin") — allow-list yakalar (eski FN)
    ("DOC-TS-05/P-mesajmetni", "DOC-TS-05",
     {"d/docs/TS-T.md": "## Mesajlar\n\n| No | Mesaj metni |\n|---|---|\n| 001 | Kayıt & bulunamadı |\n"},
     "d/docs/TS-T.md", {"FAIL"}),
]


def dosyalari_yaz(kok: Path, dosyalar: dict[str, str]) -> None:
    for rel, icerik in dosyalar.items():
        p = kok / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(icerik.encode("utf-8"))      # LF korunur (write_text CRLF'e çevirirdi)


def degerlendir(G, harita: dict, kok: Path, dosyalar: dict[str, str], hedef: str, mid: str,
                eski: str | None = None, sap: bool = False):
    dosyalari_yaz(kok, dosyalar)
    ds = [G.Dosya(rel, icerik, yol=kok / rel, eski_kaynak=(eski if rel == hedef else None))
          for rel, icerik in dosyalar.items()]
    c = G.Baglam(kok, ds, sap=sap, sap_kok=kok)
    madde = harita[mid]
    secilen = [d for d in ds if G.glob_eslesir(d.rel, madde.get("uygulanir") or [])]
    if hedef not in [d.rel for d in secilen]:
        return None, f"hedef `{hedef}` maddenin globuna girmedi ({madde.get('uygulanir')})"
    secilen = [d for d in secilen if d.rel == hedef]
    s = G.degerlendir(madde, secilen, c)
    return s, f"{s.sonuc} · {s.kanit[:110]}"


def a_vektorleri(G, harita: dict, tmp: Path) -> None:
    for i, v in enumerate(VEKTORLER):
        ad, mid, dosyalar, hedef, beklenen = v[:5]
        eski = v[5] if len(v) > 5 else None
        s, detay = degerlendir(G, harita, tmp / f"a{i}", dosyalar, hedef, mid, eski)
        kontrol(f"{ad} {'pozitif' if '/P' in ad else 'negatif'} beklenen={sorted(beklenen)}",
                s is not None and s.sonuc in beklenen, detay)
    # K0: kontrolü olan her A maddesinin pozitif VE negatif vektörü var mı (map'ten türetilir)
    eksik = []
    for mid, m in harita.items():
        if m.get("sinif") != "A" or not m.get("kontrol"):
            continue
        yonler = {v[0].split("/", 1)[1][0] for v in VEKTORLER if v[1] == mid}
        if not {"P", "N"} <= yonler:
            eksik.append(f"{mid}({''.join(sorted(yonler)) or '-'})")
    kontrol("K0 kontrolü olan her A maddesinin pozitif+negatif vektörü var", not eksik, f"eksik: {eksik}")


# ═══════════════════════════════════════════ Y: A-ELLE kapsam beyanı (#439) ══
def y_vektorleri(G, harita: dict, tmp: Path) -> None:
    """ELLE satırının kanıtı statik ayağın kapsamını söyler: map `not:` (genel) + BE-12'nin TARANMADI listesi."""
    temiz12 = {CLS: "    SELECT f FROM ztab INTO TABLE @DATA(lt).\n    LOOP AT lt INTO DATA(ls).\n    ENDLOOP.\n"}
    s, detay = degerlendir(G, harita, tmp / "y1", temiz12, CLS, "BE-12")
    not12 = harita["BE-12"].get("not") or "<map not: yok>"
    kontrol("Y1 A-ELLE satırı map `not:` alanını basar (BE-12)",
            s is not None and s.sonuc == "ELLE" and not12 in s.kanit, f"{detay} · beklenen not: {not12[:60]}")
    kontrol("Y2 BE-12 ELLE metni taranmayan kalıpları ADLANDIRIR",
            s is not None and "TARANMADI: DO/WHILE, FOR..IN, çağrılan metot, SELECT…ENDSELECT içi" in s.kanit, detay)
    ts = {"d/docs/TS-T.md": TS_MESAJ.replace("{M}", "Kayıt &1 bulunamadı")}
    s, detay = degerlendir(G, harita, tmp / "y3", ts, "d/docs/TS-T.md", "DOC-TS-05")
    notts = harita["DOC-TS-05"].get("not") or "<map not: yok>"
    kontrol("Y3 A-ELLE satırı map `not:` alanını basar (DOC-TS-05 — ikinci madde: genel, BE-12'ye özel değil)",
            s is not None and s.sonuc == "ELLE" and notts in s.kanit, detay)
    kirli12 = {CLS: "    LOOP AT lt_a INTO DATA(ls_a).\n      SELECT SINGLE f FROM ztab INTO @DATA(lv) WHERE k = @ls_a-k.\n"
                    "    ENDLOOP.\n"}
    s, detay = degerlendir(G, harita, tmp / "y4", kirli12, CLS, "BE-12")
    kontrol("Y4 NEGATİF: A-FAIL satırına `not:` eklenmez (yalnız ELLE; bulgu kanıtı kısa kalır)",
            s is not None and s.sonuc == "FAIL" and not12 not in s.kanit, detay)


# ═══════════════════════════════════════════════════════════════ T: BE-10b ══
def t_vektorleri(G) -> None:
    def bant(metin):
        return G.yorum_bantlari(metin)

    OL, OLM = G.OLCULMUS, G.OLCULMEMIS
    impl = ("CLASS zcl_t DEFINITION PUBLIC.\n  PUBLIC SECTION.\n    METHODS m1.\nENDCLASS.\n"
            "CLASS zcl_t IMPLEMENTATION.\n{A}  METHOD m1.\n  ENDMETHOD.\n{B}ENDCLASS.\n{C}")
    kume = bant(impl.format(A="* baş\n", B="", C=""))
    kontrol("T1 `CLASS … IMPLEMENTATION.` ↔ ilk METHOD → ölçülmüş", [(b[0], b[3]) for b in kume] == [(6, OL)], repr(kume))
    kume = bant(SINIF_ARA.replace("{ARA}", "* ara 1\n\n* ara 2\n"))
    kontrol("T2 ENDMETHOD ↔ METHOD (boş satırlı bant tek bant) → ölçülmüş",
            [(b[0], b[1], b[3]) for b in kume] == [(9, 11, OL)], repr(kume))
    kume = bant(impl.format(A="", B="* son\n", C=""))
    kontrol("T3 son ENDMETHOD ↔ ENDCLASS → ölçülmemiş", [(b[0], b[3]) for b in kume] == [(8, OLM)], repr(kume))
    kume = bant(impl.format(A="", B="", C="* dosya sonu\n"))
    kontrol("T4 IMPLEMENTATION `ENDCLASS.` sonrası → ölçülmemiş", [(b[0], b[3]) for b in kume] == [(9, OLM)], repr(kume))
    ara_def = ("CLASS zcl_t DEFINITION PUBLIC.\n  PUBLIC SECTION.\nENDCLASS.\n* araya\nCLASS zcl_t IMPLEMENTATION.\n"
               "  METHOD m1.\n  ENDMETHOD.\nENDCLASS.\n")
    kume = bant(ara_def)
    kontrol("T5 DEFINITION `ENDCLASS.` ↔ `CLASS … IMPLEMENTATION.` → ölçülmemiş", [(b[0], b[3]) for b in kume] == [(4, OLM)], repr(kume))
    kume = bant(SINIF_ARA.replace("{ARA}", "    \" girintili yorum\n"))
    kontrol("T6 girintili `\"` metotlar arasında yorum sayılır → ölçülmüş bant", [(b[0], b[3]) for b in kume] == [(9, OL)], repr(kume))
    serbest = ("* dosya başı yorumu serbest\n\" başlık\nCLASS zcl_t DEFINITION PUBLIC.\n  \" tanımda yorum serbest\n"
               "* tanımda yıldız serbest\n  PUBLIC SECTION.\n    METHODS m1.\nENDCLASS.\nCLASS zcl_t IMPLEMENTATION.\n"
               "  METHOD m1.\n* gövdede yıldız serbest\n    \" gövdede tırnak serbest\n  ENDMETHOD.\nENDCLASS.\n")
    kume = bant(serbest)
    kontrol("T7 serbest bölgeler (dosya başı · DEFINITION · metot gövdesi) bant üretmez", kume == [], repr(kume))
    d = G.Dosya("p/classes/zcl_t.clas.abap", impl.format(A="* baş\n", B="* son\n", C=""))
    msj = [b.mesaj for b in G.k_be10b(d, None)]
    ok = (len(msj) == 2 and "[ölçülmüş konum]" in msj[0] and "ölçülmemiş konum" not in msj[0]
          and "ölçülmemiş konum" in msj[1] and "ÖLÇÜLMEDİ" in msj[1] and "[ölçülmüş konum]" not in msj[1])
    kontrol("T8 mesaj etiketi: ölçülmüş ↔ 'ölçülmemiş konum … ÖLÇÜLMEDİ' AYRI kesinlikte", ok, repr(msj))
    yildiz = SINIF_ARA.replace("{ARA}", "   * sütun 1 değil\n")
    kume = bant(yildiz)
    kontrol("T9 `*` yalnız 1. sütunda yorum: girintili `*` bant sayılmaz", kume == [], repr(kume))
    # ── F13 (bug-gate 2026-10-18): satır tabanlı makinenin kaçırdığı biçimler — hepsi YANLIŞ-NEGATİFTİ
    kume = bant(SINIF_ARA.replace("{ARA}", "  \" pragma öncesi yorum\n  ##NEEDED\n"))
    kontrol("T10 yorum + tek başına `##NEEDED` satırı + METHOD → pragma deyimin parçası, ② ölçülmüş",
            [(b[0], b[3]) for b in kume] == [(9, OL)], repr(kume))
    friends = ("CLASS zcl_t DEFINITION PUBLIC.\n  PUBLIC SECTION.\n    METHODS m1.\n    METHODS m2.\nENDCLASS.\n"
               "CLASS zcl_t DEFINITION LOCAL FRIENDS ltc_test.\nCLASS zcl_t IMPLEMENTATION.\n  \" baş\n  METHOD m1.\n"
               "  ENDMETHOD.\n  \" ara\n  METHOD m2.\n  ENDMETHOD.\nENDCLASS.\n")
    kume = bant(friends)
    kontrol("T11 `DEFINITION LOCAL FRIENDS` tek deyim (blok değil) → ① ② yakalanır",
            [(b[0], b[3]) for b in kume] == [(8, OL), (11, OL)], repr(kume))
    bom = chr(0xFEFF) + ("CLASS zcl_t DEFINITION PUBLIC.\r\n  PUBLIC SECTION.\r\nENDCLASS.\r\n\" araya\r\n"
                         "CLASS zcl_t IMPLEMENTATION.\r\n  METHOD m1.\r\n  ENDMETHOD.\r\nENDCLASS.\r\n")
    kume = bant(bom)
    kontrol("T12 BOM'lu + CRLF dosyada ⑤ (DEFINITION ↔ IMPLEMENTATION) yakalanır",
            [(b[0], b[3]) for b in kume] == [(4, OLM)], repr(kume))
    bolunmus = ("CLASS zcl_t DEFINITION PUBLIC.\n  PUBLIC SECTION.\n    METHODS m1.\n    METHODS m2.\nENDCLASS.\n"
                "CLASS zcl_t\n  IMPLEMENTATION.\n  \" baş\n  METHOD m1.\n  ENDMETHOD.\n  \" ara\n  METHOD\n    m2.\n"
                "  ENDMETHOD.\nENDCLASS.\n")
    kume = bant(bolunmus)
    kontrol("T13 iki satıra bölünmüş `CLASS zcl_t` / `IMPLEMENTATION.` ve `METHOD` / `m2.` → ① ②",
            [(b[0], b[3]) for b in kume] == [(8, OL), (11, OL)], repr(kume))
    ertelenmis = ("CLASS zcl_t DEFINITION PUBLIC.\n  PUBLIC SECTION.\n    METHODS m1.\n    METHODS m2.\nENDCLASS.\n"
                  "CLASS lcl_yrd DEFINITION DEFERRED.\nCLASS zcl_t IMPLEMENTATION.\n  METHOD m1.\n  ENDMETHOD.\n"
                  "  \" ara\n  METHOD m2.\n  ENDMETHOD.\nENDCLASS.\n")
    kume = bant(ertelenmis)
    kontrol("T14 `DEFINITION DEFERRED` blok açmaz (ara bölgede) → IMPLEMENTATION'daki ② yakalanır",
            [(b[0], b[3]) for b in kume] == [(10, OL)], repr(kume))
    bozuk = ("CLASS zcl_t DEFINITION PUBLIC.\n  PUBLIC SECTION.\n    METHODS m1.\n    METHODS m2.\nENDCLASS.\n"
             "CLASS zcl_t IMPLEMENTATION.\n  METHOD m1.\n    lv = |{ lv_a }|{ lv_b }|.\n  ENDMETHOD.\n* ara\n"
             "  METHOD m2.\n  ENDMETHOD.\nENDCLASS.\n")
    kume = bant(bozuk)
    kontrol("T15 bozuk şablon satırı (`}|{`, noktayı literal yutar) sonrası yapı satırı yeni deyim → ② yine yakalanır",
            [(b[0], b[3]) for b in kume] == [(10, OL)], repr(kume))
    gomulu = ("CLASS zcl_t DEFINITION PUBLIC.\n  PUBLIC SECTION.\n    METHODS m1.\nENDCLASS.\nCLASS zcl_t IMPLEMENTATION.\n"
              "  METHOD m1.\n    lv = 1 +\n* gövdede çok satırlı ifadenin içi\n      2.\n  ENDMETHOD.\nENDCLASS.\n")
    kume = bant(gomulu)
    kontrol("T16 NEGATİF: metot gövdesindeki çok satırlı deyimin içindeki yorum bant DEĞİL", kume == [], repr(kume))


# ═══════════════════════════════════════════════════════════════ C / B ══
def cb_vektorleri(G, harita: dict, tmp: Path) -> None:
    s, d = degerlendir(G, harita, tmp / "c1", {CLS: "    SELECT SINGLE * FROM but000 INTO @DATA(ls).\n"}, CLS, "BE-19")
    kontrol("C1 C ipucu aday bulsa da hüküm ELLE (kanıtta 'ipucu')", s is not None and s.sonuc == "ELLE" and "ipucu" in s.kanit, d)
    s, d = degerlendir(G, harita, tmp / "c2", {VIEW: XMLNS + "  <Input type=\"Number\"/>\n</mvc:View>\n"}, VIEW, "FE-07")
    kontrol("C2 FE-07 ipucu (type=Number) → ELLE", s is not None and s.sonuc == "ELLE" and "ipucu" in s.kanit, d)
    s, d = degerlendir(G, harita, tmp / "b1", {CLS: "    lv = 1.\n"}, CLS, "BE-88")
    kontrol("B1 BE-88 `--sap` yok → ÖLÇÜLEMEDİ", s is not None and s.sonuc == "ÖLÇÜLEMEDİ", d)
    s, d = degerlendir(G, harita, tmp / "b2", {CLS: "  METHOD m.\n    lv = 1.\n  ENDMETHOD.\n"}, CLS, "BE-88", sap=True)
    kontrol("B2 BE-88 `--sap` var, `.conn_adt` yok → ÖLÇÜLEMEDİ (temiz DEĞİL)", s is not None and s.sonuc == "ÖLÇÜLEMEDİ", d)
    s, d = degerlendir(G, harita, tmp / "b3", {CLS: "    lv = 1.\n"}, CLS, "BE-80")
    kontrol("B3 kontrolsüz B maddesi → ELLE", s is not None and s.sonuc == "ELLE", d)
    be16_vektorleri(G, harita, tmp)


# ═══════════════════════════════════════════ B: BE-16 (check_table_field_drop alt süreci) ══
TABL = "p/tables/zt_fx.tabl.ddl"
TABL_YEREL = ("@EndUserText.label : 'Fixture tablosu'\ndefine table zt_fx {\n  key client : abap.clnt not null;\n"
              "  key belge  : zfx_d_belge not null;\n  miktar     : zfx_d_miktar;\n  yeni_alan  : zfx_d_yeni;\n}\n")
TABL_CANLI_EKLEYICI = ("define table zt_fx {\n  key client : abap.clnt not null;\n  key belge  : zfx_d_belge not null;\n"
                       "  miktar     : zfx_d_miktar;\n}\n")
TABL_CANLI_DROP = ("define table zt_fx {\n  key client : abap.clnt not null;\n  key belge  : zfx_d_belge not null;\n"
                   "  miktar     : zfx_d_miktar;\n  silinen    : zfx_d_silinen;\n}\n")
# Ortam: alt süreç ADT_* değişkenlerini ortamdan okur (load_dotenv ortamı EZMEZ) → üst ortamda canlı
# sistem değerleri olsa bile vektör sahte sunucuya gider. BTP/IAS/SAML/vekil anahtarları silinir.
_BE16_SIL = ("ADT_BTP_SERVICE_KEY_PATH", "ADT_BTP_AUTH_TYPE", "ADT_IAS_TOKEN_URL", "ADT_IAS_CLIENT_ID",
             "ADT_IAS_CLIENT_SECRET", "ADT_SAML_COOKIES_FILE", "HTTP_PROXY", "HTTPS_PROXY", "http_proxy",
             "https_proxy", "ALL_PROXY", "all_proxy",
             # `.conn_adt` arama adayları (sap_adt_lib.find_conn_file): yalnız CLAUDE_PROJECT_DIR (=kum) + cwd (=kum) kalsın
             "CLAUDE_CWD", "INIT_CWD", "COPILOT_CWD", "PWD")


@contextlib.contextmanager
def _sahte_adt(canli: dict[str, str], cwd: Path):
    """127.0.0.1'de sahte ADT ucu: yalnız `/sap/bc/adt/ddic/tables/<ad>/source/main` GET'ine `canli[ad]`
    döner, gerisi 404. Alınan istekler (yöntem, yol, Host) listelenir — CANLI SAP'ye istek gitmediğinin
    kanıtı bu listedir. cwd geçici dizine alınır: `validate_sap_config` şablon `.conn_adt`'yi cwd'ye yazar."""
    import http.server
    import threading
    istekler: list[tuple[str, str, str]] = []

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            istekler.append(("GET", self.path, self.headers.get("Host", "")))
            m = re.match(r"^/sap/bc/adt/ddic/tables/([a-z0-9_]+)/source/main(?:\?|$)", self.path)
            govde = canli.get(m.group(1)) if m else None
            if govde is None:
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            b = govde.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def log_message(self, *_a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    eski_env, eski_cwd = dict(os.environ), os.getcwd()
    try:
        for k in _BE16_SIL:
            os.environ.pop(k, None)
        os.environ.update({"ADT_SAP_URL": f"http://127.0.0.1:{srv.server_address[1]}", "ADT_SAP_USER": "fixture",
                           "ADT_SAP_PASSWORD": "fixture", "ADT_SAP_CLIENT": "100", "ADT_SAP_LANGUAGE": "EN",
                           "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"})
        os.chdir(cwd)
        yield istekler
    finally:
        os.chdir(eski_cwd)
        os.environ.clear()
        os.environ.update(eski_env)
        srv.shutdown()
        srv.server_close()


def be16_vektorleri(G, harita: dict, tmp: Path) -> None:
    """BE-16 kontrolü `check_table_field_drop.py`'yi ALT SÜREÇ olarak koşar; sözleşme: stdout'ta
    `measured=false` → ÖLÇÜLEMEDİ · rc 0 → PASS · rc ≠ 0 → FAIL (son satır kanıt). Üç yön de gerçek
    alt süreçle ölçülür; SAP yerine sahte ADT ucu."""
    # B4: alanlar include'dan gelir → yerel alan çıkarılamaz → measured=false (SAP'ye HİÇ gidilmez)
    kok = tmp / "b4"
    kok.mkdir()
    with _sahte_adt({}, kok) as ist:
        s, d = degerlendir(G, harita, kok, {TABL: "define table zt_fx {\n  include zfx_s_govde;\n}\n"}, TABL,
                           "BE-16", sap=True)
    kontrol("B4 BE-16 yerel alan çıkarılamadı (yalnız include) → measured=false → ÖLÇÜLEMEDİ, sunucuya 0 istek",
            s is not None and s.sonuc == "ÖLÇÜLEMEDİ" and "measured=false" in s.kanit and not ist, f"{d} istek={ist}")
    # B5: canlıda olmayan alan eklenmiş (ekleyici ALTER) → rc 0 → PASS
    kok = tmp / "b5"
    kok.mkdir()
    with _sahte_adt({"zt_fx": TABL_CANLI_EKLEYICI}, kok) as ist5:
        s, d = degerlendir(G, harita, kok, {TABL: TABL_YEREL}, TABL, "BE-16", sap=True)
    kontrol("B5 BE-16 NEGATİF: ekleyici ALTER (canlı ⊂ yerel) → rc 0 → PASS",
            s is not None and s.sonuc == "PASS" and len(ist5) == 1, f"{d} istek={ist5}")
    # B6: canlıdaki `silinen` alanı yerelde yok → DROP → alt süreç rc 1 → FAIL
    kok = tmp / "b6"
    kok.mkdir()
    with _sahte_adt({"zt_fx": TABL_CANLI_DROP}, kok) as ist6:
        s, d = degerlendir(G, harita, kok, {TABL: TABL_YEREL}, TABL, "BE-16", sap=True)
    kontrol("B6 BE-16 POZİTİF: canlıdaki alan yerelde yok (DROP) → alt süreç rc 1 → FAIL",
            s is not None and s.sonuc == "FAIL" and "check_table_field_drop rc=1" in s.kanit and len(ist6) == 1,
            f"{d} istek={ist6}")
    hepsi = ist5 + ist6
    kontrol("B7 BE-16 istekleri YALNIZ sahte uca gitti (127.0.0.1, beklenen tablo yolu) — canlı SAP'ye istek yok",
            len(hepsi) == 2 and all(h.startswith("127.0.0.1:") and y.startswith("/sap/bc/adt/ddic/tables/zt_fx/source/main")
                                    for _m, y, h in hepsi)
            and not any((tmp / b / ".conn_adt").exists() for b in ("b4", "b5", "b6")),
            f"istekler={hepsi}")


# ═══════════════════════════════════════════════════════════ S: tohum paketi ══
TOHUM_CLS_1 = ("CLASS zcl_tohum DEFINITION PUBLIC.\n  PUBLIC SECTION.\n    METHODS m1.\n    METHODS m2.\nENDCLASS.\n"
               "CLASS zcl_tohum IMPLEMENTATION.\n  METHOD m1.\n    lv = |{ lv_a }|{ lv_b }|.\n  ENDMETHOD.\n"
               "  METHOD m2.\n  ENDMETHOD.\nENDCLASS.\n")
TOHUM_CLS_2 = ("CLASS zcl_tohum DEFINITION PUBLIC.\n  PUBLIC SECTION.\n    \"! Tür\n    TYPES: BEGIN OF ty_s,\n"
               "             f TYPE i,\n           END OF ty_s.\n    TYPES tt_x TYPE STANDARD TABLE OF i WITH EMPTY KEY.\n"
               "    METHODS m1.\n    METHODS m2.\nENDCLASS.\n"
               "CLASS zcl_tohum IMPLEMENTATION.\n  METHOD m1.\n    lv = |{ lv_a }|{ lv_b }|.\n  ENDMETHOD.\n"
               "* m2 açıklaması\n  METHOD m2.\n    DATA lt_x TYPE tt_x.\n    SORT lt_x.\n  ENDMETHOD.\nENDCLASS.\n")
TOHUM_JS_1 = "sap.ui.define([], function () {\n  return {};\n});\n"
TOHUM_JS_2 = ("sap.ui.define([], function () {\n  oModel.read(\"/HeaderSet('1')/_Items\", {});\n"
              "  oModel.callFunction('/F', { urlParameters: { Tarih: null } });\n  return {};\n});\n")
TOHUM_HTML_1 = "<script id=\"sap-ui-bootstrap\" src=\"/sap/public/bc/ui5_ui5/resources/sap-ui-core.js\"></script>\n"
TOHUM_HTML_2 = "<script id=\"sap-ui-bootstrap\" src=\"https://ui5.sap.com/resources/sap-ui-core.js\"></script>\n"
TOHUM_KD_1 = "## Genel Bakis\n\nMetin.\n"
TOHUM_KD_2 = "## Genel Bakis\n\nMetin. [git](#yok-baslik)\n"
TOHUM_HATALAR = {"BE-10b", "BE-85", "BE-87", "FE-01", "FE-46", "FE-47", "DOC-KD-16"}


def _git(kok: Path, *a: str) -> None:
    subprocess.run(["git", "-C", str(kok), "-c", "user.name=fixture", "-c", "user.email=fixture@localhost",
                    "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false", *a],
                   check=True, capture_output=True)


def s_vektorleri(G, tmp: Path) -> None:
    kok = tmp / "tohum"
    kok.mkdir()
    try:
        _git(kok, "init", "-q")
    except Exception as e:
        for ad in ("S1", "S2", "S3", "S4", "S5"):
            ATLA.append((ad, f"git yok ({type(e).__name__})"))
        return
    yollar = {"pkg/classes/zcl_tohum.clas.abap": (TOHUM_CLS_1, TOHUM_CLS_2),
              "app/webapp/controller/Main.controller.js": (TOHUM_JS_1, TOHUM_JS_2),
              "app/webapp/index.html": (TOHUM_HTML_1, TOHUM_HTML_2),
              "app/docs/KD-TOHUM.md": (TOHUM_KD_1, TOHUM_KD_2)}
    dosyalari_yaz(kok, {r: v[0] for r, v in yollar.items()})
    _git(kok, "add", "-A")
    _git(kok, "commit", "-q", "-m", "taban")
    dosyalari_yaz(kok, {r: v[1] for r, v in yollar.items()})
    _git(kok, "add", "-A")
    _git(kok, "commit", "-q", "-m", "hatalar")
    rc, out = kos(G, ["--repo", str(kok), "--diff", "HEAD~1..HEAD", "--kind", "auto"])
    t = tablo(out)
    yakalanan = {i for i in TOHUM_HATALAR if t.get(i, "").startswith("FAIL")}
    kontrol(f"S1 tohum paketi: {len(TOHUM_HATALAR)} bilinen hatanın hepsi FAIL + exit 1 (blok BE-10b)",
            yakalanan == TOHUM_HATALAR and rc == 1,
            f"rc={rc} kaçan={sorted(TOHUM_HATALAR - yakalanan)}")
    kontrol("S2 önceden var olan BE-47 (değişmeyen satır) diff kipinde WARN '(önceden var)'",
            t.get("BE-47", "").startswith("WARN") and "önceden var" in t.get("BE-47", ""), t.get("BE-47", "YOK"))
    rc2, out2 = kos(G, ["--repo", str(kok), "--files", "pkg/classes/zcl_tohum.clas.abap", "--kind", "backend"])
    t2 = tablo(out2)
    kontrol("S3 `--files` kipinde önceden var olan BE-47 FAIL + KAPSAM BEYANI bunu söyler",
            t2.get("BE-47", "").startswith("FAIL") and "önceden var olan ihlaller de FAIL sayılır" in out2,
            t2.get("BE-47", "YOK"))
    kontrol("S4 BE-10b satırı `FAIL (BLOK)` + ENGELLEYİCİ satırı",
            t.get("BE-10b", "").startswith("FAIL (BLOK)") and "ENGELLEYİCİ: BE-10b" in out, t.get("BE-10b", "YOK"))
    kontrol("S5 tablo başlığı altında kanonik hüküm satırı + KAPSAM BEYANI",
            G.HUKUM_SATIRI in out and "### KAPSAM BEYANI" in out and "ÇÜRÜTÜLDÜ" in G.HUKUM_SATIRI, out[:200])


# ════════════════════════════════════════ D: diff kipi düzeltme turu (2026-10-18) ══
KIRLI_ARA = SINIF_ARA.replace("{ARA}", "* metotlar arası\n")


def _depo(tmp: Path, ad: str) -> Path | None:
    kok = tmp / ad
    kok.mkdir()
    try:
        _git(kok, "init", "-q")
    except Exception as e:
        ATLA.append((ad, f"git yok ({type(e).__name__})"))
        return None
    return kok


def _commit(kok: Path, dosyalar: dict[str, str], mesaj: str) -> None:
    dosyalari_yaz(kok, dosyalar)
    _git(kok, "add", "-A")
    _git(kok, "commit", "-q", "-m", mesaj)


def d_vektorleri(G, tmp: Path) -> None:
    # S6/S7 (F2): tek ref = ref ↔ çalışma ağacı → İZLENMEYEN yeni dosya girer, gitignore'lu girmez
    kok = _depo(tmp, "izlenmeyen")
    if kok:
        _commit(kok, {".gitignore": "yoksay/\n", "x.txt": "a\n"}, "taban")
        dosyalari_yaz(kok, {"p/classes/zcl_t.clas.abap": KIRLI_ARA, "yoksay/classes/zcl_y.clas.abap": KIRLI_ARA})
        rc, out = kos(G, ["--repo", str(kok), "--diff", "HEAD", "--kind", "backend", "--ids", "BE-10b"])
        t = tablo(out)
        kontrol("S6 `--diff HEAD`: izlenmeyen kirli sınıf girer → BE-10b FAIL (BLOK) exit 1 + beyan 'izlenmeyen yeni dosya 1'",
                rc == 1 and t.get("BE-10b", "").startswith("FAIL (BLOK)") and "izlenmeyen yeni dosya 1" in out,
                f"rc={rc} {t.get('BE-10b', 'YOK')[:80]}")
        kontrol("S7 NEGATİF: gitignore'lu izlenmeyen dosya girmez (girdi 1 dosya)",
                "· 1 dosya ·" in out and "yoksay/" not in t.get("BE-10b", ""), out[:200])
    # S8/S9/S10 (F6 · F8 tum_dosya · F10): iki commit'lik depo
    kok = _depo(tmp, "diffdepo")
    if kok:
        v0 = XMLNS + "  <Text text=\"a\"/>\n</mvc:View>\n"
        v1 = XMLNS + "  <Text text=\"a\"/>\n  <Table>\n    <columns>\n      <Column/>\n    </columns>\n  </Table>\n</mvc:View>\n"
        eski_tablo = XMLNS + "  <Table>\n    <columns>\n      <Column/>\n    </columns>\n  </Table>\n  <Text text=\"a\"/>\n</mvc:View>\n"
        std0 = "  METHOD m.\n    lv = 1.\n  ENDMETHOD.\n"
        bosluk0 = "  METHOD m.\n    lv = 1.\n  ENDMETHOD.\n"
        _commit(kok, {"a/webapp/view/List.view.xml": v0, "a/webapp/view/OldList.view.xml": eski_tablo,
                      "p/classes/cl_gui_std.clas.abap": std0, "p/classes/zcl_t.clas.abap": KIRLI_ARA,
                      "a b/classes/zcl_b.clas.abap": bosluk0}, "taban")
        _commit(kok, {"a/webapp/view/List.view.xml": v1,
                      "a/webapp/view/OldList.view.xml": eski_tablo.replace("text=\"a\"", "text=\"b\""),
                      "p/classes/cl_gui_std.clas.abap": std0.replace("lv = 1", "lv = 2"),
                      "p/classes/zcl_t.clas.abap": KIRLI_ARA.replace("gövde yorumu serbest", "gövde yorumu değişti"),
                      "a b/classes/zcl_b.clas.abap": bosluk0.replace("lv = 1.", "lv = |{ a }|{ b }|.")}, "degisim")
        rc, out = kos(G, ["--repo", str(kok), "--diff", "HEAD~1..HEAD", "--kind", "frontend", "--ids", "FE-13"])
        parcalar = tablo(out).get("FE-13", "").split(" · ")
        yeni_t = next((x for x in parcalar if "a/webapp/view/List.view.xml:" in x), "YOK")
        eski_t = next((x for x in parcalar if "a/webapp/view/OldList.view.xml:" in x), "YOK")
        kontrol("S8 FE-13 (F6): diff'te YENİ eklenen m.Table gerçek satırında FAIL bulgusu (`List.view.xml:3`, '(önceden var)' değil)",
                tablo(out).get("FE-13", "").startswith("FAIL") and "List.view.xml:3 " in yeni_t and "önceden var" not in yeni_t,
                f"{yeni_t[:140]!r}")
        kontrol("S8n NEGATİF (F6): önceden var olan m.Table (yalnız başka satır değişti) → '(önceden var)' WARN'a iner",
                "OldList.view.xml:2 " in eski_t and "önceden var" in eski_t, f"{eski_t[:160]!r}")
        rc, out = kos(G, ["--repo", str(kok), "--diff", "HEAD~1..HEAD", "--kind", "backend", "--ids", "BE-01,BE-10b,BE-47"])
        t = tablo(out)
        kontrol("S8b BE-01 (F6): standart adlı dosyaya diff'te dokunmak → dosya düzeyi FAIL (1. satır değişmese de)",
                t.get("BE-01", "").startswith("FAIL") and "cl_gui_std.clas.abap dosya standart" in t.get("BE-01", "")
                and "önceden var" not in t.get("BE-01", ""), t.get("BE-01", "YOK")[:160])
        kontrol("S9 tum_dosya (F8): BE-10b bandı DEĞİŞMEYEN satırda, dosya başka yerden değişti → yine FAIL (BLOK)",
                t.get("BE-10b", "").startswith("FAIL (BLOK)") and "önceden var" not in t.get("BE-10b", ""),
                t.get("BE-10b", "YOK")[:160])
        kontrol("S10 boşluklu yol (F10): `+++ b/a b/…\\t` TAB'ı sökülür → yeni BE-47 FAIL (WARN'a inmez)",
                t.get("BE-47", "").startswith("FAIL") and "a b/classes/zcl_b.clas.abap:2" in t.get("BE-47", ""),
                t.get("BE-47", "YOK")[:160])
    gy = getattr(G, "_git_yolu", None)      # eski koda karşı koşulabilsin (yoksa vektör düşer, fixture çökmez)
    kontrol("S11 `_git_yolu`: TAB eki + C-tırnaklı yol (`\"b/a\\\"b.abap\"`) düz yola çevrilir",
            gy is not None and gy("b/a b/x.abap\t") == "b/a b/x.abap" and gy('"b/a\\"b\\\\c.abap"') == 'b/a"b\\c.abap'
            and gy("b/x.abap") == "b/x.abap",
            "yok" if gy is None else f"{gy('b/a b/x.abap' + chr(9))!r} {gy(chr(34) + 'b/a' + chr(92) + chr(34) + 'b' + chr(34))!r}")
    # S12 (F15c): iki uçlu aralıkta kardeşler SAĞ ucun ağacından okunur, çalışma ağacından değil
    kok = _depo(tmp, "kardes")
    if kok:
        i18n = {"a/webapp/i18n/i18n.properties": "a=A\n", "a/webapp/i18n/i18n_tr.properties": "a=A\n"}
        _commit(kok, {**i18n, VIEW: XMLNS + "</mvc:View>\n"}, "taban")
        _commit(kok, {VIEW: XMLNS + "  <Text text=\"{i18n>yeni}\"/>\n</mvc:View>\n"}, "anahtar eksik")
        dosyalari_yaz(kok, {k: v + "yeni=Y\n" for k, v in i18n.items()})       # ağaçta var, HEAD'de YOK
        rc, out = kos(G, ["--repo", str(kok), "--diff", "HEAD~1..HEAD", "--kind", "frontend", "--ids", "FE-11"])
        t = tablo(out)
        kontrol("S12 `--diff A..B`: i18n anahtarı B'de yok, çalışma ağacında var → FE-11 FAIL (kardeş B ağacından)",
                t.get("FE-11", "").startswith("FAIL") and "`yeni` tanımsız" in t.get("FE-11", ""), t.get("FE-11", "YOK")[:160])
        rc, out = kos(G, ["--repo", str(kok), "--diff", "HEAD~1", "--kind", "frontend", "--ids", "FE-11"])
        kontrol("S12n NEGATİF: tek ref `HEAD~1` (çalışma ağacına karşı) — kardeş ağaçtan, `yeni` tanımlı → FE-11 PASS",
                tablo(out).get("FE-11", "").startswith("PASS"), tablo(out).get("FE-11", "YOK")[:160])


# ═══════════════════════════════════════════════════════ V: --verify-report ══
def v_vektorleri(G, tmp: Path) -> None:
    kok = tmp / "verify"
    dosyalari_yaz(kok, {CLS: "    lv = |{ lv_a }|{ lv_b }|.\n    DATA lv_t TYPE char40.\n"})
    taban = ["--repo", str(kok), "--files", CLS, "--kind", "backend", "--ids", "BE-47,BE-35"]
    bas = "| ID | Sınıf | Sonuç | Kanıt |\n|---|---|---|---|\n"

    def dene(ad, govde, beklenen_rc, isaret, aciklama, baslik=None):
        r = kok / f"{ad}.md"
        r.write_bytes(((baslik or bas) + govde).encode("utf-8"))
        rc, out = kos(G, taban + ["--verify-report", str(r)])
        ok = rc == beklenen_rc and all(x in out for x in isaret)
        kontrol(f"{ad} {aciklama}", ok, f"rc={rc} beklenen={beklenen_rc} · {out[out.find('### --verify'):][:260]!r}")

    tam47 = "| BE-47 | A | FAIL→F1 | satır 1 şablonda kaçışsız `}|{` |\n"
    tam35 = "| BE-35 | A | PASS | char40 güvenli aralıkta |\n"
    dene("V1", tam47 + tam35, 0, ["- satır yok: 0", "- kanıtsız: 0"], "tam rapor → exit 0")
    dene("V2", tam47, 1, ["- satır yok: 1 → BE-35", "RAPOR EKSİK: satır yok"], "satır eksik → exit 1 + kategori")
    dene("V3", tam47 + "| BE-35 | A | ELLE | |\n", 1, ["- ELLE: 1 → BE-35"], "ELLE bırakılmış → exit 1")
    dene("V4", "| BE-47 | A | PASS | bence sorun yok |\n" + tam35, 1, ["- ÇELİŞKİ: 1 → BE-47"], "program A-FAIL, rapor PASS → ÇELİŞKİ")
    dene("V5", "| BE-47 | A | ÇÜRÜTÜLDÜ | `}|{` literal içinde, şablon değil; derleme kanıtı ekte |\n" + tam35, 0,
         ["- ÇELİŞKİ: 0", "ÇÜRÜTÜLDÜ — korpus kalibrasyon adayı (1", "BE-47 (program: FAIL)"],
         "kanıtlı ÇÜRÜTÜLDÜ kabul + kalibrasyon listesinde")
    dene("V6", "| BE-47 | A | ÇÜRÜTÜLDÜ | |\n" + tam35, 1, ["- kanıtsız: 1 → BE-47"], "kanıtsız ÇÜRÜTÜLDÜ reddedilir")
    dene("V7", "| BE-47 | A | BULGU | satır 1 |\n" + tam35, 1, ["- hükümsüz: 1 → BE-47"], "sözlük dışı kelime → hükümsüz")
    dene("V8", "| BE-47 | A | FAIL→F1 | |\n" + tam35, 1, ["- kanıtsız: 1 → BE-47"], "yalnız `FAIL→F1` kanıt sayılmaz")
    # F4: hüküm YALNIZ hüküm sütunundan — kanıttaki "FAIL"/"pass" kelimesi hüküm değildir
    dene("V10", "| BE-47 | A | PASS | program FAIL dedi ama bence sorun yok |\n" + tam35, 1, ["- ÇELİŞKİ: 1 → BE-47"],
         "hüküm PASS, kanıtta 'FAIL' kelimesi → ÇELİŞKİ (kanıt hüküm sayılmaz)")
    dene("V11", tam47 + "| BE-35 | A | Tamam | elle değil, pass koşulu sağlandı |\n", 1, ["- hükümsüz: 1 → BE-35"],
         "hüküm 'Tamam', kanıtta 'pass'/'elle' → hükümsüz")
    dene("V12", "| BE-47 | FAIL->F1 | A | satır 1 şablonda kaçışsız |\n| BE-35 | PASS | A | char40 güvenli aralıkta |\n", 0,
         ["- satır yok: 0", "- hükümsüz: 0", "- bağsız FAIL: 0", "- ÇELİŞKİ: 0"],
         "başlıkta sütun sırası farklı (| ID | Hüküm | Sınıf | Kanıt |) → hüküm sütunu ADINDAN bulunur; `FAIL->F1` ASCII bağ",
         baslik="| ID | Hüküm | Sınıf | Kanıt |\n|---|---|---|---|\n")
    # F11: A-FAIL'i ÇÜRÜTÜLDÜ dışında yumuşatmak = ÇELİŞKİ
    dene("V13", "| BE-47 | A | UYGULANMAZ | bu dosya kapsam dışı sayıldı |\n" + tam35, 1, ["- ÇELİŞKİ: 1 → BE-47 (rapor: UYGULANMAZ)"],
         "program A-FAIL, rapor UYGULANMAZ → ÇELİŞKİ")
    dene("V14", "| BE-47 | A | ÖLÇÜLEMEDİ | sap yok dedim |\n" + tam35, 1, ["- ÇELİŞKİ: 1 → BE-47 (rapor: ÖLÇÜLEMEDİ)"],
         "program A-FAIL, rapor ÖLÇÜLEMEDİ → ÇELİŞKİ")
    dene("V15", "| BE-47 | A | WARN | önemsiz gördüm |\n" + tam35, 1, ["- ÇELİŞKİ: 1 → BE-47 (rapor: WARN)"],
         "program A-FAIL, rapor WARN → ÇELİŞKİ")
    # F15b: çıplak FAIL geçersiz — sözleşme FAIL→F<n>
    dene("V16", "| BE-47 | A | FAIL | satır 1 şablonda kaçışsız |\n" + tam35, 1, ["- bağsız FAIL: 1 → BE-47", "RAPOR EKSİK: bağsız FAIL"],
         "çıplak FAIL (bulguya bağsız) → 'bağsız FAIL' eksikliği")
    # #433: kimlik ID sütunundan, hücrenin başındaki TEK kimlik; birleşik satır eşlenmez ama adlandırılır
    dene("V17", "| BE-47 (şablon) | A | FAIL→F1 | satır 1 şablonda kaçışsız |\n"
                "| [BE-35](bug-checklist-backend.md#BE-35) | A | PASS | char40 güvenli aralıkta |\n", 0,
         ["- satır yok: 0", "- birleşik satır: 0", "- ÇELİŞKİ: 0"],
         "açıklamalı (`BE-47 (şablon)`) ve bağlantılı (`[BE-35](…#BE-35)`) kimlik tanınır → exit 0")
    dene("V18", "| 1 | BE-47 | A | FAIL→F1 | satır 1 şablonda kaçışsız |\n| 2 | BE-35 | A | PASS | char40 güvenli aralıkta |\n", 0,
         ["- satır yok: 0", "- hükümsüz: 0", "- ÇELİŞKİ: 0"],
         "önde `#` sütunu (| # | ID | … |) → kimlik başlıktaki ID sütunundan okunur",
         baslik="| # | ID | Sınıf | Sonuç | Kanıt |\n|---|---|---|---|---|\n")
    dene("V19", "| BE-47 / BE-35 | A | FAIL→F1 | satır 1 şablonda kaçışsız |\n", 1,
         ["- satır yok: 0", "- birleşik satır: 2 → BE-35, BE-47", "RAPOR EKSİK: birleşik satır"],
         "birleşik satır → 'satır yok' DEĞİL 'birleşik satır' (adı konur, exit 1)")
    dene("V20", "| BE-47 / BE-35 | A | FAIL→F1 | satır 1 şablonda kaçışsız |\n" + tam35, 1,
         ["- birleşik satır: 1 → BE-47", "RAPOR EKSİK: birleşik satır"],
         "NEGATİF (sahte PASS koruması): birleşik satır hiçbir maddeye eşlenmez — ayrı satırı olan BE-35 geçer, BE-47 eksik")
    # PR #444 F1: kısaltılmış birleşik yazım (tam kimlik + ayraç + çıplak sonek) da birleşiktir — İLK kimliğe eşlenmez
    for ad, hucre, beklenen in (("V21a", "BE-10a/b", ["BE-10a", "BE-10b"]),
                                ("V21b", "BE-01,03,10a", ["BE-01", "BE-03", "BE-10a"]),
                                ("V21c", "BE-22..25", ["BE-22", "BE-23", "BE-24", "BE-25"]),
                                ("V21d", "DOC-KD-01…03", ["DOC-KD-01", "DOC-KD-02", "DOC-KD-03"]),
                                ("V21e", "FE-02, 03, 04", ["FE-02", "FE-03", "FE-04"]),
                                ("V21f", "BE-52/53/54", ["BE-52", "BE-53", "BE-54"])):
        mid, kim = G._id_hucresi(hucre)
        kontrol(f"{ad} kısaltılmış birleşik `{hucre}` → eşlenmez, açılır {beklenen}",
                mid is None and kim == beklenen, f"mid={mid} kimlikler={kim}")
    for ad, hucre in (("V21g", "BE-04 (decimal)"), ("V21h", "BE-12 / ATC"), ("V21i", "BE-10b – canlı PUT")):
        mid, kim = G._id_hucresi(hucre)
        kontrol(f"{ad} NEGATİF: açıklamalı `{hucre}` kısaltma SAYILMAZ → tek kimlik",
                mid == hucre.split()[0] and kim == [mid], f"mid={mid} kimlikler={kim}")
    r = kok / "V22.md"
    r.write_bytes((bas + "| BE-35/47 | A | FAIL→F1 | satır 1 şablonda kaçışsız |\n").encode("utf-8"))
    rc, out = kos(G, taban + ["--verify-report", str(r)])
    kontrol("V22 uçtan uca kısaltılmış birleşik `BE-35/47` → 'birleşik satır: 2', 'satır yok: 0'",
            rc == 1 and "- birleşik satır: 2 → BE-35, BE-47" in out and "- satır yok: 0" in out,
            f"rc={rc} · {out[out.find('### --verify'):][:260]!r}")
    # PR #444 F2: ID'siz başlıklı / başlıksız tablo kapsama tablosunun sütun indeksini ve gevşek okumasını DEVRALMAZ
    sistem = ("| Madde | Neden | Kim |\n|---|---|---|\n| BE-47 canlı PUT | yerelde ölçülemez | gateway |\n")
    dene("V23", tam47 + tam35 + "\n## Sistemde kalan doğrulamalar\n" + sistem, 0,
         ["- satır yok: 0", "- hükümsüz: 0"],
         "NEGATİF (tabana göre gerileme): kapsama + şablonun 'Sistemde kalan doğrulamalar' tablosu → exit 0")
    dene("V24", tam47 + tam35 + sistem, 0, ["- hükümsüz: 0"],
         "boş satırsız BİTİŞİK ID'siz başlıklı tablo (kendi `|---|` ayracıyla) → kapsama satırını ezmez")
    dene("V25", tam47 + tam35 + "\n| BE-47 canlı PUT | yerelde ölçülemez | gateway |\n", 0, ["- hükümsüz: 0"],
         "boş satırla ayrılmış BAŞLIKSIZ blok → katı okuma (yalnız-kimlik hücresi), gevşek okuma devralınmaz")
    dene("V26", "| BE-47 | A | FAIL→F1 | satır 1 şablonda kaçışsız |\n" + tam35, 0, ["- satır yok: 0"],
         "KONTROL (taban uyumu): ID'siz başlıklı tabloda (| Madde | Sınıf | Hüküm | Kanıt |) yalnız-kimlik satırı okunur",
         baslik="| Madde | Sınıf | Hüküm | Kanıt |\n|---|---|---|---|\n")
    # PR #444 re-gate (BE-77): katı kipte (ID'siz başlık / başlıksız) de birden çok kimlik = "birleşik satır";
    # açıklamalı TEK kimlik katı kipte okunmaz → "satır yok" (ölçülen davranış, metinde böyle yazılı)
    madde_bas = "| Madde | Sınıf | Hüküm | Kanıt |\n|---|---|---|---|\n"
    dene("V27", "| BE-35/47 | A | FAIL→F1 | satır 1 şablonda kaçışsız |\n", 1,
         ["- satır yok: 0", "- birleşik satır: 2 → BE-35, BE-47"],
         "ID'siz başlıklı tabloda kısaltılmış birleşik → 'birleşik satır' (satır yok DEĞİL)", baslik=madde_bas)
    dene("V27b", "| BE-47 / BE-35 | A | FAIL→F1 | satır 1 şablonda kaçışsız |\n", 1,
         ["- satır yok: 0", "- birleşik satır: 2 → BE-35, BE-47"],
         "BAŞLIKSIZ tabloda birleşik → 'birleşik satır'", baslik="Hüküm tablosu (başlıksız):\n\n")
    dene("V28", "| BE-47 (şablon) | A | FAIL→F1 | satır 1 şablonda kaçışsız |\n" + tam35, 1,
         ["- satır yok: 1 → BE-47", "- birleşik satır: 0"],
         "KONTROL: ID'siz başlıklı tabloda açıklamalı TEK kimlik okunmaz → 'satır yok' (birleşik DEĞİL)", baslik=madde_bas)
    # PR #444 re-gate F2-LOW: ardından metin gelen farklı haneli sonek açıklamadır, kısaltma değil (kural: V31–V33 üstü)
    for ad, hucre in (("V29a", "BE-12, 3 dosya"), ("V29b", "BE-10 – 2026-11-15 vakası"), ("V29c", "FE-12 / 2. tur")):
        mid, kim = G._id_hucresi(hucre)
        kontrol(f"{ad} NEGATİF: `{hucre}` kısaltma SAYILMAZ → tek kimlik",
                mid == hucre.split()[0].rstrip(",") and kim == [mid], f"mid={mid} kimlikler={kim[:4]} ({len(kim)})")
    mid, kim = G._id_hucresi("DOC-FS-01…03 (02a dahil)")
    kontrol("V29d KONTROL: sonekten sonra açıklama parantezi → grup yine birleşik (korpusta ölçülen biçim)",
            mid is None and kim == ["DOC-FS-01", "DOC-FS-02", "DOC-FS-03"], f"mid={mid} kimlikler={kim}")
    # aralık tavanı: aşırı geniş aralık AÇILMAZ — iki uç kimlik, birleşik (rc 1 korunur, süre sınırlı)
    mid, kim = G._id_hucresi("BE-01..5000")
    kontrol("V30a aralık tavanı: `BE-01..5000` açılmaz → mid None, yalnız iki uç",
            mid is None and kim == ["BE-01", "BE-5000"], f"mid={mid} kimlik sayısı={len(kim)}")
    mid, kim = G._id_hucresi("BE-1..201")
    kontrol("V30b KONTROL sınır: `BE-1..201` (fark 200 = tavan) açılır → 201 kimlik",
            mid is None and len(kim) == 201, f"mid={mid} kimlik sayısı={len(kim)}")
    # PR #444 F3/F4 (lider kuralı, belirsizlikte GRUP): 1 aralık daima grup · 2a sonek ardından hücre sonu / ayraç /
    # kapanış süsü-noktalama (önünde boşluk olabilir; `.` yalnız ardından sözcük gelmiyorsa) → grup · 2b harfli sonek
    # → grup · 2c ardından metin ya da `(` → hane eşitse grup, değilse tek kimlik + açıklama.
    # Biçim × tablo türü UÇTAN UCA: satır 1 biçim hücresi, satır 2 (grupta) ikinci kimliğin kendi satırı. Grupta İLK
    # kimlik yalnız birleşik satırda geçer → `birleşik satır: 1 → <ilk>` (F3 sahte PASS'ında ilk kimlik eşlenir, rc 0).
    uk = tmp / "verify-bicim"
    dosyalari_yaz(uk, {CLS: "CLASS zcl_t IMPLEMENTATION.\nENDCLASS.\n", JS: "sap.ui.define([], function () {});\n",
                       "d/docs/FS-T.md": "# FS\n\nmetin\n"})
    turu = {"BE": ("backend", CLS), "FE": ("frontend", JS), "DOC": ("doc", "d/docs/FS-T.md")}
    tablolar = (("id", "| ID | Sınıf | Hüküm | Kanıt |\n|---|---|---|---|\n"),
                ("madde", "| Madde | Sınıf | Hüküm | Kanıt |\n|---|---|---|---|\n"),
                ("basliksiz", "Hüküm tablosu:\n\n"))
    sag = " | C | UYGULANMAZ | bu madde bu dosyaya uygulanmaz çünkü sınıf boş |\n"

    def bicim(ad, hucre, ids, grup):
        kind, dosya = turu[ids[0].split("-")[0]]
        for tad, bas_ in tablolar:
            r = uk / f"{ad}-{tad}.md"
            r.write_bytes((bas_ + f"| {hucre}{sag}" + (f"| {ids[1]}{sag}" if grup else "")).encode("utf-8"))
            rc, out = kos(G, ["--repo", str(uk), "--files", dosya, "--kind", kind, "--ids", ",".join(ids),
                              "--verify-report", str(r)])
            if grup:
                brc, isaret, ne = 1, ["- satır yok: 0", f"- birleşik satır: 1 → {ids[0]}"], "birleşik satır"
            elif tad == "id":
                brc, isaret, ne = 0, ["- satır yok: 0", "- birleşik satır: 0"], "eşlendi (tek kimlik + açıklama)"
            else:
                brc, isaret, ne = 1, [f"- satır yok: 1 → {ids[0]}", "- birleşik satır: 0"], "satır yok (katı tablo)"
            kontrol(f"{ad}/{tad} `{hucre}` → {ne}", rc == brc and all(x in out for x in isaret),
                    f"rc={rc} beklenen={brc} · {out[out.find('### --verify'):][:220]!r}")

    for ad, hucre, ids in (("V31a", "`BE-10a/b`", ["BE-10a", "BE-10b"]),           # F3 (kapı ölçümü)
                           ("V31b", "**BE-10a/b**", ["BE-10a", "BE-10b"]),
                           ("V31c", "BE-10a/b:", ["BE-10a", "BE-10b"]),
                           ("V31d", "BE-10a/b ortak kanıt", ["BE-10a", "BE-10b"]),   # 2b
                           ("V31e", "BE-10a/b.", ["BE-10a", "BE-10b"]),
                           ("V31f", "BE-10a/b · canlı", ["BE-10a", "BE-10b"]),
                           ("V31g", "BE-22..25:", ["BE-22", "BE-25"]),
                           ("V31h", "BE-22..25 *(ATC)*", ["BE-22", "BE-25"]),
                           ("V31i", "BE-01,03 ortak kanıt", ["BE-01", "BE-03"]),     # 2c eşit hane
                           ("V31j", "DOC-CR-04/05 ZSD001 zinciri", ["DOC-CR-04", "DOC-CR-05"])):   # korpus biçimi (2c eşit hane)
        bicim(ad, hucre, ids, True)
    for ad, hucre, ids in (("V33a", "BE-12 / 2 (ikinci tur)", ["BE-12"]),            # F4 (2c farklı hane)
                           ("V33b", "BE-12 – 3 (ATC)", ["BE-12"]),
                           ("V33c", "BE-12, 3 (dosya)", ["BE-12"]),
                           ("V33d", "FE-12 / 2 (tur)", ["FE-12"]),
                           ("V33e", "BE-12, 3 dosya", ["BE-12"]),                    # F2
                           ("V33f", "FE-12 / 2. tur", ["FE-12"])):                   # F2 + `.` sıra sayısı
        bicim(ad, hucre, ids, False)
    # Kural dalı başına birim vektör (her dalın mutasyon kipi bunları düşürür)
    for ad, hucre, beklenen in (
            ("V32a", "BE-9..12 ortak kanıt", ["BE-9", "BE-10", "BE-11", "BE-12"]),   # 1: aralık, hane farkına bakılmaz
            ("V32b", "`BE-12,3`", ["BE-12", "BE-3"]),                                 # 2a: kapanış süsü
            ("V32c", "BE-12, 3 · canlı", ["BE-12", "BE-3"]),                          # 2a: önünde boşluklu kapanış
            ("V32d", "BE-01,3.", ["BE-01", "BE-3"]),                                  # 2a: sonda `.`
            ("V32e", "_BE-12,3_", ["BE-12", "BE-3"]),                                 # 2a: `_` kapanış (sınır dahil)
            ("V32f", "_BE-10a/b_", ["BE-10a", "BE-10b"]),                             # sınır: `_` sözcük sayılmaz
            ("V32g", "BE-01,03. ortak", ["BE-01", "BE-03"])):                         # `.`+sözcük → 2c eşit hane
        mid, kim = G._id_hucresi(hucre)
        kontrol(f"{ad} `{hucre}` → grup {beklenen}", mid is None and kim == beklenen, f"mid={mid} kimlikler={kim}")
    rc, out = kos(G, taban + ["--verify-report", str(kok / "yok-rapor.md")])
    kontrol("V9 okunamayan rapor → exit 2 [PROGRAM KOŞMADI] (eksiklik DEĞİL)",
            rc == 2 and "[PROGRAM KOŞMADI]" in out, f"rc={rc} {out[-160:]!r}")


# ═════════════════════════════════════════════════════════════ X: exit kodları ══
def x_vektorleri(G, tmp: Path) -> None:
    rc, out = kos(G, [])
    kontrol("X1 argümansız → exit 2 (kullanım)", rc == 2, f"rc={rc}")
    rc, out = kos(G, ["--repo", str(tmp / "yok-dizin"), "--files", "a.abap"])
    kontrol("X2 --repo dizin değil → exit 2", rc == 2, f"rc={rc}")
    bozuk = tmp / "bozuk.yaml"
    bozuk.write_bytes("maddeler:\n  - id: BE-01\n    bu satır ayrıştırılamaz\n".encode("utf-8"))
    (tmp / "x").mkdir(exist_ok=True)
    dosyalari_yaz(tmp / "x", {CLS: "    lv = 1.\n"})
    rc, out = kos(G, ["--repo", str(tmp / "x"), "--files", CLS, "--harita", str(bozuk)])
    kontrol("X3 bozuk map (normal kip) → exit 2 [PROGRAM KOŞMADI]", rc == 2 and "[PROGRAM KOŞMADI]" in out, f"rc={rc} {out[:160]!r}")
    rc, out = kos(G, ["--harita-denetim", "--harita", str(tmp / "olmayan.yaml")])
    kontrol("X4 eksik map (--harita-denetim) → exit 2 [PROGRAM KOŞMADI]", rc == 2 and "[PROGRAM KOŞMADI]" in out, f"rc={rc} {out[:160]!r}")
    asil = G.girdileri_topla

    def patla(*_a, **_k):
        raise ZeroDivisionError("enjekte")
    G.girdileri_topla = patla
    try:
        rc, out = kos(G, ["--repo", str(tmp / "x"), "--files", CLS])
    finally:
        G.girdileri_topla = asil
    kontrol("X5 beklenmeyen istisna → exit 2 `[PROGRAM KOŞMADI] ZeroDivisionError: enjekte`",
            rc == 2 and "[PROGRAM KOŞMADI] ZeroDivisionError: enjekte" in out, f"rc={rc} {out[:160]!r}")
    tampon = io.StringIO()
    with contextlib.redirect_stdout(tampon):
        rc = G.main(["--help"])
    yardim = " ".join(tampon.getvalue().split())
    kontrol("X6 --help hüküm sözlüğünü + tek itiraz yolu kuralını basar, exit 0", rc == 0 and "FAIL→F<n>" in yardim
            and "ÇÜRÜTÜLDÜ" in yardim and "ÇELİŞKİ" in yardim and "bağsız FAIL" in yardim, f"rc={rc}")
    # F1: kullanım hatası sessiz "Uygulanan 0 / exit 0" DEĞİL
    rc, out, err = kos3(G, ["--repo", str(tmp / "x"), "--files", "p/classes/yok.clas.abap"])
    kontrol("X7 `--files` olmayan dosya → exit 2 `KULLANIM HATASI: dosya yok` (tablo basılmaz)",
            rc == 2 and "KULLANIM HATASI: dosya yok" in err and "kapsama tablosu" not in out, f"rc={rc} {err[:120]!r}")
    rc, out, err = kos3(G, ["--repo", str(tmp / "x"), "--files", CLS, "--ids", "BE-10B"])
    kontrol("X8 `--ids BE-10B` (büyük/küçük harf yanlış) → exit 2 bilinmeyen kimlik",
            rc == 2 and "bilinmeyen kimlik: BE-10B" in err, f"rc={rc} {err[:120]!r}")
    # Ö1 (bug-gate 2026-10-18): verilmiş ama BOŞ liste filtreyi kaldırıp TÜM maddeleri koşturuyordu
    sonuclar = [kos3(G, ["--repo", str(tmp / "x"), "--files", CLS, "--ids", v]) for v in (",", " , ", "")]
    kontrol("X8b `--ids \",\"` / `\" , \"` / `\"\"` (boş liste) → exit 2 `boş kimlik listesi` (tablo basılmaz)",
            all(rc == 2 and "boş kimlik listesi" in err and "kapsama tablosu" not in out for rc, out, err in sonuclar),
            repr([(rc, err[:80]) for rc, _o, err in sonuclar]))
    rc, out, err = kos3(G, ["--repo", str(tmp / "x"), "--files", CLS, "--ids", "BE-10b", "--kind", "frontend"])
    kontrol("X9 `--ids BE-10b --kind frontend` → exit 2 (kimlik kind kapsamında değil)",
            rc == 2 and "kapsamında değil" in err, f"rc={rc} {err[:120]!r}")
    rc, out, err = kos3(G, ["--repo", str(tmp / "x"), "--files", CLS, "--ids", "BE-10b"])
    kontrol("X9n NEGATİF: geçerli `--ids BE-10b` + var olan dosya → kullanım hatası YOK (exit 0)",
            rc == 0 and "KULLANIM HATASI" not in err and "### KAPSAM BEYANI" in out, f"rc={rc} {err[:120]!r}")
    # F3: madde kontrolü çökmesi — blok maddede exit 2, değilse ÖLÇÜLEMEDİ + beyan sayımı
    dosyalari_yaz(tmp / "x", {CLS: "    lv = |{ a }|{ b }|.\n"})

    def cokertici(d, c):
        raise KeyError("enjekte")
    for ad, kontrol_adi, mid, beklenen_rc in (("X10", "be10b_yorum_bandi", "BE-10b", 2), ("X11", "be47_template_pipe", "BE-47", 0)):
        asil = G.KONTROLLER[kontrol_adi]
        G.KONTROLLER[kontrol_adi] = cokertici
        try:
            rc, out = kos(G, ["--repo", str(tmp / "x"), "--files", CLS, "--ids", mid])
        finally:
            G.KONTROLLER[kontrol_adi] = asil
        satir = tablo(out).get(mid, "YOK")
        ok = rc == beklenen_rc and satir.startswith("ÖLÇÜLEMEDİ") and "kontrol çöktü (KeyError" in satir \
            and f"- Kontrol çöktü: 1 dosya ({mid} → ÖLÇÜLEMEDİ" in out
        if beklenen_rc == 2:
            ok = ok and f"[PROGRAM KOŞMADI] blok madde kontrolü çöktü: {mid}" in out
        else:
            ok = ok and "[PROGRAM KOŞMADI]" not in out
        kontrol(f"{ad} {mid} kontrolü çöker → ÖLÇÜLEMEDİ + 'Kontrol çöktü: 1' + exit {beklenen_rc}"
                + (" [PROGRAM KOŞMADI] (blok madde)" if beklenen_rc == 2 else " (blok değil)"), ok, f"rc={rc} {satir[:90]!r}")
    rc, out = kos(G, ["--repo", str(tmp / "x"), "--files", CLS, "--ids", "BE-47"])
    kontrol("X11n NEGATİF: çökme yokken beyan 'Kontrol çöktü: 0 dosya'", "- Kontrol çöktü: 0 dosya" in out, out[-300:])


# ═══════════════════════════════════════════════════════ H: --harita-denetim ══
def h_vektorleri(G, tmp: Path) -> None:
    rc, out = kos(G, ["--harita-denetim"])
    kontrol("H1 gerçek map ↔ checklist ↔ kontrol tutarlı (exit 0)", rc == 0 and "[OK]" in out, out[-300:])
    metin = MAP.read_bytes().decode("utf-8")

    def madde_blogu(mid):
        i = metin.index(f"  - id: {mid}\n")
        j = metin.find("\n  - id: ", i + 1)
        return i, (j + 1 if j >= 0 else len(metin))

    def dene(ad, yeni, isaret, aciklama):
        p = tmp / f"{ad}.yaml"
        p.write_bytes(yeni.encode("utf-8"))
        rc, out = kos(G, ["--harita-denetim", "--harita", str(p)])
        kontrol(f"{ad} {aciklama}", rc == 1 and isaret in out, f"rc={rc} {out[-260:]!r}")

    i, j = madde_blogu("BE-47")
    blok = metin[i:j]
    dene("H2", metin[:i] + blok.rstrip("\n") + "\n    zirva: x\n" + metin[j:], "zirva", "bilinmeyen alan → exit 1")
    blok2 = "\n".join(s for s in blok.splitlines() if not s.strip().startswith(("kontrol:", "not:"))) + "\n"
    dene("H3", metin[:i] + blok2 + metin[j:], "BE-47", "kontrolsüz ve `not`suz A → exit 1")
    dene("H4", metin[:i] + blok.replace("seviye: uyari", "seviye: blok") + metin[j:], "BE-47", "blok yalnız BE-10b → exit 1")


# ═══════════════════════════════════════ R: --reach · YAML eşliği · run_review ══
def r_vektorleri(G, tmp: Path) -> None:
    p = tmp / "reach.yaml"
    p.write_bytes(("maddeler:\n  - id: BE-10b\n    yazan_kanali: playbook/checklists/bug-checklist-backend.md\n").encode("utf-8"))
    rc, out = kos(G, ["--reach", "--harita", str(p)])
    kontrol("R1 --reach: yazan_kanali dosyasında ID geçiyor → PASS exit 0", rc == 0 and "| BE-10b |" in out and "PASS" in out, out[-200:])
    p.write_bytes(("maddeler:\n  - id: BE-10b\n    yazan_kanali: claude/agents/olmayan-ajan.md\n").encode("utf-8"))
    rc, out = kos(G, ["--reach", "--harita", str(p)])
    kontrol("R2 --reach: yazan_kanali dosyası yok → FAIL exit 1", rc == 1 and "dosya yok" in out, out[-200:])
    try:
        import yaml  # type: ignore
    except Exception:
        ATLA.append(("R3", "PyYAML kurulu değil — mini ayrıştırıcı eşliği ölçülmedi"))
    else:
        resmi = (yaml.safe_load(MAP.read_text(encoding="utf-8")) or {}).get("maddeler")
        mini = G.harita_oku(MAP)
        fark = [a.get("id") for a, b in zip(resmi or [], mini) if a != b]
        kontrol("R3 mini YAML ayrıştırıcı == yaml.safe_load (gerçek map)",
                resmi == mini, f"len {len(resmi or [])}/{len(mini)} fark={fark[:5]}")
    # R6/R7 (F12 · M7): `--ana-sinif` include dışlaması ADIN SONUNA çapalı
    ana = tmp / "ana"
    dosyalari_yaz(ana, {"zcl_sd_macros.abap": KIRLI_ARA, "zcl_testclasses_util.abap": KIRLI_ARA,
                        "zcl_x.clas.macros.abap": KIRLI_ARA, "zcl_x.ccimp.abap": KIRLI_ARA,
                        "zcl_x.clas.locals_imp.abap": KIRLI_ARA})
    ok, detay = True, []
    for ad in ("zcl_sd_macros.abap", "zcl_testclasses_util.abap"):
        rc, out = kos(G, ["--repo", str(ana), "--files", ad, "--ids", "BE-10b", "--ana-sinif"])
        s = tablo(out).get("BE-10b", "YOK")
        ok = ok and rc == 1 and s.startswith("FAIL (BLOK)")
        detay.append(f"{ad}: rc={rc} {s[:30]}")
    kontrol("R6 `--ana-sinif`: adında macros/testclasses GEÇEN ana sınıf (`zcl_sd_macros.abap`) dışlanmaz → BE-10b FAIL",
            ok, " · ".join(detay))
    ok, detay = True, []
    for ad in ("zcl_x.clas.macros.abap", "zcl_x.ccimp.abap", "zcl_x.clas.locals_imp.abap"):
        rc, out = kos(G, ["--repo", str(ana), "--files", ad, "--ids", "BE-10b", "--ana-sinif"])
        ok = ok and rc == 0 and "BE-10b" not in tablo(out) and "sınıf ANA kaynağı sayıldı" not in out
        detay.append(f"{ad}: rc={rc} {tablo(out).get('BE-10b', '-')[:30]}")
    kontrol("R7 `--ana-sinif`: include dosyaları (`.clas.macros` · `.ccimp` · `.clas.locals_imp`) BE-10b'ye girmez",
            ok, " · ".join(detay))
    # R8 (PR #427 F2): adı `.clas.abap` olmayan yerel kopya (`ZCL_X.abap`) elle verilen `--ana-sinif`
    # ile ANA kaynak sayılır ⇒ ölçülen biçim FAIL kalır (daraltma bu yolda WARN'a İNMEZ);
    # aynı dosya `--ana-sinif`'siz WARN (ad ana kaynak demiyor, ölçülmedi). run_review class_push
    # checklist_check'i yalnız `--ids BE-10b` ile çağırır ⇒ BE-55 o yolda KOŞMAZ (PR #427 N1).
    imza = "    METHODS m IMPORTING is_failed TYPE RESPONSE FOR FAILED zi_sd001_demo.\n"
    dosyalari_yaz(ana, {"ZCL_BE55.abap": imza})
    rc1, out1 = kos(G, ["--repo", str(ana), "--files", "ZCL_BE55.abap", "--ids", "BE-55", "--ana-sinif"])
    rc2, out2 = kos(G, ["--repo", str(ana), "--files", "ZCL_BE55.abap", "--ids", "BE-55"])
    s1, s2 = tablo(out1).get("BE-55", "YOK"), tablo(out2).get("BE-55", "YOK")
    kontrol("R8 BE-55 `--ana-sinif` (ad `.clas.abap` değil) ölçülen biçim → FAIL; bayraksız → WARN",
            s1.startswith("FAIL") and s2.startswith("WARN"), f"ana={s1[:40]} · bayraksiz={s2[:40]}")
    kirli = tmp / "rr" / "ZCL_RR.abap"
    temiz = tmp / "rr" / "zcl_rr2.clas.abap"
    dosyalari_yaz(tmp / "rr", {"ZCL_RR.abap": SINIF_ARA.replace("{ARA}", "* bant\n").replace("zcl_t", "zcl_rr"),
                               "zcl_rr2.clas.abap": SINIF_ARA.replace("{ARA}", "").replace("zcl_t", "zcl_rr2")})
    for ad, yol, beklenen_blok in (("R4", kirli, True), ("R5", temiz, False)):
        r = subprocess.run([sys.executable, str(RUN_REVIEW), "--task", "class_push", "--artifact", str(yol)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
        out = r.stdout + r.stderr
        satir = next((s for s in out.splitlines() if s.strip().endswith("checklist_check.py")), "")
        if beklenen_blok:
            ok = r.returncode != 0 and "✗ [BLOCKER] checklist_check.py" in satir and "VERDICT: BLOCKER" in out \
                and "[ölçülmüş konum]" in out
        else:
            ok = "✓ [BLOCKER] checklist_check.py" in satir and "| BE-10b | A | PASS |" in out
        kontrol(f"{ad} run_review class_push (gerçek CLI, ad `.clas.abap` {'değil' if beklenen_blok else 'olan'}) → "
                f"{'BLOCKER' if beklenen_blok else 'PASS'}", ok, f"rc={r.returncode} satır={satir!r}")


# ═══════════════════════════════════ L: UI5 reuse library kaynağı (2026-11-28) ══
# Dizin ağacı SABİT kurulur — kütüphane kararı test edilen fonksiyonla üretilmez (fixture canlıyı
# modellerse kusur maskelenir). Hepsi gerçek giriş noktasından (`main`) koşar.
LIB = "lib/src/com/acme/ortak"
LIB_TANIM = ('<?xml version="1.0" encoding="UTF-8" ?>\n<library xmlns="http://www.sap.com/sap.ui.library.xsd">\n'
             "  <name>com.acme.ortak</name>\n  <version>1.0.0</version>\n</library>\n")
ODATA_KIRLI = 'sap.ui.define([], function () {\n  var m = new ODataModel("/sap/opu/odata/x/", {});\n  return m;\n});\n'
ODATA_TEMIZ = 'sap.ui.define([], function () {\n  return 1;\n});\n'
MB = "var.anahtar=Var\n"


def _satir(out: str, onek: str) -> str:
    return next((s for s in out.splitlines() if s.startswith(onek)), "YOK")


def l_vektorleri(G, tmp: Path) -> None:
    kok = tmp / "kutuphane"
    dosyalari_yaz(kok, {
        f"{LIB}/.library": LIB_TANIM,
        f"{LIB}/util/Veri.js": ODATA_KIRLI,
        f"{LIB}/util/Metin.js": 'sap.ui.define([], function () {\n  return b.getText("yok.anahtar");\n});\n',
        f"{LIB}/util/MetinVar.js": 'sap.ui.define([], function () {\n  return b.getText("var.anahtar");\n});\n',
        f"{LIB}/util/Dogrula.js": 'sap.ui.define([], function () {\n  o.addValidator(function () {});\n});\n',
        f"{LIB}/fragment/Secim.fragment.xml": '<core:FragmentDefinition xmlns="sap.m" xmlns:core="sap.ui.core">\n'
                                              '  <MultiInput id="mi"/>\n</core:FragmentDefinition>\n',
        f"{LIB}/messagebundle.properties": MB,
        f"{LIB}/messagebundle_tr.properties": MB,
        "tool/src/com/acme/util/Veri.js": ODATA_KIRLI,          # .library YOK — sıradan JS projesi
        "lib2/com/acme/.library": LIB_TANIM,                    # .library `src/` altında DEĞİL
        "lib2/com/acme/util/Veri.js": ODATA_KIRLI,
    })
    rc, out = kos(G, ["--repo", str(kok), "--files", f"{LIB}/util/Veri.js", "--kind", "frontend", "--ids", "FE-43"])
    t = tablo(out)
    kontrol("L1 kütüphane JS'i (`src/<ns>/.library` kökü) FE-43'e girer → FAIL + beyan '1 dosya webapp/ eşdeğeri'",
            t.get("FE-43", "").startswith("FAIL") and "UI5 kütüphane kaynağı" in out and ": 1 dosya" in out,
            f"{t.get('FE-43', 'YOK')[:90]} · {_satir(out, '- UI5 kütüphane')[:90]}")
    rc, out = kos(G, ["--repo", str(kok), "--files", "tool/src/com/acme/util/Veri.js", "--kind", "frontend"])
    t = tablo(out)
    kontrol("L2 NEGATİF: `.library`'siz `src/` JS'i kütüphane SAYILMAZ (FE-43 uygulanmaz, kütüphane beyanı yok)",
            rc == 0 and "### KAPSAM BEYANI" in out and "FE-43" not in t and "UI5 kütüphane kaynağı" not in out,
            f"rc={rc} {t.get('FE-43', 'yok')}")
    kontrol("L8 KAPSAM: hiçbir özgül maddeye girmeyen JS listelenir (genel `**/*` maddeleri sayılmaz)",
            "girmeyen dosya (1): tool/src/com/acme/util/Veri.js" in out, _satir(out, "- Türü")[:160])
    rc, out = kos(G, ["--repo", str(kok), "--files", "lib2/com/acme/util/Veri.js", "--kind", "frontend", "--ids", "FE-43"])
    kontrol("L3 NEGATİF: `src/` DIŞINDAKİ `.library` kütüphane kökü sayılmaz (deploy_ui tanımı)",
            rc == 0 and "### KAPSAM BEYANI" in out and "FE-43" not in tablo(out)
            and "UI5 kütüphane kaynağı" not in out, f"rc={rc} {_satir(out, '- UI5 kütüphane')[:120]}")
    rc, out = kos(G, ["--repo", str(kok), "--files", f"{LIB}/util/Metin.js", "--kind", "frontend", "--ids", "FE-11"])
    t = tablo(out).get("FE-11", "YOK")
    kontrol("L4 kütüphanede FE-11 messagebundle'a bakar: tanımsız anahtar → FAIL (messagebundle adıyla)",
            t.startswith("FAIL") and "messagebundle.properties" in t, t[:120])
    rc, out = kos(G, ["--repo", str(kok), "--files", f"{LIB}/util/MetinVar.js", "--kind", "frontend", "--ids", "FE-11"])
    t = tablo(out).get("FE-11", "YOK")
    kontrol("L5 NEGATİF: messagebundle'da tanımlı anahtar → PASS (UYGULANMAZ değil — paket okundu)",
            t.startswith("PASS"), t[:120])
    rc, out = kos(G, ["--repo", str(kok), "--files", f"{LIB}/fragment/Secim.fragment.xml", "--kind", "frontend",
                      "--ids", "FE-50"])
    t = tablo(out).get("FE-50", "YOK")
    kontrol("L6 FE-50 kütüphane fragment'ı: addValidator başka dizindeki kütüphane JS'inde → ELLE (sahte FAIL yok)",
            t.startswith("ELLE"), t[:120])
    # L7/L7b: iki uçlu aralık — `.library` varlığı SAĞ ucun AĞACINDAN okunur, diskten değil
    kok = _depo(tmp, "kutuphane_diff")
    if kok:
        _commit(kok, {f"{LIB}/.library": LIB_TANIM, f"{LIB}/util/Veri.js": ODATA_TEMIZ,
                      "lib3/src/com/acme/b/util/Veri.js": ODATA_TEMIZ}, "taban")
        _commit(kok, {f"{LIB}/util/Veri.js": ODATA_KIRLI, "lib3/src/com/acme/b/util/Veri.js": ODATA_KIRLI}, "kirli")
        (kok / LIB / ".library").unlink()                                       # diskte YOK, ağaçta VAR
        dosyalari_yaz(kok, {"lib3/src/com/acme/b/.library": LIB_TANIM})         # diskte VAR, ağaçta YOK
        rc, out = kos(G, ["--repo", str(kok), "--diff", "HEAD~1..HEAD", "--kind", "frontend", "--ids", "FE-43"])
        t = tablo(out).get("FE-43", "YOK")
        kontrol("L7 `--diff A..B`: `.library` yalnız B ağacında → kütüphane JS'i FE-43 FAIL",
                t.startswith("FAIL") and f"{LIB}/util/Veri.js" in t, t[:140])
        kontrol("L7b NEGATİF: `.library` yalnız diskte (B ağacında yok) → o JS kütüphane sayılmaz",
                "lib3/" not in t and ": 1 dosya" in _satir(out, "- UI5 kütüphane"), _satir(out, "- UI5 kütüphane")[:140])


# ═══════════════════════════════ M: kullanıcı mesajı kalitesi (std 14, 2026-12-25) ══
STD14 = REPO / "standards" / "14-kullanici-mesaji-kalitesi.md"


def m_vektorleri(G, tmp: Path) -> None:
    kok = tmp / "mesaj"
    girer = {"p/msg/messages.csv": "BE-90", "p/msg/messages-zsd001_msg.csv": "BE-90", "p/ddic/domains.csv": "BE-90",
             "p/programs/textpool/symbols.txt": "BE-90", CLS: "BE-90", CDS: "BE-90",
             "a/webapp/i18n/i18n_tr.properties": "FE-59", JS: "FE-59", VIEW: "FE-59",
             "a/webapp/fragment/Onay.fragment.xml": "FE-59", f"{LIB}/messagebundle.properties": "FE-59",
             "d/docs/TS-T.md": "DOC-TS-09"}
    girmez = ["d/docs/notlar.md", "p/data/malzeme.csv", "d/docs/FS-T.md"]
    dosyalari_yaz(kok, {**{r: "x\n" for r in girer}, **{r: "x\n" for r in girmez}})
    uc = ("BE-90", "FE-59", "DOC-TS-09")
    sapma = []
    for rel, mid in girer.items():
        _rc, out = kos(G, ["--repo", str(kok), "--files", rel, "--kind", "auto"])
        gorulen = {k: v.split(" ¦ ")[0] for k, v in tablo(out).items() if k in uc}
        if gorulen != {mid: "ELLE"}:
            sapma.append(f"{rel}: {gorulen}")
    kontrol(f"M1 mesaj taşıyan {len(girer)} dosya türünde yalnız ilgili madde listelenir ve ELLE'dir", not sapma, str(sapma))
    sapma = []
    for rel in girmez:
        rc, out = kos(G, ["--repo", str(kok), "--files", rel, "--kind", "auto"])
        if "### KAPSAM BEYANI" not in out or any(k in uc for k in tablo(out)):
            sapma.append(f"{rel}: rc={rc}")
    kontrol("M1n NEGATİF: not · veri CSV'si · FS dosyasında üç madde listelenmez", not sapma, str(sapma))

    # M2-M5: std 14 §4'teki ÖRNEK tablo dosyadan okunur (örnek bozulursa burada düşer)
    satirlar = STD14.read_text(encoding="utf-8").splitlines()
    bas_no = next((i for i, s in enumerate(satirlar) if s.startswith("| Metin / no |")), None)
    metin_tablosu = ""
    if bas_no is not None:
        for s in satirlar[bas_no:]:
            if not s.startswith("|"):
                break
            metin_tablosu += s + "\n"
    bas = "| ID | sınıf | hüküm | kanıt |\n|---|---|---|---|\n"
    be90 = "| BE-90 | C | FAIL→F3 | metin tablosu: 1 metin, 1 bulgu |\n"
    taban = ["--repo", str(kok), "--files", "p/msg/messages.csv", "--ids", "BE-90"]

    def dogrula(ad, govde):
        r = kok / f"{ad}.md"
        r.write_bytes(govde.encode("utf-8"))
        return kos(G, taban + ["--verify-report", str(r)])

    duzen = {"altta": bas + be90 + "\n## Metin tablosu\n\n" + metin_tablosu,
             "bitisik": bas + be90 + metin_tablosu,
             "ustte": metin_tablosu + "\n" + bas + be90}
    rcler = {k: dogrula(f"M2-{k}", g)[0] for k, g in duzen.items()}
    kontrol("M2 std 14 metin tablosu (altta · bitişik · üstte) kapsama satırını bozmaz → exit 0",
            metin_tablosu.count("\n") >= 3 and set(rcler.values()) == {0}, f"{rcler} satır={metin_tablosu.count(chr(10))}")
    rc, out = dogrula("M3", bas + "\n" + metin_tablosu)
    kontrol("M3 metin tablosu var ama BE-90 satırı yok → 'satır yok: 1 → BE-90', exit 1",
            rc == 1 and "- satır yok: 1 → BE-90" in out, f"rc={rc} {out[-300:]!r}")
    rc, out = dogrula("M4", bas + "| BE-90 | C | ELLE | yargı |\n\n" + metin_tablosu)
    kontrol("M4 BE-90 ELLE bırakılmış → exit 1", rc == 1 and "- ELLE: 1 → BE-90" in out, f"rc={rc} {out[-300:]!r}")
    rc, out = dogrula("M5", bas + be90 + "\n| ID | Üretildiği yer | Değerlendirme | Öneri |\n|---|---|---|---|\n"
                                       "| BE-90 mesaj 012 | metot | UYGUN | — |\n")
    kontrol("M5 yasak biçim (`ID` başlıklı, ilk hücrede kimlik) kapsama satırını EZER → hükümsüz, exit 1",
            rc == 1 and "- hükümsüz: 1 → BE-90" in out, f"rc={rc} {out[-300:]!r}")


def main(kip: str | None) -> int:
    kaynak = PROG.read_bytes().decode("utf-8")
    if kip:
        eski, yeni = _MUT[kip]
        n = kaynak.count(eski)
        if n != 1:
            sys.stderr.write("[DOGRULANAMADI] mutasyon capasi %d kez eslesti (beklenen 1): %s "
                             "-> hicbir sayi raporlanmadi.\n" % (n, kip))
            return 3
        kaynak = kaynak.replace(eski, yeni, 1)
        print("mutasyon:", kip)
        try:
            compile(kaynak, str(PROG), "exec")
        except SyntaxError as e:
            sys.stderr.write("[DOGRULANAMADI] mutant DERLENMEDI (%s): %s\n" % (kip, e))
            return 3
    G = yukle(kaynak)
    harita = {m["id"]: m for m in G.harita_oku(MAP)}
    tmp = Path(tempfile.mkdtemp(prefix="cc_fx_"))
    try:
        a_vektorleri(G, harita, tmp)
        y_vektorleri(G, harita, tmp)
        t_vektorleri(G)
        cb_vektorleri(G, harita, tmp)
        s_vektorleri(G, tmp)
        d_vektorleri(G, tmp)
        v_vektorleri(G, tmp)
        x_vektorleri(G, tmp)
        h_vektorleri(G, tmp)
        r_vektorleri(G, tmp)
        l_vektorleri(G, tmp)
        m_vektorleri(G, tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    hata = 0
    for ad, ok, detay in SONUC:
        hata += 0 if ok else 1
        print("[%s] %-78s %s" % ("ok" if ok else "FAIL", ad, "" if ok else detay))
    for ad, neden in ATLA:
        print("[ATLA] %s — %s" % (ad, neden))
    gecen = len(SONUC) - hata
    print("%d/%d OK" % (gecen, len(SONUC)) + (" · %d ATLA" % len(ATLA) if ATLA else ""))
    if kip:
        dusen = {ad.split()[0] for ad, ok, _ in SONUC if not ok}
        beklenen = _BEKLENEN_DUSEN[kip] - {a for a, _ in ATLA}
        if dusen != beklenen:
            print("[SAPMA] %s: beklenen=%s dusen=%s fazla=%s eksik=%s -> exit 2"
                  % (kip, sorted(beklenen), sorted(dusen), sorted(dusen - beklenen), sorted(beklenen - dusen)))
            return 2
        print("[BEKLENEN] %s: dusen kume = beklenen %s" % (kip, sorted(beklenen)))
        return 1
    return 1 if hata else 0


if __name__ == "__main__":
    kip = None
    for _a in sys.argv[1:]:
        if _a.startswith("--mutasyon"):
            if _a not in _GECERLI_KIP:
                print("[KULLANIM] bilinmeyen mutasyon kipi: %s · gecerli kipler: %s"
                      % (_a, ", ".join(sorted(_GECERLI_KIP))))
                sys.exit(3)
            kip = _a
    sys.exit(main(kip))
