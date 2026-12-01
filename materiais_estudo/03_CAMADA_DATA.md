# 03 — Camada `data/` — Persistência

A camada `data/` gerencia todo o estado do usuário em arquivos JSON. **Nenhum arquivo aqui importa `ui/` ou `core/`** — só `config.py` (para os caminhos dos arquivos).

---

## Padrão compartilhado

Todos os quatro módulos (`library`, `history`, `highlights`, `prefs`) seguem o mesmo padrão:

```
cache em memória (_cache module-level)  ←→  _jsonio.py  ←→  arquivo .json no disco
```

O cache em memória evita reler o JSON do disco a cada chamada durante a execução.

---

## `data/_jsonio.py` — Fundação Compartilhada

### `load_json(path, default)`
```
Se o arquivo não existe → retorna default
Se o arquivo existe e é JSON válido → retorna os dados
Se o arquivo existe mas está corrompido:
    → renomeia para <path>.corrupted  (preserva dados do usuário para inspeção)
    → retorna default
    → loga o erro (nunca silencia com except: pass)
```

### `save_json(path, data)`
```
Escreve em <path>.tmp  (arquivo temporário)
     ↓
tmp.replace(path)  ← operação atômica no sistema operacional

Se o app crashar no meio da escrita:
    → <path> ainda tem os dados anteriores (íntegros)
    → <path>.tmp fica esquecido (inofensivo)
```

> **Por que isso importa?** Sem escrita atômica, um crash no meio de um `write()` deixa o JSON com metade dos dados novos e metade dos antigos — JSON inválido, dados perdidos.

---

## `data/library.py` — Biblioteca de Livros

### Arquivo: `library.json`

**Chave:** caminho absoluto do PDF no sistema

```json
{
  "C:/Users/joao/livros/dom_casmurro.pdf": {
    "last_page": 42,
    "last_chunk_idx": 2,
    "total_pages": 256,
    "finished": false
  },
  "C:/Users/joao/livros/memorias.pdf": {
    "last_page": 180,
    "last_chunk_idx": 0,
    "total_pages": 180,
    "finished": true
  }
}
```

### API disponível

| Função | Descrição |
|---|---|
| `add(path)` | Adiciona livro à biblioteca (não sobrescreve se já existe) |
| `remove(path)` | Remove o livro |
| `get(path)` | Retorna o dict do livro ou `{}` |
| `save_position(path, page, chunk_idx)` | Atualiza a posição de leitura |
| `save_total(path, total)` | Atualiza o total de páginas |
| `mark_finished(path, finished)` | Marca/desmarca como lido |
| `is_finished(path)` | Verifica se está marcado como lido |
| `all_books()` | Retorna todos os livros como `{path: dict}` |

---

## `data/history.py` — Histórico de Sessões

### Arquivo: `history.json`

Lista append-only (nunca apaga entradas):

```json
[
  {
    "start": "13/09/2026 14:02",
    "duration": "00h 12m 30s",
    "seconds": 750.0,
    "book": "dom_casmurro.pdf"
  },
  {
    "start": "14/09/2026 09:15",
    "duration": "00h 45m 10s",
    "seconds": 2710.0,
    "book": "memorias.pdf"
  }
]
```

`add_session()` é chamado a cada pausa/retomada e ao fechar o app.

---

## `data/highlights.py` — Grifos por Livro/Página

### Arquivo: `highlights.json`

```json
{
  "C:/Users/joao/livros/dom_casmurro.pdf": {
    "3": [
      {
        "id": "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4",
        "x0": 72.5,
        "y0": 100.2,
        "x1": 400.1,
        "y1": 115.8,
        "color": "#FFDD00",
        "opacity": 0.35
      }
    ]
  }
}
```

### Detalhes importantes

**Coordenadas em pontos PDF**, não em pixels de tela:
- 1 ponto PDF = 1/72 polegada
- Independente de zoom ou DPI → grifos ficam no lugar certo em qualquer zoom

**IDs únicos (uuid4)** para cada grifo:
- `delete()` identifica pelo `id`, não pelo índice → nunca apaga o grifo errado
- Migração automática: arquivos antigos sem `id` recebem um automaticamente

**Persistência imediata:**
- `add()`, `delete()`, `clear_page()`, `clear_book()` chamam `save_to_disk()` internamente
- Grifos não se perdem em crash — não dependem de fechamento normal do app

**Deduplicação:**
- `add()` ignora retângulos quase idênticos (margem de 1 ponto PDF)

---

## `data/prefs.py` — Preferências do Usuário

### Arquivo: `prefs.json`

```json
{
  "voice": "Antonio (PT-BR)",
  "speed": "1×",
  "volume": 0.7,
  "zoom_qt": 1.5,
  "autoscroll": true,
  "highlight_color_label": "🟡 Amarelo",
  "fit_mode": "largura",
  "reading_mode": false,
  "auto_collapse": true,
  "panel_sections": {
    "Voz": true,
    "Ajustes": false
  }
}
```

### Schema com defaults
`_DEFAULTS` define os valores padrão. `get_all()` faz merge:

```python
dados_salvos = load_json(PREFS_FILE, {})
return {**_DEFAULTS, **dados_salvos}
```

Isso garante que adicionar uma nova preferência no futuro **não quebra** arquivos antigos — chaves ausentes caem no valor default automaticamente.

---

## Onde os arquivos JSON ficam?

A função `_pick_base_dir()` em `config.py` decide:

```
Situação normal (desenvolvimento ou .exe com permissão de escrita)
  → arquivos ficam ao lado do script/executável

.exe instalado em C:\Program Files\ (sem permissão de escrita)
  → app detecta a falha via probe (touch + unlink)
  → arquivos vão para %APPDATA%\Lector\  (Windows)
     ou ~/.local/share/Lector/           (Linux/Mac)
  → nunca perde dados silenciosamente
```
