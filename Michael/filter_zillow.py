#!/usr/bin/env python3
"""Shrink the huge Zillow ZIP file to just the target ZIPs (same columns).
Usage: python3 filter_zillow.py ZILLOW.csv target_zips.txt zillow_target.csv
"""
import re
import sys

import pandas as pd

src, zips_file, out = sys.argv[1:4]
wanted = {re.sub(r"\D", "", ln.strip()).zfill(5) for ln in open(zips_file) if ln.strip()}

parts = []
for chunk in pd.read_csv(src, dtype={"RegionName": str}, chunksize=2000):
    z = chunk["RegionName"].map(lambda v: re.sub(r"\D", "", str(v)).zfill(5))
    parts.append(chunk[z.isin(wanted)])
df = pd.concat(parts)
df.to_csv(out, index=False)

found = {re.sub(r"\D", "", str(v)).zfill(5) for v in df["RegionName"]}
print(f"Kept {len(df)} rows; {len(wanted - found)} target ZIPs not in the file")
