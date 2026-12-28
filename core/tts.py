"""
core/tts.py — gera áudio via edge-tts.
Para trocar o motor de TTS, edite só este arquivo.
"""
import asyncio
import logging
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import edge_tts

from core import tts_cache

log = logging.getLogger(__name__)

# Tempo máximo (segundos) aguardando o edge-tts devolver um trecho completo.
# Evita que um websocket travado congele o loop de leitura indefinidamente.
TTS_TIMEOUT_S = 25.0


def _speak_local_windows(text: str, speed_pct: int) -> bytes:
    """Fallback offline no Windows via System.Speech (gera bytes WAV)."""
    if sys.platform != "win32" or not text.strip():
        return b""
    rate = max(-10, min(10, round(speed_pct / 10)))
    tmp_path = None
    try:
        fd, tmp_name = tempfile.mkstemp(prefix="lercomigo_tts_", suffix=".wav")
        os.close(fd)
        tmp_path = Path(tmp_name)
        ps_script = (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            f"$s.Rate = {rate}; "
            "$s.SetOutputToWaveFile($env:LC_TTS_OUT); "
            "$s.Speak($env:LC_TTS_TEXT); "
            "$s.Dispose()"
        )
        env = dict(os.environ)
        env["LC_TTS_OUT"] = str(tmp_path)
        env["LC_TTS_TEXT"] = text
        res = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
            env=env,
            capture_output=True,
            timeout=10,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if res.returncode == 0 and tmp_path.exists():
            data = tmp_path.read_bytes()
            if data[:4] == b"RIFF" and len(data) > 44:
                return data
    except Exception as e:
        log.debug("TTS local (Windows) indisponível: %s", e)
    finally:
        if tmp_path is not None:
            try:
                tmp_path.unlink(missing_ok=True)
            except Exception:
                pass
    return b""


async def _collect_stream(comm, buf: bytearray, timings: list[dict]) -> None:
    async for msg in comm.stream():
        if msg["type"] == "audio":
            buf += msg["data"]
        elif msg["type"] == "WordBoundary":
            # offset e duration vêm em 100-ns ticks no edge-tts
            start_s = msg["offset"] / 10_000_000
            dur_s   = msg["duration"] / 10_000_000
            end_s   = start_s + dur_s
            timings.append({
                "word":  msg["text"],
                "start": start_s,
                "end":   end_s,
            })


async def speak(
    text: str,
    voice: str,
    speed_pct: int,
    timeout: float = TTS_TIMEOUT_S,
    *,
    allow_local_fallback: bool = False,
) -> tuple[bytes, list[dict]]:
    """
    Gera e retorna (bytes MP3/WAV, lista de word-timings).

    word-timings: [{"word": str, "start": float, "end": float}, ...]
    start/end em segundos — usados pelo autoscroll para sincronizar o pan.

    speed_pct: -50 a +100 (% relativo à velocidade normal)

    Em caso de falha (sem internet, voz indisponível, timeout), loga o
    motivo e, se `allow_local_fallback=True`, tenta síntese local do sistema
    antes de retornar `(b"", [])`.
    """
    text = text.strip()
    if not text:
        return b"", []

    cached = tts_cache.get(text, voice, speed_pct)
    if cached is not None:
        return cached

    rate = f"{speed_pct:+d}%"
    # boundary="WordBoundary" é obrigatório: a partir do edge-tts 7 o
    # padrão passou a ser "SentenceBoundary", e como o laço abaixo só
    # reconhece mensagens WordBoundary a lista de timings vinha sempre
    # vazia. Sem timings o grifo acompanha o texto em blocos grandes em
    # vez de palavra por palavra, e o loop de leitura não sabe onde a
    # fala termina dentro do MP3 (ver ui/reading.py).
    comm = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")

    buf      = bytearray()
    timings  = []          # [{word, start, end}]

    try:
        await asyncio.wait_for(_collect_stream(comm, buf, timings), timeout=timeout)
    except edge_tts.exceptions.NoAudioReceived:
        log.warning("TTS: nenhum áudio recebido (rede instável ou voz indisponível) "
                    "para o trecho: %r", text[:60])
    except TimeoutError as e:
        log.warning("TTS: timeout ao gerar áudio (%.1fs): %s", timeout, e)
    except asyncio.CancelledError:
        raise
    except Exception as e:
        log.error("TTS: erro ao gerar áudio (rede, voz ou serviço indisponível): %s", e)

    if buf:
        audio = bytes(buf)
        tts_cache.put(text, voice, speed_pct, audio, timings)
        return audio, timings

    if allow_local_fallback:
        local_audio = await asyncio.to_thread(_speak_local_windows, text, speed_pct)
        if local_audio:
            log.info("TTS: usando fallback local do sistema para o trecho.")
            return local_audio, []

    log.warning("TTS: áudio vazio retornado para o trecho: %r", text[:60])
    return b"", []


def speak_local_fallback(text: str, speed_pct: int) -> tuple[bytes, list[dict]]:
    """Síntese local síncrona (Windows System.Speech) para uso quando o TTS online falha."""
    audio = _speak_local_windows(text, speed_pct)
    if audio:
        log.info("TTS: usando fallback local do sistema para o trecho.")
        return audio, []
    return b"", []


# Todo MP3 devolvido pelo edge-tts termina com ~0,9 s de silêncio depois
# da última palavra — medido igual em pt-BR, en-US e es-ES. Como cada
# trecho é um MP3 próprio, esperar esse silêncio acabar antes de tocar o
# próximo somava quase um segundo de pausa em CADA frase lida.
# SPEECH_TAIL_MARGIN é o quanto desse silêncio se mantém, para a frase
# não terminar abruptamente.
SPEECH_TAIL_MARGIN = 0.10


def speech_end(timings: list[dict]) -> float | None:
    """
    Instante (em segundos, desde o início do MP3) a partir do qual só há
    silêncio: fim da última palavra mais uma margem curta.

    Retorna None quando não há timings — aí não dá para saber onde a fala
    acaba e quem chama precisa esperar o MP3 inteiro.
    """
    if not timings:
        return None
    return timings[-1]["end"] + SPEECH_TAIL_MARGIN
