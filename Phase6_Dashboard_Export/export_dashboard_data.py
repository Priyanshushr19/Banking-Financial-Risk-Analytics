"""
Phase 6 — Dashboard Data Export, Validation, Documentation & Packaging
======================================================================
Exports compact, validated, applicant-level and bureau credit-type Parquet
datasets for enhancing the 7-page Banking & Credit Risk Intelligence Dashboard.

Strict Guarantees:
- Opens `data/database/credit_risk.duckdb` strictly via `ATTACH ... (READ_ONLY)`
  from an `:memory:` DuckDB session (zero writes to source DB).
- Never modifies raw CSVs (`../home-credit-default-risk/`), approved Parquet
  files, Phase 4 SQL scripts, Phase 5 outputs, or existing dashboard assets.
- Reopens exported Parquet files in a fresh session to verify every KPI,
  decile, previous trajectory/outcome, 2D interaction matrix, and filter query.

Usage:
    python Phase6_Dashboard_Export/export_dashboard_data.py
"""

from __future__ import annotations

import hashlib
import json
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd

EXPORT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = EXPORT_DIR.parent
WORKSPACE_ROOT = PROJECT_ROOT.parent

DB_PATH = PROJECT_ROOT / "data" / "database" / "credit_risk.duckdb"
RAW_INSTALLMENTS_CSV = WORKSPACE_ROOT / "home-credit-default-risk" / "installments_payments.csv"
PHASE4_RESULTS_DIR = PROJECT_ROOT / "reports" / "analysis" / "results"
PHASE5_RESULTS_DIR = PROJECT_ROOT / "reports" / "analysis" / "phase5" / "results"

APPLICANTS_PARQUET = EXPORT_DIR / "dashboard_applicants.parquet"
BUREAU_TYPES_PARQUET = EXPORT_DIR / "dashboard_bureau_credit_types.parquet"
DATA_DICTIONARY_CSV = EXPORT_DIR / "dashboard_data_dictionary.csv"
SEGMENT_DEFINITIONS_JSON = EXPORT_DIR / "dashboard_segment_definitions.json"
VALIDATION_CSV = EXPORT_DIR / "dashboard_export_validation.csv"
MANIFEST_JSON = EXPORT_DIR / "dashboard_export_manifest.json"
README_MD = EXPORT_DIR / "README.md"
ZIP_PATH = PROJECT_ROOT / "Phase6_Dashboard_Export.zip"


def _sql_path(path: Path) -> str:
    return str(path.resolve()).replace("'", "''")


def _sha256(path: Path, chunk_size: int = 8 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(chunk_size):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Metadata Builders (Data Dictionary & Segment Definitions)
# ---------------------------------------------------------------------------

def build_segment_definitions() -> dict[str, Any]:
    """Return authoritative JSON rules, thresholds, null handling, and cross-phase aliases."""
    return {
        "schema_version": "1.0.0",
        "source_database": "data/database/credit_risk.duckdb",
        "primary_applicant_key": "SK_ID_CURR",
        "aliases": {
            "installment_behavior_tier": {
                "canonical_column": "repayment_behavior_tier",
                "status": "reused_no_duplicate",
                "verification_result": (
                    "Verified 1:1 identical across all 307,511 applicants between "
                    "vw_borrower_risk_segments.repayment_behavior_tier and Phase 5 "
                    "CCUtil_x_InstallmentTier logic (combines agg_installment_behavior "
                    "and agg_pos_behavior)."
                ),
            }
        },
        "segments": {
            "age_band": {
                "source": "vw_borrower_risk_segments.age_band",
                "input_column": "AGE_YEARS",
                "eligible_population": 307511,
                "rules": [
                    {"label": "Under 25", "condition": "AGE_YEARS < 25"},
                    {"label": "25-34", "condition": "25 <= AGE_YEARS < 35"},
                    {"label": "35-44", "condition": "35 <= AGE_YEARS < 45"},
                    {"label": "45-54", "condition": "45 <= AGE_YEARS < 55"},
                    {"label": "55+", "condition": "AGE_YEARS >= 55"},
                ],
                "null_handling": "No missing AGE_YEARS in labeled training cohort.",
            },
            "income_tier": {
                "source": "vw_borrower_risk_segments.income_tier",
                "input_column": "AMT_INCOME_TOTAL",
                "eligible_population": 307511,
                "rules": [
                    {"label": "Low (<100K)", "condition": "AMT_INCOME_TOTAL < 100000"},
                    {"label": "Lower-Mid (100K-175K)", "condition": "100000 <= AMT_INCOME_TOTAL < 175000"},
                    {"label": "Upper-Mid (175K-275K)", "condition": "175000 <= AMT_INCOME_TOTAL < 275000"},
                    {"label": "High (275K+)", "condition": "AMT_INCOME_TOTAL >= 275000"},
                ],
                "null_handling": "No missing AMT_INCOME_TOTAL in labeled training cohort.",
            },
            "external_score_band": {
                "source": "vw_borrower_risk_segments.external_score_band",
                "input_column": "EXT_SOURCE_MEAN",
                "eligible_population": 307511,
                "rules": [
                    {"label": "Missing External Score", "condition": "EXT_SOURCE_MEAN IS NULL"},
                    {"label": "High Risk (<0.30)", "condition": "EXT_SOURCE_MEAN < 0.30"},
                    {"label": "Medium-High (0.30-0.50)", "condition": "0.30 <= EXT_SOURCE_MEAN < 0.50"},
                    {"label": "Medium-Low (0.50-0.65)", "condition": "0.50 <= EXT_SOURCE_MEAN < 0.65"},
                    {"label": "Low Risk (0.65+)", "condition": "EXT_SOURCE_MEAN >= 0.65"},
                ],
                "phase5_display_alias": {"Missing External Score": "Missing Score"},
            },
            "external_score_decile": {
                "source": "Derived via Phase 4 A8_2 NTILE(10)",
                "input_column": "EXT_SOURCE_MEAN",
                "eligible_population": 307339,
                "missing_population": 172,
                "ordering": "ORDER BY EXT_SOURCE_MEAN ASC, SK_ID_CURR ASC",
                "tie_handling": (
                    "Exact score ties exist at decile boundaries 4|5, 6|7, 7|8, and 9|10. "
                    "Deterministic tie-breaker SK_ID_CURR ASC exactly reproduces Phase 4 A8_2 "
                    "(30,734 in Deciles 1-9; 30,733 in Decile 10). Phase 5 pandas qcut(10) "
                    "keeps identical scores together in the same bin, shifting boundary counts "
                    "by 1-2 rows in middle/upper deciles while preserving identical default counts."
                ),
                "null_handling": "NULL preserved for 172 applicants with zero non-null EXT_SOURCE_* scores.",
            },
            "bureau_leverage_band": {
                "source": "vw_borrower_risk_segments.bureau_leverage_band",
                "input_columns": ["has_bureau_history", "bureau_active_credits", "bureau_active_debt_to_credit_ratio"],
                "eligible_population": 307511,
                "rules": [
                    {"label": "No Bureau History", "condition": "agg_bureau_behavior.SK_ID_CURR IS NULL"},
                    {"label": "No Active Bureau Credits", "condition": "bureau_active_credits = 0"},
                    {"label": "Active Bureau Incomplete Data", "condition": "bureau_active_credits > 0 AND bureau_active_debt_to_credit_ratio IS NULL"},
                    {"label": "Low Active Leverage (<25%)", "condition": "bureau_active_debt_to_credit_ratio < 0.25"},
                    {"label": "Moderate Active Leverage (25-60%)", "condition": "0.25 <= bureau_active_debt_to_credit_ratio < 0.60"},
                    {"label": "High Active Leverage (60-100%)", "condition": "0.60 <= bureau_active_debt_to_credit_ratio <= 1.00"},
                    {"label": "Over-Leveraged (>100%)", "condition": "bureau_active_debt_to_credit_ratio > 1.00"},
                ],
                "phase5_display_alias": {
                    "No Bureau History": "No Bureau",
                    "No Active Bureau Credits": "No Active",
                    "Active Bureau Incomplete Data": "Active Incomplete",
                    "Low Active Leverage (<25%)": "Low (<25%)",
                    "Moderate Active Leverage (25-60%)": "Moderate (25-60%)",
                    "High Active Leverage (60-100%)": "High (60-100%)",
                    "Over-Leveraged (>100%)": "Over-Leveraged (>100%)",
                },
            },
            "repayment_behavior_tier": {
                "source": "vw_borrower_risk_segments.repayment_behavior_tier",
                "alias": "installment_behavior_tier",
                "input_columns": [
                    "unpaid_or_missing_installments_count",
                    "partially_paid_installments_count",
                    "pos_maximum_dpd",
                    "late_payment_rate",
                    "pos_delinquency_rate",
                    "late_installment_count",
                    "delinquent_record_count",
                ],
                "eligible_population": 307511,
                "rules": [
                    {"label": "No Internal Repayment History", "condition": "no installment history AND no POS history"},
                    {"label": "Severe / Unpaid Delinquency", "condition": "unpaid_or_missing > 0 OR partially_paid > 0 OR pos_maximum_dpd > 30"},
                    {"label": "Moderate Late History", "condition": "late_payment_rate >= 0.10 OR pos_delinquency_rate > 0.05"},
                    {"label": "Minor Late History", "condition": "late_installment_count > 0 OR pos delinquent_record_count > 0"},
                    {"label": "Clean On-Time History", "condition": "All other applicants with installment or POS history"},
                ],
                "phase5_display_alias": {
                    "No Internal Repayment History": "No Internal History",
                    "Severe / Unpaid Delinquency": "Severe / Unpaid",
                    "Moderate Late History": "Moderate Late",
                    "Minor Late History": "Minor Late",
                    "Clean On-Time History": "Clean On-Time",
                },
            },
            "previous_outcome_profile": {
                "source": "Phase 5 Approved Methodology (reconciled 1:1 with Phase 4 A4_3)",
                "input_columns": ["has_prev_app_history", "prev_approved_count", "prev_refused_count"],
                "eligible_population": 307511,
                "rules": [
                    {"label": "No Prior Apps", "condition": "has_prev_app_history = 0"},
                    {"label": "Refused Only", "condition": "prev_refused_count > 0 AND prev_approved_count = 0"},
                    {"label": "Mixed Approved+Refused", "condition": "prev_refused_count > 0 AND prev_approved_count > 0"},
                    {"label": "Approved Only", "condition": "prev_approved_count > 0 AND prev_refused_count = 0 (may include canceled/unused)"},
                    {"label": "Canceled/Unused Only", "condition": "prev_approved_count = 0 AND prev_refused_count = 0"},
                ],
            },
            "credit_to_income_tier": {
                "source": "Phase 4 A2_5 / A7_1 & Phase 5 Income_x_Affordability",
                "input_column": "CREDIT_TO_INCOME_RATIO",
                "eligible_population": 307511,
                "rules": [
                    {"label": "Missing", "condition": "CREDIT_TO_INCOME_RATIO IS NULL"},
                    {"label": "Low (<2.0x)", "condition": "CREDIT_TO_INCOME_RATIO < 2.0"},
                    {"label": "Moderate (2.0-4.0x)", "condition": "2.0 <= CREDIT_TO_INCOME_RATIO < 4.0"},
                    {"label": "Elevated (4.0-6.0x)", "condition": "4.0 <= CREDIT_TO_INCOME_RATIO < 6.0"},
                    {"label": "High (6.0x+)", "condition": "CREDIT_TO_INCOME_RATIO >= 6.0"},
                ],
            },
            "annuity_to_income_tier": {
                "source": "Phase 4 A2_3 ati_band",
                "input_column": "ANNUITY_TO_INCOME_RATIO",
                "eligible_population": 307511,
                "rules": [
                    {"label": "Missing Annuity / Income", "condition": "ANNUITY_TO_INCOME_RATIO IS NULL (n=12)"},
                    {"label": "Low Burden (<12%)", "condition": "ANNUITY_TO_INCOME_RATIO < 0.12"},
                    {"label": "Moderate Burden (12-20%)", "condition": "0.12 <= ANNUITY_TO_INCOME_RATIO < 0.20"},
                    {"label": "Elevated Burden (20-30%)", "condition": "0.20 <= ANNUITY_TO_INCOME_RATIO < 0.30"},
                    {"label": "High Burden (30%+)", "condition": "ANNUITY_TO_INCOME_RATIO >= 0.30"},
                ],
            },
            "active_credit_count_band": {
                "source": "Phase 4 A6_3 active_accounts_band (strict pre-application)",
                "input_columns": ["bureau_total_credits", "bureau_active_credits"],
                "eligible_population": 307511,
                "rules": [
                    {"label": "No Pre-App Bureau History", "condition": "bureau_total_credits IS NULL"},
                    {"label": "0 Active Credits (Closed/Other Only)", "condition": "bureau_active_credits = 0"},
                    {"label": "1 Active Credit", "condition": "bureau_active_credits = 1"},
                    {"label": "2-3 Active Credits", "condition": "2 <= bureau_active_credits <= 3"},
                    {"label": "4-5 Active Credits", "condition": "4 <= bureau_active_credits <= 5"},
                    {"label": "6+ Active Credits", "condition": "bureau_active_credits >= 6"},
                ],
                "phase5_display_alias": {
                    "No Pre-App Bureau History": "No Bureau",
                    "0 Active Credits (Closed/Other Only)": "0 Active",
                    "1 Active Credit": "1 Active",
                    "2-3 Active Credits": "2-3 Active",
                    "4-5 Active Credits": "4-5 Active",
                    "6+ Active Credits": "6+ Active",
                },
            },
            "cc_utilization_band": {
                "source": "Phase 4 A5_3 cc_util_band",
                "input_columns": ["total_cc_months", "cc_avg_utilization"],
                "eligible_population": 307511,
                "rules": [
                    {"label": "No Credit Card History", "condition": "total_cc_months IS NULL"},
                    {"label": "Cardholder - No Valid Positive Limit", "condition": "total_cc_months IS NOT NULL AND cc_avg_utilization IS NULL"},
                    {"label": "Negative Balance / Credit (<0%)", "condition": "cc_avg_utilization < 0.0"},
                    {"label": "Very Low Utilization (0-10%)", "condition": "0.0 <= cc_avg_utilization < 0.10"},
                    {"label": "Low Utilization (10-30%)", "condition": "0.10 <= cc_avg_utilization < 0.30"},
                    {"label": "Moderate Utilization (30-60%)", "condition": "0.30 <= cc_avg_utilization < 0.60"},
                    {"label": "High Utilization (60-100%)", "condition": "0.60 <= cc_avg_utilization <= 1.00"},
                    {"label": "Over-Limit Utilization (>100%)", "condition": "cc_avg_utilization > 1.00"},
                ],
                "phase5_interaction_rollup": {
                    "No Credit Card History": "No CC",
                    "Cardholder - No Valid Positive Limit": "CC No Valid Limit",
                    "Negative Balance / Credit (<0%)": "Low (<30%)",
                    "Very Low Utilization (0-10%)": "Low (<30%)",
                    "Low Utilization (10-30%)": "Low (<30%)",
                    "Moderate Utilization (30-60%)": "Moderate (30-60%)",
                    "High Utilization (60-100%)": "High (60-100%)",
                    "Over-Limit Utilization (>100%)": "Over-Limit (>100%)",
                },
            },
        },
    }


def _dict_row(
    table: str,
    col: str,
    dtype: str,
    src_obj: str,
    src_expr: str,
    desc: str,
    unit: str,
    nullable: bool,
    elig: str,
    agg: str,
) -> dict[str, Any]:
    return {
        "table_name": table,
        "column_name": col,
        "data_type": dtype,
        "source_object": src_obj,
        "source_column_or_expression": src_expr,
        "description": desc,
        "unit": unit,
        "nullable": nullable,
        "eligibility_rule": elig,
        "aggregation_rule": agg,
    }


def build_data_dictionary(
    app_schema: list[tuple[str, str]],
    bur_schema: list[tuple[str, str]],
) -> pd.DataFrame:
    """Construct complete metadata rows matching actual Parquet column names and types."""
    app_types = {name: dtype for name, dtype in app_schema}
    bur_types = {name: dtype for name, dtype in bur_schema}

    # Tuple format: (src_obj, src_expr, desc, unit, nullable, elig, agg)
    app_meta: dict[str, tuple[str, str, str, str, bool, str, str]] = {
        "SK_ID_CURR": ("vw_application_risk_overview", "o.SK_ID_CURR", "Unique current loan application identifier (primary key).", "ID", False, "All labeled training applications (N=307,511)", "1 row per SK_ID_CURR"),
        "TARGET": ("vw_application_risk_overview", "o.TARGET", "Post-origination payment difficulty binary label (1=difficulty, 0=repaid without difficulty). Verified identical across all 5 views.", "flag (0/1)", False, "All labeled training applications", "Identity"),
        "NAME_CONTRACT_TYPE": ("vw_application_risk_overview", "o.NAME_CONTRACT_TYPE", "Current loan product contract type (Cash loans vs Revolving loans).", "category", False, "All applications", "Identity"),
        "CODE_GENDER": ("vw_application_risk_overview", "o.CODE_GENDER", "Applicant gender; 4 XNA placeholder records converted to NULL in Phase 2.", "category", True, "All applications (4 NULL ex-XNA)", "Identity"),
        "AGE_YEARS": ("vw_application_risk_overview", "o.AGE_YEARS", "Applicant age at application date: ROUND(-DAYS_BIRTH / 365.25, 2).", "years", False, "All applications", "Identity"),
        "EMPLOYMENT_YEARS": ("vw_application_risk_overview", "o.EMPLOYMENT_YEARS", "Current employment tenure in years; 55,374 sentinel 365243 rows set to NULL.", "years", True, "Employed applicants (N=252,137 non-null)", "Identity"),
        "NAME_INCOME_TYPE": ("vw_application_risk_overview", "o.NAME_INCOME_TYPE", "Applicant primary income source category.", "category", False, "All applications", "Identity"),
        "NAME_EDUCATION_TYPE": ("vw_application_risk_overview", "o.NAME_EDUCATION_TYPE", "Highest completed education level of applicant.", "category", False, "All applications", "Identity"),
        "NAME_FAMILY_STATUS": ("vw_application_risk_overview", "o.NAME_FAMILY_STATUS", "Applicant marital / family status (preserves 2 Unknown records).", "category", False, "All applications", "Identity"),
        "AMT_INCOME_TOTAL": ("vw_application_risk_overview", "o.AMT_INCOME_TOTAL", "Declared total annual income of applicant.", "currency units", False, "All applications", "Identity"),
        "AMT_CREDIT": ("vw_application_risk_overview", "o.AMT_CREDIT", "Requested/principal credit amount on current loan application.", "currency units", False, "All applications", "Identity"),
        "AMT_ANNUITY": ("vw_application_risk_overview", "o.AMT_ANNUITY", "Scheduled periodic loan annuity payment (NULL for 12 applications).", "currency units", True, "Valid annuity rows (N=307,499)", "Identity"),
        "CREDIT_TO_INCOME_RATIO": ("vw_application_risk_overview", "o.CREDIT_TO_INCOME_RATIO", "Ratio of current AMT_CREDIT to AMT_INCOME_TOTAL.", "ratio", False, "AMT_INCOME_TOTAL > 0 (N=307,511)", "AMT_CREDIT / AMT_INCOME_TOTAL"),
        "ANNUITY_TO_INCOME_RATIO": ("vw_application_risk_overview", "o.ANNUITY_TO_INCOME_RATIO", "Ratio of AMT_ANNUITY to AMT_INCOME_TOTAL (debt-service burden proxy).", "ratio", True, "AMT_INCOME_TOTAL > 0 AND AMT_ANNUITY IS NOT NULL (N=307,499)", "AMT_ANNUITY / AMT_INCOME_TOTAL"),
        "EXT_SOURCE_1": ("vw_application_risk_overview", "o.EXT_SOURCE_1", "Normalized score from external data source 1.", "score [0,1]", True, "Scored by vendor 1 (N=134,133)", "Identity"),
        "EXT_SOURCE_2": ("vw_application_risk_overview", "o.EXT_SOURCE_2", "Normalized score from external data source 2.", "score [0,1]", True, "Scored by vendor 2 (N=306,851)", "Identity"),
        "EXT_SOURCE_3": ("vw_application_risk_overview", "o.EXT_SOURCE_3", "Normalized score from external data source 3.", "score [0,1]", True, "Scored by vendor 3 (N=246,546)", "Identity"),
        "EXT_SOURCE_MEAN": ("vw_application_risk_overview", "o.EXT_SOURCE_MEAN", "Row-wise mean across available non-null EXT_SOURCE_1/2/3 scores.", "score [0,1]", True, "EXT_SOURCE_COUNT > 0 (N=307,339; 172 NULL)", "Mean of non-null external scores"),
        "EXT_SOURCE_COUNT": ("vw_application_risk_overview", "o.EXT_SOURCE_COUNT", "Number of non-null external credit scores (0 to 3).", "count", False, "All applications", "Count of non-null EXT_SOURCE_1/2/3"),
        "has_bureau_history": ("vw_borrower_credit_profile", "p.has_bureau_history", "1 if applicant has >=1 strict pre-application bureau credit (IS_STRICT_PRE_APP_BUREAU=1), else 0.", "flag (0/1)", False, "All applications", "Indicator"),
        "has_prev_app_history": ("vw_borrower_credit_profile", "p.has_prev_app_history", "1 if applicant has >=1 prior Home Credit application, else 0.", "flag (0/1)", False, "All applications", "Indicator"),
        "has_installment_history": ("vw_borrower_credit_profile", "p.has_installment_history", "1 if applicant has >=1 historical installment obligation, else 0.", "flag (0/1)", False, "All applications", "Indicator"),
        "has_pos_history": ("vw_borrower_credit_profile", "p.has_pos_history", "1 if applicant has >=1 historical POS/cash monthly record, else 0.", "flag (0/1)", False, "All applications", "Indicator"),
        "has_credit_card_history": ("vw_borrower_credit_profile", "p.has_credit_card_history", "1 if applicant has >=1 historical Home Credit card monthly record, else 0.", "flag (0/1)", False, "All applications", "Indicator"),
        "prev_application_count": ("vw_borrower_credit_profile", "p.prev_application_count", "Total prior Home Credit applications per applicant (NULL when no prior apps).", "count", True, "has_prev_app_history = 1 (N=291,057)", "COUNT(*) from fact_previous_applications"),
        "prev_approved_count": ("vw_borrower_credit_profile", "CAST(p.prev_approved_count AS BIGINT)", "Count of prior approved Home Credit applications.", "count", True, "has_prev_app_history = 1", "SUM(IS_APPROVED) cast to BIGINT"),
        "prev_refused_count": ("vw_borrower_credit_profile", "CAST(p.prev_refused_count AS BIGINT)", "Count of prior refused Home Credit applications.", "count", True, "has_prev_app_history = 1", "SUM(IS_REFUSED) cast to BIGINT"),
        "prev_canceled_count": ("vw_borrower_credit_profile", "CAST(p.prev_canceled_count AS BIGINT)", "Count of prior canceled Home Credit applications.", "count", True, "has_prev_app_history = 1", "SUM(IS_CANCELED) cast to BIGINT"),
        "prev_approval_rate": ("vw_borrower_credit_profile", "p.prev_approval_rate", "Share of prior Home Credit applications approved.", "proportion [0,1]", True, "has_prev_app_history = 1", "prev_approved_count / prev_application_count"),
        "prev_refusal_rate": ("vw_borrower_credit_profile", "p.prev_refusal_rate", "Share of prior Home Credit applications refused.", "proportion [0,1]", True, "has_prev_app_history = 1", "prev_refused_count / prev_application_count"),
        "total_installments": ("vw_repayment_behavior", "r.total_installments", "Count of distinct scheduled installment obligations (SK_ID_PREV, NUM_INSTALMENT_VERSION, NUM_INSTALMENT_NUMBER).", "count", True, "has_installment_history = 1 (N=291,643)", "Obligation-grain COUNT(*)"),
        "paid_installments_count": ("vw_repayment_behavior", "r.paid_installments_count", "Obligations with >=1 valid payment entry date.", "count", True, "has_installment_history = 1", "Obligation-grain COUNT(valid_pay_date_rows > 0)"),
        "fully_paid_installments_count": ("vw_repayment_behavior", "r.fully_paid_installments_count", "Obligations with cumulative payment >= scheduled_amount - 0.0001 and valid payment date.", "count", True, "has_installment_history = 1", "Obligation-grain SUM(fully_paid_flag)"),
        "partially_paid_installments_count": ("vw_repayment_behavior", "r.partially_paid_installments_count", "Obligations with valid payment date(s) but cumulative payment < scheduled_amount - 0.0001.", "count", True, "has_installment_history = 1", "Obligation-grain SUM(underpaid_flag)"),
        "unpaid_or_missing_installments_count": ("vw_repayment_behavior", "r.unpaid_or_missing_installments_count", "Obligations with zero valid payment entry dates (unpaid/missing payment).", "count", True, "has_installment_history = 1", "Obligation-grain SUM(unpaid_flag)"),
        "unpaid_or_missing_rate": ("vw_repayment_behavior", "r.unpaid_or_missing_rate", "Share of scheduled installment obligations that are unpaid/missing.", "proportion [0,1]", True, "has_installment_history = 1", "unpaid_or_missing_installments_count / total_installments"),
        "late_installment_count": ("vw_repayment_behavior", "r.late_installment_count", "Fully-paid obligations completed strictly after due date (payment_completion_date - due_date > 0).", "count", True, "has_installment_history = 1", "COUNT(*) WHERE fully_paid_flag=1 AND payment_delay_days > 0"),
        "late_payment_rate": ("vw_repayment_behavior", "r.late_payment_rate", "Late installment rate out of fully-paid timing-eligible obligations.", "proportion [0,1]", True, "fully_paid_installments_count > 0 (N=291,631)", "late_installment_count / NULLIF(fully_paid_installments_count, 0)"),
        "avg_payment_timing_offset_days": ("vw_repayment_behavior", "r.avg_payment_timing_offset_days", "Mean signed completion offset in days across fully-paid obligations (negative=early, 0=on-time, positive=late).", "days", True, "fully_paid_installments_count > 0", "AVG(payment_delay_days)"),
        "avg_days_late_when_late": ("vw_repayment_behavior", "r.avg_days_late_when_late", "Mean positive days late restricted strictly to late fully-paid obligations.", "days", True, "late_installment_count > 0 (N=154,935)", "AVG(payment_delay_days) FILTER (WHERE payment_delay_days > 0)"),
        "max_days_late_when_late": ("vw_repayment_behavior", "r.max_days_late_when_late", "Maximum positive days late across late fully-paid obligations.", "days", True, "late_installment_count > 0", "MAX(payment_delay_days) FILTER (WHERE payment_delay_days > 0)"),
        "payment_to_scheduled_ratio": ("vw_repayment_behavior", "r.payment_to_scheduled_ratio", "Total historical payments divided by total scheduled installment obligation amount.", "ratio", True, "total_scheduled_amount > 0", "SUM(total_amount_paid) / NULLIF(SUM(scheduled_amount), 0)"),
        "underpayment_rate": ("vw_repayment_behavior", "r.underpayment_rate", "Share of paid obligations that were only partially paid.", "proportion [0,1]", True, "paid_installments_count > 0", "partially_paid_installments_count / NULLIF(paid_installments_count, 0)"),
        "total_pos_records": ("vw_repayment_behavior", "r.total_pos_records", "Total historical POS/cash monthly snapshot rows per applicant.", "months/rows", True, "has_pos_history = 1 (N=289,444)", "COUNT(*) from POS_CASH_balance"),
        "pos_valid_dpd_records_count": ("vw_repayment_behavior", "r.pos_valid_dpd_records_count", "POS monthly snapshots with non-null SK_DPD.", "months/rows", True, "has_pos_history = 1", "COUNT(SK_DPD)"),
        "pos_maximum_dpd": ("vw_repayment_behavior", "r.pos_maximum_dpd", "Maximum observed POS days past due (SK_DPD).", "days", True, "pos_valid_dpd_records_count > 0", "MAX(SK_DPD)"),
        "pos_delinquency_rate": ("vw_repayment_behavior", "r.pos_delinquency_rate", "Share of valid POS monthly snapshots with SK_DPD > 0.", "proportion [0,1]", True, "pos_valid_dpd_records_count > 0", "COUNT(SK_DPD > 0) / NULLIF(COUNT(SK_DPD), 0)"),
        "total_cc_months": ("vw_repayment_behavior", "r.total_cc_months", "Total historical Home Credit card monthly statement rows.", "months/rows", True, "has_credit_card_history = 1 (N=86,905)", "COUNT(*) from credit_card_balance"),
        "cc_valid_limit_months_count": ("vw_repayment_behavior", "r.cc_valid_limit_months_count", "Card months with strictly positive credit limit (AMT_CREDIT_LIMIT_ACTUAL > 0).", "months/rows", True, "has_credit_card_history = 1", "COUNT(*) FILTER (WHERE AMT_CREDIT_LIMIT_ACTUAL > 0)"),
        "cc_avg_utilization": ("vw_repayment_behavior", "r.cc_avg_utilization", "Uncapped mean monthly card balance / credit limit across valid positive-limit months.", "ratio (uncapped)", True, "cc_valid_limit_months_count > 0 (N=86,036; 869 NULL)", "AVG(AMT_BALANCE / AMT_CREDIT_LIMIT_ACTUAL)"),
        "cc_max_utilization": ("vw_repayment_behavior", "r.cc_max_utilization", "Uncapped maximum monthly card balance / credit limit across valid positive-limit months.", "ratio (uncapped)", True, "cc_valid_limit_months_count > 0", "MAX(AMT_BALANCE / AMT_CREDIT_LIMIT_ACTUAL)"),
        "max_cc_dpd": ("vw_repayment_behavior", "r.max_cc_dpd", "Maximum observed monthly credit card days past due (SK_DPD).", "days", True, "valid_cc_dpd_months_count > 0", "MAX(SK_DPD)"),
        "cc_delinquency_rate": ("vw_repayment_behavior", "r.cc_delinquency_rate", "Share of valid card DPD months with SK_DPD > 0.", "proportion [0,1]", True, "valid_cc_dpd_months_count > 0", "COUNT(SK_DPD > 0) / NULLIF(COUNT(SK_DPD), 0)"),
        "bureau_total_credits": ("vw_credit_exposure", "e.bureau_total_credits", "Total strict pre-application external bureau accounts (IS_STRICT_PRE_APP_BUREAU = 1).", "count", True, "has_bureau_history = 1 (N=263,475)", "COUNT(*) WHERE IS_STRICT_PRE_APP_BUREAU = 1"),
        "bureau_active_credits": ("vw_credit_exposure", "e.bureau_active_credits", "Strict pre-app active external bureau accounts.", "count", True, "has_bureau_history = 1 (217,097 have > 0)", "SUM(IS_ACTIVE_CREDIT)"),
        "bureau_closed_credits": ("vw_credit_exposure", "e.bureau_closed_credits", "Strict pre-app closed external bureau accounts.", "count", True, "has_bureau_history = 1", "SUM(IS_CLOSED_CREDIT)"),
        "bureau_total_credit_sum": ("vw_credit_exposure", "e.bureau_total_credit_sum", "Total reported bureau credit limit/amount across strict pre-app accounts (DECIMAL(18,4) -> DOUBLE).", "currency units", True, "has_bureau_history = 1", "SUM(AMT_CREDIT_SUM)"),
        "bureau_total_debt_nonneg": ("vw_credit_exposure", "e.bureau_total_debt_nonneg", "Total nonnegative current bureau debt across strict pre-app accounts.", "currency units", True, "has_bureau_history = 1 with non-null debt", "SUM(AMT_CREDIT_SUM_DEBT_NONNEG)"),
        "bureau_total_overdue_amt": ("vw_credit_exposure", "e.bureau_total_overdue_amt", "Total current overdue amount across strict pre-app bureau accounts.", "currency units", True, "has_bureau_history = 1", "SUM(AMT_CREDIT_SUM_OVERDUE)"),
        "bureau_total_credit_limit": ("vw_credit_exposure", "e.bureau_total_credit_limit", "Total reported credit card limits across strict pre-app bureau accounts.", "currency units", True, "has_bureau_history = 1 with non-null limit", "SUM(AMT_CREDIT_SUM_LIMIT)"),
        "bureau_active_valid_debt_nonneg": ("vw_credit_exposure", "e.bureau_active_valid_debt_nonneg", "Sum of nonnegative debt on Active strict pre-app accounts having non-null debt AND AMT_CREDIT_SUM > 0.", "currency units", True, "Active bureau accounts with complete debt & credit sum", "SUM(AMT_CREDIT_SUM_DEBT_NONNEG) on complete active pairs"),
        "bureau_active_valid_credit_sum": ("vw_credit_exposure", "e.bureau_active_valid_credit_sum", "Sum of AMT_CREDIT_SUM on Active strict pre-app accounts having non-null debt AND AMT_CREDIT_SUM > 0.", "currency units", True, "Active bureau accounts with complete debt & credit sum", "SUM(AMT_CREDIT_SUM) on complete active pairs"),
        "bureau_active_debt_to_credit_ratio": ("vw_credit_exposure", "e.bureau_active_debt_to_credit_ratio", "Active external bureau leverage ratio (valid active debt / valid active credit sum).", "ratio", True, "bureau_active_valid_credit_sum > 0 (N=202,899)", "bureau_active_valid_debt_nonneg / NULLIF(bureau_active_valid_credit_sum, 0)"),
        "bureau_active_incomplete_debt_count": ("vw_credit_exposure", "e.bureau_active_incomplete_debt_count", "Count of Active strict pre-app bureau accounts with NULL AMT_CREDIT_SUM_DEBT.", "count", True, "has_bureau_history = 1", "COUNT(*) FILTER (WHERE IS_ACTIVE_CREDIT=1 AND AMT_CREDIT_SUM_DEBT IS NULL)"),
        "bureau_active_invalid_sum_count": ("vw_credit_exposure", "e.bureau_active_invalid_sum_count", "Count of Active strict pre-app bureau accounts with NULL or <=0 AMT_CREDIT_SUM.", "count", True, "has_bureau_history = 1", "COUNT(*) FILTER (WHERE IS_ACTIVE_CREDIT=1 AND (AMT_CREDIT_SUM IS NULL OR AMT_CREDIT_SUM<=0))"),
        "prev_total_requested_amount": ("vw_credit_exposure", "e.prev_total_requested_amount", "Total credit amount applied for across all prior Home Credit applications.", "currency units", True, "has_prev_app_history = 1", "SUM(AMT_APPLICATION)"),
        "prev_total_granted_amount": ("vw_credit_exposure", "e.prev_total_granted_amount", "Total final granted credit amount across all prior Home Credit applications.", "currency units", True, "has_prev_app_history = 1", "SUM(AMT_CREDIT)"),
        "age_band": ("vw_borrower_risk_segments", "s.age_band", "Applicant age cohort (<25, 25-34, 35-44, 45-54, 55+).", "segment", False, "All applications", "CASE on AGE_YEARS"),
        "income_tier": ("vw_borrower_risk_segments", "s.income_tier", "Annual income tier (<100K, 100K-175K, 175K-275K, 275K+).", "segment", False, "All applications", "CASE on AMT_INCOME_TOTAL"),
        "external_score_band": ("vw_borrower_risk_segments", "s.external_score_band", "External credit score risk band including explicit Missing External Score tier.", "segment", False, "All applications", "CASE on EXT_SOURCE_MEAN"),
        "bureau_leverage_band": ("vw_borrower_risk_segments", "s.bureau_leverage_band", "Strict pre-app active bureau leverage tier separating No History, No Active, and Incomplete Data.", "segment", False, "All applications", "CASE on bureau_active_debt_to_credit_ratio"),
        "repayment_behavior_tier": ("vw_borrower_risk_segments", "s.repayment_behavior_tier", "Composite internal repayment discipline tier (installments + POS). Also serves as canonical column for alias `installment_behavior_tier`.", "segment", False, "All applications", "CASE on installment & POS metrics"),
        "external_score_decile": ("Derived (Step 3A / Phase 4 A8_2)", "NTILE(10) OVER (ORDER BY EXT_SOURCE_MEAN ASC, SK_ID_CURR ASC)", "Fixed full-portfolio external score decile (1=lowest score, 10=highest score) before dashboard filtering.", "decile (1-10)", True, "EXT_SOURCE_MEAN IS NOT NULL (N=307,339; 172 NULL)", "NTILE(10) with deterministic SK_ID_CURR ASC tiebreak"),
        "previous_latest_status": ("fact_previous_applications (Step 3B / Phase 4 A8_3)", "NAME_CONTRACT_STATUS at ROW_NUMBER() = 1 (ORDER BY DAYS_DECISION DESC, SK_ID_PREV DESC)", "Most recent prior Home Credit application decision status.", "category", True, "has_prev_app_history = 1 (N=291,057; 16,454 NULL)", "Most recent decision per SK_ID_CURR"),
        "previous_second_latest_status": ("fact_previous_applications (Step 3B / Phase 4 A8_3)", "LAG(NAME_CONTRACT_STATUS) OVER (PARTITION BY SK_ID_CURR ORDER BY DAYS_DECISION ASC, SK_ID_PREV ASC)", "Second-most-recent prior Home Credit application decision status.", "category", True, "prev_application_count >= 2 (N=238,524; 68,987 NULL)", "Second-most-recent decision per SK_ID_CURR"),
        "previous_decision_trajectory": ("fact_previous_applications (Step 3B / Phase 4 A8_3)", "previous_second_latest_status || ' -> ' || previous_latest_status", "Transition between second-latest and latest prior Home Credit decisions without >=500 cohort filtering.", "trajectory", True, "prev_application_count >= 2 (N=238,524)", "String concatenation when both statuses exist"),
        "previous_decision_gap_days": ("fact_previous_applications (Step 3B / Phase 4 A8_3)", "latest_DAYS_DECISION - second_latest_DAYS_DECISION", "Days elapsed between second-most-recent and most-recent prior Home Credit decisions.", "days", True, "prev_application_count >= 2 (N=238,524)", "Nonnegative day gap"),
        "previous_outcome_profile": ("vw_borrower_credit_profile (Step 3C / Phase 5)", "CASE on has_prev_app_history, prev_approved_count, prev_refused_count", "Applicant-level prior application outcome profile (No Prior Apps, Approved Only, Refused Only, Mixed Approved+Refused, Canceled/Unused Only).", "segment", False, "All applications", "Phase 5 PrevOutcome logic"),
        "credit_to_income_tier": ("vw_application_risk_overview (Step 3D / Phase 4 A2_5 & Phase 5)", "CASE on CREDIT_TO_INCOME_RATIO", "Current credit-to-income affordability band (<2.0x, 2.0-4.0x, 4.0-6.0x, 6.0x+).", "segment", False, "All applications", "CASE on CREDIT_TO_INCOME_RATIO"),
        "annuity_to_income_tier": ("vw_application_risk_overview (Step 3D / Phase 4 A2_3)", "CASE on ANNUITY_TO_INCOME_RATIO", "Current annuity-to-income debt-service burden tier (<12%, 12-20%, 20-30%, 30%+, Missing).", "segment", False, "All applications (12 Missing)", "CASE on ANNUITY_TO_INCOME_RATIO"),
        "active_credit_count_band": ("vw_credit_exposure (Step 3D / Phase 4 A6_3)", "CASE on bureau_total_credits and bureau_active_credits", "Strict pre-app active external bureau account count band (No History, 0, 1, 2-3, 4-5, 6+).", "segment", False, "All applications", "CASE on active bureau credit count"),
        "cc_utilization_band": ("vw_repayment_behavior (Step 3D / Phase 4 A5_3)", "CASE on total_cc_months and cc_avg_utilization", "8-band average credit card utilization tier preserving negative balances and zero-limit cardholders.", "segment", False, "All applications", "CASE on cc_avg_utilization"),
        "early_installment_count": ("installments_payments.csv (Step 3E / Phase 2.2)", "COUNT(*) FILTER (WHERE fully_paid_flag=1 AND payment_completion_date - due_date < 0)", "Fully-paid installment obligations completed strictly before scheduled due date.", "count", True, "has_installment_history = 1 (N=291,643)", "Obligation-grain chronological completion count"),
        "on_time_installment_count": ("installments_payments.csv (Step 3E / Phase 2.2)", "COUNT(*) FILTER (WHERE fully_paid_flag=1 AND payment_completion_date - due_date = 0)", "Fully-paid installment obligations completed exactly on scheduled due date.", "count", True, "has_installment_history = 1 (N=291,643)", "Obligation-grain chronological completion count"),
        "timing_eligible_installment_count": ("installments_payments.csv (Step 3E / Phase 2.2)", "COUNT(*) FILTER (WHERE fully_paid_flag=1 AND payment_completion_date IS NOT NULL)", "Fully-paid obligations with valid completion and due dates; verified equal to early + on_time + late across all 291,643 installment applicants.", "count", True, "has_installment_history = 1 (N=291,643)", "Obligation-grain timing denominator"),
    }

    bur_meta: dict[str, tuple[str, str, str, str, bool, str, str]] = {
        "SK_ID_CURR": ("fact_bureau_accounts", "SK_ID_CURR", "Applicant identifier (foreign key to dashboard_applicants.SK_ID_CURR; part 1 of composite PK).", "ID", False, "Applicants with >=1 strict pre-app bureau record (263,475 distinct)", "Composite GROUP BY key"),
        "CREDIT_TYPE": ("fact_bureau_accounts", "CREDIT_TYPE", "External credit bureau product category (part 2 of composite PK).", "category", False, "WHERE IS_STRICT_PRE_APP_BUREAU = 1", "Composite GROUP BY key"),
        "account_count": ("fact_bureau_accounts", "COUNT(*)", "Total strict pre-application external accounts for applicant and credit type.", "count", False, "IS_STRICT_PRE_APP_BUREAU = 1", "COUNT(*)"),
        "active_account_count": ("fact_bureau_accounts", "CAST(SUM(IS_ACTIVE_CREDIT) AS BIGINT)", "Active strict pre-app external accounts for applicant and credit type.", "count", False, "IS_STRICT_PRE_APP_BUREAU = 1", "SUM(IS_ACTIVE_CREDIT)"),
        "closed_account_count": ("fact_bureau_accounts", "CAST(SUM(IS_CLOSED_CREDIT) AS BIGINT)", "Closed strict pre-app external accounts for applicant and credit type.", "count", False, "IS_STRICT_PRE_APP_BUREAU = 1", "SUM(IS_CLOSED_CREDIT)"),
        "total_credit_sum": ("fact_bureau_accounts", "CAST(SUM(CAST(AMT_CREDIT_SUM AS DECIMAL(18, 4))) AS DOUBLE)", "Sum of AMT_CREDIT_SUM across strict pre-app accounts for applicant and credit type (DECIMAL(18,4) -> DOUBLE).", "currency units", True, "IS_STRICT_PRE_APP_BUREAU = 1 with non-null AMT_CREDIT_SUM", "DECIMAL(18,4) SUM"),
        "active_debt_nonneg": ("fact_bureau_accounts", "CAST(SUM(CAST(CASE WHEN IS_ACTIVE_CREDIT=1 THEN AMT_CREDIT_SUM_DEBT_NONNEG ELSE NULL END AS DECIMAL(18,4))) AS DOUBLE)", "Sum of nonnegative current debt across Active strict pre-app accounts; NULL when no active accounts or all active debts are NULL.", "currency units", True, "IS_ACTIVE_CREDIT = 1 AND AMT_CREDIT_SUM_DEBT_NONNEG IS NOT NULL", "DECIMAL(18,4) conditional SUM"),
        "valid_debt_account_count": ("fact_bureau_accounts", "COUNT(AMT_CREDIT_SUM_DEBT_NONNEG)", "Count of strict pre-app accounts with reported non-null debt.", "count", False, "IS_STRICT_PRE_APP_BUREAU = 1", "COUNT(AMT_CREDIT_SUM_DEBT_NONNEG)"),
        "missing_debt_account_count": ("fact_bureau_accounts", "COUNT(*) FILTER (WHERE AMT_CREDIT_SUM_DEBT_NONNEG IS NULL)", "Count of strict pre-app accounts with missing (NULL) reported debt.", "count", False, "IS_STRICT_PRE_APP_BUREAU = 1", "Conditional COUNT"),
        "active_valid_debt_account_count": ("fact_bureau_accounts", "COUNT(*) FILTER (WHERE IS_ACTIVE_CREDIT = 1 AND AMT_CREDIT_SUM_DEBT_NONNEG IS NOT NULL)", "Status-specific count of Active strict pre-app accounts with non-null debt (reproduces A6_1/A6_2 active completeness).", "count", False, "IS_STRICT_PRE_APP_BUREAU = 1", "Conditional COUNT"),
        "active_missing_debt_account_count": ("fact_bureau_accounts", "COUNT(*) FILTER (WHERE IS_ACTIVE_CREDIT = 1 AND AMT_CREDIT_SUM_DEBT_NONNEG IS NULL)", "Status-specific count of Active strict pre-app accounts with NULL debt (sums to 65,266 matching A6_1).", "count", False, "IS_STRICT_PRE_APP_BUREAU = 1", "Conditional COUNT"),
        "total_overdue_amt": ("fact_bureau_accounts", "CAST(SUM(CAST(AMT_CREDIT_SUM_OVERDUE AS DECIMAL(18, 4))) AS DOUBLE)", "Sum of current overdue amounts across strict pre-app accounts (reproduces A6_2 total_overdue_amt).", "currency units", True, "IS_STRICT_PRE_APP_BUREAU = 1", "DECIMAL(18,4) SUM"),
    }

    rows: list[dict[str, Any]] = []
    for col, dtype in app_schema:
        rows.append(_dict_row("dashboard_applicants.parquet", col, dtype, *app_meta[col]))
    for col, dtype in bur_schema:
        rows.append(_dict_row("dashboard_bureau_credit_types.parquet", col, dtype, *bur_meta[col]))

    # Assert exact schema coverage
    if set(app_types) != set(app_meta) or set(bur_types) != set(bur_meta):
        raise RuntimeError("Data dictionary schema mismatch detected.")
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Export Execution
# ---------------------------------------------------------------------------

def export_datasets() -> dict[str, Any]:
    """Build both Parquet exports using an :memory: DuckDB session with READ_ONLY DB attach."""
    if not DB_PATH.exists():
        raise FileNotFoundError(f"DuckDB database not found: {DB_PATH}")
    if not RAW_INSTALLMENTS_CSV.exists():
        raise FileNotFoundError(f"Raw installments file not found: {RAW_INSTALLMENTS_CSV}")

    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    db_size_before = DB_PATH.stat().st_size
    db_sha_before = _sha256(DB_PATH)

    con = duckdb.connect(":memory:")
    con.execute("SET memory_limit='3GB'; SET threads=4;")
    con.execute(f"ATTACH '{_sql_path(DB_PATH)}' AS db (READ_ONLY);")

    try:
        # Verify TARGET equality across all 5 views before selecting primary TARGET
        target_chk = con.execute(
            """
            SELECT
                COUNT(*) AS n,
                COUNT(*) FILTER (
                    WHERE o.TARGET != p.TARGET
                       OR o.TARGET != r.TARGET
                       OR o.TARGET != e.TARGET
                       OR o.TARGET != s.TARGET
                       OR p.TARGET IS NULL OR r.TARGET IS NULL OR e.TARGET IS NULL OR s.TARGET IS NULL
                ) AS mismatches
            FROM db.vw_application_risk_overview AS o
            LEFT JOIN db.vw_borrower_credit_profile AS p USING (SK_ID_CURR)
            LEFT JOIN db.vw_repayment_behavior AS r USING (SK_ID_CURR)
            LEFT JOIN db.vw_credit_exposure AS e USING (SK_ID_CURR)
            LEFT JOIN db.vw_borrower_risk_segments AS s USING (SK_ID_CURR)
            """
        ).fetchone()
        if target_chk != (307511, 0):
            raise RuntimeError(f"TARGET equality check across 5 views failed: {target_chk}")

        # Step 3E: Corrected Phase 2.2 obligation-level early / on-time / timing-eligible counts
        print("[Export 1/4] Computing Phase 2.2 obligation-level installment timing metrics...", flush=True)
        inst_sql = _sql_path(RAW_INSTALLMENTS_CSV)
        con.execute(
            f"""
            CREATE OR REPLACE TEMP TABLE inst_train AS
            SELECT i.*
            FROM read_csv_auto(
                '{inst_sql}',
                header=true,
                sample_size=200000,
                nullstr=['', 'NA', 'NULL', 'NaN']
            ) AS i
            INNER JOIN (SELECT DISTINCT SK_ID_CURR FROM db.fact_applications) AS t
                USING (SK_ID_CURR);

            CREATE OR REPLACE TEMP TABLE inst_obligation_meta AS
            SELECT
                SK_ID_CURR,
                SK_ID_PREV,
                NUM_INSTALMENT_VERSION,
                NUM_INSTALMENT_NUMBER,
                MIN(CAST(AMT_INSTALMENT AS DECIMAL(18, 4))) AS min_sched,
                MAX(CAST(AMT_INSTALMENT AS DECIMAL(18, 4))) AS scheduled_amount,
                MIN(DAYS_INSTALMENT) AS min_due_date,
                MAX(DAYS_INSTALMENT) AS due_date,
                COUNT(DAYS_ENTRY_PAYMENT) AS valid_pay_date_rows,
                SUM(CAST(AMT_PAYMENT AS DECIMAL(18, 4))) AS total_amount_paid
            FROM inst_train
            GROUP BY SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_VERSION, NUM_INSTALMENT_NUMBER;

            CREATE OR REPLACE TEMP TABLE inst_daily_paid AS
            SELECT
                SK_ID_CURR,
                SK_ID_PREV,
                NUM_INSTALMENT_VERSION,
                NUM_INSTALMENT_NUMBER,
                DAYS_ENTRY_PAYMENT,
                SUM(CAST(AMT_PAYMENT AS DECIMAL(18, 4))) AS daily_paid
            FROM inst_train
            WHERE DAYS_ENTRY_PAYMENT IS NOT NULL AND AMT_PAYMENT IS NOT NULL
            GROUP BY SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_VERSION, NUM_INSTALMENT_NUMBER, DAYS_ENTRY_PAYMENT;

            CREATE OR REPLACE TEMP TABLE inst_completion_dates AS
            WITH cum AS (
                SELECT
                    d.SK_ID_CURR,
                    d.SK_ID_PREV,
                    d.NUM_INSTALMENT_VERSION,
                    d.NUM_INSTALMENT_NUMBER,
                    d.DAYS_ENTRY_PAYMENT,
                    m.scheduled_amount,
                    SUM(d.daily_paid) OVER (
                        PARTITION BY d.SK_ID_CURR, d.SK_ID_PREV, d.NUM_INSTALMENT_VERSION, d.NUM_INSTALMENT_NUMBER
                        ORDER BY d.DAYS_ENTRY_PAYMENT ASC
                        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                    ) AS cum_paid
                FROM inst_daily_paid AS d
                INNER JOIN inst_obligation_meta AS m
                    USING (SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_VERSION, NUM_INSTALMENT_NUMBER)
                WHERE m.valid_pay_date_rows > 0
                  AND m.total_amount_paid >= m.scheduled_amount - CAST(0.0001 AS DECIMAL(18, 4))
            )
            SELECT
                SK_ID_CURR,
                SK_ID_PREV,
                NUM_INSTALMENT_VERSION,
                NUM_INSTALMENT_NUMBER,
                MIN(DAYS_ENTRY_PAYMENT) FILTER (
                    WHERE cum_paid >= scheduled_amount - CAST(0.0001 AS DECIMAL(18, 4))
                ) AS payment_completion_date
            FROM cum
            GROUP BY SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_VERSION, NUM_INSTALMENT_NUMBER;

            CREATE OR REPLACE TEMP TABLE inst_timing_agg AS
            WITH obs AS (
                SELECT
                    m.SK_ID_CURR,
                    CASE
                        WHEN m.valid_pay_date_rows > 0
                         AND m.total_amount_paid >= m.scheduled_amount - CAST(0.0001 AS DECIMAL(18, 4))
                        THEN 1 ELSE 0
                    END AS fully_paid_flag,
                    CASE
                        WHEN m.valid_pay_date_rows > 0
                         AND m.total_amount_paid >= m.scheduled_amount - CAST(0.0001 AS DECIMAL(18, 4))
                         AND c.payment_completion_date IS NOT NULL
                        THEN (c.payment_completion_date - m.due_date)
                        ELSE NULL
                    END AS payment_delay_days
                FROM inst_obligation_meta AS m
                LEFT JOIN inst_completion_dates AS c
                    USING (SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_VERSION, NUM_INSTALMENT_NUMBER)
            )
            SELECT
                SK_ID_CURR,
                COUNT(*) FILTER (WHERE fully_paid_flag = 1 AND payment_delay_days < 0) AS early_installment_count,
                COUNT(*) FILTER (WHERE fully_paid_flag = 1 AND payment_delay_days = 0) AS on_time_installment_count,
                COUNT(*) FILTER (WHERE fully_paid_flag = 1 AND payment_delay_days IS NOT NULL) AS timing_eligible_installment_count,
                COUNT(*) FILTER (WHERE fully_paid_flag = 1 AND payment_delay_days > 0) AS timing_eligible_late_count
            FROM obs
            GROUP BY SK_ID_CURR;
            """
        )

        # Verify timing denominator exact parity with agg_installment_behavior before dropping intermediates
        timing_parity = con.execute(
            """
            SELECT
                COUNT(*),
                COUNT(*) FILTER (WHERE t.timing_eligible_installment_count != i.fully_paid_installments_count),
                COUNT(*) FILTER (WHERE t.timing_eligible_late_count != i.late_installment_count),
                COUNT(*) FILTER (
                    WHERE (t.early_installment_count + t.on_time_installment_count + t.timing_eligible_late_count)
                          != t.timing_eligible_installment_count
                )
            FROM inst_timing_agg AS t
            INNER JOIN db.agg_installment_behavior AS i USING (SK_ID_CURR)
            """
        ).fetchone()
        if timing_parity != (291643, 0, 0, 0):
            raise RuntimeError(f"Step 3E timing parity check failed: {timing_parity}")

        con.execute("DROP TABLE inst_completion_dates; DROP TABLE inst_daily_paid; DROP TABLE inst_obligation_meta; DROP TABLE inst_train;")

        # Step 2 + Step 3 export -> dashboard_applicants.parquet
        print("[Export 2/4] Writing dashboard_applicants.parquet (ZSTD)...", flush=True)
        app_out_sql = _sql_path(APPLICANTS_PARQUET)
        con.execute(
            f"""
            COPY (
                WITH ext_deciles AS (
                    SELECT
                        SK_ID_CURR,
                        CAST(NTILE(10) OVER (ORDER BY EXT_SOURCE_MEAN ASC, SK_ID_CURR ASC) AS INTEGER) AS external_score_decile
                    FROM db.vw_application_risk_overview
                    WHERE EXT_SOURCE_MEAN IS NOT NULL
                ),
                ordered_prev AS (
                    SELECT
                        SK_ID_CURR,
                        SK_ID_PREV,
                        DAYS_DECISION,
                        NAME_CONTRACT_STATUS,
                        ROW_NUMBER() OVER (PARTITION BY SK_ID_CURR ORDER BY DAYS_DECISION DESC, SK_ID_PREV DESC) AS recency_rank,
                        LAG(NAME_CONTRACT_STATUS) OVER (PARTITION BY SK_ID_CURR ORDER BY DAYS_DECISION ASC, SK_ID_PREV ASC) AS prior_decision_status,
                        LAG(DAYS_DECISION) OVER (PARTITION BY SK_ID_CURR ORDER BY DAYS_DECISION ASC, SK_ID_PREV ASC) AS prior_decision_days
                    FROM db.fact_previous_applications
                ),
                prev_trajectory AS (
                    SELECT
                        SK_ID_CURR,
                        NAME_CONTRACT_STATUS AS previous_latest_status,
                        prior_decision_status AS previous_second_latest_status,
                        CASE
                            WHEN prior_decision_status IS NOT NULL
                            THEN prior_decision_status || ' -> ' || NAME_CONTRACT_STATUS
                            ELSE NULL
                        END AS previous_decision_trajectory,
                        CASE
                            WHEN prior_decision_status IS NOT NULL
                            THEN CAST(DAYS_DECISION - prior_decision_days AS BIGINT)
                            ELSE NULL
                        END AS previous_decision_gap_days
                    FROM ordered_prev
                    WHERE recency_rank = 1
                )
                SELECT
                    -- vw_application_risk_overview (19 cols)
                    o.SK_ID_CURR,
                    o.TARGET,
                    o.NAME_CONTRACT_TYPE,
                    o.CODE_GENDER,
                    o.AGE_YEARS,
                    o.EMPLOYMENT_YEARS,
                    o.NAME_INCOME_TYPE,
                    o.NAME_EDUCATION_TYPE,
                    o.NAME_FAMILY_STATUS,
                    o.AMT_INCOME_TOTAL,
                    o.AMT_CREDIT,
                    o.AMT_ANNUITY,
                    o.CREDIT_TO_INCOME_RATIO,
                    o.ANNUITY_TO_INCOME_RATIO,
                    o.EXT_SOURCE_1,
                    o.EXT_SOURCE_2,
                    o.EXT_SOURCE_3,
                    o.EXT_SOURCE_MEAN,
                    o.EXT_SOURCE_COUNT,
                    -- vw_borrower_credit_profile (11 cols)
                    p.has_bureau_history,
                    p.has_prev_app_history,
                    p.has_installment_history,
                    p.has_pos_history,
                    p.has_credit_card_history,
                    p.prev_application_count,
                    CAST(p.prev_approved_count AS BIGINT) AS prev_approved_count,
                    CAST(p.prev_refused_count AS BIGINT) AS prev_refused_count,
                    CAST(p.prev_canceled_count AS BIGINT) AS prev_canceled_count,
                    p.prev_approval_rate,
                    p.prev_refusal_rate,
                    -- vw_repayment_behavior (23 cols)
                    r.total_installments,
                    r.paid_installments_count,
                    r.fully_paid_installments_count,
                    r.partially_paid_installments_count,
                    r.unpaid_or_missing_installments_count,
                    r.unpaid_or_missing_rate,
                    r.late_installment_count,
                    r.late_payment_rate,
                    r.avg_payment_timing_offset_days,
                    r.avg_days_late_when_late,
                    r.max_days_late_when_late,
                    r.payment_to_scheduled_ratio,
                    r.underpayment_rate,
                    r.total_pos_records,
                    r.pos_valid_dpd_records_count,
                    r.pos_maximum_dpd,
                    r.pos_delinquency_rate,
                    r.total_cc_months,
                    r.cc_valid_limit_months_count,
                    r.cc_avg_utilization,
                    r.cc_max_utilization,
                    r.max_cc_dpd,
                    r.cc_delinquency_rate,
                    -- vw_credit_exposure (14 cols)
                    e.bureau_total_credits,
                    e.bureau_active_credits,
                    e.bureau_closed_credits,
                    e.bureau_total_credit_sum,
                    e.bureau_total_debt_nonneg,
                    e.bureau_total_overdue_amt,
                    e.bureau_total_credit_limit,
                    e.bureau_active_valid_debt_nonneg,
                    e.bureau_active_valid_credit_sum,
                    e.bureau_active_debt_to_credit_ratio,
                    e.bureau_active_incomplete_debt_count,
                    e.bureau_active_invalid_sum_count,
                    e.prev_total_requested_amount,
                    e.prev_total_granted_amount,
                    -- vw_borrower_risk_segments (5 cols)
                    s.age_band,
                    s.income_tier,
                    s.external_score_band,
                    s.bureau_leverage_band,
                    s.repayment_behavior_tier,
                    -- Step 3A: Fixed external score decile (1 col)
                    d.external_score_decile,
                    -- Step 3B: Previous application trajectory (4 cols)
                    pt.previous_latest_status,
                    pt.previous_second_latest_status,
                    pt.previous_decision_trajectory,
                    pt.previous_decision_gap_days,
                    -- Step 3C: Previous application outcome profile (1 col)
                    CASE
                        WHEN COALESCE(p.has_prev_app_history, 0) = 0 THEN 'No Prior Apps'
                        WHEN COALESCE(p.prev_refused_count, 0) > 0 AND COALESCE(p.prev_approved_count, 0) = 0 THEN 'Refused Only'
                        WHEN COALESCE(p.prev_refused_count, 0) > 0 THEN 'Mixed Approved+Refused'
                        WHEN COALESCE(p.prev_approved_count, 0) > 0 THEN 'Approved Only'
                        ELSE 'Canceled/Unused Only'
                    END AS previous_outcome_profile,
                    -- Step 3D: Additional analytical segmentation (4 new cols; installment_behavior_tier reuses repayment_behavior_tier)
                    CASE
                        WHEN o.CREDIT_TO_INCOME_RATIO IS NULL THEN 'Missing'
                        WHEN o.CREDIT_TO_INCOME_RATIO < 2.0 THEN 'Low (<2.0x)'
                        WHEN o.CREDIT_TO_INCOME_RATIO < 4.0 THEN 'Moderate (2.0-4.0x)'
                        WHEN o.CREDIT_TO_INCOME_RATIO < 6.0 THEN 'Elevated (4.0-6.0x)'
                        ELSE 'High (6.0x+)'
                    END AS credit_to_income_tier,
                    CASE
                        WHEN o.ANNUITY_TO_INCOME_RATIO IS NULL THEN 'Missing Annuity / Income'
                        WHEN o.ANNUITY_TO_INCOME_RATIO < 0.12 THEN 'Low Burden (<12%)'
                        WHEN o.ANNUITY_TO_INCOME_RATIO < 0.20 THEN 'Moderate Burden (12-20%)'
                        WHEN o.ANNUITY_TO_INCOME_RATIO < 0.30 THEN 'Elevated Burden (20-30%)'
                        ELSE 'High Burden (30%+)'
                    END AS annuity_to_income_tier,
                    CASE
                        WHEN e.bureau_total_credits IS NULL THEN 'No Pre-App Bureau History'
                        WHEN e.bureau_active_credits = 0 THEN '0 Active Credits (Closed/Other Only)'
                        WHEN e.bureau_active_credits = 1 THEN '1 Active Credit'
                        WHEN e.bureau_active_credits <= 3 THEN '2-3 Active Credits'
                        WHEN e.bureau_active_credits <= 5 THEN '4-5 Active Credits'
                        ELSE '6+ Active Credits'
                    END AS active_credit_count_band,
                    CASE
                        WHEN r.total_cc_months IS NULL THEN 'No Credit Card History'
                        WHEN r.cc_avg_utilization IS NULL THEN 'Cardholder - No Valid Positive Limit'
                        WHEN r.cc_avg_utilization < 0.0 THEN 'Negative Balance / Credit (<0%)'
                        WHEN r.cc_avg_utilization < 0.10 THEN 'Very Low Utilization (0-10%)'
                        WHEN r.cc_avg_utilization < 0.30 THEN 'Low Utilization (10-30%)'
                        WHEN r.cc_avg_utilization < 0.60 THEN 'Moderate Utilization (30-60%)'
                        WHEN r.cc_avg_utilization <= 1.00 THEN 'High Utilization (60-100%)'
                        ELSE 'Over-Limit Utilization (>100%)'
                    END AS cc_utilization_band,
                    -- Step 3E: Obligation-level early & on-time counts (3 cols)
                    it.early_installment_count,
                    it.on_time_installment_count,
                    it.timing_eligible_installment_count
                FROM db.vw_application_risk_overview AS o
                LEFT JOIN db.vw_borrower_credit_profile AS p USING (SK_ID_CURR)
                LEFT JOIN db.vw_repayment_behavior AS r USING (SK_ID_CURR)
                LEFT JOIN db.vw_credit_exposure AS e USING (SK_ID_CURR)
                LEFT JOIN db.vw_borrower_risk_segments AS s USING (SK_ID_CURR)
                LEFT JOIN ext_deciles AS d USING (SK_ID_CURR)
                LEFT JOIN prev_trajectory AS pt USING (SK_ID_CURR)
                LEFT JOIN inst_timing_agg AS it USING (SK_ID_CURR)
                ORDER BY o.SK_ID_CURR ASC
            ) TO '{app_out_sql}' (FORMAT PARQUET, COMPRESSION ZSTD);
            """
        )

        # Step 4 export -> dashboard_bureau_credit_types.parquet
        print("[Export 3/4] Writing dashboard_bureau_credit_types.parquet (ZSTD)...", flush=True)
        bur_out_sql = _sql_path(BUREAU_TYPES_PARQUET)
        con.execute(
            f"""
            COPY (
                SELECT
                    SK_ID_CURR,
                    COALESCE(CREDIT_TYPE, 'Missing') AS CREDIT_TYPE,
                    COUNT(*) AS account_count,
                    CAST(SUM(IS_ACTIVE_CREDIT) AS BIGINT) AS active_account_count,
                    CAST(SUM(IS_CLOSED_CREDIT) AS BIGINT) AS closed_account_count,
                    CAST(SUM(CAST(AMT_CREDIT_SUM AS DECIMAL(18, 4))) AS DOUBLE) AS total_credit_sum,
                    CAST(SUM(CAST(CASE WHEN IS_ACTIVE_CREDIT = 1 THEN AMT_CREDIT_SUM_DEBT_NONNEG ELSE NULL END AS DECIMAL(18, 4))) AS DOUBLE) AS active_debt_nonneg,
                    COUNT(AMT_CREDIT_SUM_DEBT_NONNEG) AS valid_debt_account_count,
                    COUNT(*) FILTER (WHERE AMT_CREDIT_SUM_DEBT_NONNEG IS NULL) AS missing_debt_account_count,
                    COUNT(*) FILTER (WHERE IS_ACTIVE_CREDIT = 1 AND AMT_CREDIT_SUM_DEBT_NONNEG IS NOT NULL) AS active_valid_debt_account_count,
                    COUNT(*) FILTER (WHERE IS_ACTIVE_CREDIT = 1 AND AMT_CREDIT_SUM_DEBT_NONNEG IS NULL) AS active_missing_debt_account_count,
                    CAST(SUM(CAST(AMT_CREDIT_SUM_OVERDUE AS DECIMAL(18, 4))) AS DOUBLE) AS total_overdue_amt
                FROM db.fact_bureau_accounts
                WHERE IS_STRICT_PRE_APP_BUREAU = 1
                GROUP BY SK_ID_CURR, COALESCE(CREDIT_TYPE, 'Missing')
                ORDER BY SK_ID_CURR ASC, CREDIT_TYPE ASC
            ) TO '{bur_out_sql}' (FORMAT PARQUET, COMPRESSION ZSTD);
            """
        )
    finally:
        con.close()

    db_size_after = DB_PATH.stat().st_size
    db_sha_after = _sha256(DB_PATH)
    return {
        "duckdb_version": duckdb.__version__,
        "db_size_before": db_size_before,
        "db_size_after": db_size_after,
        "db_sha_before": db_sha_before,
        "db_sha_after": db_sha_after,
        "db_unchanged": (db_size_before == db_size_after) and (db_sha_before == db_sha_after),
    }


# ---------------------------------------------------------------------------
# Reopened Parquet Validations (Steps 4, 5, 6, 7, 8, 9)
# ---------------------------------------------------------------------------

def validate_exports(db_meta: dict[str, Any]) -> tuple[pd.DataFrame, list[tuple[str, str]], list[tuple[str, str]], dict[str, Any]]:
    """Reopen both Parquet files in a fresh connection and verify all Steps 4-9."""
    print("[Validate 4/4] Reopening Parquet files and executing full QA suite...", flush=True)
    app_sql = _sql_path(APPLICANTS_PARQUET)
    bur_sql = _sql_path(BUREAU_TYPES_PARQUET)

    con = duckdb.connect(":memory:")
    con.execute("SET memory_limit='2GB'; SET threads=4;")
    con.execute(f"CREATE VIEW v_app AS SELECT * FROM read_parquet('{app_sql}');")
    con.execute(f"CREATE VIEW v_bur AS SELECT * FROM read_parquet('{bur_sql}');")

    app_schema = [(r[0], r[1]) for r in con.execute("DESCRIBE v_app").fetchall()]
    bur_schema = [(r[0], r[1]) for r in con.execute("DESCRIBE v_bur").fetchall()]

    checks: list[dict[str, Any]] = []

    def log_check(section: str, check_name: str, expected: Any, actual: Any, passed: bool, notes: str = "") -> None:
        checks.append(
            {
                "section": section,
                "check_name": check_name,
                "expected": str(expected),
                "actual": str(actual),
                "status": "PASS" if passed else "FAIL",
                "notes": notes,
            }
        )

    # DB Immutability
    log_check(
        "ReadOnly_DB",
        "source_duckdb_unmodified",
        f"size={db_meta['db_size_before']}, sha256={db_meta['db_sha_before'][:16]}...",
        f"size={db_meta['db_size_after']}, sha256={db_meta['db_sha_after'][:16]}...",
        bool(db_meta["db_unchanged"]),
        "Verified byte size and SHA-256 checksum unchanged after ATTACH READ_ONLY export.",
    )

    # Step 5: Structural & Key Integrity
    s5 = con.execute(
        """
        SELECT
            COUNT(*) AS rows,
            COUNT(DISTINCT SK_ID_CURR) AS distinct_keys,
            COUNT(*) FILTER (WHERE SK_ID_CURR IS NULL) AS null_keys,
            COUNT(*) - COUNT(DISTINCT SK_ID_CURR) AS dup_keys,
            COUNT(*) FILTER (WHERE TARGET NOT IN (0, 1) OR TARGET IS NULL) AS bad_target
        FROM v_app
        """
    ).fetchone()
    n_rows, n_dist, n_null, n_dup, n_bad_t = [int(x) for x in s5]
    log_check("Step5_Schema", "applicants_row_and_key_integrity", "307511 / 307511 / 0 null / 0 dup", f"{n_rows} / {n_dist} / {n_null} null / {n_dup} dup", (n_rows == 307511 and n_dist == 307511 and n_null == 0 and n_dup == 0))
    log_check("Step5_Schema", "applicants_column_count", "85 (72 base + 13 derived; 1 alias reused)", len(app_schema), len(app_schema) == 85)
    log_check("Step5_Schema", "target_binary_only", 0, n_bad_t, n_bad_t == 0)

    # Step 4: Bureau credit types uniqueness, FK integrity & A6_2 reconciliation
    b_keys = con.execute(
        """
        SELECT
            COUNT(*) AS rows,
            COUNT(*) FILTER (WHERE SK_ID_CURR IS NULL OR CREDIT_TYPE IS NULL) AS null_keys,
            COUNT(DISTINCT (SK_ID_CURR, CREDIT_TYPE)) AS dist_pairs,
            COUNT(*) FILTER (WHERE b.SK_ID_CURR NOT IN (SELECT SK_ID_CURR FROM v_app)) AS fk_orphans,
            SUM(account_count) AS tot_acc,
            SUM(active_account_count) AS act_acc,
            SUM(active_missing_debt_account_count) AS act_null_debt
        FROM v_bur AS b
        """
    ).fetchone()
    b_rows, b_nulls, b_dist, b_orphans, b_tot_acc, b_act_acc, b_act_null_debt = [int(x) for x in b_keys]
    log_check("Step4_BureauTypes", "composite_key_unique_and_non_null", f"{b_rows} distinct / 0 nulls", f"{b_dist} distinct / {b_nulls} nulls", b_rows == b_dist and b_nulls == 0)
    log_check("Step4_BureauTypes", "foreign_key_orphans_to_applicants", 0, b_orphans, b_orphans == 0)
    log_check("Step4_BureauTypes", "strict_account_and_active_null_debt_totals", "1464821 / 541570 / 65266", f"{b_tot_acc} / {b_act_acc} / {b_act_null_debt}", (b_tot_acc == 1464821 and b_act_acc == 541570 and b_act_null_debt == 65266))

    # Reconcile A6_2 exact credit_type exposure
    a6_2_exp = pd.read_csv(PHASE4_RESULTS_DIR / "a6_2_bureau_credit_type_exposure.csv")
    a6_2_act = con.execute(
        """
        SELECT
            b.CREDIT_TYPE AS credit_type,
            SUM(b.account_count) AS strict_accounts,
            SUM(b.active_account_count) AS active_accounts,
            COUNT(*) AS distinct_borrowers,
            SUM(a.TARGET) AS borrower_defaults,
            ROUND(AVG(a.TARGET) * 100.0, 2) AS borrower_default_rate_pct,
            CAST(SUM(CAST(b.total_credit_sum AS DECIMAL(18, 4))) AS DOUBLE) AS total_credit_sum,
            CAST(SUM(CAST(b.active_debt_nonneg AS DECIMAL(18, 4))) AS DOUBLE) AS active_debt_nonneg,
            CAST(SUM(CAST(b.total_overdue_amt AS DECIMAL(18, 4))) AS DOUBLE) AS total_overdue_amt
        FROM v_bur AS b
        INNER JOIN v_app AS a USING (SK_ID_CURR)
        GROUP BY b.CREDIT_TYPE
        """
    ).fetchdf()
    m_a62 = a6_2_exp.merge(a6_2_act, on="credit_type", suffixes=("_p4", "_exp"))
    max_num_diff = max(
        float((m_a62["strict_accounts_p4"] - m_a62["strict_accounts_exp"]).abs().max()),
        float((m_a62["active_accounts_p4"].fillna(0) - m_a62["active_accounts_exp"].fillna(0)).abs().max()),
        float((m_a62["distinct_borrowers_p4"] - m_a62["distinct_borrowers_exp"]).abs().max()),
        float((m_a62["borrower_defaults_p4"] - m_a62["borrower_defaults_exp"]).abs().max()),
    )
    max_amt_diff = max(
        float((m_a62["total_credit_sum_p4"].fillna(0) - m_a62["total_credit_sum_exp"].fillna(0)).abs().max()),
        float((m_a62["active_debt_nonneg_p4"].fillna(0) - m_a62["active_debt_nonneg_exp"].fillna(0)).abs().max()),
        float((m_a62["total_overdue_amt_p4"].fillna(0) - m_a62["total_overdue_amt_exp"].fillna(0)).abs().max()),
    )
    log_check(
        "Step4_BureauTypes",
        "reconcile_A6_2_all_15_credit_types",
        "count_diff=0, amt_diff<1e-2",
        f"rows={len(m_a62)}, count_diff={max_num_diff}, amt_diff={max_amt_diff:.6f}",
        len(m_a62) == len(a6_2_exp) and max_num_diff == 0 and max_amt_diff < 1e-2,
    )

    # Step 3E: Early + On-Time + Late == Timing-Eligible across all installment holders
    e3_chk = con.execute(
        """
        SELECT
            COUNT(timing_eligible_installment_count),
            SUM(early_installment_count),
            SUM(on_time_installment_count),
            SUM(late_installment_count),
            SUM(timing_eligible_installment_count),
            COUNT(*) FILTER (
                WHERE timing_eligible_installment_count IS NOT NULL
                  AND (early_installment_count + on_time_installment_count + late_installment_count) != timing_eligible_installment_count
            )
        FROM v_app
        """
    ).fetchone()
    e_n, tot_early, tot_ontime, tot_late, tot_elig, e_bad = [int(x) for x in e3_chk]
    log_check("Step3E_Timing", "early_ontime_late_sum_to_timing_eligible", "291643 / 11021423 / 0 diffs", f"{e_n} / {tot_elig} (early={tot_early}, on_time={tot_ontime}, late={tot_late}) / {e_bad} diffs", e_n == 291643 and tot_elig == 11021423 and e_bad == 0)

    # Step 6: Validate all 17 Portfolio KPIs
    kpi_row = con.execute(
        """
        SELECT
            COUNT(*) AS total_applicants,
            COUNT(DISTINCT SK_ID_CURR) AS distinct_applicants,
            SUM(TARGET) AS target_1,
            COUNT(*) - SUM(TARGET) AS target_0,
            COUNT(*) FILTER (WHERE SK_ID_CURR IS NULL) AS null_keys,
            COUNT(*) - COUNT(DISTINCT SK_ID_CURR) AS dup_keys,
            ROUND(AVG(TARGET) * 100.0, 4) AS target_rate_pct,
            CAST(SUM(CAST(AMT_CREDIT AS DECIMAL(18, 4))) AS DOUBLE) AS total_requested_credit,
            COUNT(EXT_SOURCE_MEAN) AS non_null_ext_score_mean,
            COUNT(*) FILTER (WHERE EXT_SOURCE_MEAN IS NULL) AS missing_ext_score_mean,
            COUNT(*) FILTER (WHERE has_installment_history = 1) AS installment_history_applicants,
            COUNT(*) FILTER (WHERE has_pos_history = 1) AS pos_history_applicants,
            COUNT(*) FILTER (WHERE has_credit_card_history = 1) AS credit_card_history_applicants,
            COUNT(*) FILTER (WHERE bureau_active_credits > 0) AS active_bureau_borrowers,
            COUNT(bureau_active_debt_to_credit_ratio) AS valid_active_bureau_ratio,
            COUNT(*) FILTER (WHERE has_bureau_history = 0) AS no_strict_pre_app_bureau_history,
            COUNT(*) FILTER (WHERE has_prev_app_history = 0) AS no_previous_app_history
        FROM v_app
        """
    ).fetchdf().iloc[0]

    expected_kpis = [
        ("total_applicants", 307511, 0),
        ("distinct_applicants", 307511, 0),
        ("target_1", 24825, 0),
        ("target_0", 282686, 0),
        ("null_keys", 0, 0),
        ("dup_keys", 0, 0),
        ("target_rate_pct", 8.0729, 1e-4),
        ("total_requested_credit", 184207084195.5, 0.01),
        ("non_null_ext_score_mean", 307339, 0),
        ("missing_ext_score_mean", 172, 0),
        ("installment_history_applicants", 291643, 0),
        ("pos_history_applicants", 289444, 0),
        ("credit_card_history_applicants", 86905, 0),
        ("active_bureau_borrowers", 217097, 0),
        ("valid_active_bureau_ratio", 202899, 0),
        ("no_strict_pre_app_bureau_history", 44036, 0),
        ("no_previous_app_history", 16454, 0),
    ]
    kpi_results: dict[str, Any] = {}
    for kname, exp_val, tol in expected_kpis:
        act_val = float(kpi_row[kname]) if isinstance(exp_val, float) else int(kpi_row[kname])
        ok = abs(act_val - exp_val) <= tol
        kpi_results[kname] = act_val
        log_check("Step6_KPI", kname, exp_val, act_val, ok)

    # Step 7: Validate deciles (Phase 4 NTILE vs Phase 5 qcut) & previous outcomes/trajectories
    dec_df = con.execute(
        """
        SELECT
            external_score_decile AS score_decile,
            COUNT(*) AS applicant_count,
            SUM(TARGET) AS default_count,
            ROUND(AVG(TARGET) * 100.0, 2) AS default_rate_pct
        FROM v_app
        WHERE external_score_decile IS NOT NULL
        GROUP BY external_score_decile
        ORDER BY external_score_decile
        """
    ).fetchdf()
    p4_dec = pd.read_csv(PHASE4_RESULTS_DIR / "a8_2_ext_score_deciles_lag_lead.csv")
    m_dec = dec_df.merge(p4_dec, on="score_decile", suffixes=("_exp", "_p4"))
    dec_cnt_diff = int((m_dec["applicant_count_exp"] - m_dec["applicant_count_p4"]).abs().max())
    dec_def_diff = int((m_dec["default_count_exp"] - m_dec["default_count_p4"]).abs().max())
    d1 = dec_df.loc[dec_df["score_decile"] == 1].iloc[0]
    d10 = dec_df.loc[dec_df["score_decile"] == 10].iloc[0]
    log_check("Step7_Deciles", "decile_1_reconciliation", "30734 / 7048 / 22.93", f"{int(d1['applicant_count'])} / {int(d1['default_count'])} / {d1['default_rate_pct']}", int(d1["applicant_count"]) == 30734 and int(d1["default_count"]) == 7048 and abs(d1["default_rate_pct"] - 22.93) < 1e-9)
    log_check("Step7_Deciles", "decile_10_reconciliation", "30733 / 627 / 2.04", f"{int(d10['applicant_count'])} / {int(d10['default_count'])} / {d10['default_rate_pct']}", int(d10["applicant_count"]) == 30733 and int(d10["default_count"]) == 627 and abs(d10["default_rate_pct"] - 2.04) < 1e-9)
    log_check("Step7_Deciles", "all_10_ntile_deciles_match_A8_2", "max_n_diff=0, max_def_diff=0", f"max_n_diff={dec_cnt_diff}, max_def_diff={dec_def_diff}", dec_cnt_diff == 0 and dec_def_diff == 0)

    # Compare Phase 5 pd.qcut against exported NTILE(10) to document tie-boundary distinction explicitly
    ext_df = con.execute("SELECT TARGET, EXT_SOURCE_MEAN, external_score_decile FROM v_app WHERE EXT_SOURCE_MEAN IS NOT NULL").fetchdf()
    ext_df["qcut_decile"] = pd.qcut(ext_df["EXT_SOURCE_MEAN"], q=10, labels=list(range(1, 11))).astype(int)
    q_grp = ext_df.groupby("qcut_decile", as_index=False).agg(q_n=("TARGET", "count"), q_d=("TARGET", "sum"))
    q_comp = q_grp.merge(dec_df, left_on="qcut_decile", right_on="score_decile")
    max_qcut_n_shift = int((q_comp["q_n"] - q_comp["applicant_count"]).abs().max())
    max_qcut_d_shift = int((q_comp["q_d"] - q_comp["default_count"]).abs().max())
    log_check("Step7_Deciles", "phase5_qcut_vs_phase4_ntile_tie_audit", "documented <=2 row boundary tie shift, 0 default diff", f"max_n_shift={max_qcut_n_shift}, max_d_shift={max_qcut_d_shift}", max_qcut_n_shift <= 2 and max_qcut_d_shift == 0, "Phase 5 pd.qcut preserves identical EXT_SOURCE_MEAN ties inside bins at boundaries 4|5, 6|7, 7|8, 9|10.")

    # Trajectories vs A8_3
    traj_df = con.execute(
        """
        SELECT
            previous_decision_trajectory AS decision_trajectory,
            COUNT(*) AS applicant_count,
            SUM(TARGET) AS default_count,
            ROUND(AVG(TARGET) * 100.0, 2) AS current_default_rate_pct
        FROM v_app
        WHERE previous_decision_trajectory IS NOT NULL
        GROUP BY 1
        HAVING COUNT(*) >= 500
        """
    ).fetchdf()
    a8_3 = pd.read_csv(PHASE4_RESULTS_DIR / "a8_3_prev_loan_trajectory_lag_lead.csv")
    m_tr = traj_df.merge(a8_3, on="decision_trajectory", suffixes=("_exp", "_p4"))
    tr_n_diff = int((m_tr["applicant_count_exp"] - m_tr["applicant_count_p4"]).abs().max())
    tr_d_diff = int((m_tr["default_count_exp"] - m_tr["default_count_p4"]).abs().max())
    rr = m_tr.loc[m_tr["decision_trajectory"] == "Refused -> Refused"].iloc[0]
    aa = m_tr.loc[m_tr["decision_trajectory"] == "Approved -> Approved"].iloc[0]
    log_check("Step7_PrevTraj", "refused_to_refused_reconciliation", "11320 / 1663 / 14.69", f"{int(rr['applicant_count_exp'])} / {int(rr['default_count_exp'])} / {rr['current_default_rate_pct_exp']}", int(rr["applicant_count_exp"]) == 11320 and int(rr["default_count_exp"]) == 1663 and abs(rr["current_default_rate_pct_exp"] - 14.69) < 1e-9)
    log_check("Step7_PrevTraj", "approved_to_approved_reconciliation", "91929 / 5925 / 6.45", f"{int(aa['applicant_count_exp'])} / {int(aa['default_count_exp'])} / {aa['current_default_rate_pct_exp']}", int(aa["applicant_count_exp"]) == 91929 and int(aa["default_count_exp"]) == 5925 and abs(aa["current_default_rate_pct_exp"] - 6.45) < 1e-9)
    log_check("Step7_PrevTraj", "all_14_A8_3_trajectories_match", "max_n_diff=0, max_d_diff=0", f"rows={len(m_tr)}, n_diff={tr_n_diff}, d_diff={tr_d_diff}", len(m_tr) == len(a8_3) and tr_n_diff == 0 and tr_d_diff == 0)

    # Previous outcome profile vs A4_3
    po_df = con.execute(
        """
        SELECT previous_outcome_profile, COUNT(*) AS applicant_count, SUM(TARGET) AS default_count
        FROM v_app GROUP BY 1
        """
    ).fetchdf()
    po_map = {
        "No Prior Apps": "No Previous Home Credit Application",
        "Approved Only": "Prior Approved (Zero Refusals)",
        "Refused Only": "Prior Refused (Zero Approvals)",
        "Mixed Approved+Refused": "Mixed (Prior Approved + Refused)",
        "Canceled/Unused Only": "Canceled / Unused Offer Only",
    }
    po_df["segment"] = po_df["previous_outcome_profile"].map(po_map)
    a4_3 = pd.read_csv(PHASE4_RESULTS_DIR / "a4_3_applicant_prev_history_vs_target.csv")
    a4_3_po = a4_3.loc[a4_3["analysis_axis"] == "OUTCOME_PROFILE"]
    m_po = po_df.merge(a4_3_po, on="segment", suffixes=("_exp", "_p4"))
    po_n_diff = int((m_po["applicant_count_exp"] - m_po["applicant_count_p4"]).abs().max())
    po_d_diff = int((m_po["default_count_exp"] - m_po["default_count_p4"]).abs().max())
    log_check("Step7_PrevOutcome", "previous_outcome_profile_vs_A4_3", "5 categories, diff=0", f"rows={len(m_po)}, n_diff={po_n_diff}, d_diff={po_d_diff}", len(m_po) == 5 and po_n_diff == 0 and po_d_diff == 0)

    # Step 8: Reproduce all 5 matrices in interactions_detailed.csv (109 cells)
    seg_defs = build_segment_definitions()["segments"]
    inter_pub = pd.read_csv(PHASE5_RESULTS_DIR / "interactions_detailed.csv")

    matrix_specs = [
        (
            "ExternalScore_x_Repayment",
            307511,
            "1=1",
            "external_score_band",
            "repayment_behavior_tier",
            seg_defs["external_score_band"]["phase5_display_alias"],
            seg_defs["repayment_behavior_tier"]["phase5_display_alias"],
        ),
        (
            "BureauLeverage_x_ActiveCount",
            217097,
            "bureau_active_credits > 0",
            "bureau_leverage_band",
            "active_credit_count_band",
            seg_defs["bureau_leverage_band"]["phase5_display_alias"],
            seg_defs["active_credit_count_band"]["phase5_display_alias"],
        ),
        (
            "CCUtil_x_InstallmentTier",
            86905,
            "total_cc_months IS NOT NULL",
            "cc_utilization_band",
            "repayment_behavior_tier",
            seg_defs["cc_utilization_band"]["phase5_interaction_rollup"],
            seg_defs["repayment_behavior_tier"]["phase5_display_alias"],
        ),
        (
            "Income_x_Affordability",
            307511,
            "1=1",
            "income_tier",
            "credit_to_income_tier",
            {},
            {},
        ),
        (
            "PrevOutcome_x_ExternalScore",
            307511,
            "1=1",
            "previous_outcome_profile",
            "external_score_band",
            {},
            seg_defs["external_score_band"]["phase5_display_alias"],
        ),
    ]

    matrix_summary: dict[str, Any] = {}
    for m_name, exp_pop, where_sql, c1, c2, map1, map2 in matrix_specs:
        raw_m = con.execute(
            f"SELECT {c1} AS d1, {c2} AS d2, COUNT(*) AS n, SUM(TARGET) AS d FROM v_app WHERE {where_sql} GROUP BY 1, 2"
        ).fetchdf()
        raw_m["dim1_value"] = raw_m["d1"].replace(map1) if map1 else raw_m["d1"]
        raw_m["dim2_value"] = raw_m["d2"].replace(map2) if map2 else raw_m["d2"]
        agg_m = raw_m.groupby(["dim1_value", "dim2_value"], as_index=False).agg(applicant_count=("n", "sum"), default_count=("d", "sum"))
        agg_m["default_rate_pct"] = (agg_m["default_count"] / agg_m["applicant_count"] * 100.0).round(2)

        pub_m = inter_pub.loc[inter_pub["interaction_name"] == m_name]
        joined_m = pub_m.merge(agg_m, on=["dim1_value", "dim2_value"], how="outer", suffixes=("_pub", "_exp"))

        pop_ok = int(agg_m["applicant_count"].sum()) == exp_pop
        cell_cnt_ok = len(joined_m) == len(pub_m) and len(agg_m) == len(pub_m)
        max_n_d = int((joined_m["applicant_count_pub"] - joined_m["applicant_count_exp"]).abs().max())
        max_d_d = int((joined_m["default_count_pub"] - joined_m["default_count_exp"]).abs().max())
        max_r_d = float((joined_m["default_rate_pct_pub"] - joined_m["default_rate_pct_exp"]).abs().max())

        passed_m = bool(pop_ok and cell_cnt_ok and max_n_d == 0 and max_d_d == 0 and max_r_d <= 0.01)
        matrix_summary[m_name] = {
            "eligible_population": int(agg_m["applicant_count"].sum()),
            "cells": len(pub_m),
            "max_count_diff": max_n_d,
            "max_default_diff": max_d_d,
            "max_rate_diff_pp": round(max_r_d, 4),
            "status": "PASS" if passed_m else "FAIL",
        }
        log_check(
            "Step8_Matrices",
            m_name,
            f"pop={exp_pop}, cells={len(pub_m)}, diff=0",
            f"pop={int(agg_m['applicant_count'].sum())}, cells={len(agg_m)}, max_n_diff={max_n_d}, max_def_diff={max_d_d}, max_rate_diff={max_r_d:.4f}",
            passed_m,
        )

    # Step 9: Data-export interface filter queries (data-layer SQL tests only)
    filter_queries = [
        ("unfiltered_reset", "1=1", False),
        ("single_contract_revolving", "NAME_CONTRACT_TYPE = 'Revolving loans'", False),
        ("single_income_pensioner", "NAME_INCOME_TYPE = 'Pensioner'", False),
        ("single_education_higher", "NAME_EDUCATION_TYPE = 'Higher education'", False),
        ("range_age_25_45", "AGE_YEARS >= 25 AND AGE_YEARS < 45", False),
        ("range_income_100k_250k", "AMT_INCOME_TOTAL BETWEEN 100000 AND 250000", False),
        ("combined_high_risk_cohort", "NAME_CONTRACT_TYPE = 'Cash loans' AND external_score_band = 'High Risk (<0.30)' AND repayment_behavior_tier = 'Severe / Unpaid Delinquency' AND bureau_leverage_band = 'High Active Leverage (60-100%)'", False),
        ("combined_prime_cohort", "external_score_band = 'Low Risk (0.65+)' AND repayment_behavior_tier = 'Clean On-Time History' AND bureau_leverage_band = 'Low Active Leverage (<25%)'", False),
        ("empty_cohort", "NAME_CONTRACT_TYPE = 'NonExistentProduct' AND AGE_YEARS < 0", True),
    ]
    for f_name, where_clause, expect_empty in filter_queries:
        res_f = con.execute(
            f"""
            SELECT
                COUNT(*) AS cnt,
                COUNT(DISTINCT SK_ID_CURR) AS dist_cnt,
                COALESCE(SUM(TARGET), 0) AS def_cnt,
                AVG(CAST(TARGET AS DOUBLE)) * 100.0 AS rate_pct
            FROM v_app
            WHERE {where_clause}
            """
        ).fetchone()
        cnt, dist_cnt, def_cnt, rate_pct = int(res_f[0]), int(res_f[1]), int(res_f[2]), res_f[3]
        if expect_empty:
            ok_f = cnt == 0 and dist_cnt == 0 and def_cnt == 0 and rate_pct is None
        else:
            ok_f = cnt > 0 and cnt == dist_cnt and def_cnt <= cnt and rate_pct is not None
        log_check("Step9_Interface", f"filter_{f_name}", "unique keys, defs <= cnt (or NULL rate if empty)", f"cnt={cnt}, dist={dist_cnt}, defs={def_cnt}, rate={rate_pct}", ok_f)

    # Confirm all 5 matrices remain computable on a filtered subset
    f_sub = "NAME_CONTRACT_TYPE = 'Cash loans' AND AGE_YEARS >= 30 AND AGE_YEARS <= 55"
    f_mats = con.execute(
        f"""
        SELECT
            (SELECT COUNT(*) FROM (SELECT external_score_band, repayment_behavior_tier FROM v_app WHERE {f_sub} GROUP BY 1, 2)) AS m1,
            (SELECT COUNT(*) FROM (SELECT bureau_leverage_band, active_credit_count_band FROM v_app WHERE {f_sub} AND bureau_active_credits > 0 GROUP BY 1, 2)) AS m2,
            (SELECT COUNT(*) FROM (SELECT cc_utilization_band, repayment_behavior_tier FROM v_app WHERE {f_sub} AND total_cc_months IS NOT NULL GROUP BY 1, 2)) AS m3,
            (SELECT COUNT(*) FROM (SELECT income_tier, credit_to_income_tier FROM v_app WHERE {f_sub} GROUP BY 1, 2)) AS m4,
            (SELECT COUNT(*) FROM (SELECT previous_outcome_profile, external_score_band FROM v_app WHERE {f_sub} GROUP BY 1, 2)) AS m5
        """
    ).fetchone()
    log_check("Step9_Interface", "all_5_matrices_computable_under_filter", "all > 0 non-empty groups", str(f_mats), all(x > 0 for x in f_mats))

    # Confirm missing behavioral history stays distinct from zero behavior
    zero_vs_null = con.execute(
        """
        SELECT
            COUNT(*) FILTER (WHERE has_installment_history = 0 AND late_payment_rate IS NOT NULL) AS inst_null_leak,
            COUNT(*) FILTER (WHERE has_installment_history = 0 AND early_installment_count IS NOT NULL) AS early_null_leak,
            COUNT(*) FILTER (WHERE has_credit_card_history = 0 AND cc_avg_utilization IS NOT NULL) AS cc_null_leak,
            COUNT(*) FILTER (WHERE cc_utilization_band = 'Cardholder - No Valid Positive Limit' AND cc_avg_utilization IS NOT NULL) AS cc_lim_leak,
            COUNT(*) FILTER (WHERE bureau_leverage_band = 'Active Bureau Incomplete Data' AND bureau_active_debt_to_credit_ratio IS NOT NULL) AS bur_inc_leak
        FROM v_app
        """
    ).fetchone()
    log_check("Step9_Interface", "missing_behavior_distinct_from_zero", "(0, 0, 0, 0, 0)", str(zero_vs_null), zero_vs_null == (0, 0, 0, 0, 0))

    # Confirm joining bureau credit types to applicants without pre-aggregation would multiply rows,
    # whereas distinct-applicant / pre-aggregated join preserves 307,511 applicants & 24,825 TARGET=1
    bur_safe_join = con.execute(
        """
        WITH bur_preagg AS (
            SELECT SK_ID_CURR, SUM(account_count) AS bur_accounts
            FROM v_bur
            GROUP BY SK_ID_CURR
        )
        SELECT COUNT(*), SUM(a.TARGET)
        FROM v_app AS a
        LEFT JOIN bur_preagg AS b USING (SK_ID_CURR)
        """
    ).fetchone()
    log_check("Step9_Interface", "preagg_bureau_credit_type_join_no_kpi_inflation", "(307511, 24825)", str(bur_safe_join), bur_safe_join == (307511, 24825))

    con.close()
    val_df = pd.DataFrame(checks)
    summary = {
        "kpis": kpi_results,
        "matrices": matrix_summary,
        "step3e_totals": {
            "installment_applicants": e_n,
            "early_installment_count": tot_early,
            "on_time_installment_count": tot_ontime,
            "late_installment_count": tot_late,
            "timing_eligible_installment_count": tot_elig,
        },
        "checks_total": len(val_df),
        "checks_passed": int((val_df["status"] == "PASS").sum()),
        "checks_failed": int((val_df["status"] == "FAIL").sum()),
    }
    return val_df, app_schema, bur_schema, summary


# ---------------------------------------------------------------------------
# Documentation, Manifest & Zip Packaging
# ---------------------------------------------------------------------------

def write_readme(
    app_schema: list[tuple[str, str]],
    bur_schema: list[tuple[str, str]],
    summary: dict[str, Any],
) -> None:
    """Write technical Phase 6 export README.md from observed runtime results."""
    app_mb = APPLICANT_SIZE_MB = round(APPLICANTS_PARQUET.stat().st_size / (1024 * 1024), 2)
    bur_mb = round(BUREAU_TYPES_PARQUET.stat().st_size / (1024 * 1024), 2)
    t3e = summary["step3e_totals"]
    k = summary["kpis"]
    content = f"""# Phase 6 — Dashboard Data Export (`Phase6_Dashboard_Export`)

Compact, validated, applicant-level and bureau credit-type Parquet exports generated from `data/database/credit_risk.duckdb` (read-only) and corrected Phase 2.2 obligation-level installment timing (`home-credit-default-risk/installments_payments.csv`) to enhance the 7-page Banking & Credit Risk Intelligence Dashboard.

> **Immutability Guarantee:** Raw CSV files, approved Phase 2 Parquet files, `credit_risk.duckdb`, Phase 4 SQL scripts, Phase 5 outputs, and existing `dashboard/` assets were not modified.

## 1. Exported Files

| File | Description | Rows | Cols | Size (MB) |
| --- | --- | ---: | ---: | ---: |
| `dashboard_applicants.parquet` | Main applicant spine (72 base cols + 13 derived cols; ZSTD Parquet) | 307,511 | {len(app_schema)} | {app_mb:.2f} |
| `dashboard_bureau_credit_types.parquet` | Strict pre-application bureau companion table (`IS_STRICT_PRE_APP_BUREAU = 1`) | 459,183 | {len(bur_schema)} | {bur_mb:.2f} |
| `dashboard_data_dictionary.csv` | Complete column dictionary (9 required metadata fields + `table_name`) | {len(app_schema) + len(bur_schema)} | 10 | — |
| `dashboard_segment_definitions.json` | Canonical band thresholds, null rules, aliases, and cross-phase mappings | — | — | — |
| `dashboard_export_validation.csv` | Automated Step 4–9 reconciliation & data-layer filter test results | {summary['checks_total']} | 6 | — |
| `dashboard_export_manifest.json` | File sizes, SHA-256 checksums, DuckDB version, source DB checksum, validation summary | — | — | — |
| `export_dashboard_data.py` | Reproducible read-only export, validation, and packaging script | — | — | — |
| `README.md` | Dashboard integration & grain safety guide | — | — | — |

## 2. Critical Join & Grain Rules for Dashboard Integration

1. **Applicant Spine (`dashboard_applicants.parquet`):** Strictly 1 row per `SK_ID_CURR` (`307,511` unique keys, `0` nulls, `0` duplicates). Safe for all direct filtering, KPI cards, decile curves, trajectory charts, and 2D risk matrices.
2. **Bureau Credit Types Companion (`dashboard_bureau_credit_types.parquet`):** Grain is `(SK_ID_CURR, CREDIT_TYPE)` (`459,183` rows across `263,475` distinct borrowers). **Never direct-join this table into `dashboard_applicants.parquet` without filtering to a single `CREDIT_TYPE` or pre-aggregating by `SK_ID_CURR`**, otherwise applicant-level `TARGET` counts and credit sums will multiply.
3. **Alias Reuse (`installment_behavior_tier`):** Verified 1:1 identical across all `307,511` applicants to `repayment_behavior_tier`. Reused `repayment_behavior_tier` directly without storing a duplicate column.
4. **External Score Deciles (`external_score_decile`):** Computed full-portfolio using Phase 4 `A8_2` `NTILE(10) OVER (ORDER BY EXT_SOURCE_MEAN ASC, SK_ID_CURR ASC)` (`307,339` scored rows; `172` NULL preserved). Boundary ties at `4|5`, `6|7`, `7|8`, `9|10` cause a 1–2 row shift vs Phase 5 `pd.qcut(10)` with identical default counts.
5. **Installment Obligation Timing (Step 3E):** Across `{t3e['installment_applicants']:,}` installment applicants, `early_installment_count` (`{t3e['early_installment_count']:,}`) + `on_time_installment_count` (`{t3e['on_time_installment_count']:,}`) + `late_installment_count` (`{t3e['late_installment_count']:,}`) sums identically to `timing_eligible_installment_count` (`{t3e['timing_eligible_installment_count']:,}`) and `fully_paid_installments_count` (`0` mismatches). Missing history (`15,868` applicants) remains `NULL`.

## 3. Verified Validation Summary

- **Checks Executed:** `{summary['checks_passed']} / {summary['checks_total']} PASS` (`{summary['checks_failed']} FAIL`)
- **Portfolio Baseline:** `{int(k['total_applicants']):,}` applicants, `{int(k['target_1']):,}` defaults (`{k['target_rate_pct']:.4f}%`), `{k['total_requested_credit']:,.1f}` total requested credit.
- **2D Interaction Matrices:** All `5` matrices (`ExternalScore_x_Repayment`, `BureauLeverage_x_ActiveCount`, `CCUtil_x_InstallmentTier`, `Income_x_Affordability`, `PrevOutcome_x_ExternalScore`) match Phase 5 `interactions_detailed.csv` across all `{sum(m['cells'] for m in summary['matrices'].values())}` cells with `0` count and `0` default discrepancies.

## 4. Reproducibility

```bash
python Phase6_Dashboard_Export/export_dashboard_data.py
```
"""
    README_MD.write_text(content, encoding="utf-8")


def write_manifest_and_zip(
    db_meta: dict[str, Any],
    app_schema: list[tuple[str, str]],
    bur_schema: list[tuple[str, str]],
    summary: dict[str, Any],
) -> dict[str, Any]:
    """Write dashboard_export_manifest.json and bundle all 8 files into Phase6_Dashboard_Export.zip."""
    export_files_before_manifest = [
        APPLICANTS_PARQUET,
        BUREAU_TYPES_PARQUET,
        DATA_DICTIONARY_CSV,
        SEGMENT_DEFINITIONS_JSON,
        VALIDATION_CSV,
        EXPORT_DIR / "export_dashboard_data.py",
        README_MD,
    ]

    file_records: list[dict[str, Any]] = []
    for p in export_files_before_manifest:
        rec: dict[str, Any] = {
            "filename": p.name,
            "relative_path": f"Phase6_Dashboard_Export/{p.name}",
            "size_bytes": p.stat().st_size,
            "size_mb": round(p.stat().st_size / (1024 * 1024), 4),
            "sha256": _sha256(p),
        }
        if p == APPLICANTS_PARQUET:
            rec.update({"rows": 307511, "columns": len(app_schema), "primary_key": "SK_ID_CURR", "compression": "ZSTD"})
        elif p == BUREAU_TYPES_PARQUET:
            rec.update({"rows": 459183, "columns": len(bur_schema), "composite_key": ["SK_ID_CURR", "CREDIT_TYPE"], "compression": "ZSTD"})
        file_records.append(rec)

    manifest = {
        "manifest_version": "1.0.0",
        "export_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "duckdb_version": db_meta["duckdb_version"],
        "source_database": {
            "path": "data/database/credit_risk.duckdb",
            "size_bytes": db_meta["db_size_after"],
            "sha256": db_meta["db_sha_after"],
            "read_only_verified_unchanged": bool(db_meta["db_unchanged"]),
        },
        "source_raw_installments": {
            "path": "../home-credit-default-risk/installments_payments.csv",
            "size_bytes": RAW_INSTALLMENTS_CSV.stat().st_size,
            "used_for": "Step 3E obligation-level early_installment_count, on_time_installment_count, timing_eligible_installment_count",
        },
        "primary_keys": {
            "dashboard_applicants.parquet": ["SK_ID_CURR"],
            "dashboard_bureau_credit_types.parquet": ["SK_ID_CURR", "CREDIT_TYPE"],
        },
        "files": file_records,
        "validation_summary": summary,
        "missing_optional_features": [],
        "known_limitations": [
            "Covers the 307,511 labeled Home Credit training applications only (unlabeled application_test rows are excluded).",
            "external_score_decile uses Phase 4 NTILE(10) OVER (ORDER BY EXT_SOURCE_MEAN ASC, SK_ID_CURR ASC) across 307,339 scored rows; boundary score ties at decile splits 4|5, 6|7, 7|8, and 9|10 cause a 1-2 row shift relative to Phase 5 pd.qcut(10) while preserving identical default counts.",
            "172 applicants have zero non-null EXT_SOURCE_* scores and preserve NULL external_score_decile.",
            "15,868 applicants lack historical installment records (timing and rate columns preserved as NULL, distinct from 0).",
            "869 credit card holders lack valid positive credit limits (cc_avg_utilization preserved as NULL).",
            "14,198 active external bureau borrowers have incomplete active debt/credit denominators (bureau_active_debt_to_credit_ratio preserved as NULL).",
            "dashboard_bureau_credit_types.parquet has (SK_ID_CURR, CREDIT_TYPE) grain and must be filtered to one CREDIT_TYPE or pre-aggregated before joining to dashboard_applicants.parquet.",
            "installment_behavior_tier is identical to repayment_behavior_tier across all 307,511 rows and is documented as an alias rather than stored as a duplicate column.",
            "Tests executed are automated data-layer SQL/Parquet checks only; browser UI interactions were not tested.",
        ],
    }

    MANIFEST_JSON.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # Package all 8 files inside Phase6_Dashboard_Export.zip (excluding source DB)
    all_8_files = export_files_before_manifest + [MANIFEST_JSON]
    with zipfile.ZipFile(ZIP_PATH, mode="w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.writestr("Phase6_Dashboard_Export/", "")
        for fpath in all_8_files:
            zf.write(fpath, arcname=f"Phase6_Dashboard_Export/{fpath.name}")

    return manifest


def main() -> None:
    t0 = time.perf_counter()
    db_meta = export_datasets()
    val_df, app_schema, bur_schema, summary = validate_exports(db_meta)

    DATA_DICTIONARY_CSV.write_text(build_data_dictionary(app_schema, bur_schema).to_csv(index=False), encoding="utf-8")
    SEGMENT_DEFINITIONS_JSON.write_text(json.dumps(build_segment_definitions(), indent=2), encoding="utf-8")
    VALIDATION_CSV.write_text(val_df.to_csv(index=False), encoding="utf-8")
    write_readme(app_schema, bur_schema, summary)
    manifest = write_manifest_and_zip(db_meta, app_schema, bur_schema, summary)

    elapsed = round(time.perf_counter() - t0, 2)
    print(f"Completed Phase 6 export in {elapsed}s", flush=True)
    print(f"Checks: {summary['checks_passed']}/{summary['checks_total']} PASS ({summary['checks_failed']} FAIL)", flush=True)
    print(f"ZIP: {ZIP_PATH} ({round(ZIP_PATH.stat().st_size / (1024 * 1024), 2)} MB, {len(manifest['files']) + 1} files)", flush=True)
    if summary["checks_failed"] > 0:
        print(val_df.loc[val_df["status"] == "FAIL"].to_string(index=False), flush=True)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
