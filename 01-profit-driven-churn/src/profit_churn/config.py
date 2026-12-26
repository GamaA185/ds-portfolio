"""Configurações de caminhos e economia de retenção."""

from __future__ import annotations

import os
from pathlib import Path

from pydantic import BaseModel, Field

_PACKAGE_ROOT = Path(__file__).resolve().parents[2]


def _default_root_dir() -> Path:
    env_root = os.environ.get("PROFIT_CHURN_ROOT")
    if env_root:
        return Path(env_root)
    return _PACKAGE_ROOT


class PathsConfig(BaseModel):
    root_dir: Path = Field(default_factory=_default_root_dir)

    @property
    def sql_dir(self) -> Path:
        candidate = self.root_dir / "sql"
        if candidate.exists():
            return candidate
        return _PACKAGE_ROOT / "sql"

    @property
    def raw_csv_path(self) -> Path:
        return self.root_dir / "data" / "raw" / "telco_churn.csv"

    @property
    def duckdb_path(self) -> Path:
        return self.root_dir / "data" / "processed" / "churn.duckdb"

    @property
    def features_parquet_path(self) -> Path:
        return self.root_dir / "data" / "processed" / "customer_features.parquet"

    @property
    def artifacts_dir(self) -> Path:
        return self.root_dir / "artifacts"


class RetentionEconomics(BaseModel):
    """Parâmetros econômicos de uma campanha de retenção."""

    horizon_months: int = Field(default=12, ge=1, le=36)
    gross_margin: float = Field(default=0.70, gt=0.0, le=1.0)
    save_rate: float = Field(default=0.35, ge=0.0, le=1.0)
    loyal_take_rate: float = Field(default=0.50, ge=0.0, le=1.0)
    offer_discount_pct: float = Field(default=0.20, ge=0.0, le=1.0)
    offer_months: int = Field(default=3, ge=1, le=12)
    contact_cost: float = Field(default=5.0, ge=0.0)
