-- ============================================================================
-- Analysis 7: Applicant Risk Segmentation
-- Sources: vw_borrower_risk_segments & vw_borrower_credit_profile (307,511 applicants)
-- Descriptive rule-based risk cohorts (not ML predictions or credit approvals).
-- ============================================================================

-- @query_id: A7_1_single_dimension_segment_profiles
-- @output_csv: a7_1_single_dimension_segment_profiles.csv
-- Business Question: How does default risk compare across each major risk segmentation pillar (external score, affordability, bureau leverage, repayment behavior, prior applications)?
WITH baseline AS (
    SELECT AVG(TARGET) * 100.0 AS base_rate_pct FROM vw_borrower_risk_segments
),
base_data AS (
    SELECT
        s.SK_ID_CURR,
        s.TARGET,
        s.external_score_band,
        s.bureau_leverage_band,
        s.repayment_behavior_tier,
        CASE
            WHEN s.CREDIT_TO_INCOME_RATIO IS NULL THEN 'Missing / Zero Income'
            WHEN s.CREDIT_TO_INCOME_RATIO < 2.0 THEN 'Low (<2.0x)'
            WHEN s.CREDIT_TO_INCOME_RATIO < 4.0 THEN 'Moderate (2.0-4.0x)'
            WHEN s.CREDIT_TO_INCOME_RATIO < 6.0 THEN 'Elevated (4.0-6.0x)'
            ELSE 'High (6.0x+)'
        END AS affordability_tier,
        CASE
            WHEN p.has_prev_app_history = 0 THEN 'No Prior Apps'
            WHEN p.prev_refused_count > 0 AND p.prev_approved_count = 0 THEN 'Prior Refused Only'
            WHEN p.prev_refused_count > 0 THEN 'Mixed Approved & Refused'
            WHEN p.prev_approved_count > 0 THEN 'Approved Only (No Refusal)'
            ELSE 'Canceled / Unused Only'
        END AS prev_app_segment
    FROM vw_borrower_risk_segments AS s
    INNER JOIN vw_borrower_credit_profile AS p USING (SK_ID_CURR)
)
SELECT '1_EXTERNAL_SCORE' AS dimension, external_score_band AS segment,
       COUNT(*) AS applicant_count, SUM(TARGET) AS default_count,
       ROUND(COUNT(*) * 100.0 / 307511, 2) AS share_of_total_pct,
       ROUND(AVG(TARGET) * 100.0, 2) AS default_rate_pct,
       ROUND(AVG(TARGET) * 100.0 - MAX(b.base_rate_pct), 2) AS diff_from_baseline_pp
FROM base_data CROSS JOIN baseline AS b GROUP BY 2
UNION ALL
SELECT '2_AFFORDABILITY', affordability_tier,
       COUNT(*), SUM(TARGET), ROUND(COUNT(*) * 100.0 / 307511, 2),
       ROUND(AVG(TARGET) * 100.0, 2), ROUND(AVG(TARGET) * 100.0 - MAX(b.base_rate_pct), 2)
FROM base_data CROSS JOIN baseline AS b GROUP BY 2
UNION ALL
SELECT '3_BUREAU_LEVERAGE', bureau_leverage_band,
       COUNT(*), SUM(TARGET), ROUND(COUNT(*) * 100.0 / 307511, 2),
       ROUND(AVG(TARGET) * 100.0, 2), ROUND(AVG(TARGET) * 100.0 - MAX(b.base_rate_pct), 2)
FROM base_data CROSS JOIN baseline AS b GROUP BY 2
UNION ALL
SELECT '4_REPAYMENT_BEHAVIOR', repayment_behavior_tier,
       COUNT(*), SUM(TARGET), ROUND(COUNT(*) * 100.0 / 307511, 2),
       ROUND(AVG(TARGET) * 100.0, 2), ROUND(AVG(TARGET) * 100.0 - MAX(b.base_rate_pct), 2)
FROM base_data CROSS JOIN baseline AS b GROUP BY 2
UNION ALL
SELECT '5_PREVIOUS_APPLICATIONS', prev_app_segment,
       COUNT(*), SUM(TARGET), ROUND(COUNT(*) * 100.0 / 307511, 2),
       ROUND(AVG(TARGET) * 100.0, 2), ROUND(AVG(TARGET) * 100.0 - MAX(b.base_rate_pct), 2)
FROM base_data CROSS JOIN baseline AS b GROUP BY 2
ORDER BY dimension, default_rate_pct DESC;

-- @query_id: A7_2_multi_dimensional_risk_matrix
-- @output_csv: a7_2_multi_dimensional_risk_matrix.csv
-- Business Question: How do combined external credit score bands and historical repayment behavior tiers compound or mitigate default risk?
WITH baseline AS (
    SELECT AVG(TARGET) * 100.0 AS base_rate_pct FROM vw_borrower_risk_segments
)
SELECT
    s.external_score_band,
    s.repayment_behavior_tier,
    COUNT(*) AS applicant_count,
    ROUND(COUNT(*) * 100.0 / 307511, 2) AS share_of_total_pct,
    SUM(s.TARGET) AS default_count,
    ROUND(AVG(s.TARGET) * 100.0, 2) AS default_rate_pct,
    ROUND(AVG(s.TARGET) * 100.0 - MAX(b.base_rate_pct), 2) AS diff_from_baseline_pp
FROM vw_borrower_risk_segments AS s
CROSS JOIN baseline AS b
GROUP BY s.external_score_band, s.repayment_behavior_tier
ORDER BY default_rate_pct DESC, applicant_count DESC;
