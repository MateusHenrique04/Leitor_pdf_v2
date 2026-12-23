"""Testes de data/history.py — registro e leitura de sessões."""
import data.history as history_mod


def test_history_add_and_list_sessions(monkeypatch, tmp_path):
    monkeypatch.setattr(history_mod, "HISTORY_FILE", tmp_path / "history.json")
    monkeypatch.setattr(history_mod, "_cache", None)

    assert history_mod.all_sessions() == []
    history_mod.add_session("22/12/2026 10:00", "00h 15m 00s", 900.0, "Livro.pdf")
    sessions = history_mod.all_sessions()
    assert len(sessions) == 1
    assert sessions[0]["book"] == "Livro.pdf"
    assert sessions[0]["seconds"] == 900.0

    # Mutar a lista retornada não deve corromper o cache interno
    sessions.append({"fake": True})
    assert len(history_mod.all_sessions()) == 1


def test_history_update_session(monkeypatch, tmp_path):
    monkeypatch.setattr(history_mod, "HISTORY_FILE", tmp_path / "history.json")
    monkeypatch.setattr(history_mod, "_cache", None)

    idx = history_mod.add_session("22/12/2026 10:00", "00h 05m 00s", 300.0, "Livro.pdf")
    assert idx == 0

    assert history_mod.update_session(idx, "22/12/2026 10:00", "00h 15m 00s", 900.0, "Livro.pdf") is True
    sessions = history_mod.all_sessions()
    assert len(sessions) == 1
    assert sessions[0]["seconds"] == 900.0
    assert sessions[0]["duration"] == "00h 15m 00s"

    assert history_mod.update_session(5, "22/12/2026 10:00", "00h 01m 00s", 60.0, "Outro.pdf") is False
    assert history_mod.update_session(-1, "22/12/2026 10:00", "00h 01m 00s", 60.0, "Outro.pdf") is False
    assert len(history_mod.all_sessions()) == 1
