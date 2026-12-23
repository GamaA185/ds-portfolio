"""Testes da camada de limpeza e engenharia de atributos em DuckDB SQL."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from profit_churn.data import build_duckdb_mart, query_segment_summary


def test_duckdb_mart_handles_blank_total_charges(tmp_path: Path) -> None:
    raw_csv = tmp_path / "sample_telco.csv"
    raw_csv.write_text(
        "\n".join(
            [
                "customerID,gender,SeniorCitizen,Partner,Dependents,tenure,PhoneService,"
                "MultipleLines,InternetService,OnlineSecurity,OnlineBackup,DeviceProtection,"
                "TechSupport,StreamingTV,StreamingMovies,Contract,PaperlessBilling,"
                "PaymentMethod,MonthlyCharges,TotalCharges,Churn",
                "0001-A,Female,0,Yes,No,0,Yes,No,DSL,Yes,No,No,Yes,No,No,Two year,No,"
                "Mailed check,50.0, ,No",
                "0002-B,Male,1,No,No,3,Yes,Yes,Fiber optic,No,No,No,No,Yes,Yes,"
                "Month-to-month,Yes,Electronic check,95.5,286.5,Yes",
            ]
        ),
        encoding="utf-8",
    )

    db_path = tmp_path / "test.duckdb"
    parquet_path = tmp_path / "features.parquet"

    summary = build_duckdb_mart(raw_csv, db_path, parquet_path)
    assert summary["total_rows"] == 2
    assert summary["churn_rate"] == 0.5

    df = pd.read_parquet(parquet_path).sort_values("customer_id").reset_index(drop=True)
    assert df.loc[0, "total_charges"] == 0.0
    assert df.loc[0, "num_addon_services"] == 2
    assert df.loc[0, "has_fiber_no_support"] == 0
    assert df.loc[1, "has_fiber_no_support"] == 1
    assert df.loc[1, "is_month_to_month"] == 1
    assert df.loc[1, "tenure_bucket"] == "0-6m"

    seg_df = query_segment_summary(db_path)
    assert len(seg_df) == 2
    assert set(seg_df.columns) >= {"contract", "tenure_bucket", "churn_rate_pct"}
