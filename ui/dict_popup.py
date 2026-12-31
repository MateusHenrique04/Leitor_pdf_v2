"""ui/dict_popup.py — popups do dicionário e do tradutor (clique/seleção no PDF)."""
from __future__ import annotations

import threading
import weakref

from PySide6.QtCore import QObject, QPoint, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

import data.prefs as prefs
import data.vocabulary as vocab
from config import C
from core import dictionary as dic
from core import translator as tr
from ui.theme import mono_font
from ui.widgets import ask_yes_no

_LANG_TAG = {"pt-BR": "PT-BR", "en": "EN", "es": "ES", "de": "DE"}
_TARGET_LANGS = [
    ("PT-BR", "pt-BR"),
    ("EN", "en"),
    ("ES", "es"),
    ("FR", "fr"),
    ("DE", "de"),
    ("IT", "it"),
]


def ensure_translate_privacy(parent) -> bool:
    """Aviso exibido uma única vez antes do primeiro envio de texto para
    serviços externos de tradução (Google Translate / MyMemory)."""
    if prefs.get_all().get("translate_privacy_ack"):
        return True
    accepted = ask_yes_no(
        parent,
        "Privacidade da tradução",
        "Para traduzir o texto selecionado, o trecho é enviado pela internet "
        "aos serviços externos Google Translate ou MyMemory.\n\n"
        "Deseja continuar e lembrar esta escolha?",
    )
    if accepted:
        prefs.set_value("translate_privacy_ack", True)
    return bool(accepted)


class _RoundedPopup(QFrame):
    """Base para popups sem moldura com cantos arredondados e fechamento
    automático ao clicar fora ou apertar Esc (Qt.Popup)."""

    def __init__(self, parent):
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, 10, 10)
        p.fillPath(path, QColor(C["panel_alt2"]))
        p.setPen(QPen(QColor(C["border_soft"]), 1))
        p.drawPath(path)

    @staticmethod
    def _title(text: str) -> QLabel:
        lb = QLabel(text)
        lb.setObjectName("dictWord")
        return lb

    @staticmethod
    def _muted(text: str) -> QLabel:
        lb = QLabel(text)
        lb.setObjectName("muted")
        lb.setWordWrap(True)
        return lb

    def show_near(self, global_pos: QPoint):
        screen = QGuiApplication.screenAt(global_pos) or QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        x, y = global_pos.x() + 15, global_pos.y() + 15
        if x + self.width() > area.right():
            x = global_pos.x() - self.width() - 15
        if y + self.height() > area.bottom():
            y = max(area.top() + 8, area.bottom() - self.height() - 10)
        self.move(max(area.left() + 4, x), y)
        self.show()


class _InlineTranslateBridge(QObject):
    """Ponte thread-safe para entregar tradução inline ao DictPopup sem risco
    de `RuntimeError` caso o popup (WA_DeleteOnClose) seja fechado antes da
    resposta chegar."""
    done = Signal(object)


class DictPopup(_RoundedPopup):
    """Popup de definição de palavra com botão para traduzir para PT-BR."""

    def __init__(self, parent, word: str, result: dict | None,
                 detected_lang: str | None = None):
        super().__init__(parent)
        self._word = word
        self._detected_lang = detected_lang
        self._inline_translation = ""
        self._inline_source_lang = ""
        self._alive = True

        outer = QVBoxLayout(self)
        outer.setContentsMargins(4, 8, 4, 8)
        outer.setSpacing(4)

        self._content = QWidget()
        self._lay = QVBoxLayout(self._content)
        self._lay.setContentsMargins(10, 8, 10, 4)
        self._lay.setSpacing(4)

        saved_entry = vocab.lookup_term(word)
        if saved_entry and saved_entry.get("translation"):
            saved_lbl = QLabel(f"★ Vocabulário salvo: {saved_entry['translation']}")
            saved_lbl.setObjectName("dictPos")
            saved_lbl.setWordWrap(True)
            saved_lbl.setContentsMargins(2, 0, 2, 4)
            self._lay.addWidget(saved_lbl)

        network_error = bool(result and result.get("_network_error"))
        if network_error:
            self._lay.addWidget(self._title(f'"{word}"'))
            self._lay.addWidget(self._muted("Sem conexão com a internet.\n"
                                            "Verifique sua rede e tente novamente."))
        elif result:
            hdr = QFrame()
            hdr.setObjectName("dictHeader")
            hrow = QHBoxLayout(hdr)
            hrow.setContentsMargins(12, 8, 10, 8)
            hrow.addWidget(self._title(result["word"].lower()), 1)
            tag = QLabel(_LANG_TAG.get(result["lang"], result["lang"]))
            tag.setObjectName("langTag")
            hrow.addWidget(tag, 0, Qt.AlignmentFlag.AlignVCenter)
            self._lay.addWidget(hdr)
            if result.get("phonetic"):
                ph = self._muted(result["phonetic"])
                ph.setFont(mono_font(10))
                self._lay.addWidget(ph)
            for meaning in result["meanings"]:
                pos = QLabel(meaning["part_of_speech"])
                pos.setObjectName("dictPos")
                pos.setContentsMargins(2, 8, 0, 0)
                self._lay.addWidget(pos)
                for i, d in enumerate(meaning["definitions"], 1):
                    lb = QLabel(f"{i}.  {d}")
                    lb.setObjectName("dictDef")
                    lb.setWordWrap(True)
                    lb.setContentsMargins(6, 0, 0, 0)
                    self._lay.addWidget(lb)
        else:
            self._lay.addWidget(self._title(f'"{word}"'))
            self._lay.addWidget(self._muted("Definição não encontrada."))

        # Bloco de tradução inline (exibido ao clicar em "Traduzir").
        self._trans_box = QFrame()
        self._trans_box.setObjectName("translateBox")
        tlay = QVBoxLayout(self._trans_box)
        tlay.setContentsMargins(10, 6, 10, 6)
        tlay.setSpacing(2)
        self._trans_badge = QLabel("")
        self._trans_badge.setObjectName("dictPos")
        self._trans_label = QLabel("")
        self._trans_label.setObjectName("translateText")
        self._trans_label.setWordWrap(True)
        tlay.addWidget(self._trans_badge)
        tlay.addWidget(self._trans_label)
        self._trans_box.hide()
        self._lay.addWidget(self._trans_box)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(self._content)
        outer.addWidget(scroll)

        footer = QHBoxLayout()
        footer.setContentsMargins(10, 2, 10, 0)
        self._trans_btn = QPushButton("Traduzir → PT-BR")
        self._trans_btn.setObjectName("flat")
        self._trans_btn.clicked.connect(self._request_translation)
        footer.addWidget(self._trans_btn, 0, Qt.AlignmentFlag.AlignLeft)
        self._save_vocab_btn = QPushButton("Salvar")
        self._save_vocab_btn.setObjectName("flat")
        self._save_vocab_btn.setToolTip("Salvar palavra e tradução no vocabulário (Anki)")
        self._save_vocab_btn.clicked.connect(self._save_to_vocab)
        self._save_vocab_btn.hide()
        footer.addWidget(self._save_vocab_btn, 0, Qt.AlignmentFlag.AlignLeft)
        footer.addStretch(1)
        hint = self._muted("Esc para fechar")
        footer.addWidget(hint, 0, Qt.AlignmentFlag.AlignRight)
        outer.addLayout(footer)

        self.setFixedWidth(380)
        self._refit()

    def _refit(self):
        screen = QGuiApplication.primaryScreen().availableGeometry()
        self._content.setFixedWidth(360)
        self._content.adjustSize()
        height = min(self._content.sizeHint().height() + 62, int(screen.height() * 0.7))
        self.setFixedHeight(max(130, height))

    def _request_translation(self):
        parent_win = self.parent()
        pos = self.pos()
        word = self._word
        src = None if not self._detected_lang else self._detected_lang
        if not ensure_translate_privacy(parent_win):
            return
        if not self._alive:
            if parent_win is not None and hasattr(parent_win, "_open_translate_popup"):
                parent_win._open_translate_popup(word, pos)
            return
        self._trans_btn.setEnabled(False)
        self._trans_badge.setText("TRADUÇÃO")
        self._trans_label.setText("Traduzindo…")
        self._trans_box.show()
        self._refit()

        bridge = _InlineTranslateBridge(parent_win)
        popup_ref = weakref.ref(self)

        def _deliver(result):
            try:
                popup = popup_ref()
                if popup is not None and popup._alive:
                    popup._on_inline_translation(result)
            finally:
                bridge.deleteLater()

        bridge.done.connect(_deliver)

        threading.Thread(
            target=self._fetch_translation,
            args=(word, src, bridge),
            daemon=True,
        ).start()

    @staticmethod
    def _fetch_translation(word: str, source_lang: str | None, bridge: _InlineTranslateBridge):
        result = tr.translate(word, target_lang="pt-BR", source_lang=source_lang)
        try:
            bridge.done.emit(result)
        except RuntimeError:
            pass

    def _on_inline_translation(self, result):
        if not self._alive:
            return
        self._trans_btn.setEnabled(True)
        if result and result.get("_network_error"):
            self._trans_badge.setText("TRADUÇÃO")
            self._trans_label.setText("Sem conexão com a internet.")
        elif result and result.get("translation"):
            sl = tr.lang_label(result.get("source_lang"))
            tl = tr.lang_label(result.get("target_lang"))
            self._trans_badge.setText(f"{sl} → {tl}")
            self._inline_source_lang = result.get("source_lang") or ""
            self._inline_translation = result["translation"]
            self._trans_label.setText(self._inline_translation)
            self._save_vocab_btn.setText("Salvar")
            self._save_vocab_btn.setEnabled(True)
            self._save_vocab_btn.show()
        else:
            self._trans_badge.setText("TRADUÇÃO")
            self._trans_label.setText("Tradução não disponível.")
            self._inline_translation = ""
            self._save_vocab_btn.hide()
        self._trans_box.show()
        self._refit()

    def _save_to_vocab(self):
        if not self._inline_translation:
            return
        book = ""
        parent = self.parent()
        if parent is not None and getattr(parent, "current_path", None):
            import os
            book = os.path.basename(parent.current_path)
        vocab.add_entry(
            self._word,
            self._inline_translation,
            source_lang=self._inline_source_lang,
            target_lang="pt-BR",
            book=book,
        )
        self._save_vocab_btn.setText("Salvo ✓")
        self._save_vocab_btn.setEnabled(False)

    def closeEvent(self, event):
        self._alive = False
        super().closeEvent(event)


class TranslatePopup(_RoundedPopup):
    """Popup de tradução de trechos/frases selecionadas."""

    target_lang_changed = Signal(str)

    def __init__(self, parent, text: str, result: dict | None = None,
                 loading: bool = False, target_lang: str = "pt-BR"):
        super().__init__(parent)
        self._original = tr.clean_text(text)
        self._source_lang = ""
        self._translated = ""
        self._target_lang = target_lang or "pt-BR"

        outer = QVBoxLayout(self)
        outer.setContentsMargins(4, 8, 4, 8)
        outer.setSpacing(4)

        self._content = QWidget()
        lay = QVBoxLayout(self._content)
        lay.setContentsMargins(10, 8, 10, 4)
        lay.setSpacing(6)

        hdr = QFrame()
        hdr.setObjectName("dictHeader")
        hrow = QHBoxLayout(hdr)
        hrow.setContentsMargins(12, 7, 10, 7)
        title = QLabel("Tradução")
        title.setObjectName("dictPos")
        hrow.addWidget(title, 1)
        self._lang_tag = QLabel(f"AUTO → {tr.lang_label(self._target_lang)}")
        self._lang_tag.setObjectName("langTag")
        hrow.addWidget(self._lang_tag, 0, Qt.AlignmentFlag.AlignVCenter)
        self._target_combo = QComboBox()
        self._target_combo.setToolTip("Idioma de destino")
        for label, code in _TARGET_LANGS:
            self._target_combo.addItem(label, code)
        idx = self._target_combo.findData(self._target_lang)
        self._target_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self._target_combo.currentIndexChanged.connect(self._on_target_combo)
        hrow.addWidget(self._target_combo, 0, Qt.AlignmentFlag.AlignVCenter)
        lay.addWidget(hdr)

        self._body = QLabel("")
        self._body.setObjectName("translateText")
        self._body.setWordWrap(True)
        self._body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._body.setContentsMargins(4, 2, 4, 2)
        lay.addWidget(self._body)

        preview = self._original if len(self._original) <= 220 else self._original[:220] + "…"
        self._orig_label = QLabel(preview)
        self._orig_label.setObjectName("translateOriginal")
        self._orig_label.setWordWrap(True)
        self._orig_label.setContentsMargins(4, 4, 4, 0)
        lay.addWidget(self._orig_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(self._content)
        outer.addWidget(scroll)

        footer = QHBoxLayout()
        footer.setContentsMargins(10, 2, 10, 0)
        self._copy_btn = QPushButton("Copiar tradução")
        self._copy_btn.setObjectName("flat")
        self._copy_btn.clicked.connect(self._copy)
        self._copy_btn.setEnabled(False)
        footer.addWidget(self._copy_btn, 0, Qt.AlignmentFlag.AlignLeft)
        self._save_vocab_btn = QPushButton("Salvar")
        self._save_vocab_btn.setObjectName("flat")
        self._save_vocab_btn.setToolTip("Salvar no vocabulário (exportável para Anki)")
        self._save_vocab_btn.clicked.connect(self._save_to_vocab)
        self._save_vocab_btn.setEnabled(False)
        footer.addWidget(self._save_vocab_btn, 0, Qt.AlignmentFlag.AlignLeft)
        footer.addStretch(1)
        footer.addWidget(self._muted("Esc para fechar"), 0, Qt.AlignmentFlag.AlignRight)
        outer.addLayout(footer)

        self.setFixedWidth(410)
        if loading:
            self._body.setText("Traduzindo…")
            self._refit()
        else:
            self.set_result(result)

    def _on_target_combo(self):
        code = self._target_combo.currentData()
        if code and code != self._target_lang:
            self._target_lang = code
            self._body.setText("Traduzindo…")
            self._copy_btn.setEnabled(False)
            self._lang_tag.setText(f"AUTO → {tr.lang_label(code)}")
            self.target_lang_changed.emit(code)

    def _copy(self):
        if self._translated:
            QGuiApplication.clipboard().setText(self._translated)
            self._copy_btn.setText("Copiado!")

    def set_result(self, result: dict | None):
        if result and result.get("_network_error"):
            self._lang_tag.setText("OFFLINE")
            self._body.setText("Sem conexão com a internet.\n"
                               "Verifique sua rede e tente novamente.")
            self._translated = ""
            self._copy_btn.setEnabled(False)
            self._save_vocab_btn.setEnabled(False)
            self._save_vocab_btn.setText("Salvar")
        elif result and result.get("translation"):
            sl = tr.lang_label(result.get("source_lang"))
            tl = tr.lang_label(result.get("target_lang"))
            self._lang_tag.setText(f"{sl} → {tl}")
            self._source_lang = result.get("source_lang") or ""
            self._translated = result["translation"]
            self._body.setText(self._translated)
            self._copy_btn.setText("Copiar tradução")
            self._copy_btn.setEnabled(True)
            self._save_vocab_btn.setText("Salvar")
            self._save_vocab_btn.setEnabled(True)
        else:
            self._lang_tag.setText("AUTO → PT-BR")
            self._body.setText("Tradução não disponível para este trecho.")
            self._translated = ""
            self._copy_btn.setEnabled(False)
            self._save_vocab_btn.setEnabled(False)
            self._save_vocab_btn.setText("Salvar")
        self._refit()

    def _save_to_vocab(self):
        if not self._translated:
            return
        book = ""
        parent = self.parent()
        if parent is not None and getattr(parent, "current_path", None):
            import os
            book = os.path.basename(parent.current_path)
        vocab.add_entry(
            self._original,
            self._translated,
            source_lang=self._source_lang,
            target_lang=self._target_lang,
            book=book,
        )
        self._save_vocab_btn.setText("Salvo ✓")
        self._save_vocab_btn.setEnabled(False)

    def _refit(self):
        screen = QGuiApplication.primaryScreen().availableGeometry()
        self._content.setFixedWidth(390)
        self._content.adjustSize()
        height = min(self._content.sizeHint().height() + 62, int(screen.height() * 0.7))
        self.setFixedHeight(max(140, height))


class DictPopupMixin:
    def _on_word_click(self, x: float, y: float, global_pos: QPoint,
                       page: int | None = None):
        """Clique (sem arrastar) numa palavra da página."""
        if not self.renderer:
            return
        pg = self.current_page if page is None else page
        threading.Thread(
            target=self._fetch_and_show,
            args=(self.renderer, pg, x, y, global_pos),
            daemon=True,
        ).start()

    def _fetch_and_show(self, renderer, page: int, x: float, y: float, global_pos: QPoint):
        """Background: acha a palavra, busca a definição e entrega por sinal."""
        try:
            word = renderer.word_at(page, x, y)
        except Exception:
            word = None
        if not word:
            return
        result = dic.lookup(word, self._detected_lang)
        if self._alive:
            self.sig_dict.emit(word, result, global_pos)

    def _show_dict_popup(self, word: str, result, global_pos: QPoint):
        if getattr(self, "_dict_popup", None) is not None:
            try:
                self._dict_popup.close()
            except RuntimeError:
                pass   # já destruído pelo Qt
        popup = DictPopup(self, word, result, self._detected_lang)
        self._dict_popup = popup
        popup.show_near(global_pos)

    def _on_translate_click(self, text: str, global_pos: QPoint):
        """Abre o popup de tradução e busca a tradução em background."""
        cleaned = tr.clean_text(text)
        if not cleaned:
            return
        if not ensure_translate_privacy(self):
            return
        if getattr(self, "_translate_popup", None) is not None:
            try:
                self._translate_popup.close()
            except RuntimeError:
                pass
        target = prefs.get_all().get("translate_target_lang") or "pt-BR"
        popup = TranslatePopup(self, cleaned, loading=True, target_lang=target)
        popup.target_lang_changed.connect(
            lambda lang: self._change_translate_target(cleaned, lang, global_pos)
        )
        self._translate_popup = popup
        popup.show_near(global_pos)

        self._trans_req_token = getattr(self, "_trans_req_token", 0) + 1
        token = self._trans_req_token
        threading.Thread(
            target=self._fetch_translation_and_show,
            args=(token, cleaned, target, global_pos),
            daemon=True,
        ).start()

    def _change_translate_target(self, text: str, target_lang: str, global_pos: QPoint):
        prefs.set_value("translate_target_lang", target_lang)
        self._trans_req_token = getattr(self, "_trans_req_token", 0) + 1
        token = self._trans_req_token
        threading.Thread(
            target=self._fetch_translation_and_show,
            args=(token, text, target_lang, global_pos),
            daemon=True,
        ).start()

    def _fetch_translation_and_show(self, token: int, text: str, target_lang: str, global_pos: QPoint):
        result = tr.translate(text, target_lang=target_lang)
        if self._alive and token == getattr(self, "_trans_req_token", 0):
            self.sig_translate.emit(text, result, global_pos)

    def _show_translate_popup(self, text: str, result, global_pos: QPoint):
        popup = getattr(self, "_translate_popup", None)
        if popup is not None:
            try:
                if popup.isVisible():
                    popup.set_result(result)
                    return
            except RuntimeError:
                pass
        target = prefs.get_all().get("translate_target_lang") or "pt-BR"
        popup = TranslatePopup(self, text, result=result, loading=False, target_lang=target)
        popup.target_lang_changed.connect(
            lambda lang: self._change_translate_target(text, lang, global_pos)
        )
        self._translate_popup = popup
        popup.show_near(global_pos)
