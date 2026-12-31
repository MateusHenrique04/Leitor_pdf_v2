"""
ui/page_render.py — tipos auxiliares, coloração de temas (Original, Sépia, Escuro)
e item gráfico de grifo do `PageView`.
"""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPainterPath
from PySide6.QtWidgets import QGraphicsPixmapItem, QGraphicsRectItem

from config import C


@dataclass
class PageSlot:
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


def paper_color(theme: str) -> QColor:
    if theme == "sepia":
        return QColor(C["page_sepia_bg"])
    if theme == "escuro":
        return QColor(C["page_dark_bg"])
    return QColor("#FFFFFF")


def _apply_contrast_rgb(img: QImage, contrast: float) -> QImage:
    """Ajusta o contraste (0.8..1.6) via LUT em C — útil para PDFs escaneados claros."""
    factor = max(0.8, min(1.6, float(contrast)))
    if abs(factor - 1.0) < 0.02:
        return img
    lut = bytes(
        max(0, min(255, int(round((v - 128) * factor + 128)))) for v in range(256)
    )
    rgb = img.convertToFormat(QImage.Format.Format_RGB888)
    w, h, bpl = rgb.width(), rgb.height(), rgb.bytesPerLine()
    raw = bytes(rgb.constBits())
    if bpl == w * 3:
        mapped = raw.translate(lut)
        return QImage(mapped, w, h, w * 3, QImage.Format.Format_RGB888).copy()
    out = QImage(w, h, QImage.Format.Format_RGB888)
    for y in range(h):
        row = raw[y * bpl:y * bpl + w * 3].translate(lut)
        out_ptr = out.scanLine(y)
        out_ptr[:w * 3] = row
    return out


def tint_page_image(img: QImage, theme: str, contrast: float = 1.0) -> QImage:
    """Devolve uma cópia da imagem ajustada ao tema e contraste da página."""
    img = _apply_contrast_rgb(img, contrast)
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


class HighlightItem(QGraphicsRectItem):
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
