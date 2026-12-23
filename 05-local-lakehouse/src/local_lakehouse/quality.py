"""Declarative Data Quality Contracts engine for the Local Lakehouse."""

from __future__ import annotations

import argparse
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import duckdb
import yaml
from pydantic import BaseModel

from local_lakehouse.config import DB_PATH, QUALITY_CONTRACT_PATH, QUALITY_REPORT_PATH


class QualityCheckResult(BaseModel):
    name: str
    category: str
    table: str
    passed: bool
    observed_value: Any
    expected: str
    details: str


class QuarantineReasonSummary(BaseModel):
    rejection_reason: str
    row_count: int
    share_of_quarantine: float
    share_of_bronze: float


class QualityReport(BaseModel):
    contract_name: str
    status: str
    generated_at: str
    total_checks: int
    passed_checks: int
    failed_checks: int
    row_conservation: dict[str, Any]
    quarantine_breakdown: list[QuarantineReasonSummary]
    checks: list[QualityCheckResult]


def load_quality_contract(contract_path: Path = QUALITY_CONTRACT_PATH) -> dict[str, Any]:
    with contract_path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def run_quality_checks(
    *,
    db_path: Path = DB_PATH,
    contract_path: Path = QUALITY_CONTRACT_PATH,
    report_path: Path | None = QUALITY_REPORT_PATH,
    con: duckdb.DuckDBPyConnection | None = None,
) -> QualityReport:
    """Evaluate all declarative quality rules against DuckDB tables."""
    contract = load_quality_contract(contract_path)
    owns_connection = con is None
    conn = duckdb.connect(str(db_path), read_only=True) if con is None else con

    checks: list[QualityCheckResult] = []
    conservation_summary: dict[str, Any] = {}
    quarantine_breakdown: list[QuarantineReasonSummary] = []

    try:
        # 1. Completeness checks (zero nulls in critical columns)
        for rule in contract.get("completeness", []):
            table = rule["table"]
            for col in rule["columns"]:
                null_count = int(
                    conn.execute(f"SELECT COUNT(*) FROM {table} WHERE {col} IS NULL").fetchone()[0]
                )
                checks.append(
                    QualityCheckResult(
                        name=f"{rule['name']}__{col}",
                        category="completeness",
                        table=table,
                        passed=null_count == 0,
                        observed_value=null_count,
                        expected="0 nulls",
                        details=f"{table}.{col} has {null_count} NULL values",
                    )
                )

        # 2. Uniqueness checks
        for rule in contract.get("uniqueness", []):
            table = rule["table"]
            col = rule["column"]
            total_rows, distinct_rows = conn.execute(
                f"SELECT COUNT(*), COUNT(DISTINCT {col}) FROM {table}"
            ).fetchone()
            duplicates = int(total_rows) - int(distinct_rows)
            checks.append(
                QualityCheckResult(
                    name=rule["name"],
                    category="uniqueness",
                    table=table,
                    passed=duplicates == 0,
                    observed_value=duplicates,
                    expected="0 duplicates",
                    details=(
                        f"{table}.{col}: {total_rows} rows, {distinct_rows} distinct "
                        f"({duplicates} duplicates)"
                    ),
                )
            )

        # 3. Domain validity checks
        for rule in contract.get("domain_validity", []):
            table = rule["table"]
            condition = rule["condition"]
            violations = int(
                conn.execute(
                    f"SELECT COUNT(*) FROM {table} WHERE NOT ({condition}) OR ({condition}) IS NULL"
                ).fetchone()[0]
            )
            checks.append(
                QualityCheckResult(
                    name=rule["name"],
                    category="domain_validity",
                    table=table,
                    passed=violations == 0,
                    observed_value=violations,
                    expected=f"0 violations of ({condition})",
                    details=f"{table}: {violations} rows violate `{condition}`",
                )
            )

        # 4. Referential integrity checks
        for rule in contract.get("referential_integrity", []):
            table = rule["table"]
            col = rule["column"]
            ref_table = rule["ref_table"]
            ref_col = rule["ref_column"]
            orphans = int(
                conn.execute(
                    f"""
                    SELECT COUNT(*)
                    FROM {table} AS src
                    LEFT JOIN {ref_table} AS ref
                        ON src.{col} = ref.{ref_col}
                    WHERE ref.{ref_col} IS NULL
                    """
                ).fetchone()[0]
            )
            checks.append(
                QualityCheckResult(
                    name=rule["name"],
                    category="referential_integrity",
                    table=table,
                    passed=orphans == 0,
                    observed_value=orphans,
                    expected=f"0 orphan keys against {ref_table}.{ref_col}",
                    details=f"{table}.{col} -> {ref_table}.{ref_col}: {orphans} orphan rows",
                )
            )

        # 5. Row conservation check (Bronze == Silver Valid + Silver Quarantine)
        rc_rule = contract.get("row_conservation")
        if rc_rule:
            bronze_cnt = int(
                conn.execute(f"SELECT COUNT(*) FROM {rc_rule['bronze_table']}").fetchone()[0]
            )
            valid_cnt = int(
                conn.execute(f"SELECT COUNT(*) FROM {rc_rule['valid_table']}").fetchone()[0]
            )
            quarantine_cnt = int(
                conn.execute(f"SELECT COUNT(*) FROM {rc_rule['quarantine_table']}").fetchone()[0]
            )
            diff = bronze_cnt - (valid_cnt + quarantine_cnt)
            quarantine_rate = (quarantine_cnt / bronze_cnt) if bronze_cnt > 0 else 0.0
            conservation_summary = {
                "bronze_rows": bronze_cnt,
                "valid_rows": valid_cnt,
                "quarantine_rows": quarantine_cnt,
                "difference": diff,
                "conserved": diff == 0,
                "valid_rate": round((valid_cnt / bronze_cnt) if bronze_cnt > 0 else 0.0, 6),
                "quarantine_rate": round(quarantine_rate, 6),
            }
            checks.append(
                QualityCheckResult(
                    name=rc_rule["name"],
                    category="row_conservation",
                    table=rc_rule["bronze_table"],
                    passed=diff == 0,
                    observed_value=diff,
                    expected="bronze_rows == valid_rows + quarantine_rows (diff == 0)",
                    details=(
                        f"Bronze={bronze_cnt:,}, Valid={valid_cnt:,}, "
                        f"Quarantine={quarantine_cnt:,}, Diff={diff}"
                    ),
                )
            )

            # Quarantine breakdown by rejection_reason
            reason_rows = conn.execute(
                f"""
                SELECT rejection_reason, COUNT(*) AS cnt
                FROM {rc_rule["quarantine_table"]}
                GROUP BY rejection_reason
                ORDER BY cnt DESC
                """
            ).fetchall()
            for reason, cnt in reason_rows:
                cnt_int = int(cnt)
                quarantine_breakdown.append(
                    QuarantineReasonSummary(
                        rejection_reason=str(reason),
                        row_count=cnt_int,
                        share_of_quarantine=round(
                            (cnt_int / quarantine_cnt) if quarantine_cnt > 0 else 0.0, 6
                        ),
                        share_of_bronze=round((cnt_int / bronze_cnt) if bronze_cnt > 0 else 0.0, 6),
                    )
                )

        # 6. Quarantine guardrail check
        qg_rule = contract.get("quarantine_guardrail")
        if qg_rule:
            bronze_cnt = int(
                conn.execute(f"SELECT COUNT(*) FROM {qg_rule['bronze_table']}").fetchone()[0]
            )
            quarantine_cnt = int(
                conn.execute(f"SELECT COUNT(*) FROM {qg_rule['quarantine_table']}").fetchone()[0]
            )
            rate = (quarantine_cnt / bronze_cnt) if bronze_cnt > 0 else 0.0
            max_rate = float(qg_rule["max_quarantine_rate"])
            checks.append(
                QualityCheckResult(
                    name=qg_rule["name"],
                    category="quarantine_guardrail",
                    table=qg_rule["quarantine_table"],
                    passed=rate <= max_rate,
                    observed_value=round(rate, 6),
                    expected=f"quarantine_rate <= {max_rate:.2%}",
                    details=(
                        f"Quarantine rate is {rate:.2%} ({quarantine_cnt:,}/{bronze_cnt:,}), "
                        f"ceiling is {max_rate:.2%}"
                    ),
                )
            )
    finally:
        if owns_connection:
            conn.close()

    passed_count = sum(1 for c in checks if c.passed)
    failed_count = len(checks) - passed_count
    report = QualityReport(
        contract_name=str(contract.get("contract_name", "quality_contract")),
        status="PASS" if failed_count == 0 else "FAIL",
        generated_at=datetime.now(UTC).isoformat(),
        total_checks=len(checks),
        passed_checks=passed_count,
        failed_checks=failed_count,
        row_conservation=conservation_summary,
        quarantine_breakdown=quarantine_breakdown,
        checks=checks,
    )

    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")

    return report


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run Data Quality Contracts on Local Lakehouse.")
    parser.add_argument("--db-path", type=Path, default=DB_PATH)
    parser.add_argument("--contract-path", type=Path, default=QUALITY_CONTRACT_PATH)
    parser.add_argument("--report-path", type=Path, default=QUALITY_REPORT_PATH)
    args = parser.parse_args(argv)

    report = run_quality_checks(
        db_path=args.db_path,
        contract_path=args.contract_path,
        report_path=args.report_path,
    )
    print(
        f"[QUALITY {report.status}] {report.passed_checks}/{report.total_checks} checks passed | "
        f"report={args.report_path}"
    )
    if report.status != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
