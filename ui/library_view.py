"""
ui/library_view.py — tela de biblioteca em grade (capas, progresso, busca).

Substitui a lista de livros da barra lateral. É uma "página" inteira do
QStackedWidget central do app: aparece ao iniciar e quando o usuário clica em
"Biblioteca" (Ctrl+B); escolher um livro volta para a leitura.

Capas: primeira página do PDF, renderizada numa thread de fundo e guardada em
disco (config.COVERS_DIR). Uma capa só é refeita se o arquivo mudar.
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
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
    QThreadPool,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QFont,
    QImage,
    QKeySequence,
    QLinearGradient,
    QPainter,
    QPen,
    QPixmap,
    QShortcut,
)
from PySide6.QtWidgets import (
    QButtonGroup,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListView,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QStyle,
    QStyledItemDelegate,
    QVBoxLayout,
    QWidget,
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

SORTS = ("Recentes", "Título", "Progresso")
FILTERS = ("Todos", "Lendo", "Lidos")


# ──────────────────────────────────────────────────────────────────
# Dados
# ──────────────────────────────────────────────────────────────────

def entries_from_library(books: dict) -> list[dict]:
    """Converte `data.library.all_books()` (chave = caminho) em entradas da grade.
    Registros cujo arquivo não existe mais são omitidos."""
    out = []
    for path, meta in books.items():
        if not os.path.exists(path):
            continue
        out.append({
            "path": path,
            "title": clean_book_title(Path(path).stem),
            "last_page": int(meta.get("last_page", 0) or 0),
            "total_pages": int(meta.get("total_pages", 0) or 0),
            "finished": bool(meta.get("finished", False)),
            "updated_at": int(meta.get("updated_at", 0) or 0),
            "shelf": str(meta.get("shelf") or "").strip(),
        })
    return out


def _progress(e: dict) -> float:
    if e["finished"]:
        return 1.0
    total = e["total_pages"]
    return min(1.0, e["last_page"] / total) if total > 0 else 0.0


# ──────────────────────────────────────────────────────────────────
# Capas (detecção + arte procedural em thread de fundo)
# ──────────────────────────────────────────────────────────────────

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


def _cover_cache_file(path: str) -> Path:
    return _core_cover_cache_file(path, COVERS_DIR)


def _save_cover_png(cache: Path, img: QImage) -> None:
    try:
        COVERS_DIR.mkdir(parents=True, exist_ok=True)
        img.save(str(cache), "PNG")
    except Exception:
        pass


def _scale_cover_image(img: QImage) -> QImage:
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

        # Fundo com gradiente diagonal
        grad = QLinearGradient(0, 0, w, h)
        grad.setColorAt(0.0, top_col)
        grad.setColorAt(1.0, bot_col)
        p.fillRect(0, 0, w, h, grad)

        # Arte geométrica sutil ao fundo
        soft_accent = QColor(accent)
        soft_accent.setAlpha(36)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(soft_accent)
        if motif == 0:
            # Arcos concêntricos no canto inferior direito
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(soft_accent, 3.0))
            for r in (90, 145, 200, 255):
                p.drawEllipse(QPoint(w + 20, h + 10), r, r)
        elif motif == 1:
            # Círculo/lua minimalista deslocado
            p.drawEllipse(QPoint(int(w * 0.78), int(h * 0.28)), 88, 88)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(soft_accent, 2.0))
            p.drawEllipse(QPoint(int(w * 0.78), int(h * 0.28)), 108, 108)
        elif motif == 2:
            # Linhas diagonais finas
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(soft_accent, 2.0))
            for offset in range(-h, w + h, 34):
                p.drawLine(offset, 0, offset - 120, h)
        else:
            # Faixa geométrica + losango sutil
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

        # Lombada sutil à esquerda
        spine = QLinearGradient(0, 0, 18, 0)
        spine.setColorAt(0.0, QColor(0, 0, 0, 95))
        spine.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.fillRect(0, 0, 18, h, spine)

        # Moldura interna fina
        frame_col = QColor(accent)
        frame_col.setAlpha(115)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(frame_col, 1.5))
        p.drawRect(QRectF(22, 22, w - 44, h - 44))

        # Etiqueta superior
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

        # Linha divisória abaixo da etiqueta
        p.setPen(QPen(frame_col, 1.5))
        p.drawLine(38, 76, 98, 76)

        # Título principal (tamanho adaptativo)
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

        # Linha de acento inferior
        p.setPen(QPen(accent, 3.0))
        p.drawLine(38, h - 86, 86, h - 86)

        # Autor (se disponível)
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


class _CoverSignals(QObject):
    ready = Signal(str, QImage, int)     # caminho, capa (nula se falhou), nº de páginas


class _CoverJob(QRunnable):
    def __init__(self, path: str, signals: _CoverSignals, mode: str = "auto"):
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
                    raise ValueError("PDF sem capa disponível")
                pages = doc.page_count
                cache = _cover_cache_file(self._path)

                if self._mode == "auto":
                    if cache.exists():
                        img = QImage(str(cache))
                    if img.isNull():
                        page = doc[0]
                        if looks_like_cover(page):
                            img = _render_pdf_first_page(page)
                            _save_cover_png(cache, img)
                            set_cover_meta(
                                self._path,
                                mode="auto",
                                source="first_page",
                                covers_dir=COVERS_DIR,
                            )
                        else:
                            meta = extract_book_meta(doc, fallback_title)
                            img = render_generated_cover(meta["title"], meta["author"])
                            _save_cover_png(cache, img)
                            set_cover_meta(
                                self._path,
                                mode="auto",
                                source="generated",
                                covers_dir=COVERS_DIR,
                            )

                elif self._mode == "first_page":
                    img = _render_pdf_first_page(doc[0])
                    _save_cover_png(cache, img)
                    set_cover_meta(
                        self._path,
                        mode="first_page",
                        source="first_page",
                        covers_dir=COVERS_DIR,
                    )

                elif self._mode == "generated":
                    meta = extract_book_meta(doc, fallback_title)
                    img = render_generated_cover(meta["title"], meta["author"])
                    _save_cover_png(cache, img)
                    set_cover_meta(
                        self._path,
                        mode="generated",
                        source="generated",
                        covers_dir=COVERS_DIR,
                    )
        except Exception:
            img = QImage()
        self._signals.ready.emit(self._path, img, pages)


# ──────────────────────────────────────────────────────────────────
# Delegate: desenha capa + barra de progresso + título + subtítulo
# ──────────────────────────────────────────────────────────────────

class _BookDelegate(QStyledItemDelegate):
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

        # capa (alinhada à base da área reservada, centrada na horizontal)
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
            p.drawText(cover, Qt.AlignmentFlag.AlignCenter, "PDF")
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

        # progresso
        bar = QRectF(x, top + COVER_H + 8, COVER_W, 3)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(C["border_soft"]))
        p.drawRoundedRect(bar, 1.5, 1.5)
        if prog > 0:
            p.setBrush(QColor(C["accent"]))
            p.drawRoundedRect(QRectF(bar.x(), bar.y(), bar.width() * prog, bar.height()), 1.5, 1.5)

        # título (até 2 linhas, o excedente é cortado)
        title_rect = QRect(x, int(bar.bottom()) + 8, COVER_W, 34)
        p.setPen(QColor(C["text"]))
        p.setClipRect(title_rect)
        p.drawText(title_rect, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
                                   | Qt.TextFlag.TextWordWrap),
                   index.data(TitleRole) or "")
        p.setClipping(False)

        # subtítulo
        font = option.font
        font.setPointSizeF(max(font.pointSizeF() - 1.0, 7.0))
        p.setFont(font)
        p.setPen(QColor(C["text_dim"]))
        p.drawText(QRect(x, title_rect.bottom() + 2, COVER_W, 16),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   index.data(SubRole) or "")
        p.restore()


class _SortButton(QPushButton):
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


# ──────────────────────────────────────────────────────────────────
# Tela
# ──────────────────────────────────────────────────────────────────

class LibraryView(QWidget):
    book_selected = Signal(str)
    open_file_requested = Signal()
    remove_requested = Signal(str)
    back_requested = Signal()            # "Continuar lendo"
    files_dropped = Signal(list)         # PDFs arrastados para a janela
    stats_requested = Signal()           # Estatísticas de leitura
    shelf_changed = Signal(str, str)     # (path, nome_estante) — "" remove da estante

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("library")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setAcceptDrops(True)

        self._entries: list[dict] = []
        self._items: dict[str, QListWidgetItem] = {}
        self._covers: dict[str, QPixmap] = {}
        self._page_hint: dict[str, int] = {}     # nº de páginas lido do PDF (livros nunca abertos)
        self._pending: set[str] = set()          # capas em processamento
        self._failed: set[str] = set()           # PDFs sem capa (protegidos/corrompidos)
        self._filter = "Todos"

        # Uma thread só: o PyMuPDF não é seguro para uso concorrente.
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)
        self._signals = _CoverSignals()
        self._signals.ready.connect(self._on_cover)

        # ── cabeçalho ───────────────────────────────────
        title = QLabel("Livros")
        title.setObjectName("libTitle")
        self._count = QLabel("")
        self._count.setObjectName("muted")

        stats_btn = QPushButton("Estatísticas")
        stats_btn.setObjectName("ghost")
        stats_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        stats_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        stats_btn.setToolTip("Ver tempo total lido e histórico de sessões")
        stats_btn.clicked.connect(self.stats_requested)

        head = QHBoxLayout()
        head.setSpacing(10)
        head.addWidget(title)
        head.addWidget(self._count, 0, Qt.AlignmentFlag.AlignBottom)
        head.addStretch(1)
        head.addWidget(stats_btn)

        seg = QFrame()
        seg.setObjectName("segmented")
        seg_lay = QHBoxLayout(seg)
        seg_lay.setContentsMargins(2, 2, 2, 2)
        seg_lay.setSpacing(2)
        group = QButtonGroup(self)
        group.setExclusive(True)
        for name in FILTERS:
            b = QPushButton(name)
            b.setObjectName("seg")
            b.setCheckable(True)
            b.setMinimumWidth(72)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setChecked(name == self._filter)
            b.clicked.connect(lambda _=False, n=name: self._set_filter(n))
            group.addButton(b)
            seg_lay.addWidget(b)

        self._sort = _SortButton("Ordenar", SORTS, SORTS[0])
        self._sort.chosen.connect(lambda _s: self._rebuild())

        self._shelf_filter = _SortButton("Estante", ("Todas", "Sem estante"), "Todas")
        self._shelf_filter.chosen.connect(lambda _s: self._rebuild())

        self._search = QLineEdit()
        self._search.setPlaceholderText("Buscar livro…  (Ctrl+F)")
        self._search.setClearButtonEnabled(True)
        self._search.setFixedWidth(240)
        self._search.textChanged.connect(lambda _t: self._rebuild())

        add = QPushButton("  Abrir PDF…")
        add.setObjectName("ghost")
        add.setIcon(icon("folder", C["text_soft"]))
        add.setIconSize(QSize(15, 15))
        add.setCursor(Qt.CursorShape.PointingHandCursor)
        add.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        add.setToolTip("Abrir PDF  (Ctrl+O) — ou arraste arquivos para cá")
        add.clicked.connect(self.open_file_requested)

        tools = QHBoxLayout()
        tools.setSpacing(10)
        tools.addWidget(seg)
        tools.addWidget(self._shelf_filter)
        tools.addWidget(self._sort)
        tools.addStretch(1)
        tools.addWidget(self._search)
        tools.addWidget(add)

        # ── grade ───────────────────────────────────────
        self._list = QListWidget()
        self._list.setObjectName("bookGrid")
        self._list.setViewMode(QListView.ViewMode.IconMode)
        self._list.setResizeMode(QListView.ResizeMode.Adjust)
        self._list.setMovement(QListView.Movement.Static)
        self._list.setWrapping(True)
        self._list.setUniformItemSizes(True)
        self._list.setGridSize(QSize(CELL_W, CELL_H))
        self._list.setSpacing(0)
        self._list.setMouseTracking(True)
        self._list.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self._list.verticalScrollBar().setSingleStep(32)
        self._list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._list.setItemDelegate(_BookDelegate(self._list))
        self._list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._list.itemClicked.connect(self._activate)
        self._list.itemActivated.connect(self._activate)     # Enter no teclado
        self._list.customContextMenuRequested.connect(self._context_menu)

        self._empty = QLabel()
        self._empty.setObjectName("muted")
        self._empty.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # ── card "Continuar lendo" ──────────────────────
        self._hero_path: str | None = None
        self._hero = QFrame()
        self._hero.setObjectName("heroCard")
        self._hero.setStyleSheet(
            f"QFrame#heroCard {{ background: {C['panel_alt']};"
            f" border: 1px solid {C['border_soft']}; border-radius: 12px; }}"
        )
        hl = QHBoxLayout(self._hero)
        hl.setContentsMargins(16, 14, 20, 14)
        hl.setSpacing(16)
        self._hero_cover = QLabel()
        self._hero_cover.setFixedSize(58, 78)
        self._hero_cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._hero_cover.setStyleSheet(
            f"background: {C['panel_alt3']}; border-radius: 4px; color: {C['text_dim']};")
        self._hero_cover.setText("PDF")
        hl.addWidget(self._hero_cover)

        hinfo = QVBoxLayout()
        hinfo.setSpacing(4)
        eyebrow = QLabel("CONTINUAR LENDO")
        eyebrow.setStyleSheet(
            f"color: {C['accent_text']}; font-size: 10px; font-weight: 700; letter-spacing: 0.6px;")
        self._hero_title = QLabel("")
        self._hero_title.setStyleSheet("font-size: 15px; font-weight: 700;")
        self._hero_sub = QLabel("")
        self._hero_sub.setObjectName("muted")
        self._hero_bar = QProgressBar()
        self._hero_bar.setObjectName("bookProgress")
        self._hero_bar.setTextVisible(False)
        self._hero_bar.setRange(0, 1000)
        self._hero_bar.setMaximumWidth(420)
        self._hero_bar.setFixedHeight(4)
        hinfo.addWidget(eyebrow)
        hinfo.addWidget(self._hero_title)
        hinfo.addWidget(self._hero_sub)
        hinfo.addWidget(self._hero_bar)
        hl.addLayout(hinfo, 1)

        hero_btn = QPushButton("  Continuar")
        hero_btn.setObjectName("primary")
        hero_btn.setIcon(icon("play", C["on_accent"]))
        hero_btn.setIconSize(QSize(13, 13))
        hero_btn.setFixedSize(138, 36)
        hero_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        hero_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        hero_btn.clicked.connect(
            lambda: self._hero_path and self.book_selected.emit(self._hero_path))
        hl.addWidget(hero_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        self._hero.hide()

        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 20, 28, 8)
        lay.setSpacing(14)
        lay.addLayout(head)
        lay.addWidget(self._hero)
        lay.addLayout(tools)
        lay.addWidget(self._list, 1)
        lay.addWidget(self._empty, 1)

        # Ctrl+F só vale enquanto esta tela está visível.
        sc = QShortcut(QKeySequence("Ctrl+F"), self)
        sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        sc.activated.connect(self.focus_search)

    # — API ——————————————————————————————————————————————
    def set_books(self, entries: list[dict]):
        self._entries = entries
        shelves = sorted(
            {e["shelf"] for e in entries if e.get("shelf")},
            key=str.casefold,
        )
        opts = ["Todas", *shelves, "Sem estante"]
        self._shelf_filter.set_options(opts, "Todas")
        self._rebuild()

    def set_current_book(self, title: str | None):
        """Mantido por compatibilidade; o card 'Continuar lendo' substituiu o botão."""
        pass

    def focus_search(self):
        self._search.setFocus()
        self._search.selectAll()

    # — filtro / ordenação ————————————————————————————————
    def _set_filter(self, name: str):
        self._filter = name
        self._rebuild()

    def _visible_entries(self) -> list[dict]:
        q = self._search.text().strip().lower()
        selected_shelf = self._shelf_filter.current()
        res = []
        for e in self._entries:
            if q and q not in e["title"].lower():
                continue
            if self._filter == "Lendo" and e["finished"]:
                continue
            if self._filter == "Lidos" and not e["finished"]:
                continue
            shelf = e.get("shelf") or ""
            if selected_shelf == "Sem estante" and shelf:
                continue
            if selected_shelf not in ("Todas", "Sem estante") and shelf != selected_shelf:
                continue
            res.append(e)
        key = self._sort.current()
        if key == "Título":
            res.sort(key=lambda e: e["title"].lower())
        elif key == "Progresso":
            res.sort(key=lambda e: (-_progress(e), e["title"].lower()))
        else:
            res.sort(key=lambda e: (-e["updated_at"], e["title"].lower()))
        return res

    def _subtitle(self, e: dict) -> str:
        if e["finished"]:
            base = "Lido"
        else:
            total = e["total_pages"] or self._page_hint.get(e["path"], 0)
            if total <= 0:
                base = ""
            elif e["last_page"] > 0:
                base = f"Pág. {e['last_page'] + 1} de {total}"
            else:
                base = f"{total} páginas"
        shelf = e.get("shelf") or ""
        if shelf and base:
            return f"{shelf} · {base}"
        return shelf or base

    def _rebuild(self):
        scroll = self._list.verticalScrollBar().value()
        self._list.clear()
        self._items.clear()
        entries = self._visible_entries()
        n = len(entries)
        self._count.setText(f"{n} livro" + ("" if n == 1 else "s"))
        if not entries:
            self._empty.setText(
                "Sua biblioteca está vazia.\nClique em “Abrir PDF…” ou arraste arquivos para cá."
                if not self._entries else "Nenhum livro encontrado.")
        self._empty.setVisible(not entries)
        self._list.setVisible(bool(entries))
        for e in entries:
            it = QListWidgetItem()
            it.setToolTip(e["title"])
            it.setData(PathRole, e["path"])
            it.setData(TitleRole, e["title"])
            it.setData(ProgressRole, _progress(e))
            it.setData(SubRole, self._subtitle(e))
            it.setSizeHint(QSize(CELL_W, CELL_H))
            pm = self._covers.get(e["path"])
            if pm is not None:
                it.setData(Qt.ItemDataRole.DecorationRole, pm)
            self._list.addItem(it)
            self._items[e["path"]] = it
            self._request_cover(e["path"], bool(e["total_pages"]))
        self._update_hero()
        self._list.verticalScrollBar().setValue(scroll)

    def _update_hero(self):
        q = self._search.text().strip()
        unfinished = [e for e in self._entries if not e["finished"]]
        if q or not unfinished:
            self._hero_path = None
            self._hero.hide()
            return
        best = max(unfinished, key=lambda e: e["updated_at"])
        self._hero_path = best["path"]
        self._hero_title.setText(best["title"])
        prog = _progress(best)
        pct = int(round(prog * 100))
        sub = self._subtitle(best)
        self._hero_sub.setText(f"{sub}  ·  {pct}%" if sub else f"{pct}%")
        self._hero_bar.setValue(int(prog * 1000))
        self._sync_hero_cover()
        self._hero.show()

    def _sync_hero_cover(self):
        pm = self._covers.get(self._hero_path) if self._hero_path else None
        if pm is not None and not pm.isNull():
            scaled = pm.scaled(58 * int(_DPR), 78 * int(_DPR),
                               Qt.AspectRatioMode.KeepAspectRatio,
                               Qt.TransformationMode.SmoothTransformation)
            scaled.setDevicePixelRatio(_DPR)
            self._hero_cover.setPixmap(scaled)
        else:
            self._hero_cover.clear()
            self._hero_cover.setText("PDF")

    # — capas ——————————————————————————————————————————————
    def _request_cover(self, path: str, pages_known: bool, mode: str = "auto"):
        if mode == "auto":
            if path in self._pending or path in self._failed:
                return
            if path in self._covers and (pages_known or path in self._page_hint):
                return
        else:
            self._failed.discard(path)
        self._pending.add(path)
        self._pool.start(_CoverJob(path, self._signals, mode=mode))

    def _choose_custom_cover(self, path: str):
        img_path, _ = QFileDialog.getOpenFileName(
            self,
            "Escolher imagem de capa",
            "",
            "Imagens (*.png *.jpg *.jpeg *.webp)",
        )
        if not img_path:
            return
        img = QImage(img_path)
        if img.isNull():
            QMessageBox.warning(
                self, "Imagem inválida", "Não foi possível abrir a imagem selecionada."
            )
            return
        img = _scale_cover_image(img)
        try:
            cache = _cover_cache_file(path)
            _save_cover_png(cache, img)
            set_cover_meta(path, mode="custom", source="custom", covers_dir=COVERS_DIR)
        except Exception:
            pass
        self._failed.discard(path)
        self._on_cover(path, img, self._page_hint.get(path, 0))

    def _on_cover(self, path: str, img: QImage, pages: int):
        self._pending.discard(path)
        if img.isNull():
            self._failed.add(path)
            return
        pm = QPixmap.fromImage(img)
        pm.setDevicePixelRatio(_DPR)
        self._covers[path] = pm
        if path == self._hero_path:
            self._sync_hero_cover()
        if pages:
            self._page_hint[path] = pages
        it = self._items.get(path)
        if it is None:                       # filtrado/reconstruído nesse meio tempo
            return
        it.setData(Qt.ItemDataRole.DecorationRole, pm)
        e = next((x for x in self._entries if x["path"] == path), None)
        if e is not None:
            it.setData(SubRole, self._subtitle(e))
        self._list.update(self._list.indexFromItem(it))

    # — interação ———————————————————————————————————————————
    def _activate(self, it: QListWidgetItem):
        if self.isVisible():                 # clique + activated podem chegar juntos
            self.book_selected.emit(it.data(PathRole))

    def _context_menu(self, pos):
        it = self._list.itemAt(pos)
        if it is None:
            return
        path = it.data(PathRole)
        entry = next((e for e in self._entries if e["path"] == path), None)
        current_shelf = (entry.get("shelf") if entry else "") or ""
        shelves = sorted(
            {e["shelf"] for e in self._entries if e.get("shelf")},
            key=str.casefold,
        )

        menu = QMenu(self)
        a_open = menu.addAction("Abrir")
        a_dir = menu.addAction("Mostrar na pasta")

        cover_menu = menu.addMenu("Capa")
        a_cover_gen = cover_menu.addAction("Gerar capa estilizada")
        a_cover_custom = cover_menu.addAction("Escolher imagem…")
        a_cover_pdf = cover_menu.addAction("Usar 1ª página")

        shelf_menu = menu.addMenu("Mover para estante")
        shelf_actions = {}
        for name in shelves:
            act_s = shelf_menu.addAction(name)
            act_s.setCheckable(True)
            act_s.setChecked(name == current_shelf)
            shelf_actions[act_s] = name
        if shelves:
            shelf_menu.addSeparator()
        a_new_shelf = shelf_menu.addAction("Nova estante…")
        a_clear_shelf = shelf_menu.addAction("Sem estante")
        a_clear_shelf.setEnabled(bool(current_shelf))

        menu.addSeparator()
        a_rm = menu.addAction("Remover da biblioteca")
        act = menu.exec(self._list.viewport().mapToGlobal(pos))
        if act is a_open:
            self.book_selected.emit(path)
        elif act is a_dir:
            _reveal_in_folder(path)
        elif act is a_cover_custom:
            self._choose_custom_cover(path)
        elif act is a_cover_gen:
            self._request_cover(path, True, mode="generated")
        elif act is a_cover_pdf:
            self._request_cover(path, True, mode="first_page")
        elif act in shelf_actions:
            self.shelf_changed.emit(path, shelf_actions[act])
        elif act is a_new_shelf:
            name, ok = QInputDialog.getText(self, "Nova estante", "Nome da estante:")
            if ok and name.strip():
                self.shelf_changed.emit(path, name.strip())
        elif act is a_clear_shelf:
            self.shelf_changed.emit(path, "")
        elif act is a_rm:
            self.remove_requested.emit(path)

    # — arrastar e soltar ——————————————————————————————————————
    @staticmethod
    def _dropped_pdfs(event) -> list[str]:
        from config import SUPPORTED_EXTENSIONS
        paths = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
        return [p for p in paths if p.lower().endswith(SUPPORTED_EXTENSIONS)]

    def dragEnterEvent(self, event):
        if self._dropped_pdfs(event):
            event.acceptProposedAction()

    def dropEvent(self, event):
        pdfs = self._dropped_pdfs(event)
        if pdfs:
            event.acceptProposedAction()
            self.files_dropped.emit(pdfs)


def _reveal_in_folder(path: str):
    target = os.path.abspath(path)
    parent = str(Path(target).parent)
    try:
        if sys.platform == "win32":
            if os.path.exists(target):
                # String direta (shell=False): evita que list2cmdline coloque aspas
                # antes de "/select,", o que faz o explorer abrir a pasta padrão.
                subprocess.Popen(f'explorer /select,"{target}"')
            elif os.path.isdir(parent):
                QDesktopServices.openUrl(QUrl.fromLocalFile(parent))
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", target])
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(parent))
    except Exception:
        QDesktopServices.openUrl(QUrl.fromLocalFile(parent))
