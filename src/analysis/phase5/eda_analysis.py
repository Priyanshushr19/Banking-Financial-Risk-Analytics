"""
Phase 5 Step 2: Python Exploratory Data Analysis (EDA)
======================================================
Analyzes TARGET distribution, numerical distributions (with skew and IQR
outliers), and categorical risk summaries across the full 307,511 portfolio.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from config import PHASE5_RESULTS_DIR, get_duckdb_con, wilson_ci_pct


def analyze_target_and_placeholders(con) -> pd.DataFrame:
    """Analyze overall TARGET distribution, imbalance, and missing/placeholder counts."""
    df = con.execute(
        """
        SELECT
            COUNT(*) AS total_applicants,
            SUM(TARGET) AS target_1_count,
            COUNT(*) - SUM(TARGET) AS target_0_count,
            COUNT(*) FILTER (WHERE TARGET IS NULL) AS target_missing,
            COUNT(*) FILTER (WHERE CODE_GENDER IS NULL) AS gender_xna_null,
            COUNT(*) FILTER (WHERE ORGANIZATION_TYPE IS NULL) AS org_xna_null,
            COUNT(*) FILTER (WHERE OCCUPATION_TYPE IS NULL) AS occupation_null,
            COUNT(*) FILTER (WHERE FLAG_DAYS_EMPLOYED_ANOMALY = 1) AS emp_sentinel_flagged
        FROM fact_applications
        """
    ).fetchdf()
    r = df.iloc[0]
    n = int(r["total_applicants"])
    t1 = int(r["target_1_count"])
    t0 = int(r["target_0_count"])
    ci_low, ci_high = wilson_ci_pct(t1, n)

    rows = [
        {"metric": "Total Applications (SK_ID_CURR)", "count": n, "pct": 100.0, "wilson_95ci_low_pct": "", "wilson_95ci_high_pct": ""},
        {"metric": "TARGET = 0 (No Payment Difficulties)", "count": t0, "pct": round(t0 / n * 100.0, 4), "wilson_95ci_low_pct": "", "wilson_95ci_high_pct": ""},
        {"metric": "TARGET = 1 (Payment Difficulties)", "count": t1, "pct": round(t1 / n * 100.0, 4), "wilson_95ci_low_pct": ci_low, "wilson_95ci_high_pct": ci_high},
        {"metric": "TARGET Missing (NULL)", "count": int(r["target_missing"]), "pct": 0.0, "wilson_95ci_low_pct": "", "wilson_95ci_high_pct": ""},
        {"metric": "Class Imbalance Ratio (0 : 1)", "count": round(t0 / t1, 4), "pct": "", "wilson_95ci_low_pct": "", "wilson_95ci_high_pct": ""},
        {"metric": "CODE_GENDER NULL (ex-XNA)", "count": int(r["gender_xna_null"]), "pct": round(int(r["gender_xna_null"]) / n * 100.0, 4), "wilson_95ci_low_pct": "", "wilson_95ci_high_pct": ""},
        {"metric": "ORGANIZATION_TYPE NULL (ex-XNA)", "count": int(r["org_xna_null"]), "pct": round(int(r["org_xna_null"]) / n * 100.0, 4), "wilson_95ci_low_pct": "", "wilson_95ci_high_pct": ""},
        {"metric": "OCCUPATION_TYPE NULL", "count": int(r["occupation_null"]), "pct": round(int(r["occupation_null"]) / n * 100.0, 4), "wilson_95ci_low_pct": "", "wilson_95ci_high_pct": ""},
        {"metric": "FLAG_DAYS_EMPLOYED_ANOMALY = 1 (ex-365243)", "count": int(r["emp_sentinel_flagged"]), "pct": round(int(r["emp_sentinel_flagged"]) / n * 100.0, 4), "wilson_95ci_low_pct": "", "wilson_95ci_high_pct": ""},
    ]
    return pd.DataFrame(rows)


def analyze_numerical_distributions(con) -> pd.DataFrame:
    """Profile distributions, skewness, quartiles, and IQR outliers for key numerical features."""
    df = con.execute(
        """
        SELECT
            a.AMT_INCOME_TOTAL,
            a.AMT_CREDIT,
            a.AMT_ANNUITY,
            a.AMT_GOODS_PRICE,
            a.DAYS_BIRTH,
            a.DAYS_EMPLOYED,
            a.AGE_YEARS,
            a.EMPLOYMENT_YEARS,
            a.EXT_SOURCE_1,
            a.EXT_SOURCE_2,
            a.EXT_SOURCE_3,
            a.EXT_SOURCE_MEAN,
            a.CREDIT_TO_INCOME_RATIO,
            a.ANNUITY_TO_INCOME_RATIO,
            i.late_payment_rate,
            i.avg_payment_timing_offset_days,
            i.avg_days_late_when_late,
            i.payment_to_scheduled_ratio,
            pos.delinquency_rate AS pos_delinquency_rate,
            pos.maximum_dpd AS pos_maximum_dpd,
            cc.avg_credit_utilization AS cc_avg_utilization,
            cc.cc_delinquency_rate,
            b.bureau_active_debt_to_credit_ratio,
            b.bureau_total_credits,
            b.bureau_active_credits
        FROM fact_applications AS a
        LEFT JOIN agg_installment_behavior AS i USING (SK_ID_CURR)
        LEFT JOIN agg_pos_behavior AS pos USING (SK_ID_CURR)
        LEFT JOIN agg_credit_card_behavior AS cc USING (SK_ID_CURR)
        LEFT JOIN agg_bureau_behavior AS b USING (SK_ID_CURR)
        """
    ).fetchdf()

    total_portfolio = len(df)
    rows: list[dict[str, Any]] = []
    for col in df.columns:
        s = df[col].dropna().astype(float)
        n = len(s)
        miss_pct = round((total_portfolio - n) / total_portfolio * 100.0, 4)
        q25, med, q75 = np.quantile(s, [0.25, 0.50, 0.75])
        iqr = q75 - q25
        upper_fence = q75 + 1.5 * iqr
        lower_fence = q25 - 1.5 * iqr
        outliers = int(((s < lower_fence) | (s > upper_fence)).sum())
        rows.append(
            {
                "feature": col,
                "valid_count": n,
                "missing_count": total_portfolio - n,
                "missing_pct_of_portfolio": miss_pct,
                "mean": round(float(s.mean()), 4),
                "std": round(float(s.std(ddof=1)), 4),
                "min": round(float(s.min()), 4),
                "p25": round(float(q25), 4),
                "median": round(float(med), 4),
                "p75": round(float(q75), 4),
                "max": round(float(s.max()), 4),
                "skewness": round(float(s.skew()), 4),
                "iqr_outlier_count": outliers,
                "iqr_outlier_pct": round(outliers / n * 100.0, 2) if n > 0 else 0.0,
            }
        )
    return pd.DataFrame(rows)


def analyze_categorical_features(con) -> pd.DataFrame:
    """Analyze TARGET rates, sample sizes, and 95% Wilson CIs across major categorical features."""
    cat_cols = [
        "NAME_CONTRACT_TYPE",
        "CODE_GENDER",
        "NAME_INCOME_TYPE",
        "NAME_EDUCATION_TYPE",
        "OCCUPATION_TYPE",
        "NAME_FAMILY_STATUS",
        "NAME_HOUSING_TYPE",
        "ORGANIZATION_TYPE",
    ]
    df = con.execute(f"SELECT TARGET, {', '.join(cat_cols)} FROM fact_applications").fetchdf()
    base_rate = float(df["TARGET"].mean() * 100.0)

    out_rows: list[dict[str, Any]] = []
    for col in cat_cols:
        series = df[col].fillna("Missing / XNA")
        grp = (
            df.assign(_cat=series)
            .groupby("_cat", as_index=False)
            .agg(applicant_count=("TARGET", "count"), default_count=("TARGET", "sum"))
            .sort_values("applicant_count", ascending=False)
        )
        for _, r in grp.iterrows():
            n = int(r["applicant_count"])
            d = int(r["default_count"])
            rate = d / n * 100.0
            ci_low, ci_high = wilson_ci_pct(d, n)
            out_rows.append(
                {
                    "feature": col,
                    "category": r["_cat"],
                    "applicant_count": n,
                    "share_of_portfolio_pct": round(n / len(df) * 100.0, 4),
                    "default_count": d,
                    "default_rate_pct": round(rate, 4),
                    "wilson_95ci_low_pct": ci_low,
                    "wilson_95ci_high_pct": ci_high,
                    "diff_from_baseline_pp": round(rate - base_rate, 4),
                    "small_sample_flag_lt100": n < 100,
                }
            )
    return pd.DataFrame(out_rows)


def run_eda() -> dict[str, pd.DataFrame]:
    """Run all Step 2 EDA analyses and save CSV outputs."""
    PHASE5_RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    con = get_duckdb_con()
    try:
        target_df = analyze_target_and_placeholders(con)
        num_df = analyze_numerical_distributions(con)
        cat_df = analyze_categorical_features(con)
    finally:
        con.close()

    target_df.to_csv(PHASE5_RESULTS_DIR / "eda_target_summary.csv", index=False)
    num_df.to_csv(PHASE5_RESULTS_DIR / "eda_numeric_distributions.csv", index=False)
    cat_df.to_csv(PHASE5_RESULTS_DIR / "eda_categorical_summary.csv", index=False)
    return {"target": target_df, "numeric": num_df, "categorical": cat_df}


if __name__ == "__main__":
    res = run_eda()
    print("Target summary rows:", len(res["target"]))
    print("Numeric features profiled:", len(res["numeric"]))
    print("Categorical rows profiled:", len(res["categorical"]))
