# Dataset Audit Summary — Home Credit Default Risk

- **Audit Runtime:** 125.95 seconds (DuckDB streaming inspection; zero raw files modified)
- **Files Audited:** 10 CSV files
- **Total Raw Size:** 2,559.91 MB (2.50 GB)
- **Total Rows Across All Tables:** 58,538,856

## 1. Dataset Overview

| File | Size (MB) | Rows | Columns | Exact Duplicates | Verified Primary Key | Missing Cells (%) |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| `application_test.csv` | 25.34 | 48,744 | 121 | 0 | SK_ID_CURR | 23.81% |
| `application_train.csv` | 158.44 | 307,511 | 122 | 0 | SK_ID_CURR | 24.40% |
| `bureau.csv` | 162.14 | 1,716,428 | 17 | 0 | SK_ID_BUREAU | 13.50% |
| `bureau_balance.csv` | 358.19 | 27,299,925 | 3 | 0 | SK_ID_BUREAU + MONTHS_BALANCE | 0.00% |
| `credit_card_balance.csv` | 404.91 | 3,840,312 | 23 | 0 | SK_ID_PREV + MONTHS_BALANCE | 6.65% |
| `HomeCredit_columns_description.csv` | 0.04 | 219 | 5 | 0 | Table + Row | 12.15% |
| `installments_payments.csv` | 689.62 | 13,605,401 | 8 | 0 | None verified (see duplicate_report.csv) | 0.01% |
| `POS_CASH_balance.csv` | 374.51 | 10,001,358 | 8 | 0 | SK_ID_PREV + MONTHS_BALANCE | 0.07% |
| `previous_application.csv` | 386.21 | 1,670,214 | 37 | 0 | SK_ID_PREV | 17.98% |
| `sample_submission.csv` | 0.51 | 48,744 | 2 | 0 | SK_ID_CURR | 0.00% |

## 2. Target Variable Audit (`application_train.csv`)

- **Official Definition (`HomeCredit_columns_description.csv`):** Target variable (1 - client with payment difficulties: he/she had late payment more than X days on at least one of the first Y installments of the loan in our sample, 0 - all other cases)
- **Total Records:** 307,511
- **TARGET = 0 (No Payment Difficulties):** 282,686 (91.93%)
- **TARGET = 1 (Payment Difficulties / Default):** 24,825 (8.07%)
- **Missing TARGET Values:** 0 (0.00%)
- **Class Imbalance Ratio (0 : 1):** 11.3872:1

## 3. Verified Primary Keys & Foreign-Key Relationships

### Verified Unique Primary Keys

- `application_test.csv` -> `SK_ID_CURR` (48,744 unique non-null keys)
- `application_train.csv` -> `SK_ID_CURR` (307,511 unique non-null keys)
- `bureau.csv` -> `SK_ID_BUREAU` (1,716,428 unique non-null keys)
- `bureau_balance.csv` -> `SK_ID_BUREAU + MONTHS_BALANCE` (27,299,925 unique non-null keys)
- `credit_card_balance.csv` -> `SK_ID_PREV + MONTHS_BALANCE` (3,840,312 unique non-null keys)
- `HomeCredit_columns_description.csv` -> `Table + Row` (219 unique non-null keys)
- `POS_CASH_balance.csv` -> `SK_ID_PREV + MONTHS_BALANCE` (10,001,358 unique non-null keys)
- `previous_application.csv` -> `SK_ID_PREV` (1,670,214 unique non-null keys)
- `sample_submission.csv` -> `SK_ID_CURR` (48,744 unique non-null keys)

### Key Join Relationships (`SK_ID_CURR`, `SK_ID_BUREAU`, `SK_ID_PREV`)

| Parent Table | Child Table | Join Key | Cardinality | Parent Coverage | Child Coverage | Child Orphan Keys |
| --- | --- | --- | --- | ---: | ---: | ---: |
| `application_train.csv` | `application_test.csv` | `SK_ID_CURR` | Disjoint (0 overlap) | 0.00% | 0.00% | 48,744 |
| `application_train.csv` | `sample_submission.csv` | `SK_ID_CURR` | Disjoint (0 overlap) | 0.00% | 0.00% | 48,744 |
| `application_test.csv` | `sample_submission.csv` | `SK_ID_CURR` | 1:1 | 100.00% | 100.00% | 0 |
| `application_train.csv` | `bureau.csv` | `SK_ID_CURR` | 1:N | 85.69% | 86.16% | 42,320 |
| `application_test.csv` | `bureau.csv` | `SK_ID_CURR` | 1:N | 86.82% | 13.84% | 263,491 |
| `application_train.csv` | `previous_application.csv` | `SK_ID_CURR` | 1:N | 94.65% | 85.89% | 47,800 |
| `application_test.csv` | `previous_application.csv` | `SK_ID_CURR` | 1:N | 98.06% | 14.11% | 291,057 |
| `application_train.csv` | `POS_CASH_balance.csv` | `SK_ID_CURR` | 1:N | 94.12% | 85.82% | 47,808 |
| `application_test.csv` | `POS_CASH_balance.csv` | `SK_ID_CURR` | 1:N | 98.08% | 14.18% | 289,444 |
| `application_train.csv` | `credit_card_balance.csv` | `SK_ID_CURR` | 1:N | 28.26% | 83.92% | 16,653 |
| `application_test.csv` | `credit_card_balance.csv` | `SK_ID_CURR` | 1:N | 34.16% | 16.08% | 86,905 |
| `application_train.csv` | `installments_payments.csv` | `SK_ID_CURR` | 1:N | 94.84% | 85.88% | 47,944 |
| `application_test.csv` | `installments_payments.csv` | `SK_ID_CURR` | 1:N | 98.36% | 14.12% | 291,643 |
| `bureau.csv` | `bureau_balance.csv` | `SK_ID_BUREAU` | 1:N | 45.11% | 94.73% | 43,041 |
| `previous_application.csv` | `POS_CASH_balance.csv` | `SK_ID_PREV` | 1:N | 53.82% | 96.00% | 37,422 |
| `previous_application.csv` | `credit_card_balance.csv` | `SK_ID_PREV` | 1:N | 5.56% | 89.10% | 11,372 |
| `previous_application.csv` | `installments_payments.csv` | `SK_ID_PREV` | 1:N | 57.41% | 96.11% | 38,847 |
| `application_train+test (combined)` | `bureau.csv` | `SK_ID_CURR` | 1:N | 85.84% | 100.00% | 0 |
| `application_train+test (combined)` | `previous_application.csv` | `SK_ID_CURR` | 1:N | 95.12% | 100.00% | 0 |
| `application_train+test (combined)` | `POS_CASH_balance.csv` | `SK_ID_CURR` | 1:N | 94.67% | 100.00% | 0 |
| `application_train+test (combined)` | `credit_card_balance.csv` | `SK_ID_CURR` | 1:N | 29.07% | 100.00% | 0 |
| `application_train+test (combined)` | `installments_payments.csv` | `SK_ID_CURR` | 1:N | 95.32% | 100.00% | 0 |

## 4. Data Quality Investigation

- **Columns with >= 50% missing values:** 77 (of which 3 have >= 70% missing values)
- **Constant / all-null columns (`distinct <= 1`):** 12
- **Tables with exact full-row duplicate records:** 0
- **Numeric columns containing `365243` sentinel values:** 7
- **Categorical/text columns containing `XNA`/`XAP`/empty strings:** 14
- **AMT/CNT columns containing negative values:** 9
- **VARCHAR columns with numeric-looking strings:** 1
- **VARCHAR columns with calendar date strings:** 0

### Numeric Sentinel Value `365243` Occurrences

- `application_test.csv.DAYS_EMPLOYED`: 9,274 rows (min=-17463, max=365243)
- `application_train.csv.DAYS_EMPLOYED`: 55,374 rows (min=-17912, max=365243)
- `previous_application.csv.DAYS_FIRST_DRAWING`: 934,444 rows (min=-2922.0, max=365243.0)
- `previous_application.csv.DAYS_FIRST_DUE`: 40,645 rows (min=-2892.0, max=365243.0)
- `previous_application.csv.DAYS_LAST_DUE_1ST_VERSION`: 93,864 rows (min=-2801.0, max=365243.0)
- `previous_application.csv.DAYS_LAST_DUE`: 211,221 rows (min=-2889.0, max=365243.0)
- `previous_application.csv.DAYS_TERMINATION`: 225,913 rows (min=-2874.0, max=365243.0)

### Negative Values in Amount / Count (`AMT_*` / `CNT_*`) Columns

- `bureau.csv.AMT_CREDIT_SUM_DEBT`: 8,418 negative rows (min=-4705600.32, max=170100000.0)
- `bureau.csv.AMT_CREDIT_SUM_LIMIT`: 351 negative rows (min=-586406.115, max=4705600.32)
- `credit_card_balance.csv.AMT_BALANCE`: 2,345 negative rows (min=-420250.185, max=1505902.185)
- `credit_card_balance.csv.AMT_DRAWINGS_ATM_CURRENT`: 1 negative rows (min=-6827.31, max=2115000.0)
- `credit_card_balance.csv.AMT_DRAWINGS_CURRENT`: 3 negative rows (min=-6211.62, max=2287098.315)
- `credit_card_balance.csv.AMT_RECEIVABLE_PRINCIPAL`: 2,428 negative rows (min=-423305.82, max=1472316.795)
- `credit_card_balance.csv.AMT_RECIVABLE`: 109,338 negative rows (min=-420250.185, max=1493338.185)
- `credit_card_balance.csv.AMT_TOTAL_RECEIVABLE`: 109,330 negative rows (min=-420250.185, max=1493338.185)
- `previous_application.csv.AMT_DOWN_PAYMENT`: 2 negative rows (min=-0.9, max=3060045.0)

### Constant Columns

- `application_test.csv.FLAG_DOCUMENT_2` (distinct non-null=1)
- `application_test.csv.FLAG_DOCUMENT_10` (distinct non-null=1)
- `application_test.csv.FLAG_DOCUMENT_12` (distinct non-null=1)
- `application_test.csv.FLAG_DOCUMENT_13` (distinct non-null=1)
- `application_test.csv.FLAG_DOCUMENT_14` (distinct non-null=1)
- `application_test.csv.FLAG_DOCUMENT_15` (distinct non-null=1)
- `application_test.csv.FLAG_DOCUMENT_16` (distinct non-null=1)
- `application_test.csv.FLAG_DOCUMENT_17` (distinct non-null=1)
- `application_test.csv.FLAG_DOCUMENT_19` (distinct non-null=1)
- `application_test.csv.FLAG_DOCUMENT_20` (distinct non-null=1)
- `application_test.csv.FLAG_DOCUMENT_21` (distinct non-null=1)
- `sample_submission.csv.TARGET` (distinct non-null=1)

### Text Columns with `XNA` / `XAP` / Empty Strings

- `application_test.csv.ORGANIZATION_TYPE`: 9,274 rows
- `application_train.csv.CODE_GENDER`: 4 rows
- `application_train.csv.ORGANIZATION_TYPE`: 55,374 rows
- `POS_CASH_balance.csv.NAME_CONTRACT_STATUS`: 2 rows
- `previous_application.csv.NAME_CONTRACT_TYPE`: 346 rows
- `previous_application.csv.NAME_CASH_LOAN_PURPOSE`: 1,600,579 rows
- `previous_application.csv.NAME_PAYMENT_TYPE`: 627,384 rows
- `previous_application.csv.CODE_REJECT_REASON`: 1,358,337 rows
- `previous_application.csv.NAME_CLIENT_TYPE`: 1,941 rows
- `previous_application.csv.NAME_GOODS_CATEGORY`: 950,809 rows
- `previous_application.csv.NAME_PORTFOLIO`: 372,230 rows
- `previous_application.csv.NAME_PRODUCT_TYPE`: 1,063,666 rows
- `previous_application.csv.NAME_SELLER_INDUSTRY`: 855,720 rows
- `previous_application.csv.NAME_YIELD_GROUP`: 517,215 rows

### Top 20 Highest-Missingness Columns

| Table | Column | Missing Count | Missing % |
| --- | --- | ---: | ---: |
| `previous_application.csv` | `RATE_INTEREST_PRIMARY` | 1,664,263 | 99.64% |
| `previous_application.csv` | `RATE_INTEREST_PRIVILEGED` | 1,664,263 | 99.64% |
| `bureau.csv` | `AMT_ANNUITY` | 1,226,791 | 71.47% |
| `application_train.csv` | `COMMONAREA_AVG` | 214,865 | 69.87% |
| `application_train.csv` | `COMMONAREA_MODE` | 214,865 | 69.87% |
| `application_train.csv` | `COMMONAREA_MEDI` | 214,865 | 69.87% |
| `application_train.csv` | `NONLIVINGAPARTMENTS_AVG` | 213,514 | 69.43% |
| `application_train.csv` | `NONLIVINGAPARTMENTS_MODE` | 213,514 | 69.43% |
| `application_train.csv` | `NONLIVINGAPARTMENTS_MEDI` | 213,514 | 69.43% |
| `application_test.csv` | `COMMONAREA_AVG` | 33,495 | 68.72% |
| `application_test.csv` | `COMMONAREA_MODE` | 33,495 | 68.72% |
| `application_test.csv` | `COMMONAREA_MEDI` | 33,495 | 68.72% |
| `application_test.csv` | `NONLIVINGAPARTMENTS_AVG` | 33,347 | 68.41% |
| `application_test.csv` | `NONLIVINGAPARTMENTS_MODE` | 33,347 | 68.41% |
| `application_test.csv` | `NONLIVINGAPARTMENTS_MEDI` | 33,347 | 68.41% |
| `application_train.csv` | `FONDKAPREMONT_MODE` | 210,295 | 68.39% |
| `application_train.csv` | `LIVINGAPARTMENTS_AVG` | 210,199 | 68.36% |
| `application_train.csv` | `LIVINGAPARTMENTS_MODE` | 210,199 | 68.36% |
| `application_train.csv` | `LIVINGAPARTMENTS_MEDI` | 210,199 | 68.36% |
| `application_train.csv` | `FLOORSMIN_AVG` | 208,642 | 67.85% |

### Date & Numeric Parsing Observations

- Time columns across all transactional/application tables (`DAYS_BIRTH`, `DAYS_EMPLOYED`, `DAYS_CREDIT`, `DAYS_INSTALMENT`, `MONTHS_BALANCE`, etc.) are stored as relative integer/float day or month offsets relative to the current application date, rather than calendar date strings.
- No columns are dropped automatically in Phase 1; cleaning and feature selection decisions belong to Phase 2.
