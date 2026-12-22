"""
data/backup.py — exportação e restauração de dados do usuário em `.zip`.

Inclui apenas arquivos de leitura do usuário:
  - library.json
  - highlights.json
  - history.json
  - prefs.json

Por segurança, `sync_session.json` (refresh_token) e `book_keys.json`
NUNCA são incluídos no backup.
"""
from __future__ import annotations

import json
import zipfile
from pathlib import Path

from config import HIGHLIGHTS_FILE, HISTORY_FILE, LIBRARY_FILE, PREFS_FILE
from data._jsonio import save_json

BACKUP_FILES = {
    "library.json": LIBRARY_FILE,
    "highlights.json": HIGHLIGHTS_FILE,
    "history.json": HISTORY_FILE,
    "prefs.json": PREFS_FILE,
}


def create_backup(dest_zip: Path, file_map: dict[str, Path] | None = None) -> list[str]:
    """Gera um `.zip` com os arquivos existentes. Retorna os nomes incluídos."""
    targets = file_map if file_map is not None else BACKUP_FILES
    dest_zip = Path(dest_zip)
    dest_zip.parent.mkdir(parents=True, exist_ok=True)
    included: list[str] = []
    with zipfile.ZipFile(dest_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for arcname, path in targets.items():
            path = Path(path)
            if path.exists():
                zf.write(path, arcname=arcname)
                included.append(arcname)
    return included


def restore_backup(src_zip: Path, file_map: dict[str, Path] | None = None) -> list[str]:
    """Restaura somente arquivos conhecidos a partir de `src_zip` com escrita atômica.
    Lança ValueError/OSError em caso de JSON inválido ou arquivo corrompido."""
    targets = file_map if file_map is not None else BACKUP_FILES
    src_zip = Path(src_zip)
    restored: list[str] = []
    with zipfile.ZipFile(src_zip, "r") as zf:
        for name in zf.namelist():
            if name not in targets:
                continue
            raw = zf.read(name).decode("utf-8")
            parsed = json.loads(raw)
            if not save_json(targets[name], parsed):
                raise OSError(f"Falha ao gravar {name}")
            restored.append(name)
    return restored
