"""Testes headless de UI (Qt offscreen) sem precisar de pytest-qt."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

import config  # noqa: E402
import data.vocabulary as vocab  # noqa: E402
from ui.appearance_popup import AppearancePopup  # noqa: E402
from ui.dict_popup import DictPopup, TranslatePopup  # noqa: E402
from ui.reading import ReadingMixin  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_translate_popup_saves_to_vocabulary(qapp, tmp_path, monkeypatch):
    vocab_file = tmp_path / "vocabulary.json"
    monkeypatch.setattr(config, "VOCABULARY_FILE", vocab_file)
    vocab.reload()
    try:
        popup = TranslatePopup(None, "hello world", loading=True, target_lang="pt-BR")
        assert not popup._save_vocab_btn.isEnabled()

        popup.set_result({
            "text": "hello world",
            "translation": "olá mundo",
            "source_lang": "en",
            "target_lang": "pt-BR",
            "source": "google",
        })
        assert popup._save_vocab_btn.isEnabled()
        popup._save_vocab_btn.click()

        assert popup._save_vocab_btn.text() == "Salvo ✓"
        assert not popup._save_vocab_btn.isEnabled()
        saved = vocab.all_entries()
        assert len(saved) == 1
        assert saved[0]["term"] == "hello world"
        assert saved[0]["translation"] == "olá mundo"
        popup.close()
    finally:
        vocab.reload()


def test_dict_popup_inline_translation_saves_to_vocabulary(qapp, tmp_path, monkeypatch):
    vocab_file = tmp_path / "vocabulary.json"
    monkeypatch.setattr(config, "VOCABULARY_FILE", vocab_file)
    vocab.reload()
    try:
        popup = DictPopup(None, "book", {"word": "book", "lang": "en", "meanings": []}, "en")
        assert popup._save_vocab_btn.isHidden()

        popup._on_inline_translation({
            "text": "book",
            "translation": "livro",
            "source_lang": "en",
            "target_lang": "pt-BR",
            "source": "google",
        })
        assert not popup._save_vocab_btn.isHidden()
        assert popup._save_vocab_btn.isEnabled()
        popup._save_vocab_btn.click()

        assert popup._save_vocab_btn.text() == "Salvo ✓"
        assert not popup._save_vocab_btn.isEnabled()
        saved = vocab.all_entries()
        assert len(saved) == 1
        assert saved[0]["term"] == "book"
        assert saved[0]["translation"] == "livro"
        popup.close()
    finally:
        vocab.reload()


def test_appearance_popup_reading_highlight_mode_toggle(qapp):
    popup = AppearancePopup(
        page_theme="original",
        fit_mode="coluna",
        zoom=1.0,
        color_label=config.DEFAULT_HIGHLIGHT_LABEL,
        reading_highlight_mode="trecho_palavra",
    )
    assert popup._hl_mode_btns["trecho_palavra"].isChecked()
    assert not popup._hl_mode_btns["palavra"].isChecked()

    emitted = []
    popup.reading_highlight_mode_changed.connect(emitted.append)
    popup._hl_mode_btns["palavra"].click()
    assert emitted == ["palavra"]
    assert popup._hl_mode_btns["palavra"].isChecked()

    popup.set_reading_highlight_mode("trecho_palavra")
    assert popup._hl_mode_btns["trecho_palavra"].isChecked()
    popup.close()


def test_follow_highlight_respects_reading_highlight_mode():
    class _FakeView:
        def __init__(self):
            self.chunks = None
            self.words = None
            self.followed = None

        def set_chunk_highlights(self, rects):
            self.chunks = rects

        def set_word_highlights(self, rects):
            self.words = rects

        def follow(self, rect):
            self.followed = rect

    class _FakeReader(ReadingMixin):
        def __init__(self, mode):
            self.view = _FakeView()
            self._ephemeral_highlights = [{"x0": 0, "y0": 10, "x1": 100, "y1": 20}]
            self._word_highlights = [{"x0": 10, "y0": 10, "x1": 30, "y1": 20}]
            self._autoscroll_enabled = True
            self._follow_suppressed = False
            self._pref_reading_hl_mode = mode

    r_both = _FakeReader("trecho_palavra")
    r_both._follow_highlight()
    assert len(r_both.view.chunks) == 1
    assert len(r_both.view.words) == 1
    assert r_both.view.followed == r_both._word_highlights[0]

    r_word = _FakeReader("palavra")
    r_word._follow_highlight()
    assert r_word.view.chunks == []
    assert len(r_word.view.words) == 1
    assert r_word.view.followed == r_word._word_highlights[0]


def test_reveal_in_folder_windows_quotes_path_with_spaces(tmp_path, monkeypatch):
    import ui.library_view as lv

    pdf_dir = tmp_path / "Pasta com espaços"
    pdf_dir.mkdir()
    pdf = pdf_dir / "Meu Livro — ed2.pdf"
    pdf.write_bytes(b"%PDF-1.4")

    calls = []
    monkeypatch.setattr(lv.sys, "platform", "win32")
    monkeypatch.setattr(lv.subprocess, "Popen", lambda arg: calls.append(arg))

    lv._reveal_in_folder(str(pdf))
    assert calls == [f'explorer /select,"{os.path.abspath(pdf)}"']


def test_reveal_in_folder_windows_falls_back_to_parent(tmp_path, monkeypatch):
    import ui.library_view as lv

    pdf_dir = tmp_path / "Pasta existente"
    pdf_dir.mkdir()
    missing_pdf = pdf_dir / "Nao existe.pdf"

    opened = []
    popen_calls = []
    monkeypatch.setattr(lv.sys, "platform", "win32")
    monkeypatch.setattr(lv.subprocess, "Popen", lambda arg: popen_calls.append(arg))
    monkeypatch.setattr(
        lv.QDesktopServices, "openUrl", lambda url: opened.append(url.toLocalFile())
    )

    lv._reveal_in_folder(str(missing_pdf))
    assert popen_calls == []
    assert len(opened) == 1
    assert os.path.normpath(opened[0]) == os.path.normpath(str(pdf_dir))


def test_appearance_popup_scroll_mode_toggle(qapp):
    popup = AppearancePopup(
        page_theme="original",
        fit_mode="coluna",
        zoom=1.0,
        color_label=config.DEFAULT_HIGHLIGHT_LABEL,
        reading_highlight_mode="trecho_palavra",
        scroll_mode="pagina",
    )
    assert popup._scroll_btns["pagina"].isChecked()
    assert not popup._scroll_btns["continuo"].isChecked()

    emitted = []
    popup.scroll_mode_selected.connect(emitted.append)
    popup._scroll_btns["continuo"].click()
    assert emitted == ["continuo"]
    assert popup._scroll_btns["continuo"].isChecked()

    popup.set_scroll_mode("pagina")
    assert popup._scroll_btns["pagina"].isChecked()
    popup.close()


def test_page_view_continuous_scroll_layout_and_navigation(qapp):
    from ui.page_view import PageView

    class _FakeRenderer:
        total = 5

        def page_size(self, n):
            return (600.0, 800.0) if n != 2 else (500.0, 700.0)

        def render_raw(self, n, scale):
            w, h = 60, 80
            return (w, h, bytes([255] * (w * h * 3)))

        def word_rects(self, n):
            return []

        def has_word_at(self, n, x, y):
            return False

    view = PageView()
    view.resize(900, 700)
    view.show()
    renderer = _FakeRenderer()

    view.set_scroll_mode("continuo")
    view.show_page(renderer, 0)
    qapp.processEvents()

    assert view.scroll_mode == "continuo"
    assert len(view._cont_pages) == 5
    # Página 2 é mais estreita (500 vs 600) e deve ficar centralizada em x=50.
    assert view._cont_pages[2].x == 50.0
    # Cada página fica abaixo da anterior com espaçamento PAGE_GAP_PT.
    assert view._cont_pages[1].y == 800.0 + config.PAGE_GAP_PT
    assert view._cont_pages[2].y == 1600.0 + 2 * config.PAGE_GAP_PT
    assert view._page_at_scene_y(view._cont_pages[3].y + 10) == 3

    # Coordenadas de destaque devem ser deslocadas pelo offset vertical da página.
    view.set_saved_highlights([
        {"page": 1, "x0": 10, "y0": 20, "x1": 100, "y1": 40, "color": "#00E676"}
    ])
    item = view._layers[2][0]
    assert item.rect().top() == 20 + view._cont_pages[1].y

    # Voltar para modo por página limpa os itens contínuos.
    view.set_scroll_mode("pagina")
    assert view.scroll_mode == "pagina"
    assert view._cont_pages == []
    view.close()


def test_drag_scroll_default_off_and_topbar_toggle(qapp):
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QMouseEvent

    from ui.page_view import PageView
    from ui.topbar import TopBar

    class _FakeRenderer:
        total = 3

        def page_size(self, n):
            return (600.0, 1200.0)

        def word_rects(self, n):
            return []

        def has_word_at(self, n, x, y):
            return False

    topbar = TopBar()
    assert not topbar.drag_scroll_button.isChecked()
    emitted = []
    topbar.drag_scroll_toggled.connect(emitted.append)

    view = PageView()
    view.resize(600, 400)
    view.show()
    view.show_page(_FakeRenderer(), 0)
    qapp.processEvents()

    assert view.drag_scroll is False
    assert view.viewport().cursor().shape() == Qt.CursorShape.ArrowCursor

    def _drag(dy):
        p0 = QPointF(50, 100)
        p1 = QPointF(50, 100 + dy)
        press = QMouseEvent(
            QMouseEvent.Type.MouseButtonPress, p0, p0,
            Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
        )
        move = QMouseEvent(
            QMouseEvent.Type.MouseMove, p1, p1,
            Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
        )
        release = QMouseEvent(
            QMouseEvent.Type.MouseButtonRelease, p1, p1,
            Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
        )
        view.mousePressEvent(press)
        view.mouseMoveEvent(move)
        view.mouseReleaseEvent(release)

    v0 = view.verticalScrollBar().value()
    _drag(-80)
    assert view.verticalScrollBar().value() == v0

    # Ativa pelo botão da topbar e valida pan + cursor
    topbar.drag_scroll_button.click()
    assert emitted == [True]
    assert topbar.drag_scroll_button.isChecked()
    view.set_drag_scroll(True)
    assert view.drag_scroll is True
    assert view.viewport().cursor().shape() == Qt.CursorShape.OpenHandCursor

    _drag(-80)
    assert view.verticalScrollBar().value() > v0

    # set_drag_scroll na topbar não reemite o sinal
    topbar.set_drag_scroll(False)
    assert not topbar.drag_scroll_button.isChecked()
    assert emitted == [True]

    view.close()
    topbar.close()


def test_continuous_show_page_does_not_emit_spurious_page_zero(qapp):
    from ui.page_view import PageView

    class _FakeRenderer:
        total = 20

        def page_size(self, n):
            return (600.0, 800.0)

        def word_rects(self, n):
            return []

        def has_word_at(self, n, x, y):
            return False

    view = PageView()
    view.resize(600, 400)
    view.show()
    view.set_scroll_mode("continuo")

    emitted = []
    view.visible_page_changed.connect(emitted.append)

    view.show_page(_FakeRenderer(), 10)
    qapp.processEvents()

    assert emitted == []
    assert view._last_reported_page == 10
    view.close()


def test_vocabulary_dialog_filter_remove_and_clear(qapp, tmp_path, monkeypatch):
    from ui.vocabulary_dialog import VocabularyDialog

    vocab_file = tmp_path / "vocabulary.json"
    monkeypatch.setattr(config, "VOCABULARY_FILE", vocab_file)
    vocab.reload()
    try:
        vocab.add_entry("ephemeral", "efêmero", source_lang="en", book="Livro A")
        vocab.add_entry("serendipity", "serendipidade", source_lang="en", book="Livro B")

        dlg = VocabularyDialog(None)
        assert dlg._list.count() == 2

        dlg._search.setText("serendip")
        assert dlg._list.count() == 1

        dlg._list.setCurrentRow(0)
        dlg._remove_selected()
        assert dlg._list.count() == 0

        dlg._search.clear()
        assert dlg._list.count() == 1
        assert vocab.clear() is True
        dlg._refresh()
        assert dlg._list.count() == 0
        dlg.close()
    finally:
        vocab.reload()


def test_shortcuts_dialog_and_library_ux(qapp, tmp_path):
    from ui.library_view import LibraryView, entries_from_library
    from ui.shortcuts_dialog import ShortcutsDialog

    sc_dlg = ShortcutsDialog(None)
    assert sc_dlg.windowTitle() == "Atalhos de teclado"
    sc_dlg.close()

    fake_book = tmp_path / "9780134685991.pdf"
    fake_book.write_bytes(b"%PDF-1.4\n")
    entries = entries_from_library({
        str(fake_book): {
            "last_page": 2,
            "total_pages": 10,
            "finished": False,
            "updated_at": 100,
            "custom_title": "Effective Java",
        }
    })
    assert len(entries) == 1
    assert entries[0]["title"] == "Effective Java"

    lib_view = LibraryView()
    lib_view.set_books(entries)
    assert "Pág. 3 de 10" in lib_view._hero_sub.text()
    lib_view.close()


def test_fit_mode_change_preserves_page_in_continuous_scroll(qapp):
    from ui.page_view import PageView

    class _FakeRenderer:
        total = 20

        def page_size(self, n):
            return (600.0, 800.0)

        def word_rects(self, n):
            return []

        def has_word_at(self, n, x, y):
            return False

    view = PageView()
    view.resize(800, 600)
    view.show()
    view.set_scroll_mode("continuo")
    view.show_page(_FakeRenderer(), 12)
    qapp.processEvents()

    emitted = []
    view.visible_page_changed.connect(emitted.append)
    view.set_fit_mode("pagina")
    qapp.processEvents()

    assert emitted == []
    assert view._last_reported_page == 12
    view.close()
