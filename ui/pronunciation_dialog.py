"""ui/pronunciation_dialog.py — gerenciador de pronúncias personalizadas para o TTS."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

import data.pronunciation as pron


class PronunciationDialog(QDialog):
    """Permite cadastrar, listar e remover regras de pronúncia do TTS."""

    def __init__(self, parent=None, initial_word: str = ""):
        super().__init__(parent)
        self.setWindowTitle("Pronúncias personalizadas (TTS)")
        self.setMinimumSize(460, 400)
        self.resize(500, 440)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)

        info = QLabel(
            "Corrija como a voz pronuncia nomes próprios, siglas ou termos técnicos.\n"
            "Exemplo: original \"API\" → como ler \"A P I\"."
        )
        info.setObjectName("muted")
        info.setWordWrap(True)
        lay.addWidget(info)

        form = QHBoxLayout()
        form.setSpacing(6)
        self._orig = QLineEdit(initial_word.strip())
        self._orig.setPlaceholderText("Texto original (ex.: API)")
        self._spoken = QLineEdit()
        self._spoken.setPlaceholderText("Como pronunciar (ex.: A P I)")
        add_btn = QPushButton("Salvar")
        add_btn.setObjectName("primary")
        add_btn.clicked.connect(self._add)
        form.addWidget(self._orig, 1)
        form.addWidget(self._spoken, 1)
        form.addWidget(add_btn)
        lay.addLayout(form)

        self._case_cb = QCheckBox("Diferenciar maiúsculas e minúsculas")
        lay.addWidget(self._case_cb)

        self._list = QListWidget()
        lay.addWidget(self._list, 1)

        footer = QHBoxLayout()
        del_btn = QPushButton("Remover selecionada")
        del_btn.setObjectName("danger")
        del_btn.clicked.connect(self._remove)
        close_btn = QPushButton("Fechar")
        close_btn.setObjectName("ghost")
        close_btn.clicked.connect(self.accept)
        footer.addWidget(del_btn)
        footer.addStretch(1)
        footer.addWidget(close_btn)
        lay.addLayout(footer)

        self._spoken.returnPressed.connect(self._add)
        if initial_word.strip():
            self._spoken.setFocus()
        self._refresh()

    def _refresh(self):
        self._list.clear()
        rules = pron.all_rules()
        if not rules:
            it = QListWidgetItem("Nenhuma regra cadastrada ainda.")
            it.setFlags(Qt.ItemFlag.NoItemFlags)
            self._list.addItem(it)
            return
        for r in rules:
            tag = " [Aa]" if r.get("case_sensitive") else ""
            it = QListWidgetItem(f"{r['original']}  →  {r['spoken']}{tag}")
            it.setData(Qt.ItemDataRole.UserRole, r["id"])
            self._list.addItem(it)

    def _add(self):
        orig = self._orig.text().strip()
        spk = self._spoken.text().strip()
        if not orig or not spk:
            return
        pron.add_rule(orig, spk, case_sensitive=self._case_cb.isChecked())
        self._orig.clear()
        self._spoken.clear()
        self._refresh()
        self._orig.setFocus()

    def _remove(self):
        it = self._list.currentItem()
        if it is None:
            return
        rid = it.data(Qt.ItemDataRole.UserRole)
        if rid:
            pron.remove_rule(rid)
            self._refresh()
