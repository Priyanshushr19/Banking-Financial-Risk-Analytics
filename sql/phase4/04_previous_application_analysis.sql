-- ============================================================================
-- Analysis 4: Previous Loan Application Analysis
-- Sources: fact_previous_applications (1,413,701 rows) & fact_applications (307,511 rows)
-- Note: Carefully separates previous-application outcomes from current TARGET
-- and aggregates by SK_ID_CURR before joining to prevent row multiplication.
-- ============================================================================

-- @query_id: A4_1_prev_app_status_summary
-- @output_csv: a4_1_prev_app_status_summary.csv
-- Business Question: What is the volume, requested vs granted credit amount, and distinct-applicant current default rate by prior application decision status?
SELECT
    COALESCE(p.NAME_CONTRACT_STATUS, 'Missing / Unknown') AS prev_contract_status,
    COUNT(*) AS prev_application_rows,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS share_of_prev_apps_pct,
    COUNT(DISTINCT p.SK_ID_CURR) AS distinct_applicants,
    CAST(SUM(CAST(p.AMT_APPLICATION AS DECIMAL(18, 4))) AS DOUBLE) AS total_requested_amount,
    CAST(SUM(CAST(p.AMT_CREDIT AS DECIMAL(18, 4))) AS DOUBLE) AS total_granted_amount,
    ROUND(AVG(p.AMT_APPLICATION), 2) AS avg_requested_amount,
    ROUND(AVG(p.AMT_CREDIT), 2) AS avg_granted_amount,
    ROUND(AVG(p.CREDIT_TO_APPLICATION_RATIO), 4) AS avg_granted_to_requested_ratio,
    -- Compute current TARGET rate strictly at distinct-applicant grain per status to avoid weighting by multi-app volume
    (
        SELECT ROUND(AVG(a2.TARGET) * 100.0, 2)
        FROM fact_applications AS a2
        WHERE a2.SK_ID_CURR IN (
            SELECT DISTINCT p2.SK_ID_CURR
            FROM fact_previous_applications AS p2
            WHERE COALESCE(p2.NAME_CONTRACT_STATUS, 'Missing / Unknown') = COALESCE(p.NAME_CONTRACT_STATUS, 'Missing / Unknown')
        )
    ) AS distinct_applicant_current_target_pct
FROM fact_previous_applications AS p
GROUP BY p.NAME_CONTRACT_STATUS
ORDER BY prev_application_rows DESC;

-- @query_id: A4_2_prev_app_by_contract_type
-- @output_csv: a4_2_prev_app_by_contract_type.csv
-- Business Question: How do approval rates, refusal rates, and granted-to-requested ratios differ across prior Home Credit product types?
SELECT
    COALESCE(NAME_CONTRACT_TYPE, 'Missing / Placeholder (XNA)') AS prev_contract_type,
    COUNT(*) AS prev_application_rows,
    COUNT(DISTINCT SK_ID_CURR) AS distinct_applicants,
    SUM(IS_APPROVED) AS approved_count,
    SUM(IS_REFUSED) AS refused_count,
    SUM(IS_CANCELED) AS canceled_count,
    SUM(IS_UNUSED_OFFER) AS unused_offer_count,
    ROUND(SUM(IS_APPROVED) * 100.0 / NULLIF(COUNT(*), 0), 2) AS approval_rate_pct,
    ROUND(SUM(IS_REFUSED) * 100.0 / NULLIF(COUNT(*), 0), 2) AS refusal_rate_pct,
    ROUND(AVG(AMT_APPLICATION), 2) AS avg_requested_amount,
    ROUND(AVG(AMT_CREDIT), 2) AS avg_granted_amount,
    ROUND(AVG(CREDIT_TO_APPLICATION_RATIO), 4) AS avg_granted_to_requested_ratio
FROM fact_previous_applications
GROUP BY NAME_CONTRACT_TYPE
ORDER BY prev_application_rows DESC;

-- @query_id: A4_3_applicant_prev_history_vs_target
-- @output_csv: a4_3_applicant_prev_history_vs_target.csv
-- Business Question: At the unique-applicant grain (307,511), how does prior Home Credit application volume and refusal history relate to current loan TARGET?
WITH baseline AS (
    SELECT AVG(TARGET) * 100.0 AS base_rate_pct FROM fact_applications
),
prev_agg AS (
    SELECT
        SK_ID_CURR,
        COUNT(*) AS prev_cnt,
        SUM(IS_APPROVED) AS approved_cnt,
        SUM(IS_REFUSED) AS refused_cnt,
        SUM(IS_CANCELED) AS canceled_cnt
    FROM fact_previous_applications
    GROUP BY SK_ID_CURR
),
app_level AS (
    SELECT
        a.SK_ID_CURR,
        a.TARGET,
        CASE
            WHEN p.SK_ID_CURR IS NULL THEN 'No Previous Home Credit Application'
            WHEN p.refused_cnt = 0 AND p.approved_cnt > 0 THEN 'Prior Approved (Zero Refusals)'
            WHEN p.refused_cnt > 0 AND p.approved_cnt > 0 THEN 'Mixed (Prior Approved + Refused)'
            WHEN p.refused_cnt > 0 AND p.approved_cnt = 0 THEN 'Prior Refused (Zero Approvals)'
            ELSE 'Canceled / Unused Offer Only'
        END AS prior_outcome_profile,
        CASE
            WHEN p.SK_ID_CURR IS NULL THEN '0 Prior Apps'
            WHEN p.prev_cnt = 1 THEN '1 Prior App'
            WHEN p.prev_cnt <= 3 THEN '2-3 Prior Apps'
            WHEN p.prev_cnt <= 6 THEN '4-6 Prior Apps'
            ELSE '7+ Prior Apps'
        END AS prior_volume_band
    FROM fact_applications AS a
    LEFT JOIN prev_agg AS p USING (SK_ID_CURR)
)
SELECT
    'OUTCOME_PROFILE' AS analysis_axis,
    prior_outcome_profile AS segment,
    COUNT(*) AS applicant_count,
    ROUND(COUNT(*) * 100.0 / 307511, 2) AS share_pct,
    SUM(TARGET) AS default_count,
    ROUND(AVG(TARGET) * 100.0, 2) AS default_rate_pct,
    ROUND(AVG(TARGET) * 100.0 - MAX(b.base_rate_pct), 2) AS diff_from_baseline_pp
FROM app_level CROSS JOIN baseline AS b
GROUP BY prior_outcome_profile
UNION ALL
SELECT
    'VOLUME_BAND' AS analysis_axis,
    prior_volume_band AS segment,
    COUNT(*) AS applicant_count,
    ROUND(COUNT(*) * 100.0 / 307511, 2) AS share_pct,
    SUM(TARGET) AS default_count,
    ROUND(AVG(TARGET) * 100.0, 2) AS default_rate_pct,
    ROUND(AVG(TARGET) * 100.0 - MAX(b.base_rate_pct), 2) AS diff_from_baseline_pp
FROM app_level CROSS JOIN baseline AS b
GROUP BY prior_volume_band
ORDER BY analysis_axis, default_rate_pct DESC;
