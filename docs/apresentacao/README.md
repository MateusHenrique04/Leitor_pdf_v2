# Apresentação de banca

| Arquivo | O que é |
|---|---|
| `Ler-Comigo-banca.pptx` | O deck, 11 slides, 16:9. Traz o roteiro nas anotações do apresentador |
| `Roteiro-apresentacao.pdf` | **O roteiro para imprimir e levar na mao** |
| `ROTEIRO.md` | A fonte do roteiro — edite aqui |
| `gerar_roteiro_docx.py` + `gerar_roteiro_pdf.ps1` | Geram o PDF acima a partir do `.md` |
| `gerar_slides.py` | Gera o `.pptx`. Edite aqui, não no PowerPoint, para não perder as alterações |
| `imagens/` | Capturas do aplicativo usadas nos slides |
| `checar_audio.py` | Verificador de audio, para rodar no notebook antes de apresentar |

## Regerar o deck

```bash
python docs/apresentacao/gerar_slides.py
```

Sobrescreve o `.pptx`. Se você editar os slides direto no PowerPoint,
rodar o script de novo desfaz as edições.

## Os números dos slides

Vêm das seções 17 e 18 do TCC e são reprodutíveis. Não acrescente número
que não possa refazer — a banca pode perguntar como foi medido.

## Falta preencher

O slide 1 traz `Orientador: [PREENCHER]`, pela mesma razão da folha de
rosto do TCC.
