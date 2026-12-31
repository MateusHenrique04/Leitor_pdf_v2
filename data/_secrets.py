"""
data/_secrets.py — proteção local para segredos (ex.: refresh_token do Firebase).

No Windows usa a DPAPI do próprio sistema (`CryptProtectData` /
`CryptUnprotectData`), sem dependências extras: o token fica criptografado e
só pode ser lido pelo mesmo usuário nesta máquina. Em outros sistemas operacionais
retorna None (quem chama mantém compatibilidade).
"""
from __future__ import annotations

import base64
import logging
import sys

log = logging.getLogger(__name__)


if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    class _DATA_BLOB(ctypes.Structure):
        _fields_ = [
            ("cbData", wintypes.DWORD),
            ("pbData", ctypes.POINTER(ctypes.c_char)),
        ]

    _crypt32 = ctypes.windll.crypt32
    _kernel32 = ctypes.windll.kernel32
    _CRYPTPROTECT_UI_FORBIDDEN = 0x1

    def protect_secret(value: str) -> str | None:
        """Criptografa `value` com DPAPI e devolve em base64. None se falhar."""
        raw = value.encode("utf-8")
        if not raw:
            return None
        in_buf = ctypes.create_string_buffer(raw, len(raw))
        in_blob = _DATA_BLOB(len(raw), ctypes.cast(in_buf, ctypes.POINTER(ctypes.c_char)))
        out_blob = _DATA_BLOB()
        ok = _crypt32.CryptProtectData(
            ctypes.byref(in_blob),
            "LerComigo",
            None,
            None,
            None,
            _CRYPTPROTECT_UI_FORBIDDEN,
            ctypes.byref(out_blob),
        )
        if not ok:
            log.warning("Falha ao proteger segredo com DPAPI.")
            return None
        try:
            encrypted = ctypes.string_at(out_blob.pbData, out_blob.cbData)
            return base64.b64encode(encrypted).decode("ascii")
        finally:
            _kernel32.LocalFree(out_blob.pbData)

    def unprotect_secret(encoded: str) -> str | None:
        """Descriptografa um segredo base64 gerado por `protect_secret`."""
        try:
            encrypted = base64.b64decode(encoded.encode("ascii"))
        except Exception:
            return None
        if not encrypted:
            return None
        in_buf = ctypes.create_string_buffer(encrypted, len(encrypted))
        in_blob = _DATA_BLOB(len(encrypted), ctypes.cast(in_buf, ctypes.POINTER(ctypes.c_char)))
        out_blob = _DATA_BLOB()
        ok = _crypt32.CryptUnprotectData(
            ctypes.byref(in_blob),
            None,
            None,
            None,
            None,
            _CRYPTPROTECT_UI_FORBIDDEN,
            ctypes.byref(out_blob),
        )
        if not ok:
            log.warning("Falha ao descriptografar segredo com DPAPI.")
            return None
        try:
            raw = ctypes.string_at(out_blob.pbData, out_blob.cbData)
            return raw.decode("utf-8")
        except Exception:
            return None
        finally:
            _kernel32.LocalFree(out_blob.pbData)
else:
    _KEYRING_SERVICE = "LerComigo"
    _KEYRING_PREFIX = "keyring:"

    def protect_secret(value: str) -> str | None:
        """Em Linux/macOS tenta guardar o segredo no cofre do sistema via `keyring`
        (dependência opcional). Retorna um marcador `keyring:<chave>` ou None."""
        if not value:
            return None
        try:
            import hashlib

            import keyring

            key = hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]
            keyring.set_password(_KEYRING_SERVICE, key, value)
            return f"{_KEYRING_PREFIX}{key}"
        except Exception:
            return None

    def unprotect_secret(encoded: str) -> str | None:
        if not encoded or not encoded.startswith(_KEYRING_PREFIX):
            return None
        key = encoded[len(_KEYRING_PREFIX):]
        if not key:
            return None
        try:
            import keyring

            return keyring.get_password(_KEYRING_SERVICE, key)
        except Exception:
            return None
