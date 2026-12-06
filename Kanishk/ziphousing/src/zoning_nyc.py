from pathlib import Path
import pandas as pd, numpy as np

ROOT = Path(__file__).resolve().parents[1]
src = next(ROOT.glob("data/raw/nyc/pluto*.csv"))
pl = pd.read_csv(src, low_memory=False)
pl.columns = pl.columns.str.lower()

pl["zip"] = pd.to_numeric(pl["zipcode"], errors="coerce")
pl = pl.dropna(subset=["zip"])
pl["zip"] = pl["zip"].astype(int).astype(str).str.zfill(5)
pl["lu"] = pd.to_numeric(pl["landuse"], errors="coerce")

g = pl.pivot_table(index="zip", columns="lu", values="lotarea", aggfunc="sum", fill_value=0)
g.columns = g.columns.astype(int)
g = g.reindex(columns=range(1, 12), fill_value=0)

LU = {"res": [1, 2, 3], "mixed": [4], "comm": [5], "ind": [6]}
res, comm, tot = g[LU["res"]].sum(axis=1), g[LU["comm"]].sum(axis=1), g.sum(axis=1)

feat = pd.DataFrame(index=g.index)
feat["comm_res_ratio"]  = comm / res
feat["mixed_use_share"] = g[LU["mixed"]].sum(axis=1) / tot
feat["ind_share"]       = g[LU["ind"]].sum(axis=1) / tot
feat["lot_area_total"]  = tot
fa = pl.groupby("zip")[["comarea", "resarea"]].sum()
feat["comm_res_floor_ratio"] = fa["comarea"] / fa["resarea"]

feat = feat.replace([np.inf, -np.inf], np.nan).reset_index()
feat["metro"] = "NYC"
out = ROOT / "data/clean/zoning_nyc.csv"
feat.to_csv(out, index=False)
print(len(feat), "ZIPs ->", out)
print(feat.describe().T)