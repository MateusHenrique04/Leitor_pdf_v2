"""Testes de core/firebase_sync.py com sessão HTTP fake (sem rede)."""
import requests

from core import firebase_sync as fs


class FakeResponse:
    def __init__(self, status_code: int, payload=None):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


class FakeSession:
    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = []

    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def test_sign_in_and_save_get_progress():
    session = FakeSession([
        FakeResponse(200, {
            "localId": "u1",
            "idToken": "id-1",
            "refreshToken": "ref-1",
            "expiresIn": "3600",
        }),
        FakeResponse(200, {}),
        FakeResponse(200, {"lastPage": 12, "finished": False}),
    ])
    fb = fs.FirebaseSync(device_id="dev-1", session=session)
    fb.sign_in("a@b.com", "secret")
    assert fb.uid == "u1"
    assert fb.refresh_token == "ref-1"

    fb.save_progress("hash123", 12, finished=False)
    assert session.calls[1][0] == "PUT"
    assert session.calls[1][2]["json"]["lastPage"] == 12
    assert session.calls[1][2]["json"]["deviceId"] == "dev-1"

    assert fb.get_progress("hash123") == {"lastPage": 12, "finished": False}


def test_restore_refreshes_token():
    session = FakeSession([
        FakeResponse(200, {
            "id_token": "id-new",
            "refresh_token": "ref-new",
            "user_id": "u2",
            "expires_in": "3600",
        }),
    ])
    fb = fs.FirebaseSync(device_id="dev-2", session=session)
    fb.restore("ref-old")
    assert fb.uid == "u2"
    assert fb.refresh_token == "ref-new"


def test_request_retries_on_transient_error(monkeypatch):
    monkeypatch.setattr(fs.time, "sleep", lambda _s: None)
    session = FakeSession([
        FakeResponse(503),
        requests.exceptions.Timeout("timeout"),
        FakeResponse(200, {"lastPage": 3}),
    ])
    fb = fs.FirebaseSync(device_id="dev-3", session=session)
    fb.uid = "u3"
    fb._id_token = "tok"
    fb._expires_at = fs.time.time() + 3600

    assert fb.get_progress("abc") == {"lastPage": 3}
    assert len(session.calls) == 3
