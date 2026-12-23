"""Declarative Medallion SQL DAG runner with Parquet export and lineage tracking."""

from __future__ import annotations

import argparse
import json
import time
from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import duckdb

from local_lakehouse.benchmark import run_benchmark
from local_lakehouse.config import (
    ARTIFACTS_DIR,
    DB_PATH,
    LAKEHOUSE_DIR,
    MODELS_DIR,
    QUALITY_CONTRACT_PATH,
    TRIP_DATASET_CANDIDATES,
)
from local_lakehouse.quality import run_quality_checks


@dataclass(frozen=True)
class ModelNode:
    name: str
    layer: str
    sql_rel_path: str
    depends_on: tuple[str, ...]
    export_parquet: bool = False


MODEL_MANIFEST: tuple[ModelNode, ...] = (
    ModelNode(
        name="stg_taxi_zones",
        layer="bronze",
        sql_rel_path="bronze/stg_taxi_zones.sql",
        depends_on=(),
        export_parquet=False,
    ),
    ModelNode(
        name="stg_yellow_trips",
        layer="bronze",
        sql_rel_path="bronze/stg_yellow_trips.sql",
        depends_on=(),
        export_parquet=False,
    ),
    ModelNode(
        name="int_quarantine_trips",
        layer="silver",
        sql_rel_path="silver/int_quarantine_trips.sql",
        depends_on=("stg_yellow_trips", "stg_taxi_zones"),
        export_parquet=True,
    ),
    ModelNode(
        name="int_valid_trips",
        layer="silver",
        sql_rel_path="silver/int_valid_trips.sql",
        depends_on=("stg_yellow_trips", "stg_taxi_zones", "int_quarantine_trips"),
        export_parquet=True,
    ),
    ModelNode(
        name="mart_daily_kpis",
        layer="gold",
        sql_rel_path="gold/mart_daily_kpis.sql",
        depends_on=("int_valid_trips",),
        export_parquet=True,
    ),
    ModelNode(
        name="mart_hourly_demand",
        layer="gold",
        sql_rel_path="gold/mart_hourly_demand.sql",
        depends_on=("int_valid_trips",),
        export_parquet=True,
    ),
    ModelNode(
        name="mart_zone_corridors",
        layer="gold",
        sql_rel_path="gold/mart_zone_corridors.sql",
        depends_on=("int_valid_trips",),
        export_parquet=True,
    ),
)


def topological_sort(manifest: tuple[ModelNode, ...] = MODEL_MANIFEST) -> list[ModelNode]:
    """Return models in deterministic topological execution order using Kahn's algorithm."""
    nodes_by_name = {node.name: node for node in manifest}
    in_degree: dict[str, int] = {node.name: 0 for node in manifest}
    dependents: dict[str, list[str]] = {node.name: [] for node in manifest}

    for node in manifest:
        for dep in node.depends_on:
            if dep not in nodes_by_name:
                raise ValueError(f"Model '{node.name}' depends on unknown model '{dep}'")
            in_degree[node.name] += 1
            dependents[dep].append(node.name)

    queue: deque[str] = deque(node.name for node in manifest if in_degree[node.name] == 0)
    ordered: list[ModelNode] = []

    while queue:
        current = queue.popleft()
        ordered.append(nodes_by_name[current])
        for child in dependents[current]:
            in_degree[child] -= 1
            if in_degree[child] == 0:
                queue.append(child)

    if len(ordered) != len(manifest):
        raise ValueError("Cycle detected in Medallion SQL DAG manifest")

    return ordered


def _infer_month_window(con: duckdb.DuckDBPyConnection) -> tuple[str, str]:
    """Read target month boundaries from _pipeline_runs metadata if available."""
    default_start = TRIP_DATASET_CANDIDATES[0].month_start
    default_end = TRIP_DATASET_CANDIDATES[0].month_end
    try:
        row = con.execute(
            """
            SELECT metadata_json
            FROM _pipeline_runs
            WHERE dataset = 'yellow_trips' AND status = 'SUCCESS'
            ORDER BY ingested_at DESC
            LIMIT 1
            """
        ).fetchone()
        if row and row[0]:
            meta = json.loads(row[0])
            return (
                str(meta.get("month_start", default_start)),
                str(meta.get("month_end", default_end)),
            )
    except Exception:  # noqa: BLE001
        pass
    return default_start, default_end


def render_sql(sql_text: str, variables: dict[str, str]) -> str:
    rendered = sql_text
    for key, value in variables.items():
        rendered = rendered.replace(f"{{{{{key}}}}}", value)
    return rendered


def run_dag(
    *,
    db_path: Path = DB_PATH,
    models_dir: Path = MODELS_DIR,
    lakehouse_dir: Path = LAKEHOUSE_DIR,
    artifacts_dir: Path = ARTIFACTS_DIR,
    contract_path: Path = QUALITY_CONTRACT_PATH,
    month_start: str | None = None,
    month_end: str | None = None,
    run_quality: bool = True,
    run_benchmark_flag: bool = True,
    benchmark_runs: int = 3,
) -> dict[str, Any]:
    """Execute the full Medallion SQL DAG in DuckDB, export Parquet, and write lineage."""
    ordered_models = topological_sort(MODEL_MANIFEST)
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    lakehouse_dir.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(str(db_path))
    started_all = time.perf_counter()
    node_records: list[dict[str, Any]] = []
    edges: list[dict[str, str]] = []

    try:
        inferred_start, inferred_end = _infer_month_window(con)
        effective_start = month_start or inferred_start
        effective_end = month_end or inferred_end
        sql_vars = {"month_start": effective_start, "month_end": effective_end}

        for node in ordered_models:
            sql_file = models_dir / node.sql_rel_path
            raw_sql = sql_file.read_text(encoding="utf-8")
            rendered_sql = render_sql(raw_sql, sql_vars)

            t0 = time.perf_counter()
            con.execute(f"CREATE OR REPLACE TABLE {node.name} AS\n{rendered_sql}")
            row_count = int(con.execute(f"SELECT COUNT(*) FROM {node.name}").fetchone()[0])

            parquet_out: str | None = None
            if node.export_parquet:
                out_dir = lakehouse_dir / node.layer
                out_dir.mkdir(parents=True, exist_ok=True)
                pq_path = out_dir / f"{node.name}.parquet"
                pq_literal = pq_path.resolve().as_posix().replace("'", "''")
                con.execute(
                    f"COPY {node.name} TO '{pq_literal}' (FORMAT PARQUET, COMPRESSION ZSTD)"
                )
                parquet_out = str(pq_path)

            duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            node_records.append(
                {
                    "name": node.name,
                    "layer": node.layer,
                    "sql_path": node.sql_rel_path,
                    "depends_on": list(node.depends_on),
                    "row_count": row_count,
                    "duration_ms": duration_ms,
                    "parquet_path": parquet_out,
                }
            )
            for dep in node.depends_on:
                edges.append({"source": dep, "target": node.name})
    finally:
        con.close()

    total_duration_ms = round((time.perf_counter() - started_all) * 1000.0, 2)
    lineage: dict[str, Any] = {
        "generated_at": datetime.now(UTC).isoformat(),
        "month_window": {"month_start": effective_start, "month_end": effective_end},
        "total_duration_ms": total_duration_ms,
        "nodes": node_records,
        "edges": edges,
    }
    lineage_path = artifacts_dir / "lineage.json"
    lineage_path.write_text(json.dumps(lineage, indent=2), encoding="utf-8")

    result: dict[str, Any] = {"lineage": lineage}

    if run_quality:
        quality_report = run_quality_checks(
            db_path=db_path,
            contract_path=contract_path,
            report_path=artifacts_dir / "quality_report.json",
        )
        result["quality_report"] = quality_report.model_dump()

    if run_benchmark_flag:
        silver_pq = lakehouse_dir / "silver" / "int_valid_trips.parquet"
        metrics = run_benchmark(
            db_path=db_path,
            silver_parquet_path=silver_pq,
            metrics_path=artifacts_dir / "lakehouse_metrics.json",
            n_runs=benchmark_runs,
        )
        result["metrics"] = metrics

    return result


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Execute Medallion SQL DAG, Data Quality Contracts, and Engine Benchmark."
    )
    parser.add_argument("--db-path", type=Path, default=DB_PATH)
    parser.add_argument("--models-dir", type=Path, default=MODELS_DIR)
    parser.add_argument("--lakehouse-dir", type=Path, default=LAKEHOUSE_DIR)
    parser.add_argument("--artifacts-dir", type=Path, default=ARTIFACTS_DIR)
    parser.add_argument("--skip-quality", action="store_true")
    parser.add_argument("--skip-benchmark", action="store_true")
    parser.add_argument("--benchmark-runs", type=int, default=3)
    args = parser.parse_args(argv)

    result = run_dag(
        db_path=args.db_path,
        models_dir=args.models_dir,
        lakehouse_dir=args.lakehouse_dir,
        artifacts_dir=args.artifacts_dir,
        run_quality=not args.skip_quality,
        run_benchmark_flag=not args.skip_benchmark,
        benchmark_runs=args.benchmark_runs,
    )

    lineage = result["lineage"]
    print(f"[DAG] Executed {len(lineage['nodes'])} models in {lineage['total_duration_ms']:.2f} ms")
    for n in lineage["nodes"]:
        print(
            f"  - [{n['layer'].upper():6s}] {n['name']:22s} | "
            f"{n['row_count']:>10,} rows | {n['duration_ms']:>7.2f} ms"
        )

    if "quality_report" in result:
        qr = result["quality_report"]
        print(f"[QUALITY {qr['status']}] {qr['passed_checks']}/{qr['total_checks']} checks passed")
        if qr["status"] != "PASS":
            raise SystemExit(1)

    if "metrics" in result:
        bm = result["metrics"]["benchmark"]
        dk = bm["engines"]["duckdb"]
        pl_m = bm["engines"]["polars"]
        print(
            f"[BENCHMARK] DuckDB={dk['avg_ms']:.2f}ms "
            f"({dk['throughput_rows_per_sec']:,.0f} rows/s) | "
            f"Polars={pl_m['avg_ms']:.2f}ms "
            f"({pl_m['throughput_rows_per_sec']:,.0f} rows/s) | "
            f"winner={bm['faster_engine']} ({bm['speedup_ratio']}x)"
        )


if __name__ == "__main__":
    main()
