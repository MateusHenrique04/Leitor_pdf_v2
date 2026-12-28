# Documentacao tecnica — Ler Comigo

Este documento descreve a arquitetura, os fluxos e a persistencia da versao
desktop atual. Ele complementa o [README.md](README.md) e o
[ADICIONAR_FUNCIONALIDADE.md](ADICIONAR_FUNCIONALIDADE.md).

## 1. Visao geral

Ler Comigo e um aplicativo desktop para Windows, Linux e macOS que:

- abre e renderiza livros (`.pdf`, `.epub`, `.mobi`, `.xps`, `.fb2`, `.cbz`);
- extrai texto e divide o conteudo em trechos;
- sintetiza e reproduz narração com edge-tts e pygame (com cache em disco, pré-download offline e fallback local Windows);
- destaca trecho e palavra sincronizados com a leitura;
- mantem biblioteca (com estantes, capas e título personalizado), progresso, marcadores de página, vocabulário (Anki) e historico locais;
- oferece grifos, busca no documento, sumario, dicionario e tradutor online;
- permite modo leitura, modo foco, temporizador de sono e ajustes de zoom/apresentacao;
- sincroniza o progresso por Firebase Authentication e Realtime Database.

A versao atual usa Python 3.11+ e PySide6/Qt. O aplicativo nao usa Tkinter,
CustomTkinter nem Tk. O empacotamento usa PyInstaller e gera
`dist/LerComigo.exe` no Windows.

## 2. Stack

| Camada | Tecnologia | Funcao |
|---|---|---|
| UI | PySide6/Qt | Janela, widgets, sinais, docks e threads visuais |
| PDF | PyMuPDF (`pymupdf`) | Abrir, renderizar, extrair texto, busca e sumario |
| Imagem | Pillow | Conversao e manipulacao de imagens |
| TTS | edge-tts | Sintese de voz com limites de palavra |
| Audio | pygame | Play/pause e reproducao do MP3 |
| Dicionario | requests, BeautifulSoup, langdetect | APIs/scraping e deteccao de idioma |
| Dados | JSON local | Biblioteca, progresso, grifos, preferencias e historico |
| Sincronizacao | requests + Firebase REST | Conta, sessao e progresso remoto |
| Desenvolvimento | pytest, ruff | Testes e lint |
| Distribuicao | PyInstaller | Executavel sem console |

## 3. Arquitetura

```text
main.py
  -> ui.app.App
       -> composicao Qt por mixins
       -> core/ para logica pura
       -> data/ para persistencia
       -> config.py para constantes e caminhos
```

As dependencias seguem a convencao:

- `ui/` pode usar `core/` e `data/`;
- `core/` nao importa `ui/` nem `data/`;
- `data/` usa `config.py` e modulos locais de persistencia;
- `config.py` nao importa modulos da aplicacao.

O `App` em [ui/app.py](ui/app.py) implementa varios mixins. Isso divide
comportamentos sem criar classes de janela separadas:

- `ReadingMixin`;
- `HighlightsMixin`;
- `SearchMixin`;
- `DictPopupMixin`;
- `TocMixin`;
- `FocusMixin`;
- `SyncMixin`.

As interfaces Qt nunca são tocadas por threads de background. Threads emitem
`Signal`s do `PySide6.QtCore`, e o tratamento acontece na thread da interface.

## 4. Estrutura de diretorios

```text
main.py                 ponto de entrada Qt
config.py               configuracao global e caminhos
main.spec               receita PyInstaller

core/
  pdf_renderer.py       PyMuPDF, cache e busca
  covers.py             detecção de capa e metadados do livro
  text.py               divisao de frases e trechos
  tts.py                comunicacao com edge-tts + fallback local Windows
  tts_cache.py          cache LRU em disco de áudio e word-timings
  offline_audio.py      pré-download e manifesto de áudio offline
  player.py             reproducao pygame (MP3 e WAV)
  duration.py           estimativa da duracao
  generation.py         invalidacao de trabalho assincrono
  word_sync.py          sincronizacao visual das palavras
  dictionary.py         busca de definicoes
  translator.py         traducao online (Google Translate + MyMemory)
  http_cache.py         cache em disco para dicionário/tradutor
  stats.py              agregação de estatísticas de leitura
  book_key.py           hash SHA-256 do livro
  firebase_sync.py      cliente REST Firebase

data/
  _jsonio.py            leitura/escrita JSON atomica com retry Windows e recuperacao
  _secrets.py           ofuscação/proteção local de credenciais de sessão
  library.py            biblioteca, progresso, estantes e título personalizado
  bookmarks.py          marcadores simples de página por livro
  vocabulary.py         vocabulário salvo e exportação Anki (TSV/CSV)
  backup.py             exportação e restauração de dados em .zip
  history.py            historico de sessoes
  highlights.py         grifos persistentes
  prefs.py              preferencias
  sync.py               sessao e operacoes de sincronizacao

ui/
  app.py                janela principal, atalhos, ciclo de vida e composição
  offline_controller.py controlador de download/gerência de áudio offline
  tools_controller.py   controlador de diálogos auxiliares, backup, vocabulário e marcadores
  reading.py            loop de leitura TTS, timeline e navegação por página/trecho
  page_view.py          canvas da página, zoom, pan, rolagem contínua/página, camadas de grifo
  page_render.py        helpers de coloração de temas (Original/Sépia/Escuro) e HighlightItem
  library_view.py       tela de biblioteca em grade com card Continuar Lendo (Ctrl+B)
  library_cards.py      renderização de capas, BookDelegate e SortButton
  transport.py          barra inferior: transporte, timeline, voz, velocidade, volume
  topbar.py             barra superior: contexto, página, ferramentas e menu ⋯
  appearance_popup.py   popover Aa (tema, ajuste Coluna/Largura/Pág. inteira, rolagem, zoom)
  highlights_popup.py   popover de grifos manuais (cor, busca, filtro, desfazer, exportar)
  search.py             barra de busca (Ctrl+F) e lógica de busca no documento
  highlights_mixin.py   grifos manuais/efêmeros, notas, busca na lista e exportação
  dict_popup.py         popup de dicionário e tradução ao clicar/selecionar
  toc_window.py         montagem e navegação do sumário (TOC)
  focus_dialog.py       diálogo e temporizador do modo foco
  stats_dialog.py       diálogo de estatísticas de leitura
  offline_dialog.py     diálogo de gerenciamento de livros offline
  vocabulary_dialog.py  gerenciador visual do vocabulário salvo
  shortcuts_dialog.py   diálogo de consulta de atalhos (F1)
  sync_mixin.py         login (Ctrl+L) e sincronização de progresso Firebase
  theme.py              paleta Qt e folhas de estilo QSS
  icons.py              ícones vetoriais SVG
  collapsible.py        SideDock e EdgeHandle (barras recolhíveis)
  widgets.py            ClickSlider, ElidedLabel, MenuButton, CollapsibleSection, ask_yes_no

tests/                  testes pytest
assets/book.ico         ícone do executável
```

## 4.1 Onde mexer para alterar cada coisa

| O que alterar | Arquivo(s) principal(is) |
|---|---|
| Cores, fontes, vozes, velocidades, opacidade, DPI, caminhos | `config.py` |
| Estilo visual (QSS, bordas, botões, barras) ou ícones | `ui/theme.py`, `ui/icons.py` |
| Atalhos de teclado, abertura/fechamento, estado global | `ui/app.py` |
| Renderização da página, zoom, pan, scroll, seleção por arrasto | `ui/page_view.py`, `core/pdf_renderer.py` |
| Loop de narração, play/pause, avançar/voltar frase/página | `ui/reading.py`, `core/text.py`, `core/tts.py`, `core/player.py` |
| Grifo da voz palavra por palavra e barra de tempo | `core/word_sync.py`, `core/duration.py`, `ui/highlights_mixin.py` |
| Grifos manuais (criar, editar nota/cor, desfazer, exportar) | `ui/highlights_mixin.py`, `ui/highlights_popup.py`, `data/highlights.py` |
| Biblioteca em grade, capas em cache e persistência de livros | `ui/library_view.py`, `data/library.py` |
| Barra superior (contexto, página, ferramentas, menu `⋯`) | `ui/topbar.py` |
| Barra de reprodução inferior (controles, timeline, voz, vel., volume) | `ui/transport.py` |
| Popover de aparência (`Aa`: tema, ajuste, zoom, cor do grifo de leitura) | `ui/appearance_popup.py` |
| Busca no PDF (`Ctrl+F`) | `ui/search.py`, `core/pdf_renderer.py` |
| Dicionário interativo e tradutor online | `ui/dict_popup.py`, `core/dictionary.py`, `core/translator.py` |
| Sumário (TOC) e modo foco | `ui/toc_window.py`, `ui/focus_dialog.py` |
| Recolhimento automático/manual das barras | `ui/collapsible.py`, `ui/app.py` |
| Sincronização Firebase e hash SHA-256 do PDF | `ui/sync_mixin.py`, `data/sync.py`, `core/firebase_sync.py`, `core/book_key.py` |
| Persistência JSON atômica, preferências e histórico | `data/_jsonio.py`, `data/prefs.py`, `data/history.py` |
| Empacotamento `.exe` Windows | `main.spec` |

## 5. Ciclo de vida

1. `main.py` cria `QApplication`, aplica Fusion, paleta, fonte e QSS.
2. `App.__init__` restaura geometria e preferencias.
3. O estado inicial inclui pagina, trecho, cronometro, locks, flags de modo
   foco/leitura e referencias ao renderizador e ao player.
4. O app monta o leitor (`PageView`, `TopBar`, `TransportBar`, dock recolhível
   e popovers) e a `LibraryView` num `QStackedWidget`.
5. O usuario abre um PDF por `Ctrl+O`, pela biblioteca ou por outra acao da UI.
6. A abertura do PDF roda em thread; o resultado volta por sinal Qt.
7. Ao concluir, o app restaura pagina e trecho, inicia consulta remota e monta
   a linha de tempo estimada.
8. Ao fechar, salva posicao/historico, tenta envio remoto final, encerra audio,
   fecha o PDF, limpa audio temporario e salva geometria.

## 6. Estado compartilhado

Os principais campos do `App` sao:

- `current_path`: caminho absoluto do PDF aberto;
- `renderer`: instancia de `PDFRenderer`;
- `current_page`: pagina em indice base zero;
- `current_chunk_idx`: indice do trecho da pagina;
- `total_pages`;
- `player`: wrapper de pygame;
- `_read_gen`: invalidacao do trabalho de leitura obsoleto;
- `_alive`: impede callbacks apos o fechamento;
- `_state_lock`: sincroniza leitura do estado atual;
- `_timeline`: duracao estimada do livro;
- `_reading_pos`, `_anchor_seconds`: progresso da barra de tempo;
- `_word_highlights`, `_ephemeral_highlights`: destaques visuais.

## 7. Renderizacao PDF

[core/pdf_renderer.py](core/pdf_renderer.py) encapsula PyMuPDF.

Metodos relevantes:

- abre o documento e extrai quantidade de paginas;
- detecta linhas repetidas de cabecalho/rodape;
- rasteriza paginas;
- remove cabecalho/rodape do texto da leitura;
- corrige hifenizacao de fim de linha;
- cria cache LRU de paginas renderizadas;
- realiza busca textual;
- extrai texto por retangulo;
- encontra palavra em coordenadas PDF;
- le o sumario;
- fornece comprimento de texto por pagina;
- protege acesso ao documento com `RLock`;
- retorna estado seguro depois de `close()`.

PyMuPDF nao deve ser usado por threads simultaneas sem protecao. O renderer
mantem o `RLock` em operacoes que acessam o documento.

## 8. Texto e narração

[core/text.py](core/text.py) separa frases e agrupa trechos. Cada trecho tende a
ficar perto de um limite de caracteres e nao atravessa paragrafo.

[core/tts.py](core/tts.py) usa edge-tts e pode receber limites de palavra
(`word boundaries`) para sincronizar o destaque.

[core/player.py](core/player.py) controla o pygame:

- inicio;
- pausa;
- reinicio;
- volume;
- encerramento;
- limpeza de arquivos temporarios.

[ui/reading.py](ui/reading.py) coordena:

- inicio e pausa da leitura;
- pagina atual;
- trecho atual;
- geracao da sintese;
- cancelamento de geracoes obsoletas;
- destaques da frase e da palavra;
- auto-scroll;
- salvamento da posicao.

## 9. Sincronizacao visual

O edge-tts fornece limites temporais das palavras. [core/word_sync.py](core/word_sync.py)
combina retangulos por linha e identifica quais palavras correspondem ao tempo
atual.

O [ui/page_view.py](ui/page_view.py) aplica os destaques sobre a pagina sem
alterar diretamente o estado persistente.

O fluxo visual usa tres camadas:

1. fundo persistente dos grifos manuais;
2. destaque efemero do trecho sendo narrado;
3. destaque da palavra atual.

Os destaques efêmeros não são salvos como grifo manual.

## 10. Grifos

Os grifos persistentes ficam em `highlights.json`.

[data/highlights.py](data/highlights.py) salva por livro/caminho e pagina.
Cada destaque inclui geometria em coordenadas PDF, cor, texto extraido e
metadados de criacao/alteracao.

[ui/highlights_mixin.py](ui/highlights_mixin.py) cria, remove, desfaz, busca,
edita e exporta grifos. A exportacao pode gerar Markdown.

Ao remover um livro da biblioteca, o registro local e os grifos associados ao
caminho sao removidos. O PDF no disco nao e apagado.

## 11. Persistencia

Os JSON ficam na pasta definida por `LERCOMIGO_DATA_DIR`, na pasta do
executável/script quando aplicável (modo portátil ou dados já existentes), ou
em uma pasta de dados do usuário:

- Windows: `%APPDATA%/LerComigo` (com fallback legado para `Lector` se já contiver dados);
- Linux/macOS: pasta equivalente na base de dados do usuário (`XDG_DATA_HOME` / `~/.local/share`).

Arquivos principais:

| Arquivo | Conteudo |
|---|---|
| `library.json` | caminho, pagina, trecho, total, estante, título personalizado e conclusao |
| `highlights.json` | grifos persistentes |
| `bookmarks.json` | marcadores simples de página por livro |
| `vocabulary.json` | vocabulário salvo para revisão e Anki |
| `history.json` | sessoes de leitura |
| `prefs.json` | preferencias |
| `.window_geometry` | geometria Qt |
| `sync_session.json` | ID do dispositivo e refresh token |
| `book_keys.json` | cache do SHA-256 por livro |

Os arquivos de sincronizacao e suas credenciais nao devem ser commitados.

### Biblioteca

[data/library.py](data/library.py) indexa registros pelo caminho absoluto do
PDF:

```json
{
  "C:/.../livro.pdf": {
    "last_page": 164,
    "last_chunk_idx": 0,
    "total_pages": 393,
    "finished": false,
    "updated_at": 1797128066099
  }
}
```

`last_page` usa indice base zero. A interface apresenta `last_page + 1`.

O progresso e salvo ao navegar, pausar, trocar de livro e fechar. O trecho
local (`last_chunk_idx`) e restaurado na proxima abertura.

[data/_jsonio.py](data/_jsonio.py) grava todos os arquivos JSON de estado por arquivo temporário e substituição atômica (com `RLock` por arquivo e retry para `PermissionError` transitório no Windows). Dados inválidos são preservados em cópia `.corrupted`.

## 12. Identidade do PDF e sincronizacao

[core/book_key.py](core/book_key.py) calcula SHA-256 do conteudo completo do PDF.
O resultado e usado apenas na sincronizacao; a biblioteca continua usando o
caminho local como chave.

[core/firebase_sync.py](core/firebase_sync.py) implementa, via REST:

- login por email/senha;
- refresh de sessao;
- leitura remota;
- escrita remota.

[data/sync.py](data/sync.py) persiste:

- `device_id`;
- `refresh_token`;
- cache de chave SHA-256.

[ui/sync_mixin.py](ui/sync_mixin.py) integra sincronizacao a UI.

O atalho `Ctrl+L` abre o login. O envio atrasado por 1,5 segundo agrupa varias
viradas de pagina. O app tenta um envio final ao fechar, com espera de ate
3 segundos.

No Realtime Database o progresso usa:

```text
users/{uid}/books/{sha256-do-pdf}
```

O documento contem `lastPage`, `finished`, `updatedAt` e `deviceId`.
O documento usa pagina base zero.

Ao abrir o livro, o app consulta o progresso remoto em background. Uma posicao
remota e oferecida somente se:

- pertence a outro `deviceId`;
- a pagina mudou;
- o timestamp remoto e posterior ao `updated_at` local.

O usuario decide se quer ir para a pagina remota.

## 13. Limites da sincronizacao atual

A implementacao atual nao possui:

- outbox offline duravel;
- fila de alteracoes pendentes;
- retentativa automatica futura apos falha de rede;
- sincronizacao de `last_chunk_idx`;
- sincronizacao de grifos, preferencias ou historico;
- regra completa de conflitos por revisao;
- logout/revogacao na interface;
- exclusao sincronizada de dados remotos;
- testes automatizados para os modulos de sincronizacao;
- testes das Realtime Database Security Rules.

Uma falha de envio pode ser perdida fora do ultimo envio ao fechar. O app nao
monitora reconexao nem reenvia pendencias automaticamente.

A comparacao atual usa timestamp remoto/local e nao resolve automaticamente
atualizacoes concorrentes com horarios divergentes. O PDF, caminho local,
texto, grifos e audio nao sao enviados pelo contrato atual.

## 14. Concorrencia

Regras aplicadas pela implementacao:

- a UI roda na thread principal Qt;
- threads de background nao criam nem alteram widgets;
- sinais Qt levam resultados a UI;
- `GenerationGuard` invalida loops de leitura obsoletos;
- `RLock` protege o documento PyMuPDF;
- locks protegem estado compartilhado e cache;
- o fechamento marca `_alive = False`;
- trabalho de rede nao deve bloquear o loop principal;
- o player usa pygame em processador gerenciado pelo app.

Cada troca de livro ou de geracao deve impedir que callbacks antigos alterem o
livro, pagina ou audio que estejam ativos.

## 15. Configuracao

[config.py](config.py) concentra:

- nome e pasta da aplicacao;
- caminhos dos JSON;
- paleta Qt;
- fontes;
- vozes e velocidades edge-tts;
- cores de grifo;
- opacidade dos destaques;
- DPI e limite de pixels da renderizacao;
- margens da pagina.

Os nomes das preferencias nao devem ser duplicados fora de `data/prefs.py`.

## 16. Erros e resiliência

- PDF invalido, protegido ou inexistente usa `PDFOpenError`;
- erros de rede sao registrados e informados na barra de status;
- JSON invalido usa carregamento seguro e backup;
- callbacks obsoletos sao descartados apos troca de livro ou fechamento;
- PyMuPDF fechado impede novas operacoes perigosas no documento;
- uma falha de sincronizacao nao impede leitura local;
- o encerramento tenta preservar última posição e sessão;
- modo foco pede confirmacao antes de fechar.

## 17. Testes e CI

O diretorio `tests/` cobre principalmente:

- persistencia JSON;
- biblioteca;
- progresso;
- grifos;
- preferencias;
- historico;
- renderizacao PDF;
- texto e divisao de trechos;
- duracao;
- reproducao;
- TTS;
- sincronizacao das palavras;
- geracao/cancelamento.

Os testes do modulo Qt/sincronizacao ainda nao cobrem todas as interacoes de UI
e nao existem testes automatizados do Firebase remoto ou das regras.

## 18. Build e distribuicao

Para compilar no Windows:

```bash
python -m pip install -r requirements.txt
python -m pip install pyinstaller
python -m PyInstaller main.spec --noconfirm
```

O resultado atual e:

```text
dist/LerComigo.exe
```

[main.spec](main.spec) configura:

- entrada `main.py`;
- nome `LerComigo`;
- modo sem console;
- icone `assets/book.ico`;
- exclusao de `tkinter` e `customtkinter`;
- dados de idioma do `langdetect`;
- submodulos BeautifulSoup.

`build/` e `dist/` sao artefatos locais e nao devem ser commitados.

## 19. Atalhos

| Atalho | Acao |
|---|---|
| Espaco | Play/pause |
| Setas esquerda/direita | Trecho anterior/proximo |
| Ctrl+seta esquerda/direita | Pagina anterior/proxima |
| Ctrl+F | Buscar |
| Ctrl+H | Alternar modo grifar |
| Ctrl+Z | Desfazer grifo |
| Ctrl+B | Abrir/fechar biblioteca |
| Ctrl+D | Marcar/desmarcar página atual |
| Ctrl+O | Abrir livro |
| Ctrl+L | Login de sincronizacao |
| Ctrl+0 | Resetar zoom |
| Ctrl+Shift+F | Modo foco |
| F1 | Atalhos de teclado |
| Tab | Alternar modo leitura |
| Esc | Fechar popup/busca/dialogo |
| + / - | Zoom |
| Ctrl+roda | Zoom |

## 20. Limitacoes e melhorias

- Biblioteca continua identificada por caminho local.
- Mover ou renomear PDF deixa registros antigos associados ao caminho anterior.
- Hash SHA-256 usa o arquivo completo e custa I/O em PDFs grandes.
- PDFs reexportados podem nao gerar a mesma chave.
- A sincronizacao nao possui outbox/reconexao duravel.
- A segurança remota depende das Realtime Database Security Rules.
- Refresh token fica local em JSON (ofuscado) e precisa ser protegido.
- Busca de grifo pode falhar em layouts irregulares.
- O app abre um unico documento por vez.

Melhorias futuras devem separar identidade da obra, outbox offline,
repositorio remoto, revisao/conflito e interface de conta.

## 21. Glossario

| Termo | Significado |
|---|---|
| Chunk/trecho | Grupo de frases enviado ao TTS. |
| Grifo efemero | Destaque temporario da leitura. |
| Grifo manual | Destaque persistente criado pelo usuario. |
| Word boundary | Limite temporal de cada palavra emitido pelo edge-tts. |
| Book key | Hash SHA-256 usado para associar o mesmo PDF em dispositivos. |
| Base dir | Pasta local usada para os JSON de estado. |
| Ponto PDF | Unidade nativa do PDF usada pela PyMuPDF. |

Documento atualizado em 28/12/2026.
