# Profit-Driven Churn — Previsão de Churn Orientada a Lucro Esperado

> **Por que este projeto foge do churn genérico?** A maioria dos modelos de churn para no `ROC-AUC` e aplica um threshold arbitrário (`0.50`). Na prática, dar desconto para quem não ia cancelar destrói margem, enquanto ignorar um cliente de alto ticket com `30%` de risco deixa dinheiro na mesa. Este projeto modela explicitamente o **Lucro Esperado de Retenção por cliente** sobre dados reais (IBM Telco Customer Churn) com **DuckDB SQL**, **LightGBM calibrado**, **SHAP** e um **simulador interativo em Streamlit**.

---

## 1. Formulação Econômica do Problema

Para cada cliente $i$ com probabilidade calibrada de churn $p_i$, receita mensal $M_i$, margem bruta $m$ e horizonte $H$ meses:

- **Valor em risco:** $V_i = M_i \cdot H \cdot m$
- **Custo da oferta (desconto $d$ por $k$ meses):** $C_{\text{oferta}, i} = M_i \cdot d \cdot k$
- **Taxa de salvamento entre churners acionados:** $\gamma$ (padrão `35%`)
- **Taxa de aceite desperdiçado entre fiéis acionados:** $\alpha$ (padrão `50%`)
- **Custo de contato:** $C_{\text{contato}}$ (padrão `$5`)

O **Lucro Esperado** de acionar o cliente $i$ é:

$$\mathbb{E}[\Pi_i] = p_i \cdot \gamma \cdot (V_i - C_{\text{oferta}, i}) - (1 - p_i) \cdot \alpha \cdot C_{\text{oferta}, i} - C_{\text{contato}}$$

A política individualizada aciona o cliente se, e somente se, $\mathbb{E}[\Pi_i] > 0$ (ranqueado por $\mathbb{E}[\Pi_i]$ quando há restrição de capacidade).

---

## 2. Arquitetura

```mermaid
flowchart LR
    A["IBM Telco CSV (7.043 clientes)"] --> B["DuckDB SQL (Limpeza + Feature Mart)"]
    B --> C["Split Estratificado 60/20/20"]
    C --> D["Baseline: Regressão Logística"]
    C --> E["Challenger: LightGBM Calibrado (CV=5)"]
    E --> F["SHAP TreeExplainer"]
    D & E --> G["Motor de Lucro Esperado"]
    F & G --> H["Simulador Interativo (Streamlit)"]
```

---

## 3. Resultados (Conjunto de Teste Held-Out)

Avaliação no conjunto de teste held-out (`N = 1.409` clientes de `7.043` totais; split estratificado `60/20/20`: `4.225` treino / `1.409` validação / `1.409` teste; taxa de churn `26.54%`), sob as premissas econômicas padrão ($H = 12$ meses, $m = 70\%$, $\gamma = 35\%$, $\alpha = 50\%$, $d = 20\%$ por $k = 3$ meses, $C_{\text{contato}} = \$5.00$):

| Métrica | Logistic Regression (Baseline) | Calibrated LightGBM (CV=5) |
| :--- | :---: | :---: |
| **ROC-AUC** | `0.8457` | `0.8370` |
| **PR-AUC** | `0.6548` | `0.6339` |
| **Brier Score** | `0.1360` | `0.1390` |
| **Log Loss** | `0.4156` | `0.4267` |
| **Lucro Naive (`p >= 0.50`)** | `$37,719.76` (ROI `524.25%` \| 299 acionados) | `$31,770.80` (ROI `540.49%` \| 249 acionados) |
| **Lucro Threshold Uniforme (Validação)** | `$54,914.08` (`th = 0.07` \| ROI `247.31%` \| 939 acionados) | `$54,521.10` (`th = 0.11` \| ROI `249.11%` \| 914 acionados) |
| **Lucro Política $\mathbb{E}[\Pi_i] > 0$** | **`$54,954.53`** | **`$54,641.28`** |
| **Ganho vs. Naive (`0.50`)** | **`+$17,234.77` (`+45.69%`)** | **`+$22,870.48` (`+71.99%`)** |
| **ROI % (Política $\mathbb{E}[\Pi_i] > 0$)** | **`290.24%`** (790 acionados \| custo `$18,934.43`) | **`260.92%`** (858 acionados \| custo `$20,942.15`) |

> **Leitura de negócio:** Aplicar o corte padrão `0.50` deixa mais de **`$17k–$22k`** de lucro líquido na mesa apenas na amostra de teste (`20%` da base). Além disso, em comparação ao melhor threshold uniforme ajustado em validação, a política individualizada $\mathbb{E}[\Pi_i] > 0$ entrega **maior lucro total com menos contatos e maior ROI** (ex.: na Regressão Logística, `790` vs. `939` clientes acionados, elevando o ROI de `247.31%` para `290.24%`), pois pondera simultaneamente probabilidade calibrada e ticket mensal ($M_i$).

---

## 4. Decisões Técnicas & Trade-offs
- **DuckDB SQL como camada de features (`sql/`):** trata problemas reais de dados (como os 11 registros com `tenure = 0` e `TotalCharges` em branco) e cria métricas analíticas auditáveis em SQL puro.
- **Zero Data Leakage:** split estratificado `60/20/20` feito antes de qualquer `StandardScaler`, `OneHotEncoder`, calibração ou otimização de threshold (o threshold uniforme é ajustado exclusivamente na validação).
- **Calibração de probabilidades (Platt / Sigmoid):** otimizar lucro esperado exige probabilidades bem calibradas (menor Brier Score), não apenas bom ranqueamento.
- **Explicabilidade individual (SHAP):** cada cliente na fila de CRM acompanha seus Top 5 drivers de risco/proteção para orientar a abordagem comercial.

---

## 5. Como Rodar Localmente

### Windows (PowerShell)
```powershell
.\tasks.ps1 setup
.\tasks.ps1 data
.\tasks.ps1 train
.\tasks.ps1 test
.\tasks.ps1 app
```

### Linux / macOS
```bash
make setup
make data
make train
make test
make app
```

---

## 6. Limitações & Próximos Passos
- Os parâmetros econômicos ($\gamma$, $\alpha$) são premissas simuláveis; em produção seriam estimados via **teste A/B / Uplift Modeling** (próximo passo natural do portfólio).
- O dataset IBM Telco é um corte transversal sem carimbo de data; em bases reais longitudinais, o split deve ser **temporal (out-of-time)**.
