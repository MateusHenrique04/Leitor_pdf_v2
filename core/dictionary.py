"""
core/dictionary.py
------------------
Busca definições de palavras.

  PT-BR : dicio.com.br  (scraping com requests+bs4 — cobertura excelente)
          Wiktionary PT (fallback via MediaWiki Action API com User-Agent próprio)
  EN    : Free Dictionary API (api.dictionaryapi.dev)
          freedictionaryapi.com (fallback)
  ES    : freedictionaryapi.com (fallback: api.dictionaryapi.dev)
  DE    : freedictionaryapi.com (preservando capitalização de substantivos)

Dependências: requests, beautifulsoup4 (ambas em requirements.txt).
"""

import html as html_mod
import json
import logging
import re
import unicodedata
import urllib.parse

from core.http_cache import (
    DEFAULT_USER_AGENT,
    NetworkError,
    TTLLRUCache,
    http_get,
    make_session,
)

log = logging.getLogger(__name__)

_UA_HEADERS = {
    "User-Agent": DEFAULT_USER_AGENT,
    "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.5",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}
_SESSION = make_session(_UA_HEADERS)

# Wikimedia bloqueia/limita (429/501) requisições REST com User-Agent de browser
# genérico; a Action API aceita um User-Agent identificando o aplicativo.
_WIKI_UA_HEADERS = {
    "User-Agent": "LeitorPDF/2.0 (desktop PDF reader; python-requests)",
    "Accept": "application/json",
}
_WIKI_SESSION = make_session(_WIKI_UA_HEADERS)

try:
    from bs4 import BeautifulSoup
    _HAS_BS4 = True
except ImportError:
    _HAS_BS4 = False

# Cache de definições já buscadas: chave → (valor, expira_em | None).
_NEG_CACHE_TTL = 600.0   # 10 minutos
_CACHE_MAX_SIZE = 500
_cache = TTLLRUCache(max_size=_CACHE_MAX_SIZE, negative_ttl=_NEG_CACHE_TTL)
_dict_cache = _cache._data


class DictionaryNetworkError(NetworkError):
    """Falha de rede (timeout/conexão) ao consultar um backend de dicionário —
    distinto de "palavra não encontrada", para a UI poder diferenciar as duas
    mensagens (ver core.dictionary.lookup)."""


# ──────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────

def _clean_word(word: str) -> str:
    return re.sub(r"[^\w\-']", "", word).strip().lower()


def _clean_word_keep_case(word: str) -> str:
    return re.sub(r"[^\w\-']", "", word).strip()


def _strip_html(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text)
    return html_mod.unescape(text).strip()


def _normalize_slug(word: str) -> str:
    """Converte para slug do dicio: minúsculas, sem acento, só letras e hífen."""
    nfkd = unicodedata.normalize("NFKD", word.lower())
    ascii_word = "".join(c for c in nfkd if not unicodedata.combining(c))
    return re.sub(r"[^a-z\-]", "", ascii_word)


def _get(url: str, *, session=None, headers: dict | None = None) -> bytes | None:
    """GET com User-Agent via helper compartilhado."""
    return http_get(
        url,
        session=session or _SESSION,
        headers=headers or _UA_HEADERS,
        timeout=6.0,
        error_cls=DictionaryNetworkError,
    )


# ──────────────────────────────────────────────────────────────────
# Backends
# ──────────────────────────────────────────────────────────────────

def _lookup_dicio(word: str) -> dict | None:
    """
    Scraping do dicio.com.br.
    Melhor cobertura para PT-BR: arcaísmos, gírias, termos literários.
    Requer: requests + beautifulsoup4
    """
    if not _HAS_BS4:
        return None

    slug = _normalize_slug(word)
    if not slug:
        return None

    raw = _get(f"https://www.dicio.com.br/{slug}/")
    if not raw:
        return None

    try:
        soup = BeautifulSoup(raw.decode("utf-8", errors="replace"), "html.parser")
    except Exception as e:
        log.warning("Falha ao parsear HTML do dicio.com.br para %r: %s", word, e)
        return None

    # Página "não encontrada" tem elemento específico
    if soup.find("p", class_="found") or soup.find("div", id="word-not-found"):
        return None

    meanings: list[dict] = []

    for p in soup.find_all("p", class_="significado"):
        # Classe gramatical fica em <span class="cl">
        cl_tag = p.find("span", class_="cl")
        pos = cl_tag.get_text(strip=True) if cl_tag else ""
        if cl_tag:
            cl_tag.decompose()

        # Remove <span class="tag"> (ex: [Figurado])
        for tag in p.find_all("span", class_="tag"):
            tag.decompose()

        raw_text = p.get_text(separator=" ").strip()
        raw_text = re.sub(r"\s{2,}", "  ", raw_text)

        # Separa definições numeradas (1. 2. ...) ou por duplo espaço
        parts = re.split(r"\s*\d+\.\s+", raw_text)
        if len(parts) == 1:
            parts = raw_text.split("  ")

        defs = [d.strip().rstrip(".").strip() for d in parts if len(d.strip()) > 5]

        if defs:
            meanings.append({"part_of_speech": pos, "definitions": defs[:4]})

    if not meanings:
        return None

    return {
        "word":     word,
        "phonetic": None,
        "lang":     "pt-BR",
        "source":   "dicio.com.br",
        "meanings": meanings,
    }


_WIKI_SKIP_HEADINGS = {
    "etimologia", "pronúncia", "pronuncia", "referências", "referencias",
    "veja também", "veja tambem", "tradução", "traducao", "traduções",
    "verbetes derivados", "anagramas", "sinônimos", "sinonimos",
    "antônimos", "antonimos", "expressões", "expressoes",
    "ligações externas", "ligacoes externas", "ver também", "ver tambem",
    "galeria", "nota", "notas", "flexão", "flexao", "conjugação",
    "conjugacao", "declinação", "declinacao",
}


def _parse_wiktionary_pt_extract(extract: str) -> list[dict]:
    """Extrai classes gramaticais e definições do texto puro do Wiktionary PT."""
    if not extract:
        return []

    # Prioriza a seção '= Português =' quando presente.
    m_pt = re.search(r"(?m)^=\s*Português\s*=\s*$", extract)
    if m_pt:
        rest = extract[m_pt.end():]
        m_next = re.search(r"(?m)^=\s*[^=\n]+=\s*$", rest)
        section = rest[:m_next.start()] if m_next else rest
    else:
        section = extract

    meanings: list[dict] = []
    parts = re.split(r"(?m)^==\s*([^=\n]+?)\s*==\s*$", section)
    # parts = [preamble, heading1, body1, heading2, body2, ...]
    for i in range(1, len(parts) - 1, 2):
        pos = parts[i].strip()
        if not pos or pos.lower() in _WIKI_SKIP_HEADINGS:
            continue
        body = parts[i + 1]
        # Interrompe em subseções como '=== Verbetes derivados ==='
        body = re.split(r"(?m)^===", body, maxsplit=1)[0]
        defs: list[str] = []
        for raw_line in body.splitlines():
            line = raw_line.strip()
            if not line or len(line) < 6:
                continue
            low = line.lower()
            # Pula cabeçalhos de divisão silábica/gênero/datação e transcrições
            if (
                low.startswith(("afi:", "x-sampa:", "http"))
                or "datação:" in low
                or re.match(r"^\d{4},", line)
                or re.match(r"^[^\s,]+\.[^\s,]+,", line)
            ):
                continue
            defs.append(line)
            if len(defs) >= 3:
                break
        if defs:
            meanings.append({"part_of_speech": pos, "definitions": defs})
    return meanings


def _lookup_wiktionary_pt(word: str) -> dict | None:
    """Wiktionary PT via MediaWiki Action API — fallback quando dicio não encontra."""
    params = urllib.parse.urlencode({
        "action": "query",
        "titles": word,
        "prop": "extracts",
        "explaintext": "1",
        "format": "json",
    })
    url = f"https://pt.wiktionary.org/w/api.php?{params}"

    raw = _get(url, session=_WIKI_SESSION, headers=_WIKI_UA_HEADERS)
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except Exception as e:
        log.warning("Falha ao parsear JSON do Wiktionary para %r: %s", word, e)
        return None

    pages = (data.get("query") or {}).get("pages") or {}
    extract = ""
    for pid, page in pages.items():
        if str(pid) == "-1" or not isinstance(page, dict):
            continue
        extract = page.get("extract") or ""
        if extract:
            break

    meanings = _parse_wiktionary_pt_extract(extract)
    if not meanings:
        return None

    return {
        "word":     word,
        "phonetic": None,
        "lang":     "pt-BR",
        "source":   "wiktionary",
        "meanings": meanings,
    }


def _lookup_freedictionaryapi(word: str, lang: str) -> dict | None:
    """freedictionaryapi.com — suporte confiável para ES, DE (e fallback EN/PT)."""
    url = f"https://freedictionaryapi.com/api/v1/entries/{lang}/{urllib.parse.quote(word, safe='')}"

    raw = _get(url)
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except Exception as e:
        log.warning("Falha ao parsear JSON do freedictionaryapi (%s) para %r: %s", lang, word, e)
        return None
    if not isinstance(data, dict):
        return None

    entries = data.get("entries")
    if not isinstance(entries, list) or not entries:
        return None

    phonetic = ""
    meanings: list[dict] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        if not phonetic:
            for p in entry.get("pronunciations") or []:
                if isinstance(p, dict) and p.get("text"):
                    phonetic = p["text"]
                    break
        pos = entry.get("partOfSpeech") or ""
        defs = [
            s["definition"].strip()
            for s in (entry.get("senses") or [])[:3]
            if isinstance(s, dict) and isinstance(s.get("definition"), str) and s["definition"].strip()
        ]
        if defs:
            meanings.append({"part_of_speech": pos, "definitions": defs})

    if not meanings:
        return None

    return {
        "word":     data.get("word") or word,
        "phonetic": phonetic or None,
        "lang":     lang,
        "source":   "freedictionaryapi",
        "meanings": meanings,
    }


def _lookup_free_dict(word: str, lang: str) -> dict | None:
    """Free Dictionary API — EN e ES."""
    url = f"https://api.dictionaryapi.dev/api/v2/entries/{lang}/{urllib.parse.quote(word, safe='')}"

    raw = _get(url)
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except Exception as e:
        log.warning("Falha ao parsear JSON do Free Dictionary (%s) para %r: %s", lang, word, e)
        return None
    if not isinstance(data, list) or not data:
        return None

    entry = data[0]
    if not isinstance(entry, dict):
        return None
    phonetic = entry.get("phonetic") or ""
    if not phonetic:
        for p in entry.get("phonetics", []) or []:
            if isinstance(p, dict) and p.get("text"):
                phonetic = p["text"]
                break

    meanings = []
    for m in entry.get("meanings", []) or []:
        if not isinstance(m, dict):
            continue
        pos  = m.get("partOfSpeech", "")
        defs = [
            d["definition"]
            for d in (m.get("definitions", []) or [])[:3]
            if isinstance(d, dict) and d.get("definition")
        ]
        if defs:
            meanings.append({"part_of_speech": pos, "definitions": defs})

    if not meanings:
        return None

    return {
        "word":     entry.get("word", word),
        "phonetic": phonetic or None,
        "lang":     lang,
        "source":   "freedictionary",
        "meanings": meanings,
    }


# ──────────────────────────────────────────────────────────────────
# API pública
# ──────────────────────────────────────────────────────────────────

def _try(fn, *args) -> tuple[dict | None, bool]:
    """Executa `fn(*args)`, retorna (resultado, teve_erro_de_rede)."""
    try:
        return fn(*args), False
    except DictionaryNetworkError:
        return None, True


def lookup(word: str, detected_lang: str | None = None) -> dict | None:
    """
    Busca a definição de uma palavra.

    Cadeia PT-BR : dicio.com.br → Wiktionary PT → Free Dictionary EN → ES
    EN direto    : Free Dictionary EN → freedictionaryapi EN
    ES direto    : freedictionaryapi ES → Free Dictionary ES
    DE direto    : freedictionaryapi DE (preservando capitalização de substantivos)

    Retorna dict com:
        word        : str
        phonetic    : str | None
        lang        : str
        source      : str   ('dicio.com.br' | 'wiktionary' | 'freedictionary' | 'freedictionaryapi')
        meanings    : list[{part_of_speech, definitions: list[str]}]
    Retorna {"_network_error": True} se TODOS os backends tentados
    falharam por problema de rede (permite a UI mostrar "sem internet"
    em vez de "palavra não encontrada" — e não fica em cache, para que
    uma nova tentativa funcione assim que a conexão voltar).
    Retorna None se nenhum backend encontrou a palavra.
    """
    raw_clean = _clean_word_keep_case(word)
    clean = raw_clean.lower()
    if not clean or len(clean) < 2:
        return None

    cache_key = f"{clean}:{detected_lang}"
    found, cached_value = _cache.get(cache_key)
    if found:
        return cached_value

    network_errors = 0
    attempts = 0

    def attempt(fn, *args):
        nonlocal network_errors, attempts
        attempts += 1
        result, had_error = _try(fn, *args)
        if had_error:
            network_errors += 1
        return result

    if detected_lang == "en":
        result = attempt(_lookup_free_dict, clean, "en")
        if not result:
            result = attempt(_lookup_freedictionaryapi, clean, "en")
    elif detected_lang == "es":
        result = attempt(_lookup_freedictionaryapi, clean, "es")
        if not result:
            result = attempt(_lookup_free_dict, clean, "es")
    elif detected_lang == "de":
        # Em alemão substantivos são capitalizados (ex.: "Haus" vs "haus").
        candidates = []
        for cand in (raw_clean, clean.capitalize(), clean):
            if cand and cand not in candidates:
                candidates.append(cand)
        result = None
        for cand in candidates:
            result = attempt(_lookup_freedictionaryapi, cand, "de")
            if result:
                break
    else:
        # PT-BR: dicio → wiktionary → en fallback → es fallback
        result = attempt(_lookup_dicio, clean)
        if not result:
            result = attempt(_lookup_wiktionary_pt, clean)
        if not result:
            result = attempt(_lookup_free_dict, clean, "en")
        if not result:
            result = attempt(_lookup_free_dict, clean, "es")

    if result is None and attempts > 0 and network_errors == attempts:
        log.info("Todos os backends de dicionário falharam por rede para %r.", clean)
        return {"_network_error": True}   # não cacheia — permite nova tentativa

    _cache.max_size = _CACHE_MAX_SIZE
    _cache.negative_ttl = _NEG_CACHE_TTL
    _cache.set(cache_key, result)
    return result


def detect_lang(text: str) -> str | None:
    """Detecta idioma do texto. Retorna 'pt-BR', 'en', 'es', 'de' ou None."""
    try:
        from langdetect import detect
        code = detect(text)
        return {"pt": "pt-BR", "en": "en", "es": "es", "de": "de"}.get(code)
    except Exception as e:
        log.debug("Detecção de idioma falhou (ignorado): %s", e)
        return None
