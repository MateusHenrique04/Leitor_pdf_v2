# Ler Comigo — leitor de PDF com narração e dicionário interativo

Aplicativo desktop (Windows/Linux/Mac, Python + PySide6 (Qt)) para
ler PDFs em voz alta com destaque sincronizado palavra a palavra, dicionário
interativo (clique numa palavra para ver a definição em PT/EN/ES), grifos
persistentes, biblioteca de livros com progresso salvo, sumário e busca de
texto.

## Por que este projeto existe

<!-- preencher -->

## Funcionalidades

- **Leitura em voz alta (TTS)** via [edge-tts](https://github.com/rany2/edge-tts),
  com auto-scroll sincronizado palavra a palavra. Vozes em português (BR),
  inglês (US) e espanhol nas duas variantes — peninsular (ES) e mexicana
  (MX), o "espanhol latino".
- **Dicionário interativo**: clique em qualquer palavra do PDF para ver a
  definição (dicio.com.br / Wiktionary para PT-BR, Free Dictionary API
  para EN/ES), com detecção automática de idioma.
- **Grifos** por seleção de palavras: cores, notas, lista com busca, desfazer
  e exportação para Markdown. Arraste a partir de uma palavra para grifar;
  clique num grifo para editar.
- **Barra de tempo do audiolivro**: mostra a posição atual e a duração
  estimada do livro inteiro, e um clique leva direto ao minuto escolhido.
- **Ajuste de página por largura ou por página inteira**, com o texto
  ocupando toda a largura disponível e o auto-scroll acompanhando a voz.
- **Biblioteca**: acompanha progresso de leitura, marca livros como lidos.
- **Sumário (TOC)** e **busca de texto** em todo o documento.
- **Modo leitura** (`Tab`): esconde biblioteca e painel de ajustes — a
  página passa de ~46% para ~73% da janela.
- **Modo Foco**: bloqueia trocar de livro/fechar o app por um tempo definido.
- Preferências (voz, velocidade, volume, zoom, cor de grifo, auto-scroll)
  são salvas entre sessões.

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
| `Ctrl+Shift+H` | Grifar a seleção (menu aberto) |
| `Ctrl+Z` | Desfazer alteração em grifos |
| `Ctrl+O` | Abrir PDF |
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
main.py              # ponto de entrada — só inicializa App()
config.py            # cores, fontes, vozes, paths — única fonte de verdade
core/                 # lógica de negócio, sem dependência de UI
  pdf_renderer.py     # abrir/renderizar PDF, extrair texto, buscar trechos (PyMuPDF)
  text.py             # divisão de texto em frases para o TTS
  dictionary.py       # busca de definições (scraping + APIs)
  tts.py              # geração de áudio (edge-tts)
  player.py           # reprodução de áudio (pygame)
  generation.py       # cancelamento de trabalho obsoleto entre threads
data/                 # persistência em JSON (biblioteca, histórico, grifos, preferências)
ui/                   # interface (PySide6/Qt): widgets por região da tela
                      # + mixins de comportamento compostos em App
tests/                # testes automatizados (pytest)
```

Para instruções detalhadas de onde editar cada tipo de mudança, veja
[`ADICIONAR_FUNCIONALIDADE.md`](ADICIONAR_FUNCIONALIDADE.md).

Para arquitetura, fluxos internos (loop de leitura, busca de texto no PDF,
zoom/pan, cascata do dicionário), formatos dos arquivos JSON de estado e
decisões de design, veja
[`DOCUMENTACAO_TECNICA.md`](DOCUMENTACAO_TECNICA.md).

## Branches do repositório

| Branch | O que é |
|---|---|
| `main` | Versão **desktop** (Python + PySide6/Qt). É aqui que o app evolui. |
| `feature/versao-mobile-tcc` | Versão **Android** (Kotlin + Gradle). Projeto separado, **histórico próprio** — não compartilha nenhum commit com a `main` e **não deve ser mergeada** nela: são stacks diferentes. Como compilar e instalar: [`docs/MOBILE.md`](docs/MOBILE.md). |

Branches já incorporadas à `main` (mantidas só por histórico, nenhum commit
exclusivo): `melhorias-auditoria-codigo`, `copilot/deploy-workspace-2026-11-16`.

> **Atenção ao clonar:** se `git fetch --all` não trouxer todas as branches,
> verifique o refspec do remote — ele precisa ser o padrão:
> ```bash
> git config --get-all remote.origin.fetch   # esperado: +refs/heads/*:refs/remotes/origin/*
> ```
> Um refspec restrito a uma única branch esconde as outras do clone local.

## Licença

[MIT](LICENSE).
