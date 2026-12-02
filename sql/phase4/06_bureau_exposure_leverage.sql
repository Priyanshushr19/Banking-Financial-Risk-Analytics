-- ============================================================================
-- Analysis 6: Bureau Exposure & Leverage
-- Sources: fact_bureau_accounts (filtered IS_STRICT_PRE_APP_BUREAU = 1) &
--          agg_bureau_behavior / vw_borrower_risk_segments
-- Strict rule: Never assume unknown debt is zero; report valid denominators.
-- ============================================================================

-- @query_id: A6_1_bureau_status_and_temporal_audit
-- @output_csv: a6_1_bureau_status_and_temporal_audit.csv
-- Business Question: What is the strict pre-application bureau credit exposure by account status (Active, Closed, Sold, Bad debt), and how many records are excluded for temporal safety?
SELECT
    CREDIT_ACTIVE AS credit_status,
    COUNT(*) FILTER (WHERE IS_STRICT_PRE_APP_BUREAU = 1) AS strict_pre_app_accounts,
    COUNT(*) FILTER (WHERE IS_STRICT_PRE_APP_BUREAU = 0) AS excluded_temporal_accounts,
    COUNT(DISTINCT SK_ID_CURR) FILTER (WHERE IS_STRICT_PRE_APP_BUREAU = 1) AS distinct_borrowers_strict,
    COUNT(*) FILTER (WHERE IS_STRICT_PRE_APP_BUREAU = 1 AND AMT_CREDIT_SUM_DEBT IS NULL) AS strict_null_debt_accounts,
    COUNT(*) FILTER (WHERE IS_STRICT_PRE_APP_BUREAU = 1 AND (AMT_CREDIT_SUM IS NULL OR AMT_CREDIT_SUM <= 0)) AS strict_invalid_sum_accounts,
    CAST(SUM(CAST(CASE WHEN IS_STRICT_PRE_APP_BUREAU = 1 THEN AMT_CREDIT_SUM ELSE NULL END AS DECIMAL(18, 4))) AS DOUBLE) AS total_credit_sum_strict,
    CAST(SUM(CAST(CASE WHEN IS_STRICT_PRE_APP_BUREAU = 1 THEN AMT_CREDIT_SUM_DEBT_NONNEG ELSE NULL END AS DECIMAL(18, 4))) AS DOUBLE) AS total_debt_nonneg_strict,
    CAST(SUM(CAST(CASE WHEN IS_STRICT_PRE_APP_BUREAU = 1 THEN AMT_CREDIT_SUM_OVERDUE ELSE NULL END AS DECIMAL(18, 4))) AS DOUBLE) AS total_overdue_strict,
    CAST(SUM(CAST(CASE WHEN IS_STRICT_PRE_APP_BUREAU = 1 THEN AMT_CREDIT_SUM_LIMIT ELSE NULL END AS DECIMAL(18, 4))) AS DOUBLE) AS total_limit_strict
FROM fact_bureau_accounts
GROUP BY CREDIT_ACTIVE
ORDER BY strict_pre_app_accounts DESC;

-- @query_id: A6_2_bureau_credit_type_exposure
-- @output_csv: a6_2_bureau_credit_type_exposure.csv
-- Business Question: Which external bureau credit types carry the largest exposures and highest borrower default rates?
WITH borrower_types AS (
    SELECT DISTINCT
        b.SK_ID_CURR,
        COALESCE(b.CREDIT_TYPE, 'Missing') AS credit_type,
        a.TARGET
    FROM fact_bureau_accounts AS b
    INNER JOIN fact_applications AS a USING (SK_ID_CURR)
    WHERE b.IS_STRICT_PRE_APP_BUREAU = 1
),
type_borrower_risk AS (
    SELECT
        credit_type,
        COUNT(*) AS distinct_borrowers,
        SUM(TARGET) AS borrower_defaults,
        ROUND(AVG(TARGET) * 100.0, 2) AS borrower_default_rate_pct
    FROM borrower_types
    GROUP BY credit_type
),
type_exposure AS (
    SELECT
        COALESCE(CREDIT_TYPE, 'Missing') AS credit_type,
        COUNT(*) AS strict_accounts,
        SUM(IS_ACTIVE_CREDIT) AS active_accounts,
        CAST(SUM(CAST(AMT_CREDIT_SUM AS DECIMAL(18, 4))) AS DOUBLE) AS total_credit_sum,
        CAST(SUM(CAST(CASE WHEN IS_ACTIVE_CREDIT = 1 THEN AMT_CREDIT_SUM_DEBT_NONNEG ELSE NULL END AS DECIMAL(18, 4))) AS DOUBLE) AS active_debt_nonneg,
        CAST(SUM(CAST(AMT_CREDIT_SUM_OVERDUE AS DECIMAL(18, 4))) AS DOUBLE) AS total_overdue_amt
    FROM fact_bureau_accounts
    WHERE IS_STRICT_PRE_APP_BUREAU = 1
    GROUP BY 1
)
SELECT
    e.credit_type,
    e.strict_accounts,
    e.active_accounts,
    r.distinct_borrowers,
    r.borrower_defaults,
    r.borrower_default_rate_pct,
    e.total_credit_sum,
    e.active_debt_nonneg,
    e.total_overdue_amt
FROM type_exposure AS e
INNER JOIN type_borrower_risk AS r USING (credit_type)
ORDER BY e.strict_accounts DESC;

-- @query_id: A6_3_active_leverage_and_multi_accounts
-- @output_csv: a6_3_active_leverage_and_multi_accounts.csv
-- Business Question: Across all 307,511 applicants, how do active bureau account count and active debt-to-credit leverage relate to default risk?
WITH baseline AS (
    SELECT AVG(TARGET) * 100.0 AS base_rate_pct FROM fact_applications
),
joined AS (
    SELECT
        a.SK_ID_CURR,
        a.TARGET,
        b.bureau_active_credits,
        b.bureau_active_debt_to_credit_ratio,
        b.bureau_active_incomplete_debt_count,
        CASE
            WHEN b.SK_ID_CURR IS NULL THEN 'No Pre-App Bureau History'
            WHEN b.bureau_active_credits = 0 THEN '0 Active Credits (Closed/Other Only)'
            WHEN b.bureau_active_credits = 1 THEN '1 Active Credit'
            WHEN b.bureau_active_credits <= 3 THEN '2-3 Active Credits'
            WHEN b.bureau_active_credits <= 5 THEN '4-5 Active Credits'
            ELSE '6+ Active Credits'
        END AS active_accounts_band,
        s.bureau_leverage_band
    FROM fact_applications AS a
    LEFT JOIN agg_bureau_behavior AS b USING (SK_ID_CURR)
    INNER JOIN vw_borrower_risk_segments AS s USING (SK_ID_CURR)
)
SELECT
    'ACTIVE_ACCOUNT_COUNT' AS analysis_axis,
    active_accounts_band AS segment,
    COUNT(*) AS applicant_count,
    ROUND(COUNT(*) * 100.0 / 307511, 2) AS share_pct,
    SUM(TARGET) AS default_count,
    ROUND(AVG(TARGET) * 100.0, 2) AS default_rate_pct,
    ROUND(AVG(TARGET) * 100.0 - MAX(b.base_rate_pct), 2) AS diff_from_baseline_pp,
    COUNT(bureau_active_debt_to_credit_ratio) AS valid_active_ratio_n
FROM joined CROSS JOIN baseline AS b
GROUP BY active_accounts_band
UNION ALL
SELECT
    'ACTIVE_LEVERAGE_BAND' AS analysis_axis,
    bureau_leverage_band AS segment,
    COUNT(*) AS applicant_count,
    ROUND(COUNT(*) * 100.0 / 307511, 2) AS share_pct,
    SUM(TARGET) AS default_count,
    ROUND(AVG(TARGET) * 100.0, 2) AS default_rate_pct,
    ROUND(AVG(TARGET) * 100.0 - MAX(b.base_rate_pct), 2) AS diff_from_baseline_pp,
    COUNT(bureau_active_debt_to_credit_ratio) AS valid_active_ratio_n
FROM joined CROSS JOIN baseline AS b
GROUP BY bureau_leverage_band
ORDER BY analysis_axis, default_rate_pct DESC;
