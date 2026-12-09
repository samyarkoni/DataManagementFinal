# Zoning and land-use features (`data/clean/zoning_features.csv`)

One row per ZIP (ZCTA) in the three study metros (NYC, Chicago, Philadelphia). Built by `src/zoning_nyc.py` and `src/zoning_overlay.py`.

| Column | Meaning | How it is computed |
|---|---|---|
| `zip` | 5-digit ZCTA as a zero-padded string | Join key for every table |
| `metro` | NYC, Chicago or Philadelphia | Set per city script |
| `comm_res_ratio` | Commercial land area / residential land area | Area in "commercial" categories divided by area in "residential" categories, per ZIP. Left blank when a ZIP has no residential land (for example the Chicago Loop) |
| `mixed_use_share` | Share of land in mixed-use categories | Mixed-use area / total zoned (or lot) area |
| `ind_share` | Share of land in industrial categories | Industrial area / total zoned (or lot) area |
| `coverage` | How much of the ZIP the zoning data covers | NYC: total lot area / ZCTA land area. Chicago and Philadelphia: zoned area / ZCTA land area |

## Which ZIPs are kept

ZIPs that only partly fall inside a city (suburban edges) are dropped using a coverage rule, with a different cutoff for each city:

| City | Rule |
|---|---|
| NYC | Keep ZIPs with at least 2 million sq ft of tax lots and `coverage` of at least 0.1 |
| Chicago | Keep ZIPs with `coverage` of at least 0.7 |
| Philadelphia | Keep ZIPs with `coverage` of at least 0.5 |

The Philadelphia cutoff is lower than Chicago's because a 0.7 cutoff kept only 30 ZIPs. The NYC cutoff is low on purpose: a stricter 0.4 cutoff wrongly dropped legitimate ZIPs such as 10023, 10463 and 11238.

For NYC, PLUTO is keyed by the postal ZIP on each lot, while the area in the denominator comes from Census ZCTAs. The two do not match exactly, so `coverage` can exceed 1 (10065 is 3.7). This does not affect the three zoning features, because they are ratios of lot areas. It only matters as a diagnostic.

## Sources

| City | Source | Type of information | Vintage |
|---|---|---|---|
| NYC | NYC Dept of City Planning PLUTO (tax-lot CSV) | **Actual land use** per lot (codes 1-11) | PLUTO release in `data/raw/nyc` (write the release name here before submitting, for example 25v1) |
| Chicago | City of Chicago Data Portal, "Boundaries - Zoning Districts (current)" (`dj47-wfun`) | **Permitted use** (zoning districts) | Current as of Nov 2026 |
| Philadelphia | OpenDataPhilly / City of Philadelphia, "Zoning Base Districts" | **Permitted use** (zoning districts) | Current version at download time (Dec 2026) |
| ZIP polygons | Census 2020 ZCTA cartographic boundary file (1:500,000) | Geometry | 2020 |

## Category mapping

- **NYC (PLUTO land use):** residential = codes 1, 2, 3; mixed = 4; commercial = 5; industrial = 6. Codes 7-11 (transport/utility, institutions, open space, parking, vacant) count only toward the total.
- **Chicago (zoning class prefix):** residential = RS, RT, RM, DR; commercial = B, C, DS; mixed = DX, DC; industrial = M, PMD; everything else (POS, PD, T) = other.
- **Philadelphia (zoning code prefix):** residential = RSD, RSA, RM, RTA; commercial = CMX, CA, ICMX; mixed = RMX, IRMX; industrial = I, IP; everything else (SP-*) = other.
- Polygons are intersected with ZIP polygons in an equal-area projection (EPSG:5070), and areas are summed per ZIP and category.

## Caveats to state in the report

1. **NYC measures what is built; Chicago and Philadelphia measure what is allowed.** Levels are not comparable across cities, so models use metro fixed effects or within-metro (demeaned) features.
2. **Vintage differs by city.** The Chicago and Philadelphia zoning files are recent snapshots, not 2019. Zoning changes slowly, but this is a limitation.
3. **ZIPs are not neighborhoods.** ZCTAs approximate USPS ZIP areas, and ZIPs partly outside a city are dropped by the coverage rule.
4. **Category mappings are judgement calls.** Business districts in Chicago (B) and Philadelphia (CMX) often allow housing above ground-floor commercial, so "commercial" is an upper bound on commercial-only land. Philadelphia `mixed_use_share` is near zero by construction, because CMX is mapped to commercial.
5. **ZIPs with no residential land** have an undefined commercial/residential ratio, which is stored as blank. Six downtown Chicago ZIPs (60601, 60602, 60603, 60604, 60606, 60661) are affected. Five of them drop out of the complete-case sample of 258; the sixth, 60603, would also be dropped because it has no 2017-19 price history.
