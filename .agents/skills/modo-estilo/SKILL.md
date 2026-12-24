---
name: modo-estilo
description: Use ao criar, refazer ou criticar qualquer interface visual (site, página, dashboard, portfólio), ao salvar, listar, trocar ou combinar estilos, quando o usuário escrever /ESTILO, ou quando disser que algo está feio, genérico ou com cara de IA.
---

# Modo Estilo

Objetivo: interface autoral, legível e diferente das anteriores, com um acervo de estilos que melhora a cada reação do usuário.

Uma lista de proibições só impede o clichê conhecido: a IA troca Inter pela segunda fonte mais comum e continua genérica. Por isso este processo se apoia em quatro coisas: conteúdo real, comparação estrutural, olhar a tela renderizada e registrar o que o usuário preferiu.

## Arquivos no projeto

```
DESIGN.md                    estilo ativo: nome, link para a ficha e exceções deste projeto
design/INDICE.md             uma linha por estilo, com a impressão digital
design/estilos/<nome>.md     ficha completa (copie de modelos/ficha-estilo.md)
design/licoes.md             o que as reações do usuário ensinaram
design/provas/<nome>/        capturas de tela aprovadas e rejeitadas
```

Crie o que faltar a partir de `modelos/`. Nunca sobrescreva a ficha de um estilo para criar outro.

## Escolha o modo

| Pedido | Modo |
|---|---|
| Tela nova sem estilo ativo, "quero outro estilo" | Criar |
| Tela nova com estilo ativo, "use o estilo X" | Construir |
| Reação do usuário: "feio", "gostei", correção | Aprender |
| "Que estilos temos?" | Mostrar o índice com as capturas |
| "Mistura A com B" | Criar uma ficha nova, dizendo o que vem de cada um |

## Criar

1. **Leia `design/INDICE.md` e `design/licoes.md`.**
2. **Parta do assunto.** Anote: quem lê, a tarefa principal de cada página, os objetos e documentos próprios do assunto, e o conteúdo mais difícil de encaixar (maior número, maior título, maior tabela).
3. **Gere 8 conceitos em rascunho**, cada um com a chance estimada de uma IA comum escolhê-lo. A estimativa serve para forçar variedade; ela é um palpite do modelo, não uma medida de qualidade.
4. **Preencha a impressão digital** de cada um:

   | Eixo | Exemplos de valor |
   |---|---|
   | Fundo | claro quente, claro frio, branco, cor saturada, escuro |
   | Tipografia | serifa, grotesca, condensada, manuscrita, uma família só, com ou sem mono |
   | Estrutura | coluna única, tabela dominante, mapa, linha do tempo, página dividida, índice |
   | Densidade | esparsa, média, densa |
   | Forma | filetes, blocos cheios, sem bordas, recortes, traço à mão |
   | Movimento | nenhum, revelação, desenho de dados, resposta à ação |
   | Assinatura | o elemento que identifica o estilo |

5. **Selecione 3.** Entre si e em relação aos estilos do acervo, devem diferir em pelo menos 4 dos 7 eixos. Dois finalistas não podem ter o mesmo Fundo nem a mesma Estrutura. Nome e referência diferentes não contam como diferença.
6. **Mostre, em vez de descrever.** Monte a mesma seção, com o mesmo conteúdo real, nos 3 estilos. Capture e apresente as telas lado a lado, com o ganho e o risco de cada uma em uma frase. Não gaste espaço com os descartados.
7. **Espere a escolha.** Grave a ficha, atualize o índice e aponte `DESIGN.md` para ela. Guarde os outros dois como `candidato` ou `rejeitado`, com o motivo que o usuário deu.

## Construir

**Separe o que é do sistema do que é da página.**

- Constante no projeto: fontes, cores, espaçamento, assinatura, comportamento dos controles.
- Variável por página: a composição. Escolha pela tarefa do conteúdo: comparar pede tabela; mudança no tempo pede série larga; processo pede sequência; decisão pede a conclusão ao lado da evidência.

Antes do código, faça um esboço em texto de cada página. Se dois esboços tiverem a mesma ordem de blocos sem que o conteúdo peça, refaça um.

**Encaixe do texto:**

- Projete com o valor real mais longo, por exemplo `$76,385,224.37`, e não com `$1,234`.
- Em grid e flex, use `minmax(0, 1fr)` ou `min-width: 0` nos filhos.
- Número não quebra: `white-space: nowrap; font-variant-numeric: tabular-nums`. Se não couber, reduza a quantidade de colunas ou abrevie com o valor completo disponível. Não esconda com `overflow: hidden`.
- Use altura mínima, nunca altura fixa, em caixas com texto.
- Limite parágrafos a cerca de 75 caracteres por linha.

**Ousadia em um lugar só.** A assinatura chama atenção; o resto fica quieto e ajuda a ler.

**Movimento:** no máximo uma entrada coreografada. O conteúdo precisa existir sem ela e respeitar `prefers-reduced-motion`.

## Vícios de IA

Evite por padrão. Um item só entra se o assunto pedir, com o motivo escrito na ficha.

- Inter, Roboto, Arial, Open Sans, Space Grotesk; e a dupla substituta Instrument Serif + Plus Jakarta Sans.
- Fundo creme + texto quase preto + um acento terroso.
- Fundo quase preto + um acento neon.
- Gradiente roxo ou azul.
- Hero centralizado com dois botões, ou número gigante com legenda pequena.
- Cartões idênticos com a mesma borda arredondada e sombra suave.
- Rótulo pequeno em maiúsculas acima de cada título.
- Fonte mono em todo dado ou etiqueta.
- Numeração 01, 02, 03 sem sequência real.
- O mesmo fade-up em tudo; emoji como ícone.

Esta lista envelhece. Quando um recurso aparecer em dois estilos seguidos do acervo, proponha incluí-lo.

## Verificar: obrigatório antes de entregar

Um checklist preenchido de memória não prova nada. Renderize e olhe.

1. Rode, a partir da raiz do projeto, ajustando o caminho da skill:
   `python .agents/skills/modo-estilo/scripts/auditar.py docs/*.html --saida design/provas/<nome>`
   Precisa de `pip install playwright` e `playwright install chromium`. Sem isso, use o navegador disponível em 360, 768 e 1280 px e diga que a auditoria automática não rodou.
2. Corrija todo `ERRO`. Avalie cada `AVISO`.
3. **Abra as capturas** e aponte os 3 piores defeitos visuais, com lugar e causa. "Está bom" não é uma crítica. Corrija e capture de novo, até 3 rodadas.
4. Abra `silhuetas.png`, com as páginas borradas e em cinza. Se não der para distinguir as páginas, mude a composição, não a cor.
5. Entregue assim:

```
[ESTILO ON · conceito: <nome>]
Auditoria: <n> erros, <n> avisos, em 360/768/1280 px
Corrigido após olhar: <defeitos>
Ainda em dúvida: <o que o usuário deve olhar>
```

A auditoria encontra defeitos mensuráveis. Ela não diz se ficou bonito; quem decide isso é o usuário.

## Aprender

A cada reação do usuário:

1. **Localize.** "Feio" pode ser cor, proporção, densidade, fonte ou encaixe. Olhe a captura e proponha a causa mais provável. Se houver duas, faça duas versões que mudem só esse ponto e pergunte qual é melhor. Uma comparação ensina mais que um adjetivo.
2. **Decida onde guardar:**
   - vale só para este estilo: na ficha dele;
   - vale para o gosto do usuário ou para qualquer estilo: em `design/licoes.md`;
   - ajuste pontual: só corrija.
3. **Escreva a lição** no formato do arquivo e peça confirmação quando ela for dedução sua. Silêncio não é aprovação.
4. **Guarde as duas capturas**, a preferida e a rejeitada.
5. Uma lição vira regra com 3 casos independentes ou instrução direta do usuário. Um caso contrário a põe em revisão.

Não transforme o gosto em fórmula: se 3 estilos aprovados seguidos tiverem o mesmo valor em 4 eixos, avise e proponha um que fuja disso.

## /ESTILO

Releia este arquivo, `DESIGN.md` e `design/licoes.md`. Renderize a última entrega, liste os defeitos e refaça.
