"""Runs the project's representative SQL queries against Data/project.db from Python.

Run (from the repo root):  python Sam/Database/db_queries.py

Each query is printed and saved as a CSV in Data/clean/query_results/.
The queries use joins, GROUP BY, window functions (RANK, NTILE, LAG-style running
maximum, AVG OVER) and CTEs, plus one parameterized query. The SQL itself is also
saved in sql/analysis_queries.sql so it can be run in any SQLite client.

Query 5 recomputes each ZIP's resilience directly from the monthly price table
(zhvi_monthly) with a running-maximum window function, and checks it against the
value in the outcomes table that Michael's Python pipeline produced. That is a
cross-check between the database and the pipeline.
"""
import sqlite3
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[2]
DB = REPO / "Data/project.db"
OUT = REPO / "Data/clean/query_results"
SQL_FILE = REPO / "sql/analysis_queries.sql"

SHOCK_START, SHOCK_END = "2020-01", "2026-10"     # same window as Michael's pipeline

QUERIES = {
    "q1_metro_summary": (
        "Join across all tables, grouped by metro: sample size and averages",
        """
SELECT z.metro,
       COUNT(*)                              AS n_zips,
       ROUND(AVG(o.resilience), 4)           AS avg_resilience,
       ROUND(AVG(o.real_chg_2022_23), 4)     AS avg_real_chg_2022_23,
       ROUND(AVG(l.hhi), 4)                  AS avg_hhi,
       ROUND(AVG(d.median_income), 0)        AS avg_median_income,
       ROUND(AVG(zn.mixed_use_share), 4)     AS avg_mixed_use_share
FROM zip_dim z
JOIN outcomes o      ON o.zip  = z.zip
JOIN labor l         ON l.zip  = z.zip
JOIN demographics d  ON d.zip  = z.zip
JOIN zoning zn       ON zn.zip = z.zip
GROUP BY z.metro
ORDER BY z.metro;
""", ()),

    "q2_top5_per_metro": (
        "Window function: five most resilient ZIPs in each metro",
        """
WITH r AS (
  SELECT metro, zip, city, resilience,
         RANK() OVER (PARTITION BY metro ORDER BY resilience DESC) AS rk
  FROM modeling_table
  WHERE resilience IS NOT NULL
)
SELECT * FROM r WHERE rk <= 5 ORDER BY metro, rk;
""", ()),

    "q3_resilience_by_hhi_quartile": (
        "NTILE within each metro: does job concentration (HHI) line up with resilience?",
        """
WITH q AS (
  SELECT metro, hhi, resilience, real_chg_2022_23,
         NTILE(4) OVER (PARTITION BY metro ORDER BY hhi) AS hhi_quartile
  FROM modeling_table
  WHERE hhi IS NOT NULL AND resilience IS NOT NULL
)
SELECT metro, hhi_quartile, COUNT(*) AS n_zips,
       ROUND(AVG(hhi), 3)              AS avg_hhi,
       ROUND(AVG(resilience), 3)       AS avg_resilience,
       ROUND(AVG(real_chg_2022_23), 3) AS avg_real_chg_2022_23
FROM q
GROUP BY metro, hhi_quartile
ORDER BY metro, hhi_quartile;
""", ()),

    "q4_gap_vs_metro_average": (
        "AVG() OVER a partition: ZIPs furthest below their metro's average resilience",
        """
WITH g AS (
  SELECT metro, zip, city, resilience,
         resilience - AVG(resilience) OVER (PARTITION BY metro) AS gap_vs_metro
  FROM modeling_table
  WHERE resilience IS NOT NULL
)
SELECT metro, zip, city, ROUND(resilience, 3) AS resilience, ROUND(gap_vs_metro, 3) AS gap_vs_metro
FROM g
ORDER BY gap_vs_metro
LIMIT 10;
""", ()),

    "q5_resilience_recomputed_in_sql": (
        "Running-maximum window over zhvi_monthly: recompute resilience in SQL and compare "
        "with the pipeline's value (parameterized by the shock window)",
        """
WITH w AS (
  SELECT zip, month, real_zhvi,
         MAX(real_zhvi) OVER (PARTITION BY zip ORDER BY month
                              ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running_peak
  FROM zhvi_monthly
  WHERE month BETWEEN :start AND :end
),
dd AS (
  SELECT zip, MIN(real_zhvi / running_peak - 1.0) AS max_drawdown_sql
  FROM w
  GROUP BY zip
)
SELECT o.zip, z.metro,
       ROUND(1.0 + dd.max_drawdown_sql, 6) AS resilience_sql,
       ROUND(o.resilience, 6)              AS resilience_pipeline,
       ROUND(ABS(1.0 + dd.max_drawdown_sql - o.resilience), 6) AS abs_diff
FROM dd
JOIN outcomes o ON o.zip = dd.zip
JOIN zip_dim z  ON z.zip = dd.zip
ORDER BY abs_diff DESC;
""", {"start": SHOCK_START, "end": SHOCK_END}),

    "q6_data_completeness": (
        "Which tables each ZIP appears in, and why ZIPs drop out of the model sample",
        """
SELECT z.metro,
       COUNT(*)                                   AS target_zips,
       SUM(o.zip IS NOT NULL)                     AS in_outcomes,
       SUM(zn.zip IS NOT NULL)                    AS in_zoning,
       SUM(l.zip IS NOT NULL)                     AS in_labor,
       SUM(d.zip IS NOT NULL)                     AS in_demographics,
       SUM(o.resilience IS NOT NULL AND o.pre_vol IS NOT NULL AND zn.comm_res_ratio IS NOT NULL
           AND l.hhi IS NOT NULL AND d.median_income IS NOT NULL AND d.pop_density IS NOT NULL
           AND o.real_chg_2022_23 IS NOT NULL)    AS complete_cases
FROM zip_dim z
LEFT JOIN outcomes o     ON o.zip  = z.zip
LEFT JOIN zoning zn      ON zn.zip = z.zip
LEFT JOIN labor l        ON l.zip  = z.zip
LEFT JOIN demographics d ON d.zip  = z.zip
GROUP BY z.metro
ORDER BY z.metro;
""", ()),
}


def main():
    if not DB.exists():
        raise SystemExit(f"{DB} not found. Build it first: python Sam/Database/build_db.py")
    OUT.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB)
    sql_text = []
    for name, (title, sql, params) in QUERIES.items():
        df = pd.read_sql(sql, con, params=params)
        df.to_csv(OUT / f"{name}.csv", index=False)
        print(f"\n=== {name}: {title}  ({len(df)} rows)")
        print(df.head(12).to_string(index=False))
        sql_text.append(f"-- {name}: {title}\n{sql.strip()}\n")
        if name == "q5_resilience_recomputed_in_sql":
            print(f"\nlargest difference between SQL and pipeline resilience: {df['abs_diff'].max():.6f} "
                  f"over {len(df)} ZIPs")
    con.close()
    SQL_FILE.write_text("-- Representative analysis queries (also run by Sam/Database/db_queries.py)\n"
                        "-- q5 uses named parameters :start and :end (the shock window, e.g. '2020-01' and '2026-10')\n\n"
                        + "\n".join(sql_text))
    print(f"\nSaved results to {OUT} and SQL to {SQL_FILE}")


if __name__ == "__main__":
    main()
