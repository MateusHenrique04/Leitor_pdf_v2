"""ui/highlights_popup.py — grifos e notas do livro, num popup ancorado ao botão
da barra superior (antes era a seção "Grifos" do painel direito)."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from config import HIGHLIGHT_COLORS, C
from ui.icons import icon
from ui.widgets import show_popup_below


def _action_button(text: str, ic: str | None = None, checkable: bool = False) -> QPushButton:
    b = QPushButton(("  " + text) if ic else text)
    b.setObjectName("ghost")
    b.setCheckable(checkable)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    if ic:
        b.setIcon(icon(ic, C["text_soft"]))
    return b


class HighlightsPopup(QFrame):
    color_changed = Signal(str)             # rótulo de HIGHLIGHT_COLORS
    clear_clicked = Signal()
    highlight_activated = Signal(int, str)  # página (base 1), id do grifo
    filter_changed = Signal()
    undo_clicked = Signal()
    export_clicked = Signal()

    def __init__(self, color_label: str, parent=None):
        super().__init__(parent, Qt.WindowType.Popup)
        self.setObjectName("popupPanel")
        self.setFixedWidth(340)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 14)
        lay.setSpacing(8)

        head = QLabel("GRIFOS")
        head.setObjectName("sectionLabel")
        lay.addWidget(head)

        crow = QHBoxLayout()
        crow.setSpacing(6)
        self._color_group = QButtonGroup(self)
        self._color_group.setExclusive(True)
        self._color_btns: dict[str, QPushButton] = {}
        color_qss = (
            f"QPushButton {{ background: transparent; border: 1px solid {C['border_soft']}; border-radius: 6px; }}"
            f"QPushButton:hover {{ background: {C['panel_alt3']}; }}"
            f"QPushButton:checked {{ background: {C['panel_alt3']}; border: 2px solid {C['accent']}; }}"
        )
        for lb, hx in HIGHLIGHT_COLORS.items():
            name = lb.split(" ", 1)[-1]
            b = QPushButton()
            b.setStyleSheet(color_qss)
            b.setCheckable(True)
            b.setFixedHeight(30)
            b.setIcon(icon("dot", hx))
            b.setIconSize(QSize(16, 16))
            b.setToolTip(f"Cor dos novos grifos: {name}")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.clicked.connect(lambda _=False, lbl=lb: self.color_changed.emit(lbl))
            self._color_group.addButton(b)
            crow.addWidget(b, 1)
            self._color_btns[lb] = b
        lay.addLayout(crow)
        self.set_color_label(color_label)

        self._btn_book = _action_button("Livro inteiro", checkable=True)
        self._btn_book.setToolTip("Mostrar os grifos do livro todo, não só da página atual")
        self._btn_book.toggled.connect(lambda _: self.filter_changed.emit())
        lay.addWidget(self._btn_book)

        self._search = QLineEdit()
        self._search.setPlaceholderText("Buscar nos grifos e notas")
        self._search.setClearButtonEnabled(True)
        self._search.textChanged.connect(lambda _: self.filter_changed.emit())
        lay.addWidget(self._search)

        self._list = QListWidget()
        self._list.setFixedHeight(260)
        self._list.setWordWrap(True)
        self._list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._list.setStyleSheet(
            f"QListWidget {{ background: {C['panel_alt']}; color: {C['text_soft']};"
            f" border: 1px solid {C['border']}; }}"
            f"QListWidget::item:selected {{ background: {C['select_bg']}; }}")
        self._list.itemClicked.connect(
            lambda it: self.highlight_activated.emit(*it.data(Qt.ItemDataRole.UserRole)))
        lay.addWidget(self._list)

        row = QWidget()
        rl = QHBoxLayout(row)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(6)
        undo = _action_button("Desfazer")
        undo.setToolTip("Desfazer última alteração  (Ctrl+Z)")
        undo.clicked.connect(self.undo_clicked)
        export = _action_button("Exportar", "export")
        export.clicked.connect(self._on_export)
        clear = _action_button("Excluir todos", "trash")
        clear.clicked.connect(self._on_clear)
        for b in (undo, export, clear):
            rl.addWidget(b, 1)
        lay.addWidget(row)

    # — internos ——————————————————————————————————————————
    # Exportar/excluir abrem diálogos: fecha o popup antes, para não competir
    # com a janela modal.
    def _on_export(self):
        self.hide()
        self.export_clicked.emit()

    def _on_clear(self):
        self.hide()
        self.clear_clicked.emit()

    # — API ——————————————————————————————————————————————
    def set_color_label(self, label: str):
        btn = self._color_btns.get(label)
        if btn is not None:
            btn.setChecked(True)

    def popup_below(self, anchor):
        show_popup_below(self, anchor)

    def search_term(self) -> str:
        return self._search.text().strip()

    def whole_book(self) -> bool:
        return self._btn_book.isChecked()

    def set_highlights(self, items: list[tuple]):
        """items: (página, id, cor, texto, nota)."""
        self._list.clear()
        for page, hid, color, text, note in items:
            flat = " ".join(text.split()) or "(sem texto)"
            label = f"p. {page} · {flat[:60]}{'…' if len(flat) > 60 else ''}"
            if note:
                label += f"\nNota: {note[:50]}{'…' if len(note) > 50 else ''}"
            item = QListWidgetItem(icon("dot", color), label)
            item.setData(Qt.ItemDataRole.UserRole, (page, hid))
            item.setToolTip(f"{flat}\n\n{note}".strip())
            self._list.addItem(item)
