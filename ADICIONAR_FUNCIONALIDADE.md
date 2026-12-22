# Como adicionar funcionalidades

## Estrutura

```
├── main.py                 ← só inicializa (QApplication + App)
├── config.py               ← cores, fontes, vozes, velocidades, caminhos
├── core/                   ← lógica sem interface (testável sem UI)
│   ├── pdf_renderer.py     ← abre PDF, renderiza páginas, extrai/busca texto
│   ├── text.py             ← build_chunks() — frases do PDF agrupadas nos trechos do TTS
│   ├── tts.py              ← gera áudio e word-timings via edge-tts
│   ├── duration.py         ← BookTimeline — duração estimada e posição no livro
│   ├── word_sync.py        ← casamento visual palavra a palavra
│   ├── player.py           ← controla pygame (play/pause/posição)
│   ├── dictionary.py       ← busca de definições (dicio.com.br, Wiktionary, Free Dictionary)
│   ├── translator.py       ← tradução online (Google Translate + fallback MyMemory)
│   ├── book_key.py         ← chave SHA-256 do PDF com cache local
│   ├── firebase_sync.py    ← cliente REST Firebase Auth e Realtime Database
│   └── generation.py       ← GenerationGuard — cancela trabalho obsoleto entre threads
├── data/                   ← persistência em JSON (sem interface)
│   ├── _jsonio.py          ← escrita atômica + backup de JSON corrompido
│   ├── library.py          ← biblioteca de livros (progresso, total de páginas, lido/não lido)
│   ├── highlights.py       ← grifos por livro/página (identificados por id)
│   ├── prefs.py            ← preferências persistidas (voz, velocidade, volume, zoom, etc.)
│   ├── history.py          ← histórico de sessões de leitura
│   └── sync.py             ← sessão e integração de sincronização Firebase
└── ui/                     ← interface (PySide6/Qt)
    ├── app.py              ← janela principal (QMainWindow) — monta os
    │                          widgets, liga os sinais, estado compartilhado
    │   ── widgets / popovers: uma região da tela cada ──
    ├── page_view.py        ← a página (QGraphicsView), zoom/pan, temas, destaques
    ├── library_view.py     ← biblioteca em grade com capas em cache (Ctrl+B)
    ├── topbar.py           ← barra superior (contexto, página, ferramentas, menu ⋯)
    ├── transport.py        ← barra inferior (play/pause, timeline, voz/vel./volume)
    ├── appearance_popup.py ← popover Aa (tema, ajuste, zoom, cor do grifo de leitura)
    ├── highlights_popup.py ← popover de grifos manuais (cor, busca, filtro, exportar)
    ├── collapsible.py      ← recolher/revelar dock superior
    ├── search.py           ← barra de busca (widget) + busca no livro (mixin)
    │   ── mixins: um comportamento cada ──
    ├── reading.py          ← loop de leitura TTS, destaque por palavra
    ├── highlights_mixin.py ← criar/apagar/exportar grifos, grifo efêmero
    ├── dict_popup.py       ← popup de definição e tradução de palavra/trecho
    ├── toc_window.py       ← popup de sumário (TOC)
    ├── focus_dialog.py     ← modo foco (temporizador)
    ├── sync_mixin.py       ← login (Ctrl+L) e sincronização de progresso
    │   ── apoio ──
    ├── theme.py            ← paleta, fonte e QSS da aplicação
    ├── icons.py            ← ícones vetoriais SVG
    └── widgets.py          ← componentes reutilizáveis (ClickSlider,
                              ElidedLabel, MenuButton, CollapsibleSection)
```

A camada `ui/` mistura duas coisas de propósito, e saber qual é qual poupa
tempo: **região da tela é widget** (classe própria, conversa por sinal, não
conhece a `App`); **comportamento é mixin** da `App` (usa `self.renderer`,
`self.view`, `self.player`, e por isso só funciona dentro dela).

Lógica que não depende da interface fica em `core/`/`data/` — é o que os
testes em `tests/` exercitam sem precisar abrir a UI.

## Regra de ouro

| Quero mudar...                        | Edito...                  |
|----------------------------------------|----------------------------|
| Cores / fontes / tamanho               | `config.py`               |
| Legibilidade de uma cor de texto       | `config.py` → rampa de texto |
| Vozes disponíveis                      | `config.py` → `VOICES`    |
| Velocidades disponíveis                | `config.py` → `SPEEDS`    |
| Como o PDF é aberto/renderizado/buscado| `core/pdf_renderer.py`    |
| Como o texto é dividido em trechos     | `core/text.py`            |
| Motor de TTS                           | `core/tts.py`             |
| Duração estimada do livro / barra de tempo | `core/duration.py`     |
| Controle de áudio (play/pause/posição) | `core/player.py`          |
| Busca de definição de palavra          | `core/dictionary.py`      |
| Tradução online de palavra/trecho      | `core/translator.py`      |
| Sincronização Firebase / chave SHA-256 | `core/firebase_sync.py`, `core/book_key.py`, `data/sync.py`, `ui/sync_mixin.py` |
| O que salva por livro (progresso etc.) | `data/library.py`         |
| Grifos salvos                          | `data/highlights.py`      |
| Preferências do usuário                | `data/prefs.py`           |
| Histórico de sessões                   | `data/history.py`         |
| Biblioteca em grade / capas            | `ui/library_view.py`      |
| Página, zoom, pan, temas, destaques    | `ui/page_view.py`         |
| Barra superior (título, página, ações) | `ui/topbar.py`            |
| Transporte e barra de tempo            | `ui/transport.py`         |
| Popover de aparência (`Aa`)            | `ui/appearance_popup.py`  |
| Popover de grifos manuais              | `ui/highlights_popup.py`  |
| Loop de leitura / destaque por palavra | `ui/reading.py`           |
| Busca no documento                     | `ui/search.py`            |
| Criar/apagar/exportar grifo            | `ui/highlights_mixin.py`  |
| Cores, fonte e QSS da interface        | `ui/theme.py`             |
| Atalhos de teclado / estado global     | `ui/app.py`               |

## Exemplos práticos

### Adicionar um novo campo persistido por livro
1. Em `data/library.py`, criar uma função `save_algo(path, valor)` que lê
   `_load()`, escreve a chave e chama `_save(d)` — siga o padrão de
   `save_total`/`mark_finished`.
2. Usar essa função em `ui/library_view.py`, `ui/app.py` ou `ui/reading.py`,
   onde o evento que deve disparar a mudança acontece.

### Adicionar busca no texto
`core/pdf_renderer.py` já expõe `search_text(page, texto)` (4 estratégias
heurísticas — ver docstring do método) e `text_in_rect(page, x0, y0, x1, y1)`
para extrair o texto sob um grifo. A UI nunca deve acessar `PDFRenderer._doc`
diretamente — adicione um método público no renderer em vez disso.

### Trocar resolução do PDF
A página é rasterizada na escala que a tela pede (`zoom × DPI`), não num DPI
fixo — então não há um botão único de "qualidade". Em `config.py`:

- `PDF_RENDER_DPI` é o DPI de referência dessa conta.
- `MAX_RENDER_PIXELS` é o teto de pixels de uma página no zoom máximo; é ele
  que limita o consumo de memória. Subir melhora a nitidez no zoom alto e
  custa RAM.

### Adicionar nova voz
Em `config.py`, adicionar no dicionário `VOICES`:
```python
"Nova Voz (PT-BR)": "pt-BR-NomeNeural",
```
O seletor em `ui/transport.py` se atualiza automaticamente. O rótulo
segue sempre `Nome (IDIOMA-PAÍS)`, porque o país é o que distingue vozes do
mesmo idioma (ES-ES é espanhol da Espanha, ES-MX é o mexicano).

Para ver os identificadores disponíveis:
```bash
python -c "import asyncio, edge_tts; [print(v['ShortName'], v['Locale'], v['Gender']) for v in asyncio.run(edge_tts.list_voices())]"
```

### Adicionar uma configuração de aparência
Use `ui/appearance_popup.py` para opções visuais ligadas à página (tema,
ajuste, zoom, cor do grifo de leitura) e persista a chave em `data/prefs.py`.
Para manter o leitor limpo mesmo na janela mínima (`1000×640`), prefira
popovers ancorados na barra superior em vez de painéis fixos laterais.

### Escolher a cor de um texto novo
A rampa em `config.py` (`text`, `text_soft`, `text_dim`) já é garantida
legível sobre os fundos do app. Não invente um cinza: os três cobrem a
hierarquia inteira, e qualquer tom mais escuro cai abaixo do mínimo de
contraste. Para vermelho em texto pequeno use `red_text`, não `red`.

### Adicionar nova velocidade
Em `config.py`, adicionar no dicionário `SPEEDS`:
```python
"3×": 200,
```
O seletor em `ui/transport.py` se atualiza automaticamente.

### Mudar como o texto é dividido em trechos para o TTS
Edite `core/text.py` (não `ui/reading.py` — as funções são compartilhadas
entre o loop de leitura e a navegação por trecho, e têm testes dedicados em
`tests/test_text.py`):

- `split_sentences()` — separa frases, ignorando abreviações, decimais e
  reticências.
- `build_chunks()` — agrupa essas frases nos trechos que vão ao TTS.
  `TARGET_CHUNK_CHARS` controla o tamanho alvo: **cada trecho é uma
  requisição ao edge-tts e custa uma pausa de ~0,45 s**, então trechos
  menores deixam a leitura mais picotada; trechos maiores demoram mais para
  gerar e tornam os botões `◂`/`▸` mais grossos.

Onde o texto é quebrado em parágrafos é outro arquivo:
`PDFRenderer.text_for_page()` em `core/pdf_renderer.py`.
