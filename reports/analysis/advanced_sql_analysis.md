# Phase 4 — Advanced SQL Business Insights & Credit Risk Intelligence Report

**Database:** `data/database/credit_risk.duckdb` (`307,511` labeled loan applications; `24,825` defaults; baseline `TARGET = 1` rate = **`8.07%`**)  
**Reproducibility:** All findings below are reproducible via `python src/analysis/run_phase4_sql.py`, which executes 32 queries in `sql/phase4/` and passes 22/22 independent reconciliation checks in 5.41s.  
**Scope Note:** All associations reported below are **observational** within the sampled Home Credit portfolio and do not imply causal effects or generalize to other banking jurisdictions.

---

## Executive Highlights (14 Evidence-Backed Findings)

1. **Portfolio Baseline (`N = 307,511`):** Total requested credit is `184.21B`, with `24,825` borrowers (`8.0729%`) experiencing early repayment difficulty (`TARGET = 1`).
2. **Product Type Risk Gap (`N = 307,511`):** `Cash loans` (`278,232` applicants, `90.48%`) default at `8.35%` compared to `5.48%` for `Revolving loans` (`29,279` applicants, `9.52%`) — a **`+2.87 pp`** spread.
3. **Demographic & Socioeconomic Differentiation (`N = 307,511`):** Male borrowers (`105,059`, `34.16%`) exhibit a `10.14%` default rate vs `7.00%` for female borrowers (`202,448`); `Higher education` (`74,863`) defaults at `5.36%` vs `10.93%` for `Lower secondary` (`3,816`); `Pensioner` (`55,362`) defaults at `5.39%` vs `9.59%` for `Working` (`158,774`).
4. **Financing Above Goods Price (`N = 307,233` valid goods price):** When `AMT_GOODS_PRICE / AMT_CREDIT < 0.85` (`90,898` borrowers, `29.56%` — loan amount >17.6% above goods price), default rate jumps to **`10.85%`** (`+2.77 pp` above baseline) vs **`6.75%`** when loan amount matches goods price (`108,210` borrowers).
5. **Non-Monotonicity in Raw Leverage Ratios (`N = 307,511`):** Raw `High (6.0x+ Income)` credit-to-income borrowers (`56,099`) default at `7.23%` vs `8.77%` for `Moderate (2.0-4.0x)` (`116,620`), reflecting historical underwriting selection where high-multiple loans were concentrated in higher-income/higher-score cohorts (`High 275K+ & 4-6x` = `4.37%` vs `Low <100K & 4-6x` = `9.92%`).
6. **External Score Concentration (`N = 307,339` scored):** Across `EXT_SOURCE_MEAN` deciles, Decile 1 (`<= 0.3039`, `30,734` applicants) defaults at **`22.93%`** and captures **`28.41%`** of all scored defaults; Deciles 1–3 (`30%` of borrowers) capture **`59.40%`** of all defaults vs **`2.04%`** in Decile 10 (`11.2x` separation).
7. **Score Missingness Signal (`N = 307,511`):** `EXT_SOURCE_1` is missing in `56.38%` (`173,378`), `EXT_SOURCE_3` in `19.83%` (`60,965`), and `EXT_SOURCE_2` in `0.21%` (`660`). Borrowers with all 3 scores (`109,589`) default at `7.30%`, whereas those missing both `EXT_SOURCE_1` and `EXT_SOURCE_3` (`36,402`) default at `9.96%`.
8. **Prior Home Credit Refusals (`N = 307,511`):** Returning applicants with mixed prior approvals and refusals (`99,695`, `32.42%`) default at **`10.32%`** and refused-only applicants (`599`) at **`10.85%`**, vs **`7.08%`** for approved-only returning borrowers (`190,370`) and **`5.96%`** for first-time applicants (`16,454`).
9. **Prior Decision Trajectory (`N = 237,830+` multi-app returning borrowers):** Consecutive prior refusals (`Refused -> Refused`, `11,320` applicants, avg `56.2` days apart) show a **`14.69%`** current default rate — more than double the **`6.45%`** rate of `Approved -> Approved` borrowers (`91,929` applicants, avg `517.1` days apart).
10. **Unpaid & Partially Paid Installment Obligations (`N = 291,643` with history):** Using corrected obligation-grain logic, borrowers with unpaid/missing installment obligations (`1,075`) default at **`18.14%`** (`+10.07 pp`; late-only delay `22.13` days) and partially paid obligations (`2,034`) default at **`14.60%`** (`+6.53 pp`), compared to **`6.78%`** for always on-time/early payers (`136,155`).
11. **POS DPD Severity (`N = 289,444` with history):** Borrowers with `31-90` day POS delinquency (`2,532`) default at **`11.41%`** vs **`7.72%`** for zero-DPD POS borrowers (`234,761`).
12. **Credit Card Over-Limit Utilization (`N = 86,905` cardholders):** Cardholders averaging **`> 100%`** utilization (`1,004` applicants) default at **`25.50%`** (`+17.43 pp`) and `60-100%` utilization (`20,074`) at **`14.02%`**, vs **`5.43%`** for `0-10%` utilization (`33,550`) — a **`4.7x`** contrast.
13. **External Bureau Credit Stacking & Microloan Risk (`N = 263,475` strict pre-app bureau):** Borrowers with **`6+ Active Credits`** (`12,535`) default at **`13.38%`** vs **`5.65%`** for closed-only bureau borrowers (`46,378`). Borrowers holding **`Microloan`** bureau records (`3,449`) default at **`20.12%`**, compared to **`5.16%`** for `Mortgage` holders (`14,303`).
14. **Active Bureau Leverage vs. Compounded Risk (`N = 202,899` valid active ratio; `N = 307,511` matrix):** `Over-Leveraged (>100%)` active bureau borrowers (`5,817`) default at **`15.30%`** vs **`5.12%`** for `Low Active Leverage (<25%)` (`37,303`). In the multi-dimensional matrix (`A7_2`), `High Risk (<0.30)` external score + `Severe / Unpaid Delinquency` (`1,047`) reaches **`27.79%`** default vs **`1.97%`** for `Low Risk (0.65+)` + `Clean On-Time History` (`27,719`).

---

## Analysis 1: Portfolio Risk Overview (`01_portfolio_risk_overview.sql`)

1. **Business Question:** What is the baseline default rate of the portfolio, and which demographic, product, and employment segments diverge most from the baseline?
2. **SQL Approach:** Single-pass aggregations over `vw_application_risk_overview` (`307,511` unique `SK_ID_CURR` rows) cross-joined to a portfolio baseline CTE, with explicit `COALESCE(..., 'Missing / Placeholder ...')` labeling for `NULL` / `'XNA'` values.
3. **Key Results:**
   - Baseline: `307,511` applicants, `24,825` defaults (`8.0729%`), `184.21B` total credit (`599,026.00` avg credit; `168,797.92` avg income).
   - Contract type: `Cash loans` (`278,232`) = `8.35%`; `Revolving loans` (`29,279`) = `5.48%`.
   - Gender: `M` (`105,059`) = `10.14%`; `F` (`202,448`) = `7.00%`; `XNA` (`4`) = `0.00%`.
   - Income type: `Working` (`158,774`) = `9.59%`; `Commercial associate` (`71,617`) = `7.48%`; `State servant` (`21,703`) = `5.75%`; `Pensioner` (`55,362`) = `5.39%`; `Unemployed` (`22`) = `36.36%`; `Maternity leave` (`5`) = `40.00%`.
   - Education: `Lower secondary` (`3,816`) = `10.93%`; `Secondary / secondary special` (`218,391`) = `8.94%`; `Incomplete higher` (`10,277`) = `8.48%`; `Higher education` (`74,863`) = `5.36%`; `Academic degree` (`164`) = `1.83%`.
   - Family status: `Civil marriage` (`29,775`) = `9.94%`; `Single / not married` (`45,444`) = `9.81%`; `Married` (`196,432`) = `7.56%`; `Widow` (`16,088`) = `5.82%`.
   - Organization type: Highest large cohorts include `Transport: type 3` (`1,187`, `15.75%`), `Restaurant` (`1,811`, `11.71%`), `Construction` (`6,721`, `11.68%`), `Self-employed` (`38,412`, `10.17%`), while `Missing / Placeholder (XNA)` (`55,374`, predominantly pensioners) sits at `5.40%`.
4. **Interpretation:** Risk varies substantially across contract structure, employment stability, and education tiers; `XNA` organization records align closely with the `Pensioner` segment (`55,374` vs `55,362`, `5.40%` vs `5.39%`).
5. **Business Relevance:** Establishes clear baseline benchmarks (`8.07%`) for portfolio monitoring dashboards and prevents misclassifying `XNA` pensioners as missing high-risk workers.
6. **Limitations:** Tiny sub-groups (`Maternity leave` n=5, `Unemployed` n=22, `Trade: type 4` n=64) have high sampling variance; univariate rates do not adjust for age or credit score.
7. **Follow-Up Investigation:** Control for age and `EXT_SOURCE_MEAN` when evaluating gender and industry differences.

---

## Analysis 2: Income, Affordability & Loan Risk (`02_income_affordability_risk.sql`)

1. **Business Question:** How are income, credit amounts, annuities, and affordability ratios distributed, and when does loan size relative to income or goods price signal elevated default risk?
2. **SQL Approach:** Computed continuous percentiles (`QUANTILE_CONT`) across `307,511` applicants (`12` missing annuity/income ratio rows handled safely via `NULLIF`), quantile-aligned analytical income/affordability bands, and `AMT_GOODS_PRICE / NULLIF(AMT_CREDIT, 0)` ratios.
3. **Key Results:**
   - Medians (p25–p75): Income `147,150` (`112,500–202,500`), Credit `513,531` (`270,000–808,650`), Annuity `24,903` (`16,524–34,596`), Credit-to-Income `3.2651` (`2.0187–5.1599`), Annuity-to-Income `0.1628` (`0.1148–0.2291`), Goods-to-Credit `0.8938` (`p50`, `p25 = 0.8347`, `p75 = 1.0000`).
   - Income tiers: `Low (<100K)` (`63,698`) = `8.20%`, `Lower-Mid (100K-175K)` (`126,254`) = `8.61%`, `Upper-Mid (175K-275K)` (`90,514`) = `7.81%`, `High (275K+)` (`27,045`) = `6.13%`.
   - Goods-to-Credit (`A2_4`): `Credit >> Goods (<0.85)` (`90,898`, `29.56%`) = **`10.85%`** vs `Exact Parity (~1.00)` (`108,210`) = **`6.75%`**.
   - High-exposure matrix (`A2_5`): `Low (<100K) & Elevated (4.0-6.0x)` (`11,445`) = `9.92%`, whereas `High (275K+) & Elevated (4.0-6.0x)` (`3,589`) = `4.37%`.
4. **Interpretation:** Borrowing significantly more than the financed goods price (`<0.85` goods-to-credit, typical of add-on insurance/cash top-ups) is a stronger monotonic risk indicator (`+4.10 pp` vs parity) than raw credit-to-income alone, which is confounded by underwriting approval bias in high-income tiers.
5. **Business Relevance:** Highlights financing markup (`AMT_CREDIT > AMT_GOODS_PRICE`) as an immediate underwriting and portfolio-monitoring KPI.
6. **Limitations:** Affordability bands are analytical segmentation rules rather than policy debt-service-ratio (DSR) cutoffs; `AMT_INCOME_TOTAL` is self-reported and unverified.
7. **Follow-Up Investigation:** Inspect whether `Credit >> Goods (<0.85)` concentrates in specific cash-loan add-ons or `NFLAG_INSURED_ON_APPROVAL` cohorts.

---

## Analysis 3: External Credit Score Analysis (`03_external_credit_scores.sql`)

1. **Business Question:** How available are `EXT_SOURCE_1/2/3`, how strongly do uniform score bands separate risk, and does missingness itself carry risk information?
2. **SQL Approach:** Unioned distribution and equal-width `0.20` score-band aggregations (`[0, 1]` empirical scores; NOT treated as calibrated probabilities) plus an 8-pattern score-availability matrix over `307,511` applicants.
3. **Key Results:**
   - Missingness: `EXT_SOURCE_1` = `56.38%` (`173,378`), `EXT_SOURCE_2` = `0.21%` (`660`), `EXT_SOURCE_3` = `19.83%` (`60,965`), `EXT_SOURCE_MEAN` = `0.06%` (`172`).
   - `0.00–0.20` vs `0.80–1.00` default rates: `EXT_SOURCE_1` (`18.23%` vs `2.46%`), `EXT_SOURCE_2` (`18.84%` vs `1.76%`), `EXT_SOURCE_3` (`20.94%` vs `2.87%`).
   - Availability (`A3_3`): All 3 present (`109,589`, `35.64%`) = `7.30%`; `2 & 3` only (`136,527`, `44.40%`) = `8.14%`; `2` only (`36,402`, `11.84%`) = **`9.96%`**.
4. **Interpretation:** All three external scores display steep monotonic negative correlation with default, and missing `EXT_SOURCE_3` (with `EXT_SOURCE_1` also missing) identifies a thicker-risk thin-file cohort (`9.96%`).
5. **Business Relevance:** Guides thin-file routing rules when external bureau scores are absent and validates `EXT_SOURCE_MEAN` as the primary risk-tier anchor.
6. **Limitations:** Vendor methodologies for `EXT_SOURCE_1/2/3` are opaque and differ in coverage (`EXT_SOURCE_1` missing >56%, likely age/bureau-specific).
7. **Follow-Up Investigation:** Evaluate age correlation with `EXT_SOURCE_1` missingness.

---

## Analysis 4: Previous Loan Application Analysis (`04_previous_application_analysis.sql`)

1. **Business Question:** What were Home Credit's historical decision outcomes across `1,413,701` prior applications (`291,057` returning applicants), and how does prior refusal history relate to current `TARGET`?
2. **SQL Approach:** Account-level analysis on `fact_previous_applications` paired with `SK_ID_CURR`-pre-aggregated CTEs joined 1:1 to `fact_applications` (`307,511` applicants) to prevent row multiplication.
3. **Key Results:**
   - Prior application mix (`1,413,701`): `Approved` `62.68%` (`886,099`), `Canceled` `18.35%` (`259,441`), `Refused` `17.36%` (`245,390`), `Unused offer` `1.61%` (`22,771`).
   - Contract-type approval (`A4_2`): `Consumer loans` (`625,256`) had `85.93%` approval (`10.28%` refused) vs `Cash loans` (`626,764`) with `42.50%` approval (`22.27%` refused, `35.16%` canceled).
   - Applicant-grain outcome profile (`A4_3`, `N = 307,511`): `Prior Refused (Zero Approvals)` (`599`) = **`10.85%`**, `Mixed (Approved + Refused)` (`99,695`) = **`10.32%`**, `Prior Approved (Zero Refusals)` (`190,370`) = **`7.08%`**, `No Previous Application` (`16,454`) = **`5.96%`**.
4. **Interpretation:** Prior credit refusals remain a potent risk signal even among borrowers who were subsequently approved on the current loan (`10.32%` vs `7.08%`). Note also that refused prior requests were much larger (`330,345` avg requested vs `179,499` for approved).
5. **Business Relevance:** Supports velocity and prior-refusal checks in application screening workflows.
6. **Limitations:** Only previously recorded Home Credit applications are observed; external rejections appear only indirectly in bureau enquiries.
7. **Follow-Up Investigation:** Break down `CODE_REJECT_REASON` among refused prior applications vs current `TARGET`.

---

## Analysis 5: Repayment Behavior & Delinquency (`05_repayment_behavior_delinquency.sql`)

1. **Business Question:** How do obligation-level installment discipline, POS DPD, and credit card utilization/delinquency predict payment difficulties on the current loan?
2. **SQL Approach:** Queried `vw_repayment_behavior` and `vw_borrower_risk_segments` (`307,511` rows), keeping `'No ... History'` explicit and using corrected Phase 2.2 obligation metrics (`avg_payment_timing_offset_days`, `avg_days_late_when_late`, `unpaid_or_missing_installments_count`) and valid `COUNT(SK_DPD)` denominators.
3. **Key Results:**
   - Installments (`A5_1`): `Has Unpaid / Missing Obligations` (`1,075`) = **`18.14%`** (mean late-only delay `22.13` days); `Has Partially Paid Obligations` (`2,034`) = **`14.60%`**; `High Late Rate (25%+)` (`32,489`) = **`12.11%`**; `Always Paid On-Time or Early` (`136,155`) = **`6.78%`**; `No Installment History` (`15,868`) = **`5.98%`**.
   - POS (`A5_2`): `Elevated DPD (31-90 days)` (`2,532`) = `11.41%` vs `Zero POS Delinquency` (`234,761`) = `7.72%`; `Severe DPD (91+)` (`4,642`) = `8.51%`.
   - Credit card utilization (`A5_3`, `86,905` cardholders): `Over-Limit (>100%)` (`1,004`) = **`25.50%`**, `High (60-100%)` (`20,074`) = **`14.02%`**, `No Valid Limit` (`869`) = `11.85%`, `Moderate (30-60%)` (`18,824`) = `8.85%`, `Low (10-30%)` (`12,556`) = `6.91%`, `Very Low (0-10%)` (`33,550`) = **`5.43%`**.
4. **Interpretation:** Unpaid/partially paid obligations and high/over-limit revolving card utilization are among the strongest behavioral risk signals in the entire platform (`18.14%` and `25.50%` default rates). Note that `Always Paid On-Time or Early` borrowers average `-15.26` days timing offset (paying ~2 weeks early).
5. **Business Relevance:** Justifies keeping obligation-grain installment splits and uncapped credit card utilization (`> 1.0`) in production risk scorecards and early-warning dashboards.
6. **Limitations:** Credit card metrics apply only to the `28.26%` (`86,905`) of applicants holding prior Home Credit cards; `Severe DPD (91+)` POS cohort (`8.51%`) likely reflects cured/aged historical disputes (`avg_max_dpd_with_tolerance = 28.04` vs `avg_pos_delinquent_months = 42.29%`).
7. **Follow-Up Investigation:** Examine recency weighting (last 6–12 months vs all-time history) for POS and credit card DPD.

---

## Analysis 6: Bureau Exposure & Leverage (`06_bureau_exposure_leverage.sql`)

1. **Business Question:** What is the strict pre-application external credit exposure across status and product types, and how do active account stacking and active leverage relate to default?
2. **SQL Approach:** Filtered `fact_bureau_accounts` strictly by `IS_STRICT_PRE_APP_BUREAU = 1` (documenting `504` excluded records: `155` Closed + `349` Active) and joined `agg_bureau_behavior` (`263,475` strict pre-app applicants) to `fact_applications` without treating `NULL` debt as zero.
3. **Key Results:**
   - Status exposure (`A6_1`): `Active` (`541,570` accounts, `217,097` borrowers) holds `284.48B` credit sum, `166.03B` debt, `51.38M` overdue (`65,266` accounts have `NULL` debt); `Closed` (`917,578` accounts) holds `224.58B` credit sum (`2.15B` debt); `Sold` (`5,653`); `Bad debt` (`20`).
   - Credit type (`A6_2`): `Microloan` holders (`3,449` borrowers) default at **`20.12%`** (`+12.05 pp`); `Credit card` (`172,022`) = `8.13%`; `Consumer credit` (`246,836`) = `7.67%`; `Car loan` (`19,554`) = `5.78%`; `Mortgage` (`14,303`) = **`5.16%`**.
   - Active accounts & leverage (`A6_3`, `N = 307,511`): `6+ Active Credits` (`12,535`) = **`13.38%`** vs `0 Active Credits` (`46,378`) = **`5.65%`**. Among `202,899` borrowers with valid active debt/credit denominators, `Over-Leveraged (>100%)` (`5,817`) = **`15.30%`**, `High (60-100%)` (`111,074`) = **`9.94%`**, `Moderate (25-60%)` (`48,705`) = `5.99%`, `Low (<25%)` (`37,303`) = **`5.12%`**. `No Pre-App Bureau History` (`44,036`) = `10.12%`.
4. **Interpretation:** Active credit stacking (`6+` open accounts) and high active leverage (`>60%` / `>100%`) strongly differentiate risk, while collateralized/secured external credit (`Mortgage`, `Car loan`) indicates materially lower default risk than high-cost `Microloan` borrowing (`20.12%`).
5. **Business Relevance:** Confirms why Phase 2.2 separated `bureau_active_debt_to_credit_ratio` (`202,899` valid borrowers) from the closed-diluted overall ratio.
6. **Limitations:** `65,266` active bureau accounts (`46,429` borrowers) lack `AMT_CREDIT_SUM_DEBT`, and `14,198` active-bureau borrowers have zero valid active ratio denominators (`6.90%` default rate).
7. **Follow-Up Investigation:** Analyze `bureau_loans_with_bb_history` and `bb_worst_dpd_status_code` among active-leverage cohorts.

---

## Analysis 7: Applicant Risk Segmentation (`07_applicant_risk_segmentation.sql`)

1. **Business Question:** How effectively do rule-based segmentation pillars separate risk individually and in combination across the full `307,511`-applicant portfolio?
2. **SQL Approach:** Unified 5-pillar single-dimension summary (`A7_1`) and 25-cell `external_score_band` × `repayment_behavior_tier` risk matrix (`A7_2`) over `vw_borrower_risk_segments` and `vw_borrower_credit_profile`. *(Descriptive segments only; not ML predictions or lending approvals.)*
3. **Key Results:**
   - Single-pillar spreads (`A7_1`): External Score (`23.14%` High Risk `<0.30` vs `2.41%` Low Risk `0.65+` -> `20.73 pp` spread); Active Bureau Leverage (`15.30%` Over-Leveraged vs `5.12%` Low `<25%` -> `10.18 pp` spread); Repayment Behavior (`11.00%` Severe/Unpaid vs `6.80%` Clean -> `4.20 pp` spread); Previous Applications (`10.85%` Refused-Only vs `5.96%` No Prior Apps -> `4.89 pp` spread).
   - 2D Matrix (`A7_2`): `High Risk (<0.30) + Severe/Unpaid Delinquency` (`1,047`, `0.34%` of portfolio) reaches **`27.79%`** default (`+19.72 pp`), while `Low Risk (0.65+) + Clean On-Time` (`27,719`, `9.01%`) sits at **`1.97%`** (`-6.10 pp`) — a **`14.1x`** empirical risk spread. Even within `Low Risk (0.65+)`, `Severe/Unpaid Delinquency` (`1,575`) nearly doubles default risk vs `Clean On-Time` (`3.68%` vs `1.97%`).
4. **Interpretation:** Internal repayment discipline provides additive risk stratification *within* every external credit score tier, proving that combining external bureau signals with internal behavioral history outperforms either pillar alone.
5. **Business Relevance:** Forms the exact analytical backbone for Phase 5 dashboard risk-matrix heatmaps and executive underwriting cohort reporting.
6. **Limitations:** Rule-based cutoffs are static descriptive bins and do not optimize non-linear interaction weights.
7. **Follow-Up Investigation:** Extend the matrix to 3 dimensions (`external_score_band` × `bureau_leverage_band` × `repayment_behavior_tier`) for high-volume middle bands (`0.30-0.50` and `0.50-0.65`).

---

## Analysis 8: Advanced Analytical SQL (`08_advanced_analytical_sql.sql`)

1. **Business Question:** What deeper structural patterns emerge from Pareto occupation concentration, decile step-changes, sequential prior-decision trajectories, and age-by-product cohorts?
2. **SQL Approach:** Multi-CTE pipelines with `RANK()`, `DENSE_RANK()`, `NTILE(10)`, `LAG()`/`LEAD()`, `ROW_NUMBER()`, cumulative `SUM() OVER (...)`, and `QUANTILE_CONT` across `fact_applications`, `fact_previous_applications`, `vw_application_risk_overview`, and `vw_borrower_risk_segments`.
3. **Key Results:**
   - Occupation Pareto (`A8_1`): Top 4 volume groups (`Missing/Unreported` `25.29%`, `Laborers` `23.52%`, `Sales staff` `12.46%`, `Drivers` `8.49%`) account for **`69.75%`** of all portfolio defaults (`17,315 / 24,825`). Highest-rate occupation `Low-skill Laborers` (`2,093`, `17.15%`) ranks #1 in risk but #13 in total defaults (`1.45%` share).
   - Score Deciles (`A8_2`): Moving from Decile 1 (`22.93%`) to Decile 2 (`14.51%`) drops default rate by **`-8.42 pp`**, and Decile 2 to Decile 3 (`10.50%`) by **`-4.01 pp`**; Deciles 1–3 capture **`59.40%`** of all scored defaults.
   - Decision Trajectory (`A8_3`): Returning multi-app applicants whose last two decisions were `Refused -> Refused` (`11,320`, avg `56.2` days apart) default at **`14.69%`** vs **`9.43%`** for `Refused -> Approved` (`13,432`, avg `349.1` days apart) and **`6.45%`** for `Approved -> Approved` (`91,929`, avg `517.1` days apart).
   - Age × Contract (`A8_4`): Within both `Cash loans` and `Revolving loans`, default rate decreases monotonically with age (`Under 25`: `13.30%` Cash / `9.41%` Revolving -> `55+`: `5.34%` Cash / `3.48%` Revolving), alongside rising `mean_ext_score` (`0.3715` -> `0.5478`).
4. **Interpretation:** Rapid repeat applications after a refusal (`~56` days between `Refused -> Refused` or `~16` days between `Canceled -> Refused` at `11.55%`) strongly mark credit distress, whereas borrowers who waited ~1 year (`349.1` days) before securing approval (`Refused -> Approved`) exhibit substantially lower risk (`9.43%`).
5. **Business Relevance:** Identifies actionable cooling-off / re-application velocity signals and concentrates portfolio monitoring on high-volume occupations (`Laborers`, `Drivers`, `Sales staff`) and younger borrowers (`<35`).
6. **Limitations:** `A8_3` excludes borrowers with `<2` prior Home Credit applications and filters trajectories with `<500` applicants (`HAVING COUNT(*) >= 500`).
7. **Follow-Up Investigation:** Analyze time-between-applications (`<30` days vs `>180` days) explicitly for `Refused -> Approved` borrowers.
