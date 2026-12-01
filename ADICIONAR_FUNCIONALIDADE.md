# Como adicionar funcionalidades

## Estrutura

```
ler_comigo/
├── main.py                 ← só inicializa (QApplication + App)
├── config.py                ← cores, fontes, vozes, velocidades, caminhos
├── core/                    ← lógica sem interface (testável sem UI)
│   ├── pdf_renderer.py      ← abre PDF, renderiza páginas, extrai/busca texto
│   ├── text.py              ← build_chunks() — frases do PDF agrupadas nos trechos do TTS
│   ├── tts.py                ← gera áudio via edge-tts
│   ├── duration.py           ← BookTimeline — duração estimada e posição no livro
│   ├── player.py             ← controla pygame (play/pause/posição)
│   ├── dictionary.py         ← busca de definições (dicio.com.br, Wiktionary, Free Dictionary)
│   └── generation.py         ← GenerationGuard — cancela trabalho obsoleto entre threads
├── data/                    ← persistência em JSON (sem interface)
│   ├── _jsonio.py            ← escrita atômica + backup de JSON corrompido
│   ├── library.py            ← biblioteca de livros (progresso, total de páginas, lido/não lido)
│   ├── highlights.py         ← grifos por livro/página (identificados por id)
│   ├── prefs.py              ← preferências persistidas (voz, velocidade, volume, zoom, etc.)
│   └── history.py            ← histórico de sessões de leitura
└── ui/                      ← interface (PySide6/Qt)
    ├── app.py                 ← janela principal (QMainWindow) — monta os
    │                            widgets, liga os sinais, estado compartilhado
    │   ── widgets: uma região da tela cada ──
    ├── page_view.py           ← a página (QGraphicsView), zoom/pan, destaques
    ├── sidebar.py             ← biblioteca de livros, abrir/remover PDF
    ├── topbar.py              ← título, zoom, página, modo leitura
    ├── transport.py           ← play/pause/±página/±trecho, barra de tempo
    ├── right_panel.py         ← voz, velocidade, volume, cor de grifo
    ├── collapsible.py         ← recolher/revelar as colunas laterais
    ├── search.py              ← barra de busca (widget) + busca no livro (mixin)
    │   ── mixins: um comportamento cada ──
    ├── reading.py             ← loop de leitura TTS, destaque por palavra
    ├── highlights_mixin.py    ← criar/apagar/exportar grifos, grifo efêmero
    ├── dict_popup.py          ← popup de definição de palavra
    ├── toc_window.py          ← janela de sumário
    ├── focus_dialog.py        ← modo foco (temporizador)
    │   ── apoio ──
    ├── theme.py               ← paleta, fonte e QSS da aplicação
    ├── icons.py               ← ícones desenhados em código
    └── widgets.py             ← componentes reutilizáveis (ClickSlider,
                                 ElidedLabel, MenuButton, CollapsibleSection)
```

A camada `ui/` mistura duas coisas de propósito, e saber qual é qual poupa
tempo: **região da tela é widget** (classe própria, conversa por sinal, não
conhece a `App`); **comportamento é mixin** da `App` (usa `self.renderer`,
`self.view`, `self.player`, e por isso só funciona dentro dela).

Lógica que não depende da interface fica em `core/`/`data/` — é o que os
testes em `tests/` exercitam sem precisar abrir a UI. Foi essa regra que
permitiu trocar a camada gráfica inteira de CustomTkinter para Qt sem tocar
nos testes.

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
| O que salva por livro (progresso etc.) | `data/library.py`         |
| Grifos salvos                          | `data/highlights.py`      |
| Preferências do usuário                | `data/prefs.py`           |
| Histórico de sessões                   | `data/history.py`         |
| Biblioteca / abrir PDF                 | `ui/sidebar.py`           |
| Página, zoom, pan, camadas de destaque | `ui/page_view.py`         |
| Barra superior (título, zoom, página)  | `ui/topbar.py`            |
| Transporte e barra de tempo            | `ui/transport.py`         |
| Loop de leitura / destaque por palavra | `ui/reading.py`           |
| Busca no documento                     | `ui/search.py`            |
| Painel de voz/velocidade/volume/cor    | `ui/right_panel.py`       |
| Criar/apagar/exportar grifo            | `ui/highlights_mixin.py`  |
| Cores, fonte e QSS da interface        | `ui/theme.py`             |
| Atalhos de teclado / estado global     | `ui/app.py`               |

## Exemplos práticos

### Adicionar um novo campo persistido por livro
1. Em `data/library.py`, criar uma função `save_algo(path, valor)` que lê
   `_load()`, escreve a chave e chama `_save(d)` — siga o padrão de
   `save_total`/`mark_finished`.
2. Usar essa função em `ui/sidebar.py` ou `ui/reading.py`, onde o evento
   que deve disparar a mudança acontece.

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
O dropdown em `ui/right_panel.py` se atualiza automaticamente. O rótulo
segue sempre `Nome (IDIOMA-PAÍS)`, porque o país é o que distingue vozes do
mesmo idioma (ES-ES é espanhol da Espanha, ES-MX é o mexicano).

Para ver os identificadores disponíveis:
```bash
python -c "import asyncio, edge_tts; [print(v['ShortName'], v['Locale'], v['Gender']) for v in asyncio.run(edge_tts.list_voices())]"
```

### Adicionar uma seção ao painel direito
Use `CollapsibleSection` de `ui/widgets.py` em `ui/right_panel.py`, seguindo
o helper `section()` que já existe lá:
```python
sec = CollapsibleSection("Minha seção", open_=False)
sec.toggled_open.connect(self.section_toggled)
lay.addWidget(sec)
sec.body_layout.addWidget(QPushButton("Ação", clicked=...))
```
O estado aberto/recolhido de cada seção é persistido em `data/prefs.py` sob
a chave `panel_sections`, por título — por isso o sinal `toggled_open`
carrega o título da seção.
Só voz, velocidade e volume ficam sempre visíveis — são os únicos que se
ajustam durante a leitura. O resto começa recolhido para o painel caber
na janela mínima (900×600) sem rolagem.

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
O grid de botões em `ui/right_panel.py` se atualiza automaticamente.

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
`PDFRenderer.text_for_page()` em `core/pdf_renderer.py` — ver
§9.2.1 da documentação técnica.
