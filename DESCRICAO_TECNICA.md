# Descrição técnica — Lector

## 1. Objetivo

O Lector é um leitor de arquivos PDF para Android, com biblioteca local, leitura página a página e narração do texto. Este documento descreve a implementação móvel existente e uma arquitetura proposta para sincronizar o avanço de leitura entre o aplicativo mobile e uma futura versão desktop usando Firebase.

**Importante:** a versão desktop e a integração com Firebase não estão implementadas neste repositório. A sincronização descrita abaixo é uma proposta técnica, não uma funcionalidade disponível atualmente.

## 2. Estado atual do aplicativo Android

### Tecnologias

- Kotlin e Android SDK; `minSdk` 26, `compileSdk` 34 e Java/Kotlin target 17.
- Jetpack Compose e Material 3 para a interface.
- Room (`lector.db`) para persistir os livros e seu progresso.
- DataStore Preferences (`lector_prefs`) para preferências do aplicativo.
- PdfRenderer e PdfBox-Android para renderização e extração de texto de PDFs.
- Media3/ExoPlayer e MediaSessionService para narração.
- WorkManager para tarefas de download de áudio.
- OkHttp para comunicação usada pela síntese de voz.

Não há dependências Firebase declaradas atualmente nos arquivos Gradle.

### Organização por responsabilidades

- `ui/library/`: biblioteca e apresentação dos livros.
- `ui/reader/`: leitura, renderização, navegação e estado da tela.
- `ui/downloads/`: interface de downloads de áudio.
- `data/`: entidades e acesso a dados locais, repositório, banco Room, índice e preferências.
- `domain/`: regras independentes de interface, como progresso, planejamento de trechos e sincronização de palavras.
- `pdf/`: acesso e renderização do conteúdo PDF.
- `player/`: motor e serviço de narração.
- `download/`: gerenciamento de downloads e cache de áudio.
- `tts/`: comunicação e protocolo de síntese de voz.

A navegação atual alterna entre biblioteca e leitor pela `MainActivity`.

### Persistência local

A entidade `BookEntity`, armazenada em Room, contém:

| Campo | Significado |
|---|---|
| `id` | UUID criado localmente para o registro do livro |
| `uri` | URI local do PDF concedida pelo Storage Access Framework |
| `title` | Título apresentado na biblioteca |
| `totalPages` | Quantidade de páginas |
| `lastPage` | Última página salva, com índice começando em zero |
| `lastChunkIndex` | Índice local do trecho de narração dentro da página |
| `finished` | Indicador de conclusão |
| `addedAt` | Data de inclusão na biblioteca |
| `lastOpenedAt` | Data da última abertura/atualização da posição |

A URI depende do dispositivo e das permissões locais do Android: ela não é uma referência que a versão desktop possa usar. O PDF não é copiado para o Firebase pelo código atual.

A posição é salva ao navegar manualmente e durante a narração. Ao abrir o livro, o leitor restaura `lastPage`; para retomar narração, usa `lastPage` e `lastChunkIndex`. A página usa índice base zero internamente e é exibida ao usuário começando em um. `ReadingProgress` calcula percentual e rótulo de progresso.

As preferências atuais ficam no DataStore e incluem voz, velocidade, restrições de Wi-Fi e carregamento para downloads. Elas não são sincronizadas.

## 3. Requisito de sincronização mobile–desktop

O estado mínimo a sincronizar é o progresso por usuário e por livro:

- identidade estável do livro;
- última página (`lastPage`, base zero);
- trecho de narração (`lastChunkIndex`), se relevante para retomar áudio;
- indicador de conclusão;
- data/hora da atualização;
- identificação do dispositivo que enviou a atualização, útil para resolução de conflitos.

O título e a quantidade de páginas podem ser metadados auxiliares, mas não devem ser usados isoladamente para identificar um livro. Preferências e dados de áudio podem ser avaliados em uma etapa posterior.

### Identificação do livro entre plataformas

O UUID atual é gerado localmente ao adicionar um PDF. Portanto, o mesmo arquivo importado no Android e no desktop pode receber UUIDs diferentes. Não se deve presumir que `BookEntity.id` já seja uma chave compartilhada.

Antes de sincronizar, as duas versões precisam derivar ou receber o mesmo `bookKey`. Opções, em ordem de preferência:

1. Identificador comum de catálogo, quando disponível e confiável.
2. Hash criptográfico do conteúdo do arquivo (por exemplo, SHA-256), calculado localmente em cada plataforma.
3. Associação manual entre registros, caso PDFs equivalentes tenham bytes diferentes.

Título, nome de arquivo e número de páginas podem ajudar na interface de associação, mas são insuficientes para uma correspondência automática segura. PDFs reexportados ou alterados podem ter hashes distintos mesmo representando a mesma obra.

## 4. Arquitetura recomendada com Firebase

### Serviços

- **Firebase Authentication:** autenticar a pessoa e obter um UID estável. Não usar apenas identificadores anônimos do dispositivo se o objetivo é a sincronização entre dispositivos.
- **Cloud Firestore:** armazenar metadados sincronizáveis e posições de leitura em documentos associados ao UID.
- **Persistência local:** manter Room no Android como cache e permitir leitura offline. A versão desktop deve manter seu armazenamento local equivalente.
- **Camada de sincronização:** componente de domínio/dados responsável por observar alterações locais, enviar atualizações e aplicar mudanças remotas. No Android, tarefas adiáveis podem ser executadas com WorkManager; a tela pode sincronizar ao abrir, ao salvar progresso e quando a conexão voltar.

Uma estrutura conceitual no Firestore:

```text
users/{uid}/books/{bookKey}
  title: string                 // metadado opcional
  totalPages: number             // metadado opcional
  createdAt: timestamp           // opcional

users/{uid}/books/{bookKey}/progress/{deviceId}
  lastPage: number               // índice base zero
  lastChunkIndex: number         // índice do trecho na página; opcional
  finished: boolean
  updatedAt: timestamp
  clientUpdatedAt: timestamp     // diagnóstico/ordenação offline, se necessário
  appVersion: string             // opcional
```

Separar progresso por dispositivo preserva as atualizações concorrentes em vez de sobrescrever imediatamente a posição de outro dispositivo. O `deviceId` deve ser um identificador aleatório próprio do aplicativo, não um identificador de hardware. A interface pode selecionar a posição mais recente para retomar e, se houver conflito relevante, oferecer a escolha entre posições.

Se for adotado um único documento de progresso em vez de documentos por dispositivo, definir explicitamente a regra de conflito e cobrir o caso de gravações offline que chegam depois de uma posição mais recente. Um `updatedAt` do cliente pode sofrer diferença de relógio; um timestamp do servidor é confiável após a gravação, mas não representa por si só o momento original de uma edição feita offline. A estratégia precisa ser testada com dois dispositivos e reconexão fora de ordem.

### Fluxo de sincronização

1. O usuário autentica-se no mobile e no desktop com a mesma conta Firebase.
2. Cada plataforma importa/localiza seu PDF e calcula ou associa o `bookKey`.
3. Ao alterar a página ou a posição de narração, a aplicação salva primeiro no armazenamento local.
4. A camada de sincronização registra a alteração pendente e tenta enviá-la ao Firestore. Falha de rede não deve impedir a leitura nem apagar o progresso local.
5. Ao iniciar ou reconectar, o cliente busca as posições remotas daquele usuário e compara os registros locais/remotos segundo a regra de conflito definida.
6. Uma posição remota só é aplicada ao livro local correspondente; não se altera a URI local nem se substitui o arquivo PDF.
7. Uma exclusão da biblioteca deve ter comportamento definido. Se a remoção também precisar refletir entre dispositivos, usar uma exclusão lógica/tombstone sincronizada, em vez de simplesmente apagar o documento local.

### Segurança e privacidade

- Exigir autenticação para ler e escrever dados do usuário.
- Configurar Security Rules para que `users/{uid}` só seja acessível pelo usuário autenticado com o mesmo UID.
- Validar tipos e limites dos campos (por exemplo, página não negativa e compatível com `totalPages` quando conhecido).
- Não colocar credenciais de serviço ou segredos administrativos no aplicativo mobile ou desktop.
- Não enviar o PDF, URI local, texto extraído, áudio baixado ou conteúdo privado ao Firestore sem requisito explícito e consentimento. O escopo proposto sincroniza somente metadados e progresso.
- Considerar regras de retenção e exclusão de dados da conta.

## 5. Pontos de integração no código Android

1. Introduzir um modelo de progresso sincronizável separado do modelo local `BookEntity`, para não expor `uri` ou detalhes internos do Room ao Firestore.
2. Adicionar uma implementação de sincronização Firebase atrás de uma interface no módulo `data/`; manter `BookRepository` como fronteira para a tela e para o domínio.
3. Atualizar o progresso local e marcar a sincronização como pendente no mesmo fluxo de gravação. Para maior resiliência, persistir a fila/outbox localmente em Room, evitando perder alterações se o processo encerrar antes do envio.
4. Sincronizar metadados de progresso, nunca o UUID local como chave compartilhada sem uma etapa explícita de associação.
5. Aplicar atualizações remotas com uma operação local que não as reenvie como se fossem novas alterações locais (ou use origem/revisão para evitar ciclos).
6. Adicionar configuração do Firebase por ambiente e dependências apenas quando a integração for iniciada. Os arquivos atuais não configuram Firebase.
7. Implementar os mesmos campos, semântica de índices e política de conflito no aplicativo desktop.

## 6. Decisões necessárias antes da implementação

- Como identificar obras equivalentes entre arquivos potencialmente diferentes.
- Se a sincronização é automática ou se o usuário pode escolher quando sincronizar.
- Qual posição vence quando mobile e desktop avançam em paralelo ou ficam offline.
- Se sincronizar somente progresso ou também título, biblioteca, preferências e conclusão.
- O que significa “remover livro”: remover apenas do dispositivo ou de todos os dispositivos.
- Qual provedor de autenticação Firebase será usado e como a conta será compartilhada entre plataformas.

## 7. Critérios de aceite sugeridos

- Um avanço salvo no mobile aparece no desktop autenticado na mesma conta, e vice-versa.
- O índice de página é interpretado igualmente nas duas plataformas (zero internamente).
- A posição permanece disponível após reiniciar o aplicativo e durante uso offline.
- Uma falha de rede não bloqueia a leitura nem elimina uma atualização local ainda não enviada.
- Alterações concorrentes e sincronização fora de ordem não causam regressão silenciosa sem uma regra de conflito definida.
- Livros não correspondentes não recebem progresso um do outro.
- As regras Firebase impedem que um usuário acesse ou altere o progresso de outro.
