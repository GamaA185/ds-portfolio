"""Central configuration for paths, BCB SGS series, and modeling parameters."""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

from pydantic import BaseModel

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_RAW_DIR = PROJECT_ROOT / "data" / "raw"
DATA_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
SQL_DIR = PROJECT_ROOT / "sql"

RAW_CSV_PATH = DATA_RAW_DIR / "bcb_sgs_raw.csv"
DUCKDB_PATH = DATA_PROCESSED_DIR / "macro.duckdb"
FEATURES_PARQUET_PATH = DATA_PROCESSED_DIR / "macro_features.parquet"

METRICS_JSON_PATH = ARTIFACTS_DIR / "metrics.json"
BACKTEST_PARQUET_PATH = ARTIFACTS_DIR / "backtest.parquet"
LATEST_FORECAST_JSON_PATH = ARTIFACTS_DIR / "latest_forecast.json"
CHAMPION_MODEL_PATH = ARTIFACTS_DIR / "champion_model.joblib"


def get_project_root() -> Path:
    """Resolve project root dynamically, honoring MACRO_NOWCAST_ROOT if set."""
    env_root = os.environ.get("MACRO_NOWCAST_ROOT")
    return Path(env_root) if env_root else PROJECT_ROOT


def get_data_processed_dir() -> Path:
    return get_project_root() / "data" / "processed"


def get_artifacts_dir() -> Path:
    return get_project_root() / "artifacts"


def get_duckdb_path() -> Path:
    return get_data_processed_dir() / "macro.duckdb"


class SeriesSpec(BaseModel):
    code: str
    name: str
    description: str
    required: bool = False


BCB_SERIES: list[SeriesSpec] = [
    SeriesSpec(code="433", name="ipca", description="IPCA mensal (%)", required=True),
    SeriesSpec(code="4390", name="selic", description="Selic acumulada no mês (%)"),
    SeriesSpec(code="3698", name="fx_usd", description="Taxa de câmbio USD/BRL mensal"),
    SeriesSpec(code="189", name="igpm", description="IGP-M mensal (%)"),
    SeriesSpec(code="24363", name="ibc_br", description="IBC-Br atividade econômica mensal"),
]


def build_bcb_date_chunks(
    start_year: int = 2010,
    end_date: date | None = None,
) -> list[tuple[str, str]]:
    """Build contiguous <=10-year (dd/mm/yyyy) date chunks for BCB SGS API up to end_date."""
    effective_end = end_date or date.today()
    first_day = date(start_year, 1, 1)
    if effective_end < first_day:
        raise ValueError(f"end_date ({effective_end}) must be >= {first_day}")

    chunks: list[tuple[str, str]] = []
    chunk_start_year = start_year
    while chunk_start_year <= effective_end.year:
        chunk_start = date(chunk_start_year, 1, 1)
        chunk_end_year = min(chunk_start_year + 9, effective_end.year)
        chunk_end = min(date(chunk_end_year, 12, 31), effective_end)
        chunks.append((chunk_start.strftime("%d/%m/%Y"), chunk_end.strftime("%d/%m/%Y")))
        chunk_start_year = chunk_end_year + 1
    return chunks


# BCB SGS API limits date range requests to <= 10 years per call
BCB_DATE_CHUNKS: list[tuple[str, str]] = build_bcb_date_chunks()

BCB_SGS_URL_TEMPLATE = (
    "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{code}/dados"
    "?formato=json&dataInicial={start}&dataFinal={end}"
)

TARGET_COL = "target_ipca"

FEATURE_COLS: list[str] = [
    "ipca_lag_1",
    "ipca_lag_2",
    "ipca_lag_3",
    "ipca_lag_6",
    "ipca_lag_12",
    "selic_lag_1",
    "selic_lag_2",
    "selic_lag_3",
    "fx_usd_lag_1",
    "fx_usd_lag_2",
    "fx_usd_lag_3",
    "fx_mom_lag_1",
    "igpm_lag_1",
    "igpm_lag_2",
    "igpm_lag_3",
    "ibc_br_lag_1",
    "ibc_br_lag_2",
    "ibc_br_lag_3",
    "ipca_roll_mean_3m",
    "ipca_roll_std_3m",
    "ipca_roll_mean_6m",
    "ipca_roll_std_6m",
    "ipca_roll_mean_12m",
    "ipca_roll_std_12m",
    "ipca_acc_12m_lag_1",
    "igpm_roll_mean_3m",
    "selic_roll_mean_3m",
    "month_sin",
    "month_cos",
]

BACKTEST_HORIZON = 36
CONFORMAL_BURNIN = 12
MIN_TRAIN_SIZE = 48
