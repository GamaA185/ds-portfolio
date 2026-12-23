# ds-project-template

> **Resumo em 1 frase:** Explique claramente qual problema de negócio/usuário este projeto resolve e qual o diferencial técnico.

## 1. Problema & Contexto de Negócio
- **O problema:** Qual decisão este projeto ajuda a tomar?
- **Métrica de negócio:** Como o sucesso é medido fora do notebook (ex.: lucro, custo evitado, tempo economizado)?
- **Métrica técnica:** Qual métrica valida o modelo/sistema?
- **Fora de escopo na v1:** Liste conscientemente o que ficou para depois.

## 2. Arquitetura

```mermaid
flowchart LR
    A["Dados Brutos"] --> B["Limpeza & SQL (DuckDB)"]
    B --> C["Treino & Validação"]
    C --> D["Avaliação de Negócio"]
    D --> E["App / API / Relatório"]
```

## 3. Resultados (Baseline vs. Modelo Final)

| Modelo / Política | Métrica Técnica | Métrica de Negócio | Observação |
|---|---|---|---|
| Baseline | — | — | Referência simples sem leakage |
| Modelo Final | — | — | Melhor trade-off calibrado |

## 4. Decisões Técnicas & Trade-offs
- **Por que esta stack?** (ex.: DuckDB local em vez de banco pesado, `uv` para reprodutibilidade).
- **Prevenção de Data Leakage:** como o split e o pré-processamento foram isolados.

## 5. Como Rodar Localmente

### Windows (PowerShell)
```powershell
.\tasks.ps1 setup
.\tasks.ps1 data
.\tasks.ps1 train
.\tasks.ps1 test
```

### Linux / macOS
```bash
make setup
make data
make train
make test
```

## 6. Limitações & Próximos Passos
- Liste limitações honestas dos dados e o que evoluiria em uma v2.
