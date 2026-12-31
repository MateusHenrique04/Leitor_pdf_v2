"""
core/stats.py — agregação pura das estatísticas de leitura.
Sem dependência de UI para poder ser testado diretamente com pytest.
"""
from __future__ import annotations

import datetime
from collections import defaultdict

from core.duration import format_hms


def _parse_session_date(start_str: str) -> datetime.date | None:
    raw = str(start_str or "").strip()
    if not raw:
        return None
    for fmt in ("%d/%m/%Y %H:%M", "%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.datetime.strptime(raw[:len(fmt) + 2].strip(), fmt).date()
        except ValueError:
            continue
    try:
        return datetime.date.fromisoformat(raw[:10])
    except ValueError:
        return None


def compute_streak_and_heatmap(
    sessions: list[dict],
    daily_goal_minutes: int = 20,
    *,
    days: int = 84,
    today: datetime.date | None = None,
) -> dict:
    """Calcula minutos lidos hoje, sequência (streak) atual/máxima e heatmap
    dos últimos `days` dias (múltiplo de 7 para grade de semanas)."""
    ref = today or datetime.date.today()
    goal_secs = max(60, int(daily_goal_minutes) * 60)
    by_day: dict[datetime.date, float] = defaultdict(float)

    for s in sessions:
        if not isinstance(s, dict):
            continue
        secs = float(s.get("seconds") or 0.0)
        if secs <= 0:
            continue
        d = _parse_session_date(s.get("start") or "")
        if d is not None:
            by_day[d] += secs

    today_secs = by_day.get(ref, 0.0)

    # Streak atual: conta a partir de hoje (ou de ontem se hoje ainda não bateu)
    cur_streak = 0
    cursor = ref if today_secs >= goal_secs else (ref - datetime.timedelta(days=1))
    while by_day.get(cursor, 0.0) >= goal_secs:
        cur_streak += 1
        cursor -= datetime.timedelta(days=1)

    # Maior streak histórico
    qualifying = sorted(d for d, secs in by_day.items() if secs >= goal_secs)
    best_streak = 0
    run = 0
    prev = None
    for d in qualifying:
        if prev is not None and (d - prev).days == 1:
            run += 1
        else:
            run = 1
        best_streak = max(best_streak, run)
        prev = d

    heatmap = []
    start_day = ref - datetime.timedelta(days=days - 1)
    for offset in range(days):
        d = start_day + datetime.timedelta(days=offset)
        mins = by_day.get(d, 0.0) / 60.0
        level = 0
        if mins > 0:
            ratio = (mins * 60.0) / goal_secs
            level = 1 if ratio < 0.5 else (2 if ratio < 1.0 else (3 if ratio < 1.8 else 4))
        heatmap.append({"date": d.isoformat(), "minutes": round(mins, 1), "level": level})

    return {
        "today_minutes": round(today_secs / 60.0, 1),
        "goal_minutes": max(1, int(daily_goal_minutes)),
        "goal_pct": min(100, int(round((today_secs / goal_secs) * 100))),
        "current_streak": cur_streak,
        "best_streak": best_streak,
        "heatmap": heatmap,
    }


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
