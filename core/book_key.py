"""
core/book_key.py — chave do livro para a sincronização.
É o SHA-256 do conteúdo do PDF: o mesmo arquivo gera a mesma chave em
qualquer aparelho, sem enviar o arquivo.
"""
import hashlib
import json
import os


def book_key(caminho_pdf):
    """SHA-256 do conteúdo do arquivo, em hexadecimal minúsculo."""
    h = hashlib.sha256()
    with open(caminho_pdf, "rb") as f:
        for bloco in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloco)
    return h.hexdigest()


def book_key_cached(caminho_pdf, arquivo_cache="book_keys.json"):
    """Usa o hash salvo se o arquivo não mudou (mesmo tamanho e data)."""
    caminho_pdf = os.path.abspath(caminho_pdf)
    st = os.stat(caminho_pdf)
    assinatura = {"size": st.st_size, "mtime": int(st.st_mtime)}

    try:
        with open(arquivo_cache, "r", encoding="utf-8") as f:
            cache = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        cache = {}

    item = cache.get(caminho_pdf)
    if item and item.get("size") == assinatura["size"] \
            and item.get("mtime") == assinatura["mtime"]:
        return item["key"]

    chave = book_key(caminho_pdf)
    cache[caminho_pdf] = {**assinatura, "key": chave}
    with open(arquivo_cache, "w", encoding="utf-8") as f:
        json.dump(cache, f, indent=2)
    return chave
