"""
Final Phase 3 Preflight — Validate All Five Analytical Views
===========================================================
Connects strictly in READ-ONLY mode to `data/database/credit_risk.duckdb`
to validate SK_ID_CURR uniqueness, non-nullness, and LEFT JOIN row-preservation
across all five analytical views.

Outputs:
  - reports/database/julius_verification/final_view_key_validation.csv
  - Appends/updates Section 6 in reports/database/julius_verification/JULIUS_DATABASE_VERIFICATION.md

Usage:
    python src/database/validate_views_preflight.py
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "database" / "credit_risk.duckdb"
OUT_DIR = PROJECT_ROOT / "reports" / "database" / "julius_verification"
CSV_PATH = OUT_DIR / "final_view_key_validation.csv"
MD_PATH = OUT_DIR / "JULIUS_DATABASE_VERIFICATION.md"

VIEWS = (
    "vw_application_risk_overview",
    "vw_borrower_credit_profile",
    "vw_repayment_behavior",
    "vw_credit_exposure",
    "vw_borrower_risk_segments",
)

SECONDARY_VIEWS = VIEWS[1:]


def run_preflight() -> tuple[pd.DataFrame, float, int, int]:
    """Run live SK_ID_CURR and LEFT JOIN checks across all 5 views in read-only mode."""
    t_start = time.perf_counter()
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database not found: {DB_PATH}")

    size_before = DB_PATH.stat().st_size
    con = duckdb.connect(database=str(DB_PATH), read_only=True)
    con.execute("SET memory_limit='2GB'; SET threads=4;")

    rows: list[dict[str, Any]] = []
    try:
        # 1. Per-view SK_ID_CURR key checks
        for vw in VIEWS:
            t0 = time.perf_counter()
            res = con.execute(
                f"""
                WITH dup_keys AS (
                    SELECT SK_ID_CURR
                    FROM "{vw}"
                    WHERE SK_ID_CURR IS NOT NULL
                    GROUP BY SK_ID_CURR
                    HAVING COUNT(*) > 1
                )
                SELECT
                    COUNT(*) AS total_rows,
                    COUNT(DISTINCT SK_ID_CURR) AS distinct_sk_id_curr,
                    COUNT(*) FILTER (WHERE SK_ID_CURR IS NULL) AS null_sk_id_curr,
                    COUNT(*) - COUNT(DISTINCT SK_ID_CURR) AS excess_duplicate_rows,
                    (SELECT COUNT(*) FROM dup_keys) AS duplicate_key_groups
                FROM "{vw}"
                """
            ).fetchone()
            ms = round((time.perf_counter() - t0) * 1000.0, 2)
            tot, dist, nulls, excess_dups, dup_groups = [int(x) for x in res]
            unique_non_null = (tot == dist) and (nulls == 0) and (excess_dups == 0) and (dup_groups == 0)
            passed = unique_non_null and (tot == 307511) and (dist == 307511)
            rows.append(
                {
                    "check_scope": "Single View Key Validation",
                    "target_object": vw,
                    "total_rows": tot,
                    "distinct_sk_id_curr": dist,
                    "null_sk_id_curr": nulls,
                    "duplicate_sk_id_curr_count": excess_dups,
                    "duplicate_key_groups": dup_groups,
                    "is_unique_and_non_null": unique_non_null,
                    "rows_multiplied": 0 if tot == 307511 else tot - 307511,
                    "query_ms": ms,
                    "status": "PASS" if passed else "FAIL",
                }
            )

        # 2. Pairwise LEFT JOIN checks: vw_application_risk_overview LEFT JOIN each secondary view
        for svw in SECONDARY_VIEWS:
            t0 = time.perf_counter()
            res = con.execute(
                f"""
                SELECT
                    COUNT(*) AS joined_rows,
                    COUNT(DISTINCT base.SK_ID_CURR) AS distinct_sk_id_curr,
                    COUNT(*) FILTER (WHERE base.SK_ID_CURR IS NULL) AS null_sk_id_curr,
                    COUNT(*) - COUNT(DISTINCT base.SK_ID_CURR) AS duplicate_rows
                FROM vw_application_risk_overview AS base
                LEFT JOIN "{svw}" AS sec USING (SK_ID_CURR)
                """
            ).fetchone()
            ms = round((time.perf_counter() - t0) * 1000.0, 2)
            j_rows, j_dist, j_nulls, j_dups = [int(x) for x in res]
            unique_non_null = (j_rows == j_dist) and (j_nulls == 0) and (j_dups == 0)
            passed = unique_non_null and (j_rows == 307511)
            rows.append(
                {
                    "check_scope": "Pairwise LEFT JOIN",
                    "target_object": f"vw_application_risk_overview LEFT JOIN {svw}",
                    "total_rows": j_rows,
                    "distinct_sk_id_curr": j_dist,
                    "null_sk_id_curr": j_nulls,
                    "duplicate_sk_id_curr_count": j_dups,
                    "duplicate_key_groups": j_dups,
                    "is_unique_and_non_null": unique_non_null,
                    "rows_multiplied": j_rows - 307511,
                    "query_ms": ms,
                    "status": "PASS" if passed else "FAIL",
                }
            )

        # 3. Full combined 5-view LEFT JOIN check
        t0 = time.perf_counter()
        res_all = con.execute(
            """
            SELECT
                COUNT(*) AS joined_rows,
                COUNT(DISTINCT base.SK_ID_CURR) AS distinct_sk_id_curr,
                COUNT(*) FILTER (WHERE base.SK_ID_CURR IS NULL) AS null_sk_id_curr,
                COUNT(*) - COUNT(DISTINCT base.SK_ID_CURR) AS duplicate_rows
            FROM vw_application_risk_overview AS base
            LEFT JOIN vw_borrower_credit_profile AS cp USING (SK_ID_CURR)
            LEFT JOIN vw_repayment_behavior AS rb USING (SK_ID_CURR)
            LEFT JOIN vw_credit_exposure AS ce USING (SK_ID_CURR)
            LEFT JOIN vw_borrower_risk_segments AS rs USING (SK_ID_CURR)
            """
        ).fetchone()
        ms_all = round((time.perf_counter() - t0) * 1000.0, 2)
        a_rows, a_dist, a_nulls, a_dups = [int(x) for x in res_all]
        a_unique = (a_rows == a_dist) and (a_nulls == 0) and (a_dups == 0)
        a_pass = a_unique and (a_rows == 307511)
        rows.append(
            {
                "check_scope": "Full 5-View Combined LEFT JOIN",
                "target_object": "vw_application_risk_overview LEFT JOIN ALL 4 secondary views",
                "total_rows": a_rows,
                "distinct_sk_id_curr": a_dist,
                "null_sk_id_curr": a_nulls,
                "duplicate_sk_id_curr_count": a_dups,
                "duplicate_key_groups": a_dups,
                "is_unique_and_non_null": a_unique,
                "rows_multiplied": a_rows - 307511,
                "query_ms": ms_all,
                "status": "PASS" if a_pass else "FAIL",
            }
        )
    finally:
        con.close()

    size_after = DB_PATH.stat().st_size
    if size_before != size_after:
        raise RuntimeError(f"Database file size changed unexpectedly: {size_before} -> {size_after}")

    elapsed = time.perf_counter() - t_start
    return pd.DataFrame(rows), elapsed, size_before, size_after


def update_markdown_report(df: pd.DataFrame, elapsed: float, size_before: int, size_after: int) -> None:
    """Update JULIUS_DATABASE_VERIFICATION.md with Section 6 (Final Phase 3 Preflight)."""
    marker = "\n## 6. Final Phase 3 Preflight — Five Analytical Views Key & Join Validation"
    existing = MD_PATH.read_text(encoding="utf-8")
    if marker in existing:
        existing = existing.split(marker)[0].rstrip() + "\n"

    all_pass = bool((df["status"] == "PASS").all())
    lines = [
        existing.rstrip(),
        "",
        "## 6. Final Phase 3 Preflight — Five Analytical Views Key & Join Validation",
        "",
        f"- **Preflight Status:** **{'PASS' if all_pass else 'FAIL'}** ({(df['status']=='PASS').sum()}/{len(df)} checks PASS)",
        f"- **Read-Only Verification:** `duckdb.connect(..., read_only=True)` (DB size unchanged: `{size_before:,}` -> `{size_after:,}` bytes)",
        f"- **Preflight Runtime:** {elapsed:.2f} seconds",
        f"- **Detailed CSV:** `reports/database/julius_verification/final_view_key_validation.csv`",
        "",
        "| Check Scope | Target Object | Total Rows | Distinct `SK_ID_CURR` | Nulls | Duplicates | Unique & Non-NULL | Rows Multiplied | Query (ms) | Status |",
        "| --- | --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | --- |",
    ]
    for _, r in df.iterrows():
        lines.append(
            f"| {r['check_scope']} | `{r['target_object']}` | {int(r['total_rows']):,} | "
            f"{int(r['distinct_sk_id_curr']):,} | {int(r['null_sk_id_curr']):,} | "
            f"{int(r['duplicate_sk_id_curr_count']):,} | {r['is_unique_and_non_null']} | "
            f"{int(r['rows_multiplied']):,} | {r['query_ms']:.2f} | **{r['status']}** |"
        )
    lines.append("")
    MD_PATH.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    df, elapsed, size_before, size_after = run_preflight()
    df.to_csv(CSV_PATH, index=False)
    update_markdown_report(df, elapsed, size_before, size_after)

    print("=== FINAL PHASE 3 PREFLIGHT — VIEW KEY & JOIN VALIDATION ===")
    print(df[["check_scope", "target_object", "total_rows", "distinct_sk_id_curr", "null_sk_id_curr", "duplicate_sk_id_curr_count", "is_unique_and_non_null", "status"]].to_string(index=False))
    print(f"\nAll checks PASS: {bool((df['status'] == 'PASS').all())} ({(df['status'] == 'PASS').sum()}/{len(df)}) in {elapsed:.2f}s")
    print(f"Saved: {CSV_PATH}")
    print(f"Updated: {MD_PATH}")


if __name__ == "__main__":
    main()
