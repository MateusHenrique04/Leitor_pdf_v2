"""
core/tts_cache.py — cache LRU em disco para áudio TTS (MP3 + word-timings).

Chave: SHA-256 de `(texto, voz, velocidade)`.
Quando o usuário volta uma frase ou relê uma página, o áudio sai direto do
disco — instantâneo, sem gastar rede e utilizável offline.

Para não crescer indefinidamente nem travar o disco:
- Remove arquivos não acessados há mais de `TTS_CACHE_MAX_AGE_DAYS` (30 dias).
- Aplica um limite de bytes (`TTS_CACHE_MAX_BYTES`), removendo os menos
  acessados recentemente.
- Evita varrer toda a pasta em toda gravação (roda a limpeza a cada
  `_PRUNE_EVERY_N_PUTS` gravações ou `_PRUNE_INTERVAL_SEC` segundos, e na
  abertura do aplicativo via `prune_expired()`).
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import tempfile
import threading
import time
from pathlib import Path

from config import (
    OFFLINE_AUDIO_DIR,
    TTS_CACHE_DIR,
    TTS_CACHE_MAX_AGE_DAYS,
    TTS_CACHE_MAX_BYTES,
)
from data._jsonio import _replace_with_retry

log = logging.getLogger(__name__)

_lock = threading.Lock()
_PRUNE_EVERY_N_PUTS = 25
_PRUNE_INTERVAL_SEC = 60.0
_puts_since_prune = 0
_last_prune_ts = 0.0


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
    target_dirs = (
        [Path(cache_dir)]
        if cache_dir is not None
        else [Path(OFFLINE_AUDIO_DIR), Path(TTS_CACHE_DIR)]
    )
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
    target_dirs = (
        [Path(cache_dir)]
        if cache_dir is not None
        else [Path(OFFLINE_AUDIO_DIR), Path(TTS_CACHE_DIR)]
    )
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
    max_age_days: int | None = None,
) -> None:
    """Salva áudio e timings no cache e aplica limpeza por idade/tamanho."""
    global _puts_since_prune, _last_prune_ts
    if not audio:
        return
    base = Path(cache_dir) if cache_dir is not None else Path(TTS_CACHE_DIR)
    limit = TTS_CACHE_MAX_BYTES if max_bytes is None else max_bytes
    if max_age_days is None:
        age_days = 0 if limit <= 0 else TTS_CACHE_MAX_AGE_DAYS
    else:
        age_days = max_age_days
    key = cache_key(text, voice, speed_pct)
    mp3_path, meta_path = _paths(key, base)
    with _lock:
        mp3_tmp: Path | None = None
        meta_tmp: Path | None = None
        try:
            base.mkdir(parents=True, exist_ok=True)
            fd_mp3, mp3_name = tempfile.mkstemp(dir=str(base), prefix=f".{key[:8]}.", suffix=".mp3.tmp")
            mp3_tmp = Path(mp3_name)
            with os.fdopen(fd_mp3, "wb") as f:
                f.write(audio)
            fd_meta, meta_name = tempfile.mkstemp(dir=str(base), prefix=f".{key[:8]}.", suffix=".json.tmp")
            meta_tmp = Path(meta_name)
            with os.fdopen(fd_meta, "w", encoding="utf-8") as f:
                f.write(json.dumps(timings, ensure_ascii=False))
            _replace_with_retry(mp3_tmp, mp3_path)
            mp3_tmp = None
            _replace_with_retry(meta_tmp, meta_path)
            meta_tmp = None

            if limit > 0 or age_days > 0:
                now_mono = time.monotonic()
                force_prune = max_bytes is not None or max_age_days is not None
                _puts_since_prune += 1
                if (
                    force_prune
                    or _puts_since_prune >= _PRUNE_EVERY_N_PUTS
                    or (now_mono - _last_prune_ts) >= _PRUNE_INTERVAL_SEC
                ):
                    _puts_since_prune = 0
                    _last_prune_ts = now_mono
                    _prune(base, limit, age_days)
        except OSError as e:
            log.debug("Não foi possível gravar no cache TTS: %s", e)
        finally:
            for leftover in (mp3_tmp, meta_tmp):
                if leftover is not None:
                    try:
                        leftover.unlink(missing_ok=True)
                    except OSError:
                        pass


def prune_expired(
    cache_dir: Path | None = None,
    *,
    max_bytes: int | None = None,
    max_age_days: int | None = None,
) -> int:
    """Remove pares expirados (> `max_age_days`) e excedentes (> `max_bytes`).

    Varre o disco fora de `_lock` para nunca bloquear `get()`/`put()` quando
    o cache possui milhares de arquivos.
    """
    global _puts_since_prune, _last_prune_ts
    base = Path(cache_dir) if cache_dir is not None else Path(TTS_CACHE_DIR)
    if not base.exists():
        return 0
    limit = TTS_CACHE_MAX_BYTES if max_bytes is None else max_bytes
    age_days = TTS_CACHE_MAX_AGE_DAYS if max_age_days is None else max_age_days
    removed = _prune(base, limit, age_days)
    with _lock:
        _puts_since_prune = 0
        _last_prune_ts = time.monotonic()
    if removed:
        log.info("Cache TTS limpo: %d trecho(s) removido(s).", removed)
    return removed


def _prune(cache_dir: Path, max_bytes: int, max_age_days: int = 0) -> int:
    """Remove pares (.mp3/.json) expirados por idade e os mais antigos acima de `max_bytes`."""
    if max_bytes <= 0 and max_age_days <= 0:
        return 0
    cutoff = time.time() - (max_age_days * 86400) if max_age_days > 0 else None
    entries: list[tuple[float, int, Path, Path]] = []
    total = 0
    removed = 0

    for mp3 in cache_dir.glob("*.mp3"):
        meta = mp3.with_suffix(".json")
        try:
            st = mp3.stat()
            size = st.st_size + (meta.stat().st_size if meta.exists() else 0)
            if cutoff is not None and st.st_mtime < cutoff:
                mp3.unlink(missing_ok=True)
                meta.unlink(missing_ok=True)
                removed += 1
                continue
            total += size
            entries.append((st.st_mtime, size, mp3, meta))
        except OSError:
            continue

    if max_bytes > 0 and total > max_bytes:
        entries.sort(key=lambda item: item[0])  # mais antigos primeiro
        for _mtime, size, mp3, meta in entries:
            if total <= max_bytes:
                break
            try:
                mp3.unlink(missing_ok=True)
                meta.unlink(missing_ok=True)
                total -= size
                removed += 1
            except OSError:
                continue
    return removed
