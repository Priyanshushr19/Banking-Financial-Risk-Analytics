-- ============================================================================
-- Analysis 5: Repayment Behavior & Delinquency
-- Sources: vw_repayment_behavior & vw_borrower_risk_segments (307,511 applicants)
-- Preserves Phase 2.2 obligation-level installment logic and corrected timing
-- metrics (avg_payment_timing_offset_days, avg_days_late_when_late).
-- Missing history is kept explicitly separate from clean repayment behavior.
-- ============================================================================

-- @query_id: A5_1_installment_behavior_summary
-- @output_csv: a5_1_installment_behavior_summary.csv
-- Business Question: How do installment late-payment frequency, late-only delay severity, partial underpayment, and unpaid missing obligations relate to current default risk?
WITH baseline AS (
    SELECT AVG(TARGET) * 100.0 AS base_rate_pct FROM vw_repayment_behavior
),
inst_seg AS (
    SELECT
        SK_ID_CURR,
        TARGET,
        total_installments,
        fully_paid_installments_count,
        partially_paid_installments_count,
        unpaid_or_missing_installments_count,
        late_payment_rate,
        avg_payment_timing_offset_days,
        avg_days_late_when_late,
        max_days_late_when_late,
        payment_to_scheduled_ratio,
        underpayment_rate,
        CASE
            WHEN total_installments IS NULL THEN 'No Installment History'
            WHEN unpaid_or_missing_installments_count > 0 THEN 'Has Unpaid / Missing Obligations'
            WHEN partially_paid_installments_count > 0 THEN 'Has Partially Paid Obligations'
            WHEN late_payment_rate IS NULL THEN 'No Fully-Paid Completion Date'
            WHEN late_payment_rate = 0 THEN 'Always Paid On-Time or Early (0% Late)'
            WHEN late_payment_rate < 0.10 THEN 'Low Late Rate (0-10%)'
            WHEN late_payment_rate < 0.25 THEN 'Moderate Late Rate (10-25%)'
            ELSE 'High Late Rate (25%+)'
        END AS installment_cohort
    FROM vw_repayment_behavior
)
SELECT
    installment_cohort,
    COUNT(*) AS applicant_count,
    ROUND(COUNT(*) * 100.0 / 307511, 2) AS share_of_portfolio_pct,
    SUM(TARGET) AS default_count,
    ROUND(AVG(TARGET) * 100.0, 2) AS default_rate_pct,
    ROUND(AVG(TARGET) * 100.0 - MAX(b.base_rate_pct), 2) AS diff_from_baseline_pp,
    ROUND(AVG(late_payment_rate) * 100.0, 2) AS avg_late_rate_pct,
    ROUND(AVG(avg_payment_timing_offset_days), 2) AS mean_timing_offset_days,
    ROUND(AVG(avg_days_late_when_late), 2) AS mean_days_late_when_late,
    ROUND(AVG(payment_to_scheduled_ratio), 4) AS mean_payment_to_scheduled_ratio
FROM inst_seg CROSS JOIN baseline AS b
GROUP BY installment_cohort
ORDER BY default_rate_pct DESC;

-- @query_id: A5_2_pos_delinquency_vs_target
-- @output_csv: a5_2_pos_delinquency_vs_target.csv
-- Business Question: How does historical POS/Cash maximum DPD severity segment current default risk?
WITH baseline AS (
    SELECT AVG(TARGET) * 100.0 AS base_rate_pct FROM vw_repayment_behavior
),
pos_seg AS (
    SELECT
        TARGET,
        total_pos_records,
        pos_maximum_dpd,
        pos_delinquency_rate,
        pos_maximum_dpd_def,
        CASE
            WHEN total_pos_records IS NULL THEN 'No POS History'
            WHEN pos_maximum_dpd = 0 THEN 'Zero POS Delinquency (0 DPD)'
            WHEN pos_maximum_dpd <= 15 THEN 'Mild DPD (1-15 days)'
            WHEN pos_maximum_dpd <= 30 THEN 'Moderate DPD (16-30 days)'
            WHEN pos_maximum_dpd <= 90 THEN 'Elevated DPD (31-90 days)'
            ELSE 'Severe DPD (91+ days)'
        END AS pos_dpd_band
    FROM vw_repayment_behavior
)
SELECT
    pos_dpd_band,
    COUNT(*) AS applicant_count,
    ROUND(COUNT(*) * 100.0 / 307511, 2) AS share_of_portfolio_pct,
    SUM(TARGET) AS default_count,
    ROUND(AVG(TARGET) * 100.0, 2) AS default_rate_pct,
    ROUND(AVG(TARGET) * 100.0 - MAX(b.base_rate_pct), 2) AS diff_from_baseline_pp,
    ROUND(AVG(pos_delinquency_rate) * 100.0, 2) AS avg_pos_delinquent_months_pct,
    ROUND(AVG(pos_maximum_dpd_def), 2) AS avg_max_dpd_with_tolerance
FROM pos_seg CROSS JOIN baseline AS b
GROUP BY pos_dpd_band
ORDER BY default_rate_pct DESC;

-- @query_id: A5_3_credit_card_utilization_and_dpd
-- @output_csv: a5_3_credit_card_utilization_and_dpd.csv
-- Business Question: Among credit card holders (86,905) and non-holders, how do average card utilization (uncapped) and DPD relate to default risk?
WITH baseline AS (
    SELECT AVG(TARGET) * 100.0 AS base_rate_pct FROM vw_repayment_behavior
),
cc_seg AS (
    SELECT
        TARGET,
        total_cc_months,
        cc_avg_utilization,
        cc_max_utilization,
        cc_delinquency_rate,
        max_cc_dpd,
        CASE
            WHEN total_cc_months IS NULL THEN 'No Credit Card History'
            WHEN cc_avg_utilization IS NULL THEN 'Cardholder - No Valid Positive Limit'
            WHEN cc_avg_utilization < 0 THEN 'Negative Balance / Credit (<0%)'
            WHEN cc_avg_utilization < 0.10 THEN 'Very Low Utilization (0-10%)'
            WHEN cc_avg_utilization < 0.30 THEN 'Low Utilization (10-30%)'
            WHEN cc_avg_utilization < 0.60 THEN 'Moderate Utilization (30-60%)'
            WHEN cc_avg_utilization <= 1.00 THEN 'High Utilization (60-100%)'
            ELSE 'Over-Limit Utilization (>100%)'
        END AS cc_util_band
    FROM vw_repayment_behavior
)
SELECT
    cc_util_band,
    COUNT(*) AS applicant_count,
    ROUND(COUNT(*) * 100.0 / 307511, 2) AS share_of_portfolio_pct,
    SUM(TARGET) AS default_count,
    ROUND(AVG(TARGET) * 100.0, 2) AS default_rate_pct,
    ROUND(AVG(TARGET) * 100.0 - MAX(b.base_rate_pct), 2) AS diff_from_baseline_pp,
    ROUND(AVG(cc_delinquency_rate) * 100.0, 2) AS avg_cc_delinquent_months_pct,
    ROUND(AVG(max_cc_dpd), 2) AS avg_max_cc_dpd
FROM cc_seg CROSS JOIN baseline AS b
GROUP BY cc_util_band
ORDER BY default_rate_pct DESC;

-- @query_id: A5_4_repayment_tier_summary
-- @output_csv: a5_4_repayment_tier_summary.csv
-- Business Question: How does the composite repayment_behavior_tier from vw_borrower_risk_segments separate default risk across all 307,511 applicants?
WITH baseline AS (
    SELECT AVG(TARGET) * 100.0 AS base_rate_pct FROM vw_borrower_risk_segments
)
SELECT
    repayment_behavior_tier,
    COUNT(*) AS applicant_count,
    ROUND(COUNT(*) * 100.0 / 307511, 2) AS share_of_portfolio_pct,
    SUM(TARGET) AS default_count,
    ROUND(AVG(TARGET) * 100.0, 2) AS default_rate_pct,
    ROUND(AVG(TARGET) * 100.0 - MAX(b.base_rate_pct), 2) AS diff_from_baseline_pp
FROM vw_borrower_risk_segments CROSS JOIN baseline AS b
GROUP BY repayment_behavior_tier
ORDER BY default_rate_pct DESC;
