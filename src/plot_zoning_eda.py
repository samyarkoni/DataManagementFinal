"""EDA plots for the zoning features (Kanishk's part).

Input : data/clean/zoning_features.csv
        data/clean/modeling_table.csv (optional, adds scatter plots vs resilience)
Output: outputs/zoning_by_metro.png, outputs/zoning_vs_resilience.png (if available)

Run from the repo root:  python src/plot_zoning_eda.py
"""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
OUT.mkdir(exist_ok=True)

ZONING = ["comm_res_ratio", "mixed_use_share", "ind_share"]


def by_metro():
    z = pd.read_csv(ROOT / "data/clean/zoning_features.csv", dtype={"zip": str})
    metros = sorted(z["metro"].unique())
    fig, axes = plt.subplots(1, len(ZONING), figsize=(4.5 * len(ZONING), 4.5))
    for ax, col in zip(axes, ZONING):
        data = [z.loc[z["metro"] == m, col].dropna().values for m in metros]
        ax.boxplot(data, showfliers=False)       # no label kwarg: it was renamed across matplotlib versions
        ax.set_xticks(range(1, len(metros) + 1))
        ax.set_xticklabels(metros, rotation=20)
        ax.set_title(col)
    fig.suptitle("Zoning / land-use features by metro (outliers hidden)")
    fig.tight_layout()
    fig.savefig(OUT / "zoning_by_metro.png", dpi=200)
    print("Saved zoning_by_metro.png")
    print(z.groupby("metro")[ZONING].describe().T.round(3).to_string())


def vs_resilience():
    path = ROOT / "data/clean/modeling_table.csv"
    if not path.exists():
        print("modeling_table.csv not found yet, skipping scatter plots")
        return
    d = pd.read_csv(path, dtype={"zip": str}).dropna(subset=ZONING + ["resilience"])
    metros = sorted(d["metro"].unique())
    colors = plt.cm.tab10(np.arange(len(metros)))
    fig, axes = plt.subplots(1, len(ZONING), figsize=(4.5 * len(ZONING), 4.5), sharey=True)
    for ax, col in zip(axes, ZONING):
        for m, c in zip(metros, colors):
            s = d[d["metro"] == m]
            ax.scatter(s[col], s["resilience"], s=14, alpha=0.7, color=c, label=m)
        ax.set_xlabel(col)
    axes[0].set_ylabel("Real price change, Jun 2022 to Jun 2023")
    axes[-1].legend(frameon=False)
    fig.suptitle("Zoning features vs price resilience")
    fig.tight_layout()
    fig.savefig(OUT / "zoning_vs_resilience.png", dpi=200)
    print("Saved zoning_vs_resilience.png")
    print(d.groupby("metro")[ZONING + ["resilience"]].corr()["resilience"].round(3).to_string())


if __name__ == "__main__":
    by_metro()
    vs_resilience()
