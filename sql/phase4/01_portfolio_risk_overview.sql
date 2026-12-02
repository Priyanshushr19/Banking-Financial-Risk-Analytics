-- ============================================================================
-- Analysis 1: Portfolio Risk Overview
-- Source: vw_application_risk_overview (grain: 1 row per SK_ID_CURR, 307,511 rows)
-- ============================================================================

-- @query_id: A1_1_portfolio_baseline
-- @output_csv: a1_1_portfolio_baseline.csv
-- Business Question: What is the overall portfolio size, default count, baseline default rate, and total credit exposure?
SELECT
    COUNT(*) AS total_applicants,
    COUNT(DISTINCT SK_ID_CURR) AS distinct_applicants,
    SUM(TARGET) AS default_count,
    COUNT(*) - SUM(TARGET) AS non_default_count,
    ROUND(AVG(TARGET) * 100.0, 4) AS portfolio_default_rate_pct,
    CAST(SUM(CAST(AMT_CREDIT AS DECIMAL(18, 4))) AS DOUBLE) AS total_credit_requested,
    ROUND(AVG(AMT_CREDIT), 2) AS avg_credit_amount,
    ROUND(AVG(AMT_INCOME_TOTAL), 2) AS avg_income_amount
FROM vw_application_risk_overview;

-- @query_id: A1_2_default_by_contract_type
-- @output_csv: a1_2_default_by_contract_type.csv
-- Business Question: How does default risk vary between Cash loans and Revolving loans?
WITH baseline AS (
    SELECT AVG(TARGET) * 100.0 AS base_rate_pct FROM vw_application_risk_overview
)
SELECT
    COALESCE(NAME_CONTRACT_TYPE, 'Missing / Unknown') AS contract_type,
    COUNT(*) AS applicant_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS share_of_applicants_pct,
    SUM(TARGET) AS default_count,
    ROUND(AVG(TARGET) * 100.0, 2) AS default_rate_pct,
    ROUND(AVG(TARGET) * 100.0 - MAX(b.base_rate_pct), 2) AS diff_from_baseline_pp,
    ROUND(AVG(AMT_CREDIT), 2) AS avg_credit_amount
FROM vw_application_risk_overview
CROSS JOIN baseline AS b
GROUP BY NAME_CONTRACT_TYPE
ORDER BY applicant_count DESC;

-- @query_id: A1_3_default_by_gender
-- @output_csv: a1_3_default_by_gender.csv
-- Business Question: How does default rate vary by applicant gender (preserving XNA/NULL explicitly)?
WITH baseline AS (
    SELECT AVG(TARGET) * 100.0 AS base_rate_pct FROM vw_application_risk_overview
)
SELECT
    COALESCE(CODE_GENDER, 'Missing / Placeholder (XNA)') AS gender_group,
    COUNT(*) AS applicant_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 4) AS share_of_applicants_pct,
    SUM(TARGET) AS default_count,
    ROUND(AVG(TARGET) * 100.0, 2) AS default_rate_pct,
    ROUND(AVG(TARGET) * 100.0 - MAX(b.base_rate_pct), 2) AS diff_from_baseline_pp
FROM vw_application_risk_overview
CROSS JOIN baseline AS b
GROUP BY CODE_GENDER
ORDER BY applicant_count DESC;

-- @query_id: A1_4_default_by_income_type
-- @output_csv: a1_4_default_by_income_type.csv
-- Business Question: Which borrower income types show elevated or suppressed payment difficulty rates?
WITH baseline AS (
    SELECT AVG(TARGET) * 100.0 AS base_rate_pct FROM vw_application_risk_overview
)
SELECT
    COALESCE(NAME_INCOME_TYPE, 'Missing / Unknown') AS income_type,
    COUNT(*) AS applicant_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 4) AS share_of_applicants_pct,
    SUM(TARGET) AS default_count,
    ROUND(AVG(TARGET) * 100.0, 2) AS default_rate_pct,
    ROUND(AVG(TARGET) * 100.0 - MAX(b.base_rate_pct), 2) AS diff_from_baseline_pp
FROM vw_application_risk_overview
CROSS JOIN baseline AS b
GROUP BY NAME_INCOME_TYPE
ORDER BY default_rate_pct DESC, applicant_count DESC;

-- @query_id: A1_5_default_by_education
-- @output_csv: a1_5_default_by_education.csv
-- Business Question: How does default risk vary across borrower education levels?
WITH baseline AS (
    SELECT AVG(TARGET) * 100.0 AS base_rate_pct FROM vw_application_risk_overview
)
SELECT
    COALESCE(NAME_EDUCATION_TYPE, 'Missing / Unknown') AS education_level,
    COUNT(*) AS applicant_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS share_of_applicants_pct,
    SUM(TARGET) AS default_count,
    ROUND(AVG(TARGET) * 100.0, 2) AS default_rate_pct,
    ROUND(AVG(TARGET) * 100.0 - MAX(b.base_rate_pct), 2) AS diff_from_baseline_pp
FROM vw_application_risk_overview
CROSS JOIN baseline AS b
GROUP BY NAME_EDUCATION_TYPE
ORDER BY default_rate_pct DESC;

-- @query_id: A1_6_default_by_family_status
-- @output_csv: a1_6_default_by_family_status.csv
-- Business Question: How does default risk vary by family/marital status?
WITH baseline AS (
    SELECT AVG(TARGET) * 100.0 AS base_rate_pct FROM vw_application_risk_overview
)
SELECT
    COALESCE(NAME_FAMILY_STATUS, 'Missing / Unknown') AS family_status,
    COUNT(*) AS applicant_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 4) AS share_of_applicants_pct,
    SUM(TARGET) AS default_count,
    ROUND(AVG(TARGET) * 100.0, 2) AS default_rate_pct,
    ROUND(AVG(TARGET) * 100.0 - MAX(b.base_rate_pct), 2) AS diff_from_baseline_pp
FROM vw_application_risk_overview
CROSS JOIN baseline AS b
GROUP BY NAME_FAMILY_STATUS
ORDER BY default_rate_pct DESC;

-- @query_id: A1_7_default_by_organization_type
-- @output_csv: a1_7_default_by_organization_type.csv
-- Business Question: Which employer organization types exhibit the highest and lowest default rates (keeping XNA/NULL explicit)?
WITH baseline AS (
    SELECT AVG(TARGET) * 100.0 AS base_rate_pct FROM vw_application_risk_overview
)
SELECT
    COALESCE(ORGANIZATION_TYPE, 'Missing / Placeholder (XNA)') AS organization_type,
    COUNT(*) AS applicant_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS share_of_applicants_pct,
    SUM(TARGET) AS default_count,
    ROUND(AVG(TARGET) * 100.0, 2) AS default_rate_pct,
    ROUND(AVG(TARGET) * 100.0 - MAX(b.base_rate_pct), 2) AS diff_from_baseline_pp
FROM vw_application_risk_overview
CROSS JOIN baseline AS b
GROUP BY ORGANIZATION_TYPE
ORDER BY default_rate_pct DESC, applicant_count DESC;
