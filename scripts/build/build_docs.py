"""Write the table index and the column-by-column codebook from the notes each builder left behind.

Run after all the builders:  python -I scripts/build/build_docs.py
"""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import META, OUT, ROOT, read_csv  # noqa: E402

ORDER = ["region_period_summary", "region_timeline_100yr", "regions",
         "climate_records", "climate_100yr", "climate_series",
         "regional_temperature_200yr", "regional_model_climate", "pollen_climate_500yr", "key_sites_climate", "dated_sites_climate",
         "sea_level_100yr", "sea_level_points", "exposed_land_by_sea_level", "drowned_land_100yr",
         "radiocarbon_dates", "dated_sites", "date_density_100yr", "europe_late_palaeolithic_sites",
         "paleoindian_points", "paleoindian_points_by_county", "paleoindian_point_groups", "first_farming_sites", "ancient_dna_individuals",
         "megafauna_dates", "megafauna_counts_500yr", "megafauna_last_dates",
         "wild_ancestor_locations", "wild_ancestor_climate_ranges", "wild_ancestor_suitable_area",
         "myth_motifs", "myth_groups"]


def main():
    src = {r["source_id"]: r for r in read_csv(ROOT / "catalog" / "sources.csv")}
    metas = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in META.glob("*.json")}
    names = [n for n in ORDER if n in metas] + sorted(n for n in metas if n not in ORDER)
    index, book = [], []
    for n in names:
        m = metas[n]
        path = OUT / m["file"]
        if not path.exists():
            continue
        with open(path, encoding="utf-8", newline="") as f:
            rd = csv.reader(f)
            head = next(rd)
            first = next(rd, [""] * len(head))
            rows = 1 + sum(1 for _ in rd) if any(first) else 0
        ai = "yes" if any("AI model" in c["description"] for c in m["columns"]) else "no"
        index.append(dict(table=n, file=m["file"], title=m["title"], rows=rows, columns=len(head), what_it_is=m["description"],
                          read_this_first=m["notes"], uses_ai_coding=ai, source_ids="; ".join(m["sources"]),
                          sources="; ".join(src[s]["dataset"] for s in m["sources"] if s in src),
                          licences="; ".join(sorted({src[s]["license"] for s in m["sources"] if s in src and src[s]["license"]})),
                          size_kb=round(path.stat().st_size / 1024)))
        for c, ex in zip(m["columns"], first):
            book.append(dict(table=n, file=m["file"], column=c["name"], meaning=c["description"], unit=c["unit"], example=ex))
    for name, rows in (("tables.csv", index), ("codebook.csv", book)):
        with open(OUT / name, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    print(f"  wrote tables.csv ({len(index)} tables) and codebook.csv ({len(book)} columns); "
          f"{sum(r['rows'] for r in index):,} rows, {sum(r['size_kb'] for r in index) / 1024:.1f} MB in all")
    missing = [n for n in ORDER if n not in metas]
    if missing:
        print("  not built:", missing)


if __name__ == "__main__":
    main()
