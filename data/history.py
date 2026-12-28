"""
data/history.py — histórico de sessões de leitura.
Cache em memória evita re-leitura do disco a cada sessão.
"""
import logging
import threading

from config import HISTORY_FILE
from data._jsonio import load_json, save_json

log = logging.getLogger(__name__)

_cache: list | None = None
_lock = threading.RLock()


def _load() -> list:
    global _cache
    with _lock:
        if _cache is None:
            raw = load_json(HISTORY_FILE, [])
            _cache = raw if isinstance(raw, list) else []
        return _cache


def _save(data: list):
    global _cache
    with _lock:
        if save_json(HISTORY_FILE, data):
            _cache = data
        else:
            log.error("Histórico não pôde ser salvo — a sessão atual pode ser perdida.")


def reload() -> None:
    """Descarta o cache em memória (ver data/library.reload)."""
    global _cache
    with _lock:
        _cache = None


def add_session(start: str, duration: str, seconds: float, book: str) -> int:
    """Adiciona uma nova sessão e retorna seu índice na lista."""
    with _lock:
        d = _load()
        d.append({"start": start, "duration": duration,
                   "seconds": seconds, "book": book})
        _save(d)
        return len(d) - 1


def update_session(index: int, start: str, duration: str, seconds: float, book: str) -> bool:
    """Atualiza uma sessão existente pelo índice. Retorna False se o índice for inválido."""
    with _lock:
        d = _load()
        if not (0 <= index < len(d)):
            return False
        d[index] = {"start": start, "duration": duration,
                    "seconds": seconds, "book": book}
        _save(d)
        return True


def all_sessions() -> list:
    with _lock:
        return list(_load())
