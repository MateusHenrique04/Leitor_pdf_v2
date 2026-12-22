"""Testes da exportação JSON e CSV de data/highlights.py."""
import csv
import io
import json

import data.highlights as hl


def test_to_json_e_to_csv():
    items = [
        (2, {"x0": 0, "y0": 10, "color": "#FFDD00", "note": "importante", "created_at": "2026-12-22"}, "Trecho dois"),
        (1, {"x0": 0, "y0": 5, "color": "#00E676", "note": "", "created_at": "2026-12-21"}, "Trecho um"),
    ]
    names = {"#FFDD00": "Amarelo", "#00E676": "Verde"}

    data = json.loads(hl.to_json("Meu Livro", items, names))
    assert data["title"] == "Meu Livro"
    assert data["count"] == 2
    assert data["highlights"][0]["page"] == 1
    assert data["highlights"][1]["color"] == "Amarelo"
    assert data["highlights"][1]["note"] == "importante"

    rows = list(csv.reader(io.StringIO(hl.to_csv("Meu Livro", items, names))))
    assert rows[0] == ["livro", "pagina", "cor", "texto", "nota", "criado_em"]
    assert rows[1][1] == "1"
    assert rows[2][3] == "Trecho dois"
