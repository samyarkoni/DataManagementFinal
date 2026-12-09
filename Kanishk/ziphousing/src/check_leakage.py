"""Leakage check for the within-metro validation setting.

The models subtract each metro's mean from the target and features before random
cross-validation. Those means are computed on all ZIPs, including the held-out fold,
which could in principle leak a little information. This script repeats the Ridge
evaluation with the metro means computed from the TRAINING fold only, and compares R^2.

Run:  python src/check_leakage.py
Output: outputs/leakage_check.csv
"""
import warnings
import numpy as np
import pandas as pd
from sklearn.linear_model import RidgeCV
from sklearn.metrics import r2_score
from sklearn.model_selection import KFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from paths import OUT, OUTCOMES, FEATURE_SETS, load_table, complete, transform

warnings.filterwarnings("ignore")
ALPHAS = np.logspace(-3, 2, 40)


def ridge():
    return make_pipeline(StandardScaler(), RidgeCV(alphas=ALPHAS))


def demean(X, y, metro, ref):
    """Subtract each metro's mean, computed from the rows in `ref` only."""
    Xd, yd = X.copy(), y.copy()
    for g in np.unique(metro):
        rows = metro == g
        ref_rows = np.where(rows & ref)[0]
        Xd[rows] -= X[ref_rows].mean(axis=0)
        yd[rows] -= y[ref_rows].mean()
    return Xd, yd


def main():
    df = load_table()
    out = []
    for target in OUTCOMES:
        for fset, feats in FEATURE_SETS.items():
            d = complete(df, target, feats)
            X = transform(d, feats).values
            y = d[target].values.astype(float)
            metro = d["metro"].values
            everyone = np.ones(len(d), dtype=bool)
            r_all, r_train = [], []
            for seed in (1, 2, 3):
                # (a) what the main models do: metro means from all ZIPs
                Xa, ya = demean(X, y, metro, everyone)
                pa = np.zeros(len(y)); pb = np.zeros(len(y)); yb = np.zeros(len(y))
                for tr, te in KFold(5, shuffle=True, random_state=seed).split(X):
                    pa[te] = ridge().fit(Xa[tr], ya[tr]).predict(Xa[te])
                    # (b) metro means from the training fold only
                    train_mask = np.zeros(len(y), dtype=bool); train_mask[tr] = True
                    Xb, yb_all = demean(X, y, metro, train_mask)
                    pb[te] = ridge().fit(Xb[tr], yb_all[tr]).predict(Xb[te])
                    yb[te] = yb_all[te]
                r_all.append(r2_score(ya, pa))
                r_train.append(r2_score(yb, pb))
            out.append({"target": target, "features": fset, "n": len(d),
                        "ridge_R2_metro_means_from_all_zips": round(float(np.mean(r_all)), 3),
                        "ridge_R2_metro_means_from_training_fold": round(float(np.mean(r_train)), 3)})
    res = pd.DataFrame(out)
    res["difference"] = (res.iloc[:, -1] - res.iloc[:, -2]).round(3)
    res.to_csv(OUT / "leakage_check.csv", index=False)
    print(res.to_string(index=False))
    print(f"\nLargest difference: {res['difference'].abs().max():.3f}  -> saved {OUT / 'leakage_check.csv'}")


if __name__ == "__main__":
    main()
