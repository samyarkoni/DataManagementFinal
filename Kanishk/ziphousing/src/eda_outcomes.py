"""EDA figures and tables for the report (matplotlib only).

Run:  python src/eda_outcomes.py
Outputs in outputs/: eda_outcome_distributions.png, eda_outcomes_agree.png,
  eda_correlation_heatmap.png, eda_top_vs_bottom.csv, eda_data_quality.csv
"""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from paths import OUT, OUTCOMES, FEATURE_SETS, load_table

df = load_table()
metros = sorted(df["metro"].dropna().unique())
colors = dict(zip(metros, plt.cm.tab10(np.arange(len(metros)))))
ALLF = FEATURE_SETS["all"]

# 1) distributions of both outcomes, by metro
fig, axes = plt.subplots(2, 2, figsize=(10, 7))
for j, o in enumerate(OUTCOMES):
    ax = axes[0, j]
    for m in metros:
        ax.hist(df.loc[df["metro"] == m, o].dropna(), bins=20, alpha=0.55, label=m, color=colors[m])
    ax.set_title(o); ax.set_xlabel(o); ax.set_ylabel("ZIPs")
    if j == 0: ax.legend(frameon=False)
    ax = axes[1, j]
    ax.boxplot([df.loc[df["metro"] == m, o].dropna() for m in metros], showfliers=True)
    ax.set_xticks(range(1, len(metros) + 1)); ax.set_xticklabels(metros)
    ax.set_ylabel(o)
fig.suptitle("Price resilience outcomes by metro")
fig.tight_layout(); fig.savefig(OUT / "eda_outcome_distributions.png", dpi=200); plt.close(fig)

# 2) do the two outcome definitions agree?
d2 = df.dropna(subset=OUTCOMES)
fig, ax = plt.subplots(figsize=(5.5, 5))
for m in metros:
    s = d2[d2["metro"] == m]
    ax.scatter(s["real_chg_2022_23"], s["resilience"], s=16, alpha=0.75, color=colors[m], label=m)
rho = d2["resilience"].corr(d2["real_chg_2022_23"], method="spearman")
ax.set(xlabel="real change Jun 2022 to Jun 2023", ylabel="resilience (1 + worst real drawdown)",
       title=f"Two outcome definitions (Spearman {rho:.2f}, n={len(d2)})")
ax.legend(frameon=False); fig.tight_layout()
fig.savefig(OUT / "eda_outcomes_agree.png", dpi=200); plt.close(fig)

# 3) Spearman heatmap, features + outcomes
cols = ALLF + OUTCOMES
corr = df[cols].corr(method="spearman")
fig, ax = plt.subplots(figsize=(8.5, 7.5))
im = ax.imshow(corr, cmap="RdBu_r", vmin=-1, vmax=1)
ax.set_xticks(range(len(cols))); ax.set_xticklabels(cols, rotation=75, ha="right")
ax.set_yticks(range(len(cols))); ax.set_yticklabels(cols)
for i in range(len(cols)):
    for j in range(len(cols)):
        ax.text(j, i, f"{corr.iat[i, j]:.1f}", ha="center", va="center", fontsize=6)
fig.colorbar(im, ax=ax, shrink=0.8); ax.set_title("Spearman correlations (all ZIPs pooled)")
fig.tight_layout(); fig.savefig(OUT / "eda_correlation_heatmap.png", dpi=200); plt.close(fig)

# 4) most vs least resilient ZIPs (quartiles within metro) and what they look like
rows = []
for o in OUTCOMES:
    d = df.dropna(subset=[o]).copy()
    d["q"] = d.groupby("metro")[o].transform(
        lambda s: pd.qcut(s.rank(method="first"), 4, labels=["least", "mid-low", "mid-high", "most"]))
    t = d[d["q"].isin(["least", "most"])].groupby("q", observed=True)[ALLF].mean().T
    t.columns = [f"{o}_{c}" for c in t.columns]
    rows.append(t)
pd.concat(rows, axis=1).round(4).to_csv(OUT / "eda_top_vs_bottom.csv")

# 5) data quality table for the report
q = pd.DataFrame({"missing": df[ALLF + OUTCOMES].isna().sum(),
                  "share_missing": df[ALLF + OUTCOMES].isna().mean().round(3)})
q.to_csv(OUT / "eda_data_quality.csv")
print(q.to_string())
print(f"\nSaved figures and tables to {OUT}")
