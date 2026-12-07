"""Ridge and Lasso regression baselines (the linear counterpart to model_tree.py).

Run:  python src/model_linear.py
Outputs in outputs/: linear_summary.csv, linear_coefs_<target>_<set>.csv

Same validation as the tree models: pooled leave-one-metro-out and within-metro
(demeaned) 5-fold x3. Features are log1p'd where skewed and standardized inside
each training fold, so nothing leaks from the test fold.
"""
import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.linear_model import RidgeCV, LassoCV
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
from sklearn.model_selection import GroupKFold, KFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from paths import OUT, OUTCOMES, FEATURE_SETS, load_table, complete, transform, within_metro

ALPHAS = np.logspace(-3, 2, 40)


def make(name):
    if name == "Baseline (mean)":
        return DummyRegressor()
    if name == "Ridge":
        return make_pipeline(StandardScaler(), RidgeCV(alphas=ALPHAS))
    return make_pipeline(StandardScaler(), LassoCV(alphas=ALPHAS, cv=5, max_iter=20000))


NAMES = ["Baseline (mean)", "Ridge", "Lasso"]


def cv(X, y, splitters, groups=None):
    rows = []
    for name in NAMES:
        per = []
        for sp in splitters:
            pred = np.zeros(len(y))
            for tr, te in sp.split(X, y, groups):
                pred[te] = make(name).fit(X[tr], y[tr]).predict(X[te])
            per.append({"RMSE": np.sqrt(mean_squared_error(y, pred)),
                        "MAE": mean_absolute_error(y, pred), "R2": r2_score(y, pred)})
        rows.append({"model": name, **pd.DataFrame(per).mean().to_dict()})
    return pd.DataFrame(rows)


def main():
    df = load_table()
    summary = []
    for target in OUTCOMES:
        for fset, feats in FEATURE_SETS.items():
            d = complete(df, target, feats)
            Xdf = transform(d, feats)
            full = Xdf.assign(metro=d["metro"].values, **{target: d[target].values})
            print(f"\n=== {target} | {fset} | n={len(d)}")

            r1 = cv(Xdf.values, d[target].values, [GroupKFold(d["metro"].nunique())], d["metro"].values)
            r1.insert(0, "setting", "Pooled, leave-one-metro-out")
            dw = within_metro(full, feats + [target])
            r2 = cv(dw[feats].values, dw[target].values,
                    [KFold(5, shuffle=True, random_state=s) for s in (1, 2, 3)])
            r2.insert(0, "setting", "Within-metro (demeaned), 5-fold x3")
            res = pd.concat([r1, r2], ignore_index=True)
            res.insert(0, "n", len(d)); res.insert(0, "features", fset); res.insert(0, "target", target)
            print(res.drop(columns=["target", "features", "n"]).round(3).to_string(index=False))
            summary.append(res)

            # coefficients from a fit on all (demeaned) data, per 1 SD
            for name in ("Ridge", "Lasso"):
                m = make(name).fit(dw[feats].values, dw[target].values)
                coef = pd.Series(m[-1].coef_, index=feats, name=name)
                if name == "Ridge":
                    coefs = coef.to_frame()
                else:
                    coefs[name] = coef
            coefs.to_csv(OUT / f"linear_coefs_{target}_{fset}.csv")
    pd.concat(summary, ignore_index=True).to_csv(OUT / "linear_summary.csv", index=False)
    print(f"\nSaved {OUT / 'linear_summary.csv'}")


if __name__ == "__main__":
    main()
