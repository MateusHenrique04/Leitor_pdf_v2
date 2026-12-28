"""
ui/library_cards.py — renderização de capas, delegate da grade e botão de ordenação
para a tela de biblioteca (`ui/library_view.py`).
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import pymupdf as fitz
from PySide6.QtCore import (
    QObject,
    QPoint,
    QRect,
    QRectF,
    QRunnable,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QImage,
    QLinearGradient,
    QPainter,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QMenu,
    QPushButton,
    QStyle,
    QStyledItemDelegate,
)

from config import COVERS_DIR, C
from core.covers import (
    cover_cache_file as _core_cover_cache_file,
)
from core.covers import (
    extract_book_meta,
    looks_like_cover,
    set_cover_meta,
)
from ui.icons import icon
from ui.topbar import clean_book_title

COVER_W, COVER_H = 150, 200
CELL_W, CELL_H = 178, 300
_DPR = 2.0                      # capas guardadas com o dobro da resolução (telas HiDPI)

PathRole = Qt.ItemDataRole.UserRole + 1
TitleRole = Qt.ItemDataRole.UserRole + 2
SubRole = Qt.ItemDataRole.UserRole + 3
ProgressRole = Qt.ItemDataRole.UserRole + 4

_COVER_PALETTES = (
    ("#1B2A4A", "#2C4268", "#D4A359", "#F4EFE6"),  # azul marinho / dourado
    ("#1E3A2F", "#2E5445", "#C9B07A", "#F2EFE9"),  # verde floresta / creme
    ("#4A1F2D", "#6E2E42", "#DFB384", "#F6EFE9"),  # vinho / areia
    ("#2B3540", "#3F4E5E", "#E0A458", "#F1F3F5"),  # ardósia / âmbar
    ("#5A2E1F", "#7E432D", "#E5C199", "#FAF2E8"),  # terracota / marfim
    ("#1C3B47", "#2B5666", "#B7D1D8", "#F0F4F5"),  # petróleo / prata
    ("#3A2442", "#55365F", "#E6B8A2", "#F5EFF7"),  # ameixa / pêssego
    ("#2D2A28", "#45403C", "#C88A5B", "#F3EEEA"),  # carvão / cobre
)


def cover_cache_file(path: str) -> Path:
    return _core_cover_cache_file(path, COVERS_DIR)


def save_cover_png(cache: Path, img: QImage) -> None:
    try:
        COVERS_DIR.mkdir(parents=True, exist_ok=True)
        img.save(str(cache), "PNG")
    except Exception:
        pass


def scale_cover_image(img: QImage) -> QImage:
    """Ajusta uma capa externa/personalizada para o tamanho padrão (preservando proporção)."""
    target_w = int(COVER_W * _DPR)
    target_h = int(COVER_H * _DPR)
    if img.width() == target_w and img.height() == target_h:
        return img
    return img.scaled(
        target_w,
        target_h,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )


def render_generated_cover(title: str, author: str = "") -> QImage:
    """Desenha uma capa tipográfica minimalista com arte geométrica determinística."""
    w = int(COVER_W * _DPR)
    h = int(COVER_H * _DPR)
    img = QImage(w, h, QImage.Format.Format_RGB888)
    digest = hashlib.sha1((title or "Livro").encode("utf-8")).digest()
    top_hex, bot_hex, accent_hex, text_hex = _COVER_PALETTES[digest[0] % len(_COVER_PALETTES)]
    motif = digest[1] % 4

    top_col = QColor(top_hex)
    bot_col = QColor(bot_hex)
    accent = QColor(accent_hex)
    fg = QColor(text_hex)

    p = QPainter(img)
    try:
        p.setRenderHints(
            QPainter.RenderHint.Antialiasing
            | QPainter.RenderHint.TextAntialiasing
            | QPainter.RenderHint.SmoothPixmapTransform
        )

        grad = QLinearGradient(0, 0, w, h)
        grad.setColorAt(0.0, top_col)
        grad.setColorAt(1.0, bot_col)
        p.fillRect(0, 0, w, h, grad)

        soft_accent = QColor(accent)
        soft_accent.setAlpha(36)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(soft_accent)
        if motif == 0:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(soft_accent, 3.0))
            for r in (90, 145, 200, 255):
                p.drawEllipse(QPoint(w + 20, h + 10), r, r)
        elif motif == 1:
            p.drawEllipse(QPoint(int(w * 0.78), int(h * 0.28)), 88, 88)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(soft_accent, 2.0))
            p.drawEllipse(QPoint(int(w * 0.78), int(h * 0.28)), 108, 108)
        elif motif == 2:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(soft_accent, 2.0))
            for offset in range(-h, w + h, 34):
                p.drawLine(offset, 0, offset - 120, h)
        else:
            p.drawRect(0, int(h * 0.66), w, int(h * 0.34))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(soft_accent, 2.5))
            cx, cy = w // 2, int(h * 0.25)
            p.drawPolygon([
                QPoint(cx, cy - 36),
                QPoint(cx + 36, cy),
                QPoint(cx, cy + 36),
                QPoint(cx - 36, cy),
            ])

        spine = QLinearGradient(0, 0, 18, 0)
        spine.setColorAt(0.0, QColor(0, 0, 0, 95))
        spine.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.fillRect(0, 0, 18, h, spine)

        frame_col = QColor(accent)
        frame_col.setAlpha(115)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(frame_col, 1.5))
        p.drawRect(QRectF(22, 22, w - 44, h - 44))

        ef = QFont()
        ef.setPixelSize(16)
        ef.setBold(True)
        ef.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 2.2)
        p.setFont(ef)
        p.setPen(accent)
        p.drawText(
            QRect(38, 42, w - 76, 26),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            "LIVRO",
        )

        p.setPen(QPen(frame_col, 1.5))
        p.drawLine(38, 76, 98, 76)

        clean_title = (title or "Sem título").strip()
        tlen = len(clean_title)
        if tlen <= 20:
            px = 34
        elif tlen <= 42:
            px = 28
        else:
            px = 23
        tf = QFont()
        tf.setPixelSize(px)
        tf.setBold(True)
        p.setFont(tf)
        p.setPen(fg)
        title_rect = QRect(38, 102, w - 76, 184)
        p.drawText(
            title_rect,
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap),
            clean_title,
        )

        p.setPen(QPen(accent, 3.0))
        p.drawLine(38, h - 86, 86, h - 86)

        if author:
            af = QFont()
            af.setPixelSize(17)
            p.setFont(af)
            author_col = QColor(fg)
            author_col.setAlpha(210)
            p.setPen(author_col)
            p.drawText(
                QRect(38, h - 74, w - 76, 40),
                int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap),
                author.strip(),
            )
    finally:
        p.end()
    return img


def _render_pdf_first_page(page) -> QImage:
    rect = page.rect
    zoom = min(COVER_H * _DPR / max(rect.height, 1),
               COVER_W * _DPR / max(rect.width, 1))
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
    return QImage(pix.samples, pix.width, pix.height, pix.stride,
                  QImage.Format.Format_RGB888).copy()


class CoverSignals(QObject):
    ready = Signal(str, QImage, int)     # caminho, capa (nula se falhou), nº de páginas


class CoverJob(QRunnable):
    def __init__(self, path: str, signals: CoverSignals, mode: str = "auto"):
        super().__init__()
        self._path = path
        self._signals = signals
        self._mode = mode

    def run(self):
        img, pages = QImage(), 0
        fallback_title = clean_book_title(Path(self._path).stem)
        try:
            with fitz.open(self._path) as doc:
                if doc.needs_pass or doc.page_count == 0:
                    raise ValueError("Livro sem capa disponível")
                pages = doc.page_count
                cache = cover_cache_file(self._path)

                if self._mode == "auto":
                    if cache.exists():
                        img = QImage(str(cache))
                    if img.isNull():
                        page = doc[0]
                        if looks_like_cover(page):
                            img = _render_pdf_first_page(page)
                            save_cover_png(cache, img)
                            set_cover_meta(
                                self._path,
                                mode="auto",
                                source="first_page",
                                covers_dir=COVERS_DIR,
                            )
                        else:
                            meta = extract_book_meta(doc, fallback_title)
                            img = render_generated_cover(meta["title"], meta["author"])
                            save_cover_png(cache, img)
                            set_cover_meta(
                                self._path,
                                mode="auto",
                                source="generated",
                                covers_dir=COVERS_DIR,
                            )

                elif self._mode == "first_page":
                    img = _render_pdf_first_page(doc[0])
                    save_cover_png(cache, img)
                    set_cover_meta(
                        self._path,
                        mode="first_page",
                        source="first_page",
                        covers_dir=COVERS_DIR,
                    )

                elif self._mode == "generated":
                    meta = extract_book_meta(doc, fallback_title)
                    img = render_generated_cover(meta["title"], meta["author"])
                    save_cover_png(cache, img)
                    set_cover_meta(
                        self._path,
                        mode="generated",
                        source="generated",
                        covers_dir=COVERS_DIR,
                    )
        except Exception:
            img = QImage()
        self._signals.ready.emit(self._path, img, pages)


class BookDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index):
        return QSize(CELL_W, CELL_H)

    def paint(self, p: QPainter, option, index):
        p.save()
        p.setRenderHints(QPainter.RenderHint.Antialiasing
                         | QPainter.RenderHint.SmoothPixmapTransform)
        cell = QRectF(option.rect).adjusted(3, 3, -3, -3)

        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hover = bool(option.state & QStyle.StateFlag.State_MouseOver)
        if selected or hover:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(C["select_bg"] if selected else C["panel_alt"]))
            p.drawRoundedRect(cell, 8, 8)
        if option.state & QStyle.StateFlag.State_HasFocus:
            p.setPen(QPen(QColor(C["accent"]), 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(cell.adjusted(0.75, 0.75, -0.75, -0.75), 8, 8)

        x = option.rect.x() + (option.rect.width() - COVER_W) // 2
        top = option.rect.y() + 12

        pm = index.data(Qt.ItemDataRole.DecorationRole)
        if isinstance(pm, QPixmap) and not pm.isNull():
            lw, lh = pm.width() / _DPR, pm.height() / _DPR
            s = min(COVER_W / lw, COVER_H / lh)
            w, h = round(lw * s), round(lh * s)
            cover = QRect(x + (COVER_W - w) // 2, top + COVER_H - h, w, h)
            p.drawPixmap(cover, pm)
        else:
            cover = QRect(x, top, COVER_W, COVER_H)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(C["panel_alt3"]))
            p.drawRoundedRect(cover, 4, 4)
            p.setPen(QColor(C["text_dim"]))
            p.drawText(cover, Qt.AlignmentFlag.AlignCenter, "LIVRO")
        p.setPen(QPen(QColor(C["border_soft"]), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(cover.adjusted(0, 0, -1, -1))

        prog = float(index.data(ProgressRole) or 0.0)
        sub_text = index.data(SubRole) or ""
        if prog >= 0.999 and (sub_text == "Lido" or sub_text.endswith(" · Lido")):
            badge = QRectF(cover.right() - 50, cover.top() + 6, 44, 18)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 185))
            p.drawRoundedRect(badge, 9, 9)
            bf = option.font
            bf.setPointSizeF(max(bf.pointSizeF() - 1.5, 7.0))
            bf.setBold(True)
            p.setFont(bf)
            p.setPen(QColor(C["accent_text"]))
            p.drawText(badge, Qt.AlignmentFlag.AlignCenter, "✓ Lido")
            p.setFont(option.font)

        bar = QRectF(x, top + COVER_H + 8, COVER_W, 3)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(C["border_soft"]))
        p.drawRoundedRect(bar, 1.5, 1.5)
        if prog > 0:
            p.setBrush(QColor(C["accent"]))
            p.drawRoundedRect(QRectF(bar.x(), bar.y(), bar.width() * prog, bar.height()), 1.5, 1.5)

        title_rect = QRect(x, int(bar.bottom()) + 8, COVER_W, 34)
        p.setPen(QColor(C["text"]))
        p.setClipRect(title_rect)
        p.drawText(title_rect, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
                                   | Qt.TextFlag.TextWordWrap),
                   index.data(TitleRole) or "")
        p.setClipping(False)

        font = option.font
        font.setPointSizeF(max(font.pointSizeF() - 1.0, 7.0))
        p.setFont(font)
        p.setPen(QColor(C["text_dim"]))
        p.drawText(QRect(x, title_rect.bottom() + 2, COVER_W, 16),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   index.data(SubRole) or "")
        p.restore()


class SortButton(QPushButton):
    """Botão que abre um menu de opções exclusivas (mesmo visual dos menus do app)."""
    chosen = Signal(str)

    def __init__(self, label: str, options, current: str, parent=None):
        super().__init__(parent)
        self.setObjectName("menuButton")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setIcon(icon("chev_down", C["text_dim"]))
        self.setIconSize(QSize(12, 12))
        self._label, self._options, self._current = label, tuple(options), current
        self.clicked.connect(self._popup)
        self._sync_text()

    def current(self) -> str:
        return self._current

    def set_options(self, options, fallback: str):
        self._options = tuple(options)
        if self._current not in self._options:
            self._current = fallback
        self._sync_text()

    def _sync_text(self):
        self.setText(f"{self._label}: {self._current}  ")

    def _popup(self):
        menu = QMenu(self)
        for opt in self._options:
            act = menu.addAction(opt)
            act.setCheckable(True)
            act.setChecked(opt == self._current)
            act.setData(opt)
        act = menu.exec(self.mapToGlobal(QPoint(0, self.height() + 2)))
        if act is not None and act.data() != self._current:
            self._current = act.data()
            self._sync_text()
            self.chosen.emit(self._current)
