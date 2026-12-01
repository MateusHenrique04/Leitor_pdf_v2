"""
Verificador de áudio para antes da apresentação.

Roda o caminho completo da narração — conexão, síntese de voz, marcação
temporal por palavra e reprodução — e diz, em português claro, o que
está pronto e o que não está.

Rode NO NOTEBOOK QUE VAI APRESENTAR, com o cabo do projetor já ligado:

    .venv311\\Scripts\\python.exe docs/apresentacao/checar_audio.py

Se algum item falhar, a mensagem diz o que fazer.
"""
import asyncio
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

# O console do Windows abre em cp1252 e embaralha os acentos das
# mensagens. Sem isto, a saída fica ilegível justamente na hora em que
# se precisa ler um diagnóstico com pressa.
for fluxo in (sys.stdout, sys.stderr):
    try:
        fluxo.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

FRASE = "Teste de som da apresentação. Um, dois, três."

OK = "  [ OK ]"
FALHA = "  [FALHA]"


def titulo(t):
    print()
    print(t)
    print("-" * len(t))


def main() -> int:
    problemas = []

    # ── 1. dispositivo de áudio ────────────────────────────────────
    titulo("1. Dispositivo de áudio")
    try:
        import pygame
        pygame.mixer.pre_init(44100, -16, 2, 512)
        pygame.mixer.init()
        print(f"{OK} mixer iniciado: {pygame.mixer.get_init()}")
    except Exception as e:
        print(f"{FALHA} o mixer não iniciou: {e}")
        print("        -> escolha a saída de som certa no Windows ANTES de abrir")
        print("           o app. Se trocar de saída com o app aberto, feche e")
        print("           abra de novo.")
        return 1

    # ── 2. internet e síntese de voz ───────────────────────────────
    titulo("2. Síntese de voz (precisa de internet)")
    try:
        from config import VOICES
        from core.tts import speak
        voz = VOICES.get("Francisca (PT-BR)") or next(iter(VOICES.values()))
        t0 = time.time()
        audio, marcas = asyncio.run(speak(FRASE, voz, 0))
        demora = time.time() - t0
        print(f"{OK} áudio gerado em {demora:.1f}s ({len(audio)/1024:.0f} KB)")
        if marcas:
            print(f"{OK} marcação temporal: {len(marcas)} palavras")
        else:
            print(f"{FALHA} nenhuma marcação temporal veio")
            print("        -> o destaque palavra a palavra não vai funcionar")
            problemas.append("sem marcação temporal")
    except Exception as e:
        print(f"{FALHA} não foi possível gerar o áudio: {type(e).__name__}: {e}")
        print("        -> confira a internet. Sem conexão NÃO HÁ NARRAÇÃO.")
        print("           Se a rede da sala bloquear, use o celular como roteador.")
        return 1

    # ── 3. reprodução audível ──────────────────────────────────────
    titulo("3. Reprodução")
    try:
        from core.player import Player
        p = Player()
        p.volume = 1.0
        print("        tocando... VOCÊ DEVE OUVIR UMA FRASE AGORA")
        p.play(audio)
        # O Player nasce pausado de propósito: o app só solta o som quando
        # o usuário aperta play. Sem este unpause, o teste ficaria mudo.
        p.unpause()
        inicio = time.time()
        tocou = False
        while time.time() - inicio < 15:
            if p.is_busy():
                tocou = True
            elif tocou:
                break
            time.sleep(0.1)
        if tocou:
            print(f"{OK} o player reproduziu o áudio até o fim")
        else:
            print(f"{FALHA} o player nunca reportou reprodução")
            problemas.append("player não tocou")
        p.quit()
    except Exception as e:
        print(f"{FALHA} erro ao reproduzir: {type(e).__name__}: {e}")
        return 1

    # ── veredito ───────────────────────────────────────────────────
    titulo("Veredito")
    if problemas:
        for p_ in problemas:
            print(f"  - {p_}")
        print("\n  Resolva antes de apresentar.")
        return 1
    print("  Tudo pronto do lado do software.")
    print()
    print("  CONFIRME COM OS OUVIDOS: você ouviu a frase de teste?")
    print("  Se NÃO ouviu, o problema é a saída de som do Windows ou o")
    print("  volume do projetor — não o aplicativo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
