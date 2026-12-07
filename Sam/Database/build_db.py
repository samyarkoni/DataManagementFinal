"""
Build the project's SQLite database, check ZIP coverage with sets, create the
modeling_table view with SQL JOINs, run the summary queries and export the
merged table for everyone.

Run (after target_zips.txt and the teammates' CSVs are in the project):
    python3 "Sam/Database/build_db.py"

Inputs (found anywhere in the project, Data/clean first):
  target_zips.txt          Kanishk   (required) one ZIP per line, optionally 'zip,metro'
  demographics.csv         Samuel    (Sam/Demographics/pull_acs.py)
  labor_features.csv       Samuel    (Sam/Employment/pull_lodes.py)
  zoning_features.csv      Kanishk
  outcome.csv              Michael   one row per ZIP
  zhvi_long.csv / zhvi_monthly.csv   Michael (optional) monthly long ZHVI
Missing inputs are skipped with a warning, so this can be rerun as files arrive.

Outputs
  Data/project.db                  SQLite database
  sql/schema.sql                   CREATE TABLE statements
  sql/modeling_table.sql           the view definition
  sql/summary_queries.sql          GROUP BY / quartile queries
  Data/clean/coverage_report.txt   which target ZIPs each table is missing
  Data/clean/summary_queries.txt   query results
  Data/clean/modeling_table_all.csv  every target ZIP (blanks where a table has no row)
  Data/clean/modeling_table.csv      complete cases only -> what the models use
"""
import sqlite3
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import ROOT, DATA, CLEAN, find_file, load_targets, read_zip_csv  # noqa: E402

DB = DATA / "project.db"
SQL_DIR = ROOT / "sql"
SQL_DIR.mkdir(exist_ok=True)

# table name -> candidate file names, in the order they appear in the view
TABLES = {
    "outcomes": ["outcome.csv", "outcomes.csv"],
    "zoning": ["zoning_features.csv"],
    "labor": ["labor_features.csv"],
    "demographics": ["demographics.csv"],
}
ZHVI_FILES = ["zhvi_long.csv", "zhvi_monthly.csv", "zhvi_real_long.csv"]

# column order agreed in the team summary; anything else is appended after
CONTRACT = ["zip", "metro", "resilience", "real_chg_2022_23",
            "comm_res_ratio", "mixed_use_share", "ind_share",
            "hhi", "job_cv", "total_jobs",
            "median_income", "renter_share", "pop_density",
            "pre_vol", "pre_growth"]
OUTCOMES = ["resilience", "real_chg_2022_23"]
FEATURES = ["comm_res_ratio", "mixed_use_share", "ind_share", "hhi", "job_cv",
            "total_jobs", "median_income", "renter_share", "pop_density",
            "pre_vol", "pre_growth"]


def q(name):
    return '"' + name.replace('"', '""') + '"'


def sql_type(s):
    if pd.api.types.is_bool_dtype(s) or pd.api.types.is_integer_dtype(s):
        return "INTEGER"
    if pd.api.types.is_float_dtype(s):
        return "REAL"
    return "TEXT"


def create_and_load(con, name, df, pk, schema):
    cols = []
    for c in df.columns:
        line = f"  {q(c)} {sql_type(df[c])}"
        if c == "zip":
            line += " NOT NULL"
            if name != "zip_dim":
                line += " REFERENCES zip_dim(zip)"
        cols.append(line)
    if pk:
        cols.append(f"  PRIMARY KEY ({', '.join(q(c) for c in pk)})")
    ddl = f"CREATE TABLE {q(name)} (\n" + ",\n".join(cols) + "\n);"
    con.execute(f"DROP TABLE IF EXISTS {q(name)}")
    con.execute(ddl)
    schema.append(ddl)
    rows = df.astype(object).where(df.notna(), None).values.tolist()
    rows = [[int(v) if isinstance(v, bool) else v for v in r] for r in rows]
    con.executemany(f"INSERT INTO {q(name)} VALUES ({','.join('?' * len(df.columns))})", rows)


def main():
    targets = load_targets(required=True)
    target_set = set(targets["zip"])

    DB.unlink(missing_ok=True)          # rebuild from scratch so reruns never hit stale FKs
    con = sqlite3.connect(DB)
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("DROP VIEW IF EXISTS modeling_table")
    schema = []
    create_and_load(con, "zip_dim", targets[["zip", "metro"]], ["zip"], schema)

    report = [f"Target ZIPs: {len(target_set)}", ""]
    loaded = {}
    for name, files in TABLES.items():
        path = find_file(*files)
        if path is None:
            msg = f"[{name}] no file found ({' / '.join(files)}) -> skipped"
            print(msg)
            report.append(msg)
            continue
        df = read_zip_csv(path)
        have = set(df["zip"])
        missing = sorted(target_set - have)                     # set difference
        msg = (f"[{name}] {path.relative_to(ROOT)}: {len(df):,} rows, "
               f"{len(target_set & have)}/{len(target_set)} target ZIPs present, "
               f"{len(missing)} missing")
        print(msg)
        report.append(msg)
        if missing:
            report.append("    missing: " + ", ".join(missing))
        df = df[df["zip"].isin(target_set)].drop(columns=["metro"], errors="ignore")
        if df["zip"].duplicated().any():
            n = df["zip"].duplicated().sum()
            print(f"    warning: {n} duplicate ZIP rows in {name}; keeping the first")
            df = df.drop_duplicates("zip")
        create_and_load(con, name, df, ["zip"], schema)
        loaded[name] = (df, have)

    zpath = find_file(*ZHVI_FILES)
    if zpath is not None:
        z = read_zip_csv(zpath)
        z = z[z["zip"].isin(target_set)].drop(columns=["metro"], errors="ignore")
        datecol = next((c for c in z.columns if c.lower() in ("date", "month", "period")), None)
        pk = ["zip", datecol] if datecol and not z.duplicated(["zip", datecol]).any() else None
        create_and_load(con, "zhvi_monthly", z, pk, schema)
        print(f"[zhvi_monthly] {zpath.relative_to(ROOT)}: {len(z):,} rows for target ZIPs")
    else:
        print("[zhvi_monthly] no monthly ZHVI file found -> skipped (optional)")

    # ---- set logic across all tables ---------------------------------------
    if loaded:
        in_all = set.intersection(target_set, *[h for _, h in loaded.values()])
        in_none = target_set - set.union(*[h for _, h in loaded.values()])
        report += ["", f"Target ZIPs present in every loaded table: {len(in_all)}",
                   f"Target ZIPs in no table at all: {len(in_none)}"
                   + (f" ({', '.join(sorted(in_none))})" if in_none else "")]
        print(report[-2]); print(report[-1])
    (CLEAN / "coverage_report.txt").write_text("\n".join(report) + "\n")

    # ---- modeling_table view -------------------------------------------------
    alias = {"outcomes": "o", "zoning": "zn", "labor": "l", "demographics": "d"}
    select, used = ["z.zip", "z.metro"], {"zip", "metro"}
    joins = []
    for name, (df, _) in loaded.items():
        a = alias[name]
        joins.append(f"LEFT JOIN {name} {a} ON {a}.zip = z.zip")
        for c in df.columns:
            if c in used:
                continue
            select.append(f"{a}.{q(c)}")
            used.add(c)
    view = ("CREATE VIEW modeling_table AS\nSELECT\n  " + ",\n  ".join(select)
            + "\nFROM zip_dim z\n" + "\n".join(joins) + ";")
    con.execute(view)
    con.commit()
    (SQL_DIR / "schema.sql").write_text("\n\n".join(schema) + "\n")
    (SQL_DIR / "modeling_table.sql").write_text(view + "\n")

    # ---- summary queries -------------------------------------------------------
    cols = set(pd.read_sql("SELECT * FROM modeling_table LIMIT 0", con).columns)
    queries = {}
    agg = [f"ROUND(AVG({c}), 4) AS avg_{c}" for c in
           ["resilience", "real_chg_2022_23", "hhi", "median_income", "comm_res_ratio"] if c in cols]
    queries["ZIPs and averages by metro"] = (
        "SELECT metro, COUNT(*) AS n_zips" + "".join(", " + a for a in agg)
        + "\nFROM modeling_table\nGROUP BY metro\nORDER BY metro;")
    if {"hhi", "resilience"} <= cols:
        extra = ", ROUND(AVG(real_chg_2022_23), 4) AS avg_real_chg_2022_23" \
            if "real_chg_2022_23" in cols else ""
        for label, part in [("all ZIPs pooled", ""), ("within metro", "PARTITION BY metro ")]:
            queries[f"Average resilience by HHI quartile ({label})"] = (
                "WITH q AS (\n  SELECT *, NTILE(4) OVER (" + part + "ORDER BY hhi) AS hhi_quartile\n"
                "  FROM modeling_table\n  WHERE hhi IS NOT NULL AND resilience IS NOT NULL\n)\n"
                "SELECT hhi_quartile, COUNT(*) AS n_zips,\n"
                "       ROUND(MIN(hhi), 4) AS hhi_min, ROUND(MAX(hhi), 4) AS hhi_max,\n"
                "       ROUND(AVG(resilience), 4) AS avg_resilience" + extra + "\n"
                "FROM q\nGROUP BY hhi_quartile\nORDER BY hhi_quartile;")
    if "resilience" in cols:
        queries["Top 5 most resilient ZIPs per metro (window function)"] = (
            "WITH r AS (SELECT metro, zip, resilience,\n"
            "  RANK() OVER (PARTITION BY metro ORDER BY resilience DESC) AS rk\n"
            "  FROM modeling_table WHERE resilience IS NOT NULL)\n"
            "SELECT * FROM r WHERE rk <= 5 ORDER BY metro, rk;")
    out, sql_text = [], []
    for title, sql in queries.items():
        res = pd.read_sql(sql, con)
        out += [f"-- {title}", res.to_string(index=False), ""]
        sql_text += [f"-- {title}", sql, ""]
        print(f"\n{title}\n{res.to_string(index=False)}")
    (CLEAN / "summary_queries.txt").write_text("\n".join(out))
    (SQL_DIR / "summary_queries.sql").write_text("\n".join(sql_text))

    # ---- export ------------------------------------------------------------------
    mt = pd.read_sql("SELECT * FROM modeling_table", con)
    con.close()
    mt = mt[[c for c in CONTRACT if c in mt.columns] + [c for c in mt.columns if c not in CONTRACT]]
    mt.to_csv(CLEAN / "modeling_table_all.csv", index=False)
    need = [c for c in OUTCOMES + FEATURES if c in mt.columns]
    complete = mt.dropna(subset=need)
    complete.to_csv(CLEAN / "modeling_table.csv", index=False)

    absent = [c for c in CONTRACT if c not in mt.columns]
    print(f"\nmodeling_table_all.csv: {len(mt)} rows | modeling_table.csv (complete cases): "
          f"{len(complete)} rows {complete['metro'].value_counts().to_dict()}")
    if absent:
        print("Columns from the team contract not present yet: " + ", ".join(absent))
    print(f"Database: {DB.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
