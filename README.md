# Banking & Financial Risk Analytics — Loan Portfolio and Credit Risk Intelligence Platform

A portfolio analytics project built on the **Home Credit Default Risk** dataset to evaluate borrower creditworthiness, loan portfolio health, repayment behavior, and default risk.

> **Raw Data Policy:** Original CSV files reside in `../home-credit-default-risk/` and are treated as an immutable raw data source (never modified, renamed, moved, or overwritten).

## Project Structure

```text
Banking-Credit-Risk-Analytics/
├── data/
│   ├── raw/            # Reserved for approved raw/selected data links or snapshots
│   ├── processed/      # Cleaned and transformed datasets (Phase 2+)
│   └── database/       # Analytical database files (Phase 2+)
├── notebooks/          # Exploratory analysis notebooks
├── src/
│   ├── audit/          # Phase 1: Dataset audit and quality investigation scripts
│   ├── cleaning/       # Phase 2+: Data cleaning and standardization
│   ├── analysis/       # Risk analytics and KPI computations
│   └── visualization/  # Charts and visual reporting helpers
├── sql/                # Analytical SQL queries (Phase 2+)
├── dashboard/          # BI / dashboard assets (Phase 3+)
├── reports/
│   └── audit/          # Generated Phase 1 audit reports (CSV & Markdown)
├── docs/               # Project documentation and data dictionaries
├── tests/              # Automated data and pipeline tests
├── README.md
└── requirements.txt
```

## Phase 1: Dataset Audit

Run the reproducible dataset audit from `Banking-Credit-Risk-Analytics/`:

```bash
python src/audit/dataset_audit.py
```

Optional arguments:

```bash
python src/audit/dataset_audit.py --input-dir ../home-credit-default-risk --output-dir reports/audit
```

### Generated Audit Outputs (`reports/audit/`)

- `dataset_overview.csv` — File size, row/column counts, duplicate counts, candidate keys, and memory-efficient profile per CSV
- `missing_values_report.csv` — Missing count and percentage per column across all tables
- `data_types_report.csv` — Column data types, distinct counts, numeric min/max/anomalies, and potential parsing issues
- `duplicate_report.csv` — Exact full-row duplicates and key-level uniqueness checks
- `relationship_report.csv` — Verified primary keys, foreign keys (`SK_ID_CURR`, `SK_ID_BUREAU`, `SK_ID_PREV`), join cardinalities, and match rates
- `target_distribution.csv` — `TARGET` class distribution and imbalance metrics in `application_train.csv`
- `dataset_audit_summary.md` — Comprehensive audit summary, data quality findings, and dataset selection recommendations
