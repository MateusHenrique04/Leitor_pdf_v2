"""Testes para detecção, metadados, cache e geração local de capas."""
from __future__ import annotations

import pymupdf as fitz

from core.covers import (
    cover_cache_file,
    extract_book_meta,
    get_cover_meta,
    looks_like_cover,
    remove_cover_meta,
    set_cover_meta,
)


def test_extract_book_meta_uses_fallback_for_junk_title():
    doc = fitz.open()
    doc.new_page()
    doc.set_metadata({"title": "Microsoft Word - rascunho.docx", "author": "Unknown"})

    meta = extract_book_meta(doc, fallback_title="Dom Casmurro")
    doc.close()

    assert meta["title"] == "Dom Casmurro"
    assert meta["author"] == ""


def test_extract_book_meta_rejects_corrupt_short_lowercase_and_wrapped_word_title():
    doc = fitz.open()
    doc.new_page()

    doc.set_metadata({"title": "lish", "author": "(anonymous)"})
    assert extract_book_meta(doc, fallback_title="Yevgeny Zamyatin — We") == {
        "title": "Yevgeny Zamyatin — We",
        "author": "",
    }

    doc.set_metadata({
        "title": "(Microsoft Word - C\\363pia de pascal_pensamentos.doc)",
        "author": "usuario",
    })
    assert extract_book_meta(doc, fallback_title="Blaise Pascal — Pensamentos") == {
        "title": "Blaise Pascal — Pensamentos",
        "author": "",
    }
    doc.close()


def test_extract_book_meta_keeps_real_title_and_author():
    doc = fitz.open()
    doc.new_page()
    doc.set_metadata({"title": "O Cortiço", "author": "Aluísio Azevedo"})

    meta = extract_book_meta(doc, fallback_title="arquivo_scan")
    doc.close()

    assert meta["title"] == "O Cortiço"
    assert meta["author"] == "Aluísio Azevedo"


def test_looks_like_cover_text_page_is_false():
    doc = fitz.open()
    page = doc.new_page(width=400, height=600)
    page.insert_text((50, 80), "Capitulo 1\n\nEra uma vez um livro sem capa.")
    assert looks_like_cover(page) is False
    doc.close()


def test_looks_like_cover_dark_background_is_true():
    doc = fitz.open()
    page = doc.new_page(width=400, height=600)
    page.draw_rect(page.rect, color=(0.1, 0.15, 0.25), fill=(0.1, 0.15, 0.25))
    page.insert_text((50, 200), "Capa Escura", color=(1, 1, 1))
    assert looks_like_cover(page) is True
    doc.close()


def test_cover_meta_roundtrip(tmp_path):
    book = tmp_path / "livro.pdf"
    book.write_bytes(b"%PDF-1.4 test")

    cache = cover_cache_file(str(book), covers_dir=tmp_path)
    assert cache.parent == tmp_path
    assert cache.suffix == ".png"

    set_cover_meta(str(book), mode="auto", source="generated", covers_dir=tmp_path)
    assert get_cover_meta(str(book), covers_dir=tmp_path) == {
        "mode": "auto",
        "source": "generated",
    }

    remove_cover_meta(str(book), covers_dir=tmp_path)
    assert get_cover_meta(str(book), covers_dir=tmp_path) == {}


def test_render_generated_cover_deterministic():
    from PySide6.QtWidgets import QApplication

    from ui.library_view import _DPR, COVER_H, COVER_W, render_generated_cover

    _app = QApplication.instance() or QApplication([])
    img1 = render_generated_cover("O Senhor dos Anéis", "J. R. R. Tolkien")
    img2 = render_generated_cover("O Senhor dos Anéis", "J. R. R. Tolkien")

    assert not img1.isNull()
    assert img1.width() == int(COVER_W * _DPR)
    assert img1.height() == int(COVER_H * _DPR)
    assert img1 == img2


def test_clean_book_title_strips_leading_number_and_underscores():
    from ui.topbar import clean_book_title

    assert clean_book_title("03_Descartes_Meditations.pdf") == "Descartes Meditations"
    assert clean_book_title("Plato_Apology_Socrates.pdf") == "Plato Apology Socrates"
    assert clean_book_title("01 - Dom Casmurro.pdf") == "Dom Casmurro"
    assert clean_book_title("02. A República_ed2.pdf") == "A República"
    assert clean_book_title("1984.pdf") == "1984"
