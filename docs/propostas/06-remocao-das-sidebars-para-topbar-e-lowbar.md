# Plano de Melhoria: Remoção das Sidebars e Migração para TopBar e Lowbar

**Status:** proposta  
**Data:** 18/12/2026  

---

## 1. Objetivo

Remover completamente as duas barras laterais da tela de leitura — `Sidebar` (esquerda, [`ui/sidebar.py`](../../ui/sidebar.py)) e `RightPanel` (direita, [`ui/right_panel.py`](../../ui/right_panel.py)) — bem como seus containers `SideDock` / `EdgeHandle` laterais em [`ui/app.py`](../../ui/app.py), fazendo com que:

1. A área de leitura (`PageView`) ocupe **100% da largura da janela** em todo momento.
2. **Todo controle que hoje existe apenas nas sidebars** passe a morar de forma organizada na **TopBar** ([`ui/topbar.py`](../../ui/topbar.py)) ou na **Lowbar / TransportBar** ([`ui/transport.py`](../../ui/transport.py)), sem perda de funcionalidades.
3. Controles já duplicados entre `RightPanel` e `TransportBar` deixem de existir em duplicidade.
4. Bugs e acoplamentos quebrados descobertos na análise do código atual (Sumário desconectado e Modo Foco referenciando `statusbar` inexistente) sejam corrigidos no mesmo movimento.

---

## 2. Diagnóstico do Código Atual

### 2.1 Layout atual da tela de leitura

Em [`ui/app.py`](../../ui/app.py#L209-L265), a janela principal usa um `QStackedWidget` com duas páginas:
- **Página 0 (Leitor):** `left_handle` + `left_dock(Sidebar)` | centro (`top_handle` + `top_dock(TopBar)` + `SearchBar` + `PageView` + `TransportBar`) | `right_dock(RightPanel)` + `right_handle`.
- **Página 1 (Biblioteca):** [`LibraryView`](../../ui/library_view.py) em grade de capas (`Ctrl+B`), já desacoplada da sidebar esquerda.

### 2.2 Inventário completo do que existe nas Sidebars hoje

#### A. Sidebar esquerda ([`ui/sidebar.py`](../../ui/sidebar.py))
Depois da criação de [`ui/library_view.py`](../../ui/library_view.py), a biblioteca saiu da sidebar. Restou **apenas**:
- **Sumário (TOC):** `QTreeWidget` (`_toc_tree`) + rótulo vazio (`_toc_empty`), usando `configure_toc_tree()` e `populate_toc_tree()` de [`ui/toc_window.py`](../../ui/toc_window.py).
- *Obs. de código morto:* sinais e métodos legados da biblioteca (`open_clicked`, `book_selected`, `book_removed`, `tab_changed`, `current_tab`, `set_books`) ainda estão em `ui/sidebar.py` apenas por compatibilidade.
- *Bug existente detectado:* em `ui/app.py`, `self._load_toc()` nunca é chamado em `_on_book_opened()` / `_close_current_book()`, `self.sidebar.toc_page_chosen` não está conectado em `_connect()`, e `TocMixin._show_toc()` ([`ui/toc_window.py`](../../ui/toc_window.py#L50-L55)) chama `self._show_side_panel("toc")`, método que não existe em `App`.

#### B. Sidebar direita ([`ui/right_panel.py`](../../ui/right_panel.py))
| Controle atual em `RightPanel` | Situação atual | Observação |
|---|---|---|
| **Voz** (`MenuButton` `VOICES`) | **Já duplicado na Lowbar** | Existe em `TransportBar._voice_btn` ([`ui/transport.py`](../../ui/transport.py#L150-L157)). |
| **Velocidade** (chips `SPEEDS`) | **Já duplicado na Lowbar** | Existe em `TransportBar._speed_btn` ([`ui/transport.py`](../../ui/transport.py#L141-L148)). |
| **Volume** (`QSlider` + `%`) | **Já duplicado na Lowbar** | Existe em `TransportBar._vol` ([`ui/transport.py`](../../ui/transport.py#L162-L170)). |
| **Recolher barras ao ler** (`_btn_auto`) | **Exclusivo da sidebar** | Controla `self._pref_auto_collapse` (`prefs.json["auto_collapse"]`). |
| **Cor do grifo** (`_color_btn`) | **Exclusivo da sidebar** | Define a cor padrão usada por `Ctrl+H` (modo grifar) e pela ação padrão do menu de seleção. |
| **Lista de grifos + filtro + busca** (`_list`, `_btn_book`, `_search`) | **Exclusivo da sidebar** | Filtra por página atual ou livro inteiro, busca texto/nota e navega até o grifo com `flash()`. |
| **Desfazer grifo** (`btn_undo`) | **Atalho `Ctrl+Z`, botão só na sidebar** | Chama `App._undo_highlight`. |
| **Excluir todos os grifos** (`btn_clear`) | **Exclusivo da sidebar** | Chama `HighlightsMixin._clear_book_highlights`. |
| **Exportar grifos** (`btn_export`) | **Exclusivo da sidebar** | Chama `HighlightsMixin._export_highlights` (Markdown/TXT). |
| **Marcar como lido / não lido** (`_btn_finished`) | **Exclusivo da sidebar** | Chama `App._toggle_finished`. |
| **Ver sumário** (`btn_toc`) | **Exclusivo da sidebar** | Hoje quebrado (`_show_side_panel("toc")` inexistente). |
| **Iniciar/cancelar Modo Foco + timer** (`_btn_focus`, `_focus_lbl`) | **Atalho `Ctrl+Shift+F`, botão e timer só na sidebar** | *Bug existente detectado:* `FocusMixin` ([`ui/focus_dialog.py`](../../ui/focus_dialog.py#L139-L172)) chama `self.statusbar.set_focus_text(...)` e `self._ui_focus_active(...)`, que não existem em `App` (`ui/statusbar.py` não é montado). |

### 2.3 Controles já presentes na TopBar e na Lowbar

- **TopBar ([`ui/topbar.py`](../../ui/topbar.py)):**
  - Botão `Biblioteca` (`Ctrl+B`), título do livro (`ElidedLabel`), navegação de página (`‹ [edit] / total ›`), zoom (`− 100% + LARGURA/PÁGINA`), busca (`Ctrl+F`), modo grifar (`Ctrl+H`) e modo leitura (`Tab`).
- **Lowbar / TransportBar ([`ui/transport.py`](../../ui/transport.py)):**
  - Mensagem de status transitória (`_status`), transporte (`⏮ ‹ ▶ › ⏭`), linha do tempo (`pos ━━●━━ total`), velocidade, voz, volume, auto-scroll e cronômetro de sessão (`_session`).
  - Possui modo compacto animado (`set_compact(True)`) que oculta `_opts` e reduz botões quando o mouse está sobre o PDF.

### 2.4 Outras inconsistências encontradas no código

1. **Sincronização Firebase (`Ctrl+L`, [`ui/sync_mixin.py`](../../ui/sync_mixin.py)):** só existe via atalho de teclado; não há botão nem indicador visual na UI para usuários que não conhecem o atalho.
2. **Modo leitura (`Tab`, `App._apply_reading_mode`):** hoje sua função principal é recolher `left_dock` e `right_dock` (mantendo `top_dock` aberta e `transport` cheia). Sem sidebars, o significado do `Tab` precisa ser redefinido de forma clara (ex.: modo imersivo ocultando `TopBar` e compactando/ocultando `TransportBar`, ou recolhendo apenas o que não é essencial).
3. **Janela mínima (`1000×640`):** sem as duas sidebars (`240px + 256px = 496px` liberados!), a `TopBar` e a `TransportBar` ganham espaço horizontal estável de ponta a ponta mesmo na menor largura suportada (`1000px`), mas ainda precisam manter botões compactos e usar popovers/menus em vez de widgets largos permanentes.

---

## 3. Arquitetura Alvo (Sem Sidebars)

```text
┌──────────────────────────────────────────────────────────┐
│ TopChrome / TopBar (opcionalmente recolhível no Tab)     │
│ [📚] [📑]  Título…   ‹ [11]/89 › │ − 100% + LARGURA │    │
│                      🔍  ✏▾  📋  ✓  🎯  ☁                │
├──────────────────────────────────────────────────────────┤
│ SearchBar (Ctrl+F, oculta por padrão)                    │
├──────────────────────────────────────────────────────────┤
│                                                          │
│                  PageView (100% da largura)              │
│                                                          │
├──────────────────────────────────────────────────────────┤
│ TransportBar (Lowbar)                                    │
│ [⏮ ‹ ▶ › ⏭] 03:10 ━━●━━ ~2:04:09 │ [1×▾] [Voz▾] 🔊━● [⇩] [⊟] │
│ (status transitório / foco ativo + sessão 00:00:00)      │
└──────────────────────────────────────────────────────────┘
```

Princípio de design:
- **Controles de leitura visual e documento → `TopBar`** (acesso via botões enxutos + popovers/menus flutuantes que não roubam largura da página).
- **Controles de reprodução, áudio e foco durante a escuta → `TransportBar` (Lowbar)**.

---

## 4. Mapeamento Completo: Onde Vai Cada Funcionalidade

### 4.1 Remoção (itens duplicados)
Remover sem precisar recriar em lugar algum (já existem na `TransportBar`):
- Seletor de **Voz** da `RightPanel`
- Grid de **Velocidade** da `RightPanel`
- Slider de **Volume** da `RightPanel`

### 4.2 O que vai para a TopBar (`ui/topbar.py`)

Agrupado de forma limpa com separadores verticais (`_vsep()`), usando `QPushButton` (`#flat`) com `NoFocus` para não roubar atalhos de teclado:

1. **Sumário (TOC)** — botão com ícone `list` (ao lado do botão `Biblioteca`)
   - **Comportamento:** abre um popover leve ancorado abaixo do botão (`TocPopover(QFrame)` com `Qt.WindowType.Popup`, borda/estilo igual ao `DictPopup` no `theme.py`), contendo a árvore de `QTreeWidget` (`configure_toc_tree` + `populate_toc_tree`) ou a mensagem *"Este PDF não possui sumário embutido"*.
   - **Interação:** clicar em um capítulo chama `self._goto_page_from_toc(page)` e fecha o popover.
   - **Correção associada:** ligar `_load_toc()` em `_on_book_opened()` e `_close_current_book()` (para manter o estado atualizado / desabilitar ou indicar vazio quando não há TOC).

2. **Grifos (Cor + Lista + Busca + Ações)** — junto ao botão `Modo grifar` (`pencil`, `Ctrl+H`)
   - **Opção recomendada (2 peças compactas lado a lado):**
     - **Botão de Modo Grifar (`pencil`, `Ctrl+H`):** continua ligando/desligando a seleção direta sem menu, mas passa a exibir um pequeno indicador da **cor ativa** (ex.: ponto colorido ou borda/ícone com a cor selecionada em `HIGHLIGHT_COLORS`).
     - **Botão/Menu `Grifos` (ícone de lista/marcador ou seta `chev_down` ao lado do lápis):** abre um **Popover de Grifos (`HighlightsPopover(QFrame)` com `Qt.WindowType.Popup`)** contendo exatamente tudo que existia na seção "Grifos" da `RightPanel`:
       - Seletor de **Cor do grifo** (`HIGHLIGHT_COLORS` em chips ou `MenuButton`/botões coloridos com `"dot"` — ao trocar a cor, atualiza `_on_color_changed` e o indicador do lápis na `TopBar`);
       - Toggle **Livro inteiro / Página atual** + campo **Buscar nos grifos e notas** (`QLineEdit`);
       - Lista rolável de grifos (`QListWidget`, clique salta para a página/trecho via `_go_to_highlight` e fecha o popover);
       - Barra de ações no rodapé do popover: **Desfazer (`Ctrl+Z`)**, **Exportar…** e **Excluir todos**.
   - **Vantagem:** a lista de grifos ganha até mais largura/altura útil quando aberta (ex.: `340×420` px sobre o canto superior direito) do que tinha comprimida nos `256px` da `RightPanel`, e some completamente quando o usuário está só lendo.

3. **Marcar como lido / não lido** — botão `check` / `book` na `TopBar` (e/ou ação no menu de contexto da `LibraryView`)
   - **Comportamento:** botão `checkable` na `TopBar` (`"Marcar como lido"` / `"Marcado como lido — clique para desmarcar"`), refletindo `lib.is_finished(self.current_path)` e disparando `_toggle_finished()`.
   - **Complemento útil:** adicionar também `"Marcar como lido / não lido"` no menu de contexto de [`ui/library_view.py`](../../ui/library_view.py#L502-L518) para que o usuário possa gerenciar o status até sem abrir o PDF.

4. **Modo Foco (botão de ativação)** — botão `target` na `TopBar` (próximo ao botão `Modo leitura`)
   - **Comportamento:** abre `FocusDialog` (ou pergunta para cancelar se já estiver ativo), equivalente a `Ctrl+Shift+F`. Quando ativo, o botão fica destacado em vermelho (`checked` / `red_text`) com tooltip mostrando o tempo restante.

5. **Sincronização Firebase (opcional/recomendado na `TopBar`)** — botão ou indicador discreto (ex.: ao lado da Biblioteca ou no menu)
   - **Comportamento:** chama `self._sync_login()` (`Ctrl+L`), mostrando no tooltip se já existe sessão ativa (`_sync.has_session`). Facilita o acesso sem depender apenas de atalho.

### 4.3 O que vai para a Lowbar (`ui/transport.py`)

1. **Recolher barras ao ler (`auto_collapse`)** — botão toggle discreto na área `_opts` da `TransportBar` (ao lado do botão `Auto-scroll`)
   - **Comportamento:** substitui `RightPanel._btn_auto`. Tooltip: *"Recolher barras automaticamente ao ler — encoste o mouse na borda para reabrir"*.
   - **Ajuste de comportamento sem sidebars:** com o fim de `left_dock`/`right_dock`, o recolhimento automático passa a:
     - compactar a `TransportBar` (`set_compact(True)`), e
     - opcionalmente recolher a `TopBar` via `top_dock`/`top_handle` (ou mantê-la aberta conforme preferência; ver §5.3 sobre `Modo Leitura` vs. `Recolher ao ler`).

2. **Indicador ao vivo do Modo Foco** — no rodapé da `TransportBar` (junto ao `self._session`, à esquerda do cronômetro `"sessão 00:00:00"`)
   - **Por que na Lowbar:** o rodapé da `TransportBar` hoje só usa a metade direita (`session_row.addStretch(1)` + `self._session`), deixando o lado esquerdo vazio. Exibir ali um `QLabel` `self._focus_lbl` (`foco  24:31` / `✓ Foco concluído!`) resolve de vez o bug de `FocusMixin` que chamava `self.statusbar.set_focus_text(...)` (inexistente), além de manter o título da janela atualizado para o modo imersivo.

---

## 5. Pontos Técnicos Críticos e Correções Necessárias

### 5.1 Correção do `FocusMixin` ([`ui/focus_dialog.py`](../../ui/focus_dialog.py))
Atualmente, [`ui/focus_dialog.py`](../../ui/focus_dialog.py#L139-L172) chama:
- `self._ui_focus_active(True/False)` — **não existe** em `App`.
- `self.statusbar.set_focus_text(...)` — **`self.statusbar` não existe** em `App`.

**Plano de correção:**
- Implementar `set_focus_active(active: bool)` em `TopBar` (destacando o botão `target`) e `set_focus_text(text: str, color: str | None = None)` em `TransportBar`.
- Em `App`, substituir `_ui_focus_active` / `statusbar` por chamadas diretas a `self.topbar.set_focus_active(...)` e `self.transport.set_focus_text(...)` (ou definir um helper limpo em `App` usado por `FocusMixin`).

### 5.2 Correção e adaptação do `TocMixin` ([`ui/toc_window.py`](../../ui/toc_window.py))
Atualmente:
- `TocMixin._show_toc()` chama `self._show_side_panel("toc")` (inexistente).
- `_load_toc()` nunca é chamado ao abrir/fechar livro.

**Plano de correção:**
- Trocar o widget do sumário de sidebar fixa para um popover `TocPopup(QFrame)` (definido em `ui/toc_window.py` ou `ui/popovers.py`) usando as mesmas funções já prontas `configure_toc_tree()` e `populate_toc_tree()`.
- Chamar `self._load_toc()` em `_on_book_opened()` e limpar em `_close_current_book()`.
- Conectar `TopBar.toc_clicked` a `self._show_toc` (que posiciona e abre o `TocPopup` abaixo do botão da `TopBar`).

### 5.3 Redefinição de `Modo Leitura (Tab)` e `Recolher barras ao ler`
Sem painéis laterais para esconder, [`App._apply_reading_mode`](../../ui/app.py#L477-L489) e [`App._auto_collapse_now`](../../ui/app.py#L511-L531) precisam de novos papéis claros:

| Modo | O que faz hoje | O que deve fazer sem sidebars |
|---|---|---|
| **Modo Leitura (`Tab`)** | Esconde `left_dock` e `right_dock`; mantém `top_dock` e `transport` | Recolhe a `top_dock` (mostrando `top_handle` fina no topo para revelar no hover) **e** coloca `transport` em modo compacto (ou oculta o rodapé de sessão), maximizando a altura útil do PDF. Teclar `Tab` novamente restaura tudo. |
| **Recolher ao ler (`auto_collapse`)** | Esconde `left_dock` e `right_dock` e compacta `transport` após 1,8 s sobre o PDF | Compacta a `TransportBar` (`set_compact(True)`) após 1,8 s de leitura/mouse sobre o PDF e, opcionalmente, recolhe a `TopBar` (`top_dock.set_open(False)` + `top_handle.show()`), reabrindo qualquer uma ao encostar o mouse na borda ou barra compacta. |

> **Atenção:** se `Modo Leitura` recolher a `TopBar`, é essencial garantir que o atalho `Tab` e o `top_handle` (`EdgeHandle`) continuem reabrindo a barra com facilidade e que o botão `Modo leitura` seja restaurado ao sair do livro (`_close_current_book`).

### 5.4 Gerenciamento dos Popovers (`TocPopup` e `HighlightsPopover`)
- Usar `Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint` (mesmo padrão validado em `DictPopup`, [`ui/dict_popup.py`](../../ui/dict_popup.py#L30)), assim `Esc` e clique fora fecham naturalmente.
- Posicionar relativo ao botão âncora (`btn.mapToGlobal(QPoint(0, btn.height() + 4))`), clampando para nunca sair das bordas da tela (`screen.availableGeometry()`), exatamente como `DictPopup` faz.
- **Cuidado com `HighlightsPopover`:** ao clicar em um grifo da lista para ir até ele (`_go_to_highlight`) ou ao clicar em "Excluir todos" / "Exportar" (que abrem `QMessageBox` / `QFileDialog`), fechar o popover antes de abrir o diálogo modal para evitar conflito de foco/grab do `Qt.Popup`.
- **Cuidado com atalhos de setas:** o filtro de busca dentro do `HighlightsPopover` é um `QLineEdit`. Como [`App._setup_shortcuts`](../../ui/app.py#L382-L384) já verifica `if isinstance(w, (QLineEdit, QSpinBox)): return`, digitar na busca de grifos não disparará navegação de frases.

### 5.5 Orçamento de largura da TopBar e da Lowbar (janela mínima `1000 px`)

Estimativa aproximada para `1000 px` de largura mínima da janela:
- **TopBar:**
  - Esquerda: `[📚 Biblioteca 28px]` `[📑 Sumário 28px]` `|` `Título (expand=1, elided)`
  - Direita fixa: `‹ [46px] / total ›` (~135px) `|` `− 100% + LARGURA` (~170px) `|` `🔍` `✏` `🎨Grifos` `✓Lido` `🎯Foco` `☁Sync` (~190px) `|` `⛶` (28px)
  - Total fixo estimado: **~580–620 px**, deixando **~380–420 px** livres para o título na menor janela (`1000 px`). Cabe confortavelmente sem apertar botões.
- **TransportBar (Lowbar):**
  - Transporte (`5 botões`): ~144 px
  - Timeline (`03:10` + slider min `60px` + `~2:04:09`): ~200+ px
  - Direita (`_opts`): `[1× ▾ 62px]` `[Voz ▾ 132px]` `[🔊 + slider 64px]` `[⇩ 28px]` `[⊟ auto-collapse 28px]` ≈ ~370 px
  - Total mínimo estimado: **~730 px**, sobrando ~270 px para o slider de tempo crescer na janela mínima (`1000 px`).

### 5.6 Limpeza de estado, preferências e arquivos obsoletos

| Item | Ação recomendada |
|---|---|
| `ui/right_panel.py` | Remover do projeto após migração completa. |
| `ui/sidebar.py` | Remover do projeto após migração do Sumário para `TocPopup` (e remover sinais legados não usados). |
| `ui/viewer.py` | Remover (código Tkinter legado já não importado). |
| `ui/statusbar.py` | Remover se não houver plano de uso (ou documentar; hoje não é instanciado em `App`). |
| `ui/app.py` | Remover `left_dock`, `right_dock`, `left_handle`, `right_handle`, `_side_docks()`, `_pref_panel_sections`, `_on_section_toggle` e as conexões duplicadas de `right_panel`. |
| `data/prefs.py` | Manter tolerância a chaves antigas no JSON (`panel_sections` em `prefs.json` existentes de usuários não quebrará nada se apenas parar de ser lido). |
| `ui/theme.py` | Limpar seletores não usados (`QWidget#sidebar`, `QPushButton#sideTab`, etc.) e adicionar estilos para os popovers (`QFrame#tocPopup`, `QFrame#highlightsPopup`), mantendo todas as cores em `config.C`. |

---

## 6. Plano de Execução por Etapas

### Etapa 1 — Infraestrutura de Popovers e Correção dos Mixins Base
1. **Corrigir `FocusMixin` ([`ui/focus_dialog.py`](../../ui/focus_dialog.py)):** substituir `self.statusbar.set_focus_text(...)` e `self._ui_focus_active(...)` por chamadas/sinais suportados em `App` (`topbar.set_focus_active` e `transport.set_focus_text`).
2. **Adaptar `TocMixin` ([`ui/toc_window.py`](../../ui/toc_window.py)):** criar `TocPopup` (usando `configure_toc_tree` e `populate_toc_tree`) e conectar `_load_toc()` em `_on_book_opened()` / `_close_current_book()`.
3. **Criar `HighlightsPopover`** (em novo módulo enxuto `ui/highlights_popover.py` ou dentro de `ui/highlights_mixin.py`): encapsular seleção de cor, filtro página/livro, busca em grifos/notas, lista clicável e botões Desfazer / Exportar / Excluir todos.

### Etapa 2 — Atualização da TopBar e da Lowbar
4. **Atualizar [`ui/topbar.py`](../../ui/topbar.py):**
   - Adicionar botões e sinais para: Sumário (`toc_clicked`), Popover de Grifos (`highlights_clicked`) + indicador da cor ativa no modo grifar, Marcar como lido (`finished_clicked`), Modo Foco (`focus_clicked`) e Sincronização (`sync_clicked`).
   - Adicionar métodos de atualização de estado visual (`set_toc_available`, `set_highlight_color`, `set_finished`, `set_focus_active`, `set_sync_active`, `set_book_actions_enabled`).
5. **Atualizar [`ui/transport.py`](../../ui/transport.py):**
   - Adicionar botão checkable `auto_collapse` em `_opts` (sinal `auto_collapse_toggled` + método `set_auto_collapse`).
   - Adicionar `self._focus_lbl` no lado esquerdo da `session_row` e o método `set_focus_text(text, color)`.

### Etapa 3 — Remoção das Sidebars em `ui/app.py` e Ajustes de Layout
6. **Refatorar [`ui/app.py`](../../ui/app.py):**
   - Remover `Sidebar`, `RightPanel`, `left_dock`, `right_dock`, `left_handle`, `right_handle` e todo código de sincronização duplicada com `right_panel`.
   - Conectar os novos sinais da `TopBar` e da `TransportBar` aos mixins (`TocMixin`, `HighlightsMixin`, `FocusMixin`, `SyncMixin`, `_toggle_finished`, `_on_auto_collapse_toggled`).
   - Atualizar `_apply_reading_mode()`, `_auto_collapse_now()` e `_auto_expand()` para operar apenas com `top_dock`/`top_handle` e `transport`.
   - Conectar `_refresh_highlight_list()` para atualizar o `HighlightsPopover` quando estiver aberto/ao reabrir, e manter o estado dos botões da `TopBar` sincronizado em `_on_book_opened()` e `_close_current_book()`.
7. **Atualizar [`ui/theme.py`](../../ui/theme.py):** estilizar `#tocPopup`, `#highlightsPopup` e limpar regras QSS obsoletas.

### Etapa 4 — Limpeza, Testes e Documentação
8. **Remover arquivos mortos** (`ui/right_panel.py`, `ui/sidebar.py`, `ui/viewer.py`, `ui/statusbar.py`), conferindo antes com busca global que não há nenhum import remanescente.
9. **Validar:**
   - Rodar `pytest` e `ruff check .`.
   - Testar manualmente na janela mínima (`1000×640`) e maximizada:
     - Sumário (PDF com e sem TOC);
     - Grifos (trocar cor, modo grifar `Ctrl+H`, buscar na lista de grifos, pular para grifo em outra página, desfazer, exportar, excluir todos);
     - Marcar como lido/não lido (refletindo na `LibraryView`);
     - Modo Foco (iniciar, acompanhar contador na lowbar, cancelar, confirmação ao fechar);
     - Sincronização (`Ctrl+L` e botão na TopBar);
     - Modo leitura (`Tab`), recolhimento automático ao ler e atalhos de setas/espaço com popovers abertos e fechados;
     - Rebuild do `.exe` (`pyinstaller main.spec --noconfirm`).
10. **Atualizar [`DOCUMENTACAO_TECNICA.md`](../../DOCUMENTACAO_TECNICA.md) e [`DESCRICAO_TECNICA_DESKTOP.md`](../../DESCRICAO_TECNICA_DESKTOP.md)** após a implementação refletindo a nova estrutura sem sidebars.
