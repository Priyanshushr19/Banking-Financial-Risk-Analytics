"""
Phase 5 Step 3: Statistical Hypothesis Testing & Multiple-Testing Correction
============================================================================
Performs:
  - Categorical Chi-square tests of independence + expected-cell assumption
    checks + Monte Carlo fallback when sparse cells violate Cochran's rule +
    Cramer's V effect size.
  - Numerical group comparisons (TARGET=0 vs TARGET=1) using Mann-Whitney U
    (with rank-biserial correlation effect size) and Welch's t-test (with
    Cohen's d and 95% CI on mean difference).
  - Benjamini-Hochberg FDR correction across all tested hypotheses.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from config import ALPHA, PHASE5_RESULTS_DIR, apply_bh_fdr, get_duckdb_con


def _cramers_v(chi2: float, n: int, r: int, c: int) -> float:
    denom = n * min(r - 1, c - 1)
    return float(np.sqrt(chi2 / denom)) if denom > 0 else 0.0


def _classify_cramers_v(v: float, df_min: int) -> str:
    # Cohen / standard threshold scaled roughly for df_min=1 (2xK table vs binary TARGET)
    if v < 0.03:
        return "Negligible (<0.03)"
    if v < 0.10:
        return "Small (0.03-0.10)"
    if v < 0.25:
        return "Moderate (0.10-0.25)"
    return "Large (>=0.25)"


def run_categorical_tests(con) -> pd.DataFrame:
    """Run Chi-square + Cramer's V tests for TARGET vs categorical & risk-tier features."""
    df = con.execute(
        """
        WITH prev_agg AS (
            SELECT
                SK_ID_CURR,
                SUM(IS_APPROVED) AS app_cnt,
                SUM(IS_REFUSED) AS ref_cnt
            FROM fact_previous_applications
            GROUP BY SK_ID_CURR
        )
        SELECT
            a.TARGET,
            a.NAME_CONTRACT_TYPE,
            COALESCE(a.CODE_GENDER, 'Missing / XNA') AS CODE_GENDER,
            a.NAME_INCOME_TYPE,
            a.NAME_EDUCATION_TYPE,
            a.NAME_FAMILY_STATUS,
            a.NAME_HOUSING_TYPE,
            COALESCE(a.OCCUPATION_TYPE, 'Missing / Unreported') AS OCCUPATION_TYPE,
            COALESCE(a.ORGANIZATION_TYPE, 'Missing / XNA') AS ORGANIZATION_TYPE,
            s.external_score_band,
            s.bureau_leverage_band,
            s.repayment_behavior_tier,
            s.income_tier,
            CASE
                WHEN p.SK_ID_CURR IS NULL THEN 'No Prior Apps'
                WHEN p.ref_cnt > 0 AND p.app_cnt = 0 THEN 'Refused Only'
                WHEN p.ref_cnt > 0 THEN 'Mixed Approved & Refused'
                WHEN p.app_cnt > 0 THEN 'Approved Only'
                ELSE 'Canceled / Unused Only'
            END AS prior_outcome_profile
        FROM fact_applications AS a
        INNER JOIN vw_borrower_risk_segments AS s USING (SK_ID_CURR)
        LEFT JOIN prev_agg AS p USING (SK_ID_CURR)
        """
    ).fetchdf()

    test_cols = [c for c in df.columns if c != "TARGET"]
    rows: list[dict[str, Any]] = []
    for col in test_cols:
        ct = pd.crosstab(df[col], df["TARGET"])
        chi2, p_val, dof, expected = stats.chi2_contingency(ct, correction=False)
        n = int(ct.values.sum())
        min_exp = float(expected.min())
        pct_lt5 = float((expected < 5).sum() / expected.size * 100.0)
        cochran_ok = (min_exp >= 1.0) and (pct_lt5 <= 20.0)

        mc_p = np.nan
        note = "Chi-square assumptions satisfied"
        if not cochran_ok:
            # Run filtered/collapsed or exact Monte Carlo alternative
            mc_res = stats.chi2_contingency(
                ct, correction=False, method=stats.MonteCarloMethod(n_resamples=2000, rng=42)
            )
            mc_p = float(mc_res.pvalue)
            note = f"Sparse expected cells (min={min_exp:.2f}, {pct_lt5:.1f}% < 5); verified via 2k Monte Carlo test"

        v = _cramers_v(float(chi2), n, ct.shape[0], ct.shape[1])
        rows.append(
            {
                "feature": col,
                "n_applicants": n,
                "categories": int(ct.shape[0]),
                "dof": int(dof),
                "chi2_stat": round(float(chi2), 4),
                "raw_p_value": float(p_val),
                "monte_carlo_p_value": mc_p,
                "min_expected_cell": round(min_exp, 4),
                "pct_cells_expected_lt5": round(pct_lt5, 2),
                "cochran_rule_met": cochran_ok,
                "cramers_v": round(v, 6),
                "effect_size_label": _classify_cramers_v(v, 1),
                "assumption_note": note,
            }
        )
    return pd.DataFrame(rows)


def run_numerical_tests(con) -> pd.DataFrame:
    """Run Mann-Whitney U (rank-biserial r) and Welch's t-test (Cohen's d) for TARGET=0 vs TARGET=1."""
    df = con.execute(
        """
        SELECT
            a.TARGET,
            a.EXT_SOURCE_MEAN,
            a.EXT_SOURCE_1,
            a.EXT_SOURCE_2,
            a.EXT_SOURCE_3,
            a.AGE_YEARS,
            a.EMPLOYMENT_YEARS,
            a.AMT_INCOME_TOTAL,
            a.AMT_CREDIT,
            a.AMT_ANNUITY,
            a.CREDIT_TO_INCOME_RATIO,
            a.ANNUITY_TO_INCOME_RATIO,
            b.bureau_active_debt_to_credit_ratio,
            b.bureau_active_credits,
            cc.avg_credit_utilization AS cc_avg_utilization,
            i.late_payment_rate,
            i.avg_days_late_when_late,
            i.avg_payment_timing_offset_days,
            pos.delinquency_rate AS pos_delinquency_rate
        FROM fact_applications AS a
        LEFT JOIN agg_bureau_behavior AS b USING (SK_ID_CURR)
        LEFT JOIN agg_credit_card_behavior AS cc USING (SK_ID_CURR)
        LEFT JOIN agg_installment_behavior AS i USING (SK_ID_CURR)
        LEFT JOIN agg_pos_behavior AS pos USING (SK_ID_CURR)
        """
    ).fetchdf()

    rows: list[dict[str, Any]] = []
    for col in [c for c in df.columns if c != "TARGET"]:
        sub = df[["TARGET", col]].dropna()
        g0 = sub.loc[sub["TARGET"] == 0, col].to_numpy(dtype=float)
        g1 = sub.loc[sub["TARGET"] == 1, col].to_numpy(dtype=float)
        n0, n1 = len(g0), len(g1)

        # Mann-Whitney U (two-sided)
        u_stat, mw_p = stats.mannwhitneyu(g1, g0, alternative="two-sided")
        # Rank-biserial correlation: positive means TARGET=1 tends to have larger values than TARGET=0
        r_rb = float((2.0 * u_stat) / (n1 * n0) - 1.0)

        # Welch's t-test & Cohen's d
        t_stat, welch_p = stats.ttest_ind(g1, g0, equal_var=False)
        m1, m0 = float(g1.mean()), float(g0.mean())
        s1, s0 = float(g1.std(ddof=1)), float(g0.std(ddof=1))
        pooled_sd = float(np.sqrt((s1**2 + s0**2) / 2.0))
        cohens_d = (m1 - m0) / pooled_sd if pooled_sd > 0 else 0.0

        # 95% CI for Welch mean difference (large-sample normal approx)
        se_diff = float(np.sqrt((s1**2 / n1) + (s0**2 / n0)))
        diff_ci_low = (m1 - m0) - 1.96 * se_diff
        diff_ci_high = (m1 - m0) + 1.96 * se_diff

        abs_r = abs(r_rb)
        if abs_r < 0.05:
            prac_label = "Negligible (|r|<0.05)"
        elif abs_r < 0.15:
            prac_label = "Small (0.05-0.15)"
        elif abs_r < 0.30:
            prac_label = "Moderate (0.15-0.30)"
        else:
            prac_label = "Large (>=0.30)"

        skew_all = float(sub[col].skew())
        rows.append(
            {
                "feature": col,
                "n_valid_total": n0 + n1,
                "n_target_0": n0,
                "n_target_1": n1,
                "median_target_0": round(float(np.median(g0)), 4),
                "median_target_1": round(float(np.median(g1)), 4),
                "mean_target_0": round(m0, 4),
                "mean_target_1": round(m1, 4),
                "mean_diff_t1_minus_t0": round(m1 - m0, 4),
                "mean_diff_95ci_low": round(diff_ci_low, 4),
                "mean_diff_95ci_high": round(diff_ci_high, 4),
                "skewness": round(skew_all, 2),
                "primary_test": "Mann-Whitney U" if abs(skew_all) > 1.0 else "Welch t-test & Mann-Whitney U",
                "mann_whitney_u": float(u_stat),
                "mw_raw_p_value": float(mw_p),
                "rank_biserial_r": round(r_rb, 6),
                "welch_t_stat": round(float(t_stat), 4),
                "welch_raw_p_value": float(welch_p),
                "cohens_d": round(float(cohens_d), 6),
                "practical_effect_label": prac_label,
            }
        )
    return pd.DataFrame(rows)


def run_hypothesis_suite() -> dict[str, pd.DataFrame]:
    """Execute categorical & numerical tests and apply BH-FDR correction across all tests."""
    PHASE5_RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    con = get_duckdb_con()
    try:
        cat_df = run_categorical_tests(con)
        num_df = run_numerical_tests(con)
    finally:
        con.close()

    # Combine primary raw p-values across both test families for global BH-FDR correction
    combined = pd.concat(
        [
            pd.DataFrame(
                {
                    "test_family": "Categorical (Chi-square)",
                    "feature": cat_df["feature"],
                    "sample_size": cat_df["n_applicants"],
                    "effect_size_metric": "Cramer's V",
                    "effect_size_value": cat_df["cramers_v"],
                    "practical_effect_label": cat_df["effect_size_label"],
                    "raw_p_value": cat_df["raw_p_value"],
                }
            ),
            pd.DataFrame(
                {
                    "test_family": "Numerical (Mann-Whitney U)",
                    "feature": num_df["feature"],
                    "sample_size": num_df["n_valid_total"],
                    "effect_size_metric": "Rank-Biserial r",
                    "effect_size_value": num_df["rank_biserial_r"],
                    "practical_effect_label": num_df["practical_effect_label"],
                    "raw_p_value": num_df["mw_raw_p_value"],
                }
            ),
        ],
        ignore_index=True,
    )

    rejected, adj_p = apply_bh_fdr(combined["raw_p_value"].to_numpy(), alpha=ALPHA)
    combined["bh_adjusted_p_value"] = adj_p
    combined["significant_at_fdr_0_05"] = rejected

    # Attach adjusted p-values back to individual tables
    cat_df["bh_adjusted_p_value"] = adj_p[: len(cat_df)]
    cat_df["significant_at_fdr_0_05"] = rejected[: len(cat_df)]

    num_df["mw_bh_adjusted_p_value"] = adj_p[len(cat_df) :]
    num_df["mw_significant_at_fdr_0_05"] = rejected[len(cat_df) :]
    _, welch_adj = apply_bh_fdr(num_df["welch_raw_p_value"].to_numpy(), alpha=ALPHA)
    num_df["welch_bh_adjusted_p_value"] = welch_adj

    cat_df.to_csv(PHASE5_RESULTS_DIR / "stats_categorical_tests.csv", index=False)
    num_df.to_csv(PHASE5_RESULTS_DIR / "stats_numerical_tests.csv", index=False)
    combined.to_csv(PHASE5_RESULTS_DIR / "stats_multiple_testing_summary.csv", index=False)
    return {"categorical": cat_df, "numerical": num_df, "multiple_testing": combined}


if __name__ == "__main__":
    res = run_hypothesis_suite()
    print("Categorical tests:", len(res["categorical"]))
    print("Numerical tests:", len(res["numerical"]))
    print("Global BH-FDR tests:", len(res["multiple_testing"]))
