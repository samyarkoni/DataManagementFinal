"""
Pull ACS 2019 5-year demographics for every ZCTA in the US, plus land area
from the 2019 Census Gazetteer, and build Data/clean/demographics.csv.

Run from anywhere:
    python3 "Sam/Demographics/pull_acs.py"

Needs: pandas. Reads CENSUS_API_KEY from the project's .env file.
If Data/target_zips.csv exists (columns: zip, metro), the clean output is
filtered to those ZIPs and gets a metro column.
"""
import io
import json
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]          # Final Project/
RAW = ROOT / "Data" / "raw"
CLEAN = ROOT / "Data" / "clean"
RAW.mkdir(parents=True, exist_ok=True)
CLEAN.mkdir(parents=True, exist_ok=True)


def load_key():
    for line in (ROOT / ".env").read_text().splitlines():
        if line.startswith("CENSUS_API_KEY="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("CENSUS_API_KEY not found in .env")


VARS = {
    "B01003_001E": "population",
    "B19013_001E": "median_income",
    "B25003_001E": "occupied_units",
    "B25003_003E": "renter_units",
}


def pull_acs(key):
    params = {
        "get": "NAME," + ",".join(VARS),
        "for": "zip code tabulation area:*",
        "key": key,
    }
    url = "https://api.census.gov/data/2019/acs/acs5?" + urllib.parse.urlencode(params)
    print("Requesting ACS 2019 5-year for all ZCTAs...")
    with urllib.request.urlopen(url, timeout=120) as r:
        body = r.read().decode()
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        raise SystemExit("Census API did not return JSON:\n" + body[:500])
    df = pd.DataFrame(data[1:], columns=data[0])
    df.to_csv(RAW / "acs2019_zcta_raw.csv", index=False)
    print(f"  saved {len(df):,} rows -> Data/raw/acs2019_zcta_raw.csv")
    return df


def pull_gazetteer():
    url = ("https://www2.census.gov/geo/docs/maps-data/data/gazetteer/"
           "2019_Gazetteer/2019_Gaz_zcta_national.zip")
    print("Downloading 2019 ZCTA Gazetteer (land area)...")
    with urllib.request.urlopen(url, timeout=120) as r:
        z = zipfile.ZipFile(io.BytesIO(r.read()))
    name = [n for n in z.namelist() if n.endswith(".txt")][0]
    gaz = pd.read_csv(z.open(name), sep="\t", dtype={"GEOID": str})
    gaz.columns = gaz.columns.str.strip()
    gaz.to_csv(RAW / "gazetteer2019_zcta.csv", index=False)
    print(f"  saved {len(gaz):,} rows -> Data/raw/gazetteer2019_zcta.csv")
    return gaz


def build_clean(acs, gaz):
    df = acs.rename(columns={"zip code tabulation area": "zip", **VARS})
    df["zip"] = df["zip"].astype(str).str.zfill(5)
    for c in VARS.values():
        df[c] = pd.to_numeric(df[c], errors="coerce")
        df.loc[df[c] < 0, c] = pd.NA      # Census uses -666666666 etc. for missing
    df["renter_share"] = df["renter_units"] / df["occupied_units"]

    gaz = gaz.rename(columns={"GEOID": "zip", "ALAND_SQMI": "land_sqmi"})
    gaz["zip"] = gaz["zip"].str.zfill(5)
    df = df.merge(gaz[["zip", "land_sqmi"]], on="zip", how="left")
    df["pop_density"] = df["population"] / df["land_sqmi"]

    cols = ["zip", "population", "median_income", "renter_share",
            "land_sqmi", "pop_density"]
    targets = ROOT / "Data" / "target_zips.csv"
    if targets.exists():
        t = pd.read_csv(targets, dtype={"zip": str})
        t["zip"] = t["zip"].str.zfill(5)
        df = t[["zip", "metro"]].merge(df, on="zip", how="left")
        cols = ["zip", "metro"] + cols[1:]
        print(f"  filtered to {len(df)} target ZIPs from Data/target_zips.csv")
    else:
        print("  no Data/target_zips.csv yet -> keeping all ZCTAs (add metro later)")

    df = df[cols].sort_values("zip")
    df.to_csv(CLEAN / "demographics.csv", index=False)
    print(f"  saved {len(df):,} rows -> Data/clean/demographics.csv")
    print(df.describe().round(2).to_string())


if __name__ == "__main__":
    acs = pull_acs(load_key())
    gaz = pull_gazetteer()
    build_clean(acs, gaz)
