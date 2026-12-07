"""Shared helpers for the analysis scripts in Kanishk/ziphousing/src.

Finds the merged table wherever it lives (Kanishk/ziphousing/data/clean or the
team's Data/clean), adds Michael's outcome columns if Samuel's table does not
have them yet, and defines the feature sets used by every script.
"""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]      # .../Kanishk/ziphousing
REPO = ROOT.parent.parent                       # team repo root (has Data/, Michael/, Sam/)
OUT = ROOT / "outputs"
OUT.mkdir(exist_ok=True)

TABLE_CANDIDATES = [
    ROOT / "data/clean/modeling_table_all.csv",
    REPO / "Data/clean/modeling_table_all.csv",
    ROOT / "data/clean/modeling_table.csv",
    REPO / "Data/clean/modeling_table.csv",
]
OUTCOME_CANDIDATES = [
    ROOT / "data/clean/outcome.csv",
    REPO / "Data/clean/outcome.csv",
    REPO / "Michael/outcome.csv",
]

OUTCOMES = ["resilience", "real_chg_2022_23"]
ZONING = ["comm_res_ratio", "mixed_use_share", "ind_share"]
JOBS = ["hhi", "job_cv", "total_jobs"]
DEMOG = ["median_income", "renter_share", "pop_density"]
PRICE = ["pre_vol", "pre_growth"]                 # price history (pre-2020)
FEATURE_SETS = {
    "all": ZONING + JOBS + DEMOG + PRICE,
    "fundamentals": ZONING + JOBS + DEMOG,        # no price history
    "zoning_jobs": ZONING + JOBS,                 # the proposal's core hypothesis
}
LOG1P = ["total_jobs", "median_income", "pop_density", "comm_res_ratio"]   # skewed variables


def first_existing(paths):
    for p in paths:
        if p.exists():
            return p
    return None


def load_table():
    """Merged ZIP table with outcomes; ZIP kept as zero-padded text."""
    tpath = first_existing(TABLE_CANDIDATES)
    if tpath is None:
        raise SystemExit("Could not find modeling_table(_all).csv. Looked in:\n  "
                         + "\n  ".join(map(str, TABLE_CANDIDATES)))
    df = pd.read_csv(tpath, dtype={"zip": str})
    need = OUTCOMES + PRICE
    if any(c not in df.columns for c in need):
        opath = first_existing(OUTCOME_CANDIDATES)
        if opath is None:
            raise SystemExit("Table has no outcome columns and outcome.csv was not found.")
        o = pd.read_csv(opath, dtype={"zip": str})
        keep = ["zip"] + [c for c in need + ["max_drawdown"] if c in o.columns]
        df = df.drop(columns=[c for c in keep if c != "zip" and c in df.columns])
        df = df.merge(o[keep], on="zip", how="left")
        print(f"[paths] outcomes merged in from {opath}")
    print(f"[paths] table: {tpath} ({len(df)} ZIPs)")
    return df


def complete(df, target, features):
    """Rows with the target and every feature present."""
    d = df.dropna(subset=[target] + features).reset_index(drop=True)
    return d


def transform(df, features):
    """log1p the skewed columns so ratios and counts behave."""
    X = df[features].astype(float).copy()
    for c in LOG1P:
        if c in X:
            X[c] = np.log1p(X[c].clip(lower=0))
    return X


def within_metro(df, cols):
    """Subtract each metro's mean from the given columns."""
    out = df.copy()
    out[cols] = out[cols] - out.groupby("metro")[cols].transform("mean")
    return out
