"""Tests for Declarative Data Quality Contracts engine."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import duckdb
import pandas as pd

from local_lakehouse.dag import run_dag
from local_lakehouse.ingest import run_ingestion
from local_lakehouse.quality import run_quality_checks


def _build_clean_lakehouse(tmp_path: Path) -> Path:
    zones_path = tmp_path / "zones.csv"
    pd.DataFrame(
        [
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

    trips_path = tmp_path / "trips.parquet"
    rows = []
    for day in range(1, 11):
        rows.append(
            {
                "VendorID": 1,
                "tpep_pickup_datetime": datetime(2024, 1, day, 9, 0, 0),
                "tpep_dropoff_datetime": datetime(2024, 1, day, 9, 15, 0),
                "passenger_count": 1,
                "trip_distance": 2.5,
                "RatecodeID": 1,
                "store_and_fwd_flag": "N",
                "PULocationID": 161,
                "DOLocationID": 236,
                "payment_type": 1,
                "fare_amount": 14.0,
                "extra": 1.0,
                "mta_tax": 0.5,
                "tip_amount": 2.5,
                "tolls_amount": 0.0,
                "improvement_surcharge": 1.0,
                "total_amount": 19.0,
                "congestion_surcharge": 2.5,
                "Airport_fee": 0.0,
            }
        )
    # Add 1 dirty row so quarantine rate is 1/11 = 9.1% (below 25% guardrail)
    rows.append(
        {
            "VendorID": 1,
            "tpep_pickup_datetime": datetime(2024, 1, 5, 10, 0, 0),
            "tpep_dropoff_datetime": datetime(2024, 1, 5, 10, 10, 0),
            "passenger_count": 1,
            "trip_distance": 1.5,
            "RatecodeID": 1,
            "store_and_fwd_flag": "N",
            "PULocationID": 161,
            "DOLocationID": 236,
            "payment_type": 1,
            "fare_amount": -5.0,
            "extra": 0.0,
            "mta_tax": 0.5,
            "tip_amount": 0.0,
            "tolls_amount": 0.0,
            "improvement_surcharge": 1.0,
            "total_amount": -3.5,
            "congestion_surcharge": 0.0,
            "Airport_fee": 0.0,
        }
    )
    pd.DataFrame(rows).to_parquet(trips_path, index=False)

    db_path = tmp_path / "clean_lakehouse.duckdb"
    run_ingestion(
        raw_dir=tmp_path,
        db_path=db_path,
        trips_path=trips_path,
        zones_path=zones_path,
        month_start="2024-01-01 00:00:00",
        month_end="2024-02-01 00:00:00",
    )
    run_dag(
        db_path=db_path,
        lakehouse_dir=tmp_path / "lakehouse",
        artifacts_dir=tmp_path / "artifacts",
        run_quality=False,
        run_benchmark_flag=False,
    )
    return db_path


def test_quality_contract_passes_on_clean_lakehouse(tmp_path: Path) -> None:
    db_path = _build_clean_lakehouse(tmp_path)
    report_path = tmp_path / "quality_report.json"

    report = run_quality_checks(db_path=db_path, report_path=report_path)
    assert report.status == "PASS"
    assert report.failed_checks == 0
    assert report.row_conservation["conserved"] is True
    assert report_path.exists()


def test_quality_contract_detects_corrupted_tables(tmp_path: Path) -> None:
    db_path = _build_clean_lakehouse(tmp_path)

    # Deliberately corrupt Silver table: negative fare, orphan FK, and broken conservation
    con = duckdb.connect(str(db_path))
    try:
        con.execute("UPDATE int_valid_trips SET fare_amount = -99.0 WHERE trip_row_id = 1")
        con.execute("UPDATE int_valid_trips SET pickup_location_id = 9999 WHERE trip_row_id = 2")
        con.execute("DELETE FROM int_valid_trips WHERE trip_row_id = 3")
    finally:
        con.close()

    report = run_quality_checks(db_path=db_path, report_path=None)
    assert report.status == "FAIL"
    failed_names = {check.name for check in report.checks if not check.passed}
    assert "valid_trips_positive_fare" in failed_names
    assert "valid_trips_pickup_zone_fk" in failed_names
    assert "bronze_equals_valid_plus_quarantine" in failed_names
