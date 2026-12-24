# Ficha de Estilo — `<nome>`

- **Status:** `candidato` | `ativo` | `rejeitado`
- **Data:** `YYYY-MM-DD`
- **Referência fora da web:** `<revista, livro, arquitetura, ciência, cinema, sinalização>`
- **Origem / Mistura:** `<original ou derivado de X + Y>`
- **Motivo da escolha ou rejeição:** `<registro direto da reação do usuário>`

## Impressão Digital (7 Eixos)

| Eixo | Valor |
|---|---|
| **Fundo** | `<claro quente | claro frio | branco | cor saturada | escuro>` |
| **Tipografia** | `<famílias, pesos, uso ou ausência de mono>` |
| **Estrutura** | `<coluna única | tabela dominante | página dividida | índice | ...>` |
| **Densidade** | `<esparsa | média | densa>` |
| **Forma** | `<filetes | blocos cheios | sem bordas | recortes | ...>` |
| **Movimento** | `<nenhum | revelação | desenho de dados | resposta à ação>` |
| **Assinatura** | `<elemento único que identifica este estilo de longe>` |

## Tokens CSS

```css
:root {
  --bg: ;
  --surface: ;
  --ink: ;
  --ink-muted: ;
  --border: ;
  --accent: ;
  --font-display: ;
  --font-body: ;
}
```

## O que é constante vs. variável por página
- **Constante no sistema:** fontes, paleta, escala de espaçamento, assinatura, comportamento de controles.
- **Variável por página:** composição ditada pela tarefa do conteúdo (tabela, série larga, processo, decisão + evidência).

## Exceções justificadas (Vícios de IA)
- `<nenhuma, ou justifique explicitamente se algum item da lista entrou por exigência do assunto>`

## Provas visuais
- `design/provas/<nome>/` (`360px`, `768px`, `1280px`, `silhuetas.png`)
