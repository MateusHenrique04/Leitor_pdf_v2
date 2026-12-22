# Descrição técnica — Lector

## 1. Objetivo

O Lector é um leitor de arquivos PDF para Android, com biblioteca local, leitura página a página, narração por síntese de voz (on-line e em cache offline), destaque sincronizado por palavra e sincronização do progresso de leitura via Firebase.

Este documento descreve o estado atual da implementação Android presente neste repositório, incluindo a integração já implementada com Firebase Authentication e Firebase Realtime Database para interoperar com a versão desktop.

**Observação:** o código da versão desktop não faz parte deste repositório; aqui reside exclusivamente o aplicativo Android.

## 2. Estado atual do aplicativo Android

### Tecnologias

- Kotlin (`2.0.20`) e Android SDK (`minSdk` 26, `compileSdk` 34, `targetSdk` 34, Java/Kotlin target 17, AGP `8.5.2`).
- Jetpack Compose e Material 3 para a interface, com suporte a tema claro, escuro e automático do sistema (`ThemeMode`).
- Room para persistência local em dois bancos separados:
  - `lector.db` (`LectorDatabase`, versão 2 com `MIGRATION_1_2`) para livros e posições de leitura;
  - `audio.db` (`AudioDatabase`, versão 1) para trechos de áudio offline e estado de downloads.
- DataStore Preferences (`lector_prefs`) para preferências do aplicativo (`voice`, `speed`, `download_wifi_only`, `download_charging_only`, `theme_mode`).
- `SharedPreferences` (`lector_sync`) para sessão de sincronização e identificador local do dispositivo.
- `PdfRenderer` (renderização de páginas) e `PdfBox-Android` (`2.0.27.0`, extração de texto e geometria das palavras).
- Media3/ExoPlayer (`1.4.1`) e `MediaSessionService` (`NarrationService`) para narração em primeiro e segundo plano com controles na notificação.
- WorkManager (`2.9.1`) para downloads de áudio em segundo plano (`BookDownloadWorker`).
- OkHttp (`4.12.0`) para comunicação WebSocket com o serviço de síntese de voz (Edge TTS) e chamadas REST ao Firebase.

Não há dependências de SDKs do Firebase declaradas nos arquivos Gradle (`gradle/libs.versions.toml` e `app/build.gradle.kts`): a integração com Firebase é realizada diretamente por HTTP REST sobre OkHttp.

### Organização por responsabilidades

- `ui/library/`: biblioteca, importação/remoção de PDFs e diálogo de login (`LibraryScreen`, `LibraryViewModel`, `SyncLoginDialog`).
- `ui/reader/`: leitura, renderização em canvas, zoom/pan, destaque de palavras, controles de narração e prompt de sincronização (`ReaderScreen`, `ReaderViewModel`, `PageCanvas`, `PageViewState`).
- `ui/downloads/`: folha inferior de voz, diagnóstico de texto e gerenciamento de downloads offline (`AudioSheet`, `DownloadsViewModel`).
- `ui/theme/`: menu de seleção de tema e acesso às ações de conta da sincronização (`ThemeModeMenu`).
- `data/`: entidades, DAO, repositório, bancos Room, índice em arquivo, chave SHA-256 e preferências (`BookEntity`, `BookDao`, `BookRepository`, `LectorDatabase`, `BookIndexStore`, `BookKey`, `LectorPrefs`), além do subpacote `data/audio/` (`AudioDatabase`, `AudioDao`, `AudioEntities`).
- `domain/`: regras independentes de interface, como progresso (`ReadingProgress`), planejamento de trechos (`ChunkPlanner`, `BookIndexer`, `BookIndexCodec`), limpeza/divisão de texto, sincronização palavra a áudio (`WordSyncEngine`, `WordClock`, `HighlightBuilder`), políticas de renderização/cache (`RenderPolicy`, `RevealPolicy`, `CachePolicy`) e lista de vozes (`Voices`).
- `pdf/`: abertura/renderização (`PdfPageRenderer`), extração de texto (`PdfEngine`) e ferramenta de diagnóstico (`TextProbe`).
- `player/`: motor de narração (`NarrationEngine`) e serviço de mídia (`NarrationService`).
- `download/`: orquestração de downloads paralelos, cache em disco e notificações (`BookDownloader`, `BookDownloadWorker`, `DownloadManager`, `RoomDownloadStore`, `EdgeSynthesizer`, `AudioFiles`, `DownloadNotifications`, `DownloadActionReceiver`).
- `tts/`: cliente WebSocket, DRM e protocolo Edge TTS (`EdgeTtsClient`, `EdgeProtocol`, `EdgeDrm`, `EdgeTransport`, `MiniJson`).
- `sync/`: cliente REST do Firebase (`FirebaseRest`), gerenciador de sincronização (`SyncManager`) e persistência de sessão/dispositivo (`SyncStore`).

A navegação atual alterna entre biblioteca e leitor por estado na `MainActivity`.

### Persistência local

#### Banco da biblioteca (`lector.db`, `LectorDatabase` v2)

A entidade `BookEntity` (tabela `books`, índice único em `uri`) contém:

| Campo | Significado |
|---|---|
| `id` | UUID criado localmente para o registro do livro (usado também pelo cache de índice e áudio) |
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

A URI depende do dispositivo e das permissões persistentes do SAF no Android, não sendo compartilhada com outras plataformas. O arquivo PDF em si não é enviado à nuvem.

A posição é salva via `BookRepository.savePosition` durante a navegação manual (`ReaderViewModel.showPage`) e durante a narração (`NarrationEngine`). Ao abrir o livro, o leitor restaura `lastPage`; ao retomar a narração na mesma página salva, utiliza `lastPage` e `lastChunkIndex`. Internamente, a página usa índice base zero e é exibida ao usuário começando em um (`ReadingProgress`).

#### Cache de índice, áudio offline e preferências

- **Índice de narração (`BookIndexStore`):** gravado atomicamente em `filesDir/index/{bookId}.v{VERSION}.idx` e removido ao excluir o livro.
- **Áudio offline (`audio.db` + `AudioFiles`):** `AudioChunkEntity` indexa trechos por `(bookId, voice, plannerVersion, chunkIndex)` com MP3 em `filesDir/tts/{bookId}/{voz}/{índice}.mp3` e tempos de palavras serializados (`TimingsCodec`); `DownloadJobEntity` acompanha pedidos de download por `(bookId, voice)`.
- **Preferências (`LectorPrefs` em `lector_prefs`):** `voice` (padrão `pt-BR-AntonioNeural`; opções `Antonio`, `Guy` e `Alvaro`), `speed` (0.5x a 2.5x), `download_wifi_only`, `download_charging_only` e `theme_mode` (`SYSTEM`, `LIGHT`, `DARK`).
- **Sessão de sincronização (`SyncStore` em `lector_sync`):** armazena `device_id` (aleatório, formato `android-<8 hex>`), `email` e `refresh_token`. A senha do usuário nunca é persistida.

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

- **Escopo dos dados sincronizados:** apenas `lastPage`, `finished`, `updatedAt` e `deviceId` são enviados/lidos no Realtime Database. `lastChunkIndex`, metadados (`title`, `totalPages`), exclusões de livros, arquivos PDF, áudios baixados e preferências (`LectorPrefs`) permanecem exclusivamente locais.
- **Indicador `finished`:** o campo existe no `BookEntity`, no `BookDao.setFinished` e no payload do `FirebaseRest`, mas atualmente nenhuma ação de interface ou leitor altera `finished` para `true` no app Android.
- **Resiliência offline (outbox):** não há fila persistente em Room nem agendamento via WorkManager para reenviar alterações quando o dispositivo fica offline durante a leitura; se o `PUT` falhar, a posição permanece salva apenas localmente até uma nova mudança de página ou reabertura do livro com conexão.
- **Associação entre arquivos distintos:** se o PDF tiver bytes diferentes entre desktop e Android (ex.: reexportado), o SHA-256 será diferente e não haverá correspondência automática nem interface de associação manual.
- **Configuração e segurança no projeto Firebase:** as regras de segurança do Realtime Database (garantindo acesso restrito a `auth.uid == $uid` e validação de campos/timestamp) devem estar configuradas no console do Firebase. As chaves cliente atuais (`API_KEY` e `DB_URL`) estão definidas em `FirebaseConfig` (`FirebaseRest.kt`).
