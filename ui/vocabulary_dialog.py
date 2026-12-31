"""
ui/vocabulary_dialog.py — diálogo para visualizar, buscar, remover e exportar
o vocabulário salvo pelo usuário no dicionário/tradutor.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

import data.vocabulary as vocab
from ui.widgets import ask_yes_no


class VocabularyDialog(QDialog):
    """Gerenciador visual das palavras e trechos salvos em `vocabulary.json`."""

    def __init__(self, parent=None, on_export=None, on_review=None):
        super().__init__(parent)
        self._on_export = on_export
        self._on_review = on_review
        self.setWindowTitle("Vocabulário salvo")
        self.setMinimumSize(540, 440)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)

        head = QHBoxLayout()
        title = QLabel("Vocabulário salvo")
        title.setStyleSheet("font-size: 16px; font-weight: 700;")
        self._count_lbl = QLabel("")
        self._count_lbl.setObjectName("muted")
        head.addWidget(title)
        head.addWidget(self._count_lbl)
        head.addStretch(1)
        lay.addLayout(head)

        self._search = QLineEdit()
        self._search.setPlaceholderText("Filtrar por palavra ou tradução…")
        self._search.setClearButtonEnabled(True)
        self._search.textChanged.connect(self._refresh)
        lay.addWidget(self._search)

        self._list = QListWidget()
        self._list.itemSelectionChanged.connect(self._sync_buttons)
        lay.addWidget(self._list, 1)

        btns = QHBoxLayout()
        self._btn_remove = QPushButton("Remover selecionada")
        self._btn_remove.setObjectName("ghost")
        self._btn_remove.clicked.connect(self._remove_selected)

        self._btn_clear = QPushButton("Limpar tudo")
        self._btn_clear.setObjectName("ghost")
        self._btn_clear.clicked.connect(self._clear_all)

        self._btn_review = QPushButton("Revisar (Flashcards)")
        self._btn_review.setObjectName("primary")
        self._btn_review.clicked.connect(self._review_clicked)

        self._btn_export = QPushButton("Exportar Anki…")
        self._btn_export.setObjectName("ghost")
        self._btn_export.clicked.connect(self._export_clicked)

        btn_close = QPushButton("Fechar")
        btn_close.clicked.connect(self.accept)

        btns.addWidget(self._btn_remove)
        btns.addWidget(self._btn_clear)
        btns.addStretch(1)
        btns.addWidget(self._btn_review)
        btns.addWidget(self._btn_export)
        btns.addWidget(btn_close)
        lay.addLayout(btns)

        self._refresh()

    def _refresh(self):
        self._list.clear()
        q = self._search.text().strip().lower()
        entries = vocab.all_entries()
        visible = 0
        for e in entries:
            entry_id = str(e.get("id") or "")
            term = str(e.get("term") or "")
            trans = str(e.get("translation") or "")
            lang = str(e.get("source_lang") or "")
            book = str(e.get("book") or "")
            if q and q not in term.lower() and q not in trans.lower() and q not in book.lower():
                continue
            visible += 1
            meta = f" [{lang}]" if lang else ""
            book_part = f" — {book}" if book else ""
            it = QListWidgetItem(f"{term}{meta}  →  {trans}{book_part}")
            it.setData(Qt.ItemDataRole.UserRole, entry_id)
            self._list.addItem(it)

        total = len(entries)
        if q:
            self._count_lbl.setText(f"({visible} de {total})")
        else:
            self._count_lbl.setText(f"({total} item" + ("" if total == 1 else "ns") + ")")
        self._btn_clear.setEnabled(total > 0)
        self._btn_review.setEnabled(total > 0)
        self._btn_export.setEnabled(total > 0)
        self._sync_buttons()

    def _sync_buttons(self):
        self._btn_remove.setEnabled(bool(self._list.selectedItems()))

    def _remove_selected(self):
        items = self._list.selectedItems()
        if not items:
            return
        entry_id = items[0].data(Qt.ItemDataRole.UserRole)
        if entry_id:
            vocab.remove_entry(entry_id)
            self._refresh()

    def _clear_all(self):
        if not vocab.all_entries():
            return
        if ask_yes_no(self, "Limpar vocabulário", "Remover todas as palavras salvas?"):
            vocab.clear()
            self._refresh()

    def _review_clicked(self):
        if callable(self._on_review):
            self._on_review()
            self._refresh()

    def _export_clicked(self):
        if callable(self._on_export):
            self._on_export()
