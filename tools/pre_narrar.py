"""
tools/pre_narrar.py — gera de antemão o áudio de um livro inteiro e grava
no cache de TTS (config.TTS_CACHE_DIR), para a leitura funcionar sem
internet com a mesma voz e velocidade.

Uso:  python tools/pre_narrar.py LIVRO.pdf VOZ [VELOCIDADE_PCT]
      ex.: python tools/pre_narrar.py livro.pdf pt-BR-AntonioNeural 0
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import tts  # noqa: E402
from core.pdf_renderer import PDFRenderer  # noqa: E402
from core.text import build_chunks  # noqa: E402

CONCORRENCIA = 6
TENTATIVAS = 4


async def _um(sem, chunk, voice, speed, stats):
    async with sem:
        if tts._cache_get(chunk, voice, speed):
            stats["cache"] += 1
            return
        for tentativa in range(TENTATIVAS):
            audio, _ = await tts.speak(chunk, voice, speed)
            if audio:
                stats["ok"] += 1
                return
            await asyncio.sleep(2 * (tentativa + 1))
        stats["falha"] += 1


async def main(pdf, voice, speed):
    r = PDFRenderer(pdf)
    try:
        chunks = []
        for p in range(r.total):
            chunks += build_chunks(r.text_for_page(p) or "")
    finally:
        r.close()
    chunks = list(dict.fromkeys(c.strip() for c in chunks if c.strip()))
    stats = {"ok": 0, "cache": 0, "falha": 0}
    sem = asyncio.Semaphore(CONCORRENCIA)
    tarefas = [_um(sem, c, voice, speed, stats) for c in chunks]
    for i in range(0, len(tarefas), 200):
        await asyncio.gather(*tarefas[i:i + 200])
        print(f"  {min(i + 200, len(tarefas))}/{len(tarefas)} trechos", flush=True)
    print(os.path.basename(pdf), voice, stats, flush=True)
    return stats["falha"]


if __name__ == "__main__":
    speed = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    sys.exit(1 if asyncio.run(main(sys.argv[1], sys.argv[2], speed)) else 0)
