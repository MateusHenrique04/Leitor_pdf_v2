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
_DURATION_S = 15.0
_CROSSFADE_S = 1.0


def _synthesize_wav(kind: str) -> bytes:
    """Sintetiza um loop WAV mono 16-bit contínuo (~15 s) com crossfade de
    potência constante (overlap-add) para repetir sem silêncio, queda de volume
    ou clique entre o fim e o recomeço."""
    if kind not in ("chuva", "marrom", "lareira"):
        return b""

    n = int(_SAMPLE_RATE * _DURATION_S)
    fade = min(int(_SAMPLE_RATE * _CROSSFADE_S), n // 4)
    total = n + fade
    warmup = int(_SAMPLE_RATE * 0.2)
    rng = random.Random(42 if kind == "chuva" else (7 if kind == "marrom" else 99))
    uniform = rng.uniform
    samples = [0.0] * total

    if kind == "marrom":
        acc = 0.0
        for _ in range(warmup):
            acc += uniform(-0.08, 0.08)
            if acc > 1.0:
                acc = 1.0
            elif acc < -1.0:
                acc = -1.0
            acc *= 0.992
        for i in range(total):
            acc += uniform(-0.08, 0.08)
            if acc > 1.0:
                acc = 1.0
            elif acc < -1.0:
                acc = -1.0
            acc *= 0.992
            samples[i] = acc * 0.45
    elif kind == "chuva":
        # Ruído branco suavizado (passa-baixa simples) simulando chuva contínua
        prev = 0.0
        for _ in range(warmup):
            prev = 0.72 * prev + 0.28 * uniform(-1.0, 1.0)
        for i in range(total):
            prev = 0.72 * prev + 0.28 * uniform(-1.0, 1.0)
            samples[i] = prev * 0.30
    elif kind == "lareira":
        # Base grave quente + estalos esporádicos curtos
        rand = rng.random
        acc = 0.0
        for _ in range(warmup):
            acc += uniform(-0.06, 0.06)
            if acc > 1.0:
                acc = 1.0
            elif acc < -1.0:
                acc = -1.0
            acc *= 0.985
        for i in range(total):
            acc += uniform(-0.06, 0.06)
            if acc > 1.0:
                acc = 1.0
            elif acc < -1.0:
                acc = -1.0
            acc *= 0.985
            s = acc * 0.35 + (uniform(-0.5, 0.5) if rand() < 0.0018 else 0.0)
            if s > 1.0:
                s = 1.0
            elif s < -1.0:
                s = -1.0
            samples[i] = s

    # Overlap-add com curva equal-power (sin² + cos² = 1): a cauda extra
    # [n : n+fade] é misturada sobre o início [0 : fade], garantindo transição
    # contínua do último sample (n-1) para o primeiro (0) sem silêncio nem queda
    # de volume.
    half_pi = 0.5 * math.pi
    sin = math.sin
    cos = math.cos
    for i in range(fade):
        angle = half_pi * (i / fade)
        s = samples[i] * sin(angle) + samples[n + i] * cos(angle)
        if s > 1.0:
            s = 1.0
        elif s < -1.0:
            s = -1.0
        samples[i] = s

    pcm = array.array("h", (int(samples[i] * 32767) for i in range(n)))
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
