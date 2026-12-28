"""
ui/app.py — janela principal (PySide6).

Layout:
  ┌───────────────────────────────────────────────┐
  │ TOPO: biblioteca · título · página · zoom ·   │
  │       busca · grifar · sumário · grifos ·     │
  │       lido · foco · mais                      │
  │ ──────────────────────────────────────────── │
  │              PÁGINA (PageView)                │
  │ ──────────────────────────────────────────── │
  │ TRANSPORTE: play · linha do tempo · voz/vel.  │
  └───────────────────────────────────────────────┘

A área central é um QStackedWidget: página 0 = leitor (layout acima),
página 1 = LibraryView (grade de capas, Ctrl+B), usada para escolher o livro.

Regra: lógica de negócio fica em core/ e data/. Este arquivo orquestra a UI e
chama os módulos, usando mixins (um por assunto, como antes).

Threads: a leitura (TTS), a abertura de PDF, a busca e o dicionário rodam em
threads de fundo. Elas NUNCA tocam em widgets — só emitem os sinais `sig_*`
abaixo, que o Qt entrega na thread da interface.
"""
import datetime
import logging
import os
import threading
import time
from logging.handlers import RotatingFileHandler

from PySide6.QtCore import QByteArray, QEvent, Qt, QTimer, Signal
from PySide6.QtGui import QCursor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

import data.backup as backup
import data.highlights as highlights
import data.history as hist
import data.library as lib
import data.prefs as prefs
import data.vocabulary as vocab
from config import (
    BASE,
    DEFAULT_FIT_MODE,
    DEFAULT_HIGHLIGHT_LABEL,
    DEFAULT_PAGE_THEME,
    DEFAULT_READING_HIGHLIGHT_MODE,
    DEFAULT_SCROLL_MODE,
    DEFAULT_SPEED,
    DEFAULT_VOICE,
    DEFAULT_VOLUME,
    FIT_MODES,
    GEOMETRY_FILE,
    HIGHLIGHT_COLORS,
    PAGE_THEMES,
    READING_HIGHLIGHT_MODES,
    SCROLL_MODES,
    SPEEDS,
    SUPPORTED_FILE_FILTER,
    VOICES,
)
from core import tts_cache
from core.duration import BookTimeline
from core.generation import GenerationGuard
from core.offline_audio import (
    collect_book_chunks,
    delete_book_offline_audio,
    download_book_audio,
    has_offline_book,
)
from core.pdf_renderer import PDFOpenError, PDFRenderer
from core.player import Player
from ui.appearance_popup import AppearancePopup
from ui.collapsible import EdgeHandle, SideDock
from ui.dict_popup import DictPopupMixin
from ui.focus_dialog import FocusMixin
from ui.highlights_mixin import HighlightsMixin
from ui.highlights_popup import HighlightsPopup
from ui.library_view import LibraryView, entries_from_library
from ui.offline_dialog import OfflineBooksDialog, format_size_mb
from ui.page_view import PageView
from ui.reading import ReadingMixin
from ui.search import SearchBar, SearchMixin
from ui.stats_dialog import StatsDialog
from ui.sync_mixin import SyncMixin
from ui.toc_window import TocMixin, TocPopup
from ui.topbar import TopBar
from ui.transport import TransportBar
from ui.widgets import ask_yes_no

log = logging.getLogger(__name__)


def _configure_logging() -> None:
    """Configura log no console e em arquivo rotativo (essencial no .exe com
    console=False, onde stdout/stderr são descartados)."""
    root = logging.getLogger()
    if root.handlers:
        return
    root.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(fmt)
    root.addHandler(stream_handler)
    try:
        log_dir = BASE / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_dir / "lercomigo.log",
            maxBytes=1_000_000,
            backupCount=3,
            encoding="utf-8",
        )
        file_handler.setFormatter(fmt)
        root.addHandler(file_handler)
    except OSError:
        pass


_configure_logging()

# O zoom da versão Tk (padrão 2,5) tinha outra base de cálculo; usar a mesma
# chave abriria o app com a página enorme. A nova guarda em chave própria.
_ZOOM_PREF = "zoom_qt"

# Modo foco automático: quanto tempo o mouse fica parado sobre o PDF (ou a
# leitura em voz alta começa) antes de as barras laterais recolherem.
AUTO_COLLAPSE_MS = 1800


class App(ReadingMixin, HighlightsMixin, SearchMixin, DictPopupMixin,
          TocMixin, FocusMixin, SyncMixin, QMainWindow):
    # Threads de fundo → interface
    sig_show_page = Signal(int)
    sig_follow = Signal()
    sig_status = Signal(str, bool)
    sig_book_opened = Signal(str, object, int)
    sig_book_failed = Signal(str, str, int)
    sig_dict = Signal(str, object, object)
    sig_translate = Signal(str, object, object)
    sig_lib_changed = Signal()
    sig_search_done = Signal(int, list)
    sig_remote_progress = Signal(str, int, int)
    sig_tts_unavailable = Signal()
    sig_playback_ended = Signal()
    sig_offline_progress = Signal(int, int, int)
    sig_offline_done = Signal(int, int, int, bool)

    # ──────────────────────────────────────────────────────────────
    # INIT
    # ──────────────────────────────────────────────────────────────

    def __init__(self):
        super().__init__()
        self.setWindowTitle("LER COMIGO")
        self.setMinimumSize(1000, 640)
        self._geo_file = GEOMETRY_FILE
        self._restore_geometry()

        # Preferências persistidas (ver data/prefs.py)
        p = prefs.get_all()
        self._pref_voice_name = p.get("voice") or DEFAULT_VOICE
        if self._pref_voice_name not in VOICES:
            self._pref_voice_name = DEFAULT_VOICE
        self._pref_speed_label = p.get("speed") or DEFAULT_SPEED
        if self._pref_speed_label not in SPEEDS:
            self._pref_speed_label = DEFAULT_SPEED
        volume = p.get("volume")
        self._pref_volume = DEFAULT_VOLUME if volume is None else max(0.0, min(1.0, volume))
        self._pref_highlight_label = p.get("highlight_color_label") or DEFAULT_HIGHLIGHT_LABEL
        if self._pref_highlight_label not in HIGHLIGHT_COLORS:
            self._pref_highlight_label = DEFAULT_HIGHLIGHT_LABEL
        self._pref_reading_hl_label = p.get("reading_highlight_color_label") or "🔵 Ciano"
        if self._pref_reading_hl_label not in HIGHLIGHT_COLORS:
            self._pref_reading_hl_label = "🔵 Ciano"
        hl_mode = p.get("reading_highlight_mode")
        self._pref_reading_hl_mode = (
            hl_mode if hl_mode in READING_HIGHLIGHT_MODES else DEFAULT_READING_HIGHLIGHT_MODE
        )
        zoom = p.get(_ZOOM_PREF)
        self._pref_zoom = 1.0 if zoom is None else max(1.0, min(5.0, float(zoom)))
        autoscroll = p.get("autoscroll")
        self._pref_autoscroll = True if autoscroll is None else bool(autoscroll)
        fit = p.get("fit_mode")
        self._pref_fit_mode = fit if fit in FIT_MODES else DEFAULT_FIT_MODE
        scroll = p.get("scroll_mode")
        self._pref_scroll_mode = scroll if scroll in SCROLL_MODES else DEFAULT_SCROLL_MODE
        theme = p.get("page_theme")
        self._pref_page_theme = theme if theme in PAGE_THEMES else DEFAULT_PAGE_THEME
        self._reading_mode = bool(p.get("reading_mode"))
        self._pref_drag_scroll = bool(p.get("drag_scroll"))
        auto_collapse = p.get("auto_collapse")
        self._pref_auto_collapse = True if auto_collapse is None else bool(auto_collapse)

        # Estado do livro / leitura
        self.renderer = None
        self.player = Player()
        self.current_path: str | None = None
        self.current_page = 0
        self.current_chunk_idx = 0
        self.total_pages = 0
        # Token de geração do loop de leitura: só a execução mais recente
        # escreve estado e toca áudio (ver core/generation.py).
        self._read_gen = GenerationGuard()
        self._voice = VOICES[self._pref_voice_name]
        self._speed = SPEEDS[self._pref_speed_label]
        self._session_start = datetime.datetime.now().strftime("%d/%m/%Y %H:%M")
        self._session_secs = 0.0
        self._session_saved_secs = 0.0
        self._session_entry_idx: int | None = None
        self._timer_running = False
        self._last_tick = 0.0

        self._ephemeral_highlights: list[dict] = []   # fundo do trecho lido
        self._word_highlights: list[dict] = []        # palavra falada agora
        self._current_text = ""
        self._timeline = None
        self._reading_pos: tuple | None = None
        self._anchor_seconds = 0.0
        self._detected_lang: str | None = None
        self._state_lock = threading.Lock()
        self._autoscroll_enabled = self._pref_autoscroll
        self._follow_suppressed = False     # True logo após pular para um resultado de busca
        self._scroll_loop_dirty = False     # True quando usuário rolou para outra página com TTS pausado
        self._pending_focus_y: float | None = None
        self._open_token = 0
        self._alive = True                  # False após o fechamento — impede callbacks órfãos
        self._highlight_color_hex = HIGHLIGHT_COLORS[self._pref_highlight_label]
        self._reading_highlight_color_hex = HIGHLIGHT_COLORS[self._pref_reading_hl_label]
        self._dict_popup = None
        self._translate_popup = None

        self.player.volume = self._pref_volume
        self._init_search()
        self._init_focus()
        self._sleep_end_time: float | None = None
        self._sleep_timer = QTimer(self)
        self._sleep_timer.setSingleShot(True)
        self._sleep_timer.timeout.connect(self._on_sleep_timeout)

        # Recolhimento automático das barras (ver _schedule_auto_collapse).
        self._collapse_timer = QTimer(self)
        self._collapse_timer.setSingleShot(True)
        self._collapse_timer.setInterval(AUTO_COLLAPSE_MS)
        self._collapse_timer.timeout.connect(self._auto_collapse_now)

        self._build()
        self._connect()
        self._init_sync()
        self._apply_reading_mode()
        self._setup_shortcuts()
        self._refresh_lib()
        self._show_library()        # o app abre na biblioteca

        # Relógio da janela: cronômetro da sessão e barra de tempo.
        self._clock = QTimer(self)
        self._clock.setInterval(250)
        self._clock.timeout.connect(self._tick_timer)
        self._clock.start()
        # Volume vira preferência só depois que o slider para (evita gravar
        # o arquivo a cada pixel arrastado).
        self._volume_save = QTimer(self)
        self._volume_save.setSingleShot(True)
        self._volume_save.setInterval(400)
        self._volume_save.timeout.connect(
            lambda: prefs.set_value("volume", self.player.volume))
        # Posição ao rolar no modo contínuo é gravada com debounce.
        self._scroll_save_timer = QTimer(self)
        self._scroll_save_timer.setSingleShot(True)
        self._scroll_save_timer.setInterval(500)
        self._scroll_save_timer.timeout.connect(self._save_scroll_position)

        # Limpeza automática do cache TTS temporário (> 30 dias / > 150 MB).
        threading.Thread(
            target=tts_cache.prune_expired,
            name="tts-cache-prune",
            daemon=True,
        ).start()

    # ──────────────────────────────────────────────────────────────
    # BUILD
    # ──────────────────────────────────────────────────────────────

    def _build(self):
        root = QWidget()
        root.setObjectName("root")
        root.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        # Página 0 = leitor, página 1 = biblioteca (grade de capas).
        self.library_view = LibraryView()
        self.stack = QStackedWidget()
        self.stack.addWidget(root)
        self.stack.addWidget(self.library_view)
        self.setCentralWidget(self.stack)

        col = QVBoxLayout(root)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        self.topbar = TopBar()
        self.topbar.set_auto_collapse(self._pref_auto_collapse)
        self.topbar.set_drag_scroll(self._pref_drag_scroll)
        self.topbar.set_highlight_color(self._highlight_color_hex)
        self.search_bar = SearchBar()
        self.view = PageView()
        self.view.restore(
            self._pref_zoom, self._pref_fit_mode, self._pref_page_theme,
            self._pref_scroll_mode, self._pref_drag_scroll,
        )
        self.transport = TransportBar(
            self._autoscroll_enabled,
            self._pref_voice_name,
            self._pref_speed_label,
            self._pref_volume,
        )
        # A barra superior fica num dock (anima a altura) para sair de cena no
        # modo leitura; a faixa de borda só aparece com ela recolhida.
        self.top_dock = SideDock(self.topbar, "top")
        self.top_handle = EdgeHandle("Mostrar barra superior", "horizontal")
        self.top_handle.hide()
        col.addWidget(self.top_handle)
        col.addWidget(self.top_dock)
        col.addWidget(self.search_bar)
        col.addWidget(self.view, 1)
        col.addWidget(self.transport)

        # Popups ancorados aos botões da barra superior.
        self.toc_popup = TocPopup(self)
        self.hl_panel = HighlightsPopup(self._pref_highlight_label, self)
        self.appearance_popup = AppearancePopup(
            self.view.page_theme,
            self.view.fit_mode,
            self.view.zoom,
            self._pref_reading_hl_label,
            self._pref_reading_hl_mode,
            self.view.scroll_mode,
            self,
        )

    def _connect(self):
        # Threads de fundo → UI
        self.sig_show_page.connect(self._show_page)
        self.sig_follow.connect(self._follow_highlight)
        self.sig_status.connect(lambda text, err: self.transport.show_status(text, err))
        self.sig_book_opened.connect(self._on_book_opened)
        self.sig_book_failed.connect(self._on_book_open_failed)
        self.sig_dict.connect(self._show_dict_popup)
        self.sig_translate.connect(self._show_translate_popup)
        self.sig_search_done.connect(self._on_search_done)
        self.sig_lib_changed.connect(self._on_lib_changed)
        self.sig_remote_progress.connect(self._on_remote_progress)
        self.sig_tts_unavailable.connect(self._on_tts_unavailable)
        self.sig_playback_ended.connect(self._on_playback_ended)
        self.sig_offline_progress.connect(self._on_offline_progress)
        self.sig_offline_done.connect(self._on_offline_done)

        # Biblioteca (tela em grade)
        self.library_view.book_selected.connect(self._on_library_pick)
        self.library_view.open_file_requested.connect(self._open_file)
        self.library_view.remove_requested.connect(self._remove_book)
        self.library_view.back_requested.connect(self._show_reader)
        self.library_view.files_dropped.connect(self._on_files_dropped)
        self.library_view.stats_requested.connect(self._open_stats_dialog)
        self.library_view.shelf_changed.connect(self._on_shelf_changed)
        self.topbar.library_clicked.connect(self._show_library)

        # Topo
        self.topbar.appearance_clicked.connect(self._show_appearance_popup)
        self.topbar.toggle_reading.connect(self._toggle_reading_mode)
        self.topbar.page_committed.connect(self._on_page_seek)
        self.topbar.search_clicked.connect(self._open_search)
        self.topbar.drag_scroll_toggled.connect(self._on_drag_scroll_toggled)
        self.topbar.mark_toggled.connect(self.view.set_mark_mode)

        # Popover Aa (aparência)
        ap = self.appearance_popup
        ap.page_theme_selected.connect(self._set_page_theme)
        ap.fit_mode_selected.connect(self._set_fit_mode)
        ap.scroll_mode_selected.connect(self._set_scroll_mode)
        ap.zoom_in.connect(self.view.zoom_in)
        ap.zoom_out.connect(self.view.zoom_out)
        ap.zoom_reset.connect(self._zoom_reset)
        ap.color_changed.connect(self._on_reading_color_changed)
        ap.reading_highlight_mode_changed.connect(self._on_reading_highlight_mode_changed)

        # Página
        self.view.zoom_changed.connect(self._on_zoom_changed)
        self.view.clicked.connect(self._on_page_click)
        self.view.right_clicked.connect(self._on_right_click)
        self.view.selected.connect(self._on_selection)
        self.view.no_text.connect(lambda: self.transport.show_status(
            "Este PDF não contém texto selecionável (precisa de OCR)", True))
        self.view.page_step.connect(self._on_page_step)
        self.view.visible_page_changed.connect(self._on_visible_page_changed)

        # Busca
        self.search_bar.text_changed.connect(self._do_search)
        self.search_bar.navigate.connect(self._search_navigate)
        self.search_bar.closed.connect(self._close_search)

        # Transporte
        self.transport.prev_page.connect(self._prev_page)
        self.transport.prev_chunk.connect(self._prev_chunk)
        self.transport.toggle_play.connect(self._toggle_play)
        self.transport.next_chunk.connect(self._next_chunk)
        self.transport.next_page.connect(self._next_page)
        self.transport.autoscroll_toggled.connect(self._on_autoscroll_toggled)
        self.transport.seek_fraction.connect(self._on_time_seek)
        self.transport.voice_changed.connect(self._on_voice_changed)
        self.transport.speed_changed.connect(self._on_speed_changed)
        self.transport.volume_changed.connect(self._on_volume_changed)

        # Barra superior: sumário, grifos, lido, foco, opções
        tb = self.topbar
        tb.toc_clicked.connect(self._show_toc)
        tb.highlights_clicked.connect(self._show_highlights_panel)
        tb.finished_clicked.connect(self._toggle_finished)
        tb.focus_clicked.connect(self._open_focus_dialog)
        tb.auto_collapse_toggled.connect(self._on_auto_collapse_toggled)
        tb.sync_login_clicked.connect(self._sync_login)
        tb.stats_clicked.connect(self._open_stats_dialog)
        tb.sleep_timer_selected.connect(self._set_sleep_timer)
        tb.backup_requested.connect(self._create_backup)
        tb.restore_requested.connect(self._restore_backup)
        tb.offline_download_requested.connect(self._download_book_offline)
        tb.offline_cancel_requested.connect(self._cancel_offline_download)
        tb.offline_delete_requested.connect(self._delete_book_offline)
        tb.offline_manage_requested.connect(self._manage_offline_books)
        tb.vocab_export_requested.connect(self._export_vocabulary)

        # Sumário e grifos (popups)
        self.toc_popup.page_chosen.connect(self._goto_page_from_toc)
        hp = self.hl_panel
        hp.color_changed.connect(self._on_color_changed)
        hp.clear_clicked.connect(self._clear_book_highlights)
        hp.highlight_activated.connect(self._go_to_highlight)
        hp.filter_changed.connect(self._refresh_highlight_list)
        hp.undo_clicked.connect(self._undo_highlight)
        hp.export_clicked.connect(self._export_highlights)

        # Modo leitura / recolhimento automático
        self.top_handle.activated.connect(
            lambda: self._reveal_dock(self.top_dock, self.top_handle))
        self.transport.reveal_requested.connect(self._reveal_transport)
        self.view.viewport().installEventFilter(self)

    # ──────────────────────────────────────────────────────────────
    # ATALHOS
    # ──────────────────────────────────────────────────────────────

    def _setup_shortcuts(self):
        # Atalhos do leitor ficam desligados na tela de biblioteca (ver
        # _apply_page_shortcuts): lá as setas, o Tab etc. pertencem à grade.
        self._reader_shortcuts: list[QShortcut] = []

        def sc(seq, fn, reader_only=True):
            s = QShortcut(QKeySequence(seq), self, activated=fn)
            if reader_only:
                self._reader_shortcuts.append(s)

        sc("Ctrl+F", self._open_search)
        sc("Ctrl+Z", self._undo_highlight)
        sc("Ctrl+H", self.topbar.mark_button.toggle)
        sc("Ctrl+O", self._open_file, reader_only=False)
        sc("Ctrl+0", self._zoom_reset)
        sc("Ctrl+Shift+F", self._open_focus_dialog)
        sc("Ctrl+L", self._sync_login, reader_only=False)
        sc("Ctrl+B", self._toggle_library, reader_only=False)
        sc("Tab", self._on_tab)
        sc("Esc", self._on_escape, reader_only=False)

        # Setas precisam de ApplicationShortcut para funcionar mesmo quando
        # um widget filho (slider, lista, painel lateral) tem o foco e
        # consumiria o evento antes de chegar ao keyPressEvent da janela.
        def _arrow(fn_normal, fn_ctrl):
            def _handler():
                # Nao interceptar quando um campo de texto tem o foco.
                w = QApplication.focusWidget()
                if isinstance(w, (QLineEdit, QSpinBox)):
                    return
                ctrl = bool(QApplication.keyboardModifiers()
                            & Qt.KeyboardModifier.ControlModifier)
                fn_ctrl() if ctrl else fn_normal()
            return _handler

        for _seq, _fn in (
            ("Right",      _arrow(self._next_chunk, self._next_page)),
            ("Left",       _arrow(self._prev_chunk, self._prev_page)),
            ("Ctrl+Right", _arrow(self._next_page,  self._next_page)),
            ("Ctrl+Left",  _arrow(self._prev_page,  self._prev_page)),
        ):
            _sh = QShortcut(QKeySequence(_seq), self)
            _sh.setContext(Qt.ShortcutContext.ApplicationShortcut)
            _sh.activated.connect(_fn)
            self._reader_shortcuts.append(_sh)

    def keyPressEvent(self, event):
        """Teclas de leitura. Chegam aqui so quando nenhum campo de texto as
        consumiu — entao digitar na busca nao pula frases nem muda o zoom."""
        if self._library_visible():
            super().keyPressEvent(event)
            return
        key = event.key()
        ctrl = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        if key == Qt.Key.Key_Space and not ctrl:
            self._toggle_play()
        elif key in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self.view.zoom_in()
        elif key == Qt.Key.Key_Minus:
            self.view.zoom_out()
        else:
            super().keyPressEvent(event)

    def _on_tab(self):
        """Tab alterna o modo leitura — menos dentro de um campo de texto,
        onde continua sendo navegação entre campos."""
        w = QApplication.focusWidget()
        if isinstance(w, (QLineEdit, QSpinBox)):
            w.focusNextPrevChild(True)
            return
        self._toggle_reading_mode()

    def _on_escape(self):
        if self._library_visible():
            if self.current_path:
                self._show_reader()
        elif self.search_bar.isVisible():
            self._close_search()
        elif self.topbar.mark_button.isChecked():
            self.topbar.mark_button.setChecked(False)

    # ──────────────────────────────────────────────────────────────
    # PREFERÊNCIAS / AJUSTES
    # ──────────────────────────────────────────────────────────────

    def _on_voice_changed(self, name: str):
        self._pref_voice_name = name
        self._voice = VOICES[name]
        prefs.set_value("voice", name)
        self.transport.set_voice(name)
        # O ritmo aprendido era o da voz anterior; recomeça do padrão.
        if self._timeline is not None:
            self._timeline.reset_calibration()

    def _on_speed_changed(self, label: str):
        self._pref_speed_label = label
        self._speed = SPEEDS[label]
        prefs.set_value("speed", label)
        self.transport.set_speed(label)
        # A duração estimada do livro depende da velocidade escolhida.
        if self._timeline is not None:
            self._timeline.speed_pct = self._speed
            self._refresh_timeline()

    def _on_volume_changed(self, volume: float):
        self.player.volume = volume
        self.transport.set_volume(volume)
        self._volume_save.start()

    def _on_color_changed(self, label: str):
        self._pref_highlight_label = label
        self._highlight_color_hex = HIGHLIGHT_COLORS[label]
        prefs.set_value("highlight_color_label", label)
        self.topbar.set_highlight_color(self._highlight_color_hex)
        self.hl_panel.set_color_label(label)

    def _on_reading_color_changed(self, label: str):
        self._pref_reading_hl_label = label
        self._reading_highlight_color_hex = HIGHLIGHT_COLORS[label]
        prefs.set_value("reading_highlight_color_label", label)
        self.appearance_popup.set_color_label(label)
        # Atualiza imediatamente o trecho/palavra já pintados na tela.
        if self._ephemeral_highlights:
            self._ephemeral_highlights = [
                {**r, "color": self._reading_highlight_color_hex}
                for r in self._ephemeral_highlights
            ]
            if self._pref_reading_hl_mode != "palavra":
                self.view.set_chunk_highlights(self._ephemeral_highlights)
        if self._word_highlights:
            self._word_highlights = [
                {**r, "color": self._reading_highlight_color_hex}
                for r in self._word_highlights
            ]
            self.view.set_word_highlights(self._word_highlights)

    def _on_reading_highlight_mode_changed(self, mode: str):
        if mode not in READING_HIGHLIGHT_MODES:
            mode = DEFAULT_READING_HIGHLIGHT_MODE
        self._pref_reading_hl_mode = mode
        prefs.set_value("reading_highlight_mode", mode)
        self.appearance_popup.set_reading_highlight_mode(mode)
        if mode == "palavra":
            self.view.set_chunk_highlights([])
        else:
            self.view.set_chunk_highlights(list(self._ephemeral_highlights))

    def _show_appearance_popup(self):
        self.appearance_popup.set_page_theme(self.view.page_theme)
        self.appearance_popup.set_fit_mode(self.view.fit_mode)
        self.appearance_popup.set_scroll_mode(self.view.scroll_mode)
        self.appearance_popup.set_zoom_text(self.view.zoom)
        self.appearance_popup.set_color_label(self._pref_reading_hl_label)
        self.appearance_popup.set_reading_highlight_mode(self._pref_reading_hl_mode)
        self.appearance_popup.popup_below(self.topbar.appearance_button)

    def _show_highlights_panel(self):
        self.hl_panel.set_color_label(self._pref_highlight_label)
        self._refresh_highlight_list()
        self.hl_panel.popup_below(self.topbar.highlights_button)

    # Ganchos do modo foco (ui/focus_dialog.py): o estado aparece na barra superior.
    def _ui_focus_active(self, active: bool):
        self.topbar.set_focus_active(active)

    def _set_focus_text(self, text: str):
        self.topbar.set_focus_text(text)

    # ──────────────────────────────────────────────────────────────
    # VISUALIZADOR (zoom, modo leitura, página)
    # ──────────────────────────────────────────────────────────────

    def _on_zoom_changed(self, zoom: float):
        self.appearance_popup.set_zoom_text(zoom)
        prefs.set_value(_ZOOM_PREF, zoom)

    def _zoom_reset(self):
        self.view.reset_view()
        self.appearance_popup.set_zoom_text(self.view.zoom)
        prefs.set_value(_ZOOM_PREF, self.view.zoom)

    def _set_fit_mode(self, mode: str):
        if mode not in FIT_MODES:
            mode = DEFAULT_FIT_MODE
        self.view.set_fit_mode(mode)
        prefs.set_value("fit_mode", mode)
        self.appearance_popup.set_fit_mode(mode)
        self._on_zoom_changed(self.view.zoom)

    def _set_scroll_mode(self, mode: str):
        if mode not in SCROLL_MODES:
            mode = DEFAULT_SCROLL_MODE
        self._pref_scroll_mode = mode
        self.view.set_scroll_mode(mode)
        prefs.set_value("scroll_mode", mode)
        self.appearance_popup.set_scroll_mode(mode)
        if self.renderer is not None:
            self._refresh_saved_highlights()
            self._refresh_search_layer()

    def _save_scroll_position(self):
        if self.current_path and self.renderer:
            lib.save_position(self.current_path, self.current_page, self.current_chunk_idx)
            self._sync_push_soon()

    def _on_visible_page_changed(self, page: int):
        """Chamado quando o usuário rola manualmente no modo contínuo."""
        if not self.renderer or not (0 <= page < self.total_pages):
            return
        self.topbar.set_page(page + 1, self.total_pages)
        if self.player.is_paused:
            self.current_page = page
            self.current_chunk_idx = 0
            self._scroll_loop_dirty = True
            self._update_chapter_label()
            self._publish_position()
            self._scroll_save_timer.start()
        self._refresh_saved_highlights()
        self._refresh_search_layer()

    def _set_page_theme(self, theme: str):
        if theme not in PAGE_THEMES:
            theme = DEFAULT_PAGE_THEME
        self.view.set_page_theme(theme)
        prefs.set_value("page_theme", theme)
        self.appearance_popup.set_page_theme(theme)

    def _toggle_fit(self):
        cur = self.view.fit_mode if self.view.fit_mode in FIT_MODES else DEFAULT_FIT_MODE
        self._set_fit_mode(FIT_MODES[(FIT_MODES.index(cur) + 1) % len(FIT_MODES)])

    def _toggle_page_theme(self):
        cur = self.view.page_theme if self.view.page_theme in PAGE_THEMES else DEFAULT_PAGE_THEME
        self._set_page_theme(PAGE_THEMES[(PAGE_THEMES.index(cur) + 1) % len(PAGE_THEMES)])

    def _toggle_reading_mode(self):
        """Esconde/mostra os painéis laterais — a página ganha toda a largura."""
        self._reading_mode = not self._reading_mode
        prefs.set_value("reading_mode", self._reading_mode)
        self._apply_reading_mode(animate=True)

    def _apply_reading_mode(self, animate: bool = False):
        """Alterna entre leitura focada (barras recolhidas) e normal."""
        self._collapse_timer.stop()
        if self._reading_mode:
            self.top_dock.set_open(False, animate)
            self.top_handle.show()
            self.transport.set_compact(True, animate)
        else:
            self.top_dock.set_open(True, animate)
            self.top_handle.hide()
            self.transport.set_compact(False, animate)
        self.topbar.set_reading_active(self._reading_mode)

    # ──────────────────────────────────────────────────────────────
    # RECOLHIMENTO AUTOMÁTICO (barra de reprodução compacta ao ler)
    # ──────────────────────────────────────────────────────────────

    def _auto_collapse_allowed(self) -> bool:
        return (self._pref_auto_collapse
                and self.renderer is not None and not self._library_visible())

    def _schedule_auto_collapse(self):
        """Agenda o recolhimento. Reiniciar o timer é barato e idempotente."""
        if self._auto_collapse_allowed():
            self._collapse_timer.start()

    @staticmethod
    def _cursor_over(widget) -> bool:
        return widget.rect().contains(widget.mapFromGlobal(QCursor.pos()))

    def _auto_collapse_now(self):
        if not self._auto_collapse_allowed() or not self.isActiveWindow():
            return
        # Menu aberto ou botão pressionado (arrastando slider/seleção): tenta depois.
        if (QApplication.activePopupWidget() is not None
                or QApplication.mouseButtons() != Qt.MouseButton.NoButton):
            self._collapse_timer.start()
            return
        if self._pref_auto_collapse and not self._cursor_over(self.transport):
            self.transport.set_compact(True)

    def _reveal_dock(self, dock: SideDock, handle: EdgeHandle):
        """Reabre a barra superior recolhida (mouse na borda)."""
        self._collapse_timer.stop()
        handle.hide()
        dock.set_open(True)

    def _reveal_transport(self):
        """Mouse parou sobre a barra de baixo compacta: volta ao tamanho cheio."""
        self._collapse_timer.stop()
        self.transport.set_compact(False)

    def _auto_expand(self):
        """Devolve as barras (sem livro aberto, ou ao desligar a opção)."""
        self._collapse_timer.stop()
        self.transport.set_compact(False)
        self.top_handle.hide()
        self.top_dock.set_open(True)

    def _on_auto_collapse_toggled(self, on: bool):
        self._pref_auto_collapse = on
        prefs.set_value("auto_collapse", on)
        if on:
            self._schedule_auto_collapse()
        else:
            self._auto_expand()

    def _on_drag_scroll_toggled(self, on: bool):
        self._pref_drag_scroll = bool(on)
        self.view.set_drag_scroll(self._pref_drag_scroll)
        prefs.set_value("drag_scroll", self._pref_drag_scroll)

    def eventFilter(self, obj, event):
        # Mouse entrou no PDF → conta o tempo para recolher; saiu → cancela.
        if obj is self.view.viewport():
            t = event.type()
            if t == QEvent.Type.Enter:
                self._schedule_auto_collapse()
            elif t == QEvent.Type.Leave:
                self._collapse_timer.stop()
        return super().eventFilter(obj, event)

    def _show_page(self, n: int):
        """Mostra a página n (thread da UI). Chamado pelo loop de leitura via
        sig_show_page e ignorado se a leitura já passou para outra página."""
        if not self.renderer or not (0 <= n < self.total_pages) or n != self.current_page:
            return
        self._scroll_loop_dirty = False
        self._ephemeral_highlights = []
        self._word_highlights = []
        if self.current_path:
            lib.save_position(self.current_path, n, self.current_chunk_idx)
            self._sync_push_soon()
        self.topbar.set_page(n + 1, self.total_pages)
        self._update_chapter_label()
        focus_y, self._pending_focus_y = self._pending_focus_y, None
        self.view.show_page(self.renderer, n, focus_y)
        self.view.set_chunk_highlights([])
        self.view.set_word_highlights([])
        self._refresh_saved_highlights()
        self._refresh_search_layer()

    # ──────────────────────────────────────────────────────────────
    # CRONÔMETRO
    # ──────────────────────────────────────────────────────────────

    def _tick_timer(self):
        if self._timer_running:
            now = time.time()
            self._session_secs += now - self._last_tick
            self._last_tick = now
        if self._sleep_end_time is not None:
            rem_min = max(1, int((self._sleep_end_time - time.time() + 59) // 60))
            self.topbar.set_sleep_remaining(rem_min)
        m, s = divmod(int(self._session_secs), 60)
        h, m = divmod(m, 60)
        self.transport.set_session_text(f"sessão  {h:02d}:{m:02d}:{s:02d}")
        self._refresh_timeline()

    def _open_stats_dialog(self):
        StatsDialog(self).exec()

    def _export_vocabulary(self):
        entries = vocab.all_entries()
        if not entries:
            QMessageBox.information(
                self, "Vocabulário vazio",
                "Nenhuma palavra salva ainda.\n\n"
                "Traduza uma palavra ou trecho e clique em \"Salvar\" para montar sua lista.")
            return
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M")
        dest, _ = QFileDialog.getSaveFileName(
            self, "Exportar vocabulário para Anki", f"lercomigo_anki_{stamp}.tsv",
            "Anki TSV (*.tsv);;CSV (*.csv);;Todos os arquivos (*.*)")
        if not dest:
            return
        delim = ";" if dest.lower().endswith(".csv") else "\t"
        try:
            count = vocab.export_anki_csv(dest, delimiter=delim)
        except Exception as e:
            QMessageBox.critical(self, "Erro ao exportar", f"Não foi possível exportar:\n{e}")
            return
        QMessageBox.information(
            self, "Vocabulário exportado",
            f"{count} cartão(ões) exportado(s) para:\n{dest}\n\n"
            "No Anki, use Arquivo → Importar.")

    def _download_book_offline(self):
        if getattr(self, "_offline_cancel", None) is not None:
            self.transport.show_status("Já existe um download offline em andamento.", False)
            return
        if not self.renderer or not self.current_path:
            QMessageBox.information(
                self, "Nenhum livro aberto",
                "Abra um livro primeiro para baixar o áudio dele para uso offline.")
            return
        chunks = collect_book_chunks(self.renderer)
        if not chunks:
            QMessageBox.information(
                self, "Sem texto",
                "Este livro não possui texto selecionável para gerar áudio.")
            return
        if not ask_yes_no(
            self, "Baixar áudio offline",
            f"Gerar e salvar {len(chunks)} trecho(s) de áudio em disco em segundo plano?\n\n"
            f"Voz: {self._pref_voice_name}\n"
            f"Velocidade: {self._pref_speed_label}\n\n"
            "Você pode continuar lendo normalmente enquanto o download acontece. "
            "Para cancelar, abra o menu ⋯ → Cancelar download offline."):
            return

        cancel_event = threading.Event()
        self._offline_cancel = cancel_event
        self.topbar.set_offline_downloading(True)
        self.transport.show_status(f"⬇ Baixando offline em segundo plano: 0/{len(chunks)}", False)

        voice = self._voice
        speed = self._speed
        book_path = self.current_path
        book_name = os.path.basename(book_path)

        def _worker():
            done, total, failed = download_book_audio(
                chunks,
                voice,
                speed,
                cancel_event=cancel_event,
                on_progress=lambda d, t, f: self.sig_offline_progress.emit(d, t, f) if self._alive else None,
                book_path=book_path,
                book_name=book_name,
            )
            if self._alive:
                self.sig_offline_done.emit(done, total, failed, cancel_event.is_set())

        threading.Thread(target=_worker, daemon=True).start()

    def _cancel_offline_download(self):
        cancel = getattr(self, "_offline_cancel", None)
        if cancel is not None:
            cancel.set()
            self.transport.show_status("Cancelando download offline…", False)

    def _on_offline_progress(self, done: int, total: int, failed: int):
        extra = f" · {failed} falha(s)" if failed else ""
        self.transport.show_status(f"⬇ Offline: {done}/{total}{extra}", False)

    def _on_offline_done(self, done: int, total: int, failed: int, cancelled: bool):
        self._offline_cancel = None
        self.topbar.set_offline_downloading(False)
        self._sync_offline_indicator()
        if cancelled:
            self.transport.show_status(
                f"Download offline cancelado ({done}/{total} salvos — pode retomar depois).", False)
        elif failed:
            self.transport.show_status(
                f"⚠ Offline concluído com falhas: {done - failed}/{total} salvos ({failed} falhas).", True)
        else:
            self.transport.show_status(
                f"✓ Livro pronto para uso offline ({total} trecho(s) salvos).", False)

    def _sync_offline_indicator(self):
        has_book = bool(self.current_path) and has_offline_book(self.current_path)
        self.topbar.set_offline_has_book(has_book)

    def _delete_book_offline(self):
        if not self.current_path or not has_offline_book(self.current_path):
            self._sync_offline_indicator()
            return
        name = os.path.basename(self.current_path)
        if not ask_yes_no(
            self,
            "Excluir áudio offline",
            f'Excluir o áudio offline de "{name}"?\n\nO arquivo PDF e o progresso não serão apagados.',
        ):
            return
        removed, freed = delete_book_offline_audio(self.current_path)
        self._sync_offline_indicator()
        self.transport.show_status(
            f"Áudio offline removido ({removed} trecho(s) · {format_size_mb(freed)} liberados).",
            False,
        )

    def _manage_offline_books(self):
        dlg = OfflineBooksDialog(self, on_changed=self._sync_offline_indicator)
        dlg.exec()
        self._sync_offline_indicator()

    def _create_backup(self):
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M")
        dest, _ = QFileDialog.getSaveFileName(
            self, "Fazer backup dos dados", f"lercomigo_backup_{stamp}.zip",
            "Arquivo ZIP (*.zip)")
        if not dest:
            return
        try:
            included = backup.create_backup(dest)
        except Exception as e:
            QMessageBox.critical(self, "Erro no backup", f"Não foi possível criar o backup:\n{e}")
            return
        QMessageBox.information(
            self, "Backup criado",
            f"Backup salvo com {len(included)} arquivo(s):\n{', '.join(included) or 'nenhum'}"
            f"\n\n{dest}")

    def _restore_backup(self):
        src, _ = QFileDialog.getOpenFileName(
            self, "Restaurar backup", "", "Arquivo ZIP (*.zip)")
        if not src:
            return
        if not ask_yes_no(
            self, "Restaurar backup",
            "Isto substituirá biblioteca, grifos, histórico e preferências locais.\n\n"
            "Continuar?"):
            return
        # Fecha o livro ANTES de restaurar: assim a sessão/posição atual é
        # salva sobre os dados antigos, e nada do livro aberto é gravado
        # por cima do backup depois.
        if self.current_path:
            self._close_current_book()
        try:
            restored = backup.restore_backup(src)
        except Exception as e:
            QMessageBox.critical(self, "Erro ao restaurar", f"Backup inválido ou corrompido:\n{e}")
            return
        self._refresh_lib()
        self._show_library()
        QMessageBox.information(
            self, "Backup restaurado",
            f"{len(restored)} arquivo(s) restaurado(s).\n\n"
            "Biblioteca, grifos e histórico já foram recarregados. Voz, zoom e "
            "outras preferências passam a valer na próxima abertura do app.")

    def _set_sleep_timer(self, minutes: int):
        if minutes <= 0:
            self._sleep_timer.stop()
            self._sleep_end_time = None
            self.topbar.set_sleep_remaining(0)
            self.transport.show_status("Temporizador de sono desligado.", False)
            return
        self._sleep_end_time = time.time() + minutes * 60
        self._sleep_timer.start(minutes * 60 * 1000)
        self.topbar.set_sleep_remaining(minutes)
        self.transport.show_status(f"Temporizador de sono: pausa em {minutes} min.", False)

    def _on_sleep_timeout(self):
        self._sleep_end_time = None
        self.topbar.set_sleep_remaining(0)
        if not self.player.is_paused:
            self._toggle_play()
        self.transport.show_status("Temporizador de sono concluído — leitura pausada.", False)

    # ──────────────────────────────────────────────────────────────
    # BIBLIOTECA
    # ──────────────────────────────────────────────────────────────

    def _refresh_lib(self):
        self.library_view.set_books(entries_from_library(lib.all_books()))
        title = (os.path.splitext(os.path.basename(self.current_path))[0]
                 if self.current_path else None)
        self.library_view.set_current_book(title)

    def _library_visible(self) -> bool:
        return self.stack.currentWidget() is self.library_view

    def _show_library(self):
        """Abre a tela de biblioteca. A leitura em andamento continua; use
        "Continuar" (ou Esc / Ctrl+B) para voltar ao livro aberto."""
        if self._focus_active:
            self._focus_blocked_feedback()
            return
        self._collapse_timer.stop()
        self._refresh_lib()
        self.stack.setCurrentWidget(self.library_view)
        self._apply_page_shortcuts()
        self.library_view.setFocus()

    def _show_reader(self):
        self.stack.setCurrentIndex(0)
        self._apply_page_shortcuts()

    def _toggle_library(self):
        if self._library_visible():
            if self.current_path:
                self._show_reader()
        else:
            self._show_library()

    def _apply_page_shortcuts(self):
        in_reader = not self._library_visible()
        for s in self._reader_shortcuts:
            s.setEnabled(in_reader)

    def _on_library_pick(self, path: str):
        if path == self.current_path and self.renderer is not None:
            self._show_reader()         # já está aberto: só volta a ele
            return
        self._load_book(path)

    def _on_files_dropped(self, paths: list):
        for p in paths:
            lib.add(p)
        self._refresh_lib()

    def _on_shelf_changed(self, path: str, shelf: str):
        lib.set_shelf(path, shelf)
        self._refresh_lib()

    def _on_lib_changed(self):
        self._update_finished_btn()
        self._refresh_lib()
        self._sync_push_soon()

    def _remove_book(self, path: str):
        name = os.path.basename(path)
        has_off = has_offline_book(path)
        extra = "\nO áudio offline baixado para este livro também será excluído." if has_off else ""
        if not ask_yes_no(self, "Remover livro",
                          f'Remover "{name}" da biblioteca?\n\nO arquivo PDF não será apagado.{extra}'):
            return
        if self.current_path == path:
            self._close_current_book()
        if has_off:
            delete_book_offline_audio(path)
        lib.remove(path)
        highlights.clear_book(path)
        self._refresh_lib()

    def _close_current_book(self):
        """Para tudo e deixa a tela sem livro."""
        self._save_session()
        self._reset_session_timer()
        self._stop_read_loop()
        cancel = getattr(self, "_offline_cancel", None)
        if cancel is not None:
            cancel.set()
        self.player.pause()
        self.player.stop()
        self._timer_running = False
        self.transport.set_playing(False)
        if self.renderer:
            self.renderer.close()
            self.renderer = None
        self._auto_expand()     # sem livro, não há o que focar
        self.current_path = None
        self._timeline = None
        self._reading_pos = None
        self._anchor_seconds = 0.0
        self._ephemeral_highlights = []
        self._word_highlights = []
        self._search_gen += 1
        self._search_results = []
        self._search_idx = -1
        self.search_bar.hide()
        self.search_bar.set_count("")
        self.transport.set_seek_enabled(False)
        self.transport.reset_timeline()
        self.topbar.set_title("Nenhum livro aberto")
        self.topbar.clear_page()
        self.topbar.set_book_open(False)
        self.topbar.set_offline_has_book(False)
        self.topbar.set_finished(False)
        self._load_toc()
        self.view.clear()
        self._refresh_highlight_list()

    def _open_file(self):
        if self._focus_active:
            self._focus_blocked_feedback()
            return
        path, _ = QFileDialog.getOpenFileName(self, "Abrir livro", "", SUPPORTED_FILE_FILTER)
        if not path:
            return
        lib.add(path)
        self._load_book(path)
        self._refresh_lib()

    def _load_book(self, path: str):
        """
        Troca de livro. Abrir um PDF pode ser lento em livros grandes (varre
        todas as páginas para detectar cabeçalho/rodapé), então roda numa
        thread de fundo e nunca trava a UI. `current_path` nunca aponta para
        um livro que falhou ao abrir.
        """
        if self._focus_active and path != self.current_path:
            self._focus_blocked_feedback()
            return
        self._close_current_book()
        self._show_reader()
        self._open_token += 1
        name = os.path.basename(path)
        self.topbar.set_title(f"Abrindo {name[:50] + '…' if len(name) > 50 else name}…")
        threading.Thread(
            target=self._open_book_bg, args=(path, self._open_token), daemon=True,
        ).start()

    def _open_book_bg(self, path: str, token: int):
        try:
            renderer = PDFRenderer(path)
        except PDFOpenError as e:
            log.warning("Não foi possível abrir %r: %s", path, e)
            if self._alive:
                self.sig_book_failed.emit(path, str(e), token)
            return
        except Exception as e:
            log.error("Erro inesperado ao abrir %r: %s", path, e)
            if self._alive:
                self.sig_book_failed.emit(path, str(e), token)
            return
        if self._alive:
            self.sig_book_opened.emit(path, renderer, token)
        else:
            renderer.close()

    def _on_book_open_failed(self, path: str, error_msg: str, token: int):
        if token != self._open_token:
            return
        self.topbar.set_title("Nenhum livro aberto")
        QMessageBox.critical(
            self, "Não foi possível abrir o PDF",
            f'Não foi possível abrir "{os.path.basename(path)}".\n\n{error_msg}')
        self._show_library()

    def _on_book_opened(self, path: str, renderer: PDFRenderer, token: int):
        if token != self._open_token or not self._alive:
            renderer.close()    # o usuário já abriu outro livro nesse meio tempo
            return
        self.current_path = path
        self.renderer = renderer
        self.total_pages = renderer.total

        meta = lib.get(path)
        self.current_page = min(meta.get("last_page", 0), max(0, self.total_pages - 1))
        self.current_chunk_idx = meta.get("last_chunk_idx", 0)
        self._word_cursor_page = None
        self._follow_suppressed = False
        self._pending_focus_y = None
        self._reset_session_timer()
        lib.save_total(path, self.total_pages)
        self._sync_pull_on_open(path)

        # Linha do tempo do audiolivro (page_lengths vem de graça da varredura
        # que o PDFRenderer já faz ao abrir o arquivo).
        self._timeline = BookTimeline(renderer.page_lengths, speed_pct=self._speed)
        self._reading_pos = None
        self._publish_position()
        self.transport.set_seek_enabled(self._timeline.total_chars > 0)

        name = os.path.basename(path)
        self.topbar.set_title(name[:50] + "…" if len(name) > 50 else name)
        self.topbar.set_page_range(self.total_pages)
        self.topbar.set_book_open(True)
        self._load_toc()
        self._sync_offline_indicator()
        self._update_finished_btn()

        self._migrate_highlights()
        self._show_page(self.current_page)
        self.transport.set_playing(False)
        self._start_read_loop()

    def _toggle_finished(self):
        if not self.current_path:
            return
        lib.mark_finished(self.current_path, not lib.is_finished(self.current_path))
        self._update_finished_btn()
        self._refresh_lib()
        self._sync_push_soon()

    def _update_finished_btn(self):
        if self.current_path:
            self.topbar.set_finished(lib.is_finished(self.current_path))

    # ──────────────────────────────────────────────────────────────
    # PERSISTÊNCIA / ENCERRAMENTO
    # ──────────────────────────────────────────────────────────────

    def _reset_session_timer(self):
        """Zera o cronômetro e inicia uma nova sessão de histórico para o próximo livro."""
        self._session_start = datetime.datetime.now().strftime("%d/%m/%Y %H:%M")
        self._session_secs = 0.0
        self._session_saved_secs = 0.0
        self._session_entry_idx = None
        self._timer_running = False
        self._last_tick = 0.0

    def _save_session(self):
        if self._timer_running:
            now = time.time()
            self._session_secs += max(0.0, now - self._last_tick)
            self._last_tick = now

        if self.current_path:
            with self._state_lock:
                chunk = self.current_chunk_idx
            lib.save_position(self.current_path, self.current_page, chunk)

        if self._session_secs < 1 or not self.current_path:
            return
        if (
            self._session_entry_idx is not None
            and abs(self._session_secs - self._session_saved_secs) < 0.01
        ):
            return
        m, s = divmod(int(self._session_secs), 60)
        h, m = divmod(m, 60)
        dur = f"{h:02d}h {m:02d}m {s:02d}s"
        book_name = os.path.basename(self.current_path)
        if self._session_entry_idx is not None and hist.update_session(
            self._session_entry_idx, self._session_start, dur, self._session_secs, book_name
        ):
            self._session_saved_secs = self._session_secs
        else:
            self._session_entry_idx = hist.add_session(
                self._session_start, dur, self._session_secs, book_name
            )
            self._session_saved_secs = self._session_secs

    def _restore_geometry(self):
        self.resize(1300, 820)
        try:
            if self._geo_file.exists():
                raw = self._geo_file.read_text().strip()
                # Formato novo: "qt:<hex>". O arquivo da versão Tk guardava
                # "LxA+X+Y" — nesse caso só se usa o tamanho padrão.
                if raw.startswith("qt:"):
                    self.restoreGeometry(QByteArray.fromHex(raw[3:].encode("ascii")))
        except Exception as e:
            log.debug("Geometria não restaurada: %s", e)

    def closeEvent(self, event):
        if self._focus_active:
            if not ask_yes_no(
                self, "Modo Foco ativo",
                f"O modo foco ainda tem {self._focus_remaining() // 60}min "
                f"{self._focus_remaining() % 60:02d}s restante.\n\n"
                "Deseja sair mesmo assim?"):
                event.ignore()
                return
        self._alive = False
        cancel = getattr(self, "_offline_cancel", None)
        if cancel is not None:
            cancel.set()
        self._stop_read_loop()
        self._save_session()
        self._sync_final_push()
        highlights.save_to_disk()
        self.player.quit()
        if self.renderer:
            self.renderer.close()
        try:
            self._geo_file.write_text("qt:" + bytes(self.saveGeometry().toHex()).decode("ascii"))
        except Exception:
            pass
        event.accept()


__all__ = ["App"]
