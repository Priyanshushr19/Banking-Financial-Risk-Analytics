"""
Phase 2 Configuration & Documented Cleaning Rules
=================================================
Centralized path definitions, cleaning rules, sentinel values, and data-leakage
classifications for the Banking & Financial Risk Analytics project.

Raw CSVs in `home-credit-default-risk/` are strictly READ-ONLY.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
WORKSPACE_ROOT = PROJECT_ROOT.parent
RAW_DATA_DIR = WORKSPACE_ROOT / "home-credit-default-risk"
PROCESSED_DATA_DIR = PROJECT_ROOT / "data" / "processed"
CLEANING_REPORTS_DIR = PROJECT_ROOT / "reports" / "cleaning"
AUDIT_REPORTS_DIR = PROJECT_ROOT / "reports" / "audit"

RAW_FILES = {
    "application_train": RAW_DATA_DIR / "application_train.csv",
    "bureau": RAW_DATA_DIR / "bureau.csv",
    "bureau_balance": RAW_DATA_DIR / "bureau_balance.csv",
    "previous_application": RAW_DATA_DIR / "previous_application.csv",
    "installments_payments": RAW_DATA_DIR / "installments_payments.csv",
    "POS_CASH_balance": RAW_DATA_DIR / "POS_CASH_balance.csv",
    "credit_card_balance": RAW_DATA_DIR / "credit_card_balance.csv",
    "columns_description": RAW_DATA_DIR / "HomeCredit_columns_description.csv",
}

PROCESSED_FILES = {
    "application_clean": PROCESSED_DATA_DIR / "application_clean.parquet",
    "bureau_clean": PROCESSED_DATA_DIR / "bureau_clean.parquet",
    "previous_application_clean": PROCESSED_DATA_DIR / "previous_application_clean.parquet",
    "installment_features": PROCESSED_DATA_DIR / "installment_features.parquet",
    "pos_cash_features": PROCESSED_DATA_DIR / "pos_cash_features.parquet",
    "credit_card_features": PROCESSED_DATA_DIR / "credit_card_features.parquet",
    "bureau_features": PROCESSED_DATA_DIR / "bureau_features.parquet",
}

DAYS_SENTINEL = 365243
CATEGORICAL_PLACEHOLDERS = ("XNA", "XAP")
NEAR_CONSTANT_THRESHOLD = 0.99
HIGH_MISSING_THRESHOLD = 0.50
EXTREME_BUREAU_DATE_ABS_LIMIT = 36500

PREV_APP_DAYS_SENTINEL_COLS = (
    "DAYS_FIRST_DRAWING",
    "DAYS_FIRST_DUE",
    "DAYS_LAST_DUE_1ST_VERSION",
    "DAYS_LAST_DUE",
    "DAYS_TERMINATION",
)

PREV_APP_PLACEHOLDER_COLS = (
    "NAME_CONTRACT_TYPE",
    "NAME_CASH_LOAN_PURPOSE",
    "NAME_PAYMENT_TYPE",
    "CODE_REJECT_REASON",
    "NAME_CLIENT_TYPE",
    "NAME_GOODS_CATEGORY",
    "NAME_PORTFOLIO",
    "NAME_PRODUCT_TYPE",
    "NAME_SELLER_INDUSTRY",
    "NAME_YIELD_GROUP",
)

# Near-constant columns identified in application_train.csv (dominant share >= 99%)
# Retained (not dropped) per Phase 2 policy; logged for feature selection transparency.
APPLICATION_NEAR_CONSTANT_COLS = (
    "FLAG_MOBIL",
    "FLAG_CONT_MOBILE",
    "FLAG_DOCUMENT_2",
    "FLAG_DOCUMENT_4",
    "FLAG_DOCUMENT_7",
    "FLAG_DOCUMENT_9",
    "FLAG_DOCUMENT_10",
    "FLAG_DOCUMENT_11",
    "FLAG_DOCUMENT_12",
    "FLAG_DOCUMENT_13",
    "FLAG_DOCUMENT_14",
    "FLAG_DOCUMENT_15",
    "FLAG_DOCUMENT_16",
    "FLAG_DOCUMENT_17",
    "FLAG_DOCUMENT_18",
    "FLAG_DOCUMENT_19",
    "FLAG_DOCUMENT_20",
    "FLAG_DOCUMENT_21",
)


@dataclass(frozen=True)
class LeakageRule:
    """Documents feature temporal availability to prevent target/future leakage."""

    table_name: str
    feature_group: str
    leakage_category: str
    usable_at_application_time: bool
    notes: str


LEAKAGE_GOVERNANCE_RULES = (
    LeakageRule(
        table_name="application_clean.parquet",
        feature_group="TARGET",
        leakage_category="Outcome Variable (Post-Origination)",
        usable_at_application_time=False,
        notes="Post-origination repayment difficulty label; strictly target-only, never an input feature.",
    ),
    LeakageRule(
        table_name="application_clean.parquet",
        feature_group="Demographics, Income, Employment, Loan Terms, EXT_SOURCE_*, Housing, Enquiries, Derived Ratios",
        leakage_category="Group A: Application-Time Borrower Features",
        usable_at_application_time=True,
        notes="Observed at or before loan application submission (t=0). Safe for both descriptive analytics and application-time scoring.",
    ),
    LeakageRule(
        table_name="bureau_clean.parquet / bureau_features.parquet",
        feature_group="External Credit Bureau Accounts & Historical Bureau Status",
        leakage_category="Group B: Historical Credit Behavior (Pre-Application)",
        usable_at_application_time=True,
        notes=(
            "External credit history recorded strictly prior to current application. "
            "bureau_clean flags 17 post-application updates (DAYS_CREDIT_UPDATE > 0) and 487 time-zero records; "
            "bureau_features strictly excludes DAYS_* >= 0 and bureau_balance MONTHS_BALANCE >= 0."
        ),
    ),
    LeakageRule(
        table_name="previous_application_clean.parquet",
        feature_group="Prior Home Credit Loan Applications",
        leakage_category="Group B: Historical Credit Behavior (Pre-Application)",
        usable_at_application_time=True,
        notes="Historical Home Credit applications decided prior to current application (DAYS_DECISION < 0). Safe for descriptive and application-time use.",
    ),
    LeakageRule(
        table_name="installment_features.parquet",
        feature_group="Historical Installment Payment Behavior",
        leakage_category="Group B: Historical Credit Behavior (Pre-Application)",
        usable_at_application_time=True,
        notes="Aggregated repayments on prior SK_ID_PREV loans before current application. Reflects past borrower discipline, NOT current loan future repayment.",
    ),
    LeakageRule(
        table_name="pos_cash_features.parquet",
        feature_group="Historical POS & Cash Loan Monthly Snapshots",
        leakage_category="Group B: Historical Credit Behavior (Pre-Application)",
        usable_at_application_time=True,
        notes="Historical monthly DPD and contract status (MONTHS_BALANCE <= -1) on prior Home Credit loans.",
    ),
    LeakageRule(
        table_name="credit_card_features.parquet",
        feature_group="Historical Credit Card Utilization & Delinquency",
        leakage_category="Group B: Historical Credit Behavior (Pre-Application)",
        usable_at_application_time=True,
        notes="Historical monthly card balances, limits, drawings, and DPD on prior Home Credit cards (28.26% applicant coverage).",
    ),
)
