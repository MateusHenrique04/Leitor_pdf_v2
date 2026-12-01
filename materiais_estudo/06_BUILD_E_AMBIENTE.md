# 06 — Build e Ambiente de Desenvolvimento

---

## Requisitos

- **Python 3.11+** (o projeto usa `type hints` com `X | Y`, disponível a partir do 3.10; o CI usa 3.11)
- **Windows/Linux/Mac** (a UI é Qt6, portanto cross-platform; o `.exe` é só para Windows)

---

## 1. Instalar o Python

Se o Python não estiver instalado, use o **winget** (Windows):

```powershell
winget install --id Python.Python.3.11 --source winget --accept-source-agreements
```

Verifique após a instalação:
```powershell
py -3.11 --version
# Python 3.11.9
```

---

## 2. Criar o ambiente virtual

```powershell
# Na pasta do projeto:
py -3.11 -m venv .venv
```

Verificar se criou corretamente:
```powershell
.\.venv\Scripts\python.exe --version
# Python 3.11.9
```

---

## 3. Instalar as dependências

### Apenas para executar o app (runtime)
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Para desenvolvimento (runtime + testes + lint)
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-dev.txt
```

### O que é instalado (`requirements.txt`)

| Pacote | Versão mínima | Para que serve |
|---|---|---|
| `PySide6` | ≥ 6.6.0 | Interface gráfica (Qt6) |
| `pymupdf` | ≥ 1.24.0 | Renderização e extração de texto de PDF |
| `pillow` | ≥ 10.3.0 | Composição de imagens (grifos sobre página) |
| `edge-tts` | ≥ 6.1.9 | Síntese de voz (Microsoft TTS, streaming) |
| `pygame` | ≥ 2.5.2 | Reprodução de áudio MP3 |
| `langdetect` | ≥ 1.0.9 | Detecção automática de idioma (pt/en/es) |
| `beautifulsoup4` | ≥ 4.12.3 | Parsing de HTML para o dicionário |
| `requests` | ≥ 2.31.0 | Chamadas HTTP ao dicionário e Wiktionary |

### O que é instalado (`requirements-dev.txt`)

| Pacote | Versão mínima | Para que serve |
|---|---|---|
| `pytest` | ≥ 8.0.0 | Framework de testes |
| `pytest-cov` | ≥ 5.0.0 | Relatório de cobertura de testes |
| `ruff` | ≥ 0.6.0 | Lint e formatação de imports |

> **Por que versões mínimas?** PySide6, pymupdf e edge-tts têm mudanças de API entre versões menores. Sem piso mínimo, `pip install` poderia instalar uma versão incompatível.

---

## 4. Executar o app

```powershell
# Ativando o ambiente virtual (opcional):
.\.venv\Scripts\Activate.ps1

# Executar:
python main.py

# Ou diretamente sem ativar:
.\.venv\Scripts\python.exe main.py
```

---

## 5. Testes e lint

```powershell
# Rodar todos os testes:
.\.venv\Scripts\pytest.exe

# Com relatório de cobertura:
.\.venv\Scripts\pytest.exe --cov=core --cov=data -q

# Lint (verificar erros de estilo e imports):
.\.venv\Scripts\ruff.exe check .

# Corrigir automaticamente o que é possível:
.\.venv\Scripts\ruff.exe check . --fix
```

### Cobertura atual dos testes
```
core\pdf_renderer.py     76%
core\text.py            100%
core\generation.py      100%
core\player.py           75%
core\duration.py         99%
core\word_sync.py        98%
core\dictionary.py       46%
core\tts.py              24%
data\_jsonio.py          74%
data\library.py          98%
data\highlights.py       95%
data\prefs.py           100%
─────────────────────────────
TOTAL                    73%
```

A UI (`ui/`) não tem testes automatizados — requer instância Qt, o que complica o pytest. Os módulos com cobertura baixa (`tts.py`, `dictionary.py`) dependem de rede, então os testes usam mocking.

---

## 6. Gerar o executável `.exe`

### Instalar o PyInstaller
```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
```

### Gerar o `.exe`
```powershell
.\.venv\Scripts\python.exe -m PyInstaller main.spec --noconfirm
```

O executável é gerado em:
```
dist\LerComigo.exe  (~131 MB, standalone — não precisa de Python instalado)
```

### O que o `main.spec` configura

```python
# Dados extras que o PyInstaller não detecta por análise estática:
datas += collect_data_files("langdetect")    # perfis de idioma (450+ arquivos)
hiddenimports += collect_submodules("bs4")   # submódulos do BeautifulSoup

exe = EXE(
    ...
    name='LerComigo',
    console=False,         # sem janela de console
    icon='assets/book.ico',
    upx=True,              # compressão UPX
    excludes=['tkinter', 'customtkinter'],  # não usa mais Tk
)
```

> **Por que `langdetect` precisa de tratamento especial?**
> O langdetect carrega 55 perfis de idioma via `pkgutil.get_data()` em tempo de execução. O PyInstaller não detecta esses arquivos por análise estática — sem `collect_data_files("langdetect")`, o `.exe` falha silenciosamente ao detectar idioma.

### Não versionar
O `.gitignore` já exclui `dist/` e `build/`. Nunca comite esses diretórios — são artefatos de build.

---

## 7. CI/CD (`.github/workflows/ci.yml`)

O GitHub Actions roda automaticamente em cada push e pull request:

```yaml
steps:
  - uses: actions/setup-python@v5
    with:
      python-version: "3.11"

  - name: Instalar dependências
    run: |
      python -m pip install --upgrade pip
      pip install -r requirements.txt -r requirements-dev.txt

  - name: Lint (ruff)
    run: ruff check .

  - name: Testes (pytest)
    run: pytest --cov=core --cov=data -q
```

Um PR só é seguro de mergear se o CI passar os dois passos.

---

## 8. Configuração do ruff (`pyproject.toml`)

```toml
[tool.ruff]
line-length = 100
target-version = "py311"
exclude = [".venv", "build", "dist"]

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP"]
# E = erros de estilo
# F = pyflakes (imports não usados, variáveis não definidas)
# I = isort (ordem de imports)
# B = bugbear (padrões propensos a bugs)
# UP = pyupgrade (moderniza o código para Python 3.11)
ignore = ["E501"]  # linha longa — controlado por line-length, mas listas de UI variam
```
