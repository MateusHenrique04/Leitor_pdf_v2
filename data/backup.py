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

from config import (
    BOOKMARKS_FILE,
    HIGHLIGHTS_FILE,
    HISTORY_FILE,
    LIBRARY_FILE,
    PREFS_FILE,
    PRONUNCIATION_FILE,
    VOCABULARY_FILE,
)
from data._jsonio import save_json

BACKUP_FILES = {
    "library.json": LIBRARY_FILE,
    "highlights.json": HIGHLIGHTS_FILE,
    "history.json": HISTORY_FILE,
    "prefs.json": PREFS_FILE,
    "vocabulary.json": VOCABULARY_FILE,
    "bookmarks.json": BOOKMARKS_FILE,
    "pronunciation.json": PRONUNCIATION_FILE,
}

# Formato raiz esperado de cada arquivo e tamanho máximo descompactado
# (protege contra zip bomb e contra restaurar um arquivo qualquer).
_EXPECTED_TYPES = {
    "library.json": dict,
    "highlights.json": dict,
    "history.json": list,
    "prefs.json": dict,
    "vocabulary.json": list,
    "bookmarks.json": dict,
    "pronunciation.json": list,
}
MAX_ENTRY_BYTES = 50 * 1024 * 1024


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

    # 1) Lê e valida TUDO antes de gravar qualquer coisa: um backup com um
    #    arquivo ruim não deixa os dados metade restaurados, metade antigos.
    parsed: dict[str, object] = {}
    with zipfile.ZipFile(src_zip, "r") as zf:
        for info in zf.infolist():
            name = info.filename
            if name not in targets:
                continue
            if info.file_size > MAX_ENTRY_BYTES:
                raise ValueError(f"{name} é grande demais para um backup válido.")
            with zf.open(info) as entry_fp:
                raw_bytes = entry_fp.read(MAX_ENTRY_BYTES + 1)
            if len(raw_bytes) > MAX_ENTRY_BYTES:
                raise ValueError(f"{name} é grande demais para um backup válido.")
            data = json.loads(raw_bytes.decode("utf-8"))
            expected = _EXPECTED_TYPES.get(name)
            if expected is not None and not isinstance(data, expected):
                raise ValueError(f"{name} não tem o formato esperado.")
            parsed[name] = data

    # 2) Grava.
    restored: list[str] = []
    try:
        for name, data in parsed.items():
            if not save_json(targets[name], data):
                raise OSError(f"Falha ao gravar {name}")
            restored.append(name)
    finally:
        # 3) Descarta os caches em memória. Sem isso, a próxima alteração (virar
        #    página, fechar o app) gravaria os dados ANTIGOS por cima do backup.
        if restored:
            reload_caches()
    return restored


def reload_caches() -> None:
    """Faz os módulos de dados relerem o disco na próxima consulta."""
    import data.bookmarks as bookmarks
    import data.highlights as highlights
    import data.history as history
    import data.library as library
    import data.prefs as prefs
    import data.pronunciation as pronunciation
    import data.vocabulary as vocabulary

    for mod in (library, highlights, history, prefs, vocabulary, bookmarks, pronunciation):
        mod.reload()
