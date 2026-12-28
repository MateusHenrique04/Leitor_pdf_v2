"""
ui/library_view.py — tela de biblioteca em grade (capas, progresso, busca).

Substitui a lista de livros da barra lateral. É uma "página" inteira do
QStackedWidget central do app: aparece ao iniciar e quando o usuário clica em
"Biblioteca" (Ctrl+B); escolher um livro volta para a leitura.

Capas: primeira página do PDF, renderizada numa thread de fundo e guardada em
disco (config.COVERS_DIR). Uma capa só é refeita se o arquivo mudar.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import (
    QSize,
    Qt,
    QThreadPool,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QDesktopServices,
    QImage,
    QKeySequence,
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
    QVBoxLayout,
    QWidget,
)

from config import COVERS_DIR, C
from core.covers import set_cover_meta
from ui.icons import icon
from ui.library_cards import (
    _DPR,
    CELL_H,
    CELL_W,
    COVER_H,  # noqa: F401 — re-exportado para compatibilidade (tests/test_covers.py)
    COVER_W,  # noqa: F401
    PathRole,
    ProgressRole,
    SubRole,
    TitleRole,
    render_generated_cover,  # noqa: F401
)
from ui.library_cards import (
    BookDelegate as _BookDelegate,
)
from ui.library_cards import (
    CoverJob as _CoverJob,
)
from ui.library_cards import (
    CoverSignals as _CoverSignals,
)
from ui.library_cards import (
    SortButton as _SortButton,
)
from ui.library_cards import (
    cover_cache_file as _cover_cache_file,
)
from ui.library_cards import (
    save_cover_png as _save_cover_png,
)
from ui.library_cards import (
    scale_cover_image as _scale_cover_image,
)
from ui.topbar import clean_book_title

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
        custom = str(meta.get("custom_title") or "").strip()
        out.append({
            "path": path,
            "title": custom or clean_book_title(Path(path).stem),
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
    title_changed = Signal(str, str)     # (path, titulo_custom) — "" volta ao padrão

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

        add = QPushButton("  Abrir livro…")
        add.setObjectName("ghost")
        add.setIcon(icon("folder", C["text_soft"]))
        add.setIconSize(QSize(15, 15))
        add.setCursor(Qt.CursorShape.PointingHandCursor)
        add.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        add.setToolTip("Abrir livro  (Ctrl+O) — PDF, EPUB, MOBI, XPS, FB2, CBZ — ou arraste para cá")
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
        self._hero_cover.setText("LIVRO")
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
                "Sua biblioteca está vazia.\n"
                "Clique em “Abrir livro…” ou arraste arquivos (PDF, EPUB, MOBI…) para cá."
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
        total = best["total_pages"] or self._page_hint.get(best["path"], 0)
        if total > 0:
            page_info = f"Pág. {best['last_page'] + 1} de {total}"
            shelf = best.get("shelf") or ""
            sub = f"{shelf} · {page_info}" if shelf else page_info
        else:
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
            self._hero_cover.setText("LIVRO")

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
        a_rename = menu.addAction("Renomear título…")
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
        elif act is a_rename:
            cur_title = entry["title"] if entry else ""
            new_title, ok = QInputDialog.getText(
                self, "Renomear título", "Título exibido (vazio restaura o padrão):",
                text=cur_title,
            )
            if ok:
                self.title_changed.emit(path, new_title.strip())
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
