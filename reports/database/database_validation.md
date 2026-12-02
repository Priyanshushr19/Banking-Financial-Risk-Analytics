# Phase 3 Database Validation Report

- **Database Path:** `data/database/credit_risk.duckdb` (367.26 MB)
- **Build Time:** 38.99 seconds
- **Total Validation Checks:** 28 (All PASS: True)

## 1. Loaded Table Summary

| Table | Source Parquet | Rows | Columns | Load Time (s) |
| --- | --- | ---: | ---: | ---: |
| `fact_applications` | `application_clean.parquet` | 307,511 | 133 | 5.35 |
| `fact_bureau_accounts` | `bureau_clean.parquet` | 1,465,325 | 29 | 4.40 |
| `fact_previous_applications` | `previous_application_clean.parquet` | 1,413,701 | 44 | 7.54 |
| `agg_installment_behavior` | `installment_features.parquet` | 291,643 | 24 | 1.07 |
| `agg_pos_behavior` | `pos_cash_features.parquet` | 289,444 | 16 | 0.57 |
| `agg_credit_card_behavior` | `credit_card_features.parquet` | 86,905 | 21 | 0.20 |
| `agg_bureau_behavior` | `bureau_features.parquet` | 263,475 | 26 | 0.84 |

## 2. Integrity & Reconciliation Checks

| Check | Status | Verified Detail |
| --- | --- | --- |
| Database file created | **PASS** | credit_risk.duckdb (367.26 MB) |
| Row & col match: fact_applications | **PASS** | DB=307,511x133 vs Parquet=307,511x133 |
| Row & col match: fact_bureau_accounts | **PASS** | DB=1,465,325x29 vs Parquet=1,465,325x29 |
| Row & col match: fact_previous_applications | **PASS** | DB=1,413,701x44 vs Parquet=1,413,701x44 |
| Row & col match: agg_installment_behavior | **PASS** | DB=291,643x24 vs Parquet=291,643x24 |
| Row & col match: agg_pos_behavior | **PASS** | DB=289,444x16 vs Parquet=289,444x16 |
| Row & col match: agg_credit_card_behavior | **PASS** | DB=86,905x21 vs Parquet=86,905x21 |
| Row & col match: agg_bureau_behavior | **PASS** | DB=263,475x26 vs Parquet=263,475x26 |
| PK uniqueness: fact_applications(SK_ID_CURR) | **PASS** | rows=307,511, distinct=307,511, nulls=0 |
| PK uniqueness: fact_bureau_accounts(SK_ID_BUREAU) | **PASS** | rows=1,465,325, distinct=1,465,325, nulls=0 |
| PK uniqueness: fact_previous_applications(SK_ID_PREV) | **PASS** | rows=1,413,701, distinct=1,413,701, nulls=0 |
| PK uniqueness: agg_installment_behavior(SK_ID_CURR) | **PASS** | rows=291,643, distinct=291,643, nulls=0 |
| PK uniqueness: agg_pos_behavior(SK_ID_CURR) | **PASS** | rows=289,444, distinct=289,444, nulls=0 |
| PK uniqueness: agg_credit_card_behavior(SK_ID_CURR) | **PASS** | rows=86,905, distinct=86,905, nulls=0 |
| PK uniqueness: agg_bureau_behavior(SK_ID_CURR) | **PASS** | rows=263,475, distinct=263,475, nulls=0 |
| FK referential integrity: fact_bureau_accounts.SK_ID_CURR -> fact_applications | **PASS** | orphan_rows=0 |
| FK referential integrity: fact_previous_applications.SK_ID_CURR -> fact_applications | **PASS** | orphan_rows=0 |
| FK referential integrity: agg_installment_behavior.SK_ID_CURR -> fact_applications | **PASS** | orphan_rows=0 |
| FK referential integrity: agg_pos_behavior.SK_ID_CURR -> fact_applications | **PASS** | orphan_rows=0 |
| FK referential integrity: agg_credit_card_behavior.SK_ID_CURR -> fact_applications | **PASS** | orphan_rows=0 |
| FK referential integrity: agg_bureau_behavior.SK_ID_CURR -> fact_applications | **PASS** | orphan_rows=0 |
| TARGET distribution preserved | **PASS** | total=307,511, 0=282,686, 1=24,825, null=0 |
| View grain & no row multiplication: vw_application_risk_overview | **PASS** | rows=307,511, distinct_curr=307,511 |
| View grain & no row multiplication: vw_borrower_credit_profile | **PASS** | rows=307,511, distinct_curr=307,511 |
| View grain & no row multiplication: vw_repayment_behavior | **PASS** | rows=307,511, distinct_curr=307,511 |
| View grain & no row multiplication: vw_credit_exposure | **PASS** | rows=307,511, distinct_curr=307,511 |
| View grain & no row multiplication: vw_borrower_risk_segments | **PASS** | rows=307,511, distinct_curr=307,511 |
| Key financial metrics vs Phase 2 Parquets | **PASS** | DB=(Decimal('184207084195.5000'), Decimal('187723405279.3500'), Decimal('197904671164.3050'), 2621, 0.600477, 37580) vs Parquet=(Decimal('184207084195.5000'), Decimal('187723405279.3500'), Decimal('197904671164.3050'), 2621, 0.600477, 37580) |