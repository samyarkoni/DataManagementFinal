"""Tree models (Random Forest, Gradient Boosting) for ZIP price resilience.

Run from anywhere:
  python src/model_tree.py --all                  # both outcomes x three feature sets (use this for the report)
  python src/model_tree.py resilience             # one outcome, all features
  python src/model_tree.py real_chg_2022_23 --features fundamentals

Feature sets: all (zoning+jobs+demographics+price history), fundamentals (no
price history), zoning_jobs (the proposal's core hypothesis only).

Two validation settings:
  Pooled, leave-one-metro-out : train on two cities, predict the third (does it transfer?)
  Within-metro, 5-fold x3     : subtract each metro's mean from target and features, then random CV
                                (is there signal inside a city?)
Outputs in outputs/: model_summary.csv, feature_importance_<target>_<set>.csv/.png
"""
import argparse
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

from paths import OUT, OUTCOMES, FEATURE_SETS, load_table, complete, within_metro

SEED = 42


def make(name):
    return {
        "Baseline (mean)": DummyRegressor(strategy="mean"),
        "Random Forest": RandomForestRegressor(n_estimators=300, min_samples_leaf=3,
                                               random_state=SEED, n_jobs=-1),
        "Gradient Boosting": GradientBoostingRegressor(n_estimators=200, learning_rate=0.05,
                                                       max_depth=3, subsample=0.8, random_state=SEED),
    }[name]


MODELS = ["Baseline (mean)", "Random Forest", "Gradient Boosting"]


def score(y, pred):
    return {"RMSE": float(np.sqrt(mean_squared_error(y, pred))),
            "MAE": float(mean_absolute_error(y, pred)),
            "R2": float(r2_score(y, pred))}


def cv_scores(X, y, splitters, groups=None):
    """Average metrics over one or more splitters."""
    rows = []
    for name in MODELS:
        per = []
        for sp in splitters:
            pred = np.zeros(len(y))
            for tr, te in sp.split(X, y, groups):
                m = make(name).fit(X[tr], y[tr])
                pred[te] = m.predict(X[te])
            per.append(score(y, pred))
        rows.append({"model": name, **pd.DataFrame(per).mean().to_dict()})
    return pd.DataFrame(rows)


def run(df, target, fset):
    feats = FEATURE_SETS[fset]
    d = complete(df, target, feats)
    print(f"\n=== {target} | features: {fset} ({len(feats)}) | n = {len(d)} "
          f"{d['metro'].value_counts().to_dict()}")
    out = []

    X, y = d[feats].values, d[target].values
    r = cv_scores(X, y, [GroupKFold(n_splits=d["metro"].nunique())], groups=d["metro"].values)
    r.insert(0, "setting", "Pooled, leave-one-metro-out")
    out.append(r)

    dw = within_metro(d, feats + [target])
    Xw, yw = dw[feats].values, dw[target].values
    r = cv_scores(Xw, yw, [KFold(5, shuffle=True, random_state=s) for s in (1, 2, 3)])
    r.insert(0, "setting", "Within-metro (demeaned), 5-fold x3")
    out.append(r)

    res = pd.concat(out, ignore_index=True)
    res.insert(0, "n", len(d))
    res.insert(0, "features", fset)
    res.insert(0, "target", target)
    print(res.drop(columns=["target", "features", "n"]).round(3).to_string(index=False))

    # permutation importance (within-metro RF, repeated 80/20 splits so it is not one lucky split)
    imps = []
    for seed in range(5):
        idx = np.random.RandomState(seed).permutation(len(dw))
        cut = int(0.8 * len(dw))
        tr, te = idx[:cut], idx[cut:]
        rf = make("Random Forest").fit(Xw[tr], yw[tr])
        pi = permutation_importance(rf, Xw[te], yw[te], n_repeats=20, random_state=seed, n_jobs=-1)
        imps.append(pi.importances_mean)
    imp = pd.DataFrame({"feature": feats, "perm_importance": np.mean(imps, axis=0),
                        "perm_sd_across_splits": np.std(imps, axis=0)}).sort_values(
        "perm_importance", ascending=False)
    imp.to_csv(OUT / f"feature_importance_{target}_{fset}.csv", index=False)
    print(imp.round(3).head(6).to_string(index=False))

    fig, ax = plt.subplots(figsize=(7, 4.8))
    s = imp.sort_values("perm_importance")
    ax.barh(s["feature"], s["perm_importance"], xerr=s["perm_sd_across_splits"], color="#CC0033")
    ax.set_xlabel("Permutation importance (drop in R², held-out ZIPs)")
    ax.set_title(f"{target} | {fset} features (within-metro)")
    fig.tight_layout()
    fig.savefig(OUT / f"feature_importance_{target}_{fset}.png", dpi=200)
    plt.close(fig)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target", nargs="?", default="resilience", choices=OUTCOMES)
    ap.add_argument("--features", default="all", choices=list(FEATURE_SETS))
    ap.add_argument("--all", action="store_true", help="run every outcome x feature set")
    a = ap.parse_args()

    df = load_table()
    combos = [(t, f) for t in OUTCOMES for f in FEATURE_SETS] if a.all else [(a.target, a.features)]
    summary = pd.concat([run(df, t, f) for t, f in combos], ignore_index=True)
    summary.to_csv(OUT / "model_summary.csv", index=False)
    print(f"\nSaved {OUT / 'model_summary.csv'}")


if __name__ == "__main__":
    main()
