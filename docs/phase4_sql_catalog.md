# Phase 4 SQL Query Catalog

Comprehensive technical reference for all **32 SQL queries** across 9 files in `sql/phase4/`, executed against `data/database/credit_risk.duckdb` via `src/analysis/run_phase4_sql.py`.

---

## Analysis 1: Portfolio Risk Overview (`sql/phase4/01_portfolio_risk_overview.sql`)

| Query ID | Output CSV | Business Question | SQL Techniques | Source | Key Filters / Null Handling | Output Metrics | Caveats |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `A1_1_portfolio_baseline` | `a1_1_portfolio_baseline.csv` | Overall portfolio size, defaults, default rate, and total credit exposure? | `DECIMAL(18,4)` sum, `COUNT(DISTINCT)` | `vw_application_risk_overview` | None (all 307,511 rows) | `total_applicants`, `default_count`, `portfolio_default_rate_pct`, `total_credit_requested`, `avg_credit_amount`, `avg_income_amount` | Labeled training cohort only |
| `A1_2_default_by_contract_type` | `a1_2_default_by_contract_type.csv` | Default risk by Cash vs Revolving loans? | CTE baseline, `CROSS JOIN`, window `SUM() OVER ()` | `vw_application_risk_overview` | `COALESCE` for NULL | `applicant_count`, `share_of_applicants_pct`, `default_count`, `default_rate_pct`, `diff_from_baseline_pp`, `avg_credit_amount` | Unadjusted univariate rate |
| `A1_3_default_by_gender` | `a1_3_default_by_gender.csv` | Default rate by gender including XNA/NULL? | CTE baseline, `COALESCE` | `vw_application_risk_overview` | Labels 4 NULLs as `'Missing / Placeholder (XNA)'` | `applicant_count`, `share_of_applicants_pct`, `default_count`, `default_rate_pct`, `diff_from_baseline_pp` | XNA n=4 (too small for rate inference) |
| `A1_4_default_by_income_type` | `a1_4_default_by_income_type.csv` | Default risk across income types? | CTE baseline, `GROUP BY` | `vw_application_risk_overview` | `COALESCE` | `applicant_count`, `share_of_applicants_pct`, `default_count`, `default_rate_pct`, `diff_from_baseline_pp` | Maternity leave (n=5), Businessman (n=10), Student (n=18), Unemployed (n=22) tiny cohorts |
| `A1_5_default_by_education` | `a1_5_default_by_education.csv` | Default risk across education levels? | CTE baseline, `GROUP BY` | `vw_application_risk_overview` | `COALESCE` | `applicant_count`, `share_of_applicants_pct`, `default_count`, `default_rate_pct`, `diff_from_baseline_pp` | Academic degree n=164 |
| `A1_6_default_by_family_status` | `a1_6_default_by_family_status.csv` | Default risk across marital/family status? | CTE baseline, `GROUP BY` | `vw_application_risk_overview` | Preserves `'Unknown'` (n=2) | `applicant_count`, `share_of_applicants_pct`, `default_count`, `default_rate_pct`, `diff_from_baseline_pp` | Univariate rate |
| `A1_7_default_by_organization_type` | `a1_7_default_by_organization_type.csv` | Default rate across all 58 organization types? | CTE baseline, `COALESCE` | `vw_application_risk_overview` | Labels 55,374 NULLs as `'Missing / Placeholder (XNA)'` | `applicant_count`, `share_of_applicants_pct`, `default_count`, `default_rate_pct`, `diff_from_baseline_pp` | XNA aligns with Pensioners; tiny industry sub-buckets |

---

## Analysis 2: Income, Affordability & Loan Risk (`sql/phase4/02_income_affordability_risk.sql`)

| Query ID | Output CSV | Business Question | SQL Techniques | Source | Key Filters / Null Handling | Output Metrics | Caveats |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `A2_1_monetary_and_ratio_distributions` | `a2_1_monetary_and_ratio_distributions.csv` | Quantiles of income, credit, annuity, and ratios? | `QUANTILE_CONT`, `NULLIF`, `UNION ALL` | `vw_application_risk_overview` | `NULLIF(AMT_CREDIT, 0.0)` | `valid_n`, `missing_n`, `min`, `p10`, `p25`, `median`, `p75`, `p90`, `p99`, `max`, `mean` | Extreme income outliers pull `mean` above `p50` |
| `A2_2_risk_by_income_tier` | `a2_2_risk_by_income_tier.csv` | Default rate and credit exposure across income tiers? | CTE baseline, `GROUP BY` | `vw_borrower_risk_segments` | Bands defined in view (`<100K`, `100-175K`, `175-275K`, `275K+`) | `applicant_count`, `share_of_applicants_pct`, `default_count`, `default_rate_pct`, `diff_from_baseline_pp`, `avg_credit_amount`, `avg_credit_to_income` | Unverified self-reported income |
| `A2_3_risk_by_affordability_tiers` | `a2_3_risk_by_affordability_tiers.csv` | Default rate across credit-to-income & annuity-to-income bands? | CTE banding, `UNION ALL`, window `SUM() OVER (PARTITION BY)` | `vw_application_risk_overview` | Explicit NULL band for 12 missing annuity rows | `dimension`, `affordability_tier`, `applicant_count`, `share_pct`, `default_count`, `default_rate_pct`, `diff_from_baseline_pp` | Analytical bands, not underwriting policy DSR cutoffs; subject to approval selection |
| `A2_4_risk_by_goods_to_credit_band` | `a2_4_risk_by_goods_to_credit_band.csv` | Risk when credit exceeds goods price (`goods/credit < 1.0`)? | `NULLIF`, `CASE` banding | `vw_application_risk_overview` | 278 NULL `AMT_GOODS_PRICE` separated | `goods_to_credit_band`, `applicant_count`, `share_pct`, `default_count`, `default_rate_pct`, `diff_from_baseline_pp` | Does not distinguish financed insurance vs cash add-ons |
| `A2_5_high_loan_exposure_segments` | `a2_5_high_loan_exposure_segments.csv` | Cross-section of income tier × credit-to-income exposure? | `DECIMAL(18,4)` sum, `CASE` cross-tab | `vw_borrower_risk_segments` | None | `income_tier`, `cti_band`, `applicant_count`, `default_count`, `default_rate_pct`, `diff_from_baseline_pp`, `total_credit_exposure` | Confounded by underwriting approval bias on high CTI |

---

## Analysis 3: External Credit Score Analysis (`sql/phase4/03_external_credit_scores.sql`)

| Query ID | Output CSV | Business Question | SQL Techniques | Source | Key Filters / Null Handling | Output Metrics | Caveats |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `A3_1_ext_source_distributions_and_missing` | `a3_1_ext_source_distributions_and_missing.csv` | Coverage, missingness, and quantiles of `EXT_SOURCE_1/2/3` and mean? | `QUANTILE_CONT`, `UNION ALL` | `vw_application_risk_overview` | Explicit `missing_count` & `missing_pct` | `available_count`, `missing_count`, `missing_pct`, `min`, `p25`, `median`, `p75`, `max`, `mean` | Empirical normalized scores, not calibrated PDs |
| `A3_2_risk_by_ext_score_bands` | `a3_2_risk_by_ext_score_bands.csv` | Default rate across 0.20 score bins per source? | `UNION ALL` unpivot, `CASE` bins | `vw_application_risk_overview` | Explicit `'Missing'` bin per score | `source_col`, `score_band`, `applicant_count`, `share_of_portfolio_pct`, `default_count`, `default_rate_pct` | Different missingness rates across the 3 sources |
| `A3_3_ext_score_combination_availability` | `a3_3_ext_score_combination_availability.csv` | Risk across the 8 combinations of score availability? | String pattern encoding, `GROUP BY` | `vw_application_risk_overview` | Preserves `AVG(EXT_SOURCE_MEAN)` as `NaN` when 0 scores | `available_score_count`, `score_availability_pattern`, `applicant_count`, `share_pct`, `default_count`, `default_rate_pct`, `diff_from_baseline_pp`, `avg_available_score` | Thin patterns (`1 \| - \| -` n=58) have small sample size |

---

## Analysis 4: Previous Loan Application Analysis (`sql/phase4/04_previous_application_analysis.sql`)

| Query ID | Output CSV | Business Question | SQL Techniques | Source | Key Filters / Null Handling | Output Metrics | Caveats |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `A4_1_prev_app_status_summary` | `a4_1_prev_app_status_summary.csv` | Volume, requested vs granted amounts, and current default rate by prior status? | `DECIMAL(18,4)` sum, `COUNT(DISTINCT)`, distinct-applicant subquery | `fact_previous_applications`, `fact_applications` | `COALESCE` on status; preserves NULL `AMT_*` | `prev_application_rows`, `distinct_applicants`, `total_requested_amount`, `total_granted_amount`, `avg_requested_amount`, `avg_granted_amount`, `distinct_applicant_current_target_pct` | Same applicant can appear in multiple status rows |
| `A4_2_prev_app_by_contract_type` | `a4_2_prev_app_by_contract_type.csv` | Approval/refusal rates and amounts by prior product type? | Conditional aggregation, `NULLIF` | `fact_previous_applications` | 313 XNA rows labeled `'Missing / Placeholder (XNA)'` | `prev_application_rows`, `distinct_applicants`, `approved_count`, `refused_count`, `canceled_count`, `approval_rate_pct`, `refusal_rate_pct`, `avg_granted_to_requested_ratio` | Account-level grain (not unique applicants) |
| `A4_3_applicant_prev_history_vs_target` | `a4_3_applicant_prev_history_vs_target.csv` | Applicant-grain (307,511) prior outcome profile & volume vs current `TARGET`? | Pre-aggregated CTE + `LEFT JOIN`, `UNION ALL` | `fact_applications`, `fact_previous_applications` | Zero prior apps separated (`16,454`) | `analysis_axis`, `segment`, `applicant_count`, `share_pct`, `default_count`, `default_rate_pct`, `diff_from_baseline_pp` | Strictly 1 row per `SK_ID_CURR` (no row multiplication) |

---

## Analysis 5: Repayment Behavior & Delinquency (`sql/phase4/05_repayment_behavior_delinquency.sql`)

| Query ID | Output CSV | Business Question | SQL Techniques | Source | Key Filters / Null Handling | Output Metrics | Caveats |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `A5_1_installment_behavior_summary` | `a5_1_installment_behavior_summary.csv` | Obligation-level installment discipline, late-only delay, and unpaid/partial cohorts vs `TARGET`? | CTE segmentation, `CASE` | `vw_repayment_behavior` | Keeps `'No Installment History'` (`15,868`) separate; uses corrected timing metrics | `applicant_count`, `default_rate_pct`, `avg_late_rate_pct`, `mean_timing_offset_days`, `mean_days_late_when_late`, `mean_payment_to_scheduled_ratio` | Covers `94.84%` (`291,643`) of portfolio |
| `A5_2_pos_delinquency_vs_target` | `a5_2_pos_delinquency_vs_target.csv` | POS max DPD severity vs current default risk? | CTE segmentation, `CASE` | `vw_repayment_behavior` | Keeps `'No POS History'` (`18,067`) separate | `pos_dpd_band`, `applicant_count`, `default_rate_pct`, `diff_from_baseline_pp`, `avg_pos_delinquent_months_pct`, `avg_max_dpd_with_tolerance` | Covers `94.12%` (`289,444`) of portfolio |
| `A5_3_credit_card_utilization_and_dpd` | `a5_3_credit_card_utilization_and_dpd.csv` | Uncapped card utilization & DPD vs default risk? | CTE segmentation, `CASE` | `vw_repayment_behavior` | Separates `'No Credit Card History'` (`220,606`) & `'No Valid Positive Limit'` (`869`) | `cc_util_band`, `applicant_count`, `default_rate_pct`, `diff_from_baseline_pp`, `avg_cc_delinquent_months_pct`, `avg_max_cc_dpd` | Covers `28.26%` (`86,905`) of portfolio |
| `A5_4_repayment_tier_summary` | `a5_4_repayment_tier_summary.csv` | Composite `repayment_behavior_tier` risk gradient? | `GROUP BY`, baseline diff | `vw_borrower_risk_segments` | None (`307,511` total) | `repayment_behavior_tier`, `applicant_count`, `share_of_portfolio_pct`, `default_count`, `default_rate_pct`, `diff_from_baseline_pp` | Combines installment + POS tiers |

---

## Analysis 6: Bureau Exposure & Leverage (`sql/phase4/06_bureau_exposure_leverage.sql`)

| Query ID | Output CSV | Business Question | SQL Techniques | Source | Key Filters / Null Handling | Output Metrics | Caveats |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `A6_1_bureau_status_and_temporal_audit` | `a6_1_bureau_status_and_temporal_audit.csv` | Strict pre-app bureau exposure by `CREDIT_ACTIVE` + excluded count? | `FILTER (WHERE ...)`, `DECIMAL(18,4)` sum, `COUNT(DISTINCT)` | `fact_bureau_accounts` | Separates `IS_STRICT_PRE_APP_BUREAU = 1` vs `0` (`504` excluded); reports NULL debt counts | `strict_pre_app_accounts`, `excluded_temporal_accounts`, `distinct_borrowers_strict`, `strict_null_debt_accounts`, `total_credit_sum_strict`, `total_debt_nonneg_strict`, `total_overdue_strict` | `65,266` Active accounts lack `AMT_CREDIT_SUM_DEBT` |
| `A6_2_bureau_credit_type_exposure` | `a6_2_bureau_credit_type_exposure.csv` | Exposure and borrower default rate by external `CREDIT_TYPE`? | Multi-CTE distinct borrower risk + `DECIMAL(18,4)` sum | `fact_bureau_accounts`, `fact_applications` | `WHERE IS_STRICT_PRE_APP_BUREAU = 1` | `strict_accounts`, `active_accounts`, `distinct_borrowers`, `borrower_defaults`, `borrower_default_rate_pct`, `total_credit_sum`, `active_debt_nonneg` | A borrower can hold multiple credit types |
| `A6_3_active_leverage_and_multi_accounts` | `a6_3_active_leverage_and_multi_accounts.csv` | Active bureau count & active debt-to-credit band vs default? | `LEFT JOIN`, `UNION ALL`, valid denominator count | `fact_applications`, `agg_bureau_behavior`, `vw_borrower_risk_segments` | Separates incomplete active data (`14,198`), closed-only (`46,378`), and no history (`44,036`) | `applicant_count`, `share_pct`, `default_count`, `default_rate_pct`, `diff_from_baseline_pp`, `valid_active_ratio_n` | Active ratio valid for `202,899` borrowers |

---

## Analysis 7: Applicant Risk Segmentation (`sql/phase4/07_applicant_risk_segmentation.sql`)

| Query ID | Output CSV | Business Question | SQL Techniques | Source | Key Filters / Null Handling | Output Metrics | Caveats |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `A7_1_single_dimension_segment_profiles` | `a7_1_single_dimension_segment_profiles.csv` | Unified comparison across all 5 descriptive risk pillars? | Multi-axis `UNION ALL`, CTE | `vw_borrower_risk_segments`, `vw_borrower_credit_profile` | Each pillar sums to `307,511` | `dimension`, `segment`, `applicant_count`, `default_count`, `share_of_total_pct`, `default_rate_pct`, `diff_from_baseline_pp` | Descriptive rule-based cohorts, not ML scores |
| `A7_2_multi_dimensional_risk_matrix` | `a7_2_multi_dimensional_risk_matrix.csv` | 2D external score × repayment behavior matrix? | Cross-tab `GROUP BY` | `vw_borrower_risk_segments` | Preserves `Missing External Score` cells | `external_score_band`, `repayment_behavior_tier`, `applicant_count`, `share_of_total_pct`, `default_count`, `default_rate_pct`, `diff_from_baseline_pp` | Missing score + Severe delinquency cell has n=1 |

---

## Analysis 8: Advanced Analytical SQL (`sql/phase4/08_advanced_analytical_sql.sql`)

| Query ID | Output CSV | Business Question | SQL Techniques | Source | Key Filters / Null Handling | Output Metrics | Caveats |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `A8_1_occupation_ranking_and_pareto` | `a8_1_occupation_ranking_and_pareto.csv` | Occupation risk ranking and cumulative default Pareto? | CTE pipeline, `RANK()`, `DENSE_RANK()`, running `SUM() OVER (...)` | `vw_application_risk_overview` | Labels `96,391` NULLs as `'Missing / Unreported'` | `risk_rank`, `volume_rank`, `occupation_type`, `applicant_count`, `default_count`, `default_rate_pct`, `share_of_defaults_pct`, `cumulative_default_share_pct` | Includes pensioners inside `'Missing / Unreported'` |
| `A8_2_ext_score_deciles_lag_lead` | `a8_2_ext_score_deciles_lag_lead.csv` | `EXT_SOURCE_MEAN` decile step-changes and cumulative default capture? | `NTILE(10)`, `LAG()`, `LEAD()`, running `SUM() OVER (...)` | `vw_application_risk_overview` | `WHERE EXT_SOURCE_MEAN IS NOT NULL` (`307,339` rows) | `score_decile`, `applicant_count`, `min_score`, `max_score`, `default_count`, `default_rate_pct`, `rate_change_from_prev_decile_pp`, `cumulative_default_capture_pct` | Excludes 172 applicants with 0 external scores |
| `A8_3_prev_loan_trajectory_lag_lead` | `a8_3_prev_loan_trajectory_lag_lead.csv` | Prior decision transitions (`LAG` status & days) vs current `TARGET`? | `ROW_NUMBER()`, `LAG()` over `DAYS_DECISION` | `fact_previous_applications`, `fact_applications` | Requires 2+ prior apps; `HAVING COUNT(*) >= 500` | `decision_trajectory`, `applicant_count`, `share_of_returning_multi_pct`, `default_count`, `current_default_rate_pct`, `avg_days_between_last_two_apps` | Excludes 0-app and 1-app cohorts |
| `A8_4_age_cohort_contract_comparison` | `a8_4_age_cohort_contract_comparison.csv` | Age cohort medians and risk ranks within contract types? | `QUANTILE_CONT`, `RANK() OVER (PARTITION BY)` | `vw_borrower_risk_segments` | None (`307,511` total) | `contract_type`, `age_band`, `applicant_count`, `default_count`, `default_rate_pct`, `risk_rank_within_contract`, `median_income`, `median_credit`, `mean_ext_score` | Descriptive age cohorts |

---

## Step 4: Independent SQL Validation (`sql/phase4/09_independent_validations.sql`)

| Query ID | Output CSV | Business Question | SQL Techniques | Source | Validation Target |
| --- | --- | --- | --- | --- | --- |
| `V1_independent_reconciliation_checks` | `v1_independent_reconciliation_checks.csv` | Do all views and strict bureau aggregates reconcile to `307,511` applicants and `24,825` defaults? | `COUNT(DISTINCT)`, `SUM()`, `CASE` assertions | `fact_applications`, all 5 views, `fact_bureau_accounts`, `agg_bureau_behavior` | 7/7 SQL checks PASS |
