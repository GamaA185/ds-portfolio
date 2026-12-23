"""Real macro data ingestion from BCB SGS REST API and DuckDB SQL feature mart builder."""

from __future__ import annotations

import logging
import time
from pathlib import Path

import duckdb
import httpx
import pandas as pd

from macro_nowcast.config import (
    BCB_DATE_CHUNKS,
    BCB_SERIES,
    BCB_SGS_URL_TEMPLATE,
    DATA_PROCESSED_DIR,
    DATA_RAW_DIR,
    DUCKDB_PATH,
    FEATURES_PARQUET_PATH,
    RAW_CSV_PATH,
    SQL_DIR,
    SeriesSpec,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger(__name__)


def fetch_bcb_series_chunk(
    client: httpx.Client,
    code: str,
    start: str,
    end: str,
    max_retries: int = 3,
) -> list[dict[str, str]]:
    """Fetch a single <=10-year chunk from the BCB SGS REST API with retry backoff."""
    url = BCB_SGS_URL_TEMPLATE.format(code=code, start=start, end=end)
    last_exc: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            response = client.get(url)
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, list):
                raise ValueError(f"Unexpected payload type for series {code}: {type(payload)}")
            return payload
        except (httpx.HTTPError, ValueError) as exc:
            last_exc = exc
            if attempt < max_retries:
                sleep_s = 1.5 * attempt
                logger.warning(
                    "Attempt %d/%d failed for series %s (%s-%s): %s. Retrying in %.1fs...",
                    attempt,
                    max_retries,
                    code,
                    start,
                    end,
                    exc,
                    sleep_s,
                )
                time.sleep(sleep_s)
    raise RuntimeError(
        f"Failed to fetch BCB series {code} ({start} to {end}) after {max_retries} attempts"
    ) from last_exc


def fetch_all_bcb_series(
    series_list: list[SeriesSpec] | None = None,
    date_chunks: list[tuple[str, str]] | None = None,
    raw_csv_path: Path | None = None,
) -> pd.DataFrame:
    """Fetch all configured BCB SGS series across date chunks and deduplicate by date."""
    series_list = series_list or BCB_SERIES
    date_chunks = date_chunks or BCB_DATE_CHUNKS

    rows: list[dict[str, object]] = []
    headers = {"User-Agent": "brazil-macro-nowcast/0.1 (portfolio-research)"}

    with httpx.Client(timeout=30.0, headers=headers, follow_redirects=True) as client:
        for spec in series_list:
            series_records: list[dict[str, str]] = []
            try:
                for start, end in date_chunks:
                    chunk = fetch_bcb_series_chunk(client, spec.code, start, end)
                    series_records.extend(chunk)
                    logger.info(
                        "Fetched %d records for %s (%s) [%s -> %s]",
                        len(chunk),
                        spec.name,
                        spec.code,
                        start,
                        end,
                    )
            except Exception as exc:
                if spec.required:
                    raise
                logger.warning(
                    "Optional series %s (%s) failed (%s); continuing with graceful fallback.",
                    spec.name,
                    spec.code,
                    exc,
                )
                continue

            for rec in series_records:
                raw_date = rec.get("data")
                raw_val = rec.get("valor")
                if raw_date is None or raw_val in (None, ""):
                    continue
                rows.append(
                    {
                        "series_code": spec.code,
                        "series_name": spec.name,
                        "ref_date": pd.to_datetime(raw_date, format="%d/%m/%Y").date(),
                        "value": float(str(raw_val).replace(",", ".")),
                    }
                )

    if not rows:
        raise RuntimeError("No records were fetched from BCB SGS API.")

    raw_df = pd.DataFrame(rows)
    raw_df = (
        raw_df.sort_values(["series_code", "ref_date"])
        .drop_duplicates(subset=["series_code", "ref_date"], keep="last")
        .reset_index(drop=True)
    )

    if raw_csv_path is not None:
        raw_csv_path.parent.mkdir(parents=True, exist_ok=True)
        raw_df.to_csv(raw_csv_path, index=False)
        logger.info("Saved raw BCB dataset to %s (%d rows)", raw_csv_path, len(raw_df))

    return raw_df


def build_duckdb_mart(
    raw_df: pd.DataFrame,
    duckdb_path: Path = DUCKDB_PATH,
    parquet_path: Path = FEATURES_PARQUET_PATH,
    sql_dir: Path = SQL_DIR,
) -> dict[str, object]:
    """Build DuckDB database and strictly backward-looking feature mart from SQL files."""
    duckdb_path.parent.mkdir(parents=True, exist_ok=True)
    parquet_path.parent.mkdir(parents=True, exist_ok=True)

    sql_files = [
        sql_dir / "01_clean_series.sql",
        sql_dir / "02_feature_mart.sql",
        sql_dir / "03_macro_summary.sql",
    ]
    for path in sql_files:
        if not path.exists():
            raise FileNotFoundError(f"Missing required SQL file: {path}")

    con = duckdb.connect(str(duckdb_path))
    try:
        con.register("raw_bcb_df", raw_df)
        con.execute(
            """
            CREATE OR REPLACE TABLE raw_bcb_series AS
            SELECT
                CAST(series_code AS VARCHAR) AS series_code,
                CAST(series_name AS VARCHAR) AS series_name,
                CAST(ref_date AS DATE) AS ref_date,
                CAST(value AS DOUBLE) AS value
            FROM raw_bcb_df
            """
        )

        for sql_file in sql_files:
            query = sql_file.read_text(encoding="utf-8")
            con.execute(query)
            logger.info("Executed SQL script: %s", sql_file.name)

        mart_df = con.execute("SELECT * FROM macro_feature_mart ORDER BY ref_date").df()
        mart_df.to_parquet(parquet_path, index=False)

        clean_bounds = con.execute(
            "SELECT MIN(ref_date), MAX(ref_date), COUNT(*) FROM clean_macro_monthly"
        ).fetchone()
        forecast_date = con.execute(
            "SELECT MAX(ref_date) FROM macro_feature_mart WHERE is_forecast_target = TRUE"
        ).fetchone()[0]
    finally:
        con.close()

    summary = {
        "raw_rows": int(len(raw_df)),
        "clean_months": int(clean_bounds[2]),
        "clean_start_date": str(clean_bounds[0]),
        "clean_end_date": str(clean_bounds[1]),
        "feature_mart_rows": int(len(mart_df)),
        "forecast_target_date": str(forecast_date),
        "duckdb_path": str(duckdb_path),
        "parquet_path": str(parquet_path),
    }
    logger.info(
        "DuckDB mart ready: %d clean months (%s to %s), %d feature rows, next forecast=%s",
        summary["clean_months"],
        summary["clean_start_date"],
        summary["clean_end_date"],
        summary["feature_mart_rows"],
        summary["forecast_target_date"],
    )
    return summary


def main() -> None:
    """CLI entry point for `macro-data`."""
    DATA_RAW_DIR.mkdir(parents=True, exist_ok=True)
    DATA_PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    raw_df = fetch_all_bcb_series(raw_csv_path=RAW_CSV_PATH)
    build_duckdb_mart(raw_df=raw_df, duckdb_path=DUCKDB_PATH, parquet_path=FEATURES_PARQUET_PATH)


if __name__ == "__main__":
    main()
