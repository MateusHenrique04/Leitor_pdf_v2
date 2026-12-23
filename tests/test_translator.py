"""
Testes de core/translator.py — parsing dos backends, fallback,
erro de rede sem cache e limite/concorrência do cache LRU.
"""
import json
import threading

import pytest

from core import translator as tr


@pytest.fixture(autouse=True)
def _clear_cache():
    tr._trans_cache.clear()
    yield
    tr._trans_cache.clear()


def test_clean_text_normalizes_whitespace():
    assert tr.clean_text("  Hello\n\tworld  ") == "Hello world"
    assert tr.clean_text("") == ""


def test_lang_label():
    assert tr.lang_label("pt-BR") == "PT-BR"
    assert tr.lang_label("pt") == "PT-BR"
    assert tr.lang_label("en") == "EN"
    assert tr.lang_label("fr") == "FR"
    assert tr.lang_label("nl") == "NL"
    assert tr.lang_label(None) == "AUTO"


def test_translate_empty_returns_none():
    assert tr.translate("") is None
    assert tr.translate("   \n  ") is None


def test_google_parser_joins_segments(monkeypatch):
    payload = json.dumps([
        [["Olá, ", "Hello, "], ["mundo!", "world!"]],
        None,
        "en",
    ]).encode("utf-8")
    monkeypatch.setattr(tr, "_get", lambda _url: payload)

    result = tr._translate_google("Hello, world!", "auto", "pt-BR")
    assert result == {
        "text": "Hello, world!",
        "translation": "Olá, mundo!",
        "source_lang": "en",
        "target_lang": "pt-BR",
        "source": "google",
    }


def test_mymemory_parser(monkeypatch):
    payload = json.dumps({
        "responseData": {"translatedText": "Bom dia"},
    }).encode("utf-8")
    monkeypatch.setattr(tr, "_get", lambda _url: payload)

    result = tr._translate_mymemory("Good morning", "auto", "pt-BR")
    assert result == {
        "text": "Good morning",
        "translation": "Bom dia",
        "source_lang": "en",
        "target_lang": "pt-BR",
        "source": "mymemory",
    }


def test_translate_falls_back_to_mymemory(monkeypatch):
    fake = {
        "text": "book",
        "translation": "livro",
        "source_lang": "en",
        "target_lang": "pt-BR",
        "source": "mymemory",
    }
    monkeypatch.setattr(tr, "_translate_google", lambda *_a: None)
    monkeypatch.setattr(tr, "_translate_mymemory", lambda *_a: fake)

    assert tr.translate("book") == fake


def test_translate_network_error_not_cached(monkeypatch):
    def _boom(*_args):
        raise tr.TranslatorNetworkError("timeout")

    monkeypatch.setattr(tr, "_translate_google", _boom)
    monkeypatch.setattr(tr, "_translate_mymemory", _boom)

    assert tr.translate("hello") == {"_network_error": True}
    assert not tr._trans_cache


def test_translate_caches_positive_result_without_ttl(monkeypatch):
    calls = {"n": 0}

    def _google(text, _sl, target):
        calls["n"] += 1
        return {
            "text": text,
            "translation": "casa",
            "source_lang": "en",
            "target_lang": target,
            "source": "google",
        }

    monkeypatch.setattr(tr, "_translate_google", _google)
    r1 = tr.translate("house")
    r2 = tr.translate("House")
    assert r1 == r2
    assert calls["n"] == 1
    _val, expires_at = next(iter(tr._trans_cache.values()))
    assert expires_at is None


def test_cache_respects_max_size(monkeypatch):
    monkeypatch.setattr(tr, "_translate_google", lambda *_a: None)
    monkeypatch.setattr(tr, "_translate_mymemory", lambda *_a: None)
    monkeypatch.setattr(tr, "_CACHE_MAX_SIZE", 5)

    for i in range(10):
        tr.translate(f"word{i}")

    assert len(tr._trans_cache) <= 5
    assert "auto:pt-BR:word9" in tr._trans_cache
    assert "auto:pt-BR:word0" not in tr._trans_cache


def test_cache_concurrent_access(monkeypatch):
    monkeypatch.setattr(tr, "_translate_google", lambda t, _sl, target: {
        "text": t, "translation": f"pt:{t}", "source_lang": "en",
        "target_lang": target, "source": "google",
    })
    errors = []

    def worker(i):
        try:
            for _ in range(20):
                tr.translate(f"word{i % 15}")
        except Exception as e:  # pragma: no cover
            errors.append(e)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)

    assert not errors


def test_mymemory_auto_detects_source_lang(monkeypatch):
    captured = {}

    def _fake_get(url):
        captured["url"] = url
        return json.dumps({"responseData": {"translatedText": "Good morning, how are you?"}}).encode("utf-8")

    monkeypatch.setattr(tr, "_get", _fake_get)
    result = tr._translate_mymemory("Bom dia, tudo bem com você?", "auto", "en")
    assert result is not None
    assert result["source_lang"] == "pt-BR"
    assert "langpair=pt%7Cen" in captured["url"]
