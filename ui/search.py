"""ui/search.py — barra de busca (Ctrl+F) e a lógica de busca no documento."""
from __future__ import annotations

import logging
import threading

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

from config import C
from ui.icons import icon

log = logging.getLogger(__name__)

SEARCH_DEBOUNCE_MS = 250


def _small_button(ic: str, tip: str) -> QPushButton:
    b = QPushButton()
    b.setObjectName("flat")
    b.setIcon(icon(ic, C["text_soft"]))
    b.setIconSize(QSize(15, 15))
    b.setFixedSize(30, 30)
    b.setToolTip(tip)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    return b


class SearchBar(QFrame):
    text_changed = Signal(str)     # já com debounce
    navigate = Signal(int)         # +1 / −1
    result_chosen = Signal(int)    # índice escolhido na lista de prévia
    closed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("searchBar")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 6, 10, 6)
        outer.setSpacing(6)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)

        glass = QLabel()
        glass.setPixmap(icon("search", C["text_dim"]).pixmap(QSize(16, 16)))
        row.addWidget(glass)

        self._edit = QLineEdit()
        self._edit.setPlaceholderText("Buscar no documento…")
        self._edit.setClearButtonEnabled(True)
        row.addWidget(self._edit, 1)

        self._case_btn = QPushButton("Aa")
        self._case_btn.setObjectName("flat")
        self._case_btn.setCheckable(True)
        self._case_btn.setFixedSize(32, 28)
        self._case_btn.setToolTip("Diferenciar maiúsculas e minúsculas")
        self._case_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._case_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._case_btn.toggled.connect(lambda _on: self.text_changed.emit(self.term()))
        row.addWidget(self._case_btn)

        self._list_btn = QPushButton("Lista")
        self._list_btn.setObjectName("flat")
        self._list_btn.setCheckable(True)
        self._list_btn.setFixedHeight(28)
        self._list_btn.setToolTip("Mostrar lista com prévia dos resultados")
        self._list_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._list_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._list_btn.toggled.connect(self._toggle_results_list)
        row.addWidget(self._list_btn)

        self._count = QLabel("")
        self._count.setObjectName("muted")
        self._count.setMinimumWidth(80)
        self._count.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self._count)

        up = _small_button("arrow_up", "Resultado anterior  (Shift+Enter)")
        down = _small_button("arrow_down", "Próximo resultado  (Enter)")
        close = _small_button("close", "Fechar  (Esc)")
        up.clicked.connect(lambda: self.navigate.emit(-1))
        down.clicked.connect(lambda: self.navigate.emit(+1))
        close.clicked.connect(self.closed)
        for b in (up, down, close):
            row.addWidget(b)
        outer.addLayout(row)

        self._results_list = QListWidget()
        self._results_list.setMaximumHeight(150)
        self._results_list.setVisible(False)
        self._results_list.itemClicked.connect(self._on_list_click)
        outer.addWidget(self._results_list)

        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.timeout.connect(lambda: self.text_changed.emit(self._edit.text().strip()))
        self._edit.textChanged.connect(lambda _t: self._debounce.start(SEARCH_DEBOUNCE_MS))
        self._edit.returnPressed.connect(self._on_return)
        self.setVisible(False)

    def _toggle_results_list(self, checked: bool):
        self._results_list.setVisible(checked and self._results_list.count() > 0)

    def _on_list_click(self, item: QListWidgetItem):
        idx = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(idx, int):
            self.result_chosen.emit(idx)

    def set_previews(self, items: list[tuple[int, int, str]]):
        """Recebe lista de `(idx, page_1based, snippet)` para o painel de prévia."""
        self._results_list.clear()
        for idx, page_num, snippet in items[:200]:
            it = QListWidgetItem(f"Pág. {page_num}  —  {snippet}")
            it.setData(Qt.ItemDataRole.UserRole, idx)
            self._results_list.addItem(it)
        self._results_list.setVisible(self._list_btn.isChecked() and self._results_list.count() > 0)

    def highlight_preview_index(self, idx: int):
        if 0 <= idx < self._results_list.count():
            self._results_list.setCurrentRow(idx)

    def _on_return(self):
        from PySide6.QtWidgets import QApplication
        shift = bool(QApplication.keyboardModifiers() & Qt.KeyboardModifier.ShiftModifier)
        self.navigate.emit(-1 if shift else +1)

    def open(self):
        self.setVisible(True)
        self._edit.setFocus()
        self._edit.selectAll()

    def close_bar(self):
        self.setVisible(False)
        self._results_list.setVisible(False)
        self._results_list.clear()
        self._debounce.stop()

    def has_text_focus(self) -> bool:
        return self._edit.hasFocus()

    def term(self) -> str:
        return self._edit.text().strip()

    def case_sensitive(self) -> bool:
        return self._case_btn.isChecked()

    def set_count(self, text: str):
        self._count.setText(text)


class SearchMixin:
    """Lógica da busca. Resultados: lista de {"page": int, "bbox": dict}."""

    def _init_search(self):
        self._search_results: list[dict] = []
        self._search_idx = -1
        self._search_gen = 0

    def _open_search(self):
        self.search_bar.open()

    def _close_search(self):
        self.search_bar.close_bar()
        self._search_gen += 1          # invalida qualquer varredura em andamento
        self._search_results = []
        self._search_idx = -1
        self.search_bar.set_count("")
        self._refresh_search_layer()

    @staticmethod
    def _filter_hits(renderer, page: int, term: str, hits: list[dict], case_sensitive: bool) -> list[dict]:
        if not case_sensitive or not hits:
            return hits
        filtered = []
        for b in hits:
            snippet = renderer.text_in_rect(page, b["x0"], b["y0"], b["x1"], b["y1"])
            if term in snippet:
                filtered.append(b)
        return filtered

    def _do_search(self, term: str):
        """A página atual responde na hora; o resto do documento é varrido
        em segundo plano."""
        self._search_gen += 1
        gen = self._search_gen
        self._search_results = []
        self._search_idx = -1
        self.search_bar.set_count("")
        if not term or not self.renderer:
            self._refresh_search_layer()
            return
        case_sensitive = self.search_bar.case_sensitive()
        here = []
        try:
            hits = self.renderer.search_text(self.current_page, term)
            for bbox in self._filter_hits(self.renderer, self.current_page, term, hits, case_sensitive):
                here.append({"page": self.current_page, "bbox": bbox})
        except Exception as e:
            log.debug("Busca na página atual falhou: %s", e)
        self._search_results = here
        self._refresh_search_layer()
        threading.Thread(
            target=self._search_all_pages,
            args=(term, self.current_page, gen, self.renderer, case_sensitive),
            daemon=True,
        ).start()

    def _search_all_pages(self, term: str, skip_page: int, gen: int, renderer,
                          case_sensitive: bool = False):
        """Roda em background: varre as demais páginas e entrega por sinal."""
        results = []
        for p in range(renderer.total):
            if gen != self._search_gen or not self._alive:
                return
            if p == skip_page:
                continue
            try:
                hits = self._filter_hits(renderer, p, term, renderer.search_text(p, term), case_sensitive)
            except Exception:
                hits = []
            results.extend({"page": p, "bbox": b} for b in hits)
        self.sig_search_done.emit(gen, results)

    def _on_search_done(self, gen: int, results: list):
        if gen != self._search_gen:
            return
        merged = self._search_results + results
        merged.sort(key=lambda r: (r["page"], r["bbox"]["y0"], r["bbox"]["x0"]))
        self._search_results = merged
        if not merged:
            self.search_bar.set_count("sem resultados")
            self.search_bar.set_previews([])
            self._refresh_search_layer()
            return
        previews = []
        if self.renderer:
            for i, r in enumerate(merged[:200]):
                b = r["bbox"]
                # Expande a caixa horizontalmente para pegar contexto da linha
                ctx = self.renderer.text_in_rect(
                    r["page"], max(0.0, b["x0"] - 140), max(0.0, b["y0"] - 4),
                    b["x1"] + 180, b["y1"] + 4,
                )
                previews.append((i, r["page"] + 1, ctx[:90] or self.search_bar.term()))
        self.search_bar.set_previews(previews)
        # Começa no primeiro resultado da página atual ou, se não houver,
        # no próximo à frente — sem arrancar o leitor de onde ele está
        # enquanto digita.
        start = next((i for i, r in enumerate(merged) if r["page"] >= self.current_page), 0)
        self._search_idx = start
        self._update_search_count()
        self.search_bar.highlight_preview_index(start)
        self._jump_to_search_result(start)

    def _on_search_result_chosen(self, idx: int):
        if not (0 <= idx < len(self._search_results)):
            return
        self._search_idx = idx
        self._update_search_count()
        self.search_bar.highlight_preview_index(idx)
        self._jump_to_search_result(idx)

    def _update_search_count(self):
        n = len(self._search_results)
        self.search_bar.set_count(f"{self._search_idx + 1} / {n}" if n else "sem resultados")

    def _search_navigate(self, delta: int):
        if not self._search_results:
            return
        n = len(self._search_results)
        self._search_idx = (self._search_idx + delta) % n
        self._update_search_count()
        self._jump_to_search_result(self._search_idx)

    def _refresh_search_layer(self):
        """Pinta os resultados da página atual (ou das páginas visíveis no
        modo contínuo): o selecionado em laranja, os demais em amarelo."""
        if getattr(self.view, "scroll_mode", "pagina") == "continuo":
            first, last = self.view.visible_page_range()
            visible = range(max(0, first - 1), last + 2)
        else:
            visible = (self.current_page,)
        rects = []
        for i, r in enumerate(self._search_results):
            if r["page"] not in visible:
                continue
            rects.append({
                **r["bbox"],
                "page": r["page"],
                "color": C["warn"] if i == self._search_idx else C["search"],
                "opacity": 0.55,
            })
        self.view.set_search_highlights(rects)

    def _jump_to_search_result(self, idx: int):
        if not self._search_results or not (0 <= idx < len(self._search_results)):
            return
        result = self._search_results[idx]
        bbox = result["bbox"]
        if result["page"] != self.current_page:
            # É navegação: troca de página e a leitura recomeça dali. O
            # foco no resultado é aplicado quando a página aparece, e o
            # auto-scroll da leitura fica quieto até o próximo comando do
            # usuário — senão ele puxava a tela de volta para o topo.
            if hasattr(self, "_record_nav_jump"):
                self._record_nav_jump()
            self._pending_focus_y = (bbox["y0"] + bbox["y1"]) / 2.0
            self.current_page = result["page"]
            self.current_chunk_idx = 0
            self._restart_loop()
            self._follow_suppressed = True
        else:
            self._refresh_search_layer()
            self.view.focus_rect(bbox)
