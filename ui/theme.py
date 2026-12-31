"""
ui/theme.py — folha de estilo (QSS) do app, gerada a partir de config.C.

Toda cor vem de config.C (única fonte de verdade). Para mudar o visual,
edite lá ou aqui — nenhum widget define cor própria.
"""
from PySide6.QtGui import QFont

from config import MONO_FONT_FAMILIES, UI_FONT_FAMILIES, C


def app_font() -> QFont:
    font = QFont()
    font.setFamilies(UI_FONT_FAMILIES)
    # 9,5 pt: app de leitura, não de IDE — um pouco menos denso.
    font.setPointSizeF(9.5)
    font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    return font


def mono_font(point_size: float = 10.0, bold: bool = False) -> QFont:
    font = QFont()
    font.setFamilies(MONO_FONT_FAMILIES)
    font.setStyleHint(QFont.StyleHint.Monospace)
    font.setPointSizeF(point_size)
    font.setBold(bold)
    return font


_UI_THEME_OVERRIDES: dict[str, dict[str, str]] = {
    "escuro": {},
    "claro": {
        "bg":          "#F4F4F6",
        "canvas_bg":   "#E5E7EB",
        "panel":       "#FFFFFF",
        "panel_alt":   "#F8F9FA",
        "panel_alt2":  "#FFFFFF",
        "panel_alt3":  "#EFEFF2",
        "select_bg":   "#E2E8F0",
        "border":      "#DCDFE4",
        "border_soft": "#C8CDD5",
        "hover":       "#E8EAEE",
        "accent":      "#C47F17",
        "accent_hot":  "#D99226",
        "accent_deep": "#FBF3E0",
        "accent_text": "#9A610C",
        "on_accent":   "#FFFFFF",
        "text":        "#1A1D21",
        "text_soft":   "#3F454E",
        "text_dim":    "#666E7A",
    },
    "sepia": {
        "bg":          "#EFE6D5",
        "canvas_bg":   "#E4D7BE",
        "panel":       "#F6EFE2",
        "panel_alt":   "#EDE2CE",
        "panel_alt2":  "#F8F2E7",
        "panel_alt3":  "#E5D8C0",
        "select_bg":   "#DFCFAF",
        "border":      "#D6C6A8",
        "border_soft": "#C4B18E",
        "hover":       "#E6DAC2",
        "accent":      "#B56E18",
        "accent_hot":  "#C97D22",
        "accent_deep": "#EFE0C4",
        "accent_text": "#8B500B",
        "on_accent":   "#FFFFFF",
        "text":        "#2E2418",
        "text_soft":   "#4D3F2E",
        "text_dim":    "#75644E",
    },
}


def theme_colors(theme_name: str = "escuro") -> dict[str, str]:
    merged = dict(C)
    merged.update(_UI_THEME_OVERRIDES.get(theme_name, {}))
    return merged


def build_qss(theme_name: str = "escuro") -> str:
    c = theme_colors(theme_name)
    return f"""
* {{
    color: {c['text']};
    outline: none;
}}
QMainWindow, QDialog, QWidget#root {{ background: {c['bg']}; }}
QWidget#sidebar, QWidget#chrome, QFrame#topbar, QFrame#transport,
QFrame#searchBar, QFrame#statusbar, QMenuBar {{ background: {c['panel']}; }}
QFrame#topbar {{ border-bottom: 1px solid {c['border']}; }}
QFrame#transport {{ border-top: 1px solid {c['border']}; }}
QFrame#statusbar {{ border-top: 1px solid {c['border']}; }}
QFrame#searchBar {{ border-bottom: 1px solid {c['border']}; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget, QScrollArea > QWidget > QWidget {{ background: transparent; }}

QLabel {{ background: transparent; }}
QLabel#muted, QLabel#timeLabel {{ color: {c['text_dim']}; }}
QLabel#sectionLabel {{ color: {c['text_dim']}; font-size: 10px; font-weight: 700; }}
QLabel#bookTitle {{ font-size: 12px; font-weight: 600; }}
QLabel#statusText {{ color: {c['text_dim']}; font-size: 11px; }}
QLabel#status {{ color: {c['red_hot']}; font-size: 11px; }}
QLabel#timeCurrent {{ font-weight: 600; }}
QLabel#dialogTitle {{ font-size: 15px; font-weight: 700; }}
QLabel#langTag {{
    background: {c['accent']}; color: {c['on_accent']};
    border-radius: 3px; padding: 2px 6px; font-size: 10px; font-weight: 700;
}}
QFrame#accentBar {{ background: {c['accent']}; }}
QFrame#separator {{ background: {c['border']}; }}
QFrame#vsep {{ background: {c['border_soft']}; }}

/* Menu superior */
QMenuBar {{ padding: 2px 6px; spacing: 2px; border-bottom: 1px solid {c['border']}; }}
QMenuBar::item {{
    background: transparent; padding: 4px 9px; border-radius: 3px;
}}
QMenuBar::item:selected, QMenuBar::item:pressed {{ background: {c['hover']}; }}

/* Botões: densos (alvo: mouse, não dedo), cantos de 6 px */
QPushButton, QToolButton {{
    background: {c['border']}; border: none; border-radius: 6px;
    padding: 4px 10px; color: {c['text']};
}}
QPushButton:hover, QToolButton:hover {{ background: {c['hover']}; }}
QPushButton:pressed, QToolButton:pressed {{ background: {c['border_soft']}; }}
QPushButton:disabled {{ color: {c['text_dim']}; background: {c['panel_alt']}; }}
QPushButton#primary {{
    background: {c['accent']}; color: {c['on_accent']}; font-weight: 600;
}}
QPushButton#primary:hover {{ background: {c['accent_hot']}; }}
QPushButton#ghost {{
    background: transparent; color: {c['text_soft']};
    border: 1px solid {c['border_soft']};
}}
QPushButton#ghost:hover {{ background: {c['panel_alt']}; }}
QPushButton#ghost:checked {{
    background: {c['accent']}; color: {c['on_accent']}; border-color: {c['accent']};
}}
QPushButton#danger {{
    background: {c['red_deep']}; color: {c['red_text']};
    border: 1px solid {c['red']};
}}
QPushButton#flat, QToolButton#flat {{
    background: transparent; color: {c['text_soft']}; padding: 3px 7px;
}}
QPushButton#flat:hover, QToolButton#flat:hover {{ background: {c['panel_alt3']}; }}
QPushButton#flat:checked, QToolButton#flat:checked {{
    background: transparent; color: {c['accent_text']};
}}
QPushButton#tbtn {{
    background: transparent; padding: 0; border-radius: 6px;
}}
QPushButton#tbtn:hover {{ background: {c['panel_alt3']}; }}
/* Estado ligado = só o ícone na cor de destaque (sem bloco preenchido). */
QPushButton#tbtn:checked {{ background: transparent; }}
QPushButton#tbtn:checked:hover {{ background: {c['panel_alt3']}; }}
/* Play redondo: o raio é metade do lado e acompanha o modo compacto
   (ver TransportBar._apply_compactness). */
QPushButton#play {{ padding: 0; background: {c['accent']}; }}
QPushButton#play:hover {{ background: {c['accent_hot']}; }}
QPushButton#chip {{
    background: {c['panel_alt']}; color: {c['text_dim']};
    padding: 5px 0; font-weight: 600;
}}
QPushButton#chip:hover {{ background: {c['panel_alt3']}; color: {c['text']}; }}
QPushButton#chip:checked {{ background: {c['accent']}; color: {c['on_accent']}; }}
QPushButton#menuButton {{
    background: {c['panel_alt']}; border: 1px solid {c['border_soft']};
    text-align: left; padding: 4px 22px 4px 8px; color: {c['text_soft']};
}}
QPushButton#menuButton:hover {{ background: {c['panel_alt3']}; }}

QFrame#segmented {{ background: {c['border']}; border-radius: 7px; }}
QPushButton#seg {{
    background: transparent; color: {c['text_dim']}; border-radius: 5px;
    padding: 4px 0; font-weight: 600;
}}
QPushButton#seg:hover {{ color: {c['text']}; }}
QPushButton#seg:checked {{ background: {c['panel_alt3']}; color: {c['text']}; }}

QPushButton#sideTab {{
    background: transparent; color: {c['text_dim']}; font-weight: 600;
    border: none; border-bottom: 2px solid transparent; border-radius: 0;
    padding: 6px 10px;
}}
QPushButton#sideTab:hover {{ color: {c['text']}; background: transparent; }}
QPushButton#sideTab:checked {{
    color: {c['text']}; border-bottom: 2px solid {c['accent']}; background: transparent;
}}

/* Popups ancorados à barra superior (sumário, grifos) */
QFrame#popupPanel {{
    background: {c['panel_alt2']}; border: 1px solid {c['border_soft']};
    border-radius: 10px;
}}
QFrame#popupPanel QTreeWidget#tocTree {{ background: transparent; }}

/* Tela de biblioteca (grade de capas) */
QWidget#library {{ background: {c['bg']}; }}
QLabel#libTitle {{ font-size: 22px; font-weight: 700; }}
QListWidget#bookGrid {{ background: transparent; border: none; }}

QFrame#bookRow {{ background: transparent; border-radius: 6px; }}
QFrame#bookRow:hover {{ background: {c['panel_alt']}; }}
QLabel#bookName {{ color: {c['text_soft']}; font-size: 12px; }}
QLabel#bookPct {{ color: {c['text_dim']}; font-size: 10px; }}
QToolButton#removeBook {{
    background: transparent; color: {c['text_dim']}; padding: 2px; border-radius: 3px;
}}
QToolButton#removeBook:hover {{ background: {c['accent_deep']}; }}
QProgressBar#bookProgress {{
    background: {c['border']}; border: none; border-radius: 1px;
    max-height: 2px; min-height: 2px; text-align: center;
}}
QProgressBar#bookProgress::chunk {{ background: {c['accent']}; border-radius: 1px; }}

QLineEdit, QSpinBox {{
    background: {c['panel_alt']}; border: 1px solid {c['border_soft']};
    border-radius: 6px; padding: 4px 8px; selection-background-color: {c['accent']};
    selection-color: {c['on_accent']};
}}
QLineEdit:focus, QSpinBox:focus {{ border-color: {c['accent']}; }}
QLineEdit#pageEdit {{ padding: 2px 4px; }}
QSpinBox::up-button, QSpinBox::down-button {{ width: 0; border: none; }}

QSlider::groove:horizontal {{
    height: 3px; background: {c['border_soft']}; border-radius: 1px;
}}
QSlider::sub-page:horizontal {{ background: {c['accent']}; border-radius: 1px; }}
QSlider::handle:horizontal {{
    background: {c['text']}; width: 10px; height: 10px;
    margin: -4px 0; border-radius: 5px;
}}
QSlider::handle:horizontal:hover {{ background: {c['accent_hot']}; }}
QSlider::handle:horizontal:disabled {{ background: {c['text_dim']}; }}
QSlider::sub-page:horizontal:disabled {{ background: {c['border_soft']}; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{
    background: {c['border_soft']}; min-height: 36px; border-radius: 3px; margin: 2px;
}}
QScrollBar::handle:vertical:hover {{ background: {c['text_dim']}; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 0; }}
QScrollBar::handle:horizontal {{
    background: {c['border_soft']}; min-width: 36px; border-radius: 3px; margin: 2px;
}}
QScrollBar::handle:horizontal:hover {{ background: {c['text_dim']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

QGraphicsView {{ background: {c['canvas_bg']}; border: none; }}

QMenu {{
    background: {c['panel_alt2']}; border: 1px solid {c['border_soft']};
    border-radius: 8px; padding: 4px;
}}
QMenu::item {{ padding: 5px 22px 5px 10px; border-radius: 5px; }}
QMenu::item:selected {{ background: {c['hover']}; }}
QMenu::item:disabled {{ color: {c['text_dim']}; }}
QMenu::item:checked {{ color: {c['accent_text']}; }}
QMenu::separator {{ height: 1px; background: {c['border']}; margin: 4px 6px; }}
QToolTip {{
    background: {c['panel_alt3']}; color: {c['text']};
    border: 1px solid {c['border_soft']}; padding: 3px 7px;
}}

QTreeWidget {{
    background: {c['bg']}; border: none; show-decoration-selected: 1;
}}
QTreeWidget#tocTree {{ background: {c['panel']}; padding: 4px; }}
QTreeWidget::item {{ padding: 4px 3px; border-radius: 3px; }}
QTreeWidget::item:hover {{ background: {c['panel_alt']}; }}
QTreeWidget::item:selected {{ background: {c['select_bg']}; color: {c['text']}; }}

QFrame#dictPopup {{
    background: {c['panel_alt2']}; border: 1px solid {c['border_soft']};
    border-radius: 10px;
}}
QFrame#dictHeader {{ background: {c['panel_alt3']}; border-radius: 7px; }}
QLabel#dictWord {{ font-size: 18px; font-weight: 700; }}
QLabel#dictPos {{ color: {c['accent_text']}; font-size: 11px; font-weight: 700; }}
QLabel#dictDef {{ color: {c['text_soft']}; }}
QFrame#translateBox {{ background: {c['panel_alt3']}; border-radius: 7px; }}
QLabel#translateText {{ color: {c['text']}; font-size: 13px; }}
QLabel#translateOriginal {{ color: {c['text_dim']}; font-size: 11px; }}

QMessageBox {{ background: {c['panel_alt']}; }}
"""


def app_palette(theme_name: str = "escuro"):
    """Paleta Qt para o tema escolhido ('escuro', 'claro' ou 'sepia')."""
    from PySide6.QtGui import QColor, QPalette

    c = theme_colors(theme_name)
    p = QPalette()
    roles = {
        QPalette.ColorRole.Window: c["bg"],
        QPalette.ColorRole.WindowText: c["text"],
        QPalette.ColorRole.Base: c["panel_alt"],
        QPalette.ColorRole.AlternateBase: c["panel"],
        QPalette.ColorRole.Text: c["text"],
        QPalette.ColorRole.Button: c["border"],
        QPalette.ColorRole.ButtonText: c["text"],
        QPalette.ColorRole.ToolTipBase: c["panel_alt3"],
        QPalette.ColorRole.ToolTipText: c["text"],
        QPalette.ColorRole.Highlight: c["accent"],
        QPalette.ColorRole.HighlightedText: c["on_accent"],
        QPalette.ColorRole.PlaceholderText: c["text_dim"],
    }
    for role, color in roles.items():
        p.setColor(role, QColor(color))
    return p


def dark_palette():
    """Paleta escura (compatibilidade retroativa)."""
    return app_palette("escuro")
