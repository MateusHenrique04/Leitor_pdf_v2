"""
Gera as Figuras 1 a 7 do TCC como imagens, a partir de fontes PlantUML.

Substituem os diagramas em arte ASCII. O estilo é propositalmente sóbrio
e sem dependência de cor: um TCC costuma ser impresso em preto e branco,
e diagrama que só se entende colorido vira mancha na encadernação.

Uso:
    python docs/TCC/diagramas/gerar_diagramas.py

Requer Java e o plantuml.jar. Caminhos configuráveis pelas variáveis de
ambiente JAVA_HOME e PLANTUML_JAR.
"""
import os
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
SAIDA = BASE.parent / "imagens"
SVG = BASE / "svg"

JAVA = os.environ.get("JAVA_HOME", r"C:\Program Files\Microsoft\jdk-17.0.21.103-hotspot")
JAR = os.environ.get(
    "PLANTUML_JAR",
    r"C:\Users\Desktop\AppData\Local\Temp\claude\C--Users-Desktop-Leitor-pdf-v2"
    r"\01cd0001-fa6b-4f23-a1a6-adb1257b4079\scratchpad\tools\plantuml.jar",
)

# Estilo comum. dpi alto porque a imagem entra no Word com 15 cm de
# largura e é impressa — 300 dpi evita texto serrilhado no papel.
ESTILO = """
skinparam dpi 300
skinparam backgroundColor white
skinparam shadowing false
skinparam defaultFontName Arial
skinparam defaultFontSize 13
skinparam ArrowColor #2B2B2B
skinparam ArrowFontColor #2B2B2B
skinparam RectangleBorderColor #2B2B2B
skinparam RectangleBackgroundColor #F2F2F2
skinparam RectangleFontColor #000000
skinparam PackageBorderColor #2B2B2B
skinparam PackageBackgroundColor #FAFAFA
skinparam ClassBorderColor #2B2B2B
skinparam ClassBackgroundColor #F2F2F2
skinparam ClassFontColor #000000
skinparam ClassAttributeFontColor #000000
skinparam ActorBorderColor #2B2B2B
skinparam ActorBackgroundColor #F2F2F2
skinparam UsecaseBorderColor #2B2B2B
skinparam UsecaseBackgroundColor #F2F2F2
skinparam ParticipantBorderColor #2B2B2B
skinparam ParticipantBackgroundColor #F2F2F2
skinparam SequenceLifeLineBorderColor #8A8A8A
skinparam NoteBorderColor #2B2B2B
skinparam NoteBackgroundColor #FFFDE7
skinparam ActivityBorderColor #2B2B2B
skinparam ActivityBackgroundColor #F2F2F2
skinparam ActivityDiamondBorderColor #2B2B2B
skinparam ActivityDiamondBackgroundColor #F2F2F2
"""

DIAGRAMAS = {
    # ── Figura 1 — arquitetura em camadas ──────────────────────────
    "fig01-arquitetura": """
@startuml
left to right direction
rectangle "ui/  —  interface (PySide6/Qt)\\nwidgets por região + mixins de comportamento" as UI
rectangle "core/  —  lógica de negócio\\nsem dependência de interface" as CORE
rectangle "data/  —  persistência em JSON" as DATA
rectangle "config.py  —  única fonte de verdade\\ncores, fontes, vozes, caminhos" as CFG
rectangle "Documento PDF\\n(local)" as PDF
rectangle "Serviços externos\\nsíntese de voz · dicionários" as EXT
rectangle "Arquivos JSON\\nno disco local" as JSON

UI --> CORE
UI --> DATA
CORE --> PDF
CORE --> EXT
DATA --> JSON
CORE ..> CFG
DATA ..> CFG
UI ..> CFG

note bottom of CORE
  Regra de dependência: core/ e data/ nunca
  importam ui/. É o que permite testar a
  lógica sem abrir janela.
end note
@enduml
""",

    # ── Figura 2 — casos de uso ────────────────────────────────────
    "fig02-casos-de-uso": """
@startuml
left to right direction
actor "Leitor" as L
actor "Serviços externos" as S

rectangle "Ler Comigo" {
  usecase "Abrir PDF" as U1
  usecase "Ouvir narração" as U2
  usecase "Navegar por trecho\\nou página" as U3
  usecase "Navegar por tempo" as U4
  usecase "Ajustar voz,\\nvelocidade e volume" as U5
  usecase "Consultar dicionário" as U6
  usecase "Criar e remover grifo" as U7
  usecase "Exportar grifos" as U8
  usecase "Buscar texto" as U9
  usecase "Ver sumário" as U10
  usecase "Ativar modo foco" as U11
  usecase "Ativar modo leitura" as U12
}

L --> U1
L --> U2
L --> U3
L --> U4
L --> U5
L --> U6
L --> U7
L --> U8
L --> U9
L --> U10
L --> U11
L --> U12

U2 --> S
U6 --> S
@enduml
""",

    # ── Figura 3 — classes, já na arquitetura Qt ───────────────────
    # Deliberadamente enxuto: a legenda já o declara simplificado. Com as
    # assinaturas completas a imagem passava de 4000 px de largura e o
    # rótulo caía para ~6 pt na mancha de texto do A4.
    "fig03-classes": """
@startuml
hide empty members
skinparam classAttributeIconSize 0
skinparam nodesep 25
skinparam ranksep 45

class App <<QMainWindow>> {
  mixins: Reading, Highlights, Search,
  DictPopup, Toc, Focus
  --
  - renderer, player, view
  - _timeline, _read_gen
  - current_page, current_chunk_idx
  --
  + _read_loop(gen) <<async>>
  + _toggle_play()
  + _show_page(n)
}

class PDFRenderer {
  - _doc, _lock : RLock
  - _cache, _words_cache
  + total, page_lengths
  --
  + render_raw(n, escala)
  + text_for_page(n)
  + word_rects(n)
  + search_text(n, texto)
  + get_toc()
}

class PageView <<QGraphicsView>> {
  cena em pontos PDF
  --
  + show_page(renderer, n)
  + set_chunk_highlights()
  + set_word_highlights()
  + follow(rect)
}

class BookTimeline {
  - _cum, _samples
  --
  + total_seconds
  + locate(segundos)
  + observe(chars, seg)
}

class Player {
  - _volume, _paused
  --
  + play() / pause()
  + get_pos() / is_busy()
}

class GenerationGuard {
  - _gen, _lock
  --
  + next() / invalidate()
  + is_current(token)
}

package "core — funções" {
  class "word_sync" as WS {
    + word_bboxes(...)
    + match_forward(...)
    + merge_rects_by_line()
  }
  class "text" as TX {
    + split_sentences()
    + build_chunks()
  }
  class "tts" as TTS {
    + speak(texto, voz, vel)
    + speech_end(marcações)
  }
  WS -[hidden]down- TX
  TX -[hidden]down- TTS
}

App --> PDFRenderer
App --> PageView
App --> BookTimeline
App --> Player
App --> GenerationGuard
App ..> WS
PageView ..> PDFRenderer
@enduml
""",

    # ── Figura 4 — sequência do laço de leitura ────────────────
    "fig04-sequencia": """
@startuml
skinparam sequenceMessageAlign left
actor "Leitor" as U
participant "App\\n_read_loop" as A
participant "core.text" as T
participant "core.tts" as S
participant "PDFRenderer" as R
participant "word_sync" as W
participant "Player" as P

U -> A : reproduzir
A -> R : text_for_page(n)
R --> A : texto, um parágrafo por linha
A -> T : build_chunks(texto)
T --> A : trechos de ~240 caracteres

A -> S : speak(trecho[i])
note right of A : assíncrono;\\njá dispara o trecho[i+1]
S --> A : MP3 + marcação por palavra

A -> R : word_rects(n)
R --> A : palavras com retângulos (cache)
A -> W : word_bboxes(palavras, marcações, cursor)
W --> A : [(início, fim, retângulo)] + novo cursor

A -> P : desenha o trecho (fundo tênue)
A -> P : play(MP3)

loop a cada 30 ms, enquanto houver fala
  A -> P : get_pos()
  P --> A : posição corrente
  A -> U : destaca a palavra e rola a página
end

note over A : interrompe em speech_end(marcações)\\npausa deliberada de 0,05 s\\nsegue para o próximo trecho
@enduml
""",

    # ── Figura 5 — preparacao do texto ─────────────────────────────
    "fig05-preparacao-texto": """
@startuml
start
:Página n do documento;
:Extrair **blocos** de texto (PyMuPDF),
não linhas soltas;
:Para cada bloco:
 • remover hifenização de fim de linha
 • descartar cabeçalho e rodapé repetidos
   (dígitos mascarados)
 • descartar número de página solto
 • juntar as linhas com espaço;
:Texto com **um parágrafo por linha**;
:Dividir em frases, preservando
abreviações, decimais e reticências;
:Agrupar frases do **mesmo parágrafo**
até ~240 caracteres
(frase longa demais é cortada
em ponto de oração);
:Trechos enviados ao sintetizador;
stop
@enduml
""",

    # ── Figura 6 — modelo conceitual dos dados ─────────────────────
    "fig06-modelo-dados": """
@startuml
hide circle
hide methods
skinparam classAttributeIconSize 0

entity "LIVRO" as L {
  **caminho** : texto <<PK>>
  --
  última página
  último trecho
  total de páginas
  concluído
}

entity "GRIFO" as G {
  **id** : UUID <<PK>>
  --
  página
  x0, y0, x1, y1
  cor
  opacidade
}

entity "SESSÃO" as S {
  início
  duração
  segundos ouvidos
  livro
}

entity "PREFERÊNCIA" as P {
  registro único
  --
  voz, velocidade
  volume, zoom
  modo de ajuste
  rolagem automática
  cor de grifo
  seções do painel
  modo leitura
}

L "1" -- "N" G : possui
L "1" -- "N" S : gera
@enduml
""",

    # ── Figura 7 — organizacao da interface ────────────────────────
    # Three colunas lado a lado. Setas ocultas dentro de um rectangle
    # aninhado nao garantem a ordem — o PlantUML inverteu as colunas na
    # primeira tentativa. Com `left to right direction` e tres caixas de
    # primeiro nivel encadeadas, a ordem e respeitada.
    "fig07-interface": """
@startuml
left to right direction
rectangle "ESQUERDA\\n\\n<b>BARRA LATERAL</b>\\n\\nBiblioteca de livros\\nAbas  Lendo / Lidos\\nProgresso por título\\nBotão  Abrir PDF" as SB
rectangle "CENTRO\\n\\n<b>BARRA SUPERIOR</b>\\ntítulo · zoom · modo de ajuste · página atual\\n\\n<b>ÁREA DE LEITURA</b>\\na página renderizada; a palavra narrada\\naparece destacada sobre ela\\n\\n<b>BARRA DE TRANSPORTE</b>\\nposição e duração · trecho e página\\nreproduzir e pausar · cronômetro" as CE
rectangle "DIREITA\\n\\n<b>PAINEL DE AJUSTES</b>\\n\\nSempre visíveis:\\nvoz · velocidade · volume\\n\\nRecolhíveis:\\nGrifos · Este livro · Modo foco" as RP

SB -[hidden]-> CE
CE -[hidden]-> RP
@enduml
""",
}


def gerar():
    SAIDA.mkdir(parents=True, exist_ok=True)
    SVG.mkdir(parents=True, exist_ok=True)
    java = Path(JAVA) / "bin" / "java.exe"
    if not java.exists():
        print(f"ERRO: java nao encontrado em {java}")
        return 1
    if not Path(JAR).exists():
        print(f"ERRO: plantuml.jar nao encontrado em {JAR}")
        return 1

    falhas = []
    for nome, fonte in DIAGRAMAS.items():
        puml = BASE / f"{nome}.puml"
        texto = fonte.strip()
        # Num diagrama salt, a palavra-chave precisa ser a primeira linha
        # do corpo: qualquer skinparam antes dela quebra o diagrama. Nesse
        # caso o estilo vai pela linha de comando (-S), abaixo.
        if "@startsalt" not in texto:
            texto = texto.replace("@startuml", "@startuml\n" + ESTILO, 1)
        puml.write_text(texto + "\n", encoding="utf-8")
        comuns = ["-charset", "UTF-8", "-Sdpi=300", "-SdefaultFontName=Arial",
                  "-Sshadowing=false", "-SbackgroundColor=white"]
        # PNG entra no .docx (o python-docx nao insere SVG). O SVG fica no
        # repositorio para quem precisar de vetor — se o regulamento do
        # curso exigir, e so substituir as imagens no Word.
        r = subprocess.run(
            [str(java), "-jar", JAR, "-tpng", *comuns, "-o", str(SAIDA), str(puml)],
            capture_output=True, text=True,
        )
        subprocess.run(
            [str(java), "-jar", JAR, "-tsvg", *comuns, "-o", str(SVG), str(puml)],
            capture_output=True, text=True,
        )
        png = SAIDA / f"{nome}.png"
        if r.returncode != 0 or not png.exists():
            falhas.append((nome, (r.stderr or r.stdout).strip()[:200]))
            print(f"  FALHA {nome}")
        else:
            kb = png.stat().st_size // 1024
            print(f"  OK    {nome}.png  ({kb} KB)")

    if falhas:
        print("\nFalhas:")
        for nome, erro in falhas:
            print(f"  {nome}: {erro}")
        return 1
    print(f"\n{len(DIAGRAMAS)} diagramas gerados em {SAIDA}")
    return 0


if __name__ == "__main__":
    sys.exit(gerar())
