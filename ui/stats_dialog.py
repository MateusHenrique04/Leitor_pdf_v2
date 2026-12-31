"""ui/stats_dialog.py — janela de estatísticas e histórico de leitura."""
from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

import data.history as hist
import data.library as lib
import data.prefs as prefs
from config import C
from core.stats import compute_reading_stats, compute_streak_and_heatmap


def _stat_card(label: str, value: str) -> QFrame:
    card = QFrame()
    card.setStyleSheet(
        f"QFrame {{ background: {C['panel_alt']};"
        f" border: 1px solid {C['border_soft']}; border-radius: 10px; }}"
    )
    lay = QVBoxLayout(card)
    lay.setContentsMargins(14, 10, 14, 10)
    lay.setSpacing(2)

    val_lbl = QLabel(value)
    val_lbl.setStyleSheet(f"color: {C['accent_text']}; font-size: 18px; font-weight: 700; border: none;")
    val_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

    txt_lbl = QLabel(label)
    txt_lbl.setStyleSheet(f"color: {C['text_dim']}; font-size: 11px; border: none;")
    txt_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

    lay.addWidget(val_lbl)
    lay.addWidget(txt_lbl)
    return card


class StatsDialog(QDialog):
    """Exibe resumo acumulado e sessões recentes salvas em `history.json`."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Estatísticas de leitura")
        self.setMinimumSize(520, 560)
        self.resize(580, 620)

        sessions = hist.all_sessions()
        stats = compute_reading_stats(sessions, lib.all_books())
        goal_min = int(prefs.get_all().get("daily_goal_minutes") or 20)
        streak = compute_streak_and_heatmap(sessions, daily_goal_minutes=goal_min)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)

        title = QLabel("Seu progresso de leitura")
        title.setStyleSheet(f"color: {C['text']}; font-size: 16px; font-weight: 600;")
        lay.addWidget(title)

        cards = QHBoxLayout()
        cards.setSpacing(10)
        cards.addWidget(_stat_card("Tempo total", stats["total_formatted"]))
        cards.addWidget(_stat_card("Sequência", f"{streak['current_streak']} d (máx {streak['best_streak']})"))
        cards.addWidget(_stat_card("Sessões", str(stats["session_count"])))
        cards.addWidget(_stat_card("Concluídos", f"{stats['finished_books']} / {stats['total_books']}"))
        lay.addLayout(cards)

        # Meta diária configurável
        goal_row = QHBoxLayout()
        goal_row.setSpacing(8)
        self._goal_lbl = QLabel(
            f"Meta diária: {streak['today_minutes']:.0f} / {streak['goal_minutes']} min ({streak['goal_pct']}%)"
        )
        self._goal_lbl.setObjectName("muted")
        self._goal_spin = QSpinBox()
        self._goal_spin.setRange(5, 360)
        self._goal_spin.setSingleStep(5)
        self._goal_spin.setSuffix(" min/dia")
        self._goal_spin.setValue(goal_min)
        self._goal_spin.valueChanged.connect(lambda v: self._update_goal(v, sessions))
        goal_row.addWidget(self._goal_lbl, 1)
        goal_row.addWidget(self._goal_spin)
        lay.addLayout(goal_row)

        self._goal_bar = QProgressBar()
        self._goal_bar.setRange(0, 100)
        self._goal_bar.setValue(streak["goal_pct"])
        self._goal_bar.setTextVisible(False)
        self._goal_bar.setFixedHeight(8)
        lay.addWidget(self._goal_bar)

        # Calendário Heatmap (últimas 12 semanas = 84 dias)
        hm_lbl = QLabel("Atividade nos últimos 84 dias")
        hm_lbl.setObjectName("muted")
        lay.addWidget(hm_lbl)

        self._hm_frame = QFrame()
        self._hm_grid = QGridLayout(self._hm_frame)
        self._hm_grid.setContentsMargins(6, 6, 6, 6)
        self._hm_grid.setSpacing(3)
        self._render_heatmap(streak["heatmap"])
        lay.addWidget(self._hm_frame)

        books_lbl = QLabel("Tempo por livro")
        books_lbl.setObjectName("muted")
        lay.addWidget(books_lbl)

        books_list = QListWidget()
        books_list.setMaximumHeight(130)
        if stats["top_books"]:
            for item in stats["top_books"]:
                name = os.path.splitext(item["book"])[0]
                books_list.addItem(f"{item['formatted']}  —  {name}")
        else:
            books_list.addItem("Nenhuma sessão registrada ainda.")
        lay.addWidget(books_list)

        recent_lbl = QLabel("Sessões recentes")
        recent_lbl.setObjectName("muted")
        lay.addWidget(recent_lbl)

        recent_list = QListWidget()
        if stats["recent_sessions"]:
            for s in stats["recent_sessions"]:
                book = os.path.splitext(str(s.get("book") or ""))[0]
                start = s.get("start") or ""
                dur = s.get("duration") or ""
                recent_list.addItem(f"{start}  ·  {dur}  —  {book}")
        else:
            recent_list.addItem("Comece a ler um livro para registrar sessões.")
        lay.addWidget(recent_list, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        close_btn = QPushButton("Fechar")
        close_btn.setObjectName("ghost")
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(close_btn)
        lay.addLayout(btn_row)

    def _update_goal(self, minutes: int, sessions: list[dict]):
        prefs.set_value("daily_goal_minutes", int(minutes))
        streak = compute_streak_and_heatmap(sessions, daily_goal_minutes=minutes)
        self._goal_lbl.setText(
            f"Meta diária: {streak['today_minutes']:.0f} / {streak['goal_minutes']} min ({streak['goal_pct']}%)"
        )
        self._goal_bar.setValue(streak["goal_pct"])
        self._render_heatmap(streak["heatmap"])

    def _render_heatmap(self, cells: list[dict]):
        while self._hm_grid.count():
            item = self._hm_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        palette = {
            0: C["panel_alt"],
            1: "#5A4414",
            2: "#8F6A1C",
            3: "#C48F26",
            4: C["accent_hot"],
        }
        for idx, cell in enumerate(cells):
            col = idx // 7
            row = idx % 7
            box = QFrame()
            box.setFixedSize(14, 14)
            color = palette.get(int(cell.get("level") or 0), C["panel_alt"])
            box.setStyleSheet(f"background: {color}; border-radius: 3px;")
            box.setToolTip(f"{cell['date']}: {cell['minutes']} min")
            self._hm_grid.addWidget(box, row, col)
