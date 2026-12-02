# Phase 3 SQL Performance Benchmark Report

- **Database:** `data/database/credit_risk.duckdb` (367.26 MB)
- **Configuration:** DuckDB read-only connection, `memory_limit='2GB'`, `threads=4`

## Benchmark Summary

| Benchmark Query | Purpose | Rows Returned | First Run (ms) | Second Run (ms) |
| --- | --- | ---: | ---: | ---: |
| Q1: Applicant Risk Overview by Contract Type | Portfolio count, default rate, average loan amount, and average external score by contract type | 2 | 48.06 | 12.33 |
| Q2: Default Rate by Income Tier & Occupation (Top 10) | Default rate segmentation across income tiers and occupations | 10 | 126.96 | 108.06 |
| Q3: External Credit Exposure by Bureau Status | Bureau credit accounts, debt, overdue balance, and strict pre-app count by CREDIT_ACTIVE | 4 | 104.12 | 83.84 |
| Q4: Repayment Delinquency Segmentation vs Default Rate | Cross-table join comparing historical repayment behavior tiers with current TARGET default rate | 5 | 184.15 | 146.20 |
| Q5: Previous Loan Approval / Refusal Analysis | Previous Home Credit application status breakdown joined to current application default rate | 4 | 169.21 | 150.60 |
| Q6: Indexed Borrower Drill-Down (Single SK_ID_CURR) | Point lookup across fact_applications, bureau accounts, and previous applications using PK/ART indexes | 1 | 21.91 | 12.37 |

## Sample Query Outputs

### Q1: Applicant Risk Overview by Contract Type

```text
NAME_CONTRACT_TYPE  applications  defaults  default_rate_pct  avg_credit  avg_ext_score
        Cash loans        278232   23221.0              8.35   627965.73         0.5091
   Revolving loans         29279    1604.0              5.48   324017.98         0.5108
```

### Q2: Default Rate by Income Tier & Occupation (Top 10)

```text
          income_tier         occupation  borrowers  default_rate_pct  avg_credit_to_income
Lower-Mid (100K-175K) Low-skill Laborers       1035             18.07                  3.57
          Low (<100K)            Drivers       1562             12.61                  4.63
Lower-Mid (100K-175K)            Drivers       7426             12.05                  3.82
          Low (<100K)     Security staff       1640             11.65                  5.00
Lower-Mid (100K-175K)     Security staff       3066             11.25                  4.14
```

### Q3: External Credit Exposure by Bureau Status

```text
CREDIT_ACTIVE  bureau_accounts  distinct_borrowers  total_credit_sum  total_debt_nonneg  total_overdue_amt  non_pre_app_flagged
       Closed           917733              230165      2.245808e+11       2.149020e+09         2869299.77                  155
       Active           541919              217150      2.847338e+11       1.662045e+11        51405534.18                  349
         Sold             5653                5226      6.019792e+09       5.173613e+08         3530529.00                    0
     Bad debt               20                  20      3.038677e+06       4.819333e+05          962178.57                    0
```

### Q4: Repayment Delinquency Segmentation vs Default Rate

```text
      repayment_behavior_tier  applicants  defaults  default_rate_pct  avg_late_rate_pct  avg_pos_delinq_pct
  Severe / Unpaid Delinquency        9647    1061.0             11.00              21.65               25.48
        Moderate Late History       79136    8488.0             10.73              24.96                4.51
           Minor Late History       67225    5133.0              7.64               4.81                0.41
        Clean On-Time History      136068    9252.0              6.80               0.00                0.00
No Internal Repayment History       15435     891.0              5.77                NaN                 NaN
```

### Q5: Previous Loan Approval / Refusal Analysis

```text
NAME_CONTRACT_STATUS  prev_applications  distinct_applicants  avg_requested_amt  avg_granted_amt  current_app_default_rate_pct
            Approved             886099               290065          179499.20        201625.61                          7.59
            Canceled             259441               110726           23267.79         24784.71                          9.17
             Refused             245390               100294          330345.15        370460.07                         12.00
        Unused offer              22771                19033           69736.51         69753.58                          8.25
```

### Q6: Indexed Borrower Drill-Down (Single SK_ID_CURR)

```text
 SK_ID_CURR  TARGET  bureau_cnt  prev_cnt
     100002       1           8         1
```
