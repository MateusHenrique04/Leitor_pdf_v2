"""Testes de core/stats.py — agregação de tempo, livros concluídos e recentes."""
from core.stats import compute_reading_stats


def test_compute_reading_stats_vazio():
    stats = compute_reading_stats([], {})
    assert stats["total_seconds"] == 0.0
    assert stats["session_count"] == 0
    assert stats["total_books"] == 0
    assert stats["finished_books"] == 0
    assert stats["top_books"] == []
    assert stats["recent_sessions"] == []


def test_compute_reading_stats_agrega_e_ordena():
    sessions = [
        {"start": "20/12/2026 09:00", "duration": "00h 10m 00s", "seconds": 600, "book": "A.pdf"},
        {"start": "21/12/2026 10:00", "duration": "00h 30m 00s", "seconds": 1800, "book": "B.pdf"},
        {"start": "22/12/2026 11:00", "duration": "00h 20m 00s", "seconds": 1200, "book": "A.pdf"},
        {"start": "22/12/2026 12:00", "duration": "invalido", "seconds": -10, "book": "C.pdf"},
    ]
    books = {
        "/a.pdf": {"finished": True},
        "/b.pdf": {"finished": False},
        "/c.pdf": {"finished": True},
    }
    stats = compute_reading_stats(sessions, books)
    assert stats["total_seconds"] == 3600.0
    assert stats["total_books"] == 3
    assert stats["finished_books"] == 2
    assert stats["top_books"][0]["book"] == "A.pdf"
    assert stats["top_books"][0]["seconds"] == 1800.0
    assert stats["top_books"][1]["book"] == "B.pdf"
    assert stats["recent_sessions"][0]["start"] == "22/12/2026 12:00"
