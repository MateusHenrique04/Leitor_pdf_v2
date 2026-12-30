"""Testes de regressão para os bugs encontrados na auditoria do código."""
from __future__ import annotations

import io
import json
import math
import urllib.error
import zipfile
from unittest.mock import patch

import pymupdf
import pytest

from core import dictionary, duration, http_cache, word_sync
from core.pdf_renderer import PDFRenderer
from core.player import Player
from data import backup, highlights, history, library, prefs, vocabulary

# ── core/http_cache.py ──────────────────────────────────────────────────────

def test_http_get_urllib_404_returns_none_instead_of_network_error():
    class FakeNetError(Exception):
        pass

    err = urllib.error.HTTPError(
        url="https://example.com/missing",
        code=404,
        msg="Not Found",
        hdrs=None,
        fp=io.BytesIO(b""),
    )
    with patch("urllib.request.urlopen", side_effect=err):
        res = http_cache.http_get(
            "https://example.com/missing",
            session=None,
            error_cls=FakeNetError,
        )
    assert res is None


# ── core/pdf_renderer.py ────────────────────────────────────────────────────

def test_pdf_renderer_bounds_validation(sample_pdf_path):
    r = PDFRenderer(sample_pdf_path)
    try:
        with pytest.raises(IndexError):
            r.render_page(-1)
        with pytest.raises(IndexError):
            r.render_page(99)
        with pytest.raises(IndexError):
            r.render_raw(-1, 1.0)
        assert r.text_for_page(-1) == ""
        assert r.text_for_page(99) == ""
        assert r.page_size(-1) == (612.0, 792.0)
        assert r.page_size(99) == (612.0, 792.0)
    finally:
        r.close()


def test_pdf_renderer_rotated_page_word_coords(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page(width=400, height=600)
    page.insert_text((72, 100), "PalavraRotacionada")
    page.set_rotation(90)
    pdf_path = tmp_path / "rotated.pdf"
    doc.save(str(pdf_path))
    doc.close()

    r = PDFRenderer(str(pdf_path))
    try:
        words = r.word_rects(0)
        assert words, "Deve extrair palavras em página rotacionada"
        _, rect = words[0]
        cx = (rect["x0"] + rect["x1"]) / 2
        cy = (rect["y0"] + rect["y1"]) / 2
        assert r.word_at(0, cx, cy) == "PalavraRotacionada"
        extracted = r.text_in_rect(0, rect["x0"] - 2, rect["y0"] - 2, rect["x1"] + 2, rect["y1"] + 2)
        assert "PalavraRotacionada" in extracted
    finally:
        r.close()


# ── core/word_sync.py ───────────────────────────────────────────────────────

def test_word_sync_does_not_reset_cur_char_on_empty_norm():
    page_words = [
        ("gato", {"x0": 0, "y0": 0, "x1": 10, "y1": 10}),
        ("", {"x0": 12, "y0": 0, "x1": 14, "y1": 10}),
        ("gato", {"x0": 20, "y0": 0, "x1": 30, "y1": 10}),
    ]
    timings = [{"word": "gato", "start": 0.0, "end": 0.5}]
    res = word_sync._word_bboxes_by_chars(page_words, timings, cursor=1)
    assert res is not None
    bboxes, next_cursor = res
    # Deve casar o segundo "gato" (índice 2), não voltar para o índice 0
    assert bboxes[0][2][0]["x0"] == 20
    assert next_cursor == 3


# ── core/dictionary.py ──────────────────────────────────────────────────────

def test_free_dict_handles_non_dict_entries():
    payload = json.dumps([None, {"phonetics": [None], "meanings": [None, {"definitions": [None]}]}])
    with patch("core.dictionary._get", return_value=payload.encode("utf-8")):
        assert dictionary._lookup_free_dict("test", "en") is None


# ── core/player.py ──────────────────────────────────────────────────────────

def test_player_guards_uninitialized_mixer():
    p = Player()
    p.quit()
    p.volume = 0.5
    p.play(b"fake")
    p.pause()
    p.unpause()
    p.stop()
    assert p.is_busy() is False
    assert p.get_pos() == 0.0


def test_player_handles_missing_audio_device(monkeypatch):
    import pygame

    def _fail_init(*_args, **_kwargs):
        raise pygame.error("WASAPI can't find requested audio endpoint")

    monkeypatch.setattr(pygame.mixer, "init", _fail_init)
    monkeypatch.setattr(pygame.mixer, "get_init", lambda: None)

    p = Player()
    p.volume = 0.5
    p.play(b"fake")
    p.pause()
    p.unpause()
    p.stop()
    assert p.is_busy() is False
    assert p.get_pos() == 0.0


# ── core/duration.py ────────────────────────────────────────────────────────

def test_duration_handles_non_finite_and_minus_100_speed():
    assert duration.format_hms(float("inf")) == "00:00"
    assert duration.format_hms(math.nan) == "00:00"
    tl = duration.BookTimeline([100, 200], speed_pct=-100)
    assert tl.total_seconds == 0.0
    assert tl.seconds_at(0, 0.5) == 0.0
    assert tl.observe(100, 5.0) is False


# ── data/ ───────────────────────────────────────────────────────────────────

def test_highlights_reload_clears_undo_and_rolls_back_on_save_failure(tmp_path, monkeypatch):
    hl_file = tmp_path / "highlights.json"
    monkeypatch.setattr("config.HIGHLIGHTS_FILE", hl_file)
    highlights.reload()

    hid = highlights.add("book.pdf", 1, 0, 0, 10, 10)
    assert hid is not None
    highlights.reload()
    assert highlights.undo("book.pdf") is False

    with patch("data.highlights.save_to_disk", return_value=False):
        with pytest.raises(OSError):
            highlights.add("book.pdf", 1, 20, 20, 30, 30)
    assert len(highlights.get("book.pdf", 1)) == 1


def test_data_modules_handle_wrong_json_root_type(tmp_path, monkeypatch):
    prefs_file = tmp_path / "prefs.json"
    hist_file = tmp_path / "history.json"
    lib_file = tmp_path / "library.json"

    prefs_file.write_text("[]", encoding="utf-8")
    hist_file.write_text("{}", encoding="utf-8")
    lib_file.write_text("[]", encoding="utf-8")

    monkeypatch.setattr(prefs, "PREFS_FILE", prefs_file)
    monkeypatch.setattr(history, "HISTORY_FILE", hist_file)
    monkeypatch.setattr(library, "LIBRARY_FILE", lib_file)
    prefs.reload()
    history.reload()
    library.reload()

    assert isinstance(prefs.get_all(), dict)
    assert isinstance(history.all_sessions(), list)
    assert isinstance(library.all_books(), dict)


def test_vocabulary_export_counts_only_exported_rows(tmp_path, monkeypatch):
    vocab_file = tmp_path / "vocabulary.json"
    monkeypatch.setattr("config.VOCABULARY_FILE", vocab_file)
    vocabulary.reload()

    vocabulary.add_entry("hello", "olá", source_lang="en")
    # Grava entrada inválida com termo vazio diretamente para simular dado sujo
    raw = json.loads(vocab_file.read_text(encoding="utf-8"))
    raw.append({"id": "bad", "term": "   ", "translation": "x"})
    vocab_file.write_text(json.dumps(raw), encoding="utf-8")
    vocabulary.reload()

    out_csv = tmp_path / "anki.tsv"
    count = vocabulary.export_anki_csv(out_csv)
    assert count == 1


def test_backup_restore_rejects_oversized_stream_even_with_spoofed_header(tmp_path, monkeypatch):
    zip_path = tmp_path / "bad_backup.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("prefs.json", "{}")
    # Diminui MAX_ENTRY_BYTES temporariamente para testar o limite no stream
    monkeypatch.setattr(backup, "MAX_ENTRY_BYTES", 1)
    with pytest.raises(ValueError, match="grande demais"):
        backup.restore_backup(zip_path, file_map={"prefs.json": tmp_path / "prefs.json"})
