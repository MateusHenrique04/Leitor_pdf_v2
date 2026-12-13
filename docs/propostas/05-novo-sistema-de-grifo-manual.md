# Proposta: novo sistema de grifo manual por seleção textual

**Status:** proposta

## Objetivo

Substituir o grifo manual atual, baseado em desenhar um retângulo livre,
por um fluxo de seleção de texto parecido com leitores modernos de PDF e
ebooks.

O grifo que acompanha a leitura em voz alta deve continuar separado. Ele
é um destaque temporário da fala e não deve ser confundido com uma anotação
manual.

## Resumo da decisão

O usuário deve:

1. arrastar o mouse sobre palavras do PDF;
2. ver a seleção textual real, ajustada aos limites das palavras;
3. escolher uma cor em um pequeno menu próximo à seleção;
4. confirmar o grifo;
5. clicar depois no grifo para mudar a cor, adicionar uma nota ou removê-lo.

O sistema não deve exigir ativar um modo especial antes de selecionar.
Também não deve salvar uma caixa arbitrária ou apagar grifos com clique
direito oculto.

## Diagnóstico do sistema atual

A implementação atual usa um modo chamado `Selecionar trecho`:

- o usuário precisa ativar o modo;
- arrasta uma área retangular;
- o programa salva coordenadas `x0`, `y0`, `x1`, `y1`;
- o texto é recuperado apenas na exportação;
- a remoção ocorre com botão direito sobre a área;
- não há confirmação, edição ou painel de anotações;
- uma seleção pode incluir espaços, margens, parte de uma palavra ou linhas
  que não foram realmente escolhidas.

Isso cria três problemas principais:

1. **A seleção não representa o texto.** O dado principal é geometria,
   enquanto o usuário pensa em palavras e frases.
2. **A interação é mais pesada que o necessário.** Um botão separado,
   um arrasto livre e uma ação escondida tornam o fluxo difícil de
   descobrir.
3. **O grifo é frágil para edição.** Sem texto, intervalos e metadados,
   não existe uma base boa para notas, navegação, busca ou exportação
   estruturada.

Os arquivos atuais envolvidos são:

- [`ui/page_view.py`](../../ui/page_view.py): desenha o retângulo de
  seleção e envia coordenadas livres;
- [`ui/highlights_mixin.py`](../../ui/highlights_mixin.py): cria, remove,
  limpa e exporta grifos;
- [`data/highlights.py`](../../data/highlights.py): persiste apenas
  retângulos;
- [`ui/topbar.py`](../../ui/topbar.py) e
  [`ui/right_panel.py`](../../ui/right_panel.py): expõem o modo manual;
- [`core/pdf_renderer.py`](../../core/pdf_renderer.py): já consegue obter
  palavras e seus retângulos em pontos PDF.

## Como outros aplicativos resolvem

Os leitores modernos convergem para os seguintes padrões:

| Aplicativo | Padrão relevante |
|---|---|
| Zotero PDF Reader | Seleção normal de texto, menu de cores após a seleção e modo travado opcional para grifar várias partes seguidas. |
| Apple Books | Seleção por arrasto, menu contextual com cores e ações de anotação, com edição do grifo depois. |
| Kindle | Seleção textual, escolha rápida de cor ou ação e coleção das marcas em uma seção própria. |
| Adobe Acrobat | Ferramenta de destaque dedicada, mas a marca é aplicada sobre texto selecionado e pode ser editada pela anotação. |

O padrão comum não é “desenhar uma caixa”. É:

- selecionar texto;
- aplicar uma ação;
- oferecer feedback imediato;
- permitir editar o resultado;
- manter uma lista de anotações navegável.

O Zotero documenta explicitamente o modo normal e o modo travado para
grifos e sublinhados em sua [documentação do leitor PDF](https://www.zotero.org/support/pdf_reader).

## Experiência proposta

### 1. Seleção normal

O usuário arrasta sobre o texto sem ativar um modo.

Durante o arrasto:

- as palavras tocadas ficam com uma seleção azul-clara ou neutra;
- os limites são ajustados à palavra inteira;
- a seleção não pode ultrapassar o texto para incluir margem vazia;
- ao terminar, um pequeno menu aparece perto da seleção.

O clique simples continua sendo usado para o dicionário, como hoje.

### 2. Menu de criação

O menu deve mostrar:

- quatro cores de grifo;
- botão `Grifar`;
- botão `Copiar texto`;
- botão `Cancelar`.

Para reduzir passos, a seleção da cor pode já criar o grifo. Isso é
parecido com o fluxo do Zotero. O botão `Grifar` pode existir como ação
explícita quando a cor padrão já estiver definida.

Se o usuário iniciar o arrasto em uma palavra e terminar em outra:

- a seleção inclui todas as palavras entre os dois pontos;
- palavras completas são selecionadas;
- quebras de linha são preservadas no texto exportado;
- a seleção visual é composta por um retângulo por linha.

### 3. Grifo rápido

Para uso frequente, o usuário pode:

- selecionar texto;
- pressionar `Ctrl+Shift+H`;
- usar a cor padrão atual.

Também pode existir um pequeno botão `Grifar` na barra superior, mas ele
deve ficar desativado sem seleção ativa.

Não é recomendado manter o botão atual `Selecionar trecho` como modo
permanente. Se o usuário quiser grifar muitas partes seguidas, pode haver
um modo opcional `Grifar continuamente`, com indicação clara no cursor e
na barra superior.

### 4. Edição do grifo

Ao clicar em um grifo já salvo:

- o texto é selecionado;
- aparece o mesmo menu de ações;
- o usuário pode alterar a cor;
- adicionar ou editar uma nota;
- remover o grifo;
- ir para a página correspondente caso esteja vindo do painel.

O botão direito deixa de ser a única forma de remover. Ele pode abrir o
mesmo menu como atalho, mas não deve ser necessário para descobrir a
funcionalidade.

### 5. Painel de grifos

O painel lateral deve mostrar uma lista compacta:

- trecho resumido;
- página;
- cor;
- nota, quando existir;
- data de criação opcional.

Ao clicar em um item:

- o app abre a página;
- posiciona a página no grifo;
- destaca temporariamente o item escolhido.

A lista pode começar apenas com os grifos da página atual e ganhar um filtro
`Livro inteiro` depois. O importante é que o usuário consiga localizar o
que marcou sem procurar manualmente em todas as páginas.

## Modelo de dados

O grifo manual deve guardar o significado da seleção, não apenas uma caixa.

Estrutura proposta:

```json
{
  "id": "uuid",
  "kind": "manual",
  "text": "trecho selecionado",
  "spans": [
    {
      "x0": 72.5,
      "y0": 100.2,
      "x1": 400.1,
      "y1": 115.8
    }
  ],
  "color": "#FFDD00",
  "opacity": 0.35,
  "note": "",
  "created_at": "2026-12-12T18:43:42-03:00",
  "updated_at": "2026-12-12T18:43:42-03:00"
}
```

Campos:

- `id`: identidade estável;
- `kind`: separa grifo manual de outros tipos de anotação;
- `text`: texto selecionado, usado em painel, busca e exportação;
- `spans`: retângulos por linha, em pontos PDF;
- `color` e `opacity`: aparência;
- `note`: nota opcional;
- `created_at` e `updated_at`: auditoria e ordenação.

O campo `spans` é necessário porque um texto pode ocupar várias linhas.
Armazenar apenas o bounding box geral produziria um grifo largo demais,
com áreas vazias entre linhas.

## Migração dos grifos existentes

Os registros atuais têm somente uma caixa:

```json
{
  "id": "...",
  "x0": 72.5,
  "y0": 100.2,
  "x1": 400.1,
  "y1": 115.8,
  "color": "#FFDD00",
  "opacity": 0.35
}
```

A migração deve:

1. criar `spans` contendo o retângulo antigo;
2. tentar extrair `text` usando `PDFRenderer.text_in_rect`;
3. definir `kind` como `manual`;
4. marcar `legacy: true` somente quando o texto não puder ser extraído;
5. preservar os campos antigos durante uma fase de compatibilidade;
6. salvar o arquivo migrado uma única vez.

Nenhum grifo antigo deve desaparecer. Grifos legados podem continuar sendo
desenhados como uma caixa única, mas novos grifos devem usar `spans`.

## Mudanças por camada

### `core/pdf_renderer.py`

Adicionar uma operação que receba o ponto inicial e final da seleção e
retorne:

- texto normalizado para apresentação;
- índices das palavras selecionadas;
- retângulos por linha;
- informação de erro quando o PDF não tiver texto extraível.

A implementação deve reutilizar `word_rects()` e não fazer uma busca
heurística por texto. Isso permite selecionar palavras com precisão,
inclusive em documentos com layouts complexos.

O método proposto pode ser chamado `select_text(n, start, end)` ou
`text_selection(n, x0, y0, x1, y1)`.

### `ui/page_view.py`

Separar claramente três estados:

- navegação/pan;
- seleção textual;
- grifo temporário da leitura.

O estado de seleção textual deve:

- usar `QGraphicsRectItem` apenas como overlay visual;
- emitir uma seleção estruturada, não coordenadas soltas;
- permitir arrastar e ajustar a seleção;
- não usar o cursor de mira;
- não abrir o modo por um botão separado.

O `QGraphicsRectItem` usado para a seleção temporária deve ser distinto dos
retângulos persistidos. Os grifos salvos continuam sendo uma camada própria.

### `ui/highlights_mixin.py`

Responsabilidades novas:

- receber uma seleção textual;
- criar o grifo com texto e spans;
- atualizar cor e nota;
- remover por id;
- navegar até um grifo;
- publicar mensagens de sucesso ou erro;
- manter o grifo temporário da leitura separado.

O método `_on_selection` não deve receber mais quatro números soltos.
Ele deve receber um objeto de seleção tipado.

### `data/highlights.py`

Adicionar funções explícitas:

- `add_text_highlight(...)`;
- `update(...)`;
- `delete(...)`;
- `get_for_page(...)`;
- `all_for_book(...)`.

A escrita continua sendo imediata, mas deve haver um único caminho de
persistência. O `save_to_disk()` duplicado nos chamadores deve ser removido.

Também é necessário validar dados lidos:

- `id` obrigatório;
- `spans` não vazio;
- `color` válida;
- `opacity` dentro de `0..1`;
- `text` pode estar vazio apenas em registros legados.

### `ui/right_panel.py`

O painel deve deixar de conter `Selecionar trecho` e `Limpar página`.

Ele deve conter:

- cor padrão;
- lista resumida de grifos;
- filtro `Página atual` / `Livro inteiro`;
- ações `Exportar` e `Excluir todos`.

`Excluir todos` deve pedir confirmação e mostrar a quantidade afetada.

### `ui/topbar.py`

O botão de grifo pode:

- abrir o menu de cores;
- aplicar o grifo à seleção ativa;
- ficar desativado sem seleção.

O atalho `Ctrl+Shift+H` deve funcionar para a seleção ativa.

## Estados e feedback

O usuário precisa saber sempre o que está acontecendo:

| Estado | Feedback |
|---|---|
| Selecionando texto | Fundo de seleção e cursor textual |
| Seleção pronta | Menu próximo ao texto |
| Grifo criado | Marca aparece imediatamente e uma confirmação discreta |
| Grifo editado | Cor ou nota atualiza sem fechar o documento |
| Grifo removido | Marca desaparece e existe opção de desfazer |
| Texto não extraível | Mensagem clara: “Este PDF não contém texto selecionável” |
| Falha ao salvar | Erro explícito; nunca uma mensagem de sucesso falsa |

O desfazer deve ser implementado para criar, remover e editar. A ação pode
ser curta, mas é importante para reduzir medo ao manipular anotações.

## Casos difíceis

### PDFs escaneados

Se não houver texto extraível:

- o app não deve tentar criar um grifo falso;
- deve informar que o PDF precisa de OCR;
- não deve usar o retângulo livre como substituto silencioso.

### Texto em duas colunas

A seleção deve seguir a ordem de leitura das palavras do PDF. Se a ordem
do arquivo estiver incorreta, o sistema deve mostrar uma seleção
consistente com a geometria e registrar o problema como caso de teste.

### Texto rotacionado

O `word_rects()` já fornece coordenadas, mas a seleção pode exigir
tratamento específico de orientação. A primeira versão pode limitar o
suporte a texto horizontal e informar quando encontrar orientação
não suportada.

### Seleção atravessando páginas

O MVP pode limitar a seleção à página atual. Para uma versão completa,
a seleção deve continuar ao virar página e produzir spans agrupados por
página. Isso exige manter o estado da seleção entre páginas e não deve
ser feito como uma caixa global.

### PDF com texto fragmentado

Palavras podem estar divididas em fragmentos visuais. A lógica deve unir
fragmentos com base na posição e no espaçamento, evitando que o usuário
precise selecionar cada pedaço separadamente.

## Plano de implementação

### Fase 1: seleção textual

- criar `TextSelection` tipada;
- implementar `PDFRenderer.select_text`;
- substituir o retângulo livre por seleção de palavras;
- mostrar o menu de cores;
- salvar `text` e `spans`.

### Fase 2: edição e navegação

- clicar em um grifo abre o menu;
- permitir mudar cor, nota e remover;
- adicionar painel com grifos do livro;
- navegar até o grifo.

### Fase 3: migração e robustez

- migrar registros antigos;
- validar dados;
- adicionar desfazer;
- cobrir PDFs escaneados e layouts difíceis.

### Fase 4: refinamento

- modo `Grifar continuamente`;
- atalhos;
- busca dentro dos grifos;
- exportação com notas e páginas.

## Testes necessários

### `tests/test_pdf_renderer.py`

- seleção dentro de uma palavra;
- seleção de uma palavra inteira;
- seleção em várias linhas;
- seleção em ordem inversa;
- seleção vazia;
- página fora do intervalo;
- PDF sem texto;
- texto em duas colunas;
- texto com hífenização.

### `tests/test_highlights.py`

- criar grifo com texto e spans;
- impedir duplicata por id;
- atualizar cor e nota;
- remover por id;
- migrar registro legado;
- preservar registros legados sem texto extraível;
- validar dados inválidos;
- persistir uma alteração por operação.

### Testes de UI

- arrastar seleciona palavras, não área vazia;
- menu aparece após a seleção;
- confirmar cria o grifo;
- cancelar não cria nada;
- clicar no grifo abre edição;
- remover exige uma ação clara;
- o grifo da leitura continua separado do grifo manual;
- a seleção desaparece ao trocar de página.

## Critérios de aceite

1. O usuário consegue grifar texto sem ativar um modo especial.
2. O resultado acompanha palavras e linhas reais do PDF.
3. O grifo salva texto e retângulos por linha.
4. O usuário consegue mudar cor, adicionar nota e remover.
5. O painel permite localizar o grifo pela página.
6. Grifos antigos continuam funcionando após a migração.
7. PDFs sem texto mostram uma mensagem útil, não uma caixa falsa.
8. O destaque temporário da leitura não é salvo como grifo manual.
9. Nenhuma operação de alteração falha silenciosamente.

## O que não deve ser feito

- não manter o retângulo livre como fluxo principal;
- não apagar grifos apenas pelo botão direito;
- não guardar somente coordenadas;
- não misturar grifo automático da leitura com grifo manual;
- não salvar texto extraído com heurística quando existem palavras
  estruturadas disponíveis;
- não oferecer uma ação destrutiva sem confirmação;
- não criar um painel complexo antes de resolver a seleção textual.

## Referências

- [Zotero PDF Reader and Note Editor](https://www.zotero.org/support/pdf_reader)
- [Apple Books User Guide: mark text](https://support.apple.com/guide/books/mark-text-bk161f1d29b2/mac)
- [Amazon Kindle Help: highlights and notes](https://www.amazon.com/gp/help/customer/display.html?nodeId=G200729410)
- [Adobe Acrobat: comments and annotations](https://helpx.adobe.com/acrobat/using/commenting-pdfs.html)
