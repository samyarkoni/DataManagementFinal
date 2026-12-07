"""
KMeans clustering of target ZIPs on their pre-2020 predictors, k chosen by
silhouette, plus a nearest-neighbour "which ZIPs look most like this one,
and did they hold value?" lookup.

Run (after build_db.py has written Data/clean/modeling_table.csv):
    python3 "Sam/Clustering/cluster.py"                    # cluster + profiles
    python3 "Sam/Clustering/cluster.py" --within-metro     # standardize inside each metro
    python3 "Sam/Clustering/cluster.py" --lookup 10027     # 5 most similar ZIPs to 10027
    python3 "Sam/Clustering/cluster.py" --lookup 10027 -n 10
    python3 "Sam/Clustering/cluster.py" --no-price-history   # without pre_vol / pre_growth

Clustering uses predictors only (outcomes are never features) and profiles
each cluster's resilience afterwards. Skewed counts/ratios are log1p'd before
z-scoring. Because NYC zoning is actual land use and Chicago/Philly is permitted
use, --within-metro z-scores each feature inside its metro so clusters reflect
relative position rather than which city a ZIP is in; compare both.

Outputs (suffix _wm with --within-metro)
  Data/clean/silhouette_scores.csv
  Data/clean/clusters.csv            zip, metro, cluster
  Data/clean/cluster_profiles.csv    feature means, mean/median resilience, n per cluster
  Data/clean/similar_zips.csv        each ZIP's 5 nearest neighbours and their mean resilience
  Data/clean/silhouette.png          (if matplotlib is installed)

Needs: pandas, numpy, scikit-learn  (pip install scikit-learn)
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import CLEAN, read_zip_csv  # noqa: E402

FEATURES = ["hhi", "job_cv", "total_jobs", "median_income", "renter_share",
            "pop_density", "comm_res_ratio", "mixed_use_share", "ind_share",
            "pre_vol", "pre_growth"]
LOG1P = ["total_jobs", "median_income", "pop_density", "comm_res_ratio"]
OUTCOMES = ["resilience", "real_chg_2022_23"]
PRICE_HISTORY = ["pre_vol", "pre_growth"]   # dropped with --no-price-history
K_RANGE = range(2, 9)
SEED = 42


def load(within_metro, no_price=False):
    df = read_zip_csv(CLEAN / "modeling_table.csv")
    use = [c for c in FEATURES if not (no_price and c in PRICE_HISTORY)]
    feats = [c for c in use if c in df.columns]
    missing = [c for c in use if c not in df.columns]
    if missing:
        print("Not in modeling_table.csv, skipped: " + ", ".join(missing))
    df = df.dropna(subset=feats).reset_index(drop=True)
    X = df[feats].astype(float).copy()
    for c in LOG1P:
        if c in X:
            X[c] = np.log1p(X[c].clip(lower=0))
    if within_metro:
        X = X.groupby(df["metro"]).transform(lambda s: (s - s.mean()) / (s.std(ddof=0) or 1))
    else:
        X = pd.DataFrame(StandardScaler().fit_transform(X), columns=feats)
    return df, X, feats


def choose_k(X):
    rows = []
    for k in K_RANGE:
        if k >= len(X):
            break
        labels = KMeans(n_clusters=k, n_init=20, random_state=SEED).fit_predict(X)
        rows.append({"k": k, "silhouette": silhouette_score(X, labels),
                     "smallest_cluster": np.bincount(labels).min()})
    scores = pd.DataFrame(rows)
    # a k whose best silhouette comes from splitting off 2-3 outlier ZIPs isn't a useful
    # segmentation, so require every cluster to hold at least 5 ZIPs (or 3% of them)
    min_size = max(5, int(0.03 * len(X)))
    ok = scores[scores["smallest_cluster"] >= min_size]
    if ok.empty:
        ok = scores
    best = int(ok.loc[ok["silhouette"].idxmax(), "k"])
    if best != int(scores.loc[scores["silhouette"].idxmax(), "k"]):
        print(f"(k with the top silhouette had a cluster under {min_size} ZIPs; skipped it)")
    return scores, best


def run_clustering(within_metro, no_price=False):
    sfx = ("_wm" if within_metro else "") + ("_noprice" if no_price else "")
    df, X, feats = load(within_metro, no_price)
    print(f"{len(df)} ZIPs x {len(feats)} features "
          f"({'z-scored within metro' if within_metro else 'z-scored pooled'})")

    scores, k = choose_k(X)
    scores.to_csv(CLEAN / f"silhouette_scores{sfx}.csv", index=False)
    print("\nSilhouette by k:\n" + scores.round(3).to_string(index=False))
    print(f"-> k = {k}")

    km = KMeans(n_clusters=k, n_init=50, random_state=SEED).fit(X)
    df["cluster"] = km.labels_
    df[["zip", "metro", "cluster"]].to_csv(CLEAN / f"clusters{sfx}.csv", index=False)

    outs = [c for c in OUTCOMES if c in df.columns]
    prof = df.groupby("cluster").agg(
        n=("zip", "size"),
        **{f"mean_{c}": (c, "mean") for c in feats},
        **{f"mean_{c}": (c, "mean") for c in outs},
        **{f"median_{c}": (c, "median") for c in outs},
    ).round(4)
    prof.to_csv(CLEAN / f"cluster_profiles{sfx}.csv")
    print("\nCluster profiles (raw-unit feature means):\n" + prof.T.to_string())

    ct = pd.crosstab(df["cluster"], df["metro"])
    print("\nClusters x metro (if each cluster is one city, try --within-metro):\n" + ct.to_string())

    if "resilience" in df:
        from scipy.stats import kruskal
        groups = [g["resilience"].values for _, g in df.groupby("cluster") if len(g) > 1]
        if len(groups) > 1:
            h, p = kruskal(*groups)
            print(f"\nKruskal-Wallis, resilience across clusters: H = {h:.2f}, p = {p:.4f}")

    # nearest-neighbour table for every ZIP
    n_nb = min(5, len(df) - 1)
    nn = NearestNeighbors(n_neighbors=n_nb + 1).fit(X)
    dist, idx = nn.kneighbors(X)
    rows = []
    for i in range(len(df)):
        nb = idx[i, 1:]
        row = {"zip": df.at[i, "zip"], "metro": df.at[i, "metro"],
               "neighbors": " ".join(df.loc[nb, "zip"]),
               "mean_dist": dist[i, 1:].mean()}
        for c in outs:
            row[c] = df.at[i, c]
            row[f"neighbors_mean_{c}"] = df.loc[nb, c].mean()
        rows.append(row)
    sim = pd.DataFrame(rows)
    sim.to_csv(CLEAN / f"similar_zips{sfx}.csv", index=False)
    if "resilience" in sim:
        r = sim["resilience"].corr(sim["neighbors_mean_resilience"], method="spearman")
        print(f"\nDo look-alike ZIPs hold value alike? Spearman(own resilience, "
              f"neighbours' mean resilience) = {r:.3f}")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(5, 3.2))
        ax.plot(scores["k"], scores["silhouette"], marker="o")
        ax.axvline(k, ls="--", c="grey")
        ax.set(xlabel="k", ylabel="silhouette score", title="KMeans: choosing k")
        fig.tight_layout()
        fig.savefig(CLEAN / f"silhouette{sfx}.png", dpi=150)
    except ImportError:
        pass
    print(f"\nSaved clusters{sfx}.csv, cluster_profiles{sfx}.csv, "
          f"silhouette_scores{sfx}.csv, similar_zips{sfx}.csv in Data/clean/")


def lookup(zipcode, n, within_metro, no_price=False):
    df, X, feats = load(within_metro, no_price)
    z = str(zipcode).zfill(5)
    if z not in set(df["zip"]):
        raise SystemExit(f"{z} is not in modeling_table.csv (or is missing a feature)")
    i = df.index[df["zip"] == z][0]
    nn = NearestNeighbors(n_neighbors=min(n + 1, len(df))).fit(X)
    dist, idx = nn.kneighbors(X.iloc[[i]])
    out = df.loc[idx[0], ["zip", "metro"] + [c for c in OUTCOMES if c in df]].copy()
    out.insert(2, "distance", dist[0].round(3))
    print(f"ZIPs most similar to {z} on pre-2020 features (first row is {z} itself):")
    print(out.to_string(index=False))
    if "resilience" in out:
        print(f"\n{z} resilience: {out.iloc[0]['resilience']:.3f} | "
              f"look-alikes' mean: {out.iloc[1:]['resilience'].mean():.3f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--lookup", help="ZIP to find look-alikes for")
    ap.add_argument("-n", type=int, default=5, help="number of neighbours for --lookup")
    ap.add_argument("--within-metro", action="store_true",
                    help="z-score features within each metro instead of pooled")
    ap.add_argument("--no-price-history", action="store_true",
                    help="cluster on jobs, zoning and demographics only (drop pre_vol, pre_growth)")
    a = ap.parse_args()
    if a.lookup:
        lookup(a.lookup, a.n, a.within_metro, a.no_price_history)
    else:
        run_clustering(a.within_metro, a.no_price_history)
