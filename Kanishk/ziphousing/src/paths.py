"""Shared helpers for the analysis scripts in Kanishk/ziphousing/src.

The modeling table is read from the team's SQLite database (Data/project.db,
view `modeling_table`), so every model and plot is driven by the database.
If the database file is missing, it falls back to the CSV export of the same
view (Data/clean/modeling_table_all.csv). It also defines the feature sets used
by every script.
"""
import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]      # .../Kanishk/ziphousing
REPO = ROOT.parent.parent                       # team repo root (has Data/, Michael/, Sam/)
OUT = ROOT / "outputs"
OUT.mkdir(exist_ok=True)

DB_PATH = REPO / "Data/project.db"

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


def query_db(sql, params=()):
    """Run a SQL query against Data/project.db and return a DataFrame."""
    if not DB_PATH.exists():
        raise FileNotFoundError(f"{DB_PATH} not found. Build it with: python Sam/Database/build_db.py")
    con = sqlite3.connect(DB_PATH)
    try:
        return pd.read_sql(sql, con, params=params)
    finally:
        con.close()


def load_table():
    """Merged ZIP table with outcomes; ZIP kept as zero-padded text.

    Primary source: the `modeling_table` view in Data/project.db (one row per
    target ZIP, joined across zip_dim, outcomes, zoning, labor, demographics).
    """
    if DB_PATH.exists():
        df = query_db("SELECT * FROM modeling_table")
        df["zip"] = df["zip"].astype(str).str.zfill(5)
        print(f"[paths] table: SQLite view modeling_table in {DB_PATH} ({len(df)} ZIPs)")
        return df
    print("[paths] Data/project.db not found, falling back to the CSV export")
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
