-- ZIPs and averages by metro
SELECT metro, COUNT(*) AS n_zips, ROUND(AVG(resilience), 4) AS avg_resilience, ROUND(AVG(real_chg_2022_23), 4) AS avg_real_chg_2022_23, ROUND(AVG(hhi), 4) AS avg_hhi, ROUND(AVG(median_income), 4) AS avg_median_income, ROUND(AVG(comm_res_ratio), 4) AS avg_comm_res_ratio
FROM modeling_table
GROUP BY metro
ORDER BY metro;

-- Average resilience by HHI quartile (all ZIPs pooled)
WITH q AS (
  SELECT *, NTILE(4) OVER (ORDER BY hhi) AS hhi_quartile
  FROM modeling_table
  WHERE hhi IS NOT NULL AND resilience IS NOT NULL
)
SELECT hhi_quartile, COUNT(*) AS n_zips,
       ROUND(MIN(hhi), 4) AS hhi_min, ROUND(MAX(hhi), 4) AS hhi_max,
       ROUND(AVG(resilience), 4) AS avg_resilience, ROUND(AVG(real_chg_2022_23), 4) AS avg_real_chg_2022_23
FROM q
GROUP BY hhi_quartile
ORDER BY hhi_quartile;

-- Average resilience by HHI quartile (within metro)
WITH q AS (
  SELECT *, NTILE(4) OVER (PARTITION BY metro ORDER BY hhi) AS hhi_quartile
  FROM modeling_table
  WHERE hhi IS NOT NULL AND resilience IS NOT NULL
)
SELECT hhi_quartile, COUNT(*) AS n_zips,
       ROUND(MIN(hhi), 4) AS hhi_min, ROUND(MAX(hhi), 4) AS hhi_max,
       ROUND(AVG(resilience), 4) AS avg_resilience, ROUND(AVG(real_chg_2022_23), 4) AS avg_real_chg_2022_23
FROM q
GROUP BY hhi_quartile
ORDER BY hhi_quartile;

-- Top 5 most resilient ZIPs per metro (window function)
WITH r AS (SELECT metro, zip, resilience,
  RANK() OVER (PARTITION BY metro ORDER BY resilience DESC) AS rk
  FROM modeling_table WHERE resilience IS NOT NULL)
SELECT * FROM r WHERE rk <= 5 ORDER BY metro, rk;
