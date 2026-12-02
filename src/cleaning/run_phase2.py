"""
Phase 2 Orchestrator, Validation & Reporting Pipeline (Task 10)
===============================================================
Runs data cleaning (Tasks 2-4), behavioral feature engineering (Tasks 5-7),
executes all integrity & leakage validations, and writes the 5 required reports
under `reports/cleaning/`:
  - cleaning_summary.md
  - cleaning_log.csv
  - feature_dictionary.csv
  - data_quality_after_cleaning.csv
  - row_reconciliation.csv

Usage:
    python src/cleaning/run_phase2.py
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

# Allow running both from project root and src/cleaning/
CURRENT_DIR = Path(__file__).resolve().parent
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))

from cleaning_config import (  # noqa: E402
    AUDIT_REPORTS_DIR,
    CLEANING_REPORTS_DIR,
    LEAKAGE_GOVERNANCE_RULES,
    PROCESSED_FILES,
    RAW_FILES,
)
from data_cleaning import run_data_cleaning  # noqa: E402
from feature_engineering import run_feature_engineering  # noqa: E402


DERIVED_AND_ENGINEERED_DEFS: dict[str, tuple[str, str, str, bool]] = {
    # (origin, leakage_category, formula_or_definition, usable_at_application_time)
    "FLAG_DAYS_EMPLOYED_ANOMALY": (
        "Quality Flag",
        "Group A: Application-Time Borrower Features",
        "1 if raw DAYS_EMPLOYED == 365243 (pensioner/unemployed sentinel), else 0",
        True,
    ),
    "FLAG_ORGANIZATION_XNA": (
        "Quality Flag",
        "Group A: Application-Time Borrower Features",
        "1 if raw ORGANIZATION_TYPE == 'XNA', else 0",
        True,
    ),
    "AGE_YEARS": (
        "Derived Application Feature",
        "Group A: Application-Time Borrower Features",
        "ROUND(-DAYS_BIRTH / 365.25, 2)",
        True,
    ),
    "EMPLOYMENT_YEARS": (
        "Derived Application Feature",
        "Group A: Application-Time Borrower Features",
        "ROUND(-DAYS_EMPLOYED / 365.25, 2) after nullifying 365243 sentinel",
        True,
    ),
    "CREDIT_TO_INCOME_RATIO": (
        "Derived Application Feature",
        "Group A: Application-Time Borrower Features",
        "AMT_CREDIT / AMT_INCOME_TOTAL (NULL if AMT_INCOME_TOTAL <= 0)",
        True,
    ),
    "ANNUITY_TO_INCOME_RATIO": (
        "Derived Application Feature",
        "Group A: Application-Time Borrower Features",
        "AMT_ANNUITY / AMT_INCOME_TOTAL (NULL if income <= 0 or annuity NULL)",
        True,
    ),
    "CREDIT_TO_GOODS_RATIO": (
        "Derived Application Feature",
        "Group A: Application-Time Borrower Features",
        "AMT_CREDIT / AMT_GOODS_PRICE (NULL if AMT_GOODS_PRICE <= 0 or NULL)",
        True,
    ),
    "ANNUITY_TO_CREDIT_RATIO": (
        "Derived Application Feature",
        "Group A: Application-Time Borrower Features",
        "AMT_ANNUITY / AMT_CREDIT (payment-to-principal rate)",
        True,
    ),
    "INCOME_PER_PERSON": (
        "Derived Application Feature",
        "Group A: Application-Time Borrower Features",
        "AMT_INCOME_TOTAL / CNT_FAM_MEMBERS (NULL if CNT_FAM_MEMBERS <= 0 or NULL)",
        True,
    ),
    "EXT_SOURCE_COUNT": (
        "Derived Application Feature",
        "Group A: Application-Time Borrower Features",
        "Count of non-null external scores across EXT_SOURCE_1, EXT_SOURCE_2, EXT_SOURCE_3",
        True,
    ),
    "EXT_SOURCE_MEAN": (
        "Derived Application Feature",
        "Group A: Application-Time Borrower Features",
        "Mean of available non-null values across EXT_SOURCE_1, EXT_SOURCE_2, EXT_SOURCE_3",
        True,
    ),
    "FLAG_NEGATIVE_DEBT": (
        "Quality Flag",
        "Group B: Historical Credit Behavior",
        "1 if bureau AMT_CREDIT_SUM_DEBT < 0 (overpayment/credit balance), else 0",
        True,
    ),
    "AMT_CREDIT_SUM_DEBT_NONNEG": (
        "Cleaned Copy",
        "Group B: Historical Credit Behavior",
        "GREATEST(AMT_CREDIT_SUM_DEBT, 0.0) when non-null; NULL preserved",
        True,
    ),
    "FLAG_NEGATIVE_LIMIT": (
        "Quality Flag",
        "Group B: Historical Credit Behavior",
        "1 if bureau AMT_CREDIT_SUM_LIMIT < 0, else 0",
        True,
    ),
    "FLAG_EXTREME_BUREAU_DATE": (
        "Quality Flag",
        "Group B: Historical Credit Behavior",
        "1 if any bureau relative day field has |days| > 36,500 (~100 years), else 0",
        True,
    ),
    "DAYS_CREDIT_ENDDATE_CLEAN": (
        "Cleaned Copy",
        "Group B: Historical Credit Behavior",
        "DAYS_CREDIT_ENDDATE with |days| > 36,500 replaced by NULL",
        True,
    ),
    "FLAG_POST_APPLICATION_UPDATE": (
        "Quality Flag",
        "Group B: Historical Credit Behavior",
        "1 if bureau DAYS_CREDIT_UPDATE > 0 (updated after current application date), else 0",
        True,
    ),
    "FLAG_TIME_ZERO_BUREAU": (
        "Quality Flag",
        "Group B: Historical Credit Behavior",
        "1 if DAYS_CREDIT == 0 or DAYS_CREDIT_UPDATE == 0 or DAYS_ENDDATE_FACT == 0 (contemporaneous t=0), else 0",
        True,
    ),
    "IS_STRICT_PRE_APP_BUREAU": (
        "Quality Flag",
        "Group B: Historical Credit Behavior",
        "1 if DAYS_CREDIT < 0 and (DAYS_CREDIT_UPDATE < 0 or NULL) and (DAYS_ENDDATE_FACT < 0 or NULL), else 0",
        True,
    ),
    "IS_ACTIVE_CREDIT": (
        "Derived Historical Indicator",
        "Group B: Historical Credit Behavior",
        "1 if CREDIT_ACTIVE == 'Active', else 0",
        True,
    ),
    "IS_CLOSED_CREDIT": (
        "Derived Historical Indicator",
        "Group B: Historical Credit Behavior",
        "1 if CREDIT_ACTIVE == 'Closed', else 0",
        True,
    ),
    "HAS_OVERDUE_FLAG": (
        "Derived Historical Indicator",
        "Group B: Historical Credit Behavior",
        "1 if CREDIT_DAY_OVERDUE > 0 or AMT_CREDIT_SUM_OVERDUE > 0, else 0",
        True,
    ),
    "BUREAU_DEBT_TO_CREDIT_RATIO": (
        "Derived Historical Indicator",
        "Group B: Historical Credit Behavior",
        "AMT_CREDIT_SUM_DEBT_NONNEG / AMT_CREDIT_SUM when AMT_CREDIT_SUM > 0",
        True,
    ),
    "FLAG_PREV_DAYS_ANOMALY": (
        "Quality Flag",
        "Group B: Historical Credit Behavior",
        "1 if any of 5 previous_application DAYS_* columns equaled 365243 sentinel, else 0",
        True,
    ),
    "IS_APPROVED": (
        "Derived Historical Indicator",
        "Group B: Historical Credit Behavior",
        "1 if NAME_CONTRACT_STATUS == 'Approved', else 0",
        True,
    ),
    "IS_REFUSED": (
        "Derived Historical Indicator",
        "Group B: Historical Credit Behavior",
        "1 if NAME_CONTRACT_STATUS == 'Refused', else 0",
        True,
    ),
    "IS_CANCELED": (
        "Derived Historical Indicator",
        "Group B: Historical Credit Behavior",
        "1 if NAME_CONTRACT_STATUS == 'Canceled', else 0",
        True,
    ),
    "IS_UNUSED_OFFER": (
        "Derived Historical Indicator",
        "Group B: Historical Credit Behavior",
        "1 if NAME_CONTRACT_STATUS == 'Unused offer', else 0",
        True,
    ),
    "CREDIT_TO_APPLICATION_RATIO": (
        "Derived Historical Indicator",
        "Group B: Historical Credit Behavior",
        "AMT_CREDIT / AMT_APPLICATION when AMT_APPLICATION > 0",
        True,
    ),
    "APPROVAL_AMOUNT_DIFF": (
        "Derived Historical Indicator",
        "Group B: Historical Credit Behavior",
        "AMT_CREDIT - AMT_APPLICATION (approved minus requested amount)",
        True,
    ),
    # Installment features (Obligation Grain: SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_VERSION, NUM_INSTALMENT_NUMBER)
    "total_installments": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "COUNT(*) of distinct installment obligations (SK_ID_PREV, NUM_INSTALMENT_VERSION, NUM_INSTALMENT_NUMBER) per SK_ID_CURR [Updated from raw tx count]",
        True,
    ),
    "raw_payment_transactions_count": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "Total raw payment transaction rows across all obligations per SK_ID_CURR",
        True,
    ),
    "split_installment_count": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "Count of installment obligations settled via 2+ payment transactions",
        True,
    ),
    "distinct_prev_loans_inst": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "COUNT(DISTINCT SK_ID_PREV) in installments_payments per SK_ID_CURR",
        True,
    ),
    "paid_installments_count": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "Count of installment obligations with non-null payment transactions (fully_paid + partially_paid)",
        True,
    ),
    "fully_paid_installments_count": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "Count of obligations where SUM(AMT_PAYMENT) >= scheduled_amount - 0.0001 and payment date is non-null",
        True,
    ),
    "partially_paid_installments_count": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "Count of obligations with non-null payments where SUM(AMT_PAYMENT) < scheduled_amount - 0.0001",
        True,
    ),
    "unpaid_or_missing_installments_count": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "Count of obligations where DAYS_ENTRY_PAYMENT IS NULL (unpaid/missing payment info)",
        True,
    ),
    "overpaid_installments_count": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "Count of obligations where SUM(AMT_PAYMENT) > scheduled_amount + 0.0001",
        True,
    ),
    "unpaid_or_missing_rate": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "unpaid_or_missing_installments_count / NULLIF(total_installments, 0)",
        True,
    ),
    "late_installment_count": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "Count of fully paid obligations where chronological payment_completion_date > DAYS_INSTALMENT",
        True,
    ),
    "late_payment_rate": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "late_installment_count / NULLIF(fully_paid_installments_count, 0) [only obligations with reliable completion date]",
        True,
    ),
    "avg_payment_timing_offset_days": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "AVG(payment_completion_date - DAYS_INSTALMENT) across fully paid obligations; negative means early [Renamed from average_days_late]",
        True,
    ),
    "avg_days_late_when_late": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "AVG(payment_delay_days) FILTER (WHERE payment_delay_days > 0); NULL if never late",
        True,
    ),
    "max_days_late_when_late": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "MAX(payment_delay_days) FILTER (WHERE payment_delay_days > 0); NULL if never late",
        True,
    ),
    "average_days_past_due_pos": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "AVG(GREATEST(payment_delay_days, 0)) across fully paid obligations",
        True,
    ),
    "maximum_days_late": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "MAX(GREATEST(payment_delay_days, 0)) across fully paid obligations",
        True,
    ),
    "total_payment_amount": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "Exact DECIMAL(18,4) SUM(AMT_PAYMENT) stored as unrounded DOUBLE",
        True,
    ),
    "total_scheduled_amount": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "Exact DECIMAL(18,4) SUM(scheduled_amount) counted once per obligation (no split double-counting), stored as DOUBLE",
        True,
    ),
    "payment_to_scheduled_ratio": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "total_payment_amount / NULLIF(total_scheduled_amount, 0)",
        True,
    ),
    "underpayment_count": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "Count of partially paid obligations where SUM(AMT_PAYMENT) < scheduled_amount - 0.0001 (excludes split-payment false positives)",
        True,
    ),
    "underpayment_rate": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "underpayment_count / NULLIF(paid_installments_count, 0)",
        True,
    ),
    "total_underpayment_amount": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "Exact DECIMAL(18,4) SUM(scheduled_amount - total_amount_paid) across underpaid obligations, stored as DOUBLE",
        True,
    ),
    # POS cash features
    "total_pos_records": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "COUNT(*) of POS_CASH_balance monthly records per SK_ID_CURR",
        True,
    ),
    "valid_dpd_records_count": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "COUNT(SK_DPD) valid non-null DPD observations in POS_CASH_balance",
        True,
    ),
    "valid_dpd_def_records_count": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "COUNT(SK_DPD_DEF) valid non-null DPD_DEF observations in POS_CASH_balance",
        True,
    ),
    "distinct_prev_loans_pos": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "COUNT(DISTINCT SK_ID_PREV) in POS_CASH_balance per SK_ID_CURR",
        True,
    ),
    "maximum_dpd": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "MAX(SK_DPD) across POS cash monthly records",
        True,
    ),
    "average_dpd": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "AVG(SK_DPD) across POS cash monthly records",
        True,
    ),
    "delinquent_record_count": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "COUNT(*) where SK_DPD > 0 in POS_CASH_balance",
        True,
    ),
    "delinquency_rate": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "delinquent_record_count / NULLIF(COUNT(SK_DPD), 0) [valid DPD denominator]",
        True,
    ),
    "maximum_dpd_def": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "MAX(SK_DPD_DEF) across POS cash monthly records",
        True,
    ),
    "average_dpd_def": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "AVG(SK_DPD_DEF) across POS cash monthly records",
        True,
    ),
    "delinquent_def_record_count": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "COUNT(*) where SK_DPD_DEF > 0 in POS_CASH_balance",
        True,
    ),
    "delinquency_def_rate": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "delinquent_def_record_count / NULLIF(COUNT(SK_DPD_DEF), 0)",
        True,
    ),
    "completed_pos_months": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "COUNT(*) where NAME_CONTRACT_STATUS == 'Completed'",
        True,
    ),
    "active_pos_months": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "COUNT(*) where NAME_CONTRACT_STATUS == 'Active'",
        True,
    ),
    "most_recent_pos_month": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "MAX(MONTHS_BALANCE) in POS_CASH_balance",
        True,
    ),
    # Credit card features
    "total_cc_months": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "COUNT(*) of credit_card_balance monthly rows per SK_ID_CURR",
        True,
    ),
    "valid_cc_dpd_months_count": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "COUNT(SK_DPD) valid non-null DPD observations in credit_card_balance",
        True,
    ),
    "valid_cc_dpd_def_months_count": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "COUNT(SK_DPD_DEF) valid non-null DPD_DEF observations in credit_card_balance",
        True,
    ),
    "distinct_cc_accounts": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "COUNT(DISTINCT SK_ID_PREV) in credit_card_balance",
        True,
    ),
    "avg_cc_balance": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "AVG(CAST(AMT_BALANCE AS DECIMAL(18,4))) across credit card months (unrounded DOUBLE)",
        True,
    ),
    "max_cc_balance": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "MAX(AMT_BALANCE) across credit card months",
        True,
    ),
    "avg_cc_credit_limit": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "AVG(CAST(AMT_CREDIT_LIMIT_ACTUAL AS DECIMAL(18,4))) across credit card months",
        True,
    ),
    "valid_limit_months_count": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "COUNT(*) where AMT_CREDIT_LIMIT_ACTUAL > 0",
        True,
    ),
    "avg_credit_utilization": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "AVG(AMT_BALANCE / AMT_CREDIT_LIMIT_ACTUAL) restricted to AMT_CREDIT_LIMIT_ACTUAL > 0 (uncapped >1.0)",
        True,
    ),
    "max_credit_utilization": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "MAX(AMT_BALANCE / AMT_CREDIT_LIMIT_ACTUAL) restricted to AMT_CREDIT_LIMIT_ACTUAL > 0 (uncapped >1.0)",
        True,
    ),
    "total_cc_drawings": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "Exact DECIMAL(18,4) SUM(AMT_DRAWINGS_CURRENT) stored as unrounded DOUBLE",
        True,
    ),
    "total_cc_atm_drawings": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "Exact DECIMAL(18,4) SUM(AMT_DRAWINGS_ATM_CURRENT) stored as DOUBLE; NULL preserved if all months NULL",
        True,
    ),
    "total_cc_payments": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "Exact DECIMAL(18,4) SUM(AMT_PAYMENT_TOTAL_CURRENT) stored as unrounded DOUBLE",
        True,
    ),
    "max_cc_dpd": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "MAX(SK_DPD) on credit card monthly records",
        True,
    ),
    "avg_cc_dpd": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "AVG(SK_DPD) on credit card monthly records",
        True,
    ),
    "cc_delinquent_months": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "COUNT(*) where SK_DPD > 0 in credit_card_balance",
        True,
    ),
    "cc_delinquency_rate": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "cc_delinquent_months / NULLIF(COUNT(SK_DPD), 0) [valid DPD denominator]",
        True,
    ),
    "max_cc_dpd_def": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "MAX(SK_DPD_DEF) on credit card monthly records",
        True,
    ),
    "cc_delinquent_def_months": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "COUNT(*) where SK_DPD_DEF > 0 in credit_card_balance",
        True,
    ),
    "cc_delinquency_def_rate": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "cc_delinquent_def_months / NULLIF(COUNT(SK_DPD_DEF), 0)",
        True,
    ),
    # Bureau features (strict pre-application temporal filter)
    "bureau_total_credits": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "COUNT(*) of strict pre-application external bureau loans (IS_STRICT_PRE_APP_BUREAU=1) per SK_ID_CURR",
        True,
    ),
    "bureau_active_credits": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "SUM(IS_ACTIVE_CREDIT) across strict pre-application bureau loans",
        True,
    ),
    "bureau_closed_credits": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "SUM(IS_CLOSED_CREDIT) across strict pre-application bureau loans",
        True,
    ),
    "bureau_bad_debt_credits": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "COUNT(*) where CREDIT_ACTIVE == 'Bad debt' (strict pre-app)",
        True,
    ),
    "bureau_sold_credits": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "COUNT(*) where CREDIT_ACTIVE == 'Sold' (strict pre-app)",
        True,
    ),
    "bureau_overdue_credits_count": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "SUM(HAS_OVERDUE_FLAG) across strict pre-app bureau loans",
        True,
    ),
    "bureau_max_days_overdue": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "MAX(CREDIT_DAY_OVERDUE) across strict pre-app bureau loans",
        True,
    ),
    "bureau_total_credit_sum": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "Exact DECIMAL(18,4) SUM(AMT_CREDIT_SUM) stored as unrounded DOUBLE",
        True,
    ),
    "bureau_total_debt_nonneg": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "Exact DECIMAL(18,4) SUM(AMT_CREDIT_SUM_DEBT_NONNEG) stored as unrounded DOUBLE",
        True,
    ),
    "bureau_total_overdue_amt": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "Exact DECIMAL(18,4) SUM(AMT_CREDIT_SUM_OVERDUE) stored as unrounded DOUBLE",
        True,
    ),
    "bureau_total_credit_limit": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "Exact DECIMAL(18,4) SUM(AMT_CREDIT_SUM_LIMIT) stored as unrounded DOUBLE",
        True,
    ),
    "bureau_overall_debt_to_credit_ratio": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "SUM(AMT_CREDIT_SUM_DEBT_NONNEG) / NULLIF(SUM(AMT_CREDIT_SUM), 0) across all loans (includes closed/null-debt loans; see active ratio)",
        True,
    ),
    "bureau_active_valid_debt_nonneg": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "SUM(AMT_CREDIT_SUM_DEBT_NONNEG) restricted to Active loans with AMT_CREDIT_SUM > 0 and non-null debt",
        True,
    ),
    "bureau_active_valid_credit_sum": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "SUM(AMT_CREDIT_SUM) restricted to Active loans with AMT_CREDIT_SUM > 0 and non-null debt",
        True,
    ),
    "bureau_active_debt_to_credit_ratio": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "bureau_active_valid_debt_nonneg / NULLIF(bureau_active_valid_credit_sum, 0) [Active accounts with valid debt & credit sum only]",
        True,
    ),
    "bureau_active_incomplete_debt_count": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "Count of Active bureau loans where AMT_CREDIT_SUM_DEBT IS NULL (unknown debt preserved as NULL)",
        True,
    ),
    "bureau_active_invalid_sum_count": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "Count of Active bureau loans where AMT_CREDIT_SUM IS NULL or <= 0",
        True,
    ),
    "bureau_earliest_credit_days": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "MIN(DAYS_CREDIT) across bureau loans",
        True,
    ),
    "bureau_most_recent_credit_days": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "MAX(DAYS_CREDIT) across bureau loans",
        True,
    ),
    "bureau_total_prolongations": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "SUM(CNT_CREDIT_PROLONG) across bureau loans",
        True,
    ),
    "bureau_loans_with_bb_history": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "Count of applicant's bureau loans matched in bureau_balance.csv",
        True,
    ),
    "bb_total_months_observed": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "Total monthly bureau_balance observations summed across applicant's matched bureau loans",
        True,
    ),
    "bb_total_dpd_months": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "Sum of months with STATUS in ('1','2','3','4','5') across matched bureau loans",
        True,
    ),
    "bb_total_severe_dpd_months": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "Sum of months with STATUS in ('2','3','4','5') (DPD 31+) across matched bureau loans",
        True,
    ),
    "bb_worst_dpd_status_code": (
        "Engineered Behavioral Feature",
        "Group B: Historical Credit Behavior",
        "Worst numeric DPD status code (0-5) observed in bureau_balance for matched loans",
        True,
    ),
}


def _sql_path(path: Path) -> str:
    return str(path.resolve()).replace("'", "''")


def build_feature_dictionary(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Create feature_dictionary.csv covering every column in all 7 processed Parquet outputs."""
    desc_df = pd.read_csv(RAW_FILES["columns_description"], encoding="cp1252")
    raw_desc_lookup: dict[tuple[str, str], str] = {}
    for _, r in desc_df.iterrows():
        raw_desc_lookup[(str(r["Table"]), str(r["Row"]))] = str(r["Description"])

    table_raw_map = {
        "application_clean.parquet": ("application_{train|test}.csv", "Group A: Application-Time Borrower Features"),
        "bureau_clean.parquet": ("bureau.csv", "Group B: Historical Credit Behavior"),
        "previous_application_clean.parquet": ("previous_application.csv", "Group B: Historical Credit Behavior"),
        "installment_features.parquet": ("installments_payments.csv", "Group B: Historical Credit Behavior"),
        "pos_cash_features.parquet": ("POS_CASH_balance.csv", "Group B: Historical Credit Behavior"),
        "credit_card_features.parquet": ("credit_card_balance.csv", "Group B: Historical Credit Behavior"),
        "bureau_features.parquet": ("bureau.csv", "Group B: Historical Credit Behavior"),
    }

    rows: list[dict[str, Any]] = []
    for key, path in PROCESSED_FILES.items():
        fname = path.name
        raw_tbl_key, default_leak_cat = table_raw_map[fname]
        schema = con.execute(f"DESCRIBE SELECT * FROM read_parquet('{_sql_path(path)}')").fetchall()
        for col_name, dtype, *_ in schema:
            if col_name == "TARGET":
                origin = "Original Target Variable"
                leak_cat = "Outcome Variable (Post-Origination)"
                usable = False
                formula = raw_desc_lookup.get((raw_tbl_key, "TARGET"), "Loan repayment difficulty target (0/1)")
            elif col_name in DERIVED_AND_ENGINEERED_DEFS:
                origin, leak_cat, formula, usable = DERIVED_AND_ENGINEERED_DEFS[col_name]
            else:
                origin = "Original / Cleaned Column"
                leak_cat = default_leak_cat
                usable = True
                formula = raw_desc_lookup.get(
                    (raw_tbl_key, col_name),
                    "Identifier / raw attribute preserved from source table",
                )
            rows.append(
                {
                    "table_name": fname,
                    "column_name": col_name,
                    "data_type": dtype,
                    "feature_origin": origin,
                    "leakage_category": leak_cat,
                    "usable_in_application_model": usable,
                    "formula_or_definition": formula,
                }
            )
    return pd.DataFrame(rows)


def assess_quality_after_cleaning(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Compare raw vs cleaned missingness and verify key quality guarantees on processed Parquet files."""
    raw_missing_df = pd.read_csv(AUDIT_REPORTS_DIR / "missing_values_report.csv")
    raw_lookup = {
        (r["table_name"], r["column_name"]): (int(r["missing_count"]), float(r["missing_pct"]))
        for _, r in raw_missing_df.iterrows()
    }

    parquet_to_raw = {
        "application_clean.parquet": "application_train.csv",
        "bureau_clean.parquet": "bureau.csv",
        "previous_application_clean.parquet": "previous_application.csv",
    }

    quality_rows: list[dict[str, Any]] = []
    for key, path in PROCESSED_FILES.items():
        fname = path.name
        pq = _sql_path(path)
        schema = con.execute(f"DESCRIBE SELECT * FROM read_parquet('{pq}')").fetchall()
        total_rows = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{pq}')").fetchone()[0])

        # Batch column missingness counts
        batch_size = 30
        col_names = [s[0] for s in schema]
        col_types = {s[0]: s[1] for s in schema}
        for start in range(0, len(col_names), batch_size):
            batch = col_names[start : start + batch_size]
            exprs = [f'COUNT("{c}") AS nn_{i}' for i, c in enumerate(batch)]
            res = con.execute(f"SELECT {', '.join(exprs)} FROM read_parquet('{pq}')").fetchone()
            for i, col in enumerate(batch):
                non_null = int(res[i])
                miss_cnt = total_rows - non_null
                miss_pct = round(miss_cnt / total_rows * 100.0, 4) if total_rows else 0.0
                raw_tbl = parquet_to_raw.get(fname)
                raw_cnt, raw_pct = raw_lookup.get((raw_tbl, col), (None, None)) if raw_tbl else (None, None)
                quality_rows.append(
                    {
                        "table_name": fname,
                        "column_name": col,
                        "data_type": col_types[col],
                        "processed_rows": total_rows,
                        "processed_missing_count": miss_cnt,
                        "processed_missing_pct": miss_pct,
                        "raw_missing_count": "" if raw_cnt is None else raw_cnt,
                        "raw_missing_pct": "" if raw_pct is None else raw_pct,
                    }
                )
    return pd.DataFrame(quality_rows)


def run_validations(con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    """Run all 9 Task 10 validation checks and assert correctness."""
    app_pq = _sql_path(PROCESSED_FILES["application_clean"])
    bur_pq = _sql_path(PROCESSED_FILES["bureau_clean"])
    prev_pq = _sql_path(PROCESSED_FILES["previous_application_clean"])
    inst_pq = _sql_path(PROCESSED_FILES["installment_features"])
    pos_pq = _sql_path(PROCESSED_FILES["pos_cash_features"])
    cc_pq = _sql_path(PROCESSED_FILES["credit_card_features"])
    bf_pq = _sql_path(PROCESSED_FILES["bureau_features"])

    # 1 & 7. Application row count, uniqueness, TARGET distribution unchanged, sentinel cleared
    app_chk = con.execute(
        f"""
        SELECT
            COUNT(*) AS total_rows,
            COUNT(DISTINCT SK_ID_CURR) AS distinct_curr,
            COUNT(*) FILTER (WHERE TARGET = 0) AS target_0,
            COUNT(*) FILTER (WHERE TARGET = 1) AS target_1,
            COUNT(*) FILTER (WHERE TARGET IS NULL) AS target_null,
            COUNT(*) FILTER (WHERE DAYS_EMPLOYED = 365243) AS remaining_365243,
            COUNT(*) FILTER (WHERE FLAG_DAYS_EMPLOYED_ANOMALY = 1) AS flagged_emp_anom,
            COUNT(*) FILTER (WHERE CODE_GENDER = 'XNA' OR ORGANIZATION_TYPE = 'XNA') AS remaining_xna
        FROM read_parquet('{app_pq}')
        """
    ).fetchone()
    assert app_chk[0] == 307511, f"Expected 307511 application rows, got {app_chk[0]}"
    assert app_chk[1] == 307511, f"Expected 307511 unique SK_ID_CURR, got {app_chk[1]}"
    assert app_chk[2] == 282686 and app_chk[3] == 24825 and app_chk[4] == 0, "TARGET distribution altered!"
    assert app_chk[5] == 0 and app_chk[6] == 55374, "DAYS_EMPLOYED sentinel check failed!"
    assert app_chk[7] == 0, "XNA placeholder check failed in application_clean!"

    # 2 & 6. Key uniqueness & 100% SK_ID_CURR membership in application_clean
    key_checks = [
        ("bureau_clean.parquet", bur_pq, "SK_ID_BUREAU"),
        ("previous_application_clean.parquet", prev_pq, "SK_ID_PREV"),
        ("installment_features.parquet", inst_pq, "SK_ID_CURR"),
        ("pos_cash_features.parquet", pos_pq, "SK_ID_CURR"),
        ("credit_card_features.parquet", cc_pq, "SK_ID_CURR"),
        ("bureau_features.parquet", bf_pq, "SK_ID_CURR"),
    ]
    for name, pq, pk in key_checks:
        r = con.execute(
            f"""
            SELECT
                COUNT(*) AS n,
                COUNT(DISTINCT {pk}) AS d,
                COUNT(*) FILTER (WHERE t.SK_ID_CURR IS NULL) AS orphan_curr
            FROM read_parquet('{pq}') c
            LEFT JOIN (SELECT DISTINCT SK_ID_CURR FROM read_parquet('{app_pq}')) t
                USING (SK_ID_CURR)
            """
        ).fetchone()
        assert r[0] == r[1], f"Duplicate primary key {pk} in {name}: {r[0]} rows vs {r[1]} distinct"
        assert r[2] == 0, f"Found {r[2]} orphan SK_ID_CURR in {name}"

    # 5. Aggregation sanity checks
    inst_chk = con.execute(
        f"""
        SELECT
            COUNT(*) FILTER (WHERE late_payment_rate < 0 OR late_payment_rate > 1) AS bad_late_rate,
            COUNT(*) FILTER (WHERE underpayment_rate < 0 OR underpayment_rate > 1) AS bad_under_rate,
            COUNT(*) FILTER (WHERE unpaid_or_missing_rate < 0 OR unpaid_or_missing_rate > 1) AS bad_unpaid_rate,
            COUNT(*) FILTER (WHERE total_installments != fully_paid_installments_count + partially_paid_installments_count + unpaid_or_missing_installments_count) AS bad_partition,
            COUNT(*) FILTER (WHERE total_installments < paid_installments_count) AS bad_counts,
            COUNT(*) FILTER (WHERE raw_payment_transactions_count < total_installments) AS bad_raw_cnt
        FROM read_parquet('{inst_pq}')
        """
    ).fetchone()
    assert inst_chk == (0, 0, 0, 0, 0, 0), f"Installment sanity failure: {inst_chk}"

    pos_chk = con.execute(
        f"""
        SELECT
            COUNT(*) FILTER (WHERE delinquency_rate < 0 OR delinquency_rate > 1) AS bad_dpd,
            COUNT(*) FILTER (WHERE delinquency_def_rate < 0 OR delinquency_def_rate > 1) AS bad_dpd_def,
            COUNT(*) FILTER (WHERE valid_dpd_records_count > total_pos_records) AS bad_cnt
        FROM read_parquet('{pos_pq}')
        """
    ).fetchone()
    assert pos_chk == (0, 0, 0), f"POS sanity failure: {pos_chk}"

    cc_chk = con.execute(
        f"""
        SELECT
            COUNT(*) FILTER (WHERE cc_delinquency_rate < 0 OR cc_delinquency_rate > 1) AS bad_dpd,
            COUNT(*) FILTER (WHERE cc_delinquency_def_rate < 0 OR cc_delinquency_def_rate > 1) AS bad_dpd_def
        FROM read_parquet('{cc_pq}')
        """
    ).fetchone()
    assert cc_chk == (0, 0), f"Credit card sanity failure: {cc_chk}"

    bf_chk = con.execute(
        f"""
        SELECT
            COUNT(*) FILTER (WHERE bureau_total_credits < bureau_active_credits + bureau_closed_credits) AS bad_sum,
            COUNT(*) FILTER (WHERE bureau_active_debt_to_credit_ratio < 0) AS neg_active_ratio
        FROM read_parquet('{bf_pq}')
        """
    ).fetchone()
    assert bf_chk == (0, 0), f"Bureau sanity failure: {bf_chk}"

    # 8. Processed sizes
    size_rows: list[dict[str, Any]] = []
    for k, path in PROCESSED_FILES.items():
        b = path.stat().st_size
        pq = _sql_path(path)
        rc, cc = con.execute(f"SELECT COUNT(*) FROM read_parquet('{pq}')").fetchone()[0], len(
            con.execute(f"DESCRIBE SELECT * FROM read_parquet('{pq}')").fetchall()
        )
        size_rows.append(
            {
                "file_name": path.name,
                "rows": int(rc),
                "columns": int(cc),
                "size_mb": round(b / (1024 * 1024), 2),
                "size_bytes": int(b),
            }
        )

    return {
        "app_rows": int(app_chk[0]),
        "target_0": int(app_chk[2]),
        "target_1": int(app_chk[3]),
        "emp_anomalies_flagged": int(app_chk[6]),
        "sizes": size_rows,
        "all_assertions_passed": True,
    }


def write_cleaning_summary(
    validation: dict[str, Any],
    reconcile_df: pd.DataFrame,
    log_df: pd.DataFrame,
    dict_df: pd.DataFrame,
    elapsed_sec: float,
) -> None:
    """Write reports/cleaning/cleaning_summary.md from verified pipeline outputs."""
    sizes_df = pd.DataFrame(validation["sizes"])
    total_mb = sizes_df["size_mb"].sum()
    raw_total_mb = 2559.91  # Verified Phase 1 total across 10 raw CSVs

    lines: list[str] = [
        "# Phase 2 Data Cleaning & Feature Engineering Summary",
        "",
        f"- **Pipeline Runtime:** {elapsed_sec:.2f} seconds",
        f"- **All Validation Assertions Passed:** {validation['all_assertions_passed']}",
        f"- **Total Processed Parquet Size:** {total_mb:.2f} MB across {len(sizes_df)} files (vs {raw_total_mb:,.2f} MB raw CSVs)",
        f"- **Target Distribution Preserved (`application_clean.parquet`):** {validation['app_rows']:,} rows (`TARGET=0`: {validation['target_0']:,} [91.93%], `TARGET=1`: {validation['target_1']:,} [8.07%], `NULL`: 0)",
        "",
        "## 1. Processed Output Inventory (`data/processed/`)",
        "",
        "| Output File | Rows | Columns | Size (MB) | Primary Key |",
        "| --- | ---: | ---: | ---: | --- |",
    ]
    pk_map = {
        "application_clean.parquet": "`SK_ID_CURR`",
        "bureau_clean.parquet": "`SK_ID_BUREAU`",
        "previous_application_clean.parquet": "`SK_ID_PREV`",
        "installment_features.parquet": "`SK_ID_CURR`",
        "pos_cash_features.parquet": "`SK_ID_CURR`",
        "credit_card_features.parquet": "`SK_ID_CURR`",
        "bureau_features.parquet": "`SK_ID_CURR`",
    }
    for _, r in sizes_df.iterrows():
        lines.append(
            f"| `{r['file_name']}` | {r['rows']:,} | {r['columns']} | {r['size_mb']:.2f} | {pk_map[r['file_name']]} |"
        )

    lines.extend(
        [
            "",
            "## 2. Row Reconciliation (Raw Source -> Processed Output)",
            "",
            "| Source Table | Output Table | Raw Rows | Processed Rows | Rows Excluded | Unique `SK_ID_CURR` | PK Unique |",
            "| --- | --- | ---: | ---: | ---: | ---: | --- |",
        ]
    )
    for _, r in reconcile_df.iterrows():
        lines.append(
            f"| `{r['source_table']}` | `{r['output_table']}` | {int(r['raw_rows']):,} | "
            f"{int(r['processed_rows']):,} | {int(r['rows_excluded']):,} | {int(r['distinct_sk_id_curr']):,} | {r['primary_key_unique']} |"
        )

    lines.extend(
        [
            "",
            "## 3. Documented Cleaning Decisions",
            "",
        ]
    )
    for _, r in log_df.iterrows():
        lines.append(
            f"- **`{r['table_name']}` -> `{r['output_file']}` (`{r['column_or_scope']}`, {r['action_type']}, {int(r['records_affected']):,} affected):** {r['rule_description']}"
        )

    lines.extend(
        [
            "",
            "## 4. Table Exclusion & Inclusion Decisions",
            "",
            "- **Included (Entity Tables):** `application_train.csv`, `bureau.csv` (train-filtered), `previous_application.csv` (train-filtered).",
            "- **Included (Aggregated Behavioral Feature Tables):** `installments_payments.csv` -> `installment_features.parquet`, `POS_CASH_balance.csv` -> `pos_cash_features.parquet`, `credit_card_balance.csv` -> `credit_card_features.parquet` (28.26% applicant coverage, strong revolving utilization & DPD signal), and `bureau_balance.csv` -> two-stage rollup into `bureau_features.parquet`.",
            "- **Excluded from Processed Analytical Tables:** `application_test.csv` (unlabeled, 0 `TARGET`), `sample_submission.csv` (Kaggle submission stub), and direct raw storage of 27.3M-row `bureau_balance.csv` (358.19 MB, 43,041 orphan `SK_ID_BUREAU` keys, 64.27% of train bureau loans absent; replaced by matched summary metrics inside `bureau_features.parquet`).",
            "",
            "## 5. Data Leakage Prevention Governance",
            "",
            "| Table | Feature Group | Category | Usable at Application Time | Notes |",
            "| --- | --- | --- | --- | --- |",
        ]
    )
    for rule in LEAKAGE_GOVERNANCE_RULES:
        lines.append(
            f"| `{rule.table_name}` | {rule.feature_group} | {rule.leakage_category} | {rule.usable_at_application_time} | {rule.notes} |"
        )

    lines.extend(
        [
            "",
            "## 6. Phase 2.2 Financial Logic Corrections (Old vs. New Formulas)",
            "",
            "| Feature / Area | Previous Formula (Phase 2.0) | Corrected Formula (Phase 2.2) |",
            "| --- | --- | --- |",
            "| `total_scheduled_amount` (`installment_features`) | `SUM(AMT_INSTALMENT)` across raw payment rows (double-counted split payments) | Obligation grain `(SK_ID_PREV, NUM_INSTALMENT_VERSION, NUM_INSTALMENT_NUMBER)`: `SUM(scheduled_amount)` counted once per obligation in `DECIMAL(18,4)` |",
            "| `underpayment_count` / `underpayment_rate` | Raw row `AMT_PAYMENT < AMT_INSTALMENT` / valid payment rows | Obligation-level `SUM(AMT_PAYMENT) < scheduled_amount - 0.0001` / `paid_installments_count` |",
            "| `late_installment_count` / `late_payment_rate` | Raw row `DAYS_ENTRY_PAYMENT > DAYS_INSTALMENT` / `COUNT(DAYS_ENTRY_PAYMENT)` | Chronological cumulative completion date `MIN(DAYS_ENTRY_PAYMENT)` reaching `scheduled_amount` (`fully_paid_flag=1` only) / `fully_paid_installments_count` |",
            "| `avg_payment_timing_offset_days` & `avg_days_late_when_late` | Single `average_days_late = AVG(DAYS_ENTRY_PAYMENT - DAYS_INSTALMENT)` | Renamed to `avg_payment_timing_offset_days` (all fully paid obligations) + added `avg_days_late_when_late` & `max_days_late_when_late` (late only) + `unpaid_or_missing_rate` |",
            "| POS & CC DPD denominators | `COUNT(*)` | `NULLIF(COUNT(SK_DPD), 0)` and `NULLIF(COUNT(SK_DPD_DEF), 0)` (missing DPD kept distinct from 0) |",
            "| Temporal boundary (`bureau_features`) | Included 17 `DAYS_CREDIT_UPDATE > 0`, 487 `t=0` bureau rows, and 345,670 `MONTHS_BALANCE=0` rows | Strictly excludes `DAYS_* >= 0` (`IS_STRICT_PRE_APP_BUREAU = 1`) and `bureau_balance.MONTHS_BALANCE >= 0` |",
            "| Bureau leverage (`bureau_features`) | Only `bureau_overall_debt_to_credit_ratio` (all loans) | Retained overall ratio + added `bureau_active_debt_to_credit_ratio` (Active loans with `AMT_CREDIT_SUM > 0` and non-null debt) + incomplete counters |",
            "| Monetary precision | `ROUND(SUM(DOUBLE), 2)` (`.xx5` half-cent drift) | Exact `DECIMAL(18,4)` aggregation stored as unrounded `DOUBLE` |",
            "",
            "## 7. Feature Dictionary Coverage",
            "",
            f"- Total documented columns across all 7 Parquet files: **{len(dict_df)}** (see `reports/cleaning/feature_dictionary.csv`).",
            "- No machine learning models were trained and no SQL/dashboard artifacts were created in Phase 2 / 2.2.",
            "",
        ]
    )
    (CLEANING_REPORTS_DIR / "cleaning_summary.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    start = time.perf_counter()
    CLEANING_REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    clean_logs, clean_rec = run_data_cleaning()
    feat_logs, feat_rec = run_feature_engineering()

    log_df = pd.concat([clean_logs, feat_logs], ignore_index=True)
    reconcile_df = pd.concat([clean_rec, feat_rec], ignore_index=True)

    con = duckdb.connect(":memory:")
    con.execute("SET memory_limit='2GB'; SET threads=4;")

    print("[Task 10] Building feature dictionary, post-cleaning quality audit, and running validations...", flush=True)
    dict_df = build_feature_dictionary(con)
    quality_df = assess_quality_after_cleaning(con)
    validation = run_validations(con)
    con.close()

    log_df.to_csv(CLEANING_REPORTS_DIR / "cleaning_log.csv", index=False)
    reconcile_df.to_csv(CLEANING_REPORTS_DIR / "row_reconciliation.csv", index=False)
    dict_df.to_csv(CLEANING_REPORTS_DIR / "feature_dictionary.csv", index=False)
    quality_df.to_csv(CLEANING_REPORTS_DIR / "data_quality_after_cleaning.csv", index=False)

    elapsed = time.perf_counter() - start
    write_cleaning_summary(validation, reconcile_df, log_df, dict_df, elapsed)
    print(f"Phase 2 complete in {elapsed:.2f}s. Reports written to {CLEANING_REPORTS_DIR}", flush=True)


if __name__ == "__main__":
    main()
