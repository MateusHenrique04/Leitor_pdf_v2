"""
core/book_key.py — chave do livro para a sincronização.
É o SHA-256 do conteúdo do PDF: o mesmo arquivo gera a mesma chave em
qualquer aparelho, sem enviar o arquivo.
"""
import hashlib
import os
import threading
from pathlib import Path

from data._jsonio import load_json, save_json

_cache_lock = threading.Lock()


def book_key(caminho_pdf):
    """SHA-256 do conteúdo do arquivo, em hexadecimal minúsculo."""
    h = hashlib.sha256()
    with open(caminho_pdf, "rb") as f:
        for bloco in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloco)
    return h.hexdigest()


def book_key_cached(caminho_pdf, arquivo_cache="book_keys.json"):
    """Usa o hash salvo se o arquivo não mudou (mesmo tamanho e mtime_ns)."""
    caminho_pdf = os.path.abspath(caminho_pdf)
    cache_path = Path(arquivo_cache)
    st = os.stat(caminho_pdf)
    assinatura = {"size": st.st_size, "mtime": int(st.st_mtime), "mtime_ns": st.st_mtime_ns}

    with _cache_lock:
        raw = load_json(cache_path, {})
        cache = raw if isinstance(raw, dict) else {}

        item = cache.get(caminho_pdf)
        if isinstance(item, dict) and item.get("key") \
                and item.get("size") == assinatura["size"] \
                and item.get("mtime_ns") == assinatura["mtime_ns"]:
            return item["key"]

    chave = book_key(caminho_pdf)
    with _cache_lock:
        raw = load_json(cache_path, {})
        cache = raw if isinstance(raw, dict) else {}
        cache[caminho_pdf] = {**assinatura, "key": chave}
        save_json(cache_path, cache)
    return chave
