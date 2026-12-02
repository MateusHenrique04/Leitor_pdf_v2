# Roteiro da apresentação — Ler Comigo

**8 minutos · dois apresentadores: Mateus e Vinícius · sem slides.**

Não haverá projeção de slides. O recurso visual é o **próprio
aplicativo**, aberto na tela do começo ao fim. Isso muda duas coisas:

- A fala precisa **sinalizar a estrutura** em voz alta ("são cinco
  etapas", "primeiro...", "segundo..."), porque não há tópico na tela
  para a banca se apoiar.
- **Menos números.** Número só convence quando dá para ler; falado em
  sequência, vira ruído. Este roteiro usa cinco números no total, cada um
  dito devagar e uma vez só.

Deixe a aplicação aberta já na biblioteca antes de começar. Ela é o seu
slide.

---

## A) Roteiro com tempos

| Tempo | Quem | Bloco | O que a banca vê |
|---|---|---|---|
| 0:00 – 0:30 | Mateus | Abertura e o problema | App parado na biblioteca |
| 0:30 – 1:10 | Mateus | A pergunta norteadora | App parado |
| 1:10 – 1:40 | Mateus | O que construímos | App parado |
| **1:40 – 4:10** | **Mateus** | **Demonstração (2min30)** | **O app em uso** |
| 4:10 – 4:20 | ambos | Passagem | App pausado |
| 4:20 – 5:30 | Vinícius | Como funciona por dentro | App pausado na página |
| 5:30 – 6:20 | Vinícius | O que medimos e melhoramos | App pausado |
| 6:20 – 7:00 | Vinícius | Arquitetura e qualidade | App pausado |
| 7:00 – 7:30 | Vinícius | Limitações | App pausado |
| 7:30 – 8:00 | Vinícius | Conclusão | App pausado |

Mateus fala 4:10, Vinícius 3:50. A demonstração entra **mais cedo** do que
numa apresentação com slides: sem projeção, quanto antes a banca vir algo
funcionando, melhor.

---

## B) Texto de fala

> Fale, não leia. Decore a **ideia** de cada parágrafo, não as palavras.
> Frases curtas. Pausa no ponto final.

### MATEUS — abertura e o problema · 0:00 – 0:30

> Boa noite. Eu sou o Mateus, este é o Vinícius, e nosso trabalho é o
> Ler Comigo.
>
> É um leitor de PDF que lê o livro em voz alta e destaca, na própria
> página, a palavra que está sendo falada naquele instante.
>
> O problema que nos trouxe até aqui é o seguinte.

### MATEUS — a pergunta norteadora · 0:30 – 1:10

> Quem precisa ouvir um PDF hoje tem três caminhos, e os três falham.
>
> O leitor de tela lê na ordem em que o texto foi gravado no arquivo. Ele
> não distingue parágrafo de quebra de linha. A narração sai picotada, com
> pausa no meio da frase.
>
> O "ler em voz alta" do Acrobat narra por linha visual, e não marca a
> palavra na página.
>
> E o audiolivro resolve a leitura, mas não aceita o seu PDF: depende de
> um catálogo gravado por uma editora.
>
> Então a pergunta do trabalho é: **dá para narrar um PDF qualquer, com
> voz sintetizada, e destacar na página a palavra pronunciada a cada
> instante, sem gravação prévia?**

*(Diga a pergunta devagar. É a frase que organiza tudo o que vem depois.)*

### MATEUS — o que construímos · 1:10 – 1:40

> A resposta é este aplicativo. São duas implementações: uma de desktop,
> em Python, e uma versão Android, em Kotlin.
>
> Ele abre qualquer PDF que tenha camada de texto e narra em português,
> inglês e espanhol.
>
> Não tem servidor nem banco de dados: tudo é arquivo local. A única coisa
> que sai da máquina é o texto enviado ao sintetizador de voz.
>
> Em vez de descrever, deixa eu mostrar funcionando.

### MATEUS — demonstração · 1:40 – 4:10

Roteiro completo na seção C. Fale **por cima** da ação. Não narre o óbvio
("agora eu clico aqui") — comente o que a banca não perceberia sozinha.

### PASSAGEM · 4:10 – 4:20

> **Mateus:** Isso é o que o usuário vê. O Vinícius explica agora como
> funciona por dentro.
>
> **Vinícius:** Obrigado, Mateus.

*(Mateus pausa a narração e dá um passo para o lado. Não fique mexendo no
computador enquanto o colega fala.)*

### VINÍCIUS — como funciona por dentro · 4:20 – 5:30

> O que vocês acabaram de ver acontece em cinco etapas. Vou pelas cinco,
> rápido.
>
> **Primeira: extrair.** A biblioteca PyMuPDF devolve o texto da página e,
> junto, o retângulo de cada palavra. Guardar essa caixa é o que torna o
> destaque possível lá na frente.
>
> **Segunda: agrupar.** O PDF guarda linhas visuais, não frases. A gente
> remonta os parágrafos e junta as frases em trechos de mais ou menos
> duzentos e quarenta caracteres. Esta etapa é a que mais mudou o
> resultado final.
>
> **Terceira: sintetizar.** O edge-tts devolve o áudio e também o instante
> em que cada palavra é falada. É esse recurso que viabiliza o trabalho.
> Sem ele, teríamos que adivinhar a posição pelo tempo decorrido — e o
> destaque dessincronizaria na primeira pausa.
>
> **Quarta: casar.** A sequência de palavras faladas é casada com as
> palavras da página, para saber qual retângulo acender.
>
> **Quinta: destacar.** O relógio do tocador de áudio diz, a cada trinta
> milissegundos, qual palavra deve estar acesa.

### VINÍCIUS — o que medimos e melhoramos · 5:30 – 6:20

> A primeira versão era entrecortada, e isso a gente mediu em vez de
> julgar no ouvido.
>
> A pausa entre um trecho e outro caiu de **um segundo e quatro décimos
> para menos de meio segundo**.
>
> Mas o número isolado engana. O ganho de verdade é qualitativo: antes,
> como a unidade de fala era a linha visual, a maior parte das pausas caía
> **no meio da oração**. Depois da reconstrução dos parágrafos, toda pausa
> cai em fim de frase. É uma diferença que se ouve.
>
> No acompanhamento visual, o aplicativo localiza na página entre
> **noventa e seis e noventa e oito por cento** das palavras faladas.

### VINÍCIUS — arquitetura e qualidade · 6:20 – 7:00

> A aplicação é dividida em três camadas, com uma regra rígida: a camada
> de lógica e a de dados **nunca** importam a camada de interface.
>
> Isso não é formalidade. Foi essa regra que permitiu reescrever a
> interface inteira, de Tkinter para Qt, **sem alterar um único teste**.
>
> A troca teve motivo medido: com destaque por palavra, a versão antiga
> recompunha a imagem inteira da página a cada troca. Em Qt, a página é
> uma cena gráfica e o destaque é só mais um objeto sobre ela.
>
> São cento e vinte e dois testes automatizados no desktop, com
> verificação de estilo e testes rodando a cada envio ao repositório.

### VINÍCIUS — limitações · 7:00 – 7:30

> As limitações estão declaradas no trabalho, e nós as assumimos.
>
> Depende de internet, porque a síntese de voz é um serviço on-line.
>
> Só lê PDF com camada de texto: documento digitalizado exigiria OCR.
>
> A duração do livro é estimada, não medida — o áudio não existe antes de
> ser pedido.
>
> E a versão Android está menos validada que a de desktop. Isso está
> escrito no documento, com as falhas nomeadas uma a uma.

### VINÍCIUS — conclusão · 7:30 – 8:00

> Voltando à pergunta do início: dá para narrar um PDF qualquer e destacar
> a palavra falada na própria página, sem gravação prévia?
>
> Dá. E está medido.
>
> Os próximos passos são guardar o áudio em disco, para funcionar sem
> internet; OCR, para documentos digitalizados; e amadurecer a versão
> Android.
>
> Obrigado. Ficamos à disposição da banca.

**Pare aqui.** Não emende assunto novo esperando a primeira pergunta.

---

## C) Roteiro da demonstração

Dois minutos e meio. É o único recurso visual da apresentação — e por isso
o bloco que **não pode** ser improvisado. Não abra menu fora da lista, não
mostre código, não navegue "para procurar" nada.

| # | Ação | O que falar |
|---|---|---|
| 1 | Clicar no **René Descartes** na biblioteca | "Ele abre na página onde eu parei da última vez." |
| 2 | Dar **play** (ou tecla `Espaço`) | **Nada.** Fique em silêncio e deixe a banca ouvir dois ou três segundos. |
| 3 | Apontar o destaque com o cursor | "O trecho em narração fica com fundo azul claro. A palavra falada neste instante fica em azul forte, e a página rola sozinha acompanhando." |
| 4 | Apontar a barra inferior | "Aqui está a posição e a duração estimada do livro. Como o áudio é gerado na hora, não existe arquivo para medir: essa duração vem da quantidade de texto." |
| 5 | **Pausar.** Clicar numa palavra difícil | "Clicando na palavra, vem a definição. Ele detecta o idioma da página para escolher o dicionário certo." |
| 6 | `Esc` e apertar **`Tab`** | "Modo leitura: as colunas laterais somem e a página ocupa a janela inteira." |
| 7 | `Tab` de novo, e deixe pausado | "E volta." |

Sobrou tempo? Mostre a busca com `Ctrl+F`, que varre o documento inteiro.
**Só se sobrar.**

### Antes de entrar na sala

- [ ] Conectar o cabo do projetor **e testar o som com ele ligado**
- [ ] Rodar `python docs/apresentacao/checar_audio.py` no notebook
- [ ] Confirmar que há internet (a síntese de voz é on-line)
- [ ] Deixar o livro **já na biblioteca** — não abra arquivo na hora
- [ ] Deixar a pasta de capturas aberta em segundo plano (plano B)
- [ ] Fechar notificações, e-mail e qualquer janela pessoal
- [ ] Aumentar o volume do sistema antes de começar

### Plano B — sem slides, ele muda

Não há slides para onde fugir. O plano B é **o próprio aplicativo, mudo**,
e as capturas de tela como último recurso.

**Se o áudio não sair:** não insista, não tente duas vezes.

> "A narração depende de conexão com a internet. Vou mostrar o resto da
> aplicação e explicar como o destaque funciona."

Siga a demonstração **sem o som**: passe páginas, abra o dicionário,
mostre os grifos e o modo leitura. Descreva em voz alta o que o destaque
faria. A banca entende — e você mostrou que conhece o próprio sistema.

**Se o aplicativo travar:** feche e reabra; ele retoma na página salva. Se
travar de novo, pare de tentar e abra a pasta de capturas:

```
docs\apresentacao\imagens\
```

As imagens `leitura-destaque.png` e `modo-leitura.png` mostram exatamente
o que a demonstração mostraria. Abra em tela cheia no visualizador de
imagens do Windows.

**Se o PDF não abrir:** use o outro livro da biblioteca. É por isso que há
dois.

---

## E) Guia de estudo técnico

### O fluxo de ponta a ponta, em seis passos

1. `PDFRenderer.text_for_page(n)` extrai **blocos** de texto, não linhas.
   Remove hifenização de fim de linha, descarta cabeçalho e rodapé
   repetidos, junta as linhas — devolve **um parágrafo por linha**.
2. `core.text.build_chunks()` divide em frases, tratando abreviações,
   decimais e reticências, e agrupa frases do mesmo parágrafo em trechos
   de ~240 caracteres.
3. `core.tts.speak()` envia o trecho ao edge-tts e recebe **dois**
   retornos: o MP3 e as marcações temporais por palavra.
4. `PDFRenderer.word_rects(n)` devolve cada palavra da página com seu
   retângulo, em pontos PDF.
5. `core.word_sync.word_bboxes()` casa a sequência falada com a da página
   e devolve, por palavra, instante inicial, final e retângulo.
6. `ReadingMixin._read_loop()` toca o áudio e, a cada 30 ms, consulta a
   posição no player para decidir qual palavra acender.

### Módulos que você precisa saber explicar

**`core/` — lógica, sem nada de interface**

| Arquivo | O que faz |
|---|---|
| `pdf_renderer.py` | Abre o PDF, renderiza a página, extrai texto e caixas das palavras, busca texto, lê o sumário |
| `text.py` | `split_sentences()` e `build_chunks()` |
| `tts.py` | `speak()` — áudio e marcações temporais via edge-tts |
| `player.py` | Toca o MP3 e informa a posição corrente |
| `word_sync.py` | Casa palavra falada com palavra da página |
| `duration.py` | `BookTimeline` — estima duração e converte instante ↔ posição |
| `dictionary.py` | Busca definições, com cache protegido por lock |
| `generation.py` | `GenerationGuard` — cancela trabalho obsoleto entre threads |

**`data/`** — persistência em JSON: `library`, `highlights`, `prefs`,
`history`, e `_jsonio` com escrita atômica e backup de arquivo corrompido.

**`ui/` — duas formas de composição.** Sabendo distinguir, você responde
qualquer pergunta sobre a interface:

- **Região da tela é widget**: `PageView`, `Sidebar`, `TopBar`,
  `TransportBar`, `RightPanel`. Classes próprias, conversam por sinal.
- **Comportamento é mixin** da classe `App`: `ReadingMixin`,
  `HighlightsMixin`, `SearchMixin`, `DictPopupMixin`, `TocMixin`,
  `FocusMixin`.

### Bibliotecas e por que cada uma

| Biblioteca | Por que esta |
|---|---|
| **PyMuPDF** | É a que entrega, junto com o texto, a **coordenada de cada palavra**. Sem isso não há destaque. |
| **edge-tts** | Devolve **marcação temporal por palavra**. Motor local não devolve — foi o requisito que decidiu a escolha. |
| **PySide6 (Qt)** | A página é cena gráfica e o destaque é um objeto sobre ela. Na versão anterior, em CustomTkinter, cada troca de palavra recompunha a imagem inteira. |
| **pygame** | Toca MP3 da memória e informa a posição de reprodução, que é o relógio do destaque. |
| **PdfBox-Android, Media3, Room** | Equivalentes no Android. A versão mobile não reusa biblioteca do desktop — reusa as **regras**. |

### Seis decisões técnicas que a banca pode cobrar

1. **Parágrafo, não linha.** O PDF guarda linhas visuais. Narrar por linha
   é o que torna o leitor de tela entrecortado. Reconstruir parágrafos foi
   a decisão de maior ganho medido.
2. **Resolução sob demanda.** A página é rasterizada na escala que a tela
   precisa (zoom × DPI), não num DPI fixo. Com DPI fixo, livro de formato
   pequeno era ampliado e o texto saía borrado.
3. **Token de geração.** Ao navegar, a leitura anterior precisa morrer. Um
   sinalizador compartilhado tinha corrida: se a thread antiga estivesse
   travada esperando a rede, não via o sinal e voltava a tocar junto com a
   nova — duas vozes ao mesmo tempo. O token resolve.
4. **Trava reentrante no renderizador.** O PyMuPDF não é seguro para
   acesso concorrente, e o renderizador é usado pela interface, pelo
   prefetch, pela busca e pelo laço de leitura ao mesmo tempo.
5. **Grifo identificado por UUID.** Apagar pelo índice da lista dependia
   de a ordem não mudar entre desenhar e apagar.
6. **Nenhum teste abre janela.** É isso que permitiu trocar toda a
   interface sem tocar nos testes.

---

## F) Dez perguntas prováveis

**1. Por que voz on-line, e não um motor local?**
Pela marcação temporal. Motores locais não devolvem o instante de cada
palavra, e é isso que sustenta o acompanhamento visual. Depender de
internet é a contrapartida, declarada como limitação.

**2. E se não tiver internet?**
Hoje não narra. É limitação declarada, e a solução está em trabalhos
futuros: guardar em disco o áudio já sintetizado.

**3. Como medem a duração do livro sem ter o áudio?**
Estimativa a partir da quantidade de texto, com uma constante de
caracteres por segundo calibrada durante a própria leitura.

**4. Funciona com PDF escaneado?**
Não. Precisa de camada de texto. OCR está em trabalhos futuros.

**5. Por que trocaram a interface no meio do projeto?**
A primeira era CustomTkinter. Com destaque por palavra, cada troca
recompunha a imagem inteira da página. Em Qt a página é cena gráfica e o
destaque é só mais um objeto sobre ela — o custo caiu cerca de cinco vezes.

**6. Qual foi a maior dificuldade?**
Concorrência. Narração, renderização e busca rodam em paralelo sobre o
mesmo documento, e o PyMuPDF não é seguro para acesso concorrente.

**7. Como garantem que a palavra destacada é a certa?**
O sintetizador informa o instante de cada palavra, e o player informa a
posição do áudio. O casamento entre a sequência falada e as palavras da
página acerta entre 96% e 98%, e o trecho que atravessa a página é tratado
com um cursor que guarda página e índice da palavra.

**8. Por que não usaram banco de dados?**
A aplicação é monousuário e local, o volume é pequeno e não há
concorrência de escrita entre processos. JSON com escrita atômica e backup
de arquivo corrompido atende.

**9. Qual a cobertura de testes?**
122 testes no desktop, 73% em `core/` e `data/`, com lint e testes na
integração contínua a cada envio. No Android são 314 unitários, dos quais
312 passam — as duas falhas estão nomeadas no documento.

**10. O que é do desktop e o que é do Android? Compartilham código?**
Não compartilham código, compartilham **regras**. A versão Android é
independente, em Kotlin: PdfBox no lugar do PyMuPDF, Media3 no lugar do
pygame. O que foi portado foi a lógica de preparação de texto e
sincronização, junto com os testes que a validavam.

---

## G) Tempo e ensaio

### Como treinar

1. **Ensaie em voz alta, com cronômetro.** Ler na cabeça é cerca de 30%
   mais rápido que falar. O tempo só fecha ensaiando de verdade.
2. **Ensaie a demonstração separado**, umas cinco vezes, até a sequência
   sair sem pensar. É o bloco que mais descarrila — e, sem slides, o único
   recurso visual que vocês têm.
3. **Ensaie a passagem aos 4:10.** É onde dupla se atrapalha: ou os dois
   calam, ou os dois falam juntos.
4. **Cronometre o ponto de corte.** Se o Vinícius começar depois de 4:30,
   corte conforme a lista abaixo.
5. **Ensaie uma vez com alguém assistindo.** Falar para a parede é fácil.

### O que cortar, nesta ordem

1. **O bloco "arquitetura e qualidade" inteiro** vira uma frase: *"a
   lógica é separada da interface, e foi isso que permitiu reescrever a
   interface sem mexer nos testes."* — economiza 40s
2. **Passo 4 da demonstração** (barra de tempo) — economiza 20s
3. **A segunda metade de "o que medimos"**, ficando só na pausa que caiu
   de 1,4 para meio segundo — economiza 25s
4. **Limitações** reduzidas a duas: internet e PDF escaneado — 15s

**Nunca corte:** a pergunta norteadora, a demonstração e a conclusão. São
as três coisas que a banca lembra.

### Se faltar conteúdo

Não invente. Mostre a busca no documento (`Ctrl+F`) e os grifos, ou fale
da versão Android. Melhor terminar em sete minutos com segurança do que
encher oito com enrolação.

### No dia

- Falem **mais devagar** do que parece natural. Nervosismo acelera.
- Quem não está falando olha para a banca, não para o colega nem para a
  tela.
- Sem slides, **a tela é o aplicativo**: deixe-o numa página com texto,
  não numa tela vazia, enquanto estiverem falando.
- Pergunta que vocês não sabem responder: *"não medimos isso"* é resposta
  válida, e melhor do que inventar. O documento declara o que não foi
  medido — usem isso a favor.
