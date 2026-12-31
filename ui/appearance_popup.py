"""ui/appearance_popup.py — menu único "Aa" de aparência (página, ajuste, zoom, cor)."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
)

from config import (
    DEFAULT_READING_HIGHLIGHT_MODE,
    DEFAULT_SCROLL_MODE,
    DEFAULT_UI_THEME,
    HIGHLIGHT_COLORS,
    C,
)
from ui.icons import icon
from ui.widgets import show_popup_below


def _section_label(text: str) -> QLabel:
    lb = QLabel(text)
    lb.setObjectName("sectionLabel")
    return lb


def _segmented_row(options: list[tuple[str, str]]) -> tuple[QFrame, dict[str, QPushButton], QButtonGroup]:
    frame = QFrame()
    frame.setObjectName("segmented")
    row = QHBoxLayout(frame)
    row.setContentsMargins(3, 3, 3, 3)
    row.setSpacing(2)
    group = QButtonGroup(frame)
    group.setExclusive(True)
    buttons: dict[str, QPushButton] = {}
    for key, label in options:
        b = QPushButton(label)
        b.setObjectName("seg")
        b.setCheckable(True)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        group.addButton(b)
        row.addWidget(b, 1)
        buttons[key] = b
    return frame, buttons, group


class AppearancePopup(QFrame):
    page_theme_selected = Signal(str)
    ui_theme_selected = Signal(str)
    fit_mode_selected = Signal(str)
    scroll_mode_selected = Signal(str)
    zoom_in = Signal()
    zoom_out = Signal()
    zoom_reset = Signal()
    color_changed = Signal(str)   # rótulo de HIGHLIGHT_COLORS
    reading_highlight_mode_changed = Signal(str)   # "trecho_palavra" | "palavra"
    crop_margins_toggled = Signal(bool)
    reading_ruler_toggled = Signal(bool)
    highlight_vocab_toggled = Signal(bool)
    page_contrast_changed = Signal(float)

    def __init__(self, page_theme: str, fit_mode: str, zoom: float,
                 color_label: str,
                 reading_highlight_mode: str = DEFAULT_READING_HIGHLIGHT_MODE,
                 scroll_mode: str = DEFAULT_SCROLL_MODE,
                 parent=None,
                 *,
                 ui_theme: str = DEFAULT_UI_THEME,
                 crop_margins: bool = False,
                 reading_ruler: bool = False,
                 highlight_vocab: bool = False,
                 page_contrast: float = 1.0):
        super().__init__(parent, Qt.WindowType.Popup)
        self.setObjectName("popupPanel")
        self.setFixedWidth(286)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 14)
        lay.setSpacing(10)

        # ── Tema da página ───────────────────────────────
        lay.addWidget(_section_label("PÁGINA"))
        theme_frame, self._theme_btns, _ = _segmented_row([
            ("original", "Original"),
            ("sepia", "Sépia"),
            ("escuro", "Escuro"),
        ])
        for key, btn in self._theme_btns.items():
            btn.clicked.connect(lambda _=False, k=key: self.page_theme_selected.emit(k))
        lay.addWidget(theme_frame)

        # ── Ajuste de coluna / página ────────────────────
        lay.addWidget(_section_label("AJUSTE"))
        fit_frame, self._fit_btns, _ = _segmented_row([
            ("coluna", "Coluna"),
            ("largura", "Largura"),
            ("pagina", "Pág. inteira"),
        ])
        for key, btn in self._fit_btns.items():
            btn.clicked.connect(lambda _=False, k=key: self.fit_mode_selected.emit(k))
        lay.addWidget(fit_frame)

        # ── Tema da interface ────────────────────────────
        lay.addWidget(_section_label("INTERFACE"))
        ui_frame, self._ui_theme_btns, _ = _segmented_row([
            ("escuro", "Escuro"),
            ("claro", "Claro"),
            ("sepia", "Sépia"),
        ])
        for key, btn in self._ui_theme_btns.items():
            btn.clicked.connect(lambda _=False, k=key: self.ui_theme_selected.emit(k))
        lay.addWidget(ui_frame)

        # ── Modo de rolagem / layout ─────────────────────
        lay.addWidget(_section_label("LAYOUT"))
        scroll_frame, self._scroll_btns, _ = _segmented_row([
            ("pagina", "1 Pág."),
            ("continuo", "Contínua"),
            ("dupla", "2 Págs."),
        ])
        self._scroll_btns["pagina"].setToolTip("Exibe uma página por vez")
        self._scroll_btns["continuo"].setToolTip(
            "Rolagem vertical contínua até o fim do livro"
        )
        self._scroll_btns["dupla"].setToolTip(
            "Exibe duas páginas lado a lado (livro aberto)"
        )
        for key, btn in self._scroll_btns.items():
            btn.clicked.connect(
                lambda _=False, k=key: self.scroll_mode_selected.emit(k)
            )
        lay.addWidget(scroll_frame)

        # ── Zoom ─────────────────────────────────────────
        lay.addWidget(_section_label("ZOOM"))
        zrow = QHBoxLayout()
        zrow.setSpacing(6)
        btn_out = QPushButton()
        btn_out.setObjectName("ghost")
        btn_out.setIcon(icon("minus", C["text_soft"]))
        btn_out.setIconSize(QSize(14, 14))
        btn_out.setFixedSize(36, 28)
        btn_out.setToolTip("Diminuir zoom  (−)")
        btn_out.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_out.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_out.clicked.connect(self.zoom_out)

        self._zoom_lbl = QPushButton("100%")
        self._zoom_lbl.setObjectName("flat")
        self._zoom_lbl.setFixedHeight(28)
        self._zoom_lbl.setToolTip("Voltar para 100%  (Ctrl+0)")
        self._zoom_lbl.setCursor(Qt.CursorShape.PointingHandCursor)
        self._zoom_lbl.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._zoom_lbl.clicked.connect(self.zoom_reset)

        btn_in = QPushButton()
        btn_in.setObjectName("ghost")
        btn_in.setIcon(icon("plus", C["text_soft"]))
        btn_in.setIconSize(QSize(14, 14))
        btn_in.setFixedSize(36, 28)
        btn_in.setToolTip("Aumentar zoom  (+)")
        btn_in.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_in.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_in.clicked.connect(self.zoom_in)

        zrow.addWidget(btn_out)
        zrow.addWidget(self._zoom_lbl, 1)
        zrow.addWidget(btn_in)
        lay.addLayout(zrow)

        # ── Cor do grifo de leitura (TTS) ────────────────
        lay.addWidget(_section_label("GRIFO DE LEITURA"))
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
            b.setToolTip(f"Grifo de leitura: {name}")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.clicked.connect(lambda _=False, lbl=lb: self.color_changed.emit(lbl))
            self._color_group.addButton(b)
            crow.addWidget(b, 1)
            self._color_btns[lb] = b
        lay.addLayout(crow)

        hl_mode_frame, self._hl_mode_btns, _ = _segmented_row([
            ("trecho_palavra", "Trecho + palavra"),
            ("palavra", "Só palavra"),
        ])
        self._hl_mode_btns["trecho_palavra"].setToolTip(
            "Destaca o trecho inteiro em tom suave e a palavra atual mais forte"
        )
        self._hl_mode_btns["palavra"].setToolTip(
            "Destaca somente a palavra que está sendo dita"
        )
        for key, btn in self._hl_mode_btns.items():
            btn.clicked.connect(
                lambda _=False, k=key: self.reading_highlight_mode_changed.emit(k)
            )
        lay.addWidget(hl_mode_frame)

        # ── Contraste da página e recursos de leitura ────
        lay.addWidget(_section_label("CONFORTO & ESTUDO"))
        ct_row = QHBoxLayout()
        ct_row.setSpacing(6)
        ct_lbl = QLabel("Contraste")
        ct_lbl.setObjectName("muted")
        self._contrast_slider = QSlider(Qt.Orientation.Horizontal)
        self._contrast_slider.setRange(80, 160)
        self._contrast_slider.setValue(int(round(page_contrast * 100)))
        self._contrast_val = QLabel(f"{int(round(page_contrast * 100))}%")
        self._contrast_val.setObjectName("muted")
        self._contrast_val.setFixedWidth(36)
        self._contrast_slider.valueChanged.connect(self._on_contrast_changed)
        ct_row.addWidget(ct_lbl)
        ct_row.addWidget(self._contrast_slider, 1)
        ct_row.addWidget(self._contrast_val)
        lay.addLayout(ct_row)

        self._crop_cb = QCheckBox("Recortar margens vazias")
        self._crop_cb.setChecked(crop_margins)
        self._crop_cb.toggled.connect(self.crop_margins_toggled)
        lay.addWidget(self._crop_cb)

        self._ruler_cb = QCheckBox("Régua de foco (Ctrl+Shift+R)")
        self._ruler_cb.setChecked(reading_ruler)
        self._ruler_cb.toggled.connect(self.reading_ruler_toggled)
        lay.addWidget(self._ruler_cb)

        self._vocab_hl_cb = QCheckBox("Destacar vocabulário salvo")
        self._vocab_hl_cb.setChecked(highlight_vocab)
        self._vocab_hl_cb.toggled.connect(self.highlight_vocab_toggled)
        lay.addWidget(self._vocab_hl_cb)

        # Estado inicial
        self.set_page_theme(page_theme)
        self.set_ui_theme(ui_theme)
        self.set_fit_mode(fit_mode)
        self.set_scroll_mode(scroll_mode)
        self.set_zoom_text(zoom)
        self.set_color_label(color_label)
        self.set_reading_highlight_mode(reading_highlight_mode)

    def _on_contrast_changed(self, raw: int):
        self._contrast_val.setText(f"{raw}%")
        self.page_contrast_changed.emit(raw / 100.0)

    def set_ui_theme(self, theme: str):
        btn = self._ui_theme_btns.get(theme)
        if btn is not None:
            btn.setChecked(True)

    def set_crop_margins(self, on: bool):
        self._crop_cb.blockSignals(True)
        self._crop_cb.setChecked(bool(on))
        self._crop_cb.blockSignals(False)

    def set_reading_ruler(self, on: bool):
        self._ruler_cb.blockSignals(True)
        self._ruler_cb.setChecked(bool(on))
        self._ruler_cb.blockSignals(False)

    def set_highlight_vocab(self, on: bool):
        self._vocab_hl_cb.blockSignals(True)
        self._vocab_hl_cb.setChecked(bool(on))
        self._vocab_hl_cb.blockSignals(False)

    def set_page_contrast(self, contrast: float):
        val = max(80, min(160, int(round(contrast * 100))))
        self._contrast_slider.blockSignals(True)
        self._contrast_slider.setValue(val)
        self._contrast_val.setText(f"{val}%")
        self._contrast_slider.blockSignals(False)

    # — API ——————————————————————————————————————————————
    def popup_below(self, anchor):
        show_popup_below(self, anchor)

    def set_page_theme(self, theme: str):
        btn = self._theme_btns.get(theme)
        if btn is not None:
            btn.setChecked(True)

    def set_fit_mode(self, mode: str):
        btn = self._fit_btns.get(mode)
        if btn is not None:
            btn.setChecked(True)

    def set_scroll_mode(self, mode: str):
        btn = self._scroll_btns.get(mode)
        if btn is not None:
            btn.setChecked(True)

    def set_zoom_text(self, zoom: float):
        self._zoom_lbl.setText(f"{int(round(zoom * 100))}%")

    def set_color_label(self, label: str):
        btn = self._color_btns.get(label)
        if btn is not None:
            btn.setChecked(True)

    def set_reading_highlight_mode(self, mode: str):
        btn = self._hl_mode_btns.get(mode)
        if btn is not None:
            btn.setChecked(True)
