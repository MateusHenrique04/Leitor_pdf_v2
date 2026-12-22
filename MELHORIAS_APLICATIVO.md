# Análise Profunda e Propostas de Melhoria — Ler Comigo

Data da análise: 22/12/2026

> Complementa o registro histórico de [ANALISE_PROFUNDA.md](ANALISE_PROFUNDA.md),
> trazendo o estado **atual** do repositório (após o redesign PySide6, biblioteca
> em grade e tradutor online) e um catálogo estruturado de melhorias técnicas e
> de produto.

---

## 1. Resumo executivo e estado atual

O **Ler Comigo** é um leitor de PDF desktop em Python + PySide6 com narração
em voz alta (`edge-tts`), destaque sincronizado palavra a palavra, dicionário
interativo, tradutor online, grifos persistentes, biblioteca em grade com capas,
sumário, busca, modo foco e sincronização opcional via Firebase.

### Métricas verificadas em 22/12/2026

| Verificação | Resultado |
|---|---|
| `ruff check .` | ✅ `All checks passed!` (0 erros) |
| `pytest` | ✅ **140 testes passando** em 6,02 s |
| Cobertura (`core/` + `data/`) | **69%** (1460 statements, 450 sem cobertura) |
| Interface (`ui/`) | 0 testes automatizados (`pytest-qt` não instalado) |

### Cobertura dos módulos mais críticos

| Módulo | Cobertura | Observação |
|---|---:|---|
| `core/book_key.py` | **0%** | Hash SHA-256 e cache JSON sem lock |
| `core/firebase_sync.py` | **0%** | REST Auth/RTDB sem testes mockados |
| `data/sync.py` | **0%** | Persistência de sessão sem testes |
| `data/history.py` | **0%** | Escrita ilimitada sem leitura na UI |
| `core/tts.py` | **24%** | Sem timeout em streaming websocket |
| `core/dictionary.py` | **46%** | Scraping HTML e rede |
| `core/translator.py` | **71%** | Bom início, falta cobrir erros HTTP/JSON |
| `data/_jsonio.py` | **74%** | Escrita atômica sem lock |
| `core/player.py` | **75%** | Código morto (`TEMP_DIR`, `_toggle`) |
| `core/pdf_renderer.py` | **81%** | Boa proteção com `RLock` |
| `core/word_sync.py` | **90%** | Bem testado |
| `data/highlights.py` | **91%** | Bem testado |
| `core/duration.py` | **99%** | Excelente |
| `core/text.py` / `data/prefs.py` | **100%** | Excelente |

### Maiores arquivos (concentração de complexidade)

| Arquivo | Linhas |
|---|---:|
| `ui/app.py` | 928 |
| `ui/page_view.py` | 665 |
| `ui/library_view.py` | 644 |
| `core/pdf_renderer.py` | 613 |
| `ui/reading.py` | 390 |
| `ui/dict_popup.py` | 387 |
| `ui/highlights_mixin.py` | 374 |
| `core/dictionary.py` | 396 |
| `core/translator.py` | 287 |
| `data/highlights.py` | 321 |

---

## 2. Bugs, riscos e correções prioritárias

### P0 — Confiabilidade, segurança e integridade de dados

#### 2.1. Persistência JSON sem lock e com `.tmp` fixo
- **Onde:** `data/_jsonio.py`, `data/library.py`, `data/highlights.py`, `data/history.py`, `data/prefs.py`.
- **Problema:** `save_json()` usa sempre `path.with_suffix(path.suffix + ".tmp")` sem lock por arquivo. Módulos como `data/library.py` são chamados tanto pela thread da UI quanto pela thread de leitura (`lib.mark_finished` em `ui/reading.py`), e não há exclusão mútua sobre `_cache` ou escrita em disco.
- **Melhoria:**
  - Criar um `JsonStore` (ou `threading.RLock` por arquivo) em `data/_jsonio.py`.
  - Gerar arquivo temporário único com `tempfile.NamedTemporaryFile(dir=path.parent, delete=False)`.
  - Atualizar o cache em memória **somente após** `save_json()` retornar `True` (evita estado divergente entre memória e disco).

#### 2.2. `data/sync.py` e `core/book_key.py` não usam escrita atômica
- **Onde:** `data/sync.py` (`_persist`), `core/book_key.py` (`book_key_cached`).
- **Problema:** Ambos gravam direto com `write_text()` / `open(..., "w")` sem atomicidade e sem lock. Um crash durante a escrita pode corromper `sync_session.json` ou `book_keys.json`. Além disso, `book_key_cached` usa apenas `(size, int(mtime))` como assinatura.
- **Melhoria:**
  - Reutilizar `load_json` / `save_json` em ambos.
  - Adicionar validação mais forte no cache (ex.: incluir `st_mtime_ns` e/ou hash parcial do início/fim do arquivo).

#### 2.3. Proteção do `refresh_token` e regras do Firebase
- **Onde:** `data/sync.py`, `core/firebase_sync.py`.
- **Problema:** `sync_session.json` já está no `.gitignore`, mas guarda o `refresh_token` em texto plano na pasta do app. Além disso, as regras do Realtime Database não estão versionadas no repositório, e `API_KEY` / `DB_URL` estão fixas no código sem suporte a variáveis de ambiente.
- **Melhoria:**
  - Versionar `database.rules.json` garantindo `auth.uid == uid` e validação de tipos (`lastPage`, `finished`, `updatedAt`, `deviceId`).
  - Opcionalmente usar `keyring` (Windows Credential Manager) para armazenar o `refresh_token`.
  - Permitir sobrescrever `DB_URL` / `API_KEY` via variáveis de ambiente para testes/staging.

---

### P1 — Concorrência, ciclo de vida de threads e estabilidade

#### 2.4. `next_audio_task` não é cancelada em `ui/reading.py`
- **Onde:** `ui/reading.py` (`_read_loop`).
- **Problema:** Quando a geração muda (virada rápida de página, clique na timeline, pausa/troca de livro ou fechamento do app), o `for` faz `break`, mas `next_audio_task` continua sintetizando áudio em segundo plano, desperdiçando banda e CPU.
- **Melhoria:** Envolver o laço em `try ... finally:` e cancelar `next_audio_task` (com `await asyncio.gather(..., return_exceptions=True)`).

#### 2.5. Timeout ausente em `core/tts.py`
- **Onde:** `core/tts.py` (`speak`).
- **Problema:** `async for msg in comm.stream():` não tem `asyncio.wait_for`. Se o websocket do `edge-tts` travar sem encerrar a conexão, o loop de leitura fica parado indefinidamente naquela frase.
- **Melhoria:** Aplicar timeout por chamada (ex.: 20–30 s) ou por chunk recebido, retornando `(b"", [])` com aviso claro no log e na UI.

#### 2.6. Criação excessiva de threads e event loops
- **Onde:** `ui/reading.py`, `ui/search.py`, `ui/dict_popup.py`, `ui/sync_mixin.py`.
- **Problema:** Cada virada de página/frase cria uma nova OS thread e um novo `asyncio.run(...)`. Cada clique em palavra ou busca também cria uma daemon thread avulsa.
- **Melhoria:**
  - Adotar `QThreadPool` (como já é bem feito em `ui/library_view.py`) para busca, dicionário, tradução e sync.
  - Considerar um único worker `asyncio` persistente para o TTS com fila/cancelamento limpo.
  - Rastrear tarefas ativas para encerramento gracioso em `closeEvent`.

#### 2.7. Possível `RuntimeError` em `DictPopup` após fechar
- **Onde:** `ui/dict_popup.py` (`DictPopup._request_translation` / `_fetch_translation`).
- **Problema:** `DictPopup` usa `WA_DeleteOnClose`. Se o usuário fechar o popup enquanto a tradução inline ainda está em andamento, há uma janela de corrida entre a checagem `if self._alive:` na thread de fundo e a destruição do objeto C++ do sinal Qt.
- **Melhoria:** Usar um worker gerenciado ou `QObject` separado (que vive fora do popup) para emitir o resultado com segurança.

#### 2.8. Mutação concorrente de `current_page` no `_read_loop`
- **Onde:** `ui/reading.py` (final do `while` em `_read_loop`).
- **Problema:** Ao terminar uma página, `self.current_page += 1` e `self.current_chunk_idx = 0` são atualizados sem `self._state_lock`.
- **Melhoria:** Proteger a leitura/escrita de `(current_page, current_chunk_idx)` sempre com `self._state_lock` e verificar `self._read_gen.is_current(gen)` dentro do lock.

#### 2.9. Backup em `data/highlights.py` nunca é renovado
- **Onde:** `data/highlights.py` (`_backup`).
- **Problema:** `if src.exists() and not dst.exists(): shutil.copy2(src, dst)` cria `highlights.json.bak` apenas uma vez na vida e nunca mais o atualiza.
- **Melhoria:** Fazer backup rotativo (ex.: manter os últimos 3–5 backups com data ou atualizar sempre que houver migração/limpeza).

#### 2.10. Biblioteca e grifos indexados por caminho absoluto
- **Onde:** `data/library.py`, `data/highlights.py`.
- **Problema:** Diferente da sincronização Firebase (que já usa SHA-256 via `book_key`), a biblioteca e os grifos locais usam o caminho completo do arquivo. Se o usuário mover ou renomear o PDF, perde o vínculo com o progresso e os grifos.
- **Melhoria:** Suportar migração gradual para `book_key` (SHA-256) como ID primário, mantendo `path` apenas como último local conhecido — e oferecer "Localizar arquivo movido" na biblioteca quando um PDF não for encontrado.

---

## 3. Refatoração, arquitetura e dívida técnica

### 3.1. Reduzir o tamanho e acoplamento de `ui/app.py` (928 linhas)
`App` concentra inicialização, layout, atalhos, preferências, biblioteca, cronômetro, sincronização e fechamento, além de 7 mixins que dependem de atributos implícitos em `self`.
- Extrair um dataclass `AppState` / `ReaderSession` para estado de leitura.
- Separar serviços de domínio (`BookController`, `SettingsService`) da janela principal.
- Manter `App` focado em composição de widgets e ligação de sinais.

### 3.2. Eliminar duplicação entre `core/dictionary.py` e `core/translator.py`
Ambos os módulos reimplementam:
- `_SESSION` (`requests.Session`) e `_UA_HEADERS`;
- função `_get()` com tratamento de erro de rede;
- cache LRU com `OrderedDict`, `threading.Lock`, `_NEG_CACHE_TTL = 600.0` e `_CACHE_MAX_SIZE = 500`;
- helper `_try()`.
- **Solução:** Extrair um `core/http_cache.py` (ou `core/net.py`) reutilizado por dicionário, tradutor e até `firebase_sync.py`.

### 3.3. Melhorar `core/firebase_sync.py`
- Reutilizar `requests.Session()` para keep-alive TCP/TLS.
- Proteger `_token()` com lock (evita renovações concorrentes de `id_token`).
- Adicionar retry com backoff exponencial para erros transitórios (`429`, `502`, `503`, timeout).

### 3.4. URL-encoding explícito em `core/dictionary.py`
- Nos caminhos com `requests` em `_lookup_wiktionary_pt` e `_lookup_free_dict`, `word` é interpolada direto na URL (o `urllib.parse.quote` só está no fallback `urllib`). Usar `urllib.parse.quote(word, safe="")` sempre evita problemas com caracteres especiais (`?`, `#`, `/`).

### 3.5. Remover código morto / legado
- **`config.py`:** `_APP_NAME = "Lector"` diverge de `main.py` (`"Ler Comigo"`). O dicionário `FONTS` e `_SYMBOL_FAMILY = "Segoe UI Symbol"` são resquícios do Tkinter e devem ser revisados/removidos se não houver referência.
- **`core/player.py`:** `TEMP_DIR` é importado e criado em `__init__`, mas não é usado (o áudio é tocado via `io.BytesIO`); `self._toggle` também não é utilizado.
- **`ui/app.py`:** `closeEvent` ainda tenta remover `TEMP_DIR`.
- **`core/pdf_renderer.py`:** `prefetch()` e `render_page()` (cache PIL) parecem ser legado da época do Tk, já que o `PageView` Qt usa `render_raw()` (`_raw_cache`). Confirmar uso em testes e remover se não forem mais necessários na produção.

### 3.6. Tipagem forte e schemas
- Criar `TypedDict` ou `@dataclass` para: entrada de biblioteca, grifo, resultado de dicionário, resultado de tradução e resultado de busca.
- Adicionar verificação de tipos (`mypy` ou `pyright`) no CI.

---

## 4. Testes, observabilidade e CI/CD

### 4.1. Aumentar cobertura de testes nos módulos críticos
- **`core/book_key.py`:** hash determinístico, hit/miss de cache, arquivo alterado.
- **`core/firebase_sync.py` e `data/sync.py`:** mocks HTTP para login, restore, refresh de token expirado, push/pull e erro de rede.
- **`core/tts.py`:** mock de `edge_tts.Communicate` cobrindo `WordBoundary`, `NoAudioReceived`, `TimeoutError` e `speech_end`.
- **`data/history.py`:** adição e leitura de sessões.
- **`data/_jsonio.py`:** teste de escrita concorrente com múltiplas threads e falha de disco.

### 4.2. Adicionar testes de UI com `pytest-qt`
- Renderização de `PageView`, zoom, fit modes e troca de tema (`original`, `sepia`, `escuro`).
- Fluxo de abertura de PDF, troca rápida de livros, cancelamento de busca e fechamento com tarefas em andamento.
- Atalhos de teclado (especialmente não interceptar teclas quando `QLineEdit` / `QSpinBox` tem foco).

### 4.3. Observabilidade e logs
- Atualmente `logging.basicConfig(level=logging.INFO)` escreve apenas no console — no `.exe` gerado com `console=False` (`main.spec`), todos os logs são perdidos!
- Adicionar `RotatingFileHandler` em `BASE / "logs" / "lercomigo.log"` e uma opção no menu "Mais" para abrir/exportar o log de diagnóstico (sem nunca logar tokens ou conteúdo do PDF).

### 4.4. Reprodutibilidade de build e CI
- Gerar lockfile de dependências (`requirements.lock.txt` ou `uv.lock`) para evitar quebras silenciosas em atualizações de `PySide6`, `pymupdf` ou `edge-tts`.
- Adicionar `pip check` e matriz de Python (`3.11`, `3.12`) no `.github/workflows/ci.yml`.
- Adicionar um job opcional/release no CI para rodar `pyinstaller main.spec` e validar o executável.
- Revisar `upx=True` em `main.spec` (UPX costuma gerar falsos positivos em antivírus no Windows).

### 4.5. Limite / arquivamento de `history.json`
- `data/history.py` apenas faz `append`. Com anos de uso, o arquivo cresce indefinidamente. Adicionar agregação mensal ou rotação após um limite.

---

## 5. Melhorias de produto e experiência do usuário (UX)

### 5.1. Painel de estatísticas e histórico de leitura
- **Oportunidade de alto valor e baixo esforço:** o app **já coleta** sessões em `history.json` (`start`, `duration`, `seconds`, `book`), mas não há nenhuma interface para vê-las!
- Mostrar: tempo total lido, sequência de dias (streak), livros concluídos e histórico recente por livro (acessível pela biblioteca).

### 5.2. Modo offline e cache de áudio TTS
- Opção de fallback para TTS offline do sistema (`pyttsx3` / Windows SAPI5 / OneCore) quando não houver internet.
- Cache temporário (LRU em disco com limite configurável, ex.: 100 MB) dos últimos MP3 gerados, para que voltar uma frase ou reler uma página não faça nova chamada de rede.
- Botão para "Pré-gerar áudio do capítulo" para leitura offline em viagens.

### 5.3. Evolução do Dicionário e Tradutor
- **Pronúncia:** tocar áudio da palavra no `DictPopup` (API Free Dictionary já retorna URL de áudio para EN/ES; ou usar o próprio `edge-tts` para PT/EN/ES).
- **Seletor de idioma de destino** no `TranslatePopup` (atualmente fixo em `pt-BR`), além de lembrar o último usado.
- **Histórico / Vocabulário:** permitir salvar palavras consultadas numa lista "Meu Vocabulário" (com exportação para Anki/CSV).
- **Dicionário offline** opcional para inglês/português.

### 5.4. Recursos de leitura e navegação
- **Rolagem contínua entre páginas** (modo *continuous scroll*), além do modo página a página atual.
- **Marcadores (bookmarks)** independentes de grifos, com atalho rápido.
- **Auto-detecção e aviso/botão de OCR** (ex.: integração opcional com Tesseract) para PDFs escaneados sem camada de texto.
- **Botão de "Ajustar ao texto / cortar margens"** (crop automático de margens brancas excessivas em PDFs acadêmicos).
- **Tela/modal de atalhos de teclado** (`?` ou `F1`), pois hoje os atalhos só estão documentados no README.

### 5.5. Grifos e exportação
- Além de Markdown, exportar grifos para **JSON**, **CSV** e **HTML** (ou copiar todos para a área de transferência).
- Permitir **desfazer persistente** (ou ao menos aviso antes de "Limpar grifos do livro").
- Permitir **criar tags/categorias** nos grifos (ex.: *Citação*, *Dúvida*, *Importante*) e filtrar por tag.
- **Sincronizar grifos e preferências** no Firebase (hoje apenas página atual e `finished` são sincronizados).

### 5.6. Biblioteca
- **Coleções / estantes / tags** para organizar livros (além do filtro Lidos/Em andamento).
- **Renomear título exibido** e exibir **autor** (lido dos metadados do PDF).
- **Detectar PDF movido/apagado** e oferecer botão "Localizar arquivo".
- **Backup e restauração** de todos os dados (`library.json`, `highlights.json`, `history.json`, `prefs.json`) em um único `.zip`.

### 5.7. Acessibilidade e conforto
- **Temporizador de sono (*Sleep Timer*)** para o TTS (ex.: parar em 15 / 30 / 45 min ou ao fim do capítulo).
- **Controle de brilho/contraste ou temperatura do sépia** no popover `Aa`.
- **Opção de tema claro para a interface** (além do tema escuro atual), já que hoje só a *página* tem tema claro/sépia/escuro.
- **Suporte futuro a EPUB e TXT** (usando o mesmo pipeline de chunks/TTS e um renderizador HTML/QTextDocument ou PyMuPDF, que já abre EPUB nativamente!).

---

## 6. Roadmap sugerido

| Fase | Foco | Itens principais | Impacto |
|---|---|---|---|
| **Curto prazo** (1–2 semanas) | Estabilidade & limpeza | Cancelar `next_audio_task`, timeout em `core/tts.py`, `JsonStore` com lock/temp único, escrita atômica em `sync.py`/`book_key.py`, log em arquivo rotativo, remover código morto (`player.py`, `config.py`). | Alto |
| **Médio prazo** (3–6 semanas) | Qualidade & arquitetura | Extrair `core/http_cache.py`, `requests.Session`/retry no Firebase, `QThreadPool` unificado, testes para módulos 0%–46%, `pytest-qt`, lockfile + build no CI, `database.rules.json`. | Alto |
| **Longo prazo** (evolução) | Produto & UX | Tela de estatísticas (`history.json`), cache/fallback TTS offline, sleep timer, coleções na biblioteca, ID por SHA-256 nos grifos/biblioteca, sync de grifos, suporte a EPUB (via PyMuPDF) e vocabulário/Anki. | Muito alto |

---

## 7. Pontos fortes a preservar

- Separação clara entre `core/`, `data/` e `ui/`.
- Interface PySide6 fluida: cena em pontos PDF, camadas independentes de grifos e renderização em background sem tela branca.
- `PDFRenderer` protegido com `RLock`, LRU de páginas e detecção inteligente de cabeçalhos/rodapés com mascaramento de dígitos (`_skip_key`).
- `GenerationGuard` para evitar que loops antigos escrevam estado obsoleto.
- `ui/library_view.py` já usa `QThreadPool(maxThreadCount=1)` corretamente para gerar capas com PyMuPDF.
- `core/tts.py` usa `boundary="WordBoundary"` e `speech_end()` para eliminar o silêncio residual entre frases.
- CI configurado com `ruff` e `pytest`, e 140 testes rápidos (6 s) já passando.
- Documentação bem cuidada e `.gitignore` protegendo arquivos locais sensíveis (`sync_session.json`, `book_keys.json`).
