"""Testes de core/tts_cache.py e suporte a novos formatos/abertura por CLI."""
import os
import time

import config
from core import tts_cache


def test_tts_cache_hit_and_miss(tmp_path):
    assert tts_cache.get("ola", "pt-BR-AntonioNeural", 0, cache_dir=tmp_path) is None
    timings = [{"word": "ola", "start": 0.0, "end": 0.5}]
    tts_cache.put("ola", "pt-BR-AntonioNeural", 0, b"mp3-bytes", timings, cache_dir=tmp_path)

    hit = tts_cache.get("ola", "pt-BR-AntonioNeural", 0, cache_dir=tmp_path)
    assert hit == (b"mp3-bytes", timings)
    # Outra velocidade não pode reutilizar o mesmo áudio
    assert tts_cache.get("ola", "pt-BR-AntonioNeural", 25, cache_dir=tmp_path) is None


def test_tts_cache_ignores_empty_audio(tmp_path):
    tts_cache.put("vazio", "v", 0, b"", [], cache_dir=tmp_path)
    assert list(tmp_path.glob("*")) == []


def test_tts_cache_prunes_oldest_entries(tmp_path):
    timings = [{"word": "a", "start": 0.0, "end": 0.1}]
    tts_cache.put("um", "v", 0, b"a" * 80, timings, cache_dir=tmp_path, max_bytes=10_000)
    old_mp3 = next(tmp_path.glob("*.mp3"))
    old_time = time.time() - 100
    os.utime(old_mp3, (old_time, old_time))

    # Agora força o limite para caber só o segundo item
    tts_cache.put("dois", "v", 0, b"b" * 80, timings, cache_dir=tmp_path, max_bytes=140)
    assert tts_cache.get("um", "v", 0, cache_dir=tmp_path) is None
    assert tts_cache.get("dois", "v", 0, cache_dir=tmp_path) == (b"b" * 80, timings)


def test_tts_cache_prune_expired_removes_older_than_30_days(tmp_path):
    timings = [{"word": "a", "start": 0.0, "end": 0.1}]
    tts_cache.put("antigo", "v", 0, b"old", timings, cache_dir=tmp_path, max_bytes=10_000)
    tts_cache.put("novo", "v", 0, b"new", timings, cache_dir=tmp_path, max_bytes=10_000)

    old_key = tts_cache.cache_key("antigo", "v", 0)
    old_mp3 = tmp_path / f"{old_key}.mp3"
    old_meta = tmp_path / f"{old_key}.json"
    old_time = time.time() - (31 * 86400)
    os.utime(old_mp3, (old_time, old_time))
    os.utime(old_meta, (old_time, old_time))

    removed = tts_cache.prune_expired(cache_dir=tmp_path, max_bytes=10_000, max_age_days=30)
    assert removed == 1
    assert tts_cache.get("antigo", "v", 0, cache_dir=tmp_path) is None
    assert tts_cache.get("novo", "v", 0, cache_dir=tmp_path) == (b"new", timings)


def test_tts_cache_put_throttles_prune(tmp_path, monkeypatch):
    calls = []
    real_prune = tts_cache._prune

    def counting_prune(cache_dir, max_bytes, max_age_days=0):
        calls.append((cache_dir, max_bytes, max_age_days))
        return real_prune(cache_dir, max_bytes, max_age_days)

    monkeypatch.setattr(tts_cache, "_prune", counting_prune)
    monkeypatch.setattr(tts_cache, "_puts_since_prune", 0)
    monkeypatch.setattr(tts_cache, "_last_prune_ts", time.monotonic())

    for i in range(5):
        tts_cache.put(f"chunk-{i}", "v", 0, b"x", [], cache_dir=tmp_path)
    assert len(calls) == 0


def test_supported_extensions_and_cli_arg(tmp_path):
    assert ".pdf" in config.SUPPORTED_EXTENSIONS
    assert ".epub" in config.SUPPORTED_EXTENSIONS
    assert ".mobi" in config.SUPPORTED_EXTENSIONS

    import main as main_mod

    book = tmp_path / "livro.epub"
    book.write_bytes(b"fake-epub")
    ignored = tmp_path / "nota.txt"
    ignored.write_text("oi", encoding="utf-8")

    assert main_mod._extract_book_arg(["main.py", "--flag", str(ignored), str(book)]) == str(book)
    assert main_mod._extract_book_arg(["main.py", str(ignored)]) is None
    assert main_mod._extract_book_arg(["main.py", str(tmp_path / "nao-existe.pdf")]) is None
