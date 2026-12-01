# Documentação Técnica — Ler Comigo

> Este documento complementa o [`README.md`](README.md) (visão geral e uso) e o
> [`ADICIONAR_FUNCIONALIDADE.md`](ADICIONAR_FUNCIONALIDADE.md) (guia rápido de
> "onde editar"). Aqui o foco é **arquitetura, fluxos internos, formatos de
> dados e decisões de design** — o material que normalmente se perde na
> cabeça de quem escreveu o código.

## Índice

1. [Visão geral](#1-visão-geral)
2. [Stack e dependências](#2-stack-e-dependências)
3. [Arquitetura em camadas](#3-arquitetura-em-camadas)
4. [Estrutura de diretórios](#4-estrutura-de-diretórios)
5. [Ciclo de vida da aplicação](#5-ciclo-de-vida-da-aplicação)
6. [Camada `core/` — lógica de negócio](#6-camada-core--lógica-de-negócio)
7. [Camada `data/` — persistência](#7-camada-data--persistência)
8. [Camada `ui/` — interface (mixins)](#8-camada-ui--interface-mixins)
9. [Fluxos-chave em detalhe](#9-fluxos-chave-em-detalhe)
10. [Concorrência](#10-concorrência)
11. [Configuração (`config.py`)](#11-configuração-configpy)
12. [Tratamento de erros e resiliência](#12-tratamento-de-erros-e-resiliência)
13. [Testes](#13-testes)
14. [CI/CD](#14-cicd)
15. [Build e distribuição (PyInstaller)](#15-build-e-distribuição-pyinstaller)
16. [Atalhos de teclado](#16-atalhos-de-teclado)
17. [Limitações conhecidas e melhorias futuras](#17-limitações-conhecidas-e-melhorias-futuras)
18. [Glossário](#18-glossário)

---

## 1. Visão geral

**Ler Comigo** é um leitor de PDF desktop (Windows/Linux/Mac) que lê o texto
em voz alta com destaque sincronizado, tem dicionário interativo por clique
de palavra, sistema de grifos persistentes, biblioteca com progresso de
leitura e modo foco. É uma aplicação **Python + PySide6 (Qt) monolítica de
processo único** — sem backend, sem banco de dados, sem instalação além do
Python: todo o estado é gravado em arquivos JSON ao lado do executável.

> A interface foi originalmente escrita em CustomTkinter e reimplementada em
> Qt. O que mudou foi a camada `ui/`: `core/` e `data/` atravessaram a
> migração praticamente intactos, que é o resultado esperado da regra de
> dependência da seção 3.

Tamanho do código-fonte (sem testes): **≈ 6.200 linhas** distribuídas em
`core/` (lógica pura, ~1.575 linhas), `data/` (persistência, ~350 linhas),
`ui/` (interface, ~4.080 linhas) e a raiz (`main.py` + `config.py`, ~230
linhas).

## 2. Stack e dependências

| Camada | Biblioteca | Uso |
|---|---|---|
| UI | `PySide6` (Qt 6) | Janela, widgets, cena gráfica da página, sinais entre threads |
| Renderização PDF | `pymupdf` (fitz) | Abrir PDF, rasterizar página, extrair texto/palavras/TOC, busca de texto |
| Imagem | `pillow` (PIL) | Composição de grifos sobre a página, redimensionamento, cache |
| TTS | `edge-tts` | Síntese de voz via serviço da Microsoft (streaming + word-boundaries) |
| Áudio | `pygame` (`pygame.mixer.music`) | Reprodução do MP3 gerado |
| Dicionário | `requests` + `beautifulsoup4` | Scraping de dicio.com.br, chamadas REST a Wiktionary/Free Dictionary |
| Detecção de idioma | `langdetect` | pt/en/es para escolher o backend de dicionário |
| Empacotamento | `pyinstaller` | Gera `dist/main.exe` |
| Dev | `pytest`, `ruff` | Testes e lint |

Todas fixadas com piso mínimo de versão em `requirements.txt` — comentário no
próprio arquivo explica por que (PySide6/pymupdf/edge-tts quebram API entre
minor versions).

## 3. Arquitetura em camadas

Regra de dependência estrita, reforçada por convenção (não há enforcement
automatizado como import-linter):

```
ui/    → pode importar core/ e data/
core/  → não importa ui/ nem data/ (lógica pura, testável sem abrir janela)
data/  → não importa ui/ nem core/ (só config.py)
config.py → não importa nada do projeto (raiz da árvore de dependências)
```

```
┌─────────────────────────────────────────────────────────┐
│  ui/  (PySide6/Qt — orquestra, nunca guarda regra)        │
│  app.py = QMainWindow + 6 mixins de comportamento          │
│  + widgets por região (PageView, Sidebar, TopBar,          │
│    TransportBar, RightPanel, SearchBar)                    │
└───────────────┬─────────────────────────┬─────────────────┘
                 │                         │
                 ▼                         ▼
┌─────────────────────────┐   ┌─────────────────────────────┐
│  core/  (sem estado de   │   │  data/  (persistência JSON)  │
│  UI, testável isolado)   │   │                               │
│  - pdf_renderer.py       │   │  - _jsonio.py (I/O atômico)  │
│  - dictionary.py         │   │  - library.py                │
│  - tts.py                │   │  - history.py                │
│  - player.py             │   │  - highlights.py              │
└─────────────────────────┘   │  - prefs.py                   │
                               └───────────┬───────────────────┘
                                           ▼
                               ┌─────────────────────────────┐
                               │  config.py (única fonte de    │
                               │  verdade: cores, fontes,      │
                               │  vozes, paths, DPI)            │
                               └─────────────────────────────┘
```

**Por que essa separação importa na prática**: os 12 arquivos de `tests/`
cobrem `core/` e `data/` justamente porque nenhum deles depende da camada
gráfica — dá para instanciar `PDFRenderer`, chamar `dic.lookup()` ou
exercitar `build_chunks` num teste puro, sem `QApplication`. Qualquer lógica
que acabar vazando para dentro de `ui/` fica, na prática, impossível de
testar sem montar uma janela real.

A migração de CustomTkinter para Qt é a evidência mais direta do valor dessa
regra: a camada `ui/` foi reescrita inteira e os testes de `core/` e `data/`
continuaram passando sem alteração.

## 4. Estrutura de diretórios

```
Leitor_pdf_v2/
├── main.py                    # ponto de entrada — QApplication + App()
├── config.py                  # cores (C), fontes (FONTS), vozes (VOICES),
│                               # velocidades (SPEEDS), paths, DPI — única
│                               # fonte de verdade para toda a UI
├── core/                      # lógica de negócio, sem dependência de UI
│   ├── pdf_renderer.py        # PDFRenderer: abrir/renderizar/extrair/buscar
│   ├── dictionary.py          # lookup() — cascata de backends + cache
│   ├── tts.py                 # speak() — edge-tts assíncrono
│   └── player.py              # Player — wrapper de pygame.mixer.music
├── data/                      # persistência em JSON, cache em memória
│   ├── _jsonio.py             # load_json/save_json — I/O atômico + backup
│   ├── library.py             # biblioteca de livros (progresso, "lido")
│   ├── history.py             # histórico de sessões de leitura
│   ├── highlights.py          # grifos manuais/automáticos por livro/página
│   └── prefs.py                # voz/velocidade/volume/zoom/autoscroll/cor
├── ui/                         # interface — widgets por região + mixins
│   ├── app.py                  # App(*Mixins, QMainWindow): init, _build,
│   │                            # sinais, atalhos, sessão, closeEvent
│   │   ── widgets (uma região da tela cada) ──
│   ├── page_view.py             # PageView(QGraphicsView): página, zoom/pan,
│   │                             # camadas de destaque, cena em pontos PDF
│   ├── sidebar.py                # Sidebar: biblioteca, abas Lendo/Lidos
│   ├── topbar.py                  # TopBar: título, zoom, página, modo leitura
│   ├── transport.py                # TransportBar: play/pause, barra de tempo
│   ├── right_panel.py               # RightPanel: voz/velocidade/volume/grifos
│   ├── collapsible.py                # SideDock/EdgeHandle: recolher as laterais
│   ├── search.py                      # SearchBar + SearchMixin: busca no livro
│   │   ── mixins (um comportamento cada) ──
│   ├── reading.py                # ReadingMixin: loop de leitura TTS (asyncio)
│   ├── highlights_mixin.py        # HighlightsMixin: seleção manual, efêmeros
│   ├── dict_popup.py               # DictPopupMixin: clique em palavra → popup
│   ├── toc_window.py                # TocMixin: janela de sumário
│   ├── focus_dialog.py               # FocusMixin: diálogo e countdown do foco
│   │   ── apoio ──
│   ├── theme.py                   # paleta, fonte e QSS da aplicação
│   ├── icons.py                    # ícones desenhados em código (sem assets)
│   └── widgets.py                   # ClickSlider, ElidedLabel, MenuButton,
│                                     # CollapsibleSection
├── tests/                       # pytest — 12 arquivos cobrindo core/ e data/
│                                 # (ui/ não tem testes automatizados)
├── .github/workflows/ci.yml     # ruff check + pytest em cada push/PR
├── main.spec                     # receita do PyInstaller (dist/LerComigo.exe)
├── library.json, history.json,   # ESTADO DO USUÁRIO — nunca versionado
│ highlights.json, prefs.json,    # (.gitignore), gerado em runtime ao lado
│ .window_geometry                # do executável/script
├── README.md                      # instalação, uso, atalhos
├── ADICIONAR_FUNCIONALIDADE.md    # guia rápido "quero mudar X → edito Y"
└── DOCUMENTACAO_TECNICA.md        # este arquivo
```

## 5. Ciclo de vida da aplicação

1. `main.py` cria o `QApplication`, aplica paleta/fonte/QSS de `ui/theme.py`,
   instancia `ui.app.App()` e entra em `app.exec()` — é o único código fora
   de `ui/`/`core/`/`data/`/`config.py`.
2. `App.__init__`:
   - Restaura a geometria salva em `.window_geometry`. O arquivo da versão
     Tk guardava `"LxA+X+Y"`; o atual guarda `"qt:<hex>"` de
     `saveGeometry()`. Formato antigo é ignorado, caindo no tamanho padrão
     (1300x820) em vez de falhar.
   - Carrega preferências (`data/prefs.py`) — voz, velocidade, volume, zoom,
     auto-scroll, modo de ajuste, seções do painel, cor de grifo — cada uma
     validada contra `config.py` antes de ser aceita.
   - Inicializa estado em memória (página atual, chunk atual, locks,
     flags de modo foco/seleção de grifo).
   - Cria o `Player` (inicializa `pygame.mixer`).
   - Chama `_build()` (instancia os widgets de cada região e os posiciona),
     `_connect()` (liga sinais dos widgets e os `sig_*` das threads de fundo
     aos slots da janela) e `_setup_shortcuts()` (atalhos globais).
   - Popula a biblioteca e inicia o cronômetro de sessão (`QTimer`).
3. Usuário abre um PDF (botão "Abrir PDF", `Ctrl+O`, ou clique num livro da
   biblioteca) → `App._load_book` → thread de background abre o
   `PDFRenderer` → volta para a thread da UI pelo sinal `sig_book_opened` →
   `_on_book_opened` dispara `_show_page()` e inicia o `_read_loop` (asyncio
   rodando em outra thread).
4. Ao fechar a janela, `App.closeEvent()`:
   - Se o modo foco está ativo, pede confirmação antes de sair; se o usuário
     desistir, `event.ignore()` cancela o fechamento.
   - Marca `self._alive = False` (toda thread de fundo checa essa flag antes
     de emitir qualquer sinal).
   - Invalida a geração do loop de leitura, salva posição/sessão, força
     flush dos grifos, encerra o `pygame`, fecha o `PDFRenderer`, limpa
     `.tmp_audio/`, grava a geometria e aceita o evento.

## 6. Camada `core/` — lógica de negócio

### 6.1 `core/pdf_renderer.py` — `PDFRenderer`

Encapsula o PyMuPDF. **Nunca deve ser instanciado na thread principal** em
livros grandes — o `__init__` varre **todas** as páginas do documento para
detectar cabeçalhos/rodapés repetidos (por isso `ui/sidebar.py` sempre cria
o renderer numa `threading.Thread`).

**Thread-safe desde a auditoria de concorrência**: PyMuPDF não é thread-safe,
mas `PDFRenderer` é acessado pela UI, pelo prefetch, pela busca em todas as
páginas e pelo loop de leitura ao mesmo tempo. Um `threading.RLock` protege
todo acesso a `_doc`/`_cache`; a conversão de pixmap→`PIL.Image` em
`render_page` e o casamento de palavras em `search_text` rodam fora do lock
(só a parte que toca o documento PyMuPDF precisa dele). `close()` marca um
flag `_closed`; chamadas depois disso retornam vazio em vez de lançar —
threads de prefetch que ainda estejam em voo quando o livro é trocado não
geram log de erro.

| Membro | Descrição |
|---|---|
| `PDFOpenError` | Exceção com mensagem já segura para exibir ao usuário (arquivo corrompido, protegido por senha, sem páginas, caminho inexistente). |
| `__init__(filepath)` | Abre o documento; levanta `PDFOpenError` para qualquer falha; detecta cabeçalho/rodapé repetido (linha que aparece em ≥30% das páginas, mínimo 3) para remover do texto lido pelo TTS. |
| `render_page(n) -> PIL.Image` | Rasteriza a página `n` (0-indexed) em `PDF_RENDER_DPI` (config, padrão 100). Cache **LRU real** de até 10 páginas (`OrderedDict` + `move_to_end`/`popitem(last=False)`). |
| `text_for_page(n) -> str` | Texto normalizado (NFKC) para o TTS: remove linhas iguais ao cabeçalho/rodapé detectado, corrige hifenização de fim de linha (`pala-\nvra` → `palavra`), remove números de página isolados, colapsa espaços/quebras. |
| `search_text(n, text) -> list[dict]` | Ver [§9.3](#93-busca-de-texto-e-grifo-automático-search_text) — heurística de 4 etapas para localizar um trecho na página e retornar bboxes em pontos PDF. |
| `text_in_rect(n, x0, y0, x1, y1) -> str` | Texto contido num retângulo (pontos PDF) — usado para exportar o texto sob um grifo sem a UI acessar `_doc` diretamente. |
| `word_at(n, pdf_x, pdf_y) -> str \| None` | Palavra sob um ponto (usado no clique do dicionário). |
| `prefetch(n)` | Dispara threads daemon para pré-renderizar `n-1`/`n+1` (esconde a latência de troca de página). |
| `get_toc() -> list[(level, title, page)]` | Sumário do PDF (bookmarks nativos); `[]` se ausente. |
| `close()` | Fecha o documento e limpa o cache (idempotente). |

### 6.2 `core/dictionary.py` — `lookup()`

Busca definição de uma palavra através de uma **cascata de backends**, com
cache em memória (não persiste em disco — reinicia a cada execução do app).

```
detected_lang == "en"  → Free Dictionary API (en)
detected_lang == "es"  → Free Dictionary API (es)
default (pt-BR/None)   → dicio.com.br (scraping)
                        → Wiktionary PT (REST)
                        → Free Dictionary API (en)
                        → Free Dictionary API (es)
```

Cada backend é uma função `_lookup_*` isolada e testável (`tests/test_dictionary.py`
faz monkeypatch nelas diretamente). Retorno padronizado:

```python
{
    "word": str, "phonetic": str | None, "lang": str,
    "source": "dicio.com.br" | "wiktionary" | "freedictionary",
    "meanings": [{"part_of_speech": str, "definitions": [str, ...]}],
}
```

**Cache com TTL assimétrico** — decisão de design relevante:
- Resultado **positivo** (palavra encontrada) → cacheado **para sempre**
  (`expires_at = None`), pois a definição de uma palavra não muda em runtime.
- Resultado **negativo** (nenhum backend encontrou) → cacheado por
  `_NEG_CACHE_TTL = 600s`, para não travar permanentemente uma palavra que
  na verdade existe mas falhou por instabilidade momentânea de um backend.
- Erro de **rede** em todos os backends tentados → retorna
  `{"_network_error": True}` e **não cacheia** — permite nova tentativa assim
  que a conexão voltar. A UI (`ui/dict_popup.py`) usa essa chave para mostrar
  "Sem conexão com a internet" em vez de "Definição não encontrada".

`detect_lang(text)` usa `langdetect`; falha silenciosa (`None`) se a
biblioteca não conseguir decidir.

### 6.3 `core/tts.py` — `speak()`

```python
async def speak(text: str, voice: str, speed_pct: int) -> tuple[bytes, list[dict]]
```

Streama de `edge_tts.Communicate`, acumulando bytes de áudio (MP3) e eventos
`WordBoundary` (convertidos de *ticks* de 100ns para segundos) em
`[{"word", "start", "end"}, ...]` — é essa lista de timings que permite o
destaque **palavra por palavra** sincronizado com o áudio. Qualquer falha
(sem internet, voz indisponível, timeout) é logada e retorna `(b"", [])` sem
lançar exceção — quem chama (`ControlsMixin._read_loop`) trata áudio vazio
como "pular este trecho" e mostra aviso transitório na UI.

### 6.4 `core/player.py` — `Player`

Wrapper fino sobre `pygame.mixer.music` (áudio único, carregado a partir de
bytes via `io.BytesIO`, sem tocar disco). Ponto sutil: `pygame.mixer.music`
não tem uma API nativa de "posição acumulada através de pausas", então
`Player` mantém `_offset_seconds` manualmente — cada `pause()` soma o tempo
decorrido antes de pausar, e `get_pos()` soma o offset acumulado ao tempo
decorrido do trecho atual. Isso é o que permite ao loop de leitura
sincronizar o destaque de palavra com `timings` mesmo através de
pausas/retomadas.

## 7. Camada `data/` — persistência

Todos os quatro módulos (`library`, `history`, `highlights`, `prefs`) seguem
o mesmo padrão: **cache em memória (`_cache` module-level) + `_jsonio.py`**
para I/O em disco. Isso evita reler o JSON do zero a cada chamada, mantendo
uma única fonte de verdade em memória durante a execução do processo.

### 7.1 `data/_jsonio.py` — fundação compartilhada

```python
load_json(path, default) -> Any
save_json(path, data) -> bool
```

- **Escrita atômica**: grava em `<path>.tmp` e faz `tmp.replace(path)` — um
  crash no meio da escrita nunca deixa o JSON principal truncado/corrompido.
- **Backup em vez de descarte silencioso**: se o JSON existente falhar ao
  parsear, o arquivo é renomeado para `<path>.corrupted` (preservando os
  dados do usuário para inspeção manual) e a função retorna `default` em vez
  de lançar exceção.
- Toda falha é logada (`log.error`/`log.warning`) em vez de engolida por um
  `except: pass` — decisão explicitamente documentada no cabeçalho do
  arquivo como correção de uma auditoria de código anterior.

### 7.2 `library.json` — biblioteca de livros

Chave = caminho absoluto do PDF.

```json
{
  "/caminho/livro.pdf": {
    "last_page": 12,
    "last_chunk_idx": 3,
    "total_pages": 240,
    "finished": false
  }
}
```

API: `add`, `remove`, `get`, `save_position(path, page, chunk_idx)`,
`save_total`, `mark_finished`, `is_finished`, `all_books()`.

### 7.3 `history.json` — histórico de sessões

Lista append-only, uma sessão por entrada:

```json
[{"start": "13/09/2026 14:02", "duration": "00h 12m 30s",
  "seconds": 750.0, "book": "livro.pdf"}]
```

`add_session(...)` é chamado a cada `_toggle_play` para pausa e no `_quit`.

### 7.4 `highlights.json` — grifos por livro/página

```json
{
  "/caminho/livro.pdf": {
    "3": [
      {"id": "a1b2c3d4e5f6...", "x0": 72.5, "y0": 100.2,
       "x1": 400.1, "y1": 115.8,
       "color": "#FFDD00", "opacity": 0.35}
    ]
  }
}
```

Coordenadas em **pontos PDF** (não pixels de tela — independentes de
zoom/DPI). `add()` deduplica retângulos quase idênticos (margem de 1pt) e
dá um `id` único (`uuid4().hex`) a cada grifo novo — `delete()` identifica
pelo `id`, não pelo índice na lista, para não apagar o grifo errado se a
ordem mudar entre desenhar e apagar. Um `highlights.json` de uma versão
anterior sem `id` é migrado automaticamente na primeira leitura (cada grifo
sem `id` recebe um novo e o arquivo é salvo de volta — nenhum dado é
perdido). Toda operação que modifica grifos (`add`, `delete`, `clear_page`,
`clear_book`) persiste **imediatamente** (`save_to_disk()` interno) — grifos
não dependem mais de fechamento normal do app para não se perderem num
crash.

### 7.5 `prefs.json` — preferências persistidas entre sessões

```json
{
  "voice": "Antonio (PT-BR)", "speed": "1×", "volume": 0.7,
  "zoom": 2.5, "autoscroll": true,
  "highlight_color_label": "🟡 Amarelo"
}
```

`_DEFAULTS` define o schema; `get_all()` faz merge com o que está salvo, de
modo que adicionar uma nova preferência no futuro não quebra arquivos
antigos (chaves ausentes caem no default).

## 8. Camada `ui/` — interface (widgets + mixins)

A camada combina **duas formas de composição**, e a distinção é a chave
para achar onde mexer:

- **Regiões da tela são widgets Qt**, instanciados por `App._build()` e
  ligados por sinais em `App._connect()`. São classes comuns, com estado
  próprio, que conversam com a janela por sinais — não conhecem `App`.
- **Comportamentos transversais são mixins** de `App`. Cada mixin assume que
  `self` tem os atributos que `App.__init__` inicializa (ex.:
  `self.renderer`, `self.view`, `self.player`), então **não são reutilizáveis
  fora de `App`** — são partições de uma única classe, não componentes
  independentes.

```python
class App(ReadingMixin, HighlightsMixin, SearchMixin, DictPopupMixin,
          TocMixin, FocusMixin, QMainWindow):
```

Na versão em CustomTkinter, as regiões da tela também eram mixins
(`SidebarMixin`, `ViewerMixin`, `ControlsMixin`, `RightPanelMixin`). Virar
widgets foi o que permitiu testar o layout de cada região isoladamente e
eliminou o acoplamento em que qualquer mixin podia tocar em qualquer widget
de qualquer outro.

**Widgets (uma região da tela cada)**

| Widget | Arquivo | Responsabilidade |
|---|---|---|
| `PageView(QGraphicsView)` | `page_view.py` | A página como cena gráfica em pontos PDF: zoom, pan, ajuste por largura, camadas de destaque, render em thread |
| `Sidebar` | `sidebar.py` | Lista de livros (abas "Lendo"/"Lidos"), progresso por título, remover da biblioteca |
| `TopBar` | `topbar.py` | Título do livro, zoom, modo de ajuste, página corrente, alternar modo leitura |
| `TransportBar` | `transport.py` | Play/pause, página/trecho anterior e seguinte, barra de tempo, status, cronômetro |
| `RightPanel` | `right_panel.py` | Voz, velocidade, volume, cor de grifo, ações do livro, modo foco — em seções recolhíveis |
| `SideDock` / `EdgeHandle` | `collapsible.py` | Recolher e revelar as colunas laterais, com a aba na borda |
| `SearchBar` | `search.py` | Campo de busca e navegação entre ocorrências |

**Mixins (um comportamento cada)**

| Mixin | Arquivo | Responsabilidade |
|---|---|---|
| `ReadingMixin` | `reading.py` | **Loop assíncrono de leitura TTS**, destaque por palavra, auto-scroll, barra de tempo |
| `HighlightsMixin` | `highlights_mixin.py` | Seleção manual de grifo, remoção, bboxes palavra-a-palavra, exportação para Markdown |
| `SearchMixin` | `search.py` | Busca no documento inteiro, em thread, e camada de resultados |
| `DictPopupMixin` | `dict_popup.py` | Clique em palavra → popup de definição |
| `TocMixin` | `toc_window.py` | Janela do sumário, navegação por clique |
| `FocusMixin` | `focus_dialog.py` | Diálogo de configuração e countdown do modo foco |

**Apoio.** `ui/theme.py` concentra paleta, fonte e a folha QSS da aplicação —
nenhum widget define cor própria. `ui/icons.py` desenha os ícones em código,
para o executável não depender de arquivos de imagem. `ui/widgets.py` reúne
os componentes reaproveitados: `ClickSlider` (slider que salta para o ponto
clicado em vez de andar um passo), `ElidedLabel`, `MenuButton` e
`CollapsibleSection`.

## 9. Fluxos-chave em detalhe

### 9.1 Abertura de um PDF (sem travar a UI)

```
usuário clica em "Abrir PDF" / livro da biblioteca
  → App._load_book(path)
      · cancela leitura em andamento (_stop_read_loop(), player.stop())
      · fecha renderer anterior; limpa a cena; mostra "Abrindo…"
      · incrementa _open_token  ← identifica ESTA tentativa de abertura
      · dispara threading.Thread(_open_book_bg, args=(path, token))
  → [thread background] _open_book_bg
      · PDFRenderer(path)  ← pode ser lento (varredura de cabeçalho/rodapé)
      · sig_book_opened.emit(path, renderer, token)   # ou sig_book_failed
  → [thread da UI] _on_book_opened
      · se token != self._open_token: fecha o renderer e desiste
        (o usuário já escolheu outro livro nesse meio tempo)
      · restaura last_page/last_chunk_idx de library.json
      · _show_page(current_page)
      · _start_read_loop()    # nova geração + nova thread p/ o loop de leitura
```

Uma armadilha que a versão anterior tinha aqui desapareceu com os sinais. A
exceção `e` de um `except PDFOpenError as e` é apagada pelo Python ao sair
do bloco `except`; quando o retorno à UI era uma lambda agendada para rodar
depois, capturar `e` virava `NameError` em runtime, e a mensagem precisava
ser copiada para uma variável local antes. Com `sig_book_failed.emit(path,
str(e), token)`, a string é avaliada na hora da emissão e viaja como valor —
não há captura tardia para dar errado.

### 9.2 Loop de leitura (`ReadingMixin._read_loop`, assíncrono)

Roda em `asyncio.run(...)` dentro de uma thread dedicada (thread ≠ thread da
UI; a comunicação com a interface é sempre por sinal Qt, nunca tocando em
widget). Pseudocódigo do fluxo por página:

1. Extrai o texto da página (`renderer.text_for_page`, que devolve **um
   parágrafo por linha** — ver [§9.2.1](#921-o-que-define-a-fluidez-da-leitura))
   e monta os trechos com `core.text.build_chunks`: as frases do mesmo
   parágrafo são agrupadas até ~240 caracteres, sem nunca juntar parágrafos
   diferentes. A mesma função serve `_get_current_chunks`, então o loop e os
   botões `◂`/`▸` contam sempre os mesmos trechos.
2. Detecta idioma da página (primeiros 500 chars) para alimentar o
   dicionário.
3. Para cada trecho (chunk), a partir de `current_chunk_idx`:
   - **Pipeline de pré-geração**: enquanto o chunk `i` está tocando, já
     dispara `asyncio.create_task(speak(chunks[i+1]))` para o próximo —
     esconde a latência de rede do TTS entre os trechos.
   - Assim que o áudio chega, resolve o retângulo de cada palavra que será
     falada (`_precompute_word_bboxes`, uma leitura da página com cache) e
     pinta o trecho inteiro a partir deles (`_highlight_chunk_from_words`),
     para nunca haver um instante sem indicação visual do que está sendo
     lido. Sem `timings` (falha de rede) cai no caminho antigo,
     `_highlight_ephemeral`.
   - `player.play(audio)` e então um loop de polling (`await
     asyncio.sleep(PLAYBACK_POLL_S)`) que consulta `player.get_pos()` e
     move o grifo para a palavra correspondente ao tempo de reprodução —
     é isso que produz o destaque **palavra por palavra** sincronizado.
   - A reprodução para em `core.tts.speech_end(timings)`, e não quando o
     MP3 acaba: todo arquivo do edge-tts traz ~0,9 s de silêncio depois da
     última palavra.
   - Áudio vazio (falha de TTS) não trava o loop: mostra aviso transitório
     (`_show_transient_status`) e segue para o próximo trecho.
4. Ao esgotar os trechos da página, avança para `current_page + 1`; se for a
   última página, marca o livro como lido (`lib.mark_finished`).

#### 9.2.1 O que define a fluidez da leitura

Cada trecho é **uma requisição ao edge-tts**, e toda requisição custa uma
pausa. Medido neste projeto (voz `es-ES-AlvaroNeural`, mesmos números em
pt-BR e en-US):

| Parcela do silêncio entre trechos | Antes | Agora |
|---|---|---|
| Cauda de silêncio do MP3 após a última palavra | 0,88 s | 0,10 s (`SPEECH_TAIL_MARGIN`) |
| `sleep` fixo no fim do laço | 0,15 s | 0,05 s (`INTER_CHUNK_PAUSE_S`) |
| Busca do grifo do trecho (`search_text`) | 0,06 s | 0 s (vem dos bboxes) |
| Bboxes por palavra (uma `search_text` por palavra) | 0,13 s | ~0 s (uma leitura da página, com cache) |
| Silêncio inicial do MP3 seguinte | 0,25 s | 0,25 s |
| **Pausa total entre trechos** | **1,39 s** | **0,45 s** |

E, principalmente, **onde** a pausa cai. `text_for_page` antes devolvia uma
linha *visual* do PDF por `
`; como o divisor também quebra em `
`, cada
linha da página virava uma requisição própria — numa página típica, 49
trechos de ~9 palavras, com a pausa caindo no meio das frases. Hoje são ~11
trechos de frases inteiras, e a pausa só acontece onde ela soa natural:

| | Antes | Agora |
|---|---|---|
| Trechos por página | 49 | 11 |
| Palavras por trecho (média) | 9 | 25 |
| Uma pausa a cada | 8,9 s | 21,7 s |
| Silêncio por minuto de leitura | ~9,4 s | ~1,2 s |
5. O loop observa um **token de geração** (`core.generation.GenerationGuard`,
   via `self._read_gen`), não um `threading.Event` compartilhado. Qualquer
   ação do usuário (próxima/página anterior, seek, TOC) chama
   `_restart_loop()` → `_start_read_loop()`, que pega um novo token e
   dispara a nova thread **imediatamente** — sem delay de espera. A thread
   antiga confere o token antes de cada escrita de estado e antes de
   `player.play`; se não for mais a geração atual, simplesmente para, mesmo
   que estivesse bloqueada num `await` de rede do TTS no momento da troca
   (era exatamente esse caso que um `Event` reutilizado não cobria —
   `set()`+`clear()` tinha uma janela em que a thread antiga nunca via o
   `set()` e voltava a tocar junto com a nova).

### 9.2.2 Barra de tempo do audiolivro (`core/duration.py`)

O áudio nunca existe inteiro: cada trecho é sintetizado sob demanda. Não há
arquivo cuja duração se possa medir, então a linha do tempo é **estimada** a
partir da quantidade de texto, com uma constante de caracteres por segundo.

Três decisões sustentam isso:

1. **A posição na barra não depende da constante.** Ela é
   `caracteres lidos ÷ caracteres totais`; a constante aparece nos dois lados
   e se cancela. Só os rótulos de hora dependem do valor absoluto.
2. **A constante é calibrada durante a leitura.** Cada trecho informa quantos
   caracteres consumiram quanto tempo — medido pelos *timings* do próprio TTS
   (`speech_end + INTER_CHUNK_PAUSE_S`), e não pelo relógio, para que uma
   pausa do usuário no meio do trecho não entre na conta.
3. **A calibração usa mediana, não média.** Com média, uma única medição
   estranha (já observada: um trecho cujo TTS devolveu os limites de palavra
   pela metade, dando ~64 c/s em vez de ~17) empurrava o total estimado de 12 h
   para 8 h de uma vez — o rótulo oscilava horas no mesmo minuto de leitura.

A quantidade de texto por página (`PDFRenderer.page_lengths`) sai de graça da
varredura que o renderer já faz ao abrir o arquivo para detectar
cabeçalho/rodapé — não custa uma segunda passagem pelo documento.

Clicar na barra chama `BookTimeline.locate(segundos)`, que devolve
`(página, fração dentro da página)`; a fração vira índice de trecho dentro de
`build_chunks(...)` daquela página. Na prática o clique cai a **~8 segundos**
do instante pedido — a granularidade de um trecho.

Dois detalhes de interface que vieram de defeitos observados rodando o app:

- `_restart_loop` recalcula a posição na hora (`_publish_position`). Sem isso,
  depois de ±página ou ±trecho o rótulo continuava mostrando o ponto anterior
  até o novo trecho começar a tocar.
- A posição exibida **não** é calculada como `caracteres_lidos ÷ ritmo`. Ela
  é a âncora do ponto onde a leitura começou (essa sim estimada) mais o tempo
  de áudio efetivamente tocado desde então — e esse tempo vem da duração que o
  próprio TTS reporta para cada trecho, não de estimativa.

  A razão é um defeito medido na versão anterior, que usava a fórmula direta:
  quando a calibração ajusta o ritmo, **toda** a linha do tempo reescala, e a
  posição caía ~3% de uma vez — 38 segundos aos 20 minutos de livro. A
  primeira tentativa de conserto foi travar o rótulo contra retrocesso, mas
  isso só trocou o salto por um congelamento de ~40 s até a conta alcançar o
  valor travado.

  Ancorada no tempo tocado, a posição anda no ritmo do relógio e a
  recalibração afeta apenas a duração TOTAL estimada. Como efeito colateral
  ela também fica mais exata: o trecho já ouvido é contado pela duração real,
  não pela estimativa. Medido com o ritmo mudando de 17,00 para 17,23 c/s no
  meio da leitura, a posição seguiu avançando 4 s a cada 4 s, sem salto.

### 9.2.3 Decisões de interface medidas

Três mudanças de UI saíram de medição, não de gosto.

**Quanto da tela é o livro.** O app existe para ler um livro, e o livro
ocupava 15% a 22% da janela; o vazio em volta dele chegava a 36% — mais do
que a própria página. A causa: só existia o ajuste "página inteira", e uma
folha retrato num canvas deitado fica limitada pela ALTURA, sobrando tarjas
dos dois lados. `ViewerMixin._page_scale` passou a ter também o ajuste por
LARGURA (padrão), em que a página transborda para baixo e o auto-scroll
acompanha a voz:

| | antes | com ajuste por largura | + modo leitura |
|---|---|---|---|
| 1008×612 | 14,7% | 33,0% | — |
| 1300×820 | 21,2% | 45,7% | **72,7%** |
| 1920×1040 | 21,8% | 58,3% | — |

**Legibilidade das cores.** Medindo o contraste WCAG de cada par
(texto, fundo) realmente usado, **11 de 19 ficavam abaixo do mínimo**. O
cinza `#505050` sobre o painel dá 2,28:1 e era a cor de quase todos os
rótulos e botões; `"CONTROLES"`, em `#303030`, dava 1,40:1 — invisível. A
rampa de seis níveis virou três, todos acima de 4,5:1, e o vermelho da
marca deixou de ser usado em texto pequeno (3,1:1) em favor de `red_text`
(5,6:1). Hoje são **0 de 20** reprovados.

**Peso visual do rodapé.** O maior elemento da barra era o cronômetro da
sessão — 16pt, negrito, vermelho — que é a informação menos acionável da
tela, enquanto a posição no livro ficava em cinza de 9pt. Os dois trocaram
de papel: a linha do audiolivro é o elemento principal e o cronômetro
virou um rótulo discreto ao lado do auto-scroll.

Os três números acima são reproduzíveis: a razão de contraste é
determinística, e a área da página sai de `_page_scale()` com o tamanho do
canvas.

### 9.3 Busca de texto e grifo automático (`search_text`)

`PDFRenderer.search_text(n, text)` é o algoritmo mais elaborado do projeto —
localizar um trecho arbitrário de texto (uma frase gerada pelo próprio TTS,
ou o termo digitado na busca) dentro da página e devolver suas coordenadas,
mesmo quando o PDF tem hifenização, colunas ou pequenas diferenças de
normalização entre o texto extraído e o texto renderizado. Estratégia em 4
etapas, cada uma mais tolerante que a anterior:

1. **`page.search_for(text, quads=True)`** — casamento exato via PyMuPDF;
   cobre a maioria dos casos, inclusive frases que atravessam linhas.
2. **Âncora pelo início** — tenta as primeiras 5/4/3/2 palavras do trecho em
   sequência contra as palavras da página; ao achar, acumula linhas seguintes
   até cobrir o número de palavras do chunk.
3. **Âncora pelo final** — últimas 3 palavras; útil quando o início do
   trecho é genérico mas o final é único, estima quantas linhas voltar.
4. **Fallback por palavras únicas** — só ativa para chunks com ≥6 palavras
   "significativas" (>4 caracteres); usa palavras que aparecem exatamente
   uma vez na página para localizar linhas inteiras.

Essa mesma função é reutilizada em três lugares diferentes: busca de texto
do usuário (`Ctrl+F`), grifo automático de frase (`_highlight_ephemeral`) e
grifo automático de palavra (`_precompute_word_bboxes`, com uma janela de
contexto de até 2 palavras antes/depois para desambiguar palavras repetidas
na página) — nos dois últimos casos, um "cursor Y" (`_eph_y_cursor`) garante
que o destaque nunca "regride" verticalmente na página, mesmo quando a
mesma palavra aparece mais de uma vez.

### 9.4 Zoom, pan e mapeamento de coordenadas

`PageView` é um `QGraphicsView` cuja **cena tem o ponto PDF como unidade**.
Essa escolha é o que simplifica tudo o mais: grifos, palavras e retângulos
de busca já vêm do `core/` em pontos PDF e entram na cena sem conversão
nenhuma. Zoom, ajuste por largura e HiDPI viram uma única escala na
transformação da view.

- `_apply_scale()` calcula `fit` a partir do viewport: `vw/sw` no modo
  "largura" (o padrão) ou `min(vw/sw, vh/sh)` no modo "página", onde `sw`/`sh`
  incluem a margem `PAGE_MARGIN_PT` ao redor da folha. O zoom do usuário
  (1.0 a 5.0) multiplica esse valor, e o resultado vai para
  `setTransform(QTransform.fromScale(...))`.
- **A imagem é renderizada na resolução que a tela precisa**, não num DPI
  fixo: `renderer.render_raw(n, scale)` rasteriza exatamente a `zoom × DPI`
  corrente. É por isso que o texto fica nítido em qualquer ampliação, em vez
  de uma imagem de 100 DPI esticada. Essa é a diferença em relação à versão
  anterior, em que a página saía borrada em livros de formato pequeno — uma
  folha de 252x331 pt rendia poucos pixels e era ampliada para preencher a
  janela.
- O render roda **em thread** e a imagem nova substitui a anterior quando
  fica pronta. Enquanto isso a imagem antiga continua na tela, apenas um
  pouco mais suave — nunca aparece um quadro em branco.
- `MAX_RENDER_PIXELS` (24 MP) limita a rasterização no zoom máximo; acima
  disso a imagem volta a ser ampliada, já em resolução alta o bastante para
  a diferença não aparecer. O teto é em **pixels**, não em DPI, porque é
  pixel que ocupa RAM e o mesmo DPI rende tamanhos bem diferentes conforme o
  formato do livro.
- Pan e rolagem são as barras de rolagem do próprio Qt — não há código
  Python no caminho.
- Roda do mouse: `Ctrl`+roda dá zoom; roda sozinha rola a página, ou passa
  de página quando não há o que rolar. A distinção usa
  `Qt.KeyboardModifier.ControlModifier`, não mais máscara de bit crua.
- O caminho inverso (pixel da tela → ponto PDF), usado pelo clique de
  dicionário e pela seleção manual de grifo, é `mapToScene()` do próprio Qt:
  como a cena já está em pontos PDF, não há fórmula de escala para manter
  sincronizada em dois lugares.

### 9.5 Grifos manuais vs. automáticos

- **Automático (efêmero)**: gerado durante a leitura TTS (frase/palavra
  atual), vive só em memória (`self._ephemeral_highlights`), nunca é
  persistido, cor `C["info"]` (ciano).
- **Manual (permanente)**: usuário ativa "✏ Selecionar", arrasta um
  retângulo no canvas (`HighlightsMixin._on_sel_*`), que é convertido para
  coordenadas PDF e salvo via `data/highlights.py`. Clique direito sobre um
  grifo existente remove-o (busca do mais recente para o mais antigo, com
  margem de 2pt). Cor escolhida em `RightPanelMixin` dentre
  `config.HIGHLIGHT_COLORS`.
- **Exportação** (`_export_highlights`): para cada grifo salvo, reabre a
  página via `page.get_text("text", clip=rect)` para recuperar o texto
  exato sob o retângulo e gera um `.md` com blockquotes agrupados por
  página.

### 9.6 Dicionário interativo

`_on_canvas_press` → `_on_pan_end` distingue clique de arrasto por distância
(`dx <= 5 and dy <= 5`) → `DictPopupMixin._on_word_click` converte
coordenadas e chama `PDFRenderer.word_at` → busca em thread separada
(`_fetch_and_show` → `core.dictionary.lookup(word, self._detected_lang)`) →
popup `Toplevel` sem borda de janela (`overrideredirect(True)`), com
conteúdo rolável quando excede 70% da altura da tela, auto-posicionado perto
do clique (ajustando se sairia da tela) e fechado por clique fora
(`<FocusOut>`), `Esc`, ou pelo botão "Fechar".

### 9.7 Modo Foco

Bloqueia trocar de livro (`_load_book`) e fechar o app (`closeEvent`)
enquanto `self._focus_active` é `True`. `FocusMixin._focus_start(minutes)`
grava `_focus_end_ts = time.time() + minutes*60` e liga um `QTimer` de 1 s
(`_focus_timer`) cujo `timeout` chama `_focus_tick`, que atualiza o label de
contagem regressiva até zerar (`_focus_end_naturally`) ou ser cancelado
manualmente (`_focus_cancel`, com confirmação). O tique para sozinho se a
janela estiver encerrando (`self._alive`) ou o modo já tiver saído.

## 10. Concorrência

O projeto usa três mecanismos concorrentes coexistindo sobre uma única thread
de interface:

| Mecanismo | Onde | Por quê |
|---|---|---|
| `threading.Thread(daemon=True)` | Abertura de PDF, renderização de página, prefetch, busca de dicionário, busca de texto em todas as páginas | Operações de I/O bloqueante (disco, rede) que não podem travar a UI |
| `asyncio` dentro de uma thread dedicada | `_read_loop` (`asyncio.run(...)` numa thread própria) | `edge-tts` é uma API assíncrona nativa; permite pré-gerar o próximo áudio (`asyncio.create_task`) enquanto o atual toca |
| **Sinais Qt** (`sig_*` em `App`) | Toda vez que uma thread de fundo precisa chegar à interface | Widgets Qt pertencem à thread da UI. A thread de fundo só emite o sinal; o laço de eventos entrega o slot já na thread certa, por conexão enfileirada |

Os sinais declarados em `App` são a **única** porta de entrada das threads
para a interface: `sig_show_page`, `sig_follow`, `sig_status`,
`sig_book_opened`, `sig_book_failed`, `sig_dict`, `sig_lib_changed` e
`sig_search_done`. Na versão em CustomTkinter esse papel era de
`self.after(0, callback)`; a troca eliminou a classe de bug em que um
callback agendado rodava depois de o widget já ter sido destruído.

Guardas explícitos contra corrida (resultado da auditoria de concorrência):

- **`core.generation.GenerationGuard`** (`self._read_gen`) — cada execução
  do `_read_loop` recebe um token ao iniciar (`_start_read_loop`) e confere
  esse token antes de escrever `current_page`/`current_chunk_idx` e antes de
  `player.play`. Substitui um `threading.Event` compartilhado, que tinha uma
  janela de corrida: se a thread antiga estivesse bloqueada num `await` de
  rede do TTS no momento do `clear()`, ela nunca via o `set()` e voltava a
  tocar junto com a nova (vozes sobrepostas). Testado isoladamente em
  `tests/test_generation.py`, sem depender da camada gráfica.
- **`core.pdf_renderer.PDFRenderer._lock`** (`threading.RLock`) — PyMuPDF não
  é thread-safe, mas o renderer é acessado pela UI, pelo prefetch, pela
  busca em todas as páginas e pelo loop de leitura ao mesmo tempo. Protege
  todo acesso a `_doc`/`_cache`; testado com 8 threads concorrentes em
  `tests/test_pdf_renderer.py::test_concurrent_access_does_not_raise`.
- **`core.dictionary._cache_lock`** — o cache de definições é alterado por
  uma thread por clique de palavra; protegido por `threading.Lock` e
  limitado a 500 entradas (política LRU) para não crescer sem limite numa
  sessão longa.
- **Descarte de página obsoleta** — ao virar páginas rápido, uma renderização
  lenta podia terminar depois e desenhar a imagem errada por cima da página
  atual. `_show_page(n)` roda na thread da UI e começa conferindo
  `n != self.current_page`, devolvendo sem desenhar se a leitura já passou
  adiante. A abertura de livro usa a mesma ideia com `_open_token`: um
  documento que termina de abrir depois de o usuário ter escolhido outro é
  fechado em vez de exibido.
- `self._state_lock` (`threading.Lock`) protege `current_chunk_idx`, lido
  tanto pela UI (para salvar posição) quanto escrito pelo `_read_loop`.
- `self._alive` (bool) é setado para `False` em `closeEvent()` **antes** de
  qualquer outra coisa — toda thread de fundo checa essa flag antes de
  emitir um sinal, para que nada chegue à interface durante o encerramento.
- `data.highlights`: grifos são identificados por `id` (uuid4), não pelo
  índice na lista — apagar pelo índice dependia da ordem da lista continuar
  igual entre desenhar e apagar.

`_highlight_ephemeral` e `_precompute_word_bboxes` são chamadas direto da
thread de background do `_read_loop` — nenhuma das duas toca em widget: só
calculam dados ou escrevem numa lista Python simples
(`_ephemeral_highlights`) e avisam a interface emitindo `sig_follow`.

## 11. Configuração (`config.py`)

Única fonte de verdade para tudo que normalmente seria hardcoded espalhado
pela UI:

- `C` — paleta de cores (dark theme fixo).
- `FONTS` — tipografia (Georgia para leitura, Courier para labels/mono).
- `VOICES` — nome de exibição → voz `edge-tts` (`pt-BR-AntonioNeural`, etc.).
- `SPEEDS` — label → percentual relativo (`-50` a `+100`).
- `HIGHLIGHT_COLORS` — cores disponíveis para grifo manual.
- `PDF_RENDER_DPI` — DPI de referência da rasterização (100). A página é
  renderizada na escala que a tela pede (ver §9.4); este valor é o ponto de
  partida dessa conta, não um teto.
- `MAX_RENDER_PIXELS` — teto de pixels de uma página renderizada (24 MP),
  que protege a memória no zoom máximo.
- `PAGE_MARGIN_PT` — margem, em pontos PDF, ao redor da folha na área de
  leitura.
- `UI_FONT_FAMILIES` / `MONO_FONT_FAMILIES` — listas de fallback de fonte da
  interface; o Qt usa a primeira que existir na máquina.
- Paths (`LIBRARY_FILE`, `HISTORY_FILE`, `HIGHLIGHTS_FILE`, `PREFS_FILE`,
  `GEOMETRY_FILE`, `TEMP_DIR`) — resolvidos por `_pick_base_dir()`.

**`_pick_base_dir()`** merece destaque: por padrão os JSONs de estado ficam
ao lado do executável/script (`_FROZEN_BASE`). Se essa pasta não for
gravável — típico de um `.exe` instalado em `C:\Program Files\` sem
permissão de usuário comum — a função testa a escrita (`touch`/`unlink`) e,
se falhar, cai para `%APPDATA%\Lector` (Windows) ou
`~/.local/share/Lector` (Linux/Mac), para nunca perder biblioteca/histórico/
grifos silenciosamente.

> **Atenção ao renomear:** `_APP_NAME` ainda vale `"Lector"`, nome anterior
> do produto. O valor é deliberado — ele define o caminho da pasta de dados,
> e trocá-lo faria qualquer instalação existente perder biblioteca, grifos e
> histórico ao não encontrar mais os JSONs. Mudar isso exige migrar os
> arquivos da pasta antiga para a nova, não apenas editar a constante.

Todo token novo de cor/fonte/voz deve ser adicionado **aqui**, nunca
hardcoded num arquivo de `ui/` — é a regra de ouro repetida tanto no
`README.md` quanto no `ADICIONAR_FUNCIONALIDADE.md`.

## 12. Tratamento de erros e resiliência

Padrão consistente em todo o projeto — falhas de I/O externo (disco, rede,
parsing) nunca derrubam o processo nem falham silenciosamente:

| Camada | Falha possível | Tratamento |
|---|---|---|
| `PDFRenderer.__init__` | Arquivo corrompido, senha, sem páginas, caminho inválido | `PDFOpenError` com mensagem amigável → `messagebox.showerror` na UI |
| `core.dictionary.lookup` | Timeout/erro de conexão em qualquer backend | `DictionaryNetworkError` interna → agregada em `{"_network_error": True}` se **todos** os backends tentados falharam por rede |
| `core.tts.speak` | Sem internet, voz indisponível, timeout | Loga e retorna `(b"", [])` — chamador trata como "pular trecho" |
| `data/_jsonio.load_json` | JSON corrompido/inválido | Faz backup (`.corrupted`) e retorna o valor default — nunca lança |
| `data/_jsonio.save_json` | Falha de escrita em disco | Escrita atômica (tmp + rename); em falha, loga erro e remove o tmp órfão |
| `ui/sidebar._open_book_bg` | Qualquer exceção ao abrir PDF | Sempre volta para a UI thread com uma mensagem de erro; nunca deixa `current_path` apontando para um livro que falhou |

## 13. Testes

```
tests/
├── conftest.py           # fixtures: PDF de 3 páginas gerado em memória
│                          # via pymupdf (sample_pdf_path), PDF corrompido
│                          # (corrupted_pdf_path) — não depende de binário
│                          # versionado no repo
├── test_pdf_renderer.py  # abertura válida/corrompida/inexistente, extração
│                          # de texto (incl. remoção de cabeçalho/rodapé
│                          # repetido), search_text nas 4 etapas (frase
│                          # completa, âncora por início/fim, fallback por
│                          # palavras únicas) + sem match, word_at,
│                          # text_in_rect, cache LRU, TOC, acesso concorrente
│                          # de 8 threads
├── test_tts.py           # speech_end (onde a fala acaba dentro do MP3) e
│                          # a exigência de boundary="WordBoundary"
├── test_duration.py      # BookTimeline: posição/duração estimada do livro,
│                          # calibração por mediana e casos degenerados
├── test_word_highlight.py # casamento das palavras faladas com as da página
├── test_text.py          # split_sentences + build_chunks: abreviações PT/EN/ES, decimais,
│                          # reticências como pausa, texto vazio, quebras de
│                          # linha
├── test_generation.py    # GenerationGuard — token nunca "revive" depois
│                          # de uma nova geração, mesmo liberado tarde
├── test_player.py        # offset de posição não dobra após pause/unpause
│                          # (pygame.mixer dublado — não depende de áudio
│                          # real nem do binário do pygame)
├── test_highlights.py    # add/duplicata, apagar por id (com lista
│                          # reordenada), clear_page, clear_book, migração
│                          # de highlights.json antigo sem "id",
│                          # persistência após cada alteração
├── test_library.py       # progresso por livro, total de páginas,
│                          # lido/não lido, persistência
├── test_prefs.py         # preferências, defaults, compatibilidade com
│                          # chaves antigas desconhecidas, persistência
├── test_dictionary.py    # _clean_word, _normalize_slug, cache positivo
│                          # (sem TTL) vs. negativo (com TTL), distinção
│                          # erro-de-rede vs. não-encontrado, parsing do
│                          # Free Dictionary API, limite de tamanho do
│                          # cache, lookups concorrentes
└── test_jsonio.py        # roundtrip save/load, atomicidade (sem .tmp
                           # órfão), backup de arquivo corrompido
```

Cobertura é deliberadamente focada em `core/` e `data/` — os módulos sem
dependência da camada gráfica e com a lógica mais arriscada (`search_text` tem 4
estratégias heurísticas; o cache de dicionário tem semântica de TTL
assimétrica; vários módulos são acessados de múltiplas threads). `ui/` não
tem testes automatizados — verificação é manual, seguindo o checklist do
[`docs/historico/implementation_plan.md`](docs/historico/implementation_plan.md#verificação).

```bash
pytest                           # roda tudo
pytest -q                         # saída enxuta
pytest --cov=core --cov=data -q   # com resumo de cobertura (usada no CI)
ruff check .                      # lint (E, F, I, B, UP — ver pyproject.toml)
```

`pytest-cov` (em `requirements-dev.txt`) mostra o resumo de cobertura por
arquivo no log; não há um mínimo exigido ainda.

## 14. CI/CD

`.github/workflows/ci.yml` roda em `windows-latest` (a plataforma alvo
principal) a cada push/PR em `main`: instala `requirements.txt` +
`requirements-dev.txt`, roda `ruff check .` e
`pytest --cov=core --cov=data -q`. Não há deploy automatizado — o `.exe` é
gerado manualmente via PyInstaller quando necessário.

## 15. Build e distribuição (PyInstaller)

```bash
pip install pyinstaller
pyinstaller main.spec
```

Gera `dist/main.exe` (single-file, sem console — `console=False`). Duas
armadilhas resolvidas no `main.spec`:

- `langdetect` carrega seus perfis de idioma como *data files* via
  `pkgutil`, que a análise estática do PyInstaller não detecta sozinha —
  sem `collect_data_files("langdetect")` a detecção de idioma falha
  **silenciosamente** só no `.exe` (funciona normalmente com
  `python main.py`).
- `collect_submodules("bs4")` garante que os parsers do BeautifulSoup sejam
  empacotados.

`dist/` e `build/` são artefatos gerados — cobertos pelo `.gitignore`,
nunca devem ser commitados.

## 16. Atalhos de teclado

| Atalho | Ação | Implementado em |
|---|---|---|
| `Espaço` | Play/pause | `ControlsMixin._toggle_play` |
| `←` / `→` | Frase anterior/próxima | `ControlsMixin._prev_chunk` / `_next_chunk` |
| `Ctrl` + `←` / `→` | Página anterior/próxima | `ControlsMixin._prev_page` / `_next_page` |
| `Ctrl+F` | Buscar no texto | `ViewerMixin._open_search` |
| `Ctrl+O` | Abrir PDF | `SidebarMixin._open_file` |
| `+` / `-` | Zoom in/out | `ViewerMixin._zoom_in` / `_zoom_out` |
| `Ctrl+0` | Resetar zoom | `ViewerMixin._zoom_reset` |
| `Ctrl+Shift+F` | Modo Foco | `FocusMixin._open_focus_dialog` |
| `Esc` | Fecha popup/busca/diálogo aberto | `App._on_escape` + binds locais de cada `Toplevel` |
| `Ctrl` + roda | Zoom (roda sozinha: pan/página) | `ViewerMixin._on_mousewheel` |

## 17. Limitações conhecidas e melhorias futuras

- **Sem testes automatizados para `ui/`** — qualquer regressão de
  comportamento visual/interação só é pega manualmente.
- **Cache de dicionário não persiste entre execuções** — reinicia a cada
  abertura do app (é só em memória, protegido por lock e limitado a 500
  entradas — ver [§10](#10-concorrência) — mas ainda só em memória;
  persistir em disco é uma proposta aberta, ver
  `docs/propostas/04-cache-dicionario-em-disco.md`).
- **`search_text` é heurístico** — em PDFs com layout muito irregular
  (colunas complexas, tabelas, texto rotacionado), o grifo automático pode
  falhar em localizar a frase exata (o loop de leitura continua tocando o
  áudio normalmente; só o destaque visual pode ficar impreciso). Uma
  alternativa sem busca textual está proposta em
  `docs/propostas/01-grifo-sincronizado-sem-busca-textual.md`.
- **Biblioteca identifica livros pelo caminho do arquivo** — mover/renomear
  o PDF perde progresso e grifos salvos. Alternativa (identificar por hash
  do conteúdo) proposta em `docs/propostas/02-chave-biblioteca-por-hash.md`.
- **Sem pré-geração de áudio multi-trecho nem retry em falha de TTS** — já
  pré-gera 1 trecho adiante (ver [§9.2](#92-loop-de-leitura-controlsmixin_read_loop-assíncrono));
  ampliar isso e adicionar retry está proposto em
  `docs/propostas/03-pre-geracao-de-audio.md`.
- **Um único processo, um único documento aberto por vez** — não há suporte
  a múltiplas janelas/abas.
- **`.venv/`, `build/`, `dist/`, `__pycache__/` presentes no diretório de
  trabalho local** — devem permanecer fora do controle de versão (já
  cobertos pelo `.gitignore`).
- **Scraping de dicio.com.br** é o backend PT-BR primário — sujeito a
  quebrar se a estrutura HTML do site mudar (não há teste de integração
  contra o site real, só parsing de HTML fixado como fixture).

## 18. Glossário

| Termo | Significado no contexto do projeto |
|---|---|
| **Chunk** | Unidade de leitura do TTS: uma ou mais frases inteiras do mesmo parágrafo, agrupadas até ~240 caracteres por `core.text.build_chunks`. Nunca atravessa parágrafo. |
| **Grifo efêmero** | Destaque visual temporário (frase/palavra sendo lida), nunca persistido. |
| **Grifo manual** | Destaque persistente, criado pelo usuário via seleção no canvas, salvo em `highlights.json`. |
| **Word-timing / word-boundary** | Evento do `edge-tts` que informa o instante (em segundos) em que cada palavra começa/termina a ser falada — base do destaque palavra-por-palavra. |
| **Base dir** | Pasta onde os JSONs de estado do usuário são gravados — ao lado do executável por padrão, com fallback para `%APPDATA%/Lector`. |
| **Pontos PDF** | Unidade de coordenadas nativa do PDF (72 pontos = 1 polegada), independente da resolução (DPI) de rasterização usada para exibir a página. |
