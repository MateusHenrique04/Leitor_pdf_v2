"""
core/stats.py — agregação pura das estatísticas de leitura.
Sem dependência de UI para poder ser testado diretamente com pytest.
"""
from __future__ import annotations

from collections import defaultdict

from core.duration import format_hms


def compute_reading_stats(sessions: list[dict], books: dict) -> dict:
    """Calcula resumo a partir de `history.all_sessions()` e `library.all_books()`."""
    total_seconds = 0.0
    by_book: dict[str, float] = defaultdict(float)

    for s in sessions:
        if not isinstance(s, dict):
            continue
        secs = float(s.get("seconds") or 0.0)
        if secs < 0:
            continue
        total_seconds += secs
        book = str(s.get("book") or "").strip()
        if book:
            by_book[book] += secs

    finished_count = sum(
        1 for meta in books.values()
        if isinstance(meta, dict) and meta.get("finished")
    )

    top_books = [
        {"book": name, "seconds": secs, "formatted": format_hms(secs)}
        for name, secs in sorted(by_book.items(), key=lambda kv: kv[1], reverse=True)
    ]

    recent = [s for s in reversed(sessions) if isinstance(s, dict)][:15]

    return {
        "total_seconds": total_seconds,
        "total_formatted": format_hms(total_seconds),
        "session_count": len([s for s in sessions if isinstance(s, dict)]),
        "total_books": len(books),
        "finished_books": finished_count,
        "top_books": top_books,
        "recent_sessions": recent,
    }
