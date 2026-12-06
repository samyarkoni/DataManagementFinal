"""Download Chicago and Philadelphia zoning polygons (skips files that already exist).
Uses only the Python standard library, no extra installs.

Run from the repo root:  python src/download_data.py
Writes: data/raw/chicago/zoning.geojson
        data/raw/philly/zoning.geojson
"""
import json
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEADERS = {"User-Agent": "Mozilla/5.0 (course project)"}

CHICAGO_URLS = [
    "https://data.cityofchicago.org/api/geospatial/dj47-wfun?method=export&format=GeoJSON",
    "https://data.cityofchicago.org/api/v3/views/dj47-wfun/query.geojson?accessType=DOWNLOAD",
]
PHILLY_URLS = [
    "https://opendata.arcgis.com/datasets/0bdb0b5f13774c03abf8dc2f1aa01693_0.geojson",
]
# Fallback: the same Philadelphia layer through an ArcGIS REST service, downloaded in pages
PHILLY_ARCGIS_LAYER = "https://imagery.pasda.psu.edu/server/rest/services/pasda/CityPhillyPlanning/MapServer/12"


def get(url, timeout=600):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def is_geojson(raw):
    try:
        d = json.loads(raw)
        return d.get("type") == "FeatureCollection" and len(d.get("features", [])) > 0
    except Exception:
        return False


def try_urls(urls, dest):
    for u in urls:
        try:
            print("  trying", u)
            raw = get(u)
            if is_geojson(raw):
                dest.write_bytes(raw)
                n = len(json.loads(raw)["features"])
                print(f"  OK: {n} features -> {dest}")
                return True
            print("  response was not valid GeoJSON")
        except Exception as e:
            print("  failed:", e)
    return False


def arcgis_paged(layer_url, page=1000):
    feats, offset = [], 0
    while True:
        q = urllib.parse.urlencode({
            "where": "1=1", "outFields": "*", "outSR": 4326, "f": "geojson",
            "resultOffset": offset, "resultRecordCount": page,
        })
        d = json.loads(get(f"{layer_url}/query?{q}"))
        f = d.get("features", [])
        feats += f
        print(f"    got {len(feats)} features")
        more = d.get("exceededTransferLimit") or d.get("properties", {}).get("exceededTransferLimit")
        if not f or not (more or len(f) >= page):
            break
        offset += len(f)
    return {"type": "FeatureCollection", "features": feats}


def chicago():
    dest = ROOT / "data/raw/chicago/zoning.geojson"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        print("Chicago: already have", dest)
        return True
    print("Chicago zoning")
    return try_urls(CHICAGO_URLS, dest)


def philly():
    dest = ROOT / "data/raw/philly/zoning.geojson"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        print("Philadelphia: already have", dest)
        return True
    print("Philadelphia zoning")
    if try_urls(PHILLY_URLS, dest):
        return True
    try:
        print("  falling back to paged ArcGIS download")
        fc = arcgis_paged(PHILLY_ARCGIS_LAYER)
        if fc["features"]:
            dest.write_text(json.dumps(fc))
            print(f"  OK: {len(fc['features'])} features -> {dest}")
            return True
    except Exception as e:
        print("  failed:", e)
    return False


if __name__ == "__main__":
    ok_c, ok_p = chicago(), philly()
    print("\nChicago:", "OK" if ok_c else "FAILED", "| Philadelphia:", "OK" if ok_p else "FAILED")
    if not (ok_c and ok_p):
        print("\nFor any FAILED city, download manually in your browser:")
        print("  Chicago: https://data.cityofchicago.org/d/dj47-wfun -> Export -> GeoJSON -> data/raw/chicago/zoning.geojson")
        print("  Philly : https://opendataphilly.org/datasets/zoning-base-districts/ -> a GeoJSON link -> data/raw/philly/zoning.geojson")
