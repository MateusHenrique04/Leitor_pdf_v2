"""
core/tts_cache.py — cache LRU em disco para áudio TTS (MP3 + word-timings).

Chave: SHA-256 de `(texto, voz, velocidade)`.
Quando o usuário volta uma frase ou relê uma página, o áudio sai direto do
disco — instantâneo, sem gastar rede e utilizável offline.

Para não crescer indefinidamente, o cache aplica um limite de bytes
(`TTS_CACHE_MAX_BYTES`), removendo os arquivos menos acessados recentemente.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
import time
from pathlib import Path

from config import OFFLINE_AUDIO_DIR, TTS_CACHE_DIR, TTS_CACHE_MAX_BYTES

log = logging.getLogger(__name__)

_lock = threading.Lock()


def cache_key(text: str, voice: str, speed_pct: int) -> str:
    payload = f"{voice}\0{speed_pct:+d}\0{text.strip()}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _paths(key: str, cache_dir: Path | None = None) -> tuple[Path, Path]:
    base = Path(cache_dir) if cache_dir is not None else Path(TTS_CACHE_DIR)
    return base / f"{key}.mp3", base / f"{key}.json"


def has_cached(
    text: str,
    voice: str,
    speed_pct: int,
    *,
    cache_dir: Path | None = None,
) -> bool:
    """Retorna True se o par (.mp3, .json) já existe no diretório indicado
    (ou em OFFLINE_AUDIO_DIR quando `cache_dir` é None)."""
    key = cache_key(text, voice, speed_pct)
    target_dirs = [Path(cache_dir)] if cache_dir is not None else [Path(OFFLINE_AUDIO_DIR), Path(TTS_CACHE_DIR)]
    with _lock:
        for base in target_dirs:
            mp3_path, meta_path = _paths(key, base)
            if mp3_path.exists() and meta_path.exists():
                return True
    return False


def get(
    text: str,
    voice: str,
    speed_pct: int,
    *,
    cache_dir: Path | None = None,
) -> tuple[bytes, list[dict]] | None:
    """Retorna `(audio_bytes, timings)` em cache ou `None`.
    Quando `cache_dir` não é informado, procura primeiro em
    `OFFLINE_AUDIO_DIR` (livros baixados para offline, sem descarte LRU)
    e depois em `TTS_CACHE_DIR`."""
    key = cache_key(text, voice, speed_pct)
    target_dirs = [Path(cache_dir)] if cache_dir is not None else [Path(OFFLINE_AUDIO_DIR), Path(TTS_CACHE_DIR)]
    with _lock:
        for base in target_dirs:
            mp3_path, meta_path = _paths(key, base)
            if not (mp3_path.exists() and meta_path.exists()):
                continue
            try:
                audio = mp3_path.read_bytes()
                timings = json.loads(meta_path.read_text(encoding="utf-8"))
                if not audio or not isinstance(timings, list):
                    continue
                now = time.time()
                os.utime(mp3_path, (now, now))
                os.utime(meta_path, (now, now))
                return audio, timings
            except Exception as e:
                log.debug("Cache TTS inválido para %s: %s", key[:10], e)
                continue
    return None


def put(
    text: str,
    voice: str,
    speed_pct: int,
    audio: bytes,
    timings: list[dict],
    *,
    cache_dir: Path | None = None,
    max_bytes: int | None = None,
) -> None:
    """Salva áudio e timings no cache e aplica o limite de tamanho."""
    if not audio:
        return
    base = Path(cache_dir) if cache_dir is not None else Path(TTS_CACHE_DIR)
    limit = TTS_CACHE_MAX_BYTES if max_bytes is None else max_bytes
    key = cache_key(text, voice, speed_pct)
    mp3_path, meta_path = _paths(key, base)
    with _lock:
        try:
            base.mkdir(parents=True, exist_ok=True)
            mp3_tmp = mp3_path.with_suffix(".mp3.tmp")
            meta_tmp = meta_path.with_suffix(".json.tmp")
            mp3_tmp.write_bytes(audio)
            meta_tmp.write_text(json.dumps(timings, ensure_ascii=False), encoding="utf-8")
            mp3_tmp.replace(mp3_path)
            meta_tmp.replace(meta_path)
            _prune(base, limit)
        except OSError as e:
            log.debug("Não foi possível gravar no cache TTS: %s", e)


def _prune(cache_dir: Path, max_bytes: int) -> None:
    """Remove os pares (.mp3/.json) mais antigos até caber em `max_bytes`."""
    if max_bytes <= 0:
        return
    entries: list[tuple[float, int, Path, Path]] = []
    total = 0
    for mp3 in cache_dir.glob("*.mp3"):
        meta = mp3.with_suffix(".json")
        try:
            st = mp3.stat()
            size = st.st_size + (meta.stat().st_size if meta.exists() else 0)
            total += size
            entries.append((st.st_mtime, size, mp3, meta))
        except OSError:
            continue
    if total <= max_bytes:
        return
    entries.sort(key=lambda item: item[0])  # mais antigos primeiro
    for _mtime, size, mp3, meta in entries:
        if total <= max_bytes:
            break
        try:
            mp3.unlink(missing_ok=True)
            meta.unlink(missing_ok=True)
            total -= size
        except OSError:
            continue
