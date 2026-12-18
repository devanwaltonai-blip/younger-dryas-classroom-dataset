"""Fetch present-day occurrence records for the wild ancestors of the first crops
and for the main hunted animals of the Epipalaeolithic Levant, from GBIF.

Purpose: students fit a habitat model on modern records, then project it onto
Younger Dryas climate to ask where wild wheat, barley or gazelle could have lived.

Output: one CSV per taxon in raw/BI01_gbif_wild_progenitors/ plus query_info.json.
Uses the keyless GBIF search API. Each record carries its own licence.
Run:  python -I scripts/fetch_gbif.py
"""
import csv
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_core import RAW, log_entry, update_log  # noqa: E402

API = "https://api.gbif.org/v1"
UA = {"User-Agent": "yd-dataset-builder/0.1 (educational data collection)"}
OUT = RAW / "BI01_gbif_wild_progenitors"
CAP = 9900                       # records per taxon; GBIF pages past ~10,000 take 40 s or more each
# Western Old World: Mediterranean, Southwest and Central Asia, North and East Africa
BBOX = {"decimalLongitude": "-15,80", "decimalLatitude": "5,60"}

TAXA = [  # (common name, scientific name to look up, role)
    ("wild emmer wheat", "Triticum dicoccoides", "cereal"),
    ("wild einkorn wheat", "Triticum boeoticum", "cereal"),
    ("wild einkorn wheat (urartu)", "Triticum urartu", "cereal"),
    ("wild barley", "Hordeum spontaneum", "cereal"),
    ("wild mountain rye", "Secale strictum", "cereal"),
    ("wild rye (vavilovii)", "Secale vavilovii", "cereal"),
    ("wild lentil", "Lens culinaris subsp. orientalis", "pulse"),
    ("wild pea (fulvum)", "Pisum fulvum", "pulse"),
    ("wild pea (elatius)", "Pisum elatius", "pulse"),
    ("wild chickpea", "Cicer reticulatum", "pulse"),
    ("bitter vetch", "Vicia ervilia", "pulse"),
    ("pale flax", "Linum bienne", "fibre"),
    ("Atlantic pistachio", "Pistacia atlantica", "nut"),
    ("Tabor oak", "Quercus ithaburensis", "nut"),
    ("mountain gazelle", "Gazella gazella", "game"),
    ("goitered gazelle", "Gazella subgutturosa", "game"),
    ("wild sheep (mouflon)", "Ovis gmelini", "game"),
    ("wild goat (bezoar)", "Capra aegagrus", "game"),
]
FIELDS = ["key", "species", "scientificName", "decimalLatitude", "decimalLongitude",
          "coordinateUncertaintyInMeters", "year", "basisOfRecord", "establishmentMeans",
          "countryCode", "license", "datasetKey", "institutionCode"]


def get(path, **params):
    url = f"{API}/{path}?{urllib.parse.urlencode(params)}"
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                return json.load(r), url
        except Exception:  # noqa: BLE001
            time.sleep(4 * (attempt + 1))
    raise RuntimeError(f"GBIF request failed: {url}")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    info, entries = [], []
    for common, name, role in TAXA:
        match, _ = get("species/match", name=name)
        if match.get("matchType") != "EXACT" or match.get("rank") not in ("SPECIES", "SUBSPECIES"):
            print(f"skipped {name}: no exact species match ({match.get('matchType')}, {match.get('rank')})")
            info.append({"common_name": common, "queried_name": name, "status": "no exact match"})
            continue
        key = match["usageKey"]
        base = dict(taxonKey=key, hasCoordinate="true", hasGeospatialIssue="false", **BBOX)
        slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
        dest = OUT / f"{slug}.csv"
        rows, offset, total, first_url = [], 0, None, None
        if dest.exists():
            with open(dest, encoding="utf-8", newline="") as f:
                saved = sum(1 for _ in f) - 1
            page, first_url = get("occurrence/search", limit=0, **base)
            print(f"{name:34} {saved:6} of {page['count']} records (already present)", flush=True)
            info.append({"common_name": common, "queried_name": name, "role": role, "gbif_taxon_key": key,
                         "gbif_name": match.get("scientificName"), "gbif_status": match.get("status"),
                         "records_available": page["count"], "records_saved": saved, "file": dest.name})
            entries.append(log_entry("BI01", dest, first_url))
            continue
        while True:
            page, url = get("occurrence/search", limit=300, offset=offset, **base)
            first_url = first_url or url
            total = page["count"]
            rows += [{f: rec.get(f, "") for f in FIELDS} for rec in page["results"]]
            offset += 300
            if page["endOfRecords"] or offset >= CAP:
                break
        with open(dest, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        print(f"{name:34} {len(rows):6} of {total} records", flush=True)
        info.append({"common_name": common, "queried_name": name, "role": role, "gbif_taxon_key": key,
                     "gbif_name": match.get("scientificName"), "gbif_status": match.get("status"),
                     "records_available": total, "records_saved": len(rows), "file": dest.name})
        entries.append(log_entry("BI01", dest, first_url))
    meta = OUT / "query_info.json"
    meta.write_text(json.dumps({"retrieved": date.today().isoformat(), "api": API, "bounding_box": BBOX,
                                "cap_per_taxon": CAP, "filters": "hasCoordinate=true, hasGeospatialIssue=false",
                                "taxa": info}, indent=1), encoding="utf-8")
    entries.append(log_entry("BI01", meta, API))
    update_log(entries)
    return 0


if __name__ == "__main__":
    sys.exit(main())
