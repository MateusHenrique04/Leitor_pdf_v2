"""
data/library.py — lê e escreve library.json.
Toda persistência de livros passa por aqui.
Cache em memória evita I/O redundante a cada operação.
"""
import logging
import threading
import time

from config import LIBRARY_FILE
from data._jsonio import load_json, save_json

log = logging.getLogger(__name__)

_cache: dict | None = None
_lock = threading.RLock()


def _load() -> dict:
    global _cache
    with _lock:
        if _cache is None:
            raw = load_json(LIBRARY_FILE, {})
            _cache = raw if isinstance(raw, dict) else {}
        return _cache


def _save(data: dict):
    global _cache
    with _lock:
        if save_json(LIBRARY_FILE, data):
            _cache = data
        else:
            log.error("Biblioteca não pôde ser salva — alterações desta sessão podem ser perdidas.")


def reload() -> None:
    """Descarta o cache em memória; a próxima leitura vem do disco.
    Necessário depois de restaurar um backup — senão o cache antigo seria
    gravado por cima do arquivo restaurado na próxima alteração."""
    global _cache
    with _lock:
        _cache = None


def all_books() -> dict:
    with _lock:
        return dict(_load())


def add(path: str):
    with _lock:
        d = _load()
        d.setdefault(path, {"last_page": 0})
        _save(d)


def remove(path: str):
    with _lock:
        d = _load()
        d.pop(path, None)
        _save(d)


def get(path: str) -> dict:
    with _lock:
        item = _load().get(path, {})
        return dict(item) if isinstance(item, dict) else {}


def save_position(path: str, page: int, chunk_idx: int = 0):
    with _lock:
        d = _load()
        if path in d:
            d[path]["last_page"] = page
            d[path]["last_chunk_idx"] = chunk_idx
            d[path]["updated_at"] = int(time.time() * 1000)
            _save(d)


def save_total(path: str, total: int):
    with _lock:
        d = _load()
        if path in d:
            d[path]["total_pages"] = total
            _save(d)


def mark_finished(path: str, finished: bool):
    with _lock:
        d = _load()
        if path in d:
            d[path]["finished"] = finished
            _save(d)


def is_finished(path: str) -> bool:
    with _lock:
        return _load().get(path, {}).get("finished", False)


def set_sync_ts(path: str, server_ts: int):
    """Guarda o `updatedAt` do SERVIDOR mais recente já visto para o livro.
    A sincronização compara carimbos do servidor entre si, nunca com o
    relógio do PC (que pode estar adiantado ou atrasado)."""
    with _lock:
        d = _load()
        if path in d and int(server_ts) > int(d[path].get("sync_ts") or 0):
            d[path]["sync_ts"] = int(server_ts)
            _save(d)


def set_shelf(path: str, shelf: str):
    """Define ou remove (`""`) a estante de um livro.
    Reaproveita a grafia de uma estante já existente quando diferir só por caixa."""
    name = (shelf or "").strip()
    with _lock:
        d = _load()
        if path in d:
            if name:
                key = name.casefold()
                existing = next(
                    (
                        str(meta.get("shelf")).strip()
                        for meta in d.values()
                        if isinstance(meta, dict)
                        and str(meta.get("shelf") or "").strip().casefold() == key
                    ),
                    None,
                )
                d[path]["shelf"] = existing or name
            else:
                d[path].pop("shelf", None)
            _save(d)


def get_shelf(path: str) -> str:
    with _lock:
        return str(_load().get(path, {}).get("shelf") or "")


def all_shelves() -> list[str]:
    """Lista ordenada de estantes existentes (sem duplicatas nem vazias)."""
    with _lock:
        shelves = {
            str(meta.get("shelf")).strip()
            for meta in _load().values()
            if isinstance(meta, dict) and str(meta.get("shelf") or "").strip()
        }
        return sorted(shelves, key=str.casefold)


def set_custom_title(path: str, title: str) -> None:
    """Define ou limpa (`""`) um título personalizado para exibição na biblioteca."""
    clean = (title or "").strip()
    with _lock:
        d = _load()
        if path in d:
            if clean:
                d[path]["custom_title"] = clean
            else:
                d[path].pop("custom_title", None)
            _save(d)
