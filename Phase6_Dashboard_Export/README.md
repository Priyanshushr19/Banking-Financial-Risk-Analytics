# Phase 6 — Dashboard Data Export (`Phase6_Dashboard_Export`)

Compact, validated, applicant-level and bureau credit-type Parquet exports generated from `data/database/credit_risk.duckdb` (read-only) and corrected Phase 2.2 obligation-level installment timing (`home-credit-default-risk/installments_payments.csv`) to enhance the 7-page Banking & Credit Risk Intelligence Dashboard.

> **Immutability Guarantee:** Raw CSV files, approved Phase 2 Parquet files, `credit_risk.duckdb`, Phase 4 SQL scripts, Phase 5 outputs, and existing `dashboard/` assets were not modified.

## 1. Exported Files

| File | Description | Rows | Cols | Size (MB) |
| --- | --- | ---: | ---: | ---: |
| `dashboard_applicants.parquet` | Main applicant spine (72 base cols + 13 derived cols; ZSTD Parquet) | 307,511 | 85 | 27.18 |
| `dashboard_bureau_credit_types.parquet` | Strict pre-application bureau companion table (`IS_STRICT_PRE_APP_BUREAU = 1`) | 459,183 | 12 | 4.28 |
| `dashboard_data_dictionary.csv` | Complete column dictionary (9 required metadata fields + `table_name`) | 97 | 10 | — |
| `dashboard_segment_definitions.json` | Canonical band thresholds, null rules, aliases, and cross-phase mappings | — | — | — |
| `dashboard_export_validation.csv` | Automated Step 4–9 reconciliation & data-layer filter test results | 51 | 6 | — |
| `dashboard_export_manifest.json` | File sizes, SHA-256 checksums, DuckDB version, source DB checksum, validation summary | — | — | — |
| `export_dashboard_data.py` | Reproducible read-only export, validation, and packaging script | — | — | — |
| `README.md` | Dashboard integration & grain safety guide | — | — | — |

## 2. Critical Join & Grain Rules for Dashboard Integration

1. **Applicant Spine (`dashboard_applicants.parquet`):** Strictly 1 row per `SK_ID_CURR` (`307,511` unique keys, `0` nulls, `0` duplicates). Safe for all direct filtering, KPI cards, decile curves, trajectory charts, and 2D risk matrices.
2. **Bureau Credit Types Companion (`dashboard_bureau_credit_types.parquet`):** Grain is `(SK_ID_CURR, CREDIT_TYPE)` (`459,183` rows across `263,475` distinct borrowers). **Never direct-join this table into `dashboard_applicants.parquet` without filtering to a single `CREDIT_TYPE` or pre-aggregating by `SK_ID_CURR`**, otherwise applicant-level `TARGET` counts and credit sums will multiply.
3. **Alias Reuse (`installment_behavior_tier`):** Verified 1:1 identical across all `307,511` applicants to `repayment_behavior_tier`. Reused `repayment_behavior_tier` directly without storing a duplicate column.
4. **External Score Deciles (`external_score_decile`):** Computed full-portfolio using Phase 4 `A8_2` `NTILE(10) OVER (ORDER BY EXT_SOURCE_MEAN ASC, SK_ID_CURR ASC)` (`307,339` scored rows; `172` NULL preserved). Boundary ties at `4|5`, `6|7`, `7|8`, `9|10` cause a 1–2 row shift vs Phase 5 `pd.qcut(10)` with identical default counts.
5. **Installment Obligation Timing (Step 3E):** Across `291,643` installment applicants, `early_installment_count` (`7,405,789`) + `on_time_installment_count` (`2,661,158`) + `late_installment_count` (`954,476`) sums identically to `timing_eligible_installment_count` (`11,021,423`) and `fully_paid_installments_count` (`0` mismatches). Missing history (`15,868` applicants) remains `NULL`.

## 3. Verified Validation Summary

- **Checks Executed:** `51 / 51 PASS` (`0 FAIL`)
- **Portfolio Baseline:** `307,511` applicants, `24,825` defaults (`8.0729%`), `184,207,084,195.5` total requested credit.
- **2D Interaction Matrices:** All `5` matrices (`ExternalScore_x_Repayment`, `BureauLeverage_x_ActiveCount`, `CCUtil_x_InstallmentTier`, `Income_x_Affordability`, `PrevOutcome_x_ExternalScore`) match Phase 5 `interactions_detailed.csv` across all `108` cells with `0` count and `0` default discrepancies.

## 4. Reproducibility

```bash
python Phase6_Dashboard_Export/export_dashboard_data.py
```
