-- ZIPs and averages by metro
SELECT metro, COUNT(*) AS n_zips, ROUND(AVG(hhi), 4) AS avg_hhi, ROUND(AVG(median_income), 4) AS avg_median_income, ROUND(AVG(comm_res_ratio), 4) AS avg_comm_res_ratio
FROM modeling_table
GROUP BY metro
ORDER BY metro;
