CREATE VIEW modeling_table AS
SELECT
  z.zip,
  z.metro,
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
LEFT JOIN zoning zn ON zn.zip = z.zip
LEFT JOIN labor l ON l.zip = z.zip
LEFT JOIN demographics d ON d.zip = z.zip;
