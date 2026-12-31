"""
ui/offline_controller.py — gerencia download, cancelamento e exclusão de áudio
offline de livros em segundo plano, desacoplado de `ui/app.py`.
"""
from __future__ import annotations

import os
import threading

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QMessageBox

from core.offline_audio import (
    collect_book_chunks,
    delete_book_offline_audio,
    download_book_audio,
    has_offline_book,
)
from ui.offline_dialog import OfflineBooksDialog, format_size_mb
from ui.widgets import ask_yes_no


class OfflineController(QObject):
    """Controlador de fluxo offline para a janela principal `App`."""

    _sig_chunks_ready = Signal(str, list)

    def __init__(self, app):
        super().__init__(app)
        self._app = app
        self._cancel: threading.Event | None = None
        self._preparing = False
        self._sig_chunks_ready.connect(self._on_chunks_ready)

    @property
    def is_downloading(self) -> bool:
        return self._cancel is not None

    def cancel_if_running(self) -> None:
        self._preparing = False
        if self._cancel is not None:
            self._cancel.set()

    def download_book(self) -> None:
        app = self._app
        if self._cancel is not None or self._preparing:
            app.transport.show_status("Já existe um download offline em andamento.", False)
            return
        if not app.renderer or not app.current_path:
            QMessageBox.information(
                app,
                "Nenhum livro aberto",
                "Abra um livro primeiro para baixar o áudio dele para uso offline.",
            )
            return

        self._preparing = True
        renderer = app.renderer
        book_path = app.current_path
        app.transport.show_status("Preparando trechos do livro para download offline…", False)

        def _collect():
            try:
                chunks = collect_book_chunks(renderer)
            except Exception:
                chunks = []
            if app._alive:
                self._sig_chunks_ready.emit(book_path, chunks)

        threading.Thread(target=_collect, name="offline-prep", daemon=True).start()

    def _on_chunks_ready(self, book_path: str, chunks: list) -> None:
        app = self._app
        if not self._preparing:
            return
        self._preparing = False
        if book_path != app.current_path or not app.renderer:
            return
        if not chunks:
            QMessageBox.information(
                app,
                "Sem texto",
                "Este livro não possui texto selecionável para gerar áudio.",
            )
            return
        if not ask_yes_no(
            app,
            "Baixar áudio offline",
            f"Gerar e salvar {len(chunks)} trecho(s) de áudio em disco em segundo plano?\n\n"
            f"Voz: {app._pref_voice_name}\n"
            f"Velocidade: {app._pref_speed_label}\n\n"
            "Você pode continuar lendo normalmente enquanto o download acontece. "
            "Para cancelar, abra o menu ⋯ → Cancelar download offline.",
        ):
            app.transport.show_status("Download offline cancelado.", False)
            return

        cancel_event = threading.Event()
        self._cancel = cancel_event
        app.topbar.set_offline_downloading(True)
        app.transport.show_status(f"⬇ Baixando offline em segundo plano: 0/{len(chunks)}", False)

        voice = app._voice
        speed = app._speed
        book_name = os.path.basename(book_path)

        def _worker():
            done, total, failed = download_book_audio(
                chunks,
                voice,
                speed,
                cancel_event=cancel_event,
                on_progress=lambda d, t, f: (
                    app.sig_offline_progress.emit(d, t, f) if app._alive else None
                ),
                book_path=book_path,
                book_name=book_name,
            )
            if app._alive:
                app.sig_offline_done.emit(done, total, failed, cancel_event.is_set())

        threading.Thread(target=_worker, daemon=True).start()

    def cancel_download(self) -> None:
        if self._cancel is not None:
            self._cancel.set()
            self._app.transport.show_status("Cancelando download offline…", False)

    def on_progress(self, done: int, total: int, failed: int) -> None:
        extra = f" · {failed} falha(s)" if failed else ""
        self._app.transport.show_status(f"⬇ Offline: {done}/{total}{extra}", False)

    def on_done(self, done: int, total: int, failed: int, cancelled: bool) -> None:
        app = self._app
        self._cancel = None
        app.topbar.set_offline_downloading(False)
        self.sync_indicator()
        if cancelled:
            app.transport.show_status(
                f"Download offline cancelado ({done}/{total} salvos — pode retomar depois).",
                False,
            )
        elif failed:
            app.transport.show_status(
                f"⚠ Offline concluído com falhas: {done - failed}/{total} salvos ({failed} falhas).",
                True,
            )
        else:
            app.transport.show_status(
                f"✓ Livro pronto para uso offline ({total} trecho(s) salvos).",
                False,
            )

    def sync_indicator(self) -> None:
        app = self._app
        has_book = bool(app.current_path) and has_offline_book(app.current_path)
        app.topbar.set_offline_has_book(has_book)

    def delete_book(self) -> None:
        app = self._app
        if not app.current_path or not has_offline_book(app.current_path):
            self.sync_indicator()
            return
        name = os.path.basename(app.current_path)
        if not ask_yes_no(
            app,
            "Excluir áudio offline",
            f'Excluir o áudio offline de "{name}"?\n\nO arquivo do livro e o progresso não serão apagados.',
        ):
            return
        removed, freed = delete_book_offline_audio(app.current_path)
        self.sync_indicator()
        app.transport.show_status(
            f"Áudio offline removido ({removed} trecho(s) · {format_size_mb(freed)} liberados).",
            False,
        )

    def manage_books(self) -> None:
        dlg = OfflineBooksDialog(self._app, on_changed=self.sync_indicator)
        dlg.exec()
        self.sync_indicator()
