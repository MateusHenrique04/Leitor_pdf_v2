"""
ui/shortcuts_dialog.py — diálogo de consulta rápida de atalhos do teclado (F1).
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QGridLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from config import C

_SHORTCUT_GROUPS = (
    ("Leitura & Narração", (
        ("Espaço", "Play / Pause"),
        ("← / →", "Frase anterior / próxima"),
        ("Ctrl + ← / →", "Página anterior / próxima"),
        ("Tab", "Alternar modo leitura (oculta barras)"),
    )),
    ("Navegação & Busca", (
        ("Ctrl + B", "Abrir / fechar Biblioteca"),
        ("Ctrl + O", "Abrir livro"),
        ("Ctrl + F", "Buscar no texto"),
        ("Ctrl + D", "Marcar / desmarcar página atual"),
        ("Alt + ← / →", "Voltar / avançar no histórico de navegação"),
        ("+ / - / Ctrl+0", "Zoom in / out / resetar"),
        ("Ctrl + Roda", "Zoom com o mouse"),
    )),
    ("Grifos & Ferramentas", (
        ("Ctrl + H", "Ligar / desligar modo grifar"),
        ("Ctrl + Z", "Desfazer alteração em grifos"),
        ("Ctrl + Shift + R", "Ligar / desligar régua de foco"),
        ("Ctrl + Shift + N", "Leitura rápida (colar texto ou URL)"),
        ("Ctrl + Shift + F", "Modo Foco"),
        ("Ctrl + L", "Login de sincronização Firebase"),
        ("F1", "Mostrar esta ajuda de atalhos"),
        ("Esc", "Fechar popup, busca ou diálogo aberto"),
    )),
)


class ShortcutsDialog(QDialog):
    """Lista os atalhos de teclado disponíveis no Ler Comigo."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Atalhos de teclado")
        self.setMinimumWidth(460)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 16)
        lay.setSpacing(12)

        title = QLabel("Atalhos de teclado")
        title.setStyleSheet("font-size: 16px; font-weight: 700;")
        lay.addWidget(title)

        for group_name, items in _SHORTCUT_GROUPS:
            hdr = QLabel(group_name)
            hdr.setStyleSheet(
                f"color: {C['accent_text']}; font-size: 12px; font-weight: 700; margin-top: 4px;"
            )
            lay.addWidget(hdr)

            grid = QGridLayout()
            grid.setHorizontalSpacing(16)
            grid.setVerticalSpacing(6)
            for row, (keys, desc) in enumerate(items):
                k_lbl = QLabel(keys)
                k_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                k_lbl.setMinimumWidth(120)
                k_lbl.setStyleSheet(
                    f"background: {C['panel_alt']}; border: 1px solid {C['border_soft']};"
                    " border-radius: 5px; padding: 3px 8px; font-weight: 600;"
                )
                d_lbl = QLabel(desc)
                d_lbl.setObjectName("muted")
                grid.addWidget(k_lbl, row, 0)
                grid.addWidget(d_lbl, row, 1, 1, 2)
            grid.setColumnStretch(2, 1)
            lay.addLayout(grid)

        close_btn = QPushButton("Fechar")
        close_btn.clicked.connect(self.accept)
        lay.addWidget(close_btn, 0, Qt.AlignmentFlag.AlignRight)
