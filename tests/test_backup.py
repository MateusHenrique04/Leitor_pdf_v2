"""Testes de data/backup.py — backup e restauração .zip seguros."""
import json
import zipfile

import pytest

import data.backup as backup_mod


def test_backup_and_restore_roundtrip_excludes_unknown_files(tmp_path):
    src_dir = tmp_path / "src"
    dst_dir = tmp_path / "dst"
    src_dir.mkdir()
    dst_dir.mkdir()

    src_map = {
        "library.json": src_dir / "library.json",
        "highlights.json": src_dir / "highlights.json",
        "history.json": src_dir / "history.json",
        "prefs.json": src_dir / "prefs.json",
    }
    dst_map = {k: dst_dir / k for k in src_map}

    src_map["library.json"].write_text(json.dumps({"/a.pdf": {"last_page": 4}}), encoding="utf-8")
    src_map["prefs.json"].write_text(json.dumps({"voice": "Antonio"}), encoding="utf-8")

    zip_path = tmp_path / "backup.zip"
    included = backup_mod.create_backup(zip_path, file_map=src_map)
    assert sorted(included) == ["library.json", "prefs.json"]

    # Injeta um arquivo inesperado (ex.: sync_session.json) no zip — deve ser ignorado
    with zipfile.ZipFile(zip_path, "a") as zf:
        zf.writestr("sync_session.json", json.dumps({"refresh_token": "secret"}))

    restored = backup_mod.restore_backup(zip_path, file_map=dst_map)
    assert sorted(restored) == ["library.json", "prefs.json"]
    assert not (dst_dir / "sync_session.json").exists()
    assert json.loads(dst_map["library.json"].read_text(encoding="utf-8")) == {
        "/a.pdf": {"last_page": 4}
    }


def _zip_with(tmp_path, entries: dict):
    path = tmp_path / "b.zip"
    with zipfile.ZipFile(path, "w") as zf:
        for name, content in entries.items():
            zf.writestr(name, content)
    return path


def test_restore_reloads_in_memory_caches(tmp_path, monkeypatch):
    """Regressão: o cache antigo em memória era gravado por cima do backup
    restaurado na próxima alteração (virar página, fechar o app)."""
    import config
    import data.library as lib

    library_file = tmp_path / "library.json"
    monkeypatch.setattr(lib, "LIBRARY_FILE", library_file)
    monkeypatch.setattr(config, "LIBRARY_FILE", library_file)
    lib._cache = None
    try:
        lib.add("/antigo.pdf")
        zip_path = _zip_with(tmp_path, {
            "library.json": json.dumps({"/novo.pdf": {"last_page": 9}}),
        })
        backup_mod.restore_backup(zip_path, file_map={"library.json": library_file})

        # Alteração depois do restore não pode ressuscitar a biblioteca antiga.
        lib.save_position("/novo.pdf", 10)
        saved = json.loads(library_file.read_text(encoding="utf-8"))
        assert "/antigo.pdf" not in saved
        assert saved["/novo.pdf"]["last_page"] == 10
    finally:
        lib._cache = None


def test_restore_rejects_wrong_type_without_writing_anything(tmp_path):
    dst = {k: tmp_path / k for k in ("library.json", "history.json")}
    zip_path = _zip_with(tmp_path, {
        "library.json": json.dumps({"/a.pdf": {}}),
        "history.json": json.dumps({"isto": "devia ser lista"}),
    })
    with pytest.raises(ValueError):
        backup_mod.restore_backup(zip_path, file_map=dst)
    assert not dst["library.json"].exists()
    assert not dst["history.json"].exists()


def test_restore_rejects_oversized_entry(tmp_path, monkeypatch):
    monkeypatch.setattr(backup_mod, "MAX_ENTRY_BYTES", 10)
    dst = {"library.json": tmp_path / "library.json"}
    zip_path = _zip_with(tmp_path, {"library.json": json.dumps({"/x.pdf": {"a": 1}})})
    with pytest.raises(ValueError):
        backup_mod.restore_backup(zip_path, file_map=dst)
    assert not dst["library.json"].exists()
