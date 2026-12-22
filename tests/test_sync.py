"""Testes de data/sync.py com FirebaseSync dublê e arquivos isolados."""
import data.sync as sync_mod


def test_sync_service_persists_session_and_routes_push_pull(monkeypatch, tmp_path):
    monkeypatch.setattr(sync_mod, "_SESSION_FILE", tmp_path / "sync_session.json")
    monkeypatch.setattr(sync_mod, "_KEYS_FILE", tmp_path / "book_keys.json")

    calls = []

    class FakeFB:
        def __init__(self, device_id=None):
            self.device_id = device_id
            self.refresh_token = None

        def sign_in(self, email, senha):
            calls.append(("sign_in", email, senha))
            self.refresh_token = "tok-1"

        def restore(self, token):
            calls.append(("restore", token))
            self.refresh_token = "tok-2"

        def save_progress(self, key, page, finished):
            calls.append(("save", key, page, finished))

        def get_progress(self, key):
            calls.append(("get", key))
            return {"lastPage": 7}

    monkeypatch.setattr(sync_mod, "FirebaseSync", FakeFB)
    pdf = tmp_path / "livro.pdf"
    pdf.write_bytes(b"pdf-data")

    svc = sync_mod.SyncService()
    assert not svc.has_session
    svc.login("user@test.com", "pw")
    assert svc.has_session

    svc.push(str(pdf), 7, True)
    assert svc.pull(str(pdf)) == {"lastPage": 7}

    # Nova instância retoma device_id e refresh_token salvos no disco
    svc2 = sync_mod.SyncService()
    assert svc2.device_id == svc.device_id
    assert svc2.has_session
    svc2.restore()
    assert any(c[0] == "restore" and c[1] == "tok-1" for c in calls)
    assert list(tmp_path.glob("*.tmp")) == []
