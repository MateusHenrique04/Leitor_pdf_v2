"""Testes das correções de confiabilidade: TTS que falha não pula trecho,
sincronização sem depender do relógio do PC e carimbo do servidor."""
import asyncio

import pytest

import config
import data.library as lib
import ui.reading as reading
from core import firebase_sync as fs
from data.sync import remote_page_to_offer

# ── remote_page_to_offer ─────────────────────────────────────────────────


def _remote(page=10, ts=2_000, device="outro"):
    return {"lastPage": page, "updatedAt": ts, "deviceId": device}


def test_offer_ignores_own_device_and_same_page():
    assert remote_page_to_offer(_remote(device="eu"), "eu", 3, 0, None) == -1
    assert remote_page_to_offer(_remote(page=3), "eu", 3, 0, None) == -1
    assert remote_page_to_offer(None, "eu", 3, 0, None) == -1
    assert remote_page_to_offer({"lastPage": "x"}, "eu", 3, 0, None) == -1


def test_offer_uses_server_baseline_not_local_clock():
    # Relógio do PC adiantado: local_ts enorme esconderia a posição remota
    # nova. Com o carimbo do servidor como base, ela é oferecida.
    pc_adiantado = 9_999_999
    assert remote_page_to_offer(_remote(ts=2_000), "eu", 3, pc_adiantado, 1_500) == 10
    # Remota já vista (mesmo carimbo ou mais velho): não oferece de novo.
    assert remote_page_to_offer(_remote(ts=2_000), "eu", 3, 0, 2_000) == -1


def test_offer_falls_back_to_local_ts_when_never_synced():
    assert remote_page_to_offer(_remote(ts=2_000), "eu", 3, 1_000, None) == 10
    assert remote_page_to_offer(_remote(ts=2_000), "eu", 3, 3_000, None) == -1


# ── library.set_sync_ts ──────────────────────────────────────────────────


@pytest.fixture
def isolated_library(tmp_path, monkeypatch):
    f = tmp_path / "library.json"
    monkeypatch.setattr(lib, "LIBRARY_FILE", f)
    monkeypatch.setattr(config, "LIBRARY_FILE", f)
    lib._cache = None
    yield
    lib._cache = None


def test_set_sync_ts_only_moves_forward(isolated_library):
    lib.add("a.pdf")
    lib.set_sync_ts("a.pdf", 500)
    lib.set_sync_ts("a.pdf", 300)
    assert lib.get("a.pdf")["sync_ts"] == 500
    lib.set_sync_ts("nao-existe.pdf", 900)     # ignorado sem erro
    assert "nao-existe.pdf" not in lib.all_books()


# ── firebase save_progress devolve o carimbo do servidor ─────────────────


class _Resp:
    def __init__(self, payload):
        self.status_code = 200
        self._payload = payload

    def json(self):
        return self._payload

    def raise_for_status(self):
        pass


class _Session:
    def __init__(self, payload):
        self.payload = payload

    def request(self, method, url, **kwargs):
        return _Resp(self.payload)


@pytest.mark.parametrize("payload, expected", [
    ({"updatedAt": 1234}, 1234),
    ({"updatedAt": {".sv": "timestamp"}}, None),
    (None, None),
])
def test_save_progress_returns_server_timestamp(payload, expected):
    fb = fs.FirebaseSync(device_id="d", session=_Session(payload))
    fb.uid, fb._id_token, fb._expires_at = "u", "t", fs.time.time() + 3600
    assert fb.save_progress("k", 1) == expected


# ── _recover_tts: tenta de novo e pausa em vez de pular ──────────────────


class _FakePlayer:
    def __init__(self):
        self.is_paused = False
        self.pauses = 0

    def pause(self):
        self.is_paused = True
        self.pauses += 1


class _FakeSignal:
    def __init__(self):
        self.calls = []

    def emit(self, *args):
        self.calls.append(args)


class _FakeReader(reading.ReadingMixin):
    def __init__(self):
        self.player = _FakePlayer()
        self.sig_status = _FakeSignal()
        self.sig_tts_unavailable = _FakeSignal()
        self._alive = True
        self._voice, self._speed = "v", 0
        self.current = True

    def _is_current_gen(self, gen):
        return self.current


def _no_sleep(monkeypatch):
    real_sleep = asyncio.sleep

    async def fast_sleep(_s):
        await real_sleep(0)
    monkeypatch.setattr(reading.asyncio, "sleep", fast_sleep)


def test_recover_tts_retries_until_success(monkeypatch):
    _no_sleep(monkeypatch)
    answers = iter([(b"", []), (b"mp3", [{"word": "a", "start": 0, "end": 1}])])

    async def fake_speak(text, voice, speed):
        return next(answers)
    monkeypatch.setattr(reading, "speak", fake_speak)
    monkeypatch.setattr(reading, "speak_local_fallback", lambda *a: (b"", []))

    r = _FakeReader()
    audio, timings = asyncio.run(r._recover_tts("frase", 1))
    assert audio == b"mp3" and timings
    assert r.player.pauses == 0                  # não precisou pausar


def test_recover_tts_pauses_then_retries_after_play(monkeypatch):
    _no_sleep(monkeypatch)
    r = _FakeReader()
    calls = {"n": 0}

    async def fake_speak(text, voice, speed):
        calls["n"] += 1
        # Falha a rodada inteira de tentativas; depois que o loop pausa e o
        # "usuário" aperta play, a próxima tentativa funciona.
        if calls["n"] > len(reading.TTS_RETRY_DELAYS_S):
            return b"ok", []
        return b"", []
    monkeypatch.setattr(reading, "speak", fake_speak)
    monkeypatch.setattr(reading, "speak_local_fallback", lambda *a: (b"", []))

    async def scenario():
        task = asyncio.create_task(r._recover_tts("frase", 1))
        for _ in range(200):
            await asyncio.sleep(0)
            if r.player.pauses and r.player.is_paused:
                r.player.is_paused = False         # usuário aperta play
        return await task

    audio, _ = asyncio.run(scenario())
    assert audio == b"ok"
    assert r.player.pauses == 1
    assert r.sig_tts_unavailable.calls == [()]


def test_recover_tts_stops_when_generation_changes(monkeypatch):
    _no_sleep(monkeypatch)
    r = _FakeReader()

    async def fake_speak(text, voice, speed):
        r.current = False                          # usuário navegou
        return b"", []
    monkeypatch.setattr(reading, "speak", fake_speak)
    monkeypatch.setattr(reading, "speak_local_fallback", lambda *a: (b"", []))

    assert asyncio.run(r._recover_tts("frase", 1)) == (b"", [])
    assert r.player.pauses == 0
