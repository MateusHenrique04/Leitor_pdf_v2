# Ler Comigo — leitor de PDF com narração e dicionário interativo

Aplicativo desktop (Windows/Linux/Mac, Python + PySide6 (Qt)) para
ler PDFs em voz alta com destaque sincronizado palavra a palavra, dicionário
interativo (clique numa palavra para ver a definição em PT/EN/ES), tradutor
online integrado, grifos persistentes, biblioteca em grade com capas e
progresso salvo, sumário, busca de texto e sincronização opcional de progresso
via Firebase.

## Funcionalidades

- **Leitura em voz alta (TTS)** via [edge-tts](https://github.com/rany2/edge-tts),
  com auto-scroll e destaque sincronizado palavra a palavra. Vozes em
  português (BR), inglês (US) e espanhol nas duas variantes — peninsular (ES)
  e mexicana (MX).
- **Dicionário interativo**: clique em qualquer palavra do PDF para ver a
  definição (dicio.com.br / Wiktionary para PT-BR, Free Dictionary API
  para EN/ES), com detecção automática de idioma.
- **Tradutor online integrado**: traduz palavras e trechos selecionados
  (padrão: detecção automática → PT-BR), usando Google Translate com fallback
  para MyMemory API.
- **Grifos** por seleção de palavras: cores, notas, popover com busca e
  filtro, desfazer e exportação para Markdown. Arraste a partir de uma palavra
  para grifar; clique num grifo para editar.
- **Barra de tempo do audiolivro**: mostra a posição atual, marcadores de
  capítulo e duração estimada do livro inteiro; um clique leva direto ao ponto
  escolhido.
- **Temas e ajuste de página**: modos `Original`, `Sépia` e `Escuro`, com
  ajuste em coluna, por largura ou por página inteira.
- **Biblioteca em grade (`Ctrl+B`)**: capas em cache, card "Continuar lendo",
  filtros, ordenação, busca e marcação de livros como lidos.
- **Sumário (TOC)** e **busca de texto** em todo o documento.
- **Modo leitura** (`Tab`): recolhe barra superior e player para focar no
  texto.
- **Modo Foco** (`Ctrl+Shift+F`): bloqueia trocar de livro/fechar o app por um
  tempo definido.
- **Sincronização de progresso opcional (`Ctrl+L`)**: sincroniza página atual
  e status de conclusão via Firebase Authentication e Realtime Database.
- Preferências (voz, velocidade, volume, zoom, tema da página, ajuste, cores
  de grifo e auto-scroll) são salvas entre sessões.

## Instalação

Requer **Python 3.11+**.

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/Mac:
source .venv/bin/activate

pip install -r requirements.txt
```

## Executar

```bash
python main.py
```

## Atalhos de teclado

| Atalho | Ação |
|---|---|
| `Espaço` | Play/pause |
| `←` / `→` | Frase anterior/próxima |
| `Ctrl` + `←` / `→` | Página anterior/próxima |
| `Ctrl+F` | Buscar no texto |
| `Ctrl+H` | Liga/desliga o modo grifar |
| `Ctrl+Z` | Desfazer alteração em grifos |
| `Ctrl+B` | Abrir/fechar a biblioteca |
| `Ctrl+O` | Abrir PDF |
| `Ctrl+L` | Login para sincronização Firebase |
| `Tab` | Alternar modo leitura |
| `+` / `-` | Zoom in/out |
| `Ctrl+0` | Resetar zoom |
| `Ctrl+Shift+F` | Modo Foco |
| `Esc` | Fecha popup de dicionário, busca ou diálogos abertos |
| `Ctrl` + roda do mouse | Zoom (roda sozinha rola/passa de página) |

## Gerar o executável (.exe)

```bash
python -m pip install pyinstaller
python -m PyInstaller main.spec
```

O executável com ícone de livro aberto é gerado em `dist/LerComigo.exe`.
**Não commite `dist/` nem `build/`** — são artefatos de build, já cobertos
pelo `.gitignore`.

## Desenvolvimento

```bash
pip install -r requirements-dev.txt

# Testes
pytest

# Testes com resumo de cobertura (core/ e data/)
pytest --cov=core --cov=data

# Lint
ruff check .
```

O CI (`.github/workflows/ci.yml`) roda `ruff check` e `pytest` em cada
push/PR.

### Estrutura do projeto

```
main.py               # ponto de entrada — inicializa QApplication e App()
config.py             # cores, fontes, vozes, velocidades, paths — fonte única
core/                 # lógica de negócio, sem dependência de UI
  pdf_renderer.py     # abrir/renderizar PDF, extrair texto, buscar trechos (PyMuPDF)
  text.py             # divisão de texto em frases e trechos para o TTS
  tts.py              # geração de áudio e word-timings (edge-tts)
  player.py           # reprodução de áudio (pygame)
  duration.py         # estimativa de duração e linha do tempo do livro
  word_sync.py        # sincronização visual palavra a palavra
  dictionary.py       # busca de definições (dicio.com.br, Wiktionary, Free Dictionary)
  translator.py       # tradução online (Google Translate + fallback MyMemory)
  book_key.py         # chave SHA-256 do PDF com cache local
  firebase_sync.py    # cliente REST Firebase Auth e Realtime Database
  generation.py       # cancelamento de trabalho obsoleto entre threads
data/                 # persistência em JSON (biblioteca, histórico, grifos, prefs, sync)
ui/                   # interface (PySide6/Qt): widgets/popovers por região da tela
                      # + mixins de comportamento compostos em App
tests/                # testes automatizados (pytest)
```

Para instruções detalhadas de onde editar cada tipo de mudança, veja
[`ADICIONAR_FUNCIONALIDADE.md`](ADICIONAR_FUNCIONALIDADE.md).

Para arquitetura, fluxos internos, formatos dos arquivos JSON de estado e
decisões de design, veja
[`DOCUMENTACAO_TECNICA.md`](DOCUMENTACAO_TECNICA.md) e
[`DESCRICAO_TECNICA_DESKTOP.md`](DESCRICAO_TECNICA_DESKTOP.md).

## Licença

[MIT](LICENSE).
