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
