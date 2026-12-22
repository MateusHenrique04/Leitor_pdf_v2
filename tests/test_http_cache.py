"""Testes de core/http_cache.py — cache LRU com TTL negativo."""
import time

from core.http_cache import TTLLRUCache


def test_ttl_lru_cache_hit_and_eviction():
    c = TTLLRUCache(max_size=2, negative_ttl=10.0)
    c.set("a", {"v": 1})
    c.set("b", {"v": 2})
    assert c.get("a") == (True, {"v": 1})  # move "a" para mais recente
    c.set("c", {"v": 3})  # descarta "b"
    assert c.get("b") == (False, None)
    assert c.get("a") == (True, {"v": 1})
    assert c.get("c") == (True, {"v": 3})


def test_ttl_lru_cache_negative_entry_expires():
    c = TTLLRUCache(max_size=10, negative_ttl=0.05)
    c.set("missing", None)
    assert c.get("missing") == (True, None)
    time.sleep(0.08)
    assert c.get("missing") == (False, None)
