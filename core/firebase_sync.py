"""
core/firebase_sync.py — cliente REST do Firebase (Auth + Realtime Database).
Sem SDK: só `requests`. Tudo aqui bloqueia na rede.
"""
import os
import threading
import time
import uuid

import requests

API_KEY = os.environ.get("FIREBASE_API_KEY", "AIzaSyCh4bQwxR8wyENpotW0npK_FlJHYtLZNvI")
DB_URL = os.environ.get(
    "FIREBASE_DB_URL",
    "https://lectorsync-41aae-default-rtdb.firebaseio.com",
).rstrip("/")

_TRANSIENT_STATUS = {429, 502, 503, 504}
_MAX_RETRIES = 2
_RETRY_BACKOFF_S = 0.5


class FirebaseSync:
    def __init__(self, device_id=None, session=None):
        self.device_id = device_id or f"desktop-{uuid.uuid4().hex[:8]}"
        self.uid = None
        self._id_token = None
        self._refresh_token = None
        self._expires_at = 0
        self._session = session or requests.Session()
        self._token_lock = threading.Lock()

    @property
    def refresh_token(self):
        return self._refresh_token

    def _request(self, method: str, url: str, **kwargs):
        kwargs.setdefault("timeout", 15)
        last_exc: Exception | None = None
        for attempt in range(_MAX_RETRIES + 1):
            try:
                r = self._session.request(method, url, **kwargs)
            except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as exc:
                last_exc = exc
                if attempt < _MAX_RETRIES:
                    time.sleep(_RETRY_BACKOFF_S * (2 ** attempt))
                    continue
                raise
            if r.status_code in _TRANSIENT_STATUS and attempt < _MAX_RETRIES:
                time.sleep(_RETRY_BACKOFF_S * (2 ** attempt))
                continue
            r.raise_for_status()
            return r
        assert last_exc is not None
        raise last_exc

    def sign_in(self, email, senha):
        r = self._request(
            "POST",
            "https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword",
            params={"key": API_KEY},
            json={"email": email, "password": senha, "returnSecureToken": True},
        )
        d = r.json()
        with self._token_lock:
            self.uid = d["localId"]
            self._id_token = d["idToken"]
            self._refresh_token = d["refreshToken"]
            self._expires_at = time.time() + int(d["expiresIn"])

    def restore(self, refresh_token):
        """Retoma a sessão sem pedir a senha de novo."""
        with self._token_lock:
            self._refresh_token = refresh_token
            self._expires_at = 0
        self._token()

    def _token(self):
        with self._token_lock:
            if time.time() > self._expires_at - 60:
                r = self._request(
                    "POST",
                    "https://securetoken.googleapis.com/v1/token",
                    params={"key": API_KEY},
                    data={"grant_type": "refresh_token",
                          "refresh_token": self._refresh_token},
                )
                d = r.json()
                self._id_token = d["id_token"]
                self._refresh_token = d["refresh_token"]
                self.uid = d.get("user_id", self.uid)
                self._expires_at = time.time() + int(d["expires_in"])
            return self._id_token

    def _url(self, book_key):
        return f"{DB_URL}/users/{self.uid}/books/{book_key}.json"

    def get_progress(self, book_key):
        """Retorna dict com lastPage etc., ou None se o livro não existe."""
        token = self._token()
        r = self._request("GET", self._url(book_key), params={"auth": token})
        return r.json()

    def save_progress(self, book_key, last_page, finished=False):
        """Grava o progresso. Retorna o `updatedAt` resolvido pelo servidor
        (ms desde a época) quando a resposta o traz, senão None."""
        token = self._token()
        corpo = {
            "lastPage": int(last_page),
            "finished": bool(finished),
            "updatedAt": {".sv": "timestamp"},
            "deviceId": self.device_id,
        }
        r = self._request("PUT", self._url(book_key), params={"auth": token}, json=corpo)
        try:
            ts = r.json().get("updatedAt")
        except Exception:
            return None
        return ts if isinstance(ts, int) and not isinstance(ts, bool) else None
