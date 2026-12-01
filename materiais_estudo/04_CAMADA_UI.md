# 04 — Camada `ui/` — Interface (PySide6/Qt)

A camada `ui/` orquestra a experiência visual. Ela **nunca guarda lógica de negócio** — apenas chama `core/` e `data/`, traduz eventos do usuário em ações e exibe resultados.

---

## Regra fundamental: threads não tocam widgets

Qualquer operação de I/O (disco, rede, TTS) roda em **thread de background**. Para atualizar a UI a partir de uma thread, o único caminho seguro é:

```python
# CERTO — via sinal Qt (thread-safe)
self.sig_show_page.emit(numero_pagina)   # thread background

# ERRADO — crash garantido
self.view.show_page(...)   # nunca chamar widget Qt de outra thread
```

A classe `App` define todos os sinais no topo:
```python
sig_show_page   = Signal(int)
sig_follow      = Signal()
sig_status      = Signal(str, bool)
sig_book_opened = Signal(str, object, int)
sig_book_failed = Signal(str, str, int)
sig_dict        = Signal(str, object, object)
sig_lib_changed = Signal()
sig_search_done = Signal(int, list)
```

---

## Arquitetura de mixins

`App` herda de **6 mixins** mais `QMainWindow`:

```python
class App(ReadingMixin, HighlightsMixin, SearchMixin,
          DictPopupMixin, TocMixin, FocusMixin, QMainWindow):
```

Cada mixin é responsável por uma área funcional. **Não são componentes independentes** — assumem que `self` tem os atributos que `App.__init__` inicializa.

| Mixin | Arquivo | Responsabilidade |
|---|---|---|
| `ReadingMixin` | `reading.py` | Loop assíncrono de leitura TTS, play/pause/prev/next, auto-scroll |
| `HighlightsMixin` | `highlights_mixin.py` | Seleção manual de grifo (drag), remoção, exportação para Markdown |
| `SearchMixin` | `search.py` | Busca Ctrl+F em todo documento, navegação entre resultados |
| `DictPopupMixin` | `dict_popup.py` | Clique em palavra → popup de definição (rolável, auto-posicionado) |
| `TocMixin` | `toc_window.py` | Janela do sumário do PDF, navegação por clique |
| `FocusMixin` | `focus_dialog.py` | Modo foco: diálogo de configuração e countdown |

---

## Widgets principais

| Widget | Arquivo | O que é |
|---|---|---|
| `PageView` | `page_view.py` | Canvas central — renderiza a página, zoom, pan, coordenadas PDF ↔ tela |
| `Sidebar` | `sidebar.py` | Lista de livros ("Lendo"/"Lidos"), botão Abrir PDF |
| `TopBar` | `topbar.py` | Título do livro, controles de zoom, ajuste de página, modo leitura |
| `TransportBar` | `transport.py` | Barra de transporte: play/pause, prev/next, barra de tempo, cronômetro |
| `RightPanel` | `right_panel.py` | Painel de ajustes: voz, velocidade, volume, cor de grifo, TOC, Foco |
| `SearchBar` | `search.py` | Barra de busca (Ctrl+F) |
| `SideDock` | `collapsible.py` | Wrapper animado que recolhe/expande um painel lateralmente |
| `EdgeHandle` | `collapsible.py` | Faixa de borda que reabre o painel quando clicada/hover |

---

## `ui/page_view.py` — `PageView`

O canvas central é a peça mais complexa da UI.

### Zoom e pan
```
base_scale = min(canvas_w/img_w, canvas_h/img_h)   ← encaixa página inteira
scale = base_scale × self._zoom                      ← zoom do usuário (1.0 a 5.0)
```

A imagem da página é renderizada **uma vez** em 100 DPI e cacheada. Zoom/pan aplicam-se **só na composição final** — troca de zoom é instantânea sem re-rasterizar.

### Coordenadas: canvas ↔ PDF

Dois sistemas coexistem:
- **Pontos PDF**: onde grifos são armazenados (1 pt = 1/72 pol, independente de zoom)
- **Pixels de canvas**: onde o mouse clica e os widgets vivem

```python
# Canvas → PDF (para clique de dicionário, seleção de grifo)
def _canvas_to_pdf_coords(cx, cy):
    img_x = (cx - pan_x) / scale
    img_y = (cy - pan_y) / scale
    pdf_x = img_x * (72.0 / PDF_RENDER_DPI)
    pdf_y = img_y * (72.0 / PDF_RENDER_DPI)
    return pdf_x, pdf_y

# PDF → Canvas (para desenhar grifos salvos)
def _pdf_to_canvas_coords(px, py):
    img_x = px * (PDF_RENDER_DPI / 72.0)
    img_y = py * (PDF_RENDER_DPI / 72.0)
    cx = img_x * scale + pan_x
    cy = img_y * scale + pan_y
    return cx, cy
```

### Roda do mouse
- `Ctrl` + roda → zoom
- Roda sozinha com zoom ativo → pan vertical
- Roda sozinha em ajuste 100% → vira página

---

## Grifos: automáticos vs. manuais

### Automático (efêmero)
- Gerado durante a leitura TTS (trecho atual = azul ciano `C["info"]`)
- Vive só em memória (`_ephemeral_highlights`)
- Nunca é salvo em disco
- Cor e posição mudam a cada palavra falada

### Manual (permanente)
```
Usuário ativa "✏ Selecionar" no painel direito
  ↓
Arrasta no canvas → HighlightsMixin._on_sel_start/_on_sel_move/_on_sel_end
  ↓
Coordenadas canvas → PDF via _canvas_to_pdf_coords()
  ↓
data/highlights.add(path, page, {x0,y0,x1,y1,color,opacity})
  ↓ (salva imediatamente em disco — não depende de fechar o app)
_refresh_saved_highlights() → redesenha grifos na PageView
```

**Remover:** clique direito sobre um grifo → busca pelo `id` (do mais recente para o mais antigo, margem de 2 pt) → `highlights.delete(path, page, id)`.

**Exportar:** para cada grifo salvo, `text_in_rect()` recupera o texto exato e gera um `.md` com blockquotes agrupados por página.

---

## Fluxo do dicionário interativo

```
Clique no canvas (distância ≤ 5 px → é clique, não drag)
  ↓
DictPopupMixin._on_word_click()
  ↓
_canvas_to_pdf_coords() → pdf_x, pdf_y
  ↓
renderer.word_at(page, pdf_x, pdf_y) → "palavra"
  ↓
threading.Thread → dictionary.lookup("palavra", detected_lang)
  ↓ (resultado)
sig_dict.emit(word, result, pos)   ← volta para UI thread
  ↓
_show_dict_popup() → cria QDialog sem borda de janela
                    → auto-posicionado perto do clique
                    → rolável se exceder 70% da altura da tela
                    → fechado por Esc, clique fora ou botão "Fechar"
```

---

## Painel recolhível (modo foco automático)

Quando o mouse entra na área do PDF e fica parado por `AUTO_COLLAPSE_MS = 1800ms`:

```python
def eventFilter(self, obj, event):
    if obj is self.view.viewport():
        if event.type() == QEvent.Type.Enter:
            self._schedule_auto_collapse()   # inicia timer
        elif event.type() == QEvent.Type.Leave:
            self._collapse_timer.stop()       # cancela timer

def _auto_collapse_now(self):
    # Cada painel decide: se o mouse está sobre ele, não recolhe
    for dock, handle in self._docks():
        if dock.is_open() and not self._cursor_over(dock):
            dock.set_open(False)
            handle.show()
```

`SideDock` anima a largura (ou altura para a barra superior) com `QPropertyAnimation`.

---

## Atalhos de teclado

| Atalho | Ação |
|---|---|
| `Espaço` | Play/pause |
| `←` / `→` | Frase anterior / próxima |
| `Ctrl+←` / `Ctrl+→` | Página anterior / próxima |
| `Ctrl+F` | Abrir busca |
| `Ctrl+O` | Abrir PDF |
| `+` / `-` | Zoom in / out |
| `Ctrl+0` | Resetar zoom |
| `Ctrl+Shift+F` | Modo Foco |
| `Tab` | Alternar modo leitura (esconde painéis) |
| `Esc` | Fecha popup de dicionário, busca ou diálogos |
| `Ctrl` + roda do mouse | Zoom |
