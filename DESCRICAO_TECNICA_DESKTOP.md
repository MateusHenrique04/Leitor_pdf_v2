# Descrição técnica — aplicativo desktop Ler Comigo

## 1. Objetivo e estado atual

O Ler Comigo é um aplicativo desktop para abrir PDFs, exibir suas páginas,
extrair texto e narrá-lo com destaque sincronizado. Também oferece biblioteca
local com retomada de leitura, grifos, busca, sumário, dicionário e preferências.
O código atual é Python com interface PySide6/Qt; `main.spec` configura o
empacotamento com PyInstaller.

A persistência do desktop é local, em arquivos JSON. Não há autenticação,
backend de conta ou sincronização Firebase implementados no código desktop.
O uso de rede que já existe está ligado a serviços como síntese de voz e
consultas de dicionário, não à sincronização da biblioteca.

O arquivo `DESCRICAO_TECNICA.md` do projeto Android estava acessível em um
diretório adjacente e foi consultado como referência. Ele descreve Room,
`BookEntity` e o progresso Android, mas também deixa explícito que Firebase
não está implementado no Android; a arquitetura Firebase ali é uma proposta.
O documento mobile define `lastPage` com índice base zero, `lastChunkIndex`,
`finished`, UUID local e URI local. Esta descrição preserva essa distinção
entre modelo existente e proposta.

## 2. Tecnologias e estrutura

- **Python 3.11 ou superior**, conforme o README.
- **PySide6/Qt** para janela, controles, sinais e interface.
- **PyMuPDF** (`pymupdf`) para abrir, renderizar e extrair conteúdo dos PDFs.
- **Pillow** para representação de imagens.
- **edge-tts** e **pygame** para síntese e reprodução de áudio.
- **requests**, **BeautifulSoup** e **langdetect** para os backends de
  dicionário e detecção de idioma.
- **pytest** e **ruff** para testes e lint; **PyInstaller** para empacotamento.

Responsabilidades principais:

| Caminho | Responsabilidade |
|---|---|
| `main.py` | Inicializa o `QApplication`, tema e janela `ui.app.App`. |
| `config.py` | Define preferências padrão, constantes visuais e caminhos dos dados. |
| `ui/app.py` | Compõe a janela principal; conecta os componentes, carrega livros, coordena navegação e encerramento. |
| `ui/sidebar.py` | Interface da biblioteca, seleção de PDFs e exibição do progresso/conclusão. |
| `ui/reading.py` | Loop de narração, avanço por página/trecho e salvamento da posição durante a leitura. |
| `ui/viewer.py`, `ui/page_view.py` | Exibição da página, navegação visual, zoom e interação com o documento. |
| `ui/highlights_mixin.py` | Criação, remoção e exportação dos grifos. |
| Outros módulos em `ui/` | Busca, dicionário, sumário, controles, painel de ajustes, foco e tema. |
| `core/pdf_renderer.py` | Abstrai PyMuPDF para renderização, extração, busca e leitura de páginas. |
| `core/tts.py`, `core/player.py`, `core/text.py` | Síntese, reprodução e divisão do texto em trechos de leitura. |
| `data/library.py` | Persistência local da biblioteca e do progresso por caminho de PDF. |
| `data/history.py` | Persistência local das sessões de leitura. |
| `data/highlights.py`, `data/prefs.py` | Persistência local de grifos e preferências. |
| `data/_jsonio.py` | Leitura e escrita JSON; gravação via arquivo temporário e substituição atômica. |
| `tests/` | Testes automatizados, incluindo os módulos de dados e do renderizador. |

`DOCUMENTACAO_TECNICA.md` é uma documentação preexistente, mas descreve a
arquitetura anterior em Tkinter/CustomTkinter. Para a versão atual, os módulos
e dependências listados acima foram conferidos diretamente no código e nos
arquivos de configuração.

## 3. Importação, identificação e armazenamento dos PDFs

O usuário escolhe um arquivo pelo diálogo de abertura de PDF do Qt (também
acessível por `Ctrl+O`). O caminho retornado é registrado na biblioteca e
passado diretamente a `PDFRenderer`, que abre o arquivo com PyMuPDF.

**O PDF não é copiado pelo aplicativo.** A biblioteca guarda o caminho local
absoluto como chave do registro; o renderizador lê o arquivo nesse caminho.
Consequentemente, o arquivo precisa continuar acessível no mesmo caminho para
ser reaberto. A lista da biblioteca omite registros cujo caminho não existe.
Remover um livro da biblioteca não apaga o arquivo PDF, mas remove o registro
da biblioteca e os grifos associados àquele caminho.

O identificador desktop atual é, portanto, um caminho local, não uma chave
portável entre dispositivos. O exemplo de `library.json` confirma esse
formato. Uma proposta existente em `docs/propostas/02-chave-biblioteca-por-hash.md`
discute substituir o caminho por hash, mas está marcada como aguardando
aprovação e **não está implementada**.

Os JSON da aplicação são colocados na pasta do executável/script quando
gravável; se não for possível gravar ali, `config.py` tenta uma pasta de dados
do usuário (por exemplo, `%APPDATA%/Lector` no Windows). Isso é localização
de estado do aplicativo, não armazenamento ou cópia dos PDFs.

## 4. Salvamento e restauração do progresso

`data/library.py` mantém um objeto indexado pelo caminho local. Os campos
observados em `library.json` são:

| Campo | Significado |
|---|---|
| `last_page` | Página atual/última salva; índice interno baseado em zero. |
| `last_chunk_idx` | Índice do trecho de texto da página usado para retomar a narração. |
| `total_pages` | Total de páginas obtido ao abrir o documento. |
| `finished` | Indicador de livro marcado como concluído. Opcional até ser definido. |

O registro é inicializado com `last_page: 0`. A posição é salva ao mostrar uma
página, durante a navegação/leitura e ao salvar a sessão no encerramento ou
quando a narração é pausada. Ao abrir o livro, `ui/app.py` restaura
`last_page` e `last_chunk_idx`, limita a página ao intervalo do PDF e começa
o loop de leitura nessa posição. A interface exibe a página ao usuário
começando em um (`current_page + 1`); internamente, PyMuPDF e a aplicação usam
índice zero. Isso corresponde à semântica `lastPage` do Android.

O progresso não contém atualmente data/hora de atualização, identificador de
dispositivo, UUID compartilhado ou estado de sincronização pendente. O campo
de trecho também é um detalhe local: para retomada entre versões, é preciso
confirmar que os algoritmos de divisão do texto geram trechos compatíveis;
sincronizar somente página é mais interoperável.

As gravações JSON passam por `data/_jsonio.py`, que usa arquivo temporário e
substituição do destino, registra erros e preserva cópia de JSON corrompido.
O histórico separado guarda início, duração, segundos e nome do livro; não é
uma identidade de livro nem uma fonte de posição. Preferências e grifos também
são locais e não fazem parte do progresso mínimo.

## 5. Firebase e integrações: implementado versus proposto

### Implementado

- Persistência local em JSON, sem conta de usuário.
- Abertura direta de arquivos locais.
- Integrações de rede para síntese de voz e dicionário, conforme os módulos e
  dependências existentes.

### Não implementado

- Firebase Authentication, Firestore, regras de segurança Firebase ou
  credenciais/configuração Firebase.
- Envio ou recepção de progresso entre desktop e Android.
- Fila de alterações offline, estado pendente de sincronização ou resolução
  de conflitos entre dispositivos.
- Identificador comum de livro ou cálculo de hash no desktop.

O documento mobile consultado também informa que o aplicativo Android ainda
usa Room e não declara dependências Firebase. Assim, a sincronização abaixo é
uma proposta de integração para as duas plataformas, não uma funcionalidade
já disponível.

## 6. Proposta de sincronização desktop–Android via Firebase

### Identidade da conta

As duas aplicações devem autenticar a pessoa no Firebase Authentication e
usar o mesmo UID como fronteira de acesso. Não se deve associar progresso a
uma conta anônima ou identificador exclusivo do dispositivo se a meta é
compartilhar entre desktop e Android. Cada instalação pode ter um `deviceId`
aleatório próprio do aplicativo, sem usar identificadores de hardware.

### Dados

Sincronizar somente os dados necessários à retomada:

- `bookKey`: chave compartilhada do livro, definida conforme a seção 7;
- `lastPage`: página em índice base zero;
- `finished`: conclusão, com comportamento de atualização definido;
- `updatedAt` e, para operações feitas offline, horário/revisão local de
  origem;
- `deviceId` e, opcionalmente, `appVersion`, para rastreio e diagnóstico;
- `lastChunkIndex`/`last_chunk_idx` apenas se houver contrato compatível
  entre os algoritmos de segmentação das duas plataformas.

`totalPages` e título podem ser metadados auxiliares, mas não identificadores.
Não sincronizar preferências, histórico, grifos ou áudio sem uma decisão de
escopo separada.

### Modelo e fluxo online/offline

Uma estrutura compatível com a proposta mobile é manter documentos de
progresso por instalação, em vez de sobrescrever imediatamente a posição de
outro dispositivo:

```text
users/{uid}/books/{bookKey}/progress/{deviceId}
  lastPage: number
  lastChunkIndex: number       // opcional
  finished: boolean
  updatedAt: timestamp        // atribuído pelo servidor após sincronização
  clientUpdatedAt: timestamp  // horário local da alteração, sujeito a desvio
  revision: number             // sequência crescente local, se adotada
  appVersion: string           // opcional
```

Fluxo recomendado:

1. Após login, o cliente consulta apenas os dados sob o UID autenticado e
   associa livros locais a um `bookKey`.
2. Ao avançar, salva primeiro no armazenamento local existente. A leitura não
   deve depender de conectividade.
3. Persiste a alteração como pendente numa outbox local durável. O desktop
   atual ainda não tem essa outbox; ela precisará ser adicionada.
4. Envia as alterações pendentes ao Firestore quando houver conexão, com
   retentativas e gravações idempotentes. Uma falha de rede mantém a posição
   local e não interrompe a leitura.
5. Ao iniciar ou reconectar, recebe as posições remotas do mesmo `bookKey` e
   atualiza o estado local sem tratar uma atualização remota como nova
   alteração local a reenviar.
6. Um livro com correspondência não confirmada não recebe posição remota.
   PDFs, caminhos locais e URIs permanecem locais.

### Conflitos

As versões devem combinar uma política documentada com preservação das
alterações concorrentes. Manter um registro por dispositivo evita perder
imediatamente a posição anterior. A interface pode sugerir a posição
sincronizada mais recente e oferecer escolha quando houver avanço divergente.
Não se deve usar apenas o relógio do cliente como ordem definitiva: pode haver
desvio de relógio, e uma alteração offline pode chegar ao servidor depois de
uma alteração mais nova feita em outro dispositivo. `updatedAt` do servidor
ordena recebimentos, não necessariamente o instante original da ação offline.

Uma regra inicial segura é não sobrescrever silenciosamente uma alteração
local pendente; comparar revisões/horários disponíveis, manter os candidatos
por dispositivo e pedir decisão quando não for possível estabelecer uma ordem
confiável. A regra final (incluindo como `finished` combina com posições
anteriores) continua sendo decisão de produto e precisa ser testada com
sincronização fora de ordem.

## 7. Compatibilidade de identidade do livro entre plataformas

Os identificadores atuais não são compartilháveis por si só:

- **Desktop:** caminho absoluto do PDF usado como chave do registro.
- **Android:** `BookEntity.id` é UUID gerado localmente; `uri` é a URI local
  concedida pelo Storage Access Framework.

Os dois valores variam por dispositivo/instalação e não devem ser enviados
como `bookKey`. O título, nome do arquivo e número de páginas também não são
suficientes para identificar a mesma obra com segurança.

Opções para criar a associação:

1. **Identificador de catálogo comum**, se futuramente houver uma fonte
   confiável usada pelas duas plataformas.
2. **Hash criptográfico do conteúdo**, por exemplo SHA-256 calculado
   localmente em ambos os dispositivos. PDFs byte a byte idênticos geram a
   mesma chave, sem enviar o arquivo; PDFs reexportados, com metadados
   alterados ou conteúdo diferente podem gerar hashes distintos embora sejam
   a mesma obra. Calcular o hash integral também tem custo de leitura e deve
   ser feito em segundo plano. Hash parcial é mais rápido, mas aumenta o
   risco de colisão/identificação errada.
3. **Associação manual** de registros locais ao mesmo `bookKey`, útil para
   edições/arquivos diferentes da mesma obra. Deve haver confirmação e uma
   forma de desfazer ou corrigir a associação.

Um hash também pode revelar correspondência com um arquivo conhecido; é
metadado sensível em alguns contextos. Calcule-o localmente, não o trate como
prova de titularidade e avalie consentimento/privacidade antes de armazená-lo
na nuvem. A proposta local de chave por hash está pendente e não implementa
nem hash integral nem associação.

## 8. Segurança e privacidade

- Requerer usuário autenticado para qualquer leitura/escrita na nuvem.
- Configurar Security Rules para restringir `users/{uid}` ao UID da sessão
  (`request.auth.uid == uid`) e validar tipos, limites de página e campos
  permitidos.
- Não incluir credenciais administrativas ou chaves privadas no aplicativo.
  Validar também a configuração de autenticação e o fluxo de sessão no
  cliente desktop.
- Sincronizar somente progresso e metadados estritamente necessários.
- Não enviar PDF, URI/caminho local, texto extraído, áudio ou grifos privados
  ao Firebase sem necessidade explícita, consentimento informado e controles
  de privacidade correspondentes.
- Definir como revogar sessão e excluir dados remotos quando a conta ou a
  sincronização for desativada. Uma remoção local da biblioteca não deve
  apagar dados remotos sem uma política explícita; se a exclusão sincronizar,
  usar tombstone/versionamento para impedir que clientes offline recriem
  silenciosamente o registro.

## 9. Integrações necessárias e decisões pendentes

### Trabalho necessário no desktop

1. Definir/configurar Firebase Authentication e dependências do cliente;
   adicionar fluxo de login, logout e tratamento de expiração de sessão.
2. Introduzir um modelo remoto de progresso separado dos registros locais,
   sem serializar caminho de arquivo ou outros dados locais.
3. Definir e persistir `bookKey`/associações locais; migrar ou associar os
   registros atuais identificados por caminho sem perder progresso.
4. Adicionar repositório/serviço de sincronização e outbox durável, ligado
   aos pontos de salvamento em `ui/app.py` e `ui/reading.py`.
5. Implementar leitura/aplicação de progresso remoto sem ciclos de reenvio,
   validação de limites e retentativas offline.
6. Implementar apresentação e escolha de conflitos, estado de sincronização
   e mensagens de erro compreensíveis.
7. Testar integração com regras Firebase e documentar logout, revogação,
   remoção e retenção.

O Android também precisará da camada Firebase descrita no documento mobile,
um modelo remoto separado de `BookEntity`, outbox/estado pendente em Room e
aplicação de atualizações sem ciclos.

### Decisões antes de implementar

- Estratégia de identidade do livro: catálogo, SHA-256 integral ou associação
  manual; política para PDFs duplicados, reexportados e movidos.
- Provedor e experiência de autenticação, recuperação de conta e logout.
- Sincronização automática ou iniciada pelo usuário, incluindo estados e
  notificações de erro.
- Se `lastChunkIndex` é interoperável ou deve ser omitido do contrato comum.
- Política determinística para conflitos, modo offline e relógios divergentes.
- Se sincronizar somente progresso e conclusão ou também biblioteca,
  preferências, grifos e histórico.
- Efeito da remoção de livro no outro dispositivo e na nuvem.
- Modelo de migração do JSON existente e compatibilidade entre versões.

## 10. Critérios de aceite

1. Uma conta autenticada no Android e no desktop acessa o mesmo progresso;
   uma conta diferente não consegue ler nem alterar esses dados.
2. Avançar no Android e sincronizar atualiza o desktop para o livro
   corretamente associado, e o fluxo inverso também funciona.
3. `lastPage` mantém índice zero nas duas plataformas; a interface apresenta
   a numeração iniciando em um, sem deslocamento de página.
4. O progresso local sobrevive ao reinício e pode ser atualizado offline;
   ao reconectar, as alterações pendentes são enviadas sem bloquear leitura
   nem causar duplicação/perda.
5. Falhas e sincronizações fora de ordem não causam regressão silenciosa:
   a regra de conflito é exercitada com avanços concorrentes, relógio
   divergente e reconexão posterior.
6. O progresso não é aplicado a PDFs sem associação confirmada. Hashes iguais
   para o mesmo arquivo byte a byte são reconhecidos nas duas plataformas;
   versões diferentes exigem correspondência explícita ou permanecem
   separadas.
7. Remover um livro local não apaga o PDF; o efeito sobre outros dispositivos
   e sobre dados remotos segue a política aprovada.
8. Testes de Security Rules confirmam isolamento por UID, validação dos
   campos e rejeição de páginas inválidas.
9. A sincronização não envia PDFs, texto, URIs locais ou áudio; os dados
   enviados são inspecionáveis e limitados ao contrato aprovado.

## Arquivos principais consultados

No projeto desktop: `README.md`, `DOCUMENTACAO_TECNICA.md`, `pyproject.toml`,
`requirements.txt`, `requirements-dev.txt`, `main.py`, `main.spec`,
`config.py`, `ui/app.py`, `ui/sidebar.py`, `ui/reading.py`,
`core/pdf_renderer.py`, `data/library.py`, `data/history.py`,
`data/_jsonio.py`, `data/highlights.py`, `data/prefs.py`,
`library.json`, `history.json`, `tests/test_library.py` e
`docs/propostas/02-chave-biblioteca-por-hash.md`.

Como referência Android, foi consultado
`DESCRICAO_TECNICA.md` no projeto adjacente
`Leitor_pdf_v2-feature-versao-mobile-tcc`.

Documento criado em `DESCRICAO_TECNICA_DESKTOP.md`, na raiz do projeto desktop.
