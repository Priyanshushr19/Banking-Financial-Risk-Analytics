# Phase 2.2 — Final QA Validation Report

**Validation Scope:** Complete independent verification of Phase 2.2 financial logic corrections, data quality assertions, temporal leakage controls, and raw-to-Parquet reconciliation across all 7 files in `data/processed/` and all documentation in `reports/cleaning/`.

**Backup Location (Pre-Fix Snapshot):** `C:\Users\priya\.gemini\antigravity\brain\6a2d6954-8bda-4584-82e4-b4bd5cb48bf3\scratch\phase2_backup\`

---

## 1. Check-by-Check Classification

| # | Validation Check | Verdict | Verified Evidence & Results |
| --- | --- | --- | --- |
| **1** | Phase 2 core assertions (`run_phase2.py`) | **PASS** | All assertions passed in 116.27s: 307,511 `application_clean` rows, unique primary keys across all 7 Parquet tables, 0 orphan `SK_ID_CURR`, `TARGET` unchanged (`282,686` zeros / `24,825` ones / `0` NULLs). |
| **2** | Split-payment & obligation reconciliation | **PASS** | 11,591,592 train rows rolled up to **11,026,627** obligations (`0` `AMT_INSTALMENT` or `DAYS_INSTALMENT` inconsistencies; `553,925` split obligations). `fully_paid` (11,021,423) + `partially_paid` (2,621) + `unpaid_null` (2,583) = `11,026,627`. False split-payment underpayments eliminated (e.g., `SK_ID_CURR` `166924` & `189748` now show `payment_to_scheduled_ratio = 1.0000` and `underpayment_count = 0`). |
| **3** | Payment timing & unpaid/missing obligation separation | **PASS** | Renamed `average_days_late` -> `avg_payment_timing_offset_days` (mean across applicants = `-10.3216` days); added `avg_days_late_when_late` (mean = `+14.6395` days, `0` non-positive values) and `max_days_late_when_late` (NULL for 136,708 never-late applicants); added `unpaid_or_missing_rate` keeping the 2,583 unpaid NULL obligations separate from late-but-fully-paid obligations (954,476). |
| **4** | POS & credit card DPD denominators & utilization | **PASS** | `delinquency_rate`, `delinquency_def_rate`, `cc_delinquency_rate`, and `cc_delinquency_def_rate` use `NULLIF(COUNT(SK_DPD), 0)` / `NULLIF(COUNT(SK_DPD_DEF), 0)` (`0` mismatches across 289,444 POS and 86,905 CC applicants). `credit_card_features.parquet` retains uncapped utilization (`37,580` cardholders > 1.0), leaves `869` zero-limit cardholders as `NULL`, and preserves `NULL` `total_cc_atm_drawings` (`25,765` cardholders; all `605,754` NULL ATM rows have `AMT_DRAWINGS_CURRENT = 0`). |
| **5** | Temporal leakage controls | **PASS** | `bureau_clean.parquet` retains all 1,465,325 train rows with explicit flags (`17` post-app `DAYS_CREDIT_UPDATE > 0`, `487` time-zero rows). `bureau_features.parquet` strictly enforces `IS_STRICT_PRE_APP_BUREAU = 1` (`1,464,821` credits across `263,475` applicants; `0` rows with `bureau_most_recent_credit_days >= 0`) and `bureau_balance.MONTHS_BALANCE < 0` (`14,353,734` rows across `519,714` loans; `345,425` `MONTHS_BALANCE = 0` rows excluded). |
| **6** | Bureau active vs. overall debt-to-credit ratio | **PASS** (with **WARNING** on data completeness) | Added `bureau_active_debt_to_credit_ratio` (`Active` loans with `AMT_CREDIT_SUM > 0` and non-null debt; valid for `202,899` of `217,097` active-credit applicants; mean = `0.6005` vs overall diluted mean = `0.2910`). Warning reflects inherent source completeness (`46,429` applicants have an active loan with `NULL` debt; `24,783` have an active loan with `<= 0` or `NULL` credit sum — not imputed to zero). |
| **7** | Monetary precision (`DECIMAL(18,4)`) | **PASS** | Monetary aggregations cast to `DECIMAL(18,4)` and stored as unrounded `DOUBLE`, completely eliminating the 42 `.xx5` half-cent rounding discrepancies observed in Phase 2.1. |
| **8** | Independent 150-applicant reconciliation (`seed=42`) | **PASS** | Independently recomputed metrics from raw CSVs across all 5 applicant-level tables (`150` app, `138` installments, `136` POS, `46` CC, `128` bureau) at tolerance **`1e-6`**: **0 discrepancies** remaining. |

---

## 2. Final Processed Inventory (`data/processed/`)

| Output File | Final Rows | Columns | Size (MB) | Primary Key |
| --- | ---: | ---: | ---: | --- |
| `application_clean.parquet` | 307,511 | 133 | 24.53 | `SK_ID_CURR` |
| `bureau_clean.parquet` | 1,465,325 | 29 | 29.21 | `SK_ID_BUREAU` |
| `previous_application_clean.parquet` | 1,413,701 | 44 | 48.89 | `SK_ID_PREV` |
| `installment_features.parquet` | 291,643 | 24 | 8.41 | `SK_ID_CURR` |
| `pos_cash_features.parquet` | 289,444 | 16 | 3.20 | `SK_ID_CURR` |
| `credit_card_features.parquet` | 86,905 | 21 | 3.27 | `SK_ID_CURR` |
| `bureau_features.parquet` | 263,475 | 26 | 9.32 | `SK_ID_CURR` |
| **Total** | **4,118,004** | **293** | **126.83** | — |

---

## 3. Change & Exclusion Summary

- **Corrected / Updated / Newly Added Features:** **23** feature updates/additions across Phase 2.2:
  - `bureau_clean.parquet` (+3 temporal flags: `FLAG_POST_APPLICATION_UPDATE`, `FLAG_TIME_ZERO_BUREAU`, `IS_STRICT_PRE_APP_BUREAU`; +1 unrounded `BUREAU_DEBT_TO_CREDIT_RATIO`).
  - `installment_features.parquet` (1 renamed: `avg_payment_timing_offset_days`; 9 new obligation/timing columns: `raw_payment_transactions_count`, `split_installment_count`, `fully_paid_installments_count`, `partially_paid_installments_count`, `unpaid_or_missing_installments_count`, `overpaid_installments_count`, `unpaid_or_missing_rate`, `avg_days_late_when_late`, `max_days_late_when_late`; plus obligation-grain & `DECIMAL(18,4)` fixes to `total_installments`, `paid_installments_count`, `late_installment_count`, `late_payment_rate`, `total_scheduled_amount`, `total_payment_amount`, `payment_to_scheduled_ratio`, `underpayment_count`, `underpayment_rate`, `total_underpayment_amount`).
  - `pos_cash_features.parquet` (+3 valid DPD columns: `valid_dpd_records_count`, `valid_dpd_def_records_count`, `delinquency_def_rate`; updated `delinquency_rate` denominator).
  - `credit_card_features.parquet` (+4 valid DPD columns: `valid_cc_dpd_months_count`, `valid_cc_dpd_def_months_count`, `cc_delinquent_def_months`, `cc_delinquency_def_rate`; updated `cc_delinquency_rate` denominator & `DECIMAL(18,4)` sums).
  - `bureau_features.parquet` (+5 active-leverage & completeness columns: `bureau_active_valid_debt_nonneg`, `bureau_active_valid_credit_sum`, `bureau_active_debt_to_credit_ratio`, `bureau_active_incomplete_debt_count`, `bureau_active_invalid_sum_count`; strict pre-application filtering & `DECIMAL(18,4)` sums).
- **Excluded Temporal Records (Application-Time Features Only):**
  - `bureau.csv` -> `bureau_features.parquet`: **504** train-matched records excluded (`17` post-application `DAYS_CREDIT_UPDATE > 0` + `487` contemporaneous `t = 0` records), removing `16` applicants who had no strictly pre-application bureau records (`263,491` -> `263,475`).
  - `bureau_balance.csv` -> `bureau_features.parquet`: **345,425** contemporaneous `MONTHS_BALANCE = 0` rows (for strict pre-app bureau loans) excluded, leaving **14,353,734** strictly pre-application rows (`MONTHS_BALANCE < 0`) across `519,714` bureau loans.
- **Remaining Discrepancies:** **0** discrepancies across all independent reconciliation checks (tolerance `1e-6`).

---

## 4. Final Phase 3 Readiness Verdict

**APPROVED — READY FOR PHASE 3 (Database Architecture & Analytical SQL).**  
All financial-logic defects from Phase 2.1 are resolved, monetary precision is exact, temporal leakage boundaries are strictly enforced, and 100% of independent raw-to-Parquet reconciliation checks pass with zero discrepancies.
