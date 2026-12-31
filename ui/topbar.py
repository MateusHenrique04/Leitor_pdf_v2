"""
ui/topbar.py — barra de ferramentas fina em 3 zonas.

    [📚] Título · Cap. 7          ‹ [169] / 393 ›          🔍 ✏ 🔖 Aa │ ⋯ ⛶
     └ esquerda: contexto          └ centro: navegação      └ direita: ferramentas

Ações menos frequentes (sumário, lido, modo foco, compactar barra,
sincronização) moram no menu ⋯. Aparência (página, ajuste, zoom, cor)
mora no popover "Aa".
"""
from __future__ import annotations

import re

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

_SUFFIX_RE = re.compile(r"([_\-\s]+(ed|v)\d+)+$", re.IGNORECASE)
_LEADING_NUMBER_RE = re.compile(r"^\d+[\s.\-]+")


def clean_book_title(filename: str) -> str:
    """Remove extensão de livro, sufixos técnicos (_ed2/_v2), número inicial e troca _ por espaço."""
    from config import SUPPORTED_EXTENSIONS
    ext_re = "|".join(re.escape(e) for e in SUPPORTED_EXTENSIONS)
    raw_stem = re.sub(rf"({ext_re})$", "", filename, flags=re.IGNORECASE).strip()
    stem = _SUFFIX_RE.sub("", raw_stem).strip()
    stem = stem.replace("_", " ")
    stem = _LEADING_NUMBER_RE.sub("", stem).strip()
    stem = re.sub(r"\s+", " ", stem)
    return stem or raw_stem or filename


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
    s.setFixedSize(1, 16)
    return s


class TopBar(QFrame):
    library_clicked = Signal()
    toggle_reading = Signal()
    prev_page = Signal()
    next_page = Signal()
    search_clicked = Signal()
    mark_toggled = Signal(bool)
    drag_scroll_toggled = Signal(bool)
    page_committed = Signal(int)   # número da página, base 1
    appearance_clicked = Signal()
    toc_clicked = Signal()
    highlights_clicked = Signal()
    finished_clicked = Signal()
    focus_clicked = Signal()
    auto_collapse_toggled = Signal(bool)
    sync_login_clicked = Signal()
    stats_clicked = Signal()
    sleep_timer_selected = Signal(int)  # minutos (0 = desligar)
    backup_requested = Signal()
    restore_requested = Signal()
    offline_download_requested = Signal()
    offline_cancel_requested = Signal()
    offline_delete_requested = Signal()
    offline_manage_requested = Signal()
    vocab_manage_requested = Signal()
    vocab_review_requested = Signal()
    vocab_export_requested = Signal()
    pronunciation_requested = Signal()
    quick_import_requested = Signal()
    ocr_requested = Signal()
    ambient_selected = Signal(str)       # "off" | "chuva" | "marrom" | "lareira"
    tts_filter_toggled = Signal(str, bool)  # ("urls"|"citations"|"parens", on)
    shortcuts_requested = Signal()
    bookmark_toggle_requested = Signal()
    bookmark_jump_requested = Signal(int)  # página base 0

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("topbar")
        self._book_open = False
        self._finished = False
        self._focus_active = False
        self._auto_collapse = True
        self._sleep_remaining_min = 0
        self._offline_active = False
        self._offline_has_book = False
        self._bookmarked_pages: list[int] = []
        self._ambient_kind = "off"
        self._tts_filters = {"urls": False, "citations": False, "parens": False}

        outer = QHBoxLayout(self)
        outer.setContentsMargins(10, 4, 10, 4)
        outer.setSpacing(0)

        # ── Zona esquerda: biblioteca · título · capítulo ──
        left = QWidget()
        ll = QHBoxLayout(left)
        ll.setContentsMargins(0, 0, 12, 0)
        ll.setSpacing(6)
        self._btn_library = _tool_button("book", "Biblioteca  (Ctrl+B)")
        self._btn_library.clicked.connect(self.library_clicked)
        ll.addWidget(self._btn_library)
        ll.addWidget(_vsep())
        self._title = ElidedLabel("Nenhum livro aberto")
        self._title.setObjectName("bookTitle")
        self._title.setMinimumWidth(90)
        ll.addWidget(self._title, 1)
        self._chapter = ElidedLabel("")
        self._chapter.setObjectName("muted")
        self._chapter.hide()
        ll.addWidget(self._chapter, 1)

        # ── Zona central: navegação de página ────────────
        center = QWidget()
        cl = QHBoxLayout(center)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(2)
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
            cl.addWidget(w)

        # ── Zona direita: ferramentas essenciais · Aa · ⋯ · ⛶ ──
        right = QWidget()
        rl = QHBoxLayout(right)
        rl.setContentsMargins(12, 0, 0, 0)
        rl.setSpacing(2)
        rl.addStretch(1)

        self._focus_lbl = QLabel("")
        self._focus_lbl.setStyleSheet(f"color: {C['success']}; font-weight: 600;")
        self._focus_lbl.hide()
        rl.addWidget(self._focus_lbl)

        self._btn_search = _tool_button("search", "Buscar no documento  (Ctrl+F)")
        self._btn_search.clicked.connect(self.search_clicked)
        self.drag_scroll_button = _tool_button(
            "hand",
            "Arrastar página com o mouse (mãozinha)",
            checkable=True,
        )
        self.drag_scroll_button.toggled.connect(self._on_drag_scroll_toggled)
        self.mark_button = _tool_button(
            "pencil",
            "Modo grifar: selecione para grifar na cor atual  (Ctrl+H liga/desliga, Esc sai)",
            checkable=True,
        )
        self.mark_button.toggled.connect(self._on_mark_toggled)
        self.highlights_button = _tool_button("bookmark", "Grifos e notas")
        self.highlights_button.clicked.connect(self.highlights_clicked)

        self.appearance_button = QPushButton("Aa")
        self.appearance_button.setObjectName("flat")
        self.appearance_button.setFixedHeight(26)
        self.appearance_button.setStyleSheet("font-weight: 600; padding: 0 7px;")
        self.appearance_button.setToolTip("Aparência (tema da página, ajuste, zoom, cor)")
        self.appearance_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.appearance_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.appearance_button.clicked.connect(self.appearance_clicked)

        self._more_btn = _tool_button("more", "Mais opções")
        self._more_btn.clicked.connect(self._open_more_menu)
        # Alias para manter compatibilidade de ancoragem do TocPopup.
        self.toc_button = self._more_btn

        self._reading_btn = _tool_button("expand", "Modo leitura  (Tab)", checkable=True)
        self._reading_btn.clicked.connect(self.toggle_reading)

        for w in (self._btn_search, self.drag_scroll_button, self.mark_button,
                  self.highlights_button, self.appearance_button):
            rl.addWidget(w)
        rl.addSpacing(4)
        rl.addWidget(_vsep())
        rl.addSpacing(4)
        rl.addWidget(self._more_btn)
        rl.addWidget(self._reading_btn)

        # Três zonas balanceadas: esquerda e direita dividem igualmente o espaço,
        # mantendo a navegação de página realmente centralizada.
        outer.addWidget(left, 1)
        outer.addWidget(center, 0)
        outer.addWidget(right, 1)

        self.set_book_open(False)

    # — internos ——————————————————————————————————————————
    def _commit_page(self):
        text = self._page_edit.text().strip()
        if text.isdigit():
            self._page_edit.clearFocus()
            self.page_committed.emit(int(text))

    def _restore_page_text(self):
        self._page_edit.setText(str(self._page) if self._page else "")

    def _open_more_menu(self):
        menu = QMenu(self)
        act_toc = menu.addAction("Sumário…")
        act_toc.setEnabled(self._book_open)
        act_toc.triggered.connect(self.toc_clicked)

        bm_menu = menu.addMenu("Marcadores de página")
        bm_menu.setEnabled(self._book_open)
        is_bm = (self._page - 1) in self._bookmarked_pages if self._page > 0 else False
        act_bm_toggle = bm_menu.addAction(
            "Remover marcador desta página  (Ctrl+D)" if is_bm
            else "Marcar página atual  (Ctrl+D)"
        )
        act_bm_toggle.triggered.connect(self.bookmark_toggle_requested)
        if self._bookmarked_pages:
            bm_menu.addSeparator()
            for p_idx in self._bookmarked_pages:
                act_p = bm_menu.addAction(f"Ir para página {p_idx + 1}")
                act_p.triggered.connect(
                    lambda _=False, p=p_idx: self.bookmark_jump_requested.emit(p)
                )

        act_fin = menu.addAction(
            "Marcado como lido" if self._finished else "Marcar como lido")
        act_fin.setCheckable(True)
        act_fin.setChecked(self._finished)
        act_fin.setEnabled(self._book_open)
        act_fin.triggered.connect(self.finished_clicked)

        act_focus = menu.addAction(
            "Cancelar modo foco  (Ctrl+Shift+F)" if self._focus_active
            else "Modo foco…  (Ctrl+Shift+F)")
        act_focus.triggered.connect(self.focus_clicked)

        sleep_label = (
            f"Temporizador de sono ({self._sleep_remaining_min} min)"
            if self._sleep_remaining_min > 0
            else "Temporizador de sono"
        )
        sleep_menu = menu.addMenu(sleep_label)
        for mins in (15, 30, 45, 60):
            act = sleep_menu.addAction(f"{mins} minutos")
            act.triggered.connect(lambda _=False, m=mins: self.sleep_timer_selected.emit(m))
        if self._sleep_remaining_min > 0:
            sleep_menu.addSeparator()
            sleep_menu.addAction("Desligar temporizador").triggered.connect(
                lambda: self.sleep_timer_selected.emit(0)
            )

        menu.addSeparator()
        menu.addAction("Estatísticas e metas…").triggered.connect(self.stats_clicked)
        menu.addAction("Leitura rápida (Colar texto / URL)…  (Ctrl+Shift+N)").triggered.connect(
            self.quick_import_requested
        )
        act_ocr = menu.addAction("Reconhecer texto (OCR) neste PDF…")
        act_ocr.setEnabled(self._book_open)
        act_ocr.triggered.connect(self.ocr_requested)

        # Áudio & TTS avançado
        tts_menu = menu.addMenu("Áudio e narração")
        tts_menu.addAction("Pronúncias e textos ignorados…").triggered.connect(
            self.pronunciation_requested
        )
        tts_menu.addSeparator()
        for fkey, flabel in (
            ("urls", "Pular URLs (https://…)"),
            ("citations", "Pular citações numéricas [1]"),
            ("parens", "Pular notas entre parênteses"),
        ):
            fa = tts_menu.addAction(flabel)
            fa.setCheckable(True)
            fa.setChecked(self._tts_filters.get(fkey, False))
            fa.triggered.connect(
                lambda checked=False, k=fkey: self._on_tts_filter(k, checked)
            )

        amb_menu = menu.addMenu("Som ambiente")
        from core.ambient import AMBIENT_SOUNDS
        for ak, alabel in AMBIENT_SOUNDS.items():
            aa = amb_menu.addAction(alabel)
            aa.setCheckable(True)
            aa.setChecked(self._ambient_kind == ak)
            aa.triggered.connect(lambda _=False, k=ak: self._on_ambient(k))

        menu.addSeparator()
        if self._offline_active:
            menu.addAction("Cancelar download offline").triggered.connect(
                self.offline_cancel_requested
            )
        else:
            menu.addAction("Baixar livro para offline (áudio)…").triggered.connect(
                self.offline_download_requested
            )
            if self._book_open and self._offline_has_book:
                menu.addAction("Excluir áudio offline deste livro…").triggered.connect(
                    self.offline_delete_requested
                )
        menu.addAction("Gerenciar livros offline…").triggered.connect(
            self.offline_manage_requested
        )
        menu.addAction("Vocabulário salvo…").triggered.connect(
            self.vocab_manage_requested
        )
        menu.addAction("Revisar vocabulário (Flashcards)…").triggered.connect(
            self.vocab_review_requested
        )
        menu.addAction("Exportar vocabulário (Anki)…").triggered.connect(
            self.vocab_export_requested
        )
        backup_menu = menu.addMenu("Backup dos dados")
        backup_menu.addAction("Fazer backup (.zip)…").triggered.connect(self.backup_requested)
        backup_menu.addAction("Restaurar backup (.zip)…").triggered.connect(self.restore_requested)
        auto = menu.addAction("Compactar a barra de reprodução ao ler")
        auto.setCheckable(True)
        auto.setChecked(self._auto_collapse)
        auto.triggered.connect(self._on_auto_collapse)

        menu.addAction("Sincronização…  (Ctrl+L)").triggered.connect(self.sync_login_clicked)
        menu.addSeparator()
        menu.addAction("Atalhos de teclado…  (F1)").triggered.connect(self.shortcuts_requested)

        pos = self._more_btn.mapToGlobal(
            QPoint(self._more_btn.width() - menu.sizeHint().width(),
                   self._more_btn.height() + 2))
        menu.exec(pos)

    def _on_auto_collapse(self, on: bool):
        self._auto_collapse = on
        self.auto_collapse_toggled.emit(on)

    def _on_ambient(self, kind: str):
        self._ambient_kind = kind
        self.ambient_selected.emit(kind)

    def _on_tts_filter(self, key: str, on: bool):
        self._tts_filters[key] = bool(on)
        self.tts_filter_toggled.emit(key, bool(on))

    def set_ambient_kind(self, kind: str):
        self._ambient_kind = kind

    def set_tts_filters(self, *, urls: bool, citations: bool, parens: bool):
        self._tts_filters = {"urls": bool(urls), "citations": bool(citations), "parens": bool(parens)}

    def _on_mark_toggled(self, on: bool):
        self.mark_button.setIcon(icon("pencil", C["accent_text"] if on else C["text_soft"]))
        self.mark_toggled.emit(on)

    def _on_drag_scroll_toggled(self, on: bool):
        self.drag_scroll_button.setIcon(icon("hand", C["accent_text"] if on else C["text_soft"]))
        self.drag_scroll_toggled.emit(on)

    # — API ——————————————————————————————————————————————
    def set_title(self, text: str):
        self._title.setText(clean_book_title(text))

    def set_chapter(self, text: str):
        if text:
            self._chapter.setText(f"·  {text}")
            self._chapter.show()
        else:
            self._chapter.setText("")
            self._chapter.hide()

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
        self._book_open = is_open
        self.highlights_button.setEnabled(is_open)
        if not is_open:
            self.set_chapter("")

    def set_finished(self, finished: bool):
        self._finished = finished

    def set_focus_active(self, active: bool):
        self._focus_active = active
        if not active:
            self.set_focus_text("")

    def set_focus_text(self, text: str):
        self._focus_lbl.setText(text)
        self._focus_lbl.setVisible(bool(text))

    def set_highlight_color(self, color_hex: str):
        self.highlights_button.setIcon(icon("bookmark", color_hex))

    def set_auto_collapse(self, on: bool):
        self._auto_collapse = on

    def set_drag_scroll(self, on: bool):
        on = bool(on)
        self.drag_scroll_button.blockSignals(True)
        self.drag_scroll_button.setChecked(on)
        self.drag_scroll_button.blockSignals(False)
        self.drag_scroll_button.setIcon(icon("hand", C["accent_text"] if on else C["text_soft"]))

    def set_offline_downloading(self, active: bool):
        self._offline_active = bool(active)

    def set_offline_has_book(self, has_book: bool):
        self._offline_has_book = bool(has_book)

    def set_sleep_remaining(self, minutes: int):
        self._sleep_remaining_min = max(0, int(minutes))

    def set_bookmarked_pages(self, pages: list[int]):
        self._bookmarked_pages = sorted({int(p) for p in pages if int(p) >= 0})

    def set_reading_active(self, active: bool):
        self._reading_btn.setChecked(active)
        self._reading_btn.setIcon(
            icon("expand", C["accent_text"] if active else C["text_soft"]))


class TopChrome(QWidget):
    """Menu + barra de ferramentas, empilhados."""

    def __init__(self, menubar: QMenuBar, topbar: TopBar, parent=None):
        super().__init__(parent)
        self.setObjectName("chrome")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(menubar)
        lay.addWidget(topbar)
