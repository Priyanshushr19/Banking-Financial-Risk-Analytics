# Phase 5 Execution & Validation Summary

- **Total Pipeline Runtime:** 43.82 seconds
- **Data Sources (Read-Only):** `data/database/credit_risk.duckdb`, `data/processed/*.parquet`
- **Generated Result CSVs:** 9 files under `reports/analysis/phase5/results/`
- **Generated Charts:** 10 PNG files under `reports/analysis/phase5/charts/`
- **Validation Checks Passed:** 8/8

## 1. Execution Steps

| Step | Script / Function | Status | Time (s) | Output Summary |
| --- | --- | --- | ---: | --- |
| Step 2: Python EDA | `eda_analysis.py` | **SUCCESS** | 2.51 | 25 numeric features, 107 categorical rows |
| Step 3: Hypothesis Testing & BH-FDR | `hypothesis_testing.py` | **SUCCESS** | 4.39 | 31 tests corrected via BH-FDR |
| Steps 4, 5 & 9: Reconciliation, Interactions & QA | `reconciliation_and_interactions.py` | **SUCCESS** | 8.16 | 71 SQL-vs-Python segments, 108 interaction cells, 8/8 QA PASS |
| Step 6: Visualizations | `visualizations.py` | **SUCCESS** | 28.76 | 10 charts saved to reports/analysis/phase5/charts/ |

## 2. Software Environment

| Package | Version |
| --- | --- |
| `python` | `3.13.1` |
| `numpy` | `2.4.6` |
| `pandas` | `3.0.3` |
| `duckdb` | `2.0.1` |
| `scipy` | `1.18.1` |
| `statsmodels` | `0.15.0` |
| `matplotlib` | `3.10.9` |
| `seaborn` | `0.13.2` |
| `pyarrow` | `26.0.1` |

## 3. Statistical Tests Summary

- **Categorical Chi-Square + Cramér's V:** 13 tests (13 significant at BH-FDR < 0.05; Monte Carlo verification applied whenever Cochran's expected-cell rule was violated).
- **Numerical Mann–Whitney U + Welch's t-test:** 18 features tested (16 significant at BH-FDR < 0.05; rank-biserial r and Cohen's d reported alongside 95% CIs).
- **Multiple Testing Correction:** Benjamini–Hochberg FDR (`alpha = 0.05`) applied jointly across all 31 primary hypothesis tests.

## 4. Phase 4 SQL vs. Phase 5 Python Reconciliation

- **Total Segments Compared:** 71 across 6 Phase 4 findings.
- **Exact Matches (0 applicant & 0 default difference):** 64 / 71 segments (100% exact on Findings 2–6).
- **Methodological Boundary Nuance:** 7 decile cells in `1_ExtScore_Deciles` differed by a small number of tied boundary rows because Pandas `pd.qcut` keeps identical `EXT_SOURCE_MEAN` values in the same quantile bin whereas SQL `NTILE(10)` enforces strict row-count equality across ties.

## 5. Step 9 Independent Validation Results

| Validation Check | Status | Detail |
| --- | --- | --- |
| Reconcile total applicants & TARGET vs Phase 3 | **PASS** | rows=307,511, unique_id=307,511, defaults=24,825 |
| Unique SK_ID_CURR & 0 orphans in inst | **PASS** | dups=0, orphans=0 |
| Unique SK_ID_CURR & 0 orphans in pos | **PASS** | dups=0, orphans=0 |
| Unique SK_ID_CURR & 0 orphans in cc | **PASS** | dups=0, orphans=0 |
| Unique SK_ID_CURR & 0 orphans in bur | **PASS** | dups=0, orphans=0 |
| SQL vs Python exact match on Findings 2-6 | **PASS** | compared=61 segments, mismatches=0 |
| ExtScore deciles total scored = 307,339 | **PASS** | sum across 10 deciles = 307,339 |
| BH-FDR p-values bounded in [0, 1] | **PASS** | cat_tests=13, num_tests=18 |

## 6. Generated CSV Files (`reports/analysis/phase5/results/`)

- `eda_categorical_summary.csv` (8,978 bytes)
- `eda_numeric_distributions.csv` (2,721 bytes)
- `eda_target_summary.csv` (498 bytes)
- `interactions_detailed.csv` (11,023 bytes)
- `phase5_validation_checks.csv` (615 bytes)
- `reconcile_phase4_comparison.csv` (9,051 bytes)
- `stats_categorical_tests.csv` (2,535 bytes)
- `stats_multiple_testing_summary.csv` (4,272 bytes)
- `stats_numerical_tests.csv` (4,777 bytes)

## 7. Generated Charts (`reports/analysis/phase5/charts/`)

- `01_target_distribution.png` (210,910 bytes)
- `02_numeric_distributions.png` (555,133 bytes)
- `03_risk_variables_boxplots.png` (225,425 bytes)
- `04_ext_score_deciles.png` (275,754 bytes)
- `05_cc_utilization_vs_target.png` (242,064 bytes)
- `06_repayment_behavior_vs_target.png` (218,642 bytes)
- `07_bureau_leverage_vs_target.png` (238,681 bytes)
- `08_prev_app_trajectories.png` (257,588 bytes)
- `09_combined_risk_matrix_heatmap.png` (461,925 bytes)
- `10_correlation_heatmap.png` (489,350 bytes)

## 8. Known Limitations

- Observational data reflects historical Home Credit underwriting and sampling; statistical significance with large N (`N > 86,000` to `307,511`) does not imply practical importance or causality.
- Pairwise correlations (Chart 10) operate over different eligible populations (`N = 86,905` for credit card vs `307,511` for application attributes).
