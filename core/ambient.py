"""
core/ambient.py — gerador leve de sons ambiente sintéticos para foco durante a leitura.

Não depende de arquivos MP3 externos nem de internet: sintetiza loops WAV
curtos em memória (Chuva suave, Ruído marrom, Lareira) e reproduz em um canal
dedicado do `pygame.mixer`, independente do `pygame.mixer.music` usado pelo TTS.
"""
from __future__ import annotations

import array
import io
import logging
import math
import random
import wave

import pygame

log = logging.getLogger(__name__)

AMBIENT_SOUNDS: dict[str, str] = {
    "off":     "Desligado",
    "chuva":   "Chuva suave",
    "marrom":  "Ruído marrom",
    "lareira": "Lareira",
}

_SAMPLE_RATE = 22050
_DURATION_S = 3.0


def _synthesize_wav(kind: str) -> bytes:
    """Sintetiza um loop WAV mono 16-bit de ~3 segundos com crossfade suave nas pontas."""
    n = int(_SAMPLE_RATE * _DURATION_S)
    rng = random.Random(42 if kind == "chuva" else (7 if kind == "marrom" else 99))
    samples = [0.0] * n

    if kind == "marrom":
        acc = 0.0
        for i in range(n):
            acc = max(-1.0, min(1.0, acc + rng.uniform(-0.08, 0.08)))
            acc *= 0.992
            samples[i] = acc * 0.45
    elif kind == "chuva":
        # Ruído branco suavizado (passa-baixa simples) simulando chuva contínua
        prev = 0.0
        for i in range(n):
            white = rng.uniform(-1.0, 1.0)
            prev = 0.72 * prev + 0.28 * white
            samples[i] = prev * 0.30
    elif kind == "lareira":
        # Base grave quente + estalos esporádicos curtos
        acc = 0.0
        for i in range(n):
            acc = max(-1.0, min(1.0, acc + rng.uniform(-0.06, 0.06))) * 0.985
            crackle = rng.uniform(-0.5, 0.5) if rng.random() < 0.0018 else 0.0
            samples[i] = max(-1.0, min(1.0, acc * 0.35 + crackle))
    else:
        return b""

    # Crossfade curto nas extremidades para evitar clique no loop
    fade = min(1024, n // 10)
    for i in range(fade):
        w = 0.5 * (1.0 - math.cos(math.pi * i / fade))
        samples[i] *= w
        samples[n - 1 - i] *= w

    pcm = array.array("h", (int(max(-1.0, min(1.0, s)) * 32767) for s in samples))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(_SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


class AmbientPlayer:
    """Reproduz som ambiente em loop independente do TTS."""

    def __init__(self, volume: float = 0.25):
        self._volume = max(0.0, min(1.0, float(volume)))
        self._kind = "off"
        self._channel = None
        self._sounds: dict[str, object] = {}

    @property
    def current_kind(self) -> str:
        return self._kind

    @property
    def volume(self) -> float:
        return self._volume

    def set_volume(self, value: float) -> None:
        self._volume = max(0.0, min(1.0, float(value)))
        if self._channel is not None:
            try:
                self._channel.set_volume(self._volume)
            except Exception:
                pass

    def play(self, kind: str) -> bool:
        if kind not in AMBIENT_SOUNDS or kind == "off":
            self.stop()
            return True
        if not pygame.mixer.get_init():
            self._kind = kind
            return False
        try:
            snd = self._sounds.get(kind)
            if snd is None:
                wav_bytes = _synthesize_wav(kind)
                snd = pygame.mixer.Sound(file=io.BytesIO(wav_bytes))
                self._sounds[kind] = snd
            if self._channel is None:
                self._channel = pygame.mixer.Channel(0)
            self._channel.set_volume(self._volume)
            self._channel.play(snd, loops=-1)
            self._kind = kind
            return True
        except Exception as e:
            log.debug("Som ambiente indisponível (%s): %s", kind, e)
            return False

    def stop(self) -> None:
        self._kind = "off"
        if self._channel is not None:
            try:
                self._channel.stop()
            except Exception:
                pass
