# Análise profunda do código

Data da análise: 12/12/2026 (atualizado em 22/12/2026)

> [!NOTE]
> Este documento registra uma auditoria de 12/12/2026. Desde então, os
> seguintes pontos já foram resolvidos no repositório:
> - `sync_session.json` e `book_keys.json` agora estão protegidos no `.gitignore`;
> - `ui/viewer.py` (código Tkinter legado) já foi removido do repositório;
> - `ruff check .` passa sem erros;
> - a suíte subiu de **122** para **140 testes passando**;
> - `DOCUMENTACAO_TECNICA.md` e `ADICIONAR_FUNCIONALIDADE.md` já refletem a
>   arquitetura PySide6 atual (e `ui/app.py` tem atualmente 928 linhas).

## Resumo executivo

O projeto tem uma base sólida: separação razoável entre `core/`, `data/` e `ui/`,
testes úteis para regras críticas, controle de concorrência no `PDFRenderer`,
escrita JSON atômica e uma arquitetura Qt coerente.

Os principais riscos encontrados não são falta de funcionalidades, mas
**resiliência, concorrência, segurança operacional, cobertura da interface e
manutenibilidade**:

1. Estado local sensível de sincronização está presente no workspace e não está
   protegido pelo `.gitignore`.
2. Persistência JSON usa cache global, escrita em disco sem lock e arquivo
   temporário fixo; há risco de perda ou mistura de dados em operações concorrentes.
3. O fluxo de leitura usa várias threads, sinais Qt e estado compartilhado sem um
   contrato único; tarefas assíncronas de TTS antigas não são canceladas.
4. A interface tem pouca cobertura automatizada e uma classe principal muito
   grande (`ui/app.py`, 719 linhas), além de código Tkinter legado não usado.
5. A documentação técnica principal está desatualizada e descreve Tkinter,
   `CustomTkinter`, `controls.py` e `viewer.py` como se fossem a arquitetura atual.
6. Dependências são apenas mínimas, sem lock/constraints; CI testa somente Python
   3.11 no Windows.
7. A cobertura global de `core/` e `data/` é 65%, mas módulos críticos de rede,
   sincronização e TTS têm cobertura muito baixa ou nenhuma.

### Contexto específico do Firebase deste projeto

O uso descrito é restrito: existe uma conta pessoal, o aplicativo não oferece
cadastro e os dados enviados são apenas o progresso de leitura. Nesse cenário,
o risco de segurança é menor do que em um serviço público com muitos usuários,
mas não é inexistente.

- A API key do Firebase presente no código **não é uma senha**. Ela identifica
  o projeto e normalmente fica embutida em aplicativos cliente.
- O `refresh_token` é o dado sensível: ele permite renovar a sessão de
  autenticação e deve ser protegido e nunca versionado.
- O banco pode sofrer abuso de quota ou custos inesperados se as regras do
  Firebase permitirem operações não autorizadas ou se houver abuso da API.
- Como não existe cadastro no aplicativo, o conjunto de usuários é pequeno,
  mas ainda é importante manter regras que permitam acesso somente ao usuário
  autenticado.
- O plano gratuito é adequado para esse volume baixo, desde que limites de
  quota e alertas de faturamento estejam configurados.

Portanto, a prioridade para este uso pessoal é **proteger o token local e
revisar as regras de acesso**, não transformar o Firebase em uma arquitetura
complexa. A regra mínima deve garantir `auth.uid == uid`; o restante pode ser
feito de forma simples, sem o Emulator Suite ou regras avançadas, a menos que
o aplicativo passe a aceitar outros usuários.

## Evidências da validação

Executadas no ambiente `.venv`:

- `pytest -q`: **122 testes passaram**.
- `pytest --cov=core --cov=data`: **65% de cobertura total**.
- `ruff check .`: **2 erros**:
  - `core/book_key.py`: uso desnecessário do modo `"r"`.
  - `ui/page_view.py`: bloco de imports não ordenado.
- Diagnóstico Pylance:
  - nenhum import não resolvido;
  - um diagnóstico de erro real em `tests/test_word_sync.py`
    (`reportInvalidTypeForm`);
  - demais diagnósticos são avisos de símbolos não usados.

Cobertura relevante:

| Módulo | Cobertura |
|---|---:|
| `core/firebase_sync.py` | 0% |
| `data/sync.py` | 0% |
| `core/book_key.py` | 0% |
| `data/history.py` | 0% |
| `core/tts.py` | 24% |
| `core/dictionary.py` | 46% |
| `core/pdf_renderer.py` | 76% |
| `data/_jsonio.py` | 74% |

## Prioridades

### P0 — Corrigir antes de publicar ou distribuir

#### 1. Não versionar tokens de autenticação ou estado de sincronização

**Onde:** `sync_session.json`, `book_keys.json`, `.gitignore`, `data/sync.py`.

**Evidência:** `sync_session.json` existe no workspace e contém um
`refresh_token`; `book_keys.json` contém caminhos absolutos e hashes dos PDFs.
Ambos estão sem rastreamento no Git e não estão ignorados pelo `.gitignore`.

**Risco:** o arquivo pode ser acrescentado acidentalmente ao commit. O refresh
token permite renovar a sessão do usuário; caminhos absolutos também revelam
informação pessoal.

**Melhoria recomendada:**

- adicionar `sync_session.json`, `book_keys.json` e seus arquivos temporários
  ao `.gitignore`;
- remover qualquer arquivo local já versionado, caso exista em outro clone;
- mover o estado de sincronização para uma pasta de dados do usuário, seguindo
  o mesmo padrão de `config.BASE`;
- guardar o refresh token com proteção de armazenamento do sistema operacional
  quando possível;
- não registrar tokens, IDs de usuário ou conteúdo de arquivos em logs;
- documentar explicitamente quais dados são enviados ao Firebase.

#### 2. Confirmar regras mínimas de segurança do Firebase

**Onde:** `core/firebase_sync.py`, `data/sync.py`,
`DESCRICAO_TECNICA_DESKTOP.md`.

**Evidência:** o cliente escreve em
`/users/{uid}/books/{book_key}.json` usando autenticação Firebase. As regras do
Realtime Database não estão no repositório; não há teste que valide autorização,
tipos ou limites.

**Risco:** uma regra permissiva pode permitir leitura ou alteração de dados de
outros usuários. Para uma conta pessoal, o impacto provável é baixo, mas a
configuração ainda deve impedir acesso externo. Dados vindos da rede também
podem causar exceções ou estados inválidos se o formato mudar.

**Melhoria recomendada:**

- versionar as regras Firebase em `firebase.json` e `database.rules.json`;
- permitir somente `auth.uid == uid`;
- validar tipos e limites básicos de `lastPage`, `finished`, `updatedAt` e
  `deviceId`;
- limitar o tamanho do nó por usuário;
- ativar alertas de quota e faturamento no console do Firebase;
- para uso exclusivamente pessoal, não é obrigatório montar o Emulator Suite;
  ele passa a valer quando houver outros usuários ou mudanças frequentes nas
  regras;
- separar configuração pública (`API_KEY`, URL) de configuração de ambiente,
  sem chamar a API key de segredo;
- manter o cliente desktop usando o caminho direto somente enquanto a regra
  garantir que cada usuário acesse apenas seu próprio nó.

#### 3. Tornar persistência JSON segura sob concorrência

**Onde:** `data/_jsonio.py`, `data/library.py`, `data/history.py`,
`data/highlights.py`, `data/prefs.py`.

**Evidência:** os módulos usam caches globais e operações de leitura/modificação
sem lock. `save_json()` usa um nome temporário fixo (`arquivo.json.tmp`) e
chama `replace()` sem um mecanismo de exclusão entre escritores.

**Risco:** duas threads podem:

- sobrescrever uma ao salvar o mesmo arquivo temporário;
- perder uma atualização feita por outra thread;
- ler um cache parcialmente alterado;
- salvar um estado inconsistente após uma falha.

**Melhoria recomendada:**

- criar uma classe de `JsonStore` com lock por arquivo;
- usar um arquivo temporário único por escrita, por exemplo com
  `tempfile.NamedTemporaryFile`;
- atualizar o cache somente após uma escrita bem-sucedida;
- retornar erro/estado explícito para o chamador, em vez de manter o cache
  alterado quando o disco falha;
- validar o formato esperado depois do carregamento;
- adicionar testes de concorrência com duas threads;
- considerar SQLite para dados que precisam de transações e concorrência
  frequente; JSON pode permanecer para configurações simples.

### P1 — Corrigir na próxima etapa

#### 4. Fazer o ciclo de vida de threads e tarefas assíncronas explícito

**Onde:** `ui/reading.py`, `ui/app.py`, `ui/search.py`, `ui/dict_popup.py`,
`ui/page_view.py`, `ui/sync_mixin.py`.

**Evidência:** existem threads daemon para leitura, busca, dicionário,
sincronização, abertura de PDF e renderização. A geração invalida o loop
principal, mas `next_audio_task` não é cancelada quando a geração muda. Além
disso, várias threads podem continuar trabalhando depois que o app fecha;
`_alive` impede algumas atualizações, mas não encerra os trabalhos.

**Risco:** requisições de rede continuam após navegação rápida ou fechamento,
trabalho obsoleto consome CPU/rede e o fechamento pode ocorrer enquanto recursos
ainda estão sendo usados.

**Melhoria recomendada:**

- encapsular workers em um `TaskManager` ou `WorkerPool`;
- manter referências a threads/tarefas e cancelar em `closeEvent`;
- cancelar `next_audio_task` em `finally`;
- usar `asyncio.TaskGroup` ou uma única task assíncrona para o loop de leitura;
- usar `QThreadPool`/QRunnable para tarefas Qt, permitindo cancelamento e
  acompanhamento de finalização;
- garantir que toda thread tenha uma condição de saída clara;
- adicionar testes de cancelamento e de ausência de trabalho após fechar.

#### 5. Reduzir o acoplamento de `ui/app.py`

**Onde:** `ui/app.py`.

**Evidência:** `App` concentra inicialização, layout, atalhos, estado,
persistência, biblioteca, navegação, cronômetro, sincronização e encerramento
em 719 linhas. Os mixins também dependem de atributos criados em ordem pelo
`App.__init__`.

**Risco:** mudanças pequenas podem afetar vários fluxos; o estado implícito
dificulta testes e aumenta a chance de inicialização incompleta.

**Melhoria recomendada:**

- introduzir um objeto `AppState` ou `ReaderSession`;
- separar `ApplicationController`, `WindowController` e `ReaderController`;
- transformar dependências implícitas em interfaces explícitas;
- mover regras de persistência e navegação para serviços testáveis;
- reduzir `App` ao papel de composição e conexão de sinais;
- manter mixins apenas para componentes com responsabilidade clara.

#### 6. Cobrir os fluxos críticos de UI com testes

**Onde:** `tests/`, `ui/app.py`, `ui/reading.py`, `ui/page_view.py`,
`ui/sync_mixin.py`.

**Evidência:** os 122 testes cobrem principalmente `core/` e `data/`. Não há
dependência de teste Qt no projeto, não há `pytest-qt` e não há testes de
interface.

**Risco:** regressões em abertura de PDF, play/pause, troca de página,
sincronização, fechamento, atalhos e renderização podem passar no CI.

**Melhoria recomendada:**

- adicionar `pytest-qt`;
- testar `PageView` com `QApplication` offscreen;
- testar sinais e navegação do `App` com mocks de `PDFRenderer` e `Player`;
- testar cancelamento de leitura e troca rápida de livros;
- testar fechamento com tarefas em andamento;
- testar fluxo de sincronização com HTTP mockado;
- aplicar uma meta mínima de cobertura por módulo, não apenas cobertura global.

#### 7. Remover código legado Tkinter não usado

**Onde:** `ui/viewer.py`.

**Evidência:** `ui/viewer.py` tem 683 linhas, importa `tkinter` e PIL, contém
um `ViewerMixin` antigo e não é importado por nenhum módulo ativo.
`main.spec` já exclui `tkinter`, mas o arquivo continua analisado pelo
Pylance e mantém documentação antiga.

**Risco:** confusão sobre qual implementação é usada, manutenção duplicada,
diagnósticos irrelevantes e possibilidade de restaurar sem querer código
desatualizado.

**Melhoria recomendada:**

- confirmar que o módulo não é usado por scripts externos;
- remover `ui/viewer.py` ou arquivá-lo em uma pasta de legado;
- remover referências antigas em documentação;
- impedir que código legado seja incluído na análise padrão;
- não manter dois visualizadores concorrentes no mesmo projeto.

#### 8. Atualizar a documentação técnica

**Onde:** `DOCUMENTACAO_TECNICA.md`, `ADICIONAR_FUNCIONALIDADE.md`,
`README.md`.

**Evidência:** `DOCUMENTACAO_TECNICA.md` descreve Tkinter, CustomTkinter,
`mainloop()`, `controls.py` e `ViewerMixin`; o código atual usa PySide6,
`QApplication.exec()`, `reading.py`, `page_view.py` e `App` composto por
mixins atuais. `ADICIONAR_FUNCIONALIDADE.md` também contém nomes antigos.

**Risco:** desenvolvedores alteram arquivos errados e a documentação deixa de
ser uma fonte confiável.

**Melhoria recomendada:**

- reescrever a arquitetura atual em diagramas simples;
- documentar o fluxo de sinais Qt e o ciclo de vida das threads;
- listar os módulos reais e suas responsabilidades;
- adicionar uma seção de estado persistido e formato dos JSON;
- incluir decisões de segurança e sincronização;
- adicionar um teste ou verificação automática de links/nomes de módulos.

### P2 — Melhorias estruturais

#### 9. Fixar versões reproduzíveis

**Onde:** `requirements.txt`, `requirements-dev.txt`, CI.

**Evidência:** todas as dependências usam `>=`, sem lock/constraints. O CI usa
Python 3.11 no Windows, enquanto o README informa Python 3.11+.

**Risco:** uma nova versão de PySide6, PyMuPDF, edge-tts ou requests pode
quebrar o app ou o build sem alteração no código.

**Melhoria recomendada:**

- gerar `requirements.lock.txt` ou usar `uv.lock`/Poetry;
- separar dependências de runtime, desenvolvimento e build;
- testar uma matriz mínima: Python 3.11, 3.12 e 3.13;
- testar Windows, Linux e macOS quando houver recursos;
- usar `pip check` no CI;
- executar um build PyInstaller em CI antes de releases.

#### 10. Melhorar tratamento de erros e observabilidade

**Onde:** `core/tts.py`, `core/dictionary.py`, `core/firebase_sync.py`,
`data/_jsonio.py`, `ui/app.py`, `ui/search.py`.

**Evidência:** há vários `except Exception` que apenas ignoram o erro,
registram em nível debug ou mostram uma mensagem genérica. A aplicação não
possui configuração de logging persistente ou identificadores de operação.

**Risco:** falhas difíceis de reproduzir ficam invisíveis; erros de rede,
persistência e renderização podem parecer comportamento normal.

**Melhoria recomendada:**

- definir exceções específicas por domínio;
- usar logs estruturados com operação, livro/página e código de erro;
- evitar capturar `Exception` sem necessidade;
- apresentar mensagens específicas ao usuário;
- criar uma opção de exportar logs diagnósticos;
- não incluir conteúdo de PDF ou credenciais nos logs.

#### 11. Reduzir lógica duplicada e melhorar tipos

**Onde:** `core/pdf_renderer.py`, `core/word_sync.py`, `ui/page_view.py`,
`ui/app.py`.

**Evidência:** existem várias estruturas de dados sem tipos explícitos,
dicionários livres para metadados de livros e resultados de rede, além de
funções com muitos parâmetros. Pylance encontrou um erro real de tipo em
`tests/test_word_sync.py`.

**Risco:** mudanças de formato podem falhar somente em execução.

**Melhoria recomendada:**

- usar `TypedDict` ou dataclasses para livro, progresso, grifo e resultado de
  busca;
- introduzir protocolos para `Renderer`, `Player` e `SyncService`;
- configurar Pylance com `typeCheckingMode = "basic"` ou `"standard"`;
- tornar o CI bloqueante para novos erros de tipo;
- validar dados JSON com Pydantic ou schemas próprios simples.

#### 12. Melhorar a qualidade do cache de chave de livro

**Onde:** `core/book_key.py`, `data/sync.py`.

**Evidência:** `book_key_cached()` usa tamanho e `mtime` como assinatura. O
cache é escrito diretamente sem lock ou escrita atômica, e o arquivo está
presente no workspace.

**Risco:** um arquivo pode ser alterado mantendo tamanho e timestamp; duas
instâncias podem escrever o cache ao mesmo tempo; o cache pode ficar
corrompido.

**Melhoria recomendada:**

- calcular o hash completo sempre que houver dúvida;
- usar uma assinatura adicional, como `ctime` ou uma amostra do conteúdo;
- usar o mesmo `JsonStore` seguro do restante da persistência;
- armazenar o cache em `BASE`;
- adicionar teste de alteração do conteúdo com mesma assinatura superficial.

#### 13. Simplificar o empacotamento e testar o executável

**Onde:** `main.spec`, `.github/workflows/ci.yml`.

**Evidência:** o build PyInstaller usa `UPX`, inclui dados do `langdetect` e
oculta imports do BeautifulSoup. O CI não constrói o `.exe`.

**Risco:** uma alteração de dependência pode funcionar no ambiente Python e
falhar no executável.

**Melhoria recomendada:**

- executar `pyinstaller main.spec` no CI em uma branch/release;
- testar inicialização do `.exe` em ambiente limpo;
- remover `UPX` se causar falsos positivos ou instabilidade;
- validar a presença de dados de idioma e recursos;
- publicar checksum e artefato versionado.

## Plano recomendado por etapas

### Etapa 1 — Segurança e integridade

1. Ignorar e proteger arquivos locais de sincronização.
2. Revisar as regras Firebase.
3. Introduzir persistência JSON thread-safe e atômica.
4. Adicionar testes de falha de disco e concorrência.

### Etapa 2 — Confiabilidade

1. Cancelar workers e tarefas ao fechar/trocar de livro.
2. Testar troca rápida de páginas e livros.
3. Cobrir o fluxo de leitura com `pytest-qt`.
4. Corrigir os dois alertas do Ruff e o erro de tipo Pylance.

### Etapa 3 — Manutenibilidade

1. Remover `ui/viewer.py` legado.
2. Atualizar a documentação técnica.
3. Extrair estado e controladores de `ui/app.py`.
4. Introduzir tipos explícitos para dados persistidos e respostas de rede.

### Etapa 4 — Reprodutibilidade

1. Criar lock de dependências.
2. Expandir a matriz de Python e plataformas.
3. Construir e testar o executável no CI.
4. Definir metas de cobertura por módulo.

## O que já está bem feito

- O código atual usa PySide6 de forma consistente.
- `PDFRenderer` protege o documento PyMuPDF com `RLock`.
- O loop de leitura usa `GenerationGuard` para invalidar trabalhos antigos.
- `save_json()` usa escrita temporária e substituição atômica.
- Arquivos corrompidos são preservados com backup.
- O renderizador evita recomposição completa da página a cada palavra.
- O casamento palavra/página tem testes específicos e boas estratégias de
  fallback.
- O projeto tem testes focados em regras difíceis como busca de texto,
  sincronização de palavras, duração e persistência.
- O CI executa lint e testes em cada push/PR.
- O README e `DESCRICAO_TECNICA_DESKTOP.md` representam melhor a versão atual
  do que a documentação técnica antiga.

## Conclusão

O projeto está funcional e bem estruturado para seu porte, mas o próximo salto
de qualidade deve priorizar **integridade de dados, segurança de sincronização
e fechamento previsível das operações em background**. Depois disso, vale
reduzir o acoplamento da UI e ampliar testes de integração. A maior parte dos
riscos pode ser tratada de forma incremental, sem reescrever o aplicativo.
