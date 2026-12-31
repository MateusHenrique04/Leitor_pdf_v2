"""ui/focus_dialog.py — Modo Foco: diálogo de duração e a lógica do contador."""
from __future__ import annotations

import sys
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from config import C
from ui.icons import icon
from ui.widgets import ask_yes_no

PRESETS = (15, 25, 30, 45, 60, 90)


def _fmt_remaining(seconds: int) -> str:
    m, s = divmod(seconds, 60)
    return f"{m}min {s:02d}s" if m else f"{s}s"


class FocusDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Modo Foco")
        self.setModal(True)
        self.setFixedWidth(360)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        accent = QFrame()
        accent.setObjectName("accentBar")
        accent.setFixedHeight(3)
        root.addWidget(accent)

        body = QVBoxLayout()
        body.setContentsMargins(24, 20, 24, 22)
        body.setSpacing(10)
        root.addLayout(body)

        title = QLabel("Modo foco")
        title.setObjectName("dialogTitle")
        body.addWidget(title)
        info = QLabel("Durante o foco você não poderá trocar de livro, "
                      "mudar de aplicativo nem sair do app sem confirmar.")
        info.setObjectName("muted")
        info.setWordWrap(True)
        body.addWidget(info)

        lbl = QLabel("DURAÇÃO")
        lbl.setObjectName("sectionLabel")
        body.addSpacing(6)
        body.addWidget(lbl)

        grid = QGridLayout()
        grid.setSpacing(6)
        self._chips: list[tuple[QPushButton, int]] = []
        for i, mins in enumerate(PRESETS):
            b = QPushButton(f"{mins} min")
            b.setObjectName("chip")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.clicked.connect(lambda _=False, m=mins: self._spin.setValue(m))
            grid.addWidget(b, i // 3, i % 3)
            self._chips.append((b, mins))
        body.addLayout(grid)

        custom = QLabel("OU TEMPO PERSONALIZADO")
        custom.setObjectName("sectionLabel")
        body.addSpacing(4)
        body.addWidget(custom)
        self._spin = QSpinBox()
        self._spin.setRange(1, 600)
        self._spin.setSuffix(" min")
        self._spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._spin.valueChanged.connect(self._sync_chips)
        body.addWidget(self._spin)
        self._spin.setValue(25)
        self._sync_chips(25)

        row = QHBoxLayout()
        row.setSpacing(8)
        row.setContentsMargins(0, 10, 0, 0)
        cancel = QPushButton("Cancelar")
        cancel.setObjectName("ghost")
        cancel.clicked.connect(self.reject)
        start = QPushButton("  Iniciar foco")
        start.setObjectName("primary")
        start.setIcon(icon("target", C["on_accent"]))
        start.setDefault(True)
        start.clicked.connect(self.accept)
        row.addWidget(cancel, 1)
        row.addWidget(start, 1)
        body.addLayout(row)

    def _sync_chips(self, value: int):
        for b, mins in self._chips:
            b.setChecked(mins == value)

    def minutes(self) -> int:
        return self._spin.value()


class FocusMixin:
    def _init_focus(self):
        self._focus_active = False
        self._focus_end_ts = 0.0
        self._focus_seq = 0
        self._focus_prompt_open = False
        self._focus_app_conn = False
        self._focus_timer = QTimer(self)
        self._focus_timer.setInterval(1000)
        self._focus_timer.timeout.connect(self._focus_tick)
        app = QApplication.instance()
        if app is not None:
            app.applicationStateChanged.connect(self._on_focus_app_state_changed)
            self._focus_app_conn = True

    def _focus_cleanup(self):
        if getattr(self, "_focus_app_conn", False):
            app = QApplication.instance()
            if app is not None:
                try:
                    app.applicationStateChanged.disconnect(self._on_focus_app_state_changed)
                except (RuntimeError, TypeError):
                    pass
            self._focus_app_conn = False

    def _on_focus_app_state_changed(self, state):
        if not getattr(self, "_alive", True) or not self._focus_active or self._focus_prompt_open:
            return
        if state != Qt.ApplicationState.ApplicationActive:
            QTimer.singleShot(80, self, self._confirm_leave_focus_app)

    def _bring_to_front_for_focus(self):
        if self.isMinimized():
            self.showNormal()
        self.raise_()
        self.activateWindow()
        QApplication.alert(self, 0)
        if sys.platform == "win32":
            try:
                import ctypes
                hwnd = int(self.winId())
                user32 = ctypes.windll.user32
                if self.isMinimized():
                    user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                user32.SetForegroundWindow(hwnd)
            except Exception:
                pass

    def _ask_focus_leave(self) -> bool:
        box = QMessageBox(
            QMessageBox.Icon.Warning,
            "Modo Foco ativo",
            f"Você tentou sair do Ler Comigo durante o Modo Foco "
            f"({_fmt_remaining(self._focus_remaining())} restante).\n\n"
            "Deseja encerrar o modo foco para mudar de aplicativo?",
            QMessageBox.StandardButton.NoButton,
            self,
        )
        box.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        stay = box.addButton("Voltar para a leitura", QMessageBox.ButtonRole.RejectRole)
        leave = box.addButton("Encerrar foco e sair", QMessageBox.ButtonRole.AcceptRole)
        box.setDefaultButton(stay)
        box.raise_()
        box.activateWindow()
        box.exec()
        return box.clickedButton() is leave

    def _confirm_leave_focus_app(self):
        if not getattr(self, "_alive", True) or not self._focus_active or self._focus_prompt_open:
            return
        app = QApplication.instance()
        if app is not None and app.applicationState() == Qt.ApplicationState.ApplicationActive:
            return
        self._focus_prompt_open = True
        try:
            self._bring_to_front_for_focus()
            if self._ask_focus_leave():
                self._focus_cancel()
            else:
                self._bring_to_front_for_focus()
                self._focus_blocked_feedback()
        finally:
            if self._focus_active and getattr(self, "_alive", True):
                QTimer.singleShot(250, self, self._clear_focus_prompt)
            else:
                self._focus_prompt_open = False

    def _clear_focus_prompt(self):
        self._focus_prompt_open = False

    def _focus_remaining(self) -> int:
        return max(0, int(self._focus_end_ts - time.time()))

    def _open_focus_dialog(self):
        if self._focus_active:
            if ask_yes_no(self, "Modo Foco ativo",
                          f"Foco em andamento — {_fmt_remaining(self._focus_remaining())} "
                          "restante.\n\nCancelar o modo foco?", warning=False):
                self._focus_cancel()
            return
        dlg = FocusDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._focus_start(dlg.minutes())

    def _focus_start(self, minutes: int):
        self._focus_seq += 1
        self._focus_active = True
        self._focus_end_ts = time.time() + minutes * 60
        self._ui_focus_active(True)
        self._focus_tick()
        self._focus_timer.start()

    def _focus_tick(self):
        if not self._alive or not self._focus_active:
            self._focus_timer.stop()
            return
        remaining = self._focus_remaining()
        if remaining == 0:
            self._focus_end_naturally()
            return
        m, s = divmod(remaining, 60)
        h, m2 = divmod(m, 60)
        txt = f"{h}h {m2:02d}m {s:02d}s" if h else f"{m:02d}:{s:02d}"
        self._set_focus_text(f"foco  {txt}")
        # A barra superior some no modo leitura; o título da janela não.
        self.setWindowTitle(f"LER COMIGO  ·  foco {txt}")

    def _focus_end_naturally(self):
        self._focus_active = False
        self._focus_timer.stop()
        self._ui_focus_active(False)
        self._set_focus_text("✓ Foco concluído!")
        seq = self._focus_seq
        QTimer.singleShot(5000, self, lambda: seq == self._focus_seq and self._set_focus_text(""))
        self.setWindowTitle("LER COMIGO  ✓ Foco concluído!")
        QTimer.singleShot(4000, self, lambda: seq == self._focus_seq and self.setWindowTitle("LER COMIGO"))

    def _focus_cancel(self):
        self._focus_seq += 1
        self._focus_active = False
        self._focus_timer.stop()
        self._set_focus_text("")
        self._ui_focus_active(False)
        self.setWindowTitle("LER COMIGO")

    def _focus_blocked_feedback(self):
        """Feedback rápido quando uma ação é bloqueada pelo foco."""
        self.transport.show_status(
            f"🔒 Bloqueado pelo modo foco  ({_fmt_remaining(self._focus_remaining())} restante)",
            True, 2200)
