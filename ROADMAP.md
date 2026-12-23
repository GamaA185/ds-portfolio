# Roadmap de Portfólio GitHub — Combo A (Data Science Generalista)

Este workspace centraliza sua **fábrica de projetos** (`ds-project-template/`) e os **5 projetos âncora** do Combo A, alinhados à sua ordem de prioridade:

1. **Carreira em Data Science** (ML aplicado a negócio, estatística, SQL, explicabilidade)
2. **AI / ML Engineering** (LLMs, RAG com eval, calibração, reprodutibilidade, CI/CD)
3. **Exploração técnica ampla** (séries temporais, econometria, engenharia de dados)
4. **Produtos completos / interfaces web** (Streamlit, FastAPI, apps interativos)

Stack priorizada: **Python (`polars`/`pandas`, `scikit-learn`, `lightgbm`, `shap`) → SQL & `duckdb` → Web/UI (`streamlit`/`fastapi`) → Docker & GitHub Actions**.

---

## Cronograma de 12 Semanas

### Projeto 1 — `01-profit-driven-churn` (Catálogo #1)
**Foco:** ML Tabular, DuckDB SQL, Otimização de Lucro Esperado, Calibração, SHAP, Streamlit.
- **Resultado real verificado:** IBM Telco (7.043 clientes, teste `N = 1.409`) — Regressão Logística ROC-AUC `0.8457` (Brier `0.1360`, lucro política $\mathbb{E}[\Pi]>0$ `$54,954.53` vs. naive `$37,719.76`, `+$17,234.77`, ROI `290.24%`) e LightGBM Calibrado ROC-AUC `0.8370` (lucro `$54,641.28` vs. naive `$31,770.80`, `+$22,870.48`); `7 passed` no `pytest` incl. `AppTest`.
- [x] **Marco 0:** Estrutura, contrato de negócio (`RetentionEconomics`) e validação dos dados reais (IBM Telco Churn)
- [x] **Marco 1:** Pipeline ponta a ponta (DuckDB SQL mart → Baseline Regressão Logística → Métricas)
- [x] **Marco 2:** Challenger LightGBM Calibrado, SHAP explicável, otimização de lucro esperado e testes (`pytest` + `AppTest`)
- [ ] **Marco 3:** Gravar GIF da demo, publicar no Streamlit Community Cloud / HF Spaces e subir no GitHub

### Projeto 2 — `02-brazil-macro-nowcast` (Catálogo #10)
**Foco:** Séries Temporais, APIs públicas brasileiras (BCB SGS / IBGE SIDRA), DuckDB, automação semanal via GitHub Actions.
- **Resultado real verificado:** 5 séries oficiais BCB SGS (`2010–2026`, 203 meses limpos no DuckDB) e backtest walk-forward estrito de 36 meses (`2023-12` a `2026-11`) — Champion `seasonal_lag12` MAE `0.2192` (DirAcc `77.78%`), `ridge` MAE `0.2253`, `lightgbm` MAE `0.2531` vs. `persistence_lag1` MAE `0.3189`, com intervalos conformais causais e nowcast `2026-12` de `0.33%` (IC 80% `[-0.15%, 0.81%]`); `4 passed` no `pytest` incl. `AppTest`.
- [x] **Marco 0:** Definir indicadores alvo (IPCA / IBC-Br) e validar extração via API do BCB/IBGE
- [x] **Marco 1:** Pipeline de coleta + baseline (Naive sazonal / ETS) com validação temporal (walk-forward)
- [x] **Marco 2:** Modelos comparativos (LightGBM / Ridge), intervalos de previsão conformais, painel Streamlit e testes (`pytest` + `AppTest`)
- [ ] **Marco 3:** Relatório/painel publicado na nuvem + deploy no GitHub

### Projeto 3 — `03-ab-testing-lab` (Catálogo #15)
**Foco:** Estatística Aplicada, Experimentação (Frequentista, Bayesiano, CUPED, Sequential Testing, SRM).
- **Resultado real verificado:** Benchmarks Monte Carlo determinísticos (20k simulações) — erro Tipo I A/A `4.775%` ($\alpha=5\%$), poder empírico `80.345%`, inflação de peeking ingênuo (`K=5`) `13.745%` controlada para `4.900%` via fronteiras O'Brien-Fleming e redução de variância CUPED ($\rho=0.70$) de `48.976%` (ESS `1.96x`); `28 passed` no `pytest` incl. `AppTest` sobre o laboratório Streamlit de 4 abas.
- [x] **Marco 0:** Definir casos de uso (conversão binária + receita contínua) e fórmulas estatísticas
- [x] **Marco 1:** Motor estatístico testado com simulações Monte Carlo (taxa de falso positivo controlada)
- [x] **Marco 2:** CUPED (redução de variância), detecção automática de SRM, pacote instalável, simulador Streamlit + README didático e testes (`pytest` + `AppTest`)
- [ ] **Marco 3:** Gravar GIF da demo, publicar no Streamlit Community Cloud / HF Spaces e subir no GitHub

### Projeto 4 — `04-rag-eval-engine` (Catálogo #20)
**Foco:** NLP, LLMs, Busca Híbrida (BM25 + Vetorial + Reranker), Citações Verificáveis, Eval Automatizada.
- **Resultado real verificado:** 120 papers reais do arXiv (`cs.LG`, `cs.CL`, `stat.ML` → `389` chunks no DuckDB, embedder determinístico `lsa-tfidf-svd128` com protocolo plugável `FastEmbed`) avaliados em suíte golden de `48` queries (`36` respondíveis + `12` fora do domínio) — `bm25_only` `Recall@1 = 1.0000` (`0.21 ms`, saturado por derivação lexical das queries), `dense_only` `Recall@1 = 0.6944` / `Recall@5 = 0.9167` / `MRR@10 = 0.7748` / `NDCG@5 = 0.8071` / `Abstention Acc. = 0.9792` (`21.01 ms`), `hybrid_rrf` `Recall@1 = 0.7778` / `Recall@5 = 1.0000` / `MRR@10 = 0.8588` / `NDCG@5 = 0.8942` (`18.31 ms`), e `hybrid_rrf_rerank` recuperando `Recall@1 = 0.9444` / `Recall@5 = 1.0000` / `MRR@10 = 0.9722` / `NDCG@5 = 0.9795` / `cites_gold_doc_rate = 1.0000` / `Abstention Acc. = 1.0000` (`43.16 ms`), com `Faithfulness = 1.0000` e `Citation Precision = 1.0000` no sintetizador extrativo (verificador validado contra alucinações injetadas); FastAPI + Streamlit (4 abas) e `18 passed` no `pytest` incl. `test_api` e `AppTest`.
- [x] **Marco 0:** Escolher corpus aberto (120 papers reais arXiv) e montar conjunto golden de avaliação (`48` queries: `36` in-domain + `12` OOD)
- [x] **Marco 1:** Baseline BM25 + embeddings (`lsa-tfidf-svd128` / `FastEmbed` plugável) + métricas de retrieval (`Recall@1`, `Recall@5`, `MRR@10`, `NDCG@5`)
- [x] **Marco 2:** Busca híbrida RRF + Reranker multi-sinal/MMR, citações verificáveis (`[arxiv_id#cN]`), gate de abstenção, métricas de faithfulness/precisão, API FastAPI + UI Streamlit e testes (`pytest` + `TestClient` + `AppTest`)
- [ ] **Marco 3:** Gravar GIF da demo, publicar no Streamlit Community Cloud / HF Spaces e subir no GitHub

### Projeto 5 — `05-local-lakehouse` (Catálogo #32)
**Foco:** Engenharia de Dados, Analytics Engineering (Medallion Bronze/Silver/Gold + DuckDB + Polars + Data Quality YAML + Lineage DAG + Docker).
- **Resultado real verificado:** NYC TLC Yellow Taxi Jan/2024 (`2.964.624` corridas reais + `265` zonas com ingestão Bronze idempotente via SHA-256) e DAG Medallion de 7 modelos SQL (`49.87 s`) com conservação exata de linhas (`2.964.624 Bronze = 2.834.952 Silver válidas [95.63%] + 129.672 Quarentena [4.37%]`, `diff = 0`; top rejeições: `non_positive_distance` `38.425`, `non_positive_fare` `34.126`, `invalid_trip_duration` `29.393`, `unknown_or_null_zone` `27.710`, `out_of_month_pickup` `18`), contrato declarativo YAML `PASS` (`31/31` regras aprovadas), marts Gold (`31` dias, receita total `$76,385,224.37`, `227` grupos horários, `24.823` corredores) e benchmark analítico em `2.834.952` linhas: Polars LazyFrame `398.90 ms` (`7.106.920 rows/s`) vs. DuckDB SQL `1,303.38 ms` (`2.175.077 rows/s`, Polars `3.27×` mais rápido com paridade exata de `227` grupos); `5 passed` no `pytest` incl. `AppTest`.
- [x] **Marco 0:** Escolher fonte real (NYC TLC Yellow Taxi `2,96M` linhas + Taxi Zones) e desenhar camadas Bronze/Silver/Gold com quarentena explícita
- [x] **Marco 1:** Ingestão idempotente via SHA-256 + DAG topológico de modelos SQL Medallion materializando DuckDB e Parquet ZSTD localmente
- [x] **Marco 2:** Contratos declarativos de qualidade YAML (`31/31 PASS`), linhagem documentada (`lineage.json`), benchmark DuckDB vs. Polars, console Streamlit (4 abas), `Dockerfile`/`docker-compose.yml` e testes (`pytest` + `AppTest`)
- [ ] **Marco 3:** Gravar GIF da demo, publicar no Streamlit Community Cloud / HF Spaces e subir no GitHub

---

## Como Criar o Próximo Projeto em 10 Segundos

A partir da pasta `ds-portfolio/`, execute:

```powershell
python ds-project-template/scripts/new_project.py 06-novo-projeto novo_pacote
```

Isso instancia toda a estrutura padronizada (`uv`, `ruff`, `pytest`, `tasks.ps1`, `Makefile`, CI no GitHub Actions, `Dockerfile` e `README.md` modelo).

---

## Checklist do Perfil GitHub (Vitrine Final)

Os artefatos prontos para publicação da vitrine estão em:
- **README de Perfil (`GamaA185/GamaA185`):** [`github-profile/README.md`](github-profile/README.md)
- **Guia Prático de Publicação PowerShell, Deploy Streamlit/HF & GIFs:** [`github-profile/GITHUB_PUBLISH_GUIDE.md`](github-profile/GITHUB_PUBLISH_GUIDE.md)

- [x] Redigir `README.md` de perfil (`github-profile/README.md`) com métricas reais verificadas dos 5 projetos e guia passo a passo de publicação (`github-profile/GITHUB_PUBLISH_GUIDE.md`)
- [ ] Criar repositório especial `GamaA185/GamaA185` no GitHub e publicar `github-profile/README.md`
- [ ] Fixar (Pin) os 5 repositórios principais no perfil (`profit-driven-churn`, `brazil-macro-nowcast`, `ab-testing-lab`, `rag-eval-engine`, `local-lakehouse`)
- [ ] Adicionar descrição curta, `topics` e imagem de Social Preview em cada repositório
- [ ] Publicar pelo menos 1 post técnico por projeto finalizado (LinkedIn / blog pessoal)
