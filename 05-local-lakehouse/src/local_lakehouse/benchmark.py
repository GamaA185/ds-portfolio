"""Engine micro-benchmark: DuckDB SQL vs. Polars LazyFrame on full Silver Parquet."""

from __future__ import annotations

import argparse
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import duckdb
import polars as pl

from local_lakehouse.config import DB_PATH, LAKEHOUSE_DIR, METRICS_ARTIFACT_PATH


def _duckdb_benchmark_query(parquet_path: Path) -> str:
    path_literal = parquet_path.resolve().as_posix().replace("'", "''")
    return f"""
        SELECT
            pickup_borough,
            pickup_hour,
            is_weekend,
            COUNT(*) AS trip_count,
            SUM(total_amount) AS sum_revenue,
            AVG(tip_pct) AS mean_tip_pct,
            QUANTILE_CONT(trip_duration_min, 0.90) AS p90_duration_min
        FROM read_parquet('{path_literal}')
        GROUP BY pickup_borough, pickup_hour, is_weekend
        ORDER BY pickup_borough, pickup_hour, is_weekend
    """


def run_duckdb_aggregation(parquet_path: Path) -> tuple[int, int]:
    """Execute the grouped analytical aggregation in DuckDB directly over Parquet."""
    con = duckdb.connect(":memory:")
    try:
        rows = con.execute(_duckdb_benchmark_query(parquet_path)).fetchall()
        group_rows = len(rows)
        total_trips = sum(int(row[3]) for row in rows)
        return group_rows, total_trips
    finally:
        con.close()


def run_polars_aggregation(parquet_path: Path) -> tuple[int, int]:
    """Execute the exact same grouped analytical aggregation in Polars LazyFrame."""
    lf = (
        pl.scan_parquet(parquet_path)
        .group_by(["pickup_borough", "pickup_hour", "is_weekend"])
        .agg(
            [
                pl.len().alias("trip_count"),
                pl.col("total_amount").sum().alias("sum_revenue"),
                pl.col("tip_pct").mean().alias("mean_tip_pct"),
                pl.col("trip_duration_min")
                .quantile(0.90, interpolation="linear")
                .alias("p90_duration_min"),
            ]
        )
        .sort(["pickup_borough", "pickup_hour", "is_weekend"])
    )
    df = lf.collect()
    return df.height, int(df["trip_count"].sum())


def run_benchmark(
    *,
    db_path: Path = DB_PATH,
    silver_parquet_path: Path | None = None,
    metrics_path: Path | None = METRICS_ARTIFACT_PATH,
    n_runs: int = 3,
) -> dict[str, Any]:
    """Benchmark DuckDB vs. Polars over the full Silver Parquet and save Lakehouse metrics."""
    parquet_path = (
        silver_parquet_path
        if silver_parquet_path is not None
        else LAKEHOUSE_DIR / "silver" / "int_valid_trips.parquet"
    )
    if not parquet_path.exists():
        raise FileNotFoundError(f"Silver Parquet not found for benchmark: {parquet_path}")

    # Collect Lakehouse row-count and quarantine stats from DuckDB
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        bronze_rows = int(con.execute("SELECT COUNT(*) FROM stg_yellow_trips").fetchone()[0])
        valid_rows = int(con.execute("SELECT COUNT(*) FROM int_valid_trips").fetchone()[0])
        quarantine_rows = int(
            con.execute("SELECT COUNT(*) FROM int_quarantine_trips").fetchone()[0]
        )
        zones_rows = int(con.execute("SELECT COUNT(*) FROM stg_taxi_zones").fetchone()[0])
        daily_rows = int(con.execute("SELECT COUNT(*) FROM mart_daily_kpis").fetchone()[0])
        hourly_rows = int(con.execute("SELECT COUNT(*) FROM mart_hourly_demand").fetchone()[0])
        corridor_rows = int(con.execute("SELECT COUNT(*) FROM mart_zone_corridors").fetchone()[0])
        total_revenue = float(
            con.execute("SELECT COALESCE(SUM(total_revenue), 0.0) FROM mart_daily_kpis").fetchone()[
                0
            ]
        )
        anomalies = int(
            con.execute("SELECT COUNT(*) FROM mart_daily_kpis WHERE is_anomaly").fetchone()[0]
        )
        reason_rows = con.execute(
            """
            SELECT rejection_reason, COUNT(*) AS cnt
            FROM int_quarantine_trips
            GROUP BY rejection_reason
            ORDER BY cnt DESC
            """
        ).fetchall()
    finally:
        con.close()

    # Timed runs for DuckDB SQL
    duckdb_timings_ms: list[float] = []
    duckdb_groups = 0
    duckdb_total_trips = 0
    for _ in range(n_runs):
        t0 = time.perf_counter()
        duckdb_groups, duckdb_total_trips = run_duckdb_aggregation(parquet_path)
        duckdb_timings_ms.append((time.perf_counter() - t0) * 1000.0)

    # Timed runs for Polars LazyFrame
    polars_timings_ms: list[float] = []
    polars_groups = 0
    polars_total_trips = 0
    for _ in range(n_runs):
        t0 = time.perf_counter()
        polars_groups, polars_total_trips = run_polars_aggregation(parquet_path)
        polars_timings_ms.append((time.perf_counter() - t0) * 1000.0)

    duckdb_avg_ms = sum(duckdb_timings_ms) / len(duckdb_timings_ms)
    polars_avg_ms = sum(polars_timings_ms) / len(polars_timings_ms)

    duckdb_rows_per_sec = valid_rows / (duckdb_avg_ms / 1000.0) if duckdb_avg_ms > 0 else 0.0
    polars_rows_per_sec = valid_rows / (polars_avg_ms / 1000.0) if polars_avg_ms > 0 else 0.0

    faster_engine = "DuckDB" if duckdb_avg_ms <= polars_avg_ms else "Polars"
    speedup_ratio = (
        (polars_avg_ms / duckdb_avg_ms)
        if duckdb_avg_ms <= polars_avg_ms and duckdb_avg_ms > 0
        else (duckdb_avg_ms / polars_avg_ms if polars_avg_ms > 0 else 1.0)
    )

    metrics: dict[str, Any] = {
        "generated_at": datetime.now(UTC).isoformat(),
        "dataset": {
            "bronze_rows": bronze_rows,
            "silver_valid_rows": valid_rows,
            "silver_quarantine_rows": quarantine_rows,
            "quarantine_rate": round(
                (quarantine_rows / bronze_rows) if bronze_rows > 0 else 0.0, 6
            ),
            "row_conservation_exact": (valid_rows + quarantine_rows) == bronze_rows,
            "taxi_zones_rows": zones_rows,
            "gold_daily_kpis_rows": daily_rows,
            "gold_hourly_demand_rows": hourly_rows,
            "gold_zone_corridors_rows": corridor_rows,
            "total_revenue_usd": round(total_revenue, 2),
            "daily_revenue_anomalies": anomalies,
            "top_rejection_reasons": [
                {
                    "rejection_reason": str(reason),
                    "row_count": int(cnt),
                    "share_of_quarantine": round(
                        (int(cnt) / quarantine_rows) if quarantine_rows > 0 else 0.0, 6
                    ),
                }
                for reason, cnt in reason_rows
            ],
        },
        "benchmark": {
            "parquet_path": str(parquet_path),
            "rows_processed": valid_rows,
            "n_runs": n_runs,
            "query_description": (
                "GROUP BY (pickup_borough, pickup_hour, is_weekend): "
                "COUNT(*), SUM(total_amount), AVG(tip_pct), P90(trip_duration_min)"
            ),
            "engines": {
                "duckdb": {
                    "runs_ms": [round(x, 2) for x in duckdb_timings_ms],
                    "avg_ms": round(duckdb_avg_ms, 2),
                    "min_ms": round(min(duckdb_timings_ms), 2),
                    "max_ms": round(max(duckdb_timings_ms), 2),
                    "throughput_rows_per_sec": round(duckdb_rows_per_sec, 0),
                    "output_groups": duckdb_groups,
                    "total_trips_checked": duckdb_total_trips,
                },
                "polars": {
                    "runs_ms": [round(x, 2) for x in polars_timings_ms],
                    "avg_ms": round(polars_avg_ms, 2),
                    "min_ms": round(min(polars_timings_ms), 2),
                    "max_ms": round(max(polars_timings_ms), 2),
                    "throughput_rows_per_sec": round(polars_rows_per_sec, 0),
                    "output_groups": polars_groups,
                    "total_trips_checked": polars_total_trips,
                },
            },
            "parity_verified": (
                duckdb_groups == polars_groups and duckdb_total_trips == polars_total_trips
            ),
            "faster_engine": faster_engine,
            "speedup_ratio": round(speedup_ratio, 2),
        },
    }

    if metrics_path is not None:
        metrics_path.parent.mkdir(parents=True, exist_ok=True)
        metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    return metrics


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Benchmark DuckDB vs. Polars on Lakehouse Silver.")
    parser.add_argument("--db-path", type=Path, default=DB_PATH)
    parser.add_argument("--n-runs", type=int, default=3)
    parser.add_argument("--metrics-path", type=Path, default=METRICS_ARTIFACT_PATH)
    args = parser.parse_args(argv)

    metrics = run_benchmark(
        db_path=args.db_path,
        metrics_path=args.metrics_path,
        n_runs=args.n_runs,
    )
    bm = metrics["benchmark"]
    dk = bm["engines"]["duckdb"]
    pl_m = bm["engines"]["polars"]
    print(
        f"[BENCHMARK] rows={bm['rows_processed']:,} | "
        f"DuckDB={dk['avg_ms']:.2f}ms ({dk['throughput_rows_per_sec']:,.0f} rows/s) | "
        f"Polars={pl_m['avg_ms']:.2f}ms ({pl_m['throughput_rows_per_sec']:,.0f} rows/s) | "
        f"winner={bm['faster_engine']} ({bm['speedup_ratio']}x)"
    )


if __name__ == "__main__":
    main()
