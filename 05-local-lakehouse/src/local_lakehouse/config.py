"""Centralized paths and dataset configuration for the Local Lakehouse."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
DATA_RAW_DIR = DATA_DIR / "raw"
DATA_PROCESSED_DIR = DATA_DIR / "processed"
LAKEHOUSE_DIR = DATA_DIR / "lakehouse"
MODELS_DIR = PROJECT_ROOT / "models"
CONTRACTS_DIR = PROJECT_ROOT / "contracts"
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"

DB_PATH = DATA_PROCESSED_DIR / "lakehouse.duckdb"
QUALITY_CONTRACT_PATH = CONTRACTS_DIR / "quality_rules.yaml"
LINEAGE_ARTIFACT_PATH = ARTIFACTS_DIR / "lineage.json"
QUALITY_REPORT_PATH = ARTIFACTS_DIR / "quality_report.json"
METRICS_ARTIFACT_PATH = ARTIFACTS_DIR / "lakehouse_metrics.json"


def get_project_root() -> Path:
    """Resolve project root dynamically, honoring LAKEHOUSE_ROOT if set."""
    env_root = os.environ.get("LAKEHOUSE_ROOT")
    return Path(env_root) if env_root else PROJECT_ROOT


def get_lakehouse_dir() -> Path:
    return get_project_root() / "data" / "lakehouse"


def get_artifacts_dir() -> Path:
    return get_project_root() / "artifacts"


def get_db_path() -> Path:
    return get_project_root() / "data" / "processed" / "lakehouse.duckdb"


@dataclass(frozen=True)
class TripDatasetCandidate:
    month_label: str
    filename: str
    url: str
    month_start: str
    month_end: str


TRIP_DATASET_CANDIDATES: tuple[TripDatasetCandidate, ...] = (
    TripDatasetCandidate(
        month_label="2024-01",
        filename="yellow_tripdata_2024-01.parquet",
        url="https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-01.parquet",
        month_start="2024-01-01 00:00:00",
        month_end="2024-02-01 00:00:00",
    ),
    TripDatasetCandidate(
        month_label="2023-12",
        filename="yellow_tripdata_2023-12.parquet",
        url="https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2023-12.parquet",
        month_start="2023-12-01 00:00:00",
        month_end="2024-01-01 00:00:00",
    ),
    TripDatasetCandidate(
        month_label="2024-02",
        filename="yellow_tripdata_2024-02.parquet",
        url="https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-02.parquet",
        month_start="2024-02-01 00:00:00",
        month_end="2024-03-01 00:00:00",
    ),
)

TAXI_ZONE_FILENAME = "taxi_zone_lookup.csv"
TAXI_ZONE_URL = "https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv"
