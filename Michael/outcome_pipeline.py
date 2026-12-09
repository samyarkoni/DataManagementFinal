#!/usr/bin/env python3
"""Builds the housing outcome table (outcome.csv) for each ZIP code.

What it does, in plain terms:
1. Reads Zillow's monthly home values for each ZIP and the CPI (inflation) series.
2. Cleans the ZIP codes and fills small gaps in the price history.
3. Converts prices to today's dollars, so a ZIP only looks "resilient" if its
   value held up after inflation, not just in dollars.
4. For each ZIP, measures how its real value behaved from 2020-01 to 2026-10
   (the window set by --shock-start and --shock-end):
   - resilience: 1 minus its worst peak-to-trough drop. Closer to 1 means the ZIP
     held its value better; lower means it fell harder.
   - real_chg_2022_23: how much real value changed from June 2022 to June 2023.
   - pre_vol and pre_growth: how bumpy and how fast-growing prices were in 2017-19,
     before the shock.
5. Also writes zhvi_long.csv, the monthly real price for every ZIP.

Run it with the commands in Michael/README.txt.
"""
import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd


def clean_zip(value):
    if pd.isna(value):
        return None
    s = str(value).strip()
    s = re.sub(r"\.0+$", "", s)
    s = re.sub(r"[-\s]\d{4}$", "", s)
    s = re.sub(r"\D", "", s)
    return s.zfill(5) if s else None


def clean_name(value):
    if pd.isna(value):
        return None
    s = re.sub(r"\s+", " ", str(value))
    return re.sub(r"^[\s\"'.,;]+|[\s\"'.,;]+$", "", s)


def fill_series(s, max_ffill):
    """Interpolate interior gaps; forward-fill at most max_ffill trailing months.
    Returns (series, n_interp, n_ffill, n_trailing_unfilled)."""
    first, last = s.first_valid_index(), s.last_valid_index()
    if first is None:
        return s, 0, 0, len(s)
    out = s.copy()
    inner = s.loc[first:last]
    n_interp = int(inner.isna().sum())
    out.loc[first:last] = inner.interpolate(method="linear")
    trailing = len(s.loc[last:]) - 1
    n_ffill = min(trailing, max_ffill)
    out = out.ffill(limit=max_ffill)
    return out, n_interp, n_ffill, trailing - n_ffill


def resilience_stats(real, start, end):
    w = real.loc[start:end].dropna()
    if len(w) < 2:
        return np.nan, np.nan, np.nan
    run_max = w.cummax()
    dd = w / run_max - 1
    trough_date = dd.idxmin()
    mdd = dd.min()
    peak_val = run_max.loc[trough_date]
    after = real.loc[trough_date:].dropna()
    rec = after[after >= peak_val]
    rec_months = (len(real.loc[trough_date:rec.index[0]]) - 1) if len(rec) else np.nan
    return mdd, 1 + mdd, rec_months


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("zillow"); ap.add_argument("cpi"); ap.add_argument("out")
    ap.add_argument("zips", nargs="*")
    ap.add_argument("--shock-start", default="2020-01")
    ap.add_argument("--shock-end", default="2026-10")
    ap.add_argument("--max-ffill", type=int, default=3)
    ap.add_argument("--zips-file", help="text file with one ZIP per line (read as text)")
    a = ap.parse_args()

    z = pd.read_csv(a.zillow, dtype={"RegionName": str})
    date_cols = [c for c in z.columns if re.fullmatch(r"\d{4}-\d{2}-\d{2}", c)]
    id_cols = [c for c in z.columns if c not in date_cols]
    z["zip"] = z["RegionName"].map(clean_zip)
    for col in ("City", "Metro", "CountyName"):
        if col in z.columns:
            z[col] = z[col].map(clean_name)
    targets = list(a.zips)
    if a.zips_file:
        with open(a.zips_file) as f:
            targets += [ln.strip() for ln in f if ln.strip()]
    if targets:
        wanted = {clean_zip(t) for t in targets}
        missing = wanted - set(z["zip"])
        if missing:
            print(f"WARNING: ZIPs not found in file: {sorted(missing)}")
        z = z[z["zip"].isin(wanted)]

    long = z.melt(id_vars=[c for c in id_cols + ["zip"] if c in z.columns],
                  value_vars=date_cols, var_name="date", value_name="zhvi")
    long["month"] = pd.to_datetime(long["date"]).dt.to_period("M")

    # CPI: fill, report
    cpi = pd.read_csv(a.cpi, parse_dates=["observation_date"])
    cpi["month"] = cpi["observation_date"].dt.to_period("M")
    cpi = cpi.set_index("month")["CPIAUCSL"].sort_index()
    cpi_gaps = int(cpi.isna().sum())
    cpi = cpi.interpolate(method="linear").ffill()
    base = cpi.index.max()

    rows, tot_i, tot_f, tot_lead, tot_trail = [], 0, 0, 0, 0
    long_rows = []
    for zp, g in long.groupby("zip"):
        s = g.set_index("month")["zhvi"].sort_index()
        n_lead = int(s.loc[:s.first_valid_index()].iloc[:-1].isna().sum()) if s.first_valid_index() is not None else len(s)
        s, ni, nf, nt = fill_series(s, a.max_ffill)
        tot_i += ni; tot_f += nf; tot_lead += n_lead; tot_trail += nt
        real = s * cpi.loc[base] / cpi.reindex(s.index)
        long_rows.append(pd.DataFrame({"zip": zp, "month": real.index.astype(str), "real_zhvi": real.values}))
        pre = real.loc["2016-12":"2019-12"]
        chg = pre.pct_change().loc["2017-01":"2019-12"]
        pre_vol = chg.std() if chg.notna().sum() == 36 else np.nan
        pre_growth = (pre.loc["2019-12"] / pre.loc["2016-12"] - 1) if len(pre.dropna()) == 37 else np.nan
        mdd, res, rec = resilience_stats(real, a.shock_start, a.shock_end)
        try:
            chg_2223 = real.loc["2023-06"] / real.loc["2022-06"] - 1
        except KeyError:
            chg_2223 = np.nan
        if nt > 0:
            pre_vol = pre_growth = mdd = res = rec = chg_2223 = np.nan
        meta = g.iloc[0]
        rows.append({
            "zip": zp, "city": meta.get("City"), "state": meta.get("State"),
            "metro": meta.get("Metro"), "county": meta.get("CountyName"),
            "pre_vol": pre_vol, "pre_growth": pre_growth,
            "real_chg_2022_23": chg_2223, "max_drawdown": mdd, "resilience": res, "recovery_months": rec,
            "real_zhvi_latest": real.iloc[-1],
            "stale": bool(nt > 0),
            "n_interpolated": ni, "n_ffilled": nf, "n_trailing_unfilled": nt, "n_leading_missing": n_lead,
        })

    out = pd.DataFrame(rows).sort_values("zip")
    out.to_csv(a.out, index=False)
    pd.concat(long_rows).to_csv(Path(a.out).with_name("zhvi_long.csv"), index=False)
    print(f"CPI gaps interpolated: {cpi_gaps}")
    print(f"ZHVI gaps interpolated: {tot_i}; forward-filled (max {a.max_ffill}): {tot_f}; "
          f"trailing left unfilled: {tot_trail}; leading missing left unfilled: {tot_lead}")
    print(f"Real dollars in {base} dollars; shock window {a.shock_start}..{a.shock_end}")
    print(f"Wrote {len(out)} ZIPs -> {a.out}")


if __name__ == "__main__":
    main()
