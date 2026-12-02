-- ============================================================================
-- Analysis 8: Advanced Analytical SQL
-- Demonstrates practical business applications of CTE pipelines, window
-- ranking, LAG/LEAD transitions, running Pareto totals, NTILE deciles, and
-- cohort percentiles.
-- ============================================================================

-- @query_id: A8_1_occupation_ranking_and_pareto
-- @output_csv: a8_1_occupation_ranking_and_pareto.csv
-- Business Question: Which borrower occupations rank highest in default rate and what cumulative share of total defaults do they represent?
WITH occ_stats AS (
    SELECT
        COALESCE(OCCUPATION_TYPE, 'Missing / Unreported') AS occupation_type,
        COUNT(*) AS applicant_count,
        SUM(TARGET) AS default_count,
        ROUND(AVG(TARGET) * 100.0, 2) AS default_rate_pct
    FROM vw_application_risk_overview
    GROUP BY OCCUPATION_TYPE
),
ranked AS (
    SELECT
        occupation_type,
        applicant_count,
        default_count,
        default_rate_pct,
        RANK() OVER (ORDER BY default_rate_pct DESC, default_count DESC) AS risk_rank,
        DENSE_RANK() OVER (ORDER BY default_count DESC) AS volume_rank,
        SUM(default_count) OVER (ORDER BY default_count DESC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cumulative_defaults,
        SUM(default_count) OVER () AS total_portfolio_defaults
    FROM occ_stats
)
SELECT
    risk_rank,
    volume_rank,
    occupation_type,
    applicant_count,
    default_count,
    default_rate_pct,
    ROUND(default_count * 100.0 / total_portfolio_defaults, 2) AS share_of_defaults_pct,
    ROUND(cumulative_defaults * 100.0 / total_portfolio_defaults, 2) AS cumulative_default_share_pct
FROM ranked
ORDER BY volume_rank ASC;

-- @query_id: A8_2_ext_score_deciles_lag_lead
-- @output_csv: a8_2_ext_score_deciles_lag_lead.csv
-- Business Question: Across EXT_SOURCE_MEAN deciles (1=lowest score, 10=highest score), what is the decile-to-decile default step change and cumulative default capture?
WITH scored AS (
    SELECT
        SK_ID_CURR,
        TARGET,
        EXT_SOURCE_MEAN,
        NTILE(10) OVER (ORDER BY EXT_SOURCE_MEAN ASC) AS score_decile
    FROM vw_application_risk_overview
    WHERE EXT_SOURCE_MEAN IS NOT NULL
),
decile_agg AS (
    SELECT
        score_decile,
        COUNT(*) AS applicant_count,
        ROUND(MIN(EXT_SOURCE_MEAN), 4) AS min_score,
        ROUND(MAX(EXT_SOURCE_MEAN), 4) AS max_score,
        SUM(TARGET) AS default_count,
        ROUND(AVG(TARGET) * 100.0, 2) AS default_rate_pct
    FROM scored
    GROUP BY score_decile
),
with_windows AS (
    SELECT
        score_decile,
        applicant_count,
        min_score,
        max_score,
        default_count,
        default_rate_pct,
        LAG(default_rate_pct) OVER (ORDER BY score_decile) AS prev_decile_rate_pct,
        LEAD(default_rate_pct) OVER (ORDER BY score_decile) AS next_decile_rate_pct,
        SUM(default_count) OVER (ORDER BY score_decile ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running_defaults,
        SUM(default_count) OVER () AS total_scored_defaults
    FROM decile_agg
)
SELECT
    score_decile,
    applicant_count,
    min_score,
    max_score,
    default_count,
    default_rate_pct,
    ROUND(default_rate_pct - prev_decile_rate_pct, 2) AS rate_change_from_prev_decile_pp,
    ROUND(next_decile_rate_pct - default_rate_pct, 2) AS rate_change_to_next_decile_pp,
    ROUND(running_defaults * 100.0 / total_scored_defaults, 2) AS cumulative_default_capture_pct
FROM with_windows
ORDER BY score_decile;

-- @query_id: A8_3_prev_loan_trajectory_lag_lead
-- @output_csv: a8_3_prev_loan_trajectory_lag_lead.csv
-- Business Question: For returning borrowers with 2+ prior applications, does the trajectory between their second-most-recent and most-recent prior decision (e.g., Refused -> Approved vs Approved -> Refused) correlate with current default risk?
WITH ordered_prev AS (
    SELECT
        SK_ID_CURR,
        SK_ID_PREV,
        DAYS_DECISION,
        NAME_CONTRACT_STATUS,
        ROW_NUMBER() OVER (PARTITION BY SK_ID_CURR ORDER BY DAYS_DECISION DESC, SK_ID_PREV DESC) AS recency_rank,
        LAG(NAME_CONTRACT_STATUS) OVER (PARTITION BY SK_ID_CURR ORDER BY DAYS_DECISION ASC, SK_ID_PREV ASC) AS prior_decision_status,
        LAG(DAYS_DECISION) OVER (PARTITION BY SK_ID_CURR ORDER BY DAYS_DECISION ASC, SK_ID_PREV ASC) AS prior_decision_days
    FROM fact_previous_applications
),
latest_transition AS (
    SELECT
        SK_ID_CURR,
        prior_decision_status,
        NAME_CONTRACT_STATUS AS latest_decision_status,
        (DAYS_DECISION - prior_decision_days) AS days_between_last_two_apps
    FROM ordered_prev
    WHERE recency_rank = 1 AND prior_decision_status IS NOT NULL
)
SELECT
    t.prior_decision_status || ' -> ' || t.latest_decision_status AS decision_trajectory,
    COUNT(*) AS applicant_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS share_of_returning_multi_pct,
    SUM(a.TARGET) AS default_count,
    ROUND(AVG(a.TARGET) * 100.0, 2) AS current_default_rate_pct,
    ROUND(AVG(t.days_between_last_two_apps), 1) AS avg_days_between_last_two_apps
FROM latest_transition AS t
INNER JOIN fact_applications AS a USING (SK_ID_CURR)
GROUP BY 1
HAVING COUNT(*) >= 500
ORDER BY current_default_rate_pct DESC;

-- @query_id: A8_4_age_cohort_contract_comparison
-- @output_csv: a8_4_age_cohort_contract_comparison.csv
-- Business Question: Within each contract type, how do age cohorts compare in median income, median loan amount, default rate, and within-product risk rank?
WITH cohort_stats AS (
    SELECT
        s.NAME_CONTRACT_TYPE AS contract_type,
        s.age_band,
        COUNT(*) AS applicant_count,
        SUM(s.TARGET) AS default_count,
        ROUND(AVG(s.TARGET) * 100.0, 2) AS default_rate_pct,
        ROUND(QUANTILE_CONT(s.AMT_INCOME_TOTAL, 0.50), 2) AS median_income,
        ROUND(QUANTILE_CONT(s.AMT_CREDIT, 0.50), 2) AS median_credit,
        ROUND(AVG(s.EXT_SOURCE_MEAN), 4) AS mean_ext_score
    FROM vw_borrower_risk_segments AS s
    GROUP BY s.NAME_CONTRACT_TYPE, s.age_band
)
SELECT
    contract_type,
    age_band,
    applicant_count,
    default_count,
    default_rate_pct,
    RANK() OVER (PARTITION BY contract_type ORDER BY default_rate_pct DESC) AS risk_rank_within_contract,
    median_income,
    median_credit,
    mean_ext_score
FROM cohort_stats
ORDER BY contract_type, risk_rank_within_contract;
