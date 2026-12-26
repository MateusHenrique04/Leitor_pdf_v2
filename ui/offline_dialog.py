"""
ui/offline_dialog.py — diálogo para visualizar e excluir áudios offline por livro.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from config import C
from core.offline_audio import (
    clear_orphan_offline_audio,
    delete_book_offline_audio,
    list_offline_books,
    orphan_offline_stats,
)
from ui.widgets import ask_yes_no


def format_size_mb(num_bytes: int) -> str:
    mb = num_bytes / (1024 * 1024)
    if mb < 0.1 and num_bytes > 0:
        return f"{num_bytes / 1024:.0f} KB"
    return f"{mb:.1f} MB".replace(".", ",")


class OfflineBooksDialog(QDialog):
    """Lista livros com áudio offline baixado e permite excluir cada um."""

    def __init__(self, parent=None, *, on_changed=None):
        super().__init__(parent)
        self._on_changed = on_changed
        self.setWindowTitle("Livros offline")
        self.setMinimumSize(460, 320)
        self.resize(520, 400)
        self.setModal(True)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        title = QLabel("Áudio offline baixado")
        title.setStyleSheet(f"font-size: 16px; font-weight: 600; color: {C['text']};")
        root.addWidget(title)

        self._summary = QLabel("")
        self._summary.setStyleSheet(f"color: {C['text_dim']};")
        root.addWidget(self._summary)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._list_host = QWidget()
        self._list_lay = QVBoxLayout(self._list_host)
        self._list_lay.setContentsMargins(0, 0, 0, 0)
        self._list_lay.setSpacing(8)
        scroll.setWidget(self._list_host)
        root.addWidget(scroll, 1)

        footer = QHBoxLayout()
        footer.addStretch(1)
        close_btn = QPushButton("Fechar")
        close_btn.clicked.connect(self.accept)
        footer.addWidget(close_btn)
        root.addLayout(footer)

        self._rebuild()

    def _clear_rows(self):
        while self._list_lay.count():
            item = self._list_lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def _add_row(self, title: str, subtitle: str, on_delete):
        card = QFrame()
        card.setStyleSheet(
            f"QFrame {{ background: {C['panel_alt']}; border: 1px solid {C['border']}; border-radius: 8px; }}"
        )
        lay = QHBoxLayout(card)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(10)

        info = QVBoxLayout()
        info.setSpacing(2)
        name_lbl = QLabel(title)
        name_lbl.setStyleSheet(f"color: {C['text']}; font-weight: 600; border: none; background: transparent;")
        name_lbl.setWordWrap(True)
        sub_lbl = QLabel(subtitle)
        sub_lbl.setStyleSheet(f"color: {C['text_dim']}; font-size: 12px; border: none; background: transparent;")
        info.addWidget(name_lbl)
        info.addWidget(sub_lbl)
        lay.addLayout(info, 1)

        del_btn = QPushButton("Excluir")
        del_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        del_btn.setStyleSheet(
            f"QPushButton {{ background: {C['red_deep']}; color: {C['red_text']}; "
            f"border: 1px solid {C['red']}; border-radius: 6px; padding: 5px 12px; font-weight: 600; }}"
            f"QPushButton:hover {{ background: {C['red']}; color: {C['on_red']}; }}"
        )
        del_btn.clicked.connect(on_delete)
        lay.addWidget(del_btn)
        self._list_lay.addWidget(card)

    def _rebuild(self):
        self._clear_rows()
        books = list_offline_books()
        orphan_count, orphan_bytes = orphan_offline_stats()
        total_bytes = sum(b["size_bytes"] for b in books) + orphan_bytes

        if not books and orphan_count == 0:
            self._summary.setText("Nenhum áudio offline salvo no momento.")
            empty = QLabel("Use o menu ⋯ → \"Baixar livro para offline (áudio)…\" para salvar um livro.")
            empty.setStyleSheet(f"color: {C['text_dim']}; padding: 18px 0;")
            empty.setWordWrap(True)
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._list_lay.addWidget(empty)
            self._list_lay.addStretch(1)
            return

        self._summary.setText(f"Espaço ocupado: {format_size_mb(total_bytes)}")

        for entry in books:
            path = entry["path"]
            name = entry["name"]
            sub = f"{entry['count']} trecho(s) · {format_size_mb(entry['size_bytes'])}"
            self._add_row(name, sub, lambda _=False, p=path, n=name: self._delete_book(p, n))

        if orphan_count > 0:
            sub = f"{orphan_count} trecho(s) sem índice (baixados antes da atualização) · {format_size_mb(orphan_bytes)}"
            self._add_row("Áudios offline antigos", sub, self._delete_orphans)

        self._list_lay.addStretch(1)

    def _delete_book(self, path: str, name: str):
        if not ask_yes_no(
            self,
            "Excluir áudio offline",
            f'Excluir o áudio offline de "{name}"?\n\nO arquivo PDF e o progresso não serão apagados.',
        ):
            return
        delete_book_offline_audio(path)
        self._rebuild()
        if self._on_changed is not None:
            self._on_changed()

    def _delete_orphans(self):
        if not ask_yes_no(
            self,
            "Excluir áudios offline antigos",
            "Excluir os áudios offline antigos sem índice?\n\nOs arquivos PDF e os livros baixados com índice não serão afetados.",
        ):
            return
        clear_orphan_offline_audio()
        self._rebuild()
        if self._on_changed is not None:
            self._on_changed()
