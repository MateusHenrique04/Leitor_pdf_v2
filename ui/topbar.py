"""
ui/topbar.py — menu + barra de ferramentas fina (estilo leitor de PDF de desktop).

    Arquivo  Exibir  Leitura  Grifos  Ajuda
    Título do livro …   ‹ [11] / 89 ›  │ − 100% + LARGURA │ 🔍 │ ⛶

TopChrome junta o menu e a barra de ferramentas num só bloco, para que o
SideDock recolha/abra os dois juntos no modo leitura.
"""
from __future__ import annotations

from PySide6.QtCore import QPoint, QSize, Qt, Signal
from PySide6.QtGui import QIntValidator
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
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
    library_clicked = Signal()
    zoom_in = Signal()
    zoom_out = Signal()
    toggle_fit = Signal()
    toggle_reading = Signal()
    prev_page = Signal()
    next_page = Signal()
    search_clicked = Signal()
    mark_toggled = Signal(bool)
    page_committed = Signal(int)   # número da página, base 1
    toc_clicked = Signal()
    highlights_clicked = Signal()
    finished_clicked = Signal()
    focus_clicked = Signal()
    auto_collapse_toggled = Signal(bool)
    sync_login_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("topbar")
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 4, 8, 4)
        row.setSpacing(2)

        self._btn_library = _tool_button("book", "Biblioteca  (Ctrl+B)")
        self._btn_library.clicked.connect(self.library_clicked)
        row.addWidget(self._btn_library)
        row.addSpacing(6)
        row.addWidget(_vsep())
        row.addSpacing(8)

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
        row.addWidget(self._btn_search)
        self.mark_button = _tool_button(
            "pencil", "Modo grifar: selecione para grifar na cor atual  (Ctrl+H liga/desliga, Esc sai)", checkable=True)
        self.mark_button.toggled.connect(self._on_mark_toggled)
        row.addWidget(self.mark_button)

        row.addSpacing(6)
        row.addWidget(_vsep())
        row.addSpacing(6)

        # ── Livro: sumário · grifos · lido · foco ───────
        # (antes ficavam nas barras laterais)
        self._finished = False
        self._focus_active = False
        self._auto_collapse = True
        self.toc_button = _tool_button("list", "Sumário do livro")
        self.toc_button.clicked.connect(self.toc_clicked)
        self.highlights_button = _tool_button("bookmark", "Grifos e notas")
        self.highlights_button.clicked.connect(self.highlights_clicked)
        self.finished_button = _tool_button("check", "Marcar como lido", checkable=True)
        self.finished_button.clicked.connect(self._on_finished_clicked)
        self.focus_button = _tool_button(
            "target", "Iniciar modo foco  (Ctrl+Shift+F)", checkable=True)
        self.focus_button.clicked.connect(self._on_focus_clicked)
        for w in (self.toc_button, self.highlights_button,
                  self.finished_button, self.focus_button):
            row.addWidget(w)
        self._focus_lbl = QLabel("")
        self._focus_lbl.setStyleSheet(f"color: {C['success']}; font-weight: 600;")
        self._focus_lbl.hide()
        row.addWidget(self._focus_lbl)
        self.set_book_open(False)

        row.addSpacing(6)
        row.addWidget(_vsep())
        row.addSpacing(6)

        self._more_btn = _tool_button("more", "Mais opções")
        self._more_btn.clicked.connect(self._open_more_menu)
        row.addWidget(self._more_btn)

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

    def _on_finished_clicked(self):
        self.finished_clicked.emit()
        # Quem decide o estado é o app (o clique só pede a troca).
        self.finished_button.setChecked(self._finished)

    def _on_focus_clicked(self):
        self.focus_clicked.emit()      # abre o diálogo, que o usuário pode cancelar
        self.focus_button.setChecked(self._focus_active)

    def _open_more_menu(self):
        menu = QMenu(self)
        auto = menu.addAction("Compactar a barra de reprodução ao ler")
        auto.setCheckable(True)
        auto.setChecked(self._auto_collapse)
        auto.setToolTip("Enquanto você lê, a barra de baixo encolhe; "
                        "encoste o mouse nela para reabrir.")
        auto.triggered.connect(self._on_auto_collapse)
        menu.addSeparator()
        menu.addAction("Sincronização…  (Ctrl+L)").triggered.connect(self.sync_login_clicked)
        pos = self._more_btn.mapToGlobal(
            QPoint(self._more_btn.width() - menu.sizeHint().width(),
                   self._more_btn.height() + 2))
        menu.exec(pos)

    def _on_auto_collapse(self, on: bool):
        self._auto_collapse = on
        self.auto_collapse_toggled.emit(on)

    def _on_mark_toggled(self, on: bool):
        self.mark_button.setIcon(icon("pencil", C["red_text"] if on else C["text_soft"]))
        self.mark_toggled.emit(on)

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

    def set_book_open(self, is_open: bool):
        """Sumário, grifos e "lido" só fazem sentido com um livro aberto."""
        for b in (self.toc_button, self.highlights_button, self.finished_button):
            b.setEnabled(is_open)

    def set_finished(self, finished: bool):
        self._finished = finished
        self.finished_button.setChecked(finished)
        self.finished_button.setIcon(icon("check", C["red_text"] if finished else C["text_soft"]))
        self.finished_button.setToolTip(
            "Livro lido — clique para marcar como não lido" if finished else "Marcar como lido")

    def set_focus_active(self, active: bool):
        self._focus_active = active
        self.focus_button.setChecked(active)
        self.focus_button.setIcon(icon("target", C["red_text"] if active else C["text_soft"]))
        self.focus_button.setToolTip(
            "Modo foco ativo — clique para cancelar  (Ctrl+Shift+F)" if active
            else "Iniciar modo foco  (Ctrl+Shift+F)")
        if not active:
            self.set_focus_text("")

    def set_focus_text(self, text: str):
        self._focus_lbl.setText(text)
        self._focus_lbl.setVisible(bool(text))

    def set_highlight_color(self, color_hex: str):
        """O ícone de grifos mostra a cor com que os novos grifos serão feitos."""
        self.highlights_button.setIcon(icon("bookmark", color_hex))

    def set_auto_collapse(self, on: bool):
        self._auto_collapse = on

    def set_zoom_text(self, zoom: float):
        self._zoom_lbl.setText(f"{int(round(zoom * 100))}%")

    def set_fit_text(self, mode: str):
        self._fit_btn.setText("LARGURA" if mode == "largura" else "PÁGINA")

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
