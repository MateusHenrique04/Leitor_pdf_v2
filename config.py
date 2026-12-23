"""
config.py — constantes globais.
Para mudar cores, fontes, vozes ou caminhos: edite AQUI e só aqui.
"""
import logging
import os
import sys
from pathlib import Path

log = logging.getLogger(__name__)

_APP_NAME = "LerComigo"
_LEGACY_APP_NAME = "Lector"
_FROZEN_BASE = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
_USER_DATA_FILENAMES = ("library.json", "history.json", "highlights.json", "prefs.json")


def _appdata_base_dir(app_name: str = _APP_NAME) -> Path:
    appdata = os.environ.get("APPDATA") or os.environ.get("XDG_DATA_HOME") \
        or str(Path.home() / ".local" / "share")
    return Path(appdata) / app_name


def _has_user_data(directory: Path) -> bool:
    return any((directory / name).exists() for name in _USER_DATA_FILENAMES)


def _pick_base_dir() -> Path:
    """
    Escolhe onde guardar dados do usuário (biblioteca, histórico, grifos,
    preferências e sessão de sincronização):
      - Se `LERCOMIGO_PORTABLE=1` ou existir `.portable` ao lado do app:
        usa a própria pasta do executável/script (modo portátil).
      - Se já houver dados locais ao lado do script/exe (ex.: ambiente de
        desenvolvimento ou instalação antiga): mantém essa pasta para não
        esconder dados existentes.
      - Caso contrário (ou se a pasta do app não for gravável, como em
        Program Files): usa `%APPDATA%/LerComigo` (ou pasta legado `Lector`
        se ela já contiver dados).
    """
    portable = os.environ.get("LERCOMIGO_PORTABLE") == "1" or (_FROZEN_BASE / ".portable").exists()
    is_frozen = getattr(sys, "frozen", False)

    if portable or (not is_frozen and _has_user_data(_FROZEN_BASE)):
        probe = _FROZEN_BASE / ".write_test"
        try:
            probe.touch(exist_ok=True)
            probe.unlink(missing_ok=True)
            return _FROZEN_BASE
        except Exception:
            log.warning("Pasta %s não é gravável; usando pasta do usuário.", _FROZEN_BASE)

    if is_frozen and _has_user_data(_FROZEN_BASE):
        probe = _FROZEN_BASE / ".write_test"
        try:
            probe.touch(exist_ok=True)
            probe.unlink(missing_ok=True)
            return _FROZEN_BASE
        except Exception:
            log.warning("Pasta %s não é gravável; usando pasta do usuário.", _FROZEN_BASE)

    legacy = _appdata_base_dir(_LEGACY_APP_NAME)
    if _has_user_data(legacy):
        return legacy

    if not is_frozen:
        probe = _FROZEN_BASE / ".write_test"
        try:
            probe.touch(exist_ok=True)
            probe.unlink(missing_ok=True)
            return _FROZEN_BASE
        except Exception:
            pass

    fallback = _appdata_base_dir(_APP_NAME)
    try:
        fallback.mkdir(parents=True, exist_ok=True)
    except Exception:
        fallback = Path.home() / f".{_APP_NAME.lower()}"
        fallback.mkdir(parents=True, exist_ok=True)
    return fallback


BASE = _pick_base_dir()

# Persistência
LIBRARY_FILE    = BASE / "library.json"
HISTORY_FILE    = BASE / "history.json"
HIGHLIGHTS_FILE = BASE / "highlights.json"
PREFS_FILE      = BASE / "prefs.json"
GEOMETRY_FILE   = BASE / ".window_geometry"
TEMP_DIR        = BASE / ".tmp_audio"
COVERS_DIR      = BASE / ".covers"      # capas em cache da tela de biblioteca
TTS_CACHE_DIR   = BASE / ".tts_cache"   # cache LRU em disco de áudio TTS
TTS_CACHE_MAX_BYTES = 150 * 1024 * 1024  # 150 MB

# Formatos aceitos pelo PyMuPDF (fitz.open).
SUPPORTED_EXTENSIONS = (".pdf", ".epub", ".mobi", ".xps", ".fb2", ".cbz")
SUPPORTED_FILE_FILTER = (
    "Livros (*.pdf *.epub *.mobi *.xps *.fb2 *.cbz);;"
    "PDF (*.pdf);;EPUB (*.epub);;MOBI (*.mobi);;XPS (*.xps);;FB2 (*.fb2);;CBZ (*.cbz);;"
    "Todos os arquivos (*.*)"
)

# ──────────────────────────────────────────────────────────────────
# Cores — única fonte de verdade para toda a UI. Não hardcode hex
# em arquivos de ui/*.py: adicione um token aqui e reutilize C["..."].
# ──────────────────────────────────────────────────────────────────
C = {
    "bg":          "#0E0E0E",
    "canvas_bg":   "#1A1A1A",   # fundo do canvas de visualização do PDF
    "panel":       "#141414",
    "panel_alt":   "#1C1C1C",   # painéis secundários (dropdowns, popups)
    "panel_alt2":  "#202020",
    "panel_alt3":  "#252525",
    "select_bg":   "#2A2A2A",   # item selecionado em listas/dropdowns
    "border":      "#242424",
    "border_soft": "#333333",
    "hover":       "#2E2E2E",
    # ── Cor de destaque (âmbar "luz de leitura") ─────────────────
    # Play, progresso, sliders, estados ativos, foco e seleção. Calma o
    # bastante para ficar na tela horas a fio e casa com páginas sépia.
    # Contraste sobre o painel: accent 8,1:1 · accent_text 11:1.
    "accent":      "#E0A030",   # preenchimentos e acentos
    "accent_hot":  "#F2B648",   # hover
    "accent_deep": "#3A2A0A",   # fundo de estado "ativo" discreto
    "accent_text": "#F2C46B",   # texto/ícones pequenos no estado ativo
    "on_accent":   "#1A1A1A",   # texto sobre preenchimento âmbar (7,7:1)

    # ── Vermelho: só erro e ações destrutivas ────────────────────
    "red":         "#CC0000",   # preenchimentos — NÃO para texto pequeno
    "red_hot":     "#FF1A1A",
    "red_deep":    "#3A0000",   # fundo de estado "perigo" discreto
    "red_text":    "#FF4D4D",   # ver nota de legibilidade abaixo
    "on_red":      "#FFFFFF",   # texto sobre preenchimento vermelho (5,9:1)

    # ── Rampa de texto ───────────────────────────────────────────
    # Três níveis, todos legíveis. Antes eram seis (#505050, #606060,
    # #303030 entre eles), e os três mais escuros ficavam entre 1,4:1 e
    # 2,7:1 de contraste sobre o fundo do painel — abaixo do mínimo de
    # 4,5:1. Na prática os rótulos de seção, os botões do painel e a
    # duração do livro eram quase invisíveis; "CONTROLES", a 1,4:1, não
    # se lia de jeito nenhum.
    #
    # Os valores são o cinza mais escuro que ainda passa de 4,5:1 no
    # fundo mais claro em que cada um é usado — mantém a intenção de
    # "discreto" sem sacrificar a leitura.
    "text":        "#E8E8E8",   # conteúdo principal        15,0:1
    "text_soft":   "#B4B4B4",   # secundário                 8,2:1
    "text_dim":    "#8C8C8C",   # rótulos, metadados         5,4:1 (4,6:1 sobre border)
    "success":     "#1DB954",
    "info":        "#00E5FF",   # grifo de leitura (TTS) e destaques de foco
    "warn":        "#FF6D00",   # resultado de busca atual
    "search":      "#FFD600",   # demais resultados de busca

    # ── Temas da página do PDF ───────────────────────────────────
    "page_sepia_bg": "#F4ECD8",
    "page_dark_bg":  "#1E1E1E",
    "page_dark_fg":  "#DCDCDC",
}
# Nota de legibilidade: o vermelho (#CC0000) rende só 3,1:1 sobre
# o fundo escuro. Serve para preenchimento (com texto branco por cima,
# 5,9:1) e para texto grande e em negrito, como o cronômetro — mas não
# para rótulos pequenos. Para esses existe `red_text`, que mantém a
# identidade e chega a 5,6:1.

# ──────────────────────────────────────────────────────────────────
# Tipografia — única fonte de verdade para toda a UI.
#
# Os rótulos que são só símbolo (▶ ⏸ ⏮ ⏭ ◂ ▸ ↕ + − ✕ ▾) usam
# _SYMBOL_FAMILY, e não Georgia/Courier: nenhuma das duas tem esses
# glifos, então o Tk ia buscar cada um numa fonte de fallback diferente.
# O resultado aparecia na tela — "⏮"/"⏭" vinham desenhados dentro de uma
# caixa enquanto "◂"/"▸" eram triângulos limpos, e o "⇕" do auto-scroll
# saía como um borrão. Declarando a família que tem todos os glifos, o
# conjunto inteiro vem do mesmo desenho. Em sistemas sem essa fonte o Tk
# cai no fallback — o mesmo que já acontecia antes.
# ──────────────────────────────────────────────────────────────────
_SYMBOL_FAMILY = "Segoe UI Symbol"

FONTS = {
    "logo":       ("Georgia", 20, "bold"),
    "title":      ("Georgia", 16, "bold"),
    "heading":    ("Georgia", 13, "bold"),
    "body":       ("Georgia", 11),
    "body_bold":  ("Georgia", 11, "bold"),
    "body_small": ("Georgia", 9),
    "label":      ("Courier", 8, "bold"),
    "label_lg":   ("Courier", 9, "bold"),
    "mono":       ("Courier", 9),
    "mono_bold":  ("Courier", 9, "bold"),
    "timeline":   ("Courier", 11, "bold"),  # posição/duração do audiolivro
    # Rótulos que são só símbolo — ver _SYMBOL_FAMILY acima.
    "icon_lg":    (_SYMBOL_FAMILY, 20),   # play/pause
    "icon":       (_SYMBOL_FAMILY, 15),   # pular página
    "icon_sm":    (_SYMBOL_FAMILY, 13),   # pular trecho
    "symbol":     (_SYMBOL_FAMILY, 10, "bold"),   # zoom, busca, dropdown
}

# Vozes edge-tts. O rótulo segue sempre "Nome (IDIOMA-PAÍS)", então o
# país já está no próprio nome: BR = Brasil, US = Estados Unidos,
# ES = Espanha, MX = México, DE = Alemanha.
#
# O espanhol aparece em duas variantes porque o sotaque muda bastante a
# experiência de escuta: ES-ES é o espanhol peninsular (da Espanha) e
# ES-MX é o mexicano — a variante usada como padrão neutro em dublagem e
# audiolivros para a América Latina, o "espanhol latino".
VOICES = {
    "Antonio (PT-BR)":   "pt-BR-AntonioNeural",
    "Francisca (PT-BR)": "pt-BR-FranciscaNeural",
    "Guy (EN-US)":       "en-US-GuyNeural",
    "Aria (EN-US)":      "en-US-AriaNeural",
    "Jorge (ES-MX)":     "es-MX-JorgeNeural",
    "Dalia (ES-MX)":     "es-MX-DaliaNeural",
    "Alvaro (ES-ES)":    "es-ES-AlvaroNeural",
    "Elvira (ES-ES)":    "es-ES-ElviraNeural",
    "Christoph (DE-DE)": "de-DE-ChristophNeural",
    "Tanja (DE-DE)":     "de-DE-TanjaNeural",
}
DEFAULT_VOICE = "Antonio (PT-BR)"
assert DEFAULT_VOICE in VOICES, "DEFAULT_VOICE precisa existir em VOICES"

# Velocidade: label → % para edge-tts
SPEEDS = {
    "0.5×": -50,
    "0.75×": -25,
    "1×":     0,
    "1.25×": 25,
    "1.5×":  50,
    "2×":   100,
}
DEFAULT_SPEED = "1×"
assert DEFAULT_SPEED in SPEEDS, "DEFAULT_SPEED precisa existir em SPEEDS"

DEFAULT_VOLUME = 0.7
PDF_RENDER_DPI = 100   # resolução da renderização das páginas

# Cores disponíveis para grifos manuais — única fonte, usada por
# ui/right_panel.py e ui/highlights_mixin.py.
HIGHLIGHT_COLORS = {
    "🟡 Amarelo": "#FFDD00",
    "🟢 Verde":   "#00E676",
    "🔵 Ciano":   "#00E5FF",
    "🔴 Rosa":    "#FF4081",
}
# Opacidade do trecho inteiro (fundo) e da palavra sendo falada durante
# a leitura. Com valores próximos, a palavra corrente sumia dentro do
# fundo do trecho; o fundo é bem mais fraco para ela se destacar.
CHUNK_HIGHLIGHT_OPACITY = 0.18
WORD_HIGHLIGHT_OPACITY  = 0.45

DEFAULT_HIGHLIGHT_COLOR = "#00E676"
DEFAULT_HIGHLIGHT_LABEL = "🟢 Verde"
assert DEFAULT_HIGHLIGHT_LABEL in HIGHLIGHT_COLORS

# ──────────────────────────────────────────────────────────────────
# Interface Qt (PySide6)
# ──────────────────────────────────────────────────────────────────
# Fonte de interface do sistema. O Qt cai na próxima da lista se a
# primeira não existir (Segoe UI no Windows, o resto no Linux/Mac).
UI_FONT_FAMILIES = ["Segoe UI Variable Text", "Segoe UI", "Inter", "Helvetica Neue", "Arial"]
MONO_FONT_FAMILIES = ["Cascadia Mono", "Consolas", "Menlo", "Courier New"]

# Margem (em pontos PDF) ao redor da página na área de leitura.
PAGE_MARGIN_PT = 14
# Modo "coluna": largura máxima (px lógicos) da página na tela. Mantém as
# linhas num comprimento confortável (~60–75 caracteres) em janelas largas,
# como Readwise Reader e Apple Books fazem.
COLUMN_MAX_WIDTH_PX = 860
# Modos de ajuste da página, na ordem em que o botão da barra alterna.
FIT_MODES = ("coluna", "largura", "pagina")
DEFAULT_FIT_MODE = "coluna"

# Temas visuais da folha do PDF (independentes do tema escuro da UI).
PAGE_THEMES = ("original", "sepia", "escuro")
DEFAULT_PAGE_THEME = "original"
# Teto de pixels de uma página renderizada (zoom máximo): acima disso o
# texto fica levemente suave em vez de gastar centenas de MB de RAM.
MAX_RENDER_PIXELS = 24_000_000
