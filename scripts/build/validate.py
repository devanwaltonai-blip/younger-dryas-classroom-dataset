"""Checks on the finished classroom tables. Prints PASS or FAIL for each.

Run:  python -I scripts/build/validate.py
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import BINS, META, OUT, PERIODS, REGIONS, ROOT, num, read_csv  # noqa: E402

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append(ok)
    print(f"  {'PASS' if ok else 'FAIL'}  {name}{('  -- ' + str(detail)) if detail else ''}")


def table(rel):
    return read_csv(OUT / rel)


def main():
    sys.stdout.reconfigure(encoding="ascii", errors="replace")
    regions = {r[0] for r in REGIONS} | {""}
    periods = {p[1] for p in PERIODS} | {""}
    sources = {r["source_id"] for r in read_csv(ROOT / "catalog" / "sources.csv")}
    metas = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in META.glob("*.json")}
    files = [p for p in OUT.rglob("*.csv") if "ai_coding" not in p.parts and p.name not in ("tables.csv", "codebook.csv")]

    # --- structure
    undocumented = [p.name for p in files if p.stem not in metas]
    check("every table has a description", not undocumented, undocumented)
    bad_head, bad_rows, empty_cols, non_ascii, bad_region, bad_period, bad_bin, bad_geo, bad_src = [], [], [], [], [], [], [], [], []
    total_rows = 0
    for p in files:
        m = metas.get(p.stem)
        raw = p.read_bytes()
        if any(b > 127 for b in raw):
            non_ascii.append(p.name)
        rows = read_csv(p)
        total_rows += len(rows)
        if not m:
            continue
        head = list(rows[0].keys()) if rows else []
        if head != [c["name"] for c in m["columns"]]:
            bad_head.append(p.name)
        if len(rows) != m["rows"] or not rows:
            bad_rows.append(p.name)
        for c in head:
            if all(r[c] == "" for r in rows):
                empty_cols.append(f"{p.name}:{c}")
        if "region_id" in head and {r["region_id"] for r in rows} - regions:
            bad_region.append(p.name)
        if "period" in head and {r["period"] for r in rows} - periods:
            bad_period.append(p.name)
        if "bin_calBP" in head and {int(r["bin_calBP"]) for r in rows} - set(BINS):
            bad_bin.append(p.name)
        for la, lo in (("lat", "lon"), ("cell_lat", "cell_lon"), ("county_lat", "county_lon")):
            if la in head:
                for r in rows:
                    a, o = num(r[la]), num(r[lo])
                    if (a is not None and not -90 <= a <= 90) or (o is not None and not -180 <= o <= 180) or ((a is None) != (o is None)):
                        bad_geo.append(p.name)
                        break
        if set(m["sources"]) - sources:
            bad_src.append(p.name)
    check("headers match the codebook", not bad_head, bad_head)
    check("row counts match and no table is empty", not bad_rows, bad_rows)
    check("no column is entirely blank", not empty_cols, empty_cols)
    check("files are plain ASCII", not non_ascii, non_ascii)
    check("region_id values are known regions", not bad_region, bad_region)
    check("period values are known periods", not bad_period, bad_period)
    check("bin_calBP values are on the 100-year grid", not bad_bin, bad_bin)
    check("coordinates are in range and come in pairs", not bad_geo, bad_geo)
    check("every source_id is in catalog/sources.csv", not bad_src, bad_src)

    # --- keys join
    dates, sites = table("people/radiocarbon_dates.csv"), table("people/dated_sites.csv")
    sid = {r["site_id"] for r in sites}
    check("date_id is unique", len({r["date_id"] for r in dates}) == len(dates))
    check("site_id is unique in dated_sites", len(sid) == len(sites))
    check("every date's site is in dated_sites", {r["site_id"] for r in dates} <= sid)
    check("every row of dated_sites_climate is a dated site", {r["site_id"] for r in table("places/dated_sites_climate.csv")} <= sid)
    recs = {r["record_id"] for r in table("climate/climate_records.csv")}
    check("climate series and 100-year tables use known record ids",
          {r["record_id"] for r in table("climate/climate_series.csv")} <= recs and {r["record_id"] for r in table("climate/climate_100yr.csv")} <= recs)
    tl = table("region_timeline_100yr.csv")
    check("timeline has one row per region per century", len(tl) == len(REGIONS) * len(BINS) and len({(r["region_id"], r["bin_calBP"]) for r in tl}) == len(tl))
    check("timeline local records exist", {r["local_record_id"] for r in tl} - {""} <= recs)
    key = {r["site_id"] for r in read_csv(ROOT / "curated" / "sites.csv")}
    check("key_sites_climate covers every curated site five times", Counter(r["site_id"] for r in table("places/key_sites_climate.csv")) == Counter({k: 5 for k in key}))

    # --- ages
    bad = [r["date_id"] for r in dates if not (int(r["cal_older_BP"]) >= int(r["cal_median_BP"]) >= int(r["cal_younger_BP"])) or not 8000 <= int(r["cal_median_BP"]) < 16000]
    check("calibrated ranges are ordered and medians lie in the window", not bad, bad[:5])
    wide = sum(1 for r in dates if r["usable"] == "yes" and int(r["cal_older_BP"]) - int(r["cal_younger_BP"]) > 2500)
    check("no usable date has a 95% range wider than 2,500 years", wide == 0, wide)
    from calib import calibrate, summarise
    med, old, young = summarise(calibrate([10000, 11000, 12400], [40, 40, 40]))
    check("calibration reproduces textbook values (10,000 BP ~ 11,480; 11,000 BP ~ 12,920; 12,400 BP ~ 14,500 cal BP)",
          abs(med[0] - 11480) < 120 and abs(med[1] - 12920) < 100 and abs(med[2] - 14500) < 200, [int(x) for x in med])

    # --- the science comes out the right way round
    rec = {r["record_id"]: r for r in table("climate/climate_records.csv")}
    cold = [k for k in ("ngrip_d18o", "gisp2_temperature", "cariaco_sst") if not num(rec[k]["mean_younger_dryas"]) < num(rec[k]["mean_bolling_allerod"])]
    check("Greenland and the tropical Atlantic are colder in the Younger Dryas than before it", not cold, cold)
    check("methane drops in the Younger Dryas", num(rec["methane"]["mean_younger_dryas"]) < num(rec["methane"]["mean_bolling_allerod"]) - 50)
    check("Greenland dust rises in the Younger Dryas", num(rec["greenland_dust"]["mean_younger_dryas"]) > 2 * num(rec["greenland_dust"]["mean_bolling_allerod"]))
    sea = table("land_and_sea/sea_level_100yr.csv")
    lv = [num(r["sea_level_m"]) for r in sea]              # old to young
    check("sea level never falls and rises about 75 m across the window", all(b >= a - 1e-6 for a, b in zip(lv, lv[1:])) and 60 < lv[-1] - lv[0] < 90, (lv[0], lv[-1]))
    ex = table("land_and_sea/exposed_land_by_sea_level.csv")
    ok = all(num(a["extra_land_km2"]) <= num(b["extra_land_km2"]) + 1 for a, b in zip(ex, ex[1:]) if a["landscape_id"] == b["landscape_id"])
    check("lower sea level always exposes more land", ok)
    dens = table("people/date_density_100yr.csv")
    null = [num(r["constant_population_index"]) for r in dens if r["region_id"] == "EUR_N"]
    check("the constant-population curve stays near 1 (0.8 to 1.2)", 0.8 < min(null) and max(null) < 1.2, (round(min(null), 2), round(max(null), 2)))
    far = table("people/first_farming_sites.csv")
    near = [num(r["cal_BP"]) for r in far if num(r["distance_from_abu_hureyra_km"]) < 500]
    away = [num(r["cal_BP"]) for r in far if num(r["distance_from_abu_hureyra_km"]) > 3000]
    check("farming is older near the Near East than in north-west Europe", sum(near) / len(near) > sum(away) / len(away) + 2000)
    last = {(r["continent"], r["genus"]): int(r["youngest_median_BP"]) for r in table("animals/megafauna_last_dates.csv")}
    check("sabre-toothed cat and dire wolf have no dates after the Younger Dryas began", last[("North America", "Smilodon")] > 12500 and last[("North America", "Aenocyon")] > 12500)

    # --- AI coding
    for t in ("material_groups", "culture_groups", "point_type_groups", "myth_themes"):
        rows = read_csv(OUT / "ai_coding" / f"{t}.csv")
        how = Counter(r["decided_by"] for r in rows)
        check(f"AI coding {t}: every label was decided by agreement or review", set(how) <= {"both models agree", "third review"}, dict(how))
    mats = Counter(r["material_group"] for r in dates if r["material"])
    check("every stated material has a group", mats[""] == 0, mats[""])

    print(f"\n  {sum(RESULTS)} of {len(RESULTS)} checks passed; {len(files)} tables, {total_rows:,} rows")
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
