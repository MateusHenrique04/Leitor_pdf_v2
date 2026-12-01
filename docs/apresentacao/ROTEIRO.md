# Roteiro da apresentação — 8 minutos, dois apresentadores

Deck: [`Ler-Comigo-banca.pptx`](Ler-Comigo-banca.pptx) (12 slides, os
dois ultimos de reserva).
Cada slide traz este mesmo roteiro nas **anotações do apresentador** — no
PowerPoint, Apresentação de Slides → Modo de Exibição do Apresentador.

Divisão: **Mateus** abre e demonstra (0:00–4:00), **Vinícius** explica e
fecha (4:00–8:00).

---

## Linha do tempo

| Tempo | Slide | Quem | Bloco |
|---|---|---|---|
| 0:00 – 0:20 | 1 | Mateus | Abertura |
| 0:20 – 1:10 | 2 | Mateus | O problema |
| 1:10 – 2:00 | 3 | Mateus | O que construímos |
| 2:00 – 4:00 | 4 | Mateus | **Demonstração ao vivo** |
| 4:00 – 4:10 | 5 | Mateus → Vinícius | Passagem |
| 4:10 – 5:20 | 6 | Vinícius | Como o destaque é sincronizado |
| 5:20 – 6:20 | 7 | Vinícius | Resultado: fluidez |
| 6:20 – 7:10 | 8 | Vinícius | Resultado: acompanhamento e interface |
| 7:10 – 7:40 | 9 | Vinícius | Qualidade e limitações |
| 7:40 – 8:00 | 10 | Vinícius | Conclusão |
| — | 11 | — | Reserva: busca, grifos, modo leitura |
| — | 12 | — | Reserva: versao Android |

Oito minutos passam rápido. O bloco que **não** pode ser cortado é a
demonstração; se o tempo apertar, resuma os slides 7 e 8 em uma frase
cada ("o silêncio caiu 87%", "o contraste passou de 11 reprovados para
zero") e vá direto para a conclusão.

---

## Demonstração — roteiro fixo (slide 4)

Dois minutos. Não improvise, não abra menu que não esteja na lista, não
mostre código.

1. Clicar no **René Descartes** na biblioteca. Ele abre na página salva.
   → *"ele guarda onde eu parei"*
2. Dar **play**. Esperar o áudio começar de fato antes de falar.
3. Falar por cima, sem pressa:
   → *"o trecho que está sendo lido fica com fundo azul claro, e a
   palavra falada neste instante fica em azul forte"*
4. Clicar numa palavra difícil → aparece a definição.
5. **Tab** → modo leitura, as colunas laterais somem.
6. **Tab** de novo e **pausar**.

### Antes de entrar na sala

- [ ] Conectar o cabo do projetor **e testar o som com ele ligado**
- [ ] Abrir o app e dar play uma vez, para confirmar que a narração sai
- [ ] Confirmar que há internet (a síntese de voz é on-line)
- [ ] Deixar o livro já na biblioteca, não abrir arquivo na hora
- [ ] Fechar notificações, e-mail e qualquer janela pessoal
- [ ] Deixar o deck já aberto no modo apresentador, numa segunda janela

### Se a demonstração falhar

Não insista, não tente duas vezes. Diga:

> *"A narração depende de conexão; vou mostrar pelas telas."*

e passe para o slide 5, que tem a captura da leitura com o destaque. Os
slides 5 e 11 cobrem tudo o que a demo mostraria. **Custa 15 segundos;
insistir custa dois minutos.**

---

## Perguntas prováveis e respostas curtas

**"Por que não usar uma voz local, sem internet?"**
Qualidade e, principalmente, marcação temporal. Os motores locais não
devolvem o instante em que cada palavra é falada, e é exatamente isso
que sustenta o acompanhamento visual do trabalho.

**"E se não tiver internet?"**
Hoje não narra. Está declarado como limitação na seção 20 e como
trabalho futuro na 21 — a solução é guardar o áudio gerado em disco.

**"Como vocês medem a duração do livro sem ter o áudio?"**
É estimativa por quantidade de texto, com uma constante de caracteres
por segundo calibrada durante a própria leitura. Seção 14.4.

**"Funciona com PDF escaneado?"**
Não. É preciso camada de texto. OCR está em trabalhos futuros.

**"Por que trocaram a interface no meio do projeto?"**
A primeira era CustomTkinter. Com o destaque por palavra, cada troca
recompunha a imagem inteira da página — 104 ms por palavra. Em Qt a
página é uma cena gráfica e o destaque é só mais um objeto sobre ela.

**"Qual foi a maior dificuldade?"**
Concorrência. Narração, renderização e busca rodam em paralelo sobre o
mesmo documento, e o PyMuPDF não é seguro para acesso concorrente. A
seção 17.5 lista os defeitos que isso gerou e como foram corrigidos.

**"O que cada um fez?"**
Seção 27, levantada a partir do histórico do repositório.

---

## Antes de apresentar

- [ ] Ensaiar uma vez inteiro, com cronômetro — o tempo só fecha
      ensaiando
- [ ] Ensaiar a passagem do slide 5 (é onde dupla costuma se atrapalhar)
- [ ] Levar o `.pptx` em pendrive **e** enviado para o próprio e-mail
- [ ] Rodar `checar_audio.py` no notebook, com o projetor ligado
- [ ] Se for mostrar o app Android, instalar o APK no celular antes
      (ver [`../MOBILE.md`](../MOBILE.md)) — nao conte com emulador
