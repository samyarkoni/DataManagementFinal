"""
Shared helpers for Samuel's scripts: project paths, the target ZIP list,
and locating teammates' CSVs wherever they were dropped in the project.
"""
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]           # Final Project/
DATA = ROOT / "Data"
RAW = DATA / "raw"
CLEAN = DATA / "clean"
for d in (RAW, CLEAN):
    d.mkdir(parents=True, exist_ok=True)


def zpad(s):
    """Any ZIP-like value -> 5-char zero-padded string (e.g. 7030.0 -> '07030')."""
    s = pd.Series(s).astype(str).str.strip().str.replace(r"\.0$", "", regex=True)
    s = s.str.extract(r"(\d{1,5})$")[0]
    return s.str.zfill(5)


def metro_from_zip(z):
    """Fallback metro label from the ZIP prefix, if the target list has no metro column."""
    p3 = z[:3]
    if p3 in {"100", "101", "102", "103", "104", "110", "111", "112", "113", "114", "116"}:
        return "NYC"
    if p3 == "606":
        return "Chicago"
    if p3 == "191":
        return "Philadelphia"
    return None


def find_file(*names):
    """Find a teammate's file anywhere in the project (Data/clean first)."""
    for n in names:
        for base in (CLEAN, DATA, RAW):
            if (base / n).exists():
                return base / n
    for n in names:
        hits = [p for p in ROOT.rglob(n) if ".git" not in p.parts]
        if hits:
            return sorted(hits, key=lambda p: len(p.parts))[0]
    return None


def load_targets(required=True):
    """
    Read target_zips.txt (or .csv). Accepts:
      - one ZIP per line
      - 'zip<sep>metro' per line, with or without a header (comma, tab or space)
    Returns DataFrame[zip, metro] or None.
    """
    path = find_file("target_zips.txt", "target_zips.csv")
    if path is None:
        if required:
            raise SystemExit("target_zips.txt not found anywhere in the project. "
                             "Put Kanishk's file in Data/ and rerun.")
        return None
    rows = []
    for line in path.read_text().splitlines():
        parts = [p for p in re.split(r"[,\t ]+", line.strip()) if p]
        if not parts or not re.search(r"\d", parts[0]):
            continue                                   # blank line or header
        metro = " ".join(parts[1:]) if len(parts) > 1 else None
        rows.append((parts[0], metro))
    df = pd.DataFrame(rows, columns=["zip", "metro"])
    df["zip"] = zpad(df["zip"])
    df["metro"] = df["metro"].fillna(df["zip"].map(metro_from_zip))
    df = df.drop_duplicates("zip")
    print(f"Target list: {len(df)} ZIPs from {path.relative_to(ROOT)} "
          f"({df['metro'].value_counts(dropna=False).to_dict()})")
    return df


def read_zip_csv(path):
    """Read a CSV keeping zip as a zero-padded string."""
    df = pd.read_csv(path, dtype={"zip": str, "ZIP": str, "zcta": str})
    df.columns = [c.strip() for c in df.columns]
    for alt in ("ZIP", "zcta", "ZCTA", "zipcode", "RegionName"):
        if "zip" not in df.columns and alt in df.columns:
            df = df.rename(columns={alt: "zip"})
    df["zip"] = zpad(df["zip"])
    return df
