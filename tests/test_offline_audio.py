"""Testes de core/offline_audio.py e prioridade do OFFLINE_AUDIO_DIR no cache."""
import threading

import core.offline_audio as offline
import core.tts_cache as tts_cache


def test_download_book_audio_skips_cached_and_tracks_failures(tmp_path):
    timings = [{"word": "ok", "start": 0.0, "end": 0.2}]
    tts_cache.put("ja-baixado", "v", 0, b"cached", timings, cache_dir=tmp_path, max_bytes=0)

    calls = []
    progress = []

    async def fake_synth(text, voice, speed_pct):
        calls.append(text)
        if text == "falha":
            return b"", []
        return f"audio:{text}".encode(), timings

    done, total, failed = offline.download_book_audio(
        ["ja-baixado", "novo-1", "falha"],
        "v",
        0,
        cache_dir=tmp_path,
        synth_fn=fake_synth,
        on_progress=lambda d, t, f: progress.append((d, t, f)),
        concurrency=2,
    )
    assert (done, total, failed) == (3, 3, 1)
    assert "ja-baixado" not in calls
    assert set(calls) == {"novo-1", "falha"}
    assert tts_cache.get("novo-1", "v", 0, cache_dir=tmp_path) == (b"audio:novo-1", timings)
    assert progress[-1] == (3, 3, 1)


def test_download_book_audio_respects_cancel_event(tmp_path):
    cancel = threading.Event()
    cancel.set()
    calls = []

    async def fake_synth(text, voice, speed_pct):
        calls.append(text)
        return b"mp3", []

    done, total, failed = offline.download_book_audio(
        ["a", "b"], "v", 0, cache_dir=tmp_path, synth_fn=fake_synth, cancel_event=cancel
    )
    assert (done, total, failed) == (0, 2, 0)
    assert calls == []


def test_tts_cache_prefers_offline_dir_over_lru_dir(tmp_path, monkeypatch):
    offline_dir = tmp_path / "offline"
    lru_dir = tmp_path / "lru"
    monkeypatch.setattr(tts_cache, "OFFLINE_AUDIO_DIR", offline_dir)
    monkeypatch.setattr(tts_cache, "TTS_CACHE_DIR", lru_dir)

    timings = [{"word": "hi", "start": 0.0, "end": 0.2}]
    tts_cache.put("hi", "v", 0, b"offline-mp3", timings, cache_dir=offline_dir, max_bytes=0)
    tts_cache.put("hi", "v", 0, b"lru-mp3", timings, cache_dir=lru_dir)

    assert tts_cache.has_cached("hi", "v", 0) is True
    assert tts_cache.get("hi", "v", 0) == (b"offline-mp3", timings)


def test_offline_manifest_delete_preserves_shared_chunks(tmp_path):
    timings = [{"word": "ok", "start": 0.0, "end": 0.2}]

    async def fake_synth(text, voice, speed_pct):
        return f"audio:{text}".encode(), timings

    offline.download_book_audio(
        ["comum", "so-livro-a"],
        "v",
        0,
        cache_dir=tmp_path,
        synth_fn=fake_synth,
        book_path="/livros/a.pdf",
        book_name="a.pdf",
    )
    offline.download_book_audio(
        ["comum", "so-livro-b"],
        "v",
        0,
        cache_dir=tmp_path,
        synth_fn=fake_synth,
        book_path="/livros/b.pdf",
        book_name="b.pdf",
    )

    assert offline.has_offline_book("/livros/a.pdf", cache_dir=tmp_path) is True
    books = offline.list_offline_books(cache_dir=tmp_path)
    assert {b["name"] for b in books} == {"a.pdf", "b.pdf"}

    removed, freed = offline.delete_book_offline_audio("/livros/a.pdf", cache_dir=tmp_path)
    assert removed == 1
    assert freed > 0
    assert offline.has_offline_book("/livros/a.pdf", cache_dir=tmp_path) is False
    assert offline.has_offline_book("/livros/b.pdf", cache_dir=tmp_path) is True
    assert tts_cache.has_cached("so-livro-a", "v", 0, cache_dir=tmp_path) is False
    assert tts_cache.has_cached("comum", "v", 0, cache_dir=tmp_path) is True
    assert tts_cache.has_cached("so-livro-b", "v", 0, cache_dir=tmp_path) is True


def test_offline_orphan_stats_and_cleanup(tmp_path):
    timings = [{"word": "ok", "start": 0.0, "end": 0.2}]
    tts_cache.put("antigo-sem-indice", "v", 0, b"old", timings, cache_dir=tmp_path, max_bytes=0)

    async def fake_synth(text, voice, speed_pct):
        return f"audio:{text}".encode(), timings

    offline.download_book_audio(
        ["indexado"],
        "v",
        0,
        cache_dir=tmp_path,
        synth_fn=fake_synth,
        book_path="/livros/x.pdf",
        book_name="x.pdf",
    )

    count, size = offline.orphan_offline_stats(cache_dir=tmp_path)
    assert count == 1
    assert size > 0

    removed, freed = offline.clear_orphan_offline_audio(cache_dir=tmp_path)
    assert removed == 1
    assert freed == size
    assert tts_cache.has_cached("antigo-sem-indice", "v", 0, cache_dir=tmp_path) is False
    assert tts_cache.has_cached("indexado", "v", 0, cache_dir=tmp_path) is True
