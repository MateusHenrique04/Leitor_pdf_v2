"""
Testes de core/tts.py sem tocar a rede.

O foco é o contrato que o loop de leitura usa: onde a fala termina
dentro do MP3. Esperar o arquivo inteiro acabar somava ~0,9 s de
silêncio a cada trecho lido (ver core/tts.SPEECH_TAIL_MARGIN).
"""
import asyncio
import inspect

import edge_tts

from core.tts import SPEECH_TAIL_MARGIN, speak, speech_end


def test_speech_end_sem_timings_e_desconhecido():
    """Sem word-timings não dá para saber onde a fala acaba — quem chama
    precisa cair no comportamento de esperar o MP3 inteiro."""
    assert speech_end([]) is None


def test_speech_end_usa_fim_da_ultima_palavra_mais_margem():
    timings = [
        {"word": "primeira", "start": 0.1, "end": 0.6},
        {"word": "ultima", "start": 0.7, "end": 1.25},
    ]
    assert speech_end(timings) == 1.25 + SPEECH_TAIL_MARGIN


def test_speech_end_mantem_uma_margem_positiva():
    """A margem existe para a frase não terminar cortada."""
    assert SPEECH_TAIL_MARGIN > 0


def test_speak_pede_word_boundary_ao_edge_tts():
    """A partir do edge-tts 7 o padrão é SentenceBoundary. Como speak()
    só coleta mensagens WordBoundary, sem pedir explicitamente a lista de
    timings volta sempre vazia e o grifo por palavra morre em silêncio."""
    padrao = inspect.signature(edge_tts.Communicate.__init__).parameters["boundary"].default
    assert padrao == "SentenceBoundary", (
        "o padrão do edge-tts mudou; reveja a necessidade do argumento em speak()"
    )
    assert 'boundary="WordBoundary"' in inspect.getsource(speak)


def test_speak_respeita_timeout(monkeypatch):
    class HangingCommunicate:
        def __init__(self, *args, **kwargs):
            pass

        async def stream(self):
            await asyncio.sleep(5)
            yield {"type": "audio", "data": b"x"}

    monkeypatch.setattr(edge_tts, "Communicate", HangingCommunicate)
    audio, timings = asyncio.run(speak("Olá mundo", "pt-BR-AntonioNeural", 0, timeout=0.05))
    assert audio == b""
    assert timings == []


def test_speak_coleta_audio_e_timings_e_usa_cache(monkeypatch, tmp_path):
    from core import tts_cache

    monkeypatch.setattr(tts_cache, "TTS_CACHE_DIR", tmp_path / "tts_cache")
    calls = {"count": 0}

    class FakeCommunicate:
        def __init__(self, *args, **kwargs):
            calls["count"] += 1

        async def stream(self):
            yield {"type": "audio", "data": b"ID3fake_mp3"}
            yield {"type": "WordBoundary", "text": "Olá", "offset": 1_000_000, "duration": 2_000_000}

    monkeypatch.setattr(edge_tts, "Communicate", FakeCommunicate)
    audio1, timings1 = asyncio.run(speak("Olá", "pt-BR-AntonioNeural", 0))
    audio2, timings2 = asyncio.run(speak("Olá", "pt-BR-AntonioNeural", 0))

    assert audio1 == b"ID3fake_mp3"
    assert len(timings1) == 1
    assert timings1[0]["word"] == "Olá"
    assert timings1[0]["start"] == 0.1
    assert abs(timings1[0]["end"] - 0.3) < 1e-6
    assert audio2 == audio1
    assert timings2 == timings1
    assert calls["count"] == 1


def test_speak_usa_fallback_local_quando_habilitado(monkeypatch, tmp_path):
    from core import tts, tts_cache

    monkeypatch.setattr(tts_cache, "TTS_CACHE_DIR", tmp_path / "tts_cache")

    class FailingCommunicate:
        def __init__(self, *args, **kwargs):
            pass

        async def stream(self):
            raise edge_tts.exceptions.NoAudioReceived("offline")
            yield  # pragma: no cover

    monkeypatch.setattr(edge_tts, "Communicate", FailingCommunicate)
    monkeypatch.setattr(tts, "_speak_local_windows", lambda text, spd: b"RIFFfake_wav")

    audio, timings = asyncio.run(
        speak("Texto offline", "pt-BR-AntonioNeural", 0, allow_local_fallback=True)
    )
    assert audio == b"RIFFfake_wav"
    assert timings == []
