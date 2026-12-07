CREATE VIEW modeling_table AS
SELECT
  z.zip,
  z.metro,
  o."city",
  o."state",
  o."county",
  o."pre_vol",
  o."pre_growth",
  o."real_chg_2022_23",
  o."max_drawdown",
  o."resilience",
  o."recovery_months",
  o."real_zhvi_latest",
  o."stale",
  o."n_interpolated",
  o."n_ffilled",
  o."n_trailing_unfilled",
  o."n_leading_missing",
  zn."comm_res_ratio",
  zn."mixed_use_share",
  zn."ind_share",
  zn."coverage",
  l."total_jobs",
  l."jobs_2019",
  l."hhi",
  l."job_cv",
  d."population",
  d."median_income",
  d."renter_share",
  d."land_sqmi",
  d."pop_density"
FROM zip_dim z
LEFT JOIN outcomes o ON o.zip = z.zip
LEFT JOIN zoning zn ON zn.zip = z.zip
LEFT JOIN labor l ON l.zip = z.zip
LEFT JOIN demographics d ON d.zip = z.zip;
