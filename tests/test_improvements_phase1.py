"""Testes de regressão para as melhorias da Fase 1 e Fase 2."""
from __future__ import annotations

import asyncio
import json
import threading
import zipfile

import pymupdf as fitz

import config
import core.offline_audio as offline
import core.tts as tts
import core.tts_cache as tts_cache
import data.backup as backup_mod
import data.bookmarks as bookmarks
import data.highlights as highlights
from core.pdf_renderer import PDFRenderer


def test_restore_backup_reloads_bookmarks_cache(tmp_path, monkeypatch):
    bm_file = tmp_path / "bookmarks.json"
    monkeypatch.setattr(config, "BOOKMARKS_FILE", bm_file)
    bookmarks.reload()
    try:
        bookmarks.toggle("/antigo.pdf", 2)
        assert bookmarks.for_book("/antigo.pdf") == [2]

        zip_path = tmp_path / "backup.zip"
        with zipfile.ZipFile(zip_path, "w") as zf:
            zf.writestr("bookmarks.json", json.dumps({"/novo.pdf": [5, 10]}))

        backup_mod.restore_backup(zip_path, file_map={"bookmarks.json": bm_file})
        assert bookmarks.for_book("/antigo.pdf") == []
        assert bookmarks.for_book("/novo.pdf") == [5, 10]
    finally:
        bookmarks.reload()


def test_highlights_thread_safe_concurrent_access(tmp_path, monkeypatch):
    hl_file = tmp_path / "highlights.json"
    monkeypatch.setattr(config, "HIGHLIGHTS_FILE", hl_file)
    highlights.reload()
    errors: list[Exception] = []

    def worker(idx: int):
        try:
            for j in range(5):
                y = idx * 100.0 + j * 12.0
                highlights.add("/book.pdf", 1, 10.0, y, 80.0, y + 10.0)
                highlights.get("/book.pdf", 1)
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    try:
        assert not errors
        assert len(highlights.get("/book.pdf", 1)) == 20
    finally:
        highlights.reload()


def test_pdf_renderer_search_text_rotated_page_matches_word_rects(tmp_path):
    pdf_path = tmp_path / "rotated.pdf"
    doc = fitz.open()
    page = doc.new_page(width=400, height=600)
    page.insert_text((72, 100), "PalavraAlvo teste", fontsize=14)
    page.set_rotation(90)
    doc.save(pdf_path)
    doc.close()

    renderer = PDFRenderer(str(pdf_path))
    try:
        search_hits = renderer.search_text(0, "PalavraAlvo")
        word_hits = [r for w, r in renderer.word_rects(0) if w == "palavraalvo"]
        assert search_hits
        assert word_hits
        sh = search_hits[0]
        wh = word_hits[0]
        assert abs(sh["x0"] - wh["x0"]) < 5.0
        assert abs(sh["y0"] - wh["y0"]) < 5.0
        assert abs(sh["x1"] - wh["x1"]) < 5.0
        assert abs(sh["y1"] - wh["y1"]) < 5.0

        # word_at deve encontrar a mesma palavra nas coordenadas rotacionadas
        cx = (wh["x0"] + wh["x1"]) / 2.0
        cy = (wh["y0"] + wh["y1"]) / 2.0
        assert renderer.word_at(0, cx, cy) == "PalavraAlvo"
    finally:
        renderer.close()


def test_tts_culture_from_voice_and_write_cache_false(tmp_path, monkeypatch):
    assert tts._culture_from_voice("pt-BR-AntonioNeural") == "pt-BR"
    assert tts._culture_from_voice("en-US-GuyNeural") == "en-US"
    assert tts._culture_from_voice("es-MX-JorgeNeural") == "es-MX"
    assert tts._culture_from_voice("invalida") == ""

    lru_dir = tmp_path / "lru"
    offline_dir = tmp_path / "offline"
    monkeypatch.setattr(tts_cache, "TTS_CACHE_DIR", lru_dir)
    monkeypatch.setattr(tts_cache, "OFFLINE_AUDIO_DIR", offline_dir)

    class _FakeComm:
        def __init__(self, text, voice, rate, boundary):
            self.text = text

        async def stream(self):
            yield {"type": "audio", "data": b"MP3DATA"}
            yield {"type": "WordBoundary", "text": "ola", "offset": 0, "duration": 1_000_000}

    monkeypatch.setattr(tts.edge_tts, "Communicate", _FakeComm)

    audio, timings = asyncio.run(
        tts.speak("ola", "pt-BR-AntonioNeural", 0, write_cache=False)
    )
    assert audio == b"MP3DATA"
    assert len(timings) == 1
    assert not lru_dir.exists()


def test_offline_download_does_not_duplicate_into_lru_cache(tmp_path, monkeypatch):
    lru_dir = tmp_path / "lru"
    offline_dir = tmp_path / "offline"
    monkeypatch.setattr(tts_cache, "TTS_CACHE_DIR", lru_dir)
    monkeypatch.setattr(tts_cache, "OFFLINE_AUDIO_DIR", offline_dir)

    class _FakeComm:
        def __init__(self, text, voice, rate, boundary):
            self.text = text

        async def stream(self):
            yield {"type": "audio", "data": b"OFFLINE-MP3"}
            yield {"type": "WordBoundary", "text": self.text, "offset": 0, "duration": 500_000}

    monkeypatch.setattr(tts.edge_tts, "Communicate", _FakeComm)

    done, total, failed = offline.download_book_audio(
        ["trecho um", "trecho dois"],
        "pt-BR-AntonioNeural",
        0,
        cache_dir=offline_dir,
        book_path="/livro.pdf",
        book_name="livro.pdf",
    )
    assert (done, total, failed) == (2, 2, 0)
    assert tts_cache.has_cached("trecho um", "pt-BR-AntonioNeural", 0, cache_dir=offline_dir)
    assert not lru_dir.exists()


def test_dict_popup_closed_before_inline_translation_finishes(monkeypatch):
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QWidget

    import ui.dict_popup as dp

    app = QApplication.instance() or QApplication([])
    parent = QWidget()
    started = threading.Event()
    release = threading.Event()

    def slow_translate(word, target_lang="pt-BR", source_lang=None):
        started.set()
        release.wait(timeout=3.0)
        return {"translation": "casa", "source_lang": "en", "target_lang": target_lang}

    monkeypatch.setattr(dp, "ensure_translate_privacy", lambda _p: True)
    monkeypatch.setattr(dp.tr, "translate", slow_translate)

    popup = dp.DictPopup(parent, "house", None, detected_lang="en")
    popup.show()
    popup._request_translation()
    assert started.wait(timeout=2.0)

    # Fecha e destrói o popup enquanto a tradução ainda está em andamento.
    popup.close()
    app.processEvents()
    release.set()
    # Aguarda a thread de fundo emitir no bridge sem levantar RuntimeError.
    for _ in range(20):
        app.processEvents()
        threading.Event().wait(0.02)

    parent.close()
