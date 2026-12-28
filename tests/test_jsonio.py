"""
Testes de data/_jsonio.py — escrita atômica, segurança sob concorrência
e backup de arquivo corrompido em vez de descartar dados do usuário.
"""
import threading

from data._jsonio import load_json, save_json


def test_load_json_missing_file_returns_default(tmp_path):
    path = tmp_path / "nao_existe.json"
    assert load_json(path, {"x": 1}) == {"x": 1}


def test_save_then_load_roundtrip(tmp_path):
    path = tmp_path / "data.json"
    data = {"livro.pdf": {"last_page": 5}}
    assert save_json(path, data) is True
    assert load_json(path, {}) == data


def test_save_json_is_atomic_no_leftover_tmp_file(tmp_path):
    path = tmp_path / "data.json"
    save_json(path, {"a": 1})
    assert list(tmp_path.glob("*.tmp")) == []


def test_save_json_concurrent_threads_no_corruption(tmp_path):
    path = tmp_path / "concurrent.json"
    errors: list[Exception] = []

    def writer(tid: int):
        try:
            for i in range(25):
                assert save_json(path, {"thread": tid, "iter": i}) is True
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=writer, args=(t,)) for t in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors
    assert list(tmp_path.glob("*.tmp")) == []
    final = load_json(path, None)
    assert isinstance(final, dict)
    assert "thread" in final and "iter" in final


def test_load_corrupted_file_backs_up_and_returns_default(tmp_path):
    path = tmp_path / "data.json"
    path.write_text("isto nao e json valido {{{", encoding="utf-8")

    result = load_json(path, {"fallback": True})

    assert result == {"fallback": True}
    backup = path.with_suffix(path.suffix + ".corrupted")
    assert backup.exists()
    assert backup.read_text(encoding="utf-8") == "isto nao e json valido {{{"


def test_save_json_retries_transient_permission_error(tmp_path, monkeypatch):
    from pathlib import Path
    path = tmp_path / "retry.json"
    orig_replace = Path.replace
    attempts = {"count": 0}

    def flaky_replace(self, target):
        if self.name.endswith(".tmp") and attempts["count"] < 2:
            attempts["count"] += 1
            raise PermissionError("WinError 5 simulated")
        return orig_replace(self, target)

    monkeypatch.setattr(Path, "replace", flaky_replace)
    assert save_json(path, {"ok": True}) is True
    assert attempts["count"] == 2
    assert load_json(path, {}) == {"ok": True}
