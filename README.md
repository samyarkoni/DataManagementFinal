# Predicting Housing Price Resilience During Inflation

CS 210 (Data Management for Data Science) final project. Michael Su, Samuel Yarkoni, Kanishk.

Question: do pre-2020 zoning mix, job concentration and neighborhood demographics help explain which ZIP codes held their inflation-adjusted home values best? Unit of analysis is the ZIP/ZCTA across NYC, Chicago and Philadelphia (279 target ZIPs, 258 with complete data).

## Who did what

| Person | Folder | Work |
|---|---|---|
| Michael | `Michael/` | Zillow ZHVI cleaning, CPI deflation, outcome variables (`resilience`, `real_chg_2022_23`, `pre_vol`, `pre_growth`), monthly price table |
| Samuel | `Sam/`, `sql/`, `Data/` | LODES job data, ACS demographics, SQLite database, SQL queries, clustering |
| Kanishk | `Kanishk/ziphousing/` | Zoning features (NYC PLUTO, Chicago and Philadelphia zoning polygons), tree and linear models, OLS, EDA figures |

## Data sources

- Zillow Home Value Index, ZIP level (smoothed, seasonally adjusted); FRED CPIAUCSL
- LODES WAC 2015-2019 (NY, IL, PA) with block-to-ZCTA crosswalk
- ACS 2019 5-year; Census Gazetteer 2019 (land area)
- NYC PLUTO; City of Chicago and OpenDataPhilly zoning districts; Census ZCTA polygons

Raw downloads that are large or re-downloadable are not committed (`data/raw/` is ignored in `Kanishk/ziphousing`).

## Rerun order

Run from the repo root unless noted. Requires Python 3 with pandas, numpy, scikit-learn, scipy, statsmodels, matplotlib, geopandas.

1. Outcomes (Michael): see `Michael/README.txt` for the exact commands. Produces `Michael/outcome.csv` and `Michael/zhvi_long.csv`.
2. Zoning features (Kanishk, from `Kanishk/ziphousing`): `python src/download_data.py`, `python src/zoning_nyc.py`, `python src/zoning_overlay.py`. Produces `data/clean/zoning_features.csv` (copy in `Data/clean/`).
3. Jobs and demographics (Samuel): `python Sam/Employment/pull_lodes.py`, `python Sam/Demographics/pull_acs.py`.
4. Database and merged table (Samuel): `python Sam/Database/build_db.py`. Produces `Data/project.db`, `Data/clean/modeling_table.csv` (258 complete ZIPs), `modeling_table_all.csv` (279), and `sql/`.
5. Clustering (Samuel): `python Sam/Clustering/cluster.py`, then with `--within-metro` and `--no-price-history`. Example look-alike query: `--lookup 10027 -n 5`.
6. Models and figures (Kanishk, from `Kanishk/ziphousing`): `powershell -ExecutionPolicy Bypass -File .\run_analysis.ps1`. Outputs go to `Kanishk/ziphousing/outputs/`. For the price-path figure also run `python src/plot_timeseries.py`.

## Database

`Data/project.db` (SQLite) has tables `zip_dim`, `zoning`, `labor`, `demographics`, `outcomes`, `zhvi_monthly` and a view `modeling_table` that joins them by ZIP. Queries are in `sql/summary_queries.sql`.

## Known limitations

- NYC zoning is measured from actual land use (PLUTO); Chicago and Philadelphia use permitted zoning. Models use metro fixed effects or within-metro demeaning.
- Chicago and Philadelphia zoning files are recent snapshots, not 2019.
- Six Chicago Loop ZIPs have no residential zoning, so `comm_res_ratio` is undefined and they drop out of the complete-case sample.
- Eight target ZIPs are not in the Zillow file; a few more lack 2017-19 prices or 2019 ACS data.
- Results are associations, not causal effects. Zoning, density and rental share are strongly related.

## Tools

We used Claude (Anthropic) to help write and debug parts of the code and to help draft and edit reports. We reviewed everything and take responsibility for it.
