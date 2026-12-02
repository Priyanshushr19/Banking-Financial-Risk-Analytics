"""
Phase 4 SQL Execution & Independent Validation Runner
=====================================================
Connects read-only to `data/database/credit_risk.duckdb`, executes every
annotated query in `sql/phase4/*.sql`, writes CSV outputs to
`reports/analysis/results/`, performs independent post-run validations, and
generates `reports/analysis/phase4_execution_summary.md`.

Usage:
    python src/analysis/run_phase4_sql.py
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "database" / "credit_risk.duckdb"
SQL_DIR = PROJECT_ROOT / "sql" / "phase4"
RESULTS_DIR = PROJECT_ROOT / "reports" / "analysis" / "results"
SUMMARY_PATH = PROJECT_ROOT / "reports" / "analysis" / "phase4_execution_summary.md"

QUERY_HEADER_RE = re.compile(r"^--\s*@query_id:\s*(\S+)\s*$", re.MULTILINE)


@dataclass
class SqlQuerySpec:
    file_name: str
    query_id: str
    output_csv: str
    business_question: str
    sql: str


def parse_sql_file(sql_path: Path) -> list[SqlQuerySpec]:
    """Parse `-- @query_id:` annotated SQL blocks from a .sql file."""
    text = sql_path.read_text(encoding="utf-8")
    matches = list(QUERY_HEADER_RE.finditer(text))
    specs: list[SqlQuerySpec] = []
    for i, m in enumerate(matches):
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        block = text[start:end].strip()

        qid = m.group(1).strip()
        out_m = re.search(r"^--\s*@output_csv:\s*(\S+)\s*$", block, re.MULTILINE)
        bq_m = re.search(r"^--\s*Business Question:\s*(.+)$", block, re.MULTILINE)
        output_csv = out_m.group(1).strip() if out_m else f"{qid.lower()}.csv"
        business_question = bq_m.group(1).strip() if bq_m else ""

        # Strip leading comment lines for clean SQL execution
        sql_lines = [ln for ln in block.splitlines() if not ln.strip().startswith("--")]
        sql = "\n".join(sql_lines).strip().rstrip(";")
        specs.append(
            SqlQuerySpec(
                file_name=sql_path.name,
                query_id=qid,
                output_csv=output_csv,
                business_question=business_question,
                sql=sql,
            )
        )
    return specs


def validate_outputs(con: duckdb.DuckDBPyConnection, results_map: dict[str, pd.DataFrame]) -> list[dict[str, str]]:
    """Run Step 4 independent validations across executed query outputs."""
    checks: list[dict[str, str]] = []

    def add(name: str, passed: bool, detail: str) -> None:
        checks.append({"check": name, "status": "PASS" if passed else "FAIL", "detail": detail})

    # 1. Baseline check
    b_df = results_map["A1_1_portfolio_baseline"]
    total_apps = int(b_df["total_applicants"].iloc[0])
    total_def = int(b_df["default_count"].iloc[0])
    add(
        "Portfolio baseline exact reconciliation",
        total_apps == 307511 and total_def == 24825,
        f"applicants={total_apps:,}, defaults={total_def:,}, rate={b_df['portfolio_default_rate_pct'].iloc[0]}%",
    )

    # 2. All full-portfolio single-dimension breakdowns sum to 307,511 and 24,825
    full_portfolio_queries = [
        "A1_2_default_by_contract_type",
        "A1_3_default_by_gender",
        "A1_4_default_by_income_type",
        "A1_5_default_by_education",
        "A1_6_default_by_family_status",
        "A1_7_default_by_organization_type",
        "A2_2_risk_by_income_tier",
        "A2_4_risk_by_goods_to_credit_band",
        "A3_3_ext_score_combination_availability",
        "A5_1_installment_behavior_summary",
        "A5_2_pos_delinquency_vs_target",
        "A5_3_credit_card_utilization_and_dpd",
        "A5_4_repayment_tier_summary",
        "A7_2_multi_dimensional_risk_matrix",
    ]
    for qid in full_portfolio_queries:
        df = results_map[qid]
        s_cnt = int(df["applicant_count"].sum())
        s_def = int(df["default_count"].sum())
        add(
            f"Full-cohort partition sum: {qid}",
            s_cnt == 307511 and s_def == 24825,
            f"sum_applicants={s_cnt:,}, sum_defaults={s_def:,}",
        )

    # 3. Multi-axis queries sum to 307,511 per axis
    for qid, axis_col in [
        ("A2_3_risk_by_affordability_tiers", "dimension"),
        ("A4_3_applicant_prev_history_vs_target", "analysis_axis"),
        ("A6_3_active_leverage_and_multi_accounts", "analysis_axis"),
        ("A7_1_single_dimension_segment_profiles", "dimension"),
    ]:
        df = results_map[qid]
        bad_axes = []
        for axis, grp in df.groupby(axis_col):
            if int(grp["applicant_count"].sum()) != 307511 or int(grp["default_count"].sum()) != 24825:
                bad_axes.append((axis, int(grp["applicant_count"].sum()), int(grp["default_count"].sum())))
        add(
            f"Multi-axis partition sums: {qid}",
            len(bad_axes) == 0,
            f"axes={df[axis_col].nunique()}, mismatches={bad_axes}",
        )

    # 4. External score 307,511 per source check
    a32 = results_map["A3_2_risk_by_ext_score_bands"]
    ext_sums = a32.groupby("source_col")[["applicant_count", "default_count"]].sum()
    ok_ext = all((r["applicant_count"] == 307511 and r["default_count"] == 24825) for _, r in ext_sums.iterrows())
    add("EXT_SOURCE 1/2/3 band totals = 307,511 each", ok_ext, str(ext_sums.to_dict("index")))

    # 5. Independent SQL validation query V1
    v1 = results_map["V1_independent_reconciliation_checks"]
    all_v1_pass = bool((v1["status"] == "PASS").all())
    add("V1 view & bureau strictness SQL checks", all_v1_pass, f"{(v1['status']=='PASS').sum()}/{len(v1)} PASS")

    # 6. Second independent cross-check: direct table query for A6_1 Active credit sum & debt vs agg_bureau_behavior
    a61 = results_map["A6_1_bureau_status_and_temporal_audit"]
    sum_strict_accounts = int(a61["strict_pre_app_accounts"].sum())
    sum_excluded_accounts = int(a61["excluded_temporal_accounts"].sum())
    agg_sum = int(con.execute("SELECT SUM(bureau_total_credits) FROM agg_bureau_behavior").fetchone()[0])
    add(
        "Cross-check strict bureau accounts (fact vs agg)",
        sum_strict_accounts == agg_sum and sum_excluded_accounts == 504,
        f"strict={sum_strict_accounts:,}, agg_sum={agg_sum:,}, excluded_temporal={sum_excluded_accounts}",
    )

    return checks


def write_execution_summary(
    exec_rows: list[dict[str, Any]],
    validation_checks: list[dict[str, str]],
    total_sec: float,
) -> None:
    """Write reports/analysis/phase4_execution_summary.md."""
    succ = sum(1 for r in exec_rows if r["status"] == "SUCCESS")
    fail = sum(1 for r in exec_rows if r["status"] == "FAILED")
    val_pass = sum(1 for c in validation_checks if c["status"] == "PASS")
    val_fail = sum(1 for c in validation_checks if c["status"] == "FAIL")

    lines = [
        "# Phase 4 SQL Execution & Validation Summary",
        "",
        f"- **Database:** `data/database/credit_risk.duckdb` (read-only)",
        f"- **Total Execution Runtime:** {total_sec:.2f} seconds",
        f"- **Queries Executed:** {len(exec_rows)} (Success: {succ}, Failed: {fail})",
        f"- **Independent Validation Checks:** {len(validation_checks)} (PASS: {val_pass}, FAIL: {val_fail})",
        "",
        "## 1. Query Execution Log",
        "",
        "| Query ID | SQL File | Output CSV | Rows | Cols | Time (ms) | Status |",
        "| --- | --- | --- | ---: | ---: | ---: | --- |",
    ]
    for r in exec_rows:
        lines.append(
            f"| `{r['query_id']}` | `{r['file_name']}` | `{r['output_csv']}` | "
            f"{r['rows']:,} | {r['cols']} | {r['elapsed_ms']:.2f} | **{r['status']}** |"
        )

    lines.extend(
        [
            "",
            "## 2. Independent Validation Results",
            "",
            "| Validation Check | Status | Details |",
            "| --- | --- | --- |",
        ]
    )
    for c in validation_checks:
        lines.append(f"| {c['check']} | **{c['status']}** | {c['detail']} |")

    lines.extend(
        [
            "",
            "## 3. Analytical Limitations",
            "",
            "- Observational relationships in historical lending data show correlation, not causation (e.g., approved applicants underwent historical underwriting selection).",
            "- Credit card behavioral history covers `28.26%` (`86,905`) of applicants; active bureau leverage covers `65.98%` (`202,899`) with valid non-null debt and positive credit sums.",
            "- `EXT_SOURCE_1/2/3` are normalized external scores with undocumented vendor methodology (missingness: `56.38%`, `0.21%`, `19.83%`).",
            "- `TARGET` measures early payment difficulty on a sampled Home Credit portfolio and is not generalizable to other banking markets or geographies.",
            "",
        ]
    )
    SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY_PATH.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    t_start = time.perf_counter()
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database not found: {DB_PATH}")
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    sql_files = sorted(SQL_DIR.glob("*.sql"))
    if not sql_files:
        raise FileNotFoundError(f"No .sql files found in {SQL_DIR}")

    con = duckdb.connect(database=str(DB_PATH), read_only=True)
    con.execute("SET memory_limit='2GB'; SET threads=4;")

    exec_rows: list[dict[str, Any]] = []
    results_map: dict[str, pd.DataFrame] = {}

    for sql_file in sql_files:
        specs = parse_sql_file(sql_file)
        for spec in specs:
            t0 = time.perf_counter()
            try:
                df = con.execute(spec.sql).fetchdf()
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                out_path = RESULTS_DIR / spec.output_csv
                df.to_csv(out_path, index=False)
                results_map[spec.query_id] = df
                exec_rows.append(
                    {
                        "query_id": spec.query_id,
                        "file_name": spec.file_name,
                        "output_csv": spec.output_csv,
                        "rows": len(df),
                        "cols": len(df.columns),
                        "elapsed_ms": elapsed_ms,
                        "status": "SUCCESS",
                    }
                )
                print(f"[PASS] {spec.query_id}: {len(df)}x{len(df.columns)} in {elapsed_ms:.1f}ms -> {spec.output_csv}", flush=True)
            except Exception as exc:
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                exec_rows.append(
                    {
                        "query_id": spec.query_id,
                        "file_name": spec.file_name,
                        "output_csv": spec.output_csv,
                        "rows": 0,
                        "cols": 0,
                        "elapsed_ms": elapsed_ms,
                        "status": "FAILED",
                    }
                )
                print(f"[FAIL] {spec.query_id}: {exc}", flush=True)
                raise

    validation_checks = validate_outputs(con, results_map)
    con.close()

    total_sec = time.perf_counter() - t_start
    write_execution_summary(exec_rows, validation_checks, total_sec)

    if any(c["status"] == "FAIL" for c in validation_checks):
        failed = [c for c in validation_checks if c["status"] == "FAIL"]
        raise RuntimeError(f"Phase 4 validations failed: {failed}")

    print(f"\nAll {len(exec_rows)} queries and {len(validation_checks)} validations PASSED in {total_sec:.2f}s.", flush=True)


if __name__ == "__main__":
    main()
