"""Headless CI-hermetic Streamlit AppTest and SQL Explorer security tests."""

from __future__ import annotations

import importlib.util
from datetime import datetime
from pathlib import Path

import duckdb
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from local_lakehouse.dag import run_dag
from local_lakehouse.ingest import run_ingestion

APP_PATH = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"


def _load_app_module():
    spec = importlib.util.spec_from_file_location("lakehouse_streamlit_app", APP_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _populate_synthetic_lakehouse_root(root_dir: Path) -> Path:
    raw_dir = root_dir / "data" / "raw"
    processed_dir = root_dir / "data" / "processed"
    lakehouse_dir = root_dir / "data" / "lakehouse"
    artifacts_dir = root_dir / "artifacts"
    raw_dir.mkdir(parents=True, exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)

    zones_path = raw_dir / "taxi_zone_lookup.csv"
    pd.DataFrame(
        [
            {
                "LocationID": 132,
                "Borough": "Queens",
                "Zone": "JFK Airport",
                "service_zone": "Airports",
            },
            {
                "LocationID": 161,
                "Borough": "Manhattan",
                "Zone": "Midtown Center",
                "service_zone": "Yellow Zone",
            },
            {
                "LocationID": 236,
                "Borough": "Manhattan",
                "Zone": "Upper East Side North",
                "service_zone": "Yellow Zone",
            },
        ]
    ).to_csv(zones_path, index=False)

    valid_rows = [
        {
            "VendorID": 1,
            "tpep_pickup_datetime": datetime(2024, 1, 10 + (i % 5), 8 + (i % 10), 0, 0),
            "tpep_dropoff_datetime": datetime(2024, 1, 10 + (i % 5), 8 + (i % 10), 20, 0),
            "passenger_count": 1,
            "trip_distance": 3.5 + i * 0.5,
            "RatecodeID": 1,
            "store_and_fwd_flag": "N",
            "PULocationID": 132 if i % 3 == 0 else 161,
            "DOLocationID": 236,
            "payment_type": 1,
            "fare_amount": 18.0 + i,
            "extra": 1.0,
            "mta_tax": 0.5,
            "tip_amount": 3.5,
            "tolls_amount": 0.0,
            "improvement_surcharge": 1.0,
            "total_amount": 24.0 + i,
            "congestion_surcharge": 2.5,
            "Airport_fee": 1.75 if i % 3 == 0 else 0.0,
        }
        for i in range(10)
    ]
    # Include 1 quarantined row (9.1% < 25% guardrail) so quarantine charts also populate
    valid_rows.append(
        {
            "VendorID": 1,
            "tpep_pickup_datetime": datetime(2024, 1, 12, 9, 0, 0),
            "tpep_dropoff_datetime": datetime(2024, 1, 12, 9, 10, 0),
            "passenger_count": 1,
            "trip_distance": 2.0,
            "RatecodeID": 1,
            "store_and_fwd_flag": "N",
            "PULocationID": 161,
            "DOLocationID": 236,
            "payment_type": 1,
            "fare_amount": -10.0,
            "extra": 0.0,
            "mta_tax": 0.5,
            "tip_amount": 0.0,
            "tolls_amount": 0.0,
            "improvement_surcharge": 1.0,
            "total_amount": -8.5,
            "congestion_surcharge": 0.0,
            "Airport_fee": 0.0,
        }
    )

    trips_path = raw_dir / "yellow_tripdata_2024-01.parquet"
    pd.DataFrame(valid_rows).to_parquet(trips_path, index=False)

    db_path = processed_dir / "lakehouse.duckdb"
    run_ingestion(
        raw_dir=raw_dir,
        db_path=db_path,
        trips_path=trips_path,
        zones_path=zones_path,
        month_start="2024-01-01 00:00:00",
        month_end="2024-02-01 00:00:00",
        month_label="2024-01",
    )
    run_dag(
        db_path=db_path,
        lakehouse_dir=lakehouse_dir,
        artifacts_dir=artifacts_dir,
        run_quality=True,
        run_benchmark_flag=True,
        benchmark_runs=1,
    )
    return db_path


def test_streamlit_app_renders_without_exception(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _populate_synthetic_lakehouse_root(tmp_path)
    monkeypatch.setenv("LAKEHOUSE_ROOT", str(tmp_path))

    at = AppTest.from_file(str(APP_PATH), default_timeout=30)
    at.run()
    assert not at.exception
    assert not at.warning
    assert len(at.tabs) == 4


def test_run_readonly_sql_rejects_pragma_and_allows_select(tmp_path: Path) -> None:
    app_mod = _load_app_module()
    db_path = tmp_path / "readonly_test.duckdb"
    con = duckdb.connect(str(db_path))
    try:
        con.execute("CREATE TABLE demo AS SELECT 1 AS id")
    finally:
        con.close()

    res = app_mod.run_readonly_sql(db_path, "SELECT id FROM demo")
    assert res["id"].tolist() == [1]

    for blocked_query in [
        "PRAGMA version",
        "PRAGMA show_tables;",
        "SELECT 1; PRAGMA database_list",
    ]:
        with pytest.raises(ValueError, match="somente leitura"):
            app_mod.run_readonly_sql(db_path, blocked_query)
