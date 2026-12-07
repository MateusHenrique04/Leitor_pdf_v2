"""
core/firebase_sync.py — cliente REST do Firebase (Auth + Realtime Database).
Sem SDK: só `requests`. Tudo aqui bloqueia na rede.
"""
import time
import uuid

import requests

API_KEY = "AIzaSyCh4bQwxR8wyENpotW0npK_FlJHYtLZNvI"
DB_URL = "https://lectorsync-41aae-default-rtdb.firebaseio.com"


class FirebaseSync:
    def __init__(self, device_id=None):
        self.device_id = device_id or f"desktop-{uuid.uuid4().hex[:8]}"
        self.uid = None
        self._id_token = None
        self._refresh_token = None
        self._expires_at = 0

    @property
    def refresh_token(self):
        return self._refresh_token

    def sign_in(self, email, senha):
        r = requests.post(
            "https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword",
            params={"key": API_KEY},
            json={"email": email, "password": senha, "returnSecureToken": True},
            timeout=15,
        )
        r.raise_for_status()
        d = r.json()
        self.uid = d["localId"]
        self._id_token = d["idToken"]
        self._refresh_token = d["refreshToken"]
        self._expires_at = time.time() + int(d["expiresIn"])

    def restore(self, refresh_token):
        """Retoma a sessão sem pedir a senha de novo."""
        self._refresh_token = refresh_token
        self._expires_at = 0
        self._token()

    def _token(self):
        if time.time() > self._expires_at - 60:
            r = requests.post(
                "https://securetoken.googleapis.com/v1/token",
                params={"key": API_KEY},
                data={"grant_type": "refresh_token",
                      "refresh_token": self._refresh_token},
                timeout=15,
            )
            r.raise_for_status()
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
        r = requests.get(self._url(book_key),
                         params={"auth": token}, timeout=15)
        r.raise_for_status()
        return r.json()

    def save_progress(self, book_key, last_page, finished=False):
        token = self._token()
        corpo = {
            "lastPage": int(last_page),
            "finished": bool(finished),
            "updatedAt": {".sv": "timestamp"},
            "deviceId": self.device_id,
        }
        r = requests.put(self._url(book_key),
                         params={"auth": token}, json=corpo, timeout=15)
        r.raise_for_status()
