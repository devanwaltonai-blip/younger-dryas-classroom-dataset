"""Fetch two record sets from the Open Context API (https://opencontext.org).

1. Abu Hureyra Digital Data Archive (Moore, Hillman & Legge; CC BY 4.0):
   every excavation record with its attributes, flattened to one CSV.
2. DINAA, the Digital Index of North American Archaeology (CC0):
   counts of Paleoindian-period sites per map tile and per state.
   Only 16 eastern and midwestern US states have period-coded records.

Run:  python -I scripts/fetch_opencontext.py
"""
import csv
import json
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_core import RAW, log_entry, update_log  # noqa: E402

OC = "https://opencontext.org/query"
HEADERS = {"User-Agent": "oc-api-client", "Accept": "application/json"}
SKIP_COLS = {"icon", "thumbnail", "project href", "context href", "href", "project label"}


def get(url):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=240) as r:
                return json.load(r)
        except Exception:  # noqa: BLE001
            time.sleep(6 * (attempt + 1))
    raise RuntimeError(f"Open Context request failed: {url}")


def abu_hureyra():
    out = RAW / "HU39_abu_hureyra_archive"
    out.mkdir(parents=True, exist_ok=True)
    base = (f"{OC}/.json?proj=185-abu-hureyra-digital-data-archive&type=subjects"
            "&attributes=ALL-ATTRIBUTES&response=metadata,uri-meta&rows=200")
    records, start = [], 0
    while True:
        page = get(f"{base}&start={start}")
        got = page.get("oc-api:has-results", [])
        records += got
        start += 200
        print(f"  Abu Hureyra: {len(records)} of {page.get('totalResults')}", flush=True)
        if not got or len(records) >= page.get("totalResults", 0):
            break
    cols = []
    for rec in records:
        for k in rec:
            if k not in cols and k not in SKIP_COLS and not k.endswith("[URI]"):
                cols.append(k)
    dest = out / "abu_hureyra_excavation_records.csv"
    with open(dest, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(cols)
        for rec in records:
            w.writerow(["; ".join(map(str, v)) if isinstance(v, list) else v
                        for v in (rec.get(c, "") for c in cols)])
    print(f"  wrote {len(records)} records x {len(cols)} columns")
    return [log_entry("HU39", dest, base)]


def dinaa():
    out = RAW / "HU28_dinaa_paleoindian_sites"
    out.mkdir(parents=True, exist_ok=True)
    url = (f"{OC}/Americas/United+States.json?proj=52-digital-index-of-north-american-archaeology-dinaa"
           "&prop=dinaa-00001---dinaa-00002---dinaa-00004&rows=1&geodeep=10")
    d = get(url)
    tiles = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": {"type": f["geometry"]["type"], "coordinates": f["geometry"]["coordinates"]},
         "properties": {"paleoindian_site_count": f.get("count")}}
        for f in d.get("features", []) if f.get("category") == "oc-api:geo-facet"]}
    t = out / "dinaa_paleoindian_site_counts_by_tile.geojson"
    t.write_text(json.dumps(tiles), encoding="utf-8")
    s = out / "dinaa_paleoindian_site_counts_by_state.csv"
    with open(s, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["state", "paleoindian_site_count"])
        for facet in d.get("oc-api:has-facets", []):
            if "Context" in facet.get("label", ""):
                for o in facet.get("oc-api:has-id-options", []):
                    w.writerow([o.get("label"), o.get("count")])
    print(f"  DINAA: {d.get('totalResults')} Paleoindian records, {len(tiles['features'])} tiles")
    return [log_entry("HU28", t, url), log_entry("HU28", s, url)]


if __name__ == "__main__":
    entries = dinaa() + abu_hureyra()
    update_log(entries)
