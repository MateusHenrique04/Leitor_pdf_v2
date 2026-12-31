"""ui/quick_import_dialog.py — diálogo para colar texto livre ou importar URL."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.quick_import import create_pdf_from_text, fetch_url_article


class QuickImportDialog(QDialog):
    """Permite colar texto livre ou uma URL de artigo para abrir imediatamente no leitor."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Leitura rápida — Colar texto ou URL")
        self.setMinimumSize(520, 420)
        self.resize(560, 460)
        self.created_path: str | None = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)

        self._tabs = QTabWidget()

        # Aba 1: Colar texto
        tab_text = QWidget()
        tlay = QVBoxLayout(tab_text)
        tlay.setSpacing(8)
        self._title_edit = QLineEdit()
        self._title_edit.setPlaceholderText("Título (opcional)")
        self._text_edit = QTextEdit()
        self._text_edit.setPlaceholderText("Cole aqui o texto, artigo ou trecho que deseja ler e ouvir…")
        tlay.addWidget(QLabel("Título:"))
        tlay.addWidget(self._title_edit)
        tlay.addWidget(QLabel("Texto:"))
        tlay.addWidget(self._text_edit, 1)
        self._tabs.addTab(tab_text, "Colar texto")

        # Aba 2: Artigo da web (URL)
        tab_url = QWidget()
        ulay = QVBoxLayout(tab_url)
        ulay.setSpacing(8)
        self._url_edit = QLineEdit()
        self._url_edit.setPlaceholderText("https://exemplo.com/artigo")
        hint = QLabel(
            "O Ler Comigo baixa o artigo, limpa menus/anúncios e gera um PDF\n"
            "pronto para narração em voz alta, dicionário e grifos."
        )
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        ulay.addWidget(QLabel("Endereço do artigo (URL):"))
        ulay.addWidget(self._url_edit)
        ulay.addWidget(hint)
        ulay.addStretch(1)
        self._tabs.addTab(tab_url, "Importar URL")

        lay.addWidget(self._tabs, 1)

        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel_btn = QPushButton("Cancelar")
        cancel_btn.setObjectName("ghost")
        cancel_btn.clicked.connect(self.reject)
        self._ok_btn = QPushButton("Criar e abrir")
        self._ok_btn.setObjectName("primary")
        self._ok_btn.clicked.connect(self._submit)
        btns.addWidget(cancel_btn)
        btns.addWidget(self._ok_btn)
        lay.addLayout(btns)

    def _submit(self):
        try:
            if self._tabs.currentIndex() == 0:
                text = self._text_edit.toPlainText().strip()
                if not text:
                    QMessageBox.warning(self, "Texto vazio", "Cole algum texto antes de continuar.")
                    return
                title = self._title_edit.text().strip() or text.splitlines()[0][:50]
                pdf_path = create_pdf_from_text(title, text)
            else:
                url = self._url_edit.text().strip()
                title, text = fetch_url_article(url)
                pdf_path = create_pdf_from_text(title, text)
        except Exception as e:
            QMessageBox.critical(self, "Erro ao importar", str(e))
            return
        self.created_path = str(pdf_path)
        self.accept()
