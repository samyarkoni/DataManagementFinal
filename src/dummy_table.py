"""Make a FAKE modeling table so the modeling/plot scripts can be tested before
Samuel's real SQL export exists. NEVER commit or report results from this file.

Writes data/clean/modeling_table.csv  ->  rename/delete once the real one arrives.
Run from the repo root:  python src/dummy_table.py
"""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
rng = np.random.RandomState(0)
rows = []
for metro, n, base in [("NYC", 160, 0.02), ("Chicago", 50, 0.00), ("Philadelphia", 45, -0.01)]:
    d = pd.DataFrame({
        "zip": [f"{rng.randint(1000, 99999):05d}" for _ in range(n)],
        "metro": metro,
        "comm_res_ratio": rng.gamma(2, 0.15, n),
        "mixed_use_share": rng.beta(2, 12, n),
        "ind_share": rng.beta(1.5, 15, n),
        "hhi": rng.uniform(0.08, 0.3, n),
        "job_cv": rng.uniform(0.02, 0.2, n),
        "total_jobs": rng.lognormal(8.5, 1, n),
        "median_income": rng.normal(75000, 25000, n).clip(25000),
        "renter_share": rng.beta(4, 4, n),
        "pop_density": rng.lognormal(9, 0.8, n),
        "pre_vol": rng.uniform(0.002, 0.012, n),
        "pre_growth": rng.normal(0.03, 0.04, n),
    })
    d["resilience"] = (base + 0.04 * d["median_income"] / 75000 - 0.3 * d["hhi"]
                       - 0.05 * d["comm_res_ratio"] + rng.normal(0, 0.03, n))
    rows.append(d)
out = pd.concat(rows, ignore_index=True)
path = ROOT / "data/clean/modeling_table.csv"
out.to_csv(path, index=False)
print("FAKE data written to", path, out.shape)
