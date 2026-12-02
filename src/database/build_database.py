"""
Phase 3 DuckDB Database Architecture Builder, Validator & Benchmarker
=====================================================================
Builds the analytical DuckDB database at `data/database/credit_risk.duckdb`
from the approved Phase 2 Parquet files in `data/processed/`, defines
explicit primary/foreign keys, creates justified ART indexes, constructs
reusable business views, validates data integrity against source Parquets,
and executes representative SQL performance benchmarks.

Usage:
    python src/database/build_database.py
    python src/database/build_database.py --skip-benchmarks
"""

from __future__ import annotations

import argparse
import shutil
import time
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
DATABASE_PATH = PROJECT_ROOT / "data" / "database" / "credit_risk.duckdb"
REPORTS_DIR = PROJECT_ROOT / "reports" / "database"

PARQUET_SOURCES = {
    "fact_applications": PROCESSED_DIR / "application_clean.parquet",
    "fact_bureau_accounts": PROCESSED_DIR / "bureau_clean.parquet",
    "fact_previous_applications": PROCESSED_DIR / "previous_application_clean.parquet",
    "agg_installment_behavior": PROCESSED_DIR / "installment_features.parquet",
    "agg_pos_behavior": PROCESSED_DIR / "pos_cash_features.parquet",
    "agg_credit_card_behavior": PROCESSED_DIR / "credit_card_features.parquet",
    "agg_bureau_behavior": PROCESSED_DIR / "bureau_features.parquet",
}

# Exact integer-count columns stored as DOUBLE in Parquet (due to DuckDB SUM() widening)
# that should be typed as BIGINT in DuckDB analytical tables after verifying 0 fractional loss.
INT_CAST_OVERRIDES: dict[str, set[str]] = {
    "agg_installment_behavior": {
        "raw_payment_transactions_count",
        "split_installment_count",
        "fully_paid_installments_count",
        "partially_paid_installments_count",
        "unpaid_or_missing_installments_count",
        "overpaid_installments_count",
        "underpayment_count",
    },
    "agg_bureau_behavior": {
        "bureau_active_credits",
        "bureau_closed_credits",
        "bureau_overdue_credits_count",
        "bureau_total_prolongations",
        "bb_total_months_observed",
        "bb_total_dpd_months",
        "bb_total_severe_dpd_months",
    },
}

PK_MAP = {
    "fact_applications": "SK_ID_CURR",
    "fact_bureau_accounts": "SK_ID_BUREAU",
    "fact_previous_applications": "SK_ID_PREV",
    "agg_installment_behavior": "SK_ID_CURR",
    "agg_pos_behavior": "SK_ID_CURR",
    "agg_credit_card_behavior": "SK_ID_CURR",
    "agg_bureau_behavior": "SK_ID_CURR",
}


def _sql_path(path: Path) -> str:
    return str(path.resolve()).replace("'", "''")


def verify_integer_casts(con: duckdb.DuckDBPyConnection) -> None:
    """Ensure every column slated for BIGINT casting has zero fractional component in Parquet."""
    for table_name, cols in INT_CAST_OVERRIDES.items():
        pq = _sql_path(PARQUET_SOURCES[table_name])
        checks = [
            f'COUNT(*) FILTER (WHERE "{c}" IS NOT NULL AND "{c}" != FLOOR("{c}")) AS bad_{i}'
            for i, c in enumerate(sorted(cols))
        ]
        res = con.execute(f"SELECT {', '.join(checks)} FROM read_parquet('{pq}')").fetchone()
        if any(int(x) > 0 for x in res):
            raise RuntimeError(f"Fractional values found when casting {table_name} integer columns: {res}")


def build_table_ddl(
    con: duckdb.DuckDBPyConnection,
    table_name: str,
    parquet_path: Path,
    pk_col: str,
    fk_col: str | None = None,
) -> tuple[str, str]:
    """Generate explicit CREATE TABLE DDL and INSERT SELECT projection from Parquet schema."""
    pq = _sql_path(parquet_path)
    schema = con.execute(f"DESCRIBE SELECT * FROM read_parquet('{pq}')").fetchall()
    overrides = INT_CAST_OVERRIDES.get(table_name, set())

    col_defs: list[str] = []
    select_exprs: list[str] = []
    for col_name, dtype, *_ in schema:
        target_type = "BIGINT" if col_name in overrides else dtype
        constraints = ""
        if col_name == pk_col:
            constraints = " PRIMARY KEY"
        elif fk_col and col_name == fk_col:
            constraints = " NOT NULL REFERENCES fact_applications(SK_ID_CURR)"
        col_defs.append(f'"{col_name}" {target_type}{constraints}')
        if col_name in overrides:
            select_exprs.append(f'CAST("{col_name}" AS BIGINT) AS "{col_name}"')
        else:
            select_exprs.append(f'"{col_name}"')

    ddl = f'CREATE TABLE "{table_name}" (\n    ' + ",\n    ".join(col_defs) + "\n);"
    insert_sql = f'INSERT INTO "{table_name}" SELECT {", ".join(select_exprs)} FROM read_parquet(\'{pq}\');'
    return ddl, insert_sql


def create_analytical_views(con: duckdb.DuckDBPyConnection) -> None:
    """Create the 5 documented analytical views inside credit_risk.duckdb."""
    con.execute(
        """
        CREATE OR REPLACE VIEW vw_application_risk_overview AS
        SELECT
            a.SK_ID_CURR,
            a.TARGET,
            a.NAME_CONTRACT_TYPE,
            a.CODE_GENDER,
            a.FLAG_OWN_CAR,
            a.FLAG_OWN_REALTY,
            a.AGE_YEARS,
            a.EMPLOYMENT_YEARS,
            a.FLAG_DAYS_EMPLOYED_ANOMALY,
            a.NAME_INCOME_TYPE,
            a.NAME_EDUCATION_TYPE,
            a.NAME_FAMILY_STATUS,
            a.NAME_HOUSING_TYPE,
            a.OCCUPATION_TYPE,
            a.ORGANIZATION_TYPE,
            a.FLAG_ORGANIZATION_XNA,
            a.CNT_CHILDREN,
            a.CNT_FAM_MEMBERS,
            a.AMT_INCOME_TOTAL,
            a.INCOME_PER_PERSON,
            a.AMT_CREDIT,
            a.AMT_ANNUITY,
            a.AMT_GOODS_PRICE,
            a.CREDIT_TO_INCOME_RATIO,
            a.ANNUITY_TO_INCOME_RATIO,
            a.CREDIT_TO_GOODS_RATIO,
            a.ANNUITY_TO_CREDIT_RATIO,
            a.EXT_SOURCE_1,
            a.EXT_SOURCE_2,
            a.EXT_SOURCE_3,
            a.EXT_SOURCE_MEAN,
            a.EXT_SOURCE_COUNT,
            a.REGION_RATING_CLIENT,
            a.REGION_RATING_CLIENT_W_CITY,
            a.AMT_REQ_CREDIT_BUREAU_MON,
            a.AMT_REQ_CREDIT_BUREAU_QRT,
            a.AMT_REQ_CREDIT_BUREAU_YEAR
        FROM fact_applications AS a;
        """
    )

    con.execute(
        """
        CREATE OR REPLACE VIEW vw_borrower_credit_profile AS
        WITH prev_summary AS (
            SELECT
                SK_ID_CURR,
                COUNT(*) AS prev_application_count,
                SUM(IS_APPROVED) AS prev_approved_count,
                SUM(IS_REFUSED) AS prev_refused_count,
                SUM(IS_CANCELED) AS prev_canceled_count,
                SUM(IS_UNUSED_OFFER) AS prev_unused_offer_count,
                CAST(SUM(IS_APPROVED) AS DOUBLE) / NULLIF(CAST(COUNT(*) AS DOUBLE), 0.0) AS prev_approval_rate,
                CAST(SUM(IS_REFUSED) AS DOUBLE) / NULLIF(CAST(COUNT(*) AS DOUBLE), 0.0) AS prev_refusal_rate,
                AVG(CREDIT_TO_APPLICATION_RATIO) AS prev_avg_credit_to_app_ratio,
                MIN(DAYS_DECISION) AS prev_earliest_decision_days,
                MAX(DAYS_DECISION) AS prev_most_recent_decision_days
            FROM fact_previous_applications
            GROUP BY SK_ID_CURR
        )
        SELECT
            a.SK_ID_CURR,
            a.TARGET,
            a.NAME_CONTRACT_TYPE,
            a.AGE_YEARS,
            a.AMT_INCOME_TOTAL,
            a.AMT_CREDIT,
            a.CREDIT_TO_INCOME_RATIO,
            a.EXT_SOURCE_MEAN,
            CASE WHEN b.SK_ID_CURR IS NOT NULL THEN 1 ELSE 0 END AS has_bureau_history,
            CASE WHEN p.SK_ID_CURR IS NOT NULL THEN 1 ELSE 0 END AS has_prev_app_history,
            CASE WHEN i.SK_ID_CURR IS NOT NULL THEN 1 ELSE 0 END AS has_installment_history,
            CASE WHEN pos.SK_ID_CURR IS NOT NULL THEN 1 ELSE 0 END AS has_pos_history,
            CASE WHEN cc.SK_ID_CURR IS NOT NULL THEN 1 ELSE 0 END AS has_credit_card_history,
            -- Bureau summary
            b.bureau_total_credits,
            b.bureau_active_credits,
            b.bureau_closed_credits,
            b.bureau_total_debt_nonneg,
            b.bureau_total_credit_sum,
            b.bureau_active_debt_to_credit_ratio,
            b.bureau_overall_debt_to_credit_ratio,
            b.bureau_total_overdue_amt,
            b.bb_worst_dpd_status_code,
            -- Previous application summary
            p.prev_application_count,
            p.prev_approved_count,
            p.prev_refused_count,
            p.prev_canceled_count,
            p.prev_approval_rate,
            p.prev_refusal_rate,
            p.prev_avg_credit_to_app_ratio,
            -- Installments summary
            i.total_installments,
            i.late_payment_rate,
            i.avg_days_late_when_late,
            i.payment_to_scheduled_ratio,
            i.underpayment_rate,
            i.unpaid_or_missing_rate,
            -- POS & Credit Card summary
            pos.maximum_dpd AS pos_maximum_dpd,
            pos.delinquency_rate AS pos_delinquency_rate,
            cc.avg_credit_utilization AS cc_avg_utilization,
            cc.max_credit_utilization AS cc_max_utilization,
            cc.cc_delinquency_rate
        FROM fact_applications AS a
        LEFT JOIN agg_bureau_behavior AS b USING (SK_ID_CURR)
        LEFT JOIN prev_summary AS p USING (SK_ID_CURR)
        LEFT JOIN agg_installment_behavior AS i USING (SK_ID_CURR)
        LEFT JOIN agg_pos_behavior AS pos USING (SK_ID_CURR)
        LEFT JOIN agg_credit_card_behavior AS cc USING (SK_ID_CURR);
        """
    )

    con.execute(
        """
        CREATE OR REPLACE VIEW vw_repayment_behavior AS
        SELECT
            a.SK_ID_CURR,
            a.TARGET,
            a.NAME_CONTRACT_TYPE,
            a.AMT_CREDIT,
            a.AMT_INCOME_TOTAL,
            -- Installment obligation behavior
            i.total_installments,
            i.raw_payment_transactions_count,
            i.split_installment_count,
            i.paid_installments_count,
            i.fully_paid_installments_count,
            i.partially_paid_installments_count,
            i.unpaid_or_missing_installments_count,
            i.unpaid_or_missing_rate,
            i.late_installment_count,
            i.late_payment_rate,
            i.avg_payment_timing_offset_days,
            i.avg_days_late_when_late,
            i.max_days_late_when_late,
            i.maximum_days_late,
            i.total_scheduled_amount,
            i.total_payment_amount,
            i.payment_to_scheduled_ratio,
            i.underpayment_count,
            i.underpayment_rate,
            i.total_underpayment_amount,
            -- POS cash behavior
            pos.total_pos_records,
            pos.valid_dpd_records_count AS pos_valid_dpd_records_count,
            pos.maximum_dpd AS pos_maximum_dpd,
            pos.average_dpd AS pos_average_dpd,
            pos.delinquency_rate AS pos_delinquency_rate,
            pos.maximum_dpd_def AS pos_maximum_dpd_def,
            pos.delinquency_def_rate AS pos_delinquency_def_rate,
            -- Credit card behavior
            cc.total_cc_months,
            cc.valid_limit_months_count AS cc_valid_limit_months_count,
            cc.avg_cc_balance,
            cc.max_cc_balance,
            cc.avg_credit_utilization AS cc_avg_utilization,
            cc.max_credit_utilization AS cc_max_utilization,
            cc.max_cc_dpd,
            cc.cc_delinquency_rate,
            cc.max_cc_dpd_def,
            cc.cc_delinquency_def_rate
        FROM fact_applications AS a
        LEFT JOIN agg_installment_behavior AS i USING (SK_ID_CURR)
        LEFT JOIN agg_pos_behavior AS pos USING (SK_ID_CURR)
        LEFT JOIN agg_credit_card_behavior AS cc USING (SK_ID_CURR);
        """
    )

    con.execute(
        """
        CREATE OR REPLACE VIEW vw_credit_exposure AS
        WITH prev_exposure AS (
            SELECT
                SK_ID_CURR,
                SUM(AMT_APPLICATION) AS prev_total_requested_amount,
                SUM(AMT_CREDIT) AS prev_total_granted_amount,
                SUM(CASE WHEN IS_APPROVED = 1 THEN AMT_CREDIT ELSE NULL END) AS prev_approved_credit_amount,
                SUM(CASE WHEN IS_REFUSED = 1 THEN AMT_APPLICATION ELSE NULL END) AS prev_refused_requested_amount
            FROM fact_previous_applications
            GROUP BY SK_ID_CURR
        )
        SELECT
            a.SK_ID_CURR,
            a.TARGET,
            a.AMT_INCOME_TOTAL,
            a.AMT_CREDIT AS current_loan_credit,
            a.AMT_ANNUITY AS current_loan_annuity,
            b.bureau_total_credits,
            b.bureau_active_credits,
            b.bureau_closed_credits,
            b.bureau_bad_debt_credits,
            b.bureau_sold_credits,
            b.bureau_overdue_credits_count,
            b.bureau_max_days_overdue,
            b.bureau_total_credit_sum,
            b.bureau_total_debt_nonneg,
            b.bureau_total_overdue_amt,
            b.bureau_total_credit_limit,
            b.bureau_overall_debt_to_credit_ratio,
            b.bureau_active_valid_debt_nonneg,
            b.bureau_active_valid_credit_sum,
            b.bureau_active_debt_to_credit_ratio,
            b.bureau_active_incomplete_debt_count,
            b.bureau_active_invalid_sum_count,
            pe.prev_total_requested_amount,
            pe.prev_total_granted_amount,
            pe.prev_approved_credit_amount,
            pe.prev_refused_requested_amount,
            cc.avg_cc_credit_limit,
            cc.avg_cc_balance,
            cc.avg_credit_utilization
        FROM fact_applications AS a
        LEFT JOIN agg_bureau_behavior AS b USING (SK_ID_CURR)
        LEFT JOIN prev_exposure AS pe USING (SK_ID_CURR)
        LEFT JOIN agg_credit_card_behavior AS cc USING (SK_ID_CURR);
        """
    )

    con.execute(
        """
        CREATE OR REPLACE VIEW vw_borrower_risk_segments AS
        SELECT
            a.SK_ID_CURR,
            a.TARGET,
            a.NAME_CONTRACT_TYPE,
            a.NAME_INCOME_TYPE,
            a.OCCUPATION_TYPE,
            a.AMT_INCOME_TOTAL,
            a.AMT_CREDIT,
            a.CREDIT_TO_INCOME_RATIO,
            a.EXT_SOURCE_MEAN,
            b.bureau_active_debt_to_credit_ratio,
            i.late_payment_rate,
            pos.delinquency_rate AS pos_delinquency_rate,
            CASE
                WHEN a.AGE_YEARS < 25 THEN 'Under 25'
                WHEN a.AGE_YEARS < 35 THEN '25-34'
                WHEN a.AGE_YEARS < 45 THEN '35-44'
                WHEN a.AGE_YEARS < 55 THEN '45-54'
                ELSE '55+'
            END AS age_band,
            CASE
                WHEN a.AMT_INCOME_TOTAL < 100000 THEN 'Low (<100K)'
                WHEN a.AMT_INCOME_TOTAL < 175000 THEN 'Lower-Mid (100K-175K)'
                WHEN a.AMT_INCOME_TOTAL < 275000 THEN 'Upper-Mid (175K-275K)'
                ELSE 'High (275K+)'
            END AS income_tier,
            CASE
                WHEN a.EXT_SOURCE_MEAN IS NULL THEN 'Missing External Score'
                WHEN a.EXT_SOURCE_MEAN < 0.30 THEN 'High Risk (<0.30)'
                WHEN a.EXT_SOURCE_MEAN < 0.50 THEN 'Medium-High (0.30-0.50)'
                WHEN a.EXT_SOURCE_MEAN < 0.65 THEN 'Medium-Low (0.50-0.65)'
                ELSE 'Low Risk (0.65+)'
            END AS external_score_band,
            CASE
                WHEN b.SK_ID_CURR IS NULL THEN 'No Bureau History'
                WHEN b.bureau_active_credits = 0 THEN 'No Active Bureau Credits'
                WHEN b.bureau_active_debt_to_credit_ratio IS NULL THEN 'Active Bureau Incomplete Data'
                WHEN b.bureau_active_debt_to_credit_ratio < 0.25 THEN 'Low Active Leverage (<25%)'
                WHEN b.bureau_active_debt_to_credit_ratio < 0.60 THEN 'Moderate Active Leverage (25-60%)'
                WHEN b.bureau_active_debt_to_credit_ratio <= 1.00 THEN 'High Active Leverage (60-100%)'
                ELSE 'Over-Leveraged (>100%)'
            END AS bureau_leverage_band,
            CASE
                WHEN i.SK_ID_CURR IS NULL AND pos.SK_ID_CURR IS NULL THEN 'No Internal Repayment History'
                WHEN COALESCE(i.unpaid_or_missing_installments_count, 0) > 0
                  OR COALESCE(i.partially_paid_installments_count, 0) > 0
                  OR COALESCE(pos.maximum_dpd, 0) > 30 THEN 'Severe / Unpaid Delinquency'
                WHEN COALESCE(i.late_payment_rate, 0) >= 0.10
                  OR COALESCE(pos.delinquency_rate, 0) > 0.05 THEN 'Moderate Late History'
                WHEN COALESCE(i.late_installment_count, 0) > 0
                  OR COALESCE(pos.delinquent_record_count, 0) > 0 THEN 'Minor Late History'
                ELSE 'Clean On-Time History'
            END AS repayment_behavior_tier
        FROM fact_applications AS a
        LEFT JOIN agg_bureau_behavior AS b USING (SK_ID_CURR)
        LEFT JOIN agg_installment_behavior AS i USING (SK_ID_CURR)
        LEFT JOIN agg_pos_behavior AS pos USING (SK_ID_CURR);
        """
    )


def build_database() -> tuple[float, list[dict[str, Any]]]:
    """Create a fresh credit_risk.duckdb atomically via temp file + move."""
    start = time.perf_counter()
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp_db = DATABASE_PATH.with_suffix(".duckdb.tmp")
    if tmp_db.exists():
        tmp_db.unlink()

    for tbl, p in PARQUET_SOURCES.items():
        if not p.exists():
            raise FileNotFoundError(f"Missing approved Parquet source for {tbl}: {p}")

    con = duckdb.connect(database=str(tmp_db))
    con.execute("SET memory_limit='2GB'; SET threads=4;")

    print("Verifying integer column precision before loading...", flush=True)
    verify_integer_casts(con)

    load_order: list[tuple[str, str, str | None]] = [
        ("fact_applications", "SK_ID_CURR", None),
        ("fact_bureau_accounts", "SK_ID_BUREAU", "SK_ID_CURR"),
        ("fact_previous_applications", "SK_ID_PREV", "SK_ID_CURR"),
        ("agg_installment_behavior", "SK_ID_CURR", "SK_ID_CURR"),
        ("agg_pos_behavior", "SK_ID_CURR", "SK_ID_CURR"),
        ("agg_credit_card_behavior", "SK_ID_CURR", "SK_ID_CURR"),
        ("agg_bureau_behavior", "SK_ID_CURR", "SK_ID_CURR"),
    ]

    load_metrics: list[dict[str, Any]] = []
    con.execute("BEGIN TRANSACTION;")
    try:
        for tbl_name, pk_col, fk_col in load_order:
            pq_path = PARQUET_SOURCES[tbl_name]
            t0 = time.perf_counter()
            print(f"Loading {tbl_name} from {pq_path.name}...", flush=True)
            ddl, insert_sql = build_table_ddl(con, tbl_name, pq_path, pk_col, fk_col)
            con.execute(ddl)
            con.execute(insert_sql)
            cnt = int(con.execute(f'SELECT COUNT(*) FROM "{tbl_name}"').fetchone()[0])
            col_cnt = len(con.execute(f'DESCRIBE "{tbl_name}"').fetchall())
            load_metrics.append(
                {
                    "table_name": tbl_name,
                    "source_parquet": pq_path.name,
                    "rows": cnt,
                    "columns": col_cnt,
                    "load_sec": round(time.perf_counter() - t0, 2),
                }
            )

        print("Creating justified ART indexes on 1:N foreign keys (fact_bureau_accounts, fact_previous_applications)...", flush=True)
        con.execute('CREATE INDEX idx_bureau_sk_id_curr ON fact_bureau_accounts("SK_ID_CURR");')
        con.execute('CREATE INDEX idx_prev_app_sk_id_curr ON fact_previous_applications("SK_ID_CURR");')

        print("Creating analytical views...", flush=True)
        create_analytical_views(con)
        con.execute("COMMIT;")
    except Exception:
        con.execute("ROLLBACK;")
        con.close()
        if tmp_db.exists():
            tmp_db.unlink()
        raise

    con.execute("CHECKPOINT;")
    con.close()

    if DATABASE_PATH.exists():
        DATABASE_PATH.unlink()
    shutil.move(str(tmp_db), str(DATABASE_PATH))

    elapsed = time.perf_counter() - start
    print(f"Database built at {DATABASE_PATH} ({DATABASE_PATH.stat().st_size / (1024*1024):.2f} MB) in {elapsed:.2f}s.", flush=True)
    return elapsed, load_metrics


def validate_database() -> list[dict[str, Any]]:
    """Run Task 5 independent validations against approved Parquet files."""
    con = duckdb.connect(database=str(DATABASE_PATH), read_only=True)
    con.execute("SET memory_limit='2GB'; SET threads=4;")

    results: list[dict[str, Any]] = []

    def add_check(name: str, status: str, detail: str) -> None:
        results.append({"check": name, "status": status, "detail": detail})

    # 1. File existence & size
    db_mb = DATABASE_PATH.stat().st_size / (1024 * 1024)
    add_check("Database file created", "PASS", f"{DATABASE_PATH.name} ({db_mb:.2f} MB)")

    # 2 & 3. Row counts & column counts vs Parquet
    for tbl, pq_path in PARQUET_SOURCES.items():
        pq = _sql_path(pq_path)
        db_rows = int(con.execute(f'SELECT COUNT(*) FROM "{tbl}"').fetchone()[0])
        pq_rows = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{pq}')").fetchone()[0])
        db_cols = len(con.execute(f'DESCRIBE "{tbl}"').fetchall())
        pq_cols = len(con.execute(f"DESCRIBE SELECT * FROM read_parquet('{pq}')").fetchall())
        status = "PASS" if (db_rows == pq_rows and db_cols == pq_cols) else "FAIL"
        add_check(f"Row & col match: {tbl}", status, f"DB={db_rows:,}x{db_cols} vs Parquet={pq_rows:,}x{pq_cols}")

    # 4 & 5. Primary key & applicant-level uniqueness
    for tbl, pk in PK_MAP.items():
        r = con.execute(f'SELECT COUNT(*), COUNT(DISTINCT "{pk}"), COUNT(*) FILTER (WHERE "{pk}" IS NULL) FROM "{tbl}"').fetchone()
        status = "PASS" if (r[0] == r[1] and r[2] == 0) else "FAIL"
        add_check(f"PK uniqueness: {tbl}({pk})", status, f"rows={r[0]:,}, distinct={r[1]:,}, nulls={r[2]}")

    # 6. Referential integrity against fact_applications
    child_tables = [t for t in PARQUET_SOURCES if t != "fact_applications"]
    for tbl in child_tables:
        orphans = int(
            con.execute(
                f'SELECT COUNT(*) FROM "{tbl}" c LEFT JOIN fact_applications p USING (SK_ID_CURR) WHERE p.SK_ID_CURR IS NULL'
            ).fetchone()[0]
        )
        status = "PASS" if orphans == 0 else "FAIL"
        add_check(f"FK referential integrity: {tbl}.SK_ID_CURR -> fact_applications", status, f"orphan_rows={orphans}")

    # 7. TARGET distribution check
    t_stats = con.execute(
        """
        SELECT
            COUNT(*) AS total,
            COUNT(*) FILTER (WHERE TARGET = 0) AS t0,
            COUNT(*) FILTER (WHERE TARGET = 1) AS t1,
            COUNT(*) FILTER (WHERE TARGET IS NULL) AS tnull
        FROM fact_applications
        """
    ).fetchone()
    status = "PASS" if t_stats == (307511, 282686, 24825, 0) else "FAIL"
    add_check("TARGET distribution preserved", status, f"total={t_stats[0]:,}, 0={t_stats[1]:,}, 1={t_stats[2]:,}, null={t_stats[3]}")

    # 8. View row multiplication check (every view must be exactly 307,511 rows & unique SK_ID_CURR)
    views = [
        "vw_application_risk_overview",
        "vw_borrower_credit_profile",
        "vw_repayment_behavior",
        "vw_credit_exposure",
        "vw_borrower_risk_segments",
    ]
    for vw in views:
        r = con.execute(f'SELECT COUNT(*), COUNT(DISTINCT SK_ID_CURR) FROM "{vw}"').fetchone()
        status = "PASS" if r == (307511, 307511) else "FAIL"
        add_check(f"View grain & no row multiplication: {vw}", status, f"rows={r[0]:,}, distinct_curr={r[1]:,}")

    # 9 & 10. Key financial metrics reconciliation vs Phase 2 Parquets
    db_metrics = con.execute(
        """
        SELECT
            (SELECT SUM(CAST(AMT_CREDIT AS DECIMAL(18, 4))) FROM fact_applications),
            (SELECT SUM(CAST(total_scheduled_amount AS DECIMAL(18, 4))) FROM agg_installment_behavior),
            (SELECT SUM(CAST(total_payment_amount AS DECIMAL(18, 4))) FROM agg_installment_behavior),
            (SELECT SUM(underpayment_count) FROM agg_installment_behavior),
            (SELECT ROUND(AVG(bureau_active_debt_to_credit_ratio), 6) FROM agg_bureau_behavior),
            (SELECT COUNT(*) FILTER (WHERE max_credit_utilization > 1.0) FROM agg_credit_card_behavior)
        """
    ).fetchone()
    pq_metrics = con.execute(
        f"""
        SELECT
            (SELECT SUM(CAST(AMT_CREDIT AS DECIMAL(18, 4))) FROM read_parquet('{_sql_path(PARQUET_SOURCES["fact_applications"])}')),
            (SELECT SUM(CAST(total_scheduled_amount AS DECIMAL(18, 4))) FROM read_parquet('{_sql_path(PARQUET_SOURCES["agg_installment_behavior"])}')),
            (SELECT SUM(CAST(total_payment_amount AS DECIMAL(18, 4))) FROM read_parquet('{_sql_path(PARQUET_SOURCES["agg_installment_behavior"])}')),
            (SELECT SUM(CAST(underpayment_count AS BIGINT)) FROM read_parquet('{_sql_path(PARQUET_SOURCES["agg_installment_behavior"])}')),
            (SELECT ROUND(AVG(bureau_active_debt_to_credit_ratio), 6) FROM read_parquet('{_sql_path(PARQUET_SOURCES["agg_bureau_behavior"])}')),
            (SELECT COUNT(*) FILTER (WHERE max_credit_utilization > 1.0) FROM read_parquet('{_sql_path(PARQUET_SOURCES["agg_credit_card_behavior"])}'))
        """
    ).fetchone()
    metrics_match = db_metrics == pq_metrics
    add_check(
        "Key financial metrics vs Phase 2 Parquets",
        "PASS" if metrics_match else "FAIL",
        f"DB={db_metrics} vs Parquet={pq_metrics}",
    )

    con.close()
    if any(r["status"] == "FAIL" for r in results):
        raise RuntimeError(f"Database validation failed: {[r for r in results if r['status'] == 'FAIL']}")
    return results


def run_benchmarks() -> list[dict[str, Any]]:
    """Run Task 6 representative SQL benchmark queries and measure execution times."""
    con = duckdb.connect(database=str(DATABASE_PATH), read_only=True)
    con.execute("SET memory_limit='2GB'; SET threads=4;")

    benchmarks: list[tuple[str, str, str]] = [
        (
            "Q1: Applicant Risk Overview by Contract Type",
            "Portfolio count, default rate, average loan amount, and average external score by contract type",
            """
            SELECT
                NAME_CONTRACT_TYPE,
                COUNT(*) AS applications,
                SUM(TARGET) AS defaults,
                ROUND(AVG(TARGET) * 100.0, 2) AS default_rate_pct,
                ROUND(AVG(AMT_CREDIT), 2) AS avg_credit,
                ROUND(AVG(EXT_SOURCE_MEAN), 4) AS avg_ext_score
            FROM vw_application_risk_overview
            GROUP BY NAME_CONTRACT_TYPE
            ORDER BY applications DESC
            """,
        ),
        (
            "Q2: Default Rate by Income Tier & Occupation (Top 10)",
            "Default rate segmentation across income tiers and occupations",
            """
            SELECT
                income_tier,
                COALESCE(OCCUPATION_TYPE, 'Missing / Unknown') AS occupation,
                COUNT(*) AS borrowers,
                ROUND(AVG(TARGET) * 100.0, 2) AS default_rate_pct,
                ROUND(AVG(CREDIT_TO_INCOME_RATIO), 2) AS avg_credit_to_income
            FROM vw_borrower_risk_segments
            GROUP BY 1, 2
            HAVING COUNT(*) >= 1000
            ORDER BY default_rate_pct DESC
            LIMIT 10
            """,
        ),
        (
            "Q3: External Credit Exposure by Bureau Status",
            "Bureau credit accounts, debt, overdue balance, and strict pre-app count by CREDIT_ACTIVE",
            """
            SELECT
                CREDIT_ACTIVE,
                COUNT(*) AS bureau_accounts,
                COUNT(DISTINCT SK_ID_CURR) AS distinct_borrowers,
                ROUND(SUM(AMT_CREDIT_SUM), 2) AS total_credit_sum,
                ROUND(SUM(AMT_CREDIT_SUM_DEBT_NONNEG), 2) AS total_debt_nonneg,
                ROUND(SUM(AMT_CREDIT_SUM_OVERDUE), 2) AS total_overdue_amt,
                COUNT(*) FILTER (WHERE IS_STRICT_PRE_APP_BUREAU = 0) AS non_pre_app_flagged
            FROM fact_bureau_accounts
            GROUP BY CREDIT_ACTIVE
            ORDER BY bureau_accounts DESC
            """,
        ),
        (
            "Q4: Repayment Delinquency Segmentation vs Default Rate",
            "Cross-table join comparing historical repayment behavior tiers with current TARGET default rate",
            """
            SELECT
                repayment_behavior_tier,
                COUNT(*) AS applicants,
                SUM(TARGET) AS defaults,
                ROUND(AVG(TARGET) * 100.0, 2) AS default_rate_pct,
                ROUND(AVG(late_payment_rate) * 100.0, 2) AS avg_late_rate_pct,
                ROUND(AVG(pos_delinquency_rate) * 100.0, 2) AS avg_pos_delinq_pct
            FROM vw_borrower_risk_segments
            GROUP BY repayment_behavior_tier
            ORDER BY default_rate_pct DESC
            """,
        ),
        (
            "Q5: Previous Loan Approval / Refusal Analysis",
            "Previous Home Credit application status breakdown joined to current application default rate",
            """
            SELECT
                p.NAME_CONTRACT_STATUS,
                COUNT(*) AS prev_applications,
                COUNT(DISTINCT p.SK_ID_CURR) AS distinct_applicants,
                ROUND(AVG(p.AMT_APPLICATION), 2) AS avg_requested_amt,
                ROUND(AVG(p.AMT_CREDIT), 2) AS avg_granted_amt,
                ROUND(AVG(a.TARGET) * 100.0, 2) AS current_app_default_rate_pct
            FROM fact_previous_applications AS p
            INNER JOIN fact_applications AS a USING (SK_ID_CURR)
            GROUP BY p.NAME_CONTRACT_STATUS
            ORDER BY prev_applications DESC
            """,
        ),
        (
            "Q6: Indexed Borrower Drill-Down (Single SK_ID_CURR)",
            "Point lookup across fact_applications, bureau accounts, and previous applications using PK/ART indexes",
            """
            SELECT
                a.SK_ID_CURR,
                a.TARGET,
                (SELECT COUNT(*) FROM fact_bureau_accounts b WHERE b.SK_ID_CURR = a.SK_ID_CURR) AS bureau_cnt,
                (SELECT COUNT(*) FROM fact_previous_applications p WHERE p.SK_ID_CURR = a.SK_ID_CURR) AS prev_cnt
            FROM fact_applications a
            WHERE a.SK_ID_CURR = 100002
            """,
        ),
    ]

    results: list[dict[str, Any]] = []
    for name, purpose, sql in benchmarks:
        # Cold/first run + warm second run timing
        t0 = time.perf_counter()
        df1 = con.execute(sql).fetchdf()
        t_cold_ms = (time.perf_counter() - t0) * 1000.0

        t1 = time.perf_counter()
        _ = con.execute(sql).fetchdf()
        t_warm_ms = (time.perf_counter() - t1) * 1000.0

        results.append(
            {
                "query_name": name,
                "purpose": purpose,
                "rows_returned": len(df1),
                "cold_ms": round(t_cold_ms, 2),
                "warm_ms": round(t_warm_ms, 2),
                "preview": df1.head(5).to_string(index=False),
            }
        )

    con.close()
    return results


def write_reports(
    build_sec: float,
    load_metrics: list[dict[str, Any]],
    validation_results: list[dict[str, Any]],
    benchmark_results: list[dict[str, Any]],
) -> None:
    """Write database_validation.md and database_benchmarks.md."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    db_mb = DATABASE_PATH.stat().st_size / (1024 * 1024)

    val_lines = [
        "# Phase 3 Database Validation Report",
        "",
        f"- **Database Path:** `data/database/credit_risk.duckdb` ({db_mb:.2f} MB)",
        f"- **Build Time:** {build_sec:.2f} seconds",
        f"- **Total Validation Checks:** {len(validation_results)} (All PASS: {all(r['status'] == 'PASS' for r in validation_results)})",
        "",
        "## 1. Loaded Table Summary",
        "",
        "| Table | Source Parquet | Rows | Columns | Load Time (s) |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    for m in load_metrics:
        val_lines.append(
            f"| `{m['table_name']}` | `{m['source_parquet']}` | {m['rows']:,} | {m['columns']} | {m['load_sec']:.2f} |"
        )

    val_lines.extend(
        [
            "",
            "## 2. Integrity & Reconciliation Checks",
            "",
            "| Check | Status | Verified Detail |",
            "| --- | --- | --- |",
        ]
    )
    for r in validation_results:
        val_lines.append(f"| {r['check']} | **{r['status']}** | {r['detail']} |")

    (REPORTS_DIR / "database_validation.md").write_text("\n".join(val_lines), encoding="utf-8")

    if benchmark_results:
        bench_lines = [
            "# Phase 3 SQL Performance Benchmark Report",
            "",
            f"- **Database:** `data/database/credit_risk.duckdb` ({db_mb:.2f} MB)",
            "- **Configuration:** DuckDB read-only connection, `memory_limit='2GB'`, `threads=4`",
            "",
            "## Benchmark Summary",
            "",
            "| Benchmark Query | Purpose | Rows Returned | First Run (ms) | Second Run (ms) |",
            "| --- | --- | ---: | ---: | ---: |",
        ]
        for b in benchmark_results:
            bench_lines.append(
                f"| {b['query_name']} | {b['purpose']} | {b['rows_returned']} | {b['cold_ms']:.2f} | {b['warm_ms']:.2f} |"
            )

        bench_lines.extend(["", "## Sample Query Outputs", ""])
        for b in benchmark_results:
            bench_lines.extend([f"### {b['query_name']}", "", "```text", b["preview"], "```", ""])

        (REPORTS_DIR / "database_benchmarks.md").write_text("\n".join(bench_lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build and validate credit_risk.duckdb from approved Phase 2 Parquets.")
    parser.add_argument("--skip-benchmarks", action="store_true", help="Skip running SQL benchmark queries.")
    args = parser.parse_args()

    build_sec, load_metrics = build_database()
    print("Running Task 5 database validations...", flush=True)
    validation_results = validate_database()
    print(f"All {len(validation_results)} validation checks PASSED.", flush=True)

    benchmark_results: list[dict[str, Any]] = []
    if not args.skip_benchmarks:
        print("Running Task 6 SQL benchmark queries...", flush=True)
        benchmark_results = run_benchmarks()

    write_reports(build_sec, load_metrics, validation_results, benchmark_results)
    print(f"Reports written to {REPORTS_DIR}", flush=True)


if __name__ == "__main__":
    main()
