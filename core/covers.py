"""
core/covers.py — detecção de capa real em PDFs, extração de metadados (título,
autor) e metadados de cache em disco.

Sem dependência de Qt para poder ser testado de forma isolada.
"""
from __future__ import annotations

import hashlib
import logging
import os
import re
import threading
from pathlib import Path

import pymupdf as fitz

from config import COVERS_DIR
from data._jsonio import load_json, save_json

log = logging.getLogger(__name__)

_META_FILE = "meta.json"

_JUNK_TITLES = frozenset({
    "untitled", "document", "microsoft word", "sem título", "sem titulo",
    "livro", "book", "pdf", "default", "cover", "capa",
})
_JUNK_AUTHORS = frozenset({
    "unknown", "autor", "user", "admin", "administrator",
    "anonymous", "(anonymous)", "usuario", "usuário", "none", "n/a",
})
_BAD_TITLE_PREFIXES = (
    "microsoft word -", "microsoft powerpoint -", "untitled", "scan", "img_",
)


# ──────────────────────────────────────────────────────────────────
# Metadados
# ──────────────────────────────────────────────────────────────────

def _is_usable_title(title: str, fallback_title: str = "") -> bool:
    t = (title or "").strip()
    if len(t) < 2:
        return False
    low = t.casefold()
    low_clean = low.lstrip("([{\"' ").strip()
    if low in _JUNK_TITLES or low_clean in _JUNK_TITLES:
        return False
    if any(low.startswith(p) or low_clean.startswith(p) for p in _BAD_TITLE_PREFIXES):
        return False
    if re.fullmatch(r"[\d_\-\.\s]+", t):
        return False
    # Palavra única curta totalmente em minúsculas (ex.: "lish", truncado de "English")
    # sem relação com o nome do arquivo costuma ser metadado corrompido.
    if fallback_title and " " not in t and t.islower() and len(t) <= 6:
        if low not in fallback_title.casefold():
            return False
    return True


def extract_book_meta(doc, fallback_title: str = "") -> dict[str, str]:
    """Extrai título e autor dos metadados do PDF."""
    raw_meta = doc.metadata or {}
    meta_title = str(raw_meta.get("title") or "").strip()
    meta_author = str(raw_meta.get("author") or "").strip()

    if meta_author.casefold() in _JUNK_AUTHORS:
        meta_author = ""

    title = meta_title if _is_usable_title(meta_title, fallback_title) else (fallback_title or "").strip()
    return {
        "title": title,
        "author": meta_author,
    }


# ──────────────────────────────────────────────────────────────────
# Detecção: a 1ª página parece uma capa visual?
# ──────────────────────────────────────────────────────────────────

def looks_like_cover(page) -> bool:
    """Retorna True se a página parece uma capa ilustrada/colorida e False se
    parece apenas texto corrido ou folha de rosto em fundo branco."""
    try:
        rect = page.rect
        page_area = float(rect.width) * float(rect.height)
        if page_area <= 0:
            return False

        # 1) Verifica se há imagem cobrindo parte relevante da página
        images = page.get_images(full=True) or []
        total_img_area = 0.0
        for img in images[:12]:
            xref = img[0]
            try:
                rects = page.get_image_rects(xref)
            except Exception:
                continue
            for r in rects:
                inter = r & rect
                if not inter.is_empty:
                    area = float(inter.width) * float(inter.height)
                    if area / page_area >= 0.30:
                        return True
                    total_img_area += area
        if total_img_area / page_area >= 0.38:
            return True

        # 2) Amostra visual rápida: capas coloridas/escuras têm menos fundo branco
        scale = min(64.0 / max(rect.height, 1.0), 48.0 / max(rect.width, 1.0))
        pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
        samples = pix.samples
        n_pixels = pix.width * pix.height
        if n_pixels <= 0 or pix.n < 3:
            return False

        step = pix.n
        white_pixels = 0
        for i in range(0, len(samples), step):
            r, g, b = samples[i], samples[i + 1], samples[i + 2]
            if r >= 232 and g >= 232 and b >= 232:
                white_pixels += 1
        non_white_ratio = 1.0 - (white_pixels / n_pixels)
        return non_white_ratio >= 0.45
    except Exception:
        log.debug("Falha ao analisar se página é capa; assumindo que não.", exc_info=True)
        return False


# ──────────────────────────────────────────────────────────────────
# Cache de capas e overrides manuais
# ──────────────────────────────────────────────────────────────────

def cover_cache_file(path: str, covers_dir: Path | None = None) -> Path:
    base = covers_dir or COVERS_DIR
    st = os.stat(path)
    key = f"{path}|{st.st_size}|{int(st.st_mtime)}"
    return base / (hashlib.sha1(key.encode("utf-8")).hexdigest() + ".png")


def _meta_path(covers_dir: Path | None = None) -> Path:
    return (covers_dir or COVERS_DIR) / _META_FILE


_meta_lock = threading.Lock()


def get_cover_meta(path: str, covers_dir: Path | None = None) -> dict:
    with _meta_lock:
        data = load_json(_meta_path(covers_dir), {})
    entry = data.get(path) if isinstance(data, dict) else None
    return dict(entry) if isinstance(entry, dict) else {}


def set_cover_meta(path: str, *, mode: str | None = None, source: str | None = None,
                   covers_dir: Path | None = None) -> None:
    p = _meta_path(covers_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    with _meta_lock:
        data = load_json(p, {})
        if not isinstance(data, dict):
            data = {}
        entry = dict(data.get(path) or {})
        if mode is not None:
            entry["mode"] = mode
        if source is not None:
            entry["source"] = source
        data[path] = entry
        save_json(p, data)


def remove_cover_meta(path: str, covers_dir: Path | None = None) -> None:
    p = _meta_path(covers_dir)
    with _meta_lock:
        if not p.exists():
            return
        data = load_json(p, {})
        if isinstance(data, dict) and path in data:
            data.pop(path, None)
            save_json(p, data)
