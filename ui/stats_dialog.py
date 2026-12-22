"""ui/stats_dialog.py — janela de estatísticas e histórico de leitura."""
from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QVBoxLayout,
)

import data.history as hist
import data.library as lib
from config import C
from core.stats import compute_reading_stats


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
        self.setMinimumSize(460, 440)
        self.resize(520, 500)

        stats = compute_reading_stats(hist.all_sessions(), lib.all_books())

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)

        title = QLabel("Seu progresso de leitura")
        title.setStyleSheet(f"color: {C['text']}; font-size: 16px; font-weight: 600;")
        lay.addWidget(title)

        cards = QHBoxLayout()
        cards.setSpacing(10)
        cards.addWidget(_stat_card("Tempo total", stats["total_formatted"]))
        cards.addWidget(_stat_card("Sessões", str(stats["session_count"])))
        cards.addWidget(_stat_card("Concluídos", f"{stats['finished_books']} / {stats['total_books']}"))
        lay.addLayout(cards)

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
