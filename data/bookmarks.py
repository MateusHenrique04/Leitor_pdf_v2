"""
data/bookmarks.py — marcadores simples de página (favoritos) por livro.
Persistido em BOOKMARKS_FILE usando escrita atômica e RLock.
"""
from __future__ import annotations

import logging
import threading

import config
from data._jsonio import load_json, save_json

log = logging.getLogger(__name__)

_cache: dict[str, list[int]] | None = None
_lock = threading.RLock()


def _load() -> dict[str, list[int]]:
    global _cache
    with _lock:
        if _cache is None:
            raw = load_json(config.BOOKMARKS_FILE, {})
            if isinstance(raw, dict):
                cleaned: dict[str, list[int]] = {}
                for k, v in raw.items():
                    if isinstance(k, str) and isinstance(v, list):
                        pages = sorted({int(p) for p in v if isinstance(p, int) and p >= 0})
                        if pages:
                            cleaned[k] = pages
                _cache = cleaned
            else:
                _cache = {}
        return _cache


def _save(data: dict[str, list[int]]) -> None:
    global _cache
    with _lock:
        if save_json(config.BOOKMARKS_FILE, data):
            _cache = data
        else:
            log.error("Marcadores não puderam ser salvos.")


def reload() -> None:
    global _cache
    with _lock:
        _cache = None


def for_book(path: str) -> list[int]:
    """Retorna lista ordenada de índices de página (base 0) marcados no livro."""
    if not path:
        return []
    with _lock:
        return list(_load().get(path, []))


def has_bookmark(path: str, page: int) -> bool:
    if not path or page < 0:
        return False
    with _lock:
        return page in _load().get(path, [])


def toggle(path: str, page: int) -> bool:
    """Alterna marcador na página (base 0). Retorna True se ficou marcado, False se removido."""
    if not path or page < 0:
        return False
    with _lock:
        d = {k: list(v) for k, v in _load().items()}
        pages = set(d.get(path, []))
        if page in pages:
            pages.discard(page)
            added = False
        else:
            pages.add(page)
            added = True
        if pages:
            d[path] = sorted(pages)
        else:
            d.pop(path, None)
        _save(d)
        return added


def remove_book(path: str) -> None:
    if not path:
        return
    with _lock:
        d = {k: list(v) for k, v in _load().items()}
        if path in d:
            d.pop(path, None)
            _save(d)
