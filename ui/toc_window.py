"""ui/toc_window.py — sumário (TOC) do PDF, num popup ancorado ao botão da barra superior."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont
from PySide6.QtWidgets import (
    QFrame,
    QHeaderView,
    QLabel,
    QMessageBox,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from config import C
from ui.widgets import show_popup_below


def configure_toc_tree(tree: QTreeWidget):
    tree.setHeaderHidden(True)
    tree.setColumnCount(2)
    tree.setIndentation(14)
    tree.setRootIsDecorated(True)
    tree.setEditTriggers(QTreeWidget.EditTrigger.NoEditTriggers)
    tree.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    header = tree.header()
    header.setStretchLastSection(False)
    header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
    header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)


def populate_toc_tree(tree: QTreeWidget, toc: list[tuple[int, str, int]]):
    """O PDF entrega uma lista plana (nível, título, página); a árvore é
    montada pelos níveis, e um nível "pulado" cai no pai mais próximo."""
    tree.clear()
    stack: list[tuple[int, QTreeWidgetItem]] = []
    bold = QFont()
    bold.setBold(True)
    for level, text, page in toc:
        item = QTreeWidgetItem([text, str(page)])
        item.setData(0, Qt.ItemDataRole.UserRole, page)
        item.setToolTip(0, text)
        item.setTextAlignment(1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        item.setForeground(1, QBrush(QColor(C["text_dim"])))
        if level == 1:
            item.setFont(0, bold)
        while stack and stack[-1][0] >= level:
            stack.pop()
        if stack:
            stack[-1][1].addChild(item)
        else:
            tree.addTopLevelItem(item)
        stack.append((level, item))
    tree.expandAll()


class TocPopup(QFrame):
    """Sumário em popup: abre sob o botão da barra superior e fecha ao
    escolher um capítulo ou clicar fora."""

    page_chosen = Signal(int)           # página, base 1

    def __init__(self, parent=None):
        super().__init__(parent, Qt.WindowType.Popup)
        self.setObjectName("popupPanel")
        self.setFixedSize(380, 480)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(4)

        head = QLabel("SUMÁRIO")
        head.setObjectName("sectionLabel")
        head.setContentsMargins(8, 6, 8, 2)
        lay.addWidget(head)

        self._tree = QTreeWidget()
        self._tree.setObjectName("tocTree")
        configure_toc_tree(self._tree)
        self._tree.itemClicked.connect(self._on_click)
        lay.addWidget(self._tree, 1)

        self._empty = QLabel("Nenhum livro aberto.")
        self._empty.setObjectName("muted")
        self._empty.setWordWrap(True)
        self._empty.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self._empty.setContentsMargins(8, 8, 8, 0)
        lay.addWidget(self._empty)
        self._tree.setVisible(False)

    def _on_click(self, item: QTreeWidgetItem, _col: int):
        page = item.data(0, Qt.ItemDataRole.UserRole)
        if page:
            self.hide()
            self.page_chosen.emit(int(page))

    def set_toc(self, toc, has_book: bool = True):
        if toc:
            populate_toc_tree(self._tree, toc)
            self._tree.setVisible(True)
            self._empty.setVisible(False)
            return
        self._tree.clear()
        self._tree.setVisible(False)
        self._empty.setText(
            "Este PDF não possui sumário embutido (marcadores/bookmarks)."
            if has_book else "Nenhum livro aberto.")
        self._empty.setVisible(True)

    def popup_below(self, anchor):
        show_popup_below(self, anchor)


class TocMixin:
    def _show_toc(self):
        """Abre o sumário embutido no PDF (popup sob o botão da barra superior)."""
        if not self.renderer:
            QMessageBox.information(self, "Sumário", "Nenhum livro aberto.")
            return
        self.toc_popup.popup_below(self.topbar.toc_button)

    def _load_toc(self):
        """Carrega o sumário do livro aberto no popup (ou limpa)."""
        toc = []
        if self.renderer:
            try:
                toc = self.renderer.get_toc() or []
            except Exception:
                toc = []
        self._toc_entries = toc
        self.toc_popup.set_toc(toc, has_book=self.renderer is not None)
        self._update_chapter_label()
        self._update_chapter_markers()

    def _update_chapter_markers(self):
        tl = getattr(self, "_timeline", None)
        toc = getattr(self, "_toc_entries", None) or []
        if tl is None or not tl.total_seconds or not toc:
            self.transport.set_chapters([])
            return
        markers = []
        for lvl, title, page in toc:
            if lvl <= 2 and page >= 1:
                sec = tl.seconds_at(max(0, page - 1), 0.0)
                markers.append((sec / tl.total_seconds, title.strip()))
        self.transport.set_chapters(markers)

    def _chapter_for_page(self, page_1based: int) -> str:
        """Retorna o título do capítulo mais próximo anterior/igual à página."""
        toc = getattr(self, "_toc_entries", None) or []
        best = ""
        for _lvl, title, p in toc:
            if p <= page_1based:
                best = title.strip()
            else:
                break
        return best

    def _update_chapter_label(self):
        if not getattr(self, "renderer", None):
            self.topbar.set_chapter("")
            return
        self.topbar.set_chapter(self._chapter_for_page(self.current_page + 1))

    def _goto_page_from_toc(self, page_1based: int):
        self.current_page = max(0, min(page_1based - 1, self.total_pages - 1))
        self.current_chunk_idx = 0
        self._follow_suppressed = False
        self._restart_loop()
