"""ui/sidebar.py — barra lateral com abas: Biblioteca e Sumário."""
from __future__ import annotations

import os

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from config import C
from ui.icons import icon
from ui.toc_window import configure_toc_tree, populate_toc_tree
from ui.widgets import ElidedLabel

SIDEBAR_WIDTH = 240


class _BookRow(QFrame):
    open_requested = Signal(str)
    remove_requested = Signal(str)

    def __init__(self, path: str, meta: dict, parent=None):
        super().__init__(parent)
        self.setObjectName("bookRow")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._path = path

        total = meta.get("total_pages", 0)
        last = meta.get("last_page", 0)
        pct = (last / total) if total > 0 else 0.0

        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 5, 4, 6)
        lay.setSpacing(3)

        top = QHBoxLayout()
        top.setSpacing(6)
        name = ElidedLabel(os.path.basename(path))
        name.setObjectName("bookName")
        pct_lbl = QLabel(f"{int(pct * 100)}%")
        pct_lbl.setObjectName("bookPct")
        rm = QToolButton()
        rm.setObjectName("removeBook")
        rm.setIcon(icon("close", C["text_dim"]))
        rm.setIconSize(QSize(11, 11))
        rm.setToolTip("Remover da biblioteca")
        rm.setCursor(Qt.CursorShape.PointingHandCursor)
        rm.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        rm.clicked.connect(lambda: self.remove_requested.emit(self._path))
        top.addWidget(name, 1)
        top.addWidget(pct_lbl)
        top.addWidget(rm)
        lay.addLayout(top)

        bar = QProgressBar()
        bar.setObjectName("bookProgress")
        bar.setRange(0, 1000)
        bar.setValue(int(pct * 1000))
        bar.setTextVisible(False)
        lay.addWidget(bar)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.open_requested.emit(self._path)


class Sidebar(QWidget):
    open_clicked = Signal()
    book_selected = Signal(str)
    book_removed = Signal(str)
    tab_changed = Signal()              # Lendo / Lidos
    toc_page_chosen = Signal(int)       # página do sumário, base 1

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedWidth(SIDEBAR_WIDTH)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Abas do painel: Biblioteca | Sumário
        tabs = QHBoxLayout()
        tabs.setContentsMargins(8, 4, 8, 0)
        tabs.setSpacing(2)
        self._panel_group = QButtonGroup(self)
        self._panel_group.setExclusive(True)
        self._panel_btns: dict[str, QPushButton] = {}
        for key, label in (("library", "Biblioteca"), ("toc", "Sumário")):
            b = QPushButton(label)
            b.setObjectName("sideTab")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self._panel_group.addButton(b)
            tabs.addWidget(b)
            self._panel_btns[key] = b
        tabs.addStretch(1)
        self._panel_btns["library"].setChecked(True)
        root.addLayout(tabs)

        sep = QFrame()
        sep.setObjectName("separator")
        sep.setFixedHeight(1)
        root.addWidget(sep)

        self._stack = QStackedWidget()
        root.addWidget(self._stack, 1)
        self._stack.addWidget(self._build_library())
        self._stack.addWidget(self._build_toc())
        self._panel_btns["library"].clicked.connect(lambda: self.show_panel("library"))
        self._panel_btns["toc"].clicked.connect(lambda: self.show_panel("toc"))

    # — construção ————————————————————————————————————————
    def _build_library(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        add = QPushButton("  Abrir PDF…")
        add.setObjectName("ghost")
        add.setIcon(icon("folder", C["text_soft"]))
        add.setIconSize(QSize(15, 15))
        add.setCursor(Qt.CursorShape.PointingHandCursor)
        add.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        add.setToolTip("Abrir PDF  (Ctrl+O)")
        add.clicked.connect(self.open_clicked)
        holder = QVBoxLayout()
        holder.setContentsMargins(10, 10, 10, 8)
        holder.addWidget(add)
        lay.addLayout(holder)

        # Lendo / Lidos (controle segmentado)
        seg = QFrame()
        seg.setObjectName("segmented")
        seg_lay = QHBoxLayout(seg)
        seg_lay.setContentsMargins(2, 2, 2, 2)
        seg_lay.setSpacing(2)
        self._tab_group = QButtonGroup(self)
        self._tab_group.setExclusive(True)
        self._tabs: dict[str, QPushButton] = {}
        for label in ("Lendo", "Lidos"):
            b = QPushButton(label)
            b.setObjectName("seg")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self._tab_group.addButton(b)
            seg_lay.addWidget(b, 1)
            self._tabs[label] = b
        self._tabs["Lendo"].setChecked(True)
        self._tab_group.buttonClicked.connect(lambda _b: self.tab_changed.emit())
        seg_holder = QVBoxLayout()
        seg_holder.setContentsMargins(10, 0, 10, 6)
        seg_holder.addWidget(seg)
        lay.addLayout(seg_holder)

        self._list = QWidget()
        self._list_lay = QVBoxLayout(self._list)
        self._list_lay.setContentsMargins(6, 0, 6, 10)
        self._list_lay.setSpacing(1)
        self._list_lay.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(self._list)
        lay.addWidget(scroll, 1)
        return page

    def _build_toc(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        self._toc_tree = QTreeWidget()
        self._toc_tree.setObjectName("tocTree")
        configure_toc_tree(self._toc_tree)
        self._toc_tree.itemClicked.connect(self._on_toc_click)
        lay.addWidget(self._toc_tree, 1)

        self._toc_empty = QLabel("Nenhum livro aberto.")
        self._toc_empty.setObjectName("muted")
        self._toc_empty.setWordWrap(True)
        self._toc_empty.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self._toc_empty.setContentsMargins(14, 12, 14, 0)
        lay.addWidget(self._toc_empty)
        self._toc_tree.setVisible(False)
        return page

    # — internos ——————————————————————————————————————————
    def _on_toc_click(self, item: QTreeWidgetItem, _col: int):
        page = item.data(0, Qt.ItemDataRole.UserRole)
        if page:
            self.toc_page_chosen.emit(int(page))

    # — API ——————————————————————————————————————————————
    def show_panel(self, name: str):
        """name = "library" | "toc"."""
        if name not in self._panel_btns:
            return
        self._panel_btns[name].setChecked(True)
        self._stack.setCurrentIndex(0 if name == "library" else 1)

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

    def current_tab(self) -> str:
        return "Lidos" if self._tabs["Lidos"].isChecked() else "Lendo"

    def set_books(self, books: list[tuple[str, dict]]):
        # Esvazia (mantém o stretch final)
        while self._list_lay.count() > 1:
            item = self._list_lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        if not books:
            empty = QLabel("Nenhum livro.")
            empty.setObjectName("muted")
            empty.setContentsMargins(8, 8, 0, 0)
            self._list_lay.insertWidget(0, empty)
            return
        for i, (path, meta) in enumerate(books):
            row = _BookRow(path, meta)
            row.open_requested.connect(self.book_selected)
            row.remove_requested.connect(self.book_removed)
            self._list_lay.insertWidget(i, row)
