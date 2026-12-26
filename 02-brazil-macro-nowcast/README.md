# Monitor Macroeconômico Brasileiro com Nowcasting do IPCA

> **Por que este projeto foge da previsão de séries temporais ingênua?** Em macroeconomia, avaliar modelos com split aleatório (ou usar médias/defasagens com informação futura) produz métricas artificialmente otimistas que desabam em produção. Este projeto constrói um pipeline **end-to-end reprodutível** sobre **dados oficiais do Banco Central do Brasil (API SGS)** com engenharia de atributos estritamente retroativa em **DuckDB SQL**, backtest temporal **expanding-window walk-forward** de 36 meses, **intervalos de incerteza conformais** e um painel interativo em **Streamlit**.

---

## 1. Arquitetura do Pipeline

```mermaid
flowchart LR
    A["BCB SGS REST API<br/>433 IPCA | 4390 Selic<br/>3698 USD/BRL | 189 IGP-M | 24363 IBC-Br"] --> B["Ingestão em Chunks &lt;=10a<br/>(data/raw/bcb_sgs_raw.csv)"]
    B --> C["DuckDB SQL Mart<br/>01_clean_series.sql<br/>02_feature_mart.sql<br/>03_macro_summary.sql"]
    C --> D["Feature Mart Retroativo<br/>(zero look-ahead bias)"]
    D --> E["Walk-Forward Expanding Window<br/>(Últimos 36 meses fora da amostra)"]
    E --> F["Comparação Honesta<br/>Persistência t-1 | Sazonal t-12<br/>RidgeCV | LightGBM"]
    F --> G["Intervalos Conformais<br/>(80% e 90% empíricos)"]
    G --> H["Painel Interativo Streamlit<br/>+ Explorador SQL DuckDB"]
```

---

## 2. Cobertura dos Dados Reais (BCB SGS)

- **Fonte:** API pública do Sistema Gerenciador de Séries Temporais do Banco Central do Brasil (`api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados`), consultada em blocos de até 10 anos (`01/01/2010–31/12/2019` e `01/01/2020–31/12/2026`).
- **Séries limpas (`clean_macro_monthly`):** `2010-01-01` até `2026-11-01` (**203 meses**).
- **Feature Mart histórico (`macro_feature_mart`):** `2011-01-01` até `2026-11-01` (**191 meses** após lags de 12 meses) + 1 linha de projeção para **`2026-12-01`**.
- **Janela de Avaliação Walk-Forward:** `2023-12-01` até `2026-11-01` (**36 meses** estritamente fora da amostra, com 12 meses adicionais de *burn-in* fora da amostra para calibração causal dos quantis conformais).

---

## 3. Resultados Reais — Backtest Walk-Forward (36 Meses)

Todos os modelos foram avaliados exatamente nas mesmas 36 datas (`2023-12-01` a `2026-11-01`), retreinando a cada mês exclusivamente com observações estritamente anteriores (`train_end_date < ref_date`):

| Modelo | MAE (p.p.) | RMSE (p.p.) | Acurácia Direcional | Cobertura Conformal 80% | Cobertura Conformal 90% | Largura Média 80% (p.p.) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Baseline: Sazonal (IPCA t-12)** *(Campeão)* | **0.2192** | **0.2643** | **77.78%** | 97.22% | 100.00% | 1.2606 |
| **RidgeCV (StandardScaler + L2)** | 0.2253 | 0.2965 | 69.44% | **75.00%** | **83.33%** | **0.6933** |
| **LightGBM Regressor** | 0.2531 | 0.3215 | 58.33% | 75.00% | 86.11% | 0.8302 |
| **Baseline: Persistência (IPCA t-1)** | 0.3189 | 0.4213 | 2.78% | 72.22% | 88.89% | 0.8039 |

### Nowcast Mais Recente (`artifacts/latest_forecast.json`)
- **Mês-alvo:** `2026-12-01` (último IPCA realizado: `0.36%` em `2026-11-01`)
- **Modelo Campeão (menor MAE walk-forward):** `Baseline: Sazonal (IPCA t-12)`
- **Previsão Pontual:** **`0.33%`** (`-0.03 p.p.` vs. mês anterior)
- **Intervalo Conformal 80%:** **`[-0.15%, 0.81%]`** (`±0.48 p.p.`)
- **Intervalo Conformal 90%:** **`[-0.42%, 1.08%]`** (`±0.75 p.p.`)

---

## 4. Decisões Técnicas, Honestidade Empírica & Trade-offs

- **Baselines fortes são difíceis de bater em macro mensal:** Com apenas ~190 observações mensais e forte sazonalidade administrada/alimentícia no IPCA brasileiro, o **baseline sazonal (`t-12`)** superou marginalmente o `RidgeCV` em MAE (`0.2192` vs `0.2253 p.p.`), enquanto o **RidgeCV** superou o **LightGBM** (`0.2253` vs `0.2531 p.p.`) e produziu bandas conformais muito mais estreitas e próximas da cobertura nominal (`0.69 p.p.` de largura média para 75% de cobertura empírica, contra `1.26 p.p.` do sazonal). Reportar esse resultado com transparência evita *overfitting* e reforça a maturidade científica do benchmark.
- **Zero Data Leakage validado por teste automatizado (`tests/test_sql_lags.py`):** Todas as features em `sql/02_feature_mart.sql` usam exclusivamente `LAG(..., k >= 1)` e janelas `ROWS BETWEEN N PRECEDING AND 1 PRECEDING`. Alterar o IPCA e todas as covariáveis no mês $t$ produz **zero alteração** em qualquer feature da linha $t$.
- **Tratamento realista de atraso de divulgação (*ragged edge*):** Séries de atividade como o **IBC-Br (24363)** frequentemente são publicadas com 1–2 meses de atraso em relação ao IPCA. O SQL aplica `LAST_VALUE(... IGNORE NULLS)` estritamente retroativo apenas nas covariáveis secundárias (nunca no target IPCA), preservando a última janela sem vazamento futuro.
- **Incerteza Conformal sem premissa de normalidade:** Os intervalos de 80% e 90% são calibrados com quantis de amostra finita dos resíduos absolutos **estritamente passados** fora da amostra, adaptando-se automaticamente à volatilidade recente.
- **Automação de atualização:** Inclui workflow agendado em `../.github/workflows/weekly_macro_refresh.yml` (cron semanal) demonstrando atualização contínua do nowcast e exportação de artefatos.

---

## 5. Como Rodar Localmente

### Windows (PowerShell)
```powershell
.\tasks.ps1 setup
.\tasks.ps1 data
.\tasks.ps1 train
.\tasks.ps1 lint
.\tasks.ps1 test
.\tasks.ps1 app
```

### Linux / macOS
```bash
make setup
make data
make train
make lint
make test
make app
```

### Docker
Após popular `data/` e `artifacts/` localmente com `uv run macro-data` e `uv run macro-train`, construa e execute o container montando os volumes:

```bash
docker build -t brazil-macro-nowcast .
docker run -p 8501:8501 -v "${PWD}/data:/app/data" -v "${PWD}/artifacts:/app/artifacts" brazil-macro-nowcast
```

---

## 6. Limitações & Próximos Passos
- Incorporar expectativas de mercado (**Boletim Focus / API Olinda BCB**) e dados de alta frequência (preços de combustíveis e energia elétrica) para reduzir o erro de curto prazo do *nowcast* frente ao baseline sazonal.
- Implementar **Conformalized Quantile Regression (CQR)** ou *Weighted Conformal Prediction* com decaimento exponencial para reagir ainda mais rápido a choques de regime inflacionário.
