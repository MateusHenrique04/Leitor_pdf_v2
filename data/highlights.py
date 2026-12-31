"""
data/highlights.py — lê e escreve os grifos de cada livro.

Estrutura do highlights.json:
{
  "/caminho/livro.pdf": {
    "3": [                          ← número da página (str)
      {
        "id": "a1b2c3...",          ← uuid4().hex, identifica o grifo
        "x0": 72.5, "y0": 100.2,   ← coordenadas no espaço PDF (pontos)
        "x1": 400.1, "y1": 115.8,
        "color": "#FFDD00",
        "opacity": 0.35
      }
    ]
  }
}

Grifos são identificados por "id" (não pelo índice na lista — apagar por
índice dependia da ordem continuar a mesma entre desenhar e apagar).
Arquivos antigos sem "id" são migrados na primeira leitura: cada grifo
sem id recebe um novo, e o arquivo é salvo de volta — nenhum dado é
perdido nesse processo.

Toda função que modifica um grifo salva em disco imediatamente
(save_to_disk é chamado internamente) — grifos não dependem mais de o
usuário fechar o app normalmente para não serem perdidos em um crash.
`save_to_disk()` continua exposta para quem quiser forçar um flush.
"""
import copy
import csv
import io
import json
import logging
import re
import shutil
import threading
import unicodedata
import uuid
from datetime import datetime

import config
from data._jsonio import load_json, save_json

log = logging.getLogger(__name__)

_cache: dict | None = None
_lock = threading.RLock()


def _valid(h: dict) -> bool:
    """Tem id e geometria utilizável. Inválidos ficam no arquivo, só não aparecem."""
    try:
        return bool(h.get("id")) and all(
            float(s["x1"]) > float(s["x0"]) and float(s["y1"]) > float(s["y0"])
            for s in [h, *(h.get("spans") or [])])
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


def _migrate_missing_ids(data: dict) -> bool:
    """Cria ids que faltam e corrige cor/opacidade/textos inválidos."""
    changed = False
    for book in data.values():
        for page_list in book.values():
            for h in page_list:
                before = dict(h)
                if "id" not in h:
                    h["id"] = uuid.uuid4().hex
                if "color" in h and not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(h["color"])):
                    h["color"] = config.DEFAULT_HIGHLIGHT_COLOR
                if "opacity" in h:
                    try:
                        h["opacity"] = max(0.0, min(1.0, float(h["opacity"])))
                    except (TypeError, ValueError):
                        h["opacity"] = 0.35
                for key in ("text", "note"):
                    if key in h and not isinstance(h[key], str):
                        h[key] = ""
                changed = changed or h != before
    return changed


def _clean_structure(data) -> dict:
    """Descarta só o que não tem o formato livro → página → lista de grifos."""
    if not isinstance(data, dict):
        return {}
    return {b: {p: [h for h in lst if isinstance(h, dict)]
                for p, lst in pages.items() if p.isdigit() and isinstance(lst, list)}
            for b, pages in data.items() if isinstance(pages, dict)}


def _backup() -> None:
    src = config.HIGHLIGHTS_FILE
    if not src.exists():
        return
    # Backup rotativo: mantém até 3 versões (.bak, .bak.1, .bak.2)
    dst2 = src.with_suffix(".json.bak.2")
    dst1 = src.with_suffix(".json.bak.1")
    dst0 = src.with_suffix(".json.bak")
    try:
        if dst1.exists():
            shutil.copy2(dst1, dst2)
        if dst0.exists():
            shutil.copy2(dst0, dst1)
        shutil.copy2(src, dst0)
    except OSError as e:
        log.warning("Não foi possível atualizar backup dos grifos: %s", e)


def _load() -> dict:
    global _cache
    with _lock:
        if _cache is None:
            raw = load_json(config.HIGHLIGHTS_FILE, {})
            _cache = _clean_structure(raw)
            if _cache != raw:
                _backup()
            if _migrate_missing_ids(_cache):
                save_json(config.HIGHLIGHTS_FILE, _cache)
        return _cache


def reload() -> None:
    """Descarta o cache em memória sem salvá-lo (ver data/library.reload)."""
    global _cache
    with _lock:
        _cache = None
        _undo.clear()


def save_to_disk() -> bool:
    """Salva o cache em disco. Retorna False se a gravação falhar."""
    with _lock:
        if _cache is None:
            return True
        ok = save_json(config.HIGHLIGHTS_FILE, _cache)
    if not ok:
        log.error("Grifos não puderam ser salvos — alterações podem ser perdidas.")
    return ok


# ── API pública ────────────────────────────────────────────────────────────────

def get(book_path: str, page: int) -> list[dict]:
    """Retorna lista de grifos da página (vazia se não houver)."""
    with _lock:
        data = _load()
        return [h for h in data.get(book_path, {}).get(str(page), []) if _valid(h)]


def all_for_book(book_path: str) -> dict[str, list[dict]]:
    """Retorna todos os grifos do livro, por página (dict vazio se não houver)."""
    with _lock:
        return {p: [h for h in lst if _valid(h)]
                for p, lst in _load().get(book_path, {}).items()}


def add(book_path: str, page: int, x0: float, y0: float,
        x1: float, y1: float,
        color: str = config.DEFAULT_HIGHLIGHT_COLOR, opacity: float = 0.35) -> str | None:
    """Adiciona um grifo à página do livro e persiste imediatamente.
    Retorna o id do grifo criado, ou None se era duplicata de um existente."""
    data = _load()
    book = data.setdefault(book_path, {})
    page_list = book.setdefault(str(page), [])

    # Evitar duplicação do mesmo retângulo (margem de 1 ponto)
    for h in filter(_valid, page_list):
        if (abs(h["x0"] - x0) < 1.0 and abs(h["y0"] - y0) < 1.0 and
            abs(h["x1"] - x1) < 1.0 and abs(h["y1"] - y1) < 1.0):
            return None  # Grifo idêntico já existe

    new_id = uuid.uuid4().hex
    record = {
        "id": new_id,
        "x0": x0, "y0": y0, "x1": x1, "y1": y1,
        "color": color, "opacity": opacity
    }
    page_list.append(record)
    if not save_to_disk():
        page_list.remove(record)
        raise OSError("não foi possível gravar o arquivo de grifos")
    return new_id


def add_text_highlight(book_path: str, page: int, text: str, spans: list[dict],
                       color: str = config.DEFAULT_HIGHLIGHT_COLOR,
                       opacity: float = 0.35) -> str | None:
    """Grifo por seleção de texto. Retorna o id, ou None se já existia.
    Lança OSError (sem alterar nada) se não der para salvar."""
    if not spans:
        raise ValueError("grifo sem spans")
    page_list = _load().setdefault(book_path, {}).setdefault(str(page), [])
    spans = [dict(s) for s in spans]
    if any(h.get("spans") == spans for h in page_list):
        return None
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    record = {
        "id": uuid.uuid4().hex, "kind": "manual", "text": text, "spans": spans,
        # caixa envolvente: mantém compatível quem ainda lê x0..y1
        "x0": min(s["x0"] for s in spans), "y0": min(s["y0"] for s in spans),
        "x1": max(s["x1"] for s in spans), "y1": max(s["y1"] for s in spans),
        "color": color, "opacity": opacity, "note": "",
        "created_at": now, "updated_at": now,
    }
    page_list.append(record)
    if not save_to_disk():
        page_list.remove(record)
        raise OSError("não foi possível gravar o arquivo de grifos")
    return record["id"]


def update(book_path: str, page: int, highlight_id: str, **changes) -> bool:
    """Altera cor, nota e/ou tags. Lança OSError (sem alterar nada) se não salvar."""
    if set(changes) - {"color", "note", "tags"}:
        raise ValueError("só é possível alterar cor, nota e tags")
    if "tags" in changes:
        raw_tags = changes["tags"]
        if isinstance(raw_tags, str):
            raw_tags = [t.strip().lstrip("#") for t in re.split(r"[,;\s]+", raw_tags) if t.strip()]
        changes["tags"] = sorted({str(t).strip().lstrip("#") for t in (raw_tags or []) if str(t).strip()})
    for h in get(book_path, page):
        if h["id"] == highlight_id:
            before = dict(h)
            h.update(changes, updated_at=datetime.now().astimezone().isoformat(timespec="seconds"))
            if not save_to_disk():
                h.clear()
                h.update(before)
                raise OSError("não foi possível gravar o arquivo de grifos")
            return True
    return False


def delete(book_path: str, page: int, highlight_id: str) -> None:
    """Remove o grifo pelo id na lista da página e persiste.

    Identificar por id (em vez do índice na lista) evita apagar o grifo
    errado quando a ordem muda entre desenhar e apagar."""
    data = _load()
    try:
        page_list = data[book_path][str(page)]
    except KeyError:
        return
    before_list = list(page_list)
    page_list[:] = [h for h in page_list if h.get("id") != highlight_id]
    if len(page_list) != len(before_list):
        if not save_to_disk():
            page_list[:] = before_list
            raise OSError("não foi possível gravar o arquivo de grifos")


def clear_page(book_path: str, page: int) -> None:
    """Remove todos os grifos de uma página e persiste."""
    data = _load()
    if book_path in data and str(page) in data[book_path]:
        removed = data[book_path].pop(str(page))
        if not save_to_disk():
            data[book_path][str(page)] = removed
            raise OSError("não foi possível gravar o arquivo de grifos")


def clear_book(book_path: str) -> None:
    """Remove todos os grifos do livro e persiste."""
    data = _load()
    if book_path in data:
        removed = data.pop(book_path)
        if not save_to_disk():
            data[book_path] = removed
            raise OSError("não foi possível gravar o arquivo de grifos")


def migrate_book(book_path: str, extract) -> int:
    """Converte grifos antigos (só uma caixa) para o formato novo.
    `extract(pagina_base0, x0, y0, x1, y1)` devolve o texto sob a caixa."""
    data = _load()
    old = [(int(p), h) for p, lst in data.get(book_path, {}).items()
           for h in lst if _valid(h) and "kind" not in h]
    if not old:
        return 0
    before = copy.deepcopy(data[book_path])
    _backup()
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    for page, h in old:
        try:
            text = extract(page - 1, h["x0"], h["y0"], h["x1"], h["y1"])
        except Exception:
            text = ""
        h.update(kind="manual", text=h.get("text") or text, note=h.get("note", ""),
                 spans=h.get("spans") or [{k: h[k] for k in ("x0", "y0", "x1", "y1")}])
        h.setdefault("created_at", now)
        h.setdefault("updated_at", now)
        if not h["text"]:
            h["legacy"] = True
    if not save_to_disk():
        data[book_path] = before
        raise OSError("não foi possível salvar a migração dos grifos")
    return len(old)


# ── Desfazer (só durante a sessão) ─────────────────────────────

_undo: list[tuple[str, dict]] = []


def _undoable(fn):
    def wrapper(book_path, *args, **kwargs):
        with _lock:
            before = copy.deepcopy(_load().get(book_path, {}))
            result = fn(book_path, *args, **kwargs)
            if _load().get(book_path, {}) != before:
                _undo.append((book_path, before))
                del _undo[:-30]
            return result
    return wrapper


def undo(book_path: str) -> bool:
    """Desfaz a última alteração deste livro. False se não houver."""
    with _lock:
        for i in range(len(_undo) - 1, -1, -1):
            if _undo[i][0] != book_path:
                continue
            data = _load()
            current = data.get(book_path, {})
            data[book_path] = copy.deepcopy(_undo[i][1])
            if not save_to_disk():
                data[book_path] = current
                raise OSError("não foi possível salvar o arquivo de grifos")
            del _undo[i]
            return True
        return False


add = _undoable(add)
add_text_highlight = _undoable(add_text_highlight)
update = _undoable(update)
delete = _undoable(delete)
clear_page = _undoable(clear_page)
clear_book = _undoable(clear_book)


def matches(term: str, *fields: str) -> bool:
    """Busca sem diferenciar maiúsculas nem acentos."""
    def fold(s: str) -> str:
        s = unicodedata.normalize("NFKD", " ".join(s.split()).casefold())
        return "".join(c for c in s if not unicodedata.combining(c))
    return fold(term) in fold(" ".join(fields))


def to_markdown(title: str, items: list[tuple[int, dict, str]], color_names: dict) -> str:
    """items: (página, grifo, texto)."""
    lines = [f"# Grifos — {title}", "", f"{len(items)} grifo(s)", ""]
    last_page = None
    for page, h, text in sorted(items, key=lambda i: (i[0], i[1]["y0"], i[1]["x0"])):
        if page != last_page:
            lines += [f"## Página {page}", ""]
            last_page = page
        lines += [f"> {line}" for line in (text or "(texto não extraível)").split("\n")]
        details = [color_names.get(h.get("color"), h.get("color", "")),
                   h.get("created_at", "")[:10]]
        lines += ["", "*" + " · ".join(d for d in details if d) + "*", ""]
        if h.get("note"):
            lines += [f"**Nota:** {h['note']}", ""]
    return "\n".join(lines)


def to_obsidian_markdown(
    title: str,
    items: list[tuple[int, dict, str]],
    color_names: dict,
    toc: list[tuple[int, str, int]] | None = None,
) -> str:
    """Exporta os grifos no formato Obsidian com YAML frontmatter, tags `#tag`
    e agrupamento automático por capítulo do sumário (quando disponível)."""
    all_tags = sorted({
        tag
        for _p, h, _t in items
        for tag in (h.get("tags") or [])
        if str(tag).strip()
    })
    today = datetime.now().strftime("%Y-%m-%d")
    lines = [
        "---",
        f'title: "{title.replace(chr(34), chr(39))}"',
        f"exported_at: {today}",
        f"highlights: {len(items)}",
    ]
    if all_tags:
        lines.append("tags:")
        for t in all_tags:
            lines.append(f"  - {t}")
    lines += ["---", "", f"# {title}", ""]

    def _chapter(page_num: int) -> str:
        best = ""
        for _lvl, ch_title, ch_page in (toc or []):
            if ch_page <= page_num:
                best = ch_title.strip()
            else:
                break
        return best

    last_chapter = None
    for page, h, text in sorted(items, key=lambda i: (i[0], i[1]["y0"], i[1]["x0"])):
        ch = _chapter(page) or f"Página {page}"
        if ch != last_chapter:
            lines += [f"## {ch}", ""]
            last_chapter = ch
        lines += [f"> {line}" for line in (text or "(texto não extraível)").split("\n")]
        color = color_names.get(h.get("color"), h.get("color", ""))
        tag_str = " ".join(f"#{t}" for t in (h.get("tags") or []))
        meta = " · ".join(p for p in (f"p. {page}", color, tag_str) if p)
        lines += ["", f"*{meta}*", ""]
        if h.get("note"):
            lines += [f"**Nota:** {h['note']}", ""]
    return "\n".join(lines)


def to_json(title: str, items: list[tuple[int, dict, str]], color_names: dict) -> str:
    """Exporta os grifos do livro em JSON estruturado."""
    records = []
    for page, h, text in sorted(items, key=lambda i: (i[0], i[1]["y0"], i[1]["x0"])):
        records.append({
            "page": page,
            "color": color_names.get(h.get("color"), h.get("color", "")),
            "color_hex": h.get("color", ""),
            "text": text or "",
            "note": h.get("note", ""),
            "created_at": h.get("created_at", ""),
        })
    return json.dumps({"title": title, "count": len(records), "highlights": records},
                      ensure_ascii=False, indent=2)


def to_csv(title: str, items: list[tuple[int, dict, str]], color_names: dict) -> str:
    """Exporta os grifos do livro em CSV (UTF-8)."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["livro", "pagina", "cor", "texto", "nota", "criado_em"])
    for page, h, text in sorted(items, key=lambda i: (i[0], i[1]["y0"], i[1]["x0"])):
        writer.writerow([
            title,
            page,
            color_names.get(h.get("color"), h.get("color", "")),
            text or "",
            h.get("note", ""),
            h.get("created_at", ""),
        ])
    return buf.getvalue()
