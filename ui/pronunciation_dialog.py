"""ui/pronunciation_dialog.py — gerenciador de pronúncias personalizadas e textos ignorados (TTS)."""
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
    """Permite cadastrar, listar e remover regras de pronúncia e termos/frases
    ignorados pelo TTS."""

    def __init__(self, parent=None, initial_word: str = ""):
        super().__init__(parent)
        self.setWindowTitle("Pronúncias e textos ignorados (TTS)")
        self.setMinimumSize(480, 420)
        self.resize(540, 460)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)

        info = QLabel(
            "Corrija como a voz pronuncia palavras/siglas ou marque \"Não ler\" "
            "para pular palavras e frases inteiras (ex.: cabeçalhos repetidos de página)."
        )
        info.setObjectName("muted")
        info.setWordWrap(True)
        lay.addWidget(info)

        form = QHBoxLayout()
        form.setSpacing(6)
        self._orig = QLineEdit(initial_word.strip())
        self._orig.setPlaceholderText("Palavra ou frase (ex.: PHILOSOPHY IN ITS INFANCY)")
        self._spoken = QLineEdit()
        self._spoken.setPlaceholderText("Como pronunciar (ex.: A P I)")
        add_btn = QPushButton("Salvar")
        add_btn.setObjectName("primary")
        add_btn.clicked.connect(self._add)
        form.addWidget(self._orig, 1)
        form.addWidget(self._spoken, 1)
        form.addWidget(add_btn)
        lay.addLayout(form)

        opts = QHBoxLayout()
        opts.setSpacing(14)
        self._skip_cb = QCheckBox("Não ler (ignorar este texto)")
        self._skip_cb.toggled.connect(self._on_skip_toggled)
        self._case_cb = QCheckBox("Diferenciar maiúsculas e minúsculas")
        opts.addWidget(self._skip_cb)
        opts.addWidget(self._case_cb)
        opts.addStretch(1)
        lay.addLayout(opts)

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

        self._orig.returnPressed.connect(self._on_orig_return)
        self._spoken.returnPressed.connect(self._add)
        if initial_word.strip():
            self._spoken.setFocus()
        self._refresh()

    def _on_skip_toggled(self, checked: bool):
        self._spoken.setEnabled(not checked)
        if checked:
            self._spoken.clear()
            self._spoken.setPlaceholderText("Ignorado (não será lido)")
        else:
            self._spoken.setPlaceholderText("Como pronunciar (ex.: A P I)")

    def _on_orig_return(self):
        if self._skip_cb.isChecked():
            self._add()
        else:
            self._spoken.setFocus()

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
            if r.get("skip") or not str(r.get("spoken") or "").strip():
                label = f"{r['original']}  →  [Ignorar / Não ler]{tag}"
            else:
                label = f"{r['original']}  →  {r['spoken']}{tag}"
            it = QListWidgetItem(label)
            it.setData(Qt.ItemDataRole.UserRole, r["id"])
            self._list.addItem(it)

    def _add(self):
        orig = self._orig.text().strip()
        skip = self._skip_cb.isChecked()
        spk = "" if skip else self._spoken.text().strip()
        if not orig or (not skip and not spk):
            return
        pron.add_rule(orig, spk, case_sensitive=self._case_cb.isChecked(), skip=skip)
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
