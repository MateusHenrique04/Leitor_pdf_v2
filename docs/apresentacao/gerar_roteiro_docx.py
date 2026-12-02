"""
Converte o ROTEIRO.md num .docx para impressao.

O layout e de documento de mao, nao de norma academica: fonte maior que a
do TCC, falas destacadas em bloco recuado e titulos que se acham ao
folhear. Quem le isto esta em pe, nervoso, com a banca olhando.

    python docs/apresentacao/gerar_roteiro_docx.py

Depois, para o PDF:

    powershell -ExecutionPolicy Bypass -File docs/apresentacao/gerar_roteiro_pdf.ps1
"""
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BASE = Path(__file__).resolve().parent
ENTRADA = BASE / "ROTEIRO.md"
SAIDA = BASE / "Roteiro-apresentacao.docx"

FONTE = "Arial"
CORPO_PT = 11
FALA_PT = 12          # a fala e o que se le em voz alta: maior que o resto
VERMELHO = RGBColor(0xCC, 0x00, 0x00)
CINZA = RGBColor(0x55, 0x55, 0x55)


def configurar(doc):
    for sec in doc.sections:
        sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)   # A4
        sec.top_margin = Cm(2.0)
        sec.bottom_margin = Cm(1.8)
        sec.left_margin = Cm(2.2)
        sec.right_margin = Cm(1.8)
    n = doc.styles["Normal"]
    n.font.name = FONTE
    n.font.size = Pt(CORPO_PT)
    n._element.rPr.rFonts.set(qn("w:eastAsia"), FONTE)
    pf = n.paragraph_format
    pf.line_spacing = 1.15
    pf.space_after = Pt(6)
    pf.alignment = WD_ALIGN_PARAGRAPH.LEFT

    for nivel, tam, cor in ((1, 18, VERMELHO), (2, 14, None), (3, 12, None)):
        est = doc.styles[f"Heading {nivel}"]
        est.font.name = FONTE
        est.font.size = Pt(tam)
        est.font.bold = True
        est.font.color.rgb = cor or RGBColor(0, 0, 0)
        p = est.paragraph_format
        p.space_before = Pt(16 if nivel < 3 else 12)
        p.space_after = Pt(6)
        p.line_spacing = 1.1
        p.keep_with_next = True


_INLINE = re.compile(r"(\*\*.+?\*\*|`.+?`|\*.+?\*)")


def inline(par, texto, *, tam=None, cor=None):
    for pedaco in _INLINE.split(texto):
        if not pedaco:
            continue
        if pedaco.startswith("**") and pedaco.endswith("**"):
            r = par.add_run(pedaco[2:-2]); r.bold = True
        elif pedaco.startswith("`") and pedaco.endswith("`"):
            r = par.add_run(pedaco[1:-1])
            r.font.name = "Consolas"
            r.font.size = Pt((tam or CORPO_PT) - 1)
        elif pedaco.startswith("*") and pedaco.endswith("*"):
            r = par.add_run(pedaco[1:-1]); r.italic = True
        else:
            r = par.add_run(pedaco)
        if tam and r.font.name != "Consolas":
            r.font.size = Pt(tam)
        if cor:
            r.font.color.rgb = cor


def barra_esquerda(par):
    """Filete vertical a esquerda do paragrafo, para marcar a fala."""
    pPr = par._p.get_or_add_pPr()
    bordas = OxmlElement("w:pBdr")
    left = OxmlElement("w:left")
    left.set(qn("w:val"), "single")
    left.set(qn("w:sz"), "18")
    left.set(qn("w:space"), "10")
    left.set(qn("w:color"), "CC0000")
    bordas.append(left)
    pPr.append(bordas)


def add_tabela(doc, linhas):
    cab = [c.strip() for c in linhas[0].strip("|").split("|")]
    corpo = [[c.strip() for c in ln.strip("|").split("|")] for ln in linhas[2:]]
    t = doc.add_table(rows=1, cols=len(cab))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER

    trPr = t.rows[0]._tr.get_or_add_trPr()
    marca = OxmlElement("w:tblHeader")
    marca.set(qn("w:val"), "true")
    trPr.append(marca)

    for i, texto in enumerate(cab):
        cel = t.rows[0].cells[i]
        cel.text = ""
        p = cel.paragraphs[0]
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(texto.replace("**", ""))
        r.bold = True
        r.font.size = Pt(10)
    for linha in corpo:
        nova = t.add_row()
        nova._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        for i, texto in enumerate(linha[:len(cab)]):
            cel = nova.cells[i]
            cel.text = ""
            p = cel.paragraphs[0]
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.space_after = Pt(2)
            inline(p, texto, tam=10)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)


def converter(doc, md: str):
    linhas = md.split("\n")
    i = 0
    while i < len(linhas):
        ln = linhas[i]

        if ln.strip() == "---":
            i += 1
            continue

        m = re.match(r"^(#{1,3}) (.*)", ln)
        if m:
            doc.add_paragraph(m.group(2).replace("**", ""),
                              style=f"Heading {len(m.group(1))}")
            i += 1
            continue

        # tabela
        if ln.startswith("|") and i + 1 < len(linhas) and set(linhas[i+1]) <= set("|-: "):
            bloco = []
            while i < len(linhas) and linhas[i].startswith("|"):
                bloco.append(linhas[i]); i += 1
            add_tabela(doc, bloco)
            continue

        # bloco de citacao: a FALA. Junta linhas consecutivas em paragrafos.
        if ln.startswith(">"):
            bloco = []
            while i < len(linhas) and linhas[i].startswith(">"):
                bloco.append(linhas[i].lstrip(">").strip()); i += 1
            paragrafos, atual = [], []
            for linha in bloco:
                if linha:
                    atual.append(linha)
                elif atual:
                    paragrafos.append(" ".join(atual)); atual = []
            if atual:
                paragrafos.append(" ".join(atual))
            for texto in paragrafos:
                p = doc.add_paragraph()
                pf = p.paragraph_format
                pf.left_indent = Cm(0.8)
                pf.space_after = Pt(8)
                pf.line_spacing = 1.25
                barra_esquerda(p)
                inline(p, texto, tam=FALA_PT)
            continue

        # bloco de codigo
        if ln.startswith("```"):
            i += 1
            bloco = []
            while i < len(linhas) and not linhas[i].startswith("```"):
                bloco.append(linhas[i]); i += 1
            i += 1
            for linha in bloco:
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Cm(0.8)
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.0
                r = p.add_run(linha)
                r.font.name = "Consolas"
                r.font.size = Pt(10)
            doc.add_paragraph().paragraph_format.space_after = Pt(4)
            continue

        # caixa de conferencia
        m = re.match(r"^- \[ \] (.*)", ln)
        if m:
            p = doc.add_paragraph()
            pf = p.paragraph_format
            pf.left_indent = Cm(0.9)
            pf.first_line_indent = Cm(-0.9)
            pf.space_after = Pt(4)
            r = p.add_run("☐  ")       # quadradinho vazio
            r.font.size = Pt(CORPO_PT + 1)
            inline(p, m.group(1))
            i += 1
            continue

        # lista numerada: numero literal, nunca o estilo do Word
        m = re.match(r"^(\d+)\.\s+(.*)", ln)
        if m:
            bloco = [m.group(2)]
            i += 1
            while i < len(linhas) and linhas[i].startswith("   "):
                bloco.append(linhas[i].strip()); i += 1
            p = doc.add_paragraph()
            pf = p.paragraph_format
            pf.left_indent = Cm(0.8)
            pf.first_line_indent = Cm(-0.8)
            pf.space_after = Pt(5)
            inline(p, f"{m.group(1)}. " + " ".join(bloco))
            continue

        # lista com marcador
        m = re.match(r"^[-*]\s+(.*)", ln)
        if m:
            bloco = [m.group(1)]
            i += 1
            while i < len(linhas) and linhas[i].startswith("  "):
                bloco.append(linhas[i].strip()); i += 1
            p = doc.add_paragraph()
            pf = p.paragraph_format
            pf.left_indent = Cm(0.8)
            pf.first_line_indent = Cm(-0.4)
            pf.space_after = Pt(4)
            inline(p, "•  " + " ".join(bloco))
            continue

        if not ln.strip():
            i += 1
            continue

        # paragrafo comum
        bloco = [ln]
        i += 1
        while i < len(linhas) and linhas[i].strip() and not re.match(
                r"^(#{1,3} |\||>|```|- |\d+\. |---$)", linhas[i]):
            bloco.append(linhas[i]); i += 1
        p = doc.add_paragraph()
        inline(p, " ".join(x.strip() for x in bloco))


def main():
    md = ENTRADA.read_text(encoding="utf-8")
    doc = Document()
    configurar(doc)
    converter(doc, md)
    doc.save(SAIDA)
    print(f"gerado: {SAIDA}")
    print(f"  paragrafos: {len(doc.paragraphs)}  tabelas: {len(doc.tables)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
