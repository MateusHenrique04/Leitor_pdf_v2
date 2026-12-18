"""ui/sidebar.py — barra lateral com o Sumário do livro aberto.

A lista de livros saiu daqui: agora é a tela em grade de ui/library_view.py
(Ctrl+B). Os sinais e métodos antigos da biblioteca ficam como "atalhos
vazios" só para não quebrar código que ainda os referencie; pode apagá-los
depois de conferir com `grep -rn "sidebar\\." ui/`.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ui.toc_window import configure_toc_tree, populate_toc_tree

SIDEBAR_WIDTH = 240


class Sidebar(QWidget):
    toc_page_chosen = Signal(int)       # página do sumário, base 1

    # — legado (biblioteca agora é ui/library_view.py) ——————
    open_clicked = Signal()
    book_selected = Signal(str)
    book_removed = Signal(str)
    tab_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedWidth(SIDEBAR_WIDTH)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header = QLabel("SUMÁRIO")
        header.setObjectName("sectionLabel")
        header.setContentsMargins(14, 12, 14, 8)
        root.addWidget(header)

        sep = QFrame()
        sep.setObjectName("separator")
        sep.setFixedHeight(1)
        root.addWidget(sep)

        self._toc_tree = QTreeWidget()
        self._toc_tree.setObjectName("tocTree")
        configure_toc_tree(self._toc_tree)
        self._toc_tree.itemClicked.connect(self._on_toc_click)
        root.addWidget(self._toc_tree, 1)

        self._toc_empty = QLabel("Nenhum livro aberto.")
        self._toc_empty.setObjectName("muted")
        self._toc_empty.setWordWrap(True)
        self._toc_empty.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self._toc_empty.setContentsMargins(14, 12, 14, 0)
        root.addWidget(self._toc_empty)
        self._toc_tree.setVisible(False)

    # — internos ——————————————————————————————————————————
    def _on_toc_click(self, item: QTreeWidgetItem, _col: int):
        page = item.data(0, Qt.ItemDataRole.UserRole)
        if page:
            self.toc_page_chosen.emit(int(page))

    # — API ——————————————————————————————————————————————
    def show_panel(self, name: str = "toc"):
        """Compatibilidade: só existe o painel do sumário."""

    def set_toc(self, toc, has_book: bool = True):
        if toc:
            populate_toc_tree(self._toc_tree, toc)
            self._toc_tree.setVisible(True)
            self._toc_empty.setVisible(False)
            return
        self._toc_tree.clear()
        self._toc_tree.setVisible(False)
        self._toc_empty.setText(
            "Este PDF não possui sumário embutido (marcadores/bookmarks)."
            if has_book else "Nenhum livro aberto.")
        self._toc_empty.setVisible(True)

    # — legado ——————————————————————————————————————————————
    def current_tab(self) -> str:
        return "Lendo"

    def set_books(self, books):
        pass
