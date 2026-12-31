"""Testes para as melhorias das Fases 2, 3 e 4 (lazy scan, NavHistory, TTS, Search, SessionController)."""
from __future__ import annotations

import os
import types

import pymupdf as fitz

import core.tts as tts
from core.nav_history import NavHistory
from core.pdf_renderer import PDFRenderer


def test_pdf_renderer_lazy_scan_and_complete_scan(tmp_path):
    pdf_path = tmp_path / "big.pdf"
    doc = fitz.open()
    for i in range(45):
        page = doc.new_page()
        page.insert_text((72, 40), f"Cabecalho Repetido {i + 1}", fontsize=10)
        page.insert_text(
            (72, 120),
            f"Conteudo exclusivo da pagina com texto variado {chr(65 + (i % 26)) * 3} ({i + 1}).",
            fontsize=12,
        )
        page.insert_text((72, 760), f"Rodape Editora {i + 1}", fontsize=10)
    doc.save(pdf_path)
    doc.close()

    renderer = PDFRenderer(str(pdf_path), lazy_scan=True)
    try:
        assert renderer.total == 45
        assert renderer.scan_complete is False
        assert len(renderer.page_lengths) == 45
        assert all(n > 0 for n in renderer.page_lengths)

        changed = renderer.complete_scan()
        assert changed is True
        assert renderer.scan_complete is True
        assert renderer.complete_scan() is False  # idempotente
        # Cabeçalho repetido deve ser filtrado do texto para TTS
        txt = renderer.text_for_page(10)
        assert "Conteudo exclusivo" in txt
        assert "Cabecalho Repetido" not in txt
    finally:
        renderer.close()


def test_nav_history_back_forward_and_max_entries():
    nav = NavHistory(max_entries=3)
    assert nav.back(0) is None
    assert nav.forward(0) is None

    nav.record(1, 0)
    nav.record(5, 2)
    nav.record(10, 1)
    assert nav.can_go_back() is True
    assert nav.can_go_forward() is False

    assert nav.back(20, 0) == (10, 1)
    assert nav.can_go_forward() is True
    assert nav.back(10, 1) == (5, 2)
    assert nav.forward(5, 2) == (10, 1)

    # Novo salto limpa a pilha forward
    nav.record(12, 0)
    assert nav.can_go_forward() is False

    # Limite máximo de entradas
    nav.record(13, 0)
    nav.record(14, 0)
    nav.record(15, 0)
    assert len(nav._back) == 3

    nav.clear()
    assert not nav.can_go_back()
    assert not nav.can_go_forward()


def test_tts_local_system_dispatch_macos_and_linux(monkeypatch):
    monkeypatch.setattr(tts.sys, "platform", "darwin")
    monkeypatch.setattr(tts, "_speak_local_macos", lambda t, s, v: b"RIFF" + b"0" * 50)
    assert tts._call_local_system("oi", 0, "pt-BR-AntonioNeural").startswith(b"RIFF")

    monkeypatch.setattr(tts.sys, "platform", "linux")
    monkeypatch.setattr(tts, "_speak_local_linux", lambda t, s, v: b"RIFF" + b"1" * 50)
    assert tts._call_local_system("oi", 0, "pt-BR-AntonioNeural").startswith(b"RIFF")


def test_search_filter_hits_case_sensitive(tmp_path):
    from ui.search import SearchMixin

    pdf_path = tmp_path / "case.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 100), "Casa bonita", fontsize=14)
    page.insert_text((72, 140), "casa pequena", fontsize=14)
    doc.save(pdf_path)
    doc.close()

    renderer = PDFRenderer(str(pdf_path))
    try:
        hits = renderer.search_text(0, "Casa")
        assert len(hits) == 2
        insensitive = SearchMixin._filter_hits(renderer, 0, "Casa", hits, False)
        sensitive = SearchMixin._filter_hits(renderer, 0, "Casa", hits, True)
        assert len(insensitive) == 2
        assert len(sensitive) == 1
    finally:
        renderer.close()


def test_session_controller_tick_and_sleep_timer():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QWidget

    from ui.session_controller import SessionController

    QApplication.instance() or QApplication([])

    class _FakeApp(QWidget):
        def __init__(self):
            super().__init__()
            self.current_path = None
            self.sleep_vals = []
            self.statuses = []
            self.topbar = types.SimpleNamespace(
                set_sleep_remaining=lambda m: self.sleep_vals.append(m)
            )
            self.transport = types.SimpleNamespace(
                show_status=lambda msg, err: self.statuses.append((msg, err))
            )
            self.player = types.SimpleNamespace(is_paused=True)

    app = _FakeApp()
    ctrl = SessionController(app)
    ctrl.start()
    assert ctrl.running is True
    label = ctrl.tick()
    assert label.startswith("sessão  00:00:")
    ctrl.pause()
    assert ctrl.running is False

    ctrl.set_sleep_timer(15)
    assert ctrl.sleep_end_time is not None
    assert app.sleep_vals[-1] == 15

    ctrl.set_sleep_timer(0)
    assert ctrl.sleep_end_time is None
    assert app.sleep_vals[-1] == 0

    ctrl.reset()
    assert ctrl.secs == 0.0
    app.close()
