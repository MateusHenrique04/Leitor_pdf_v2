"""Testes automatizados para as 16 funcionalidades voltadas ao usuário."""
from __future__ import annotations

import datetime
import os

import pymupdf as fitz
import pytest

import config
import core.ambient as ambient
import core.ocr as ocr
import core.quick_import as qi
import core.srs as srs
import core.stats as stats_mod
import core.text as text_mod
import data.highlights as highlights
import data.pronunciation as pron
import data.vocabulary as vocab
from core.pdf_renderer import PDFRenderer


def test_speech_filters_and_read_from_word():
    raw = "Veja https://example.com/a agora [12, 14] (nota tecnica longa) fim."
    cleaned = text_mod.filter_speech_text(
        raw, skip_urls=True, skip_citations=True, skip_parens=True
    )
    assert "https://" not in cleaned
    assert "[12" not in cleaned
    assert "nota tecnica" not in cleaned
    assert "Veja agora fim." == cleaned

    chunks = ["Primeira frase da pagina.", "Segunda frase com alvo especial."]
    page_words = [
        ("primeira", {"x0": 10, "y0": 10, "x1": 50, "y1": 22}),
        ("frase", {"x0": 55, "y0": 10, "x1": 80, "y1": 22}),
        ("da", {"x0": 85, "y0": 10, "x1": 95, "y1": 22}),
        ("pagina", {"x0": 100, "y0": 10, "x1": 140, "y1": 22}),
        ("segunda", {"x0": 10, "y0": 40, "x1": 60, "y1": 52}),
        ("frase", {"x0": 65, "y0": 40, "x1": 90, "y1": 52}),
        ("com", {"x0": 95, "y0": 40, "x1": 115, "y1": 52}),
        ("alvo", {"x0": 120, "y0": 40, "x1": 150, "y1": 52}),
        ("especial", {"x0": 155, "y0": 40, "x1": 200, "y1": 52}),
    ]
    assert text_mod.find_chunk_index_for_word(chunks, page_words, 130, 45) == 1
    assert text_mod.find_chunk_index_for_word(chunks, page_words, 20, 15) == 0


def test_pronunciation_rules_crud_and_apply(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PRONUNCIATION_FILE", tmp_path / "pron.json")
    pron.reload()
    try:
        rid = pron.add_rule("API", "A P I", case_sensitive=True)
        assert rid is not None
        pron.add_rule("Kierkegaard", "Quírquegard", case_sensitive=False)
        skip_id = pron.add_rule("PHILOSOPHY IN ITS INFANCY", skip=True)
        assert skip_id is not None

        assert pron.apply_rules("A API de kierkegaard.") == "A A P I de Quírquegard."
        assert pron.apply_rules("api minuscula") == "api minuscula"

        # Frase ignorada no início da página é removida mantendo o resto limpo
        assert (
            pron.apply_rules("PHILOSOPHY IN ITS INFANCY to have recognized.")
            == "to have recognized."
        )
        # Página/trecho que só tem o cabeçalho ignorado vira vazio
        assert pron.apply_rules("Philosophy   in\nits infancy") == ""

        # Persiste e recarrega corretamente do disco
        pron.reload()
        assert len(pron.all_rules()) == 3
        assert pron.apply_rules("PHILOSOPHY IN ITS INFANCY") == ""

        assert pron.remove_rule(rid) is True
        assert pron.remove_rule(skip_id) is True
        assert len(pron.all_rules()) == 1
    finally:
        pron.reload()


def test_ambient_wav_synthesis():
    import array
    import io
    import math
    import wave

    def _rms(samples):
        return math.sqrt(sum(s * s for s in samples) / max(1, len(samples)))

    for kind in ("chuva", "marrom", "lareira"):
        wav = ambient._synthesize_wav(kind)
        assert wav[:4] == b"RIFF"
        with wave.open(io.BytesIO(wav), "rb") as wf:
            rate = wf.getframerate()
            n_frames = wf.getnframes()
            raw = wf.readframes(n_frames)
        duration = n_frames / rate
        assert duration >= 10.0
        pcm = array.array("h")
        pcm.frombytes(raw)
        win = int(rate * 0.25)
        rms_start = _rms(pcm[:win])
        rms_mid = _rms(pcm[n_frames // 2 : n_frames // 2 + win])
        rms_end = _rms(pcm[-win:])
        # Sem silêncio ou queda abrupta de volume nas bordas do loop
        assert rms_mid > 100
        assert rms_start > rms_mid * 0.45
        assert rms_end > rms_mid * 0.45
    assert ambient._synthesize_wav("off") == b""


def test_focus_mode_confirms_app_switch(monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QMainWindow

    from ui.focus_dialog import FocusMixin

    app = QApplication.instance() or QApplication([])

    class DummyFocusWin(FocusMixin, QMainWindow):
        def __init__(self):
            super().__init__()
            self._alive = True
            self.brought_to_front = 0
            self.blocked_count = 0
            self.ask_result = False
            self.ask_calls = 0
            self._init_focus()

        def _ui_focus_active(self, active: bool):
            pass

        def _set_focus_text(self, text: str):
            pass

        def _focus_blocked_feedback(self):
            self.blocked_count += 1

        def _bring_to_front_for_focus(self):
            self.brought_to_front += 1

        def _ask_focus_leave(self) -> bool:
            self.ask_calls += 1
            return self.ask_result

    win = DummyFocusWin()
    try:
        monkeypatch.setattr(app, "applicationState", lambda: Qt.ApplicationState.ApplicationInactive)

        # Inativo: sair do app não pergunta nada
        win._confirm_leave_focus_app()
        assert win.ask_calls == 0

        # Ativo + usuário escolhe voltar para a leitura -> mantém foco
        win._focus_start(10)
        win.ask_result = False
        win._confirm_leave_focus_app()
        assert win.ask_calls == 1
        assert win._focus_active is True
        assert win.blocked_count == 1
        assert win.brought_to_front >= 2

        # Agora usuário confirma encerrar o foco para trocar de app
        win._focus_prompt_open = False
        win.ask_result = True
        win._confirm_leave_focus_app()
        assert win.ask_calls == 2
        assert win._focus_active is False
    finally:
        win._alive = False
        win._focus_cleanup()
        win.close()


def test_srs_and_vocabulary_review(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "VOCABULARY_FILE", tmp_path / "vocab.json")
    vocab.reload()
    try:
        eid = vocab.add_entry("serendipity", "serendipidade", source_lang="en")
        assert eid is not None
        assert vocab.lookup_term("SERENDIPITY")["translation"] == "serendipidade"
        assert "serendipity" in vocab.saved_terms_set()
        assert len(vocab.due_entries()) == 1

        now = datetime.datetime(2026, 12, 30, 10, 0, 0)
        sched = srs.schedule_review({}, 2, now=now)
        assert sched["srs_reps"] == 1
        assert sched["srs_interval"] == 2.0

        updated = vocab.review_entry(eid, 3)
        assert updated is not None
        assert updated["srs_reps"] == 1
        assert len(vocab.due_entries()) == 0
    finally:
        vocab.reload()


def test_highlights_tags_and_obsidian_export(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "HIGHLIGHTS_FILE", tmp_path / "hl.json")
    highlights.reload()
    try:
        hid = highlights.add_text_highlight(
            "/livro.pdf",
            5,
            "Conhecimento exige revisao.",
            [{"x0": 10.0, "y0": 20.0, "x1": 200.0, "y1": 34.0}],
        )
        assert hid is not None
        assert highlights.update("/livro.pdf", 5, hid, tags="resumo, #prova") is True
        h = highlights.get("/livro.pdf", 5)[0]
        assert h["tags"] == ["prova", "resumo"]

        md = highlights.to_obsidian_markdown(
            "Meu Livro",
            [(5, h, h["text"])],
            {config.DEFAULT_HIGHLIGHT_COLOR: "Verde"},
            toc=[(1, "Capitulo 1", 1), (1, "Capitulo 2", 4)],
        )
        assert md.startswith("---")
        assert "  - prova" in md
        assert "## Capitulo 2" in md
        assert "#resumo" in md
    finally:
        highlights.reload()


def test_pdf_content_bbox_crops_margins(tmp_path):
    pdf_path = tmp_path / "margins.pdf"
    doc = fitz.open()
    page = doc.new_page(width=600, height=800)
    page.insert_text((180, 260), "Bloco central de texto para testar recorte", fontsize=14)
    page.insert_text((180, 520), "Segunda linha no miolo da pagina", fontsize=14)
    doc.save(pdf_path)
    doc.close()

    r = PDFRenderer(str(pdf_path))
    try:
        x0, y0, x1, y1 = r.content_bbox(0)
        assert x0 > 100
        assert y0 > 150
        assert (x1 - x0) < 450
    finally:
        r.close()


def test_quick_import_html_and_pdf_generation(tmp_path):
    sample_html = (
        "<html><head><title>Artigo Teste</title></head>"
        "<body><nav>Menu ignorado</nav><article>"
        "<h1>Titulo do Artigo</h1>"
        "<p>Este e um paragrafo longo o suficiente para ser extraido com clareza.</p>"
        "</article></body></html>"
    )
    title, text = qi.extract_article_from_html(sample_html)
    assert title == "Titulo do Artigo"
    assert "Menu ignorado" not in text
    assert "paragrafo longo" in text

    pdf_path = qi.create_pdf_from_text(title, text, dest_dir=tmp_path)
    assert pdf_path.exists()
    r = PDFRenderer(str(pdf_path))
    try:
        assert r.total >= 1
        assert "Titulo do Artigo" in r.text_for_page(0)
    finally:
        r.close()


def test_stats_streak_and_heatmap():
    today = datetime.date(2026, 12, 30)
    sessions = [
        {"start": "28/12/2026 09:00", "seconds": 1500, "book": "a.pdf"},
        {"start": "29/12/2026 09:00", "seconds": 1500, "book": "a.pdf"},
        {"start": "30/12/2026 09:00", "seconds": 1200, "book": "a.pdf"},
    ]
    res = stats_mod.compute_streak_and_heatmap(sessions, daily_goal_minutes=20, days=14, today=today)
    assert res["today_minutes"] == 20.0
    assert res["goal_pct"] == 100
    assert res["current_streak"] == 3
    assert res["best_streak"] == 3
    assert len(res["heatmap"]) == 14


def test_ocr_graceful_error_when_no_engine(monkeypatch, tmp_path):
    monkeypatch.setattr(ocr, "available_engine", lambda: None)
    with pytest.raises(RuntimeError, match="Nenhum motor de OCR"):
        ocr.ocr_pdf(tmp_path / "scan.pdf")


def test_ui_themes_contrast_spread_ruler_thumbnails_and_flashcards(tmp_path):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication

    from ui.flashcards_dialog import FlashcardsDialog
    from ui.page_render import tint_page_image
    from ui.page_view import PageView
    from ui.theme import app_palette, build_qss
    from ui.toc_window import TocPopup

    QApplication.instance() or QApplication([])

    for theme_name in ("escuro", "claro", "sepia"):
        qss = build_qss(theme_name)
        assert "QMainWindow" in qss
        assert app_palette(theme_name) is not None

    img = QImage(20, 20, QImage.Format.Format_RGB888)
    img.fill(0xCCCCCC)
    boosted = tint_page_image(img, "original", contrast=1.4)
    assert not boosted.isNull()

    pdf_path = tmp_path / "two.pdf"
    doc = fitz.open()
    doc.new_page().insert_text((72, 100), "Pagina 1", fontsize=14)
    doc.new_page().insert_text((72, 100), "Pagina 2", fontsize=14)
    doc.save(pdf_path)
    doc.close()

    r = PDFRenderer(str(pdf_path))
    try:
        pv = PageView()
        pv.resize(900, 600)
        pv.set_scroll_mode("dupla")
        pv.show_page(r, 0)
        assert pv.visible_page_range() == (0, 1)

        pv.set_scroll_mode("pagina")
        pv.set_crop_margins(True)
        assert pv.crop_margins is True
        pv.set_reading_ruler(True)
        assert pv.reading_ruler is True
        pv.set_vocab_highlights([{"x0": 10, "y0": 10, "x1": 40, "y1": 22, "page": 0}])
        pv.close()

        toc_pop = TocPopup()
        toc_pop.set_renderer(r)
        toc_pop._populate_thumbnails()
        assert toc_pop._thumbs.count() == 2
        toc_pop.close()
    finally:
        r.close()

    dlg = FlashcardsDialog()
    dlg.close()
