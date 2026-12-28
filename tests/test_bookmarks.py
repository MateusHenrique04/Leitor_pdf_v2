"""Testes unitários de data/bookmarks.py."""
import config
import data.bookmarks as bookmarks


def test_bookmarks_toggle_and_persistence(tmp_path, monkeypatch):
    bm_file = tmp_path / "bookmarks.json"
    monkeypatch.setattr(config, "BOOKMARKS_FILE", bm_file)
    bookmarks.reload()
    try:
        book = "/tmp/livro.pdf"
        assert bookmarks.for_book(book) == []
        assert not bookmarks.has_bookmark(book, 2)

        assert bookmarks.toggle(book, 5) is True
        assert bookmarks.toggle(book, 1) is True
        assert bookmarks.for_book(book) == [1, 5]
        assert bookmarks.has_bookmark(book, 5)

        bookmarks.reload()
        assert bookmarks.for_book(book) == [1, 5]

        assert bookmarks.toggle(book, 1) is False
        assert bookmarks.for_book(book) == [5]

        bookmarks.remove_book(book)
        assert bookmarks.for_book(book) == []
    finally:
        bookmarks.reload()
