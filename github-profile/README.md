# Olá, eu sou Andrew Gama (`GamaA185`) 👋 — Data Science & ML Engineering

Cientista de Dados e Engenheiro de ML focado em **decisões orientadas a impacto econômico, inferência estatística rigorosa, sistemas de IA avaliáveis e engenharia de dados analítica**.

Construo sistemas ponta a ponta — da modelagem em **SQL / DuckDB / Polars** à inferência calibrada (**LightGBM, Scikit-Learn, Conformal Prediction, Experimentação A/B, Hybrid RAG**) até produtos interativos em **Streamlit & FastAPI**, empacotados com **`uv`, Pytest, Ruff, Docker e GitHub Actions**.

[![Portfólio Interativo](https://img.shields.io/badge/Portfólio%20Interativo-GitHub%20Pages-0ea5e9?style=flat-square&logo=githubpages&logoColor=white)](https://gamaa185.github.io/ds-portfolio/)
[![GitHub](https://img.shields.io/badge/GitHub-GamaA185-181717?style=flat-square&logo=github)](https://github.com/GamaA185)

> 🌐 **Demo Interativa Ao Vivo:** [**https://gamaa185.github.io/ds-portfolio/**](https://gamaa185.github.io/ds-portfolio/) — simulador de churn orientado a lucro, nowcast IPCA, calculadora A/B + CUPED, benchmark Hybrid RAG e Medallion Lakehouse rodando direto no navegador.

---

## 🚀 Portfólio em Destaque — Data Science, ML & Engenharia Analítica

Todos os projetos abaixo rodam sobre **dados públicos reais ou simulações Monte Carlo determinísticas**, com **prevenção auditada de *data leakage***, suíte automatizada de testes (`pytest` + `Streamlit AppTest`) e foco direto em decisão de negócio.

| # | Projeto | Domínio & Stack Principal | Resultado Real Verificado |
| :---: | :--- | :--- | :--- |
| **01** | [**Profit-Driven Churn**](https://github.com/GamaA185/ds-portfolio/tree/main/01-profit-driven-churn) | **ML Tabular & Decisão Econômica**<br/>`DuckDB` · `LightGBM` · `Calibração` · `SHAP` · `Streamlit` | **IBM Telco (`N = 7.043`, teste held-out `1.409`):** política individualizada $\mathbb{E}[\Pi_i] > 0$ atinge **`$54,954.53`** de lucro líquido na Regressão Logística (`ROC-AUC 0.8457`, `Brier 0.1360`, **`+$17,234.77` / `+45.69%`** vs. corte ingênuo `0.50`, `ROI 290.24%`) e **`$54,641.28`** no LightGBM Calibrado (**`+$22,870.48` / `+71.99%`** vs. `0.50`). |
| **02** | [**Brazil Macro Nowcast**](https://github.com/GamaA185/ds-portfolio/tree/main/02-brazil-macro-nowcast) | **Séries Temporais & Econometria**<br/>`BCB SGS API` · `DuckDB SQL` · `Ridge / LightGBM` · `Conformal` | **5 séries oficiais do Banco Central (`2010–2026`, 203 meses)** e backtest *walk-forward* estrito de 36 meses (`zero look-ahead`): campeão Sazonal `t-12` (`MAE 0.2192 p.p.`, `DirAcc 77.78%`) vs. `RidgeCV` (`MAE 0.2253 p.p.`, bandas conformais 80% `45%` mais estreitas: `0.69 p.p.`) e `Persistência t-1` (`MAE 0.3189 p.p.`); nowcast `2026-12` em **`0.33%`** (IC 80% `[-0.15%, 0.81%]`). |
| **03** | [**A/B Testing Lab**](https://github.com/GamaA185/ds-portfolio/tree/main/03-ab-testing-lab) | **Estatística & Experimentação Online**<br/>`Frequentista` · `Bayesiano` · `CUPED` · `O'Brien-Fleming` · `SRM` | **Validação Monte Carlo determinística (`20.000` simulações):** Erro Tipo I A/A controlado em **`4.775%`** ($\alpha=5\%$), Poder Empírico **`80.345%`**, inflação de *peeking* ingênuo (`K=5`) de **`13.745%` reduzida para `4.900%`** com fronteiras O'Brien-Fleming, e redução de variância **CUPED de `48.98%`** ($\rho=0.70$, amostra efetiva **`1.96×`**). |
| **04** | [**Hybrid RAG & Eval Engine**](https://github.com/GamaA185/ds-portfolio/tree/main/04-rag-eval-engine) | **NLP, LLMs & Avaliação de RAG**<br/>`BM25 + LSA 128d + RRF` · `Reranker` · `FastAPI` · `DuckDB` · `Streamlit` | **120 papers reais do arXiv (`389` chunks, embedder `lsa-tfidf-svd128`, suíte golden `48` queries: `36` respondíveis + `12` OOD):** `hybrid_rrf_rerank` recupera ruído do LSA e eleva `Recall@1` de `0.7778` (`hybrid_rrf`) / `0.6944` (`dense_only`) para **`0.9444`** (`Recall@5 1.0000`, `MRR@10 0.9722`, `NDCG@5 0.9795`, `cites_gold_doc_rate 1.0000`, `Abstention Acc. 1.0000`, `43.16 ms`); `bm25_only` atinge `1.0000` (`0.21 ms`) por derivação lexical das queries e síntese extrativa garante `Faithfulness / Citation Precision = 1.0000` (verificador testado contra alucinações injetadas). |
| **05** | [**Local Medallion Lakehouse**](https://github.com/GamaA185/ds-portfolio/tree/main/05-local-lakehouse) | **Engenharia de Dados & Analytics**<br/>`DuckDB` · `Polars` · `Parquet` · `Data Quality YAML` · `Docker` | **NYC TLC Yellow Taxi Jan/2024 (`2.964.624` corridas + `265` zonas, ingestão idempotente SHA-256):** conservação exata `Bronze = 2.834.952 Silver válidas (95.63%) + 129.672 Quarentena (4.37%)` (`diff = 0`), contrato YAML **`PASS` (`31/31` regras)**, receita Gold **`$76,385,224.37`** (`31` dias, `24.823` corredores) e benchmark sobre `2.834.952` linhas: **Polars LazyFrame `398.90 ms` (`7.11M rows/s`) vs. DuckDB SQL `1,303.38 ms` (`2.18M rows/s`, Polars `3.27×` mais rápido)**. |

> 🛠️ **Fábrica de Projetos:** Todos os repositórios seguem o padrão de engenharia do meu template open-source [**`ds-project-template`**](https://github.com/GamaA185/ds-portfolio/tree/main/ds-project-template) (`uv`, `src/` layout, `ruff`, `pytest`, `Streamlit AppTest`, `Dockerfile` e CI no GitHub Actions).

---

## 🧠 Princípios de Engenharia que Aplico em Todo Projeto

- **Métrica de negócio acima de métrica de vaidade:** probabilidades calibradas servem para maximizar retorno esperado ($\mathbb{E}[\Pi]$) ou controlar risco sob incerteza, não apenas subir `AUC` em slide.
- **Honestidade empírica & prevenção de *leakage*:** splits temporais *walk-forward*, janelas SQL estritamente retroativas (`ROWS BETWEEN N PRECEDING AND 1 PRECEDING`) e baselines fortes comparados sem favorecimento.
- **Avaliação automatizada & contratos de qualidade:** suítes *golden* de IR/RAG (com teste explícito de abstenção contra alucinação), contratos declarativos de dados (conservação `Bronze = Silver + Quarentena`) e simulações Monte Carlo.
- **Reprodutibilidade de ponta a ponta:** ambientes determinísticos via `uv.lock`, testes automatizados incluindo renderização headless da UI (`AppTest`) e pipelines prontos para CI/CD.

---

## 🛠️ Stack Técnica

- **Linguagens & Dados:** `Python 3.11+` · `SQL` · `DuckDB` · `Polars` · `Pandas` · `PyArrow / Parquet`
- **Machine Learning & Estatística:** `Scikit-Learn` · `LightGBM` · `SHAP` · `Conformal Prediction` · `Inferência Causal & Experimentação A/B (CUPED, Sequential, Bayes)`
- **AI Engineering & Produtos de Dados:** `Hybrid Search (BM25 + Dense + RRF)` · `RAG Evaluation` · `FastAPI` · `Streamlit` · `Plotly` · `Pydantic`
- **Engenharia & MLOps:** `uv` · `Pytest` · `Ruff` · `Docker` · `GitHub Actions` · `Medallion Lakehouse & Data Contracts`

---

## 📫 Contato

- **Portfólio Interativo Ao Vivo:** [gamaa185.github.io/ds-portfolio](https://gamaa185.github.io/ds-portfolio/)
- **Repositórios:** [github.com/GamaA185](https://github.com/GamaA185) · [GamaA185/ds-portfolio](https://github.com/GamaA185/ds-portfolio)
