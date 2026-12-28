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
from data._secrets import protect_secret, unprotect_secret

log = logging.getLogger(__name__)

_DIR = Path(LIBRARY_FILE).parent
_SESSION_FILE = _DIR / "sync_session.json"
_KEYS_FILE = _DIR / "book_keys.json"


def _read_session() -> tuple[dict, bool]:
    """Lê `sync_session.json`. Retorna `(dados, precisa_migrar)`.
    Se encontrar `refresh_token` em texto puro, converte em memória para que
    o chamador possa regravá-lo protegido via DPAPI."""
    raw = load_json(_SESSION_FILE, {})
    if not isinstance(raw, dict):
        return {}, False
    out = {"device_id": raw.get("device_id"), "refresh_token": None}
    migrated = False
    protected = raw.get("refresh_token_dpapi")
    plain = raw.get("refresh_token")
    if isinstance(protected, str) and protected:
        token = unprotect_secret(protected)
        if token:
            out["refresh_token"] = token
    elif isinstance(plain, str) and plain:
        out["refresh_token"] = plain
        migrated = True
    return out, migrated


def remote_page_to_offer(remote, device_id: str, local_page: int,
                         local_ts: int, sync_ts: int | None) -> int:
    """
    Decide se a posição remota deve ser oferecida ao usuário. Retorna a
    página (0-based) ou -1.

    `sync_ts` é o maior `updatedAt` do servidor já visto neste aparelho
    para o livro. Quando existe, a comparação é servidor × servidor e o
    relógio do PC não interfere. Só livros que nunca sincronizaram caem na
    comparação antiga com o carimbo local (`local_ts`).
    """
    if not isinstance(remote, dict) or remote.get("deviceId") == device_id:
        return -1
    try:
        r_page = int(remote.get("lastPage", -1))
        r_ts = int(remote.get("updatedAt", 0))
    except (TypeError, ValueError):
        return -1
    if r_page < 0 or r_page == local_page:
        return -1
    baseline = sync_ts if sync_ts else local_ts
    return r_page if r_ts > int(baseline or 0) else -1


class SyncService:
    def __init__(self):
        s, migrated = _read_session()
        self.device_id = s.get("device_id") or f"desktop-{uuid.uuid4().hex[:8]}"
        self._refresh_token = s.get("refresh_token")
        self._fb = FirebaseSync(device_id=self.device_id)
        self._keys: dict[str, str] = {}
        self._keys_lock = threading.Lock()
        self._session_lock = threading.Lock()
        if not s.get("device_id") or migrated:
            self._persist()

    def _persist(self):
        with self._session_lock:
            payload: dict[str, str | None] = {"device_id": self.device_id}
            if self._refresh_token:
                protected = protect_secret(self._refresh_token)
                if protected is not None:
                    payload["refresh_token_dpapi"] = protected
                else:
                    payload["refresh_token"] = self._refresh_token
            ok = save_json(_SESSION_FILE, payload)
            if not ok:
                log.warning("Sessão de sincronização não pôde ser salva.")

    @property
    def has_session(self) -> bool:
        with self._session_lock:
            return bool(self._refresh_token)

    def login(self, email: str, senha: str):
        self._fb.sign_in(email, senha)
        with self._session_lock:
            self._refresh_token = self._fb.refresh_token
        self._persist()

    def restore(self):
        with self._session_lock:
            token = self._refresh_token
        self._fb.restore(token)
        with self._session_lock:
            self._refresh_token = self._fb.refresh_token
        self._persist()

    def _key_for(self, path: str) -> str:
        with self._keys_lock:
            if path not in self._keys:
                self._keys[path] = book_key_cached(path, str(_KEYS_FILE))
            return self._keys[path]

    def push(self, path: str, page: int, finished: bool) -> int | None:
        """Envia o progresso; retorna o carimbo de tempo do servidor (ou None)."""
        return self._fb.save_progress(self._key_for(path), page, finished)

    def pull(self, path: str):
        return self._fb.get_progress(self._key_for(path))
