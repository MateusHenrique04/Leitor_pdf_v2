"""Testes das melhorias de segurança da Fase 2:
- proteção do refresh_token via DPAPI e migração de texto puro
- validação das regras do Firebase (database.rules.json)
- escolha segura da pasta de dados em config.py
"""
import json
import sys
from pathlib import Path

import pytest

import config
import data._secrets as secrets
import data.sync as sync_mod


@pytest.mark.skipif(sys.platform != "win32", reason="DPAPI só existe no Windows")
def test_dpapi_roundtrip():
    token = "refresh-token-de-teste-123456"
    protected = secrets.protect_secret(token)
    assert protected is not None
    assert token not in protected
    assert secrets.unprotect_secret(protected) == token
    assert secrets.unprotect_secret("nao-e-base64-valido!!!") is None


def test_sync_migrates_plaintext_token_to_dpapi(monkeypatch, tmp_path):
    session_file = tmp_path / "sync_session.json"
    session_file.write_text(
        json.dumps({"device_id": "dev-old", "refresh_token": "plain-tok"}),
        encoding="utf-8",
    )
    monkeypatch.setattr(sync_mod, "_SESSION_FILE", session_file)
    monkeypatch.setattr(sync_mod, "_KEYS_FILE", tmp_path / "book_keys.json")
    monkeypatch.setattr(sync_mod, "protect_secret", lambda v: f"enc:{v}")
    monkeypatch.setattr(sync_mod, "unprotect_secret", lambda v: v[4:] if v.startswith("enc:") else None)

    svc = sync_mod.SyncService()
    assert svc.device_id == "dev-old"
    assert svc.has_session
    assert svc._refresh_token == "plain-tok"

    saved = json.loads(session_file.read_text(encoding="utf-8"))
    assert "refresh_token" not in saved
    assert saved["refresh_token_dpapi"] == "enc:plain-tok"

    # Releitura recupera o token protegido
    svc2 = sync_mod.SyncService()
    assert svc2._refresh_token == "plain-tok"


def test_database_rules_has_strict_validation():
    rules_path = Path(config.__file__).resolve().parent / "database.rules.json"
    rules = json.loads(rules_path.read_text(encoding="utf-8"))
    book_rules = rules["rules"]["users"]["$uid"]["books"]["$bookKey"]
    assert "$bookKey.matches(/^[0-9a-f]{64}$/)" in book_rules[".validate"]
    assert "<= 100000" in book_rules["lastPage"][".validate"]
    assert "<= now" in book_rules["updatedAt"][".validate"]
    assert book_rules["$other"][".validate"] is False


def test_pick_base_dir_portable_and_frozen(monkeypatch, tmp_path):
    app_dir = tmp_path / "app"
    appdata = tmp_path / "appdata"
    app_dir.mkdir()
    appdata.mkdir()
    monkeypatch.setenv("APPDATA", str(appdata))
    monkeypatch.delenv("LERCOMIGO_PORTABLE", raising=False)
    monkeypatch.setattr(config, "_FROZEN_BASE", app_dir)
    monkeypatch.setattr(sys, "frozen", True, raising=False)

    # Sem dados locais nem .portable → vai para %APPDATA%\LerComigo
    assert config._pick_base_dir() == appdata / "LerComigo"

    # Com .portable → fica na pasta do app
    (app_dir / ".portable").write_text("", encoding="utf-8")
    assert config._pick_base_dir() == app_dir
