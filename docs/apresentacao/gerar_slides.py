"""
Gera o .pptx da apresentação de banca do Ler Comigo (8 minutos, dois
apresentadores).

Os números citados nos slides vêm das seções 17 e 18 do TCC e são
reprodutíveis. Não acrescente nada aqui que não esteja medido lá.

    python docs/apresentacao/gerar_slides.py
"""
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Cm, Pt

BASE = Path(__file__).resolve().parent
IMG = BASE / "imagens"
SAIDA = BASE / "Ler-Comigo-banca.pptx"

# Paleta: o vermelho é o mesmo do aplicativo (config.C["red"]).
VERMELHO = RGBColor(0xCC, 0x00, 0x00)
GRAFITE = RGBColor(0x1A, 0x1A, 0x1A)
CINZA = RGBColor(0x5A, 0x5A, 0x5A)
CLARO = RGBColor(0xF5, 0xF5, 0xF5)
BRANCO = RGBColor(0xFF, 0xFF, 0xFF)
FONTE = "Arial"

L, A = Cm(33.87), Cm(19.05)   # 16:9


def novo_deck() -> Presentation:
    prs = Presentation()
    prs.slide_width, prs.slide_height = L, A
    return prs


def slide_vazio(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    fundo = s.background.fill
    fundo.solid()
    fundo.fore_color.rgb = BRANCO
    return s


def caixa(slide, x, y, cx, cy, texto, tam=18, cor=GRAFITE, negrito=False,
          alinhar=PP_ALIGN.LEFT, espaco=1.0):
    tb = slide.shapes.add_textbox(x, y, cx, cy)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    linhas = texto.split("\n")
    for i, linha in enumerate(linhas):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = alinhar
        p.line_spacing = espaco
        r = p.add_run()
        r.text = linha
        r.font.size = Pt(tam)
        r.font.bold = negrito
        r.font.color.rgb = cor
        r.font.name = FONTE
    return tb


def barra_titulo(slide, titulo, etapa=None):
    """Título do slide com a tarja vermelha à esquerda."""
    tarja = slide.shapes.add_shape(1, Cm(1.6), Cm(1.2), Cm(0.22), Cm(1.3))
    tarja.fill.solid()
    tarja.fill.fore_color.rgb = VERMELHO
    tarja.line.fill.background()
    tarja.shadow.inherit = False
    caixa(slide, Cm(2.2), Cm(1.15), Cm(24), Cm(1.5), titulo, tam=30, negrito=True)
    if etapa:
        caixa(slide, Cm(27.5), Cm(1.35), Cm(5), Cm(1), etapa, tam=12, cor=CINZA,
              alinhar=PP_ALIGN.RIGHT)


def imagem(slide, nome, x, y, largura):
    caminho = IMG / nome
    if caminho.exists():
        return slide.shapes.add_picture(str(caminho), x, y, width=largura)
    return None


def notas(slide, texto):
    slide.notes_slide.notes_text_frame.text = texto


def tabela(slide, dados, x, y, cx, cy, tam=14):
    linhas, cols = len(dados), len(dados[0])
    forma = slide.shapes.add_table(linhas, cols, x, y, cx, cy)
    tb = forma.table
    for i, linha in enumerate(dados):
        for j, valor in enumerate(linha):
            cel = tb.cell(i, j)
            cel.text = str(valor)
            p = cel.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER if j else PP_ALIGN.LEFT
            for r in p.runs:
                r.font.size = Pt(tam)
                r.font.name = FONTE
                r.font.bold = (i == 0)
                r.font.color.rgb = BRANCO if i == 0 else GRAFITE
            cel.fill.solid()
            cel.fill.fore_color.rgb = VERMELHO if i == 0 else (
                CLARO if i % 2 else BRANCO)
            cel.vertical_anchor = MSO_ANCHOR.MIDDLE
    return tb


# ──────────────────────────────────────────────────────────────────
# Slides
# ──────────────────────────────────────────────────────────────────

def construir():
    prs = novo_deck()

    # 1 ── capa ────────────────────────────────────────────────────
    s = slide_vazio(prs)
    faixa = s.shapes.add_shape(1, 0, 0, L, Cm(0.45))
    faixa.fill.solid()
    faixa.fill.fore_color.rgb = VERMELHO
    faixa.line.fill.background()
    faixa.shadow.inherit = False
    caixa(s, Cm(2.5), Cm(5.2), Cm(29), Cm(3), "LER COMIGO", tam=60, negrito=True,
          alinhar=PP_ALIGN.CENTER)
    caixa(s, Cm(3.5), Cm(8.2), Cm(27), Cm(2.4),
          "Leitor de PDF com narração sintetizada e acompanhamento\n"
          "visual sincronizado palavra a palavra",
          tam=20, cor=CINZA, alinhar=PP_ALIGN.CENTER, espaco=1.3)
    caixa(s, Cm(2.5), Cm(12.4), Cm(29), Cm(2.6),
          "Mateus Henrique Silva Souza   ·   Vinícius Nunes Benedito",
          tam=17, alinhar=PP_ALIGN.CENTER)
    caixa(s, Cm(2.5), Cm(13.8), Cm(29), Cm(2.4),
          "Orientador: Prof. Euller da Silva Ferreira\n"
          "Ciência da Computação — Universidade de Franca (Unifran) — 2026",
          tam=13, cor=CINZA, alinhar=PP_ALIGN.CENTER, espaco=1.3)
    notas(s, "[MATEUS] 0:00–0:20\n\n"
             "Boa noite. Somos Mateus e Vinícius. Nosso trabalho é o Ler Comigo: "
             "um leitor de PDF que lê o livro em voz alta e destaca na própria "
             "página a palavra que está sendo falada naquele instante.\n\n"
             "TROCAR SLIDE.")

    # 2 ── problema ────────────────────────────────────────────────
    s = slide_vazio(prs)
    barra_titulo(s, "O problema", "1 / 9")
    caixa(s, Cm(2.2), Cm(3.6), Cm(14.5), Cm(10),
          "Quem precisa ouvir um PDF hoje tem três caminhos, e os três falham:\n\n"
          "•  Leitores de tela leem na ordem do arquivo — quebram o texto\n"
          "    em linhas visuais, não em frases, e não mostram a página.\n\n"
          "•  O \"Ler em voz alta\" do Acrobat narra por linha visual e não\n"
          "    destaca a palavra sobre a página.\n\n"
          "•  Audiolivros não aceitam o PDF do usuário: dependem de\n"
          "    gravação prévia de um catálogo fechado.\n\n"
          "Nenhum deles permite acompanhar com os olhos o que está\n"
          "sendo falado, na página original.",
          tam=15, espaco=1.25)
    cartao = s.shapes.add_shape(1, Cm(18.4), Cm(4.2), Cm(13.5), Cm(8.6))
    cartao.fill.solid()
    cartao.fill.fore_color.rgb = CLARO
    cartao.line.color.rgb = RGBColor(0xDD, 0xDD, 0xDD)
    cartao.shadow.inherit = False
    caixa(s, Cm(19.2), Cm(5.0), Cm(12), Cm(7),
          "Pergunta norteadora\n\n"
          "É possível narrar um PDF qualquer com voz\n"
          "sintetizada e destacar, na própria página\n"
          "renderizada, a palavra pronunciada a cada\n"
          "instante — sem gravação prévia?",
          tam=17, espaco=1.35)
    notas(s, "[MATEUS] 0:20–1:10\n\n"
             "O problema não é falta de leitor de voz — é falta de acompanhamento "
             "visual. Leitor de tela lê na ordem do arquivo e quebra o texto em "
             "linhas, não em frases. O Acrobat narra por linha e não marca a palavra. "
             "Audiolivro não aceita o SEU PDF.\n\n"
             "Daí a pergunta norteadora do trabalho. (ler o cartão)\n\n"
             "TROCAR SLIDE.")

    # 3 ── a solução ───────────────────────────────────────────────
    s = slide_vazio(prs)
    barra_titulo(s, "O que construímos", "2 / 9")
    imagem(s, "tela-inicial.png", Cm(17.6), Cm(4.0), Cm(14.8))
    caixa(s, Cm(2.2), Cm(3.6), Cm(14.5), Cm(11),
          "Aplicação desktop em Python, processo único, sem servidor\n"
          "e sem banco de dados.\n\n"
          "•  Abre qualquer PDF com camada de texto\n"
          "•  Narra com voz neural em PT, EN e ES\n"
          "•  Destaca a palavra falada sobre a página\n"
          "•  Dicionário por clique na palavra\n"
          "•  Grifos persistentes e exportáveis\n"
          "•  Biblioteca com progresso por livro\n"
          "•  Modo foco com temporizador\n\n"
          "Todo o estado fica em arquivos JSON locais:\n"
          "nada do usuário sai da máquina, exceto o texto\n"
          "enviado ao sintetizador de voz.",
          tam=15, espaco=1.25)
    notas(s, "[MATEUS] 1:10–2:00\n\n"
             "É um aplicativo de desktop em Python. Abre qualquer PDF que tenha "
             "camada de texto, narra em três idiomas e destaca a palavra falada.\n\n"
             "Tem dicionário por clique, grifos que ficam salvos, biblioteca com "
             "progresso e modo foco.\n\n"
             "Importante para a banca: não tem servidor nem banco. Tudo é arquivo "
             "local. A única coisa que sai da máquina é o texto que vai para o "
             "sintetizador — isso está na seção 19, de privacidade.\n\n"
             "TROCAR SLIDE — agora a demonstração.")

    # 4 ── demonstração ────────────────────────────────────────────
    s = slide_vazio(prs)
    fundo = s.background.fill
    fundo.solid()
    fundo.fore_color.rgb = GRAFITE
    caixa(s, Cm(2.5), Cm(6.4), Cm(29), Cm(3), "DEMONSTRAÇÃO", tam=54,
          negrito=True, cor=BRANCO, alinhar=PP_ALIGN.CENTER)
    caixa(s, Cm(2.5), Cm(10.2), Cm(29), Cm(2),
          "abrir livro  ·  iniciar narração  ·  destaque palavra a palavra  ·  "
          "dicionário  ·  modo leitura",
          tam=16, cor=RGBColor(0xBB, 0xBB, 0xBB), alinhar=PP_ALIGN.CENTER)
    notas(s, "[MATEUS] 2:00–4:00 — DOIS MINUTOS, O BLOCO MAIS IMPORTANTE\n\n"
             "ROTEIRO FIXO (não improvise, não explore menu):\n"
             "1. Clicar no Descartes na biblioteca — já abre na página salva.\n"
             "2. Apontar: 'ele guarda onde eu parei'.\n"
             "3. Dar play. ESPERAR o áudio começar e mostrar a palavra acendendo.\n"
             "4. Falar por cima: 'o trecho fica em azul claro, e a palavra que está "
             "sendo falada agora fica em azul forte'.\n"
             "5. Clicar numa palavra difícil — aparece a definição.\n"
             "6. Apertar Tab — modo leitura, as laterais somem.\n"
             "7. Apertar Tab de novo e PAUSAR.\n\n"
             "SE O ÁUDIO FALHAR: não insista. Dizer 'a narração depende de "
             "conexão, vou mostrar pelas telas' e ir para o próximo slide, que "
             "tem as capturas. Os slides 5 e 6 cobrem tudo.\n\n"
             "TESTAR O ÁUDIO ANTES, COM O CABO DO PROJETOR JÁ LIGADO.")

    # 5 ── telas (reserva da demo) ─────────────────────────────────
    s = slide_vazio(prs)
    barra_titulo(s, "Narração com destaque palavra a palavra", "3 / 9")
    imagem(s, "leitura-destaque.png", Cm(2.2), Cm(3.5), Cm(19.5))
    caixa(s, Cm(22.6), Cm(4.0), Cm(9.6), Cm(10),
          "O trecho em narração\nrecebe fundo azul claro.\n\n"
          "A palavra pronunciada\nnaquele instante fica em\nazul saturado.\n\n"
          "A barra inferior mostra a\nposição e a duração\nestimada do livro —\n"
          "aqui, 2 h 35 min.\n\n"
          "A página rola sozinha\nacompanhando a leitura.",
          tam=14, espaco=1.3)
    notas(s, "[MATEUS] reserva da demo / passagem rápida\n\n"
             "Se a demo correu bem, passar em 10 segundos: 'é o que vocês acabaram "
             "de ver'. Se a demo falhou, é AQUI que você explica com calma.\n\n"
             "Ponto a destacar: a duração do livro é estimada, porque o áudio é "
             "gerado sob demanda — não existe arquivo pronto para medir.\n\n"
             "PASSAR PARA O VINÍCIUS.")

    # 6 ── como funciona ───────────────────────────────────────────
    s = slide_vazio(prs)
    barra_titulo(s, "Como o destaque é sincronizado", "4 / 9")
    # Sem quebra manual no corpo: a própria caixa quebra na largura do
    # cartão. Com \n a linha quebrava duas vezes e sobrava palavra solta.
    passos = [
        ("1", "Extrair", "PyMuPDF devolve o texto e o retângulo de cada palavra "
                         "na página"),
        ("2", "Agrupar", "As frases são remontadas em parágrafos e reunidas em "
                         "trechos de ~240 caracteres"),
        ("3", "Sintetizar", "edge-tts devolve o áudio e também o instante em que "
                            "cada palavra é falada"),
        ("4", "Casar", "As palavras faladas são casadas com as da página — "
                       "acerto de 95,7% a 98,3%"),
        ("5", "Destacar", "O relógio do player diz qual palavra acender naquele "
                          "momento"),
    ]
    x = Cm(1.9)
    for num, titulo, corpo in passos:
        cartao = s.shapes.add_shape(1, x, Cm(4.4), Cm(5.9), Cm(9.4))
        cartao.fill.solid()
        cartao.fill.fore_color.rgb = CLARO
        cartao.line.color.rgb = RGBColor(0xDD, 0xDD, 0xDD)
        cartao.shadow.inherit = False
        caixa(s, x + Cm(0.45), Cm(4.8), Cm(5), Cm(1.4), num, tam=32, negrito=True,
              cor=VERMELHO)
        caixa(s, x + Cm(0.45), Cm(6.6), Cm(5.1), Cm(1.1), titulo, tam=19,
              negrito=True)
        caixa(s, x + Cm(0.45), Cm(8.0), Cm(5.1), Cm(5.2), corpo, tam=14,
              cor=CINZA, espaco=1.3)
        x += Cm(6.3)
    caixa(s, Cm(1.9), Cm(14.6), Cm(30), Cm(3),
          "O sintetizador devolve marcação temporal por palavra. Sem isso, o "
          "destaque teria de ser adivinhado pelo tempo decorrido — e "
          "dessincronizaria a cada pausa ou mudança de velocidade.",
          tam=16, cor=CINZA, espaco=1.35)
    notas(s, "[VINÍCIUS] 4:00–5:20\n\n"
             "Esta é a parte técnica central. Cinco etapas.\n\n"
             "O PyMuPDF dá o texto E a caixa de cada palavra. Remontamos parágrafos "
             "— isso importa, porque o PDF guarda linhas visuais, não frases.\n\n"
             "O edge-tts devolve o áudio e também o instante de cada palavra. É esse "
             "recurso que torna o trabalho possível: sem ele, teríamos que adivinhar "
             "a posição pelo tempo e perderíamos o sincronismo na primeira pausa.\n\n"
             "Casamos a sequência falada com as palavras da página: acertamos entre "
             "95,7% e 98,3%.\n\n"
             "TROCAR SLIDE.")

    # 7 ── resultado: fluidez ──────────────────────────────────────
    s = slide_vazio(prs)
    barra_titulo(s, "Resultado: fluidez da narração", "5 / 9")
    tabela(s, [
        ["Métrica", "Antes", "Depois", "Variação"],
        ["Pausa entre trechos", "1,39 s", "0,45 s", "−68%"],
        ["Silêncio por minuto de leitura", "~9,4 s", "~1,2 s", "−87%"],
        ["Unidades de fala por página", "49", "11", "−78%"],
        ["Palavras por unidade (média)", "9", "25", "+178%"],
    ], Cm(2.2), Cm(4.2), Cm(18.5), Cm(10.2), tam=17)
    caixa(s, Cm(22.0), Cm(4.6), Cm(10.2), Cm(11),
          "Mudança qualitativa\n\n"
          "Antes, as unidades de fala\neram linhas visuais: a maior\n"
          "parte das pausas caía no\nmeio da oração.\n\n"
          "Depois da reconstrução dos\nparágrafos, toda pausa cai\n"
          "em fim de frase ou de\nparágrafo.",
          tam=16, espaco=1.4)
    notas(s, "[VINÍCIUS] 5:20–6:20\n\n"
             "A primeira versão era entrecortada. Medimos o silêncio entre trechos "
             "usando as próprias marcações do sintetizador e o relógio do player.\n\n"
             "A pausa caiu de 1,39 para 0,45 segundo. Por minuto de leitura, o "
             "silêncio caiu de 9,4 para 1,2 segundo.\n\n"
             "Mas o número isolado engana: o ganho real é qualitativo. Antes a pausa "
             "caía no meio da oração, porque a unidade era a linha visual. Agora cai "
             "em fim de frase.\n\n"
             "TROCAR SLIDE.")

    # 8 ── resultado: acompanhamento e interface ───────────────────
    s = slide_vazio(prs)
    barra_titulo(s, "Resultado: acompanhamento e interface", "6 / 9")
    tabela(s, [
        ["Acompanhamento visual", "Antes", "Depois"],
        ["Marcações temporais por trecho", "0 (inoperante)", "47 de 47 palavras"],
        ["Palavras localizadas na página", "—", "95,7% a 98,3%"],
        ["Custo do mapeamento por trecho", "~400 ms", "0 a 4 ms"],
        ["Custo de redesenho por palavra", "104 ms", "20,5 ms"],
    ], Cm(2.2), Cm(4.0), Cm(17.5), Cm(7.8), tam=15)
    tabela(s, [
        ["Legibilidade (WCAG 2.1)", "Antes", "Depois"],
        ["Pares texto/fundo abaixo do mínimo", "11 de 19", "0 de 20"],
        ["Menor razão de contraste observada", "1,40:1", "4,54:1"],
    ], Cm(2.2), Cm(12.8), Cm(17.5), Cm(4.2), tam=15)
    imagem(s, "dicionario.png", Cm(21.6), Cm(5.0), Cm(11.4))
    notas(s, "[VINÍCIUS] 6:20–7:10\n\n"
             "O acompanhamento por palavra estava inoperante: zero marcações "
             "chegavam. Hoje chegam todas — 47 em 47 palavras — e o custo de mapear "
             "caiu de 400 milissegundos para praticamente zero.\n\n"
             "Também auditamos contraste pelo critério 1.4.3 da WCAG: 11 dos 19 "
             "pares de texto e fundo estavam abaixo do mínimo legível. Hoje são "
             "zero em 20. Isso num trabalho sobre acessibilidade não é detalhe.\n\n"
             "À direita, o dicionário: clique na palavra, definição na hora.\n\n"
             "TROCAR SLIDE.")

    # 9 ── qualidade e limitações ──────────────────────────────────
    s = slide_vazio(prs)
    barra_titulo(s, "Qualidade do código e limitações", "7 / 9")
    caixa(s, Cm(2.2), Cm(3.8), Cm(14.5), Cm(10),
          "Qualidade\n\n"
          "•  122 testes automatizados (eram 79)\n"
          "•  73% de cobertura em core/ e data/\n"
          "•  Integração contínua a cada envio:\n"
          "    verificação de estilo + testes\n"
          "•  Nenhum teste exige interface gráfica —\n"
          "    a lógica não depende da tela\n\n"
          "Foi essa separação que permitiu reescrever\n"
          "toda a interface sem alterar um só teste.",
          tam=15, espaco=1.3)
    caixa(s, Cm(18.0), Cm(3.8), Cm(14.2), Cm(10),
          "Limitações assumidas\n\n"
          "•  Exige conexão: a síntese de voz é um\n"
          "    serviço on-line\n"
          "•  Só PDF com camada de texto —\n"
          "    documento digitalizado exigiria OCR\n"
          "•  A duração do livro é estimada, não medida:\n"
          "    o áudio não existe antes de ser pedido\n"
          "•  A interface não tem testes automatizados;\n"
          "    a verificação é manual",
          tam=15, espaco=1.3)
    notas(s, "[VINÍCIUS] 7:10–7:40\n\n"
             "122 testes, 73% de cobertura no núcleo, integração contínua a cada "
             "envio. Nenhum teste precisa abrir janela — e foi isso que permitiu "
             "trocar a interface inteira sem mexer em um teste sequer.\n\n"
             "As limitações estão na seção 20 e nós as assumimos: depende de "
             "internet, só lê PDF com camada de texto, a duração é estimada e a "
             "interface não tem teste automatizado.\n\n"
             "Dizer isso ANTES de a banca perguntar é meio caminho andado.\n\n"
             "TROCAR SLIDE.")

    # 10 ── conclusão ──────────────────────────────────────────────
    s = slide_vazio(prs)
    barra_titulo(s, "Conclusão", "8 / 9")
    caixa(s, Cm(2.2), Cm(4.0), Cm(19), Cm(9),
          "A pergunta era se dava para narrar um PDF qualquer e destacar\n"
          "a palavra falada na própria página, sem gravação prévia.\n\n"
          "Dá. E está medido:\n\n"
          "•  entre 95,7% e 98,3% das palavras faladas são localizadas\n"
          "    e destacadas na página\n"
          "•  o silêncio por minuto de leitura caiu 87%\n"
          "•  todo par de texto e fundo passou no critério de contraste\n\n"
          "Próximos passos: cache de áudio em disco para leitura off-line,\n"
          "OCR para documentos digitalizados e a versão Android, já em\n"
          "desenvolvimento em Kotlin.",
          tam=16, espaco=1.3)
    caixa(s, Cm(22.4), Cm(5.0), Cm(9.6), Cm(6),
          "github.com/\nMateusHenrique04/\nLeitor_pdf_v2",
          tam=14, cor=CINZA, espaco=1.4)
    notas(s, "[VINÍCIUS] 7:40–8:00 — FECHAR NO TEMPO\n\n"
             "Retomar a pergunta e responder: dá, e está medido. Três números: "
             "95,7 a 98,3% de acerto, 87% menos silêncio, contraste 100% aprovado.\n\n"
             "Próximos passos em uma frase: áudio em cache para uso off-line, OCR, "
             "e a versão Android que já está em desenvolvimento.\n\n"
             "'Obrigado. Ficamos à disposição da banca.'\n\n"
             "NÃO continuar falando. Parar aqui.")

    # 11 ── reserva: perguntas prováveis ───────────────────────────
    s = slide_vazio(prs)
    barra_titulo(s, "Reserva — telas adicionais", "9 / 9")
    imagem(s, "busca.png", Cm(1.9), Cm(4.0), Cm(14.6))
    imagem(s, "modo-leitura.png", Cm(17.3), Cm(4.0), Cm(14.6))
    caixa(s, Cm(1.9), Cm(13.6), Cm(14.6), Cm(2),
          "Busca em todo o documento, com grifos salvos na mesma página",
          tam=13, cor=CINZA)
    caixa(s, Cm(17.3), Cm(13.6), Cm(14.6), Cm(2),
          "Modo leitura: as colunas laterais somem (Tab)",
          tam=13, cor=CINZA)
    notas(s, "SLIDE DE RESERVA — só abrir se a banca pedir.\n\n"
             "Use para responder perguntas sobre busca, grifos ou modo leitura.\n\n"
             "PERGUNTAS PROVÁVEIS E RESPOSTAS CURTAS:\n\n"
             "• 'Por que não usar voz local?' — Qualidade e, principalmente, "
             "marcação temporal por palavra. Motor local não devolve o instante de "
             "cada palavra, que é a base do trabalho.\n\n"
             "• 'E se não tiver internet?' — Hoje não narra. Está na seção 20 como "
             "limitação e na 21 como trabalho futuro (cache em disco).\n\n"
             "• 'Como mede a duração sem o áudio?' — Estimativa por quantidade de "
             "texto, com constante calibrada durante a própria leitura. Seção 14.4.\n\n"
             "• 'Por que trocaram a interface?' — A primeira era CustomTkinter. "
             "O destaque por palavra recompunha a imagem da página a cada troca. "
             "Em Qt a página é uma cena gráfica e o destaque é só mais um objeto "
             "sobre ela.\n\n"
             "• 'Funciona em PDF escaneado?' — Não, precisa de camada de texto. "
             "OCR é trabalho futuro.")

    # 12 ── reserva: versão Android ────────────────────────────────
    s = slide_vazio(prs)
    barra_titulo(s, "Reserva — versão Android", "extra")
    imagem(s, "mobile-biblioteca.png", Cm(2.4), Cm(3.6), Cm(6.4))
    imagem(s, "mobile-leitura.png", Cm(9.6), Cm(3.6), Cm(6.4))
    caixa(s, Cm(17.6), Cm(4.0), Cm(14.6), Cm(11),
          "Port em Kotlin, em desenvolvimento\n\n"
          "•  Compila e roda: biblioteca, abertura de\n"
          "    PDF pelo seletor do sistema e tela de\n"
          "    leitura com a página renderizada\n\n"
          "•  A lógica de texto foi portada do Python,\n"
          "    com os testes vindos junto\n\n"
          "•  O índice de narração do livro inteiro é\n"
          "    montado na primeira abertura — 506\n"
          "    trechos em 24,5 s, nas 64 páginas\n\n"
          "•  Vive em branch separada: é outro\n"
          "    projeto de compilação, Kotlin e Gradle\n\n"
          "Consta do TCC nas seções 10.4, 13.5,\n"
          "14.7, 16.3 e 17.6.",
          tam=14, espaco=1.3)
    notas(s, "SLIDE DE RESERVA — só abrir se a banca perguntar sobre mobile.\n\n"
             "Capturas reais do app rodando em emulador Android 14.\n\n"
             "O QUE PODE DIZER:\n"
             "O port em Kotlin compila e roda. Abre o PDF pelo seletor do\n"
             "sistema, renderiza a página e monta o índice de narração do livro\n"
             "inteiro — 506 trechos em 24,5 segundos nas 64 páginas do Descartes.\n"
             "São 5.784 linhas de Kotlin e 314 testes unitários. A lógica de\n"
             "texto foi portada do Python junto com os testes que a validavam.\n\n"
             "ONDE ESTÁ NO DOCUMENTO: arquitetura na 10.4, telas na 13.5, como\n"
             "foi feito na 14.7, testes na 16.3, resultados na 17.6.\n\n"
             "SE PERGUNTAREM POR FLUIDEZ OU ACERTO DO DESTAQUE NO MOBILE: não\n"
             "há esses números, e a seção 20 declara isso. A versão Android está\n"
             "menos validada que a desktop — 2 dos 314 testes falham, os testes\n"
             "instrumentados não rodam a cada alteração e a integração contínua\n"
             "cobre só o desktop. Responda apontando a seção 20: está escrito lá,\n"
             "não foi omitido.")

    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    prs.save(SAIDA)
    print(f"gerado: {SAIDA}")
    print(f"  slides: {len(prs.slides.__iter__.__self__._sldIdLst)}")


if __name__ == "__main__":
    construir()
