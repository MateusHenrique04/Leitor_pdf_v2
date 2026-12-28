"""
data/_jsonio.py — leitura/escrita de JSON compartilhada por library.py,
history.py, highlights.py, prefs.py, sync.py e book_key.py.

Objetivos:
  - Exclusão mútua por arquivo (RLock) para evitar corrupção em acessos
    concorrentes entre threads.
  - Escrita atômica (arquivo temporário único + rename) para não corromper
    o arquivo se o app crashar no meio da escrita ou duas threads salvarem
    juntas.
  - Logar falhas em vez de engolir silenciosamente (`except: pass`).
  - Se um arquivo existente estiver corrompido, faz backup em vez de
    simplesmente descartar os dados do usuário sem aviso.
"""
import json
import logging
import os
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

_locks_guard = threading.Lock()
_file_locks: dict[Path, threading.RLock] = {}


def _get_lock(path: Path) -> threading.RLock:
    resolved = path.resolve()
    with _locks_guard:
        lock = _file_locks.get(resolved)
        if lock is None:
            lock = threading.RLock()
            _file_locks[resolved] = lock
        return lock


def load_json(path: Path, default: Any) -> Any:
    """Lê `path` como JSON. Se não existir, retorna `default`.
    Se existir mas estiver corrompido, faz backup do arquivo e retorna
    `default` (nunca lança exceção para o chamador)."""
    path = Path(path)
    with _get_lock(path):
        if not path.exists():
            return default
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception as e:
            log.error("Falha ao ler %s (%s) — tratando como corrompido.", path, e)
            _backup_corrupted(path)
            return default


def save_json(path: Path, data: Any) -> bool:
    """Escreve `data` como JSON em `path` de forma atômica e thread-safe.
    Retorna True em sucesso, False em falha (loga o erro)."""
    path = Path(path)
    tmp_path: Path | None = None
    with _get_lock(path):
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            payload = json.dumps(data, ensure_ascii=False, indent=2)
            fd, tmp_name = tempfile.mkstemp(
                dir=str(path.parent),
                prefix=f".{path.name}.",
                suffix=".tmp",
            )
            tmp_path = Path(tmp_name)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    f.write(payload)
                    f.flush()
                    os.fsync(f.fileno())
            except Exception:
                # fdopen já fecha o fd se teve sucesso em criá-lo
                raise
            _replace_with_retry(tmp_path, path)
            return True
        except Exception as e:
            log.error("Falha ao salvar %s: %s", path, e)
            if tmp_path is not None:
                try:
                    tmp_path.unlink(missing_ok=True)
                except Exception:
                    pass
            return False


def _replace_with_retry(src: Path, dst: Path, attempts: int = 6, base_delay: float = 0.01) -> None:
    """No Windows, `os.replace` pode falhar transitoriamente com PermissionError
    (WinError 5) quando antivírus/indexador ou handles recém-fechados seguram o
    destino por alguns milissegundos. Tenta novamente com backoff curto."""
    for i in range(attempts):
        try:
            src.replace(dst)
            return
        except PermissionError:
            if i == attempts - 1:
                raise
            time.sleep(base_delay * (2 ** i))


def _backup_corrupted(path: Path) -> None:
    try:
        backup = path.with_suffix(path.suffix + ".corrupted")
        path.replace(backup)
        log.warning("Arquivo corrompido movido para %s — dados anteriores preservados ali.", backup)
    except Exception as e:
        log.error("Não foi possível salvar backup do arquivo corrompido %s: %s", path, e)
