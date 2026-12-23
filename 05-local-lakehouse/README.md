# 05 — Lakehouse Open-Source Local (Medallion + DuckDB + Polars + Data Quality Contracts)

[![CI](https://img.shields.io/badge/CI-GitHub%20Actions-2088FF?logo=githubactions&logoColor=white)](.github/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![DuckDB](https://img.shields.io/badge/DuckDB-OLAP%20SQL-FFF000?logo=duckdb&logoColor=black)](src/local_lakehouse/dag.py)
[![Polars](https://img.shields.io/badge/Polars-LazyFrame-CD792C)](src/local_lakehouse/benchmark.py)
[![Streamlit](https://img.shields.io/badge/Streamlit-Console%20Interativo-FF4B4B?logo=streamlit&logoColor=white)](app/streamlit_app.py)

Pipeline **Lakehouse Open-Source 100% local** sobre **2,96 milhões de corridas reais** do dataset oficial **NYC TLC Yellow Taxi (Janeiro/2024)** + **NYC Taxi Zone Lookup**, implementando **Arquitetura Medallion (Bronze / Silver / Gold)** declarativa em SQL, **ingestão idempotente via SHA-256**, **quarentena explícita com conservação exata de linhas**, **contratos de qualidade em YAML**, **linhagem DAG**, **micro-benchmark DuckDB vs. Polars** e **Console Interativo em Streamlit**.

---

## Arquitetura Medallion & Linhagem DAG

```mermaid
flowchart LR
    subgraph Raw["Fontes Oficiais NYC TLC"]
        R1["yellow_tripdata_2024-01.parquet\n(2.964.624 linhas)"]
        R2["taxi_zone_lookup.csv\n(265 zonas)"]
    end

    subgraph Bronze["Camada Bronze (Idempotente via SHA-256)"]
        B1["stg_yellow_trips\n(2.964.624 linhas | 12,92 s)"]
        B2["stg_taxi_zones\n(265 linhas | 0,19 s)"]
        M1["_pipeline_runs\n(Auditoria & Checksum)"]
    end

    subgraph Silver["Camada Silver (Conservação Exata + Parquet ZSTD)"]
        S1["int_quarantine_trips\n(129.672 linhas | 4,37%)"]
        S2["int_valid_trips\n(2.834.952 linhas | 95,63%)"]
    end

    subgraph Gold["Camada Gold (Data Marts Analíticos + Parquet ZSTD)"]
        G1["mart_daily_kpis\n(31 dias | Baseline 7d + Z-score)"]
        G2["mart_hourly_demand\n(227 grupos Borough × Hora × FDS)"]
        G3["mart_zone_corridors\n(24.823 corredores Origem-Destino)"]
    end

    subgraph Gov["Governança & Observabilidade"]
        Q["contracts/quality_rules.yaml\n(31/31 PASS)"]
        L["artifacts/lineage.json"]
        BM["Benchmark DuckDB vs. Polars\n(artifacts/lakehouse_metrics.json)"]
        UI["Console Streamlit (4 abas)"]
    end

    R1 --> B1
    R2 --> B2
    R1 -.-> M1
    R2 -.-> M1
    B1 --> S1
    B2 --> S1
    B1 --> S2
    B2 --> S2
    S1 --> S2
    S2 --> G1
    S2 --> G2
    S2 --> G3
    S2 --> Q
    G1 --> Q
    S2 --> BM
    G1 --> UI
    G2 --> UI
    G3 --> UI
    Q --> UI
    L --> UI
    BM --> UI
```

---

## Métricas Reais Verificadas (`yellow_tripdata_2024-01.parquet`)

Todos os números abaixo foram gerados diretamente a partir da execução real do pipeline e salvos em `artifacts/quality_report.json`, `artifacts/lineage.json` e `artifacts/lakehouse_metrics.json`.

### 1. Conservação Exata de Linhas (Bronze = Silver Válidos + Quarentena)

| Camada / Tabela | Linhas | Participação | Tempo de Build (DuckDB) |
| --- | ---: | ---: | ---: |
| **Bronze** `stg_yellow_trips` | **2.964.624** | 100,00% | 12.917,09 ms |
| **Bronze** `stg_taxi_zones` | **265** | — | 186,86 ms |
| **Silver** `int_valid_trips` | **2.834.952** | **95,63%** | 28.053,52 ms |
| **Silver** `int_quarantine_trips` | **129.672** | **4,37%** | 3.799,38 ms |
| **Diferença de Conservação** | **0** | **Exata (`2.834.952 + 129.672 = 2.964.624`)** | — |
| **Gold** `mart_daily_kpis` | **31** | Receita Total: **US$ 76.385.224,37** (2 dias anômalos `\|z\| ≥ 2`) | 217,85 ms |
| **Gold** `mart_hourly_demand` | **227** | Borough × Hora × Dia Útil/FDS | 1.156,25 ms |
| **Gold** `mart_zone_corridors` | **24.823** | Pares Origem → Destino | 2.372,87 ms |

> Tempo total de materialização do DAG Medallion completo (7 modelos + exportação Parquet ZSTD): **49,87 segundos**.

### 2. Diagnóstico de Quarentena (Dados Reais Sujos Capturados)

Em vez de descartar silenciosamente registros inválidos com `WHERE`, o modelo [`models/silver/int_quarantine_trips.sql`](models/silver/int_quarantine_trips.sql) classifica cada registro rejeitado com um `rejection_reason` mutuamente exclusivo e auditável:

| Motivo de Rejeição (`rejection_reason`) | Linhas Rejeitadas | % da Quarentena | % do Bronze |
| --- | ---: | ---: | ---: |
| `non_positive_distance` (`trip_distance <= 0`) | **38.425** | 29,63% | 1,30% |
| `non_positive_fare` (`fare_amount <= 0`) | **34.126** | 26,32% | 1,15% |
| `invalid_trip_duration` (`< 0,5 min` ou `> 360 min`) | **29.393** | 22,67% | 0,99% |
| `unknown_or_null_zone` (LocationID ausente ou `Unknown`/`N/A`) | **27.710** | 21,37% | 0,93% |
| `out_of_month_pickup` (timestamp fora de Janeiro/2024) | **18** | 0,01% | 0,00% |
| **Total Quarentena** | **129.672** | **100,00%** | **4,37%** |

### 3. Contrato de Qualidade de Dados (`contracts/quality_rules.yaml`)

- **Status Geral:** `PASS` (**31 / 31 regras aprovadas**, 0 falhas)
- **Dimensões validadas:**
  - **Completude (21 checks):** zero nulos em todas as colunas críticas de `int_valid_trips` e `mart_daily_kpis`.
  - **Unicidade (2 checks):** `location_id` único em `stg_taxi_zones` (265/265) e `pickup_date` único em `mart_daily_kpis` (31/31).
  - **Validade de Domínio (4 checks):** `fare_amount > 0`, `trip_duration_min BETWEEN 0.5 AND 360.0`, `trip_distance > 0`, `total_amount > 0`.
  - **Integridade Referencial (2 checks):** 100% de `pickup_location_id` e `dropoff_location_id` em `int_valid_trips` mapeados em `stg_taxi_zones`.
  - **Conservação de Linhas (1 check):** `stg_yellow_trips == int_valid_trips + int_quarantine_trips` (`diff = 0`).
  - **Guardrail de Quarentena (1 check):** taxa observada de `4,37%` abaixo do teto de `25,00%`.

### 4. Micro-Benchmark Analítico: DuckDB SQL vs. Polars LazyFrame

Agregação multi-coluna sobre o arquivo Parquet Silver completo (`2.834.952` linhas válidas):  
`GROUP BY (pickup_borough, pickup_hour, is_weekend)` calculando `COUNT(*)`, `SUM(total_amount)`, `AVG(tip_pct)` e `P90(trip_duration_min)` — média de 3 execuções cronometradas com verificação estrita de paridade (`227` grupos idênticos e `2.834.952` corridas somadas):

| Engine | Média (3 runs) | Mín / Máx | Throughput | Paridade de Saída |
| --- | ---: | ---: | ---: | :---: |
| **Polars LazyFrame** (`pl.scan_parquet`) | **398,90 ms** | 275,46 ms / 586,74 ms | **7.106.920 linhas/s** | ✅ Exata (227 grupos) |
| **DuckDB SQL** (`read_parquet`) | **1.303,38 ms** | 326,58 ms / 2.418,84 ms | **2.175.077 linhas/s** | ✅ Exata (227 grupos) |

> **Resultado:** Polars LazyFrame foi **3,27× mais rápido** na média das 3 execuções para essa agregação direta em Parquet ZSTD com quantil contínuo (`P90`), enquanto DuckDB atingiu mínimo de **326,58 ms** (próximo do Polars) e oferece SQL declarativo completo, joins relacionais e persistência transacional em arquivo único (`.duckdb`).

---

## Decisões Arquiteturais & Trade-offs

1. **ANTI JOIN para Conservação Exata de Linhas:** `int_valid_trips.sql` usa `ANTI JOIN int_quarantine_trips ON t.trip_row_id = q.trip_row_id`. Isso garante matematicamente que nenhum registro se perde nem é duplicado entre válidos e quarentena (`Bronze = Válidos + Quarentena`). Trade-off: `int_valid_trips` depende de `int_quarantine_trips` no DAG (execução sequencial entre os dois nós Silver).
2. **Ingestão Idempotente por SHA-256:** Em vez de depender apenas do nome do arquivo, `_pipeline_runs` armazena o hash SHA-256 do Parquet/CSV bruto. Reexecuções sem `--force` pulam a carga instantaneamente (`[SKIPPED]`), evitando reprocessamento desnecessário.
3. **DuckDB + Parquet ZSTD vs. Delta/Iceberg:** Para um Lakehouse local single-node, DuckDB + Parquet ZSTD entrega performance OLAP de milhões de linhas/segundo sem dependência de JVM/Spark. Em escala distribuída multi-escritor, a evolução natural seria trocar o formato de saída para Delta Lake ou Apache Iceberg mantendo intactos os modelos SQL e os contratos YAML.
4. **Explorador SQL Somente Leitura:** A aba 4 do Streamlit aplica validação de prefixo (`SELECT`/`WITH`/`DESCRIBE`/`SHOW`) + bloqueio de comandos DDL/DML e abre o DuckDB em modo `read_only=True`.

---

## Estrutura do Projeto

```text
05-local-lakehouse/
├── app/
│   └── streamlit_app.py              # Console Lakehouse (4 abas interativas)
├── contracts/
│   └── quality_rules.yaml            # Contrato declarativo de qualidade de dados
├── models/
│   ├── bronze/
│   │   ├── stg_taxi_zones.sql
│   │   └── stg_yellow_trips.sql
│   ├── silver/
│   │   ├── int_quarantine_trips.sql
│   │   └── int_valid_trips.sql
│   └── gold/
│       ├── mart_daily_kpis.sql
│       ├── mart_hourly_demand.sql
│       └── mart_zone_corridors.sql
├── src/local_lakehouse/
│   ├── config.py                     # Caminhos e URLs oficiais NYC TLC
│   ├── ingest.py                     # Download + ingestão idempotente SHA-256
│   ├── dag.py                        # Ordenação topológica, build SQL, Parquet & lineage
│   ├── quality.py                    # Executor de contratos YAML
│   └── benchmark.py                  # Micro-benchmark DuckDB vs. Polars
├── tests/
│   ├── test_medallion_dag.py         # Conservação, quarentena, idempotência e Gold
│   ├── test_quality_contracts.py     # Pass em tabelas limpas & Fail em corrompidas
│   └── test_app.py                   # Smoke test headless Streamlit AppTest
├── Dockerfile
├── docker-compose.yml
├── Makefile
├── tasks.ps1
└── pyproject.toml
```

---

## Como Executar

### Windows (PowerShell 5.1)

```powershell
# 1. Instalar dependências (Python 3.11)
.\tasks.ps1 setup

# 2. Baixar dados oficiais NYC TLC (~2,96M linhas) e ingerir na Bronze (idempotente)
.\tasks.ps1 ingest

# 3. Executar DAG Medallion + Contratos de Qualidade + Benchmark DuckDB vs. Polars
.\tasks.ps1 run

# 4. Validar lint, formatação e testes
.\tasks.ps1 lint
.\tasks.ps1 test

# 5. Abrir o Console Interativo Streamlit
.\tasks.ps1 app
```

### Linux / macOS (`make`)

```bash
make setup
make ingest
make run
make lint
make test
make app
```

### Docker / Docker Compose

```bash
# Construir e subir o console Streamlit na porta 8501
docker compose up --build
```

Acesse `http://localhost:8501` após popular `data/` e `artifacts/` com `lakehouse-ingest` e `lakehouse-run`.
