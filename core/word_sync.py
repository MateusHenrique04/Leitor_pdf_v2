"""
core/word_sync.py — casa as palavras que o TTS vai falar com as palavras
da página, para o grifo acompanhar a voz.

Lógica pura: entra lista, sai lista. Fica em `core/` pela mesma razão dos
outros módulos daqui — é o que permite testar o casamento sem abrir uma
janela. A UI (ui/highlights_mixin.py) só guarda o cursor entre um trecho
e o seguinte e chama `word_bboxes`.

Por que casar palavra a palavra em vez de buscar cada uma no PDF: a busca
textual do PyMuPDF custa ~9 ms por palavra e, por casar por âncora,
devolve a LINHA inteira em vez do retângulo da palavra. Aqui uma única
leitura da página (PDFRenderer.word_rects, com cache) resolve o trecho
todo em poucos milissegundos, com o retângulo exato de cada palavra.

Como o casamento funciona (e por que é por CARACTERES):
o TTS e o extrator do PDF dividem o texto em palavras de jeitos
diferentes — "(50a–c)" pode ser uma palavra no PDF e duas ("50a", "c") no
TTS; "Socrates’s", "e-mail", "U.S." idem. Casar palavra a palavra com
cursor faz um único desencontro desses deslocar o resto da página (a
"c" casava por prefixo com "city", o cursor pulava e o grifo ficava
cheio de buracos). Aqui as duas listas viram duas sequências de
caracteres normalizados — que são iguais, só cortadas em lugares
diferentes — e cada caractere falado é levado ao caractere da página;
de lá se chega à(s) palavra(s) da página. Divisão de palavras deixa de
importar.
"""
from difflib import SequenceMatcher

from core.pdf_renderer import normalize_word

# Quantas palavras da página olhar à frente no casamento palavra a palavra
# (usado só como plano B, quando o casamento por caracteres não acha o
# trecho na página).
WORD_LOOKAHEAD = 12

# Quantos caracteres do início do trecho falado servem de âncora para
# achá-lo na página.
_ANCHOR_CHARS = 24


# ──────────────────────────────────────────────────────────────────
# Plano B: casamento palavra a palavra (comportamento antigo)
# ──────────────────────────────────────────────────────────────────

def match_forward(page_words: list[str], word: str, start: int) -> int:
    """Índice da próxima ocorrência de `word` a partir de `start`, dentro
    da janela de busca. -1 se não achar — nesse caso o grifo simplesmente
    continua onde estava, em vez de saltar para outro ponto da página."""
    stop = min(start + WORD_LOOKAHEAD, len(page_words))
    for j in range(start, stop):
        if page_words[j] == word:
            return j
    # Casamento parcial: o extrator às vezes cola duas palavras ou corta
    # uma ao meio, e aí a igualdade exata nunca bate. Só vale para
    # palavras longas: com "c", "a" ou "is" o prefixo casa com qualquer
    # coisa ("c" → "city", "a" → "and") e arrasta o cursor para longe.
    if len(word) < 4:
        return -1
    for j in range(start, stop):
        pw = page_words[j]
        if len(pw) >= 4 and (pw.startswith(word) or word.startswith(pw)):
            return j
    return -1


def anchor_chunk(page_words: list[str], spoken: list[str], from_idx: int) -> int:
    """Onde o trecho falado começa na página. Procura as três primeiras
    palavras em sequência a partir de `from_idx` e, se não achar, desde o
    início da página (o usuário pode ter voltado com ◂). -1 se não achar."""
    needle = [w for w in spoken if w][:3]
    if not needle:
        return -1
    k = len(needle)
    for base in (from_idx, 0):
        for i in range(base, len(page_words) - k + 1):
            if page_words[i:i + k] == needle:
                return i
    return -1


def merge_rects_by_line(rects: list[dict], tol: float = 3.0) -> list[dict]:
    """Junta os retângulos de palavras que estão na mesma linha num único
    retângulo, para o grifo do trecho sair contínuo em vez de picotado
    entre as palavras."""
    lines: list[dict] = []
    for r in rects:
        for ln in lines:
            if abs(ln["y0"] - r["y0"]) <= tol:
                ln["x0"] = min(ln["x0"], r["x0"])
                ln["y0"] = min(ln["y0"], r["y0"])
                ln["x1"] = max(ln["x1"], r["x1"])
                ln["y1"] = max(ln["y1"], r["y1"])
                break
        else:
            lines.append(dict(r))
    return lines


def _word_bboxes_by_words(page_words, timings, cursor):
    """Casamento palavra a palavra — plano B de `word_bboxes`."""
    page_norms = [w for w, _ in page_words]
    spoken = [normalize_word(t["word"]) for t in timings]

    anchor = anchor_chunk(page_norms, spoken, cursor)
    if anchor >= 0:
        cursor = anchor

    result: list[tuple[float, float, list[dict]]] = []
    for t, word in zip(timings, spoken, strict=True):
        rects: list[dict] = []
        if word:
            hit = match_forward(page_norms, word, cursor)
            if hit >= 0:
                rects = [dict(page_words[hit][1])]
                cursor = hit + 1
        result.append((t["start"], t["end"], rects))
    return result, cursor


# ──────────────────────────────────────────────────────────────────
# Casamento por caracteres
# ──────────────────────────────────────────────────────────────────

def _char_stream(words: list[str]) -> tuple[str, list[int]]:
    """Concatena as palavras e devolve, para cada caractere, o índice da
    palavra de onde ele veio."""
    chars: list[str] = []
    owner: list[int] = []
    for i, w in enumerate(words):
        chars.append(w)
        owner.extend([i] * len(w))
    return "".join(chars), owner


def _word_bboxes_by_chars(page_words, timings, cursor):
    """Devolve (resultado, novo_cursor) ou None se não achar o trecho na
    página (quem chama cai no plano B)."""
    page_norms = [w for w, _ in page_words]
    page_str, page_owner = _char_stream(page_norms)
    spoken = [normalize_word(t["word"]) for t in timings]
    spoken_str, spoken_owner = _char_stream(spoken)
    if not spoken_str or not page_str:
        return None

    # Posição (em caracteres) do cursor de palavras.
    cursor = max(0, min(cursor, len(page_norms)))
    c = cursor
    while c < len(page_norms) and not page_norms[c]:
        c += 1
    cur_char = page_owner.index(c) if c < len(page_norms) else len(page_str)

    # Âncora: o começo do trecho falado, a partir do cursor e, se não
    # achar, desde o início da página (o usuário pode ter voltado).
    needle = spoken_str[:_ANCHOR_CHARS]
    start = page_str.find(needle, cur_char)
    if start < 0:
        start = page_str.find(needle)
    if start < 0:
        return None

    # Alinha os caracteres falados com a janela da página que começa na
    # âncora. Quase sempre as duas são idênticas; o SequenceMatcher cobre
    # as pequenas diferenças (palavra que o TTS pulou, nota de rodapé).
    window_len = int(len(spoken_str) * 1.25) + 20
    window = page_str[start:start + window_len]
    if window.startswith(spoken_str):
        char_map = {i: start + i for i in range(len(spoken_str))}
    else:
        sm = SequenceMatcher(None, spoken_str, window, autojunk=False)
        char_map = {}
        for a, b, size in sm.get_matching_blocks():
            for k in range(size):
                char_map[a + k] = start + b + k
        if len(char_map) < 0.6 * len(spoken_str):
            return None   # alinhamento ruim — melhor o plano B

    # Palavras do TTS → palavras da página.
    page_hits: list[set[int]] = [set() for _ in timings]
    for ci, pj in char_map.items():
        page_hits[spoken_owner[ci]].add(page_owner[pj])

    result: list[tuple[float, float, list[dict]]] = []
    last_hit = -1
    for t, hits in zip(timings, page_hits, strict=True):
        rects = [dict(page_words[j][1]) for j in sorted(hits)]
        if hits:
            last_hit = max(last_hit, max(hits))
        result.append((t["start"], t["end"], rects))

    new_cursor = last_hit + 1 if last_hit >= 0 else cursor
    return result, new_cursor


def word_bboxes(
    page_words: list[tuple[str, dict]],
    timings: list[dict],
    cursor: int = 0,
) -> tuple[list[tuple[float, float, list[dict]]], int]:
    """
    Para cada palavra que o TTS vai falar, o retângulo correspondente na
    página.

    `page_words` vem de PDFRenderer.word_rects(n); `timings` são os
    word-timings de core.tts.speak; `cursor` é o ponto da página onde a
    leitura parou no trecho anterior.

    Devolve ([(inicio_s, fim_s, [retângulos]), ...], novo_cursor). O
    cursor existe para que uma palavra comum ("de", "que") não faça o
    grifo saltar de volta para a primeira ocorrência da página.
    """
    if not timings:
        return [], cursor
    if not page_words:
        return [(t["start"], t["end"], []) for t in timings], cursor

    by_chars = _word_bboxes_by_chars(page_words, timings, cursor)
    if by_chars is not None:
        return by_chars
    return _word_bboxes_by_words(page_words, timings, cursor)
