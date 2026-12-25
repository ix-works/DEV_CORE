#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""create_rap_service.py — RAP Service Definition + Binding + PUBLISH (ADT REST).

ORDER pilotu make-or-break aracı. Endpoint'ler web araştırmasından (abap-adt-api
kanonik client, 2026-05-15) — playbook/adt-rap.md §32.4/§32.5. SEGW/operatör YOK.

Adımlar (--step ile tek tek çalıştırılabilir, gözlemlenebilir):
  srvd     : Service Definition source yarat + aktive   (/ddic/srvd/sources, DDLS-twin)
  srvb     : Service Binding yarat                       (/businessservices/bindings)
  publish  : Binding'i publish et                        (/businessservices/odatav2/publishjobs)
             + yayın sonrası hub kaydı (IWSG/IWOM) paket/istek ölçümü — salt okur, uyarı (#455)
  verify   : Canlı $metadata GET 200 doğrula
  all      : srvd→srvb→publish→verify

ADR 0005: yeni TR/paket YARATMAZ; transport kullanıcıdan. Z text TR + tam.
Kullanım:
  python scripts/create_rap_service.py --step srvd --transport <TRANSPORT>
"""
import argparse
import re
import sys
import urllib3
from xml.sax.saxutils import escape as xml_escape

sys.path.insert(0, __import__("os").path.dirname(__file__))
from sap_adt_lib import SAPADTClient, SAPADTError
import sys as _pc_sys
from pathlib import Path as _pc_Path
_pc_sys.path.insert(0, str(_pc_Path(__file__).resolve().parents[0]))
from utils.project_config import SOURCE_ROOT_NAME  # K12: kaynak-klasor adi config'ten
from utils.ad_politikasi import url_segmenti as _adt_seg  # noqa: E402 — Q393 P2a: ADT yol parcasi tek kaynak
from utils.ad_politikasi import odata_servis_yolu  # noqa: E402 — G3 (2026-11-15): /NS/X servisi /sap/opu/odata/ns/X altinda

urllib3.disable_warnings()

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

PKG = "ZSD001_CLC"                      # default; main() --package ile override
SRVD_NAME = "ZSD001_UI_ORDER"          # Service Definition
SRVB_NAME = "ZSD001_UI_ORDER_O2"       # Service Binding (V2, rehber _O2 soneki)
EXPOSE_CDS = "ZSD001_C_ORDER"          # projection
SRVD_LABEL = "Sefer servisi"
SRVB_LABEL = ""                        # SRVB (servis bağlama) description; --srvb-label ile
                                       # set edilir. BOŞSA SRVD_LABEL'dan türetilir (aşağıda
                                       # srvb_xml). ORDER default sızması fix'i (2026-06-25):
                                       # eskiden SRVB hep "Sefer servisi baglama" alıyordu —
                                       # per-servis label YOKTU.
BDEF_DESC = ""                         # BDEF description; --bdef-desc ile ZORUNLU verilir
BCLASS_DESC = ""                       # behavior class description; --bclass-desc ZORUNLU
# #71 (2026-08-29): bu ikisi eskiden GÖMÜLÜ idi — `"Sefer Başlık davranışı"` ve
# `"Sefer Başlık davranış uygulaması"`. Script her yeni serviste kullanıldığı için ZSD001'e
# özgü bu metinler başka paketlerin objelerine de yazılıyordu = kopya-metin borcunun ÜRETECİ
# (SRVB'de aynı sınıf 2026-06-25'te `--srvb-label` ile kapatılmıştı; bu onun eşleniği).
# ⛔ VARSAYILAN YOK, TÜRETME YOK: Z obje metnini AI önerir ama KULLANICI ONAYLAR; araç onaylı
# metni parametreyle alır. Boşsa `_zorunlu_desc()` akışı DURDURUR (sessizce yanlış metin yazmaktansa dur).

SRVD_BASE = "/sap/bc/adt/ddic/srvd/sources"
SRVB_BASE = "/sap/bc/adt/businessservices/bindings"
PUBLISH_V2 = "/sap/bc/adt/businessservices/odatav2/publishjobs"
ACTIVATION = "/sap/bc/adt/activation"
ODATA_V2_BASE = "/sap/opu/odata/sap"   # yalniz Z/Y servis; servis yolu `odata_servis_yolu(SRVB_NAME)` (G3)


def verify_active(names_types):
    """Aktivasyon SONRASI obje gerçekten active + source-dolu mu — check_sap_
    active_version.py (içerik-farkindalikli) ile teyit. 'activate 200/return OK'
    YETMEZ (2026-06-10 bos-children vakasi). bdef tipi validator'da yok → atlanir."""
    import subprocess
    val = __import__("os").path.join(__import__("os").path.dirname(__file__),
                                     "validators", "check_sap_active_version.py")
    allok = True
    print("  --- post-activate verify (active + source dolu) ---")
    for nm, tp in names_types:
        r = subprocess.run([sys.executable, val, "--name", nm, "--object-type", tp],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        line = (r.stdout.strip() or r.stderr.strip() or "").splitlines()
        print(f"  [{'OK' if r.returncode == 0 else 'FAIL'}] {nm}: {line[0] if line else ''}")
        if r.returncode != 0:
            allok = False
    return allok


def csrf(client):
    """CSRF token al. Alınamazsa SAPADTError (SystemExit DEĞİL — aşağıdaki nota bak).

    ⛔ 2026-08-01 bug-avı, "doğrulama koşamadı = doğrulandı" sınıfının 4. örneği:
    burada `raise SystemExit("[FAIL] CSRF alınamadı")` yazıyordu. Bu fonksiyon bir CLI
    script'inde yaşıyor ama MCP sunucusunun DÖRT tool'u onu KÜTÜPHANE olarak import ediyor
    (`adt_activate` çoklu-obje + srvb dalları, `adt_publish_service`, `adt_unit_run`).
    `SystemExit` `BaseException`'dan türer → o tool'ların `except Exception` dalına
    TAKILMAZ: tool yapılandırılmış `{ok:false,...}` DÖNDÜREMEZ, çağrı sunucu katmanına
    kaçar. Yani "token alamadım" (= işlemin ÖN KOŞULU sağlanamadı) bir sonuç olarak
    raporlanamıyordu. CLI davranışı korunur: `__main__` bunu yakalayıp [FAIL] + exit 1 verir.
    """
    client._invalidate_csrf_cache()
    r = client.session.get(
        client.url + "/sap/bc/adt/discovery",
        params={"sap-client": "100", "sap-language": "TR"},
        headers={"X-CSRF-Token": "Fetch"}, verify=False, timeout=30,
    )
    tok = r.headers.get("X-CSRF-Token", "")
    if not tok:
        raise SAPADTError(
            "CSRF token alınamadı (discovery yanıtında X-CSRF-Token yok) — aktivasyon/"
            "publish/unit-run ÇALIŞTIRILAMADI. Bu 'başarısız oldu' değil 'hiç koşmadı'dır.",
            status_code=getattr(r, "status_code", None),
            response_text=(getattr(r, "text", "") or "")[:300],
        )
    print(f"[OK] CSRF: {tok[:20]}...")
    return tok


def srvd_shell_xml(name, desc, pkg):
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<srvd:srvdSource xmlns:srvd="http://www.sap.com/adt/ddic/srvdsources"\n'
        '                 xmlns:adtcore="http://www.sap.com/adt/core"\n'
        f'                 adtcore:name="{name.upper()}"\n'
        f'                 adtcore:description="{xml_escape(desc)}"\n'
        '                 adtcore:type="SRVD/SRV"\n'
        '                 srvd:srvdSourceType="S"\n'
        '                 adtcore:masterLanguage="TR">\n'
        f'  <adtcore:packageRef adtcore:uri="/sap/bc/adt/packages/{_adt_seg(pkg)}"\n'
        '                      adtcore:type="DEVC/K"\n'
        f'                      adtcore:name="{pkg.upper()}"/>\n'
        '</srvd:srvdSource>'
    )


# Default = ORDER (geriye uyumlu). CONTAINER_REPORT vb. için main()
# --expose-extra ile override edilir.
EXPOSE_EXTRA = ["ZSD001_C_ORDERDEST", "ZSD000_I_BPNAME",
                "ZSD001_I_PORTVH", "ZSD000_I_VKORGVH"]


def srvd_source():
    lines = [
        f"@EndUserText.label: '{SRVD_LABEL}'",
        f"define service {SRVD_NAME}",
        "{",
        f"  expose {EXPOSE_CDS};",
    ]
    for e in EXPOSE_EXTRA:
        lines.append(f"  expose {e};")
    lines.append("}")
    return "\n".join(lines) + "\n"


def srvb_xml(name, srvd, pkg):
    # GROUNDED: canlı ZSD001_UI_ORDER_O2'nin gerçek ADT payload'undan
    # (2026-05-15, kullanıcı Eclipse'te yarattı → raw GET ile yakalandı).
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<srvb:serviceBinding srvb:contract="C1"\n'
        '                     xmlns:srvb="http://www.sap.com/adt/ddic/ServiceBindings"\n'
        '                     xmlns:adtcore="http://www.sap.com/adt/core"\n'
        f'                     adtcore:name="{name.upper()}"\n'
        '                     adtcore:type="SRVB/SVB"\n'
        f'                     adtcore:description="{xml_escape(SRVB_LABEL or (SRVD_LABEL + " bağlama"))}"\n'
        '                     adtcore:masterLanguage="TR" adtcore:language="TR">\n'
        f'  <adtcore:packageRef adtcore:uri="/sap/bc/adt/packages/{_adt_seg(pkg)}"\n'
        f'                      adtcore:type="DEVC/K" adtcore:name="{pkg.upper()}"/>\n'
        f'  <srvb:services srvb:name="{name.upper()}">\n'
        '    <srvb:content srvb:version="0001" srvb:minorVersion="0"\n'
        '                  srvb:patchVersion="0" srvb:buildVersion=""\n'
        '                  srvb:releaseState="NOT_RELEASED">\n'
        f'      <srvb:serviceDefinition adtcore:uri="/sap/bc/adt/ddic/srvd/sources/{_adt_seg(srvd)}"\n'
        f'          adtcore:type="SRVD/SRV" adtcore:name="{srvd.upper()}"/>\n'
        '    </srvb:content>\n'
        '  </srvb:services>\n'
        '  <srvb:binding srvb:type="ODATA" srvb:version="V2" srvb:category="0">\n'
        f'    <srvb:implementation adtcore:name="{name.upper()}"/>\n'
        '  </srvb:binding>\n'
        '</srvb:serviceBinding>'
    )


def publish_xml(binding):
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<adtcore:objectReferences xmlns:adtcore="http://www.sap.com/adt/core">\n'
        f'  <adtcore:objectReference adtcore:uri="{SRVB_BASE}/{_adt_seg(binding)}"\n'
        f'      adtcore:name="{binding.upper()}"/>\n'
        '</adtcore:objectReferences>'
    )


def activate(client, tok, name, obj_uri):
    # ADR 0005-A ad kapısı (B119): aktivasyon yazmadır — istek GİTMEDEN (tek kaynak, activate_and_verify ile ortak).
    from object_types import aktivasyon_ad_alani_hatasi
    from sap_adt_lib import get_explicit_working_dir as _b119_kok
    _ad_red = aktivasyon_ad_alani_hatasi(name, obj_uri, root=_b119_kok())
    if _ad_red:
        print(f"[BLOCK] {_ad_red}")
        return False
    body = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<adtcore:objectReferences xmlns:adtcore="http://www.sap.com/adt/core">\n'
        f'  <adtcore:objectReference adtcore:uri="{obj_uri}" adtcore:name="{name.upper()}"/>\n'
        '</adtcore:objectReferences>'
    )
    r = client.session.post(
        client.url + ACTIVATION,
        params={"method": "activate", "preauditRequested": "false"},
        headers={"X-CSRF-Token": tok, "Content-Type": "application/xml",
                 "Accept": "application/xml"},
        data=body.encode("utf-8"), verify=False, timeout=60,
    )
    # DÜZELTİLDİ (2026-06-11): eski mantık `A and B or C` → C clause sahte-OK üretiyordu.
    # HTTP 200 KANIT DEĞİL → activationExecuted + type=E parse et.
    executed, errs = _activation_failures(r.text)
    if r.status_code in (200, 202):
        executed, errs = _hukmu_kesinlestir(client, executed, errs,
                                            [{"uri": obj_uri, "name": name.upper()}], name)
    ok = r.status_code in (200, 202) and executed is True and not errs
    print(f"[{'OK' if ok else 'FAIL'}] activate {name} status={r.status_code} executed={executed}")
    if not ok and errs:
        for e in errs[:6]:
            print("   E: " + e)
    return ok


def _activation_failures(resp_text):
    """Aktivasyon yanıtından gerçek durum. HTTP 200 KANIT DEĞİL.
    Döner (executed: True|False|None, errors: list[str]). Aktif = executed True ve errors boş.

    ⛔ Q188 (2026-09-13): hüküm TEK KAYNAKTAN gelir — `sap_adt_lib.aktivasyon_govde_hukmu`.
    Bu dosya eskiden kendi kopya sözleşmesini taşıyordu ve lib'le AYRIŞMIŞTI (bayraksız
    checklist gövdesi burada BAŞARI, lib'de BAŞARISIZ; yalnız-generation gövdesi burada
    BAŞARISIZ, lib'de BAŞARI). `None` = gövde hüküm taşımıyor → çağıran BAĞIMSIZ worklist
    sondası koşar (`_hukmu_kesinlestir`); sonda kurulamazsa başarı SAYILMAZ.
    Korunan tarihçe (kanonik sözleşmenin içinde): 2026-06-11 (`activationExecuted=false`
    → başarısız) · 2026-08-01 W2-MCPT-02 (tanınmayan/boş gövde = kanıt yok = başarısız).
    """
    from sap_adt_lib import aktivasyon_govde_hukmu
    hk = aktivasyon_govde_hukmu(resp_text)
    errs = [(e.get("message") or f"(metinsiz {e.get('type')} mesajı)") for e in hk["errors"]]
    if hk["hukum"] is False and not errs and hk["sebep"] != "activation_not_executed":
        errs = [f"aktivasyon yanıtı kanıt taşımıyor ({hk['sebep']})"]
    return hk["hukum"], errs


def _hukmu_kesinlestir(client, executed, errs, hedefler, etiket):
    """Q188: gövde hüküm TAŞIMIYORSA (executed None, hata yok) BAĞIMSIZ worklist sondası karar verir.

    Döner (executed: bool, errs). Sonda kurulamazsa `False` + DOĞRULANAMADI mesajı —
    "ölçemedim" asla "aktive edildi"ye katlanmaz. Sınır: obje aktivasyondan ÖNCE worklist'te
    değilse "listede yok" ayırt edici değildir (sap_adt_lib.aktivasyon_worklist_sondasi).
    """
    if executed is not None or errs:
        return executed is True, errs
    from sap_adt_lib import aktivasyon_worklist_sondasi
    dog, sonda, kalan = aktivasyon_worklist_sondasi(client, hedefler)
    if dog is True:
        print(f"   [DOGRULANDI] {etiket}: gövde hüküm taşımıyordu; worklist sondası aktif gördü ({sonda})")
        return True, errs
    if dog is False:
        return False, ["aktivasyon GERÇEKLEŞMEDİ — worklist'te hâlâ inaktif: "
                       + ", ".join(f"{k['name']} ({k['type']})" for k in kalan)]
    return False, [f"aktivasyon DOĞRULANAMADI — gövde hüküm taşımıyordu, worklist sondası kurulamadı ({sonda})"]


def _zorunlu_desc(deger, bayrak, obje):
    """Boş description ile obje yaratmayı ENGELLE (#71 · ADR 0005-D).

    Neden hata, neden varsayılan değil: açıklama create anında yazılır ve sonradan
    düzeltmek REST'ten güvenilir DEĞİLDİR (playbook/adt-rap.md §32.6b: mevcut objenin
    yalnız `adtcore:description`'ını değiştirme denemesi GET 200 → LOCK 200 → PUT **423**;
    sonuç *"CREATE anında doğru ver, ya da Eclipse'te elle düzelt"*). Yani yanlış metin
    ucuz değil — kalıcı. Bir varsayılan üretmek (ör. addan türetmek) onaysız metin yazmaktır:
    Z obje metnini AI önerir, kullanıcı onaylar; araç kendiliğinden üretmez.
    """
    if (deger or "").strip():
        return deger.strip()
    raise SAPADTError(
        f"{obje} açıklaması BOŞ — `{bayrak} \"<TR açıklama>\"` ver. "
        f"Varsayılan ÜRETİLMEZ (Z obje metnini kullanıcı onaylar; öneriyi onaylat, sonra ver). "
        f"Not: açıklama create anında yazılır; sonradan REST ile düzeltmek 423 verir "
        f"(playbook/adt-rap.md §32.6b) — yani şimdi doğru vermek TEK ucuz an."
    )


def _aktivasyon_yaniti_ok(r, client=None, istek_govdesi=None):
    """Aktivasyon POST yanıtının TEK karar noktası (bool döner, exception atmaz).

    #73 (2026-08-29): `step_cdsactivate`/`step_pbactivate`/`step_bactivate` ana yoldan
    BAĞIMSIZ, kendi kontrolünü taşıyordu:
        bad = ('severity="E"' in r.text) or ('severity="A"' in r.text) or r.status_code >= 400
    Bu ifade ÜÇ ayrı kusur taşıyordu:
      1. `severity=` ADT aktivasyon yanıtında YOKTUR — gerçek şema
         `<chkl:message ... type="E">`. Koşul **asla eşleşmez** ⇒ sözdizimi hatasıyla
         çöken bir aktivasyon "başarılı" raporlanırdı (**sessiz yanlış-negatif**).
         playbook/adt-rap.md:827 — *"`severity="E"` aramak YETMEZ; `<chkl:messages>`
         formatı + `activationExecuted` flag'ı şart"*.
      2. `activationExecuted` HİÇ okunmuyordu — 2026-06-11 dersi: POST 200 döner ama
         `activationExecuted="false"` olabilir, metadata eski kalır.
      3. Tanınmayan gövdede fail-OPEN — 2026-08-01 W2-MCPT-02: `status>=400` yalnız
         taşıma katmanını kapatır; "200 + HTTP hata sayfası / boş gövde" açıktı.
    Karar artık `_activation_failures` + `activate()`in statü kuralıyla AYNI yerden gelir.
    ⚠ Yeni bir aktivasyon çağrı yeri eklersen hükmü BURADAN al; `severity=` dizgesine
    dayanma (fixture `aktivasyon_sahte_ok` D bölümü bunu AST ile zorlar).
    """
    executed, errs = _activation_failures(r.text)
    if r.status_code in (200, 202):
        from sap_adt_lib import aktivasyon_hedefleri_govdeden
        executed, errs = _hukmu_kesinlestir(client, executed, errs,
                                            aktivasyon_hedefleri_govdeden(istek_govdesi), "step")
    ok = r.status_code in (200, 202) and executed is True and not errs
    if not ok and errs:
        for e in errs[:6]:
            print("   E: " + e)
    return ok


def activate_and_verify(client, tok, refs):
    """Çoklu obje aktivasyonu + ZORUNLU doğrulama. refs: [(uri, NAME), ...].
    activationExecuted!="true" VEYA type=E mesajı → RuntimeError (sahte 'OK' imkansiz).
    2026-06-11 dersi: POST 200 döndü ama activationExecuted=false → metadata eski kaldı.
    Custom inline /activation POST yazma — BU helper'ı kullan (adt-rap §34-D).
    ADR 0005-A ad kapısı (B119): parti İSTEK GİTMEDEN denetlenir; tek RED ⇒ hiçbir obje aktive
    edilmez → RuntimeError (MCP `adt_activate` de bu helper'ı çağırır — onun guardrail'inin arkasında
    ikinci katman)."""
    from object_types import toplu_aktivasyon_ad_hatalari
    from sap_adt_lib import get_explicit_working_dir as _b119_kok
    _ad_red = toplu_aktivasyon_ad_hatalari(list(refs), root=_b119_kok())
    if _ad_red:
        print(f"[BLOCK] {_ad_red[0]}")
        raise RuntimeError(f"AKTİVASYON YAPILMADI — parti YAZILMADI: {len(_ad_red)} ad müşteri ad "
                           f"alanında değil (ADR 0005-A): {_ad_red[0]}")
    body = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<adtcore:objectReferences xmlns:adtcore="http://www.sap.com/adt/core">\n'
            + "".join(f'  <adtcore:objectReference adtcore:uri="{u}" adtcore:name="{n.upper()}"/>\n'
                      for u, n in refs)
            + '</adtcore:objectReferences>')
    r = client.session.post(
        client.url + ACTIVATION,
        params={"method": "activate", "preauditRequested": "false"},
        headers={"X-CSRF-Token": tok, "Content-Type": "application/xml", "Accept": "application/xml"},
        data=body.encode("utf-8"), verify=False, timeout=120,
    )
    names = ", ".join(n for _, n in refs)
    # ⚠ HTTP DURUM KODU ÖNCE (2026-08-01 bug-avı, W2-MCPT-02). Bu fonksiyon `r.text`'i
    # ayrıştırıyor ama `r.status_code`'a HİÇ bakmıyordu → 500/403 gövdeleri "aktive edildi"
    # sayılıyordu (ölçüldü, kontrol grubuyla). Gövde-ayrıştırması İKİNCİ savunma; birincisi
    # taşıma katmanının kendisidir.
    if not (200 <= int(getattr(r, "status_code", 0) or 0) < 300):
        raise RuntimeError(
            f"AKTİVASYON BAŞARISIZ ({names}): HTTP {getattr(r, 'status_code', '?')} — "
            f"bu bir aktivasyon yanıtı DEĞİL. Gövde: {(r.text or '')[:200]}")
    executed, errs = _activation_failures(r.text)
    executed, errs = _hukmu_kesinlestir(client, executed, errs,
                                        [{"uri": u, "name": n.upper()} for u, n in refs], names)
    if not executed or errs:
        raise RuntimeError(
            f"AKTİVASYON BAŞARISIZ ({names}): activationExecuted={executed}; hatalar={errs[:6]}")
    print(f"[OK] activate+verify: {names} (activationExecuted=true, hata yok)")
    return True


def step_srvd(client, tok, transport):
    name = SRVD_NAME
    obj = f"{SRVD_BASE}/{_adt_seg(name)}"
    print(f"\n=== SRVD: {name} ===")
    r = client.session.post(
        client.url + SRVD_BASE, params={"corrNr": transport},
        headers={"X-CSRF-Token": tok,
                 "Content-Type": "application/vnd.sap.adt.ddic.srvd.v1+xml; charset=utf-8",
                 "Accept": "application/vnd.sap.adt.ddic.srvd.v1+xml",
                 "sap-client": "100", "sap-language": "TR"},
        data=srvd_shell_xml(name, SRVD_LABEL, PKG).encode("utf-8"),
        verify=False, timeout=60,
    )
    print(f"[shell] POST status={r.status_code}")
    already = r.status_code == 400 and "AlreadyExists" in r.text
    if r.status_code not in (200, 201) and not already:
        print("   BODY: " + r.text[:600].replace("\n", " "))
        return False
    if already:
        print("   (zaten var → source güncelle + reactivate)")
    lr = client.session.post(
        client.url + obj,
        params={"_action": "LOCK", "accessMode": "MODIFY", "corrNr": transport},
        headers={"X-CSRF-Token": tok, "X-sap-adt-sessiontype": "stateful",
                 "Accept": "application/*,application/vnd.sap.as+xml;dataname=com.sap.adt.lock.result"},
        verify=False, timeout=20,
    )
    m = re.search(r"<LOCK_HANDLE[^>]*>([^<]+)</LOCK_HANDLE>", lr.text)
    handle = m.group(1) if m else None
    if not handle:
        print(f"[FAIL] LOCK status={lr.status_code} :: {lr.text[:300]}")
        return False
    try:
        pr = client.session.put(
            client.url + obj + "/source/main",
            params={"corrNr": transport, "lockHandle": handle},
            headers={"X-CSRF-Token": tok, "Content-Type": "text/plain; charset=utf-8",
                     "Accept": "*/*"},
            data=srvd_source().encode("utf-8"), verify=False, timeout=60,
        )
        print(f"[source] PUT status={pr.status_code}")
        if pr.status_code not in (200, 201, 204):
            print("   BODY: " + pr.text[:600].replace("\n", " "))
            return False
    finally:
        client.session.post(client.url + obj, params={"_action": "UNLOCK", "lockHandle": handle},
                             headers={"X-CSRF-Token": tok, "X-sap-adt-sessiontype": "stateful"},
                             verify=False, timeout=10)
    return activate(client, tok, name, obj)


BDEF_NAME = "ZSD001_I_ORDER"          # = root entity adı (SAP zorunlu)
BDEF_BASE = "/sap/bc/adt/bo/behaviordefinitions"
BDEF_CT = "application/vnd.sap.adt.blues.v1+xml"


def bdef_shell_xml(name, desc, pkg):
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<blue:blueSource xmlns:blue="http://www.sap.com/wbobj/blue"\n'
        '                 xmlns:adtcore="http://www.sap.com/adt/core"\n'
        f'                 adtcore:name="{name.upper()}"\n'
        f'                 adtcore:description="{xml_escape(desc)}"\n'
        '                 adtcore:type="BDEF/BDO"\n'
        '                 adtcore:masterLanguage="TR">\n'
        f'  <adtcore:packageRef adtcore:uri="/sap/bc/adt/packages/{_adt_seg(pkg)}"\n'
        '                      adtcore:type="DEVC/K"\n'
        f'                      adtcore:name="{pkg.upper()}"/>\n'
        '</blue:blueSource>'
    )


def step_bdef(client, tok, transport, bdef_source_path, bdef_name=BDEF_NAME):
    name = bdef_name
    obj = f"{BDEF_BASE}/{_adt_seg(name)}"
    print(f"\n=== BDEF: {name} ===")
    src = open(bdef_source_path, encoding="utf-8").read()
    r = client.session.post(
        client.url + BDEF_BASE, params={"corrNr": transport},
        headers={"X-CSRF-Token": tok,
                 "Content-Type": BDEF_CT + "; charset=utf-8", "Accept": BDEF_CT,
                 "sap-client": "100", "sap-language": "TR"},
        data=bdef_shell_xml(name, _zorunlu_desc(BDEF_DESC, "--bdef-desc", f"BDEF {name}"),
                            PKG).encode("utf-8"),
        verify=False, timeout=60,
    )
    print(f"[shell] POST status={r.status_code}")
    already = r.status_code == 400 and "AlreadyExists" in r.text
    if r.status_code not in (200, 201) and not already:
        print("   BODY: " + r.text[:600].replace("\n", " "))
        return False
    if already:
        print("   (zaten var → source güncelle + devam)")
    lr = client.session.post(
        client.url + obj,
        params={"_action": "LOCK", "accessMode": "MODIFY", "corrNr": transport},
        headers={"X-CSRF-Token": tok, "X-sap-adt-sessiontype": "stateful",
                 "Accept": "application/*,application/vnd.sap.as+xml;dataname=com.sap.adt.lock.result"},
        verify=False, timeout=20,
    )
    m = re.search(r"<LOCK_HANDLE[^>]*>([^<]+)</LOCK_HANDLE>", lr.text)
    handle = m.group(1) if m else None
    if not handle:
        print(f"[FAIL] LOCK status={lr.status_code} :: {lr.text[:300]}")
        return False
    try:
        pr = client.session.put(
            client.url + obj + "/source/main",
            params={"corrNr": transport, "lockHandle": handle},
            headers={"X-CSRF-Token": tok, "Content-Type": "text/plain; charset=utf-8",
                     "Accept": "*/*"},
            data=src.encode("utf-8"), verify=False, timeout=60,
        )
        print(f"[source] PUT status={pr.status_code}")
        if pr.status_code not in (200, 201, 204):
            print("   BODY: " + pr.text[:600].replace("\n", " "))
            return False
    finally:
        client.session.post(client.url + obj, params={"_action": "UNLOCK", "lockHandle": handle},
                             headers={"X-CSRF-Token": tok, "X-sap-adt-sessiontype": "stateful"},
                             verify=False, timeout=10)
    print("[OK] BDEF source pushed (inactive — behavior class sonrası birlikte aktive)")
    return True


BCLASS_NAME = "ZCL_SD001_ORDER"
BCLASS_BASE = "/sap/bc/adt/oo/classes"
BCLASS_CT = "application/vnd.sap.adt.oo.classes.v4+xml"
BCLASS_SOURCE = (
    "CLASS zcl_sd015_voyage DEFINITION\n"
    "  PUBLIC ABSTRACT FINAL\n"
    "  FOR BEHAVIOR OF ZSD001_I_ORDER.\n"
    "ENDCLASS.\n\n"
    "CLASS zcl_sd015_voyage IMPLEMENTATION.\n"
    "ENDCLASS.\n"
)


def bclass_shell_xml(name, desc, pkg):
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<class:abapClass xmlns:class="http://www.sap.com/adt/oo/classes"\n'
        '                 xmlns:adtcore="http://www.sap.com/adt/core"\n'
        f'                 adtcore:name="{name.upper()}"\n'
        f'                 adtcore:description="{xml_escape(desc)}"\n'
        '                 adtcore:type="CLAS/OC"\n'
        '                 adtcore:masterLanguage="TR"\n'
        '                 adtcore:language="TR"\n'
        '                 class:final="true"\n'
        '                 class:visibility="public">\n'
        f'  <adtcore:packageRef adtcore:uri="/sap/bc/adt/packages/{_adt_seg(pkg)}"\n'
        '                      adtcore:type="DEVC/K"\n'
        f'                      adtcore:name="{pkg.upper()}"/>\n'
        '</class:abapClass>'
    )


def step_bclass(client, tok, transport):
    """Behavior class'ı RAW REST + masterLanguage=TR ile yarat (ADR 0005 D).
    MCP adt_post_shell class'ı EN yaratıyor — bu yüzden raw REST."""
    name = BCLASS_NAME
    obj = f"{BCLASS_BASE}/{_adt_seg(name)}"
    print(f"\n=== BCLASS (TR): {name} ===")
    r = client.session.post(
        client.url + BCLASS_BASE, params={"corrNr": transport},
        headers={"X-CSRF-Token": tok,
                 "Content-Type": BCLASS_CT + "; charset=utf-8", "Accept": BCLASS_CT,
                 "sap-client": "100", "sap-language": "TR"},
        data=bclass_shell_xml(name, _zorunlu_desc(BCLASS_DESC, "--bclass-desc",
                                                  f"Behavior class {name}"),
                              PKG).encode("utf-8"),
        verify=False, timeout=60,
    )
    print(f"[shell] POST status={r.status_code}")
    already = r.status_code == 400 and "AlreadyExists" in r.text
    if r.status_code not in (200, 201) and not already:
        print("   BODY: " + r.text[:600].replace("\n", " "))
        return False
    if already:
        print("   (zaten var → source güncelle + devam)")
    lr = client.session.post(
        client.url + obj,
        params={"_action": "LOCK", "accessMode": "MODIFY", "corrNr": transport},
        headers={"X-CSRF-Token": tok, "X-sap-adt-sessiontype": "stateful",
                 "Accept": "application/*,application/vnd.sap.as+xml;dataname=com.sap.adt.lock.result"},
        verify=False, timeout=20,
    )
    m = re.search(r"<LOCK_HANDLE[^>]*>([^<]+)</LOCK_HANDLE>", lr.text)
    handle = m.group(1) if m else None
    if not handle:
        print(f"[FAIL] LOCK status={lr.status_code} :: {lr.text[:300]}")
        return False
    try:
        pr = client.session.put(
            client.url + obj + "/source/main",
            params={"corrNr": transport, "lockHandle": handle},
            headers={"X-CSRF-Token": tok, "Content-Type": "text/plain; charset=utf-8",
                     "Accept": "*/*"},
            data=BCLASS_SOURCE.encode("utf-8"), verify=False, timeout=60,
        )
        print(f"[source] PUT status={pr.status_code}")
        if pr.status_code not in (200, 201, 204):
            print("   BODY: " + pr.text[:600].replace("\n", " "))
            return False
    finally:
        client.session.post(client.url + obj, params={"_action": "UNLOCK", "lockHandle": handle},
                             headers={"X-CSRF-Token": tok, "X-sap-adt-sessiontype": "stateful"},
                             verify=False, timeout=10)
    print("[OK] TR behavior class source pushed (inactive — bactivate ile birlikte)")
    return True


def step_cdsactivate(client, tok):
    """Birden çok DDLS'i BİRLİKTE aktive (RAP composition/redirect mutual dep)."""
    names = ["ZSD001_I_ORDERDEST", "ZSD001_I_ORDER",
             "ZSD001_C_ORDERDEST", "ZSD001_C_ORDER"]
    print(f"\n=== CDS BİRLİKTE AKTİVE: {', '.join(names)} ===")
    refs = "".join(
        f'  <adtcore:objectReference '
        f'adtcore:uri="/sap/bc/adt/ddic/ddl/sources/{_adt_seg(n)}" '
        f'adtcore:name="{n}"/>\n' for n in names
    )
    body = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<adtcore:objectReferences xmlns:adtcore="http://www.sap.com/adt/core">\n'
        + refs +
        '</adtcore:objectReferences>'
    )
    r = client.session.post(
        client.url + ACTIVATION,
        params={"method": "activate", "preauditRequested": "false"},
        headers={"X-CSRF-Token": tok, "Content-Type": "application/xml",
                 "Accept": "application/xml", "sap-client": "100", "sap-language": "TR"},
        data=body.encode("utf-8"), verify=False, timeout=120,
    )
    print(f"[activate] status={r.status_code}")
    print("   " + r.text[:900].replace("\n", " "))
    return _aktivasyon_yaniti_ok(r, client, body)


def step_ccimp(client, tok, transport, ccimp_path):
    """Behavior class CCIMP (Local Types / includes/implementations) push —
    RAP determination/validation handler (lhc_*)."""
    cls = _adt_seg(BCLASS_NAME)
    obj = f"/sap/bc/adt/oo/classes/{cls}"
    inc = obj + "/includes/implementations"
    src = open(ccimp_path, encoding="utf-8").read()
    print(f"\n=== CCIMP push: {cls}/includes/implementations ===")
    lr = client.session.post(
        client.url + obj,
        params={"_action": "LOCK", "accessMode": "MODIFY", "corrNr": transport},
        headers={"X-CSRF-Token": tok, "X-sap-adt-sessiontype": "stateful",
                 "Accept": "application/*,application/vnd.sap.as+xml;dataname=com.sap.adt.lock.result"},
        verify=False, timeout=20,
    )
    m = re.search(r"<LOCK_HANDLE[^>]*>([^<]+)</LOCK_HANDLE>", lr.text)
    handle = m.group(1) if m else None
    if not handle:
        print(f"[FAIL] LOCK status={lr.status_code} :: {lr.text[:300]}")
        return False
    try:
        pr = client.session.put(
            client.url + inc,
            params={"corrNr": transport, "lockHandle": handle},
            headers={"X-CSRF-Token": tok, "Content-Type": "text/plain; charset=utf-8",
                     "Accept": "*/*"},
            data=src.encode("utf-8"), verify=False, timeout=60,
        )
        print(f"[ccimp PUT] status={pr.status_code}")
        if pr.status_code not in (200, 201, 204):
            print("   BODY: " + pr.text[:600].replace("\n", " "))
            return False
    finally:
        client.session.post(client.url + obj, params={"_action": "UNLOCK", "lockHandle": handle},
                             headers={"X-CSRF-Token": tok, "X-sap-adt-sessiontype": "stateful"},
                             verify=False, timeout=10)
    print("[OK] CCIMP pushed (inactive — pbactivate ile birlikte)")
    return True


def _projeksiyon_bdef_adi(bdef_name):
    """Interface BDEF adından projeksiyon BDEF adı (`_I_` → `_C_`). TEK tanım: `step_pbactivate`
    bunu aktive eder, `main`'in ad kapısı (B119) bunu denetler — ikisi ayrışamaz."""
    return bdef_name.upper().replace('_I_', '_C_')


def step_pbactivate(client, tok):
    """Interface BDEF + Projection BDEF + behavior class BİRLİKTE aktive."""
    print("\n=== ACTIVATE interface+projection BDEF + class ===")
    proj = _projeksiyon_bdef_adi(BDEF_NAME)
    refs = (
        f'  <adtcore:objectReference adtcore:uri="{BDEF_BASE}/{_adt_seg(BDEF_NAME)}" adtcore:name="{BDEF_NAME.upper()}"/>\n'
        f'  <adtcore:objectReference adtcore:uri="{BDEF_BASE}/{_adt_seg(proj)}" adtcore:name="{proj}"/>\n'
        f'  <adtcore:objectReference adtcore:uri="/sap/bc/adt/oo/classes/{_adt_seg(BCLASS_NAME)}" adtcore:name="{BCLASS_NAME.upper()}"/>\n'
    )
    body = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<adtcore:objectReferences xmlns:adtcore="http://www.sap.com/adt/core">\n'
            + refs + '</adtcore:objectReferences>')
    r = client.session.post(
        client.url + ACTIVATION,
        params={"method": "activate", "preauditRequested": "false"},
        headers={"X-CSRF-Token": tok, "Content-Type": "application/xml",
                 "Accept": "application/xml", "sap-client": "100", "sap-language": "TR"},
        data=body.encode("utf-8"), verify=False, timeout=120,
    )
    print(f"[activate] status={r.status_code}")
    print("   " + r.text[:900].replace("\n", " "))
    return _aktivasyon_yaniti_ok(r, client, body)


def step_bactivate(client, tok):
    """BDEF + behavior class BİRLİKTE aktive (RAP circular dependency)."""
    print(f"\n=== ACTIVATE BDEF+CLASS birlikte ===")
    body = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<adtcore:objectReferences xmlns:adtcore="http://www.sap.com/adt/core">\n'
        f'  <adtcore:objectReference adtcore:uri="{BDEF_BASE}/{_adt_seg(BDEF_NAME)}"\n'
        f'      adtcore:name="{BDEF_NAME.upper()}"/>\n'
        f'  <adtcore:objectReference adtcore:uri="/sap/bc/adt/oo/classes/{_adt_seg(BCLASS_NAME)}"\n'
        f'      adtcore:name="{BCLASS_NAME.upper()}"/>\n'
        '</adtcore:objectReferences>'
    )
    r = client.session.post(
        client.url + ACTIVATION,
        params={"method": "activate", "preauditRequested": "false"},
        headers={"X-CSRF-Token": tok, "Content-Type": "application/xml",
                 "Accept": "application/xml", "sap-client": "100", "sap-language": "TR"},
        data=body.encode("utf-8"), verify=False, timeout=90,
    )
    print(f"[activate] status={r.status_code}")
    print("   " + r.text[:900].replace("\n", " "))
    return _aktivasyon_yaniti_ok(r, client, body)


def step_srvb(client, tok, transport):
    name = SRVB_NAME
    print(f"\n=== SRVB: {name} ===")
    r = client.session.post(
        client.url + SRVB_BASE, params={"corrNr": transport},
        headers={"X-CSRF-Token": tok,
                 "Content-Type": "application/vnd.sap.adt.businessservices.servicebinding.v2+xml; charset=utf-8",
                 "Accept": "application/vnd.sap.adt.businessservices.servicebinding.v2+xml",
                 "X-sap-adt-sessiontype": "stateful",
                 "sap-client": "100", "sap-language": "TR"},
        data=srvb_xml(name, SRVD_NAME, PKG).encode("utf-8"),
        verify=False, timeout=60,
    )
    print(f"[create] POST status={r.status_code}")
    print("   BODY: " + r.text[:700].replace("\n", " "))
    return r.status_code in (200, 201)


def step_srvbactivate(client, tok):
    # SRVB create inactive döner (bindingCreated="false"); publish job
    # aktif binding ister. Kanonik /sap/bc/adt/activation (SRVD/BDEF/CDS'te
    # kanıtlı) SRVB obj URI'sine uygulanır.
    name = SRVB_NAME
    print(f"\n=== SRVB ACTIVATE: {name} ===")
    return activate(client, tok, name, f"{SRVB_BASE}/{_adt_seg(name)}")


# ── PUBLISH HÜKMÜ GÖVDEDEN KURULUR, HTTP KODUNDAN DEĞİL — TEK KAYNAK ────────────────────
# Q278 (2026-09-13, `adt_publish_service`) · Q292 (2026-09-13, bu dosyanın `step_publish`'i —
# birebir aynı kusur: `return r.status_code in (200, 201, 202)`). Hüküm buraya TAŞINDI; MCP
# tool'u (`atom._publish_hukmu`) ince sarmalayıcıdır ⇒ iki tüketici tek sözleşme.
# ÖLÇÜLEN KUSUR: var olmayan bir binding'e publish HTTP 200 + gövdede `<SEVERITY>ERROR</SEVERITY>`
# + *"Service Binding … does not exist."* döndü; araç başarı dedi (iki canlı vaka: 2026-08-07 ve
# 2026-09-10, 5 servis). Başarılı publish'in gövdesi: `<SEVERITY>OK</SEVERITY> … activated
# locally` (playbook/adt-rap.md §32.6l). Publish, `$metadata` tazeliğinin son kapısıdır ⇒
# sahte-OK bayat metadata'yı canlıda bırakır.
# KARAR — üç değerli `published` (fail-closed):
#   True  → HTTP 2xx VE gövdedeki TÜM SEVERITY değerleri tanınan başarı (`OK`)
#   False → HTTP 2xx-dışı, ya da herhangi bir SEVERITY tanınan hata (`ERROR`)
#   None  → gövde hüküm TAŞIMIYOR (SEVERITY yok) ya da tanınmayan değer ⇒ ÖLÇÜLEMEDİ;
#           `ok` yine False'tur (belirsiz gövde başarı SAYILMAZ), `publish_notice` nedenini söyler.
# ⚠ Tanınan değer kümeleri YALNIZ ölçülmüş değerleri içerir; yeni bir değer (ör. WARNING)
#   canlıda görülürse önce ÖLÇ, sonra buraya ekle — tahminle genişletme.
# ⚠ Zarf (envelope) şekli repoda HAM olarak kayıtlı değil (yalnız `<SEVERITY>`/`<LONG_TEXT>`
#   parçaları) ⇒ ayrıştırıcı zarftan BAĞIMSIZDIR: etiket yerel adıyla aranır (ad alanı
#   öneki yok sayılır), XML ayrıştırılamazsa (kırpılmış gövde) aynı arama regex'le yapılır.
PUBLISH_SEVERITY_BASARI = frozenset({"OK"})
PUBLISH_SEVERITY_HATA = frozenset({"ERROR"})
_PUBLISH_MESAJ_ETIKETLERI = ("LONG_TEXT", "SHORT_TEXT", "TEXT", "MESSAGE")
_SEVERITY_RE = re.compile(r"<(?:[\w.-]+:)?SEVERITY\b[^>]*>\s*([^<]*?)\s*</", re.IGNORECASE)
_MESAJ_RE = re.compile(r"<(?:[\w.-]+:)?(LONG_TEXT|SHORT_TEXT)\b[^>]*>\s*([^<]*?)\s*</",
                       re.IGNORECASE)


def _publish_govdesi_oku(body: str) -> tuple:
    """Publish yanıt gövdesinden (SEVERITY değerleri, mesajlar, okuma yolu) çıkar."""
    severities: list = []
    mesajlar: list = []
    metin = body or ""
    if not metin.strip():
        return severities, mesajlar, "bos"
    try:
        import xml.etree.ElementTree as ET
        root = ET.fromstring(metin)
        for el in root.iter():
            yerel = str(el.tag).rsplit("}", 1)[-1].split(":")[-1].upper()
            deger = (el.text or "").strip()
            if yerel == "SEVERITY":
                severities.append(deger.upper())
            elif yerel in _PUBLISH_MESAJ_ETIKETLERI and deger:
                mesajlar.append(deger)
        return severities, mesajlar, "xml"
    except Exception:  # noqa: BLE001 — kırpılmış/XML-olmayan gövde: regex yolu
        severities = [m.group(1).strip().upper() for m in _SEVERITY_RE.finditer(metin)]
        mesajlar = [m.group(2).strip() for m in _MESAJ_RE.finditer(metin) if m.group(2).strip()]
        return severities, mesajlar, "regex"


def publish_hukmu(status_code, body: str) -> dict:
    """Publish sonucunu HTTP kodu + GÖVDEDEKİ SAP hükmünden kur (Q278/Q292).

    Returns: {ok, published (True|False|None), severity (list), sap_message (str|None),
              body_parse, publish_probe (str)[, publish_notice (str)]}
    publish_probe: http_hata · severity_ok · severity_error · severity_yok · severity_taninmadi
    """
    severities, mesajlar, yol = _publish_govdesi_oku(body)
    mesaj = " | ".join(dict.fromkeys(mesajlar)) or None
    out: dict = {"severity": severities, "sap_message": mesaj, "body_parse": yol}
    if status_code not in (200, 201, 202):
        out.update(ok=False, published=False, publish_probe="http_hata")
        out["publish_notice"] = "PUBLISH BAŞARISIZ — HTTP %s. %s" % (status_code, mesaj or "")
        return out
    if any(s in PUBLISH_SEVERITY_HATA for s in severities):
        out.update(ok=False, published=False, publish_probe="severity_error")
        out["publish_notice"] = (
            "PUBLISH BAŞARISIZ — HTTP %s ama gövdede SEVERITY=ERROR: %s. HTTP kodu başarı "
            "KANITI DEĞİLDİR. SRVB adını ölç (SRVD adı ≠ SRVB adı olabilir; binding aktif mi?)."
            % (status_code, mesaj or "mesaj yok"))
        return out
    if severities and all(s in PUBLISH_SEVERITY_BASARI for s in severities):
        out.update(ok=True, published=True, publish_probe="severity_ok")
        return out
    if not severities:
        out.update(ok=False, published=None, publish_probe="severity_yok")
        out["publish_notice"] = (
            "PUBLISH ÖLÇÜLEMEDİ — HTTP %s ama gövde SEVERITY taşımıyor (okuma yolu: %s). "
            "Bu 'publish edildi' DEĞİLDİR: `GET /sap/opu/odata/sap/<SRVB>/$metadata` ile teyit et."
            % (status_code, yol))
        return out
    out.update(ok=False, published=None, publish_probe="severity_taninmadi")
    out["publish_notice"] = (
        "PUBLISH ÖLÇÜLEMEDİ — gövdede TANINMAYAN SEVERITY %s (tanınan: OK/ERROR). Başarı "
        "SAYILMADI: `$metadata` ile teyit et; değer canlıda doğrulanırsa `PUBLISH_SEVERITY_*` "
        "kümesine eklenir (scripts/create_rap_service.py). %s" % (severities, mesaj or ""))
    return out


def step_publish(client, tok):
    """Binding'i publish et. Dönüş ÜÇ DEĞERLİ (Q292): True (SEVERITY=OK) · False (HTTP hata /
    SEVERITY=ERROR) · None (gövde hüküm taşımıyor ⇒ ÖLÇÜLEMEDİ). Yalnız True truthy'dir:
    `main` None'da da zinciri durdurur ve exit 1 verir (belirsiz gövde başarı SAYILMAZ)."""
    print(f"\n=== PUBLISH: {SRVB_NAME} ===")
    # discovery: /businessservices/odatav2/publishjobs{?servicename,serviceversion}
    r = client.session.post(
        client.url + PUBLISH_V2,
        params={"servicename": SRVB_NAME, "serviceversion": "0001"},
        headers={"X-CSRF-Token": tok, "Content-Type": "application/xml",
                 "Accept": "application/xml, application/vnd.sap.as+xml;charset=UTF-8;dataname=com.sap.adt.StatusMessage",
                 "sap-client": "100", "sap-language": "TR"},
        data=publish_xml(SRVB_NAME).encode("utf-8"), verify=False, timeout=120,
    )
    print(f"[publish] POST status={r.status_code}")
    govde = getattr(r, "text", "") or ""
    print("   BODY: " + govde[:900].replace("\n", " "))
    # ⛔ Q292: HTTP 2xx başarı KANITI DEĞİL — hüküm gövdedeki SEVERITY'den (publish_hukmu).
    hukum = publish_hukmu(r.status_code, govde)
    print(f"[publish] hukum: published={hukum['published']} probe={hukum['publish_probe']} "
          f"severity={hukum['severity']}")
    if hukum.get("publish_notice"):
        etiket = "FAIL" if hukum["published"] is False else "OLCULEMEDI"
        print(f"[{etiket}] {hukum['publish_notice']}")
    if hukum["published"] is True:
        # #455: SEVERITY=OK + $metadata 200 hub kaydının TAŞINABİLİR olduğunu söylemez.
        # Uyarıdır, dönüşü değiştirmez (zincir ve exit kodu aynı kalır).
        for satir in hub_kaydi_satirlari(hub_kaydi_olc(client, SRVB_NAME, "0001")):
            print(satir)
    return hukum["published"]


# ── #455 (2026-11-29) — YAYIN SONRASI GATEWAY HUB KAYDI: PAKET + İSTEK ÖLÇÜMÜ (salt okur) ──────
# ÖLÇÜLEN KUSUR: ADT publish (`publishjobs`) SEVERITY=OK döner, `$metadata` 200 verir, ama hub
# kaydını (R3TR IWSG + R3TR IWOM) `$TMP`'de ve hiçbir isteğe girmemiş bırakır ⇒ paketten kurulan
# taşıma servisi hedefe GÖTÜRMEZ; kusur yalnız taşımada görünür. Ölçüm (2026-11-29, tek tüketici
# sistem, DEV, salt okur): Z IWSG 2/767 ve Z IWOM 2/765 `$TMP`'de; paketli olup E071'de olmayan
# IWSG/IWOM 0. Aynı servisin SRVB/IWSV/IWMO'su paketteydi.
# NEDEN `$TMP` (#455 2. faz, B121 — SAP standart kaynağı okundu, S/4 2025): bu SAP TASARIMIDIR.
# Zincir `CL_ADT_ODATAV2_PUBLISH_RES` (query yalnız servicename/serviceversion/srvd) →
# `CL_ODATAV2_BINDING_TYPE_IMPL.publish_service` → `CL_RAP_SERVICE_BINDING_V2~publish_locally`;
# `publish_locally` imzasında paket/istek parametresi YOK, gövdede SAP'nin kendi yorumu "for S4-dev
# we generate the customizing (frontend) artefact into $TMP" + `iv_package = '$TMP'` (unpublish
# yolunda da aynı). ⇒ İsteğe `corrNr`/paket eklemek işe YARAMAZ; pakete alma AYRI bir adımdır
# (her yayından sonra, taşımadan önce). Kontrol grubu: paketli görünen 30 servisin IWSG'si yayından
# sonra ayrı ve toplu bir istekle pakete alınmıştı.
# KARAR: OA2S HÜKME GİRMEZ, yalnız bilgi olarak raporlanır — aynı sistemde Z OA2S 30/30 `$TMP`'de,
# hub kaydı paketli 28 serviste de (sağlıklı serviste uyarı = her yayında gürültü).
# KARAR: uyarıdır, `ok`/dönüş DÜŞMEZ (`$TMP` deneme servisi meşrudur). Bulunamayan kayıt
# "taşınabilir" SAYILMAZ ⇒ ÖLÇÜLEMEDİ (bulunamadı ≠ yok; kaydın yayından gecikmeli yazılıp
# yazılmadığı ÖLÇÜLMEDİ).
# AD KAYNAĞI (B121): IWSG/IWOM adı TÜRETİLMEZ, OKUNUR — `/IWFND/I_MED_SRH` (`OBJECT_NAME` = SRVB adı
# → `SRV_IDENTIFIER` = TADIR IWSG adı) → `/IWFND/I_MED_SRG` (`SRV_IDENTIFIER` → `MODEL_IDENTIFIER` =
# TADIR IWOM adı; birden çok model varsa HEPSİ zorunlu).
# `IS_ACTIVE` domain'i `/IWFND/MED_MDL_ACTIVE_FLAG`: DD07T `A` = Active, `I` = Inactive (canlı
# `GROUP BY is_active` → 838/838 `A`). Yalnız `I` hükümden düşer; boş/bilinmeyen değer SIKI yönde
# (zorunlu) sayılır. Bütün satırlar `I` ise yine hepsi zorunlu (sıkı yön).
# Sürüm SRH `SERVICE_VERSION` kolonundan süzülür (kolon canlıda var); kolon boş gelen satırda
# `SRV_IDENTIFIER` sonundaki `_<VER>` eki kullanılır.
# Ölçüldü (DEV, salt okur): Z servis `…_O2_0001` → `…_O2_0001_BE`; namespace'li `/<NS>/…_O2_0001` →
# `/<NS>/…_O2_MDL_0001_BE` (`_MDL` elle kayıtta verilen model adından gelir ⇒ servis adından
# türetilemez). Namespace'li 41 IWOM'un 33'ü bu zincirle bir servise bağlandı (kalan 8 SAP yan modeli).
# ⚠ SRH/SRG SAP İÇ tablolarıdır, released DEĞİL — sürüm değişiminde kırılabilir. Zincir okunamazsa
# ya da kayıt döndürmezse ESKİ yol aynen çalışır (Z: ad türetme + TADIR; namespace'li: IWOM
# ÖLÇÜLEMEDİ) ve `ad_kaynagi` bunu söyler: `zincir` · `turetildi_bos` (zincir kayıt döndürmedi) ·
# `turetildi_okunamadi` (zincir sorgusu düştü / tanınmayan yanıt / okunan ad süzgeçten geçmedi) ·
# `ad_gecersiz` (binding adı/sürümü ölçüme uygun değil, sorgu gönderilmedi).
# Namespace'li binding (`/<NS>/X`) — PR #464 bug kapısı düzeltmesi (zincir boşken geçerli):
#   IWSG/OA2S adayları `/<NS>/X_<VER>` (BİRİNCİL) + namespace'siz `X_<VER>` (Z adlı ARTIK). Z adlı
#   kayıt bildirimde (Issue #455) gözlendi; B121 ölçümünde YENİDEN ÜRETİLEMEDİ (SAP kodu namespace'i
#   servis adından çıkarır: `iv_namespace = rs_name_split_namespace( service_name )`). Aday yine
#   aranır: birincil bulunursa hüküm YALNIZ ondan kurulur, artık `bilgi`ye düşer (`artik: True`);
#   birincil yoksa bulunan artık hükme girer.
#   Zincir boşsa IWOM adı TAHMİN EDİLMEZ (`IWSG+_BE` yalnız Z adında doğrudur) ⇒ IWOM ÖLÇÜLEMEDİ.
#   Otomatik, released, paketli kayıt yolu BULUNAMADI (non-released `/IWFND/CL_COF_FACADE->
#   ACTIVATE_SERVICE` araştırıldı, DENENMEDİ); elle yol notice'te (`_NS_ELLE_YOL` · `_Z_ELLE_YOL`).
# Bu ölçüm `$metadata` HTTP probunun yerini TUTMAZ (tablo kaydı ≠ servis çalışıyor).
HUB_HUKUM_TURLERI = ("IWSG", "IWOM")
HUB_BILGI_TURLERI = ("OA2S",)
_HUB_AD_RE = re.compile(r"^[A-Z0-9_/]{1,40}$")
_DP_NS = "{http://www.sap.com/adt/dataPreview}"
_HUB_SRH = "/IWFND/I_MED_SRH"     # SRVB adı → hub servis kimliği (= TADIR IWSG adı); released DEĞİL
_HUB_SRG = "/IWFND/I_MED_SRG"     # hub servis kimliği → model kimliği (= TADIR IWOM adı); released DEĞİL


def _datapreview_satirlari(xml_metni):
    """`datapreview/freestyle` yanıtı → satır sözlükleri. Kardeş ayrıştırıcıyla aynı kararlar
    (sap_adt_lib E070 hayalet okuyucusu): değer `<dataSet><data>` ELEMAN METNİNDEDİR; kolonsuz
    gövde yalnız `totalRows`=0 diyorsa meşru boştur, aksi hâlde tanınmayan yanıttır (ValueError)."""
    import xml.etree.ElementTree as ET
    root = ET.fromstring(xml_metni)
    kolonlar = {}
    for col in root.iter(_DP_NS + "columns"):
        meta = col.find(_DP_NS + "metadata")
        ad = (meta.get(_DP_NS + "name") if meta is not None else "") or ""
        kolonlar[ad.upper()] = [(d.text or "").strip() for d in col.iter(_DP_NS + "data")]
    if not kolonlar:
        toplam = root.find(".//" + _DP_NS + "totalRows")
        if toplam is not None and (toplam.text or "").strip() == "0":
            return []
        raise ValueError("datapreview yanıtında kolon yok")
    n = max(len(v) for v in kolonlar.values())
    return [{k: (v[i] if i < len(v) else "") for k, v in kolonlar.items()} for i in range(n)]


def hub_kaydi_adlari(srvb, version="0001"):
    """{tür: [aday OBJ_NAME…]} — listenin İLK elemanı BİRİNCİL addır, kalanı artık adayıdır.
    TÜRETİLMİŞ adlar: SRH→SRG zinciri boşken/okunamazken kullanılan ESKİ yol (ad doğrulaması her
    durumda burada yapılır). Z binding (ölçüldü): IWSG/OA2S `<SRVB>_<VER>`, IWOM `<SRVB>_<VER>_BE`.
    Namespace'li binding: IWSG/OA2S `[/<NS>/X_<VER>, X_<VER>]`; IWOM `[]` = ad TÜRETİLEMEZ
    (model adı servis adından çıkmaz, emsal `…_MDL_<VER>_BE`) ⇒ hükümde ÖLÇÜLEMEDİ.
    Geçersiz ad/sürüm → ValueError (SQL'e literal girmez)."""
    from utils.ad_politikasi import ad_namespace
    ad = str(srvb or "").strip().upper()
    ver = str(version or "").strip()
    if not _HUB_AD_RE.match(ad) or not re.fullmatch(r"\d{1,4}", ver):
        raise ValueError("binding adı/sürümü ölçüme uygun değil: %r / %r" % (srvb, version))
    ver = ver.zfill(4)
    kokler = [ad]
    ns = ad_namespace(ad)
    if ns:
        kokler.append(ad[len(ns):])         # Z adlı artık (Issue #455, tek tüketici gözlemi)
    iwsg = ["%s_%s" % (k, ver) for k in kokler]
    iwom = [] if ns else [iwsg[0] + "_BE"]  # namespace'li model adı türetilemez — tahmin YOK
    return {"IWSG": iwsg, "IWOM": iwom, "OA2S": list(iwsg)}


def _sql_liste(degerler):
    return ", ".join("'%s'" % d for d in degerler)


def _hub_ad(deger):
    """SAP'den okunan ad SQL literaline girmeden aynı süzgeçten geçer (tırnak/uzunluk)."""
    a = str(deger or "").strip().upper()
    if not _HUB_AD_RE.match(a):
        raise ValueError("SRH/SRG'den okunan ad ölçüme uygun değil: %r" % (deger,))
    return a


def hub_zinciri_oku(adt, srvb, version="0001"):
    """SRH → SRG zinciri: {"IWSG": [...], "IWOM": [...]} — boş liste = o eksende kayıt YOK.
    İki salt okur SELECT (`adt.run_query`); SRH boşsa SRG sorgulanmaz. Hata/tanınmayan yanıt
    istisna olarak ÇAĞIRANA gider (`hub_kaydi_olc` eski yola düşer)."""
    ad = _hub_ad(srvb)
    ver = str(version).strip().zfill(4)
    srh = _datapreview_satirlari(adt.run_query(
        "SELECT SRV_IDENTIFIER, OBJECT_NAME, SERVICE_VERSION FROM %s WHERE OBJECT_NAME = '%s'"
        % (_HUB_SRH, ad), row_number=50))
    iwsg = sorted({_hub_ad(s.get("SRV_IDENTIFIER")) for s in srh
                   if str(s.get("OBJECT_NAME", "")).strip().upper() == ad and _srh_surumu_uyar(s, ver)})
    if not iwsg:
        return {"IWSG": [], "IWOM": []}
    srg = _datapreview_satirlari(adt.run_query(
        "SELECT SRV_IDENTIFIER, MODEL_IDENTIFIER, IS_ACTIVE FROM %s WHERE SRV_IDENTIFIER IN ( %s )"
        % (_HUB_SRG, _sql_liste(iwsg)), row_number=50))
    ilgili = [s for s in srg if str(s.get("SRV_IDENTIFIER", "")).strip().upper() in iwsg
              and str(s.get("MODEL_IDENTIFIER", "")).strip()]
    # IS_ACTIVE (domain /IWFND/MED_MDL_ACTIVE_FLAG): A = Active, I = Inactive. Yalnız `I` düşer;
    # boş/bilinmeyen değer SIKI yönde zorunlu kalır; hepsi `I` ise yine hepsi zorunlu.
    secili = [s for s in ilgili if str(s.get("IS_ACTIVE", "")).strip().upper() not in _SRG_PASIF] or ilgili
    iwom = sorted({_hub_ad(s.get("MODEL_IDENTIFIER")) for s in secili})
    return {"IWSG": iwsg, "IWOM": iwom}


_SRG_PASIF = frozenset({"I"})     # DD07T /IWFND/MED_MDL_ACTIVE_FLAG: I = Inactive (A = Active)


def _srh_surumu_uyar(satir, ver):
    """SRH satırı istenen sürümde mi: `SERVICE_VERSION` doluysa ondan (sayısal kıyas, baştaki
    sıfırlar önemsiz), boşsa `SRV_IDENTIFIER` sonundaki `_<VER>` ekinden."""
    sv = str(satir.get("SERVICE_VERSION", "")).strip()
    if sv:
        return sv.isdigit() and int(sv) == int(ver)
    return str(satir.get("SRV_IDENTIFIER", "")).strip().upper().endswith("_" + ver)


_HUB_TMP_TASARIM = (
    "`$TMP` SAP tasarımıdır: ADT local publish hub kaydını `$TMP`'ye yazar "
    "(`CL_RAP_SERVICE_BINDING_V2~publish_locally`, `iv_package = '$TMP'`; paket/istek parametresi yok) "
    "⇒ pakete alma AYRI adımdır, her yayından sonra ve taşımadan önce yapılır. ")
_Z_ELLE_YOL = (
    "Z adlı servis: SE03 ile mevcut IWSG/IWOM'u servisin paketine ve bir isteğe al → TADIR/E071 ile "
    "doğrula; reddedilirse kaydı /IWFND/MAINT_SERVICE ile yeniden yap.")
_NS_ELLE_YOL = (
    "Namespace'li servis: elle yol (Issue #455'te ölçüldü) unpublish → /IWFND/MAINT_SERVICE'te `%s` "
    "teknik ad + model + paket + istek → TADIR/E071/`$metadata` ile doğrula (yayınlıyken SRVB paketi "
    "değiştirilemez; servis arada 403 ile kapalı kalır). Bildirimde Z adlı kaydı NS paketine almak "
    "(Z→NS paket değişikliği) reddedilmişti; Z adlı kayıt B121 ölçümünde yeniden üretilemedi; oluşmuşsa IWSG/IWOM TADIR artığı `$TMP`'de kalır "
    "(bu ölçüm onu `bilgi`de artık olarak gösterir).")
_IWOM_TURETILEMEZ = (
    "IWOM ÖLÇÜLEMEDİ: SRH→SRG zinciri model kaydı döndürmedi ve namespace'li binding'de model adı servis "
    "adından türetilemez (emsal `…_MDL_<VER>_BE`) — TADIR IWOM'u elle kontrol et.")


def hub_kaydi_hukmu(tadir, e071, adlar, srvb, zorunlu=None):
    """Saf hüküm: TADIR + E071 satırları → {hukum, nesneler, bilgi, aranan[, notice]}.

    `zorunlu` ({tür: [ad…]}, SRH→SRG zincirinden OKUNAN adlar) verilen türde: listedeki HER ad
    hükme girer, bulunamayan ad o türü `eksik` yapar; aday listesinin geri kalanı (namespace'li
    binding'in Z adlı artığı) yalnız `bilgi`ye `artik: True` ile düşer.
    `zorunlu` verilmeyen türde ESKİ kural: aday listesinin ilk elemanı BİRİNCİL addır; birincil
    bulunursa hüküm yalnız ondan kurulur, bulunan diğer adaylar `bilgi`ye `artik: True` ile düşer.
    Aday listesi BOŞ olan hüküm türü (zincirsiz namespace'li IWOM) ad türetilemediği için ölçülmez.
    hukum: `tasinabilir` (IWSG ve IWOM bulundu, ikisi de `$` ile başlamayan pakette ve en az bir
           istekte) · `uyari` (hükme giren bir hub nesnesi yerel pakette ya da hiçbir istekte değil)
           · `olculemedi` (hükme giren türlerden biri bulunamadı ya da adı türetilemedi)."""
    from utils.ad_politikasi import ad_namespace
    ns = ad_namespace(str(srvb or "").strip().upper())
    zorunlu = zorunlu or {}
    istekler = {}
    for s in e071:
        istekler.setdefault((s.get("OBJECT", ""), s.get("OBJ_NAME", "")), set()).add(s.get("TRKORR", ""))
    nesneler, bilgi, sorunlar, eksik, turetilemez, eksik_adlar = [], [], [], [], [], {}
    for tur in HUB_HUKUM_TURLERI + HUB_BILGI_TURLERI:
        adaylar = adlar.get(tur, [])
        if tur in HUB_HUKUM_TURLERI and not adaylar:
            turetilemez.append(tur)
            continue
        bulunan = [s for s in tadir if s.get("OBJECT") == tur and s.get("OBJ_NAME") in adaylar]
        if tur in zorunlu:                          # zincirden okunan ad: HER biri zorunlu
            hukme = [s for s in bulunan if s.get("OBJ_NAME") in zorunlu[tur]]
            kayip = sorted(set(zorunlu[tur]) - {s.get("OBJ_NAME") for s in hukme})
        else:
            birincil = [s for s in bulunan if s.get("OBJ_NAME") == adaylar[0]]
            hukme = birincil or bulunan             # birincil varsa artık hükme GİRMEZ
            kayip = [] if bulunan else list(adaylar)
        for s in bulunan:
            paket = s.get("DEVCLASS", "")
            ist = sorted(i for i in istekler.get((tur, s.get("OBJ_NAME")), set()) if i)
            kayit = {"object": tur, "obj_name": s.get("OBJ_NAME"), "devclass": paket,
                     "yerel_paket": paket.startswith("$"), "istekler": ist}
            if s not in hukme:
                kayit["artik"] = True
            if tur not in HUB_HUKUM_TURLERI or s not in hukme:
                bilgi.append(kayit)
                continue
            nesneler.append(kayit)
            if kayit["yerel_paket"]:
                sorunlar.append("%s %s yerel pakette (%s)" % (tur, kayit["obj_name"], paket))
            if not ist:
                sorunlar.append("%s %s hiçbir istekte değil (E071)" % (tur, kayit["obj_name"]))
        if tur in HUB_HUKUM_TURLERI and kayip:
            eksik.append(tur)
            eksik_adlar[tur] = kayip                # notice yalnız BULUNAMAYAN adları yazar
    out = {"nesneler": nesneler, "bilgi": bilgi, "aranan": adlar}
    if sorunlar:
        out["hukum"] = "uyari"
        out["notice"] = (
            "HUB KAYDI TAŞINAMAZ OLABİLİR (%s): %s. Yayın başarılı ve `$metadata` 200 olsa da paketten "
            "kurulan taşıma bu kaydı hedefe götürmez. " % (srvb, "; ".join(sorunlar)))
        if any(n["yerel_paket"] for n in nesneler):
            out["notice"] += _HUB_TMP_TASARIM
        out["notice"] += (_NS_ELLE_YOL % ns if ns else _Z_ELLE_YOL)
        if eksik:
            out["notice"] += " Ayrıca bulunamadı: %s." % "; ".join(
                "%s=%s" % (t, "|".join(eksik_adlar[t])) for t in eksik)
        if turetilemez:
            out["notice"] += " " + _IWOM_TURETILEMEZ
    elif eksik or turetilemez:
        out["hukum"] = "olculemedi"
        parcalar = []
        if eksik:
            parcalar.append(
                "%s TADIR'da aranan adla bulunamadı (%s) — kayıt başka adla mı, yayından sonra mı "
                "yazıldı ÖLÇÜLMEDİ, TADIR IWSG/IWOM'u elle kontrol et." % (
                    ", ".join(eksik),
                    "; ".join("%s=%s" % (t, "|".join(eksik_adlar[t])) for t in eksik)))
        if turetilemez:
            parcalar.append(_IWOM_TURETILEMEZ)
        if nesneler:
            parcalar.append("Ölçülen: " + ", ".join(
                "%s %s → %s (%d istek)" % (n["object"], n["obj_name"], n["devclass"], len(n["istekler"]))
                for n in nesneler) + ".")
        out["notice"] = "HUB KAYDI ÖLÇÜLEMEDİ (%s): Bu 'taşınabilir' DEĞİLDİR. %s" % (srvb, " ".join(parcalar))
    else:
        out["hukum"] = "tasinabilir"
    return out


_AD_KAYNAGI_NOTU = {
    "zincir": "IWSG/IWOM adı %s → %s zincirinden OKUNDU (SAP iç tabloları, released değil — sürüm "
              "değişiminde kırılabilir)." % (_HUB_SRH, _HUB_SRG),
    "turetildi_bos": "SRH→SRG zinciri bu binding için kayıt döndürmedi → ESKİ yol: ad servis adından "
                 "türetildi (Z: `<SRVB>_<VER>` / `…_BE`; namespace'li IWOM türetilmez).",
}


def _zincirli_adlar(adlar, zincir):
    """Zincirden okunan adları aday listesine işler → (adlar, zorunlu). Zincirin boş döndüğü eksen
    ESKİ aday listesiyle kalır (Z: türetilmiş ad; namespace'li IWOM: boş = ÖLÇÜLEMEDİ)."""
    yeni, zorunlu = dict(adlar), {}
    if zincir.get("IWSG"):
        artik = [a for a in adlar.get("IWSG", [])[1:] if a not in zincir["IWSG"]]
        yeni["IWSG"] = list(zincir["IWSG"]) + artik
        yeni["OA2S"] = list(yeni["IWSG"])
        zorunlu["IWSG"] = list(zincir["IWSG"])
    if zincir.get("IWOM"):
        yeni["IWOM"] = list(zincir["IWOM"])
        zorunlu["IWOM"] = list(zincir["IWOM"])
    return yeni, zorunlu


def hub_kaydi_olc(adt, srvb, version="0001"):
    """Yayın sonrası hub kaydını ölç (salt okur SELECT'ler, `adt.run_query`): önce SRH→SRG zinciri
    (ad OKUNUR), sonra TADIR + E071. ASLA istisna fırlatmaz: ölçüm düşerse `hukum: olculemedi` +
    notice döner (yayının kendi hükmüne dokunmaz). Zincir okunamaz/boşsa eski yol (ad türetme);
    hangisinin kullanıldığını `ad_kaynagi` (`zincir` | `turetildi_bos` | `turetildi_okunamadi` |
    `ad_gecersiz`) + `ad_kaynagi_notu` söyler."""
    try:
        adlar = hub_kaydi_adlari(srvb, version)
    except ValueError as exc:
        return {"hukum": "olculemedi", "nesneler": [], "bilgi": [], "ad_kaynagi": "ad_gecersiz",
                "ad_kaynagi_notu": "binding adı/sürümü ölçüme uygun değil — hiçbir sorgu gönderilmedi.",
                "notice": "HUB KAYDI ÖLÇÜLEMEDİ: %s" % exc}
    zorunlu, kaynak, notu = {}, "turetildi_bos", _AD_KAYNAGI_NOTU["turetildi_bos"]
    try:
        zincir = hub_zinciri_oku(adt, srvb, version)
        if zincir["IWSG"]:
            adlar, zorunlu = _zincirli_adlar(adlar, zincir)
            kaynak, notu = "zincir", _AD_KAYNAGI_NOTU["zincir"]
            if not zincir["IWOM"]:
                notu += " SRG model kaydı döndürmedi → IWOM ekseni eski yolla."
    except Exception as exc:                                     # noqa: BLE001 — zincir yan kanaldır
        kaynak = "turetildi_okunamadi"
        notu = ("SRH→SRG zinciri OKUNAMADI (%s: %s; SAP iç tabloları, released değil — sürüm "
                "değişiminde kırılabilir) → ESKİ yol: ad servis adından türetildi."
                % (type(exc).__name__, str(exc)[:120]))
    ek = {"ad_kaynagi": kaynak, "ad_kaynagi_notu": notu}
    tumu = sorted({a for v in adlar.values() for a in v})
    turler = _sql_liste(HUB_HUKUM_TURLERI + HUB_BILGI_TURLERI)
    try:
        tadir = _datapreview_satirlari(adt.run_query(
            "SELECT OBJECT, OBJ_NAME, DEVCLASS FROM TADIR WHERE PGMID = 'R3TR' AND OBJECT IN ( %s ) "
            "AND OBJ_NAME IN ( %s )" % (turler, _sql_liste(tumu)), row_number=50))
        e071 = _datapreview_satirlari(adt.run_query(
            "SELECT TRKORR, OBJECT, OBJ_NAME FROM E071 WHERE PGMID = 'R3TR' AND OBJECT IN ( %s ) "
            "AND OBJ_NAME IN ( %s )" % (turler, _sql_liste(tumu)), row_number=500))
        out = hub_kaydi_hukmu(tadir, e071, adlar, srvb, zorunlu)
    except Exception as exc:                                     # noqa: BLE001 — ölçüm yan kanaldır
        out = {"hukum": "olculemedi", "nesneler": [], "bilgi": [], "aranan": adlar,
               "notice": "HUB KAYDI ÖLÇÜLEMEDİ (%s): TADIR/E071 ölçümü düştü — %s: %s"
                         % (srvb, type(exc).__name__, str(exc)[:200])}
    out.update(ek)
    if out.get("notice"):
        out["notice"] += " Ad kaynağı: " + notu
    return out


def hub_kaydi_satirlari(olcum):
    """CLI çıktısı: hüküm etiketli satırlar (`[UYARI]` · `[OLCULEMEDI]` · `[OK]`)."""
    h = olcum.get("hukum")
    if h == "tasinabilir":
        satirlar = ["[OK] hub kaydı paketli ve istekte: " + ", ".join(
            "%s %s → %s (%d istek)" % (n["object"], n["obj_name"], n["devclass"], len(n["istekler"]))
            for n in olcum.get("nesneler", []))]
        if olcum.get("ad_kaynagi_notu"):              # uyarı/ölçülemedi'de not zaten notice içinde
            satirlar.append("   ad kaynağı: " + olcum["ad_kaynagi_notu"])
    else:
        satirlar = ["[%s] %s" % ("UYARI" if h == "uyari" else "OLCULEMEDI", olcum.get("notice", ""))]
    for b in olcum.get("bilgi", []):
        satirlar.append("   bilgi (hükme girmez): %s %s → %s%s" % (
            b["object"], b["obj_name"], b["devclass"], " (namespace'siz artık aday)" if b.get("artik") else ""))
    return satirlar


def step_e2e(client):
    """Canli servise composition deep-create: header + 1 varis limani.
    Numbering (NR ZSD001_VN) + KR-VOY validasyon + composition CRUD kaniti."""
    base = odata_servis_yolu(SRVB_NAME)   # G3: Z/Y -> ODATA_V2_BASE/<SRVB> (ayni)
    # CSRF — OData servisinin kendi token'i
    rg = client.session.get(client.url + base + "/", params={"sap-client": "100"},
                            headers={"X-CSRF-Token": "Fetch"}, verify=False, timeout=30)
    tok = rg.headers.get("X-CSRF-Token", "")
    print(f"[e2e] OData CSRF: {tok[:16]}... status={rg.status_code}")
    import json as _j
    body = {
        "VoyageNo": "9000000005",
        "Description": "E2E Test Sefer",
        "SalesOrganization": "1500",
        "DeparturePort": "TRIST",
        "to_Destination": {"results": [{"DestinationPort": "DEHAM"}]},
    }
    r = client.session.post(
        client.url + base + "/ZSD001_C_ORDER",
        params={"sap-client": "100", "sap-language": "TR"},
        headers={"X-CSRF-Token": tok, "Content-Type": "application/json",
                 "Accept": "application/json"},
        data=_j.dumps(body).encode("utf-8"), verify=False, timeout=60,
    )
    print(f"[e2e] deep-create POST status={r.status_code}")
    print("   " + r.text[:1200].replace("\n", " "))
    return r.status_code in (200, 201)


def step_verify(client):
    url = client.url + f"{odata_servis_yolu(SRVB_NAME)}/$metadata"   # G3
    r = client.session.get(url, params={"sap-client": "100"}, verify=False, timeout=30)
    print(f"\n=== VERIFY $metadata ===\n{url}\nstatus={r.status_code} len={len(r.text)}")
    print("   " + r.text[:300].replace("\n", " "))
    return r.status_code == 200


def step_discover(client):
    """ADT discovery: srvd/businessservices collection'larının kabul ettiği
    content-type template'lerini sistemin kendisinden oku (tahminsiz)."""
    r = client.session.get(client.url + "/sap/bc/adt/discovery",
                            params={"sap-client": "100"}, verify=False, timeout=30)
    txt = r.text
    print(f"[discovery] status={r.status_code} len={len(txt)}")
    # collection href + accept template'leri yakala
    for kw in ("oo/classes", "abapClass", "classes</atom:title"):
        idx = 0
        low = txt.lower()
        while True:
            p = low.find(kw, idx)
            if p == -1:
                break
            seg = txt[max(0, p - 400): p + 400]
            print(f"\n--- '{kw}' @ {p} ---\n{seg}")
            idx = p + len(kw)
    return True


def step_probe(client, url, accept=None):
    h = {"sap-client": "100", "sap-language": "TR"}
    if accept:
        h["Accept"] = accept
    r = client.session.get(client.url + url, headers=h, verify=False, timeout=30)
    print(f"[probe GET] {url}\nstatus={r.status_code} len={len(r.text)}\n")
    print(r.text[:4000])
    return r.status_code == 200


def main():
    global SRVD_NAME, SRVB_NAME, EXPOSE_CDS, SRVD_LABEL, SRVB_LABEL, EXPOSE_EXTRA, PKG
    global BDEF_DESC, BCLASS_DESC
    global BDEF_NAME, BCLASS_NAME, BCLASS_SOURCE
    ap = argparse.ArgumentParser()
    ap.add_argument("--step", required=True,
                    choices=["discover", "types", "probe", "srvd", "bdef",
                             "bclass", "ccimp", "bactivate", "pbactivate",
                             "cdsactivate", "srvb", "srvbactivate",
                             "publish", "verify", "e2e", "all"])
    ap.add_argument("--transport", default="")
    ap.add_argument("--url", default="")
    ap.add_argument("--accept", default="")
    ap.add_argument("--bdef-source",
                    default=SOURCE_ROOT_NAME + "/SD/ZSD001_CLC/cds/ZSD001_I_ORDER.bdef")
    ap.add_argument("--bdef-name", default=BDEF_NAME)
    ap.add_argument("--ccimp-source",
                    default=SOURCE_ROOT_NAME + "/SD/ZSD001_CLC/classes/ZCL_SD001_ORDER.ccimp.abap")
    ap.add_argument("--bclass-name", default="",
                    help="behavior class adı (override; default ZCL_SD001_ORDER)")
    ap.add_argument("--srvd-name", default="")
    ap.add_argument("--srvb-name", default="")
    ap.add_argument("--expose-root", default="")
    ap.add_argument("--srvd-label", default="")
    ap.add_argument("--srvb-label", default="",
                    help="SRVB (servis bağlama) description (per-servis); boşsa "
                         "SRVD_LABEL'dan '<label> bağlama' türetilir")
    ap.add_argument("--bdef-desc", default="",
                    help="BDEF açıklaması (TR, ZORUNLU — bdef/all adımlarında). "
                         "Varsayılan YOK: Z obje metnini AI önerir, "
                         "kullanıcı onaylar; araç metin üretmez")
    ap.add_argument("--bclass-desc", default="",
                    help="Behavior class açıklaması (TR, ZORUNLU — bclass/all "
                         "adımlarında). Varsayılan YOK (ADR 0005-D)")
    ap.add_argument("--expose-extra", default="",
                    help="virgülle ayrılmış ek expose CDS listesi")
    ap.add_argument("--package", default="",
                    help="hedef paket (default ZSD001_CLC; başka modül/paket "
                         "için ZORUNLU override — yoksa objeler yanlış pakete "
                         "yaratılır)")
    a = ap.parse_args()
    if a.package:
        PKG = a.package
    if a.bdef_name:
        BDEF_NAME = a.bdef_name
    if a.bclass_name:
        BCLASS_NAME = a.bclass_name
        BCLASS_SOURCE = (
            f"CLASS {a.bclass_name.lower()} DEFINITION\n"
            "  PUBLIC ABSTRACT FINAL\n"
            f"  FOR BEHAVIOR OF {BDEF_NAME}.\n"
            "ENDCLASS.\n\n"
            f"CLASS {a.bclass_name.lower()} IMPLEMENTATION.\n"
            "ENDCLASS.\n"
        )
    if a.srvd_name:
        SRVD_NAME = a.srvd_name
    if a.srvb_name:
        SRVB_NAME = a.srvb_name
    if a.expose_root:
        EXPOSE_CDS = a.expose_root
    if a.srvd_label:
        SRVD_LABEL = a.srvd_label
    if a.srvb_label:
        SRVB_LABEL = a.srvb_label
    if a.bdef_desc:
        BDEF_DESC = a.bdef_desc
    if a.bclass_desc:
        BCLASS_DESC = a.bclass_desc
    if a.expose_extra:
        EXPOSE_EXTRA = [x.strip() for x in a.expose_extra.split(",")
                        if x.strip()]
    # ADR 0005-A ad kapısı (B119): adımın YAZDIĞI / aktive ettiği nesne adları istemci KURULMADAN
    # (tek kaynak object_types.push_ad_alani_hatasi). `all`'da biri RED ⇒ hiçbir adım koşmaz.
    # Başvurulan CDS (`--expose-root`) okumadır, denetlenmez; okuma adımları (discover · types ·
    # probe · verify) kapsam dışı. `e2e` OKUMA DEĞİLDİR: sabit Z varlık kümesine (`ZSD001_C_ORDER`)
    # OData POST deep-create yapar — ad bayrakla değişmez (SRVB yalnız servis yolunu seçer) ⇒ kapıya
    # girmez. `cdsactivate` dört SABİT Z adını aktive eder ⇒ aynı gerekçe.
    _yazilan = {
        "srvd": [(SRVD_NAME, "servicedefinition")], "bdef": [(BDEF_NAME, "behaviordefinition")],
        "bclass": [(BCLASS_NAME, "class")], "ccimp": [(BCLASS_NAME, "class")],
        # bactivate/pbactivate BDEF'i de aktive eder (aktivasyon da yazmadır; PR #466 kapısı F2)
        "pbactivate": [(BDEF_NAME, "behaviordefinition"),
                       (_projeksiyon_bdef_adi(BDEF_NAME), "behaviordefinition"), (BCLASS_NAME, "class")],
        "bactivate": [(BDEF_NAME, "behaviordefinition"), (BCLASS_NAME, "class")],
        "srvb": [(SRVB_NAME, "servicebinding")], "srvbactivate": [(SRVB_NAME, "servicebinding")],
        "publish": [(SRVB_NAME, "servicebinding")],
        "all": [(SRVD_NAME, "servicedefinition"), (BDEF_NAME, "behaviordefinition"),
                (BCLASS_NAME, "class"), (SRVB_NAME, "servicebinding")],
    }.get(a.step, [])
    if _yazilan:
        from object_types import parti_ad_kapisi
        from sap_adt_lib import get_explicit_working_dir as _b119_kok
        if not parti_ad_kapisi(_yazilan, root=_b119_kok()):
            return 2
    c = SAPADTClient()
    tok = csrf(c)
    ok = True
    if a.step == "discover":
        return 0 if step_discover(c) else 1
    if a.step == "types":
        return 0 if step_probe(c, "/sap/bc/adt/ddic/srvd/sourceTypes") else 1
    if a.step == "probe":
        return 0 if step_probe(c, a.url, a.accept or None) else 1
    if a.step == "cdsactivate":
        ok = step_cdsactivate(c, tok)
        if ok:
            ok = verify_active([("ZSD001_I_ORDERDEST", "ddls"), ("ZSD001_I_ORDER", "ddls"),
                                ("ZSD001_C_ORDERDEST", "ddls"), ("ZSD001_C_ORDER", "ddls")])
        return 0 if ok else 1
    if a.step == "ccimp":
        return 0 if step_ccimp(c, tok, a.transport, a.ccimp_source) else 1
    if a.step == "pbactivate":
        ok = step_pbactivate(c, tok)
        if ok:
            ok = verify_active([(BCLASS_NAME, "class")])
        return 0 if ok else 1
    if a.step == "e2e":
        return 0 if step_e2e(c) else 1
    if a.step in ("srvd", "all"):
        ok = step_srvd(c, tok, a.transport)
    if ok and a.step in ("bdef", "all"):
        ok = step_bdef(c, tok, a.transport, a.bdef_source, a.bdef_name)
    if ok and a.step in ("bclass", "all"):
        ok = step_bclass(c, tok, a.transport)
    if ok and a.step in ("bactivate", "all"):
        ok = step_bactivate(c, tok)
        if ok:
            ok = verify_active([(BCLASS_NAME, "class")])
    if ok and a.step in ("srvb", "all"):
        ok = step_srvb(c, tok, a.transport)
    if ok and a.step in ("srvbactivate", "all"):
        ok = step_srvbactivate(c, tok)
    if ok and a.step in ("publish", "all"):
        ok = step_publish(c, tok)
    if ok and a.step in ("verify", "all"):
        ok = step_verify(c)
    print(f"\n=== Sonuç: {'OK' if ok else 'FAIL/incomplete'} ===")
    return 0 if ok else 1


if __name__ == "__main__":
    # csrf() artık SystemExit yerine SAPADTError atıyor (MCP tool'ları onu import ediyor;
    # SystemExit `except Exception`'a takılmaz). CLI çıktısı/çıkış kodu DEĞİŞMEZ.
    try:
        _rc = main()
    except SAPADTError as _exc:
        print(f"[FAIL] {_exc}")
        _rc = 1
    raise SystemExit(_rc)
