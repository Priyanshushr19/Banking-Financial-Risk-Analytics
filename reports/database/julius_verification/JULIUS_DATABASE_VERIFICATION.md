# Phase 3 DuckDB Verification Package for Julius

- **Overall Verification Status:** **PASS**
- **Database Path:** `data/database/credit_risk.duckdb`
- **Database File Size:** 367.26 MB (385,101,824 bytes)
- **Read-Only Access Confirmed:** `duckdb.connect(..., read_only=True)` (file size unchanged: `385,101,824` -> `385,101,824` bytes)
- **Verification Runtime:** 2.25 seconds

---

## 1. Database Object Inventory & Live Row Counts

| Object Name | Type | Exists | Accessible | Row Count | Column Count | Query Time (ms) | Status |
| --- | --- | --- | --- | ---: | ---: | ---: | --- |
| `fact_applications` | BASE TABLE | True | True | 307,511 | 133 | 10.93 | **PASS** |
| `fact_bureau_accounts` | BASE TABLE | True | True | 1,465,325 | 29 | 3.01 | **PASS** |
| `fact_previous_applications` | BASE TABLE | True | True | 1,413,701 | 44 | 3.06 | **PASS** |
| `agg_bureau_behavior` | BASE TABLE | True | True | 263,475 | 26 | 2.43 | **PASS** |
| `agg_installment_behavior` | BASE TABLE | True | True | 291,643 | 24 | 3.50 | **PASS** |
| `agg_pos_behavior` | BASE TABLE | True | True | 289,444 | 16 | 2.48 | **PASS** |
| `agg_credit_card_behavior` | BASE TABLE | True | True | 86,905 | 21 | 2.19 | **PASS** |
| `vw_application_risk_overview` | VIEW | True | True | 307,511 | 37 | 4.95 | **PASS** |
| `vw_borrower_credit_profile` | VIEW | True | True | 307,511 | 40 | 131.17 | **PASS** |
| `vw_repayment_behavior` | VIEW | True | True | 307,511 | 42 | 84.42 | **PASS** |
| `vw_credit_exposure` | VIEW | True | True | 307,511 | 29 | 83.75 | **PASS** |
| `vw_borrower_risk_segments` | VIEW | True | True | 307,511 | 17 | 121.71 | **PASS** |

## 2. Applicant-Level Overview Validation (`vw_application_risk_overview`)

| Check | Expected | Actual | Status |
| --- | ---: | ---: | --- |
| Total rows | 307,511 | 307,511 | **PASS** |
| Unique SK_ID_CURR | 307,511 | 307,511 | **PASS** |
| Duplicate applicant IDs | 0 | 0 | **PASS** |
| NULL SK_ID_CURR count | 0 | 0 | **PASS** |
| TARGET = 0 count | 282,686 | 282,686 | **PASS** |
| TARGET = 1 count | 24,825 | 24,825 | **PASS** |
| TARGET NULL count | 0 | 0 | **PASS** |
| TARGET unexpected non-binary count | 0 | 0 | **PASS** |

## 3. Relationship & Key Integrity Validation

| Category | Relationship / Key | Rows | Distinct Keys | Nulls | Orphans / Exceptions | Coverage | Cardinality | Status |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| Primary Key Uniqueness | `fact_applications(SK_ID_CURR)` | 307,511 | 307,511 | 0 | 0 | 100.00% | 1:1 (Unique PK) | **PASS** |
| Primary Key Uniqueness | `fact_bureau_accounts(SK_ID_BUREAU)` | 1,465,325 | 1,465,325 | 0 | 0 | 100.00% | 1:1 (Unique PK) | **PASS** |
| Primary Key Uniqueness | `fact_previous_applications(SK_ID_PREV)` | 1,413,701 | 1,413,701 | 0 | 0 | 100.00% | 1:1 (Unique PK) | **PASS** |
| Primary Key Uniqueness | `agg_bureau_behavior(SK_ID_CURR)` | 263,475 | 263,475 | 0 | 0 | 100.00% | 1:1 (Unique PK) | **PASS** |
| Primary Key Uniqueness | `agg_installment_behavior(SK_ID_CURR)` | 291,643 | 291,643 | 0 | 0 | 100.00% | 1:1 (Unique PK) | **PASS** |
| Primary Key Uniqueness | `agg_pos_behavior(SK_ID_CURR)` | 289,444 | 289,444 | 0 | 0 | 100.00% | 1:1 (Unique PK) | **PASS** |
| Primary Key Uniqueness | `agg_credit_card_behavior(SK_ID_CURR)` | 86,905 | 86,905 | 0 | 0 | 100.00% | 1:1 (Unique PK) | **PASS** |
| Foreign Key Integrity | `fact_bureau_accounts.SK_ID_CURR -> fact_applications.SK_ID_CURR` | 1,465,325 | 263,491 | 0 | 0 | 85.69% | 1:N | **PASS** |
| Foreign Key Integrity | `fact_previous_applications.SK_ID_CURR -> fact_applications.SK_ID_CURR` | 1,413,701 | 291,057 | 0 | 0 | 94.65% | 1:N | **PASS** |
| Foreign Key Integrity | `agg_bureau_behavior.SK_ID_CURR -> fact_applications.SK_ID_CURR` | 263,475 | 263,475 | 0 | 0 | 85.68% | 1:0..1 | **PASS** |
| Foreign Key Integrity | `agg_installment_behavior.SK_ID_CURR -> fact_applications.SK_ID_CURR` | 291,643 | 291,643 | 0 | 0 | 94.84% | 1:0..1 | **PASS** |
| Foreign Key Integrity | `agg_pos_behavior.SK_ID_CURR -> fact_applications.SK_ID_CURR` | 289,444 | 289,444 | 0 | 0 | 94.12% | 1:0..1 | **PASS** |
| Foreign Key Integrity | `agg_credit_card_behavior.SK_ID_CURR -> fact_applications.SK_ID_CURR` | 86,905 | 86,905 | 0 | 0 | 28.26% | 1:0..1 | **PASS** |
| Historical Exception Audit | `agg_installment_behavior.SK_ID_CURR vs fact_previous_applications` | 291,643 | 291,643 | 0 | 1,512 | 99.48% | 0..1:0..1 | **INFO** |
| Historical Exception Audit | `agg_pos_behavior.SK_ID_CURR vs fact_previous_applications` | 289,444 | 289,444 | 0 | 1,167 | 99.60% | 0..1:0..1 | **INFO** |
| Historical Exception Audit | `agg_credit_card_behavior.SK_ID_CURR vs fact_previous_applications` | 86,905 | 86,905 | 0 | 704 | 99.19% | 0..1:0..1 | **INFO** |

### Relationship Notes & Historical Exceptions

- **`fact_bureau_accounts.SK_ID_CURR -> fact_applications.SK_ID_CURR`:** Every SK_ID_CURR matches fact_applications; includes 504 rows flagged IS_STRICT_PRE_APP_BUREAU=0 (excluded in agg_bureau_behavior)
- **`fact_previous_applications.SK_ID_CURR -> fact_applications.SK_ID_CURR`:** Every SK_ID_CURR matches fact_applications
- **`agg_bureau_behavior.SK_ID_CURR -> fact_applications.SK_ID_CURR`:** Every SK_ID_CURR matches fact_applications (strict pre-application subset; 16 applicants with only t>=0 bureau rows excluded)
- **`agg_installment_behavior.SK_ID_CURR -> fact_applications.SK_ID_CURR`:** Every SK_ID_CURR matches fact_applications
- **`agg_pos_behavior.SK_ID_CURR -> fact_applications.SK_ID_CURR`:** Every SK_ID_CURR matches fact_applications
- **`agg_credit_card_behavior.SK_ID_CURR -> fact_applications.SK_ID_CURR`:** Every SK_ID_CURR matches fact_applications (credit-card holders only; 71.74% of applicants have no card history)
- **`agg_installment_behavior.SK_ID_CURR vs fact_previous_applications`:** Installment applicants without previous_application row: 1,512 applicants. Note: Phase 2 retained valid behavioral records whose raw SK_ID_PREV was absent from previous_application and rolled all behavioral tables to SK_ID_CURR (SK_ID_PREV not in agg_*).
- **`agg_pos_behavior.SK_ID_CURR vs fact_previous_applications`:** POS applicants without previous_application row: 1,167 applicants. Note: Phase 2 retained valid behavioral records whose raw SK_ID_PREV was absent from previous_application and rolled all behavioral tables to SK_ID_CURR (SK_ID_PREV not in agg_*).
- **`agg_credit_card_behavior.SK_ID_CURR vs fact_previous_applications`:** Credit card applicants without previous_application row: 704 applicants. Note: Phase 2 retained valid behavioral records whose raw SK_ID_PREV was absent from previous_application and rolled all behavioral tables to SK_ID_CURR (SK_ID_PREV not in agg_*).

## 4. Analytical View Column Counts & Dashboard Query Tests

| View Name | Column Count |
| --- | ---: |
| `vw_application_risk_overview` | 37 |
| `vw_borrower_credit_profile` | 40 |
| `vw_repayment_behavior` | 42 |
| `vw_credit_exposure` | 29 |
| `vw_borrower_risk_segments` | 17 |

### Read-Only Aggregation Tests on `vw_application_risk_overview`

| Test Name | Segment | Applicants | Share (%) | Defaults | Default Rate (%) | Query (ms) | Status |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| `1_TARGET_Distribution` | 0 | 282,686 | 91.93% | 0 | 0.00% | 12.79 | **PASS** |
| `1_TARGET_Distribution` | 1 | 24,825 | 8.07% | 24,825 | 100.00% | 12.79 | **PASS** |
| `2_Contract_Type` | Cash loans | 278,232 | 90.48% | 23,221 | 8.35% | 12.44 | **PASS** |
| `2_Contract_Type` | Revolving loans | 29,279 | 9.52% | 1,604 | 5.48% | 12.44 | **PASS** |
| `3_Income_Groups_via_CASE` | Low (<100K) | 63,698 | 20.71% | 5,225 | 8.20% | 24.23 | **PASS** |
| `3_Income_Groups_via_CASE` | Lower-Mid (100K-175K) | 126,254 | 41.06% | 10,872 | 8.61% | 24.23 | **PASS** |
| `3_Income_Groups_via_CASE` | Upper-Mid (175K-275K) | 90,514 | 29.43% | 7,069 | 7.81% | 24.23 | **PASS** |
| `3_Income_Groups_via_CASE` | High (275K+) | 27,045 | 8.79% | 1,659 | 6.13% | 24.23 | **PASS** |
| `4_Education_Groups` | Lower secondary | 3,816 | 1.24% | 417 | 10.93% | 11.24 | **PASS** |
| `4_Education_Groups` | Secondary / secondary special | 218,391 | 71.02% | 19,524 | 8.94% | 11.24 | **PASS** |
| `4_Education_Groups` | Incomplete higher | 10,277 | 3.34% | 872 | 8.48% | 11.24 | **PASS** |
| `4_Education_Groups` | Higher education | 74,863 | 24.34% | 4,009 | 5.36% | 11.24 | **PASS** |
| `4_Education_Groups` | Academic degree | 164 | 0.05% | 3 | 1.83% | 11.24 | **PASS** |
| `5_Age_Groups_via_CASE` | Under 25 | 12,213 | 3.97% | 1,500 | 12.28% | 26.94 | **PASS** |
| `5_Age_Groups_via_CASE` | 25-34 | 72,394 | 23.54% | 7,721 | 10.67% | 26.94 | **PASS** |
| `5_Age_Groups_via_CASE` | 35-44 | 84,295 | 27.41% | 7,086 | 8.41% | 26.94 | **PASS** |
| `5_Age_Groups_via_CASE` | 45-54 | 70,169 | 22.82% | 4,947 | 7.05% | 26.94 | **PASS** |
| `5_Age_Groups_via_CASE` | 55+ | 68,440 | 22.26% | 3,571 | 5.22% | 26.94 | **PASS** |

## 5. Limitations & Schema Observations for Julius

- vw_application_risk_overview exposes continuous AMT_INCOME_TOTAL and AGE_YEARS rather than pre-bucketed income_tier/age_band columns (pre-built bands reside in vw_borrower_risk_segments, which conversely omits NAME_EDUCATION_TYPE). Dashboards needing income/age buckets on vw_application_risk_overview can either use SQL CASE expressions or join vw_borrower_risk_segments on SK_ID_CURR.
- vw_application_risk_overview has 4 NULL CODE_GENDER rows (standardized from 'XNA'), 55,374 NULL ORGANIZATION_TYPE rows (standardized from 'XNA'), 96,391 NULL OCCUPATION_TYPE rows, and 0 NULL NAME_EDUCATION_TYPE rows; dashboard queries should apply COALESCE for display labels.
- `SK_ID_PREV` and `SK_ID_BUREAU` exist as primary keys in `fact_previous_applications` and `fact_bureau_accounts` respectively, whereas the four `agg_*` tables are pre-aggregated to `SK_ID_CURR` (at most 1 row per applicant) so views join cleanly without row multiplication.

## 6. Final Phase 3 Preflight — Five Analytical Views Key & Join Validation

- **Preflight Status:** **PASS** (10/10 checks PASS)
- **Read-Only Verification:** `duckdb.connect(..., read_only=True)` (DB size unchanged: `385,101,824` -> `385,101,824` bytes)
- **Preflight Runtime:** 1.03 seconds
- **Detailed CSV:** `reports/database/julius_verification/final_view_key_validation.csv`

| Check Scope | Target Object | Total Rows | Distinct `SK_ID_CURR` | Nulls | Duplicates | Unique & Non-NULL | Rows Multiplied | Query (ms) | Status |
| --- | --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | --- |
| Single View Key Validation | `vw_application_risk_overview` | 307,511 | 307,511 | 0 | 0 | True | 0 | 35.28 | **PASS** |
| Single View Key Validation | `vw_borrower_credit_profile` | 307,511 | 307,511 | 0 | 0 | True | 0 | 140.92 | **PASS** |
| Single View Key Validation | `vw_repayment_behavior` | 307,511 | 307,511 | 0 | 0 | True | 0 | 76.84 | **PASS** |
| Single View Key Validation | `vw_credit_exposure` | 307,511 | 307,511 | 0 | 0 | True | 0 | 85.94 | **PASS** |
| Single View Key Validation | `vw_borrower_risk_segments` | 307,511 | 307,511 | 0 | 0 | True | 0 | 83.26 | **PASS** |
| Pairwise LEFT JOIN | `vw_application_risk_overview LEFT JOIN vw_borrower_credit_profile` | 307,511 | 307,511 | 0 | 0 | True | 0 | 111.67 | **PASS** |
| Pairwise LEFT JOIN | `vw_application_risk_overview LEFT JOIN vw_repayment_behavior` | 307,511 | 307,511 | 0 | 0 | True | 0 | 61.10 | **PASS** |
| Pairwise LEFT JOIN | `vw_application_risk_overview LEFT JOIN vw_credit_exposure` | 307,511 | 307,511 | 0 | 0 | True | 0 | 77.62 | **PASS** |
| Pairwise LEFT JOIN | `vw_application_risk_overview LEFT JOIN vw_borrower_risk_segments` | 307,511 | 307,511 | 0 | 0 | True | 0 | 66.34 | **PASS** |
| Full 5-View Combined LEFT JOIN | `vw_application_risk_overview LEFT JOIN ALL 4 secondary views` | 307,511 | 307,511 | 0 | 0 | True | 0 | 229.41 | **PASS** |
