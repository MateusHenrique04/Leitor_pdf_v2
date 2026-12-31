"""
data/pronunciation.py — dicionário de pronúncia personalizada para o TTS.

Permite corrigir como o sintetizador lê nomes próprios, siglas e termos
técnicos (ex.: "API" → "A P I", "SQL" → "ésse quê éle"). Persistido em
`PRONUNCIATION_FILE` com escrita atômica e RLock.
"""
from __future__ import annotations

import logging
import re
import threading
import uuid

import config
from data._jsonio import load_json, save_json

log = logging.getLogger(__name__)

_cache: list[dict] | None = None
_lock = threading.RLock()


def _load() -> list[dict]:
    global _cache
    with _lock:
        if _cache is None:
            raw = load_json(config.PRONUNCIATION_FILE, [])
            if isinstance(raw, list):
                _cache = [
                    r for r in raw
                    if isinstance(r, dict)
                    and str(r.get("original") or "").strip()
                    and str(r.get("spoken") or "").strip()
                ]
            else:
                _cache = []
        return _cache


def _save(rules: list[dict]) -> bool:
    global _cache
    with _lock:
        ok = save_json(config.PRONUNCIATION_FILE, rules)
        if ok:
            _cache = rules
        else:
            log.error("Regras de pronúncia não puderam ser salvas.")
        return ok


def reload() -> None:
    global _cache
    with _lock:
        _cache = None


def all_rules() -> list[dict]:
    with _lock:
        return [dict(r) for r in _load()]


def add_rule(original: str, spoken: str, *, case_sensitive: bool = False) -> str | None:
    """Adiciona ou atualiza uma regra de pronúncia. Retorna o id ou None se inválido."""
    orig = (original or "").strip()
    spk = (spoken or "").strip()
    if not orig or not spk:
        return None
    with _lock:
        rules = [dict(r) for r in _load()]
        for r in rules:
            same = (
                r["original"] == orig
                if (case_sensitive or r.get("case_sensitive"))
                else r["original"].casefold() == orig.casefold()
            )
            if same:
                r["original"] = orig
                r["spoken"] = spk
                r["case_sensitive"] = bool(case_sensitive)
                _save(rules)
                return str(r.get("id"))
        rid = uuid.uuid4().hex
        rules.append({
            "id": rid,
            "original": orig,
            "spoken": spk,
            "case_sensitive": bool(case_sensitive),
        })
        _save(rules)
        return rid


def remove_rule(rule_id: str) -> bool:
    with _lock:
        rules = [dict(r) for r in _load()]
        filtered = [r for r in rules if r.get("id") != rule_id]
        if len(filtered) == len(rules):
            return False
        return _save(filtered)


def apply_rules(text: str, rules: list[dict] | None = None) -> str:
    """Aplica as substituições de pronúncia ao texto que será enviado ao TTS."""
    if not text:
        return text
    active = all_rules() if rules is None else rules
    if not active:
        return text
    # Regras mais longas primeiro evitam que uma substring menor quebre uma maior.
    ordered = sorted(active, key=lambda r: len(str(r.get("original") or "")), reverse=True)
    out = text
    for r in ordered:
        orig = str(r.get("original") or "").strip()
        spk = str(r.get("spoken") or "").strip()
        if not orig or not spk:
            continue
        flags = 0 if r.get("case_sensitive") else re.IGNORECASE
        # Usa limites de palavra quando o termo começa/termina com caractere alfanumérico.
        left = r"\b" if orig[0].isalnum() else ""
        right = r"\b" if orig[-1].isalnum() else ""
        pattern = re.compile(f"{left}{re.escape(orig)}{right}", flags)
        out = pattern.sub(lambda _m, rep=spk: rep, out)
    return out
