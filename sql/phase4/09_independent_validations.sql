-- ============================================================================
-- Step 4: Independent SQL Validations
-- Reconciles applicant totals, TARGET totals, segment completeness, join
-- uniqueness, and physical-table vs view parity.
-- ============================================================================

-- @query_id: V1_independent_reconciliation_checks
-- @output_csv: v1_independent_reconciliation_checks.csv
-- Business Question: Do all views, segmentations, and cross-table joins reconcile exactly to 307,511 applicants and 24,825 defaults?
SELECT 'fact_applications_total' AS check_name,
       COUNT(*) AS row_count, COUNT(DISTINCT SK_ID_CURR) AS distinct_curr,
       SUM(TARGET) AS total_defaults,
       CASE WHEN COUNT(*) = 307511 AND COUNT(DISTINCT SK_ID_CURR) = 307511 AND SUM(TARGET) = 24825 THEN 'PASS' ELSE 'FAIL' END AS status
FROM fact_applications
UNION ALL
SELECT 'vw_application_risk_overview',
       COUNT(*), COUNT(DISTINCT SK_ID_CURR), SUM(TARGET),
       CASE WHEN COUNT(*) = 307511 AND COUNT(DISTINCT SK_ID_CURR) = 307511 AND SUM(TARGET) = 24825 THEN 'PASS' ELSE 'FAIL' END
FROM vw_application_risk_overview
UNION ALL
SELECT 'vw_borrower_credit_profile',
       COUNT(*), COUNT(DISTINCT SK_ID_CURR), SUM(TARGET),
       CASE WHEN COUNT(*) = 307511 AND COUNT(DISTINCT SK_ID_CURR) = 307511 AND SUM(TARGET) = 24825 THEN 'PASS' ELSE 'FAIL' END
FROM vw_borrower_credit_profile
UNION ALL
SELECT 'vw_repayment_behavior',
       COUNT(*), COUNT(DISTINCT SK_ID_CURR), SUM(TARGET),
       CASE WHEN COUNT(*) = 307511 AND COUNT(DISTINCT SK_ID_CURR) = 307511 AND SUM(TARGET) = 24825 THEN 'PASS' ELSE 'FAIL' END
FROM vw_repayment_behavior
UNION ALL
SELECT 'vw_credit_exposure',
       COUNT(*), COUNT(DISTINCT SK_ID_CURR), SUM(TARGET),
       CASE WHEN COUNT(*) = 307511 AND COUNT(DISTINCT SK_ID_CURR) = 307511 AND SUM(TARGET) = 24825 THEN 'PASS' ELSE 'FAIL' END
FROM vw_credit_exposure
UNION ALL
SELECT 'vw_borrower_risk_segments',
       COUNT(*), COUNT(DISTINCT SK_ID_CURR), SUM(TARGET),
       CASE WHEN COUNT(*) = 307511 AND COUNT(DISTINCT SK_ID_CURR) = 307511 AND SUM(TARGET) = 24825 THEN 'PASS' ELSE 'FAIL' END
FROM vw_borrower_risk_segments
UNION ALL
SELECT 'strict_pre_app_bureau_sum_matches_agg_table',
       (SELECT COUNT(*) FROM fact_bureau_accounts WHERE IS_STRICT_PRE_APP_BUREAU = 1),
       (SELECT COUNT(DISTINCT SK_ID_CURR) FROM fact_bureau_accounts WHERE IS_STRICT_PRE_APP_BUREAU = 1),
       (SELECT CAST(SUM(bureau_total_credits) AS BIGINT) FROM agg_bureau_behavior),
       CASE WHEN (SELECT COUNT(*) FROM fact_bureau_accounts WHERE IS_STRICT_PRE_APP_BUREAU = 1) = (SELECT CAST(SUM(bureau_total_credits) AS BIGINT) FROM agg_bureau_behavior)
             AND (SELECT COUNT(DISTINCT SK_ID_CURR) FROM fact_bureau_accounts WHERE IS_STRICT_PRE_APP_BUREAU = 1) = (SELECT COUNT(*) FROM agg_bureau_behavior)
            THEN 'PASS' ELSE 'FAIL' END;
