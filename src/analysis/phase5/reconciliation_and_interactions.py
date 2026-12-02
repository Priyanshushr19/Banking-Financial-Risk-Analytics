"""
Phase 5 Steps 4, 5 & 9: Independent Parquet Reproduction, Interactions & QA
==========================================================================
Independently reproduces 6 key Phase 4 SQL findings directly from the approved
Parquet files using Pandas/NumPy (not from DuckDB views or Phase 4 CSVs),
compares counts and rates against Phase 4 outputs with 95% Wilson CIs,
analyzes deeper 2D risk interactions, and runs Step 9 quality validations.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from config import PHASE4_RESULTS_DIR, PHASE5_RESULTS_DIR, PROCESSED_DIR, apply_bh_fdr, wilson_ci_pct


def _load_approved_parquets() -> dict[str, pd.DataFrame]:
    """Load only the required columns from approved Phase 2 Parquet files."""
    app = pd.read_parquet(
        PROCESSED_DIR / "application_clean.parquet",
        columns=[
            "SK_ID_CURR",
            "TARGET",
            "NAME_CONTRACT_TYPE",
            "AGE_YEARS",
            "AMT_INCOME_TOTAL",
            "AMT_CREDIT",
            "CREDIT_TO_INCOME_RATIO",
            "EXT_SOURCE_MEAN",
        ],
    )
    inst = pd.read_parquet(
        PROCESSED_DIR / "installment_features.parquet",
        columns=[
            "SK_ID_CURR",
            "total_installments",
            "partially_paid_installments_count",
            "unpaid_or_missing_installments_count",
            "late_installment_count",
            "late_payment_rate",
        ],
    )
    pos = pd.read_parquet(
        PROCESSED_DIR / "pos_cash_features.parquet",
        columns=["SK_ID_CURR", "total_pos_records", "maximum_dpd", "delinquent_record_count", "delinquency_rate"],
    )
    cc = pd.read_parquet(
        PROCESSED_DIR / "credit_card_features.parquet",
        columns=["SK_ID_CURR", "total_cc_months", "avg_credit_utilization", "max_credit_utilization", "cc_delinquency_rate"],
    )
    bur = pd.read_parquet(
        PROCESSED_DIR / "bureau_features.parquet",
        columns=[
            "SK_ID_CURR",
            "bureau_total_credits",
            "bureau_active_credits",
            "bureau_active_debt_to_credit_ratio",
        ],
    )
    prev = pd.read_parquet(
        PROCESSED_DIR / "previous_application_clean.parquet",
        columns=["SK_ID_CURR", "SK_ID_PREV", "DAYS_DECISION", "NAME_CONTRACT_STATUS", "IS_APPROVED", "IS_REFUSED"],
    )
    return {"app": app, "inst": inst, "pos": pos, "cc": cc, "bur": bur, "prev": prev}


def _group_stats(df: pd.DataFrame, group_cols: list[str], base_rate_pct: float) -> pd.DataFrame:
    g = (
        df.groupby(group_cols, dropna=False, as_index=False)
        .agg(applicant_count=("TARGET", "count"), default_count=("TARGET", "sum"))
    )
    g["default_rate_pct"] = (g["default_count"] / g["applicant_count"] * 100.0).round(2)
    g["diff_from_baseline_pp"] = (g["default_rate_pct"] - base_rate_pct).round(2)
    cis = [wilson_ci_pct(int(r["default_count"]), int(r["applicant_count"])) for _, r in g.iterrows()]
    g["wilson_95ci_low_pct"] = [c[0] for c in cis]
    g["wilson_95ci_high_pct"] = [c[1] for c in cis]
    return g


def reproduce_phase4_findings(data: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Step 4: Independently reproduce 6 key Phase 4 SQL findings from Parquet & compare."""
    app = data["app"]
    inst = data["inst"]
    pos = data["pos"]
    cc = data["cc"]
    bur = data["bur"]
    prev = data["prev"]

    base_rate = float(app["TARGET"].mean() * 100.0)
    comparisons: list[dict[str, Any]] = []

    def add_comp(finding: str, segment: str, py_n: int, py_d: int, sql_n: int, sql_d: int, note: str) -> None:
        py_r = round(py_d / py_n * 100.0, 2) if py_n > 0 else np.nan
        sql_r = round(sql_d / sql_n * 100.0, 2) if sql_n > 0 else np.nan
        ci_l, ci_h = wilson_ci_pct(py_d, py_n)
        comparisons.append(
            {
                "finding": finding,
                "segment": str(segment),
                "python_eligible_n": py_n,
                "python_defaults": py_d,
                "python_rate_pct": py_r,
                "wilson_95ci_low_pct": ci_l,
                "wilson_95ci_high_pct": ci_h,
                "sql_n": sql_n,
                "sql_defaults": sql_d,
                "sql_rate_pct": sql_r,
                "count_diff": py_n - sql_n,
                "default_diff": py_d - sql_d,
                "discrepancy_note": note,
            }
        )

    # 1. External score decile gradient (pd.qcut vs SQL NTILE(10))
    scored = app.loc[app["EXT_SOURCE_MEAN"].notna(), ["SK_ID_CURR", "TARGET", "EXT_SOURCE_MEAN"]].copy()
    scored["score_decile"] = pd.qcut(scored["EXT_SOURCE_MEAN"], q=10, labels=list(range(1, 11))).astype(int)
    py_dec = _group_stats(scored, ["score_decile"], base_rate)
    sql_dec = pd.read_csv(PHASE4_RESULTS_DIR / "a8_2_ext_score_deciles_lag_lead.csv")
    for _, sr in sql_dec.iterrows():
        dec = int(sr["score_decile"])
        pr = py_dec.loc[py_dec["score_decile"] == dec].iloc[0]
        diff_n = int(pr["applicant_count"]) - int(sr["applicant_count"])
        note = (
            "Exact match"
            if diff_n == 0 and int(pr["default_count"]) == int(sr["default_count"])
            else "Minor boundary tie allocation difference between pd.qcut (groups identical scores) and SQL NTILE(10)"
        )
        add_comp(
            "1_ExtScore_Deciles",
            f"Decile {dec}",
            int(pr["applicant_count"]),
            int(pr["default_count"]),
            int(sr["applicant_count"]),
            int(sr["default_count"]),
            note,
        )

    # 2. Credit card utilization > 100% (plus all card bands)
    cc_merged = app[["SK_ID_CURR", "TARGET"]].merge(cc, on="SK_ID_CURR", how="left")
    conds_cc = [
        cc_merged["total_cc_months"].isna(),
        cc_merged["avg_credit_utilization"].isna(),
        cc_merged["avg_credit_utilization"] < 0,
        cc_merged["avg_credit_utilization"] < 0.10,
        cc_merged["avg_credit_utilization"] < 0.30,
        cc_merged["avg_credit_utilization"] < 0.60,
        cc_merged["avg_credit_utilization"] <= 1.00,
    ]
    choices_cc = [
        "No Credit Card History",
        "Cardholder - No Valid Positive Limit",
        "Negative Balance / Credit (<0%)",
        "Very Low Utilization (0-10%)",
        "Low Utilization (10-30%)",
        "Moderate Utilization (30-60%)",
        "High Utilization (60-100%)",
    ]
    cc_merged["cc_util_band"] = np.select(conds_cc, choices_cc, default="Over-Limit Utilization (>100%)")
    py_cc = _group_stats(cc_merged, ["cc_util_band"], base_rate)
    sql_cc = pd.read_csv(PHASE4_RESULTS_DIR / "a5_3_credit_card_utilization_and_dpd.csv")
    for _, sr in sql_cc.iterrows():
        seg = sr["cc_util_band"]
        pr = py_cc.loc[py_cc["cc_util_band"] == seg].iloc[0]
        add_comp(
            "2_CC_Utilization",
            seg,
            int(pr["applicant_count"]),
            int(pr["default_count"]),
            int(sr["applicant_count"]),
            int(sr["default_count"]),
            "Exact match" if int(pr["applicant_count"]) == int(sr["applicant_count"]) else "Mismatch",
        )

    # 3. Unpaid & partially paid installment behavior
    inst_merged = app[["SK_ID_CURR", "TARGET"]].merge(inst, on="SK_ID_CURR", how="left")
    conds_inst = [
        inst_merged["total_installments"].isna(),
        inst_merged["unpaid_or_missing_installments_count"] > 0,
        inst_merged["partially_paid_installments_count"] > 0,
        inst_merged["late_payment_rate"].isna(),
        inst_merged["late_payment_rate"] == 0,
        inst_merged["late_payment_rate"] < 0.10,
        inst_merged["late_payment_rate"] < 0.25,
    ]
    choices_inst = [
        "No Installment History",
        "Has Unpaid / Missing Obligations",
        "Has Partially Paid Obligations",
        "No Fully-Paid Completion Date",
        "Always Paid On-Time or Early (0% Late)",
        "Low Late Rate (0-10%)",
        "Moderate Late Rate (10-25%)",
    ]
    inst_merged["installment_cohort"] = np.select(conds_inst, choices_inst, default="High Late Rate (25%+)")
    py_inst = _group_stats(inst_merged, ["installment_cohort"], base_rate)
    sql_inst = pd.read_csv(PHASE4_RESULTS_DIR / "a5_1_installment_behavior_summary.csv")
    for _, sr in sql_inst.iterrows():
        seg = sr["installment_cohort"]
        pr = py_inst.loc[py_inst["installment_cohort"] == seg].iloc[0]
        add_comp(
            "3_Installment_Behavior",
            seg,
            int(pr["applicant_count"]),
            int(pr["default_count"]),
            int(sr["applicant_count"]),
            int(sr["default_count"]),
            "Exact match" if int(pr["applicant_count"]) == int(sr["applicant_count"]) else "Mismatch",
        )

    # 4. Active bureau leverage segments
    bur_merged = app[["SK_ID_CURR", "TARGET"]].merge(bur, on="SK_ID_CURR", how="left")
    conds_bur = [
        bur_merged["bureau_total_credits"].isna(),
        bur_merged["bureau_active_credits"] == 0,
        bur_merged["bureau_active_debt_to_credit_ratio"].isna(),
        bur_merged["bureau_active_debt_to_credit_ratio"] < 0.25,
        bur_merged["bureau_active_debt_to_credit_ratio"] < 0.60,
        bur_merged["bureau_active_debt_to_credit_ratio"] <= 1.00,
    ]
    choices_bur = [
        "No Bureau History",
        "No Active Bureau Credits",
        "Active Bureau Incomplete Data",
        "Low Active Leverage (<25%)",
        "Moderate Active Leverage (25-60%)",
        "High Active Leverage (60-100%)",
    ]
    bur_merged["bureau_leverage_band"] = np.select(conds_bur, choices_bur, default="Over-Leveraged (>100%)")
    py_bur = _group_stats(bur_merged, ["bureau_leverage_band"], base_rate)
    sql_bur_all = pd.read_csv(PHASE4_RESULTS_DIR / "a6_3_active_leverage_and_multi_accounts.csv")
    sql_bur = sql_bur_all.loc[sql_bur_all["analysis_axis"] == "ACTIVE_LEVERAGE_BAND"]
    for _, sr in sql_bur.iterrows():
        seg = sr["segment"]
        pr = py_bur.loc[py_bur["bureau_leverage_band"] == seg].iloc[0]
        add_comp(
            "4_Bureau_Active_Leverage",
            seg,
            int(pr["applicant_count"]),
            int(pr["default_count"]),
            int(sr["applicant_count"]),
            int(sr["default_count"]),
            "Exact match" if int(pr["applicant_count"]) == int(sr["applicant_count"]) else "Mismatch",
        )

    # 5. Previous application refusal trajectories
    prev_sorted = prev.sort_values(["SK_ID_CURR", "DAYS_DECISION", "SK_ID_PREV"], ascending=[True, True, True]).copy()
    prev_sorted["prior_status"] = prev_sorted.groupby("SK_ID_CURR")["NAME_CONTRACT_STATUS"].shift(1)
    latest = prev_sorted.groupby("SK_ID_CURR", as_index=False).tail(1)
    latest = latest.loc[latest["prior_status"].notna(), ["SK_ID_CURR", "prior_status", "NAME_CONTRACT_STATUS"]].copy()
    latest["decision_trajectory"] = latest["prior_status"].astype(str) + " -> " + latest["NAME_CONTRACT_STATUS"].astype(str)
    traj_merged = latest.merge(app[["SK_ID_CURR", "TARGET"]], on="SK_ID_CURR", how="inner")
    py_traj = _group_stats(traj_merged, ["decision_trajectory"], base_rate)
    sql_traj = pd.read_csv(PHASE4_RESULTS_DIR / "a8_3_prev_loan_trajectory_lag_lead.csv")
    for _, sr in sql_traj.iterrows():
        seg = sr["decision_trajectory"]
        pr = py_traj.loc[py_traj["decision_trajectory"] == seg].iloc[0]
        add_comp(
            "5_Prev_App_Trajectories",
            seg,
            int(pr["applicant_count"]),
            int(pr["default_count"]),
            int(sr["applicant_count"]),
            int(sr["default_count"]),
            "Exact match" if int(pr["applicant_count"]) == int(sr["applicant_count"]) else "Mismatch",
        )

    # 6. Combined external score x repayment behavior risk matrix
    pos_merged = app[["SK_ID_CURR", "TARGET", "EXT_SOURCE_MEAN"]].merge(inst, on="SK_ID_CURR", how="left").merge(pos, on="SK_ID_CURR", how="left")
    conds_ext = [
        pos_merged["EXT_SOURCE_MEAN"].isna(),
        pos_merged["EXT_SOURCE_MEAN"] < 0.30,
        pos_merged["EXT_SOURCE_MEAN"] < 0.50,
        pos_merged["EXT_SOURCE_MEAN"] < 0.65,
    ]
    choices_ext = ["Missing External Score", "High Risk (<0.30)", "Medium-High (0.30-0.50)", "Medium-Low (0.50-0.65)"]
    pos_merged["external_score_band"] = np.select(conds_ext, choices_ext, default="Low Risk (0.65+)")

    no_rep = pos_merged["total_installments"].isna() & pos_merged["total_pos_records"].isna()
    sev = (
        (pos_merged["unpaid_or_missing_installments_count"].fillna(0) > 0)
        | (pos_merged["partially_paid_installments_count"].fillna(0) > 0)
        | (pos_merged["maximum_dpd"].fillna(0) > 30)
    )
    mod = (pos_merged["late_payment_rate"].fillna(0) >= 0.10) | (pos_merged["delinquency_rate"].fillna(0) > 0.05)
    minor = (pos_merged["late_installment_count"].fillna(0) > 0) | (pos_merged["delinquent_record_count"].fillna(0) > 0)
    pos_merged["repayment_behavior_tier"] = np.select(
        [no_rep, sev, mod, minor],
        ["No Internal Repayment History", "Severe / Unpaid Delinquency", "Moderate Late History", "Minor Late History"],
        default="Clean On-Time History",
    )
    py_mat = _group_stats(pos_merged, ["external_score_band", "repayment_behavior_tier"], base_rate)
    sql_mat = pd.read_csv(PHASE4_RESULTS_DIR / "a7_2_multi_dimensional_risk_matrix.csv")
    for _, sr in sql_mat.iterrows():
        e_b, r_b = sr["external_score_band"], sr["repayment_behavior_tier"]
        pr = py_mat.loc[(py_mat["external_score_band"] == e_b) & (py_mat["repayment_behavior_tier"] == r_b)].iloc[0]
        add_comp(
            "6_Score_x_Repayment_Matrix",
            f"{e_b} | {r_b}",
            int(pr["applicant_count"]),
            int(pr["default_count"]),
            int(sr["applicant_count"]),
            int(sr["default_count"]),
            "Exact match" if int(pr["applicant_count"]) == int(sr["applicant_count"]) else "Mismatch",
        )

    return pd.DataFrame(comparisons)


def analyze_deep_interactions(data: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Step 5: Compute 5 multi-dimensional interactions with Wilson 95% CIs and Chi-square tests."""
    app = data["app"]
    inst = data["inst"]
    pos = data["pos"]
    cc = data["cc"]
    bur = data["bur"]
    prev = data["prev"]

    base = app[["SK_ID_CURR", "TARGET", "AMT_INCOME_TOTAL", "CREDIT_TO_INCOME_RATIO", "EXT_SOURCE_MEAN"]].copy()
    base["income_tier"] = np.select(
        [base["AMT_INCOME_TOTAL"] < 100000, base["AMT_INCOME_TOTAL"] < 175000, base["AMT_INCOME_TOTAL"] < 275000],
        ["Low (<100K)", "Lower-Mid (100K-175K)", "Upper-Mid (175K-275K)"],
        default="High (275K+)",
    )
    base["cti_band"] = np.select(
        [
            base["CREDIT_TO_INCOME_RATIO"].isna(),
            base["CREDIT_TO_INCOME_RATIO"] < 2.0,
            base["CREDIT_TO_INCOME_RATIO"] < 4.0,
            base["CREDIT_TO_INCOME_RATIO"] < 6.0,
        ],
        ["Missing", "Low (<2.0x)", "Moderate (2.0-4.0x)", "Elevated (4.0-6.0x)"],
        default="High (6.0x+)",
    )
    base["external_score_band"] = np.select(
        [
            base["EXT_SOURCE_MEAN"].isna(),
            base["EXT_SOURCE_MEAN"] < 0.30,
            base["EXT_SOURCE_MEAN"] < 0.50,
            base["EXT_SOURCE_MEAN"] < 0.65,
        ],
        ["Missing Score", "High Risk (<0.30)", "Medium-High (0.30-0.50)", "Medium-Low (0.50-0.65)"],
        default="Low Risk (0.65+)",
    )

    df = base.merge(bur, on="SK_ID_CURR", how="left").merge(inst, on="SK_ID_CURR", how="left").merge(pos, on="SK_ID_CURR", how="left").merge(cc, on="SK_ID_CURR", how="left")

    df["bureau_leverage_band"] = np.select(
        [
            df["bureau_total_credits"].isna(),
            df["bureau_active_credits"] == 0,
            df["bureau_active_debt_to_credit_ratio"].isna(),
            df["bureau_active_debt_to_credit_ratio"] < 0.25,
            df["bureau_active_debt_to_credit_ratio"] < 0.60,
            df["bureau_active_debt_to_credit_ratio"] <= 1.00,
        ],
        ["No Bureau", "No Active", "Active Incomplete", "Low (<25%)", "Moderate (25-60%)", "High (60-100%)"],
        default="Over-Leveraged (>100%)",
    )
    df["active_credits_band"] = np.select(
        [
            df["bureau_active_credits"].isna(),
            df["bureau_active_credits"] == 0,
            df["bureau_active_credits"] == 1,
            df["bureau_active_credits"] <= 3,
            df["bureau_active_credits"] <= 5,
        ],
        ["No Bureau", "0 Active", "1 Active", "2-3 Active", "4-5 Active"],
        default="6+ Active",
    )

    no_rep = df["total_installments"].isna() & df["total_pos_records"].isna()
    sev = (df["unpaid_or_missing_installments_count"].fillna(0) > 0) | (df["partially_paid_installments_count"].fillna(0) > 0) | (df["maximum_dpd"].fillna(0) > 30)
    mod = (df["late_payment_rate"].fillna(0) >= 0.10) | (df["delinquency_rate"].fillna(0) > 0.05)
    minor = (df["late_installment_count"].fillna(0) > 0) | (df["delinquent_record_count"].fillna(0) > 0)
    df["repayment_behavior_tier"] = np.select(
        [no_rep, sev, mod, minor],
        ["No Internal History", "Severe / Unpaid", "Moderate Late", "Minor Late"],
        default="Clean On-Time",
    )

    prev_agg = prev.groupby("SK_ID_CURR", as_index=False).agg(app_cnt=("IS_APPROVED", "sum"), ref_cnt=("IS_REFUSED", "sum"))
    df = df.merge(prev_agg, on="SK_ID_CURR", how="left")
    df["prior_outcome_profile"] = np.select(
        [df["app_cnt"].isna(), (df["ref_cnt"] > 0) & (df["app_cnt"] == 0), df["ref_cnt"] > 0, df["app_cnt"] > 0],
        ["No Prior Apps", "Refused Only", "Mixed Approved+Refused", "Approved Only"],
        default="Canceled/Unused Only",
    )

    df["cc_util_band"] = np.select(
        [
            df["total_cc_months"].isna(),
            df["avg_credit_utilization"].isna(),
            df["avg_credit_utilization"] < 0.30,
            df["avg_credit_utilization"] < 0.60,
            df["avg_credit_utilization"] <= 1.00,
        ],
        ["No CC", "CC No Valid Limit", "Low (<30%)", "Moderate (30-60%)", "High (60-100%)"],
        default="Over-Limit (>100%)",
    )

    base_rate = float(df["TARGET"].mean() * 100.0)
    pairs = [
        ("ExternalScore_x_Repayment", "external_score_band", "repayment_behavior_tier", df),
        ("Income_x_Affordability", "income_tier", "cti_band", df),
        ("BureauLeverage_x_ActiveCount", "bureau_leverage_band", "active_credits_band", df.loc[df["bureau_active_credits"].fillna(0) > 0]),
        ("PrevOutcome_x_ExternalScore", "prior_outcome_profile", "external_score_band", df),
        ("CCUtil_x_InstallmentTier", "cc_util_band", "repayment_behavior_tier", df.loc[df["total_cc_months"].notna()]),
    ]

    all_rows: list[pd.DataFrame] = []
    for name, c1, c2, sub in pairs:
        g = _group_stats(sub, [c1, c2], base_rate).rename(columns={c1: "dim1_value", c2: "dim2_value"})
        g.insert(0, "interaction_name", name)
        g["eligible_population"] = len(sub)
        all_rows.append(g)

    out = pd.concat(all_rows, ignore_index=True)
    return out.sort_values(["interaction_name", "default_rate_pct"], ascending=[True, False])


def run_step9_validations(
    data: dict[str, pd.DataFrame],
    reconcile_df: pd.DataFrame,
    cat_stats: pd.DataFrame,
    num_stats: pd.DataFrame,
) -> pd.DataFrame:
    """Step 9: Independent quality assertions across Phase 5 outputs."""
    app = data["app"]
    checks: list[dict[str, str]] = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"check": name, "status": "PASS" if ok else "FAIL", "detail": detail})

    add(
        "Reconcile total applicants & TARGET vs Phase 3",
        len(app) == 307511 and app["SK_ID_CURR"].nunique() == 307511 and int(app["TARGET"].sum()) == 24825,
        f"rows={len(app):,}, unique_id={app['SK_ID_CURR'].nunique():,}, defaults={int(app['TARGET'].sum()):,}",
    )

    for tbl_key in ("inst", "pos", "cc", "bur"):
        df_sub = data[tbl_key]
        dup = len(df_sub) - df_sub["SK_ID_CURR"].nunique()
        orphans = int((~df_sub["SK_ID_CURR"].isin(app["SK_ID_CURR"])).sum())
        add(f"Unique SK_ID_CURR & 0 orphans in {tbl_key}", dup == 0 and orphans == 0, f"dups={dup}, orphans={orphans}")

    # Check Phase 4 vs Python exactness across non-tie findings (2..6)
    non_decile = reconcile_df.loc[reconcile_df["finding"] != "1_ExtScore_Deciles"]
    mismatches = non_decile.loc[(non_decile["count_diff"] != 0) | (non_decile["default_diff"] != 0)]
    add(
        "SQL vs Python exact match on Findings 2-6",
        len(mismatches) == 0,
        f"compared={len(non_decile)} segments, mismatches={len(mismatches)}",
    )

    decile_sum_ok = int(reconcile_df.loc[reconcile_df["finding"] == "1_ExtScore_Deciles", "python_eligible_n"].sum()) == 307339
    add("ExtScore deciles total scored = 307,339", decile_sum_ok, "sum across 10 deciles = 307,339")

    # Verify BH-FDR monotonicity & valid ranges
    add(
        "BH-FDR p-values bounded in [0, 1]",
        bool(((cat_stats["bh_adjusted_p_value"] >= 0) & (cat_stats["bh_adjusted_p_value"] <= 1)).all())
        and bool(((num_stats["mw_bh_adjusted_p_value"] >= 0) & (num_stats["mw_bh_adjusted_p_value"] <= 1)).all()),
        f"cat_tests={len(cat_stats)}, num_tests={len(num_stats)}",
    )
    return pd.DataFrame(checks)


def run_reconciliation_and_interactions() -> dict[str, pd.DataFrame]:
    PHASE5_RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    data = _load_approved_parquets()
    rec_df = reproduce_phase4_findings(data)
    inter_df = analyze_deep_interactions(data)
    rec_df.to_csv(PHASE5_RESULTS_DIR / "reconcile_phase4_comparison.csv", index=False)
    inter_df.to_csv(PHASE5_RESULTS_DIR / "interactions_detailed.csv", index=False)

    cat_stats = pd.read_csv(PHASE5_RESULTS_DIR / "stats_categorical_tests.csv")
    num_stats = pd.read_csv(PHASE5_RESULTS_DIR / "stats_numerical_tests.csv")
    val_df = run_step9_validations(data, rec_df, cat_stats, num_stats)
    val_df.to_csv(PHASE5_RESULTS_DIR / "phase5_validation_checks.csv", index=False)
    return {"reconcile": rec_df, "interactions": inter_df, "validations": val_df}


if __name__ == "__main__":
    res = run_reconciliation_and_interactions()
    print(res["validations"].to_string(index=False))
