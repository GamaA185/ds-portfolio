# Ficha de Estilo — `boletim-estrutural`

- **Status:** `ativo`
- **Data:** `2026-12-23`
- **Referência fora da web:** Páginas de cotações impressas do *Wall Street Journal* + sinalização ferroviária suíça (SBB CFF FFS) + cabeçalho de barra utilitária horizontal web.
- **Origem / Mistura:**
  - **De B (`pregao-tabular`):** fundo cinza-gelo frio `#EEF2F5`, superfícies brancas nítidas `#FFFFFF`, filetes estruturais `1px`/`2px`, acento raro vermelho-lacre `#B91C1C`, alta densidade tabular e `IBM Plex Sans`.
  - **De C (`ardosia-braun`):** minimalismo tipográfico do título em `Bricolage Grotesque` (sem serifa ornamental), cabeçalho assimétrico enxuto e régua fina de calibração horizontal como única entrada coreografada.
  - **De A (`cianotipia-lombada` + referência horizontal do usuário):** separação clara entre barra de navegação e área de leitura, transposta para o topo horizontal com ícones SVG lineares `18px` + rótulo + sublinhado ativo de `2px` e divisor vertical antes do link externo.
- **Motivo da escolha:** Preferência direta do usuário comparando A, B e C lado a lado.

## Impressão Digital (7 Eixos)

| Eixo | Valor |
|---|---|
| **Fundo** | Claro frio cinza-gelo (`#EEF2F5`) com folha/barra branca (`#FFFFFF`) |
| **Tipografia** | `Bricolage Grotesque` (títulos 700/800) + `IBM Plex Sans` (corpo e dados `tabular-nums`, sem mono decorativo) |
| **Estrutura** | Barra horizontal dividida no topo + composição variável por página (tabela, workbench, série larga, processo) |
| **Densidade** | Média-densa (alta razão sinal/ruído) |
| **Forma** | Filetes `1px`/`2px` e planos limpos sem sombras suaves nem bordas arredondadas pesadas |
| **Movimento** | Revelação horizontal única na régua de calibração (`scaleX`, respeitando `prefers-reduced-motion`) + resposta tátil instantânea |
| **Assinatura** | Barra horizontal superior com ícones lineares e divisor vertical + filetes estruturais pretos + régua de calibração com acento vermelho-lacre |

## Tokens CSS

```css
:root {
  --bg: #EEF2F5;
  --surface: #FFFFFF;
  --surface-subtle: #F6F8FA;
  --ink: #111820;
  --ink-muted: #42505F;
  --rule: #111820;
  --border: #C7D1DC;
  --accent: #B91C1C;
  --accent-soft: #FDF2F2;
  --positive: #0F5132;
  --font-display: 'Bricolage Grotesque', -apple-system, BlinkMacSystemFont, sans-serif;
  --font-body: 'IBM Plex Sans', -apple-system, BlinkMacSystemFont, sans-serif;
}
```

## O que é constante vs. variável por página
- **Constante:** barra horizontal superior, fontes, paleta, filetes, régua de calibração, controles e `tabular-nums`.
- **Variável por página:** composição ditada pela tarefa (`index`: tabela dominante; `churn`: workbench de decisão no topo; `macro`: série larga full-width no topo; `ab-testing`: calculadora + faixa CUPED + OBF; `rag-eval`: tese + Pareto ao lado + corpus pesquisável; `lakehouse`: fluxo sequencial Bronze→Silver→Gold no topo).

## Exceções justificadas (Vícios de IA)
- Nenhuma.

## Provas visuais
- [design/provas/boletim-estrutural/silhuetas.png](../provas/boletim-estrutural/silhuetas.png) (mosaico versionado de silhuetas; capturas individuais `360px`/`768px`/`1280px` geradas localmente sob demanda)
