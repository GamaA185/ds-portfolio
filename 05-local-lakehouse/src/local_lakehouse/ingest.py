"""Idempotent Bronze ingestion of real NYC TLC Yellow Taxi & Zone datasets."""

from __future__ import annotations

import argparse
import hashlib
import json
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import duckdb
import httpx
from pydantic import BaseModel

from local_lakehouse.config import (
    DATA_RAW_DIR,
    DB_PATH,
    TAXI_ZONE_FILENAME,
    TAXI_ZONE_URL,
    TRIP_DATASET_CANDIDATES,
    TripDatasetCandidate,
)


class IngestionResult(BaseModel):
    run_id: str
    dataset: str
    source_path: str
    file_sha256: str
    row_count: int
    status: str
    skipped: bool
    ingested_at: str


def compute_sha256(file_path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Compute SHA-256 hex digest of a file in streaming chunks."""
    digest = hashlib.sha256()
    with file_path.open("rb") as fh:
        while chunk := fh.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def download_file(url: str, destination: Path, timeout: float = 180.0) -> Path:
    """Stream-download a remote file atomically to destination."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = destination.with_suffix(destination.suffix + ".part")
    with httpx.Client(follow_redirects=True, timeout=timeout) as client:
        with client.stream("GET", url) as response:
            response.raise_for_status()
            with tmp_path.open("wb") as out:
                for chunk in response.iter_bytes(chunk_size=1024 * 1024):
                    if chunk:
                        out.write(chunk)
    tmp_path.replace(destination)
    return destination


def download_trip_dataset(
    raw_dir: Path, force_download: bool = False
) -> tuple[Path, TripDatasetCandidate]:
    """Download NYC TLC Yellow Taxi Parquet using primary URL with fallbacks."""
    for candidate in TRIP_DATASET_CANDIDATES:
        target = raw_dir / candidate.filename
        if target.exists() and target.stat().st_size > 0 and not force_download:
            return target, candidate

    errors: list[str] = []
    for candidate in TRIP_DATASET_CANDIDATES:
        target = raw_dir / candidate.filename
        try:
            download_file(candidate.url, target)
            return target, candidate
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{candidate.url}: {exc}")

    raise RuntimeError("Failed to download NYC TLC trip dataset:\n" + "\n".join(errors))


def download_taxi_zones(raw_dir: Path, force_download: bool = False) -> Path:
    """Download NYC TLC Taxi Zone Lookup CSV."""
    target = raw_dir / TAXI_ZONE_FILENAME
    if target.exists() and target.stat().st_size > 0 and not force_download:
        return target
    return download_file(TAXI_ZONE_URL, target)


def ensure_pipeline_runs_table(con: duckdb.DuckDBPyConnection) -> None:
    """Ensure the ingestion audit metadata table exists in DuckDB."""
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS _pipeline_runs (
            run_id VARCHAR,
            dataset VARCHAR,
            source_path VARCHAR,
            file_sha256 VARCHAR,
            row_count BIGINT,
            ingested_at TIMESTAMP,
            status VARCHAR,
            metadata_json VARCHAR
        )
        """
    )


def _table_exists(con: duckdb.DuckDBPyConnection, table_name: str) -> bool:
    row = con.execute(
        """
        SELECT COUNT(*)
        FROM information_schema.tables
        WHERE table_name = ?
        """,
        [table_name],
    ).fetchone()
    return bool(row and row[0] > 0)


def ingest_file_to_bronze(
    con: duckdb.DuckDBPyConnection,
    *,
    dataset: str,
    source_path: Path,
    table_name: str,
    file_format: str,
    force: bool = False,
    metadata: dict[str, Any] | None = None,
) -> IngestionResult:
    """Idempotently ingest a Parquet or CSV source into a Bronze raw table in DuckDB."""
    ensure_pipeline_runs_table(con)
    file_sha256 = compute_sha256(source_path)

    if not force and _table_exists(con, table_name):
        existing = con.execute(
            """
            SELECT run_id, row_count, CAST(ingested_at AS VARCHAR)
            FROM _pipeline_runs
            WHERE dataset = ? AND file_sha256 = ? AND status = 'SUCCESS'
            ORDER BY ingested_at DESC
            LIMIT 1
            """,
            [dataset, file_sha256],
        ).fetchone()
        if existing is not None:
            return IngestionResult(
                run_id=str(existing[0]),
                dataset=dataset,
                source_path=str(source_path),
                file_sha256=file_sha256,
                row_count=int(existing[1]),
                status="SKIPPED",
                skipped=True,
                ingested_at=str(existing[2]),
            )

    path_literal = source_path.resolve().as_posix().replace("'", "''")
    if file_format == "parquet":
        con.execute(
            f"CREATE OR REPLACE TABLE {table_name} AS SELECT * FROM read_parquet('{path_literal}')"
        )
    elif file_format == "csv":
        con.execute(
            f"CREATE OR REPLACE TABLE {table_name} AS "
            f"SELECT * FROM read_csv_auto('{path_literal}', header=true)"
        )
    else:
        raise ValueError(f"Unsupported file format: {file_format}")

    row_count_row = con.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()
    row_count = int(row_count_row[0]) if row_count_row else 0
    run_id = str(uuid.uuid4())
    ingested_at = datetime.now(UTC).replace(tzinfo=None)
    metadata_json = json.dumps(metadata or {})

    con.execute(
        """
        INSERT INTO _pipeline_runs (
            run_id, dataset, source_path, file_sha256, row_count, ingested_at, status, metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, 'SUCCESS', ?)
        """,
        [
            run_id,
            dataset,
            str(source_path),
            file_sha256,
            row_count,
            ingested_at,
            metadata_json,
        ],
    )

    return IngestionResult(
        run_id=run_id,
        dataset=dataset,
        source_path=str(source_path),
        file_sha256=file_sha256,
        row_count=row_count,
        status="SUCCESS",
        skipped=False,
        ingested_at=ingested_at.isoformat(),
    )


def run_ingestion(
    *,
    raw_dir: Path = DATA_RAW_DIR,
    db_path: Path = DB_PATH,
    force: bool = False,
    force_download: bool = False,
    trips_path: Path | None = None,
    zones_path: Path | None = None,
    month_start: str | None = None,
    month_end: str | None = None,
    month_label: str | None = None,
) -> dict[str, IngestionResult]:
    """Download (if needed) and idempotently ingest NYC TLC trips and zones into DuckDB."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    if trips_path is None:
        trips_file, candidate = download_trip_dataset(raw_dir, force_download=force_download)
        effective_month_start = month_start or candidate.month_start
        effective_month_end = month_end or candidate.month_end
        effective_month_label = month_label or candidate.month_label
    else:
        trips_file = trips_path
        effective_month_start = month_start or TRIP_DATASET_CANDIDATES[0].month_start
        effective_month_end = month_end or TRIP_DATASET_CANDIDATES[0].month_end
        effective_month_label = month_label or TRIP_DATASET_CANDIDATES[0].month_label

    zones_file = (
        zones_path
        if zones_path is not None
        else download_taxi_zones(raw_dir, force_download=force_download)
    )

    con = duckdb.connect(str(db_path))
    try:
        zones_res = ingest_file_to_bronze(
            con,
            dataset="taxi_zones",
            source_path=zones_file,
            table_name="raw_taxi_zones",
            file_format="csv",
            force=force,
            metadata={"source": "nyc_tlc_zone_lookup"},
        )
        trips_res = ingest_file_to_bronze(
            con,
            dataset="yellow_trips",
            source_path=trips_file,
            table_name="raw_yellow_trips",
            file_format="parquet",
            force=force,
            metadata={
                "month_label": effective_month_label,
                "month_start": effective_month_start,
                "month_end": effective_month_end,
            },
        )
    finally:
        con.close()

    return {"taxi_zones": zones_res, "yellow_trips": trips_res}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Idempotent Bronze ingestion for NYC TLC Yellow Taxi Lakehouse."
    )
    parser.add_argument(
        "--force", action="store_true", help="Force re-ingestion even if SHA-256 matches."
    )
    parser.add_argument(
        "--force-download",
        action="store_true",
        help="Re-download source files from NYC TLC even if cached locally.",
    )
    parser.add_argument("--raw-dir", type=Path, default=DATA_RAW_DIR)
    parser.add_argument("--db-path", type=Path, default=DB_PATH)
    args = parser.parse_args(argv)

    results = run_ingestion(
        raw_dir=args.raw_dir,
        db_path=args.db_path,
        force=args.force,
        force_download=args.force_download,
    )
    for name, res in results.items():
        print(
            f"[{res.status}] {name}: {res.row_count:,} rows | "
            f"sha256={res.file_sha256[:12]}... | source={res.source_path}"
        )


if __name__ == "__main__":
    main()
