"""
ui/sync_mixin.py — sincronização do progresso (lado da interface).
A rede roda em threads de fundo; o resultado volta por sinais Qt.
"""
import logging
import threading

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QInputDialog, QLineEdit

import data.library as lib
from data.sync import SyncService, remote_page_to_offer
from ui.widgets import ask_yes_no

log = logging.getLogger(__name__)

PUSH_DELAY_MS = 1500   # agrupa viradas rápidas de página num único envio


class SyncMixin:
    def _init_sync(self):
        self._sync = SyncService()
        self._sync_ready = False
        self._sync_lock = threading.Lock()
        self._push_lock = threading.Lock()
        self._push_pending = None
        # Enquanto não for None, não envia: a consulta ao outro aparelho
        # (feita ao abrir o livro) ainda não terminou.
        self._pull_wait_token = None
        self._push_timer = QTimer(self)
        self._push_timer.setSingleShot(True)
        self._push_timer.setInterval(PUSH_DELAY_MS)
        self._push_timer.timeout.connect(self._flush_push)

    # ── sessão ────────────────────────────────────────────────────

    def _sync_ensure(self):
        with self._sync_lock:
            if not self._sync_ready:
                self._sync.restore()
                self._sync_ready = True

    def _sync_login(self):
        email, ok = QInputDialog.getText(self, "Sincronização", "E-mail da conta:")
        if not ok or not email.strip():
            return
        senha, ok = QInputDialog.getText(
            self, "Sincronização", "Senha:", QLineEdit.EchoMode.Password)
        if not ok:
            return
        self.sig_status.emit("Entrando…", False)
        threading.Thread(target=self._login_bg, args=(email.strip(), senha),
                         daemon=True).start()

    def _login_bg(self, email, senha):
        try:
            self._sync.login(email, senha)
            self._sync_ready = True
        except Exception as e:
            log.warning("Login de sincronização falhou: %s", e)
            self.sig_status.emit(
                "⚠ Não foi possível entrar. Confira e-mail, senha e conexão.", True)
            return
        self.sig_status.emit("✓ Sincronização ativada.", False)

    def _sync_error(self, e):
        log.warning("Sincronização falhou: %s", e)
        if self._alive:
            self.sig_status.emit("⚠ Sincronização indisponível agora.", True)

    # ── envio ─────────────────────────────────────────────────────

    def _sync_push_soon(self):
        """Agenda o envio da posição atual. Não envia enquanto a consulta ao
        outro aparelho não terminou, senão a posição local antiga apagaria a
        remota antes de ela ser lida."""
        if not (self._sync.has_session and self.current_path):
            return
        if self._pull_wait_token is not None:
            return
        page = min(self.current_page, max(0, self.total_pages - 1))
        self._push_pending = (self.current_path, page)
        self._push_timer.start()

    def _flush_push(self):
        pending, self._push_pending = self._push_pending, None
        if not pending:
            return
        path, page = pending
        threading.Thread(
            target=self._push_bg, args=(path, page, lib.is_finished(path)),
            daemon=True).start()

    def _push_bg(self, path, page, finished):
        with self._push_lock:
            try:
                self._sync_ensure()
                server_ts = self._sync.push(path, page, finished)
                if server_ts:
                    lib.set_sync_ts(path, server_ts)
            except Exception as e:
                self._sync_error(e)

    def _sync_final_push(self):
        """Ao fechar o app: envia a última posição, esperando no máximo 3 s."""
        if not (self._sync.has_session and self.current_path):
            return
        self._push_timer.stop()
        page = min(self.current_page, max(0, self.total_pages - 1))
        t = threading.Thread(
            target=self._push_bg,
            args=(self.current_path, page, lib.is_finished(self.current_path)),
            daemon=True)
        t.start()
        t.join(timeout=3)

    # ── consulta ao abrir o livro ─────────────────────────────────

    def _sync_pull_on_open(self, path):
        if not self._sync.has_session:
            self._pull_wait_token = None
            return
        token = self._open_token
        self._pull_wait_token = token
        meta = lib.get(path)
        threading.Thread(
            target=self._pull_bg,
            args=(path, meta.get("last_page", 0), meta.get("updated_at", 0),
                  meta.get("sync_ts"), token),
            daemon=True).start()

    def _pull_bg(self, path, local_page, local_ts, sync_ts, token):
        remote_page = -1
        try:
            self._sync_ensure()
            remote = self._sync.pull(path)
            remote_page = remote_page_to_offer(
                remote, self._sync.device_id, local_page, local_ts, sync_ts)
            # A partir de agora, este carimbo do servidor já foi "visto": só
            # uma gravação mais nova de outro aparelho volta a ser oferecida.
            if isinstance(remote, dict) and isinstance(remote.get("updatedAt"), int):
                lib.set_sync_ts(path, remote["updatedAt"])
        except Exception as e:
            self._sync_error(e)
        finally:
            if self._alive:
                self.sig_remote_progress.emit(path, remote_page, token)

    def _on_remote_progress(self, path, remote_page, token):
        """Thread da UI. Sempre chamado ao fim da consulta (remote_page = -1
        quando não há nada a oferecer)."""
        if token == self._pull_wait_token:
            self._pull_wait_token = None
        if token != self._open_token or path != self.current_path:
            return
        if remote_page >= 0:
            remote_page = min(remote_page, max(0, self.total_pages - 1))
            if ask_yes_no(
                    self, "Sincronização",
                    f"No outro aparelho você parou na página {remote_page + 1}.\n\n"
                    "Ir para lá?"):
                self._on_page_seek(remote_page + 1)
                return
        self._sync_push_soon()
