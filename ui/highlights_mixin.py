import logging
import os
from pathlib import Path

from PySide6.QtCore import QPoint
from PySide6.QtGui import QCursor, QGuiApplication, QKeySequence
from PySide6.QtWidgets import QFileDialog, QInputDialog, QMenu, QMessageBox

import data.highlights as highlights
from config import CHUNK_HIGHLIGHT_OPACITY, DEFAULT_HIGHLIGHT_COLOR, HIGHLIGHT_COLORS, C
from core.word_sync import merge_rects_by_line, word_bboxes
from ui.icons import icon
from ui.widgets import ask_yes_no

log = logging.getLogger(__name__)


class HighlightsMixin:
    # ──────────────────────────────────────────────────────────────
    # Grifos permanentes (manuais)
    # ──────────────────────────────────────────────────────────────

    def _on_selection(self, selection, global_pos: QPoint):
        """Menu de cores junto à seleção recém-feita."""
        path = self.current_path
        if not self.renderer or not path:
            self.view.clear_selection()
            return
        if self.view.mark_mode:      # modo grifar: aplica direto, sem menu
            self.view.clear_selection()
            self._create_highlight(path, selection, self._highlight_color_hex)
            return
        menu = QMenu(self)
        current = menu.addAction("Grifar com a cor atual")
        current.setShortcut(QKeySequence("Ctrl+Shift+H"))
        current.triggered.connect(
            lambda: self._create_highlight(path, selection, self._highlight_color_hex))
        menu.addSeparator()
        for label, color in HIGHLIGHT_COLORS.items():
            action = menu.addAction(icon("dot", color), label.split(" ", 1)[-1])
            action.triggered.connect(
                lambda _=False, c=color: self._create_highlight(path, selection, c))
        menu.addSeparator()
        menu.addAction("Traduzir seleção").triggered.connect(
            lambda: self._on_translate_click(selection.text, global_pos))
        menu.addAction("Copiar texto").triggered.connect(
            lambda: QGuiApplication.clipboard().setText(selection.text))
        menu.addAction("Cancelar")
        menu.aboutToHide.connect(self.view.clear_selection)
        menu.aboutToHide.connect(menu.deleteLater)
        menu.popup(global_pos)

    def _create_highlight(self, path: str, selection, color: str):
        try:
            new_id = highlights.add_text_highlight(
                path, selection.page + 1, selection.text, selection.spans, color=color)
        except OSError as e:
            QMessageBox.critical(self, "Grifo não salvo", str(e))
            return
        self._refresh_saved_highlights()
        self.transport.show_status("Grifo criado" if new_id else "Trecho já grifado", False)

    def _undo_highlight(self):
        if not self.current_path:
            return
        try:
            done = highlights.undo(self.current_path)
        except OSError as e:
            QMessageBox.critical(self, "Não foi possível desfazer", str(e))
            return
        self._refresh_saved_highlights()
        self.transport.show_status("Alteração desfeita" if done else "Nada para desfazer", False)

    def _migrate_highlights(self):
        try:
            highlights.migrate_book(self.current_path, self.renderer.text_in_rect)
        except OSError as e:
            QMessageBox.warning(self, "Grifos antigos", str(e))

    def _highlight_at(self, x: float, y: float, page: int | None = None) -> dict | None:
        if not self.current_path:
            return None
        pg = self.current_page if page is None else page
        for h in reversed(highlights.get(self.current_path, pg + 1)):
            if any(s["x0"] <= x <= s["x1"] and s["y0"] <= y <= s["y1"]
                   for s in h.get("spans") or [h]):
                return h
        return None

    def _on_page_click(self, x: float, y: float, global_pos: QPoint):
        """Clique num grifo edita; fora dele abre o dicionário."""
        pg = self.view.last_event_page
        h = self._highlight_at(x, y, pg)
        if h:
            self._open_highlight_menu(h, x, y, global_pos, pg)
        else:
            self._on_word_click(x, y, global_pos, pg)

    def _on_right_click(self, x: float, y: float):
        pg = self.view.last_event_page
        h = self._highlight_at(x, y, pg)
        if h:
            self._open_highlight_menu(h, x, y, QCursor.pos(), pg)
            return
        if not self.renderer:
            return
        global_pos = QCursor.pos()
        word = self.renderer.word_at(pg, x, y)
        menu = QMenu(self)
        menu.addAction("▶ Ler a partir daqui").triggered.connect(
            lambda: self._read_from_point(pg, x, y)
        )
        if word:
            menu.addSeparator()
            menu.addAction(f'Ver definição de "{word}"').triggered.connect(
                lambda: self._on_word_click(x, y, global_pos, pg)
            )
            menu.addAction(f'Corrigir pronúncia de "{word}"…').triggered.connect(
                lambda: self._tools.open_pronunciation(word)
            )
        menu.aboutToHide.connect(menu.deleteLater)
        menu.popup(global_pos)

    def _highlight_text(self, page: int, h: dict) -> str:
        if h.get("text"):
            return h["text"]
        if not self.renderer:
            return ""
        return self.renderer.text_in_rect(page - 1, h["x0"], h["y0"], h["x1"], h["y1"])

    def _open_highlight_menu(self, h: dict, x: float, y: float, global_pos: QPoint,
                             page_idx: int | None = None):
        pg = self.current_page if page_idx is None else page_idx
        path, page, hid = self.current_path, pg + 1, h["id"]
        text = self._highlight_text(page, h)
        menu = QMenu(self)
        for label, color in HIGHLIGHT_COLORS.items():
            action = menu.addAction(icon("dot", color), label.split(" ", 1)[-1])
            action.setCheckable(True)
            action.setChecked(h.get("color") == color)
            action.triggered.connect(
                lambda _=False, c=color: self._update_highlight(path, page, hid, color=c))
        menu.addSeparator()
        note = h.get("note", "")
        menu.addAction("Editar nota…" if note else "Adicionar nota…").triggered.connect(
            lambda: self._edit_note(path, page, hid, note))
        tags = h.get("tags") or []
        menu.addAction("Editar tags…" if tags else "Adicionar tags…").triggered.connect(
            lambda: self._edit_tags(path, page, hid, tags))
        menu.addAction("Ver definição").triggered.connect(
            lambda: self._on_word_click(x, y, global_pos, pg))
        menu.addAction("Traduzir trecho").triggered.connect(
            lambda: self._on_translate_click(text, global_pos))
        menu.addAction("Copiar texto").triggered.connect(
            lambda: QGuiApplication.clipboard().setText(text))
        menu.addSeparator()
        menu.addAction("Remover grifo").triggered.connect(
            lambda: self._remove_highlight(path, page, hid))
        self.view.show_selection(
            [{**s, "page": pg} for s in (h.get("spans") or [h])])
        menu.aboutToHide.connect(self.view.clear_selection)
        menu.aboutToHide.connect(menu.deleteLater)
        menu.popup(global_pos)

    def _update_highlight(self, path: str, page: int, hid: str, **changes):
        try:
            highlights.update(path, page, hid, **changes)
        except OSError as e:
            QMessageBox.critical(self, "Grifo não salvo", str(e))
        self._refresh_saved_highlights()

    def _edit_note(self, path: str, page: int, hid: str, note: str):
        new, ok = QInputDialog.getMultiLineText(self, "Nota do grifo", "Nota:", note)
        if ok:
            self._update_highlight(path, page, hid, note=new.strip())

    def _edit_tags(self, path: str, page: int, hid: str, tags: list[str]):
        current = ", ".join(tags)
        new, ok = QInputDialog.getText(
            self, "Tags do grifo", "Tags separadas por vírgula (ex.: resumo, prova):", text=current
        )
        if ok:
            self._update_highlight(path, page, hid, tags=new)

    def _remove_highlight(self, path: str, page: int, hid: str):
        if not ask_yes_no(self, "Remover grifo", "Remover este grifo?"):
            return
        try:
            highlights.delete(path, page, hid)
        except OSError as e:
            QMessageBox.critical(self, "Erro", f"A remoção não pôde ser salva.\n{e}")
            return
        self.transport.show_status("Grifo removido. Ctrl+Z desfaz", False)
        self._refresh_saved_highlights()

    def _refresh_highlight_list(self):
        items = []
        if self.current_path:
            book = highlights.all_for_book(self.current_path)
            term = self.hl_panel.search_term()      # buscar vale no livro todo
            pages = (sorted(book, key=int) if term or self.hl_panel.whole_book()
                     else [str(self.current_page + 1)])
            for p in pages:
                for h in sorted(book.get(p, []), key=lambda h: (h["y0"], h["x0"])):
                    text, note = self._highlight_text(int(p), h), h.get("note", "")
                    tags_str = " ".join(f"#{t}" for t in (h.get("tags") or []))
                    display_note = f"{note}  {tags_str}".strip() if tags_str else note
                    if not term or highlights.matches(term, text, note, tags_str):
                        items.append((int(p), h["id"],
                                      h.get("color", DEFAULT_HIGHLIGHT_COLOR), text, display_note))
        self.hl_panel.set_highlights(items)

    def _go_to_highlight(self, page: int, hid: str):
        h = next((h for h in highlights.get(self.current_path, page) if h["id"] == hid), None)
        if not h or not self.renderer:
            return
        spans = h.get("spans") or [h]
        if page - 1 == self.current_page:
            self.view.focus_rect({**spans[0], "page": page - 1})
            self.view.flash([{**s, "page": page - 1} for s in spans])
        else:
            self._pending_flash = (page - 1, spans)
            self._pending_focus_y = spans[0]["y0"]
            self._on_page_seek(page)
        self._follow_suppressed = True

    def _refresh_vocab_highlights(self):
        """Destaca na página palavras que o usuário já salvou no vocabulário (Modo LingQ)."""
        if not getattr(self, "_pref_highlight_vocab", False) or not self.renderer:
            if hasattr(self.view, "set_vocab_highlights"):
                self.view.set_vocab_highlights([])
            return
        import data.vocabulary as vocab

        terms = vocab.saved_terms_set()
        if not terms:
            self.view.set_vocab_highlights([])
            return
        if self.view.scroll_mode == "continuo":
            first, last = self.view.visible_page_range()
            pages = range(max(0, first - 1), min(self.total_pages, last + 2))
        elif self.view.scroll_mode == "dupla":
            pages = [p for p in (self.current_page, self.current_page + 1) if 0 <= p < self.total_pages]
        else:
            pages = (self.current_page,)
        rects = []
        for p in pages:
            for norm_word, rect in self.renderer.word_rects(p):
                if norm_word in terms:
                    rects.append({**rect, "page": p, "color": C["accent"], "opacity": 0.25})
        self.view.set_vocab_highlights(rects)

    def _refresh_saved_highlights(self):
        """Repinta na página os grifos permanentes da página atual (ou de
        todas as páginas visíveis no modo contínuo)."""
        self._refresh_highlight_list()
        self._refresh_vocab_highlights()
        flash = getattr(self, "_pending_flash", None)
        if flash and flash[0] == self.current_page:
            self._pending_flash = None
            self.view.flash([{**s, "page": flash[0]} for s in flash[1]])
        if not self.current_path:
            self.view.set_saved_highlights([])
            return
        if self.view.scroll_mode == "continuo":
            first, last = self.view.visible_page_range()
            pages = range(max(0, first - 1), min(self.total_pages, last + 2))
        else:
            pages = (self.current_page,)
        self.view.set_saved_highlights([
            {**span,
             "page": p,
             "color": h.get("color", DEFAULT_HIGHLIGHT_COLOR),
             "opacity": h.get("opacity", 0.35)}
            for p in pages
            for h in highlights.get(self.current_path, p + 1)
            for span in h.get("spans") or [h]     # sem spans = grifo antigo
        ])

    # ──────────────────────────────────────────────────────────────
    # Grifo da leitura (efêmero) — acompanha a voz
    # ──────────────────────────────────────────────────────────────

    def _precompute_word_bboxes(
        self,
        timings: list[dict],
        page: int,
    ) -> list[tuple[float, float, list[dict]]]:
        """
        Retângulo de cada palavra que o TTS vai falar nesta página.

        O casamento em si é lógica pura e mora em core/word_sync.py; aqui
        fica só o cursor de posição dentro da página, que faz cada trecho
        continuar de onde o anterior parou. Roda na thread do loop de
        leitura — só lê o renderer (thread-safe) e devolve dados.
        """
        if not self.renderer or not timings:
            return []
        try:
            page_words = self.renderer.word_rects(page)
        except Exception as e:
            log.debug("word_rects falhou na página %d (ignorado): %s", page, e)
            return []

        if getattr(self, "_word_cursor_page", None) != page:
            self._word_cursor_page = page
            self._word_cursor = 0

        result, self._word_cursor = word_bboxes(page_words, timings, self._word_cursor)
        return result

    def _highlight_chunk_from_words(
        self, word_bboxes: list[tuple[float, float, list[dict]]]
    ) -> bool:
        """
        Pinta o trecho inteiro que está prestes a ser lido — o "fundo" sobre
        o qual a palavra corrente se destaca. Usa os retângulos já
        calculados (custo ~0), juntando as palavras de cada linha num só
        retângulo. Retorna False se não houver nenhum, para quem chama
        cair no caminho de busca por texto.
        """
        rects = [r for _, _, rs in word_bboxes for r in rs]
        if not rects:
            return False
        read_color = getattr(self, "_reading_highlight_color_hex", C["info"])
        with self._state_lock:
            self._ephemeral_highlights = [
                {**r, "color": read_color, "opacity": CHUNK_HIGHLIGHT_OPACITY}
                for r in merge_rects_by_line(rects)
            ]
            self._word_highlights = []
            self._eph_y_cursor = max(r["y1"] for r in rects)
        if self._alive:
            self.sig_follow.emit()
        return True

    def _highlight_ephemeral(self):
        """
        Fallback usado em seek/prev/next (sem timings de áudio): acha o
        trecho na página por busca de texto. Roda na thread do loop de
        leitura; só escreve listas Python e avisa a UI por sinal.
        """
        with self._state_lock:
            current_text = self._current_text
            current_page = self.current_page
            cursor = getattr(self, "_eph_y_cursor", 0.0)
        if not self.renderer or not current_text:
            return

        with self._state_lock:
            self._ephemeral_highlights = []
            self._word_highlights = []

        try:
            group = self.renderer.search_text(current_page, current_text)
        except Exception:
            group = []

        if not group:
            for line in (ln for ln in current_text.split("\n") if len(ln.strip()) > 5):
                try:
                    group.extend(self.renderer.search_text(current_page, line))
                except Exception:
                    continue

        if not group:
            if self._alive:
                self.sig_follow.emit()
            return

        group_sorted = sorted(group, key=lambda m: m["y0"])
        sub_groups: list[list[dict]] = []
        current_sg: list[dict] = []
        for rect in group_sorted:
            if not current_sg or rect["y0"] - current_sg[-1]["y1"] <= 30:
                current_sg.append(rect)
            else:
                sub_groups.append(current_sg)
                current_sg = [rect]
        if current_sg:
            sub_groups.append(current_sg)

        candidates = [sg for sg in sub_groups if min(r["y0"] for r in sg) >= cursor]
        if candidates:
            best_group = min(candidates, key=lambda sg: min(r["y0"] for r in sg))
        else:
            best_group = max(sub_groups, key=lambda sg: min(r["y0"] for r in sg))

        read_color = getattr(self, "_reading_highlight_color_hex", C["info"])
        with self._state_lock:
            self._eph_y_cursor = max(r["y1"] for r in best_group)
            self._ephemeral_highlights = [
                {**m, "color": read_color, "opacity": 0.35} for m in best_group
            ]
        if self._alive:
            self.sig_follow.emit()

    def _highlight_manual(self):
        """Salva o trecho lido agora como grifo permanente."""
        if not self.renderer or not self.current_path or not self._ephemeral_highlights:
            return
        for h in self._ephemeral_highlights:
            highlights.add(
                book_path=self.current_path,
                page=self.current_page + 1,
                x0=h["x0"], y0=h["y0"], x1=h["x1"], y1=h["y1"],
                color=self._highlight_color_hex,
                opacity=0.35,
            )
        highlights.save_to_disk()
        self._refresh_saved_highlights()

    def _clear_book_highlights(self):
        """Exclui todos os grifos do livro, com confirmação."""
        if not self.current_path:
            return
        count = sum(map(len, highlights.all_for_book(self.current_path).values()))
        if not count or not ask_yes_no(
                self, "Excluir todos", f"Excluir {count} grifo(s) deste livro?"):
            return
        try:
            highlights.clear_book(self.current_path)
        except OSError as e:
            QMessageBox.critical(self, "Erro", f"A exclusão não pôde ser salva.\n{e}")
            return
        self._refresh_saved_highlights()

    def _export_highlights(self):
        """Exporta todos os grifos do livro atual para um arquivo Markdown."""
        if not self.current_path or not self.renderer:
            QMessageBox.information(self, "Exportar grifos", "Nenhum livro aberto.")
            return

        all_h = highlights.all_for_book(self.current_path)
        if not all_h:
            QMessageBox.information(self, "Exportar grifos", "Nenhum grifo salvo neste livro.")
            return

        book_name = os.path.splitext(os.path.basename(self.current_path))[0]
        dest, sel_filter = QFileDialog.getSaveFileName(
            self, "Salvar grifos como…", f"grifos_{book_name}.md",
            "Markdown (*.md);;Obsidian Markdown (*.md);;JSON (*.json);;CSV (*.csv);;Texto (*.txt);;Todos (*.*)")
        if not dest:
            return

        items = [(int(p), h, self._highlight_text(int(p), h))
                 for p, page_highlights in all_h.items() for h in page_highlights]
        names = {color: label.split(" ", 1)[-1] for label, color in HIGHLIGHT_COLORS.items()}
        ext = Path(dest).suffix.lower()
        if ext == ".json":
            content = highlights.to_json(book_name, items, names)
        elif ext == ".csv":
            content = highlights.to_csv(book_name, items, names)
        elif "Obsidian" in sel_filter:
            content = highlights.to_obsidian_markdown(
                book_name, items, names, toc=getattr(self, "_toc_entries", None)
            )
        else:
            content = highlights.to_markdown(book_name, items, names)

        try:
            Path(dest).write_text(content, encoding="utf-8")
            QMessageBox.information(
                self, "Exportar grifos", f"Grifos exportados com sucesso!\n{dest}")
        except Exception as e:
            QMessageBox.critical(self, "Erro", f"Não foi possível salvar:\n{e}")
