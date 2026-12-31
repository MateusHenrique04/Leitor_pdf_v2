"""ui/flashcards_dialog.py — revisão de vocabulário com repetição espaçada (SRS)."""
from __future__ import annotations

import asyncio
import threading

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

import data.vocabulary as vocab
from config import VOICES, C
from core.tts import speak


class FlashcardsDialog(QDialog):
    """Sessão interativa de flashcards (SM-2) para o vocabulário salvo."""

    def __init__(self, parent=None, *, player=None, voice: str = ""):
        super().__init__(parent)
        self.setWindowTitle("Revisar vocabulário (Flashcards)")
        self.setMinimumSize(460, 360)
        self.resize(500, 400)
        self._player = player
        self._voice = voice or next(iter(VOICES.values()))
        self._queue: list[dict] = vocab.due_entries() or vocab.all_entries()
        self._idx = 0
        self._revealed = False

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)

        top = QHBoxLayout()
        self._progress = QLabel("")
        self._progress.setObjectName("muted")
        top.addWidget(self._progress, 1)
        self._audio_btn = QPushButton("🔊 Ouvir")
        self._audio_btn.setObjectName("flat")
        self._audio_btn.clicked.connect(self._speak_current)
        top.addWidget(self._audio_btn)
        lay.addLayout(top)

        card = QFrame()
        card.setStyleSheet(
            f"QFrame {{ background: {C['panel_alt']};"
            f" border: 1px solid {C['border_soft']}; border-radius: 12px; }}"
        )
        clay = QVBoxLayout(card)
        clay.setContentsMargins(20, 24, 20, 24)
        clay.setSpacing(12)

        self._term_lbl = QLabel("")
        self._term_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._term_lbl.setWordWrap(True)
        self._term_lbl.setStyleSheet(
            f"color: {C['text']}; font-size: 22px; font-weight: 700; border: none;"
        )
        clay.addWidget(self._term_lbl)

        self._meta_lbl = QLabel("")
        self._meta_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._meta_lbl.setStyleSheet(f"color: {C['text_dim']}; font-size: 11px; border: none;")
        clay.addWidget(self._meta_lbl)

        self._answer_lbl = QLabel("")
        self._answer_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._answer_lbl.setWordWrap(True)
        self._answer_lbl.setStyleSheet(
            f"color: {C['accent_text']}; font-size: 16px; font-weight: 600; border: none;"
        )
        clay.addWidget(self._answer_lbl)
        lay.addWidget(card, 1)

        self._reveal_btn = QPushButton("Mostrar resposta")
        self._reveal_btn.setObjectName("primary")
        self._reveal_btn.setFixedHeight(36)
        self._reveal_btn.clicked.connect(self._reveal)
        lay.addWidget(self._reveal_btn)

        self._rate_row = QFrame()
        rlay = QHBoxLayout(self._rate_row)
        rlay.setContentsMargins(0, 0, 0, 0)
        rlay.setSpacing(8)
        for q, label, obj in (
            (0, "Errei", "danger"),
            (1, "Difícil", "ghost"),
            (2, "Bom", "primary"),
            (3, "Fácil", "ghost"),
        ):
            b = QPushButton(label)
            b.setObjectName(obj)
            b.setFixedHeight(34)
            b.clicked.connect(lambda _=False, qual=q: self._rate(qual))
            rlay.addWidget(b, 1)
        self._rate_row.hide()
        lay.addWidget(self._rate_row)

        self._show_card()

    def _current(self) -> dict | None:
        if 0 <= self._idx < len(self._queue):
            return self._queue[self._idx]
        return None

    def _show_card(self):
        entry = self._current()
        if entry is None:
            self._progress.setText("Revisão concluída")
            self._term_lbl.setText(
                "Parabéns! Nenhum cartão pendente."
                if self._queue else "Seu vocabulário está vazio."
            )
            self._meta_lbl.setText(
                "Salve palavras pelo dicionário ou tradutor para estudá-las aqui."
            )
            self._answer_lbl.setText("")
            self._reveal_btn.hide()
            self._rate_row.hide()
            self._audio_btn.hide()
            return
        self._revealed = False
        self._progress.setText(f"Cartão {self._idx + 1} de {len(self._queue)}")
        self._term_lbl.setText(str(entry.get("term") or ""))
        lang = str(entry.get("source_lang") or "").upper()
        book = str(entry.get("book") or "")
        self._meta_lbl.setText(" · ".join(p for p in (lang, book) if p))
        self._answer_lbl.setText("")
        self._reveal_btn.show()
        self._rate_row.hide()

    def _reveal(self):
        entry = self._current()
        if entry is None:
            return
        self._revealed = True
        trans = str(entry.get("translation") or "(sem tradução)")
        ctx = str(entry.get("context") or "")
        self._answer_lbl.setText(f"{trans}\n\n{ctx}" if ctx else trans)
        self._reveal_btn.hide()
        self._rate_row.show()

    def _rate(self, quality: int):
        entry = self._current()
        if entry is None:
            return
        eid = str(entry.get("id") or "")
        if eid:
            vocab.review_entry(eid, quality)
        if quality == 0:
            # Reinsere no fim da sessão atual para reforçar agora mesmo
            self._queue.append(entry)
        self._idx += 1
        self._show_card()

    def _speak_current(self):
        entry = self._current()
        if entry is None or self._player is None:
            return
        term = str(entry.get("term") or "").strip()
        if not term:
            return
        voice = self._voice
        player = self._player

        def _run():
            audio, _ = asyncio.run(speak(term, voice, 0, allow_local_fallback=True))
            if audio:
                was_paused = player.is_paused
                player.unpause()
                player.play(audio)
                if was_paused:
                    # mantém tocando a palavra isolada sem afetar o livro
                    pass

        threading.Thread(target=_run, daemon=True).start()
