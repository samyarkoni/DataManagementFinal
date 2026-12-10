# Database documentation

The project uses a SQLite database, `Data/project.db`, as the central store for the analysis. Every model and figure in `Kanishk/ziphousing/src` reads its data from the `modeling_table` view in this database through Python (`sqlite3` and `pandas.read_sql`). SQLite needs no server and no credentials.

## Tables and relationships

`zip_dim` is the parent table. Every other table has `zip` as its primary key and a foreign key back to `zip_dim(zip)`, so each ZIP has at most one row per table. `zhvi_monthly` has one row per ZIP per month.

```
                         zip_dim (zip PK, metro)
                                   |
   +-----------+-----------+-------+-------+-----------------+
   |           |           |               |                 |
outcomes    zoning       labor        demographics      zhvi_monthly
(zip PK)   (zip PK)     (zip PK)       (zip PK)       (zip, month PK)
```

| Table | Rows | Contents | Built from |
|---|---|---|---|
| `zip_dim` | 279 | Target ZIPs and their metro (NYC, Chicago, Philadelphia) | `Data/target_zips.txt` |
| `outcomes` | 271 | Resilience, 2022-23 real price change, pre-2020 volatility and growth, drawdown, data-quality flags | `Michael/outcome.csv` |
| `zoning` | 279 | `comm_res_ratio`, `mixed_use_share`, `ind_share`, `coverage` | `Data/clean/zoning_features.csv` |
| `labor` | 279 | `total_jobs`, `jobs_2019`, `hhi`, `job_cv` (LODES 2015-2019) | `Data/clean/labor_features.csv` |
| `demographics` | 277 | `population`, `median_income`, `renter_share`, `land_sqmi`, `pop_density` (ACS 2019) | `Data/clean/demographics.csv` |
| `zhvi_monthly` | 86,720 | Monthly CPI-adjusted home value per ZIP (2026-10 dollars), 2000-03 to 2026-10 | `Michael/zhvi_long.csv` |

The full `CREATE TABLE` statements are in `sql/schema.sql`.

### The `modeling_table` view

`modeling_table` joins `zip_dim` to the four feature tables with `LEFT JOIN`s on `zip`, so every target ZIP appears even when a table is missing it (the missing values are NULL). The definition is in `sql/modeling_table.sql`. The model sample is the 258 ZIPs in this view that have every outcome and feature (NYC 164, Chicago 49, Philadelphia 45).

## Setup and access

No credentials are needed to use the committed database. To open it:

```
python -c "import sqlite3; print(sqlite3.connect('Data/project.db').execute('SELECT COUNT(*) FROM modeling_table').fetchone())"
```

or open `Data/project.db` in any SQLite client (for example DB Browser for SQLite, or the `sqlite3` command line).

To rebuild the database from the committed cleaned files:

```
python Sam/Database/build_db.py
```

This recreates `Data/project.db` from scratch, rewrites `sql/schema.sql` and `sql/modeling_table.sql`, checks which ZIPs each table is missing (`Data/clean/coverage_report.txt`), and exports `Data/clean/modeling_table.csv` (complete cases) and `modeling_table_all.csv`.

Only the Census ACS download (`Sam/Demographics/pull_acs.py`) needs a key. It is free from https://api.census.gov/data/key_signup.html. Put it in a file called `.env` in the repo root as `CENSUS_API_KEY=your_key`. The `.env` file is ignored by git and is not part of the repo. The cleaned ACS output is already committed, so you do not need the key to reproduce the analysis.

## Representative queries

All queries are in `sql/analysis_queries.sql` and `sql/summary_queries.sql`. `Sam/Database/db_queries.py` runs them from Python, prints the results and saves them to `Data/clean/query_results/`.

| Query | What it shows | SQL features |
|---|---|---|
| q1 metro summary | Sample size and averages of outcomes, jobs, income and zoning by metro | Four-way JOIN, GROUP BY, AVG |
| q2 top 5 per metro | Five most resilient ZIPs in each metro | CTE, `RANK() OVER (PARTITION BY ...)` |
| q3 HHI quartiles | Whether job concentration lines up with resilience | CTE, `NTILE(4) OVER (PARTITION BY metro ...)` |
| q4 gap vs metro average | ZIPs furthest below their metro's mean resilience | `AVG() OVER (PARTITION BY ...)` |
| q5 resilience recomputed | Recomputes each ZIP's worst real drawdown from `zhvi_monthly` with a running-maximum window and compares it to the pipeline's value | `MAX() OVER (... ROWS UNBOUNDED PRECEDING)`, named parameters |
| q6 completeness | How many ZIPs are in each table and in the final sample, by metro | Multiple LEFT JOINs, conditional aggregation |

Query 5 acts as a cross-check between the database and Michael's Python pipeline. Across all 270 ZIPs with a resilience value (10038 has only one month of Zillow data), the SQL result and the pipeline's `resilience` agree to six decimal places (largest difference 0.000000).

## Python integration

| Script | How it uses the database |
|---|---|
| `Kanishk/ziphousing/src/paths.py` | `load_table()` runs `SELECT * FROM modeling_table` against `Data/project.db`; `query_db()` runs any SQL query. Every model, plot and OLS script loads its data through it |
| `Kanishk/ziphousing/src/plot_timeseries.py` | Reads monthly prices from `zhvi_monthly` |
| `Sam/Database/build_db.py` | Creates the tables and view, loads the cleaned CSVs, checks coverage with set operations, and runs the summary queries |
| `Sam/Database/db_queries.py` | Runs the representative queries with `pandas.read_sql` and named parameters |
| `Sam/Clustering/cluster.py` | Clusters the ZIPs in `modeling_table.csv` (the export of the same view) |
