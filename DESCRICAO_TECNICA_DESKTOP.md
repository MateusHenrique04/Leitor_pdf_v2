# Descricao tecnica — aplicativo desktop Ler Comigo

## 1. Estado atual

O Ler Comigo é um aplicativo desktop que abre livros locais (`.pdf`, `.epub`,
`.mobi`, `.xps`, `.fb2`, `.cbz`), renderiza páginas, extrai texto, narra com
TTS (com cache em disco, download offline e fallback local no Windows),
sincroniza o destaque palavra a palavra e oferece biblioteca, progresso,
grifos, marcadores de página, vocabulário (Anki), busca, sumário, dicionário,
tradutor e modo foco.

A implementacao atual usa Python 3.11+ e PySide6/Qt. Os dados locais sao
persistidos em JSON. Tambem existe uma integracao funcional com Firebase
Authentication e Firebase Realtime Database para sincronizar o progresso entre
instalacoes autenticadas.

## 2. Tecnologias e arquitetura

- **Python 3.11+**.
- **PySide6/Qt** para janela, sinais, controles e interface.
- **PyMuPDF** (`pymupdf`) para abrir, renderizar, extrair e buscar texto em PDFs.
- **Pillow** para representacao de imagens.
- **edge-tts** para gerar o áudio e **pygame** para reproduzi-lo.
- **requests** para dicionario e integracoes REST.
- **BeautifulSoup** e **langdetect** para o dicionario e deteccao de idioma.
- **pytest** e **ruff** para testes e lint.
- **PyInstaller** para gerar o executavel Windows.

Estrutura principal:

| Caminho | Responsabilidade |
|---|---|
| `main.py` | Cria `QApplication`, aplica tema e abre `ui.app.App`. |
| `config.py` | Preferencias padrao, paleta, fontes, vozes, velocidades e caminhos. |
| `ui/app.py` | Compõe a janela, conecta ações, abre livros e coordena o ciclo de vida. |
| `ui/reading.py` | Loop de leitura, navegação por trecho, timeline com confirmação de salto e sincronização da palavra. |
| `ui/page_view.py`, `ui/page_render.py` | Exibição da página (`QGraphicsView`, modos por página e rolagem contínua), ajuste em coluna/largura/página inteira, temas de página (`Original`/`Sépia`/`Escuro`), zoom, pan e camadas de grifo. |
| `ui/library_view.py`, `ui/library_cards.py` | Tela de biblioteca em grade com capas em cache (`.covers/`), card "Continuar lendo" (`Pág. X de Y · %`), renomeação de título, estantes, filtros, ordenação e busca. |
| `ui/topbar.py`, `ui/transport.py` | Barra superior em 3 zonas (contexto/capítulo, navegação centralizada, ferramentas + menu `⋯`) e player em pílula centralizada com play circular e marcadores de capítulo na timeline. |
| `ui/appearance_popup.py`, `ui/highlights_popup.py`, `ui/toc_window.py` | Popovers ancorados à barra superior: menu `Aa` (tema da página, ajuste `Coluna`/`Largura`/`Pág. inteira`, rolagem, zoom e cor do grifo de leitura), grifos manuais e sumário (TOC). |
| `ui/offline_controller.py`, `ui/tools_controller.py` | Controladores desacoplados para download/gerência de áudio offline, estatísticas, vocabulário, atalhos, backup `.zip` e marcadores de página. |
| `ui/search.py`, `ui/dict_popup.py`, `ui/focus_dialog.py`, `ui/stats_dialog.py`, `ui/offline_dialog.py`, `ui/vocabulary_dialog.py`, `ui/shortcuts_dialog.py` | Busca (`Ctrl+F`), popup de dicionário/tradutor, modo foco, estatísticas, livros offline, vocabulário salvo e ajuda de atalhos (`F1`). |
| `ui/collapsible.py`, `ui/widgets.py`, `ui/icons.py`, `ui/theme.py` | Dock superior recolhível, `ClickSlider` com marcadores de capítulo, ícones SVG e QSS/paleta (destaque âmbar; vermelho apenas para erro/perigo). |
| `ui/highlights_mixin.py` | Grifos manuais, destaque da leitura, notas, busca e exportação. |
| `ui/sync_mixin.py` | Login (`Ctrl+L`), consulta remota, envio e aplicação do progresso. |
| `core/pdf_renderer.py`, `core/covers.py` | Abstrai PyMuPDF (renderização, extração, busca, sumário, seleção de palavras) e geração/detecção de capas. |
| `core/tts.py`, `core/tts_cache.py`, `core/offline_audio.py`, `core/player.py`, `core/text.py` | Síntese `edge-tts` (com fallback local Windows), cache LRU em disco, pré-download offline, reprodução `pygame` (MP3/WAV) e segmentação do texto. |
| `core/duration.py`, `core/generation.py`, `core/word_sync.py`, `core/dictionary.py`, `core/translator.py`, `core/http_cache.py`, `core/stats.py` | Linha do tempo estimada, cancelamento por geração, sincronia por palavra, dicionário, tradutor online, cache HTTP e estatísticas. |
| `core/book_key.py` | Calcula e memoiza a chave SHA-256 do livro. |
| `core/firebase_sync.py` | Cliente REST de Firebase Auth e Realtime Database. |
| `data/library.py`, `data/bookmarks.py`, `data/vocabulary.py`, `data/backup.py` | Biblioteca local (estantes e título personalizado), marcadores de página, vocabulário Anki e backup/restauração `.zip`. |
| `data/sync.py`, `data/_secrets.py` | Associa o cliente Firebase aos arquivos locais e protege segredos da sessão. |
| `data/highlights.py`, `data/history.py`, `data/prefs.py` | Grifos (com notas, spans e desfazer), histórico e preferências locais. |
| `data/_jsonio.py` | Leitura, escrita atômica thread-safe (com retry no Windows) e recuperação de JSON. |

`ui/app.py` usa uma composição de mixins (`ReadingMixin`, `HighlightsMixin`,
`SearchMixin`, `DictPopupMixin`, `TocMixin`, `FocusMixin`, `SyncMixin`). Arquivos
em `core/` e `data/` contêm regras independentes da interface.

## 3. Importacao e identificacao dos PDFs

O usuario abre um PDF por `Ctrl+O` ou pelo seletor da biblioteca. O caminho
absoluto do arquivo e usado como chave em `library.json` e `highlights.json`.
O aplicativo nao copia o PDF.

Consequencias:

- Mover ou renomear o PDF cria ou deixa registros associados ao caminho antigo.
- Remover um livro da biblioteca nao apaga o arquivo.
- A biblioteca pode omitir registros cujo caminho nao existe.

Para sincronizacao, o PDF recebe uma chave adicional: o SHA-256 do conteudo.
`book_key_cached()` compara tamanho e data de modificacao antes de reutilizar
o hash salvo em `book_keys.json`. Se o arquivo mudar, o hash precisa ser
calculado novamente. A proposta antiga de substituir toda a chave da biblioteca
por hash nao foi aplicada: a biblioteca continua por caminho local.

## 4. Persistencia local

Os arquivos de estado ficam na pasta definida por `LERCOMIGO_DATA_DIR` (quando
informada), na pasta do executável/script em modo portátil ou quando já há
dados locais graváveis; caso contrário, `config.py` usa `%APPDATA%/LerComigo`
no Windows (mantendo compatibilidade com a pasta legada `Lector` se existir).

Campos observados em `library.json`:

| Campo | Significado |
|---|---|
| `last_page` | Pagina atual; indice interno base zero. |
| `last_chunk_idx` | Trecho atual da segmentacao usada na sessao local. |
| `total_pages` | Quantidade total de paginas. |
| `finished` | Indicador opcional de livro concluido. |
| `updated_at` | Marca local em milissegundos, criada ao salvar a posicao. |

O progresso e salvo ao navegar, reproduzir/pausar, trocar de livro e fechar a
janela. Ao abrir, o registro local restaura pagina e trecho e limita a pagina ao
intervalo do PDF.

Outros arquivos locais:

- `highlights.json`: grifos por caminho e pagina.
- `bookmarks.json`: marcadores simples de pagina por livro.
- `vocabulary.json`: palavras e trechos salvos para revisao e exportacao Anki.
- `history.json`: sessoes com inicio, duracao e nome do livro.
- `prefs.json`: voz, velocidade, volume, zoom, modo de ajuste (`fit_mode`: `coluna` | `largura` | `pagina`), modo de rolagem (`scroll_mode`: `pagina` | `continuo`), tema da página (`page_theme`: `original` | `sepia` | `escuro`), auto-scroll, cor do grifo manual (`highlight_color_label`), cor do grifo de leitura TTS (`reading_highlight_color_label`) e preferências da UI.
- `.window_geometry`: geometria da janela Qt.
- `sync_session.json`: ID do dispositivo e refresh token da conta sincronizada (ofuscado via `data/_secrets.py`).
- `book_keys.json`: cache caminho/tamanho/modificacao/hash SHA-256.

Todos os arquivos JSON principais (`library.json`, `highlights.json`,
`bookmarks.json`, `vocabulary.json`, `history.json`, `prefs.json`,
`sync_session.json` e `book_keys.json`) usam escrita atômica com `RLock` por
arquivo e retry para `PermissionError` transitório no Windows (`data/_jsonio.py`),
preservando cópia `.corrupted` quando um JSON está corrompido. Os arquivos
locais não devem ser publicados em repositórios ou cópias públicas.

## 5. Sincronizacao Firebase implementada

### Componentes

- Firebase Authentication por email/senha, usando a API REST Identity Toolkit.
- Firebase Realtime Database, usando a API REST.
- `Ctrl+L` inicia o login em `ui/sync_mixin.py`.
- `data/sync.py` guarda a sessao em `sync_session.json`.
- `core/book_key.py` calcula a identidade compartilhada por SHA-256.
- `core/firebase_sync.py` usa `requests` e nao depende de SDK Firebase adicional.

O login obtem um ID token e um refresh token. O refresh token e persistido
localmente para restaurar a sessao sem pedir senha novamente. O ID token e
renovado automaticamente antes do vencimento.

### Dados enviados

No path do Realtime Database:

```text
users/{uid}/books/{sha256-do-pdf}
```

Cada documento contem:

```text
lastPage: numero em indice base zero
finished: booleano
updatedAt: timestamp atribuido pelo servidor Firebase
deviceId: identificador gerado para esta instalacao
```

Somente pagina, conclusao e metadados de sincronizacao sao enviados. PDF,
caminho local, URI, texto, audio, grifos, historico e preferencias nao sao
enviados pelo contrato atual.

### Fluxo

1. Ao iniciar uma instalacao, um `deviceId` persistente e criado.
2. `Ctrl+L` autentica o usuario por email/senha.
3. Ao abrir um PDF, o app calcula/localiza sua chave SHA-256.
4. O cliente consulta o progresso remoto em background.
5. O progresso remoto e oferecido ao usuario somente quando:
   - pertence a um `deviceId` diferente;
   - a pagina remota mudou;
   - o timestamp remoto e maior que `library.json.updated_at`.
6. Nessa situacao, o usuario decide se quer ir para a pagina remota.
7. Mudancas locais agendam um envio apos 1,5 segundo para agrupar navegacoes
   rapidas.
8. Ao fechar o app, o app tenta um ultimo envio com espera maxima de 3 segundos.

Ao consultar a posicao remota, a interface cancela temporariamente novos envios
para evitar que o estado local antigo sobrescreva o remoto antes da consulta.

## 6. Limites e riscos da sincronizacao atual

Esta implementacao nao possui:

- outbox/offline duravel para retentativas futuras;
- fila de alteracoes pendentes;
- sincronizacao de `last_chunk_idx`;
- sincronizacao de grifos, preferencias ou historico;
- regra geral de conflito definida por versao/revisao;
- logica de logout ou revogacao pela interface;
- exclusao automatica de dados remotos;
- testes automatizados para os modulos de sincronizacao;
- testes das Realtime Database Security Rules.

Falhas de rede sao registradas na status bar. Se um envio falhar fora do envio
de encerramento, o app nao mantem automaticamente uma pendencia para reenviar
quando a conexao voltar. A consulta ao reconectar ainda nao existe; a proxima
consulta ocorre ao abrir o livro.

A politica atual usa o timestamp remoto e o timestamp local como comparacao.
Isso evita uma simples regressao quando o servidor indica uma posicao mais
recente, mas nao oferece resolucao automatica para atualizacoes concorrentes
ou horarios divergentes. O usuario precisa aceitar ou rejeitar uma posicao
remota diferente ao abrir o livro.

O hash SHA-256 identifica arquivos byte a byte iguais. Arquivos reexportados,
movidos sem mudanca de conteudo ou com metadados alterados podem gerar chaves
iguais ou diferentes conforme o proprio conteudo binario. E necessario
confirmar manualmente a identidade entre obras representadas por arquivos
diferentes.

## 7. Seguranca e privacidade

- Exigir login antes de cada operacao remota valida.
- Configurar Security Rules para restringir
  `users/{uid}/books/{bookKey}` ao `request.auth.uid == uid`.
- Validar tipos, limites e campos permitidos nas regras.
- Proteger o device instalado e o estado local contra acesso nao autorizado.
- Nao versionar `sync_session.json`, `book_keys.json`, refresh tokens ou dados
  privados da biblioteca.
- Nao tratar o hash como prova de titularidade ou identidade da obra.
- Definir uma politica explicita para desativacao da conta, logout, revogacao
  e exclusao remota.

O arquivo `sync_session.json` contem credenciais de sessao persistidas localmente
e nao deve ser distribuido. O JSON nao contem o PDF nem o texto, mas permite
renovar a sessao enquanto o refresh token continuar valido.

## 8. Identidade Android–desktop

O contrato da integracao atual usa como chave compartilhada o SHA-256 do PDF.
Os dispositivos nao compartilham o caminho local nem o ID do dispositivo.

Para haver interoperabilidade, as duas plataformas devem:

1. autenticar no mesmo projeto Firebase e no mesmo UID;
2. calcular a mesma chave SHA-256 sobre os bytes do mesmo PDF;
3. usar `lastPage` como indice base zero;
4. escrever no mesmo path do Realtime Database;
5. reconhecer que `lastChunkIndex` nao faz parte do contrato atual;
6. proteger os dados com Security Rules por UID.

A interoperabilidade depende da implementacao Android usar o mesmo projeto,
chave do livro e formato de documento. Este documento confirma o desktop;
a compatibilidade Android deve ser validada contra o codigo/version atual da
aplicacao mobile.

## 9. Decisoes pendentes

- Implementar outbox duravel e retentativas offline.
- Definir revisao/horario confiavel para concorrencia.
- Adicionar logout e revogacao na interface.
- Adicionar estado visivel de sincronizacao e erros.
- Decidir se `lastChunkIndex` sera parte do contrato.
- Definir o efeito da remocao local sobre dados remotos.
- Definir associacao manual para PDFs diferentes que representam a mesma obra.
- Migrar ou tratar arquivos movidos sem perder progresso.
- Estender o contrato para grifos ou nao sincronizar esse dado.
- Adicionar testes unitarios e testes das Security Rules.
- Automatizar inspecoes de seguranca do refresh token e dos arquivos locais.

## 10. Melhorias futuras

Quando a sincronizacao evoluir, a arquitetura recomendada e separar:

- armazenamento local existente;
- identificacao/associacao de livro;
- repositorio remoto;
- outbox offline;
- politica de conflito;
- interface de login e estado de sincronizacao.

Antes de tratar o app como sincronizado em segundo plano, a falha offline deve
manter uma pendencia duravel. O envio nao deve bloquear a leitura nem depender
do encerramento da janela.

## 11. Arquivos principais consultados

`README.md`, `main.py`, `main.spec`, `config.py`, `requirements.txt`,
`ui/app.py`, `ui/reading.py`, `ui/sync_mixin.py`, `core/book_key.py`,
`core/firebase_sync.py`, `data/library.py`, `data/sync.py`,
`data/_jsonio.py`, `data/highlights.py`, `data/prefs.py`,
`library.json`, `sync_session.json`, `book_keys.json` e `tests/`.

Documento atualizado em 28/12/2026.
