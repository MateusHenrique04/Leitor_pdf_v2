"""
core/quick_import.py — cria um PDF limpo e legível a partir de texto colado
ou de um artigo da web (URL), para ler e ouvir com todas as ferramentas do
Ler Comigo (TTS, dicionário, tradutor, grifos).
"""
from __future__ import annotations

import datetime
import html
import re
from pathlib import Path

import pymupdf as fitz
import requests
from bs4 import BeautifulSoup

import config
from core.http_cache import DEFAULT_USER_AGENT


def _safe_filename(title: str) -> str:
    clean = re.sub(r'[\\/:*?"<>|]+', "", (title or "").strip())
    clean = re.sub(r"\s+", " ", clean).strip()[:80]
    return clean or f"Leitura_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"


def extract_article_from_html(raw_html: str, fallback_title: str = "Artigo Web") -> tuple[str, str]:
    """Extrai `(título, texto_limpo)` de uma página HTML."""
    soup = BeautifulSoup(raw_html or "", "html.parser")
    for tag in soup(["script", "style", "nav", "header", "footer", "aside", "noscript", "svg"]):
        tag.decompose()
    title_tag = soup.find("h1") or soup.find("title")
    title = title_tag.get_text(" ", strip=True) if title_tag else fallback_title
    container = soup.find("article") or soup.find("main") or soup.body or soup
    paragraphs = []
    for el in container.find_all(["h1", "h2", "h3", "p", "li", "blockquote"]):
        txt = re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip()
        if len(txt) >= 20 or el.name in ("h1", "h2", "h3"):
            if not paragraphs or paragraphs[-1] != txt:
                paragraphs.append(txt)
    if not paragraphs:
        fallback = re.sub(r"\n{3,}", "\n\n", container.get_text("\n", strip=True))
        paragraphs = [p.strip() for p in fallback.split("\n") if p.strip()]
    return (title or fallback_title), "\n\n".join(paragraphs)


def fetch_url_article(url: str, timeout: float = 12.0) -> tuple[str, str]:
    """Baixa uma URL HTTP/HTTPS e extrai título e corpo limpo."""
    clean_url = (url or "").strip()
    if not re.match(r"^https?://", clean_url, re.IGNORECASE):
        raise ValueError("Informe uma URL válida começando com http:// ou https://")
    resp = requests.get(
        clean_url,
        headers={"User-Agent": DEFAULT_USER_AGENT},
        timeout=timeout,
    )
    resp.raise_for_status()
    return extract_article_from_html(resp.text, fallback_title=clean_url)


def create_pdf_from_text(
    title: str,
    text: str,
    *,
    dest_dir: Path | None = None,
) -> Path:
    """Converte `title` + `text` num PDF paginado bem formatado e devolve o caminho."""
    body = (text or "").strip()
    if not body:
        raise ValueError("O texto está vazio.")
    out_dir = Path(dest_dir) if dest_dir is not None else Path(config.IMPORTED_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)
    safe = _safe_filename(title)
    dest = out_dir / f"{safe}.pdf"
    if dest.exists():
        stamp = datetime.datetime.now().strftime("%H%M%S")
        dest = out_dir / f"{safe}_{stamp}.pdf"

    paras = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
    html_parts = [
        "<html><head><style>"
        "body { font-family: sans-serif; font-size: 12pt; line-height: 1.55; color: #1A1A1A; }"
        "h1 { font-size: 18pt; margin-bottom: 14pt; }"
        "p { margin-bottom: 10pt; text-align: justify; }"
        "</style></head><body>",
        f"<h1>{html.escape(title.strip() or safe)}</h1>",
    ]
    for p in paras:
        html_parts.append(f"<p>{html.escape(p).replace(chr(10), '<br/>')}</p>")
    html_parts.append("</body></html>")

    story = fitz.Story(html="".join(html_parts))
    mediabox = fitz.paper_rect("a4")
    where = mediabox + (54, 54, -54, -54)
    writer = fitz.DocumentWriter(str(dest))
    more = 1
    while more:
        dev = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(dev)
        writer.end_page()
    writer.close()
    return dest
