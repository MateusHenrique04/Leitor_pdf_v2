"""ui/toc_window.py — sumário (TOC) do PDF, mostrado na aba "Sumário" da lateral."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QFont
from PySide6.QtWidgets import QHeaderView, QMessageBox, QTreeWidget, QTreeWidgetItem

from config import C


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


class TocMixin:
    def _show_toc(self):
        """Mostra o sumário embutido no PDF (aba "Sumário" da lateral)."""
        if not self.renderer:
            QMessageBox.information(self, "Sumário", "Nenhum livro aberto.")
            return
        self._show_side_panel("toc")

    def _load_toc(self):
        """Carrega o sumário do livro aberto na lateral (ou limpa)."""
        toc = []
        if self.renderer:
            try:
                toc = self.renderer.get_toc() or []
            except Exception:
                toc = []
        self.sidebar.set_toc(toc, has_book=self.renderer is not None)

    def _goto_page_from_toc(self, page_1based: int):
        self.current_page = max(0, min(page_1based - 1, self.total_pages - 1))
        self.current_chunk_idx = 0
        self._follow_suppressed = False
        self._restart_loop()
