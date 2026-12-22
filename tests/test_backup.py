"""Testes de data/backup.py — backup e restauração .zip seguros."""
import json
import zipfile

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
