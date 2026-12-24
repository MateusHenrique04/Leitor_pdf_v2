# Descrição técnica — Ler Comigo (Lector)

## 1. Objetivo

O **Ler Comigo** (identificador interno `com.lector.app`, anteriormente chamado Lector) é um leitor de arquivos PDF para Android, com biblioteca local organizada em grade ou lista (com capas em miniatura, busca, filtros e estantes), leitura página a página, narração por síntese de voz (on-line e em cache offline), destaque sincronizado por palavra personalizável, tradução offline via ML Kit e sincronização do progresso de leitura via Firebase.

Este documento descreve o estado atual da implementação Android presente neste repositório, incluindo a integração com Firebase Authentication e Firebase Realtime Database para interoperar com a versão desktop.

**Observação:** o código da versão desktop não faz parte deste repositório; aqui reside exclusivamente o aplicativo Android. O nome visível ao usuário (`Ler Comigo`) é centralizado em `app/src/main/res/values/strings.xml` (`@string/app_name`), preservando `com.lector.app`, `LectorDatabase`, `LectorPrefs` e os nomes dos bancos como identificadores internos.

## 2. Estado atual do aplicativo Android

### Tecnologias

- Kotlin (`2.0.20`), KSP (`2.0.20-1.0.25`) e Android SDK (`minSdk` 26, `compileSdk` 34, `targetSdk` 34, Java/Kotlin target 17, AGP `8.5.2`).
- Jetpack Compose (`composeBom` `2024.09.00`) e Material 3 para a interface, com ícone adaptativo (`ic_launcher`, `ic_launcher_round`) e tema personalizado (`LectorTheme`) com suporte a `SYSTEM` (incluindo cores dinâmicas no Android 12+), `LIGHT`, `DARK`, `SEPIA` e `OLED`.
- Room (`2.6.1`) para persistência local em dois bancos separados:
  - `lector.db` (`LectorDatabase`, versão 3 com `MIGRATION_1_2` e `MIGRATION_2_3`) para livros, estantes e posições de leitura;
  - `audio.db` (`AudioDatabase`, versão 1) para trechos de áudio offline e estado de downloads.
- DataStore Preferences (`1.1.1`, arquivo `lector_prefs`) para preferências de narração, download, tema, layout da biblioteca e grifo.
- `SharedPreferences` (`lector_sync`) para sessão de sincronização e identificador local do dispositivo.
- `PdfRenderer` (renderização de páginas e geração de capas em miniatura) e `PdfBox-Android` (`2.0.27.0`, extração de texto e geometria das palavras).
- Media3/ExoPlayer (`1.4.1`) e `MediaSessionService` (`NarrationService`) para narração em primeiro e segundo plano com controles na notificação.
- WorkManager (`2.9.1`) para downloads de áudio em segundo plano (`BookDownloadWorker`).
- OkHttp (`4.12.0`) para comunicação WebSocket com o serviço de síntese de voz (Edge TTS) e chamadas REST ao Firebase.
- Google ML Kit Translate (`com.google.mlkit:translate:17.0.3`) com `kotlinx-coroutines-play-services` (`1.8.1`) para tradução offline sob demanda no dispositivo.

Não há dependências de SDKs do Firebase declaradas nos arquivos Gradle (`gradle/libs.versions.toml` e `app/build.gradle.kts`): a integração com Firebase é realizada diretamente por HTTP REST sobre OkHttp.

### Organização por responsabilidades

- `ui/library/`: biblioteca em grade de capas ou lista detalhada, busca por título, filtros (`Todos`, `Em Leitura`, `Concluídos`, `Offline`), filtro e diálogo de estantes/categorias (`BookshelfDialog`), importação/remoção de PDFs e diálogo de login (`LibraryScreen`, `LibraryViewModel`, `SyncLoginDialog`).
- `ui/reader/`: leitura, renderização em canvas, zoom/pan, destaque de palavras com cantos arredondados e cores/modos configuráveis, controles de narração, submenu de tema, folha de tradução offline e prompt de sincronização (`ReaderScreen`, `ReaderViewModel`, `PageCanvas`, `PageViewState`, `TranslationSheet`).
- `ui/downloads/`: folha inferior com seleção de voz em cartões (`VoiceCardOption`), configuração de modo e cor do grifo, diagnóstico de texto e gerenciamento de downloads offline (`AudioSheet`, `DownloadsViewModel`).
- `ui/theme/`: esquemas de cor (`Light`, `Dark`, `Sepia`, `OLED` e cores dinâmicas no Android 12+ em `LectorTheme`) e menu de seleção de tema/conta de sincronização (`ThemeModeMenu`).
- `data/`: entidades, DAO, repositório, bancos Room, índice em arquivo, chave SHA-256 e preferências (`BookEntity`, `BookDao`, `BookRepository`, `LectorDatabase`, `BookIndexStore`, `BookKey`, `LectorPrefs`), além do subpacote `data/audio/` (`AudioDatabase`, `AudioDao`, `AudioEntities`).
- `domain/`: regras independentes de interface, como progresso (`ReadingProgress`), planejamento de trechos (`ChunkPlanner`, `BookIndexer`, `BookIndexCodec`), limpeza/divisão de texto, sincronização palavra a áudio (`WordSyncEngine`, `WordClock`, `HighlightBuilder`), políticas de renderização/cache (`RenderPolicy`, `RevealPolicy`, `CachePolicy`), tradução offline (`MlKitTranslator`, `TranslationUiState`) e lista de vozes (`Voices`).
- `pdf/`: abertura/renderização (`PdfPageRenderer`), geração e cache de capas (`BookCoverProvider`), extração de texto (`PdfEngine`) e ferramenta de diagnóstico (`TextProbe`).
- `player/`: motor de narração (`NarrationEngine`) e serviço de mídia (`NarrationService`).
- `download/`: orquestração de downloads paralelos, cache em disco e notificações (`BookDownloader`, `BookDownloadWorker`, `DownloadManager`, `RoomDownloadStore`, `EdgeSynthesizer`, `AudioFiles`, `DownloadNotifications`, `DownloadActionReceiver`).
- `tts/`: cliente WebSocket, DRM e protocolo Edge TTS (`EdgeTtsClient`, `EdgeProtocol`, `EdgeDrm`, `EdgeTransport`, `MiniJson`).
- `sync/`: cliente REST do Firebase (`FirebaseRest`), gerenciador de sincronização (`SyncManager`) e persistência de sessão/dispositivo (`SyncStore`).

A navegação atual alterna entre biblioteca e leitor por estado na `MainActivity`.

### Persistência local

#### Banco da biblioteca (`lector.db`, `LectorDatabase` v3)

A entidade `BookEntity` (tabela `books`, índice único em `uri`) contém:

| Campo | Significado |
|---|---|
| `id` | UUID criado localmente para o registro do livro (usado também pelo cache de índice, capas e áudio) |
| `uri` | URI local do PDF concedida pelo Storage Access Framework |
| `title` | Título apresentado na biblioteca (derivado do nome do arquivo via `BookTitle`) |
| `totalPages` | Quantidade de páginas |
| `lastPage` | Última página salva, com índice começando em zero |
| `lastChunkIndex` | Índice local do trecho de narração dentro da página |
| `finished` | Indicador de conclusão |
| `addedAt` | Data de inclusão na biblioteca (epoch ms) |
| `lastOpenedAt` | Data da última abertura/atualização (epoch ms) |
| `bookKey` | Hash SHA-256 do conteúdo do PDF em hexadecimal minúsculo (`null` até ser calculado) |
| `positionUpdatedAt` | Timestamp local (ms, default `0`) da última gravação de posição (`updatePosition`) |
| `bookshelf` | Estante/categoria atribuída localmente ao livro (`null` se não houver; adicionada na `MIGRATION_2_3`) |

A URI depende do dispositivo e das permissões persistentes do SAF no Android, não sendo compartilhada com outras plataformas. O arquivo PDF em si não é enviado à nuvem.

A posição é salva via `BookRepository.savePosition` durante a navegação manual (`ReaderViewModel.showPage`) e durante a narração (`NarrationEngine`). Ao abrir o livro, o leitor restaura `lastPage`; ao retomar a narração na mesma página salva, utiliza `lastPage` e `lastChunkIndex`. Internamente, a página usa índice base zero e é exibida ao usuário começando em um (`ReadingProgress`).

#### Cache de índice, capas, áudio offline e preferências

- **Índice de narração (`BookIndexStore`):** gravado atomicamente em `filesDir/index/{bookId}.v{VERSION}.idx` e removido ao excluir o livro.
- **Capas em miniatura (`BookCoverProvider`):** a primeira página de cada PDF é renderizada em PNG (~240 px de largura) e armazenada em `cacheDir/covers/{bookId}.png` para exibição na biblioteca.
- **Áudio offline (`audio.db` + `AudioFiles`):** `AudioChunkEntity` indexa trechos por `(bookId, voice, plannerVersion, chunkIndex)` com MP3 em `filesDir/tts/{bookId}/{voz}/{índice}.mp3` e tempos de palavras serializados (`TimingsCodec`); `DownloadJobEntity` acompanha pedidos de download por `(bookId, voice)`.
- **Preferências (`LectorPrefs` em `lector_prefs`):**
  - `voice`: padrão `pt-BR-AntonioNeural`; 5 vozes em `Voices` — `Antonio` (`pt-BR`), `Guy` (`en-US`), `Alvaro` (`es-ES`), `Killian` (`de-DE`) e `Katja` (`de-DE`);
  - `speed`: velocidade de narração (0.5x a 2.5x);
  - `download_wifi_only` e `download_charging_only`: restrições para downloads em segundo plano;
  - `theme_mode`: `SYSTEM`, `LIGHT`, `DARK`, `SEPIA` ou `OLED`;
  - `library_layout_mode`: `GRID` (padrão) ou `LIST`;
  - `highlight_mode`: `CHUNK_AND_WORD` (padrão) ou `WORD_ONLY`;
  - `highlight_color`: `AMBER` (padrão), `BLUE`, `GREEN` ou `RED`.
- **Sessão de sincronização (`SyncStore` em `lector_sync`):** armazena `device_id` (aleatório, formato `android-<8 hex>`), `email` e `refresh_token`. A senha do usuário nunca é persistida.

### Tradução offline (ML Kit)

- Acionada no leitor pelo botão de tradução na barra superior (`ReaderScreen` → `openTranslationDialog`) ou pelo toque em uma palavra na página (`translateWordAt`).
- `MlKitTranslator` usa o cliente do ML Kit Translate (`Translation.getClient`), baixa automaticamente o modelo do par de idiomas sob demanda (`downloadModelIfNeeded`) e realiza a tradução em `Dispatchers.IO`.
- `TranslationSheet` exibe seleção de idiomas de origem/destino, campo editável com rolagem vertical, estado de carregamento, erro ou resultado traduzido.

## 3. Sincronização mobile–desktop (implementação atual com Firebase)

### Identificação do livro entre plataformas

Como `BookEntity.id` é um UUID gerado localmente ao importar o PDF, o mesmo arquivo no Android e no desktop teria IDs distintos. Para identificar o mesmo livro nas duas plataformas:

- `BookKey.compute` lê o stream do PDF via `ContentResolver` e calcula o **SHA-256** do arquivo em hexadecimal minúsculo.
- `BookRepository.ensureBookKey` calcula essa chave na primeira operação de sincronização daquele livro e a grava em `BookEntity.bookKey` para evitar recálculo nas execuções seguintes.

PDFs equivalentes com bytes idênticos produzem o mesmo `bookKey` entre Android e desktop; arquivos reexportados com bytes diferentes geram chaves distintas (não há associação manual implementada).

### Serviços e estrutura no Firebase

A sincronização implementada em `sync/` usa duas APIs REST do Firebase diretamente via OkHttp (`FirebaseRest`), configuradas em `FirebaseConfig`:

1. **Firebase Authentication (REST):**
   - Login por e-mail e senha via `identitytoolkit.googleapis.com/v1/accounts:signInWithPassword`.
   - Renovação automática de `idToken` via `securetoken.googleapis.com/v1/token` usando o `refreshToken` salvo no `SyncStore`.
   - Não há tela de criação de conta no app Android; espera-se a mesma conta já utilizada no aplicativo desktop.

2. **Firebase Realtime Database (REST):**
   - Estrutura de nó único por usuário e `bookKey`:

```json
users/{uid}/books/{bookKey}: {
  "lastPage": 0,
  "finished": false,
  "updatedAt": 1700000000000,
  "deviceId": "android-1a2b3c4d"
}
```

- `lastPage`: inteiro base zero (mesma convenção do desktop).
- `finished`: booleano de conclusão.
- `updatedAt`: preenchido no envio com o server timestamp do Realtime Database (`{".sv": "timestamp"}`).
- `deviceId`: identificador aleatório próprio da instalação (`SyncStore.deviceId`).

### Fluxo implementado no código Android

1. **Autenticação na biblioteca:** no menu de três pontos (`ThemeModeMenu`) da `LibraryScreen`, o usuário pode entrar com e-mail e senha (`SyncLoginDialog` → `LibraryViewModel.syncLogin` → `SyncManager.login`) ou desconectar (`syncLogout`).
2. **Retenção inicial ao abrir o livro (`hold`):** quando `ReaderViewModel` abre um livro e `sync.isLoggedIn` é verdadeiro, `startSyncCheck` chama `sync.hold(bookId)` para bloquear envios locais enquanto consulta a nuvem, evitando que uma posição local antiga sobrescreva uma leitura mais recente do outro aparelho.
3. **Consulta e resolução de conflito (`fetchRemoteIfNewer`):** `SyncManager.fetchRemoteIfNewer` busca `users/{uid}/books/{bookKey}.json` e só retorna um `RemoteProgress` quando todas as condições são atendidas:
   - `remote.deviceId != store.deviceId` (a atualização veio de outro dispositivo);
   - `remote.lastPage >= 0` e `remote.lastPage != book.lastPage`;
   - `remote.updatedAt > book.positionUpdatedAt`.
4. **Prompt na tela de leitura:** se houver posição remota mais recente, `ReaderScreen` exibe um `AlertDialog` informando a página (em base 1) salva no outro aparelho:
   - **Ir para lá (`acceptRemote`):** libera o `hold` sem publicar, navega para a página remota (`goTo`), atualiza o Room local e dispara o envio normalmente.
   - **Ficar aqui (`declineRemote`):** libera o `hold` com `publish = true`, enviando imediatamente a página local para prevalecer na nuvem.
   - **Sem novidade remota:** libera o `hold` com `publish = true`.
   - **Falha na consulta (ex.: sem internet):** o `hold` permanece ativo durante a leitura para não sobrescrever a posição remota às cegas, sendo liberado sem publicação no `onCleared()`.
5. **Envio automático durante a leitura e narração:** toda gravação em `BookRepository.savePosition` aciona `SyncManager.onPositionSaved(bookId, page)`. O gerenciador aplica debounce de 2 segundos (`DEBOUNCE_MS = 2_000L`), ignora páginas repetidas em relação ao último envio em memória (`lastSentPage`), garante `bookKey` e sessão válida e executa `PUT` em segundo plano (`Dispatchers.IO`). Erros de rede registram aviso em log sem interromper a leitura nem perder o progresso local.

## 4. Limitações atuais e pontos pendentes

- **Escopo dos dados sincronizados:** apenas `lastPage`, `finished`, `updatedAt` e `deviceId` são enviados/lidos no Realtime Database. `lastChunkIndex`, `bookshelf`, metadados (`title`, `totalPages`), exclusões de livros, capas em cache, arquivos PDF, áudios baixados e preferências (`LectorPrefs`) permanecem exclusivamente locais.
- **Indicador `finished`:** o campo existe no `BookEntity`, no `BookDao.setFinished`, no filtro `Concluídos` da biblioteca e no payload do `FirebaseRest`, mas atualmente nenhuma ação de interface ou leitor altera `finished` para `true` no app Android.
- **Resiliência offline (outbox):** não há fila persistente em Room nem agendamento via WorkManager para reenviar alterações quando o dispositivo fica offline durante a leitura; se o `PUT` falhar, a posição permanece salva apenas localmente até uma nova mudança de página ou reabertura do livro com conexão.
- **Associação entre arquivos distintos:** se o PDF tiver bytes diferentes entre desktop e Android (ex.: reexportado), o SHA-256 será diferente e não haverá correspondência automática nem interface de associação manual.
- **Configuração e segurança no projeto Firebase:** as regras de segurança do Realtime Database (garantindo acesso restrito a `auth.uid == $uid` e validação de campos/timestamp) devem estar configuradas no console do Firebase. As chaves cliente atuais (`API_KEY` e `DB_URL`) estão definidas em `FirebaseConfig` (`FirebaseRest.kt`).
