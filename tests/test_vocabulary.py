"""Testes de data/vocabulary.py — CRUD, deduplicação e exportação para Anki."""
import csv

import pytest

import config
import data.vocabulary as vocab


@pytest.fixture(autouse=True)
def _isolate_vocab(tmp_path, monkeypatch):
    vocab_file = tmp_path / "vocabulary.json"
    monkeypatch.setattr(config, "VOCABULARY_FILE", vocab_file)
    vocab.reload()
    yield
    vocab.reload()


def test_add_deduplicate_and_remove():
    assert vocab.add_entry("   ", "vazio") is None

    id1 = vocab.add_entry(
        "Serendipity",
        "serendipidade",
        context="A happy serendipity.",
        source_lang="en",
        book="book.epub",
    )
    assert id1 is not None

    # Mesma palavra (case-insensitive) + mesmo idioma de destino → atualiza em vez de duplicar
    id2 = vocab.add_entry("serendipity", "acaso feliz", source_lang="en")
    assert id2 == id1

    entries = vocab.all_entries()
    assert len(entries) == 1
    assert entries[0]["translation"] == "acaso feliz"
    assert entries[0]["context"] == "A happy serendipity."

    assert vocab.remove_entry("id-inexistente") is False
    assert vocab.remove_entry(id1) is True
    assert vocab.all_entries() == []


def test_export_anki_csv(tmp_path):
    vocab.add_entry("apple", "maçã", context="I ate an apple.", source_lang="en")
    vocab.add_entry("livro", "book", target_lang="en", source_lang="pt-BR")

    out = tmp_path / "anki.tsv"
    count = vocab.export_anki_csv(out)
    assert count == 2

    rows = list(csv.reader(out.open(encoding="utf-8"), delimiter="\t"))
    assert len(rows) == 2
    assert rows[0][0] == "livro"
    assert rows[1][0] == "apple"
    assert "maçã" in rows[1][1]
    assert "I ate an apple." in rows[1][1]
    assert "lercomigo" in rows[1][2]
