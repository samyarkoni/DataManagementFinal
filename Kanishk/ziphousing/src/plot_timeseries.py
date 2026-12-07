"""Price paths of the most vs least resilient ZIPs (needs Michael's zhvi_long.csv).

Run:  python src/plot_timeseries.py
Needs zhvi_long.csv with columns zip, month, real_zhvi (see Michael's step in the plan).
Output: outputs/eda_timeseries.png  (median real ZHVI, rebased to 100 at 2022-06,
        least vs most resilient quartile within each metro)
"""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from paths import OUT, ROOT, REPO, first_existing, load_table

path = first_existing([ROOT / "data/clean/zhvi_long.csv", REPO / "Data/clean/zhvi_long.csv",
                       REPO / "Michael/zhvi_long.csv"])
if path is None:
    raise SystemExit("zhvi_long.csv not found. Michael needs to add it (see the plan), then rerun.")
z = pd.read_csv(path, dtype={"zip": str})
z["month"] = pd.PeriodIndex(z["month"], freq="M").to_timestamp()
z = z[z["month"] >= "2017-01-01"]

df = load_table().dropna(subset=["resilience"])
df["q"] = df.groupby("metro")["resilience"].transform(
    lambda s: pd.qcut(s.rank(method="first"), 4, labels=["least", "mid-low", "mid-high", "most"]))
z = z.merge(df[["zip", "metro", "q"]], on="zip")
base = z[z["month"] == "2022-06-01"].set_index("zip")["real_zhvi"]
z["index"] = z["real_zhvi"] / z["zip"].map(base) * 100
z = z[z["q"].isin(["least", "most"])].dropna(subset=["index"])

metros = sorted(z["metro"].unique())
fig, axes = plt.subplots(1, len(metros), figsize=(5 * len(metros), 4), sharey=True)
axes = np.atleast_1d(axes)
for ax, m in zip(axes, metros):
    for q, c in (("most", "#1b7837"), ("least", "#CC0033")):
        s = z[(z["metro"] == m) & (z["q"] == q)].groupby("month")["index"].median()
        ax.plot(s.index, s.values, color=c, label=f"{q} resilient quartile")
    ax.axvline(pd.Timestamp("2022-06-01"), color="grey", ls=":")
    ax.set_title(m); ax.tick_params(axis="x", rotation=30)
axes[0].set_ylabel("median real ZHVI (2022-06 = 100)"); axes[0].legend(frameon=False)
fig.suptitle("Most vs least resilient ZIPs: real home value paths")
fig.tight_layout(); fig.savefig(OUT / "eda_timeseries.png", dpi=200)
print("Saved", OUT / "eda_timeseries.png")
