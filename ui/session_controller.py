"""
ui/session_controller.py — gerencia o cronômetro de sessão, o temporizador de
sono (sleep timer) e a persistência da sessão em `data/history.py`,
desacoplado de `ui/app.py`.
"""
from __future__ import annotations

import datetime
import os
import time

from PySide6.QtCore import QTimer

import data.history as hist
import data.library as lib


class SessionController:
    """Controla tempo de leitura da sessão atual e temporizador de sono."""

    def __init__(self, app):
        self._app = app
        self.start_label = datetime.datetime.now().strftime("%d/%m/%Y %H:%M")
        self.secs = 0.0
        self.saved_secs = 0.0
        self.entry_idx: int | None = None
        self.running = False
        self.last_tick = 0.0

        self.sleep_end_time: float | None = None
        self._sleep_timer = QTimer(app)
        self._sleep_timer.setSingleShot(True)
        self._sleep_timer.timeout.connect(self._on_sleep_timeout)

    def start(self) -> None:
        self.running = True
        self.last_tick = time.time()

    def pause(self) -> None:
        if self.running:
            now = time.time()
            self.secs += max(0.0, now - self.last_tick)
            self.last_tick = now
            self.running = False

    def reset(self) -> None:
        """Zera o cronômetro e inicia uma nova sessão para o próximo livro."""
        self.start_label = datetime.datetime.now().strftime("%d/%m/%Y %H:%M")
        self.secs = 0.0
        self.saved_secs = 0.0
        self.entry_idx = None
        self.running = False
        self.last_tick = 0.0

    def tick(self) -> str:
        """Atualiza o tempo decorrido e o indicador de sleep timer. Retorna texto formatado."""
        if self.running:
            now = time.time()
            self.secs += max(0.0, now - self.last_tick)
            self.last_tick = now
        if self.sleep_end_time is not None:
            rem_min = max(1, int((self.sleep_end_time - time.time() + 59) // 60))
            self._app.topbar.set_sleep_remaining(rem_min)
        m, s = divmod(int(self.secs), 60)
        h, m = divmod(m, 60)
        return f"sessão  {h:02d}:{m:02d}:{s:02d}"

    def set_sleep_timer(self, minutes: int) -> None:
        app = self._app
        if minutes <= 0:
            self._sleep_timer.stop()
            self.sleep_end_time = None
            app.topbar.set_sleep_remaining(0)
            app.transport.show_status("Temporizador de sono desligado.", False)
            return
        self.sleep_end_time = time.time() + minutes * 60
        self._sleep_timer.start(minutes * 60 * 1000)
        app.topbar.set_sleep_remaining(minutes)
        app.transport.show_status(f"Temporizador de sono: pausa em {minutes} min.", False)

    def _on_sleep_timeout(self) -> None:
        app = self._app
        self.sleep_end_time = None
        app.topbar.set_sleep_remaining(0)
        if not app.player.is_paused:
            app._toggle_play()
        app.transport.show_status("Temporizador de sono concluído — leitura pausada.", False)

    def save(self) -> None:
        app = self._app
        if self.running:
            now = time.time()
            self.secs += max(0.0, now - self.last_tick)
            self.last_tick = now

        if app.current_path:
            with app._state_lock:
                chunk = app.current_chunk_idx
            lib.save_position(app.current_path, app.current_page, chunk)

        if self.secs < 1 or not app.current_path:
            return
        if self.entry_idx is not None and abs(self.secs - self.saved_secs) < 0.01:
            return
        m, s = divmod(int(self.secs), 60)
        h, m = divmod(m, 60)
        dur = f"{h:02d}h {m:02d}m {s:02d}s"
        book_name = os.path.basename(app.current_path)
        if self.entry_idx is not None and hist.update_session(
            self.entry_idx, self.start_label, dur, self.secs, book_name
        ):
            self.saved_secs = self.secs
        else:
            self.entry_idx = hist.add_session(
                self.start_label, dur, self.secs, book_name
            )
            self.saved_secs = self.secs
