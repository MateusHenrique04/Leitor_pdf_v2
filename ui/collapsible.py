"""
ui/collapsible.py — barras que recolhem para dar foco ao PDF.

SideDock   envolve uma barra (Sidebar, RightPanel, TopBar) e anima a largura
           (esquerda/direita) ou a altura (topo) entre "aberta" e 0. A barra de
           dentro não muda: ela só é deslocada e cortada, então desliza em vez
           de ser espremida.
EdgeHandle faixa fina que fica na borda enquanto a barra está recolhida.
           Passar o mouse (ou clicar) pede para reabrir.
"""
from __future__ import annotations

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QRectF,
    QSize,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QSizePolicy, QWidget

from config import C

ANIM_MS = 180
_QWIDGETSIZE_MAX = 16777215


class SideDock(QWidget):
    """Contêiner de tamanho animado para uma barra.

    side = "left" | "right"  → anima a largura (a barra declara setFixedWidth)
    side = "top"             → anima a altura  (usa o sizeHint da barra)
    """

    def __init__(self, inner: QWidget, side: str, parent=None):
        super().__init__(parent)
        assert side in ("left", "right", "top")
        self._side = side
        self._vertical = side == "top"
        self._inner = inner
        inner.setParent(self)
        self._open = True

        if self._vertical:
            # Aberta, a altura vem do sizeHint (acompanha a barra de dentro).
            self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
            # Se a barra de dentro mudar de altura (menu + toolbar montados
            # depois do estilo), o dock precisa recalcular o sizeHint.
            inner.installEventFilter(self)
        else:
            self.setFixedWidth(self._natural())

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(ANIM_MS)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_anim_value)
        self._anim.finished.connect(self._on_anim_finished)

    # — tamanho natural (aberta) ——————————————————————————
    def _natural(self) -> int:
        if self._vertical:
            return max(0, self._inner.sizeHint().height())
        return self._inner.maximumWidth()   # barras laterais usam setFixedWidth

    def sizeHint(self) -> QSize:
        if self._vertical:
            return QSize(self._inner.sizeHint().width(), self._natural())
        return super().sizeHint()

    def minimumSizeHint(self) -> QSize:
        if self._vertical:
            return QSize(0, self._natural())
        return super().minimumSizeHint()

    # — estado ————————————————————————————————————————————
    def is_open(self) -> bool:
        return self._open

    def set_open(self, open_: bool, animate: bool = True):
        """Abre/recolhe. Chamar de novo com o mesmo alvo não faz nada."""
        running = self._anim.state() == QVariantAnimation.State.Running
        if open_ == self._open and not running:
            return
        self._open = open_
        target = self._natural() if open_ else 0
        self._anim.stop()
        if open_:
            self.show()          # precisa estar visível para a animação aparecer
        if not animate:
            self._set_extent(target)
            self._on_anim_finished()
            return
        self._anim.setStartValue(self._extent())
        self._anim.setEndValue(target)
        self._anim.start()

    # — internos ——————————————————————————————————————————
    def _extent(self) -> int:
        return self.height() if self._vertical else self.width()

    def _set_extent(self, value: int):
        value = max(0, int(value))
        if self._vertical:
            self.setFixedHeight(value)
        else:
            self.setFixedWidth(value)

    def _on_anim_value(self, value):
        self._set_extent(value)

    def _on_anim_finished(self):
        if not self._open and self._extent() == 0:
            # Recolhida de vez: esconde, para o Tab não cair em botões invisíveis.
            self.hide()
        elif self._open and self._vertical:
            # Aberta de novo: devolve o controle da altura ao sizeHint.
            self.setMinimumHeight(0)
            self.setMaximumHeight(_QWIDGETSIZE_MAX)
            self.updateGeometry()

    def eventFilter(self, obj, event):
        if (obj is self._inner and self._vertical and self._open
                and event.type() == QEvent.Type.LayoutRequest
                and self._anim.state() != QVariantAnimation.State.Running):
            self.updateGeometry()
        return super().eventFilter(obj, event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        full = self._natural()
        if self._vertical:
            # Ancorada embaixo: ao recolher, some deslizando para cima.
            self._inner.setGeometry(0, self.height() - full, self.width(), full)
        else:
            # Esquerda: ancorada na borda direita (some para a esquerda).
            # Direita: ancorada na borda esquerda (some para a direita).
            x = self.width() - full if self._side == "left" else 0
            self._inner.setGeometry(x, 0, full, self.height())


class EdgeHandle(QWidget):
    """Faixa de borda: aparece só com a barra recolhida e a reabre."""

    activated = Signal()

    THICKNESS = 12
    HOVER_DELAY_MS = 140     # evita abrir quando o mouse só passa pela borda

    def __init__(self, tooltip: str = "Mostrar", orientation: str = "vertical",
                 parent=None):
        super().__init__(parent)
        self._horizontal = orientation == "horizontal"
        if self._horizontal:
            self.setFixedHeight(self.THICKNESS)
        else:
            self.setFixedWidth(self.THICKNESS)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(tooltip)
        self._hover = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(self.HOVER_DELAY_MS)
        self._timer.timeout.connect(self.activated)

    def enterEvent(self, event):
        self._hover = True
        self.update()
        self._timer.start()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.update()
        self._timer.stop()
        super().leaveEvent(event)

    def hideEvent(self, event):
        self._timer.stop()
        self._hover = False
        super().hideEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._timer.stop()
            self.activated.emit()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(C["accent"] if self._hover else C["border_soft"]))
        cx, cy = self.width() / 2, self.height() / 2
        if self._horizontal:
            w = max(0, min(64, self.width() - 24))
            p.drawRoundedRect(QRectF(cx - w / 2, cy - 1.5, w, 3), 1.5, 1.5)
        else:
            h = max(0, min(48, self.height() - 24))
            p.drawRoundedRect(QRectF(cx - 1.5, cy - h / 2, 3, h), 1.5, 1.5)
