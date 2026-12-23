"""Configurações centralizadas de caminhos e parâmetros."""

from pathlib import Path

from pydantic import BaseModel, Field


class PathsConfig(BaseModel):
    root_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[2])

    @property
    def data_raw_dir(self) -> Path:
        return self.root_dir / "data" / "raw"

    @property
    def data_processed_dir(self) -> Path:
        return self.root_dir / "data" / "processed"

    @property
    def artifacts_dir(self) -> Path:
        return self.root_dir / "artifacts"
