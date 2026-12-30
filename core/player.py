"""
core/player.py — controla reprodução de áudio via pygame.
"""
import io
import logging

import pygame

log = logging.getLogger(__name__)


class Player:
    def __init__(self):
        self._volume = 0.7
        self._paused = True
        self._offset_seconds: float = 0.0   # acumula tempo antes de pausas
        try:
            pygame.mixer.pre_init(44100, -16, 2, 512)
            pygame.mixer.init()
            if pygame.mixer.get_init():
                pygame.mixer.music.set_volume(self._volume)
        except Exception as e:
            log.warning("Falha ao inicializar mixer de áudio: %s", e)

    @property
    def is_paused(self) -> bool:
        return self._paused

    @property
    def volume(self) -> float:
        return self._volume

    @volume.setter
    def volume(self, v: float):
        self._volume = max(0.0, min(1.0, v))
        if pygame.mixer.get_init():
            pygame.mixer.music.set_volume(self._volume)

    def play(self, data: bytes):
        """Carrega e toca bytes MP3 ou WAV da memória. Áudio vazio/corrompido é
        ignorado com um log em vez de derrubar o loop de leitura."""
        if not data or not pygame.mixer.get_init():
            log.debug("Player.play ignorado (áudio vazio ou mixer não inicializado).")
            return
        self._offset_seconds = 0.0
        fmt = "wav" if data[:4] == b"RIFF" else "mp3"
        try:
            pygame.mixer.music.load(io.BytesIO(data), fmt)
            pygame.mixer.music.play()
        except Exception as e:
            log.error("Falha ao reproduzir áudio (dados corrompidos?): %s", e)
            return
        if self._paused:
            pygame.mixer.music.pause()

    def pause(self):
        # Não acumula get_pos() em _offset_seconds aqui: o pygame mantém a
        # posição congelada enquanto pausado (não reseta no pause/unpause),
        # então get_pos() já soma esse mesmo valor de novo — acumular aqui
        # dobrava a posição reportada a cada pausa (bug verificado com
        # tests/test_player.py). _offset_seconds só precisa ser zerado em
        # play().
        if pygame.mixer.get_init():
            pygame.mixer.music.pause()
        self._paused = True

    def unpause(self):
        if pygame.mixer.get_init():
            pygame.mixer.music.unpause()
        self._paused = False

    def get_pos(self) -> float:
        """Retorna a posição atual de reprodução em segundos."""
        if not pygame.mixer.get_init():
            return 0.0
        raw_ms = pygame.mixer.music.get_pos()
        if raw_ms < 0:
            return self._offset_seconds
        return self._offset_seconds + raw_ms / 1000.0

    def stop(self):
        if pygame.mixer.get_init():
            pygame.mixer.music.stop()

    def is_busy(self) -> bool:
        if not pygame.mixer.get_init():
            return False
        return pygame.mixer.music.get_busy()

    def quit(self):
        pygame.mixer.quit()
