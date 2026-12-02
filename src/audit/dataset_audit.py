"""
Phase 1 Dataset Audit Script
============================
Memory-efficient audit of the raw Home Credit Default Risk CSV dataset using DuckDB
and Pandas. Reads source CSVs in read-only mode without modifying any raw files,
and generates structured CSV and Markdown audit reports.

Usage:
    python src/audit/dataset_audit.py
    python src/audit/dataset_audit.py --input-dir ../home-credit-default-risk --output-dir reports/audit
"""

from __future__ import annotations

import argparse
import re
import tempfile
import time
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

KEY_COLUMNS = ("SK_ID_CURR", "SK_ID_BUREAU", "SK_ID_PREV")

COMPOSITE_KEY_CANDIDATES: dict[str, list[tuple[str, ...]]] = {
    "bureau_balance.csv": [("SK_ID_BUREAU", "MONTHS_BALANCE")],
    "POS_CASH_balance.csv": [("SK_ID_PREV", "MONTHS_BALANCE")],
    "credit_card_balance.csv": [("SK_ID_PREV", "MONTHS_BALANCE")],
    "installments_payments.csv": [
        ("SK_ID_PREV", "NUM_INSTALMENT_VERSION", "NUM_INSTALMENT_NUMBER"),
        (
            "SK_ID_PREV",
            "NUM_INSTALMENT_VERSION",
            "NUM_INSTALMENT_NUMBER",
            "DAYS_ENTRY_PAYMENT",
        ),
    ],
    "HomeCredit_columns_description.csv": [("Table", "Row")],
}

IMPORTANT_CATEGORICAL_HINTS = (
    "NAME_",
    "CODE_",
    "FLAG_",
    "OCCUPATION_",
    "ORGANIZATION_",
    "CREDIT_ACTIVE",
    "CREDIT_CURRENCY",
    "CREDIT_TYPE",
    "STATUS",
    "CHANNEL_TYPE",
    "PRODUCT_COMBINATION",
    "WEEKDAY_",
    "WALLSMATERIAL_",
    "HOUSETYPE_",
    "FONDKAPREMONT_",
    "EMERGENCYSTATE_",
)

NUMERIC_TYPES = {
    "TINYINT",
    "SMALLINT",
    "INTEGER",
    "BIGINT",
    "HUGEINT",
    "UTINYINT",
    "USMALLINT",
    "UINTEGER",
    "UBIGINT",
    "FLOAT",
    "DOUBLE",
    "DECIMAL",
}

DATE_REGEX = r"^(\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]\d{2,4})(\s+\d{1,2}:\d{2}(:\d{2})?)?$"
NUMERIC_STRING_REGEX = r"^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$"


def quote_ident(identifier: str) -> str:
    """Safely quote a DuckDB SQL identifier."""
    return '"' + identifier.replace('"', '""') + '"'


def is_numeric_duckdb_type(dtype: str) -> bool:
    """Return True if the DuckDB type string represents a numeric type."""
    base = dtype.split("(")[0].upper()
    return base in NUMERIC_TYPES


def read_columns_description(csv_path: Path) -> pd.DataFrame:
    """Read HomeCredit_columns_description.csv safely with encoding fallback."""
    last_err: Exception | None = None
    for enc in ("utf-8", "cp1252", "latin1"):
        try:
            df = pd.read_csv(csv_path, encoding=enc)
            if df.columns[0].startswith("Unnamed:") or df.columns[0] == "":
                df = df.rename(columns={df.columns[0]: "row_index"})
            return df
        except Exception as exc:  # pragma: no cover - encoding fallback
            last_err = exc
    raise RuntimeError(f"Unable to read {csv_path}: {last_err}")


def classify_missing_severity(missing_pct: float) -> str:
    """Categorize column missingness severity."""
    if missing_pct == 0.0:
        return "Complete (0%)"
    if missing_pct < 10.0:
        return "Low (<10%)"
    if missing_pct < 50.0:
        return "Moderate (10-50%)"
    if missing_pct < 70.0:
        return "High (50-70%)"
    return "Extreme (>=70%)"


def classify_row_scale(row_count: int) -> str:
    """Categorize table size by row count."""
    if row_count < 10_000:
        return "Metadata / Reference (<10K)"
    if row_count < 100_000:
        return "Small (<100K)"
    if row_count < 1_000_000:
        return "Medium (100K-1M)"
    if row_count < 5_000_000:
        return "Large (1M-5M)"
    return "Very Large (>=5M)"


def classify_semantic_role(col_name: str, dtype: str, distinct_count: int) -> str:
    """Infer a descriptive semantic role from verified column name, dtype, and cardinality."""
    upper = col_name.upper()
    if upper in KEY_COLUMNS:
        return "Identifier (Key)"
    if upper == "TARGET":
        return "Target Variable"
    if upper.startswith("DAYS_") or upper == "MONTHS_BALANCE":
        return "Relative Time Offset"
    if upper.startswith("FLAG_") or upper.startswith("REG_") or upper.startswith("LIVE_"):
        return "Binary / Indicator Flag"
    if is_numeric_duckdb_type(dtype):
        if distinct_count <= 2 and upper not in ("CNT_CHILDREN",):
            return "Binary / Low-Cardinality Numeric"
        return "Numeric"
    return "Categorical / Text"


def materialize_csv_table(con: duckdb.DuckDBPyConnection, csv_path: Path, table_ident: str) -> list[tuple[str, str]]:
    """
    Load a single CSV file into a temporary columnar DuckDB table (disk-backed temp DB)
    so the CSV is parsed only once, then dropped after profiling.
    Returns a list of (column_name, duckdb_type).
    """
    tq = quote_ident(table_ident)
    if csv_path.name == "HomeCredit_columns_description.csv":
        df_desc = read_columns_description(csv_path)
        reg_name = f"{table_ident}_df"
        con.register(reg_name, df_desc)
        con.execute(f"CREATE OR REPLACE TABLE {tq} AS SELECT * FROM {quote_ident(reg_name)}")
        con.unregister(reg_name)
    else:
        path_sql = str(csv_path.resolve()).replace("'", "''")
        con.execute(
            f"""
            CREATE OR REPLACE TABLE {tq} AS
            SELECT * FROM read_csv_auto(
                '{path_sql}',
                header=true,
                sample_size=200000,
                nullstr=['', 'NA', 'NULL', 'NaN']
            )
            """
        )
    desc_rows = con.execute(f"DESCRIBE {tq}").fetchall()
    return [(row[0], row[1]) for row in desc_rows]


def profile_columns(
    con: duckdb.DuckDBPyConnection,
    view_name: str,
    table_name: str,
    schema: list[tuple[str, str]],
    total_rows: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Profile missingness, types, distinct counts, numeric stats, and quality flags in column batches."""
    missing_rows: list[dict[str, Any]] = []
    dtype_rows: list[dict[str, Any]] = []

    batch_size = 15
    vq = quote_ident(view_name)

    for start in range(0, len(schema), batch_size):
        batch = schema[start : start + batch_size]
        select_exprs: list[str] = []
        for idx, (col_name, dtype) in enumerate(batch):
            cq = quote_ident(col_name)
            select_exprs.append(f"COUNT({cq}) AS non_null_{idx}")
            select_exprs.append(f"COUNT(DISTINCT {cq}) AS distinct_{idx}")
            if is_numeric_duckdb_type(dtype):
                select_exprs.append(f"MIN({cq}) AS min_{idx}")
                select_exprs.append(f"MAX({cq}) AS max_{idx}")
                select_exprs.append(f"COUNT(*) FILTER (WHERE {cq} < 0) AS neg_{idx}")
                select_exprs.append(f"COUNT(*) FILTER (WHERE {cq} = 0) AS zero_{idx}")
                select_exprs.append(f"COUNT(*) FILTER (WHERE {cq} = 365243) AS sent365243_{idx}")
            else:
                select_exprs.append(
                    f"COUNT(*) FILTER (WHERE UPPER(TRIM(CAST({cq} AS VARCHAR))) IN ('XNA', 'XAP')) AS xna_{idx}"
                )
                select_exprs.append(
                    f"COUNT(*) FILTER (WHERE TRIM(CAST({cq} AS VARCHAR)) = '') AS empty_{idx}"
                )
                select_exprs.append(
                    f"COUNT(*) FILTER (WHERE {cq} IS NOT NULL AND regexp_matches(TRIM(CAST({cq} AS VARCHAR)), '{NUMERIC_STRING_REGEX}')) AS numstr_{idx}"
                )
                select_exprs.append(
                    f"COUNT(*) FILTER (WHERE {cq} IS NOT NULL AND regexp_matches(TRIM(CAST({cq} AS VARCHAR)), '{DATE_REGEX}')) AS datestr_{idx}"
                )

        row_tuple = con.execute(f"SELECT {', '.join(select_exprs)} FROM {vq}").fetchone()
        col_names_res = [d[0] for d in con.description]
        stats = dict(zip(col_names_res, row_tuple))

        for idx, (col_name, dtype) in enumerate(batch):
            non_null = int(stats[f"non_null_{idx}"])
            missing_count = total_rows - non_null
            missing_pct = round((missing_count / total_rows * 100.0) if total_rows > 0 else 0.0, 4)
            distinct_count = int(stats[f"distinct_{idx}"])
            is_constant = distinct_count <= 1

            missing_rows.append(
                {
                    "table_name": table_name,
                    "column_name": col_name,
                    "data_type": dtype,
                    "total_rows": total_rows,
                    "non_null_count": non_null,
                    "missing_count": missing_count,
                    "missing_pct": missing_pct,
                    "missing_severity": classify_missing_severity(missing_pct),
                }
            )

            flags: list[str] = []
            if is_constant:
                flags.append("Constant or all-null column")
            if missing_pct >= 70.0:
                flags.append("Extreme missingness (>=70%)")
            elif missing_pct >= 50.0:
                flags.append("High missingness (>=50%)")

            min_val: Any = ""
            max_val: Any = ""
            neg_count: Any = ""
            zero_count: Any = ""
            sent_365243: Any = ""
            xna_xap_count: Any = ""
            categorical_values = ""

            if is_numeric_duckdb_type(dtype):
                min_val = stats[f"min_{idx}"]
                max_val = stats[f"max_{idx}"]
                neg_count = int(stats[f"neg_{idx}"])
                zero_count = int(stats[f"zero_{idx}"])
                sent_365243 = int(stats[f"sent365243_{idx}"])

                if sent_365243 > 0 and col_name.upper() not in KEY_COLUMNS:
                    flags.append(f"Contains 365243 sentinel ({sent_365243:,} rows)")
                if col_name.upper().startswith("DAYS_") or col_name.upper() == "MONTHS_BALANCE":
                    flags.append("Relative day/month offset (not calendar date)")
                if (col_name.upper().startswith("AMT_") or col_name.upper().startswith("CNT_")) and neg_count > 0:
                    flags.append(f"Negative values in AMT/CNT column ({neg_count:,} rows)")
                if (
                    any(col_name.upper().startswith(h) for h in IMPORTANT_CATEGORICAL_HINTS)
                    and distinct_count <= 15
                    and non_null > 0
                ):
                    categorical_values = fetch_value_summary(con, vq, col_name, limit=15)
            else:
                xna_count = int(stats[f"xna_{idx}"])
                empty_count = int(stats[f"empty_{idx}"])
                numstr_count = int(stats[f"numstr_{idx}"])
                datestr_count = int(stats[f"datestr_{idx}"])
                xna_xap_count = xna_count + empty_count

                if xna_count > 0:
                    flags.append(f"Contains XNA/XAP placeholder ({xna_count:,} rows)")
                if empty_count > 0:
                    flags.append(f"Contains empty string ({empty_count:,} rows)")
                if numstr_count > 0 and non_null > 0 and numstr_count == non_null:
                    flags.append("Numeric-looking strings stored as VARCHAR")
                elif numstr_count > 0:
                    flags.append(f"Mixed numeric strings ({numstr_count:,} rows)")
                if datestr_count > 0:
                    flags.append(f"Date-looking strings ({datestr_count:,} rows)")

                if non_null > 0:
                    limit = 30 if distinct_count <= 30 else 10
                    categorical_values = fetch_value_summary(con, vq, col_name, limit=limit)

            dtype_rows.append(
                {
                    "table_name": table_name,
                    "column_name": col_name,
                    "duckdb_type": dtype,
                    "semantic_category": classify_semantic_role(col_name, dtype, distinct_count),
                    "total_rows": total_rows,
                    "non_null_count": non_null,
                    "missing_pct": missing_pct,
                    "distinct_non_null_count": distinct_count,
                    "is_constant": is_constant,
                    "min_value": "" if min_val is None else min_val,
                    "max_value": "" if max_val is None else max_val,
                    "negative_count": neg_count,
                    "zero_count": zero_count,
                    "sentinel_365243_count": "" if col_name.upper() in KEY_COLUMNS else sent_365243,
                    "xna_xap_or_empty_count": xna_xap_count,
                    "categorical_unique_or_top_values": categorical_values,
                    "potential_parsing_or_quality_flag": "; ".join(flags) if flags else "No issues flagged",
                }
            )

    return missing_rows, dtype_rows


def fetch_value_summary(con: duckdb.DuckDBPyConnection, view_quoted: str, col_name: str, limit: int = 20) -> str:
    """Fetch value distribution summary for categorical or flag columns."""
    cq = quote_ident(col_name)
    rows = con.execute(
        f"""
        SELECT CAST({cq} AS VARCHAR) AS val, COUNT(*) AS cnt
        FROM {view_quoted}
        WHERE {cq} IS NOT NULL
        GROUP BY 1
        ORDER BY cnt DESC, val ASC
        LIMIT {limit}
        """
    ).fetchall()
    return "; ".join(f"{val} ({cnt:,})" for val, cnt in rows)


def check_duplicates_and_keys(
    con: duckdb.DuckDBPyConnection,
    view_name: str,
    table_name: str,
    col_names: list[str],
    total_rows: int,
) -> tuple[int, list[dict[str, Any]], str]:
    """
    Check exact full-row duplicates and candidate key uniqueness.
    Returns (exact_duplicate_rows, duplicate_report_rows, verified_primary_key).
    """
    vq = quote_ident(view_name)
    report_rows: list[dict[str, Any]] = []

    all_cols_group = ", ".join(quote_ident(c) for c in col_names)
    exact_dup_res = con.execute(
        f"""
        SELECT COALESCE(SUM(cnt - 1), 0)
        FROM (
            SELECT COUNT(*) AS cnt
            FROM {vq}
            GROUP BY {all_cols_group}
            HAVING COUNT(*) > 1
        )
        """
    ).fetchone()[0]
    exact_dup_rows = int(exact_dup_res)
    exact_dup_pct = round((exact_dup_rows / total_rows * 100.0) if total_rows > 0 else 0.0, 4)

    report_rows.append(
        {
            "table_name": table_name,
            "check_type": "exact_full_row",
            "key_columns": "ALL COLUMNS",
            "total_rows": total_rows,
            "null_key_rows": 0,
            "distinct_non_null_keys": total_rows - exact_dup_rows,
            "duplicate_rows_excess": exact_dup_rows,
            "duplicate_pct": exact_dup_pct,
            "is_unique_primary_key": False,
            "max_rows_per_key": "",
            "avg_rows_per_key": "",
        }
    )

    candidate_keys: list[tuple[str, ...]] = [(k,) for k in KEY_COLUMNS if k in col_names]
    for composite in COMPOSITE_KEY_CANDIDATES.get(table_name, []):
        if all(c in col_names for c in composite):
            candidate_keys.append(composite)

    verified_pks: list[str] = []
    for key_tuple in candidate_keys:
        key_label = " + ".join(key_tuple)
        quoted_cols = [quote_ident(c) for c in key_tuple]
        null_cond = " OR ".join(f"{qc} IS NULL" for qc in quoted_cols)
        not_null_cond = " AND ".join(f"{qc} IS NOT NULL" for qc in quoted_cols)
        group_expr = ", ".join(quoted_cols)

        agg = con.execute(
            f"""
            WITH grouped AS (
                SELECT {group_expr}, COUNT(*) AS cnt
                FROM {vq}
                WHERE {not_null_cond}
                GROUP BY {group_expr}
            )
            SELECT
                (SELECT COUNT(*) FROM {vq} WHERE {null_cond}) AS null_rows,
                COUNT(*) AS distinct_keys,
                COALESCE(SUM(cnt), 0) AS non_null_rows,
                COALESCE(MAX(cnt), 0) AS max_cnt,
                COALESCE(AVG(cnt), 0.0) AS avg_cnt
            FROM grouped
            """
        ).fetchone()

        null_rows = int(agg[0])
        distinct_keys = int(agg[1])
        non_null_rows = int(agg[2])
        max_cnt = int(agg[3])
        avg_cnt = round(float(agg[4]), 4)
        dup_excess = non_null_rows - distinct_keys
        dup_pct = round((dup_excess / total_rows * 100.0) if total_rows > 0 else 0.0, 4)
        is_pk = (null_rows == 0) and (distinct_keys == total_rows) and (total_rows > 0)

        if is_pk:
            verified_pks.append(key_label)

        report_rows.append(
            {
                "table_name": table_name,
                "check_type": "candidate_key",
                "key_columns": key_label,
                "total_rows": total_rows,
                "null_key_rows": null_rows,
                "distinct_non_null_keys": distinct_keys,
                "duplicate_rows_excess": dup_excess,
                "duplicate_pct": dup_pct,
                "is_unique_primary_key": is_pk,
                "max_rows_per_key": max_cnt,
                "avg_rows_per_key": avg_cnt,
            }
        )

    if verified_pks:
        verified_pk_str = verified_pks[0]
    else:
        verified_pk_str = "None verified (see duplicate_report.csv)"

    return exact_dup_rows, report_rows, verified_pk_str


def evaluate_relationships(
    con: duckdb.DuckDBPyConnection,
    key_tables: dict[tuple[str, str], str],
    uniqueness_map: dict[tuple[str, str], bool],
) -> list[dict[str, Any]]:
    """Verify foreign-key relationships and overlap across tables sharing SK_ID_CURR, SK_ID_BUREAU, or SK_ID_PREV."""
    relationship_pairs: list[tuple[str, str, str, str]] = [
        ("application_train.csv", "application_test.csv", "SK_ID_CURR", "Check train/test ID overlap"),
        ("application_train.csv", "sample_submission.csv", "SK_ID_CURR", "Check train vs submission IDs"),
        ("application_test.csv", "sample_submission.csv", "SK_ID_CURR", "Verify test vs submission 1:1 alignment"),
        ("application_train.csv", "bureau.csv", "SK_ID_CURR", "Train applicants with credit bureau history"),
        ("application_test.csv", "bureau.csv", "SK_ID_CURR", "Test applicants with credit bureau history"),
        ("application_train.csv", "previous_application.csv", "SK_ID_CURR", "Train applicants with prior Home Credit apps"),
        ("application_test.csv", "previous_application.csv", "SK_ID_CURR", "Test applicants with prior Home Credit apps"),
        ("application_train.csv", "POS_CASH_balance.csv", "SK_ID_CURR", "Train applicants with POS cash balances"),
        ("application_test.csv", "POS_CASH_balance.csv", "SK_ID_CURR", "Test applicants with POS cash balances"),
        ("application_train.csv", "credit_card_balance.csv", "SK_ID_CURR", "Train applicants with credit card balances"),
        ("application_test.csv", "credit_card_balance.csv", "SK_ID_CURR", "Test applicants with credit card balances"),
        ("application_train.csv", "installments_payments.csv", "SK_ID_CURR", "Train applicants with installment payments"),
        ("application_test.csv", "installments_payments.csv", "SK_ID_CURR", "Test applicants with installment payments"),
        ("bureau.csv", "bureau_balance.csv", "SK_ID_BUREAU", "Bureau credits to monthly bureau balances"),
        ("previous_application.csv", "POS_CASH_balance.csv", "SK_ID_PREV", "Previous loans to POS cash monthly history"),
        ("previous_application.csv", "credit_card_balance.csv", "SK_ID_PREV", "Previous loans to credit card monthly history"),
        ("previous_application.csv", "installments_payments.csv", "SK_ID_PREV", "Previous loans to installment payment history"),
    ]

    results: list[dict[str, Any]] = []
    for parent, child, join_key, note in relationship_pairs:
        if (parent, join_key) not in key_tables or (child, join_key) not in key_tables:
            continue

        pk_tbl = quote_ident(key_tables[(parent, join_key)])
        ck_tbl = quote_ident(key_tables[(child, join_key)])

        stats = con.execute(
            f"""
            SELECT
                (SELECT COUNT(*) FROM {pk_tbl}) AS p_distinct,
                (SELECT COUNT(*) FROM {ck_tbl}) AS c_distinct,
                (SELECT COUNT(*) FROM {pk_tbl} INNER JOIN {ck_tbl} USING (k)) AS matched
            """
        ).fetchone()

        p_distinct = int(stats[0])
        c_distinct = int(stats[1])
        matched = int(stats[2])
        p_cov = round((matched / p_distinct * 100.0) if p_distinct > 0 else 0.0, 4)
        c_cov = round((matched / c_distinct * 100.0) if c_distinct > 0 else 0.0, 4)
        orphan = c_distinct - matched

        p_unique = uniqueness_map.get((parent, join_key), False)
        c_unique = uniqueness_map.get((child, join_key), False)

        if matched == 0:
            cardinality = "Disjoint (0 overlap)"
        elif p_unique and c_unique:
            cardinality = "1:1"
        elif p_unique and not c_unique:
            cardinality = "1:N"
        elif not p_unique and c_unique:
            cardinality = "M:1"
        else:
            cardinality = "M:N"

        results.append(
            {
                "parent_table": parent,
                "child_table": child,
                "join_key": join_key,
                "parent_distinct_keys": p_distinct,
                "parent_is_unique": p_unique,
                "child_distinct_keys": c_distinct,
                "child_is_unique": c_unique,
                "matched_distinct_keys": matched,
                "parent_coverage_pct": p_cov,
                "child_coverage_pct": c_cov,
                "child_orphan_keys": orphan,
                "inferred_cardinality": cardinality,
                "notes": note,
            }
        )

    # Also evaluate combined (application_train + application_test) SK_ID_CURR coverage against child tables
    if ("application_train.csv", "SK_ID_CURR") in key_tables and ("application_test.csv", "SK_ID_CURR") in key_tables:
        train_kt = quote_ident(key_tables[("application_train.csv", "SK_ID_CURR")])
        test_kt = quote_ident(key_tables[("application_test.csv", "SK_ID_CURR")])
        con.execute(
            f"""
            CREATE OR REPLACE TEMP TABLE all_applications_keys AS
            SELECT k FROM {train_kt}
            UNION
            SELECT k FROM {test_kt}
            """
        )
        for child in (
            "bureau.csv",
            "previous_application.csv",
            "POS_CASH_balance.csv",
            "credit_card_balance.csv",
            "installments_payments.csv",
        ):
            if (child, "SK_ID_CURR") not in key_tables:
                continue
            ck_tbl = quote_ident(key_tables[(child, "SK_ID_CURR")])
            stats = con.execute(
                f"""
                SELECT
                    (SELECT COUNT(*) FROM all_applications_keys) AS p_distinct,
                    (SELECT COUNT(*) FROM {ck_tbl}) AS c_distinct,
                    (SELECT COUNT(*) FROM all_applications_keys INNER JOIN {ck_tbl} USING (k)) AS matched
                """
            ).fetchone()
            p_distinct, c_distinct, matched = int(stats[0]), int(stats[1]), int(stats[2])
            c_unique = uniqueness_map.get((child, "SK_ID_CURR"), False)
            results.append(
                {
                    "parent_table": "application_train+test (combined)",
                    "child_table": child,
                    "join_key": "SK_ID_CURR",
                    "parent_distinct_keys": p_distinct,
                    "parent_is_unique": True,
                    "child_distinct_keys": c_distinct,
                    "child_is_unique": c_unique,
                    "matched_distinct_keys": matched,
                    "parent_coverage_pct": round(matched / p_distinct * 100.0, 4) if p_distinct else 0.0,
                    "child_coverage_pct": round(matched / c_distinct * 100.0, 4) if c_distinct else 0.0,
                    "child_orphan_keys": c_distinct - matched,
                    "inferred_cardinality": "1:N" if not c_unique else "1:1",
                    "notes": "Combined train+test applicant coverage in child table",
                }
            )

    return results


def audit_target_variable(
    con: duckdb.DuckDBPyConnection,
    train_view: str,
    desc_df: pd.DataFrame | None,
) -> list[dict[str, Any]]:
    """Inspect TARGET distribution and class imbalance in application_train.csv."""
    vq = quote_ident(train_view)
    counts = con.execute(
        f"""
        SELECT
            COUNT(*) AS total_rows,
            COUNT(*) FILTER (WHERE "TARGET" = 0) AS target_0,
            COUNT(*) FILTER (WHERE "TARGET" = 1) AS target_1,
            COUNT(*) FILTER (WHERE "TARGET" IS NULL) AS target_null,
            COUNT(*) FILTER (WHERE "TARGET" IS NOT NULL AND "TARGET" NOT IN (0, 1)) AS target_other
        FROM {vq}
        """
    ).fetchone()

    total, c0, c1, c_null, c_other = [int(x) for x in counts]
    non_missing = total - c_null
    ratio_0_to_1 = round(c0 / c1, 4) if c1 > 0 else None

    official_desc = ""
    if desc_df is not None and "Row" in desc_df.columns and "Description" in desc_df.columns:
        match = desc_df.loc[desc_df["Row"] == "TARGET", "Description"]
        if not match.empty:
            official_desc = str(match.iloc[0])

    rows = [
        {
            "table_name": "application_train.csv",
            "target_value": "0 (Non-Default / Repaid)",
            "record_count": c0,
            "percentage_of_total": round(c0 / total * 100.0, 4) if total else 0.0,
            "percentage_of_non_missing": round(c0 / non_missing * 100.0, 4) if non_missing else 0.0,
            "majority_to_minority_ratio": ratio_0_to_1,
            "official_description": official_desc,
        },
        {
            "table_name": "application_train.csv",
            "target_value": "1 (Default / Payment Difficulties)",
            "record_count": c1,
            "percentage_of_total": round(c1 / total * 100.0, 4) if total else 0.0,
            "percentage_of_non_missing": round(c1 / non_missing * 100.0, 4) if non_missing else 0.0,
            "majority_to_minority_ratio": 1.0,
            "official_description": official_desc,
        },
        {
            "table_name": "application_train.csv",
            "target_value": "MISSING (NULL)",
            "record_count": c_null,
            "percentage_of_total": round(c_null / total * 100.0, 4) if total else 0.0,
            "percentage_of_non_missing": 0.0,
            "majority_to_minority_ratio": "",
            "official_description": official_desc,
        },
    ]
    if c_other > 0:
        rows.append(
            {
                "table_name": "application_train.csv",
                "target_value": "OTHER (Unexpected)",
                "record_count": c_other,
                "percentage_of_total": round(c_other / total * 100.0, 4) if total else 0.0,
                "percentage_of_non_missing": round(c_other / non_missing * 100.0, 4) if non_missing else 0.0,
                "majority_to_minority_ratio": "",
                "official_description": official_desc,
            }
        )
    rows.append(
        {
            "table_name": "application_train.csv",
            "target_value": "TOTAL",
            "record_count": total,
            "percentage_of_total": 100.0,
            "percentage_of_non_missing": 100.0 if c_null == 0 else round(non_missing / total * 100.0, 4),
            "majority_to_minority_ratio": ratio_0_to_1,
            "official_description": official_desc,
        }
    )
    return rows


def generate_markdown_summary(
    output_dir: Path,
    overview_df: pd.DataFrame,
    missing_df: pd.DataFrame,
    dtypes_df: pd.DataFrame,
    dup_df: pd.DataFrame,
    rel_df: pd.DataFrame,
    target_df: pd.DataFrame,
    elapsed_sec: float,
) -> None:
    """Write a comprehensive Markdown summary directly from verified audit DataFrames."""
    total_bytes = int(overview_df["file_size_bytes"].sum())
    total_mb = total_bytes / (1024 * 1024)
    total_gb = total_bytes / (1024 * 1024 * 1024)
    total_rows = int(overview_df["row_count"].sum())

    high_missing = missing_df[missing_df["missing_pct"] >= 50.0].sort_values(
        ["missing_pct", "table_name"], ascending=[False, True]
    )
    extreme_missing = missing_df[missing_df["missing_pct"] >= 70.0]
    constant_cols = dtypes_df[dtypes_df["is_constant"] == True]  # noqa: E712
    sentinel_cols = dtypes_df[
        dtypes_df["sentinel_365243_count"].astype(str).apply(lambda s: s.isdigit() and int(s) > 0)
    ]
    xna_cols = dtypes_df[
        dtypes_df["xna_xap_or_empty_count"].astype(str).apply(lambda s: s.isdigit() and int(s) > 0)
    ]
    neg_amt_cnt = dtypes_df[
        dtypes_df["potential_parsing_or_quality_flag"].str.contains("Negative values in AMT/CNT", na=False)
    ]
    date_str_cols = dtypes_df[
        dtypes_df["potential_parsing_or_quality_flag"].str.contains("Date-looking strings", na=False)
    ]
    num_str_cols = dtypes_df[
        dtypes_df["potential_parsing_or_quality_flag"].str.contains("Numeric-looking|Mixed numeric", na=False)
    ]

    exact_dups = dup_df[(dup_df["check_type"] == "exact_full_row") & (dup_df["duplicate_rows_excess"] > 0)]
    pk_rows = dup_df[(dup_df["check_type"] == "candidate_key") & (dup_df["is_unique_primary_key"] == True)]  # noqa: E712

    t0 = target_df[target_df["target_value"].str.startswith("0 ")].iloc[0]
    t1 = target_df[target_df["target_value"].str.startswith("1 ")].iloc[0]
    t_null = target_df[target_df["target_value"].str.startswith("MISSING")].iloc[0]
    t_total = target_df[target_df["target_value"] == "TOTAL"].iloc[0]
    official_desc = str(t0["official_description"])

    lines: list[str] = [
        "# Dataset Audit Summary — Home Credit Default Risk",
        "",
        f"- **Audit Runtime:** {elapsed_sec:.2f} seconds (DuckDB streaming inspection; zero raw files modified)",
        f"- **Files Audited:** {len(overview_df)} CSV files",
        f"- **Total Raw Size:** {total_mb:,.2f} MB ({total_gb:.2f} GB)",
        f"- **Total Rows Across All Tables:** {total_rows:,}",
        "",
        "## 1. Dataset Overview",
        "",
        "| File | Size (MB) | Rows | Columns | Exact Duplicates | Verified Primary Key | Missing Cells (%) |",
        "| --- | ---: | ---: | ---: | ---: | --- | ---: |",
    ]
    for _, r in overview_df.iterrows():
        lines.append(
            f"| `{r['table_name']}` | {r['file_size_mb']:,.2f} | {r['row_count']:,} | "
            f"{r['column_count']} | {r['exact_duplicate_rows']:,} | {r['verified_primary_key']} | "
            f"{r['overall_missing_pct']:.2f}% |"
        )

    lines.extend(
        [
            "",
            "## 2. Target Variable Audit (`application_train.csv`)",
            "",
            f"- **Official Definition (`HomeCredit_columns_description.csv`):** {official_desc}",
            f"- **Total Records:** {int(t_total['record_count']):,}",
            f"- **TARGET = 0 (No Payment Difficulties):** {int(t0['record_count']):,} ({t0['percentage_of_total']:.2f}%)",
            f"- **TARGET = 1 (Payment Difficulties / Default):** {int(t1['record_count']):,} ({t1['percentage_of_total']:.2f}%)",
            f"- **Missing TARGET Values:** {int(t_null['record_count']):,} ({t_null['percentage_of_total']:.2f}%)",
            f"- **Class Imbalance Ratio (0 : 1):** {t0['majority_to_minority_ratio']}:1",
            "",
            "## 3. Verified Primary Keys & Foreign-Key Relationships",
            "",
            "### Verified Unique Primary Keys",
            "",
        ]
    )
    for _, r in pk_rows.iterrows():
        lines.append(f"- `{r['table_name']}` -> `{r['key_columns']}` ({r['distinct_non_null_keys']:,} unique non-null keys)")

    lines.extend(
        [
            "",
            "### Key Join Relationships (`SK_ID_CURR`, `SK_ID_BUREAU`, `SK_ID_PREV`)",
            "",
            "| Parent Table | Child Table | Join Key | Cardinality | Parent Coverage | Child Coverage | Child Orphan Keys |",
            "| --- | --- | --- | --- | ---: | ---: | ---: |",
        ]
    )
    for _, r in rel_df.iterrows():
        lines.append(
            f"| `{r['parent_table']}` | `{r['child_table']}` | `{r['join_key']}` | "
            f"{r['inferred_cardinality']} | {r['parent_coverage_pct']:.2f}% | "
            f"{r['child_coverage_pct']:.2f}% | {r['child_orphan_keys']:,} |"
        )

    lines.extend(
        [
            "",
            "## 4. Data Quality Investigation",
            "",
            f"- **Columns with >= 50% missing values:** {len(high_missing)} (of which {len(extreme_missing)} have >= 70% missing values)",
            f"- **Constant / all-null columns (`distinct <= 1`):** {len(constant_cols)}",
            f"- **Tables with exact full-row duplicate records:** {len(exact_dups)}",
            f"- **Numeric columns containing `365243` sentinel values:** {len(sentinel_cols)}",
            f"- **Categorical/text columns containing `XNA`/`XAP`/empty strings:** {len(xna_cols)}",
            f"- **AMT/CNT columns containing negative values:** {len(neg_amt_cnt)}",
            f"- **VARCHAR columns with numeric-looking strings:** {len(num_str_cols)}",
            f"- **VARCHAR columns with calendar date strings:** {len(date_str_cols)}",
            "",
        ]
    )

    if not exact_dups.empty:
        lines.append("### Exact Full-Row Duplicates Detected")
        lines.append("")
        for _, r in exact_dups.iterrows():
            lines.append(
                f"- `{r['table_name']}`: {int(r['duplicate_rows_excess']):,} exact duplicate rows ({r['duplicate_pct']:.4f}%)"
            )
        lines.append("")

    if not sentinel_cols.empty:
        lines.append("### Numeric Sentinel Value `365243` Occurrences")
        lines.append("")
        for _, r in sentinel_cols.iterrows():
            lines.append(
                f"- `{r['table_name']}.{r['column_name']}`: {int(r['sentinel_365243_count']):,} rows "
                f"(min={r['min_value']}, max={r['max_value']})"
            )
        lines.append("")

    if not neg_amt_cnt.empty:
        lines.append("### Negative Values in Amount / Count (`AMT_*` / `CNT_*`) Columns")
        lines.append("")
        for _, r in neg_amt_cnt.iterrows():
            lines.append(
                f"- `{r['table_name']}.{r['column_name']}`: {int(r['negative_count']):,} negative rows "
                f"(min={r['min_value']}, max={r['max_value']})"
            )
        lines.append("")

    if not constant_cols.empty:
        lines.append("### Constant Columns")
        lines.append("")
        for _, r in constant_cols.iterrows():
            lines.append(f"- `{r['table_name']}.{r['column_name']}` (distinct non-null={r['distinct_non_null_count']})")
        lines.append("")

    if not xna_cols.empty:
        lines.append("### Text Columns with `XNA` / `XAP` / Empty Strings")
        lines.append("")
        for _, r in xna_cols.iterrows():
            lines.append(f"- `{r['table_name']}.{r['column_name']}`: {int(r['xna_xap_or_empty_count']):,} rows")
        lines.append("")

    lines.extend(
        [
            "### Top 20 Highest-Missingness Columns",
            "",
            "| Table | Column | Missing Count | Missing % |",
            "| --- | --- | ---: | ---: |",
        ]
    )
    for _, r in high_missing.head(20).iterrows():
        lines.append(f"| `{r['table_name']}` | `{r['column_name']}` | {int(r['missing_count']):,} | {r['missing_pct']:.2f}% |")

    lines.extend(
        [
            "",
            "### Date & Numeric Parsing Observations",
            "",
            "- Time columns across all transactional/application tables (`DAYS_BIRTH`, `DAYS_EMPLOYED`, `DAYS_CREDIT`, `DAYS_INSTALMENT`, `MONTHS_BALANCE`, etc.) are stored as relative integer/float day or month offsets relative to the current application date, rather than calendar date strings.",
            "- No columns are dropped automatically in Phase 1; cleaning and feature selection decisions belong to Phase 2.",
            "",
        ]
    )

    (output_dir / "dataset_audit_summary.md").write_text("\n".join(lines), encoding="utf-8")


def run_audit(input_dir: Path, output_dir: Path) -> None:
    """Execute the full Phase 1 audit across all CSV files in input_dir."""
    start_time = time.perf_counter()
    if not input_dir.exists():
        raise FileNotFoundError(f"Input directory not found: {input_dir}")

    csv_files = sorted(input_dir.glob("*.csv"), key=lambda p: p.name.lower())
    if not csv_files:
        raise FileNotFoundError(f"No CSV files found in {input_dir}")

    output_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="duckdb_audit_") as tmp_dir:
        db_path = Path(tmp_dir) / "audit.duckdb"
        con = duckdb.connect(database=str(db_path))
        con.execute("SET memory_limit='2GB'")
        con.execute("SET threads=4")

        overview_rows: list[dict[str, Any]] = []
        all_missing_rows: list[dict[str, Any]] = []
        all_dtype_rows: list[dict[str, Any]] = []
        all_dup_rows: list[dict[str, Any]] = []

        key_tables: dict[tuple[str, str], str] = {}
        uniqueness_map: dict[tuple[str, str], bool] = {}
        desc_path = input_dir / "HomeCredit_columns_description.csv"
        desc_df: pd.DataFrame | None = read_columns_description(desc_path) if desc_path.exists() else None
        target_rows: list[dict[str, Any]] | None = None

        for idx, csv_path in enumerate(csv_files):
            table_name = csv_path.name
            table_ident = f"tbl_{idx}_{re.sub(r'[^a-zA-Z0-9_]', '_', csv_path.stem)}"
            file_bytes = csv_path.stat().st_size
            file_mb = round(file_bytes / (1024 * 1024), 4)

            print(f"[{idx + 1}/{len(csv_files)}] Auditing {table_name} ({file_mb:.2f} MB)...", flush=True)

            schema = materialize_csv_table(con, csv_path, table_ident)
            col_names = [c for c, _ in schema]

            total_rows = int(con.execute(f"SELECT COUNT(*) FROM {quote_ident(table_ident)}").fetchone()[0])

            missing_rows, dtype_rows = profile_columns(con, table_ident, table_name, schema, total_rows)
            all_missing_rows.extend(missing_rows)
            all_dtype_rows.extend(dtype_rows)

            exact_dups, dup_rows, verified_pk = check_duplicates_and_keys(
                con, table_ident, table_name, col_names, total_rows
            )
            all_dup_rows.extend(dup_rows)

            for dr in dup_rows:
                if dr["check_type"] == "candidate_key" and " + " not in dr["key_columns"]:
                    uniqueness_map[(table_name, dr["key_columns"])] = bool(dr["is_unique_primary_key"])

            # Save distinct key columns into compact lookup tables before dropping main table
            for key_col in KEY_COLUMNS:
                if key_col in col_names:
                    kt_name = f"keys_{idx}_{key_col}"
                    con.execute(
                        f"""
                        CREATE TABLE {quote_ident(kt_name)} AS
                        SELECT DISTINCT {quote_ident(key_col)} AS k
                        FROM {quote_ident(table_ident)}
                        WHERE {quote_ident(key_col)} IS NOT NULL
                        """
                    )
                    key_tables[(table_name, key_col)] = kt_name

            if table_name == "application_train.csv":
                print("Auditing TARGET distribution in application_train.csv...", flush=True)
                target_rows = audit_target_variable(con, table_ident, desc_df)

            # Drop materialized table immediately to keep disk/memory footprint minimal
            con.execute(f"DROP TABLE IF EXISTS {quote_ident(table_ident)}")

            total_missing_cells = sum(r["missing_count"] for r in missing_rows)
            total_cells = total_rows * len(col_names)
            overall_missing_pct = round((total_missing_cells / total_cells * 100.0) if total_cells > 0 else 0.0, 4)

            overview_rows.append(
                {
                    "table_name": table_name,
                    "file_size_mb": file_mb,
                    "file_size_bytes": file_bytes,
                    "row_count": total_rows,
                    "column_count": len(col_names),
                    "row_scale_category": classify_row_scale(total_rows),
                    "total_missing_cells": total_missing_cells,
                    "overall_missing_pct": overall_missing_pct,
                    "columns_with_missing_count": sum(1 for r in missing_rows if r["missing_count"] > 0),
                    "columns_gt_50pct_missing": sum(1 for r in missing_rows if r["missing_pct"] >= 50.0),
                    "constant_columns_count": sum(1 for r in dtype_rows if r["is_constant"]),
                    "exact_duplicate_rows": exact_dups,
                    "exact_duplicate_pct": round((exact_dups / total_rows * 100.0) if total_rows > 0 else 0.0, 4),
                    "has_sk_id_curr": "SK_ID_CURR" in col_names,
                    "has_sk_id_bureau": "SK_ID_BUREAU" in col_names,
                    "has_sk_id_prev": "SK_ID_PREV" in col_names,
                    "verified_primary_key": verified_pk,
                    "column_names": "|".join(col_names),
                }
            )

        print("Evaluating cross-table relationships (SK_ID_CURR, SK_ID_BUREAU, SK_ID_PREV)...", flush=True)
        rel_rows = evaluate_relationships(con, key_tables, uniqueness_map)

        if target_rows is None:
            raise FileNotFoundError("application_train.csv is required for TARGET audit.")

        con.close()

    overview_df = pd.DataFrame(overview_rows)
    missing_df = pd.DataFrame(all_missing_rows)
    dtypes_df = pd.DataFrame(all_dtype_rows)
    dup_df = pd.DataFrame(all_dup_rows)
    rel_df = pd.DataFrame(rel_rows)
    target_df = pd.DataFrame(target_rows)

    overview_df.to_csv(output_dir / "dataset_overview.csv", index=False)
    missing_df.to_csv(output_dir / "missing_values_report.csv", index=False)
    dtypes_df.to_csv(output_dir / "data_types_report.csv", index=False)
    dup_df.to_csv(output_dir / "duplicate_report.csv", index=False)
    rel_df.to_csv(output_dir / "relationship_report.csv", index=False)
    target_df.to_csv(output_dir / "target_distribution.csv", index=False)

    elapsed = time.perf_counter() - start_time
    generate_markdown_summary(
        output_dir, overview_df, missing_df, dtypes_df, dup_df, rel_df, target_df, elapsed
    )
    print(f"Audit completed in {elapsed:.2f}s. Reports written to: {output_dir.resolve()}")


def parse_args() -> argparse.Namespace:
    project_root = Path(__file__).resolve().parents[2]
    default_input = project_root.parent / "home-credit-default-risk"
    default_output = project_root / "reports" / "audit"

    parser = argparse.ArgumentParser(description="Audit raw Home Credit Default Risk CSV files.")
    parser.add_argument("--input-dir", type=Path, default=default_input, help="Directory with raw CSV files.")
    parser.add_argument("--output-dir", type=Path, default=default_output, help="Directory for audit reports.")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    run_audit(args.input_dir, args.output_dir)
