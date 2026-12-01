# Materiais de Estudo — Ler Comigo

> Este repositório de materiais foi criado para explicar o funcionamento técnico do projeto **Ler Comigo** — um leitor de PDF com narração em voz alta (TTS), dicionário interativo, grifos persistentes e exportação para executável Windows.

---

## Documentos disponíveis

| Arquivo | Conteúdo |
|---|---|
| [01_VISAO_GERAL_E_ARQUITETURA.md](01_VISAO_GERAL_E_ARQUITETURA.md) | O que o app faz, a stack de tecnologias, a arquitetura em camadas e a estrutura de pastas. Ponto de partida obrigatório. |
| [02_CAMADA_CORE.md](02_CAMADA_CORE.md) | Detalhes de cada módulo de lógica de negócio (`pdf_renderer`, `tts`, `player`, `text`, `generation`, `duration`, `dictionary`). |
| [03_CAMADA_DATA.md](03_CAMADA_DATA.md) | Como o app persiste dados em JSON: escrita atômica, backup, biblioteca, histórico, grifos e preferências. |
| [04_CAMADA_UI.md](04_CAMADA_UI.md) | Arquitetura da interface em PySide6/Qt: o padrão de mixins, fluxos de UI, sinais/slots, zoom/pan e grifos. |
| [05_CONCORRENCIA_E_FLUXOS.md](05_CONCORRENCIA_E_FLUXOS.md) | Threads, asyncio, GenerationGuard, loop de leitura TTS, barra de tempo e todas as corridas de dados tratadas. |
| [06_BUILD_E_AMBIENTE.md](06_BUILD_E_AMBIENTE.md) | Como configurar o ambiente virtual, instalar dependências e gerar o `.exe` com PyInstaller. |

---

## Ordem recomendada de leitura

```
00_INDICE  →  01_VISAO_GERAL  →  02_CORE  →  03_DATA  →  04_UI  →  05_CONCORRENCIA  →  06_BUILD
```

Cada documento é auto-suficiente para a sua camada, mas é mais fácil entender `04_UI` e `05_CONCORRENCIA` depois de ler `02_CORE`.
