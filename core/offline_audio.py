"""
core/offline_audio.py — pré-gera, indexa e gerencia áudio TTS de livros
salvos para leitura completamente offline.

Os arquivos são gravados em `OFFLINE_AUDIO_DIR` (`max_bytes=0`, sem descarte
automático pelo cache LRU temporário). Um `manifest.json` na própria pasta
associa cada livro às chaves SHA-256 dos seus trechos, permitindo excluir o
áudio offline de um livro específico sem apagar trechos compartilhados por
outros livros.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import threading
import time
from collections.abc import Callable
from pathlib import Path

from config import OFFLINE_AUDIO_DIR
from core import tts, tts_cache
from core.text import build_chunks
from data._jsonio import save_json

log = logging.getLogger(__name__)

_MANIFEST_NAME = "manifest.json"
_manifest_lock = threading.Lock()


def _manifest_path(cache_dir: Path) -> Path:
    return cache_dir / _MANIFEST_NAME


def _load_manifest(cache_dir: Path) -> dict[str, dict]:
    path = _manifest_path(cache_dir)
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        books = raw.get("books") if isinstance(raw, dict) else None
        if isinstance(books, dict):
            return {str(k): v for k, v in books.items() if isinstance(v, dict)}
    except Exception as e:
        log.warning("Manifesto offline inválido em %s: %s", path, e)
    return {}


def _save_manifest(cache_dir: Path, books: dict[str, dict]) -> None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = _manifest_path(cache_dir)
    if not save_json(path, {"books": books}):
        raise OSError(f"Falha ao gravar manifesto em {path}")


def _pair_size(cache_dir: Path, key: str) -> int:
    total = 0
    for suffix in (".mp3", ".json"):
        p = cache_dir / f"{key}{suffix}"
        try:
            if p.exists():
                total += p.stat().st_size
        except OSError:
            continue
    return total


def _remove_pair(cache_dir: Path, key: str) -> tuple[bool, int]:
    freed = 0
    removed = False
    for suffix in (".mp3", ".json"):
        p = cache_dir / f"{key}{suffix}"
        try:
            if p.exists():
                freed += p.stat().st_size
                p.unlink(missing_ok=True)
                removed = True
        except OSError:
            continue
    return removed, freed


def collect_book_chunks(renderer) -> list[str]:
    """Extrai todos os trechos faláveis do livro aberto, página a página."""
    chunks: list[str] = []
    for page in range(renderer.total):
        text = renderer.text_for_page(page)
        if not text:
            continue
        chunks.extend(build_chunks(text))
    return chunks


def _record_book_manifest(
    cache_dir: Path,
    book_path: str,
    book_name: str | None,
    keys: set[str],
    voice: str,
    speed_pct: int,
) -> None:
    if not book_path or not keys:
        return
    with _manifest_lock:
        books = _load_manifest(cache_dir)
        prev = books.get(book_path, {})
        prev_keys = prev.get("keys") if isinstance(prev.get("keys"), list) else []
        merged = sorted(set(prev_keys) | keys)
        books[book_path] = {
            "name": book_name or os.path.basename(book_path) or book_path,
            "keys": merged,
            "voice": voice,
            "speed_pct": speed_pct,
            "updated_at": time.time(),
        }
        try:
            _save_manifest(cache_dir, books)
        except OSError as e:
            log.warning("Não foi possível salvar manifesto offline: %s", e)


def has_offline_book(book_path: str, *, cache_dir: Path | None = None) -> bool:
    """Retorna True se o livro possui entrada registrada no manifesto offline."""
    if not book_path:
        return False
    target_dir = Path(cache_dir) if cache_dir is not None else Path(OFFLINE_AUDIO_DIR)
    with _manifest_lock:
        books = _load_manifest(target_dir)
        entry = books.get(book_path)
        return bool(entry and entry.get("keys"))


def list_offline_books(*, cache_dir: Path | None = None) -> list[dict]:
    """Lista todos os livros registrados no manifesto offline com contagem e tamanho."""
    target_dir = Path(cache_dir) if cache_dir is not None else Path(OFFLINE_AUDIO_DIR)
    with _manifest_lock:
        books = _load_manifest(target_dir)
    result: list[dict] = []
    for path, entry in books.items():
        keys = [k for k in (entry.get("keys") or []) if isinstance(k, str)]
        if not keys:
            continue
        size_bytes = sum(_pair_size(target_dir, k) for k in keys)
        result.append({
            "path": path,
            "name": entry.get("name") or os.path.basename(path) or path,
            "count": len(keys),
            "size_bytes": size_bytes,
            "voice": entry.get("voice", ""),
            "speed_pct": entry.get("speed_pct", 0),
            "updated_at": entry.get("updated_at", 0.0),
        })
    result.sort(key=lambda item: item.get("updated_at", 0.0), reverse=True)
    return result


def delete_book_offline_audio(
    book_path: str,
    *,
    cache_dir: Path | None = None,
) -> tuple[int, int]:
    """Exclui o áudio offline de um livro sem remover chaves usadas por outros livros.

    Retorna `(pares_removidos, bytes_liberados)`.
    """
    if not book_path:
        return 0, 0
    target_dir = Path(cache_dir) if cache_dir is not None else Path(OFFLINE_AUDIO_DIR)
    with _manifest_lock:
        books = _load_manifest(target_dir)
        entry = books.pop(book_path, None)
        if not entry:
            return 0, 0
        other_keys: set[str] = set()
        for other in books.values():
            other_keys.update(k for k in (other.get("keys") or []) if isinstance(k, str))
        to_remove = [
            k for k in (entry.get("keys") or [])
            if isinstance(k, str) and k not in other_keys
        ]
        try:
            _save_manifest(target_dir, books)
        except OSError as e:
            log.warning("Não foi possível atualizar manifesto offline: %s", e)

        removed = 0
        freed = 0
        with tts_cache._lock:
            for key in to_remove:
                did_remove, freed_bytes = _remove_pair(target_dir, key)
                if did_remove:
                    removed += 1
                    freed += freed_bytes
    return removed, freed


def orphan_offline_stats(*, cache_dir: Path | None = None) -> tuple[int, int]:
    """Retorna `(qtd_mp3, total_bytes)` de arquivos offline sem índice no manifesto."""
    target_dir = Path(cache_dir) if cache_dir is not None else Path(OFFLINE_AUDIO_DIR)
    if not target_dir.exists():
        return 0, 0
    with _manifest_lock:
        books = _load_manifest(target_dir)
        indexed_keys: set[str] = set()
        for entry in books.values():
            indexed_keys.update(k for k in (entry.get("keys") or []) if isinstance(k, str))
    count = 0
    total_bytes = 0
    for mp3 in target_dir.glob("*.mp3"):
        key = mp3.stem
        if key in indexed_keys:
            continue
        count += 1
        total_bytes += _pair_size(target_dir, key)
    return count, total_bytes


def clear_orphan_offline_audio(*, cache_dir: Path | None = None) -> tuple[int, int]:
    """Remove arquivos offline antigos/órfãos que não estão em nenhum manifesto."""
    target_dir = Path(cache_dir) if cache_dir is not None else Path(OFFLINE_AUDIO_DIR)
    if not target_dir.exists():
        return 0, 0
    with _manifest_lock:
        books = _load_manifest(target_dir)
        indexed_keys: set[str] = set()
        for entry in books.values():
            indexed_keys.update(k for k in (entry.get("keys") or []) if isinstance(k, str))
        with tts_cache._lock:
            orphan_keys = [mp3.stem for mp3 in target_dir.glob("*.mp3") if mp3.stem not in indexed_keys]
            removed = 0
            freed = 0
            for key in orphan_keys:
                did_remove, freed_bytes = _remove_pair(target_dir, key)
                if did_remove:
                    removed += 1
                    freed += freed_bytes
    return removed, freed


async def download_book_audio_async(
    chunks: list[str],
    voice: str,
    speed_pct: int,
    *,
    cancel_event: threading.Event | None = None,
    on_progress: Callable[[int, int, int], None] | None = None,
    concurrency: int = 3,
    cache_dir: Path | None = None,
    synth_fn: Callable | None = None,
    book_path: str | None = None,
    book_name: str | None = None,
) -> tuple[int, int, int]:
    """Baixa todos os trechos ainda não presentes em `cache_dir` (padrão:
    `OFFLINE_AUDIO_DIR`). Quando `book_path` é informado, registra as chaves
    no `manifest.json` para permitir exclusão por livro.

    Retorna `(concluídos, total, falhas)`.
    """
    target_dir = Path(cache_dir) if cache_dir is not None else Path(OFFLINE_AUDIO_DIR)
    total = len(chunks)
    if total == 0:
        return 0, 0, 0

    done = 0
    failed = 0
    saved_keys: set[str] = set()
    progress_lock = asyncio.Lock()
    queue: asyncio.Queue[str] = asyncio.Queue()
    for c in chunks:
        queue.put_nowait(c)

    async def _report():
        if on_progress is not None:
            on_progress(done, total, failed)

    async def _worker():
        nonlocal done, failed
        while True:
            if cancel_event is not None and cancel_event.is_set():
                return
            try:
                text = queue.get_nowait()
            except asyncio.QueueEmpty:
                return
            try:
                key = tts_cache.cache_key(text, voice, speed_pct)
                if await asyncio.to_thread(
                    tts_cache.has_cached, text, voice, speed_pct, cache_dir=target_dir
                ):
                    async with progress_lock:
                        saved_keys.add(key)
                        done += 1
                        await _report()
                    continue
                if cancel_event is not None and cancel_event.is_set():
                    return
                try:
                    if synth_fn is not None:
                        audio, timings = await synth_fn(text, voice, speed_pct)
                    else:
                        # Evita duplicar 100% do áudio no cache LRU temporário:
                        # o destino oficial aqui é `OFFLINE_AUDIO_DIR`.
                        audio, timings = await tts.speak(
                            text, voice, speed_pct, write_cache=False
                        )
                except Exception as e:
                    log.warning("Offline TTS falhou num trecho: %s", e)
                    audio, timings = b"", []
                if audio:
                    await asyncio.to_thread(
                        tts_cache.put,
                        text,
                        voice,
                        speed_pct,
                        audio,
                        timings,
                        cache_dir=target_dir,
                        max_bytes=0,    # sem descarte LRU para livros offline
                        max_age_days=0, # sem expiração automática por idade
                    )
                    async with progress_lock:
                        saved_keys.add(key)
                else:
                    async with progress_lock:
                        failed += 1
                async with progress_lock:
                    done += 1
                    await _report()
            finally:
                queue.task_done()

    worker_count = min(max(1, concurrency), total)
    await asyncio.gather(*(_worker() for _ in range(worker_count)))
    if book_path and saved_keys:
        await asyncio.to_thread(_record_book_manifest, target_dir, book_path, book_name, saved_keys, voice, speed_pct)
    return done, total, failed


def download_book_audio(
    chunks: list[str],
    voice: str,
    speed_pct: int,
    *,
    cancel_event: threading.Event | None = None,
    on_progress: Callable[[int, int, int], None] | None = None,
    concurrency: int = 3,
    cache_dir: Path | None = None,
    synth_fn: Callable | None = None,
    book_path: str | None = None,
    book_name: str | None = None,
) -> tuple[int, int, int]:
    """Versão síncrona (para rodar em thread de fundo)."""
    return asyncio.run(
        download_book_audio_async(
            chunks,
            voice,
            speed_pct,
            cancel_event=cancel_event,
            on_progress=on_progress,
            concurrency=concurrency,
            cache_dir=cache_dir,
            synth_fn=synth_fn,
            book_path=book_path,
            book_name=book_name,
        )
    )
