# Predicting Housing Price Resilience During Inflation

CS 210 (Data Management for Data Science) final project. Michael Su, Samuel Yarkoni, Kanishk Sharma.

**Question.** Which ZIP codes held their inflation-adjusted home values best, and do pre-2020 zoning mix, job concentration and neighborhood demographics help explain it? The unit is the ZIP/ZCTA in three metros (NYC, Chicago, Philadelphia): 279 target ZIPs, 258 with complete data.

**Two outcomes** (both measured on CPI-adjusted Zillow home values, in 2026-10 dollars):
- `resilience` = 1 plus the worst peak-to-trough real drop between 2020-01 and 2026-10 (higher means more resilient).
- `real_chg_2022_23` = real change in home value from 2022-06 to 2023-06.

**Predictors** are measured before 2020: zoning mix, LODES jobs (concentration and variability), ACS 2019 demographics, and 2017-19 price volatility and growth.

## Repository layout

| Path | What is in it |
|---|---|
| `Data/project.db` | The SQLite database (tables and the `modeling_table` view). See `docs/DATABASE.md` |
| `Data/clean/` | Cleaned feature tables, the merged modeling table, clustering outputs, query results |
| `Data/raw/` | Small raw inputs (ACS, Gazetteer, LODES by ZCTA) |
| `Michael/` | Zillow and CPI cleaning, outcome variables, monthly price table (`README.txt` has exact commands) |
| `Sam/` | LODES and ACS pulls, database build, SQL query runner, clustering |
| `Kanishk/ziphousing/` | Zoning pipelines, models (tree, linear, OLS), EDA, figures in `outputs/` |
| `sql/` | Schema, view definition and queries (`schema.sql`, `modeling_table.sql`, `summary_queries.sql`, `analysis_queries.sql`) |
| `docs/` | Database documentation |
| `requirements.txt` | Python dependencies |

## How to run it

Tested with Python 3.13. The cleaned inputs and the database are committed, so you can reproduce all results without downloading anything.

**1. Set up.** From the repo root:

```
python -m pip install -r requirements.txt
```

**2. Rebuild the database (optional, the committed one is current).**

```
python Sam/Database/build_db.py
```

**3. Run the database queries.** Prints results and saves them to `Data/clean/query_results/`:

```
python Sam/Database/db_queries.py
```

**4. Run clustering.**

```
python Sam/Clustering/cluster.py
python Sam/Clustering/cluster.py --within-metro
python Sam/Clustering/cluster.py --no-price-history
python Sam/Clustering/cluster.py --lookup 10027 -n 5
```

**5. Run the models and figures.** From `Kanishk/ziphousing` (every script reads the database). On Windows PowerShell:

```
cd Kanishk\ziphousing
powershell -ExecutionPolicy Bypass -File .\run_analysis.ps1
```

On macOS or Linux, run the same scripts one by one from `Kanishk/ziphousing`:

```
python src/eda_outcomes.py
python src/plot_zoning_eda.py resilience
python src/plot_zoning_eda.py real_chg_2022_23
python src/plot_timeseries.py
python src/analysis_ols.py
python src/model_linear.py
python src/model_tree.py --all
python src/check_leakage.py
```

The tree models take about 3 minutes. Results go to `Kanishk/ziphousing/outputs/`. Tree-model numbers can vary slightly between machines and library versions.

## Rebuilding the inputs from scratch

You do not need this to reproduce the results. It documents where the data came from.

| Step | Command | Source | Notes |
|---|---|---|---|
| Home values | see `Michael/README.txt` | Zillow Research data page, ZHVI ZIP-level file (`Zip_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv`), https://www.zillow.com/research/data/ | Large file, not committed. Download it, then run the two commands in `Michael/README.txt` |
| Inflation | same | FRED series CPIAUCSL, https://fred.stlouisfed.org/series/CPIAUCSL | Download as CSV |
| Jobs | `python Sam/Employment/pull_lodes.py` | Census LODES8 WAC 2015-2019 for NY, IL, PA, with the block-to-ZCTA crosswalk, https://lehd.ces.census.gov/data/ | No key needed. Downloads about 60 MB |
| Demographics | `python Sam/Demographics/pull_acs.py` | Census ACS 2019 5-year API, and the 2019 Census Gazetteer for land area | Writes all US ZCTAs to `Data/clean/demographics.csv`; the database build keeps only the target ZIPs. Needs a free API key from https://api.census.gov/data/key_signup.html. Put `CENSUS_API_KEY=your_key` in a `.env` file in the repo root (not committed) |
| NYC zoning | `python src/zoning_nyc.py` from `Kanishk/ziphousing` | NYC Dept of City Planning PLUTO CSV, saved as `data/raw/nyc/pluto*.csv` | Actual land use per tax lot |
| Chicago and Philadelphia zoning | `python src/download_data.py`, then `python src/zoning_overlay.py` | City of Chicago Data Portal "Zoning Districts" (`dj47-wfun`), OpenDataPhilly "Zoning Base Districts", Census ZCTA polygons | If the download helper fails, save the GeoJSON files by hand as `data/raw/chicago/zoning.geojson` and `data/raw/philly/zoning.geojson`. Details in `Kanishk/ziphousing/docs/zoning_data_dictionary.md` |

The target ZIP list is `Data/target_zips.txt`.

## Key results (see the report for the full discussion)

- Pre-2020 price volatility is the strongest predictor of resilience. Zoning mix and job concentration alone explain much less.
- Job concentration (HHI) shows no relationship with resilience in the OLS, the models, or the quartile queries.
- Denser, more commercial and mixed-use ZIPs were less resilient within each city. This is an association confounded with density and rental share, not a causal effect.
- Linear models transfer across cities better than tree models.

## Known limitations

- NYC zoning is measured from actual land use (PLUTO); Chicago and Philadelphia use permitted zoning. Models use metro fixed effects or within-metro demeaning.
- Chicago and Philadelphia zoning files are recent snapshots, not 2019.
- Six downtown Chicago ZIPs have no residential zoning, so `comm_res_ratio` is undefined. Five of them drop out of the complete-case sample (the sixth, 60603, also lacks 2017-19 prices).
- Eight target ZIPs are not in the Zillow file; a few more lack 2017-19 prices or 2019 ACS data.
- ACS 2019 uses the older (2010) ZCTA definitions, while the LODES crosswalk and zoning polygons use 2020 ZCTAs, so a few ZIPs (for example 11249) are missing from the ACS table.
- Within-metro validation subtracts each metro's mean before cross-validation. `src/check_leakage.py` repeats it with means from the training folds only; R-squared changes by 0.008 at most (`outputs/leakage_check.csv`).
- Results are associations, not causal effects. Zoning, density and rental share are strongly related.

YOUTUBE VIDEO: https://www.youtube.com/watch?v=mr1nYy1-sMY
