"""
Pull Census LODES8 WAC job counts (2015-2019) for NY, IL and PA, map blocks
to ZCTAs with the LODES crosswalk, and build Data/clean/labor_features.csv.

Run:
    python3 "Sam/Employment/pull_lodes.py"

Outputs
  Data/raw/lodes/                      cached .csv.gz downloads (~60 MB)
  Data/raw/lodes_wac_zcta_year.csv     jobs by ZCTA x year x sector (all ZCTAs in NY/IL/PA)
  Data/clean/labor_features.csv        one row per target ZIP:
      total_jobs   mean annual jobs 2015-2019 (C000)
      jobs_2019    jobs in 2019
      hhi          sum of squared NAICS-sector shares (CNS01-CNS20), 2015-19 pooled;
                   1/20 = perfectly diverse, 1 = one sector
      job_cv       coefficient of variation of annual jobs 2015-2019 (std / mean)

Needs: pandas. No API key (LODES is a public file download).
"""
import sys
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import RAW, CLEAN, load_targets  # noqa: E402

STATES = ["ny", "il", "pa"]
YEARS = range(2015, 2020)
BASE = "https://lehd.ces.census.gov/data/lodes/LODES8"
SECTORS = [f"CNS{i:02d}" for i in range(1, 21)]
CACHE = RAW / "lodes"
CACHE.mkdir(parents=True, exist_ok=True)


def fetch(url):
    dest = CACHE / url.rsplit("/", 1)[1]
    if not dest.exists():
        print(f"  downloading {dest.name}")
        urllib.request.urlretrieve(url, dest)
    return dest


def block_to_zcta(st):
    xw = pd.read_csv(fetch(f"{BASE}/{st}/{st}_xwalk.csv.gz"),
                     usecols=["tabblk2020", "zcta"], dtype=str)
    xw = xw.rename(columns={"tabblk2020": "w_geocode"})
    xw = xw[xw["zcta"].str.fullmatch(r"\d{1,5}", na=False)]   # drop blocks with no ZCTA (9999999)
    xw["zcta"] = xw["zcta"].str.zfill(5)
    return xw


def wac(st, yr):
    df = pd.read_csv(fetch(f"{BASE}/{st}/wac/{st}_wac_S000_JT00_{yr}.csv.gz"),
                     usecols=["w_geocode", "C000"] + SECTORS, dtype={"w_geocode": str})
    df["year"] = yr
    return df


def main():
    frames = []
    for st in STATES:
        print(f"{st.upper()}:")
        xw = block_to_zcta(st)
        for yr in YEARS:
            w = wac(st, yr).merge(xw, on="w_geocode", how="left")
            lost = w["zcta"].isna().mean()
            if lost > 0.01:
                print(f"    note: {lost:.1%} of {st} {yr} blocks have no ZCTA")
            frames.append(w.dropna(subset=["zcta"])
                           .groupby(["zcta", "year"], as_index=False)[["C000"] + SECTORS].sum())
    long = (pd.concat(frames)
              .groupby(["zcta", "year"], as_index=False).sum()   # ZCTAs spanning a state line
              .rename(columns={"zcta": "zip"}))
    long.to_csv(RAW / "lodes_wac_zcta_year.csv", index=False)
    print(f"Saved {len(long):,} ZCTA-year rows -> Data/raw/lodes_wac_zcta_year.csv")

    # every ZIP should have all 5 years; a missing year means 0 jobs that year
    idx = pd.MultiIndex.from_product([long["zip"].unique(), list(YEARS)], names=["zip", "year"])
    full = long.set_index(["zip", "year"]).reindex(idx, fill_value=0).reset_index()

    g = full.groupby("zip")
    jobs = g["C000"]
    sector_tot = g[SECTORS].sum()
    shares = sector_tot.div(sector_tot.sum(axis=1), axis=0)
    feats = pd.DataFrame({
        "total_jobs": jobs.mean(),
        "jobs_2019": full[full["year"] == 2019].set_index("zip")["C000"],
        "hhi": (shares ** 2).sum(axis=1),
        "job_cv": jobs.std(ddof=1) / jobs.mean(),
    }).replace([np.inf, -np.inf], np.nan).reset_index()

    targets = load_targets(required=False)
    if targets is not None:
        feats = targets.merge(feats, on="zip", how="left")
        missing = feats["total_jobs"].isna().sum()
        print(f"{missing} target ZIPs have no LODES jobs (left blank): "
              f"{feats.loc[feats['total_jobs'].isna(), 'zip'].tolist()[:20]}")
    else:
        print("No target_zips.txt yet -> labor_features.csv keeps every ZCTA in NY/IL/PA")

    feats.to_csv(CLEAN / "labor_features.csv", index=False)
    print(f"Saved {len(feats):,} rows -> Data/clean/labor_features.csv")
    print(feats.describe().round(3).to_string())


if __name__ == "__main__":
    main()
