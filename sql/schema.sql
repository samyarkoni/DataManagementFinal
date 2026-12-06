CREATE TABLE "zip_dim" (
  "zip" TEXT NOT NULL,
  "metro" TEXT,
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
