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
            _cache = load_json(HISTORY_FILE, [])
        return _cache


def _save(data: list):
    global _cache
    with _lock:
        if save_json(HISTORY_FILE, data):
            _cache = data
        else:
            log.error("Histórico não pôde ser salvo — a sessão atual pode ser perdida.")


def add_session(start: str, duration: str, seconds: float, book: str):
    with _lock:
        d = _load()
        d.append({"start": start, "duration": duration,
                   "seconds": seconds, "book": book})
        _save(d)


def all_sessions() -> list:
    with _lock:
        return list(_load())
