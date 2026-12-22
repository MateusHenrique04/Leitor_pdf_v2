"""Testes de core/book_key.py — hash SHA-256 e cache atômico."""
import os

from core.book_key import book_key, book_key_cached


def test_book_key_deterministico(tmp_path):
    pdf = tmp_path / "livro.pdf"
    pdf.write_bytes(b"conteudo-de-teste")
    assert book_key(pdf) == book_key(pdf)
    assert len(book_key(pdf)) == 64


def test_book_key_cached_usa_cache_e_invalida_ao_mudar_mtime_ns(tmp_path):
    pdf = tmp_path / "livro.pdf"
    cache = tmp_path / "book_keys.json"
    pdf.write_bytes(b"aaaa")

    k1 = book_key_cached(pdf, cache)
    assert k1 == book_key(pdf)
    assert list(tmp_path.glob("*.tmp")) == []

    # Mesmo tamanho, conteúdo diferente e mtime_ns diferente
    st = pdf.stat()
    pdf.write_bytes(b"bbbb")
    os.utime(pdf, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000))

    k2 = book_key_cached(pdf, cache)
    assert k2 != k1
    assert k2 == book_key(pdf)
