CREATE TABLE "zip_dim" (
  "zip" TEXT NOT NULL,
  "metro" TEXT,
  PRIMARY KEY ("zip")
);

CREATE TABLE "outcomes" (
  "zip" TEXT NOT NULL REFERENCES zip_dim(zip),
  "city" TEXT,
  "state" TEXT,
  "county" TEXT,
  "pre_vol" REAL,
  "pre_growth" REAL,
  "real_chg_2022_23" REAL,
  "max_drawdown" REAL,
  "resilience" REAL,
  "recovery_months" REAL,
  "real_zhvi_latest" REAL,
  "stale" INTEGER,
  "n_interpolated" INTEGER,
  "n_ffilled" INTEGER,
  "n_trailing_unfilled" INTEGER,
  "n_leading_missing" INTEGER,
  PRIMARY KEY ("zip")
);

CREATE TABLE "zoning" (
  "zip" TEXT NOT NULL REFERENCES zip_dim(zip),
  "comm_res_ratio" REAL,
  "mixed_use_share" REAL,
  "ind_share" REAL,
  "coverage" REAL,
  PRIMARY KEY ("zip")
);

CREATE TABLE "labor" (
  "zip" TEXT NOT NULL REFERENCES zip_dim(zip),
  "total_jobs" REAL,
  "jobs_2019" INTEGER,
  "hhi" REAL,
  "job_cv" REAL,
  PRIMARY KEY ("zip")
);

CREATE TABLE "demographics" (
  "zip" TEXT NOT NULL REFERENCES zip_dim(zip),
  "population" REAL,
  "median_income" REAL,
  "renter_share" REAL,
  "land_sqmi" REAL,
  "pop_density" REAL,
  PRIMARY KEY ("zip")
);

CREATE TABLE "zhvi_monthly" (
  "zip" TEXT NOT NULL REFERENCES zip_dim(zip),
  "month" TEXT,
  "real_zhvi" REAL,
  PRIMARY KEY ("zip", "month")
);
