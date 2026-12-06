from pathlib import Path
import re
import geopandas as gpd, pandas as pd, numpy as np

ROOT = Path(__file__).resolve().parents[1]
CRS = 5070   # equal-area

zc = gpd.read_file(next(ROOT.glob("data/raw/zcta/*.shp"))).to_crs(CRS)
zc = zc.rename(columns={"ZCTA5CE20": "zip"})[["zip", "geometry"]]
zc["zcta_area"] = zc.area


def zoning_features(zon, cat_col, cat_fn, metro):
    zon = zon.to_crs(CRS)[[cat_col, "geometry"]].copy()
    zon = zon[zon.geometry.notna()]
    zon["geometry"] = zon.geometry.buffer(0)
    zon["cat"] = zon[cat_col].map(cat_fn)

    zc_city = zc[zc.intersects(zon.unary_union.envelope)]
    ov = gpd.overlay(zc_city, zon[["cat", "geometry"]], how="intersection", keep_geom_type=True)
    ov["a"] = ov.area

    t = ov.pivot_table(index="zip", columns="cat", values="a", aggfunc="sum", fill_value=0)
    for c in ["res", "comm", "mixed", "ind", "other"]:
        if c not in t: t[c] = 0
    zoned = t.sum(axis=1)

    out = pd.DataFrame({"zip": t.index})
    out["comm_res_ratio"]  = (t["comm"] / t["res"]).values
    out["mixed_use_share"] = (t["mixed"] / zoned).values
    out["ind_share"]       = (t["ind"] / zoned).values
    out["coverage"]        = (zoned / zc.set_index("zip").loc[t.index, "zcta_area"]).values
    out["metro"] = metro
    return out.replace([np.inf, -np.inf], np.nan)


def prefix(z):
    m = re.match(r"^([A-Z]+)", str(z).upper())
    return m.group(1) if m else ""


def chi_cat(z):
    p = prefix(z)
    if p in ("RS", "RT", "RM", "DR"): return "res"
    if p in ("B", "C", "DS"):         return "comm"
    if p in ("DX", "DC"):             return "mixed"
    if p in ("M", "PMD"):             return "ind"
    return "other"


def phl_cat(z):
    p = prefix(z)
    if p in ("RSD", "RSA", "RM", "RTA"):  return "res"
    if p in ("CMX", "CA", "ICMX"): return "comm"
    if p in ("RMX", "IRMX"):       return "mixed"
    if p in ("I", "IP"):           return "ind"
    return "other"


# ---- Chicago ----
ch = gpd.read_file(ROOT / "data/raw/chicago/zoning.geojson")
print("CHICAGO prefixes:\n", ch["zone_class"].map(prefix).value_counts().head(20))
chi = zoning_features(ch, "zone_class", chi_cat, "Chicago")

# ---- Philadelphia ----
pfile = next(p for pat in ("*.shp", "*.geojson") for p in (ROOT / "data/raw/philly").glob(pat))
ph = gpd.read_file(pfile)
print("PHILLY columns:", ph.columns.tolist())
code_col = next(c for c in ph.columns if c.upper() in ("CODE", "LONG_CODE", "NEW_CODE"))
print("PHILLY prefixes:\n", ph[code_col].map(prefix).value_counts().head(20))
phl = zoning_features(ph, code_col, phl_cat, "Philadelphia")

for name, d in [("Chicago", chi), ("Philadelphia", phl)]:
    print(name, "coverage:\n", d.coverage.describe())

# ---- combine ----
# ---- combine ----
nyc = pd.read_csv(ROOT / "data/clean/zoning_nyc.csv", dtype={"zip": str})
zarea = zc.set_index("zip")["zcta_area"] * 10.7639          # m² -> sq ft
nyc["coverage"] = nyc["lot_area_total"] / nyc["zip"].map(zarea)
print("NYC ZIPs with the LOWEST coverage (likely suburban spill-over):")
print(nyc.sort_values("coverage")[["zip", "coverage", "lot_area_total"]].head(25).to_string())
n0 = len(nyc)
nyc = nyc[(nyc["lot_area_total"] >= 2e6) & (nyc["coverage"] >= 0.1)]
print("NYC ZIPs dropped (tiny or low coverage):", n0 - len(nyc))
keep = ["zip", "metro", "comm_res_ratio", "mixed_use_share", "ind_share", "coverage"]
MIN_COV = {"Chicago": 0.7, "Philadelphia": 0.5}
allz = pd.concat([
    nyc[keep],
    chi[chi.coverage >= MIN_COV["Chicago"]][keep],
    phl[phl.coverage >= MIN_COV["Philadelphia"]][keep],
], ignore_index=True)
print(allz.groupby("metro").size())
allz.to_csv(ROOT / "data/clean/zoning_features.csv", index=False)