"""
ui/page_view.py — o visualizador de página (QGraphicsView).

Por que isto é rápido onde o Canvas do Tk não era:

  • A cena usa PONTOS PDF como unidade. Zoom, ajuste à largura e HiDPI viram
    uma única escala na transformação da view; nada é reconvertido a cada
    desenho, e a página inteira nunca é recomposta.
  • A página é uma imagem só (QGraphicsPixmapItem). Rolar e dar pan é o Qt
    mexendo nas barras de rolagem — sem Python no caminho.
  • Os grifos são retângulos em camadas por cima. A voz andando uma palavra
    muda um ou dois retângulos; o Qt repinta só aquela região.
  • A imagem é renderizada na resolução de que a tela precisa (zoom × DPI)
    em uma thread, e trocada quando fica pronta. Enquanto isso a anterior
    continua na tela, só um pouco mais suave — nunca um quadro em branco.
"""
from __future__ import annotations

import bisect
import logging
import math
import threading
from collections import OrderedDict
from dataclasses import dataclass

from PySide6.QtCore import (
    QEasingCurve,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRectF,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QBrush,
    QColor,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QTransform,
)
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QGraphicsPixmapItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsView,
)

from config import (
    COLUMN_MAX_WIDTH_PX,
    DEFAULT_FIT_MODE,
    DEFAULT_PAGE_THEME,
    DEFAULT_SCROLL_MODE,
    FIT_MODES,
    MAX_RENDER_PIXELS,
    PAGE_GAP_PT,
    PAGE_MARGIN_PT,
    PAGE_THEMES,
    SCROLL_MODES,
    C,
)

log = logging.getLogger(__name__)

ZOOM_MIN = 1.0
ZOOM_MAX = 5.0
ZOOM_STEP = 0.25

# Quantidade máxima de páginas com imagem mantida em RAM no modo contínuo.
_CONT_CACHE_MAX = 16

# Z dos itens da cena (de baixo para cima).
_Z_PAPER, _Z_PAGE, _Z_SAVED, _Z_SEARCH, _Z_CHUNK, _Z_WORD, _Z_SELECTION = range(7)


@dataclass
class _PageSlot:
    page: int
    x: float
    y: float
    w: float
    h: float
    paper: QGraphicsRectItem
    pix: QGraphicsPixmapItem
    raw_img: QImage | None = None
    pix_scale: float = 0.0


# Tabela de luminância para o tema escuro: branco (255) → #1E1E1E (30),
# preto (0) → #DCDCDC (220). Uma única chamada `translate` em C é instantânea.
_DARK_LUT = bytes(
    int(round(220 - (v / 255.0) * (220 - 30))) for v in range(256)
)


def _paper_color(theme: str) -> QColor:
    if theme == "sepia":
        return QColor(C["page_sepia_bg"])
    if theme == "escuro":
        return QColor(C["page_dark_bg"])
    return QColor("#FFFFFF")


def _tint_page_image(img: QImage, theme: str) -> QImage:
    """Devolve uma cópia da imagem ajustada ao tema da página."""
    if theme == "sepia":
        out = img.convertToFormat(QImage.Format.Format_RGB32)
        p = QPainter(out)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Multiply)
        p.fillRect(out.rect(), QColor(C["page_sepia_bg"]))
        p.end()
        return out
    if theme == "escuro":
        rgb = img.convertToFormat(QImage.Format.Format_RGB888)
        w, h, bpl = rgb.width(), rgb.height(), rgb.bytesPerLine()
        raw = bytes(rgb.constBits())
        if bpl == w * 3:
            mapped = raw.translate(_DARK_LUT)
            return QImage(mapped, w, h, w * 3, QImage.Format.Format_RGB888).copy()
        out = QImage(w, h, QImage.Format.Format_RGB888)
        for y in range(h):
            row = raw[y * bpl:y * bpl + w * 3].translate(_DARK_LUT)
            out_ptr = out.scanLine(y)
            out_ptr[:w * 3] = row
        return out
    return img


class _HighlightItem(QGraphicsRectItem):
    """Retângulo de grifo com cantos arredondados.

    Sobre página clara ou sépia usa modo Multiply (o texto preto continua
    nítido como marca-texto real). Sobre página escura usa SourceOver com
    opacidade suave, senão o Multiply sumiria no fundo escuro.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._dark_page = False
        self._underline = False
        self._radius = 2.5

    def paint(self, painter, option, widget=None):
        rect = self.rect()
        if rect.isEmpty():
            return
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        mode = (QPainter.CompositionMode.CompositionMode_SourceOver
                if self._dark_page else QPainter.CompositionMode.CompositionMode_Multiply)
        painter.setCompositionMode(mode)
        painter.setPen(Qt.PenStyle.NoPen)
        brush = self.brush()
        path = QPainterPath()
        r = min(self._radius, rect.width() / 2.0, rect.height() / 2.0)
        path.addRoundedRect(rect, r, r)
        painter.fillPath(path, brush)
        if self._underline:
            bar_h = max(1.3, min(2.2, rect.height() * 0.14))
            bar = QRectF(rect.left(), rect.bottom() - bar_h, rect.width(), bar_h)
            c = QColor(brush.color())
            c.setAlphaF(min(0.95, c.alphaF() * 2.1))
            bar_path = QPainterPath()
            bar_path.addRoundedRect(bar, bar_h / 2.0, bar_h / 2.0)
            painter.fillPath(bar_path, QBrush(c))
        painter.restore()


class PageView(QGraphicsView):
    clicked = Signal(float, float, QPoint)        # x, y em pontos PDF + posição global
    right_clicked = Signal(float, float)
    selected = Signal(object, QPoint)             # TextSelection + posição global
    no_text = Signal()                            # arrasto em página sem texto
    page_step = Signal(int)                       # roda do mouse sem o que rolar: ±1
    visible_page_changed = Signal(int)            # modo contínuo: página visível mudou
    zoom_changed = Signal(float)
    _rendered = Signal(int, int, float, QImage)   # token, página, escala, imagem

    def __init__(self, parent=None):
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)

        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setRenderHints(QPainter.RenderHint.Antialiasing
                            | QPainter.RenderHint.SmoothPixmapTransform)
        self.setBackgroundBrush(QBrush(QColor(C["canvas_bg"])))
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        # Barra vertical sempre presente: se ela aparecesse e sumisse, a
        # largura útil mudaria e o ajuste por largura entraria em ciclo.
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.verticalScrollBar().setSingleStep(40)
        self.horizontalScrollBar().setSingleStep(40)

        # Itens fixos da cena
        self._paper = self._scene.addRect(
            QRectF(), QPen(Qt.PenStyle.NoPen), QBrush(QColor("#FFFFFF")))
        self._paper.setZValue(_Z_PAPER)
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(24)
        shadow.setOffset(0, 4)
        shadow.setColor(QColor(0, 0, 0, 140))
        self._paper.setGraphicsEffect(shadow)
        self._pix = QGraphicsPixmapItem()
        self._pix.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self._pix.setZValue(_Z_PAGE)
        self._pix.setVisible(False)
        self._scene.addItem(self._pix)

        self._layers: dict[int, list[_HighlightItem]] = {
            _Z_SAVED: [], _Z_SEARCH: [], _Z_CHUNK: [], _Z_WORD: [], _Z_SELECTION: [],
        }

        # Estado
        self._renderer = None
        self._page = -1
        self._last_event_page = -1
        self._pw = 612.0
        self._ph = 792.0
        self._max_pw = 612.0
        self._zoom = 1.0
        self._fit_mode = DEFAULT_FIT_MODE
        self._scroll_mode = DEFAULT_SCROLL_MODE
        self._page_theme = DEFAULT_PAGE_THEME
        self._raw_img: QImage | None = None
        self._scale = 1.0          # px lógicos por ponto PDF (ajuste × zoom)
        self._pix_scale = 0.0      # px por ponto da imagem atualmente exibida
        self._token = 0
        self._anchor: tuple[float, float] | None = None   # início da seleção
        self._anchor_page: int = -1
        self._selection = None
        self.mark_mode = False
        self._drag_scroll = False
        self._press: QPoint | None = None
        self._pan_last: QPoint | None = None
        self._moved = False
        self._zoom_accum = 0

        # Estado específico do modo contínuo (pilha vertical de todas as páginas)
        self._cont_renderer = None
        self._cont_pages: list[_PageSlot] = []
        self._cont_tops: list[float] = []
        self._cont_lru: OrderedDict[int, None] = OrderedDict()
        self._cont_in_flight: set[tuple[int, int, float]] = set()
        self._cont_lock = threading.Lock()
        self._programmatic_scroll = False
        self._last_reported_page = -1

        self._render_timer = QTimer(self)
        self._render_timer.setSingleShot(True)
        self._render_timer.timeout.connect(self._ensure_quality)
        self._rendered.connect(self._on_rendered)
        self.verticalScrollBar().valueChanged.connect(self._on_vscroll_changed)

        self._vanim = QPropertyAnimation(self.verticalScrollBar(), b"value", self)
        self._hanim = QPropertyAnimation(self.horizontalScrollBar(), b"value", self)
        for anim in (self._vanim, self._hanim):
            anim.setDuration(240)
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        # Interpolação suave entre palavras na mesma linha (estilo karaokê).
        self._word_anim_from = QRectF()
        self._word_anim_to = QRectF()
        self._word_anim = QVariantAnimation(self)
        self._word_anim.setDuration(75)
        self._word_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._word_anim.valueChanged.connect(self._on_word_anim_tick)

    # ──────────────────────────────────────────────────────────────
    # Página
    # ──────────────────────────────────────────────────────────────

    @property
    def zoom(self) -> float:
        return self._zoom

    @property
    def fit_mode(self) -> str:
        return self._fit_mode

    @property
    def scroll_mode(self) -> str:
        return self._scroll_mode

    @property
    def page_theme(self) -> str:
        return self._page_theme

    @property
    def drag_scroll(self) -> bool:
        return self._drag_scroll

    @property
    def last_event_page(self) -> int:
        return self._last_event_page if self._last_event_page >= 0 else self._page

    def _is_continuous(self) -> bool:
        return self._scroll_mode == "continuo"

    def _clear_continuous_items(self):
        for slot in self._cont_pages:
            self._scene.removeItem(slot.paper)
            self._scene.removeItem(slot.pix)
            slot.raw_img = None
        self._cont_pages.clear()
        self._cont_tops.clear()
        self._cont_lru.clear()
        self._cont_renderer = None
        with self._cont_lock:
            self._cont_in_flight.clear()
        self._last_reported_page = -1

    def _build_continuous_scene(self, renderer):
        """Cria os retângulos leves de papel para todas as páginas do livro.
        As imagens (pixmaps) são renderizadas sob demanda só para o que está
        visível na tela + margem de pré-carregamento."""
        self._clear_continuous_items()
        self._cont_renderer = renderer
        total = renderer.total
        sizes = [renderer.page_size(i) for i in range(total)]
        max_w = max((w for w, _ in sizes), default=612.0)
        self._max_pw = max_w

        paper_brush = QBrush(_paper_color(self._page_theme))
        border_pen = QPen(QColor(0, 0, 0, 70), 0)
        y = 0.0
        for i, (w, h) in enumerate(sizes):
            x = (max_w - w) / 2.0
            paper = self._scene.addRect(QRectF(x, y, w, h), border_pen, paper_brush)
            paper.setZValue(_Z_PAPER)
            pix = QGraphicsPixmapItem()
            pix.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
            pix.setZValue(_Z_PAGE)
            pix.setPos(x, y)
            pix.setVisible(False)
            self._scene.addItem(pix)
            self._cont_pages.append(_PageSlot(i, x, y, w, h, paper, pix))
            self._cont_tops.append(y)
            y += h + (PAGE_GAP_PT if i < total - 1 else 0.0)

        m = PAGE_MARGIN_PT
        self._scene.setSceneRect(QRectF(-m, -m, max_w + 2 * m, y + 2 * m))

    def _page_offset(self, page: int | None = None) -> tuple[float, float]:
        if not self._is_continuous() or not self._cont_pages:
            return (0.0, 0.0)
        idx = self._page if page is None else page
        if 0 <= idx < len(self._cont_pages):
            slot = self._cont_pages[idx]
            return (slot.x, slot.y)
        return (0.0, 0.0)

    def _page_at_scene_y(self, sy: float) -> int:
        if not self._cont_tops:
            return max(0, self._page)
        idx = bisect.bisect_right(self._cont_tops, sy) - 1
        return max(0, min(idx, len(self._cont_pages) - 1))

    def _page_at_scene_pos(self, pos: QPointF) -> tuple[int, float, float]:
        if not self._is_continuous() or not self._cont_pages:
            return (self._page, pos.x(), pos.y())
        idx = self._page_at_scene_y(pos.y())
        slot = self._cont_pages[idx]
        return (idx, pos.x() - slot.x, pos.y() - slot.y)

    def visible_page_range(self) -> tuple[int, int]:
        """Retorna (primeira, última) páginas visíveis no viewport (0-indexed)."""
        if not self._is_continuous() or not self._cont_pages:
            return (self._page, self._page) if self._page >= 0 else (0, -1)
        vr = self.mapToScene(self.viewport().rect()).boundingRect()
        first = self._page_at_scene_y(vr.top())
        last = self._page_at_scene_y(vr.bottom())
        return (first, last)

    def clear(self):
        """Esvazia a tela (nenhum livro aberto)."""
        self._renderer = None
        self._page = -1
        self._last_event_page = -1
        self._token += 1
        self._raw_img = None
        self._clear_continuous_items()
        self._paper.setRect(QRectF())
        self._paper.setVisible(True)
        self._pix.setVisible(False)
        self._scene.setSceneRect(QRectF())
        for z in self._layers:
            self._set_layer(z, [])

    def show_page(self, renderer, n: int, focus_y: float | None = None):
        """Mostra a página n. No modo por página, a imagem nítida chega em
        seguida; no modo contínuo, posiciona a rolagem na página n da pilha."""
        self._renderer = renderer
        self._page = n
        self._last_event_page = n
        self.clear_selection()
        self._pw, self._ph = renderer.page_size(n)

        if self._is_continuous():
            self._paper.setVisible(False)
            self._pix.setVisible(False)
            prev_prog = self._programmatic_scroll
            self._programmatic_scroll = True
            try:
                if self._cont_renderer is not renderer or not self._cont_pages:
                    self._build_continuous_scene(renderer)
                self._apply_scale()
                self._scroll_to_page(n, focus_y)
            finally:
                self._programmatic_scroll = prev_prog
            self._render_timer.start(20)
            return

        self._clear_continuous_items()
        self._paper.setVisible(True)
        m = PAGE_MARGIN_PT
        self._scene.setSceneRect(QRectF(-m, -m, self._pw + 2 * m, self._ph + 2 * m))
        self._raw_img = None
        self._paper.setBrush(QBrush(_paper_color(self._page_theme)))
        self._paper.setRect(QRectF(0, 0, self._pw, self._ph))
        self._pix.setVisible(False)
        self._pix_scale = 0.0
        self._apply_scale()
        if focus_y is not None:
            self.centerOn(QPointF(self._pw / 2, focus_y))
        else:
            self.scroll_to_top()
        self._render_timer.start(25)

    def _scroll_to_page(self, n: int, focus_y: float | None = None):
        if not (0 <= n < len(self._cont_pages)):
            return
        slot = self._cont_pages[n]
        self._vanim.stop()
        self._programmatic_scroll = True
        try:
            if focus_y is not None:
                self.centerOn(QPointF(slot.x + slot.w / 2.0, slot.y + focus_y))
            else:
                # Topo da página alinhado ao topo do viewport (com margem).
                vh_scene = self.viewport().height() / max(0.05, self._scale)
                target_y = slot.y - PAGE_MARGIN_PT + vh_scene / 2.0
                self.centerOn(QPointF(self._max_pw / 2.0, target_y))
            self._last_reported_page = n
        finally:
            self._programmatic_scroll = False

    def _on_vscroll_changed(self, _value: int):
        if not self._is_continuous() or not self._cont_pages:
            return
        self._render_timer.start(35)
        if self._programmatic_scroll:
            return
        # Página na região superior-central (~35% da altura) é a página atual.
        vh = self.viewport().height()
        probe = self.mapToScene(QPoint(self.viewport().width() // 2, max(1, int(vh * 0.35))))
        page = self._page_at_scene_y(probe.y())
        if page != self._last_reported_page:
            self._last_reported_page = page
            self.visible_page_changed.emit(page)

    def scroll_to_top(self):
        self._vanim.stop()
        self.verticalScrollBar().setValue(self.verticalScrollBar().minimum())
        hbar = self.horizontalScrollBar()
        hbar.setValue((hbar.minimum() + hbar.maximum()) // 2)

    # ──────────────────────────────────────────────────────────────
    # Escala / zoom
    # ──────────────────────────────────────────────────────────────

    def _apply_scale(self):
        if self._page < 0:
            return
        vw = self.viewport().width()
        vh = self.viewport().height()
        if vw < 20 or vh < 20:
            return
        m = PAGE_MARGIN_PT
        ref_w = self._max_pw if (self._is_continuous() and self._cont_pages) else self._pw
        sw, sh = ref_w + 2 * m, self._ph + 2 * m
        if self._fit_mode == "coluna":
            fit = min(vw / sw, COLUMN_MAX_WIDTH_PX / sw)
        elif self._fit_mode == "largura":
            fit = vw / sw
        else:
            fit = min(vw / sw, vh / sh)
        self._scale = max(0.05, fit * self._zoom)
        prev_prog = self._programmatic_scroll
        self._programmatic_scroll = True
        try:
            self.setTransform(QTransform.fromScale(self._scale, self._scale))
        finally:
            self._programmatic_scroll = prev_prog
        self._update_cursor()

    def restore(self, zoom: float, fit_mode: str, page_theme: str | None = None,
                scroll_mode: str | None = None, drag_scroll: bool | None = None):
        """Aplica zoom/modo/tema/rolagem salvos nas preferências, sem sinais
        nem redesenho (usado uma vez, antes de qualquer página existir)."""
        self._zoom = max(ZOOM_MIN, min(ZOOM_MAX, zoom))
        self._fit_mode = fit_mode if fit_mode in FIT_MODES else DEFAULT_FIT_MODE
        if scroll_mode in SCROLL_MODES:
            self._scroll_mode = scroll_mode
        if page_theme in PAGE_THEMES:
            self._page_theme = page_theme
            self._paper.setBrush(QBrush(_paper_color(page_theme)))
        if drag_scroll is not None:
            self._drag_scroll = bool(drag_scroll)
            self._update_cursor()

    def set_scroll_mode(self, mode: str):
        """Alterna entre exibição por página e rolagem vertical contínua."""
        mode = mode if mode in SCROLL_MODES else DEFAULT_SCROLL_MODE
        if mode == self._scroll_mode:
            return
        self._scroll_mode = mode
        self._token += 1
        if self._renderer is not None and self._page >= 0:
            self.show_page(self._renderer, self._page)

    def set_page_theme(self, theme: str):
        """Troca entre original, sépia e escuro sem re-renderizar o PDF."""
        theme = theme if theme in PAGE_THEMES else DEFAULT_PAGE_THEME
        if theme == self._page_theme:
            return
        self._page_theme = theme
        paper_brush = QBrush(_paper_color(theme))
        self._paper.setBrush(paper_brush)
        if self._raw_img is not None and not self._raw_img.isNull():
            themed = _tint_page_image(self._raw_img, theme)
            self._pix.setPixmap(QPixmap.fromImage(themed))
        for slot in self._cont_pages:
            slot.paper.setBrush(paper_brush)
            if slot.raw_img is not None and not slot.raw_img.isNull():
                themed = _tint_page_image(slot.raw_img, theme)
                slot.pix.setPixmap(QPixmap.fromImage(themed))
        dark = theme == "escuro"
        for items in self._layers.values():
            for it in items:
                it._dark_page = dark
                it.update()

    def set_zoom(self, zoom: float):
        zoom = max(ZOOM_MIN, min(ZOOM_MAX, round(zoom, 2)))
        if zoom == self._zoom:
            return
        self._zoom = zoom
        self._token += 1
        self._apply_scale()
        self._render_timer.start(120)
        self.zoom_changed.emit(zoom)

    def zoom_in(self):
        self.set_zoom(self._zoom + ZOOM_STEP)

    def zoom_out(self):
        self.set_zoom(self._zoom - ZOOM_STEP)

    def set_fit_mode(self, mode: str):
        self._fit_mode = mode if mode in FIT_MODES else DEFAULT_FIT_MODE
        self.reset_view()

    def reset_view(self):
        """Zoom 100% do ajuste atual, no topo da página."""
        changed = self._zoom != 1.0
        self._zoom = 1.0
        self._token += 1
        self._apply_scale()
        self.scroll_to_top()
        self._render_timer.start(120)
        if changed:
            self.zoom_changed.emit(1.0)

    def _ensure_quality(self):
        """Pede uma imagem na resolução que a tela precisa agora, se a que
        está exibida ficou borrada (zoom subiu) ou desperdiçada (desceu)."""
        renderer = self._renderer
        if renderer is None or self._page < 0 or self._scale <= 0:
            return
        if self._is_continuous():
            self._ensure_continuous_quality(renderer)
            return
        cap = math.sqrt(MAX_RENDER_PIXELS / max(1.0, self._pw * self._ph))
        needed = min(math.ceil(self._scale * self.devicePixelRatioF() * 20) / 20, cap)
        if self._pix.isVisible() and needed * 0.95 <= self._pix_scale <= needed * 1.6:
            return
        self._token += 1
        threading.Thread(
            target=self._render_worker,
            args=(self._token, renderer, self._page, needed),
            daemon=True,
        ).start()

    def _ensure_continuous_quality(self, renderer):
        """Renderiza as páginas visíveis + margem acima/abaixo no modo contínuo."""
        if not self._cont_pages:
            return
        first, last = self.visible_page_range()
        keep_first = max(0, first - 1)
        keep_last = min(len(self._cont_pages) - 1, last + 2)
        center = (first + last) / 2.0
        candidates = sorted(range(keep_first, keep_last + 1), key=lambda i: abs(i - center))

        dpr = self.devicePixelRatioF()
        token = self._token
        to_render: list[tuple[int, float]] = []
        for n in candidates:
            slot = self._cont_pages[n]
            cap = math.sqrt(MAX_RENDER_PIXELS / max(1.0, slot.w * slot.h))
            needed = min(math.ceil(self._scale * dpr * 20) / 20, cap)
            if slot.pix.isVisible() and needed * 0.95 <= slot.pix_scale <= needed * 1.6:
                self._cont_lru.move_to_end(n) if n in self._cont_lru else None
                continue
            key = (token, n, round(needed, 2))
            with self._cont_lock:
                if key in self._cont_in_flight:
                    continue
                self._cont_in_flight.add(key)
            to_render.append((n, needed))

        if to_render:
            threading.Thread(
                target=self._cont_render_worker,
                args=(token, renderer, to_render),
                daemon=True,
            ).start()

    def _cont_render_worker(self, token: int, renderer, jobs: list[tuple[int, float]]):
        for n, scale in jobs:
            key = (token, n, round(scale, 2))
            try:
                if token != self._token:
                    return
                w, h, data = renderer.render_raw(n, scale)
                img = QImage(data, w, h, w * 3, QImage.Format.Format_RGB888).copy()
                self._rendered.emit(token, n, scale, img)
            except Exception as e:
                log.debug("Render contínuo da página %d falhou (ignorado): %s", n, e)
            finally:
                with self._cont_lock:
                    self._cont_in_flight.discard(key)

    def _render_worker(self, token: int, renderer, n: int, scale: float):
        """Roda fora da thread da UI: renderiza a página e, de bônus, já
        deixa a próxima no cache — a virada de página fica instantânea."""
        try:
            w, h, data = renderer.render_raw(n, scale)
            img = QImage(data, w, h, w * 3, QImage.Format.Format_RGB888).copy()
        except Exception as e:  # documento fechado no meio, p. ex.
            log.debug("Render da página %d falhou (ignorado): %s", n, e)
            return
        self._rendered.emit(token, n, scale, img)
        try:
            if n + 1 < renderer.total:
                renderer.render_raw(n + 1, scale)
        except Exception as e:
            log.debug("Prefetch da página %d falhou (ignorado): %s", n + 1, e)

    def _on_rendered(self, token: int, n: int, _scale: float, img: QImage):
        if token != self._token or img.isNull():
            return
        if self._is_continuous():
            if not (0 <= n < len(self._cont_pages)):
                return
            slot = self._cont_pages[n]
            slot.raw_img = img
            themed = _tint_page_image(img, self._page_theme)
            slot.pix.setPixmap(QPixmap.fromImage(themed))
            slot.pix.setScale(slot.w / img.width())
            slot.pix_scale = img.width() / slot.w
            slot.pix.setVisible(True)
            self._cont_lru[n] = None
            self._cont_lru.move_to_end(n)
            self._evict_continuous_cache()
            return
        if n != self._page:
            return
        self._raw_img = img
        themed = _tint_page_image(img, self._page_theme)
        self._pix.setPixmap(QPixmap.fromImage(themed))
        self._pix.setScale(self._pw / img.width())
        self._pix_scale = img.width() / self._pw
        self._pix.setVisible(True)

    def _evict_continuous_cache(self):
        if len(self._cont_lru) <= _CONT_CACHE_MAX:
            return
        first, last = self.visible_page_range()
        for key in list(self._cont_lru.keys()):
            if len(self._cont_lru) <= _CONT_CACHE_MAX:
                break
            if first - 1 <= key <= last + 2:
                continue
            self._cont_lru.pop(key, None)
            if 0 <= key < len(self._cont_pages):
                slot = self._cont_pages[key]
                slot.raw_img = None
                slot.pix_scale = 0.0
                slot.pix.setPixmap(QPixmap())
                slot.pix.setVisible(False)

    # ──────────────────────────────────────────────────────────────
    # Grifos (camadas)
    # ──────────────────────────────────────────────────────────────

    def _set_layer(self, z: int, rects: list[dict]):
        """Atualiza uma camada reaproveitando os itens que já existem — a
        troca de palavra durante a leitura não aloca nem destrói nada."""
        dark = self._page_theme == "escuro"
        underline = (z == _Z_WORD)
        opacity_cap = 0.16 if (dark and z == _Z_CHUNK) else (0.34 if dark else 1.0)
        items = self._layers[z]
        while len(items) > len(rects):
            self._scene.removeItem(items.pop())
        while len(items) < len(rects):
            it = _HighlightItem()
            it.setPen(QPen(Qt.PenStyle.NoPen))
            it.setZValue(z)
            self._scene.addItem(it)
            items.append(it)
        for it, h in zip(items, rects, strict=True):
            it._dark_page = dark
            it._underline = underline
            ox, oy = self._page_offset(h.get("page"))
            it.setRect(QRectF(h["x0"] + ox, h["y0"] + oy, h["x1"] - h["x0"], h["y1"] - h["y0"]))
            color = QColor(h.get("color", C["info"]))
            color.setAlphaF(min(opacity_cap, float(h.get("opacity", 0.35))))
            it.setBrush(QBrush(color))

    def _on_word_anim_tick(self, value):
        items = self._layers[_Z_WORD]
        if len(items) != 1:
            return
        t = float(value)
        a, b = self._word_anim_from, self._word_anim_to
        rect = QRectF(
            a.x() + (b.x() - a.x()) * t,
            a.y() + (b.y() - a.y()) * t,
            a.width() + (b.width() - a.width()) * t,
            a.height() + (b.height() - a.height()) * t,
        )
        items[0].setRect(rect)

    def set_saved_highlights(self, rects: list[dict]):
        self._set_layer(_Z_SAVED, rects)

    def set_search_highlights(self, rects: list[dict]):
        self._set_layer(_Z_SEARCH, rects)

    def set_chunk_highlights(self, rects: list[dict]):
        self._set_layer(_Z_CHUNK, rects)

    def set_word_highlights(self, rects: list[dict]):
        self._word_anim.stop()
        items = self._layers[_Z_WORD]
        if len(rects) == 1 and len(items) == 1:
            old_r = items[0].rect()
            h = rects[0]
            ox, oy = self._page_offset(h.get("page"))
            new_r = QRectF(h["x0"] + ox, h["y0"] + oy, h["x1"] - h["x0"], h["y1"] - h["y0"])
            same_line = (not old_r.isEmpty()
                         and abs(old_r.center().y() - new_r.center().y())
                         < max(old_r.height(), new_r.height()) * 0.8)
            if same_line and old_r != new_r:
                dark = self._page_theme == "escuro"
                items[0]._dark_page = dark
                items[0]._underline = True
                color = QColor(h.get("color", C["info"]))
                color.setAlphaF(min(0.34 if dark else 1.0, float(h.get("opacity", 0.35))))
                items[0].setBrush(QBrush(color))
                self._word_anim_from = old_r
                self._word_anim_to = new_r
                self._word_anim.setStartValue(0.0)
                self._word_anim.setEndValue(1.0)
                self._word_anim.start()
                return
        self._set_layer(_Z_WORD, rects)

    # ──────────────────────────────────────────────────────────────
    # Acompanhar a leitura
    # ──────────────────────────────────────────────────────────────

    def _animate(self, anim: QPropertyAnimation, bar, target: float):
        target = max(bar.minimum(), min(bar.maximum(), int(target)))
        if target == bar.value():
            return
        anim.stop()
        anim.setStartValue(bar.value())
        anim.setEndValue(target)
        anim.start()

    def follow(self, h: dict):
        """Mantém o trecho lido à vista, rolando de forma suave.

        Só rola quando o grifo sai da faixa confortável da tela — e então o
        leva a ~40% da altura. A versão antiga recentralizava a cada
        palavra, e o texto ficava balançando sem parar."""
        if self._anchor is not None:     # não rola no meio de uma seleção
            return
        ox, oy = self._page_offset(h.get("page"))
        p = self.mapFromScene(QPointF((h["x0"] + h["x1"]) / 2 + ox, (h["y0"] + h["y1"]) / 2 + oy))
        vh = self.viewport().height()
        vw = self.viewport().width()
        vbar = self.verticalScrollBar()
        if vbar.maximum() > 0 and not (vh * 0.18 <= p.y() <= vh * 0.68):
            self._animate(self._vanim, vbar, vbar.value() + p.y() - int(vh * 0.38))
        hbar = self.horizontalScrollBar()
        if hbar.maximum() > 0 and not (vw * 0.1 <= p.x() <= vw * 0.9):
            self._animate(self._hanim, hbar, hbar.value() + p.x() - vw // 2)

    def focus_rect(self, h: dict):
        """Centraliza um retângulo (resultado de busca) sem animação."""
        self._vanim.stop()
        ox, oy = self._page_offset(h.get("page"))
        self.centerOn(QPointF((h["x0"] + h["x1"]) / 2 + ox, (h["y0"] + h["y1"]) / 2 + oy))

    # ──────────────────────────────────────────────────────────────
    # Seleção de grifo manual
    # ──────────────────────────────────────────────────────────────

    def show_selection(self, spans: list[dict]):
        self._set_layer(_Z_SELECTION, [{**s, "color": "#4A90E2", "opacity": 0.35} for s in spans])

    def flash(self, spans: list[dict]):
        """Destaque temporário do grifo escolhido no painel."""
        self.show_selection(spans)
        QTimer.singleShot(1500, self, lambda: self._anchor is None and self._set_layer(_Z_SELECTION, []))

    def clear_selection(self):
        self._anchor = None
        self._anchor_page = -1
        self._selection = None
        self._set_layer(_Z_SELECTION, [])

    def set_mark_mode(self, on: bool):
        self.mark_mode = on
        self.clear_selection()
        self._update_cursor()

    def set_drag_scroll(self, on: bool):
        self._drag_scroll = bool(on)
        self._update_cursor()

    def _update_cursor(self):
        if self.mark_mode:
            cur = Qt.CursorShape.IBeamCursor
        elif self._drag_scroll and (self.verticalScrollBar().maximum() > 0 or self.horizontalScrollBar().maximum() > 0):
            cur = Qt.CursorShape.OpenHandCursor
        else:
            cur = Qt.CursorShape.ArrowCursor
        self.viewport().setCursor(cur)

    def overflows(self) -> bool:
        """True quando há o que rolar na vertical."""
        return self.verticalScrollBar().maximum() > 0

    # ──────────────────────────────────────────────────────────────
    # Eventos
    # ──────────────────────────────────────────────────────────────

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply_scale()
        self._render_timer.start(150)

    def wheelEvent(self, event):
        dy = event.angleDelta().y()
        mods = event.modifiers()
        if mods & Qt.KeyboardModifier.ControlModifier:
            self._zoom_accum += dy
            steps = int(self._zoom_accum / 120)
            if steps:
                self._zoom_accum -= steps * 120
                self.set_zoom(self._zoom + ZOOM_STEP * steps)
            event.accept()
            return
        if mods & Qt.KeyboardModifier.ShiftModifier:
            hbar = self.horizontalScrollBar()
            hbar.setValue(hbar.value() - dy)
            event.accept()
            return
        if self._is_continuous() or self.overflows():
            super().wheelEvent(event)   # rolagem nativa (inclui touchpad de precisão)
            return
        # Nada para rolar: a roda vira de página. O delta é acumulado porque
        # touchpads mandam muitos eventos pequenos, e cada virada reinicia a
        # leitura — um movimento de dedo não pode virar dez páginas.
        self._zoom_accum += dy
        steps = int(self._zoom_accum / 120)
        if steps:
            self._zoom_accum -= steps * 120
            self.page_step.emit(-1 if steps > 0 else 1)
        event.accept()

    def _pdf_point(self, pos: QPoint) -> QPointF:
        return self.mapToScene(pos)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._press = event.position().toPoint()
            self._pan_last = self._press
            self._moved = False
            self.clear_selection()
            if self._renderer is not None and self._page >= 0:
                pg, px, py = self._page_at_scene_pos(self._pdf_point(self._press))
                self._last_event_page = pg
                # Sobre uma palavra o arrasto seleciona; fora dela, faz pan.
                if self._renderer.has_word_at(pg, px, py):
                    self._anchor = (px, py)
                    self._anchor_page = pg
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton and self._page >= 0:
            pg, px, py = self._page_at_scene_pos(self._pdf_point(event.position().toPoint()))
            self._last_event_page = pg
            self.right_clicked.emit(px, py)
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._press is None:
            super().mouseMoveEvent(event)
            return
        pos = event.position().toPoint()
        if (pos - self._press).manhattanLength() > 5:
            self._moved = True
        if self._anchor is not None:
            if self._moved:
                sel_page = self._anchor_page if self._anchor_page >= 0 else self._page
                ox, oy = self._page_offset(sel_page)
                scene_end = self._pdf_point(pos)
                self._selection = self._renderer.select_text(
                    sel_page, self._anchor, (scene_end.x() - ox, scene_end.y() - oy))
                spans = self._selection.spans if self._selection else []
                self._set_layer(_Z_SELECTION, [
                    {**s, "page": sel_page, "color": "#4A90E2", "opacity": 0.35}
                    for s in spans])
                self.viewport().setCursor(Qt.CursorShape.IBeamCursor)
        elif self._drag_scroll and self._moved and self._pan_last is not None:
            d = pos - self._pan_last
            self._pan_last = pos
            self._vanim.stop()
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - d.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - d.y())
            self.viewport().setCursor(Qt.CursorShape.ClosedHandCursor)
        event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or self._press is None:
            super().mouseReleaseEvent(event)
            return
        pos = event.position().toPoint()
        if self._moved and self._selection is not None:
            self._anchor = None    # a marca azul fica até o menu fechar
            self._anchor_page = -1
            self.selected.emit(self._selection, event.globalPosition().toPoint())
        elif not self._moved and self._page >= 0:
            self._anchor = None
            self._anchor_page = -1
            pg, px, py = self._page_at_scene_pos(self._pdf_point(pos))
            self._last_event_page = pg
            self.clicked.emit(px, py, event.globalPosition().toPoint())
        elif (self._renderer is not None and self._page >= 0
              and not self._renderer.word_rects(self._last_event_page)):
            self.no_text.emit()
        self._press = None
        self._pan_last = None
        self._update_cursor()
        event.accept()
