"""
Phase 2 Data Cleaning Pipeline (Tasks 2, 3, and 4)
==================================================
Cleans and standardizes the three primary entity-level tables using DuckDB
in streaming/columnar mode without modifying any raw CSV files:
  1. application_train.csv     -> data/processed/application_clean.parquet
  2. bureau.csv                -> data/processed/bureau_clean.parquet
  3. previous_application.csv  -> data/processed/previous_application_clean.parquet

Every cleaning step, sentinel replacement, filter count, and anomaly flag is
recorded in structured logs for downstream validation and reporting.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from cleaning_config import (
    APPLICATION_NEAR_CONSTANT_COLS,
    DAYS_SENTINEL,
    EXTREME_BUREAU_DATE_ABS_LIMIT,
    PREV_APP_DAYS_SENTINEL_COLS,
    PREV_APP_PLACEHOLDER_COLS,
    PROCESSED_DATA_DIR,
    PROCESSED_FILES,
    RAW_FILES,
)


def _sql_path(path: Path) -> str:
    return str(path.resolve()).replace("'", "''")


def clean_application_train(con: duckdb.DuckDBPyConnection) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Clean application_train.csv -> application_clean.parquet.
    Preserves all 307,511 records, unique SK_ID_CURR, and unmodified TARGET.
    """
    src = _sql_path(RAW_FILES["application_train"])
    dst = _sql_path(PROCESSED_FILES["application_clean"])
    print(f"[Task 2] Cleaning application_train.csv -> {PROCESSED_FILES['application_clean'].name}...", flush=True)

    con.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE app_raw AS
        SELECT * FROM read_csv_auto(
            '{src}',
            header=true,
            sample_size=200000,
            nullstr=['', 'NA', 'NULL', 'NaN']
        )
        """
    )

    counts = con.execute(
        f"""
        SELECT
            COUNT(*) AS raw_rows,
            COUNT(DISTINCT SK_ID_CURR) AS distinct_curr,
            COUNT(*) FILTER (WHERE DAYS_EMPLOYED = {DAYS_SENTINEL}) AS emp_sentinel,
            COUNT(*) FILTER (WHERE CODE_GENDER = 'XNA') AS gender_xna,
            COUNT(*) FILTER (WHERE ORGANIZATION_TYPE = 'XNA') AS org_xna,
            COUNT(*) FILTER (WHERE OWN_CAR_AGE > 60) AS car_age_gt_60,
            COUNT(*) FILTER (WHERE AMT_INCOME_TOTAL > 10000000) AS income_gt_10m,
            COUNT(*) FILTER (WHERE OBS_30_CNT_SOCIAL_CIRCLE > 100) AS obs30_gt_100
        FROM app_raw
        """
    ).fetchone()

    raw_rows, distinct_curr, emp_sentinel, gender_xna, org_xna, car_gt60, inc_gt10m, obs_gt100 = [int(x) for x in counts]

    # Build cleaned table preserving all original columns (with cleaned values) + transparent flags & ratios
    raw_cols = [r[0] for r in con.execute("DESCRIBE app_raw").fetchall()]
    select_parts: list[str] = []
    for col in raw_cols:
        if col == "DAYS_EMPLOYED":
            select_parts.append(
                f"CASE WHEN a.DAYS_EMPLOYED = {DAYS_SENTINEL} THEN NULL ELSE a.DAYS_EMPLOYED END AS DAYS_EMPLOYED"
            )
        elif col == "CODE_GENDER":
            select_parts.append("CASE WHEN a.CODE_GENDER = 'XNA' THEN NULL ELSE a.CODE_GENDER END AS CODE_GENDER")
        elif col == "ORGANIZATION_TYPE":
            select_parts.append(
                "CASE WHEN a.ORGANIZATION_TYPE = 'XNA' THEN NULL ELSE a.ORGANIZATION_TYPE END AS ORGANIZATION_TYPE"
            )
        else:
            select_parts.append(f'a."{col}"')

    # Add transparent anomaly flags and derived application-time financial ratios
    derived_exprs = [
        f"CASE WHEN a.DAYS_EMPLOYED = {DAYS_SENTINEL} THEN 1 ELSE 0 END AS FLAG_DAYS_EMPLOYED_ANOMALY",
        "CASE WHEN a.ORGANIZATION_TYPE = 'XNA' THEN 1 ELSE 0 END AS FLAG_ORGANIZATION_XNA",
        "ROUND(-a.DAYS_BIRTH / 365.25, 2) AS AGE_YEARS",
        f"CASE WHEN a.DAYS_EMPLOYED = {DAYS_SENTINEL} OR a.DAYS_EMPLOYED IS NULL THEN NULL ELSE ROUND(-a.DAYS_EMPLOYED / 365.25, 2) END AS EMPLOYMENT_YEARS",
        "CASE WHEN a.AMT_INCOME_TOTAL > 0 THEN ROUND(a.AMT_CREDIT / a.AMT_INCOME_TOTAL, 4) ELSE NULL END AS CREDIT_TO_INCOME_RATIO",
        "CASE WHEN a.AMT_INCOME_TOTAL > 0 AND a.AMT_ANNUITY IS NOT NULL THEN ROUND(a.AMT_ANNUITY / a.AMT_INCOME_TOTAL, 4) ELSE NULL END AS ANNUITY_TO_INCOME_RATIO",
        "CASE WHEN a.AMT_GOODS_PRICE > 0 THEN ROUND(a.AMT_CREDIT / a.AMT_GOODS_PRICE, 4) ELSE NULL END AS CREDIT_TO_GOODS_RATIO",
        "CASE WHEN a.AMT_CREDIT > 0 AND a.AMT_ANNUITY IS NOT NULL THEN ROUND(a.AMT_ANNUITY / a.AMT_CREDIT, 6) ELSE NULL END AS ANNUITY_TO_CREDIT_RATIO",
        "CASE WHEN a.CNT_FAM_MEMBERS > 0 THEN ROUND(a.AMT_INCOME_TOTAL / a.CNT_FAM_MEMBERS, 2) ELSE NULL END AS INCOME_PER_PERSON",
        """(
            CASE WHEN a.EXT_SOURCE_1 IS NOT NULL THEN 1 ELSE 0 END +
            CASE WHEN a.EXT_SOURCE_2 IS NOT NULL THEN 1 ELSE 0 END +
            CASE WHEN a.EXT_SOURCE_3 IS NOT NULL THEN 1 ELSE 0 END
        ) AS EXT_SOURCE_COUNT""",
        """CASE
            WHEN a.EXT_SOURCE_1 IS NULL AND a.EXT_SOURCE_2 IS NULL AND a.EXT_SOURCE_3 IS NULL THEN NULL
            ELSE ROUND(
                (COALESCE(a.EXT_SOURCE_1, 0.0) + COALESCE(a.EXT_SOURCE_2, 0.0) + COALESCE(a.EXT_SOURCE_3, 0.0)) /
                (
                    CASE WHEN a.EXT_SOURCE_1 IS NOT NULL THEN 1 ELSE 0 END +
                    CASE WHEN a.EXT_SOURCE_2 IS NOT NULL THEN 1 ELSE 0 END +
                    CASE WHEN a.EXT_SOURCE_3 IS NOT NULL THEN 1 ELSE 0 END
                ), 6
            )
        END AS EXT_SOURCE_MEAN""",
    ]

    con.execute(
        f"""
        COPY (
            SELECT {', '.join(select_parts + derived_exprs)}
            FROM app_raw AS a
        ) TO '{dst}' (FORMAT PARQUET, COMPRESSION ZSTD)
        """
    )
    con.execute("DROP TABLE app_raw")

    log_rows = [
        {
            "table_name": "application_train.csv",
            "output_file": PROCESSED_FILES["application_clean"].name,
            "column_or_scope": "ALL ROWS / TARGET / SK_ID_CURR",
            "action_type": "Preservation",
            "records_affected": raw_rows,
            "rule_description": "Preserved all 307,511 training records, unique SK_ID_CURR, and unmodified TARGET.",
        },
        {
            "table_name": "application_train.csv",
            "output_file": PROCESSED_FILES["application_clean"].name,
            "column_or_scope": "DAYS_EMPLOYED",
            "action_type": "Sentinel Nullification + Flag",
            "records_affected": emp_sentinel,
            "rule_description": f"Replaced sentinel {DAYS_SENTINEL} with NULL and added FLAG_DAYS_EMPLOYED_ANOMALY (1/0).",
        },
        {
            "table_name": "application_train.csv",
            "output_file": PROCESSED_FILES["application_clean"].name,
            "column_or_scope": "CODE_GENDER",
            "action_type": "Placeholder Standardization",
            "records_affected": gender_xna,
            "rule_description": "Replaced 'XNA' gender placeholder with NULL.",
        },
        {
            "table_name": "application_train.csv",
            "output_file": PROCESSED_FILES["application_clean"].name,
            "column_or_scope": "ORGANIZATION_TYPE",
            "action_type": "Placeholder Standardization + Flag",
            "records_affected": org_xna,
            "rule_description": "Replaced 'XNA' organization placeholder with NULL and added FLAG_ORGANIZATION_XNA (1/0).",
        },
        {
            "table_name": "application_train.csv",
            "output_file": PROCESSED_FILES["application_clean"].name,
            "column_or_scope": "OWN_CAR_AGE / AMT_INCOME_TOTAL / OBS_30_CNT_SOCIAL_CIRCLE",
            "action_type": "Outlier Audit (Retained)",
            "records_affected": car_gt60 + inc_gt10m + obs_gt100,
            "rule_description": f"Retained valid extreme values without deletion (OWN_CAR_AGE>60: {car_gt60}, AMT_INCOME_TOTAL>10M: {inc_gt10m}, OBS_30>100: {obs_gt100}).",
        },
        {
            "table_name": "application_train.csv",
            "output_file": PROCESSED_FILES["application_clean"].name,
            "column_or_scope": f"{len(APPLICATION_NEAR_CONSTANT_COLS)} near-constant flags + 41 high-missing columns",
            "action_type": "Column Retention (Flagged)",
            "records_affected": raw_rows,
            "rule_description": "Retained all near-constant flags (>=99% dominant value) and >=50% missing columns per non-destructive cleaning policy.",
        },
    ]

    reconcile_rows = [
        {
            "source_table": "application_train.csv",
            "output_table": PROCESSED_FILES["application_clean"].name,
            "raw_rows": raw_rows,
            "processed_rows": raw_rows,
            "rows_excluded": 0,
            "exclusion_reason": "None (100% of training records retained)",
            "distinct_sk_id_curr": distinct_curr,
            "primary_key_unique": distinct_curr == raw_rows,
        }
    ]
    return log_rows, reconcile_rows


def clean_bureau(con: duckdb.DuckDBPyConnection) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Clean bureau.csv -> bureau_clean.parquet.
    Filters strictly to SK_ID_CURR values present in application_train.csv.
    """
    src = _sql_path(RAW_FILES["bureau"])
    app_dst = _sql_path(PROCESSED_FILES["application_clean"])
    dst = _sql_path(PROCESSED_FILES["bureau_clean"])
    print(f"[Task 3] Cleaning bureau.csv -> {PROCESSED_FILES['bureau_clean'].name}...", flush=True)

    con.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE bureau_raw AS
        SELECT * FROM read_csv_auto(
            '{src}',
            header=true,
            sample_size=200000,
            nullstr=['', 'NA', 'NULL', 'NaN']
        )
        """
    )
    con.execute(f"CREATE OR REPLACE TEMP TABLE train_curr AS SELECT DISTINCT SK_ID_CURR FROM read_parquet('{app_dst}')")

    stats = con.execute(
        f"""
        WITH matched AS (
            SELECT b.*
            FROM bureau_raw b
            INNER JOIN train_curr t USING (SK_ID_CURR)
        )
        SELECT
            (SELECT COUNT(*) FROM bureau_raw) AS raw_rows,
            COUNT(*) AS matched_rows,
            COUNT(DISTINCT SK_ID_CURR) AS distinct_curr,
            COUNT(DISTINCT SK_ID_BUREAU) AS distinct_bureau,
            COUNT(*) FILTER (WHERE AMT_CREDIT_SUM_DEBT < 0) AS neg_debt,
            COUNT(*) FILTER (WHERE AMT_CREDIT_SUM_LIMIT < 0) AS neg_limit,
            COUNT(*) FILTER (
                WHERE ABS(DAYS_CREDIT_ENDDATE) > {EXTREME_BUREAU_DATE_ABS_LIMIT}
                   OR ABS(DAYS_ENDDATE_FACT) > {EXTREME_BUREAU_DATE_ABS_LIMIT}
                   OR ABS(DAYS_CREDIT_UPDATE) > {EXTREME_BUREAU_DATE_ABS_LIMIT}
            ) AS extreme_dates,
            COUNT(*) FILTER (WHERE DAYS_CREDIT_UPDATE > 0) AS post_app_update,
            COUNT(*) FILTER (
                WHERE DAYS_CREDIT = 0 OR DAYS_CREDIT_UPDATE = 0 OR DAYS_ENDDATE_FACT = 0
            ) AS time_zero_rows,
            COUNT(*) FILTER (
                WHERE DAYS_CREDIT >= 0 OR DAYS_CREDIT_UPDATE >= 0 OR DAYS_ENDDATE_FACT >= 0
            ) AS non_strict_pre_app_rows
        FROM matched
        """
    ).fetchone()

    (
        raw_rows,
        matched_rows,
        distinct_curr,
        distinct_bureau,
        neg_debt,
        neg_limit,
        extreme_dates,
        post_app_update,
        time_zero_rows,
        non_strict_pre_app_rows,
    ) = [int(x) for x in stats]
    excluded_rows = raw_rows - matched_rows

    con.execute(
        f"""
        COPY (
            SELECT
                b.*,
                CASE WHEN b.AMT_CREDIT_SUM_DEBT < 0 THEN 1 ELSE 0 END AS FLAG_NEGATIVE_DEBT,
                CASE WHEN b.AMT_CREDIT_SUM_DEBT < 0 THEN 0.0 ELSE b.AMT_CREDIT_SUM_DEBT END AS AMT_CREDIT_SUM_DEBT_NONNEG,
                CASE WHEN b.AMT_CREDIT_SUM_LIMIT < 0 THEN 1 ELSE 0 END AS FLAG_NEGATIVE_LIMIT,
                CASE
                    WHEN ABS(b.DAYS_CREDIT_ENDDATE) > {EXTREME_BUREAU_DATE_ABS_LIMIT}
                      OR ABS(b.DAYS_ENDDATE_FACT) > {EXTREME_BUREAU_DATE_ABS_LIMIT}
                      OR ABS(b.DAYS_CREDIT_UPDATE) > {EXTREME_BUREAU_DATE_ABS_LIMIT}
                    THEN 1 ELSE 0
                END AS FLAG_EXTREME_BUREAU_DATE,
                CASE
                    WHEN ABS(b.DAYS_CREDIT_ENDDATE) > {EXTREME_BUREAU_DATE_ABS_LIMIT} THEN NULL
                    ELSE b.DAYS_CREDIT_ENDDATE
                END AS DAYS_CREDIT_ENDDATE_CLEAN,
                CASE WHEN b.DAYS_CREDIT_UPDATE > 0 THEN 1 ELSE 0 END AS FLAG_POST_APPLICATION_UPDATE,
                CASE
                    WHEN b.DAYS_CREDIT = 0 OR b.DAYS_CREDIT_UPDATE = 0 OR b.DAYS_ENDDATE_FACT = 0
                    THEN 1 ELSE 0
                END AS FLAG_TIME_ZERO_BUREAU,
                CASE
                    WHEN b.DAYS_CREDIT < 0
                     AND (b.DAYS_CREDIT_UPDATE IS NULL OR b.DAYS_CREDIT_UPDATE < 0)
                     AND (b.DAYS_ENDDATE_FACT IS NULL OR b.DAYS_ENDDATE_FACT < 0)
                    THEN 1 ELSE 0
                END AS IS_STRICT_PRE_APP_BUREAU,
                CASE WHEN b.CREDIT_ACTIVE = 'Active' THEN 1 ELSE 0 END AS IS_ACTIVE_CREDIT,
                CASE WHEN b.CREDIT_ACTIVE = 'Closed' THEN 1 ELSE 0 END AS IS_CLOSED_CREDIT,
                CASE WHEN COALESCE(b.CREDIT_DAY_OVERDUE, 0) > 0 OR COALESCE(b.AMT_CREDIT_SUM_OVERDUE, 0) > 0 THEN 1 ELSE 0 END AS HAS_OVERDUE_FLAG,
                CASE
                    WHEN b.AMT_CREDIT_SUM > 0 AND b.AMT_CREDIT_SUM_DEBT IS NOT NULL
                    THEN GREATEST(b.AMT_CREDIT_SUM_DEBT, 0.0) / b.AMT_CREDIT_SUM
                    ELSE NULL
                END AS BUREAU_DEBT_TO_CREDIT_RATIO
            FROM bureau_raw b
            INNER JOIN train_curr t USING (SK_ID_CURR)
        ) TO '{dst}' (FORMAT PARQUET, COMPRESSION ZSTD)
        """
    )
    con.execute("DROP TABLE bureau_raw")

    log_rows = [
        {
            "table_name": "bureau.csv",
            "output_file": PROCESSED_FILES["bureau_clean"].name,
            "column_or_scope": "SK_ID_CURR",
            "action_type": "Scope Filter (Train Cohort)",
            "records_affected": excluded_rows,
            "rule_description": "Filtered to SK_ID_CURR present in application_train.csv (excluded unlabeled application_test.csv records).",
        },
        {
            "table_name": "bureau.csv",
            "output_file": PROCESSED_FILES["bureau_clean"].name,
            "column_or_scope": "AMT_CREDIT_SUM_DEBT / AMT_CREDIT_SUM_LIMIT",
            "action_type": "Negative Value Flag + Non-Negative Helper",
            "records_affected": neg_debt + neg_limit,
            "rule_description": f"Preserved raw values, added FLAG_NEGATIVE_DEBT ({neg_debt:,} rows), FLAG_NEGATIVE_LIMIT ({neg_limit:,} rows), and AMT_CREDIT_SUM_DEBT_NONNEG.",
        },
        {
            "table_name": "bureau.csv",
            "output_file": PROCESSED_FILES["bureau_clean"].name,
            "column_or_scope": "DAYS_CREDIT_ENDDATE / DAYS_ENDDATE_FACT / DAYS_CREDIT_UPDATE",
            "action_type": "Extreme Date Outlier Flag + Clean Copy",
            "records_affected": extreme_dates,
            "rule_description": f"Flagged |days| > {EXTREME_BUREAU_DATE_ABS_LIMIT} (~100 yrs) via FLAG_EXTREME_BUREAU_DATE and created DAYS_CREDIT_ENDDATE_CLEAN.",
        },
        {
            "table_name": "bureau.csv",
            "output_file": PROCESSED_FILES["bureau_clean"].name,
            "column_or_scope": "DAYS_CREDIT / DAYS_CREDIT_UPDATE / DAYS_ENDDATE_FACT",
            "action_type": "Temporal Boundary Flags (Retained in Entity Table)",
            "records_affected": non_strict_pre_app_rows,
            "rule_description": (
                f"Retained all {matched_rows:,} train rows and added FLAG_POST_APPLICATION_UPDATE ({post_app_update} rows with DAYS_CREDIT_UPDATE > 0), "
                f"FLAG_TIME_ZERO_BUREAU ({time_zero_rows} rows at t=0), and IS_STRICT_PRE_APP_BUREAU (excludes {non_strict_pre_app_rows} rows for application-time features)."
            ),
        },
    ]

    reconcile_rows = [
        {
            "source_table": "bureau.csv",
            "output_table": PROCESSED_FILES["bureau_clean"].name,
            "raw_rows": raw_rows,
            "processed_rows": matched_rows,
            "rows_excluded": excluded_rows,
            "exclusion_reason": "Excluded rows belonging solely to unlabeled application_test.csv SK_ID_CURR values",
            "distinct_sk_id_curr": distinct_curr,
            "primary_key_unique": distinct_bureau == matched_rows,
        }
    ]
    return log_rows, reconcile_rows


def clean_previous_application(con: duckdb.DuckDBPyConnection) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Clean previous_application.csv -> previous_application_clean.parquet.
    Filters strictly to SK_ID_CURR values present in application_train.csv.
    """
    src = _sql_path(RAW_FILES["previous_application"])
    app_dst = _sql_path(PROCESSED_FILES["application_clean"])
    dst = _sql_path(PROCESSED_FILES["previous_application_clean"])
    print(f"[Task 4] Cleaning previous_application.csv -> {PROCESSED_FILES['previous_application_clean'].name}...", flush=True)

    con.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE prev_raw AS
        SELECT * FROM read_csv_auto(
            '{src}',
            header=true,
            sample_size=200000,
            nullstr=['', 'NA', 'NULL', 'NaN']
        )
        """
    )
    con.execute(f"CREATE OR REPLACE TEMP TABLE train_curr AS SELECT DISTINCT SK_ID_CURR FROM read_parquet('{app_dst}')")

    sentinel_any_cond = " OR ".join(f"p.{c} = {DAYS_SENTINEL}" for c in PREV_APP_DAYS_SENTINEL_COLS)
    placeholder_sum_expr = " + ".join(
        f"COUNT(*) FILTER (WHERE p.{c} IN ('XNA', 'XAP'))" for c in PREV_APP_PLACEHOLDER_COLS
    )

    stats = con.execute(
        f"""
        WITH matched AS (
            SELECT p.*
            FROM prev_raw p
            INNER JOIN train_curr t USING (SK_ID_CURR)
        )
        SELECT
            (SELECT COUNT(*) FROM prev_raw) AS raw_rows,
            COUNT(*) AS matched_rows,
            COUNT(DISTINCT SK_ID_CURR) AS distinct_curr,
            COUNT(DISTINCT SK_ID_PREV) AS distinct_prev,
            COUNT(*) FILTER (WHERE {sentinel_any_cond}) AS rows_with_365243,
            COUNT(*) FILTER (WHERE p.SELLERPLACE_AREA = -1) AS seller_neg1,
            COUNT(*) FILTER (WHERE p.AMT_DOWN_PAYMENT < 0) AS neg_down_pay,
            ({placeholder_sum_expr}) AS placeholder_cells
        FROM matched p
        """
    ).fetchone()

    raw_rows, matched_rows, distinct_curr, distinct_prev, rows_365243, seller_neg1, neg_down, placeholder_cells = [
        int(x) for x in stats
    ]
    excluded_rows = raw_rows - matched_rows

    raw_cols = [r[0] for r in con.execute("DESCRIBE prev_raw").fetchall()]
    select_parts: list[str] = []
    for col in raw_cols:
        if col in PREV_APP_DAYS_SENTINEL_COLS:
            select_parts.append(f"CASE WHEN p.{col} = {DAYS_SENTINEL} THEN NULL ELSE p.{col} END AS {col}")
        elif col in PREV_APP_PLACEHOLDER_COLS:
            select_parts.append(f"CASE WHEN p.{col} IN ('XNA', 'XAP') THEN NULL ELSE p.{col} END AS {col}")
        elif col == "SELLERPLACE_AREA":
            select_parts.append("CASE WHEN p.SELLERPLACE_AREA = -1 THEN NULL ELSE p.SELLERPLACE_AREA END AS SELLERPLACE_AREA")
        else:
            select_parts.append(f'p."{col}"')

    derived_exprs = [
        f"CASE WHEN ({sentinel_any_cond}) THEN 1 ELSE 0 END AS FLAG_PREV_DAYS_ANOMALY",
        "CASE WHEN p.NAME_CONTRACT_STATUS = 'Approved' THEN 1 ELSE 0 END AS IS_APPROVED",
        "CASE WHEN p.NAME_CONTRACT_STATUS = 'Refused' THEN 1 ELSE 0 END AS IS_REFUSED",
        "CASE WHEN p.NAME_CONTRACT_STATUS = 'Canceled' THEN 1 ELSE 0 END AS IS_CANCELED",
        "CASE WHEN p.NAME_CONTRACT_STATUS = 'Unused offer' THEN 1 ELSE 0 END AS IS_UNUSED_OFFER",
        "CASE WHEN p.AMT_APPLICATION > 0 AND p.AMT_CREDIT IS NOT NULL THEN ROUND(p.AMT_CREDIT / p.AMT_APPLICATION, 4) ELSE NULL END AS CREDIT_TO_APPLICATION_RATIO",
        "CASE WHEN p.AMT_APPLICATION IS NOT NULL AND p.AMT_CREDIT IS NOT NULL THEN ROUND(p.AMT_CREDIT - p.AMT_APPLICATION, 2) ELSE NULL END AS APPROVAL_AMOUNT_DIFF",
    ]

    con.execute(
        f"""
        COPY (
            SELECT {', '.join(select_parts + derived_exprs)}
            FROM prev_raw p
            INNER JOIN train_curr t USING (SK_ID_CURR)
        ) TO '{dst}' (FORMAT PARQUET, COMPRESSION ZSTD)
        """
    )
    con.execute("DROP TABLE prev_raw")

    log_rows = [
        {
            "table_name": "previous_application.csv",
            "output_file": PROCESSED_FILES["previous_application_clean"].name,
            "column_or_scope": "SK_ID_CURR",
            "action_type": "Scope Filter (Train Cohort)",
            "records_affected": excluded_rows,
            "rule_description": "Filtered to SK_ID_CURR present in application_train.csv (excluded unlabeled application_test.csv records).",
        },
        {
            "table_name": "previous_application.csv",
            "output_file": PROCESSED_FILES["previous_application_clean"].name,
            "column_or_scope": ", ".join(PREV_APP_DAYS_SENTINEL_COLS),
            "action_type": "Sentinel Nullification + Flag",
            "records_affected": rows_365243,
            "rule_description": f"Replaced {DAYS_SENTINEL} sentinel with NULL across 5 DAYS_* columns and added FLAG_PREV_DAYS_ANOMALY.",
        },
        {
            "table_name": "previous_application.csv",
            "output_file": PROCESSED_FILES["previous_application_clean"].name,
            "column_or_scope": "10 Categorical Columns",
            "action_type": "Placeholder Standardization",
            "records_affected": placeholder_cells,
            "rule_description": "Replaced 'XNA' and 'XAP' placeholder strings with NULL across 10 categorical columns (cell count logged).",
        },
        {
            "table_name": "previous_application.csv",
            "output_file": PROCESSED_FILES["previous_application_clean"].name,
            "column_or_scope": "SELLERPLACE_AREA / AMT_DOWN_PAYMENT",
            "action_type": "Invalid Value Handling",
            "records_affected": seller_neg1 + neg_down,
            "rule_description": f"Converted SELLERPLACE_AREA = -1 ({seller_neg1:,} rows) to NULL; retained {neg_down} minor negative AMT_DOWN_PAYMENT rows (-0.9).",
        },
        {
            "table_name": "previous_application.csv",
            "output_file": PROCESSED_FILES["previous_application_clean"].name,
            "column_or_scope": "RATE_INTEREST_* / AMT_* / CNT_PAYMENT",
            "action_type": "Missing Preservation",
            "records_affected": matched_rows,
            "rule_description": "Preserved missing values as NULL (did NOT impute missing amounts, rates, or terms to zero).",
        },
    ]

    reconcile_rows = [
        {
            "source_table": "previous_application.csv",
            "output_table": PROCESSED_FILES["previous_application_clean"].name,
            "raw_rows": raw_rows,
            "processed_rows": matched_rows,
            "rows_excluded": excluded_rows,
            "exclusion_reason": "Excluded rows belonging solely to unlabeled application_test.csv SK_ID_CURR values",
            "distinct_sk_id_curr": distinct_curr,
            "primary_key_unique": distinct_prev == matched_rows,
        }
    ]
    return log_rows, reconcile_rows


def run_data_cleaning() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Execute Tasks 2, 3, and 4 and return (cleaning_log_df, reconciliation_df)."""
    start = time.perf_counter()
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(":memory:")
    con.execute("SET memory_limit='2GB'; SET threads=4;")

    all_logs: list[dict[str, Any]] = []
    all_reconcile: list[dict[str, Any]] = []

    for fn in (clean_application_train, clean_bureau, clean_previous_application):
        logs, rec = fn(con)
        all_logs.extend(logs)
        all_reconcile.extend(rec)

    con.close()
    elapsed = time.perf_counter() - start
    print(f"Tasks 2-4 cleaning completed in {elapsed:.2f}s.", flush=True)
    return pd.DataFrame(all_logs), pd.DataFrame(all_reconcile)


if __name__ == "__main__":
    logs_df, rec_df = run_data_cleaning()
    print(logs_df.to_string(index=False))
    print("\nReconciliation:")
    print(rec_df.to_string(index=False))
