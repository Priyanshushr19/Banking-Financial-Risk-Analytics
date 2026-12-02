# Entity Relationships & Integrity Documentation

## 1. Core Identifiers

- **`SK_ID_CURR`**: Unique identifier of a current loan application in `fact_applications` (`307,511` unique non-null keys). Serves as the universal foreign key connecting all 6 behavioral and historical child tables back to the applicant.
- **`SK_ID_BUREAU`**: Unique identifier of an external credit bureau loan in `fact_bureau_accounts` (`1,465,325` unique non-null keys).
- **`SK_ID_PREV`**: Unique identifier of a prior Home Credit loan application in `fact_previous_applications` (`1,413,701` unique non-null keys).

---

## 2. Verified Relationship Cardinalities & Coverage

| Parent Table | Child Table | Join Key | Cardinality | Matched Applicants | Parent Coverage | Child Orphan Rows |
| --- | --- | --- | --- | ---: | ---: | ---: |
| `fact_applications` | `fact_bureau_accounts` | `SK_ID_CURR` | **1 : N** (0..many) | 263,491 | 85.69% | 0 |
| `fact_applications` | `fact_previous_applications` | `SK_ID_CURR` | **1 : N** (0..many) | 291,057 | 94.65% | 0 |
| `fact_applications` | `agg_bureau_behavior` | `SK_ID_CURR` | **1 : 0..1** | 263,475 | 85.68% | 0 |
| `fact_applications` | `agg_installment_behavior` | `SK_ID_CURR` | **1 : 0..1** | 291,643 | 94.84% | 0 |
| `fact_applications` | `agg_pos_behavior` | `SK_ID_CURR` | **1 : 0..1** | 289,444 | 94.12% | 0 |
| `fact_applications` | `agg_credit_card_behavior` | `SK_ID_CURR` | **1 : 0..1** | 86,905 | 28.26% | 0 |

### Important Relationship Design Notes

1. **No False 1:1 Joins on Account-Level Tables:**
   - `fact_bureau_accounts` averages `5.56` accounts per bureau-active borrower (up to `116` accounts).
   - `fact_previous_applications` averages `4.86` prior applications per returning borrower (up to `77` applications).
   - Directly joining `fact_applications` to either 1:N table without pre-aggregation causes row multiplication; therefore, analytical views (`vw_borrower_credit_profile`, `vw_credit_exposure`) aggregate `fact_previous_applications` by `SK_ID_CURR` in CTEs and join `agg_*` tables at `1:0..1` grain.
2. **Temporal Difference Between `fact_bureau_accounts` (263,491 applicants) and `agg_bureau_behavior` (263,475 applicants):**
   - `fact_bureau_accounts` retains all `1,465,325` train-matched bureau accounts, including `504` accounts flagged with `IS_STRICT_PRE_APP_BUREAU = 0` (`17` with `DAYS_CREDIT_UPDATE > 0` and `487` contemporaneous `t = 0` records).
   - `agg_bureau_behavior` strictly excludes those `504` records to guarantee application-time temporal safety, which removes `16` applicants whose only bureau records fell at `t >= 0`.
3. **Preservation of `NULL` History:**
   - All analytical views use `LEFT JOIN` from `fact_applications`. Applicants absent from a behavioral channel (e.g., `71.74%` without credit cards) retain `NULL` metrics rather than fabricated zeros.
4. **Independent Verification:**
   - Although DuckDB enforces declared `PRIMARY KEY` and `FOREIGN KEY` constraints via ART indexes during `INSERT`, Phase 3 independently verified 0 duplicate PKs, 0 NULL PKs, 0 orphan foreign keys, and exact `307,511` row counts across all 5 views (`reports/database/database_validation.md`).
