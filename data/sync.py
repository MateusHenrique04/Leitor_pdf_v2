"""
data/sync.py — progresso de leitura no Firebase.
Tudo aqui bloqueia na rede: chame SEMPRE de thread de fundo.
"""
import logging
import threading
import uuid
from pathlib import Path

from config import LIBRARY_FILE
from core.book_key import book_key_cached
from core.firebase_sync import FirebaseSync
from data._jsonio import load_json, save_json

log = logging.getLogger(__name__)

_DIR = Path(LIBRARY_FILE).parent
_SESSION_FILE = _DIR / "sync_session.json"
_KEYS_FILE = _DIR / "book_keys.json"


def _read_session() -> dict:
    data = load_json(_SESSION_FILE, {})
    return data if isinstance(data, dict) else {}


class SyncService:
    def __init__(self):
        s = _read_session()
        self.device_id = s.get("device_id") or f"desktop-{uuid.uuid4().hex[:8]}"
        self._refresh_token = s.get("refresh_token")
        self._fb = FirebaseSync(device_id=self.device_id)
        self._keys: dict[str, str] = {}
        self._keys_lock = threading.Lock()
        self._session_lock = threading.Lock()
        if not s.get("device_id"):
            self._persist()

    def _persist(self):
        with self._session_lock:
            ok = save_json(_SESSION_FILE, {
                "device_id": self.device_id,
                "refresh_token": self._refresh_token,
            })
            if not ok:
                log.warning("Sessão de sincronização não pôde ser salva.")

    @property
    def has_session(self) -> bool:
        return bool(self._refresh_token)

    def login(self, email: str, senha: str):
        self._fb.sign_in(email, senha)
        self._refresh_token = self._fb.refresh_token
        self._persist()

    def restore(self):
        self._fb.restore(self._refresh_token)
        self._refresh_token = self._fb.refresh_token
        self._persist()

    def _key_for(self, path: str) -> str:
        with self._keys_lock:
            if path not in self._keys:
                self._keys[path] = book_key_cached(path, str(_KEYS_FILE))
            return self._keys[path]

    def push(self, path: str, page: int, finished: bool):
        self._fb.save_progress(self._key_for(path), page, finished)

    def pull(self, path: str):
        return self._fb.get_progress(self._key_for(path))
