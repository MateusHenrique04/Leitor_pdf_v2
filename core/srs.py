"""
core/srs.py — algoritmo de repetição espaçada (SM-2 simplificado) para revisão
de vocabulário (Flashcards) integrado ao Ler Comigo.

Qualidades (`quality`):
  0 = Errei     (reinicia intervalo para 1 dia)
  1 = Difícil   (intervalo curto / ease reduz)
  2 = Bom       (progressão normal: 1d → 3d → 6d → ...)
  3 = Fácil     (bônus de facilidade e intervalo maior)
"""
from __future__ import annotations

import datetime

_MIN_EASE = 1.3
_DEFAULT_EASE = 2.5


def is_due(entry: dict, now: datetime.datetime | None = None) -> bool:
    """Retorna True se o cartão deve ser revisado agora (nunca revisado ou vencido)."""
    next_iso = entry.get("srs_next")
    if not next_iso:
        return True
    try:
        due_dt = datetime.datetime.fromisoformat(str(next_iso))
    except ValueError:
        return True
    ref = now or datetime.datetime.now()
    return due_dt <= ref


def schedule_review(
    entry: dict,
    quality: int,
    *,
    now: datetime.datetime | None = None,
) -> dict:
    """Calcula e retorna os novos campos SRS (`srs_reps`, `srs_interval`,
    `srs_ease`, `srs_next`, `srs_last`) para `entry` conforme `quality` (0..3)."""
    q = max(0, min(3, int(quality)))
    ref = now or datetime.datetime.now()

    reps = int(entry.get("srs_reps") or 0)
    interval = float(entry.get("srs_interval") or 0.0)
    ease = float(entry.get("srs_ease") or _DEFAULT_EASE)

    if q == 0:
        reps = 0
        interval = 1.0
        ease = max(_MIN_EASE, ease - 0.20)
    else:
        if reps == 0:
            interval = 1.0 if q == 1 else (2.0 if q == 2 else 4.0)
        elif reps == 1:
            interval = 2.0 if q == 1 else (4.0 if q == 2 else 7.0)
        else:
            mult = 1.2 if q == 1 else (ease if q == 2 else ease * 1.3)
            interval = max(1.0, round(interval * mult, 1))
        reps += 1
        if q == 1:
            ease = max(_MIN_EASE, ease - 0.15)
        elif q == 3:
            ease = min(3.2, ease + 0.15)

    next_dt = ref + datetime.timedelta(days=interval)
    return {
        "srs_reps": reps,
        "srs_interval": round(interval, 1),
        "srs_ease": round(ease, 2),
        "srs_last": ref.isoformat(timespec="seconds"),
        "srs_next": next_dt.isoformat(timespec="seconds"),
    }
