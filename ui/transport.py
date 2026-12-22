"""
ui/transport.py — barra de reprodução: uma única faixa horizontal, como nos
players de desktop (foobar2000, VLC, Spotify).

    [⏮ ‹ ▶ › ⏭]  03:10 ━━━━●━━━━━ ~2:04:09   [1× ▾] [Voz ▾] 🔊━●  [⇩]

Esquerda: transporte. Centro: linha do tempo do audiolivro. Direita: velocidade,
voz, volume e auto-scroll. No modo compacto (leitura) a direita some e os
botões encolhem — sobram só o play e a linha do tempo.
"""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QSize, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from config import SPEEDS, VOICES, C
from ui.icons import icon
from ui.theme import mono_font
from ui.widgets import ClickSlider, MenuButton

SEEK_RESOLUTION = 10_000
_QWIDGETSIZE_MAX = 16777215

# Cheio → compacto: margem vertical e espaçamento entre os blocos.
_MARGIN_V = (8, 4)
_SPACING = (12, 8)
_COMPACT_MS = 180
_HOVER_EXPAND_MS = 350


def _icon_button(ic: str, size: int, tip: str, name: str = "tbtn",
                 color: str | None = None, icon_px: int = 16) -> QPushButton:
    b = QPushButton()
    b.setObjectName(name)
    b.setFixedSize(size, size)
    b.setIcon(icon(ic, color or C["text_soft"]))
    b.setIconSize(QSize(icon_px, icon_px))
    b.setToolTip(tip)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    return b


class TransportBar(QFrame):
    prev_page = Signal()
    prev_chunk = Signal()
    toggle_play = Signal()
    next_chunk = Signal()
    next_page = Signal()
    autoscroll_toggled = Signal(bool)
    seek_fraction = Signal(float)
    voice_changed = Signal(str)
    speed_changed = Signal(str)
    volume_changed = Signal(float)      # 0.0–1.0
    reveal_requested = Signal()         # mouse ficou sobre a barra compacta

    def __init__(self, autoscroll: bool, voice: str, speed: str, volume: float,
                 parent=None):
        super().__init__(parent)
        self.setObjectName("transport")
        self.setStyleSheet(
            f"QFrame#transport {{ background: {C['canvas_bg']}; border-top: none; }}"
            f"QFrame#transportPill {{ background: {C['panel_alt2']};"
            f" border: 1px solid {C['border_soft']}; border-radius: 14px; }}"
        )
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 4, 16, 10)
        outer.setSpacing(4)

        # Aviso transitório (falha de TTS/rede, bloqueio do foco) — some sozinho.
        self._status = QLabel("")
        self._status.setObjectName("status")
        self._status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status.setVisible(False)
        outer.addWidget(self._status)
        self._status_timer = QTimer(self)
        self._status_timer.setSingleShot(True)
        self._status_timer.timeout.connect(lambda: self._status.setVisible(False))

        # Pílula centralizada (estilo Spotify/Speechify/Edge)
        pill_wrap = QHBoxLayout()
        pill_wrap.setContentsMargins(0, 0, 0, 0)
        pill_wrap.addStretch(1)
        pill = QFrame()
        pill.setObjectName("transportPill")
        pill.setMaximumWidth(960)
        pill.setMinimumWidth(520)
        row = QHBoxLayout(pill)
        row.setContentsMargins(14, _MARGIN_V[0], 14, _MARGIN_V[0])
        row.setSpacing(_SPACING[0])
        pill_wrap.addWidget(pill, 10)
        pill_wrap.addStretch(1)
        outer.addLayout(pill_wrap)
        self._row = row

        # ── Transporte ───────────────────────────────────
        btns = QHBoxLayout()
        btns.setSpacing(4)
        b_prev_page = _icon_button("skip_back", 28, "Página anterior  (Ctrl+←)")
        b_prev_chunk = _icon_button("chev_left", 26, "Frase anterior  (←)", icon_px=14)
        self._play = _icon_button("play", 38, "Reproduzir / pausar  (Espaço)",
                                  name="play", color=C["on_accent"], icon_px=18)
        self._play.setStyleSheet("border-radius: 19px;")
        b_next_chunk = _icon_button("chev_right", 26, "Próxima frase  (→)", icon_px=14)
        b_next_page = _icon_button("skip_fwd", 28, "Próxima página  (Ctrl+→)")
        b_prev_page.clicked.connect(self.prev_page)
        b_prev_chunk.clicked.connect(self.prev_chunk)
        self._play.clicked.connect(self.toggle_play)
        b_next_chunk.clicked.connect(self.next_chunk)
        b_next_page.clicked.connect(self.next_page)
        for w in (b_prev_page, b_prev_chunk, self._play, b_next_chunk, b_next_page):
            btns.addWidget(w, 0, Qt.AlignmentFlag.AlignVCenter)
        # (botão, lado cheio, lado compacto, ícone cheio, ícone compacto)
        self._sized_btns = [
            (b_prev_page, 28, 24, 16, 14),
            (b_prev_chunk, 26, 22, 14, 12),
            (self._play, 38, 30, 18, 15),
            (b_next_chunk, 26, 22, 14, 12),
            (b_next_page, 28, 24, 16, 14),
        ]
        row.addLayout(btns)

        # ── Linha do tempo: posição · barra · duração estimada ──────
        self._pos = QLabel("--:--")
        self._pos.setObjectName("timeCurrent")
        self._pos.setFont(mono_font(10, True))
        self._pos.setFixedWidth(58)
        self._pos.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._seek = ClickSlider()
        self._seek.setRange(0, SEEK_RESOLUTION)
        self._seek.setEnabled(False)
        self._seek.setMinimumWidth(60)
        self._seek.committed.connect(lambda v: self.seek_fraction.emit(v / SEEK_RESOLUTION))
        self._total = QLabel("--:--")
        self._total.setObjectName("timeLabel")
        self._total.setFont(mono_font(10, True))
        self._total.setFixedWidth(66)
        row.addWidget(self._pos)
        row.addWidget(self._seek, 1)
        row.addWidget(self._total)

        # ── Opções: velocidade · voz · volume · auto-scroll ─────────
        self._opts = QWidget()
        opts = QHBoxLayout(self._opts)
        opts.setContentsMargins(0, 0, 0, 0)
        opts.setSpacing(8)

        self._speed_names = list(SPEEDS.keys())
        self._speed_btn = MenuButton(self._speed_names)
        self._speed_btn.setFixedWidth(62)
        self._speed_btn.setToolTip("Velocidade de leitura")
        self._speed_btn.set_index(self._speed_names.index(speed))
        self._speed_btn.changed.connect(
            lambda i: self.speed_changed.emit(self._speed_names[i]))
        opts.addWidget(self._speed_btn)

        self._voice_names = list(VOICES.keys())
        self._voice_btn = MenuButton(self._voice_names)
        self._voice_btn.setFixedWidth(132)
        self._voice_btn.setToolTip("Voz")
        self._voice_btn.set_index(self._voice_names.index(voice))
        self._voice_btn.changed.connect(
            lambda i: self.voice_changed.emit(self._voice_names[i]))
        opts.addWidget(self._voice_btn)

        vol_icon = QLabel()
        vol_icon.setPixmap(icon("volume", C["text_dim"]).pixmap(QSize(14, 14)))
        opts.addWidget(vol_icon)
        self._vol = QSlider(Qt.Orientation.Horizontal)
        self._vol.setRange(0, 100)
        self._vol.setValue(int(round(volume * 100)))
        self._vol.setFixedWidth(64)
        self._vol.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._vol.setCursor(Qt.CursorShape.PointingHandCursor)
        self._vol.setToolTip(f"Volume  {self._vol.value()}%")
        self._vol.valueChanged.connect(self._on_volume)
        opts.addWidget(self._vol)

        self._autoscroll = _icon_button("chevs_down", 28,
                                        "Auto-scroll: rola a página acompanhando a voz")
        self._autoscroll.setCheckable(True)
        self._autoscroll.setChecked(autoscroll)
        self._autoscroll.toggled.connect(self._on_autoscroll)
        self._sync_autoscroll_icon(autoscroll)
        opts.addWidget(self._autoscroll)
        row.addWidget(self._opts)
        self._session_text = "sessão  00:00:00"
        self._pos.setToolTip(self._session_text)

        # Compacto: t = 0 (cheio) … 1 (compacto), animado.
        self._compact = False
        self._t = 0.0
        self._opts_full = 0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(_COMPACT_MS)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(lambda v: self._apply_compactness(float(v)))
        self._hover_timer = QTimer(self)
        self._hover_timer.setSingleShot(True)
        self._hover_timer.setInterval(_HOVER_EXPAND_MS)
        self._hover_timer.timeout.connect(self._on_hover_timeout)

    # — internos ——————————————————————————————————————————
    def _on_volume(self, v: int):
        self._vol.setToolTip(f"Volume  {v}%")
        self.volume_changed.emit(v / 100.0)

    def _on_autoscroll(self, on: bool):
        self._sync_autoscroll_icon(on)
        self.autoscroll_toggled.emit(on)

    def _sync_autoscroll_icon(self, on: bool):
        self._autoscroll.setIcon(icon("chevs_down", C["accent_text"] if on else C["text_soft"]))

    # — modo compacto ————————————————————————————————————
    def is_compact(self) -> bool:
        return self._compact

    def set_compact(self, compact: bool, animate: bool = True):
        """Compacto: botões menores, margens menores e sem as opções da
        direita. Play, frase/página e a linha do tempo continuam à mão."""
        running = self._anim.state() == QVariantAnimation.State.Running
        if compact == self._compact and not running:
            return
        self._compact = compact
        self._anim.stop()
        if compact and self._t == 0.0:
            self._opts_full = self._opts.sizeHint().width()   # mede o cheio
        target = 1.0 if compact else 0.0
        if not animate:
            self._apply_compactness(target)
            return
        self._anim.setStartValue(self._t)
        self._anim.setEndValue(target)
        self._anim.start()

    def _apply_compactness(self, t: float):
        self._t = t

        def lerp(pair: tuple[int, int]) -> int:
            return int(round(pair[0] + (pair[1] - pair[0]) * t))

        m = lerp(_MARGIN_V)
        self._row.setContentsMargins(14, m, 14, m)
        self._row.setSpacing(lerp(_SPACING))
        for btn, full, small, ic_full, ic_small in self._sized_btns:
            side = lerp((full, small))
            btn.setFixedSize(side, side)
            if btn is self._play:
                btn.setStyleSheet(f"border-radius: {side / 2:.1f}px;")
            ic = lerp((ic_full, ic_small))
            btn.setIconSize(QSize(ic, ic))
        if t <= 0.0:
            self._opts.setMaximumWidth(_QWIDGETSIZE_MAX)
            self._opts.setVisible(True)
        elif t >= 1.0:
            self._opts.setVisible(False)
        else:
            self._opts.setVisible(True)
            self._opts.setMaximumWidth(int(self._opts_full * (1.0 - t)))

    def enterEvent(self, event):
        if self._compact:
            self._hover_timer.start()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover_timer.stop()
        super().leaveEvent(event)

    def _on_hover_timeout(self):
        if self._compact:
            self.reveal_requested.emit()

    # — API ——————————————————————————————————————————————
    def set_playing(self, playing: bool):
        self._play.setIcon(icon("pause" if playing else "play", C["on_accent"]))

    def set_timeline(self, pos_text: str, total_text: str, fraction: float):
        self._pos.setText(pos_text)
        self._total.setText(total_text)
        if not self._seek.isSliderDown():
            self._seek.blockSignals(True)
            self._seek.setValue(int(max(0.0, min(1.0, fraction)) * SEEK_RESOLUTION))
            self._seek.blockSignals(False)

    def reset_timeline(self):
        self._pos.setText("--:--")
        self._total.setText("--:--")
        self._seek.blockSignals(True)
        self._seek.setValue(0)
        self._seek.blockSignals(False)

    def set_seek_enabled(self, enabled: bool):
        self._seek.setEnabled(enabled)

    def set_autoscroll(self, on: bool):
        self._autoscroll.blockSignals(True)
        self._autoscroll.setChecked(on)
        self._autoscroll.blockSignals(False)
        self._sync_autoscroll_icon(on)

    def set_voice(self, name: str):
        if name in self._voice_names:
            self._voice_btn.set_index(self._voice_names.index(name))

    def set_speed(self, name: str):
        if name in self._speed_names:
            self._speed_btn.set_index(self._speed_names.index(name))

    def set_volume(self, volume: float):
        value = int(round(max(0.0, min(1.0, volume)) * 100))
        self._vol.blockSignals(True)
        self._vol.setValue(value)
        self._vol.blockSignals(False)
        self._vol.setToolTip(f"Volume  {value}%")

    def set_chapters(self, markers: list[tuple[float, str]]):
        """Define marcadores de capítulo (fração 0..1, título) na timeline."""
        self._seek.set_markers(markers)

    def set_session_text(self, text: str):
        self._session_text = text
        self._pos.setToolTip(text)

    def show_status(self, text: str, error: bool = False, ms: int = 4000):
        color = C["red_hot"] if error else C["text_dim"]
        self._status.setStyleSheet(f"color: {color};")
        self._status.setText(text)
        self._status.setVisible(True)
        self._status_timer.start(ms)
