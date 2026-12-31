"""
ui/tools_controller.py — diálogos auxiliares, backup/restauração, vocabulário,
atalhos e marcadores de página, desacoplados de `ui/app.py`.
"""
from __future__ import annotations

import datetime
import threading

from PySide6.QtWidgets import QFileDialog, QMessageBox

import data.backup as backup
import data.bookmarks as bookmarks
import data.library as lib
import data.vocabulary as vocab
from core.ocr import available_engine as ocr_engine
from core.ocr import ocr_pdf
from ui.flashcards_dialog import FlashcardsDialog
from ui.pronunciation_dialog import PronunciationDialog
from ui.quick_import_dialog import QuickImportDialog
from ui.shortcuts_dialog import ShortcutsDialog
from ui.stats_dialog import StatsDialog
from ui.vocabulary_dialog import VocabularyDialog
from ui.widgets import ask_yes_no


class ToolsController:
    """Orquestra ferramentas secundárias e diálogos modais para `App`."""

    def __init__(self, app):
        self._app = app

    def open_stats(self) -> None:
        StatsDialog(self._app).exec()

    def open_shortcuts(self) -> None:
        ShortcutsDialog(self._app).exec()

    def open_vocabulary(self) -> None:
        VocabularyDialog(
            self._app,
            on_export=self.export_vocabulary,
            on_review=self.open_flashcards,
        ).exec()

    def open_flashcards(self) -> None:
        app = self._app
        FlashcardsDialog(app, player=app.player, voice=app._voice).exec()
        if hasattr(app, "_refresh_vocab_highlights"):
            app._refresh_vocab_highlights()

    def open_pronunciation(self, initial_word: str = "") -> None:
        PronunciationDialog(self._app, initial_word=initial_word).exec()

    def open_quick_import(self) -> None:
        app = self._app
        dlg = QuickImportDialog(app)
        if dlg.exec() and dlg.created_path:
            lib.add(dlg.created_path)
            app._load_book(dlg.created_path)
            app._refresh_lib()

    def run_ocr_on_current_book(self) -> None:
        app = self._app
        if not app.current_path:
            return
        if ocr_engine() is None:
            QMessageBox.information(
                app,
                "OCR não instalado",
                "Nenhum motor de OCR foi encontrado neste computador.\n\n"
                "Para habilitar reconhecimento de texto em PDFs escaneados, instale:\n"
                "  pip install rapidocr-onnxruntime\n"
                "ou instale o Tesseract OCR + pip install pytesseract.",
            )
            return
        if not ask_yes_no(
            app,
            "Reconhecer texto (OCR)",
            "Gerar uma cópia pesquisável deste PDF usando OCR?\n\n"
            "O arquivo original não será alterado; a nova cópia (*_ocr.pdf) será "
            "aberta automaticamente ao concluir.",
        ):
            return
        src = app.current_path
        app.transport.show_status("🔍 Executando OCR em segundo plano…", False)

        def _worker():
            try:
                out = ocr_pdf(
                    src,
                    on_progress=lambda cur, tot: (
                        app.sig_status.emit(f"🔍 OCR: página {cur}/{tot}…", False)
                        if app._alive else None
                    ),
                )
                if app._alive:
                    app.sig_ocr_done.emit(str(out), "")
            except Exception as e:
                if app._alive:
                    app.sig_ocr_done.emit("", str(e))

        threading.Thread(target=_worker, name="pdf-ocr", daemon=True).start()

    def export_vocabulary(self) -> None:
        app = self._app
        entries = vocab.all_entries()
        if not entries:
            QMessageBox.information(
                app,
                "Vocabulário vazio",
                "Nenhuma palavra salva ainda.\n\n"
                'Traduza uma palavra ou trecho e clique em "Salvar" para montar sua lista.',
            )
            return
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M")
        dest, _ = QFileDialog.getSaveFileName(
            app,
            "Exportar vocabulário para Anki",
            f"lercomigo_anki_{stamp}.tsv",
            "Anki TSV (*.tsv);;CSV (*.csv);;Todos os arquivos (*.*)",
        )
        if not dest:
            return
        delim = ";" if dest.lower().endswith(".csv") else "\t"
        try:
            count = vocab.export_anki_csv(dest, delimiter=delim)
        except Exception as e:
            QMessageBox.critical(app, "Erro ao exportar", f"Não foi possível exportar:\n{e}")
            return
        QMessageBox.information(
            app,
            "Vocabulário exportado",
            f"{count} cartão(ões) exportado(s) para:\n{dest}\n\n"
            "No Anki, use Arquivo → Importar.",
        )

    def create_backup(self) -> None:
        app = self._app
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M")
        dest, _ = QFileDialog.getSaveFileName(
            app,
            "Fazer backup dos dados",
            f"lercomigo_backup_{stamp}.zip",
            "Arquivo ZIP (*.zip)",
        )
        if not dest:
            return
        try:
            included = backup.create_backup(dest)
        except Exception as e:
            QMessageBox.critical(app, "Erro no backup", f"Não foi possível criar o backup:\n{e}")
            return
        QMessageBox.information(
            app,
            "Backup criado",
            f"Backup salvo com {len(included)} arquivo(s):\n{', '.join(included) or 'nenhum'}"
            f"\n\n{dest}",
        )

    def restore_backup(self) -> None:
        app = self._app
        src, _ = QFileDialog.getOpenFileName(
            app, "Restaurar backup", "", "Arquivo ZIP (*.zip)"
        )
        if not src:
            return
        if not ask_yes_no(
            app,
            "Restaurar backup",
            "Isto substituirá biblioteca, grifos, histórico e preferências locais.\n\n"
            "Continuar?",
        ):
            return
        if app.current_path:
            app._close_current_book()
        try:
            restored = backup.restore_backup(src)
        except Exception as e:
            QMessageBox.critical(
                app, "Erro ao restaurar", f"Backup inválido ou corrompido:\n{e}"
            )
            return
        app._refresh_lib()
        app._show_library()
        QMessageBox.information(
            app,
            "Backup restaurado",
            f"{len(restored)} arquivo(s) restaurado(s).\n\n"
            "Biblioteca, grifos e histórico já foram recarregados. Voz, zoom e "
            "outras preferências passam a valer na próxima abertura do app.",
        )

    def sync_bookmarks(self) -> None:
        app = self._app
        pages = bookmarks.for_book(app.current_path) if app.current_path else []
        app.topbar.set_bookmarked_pages(pages)

    def toggle_bookmark(self) -> None:
        app = self._app
        if not app.current_path or not app.renderer:
            return
        added = bookmarks.toggle(app.current_path, app.current_page)
        self.sync_bookmarks()
        p_num = app.current_page + 1
        app.transport.show_status(
            f"Página {p_num} marcada." if added else f"Marcador da página {p_num} removido.",
            False,
        )

    def jump_to_bookmark(self, page: int) -> None:
        app = self._app
        if not app.renderer:
            return
        target = max(0, min(int(page), app.total_pages - 1))
        if target != app.current_page and hasattr(app, "_record_nav_jump"):
            app._record_nav_jump()
        app.current_page = target
        app.current_chunk_idx = 0
        app._follow_suppressed = False
        app._restart_loop()
