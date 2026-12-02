"""
Phase 5 Step 6: Publication-Quality Risk Visualizations
=====================================================
Generates 10 analytical charts saved in `reports/analysis/phase5/charts/`:
  01_target_distribution.png
  02_numeric_distributions.png
  03_risk_variables_boxplots.png
  04_ext_score_deciles.png
  05_cc_utilization_vs_target.png
  06_repayment_behavior_vs_target.png
  07_bureau_leverage_vs_target.png
  08_prev_app_trajectories.png
  09_combined_risk_matrix_heatmap.png
  10_correlation_heatmap.png
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from config import PHASE4_RESULTS_DIR, PHASE5_CHARTS_DIR, PHASE5_RESULTS_DIR, get_duckdb_con, wilson_ci_pct

sns.set_theme(style="whitegrid", context="notebook")
plt.rcParams["figure.dpi"] = 150
plt.rcParams["savefig.dpi"] = 300
plt.rcParams["axes.titleweight"] = "bold"

PALETTE_TARGET = {0: "#2b6cb0", 1: "#c53030"}


def _rate_err_bars(df: pd.DataFrame, count_col: str = "applicant_count", def_col: str = "default_count") -> tuple[np.ndarray, np.ndarray]:
    lows, highs = [], []
    for _, r in df.iterrows():
        n = int(r[count_col])
        d = int(r[def_col])
        rate = d / n * 100.0
        l, h = wilson_ci_pct(d, n)
        lows.append(max(rate - l, 0.0))
        highs.append(max(h - rate, 0.0))
    return np.array(lows), np.array(highs)


def make_charts() -> list[Path]:
    """Generate all 10 Phase 5 charts and return their file paths."""
    PHASE5_CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    con = get_duckdb_con()
    saved: list[Path] = []

    try:
        # 1. TARGET distribution
        t_df = con.execute(
            """
            SELECT NAME_CONTRACT_TYPE, TARGET, COUNT(*) AS cnt
            FROM fact_applications
            GROUP BY 1, 2
            ORDER BY 1, 2
            """
        ).fetchdf()
        fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
        tot = t_df.groupby("TARGET", as_index=False)["cnt"].sum()
        bars = axes[0].bar(
            ["TARGET = 0\n(Non-Default)", "TARGET = 1\n(Payment Difficulties)"],
            tot["cnt"],
            color=[PALETTE_TARGET[0], PALETTE_TARGET[1]],
            width=0.55,
        )
        for b, cnt in zip(bars, tot["cnt"]):
            pct = cnt / 307511 * 100.0
            axes[0].text(b.get_x() + b.get_width() / 2, b.get_height() + 4000, f"{cnt:,}\n({pct:.2f}%)", ha="center", va="bottom", fontsize=9)
        axes[0].set_ylim(0, 325000)
        axes[0].set_ylabel("Applicant Count")
        axes[0].set_title("Overall TARGET Distribution (N = 307,511)")

        ct = t_df.pivot(index="NAME_CONTRACT_TYPE", columns="TARGET", values="cnt")
        rates = ct[1] / (ct[0] + ct[1]) * 100.0
        counts = ct[0] + ct[1]
        bars2 = axes[1].bar(rates.index, rates.values, color=["#2c7a7b", "#4a5568"], width=0.5)
        axes[1].axhline(8.0729, color="#c53030", linestyle="--", linewidth=1.2, label="Portfolio Baseline (8.07%)")
        for b, r_val, n_val in zip(bars2, rates.values, counts.values):
            axes[1].text(b.get_x() + b.get_width() / 2, b.get_height() + 0.25, f"{r_val:.2f}%\n(n={n_val:,})", ha="center", va="bottom", fontsize=9)
        axes[1].set_ylim(0, 11)
        axes[1].set_ylabel("Observed Default Rate (%)")
        axes[1].set_title("Default Rate by Contract Type")
        axes[1].legend(frameon=True)
        fig.suptitle("Portfolio Target Imbalance & Contract Split (Imbalance Ratio 11.39 : 1)", y=1.02)
        plt.tight_layout()
        p1 = PHASE5_CHARTS_DIR / "01_target_distribution.png"
        fig.savefig(p1, bbox_inches="tight")
        plt.close(fig)
        saved.append(p1)

        # Sample / full vectors for distributions & boxplots
        num_df = con.execute(
            """
            SELECT
                a.TARGET,
                LOG10(GREATEST(a.AMT_INCOME_TOTAL, 1.0)) AS log10_income,
                LOG10(GREATEST(a.AMT_CREDIT, 1.0)) AS log10_credit,
                a.AGE_YEARS,
                a.EXT_SOURCE_2,
                a.EXT_SOURCE_3,
                a.EXT_SOURCE_MEAN,
                b.bureau_active_debt_to_credit_ratio,
                cc.avg_credit_utilization
            FROM fact_applications AS a
            LEFT JOIN agg_bureau_behavior AS b USING (SK_ID_CURR)
            LEFT JOIN agg_credit_card_behavior AS cc USING (SK_ID_CURR)
            """
        ).fetchdf()

        # 2. Numerical distributions (histograms/KDE by TARGET)
        fig, axes = plt.subplots(2, 2, figsize=(12, 8.5))
        specs = [
            ("log10_income", "Log10(Annual Income) (N = 307,511)", axes[0, 0]),
            ("log10_credit", "Log10(Loan Credit Amount) (N = 307,511)", axes[0, 1]),
            ("AGE_YEARS", "Applicant Age in Years (N = 307,511)", axes[1, 0]),
            ("EXT_SOURCE_MEAN", "Mean External Credit Score (N = 307,339)", axes[1, 1]),
        ]
        for col, title, ax in specs:
            for t_val, lbl in [(0, "TARGET = 0"), (1, "TARGET = 1")]:
                vals = num_df.loc[num_df["TARGET"] == t_val, col].dropna()
                sns.kdeplot(vals, ax=ax, label=lbl, color=PALETTE_TARGET[t_val], linewidth=2, common_norm=False)
            ax.set_title(title)
            ax.set_ylabel("Density")
            ax.legend(frameon=True)
        fig.suptitle("Key Numerical Feature Distributions by TARGET (Log10 Scale for Skewed Amounts)", y=1.01)
        plt.tight_layout()
        p2 = PHASE5_CHARTS_DIR / "02_numeric_distributions.png"
        fig.savefig(p2, bbox_inches="tight")
        plt.close(fig)
        saved.append(p2)

        # 3. Box plots for key risk variables
        fig, axes = plt.subplots(1, 4, figsize=(15, 4.8))
        box_specs = [
            ("EXT_SOURCE_MEAN", "EXT_SOURCE_MEAN\n(N = 307,339)", None, axes[0]),
            ("AGE_YEARS", "Applicant Age (Years)\n(N = 307,511)", None, axes[1]),
            ("bureau_active_debt_to_credit_ratio", "Active Bureau Debt/Credit\n(N = 202,899; clipped at 1.5)", (0, 1.5), axes[2]),
            ("avg_credit_utilization", "Avg Credit Card Utilization\n(N = 86,036; clipped at 1.5)", (-0.05, 1.5), axes[3]),
        ]
        for col, title, ylim, ax in box_specs:
            sub = num_df[["TARGET", col]].dropna()
            sns.boxplot(data=sub, x="TARGET", y=col, hue="TARGET", palette=PALETTE_TARGET, legend=False, showfliers=False, ax=ax)
            if ylim:
                ax.set_ylim(ylim)
            ax.set_xticks([0, 1])
            ax.set_xticklabels(["TARGET=0", "TARGET=1"])
            ax.set_xlabel("")
            ax.set_title(title, fontsize=10)
        fig.suptitle("Risk Variable Distributions by TARGET (Outlier Fliers Hidden for IQR Clarity)", y=1.03)
        plt.tight_layout()
        p3 = PHASE5_CHARTS_DIR / "03_risk_variables_boxplots.png"
        fig.savefig(p3, bbox_inches="tight")
        plt.close(fig)
        saved.append(p3)

        # 4. External score decile gradient
        dec_df = pd.read_csv(PHASE4_RESULTS_DIR / "a8_2_ext_score_deciles_lag_lead.csv")
        err_l, err_h = _rate_err_bars(dec_df)
        fig, ax1 = plt.subplots(figsize=(11, 5.2))
        x = dec_df["score_decile"].to_numpy()
        ax1.bar(x, dec_df["default_rate_pct"], yerr=[err_l, err_h], capsize=3, color="#2b6cb0", alpha=0.88, label="Default Rate (%) with 95% Wilson CI")
        ax1.axhline(8.0729, color="#718096", linestyle="--", linewidth=1.2, label="Portfolio Baseline (8.07%)")
        for xi, r_val in zip(x, dec_df["default_rate_pct"]):
            ax1.text(xi, r_val + 0.7, f"{r_val:.2f}%", ha="center", va="bottom", fontsize=8.5)
        ax1.set_xticks(x)
        ax1.set_xlabel("EXT_SOURCE_MEAN Decile (1 = Lowest Score <= 0.304, 10 = Highest Score >= 0.693; ~30,734 / decile)")
        ax1.set_ylabel("Observed Default Rate (%)")
        ax1.set_ylim(0, 27)
        ax2 = ax1.twinx()
        ax2.plot(x, dec_df["cumulative_default_capture_pct"], color="#c53030", marker="o", linewidth=2, label="Cumulative Default Capture (%)")
        ax2.set_ylabel("Cumulative Share of Scored Defaults (%)", color="#c53030")
        ax2.set_ylim(0, 108)
        ax2.grid(False)
        h1, l1 = ax1.get_legend_handles_labels()
        h2, l2 = ax2.get_legend_handles_labels()
        ax1.legend(h1 + h2, l1 + l2, loc="center right", frameon=True)
        ax1.set_title("External Score Decile Default Gradient & Cumulative Capture (Eligible Scored N = 307,339)")
        plt.tight_layout()
        p4 = PHASE5_CHARTS_DIR / "04_ext_score_deciles.png"
        fig.savefig(p4, bbox_inches="tight")
        plt.close(fig)
        saved.append(p4)

        # 5. Credit card utilization vs TARGET rate
        cc_df = pd.read_csv(PHASE4_RESULTS_DIR / "a5_3_credit_card_utilization_and_dpd.csv")
        order_cc = [
            "Over-Limit Utilization (>100%)",
            "High Utilization (60-100%)",
            "Cardholder - No Valid Positive Limit",
            "Moderate Utilization (30-60%)",
            "Low Utilization (10-30%)",
            "Very Low Utilization (0-10%)",
            "Negative Balance / Credit (<0%)",
            "No Credit Card History",
        ]
        cc_df = cc_df.set_index("cc_util_band").loc[order_cc].reset_index()
        err_l, err_h = _rate_err_bars(cc_df)
        fig, ax = plt.subplots(figsize=(11, 5.4))
        colors_cc = ["#9b2c2c" if "Over-Limit" in s else ("#718096" if "No Credit Card" in s else "#2b6cb0") for s in cc_df["cc_util_band"]]
        y_pos = np.arange(len(cc_df))
        ax.barh(y_pos, cc_df["default_rate_pct"], xerr=[err_l, err_h], capsize=3, color=colors_cc, alpha=0.9)
        ax.axvline(8.0729, color="#c53030", linestyle="--", linewidth=1.2, label="Portfolio Baseline (8.07%)")
        for yi, (_, r) in enumerate(cc_df.iterrows()):
            ax.text(r["default_rate_pct"] + 0.8, yi, f"{r['default_rate_pct']:.2f}% (n={int(r['applicant_count']):,})", va="center", fontsize=8.5)
        ax.set_yticks(y_pos)
        ax.set_yticklabels(cc_df["cc_util_band"])
        ax.invert_yaxis()
        ax.set_xlim(0, 34)
        ax.set_xlabel("Observed Default Rate (%) with 95% Wilson CI")
        ax.set_title("Credit Card Utilization vs. Default Rate (Cardholders N = 86,905; Portfolio N = 307,511)")
        ax.legend(loc="lower right", frameon=True)
        plt.tight_layout()
        p5 = PHASE5_CHARTS_DIR / "05_cc_utilization_vs_target.png"
        fig.savefig(p5, bbox_inches="tight")
        plt.close(fig)
        saved.append(p5)

        # 6. Repayment behavior vs TARGET rate (Installment cohorts)
        inst_df = pd.read_csv(PHASE4_RESULTS_DIR / "a5_1_installment_behavior_summary.csv")
        err_l, err_h = _rate_err_bars(inst_df)
        fig, ax = plt.subplots(figsize=(11, 5.2))
        y_pos = np.arange(len(inst_df))
        cols_i = ["#9b2c2c" if ("Unpaid" in s or "Partially" in s) else ("#718096" if "No Installment" in s else "#2b6cb0") for s in inst_df["installment_cohort"]]
        ax.barh(y_pos, inst_df["default_rate_pct"], xerr=[err_l, err_h], capsize=3, color=cols_i, alpha=0.9)
        ax.axvline(8.0729, color="#c53030", linestyle="--", linewidth=1.2, label="Portfolio Baseline (8.07%)")
        for yi, (_, r) in enumerate(inst_df.iterrows()):
            ax.text(r["default_rate_pct"] + 0.5, yi, f"{r['default_rate_pct']:.2f}% (n={int(r['applicant_count']):,})", va="center", fontsize=8.5)
        ax.set_yticks(y_pos)
        ax.set_yticklabels(inst_df["installment_cohort"])
        ax.invert_yaxis()
        ax.set_xlim(0, 25)
        ax.set_xlabel("Observed Default Rate (%) with 95% Wilson CI")
        ax.set_title("Obligation-Level Installment Repayment Behavior vs. Default Rate (N = 307,511)")
        ax.legend(loc="lower right", frameon=True)
        plt.tight_layout()
        p6 = PHASE5_CHARTS_DIR / "06_repayment_behavior_vs_target.png"
        fig.savefig(p6, bbox_inches="tight")
        plt.close(fig)
        saved.append(p6)

        # 7. Bureau active leverage vs TARGET rate
        bur_all = pd.read_csv(PHASE4_RESULTS_DIR / "a6_3_active_leverage_and_multi_accounts.csv")
        bur_df = bur_all.loc[bur_all["analysis_axis"] == "ACTIVE_LEVERAGE_BAND"].copy()
        err_l, err_h = _rate_err_bars(bur_df)
        fig, ax = plt.subplots(figsize=(11, 5.0))
        y_pos = np.arange(len(bur_df))
        cols_b = ["#9b2c2c" if "Over-Leveraged" in s else ("#718096" if ("No " in s or "Incomplete" in s) else "#2b6cb0") for s in bur_df["segment"]]
        ax.barh(y_pos, bur_df["default_rate_pct"], xerr=[err_l, err_h], capsize=3, color=cols_b, alpha=0.9)
        ax.axvline(8.0729, color="#c53030", linestyle="--", linewidth=1.2, label="Portfolio Baseline (8.07%)")
        for yi, (_, r) in enumerate(bur_df.iterrows()):
            ax.text(r["default_rate_pct"] + 0.4, yi, f"{r['default_rate_pct']:.2f}% (n={int(r['applicant_count']):,})", va="center", fontsize=8.5)
        ax.set_yticks(y_pos)
        ax.set_yticklabels(bur_df["segment"])
        ax.invert_yaxis()
        ax.set_xlim(0, 20.5)
        ax.set_xlabel("Observed Default Rate (%) with 95% Wilson CI")
        ax.set_title("Strict Pre-Application Active Bureau Leverage vs. Default Rate (Valid Active Ratio N = 202,899; Portfolio N = 307,511)")
        ax.legend(loc="lower right", frameon=True)
        plt.tight_layout()
        p7 = PHASE5_CHARTS_DIR / "07_bureau_leverage_vs_target.png"
        fig.savefig(p7, bbox_inches="tight")
        plt.close(fig)
        saved.append(p7)

        # 8. Previous application trajectory comparison
        traj_df = pd.read_csv(PHASE4_RESULTS_DIR / "a8_3_prev_loan_trajectory_lag_lead.csv").head(10)
        err_l, err_h = _rate_err_bars(traj_df)
        fig, ax = plt.subplots(figsize=(11, 5.2))
        y_pos = np.arange(len(traj_df))
        cols_t = ["#9b2c2c" if s.endswith("Refused") else ("#2f855a" if s == "Approved -> Approved" else "#2b6cb0") for s in traj_df["decision_trajectory"]]
        ax.barh(y_pos, traj_df["current_default_rate_pct"], xerr=[err_l, err_h], capsize=3, color=cols_t, alpha=0.9)
        ax.axvline(8.0729, color="#c53030", linestyle="--", linewidth=1.2, label="Portfolio Baseline (8.07%)")
        for yi, (_, r) in enumerate(traj_df.iterrows()):
            ax.text(r["current_default_rate_pct"] + 0.35, yi, f"{r['current_default_rate_pct']:.2f}% (n={int(r['applicant_count']):,})", va="center", fontsize=8.5)
        ax.set_yticks(y_pos)
        ax.set_yticklabels(traj_df["decision_trajectory"])
        ax.invert_yaxis()
        ax.set_xlim(0, 19.5)
        ax.set_xlabel("Current Loan Default Rate (%) with 95% Wilson CI")
        ax.set_title("Top Returning-Borrower Prior Decision Trajectories vs. Current Default Rate (N >= 500 per trajectory)")
        ax.legend(loc="lower right", frameon=True)
        plt.tight_layout()
        p8 = PHASE5_CHARTS_DIR / "08_prev_app_trajectories.png"
        fig.savefig(p8, bbox_inches="tight")
        plt.close(fig)
        saved.append(p8)

        # 9. Combined risk matrix heatmap (2D External Score x Repayment Tier)
        mat_df = pd.read_csv(PHASE4_RESULTS_DIR / "a7_2_multi_dimensional_risk_matrix.csv")
        row_ord = ["High Risk (<0.30)", "Medium-High (0.30-0.50)", "Medium-Low (0.50-0.65)", "Low Risk (0.65+)", "Missing External Score"]
        col_ord = ["Severe / Unpaid Delinquency", "Moderate Late History", "Minor Late History", "Clean On-Time History", "No Internal Repayment History"]
        piv_rate = mat_df.pivot(index="external_score_band", columns="repayment_behavior_tier", values="default_rate_pct").reindex(index=row_ord, columns=col_ord)
        piv_n = mat_df.pivot(index="external_score_band", columns="repayment_behavior_tier", values="applicant_count").reindex(index=row_ord, columns=col_ord)
        annot = piv_rate.copy().astype(object)
        for r_idx in row_ord:
            for c_idx in col_ord:
                rv = piv_rate.loc[r_idx, c_idx]
                nv = piv_n.loc[r_idx, c_idx]
                annot.loc[r_idx, c_idx] = f"{rv:.2f}%\n(n={int(nv):,})" if pd.notna(rv) else ""

        fig, ax = plt.subplots(figsize=(12.5, 6.0))
        sns.heatmap(piv_rate, annot=annot, fmt="", cmap="YlOrRd", linewidths=0.6, cbar_kws={"label": "Default Rate (%)"}, ax=ax)
        ax.set_xlabel("Historical Repayment Behavior Tier")
        ax.set_ylabel("External Credit Score Band")
        ax.set_title("Combined Risk Matrix: External Score Band x Repayment Behavior Tier (N = 307,511)")
        plt.tight_layout()
        p9 = PHASE5_CHARTS_DIR / "09_combined_risk_matrix_heatmap.png"
        fig.savefig(p9, bbox_inches="tight")
        plt.close(fig)
        saved.append(p9)

        # 10. Spearman rank correlation heatmap across key numeric risk variables
        corr_df = con.execute(
            """
            SELECT
                CAST(a.TARGET AS DOUBLE) AS TARGET,
                a.EXT_SOURCE_MEAN,
                a.AGE_YEARS,
                a.EMPLOYMENT_YEARS,
                a.AMT_INCOME_TOTAL,
                a.AMT_CREDIT,
                a.CREDIT_TO_INCOME_RATIO,
                i.late_payment_rate,
                pos.delinquency_rate AS pos_delinquency_rate,
                cc.avg_credit_utilization AS cc_avg_utilization,
                b.bureau_active_debt_to_credit_ratio,
                b.bureau_active_credits
            FROM fact_applications AS a
            LEFT JOIN agg_installment_behavior AS i USING (SK_ID_CURR)
            LEFT JOIN agg_pos_behavior AS pos USING (SK_ID_CURR)
            LEFT JOIN agg_credit_card_behavior AS cc USING (SK_ID_CURR)
            LEFT JOIN agg_bureau_behavior AS b USING (SK_ID_CURR)
            """
        ).fetchdf()
        sp_corr = corr_df.corr(method="spearman")
        fig, ax = plt.subplots(figsize=(11, 8.8))
        mask = np.triu(np.ones_like(sp_corr, dtype=bool), k=1)
        sns.heatmap(sp_corr, mask=mask, annot=True, fmt=".2f", cmap="RdBu_r", center=0.0, vmin=-0.5, vmax=0.5, linewidths=0.5, ax=ax)
        ax.set_title("Spearman Rank Correlation Matrix (Pairwise-Complete Observations; Monotonic Associations Only)")
        plt.tight_layout()
        p10 = PHASE5_CHARTS_DIR / "10_correlation_heatmap.png"
        fig.savefig(p10, bbox_inches="tight")
        plt.close(fig)
        saved.append(p10)

    finally:
        con.close()

    return saved


if __name__ == "__main__":
    paths = make_charts()
    print(f"Generated {len(paths)} charts.")
