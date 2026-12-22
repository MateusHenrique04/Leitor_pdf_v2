"""ui/statusbar.py — barra de status (rodapé): livro/página, foco e sessão."""
from __future__ import annotations

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel

from config import C
from ui.theme import mono_font


class StatusBar(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("statusbar")
        self.setFixedHeight(24)
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 0, 12, 0)
        row.setSpacing(18)

        self._book = QLabel("Nenhum livro aberto")
        self._book.setObjectName("statusText")
        self._focus = QLabel("")
        self._focus.setFont(mono_font(9, True))
        self._focus.setVisible(False)
        self._session = QLabel("sessão  00:00:00")
        self._session.setObjectName("statusText")
        self._session.setFont(mono_font(9))

        row.addWidget(self._book)
        row.addStretch(1)
        row.addWidget(self._focus)
        row.addWidget(self._session)

    # — API ——————————————————————————————————————————————
    def set_page(self, page_1based: int, total: int):
        if not total:
            self.clear_page()
            return
        pct = int(page_1based / total * 100)
        self._book.setText(f"Pág. {page_1based} / {total}   ·   {pct}% do livro")

    def clear_page(self):
        self._book.setText("Nenhum livro aberto")

    def set_session_text(self, text: str):
        self._session.setText(text)

    def set_focus_text(self, text: str, color: str | None = None):
        self._focus.setStyleSheet(f"color: {color or C['success']};")
        self._focus.setText(text)
        self._focus.setVisible(bool(text))
