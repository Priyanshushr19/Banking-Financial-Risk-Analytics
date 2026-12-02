# Phase 2.1 — Independent Data Quality and Financial Logic Verification

**Audit Scope:** Independent verification of Phase 2 scripts (`src/cleaning/cleaning_config.py`, `src/cleaning/data_cleaning.py`, `src/cleaning/feature_engineering.py`), documentation (`reports/cleaning/cleaning_summary.md`, `feature_dictionary.csv`, `row_reconciliation.csv`), and all 7 processed Parquet files in `data/processed/` against the raw CSV files in `home-credit-default-risk/`.

**Audit Policy:** Read-only audit. Zero raw CSV files, Phase 2 scripts, or processed Parquet outputs were modified during verification.

---

## Executive Verdict Summary

| Check | Area | Verdict | Key Finding |
| --- | --- | --- | --- |
| **Check 1A** | Installment delay condition & sign convention | **PASS** | `DAYS_ENTRY_PAYMENT > DAYS_INSTALMENT` correctly identifies 993,629 late rows vs 7,927,113 early and 2,668,267 on-time rows. |
| **Check 1B** | Installment `average_days_late` naming & scope | **WARNING** | `AVG(DAYS_ENTRY_PAYMENT - DAYS_INSTALMENT)` mixes early (`<0`), on-time (`0`), and late (`>0`) payments (mean = `-8.76` days; 147,255 applicants with late payments still show `<= 0`). No late-only average exists. |
| **Check 1C** | Installment NULL `DAYS_ENTRY_PAYMENT` handling | **WARNING** | 2,583 NULL payment rows (1,075 applicants) are all past due (`DAYS_INSTALMENT` in `[-2908, -2]`; 2,555 with `AMT_INSTALMENT > 0`) and are excluded from both numerator and denominator of `late_payment_rate` and `underpayment_rate`. |
| **Check 1D** | Split / partial payments (`AMT_INSTALMENT` & underpayment) | **FAIL** | Row-level `SUM(AMT_INSTALMENT)` double-counts scheduled amounts and row-level `AMT_PAYMENT < AMT_INSTALMENT` creates false underpayments across **553,925 split obligations** (1,118,890 rows, 9.65% of train rows), of which **99.96%** (553,728) are fully paid at the obligation level. |
| **Check 2** | POS & Credit Card delinquency & utilization | **PASS** (with **WARNING**) | 0 NULLs in `SK_DPD`/`SK_DPD_DEF`; `AMT_CREDIT_LIMIT_ACTUAL > 0` properly guards utilization (869 zero-limit applicants left NULL). Minor warnings: POS/CC denominators use `COUNT(*)` instead of `COUNT(SK_DPD)`; 37,580 cardholders exceed 100% max utilization (up to 11.78x); 25,765 cardholders have NULL `total_cc_atm_drawings`. |
| **Check 3** | Data leakage & temporal boundary audit | **WARNING** | `TARGET` is excluded from features and `installments`/`POS`/`CC` are strictly `< 0`, `previous_application.DAYS_DECISION <= -1`, and `DAYS_LAST_DUE <= -2`. However, **17** `bureau_clean` rows have `DAYS_CREDIT_UPDATE > 0` (up to `+372` days after application), **484** at `= 0`, and `bureau_balance` has **345,670** train-matched rows at `MONTHS_BALANCE = 0`. |
| **Check 4** | Bureau aggregation & debt-to-credit ratio | **WARNING** | Status counts (`Active`, `Closed`, `Sold`, `Bad debt`) reconcile 100% (`0` mismatches). However, `bureau_overall_debt_to_credit_ratio` divides total non-negative debt by total `AMT_CREDIT_SUM` across **all** loans (including 917,733 Closed loans and 102,086 applicants with partial NULL debt), diluting active leverage. |
| **Check 5** | Independent 150-applicant reconciliation (seed=42) | **PASS** (with **WARNING**) | 100% exact match on `application_clean`, `pos_cash_features`, and `bureau_features`, and exact integer/rate match on `installment_features` and `credit_card_features`. 42 monetary `ROUND(..., 2)` cells differed by exactly `0.01` due to multi-threaded IEEE-754 `DOUBLE` summation landing on `.xx5` half-cent boundaries. |

**Overall Phase 2 Approval Recommendation:** **CONDITIONAL HOLD — REVISE BEFORE PHASE 3.**  
Fix the **FAIL** in Check 1D (aggregate installments to obligation grain before summing `AMT_INSTALMENT` and counting underpayments) and address the high-impact **WARNINGs** (clarify/split `average_days_late`, add active-only bureau debt ratio, track unpaid NULL installments, filter/flag `DAYS_CREDIT_UPDATE > 0`) before building Phase 3 SQL tables.

---

## 1. Tests Performed & Actual Formulas Verified

### Check 1: Installment Payment Calculations
- **Tests Performed:** Audited all **11,591,592** train-matched rows in `installments_payments.csv` against `installment_features.parquet` (291,643 applicants) using DuckDB:
  - Verified sign convention of `DAYS_ENTRY_PAYMENT` and `DAYS_INSTALMENT`.
  - Counted early (`< 0`), on-time (`= 0`), late (`> 0`), and `NULL` payment rows.
  - Inspected all `2,583` `NULL` `DAYS_ENTRY_PAYMENT` / `AMT_PAYMENT` rows (`DAYS_INSTALMENT` range and `AMT_INSTALMENT > 0` count).
  - Grouped by obligation key `(SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_VERSION, NUM_INSTALMENT_NUMBER)` to detect multi-payment splits and repeated `AMT_INSTALMENT` values.
  - Compared `AVG(diff)` across all valid rows vs `AVG(diff)` for `diff > 0` only.
- **Actual Formulas Found (`src/cleaning/feature_engineering.py`):**
  - `late_installment_count = COUNT(*) FILTER (WHERE DAYS_ENTRY_PAYMENT > DAYS_INSTALMENT)`
  - `late_payment_rate = late_installment_count / NULLIF(COUNT(DAYS_ENTRY_PAYMENT), 0)`
  - `average_days_late = ROUND(AVG(DAYS_ENTRY_PAYMENT - DAYS_INSTALMENT), 4)`
  - `average_days_past_due_pos = ROUND(AVG(GREATEST(DAYS_ENTRY_PAYMENT - DAYS_INSTALMENT, 0.0)), 4)`
  - `maximum_days_late = MAX(GREATEST(DAYS_ENTRY_PAYMENT - DAYS_INSTALMENT, 0.0))`
  - `total_payment_amount = ROUND(SUM(AMT_PAYMENT), 2)`
  - `total_scheduled_amount = ROUND(SUM(AMT_INSTALMENT), 2)`
  - `payment_to_scheduled_ratio = ROUND(SUM(AMT_PAYMENT) / NULLIF(SUM(AMT_INSTALMENT), 0.0), 6)`
  - `underpayment_count = COUNT(*) FILTER (WHERE AMT_PAYMENT IS NOT NULL AND AMT_INSTALMENT IS NOT NULL AND AMT_PAYMENT < AMT_INSTALMENT)`
  - `underpayment_rate = underpayment_count / NULLIF(COUNT(*) FILTER (WHERE AMT_PAYMENT IS NOT NULL AND AMT_INSTALMENT IS NOT NULL), 0)`
- **Observed Results:**
  - Early rows: **7,927,113** | On-time rows: **2,668,267** | Late rows: **993,629** | `NULL` payment rows: **2,583** (`1,075` applicants).
  - All `2,583` `NULL` payment rows have `DAYS_INSTALMENT` between `-2908` and `-2` days (`2,044` due >30 days ago; `2,555` have `AMT_INSTALMENT > 0`). Excluding them yields `NULL` `late_payment_rate` for `8` applicants and `NULL` `payment_to_scheduled_ratio` for `11` applicants.
  - Mean delay across all valid rows: **`-8.7581` days**; truncated DPD mean (`GREATEST(diff, 0)`): **`1.0727` days**; mean delay **among late payments only**: **`+12.5137` days**.
  - In `installment_features.parquet`, **283,267** of **291,643** applicants (`97.13%`) have `average_days_late < 0`, and **147,255** applicants with `late_installment_count > 0` still have `average_days_late <= 0`.
  - Out of **11,026,627** distinct installment obligations, **553,925** obligations (**1,118,890** rows) have multiple payment records with **identical `AMT_INSTALMENT`** repeated on every row (e.g., `SK_ID_PREV=2245689, inst=10` repeats `AMT_INSTALMENT = 17,626.05` twice while `AMT_PAYMENT = 3,424.725 + 14,201.325 = 17,626.05`). **553,728** of these **553,925** split obligations (`99.96%`) are actually fully paid at obligation level.

---

### Check 2: POS and Credit Card Delinquency
- **Tests Performed:** Checked NULL counts, negative counts, `SK_DPD_DEF <= SK_DPD` consistency, `AMT_CREDIT_LIMIT_ACTUAL` zeros/negatives/nulls, `AMT_BALANCE` negatives/over-limit rows, and `AMT_DRAWINGS_*` missingness in train-matched `POS_CASH_balance.csv` (8,543,375 rows) and `credit_card_balance.csv` (3,227,965 rows).
- **Actual Formulas Found (`src/cleaning/feature_engineering.py`):**
  - POS: `delinquency_rate = COUNT(*) FILTER (WHERE SK_DPD > 0) / COUNT(*)`, `maximum_dpd = MAX(SK_DPD)`, `maximum_dpd_def = MAX(SK_DPD_DEF)`.
  - Credit Card: `cc_delinquency_rate = COUNT(*) FILTER (WHERE SK_DPD > 0) / COUNT(*)`, `avg_credit_utilization = AVG(CASE WHEN AMT_CREDIT_LIMIT_ACTUAL > 0 THEN AMT_BALANCE / AMT_CREDIT_LIMIT_ACTUAL ELSE NULL END)`.
- **Observed Results:**
  - `SK_DPD` and `SK_DPD_DEF` have **0 `NULL`s** and **0 negative values** in both tables; `SK_DPD_DEF > SK_DPD` occurs in **0** rows.
  - `credit_card_balance.csv` has **629,562** zero-limit rows (`AMT_CREDIT_LIMIT_ACTUAL = 0`, of which **6,656** carry `AMT_BALANCE > 0`), **0** NULL limits, and **0** negative limits.
  - `credit_card_features.parquet` leaves **869** applicants with `0` valid-limit months as `NULL` `avg_credit_utilization` (never imputed to 0).
  - **1,953** valid-limit rows have negative `AMT_BALANCE` (producing **26** applicants with negative `avg_credit_utilization`), and **289,792** rows exceed their credit limit (**37,580** applicants with `max_credit_utilization > 1.0`, max = `11.7775`).
  - `AMT_DRAWINGS_ATM_CURRENT` is `NULL` in **605,754** rows (`18.77%`), resulting in **25,765** of **86,905** cardholders having `NULL` `total_cc_atm_drawings` (`AMT_DRAWINGS_CURRENT` has `0` NULLs).

---

### Check 3: Data Leakage & Temporal Boundary Audit
- **Tests Performed:** Audited exact counts of `= 0` and `> 0` relative day/month timestamps across `previous_application_clean.parquet`, `bureau_clean.parquet`, `installments_payments.csv`, `POS_CASH_balance.csv`, `credit_card_balance.csv`, and `bureau_balance.csv`.
- **Observed Temporal Boundaries (Train-Matched):**

| Table | Column | Rows `= 0` | Rows `> 0` | Max Value | Interpretation |
| --- | --- | ---: | ---: | ---: | --- |
| `previous_application_clean` | `DAYS_DECISION` | 0 | 0 | -1 | Strictly pre-application (PASS) |
| `previous_application_clean` | `DAYS_FIRST_DRAWING` | 0 | 0 | -2.0 | Strictly pre-application (PASS) |
| `previous_application_clean` | `DAYS_FIRST_DUE` | 0 | 0 | -2.0 | Strictly pre-application (PASS) |
| `previous_application_clean` | `DAYS_LAST_DUE_1ST_VERSION` | 600 | **194,538** | +2,389.0 | Scheduled original maturity at origination (known at `t < 0`, not outcome leakage, but positive offset) |
| `previous_application_clean` | `DAYS_LAST_DUE` | 0 | 0 | -2.0 | Strictly pre-application (PASS) |
| `previous_application_clean` | `DAYS_TERMINATION` | 0 | 0 | -2.0 | Strictly pre-application (PASS) |
| `bureau_clean` | `DAYS_CREDIT` | 4 | 0 | 0 | 4 accounts opened on application day `t=0` |
| `bureau_clean` | `DAYS_CREDIT_ENDDATE` | 746 | 513,371 | +31,199.0 | Scheduled maturity of active bureau credits (expected) |
| `bureau_clean` | `DAYS_ENDDATE_FACT` | 62 | 0 | 0.0 | Closed on or before application day `t=0` |
| `bureau_clean` | `DAYS_CREDIT_UPDATE` | **484** | **17** | **+372** | **17 rows updated AFTER current application date (time-boundary violation)** |
| `installments_payments` | `DAYS_INSTALMENT` / `DAYS_ENTRY_PAYMENT` | 0 / 0 | 0 / 0 | -1.0 / -1.0 | Strictly pre-application (PASS) |
| `POS_CASH_balance` | `MONTHS_BALANCE` | 0 | 0 | -1 | Strictly pre-application (PASS) |
| `credit_card_balance` | `MONTHS_BALANCE` | 0 | 0 | -1 | Strictly pre-application (PASS) |
| `bureau_balance` (matched) | `MONTHS_BALANCE` | **345,670** | 0 | 0 | Application-month snapshot (`MONTHS_BALANCE = 0`) |

---

### Check 4: Bureau Aggregation
- **Tests Performed:** Verified status totals, `NULL`/zero denominators, negative debt handling, `bureau_balance` `STATUS` mapping, and `AMT_CREDIT_SUM` vs `AMT_CREDIT_SUM_DEBT` alignment in `bureau_clean.parquet` (1,465,325 rows) and `bureau_features.parquet` (263,491 applicants).
- **Actual Formulas Found:**
  - `bureau_total_debt_nonneg = SUM(AMT_CREDIT_SUM_DEBT_NONNEG)` (where negative debt was clamped to `0.0`, preserving `NULL`s).
  - `bureau_overall_debt_to_credit_ratio = SUM(AMT_CREDIT_SUM_DEBT_NONNEG) / NULLIF(SUM(AMT_CREDIT_SUM), 0.0)`
  - `bb_worst_dpd_status_code = MAX(CAST(STATUS AS INTEGER))` over `STATUS IN ('0'..'5')` (`'C'` and `'X'` excluded).
- **Observed Results:**
  - `CREDIT_ACTIVE` counts: `Closed` (917,733), `Active` (541,919), `Sold` (5,653), `Bad debt` (20), `NULL` (0). Status sum mismatch in `bureau_features.parquet`: **0**.
  - **7,360** applicants have `NULL` `bureau_total_debt_nonneg`; **1,083** have `bureau_total_credit_sum = 0` or `NULL`; **8,337** have `NULL` `bureau_overall_debt_to_credit_ratio`.
  - **102,086** applicants (`38.74%` of bureau applicants) have a mix of loans with valid `AMT_CREDIT_SUM` and `NULL` `AMT_CREDIT_SUM_DEBT` (plus `917,733` Closed loans included in the denominator).
  - **171,260** applicants have `0` matched loans in `bureau_balance.csv` (`bb_total_months_observed = NULL`), and **2,375** applicants have only `'C'`/`'X'` statuses (`bb_worst_dpd_status_code = NULL`).

---

### Check 5: Independent 150-Applicant Reconciliation (`random.Random(42)`)
- **Method:** Selected 150 `SK_ID_CURR` deterministically from sorted `application_clean.parquet` using `random.Random(42)` and recomputed metrics directly from the 7 raw CSVs using independent DuckDB SQL.
- **Results:**
  - `application_clean.parquet`: **150 / 150** applicants across 4 metrics -> **0 discrepancies**.
  - `pos_cash_features.parquet`: **136 / 136** matched applicants across 6 metrics -> **0 discrepancies**.
  - `bureau_features.parquet`: **128 / 128** matched applicants across 8 metrics -> **0 discrepancies**.
  - `installment_features.parquet`: **138 / 138** matched applicants across 7 metrics -> **0** discrepancies on counts/rates/means; **17** rows on `total_payment_amount` and **21** rows on `total_scheduled_amount` differed by exactly `0.01` (`max_diff = 0.01`).
  - `credit_card_features.parquet`: **46 / 46** matched applicants across 7 metrics -> **0** discrepancies on counts/rates/maxes; **2** rows on `avg_cc_balance` and **2** rows on `total_cc_drawings` differed by exactly `0.01` (`max_diff = 0.01`).
- **Verified Root Cause of `0.01` Differences:** Inspection of exact unrounded sums (`printf('%.10f', SUM(...))`) confirms every single `0.01` discrepancy occurred at an exact **`.xx5` half-cent boundary** (e.g., `1103847.5250000001` vs `1103847.52`, `diff_from_unrounded = 0.005`), caused by non-associative parallel IEEE-754 `DOUBLE` summation order across 4 DuckDB threads before `ROUND(..., 2)`.

---

## 2. Issues Identified & Financial Interpretation Risks

1. **[FAIL] Split-Installment Double-Counting (`installment_features.parquet`)**
   - *Risk:* Analysts or dashboards using `total_scheduled_amount`, `payment_to_scheduled_ratio`, `underpayment_count`, or `underpayment_rate` will falsely classify **553,728** fully paid split installments as underpaid, overstate scheduled installment exposure by duplicating `AMT_INSTALMENT` across partial-payment rows, and depress `payment_to_scheduled_ratio` (e.g., showing 50% repaid when 100% was paid).
2. **[WARNING] Misleading `average_days_late` Naming (`installment_features.parquet`)**
   - *Risk:* Showing negative values (e.g., `-8.76` days) under a label named `average_days_late` confuses stakeholders into thinking chronically late borrowers were never late (147,255 applicants with late payments have `average_days_late <= 0`).
3. **[WARNING] Unpaid `NULL` Installments Excluded From Rates (`installment_features.parquet`)**
   - *Risk:* The 2,583 past-due installments with `DAYS_ENTRY_PAYMENT IS NULL` and `AMT_PAYMENT IS NULL` represent probable missed payments, not missing metadata. Dropping them from the rate denominator understates delinquency for those 1,075 applicants.
4. **[WARNING] Active vs. Closed Dilution in `bureau_overall_debt_to_credit_ratio` (`bureau_features.parquet`)**
   - *Risk:* Dividing by `SUM(AMT_CREDIT_SUM)` across closed and null-debt accounts makes active borrowers with heavy current debt look deceptively low-leveraged if they had large paid-off mortgages/loans in the past.
5. **[WARNING] Post-Application `DAYS_CREDIT_UPDATE > 0` (`bureau_clean.parquet`) & `MONTHS_BALANCE = 0` (`bureau_balance.csv`)**
   - *Risk:* 17 bureau records show `DAYS_CREDIT_UPDATE` up to `+372` days after application (possible snapshot refresh leakage). Additionally, `345,670` `bureau_balance` rows sit at `MONTHS_BALANCE = 0` (month of application).
6. **[WARNING] Fragile `COUNT(*)` Denominators in POS/CC & `DOUBLE` Rounding Jitter**
   - *Risk:* While `SK_DPD` currently has 0 NULLs, `COUNT(*)` would miscount missing DPD as zero if future batches have NULLs. Also, premature `ROUND(..., 2)` on `DOUBLE` sums introduces `0.01` half-cent drift across thread counts.

---

## 3. Recommended Corrections (For Revision Before Phase 3)

1. **Fix Check 1D (Required):** Aggregate `installments_payments` to obligation grain `(SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_VERSION, NUM_INSTALMENT_NUMBER)` using `MAX(AMT_INSTALMENT)` and `SUM(AMT_PAYMENT)` before computing `total_scheduled_amount`, `payment_to_scheduled_ratio`, `underpayment_count`, `underpayment_rate`, and `total_underpayment_amount`. Retain row-level timing (`DAYS_ENTRY_PAYMENT - DAYS_INSTALMENT`) or compute max/weighted delay per obligation.
2. **Rename & Split `average_days_late`:** Rename `average_days_late` -> `avg_payment_timing_offset_days`, keep `average_days_past_due_pos` (`avg_dpd_all_installments`), and add `avg_days_late_when_late` (`AVG(DAYS_ENTRY_PAYMENT - DAYS_INSTALMENT) FILTER (WHERE DAYS_ENTRY_PAYMENT > DAYS_INSTALMENT)`).
3. **Explicitly Account for Unpaid Installments:** Add `unpaid_or_missing_rate` and document/offer a conservative delinquency rate treating past-due `DAYS_ENTRY_PAYMENT IS NULL` (`AMT_INSTALMENT > 0`) as missed/unpaid.
4. **Upgrade Bureau Leverage Metrics:** Keep `bureau_overall_debt_to_credit_ratio` as a total-history reference, and add `bureau_active_debt_to_credit_ratio` restricted to `CREDIT_ACTIVE = 'Active' AND AMT_CREDIT_SUM > 0 AND AMT_CREDIT_SUM_DEBT IS NOT NULL`.
5. **Harden Temporal & Numeric Precision:** Flag/exclude the 17 `bureau` records with `DAYS_CREDIT_UPDATE > 0` in strict application-time views; change POS/CC delinquency rate denominators from `COUNT(*)` to `NULLIF(COUNT(SK_DPD), 0)`; cast monetary sums to `DECIMAL(18, 4)` before rounding (or store full `DOUBLE` precision).

---

## 4. Final Phase 2 Approval Recommendation

**Decision:** **Do NOT proceed to Phase 3 yet (Conditional Hold).**  
Apply the Check 1D obligation-grain fix and the Check 1B/Check 4 corrections to `src/cleaning/feature_engineering.py`, re-run `src/cleaning/run_phase2.py`, and confirm 0 FAILs before loading tables into the Phase 3 analytical database.

---

## Phase 2.2 Remediation Status (Updated Post-Fix)

All Phase 2.1 FAIL and high-priority WARNING items were remediated in Phase 2.2 across `src/cleaning/cleaning_config.py`, `src/cleaning/data_cleaning.py`, `src/cleaning/feature_engineering.py`, and `src/cleaning/run_phase2.py`. See `reports/cleaning/phase2_final_qa.md` for full re-validation results and final Phase 3 approval.
