"""
data/prefs.py — preferências de leitura persistidas entre sessões
(voz, velocidade, volume, zoom, auto-scroll, cor de grifo padrão).

Antes dessas preferências resetavam para os padrões de config.py a
cada abertura do app (só a geometria da janela era salva). Agora
seguem o mesmo padrão de cache+persistência de library.py/history.py.
"""
import threading

from config import PREFS_FILE
from data._jsonio import load_json, save_json

_DEFAULTS = {
    "voice": None,                  # nome (chave de VOICES); None = usa DEFAULT_VOICE
    "speed": None,                  # label (chave de SPEEDS); None = usa DEFAULT_SPEED
    "volume": None,                 # 0..1; None = usa DEFAULT_VOLUME
    "zoom": None,                   # float; None = usa o padrão da UI
    "fit_mode": None,               # "coluna" | "largura" | "pagina"; None = "coluna"
    "scroll_mode": None,            # "pagina" | "continuo"; None = "pagina"
    "page_theme": None,             # "original" | "sepia" | "escuro"; None = "original"
    "panel_sections": None,         # {titulo: aberta}; None = padrões da UI
    "reading_mode": False,          # painéis laterais escondidos
    "autoscroll": True,
    "drag_scroll": False,           # arrastar página com o mouse (mãozinha)
    "highlight_color_label": None,  # None = usa DEFAULT_HIGHLIGHT_LABEL
    "reading_highlight_color_label": None,  # None = usa Ciano (TTS)
    "reading_highlight_mode": None,         # "trecho_palavra" | "palavra"; None = usa DEFAULT_READING_HIGHLIGHT_MODE
    "translate_target_lang": "pt-BR",       # idioma padrão do tradutor
    "translate_privacy_ack": False,         # usuário confirmou envio de texto para tradução online
}

_cache: dict | None = None
_lock = threading.RLock()


def _load() -> dict:
    global _cache
    with _lock:
        if _cache is None:
            data = load_json(PREFS_FILE, {})
            if not isinstance(data, dict):
                data = {}
            _cache = {**_DEFAULTS, **data}
        return _cache


def reload() -> None:
    """Descarta o cache em memória (ver data/library.reload)."""
    global _cache
    with _lock:
        _cache = None


def get_all() -> dict:
    """Retorna uma cópia das preferências salvas (com defaults para chaves ausentes)."""
    with _lock:
        return dict(_load())


def set_value(key: str, value) -> None:
    """Define uma preferência e persiste imediatamente."""
    with _lock:
        d = _load()
        d[key] = value
        save_json(PREFS_FILE, d)
