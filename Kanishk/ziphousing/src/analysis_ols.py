"""Interpretable statistics for the report: OLS with metro fixed effects,
within-metro rank correlations, and job-concentration quartile tests.

Run:  python src/analysis_ols.py
Needs: pip install statsmodels scipy

Outputs in outputs/:
  ols_<target>_<set>.csv        coefficient per 1 SD of each predictor (robust HC3 errors, 95% CI)
  vif_<set>.csv                 multicollinearity check
  spearman_within_metro.csv     rank correlation of each feature with each outcome, metros pooled after demeaning
  hhi_quartiles.csv             mean outcomes by job-concentration quartile (quartiles formed within each metro)
  hhi_kruskal.csv               Kruskal-Wallis test of each outcome across those quartiles
"""
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import spearmanr, kruskal
from statsmodels.stats.outliers_influence import variance_inflation_factor

from paths import OUT, OUTCOMES, FEATURE_SETS, load_table, complete, transform, within_metro


def ols_table(df, target, fset):
    feats = FEATURE_SETS[fset]
    d = complete(df, target, feats)
    X = transform(d, feats)
    X = (X - X.mean()) / X.std(ddof=0)                       # per-1-SD coefficients
    dummies = pd.get_dummies(d["metro"], drop_first=True).astype(float)   # metro fixed effects
    Xc = sm.add_constant(pd.concat([X, dummies], axis=1))
    fit = sm.OLS(d[target].astype(float), Xc).fit(cov_type="HC3")
    ci = fit.conf_int()
    tab = pd.DataFrame({"coef_per_1SD": fit.params, "ci_low": ci[0], "ci_high": ci[1],
                        "p_value": fit.pvalues}).loc[feats]
    tab.insert(0, "n", len(d))
    tab["adj_R2"] = fit.rsquared_adj
    tab.to_csv(OUT / f"ols_{target}_{fset}.csv")
    print(f"\n--- OLS {target} ~ {fset} + metro fixed effects | n={len(d)} | adj R2={fit.rsquared_adj:.3f}")
    print(tab.drop(columns=["n", "adj_R2"]).round(4).to_string())
    return tab


def vif_table(df, fset):
    feats = FEATURE_SETS[fset]
    d = complete(df, "resilience", feats)
    X = transform(d, feats)
    X = sm.add_constant((X - X.mean()) / X.std(ddof=0))
    v = pd.Series([variance_inflation_factor(X.values, i) for i in range(1, X.shape[1])],
                  index=feats, name="VIF")
    v.to_csv(OUT / f"vif_{fset}.csv")
    print(f"\nVIF ({fset}); above ~5 means that predictor overlaps heavily with others:")
    print(v.round(2).to_string())


def spearman_table(df):
    rows = []
    for target in OUTCOMES:
        feats = FEATURE_SETS["all"]
        d = complete(df, target, feats)
        dw = within_metro(transform(d, feats).assign(metro=d["metro"], **{target: d[target]}),
                          feats + [target])
        for f in feats:
            rho, p = spearmanr(dw[f], dw[target])
            rows.append({"outcome": target, "feature": f, "spearman_rho": rho, "p_value": p, "n": len(d)})
    t = pd.DataFrame(rows)
    t.to_csv(OUT / "spearman_within_metro.csv", index=False)
    print("\nWithin-metro Spearman correlations (metro means removed):")
    print(t.pivot(index="feature", columns="outcome", values="spearman_rho").round(3).to_string())
    return t


def hhi_quartiles(df):
    d = complete(df, "resilience", ["hhi"] + [])
    d = d.dropna(subset=["real_chg_2022_23"]).copy()
    d["hhi_quartile"] = d.groupby("metro")["hhi"].transform(
        lambda s: pd.qcut(s.rank(method="first"), 4, labels=[1, 2, 3, 4]).astype(int))
    g = d.groupby("hhi_quartile").agg(n=("zip", "size"), hhi_mean=("hhi", "mean"),
                                       resilience_mean=("resilience", "mean"),
                                       real_chg_2022_23_mean=("real_chg_2022_23", "mean")).round(4)
    g.to_csv(OUT / "hhi_quartiles.csv")
    print("\nOutcomes by job-concentration quartile (quartiles formed within each metro; 1 = most diverse):")
    print(g.to_string())
    kw = []
    for o in OUTCOMES:
        h, p = kruskal(*[x[o].values for _, x in d.groupby("hhi_quartile")])
        kw.append({"outcome": o, "H": h, "p_value": p, "n": len(d)})
        print(f"  Kruskal-Wallis on {o}: H={h:.2f}, p={p:.3f}")
    pd.DataFrame(kw).to_csv(OUT / "hhi_kruskal.csv", index=False)


def main():
    df = load_table()
    for fset in ("fundamentals", "all"):
        for target in OUTCOMES:
            ols_table(df, target, fset)
    vif_table(df, "all")
    spearman_table(df)
    hhi_quartiles(df)


if __name__ == "__main__":
    main()
