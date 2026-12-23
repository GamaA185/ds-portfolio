# RAG Eval Engine — Busca Híbrida & RAG com Citações Verificáveis

Motor de busca híbrida (BM25 + denso + RRF + reranker multi-sinal) sobre **120 papers reais do arXiv**, com síntese extrativa ancorada, **citações exatas `[arxiv_id#cN]`**, **portão de abstenção**, **verificador de fidelidade** e uma **suite de eval automatizada** que compara 4 pipelines nas mesmas queries. Roda 100% local, sem API key.

## Arquitetura

```mermaid
flowchart LR
    A[arXiv Atom API<br/>cs.LG, cs.CL, stat.ML] --> B[corpus.py<br/>parse + chunker sentence-aware]
    B --> C[(DuckDB<br/>documents + chunks)]
    C --> D[BM25Retriever<br/>k1=1.5 b=0.75]
    C --> E[DenseRetriever<br/>LSA 128d, cosseno]
    D --> F[HybridRRFRetriever<br/>k=60]
    E --> F
    F --> G[CrossSignalReranker<br/>top-20 + MMR]
    D & E & F & G --> H[Portão de abstenção<br/>cobertura lexical >= 0.5]
    H --> I[Sintetizador extrativo<br/>citações exatas]
    I --> J[verify_faithfulness]
    J --> K[eval_suite.py<br/>golden 48 queries]
    K --> L[eval_report.json<br/>per_query_eval.parquet]
    I --> M[FastAPI /query]
    L --> N[Streamlit 4 abas]
```

## Corpus e embedder

- **Corpus**: 120 papers (resumos) obtidos em 2026-12-23 da API Atom oficial do arXiv (`cat:cs.LG OR cat:cs.CL OR cat:stat.ML`, mais recentes primeiro) → **389 chunks** (≈600 caracteres, sobreposição de até 150 caracteres por sentenças inteiras; `chunk_id = <arxiv_id>#c<n>` com `char_start`/`char_end`/`token_count`). Os dados brutos ficam em `data/raw/arxiv_papers.jsonl` (não versionado; recriável com `rag-ingest`).
- **Embedder denso (registrado em `eval_report.json`)**: `lsa-tfidf-svd128` — `TfidfVectorizer(sublinear_tf, 1-2 gramas)` + `TruncatedSVD(128)`, vetores L2-normalizados. Escolhido por ser livre de download de pesos e determinístico. É uma interface plugável (`DenseEmbedder` Protocol): `RAG_EMBEDDER=fastembed` usa `FastEmbedEmbedder` (BAAI/bge-small-en-v1.5; extra opcional `uv sync --extra neural`).
- **Índice**: DuckDB `data/processed/rag_index.duckdb`, criado por `sql/01_schema.sql`, `sql/02_load.sql`; resumo analítico em `sql/03_corpus_summary.sql`.

## Pipelines comparados

| Pipeline | Descrição |
|---|---|
| `bm25_only` | Okapi BM25 sobre título + chunk |
| `dense_only` | Cosseno LSA |
| `hybrid_rrf` | RRF (`score = Σ 1/(60 + rank)`) de BM25 + denso |
| `hybrid_rrf_rerank` | top-20 do RRF re-pontuados por 0,45·cosseno + 0,35·cobertura de termos + 0,20·alinhamento com o título, seleção final por MMR (λ=0,85) |

## Golden benchmark

`data/processed/golden_eval.json`: **48 queries** — 36 respondíveis, geradas deterministicamente a partir de termos reais de chunks de 36 papers (termos fora do título, sem `chunk_id` na query; três estilos: `rare` — 4 termos de maior TF-IDF; `ambiguous` — 3 termos de frequência média; `ambiguous_short` — 2 termos) e 12 fora do domínio (culinária, esporte, viagens…) para testar abstenção. Relevância em nível de **documento** (ranking de chunks deduplicado por paper; só o paper-fonte é relevante, o que penaliza consultas ambíguas).

## Resultados reais (`artifacts/eval_report.json`)

Gerado em 2026-12-23 · embedder `lsa-tfidf-svd128` · 120 papers / 389 chunks · 36 respondíveis + 12 não respondíveis.

| Pipeline | Recall@1 | Recall@5 | MRR@10 | NDCG@5 | Latência retrieval (ms) | Faithfulness | Citation precision | Abstention acc. |
|---|---|---|---|---|---|---|---|---|
| `bm25_only` | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.21 | 1.0000 | 1.0000 | 1.0000 |
| `dense_only` | 0.6944 | 0.9167 | 0.7748 | 0.8071 | 21.01 | 1.0000 | 1.0000 | 0.9792 |
| `hybrid_rrf` | 0.7778 | 1.0000 | 0.8588 | 0.8942 | 18.31 | 1.0000 | 1.0000 | 1.0000 |
| `hybrid_rrf_rerank` | 0.9444 | 1.0000 | 0.9722 | 0.9795 | 43.16 | 1.0000 | 1.0000 | 1.0000 |

Taxa em que a resposta cita o paper-fonte (`cites_gold_doc_rate`): BM25 1.0000 · denso 0.7429 · RRF 0.8611 · rerank 1.0000.

### Leitura honesta dos resultados

- **BM25 satura o benchmark** porque as queries são derivadas lexicalmente do corpus (termos reais dos chunks). O benchmark mede bem *quanto o denso LSA e a fusão degradam/ajudam*, mas **não** mede paráfrases semânticas; para isso seria necessário um conjunto anotado por humanos ou gerado por LLM.
- O **RRF puro ficou abaixo do BM25** no Recall@1: o LSA introduz ruído nas queries ambíguas. O **reranker recupera** a maior parte da diferença (MRR 0.86 → 0.97) ao reintroduzir cobertura lexical e título.
- **Faithfulness / citation precision = 1.0 são esperadas e quase tautológicas**: o sintetizador é extrativo (cada frase é copiada de um chunk citado). O verificador é validado nos testes com alucinações injetadas, que ele sinaliza (faithfulness 0.5). O sinal informativo aqui é `cites_gold_doc_rate` e a abstenção.
- **Abstenção** usa a cobertura lexical (≥ 0,5 dos termos da consulta no melhor chunk); `dense_only` teve 1 falsa abstenção em 36 respondíveis.
- Latências medidas em CPU local (Windows), média de 48 queries após warm-up; o reranker custa ≈2× o RRF.

## Trade-offs

| Decisão | Ganho | Custo |
|---|---|---|
| LSA em vez de embeddings neurais | Zero download, reprodutível, CI hermética | Semântica limitada; `FastEmbedEmbedder` disponível como upgrade |
| Síntese extrativa | Sem alucinação, determinística, sem API key | Respostas menos fluentes; `LLMSynthesizer` opcional (`OPENAI_API_KEY`) |
| Abstenção lexical | Independente de pipeline, barata | Pode falhar em consultas puramente paráfrases |
| Corpus só com resumos | Leve e legal (API oficial) | Sem texto completo dos papers |

## Como executar

**Windows (PowerShell)**

```powershell
uv sync --python 3.11
uv run rag-ingest        # baixa 120 papers do arXiv e cria o índice DuckDB
uv run rag-eval          # gera artifacts/eval_report.json e per_query_eval.parquet
.\tasks.ps1 test         # ou: uv run pytest -v
uv run uvicorn rag_eval_engine.api:app --reload
uv run streamlit run app/streamlit_app.py
```

**Linux / macOS**

```bash
make setup ingest eval test
make api   # FastAPI em http://127.0.0.1:8000/docs
make app   # Streamlit
```

**Docker**: `docker build -t rag-eval-engine . ; docker run -p 8000:8000 rag-eval-engine` (ingere e avalia durante o build).

**API**

```bash
curl -X POST localhost:8000/query -H "content-type: application/json" \
  -d '{"query":"Which paper discusses retrieval augmented generation?","strategy":"hybrid_rrf_rerank","top_k":5}'
curl localhost:8000/eval/summary
```

`POST /query` aceita `strategy` ∈ `bm25 | dense | hybrid_rrf | hybrid_rrf_rerank` e devolve resposta, citações, abstenção, métricas de fidelidade e chunks.

## Estrutura

```
src/rag_eval_engine/  corpus, embeddings, retrieval, synthesis, eval_suite, api
sql/                  schema, carga e resumo analítico
app/streamlit_app.py  UI com 4 abas
tests/                métricas exatas, fidelidade/abstenção, API, app headless (fixtures herméticas)
```
