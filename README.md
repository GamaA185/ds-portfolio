# 📊 DS Portfolio — Data Science, ML Engineering, RAG Eval & Medallion Lakehouse

[![Live Demo — GitHub Pages](https://img.shields.io/badge/Live%20Demo-GitHub%20Pages-0ea5e9?style=flat-square&logo=githubpages&logoColor=white)](https://gamaa185.github.io/ds-portfolio/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![CI](https://github.com/GamaA185/ds-portfolio/actions/workflows/ci.yml/badge.svg)](https://github.com/GamaA185/ds-portfolio/actions/workflows/ci.yml)
[![DuckDB](https://img.shields.io/badge/DuckDB-SQL%20OLAP-FFF000?style=flat-square&logo=duckdb&logoColor=black)](https://duckdb.org/)
[![Polars](https://img.shields.io/badge/Polars-LazyFrame-CD792C?style=flat-square&logo=polars&logoColor=white)](https://pola.rs/)
[![LightGBM](https://img.shields.io/badge/LightGBM-GBDT-02569B?style=flat-square)](https://lightgbm.readthedocs.io/)
[![Streamlit](https://img.shields.io/badge/Streamlit-Apps-FF4B4B?style=flat-square&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![FastAPI](https://img.shields.io/badge/FastAPI-REST%20API-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

> 🌐 **Portfólio Interativo Ao Vivo (GitHub Pages):** [**https://gamaa185.github.io/ds-portfolio/**](https://gamaa185.github.io/ds-portfolio/) — explore os 5 projetos no navegador com simulador econômico de churn sobre os 1.409 clientes held-out, walk-forward IPCA + bandas conformais, calculadora A/B + SRM + CUPED, benchmark Hybrid RAG sobre papers do arXiv e Lakehouse NYC Taxi (2,96M linhas).

Monorepositório ponta a ponta de **Data Science, ML Engineering, Avaliação de RAG e Engenharia de Dados Analítica** (**Combo A**) mantido por **Andrew Gama (`GamaA185`)**. Todos os projetos operam sobre **dados públicos reais ou simulações Monte Carlo determinísticas**, com **prevenção auditada de *data leakage***, contratos declarativos de qualidade, suíte automatizada de testes (`pytest` + `Streamlit AppTest` + `FastAPI TestClient`) e integração contínua via GitHub Actions.

---

## 🚀 Projetos & Componentes do Monorepositório

| # | Módulo | Página Interativa | Domínio & Stack Principal | Resultado Real Verificado |
| :---: | :--- | :--- | :--- | :--- |
| **01** | [**`01-profit-driven-churn/`**](01-profit-driven-churn/) | [**Abrir estudo ↗**](https://gamaa185.github.io/ds-portfolio/churn/) | **ML Tabular & Decisão Econômica**<br/>`DuckDB` · `LightGBM` · `Calibração` · `SHAP` · `Streamlit` | **IBM Telco (`N = 7.043`, teste held-out `1.409`):** política individualizada $\mathbb{E}[\Pi_i] > 0$ atinge **`$54,954.53`** de lucro líquido na Regressão Logística (`ROC-AUC 0.8457`, `Brier 0.1360`, **`+$17,234.77` / `+45.69%`** vs. corte ingênuo `0.50`, `ROI 290.24%`) e **`$54,641.28`** no LightGBM Calibrado (`ROC-AUC 0.8370`, **`+$22,870.48` / `+71.99%`** vs. `0.50`). |
| **02** | [**`02-brazil-macro-nowcast/`**](02-brazil-macro-nowcast/) | [**Abrir estudo ↗**](https://gamaa185.github.io/ds-portfolio/macro/) | **Séries Temporais & Econometria**<br/>`BCB SGS API` · `DuckDB SQL` · `Ridge / LightGBM` · `Conformal` | **5 séries oficiais do Banco Central (`2010–2026`, 203 meses)** e backtest *walk-forward* estrito de 36 meses (`zero look-ahead`): campeão Sazonal `t-12` (`MAE 0.2192 p.p.`, `DirAcc 77.78%`) vs. `RidgeCV` (`MAE 0.2253 p.p.`, bandas conformais 80% `45%` mais estreitas: `0.69 p.p.`), `LightGBM` (`MAE 0.2531 p.p.`) e `Persistência t-1` (`MAE 0.3189 p.p.`); nowcast `2026-12` em **`0.33%`** (IC 80% `[-0.15%, 0.81%]`). |
| **03** | [**`03-ab-testing-lab/`**](03-ab-testing-lab/) | [**Abrir estudo ↗**](https://gamaa185.github.io/ds-portfolio/ab-testing/) | **Estatística & Experimentação Online**<br/>`Frequentista` · `Bayesiano` · `CUPED` · `O'Brien-Fleming` · `SRM` | **Validação Monte Carlo determinística (`20.000` simulações):** Erro Tipo I A/A controlado em **`4.775%`** ($\alpha=5\%$), Poder Empírico **`80.345%`**, inflação de *peeking* ingênuo (`K=5`) de **`13.745%` reduzida para `4.900%`** com fronteiras O'Brien-Fleming, e redução de variância **CUPED de `48.98%`** ($\rho=0.70$, amostra efetiva **`1.96×`**). |
| **04** | [**`04-rag-eval-engine/`**](04-rag-eval-engine/) | [**Abrir estudo ↗**](https://gamaa185.github.io/ds-portfolio/rag-eval/) | **NLP, LLMs & Avaliação de RAG**<br/>`BM25 + LSA 128d + RRF` · `Reranker` · `FastAPI` · `DuckDB` · `Streamlit` | **120 papers reais do arXiv (`389` chunks, embedder `lsa-tfidf-svd128`, suíte golden `48` queries: `36` respondíveis + `12` OOD):** `hybrid_rrf_rerank` recupera ruído do LSA e eleva `Recall@1` de `0.7778` (`hybrid_rrf`) / `0.6944` (`dense_only`) para **`0.9444`** (`Recall@5 1.0000`, `MRR@10 0.9722`, `NDCG@5 0.9795`, `cites_gold_doc_rate 1.0000`, `Abstention Acc. 1.0000`, `43.16 ms`); `bm25_only` atinge `1.0000` (`0.21 ms`) por derivação lexical das queries e síntese extrativa garante `Faithfulness / Citation Precision = 1.0000`. |
| **05** | [**`05-local-lakehouse/`**](05-local-lakehouse/) | [**Abrir estudo ↗**](https://gamaa185.github.io/ds-portfolio/lakehouse/) | **Engenharia de Dados & Analytics**<br/>`DuckDB` · `Polars` · `Parquet` · `Data Quality YAML` · `Docker` | **NYC TLC Yellow Taxi Jan/2024 (`2.964.624` corridas + `265` zonas, ingestão idempotente SHA-256):** conservação exata `Bronze = 2.834.952 Silver válidas (95.63%) + 129.672 Quarentena (4.37%)` (`diff = 0`), contrato YAML **`PASS` (`31/31` regras)**, receita Gold **`$76,385,224.37`** (`31` dias, `24.823` corredores) e benchmark em `2.834.952` linhas: **Polars LazyFrame `398.90 ms` (`7.11M rows/s`) vs. DuckDB SQL `1,303.38 ms` (`2.18M rows/s`, Polars `3.27×` mais rápido)**. |
| **APP** | [**`docs/apps/orbitais/`**](docs/apps/orbitais/) | [**Abrir app ↗**](https://gamaa185.github.io/ds-portfolio/apps/orbitais/) | **Química Quântica & Simulação 3D**<br/>`WebGL 2` · `GLSL` · `JavaScript` | Orbitais do hidrogênio pela solução exata de Schrödinger: `55` orbitais (`n = 1–5`), com raio médio, nós radiais e probabilidade das superfícies conferidos por testes em Node. |
| **TPL** | [**`ds-project-template/`**](ds-project-template/) | — | **Fábrica de Projetos Open-Source**<br/>`uv` · `src/` layout · `ruff` · `pytest` · `Dockerfile` · `CI` | Gerador CLI (`scripts/new_project.py`) que instancia projetos padronizados com automação cross-platform (`tasks.ps1` / `Makefile`), CI e testes prontos em segundos. |
| **DOC** | [**`ROADMAP.md`**](ROADMAP.md) & [**`github-profile/`**](github-profile/) | [**Hub Editorial ↗**](https://gamaa185.github.io/ds-portfolio/) | **Documentação & Vitrine de Perfil**<br/>`Roadmap` · `Profile README` · `Publish Guide` | Cronograma completo do Combo A, resumo executivo de métricas verificadas e guia prático de publicação para GitHub, Streamlit Cloud e Hugging Face Spaces. |

---

## 🏗️ Arquitetura do Portfólio

```mermaid
flowchart TD
    TPL["ds-project-template/<br/>uv · src/ · ruff · pytest · Docker · CI"]

    subgraph CORE["5 Projetos Âncora (Combo A)"]
        P1["01-profit-driven-churn/<br/>IBM Telco · DuckDB · LightGBM · SHAP"]
        P2["02-brazil-macro-nowcast/<br/>BCB SGS · Walk-Forward · Conformal"]
        P3["03-ab-testing-lab/<br/>Monte Carlo · Bayes · CUPED · Sequential"]
        P4["04-rag-eval-engine/<br/>arXiv · BM25 + LSA + RRF · FastAPI"]
        P5["05-local-lakehouse/<br/>NYC Taxi 2.96M · Medallion · Polars vs DuckDB"]
    end

    subgraph QUALITY["Qualidade, CI & Vitrine"]
        CI[".github/workflows/ci.yml<br/>Matrix 6 projetos: ruff + pytest + AppTest"]
        DOCS["ROADMAP.md & github-profile/<br/>Métricas auditadas & Guia de Publicação"]
    end

    TPL --> P1 & P2 & P3 & P4 & P5
    P1 & P2 & P3 & P4 & P5 --> CI
    P1 & P2 & P3 & P4 & P5 --> DOCS
```

---

## ⚡ Quickstart — Como Executar Qualquer Projeto

Pré-requisitos: **Python 3.11+** e [**`uv`**](https://docs.astral.sh/uv/).

### Windows (PowerShell)

```powershell
git clone https://github.com/GamaA185/ds-portfolio.git
cd ds-portfolio\01-profit-driven-churn   # ou qualquer outro projeto do monorepo

uv sync --python 3.11
uv run ruff check .
uv run pytest -v

# Opcional: executar o pipeline completo e abrir o app interativo
.\tasks.ps1 run
.\tasks.ps1 app
```

### Linux / macOS (Bash)

```bash
git clone https://github.com/GamaA185/ds-portfolio.git
cd ds-portfolio/01-profit-driven-churn   # ou qualquer outro projeto do monorepo

uv sync --python 3.11
uv run ruff check .
uv run pytest -v

# Opcional: executar o pipeline completo e abrir o app interativo
make run
make app
```

> 💡 Cada subdiretório possui seu próprio `README.md`, `pyproject.toml`, `uv.lock`, `Dockerfile` e instruções detalhadas de ingestão de dados, treino/avaliação e execução da interface Streamlit/FastAPI.

---

## 🧠 Princípios de Engenharia

- **Métrica de negócio acima de métrica de vaidade:** probabilidades calibradas para maximizar lucro esperado ($\mathbb{E}[\Pi]$) e controlar risco sob incerteza.
- **Honestidade empírica & prevenção de *leakage*:** backtests *walk-forward* estritos, janelas retroativas e baselines fortes comparados sem favorecimento.
- **Avaliação automatizada & contratos de dados:** suítes *golden* com teste explícito de abstenção contra alucinação, conservação exata `Bronze = Silver + Quarentena` e validação Monte Carlo.
- **Reprodutibilidade & CI hermético:** ambientes travados via `uv.lock` e matriz GitHub Actions validando lint, formatação e testes nos 6 módulos a cada commit.

---

## 📄 Licença

Este projeto é distribuído sob a licença **MIT** — consulte o arquivo [LICENSE](LICENSE) para mais detalhes.
