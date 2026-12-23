"""End-to-end tests for Medallion SQL DAG, row conservation, quarantine, and idempotency."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import duckdb
import pandas as pd

from local_lakehouse.dag import MODEL_MANIFEST, run_dag, topological_sort
from local_lakehouse.ingest import run_ingestion


def _create_synthetic_fixtures(tmp_path: Path) -> tuple[Path, Path]:
    zones_path = tmp_path / "taxi_zone_lookup.csv"
    zones_df = pd.DataFrame(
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
            {"LocationID": 264, "Borough": "Unknown", "Zone": "NV", "service_zone": "N/A"},
        ]
    )
    zones_df.to_csv(zones_path, index=False)

    trips_path = tmp_path / "yellow_tripdata_2024-01.parquet"
    trips_df = pd.DataFrame(
        [
            # 1. Valid weekday Manhattan trip
            {
                "VendorID": 1,
                "tpep_pickup_datetime": datetime(2024, 1, 10, 8, 0, 0),
                "tpep_dropoff_datetime": datetime(2024, 1, 10, 8, 15, 0),
                "passenger_count": 1,
                "trip_distance": 3.0,
                "RatecodeID": 1,
                "store_and_fwd_flag": "N",
                "PULocationID": 161,
                "DOLocationID": 236,
                "payment_type": 1,
                "fare_amount": 15.0,
                "extra": 1.0,
                "mta_tax": 0.5,
                "tip_amount": 3.0,
                "tolls_amount": 0.0,
                "improvement_surcharge": 1.0,
                "total_amount": 20.5,
                "congestion_surcharge": 2.5,
                "Airport_fee": 0.0,
            },
            # 2. Valid weekend JFK airport trip
            {
                "VendorID": 2,
                "tpep_pickup_datetime": datetime(2024, 1, 13, 14, 0, 0),
                "tpep_dropoff_datetime": datetime(2024, 1, 13, 14, 45, 0),
                "passenger_count": 2,
                "trip_distance": 18.0,
                "RatecodeID": 2,
                "store_and_fwd_flag": "N",
                "PULocationID": 132,
                "DOLocationID": 161,
                "payment_type": 1,
                "fare_amount": 70.0,
                "extra": 0.0,
                "mta_tax": 0.5,
                "tip_amount": 14.0,
                "tolls_amount": 6.94,
                "improvement_surcharge": 1.0,
                "total_amount": 94.19,
                "congestion_surcharge": 0.0,
                "Airport_fee": 1.75,
            },
            # 3. Corrupt: negative fare
            {
                "VendorID": 1,
                "tpep_pickup_datetime": datetime(2024, 1, 10, 9, 0, 0),
                "tpep_dropoff_datetime": datetime(2024, 1, 10, 9, 10, 0),
                "passenger_count": 1,
                "trip_distance": 2.0,
                "RatecodeID": 1,
                "store_and_fwd_flag": "N",
                "PULocationID": 161,
                "DOLocationID": 236,
                "payment_type": 1,
                "fare_amount": -12.0,
                "extra": 0.0,
                "mta_tax": 0.5,
                "tip_amount": 0.0,
                "tolls_amount": 0.0,
                "improvement_surcharge": 1.0,
                "total_amount": -10.5,
                "congestion_surcharge": 0.0,
                "Airport_fee": 0.0,
            },
            # 4. Corrupt: negative duration
            {
                "VendorID": 1,
                "tpep_pickup_datetime": datetime(2024, 1, 10, 10, 20, 0),
                "tpep_dropoff_datetime": datetime(2024, 1, 10, 10, 10, 0),
                "passenger_count": 1,
                "trip_distance": 2.5,
                "RatecodeID": 1,
                "store_and_fwd_flag": "N",
                "PULocationID": 161,
                "DOLocationID": 236,
                "payment_type": 1,
                "fare_amount": 12.0,
                "extra": 0.0,
                "mta_tax": 0.5,
                "tip_amount": 2.0,
                "tolls_amount": 0.0,
                "improvement_surcharge": 1.0,
                "total_amount": 15.5,
                "congestion_surcharge": 0.0,
                "Airport_fee": 0.0,
            },
            # 5. Corrupt: out-of-month pickup timestamp
            {
                "VendorID": 2,
                "tpep_pickup_datetime": datetime(2023, 12, 31, 23, 50, 0),
                "tpep_dropoff_datetime": datetime(2024, 1, 1, 0, 10, 0),
                "passenger_count": 1,
                "trip_distance": 4.0,
                "RatecodeID": 1,
                "store_and_fwd_flag": "N",
                "PULocationID": 161,
                "DOLocationID": 236,
                "payment_type": 1,
                "fare_amount": 18.0,
                "extra": 0.0,
                "mta_tax": 0.5,
                "tip_amount": 3.0,
                "tolls_amount": 0.0,
                "improvement_surcharge": 1.0,
                "total_amount": 22.5,
                "congestion_surcharge": 0.0,
                "Airport_fee": 0.0,
            },
            # 6. Corrupt: unknown zone
            {
                "VendorID": 2,
                "tpep_pickup_datetime": datetime(2024, 1, 11, 11, 0, 0),
                "tpep_dropoff_datetime": datetime(2024, 1, 11, 11, 12, 0),
                "passenger_count": 1,
                "trip_distance": 2.2,
                "RatecodeID": 1,
                "store_and_fwd_flag": "N",
                "PULocationID": 264,
                "DOLocationID": 236,
                "payment_type": 1,
                "fare_amount": 11.0,
                "extra": 0.0,
                "mta_tax": 0.5,
                "tip_amount": 1.0,
                "tolls_amount": 0.0,
                "improvement_surcharge": 1.0,
                "total_amount": 13.5,
                "congestion_surcharge": 0.0,
                "Airport_fee": 0.0,
            },
        ]
    )
    trips_df.to_parquet(trips_path, index=False)
    return trips_path, zones_path


def test_topological_sort_respects_dependencies() -> None:
    ordered = [node.name for node in topological_sort(MODEL_MANIFEST)]
    assert ordered.index("stg_yellow_trips") < ordered.index("int_quarantine_trips")
    assert ordered.index("int_quarantine_trips") < ordered.index("int_valid_trips")
    assert ordered.index("int_valid_trips") < ordered.index("mart_daily_kpis")
    assert ordered.index("int_valid_trips") < ordered.index("mart_hourly_demand")
    assert ordered.index("int_valid_trips") < ordered.index("mart_zone_corridors")


def test_medallion_dag_conservation_quarantine_and_idempotency(tmp_path: Path) -> None:
    trips_path, zones_path = _create_synthetic_fixtures(tmp_path)
    db_path = tmp_path / "test_lakehouse.duckdb"
    lakehouse_dir = tmp_path / "lakehouse"
    artifacts_dir = tmp_path / "artifacts"

    # First ingestion executes and writes to _pipeline_runs
    first_ingest = run_ingestion(
        raw_dir=tmp_path,
        db_path=db_path,
        trips_path=trips_path,
        zones_path=zones_path,
        month_start="2024-01-01 00:00:00",
        month_end="2024-02-01 00:00:00",
        month_label="2024-01",
    )
    assert first_ingest["yellow_trips"].status == "SUCCESS"
    assert not first_ingest["yellow_trips"].skipped
    assert first_ingest["yellow_trips"].row_count == 6

    # Second ingestion with identical SHA-256 must skip cleanly (idempotent)
    second_ingest = run_ingestion(
        raw_dir=tmp_path,
        db_path=db_path,
        trips_path=trips_path,
        zones_path=zones_path,
        month_start="2024-01-01 00:00:00",
        month_end="2024-02-01 00:00:00",
        month_label="2024-01",
    )
    assert second_ingest["yellow_trips"].status == "SKIPPED"
    assert second_ingest["yellow_trips"].skipped
    assert second_ingest["taxi_zones"].skipped

    # Run Medallion DAG
    result = run_dag(
        db_path=db_path,
        lakehouse_dir=lakehouse_dir,
        artifacts_dir=artifacts_dir,
        run_quality=False,
        run_benchmark_flag=True,
        benchmark_runs=1,
    )

    con = duckdb.connect(str(db_path), read_only=True)
    try:
        bronze_cnt = con.execute("SELECT COUNT(*) FROM stg_yellow_trips").fetchone()[0]
        valid_cnt = con.execute("SELECT COUNT(*) FROM int_valid_trips").fetchone()[0]
        quarantine_cnt = con.execute("SELECT COUNT(*) FROM int_quarantine_trips").fetchone()[0]

        # Exact row conservation: Bronze == Silver Valid + Silver Quarantine
        assert bronze_cnt == 6
        assert valid_cnt == 2
        assert quarantine_cnt == 4
        assert valid_cnt + quarantine_cnt == bronze_cnt

        reasons = {
            row[0]
            for row in con.execute("SELECT rejection_reason FROM int_quarantine_trips").fetchall()
        }
        assert reasons == {
            "non_positive_fare",
            "invalid_trip_duration",
            "out_of_month_pickup",
            "unknown_or_null_zone",
        }

        # Verify Gold aggregations
        daily_rows = con.execute(
            "SELECT pickup_date, trip_count, total_revenue "
            "FROM mart_daily_kpis ORDER BY pickup_date"
        ).fetchall()
        assert len(daily_rows) == 2
        assert daily_rows[0][1] == 1
        assert abs(daily_rows[0][2] - 20.5) < 1e-6
        assert daily_rows[1][1] == 1
        assert abs(daily_rows[1][2] - 94.19) < 1e-6

        corridors = con.execute(
            "SELECT pickup_zone, dropoff_zone, is_airport_corridor FROM mart_zone_corridors"
        ).fetchall()
        assert len(corridors) == 2
        assert any(c[0] == "JFK Airport" and c[2] is True for c in corridors)
    finally:
        con.close()

    # Parquet exports and lineage artifact exist
    assert (lakehouse_dir / "silver" / "int_valid_trips.parquet").exists()
    assert (lakehouse_dir / "gold" / "mart_daily_kpis.parquet").exists()
    assert (artifacts_dir / "lineage.json").exists()
    assert result["metrics"]["benchmark"]["parity_verified"] is True
