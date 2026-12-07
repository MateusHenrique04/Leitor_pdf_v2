"""
ui/topbar.py — menu + barra de ferramentas fina (estilo leitor de PDF de desktop).

    Arquivo  Exibir  Leitura  Grifos  Ajuda
    Título do livro …   ‹ [11] / 89 ›  │ − 100% + LARGURA │ 🔍 ✎ │ ⛶

TopChrome junta o menu e a barra de ferramentas num só bloco, para que o
SideDock recolha/abra os dois juntos no modo leitura.
"""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIntValidator
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenuBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from config import C
from ui.icons import icon
from ui.widgets import ElidedLabel


def _tool_button(ic: str, tip: str, checkable: bool = False) -> QPushButton:
    b = QPushButton()
    b.setObjectName("flat")
    b.setIcon(icon(ic, C["text_soft"]))
    b.setIconSize(QSize(15, 15))
    b.setFixedSize(28, 26)
    b.setToolTip(tip)
    b.setCheckable(checkable)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    return b


def _vsep() -> QFrame:
    s = QFrame()
    s.setObjectName("vsep")
    s.setFixedSize(1, 18)
    return s


class TopBar(QFrame):
    zoom_in = Signal()
    zoom_out = Signal()
    toggle_fit = Signal()
    toggle_reading = Signal()
    prev_page = Signal()
    next_page = Signal()
    search_clicked = Signal()
    select_toggled = Signal(bool)
    page_committed = Signal(int)   # número da página, base 1

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("topbar")
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 4, 8, 4)
        row.setSpacing(2)

        self._title = ElidedLabel("Nenhum livro aberto")
        self._title.setObjectName("bookTitle")
        row.addWidget(self._title, 1)

        # ── Página ──────────────────────────────────────
        self._btn_prev = _tool_button("chev_left", "Página anterior  (Ctrl+←)")
        self._btn_prev.clicked.connect(self.prev_page)
        self._page_edit = QLineEdit()
        self._page_edit.setObjectName("pageEdit")
        self._page_edit.setFixedWidth(46)
        self._page_edit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._page_edit.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self._page_edit.setToolTip("Ir para a página  (digite e tecle Enter)")
        self._validator = QIntValidator(1, 1, self)
        self._page_edit.setValidator(self._validator)
        self._page_edit.setEnabled(False)
        self._page_edit.returnPressed.connect(self._commit_page)
        self._page_edit.editingFinished.connect(self._restore_page_text)
        self._page_total = QLabel("/ –")
        self._page_total.setObjectName("muted")
        self._page_total.setMinimumWidth(34)
        self._btn_next = _tool_button("chev_right", "Próxima página  (Ctrl+→)")
        self._btn_next.clicked.connect(self.next_page)
        self._page = 0
        for w in (self._btn_prev, self._page_edit, self._page_total, self._btn_next):
            row.addWidget(w)

        row.addSpacing(6)
        row.addWidget(_vsep())
        row.addSpacing(6)

        # ── Zoom ────────────────────────────────────────
        self._btn_out = _tool_button("minus", "Diminuir zoom  (−)")
        self._btn_out.clicked.connect(self.zoom_out)
        self._zoom_lbl = QLabel("100%")
        self._zoom_lbl.setObjectName("muted")
        self._zoom_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._zoom_lbl.setFixedWidth(42)
        self._btn_in = _tool_button("plus", "Aumentar zoom  (+)")
        self._btn_in.clicked.connect(self.zoom_in)
        self._fit_btn = QPushButton("LARGURA")
        self._fit_btn.setObjectName("flat")
        self._fit_btn.setFixedHeight(26)
        self._fit_btn.setToolTip("Alternar ajuste: largura ⇄ página inteira")
        self._fit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._fit_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._fit_btn.clicked.connect(self.toggle_fit)
        for w in (self._btn_out, self._zoom_lbl, self._btn_in, self._fit_btn):
            row.addWidget(w)

        row.addSpacing(6)
        row.addWidget(_vsep())
        row.addSpacing(6)

        # ── Ferramentas ─────────────────────────────────
        self._btn_search = _tool_button("search", "Buscar no documento  (Ctrl+F)")
        self._btn_search.clicked.connect(self.search_clicked)
        self._btn_select = _tool_button("pencil", "Selecionar trecho para grifar",
                                        checkable=True)
        self._btn_select.toggled.connect(self._on_select_toggled)
        row.addWidget(self._btn_search)
        row.addWidget(self._btn_select)

        row.addSpacing(6)
        row.addWidget(_vsep())
        row.addSpacing(6)

        self._reading_btn = _tool_button("expand", "Modo leitura  (Tab)", checkable=True)
        self._reading_btn.clicked.connect(self.toggle_reading)
        row.addWidget(self._reading_btn)

    # — internos ——————————————————————————————————————————
    def _commit_page(self):
        text = self._page_edit.text().strip()
        if text.isdigit():
            self._page_edit.clearFocus()
            self.page_committed.emit(int(text))

    def _restore_page_text(self):
        # Saiu do campo sem confirmar: volta ao número da página atual.
        self._page_edit.setText(str(self._page) if self._page else "")

    def _on_select_toggled(self, on: bool):
        self._btn_select.setIcon(icon("pencil", C["red_text"] if on else C["text_soft"]))
        self.select_toggled.emit(on)

    # — API ——————————————————————————————————————————————
    def set_title(self, text: str):
        self._title.setText(text)

    def set_page(self, page_1based: int, total: int):
        self._page = page_1based if total else 0
        self._page_total.setText(f"/ {total}" if total else "/ –")
        if not self._page_edit.hasFocus():
            self._page_edit.setText(str(page_1based) if total else "")

    def clear_page(self):
        self._page = 0
        self._page_edit.clear()
        self._page_edit.setEnabled(False)
        self._page_total.setText("/ –")

    def set_page_range(self, total: int):
        self._validator.setRange(1, max(1, total))
        self._page_edit.setEnabled(total > 0)

    def set_zoom_text(self, zoom: float):
        self._zoom_lbl.setText(f"{int(round(zoom * 100))}%")

    def set_fit_text(self, mode: str):
        self._fit_btn.setText("LARGURA" if mode == "largura" else "PÁGINA")

    def set_select_mode(self, on: bool):
        self._btn_select.blockSignals(True)
        self._btn_select.setChecked(on)
        self._btn_select.blockSignals(False)
        self._btn_select.setIcon(icon("pencil", C["red_text"] if on else C["text_soft"]))

    def set_reading_active(self, active: bool):
        self._reading_btn.setChecked(active)
        self._reading_btn.setIcon(
            icon("expand", C["red_text"] if active else C["text_soft"]))


class TopChrome(QWidget):
    """Menu + barra de ferramentas, empilhados. É isto que o dock superior
    recolhe no modo leitura."""

    def __init__(self, menubar: QMenuBar, topbar: TopBar, parent=None):
        super().__init__(parent)
        self.setObjectName("chrome")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(menubar)
        lay.addWidget(topbar)
