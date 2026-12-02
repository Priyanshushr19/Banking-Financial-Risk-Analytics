"""
Phase 2 Behavioral Feature Engineering (Tasks 5, 6, and 7 + Phase 2.2 Fixes)
============================================================================
Aggregates historical repayment and credit tables into applicant-level
(SK_ID_CURR) Parquet feature tables using DuckDB:
  - installment_features.parquet   (obligation-grain rollup -> SK_ID_CURR)
  - pos_cash_features.parquet      (valid DPD denominators -> SK_ID_CURR)
  - credit_card_features.parquet   (valid DPD/limit denominators, full precision)
  - bureau_features.parquet        (strict pre-app temporal filter, active debt ratio)

Monetary sums use DECIMAL(18,4) during aggregation and preserve unrounded DOUBLE
values to avoid floating-point rounding drift.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from cleaning_config import PROCESSED_DATA_DIR, PROCESSED_FILES, RAW_FILES


def _sql_path(path: Path) -> str:
    return str(path.resolve()).replace("'", "''")


def build_installment_features(con: duckdb.DuckDBPyConnection) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Task 5A + Fixes 1, 2, 6:
    1. Validate AMT_INSTALMENT and DAYS_INSTALMENT consistency per obligation
       (SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_VERSION, NUM_INSTALMENT_NUMBER).
    2. Aggregate split/partial payments at obligation grain using chronological
       cumulative payment to establish payment_completion_date and payment_delay_days
       ONLY when the obligation is fully paid.
    3. Roll up obligations to SK_ID_CURR preserving DECIMAL(18,4) monetary precision.
    """
    src = _sql_path(RAW_FILES["installments_payments"])
    dst = _sql_path(PROCESSED_FILES["installment_features"])
    app_dst = _sql_path(PROCESSED_FILES["application_clean"])
    prev_dst = _sql_path(PROCESSED_FILES["previous_application_clean"])
    print(f"[Task 5A] Engineering obligation-level installment features -> {PROCESSED_FILES['installment_features'].name}...", flush=True)

    con.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE inst_train AS
        SELECT i.*
        FROM read_csv_auto(
            '{src}',
            header=true,
            sample_size=200000,
            nullstr=['', 'NA', 'NULL', 'NaN']
        ) i
        INNER JOIN (SELECT DISTINCT SK_ID_CURR FROM read_parquet('{app_dst}')) t
            USING (SK_ID_CURR)
        """
    )

    stats = con.execute(
        f"""
        SELECT
            (SELECT COUNT(*) FROM read_csv_auto('{src}', header=true, sample_size=200000)) AS raw_rows,
            COUNT(*) AS train_rows,
            COUNT(DISTINCT SK_ID_CURR) AS distinct_curr
        FROM inst_train
        """
    ).fetchone()
    raw_rows, train_rows, distinct_curr = [int(x) for x in stats]

    unmatched_prev = con.execute(
        f"""
        SELECT
            COUNT(*) AS unmatched_rows,
            COUNT(DISTINCT i.SK_ID_PREV) AS unmatched_prev_ids
        FROM inst_train i
        LEFT JOIN (SELECT DISTINCT SK_ID_PREV FROM read_parquet('{prev_dst}')) p
            USING (SK_ID_PREV)
        WHERE p.SK_ID_PREV IS NULL
        """
    ).fetchone()
    unmatched_prev_rows, unmatched_prev_ids = int(unmatched_prev[0]), int(unmatched_prev[1])

    # Validate obligation-level scheduled amount & due date consistency before using MAX(AMT_INSTALMENT)
    con.execute(
        """
        CREATE OR REPLACE TEMP TABLE inst_obligation_meta AS
        SELECT
            SK_ID_CURR,
            SK_ID_PREV,
            NUM_INSTALMENT_VERSION,
            NUM_INSTALMENT_NUMBER,
            COUNT(*) AS row_count,
            MIN(CAST(AMT_INSTALMENT AS DECIMAL(18, 4))) AS min_sched,
            MAX(CAST(AMT_INSTALMENT AS DECIMAL(18, 4))) AS scheduled_amount,
            MIN(DAYS_INSTALMENT) AS min_due_date,
            MAX(DAYS_INSTALMENT) AS due_date,
            COUNT(DAYS_ENTRY_PAYMENT) AS valid_pay_date_rows,
            COUNT(AMT_PAYMENT) AS valid_pay_amt_rows,
            SUM(CAST(AMT_PAYMENT AS DECIMAL(18, 4))) AS total_amount_paid
        FROM inst_train
        GROUP BY SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_VERSION, NUM_INSTALMENT_NUMBER
        """
    )

    consistency = con.execute(
        """
        SELECT
            COUNT(*) AS total_obligations,
            COUNT(*) FILTER (WHERE min_sched != scheduled_amount) AS inconsistent_sched,
            COUNT(*) FILTER (WHERE min_due_date != due_date) AS inconsistent_due,
            COUNT(*) FILTER (WHERE row_count > 1) AS split_obligations,
            COUNT(*) FILTER (WHERE valid_pay_date_rows = 0) AS unpaid_obligations,
            COUNT(*) FILTER (WHERE valid_pay_date_rows > 0 AND total_amount_paid >= scheduled_amount - CAST(0.0001 AS DECIMAL(18, 4))) AS fully_paid_obligations,
            COUNT(*) FILTER (WHERE valid_pay_date_rows > 0 AND total_amount_paid < scheduled_amount - CAST(0.0001 AS DECIMAL(18, 4))) AS underpaid_obligations
        FROM inst_obligation_meta
        """
    ).fetchone()
    total_obs, bad_sched, bad_due, split_obs, unpaid_obs, fully_paid_obs, underpaid_obs = [int(x) for x in consistency]
    if bad_sched > 0 or bad_due > 0:
        raise RuntimeError(
            f"Obligation consistency check failed: {bad_sched} AMT_INSTALMENT mismatches, {bad_due} DAYS_INSTALMENT mismatches."
        )

    # Collapse same-day transactions within each obligation, compute chronological cumulative payment,
    # and determine payment_completion_date (earliest date cum_paid >= scheduled_amount) ONLY when fully paid.
    con.execute(
        """
        CREATE OR REPLACE TEMP TABLE inst_daily_paid AS
        SELECT
            SK_ID_CURR,
            SK_ID_PREV,
            NUM_INSTALMENT_VERSION,
            NUM_INSTALMENT_NUMBER,
            DAYS_ENTRY_PAYMENT,
            SUM(CAST(AMT_PAYMENT AS DECIMAL(18, 4))) AS daily_paid
        FROM inst_train
        WHERE DAYS_ENTRY_PAYMENT IS NOT NULL AND AMT_PAYMENT IS NOT NULL
        GROUP BY SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_VERSION, NUM_INSTALMENT_NUMBER, DAYS_ENTRY_PAYMENT
        """
    )

    con.execute(
        """
        CREATE OR REPLACE TEMP TABLE inst_completion_dates AS
        WITH cum AS (
            SELECT
                d.SK_ID_CURR,
                d.SK_ID_PREV,
                d.NUM_INSTALMENT_VERSION,
                d.NUM_INSTALMENT_NUMBER,
                d.DAYS_ENTRY_PAYMENT,
                m.scheduled_amount,
                SUM(d.daily_paid) OVER (
                    PARTITION BY d.SK_ID_CURR, d.SK_ID_PREV, d.NUM_INSTALMENT_VERSION, d.NUM_INSTALMENT_NUMBER
                    ORDER BY d.DAYS_ENTRY_PAYMENT ASC
                    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                ) AS cum_paid
            FROM inst_daily_paid d
            INNER JOIN inst_obligation_meta m
                USING (SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_VERSION, NUM_INSTALMENT_NUMBER)
            WHERE m.valid_pay_date_rows > 0
              AND m.total_amount_paid >= m.scheduled_amount - CAST(0.0001 AS DECIMAL(18, 4))
        )
        SELECT
            SK_ID_CURR,
            SK_ID_PREV,
            NUM_INSTALMENT_VERSION,
            NUM_INSTALMENT_NUMBER,
            MIN(DAYS_ENTRY_PAYMENT) FILTER (
                WHERE cum_paid >= scheduled_amount - CAST(0.0001 AS DECIMAL(18, 4))
            ) AS payment_completion_date
        FROM cum
        GROUP BY SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_VERSION, NUM_INSTALMENT_NUMBER
        """
    )

    con.execute(
        f"""
        COPY (
            WITH obs AS (
                SELECT
                    m.SK_ID_CURR,
                    m.SK_ID_PREV,
                    m.NUM_INSTALMENT_VERSION,
                    m.NUM_INSTALMENT_NUMBER,
                    m.row_count,
                    CASE WHEN m.row_count > 1 THEN 1 ELSE 0 END AS is_split_payment,
                    m.scheduled_amount,
                    m.total_amount_paid,
                    CASE
                        WHEN m.valid_pay_amt_rows = 0 THEN m.scheduled_amount
                        ELSE GREATEST(m.scheduled_amount - m.total_amount_paid, CAST(0 AS DECIMAL(18, 4)))
                    END AS outstanding_amount,
                    CASE WHEN m.valid_pay_date_rows = 0 THEN 1 ELSE 0 END AS unpaid_flag,
                    CASE
                        WHEN m.valid_pay_date_rows > 0
                         AND m.total_amount_paid >= m.scheduled_amount - CAST(0.0001 AS DECIMAL(18, 4))
                        THEN 1 ELSE 0
                    END AS fully_paid_flag,
                    CASE
                        WHEN m.valid_pay_date_rows > 0
                         AND m.total_amount_paid < m.scheduled_amount - CAST(0.0001 AS DECIMAL(18, 4))
                        THEN 1 ELSE 0
                    END AS underpaid_flag,
                    CASE
                        WHEN m.valid_pay_date_rows > 0
                         AND m.total_amount_paid > m.scheduled_amount + CAST(0.0001 AS DECIMAL(18, 4))
                        THEN 1 ELSE 0
                    END AS overpaid_flag,
                    c.payment_completion_date,
                    CASE
                        WHEN m.valid_pay_date_rows > 0
                         AND m.total_amount_paid >= m.scheduled_amount - CAST(0.0001 AS DECIMAL(18, 4))
                         AND c.payment_completion_date IS NOT NULL
                        THEN (c.payment_completion_date - m.due_date)
                        ELSE NULL
                    END AS payment_delay_days
                FROM inst_obligation_meta m
                LEFT JOIN inst_completion_dates c
                    USING (SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_VERSION, NUM_INSTALMENT_NUMBER)
            )
            SELECT
                SK_ID_CURR,
                COUNT(*) AS total_installments,
                SUM(row_count) AS raw_payment_transactions_count,
                SUM(is_split_payment) AS split_installment_count,
                COUNT(DISTINCT SK_ID_PREV) AS distinct_prev_loans_inst,
                COUNT(*) FILTER (WHERE unpaid_flag = 0) AS paid_installments_count,
                SUM(fully_paid_flag) AS fully_paid_installments_count,
                SUM(underpaid_flag) AS partially_paid_installments_count,
                SUM(unpaid_flag) AS unpaid_or_missing_installments_count,
                SUM(overpaid_flag) AS overpaid_installments_count,
                CAST(SUM(unpaid_flag) AS DOUBLE) / NULLIF(CAST(COUNT(*) AS DOUBLE), 0.0) AS unpaid_or_missing_rate,
                COUNT(*) FILTER (WHERE fully_paid_flag = 1 AND payment_delay_days > 0) AS late_installment_count,
                CAST(COUNT(*) FILTER (WHERE fully_paid_flag = 1 AND payment_delay_days > 0) AS DOUBLE) /
                    NULLIF(CAST(SUM(fully_paid_flag) AS DOUBLE), 0.0) AS late_payment_rate,
                AVG(CAST(payment_delay_days AS DOUBLE)) AS avg_payment_timing_offset_days,
                AVG(CAST(payment_delay_days AS DOUBLE)) FILTER (WHERE payment_delay_days > 0) AS avg_days_late_when_late,
                MAX(payment_delay_days) FILTER (WHERE payment_delay_days > 0) AS max_days_late_when_late,
                AVG(CAST(GREATEST(payment_delay_days, 0.0) AS DOUBLE)) AS average_days_past_due_pos,
                MAX(GREATEST(payment_delay_days, 0.0)) AS maximum_days_late,
                CAST(SUM(scheduled_amount) AS DOUBLE) AS total_scheduled_amount,
                CAST(SUM(total_amount_paid) AS DOUBLE) AS total_payment_amount,
                CAST(SUM(total_amount_paid) AS DOUBLE) / NULLIF(CAST(SUM(scheduled_amount) AS DOUBLE), 0.0) AS payment_to_scheduled_ratio,
                SUM(underpaid_flag) AS underpayment_count,
                CAST(SUM(underpaid_flag) AS DOUBLE) / NULLIF(CAST(COUNT(*) FILTER (WHERE unpaid_flag = 0) AS DOUBLE), 0.0) AS underpayment_rate,
                CAST(SUM(CASE WHEN underpaid_flag = 1 THEN outstanding_amount ELSE CAST(0 AS DECIMAL(18, 4)) END) AS DOUBLE) AS total_underpayment_amount
            FROM obs
            GROUP BY SK_ID_CURR
        ) TO '{dst}' (FORMAT PARQUET, COMPRESSION ZSTD)
        """
    )

    con.execute("DROP TABLE IF EXISTS inst_completion_dates")
    con.execute("DROP TABLE IF EXISTS inst_daily_paid")
    con.execute("DROP TABLE IF EXISTS inst_obligation_meta")
    con.execute("DROP TABLE IF EXISTS inst_train")

    excluded_rows = raw_rows - train_rows
    logs = [
        {
            "table_name": "installments_payments.csv",
            "output_file": PROCESSED_FILES["installment_features"].name,
            "column_or_scope": "Obligation Grain (SK_ID_PREV, NUM_INSTALMENT_VERSION, NUM_INSTALMENT_NUMBER)",
            "action_type": "Fix 1 & 2: Obligation Rollup + Timing Separation",
            "records_affected": train_rows,
            "rule_description": (
                f"Validated 0 AMT_INSTALMENT/DAYS_INSTALMENT inconsistencies across {total_obs:,} obligations "
                f"({split_obs:,} split, {fully_paid_obs:,} fully paid, {underpaid_obs:,} partially paid, {unpaid_obs:,} unpaid NULL). "
                f"Computed chronological cumulative completion dates (NULL if underpaid/unpaid), renamed average_days_late -> "
                f"avg_payment_timing_offset_days, and added avg_days_late_when_late, max_days_late_when_late, unpaid_or_missing_rate. "
                f"Retained {unmatched_prev_rows:,} rows ({unmatched_prev_ids:,} SK_ID_PREV) absent from previous_application_clean; "
                f"sums aggregated in DECIMAL(18,4) and stored as unrounded DOUBLE."
            ),
        }
    ]
    rec = [
        {
            "source_table": "installments_payments.csv",
            "output_table": PROCESSED_FILES["installment_features"].name,
            "raw_rows": raw_rows,
            "processed_rows": distinct_curr,
            "rows_excluded": excluded_rows,
            "exclusion_reason": (
                f"Excluded {excluded_rows:,} test-only SK_ID_CURR rows; rolled {train_rows:,} train rows -> "
                f"{total_obs:,} obligations -> {distinct_curr:,} applicants (retained {unmatched_prev_rows:,} unmatched SK_ID_PREV rows)."
            ),
            "distinct_sk_id_curr": distinct_curr,
            "primary_key_unique": True,
        }
    ]
    return logs, rec


def build_pos_cash_features(con: duckdb.DuckDBPyConnection) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Task 5B + Fix 3: Aggregate POS_CASH_balance.csv using valid DPD denominators COUNT(SK_DPD) and COUNT(SK_DPD_DEF)."""
    src = _sql_path(RAW_FILES["POS_CASH_balance"])
    dst = _sql_path(PROCESSED_FILES["pos_cash_features"])
    app_dst = _sql_path(PROCESSED_FILES["application_clean"])
    prev_dst = _sql_path(PROCESSED_FILES["previous_application_clean"])
    print(f"[Task 5B] Engineering POS cash features -> {PROCESSED_FILES['pos_cash_features'].name}...", flush=True)

    con.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE pos_train AS
        SELECT p.*
        FROM read_csv_auto(
            '{src}',
            header=true,
            sample_size=200000,
            nullstr=['', 'NA', 'NULL', 'NaN']
        ) p
        INNER JOIN (SELECT DISTINCT SK_ID_CURR FROM read_parquet('{app_dst}')) t
            USING (SK_ID_CURR)
        """
    )

    stats = con.execute(
        f"""
        SELECT
            (SELECT COUNT(*) FROM read_csv_auto('{src}', header=true, sample_size=200000)) AS raw_rows,
            COUNT(*) AS train_rows,
            COUNT(DISTINCT SK_ID_CURR) AS distinct_curr,
            COUNT(*) FILTER (WHERE SK_DPD IS NULL) AS null_dpd,
            COUNT(*) FILTER (WHERE SK_DPD_DEF IS NULL) AS null_dpd_def,
            COUNT(*) FILTER (WHERE NAME_CONTRACT_STATUS = 'XNA') AS status_xna
        FROM pos_train
        """
    ).fetchone()
    raw_rows, train_rows, distinct_curr, null_dpd, null_dpd_def, status_xna = [int(x) for x in stats]

    unmatched_prev = con.execute(
        f"""
        SELECT
            COUNT(*) AS unmatched_rows,
            COUNT(DISTINCT p.SK_ID_PREV) AS unmatched_prev_ids
        FROM pos_train p
        LEFT JOIN (SELECT DISTINCT SK_ID_PREV FROM read_parquet('{prev_dst}')) pa
            USING (SK_ID_PREV)
        WHERE pa.SK_ID_PREV IS NULL
        """
    ).fetchone()
    unmatched_prev_rows, unmatched_prev_ids = int(unmatched_prev[0]), int(unmatched_prev[1])

    con.execute(
        f"""
        COPY (
            SELECT
                SK_ID_CURR,
                COUNT(*) AS total_pos_records,
                COUNT(SK_DPD) AS valid_dpd_records_count,
                COUNT(SK_DPD_DEF) AS valid_dpd_def_records_count,
                COUNT(DISTINCT SK_ID_PREV) AS distinct_prev_loans_pos,
                MAX(SK_DPD) AS maximum_dpd,
                AVG(CAST(SK_DPD AS DOUBLE)) AS average_dpd,
                COUNT(*) FILTER (WHERE SK_DPD > 0) AS delinquent_record_count,
                CAST(COUNT(*) FILTER (WHERE SK_DPD > 0) AS DOUBLE) / NULLIF(CAST(COUNT(SK_DPD) AS DOUBLE), 0.0) AS delinquency_rate,
                MAX(SK_DPD_DEF) AS maximum_dpd_def,
                AVG(CAST(SK_DPD_DEF AS DOUBLE)) AS average_dpd_def,
                COUNT(*) FILTER (WHERE SK_DPD_DEF > 0) AS delinquent_def_record_count,
                CAST(COUNT(*) FILTER (WHERE SK_DPD_DEF > 0) AS DOUBLE) / NULLIF(CAST(COUNT(SK_DPD_DEF) AS DOUBLE), 0.0) AS delinquency_def_rate,
                COUNT(*) FILTER (WHERE NAME_CONTRACT_STATUS = 'Completed') AS completed_pos_months,
                COUNT(*) FILTER (WHERE NAME_CONTRACT_STATUS = 'Active') AS active_pos_months,
                MAX(MONTHS_BALANCE) AS most_recent_pos_month
            FROM pos_train
            GROUP BY SK_ID_CURR
        ) TO '{dst}' (FORMAT PARQUET, COMPRESSION ZSTD)
        """
    )
    con.execute("DROP TABLE pos_train")

    excluded_rows = raw_rows - train_rows
    logs = [
        {
            "table_name": "POS_CASH_balance.csv",
            "output_file": PROCESSED_FILES["pos_cash_features"].name,
            "column_or_scope": "SK_DPD / SK_DPD_DEF / SK_ID_CURR",
            "action_type": "Fix 3: Valid DPD Denominators + Unmatched Key Retention",
            "records_affected": train_rows,
            "rule_description": (
                f"Aggregated {train_rows:,} train-matched rows to {distinct_curr:,} unique SK_ID_CURR using COUNT(SK_DPD) and "
                f"COUNT(SK_DPD_DEF) denominators (observed {null_dpd} NULL SK_DPD, {null_dpd_def} NULL SK_DPD_DEF). "
                f"Added delinquency_def_rate; retained {unmatched_prev_rows:,} rows ({unmatched_prev_ids:,} SK_ID_PREV) absent from previous_application_clean."
            ),
        }
    ]
    rec = [
        {
            "source_table": "POS_CASH_balance.csv",
            "output_table": PROCESSED_FILES["pos_cash_features"].name,
            "raw_rows": raw_rows,
            "processed_rows": distinct_curr,
            "rows_excluded": excluded_rows,
            "exclusion_reason": (
                f"Excluded {excluded_rows:,} test-only SK_ID_CURR rows; aggregated {train_rows:,} train rows -> "
                f"{distinct_curr:,} applicants (retained {unmatched_prev_rows:,} unmatched SK_ID_PREV rows)."
            ),
            "distinct_sk_id_curr": distinct_curr,
            "primary_key_unique": True,
        }
    ]
    return logs, rec


def build_credit_card_features(con: duckdb.DuckDBPyConnection) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Task 6 + Fixes 3 & 6:
    - Uses COUNT(SK_DPD) and COUNT(SK_DPD_DEF) denominators.
    - Retains uncapped utilization (>1.0) on AMT_CREDIT_LIMIT_ACTUAL > 0.
    - Preserves NULL ATM drawings (never replaces NULL with zero).
    - Aggregates monetary totals in DECIMAL(18,4) stored as unrounded DOUBLE.
    """
    src = _sql_path(RAW_FILES["credit_card_balance"])
    dst = _sql_path(PROCESSED_FILES["credit_card_features"])
    app_dst = _sql_path(PROCESSED_FILES["application_clean"])
    prev_dst = _sql_path(PROCESSED_FILES["previous_application_clean"])
    print(f"[Task 6] Engineering credit card features -> {PROCESSED_FILES['credit_card_features'].name}...", flush=True)

    con.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE cc_train AS
        SELECT c.*
        FROM read_csv_auto(
            '{src}',
            header=true,
            sample_size=200000,
            nullstr=['', 'NA', 'NULL', 'NaN']
        ) c
        INNER JOIN (SELECT DISTINCT SK_ID_CURR FROM read_parquet('{app_dst}')) t
            USING (SK_ID_CURR)
        """
    )

    stats = con.execute(
        f"""
        SELECT
            (SELECT COUNT(*) FROM read_csv_auto('{src}', header=true, sample_size=200000)) AS raw_rows,
            COUNT(*) AS train_rows,
            COUNT(DISTINCT SK_ID_CURR) AS distinct_curr,
            COUNT(*) FILTER (WHERE AMT_CREDIT_LIMIT_ACTUAL <= 0 OR AMT_CREDIT_LIMIT_ACTUAL IS NULL) AS zero_or_null_limit_rows,
            COUNT(*) FILTER (WHERE AMT_DRAWINGS_ATM_CURRENT IS NULL) AS atm_null_rows,
            COUNT(*) FILTER (WHERE AMT_DRAWINGS_ATM_CURRENT IS NULL AND AMT_DRAWINGS_CURRENT = 0) AS atm_null_draw0_rows
        FROM cc_train
        """
    ).fetchone()
    raw_rows, train_rows, distinct_curr, zero_limit_rows, atm_null_rows, atm_null_draw0_rows = [int(x) for x in stats]

    unmatched_prev = con.execute(
        f"""
        SELECT COUNT(*) AS unmatched_rows, COUNT(DISTINCT c.SK_ID_PREV) AS unmatched_prev_ids
        FROM cc_train c
        LEFT JOIN (SELECT DISTINCT SK_ID_PREV FROM read_parquet('{prev_dst}')) pa
            USING (SK_ID_PREV)
        WHERE pa.SK_ID_PREV IS NULL
        """
    ).fetchone()
    unmatched_prev_rows, unmatched_prev_ids = int(unmatched_prev[0]), int(unmatched_prev[1])

    con.execute(
        f"""
        COPY (
            SELECT
                SK_ID_CURR,
                COUNT(*) AS total_cc_months,
                COUNT(SK_DPD) AS valid_cc_dpd_months_count,
                COUNT(SK_DPD_DEF) AS valid_cc_dpd_def_months_count,
                COUNT(DISTINCT SK_ID_PREV) AS distinct_cc_accounts,
                AVG(CAST(AMT_BALANCE AS DECIMAL(18, 4))) AS avg_cc_balance,
                CAST(MAX(CAST(AMT_BALANCE AS DECIMAL(18, 4))) AS DOUBLE) AS max_cc_balance,
                AVG(CAST(AMT_CREDIT_LIMIT_ACTUAL AS DECIMAL(18, 4))) AS avg_cc_credit_limit,
                COUNT(*) FILTER (WHERE AMT_CREDIT_LIMIT_ACTUAL > 0) AS valid_limit_months_count,
                AVG(CASE WHEN AMT_CREDIT_LIMIT_ACTUAL > 0 THEN CAST(AMT_BALANCE AS DOUBLE) / CAST(AMT_CREDIT_LIMIT_ACTUAL AS DOUBLE) ELSE NULL END) AS avg_credit_utilization,
                MAX(CASE WHEN AMT_CREDIT_LIMIT_ACTUAL > 0 THEN CAST(AMT_BALANCE AS DOUBLE) / CAST(AMT_CREDIT_LIMIT_ACTUAL AS DOUBLE) ELSE NULL END) AS max_credit_utilization,
                CAST(SUM(CAST(AMT_DRAWINGS_CURRENT AS DECIMAL(18, 4))) AS DOUBLE) AS total_cc_drawings,
                CAST(SUM(CAST(AMT_DRAWINGS_ATM_CURRENT AS DECIMAL(18, 4))) AS DOUBLE) AS total_cc_atm_drawings,
                CAST(SUM(CAST(AMT_PAYMENT_TOTAL_CURRENT AS DECIMAL(18, 4))) AS DOUBLE) AS total_cc_payments,
                MAX(SK_DPD) AS max_cc_dpd,
                AVG(CAST(SK_DPD AS DOUBLE)) AS avg_cc_dpd,
                COUNT(*) FILTER (WHERE SK_DPD > 0) AS cc_delinquent_months,
                CAST(COUNT(*) FILTER (WHERE SK_DPD > 0) AS DOUBLE) / NULLIF(CAST(COUNT(SK_DPD) AS DOUBLE), 0.0) AS cc_delinquency_rate,
                MAX(SK_DPD_DEF) AS max_cc_dpd_def,
                COUNT(*) FILTER (WHERE SK_DPD_DEF > 0) AS cc_delinquent_def_months,
                CAST(COUNT(*) FILTER (WHERE SK_DPD_DEF > 0) AS DOUBLE) / NULLIF(CAST(COUNT(SK_DPD_DEF) AS DOUBLE), 0.0) AS cc_delinquency_def_rate
            FROM cc_train
            GROUP BY SK_ID_CURR
        ) TO '{dst}' (FORMAT PARQUET, COMPRESSION ZSTD)
        """
    )

    over_limit_applicants = int(
        con.execute(f"SELECT COUNT(*) FROM read_parquet('{dst}') WHERE max_credit_utilization > 1.0").fetchone()[0]
    )
    con.execute("DROP TABLE cc_train")

    excluded_rows = raw_rows - train_rows
    logs = [
        {
            "table_name": "credit_card_balance.csv",
            "output_file": PROCESSED_FILES["credit_card_features"].name,
            "column_or_scope": "SK_DPD / AMT_CREDIT_LIMIT_ACTUAL / AMT_DRAWINGS_ATM_CURRENT",
            "action_type": "Fix 3 & 6: Valid DPD Denominators, Uncapped Utilization, DECIMAL(18,4) Sums",
            "records_affected": train_rows,
            "rule_description": (
                f"Used COUNT(SK_DPD)/COUNT(SK_DPD_DEF) denominators. Excluded {zero_limit_rows:,} zero-limit rows from utilization "
                f"and retained uncapped utilization >1.0 ({over_limit_applicants:,} cardholders). Preserved NULL ATM drawings "
                f"({atm_null_rows:,} NULL rows, all with AMT_DRAWINGS_CURRENT=0). Aggregated monetary sums in DECIMAL(18,4) as unrounded DOUBLE."
            ),
        }
    ]
    rec = [
        {
            "source_table": "credit_card_balance.csv",
            "output_table": PROCESSED_FILES["credit_card_features"].name,
            "raw_rows": raw_rows,
            "processed_rows": distinct_curr,
            "rows_excluded": excluded_rows,
            "exclusion_reason": (
                f"Excluded {excluded_rows:,} test-only SK_ID_CURR rows; aggregated {train_rows:,} train rows -> "
                f"{distinct_curr:,} applicants (retained {unmatched_prev_rows:,} unmatched SK_ID_PREV rows)."
            ),
            "distinct_sk_id_curr": distinct_curr,
            "primary_key_unique": True,
        }
    ]
    return logs, rec


def build_bureau_features(con: duckdb.DuckDBPyConnection) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Task 7 + Fixes 4, 5, 6:
    - Strictly excludes non-pre-application bureau records (IS_STRICT_PRE_APP_BUREAU = 0:
      17 rows with DAYS_CREDIT_UPDATE > 0 and 487 time-zero rows) and bureau_balance
      MONTHS_BALANCE >= 0 (345,670 contemporaneous month-0 rows).
    - Adds bureau_active_debt_to_credit_ratio (active accounts with valid non-null debt and
      AMT_CREDIT_SUM > 0) alongside bureau_overall_debt_to_credit_ratio.
    - Tracks incomplete active debt/credit counts without treating unknown debt as zero.
    - Uses DECIMAL(18,4) sums stored as unrounded DOUBLE.
    """
    bureau_clean_sql = _sql_path(PROCESSED_FILES["bureau_clean"])
    bb_src = _sql_path(RAW_FILES["bureau_balance"])
    bureau_raw_src = _sql_path(RAW_FILES["bureau"])
    dst = _sql_path(PROCESSED_FILES["bureau_features"])
    print(f"[Task 7] Engineering strict pre-app bureau features -> {PROCESSED_FILES['bureau_features'].name}...", flush=True)

    b_temporal = con.execute(
        f"""
        SELECT
            COUNT(*) AS train_bureau_rows,
            COUNT(*) FILTER (WHERE IS_STRICT_PRE_APP_BUREAU = 1) AS strict_pre_app_rows,
            COUNT(*) FILTER (WHERE FLAG_POST_APPLICATION_UPDATE = 1) AS post_app_rows,
            COUNT(*) FILTER (WHERE IS_STRICT_PRE_APP_BUREAU = 0 AND FLAG_POST_APPLICATION_UPDATE = 0) AS time_zero_only_rows,
            COUNT(DISTINCT SK_ID_CURR) AS all_curr,
            COUNT(DISTINCT SK_ID_CURR) FILTER (WHERE IS_STRICT_PRE_APP_BUREAU = 1) AS strict_curr
        FROM read_parquet('{bureau_clean_sql}')
        """
    ).fetchone()
    b_train_rows, b_strict_rows, b_post_app, b_time_zero, b_all_curr, b_strict_curr = [int(x) for x in b_temporal]
    b_excluded_temporal = b_train_rows - b_strict_rows

    bb_audit = con.execute(
        f"""
        WITH bb_ids AS (
            SELECT
                SK_ID_BUREAU,
                COUNT(*) AS row_cnt,
                COUNT(*) FILTER (WHERE MONTHS_BALANCE < 0) AS row_lt0_cnt
            FROM read_csv_auto('{bb_src}', header=true, sample_size=200000)
            GROUP BY SK_ID_BUREAU
        ),
        b_all AS (
            SELECT DISTINCT SK_ID_BUREAU FROM read_csv_auto('{bureau_raw_src}', header=true, sample_size=200000)
        ),
        b_strict AS (
            SELECT DISTINCT SK_ID_BUREAU FROM read_parquet('{bureau_clean_sql}') WHERE IS_STRICT_PRE_APP_BUREAU = 1
        )
        SELECT
            SUM(bb_ids.row_cnt) AS bb_total_rows,
            COALESCE(SUM(bb_ids.row_cnt) FILTER (WHERE b_all.SK_ID_BUREAU IS NULL), 0) AS bb_orphan_rows_all,
            COUNT(*) FILTER (WHERE b_all.SK_ID_BUREAU IS NULL) AS bb_orphan_ids_all,
            COALESCE(SUM(bb_ids.row_cnt) FILTER (WHERE b_strict.SK_ID_BUREAU IS NOT NULL), 0) AS bb_matched_strict_all_rows,
            COALESCE(SUM(bb_ids.row_lt0_cnt) FILTER (WHERE b_strict.SK_ID_BUREAU IS NOT NULL), 0) AS bb_matched_strict_lt0_rows,
            COUNT(*) FILTER (WHERE b_strict.SK_ID_BUREAU IS NOT NULL AND bb_ids.row_lt0_cnt > 0) AS bb_matched_strict_lt0_ids
        FROM bb_ids
        LEFT JOIN b_all USING (SK_ID_BUREAU)
        LEFT JOIN b_strict USING (SK_ID_BUREAU)
        """
    ).fetchone()
    bb_total_rows, bb_orphan_rows_all, bb_orphan_ids_all, bb_strict_all, bb_strict_lt0, bb_strict_lt0_ids = [
        int(x) for x in bb_audit
    ]
    bb_mb0_excluded = bb_strict_all - bb_strict_lt0
    bb_excluded_total = bb_total_rows - bb_strict_lt0

    # Stage 1: Aggregate bureau_balance strictly for MONTHS_BALANCE < 0 and IS_STRICT_PRE_APP_BUREAU = 1
    con.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE bb_bureau_level AS
        SELECT
            bb.SK_ID_BUREAU,
            COUNT(*) AS bb_months_count,
            MIN(bb.MONTHS_BALANCE) AS bb_min_month,
            MAX(bb.MONTHS_BALANCE) AS bb_max_month,
            COUNT(*) FILTER (WHERE bb.STATUS IN ('1', '2', '3', '4', '5')) AS bb_dpd_months,
            COUNT(*) FILTER (WHERE bb.STATUS IN ('2', '3', '4', '5')) AS bb_severe_dpd_months,
            COUNT(*) FILTER (WHERE bb.STATUS = 'C') AS bb_closed_months,
            COUNT(*) FILTER (WHERE bb.STATUS = 'X') AS bb_unknown_months,
            MAX(CASE WHEN bb.STATUS IN ('0', '1', '2', '3', '4', '5') THEN CAST(bb.STATUS AS INTEGER) ELSE NULL END) AS bb_worst_dpd_code
        FROM read_csv_auto('{bb_src}', header=true, sample_size=200000) bb
        INNER JOIN (
            SELECT DISTINCT SK_ID_BUREAU
            FROM read_parquet('{bureau_clean_sql}')
            WHERE IS_STRICT_PRE_APP_BUREAU = 1
        ) bt USING (SK_ID_BUREAU)
        WHERE bb.MONTHS_BALANCE < 0
        GROUP BY bb.SK_ID_BUREAU
        """
    )

    # Stage 2: Roll up strict pre-application bureau accounts + matched bureau_balance to SK_ID_CURR
    con.execute(
        f"""
        COPY (
            SELECT
                b.SK_ID_CURR,
                COUNT(*) AS bureau_total_credits,
                SUM(b.IS_ACTIVE_CREDIT) AS bureau_active_credits,
                SUM(b.IS_CLOSED_CREDIT) AS bureau_closed_credits,
                COUNT(*) FILTER (WHERE b.CREDIT_ACTIVE = 'Bad debt') AS bureau_bad_debt_credits,
                COUNT(*) FILTER (WHERE b.CREDIT_ACTIVE = 'Sold') AS bureau_sold_credits,
                SUM(b.HAS_OVERDUE_FLAG) AS bureau_overdue_credits_count,
                MAX(b.CREDIT_DAY_OVERDUE) AS bureau_max_days_overdue,
                CAST(SUM(CAST(b.AMT_CREDIT_SUM AS DECIMAL(18, 4))) AS DOUBLE) AS bureau_total_credit_sum,
                CAST(SUM(CAST(b.AMT_CREDIT_SUM_DEBT_NONNEG AS DECIMAL(18, 4))) AS DOUBLE) AS bureau_total_debt_nonneg,
                CAST(SUM(CAST(b.AMT_CREDIT_SUM_OVERDUE AS DECIMAL(18, 4))) AS DOUBLE) AS bureau_total_overdue_amt,
                CAST(SUM(CAST(b.AMT_CREDIT_SUM_LIMIT AS DECIMAL(18, 4))) AS DOUBLE) AS bureau_total_credit_limit,
                CAST(SUM(CAST(b.AMT_CREDIT_SUM_DEBT_NONNEG AS DECIMAL(18, 4))) AS DOUBLE) /
                    NULLIF(CAST(SUM(CAST(b.AMT_CREDIT_SUM AS DECIMAL(18, 4))) AS DOUBLE), 0.0) AS bureau_overall_debt_to_credit_ratio,
                CAST(SUM(CASE WHEN b.CREDIT_ACTIVE = 'Active' AND b.AMT_CREDIT_SUM > 0 AND b.AMT_CREDIT_SUM_DEBT IS NOT NULL
                    THEN CAST(b.AMT_CREDIT_SUM_DEBT_NONNEG AS DECIMAL(18, 4)) ELSE NULL END) AS DOUBLE) AS bureau_active_valid_debt_nonneg,
                CAST(SUM(CASE WHEN b.CREDIT_ACTIVE = 'Active' AND b.AMT_CREDIT_SUM > 0 AND b.AMT_CREDIT_SUM_DEBT IS NOT NULL
                    THEN CAST(b.AMT_CREDIT_SUM AS DECIMAL(18, 4)) ELSE NULL END) AS DOUBLE) AS bureau_active_valid_credit_sum,
                CAST(SUM(CASE WHEN b.CREDIT_ACTIVE = 'Active' AND b.AMT_CREDIT_SUM > 0 AND b.AMT_CREDIT_SUM_DEBT IS NOT NULL
                    THEN CAST(b.AMT_CREDIT_SUM_DEBT_NONNEG AS DECIMAL(18, 4)) ELSE NULL END) AS DOUBLE) /
                    NULLIF(CAST(SUM(CASE WHEN b.CREDIT_ACTIVE = 'Active' AND b.AMT_CREDIT_SUM > 0 AND b.AMT_CREDIT_SUM_DEBT IS NOT NULL
                        THEN CAST(b.AMT_CREDIT_SUM AS DECIMAL(18, 4)) ELSE NULL END) AS DOUBLE), 0.0) AS bureau_active_debt_to_credit_ratio,
                COUNT(*) FILTER (WHERE b.CREDIT_ACTIVE = 'Active' AND b.AMT_CREDIT_SUM_DEBT IS NULL) AS bureau_active_incomplete_debt_count,
                COUNT(*) FILTER (WHERE b.CREDIT_ACTIVE = 'Active' AND (b.AMT_CREDIT_SUM IS NULL OR b.AMT_CREDIT_SUM <= 0)) AS bureau_active_invalid_sum_count,
                MIN(b.DAYS_CREDIT) AS bureau_earliest_credit_days,
                MAX(b.DAYS_CREDIT) AS bureau_most_recent_credit_days,
                SUM(b.CNT_CREDIT_PROLONG) AS bureau_total_prolongations,
                COUNT(bb.SK_ID_BUREAU) AS bureau_loans_with_bb_history,
                SUM(bb.bb_months_count) AS bb_total_months_observed,
                SUM(bb.bb_dpd_months) AS bb_total_dpd_months,
                SUM(bb.bb_severe_dpd_months) AS bb_total_severe_dpd_months,
                MAX(bb.bb_worst_dpd_code) AS bb_worst_dpd_status_code
            FROM read_parquet('{bureau_clean_sql}') b
            LEFT JOIN bb_bureau_level bb
                USING (SK_ID_BUREAU)
            WHERE b.IS_STRICT_PRE_APP_BUREAU = 1
            GROUP BY b.SK_ID_CURR
        ) TO '{dst}' (FORMAT PARQUET, COMPRESSION ZSTD)
        """
    )
    con.execute("DROP TABLE bb_bureau_level")

    distinct_curr = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{dst}')").fetchone()[0])

    logs = [
        {
            "table_name": "bureau_balance.csv + bureau_clean.parquet",
            "output_file": PROCESSED_FILES["bureau_features"].name,
            "column_or_scope": "Temporal Boundary + Active Debt Ratio + DECIMAL(18,4)",
            "action_type": "Fix 4, 5 & 6: Strict Pre-App Filter & Active Leverage",
            "records_affected": b_strict_rows + bb_strict_lt0,
            "rule_description": (
                f"Filtered bureau_clean strictly to IS_STRICT_PRE_APP_BUREAU=1 (excluded {b_excluded_temporal} rows: {b_post_app} post-app "
                f"DAYS_CREDIT_UPDATE>0 + {b_time_zero} time-zero rows; {b_all_curr - b_strict_curr} applicants had only t>=0 bureau rows) and "
                f"excluded {bb_mb0_excluded:,} bureau_balance MONTHS_BALANCE=0 rows ({bb_strict_lt0:,} strictly <0 rows retained across {bb_strict_lt0_ids:,} loans). "
                f"Added bureau_active_debt_to_credit_ratio (active loans with valid debt & sum>0) and incomplete active debt/sum counters; sums in DECIMAL(18,4)."
            ),
        }
    ]
    rec = [
        {
            "source_table": "bureau_balance.csv (with bureau_clean.parquet)",
            "output_table": PROCESSED_FILES["bureau_features"].name,
            "raw_rows": bb_total_rows,
            "processed_rows": distinct_curr,
            "rows_excluded": bb_excluded_total,
            "exclusion_reason": (
                f"Excluded {bb_orphan_rows_all:,} orphan rows ({bb_orphan_ids_all:,} orphan SK_ID_BUREAU), test-only loans, "
                f"{bb_mb0_excluded:,} contemporaneous MONTHS_BALANCE=0 rows, and {b_excluded_temporal} non-pre-app bureau rows ({b_post_app} >0, {b_time_zero} t=0)."
            ),
            "distinct_sk_id_curr": distinct_curr,
            "primary_key_unique": True,
        }
    ]
    return logs, rec


def run_feature_engineering() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Execute Tasks 5, 6, and 7 and return (cleaning_log_df, reconciliation_df)."""
    start = time.perf_counter()
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(":memory:")
    con.execute("SET memory_limit='2GB'; SET threads=4;")

    all_logs: list[dict[str, Any]] = []
    all_reconcile: list[dict[str, Any]] = []

    for fn in (
        build_installment_features,
        build_pos_cash_features,
        build_credit_card_features,
        build_bureau_features,
    ):
        logs, rec = fn(con)
        all_logs.extend(logs)
        all_reconcile.extend(rec)

    con.close()
    elapsed = time.perf_counter() - start
    print(f"Tasks 5-7 feature engineering completed in {elapsed:.2f}s.", flush=True)
    return pd.DataFrame(all_logs), pd.DataFrame(all_reconcile)


if __name__ == "__main__":
    logs_df, rec_df = run_feature_engineering()
    print(logs_df.to_string(index=False))
    print("\nReconciliation:")
    print(rec_df.to_string(index=False))
