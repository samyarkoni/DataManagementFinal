# Zoning and land-use features (`data/clean/zoning_features.csv`)

One row per ZIP (ZCTA) in the three study metros. Built by `src/zoning_nyc.py` and `src/zoning_overlay.py`.

| Column | Meaning | How it is computed |
|---|---|---|
| `zip` | 5-digit ZCTA as a zero-padded string | Join key for every table |
| `metro` | NYC, Chicago or Philadelphia | Set per city script |
| `comm_res_ratio` | Commercial land area / residential land area | Sum of area in "commercial" categories over area in "residential" categories, per ZIP |
| `mixed_use_share` | Share of land in mixed-use categories | Mixed-use area / total zoned (or lot) area |
| `ind_share` | Share of land in industrial categories | Industrial area / total zoned (or lot) area |
| `coverage` | Fraction of the ZIP covered by zoning polygons | Zoned area / ZCTA land area. NYC is set to 1.0 because PLUTO is keyed by ZIP. ZIPs below the cutoff (0.7) are dropped because they straddle the city boundary |

## Sources

| City | Source | Type of information | Vintage |
|---|---|---|---|
| NYC | NYC Dept of City Planning PLUTO (tax-lot CSV) | **Actual land use** per lot (codes 1-11) | PLUTO release in `data/raw/nyc` (25v1 unless an older release was used) |
| Chicago | City of Chicago Data Portal, "Boundaries - Zoning Districts (current)" (`dj47-wfun`) | **Permitted use** (zoning districts) | Current as of Nov 2026 |
| Philadelphia | OpenDataPhilly / City of Philadelphia, "Zoning Base Districts" | **Permitted use** (zoning districts) | Current version at download time (Dec 2026) |
| ZIP polygons | Census 2020 ZCTA cartographic boundary file (1:500,000) | Geometry | 2020 |

## Category mapping

- **NYC (PLUTO land use):** residential = codes 1, 2, 3; mixed = 4; commercial = 5; industrial = 6. Codes 7-11 (transport/utility, institutions, open space, parking, vacant) count only toward the total.
- **Chicago (zoning class prefix):** residential = RS, RT, RM, DR; commercial = B, C, DS; mixed = DX, DC; industrial = M, PMD; everything else (POS, PD, T) = other.
- **Philadelphia (zoning code prefix):** residential = RSD, RSA, RM; commercial = CMX, CA, ICMX; mixed = RMX, IRMX; industrial = I; everything else (SP-*) = other.
- Polygons are intersected with ZIP polygons in an equal-area projection (EPSG:5070), and areas are summed per ZIP and category.

## Caveats to state in the report

1. **NYC measures what is built; Chicago and Philadelphia measure what is allowed.** Levels are not comparable across cities, so models use metro fixed effects or within-metro (demeaned) features.
2. **Vintage differs by city,** and Chicago's zoning file is a recent snapshot rather than pre-2022. Zoning changes slowly, but this is a limitation.
3. **ZIPs are not neighborhoods.** ZCTAs are approximations of USPS ZIP areas, and ZIPs partly outside a city are dropped by the coverage rule.
4. **Category mappings are judgement calls.** Business districts in Chicago (B) and Philadelphia (CMX) often allow housing above ground-floor commercial, so "commercial" is an upper bound on commercial-only land.
5. **ZIPs with almost no residential land** have an undefined (infinite) commercial/residential ratio, which is stored as missing and dropped from models.
