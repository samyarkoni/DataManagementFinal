"""Zoning feature plots (boxplots by metro, and zoning vs outcome scatters).

Run:  python src/plot_zoning_eda.py [resilience|real_chg_2022_23]
Outputs in outputs/: zoning_by_metro.png, zoning_vs_<outcome>.png
"""
import sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from paths import OUT, ZONING, load_table

TARGET = sys.argv[1] if len(sys.argv) > 1 else "resilience"
df = load_table()
metros = sorted(df["metro"].dropna().unique())
colors = plt.cm.tab10(np.arange(len(metros)))

fig, axes = plt.subplots(1, len(ZONING), figsize=(4.5 * len(ZONING), 4.5))
for ax, col in zip(axes, ZONING):
    ax.boxplot([df.loc[df["metro"] == m, col].dropna().values for m in metros], showfliers=False)
    ax.set_xticks(range(1, len(metros) + 1)); ax.set_xticklabels(metros, rotation=20)
    ax.set_title(col)
fig.suptitle("Zoning / land-use features by metro (outliers hidden)")
fig.tight_layout(); fig.savefig(OUT / "zoning_by_metro.png", dpi=200); plt.close(fig)

d = df.dropna(subset=ZONING + [TARGET])
fig, axes = plt.subplots(1, len(ZONING), figsize=(4.5 * len(ZONING), 4.5), sharey=True)
for ax, col in zip(axes, ZONING):
    for m, c in zip(metros, colors):
        s = d[d["metro"] == m]
        ax.scatter(s[col], s[TARGET], s=14, alpha=0.7, color=c, label=m)
    ax.set_xlabel(col)
    if col == "comm_res_ratio":
        ax.set_xscale("symlog", linthresh=0.1)      # a few ZIPs have ratios above 10
axes[0].set_ylabel(TARGET); axes[-1].legend(frameon=False)
fig.suptitle(f"Zoning features vs {TARGET}")
fig.tight_layout(); fig.savefig(OUT / f"zoning_vs_{TARGET}.png", dpi=200); plt.close(fig)
print("Saved zoning_by_metro.png and", f"zoning_vs_{TARGET}.png", "in", OUT)
print(d.groupby("metro")[ZONING + [TARGET]].corr(method="spearman")[TARGET].round(3).to_string())
