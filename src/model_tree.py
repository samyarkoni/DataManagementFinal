"""Tree-based models for ZIP-level price resilience (Kanishk's part).

Input : data/clean/modeling_table.csv  (exported from Samuel's SQL view)
Output: outputs/model_results.csv, outputs/feature_importance.png,
        outputs/feature_importance.csv

Run from the repo root:  python src/model_tree.py
"""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.inspection import permutation_importance
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
from sklearn.model_selection import GroupKFold, KFold

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / "data/clean/modeling_table.csv"
OUT = ROOT / "outputs"
OUT.mkdir(exist_ok=True)

TARGET = "resilience"
# Edit this list to match the column names Samuel exports.
FEATURES = [
    "comm_res_ratio", "mixed_use_share", "ind_share",      # zoning (Kanishk)
    "hhi", "job_cv", "total_jobs",                          # jobs (Samuel, LODES)
    "median_income", "renter_share", "pop_density",         # ACS (Samuel)
    "pre_vol", "pre_growth",                                # pre-period prices (Michael)
]
SEED = 42


def load():
    df = pd.read_csv(TABLE, dtype={"zip": str})
    missing = [c for c in FEATURES + [TARGET, "metro"] if c not in df.columns]
    if missing:
        raise SystemExit(f"modeling_table.csv is missing columns: {missing}\n"
                         f"Columns present: {df.columns.tolist()}")
    n0 = len(df)
    df = df.dropna(subset=FEATURES + [TARGET]).reset_index(drop=True)
    print(f"Rows: {n0} -> {len(df)} after dropping NaNs")
    print(df.groupby("metro").size().to_string(), "\n")
    return df


def within_metro(df):
    """Subtract each metro's mean from the target and every feature."""
    out = df.copy()
    cols = FEATURES + [TARGET]
    out[cols] = out[cols] - out.groupby("metro")[cols].transform("mean")
    return out


def models():
    return {
        "Baseline (mean)": DummyRegressor(strategy="mean"),
        "Random Forest": RandomForestRegressor(
            n_estimators=300, min_samples_leaf=3, random_state=SEED, n_jobs=-1),
        "Gradient Boosting": GradientBoostingRegressor(
            n_estimators=200, learning_rate=0.05, max_depth=3, subsample=0.8, random_state=SEED),
    }


def cross_validate(df, splitter, groups=None):
    X, y = df[FEATURES].values, df[TARGET].values
    rows = []
    for name, model in models().items():
        pred = np.zeros(len(df))
        for tr, te in splitter.split(X, y, groups):
            m = models()[name]
            m.fit(X[tr], y[tr])
            pred[te] = m.predict(X[te])
        rows.append({
            "model": name,
            "RMSE": np.sqrt(mean_squared_error(y, pred)),
            "MAE": mean_absolute_error(y, pred),
            "R2": r2_score(y, pred),
        })
    return pd.DataFrame(rows)


def main():
    df = load()
    n_metros = df["metro"].nunique()
    results = []

    # 1) Pooled: predict a held-out metro from the other metros (hardest, most honest test)
    if n_metros >= 3:
        r = cross_validate(df, GroupKFold(n_splits=n_metros), groups=df["metro"].values)
        r.insert(0, "setting", "Pooled, leave-one-metro-out")
        results.append(r)

    # 2) Within-metro: remove metro means, then random 5-fold (is zoning/jobs informative inside a city?)
    dw = within_metro(df)
    r = cross_validate(dw, KFold(n_splits=5, shuffle=True, random_state=SEED))
    r.insert(0, "setting", "Within-metro (demeaned), 5-fold")
    results.append(r)

    res = pd.concat(results, ignore_index=True)
    res.to_csv(OUT / "model_results.csv", index=False)
    print(res.round(4).to_string(index=False), "\n")

    # Feature importance: random forest on within-metro data, permutation importance on a held-out split
    rng = np.random.RandomState(SEED)
    idx = rng.permutation(len(dw))
    cut = int(0.8 * len(dw))
    tr, te = idx[:cut], idx[cut:]
    rf = RandomForestRegressor(n_estimators=500, min_samples_leaf=3, random_state=SEED, n_jobs=-1)
    rf.fit(dw.loc[tr, FEATURES], dw.loc[tr, TARGET])
    pi = permutation_importance(rf, dw.loc[te, FEATURES], dw.loc[te, TARGET],
                                n_repeats=30, random_state=SEED, n_jobs=-1)
    imp = pd.DataFrame({
        "feature": FEATURES,
        "rf_impurity": rf.feature_importances_,
        "perm_mean": pi.importances_mean,
        "perm_std": pi.importances_std,
    }).sort_values("perm_mean", ascending=True)
    imp.sort_values("perm_mean", ascending=False).to_csv(OUT / "feature_importance.csv", index=False)

    fig, ax = plt.subplots(figsize=(7, 5))
    ax.barh(imp["feature"], imp["perm_mean"], xerr=imp["perm_std"], color="#CC0033")
    ax.set_xlabel("Permutation importance (drop in R², held-out ZIPs)")
    ax.set_title("What predicts within-metro price resilience?")
    fig.tight_layout()
    fig.savefig(OUT / "feature_importance.png", dpi=200)
    print("Saved results and feature importance to", OUT)


if __name__ == "__main__":
    main()
