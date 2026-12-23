"""Testes headless de UI (Qt offscreen) sem precisar de pytest-qt."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

import config  # noqa: E402
import data.vocabulary as vocab  # noqa: E402
from ui.dict_popup import DictPopup, TranslatePopup  # noqa: E402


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
