# Phase 4 SQL Execution & Validation Summary

- **Database:** `data/database/credit_risk.duckdb` (read-only)
- **Total Execution Runtime:** 5.41 seconds
- **Queries Executed:** 32 (Success: 32, Failed: 0)
- **Independent Validation Checks:** 22 (PASS: 22, FAIL: 0)

## 1. Query Execution Log

| Query ID | SQL File | Output CSV | Rows | Cols | Time (ms) | Status |
| --- | --- | --- | ---: | ---: | ---: | --- |
| `A1_1_portfolio_baseline` | `01_portfolio_risk_overview.sql` | `a1_1_portfolio_baseline.csv` | 1 | 8 | 94.57 | **SUCCESS** |
| `A1_2_default_by_contract_type` | `01_portfolio_risk_overview.sql` | `a1_2_default_by_contract_type.csv` | 2 | 7 | 55.90 | **SUCCESS** |
| `A1_3_default_by_gender` | `01_portfolio_risk_overview.sql` | `a1_3_default_by_gender.csv` | 3 | 6 | 21.54 | **SUCCESS** |
| `A1_4_default_by_income_type` | `01_portfolio_risk_overview.sql` | `a1_4_default_by_income_type.csv` | 8 | 6 | 19.81 | **SUCCESS** |
| `A1_5_default_by_education` | `01_portfolio_risk_overview.sql` | `a1_5_default_by_education.csv` | 5 | 6 | 30.25 | **SUCCESS** |
| `A1_6_default_by_family_status` | `01_portfolio_risk_overview.sql` | `a1_6_default_by_family_status.csv` | 6 | 6 | 22.87 | **SUCCESS** |
| `A1_7_default_by_organization_type` | `01_portfolio_risk_overview.sql` | `a1_7_default_by_organization_type.csv` | 58 | 6 | 31.33 | **SUCCESS** |
| `A2_1_monetary_and_ratio_distributions` | `02_income_affordability_risk.sql` | `a2_1_monetary_and_ratio_distributions.csv` | 6 | 12 | 678.43 | **SUCCESS** |
| `A2_2_risk_by_income_tier` | `02_income_affordability_risk.sql` | `a2_2_risk_by_income_tier.csv` | 4 | 8 | 251.30 | **SUCCESS** |
| `A2_3_risk_by_affordability_tiers` | `02_income_affordability_risk.sql` | `a2_3_risk_by_affordability_tiers.csv` | 9 | 7 | 79.53 | **SUCCESS** |
| `A2_4_risk_by_goods_to_credit_band` | `02_income_affordability_risk.sql` | `a2_4_risk_by_goods_to_credit_band.csv` | 5 | 6 | 30.07 | **SUCCESS** |
| `A2_5_high_loan_exposure_segments` | `02_income_affordability_risk.sql` | `a2_5_high_loan_exposure_segments.csv` | 16 | 7 | 152.42 | **SUCCESS** |
| `A3_1_ext_source_distributions_and_missing` | `03_external_credit_scores.sql` | `a3_1_ext_source_distributions_and_missing.csv` | 4 | 10 | 161.04 | **SUCCESS** |
| `A3_2_risk_by_ext_score_bands` | `03_external_credit_scores.sql` | `a3_2_risk_by_ext_score_bands.csv` | 18 | 6 | 28.90 | **SUCCESS** |
| `A3_3_ext_score_combination_availability` | `03_external_credit_scores.sql` | `a3_3_ext_score_combination_availability.csv` | 8 | 8 | 33.01 | **SUCCESS** |
| `A4_1_prev_app_status_summary` | `04_previous_application_analysis.sql` | `a4_1_prev_app_status_summary.csv` | 4 | 10 | 452.73 | **SUCCESS** |
| `A4_2_prev_app_by_contract_type` | `04_previous_application_analysis.sql` | `a4_2_prev_app_by_contract_type.csv` | 4 | 12 | 84.44 | **SUCCESS** |
| `A4_3_applicant_prev_history_vs_target` | `04_previous_application_analysis.sql` | `a4_3_applicant_prev_history_vs_target.csv` | 10 | 7 | 130.07 | **SUCCESS** |
| `A5_1_installment_behavior_summary` | `05_repayment_behavior_delinquency.sql` | `a5_1_installment_behavior_summary.csv` | 7 | 10 | 116.54 | **SUCCESS** |
| `A5_2_pos_delinquency_vs_target` | `05_repayment_behavior_delinquency.sql` | `a5_2_pos_delinquency_vs_target.csv` | 6 | 8 | 106.84 | **SUCCESS** |
| `A5_3_credit_card_utilization_and_dpd` | `05_repayment_behavior_delinquency.sql` | `a5_3_credit_card_utilization_and_dpd.csv` | 8 | 8 | 100.48 | **SUCCESS** |
| `A5_4_repayment_tier_summary` | `05_repayment_behavior_delinquency.sql` | `a5_4_repayment_tier_summary.csv` | 5 | 6 | 122.14 | **SUCCESS** |
| `A6_1_bureau_status_and_temporal_audit` | `06_bureau_exposure_leverage.sql` | `a6_1_bureau_status_and_temporal_audit.csv` | 4 | 10 | 173.45 | **SUCCESS** |
| `A6_2_bureau_credit_type_exposure` | `06_bureau_exposure_leverage.sql` | `a6_2_bureau_credit_type_exposure.csv` | 15 | 9 | 194.48 | **SUCCESS** |
| `A6_3_active_leverage_and_multi_accounts` | `06_bureau_exposure_leverage.sql` | `a6_3_active_leverage_and_multi_accounts.csv` | 13 | 8 | 306.51 | **SUCCESS** |
| `A7_1_single_dimension_segment_profiles` | `07_applicant_risk_segmentation.sql` | `a7_1_single_dimension_segment_profiles.csv` | 26 | 7 | 297.11 | **SUCCESS** |
| `A7_2_multi_dimensional_risk_matrix` | `07_applicant_risk_segmentation.sql` | `a7_2_multi_dimensional_risk_matrix.csv` | 25 | 7 | 118.10 | **SUCCESS** |
| `A8_1_occupation_ranking_and_pareto` | `08_advanced_analytical_sql.sql` | `a8_1_occupation_ranking_and_pareto.csv` | 19 | 8 | 31.84 | **SUCCESS** |
| `A8_2_ext_score_deciles_lag_lead` | `08_advanced_analytical_sql.sql` | `a8_2_ext_score_deciles_lag_lead.csv` | 10 | 9 | 66.53 | **SUCCESS** |
| `A8_3_prev_loan_trajectory_lag_lead` | `08_advanced_analytical_sql.sql` | `a8_3_prev_loan_trajectory_lag_lead.csv` | 14 | 6 | 645.02 | **SUCCESS** |
| `A8_4_age_cohort_contract_comparison` | `08_advanced_analytical_sql.sql` | `a8_4_age_cohort_contract_comparison.csv` | 10 | 9 | 66.92 | **SUCCESS** |
| `V1_independent_reconciliation_checks` | `09_independent_validations.sql` | `v1_independent_reconciliation_checks.csv` | 7 | 5 | 257.29 | **SUCCESS** |

## 2. Independent Validation Results

| Validation Check | Status | Details |
| --- | --- | --- |
| Portfolio baseline exact reconciliation | **PASS** | applicants=307,511, defaults=24,825, rate=8.0729% |
| Full-cohort partition sum: A1_2_default_by_contract_type | **PASS** | sum_applicants=307,511, sum_defaults=24,825 |
| Full-cohort partition sum: A1_3_default_by_gender | **PASS** | sum_applicants=307,511, sum_defaults=24,825 |
| Full-cohort partition sum: A1_4_default_by_income_type | **PASS** | sum_applicants=307,511, sum_defaults=24,825 |
| Full-cohort partition sum: A1_5_default_by_education | **PASS** | sum_applicants=307,511, sum_defaults=24,825 |
| Full-cohort partition sum: A1_6_default_by_family_status | **PASS** | sum_applicants=307,511, sum_defaults=24,825 |
| Full-cohort partition sum: A1_7_default_by_organization_type | **PASS** | sum_applicants=307,511, sum_defaults=24,825 |
| Full-cohort partition sum: A2_2_risk_by_income_tier | **PASS** | sum_applicants=307,511, sum_defaults=24,825 |
| Full-cohort partition sum: A2_4_risk_by_goods_to_credit_band | **PASS** | sum_applicants=307,511, sum_defaults=24,825 |
| Full-cohort partition sum: A3_3_ext_score_combination_availability | **PASS** | sum_applicants=307,511, sum_defaults=24,825 |
| Full-cohort partition sum: A5_1_installment_behavior_summary | **PASS** | sum_applicants=307,511, sum_defaults=24,825 |
| Full-cohort partition sum: A5_2_pos_delinquency_vs_target | **PASS** | sum_applicants=307,511, sum_defaults=24,825 |
| Full-cohort partition sum: A5_3_credit_card_utilization_and_dpd | **PASS** | sum_applicants=307,511, sum_defaults=24,825 |
| Full-cohort partition sum: A5_4_repayment_tier_summary | **PASS** | sum_applicants=307,511, sum_defaults=24,825 |
| Full-cohort partition sum: A7_2_multi_dimensional_risk_matrix | **PASS** | sum_applicants=307,511, sum_defaults=24,825 |
| Multi-axis partition sums: A2_3_risk_by_affordability_tiers | **PASS** | axes=2, mismatches=[] |
| Multi-axis partition sums: A4_3_applicant_prev_history_vs_target | **PASS** | axes=2, mismatches=[] |
| Multi-axis partition sums: A6_3_active_leverage_and_multi_accounts | **PASS** | axes=2, mismatches=[] |
| Multi-axis partition sums: A7_1_single_dimension_segment_profiles | **PASS** | axes=5, mismatches=[] |
| EXT_SOURCE 1/2/3 band totals = 307,511 each | **PASS** | {'EXT_SOURCE_1': {'applicant_count': 307511, 'default_count': 24825.0}, 'EXT_SOURCE_2': {'applicant_count': 307511, 'default_count': 24825.0}, 'EXT_SOURCE_3': {'applicant_count': 307511, 'default_count': 24825.0}} |
| V1 view & bureau strictness SQL checks | **PASS** | 7/7 PASS |
| Cross-check strict bureau accounts (fact vs agg) | **PASS** | strict=1,464,821, agg_sum=1,464,821, excluded_temporal=504 |

## 3. Analytical Limitations

- Observational relationships in historical lending data show correlation, not causation (e.g., approved applicants underwent historical underwriting selection).
- Credit card behavioral history covers `28.26%` (`86,905`) of applicants; active bureau leverage covers `65.98%` (`202,899`) with valid non-null debt and positive credit sums.
- `EXT_SOURCE_1/2/3` are normalized external scores with undocumented vendor methodology (missingness: `56.38%`, `0.21%`, `19.83%`).
- `TARGET` measures early payment difficulty on a sampled Home Credit portfolio and is not generalizable to other banking markets or geographies.
