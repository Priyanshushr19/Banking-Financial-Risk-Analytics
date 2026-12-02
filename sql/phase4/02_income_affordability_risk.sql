-- ============================================================================
-- Analysis 2: Income, Affordability & Loan Risk
-- Source: vw_application_risk_overview (grain: 1 row per SK_ID_CURR, 307,511 rows)
-- ============================================================================

-- @query_id: A2_1_monetary_and_ratio_distributions
-- @output_csv: a2_1_monetary_and_ratio_distributions.csv
-- Business Question: What are the exact distributions (p10, p25, median, p75, p90, p99) of income, credit, annuity, goods price, and affordability ratios?
SELECT 'AMT_INCOME_TOTAL' AS metric, COUNT(AMT_INCOME_TOTAL) AS valid_n, 307511 - COUNT(AMT_INCOME_TOTAL) AS missing_n,
       ROUND(MIN(AMT_INCOME_TOTAL), 2) AS min_val, ROUND(QUANTILE_CONT(AMT_INCOME_TOTAL, 0.10), 2) AS p10,
       ROUND(QUANTILE_CONT(AMT_INCOME_TOTAL, 0.25), 2) AS p25, ROUND(QUANTILE_CONT(AMT_INCOME_TOTAL, 0.50), 2) AS median_val,
       ROUND(QUANTILE_CONT(AMT_INCOME_TOTAL, 0.75), 2) AS p75, ROUND(QUANTILE_CONT(AMT_INCOME_TOTAL, 0.90), 2) AS p90,
       ROUND(QUANTILE_CONT(AMT_INCOME_TOTAL, 0.99), 2) AS p99, ROUND(MAX(AMT_INCOME_TOTAL), 2) AS max_val,
       ROUND(AVG(AMT_INCOME_TOTAL), 2) AS mean_val
FROM vw_application_risk_overview
UNION ALL
SELECT 'AMT_CREDIT', COUNT(AMT_CREDIT), 307511 - COUNT(AMT_CREDIT),
       ROUND(MIN(AMT_CREDIT), 2), ROUND(QUANTILE_CONT(AMT_CREDIT, 0.10), 2),
       ROUND(QUANTILE_CONT(AMT_CREDIT, 0.25), 2), ROUND(QUANTILE_CONT(AMT_CREDIT, 0.50), 2),
       ROUND(QUANTILE_CONT(AMT_CREDIT, 0.75), 2), ROUND(QUANTILE_CONT(AMT_CREDIT, 0.90), 2),
       ROUND(QUANTILE_CONT(AMT_CREDIT, 0.99), 2), ROUND(MAX(AMT_CREDIT), 2), ROUND(AVG(AMT_CREDIT), 2)
FROM vw_application_risk_overview
UNION ALL
SELECT 'AMT_ANNUITY', COUNT(AMT_ANNUITY), 307511 - COUNT(AMT_ANNUITY),
       ROUND(MIN(AMT_ANNUITY), 2), ROUND(QUANTILE_CONT(AMT_ANNUITY, 0.10), 2),
       ROUND(QUANTILE_CONT(AMT_ANNUITY, 0.25), 2), ROUND(QUANTILE_CONT(AMT_ANNUITY, 0.50), 2),
       ROUND(QUANTILE_CONT(AMT_ANNUITY, 0.75), 2), ROUND(QUANTILE_CONT(AMT_ANNUITY, 0.90), 2),
       ROUND(QUANTILE_CONT(AMT_ANNUITY, 0.99), 2), ROUND(MAX(AMT_ANNUITY), 2), ROUND(AVG(AMT_ANNUITY), 2)
FROM vw_application_risk_overview
UNION ALL
SELECT 'CREDIT_TO_INCOME_RATIO', COUNT(CREDIT_TO_INCOME_RATIO), 307511 - COUNT(CREDIT_TO_INCOME_RATIO),
       ROUND(MIN(CREDIT_TO_INCOME_RATIO), 4), ROUND(QUANTILE_CONT(CREDIT_TO_INCOME_RATIO, 0.10), 4),
       ROUND(QUANTILE_CONT(CREDIT_TO_INCOME_RATIO, 0.25), 4), ROUND(QUANTILE_CONT(CREDIT_TO_INCOME_RATIO, 0.50), 4),
       ROUND(QUANTILE_CONT(CREDIT_TO_INCOME_RATIO, 0.75), 4), ROUND(QUANTILE_CONT(CREDIT_TO_INCOME_RATIO, 0.90), 4),
       ROUND(QUANTILE_CONT(CREDIT_TO_INCOME_RATIO, 0.99), 4), ROUND(MAX(CREDIT_TO_INCOME_RATIO), 4), ROUND(AVG(CREDIT_TO_INCOME_RATIO), 4)
FROM vw_application_risk_overview
UNION ALL
SELECT 'ANNUITY_TO_INCOME_RATIO', COUNT(ANNUITY_TO_INCOME_RATIO), 307511 - COUNT(ANNUITY_TO_INCOME_RATIO),
       ROUND(MIN(ANNUITY_TO_INCOME_RATIO), 4), ROUND(QUANTILE_CONT(ANNUITY_TO_INCOME_RATIO, 0.10), 4),
       ROUND(QUANTILE_CONT(ANNUITY_TO_INCOME_RATIO, 0.25), 4), ROUND(QUANTILE_CONT(ANNUITY_TO_INCOME_RATIO, 0.50), 4),
       ROUND(QUANTILE_CONT(ANNUITY_TO_INCOME_RATIO, 0.75), 4), ROUND(QUANTILE_CONT(ANNUITY_TO_INCOME_RATIO, 0.90), 4),
       ROUND(QUANTILE_CONT(ANNUITY_TO_INCOME_RATIO, 0.99), 4), ROUND(MAX(ANNUITY_TO_INCOME_RATIO), 4), ROUND(AVG(ANNUITY_TO_INCOME_RATIO), 4)
FROM vw_application_risk_overview
UNION ALL
SELECT 'GOODS_PRICE_TO_CREDIT_RATIO', COUNT(AMT_GOODS_PRICE / NULLIF(AMT_CREDIT, 0.0)), 307511 - COUNT(AMT_GOODS_PRICE / NULLIF(AMT_CREDIT, 0.0)),
       ROUND(MIN(AMT_GOODS_PRICE / NULLIF(AMT_CREDIT, 0.0)), 4), ROUND(QUANTILE_CONT(AMT_GOODS_PRICE / NULLIF(AMT_CREDIT, 0.0), 0.10), 4),
       ROUND(QUANTILE_CONT(AMT_GOODS_PRICE / NULLIF(AMT_CREDIT, 0.0), 0.25), 4), ROUND(QUANTILE_CONT(AMT_GOODS_PRICE / NULLIF(AMT_CREDIT, 0.0), 0.50), 4),
       ROUND(QUANTILE_CONT(AMT_GOODS_PRICE / NULLIF(AMT_CREDIT, 0.0), 0.75), 4), ROUND(QUANTILE_CONT(AMT_GOODS_PRICE / NULLIF(AMT_CREDIT, 0.0), 0.90), 4),
       ROUND(QUANTILE_CONT(AMT_GOODS_PRICE / NULLIF(AMT_CREDIT, 0.0), 0.99), 4), ROUND(MAX(AMT_GOODS_PRICE / NULLIF(AMT_CREDIT, 0.0)), 4),
       ROUND(AVG(AMT_GOODS_PRICE / NULLIF(AMT_CREDIT, 0.0)), 4)
FROM vw_application_risk_overview;

-- @query_id: A2_2_risk_by_income_tier
-- @output_csv: a2_2_risk_by_income_tier.csv
-- Business Question: How do default rates and average loan exposures vary across documented income tiers?
-- Analytical segmentation rule: <100K, 100K-175K, 175K-275K, 275K+ (aligned with quartiles ~112.5K/147K/202.5K/270K p90).
WITH baseline AS (
    SELECT AVG(TARGET) * 100.0 AS base_rate_pct FROM vw_borrower_risk_segments
)
SELECT
    s.income_tier,
    COUNT(*) AS applicant_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS share_of_applicants_pct,
    SUM(s.TARGET) AS default_count,
    ROUND(AVG(s.TARGET) * 100.0, 2) AS default_rate_pct,
    ROUND(AVG(s.TARGET) * 100.0 - MAX(b.base_rate_pct), 2) AS diff_from_baseline_pp,
    ROUND(AVG(s.AMT_CREDIT), 2) AS avg_credit_amount,
    ROUND(AVG(s.CREDIT_TO_INCOME_RATIO), 2) AS avg_credit_to_income
FROM vw_borrower_risk_segments AS s
CROSS JOIN baseline AS b
GROUP BY s.income_tier
ORDER BY MIN(s.AMT_INCOME_TOTAL);

-- @query_id: A2_3_risk_by_affordability_tiers
-- @output_csv: a2_3_risk_by_affordability_tiers.csv
-- Business Question: How does default risk change across credit-to-income and annuity-to-income affordability bands?
-- Segmentation rules: analytical quantile-aligned bands (not underwriting policy thresholds).
WITH baseline AS (
    SELECT AVG(TARGET) * 100.0 AS base_rate_pct FROM vw_application_risk_overview
),
banded AS (
    SELECT
        TARGET,
        CASE
            WHEN CREDIT_TO_INCOME_RATIO IS NULL THEN 'Missing / Zero Income'
            WHEN CREDIT_TO_INCOME_RATIO < 2.0 THEN 'Low (<2.0x Income)'
            WHEN CREDIT_TO_INCOME_RATIO < 4.0 THEN 'Moderate (2.0-4.0x Income)'
            WHEN CREDIT_TO_INCOME_RATIO < 6.0 THEN 'Elevated (4.0-6.0x Income)'
            ELSE 'High (6.0x+ Income)'
        END AS cti_band,
        CASE
            WHEN ANNUITY_TO_INCOME_RATIO IS NULL THEN 'Missing Annuity / Income'
            WHEN ANNUITY_TO_INCOME_RATIO < 0.12 THEN 'Low Burden (<12%)'
            WHEN ANNUITY_TO_INCOME_RATIO < 0.20 THEN 'Moderate Burden (12-20%)'
            WHEN ANNUITY_TO_INCOME_RATIO < 0.30 THEN 'Elevated Burden (20-30%)'
            ELSE 'High Burden (30%+)'
        END AS ati_band
    FROM vw_application_risk_overview
)
SELECT
    'CREDIT_TO_INCOME' AS dimension,
    cti_band AS affordability_tier,
    COUNT(*) AS applicant_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (PARTITION BY 'CREDIT_TO_INCOME'), 2) AS share_pct,
    SUM(TARGET) AS default_count,
    ROUND(AVG(TARGET) * 100.0, 2) AS default_rate_pct,
    ROUND(AVG(TARGET) * 100.0 - MAX(b.base_rate_pct), 2) AS diff_from_baseline_pp
FROM banded CROSS JOIN baseline AS b
GROUP BY cti_band
UNION ALL
SELECT
    'ANNUITY_TO_INCOME' AS dimension,
    ati_band AS affordability_tier,
    COUNT(*) AS applicant_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (PARTITION BY 'ANNUITY_TO_INCOME'), 2) AS share_pct,
    SUM(TARGET) AS default_count,
    ROUND(AVG(TARGET) * 100.0, 2) AS default_rate_pct,
    ROUND(AVG(TARGET) * 100.0 - MAX(b.base_rate_pct), 2) AS diff_from_baseline_pp
FROM banded CROSS JOIN baseline AS b
GROUP BY ati_band
ORDER BY dimension, default_rate_pct DESC;

-- @query_id: A2_4_risk_by_goods_to_credit_band
-- @output_csv: a2_4_risk_by_goods_to_credit_band.csv
-- Business Question: When borrowed credit exceeds goods price (goods-to-credit < 1.0, e.g., financed fees/insurance), does default risk differ?
WITH baseline AS (
    SELECT AVG(TARGET) * 100.0 AS base_rate_pct FROM vw_application_risk_overview
),
gtc AS (
    SELECT
        TARGET,
        AMT_GOODS_PRICE / NULLIF(AMT_CREDIT, 0.0) AS goods_to_credit_ratio
    FROM vw_application_risk_overview
)
SELECT
    CASE
        WHEN goods_to_credit_ratio IS NULL THEN 'Missing Goods Price'
        WHEN goods_to_credit_ratio < 0.85 THEN 'Credit >> Goods (<0.85)'
        WHEN goods_to_credit_ratio < 0.9999 THEN 'Credit > Goods (0.85-1.00)'
        WHEN goods_to_credit_ratio <= 1.0001 THEN 'Exact Parity (~1.00)'
        ELSE 'Down Payment / Goods > Credit (>1.00)'
    END AS goods_to_credit_band,
    COUNT(*) AS applicant_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS share_pct,
    SUM(TARGET) AS default_count,
    ROUND(AVG(TARGET) * 100.0, 2) AS default_rate_pct,
    ROUND(AVG(TARGET) * 100.0 - MAX(b.base_rate_pct), 2) AS diff_from_baseline_pp
FROM gtc CROSS JOIN baseline AS b
GROUP BY 1
ORDER BY default_rate_pct DESC;

-- @query_id: A2_5_high_loan_exposure_segments
-- @output_csv: a2_5_high_loan_exposure_segments.csv
-- Business Question: Which combinations of income tier and credit-to-income exposure concentrate the largest loan volume and risk?
WITH baseline AS (
    SELECT AVG(TARGET) * 100.0 AS base_rate_pct FROM vw_borrower_risk_segments
)
SELECT
    s.income_tier,
    CASE
        WHEN s.CREDIT_TO_INCOME_RATIO IS NULL THEN 'Missing'
        WHEN s.CREDIT_TO_INCOME_RATIO < 2.0 THEN 'Low (<2.0x)'
        WHEN s.CREDIT_TO_INCOME_RATIO < 4.0 THEN 'Moderate (2.0-4.0x)'
        WHEN s.CREDIT_TO_INCOME_RATIO < 6.0 THEN 'Elevated (4.0-6.0x)'
        ELSE 'High (6.0x+)'
    END AS cti_band,
    COUNT(*) AS applicant_count,
    SUM(s.TARGET) AS default_count,
    ROUND(AVG(s.TARGET) * 100.0, 2) AS default_rate_pct,
    ROUND(AVG(s.TARGET) * 100.0 - MAX(b.base_rate_pct), 2) AS diff_from_baseline_pp,
    CAST(SUM(CAST(s.AMT_CREDIT AS DECIMAL(18, 4))) AS DOUBLE) AS total_credit_exposure
FROM vw_borrower_risk_segments AS s
CROSS JOIN baseline AS b
GROUP BY 1, 2
ORDER BY default_rate_pct DESC, applicant_count DESC;
