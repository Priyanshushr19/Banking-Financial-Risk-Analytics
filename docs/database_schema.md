# Database Schema Documentation — `credit_risk.duckdb`

**Database File:** `Banking-Credit-Risk-Analytics/data/database/credit_risk.duckdb`  
**Size:** 367.26 MB  
**Engine:** DuckDB (Analytical Columnar RDBMS)

---

## 1. Architecture Overview (Plain English)

The database is organized around the **loan applicant (`SK_ID_CURR`)** using a clean **hub-and-spoke analytical schema** that separates raw/cleaned account-level history from pre-aggregated borrower behavioral summaries:

1. **Domain A — Main Applicant Hub (`fact_applications`):** One row per labeled loan application (`307,511` rows). Holds borrower demographics, income, contract terms, external scores (`EXT_SOURCE_*`), affordability ratios, and the default outcome (`TARGET`).
2. **Domain B — External Bureau Credit History (`fact_bureau_accounts`, `agg_bureau_behavior`):**
   - `fact_bureau_accounts`: Account-level external credit bureau loans (`1,465,325` rows, 1 row per `SK_ID_BUREAU`) with temporal-boundary and anomaly flags.
   - `agg_bureau_behavior`: Strict pre-application applicant-level rollup (`263,475` rows, 1 row per `SK_ID_CURR`) combining pre-application bureau loans with `bureau_balance` (`MONTHS_BALANCE < 0`) delinquency summaries and active debt-to-credit leverage.
3. **Domain C — Previous Home Credit Applications (`fact_previous_applications`):** Application-level prior Home Credit loan requests (`1,413,701` rows, 1 row per `SK_ID_PREV`) covering approved, refused, canceled, and unused offers.
4. **Domain D — Historical Repayment Behavior (`agg_installment_behavior`):** Obligation-grain installment payment rollup at the applicant level (`291,643` rows, 1 row per `SK_ID_CURR`), capturing split payments, true underpayments, unpaid missing obligations, and chronological payment delay metrics.
5. **Domain E — POS & Credit Card Behavior (`agg_pos_behavior`, `agg_credit_card_behavior`):**
   - `agg_pos_behavior`: Monthly POS & cash loan delinquency metrics rolled up to applicant level (`289,444` rows).
   - `agg_credit_card_behavior`: Revolving credit card utilization, cash-advance drawings, and delinquency metrics rolled up to applicant level (`86,905` rows).

No unnecessary dimension tables were created because categorical attributes (contract type, income type, education, occupation, bureau status) are low-cardinality descriptive attributes stored directly in DuckDB's dictionary-encoded columnar format.

---

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    fact_applications {
        BIGINT SK_ID_CURR PK
        BIGINT TARGET
        VARCHAR NAME_CONTRACT_TYPE
        DOUBLE AMT_INCOME_TOTAL
        DOUBLE AMT_CREDIT
        DOUBLE EXT_SOURCE_MEAN
    }

    fact_bureau_accounts {
        BIGINT SK_ID_BUREAU PK
        BIGINT SK_ID_CURR FK
        VARCHAR CREDIT_ACTIVE
        DOUBLE AMT_CREDIT_SUM
        DOUBLE AMT_CREDIT_SUM_DEBT_NONNEG
        INTEGER IS_STRICT_PRE_APP_BUREAU
    }

    fact_previous_applications {
        BIGINT SK_ID_PREV PK
        BIGINT SK_ID_CURR FK
        VARCHAR NAME_CONTRACT_STATUS
        DOUBLE AMT_APPLICATION
        DOUBLE AMT_CREDIT
        BIGINT DAYS_DECISION
    }

    agg_bureau_behavior {
        BIGINT SK_ID_CURR PK, FK
        BIGINT bureau_total_credits
        BIGINT bureau_active_credits
        DOUBLE bureau_active_debt_to_credit_ratio
        INTEGER bb_worst_dpd_status_code
    }

    agg_installment_behavior {
        BIGINT SK_ID_CURR PK, FK
        BIGINT total_installments
        DOUBLE late_payment_rate
        DOUBLE avg_days_late_when_late
        BIGINT underpayment_count
    }

    agg_pos_behavior {
        BIGINT SK_ID_CURR PK, FK
        BIGINT total_pos_records
        BIGINT maximum_dpd
        DOUBLE delinquency_rate
    }

    agg_credit_card_behavior {
        BIGINT SK_ID_CURR PK, FK
        BIGINT total_cc_months
        DOUBLE avg_credit_utilization
        DOUBLE cc_delinquency_rate
    }

    fact_applications ||--o{ fact_bureau_accounts : "1 to many (85.69%)"
    fact_applications ||--o{ fact_previous_applications : "1 to many (94.65%)"
    fact_applications ||--o| agg_bureau_behavior : "0 or 1 (85.68%)"
    fact_applications ||--o| agg_installment_behavior : "0 or 1 (94.84%)"
    fact_applications ||--o| agg_pos_behavior : "0 or 1 (94.12%)"
    fact_applications ||--o| agg_credit_card_behavior : "0 or 1 (28.26%)"
```

---

## 3. Physical Tables & Grain

| Table Name | Logical Domain | Rows | Cols | Grain | Primary Key | Foreign Key |
| --- | --- | ---: | ---: | --- | --- | --- |
| `fact_applications` | A: Main Applicant | 307,511 | 133 | 1 row per current loan application | `SK_ID_CURR` | — |
| `fact_bureau_accounts` | B: External Bureau | 1,465,325 | 29 | 1 row per external bureau credit line | `SK_ID_BUREAU` | `SK_ID_CURR` |
| `fact_previous_applications` | C: Prior Home Credit | 1,413,701 | 44 | 1 row per prior Home Credit application | `SK_ID_PREV` | `SK_ID_CURR` |
| `agg_bureau_behavior` | B: External Bureau Summary | 263,475 | 26 | At most 1 row per applicant (strict pre-app) | `SK_ID_CURR` | `SK_ID_CURR` |
| `agg_installment_behavior` | D: Repayment Behavior | 291,643 | 24 | At most 1 row per applicant | `SK_ID_CURR` | `SK_ID_CURR` |
| `agg_pos_behavior` | E: POS / Cash Behavior | 289,444 | 16 | At most 1 row per applicant | `SK_ID_CURR` | `SK_ID_CURR` |
| `agg_credit_card_behavior` | E: Credit Card Behavior | 86,905 | 21 | At most 1 row per applicant | `SK_ID_CURR` | `SK_ID_CURR` |

---

## 4. Indexing Strategy

- **Primary Key ART Indexes (Automatic):** DuckDB builds ART indexes on every declared `PRIMARY KEY` (`SK_ID_CURR`, `SK_ID_BUREAU`, `SK_ID_PREV`), enforcing uniqueness at load time and accelerating PK joins.
- **Secondary ART Indexes (Justified 1:N Foreign Keys):**
  - `idx_bureau_sk_id_curr` on `fact_bureau_accounts(SK_ID_CURR)`
  - `idx_prev_app_sk_id_curr` on `fact_previous_applications(SK_ID_CURR)`
  - These accelerate borrower-level drill-downs and selective point lookups (`Q6: 12.37 ms`).
- **Omitted Low-Cardinality Indexes:** No indexes were placed on flags or status strings (`TARGET`, `CREDIT_ACTIVE`, `NAME_CONTRACT_STATUS`) because DuckDB's columnar zonemaps and vectorized scans outperform secondary ART indexes on broad analytical aggregations.

---

## 5. Reusable Analytical Views (All 307,511 Applicants, Zero Row Multiplication)

| View Name | Business Meaning | Grain |
| --- | --- | --- |
| `vw_application_risk_overview` | Core applicant demographics, contract terms, affordability ratios, external credit scores, and default flag (`TARGET`). | `SK_ID_CURR` (307,511) |
| `vw_borrower_credit_profile` | Unified 360-degree borrower view combining `fact_applications` (`LEFT JOIN`) with bureau summary, prior application approval/refusal counts, installment discipline, POS DPD, and credit card utilization, plus explicit history presence flags. | `SK_ID_CURR` (307,511) |
| `vw_repayment_behavior` | Focused historical repayment discipline & delinquency view covering installment obligations (fully/partially/unpaid, timing offset, late-only delay), POS DPD, and credit card DPD & utilization. | `SK_ID_CURR` (307,511) |
| `vw_credit_exposure` | External bureau debt, overdue amounts, active vs overall leverage ratios, incomplete-data counters, prior Home Credit requested/granted credit volumes, and credit card limits. | `SK_ID_CURR` (307,511) |
| `vw_borrower_risk_segments` | Standardized descriptive borrower segments (`age_band`, `income_tier`, `external_score_band`, `bureau_leverage_band`, `repayment_behavior_tier`) for portfolio segmentation and BI dashboards. | `SK_ID_CURR` (307,511) |
