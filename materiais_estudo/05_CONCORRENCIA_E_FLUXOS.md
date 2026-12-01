# 05 — Concorrência e Fluxos Internos

Este documento detalha como o app lida com múltiplas threads, asyncio e as corridas de dados tratadas.

---

## Os três mecanismos de concorrência

```
┌─────────────────────────────────────────────────────────────────────┐
│  UI thread (Qt event loop)                                          │
│  → Renderização de widgets, eventos de mouse/teclado, QTimer       │
└──────────┬──────────────────────────────────────────────────────────┘
           │  self.sig_*.emit()  (sinais Qt — thread-safe)
           │  ↑ único caminho seguro de volta para a UI
           │
┌──────────▼──────────────────────────────────────────────────────────┐
│  threading.Thread (daemon=True)                                     │
│  → Abertura de PDF (_open_book_bg)                                  │
│  → Renderização de página e prefetch                                │
│  → Busca de texto em todo documento (Ctrl+F)                        │
│  → Dicionário (_fetch_and_show)                                     │
│  → Loop de leitura TTS (via asyncio.run dentro da thread)           │
└──────────────────────────────────────────────────────────────────────┘
           │
┌──────────▼──────────────────────────────────────────────────────────┐
│  asyncio (dentro da thread do loop de leitura)                      │
│  → edge-tts é uma API assíncrona nativa                             │
│  → asyncio.create_task() pré-gera o próximo áudio enquanto          │
│    o atual toca                                                      │
└──────────────────────────────────────────────────────────────────────┘
```

---

## Loop de leitura TTS — detalhe completo

Roda em `asyncio.run(...)` dentro de uma thread dedicada.

### Fluxo por página

```
1. text_for_page(n)         → texto com 1 parágrafo por linha
   build_chunks(text)       → lista de trechos (~11 por página)

2. detect_lang()            → idioma para o dicionário

3. Para cada chunk[i] (a partir de current_chunk_idx):

   a) PIPELINE DE PRÉ-GERAÇÃO:
      Enquanto chunk[i] toca, dispara speak(chunk[i+1]) já
      → esconde latência de rede entre trechos
      
   b) BBOXES DE PALAVRAS:
      renderer.word_rects(n) → palavras e retângulos (com cache)
      _precompute_word_bboxes() → casa palavras do chunk com bboxes
      _highlight_chunk_from_words() → pinta trecho inteiro em ciano
      (nunca há um instante sem indicação visual do que está sendo lido)

   c) REPRODUÇÃO:
      player.play(audio_bytes)
      loop de polling a cada PLAYBACK_POLL_S:
          pos = player.get_pos()
          encontra a palavra cujo timing abrange `pos`
          atualiza grifo de palavra (sig_*.emit → PageView)

   d) TÉRMINO:
      espera até speech_end(timings) em vez de o MP3 acabar
      (evita esperar ~0,9 s de silêncio após cada frase)

4. Fim dos chunks da página → avança para página n+1
5. Última página → mark_finished(path)
```

### Como o seek na barra de tempo funciona

```
Usuário clica na barra de tempo em fração f
  ↓
_on_time_seek(f)
  ↓
timeline.locate(f × total_seconds) → (página, fração_dentro_da_página)
  ↓
fração × len(build_chunks(text)) → current_chunk_idx
  ↓
_restart_loop() → nova geração, nova thread, retoma da posição calculada
```

---

## Guardas contra corrida de dados

### 1. `GenerationGuard` — vozes sobrepostas

**Situação problemática:**
```
Thread A: await speak(chunk_7)  ← bloqueada aguardando rede
Usuário pula para página 50
Thread B: começa loop na página 50
Thread A: recebe o áudio → player.play() → voz da página 1 junto com a 50
```

**Solução:**
```python
# Ao iniciar nova leitura:
token = self._read_gen.next()  # invalida Thread A

# Dentro de Thread A, antes de player.play():
if not self._read_gen.is_current(token):
    return   # sou obsoleto, paro
```

### 2. `PDFRenderer._lock` (RLock) — PyMuPDF não é thread-safe

Protege `self._doc` e `self._cache`. Acessado por:
- UI thread (mostrar página)
- Thread de prefetch (n-1 e n+1)
- Thread de busca Ctrl+F (todas as páginas)
- Thread do loop TTS (extrair texto, buscar palavras)

A conversão de pixmap → imagem e o casamento de palavras rodam **fora** do lock (já são dados Python independentes, não tocam `_doc`).

### 3. `dictionary._cache_lock` — cache de definições

O cache de definições é alterado por uma thread por clique de palavra. Protegido por `threading.Lock`. Limitado a 500 entradas (política LRU) para não crescer indefinidamente.

### 4. `_render_and_draw` com token `(page, renderer)` — página errada na UI

**Situação problemática:**
```
Usuário vira página rápido (pág 10 → 11 → 12)
Thread renderizando pág 10 termina por último
Desenha pág 10 por cima de pág 12 (já visível)
```

**Solução:** o número da página e o renderer do momento do pedido viajam com a chamada. `_draw_image_if_current()` confere os dois na UI thread antes de desenhar.

### 5. `self._state_lock` — `current_chunk_idx`

Lido pela UI (para salvar posição) e escrito pelo loop TTS. Protegido por `threading.Lock`.

### 6. `self._alive` — callbacks de threads mortas

```python
# Em closeEvent():
self._alive = False   ← primeiro de tudo

# Em todo callback de thread que toca widget:
if not self._alive:
    return
```

Sem isso: thread em background agenda `sig_*.emit()` → Qt entrega na UI thread → widget já foi destruído → `RuntimeError`.

### 7. Grifos por `id`, não por índice

```
Thread A: desenha grifo no índice 2
Usuário adiciona novo grifo → índice 2 vira índice 3
Thread A: tenta apagar índice 2 → apaga o grifo errado
```

Solução: cada grifo tem `"id": uuid4().hex`. `delete()` busca por `id`, independente da posição na lista.

---

## Fluxo completo de abertura de PDF

```
SidebarMixin._load_book(path)
  ├─ _close_current_book()
  │     ├─ _stop_read_loop()          → invalida GenerationGuard
  │     ├─ player.stop()
  │     └─ renderer.close()
  │
  ├─ self._open_token += 1            → invalida aberturas anteriores em voo
  ├─ topbar.set_title("Abrindo…")
  └─ threading.Thread(_open_book_bg, (path, token))

[thread background] _open_book_bg(path, token)
  ├─ PDFRenderer(path)   ← varre todas as páginas (lento p/ livros grandes)
  │     ↓ sucesso
  └─ sig_book_opened.emit(path, renderer, token)

[UI thread] _on_book_opened(path, renderer, token)
  ├─ if token != self._open_token: renderer.close(); return
  │     (usuário abriu outro livro enquanto esse carregava)
  ├─ Restaura last_page/last_chunk da biblioteca
  ├─ Cria BookTimeline (usa page_lengths do renderer)
  ├─ _show_page(current_page)
  └─ _start_read_loop()
```

---

## Pausa e retomada (play/pause)

```
_toggle_play()
  ├─ Se pausado:
  │     player.unpause()
  │     _timer_running = True
  │     Registra hora de início da sessão
  │
  └─ Se tocando:
        player.pause()
        _timer_running = False
        hist.add_session(...)   ← salva sessão parcial imediatamente
```

O loop de leitura não para — ele apenas aguarda `player.is_paused` para continuar o polling. Quando despausado, retoma exatamente de onde parou, palavra por palavra.

---

## Medições de performance

### Silêncio entre trechos (antes e depois das otimizações)

| Fonte de latência | Antes | Depois |
|---|---|---|
| Cauda de silêncio do MP3 após última palavra | 0,88 s | 0,10 s (`SPEECH_TAIL_MARGIN`) |
| Sleep fixo entre trechos | 0,15 s | 0,05 s (`INTER_CHUNK_PAUSE_S`) |
| Busca do grifo do trecho (`search_text`) | 0,06 s | 0 s (bboxes pré-computados) |
| Bboxes por palavra (1 search por palavra) | 0,13 s | ~0 s (1 leitura da página, com cache) |
| Silêncio inicial do próximo MP3 | 0,25 s | 0,25 s |
| **Pausa total entre trechos** | **1,39 s** | **0,45 s** |

### Área da página visível (antes/depois do ajuste por largura)

| Resolução | Antes | Com largura | + Modo leitura |
|---|---|---|---|
| 1008×612 | 14,7% | 33,0% | — |
| 1300×820 | 21,2% | 45,7% | **72,7%** |
| 1920×1040 | 21,8% | 58,3% | — |
