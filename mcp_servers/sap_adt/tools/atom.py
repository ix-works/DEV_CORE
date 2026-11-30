"""Atom tools — single ADT REST operation each.

- adt_get          : Read object source/metadata
- adt_post_shell   : Create empty Z shell (no source)
- adt_push_source  : Push source body to existing object
- adt_activate     : Activate object

All tools:
- Return structured JSON: {ok: bool, ...}
- Capture SAPClient stdout chatter into 'client_log' field (does not pollute MCP stdio)
- Apply ADR 0005 guardrails before any SAP HTTP call
- Map SAPADTError subclasses to error codes (auth/not_found/locked/exists/...)
"""
from __future__ import annotations

import contextlib
import io
import re
import tempfile
import time
from pathlib import Path
from typing import Any, Optional

from mcp_servers.sap_adt._app import mcp, log, profil_tool
from mcp_servers.sap_adt._reviewer import (
    reject_payload,
    run_reviewer,
    task_for_push,
)
# Q293: post-check hükmü tek kaynakta (`_reviewer.py`); composite de aynısını kullanır.
from mcp_servers.sap_adt._reviewer import post_check_notice as _post_check_notice  # noqa: E402
from mcp_servers.sap_adt._reviewer import post_check_ozeti as _post_check_ozeti  # noqa: E402
from mcp_servers.sap_adt.guardrails import (
    GuardrailViolation,
    reject_standard_delete,
    require_customer_namespace,
    require_transport,
    require_writable_tier,
)
from mcp_servers.sap_adt.guardrails import adlandirma_uyarisi  # Q369⑤ yalnız uyarı
from mcp_servers.sap_adt._conn import get_active_tier

# Lazy import — SAPClient pulls auth + .conn_adt; defer until first call.
_client = None
_sap_client_sig0 = None        # yüklü sap_client modülünün (size, sha1) imzası — bayat-süreç backstop'u
_sap_client_mtime_seen = None  # son stat'lanan mtime; fast-path (mtime değişmedikçe hash atlanır)


# ADR 0016 REVİZE (2026-06-16): pre-push DRIFT GUARD (M1) + post-write REPO SYNC (M2)
# KALDIRILDI. Sebep: repo≠canlı symmetric kıyası KASITLI edit'leri de blokluyordu
# (working-tree ≠ live her edit'te doğal). Yeni model = PULL-BEFORE-EDIT: edit'ten ÖNCE
# güncel çekilir (PreToolUse Edit|Write hook, scripts/hooks/pull_before_edit.py + seans
# tazelik), böylece push'ta ayrıca kontrol gerekmez. Bkz. ADR 0016 + scripts/sap_sync_pull.py.

# ── READBACK-GATE (2026-06-21, onaylı) ──────────────────────────────────────
# Sorun (kanıt: ZSD001_I_SHIP_POOL `where` kaybı): yazım SAP'de TAM oturmayabilir
# (activate eksik/kısmi, ya da aktif sürüm push edilenden geride kalır) ama tool "ok"
# döner → sessizce drift. Çözüm: activate SONRASI aktif source'u çek + push edilenle
# normalize-compare; fark varsa BLOCKER (ok=False). Delete sonrası: obje hâlâ varsa BLOCKER.
# Maliyet ölçüldü ~50ms/obje (sıcak session). XML-DDIC source taşımaz → content-compare ATLA
# (composite create + _activate_and_verify alan-verify'i kapsar).
# NAME-COLLISION FIX (2026-06-21, gw-deliv kanıtı): ZSD001_I_SHIP_POOL hem DDLS (CDS) hem
# BDEF olabilir. Yalnız İSİMLE key'lersek BDEF push'u CDS kaydını EZER → BDEF aktive edilince
# readback CDS-source ile kıyaslayıp SAHTE-mismatch verir. Çözüm: (name.upper(), type_key) ile key.
#
# ⛔ Q271 (2026-09-09) — BAYAT BASELINE → **SAHTE `content_mismatch`** (sahte-negatif sınıfı).
# ÖLÇÜLEN KÖK: kayıt YALNIZ push TAM başarılıysa yazılıyordu (eski `:1074` → `if ok:`), oysa
# `push_object` başarısı `source_uploaded AND activated AND readback is not False`tir
# (`scripts/sap_client.py:1030`). AKTİF kaynağı belirleyen şey **UPLOAD**tur, aktivasyon değil:
# upload'ı geçip aktivasyonu patlayan bir push (T11 base↔consumption rename kilidi — canlı vaka
# `playbook/adt-cds.md:622` "T11-a content_mismatch false-alarm") kaydı GÜNCELLEMEZ. Sonraki
# `adt_activate` (ör. `also=` ile atomik co-activation) canlı YENİ kaynağı bir ÖNCEKİ push'un
# ESKİ kaynağıyla kıyaslar → "yazım oturmadı, re-push gerekli" diye SAHTE BLOCKER.
# Kaydın taşımadığı üç şey vardı: **kaynak** (hangi upload), **zaman** (ne kadar eski),
# **kapsam** (hangi SAP sistemi). Üçü de artık kayıtta ve kıyas anında değerlendirilir.
#   • baseline UPLOAD anında yazılır (aktivasyon başarısı ölçüt DEĞİL)
#   • push İSTİSNA ile biterse: yüklenen kaynak BİLİNMİYOR ⇒ kayıt "belirsiz" işaretlenir —
#     eşitlik hâlâ YEŞİL kanıttır, ama fark artık KIRMIZI İDDİA ETMEZ (⚠ bilinçli gevşetme)
#   • kayıt başka bir binding'e (host|client) aitse kıyas YAPILMAZ ("doğrulandı" da DEMEZ)
#   • `content_reason` artık künye (push sırası · yaş · aktive · sistem) + diff YÖNÜ taşır
_LAST_PUSHED: dict[tuple[str, str], dict] = {}
# kayıt şeması (değer): {"object_type", "source", "ts", "sira", "binding",
#                        "aktive": bool, "belirsiz": str|None, "dogrulandi_ts": float|None}
_PUSH_SIRA = 0   # süreç-içi monoton push sayacı (künye: "kaçıncı upload")
_TYPE_KEY_CANON = {
    "cds": "ddls", "cdsview": "ddls", "ddl": "ddls", "ddls": "ddls",
    "behaviordefinition": "bdef", "bdef": "bdef",
    "servicedefinition": "srvd", "srvd": "srvd",
    "clas": "class", "class": "class", "intf": "interface", "interface": "interface",
    "prog": "program", "program": "program",
    # Q383: fonksiyon grubu include'u (FUGR/I) eşanlamlıları tek anahtarda.
    "fugr_include": "fugr_include", "fugr-include": "fugr_include", "fugr/i": "fugr_include",
}


def _fugr_include_mi(t: str) -> bool:
    """Q383: tip fonksiyon grubu include'u (FUGR/I) mu? (tek kaynak: object_types)."""
    try:
        from object_types import is_fugr_include_type  # type: ignore
        return is_fugr_include_type(t)
    except Exception:  # noqa: BLE001
        return (t or "").lower().strip() in {"fugr_include", "fugr-include", "fugr/i"}


def _fugr_include_guardrail(name: str, object_type: str, group: str | None) -> None:
    """Q383: `group` yalnız FUGR/I'da anlamlıdır; FUGR/I'da ZORUNLUDUR.

    ADR 0005-A bu tipte GRUP üzerinden uygulanır (include adı `L` ile başlar, Z/Y değil):
    grup müşteri adı olmalı (Z/Y ya da projede bildirilmiş `/<NS>/` — `utils.ad_politikasi`) VE
    include adı grubun önekini taşımalı (`ad_politikasi.fugr_include_oneki`: `ZFG` → `LZFG…` ·
    `/NS/FG` → `/NS/LFG…`; SAP'nin grup-include adlandırması;
    grup adı include'dan TÜRETİLMEZ, yalnız verilen grupla TUTARLILIĞI ölçülür). Standart çıkış
    grubundaki müşteri include'u (CMOD `ZX...`) bu tipe girmez — o yol ölçülmedi.
    Eksik/yersiz grup → ValueError (çağıran `group_required`/`group_not_applicable` döner).
    """
    if not _fugr_include_mi(object_type):
        if (group or "").strip():
            raise ValueError("group parametresi yalnız object_type='fugr_include' ile kullanılır "
                             f"(verilen tip: {object_type}).")
        return
    g = (group or "").strip().upper()
    if not g:
        raise ValueError("object_type='fugr_include' için group (fonksiyon grubu) ZORUNLU — grup "
                         "include adından türetilmez.")
    require_customer_namespace(g, what="function group")
    # Önek kuralı TEK KAYNAK (Q393): `ZFG` → `LZFG` · namespace'li `/NS/FG` → `/NS/LFG`.
    from mcp_servers.sap_adt.guardrails import _ad
    onek = _ad.fugr_include_oneki(g)
    if not (name or "").strip().upper().startswith(onek):
        raise GuardrailViolation(
            "ADR_0005_A",
            f"FUGR include '{name}' verilen grubun include öneki '{onek}' ile başlamıyor — "
            f"grup/include eşleşmesi doğrulanamadı (yazma yapılmadı).",
            name=name,
        )


def _type_key(t: str) -> str:
    """Tip eşanlamlılarını kanonikleştir (cds/ddl→ddls, behaviordefinition→bdef, ...)."""
    t = (t or "").lower().strip()
    return _TYPE_KEY_CANON.get(t, t)


_SOURCE_BASED_TYPES = {
    "ddls", "cds", "cdsview", "ddl", "bdef", "behaviordefinition",
    "srvd", "servicedefinition", "class", "clas", "program", "prog",
    "interface", "intf", "dcl", "accesscontrol", "ddlx", "metadataextension",
}


def _binding_imzasi(client) -> str:
    """Client'in BAĞLI olduğu sistemin imzası: 'host|client-no'. Çözülemezse ''.

    Q271 KAPSAM boyutu: baseline hangi sisteme yazıldıysa kıyas ancak orada anlamlıdır
    (switch_tier + /mcp restart edilmemiş süreç → `_guard_binding_current` asıl katman;
    bu, kaydın KENDİ üzerinde taşıdığı ikinci kayıttır)."""
    try:
        from urllib.parse import urlparse
        adt = getattr(client, "adt_client", None) or client
        url = str(getattr(adt, "url", "") or "")
        host = (urlparse(url if "://" in url else "https://" + url).hostname or "").lower()
        return "%s|%s" % (host, getattr(adt, "client", "") or "")
    except Exception:  # noqa: BLE001 — künye üretimi ADT işlemini asla kırmaz
        return ""


def _baseline_yaz(client, name: str, object_type: str, source: str, *, aktive: bool,
                  grup: str | None = None) -> None:
    """Q271: readback baseline'ını YAZ — tetikleyici UPLOAD'dır, aktivasyon başarısı DEĞİL.

    Aktif sürümü belirleyen şey yüklenen kaynaktır; aktivasyon ayrı bir adımdır ve
    patlayabilir (T11 kilidi). Aktivasyon patladıysa kayıt yine yazılır ama `aktive=False`
    damgasıyla — böylece bir sonraki `adt_activate` GERÇEKTEN doğru baseline'la kıyaslar."""
    global _PUSH_SIRA
    _PUSH_SIRA += 1
    _LAST_PUSHED[(name.upper(), _type_key(object_type))] = {
        "object_type": object_type,
        "source": source,
        "ts": time.time(),
        "sira": _PUSH_SIRA,
        "binding": _binding_imzasi(client),
        "aktive": bool(aktive),
        "belirsiz": None,
        "dogrulandi_ts": None,
        # Q383: FUGR/I kaynak URL'i grubu içerir; readback grubu kayıttan da alabilsin.
        "grup": (grup or "").upper() or None,
    }


def _baseline_belirsiz(name: str, object_type: str, sebep: str) -> None:
    """Q271: push İSTİSNA ile bitti → SAP'ye ne yüklendiği BİLİNMİYOR.

    Kayıt SİLİNMEZ (eşitlik hâlâ olumlu kanıttır) ama KIRMIZI iddia hakkı düşer:
    belirsiz baseline'la 'yazım oturmadı' demek, doğru işi yanlış sanmaktır."""
    rec = _LAST_PUSHED.get((name.upper(), _type_key(object_type)))
    if isinstance(rec, dict):
        rec["belirsiz"] = sebep


def _baseline_kunye(rec: dict) -> dict:
    """Kaydın KAYNAK/ZAMAN/KAPSAM künyesi — her content_* yanıtında görünür."""
    ts = rec.get("ts") or 0.0
    import datetime as _dt
    return {
        "push_sira": rec.get("sira"),
        "push_zaman": _dt.datetime.fromtimestamp(ts).isoformat(timespec="seconds") if ts else None,
        "yas_sn": round(max(0.0, time.time() - ts), 1) if ts else None,
        "push_aktive_etti": rec.get("aktive"),
        "binding": rec.get("binding") or None,
        "belirsiz": rec.get("belirsiz"),
        "onceden_dogrulandi": bool(rec.get("dogrulandi_ts")),
    }


def _kunye_metni(k: dict) -> str:
    return ("BASELINE: push#%s · %s (%s sn önce) · o push aktive etti mi=%s · sistem=%s%s"
            % (k.get("push_sira"), k.get("push_zaman"), k.get("yas_sn"),
               k.get("push_aktive_etti"), k.get("binding"),
               (" · BELİRSİZ=%s" % k["belirsiz"]) if k.get("belirsiz") else ""))


def _content_readback(client, name: str, object_type: str, group: str | None = None) -> dict:
    """Activate sonrası: AKTİF source'u çek + bu seansta YÜKLENEN kaynakla normalize-compare.

    Yalnız source-based tip + bu süreçte upload kaydı varsa çalışır (salt re-activate'te
    kayıt yok → atla). Fark = yazım tam oturmadı → blocker sinyali.

    ⛔ Q271: KIRMIZI iddia (content_mismatch) yalnız baseline'ın KAYNAĞI, ZAMANI ve KAPSAMI
    kıyasa uygunsa kurulur. Uygun değilse üçüncü değer (`content_verified: None`) döner —
    bu 'doğrulandı' DEĞİLDİR, 'ölçemedim'dir; ama sahte blocker da üretmez.

    ⭐ `content_probe` = MAKINE-OKUNUR ayirt edici. Uc `None` yolu ("olcemedim") aksi halde
    TEK bir degere coker ve kazanilan ayrim kaybolur (lider notu, 2026-09-09):
      esitlik · fark · baseline_belirsiz · baseline_baska_binding · url_cozulemedi ·
      okuma_hatasi   (sozlesme: `content_verified` NE ise `content_probe` NEDEN'i verir)

    Returns: {} (uygulanmaz) | {content_verified: True, content_probe: 'esitlik', content_baseline}
           | {content_verified: False, content_mismatch: True, content_probe: 'fark',
              content_reason, content_diff, content_baseline}
           | {content_verified: None, content_probe: <sebep-kodu>, content_reason,
              content_baseline[, content_diff, content_stale_baseline: True]}
    """
    t = (object_type or "").lower().strip()
    fugr_inc = _fugr_include_mi(t)   # Q383: FUGR/I de source-based'dir (URL grubu içerir)
    if t not in _SOURCE_BASED_TYPES and not fugr_inc:
        return {}
    rec = _LAST_PUSHED.get((name.upper(), _type_key(object_type)))
    if not rec:
        return {}
    pushed = rec.get("source") or ""
    kunye = _baseline_kunye(rec)

    # KAPSAM: kayıt başka bir sisteme yazıldıysa kıyas ANLAMSIZ (tier ayrışması).
    simdiki = _binding_imzasi(client)
    if rec.get("binding") and simdiki and rec["binding"] != simdiki:
        return {
            "content_verified": None,
            "content_probe": "baseline_baska_binding",
            "content_baseline": kunye,
            "content_reason": (
                "BASELINE BAŞKA SİSTEME AİT (%s ≠ %s) — içerik kıyası YAPILMADI. "
                "Bu 'doğrulandı' DEĞİLDİR; aynı sisteme push edip yeniden aktive et ya da "
                "`adt_get(version=active)` ile elle teyit et. %s"
                % (rec["binding"], simdiki, _kunye_metni(kunye))),
        }
    try:
        import sap_adt_lib as L  # type: ignore
        from source_drift import normalize_source  # type: ignore
        adt = getattr(client, "adt_client", None) or client
        if fugr_inc:
            from object_types import get_fugr_include_url  # type: ignore
            try:
                url = get_fugr_include_url(group or rec.get("grup"), name) + "/source/main"
            except ValueError:
                url = None
        else:
            url = L._resolve_source_url(name, t)
        if not url:
            return {"content_verified": None, "content_probe": "url_cozulemedi",
                    "content_baseline": kunye,
                    "content_reason": f"source URL çözülemedi (type={t}) — content readback atlandı"}
        with _capture_stdout():   # SAPClient stdout chatter MCP stdio'yu kirletmesin
            live = adt.get_object_source(url, version="active")
    except Exception as exc:  # noqa: BLE001
        return {"content_verified": None, "content_probe": "okuma_hatasi",
                "content_baseline": kunye,
                "content_reason": f"content readback exception: {exc}"}

    n_pushed, n_live = normalize_source(pushed), normalize_source(live)
    if n_pushed == n_live:
        rec["dogrulandi_ts"] = time.time()
        return {"content_verified": True, "content_probe": "esitlik",
                "content_baseline": kunye}

    import difflib
    p_satir, l_satir = n_pushed.splitlines(), n_live.splitlines()
    diff = "\n".join(difflib.unified_diff(
        p_satir, l_satir, fromfile="pushed", tofile="active", lineterm="", n=1))[:1500]
    # YÖN (Q271): hangi tarafta fazlalık var? Yalnız-aktifte satır varsa aktif sürüm
    # baseline'ın BİLMEDİĞİ içerik taşıyor ⇒ ilk hipotez "push oturmadı" DEĞİL,
    # "baseline bayat" olmalıdır. Sayı vermeden "uyuşmuyor" demek teşhisi geciktirir.
    yalniz_push = len([s for s in p_satir if s not in set(l_satir)])
    yalniz_aktif = len([s for s in l_satir if s not in set(p_satir)])
    yon = ("YÖN: yalnız-push'ta %d satır · yalnız-aktifte %d satır (aktifte fazlalık varsa "
           "baseline bayat olabilir — aktif sürüm başka bir yazımdan gelmiş)"
           % (yalniz_push, yalniz_aktif))

    if rec.get("belirsiz"):
        # ⚠ GEVŞETME (bilinçli, Q271): baseline'ın KAYNAĞI belirsizken (push istisna ile
        # bitti → SAP'ye ne yüklendiği bilinmiyor) FARK bir blocker'a çevrilmez. Sebep:
        # bu durumda "re-push gerekli" iddiası DOĞRU İŞİ yanlış gösterebilir. Bilgi
        # kaybolmaz: diff + künye + uyarı yanıtta durur, yalnız `ok` düşmez.
        return {
            "content_verified": None,
            "content_probe": "baseline_belirsiz",
            "content_stale_baseline": True,
            "content_baseline": kunye,
            "content_diff": diff,
            "content_reason": (
                "AKTİF source baseline'la aynı DEĞİL — ama baseline GÜVENİLMEZ (%s) ⇒ "
                "'yazım oturmadı' İDDİA EDİLMEDİ (sahte blocker riski). Bu 'doğrulandı' da "
                "DEĞİLDİR: `adt_get(version=active)` ile kaynağı gözle teyit et. %s · %s"
                % (rec["belirsiz"], yon, _kunye_metni(kunye))),
        }

    return {
        "content_verified": False,
        "content_mismatch": True,
        "content_probe": "fark",
        "content_baseline": kunye,
        "content_reason": ("AKTİF source YÜKLENEN kaynakla EŞLEŞMİYOR — yazım SAP'de tam oturmadı "
                           "(activate eksik/kısmi ya da aktif sürüm geride; 'where'-kaybı sınıfı). "
                           "Re-push + re-activate gerekli; pull etmeden ÖNCE düzelt. %s · %s"
                           % (yon, _kunye_metni(kunye))),
        "content_diff": diff,
    }


def _exists_after_delete(client, name: str, object_type: str):
    """Delete sonrası varlık readback → (durum, sebep).

    durum: True = hâlâ var (silme oturmadı) · False = YOKLUĞU KANITLI (silme oturdu)
           · None = doğrulama KOŞAMADI (iddia yok).

    ⛔ 2026-08-01 bug-avı, "doğrulama koşamadı = doğrulandı" sınıfı: burada eskiden
    `return md is not None` yazıyordu. `get_object_metadata` HER istisnayı yutup `None`
    döndürdüğü için (sap_client.py: `except Exception: print("[ERROR]..."); return None`)
    aşağıdaki `except` dalı bu yolda HİÇ ateşlenmiyordu → HTTP 500 / 403-logon / timeout /
    bağlantı kopması hepsi `md=None` → `False` → **`delete_verified: True`**. Yani silmenin
    OTURDUĞUNA dair kanıt üretilemediği durum, "oturdu" diye raporlanıyordu (silme geri
    alınamaz ve bir sonraki adım bu iddiaya dayanır: yeniden yaratma / TR kapatma).
    Artık yokluk yalnız KANITLI ise (404 imzası ya da temiz-boş yanıt) beyan edilir.
    """
    log_buf = io.StringIO()
    try:
        with _capture_stdout() as out:   # SAPClient stdout chatter MCP stdio'yu kirletmesin
            md = client.get_object_metadata(name, object_type=object_type)
        log_buf.write(out.getvalue())
        if md is not None:
            return True, ""
        sinif = _bos_sonuc_sinifi(log_buf.getvalue())
        if sinif == "yok":
            return False, ""
        return None, (
            f"Silme sonrası varlık readback KOŞAMADI ({sinif}) — obje okunamadı ve sebep "
            f"BULUNAMADI-DEĞİL bir hata. Bu 'silindi' KANITI DEĞİLDİR; SE80/adt_get ile "
            f"elle teyit et. Log: {log_buf.getvalue().strip()[:200]}"
        )
    except Exception as exc:  # noqa: BLE001
        # NotFound/erişilemez → 'yok' iddiası etme; soft
        return None, f"Silme sonrası varlık readback yapılamadı ({type(exc).__name__}: {exc})."


# ── Q273 (2026-09-13) — POST-CHECK `ok` ETKİSİ: yalnız BLOCKER düşürür ─────────────────
# Q293 (2026-09-13): `_post_check_ozeti` / `_post_check_notice` TEK KAYNAĞA taşındı →
# `mcp_servers/sap_adt/_reviewer.py::post_check_ozeti|post_check_notice` (gerekçe + karar
# orada). Bu modüldeki adlar üstteki import takma adlarıdır (fixture mutasyonu atom
# ad alanından enjekte eder).


def _get_client():
    global _client, _sap_client_sig0, _sap_client_mtime_seen
    if _client is None:
        from sap_client import SAPClient  # type: ignore
        _client = SAPClient()
        _sap_client_sig0 = _module_file_sig("sap_client")     # yüklü sürümün imzası (bayat-süreç baz)
        _sap_client_mtime_seen = _module_file_mtime("sap_client")  # fast-path başlangıç mtime'ı
        _record_active_binding(_client)
        log.info("SAPClient initialised")
    else:
        _guard_binding_current(_client)  # cache'li client bağlantı-stale ise REDDET (backstop)
        _guard_module_current()          # sap_client.py disk'te değişti ise (bayat-süreç) REDDET
    return _client


def _module_file_mtime(modname: str):
    """Yüklü modülün disk dosyasının mtime'ı; bilinemezse None. (fast-path stat'ı.)"""
    try:
        import sys, os
        f = getattr(sys.modules.get(modname), "__file__", None)
        return os.path.getmtime(f) if f and os.path.isfile(f) else None
    except Exception:  # noqa: BLE001
        return None


def _module_file_sig(modname: str):
    """Yüklü modülün disk dosyasının (size, sha1) imzası; bilinemezse None.

    Yükleme anında çağrılır → o anki disk içeriği = belleğe yüklenen kod. Sonradan
    dosya değişirse imza ayrışır. (mtime DEĞİL hash: git checkout/CRLF mtime'ı değiştirip
    yanlış-pozitif yapabilir; içerik-hash yalnız gerçek kod değişiminde tetikler.)"""
    try:
        import sys, os, hashlib
        m = sys.modules.get(modname)
        f = getattr(m, "__file__", None)
        if not f or not os.path.isfile(f):
            return None
        data = open(f, "rb").read()
        return (len(data), hashlib.sha1(data).hexdigest())
    except Exception:  # noqa: BLE001
        return None


def _guard_module_current() -> None:
    """Backstop: MCP server uzun-ömürlü süreç → `sap_client.py` fix'ten ÖNCE yüklendiyse
    bellekte BAYAT kod çalıştırır (örn. classrun sahte 'does not implement if_oo_adt_classrun~main').

    On-disk `sap_client.py` yüklü sürümden FARKLI ise süreç bayat → ADT işlemini RED + actionable
    mesaj. `_guard_binding_current` (bağlantı-bayatlığı) ile paralel ikinci katman.

    PERF: normalde yalnız bir `stat()` (mtime). mtime değişmedikçe içerik HASH'lenmez (fast-path)
    → ADT çağrısı başına ek maliyet ≈ birkaç µs. Hash yalnız dosya gerçekten değişince (nadir) koşar.
    Check kendisi kırılırsa fail-open (yanlış-pozitif ADT'yi brick etmesin)."""
    global _sap_client_mtime_seen
    try:
        if _sap_client_sig0 is None:
            return
        mt = _module_file_mtime("sap_client")
        if mt is not None and mt == _sap_client_mtime_seen:
            return  # fast-path: dosya mtime'ı değişmemiş → hash gereksiz
        cur = _module_file_sig("sap_client")  # mtime değişti → içeriği hash'le (git-checkout no-op olabilir)
        _sap_client_mtime_seen = mt
        if cur is None:
            return
        stale = cur != _sap_client_sig0
    except Exception:  # noqa: BLE001
        return
    if stale:
        raise RuntimeError(
            "MCP SERVER BAYAT KOD: 'sap_client.py' disk'te güncellendi ama bu süreç eski sürümü "
            "bellekte çalıştırıyor (örn. adt_classrun sahte 'does not implement' hatası verebilir). "
            "ADT işlemi REDDEDİLDİ — '/mcp' ile yeniden bağlan ya da MCP server'ı restart et."
        )


def _guard_binding_current(client) -> None:
    """Backstop (ADR 0010): cache'li client'in BAGLI oldugu sistem .conn_adt ile ayni mi?

    switch_tier .conn_adt'yi degistirir ama bu surecin client'i eski sisteme bagli kalir
    (/mcp restart edilene dek). Ayrisirsa ADT islemini RED — yoksa istek eski sisteme
    gider ama tier guard yeni sistemi okur (write DEV der, ECC QA'ya gider → felaket).
    Hook (pre_tool_guard) asil katman; bu ikinci katman (bypass yok). Check kendisi
    kirilirsa fail-open (hook yakalar)."""
    try:
        from urllib.parse import urlparse
        from mcp_servers.sap_adt._conn import _conn_value
        adt = getattr(client, "adt_client", None)
        bound_url = getattr(adt, "url", "") or ""
        bound_cl = str(getattr(adt, "client", "") or "")
        cur_url = _conn_value("ADT_SAP_URL", "") or ""
        cur_cl = str(_conn_value("ADT_SAP_CLIENT", "") or "")
        bh = (urlparse(bound_url if "://" in bound_url else "https://" + bound_url).hostname or "").lower()
        ch = (urlparse(cur_url if "://" in cur_url else "https://" + cur_url).hostname or "").lower()
        differ = (bh and ch and bh != ch) or (bound_cl and cur_cl and bound_cl != cur_cl)
    except Exception:
        return  # guard'in kendi hatasi ADT'yi tamamen bricklemesin (hook authoritative)
    if differ:
        raise RuntimeError(
            f"BAĞLANTI TUTARSIZLIĞI (ADR 0010): MCP '{bh}' (client {bound_cl}) sistemine bağlı "
            f"ama .conn_adt artık '{ch}' (client {cur_cl}). switch_tier yapıldı, /mcp restart "
            f"EDİLMEDİ. ADT işlemi REDDEDİLDİ — önce '/mcp' ile yeniden bağlan."
        )


def _record_active_binding(client) -> None:
    """MCP'nin CANLI bagli oldugu sistemi .claude/.mcp_active_system'e yaz (fiili url/client ile).

    Asil yazici _conn.write_mcp_binding_state (acilista da kullanilir). Burada gercek
    bagli host/client gecilir → fiili hedef dogrulanir. Asla client yaratimini kirmaz."""
    try:
        from mcp_servers.sap_adt._conn import write_mcp_binding_state
        adt = getattr(client, "adt_client", None)
        write_mcp_binding_state(
            url=getattr(adt, "url", None),
            client=getattr(adt, "client", None),
        )
    except Exception:  # pragma: no cover - state yazimi asla baglanmayi kirmaz
        pass


def _kimlik_degerleri():
    """Maskelenecek (parola, kullanıcı): önbellekteki istemciden, yoksa ortamdan. İstisna atmaz.

    Yeni bağlantı KURMAZ (hata yolunda SAP'ye gidilmez)."""
    try:
        adt = getattr(_client, "adt_client", None) if _client is not None else None
        if adt is not None:
            return getattr(adt, "password", None), getattr(adt, "user", None)
        import os
        return os.environ.get("ADT_SAP_PASSWORD"), os.environ.get("ADT_SAP_USER")
    except Exception:  # noqa: BLE001
        return None, None


def _kimlik_maskele_guvenli(metin, parola):
    try:
        from sap_adt_lib import kimlik_maskele  # type: ignore
        return kimlik_maskele(metin, parola=parola)
    except Exception:  # noqa: BLE001 — yardımcı yoksa metin AYNEN (eski davranış)
        return metin


def _sap_sebebi_guvenli(govde, parola, kullanici):
    """Gövdeden kısa SAP sebebi (kimlik maskeli) ya da None. İstisna atmaz."""
    if not govde:
        return None
    try:
        from sap_adt_lib import kimlik_maskele, sap_hata_sebebi  # type: ignore
        s = sap_hata_sebebi(govde)
        if not s:
            return None
        s = dict(s)
        s["metin"] = kimlik_maskele(s["metin"], parola=parola, kullanici=kullanici)
        return s
    except Exception:  # noqa: BLE001
        return None


def _err_from_exc(exc: Exception) -> dict:
    """Map SAPADTError subclasses (and generic Exception) to structured response."""
    from sap_adt_lib import (  # type: ignore
        SAPAuthenticationError,
        SAPConnectionError,
        SAPObjectNotFoundError,
        SAPObjectExistsError,
        SAPLockError,
        SAPActivationError,
        SAPValidationError,
        SAPADTError,
    )
    if isinstance(exc, SAPAuthenticationError):
        code = "auth_failed"
    elif isinstance(exc, SAPConnectionError):
        code = "connection_failed"
    elif isinstance(exc, SAPObjectNotFoundError):
        code = "not_found"
    elif isinstance(exc, SAPObjectExistsError):
        code = "already_exists"
    elif isinstance(exc, SAPLockError):
        code = "locked"
    elif isinstance(exc, SAPActivationError):
        code = "activation_failed"
    elif isinstance(exc, SAPValidationError):
        code = "validation_error"
    elif isinstance(exc, SAPADTError):
        code = "sap_error"
    else:
        code = "unexpected"
    parola, kullanici = _kimlik_degerleri()
    out = {
        "ok": False,
        "error": code,
        # Q363③: yalnız PAROLA/kimlik başlığı gizlenir; metinde yoksa mesaj BAYT BAYT aynı.
        "message": _kimlik_maskele_guvenli(str(exc), parola),
    }
    # SAP'nin KENDİ sebebi (2026-10-12): `__str__` yalnız "[kod] mesaj" basar, gövdedeki
    # T100/localizedMessage kayboluyordu. Gövde yok/bozuksa alan HİÇ eklenmez (eski çıktı aynen).
    sebep = _sap_sebebi_guvenli(getattr(exc, "response_text", None), parola, kullanici)
    if sebep:
        out["sap_reason"] = sebep
    if isinstance(exc, SAPLockError) and getattr(exc, "lock_owner", None):
        out["lock_owner"] = exc.lock_owner
    if isinstance(exc, SAPActivationError) and getattr(exc, "errors", None):
        out["errors"] = exc.errors
    return out


@contextlib.contextmanager
def _capture_stdout():
    """SAPClient methods print to stdout. In MCP stdio mode stdout is the protocol channel.
    Capture it so client chatter does not break JSON-RPC framing."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        yield buf


# DDIC okuma-yolu TEK KAYNAKTAN gelir: `scripts/object_types.py` ->
# `DDIC_XML_ONLY_TYPES` / `DDIC_DDL_SOURCE_TYPES` / `ddic_read_mode()`.
# ⚠ Burada YEREL BIR KOPYA TUTMA. 2026-06-16'da bes DDIC tipi tek kume halinde
# XML-okuyucuya yonlendirilmisti; dogrusu ikiye ayriliyor:
#   * dataelement/domain/tabletype -> `/source/main` YOK (404) -> obje XML'i okunur.
#   * table/structure              -> GERCEK `/source/main` DDL ucu VAR (canli olculdu
#     2026-08-09; Z ve STANDART objelerde 200) -> duz DDL okunur.
# Ayni kural `scripts/sap_sync_pull.py`'de de gecerlidir; iki tuketici de ayni
# fonksiyonu cagirir (eskiden iki bagimsiz literal vardi ve ayrisiyordu).


def _ddic_read_mode(object_type: str) -> tuple[Optional[str], Optional[str]]:
    """`(mode, canonical)` — mode: 'ddl' | 'xml' | None. Tek kaynak: object_types.

    `(None, None)` DDIC-DEGIL demektir ve cagiran genel yola duser. Bu dal SESSIZ
    bir yanlis-cevap uretmez: genel yol `client.download_object` -> `get_source_url`
    zincirinden gecer, o da AYNI `object_types` modulunu kullanir. Yani modul
    gercekten yuklenemiyorsa `sap_client` import'u da coker ve `_get_client()`
    `ok:false` ile patlar; bilinmeyen tipte ise `get_source_url` ValueError atar ->
    `_err_from_exc` -> `ok:false`. Iki halde de sessiz `exists:false` YOKTUR.
    """
    try:
        from object_types import ddic_read_mode  # type: ignore
        mode, canonical = ddic_read_mode(object_type)
        return (mode, canonical)
    except Exception as exc:  # noqa: BLE001
        log.warning("object_types.ddic_read_mode yuklenemedi (%s) — DDIC ozel yolu atlandi", exc)
        return (None, None)


def _ddic_uri_seg(canonical_type: Optional[str]) -> Optional[str]:
    """Kanonik DDIC tipi -> ADT uc segmenti (ör. 'ddic/tables'); cozulemezse None.

    Yol tablosu object_types.OBJECT_TYPES'tadir — burada IKINCI bir kopya TUTULMAZ.
    """
    if not canonical_type:
        return None
    try:
        from object_types import OBJECT_TYPES  # type: ignore
        seg = OBJECT_TYPES[canonical_type]["url_path"]
    except Exception:
        return None
    return seg if isinstance(seg, str) and seg else None


# ⭐ TABLO <-> YAPI KARDES-UC ESLEMESI (2026-08-18 vakasi, kayit #8).
# Olculdu: `ZSD000_S_SCREEN_FIELD` / `ZSD000_S_SCREEN_BUTTON` (DDIC YAPI) CANLIDA VARDI,
# ama `adt_get(object_type="tabl")` `exists:false` dedi (`adt_search_objects` ikisini de
# buldu). Sebep: `tabl` `/ddic/tables/` ucuna gider, YAPILAR `/ddic/structures/` altinda
# yasar -> arac "YANLIS UCA SORDUM"u "OBJE YOK" diye raporluyordu.
# ⛔ NEDEN TEHLIKELI: "on kosul DDIC objesi yok" sonucu ya build'i durdurur ya da MUKERRER
# obje yaratma karari uretir (ADR 0005-D'ye kadar giden zincir).
# SINIF: `check_abaplint` SKIP=exit 0 ile AYNI aile -- "yok" ile "bakamadim" ayni cevaba
# dusuyor. Politika (bu evin kurali): YOKLUK IDDIASI KANIT ISTER.
# ⇒ Ilk uc 404 verirse KARDES uc de denenir; ikisi de 404 ise yokluk iddiasi GUCLENIR
# (`probed_endpoints` delili), kardes uc olculemezse yokluk BEYANI DARALTILIR
# (`sibling_probe: unavailable:...` + warning). Iki yon de kapsanir: bir GELISTIRICI
# `structure` tipiyle bir TABLOyu da sorabilir -- ayni kusur sinifinin diger yuzu.
_DDL_KARDES_SEG = {
    "ddic/tables": ("ddic/structures", "structure"),
    "ddic/structures": ("ddic/tables", "table"),
}


# "BULUNAMADI != YOK" (ölçüldü 2026-07-31, dört ayrı vaka aynı gün).
# adt_get, ulaşılamayan SAP'te de `ok:true, exists:false` döndürüyordu; obje CANLIDA
# VARDI ve client_log'da NameResolutionError yazıyordu. Bir ajan buna dayanıp
# "obje yok, yaratayım" derse ADR 0005-A sınırına dayanır. Bu yüzden ağ/erişim
# kaynaklı boş sonuç artık `exists:false` DEĞİL, açık HATA döner.
# _UNREACHABLE_MARKERS + _bos_sonuc_sinifi 2026-09-03'te BAĞIMLILIKSIZ modüle
# TAŞINDI (SDK'sız CLI araçları da kullanabilsin). Buradan re-export edilir:
# mevcut `from ...tools.atom import _bos_sonuc_sinifi` çağrıları AYNEN çalışır.
from mcp_servers.sap_adt._bos_sonuc import (  # noqa: E402
    _UNREACHABLE_MARKERS,
    _bos_sonuc_sinifi,
)

# FM (`func`/`function`) OKUMA KANALI — Q261 (2026-09-13).
# Eskiden burada FM için bir "exists:false burada 'yok' demek olmayabilir" ipucu
# sözlüğü vardı. Q221'den (2026-09-04) beri `func` akışı generic URL kapısında
# ValueError ile `_err_from_exc`'e gidiyordu, bu fonksiyona HİÇ düşmüyordu ⇒ ipucu
# ERİŞİLEMEZDİ (canlı ölçüldü: adt_get(func) → error:"unexpected", warning YOK).
# Artık `adt_get` FM'i `_read_function_module` ile grubu çözerek okur; `exists:false`
# yalnız başarılı bir aramanın KANITIYLA (`probe`) döner. İpucu kalsaydı kanıtlı bir
# yokluğa "bu uçtan okunamaz" diye YANLIŞ uyarı basacaktı — bu yüzden kaldırıldı.


def _miss_or_unreachable(name: str, object_type: str, log_text: str) -> dict:
    """Boş sonucu SINIFLANDIR: gerçekten 'obje yok' mu, yoksa 'ulaşamadım' mı?

    exists:false yalnızca SAP'ye ULAŞILDIĞI ve objenin gerçekten bulunmadığı
    durumda döner. Ağ/erişim izi varsa ok:false + unreachable döner -- çağıran
    bunu "yok" diye okuyamasın. (Sınıflandırma: `_bos_sonuc_sinifi`.)
    """
    _sinif = _bos_sonuc_sinifi(log_text)
    if _sinif == "ulasilamadi":
        return {
            "ok": False,
            "error": "unreachable",
            "name": name.upper(),
            "type": object_type,
            "message": (
                "SAP'ye ULAŞILAMADI — bu sonuç 'obje yok' DEĞİLDİR. Bağlantı/DNS/VPN "
                "kontrol et ve tekrar ölç. ⛔ Bu cevaba dayanıp obje YARATMA (ADR 0005-A)."
            ),
            "client_log": log_text,
        }
    # ⚠ YOKLUK İDDİASI KANIT İSTER (2026-08-01 bug-avı, W2-MCPT-01).
    # `_UNREACHABLE_MARKERS` yalnız AĞ katmanını tanır. Sunucu/yetki hataları (HTTP 500,
    # 502, 403 logon) o listeye girmez ve eskiden sessizce `exists:false`e düşerdi —
    # yani "sunucu patladı" ile "obje yok" AYNI cevabı veriyordu. Ölçüldü: 500/403/
    # timeout/bağlantı-kopması dördü de `ok:true, exists:false`.
    # Politika: log'da bir HATA izi varsa ve o iz KESİN bir bulunamadı imzası DEĞİLSE,
    # yokluk BEYAN EDİLMEZ → `ok:false` + belirsiz. Temiz-boş yanıt (hata izi yok) eskisi
    # gibi `exists:false` kalır; 404 imzası da öyle (kontrol grubu bunu doğrular).
    if _sinif == "belirsiz":
        return {
            "ok": False,
            "error": "belirsiz",
            "name": name.upper(),
            "type": object_type,
            "message": (
                "Obje okunamadı ve sebep BULUNAMADI-DEĞİL bir hata (ör. HTTP 500/403). "
                "Bu sonuç 'obje yok' DEĞİLDİR — sunucu/yetki hatası da olabilir. "
                "⛔ Bu cevaba dayanıp obje YARATMA ya da SİLME (ADR 0005-A). "
                "Hatayı gider, tekrar ölç."
            ),
            "client_log": log_text,
        }
    return {"ok": True, "name": name.upper(), "type": object_type, "exists": False,
            "client_log": log_text}


# =============================================================================
# adt_get
# =============================================================================

def _read_source_object(name: str, uri_seg: str, type_label: str) -> dict:
    """Kaynak-endpoint'li obje oku (`.../source/main`) — `download_object`'in desteklemediği
    tipler için (ör. BDEF). Raw GET (Accept text/plain), READ-ONLY. (private helper — tool DEĞİL)
    """
    client = _get_client()
    log_buf = io.StringIO()
    try:
        adt = getattr(client, "adt_client", None) or client
        from urllib.parse import quote
        url = (adt.url + "/sap/bc/adt/" + uri_seg + "/"
               + quote(name.lower(), safe="") + "/source/main")
        with _capture_stdout() as out:
            r = adt.session.get(url, headers={"Accept": "text/plain"}, verify=False, timeout=60)
        log_buf.write(out.getvalue())
        if r.status_code == 404:
            # ⚠ YOKLUK KANITI ACIK YAZILIR. Ham `requests` GET'i stdout'a hicbir sey
            # basmaz -> log BOS kalir -> `_bos_sonuc_sinifi("")` "temiz-bos yanit"
            # dalindan "yok" dondururdu; yani dogru sonuc KAZAYLA cikardi. Durum kodunu
            # log'a yazinca siniflandirma 404 KANITINA dayanir (kanit-zinciri gorunur).
            log_buf.write("[404] GET %s\n" % url)
            return _miss_or_unreachable(name, type_label, log_buf.getvalue().strip())
        if r.status_code != 200:
            return {"ok": False, "name": name.upper(), "type": type_label,
                    "error": "http_%d" % r.status_code, "message": (r.text or "")[:500],
                    "client_log": log_buf.getvalue().strip()}
        out_ok = {"ok": True, "name": name.upper(), "type": type_label, "exists": True,
                  "source": r.text, "client_log": log_buf.getvalue().strip()}
        if not (r.text or "").strip():
            # 200 ama GOVDE BOS: obje VAR fakat kaynagi yok (create-POST'un biraktigi
            # shell/placeholder — playbook adt-tables-structures §28.1). Sessizce bos
            # source dondurmek "obje bos" yanilgisi uretir ve pull yolunda repo dosyasini
            # bosaltmaya calisir (write_repo_from_live FIX-C shrink korumasi yakalar).
            out_ok["source_empty"] = True
            out_ok["warning"] = (
                "Uc 200 dondu ama SOURCE BOS. Obje VAR; kaynagi bos (shell/placeholder "
                "olabilir — create yapildi ama DDL PUT edilmedi ya da aktive edilmedi). "
                "Bu sonucu 'obje bos/silinebilir' diye OKUMA; once SE11/adt ile teyit et."
            )
        return out_ok
    except Exception as exc:
        return _err_from_exc(exc)


def _read_function_module(name: str, object_type: str, include_source: bool) -> dict:
    """FM oku (Q261) — grubu `SAPClient.read_function_module` çözer. READ-ONLY. (tool DEĞİL)

    Üç ayrık sonuç (hiçbiri diğerine düşmez):
      · bulundu      → `exists:true` + `resolved_uri` + `function_group` (+ source/metadata)
      · kanıtlı yok  → `exists:false` + `probe` (hangi arama koşuldu)
      · bakamadım    → `ok:false` (arama/okuma istisnası) — 'yok' DEĞİLDİR
    """
    client = _get_client()
    log_buf = io.StringIO()
    try:
        with _capture_stdout() as out:
            try:
                r = client.read_function_module(name, include_source=include_source)
            finally:
                log_buf.write(out.getvalue())
    except Exception as exc:
        hata = _err_from_exc(exc)
        hata.setdefault("client_log", log_buf.getvalue().strip())
        return hata
    ortak = {"ok": True, "name": name.upper(), "type": object_type,
             "probe": r.get("probe"), "client_log": log_buf.getvalue().strip()}
    if r.get("status") != "found":
        return {**ortak, "exists": False}
    return {**ortak, "exists": True, "resolved_uri": r.get("uri"),
            "function_group": r.get("function_group"),
            "source": r.get("source"), "metadata": r.get("metadata")}


@profil_tool()
def adt_get(name: str, object_type: str = "class", include_source: bool = True) -> dict:
    """Get an SAP ADT object: existence, metadata, and (optionally) source.

    Args:
        name: Object name (case-insensitive, normalised to upper on SAP side).
        object_type: ADT object type. Common: 'class', 'doma', 'dtel', 'tabl', 'view',
                     'ddls' (CDS), 'fugr', 'func', 'enqu', 'msag', 'prog'.
        include_source: If True, also fetches source text. Set False for fast metadata-only.

    Returns:
        {ok, name, type, exists, source?, metadata?, client_log}
        On miss:  {ok: true, exists: false, name, type}
        On error: {ok: false, error, message}

    ⭐ TABLO/YAPI KARDES-UC (2026-08-18 vakasi): `tabl` `/ddic/tables/`e, `structure`
    `/ddic/structures/`e sorar. Istenen uc 404 verirse KARDES uc de denenir:
      • kardeste BULUNURSA → `exists: true` + `resolved_type` / `resolved_endpoint` +
        `sibling_probe: "checked_found"` + tip duzeltmesi `warning`'i,
      • ikisi de 404 → `sibling_probe: "checked_absent"` + `probed_endpoints` (yokluk delili),
      • kardes uc OLCULEMEZSE → `sibling_probe: "unavailable:<sebep>"` + warning
        (yokluk beyani o uc ile SINIRLIDIR; "bakamadim" != "yok").
    ⛔ Bu fallback DDIC yapisi/tablosu icindir. DDIC objesinin varligini kritik bir kararda
    (obje YARATMA/SILME) `adt_get` ile TEK BASINA olcme — `adt_search_objects` ile capraz
    kontrol et (ADR 0005-A).
    """
    # MSAG (mesaj sınıfı): adt_get msag tipini DESTEKLEMEZ → özel messageclass endpoint'i.
    if (object_type or "").lower().strip() in ("msag", "messageclass"):
        return adt_msgclass_read(name)
    # BDEF (behavior definition): download_object DESTEKLEMEZ → source/main endpoint'i (raw GET).
    if (object_type or "").lower().strip() in ("bdef", "behaviordefinition"):
        return _read_source_object(name, "bo/behaviordefinitions", "bdef")
    # FM (func/function): generic URL YOK (grup adı FM adından türetilemez, Q221) →
    # grubu arama indeksinden çözen kanal (Q261). Generic kapı yerinde KALIR.
    from object_types import is_function_module_type  # type: ignore
    if is_function_module_type(object_type):
        return _read_function_module(name, object_type, include_source)

    client = _get_client()
    log_buf = io.StringIO()

    # DDIC tipleri IKI YOLA ayrilir (bkz. `_ddic_read_mode` notu):
    #   'ddl' (table/structure) -> GERCEK `/source/main` ucu var -> DUZ DDL oku.
    #   'xml' (dtel/doma/ttyp)  -> `/source/main` YOK -> obje XML'i oku.
    ddic_mode, ddic_canonical = _ddic_read_mode(object_type)
    if ddic_mode == "ddl":
        # Tablo/struct'un KAYNAGI DDL'dir: repo dosyalari da DDL tasir (bkz.
        # source_drift._TYPE_TO_EXTENSIONS) ve create yolu DDL'i `PUT /source/main`
        # ile yazar. XML zarfi dondurmek okuyucuyu (ve pull yolunu) DDL yerine
        # `<blue:blueSource>` govdesiyle besliyordu.
        seg = _ddic_uri_seg(ddic_canonical)
        if seg is None:
            # Sozlesme ihlali: mode='ddl' geldi ama uc segmenti cozulemedi. SESSIZCE
            # XML yoluna DUSMEK yasak — cagiran DDL bekliyor, XML zarfi alirdi ve bunu
            # fark etmezdi (§127 "dogrulama kosamadi = dogrulandi" sinifi). ACIK HATA.
            return {
                "ok": False,
                "error": "ddic_uri_unresolved",
                "name": name.upper(),
                "type": object_type,
                "message": (
                    f"DDIC tipi '{ddic_canonical}' icin ADT uc segmenti (url_path) "
                    "cozulemedi — kaynak OKUNMADI. Bu sonuc 'obje yok' ya da 'kaynak bos' "
                    "DEGILDIR. object_types.OBJECT_TYPES tablosunu kontrol et."
                ),
            }
        r = _read_source_object(name, seg, object_type)
        # Kardes-uc fallback: tablo ucunda 404 -> YAPI ucunu da dene (ve tersi).
        # Bkz. `_DDL_KARDES_SEG` notu (kayit #8, 2026-08-18 ZSD000_S_SCREEN_* vakasi).
        if r.get("ok") is True and r.get("exists") is False and seg in _DDL_KARDES_SEG:
            kardes_seg, kardes_tip = _DDL_KARDES_SEG[seg]
            r2 = _read_source_object(name, kardes_seg, object_type)
            if r2.get("ok") is True and r2.get("exists") is True:
                # Obje VAR — yalnizca YANLIS UCA sorulmustu. `type` cagiranin verdigi
                # deger olarak KALIR (sozlesme sabit); dogru tip AYRI alanda bildirilir.
                r2["type"] = object_type
                r2["requested_endpoint"] = seg
                r2["resolved_endpoint"] = kardes_seg
                r2["resolved_type"] = kardes_tip
                r2["sibling_probe"] = "checked_found"
                r2["warning"] = (
                    "TIP DUZELTMESI: '%s' tipi '%s' ucuna sorar, ama bu obje '%s' "
                    "ucunda bulundu (kanonik tip: '%s'). Kaynak DOGRU objeden okundu. "
                    "Sonraki cagrilarda object_type='%s' kullan."
                    % (object_type, seg, kardes_seg, kardes_tip, kardes_tip)
                )
                return r2
            if r2.get("ok") is True and r2.get("exists") is False:
                # Iki ucta da 404 -> yokluk iddiasi GUCLENDI (delil listesi acik yazilir).
                r["sibling_probe"] = "checked_absent"
                r["probed_endpoints"] = [seg, kardes_seg]
            else:
                # Kardes uc OLCULEMEDI -> yokluk beyani DARALTILIR ("bakamadim" != "yok").
                r["sibling_probe"] = "unavailable:%s" % (r2.get("error") or "bilinmeyen")
                r["probed_endpoints"] = [seg]
                r["warning"] = (
                    "exists:false YALNIZ '%s' ucu icin KANITLIDIR. Kardes uc ('%s') "
                    "OLCULEMEDI (%s) — obje bir YAPI/TABLO olarak orada duruyor olabilir. "
                    "⛔ Bu cevaba dayanip obje YARATMA; adt_search_objects ile capraz kontrol et."
                    % (seg, kardes_seg, r2.get("error") or "bilinmeyen")
                )
        return r

    ddic_xml_type = ddic_canonical if ddic_mode == "xml" else None
    if ddic_xml_type is not None:
        try:
            with _capture_stdout() as out:
                xml = client.get_ddic_object(ddic_xml_type, name)
            log_buf.write(out.getvalue())
            if xml is None:
                # ⚠ "BULUNAMADI ≠ YOK" — DDIC dalı (2026-08-01 bug-avı, W2-MCPT-01).
                # Eskiden `exists: xml is not None` yazıyordu ve `None` gelen HER durum
                # "obje yok" sayılıyordu. Ama alt katman (`sap_client.get_ddic_object`)
                # **her istisnayı yutup None döndürür** → aşağıdaki `except` dalı bu tipler
                # için HİÇ ateşlenmez. Ölçüldü (stub'lu kontrol grubuyla):
                #   gerçek 404      → exists:false   ✔ doğru
                #   HTTP 500 / 403  → exists:false   ✘ ok:true ile, 404'ten AYIRT EDİLEMEZ
                #   ReadTimeout     → exists:false   ✘
                #   bağlantı kopuk  → exists:false   ✘
                # Sonuç: ajan "yok" sanıp yeniden YARATIR (ADR 0005-A sınırı) ya da mevcut
                # objeyi ezer. Aynı sınıf `class` yolunda 2026-07-31'de kapatılmıştı;
                # DDIC dalı geride kalmıştı.
                # POLİTİKA: yokluk iddiası KANIT ister. `exists:false` yalnız log'da KESİN
                # bir bulunamadı imzası varsa döner; aksi halde yokluk BEYAN EDİLMEZ.
                return _miss_or_unreachable(name, object_type, log_buf.getvalue().strip())
            return {
                "ok": True,
                "name": name,
                "type": object_type,
                "exists": True,
                "source": xml,
                "metadata": xml,
                "client_log": log_buf.getvalue().strip(),
            }
        except Exception as exc:
            from sap_adt_lib import SAPObjectNotFoundError, SAPADTError  # type: ignore
            if isinstance(exc, SAPObjectNotFoundError) or (
                isinstance(exc, SAPADTError) and getattr(exc, "status_code", None) == 404
            ):
                return _miss_or_unreachable(name, object_type, log_buf.getvalue().strip())
            return _err_from_exc(exc)

    try:
        with _capture_stdout() as out:
            source = None
            metadata = None
            if include_source:
                source = client.download_object(name, object_type=object_type, save_local=False)
            metadata = client.get_object_metadata(name, object_type=object_type)
        log_buf.write(out.getvalue())
        # Alt katman istisna ATMADAN None dönebiliyor (ör. ağ hatası yutulmuşsa). O hâlde
        # "obje yok" değil "ulaşamadım" olabilir -- sınıflandırmayı _miss_or_unreachable yapar.
        if source is None and metadata is None:
            return _miss_or_unreachable(name, object_type, log_buf.getvalue().strip())
        return {
            "ok": True,
            "name": name,
            "type": object_type,
            "exists": True,
            "source": source,
            "metadata": metadata,
            "client_log": log_buf.getvalue().strip(),
        }
    except Exception as exc:
        from sap_adt_lib import SAPObjectNotFoundError  # type: ignore
        if isinstance(exc, SAPObjectNotFoundError):
            return _miss_or_unreachable(name, object_type, log_buf.getvalue().strip())
        return _err_from_exc(exc)


# =============================================================================
# adt_msgclass_read  (mesaj sınıfı / MSAG okuma — adt_get msag DESTEKLEMEZ)
# =============================================================================
_MC_NS_MC = "http://www.sap.com/adt/MessageClass"
_MC_NS_AC = "http://www.sap.com/adt/core"


def _parse_msgclass_xml(xml_text: str) -> dict:
    """ADT `mc:messageClass` XML → {name, master_language, description, messages:[...]}.

    Kanıt (canlı MSAG doğrulaması, 2026-07-12): her mesaj `<mc:messages mc:msgno mc:msgtext
    mc:selfexplainatory mc:documented>` attribute'ları taşır; metin HTML-escape'li (ET çözer).
    """
    import xml.etree.ElementTree as ET
    root = ET.fromstring(xml_text)

    def _ac(a: str):
        return root.get("{%s}%s" % (_MC_NS_AC, a))

    messages = []
    for el in root.findall("{%s}messages" % _MC_NS_MC):
        def _g(a: str, _el=el):
            return _el.get("{%s}%s" % (_MC_NS_MC, a))
        messages.append({
            "no": _g("msgno"),
            "text": _g("msgtext"),
            "selfexplanatory": (_g("selfexplainatory") == "true"),
            "documented": (_g("documented") == "true"),
        })
    return {
        "name": _ac("name"),
        "master_language": _ac("masterLanguage"),
        "description": _ac("description"),
        "messages": messages,
    }


@profil_tool()
def adt_msgclass_read(name: str) -> dict:
    """Read a message class (MSAG) and ALL its messages via ADT. READ-ONLY.

    Neden ayrı tool: `adt_get` msag tipini DESTEKLEMEZ ve `adt_table_read` T100'ü
    filtreleyemez (WHERE param yok; T100 preview 400 verir). Bu tool resmî ADT kaynağını
    kullanır: ham GET `/sap/bc/adt/messageclass/{name}`
    (Accept `application/vnd.sap.adt.mc.messageclass+xml`) → XML parse.

    Referans: marcellourbani/vscode_abap_remote_fs (Message Class Editor). CANLI-DOĞRULANDI
    (2026-07-12): `/messages` alt-path'i 404; kök `/messageclass/{name}` +
    `.mc.messageclass+xml` Accept çalışır (reference'ın `.v2+xml` header'ı 406 verir —
    sunucu kabul-tipini kendi bildirir).

    Args:
        name: Mesaj sınıfı adı (ör. 'ZSD001').

    Returns:
        {ok, name, exists, master_language?, description?, count?, messages?, client_log}
        messages: [{no, text, selfexplanatory, documented}, ...] (text: '&' çözülmüş, master dil).
        On miss: {ok: true, exists: false, name}
    """
    client = _get_client()
    log_buf = io.StringIO()
    try:
        adt = getattr(client, "adt_client", None) or client
        from urllib.parse import quote
        url = adt.url + "/sap/bc/adt/messageclass/" + quote(name.lower(), safe="")
        with _capture_stdout() as out:
            r = adt.session.get(
                url,
                headers={"Accept": "application/vnd.sap.adt.mc.messageclass+xml"},
                verify=False, timeout=60,
            )
        log_buf.write(out.getvalue())
        if r.status_code == 404:
            return {"ok": True, "name": name.upper(), "exists": False,
                    "client_log": log_buf.getvalue().strip()}
        if r.status_code != 200:
            return {"ok": False, "name": name.upper(), "error": "http_%d" % r.status_code,
                    "message": (r.text or "")[:500], "client_log": log_buf.getvalue().strip()}
        parsed = _parse_msgclass_xml(r.text)
        return {
            "ok": True,
            "name": parsed["name"] or name.upper(),
            "exists": True,
            "master_language": parsed["master_language"],
            "description": parsed["description"],
            "count": len(parsed["messages"]),
            "messages": parsed["messages"],
            "client_log": log_buf.getvalue().strip(),
        }
    except Exception as exc:
        return _err_from_exc(exc)


# =============================================================================
# adt_post_shell
# =============================================================================

# ⛔ CREATE'IN "BASARISIZ" DONUSU DE KANIT DEGILDIR (kayitlar #20 + #49 — ayni kokun iki yuzu).
#
# Olculmus iki vaka:
#   2026-08-19 `ZCL_SD000_GET_IDOCDATA`: MCP **400** raporladi, obje FIILEN YARATILMISTI
#     (3. ve 4. denemede sunucu `ExceptionResourceAlreadyExists` dedi; TADIR'dan dogrulandi).
#     ⚠ AYNI turda GERCEK bir 400 da vardi: sinif kisa metni siniri
#     `adtcore:descriptionTextLimit="60"`, verilen aciklama 80 karakterdi. Yani iki AYRI 400:
#     (a) gercek (metin > sinir)  (b) sahte (create basarili ama 400 raporlandi).
#   2026-08-21 `A-13` (uc sinif): donus `[ERROR] [500] Failed to create CLAS/OC` -> `ok:false`,
#     ama kabuk UCUNDE DE GERCEKTEN YARATILDI (`adt_get exists=true` · TADIR DEVCLASS dolu,
#     DELFLAG bos).
#
# ⛔ NEDEN CIDDI — RETRY TUZAGI: `ok:false` gorunce dogal refleks TEKRAR DENEMEKTIR. Bir
# gateway bunu bilmeden yapti -> 400 ("zaten var") aldi; zarar OLMADI ama bu yalniz SAP'nin
# ikinci yaratmayi reddetmesi sayesinde. Idempotent OLMAYAN bir obje tipinde ayni refleks
# MUKERRER YARATMA uretirdi. ⇒ "exit 0 != kanit"in TERS YUZU: `ok:false` DA kanit degil.
#
# ⚠ MEKANIK SEBEP (olculdu, `sap_client.create_object`): o katman HER istisnayi YUTAR,
# sebebi yalnizca stdout'a `[ERROR] ...` diye basar ve `None` doner. Yani buradaki
# `except Exception` dali create hatalarinda HIC atesLENMEZ; tek sinyal `client_log`'tur.
# Bu, `_bos_sonuc_sinifi`nin cozdugu sinifin aynisidir -> sinyal LOG'DAN cikarilir.
_CREATE_HATA_IMZALARI = (
    # (imza (kucuk harf), donus kodu, aciklama)
    ("exceptionresourcealreadyexists", "already_exists",
     "SAP 'kaynak ZATEN VAR' dedi — obje mevcut. ⛔ TEKRAR YARATMAYA CALISMA."),
    ("resourcealreadyexists", "already_exists",
     "SAP 'kaynak ZATEN VAR' dedi — obje mevcut. ⛔ TEKRAR YARATMAYA CALISMA."),
    ("descriptiontextlimit", "description_too_long",
     "GERCEK 400: kisa metin (description) SAP'nin tip-basina sinirini ASIYOR. "
     "Ham govdedeki `adtcore:descriptionTextLimit` degerine bak (sinif icin olculen: 60) "
     "ve aciklamayi KISALT. Bu bir sahte-400 DEGILDIR."),
)


def _create_hata_sinifi(log_text: str) -> tuple[str, str]:
    """create `None` dondugunde sebebi LOG'dan sinifla -> (kod, aciklama).

    Log'da tanidik bir imza yoksa `("create_failed", "")` doner — UYDURMA YOK.
    """
    dusuk = (log_text or "").lower()
    for imza, kod, aciklama in _CREATE_HATA_IMZALARI:
        if imza in dusuk:
            return kod, aciklama
    kodlar = sorted(set(re.findall(r"\[(\d{3})\]", log_text or "")))
    if kodlar:
        return "create_failed", "SAP HTTP durum(lari): %s (ham sebep client_log'da)." % ", ".join(kodlar)
    return "create_failed", ""


def _varlik_sondasi(name: str, object_type: str) -> tuple[Optional[bool], str]:
    """Create hatasi SONRASI objenin GERCEKTEN var olup olmadigini olc.

    Uc-degerli: `True` (var) · `False` (yok) · `None` (OLCULEMEDI — "yok" DEGIL).
    ⛔ `None`'i "yaratilmadi" diye okuma; bu ayrimin kaybi kaydin ta kendisidir.
    """
    try:
        p = adt_get(name=name, object_type=object_type, include_source=False)
    except Exception as exc:  # noqa: BLE001 — teshis bozulmasin
        return None, "unavailable:%s" % type(exc).__name__
    if p.get("ok") is True and p.get("exists") is True:
        return True, "checked_found"
    if p.get("ok") is True and p.get("exists") is False:
        return False, "checked_absent"
    return None, "unavailable:%s" % (p.get("error") or "bilinmeyen")


@profil_tool()
def adt_post_shell(
    object_type: str,
    name: str,
    package: str,
    transport: str,
    description: str,
    extra: dict | None = None,
) -> dict:
    """Create an empty SAP object shell (inactive, no source yet).

    Use adt_push_source + adt_activate after this for atom flow.
    Composite tools (adt_*_create) chain these three atomically.

    Args:
        object_type: 'class', 'doma', 'dtel', 'tabl', 'ddls', 'msag', ...
        name: Customer-namespace name (Z/Y or a project-declared `/<NS>/`).
        package: Target SAP package.
        transport: Modifiable transport request number.
        description: Short description (TR for customer objects per ADR 0005 §D).
        extra: Object-specific parameters (e.g., {'datatype':'CHAR','length':10} for domain).

    ⛔ **`ok: false` "OBJE YARATILMADI" DEMEK DEGILDIR — RETRY ETMEDEN ONCE OKU.**
    Olculdu (2026-08-19 ve 2026-08-21, dort obje): arac `400` / `500` raporladi, kabuk
    **fiilen YARATILMISTI**. Bu yuzden hata donusune artik bir **VARLIK SONDASI** eklidir:
      • `exists_after: true`  → obje SAP'de VAR. ⛔ **TEKRAR YARATMAYA CALISMA** (mukerrer
        obje riski); `adt_push_source` ile devam et.
      • `exists_after: false` → obje yok, yeniden denenebilir.
      • `exists_after: null`  → **OLCULEMEDI** ("yok" DEGIL). `exists_probe`'a bak, elle dogrula.
    `error` degerleri: `already_exists` (SAP `ExceptionResourceAlreadyExists`) ·
    `description_too_long` (**GERCEK** 400 — kisa metin SAP sinirini asiyor, olculen sinif
    siniri 60) · `create_failed` (siniflanamadi; ham sebep `client_log`'da).
    ⇒ Yan kural (iki kez ise yaradi): ADT 400'lerinde **ham govdeyi oku** — sebep orada
    yazilidir (kolon adi · metin siniri · zaten var). Govdeyi okumadan "flakiness" deme.

    Returns:
        {ok, name, type, object_url?, result?, client_log}
        On failure: {ok: false, error, message, exists_after, exists_probe, client_log}
        On guardrail block: {ok: false, error: 'guardrail_violation', code, message}
    """
    try:
        require_writable_tier(get_active_tier(), what=f"{object_type} create")
        require_customer_namespace(name, what=object_type)
        require_transport(transport, what=f"{object_type} create")
    except GuardrailViolation as gv:
        return gv.as_dict()

    client = _get_client()
    try:
        with _capture_stdout() as out:
            result = client.create_object(
                object_type=object_type,
                name=name,
                package=package,
                description=description,
                transport=transport,
                **(extra or {}),
            )
        log_text = out.getvalue().strip()
        if result:
            # `create_object` basarida obje URL'ini (str) doner. Eskiden yalniz
            # `result if isinstance(result, dict)` yaziliydi -> str URL her zaman None'a
            # dusuyordu ve docstring'in vaat ettigi `object_url` HIC dolmuyordu.
            sonuc = {
                "ok": True,
                "name": name,
                "type": object_type,
                "object_url": result if isinstance(result, str) else None,
                "result": result if isinstance(result, dict) else None,
                "client_log": log_text,
            }
            # Q369⑤: DDIC tiplerinde yalnız UYARI (yaratım zaten oldu; `ok` DEĞİŞMEZ).
            ad_uyari = adlandirma_uyarisi(name, object_type)
            if ad_uyari:
                sonuc["naming_warning"] = ad_uyari
            return sonuc

        # ── BASARISIZ GORUNEN DONUS: "olmadi" mi, "oldu ama hata raporlandi" mi? ──
        # (kayitlar #20 + #49 — retry tuzagi; gerekce icin yukaridaki blok notuna bak)
        kod, aciklama = _create_hata_sinifi(log_text)
        var_mi, sonda = _varlik_sondasi(name, object_type)
        if var_mi is True:
            mesaj = ("⚠ CREATE HATA RAPORLADI **AMA OBJE SAP'DE VAR** (varlik sondasi: "
                     "adt_get exists=true). ⛔ TEKRAR YARATMAYA CALISMA — mukerrer obje "
                     "riski. Kabuk hazir; `adt_push_source` ile devam et.")
        elif var_mi is False:
            mesaj = "Obje yaratilmadi (varlik sondasi: adt_get exists=false)."
        else:
            mesaj = ("⚠ Obje yaratildi mi OLCULEMEDI (varlik sondasi: %s). Bu sonuc "
                     "'yaratilmadi' DEGILDIR — ⛔ KOR RETRY YAPMA; once adt_get / TADIR ile "
                     "varligi ELLE olc." % sonda)
        return {
            "ok": False,
            "error": kod,
            "name": name,
            "type": object_type,
            "message": (mesaj + (" " + aciklama if aciklama else "")).strip(),
            "exists_after": var_mi,
            "exists_probe": sonda,
            "client_log": log_text,
        }
    except Exception as exc:
        return _err_from_exc(exc)


# =============================================================================
# adt_push_source
# =============================================================================

@profil_tool()
def adt_push_source(
    name: str,
    object_type: str,
    source: str,
    transport: str | None = None,
    skip_reviewer: bool = False,
    ack_drop: str = "",
    group: str | None = None,
) -> dict:
    """Push source text to an existing SAP object.

    The shell must exist (use adt_post_shell first, or composite tools).
    Activation is a separate step — call adt_activate after.

    Reviewer pre-flight (ADR 0006) runs automatically on the source text
    (written to a temp file, passed to scripts/validators/run_review.py).
    BLOCKER verdict rejects the push. Use skip_reviewer=True only for emergencies
    (and document why in the commit message).

    Args:
        name: Object name (Z*/Y* or a project-declared /<NS>/ customer namespace).
        object_type: 'class', 'ddls', 'prog', 'tabl', ...
        source: Source body text (full content; partial diffs not supported).
        transport: Modifiable transport (optional if object already has assignment).
        skip_reviewer: Bypass reviewer pre-flight (NOT recommended).
        ack_drop: Comma-separated table field names whose DROP is explicitly
            approved (user+lead, ADR 0005-B). Forwarded to the embedded reviewer's
            --ack-drop → ONLY these named drops become ACK-WARNING; any un-named
            drop is still BLOCKER. It has NO effect on the type verdict (DEV_CORE
            #408): narrowing / kind change / unresolvable physical type is always
            BLOCKER (widening = WARNING, same physical type = INFO). This is the targeted,
            auditable alternative to skip_reviewer for intentional table DROPs —
            the rest of the drop-guard (and all other checks) stay active.
        group: Q383 — YALNIZ object_type='fugr_include' (eşanlamlı 'fugr-include'/'fugr/i';
            fonksiyon grubu include'u, ör. SE54 TMG olay include'u L<FG>F01) için ZORUNLU
            fonksiyon grubu adı. Grup include adından TÜRETİLMEZ. Diğer tiplerde verilirse ret.
            Guardrail: GRUP Z/Y ya da bildirilmiş /<NS>/ olmalı; include grubun önekini
            taşımalı (ZFG→LZFG…, /NS/FG→/NS/LFG…).

    Returns:
        {ok, name, type, result, client_log, reviewer?}
    """
    fugr_inc = _fugr_include_mi(object_type)
    try:
        require_writable_tier(get_active_tier(), what=f"{object_type} push")
        _fugr_include_guardrail(name, object_type, group)
        if not fugr_inc:
            require_customer_namespace(name, what=object_type)
    except GuardrailViolation as gv:
        return gv.as_dict()
    except ValueError as ve:
        return {"ok": False, "error": "group_required" if fugr_inc else "group_not_applicable",
                "message": str(ve)}

    client = _get_client()
    tmp_file = None
    reviewer_warn = None
    push_denendi = False   # Q271: `client.push_object` çağrısına GİRİLDİ mi (belirsizlik sınırı)
    try:
        # Write source to temp file first — needed by both reviewer and SAPClient.push_object.
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            # Q383: `fugr/i` eşanlamlısı `/` taşır — dosya adına giremez (yol ayıracı).
            suffix=".%s.txt" % re.sub(r"[^A-Za-z0-9_-]", "_", object_type or "src"),
            delete=False,
        ) as f:
            f.write(source)
            tmp_file = Path(f.name)

        # Reviewer pre-flight (ADR 0006) — automatic, single point of enforcement.
        if not skip_reviewer:
            task = task_for_push(object_type)
            review = run_reviewer(task, str(tmp_file), ack_drop=ack_drop)
            if review.is_blocker:
                return reject_payload(name, object_type, review)
            # G2 (2026-07-31): SKIP artik SESSIZ degil — "PRE-FLIGHT KOSMADI" bilgisi
            # yanita girer (checklist!=wired sinifinin reviewer versiyonuna karsi).
            # Davranis DEGISMEZ (push yine gecer); yalniz gorunurluk.
            reviewer_warn = review.to_dict()
            if review.verdict == "SKIP":
                reviewer_warn["notice"] = (
                    f"PRE-FLIGHT KOSMADI ({review.skip_reason}) — bu tip icin "
                    "validator zinciri tanimli degil; 'reviewer PASS' SANMA.")

        # ADR 0016 REVİZE: pre-push DRIFT GUARD (M1) KALDIRILDI — kasıtlı edit'leri de
        # blokluyordu (repo≠canlı her meşru edit'te doğal). Tazelik artık edit-ÖNCESİ
        # pull-before-edit hook ile sağlanır → push'ta ayrı drift-kontrolü gerekmez.
        push_denendi = True   # bundan sonra düşen bir istisna "ne yüklendi?" sorusunu AÇIK bırakır
        with _capture_stdout() as out:
            if fugr_inc:
                # Q383: FUGR/I yolu — kilit/PUT/aktivasyon/readback include'un KENDİ ucundan.
                result = client.push_fugr_include(
                    include_name=name, group=group, transport=transport,
                    source_file=str(tmp_file))
            else:
                result = client.push_object(
                object_name=name,
                object_type=object_type,
                transport=transport,
                source_file=str(tmp_file),
            )
        ok = bool(result and (result.get("success") if isinstance(result, dict) else True))
        resp = {
            "ok": ok,
            "name": name,
            "type": object_type,
            "result": result if isinstance(result, dict) else None,
            "client_log": out.getvalue().strip(),
        }
        if reviewer_warn:
            resp["reviewer"] = reviewer_warn

        # ── READBACK GÖRÜNÜRLÜĞÜ (2026-08-01 bug-avı, "doğrulama koşamadı = doğrulandı") ──
        # `push_object` aktivasyon sonrası AKTİF kaynağı yüklenenle kıyaslar. Bu kıyas
        # KOŞAMADIĞINDA (okuma hatası / tip kapsam dışı) eskiden yanıtta HİÇBİR iz kalmıyordu
        # → `ok:true` hem "doğrulandı" hem "doğrulanamadı" anlamına geliyordu. Artık üç değer
        # AÇIKÇA yüzeye çıkar. Davranış (ok) DEĞİŞMEZ — yalnız görünürlük (reviewer SKIP
        # görünürlüğüyle aynı desen, 2026-07-31).
        if isinstance(result, dict):
            rb = result.get("readback_ok")
            resp["readback_verified"] = rb if rb in (True, False) else None
            if resp["readback_verified"] is None:
                resp["readback_notice"] = (
                    "READBACK KOŞMADI/ÖLÇÜLEMEDİ — canlı aktif kaynak yüklenenle "
                    "KIYASLANAMADI. Bu 'yazım doğrulandı' DEĞİLDİR; kritik objede "
                    "adt_get(version=active) ile elle teyit et. "
                    + str(result.get("readback_reason", "")).strip()
                ).strip()

        # ⛔ Q359 (2026-10-12): kilit BIRAKILAMADI → `ok` DEĞİŞMEZ (yazma sonucu başarılı kalır),
        # yalnız üst seviyede görünür olur (readback_notice deseni). Uyarı SM12'de kilidi
        # SİLMEYİ önermez (ADR 0005-C) — yalnız "kontrol et" der.
        if isinstance(result, dict) and result.get("lock_released") is False:
            resp["lock_released"] = False
            resp["lock_notice"] = (
                "KILIT BIRAKILAMADI — tum unlock stratejileri basarisiz; kilit acik kalmis "
                "olabilir. Yazma sonucu DEGISMEDI. SM12'de objenin kilidini KONTROL ET; "
                "silme/birakma karari kullanicidadir (ADR 0005-C). Sonraki push 409/423 "
                "verirse sebep bu olabilir.")

        # Aktivasyon-oncesi canli syntax-check (push_object icinde) basarisizsa yuzeye cikar:
        # push upload etti ama AKTIVE ETMEDI -> ok=False + hatalar (gateway net gorsun, nested kalmasin).
        if isinstance(result, dict) and result.get("syntax_precheck") == "failed":
            resp["ok"] = False
            resp["syntax_precheck"] = "failed"
            resp["syntax_errors"] = result.get("syntax_errors", [])
        # ⛔ Q312: on-kontrol OLCULEMEDI -> push aktivasyona DEVAM etti (`ok` DEGISMEZ) ama gateway
        # bunu ust seviyede gorsun (`readback_notice` deseni); nested `result` icinde de durur.
        elif isinstance(result, dict) and result.get("syntax_precheck") == "olculemedi":
            resp["syntax_precheck"] = "olculemedi"
            resp["syntax_precheck_notice"] = (
                "SOZDIZIMI ON-KONTROLU OLCULEMEDI — push aktivasyona devam etti; bu 'sozdizimi "
                "temiz' DEGILDIR (aktivasyon hukmu ve readback ayri kapidir). Sebep: "
                + str(result.get("sozdizimi_sebep") or "bildirilmedi"))

        # Readback-gate baseline'ı → adt_activate sonrası AKTİF source ile normalize-compare.
        # ⛔ Q271 (2026-09-09): tetikleyici **UPLOAD**, `ok` DEĞİL. Eskiden `if ok:` yazıyordu;
        # `ok` = upload AND activate AND readback (sap_client.py:1030) ⇒ aktivasyonu patlayan
        # bir push (T11 base↔consumption kilidi) SAP'deki inaktif sürümü DEĞİŞTİRDİĞİ hâlde
        # baseline'ı ESKİ kaynakta bırakıyordu → sonraki co-activation'da SAHTE mismatch.
        # `source_uploaded` False ise kayda DOKUNULMAZ: o zaman en son yüklenen kaynak hâlâ
        # eski kayıttır (silmek gerçek bir uyuşmazlığı görünmez yapardı).
        # ⭐ ÖLÇÜLDÜ (2026-09-09): `push_object` HER `Exception`ı yutar ve `result`ı DÖNER
        # (`sap_client.py` dış `except Exception as e: ... return result`). `source_uploaded`
        # upload'ın hemen ardından set edilir ⇒ istisna aktivasyonda düşse bile DOĞRUDUR.
        # Bu yüzden dict dönen yolda BELİRSİZLİK YOKTUR; üçüncü değere gerek yok.
        if isinstance(result, dict):
            if result.get("source_uploaded"):
                _baseline_yaz(client, name, object_type, source,
                              aktive=bool(result.get("activated")), grup=group)
        elif ok:
            _baseline_yaz(client, name, object_type, source, aktive=True, grup=group)
        else:
            # Beklenmedik dönüş şekli (dict değil + ok değil) → upload olup olmadığı BİLİNMİYOR.
            _baseline_belirsiz(name, object_type,
                               f"push beklenmedik dönüş şekli ({type(result).__name__})")

        # Sprint 6 T10 — post-push consistency check.
        # Struct/table push'larda placeholder kalma veya version=inactive durumlarını
        # yakalamak için reviewer'ı tekrar (post-mode) çağır.
        # ⛔ Q273: `resp.ok` yalnız BLOCKER (ya da tanınmayan verdict) ile düşer; WARNING
        # görünür kalır (`post_check.unmeasured`/`warnings` + `post_check_notice`).
        if ok and not skip_reviewer:
            obj_lower = (object_type or "").lower()
            post_task = None
            if obj_lower in ("structure", "struct"):
                post_task = "struct_post_create"
            elif obj_lower in ("tabl", "ddls", "dtel", "doma"):
                # Generic active-version check via the same orchestrator.
                post_task = "sap_active_check"
            if post_task:
                post = run_reviewer(post_task, str(tmp_file))
                ozet, dusur = _post_check_ozeti(post)
                resp["post_check"] = ozet
                if dusur:
                    resp["ok"] = False
                elif ozet["verdict"] == "WARNING" or ozet.get("unmeasured"):
                    resp["post_check_notice"] = _post_check_notice(ozet)
        return resp
    except Exception as exc:
        # Q271 — BELİRSİZLİK SINIRI DAR TUTULDU (ölçüm sonrası daraltıldı, 2026-09-09):
        # istisna `client.push_object`ten KAÇTIYSA SAP'ye ne yüklendiği bilinmiyor → baseline
        # SİLİNMEZ (eşitlik hâlâ yeşil kanıttır) ama BELİRSİZ damgalanır (farktan blocker
        # üretilmez). Çağrıya HİÇ girilmediyse (reviewer / tempfile / `_get_client` hatası)
        # upload da olmamıştır ⇒ eski baseline HÂLÂ GEÇERLİDİR ve dokunulmaz — aksi hâlde
        # gerçek bir uyuşmazlığı görünmez yapan GEREKSİZ bir gevşetme olurdu.
        if push_denendi:
            _baseline_belirsiz(name, object_type,
                               f"push çağrısı istisna ile kaçtı ({type(exc).__name__})")
        return _err_from_exc(exc)
    finally:
        if tmp_file and tmp_file.exists():
            try:
                tmp_file.unlink()
            except OSError:
                pass


# =============================================================================
# adt_activate
# =============================================================================

@profil_tool()
def adt_delete(
    name: str,
    object_type: str,
    transport: str | None = None,
) -> dict:
    """Delete a customer-namespace SAP object (Z/Y or a declared /<NS>/).

    Hard guardrail (ADR 0005 §A): only Z*/Y* or project-declared customer namespace
    (`customer_namespaces`) objects deletable. Standard SAP
    objects → reject. Caller bears responsibility for downstream impact;
    where-used analysis is the caller's job (not done here).

    Args:
        name: Object name (must be Z*/Y* or a project-declared /<NS>/ customer namespace).
        object_type: 'class', 'doma', 'dtel', 'tabl', 'ddls', 'msag', 'prog', ...
        transport: Modifiable transport for the delete entry.

    Returns:
        {ok, name, type, deleted, client_log}
    """
    try:
        require_writable_tier(get_active_tier(), what=f"{object_type} delete")
        reject_standard_delete(name, object_type)
    except GuardrailViolation as gv:
        return gv.as_dict()

    client = _get_client()
    try:
        with _capture_stdout() as out:
            deleted = client.delete_object(
                object_name=name,
                object_type=object_type,
                transport=transport,
                confirm=False,  # MCP context: no interactive prompt possible
            )
        resp = {
            "ok": bool(deleted),
            "name": name,
            "type": object_type,
            "deleted": bool(deleted),
            "client_log": out.getvalue().strip(),
        }
        # Readback-gate: silme GERÇEKTEN oturdu mu — obje hâlâ varsa BLOCKER.
        # ÜÇ-DEĞERLİ: True/False/None; None ASLA True'ya katlanmaz (bkz. _exists_after_delete).
        if resp["ok"]:
            still, sebep = _exists_after_delete(client, name, object_type)
            if still is True:
                resp["ok"] = False
                resp["deleted"] = False
                resp["delete_verified"] = False
                resp["delete_reason"] = ("Silme sonrası obje HÂLÂ mevcut (readback) — silme "
                                         "oturmadı. Lock/transport/bağımlılık kontrol et, tekrar dene.")
            elif still is False:
                resp["delete_verified"] = True
            else:
                resp["delete_verified"] = None
                resp["delete_reason"] = sebep or (
                    "Silme sonrası varlık readback yapılamadı (soft; manuel teyit).")
        # _LAST_PUSHED temizliği — silinen objenin bayat push kaydı kalmasın (tüm tip-varyantları).
        for _k in [k for k in _LAST_PUSHED if k[0] == name.upper()]:
            _LAST_PUSHED.pop(_k, None)
        return resp
    except Exception as exc:
        return _err_from_exc(exc)


# Aktivasyon obje URI segmentleri (tip → ADT path; /source/main YOK). Çoklu-obje atomik
# aktivasyon (interface DDLS + BDEF + class aynı /activation POST'ta — ADIM-1 tipi RAP
# zincirleri) + activate_object'in bilmediği tipler (bdef/srvd) için.
_ACTIVATION_URI_SEG = {
    "ddls": "ddic/ddl/sources", "cds": "ddic/ddl/sources", "cdsview": "ddic/ddl/sources",
    "bdef": "bo/behaviordefinitions", "behaviordefinition": "bo/behaviordefinitions",
    "class": "oo/classes", "clas": "oo/classes",
    "srvd": "ddic/srvd/sources", "servicedefinition": "ddic/srvd/sources",
    "dcl": "acm/dcl/sources", "accesscontrol": "acm/dcl/sources",
    "ddlx": "ddic/ddlx/sources", "metadataextension": "ddic/ddlx/sources",
    "domain": "ddic/domains", "doma": "ddic/domains",
    "dataelement": "ddic/dataelements", "dtel": "ddic/dataelements",
    "table": "ddic/tables", "tabl": "ddic/tables", "structure": "ddic/structures",
    "program": "programs/programs", "prog": "programs/programs",
    # 2026-08-01 (T1.6 pilot bulgusu): klasik program+include co-activation'ı için include
    # tipi eksikti -> adt_activate(also=[{object_type:"include"}]) unsupported_type veriyordu.
    "include": "programs/includes", "prog/i": "programs/includes",
    "srvb": "businessservices/bindings", "servicebinding": "businessservices/bindings",
    # 2026-08-22 (kayit #70): `fugr` bu sozlukte HIC YOKTU -> `_activation_uri` None
    # donuyor, `also=[{object_type:"fugr"}]` atomik co-activate'i `unsupported_type` ile
    # reddediliyordu. Segment repoda zaten kanitli tek kaynakta: `scripts/object_types.py`
    # FUGR `url_path='functions/groups'` (kardes tuketici: `query.py` iki yerde ayni esleme).
    "fugr": "functions/groups", "functiongroup": "functions/groups",
}


# ⛔ AKTIVASYON READBACK'i (kayit #70, olculdu 2026-08-22 bir FUGR uzerinde; ornek ad
# `ZSD001_FG_ORNEK`):
#   `adt_activate(object_type='fugr')`      -> **`activated: true`**
#   ayni anda HAM `POST /activation`        -> **`activationExecuted="false"`**
#   `adt_inactive_objects`                  -> ayni FUGR (FUGR/F) **LISTEDE**
#   bagimsiz ucuncu kanit (ATC)             -> "The program SAPL<FUGR> contains
#                                              **inactive parts**"
# ⇒ SINIF: sessiz sahte-yesil. Arac "aktive ettim" diyor, obje INAKTIF kaliyor; yalniz
# `adt_activate` donusune bakan bir ajan YANLIS sonuca varir.
#
# ⚠ BUGUNKU BOSLUK YAPISALDIR: klasik yolun TEK dogrulamasi `_content_readback`'tir, o da
# (a) yalniz `_SOURCE_BASED_TYPES` icin ve (b) yalniz bu seansta `adt_push_source` kaydi
# varsa kosar. `fugr` (ve dtel/doma/tabl gibi XML-DDIC tipleri, ayrica salt re-activate)
# ⇒ **HIC dogrulanmiyor**. Bu sonda o bosluga, kaydin KENDI kullandigi bagimsiz sinyalle
# (aktive-bekleyen worklist'i) cevap verir.
#
# ⛔ NEDEN `activate_and_verify` YOLUNA (srvb gibi) TASINMADI: `srvb`'de gerekce
# "`activate_object` bu tipi DESTEKLEMIYOR"du. `fugr` DESTEKLENIYOR ve klasik yol FUGR icin
# GEREKLI olan iki-fazli pre-audit + `ioc:inactiveObjects` alt-obje toplamasini yapiyor
# (FUGR'un FF/I alt-objeleri tam da bu yolla aktive ediliyor). Tipi ref-yoluna tasimak bu
# mekanizmayi KAYBETTIRIR ve CALISAN aktivasyonlari bozabilir -> SAP'siz olculemez.
# ⇒ Dar ve olculebilir olan secildi: klasik yol KORUNDU, ustune BAGIMSIZ readback konuldu.
_AKTIVASYON_WORKLIST_UC = "/sap/bc/adt/activation/inactiveobjects"


def _aktivasyon_readback(client, adlar: list) -> tuple[Optional[bool], str, list]:
    """Aktivasyondan SONRA obje(ler) hala 'aktive bekliyor' listesinde mi?

    Uc-degerli: `True` (aktivasyon DOGRULANDI — listede yok) · `False` (hala INAKTIF) ·
    `None` (**OLCULEMEDI**; "dogrulandi" DEGIL — `sebep` alanina bak).
    ⛔ Olcum kurulamamasini "temiz" sayma: bu kaydin kok sinifi tam olarak odur.
    """
    import xml.etree.ElementTree as ET
    # Q188 (2026-09-13): eslestirme + ayristirma TEK KAYNAKTA —
    # `sap_adt_lib.aktivasyon_worklist_sondasi` (URI sinirli onek / parentUri / ad+tip).
    # Eskiden burada yalniz AD eslemesi ve `ioc:inactiveObjects` OLMAYAN 200 govdeyi de
    # "aktive bekleyen yok" sayan ayri bir kopya yasiyordu.
    hedef: list = []
    for a in adlar or []:
        if isinstance(a, dict):
            if (a.get("name") or "").strip() or (a.get("uri") or "").strip():
                hedef.append(a)
        elif (a or "").strip():
            hedef.append({"name": a.strip()})
    if not hedef:
        return None, "unavailable:isim_yok", []
    try:
        from sap_adt_lib import aktivasyon_worklist_sondasi  # type: ignore
        adt = getattr(client, "adt_client", None) or client
        with _capture_stdout():
            ok, sebep, kalan = aktivasyon_worklist_sondasi(adt, hedef)
        hala: list = []
        for k in kalan:
            kayit = {"name": (k.get("name") or "").strip().upper(), "type": k.get("type") or "",
                     "uri": k.get("uri") or ""}
            if (kayit["name"], kayit["type"]) not in [(h["name"], h["type"]) for h in hala]:
                hala.append(kayit)
        return ok, sebep, hala
    except Exception as exc:  # noqa: BLE001 — teshis bozulmasin
        return None, "unavailable:%s" % type(exc).__name__, []


def _activation_uri(name: str, object_type: str, group: str | None = None):
    from urllib.parse import quote
    # Q383: FUGR/I tek-segmentli değildir (URL grubu içerir) ⇒ sözlükte DEĞİL, burada çözülür.
    # Grup yoksa None (çağıran `group_required`/`unsupported_type` döner; sessiz yanlış URI YOK).
    # ⚠ `_fugr_include_mi`e DAYANMAZ: `mcp_profil_aktivasyon_offline` bu fonksiyonu AST ile
    # TEK BAŞINA ayıklar (MCP SDK'siz CI) — komşu yardımcı o ortamda tanımsızdır.
    try:
        from object_types import is_fugr_include_type as _fi  # type: ignore
    except Exception:  # noqa: BLE001 — scripts/ yolu olmayan ayıklanmış koşum
        def _fi(x):
            return (x or "").lower().strip() in {"fugr_include", "fugr-include", "fugr/i"}
    if _fi(object_type):
        if not (group or "").strip():
            return None
        from object_types import get_fugr_include_url  # type: ignore
        return get_fugr_include_url(group, name)
    seg = _ACTIVATION_URI_SEG.get((object_type or "").lower().strip())
    if not seg:
        return None
    return f"/sap/bc/adt/{seg}/{quote(name.lower(), safe='')}"


@profil_tool()
def adt_activate(name: str, object_type: str = "class", also: list | None = None,
                 group: str | None = None) -> dict:
    """Activate an SAP object — single, OR multiple objects ATOMICALLY (one /activation POST).

    Birbirine bağımlı objeler (RAP zinciri: interface DDLS + BDEF + behavior class) AYNI
    istekte aktive edilmeli → `also` ile ver; hepsi tek POST'ta aktive + doğrulanır
    (activationExecuted + type=E parse). bdef/srvd gibi tipler de bu yolda çalışır.

    Args:
        name: Birincil obje (Z*/Y* ya da bildirilmiş /<NS>/). object_type: 'class', 'ddls', 'bdef', 'srvd', 'tabl', ...
        also: [{"name": "...", "object_type": "..."}, ...]; None/boş → tek-obje (klasik yol).
            FUGR/I `also` içinde DESTEKLENMEZ (`fugr_include_also_unsupported`; atomik yol
            bu tip için ölçülmedi) — include'u tekil çağır.
        group: Q383 — YALNIZ object_type='fugr_include' (fonksiyon grubu include'u, FUGR/I)
            için ZORUNLU fonksiyon grubu; yoksa `group_required` (sessiz yanlış URI DEĞİL).
            Aktivasyondan ÖNCE grup KANITI: `programs/includes/<incl>`'te TEK FUGR/* `include:contextRef`
            — FUGR/I ana program (SAPL<GRUP> · /NS/SAPL<GRUP>) ya da namespace'li grupta FUGR/F <GRUP>
            (⚠ önceki metin containerRef diyordu, YANLIŞTI: SAP URL grubunu yansıtır, ölçüm 2026-11-08).
            Uyuşmazlık / ölçülemezlik → `fugr_group_unverified`, oturumdaki push kaydının grubu farklıysa
            `fugr_group_mismatch`; ikisinde de SAP'ye aktivasyon isteği YOK).
            Aktivasyon include'un kendi ucundan (FUGR iki fazlı yol) yapılır; worklist sondası
            ve `adt_push_source(group=...)` kaydı varsa içerik readback'i bu tipte de koşar.

    Returns:
        {ok, name, type, activated, errors?, warnings?, refs?, client_log}

    ⛔ Klasik yolda `ok` = `activated` (değilse ok=false, error="activation_failed") ve obje
    BAĞIMSIZ olarak worklist'te (`/activation/inactiveobjects`) aranır:
      • `activation_verified: true` → listede YOK, doğrulandı.
      • `activation_verified: false` → HÂLÂ listede ⇒ SAHTE-OK: ok=false, activated=false,
        error="activation_not_executed", `still_inactive=[...]`.
      • `activation_verified: null` → sonda koşamadı ⇒ KANITLANMADI (`warning`).
      • `activated: false` → sonda yalnız bilgi taşır (`still_inactive`, `activation_probe`,
        `probe_note`); ok false kalır.
    `also=` ve `srvb` yolları readback'i tekrarlamaz (activate_and_verify zaten doğrular).

    Ayrıntı: playbook/adt-mcp.md "`adt_activate` — ayrıntı".
    """
    try:
        require_writable_tier(get_active_tier(), what=f"{object_type} activate")
        _fugr_include_guardrail(name, object_type, group)
        if not _fugr_include_mi(object_type):
            require_customer_namespace(name, what=object_type)
        for o in (also or []):
            _fugr_include_guardrail(o.get("name", ""), o.get("object_type", ""), o.get("group"))
            if not _fugr_include_mi(o.get("object_type", "")):
                require_customer_namespace(o.get("name", ""), what=o.get("object_type", "object"))
    except GuardrailViolation as gv:
        return gv.as_dict()
    except ValueError as ve:
        return {"ok": False, "error": "group_required" if "ZORUNLU" in str(ve) else
                "group_not_applicable", "message": str(ve)}

    # Q383 bug-gate F1: `also` + fugr_include atomik yolu canlıda ÖLÇÜLMEDİ (activate_and_verify
    # objectReference'ı tipsiz gönderir; grup doğrulaması o yolda yok) ⇒ ölçülene kadar FAIL-CLOSED.
    if also and any(_fugr_include_mi(t) for t in
                    [object_type] + [o.get("object_type", "") for o in also]):
        return {"ok": False, "error": "fugr_include_also_unsupported",
                "message": "object_type='fugr_include' çoklu (also=) aktivasyonda desteklenmiyor "
                           "(atomik yol FUGR/I için ölçülmedi). Include'u TEKİL çağır: "
                           "adt_activate(name=<INCL>, object_type='fugr_include', group=<FG>); "
                           "diğer objeleri ayrı çağrıda aktive et. SAP'ye istek atılmadı."}

    client = _get_client()

    # Q383 bug-gate F1: FUGR/I tekil yolda grup KANITI aktivasyondan ÖNCE (ad öneki kanıt değil —
    # `LZSD001_FGF01` group='ZSD001' ile de öneki geçer; yanlış grubun iki fazlı aktivasyonu BAŞKA
    # grubun F/FF inaktiflerini toplar). Uyuşmazlık/ölçülemezlik → SAP'ye aktivasyon isteği YOK.
    if _fugr_include_mi(object_type):
        g_norm = (group or "").strip().upper()
        rec = _LAST_PUSHED.get((name.upper(), _type_key(object_type))) or {}
        if rec.get("grup") and str(rec["grup"]).strip().upper() != g_norm:
            return {"ok": False, "error": "fugr_group_mismatch", "activated": False,
                    "message": f"Bu oturumda {name.upper()} grup {str(rec['grup']).upper()} ile push "
                               f"edildi; aktivasyon grubu {g_norm}. Aktive EDİLMEDİ."}
        try:
            dogrulama = client.fugr_include_grubunu_dogrula(name, g_norm)
        except Exception as exc:  # noqa: BLE001 — ölçülemedi = fail-closed
            dogrulama = {"ok": False, "sebep": f"{type(exc).__name__}: {str(exc)[:120]}"}
        if not dogrulama.get("ok"):
            return {"ok": False, "error": "fugr_group_unverified", "activated": False,
                    "message": f"FUGR include grup doğrulaması BAŞARISIZ ({dogrulama.get('sebep')}); "
                               f"istenen grup {g_norm}. Aktive EDİLMEDİ (SAP'ye aktivasyon isteği yok)."}

    # --- ATOMİK ÇOKLU-OBJE AKTİVASYON (also verildiyse) ---
    if also:
        refs = []
        pairs = [(name, object_type, group)] + [
            (o.get("name"), o.get("object_type"), o.get("group")) for o in also]
        for n, t, g in pairs:
            uri = _activation_uri(n, t, g)
            if not uri:
                return {"ok": False, "error": "unsupported_type",
                        "message": f"Aktivasyon URI çözülemedi: {n} (type={t}). "
                                   f"Desteklenen tipler: {sorted(set(_ACTIVATION_URI_SEG))}"}
            refs.append((uri, n))
        try:
            from create_rap_service import csrf, activate_and_verify  # type: ignore
            adt = getattr(client, "adt_client", None) or client
            with _capture_stdout() as out:
                tok = csrf(adt)
                activate_and_verify(adt, tok, refs)   # activationExecuted!=true / type=E → raises
            resp = {
                "ok": True,
                "name": name,
                "type": object_type,
                "activated": True,
                "refs": [n for _, n in refs],
                "client_log": out.getvalue().strip(),
            }
            # Readback-gate: her aktive edilen source-based obje için içerik doğrula.
            rb_all = {}
            for n, t, g in pairs:
                rb = _content_readback(client, n, t, g)
                if rb:
                    rb_all[n.upper()] = rb
                    if rb.get("content_verified") is False:
                        resp["ok"] = False
            if rb_all:
                resp["content_readback"] = rb_all
            return resp
        except Exception as exc:
            return _err_from_exc(exc)

    # --- TEK-OBJE AKTİVASYON ---
    # srvb gibi activate_object'in DESTEKLEMEDİĞİ tipler: kanonik /activation POST
    # (activation-ref, segment _ACTIVATION_URI_SEG'den) yoluyla aktive et — activationExecuted
    # + type=E parse → sahte-OK imkansız (gateway'in elle REST workaround'unu typed yapar,
    # ders 2026-06-22 SRVB). Çalışan/source-tabanlı tipler (class/tabl/...) klasik
    # activate_object yolunda kalır (içerik readback-gate'i korunur, regresyon yok).
    _ref_only = {"srvb", "servicebinding"}
    if (object_type or "").lower().strip() in _ref_only:
        uri = _activation_uri(name, object_type)
        try:
            from create_rap_service import csrf, activate_and_verify  # type: ignore
            adt = getattr(client, "adt_client", None) or client
            with _capture_stdout() as out:
                tok = csrf(adt)
                activate_and_verify(adt, tok, [(uri, name)])   # !=true / type=E → raises
            return {
                "ok": True, "name": name, "type": object_type, "activated": True,
                "refs": [name], "client_log": out.getvalue().strip(),
                "note": "activation-ref yolu (activate_object bu tipi desteklemiyor). "
                        "OData $metadata tazelemek gerekiyorsa ayrıca adt_publish_service çağır.",
            }
        except Exception as exc:
            return _err_from_exc(exc)

    try:
        with _capture_stdout() as out:
            if _fugr_include_mi(object_type):
                activated = client.activate_object(name, object_type=object_type, group=group)
            else:
                activated = client.activate_object(name, object_type=object_type)
        log_text = out.getvalue()

        # Parse a few signals from client log (best-effort; structured result is already in 'activated')
        errors: list[str] = []
        warnings: list[str] = []
        for line in log_text.splitlines():
            if line.startswith("  - ") and "warning" in log_text.lower():
                warnings.append(line[4:].strip())

        # ⛔ Q231-b (2026-09-13): `ok` artik `activated`'dan BAGIMSIZ set EDILMEZ. Eskiden
        # `"ok": True` sabitti ⇒ canli olculdu: SAP "Resource SAPL<FG> REPS is not locked in
        # a transport request" iken MCP yaniti `ok:true, activated:false` dondu.
        resp = {
            "ok": bool(activated),
            "name": name,
            "type": object_type,
            "activated": bool(activated),
            "client_log": log_text.strip(),
        }
        if not activated:
            resp["error"] = "activation_failed"
            resp["message"] = (
                "Aktivasyon BASARISIZ ya da DOGRULANAMADI (alt katman hukmu; SAP mesajlari "
                "client_log'da). Zincirin devamina (publish / bagimli obje / test) GECME.")

        # Readback-gate: aktive edilen source-based obje için AKTİF source'u push edilenle
        # karşılaştır. Fark → yazım tam oturmadı → BLOCKER (ok=False). XML-DDIC/kayıtsız → no-op.
        rb = _content_readback(client, name, object_type, group)
        if rb:
            resp.update(rb)
            if rb.get("content_verified") is False:
                resp["ok"] = False

        # ⛔ AKTIVASYON READBACK'i (kayit #70 — sahte-OK). `_content_readback` KAYNAK
        # esitligini olcer; bu sonda AKTIVASYON DURUMUNU olcer ve kapsami farklidir
        # (fugr/XML-DDIC + salt re-activate icin TEK dogrulama). Gerekce: `_aktivasyon_readback`.
        # Q231-b: `activated` FALSE iken de kosar — "basarisiz cagri = etkisiz cagri" varsayimi
        # canlida curudu (Q231: activated:false donen cagri FUGR/I'yi dusurmustu). Bu dalda
        # sonda YALNIZ BILGI tasir (`still_inactive`); `ok`'u ASLA True'ya cevirmez.
        akt_hedef = {"name": name, "uri": _activation_uri(name, object_type, group) or ""}
        try:
            from object_types import get_adt_type, FUGR_INCLUDE_ADT_TYPE  # type: ignore
            akt_hedef["type"] = (FUGR_INCLUDE_ADT_TYPE if _fugr_include_mi(object_type)
                                 else get_adt_type(object_type)) or ""
        except Exception:  # noqa: BLE001 — tip yoksa URI/ad eslemesi yeter
            akt_hedef["type"] = ""
        if resp.get("activated") is not True:
            akt_ok, akt_sonda, akt_kalan = _aktivasyon_readback(client, [akt_hedef])
            resp["activation_probe"] = akt_sonda
            resp["still_inactive"] = akt_kalan if akt_ok is not None else None
            if akt_ok is True:
                resp["probe_note"] = (
                    "Obje aktive-bekleyen listesinde YOK. ⚠ Bu ayirt edici DEGIL: obje "
                    "aktivasyondan once listede degilse de ayni sonuc cikar. `ok` false KALIR.")
        if resp.get("activated") is True:
            akt_ok, akt_sonda, akt_kalan = _aktivasyon_readback(client, [akt_hedef])
            resp["activation_verified"] = akt_ok
            resp["activation_probe"] = akt_sonda
            if akt_ok is False:
                # SAHTE-OK yakalandi: obje HALA aktive-bekleyen worklist'inde.
                resp["ok"] = False
                resp["activated"] = False
                resp["still_inactive"] = akt_kalan
                resp["error"] = "activation_not_executed"
                resp["message"] = (
                    "⛔ SAHTE-OK YAKALANDI: alt katman 'aktive edildi' dedi ama obje HALA "
                    "aktive-bekleyen worklist'inde (%s). Aktivasyon GERCEKLESMEDI — bu "
                    "sonuca dayanip zincirin devamina (publish / bagimli obje / test) GECME. "
                    "Ham yaniti gor: POST /sap/bc/adt/activation -> `activationExecuted`."
                    % ", ".join("%s (%s)" % (h["name"], h["type"]) for h in akt_kalan)
                )
            elif akt_ok is None:
                resp["warning"] = (
                    "Aktivasyon DOGRULANAMADI (sonda: %s) — 'aktive edildi' iddiasi bu "
                    "cagride KANITLANMADI. Kritik zincirde `adt_inactive_objects` ile elle olc."
                    % akt_sonda
                )

        # ADR 0016 REVİZE: post-write REPO SYNC (M2) KALDIRILDI — gereksiz (push edince repo
        # zaten ≈ canlı; tazelik bir sonraki edit'te pull-before-edit hook ile sağlanır).
        return resp
    except Exception as exc:
        return _err_from_exc(exc)


# ── Q278 (2026-09-13) — PUBLISH HÜKMÜ GÖVDEDEN KURULUR, HTTP KODUNDAN DEĞİL ─────────────
# Q292 (2026-09-13): hüküm TEK KAYNAĞA taşındı → `scripts/create_rap_service.py::publish_hukmu`
# (CLI `--step publish` birebir aynı kusuru taşıyordu; gerekçe + karar orada). Buradaki ad
# yalnız ince sarmalayıcıdır — modül her çağrıda okunur (fixture mutasyonu tek noktadan).
def _publish_hukmu(status_code, body: str) -> dict:
    import create_rap_service as _crs  # type: ignore
    return _crs.publish_hukmu(status_code, body)


# #455 (2026-11-29): yayın sonrası hub kaydı (IWSG/IWOM) paket + istek ölçümü. TEK KAYNAK
# `create_rap_service.hub_kaydi_olc` (gerekçe + korpus ölçümü orada); burası ince sarmalayıcı.
def _hub_kaydi_olc(adt, name: str, version: str) -> dict:
    import create_rap_service as _crs  # type: ignore
    return _crs.hub_kaydi_olc(adt, name, version)


@profil_tool()
def adt_publish_service(name: str, version: str = "0001") -> dict:
    """(Re)publish an OData V2 service binding (SRVB) — refreshes the OData $metadata.

    SRVD expose / underlying CDS değişince, yayınlanmış OData metadata'sının (entity set +
    property) yeni hâli yansıtması için SRVB republish gerekir. Bu, raw `/businessservices/
    odatav2/publishjobs` POST'unun TYPED, guardrailed muadili (raw-Bash classifier bloğunu
    önler). Sonuç doğrulaması = `GET /sap/opu/odata/sap/<NAME>/$metadata` (çağıran yapar).

    Args:
        name: Service binding (SRVB) adı, ör. ZSD001_UI_BOOKING_O2.
        version: Servis sürümü (default '0001').

    ⛔ Q278: `ok`/`published` HTTP kodundan DEĞİL gövdedeki SAP `SEVERITY`'sinden kurulur.
    `published` ÜÇ DEĞERLİDİR: True (SEVERITY=OK) · False (HTTP hata ya da SEVERITY=ERROR) ·
    None (gövde hüküm taşımıyor / tanınmayan değer ⇒ ÖLÇÜLEMEDİ, `ok` yine False).

    #455: `published` True ise hub kaydı (TADIR IWSG/IWOM + E071) salt okur ölçülür →
    `hub_kaydi.hukum` tasinabilir | uyari (yerel paket ya da istekte değil ⇒ paketten kurulan
    taşıma servisi götürmez) | olculemedi. Uyarı `ok`'u DÜŞÜRMEZ; `hub_kaydi_notice` ile görünür.
    OA2S yalnız bilgi (`hub_kaydi.bilgi`), hükme girmez. `hub_kaydi.ad_kaynagi`: IWSG/IWOM adı
    `zincir` (/IWFND/I_MED_SRH → I_MED_SRG'den okundu) · `turetildi_bos` / `turetildi_okunamadi`
    (zincir boş / okunamadı → addan türetildi) · `ad_gecersiz`.

    Returns:
        {ok, name, status_code, published, severity, sap_message, publish_probe,
         [publish_notice], [hub_kaydi, hub_kaydi_notice], body, client_log}
    """
    try:
        require_writable_tier(get_active_tier(), what="service publish")
        require_customer_namespace(name, what="service binding")
    except GuardrailViolation as gv:
        return gv.as_dict()

    client = _get_client()
    try:
        from create_rap_service import csrf, publish_xml, PUBLISH_V2  # type: ignore
        adt = getattr(client, "adt_client", None) or client
        with _capture_stdout() as out:
            tok = csrf(adt)
            r = adt.session.post(
                adt.url + PUBLISH_V2,
                params={"servicename": name, "serviceversion": version},
                headers={"X-CSRF-Token": tok, "Content-Type": "application/xml",
                         "Accept": "application/xml, application/vnd.sap.as+xml;charset=UTF-8;"
                                   "dataname=com.sap.adt.StatusMessage",
                         "sap-client": "100", "sap-language": "TR"},
                data=publish_xml(name).encode("utf-8"), verify=False, timeout=120,
            )
        govde = r.text or ""
        hukum = _publish_hukmu(r.status_code, govde)
        resp = {
            "ok": hukum["ok"],
            "name": name,
            "status_code": r.status_code,
            "published": hukum["published"],
            "severity": hukum["severity"],
            "sap_message": hukum["sap_message"],
            "publish_probe": hukum["publish_probe"],
            "body": govde[:900],
            "client_log": out.getvalue().strip(),
        }
        if hukum.get("publish_notice"):
            resp["publish_notice"] = hukum["publish_notice"]
        if hukum["published"] is True:
            with _capture_stdout() as out_hub:   # sorgu ucunun stdout sohbeti MCP stdio'yu kirletmesin
                olcum = _hub_kaydi_olc(adt, name, version)
            if out_hub.getvalue().strip():
                resp["client_log"] = (resp["client_log"] + "\n" + out_hub.getvalue().strip()).strip()
            resp["hub_kaydi"] = olcum
            if olcum.get("notice"):
                resp["hub_kaydi_notice"] = olcum["notice"]
        return resp
    except Exception as exc:
        return _err_from_exc(exc)


# =============================================================================
# adt_classrun  (gap-analysis C1 — ABAP çalıştırma kanalı)
# =============================================================================

@profil_tool()
def adt_classrun(name: str) -> dict:
    """Bir IF_OO_ADT_CLASSRUN sınıfını çalıştır (ADT classrun, F9-run muadili).

    Kod ÇALIŞTIRIR (yazma yapabilir) → ADR 0010 tier guard: yalnız DEV. RFC FM çağıran
    generator sınıfları (ekran/GUI status üretimi — C1) için.

    ⛔ PUSH+ACTIVATE SONRASI ÇIKTI BAYAT OLABİLİR — `ok: true` TEK BAŞINA KANIT DEĞİLDİR.
    MCP sunucusunun tek uzun-ömürlü ABAP oturumunda (`sap-contextid`) sınıf load'u bayat
    kalır; aktivasyon onu tazelemez (ölçüldü 2026-08-19: HTTP 200 + akla yatkın ama ESKİ
    kodun çıktısı, ikinci çağrıda da aynı). "Başarılı görünerek yanlış söyler" sınıfı.
    ✅ İkisinden BİRİ zorunlu: (1) taze oturumda koştur —
    `python -c "...; SAPClient().run_classrun('<AD>')"` (ayrı süreç, yeni logon) · (2)
    çıktıda yeni koda ÖZGÜ bir imza ara; yoksa "davranış yanlış" diye raporlama, önce
    bayatlığı ele. Dönüş tazelik ölçmez (`session_age` alanı YOK — açık infra kalemi).

    Args:
        name: Sınıf (Z*/Y* ya da projede bildirilmiş /<NS>/; if_oo_adt_classrun~main implement etmeli).

    Returns:
        {ok, class, status, output} — output = out->write konsol çıktısı.

    Ayrıntı: playbook/adt-mcp.md "`adt_classrun` — ayrıntı".
    """
    try:
        require_writable_tier(get_active_tier(), what="classrun execute")
        require_customer_namespace(name, what="class")
    except GuardrailViolation as gv:
        return gv.as_dict()

    client = _get_client()
    try:
        with _capture_stdout() as out:
            res = client.run_classrun(name)
        if isinstance(res, dict):
            res.setdefault("client_log", out.getvalue().strip())
        return res
    except Exception as exc:
        return _err_from_exc(exc)
