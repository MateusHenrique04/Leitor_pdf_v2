"""
data/vocabulary.py — lista de vocabulário salvo durante a leitura
com exportação direta para Anki (CSV UTF-8 separado por ponto e vírgula
ou tabulação).

Estrutura em `vocabulary.json`:
[
  {
    "id": "<uuid4 hex>",
    "term": "serendipity",
    "translation": "serendipidade",
    "context": "optional sentence",
    "source_lang": "en",
    "target_lang": "pt-BR",
    "book": "livro.epub",
    "created_at": "2026-12-23T16:30:00"
  }
]
"""
from __future__ import annotations

import csv
import datetime
import logging
import threading
import uuid
from pathlib import Path

import config
from data._jsonio import load_json, save_json

log = logging.getLogger(__name__)

_cache: list[dict] | None = None
_lock = threading.RLock()


def _load() -> list[dict]:
    global _cache
    with _lock:
        if _cache is None:
            raw = load_json(config.VOCABULARY_FILE, [])
            _cache = [e for e in raw if isinstance(e, dict)] if isinstance(raw, list) else []
        return _cache


def _save(data: list[dict]) -> bool:
    global _cache
    with _lock:
        ok = save_json(config.VOCABULARY_FILE, data)
        if ok:
            _cache = data
        else:
            log.error("Vocabulário não pôde ser salvo.")
        return ok


def reload() -> None:
    """Descarta o cache em memória (ver data/library.reload)."""
    global _cache
    with _lock:
        _cache = None


def all_entries() -> list[dict]:
    """Retorna uma cópia das entradas do vocabulário (mais recentes primeiro)."""
    with _lock:
        return [dict(e) for e in reversed(_load())]


def add_entry(
    term: str,
    translation: str = "",
    *,
    context: str = "",
    source_lang: str = "",
    target_lang: str = "pt-BR",
    book: str = "",
) -> str | None:
    """Adiciona ou atualiza uma palavra/trecho no vocabulário.
    Retorna o `id` da entrada ou `None` se `term` for vazio."""
    clean_term = (term or "").strip()
    if not clean_term:
        return None
    clean_trans = (translation or "").strip()
    clean_ctx = (context or "").strip()
    clean_src = (source_lang or "").strip()
    clean_tgt = (target_lang or "pt-BR").strip()
    now_iso = datetime.datetime.now().isoformat(timespec="seconds")

    with _lock:
        data = list(_load())
        key_term = clean_term.lower()
        key_tgt = clean_tgt.lower()
        for entry in data:
            if (
                str(entry.get("term", "")).strip().lower() == key_term
                and str(entry.get("target_lang", "pt-BR")).strip().lower() == key_tgt
            ):
                if clean_trans:
                    entry["translation"] = clean_trans
                if clean_ctx:
                    entry["context"] = clean_ctx
                if clean_src:
                    entry["source_lang"] = clean_src
                if book:
                    entry["book"] = book
                entry["updated_at"] = now_iso
                _save(data)
                return str(entry.get("id"))

        entry_id = uuid.uuid4().hex
        data.append({
            "id": entry_id,
            "term": clean_term,
            "translation": clean_trans,
            "context": clean_ctx,
            "source_lang": clean_src,
            "target_lang": clean_tgt,
            "book": book,
            "created_at": now_iso,
        })
        _save(data)
        return entry_id


def remove_entry(entry_id: str) -> bool:
    """Remove uma entrada pelo `id`. Retorna True se removeu algo."""
    with _lock:
        data = list(_load())
        filtered = [e for e in data if e.get("id") != entry_id]
        if len(filtered) == len(data):
            return False
        return _save(filtered)


def clear() -> bool:
    """Remove todas as entradas do vocabulário."""
    with _lock:
        return _save([])


def lookup_term(term: str) -> dict | None:
    """Retorna a entrada salva para `term` (case-insensitive) ou None."""
    key = (term or "").strip().lower()
    if not key:
        return None
    with _lock:
        for e in reversed(_load()):
            if str(e.get("term", "")).strip().lower() == key:
                return dict(e)
    return None


def saved_terms_set() -> set[str]:
    """Conjunto de termos salvos normalizados em minúsculas (para destaque na página)."""
    with _lock:
        return {
            str(e.get("term", "")).strip().lower()
            for e in _load()
            if str(e.get("term", "")).strip()
        }


def due_entries() -> list[dict]:
    """Retorna cartões de vocabulário pendentes de revisão SRS hoje."""
    from core.srs import is_due

    with _lock:
        return [dict(e) for e in _load() if is_due(e)]


def review_entry(entry_id: str, quality: int) -> dict | None:
    """Aplica uma avaliação SRS (0=Errei, 1=Difícil, 2=Bom, 3=Fácil) e persiste."""
    from core.srs import schedule_review

    with _lock:
        data = [dict(e) for e in _load()]
        for entry in data:
            if entry.get("id") == entry_id:
                entry.update(schedule_review(entry, quality))
                _save(data)
                return dict(entry)
    return None


def export_anki_csv(dest_path: str | Path, *, delimiter: str = "\t") -> int:
    """Exporta o vocabulário em formato importável pelo Anki.
    Colunas: Frente (`term`), Verso (`translation` + contexto), Tags (`source_lang`, `book`).
    Retorna a quantidade de cartões exportados."""
    dest = Path(dest_path)
    entries = all_entries()
    dest.parent.mkdir(parents=True, exist_ok=True)
    exported = 0
    with dest.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter=delimiter)
        for e in entries:
            front = str(e.get("term", "")).strip()
            if not front:
                continue
            trans = str(e.get("translation", "")).strip()
            ctx = str(e.get("context", "")).strip()
            back = f"{trans}<br><small>{ctx}</small>" if (trans and ctx) else (trans or ctx)
            tags = [t.replace(" ", "_") for t in (e.get("source_lang", ""), "lercomigo") if t]
            writer.writerow([front, back, " ".join(tags)])
            exported += 1
    return exported
