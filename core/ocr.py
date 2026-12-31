"""
core/ocr.py — reconhecimento óptico de caracteres (OCR) opcional para PDFs escaneados.

Detecta automaticamente motores instalados no ambiente (`rapidocr_onnxruntime`
ou `pytesseract` + binário `tesseract`). Quando disponível, gera uma cópia
pesquisável (`*_ocr.pdf`) adicionando camada de texto invisível sobre as
páginas escaneadas, permitindo TTS, busca, dicionário e grifos.
"""
from __future__ import annotations

import logging
import shutil
from pathlib import Path

import pymupdf as fitz

log = logging.getLogger(__name__)


def available_engine() -> str | None:
    """Retorna 'rapidocr', 'tesseract' ou None se nenhum motor OCR estiver instalado."""
    try:
        import rapidocr_onnxruntime  # noqa: F401
        return "rapidocr"
    except ImportError:
        pass
    try:
        import pytesseract  # noqa: F401
        if shutil.which("tesseract"):
            return "tesseract"
    except ImportError:
        pass
    return None


def ocr_pdf(
    src_path: str | Path,
    dest_path: str | Path | None = None,
    *,
    dpi: int = 200,
    on_progress=None,
) -> Path:
    """Cria uma cópia pesquisável de `src_path` aplicando OCR nas páginas sem texto."""
    engine = available_engine()
    if engine is None:
        raise RuntimeError(
            "Nenhum motor de OCR encontrado.\n\n"
            "Para ativar OCR em PDFs escaneados, instale:\n"
            "  pip install rapidocr-onnxruntime\n"
            "ou instale o Tesseract OCR + pip install pytesseract."
        )
    src = Path(src_path)
    out = Path(dest_path) if dest_path is not None else src.with_name(f"{src.stem}_ocr.pdf")

    doc = fitz.open(str(src))
    total = len(doc)
    scale = dpi / 72.0
    mat = fitz.Matrix(scale, scale)

    rapid = None
    if engine == "rapidocr":
        from rapidocr_onnxruntime import RapidOCR
        rapid = RapidOCR()

    try:
        for i, page in enumerate(doc):
            if on_progress is not None:
                on_progress(i + 1, total)
            if page.get_text("text").strip():
                continue  # página já possui texto selecionável
            pix = page.get_pixmap(matrix=mat, alpha=False)
            if engine == "rapidocr" and rapid is not None:
                result, _ = rapid(pix.tobytes("png"))
                for item in (result or []):
                    box, text, _score = item
                    if not text or not str(text).strip():
                        continue
                    xs = [pt[0] / scale for pt in box]
                    ys = [pt[1] / scale for pt in box]
                    rect = fitz.Rect(min(xs), min(ys), max(xs), max(ys))
                    fontsize = max(6.0, rect.height * 0.85)
                    page.insert_text(
                        (rect.x0, rect.y1 - 1),
                        str(text).strip(),
                        fontsize=fontsize,
                        render_mode=3,  # texto invisível (camada pesquisável)
                    )
            else:
                import pytesseract
                from PIL import Image

                img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
                n_boxes = len(data.get("text") or [])
                for j in range(n_boxes):
                    word = str(data["text"][j] or "").strip()
                    if not word:
                        continue
                    x = data["left"][j] / scale
                    y = data["top"][j] / scale
                    h = max(6.0, data["height"][j] / scale)
                    page.insert_text((x, y + h), word, fontsize=h * 0.85, render_mode=3)
        doc.save(str(out), garbage=3, deflate=True)
    finally:
        doc.close()
    return out
