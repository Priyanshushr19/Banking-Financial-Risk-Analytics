# Phase 2 Data Cleaning & Feature Engineering Summary

- **Pipeline Runtime:** 116.27 seconds
- **All Validation Assertions Passed:** True
- **Total Processed Parquet Size:** 126.83 MB across 7 files (vs 2,559.91 MB raw CSVs)
- **Target Distribution Preserved (`application_clean.parquet`):** 307,511 rows (`TARGET=0`: 282,686 [91.93%], `TARGET=1`: 24,825 [8.07%], `NULL`: 0)

## 1. Processed Output Inventory (`data/processed/`)

| Output File | Rows | Columns | Size (MB) | Primary Key |
| --- | ---: | ---: | ---: | --- |
| `application_clean.parquet` | 307,511 | 133 | 24.53 | `SK_ID_CURR` |
| `bureau_clean.parquet` | 1,465,325 | 29 | 29.21 | `SK_ID_BUREAU` |
| `previous_application_clean.parquet` | 1,413,701 | 44 | 48.89 | `SK_ID_PREV` |
| `installment_features.parquet` | 291,643 | 24 | 8.41 | `SK_ID_CURR` |
| `pos_cash_features.parquet` | 289,444 | 16 | 3.20 | `SK_ID_CURR` |
| `credit_card_features.parquet` | 86,905 | 21 | 3.27 | `SK_ID_CURR` |
| `bureau_features.parquet` | 263,475 | 26 | 9.32 | `SK_ID_CURR` |

## 2. Row Reconciliation (Raw Source -> Processed Output)

| Source Table | Output Table | Raw Rows | Processed Rows | Rows Excluded | Unique `SK_ID_CURR` | PK Unique |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| `application_train.csv` | `application_clean.parquet` | 307,511 | 307,511 | 0 | 307,511 | True |
| `bureau.csv` | `bureau_clean.parquet` | 1,716,428 | 1,465,325 | 251,103 | 263,491 | True |
| `previous_application.csv` | `previous_application_clean.parquet` | 1,670,214 | 1,413,701 | 256,513 | 291,057 | True |
| `installments_payments.csv` | `installment_features.parquet` | 13,605,401 | 291,643 | 2,013,809 | 291,643 | True |
| `POS_CASH_balance.csv` | `pos_cash_features.parquet` | 10,001,358 | 289,444 | 1,457,983 | 289,444 | True |
| `credit_card_balance.csv` | `credit_card_features.parquet` | 3,840,312 | 86,905 | 612,347 | 86,905 | True |
| `bureau_balance.csv (with bureau_clean.parquet)` | `bureau_features.parquet` | 27,299,925 | 263,475 | 12,946,191 | 263,475 | True |

## 3. Documented Cleaning Decisions

- **`application_train.csv` -> `application_clean.parquet` (`ALL ROWS / TARGET / SK_ID_CURR`, Preservation, 307,511 affected):** Preserved all 307,511 training records, unique SK_ID_CURR, and unmodified TARGET.
- **`application_train.csv` -> `application_clean.parquet` (`DAYS_EMPLOYED`, Sentinel Nullification + Flag, 55,374 affected):** Replaced sentinel 365243 with NULL and added FLAG_DAYS_EMPLOYED_ANOMALY (1/0).
- **`application_train.csv` -> `application_clean.parquet` (`CODE_GENDER`, Placeholder Standardization, 4 affected):** Replaced 'XNA' gender placeholder with NULL.
- **`application_train.csv` -> `application_clean.parquet` (`ORGANIZATION_TYPE`, Placeholder Standardization + Flag, 55,374 affected):** Replaced 'XNA' organization placeholder with NULL and added FLAG_ORGANIZATION_XNA (1/0).
- **`application_train.csv` -> `application_clean.parquet` (`OWN_CAR_AGE / AMT_INCOME_TOTAL / OBS_30_CNT_SOCIAL_CIRCLE`, Outlier Audit (Retained), 3,343 affected):** Retained valid extreme values without deletion (OWN_CAR_AGE>60: 3339, AMT_INCOME_TOTAL>10M: 3, OBS_30>100: 1).
- **`application_train.csv` -> `application_clean.parquet` (`18 near-constant flags + 41 high-missing columns`, Column Retention (Flagged), 307,511 affected):** Retained all near-constant flags (>=99% dominant value) and >=50% missing columns per non-destructive cleaning policy.
- **`bureau.csv` -> `bureau_clean.parquet` (`SK_ID_CURR`, Scope Filter (Train Cohort), 251,103 affected):** Filtered to SK_ID_CURR present in application_train.csv (excluded unlabeled application_test.csv records).
- **`bureau.csv` -> `bureau_clean.parquet` (`AMT_CREDIT_SUM_DEBT / AMT_CREDIT_SUM_LIMIT`, Negative Value Flag + Non-Negative Helper, 8,769 affected):** Preserved raw values, added FLAG_NEGATIVE_DEBT (8,418 rows), FLAG_NEGATIVE_LIMIT (351 rows), and AMT_CREDIT_SUM_DEBT_NONNEG.
- **`bureau.csv` -> `bureau_clean.parquet` (`DAYS_CREDIT_ENDDATE / DAYS_ENDDATE_FACT / DAYS_CREDIT_UPDATE`, Extreme Date Outlier Flag + Clean Copy, 230 affected):** Flagged |days| > 36500 (~100 yrs) via FLAG_EXTREME_BUREAU_DATE and created DAYS_CREDIT_ENDDATE_CLEAN.
- **`bureau.csv` -> `bureau_clean.parquet` (`DAYS_CREDIT / DAYS_CREDIT_UPDATE / DAYS_ENDDATE_FACT`, Temporal Boundary Flags (Retained in Entity Table), 504 affected):** Retained all 1,465,325 train rows and added FLAG_POST_APPLICATION_UPDATE (17 rows with DAYS_CREDIT_UPDATE > 0), FLAG_TIME_ZERO_BUREAU (487 rows at t=0), and IS_STRICT_PRE_APP_BUREAU (excludes 504 rows for application-time features).
- **`previous_application.csv` -> `previous_application_clean.parquet` (`SK_ID_CURR`, Scope Filter (Train Cohort), 256,513 affected):** Filtered to SK_ID_CURR present in application_train.csv (excluded unlabeled application_test.csv records).
- **`previous_application.csv` -> `previous_application_clean.parquet` (`DAYS_FIRST_DRAWING, DAYS_FIRST_DUE, DAYS_LAST_DUE_1ST_VERSION, DAYS_LAST_DUE, DAYS_TERMINATION`, Sentinel Nullification + Flag, 852,591 affected):** Replaced 365243 sentinel with NULL across 5 DAYS_* columns and added FLAG_PREV_DAYS_ANOMALY.
- **`previous_application.csv` -> `previous_application_clean.parquet` (`10 Categorical Columns`, Placeholder Standardization, 6,178,010 affected):** Replaced 'XNA' and 'XAP' placeholder strings with NULL across 10 categorical columns (cell count logged).
- **`previous_application.csv` -> `previous_application_clean.parquet` (`SELLERPLACE_AREA / AMT_DOWN_PAYMENT`, Invalid Value Handling, 636,585 affected):** Converted SELLERPLACE_AREA = -1 (636,583 rows) to NULL; retained 2 minor negative AMT_DOWN_PAYMENT rows (-0.9).
- **`previous_application.csv` -> `previous_application_clean.parquet` (`RATE_INTEREST_* / AMT_* / CNT_PAYMENT`, Missing Preservation, 1,413,701 affected):** Preserved missing values as NULL (did NOT impute missing amounts, rates, or terms to zero).
- **`installments_payments.csv` -> `installment_features.parquet` (`Obligation Grain (SK_ID_PREV, NUM_INSTALMENT_VERSION, NUM_INSTALMENT_NUMBER)`, Fix 1 & 2: Obligation Rollup + Timing Separation, 11,591,592 affected):** Validated 0 AMT_INSTALMENT/DAYS_INSTALMENT inconsistencies across 11,026,627 obligations (553,925 split, 11,021,423 fully paid, 2,621 partially paid, 2,583 unpaid NULL). Computed chronological cumulative completion dates (NULL if underpaid/unpaid), renamed average_days_late -> avg_payment_timing_offset_days, and added avg_days_late_when_late, max_days_late_when_late, unpaid_or_missing_rate. Retained 1,019,371 rows (32,699 SK_ID_PREV) absent from previous_application_clean; sums aggregated in DECIMAL(18,4) and stored as unrounded DOUBLE.
- **`POS_CASH_balance.csv` -> `pos_cash_features.parquet` (`SK_DPD / SK_DPD_DEF / SK_ID_CURR`, Fix 3: Valid DPD Denominators + Unmatched Key Retention, 8,543,375 affected):** Aggregated 8,543,375 train-matched rows to 289,444 unique SK_ID_CURR using COUNT(SK_DPD) and COUNT(SK_DPD_DEF) denominators (observed 0 NULL SK_DPD, 0 NULL SK_DPD_DEF). Added delinquency_def_rate; retained 291,621 rows (30,723 SK_ID_PREV) absent from previous_application_clean.
- **`credit_card_balance.csv` -> `credit_card_features.parquet` (`SK_DPD / AMT_CREDIT_LIMIT_ACTUAL / AMT_DRAWINGS_ATM_CURRENT`, Fix 3 & 6: Valid DPD Denominators, Uncapped Utilization, DECIMAL(18,4) Sums, 3,227,965 affected):** Used COUNT(SK_DPD)/COUNT(SK_DPD_DEF) denominators. Excluded 629,562 zero-limit rows from utilization and retained uncapped utilization >1.0 (37,580 cardholders). Preserved NULL ATM drawings (605,754 NULL rows, all with AMT_DRAWINGS_CURRENT=0). Aggregated monetary sums in DECIMAL(18,4) as unrounded DOUBLE.
- **`bureau_balance.csv + bureau_clean.parquet` -> `bureau_features.parquet` (`Temporal Boundary + Active Debt Ratio + DECIMAL(18,4)`, Fix 4, 5 & 6: Strict Pre-App Filter & Active Leverage, 15,818,555 affected):** Filtered bureau_clean strictly to IS_STRICT_PRE_APP_BUREAU=1 (excluded 504 rows: 17 post-app DAYS_CREDIT_UPDATE>0 + 487 time-zero rows; 16 applicants had only t>=0 bureau rows) and excluded 345,425 bureau_balance MONTHS_BALANCE=0 rows (14,353,734 strictly <0 rows retained across 519,714 loans). Added bureau_active_debt_to_credit_ratio (active loans with valid debt & sum>0) and incomplete active debt/sum counters; sums in DECIMAL(18,4).

## 4. Table Exclusion & Inclusion Decisions

- **Included (Entity Tables):** `application_train.csv`, `bureau.csv` (train-filtered), `previous_application.csv` (train-filtered).
- **Included (Aggregated Behavioral Feature Tables):** `installments_payments.csv` -> `installment_features.parquet`, `POS_CASH_balance.csv` -> `pos_cash_features.parquet`, `credit_card_balance.csv` -> `credit_card_features.parquet` (28.26% applicant coverage, strong revolving utilization & DPD signal), and `bureau_balance.csv` -> two-stage rollup into `bureau_features.parquet`.
- **Excluded from Processed Analytical Tables:** `application_test.csv` (unlabeled, 0 `TARGET`), `sample_submission.csv` (Kaggle submission stub), and direct raw storage of 27.3M-row `bureau_balance.csv` (358.19 MB, 43,041 orphan `SK_ID_BUREAU` keys, 64.27% of train bureau loans absent; replaced by matched summary metrics inside `bureau_features.parquet`).

## 5. Data Leakage Prevention Governance

| Table | Feature Group | Category | Usable at Application Time | Notes |
| --- | --- | --- | --- | --- |
| `application_clean.parquet` | TARGET | Outcome Variable (Post-Origination) | False | Post-origination repayment difficulty label; strictly target-only, never an input feature. |
| `application_clean.parquet` | Demographics, Income, Employment, Loan Terms, EXT_SOURCE_*, Housing, Enquiries, Derived Ratios | Group A: Application-Time Borrower Features | True | Observed at or before loan application submission (t=0). Safe for both descriptive analytics and application-time scoring. |
| `bureau_clean.parquet / bureau_features.parquet` | External Credit Bureau Accounts & Historical Bureau Status | Group B: Historical Credit Behavior (Pre-Application) | True | External credit history recorded strictly prior to current application. bureau_clean flags 17 post-application updates (DAYS_CREDIT_UPDATE > 0) and 487 time-zero records; bureau_features strictly excludes DAYS_* >= 0 and bureau_balance MONTHS_BALANCE >= 0. |
| `previous_application_clean.parquet` | Prior Home Credit Loan Applications | Group B: Historical Credit Behavior (Pre-Application) | True | Historical Home Credit applications decided prior to current application (DAYS_DECISION < 0). Safe for descriptive and application-time use. |
| `installment_features.parquet` | Historical Installment Payment Behavior | Group B: Historical Credit Behavior (Pre-Application) | True | Aggregated repayments on prior SK_ID_PREV loans before current application. Reflects past borrower discipline, NOT current loan future repayment. |
| `pos_cash_features.parquet` | Historical POS & Cash Loan Monthly Snapshots | Group B: Historical Credit Behavior (Pre-Application) | True | Historical monthly DPD and contract status (MONTHS_BALANCE <= -1) on prior Home Credit loans. |
| `credit_card_features.parquet` | Historical Credit Card Utilization & Delinquency | Group B: Historical Credit Behavior (Pre-Application) | True | Historical monthly card balances, limits, drawings, and DPD on prior Home Credit cards (28.26% applicant coverage). |

## 6. Phase 2.2 Financial Logic Corrections (Old vs. New Formulas)

| Feature / Area | Previous Formula (Phase 2.0) | Corrected Formula (Phase 2.2) |
| --- | --- | --- |
| `total_scheduled_amount` (`installment_features`) | `SUM(AMT_INSTALMENT)` across raw payment rows (double-counted split payments) | Obligation grain `(SK_ID_PREV, NUM_INSTALMENT_VERSION, NUM_INSTALMENT_NUMBER)`: `SUM(scheduled_amount)` counted once per obligation in `DECIMAL(18,4)` |
| `underpayment_count` / `underpayment_rate` | Raw row `AMT_PAYMENT < AMT_INSTALMENT` / valid payment rows | Obligation-level `SUM(AMT_PAYMENT) < scheduled_amount - 0.0001` / `paid_installments_count` |
| `late_installment_count` / `late_payment_rate` | Raw row `DAYS_ENTRY_PAYMENT > DAYS_INSTALMENT` / `COUNT(DAYS_ENTRY_PAYMENT)` | Chronological cumulative completion date `MIN(DAYS_ENTRY_PAYMENT)` reaching `scheduled_amount` (`fully_paid_flag=1` only) / `fully_paid_installments_count` |
| `avg_payment_timing_offset_days` & `avg_days_late_when_late` | Single `average_days_late = AVG(DAYS_ENTRY_PAYMENT - DAYS_INSTALMENT)` | Renamed to `avg_payment_timing_offset_days` (all fully paid obligations) + added `avg_days_late_when_late` & `max_days_late_when_late` (late only) + `unpaid_or_missing_rate` |
| POS & CC DPD denominators | `COUNT(*)` | `NULLIF(COUNT(SK_DPD), 0)` and `NULLIF(COUNT(SK_DPD_DEF), 0)` (missing DPD kept distinct from 0) |
| Temporal boundary (`bureau_features`) | Included 17 `DAYS_CREDIT_UPDATE > 0`, 487 `t=0` bureau rows, and 345,670 `MONTHS_BALANCE=0` rows | Strictly excludes `DAYS_* >= 0` (`IS_STRICT_PRE_APP_BUREAU = 1`) and `bureau_balance.MONTHS_BALANCE >= 0` |
| Bureau leverage (`bureau_features`) | Only `bureau_overall_debt_to_credit_ratio` (all loans) | Retained overall ratio + added `bureau_active_debt_to_credit_ratio` (Active loans with `AMT_CREDIT_SUM > 0` and non-null debt) + incomplete counters |
| Monetary precision | `ROUND(SUM(DOUBLE), 2)` (`.xx5` half-cent drift) | Exact `DECIMAL(18,4)` aggregation stored as unrounded `DOUBLE` |

## 7. Feature Dictionary Coverage

- Total documented columns across all 7 Parquet files: **293** (see `reports/cleaning/feature_dictionary.csv`).
- No machine learning models were trained and no SQL/dashboard artifacts were created in Phase 2 / 2.2.
