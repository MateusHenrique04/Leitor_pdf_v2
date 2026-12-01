# 01 — Visão Geral e Arquitetura

## O que é o Ler Comigo?

**Ler Comigo** é um aplicativo desktop (Windows/Linux/Mac) escrito em Python que combina:

- **Leitor de PDF** com renderização de alta qualidade
- **Narração TTS** (Text-to-Speech) sincronizada palavra a palavra
- **Dicionário interativo** ativado por clique em qualquer palavra
- **Grifos persistentes** manuais e automáticos
- **Biblioteca de livros** com progresso salvo entre sessões
- **Modo Foco** para leitura sem distrações
- **Exportação** de executável standalone `.exe`

> É uma aplicação de **processo único**, sem backend nem banco de dados. Todo o estado fica em arquivos JSON ao lado do executável.

---

## Stack de Tecnologias

| Camada | Biblioteca | Para que serve |
|---|---|---|
| **Interface (UI)** | `PySide6` (Qt6) | Janela, widgets, canvas de renderização, sinais e slots |
| **Renderização de PDF** | `pymupdf` (também chamado `fitz`) | Abrir PDF, rasterizar páginas, extrair texto, buscar trechos, TOC |
| **Imagem** | `pillow` (PIL) | Composição de grifos sobre a imagem da página |
| **TTS (voz)** | `edge-tts` | Síntese de voz via serviço Microsoft Edge (streaming + word-boundaries) |
| **Áudio** | `pygame.mixer.music` | Reprodução dos bytes MP3 gerados pelo TTS |
| **Dicionário** | `requests` + `beautifulsoup4` | Scraping de dicio.com.br, chamadas REST a Wiktionary e Free Dictionary |
| **Detecção de idioma** | `langdetect` | Detecta pt/en/es para escolher o backend de dicionário correto |
| **Empacotamento** | `pyinstaller` | Gera `dist/LerComigo.exe` |
| **Dev** | `pytest`, `ruff` | Testes automatizados e lint |

---

## Arquitetura em Camadas

O projeto segue uma separação estrita de responsabilidades:

```
ui/    → pode importar core/ e data/
core/  → não importa ui/ nem data/ (lógica pura, testável sem Qt)
data/  → não importa ui/ nem core/ (só config.py)
config.py → não importa nada do projeto (raiz da árvore)
```

### Diagrama

```
┌──────────────────────────────────────────────────────────────┐
│  ui/  — Interface Qt (orquestra, nunca guarda regra)         │
│  App (ReadingMixin, HighlightsMixin, SearchMixin,            │
│       DictPopupMixin, TocMixin, FocusMixin, QMainWindow)     │
│  + widgets: Sidebar, TopBar, PageView, TransportBar,         │
│             RightPanel, SearchBar                            │
└──────────────────────┬───────────────────────────────────────┘
                       │ importa
          ┌────────────┴──────────────┐
          ▼                           ▼
┌──────────────────┐       ┌──────────────────────┐
│  core/           │       │  data/               │
│  (sem estado UI) │       │  (persistência JSON) │
│  pdf_renderer.py │       │  _jsonio.py          │
│  tts.py          │       │  library.py          │
│  player.py       │       │  history.py          │
│  text.py         │       │  highlights.py       │
│  generation.py   │       │  prefs.py            │
│  duration.py     │       └──────────┬───────────┘
│  dictionary.py   │                  │ importa
└──────────────────┘                  │
                                      ▼
                          ┌──────────────────────┐
                          │  config.py           │
                          │  (única fonte de     │
                          │  verdade: cores,     │
                          │  fontes, vozes,      │
                          │  paths, DPI)         │
                          └──────────────────────┘
```

**Por que isso importa:** `core/` não depende de Qt — dá para instanciar `PDFRenderer` num teste puro sem abrir janela nenhuma. É por isso que os testes automatizados cobrem 73% de `core/` e `data/`.

---

## Estrutura de Diretórios

```
Leitor_pdf_v2/
├── main.py                    # ponto de entrada — instancia App() e roda
├── config.py                  # ÚNICA fonte de verdade: cores, fontes, vozes,
│                              # velocidades, paths, DPI
├── core/                      # lógica de negócio, sem dependência de UI
│   ├── pdf_renderer.py        # PDFRenderer: abrir/renderizar/extrair/buscar
│   ├── tts.py                 # speak() — edge-tts assíncrono
│   ├── player.py              # Player — wrapper de pygame.mixer.music
│   ├── text.py                # build_chunks() — divide texto em trechos p/ TTS
│   ├── generation.py          # GenerationGuard — cancela trabalho obsoleto
│   ├── duration.py            # BookTimeline — estimativa de duração do livro
│   └── dictionary.py          # lookup() — cascata de backends + cache
├── data/                      # persistência em JSON com cache em memória
│   ├── _jsonio.py             # load_json/save_json — I/O atômico + backup
│   ├── library.py             # biblioteca de livros (progresso, "lido")
│   ├── history.py             # histórico de sessões de leitura
│   ├── highlights.py          # grifos manuais/automáticos por livro/página
│   └── prefs.py               # voz/velocidade/volume/zoom/autoscroll/cor
├── ui/                        # interface — App = composição de mixins
│   ├── app.py                 # App: init, build, sinais, cronômetro, sessão
│   ├── page_view.py           # PageView: canvas, zoom/pan, coordenadas
│   ├── sidebar.py             # Sidebar: lista de livros, abrir arquivo
│   ├── topbar.py              # TopBar: título, zoom, ajuste de página
│   ├── transport.py           # TransportBar: play/pause/prev/next + timeline
│   ├── right_panel.py         # RightPanel: voz, velocidade, volume, grifos
│   ├── reading.py             # ReadingMixin: loop de leitura TTS
│   ├── highlights_mixin.py    # HighlightsMixin: seleção manual, auto-hl
│   ├── dict_popup.py          # DictPopupMixin: popup de definição
│   ├── toc_window.py          # TocMixin: sumário do PDF
│   ├── focus_dialog.py        # FocusMixin: modo foco + countdown
│   ├── search.py              # SearchMixin + SearchBar: Ctrl+F
│   ├── collapsible.py         # SideDock/EdgeHandle: painéis recolhíveis
│   ├── theme.py               # dark_palette(), build_qss(), app_font()
│   ├── icons.py               # ícones vetoriais em QIcon
│   └── widgets.py             # ask_yes_no() e outros widgets genéricos
├── tests/                     # pytest — cobre core/ e data/
├── assets/
│   └── book.ico               # ícone do executável
├── .github/workflows/ci.yml   # CI: ruff check + pytest em cada push/PR
├── main.spec                  # receita do PyInstaller
├── requirements.txt           # dependências de runtime com piso de versão
├── requirements-dev.txt       # dependências extras de desenvolvimento
└── pyproject.toml             # configuração de ruff e pytest
```

---

## Ciclo de vida da aplicação

```
main.py
  └─ App.__init__()
       ├─ Restaura geometria da janela (.window_geometry)
       ├─ Carrega preferências (data/prefs.py)
       ├─ Inicializa estado em memória (renderer=None, player, locks, flags)
       ├─ _build()     → monta Sidebar + PageView + TransportBar + RightPanel
       ├─ _connect()   → conecta sinais Qt (threads → UI)
       ├─ _setup_shortcuts() → atalhos de teclado
       ├─ _refresh_lib() → popula lista de livros
       └─ inicia QTimer (cronômetro de sessão + barra de tempo, 250ms)

Usuário abre PDF
  └─ _load_book(path)
       ├─ _close_current_book() → para leitura, fecha renderer anterior
       └─ threading.Thread → _open_book_bg(path, token)
              ├─ PDFRenderer(path)   ← pode ser lento (varre cabeçalho/rodapé)
              └─ sig_book_opened.emit(path, renderer, token)   ← volta p/ UI thread
                    └─ _on_book_opened()
                         ├─ Restaura last_page/last_chunk da biblioteca
                         ├─ _show_page(current_page)
                         └─ _start_read_loop()   ← nova thread asyncio

Usuário fecha janela
  └─ closeEvent()
       ├─ Se modo foco: pede confirmação
       ├─ self._alive = False   ← impede callbacks de threads mortas
       ├─ _stop_read_loop()
       ├─ _save_session()       → salva posição + histórico
       ├─ highlights.save_to_disk()
       ├─ player.quit()
       ├─ renderer.close()
       ├─ limpa pasta .tmp_audio/
       └─ salva geometria da janela
```

---

## Regras de ouro do projeto

1. **Nunca hardcode cor, fonte, voz ou caminho de arquivo** em `ui/` — adicione em `config.py` e use `C["nome"]` ou a constante.
2. **Nunca acesse widgets Qt dentro de threads de background** — use `sig_*.emit(...)` para mandar dados para a UI thread via sinais Qt.
3. **Nunca coloque lógica de negócio em `ui/`** — se a lógica pode ser testada sem Qt, ela pertence a `core/`.
4. **Todo I/O de JSON** passa por `data/_jsonio.py` (escrita atômica + backup em caso de corrupção).
