"""
core/offline_audio.py — pré-gera e salva em disco todo o áudio TTS de um livro
para leitura completamente offline.

Os arquivos são gravados em `OFFLINE_AUDIO_DIR` (`max_bytes=0`, sem descarte
automático pelo cache LRU temporário). Se o download for cancelado ou cair a
internet, rodar novamente pula todos os trechos que já foram baixados.
"""
from __future__ import annotations

import asyncio
import logging
import threading
from collections.abc import Callable
from pathlib import Path

from config import OFFLINE_AUDIO_DIR
from core import tts, tts_cache
from core.text import build_chunks

log = logging.getLogger(__name__)


def collect_book_chunks(renderer) -> list[str]:
    """Extrai todos os trechos faláveis do livro aberto, página a página."""
    chunks: list[str] = []
    for page in range(renderer.total):
        text = renderer.text_for_page(page)
        if not text:
            continue
        chunks.extend(build_chunks(text))
    return chunks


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
) -> tuple[int, int, int]:
    """Baixa todos os trechos ainda não presentes em `cache_dir` (padrão:
    `OFFLINE_AUDIO_DIR`).

    Retorna `(concluídos, total, falhas)`.
    """
    target_dir = Path(cache_dir) if cache_dir is not None else Path(OFFLINE_AUDIO_DIR)
    total = len(chunks)
    if total == 0:
        return 0, 0, 0

    speak_impl = synth_fn if synth_fn is not None else tts.speak
    sem = asyncio.Semaphore(max(1, concurrency))
    done = 0
    failed = 0
    progress_lock = asyncio.Lock()

    async def _report():
        if on_progress is not None:
            on_progress(done, total, failed)

    async def _fetch_one(text: str):
        nonlocal done, failed
        if cancel_event is not None and cancel_event.is_set():
            return
        if tts_cache.has_cached(text, voice, speed_pct, cache_dir=target_dir):
            async with progress_lock:
                done += 1
                await _report()
            return
        async with sem:
            if cancel_event is not None and cancel_event.is_set():
                return
            try:
                audio, timings = await speak_impl(text, voice, speed_pct)
            except Exception as e:
                log.warning("Offline TTS falhou num trecho: %s", e)
                audio, timings = b"", []
            if audio:
                tts_cache.put(
                    text,
                    voice,
                    speed_pct,
                    audio,
                    timings,
                    cache_dir=target_dir,
                    max_bytes=0,  # sem descarte LRU para livros offline
                )
            else:
                failed += 1
            async with progress_lock:
                done += 1
                await _report()

    await asyncio.gather(*(_fetch_one(c) for c in chunks))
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
        )
    )
