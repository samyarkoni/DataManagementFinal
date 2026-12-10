Michael: housing outcome (Zillow ZHVI + FRED CPI)
==================================================

Files
  outcome_pipeline.py   builds outcome.csv (one row per ZIP) and zhvi_long.csv
                        (monthly real ZHVI per ZIP) from the Zillow and CPI files
  filter_zillow.py      shrinks the huge Zillow ZIP file to the target ZIPs
  target_zips.txt       not in this folder; copy ../Data/target_zips.txt here (279 target ZIPs)
  outcome.csv           271 ZIPs; zip is a zero-padded string (read with dtype={'zip': str})
  zhvi_long.csv         zip, month (YYYY-MM), real_zhvi (2026-10 dollars); 86,720 rows

Inputs
  Zillow: Zip_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv (ZIP-level ZHVI, smoothed, seasonally adjusted)
  FRED:   CPIAUCSL.csv (full series from 1947; 2025-10 is blank and is interpolated)

Exact commands used (run from this folder)
  1. python filter_zillow.py Zip_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv target_zips.txt zillow_target.csv
  2. python outcome_pipeline.py zillow_target.csv CPIAUCSL.csv outcome.csv --zips-file target_zips.txt --shock-start 2020-01 --shock-end 2026-10

  zhvi_long.csv is written next to outcome.csv by the same command.
  --max-ffill defaults to 3 (forward-fill at most 3 trailing months).

Cleaning
  - ZIPs: regex strips non-digits, trailing ".0" and "-1234", then zero-pads to 5 digits
  - City / Metro / County: whitespace collapsed, stray quotes and punctuation trimmed
  - Gaps: 1 CPI value and 41 ZHVI values interpolated; 0 forward-filled; 0 stale ZIPs
  - Prices deflated by CPI into 2026-10 dollars
  - Months before a ZIP's first observation are left blank, not back-filled
    (22 ZIPs start after 2000; 7 of them have no pre-period metrics)

Outcome definitions (all on real ZHVI)
  pre_vol           std of monthly % change, 2017-01 to 2019-12
  pre_growth        real ZHVI 2019-12 / 2016-12 - 1
  real_chg_2022_23  real ZHVI 2023-06 / 2022-06 - 1 (the agreed rate-shock outcome)
  max_drawdown      worst peak-to-trough % decline within 2020-01 to 2026-10
  resilience        1 + max_drawdown (1.0 = never fell in real terms; lower = less resilient)
  recovery_months   months from the trough until the prior peak is regained;
                    blank if not regained (248 of 271), so do not use it as a model target

Target ZIPs not in the Zillow file (8, so absent from outcome.csv)
  10474, 10475, 11359, 11371, 11430, 11697 (NYC)
  19108, 19112 (Philadelphia)

Note: the target ZIP list lives at Data/target_zips.txt in the repo. Copy it into this folder before running the two commands above.