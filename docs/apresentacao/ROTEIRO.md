# Guia da apresentação de banca — Ler Comigo

8 minutos, dois apresentadores: **Mateus** e **Vinícius**.
Deck: [`Ler-Comigo-banca.pptx`](Ler-Comigo-banca.pptx), 12 slides (os dois
últimos são reserva). O mesmo roteiro está nas **anotações do
apresentador** de cada slide — no PowerPoint, Apresentação de Slides →
Modo de Exibição do Apresentador: você lê, a banca não vê.

---

## A) Roteiro com tempos

| Tempo | Slide | Quem | Bloco |
|---|---|---|---|
| 0:00 – 0:25 | 1 | Mateus | Abertura e nome do trabalho |
| 0:25 – 1:15 | 2 | Mateus | O problema e a pergunta norteadora |
| 1:15 – 2:00 | 3 | Mateus | O que foi construído |
| **2:00 – 4:20** | **4** | **Mateus** | **Demonstração ao vivo (2min20)** |
| 4:20 – 4:30 | 5 | Mateus → Vinícius | Passagem |
| 4:30 – 5:40 | 6 | Vinícius | Como o destaque é sincronizado |
| 5:40 – 6:30 | 7 | Vinícius | Resultado: fluidez da narração |
| 6:30 – 7:10 | 8 | Vinícius | Resultado: acompanhamento e legibilidade |
| 7:10 – 7:35 | 9 | Vinícius | Qualidade do código e limitações |
| 7:35 – 8:00 | 10 | Vinícius | Conclusão |
| — | 11 | — | Reserva: busca, grifos, modo leitura |
| — | 12 | — | Reserva: versão Android |

Mateus fala 4:30, Vinícius 3:30. A diferença é proposital: a demonstração
pesa no primeiro bloco.

---

## B) Texto de fala

> Fale, não leia. O texto abaixo é a **referência**: decore a ideia de
> cada parágrafo, não as palavras. Frases curtas, pausa no ponto final.

### Mateus — abertura (0:00 – 0:25)

> Boa noite. Eu sou o Mateus, este é o Vinícius, e nosso trabalho é o
> Ler Comigo.
>
> É um leitor de PDF que lê o livro em voz alta e destaca, na própria
> página, a palavra que está sendo falada naquele instante.
>
> Começo pelo problema que nos levou até ele.

### Mateus — o problema (0:25 – 1:15)

> Quem precisa ouvir um PDF hoje tem três caminhos, e os três falham.
>
> Leitor de tela lê na ordem em que o texto foi gravado no arquivo. Ele
> não sabe o que é parágrafo e o que é quebra de linha. O resultado é uma
> narração picotada, que para no meio da frase.
>
> O "ler em voz alta" do Acrobat narra por linha visual e não marca a
> palavra na página.
>
> Audiolivro resolve a leitura, mas não aceita o seu PDF: depende de um
> catálogo gravado por uma editora.
>
> Então a pergunta do trabalho é esta: dá para narrar um PDF qualquer, com
> voz sintetizada, e destacar na página a palavra pronunciada a cada
> instante — sem gravação prévia?

### Mateus — o que construímos (1:15 – 2:00)

> A resposta é o Ler Comigo. São duas implementações: uma de desktop, em
> Python, e uma versão Android em Kotlin.
>
> Ele abre qualquer PDF que tenha camada de texto, narra em português,
> inglês e espanhol, e destaca a palavra falada sobre a página.
>
> Tem ainda dicionário por clique na palavra, grifos que ficam salvos,
> biblioteca com progresso e modo foco.
>
> Um ponto que vale registrar: não tem servidor nem banco de dados. Tudo é
> arquivo local. A única coisa que sai da máquina é o texto que vai para o
> sintetizador de voz.
>
> Vou mostrar funcionando.

### Mateus — demonstração (2:00 – 4:20)

Roteiro detalhado na seção C. Fale **por cima** da ação, sem narrar o
óbvio ("agora eu clico aqui"). Comente o que a banca não veria sozinha.

### Passagem (4:20 – 4:30)

> **Mateus:** Isso é o que o usuário vê. Agora o Vinícius explica como
> funciona por dentro.
>
> **Vinícius:** Obrigado, Mateus.

### Vinícius — como o destaque é sincronizado (4:30 – 5:40)

> Esta é a parte central do trabalho. São cinco etapas.
>
> Primeiro, a extração. O PyMuPDF devolve o texto e também o retângulo de
> cada palavra na página. Guardar essa caixa é o que torna o destaque
> possível depois.
>
> Segundo, o agrupamento. O PDF guarda linhas visuais, não frases. A gente
> remonta os parágrafos e junta as frases em trechos de mais ou menos 240
> caracteres.
>
> Terceiro, a síntese. O edge-tts devolve o áudio e também o instante em
> que cada palavra é falada. É esse recurso que viabiliza o trabalho: sem
> ele, teríamos que adivinhar a posição pelo tempo decorrido, e o
> destaque dessincronizaria na primeira pausa.
>
> Quarto, o casamento. A sequência de palavras faladas é casada com as
> palavras da página. Acertamos entre 95,7% e 98,3%.
>
> Quinto, o destaque. O relógio do player diz qual palavra acender naquele
> momento.

### Vinícius — resultado: fluidez (5:40 – 6:30)

> A primeira versão era entrecortada. Medimos o silêncio entre trechos
> usando as marcações do próprio sintetizador e o relógio do player.
>
> A pausa entre trechos caiu de 1,39 para 0,45 segundo. Por minuto de
> leitura, o silêncio caiu de 9,4 para 1,2 segundo.
>
> Mas o número isolado engana. O ganho real é qualitativo: antes, como a
> unidade era a linha visual, a maior parte das pausas caía no meio da
> oração. Depois da reconstrução dos parágrafos, toda pausa cai em fim de
> frase.

### Vinícius — acompanhamento e legibilidade (6:30 – 7:10)

> O acompanhamento por palavra estava inoperante: zero marcações chegavam.
> Hoje chegam todas, e o custo de mapear caiu de 400 milissegundos para
> praticamente zero.
>
> Também auditamos contraste pelo critério 1.4.3 da WCAG. Onze dos
> dezenove pares de texto e fundo estavam abaixo do mínimo legível. Hoje
> são zero em vinte.
>
> Num trabalho sobre acessibilidade, isso não é detalhe.

### Vinícius — qualidade e limitações (7:10 – 7:35)

> São 122 testes automatizados no desktop e 314 no Android, com integração
> contínua a cada envio. Nenhum teste precisa abrir janela — e foi isso
> que permitiu trocar a interface inteira sem mexer em um teste sequer.
>
> As limitações estão na seção 20 e nós as assumimos: depende de internet,
> só lê PDF com camada de texto, a duração do livro é estimada e a versão
> Android está menos validada que a de desktop.

### Vinícius — conclusão (7:35 – 8:00)

> A pergunta era se dava para narrar um PDF qualquer e destacar a palavra
> falada na própria página, sem gravação prévia.
>
> Dá, e está medido: entre 95,7% e 98,3% das palavras localizadas, 87% menos
> silêncio por minuto, e todo par de cor aprovado no contraste.
>
> Os próximos passos são cache de áudio para leitura off-line, OCR para
> documentos digitalizados e amadurecer a versão Android.
>
> Obrigado. Ficamos à disposição da banca.

**Pare aqui.** Não emende assunto novo esperando a primeira pergunta.

---

## C) Roteiro da demonstração

Dois minutos e vinte. **Não improvise**, não abra menu fora da lista, não
mostre código.

| # | Ação | O que falar |
|---|---|---|
| 1 | Clicar no **René Descartes** na biblioteca | "Ele abre na página onde parei da última vez." |
| 2 | Dar **play** (ou `Espaço`). **Esperar o áudio começar.** | — (silêncio: deixe a banca ouvir) |
| 3 | Apontar o destaque com o cursor | "O trecho em narração fica com fundo azul claro. A palavra falada neste instante fica em azul forte." |
| 4 | Apontar a barra inferior | "A barra mostra a posição e a duração estimada do livro. Como o áudio é gerado na hora, não existe arquivo para medir: essa duração é calculada a partir da quantidade de texto." |
| 5 | **Pausar.** Clicar numa palavra difícil | "Clique na palavra e vem a definição. Ele detecta o idioma da página." |
| 6 | `Esc` para fechar. Apertar **`Tab`** | "Modo leitura: as colunas laterais somem e a página ocupa a janela inteira." |
| 7 | `Tab` de novo | "E volta." |

Sobrou tempo? Mostre a busca com `Ctrl+F` — ela varre o documento inteiro.
**Só se sobrar.**

### Antes de entrar na sala

- [ ] Conectar o cabo do projetor **e testar o som com ele ligado**
- [ ] Rodar `python docs/apresentacao/checar_audio.py` no notebook
- [ ] Confirmar internet (a síntese de voz é on-line)
- [ ] Deixar o livro **já na biblioteca** — não abra arquivo na hora
- [ ] Fechar notificações, e-mail e janelas pessoais
- [ ] Deck já aberto em Modo Apresentador, numa segunda janela

### Plano B

**Se o áudio não sair:** não insista, não tente duas vezes.

> "A narração depende de conexão. Vou mostrar pelas telas."

Passe para o slide 5, que tem a captura da leitura com o destaque, e
explique com calma. Os slides 5 e 11 cobrem tudo o que a demo mostraria.
**Custa 15 segundos; insistir custa dois minutos.**

**Se o app travar:** feche e reabra — ele retoma na página salva. Se
travar de novo, vá para os slides e não volte ao app.

**Se o PDF não abrir:** use o outro livro da biblioteca. Por isso há dois.

---

## E) Guia de estudo técnico

### Como o PDF vira áudio sincronizado, de ponta a ponta

1. `PDFRenderer.text_for_page(n)` extrai **blocos** de texto, não linhas.
   Remove hifenização de fim de linha, descarta cabeçalho e rodapé
   repetidos e junta as linhas: devolve **um parágrafo por linha**.
2. `core.text.build_chunks()` divide em frases — tratando abreviações,
   decimais e reticências — e agrupa frases do mesmo parágrafo em trechos
   de ~240 caracteres.
3. `core.tts.speak()` envia o trecho ao edge-tts e recebe **dois**
   retornos: o MP3 e a lista de marcações temporais por palavra.
4. `PDFRenderer.word_rects(n)` devolve cada palavra da página com seu
   retângulo, em pontos PDF.
5. `core.word_sync.word_bboxes()` casa a sequência falada com a da página
   e devolve, para cada palavra, o instante inicial, o final e o retângulo.
6. `ReadingMixin._read_loop()` toca o áudio e, a cada 30 ms, pergunta ao
   player a posição corrente para decidir qual palavra acender.

### Os módulos que você precisa saber explicar

**`core/` — lógica, sem nada de interface**

| Arquivo | O que faz |
|---|---|
| `pdf_renderer.py` | Abre o PDF, renderiza a página, extrai texto e as caixas das palavras, busca texto, lê o sumário |
| `text.py` | `split_sentences()` e `build_chunks()` — divisão de frases e montagem dos trechos |
| `tts.py` | `speak()` — gera áudio e marcações temporais via edge-tts |
| `player.py` | Toca o MP3 e informa a posição corrente |
| `word_sync.py` | Casa palavra falada com palavra da página |
| `duration.py` | `BookTimeline` — estima a duração do livro e converte instante ↔ posição |
| `dictionary.py` | Busca definições, com cache protegido por lock |
| `generation.py` | `GenerationGuard` — cancela trabalho obsoleto entre threads |

**`data/` — persistência em JSON:** `library`, `highlights`, `prefs`,
`history`, e `_jsonio` com escrita atômica e backup de arquivo corrompido.

**`ui/` — duas formas de composição.** Sabendo distinguir, você responde
qualquer pergunta sobre a interface:
- **Região da tela é widget**: `PageView`, `Sidebar`, `TopBar`,
  `TransportBar`, `RightPanel`. Classes próprias, conversam por sinal.
- **Comportamento é mixin** de `App`: `ReadingMixin`, `HighlightsMixin`,
  `SearchMixin`, `DictPopupMixin`, `TocMixin`, `FocusMixin`.

### Bibliotecas e por que cada uma

| Biblioteca | Por que esta |
|---|---|
| **PyMuPDF** | É a única que dá, junto com o texto, a **coordenada de cada palavra**. Sem isso não há destaque. |
| **edge-tts** | Devolve **marcação temporal por palavra**. Motores locais não devolvem — é o requisito que decidiu a escolha. |
| **PySide6 (Qt)** | A página é uma cena gráfica e o destaque é um objeto sobre ela. Na versão anterior, em CustomTkinter, cada troca de palavra recompunha a imagem inteira: 104 ms. |
| **pygame** | Toca MP3 direto da memória e informa a posição de reprodução, que é o relógio do destaque. |
| **PdfBox-Android / Media3 / Room** | Equivalentes da plataforma Android. A versão mobile não reusa biblioteca do desktop — reusa as **regras**. |

### Decisões técnicas que a banca pode cobrar

1. **Parágrafo, não linha.** O PDF guarda linhas visuais. Narrar por linha
   é o que torna leitor de tela entrecortado. Reconstruir parágrafos é a
   decisão que gerou o maior ganho medido.
2. **Resolução sob demanda.** A página é rasterizada na escala que a tela
   precisa (`zoom × DPI`), não num DPI fixo. Com DPI fixo, livro de
   formato pequeno era ampliado e o texto saía borrado.
3. **Token de geração.** Ao navegar, a leitura anterior precisa morrer.
   Um `threading.Event` compartilhado tinha corrida: se a thread antiga
   estivesse travada num `await` de rede, não via o sinal e voltava a
   tocar junto com a nova — duas vozes. O token resolve: a thread antiga
   confere se ainda é a corrente antes de qualquer efeito.
4. **Trava reentrante no renderizador.** PyMuPDF não é seguro para acesso
   concorrente, e o renderer é usado pela interface, pelo prefetch, pela
   busca e pelo laço de leitura ao mesmo tempo.
5. **Grifo por UUID.** Apagar pelo índice da lista dependia de a ordem não
   mudar entre desenhar e apagar.
6. **Nenhum teste abre janela.** É isso que permitiu trocar toda a
   interface sem tocar nos testes.

---

## F) Dez perguntas prováveis

**1. Por que voz on-line, e não um motor local?**
Pela marcação temporal. Motores locais não devolvem o instante de cada
palavra, e é isso que sustenta o acompanhamento visual. A contrapartida —
depender de internet — está declarada como limitação na seção 20.

**2. E se não tiver internet?**
Hoje não narra. É limitação declarada, e a solução está em trabalhos
futuros: guardar em disco o áudio já sintetizado.

**3. Como vocês medem a duração do livro sem ter o áudio?**
É estimativa a partir da quantidade de texto, com uma constante de
caracteres por segundo calibrada durante a própria leitura. Seção 14.4.

**4. Funciona com PDF escaneado?**
Não. Precisa de camada de texto. OCR está em trabalhos futuros.

**5. Por que trocaram a interface no meio do projeto?**
A primeira era CustomTkinter. Com destaque por palavra, cada troca
recompunha a imagem inteira da página — 104 ms por palavra. Em Qt a
página é uma cena gráfica e o destaque é só mais um objeto sobre ela:
caiu para 20,5 ms.

**6. Qual foi a maior dificuldade?**
Concorrência. Narração, renderização e busca rodam em paralelo sobre o
mesmo documento, e o PyMuPDF não é seguro para acesso concorrente. A
seção 17.5 lista os defeitos que isso gerou e como foram corrigidos.

**7. Como vocês garantem que a palavra destacada é a certa?**
O sintetizador informa o instante de cada palavra; o player informa a
posição do áudio. O casamento entre a sequência falada e as palavras da
página acerta entre 95,7% e 98,3%, e o trecho que atravessa a página é
tratado com um cursor que guarda página e índice da palavra.

**8. Por que não usaram banco de dados?**
A aplicação é monousuário e local, o volume é pequeno e não há
concorrência de escrita entre processos. JSON com escrita atômica e
backup de arquivo corrompido atende. Seção 12 justifica.

**9. Qual a cobertura de testes?**
122 testes no desktop, 73% em `core/` e `data/`, com lint e testes na
integração contínua a cada envio. No Android são 314 unitários, dos quais
312 passam — as duas falhas estão nomeadas na seção 20.

**10. O que é do desktop e o que é do Android? Compartilham código?**
Não compartilham código, compartilham **regras**. A versão Android é
independente, em Kotlin: PdfBox no lugar do PyMuPDF, Media3 no lugar do
pygame. O que foi portado foi a lógica de preparação de texto e
sincronização — junto com os testes que a validavam, para divergência
aparecer como teste vermelho.

---

## G) Tempo e ensaio

### Como treinar

1. **Ensaie em voz alta, com cronômetro.** Ler na cabeça é 30% mais rápido
   que falar. O tempo só fecha ensaiando.
2. **Ensaie a demonstração separado**, umas cinco vezes, até a sequência
   sair sem pensar. É o bloco que mais descarrila.
3. **Ensaie a passagem do slide 5.** É onde dupla costuma se atrapalhar —
   os dois calam ou os dois falam.
4. **Marque o tempo no slide 6.** Se o Vinícius começar depois de 4:40,
   corte conforme abaixo.
5. **Ensaie uma vez com alguém assistindo.** Falar para parede é fácil.

### O que cortar se estiver sobrando

Nesta ordem:

1. **Slide 8 inteiro** (acompanhamento e legibilidade) → vira uma frase:
   *"o contraste passou de onze pares reprovados para zero."* — economiza 40s
2. **O quarto passo da demo** (barra de tempo) — economiza 20s
3. **Slide 7 reduzido** a dois números: *"a pausa caiu de 1,39 para 0,45
   segundo, e o silêncio por minuto caiu 87%."* — economiza 30s
4. **Slide 9** reduzido às limitações, cortando os números de teste — 15s

**Nunca corte:** a pergunta norteadora (slide 2), a demonstração e a
conclusão. São eles que a banca lembra.

### Se estiver faltando conteúdo

Não invente. Puxe os slides de reserva: 11 (busca, grifos, modo leitura) e
12 (versão Android). Melhor terminar em 7 minutos com segurança do que
encher 8 com enrolação.

### No dia

- Falem **mais devagar** do que parece natural. Nervosismo acelera.
- Quem não está falando olha para a banca, não para o colega.
- Pergunta que vocês não sabem: *"não medimos isso"* é resposta válida e
  melhor do que inventar. O documento declara o que não foi medido — usem
  isso a favor.
