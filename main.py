"""LER COMIGO — leitor de PDF com narração e grifo sincronizado (interface Qt)."""
import hashlib
import logging
import os
import sys
import threading
from pathlib import Path

# Silencia o banner do pygame no console.
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from PySide6.QtCore import QLockFile, QTimer  # noqa: E402
from PySide6.QtGui import QIcon  # noqa: E402
from PySide6.QtNetwork import QLocalServer, QLocalSocket  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from config import BASE, SUPPORTED_EXTENSIONS  # noqa: E402

log = logging.getLogger(__name__)


def _install_excepthooks() -> None:
    """Garante que exceções não tratadas (inclusive em threads) sejam
    gravadas no log em vez de desaparecerem no .exe (`console=False`)."""
    prev_sys_hook = sys.excepthook
    prev_thread_hook = threading.excepthook

    def _sys_hook(exc_type, exc_value, exc_tb):
        if issubclass(exc_type, KeyboardInterrupt):
            prev_sys_hook(exc_type, exc_value, exc_tb)
            return
        log.critical("Exceção não tratada", exc_info=(exc_type, exc_value, exc_tb))
        if QApplication.instance() is not None and threading.current_thread() is threading.main_thread():
            try:
                QMessageBox.critical(
                    None,
                    "Erro inesperado",
                    f"Ocorreu um erro inesperado:\n{exc_value}\n\n"
                    f"Os detalhes foram salvos em:\n{BASE / 'logs' / 'lercomigo.log'}",
                )
            except Exception:
                pass
        prev_sys_hook(exc_type, exc_value, exc_tb)

    def _thread_hook(args):
        if issubclass(args.exc_type, SystemExit):
            return
        log.critical(
            "Exceção não tratada na thread %s",
            args.thread.name if args.thread else "desconhecida",
            exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
        )
        prev_thread_hook(args)

    sys.excepthook = _sys_hook
    threading.excepthook = _thread_hook

# Uma instância por pasta de dados: duas janelas abertas tinham cada uma o
# seu cache em memória e a última a salvar apagava o que a outra gravou.
_INSTANCE_ID = "LerComigo-" + hashlib.sha1(str(BASE.resolve()).encode("utf-8")).hexdigest()[:12]
_LOCK_FILE = BASE / ".lercomigo.lock"


def _extract_book_arg(argv: list[str]) -> str | None:
    """Retorna o primeiro argumento de linha de comando que seja um livro suportado existente."""
    for raw in argv[1:]:
        if raw.startswith("-"):
            continue
        if raw.lower().endswith(SUPPORTED_EXTENSIONS) and os.path.isfile(raw):
            return os.path.abspath(raw)
    return None


def _ask_running_instance_to_show(book_path: str | None = None) -> bool:
    """Pede para a instância já aberta vir para a frente (e abrir `book_path`, se informado)."""
    sock = QLocalSocket()
    sock.connectToServer(_INSTANCE_ID)
    if not sock.waitForConnected(500):
        return False
    message = f"open:{book_path}" if book_path else "show"
    sock.write(message.encode("utf-8"))
    sock.flush()
    sock.waitForBytesWritten(500)
    sock.disconnectFromServer()
    return True


def _listen_for_other_instances(window) -> QLocalServer:
    server = QLocalServer(window)
    QLocalServer.removeServer(_INSTANCE_ID)   # sobra de um crash anterior
    server.listen(_INSTANCE_ID)

    def _on_connection():
        conn = server.nextPendingConnection()
        if conn is not None:
            def _handle_read():
                payload = bytes(conn.readAll()).decode("utf-8", errors="ignore").strip()
                if payload.startswith("open:"):
                    path = payload[5:].strip()
                    if path and os.path.isfile(path) and path.lower().endswith(SUPPORTED_EXTENSIONS):
                        import data.library as lib
                        lib.add(path)
                        window._load_book(path)
                        window._refresh_lib()
            conn.readyRead.connect(_handle_read)
            conn.disconnected.connect(conn.deleteLater)
        if window.isMinimized():
            window.showNormal()
        window.show()
        window.raise_()
        window.activateWindow()

    server.newConnection.connect(_on_connection)
    return server


def _resource_path(relative: str) -> Path:
    """Resolve recursos empacotados pelo PyInstaller (`_MEIPASS`) ou no código-fonte."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / relative


def main() -> int:
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("LerComigo.Desktop.App")

    app = QApplication(sys.argv)
    app.setApplicationName("Ler Comigo")

    icon_path = _resource_path("assets/book.ico")
    if icon_path.is_file():
        app.setWindowIcon(QIcon(str(icon_path)))

    initial_book = _extract_book_arg(sys.argv)

    lock = QLockFile(str(_LOCK_FILE))
    lock.setStaleLockTime(0)          # só o PID decide se o lock é velho
    if not lock.tryLock(100):
        if not _ask_running_instance_to_show(initial_book):
            QMessageBox.information(
                None, "Ler Comigo",
                "O Ler Comigo já está aberto.\n\n"
                "Abrir duas janelas ao mesmo tempo pode fazer uma apagar o "
                "progresso e os grifos salvos pela outra.")
        return 0

    # Imports pesados só depois de garantir que esta é a única instância.
    from ui.app import App
    from ui.theme import app_font, build_qss, dark_palette

    app.setStyle("Fusion")            # base consistente entre máquinas; o QSS faz o resto
    app.setPalette(dark_palette())
    app.setFont(app_font())
    app.setStyleSheet(build_qss())

    window = App()
    _install_excepthooks()
    _server = _listen_for_other_instances(window)  # noqa: F841 — mantém vivo
    window.show()
    if initial_book:
        def _open_initial():
            import data.library as lib
            lib.add(initial_book)
            window._load_book(initial_book)
            window._refresh_lib()
        QTimer.singleShot(0, _open_initial)
    try:
        return app.exec()
    finally:
        lock.unlock()


if __name__ == "__main__":
    sys.exit(main())
