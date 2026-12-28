"""
core/http_cache.py — utilitários compartilhados de HTTP e cache LRU em memória.

Usado por `core/dictionary.py` e `core/translator.py` para evitar duplicação
de sessão `requests`, fallback `urllib`, headers e cache thread-safe com TTL
para resultados negativos.
"""
from __future__ import annotations

import logging
import threading
import time
from collections import OrderedDict
from typing import Any

log = logging.getLogger(__name__)

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

try:
    import requests as _requests
    HAS_REQUESTS = True
except ImportError:
    _requests = None
    HAS_REQUESTS = False


class NetworkError(Exception):
    """Falha de rede (timeout/conexão) ao consultar um backend HTTP."""


class TTLLRUCache:
    """Cache LRU thread-safe com expiração opcional (usada para resultados negativos)."""

    def __init__(self, max_size: int = 500, negative_ttl: float = 600.0):
        self.max_size = max_size
        self.negative_ttl = negative_ttl
        self._data: OrderedDict[str, tuple[Any, float | None]] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key: str) -> tuple[bool, Any]:
        """Retorna `(encontrado, valor)`. Se a entrada expirou, descarta e retorna `(False, None)`."""
        with self._lock:
            entry = self._data.get(key)
            if entry is None:
                return False, None
            value, expires_at = entry
            if expires_at is not None and time.time() >= expires_at:
                del self._data[key]
                return False, None
            self._data.move_to_end(key)
            return True, value

    def set(self, key: str, value: Any, *, ttl: float | None = None) -> None:
        """Armazena `value`. Se `value is None` e `ttl` não for informado, usa `negative_ttl`."""
        if ttl is None and value is None:
            ttl = self.negative_ttl
        expires_at = (time.time() + ttl) if ttl is not None else None
        with self._lock:
            self._data[key] = (value, expires_at)
            self._data.move_to_end(key)
            while len(self._data) > self.max_size:
                self._data.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._data.clear()


def make_session(headers: dict[str, str]):
    """Cria uma `requests.Session` configurada ou retorna `None` se `requests` não existir."""
    if not HAS_REQUESTS:
        return None
    session = _requests.Session()
    session.headers.update(headers)
    return session


def http_get(
    url: str,
    *,
    session=None,
    headers: dict[str, str] | None = None,
    timeout: float = 8.0,
    error_cls: type[Exception] = NetworkError,
) -> bytes | None:
    """Executa GET e retorna bytes em HTTP 200, ou None em outros status HTTP.
    Lança `error_cls` em falha de conexão/timeout."""
    if HAS_REQUESTS and session is not None:
        try:
            r = session.get(url, timeout=timeout)
        except (_requests.exceptions.ConnectionError, _requests.exceptions.Timeout) as e:
            log.warning("Falha de rede ao acessar %s: %s", url, e)
            raise error_cls(str(e)) from e
        except Exception as e:
            log.debug("Erro inesperado ao acessar %s: %s", url, e)
            return None
        if r.status_code == 200:
            return r.content
        log.debug("%s respondeu HTTP %d", url, r.status_code)
        return None

    import urllib.error as _urlerr
    import urllib.request as _urlreq

    try:
        req = _urlreq.Request(url, headers=headers or {"User-Agent": DEFAULT_USER_AGENT})
        with _urlreq.urlopen(req, timeout=timeout) as r:
            if r.status == 200:
                return r.read()
            log.debug("%s respondeu HTTP %d", url, r.status)
            return None
    except _urlerr.HTTPError as e:
        log.debug("%s respondeu HTTP %d", url, e.code)
        return None
    except (_urlerr.URLError, TimeoutError, OSError) as e:
        log.warning("Falha de rede ao acessar %s: %s", url, e)
        raise error_cls(str(e)) from e
    except Exception as e:
        log.debug("Erro inesperado ao acessar %s: %s", url, e)
        return None
