# Pesquisa e Plano de Melhorias Voltadas ao Usuário — Ler Comigo

> **Data:** 30/12/2026  
> **Status:** ✅ **16 de 17 funcionalidades implementadas e validadas** (`251 passed`, `ruff` com 0 erros). O item **2 (Exportar MP3)** foi pulado conforme solicitado.  
> **Foco:** Funcionalidades tangíveis, visíveis e acessíveis diretamente pelo usuário final (experiência de leitura, áudio/TTS, estudo, idiomas, biblioteca e conforto visual).  
> **Referências pesquisadas:** Speechify, ElevenReader, NaturalReader, Voice Dream Reader, Readwise Reader, LingQ e Kindle.

---

## 1. Benchmark de Mercado (O que os usuários mais amam nos líderes)

| Recurso valorizado pelos usuários | Speechify / ElevenReader | NaturalReader | Voice Dream | Readwise / LingQ / Kindle | **Ler Comigo (Hoje)** |
|---|---|---|---|---|---|
| Narração neural palavra a palavra | ✅ | ✅ | ✅ | ❌ / Parcial | ✅ Já tem (`edge-tts` + sync) |
| Dicionário + Tradutor + Vocabulário | Parcial | ❌ | Parcial | ✅ (LingQ / Kindle) | ✅ Já tem (+ export Anki) |
| Grifos com cores, notas e exportação | Parcial | ❌ | ✅ | ✅ (Readwise) | ✅ Já tem (MD / JSON / CSV) |
| **Clicar numa frase para começar a ler dali** | ✅ | ✅ | ✅ | — | ❌ **Falta** |
| **Exportar livro/capítulo em MP3** | Parcial | ✅ | ❌ | — | ❌ **Falta** (já baixa offline!) |
| **Pronúncia personalizada (glossário TTS)** | ✅ | ✅ | ✅ | — | ❌ **Falta** |
| **Flashcards / Revisão Espaçada interna** | ❌ | ❌ | ❌ | ✅ (Readwise / LingQ) | ❌ **Falta** (só exporta Anki) |
| **Recorte automático de margens (PDF Crop)** | ✅ | ❌ | ✅ | ✅ | ❌ **Falta** |
| **Modo 2 páginas lado a lado (Livro aberto)** | ❌ | ❌ | ❌ | ✅ (Desktop) | ❌ **Falta** |
| **Ler texto colado / Artigo da Web (URL)** | ✅ | ✅ | ✅ | ✅ (Readwise / LingQ) | ❌ **Falta** |
| **OCR para PDFs escaneados** | ✅ | ✅ | ✅ | — | ❌ **Falta** (só exibe aviso) |
| **Régua de foco / Máscara de leitura** | ❌ | ❌ | ✅ | ❌ | ❌ **Falta** |
| **Metas diárias e Sequência (Streak)** | ❌ | ❌ | ❌ | ✅ (Kindle / Readwise) | ❌ **Falta** (só total de horas) |
| **Lista com prévia dos resultados de busca** | ❌ | ❌ | ✅ | ✅ | ❌ **Falta** (só mostra `1 / N`) |

---

## 2. Catálogo de Melhorias Acessíveis ao Usuário

### A. Experiência de Áudio & Narração (TTS)

#### 1. "Ler a partir daqui" (Clique direto no texto)
- **Dor atual:** Para começar a ouvir a partir do 3º parágrafo de uma página, o usuário precisa apertar `→` várias vezes até chegar lá.
- **Como o usuário acessa:** Botão direito em qualquer palavra/parágrafo → **"▶ Ler a partir daqui"** (ou atalho `Alt+Clique` na palavra).
- **Valor:** É o recurso número 1 em fluidez no Speechify, NaturalReader e Voice Dream.
- **Esforço / Impacto:** 🟢 Baixo esforço · 🔥 **Impacto altíssimo**

#### 2. Exportar Capítulo ou Livro como Audiolivro (`.mp3`)
- **Dor atual:** O app já baixa todos os trechos de áudio para uso offline, mas o usuário só consegue ouvir dentro do Ler Comigo no PC.
- **Como o usuário acessa:** Menu `⋯` → **"Exportar audiolivro (MP3)..."**, podendo escolher *Página atual*, *Intervalo de páginas / Capítulo* ou *Livro inteiro*.
- **Valor:** Permite colocar o MP3 no celular, pen drive ou carro (um dos diferenciais mais pagos no NaturalReader).
- **Esforço / Impacto:** 🟡 Médio esforço · 🔥 **Impacto altíssimo**

#### 3. Dicionário de Pronúncia Personalizada (Glossário TTS)
- **Dor atual:** O TTS frequentemente lê errado nomes de personagens, siglas (`SQL`, `API`, `Dr.`), palavras estrangeiras no meio de um livro em português ou termos técnicos.
- **Como o usuário acessa:** Botão direito numa palavra → **"Corrigir pronúncia..."** ou menu `⋯` → **"Pronúncias personalizadas"** (tabela `Original → Como ler`, global ou por livro).
- **Valor:** Recurso clássico do Voice Dream Reader e Speechify que elimina a maior irritação de quem ouve livros longos.
- **Esforço / Impacto:** 🟢 Baixo esforço · ⭐ **Impacto alto**

#### 4. Filtros Inteligentes de Narração + Velocidades até `3×`
- **Dor atual:** Em livros acadêmicos ou técnicos, o TTS lê em voz alta links gigantes (`https://...`), citações numéricas (`[12]`, `[34-36]`) e texto entre parênteses longos; além disso, a velocidade máxima atual para em `2×`.
- **Como o usuário acessa:** Popover de áudio/transporte → opções marcáveis: *"Pular URLs"*, *"Pular citações `[1]`"*, *"Pular notas entre parênteses"*, e velocidades `2.25×`, `2.5×`, `3×`.
- **Esforço / Impacto:** 🟢 Baixo esforço · ⭐ **Impacto médio/alto**

#### 5. Sons Ambiente Opcionais para Foco (Chuva, Lareira, Café, Ruído Marrom)
- **Dor atual:** Muitos usuários abrem YouTube/Spotify no fundo enquanto leem para abafar barulho externo.
- **Como o usuário acessa:** Ícone discreto de onda sonora na barra inferior (ou no Modo Foco) com volume independente.
- **Esforço / Impacto:** 🟢 Baixo esforço · ⭐ **Impacto médio** (diferencial de carinho/UX)

---

### B. Estudo, Retenção e Aprendizado de Idiomas

#### 6. Flashcards e Revisão Espaçada (SRS) Integrados
- **Dor atual:** O usuário salva palavras no vocabulário e faz grifos, mas nunca volta a revisá-los — a menos que exporte manualmente para o Anki.
- **Como o usuário acessa:** Botão **"Revisar (Flashcards)"** dentro do diálogo de Vocabulário e na tela da Biblioteca. Mostra a palavra (com áudio da pronúncia!) → usuário clica em *"Mostrar resposta"* → avalia *"Errei / Difícil / Bom / Fácil"* (algoritmo SM-2 simples).
- **Valor:** Traz o melhor do **LingQ** e do **Readwise Daily Review** direto para dentro do Ler Comigo, sem depender de outro programa.
- **Esforço / Impacto:** 🟡 Médio esforço · 🔥 **Impacto altíssimo**

#### 7. Destaque Automático de Palavras Salvas na Página (Modo LingQ)
- **Dor atual:** Quando o usuário lê um livro em inglês/espanhol/alemão e reencontra uma palavra que já pesquisou há 20 páginas, precisa clicar e traduzir tudo de novo.
- **Como o usuário acessa:** Toggle **"Destacar meu vocabulário"** no popover `Aa`. Palavras já presentes em `vocabulary.json` aparecem com um sublinhado pontilhado suave; passar o mouse ou clicar mostra instantaneamente a tradução salva.
- **Esforço / Impacto:** 🟡 Médio esforço · 🔥 **Impacto altíssimo** (para estudantes de idiomas)

#### 8. Lista de Prévia na Busca (`Ctrl+F`)
- **Dor atual:** A busca atual só mostra `3 / 47` e obriga o usuário a apertar `Enter` 20 vezes para achar em qual capítulo/contexto a palavra aparece.
- **Como o usuário acessa:** Ao digitar no `Ctrl+F`, um botão **"Lista"** (ou painel lateral retrátil) exibe cada ocorrência com número da página e a frase ao redor destacada em negrito; clicar salta direto para o trecho.
- **Esforço / Impacto:** 🟢 Baixo/Médio esforço · 🔥 **Impacto alto**

#### 9. Tags nos Grifos + Exportação Pronta para Obsidian / Notion
- **Dor atual:** Grifos hoje só têm cor e nota livre; em livros de estudo com 80+ grifos, falta categorizar por tema (ex.: `#resumo`, `#prova`, `#citação`).
- **Como o usuário acessa:** Ao editar a nota de um grifo, campo de **Tags**; no painel de Grifos, filtro por tag; na exportação, opção **"Markdown (Obsidian)"** com cabeçalho YAML (`title`, `tags`, `date`) e agrupamento por capítulo do Sumário.
- **Esforço / Impacto:** 🟢 Baixo esforço · ⭐ **Impacto alto**

---

### C. Conforto Visual e Leitura de PDFs Difíceis

#### 10. Recorte Automático de Margens ("Crop Margins")
- **Dor atual:** Muitos PDFs (principalmente artigos, apostilas e livros escaneados) têm margens brancas enormes que desperdiçam 30% da tela.
- **Como o usuário acessa:** Opção **"Recortar margens"** no popover `Aa` (usa `page.get_bboxlog()` / bounding box real do conteúdo para remover bordas vazias automaticamente).
- **Valor:** Melhora imediatamente a legibilidade em telas de notebook.
- **Esforço / Impacto:** 🟢 Baixo/Médio esforço · 🔥 **Impacto altíssimo**

#### 11. Modo 2 Páginas Lado a Lado ("Livro Aberto")
- **Dor atual:** Em monitores widescreen (Full HD / Ultrawide), sobra muito espaço vazio nas laterais ao ver apenas 1 página.
- **Como o usuário acessa:** No popover `Aa` → Layout: `1 Página` | `Contínuo` | **`2 Páginas`**.
- **Esforço / Impacto:** 🟡 Médio esforço · ⭐ **Impacto alto**

#### 12. Régua de Foco / Máscara de Leitura (Acessibilidade / TDAH)
- **Dor atual:** Em páginas densas com texto pequeno, é fácil perder a linha ou cansar a vista.
- **Como o usuário acessa:** Toggle **"Régua de leitura"** no popover `Aa` (ou atalho `Ctrl+Shift+R`). Escurece levemente a página acima e abaixo de uma faixa horizontal ajustável que acompanha o mouse ou a linha sendo narrada.
- **Esforço / Impacto:** 🟢 Baixo esforço · ⭐ **Impacto alto**

#### 13. Tema Completo da Interface (Claro / Escuro / Sépia) + Controle de Contraste da Página
- **Dor atual:** O tema `Original / Sépia / Escuro` muda apenas a folha do PDF, enquanto a barra superior, o player e a biblioteca ficam sempre em preto (`#0E0E0E`). Além disso, PDFs escaneados "lavados" (cinza claro) ficam difíceis de ler.
- **Como o usuário acessa:** Seletor de tema da interface no `Aa` e slider de **Contraste / Nitidez** para páginas escaneadas.
- **Esforço / Impacto:** 🟡 Médio esforço · ⭐ **Impacto médio/alto**

---

### D. Produtividade, Biblioteca e Novos Formatos de Entrada

#### 14. Ler Texto Colado ou Artigo da Web ("Leitura Rápida")
- **Dor atual:** Se o usuário quer ouvir um artigo de site, um e-mail longo ou um texto do trabalho com as vozes e dicionário do Ler Comigo, hoje precisa converter para PDF antes.
- **Como o usuário acessa:** Botão **"Colar texto / URL"** na tela da Biblioteca (ou `Ctrl+Shift+N`). Converte o texto ou o corpo limpo da página web (via `beautifulsoup4`, já instalado!) em um documento legível na hora.
- **Valor:** Expande o Ler Comigo de "leitor de arquivos" para "central de leitura e áudio" (como ElevenReader, Speechify e Readwise Reader).
- **Esforço / Impacto:** 🟡 Médio esforço · 🔥 **Impacto altíssimo**

#### 15. Metas Diárias, Sequência (Streak) e Calendário de Leitura
- **Dor atual:** O diálogo de Estatísticas hoje mostra apenas números brutos (tempo total e sessões).
- **Como o usuário acessa:** Na tela de **Estatísticas** (e um selo discreto na Biblioteca): configurar meta diária (ex.: `20 min/dia`), ver quantos dias seguidos manteve a meta (`🔥 7 dias`), barra de progresso de hoje e calendário visual dos últimos 90 dias.
- **Esforço / Impacto:** 🟢 Baixo/Médio esforço · ⭐ **Impacto alto** (engajamento e hábito)

#### 16. OCR Opcional para PDFs Escaneados
- **Dor atual:** Quando o usuário abre um PDF que é imagem escaneada, o app apenas avisa que não há texto selecionável — impossibilitando TTS, dicionário, busca e grifo por texto.
- **Como o usuário acessa:** Ao detectar página sem texto, exibir botão **"Reconhecer texto (OCR)"** (usando `rapidocr-onnxruntime` ou `tesseract` opcional), gerando uma camada de texto pesquisável/narrável para aquele PDF.
- **Esforço / Impacto:** 🔴 Alto esforço · 🔥 **Impacto altíssimo**

#### 17. Painel Lateral de Miniaturas de Páginas (Thumbnails)
- **Dor atual:** Para folhear visualmente livros ilustrados, apostilas com gráficos ou slides, o slider numérico de páginas não ajuda a encontrar uma figura específica.
- **Como o usuário acessa:** Aba **"Miniaturas"** dentro do popover/painel do Sumário (ao lado de *Capítulos* e *Marcadores*).
- **Esforço / Impacto:** 🟡 Médio esforço · ⭐ **Impacto médio/alto**

---

## 3. Top 5 Recomendadas para Implementar Primeiro ("Vitórias Rápidas")

Se quisermos entregar o **maior salto de valor perceptível para o usuário** no menor tempo possível, esta é a ordem recomendada:

1. **"▶ Ler a partir daqui"** (clique direito em qualquer palavra/parágrafo para iniciar o TTS exatamente daquela frase) — *muda completamente o uso diário do áudio*.
2. **Dicionário de Pronúncia Personalizada** (corrigir como o TTS fala nomes/siglas + filtros para pular URLs/citações `[1]`) — *resolve a maior dor de quem escuta livros*.
3. **Exportar Capítulo/Livro em MP3** (aproveitando o motor offline que já existe) — *permite levar a leitura para o celular/carro*.
4. **Flashcards (SRS) integrados para o Vocabulário** — *transforma palavras salvas em aprendizado real sem precisar do Anki*.
5. **Recorte Automático de Margens (`Crop Margins`) + Régua de Foco + Metas/Streak nas Estatísticas** — *melhora imediata no conforto visual e motivação de leitura*.
