# Phase 5 — Statistical Analysis & Deep Exploratory Data Analysis Report

**Project:** Banking & Financial Risk Analytics — Loan Portfolio and Credit Risk Intelligence Platform  
**Authoritative Data Sources (Read-Only):** `data/database/credit_risk.duckdb` & `data/processed/*.parquet`  
**Reproducibility Command:** `python -u src/analysis/phase5/run_phase5.py` (Runtime: `43.82s`; `8/8` QA checks `PASS`)  
**Significance Threshold:** Benjamini–Hochberg False Discovery Rate (BH-FDR) $\alpha = 0.05$ across all `31` primary hypothesis tests (`13` categorical Chi-square + `18` numerical Mann–Whitney U tests).

---

## Methodological Principles

1. **Statistical vs. Practical Significance:** With sample sizes between $N = 86,036$ and $N = 307,511$, tiny differences routinely achieve $p < 10^{-10}$ (e.g., `AMT_INCOME_TOTAL` yields $p = 1.02 \times 10^{-23}$ despite a negligible rank-biserial effect $|r_{rb}| = 0.0383$). Every finding therefore reports effect sizes (**Cramér's $V$**, **rank-biserial $r_{rb}$**, **Cohen's $d$**) alongside p-values.
2. **Observational Association vs. Causal Evidence:** All findings reflect **observational associations** within Home Credit's sampled loan portfolio. Historical underwriting selection (e.g., high credit-to-income loans approved only for prime borrowers) can invert or attenuate univariate relationships; no causal claims are made.
3. **Confidence Interval Methodology:** Binomial default proportions use **95% Wilson score confidence intervals**, which maintain accurate nominal coverage across both large cohorts and sparse segments without exceeding $[0\%, 100\%]$. Mean group differences use large-sample 95% Welch normal intervals.
4. **Multiple-Testing & Sparse-Cell Controls:** Raw p-values across all 31 primary tests were adjusted jointly using **Benjamini–Hochberg FDR** (`stats_multiple_testing_summary.csv`). Categorical tables violating Cochran's expected-cell rule (`CODE_GENDER`, `NAME_INCOME_TYPE`, `NAME_FAMILY_STATUS`) were additionally verified via 2,000-resample Monte Carlo exact contingency tests.

---

## Executive Summary: Effect-Size Hierarchy

- **Large Effect Sizes ($|r_{rb}| \ge 0.30$ or Cramér's $V \ge 0.15$):** `EXT_SOURCE_MEAN` ($r_{rb} = -0.4331$, $d = -0.8021$), `EXT_SOURCE_3` ($r_{rb} = -0.3588$), `EXT_SOURCE_1` ($r_{rb} = -0.3314$), `EXT_SOURCE_2` ($r_{rb} = -0.3122$), and `external_score_band` ($V = 0.2153$).
- **Moderate Effect Sizes ($0.15 \le |r_{rb}| < 0.30$):** `cc_avg_utilization` ($r_{rb} = +0.2574$, $d = +0.4689$), `bureau_active_debt_to_credit_ratio` ($r_{rb} = +0.2080$, $d = +0.2989$), `AGE_YEARS` ($r_{rb} = -0.1660$), and `EMPLOYMENT_YEARS` ($r_{rb} = -0.1648$).
- **Small Effect Sizes ($0.05 \le |r_{rb}| < 0.15$ or $0.03 \le V < 0.10$):** `late_payment_rate` ($r_{rb} = +0.1286$), `bureau_active_credits` ($r_{rb} = +0.1207$), `avg_payment_timing_offset_days` ($r_{rb} = +0.1089$), `bureau_leverage_band` ($V = 0.0864$), `OCCUPATION_TYPE` ($V = 0.0801$), `ORGANIZATION_TYPE` ($V = 0.0723$), `repayment_behavior_tier` ($V = 0.0647$), `NAME_INCOME_TYPE` ($V = 0.0638$), `prior_outcome_profile` ($V = 0.0582$), `NAME_EDUCATION_TYPE` ($V = 0.0576$), `CODE_GENDER` ($V = 0.0547$), `pos_delinquency_rate` ($r_{rb} = +0.0520$).
- **Negligible / Non-Significant ($|r_{rb}| < 0.05$ or $V < 0.03$):** `AMT_INCOME_TOTAL` ($r_{rb} = -0.0383$, Welch $p = 0.4650$), `AMT_CREDIT` ($r_{rb} = -0.0372$), `ANNUITY_TO_INCOME_RATIO` ($r_{rb} = +0.0391$), `income_tier` ($V = 0.0253$), `AMT_ANNUITY` (FDR $p = 0.9676$, not significant), and `CREDIT_TO_INCOME_RATIO` (FDR $p = 0.3294$, not significant).

---

## Detailed Statistical Findings (12 Findings)

### Finding 1: Baseline Portfolio Imbalance & Contract-Type Split
1. **Business Question:** What is the exact baseline payment-difficulty rate, and is contract type (`Cash loans` vs `Revolving loans`) statistically and practically associated with default?
2. **Eligible Population & Sample Size:** Full portfolio $N = 307,511$ (`Cash loans`: $n = 278,232$; `Revolving loans`: $n = 29,279$).
3. **Statistical Method:** Wilson 95% binomial CIs + Pearson Chi-square test of independence + Cramér's $V$ (Cochran assumptions met: min expected = `2,363.66`).
4. **Observed Result:** Baseline `TARGET = 1` is `24,825 / 307,511 = 8.0729%` (imbalance `11.3872 : 1`). `Cash loans` default at `8.3459%` vs `5.4783%` for `Revolving loans` (`+2.87 pp` gap).
5. **Effect Size:** Cramér's $V = 0.0309$ (**Small** practical magnitude).
6. **95% Wilson CI:** Portfolio `[7.9772%, 8.1696%]`; Cash loans `[8.2437%, 8.4493%]`; Revolving loans `[5.2235%, 5.7449%]`.
7. **Raw p-value:** $8.43 \times 10^{-66}$ ($\chi^2 = 293.54$, $df = 1$).
8. **BH-FDR Adjusted p-value:** $1.09 \times 10^{-65}$ (significant).
9. **Business Interpretation:** Revolving credit lines exhibit a materially lower observed default rate than cash installment loans, though contract type alone explains only a modest share of default variance.
10. **Limitations:** Product selection reflects borrower self-selection and lender eligibility rules; revolving loans carry half the average credit exposure (`324K` vs `628K`).

---

### Finding 2: External Credit Scores (`EXT_SOURCE_MEAN` and `EXT_SOURCE_1/2/3`)
1. **Business Question:** Do external credit scores strongly separate defaulting and non-defaulting borrowers, and how steep is the decile gradient?
2. **Eligible Population & Sample Size:** `EXT_SOURCE_MEAN`: $N = 307,339$ (`TARGET=0`: $282,528$; `TARGET=1`: $24,811$; `172` missing); `EXT_SOURCE_1`: $N = 134,133$ (`56.38%` missing); `EXT_SOURCE_2`: $N = 306,851$; `EXT_SOURCE_3`: $N = 246,546$.
3. **Statistical Method:** Mann–Whitney U test (`rank-biserial r`), Welch's t-test (`Cohen's d`), Chi-square on `external_score_band` ($N = 307,511$), and `pd.qcut` decile Wilson CIs.
4. **Observed Result:** Defaulters have substantially lower `EXT_SOURCE_MEAN` (median `0.3991` vs `0.5338`; mean `0.3970` vs `0.5191`). Across deciles (`04_ext_score_deciles.png`), Decile 1 (`n = 30,734`) defaults at `22.93%` vs `2.04%` in Decile 10 (`n = 30,732`). (Small 1–2 row count differences in middle deciles vs Phase 4 SQL `NTILE(10)` reflect tie-group preservation in `pd.qcut`.)
5. **Effect Size:** **Large** across all 4 measures: `EXT_SOURCE_MEAN` $r_{rb} = -0.4331$, $d = -0.8021$; `EXT_SOURCE_3` $r_{rb} = -0.3588$; `EXT_SOURCE_1` $r_{rb} = -0.3314$; `EXT_SOURCE_2` $r_{rb} = -0.3122$; `external_score_band` Cramér's $V = 0.2153$ (**Moderate**).
6. **Confidence Intervals:** Mean difference (`T=1 - T=0`) for `EXT_SOURCE_MEAN`: `-0.1221`, 95% CI `[-0.1242, -0.1201]`. Wilson 95% CI: Decile 1 `[22.47%, 23.41%]`, Decile 10 `[1.89%, 2.20%]`.
7. **Raw p-value:** $< 10^{-300}$ (Mann–Whitney U, Welch t-test, and Chi-square $\chi^2 = 14,259.26$).
8. **BH-FDR Adjusted p-value:** $< 10^{-300}$ (significant).
9. **Business Interpretation:** External scores are the single strongest monotonic discriminator in the dataset, with Deciles 1–3 (`30%` of scored applicants) capturing `59.40%` of all scored defaults.
10. **Limitations:** Vendor scoring methodologies are undocumented; `EXT_SOURCE_1` is absent for `56.38%` of borrowers (`8.52%` default rate when missing).

---

### Finding 3: Credit Card Utilization & Over-Limit Behavior
1. **Business Question:** Does higher revolving credit card utilization—particularly exceeding 100% of limit—identify severe payment difficulty risk?
2. **Eligible Population & Sample Size:** Valid positive-limit cardholders $N = 86,036$ (`TARGET=0`: $78,605$; `TARGET=1`: $7,431$; `869` cardholders had zero-limit months only; `220,606` had no card history).
3. **Statistical Method:** Mann–Whitney U, Welch's t-test, and Wilson 95% CIs across utilization bands (`05_cc_utilization_vs_target.png`).
4. **Observed Result:** Defaulters carry more than double the median card utilization (`0.4924` vs `0.2338`; mean `0.4704` vs `0.3134`). `Over-Limit (>100%)` cardholders ($n = 1,004$) default at `25.50%` and `High (60-100%)` ($n = 20,074$) at `14.02%`, vs `5.43%` for `Very Low (0-10%)` ($n = 33,550$). Exact match with Phase 4 SQL across all 8 bands.
5. **Effect Size:** $r_{rb} = +0.2574$, Cohen's $d = +0.4689$ (**Moderate** — largest behavioral effect size).
6. **Confidence Intervals:** Mean utilization difference: `+0.1570`, 95% CI `[0.1488, 0.1653]`. Wilson 95% CI: `Over-Limit (>100%)` `[22.90%, 28.28%]`; `High (60-100%)` `[13.54%, 14.51%]`; `Very Low (0-10%)` `[5.20%, 5.68%]`.
7. **Raw p-value:** Mann–Whitney $p = 2.29 \times 10^{-304}$; Welch $p = 1.61 \times 10^{-282}$.
8. **BH-FDR Adjusted p-value:** $6.44 \times 10^{-304}$ (significant).
9. **Business Interpretation:** Revolving utilization is a high-signal early indicator of liquidity strain; keeping uncapped utilization $>1.0$ preserves critical risk signal for the `1,004` over-limit borrowers.
10. **Limitations:** Applies only to `28.26%` (`86,905`) of applicants holding prior Home Credit cards; `25,765` cardholders have `NULL` ATM drawing totals (where source records `AMT_DRAWINGS_CURRENT = 0`).

---

### Finding 4: Strict Pre-Application Active Bureau Leverage (`bureau_active_debt_to_credit_ratio`)
1. **Business Question:** Using strict pre-application bureau accounts (`IS_STRICT_PRE_APP_BUREAU = 1`), does active debt-to-credit leverage separate risk better than total-history leverage?
2. **Eligible Population & Sample Size:** Valid active leverage $N = 202,899$ (`TARGET=0`: $186,134$; `TARGET=1`: $16,765$); full Chi-square across all 7 `bureau_leverage_band` cohorts ($N = 307,511$).
3. **Statistical Method:** Mann–Whitney U (skewness = `5.93`), Welch's t-test, Chi-square + Cramér's $V$, and Wilson 95% CIs (`07_bureau_leverage_vs_target.png`).
4. **Observed Result:** Defaulters have substantially higher median active bureau leverage (`0.7861` vs `0.6601`; mean `0.7014` vs `0.5914`). `Over-Leveraged (>100%)` ($n = 5,817$) defaults at `15.30%` and `High (60-100%)` ($n = 111,074$) at `9.94%`, vs `5.12%` for `Low (<25%)` ($n = 37,303$). Exact match with Phase 4 SQL.
5. **Effect Size:** $r_{rb} = +0.2080$, $d = +0.2989$ (**Moderate**); `bureau_leverage_band` Cramér's $V = 0.0864$ (**Small** across all 7 bands).
6. **Confidence Intervals:** Mean leverage difference: `+0.1100`, 95% CI `[0.1038, 0.1161]`. Wilson 95% CI: `Over-Leveraged` `[14.40%, 16.25%]`; `Low (<25%)` `[4.90%, 5.35%]`.
7. **Raw p-value:** Mann–Whitney $p < 10^{-300}$; Chi-square $\chi^2 = 2,297.19$, $p < 10^{-300}$.
8. **BH-FDR Adjusted p-value:** $< 10^{-300}$ (significant).
9. **Business Interpretation:** Active bureau indebtedness strongly tracks current-loan default risk, validating Phase 2.2's isolation of active accounts from closed-loan dilution.
10. **Limitations:** `14,198` active-bureau borrowers lack valid non-null debt/credit denominators (`6.90%` default rate, 95% CI `[6.50%, 7.33%]`) and are kept distinct.

---

### Finding 5: Age & Employment Tenure Effects
1. **Business Question:** Are younger borrowers and shorter-tenured workers more likely to experience payment difficulties?
2. **Eligible Population & Sample Size:** `AGE_YEARS`: $N = 307,511$; `EMPLOYMENT_YEARS`: $N = 252,137$ (after nullifying `55,374` `DAYS_EMPLOYED = 365243` pensioner/unemployed anomalies).
3. **Statistical Method:** Mann–Whitney U (`r_rb`) & Welch's t-test (`Cohen's d`).
4. **Observed Result:** Defaulters are younger (mean `40.75` vs `44.18` yrs; median `39.10` vs `43.47` yrs) and have shorter tenure (median `3.37` vs `4.63` yrs; mean `4.97` vs `6.68` yrs).
5. **Effect Size:** **Moderate** for both: `AGE_YEARS` $r_{rb} = -0.1660$, $d = -0.2929$; `EMPLOYMENT_YEARS` $r_{rb} = -0.1648$, $d = -0.2930$.
6. **Confidence Intervals:** Mean age difference: `-3.4315` yrs, 95% CI `[-3.5809, -3.2820]`; mean tenure difference: `-1.7062` yrs, 95% CI `[-1.7785, -1.6340]`.
7. **Raw p-value:** $< 10^{-300}$ for both.
8. **BH-FDR Adjusted p-value:** $< 10^{-300}$ (significant).
9. **Business Interpretation:** Age and employment stability provide steady moderate risk separation, while the `55,374` `365243`-flagged pensioner cohort exhibits lower risk (`5.39%` default).
10. **Limitations:** `EMPLOYMENT_YEARS` is right-skewed (`1.97`) and excludes `18.01%` non-working/pensioner applicants.

---

### Finding 6: Obligation-Level Installment Delinquency, Unpaid Obligations & Timing Metrics
1. **Business Question:** How strongly do obligation-level late payment frequency, partial payments, and unpaid missing obligations distinguish defaulters from non-defaulters?
2. **Eligible Population & Sample Size:** Valid installment payment rate $N = 291,631$ (`TARGET=0`: $267,756$; `TARGET=1`: $23,875$); late-only delay $N = 154,935$; cohort breakdown $N = 307,511$.
3. **Statistical Method:** Mann–Whitney U (skewness `2.50`–`55.07`), Chi-square on `repayment_behavior_tier`, and Wilson 95% CIs (`06_repayment_behavior_vs_target.png`).
4. **Observed Result:** Median `late_payment_rate` is `3.05x` higher for defaulters (`0.0492` vs `0.0161`; mean `0.1192` vs `0.0829`). `Has Unpaid / Missing Obligations` ($n = 1,075$) defaults at `18.14%` and `Has Partially Paid Obligations` ($n = 2,034$) at `14.60%`, vs `6.78%` for `Always Paid On-Time or Early` ($n = 136,155$). Exact match with Phase 4 SQL. *(Note: `avg_days_late_when_late` shows higher mean among non-defaulters [`14.89` vs `12.21`] due to extreme right-tail outliers `skew=18.09`, whereas median is slightly higher for defaulters [`5.00` vs `4.39` days, $r_{rb} = +0.0409$].)*
5. **Effect Size:** `late_payment_rate` $r_{rb} = +0.1286$, $d = +0.2335$ (**Small**); `avg_payment_timing_offset_days` $r_{rb} = +0.1089$ (**Small**); `avg_days_late_when_late` $r_{rb} = +0.0409$ (**Negligible**); `repayment_behavior_tier` $V = 0.0647$ (**Small**).
6. **Confidence Intervals:** Mean `late_payment_rate` diff: `+0.0364`, 95% CI `[0.0341, 0.0386]`. Wilson 95% CIs: `Unpaid/Missing` `[15.95%, 20.56%]`; `Partially Paid` `[13.13%, 16.20%]`; `Always On-Time/Early` `[6.65%, 6.91%]`.
7. **Raw p-value:** `late_payment_rate` $p = 1.32 \times 10^{-265}$; `repayment_behavior_tier` $\chi^2 = 1,286.43$, $p = 2.92 \times 10^{-277}$.
8. **BH-FDR Adjusted p-value:** $2.72 \times 10^{-265}$ and $6.96 \times 10^{-277}$ (significant).
9. **Business Interpretation:** Delinquency *frequency* (`late_payment_rate`) and unresolved/unpaid status separate risk far more reliably than conditional delay magnitude among late-but-settled installments.
10. **Limitations:** `15,868` applicants (`5.16%`) lack installment history (`5.98%` default rate, 95% CI `[5.62%, 6.36%]`).

---

### Finding 7: Active Bureau Account Stacking & POS Delinquency
1. **Business Question:** Does holding multiple active external accounts (`bureau_active_credits`) or historical POS delinquency (`pos_delinquency_rate`) add measurable risk separation?
2. **Eligible Population & Sample Size:** `bureau_active_credits`: $N = 263,475$; `pos_delinquency_rate`: $N = 289,444$.
3. **Statistical Method:** Mann–Whitney U (`r_rb`) & Welch's t-test (`Cohen's d`).
4. **Observed Result:** Defaulters hold more active external loans (`2.4691` vs `2.0208` mean) and higher POS delinquency (`0.0299` vs `0.0209` mean; both medians `0.0` due to 76%+ zero-DPD borrowers).
5. **Effect Size:** **Small** for both: `bureau_active_credits` $r_{rb} = +0.1207$, $d = +0.2323$; `pos_delinquency_rate` $r_{rb} = +0.0520$, $d = +0.1032$.
6. **Confidence Intervals:** Mean active credits diff: `+0.4483`, 95% CI `[0.4187, 0.4778]`; mean POS delinquency diff: `+0.0089`, 95% CI `[0.0077, 0.0102]`.
7. **Raw p-value:** `bureau_active_credits` $p = 1.48 \times 10^{-188}$; `pos_delinquency_rate` $p = 4.22 \times 10^{-84}$.
8. **BH-FDR Adjusted p-value:** $2.41 \times 10^{-188}$ and $5.69 \times 10^{-84}$ (significant).
9. **Business Interpretation:** Concurrent external loan stacking (`6+` active credits: `13.38%` default) carries roughly double the practical separation of raw POS delinquency frequency.
10. **Limitations:** POS delinquency is zero-inflated (`skew = 6.58`, `p75 = 0.0`).

---

### Finding 8: Income, Loan Amount, Annuity & Credit-to-Income Paradox (Statistical vs. Practical Significance)
1. **Business Question:** Are raw income, loan size, annuity, and debt-to-income ratios practically meaningful risk drivers on their own?
2. **Eligible Population & Sample Size:** `AMT_INCOME_TOTAL`, `AMT_CREDIT`, `CREDIT_TO_INCOME_RATIO`: $N = 307,511$; `AMT_ANNUITY`, `ANNUITY_TO_INCOME_RATIO`: $N = 307,499$.
3. **Statistical Method:** Mann–Whitney U (primary due to extreme skew `1.23–391.56`), Welch's t-test, Chi-square on `income_tier`, and BH-FDR correction.
4. **Observed Result:** `AMT_ANNUITY` ($p = 0.9676$) and `CREDIT_TO_INCOME_RATIO` ($p = 0.3294$) are **not statistically significant** under Mann–Whitney U + BH-FDR. `AMT_INCOME_TOTAL` ($135K$ vs $148.5K$ median) and `AMT_CREDIT` ($497.5K$ vs $517.8K$ median) are statistically significant under Mann–Whitney U yet practically **negligible**, while Welch's t-test on `AMT_INCOME_TOTAL` is non-significant ($p = 0.4650$) due to a `117M` income outlier (`skew = 391.56`).
5. **Effect Size:** **Negligible** across all five: `AMT_INCOME_TOTAL` $r_{rb} = -0.0383$; `AMT_CREDIT` $r_{rb} = -0.0372$; `ANNUITY_TO_INCOME_RATIO` $r_{rb} = +0.0391$; `CREDIT_TO_INCOME_RATIO` $r_{rb} = -0.0038$; `AMT_ANNUITY` $r_{rb} = -0.0002$; `income_tier` Cramér's $V = 0.0253$.
6. **Confidence Intervals:** `AMT_INCOME_TOTAL` mean diff: `-3,465.96`, 95% CI `[-12,763.36, +5,831.43]` (spans zero!).
7. **Raw p-value:** Income $1.02 \times 10^{-23}$ (MW) / $0.4650$ (Welch); Credit $2.36 \times 10^{-22}$; CTI $0.3188$; Annuity $0.9676$.
8. **BH-FDR Adjusted p-value:** Income $1.18 \times 10^{-23}$; Credit $2.61 \times 10^{-22}$; CTI $0.3294$ (**NS**); Annuity $0.9676$ (**NS**).
9. **Business Interpretation:** Univariate loan size and income provide almost no standalone risk separation in this approved portfolio because underwriters already gated large loans toward prime borrowers (`High 275K+ & 6x+ CTI`: `4.09%`, 95% CI `[2.83%, 5.89%]` vs `Low <100K & 4-6x CTI`: `9.92%`, 95% CI `[9.38%, 10.48%]`).
10. **Limitations:** Demonstrates classic underwriting selection bias and the pitfall of interpreting tiny p-values on skewed $N = 307K$ data without checking effect sizes.

---

### Finding 9: Occupation, Education, Income Type & Demographic Risk
1. **Business Question:** Which demographic and socioeconomic attributes show genuine statistical and practical associations after sparse-cell checks and BH-FDR?
2. **Eligible Population & Sample Size:** Full portfolio $N = 307,511$.
3. **Statistical Method:** Pearson Chi-square + Cramér's $V$ + 2,000-resample Monte Carlo exact test where expected cells $< 5$ (`CODE_GENDER`, `NAME_INCOME_TYPE`, `NAME_FAMILY_STATUS`).
4. **Observed Result:** All demographic attributes pass BH-FDR ($\le 0.05$). Highest-risk substantial cohorts (`n >= 1,000`): `Low-skill Laborers` ($n = 2,093$, `17.15%`, CI `[15.60%, 18.83%]`), `Rented apartment` ($n = 4,881$, `12.31%`, CI `[11.42%, 13.26%]`), `With parents` ($n = 14,840$, `11.70%`, CI `[11.19%, 12.23%]`), `Drivers` ($n = 18,603$, `11.33%`, CI `[10.88%, 11.79%]`), `Lower secondary` education ($n = 3,816$, `10.93%`, CI `[9.98%, 11.96%]`), and `Male` borrowers ($n = 105,059$, `10.14%`, CI `[9.96%, 10.33%]`). Tiny cells flagged (`small_sample_flag_lt100 = True`) such as `Maternity leave` ($n = 5$, `40.00%`, CI `[11.76%, 76.93%]`) and `Unemployed` ($n = 22$, `36.36%`, CI `[19.73%, 57.05%]`) have wide CIs.
5. **Effect Size:** **Small** across all demographic features: `OCCUPATION_TYPE` $V = 0.0801$, `ORGANIZATION_TYPE` $V = 0.0723$, `NAME_INCOME_TYPE` $V = 0.0638$, `NAME_EDUCATION_TYPE` $V = 0.0576$, `CODE_GENDER` $V = 0.0547$, `NAME_FAMILY_STATUS` $V = 0.0405$, `NAME_HOUSING_TYPE` $V = 0.0370$.
6. **Confidence Intervals:** Reported for every category in `eda_categorical_summary.csv`.
7. **Raw & Monte Carlo p-values:** All raw Chi-square $p < 10^{-88}$; Monte Carlo exact $p = 0.0005$ (minimum resolvable at 2,000 resamples) for `CODE_GENDER`, `NAME_INCOME_TYPE`, `NAME_FAMILY_STATUS`.
8. **BH-FDR Adjusted p-value:** All $< 10^{-87}$ (significant).
9. **Business Interpretation:** Blue-collar occupations, lower formal education, and non-owner housing correlate meaningfully with higher default rates, though each has smaller practical power than credit scores or revolving utilization.
10. **Limitations:** Sparse categories ($N < 100$) must never be ranked alongside large cohorts without displaying Wilson CIs.

---

### Finding 10: Prior Home Credit Application Outcomes & Refusal Trajectories
1. **Business Question:** Do historical refusals and repeat-refusal trajectories on prior Home Credit applications associate with higher current-loan default rates?
2. **Eligible Population & Sample Size:** `prior_outcome_profile`: $N = 307,511$; trajectories (`08_prev_app_trajectories.png`): $N = 237,830$ returning multi-app borrowers in trajectories with $N \ge 500$.
3. **Statistical Method:** Chi-square + Cramér's $V$ on `prior_outcome_profile` + exact Python reproduction & Wilson 95% CIs on `LAG()` decision trajectories.
4. **Observed Result:** `Refused -> Refused` ($n = 11,320$) defaults at `14.69%` vs `6.45%` for `Approved -> Approved` ($n = 91,929$), an `+8.24 pp` spread. Exact match (`0` count/default diff) with Phase 4 SQL.
5. **Effect Size:** `prior_outcome_profile` Cramér's $V = 0.0582$ (**Small**).
6. **Confidence Intervals:** Wilson 95% CI: `Refused -> Refused` `[14.05%, 15.35%]`; `Refused -> Approved` ($n = 13,432$) `9.43%` `[8.94%, 9.93%]`; `Approved -> Approved` `[6.29%, 6.61%]`.
7. **Raw p-value:** $3.61 \times 10^{-224}$ ($\chi^2 = 1,041.50$, $df = 4$).
8. **BH-FDR Adjusted p-value:** $7.00 \times 10^{-224}$ (significant).
9. **Business Interpretation:** Repeated prior credit rejections mark sustained borrower credit distress even after a subsequent loan is approved.
10. **Limitations:** Trajectory analysis applies only to returning applicants with $\ge 2$ prior Home Credit applications.

---

### Finding 11: Interaction — Combined External Score × Repayment Behavior Risk Matrix
1. **Business Question:** Does internal repayment behavior provide additive risk separation within fixed external credit score tiers?
2. **Eligible Population & Sample Size:** Full portfolio $N = 307,511$ (`09_combined_risk_matrix_heatmap.png`, `reconcile_phase4_comparison.csv`).
3. **Statistical Method:** 2D cross-tabulation + 95% Wilson CIs across all 25 cells, independently reproduced from Parquet files.
4. **Observed Result:** Exact match with Phase 4 SQL across all 25 cells. Within `High Risk (<0.30)`, `Severe / Unpaid Delinquency` ($n = 1,047$) reaches `27.79%` vs `21.18%` for `Clean On-Time` ($n = 12,629$). Within `Medium-High (0.30-0.50)`, `Moderate Late` ($n = 29,971$) is `13.00%` vs `9.17%` for `Clean On-Time` ($n = 43,897$). Within `Low Risk (0.65+)`, `Severe / Unpaid` ($n = 1,575$) is `3.68%` vs `1.97%` for `Clean On-Time` ($n = 27,719$).
5. **Effect Size:** `14.1x` empirical spread (`27.79%` vs `1.97%`) between top-risk and low-risk anchor cells (`1.24%` in `Low Risk + No Internal History`, $n = 3,619$).
6. **Confidence Intervals:** `High Risk + Severe/Unpaid` `[25.17%, 30.58%]`; `Medium-High + Moderate Late` `[12.63%, 13.39%]` vs `Clean On-Time` `[8.90%, 9.44%]` (non-overlapping!); `Low Risk + Clean On-Time` `[1.81%, 2.14%]`.
7. **Raw / Adjusted p-value:** Underlying marginal pillars both BH-FDR $p < 10^{-276}$.
8. **Business Interpretation:** Internal repayment discipline consistently separates risk inside *every* external score tier, proving non-redundant complementary risk information.
9. **Limitations:** `Missing External Score` cells are tiny ($n = 1$ to $68$) and carry wide Wilson intervals.

---

### Finding 12: Deeper Behavioral Interactions — Card Utilization × Installments & Bureau Leverage × Account Count
1. **Business Question:** How do two internal behavioral channels (`CCUtil × InstallmentTier`) and two external bureau dimensions (`BureauLeverage × ActiveCount`) compound default risk?
2. **Eligible Population & Sample Size:** Cardholders $N = 86,905$; Active bureau borrowers $N = 217,097$ (`interactions_detailed.csv`).
3. **Statistical Method:** Stratified cross-tabulations with 95% Wilson CIs; Spearman rank correlation overview (`10_correlation_heatmap.png`).
4. **Observed Result:**
   - **Card Utilization × Installment Tier:** Even with `Clean On-Time` installments, `Over-Limit (>100%)` cardholders ($n = 211$) default at `23.70%` vs `4.90%` for `Low (<30%) + Clean On-Time` ($n = 18,642$). Combining `Over-Limit (>100%) + Moderate Late` ($n = 444$) yields `25.90%`, and `Over-Limit + Severe/Unpaid` ($n = 50$) yields `38.00%`.
   - **Bureau Leverage × Active Count:** `High (60-100%) + 6+ Active` ($n = 7,338$) defaults at `16.58%` and `Over-Leveraged (>100%) + 6+ Active` ($n = 222$) at `18.02%`, compared to `4.91%` for `Low (<25%) + 1 Active` ($n = 18,198$).
5. **Effect Size:** Non-overlapping `>11–19 pp` risk separation across substantial cohorts ($n > 7,000$).
6. **Confidence Intervals:** `High + 6+ Active` `[15.75%, 17.45%]` vs `Low + 1 Active` `[4.61%, 5.24%]`; `Over-Limit + Clean On-Time` `[18.46%, 29.87%]` vs `Low CC + Clean On-Time` `[4.60%, 5.22%]`.
7. **Raw / Adjusted p-value:** Marginal tests (`cc_avg_utilization`, `bureau_active_debt_to_credit_ratio`, `bureau_active_credits`, `late_payment_rate`) all BH-FDR $p < 10^{-187}$.
8. **Business Interpretation:** Revolving over-limit utilization acts as an independent red flag even when installment payments remain on time, and stacking `6+` active external loans amplifies high leverage into a `16.6%–18.0%` default cohort.
9. **Limitations:** Pairwise Spearman correlations (`10_correlation_heatmap.png`) operate on differing pairwise-complete $N$ (`86,036` for card utilization vs `307,511` for demographics) and capture monotonic relationships only.
