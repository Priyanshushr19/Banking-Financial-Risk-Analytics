-- ============================================================================
-- Analysis 3: External Credit Score Analysis
-- Source: vw_application_risk_overview (307,511 applicants)
-- Note: EXT_SOURCE_1/2/3 are normalized vendor credit scores in [0,1];
-- they are treated strictly as empirical score ranks, NOT calibrated PDs.
-- ============================================================================

-- @query_id: A3_1_ext_source_distributions_and_missing
-- @output_csv: a3_1_ext_source_distributions_and_missing.csv
-- Business Question: What is the availability, missingness, and distribution of EXT_SOURCE_1, EXT_SOURCE_2, EXT_SOURCE_3, and EXT_SOURCE_MEAN?
SELECT
    'EXT_SOURCE_1' AS score_name,
    COUNT(EXT_SOURCE_1) AS available_count,
    307511 - COUNT(EXT_SOURCE_1) AS missing_count,
    ROUND((307511 - COUNT(EXT_SOURCE_1)) * 100.0 / 307511, 2) AS missing_pct,
    ROUND(MIN(EXT_SOURCE_1), 4) AS min_val,
    ROUND(QUANTILE_CONT(EXT_SOURCE_1, 0.25), 4) AS p25,
    ROUND(QUANTILE_CONT(EXT_SOURCE_1, 0.50), 4) AS median_val,
    ROUND(QUANTILE_CONT(EXT_SOURCE_1, 0.75), 4) AS p75,
    ROUND(MAX(EXT_SOURCE_1), 4) AS max_val,
    ROUND(AVG(EXT_SOURCE_1), 4) AS mean_val
FROM vw_application_risk_overview
UNION ALL
SELECT 'EXT_SOURCE_2', COUNT(EXT_SOURCE_2), 307511 - COUNT(EXT_SOURCE_2),
       ROUND((307511 - COUNT(EXT_SOURCE_2)) * 100.0 / 307511, 2),
       ROUND(MIN(EXT_SOURCE_2), 4), ROUND(QUANTILE_CONT(EXT_SOURCE_2, 0.25), 4),
       ROUND(QUANTILE_CONT(EXT_SOURCE_2, 0.50), 4), ROUND(QUANTILE_CONT(EXT_SOURCE_2, 0.75), 4),
       ROUND(MAX(EXT_SOURCE_2), 4), ROUND(AVG(EXT_SOURCE_2), 4)
FROM vw_application_risk_overview
UNION ALL
SELECT 'EXT_SOURCE_3', COUNT(EXT_SOURCE_3), 307511 - COUNT(EXT_SOURCE_3),
       ROUND((307511 - COUNT(EXT_SOURCE_3)) * 100.0 / 307511, 2),
       ROUND(MIN(EXT_SOURCE_3), 4), ROUND(QUANTILE_CONT(EXT_SOURCE_3, 0.25), 4),
       ROUND(QUANTILE_CONT(EXT_SOURCE_3, 0.50), 4), ROUND(QUANTILE_CONT(EXT_SOURCE_3, 0.75), 4),
       ROUND(MAX(EXT_SOURCE_3), 4), ROUND(AVG(EXT_SOURCE_3), 4)
FROM vw_application_risk_overview
UNION ALL
SELECT 'EXT_SOURCE_MEAN', COUNT(EXT_SOURCE_MEAN), 307511 - COUNT(EXT_SOURCE_MEAN),
       ROUND((307511 - COUNT(EXT_SOURCE_MEAN)) * 100.0 / 307511, 2),
       ROUND(MIN(EXT_SOURCE_MEAN), 4), ROUND(QUANTILE_CONT(EXT_SOURCE_MEAN, 0.25), 4),
       ROUND(QUANTILE_CONT(EXT_SOURCE_MEAN, 0.50), 4), ROUND(QUANTILE_CONT(EXT_SOURCE_MEAN, 0.75), 4),
       ROUND(MAX(EXT_SOURCE_MEAN), 4), ROUND(AVG(EXT_SOURCE_MEAN), 4)
FROM vw_application_risk_overview;

-- @query_id: A3_2_risk_by_ext_score_bands
-- @output_csv: a3_2_risk_by_ext_score_bands.csv
-- Business Question: How steeply does default rate fall across uniform 0.20 score bands for each external source?
-- Banding rule: Equal-width 0.20 bins across [0, 1] normalized score range plus explicit Missing bin.
WITH unpivoted AS (
    SELECT 'EXT_SOURCE_1' AS source_col, EXT_SOURCE_1 AS val, TARGET FROM vw_application_risk_overview
    UNION ALL
    SELECT 'EXT_SOURCE_2' AS source_col, EXT_SOURCE_2 AS val, TARGET FROM vw_application_risk_overview
    UNION ALL
    SELECT 'EXT_SOURCE_3' AS source_col, EXT_SOURCE_3 AS val, TARGET FROM vw_application_risk_overview
)
SELECT
    source_col,
    CASE
        WHEN val IS NULL THEN 'Missing'
        WHEN val < 0.20 THEN '0.00 - 0.20'
        WHEN val < 0.40 THEN '0.20 - 0.40'
        WHEN val < 0.60 THEN '0.40 - 0.60'
        WHEN val < 0.80 THEN '0.60 - 0.80'
        ELSE '0.80 - 1.00'
    END AS score_band,
    COUNT(*) AS applicant_count,
    ROUND(COUNT(*) * 100.0 / 307511, 2) AS share_of_portfolio_pct,
    SUM(TARGET) AS default_count,
    ROUND(AVG(TARGET) * 100.0, 2) AS default_rate_pct
FROM unpivoted
GROUP BY source_col, score_band
ORDER BY source_col, score_band;

-- @query_id: A3_3_ext_score_combination_availability
-- @output_csv: a3_3_ext_score_combination_availability.csv
-- Business Question: Do applicants with fewer or specific combinations of missing external scores have systematically different default rates?
WITH baseline AS (
    SELECT AVG(TARGET) * 100.0 AS base_rate_pct FROM vw_application_risk_overview
)
SELECT
    EXT_SOURCE_COUNT AS available_score_count,
    CASE WHEN EXT_SOURCE_1 IS NOT NULL THEN '1' ELSE '-' END || ' | ' ||
    CASE WHEN EXT_SOURCE_2 IS NOT NULL THEN '2' ELSE '-' END || ' | ' ||
    CASE WHEN EXT_SOURCE_3 IS NOT NULL THEN '3' ELSE '-' END AS score_availability_pattern,
    COUNT(*) AS applicant_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS share_pct,
    SUM(TARGET) AS default_count,
    ROUND(AVG(TARGET) * 100.0, 2) AS default_rate_pct,
    ROUND(AVG(TARGET) * 100.0 - MAX(b.base_rate_pct), 2) AS diff_from_baseline_pp,
    ROUND(AVG(EXT_SOURCE_MEAN), 4) AS avg_available_score
FROM vw_application_risk_overview
CROSS JOIN baseline AS b
GROUP BY 1, 2
ORDER BY applicant_count DESC;
