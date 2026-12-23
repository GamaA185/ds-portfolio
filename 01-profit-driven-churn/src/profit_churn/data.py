"""Ingestão de dados reais e construção do feature mart em DuckDB SQL."""

from __future__ import annotations

from pathlib import Path

import duckdb
import httpx
import pandas as pd

from profit_churn.config import PathsConfig

DATA_URLS: tuple[str, ...] = (
    "https://raw.githubusercontent.com/IBM/telco-customer-churn-on-icp4d/master/data/Telco-Customer-Churn.csv",
    "https://raw.githubusercontent.com/plotly/datasets/master/telco-customer-churn-by-IBM.csv",
)

REQUIRED_RAW_COLUMNS = {"customerID", "tenure", "MonthlyCharges", "TotalCharges", "Churn"}


def download_raw_data(dest_path: Path, force: bool = False) -> Path:
    """Baixa o dataset público IBM Telco Customer Churn com fallback automático."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    if dest_path.exists() and not force:
        _validate_raw_csv(dest_path)
        return dest_path

    last_error: Exception | None = None
    for url in DATA_URLS:
        try:
            with httpx.Client(timeout=30.0, follow_redirects=True) as client:
                response = client.get(url)
                response.raise_for_status()
            dest_path.write_bytes(response.content)
            _validate_raw_csv(dest_path)
            return dest_path
        except Exception as exc:
            last_error = exc

    raise RuntimeError(
        f"Não foi possível baixar o dataset de nenhuma das URLs configuradas: {last_error}"
    )


def _validate_raw_csv(csv_path: Path) -> None:
    sample = pd.read_csv(csv_path, nrows=5)
    missing = REQUIRED_RAW_COLUMNS - set(sample.columns)
    if missing:
        raise ValueError(f"CSV inválido em {csv_path}. Colunas ausentes: {sorted(missing)}")


def build_duckdb_mart(
    raw_csv_path: Path,
    db_path: Path,
    parquet_path: Path,
    sql_dir: Path | None = None,
) -> dict[str, float | int]:
    """Executa as queries SQL no DuckDB, valida qualidade e exporta o Parquet."""
    paths = PathsConfig()
    sql_root = sql_dir or paths.sql_dir
    db_path.parent.mkdir(parents=True, exist_ok=True)
    parquet_path.parent.mkdir(parents=True, exist_ok=True)

    clean_sql = (sql_root / "01_clean_customers.sql").read_text(encoding="utf-8")
    feature_sql = (sql_root / "02_feature_mart.sql").read_text(encoding="utf-8")

    csv_posix = raw_csv_path.resolve().as_posix().replace("'", "''")
    parquet_posix = parquet_path.resolve().as_posix().replace("'", "''")
    clean_sql_rendered = clean_sql.replace("{{RAW_CSV_PATH}}", csv_posix)

    con = duckdb.connect(str(db_path))
    try:
        con.execute(clean_sql_rendered)
        con.execute(feature_sql)

        row = con.execute(
            """
            SELECT
                COUNT(*) AS total_rows,
                SUM(CASE WHEN total_charges IS NULL THEN 1 ELSE 0 END) AS null_total_charges,
                SUM(CASE WHEN churn IS NULL THEN 1 ELSE 0 END) AS null_churn,
                AVG(churn) AS churn_rate
            FROM customer_features
            """
        ).fetchone()
        assert row is not None
        total_rows, null_total_charges, null_churn, churn_rate = row
        if null_total_charges > 0 or null_churn > 0:
            raise ValueError(
                f"Falha de qualidade: null_total_charges={null_total_charges}, "
                f"null_churn={null_churn}"
            )

        con.execute(f"COPY customer_features TO '{parquet_posix}' (FORMAT PARQUET);")
        return {
            "total_rows": int(total_rows),
            "churn_rate": round(float(churn_rate), 4),
        }
    finally:
        con.close()


def query_segment_summary(db_path: Path, sql_dir: Path | None = None) -> pd.DataFrame:
    """Consulta o resumo de segmentos de risco diretamente no DuckDB."""
    paths = PathsConfig()
    sql_root = sql_dir or paths.sql_dir
    query = (sql_root / "03_segment_summary.sql").read_text(encoding="utf-8")
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        return con.execute(query).df()
    finally:
        con.close()


def main() -> None:
    paths = PathsConfig()
    print(f"Baixando/validando dataset em {paths.raw_csv_path}...")
    download_raw_data(paths.raw_csv_path)
    print(f"Construindo mart analítico DuckDB em {paths.duckdb_path}...")
    summary = build_duckdb_mart(
        raw_csv_path=paths.raw_csv_path,
        db_path=paths.duckdb_path,
        parquet_path=paths.features_parquet_path,
        sql_dir=paths.sql_dir,
    )
    print(
        f"Concluído! Registros: {summary['total_rows']} | "
        f"Taxa de Churn: {summary['churn_rate'] * 100:.2f}%"
    )


if __name__ == "__main__":
    main()
