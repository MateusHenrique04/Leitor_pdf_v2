"""
core/translator.py
------------------
Traduz palavras e trechos de texto online (padrão: auto → PT-BR).

Backends (em ordem):
  1. Google Translate endpoint público (translate.googleapis.com)
     — suporta detecção automática de idioma (`sl=auto`) e frases longas.
  2. MyMemory API (api.mymemory.translated.net)
     — fallback gratuito quando o primeiro backend falha.

Dependências: requests (já em requirements.txt), com fallback para urllib.
"""

from __future__ import annotations

import json
import logging
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import OrderedDict

log = logging.getLogger(__name__)

try:
    import requests as _requests
    _SESSION = _requests.Session()
    _SESSION.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json,text/plain,*/*",
    })
    _HAS_REQUESTS = True
except ImportError:
    _HAS_REQUESTS = False

_UA_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json,text/plain,*/*",
}

_trans_cache: OrderedDict[str, tuple[dict | None, float | None]] = OrderedDict()
_cache_lock = threading.Lock()
_NEG_CACHE_TTL = 600.0   # 10 minutos
_CACHE_MAX_SIZE = 500
_MAX_TEXT_LEN = 1800

_LANG_LABELS = {
    "pt-BR": "PT-BR",
    "pt": "PT-BR",
    "en": "EN",
    "es": "ES",
    "fr": "FR",
    "de": "DE",
    "it": "IT",
    "ja": "JA",
    "zh": "ZH",
    "zh-CN": "ZH",
    "ru": "RU",
    "auto": "AUTO",
}


class TranslatorNetworkError(Exception):
    """Falha de rede (timeout/conexão) ao consultar um backend de tradução."""


# ──────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────

def clean_text(text: str) -> str:
    """Normaliza espaços e quebras de linha preservando pontuação."""
    return re.sub(r"\s+", " ", (text or "")).strip()


def lang_label(code: str | None) -> str:
    if not code:
        return "AUTO"
    return _LANG_LABELS.get(code, code.upper())


def _api_lang(code: str | None, default: str = "auto") -> str:
    if not code:
        return default
    c = code.strip()
    if c.lower() in ("pt-br", "pt_br"):
        return "pt"
    return c.lower()


def _get(url: str) -> bytes | None:
    """GET com User-Agent de browser. Lança TranslatorNetworkError em erro de rede."""
    if _HAS_REQUESTS:
        try:
            r = _SESSION.get(url, timeout=8)
        except (_requests.exceptions.ConnectionError, _requests.exceptions.Timeout) as e:
            log.warning("Falha de rede ao acessar %s: %s", url, e)
            raise TranslatorNetworkError(str(e)) from e
        except Exception as e:
            log.debug("Erro inesperado ao acessar %s: %s", url, e)
            return None
        if r.status_code == 200:
            return r.content
        log.debug("%s respondeu HTTP %d", url, r.status_code)
        return None
    try:
        req = urllib.request.Request(url, headers=_UA_HEADERS)
        with urllib.request.urlopen(req, timeout=8) as r:
            if r.status == 200:
                return r.read()
            log.debug("%s respondeu HTTP %d", url, r.status)
            return None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        log.warning("Falha de rede ao acessar %s: %s", url, e)
        raise TranslatorNetworkError(str(e)) from e
    except Exception as e:
        log.debug("Erro inesperado ao acessar %s: %s", url, e)
        return None


# ──────────────────────────────────────────────────────────────────
# Backends
# ──────────────────────────────────────────────────────────────────

def _translate_google(text: str, source_lang: str, target_lang: str) -> dict | None:
    """Endpoint público do Google Translate (sem chave de API)."""
    sl = _api_lang(source_lang, "auto")
    tl = _api_lang(target_lang, "pt")
    params = urllib.parse.urlencode({
        "client": "gtx",
        "sl": sl,
        "tl": tl,
        "dt": "t",
        "q": text,
    })
    raw = _get(f"https://translate.googleapis.com/translate_a/single?{params}")
    if not raw:
        return None
    try:
        data = json.loads(raw.decode("utf-8", errors="replace"))
    except Exception as e:
        log.warning("Falha ao parsear JSON do Google Translate: %s", e)
        return None
    if not isinstance(data, list) or not data or not isinstance(data[0], list):
        return None

    parts = [
        seg[0] for seg in data[0]
        if isinstance(seg, list) and seg and isinstance(seg[0], str)
    ]
    translated = "".join(parts).strip()
    if not translated:
        return None

    detected = data[2] if len(data) > 2 and isinstance(data[2], str) else sl
    if detected == "pt":
        detected = "pt-BR"

    return {
        "text": text,
        "translation": translated,
        "source_lang": detected,
        "target_lang": target_lang,
        "source": "google",
    }


def _translate_mymemory(text: str, source_lang: str, target_lang: str) -> dict | None:
    """Fallback gratuito via MyMemory API."""
    sl = _api_lang(source_lang, "en")
    if sl == "auto":
        sl = "en"
    tl = "pt-BR" if target_lang.lower().startswith("pt") else _api_lang(target_lang, "pt-BR")
    if sl == tl.split("-")[0]:
        # MyMemory rejeita pares iguais (ex.: pt|pt-BR).
        return None
    params = urllib.parse.urlencode({
        "q": text[:500],
        "langpair": f"{sl}|{tl}",
    })
    raw = _get(f"https://api.mymemory.translated.net/get?{params}")
    if not raw:
        return None
    try:
        data = json.loads(raw.decode("utf-8", errors="replace"))
    except Exception as e:
        log.warning("Falha ao parsear JSON do MyMemory: %s", e)
        return None

    resp = data.get("responseData") if isinstance(data, dict) else None
    translated = (resp.get("translatedText") or "").strip() if isinstance(resp, dict) else ""
    if not translated:
        return None

    return {
        "text": text,
        "translation": translated,
        "source_lang": "pt-BR" if sl == "pt" else sl,
        "target_lang": target_lang,
        "source": "mymemory",
    }


# ──────────────────────────────────────────────────────────────────
# API pública
# ──────────────────────────────────────────────────────────────────

def _try(fn, *args) -> tuple[dict | None, bool]:
    try:
        return fn(*args), False
    except TranslatorNetworkError:
        return None, True


def translate(
    text: str,
    target_lang: str = "pt-BR",
    source_lang: str | None = None,
) -> dict | None:
    """
    Traduz uma palavra ou trecho de texto para `target_lang` (padrão: 'pt-BR').

    Retorna dict com:
        text        : str
        translation : str
        source_lang : str
        target_lang : str
        source      : str   ('google' | 'mymemory')
    Retorna {"_network_error": True} se todos os backends falharam por rede
    (não fica em cache).
    Retorna None se não houver texto válido ou tradução disponível.
    """
    cleaned = clean_text(text)
    if not cleaned:
        return None
    if len(cleaned) > _MAX_TEXT_LEN:
        cleaned = cleaned[:_MAX_TEXT_LEN].rsplit(" ", 1)[0] or cleaned[:_MAX_TEXT_LEN]

    sl = source_lang or "auto"
    cache_key = f"{sl}:{target_lang}:{cleaned.lower()}"
    with _cache_lock:
        cached = _trans_cache.get(cache_key)
        if cached is not None:
            value, expires_at = cached
            if expires_at is None or time.time() < expires_at:
                _trans_cache.move_to_end(cache_key)
                return value
            del _trans_cache[cache_key]

    network_errors = 0
    attempts = 0

    def attempt(fn, *args):
        nonlocal network_errors, attempts
        attempts += 1
        result, had_error = _try(fn, *args)
        if had_error:
            network_errors += 1
        return result

    result = attempt(_translate_google, cleaned, sl, target_lang)
    if not result:
        result = attempt(_translate_mymemory, cleaned, sl, target_lang)

    if result is None and attempts > 0 and network_errors == attempts:
        log.info("Todos os backends de tradução falharam por rede.")
        return {"_network_error": True}

    expires_at = (time.time() + _NEG_CACHE_TTL) if result is None else None
    with _cache_lock:
        _trans_cache[cache_key] = (result, expires_at)
        _trans_cache.move_to_end(cache_key)
        while len(_trans_cache) > _CACHE_MAX_SIZE:
            _trans_cache.popitem(last=False)
    return result
