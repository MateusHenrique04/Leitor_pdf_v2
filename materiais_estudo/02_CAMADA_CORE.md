# 02 — Camada `core/` — Lógica de Negócio

A camada `core/` contém toda a lógica que **não depende de interface**. Nenhum arquivo aqui importa `PySide6`, `ui/` ou `data/`. Isso permite testar tudo em `pytest` sem abrir janela nenhuma.

---

## `core/pdf_renderer.py` — `PDFRenderer`

### Responsabilidade
Encapsula o PyMuPDF. Fornece páginas como imagens, texto para o TTS, coordenadas de palavras e busca de texto.

### Ponto crítico de performance
O `__init__` varre **todas as páginas** do documento para detectar cabeçalhos/rodapés repetidos. Por isso, a UI **sempre cria o renderer em thread de background** (nunca na thread principal).

### Thread safety
PyMuPDF não é thread-safe, mas o renderer é acessado simultaneamente por:
- Thread da UI (mostrar página)
- Thread de prefetch (páginas adjacentes)
- Thread de busca (Ctrl+F em todo documento)
- Thread do loop de leitura TTS

Um `threading.RLock` protege todo acesso a `_doc` e `_cache`.

### Principais membros

| Membro | Descrição |
|---|---|
| `PDFOpenError` | Exceção com mensagem amigável para o usuário (corrompido, senha, sem páginas) |
| `__init__(filepath)` | Abre o documento; detecta cabeçalho/rodapé (linhas que aparecem em ≥30% das páginas); mede o comprimento de texto de cada página (`page_lengths`) |
| `render_page(n)` | Rasteriza a página em `PDF_RENDER_DPI` (100 DPI). Cache LRU de até 10 páginas (`OrderedDict`) |
| `render_raw(n, scale)` | Rasteriza na escala exata pedida (zoom × DPI da tela) — texto nítido em qualquer zoom |
| `text_for_page(n)` | Texto limpo para o TTS: remove cabeçalho/rodapé, corrige hifenização, remove números de página, retorna **um parágrafo por linha** |
| `word_rects(n)` | Lista de `(palavra_normalizada, {x0,y0,x1,y1})` em ordem de leitura — usado para o grifo palavra a palavra |
| `search_text(n, text)` | Busca um trecho na página em 4 etapas (ver abaixo) |
| `text_in_rect(n, x0,y0,x1,y1)` | Texto sob um retângulo em pontos PDF — para exportar grifos |
| `word_at(n, pdf_x, pdf_y)` | Palavra sob um ponto — usada pelo dicionário interativo |
| `prefetch(n)` | Dispara threads daemon para pré-renderizar `n-1` e `n+1` |
| `get_toc()` | Retorna o sumário nativo do PDF como `[(level, title, page), ...]` |
| `close()` | Fecha o documento e limpa caches (idempotente) |

### Por que `text_for_page` não usa `get_text()` diretamente?

```
get_text()     → retorna cada linha VISUAL do PDF separada por \n
                 Uma frase de 3 linhas vira 3 strings, cada uma vai ao TTS separada.
                 Resultado: 49 trechos de ~9 palavras com pausa estranha no meio.

get_text("blocks") → retorna parágrafos agrupados pelo PyMuPDF.
                 Juntando as linhas de cada bloco, o \n passa a significar
                 "fim de parágrafo de verdade".
                 Resultado: ~11 trechos de ~25 palavras com pausa natural.
```

### Algoritmo `search_text` — 4 etapas

```
1. page.search_for(text, quads=True)
   → casamento exato via PyMuPDF, cobre a maioria dos casos
   → retorna múltiplos retângulos para frases multi-linha

2. Âncora pelo INÍCIO (5, 4, 3 ou 2 primeiras palavras)
   → encontra onde a frase começa e coleta linhas até cobrir o chunk inteiro

3. Âncora pelo FINAL (últimas 3 palavras)
   → útil quando o início é genérico mas o final é único na página

4. Fallback por palavras únicas (≥6 palavras significativas)
   → usa palavras que aparecem UMA SÓ VEZ na página
   → retorna as linhas inteiras onde elas estão
```

---

## `core/tts.py` — `speak()`

### Assinatura
```python
async def speak(text: str, voice: str, speed_pct: int) -> tuple[bytes, list[dict]]
```

### O que faz
Faz streaming do `edge_tts.Communicate`, acumulando:
- `bytes` do MP3 (campo `"audio"`)
- Eventos `WordBoundary` convertidos de **100-ns ticks** para segundos

### Retorno
```python
(
  bytes_mp3,          # áudio completo
  [
    {"word": "exemplo", "start": 0.123, "end": 0.456},
    ...
  ]
)
```

Essa lista de **timings** é o que permite destacar palavra por palavra em sincronia com o áudio.

### Detalhe importante: `boundary="WordBoundary"`

A partir do edge-tts 7, o padrão mudou para `SentenceBoundary`. Sem especificar `WordBoundary`, a lista de timings vinha sempre vazia e o grifo só avançava em blocos grandes.

### Falhas
Qualquer erro (sem internet, timeout, voz indisponível) loga e retorna `(b"", [])` sem derrubar o app. O chamador (`ReadingMixin`) trata áudio vazio como "pular este trecho".

### `speech_end(timings)` — onde o silêncio começa
```python
def speech_end(timings: list[dict]) -> float | None:
    return timings[-1]["end"] + SPEECH_TAIL_MARGIN  # margem de 0.10s
```
Todo MP3 do edge-tts tem ~0,9 s de silêncio após a última palavra. `speech_end` marca onde a fala de fato termina para não esperar esse silêncio.

---

## `core/player.py` — `Player`

### Responsabilidade
Wrapper fino sobre `pygame.mixer.music`. Carrega áudio diretamente de **bytes na memória** (via `io.BytesIO`), sem tocar o disco.

### Problema do `get_pos()` e pausas
`pygame.mixer.music` não tem API de "posição acumulada através de pausas". A solução:

```
play()   → self._offset_seconds = 0.0
           pygame.mixer.music.play()

pause()  → pygame.mixer.music.pause()   # NÃO acumula offset aqui
           self._paused = True           # pygame congela a posição no pause

get_pos() → self._offset_seconds + pygame.mixer.music.get_pos() / 1000.0
```

> **Por que não acumular no `pause()`?** O pygame mantém a posição congelada durante a pausa (não reseta). Acumular no `pause()` dobraria o valor reportado a cada pausa.

Isso é o que permite o loop de leitura sincronizar o grifo de palavra mesmo depois de pausar e retomar.

---

## `core/text.py` — Divisão de Texto em Chunks

### O problema
A regex simples `re.split(r'(?<=[.!?])\s+|\n', text)` quebrava em:
- Abreviações: `"Dr."`, `"Sr."`, `"p. 23"`, `"Fig. 3"` viravam fim de frase
- Números decimais: `"3.5"` virava dois pedaços
- Reticências: `"Ele hesitou... e saiu"` era cortado no meio

### A solução: `split_sentences()`
Antes de dividir, substitui temporariamente os pontos que **não** são fim de frase por um caractere de controle (`\x00`):

```python
_GUARD = "\x00"

guarded = _ELLIPSIS_RE.sub(...)   # "..." → "\x00\x00\x00"
guarded = _DECIMAL_RE.sub(...)    # "3.5" → "3\x005"
guarded = _ETC_RE.sub(...)        # "etc." (seguido de minúscula) → "etc\x00"
guarded = _ABBR_RE.sub(...)       # "Dr." → "Dr\x00"

parts = _SPLIT_RE.split(guarded)
return [p.replace(_GUARD, ".") for p in parts]  # restaura pontos
```

### `build_chunks()` — agrupamento de frases
Cada chunk vira UMA requisição ao TTS (que custa latência de rede + silêncio inicial de ~0,25 s).

Regras:
- Frases do **mesmo parágrafo** são agrupadas até `TARGET_CHUNK_CHARS = 240` caracteres
- Nunca junta frases de parágrafos diferentes (a pausa entre parágrafos é intencional)
- Nenhum chunk passa de `MAX_CHUNK_CHARS = 520`
- Frases muito longas são cortadas em pontos de oração (`;`, `:`, travessão, `,`)

**Impacto medido:**
| | Antes | Depois |
|---|---|---|
| Trechos por página | 49 | 11 |
| Palavras por trecho | ~9 | ~25 |
| Pausa a cada | 8,9 s | 21,7 s |
| Silêncio por minuto | ~9,4 s | ~1,2 s |

---

## `core/generation.py` — `GenerationGuard`

### O problema que resolve
Quando o usuário pula para a próxima página enquanto o TTS ainda está gerando áudio para a página anterior:
- Se usarmos `threading.Event`: a thread antiga pode estar bloqueada num `await` de rede no momento do `clear()`. Ela nunca vê o `set()` e volta a tocar **junto com a thread nova** → vozes sobrepostas.
- Com `GenerationGuard`: cada execução recebe um número único. Antes de qualquer escrita de estado ou reprodução de áudio, a thread verifica se ainda é a geração mais recente.

### Como funciona
```python
guard = GenerationGuard()

# Ao iniciar nova leitura:
token = guard.next()   # invalida todas as execuções anteriores

# Dentro do loop de leitura (thread):
if not guard.is_current(token):
    return   # sou obsoleto, paro silenciosamente
```

---

## `core/duration.py` — `BookTimeline`

### O problema
O áudio nunca existe inteiro — cada trecho é sintetizado sob demanda. Não há arquivo para medir. A duração total precisa ser **estimada** a partir da quantidade de texto.

### Três decisões de design

**1. A posição não depende da constante de ritmo.**
```
posição = caracteres_lidos ÷ caracteres_totais
```
A constante aparece nos dois lados e se cancela. Só os rótulos de hora dependem do ritmo absoluto.

**2. A constante é calibrada durante a leitura.**
Cada trecho reporta quantos caracteres consumiram quanto tempo (medido pelos timings do TTS, não pelo relógio do usuário). Uma pausa manual não entra na conta.

**3. A calibração usa mediana, não média.**
Uma única medição estranha (já observada: `~64 c/s` em vez de `~17 c/s`) empurrava a estimativa de 12 h para 8 h de uma vez. Com mediana, outliers não derrubam a estimativa.

### Seek na barra de tempo
`BookTimeline.locate(segundos)` → `(página, fração dentro da página)` → índice de trecho. Precisão de ~8 segundos (granularidade de um trecho).

---

## `core/dictionary.py` — `lookup()`

### Cascata de backends
```
detecta idioma da palavra
  ↓
"en"  → Free Dictionary API (inglês)
"es"  → Free Dictionary API (espanhol)
outro → dicio.com.br (scraping)
        → Wiktionary PT (REST)
        → Free Dictionary API (en)
        → Free Dictionary API (es)
```

### Formato de retorno padronizado
```python
{
    "word": "exemplo",
    "phonetic": "/eˈzẽplu/",
    "lang": "pt",
    "source": "dicio.com.br",
    "meanings": [
        {
            "part_of_speech": "substantivo",
            "definitions": ["Aquilo que serve de modelo.", "..."]
        }
    ]
}
```

### Cache com TTL assimétrico
| Situação | TTL |
|---|---|
| Resultado positivo (encontrou) | Eterno (`expires_at = None`) — a definição não muda em runtime |
| Resultado negativo (não encontrou) | 600 segundos — permite nova tentativa após instabilidade temporária |
| Erro de rede | Não cacheia — permite tentar novamente quando a conexão voltar |

A UI usa a chave `"_network_error": True` para mostrar "Sem conexão" em vez de "Definição não encontrada".
