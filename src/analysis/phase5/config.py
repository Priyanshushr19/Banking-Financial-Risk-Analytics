"""
Phase 5 Shared Configuration & Statistical Utilities
==================================================
Read-only access to credit_risk.duckdb and approved Phase 2 Parquets.
Provides Wilson 95% proportion confidence intervals and BH-FDR helpers.
"""

from __future__ import annotations

from pathlib import Path
from typing import Tuple

import duckdb
import numpy as np
import pandas as pd
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.proportion import proportion_confint

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DB_PATH = PROJECT_ROOT / "data" / "database" / "credit_risk.duckdb"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
PHASE4_RESULTS_DIR = PROJECT_ROOT / "reports" / "analysis" / "results"
PHASE5_DIR = PROJECT_ROOT / "reports" / "analysis" / "phase5"
PHASE5_RESULTS_DIR = PHASE5_DIR / "results"
PHASE5_CHARTS_DIR = PHASE5_DIR / "charts"
PHASE5_STATS_REPORT = PROJECT_ROOT / "reports" / "analysis" / "phase5_statistical_analysis.md"
PHASE5_EXEC_SUMMARY = PROJECT_ROOT / "reports" / "analysis" / "phase5_execution_summary.md"

ALPHA = 0.05


def get_duckdb_con() -> duckdb.DuckDBPyConnection:
    """Open a read-only connection to credit_risk.duckdb."""
    if not DB_PATH.exists():
        raise FileNotFoundError(f"DuckDB database not found: {DB_PATH}")
    con = duckdb.connect(database=str(DB_PATH), read_only=True)
    con.execute("SET memory_limit='2GB'; SET threads=4;")
    return con


def wilson_ci_pct(successes: int | float, total: int | float, alpha: float = ALPHA) -> Tuple[float, float]:
    """Return 95% Wilson score confidence interval (lower_pct, upper_pct)."""
    if total <= 0:
        return (np.nan, np.nan)
    low, high = proportion_confint(count=int(successes), nobs=int(total), alpha=alpha, method="wilson")
    return (round(float(low) * 100.0, 4), round(float(high) * 100.0, 4))


def apply_bh_fdr(p_values: list[float] | np.ndarray, alpha: float = ALPHA) -> Tuple[np.ndarray, np.ndarray]:
    """Apply Benjamini-Hochberg false discovery rate correction."""
    rejected, adj_p, _, _ = multipletests(p_values, alpha=alpha, method="fdr_bh")
    return rejected, adj_p
