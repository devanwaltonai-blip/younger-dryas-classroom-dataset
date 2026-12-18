"""Pack the classroom tables into small JSON files for the website (docs/data/).

Reads only classroom/ and curated/; writes only docs/data/. Run after build_all.py.
"""
import csv, json, random, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CL, OUT = ROOT / "classroom", ROOT / "docs" / "data"
BINS = list(range(15950, 8000, -100))
BIX = {b: i for i, b in enumerate(BINS)}
sys.stdout.reconfigure(encoding="ascii", errors="replace")


def rows(rel, base=CL):
    with open(base / rel, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def f(v, nd=2):
    try:
        x = round(float(v), nd)
    except (TypeError, ValueError):
        return None
    return int(x) if nd == 0 else x


def dump(name, obj):
    p = OUT / name
    p.write_text(json.dumps(obj, separators=(",", ":"), ensure_ascii=True), encoding="utf-8")
    print(f"  {name:22s} {p.stat().st_size/1024:7.1f} kB")


def series(table, key, cols):
    out = defaultdict(lambda: {c: [None] * len(BINS) for c in cols})
    for r in table:
        b = int(float(r["bin_calBP"]))
        if b in BIX:
            for c, nd in cols.items():
                out[r[key]][c][BIX[b]] = f(r[c], nd)
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    # ---- core: regions, timeline, period summary
    tl = series(rows("region_timeline_100yr.csv"), "region_id", {
        "greenland_temp_C": 2, "regional_temp_C": 2, "pollen_july_temp_anomaly_C": 2, "local_climate_index": 2,
        "sea_level_m": 1, "density_index": 2, "constant_population_index": 2, "n_dates": 0, "n_sites": 0,
        "n_fauna_dates_extinct": 0, "n_fauna_dates_surviving": 0})
    regions = []
    for r in rows("regions.csv"):
        regions.append({"id": r["region_id"], "name": r["region_name"], "why": r["why_included"],
                        "box": [f(r["lon_min"]), f(r["lat_min"]), f(r["lon_max"]), f(r["lat_max"])],
                        "n_dates": f(r["n_usable_dates"], 0), "n_sites": f(r["n_dated_sites"], 0),
                        "local_record": r["local_record_id"], "t": tl[r["region_id"]]})
    summ = [{"region": r["region_id"], "period": r["period"], "temp_map": f(r["model_map_temp_C"], 1),
             "precip_map": f(r["model_map_precip_mm"], 0), "n_sites": f(r["n_sites"], 0),
             "carry_on_pct": f(r["share_of_previous_sites_still_dated_pct"], 1),
             "density": f(r["density_index"]), "null": f(r["constant_population_index"]),
             "fauna_extinct": f(r["n_fauna_dates_extinct"], 0), "fauna_surviving": f(r["n_fauna_dates_surviving"], 0)}
            for r in rows("region_period_summary.csv")]
    dump("core.json", {"bins": BINS, "periods": [["late_glacial", 16000, 14650], ["bolling_allerod", 14650, 12850],
                                                 ["younger_dryas", 12850, 11650], ["early_holocene", 11650, 8000]],
                       "regions": regions, "summary": summ})

    # ---- climate records, binned, plus two fine-grained series
    cz = series(rows("climate/climate_100yr.csv"), "record_id", {"value": 3, "z_score": 2})
    recs = []
    for r in rows("climate/climate_records.csv"):
        recs.append({"id": r["record_id"], "name": r["record_name"], "archive": r["archive"], "lat": f(r["lat"]),
                     "lon": f(r["lon"]), "variable": r["variable"], "unit": r["unit"], "up": r["higher_value_means"],
                     "caveat": r["caveat"], "ba": f(r["mean_bolling_allerod"], 3), "yd": f(r["mean_younger_dryas"], 3),
                     "eh": f(r["mean_early_holocene"], 3), "v": cz[r["record_id"]]["value"], "z": cz[r["record_id"]]["z_score"]})
    fine = defaultdict(list)
    keep = {"gisp2_temperature", "ngrip_d18o", "antarctica_epica_temperature", "methane", "greenland_dust"}
    for r in rows("climate/climate_series.csv"):
        a = float(r["age_calBP"])
        if r["record_id"] in keep and 8000 <= a <= 16000:
            fine[r["record_id"]].append([int(round(a)), f(r["value"], 2)])
    for k in fine:
        fine[k].sort(key=lambda p: -p[0])
        if len(fine[k]) > 900:  # thin evenly: enough for a chart, small on the wire
            step = len(fine[k]) / 900
            fine[k] = [fine[k][int(i * step)] for i in range(900)]
    dump("climate.json", {"bins": BINS, "records": recs, "fine": fine})

    # ---- dated sites for the map: [lon, lat, region, [bin indexes with a usable date]]
    act = defaultdict(set)
    for r in rows("people/radiocarbon_dates.csv"):
        if r["usable"] == "yes" and r["cal_median_BP"]:
            b = int(float(r["cal_median_BP"]) // 100) * 100 + 50
            if b in BIX:
                act[r["site_id"]].add(BIX[b])
    sites = []
    for r in rows("people/dated_sites.csv"):
        if r["site_id"] in act and r["lat"] and r["lon"]:
            sites.append([f(r["lon"]), f(r["lat"]), r["region_id"], sorted(act[r["site_id"]])])
    dump("sites.json", {"bins": BINS, "sites": sites})

    fauna = [[f(r["lon"]), f(r["lat"]), int(float(r["cal_median_BP"])), 1 if r["global_status"].startswith("extinct") else 0,
              r["common_name"] or r["genus"]]
             for r in rows("animals/megafauna_dates.csv")
             if r["lat"] and r["lon"] and r["cal_median_BP"] and 8000 <= float(r["cal_median_BP"]) <= 16000]
    dump("fauna.json", {"fields": ["lon", "lat", "cal_BP", "extinct", "name"], "dates": fauna})

    key = [{"name": r["site_name"], "country": r["country"], "lat": f(r["lat"]), "lon": f(r["lon"]),
            "culture": r["culture_or_period"], "start": f(r["start_calBP"], 0), "end": f(r["end_calBP"], 0),
            "why": r["why_it_matters"]} for r in rows("sites.csv", ROOT / "curated") if r["lat"] and r["lon"]]
    dump("keysites.json", key)

    myths = [[f(r["lon"], 1), f(r["lat"], 1), int(r["n_motifs"]), int(r["n_flood"]), r["group"]]
             for r in rows("stories/myth_groups.csv") if r["lat"] and r["lon"]]
    dump("myths.json", {"fields": ["lon", "lat", "n_motifs", "n_flood", "group"], "groups": myths})

    # ---- sea level and drowned land
    sl = {"sea_level_m": [None] * len(BINS), "rise": [None] * len(BINS)}
    for r in rows("land_and_sea/sea_level_100yr.csv"):
        b = int(float(r["bin_calBP"]))
        if b in BIX:
            sl["sea_level_m"][BIX[b]] = f(r["sea_level_m"], 1)
            sl["rise"][BIX[b]] = f(r["rise_this_century_m"], 2)
    land = defaultdict(lambda: {"name": "", "by_level": []})
    for r in rows("land_and_sea/exposed_land_by_sea_level.csv"):
        land[r["landscape_id"]]["name"] = r["landscape"]
        land[r["landscape_id"]]["by_level"].append([f(r["sea_level_m"], 0), f(r["extra_land_km2"], 0)])
    dump("sea.json", {"bins": BINS, "curve": sl, "landscapes": land})

    # ---- AI audit sample: real labels, both models' answers, the final decision
    rnd = random.Random(12850)
    audit = {}
    for task in ["material_groups", "culture_groups", "point_type_groups"]:
        meta = json.loads((CL / "ai_coding" / f"{task}_summary.json").read_text(encoding="utf-8"))
        rs = [r for r in rows(f"ai_coding/{task}.csv") if 3 <= len(r["text"]) <= 60]
        split = [r for r in rs if r["models_agree"] != "yes"]
        same = [r for r in rs if r["models_agree"] == "yes"]
        pick = rnd.sample(split, min(18, len(split))) + rnd.sample(same, 22)
        rnd.shuffle(pick)
        audit[task] = {"prompt": meta["prompt"], "categories": meta["categories"],
                       "n_labels": meta["labels"], "how": meta["how_decided"],
                       "items": [{"text": r["text"], "openai": r["openai_label"], "oc": f(r["openai_confidence"]),
                                  "gemini": r["gemini_label"], "gc": f(r["gemini_confidence"]),
                                  "final": r["final_label"], "by": r["decided_by"], "note": r["review_note"]} for r in pick]}
    dump("audit.json", audit)

    # ---- table browser
    cb = defaultdict(list)
    for r in rows("codebook.csv"):
        cb[r["table"]].append([r["column"], r["meaning"], r.get("unit", ""), r.get("example", "")])
    tabs = [{"id": r["table"], "file": r["file"], "title": r["title"], "rows": int(r["rows"]), "cols": int(r["columns"]),
             "what": r["what_it_is"], "first": r["read_this_first"], "ai": r["uses_ai_coding"], "licences": r["licences"],
             "sources": r["source_ids"], "kb": f(r["size_kb"], 0), "columns": cb[r["table"]]} for r in rows("tables.csv")]
    dump("tables.json", tabs)

    # ---- case files, site dossiers and the challenge questions
    mrec = {r["record_id"]: r for r in rows("causes/meltwater_records.csv")}
    mser = defaultdict(list)
    for r in rows("causes/meltwater_series.csv"):
        if 11000 <= float(r["age_calBP"]) <= 14700:
            mser[r["record_id"]].append([int(float(r["age_calBP"])), f(r["value"], 3)])
    melt = [{"id": k, "name": mrec[k]["name"], "place": mrec[k]["place"], "measured": mrec[k]["measured"], "unit": mrec[k]["unit"],
             "before": f(mrec[k]["mean_500yr_before_onset"]), "after": f(mrec[k]["mean_500yr_after_onset"]),
             "caveat": mrec[k]["caveat"], "pts": sorted(mser[k], key=lambda q: -q[0])} for k in ("SL_D18O_SW", "BF_JPC15_D18O")]
    rings = rows("causes/laacher_see_tree_rings.csv")
    mod = [r for r in rings if r["modelled_older_BP"] and r["years_before_eruption"]]
    last = min(mod, key=lambda r: float(r["years_before_eruption"]))
    laacher = {"n": len(rings), "trees": sorted({r["tree"] for r in rings}),
               "last_ring": [f(last["modelled_older_BP"], 0), f(last["modelled_younger_BP"], 0), f(last["years_before_eruption"], 0)],
               "single_date_width": sorted(float(r["cal_older_BP"]) - float(r["cal_younger_BP"]) for r in rings if r["cal_older_BP"])[len(rings) // 2],
               "pts": [[f(r["years_before_eruption"], 0), f(r["c14_age"], 0)] for r in rings if r["years_before_eruption"]]}
    hi = rows("causes/hiawatha_crater_dates.csv")
    used = [r for r in hi if "younger" in r["used_for_final_age"].lower()]
    wsum = sum(1 / float(r["age_error_Ma"]) ** 2 for r in used)
    hiawatha = {"n": len(hi), "n_used": len(used), "age_Ma": round(sum(float(r["age_Ma"]) / float(r["age_error_Ma"]) ** 2 for r in used) / wsum, 2),
                "youngest_Ma": min(float(r["age_Ma"]) for r in hi if r["age_Ma"]),
                "ages": sorted(f(r["age_Ma"], 1) for r in hi if r["age_Ma"])}
    fire = defaultdict(list)
    for r in rows("causes/fire_charcoal_500yr.csv"):
        if r["area"] in ("World", "North America", "Europe") and r["charcoal_z"]:
            fire[r["area"]].append([int(float(r["bin500_calBP"])), f(r["charcoal_z"]), int(r["n_sites"])])
    ed = rows("causes/arctic_edna_animals.csv")
    edna = []
    for per in ("late_glacial", "bolling_allerod", "younger_dryas", "early_holocene"):
        g = [r for r in ed if r["period"] == per]
        edna.append({"period": per, "n": len(g), "mammoth": sum(r["mammoth"] not in ("0", "") for r in g), "horse": sum(r["horse"] not in ("0", "") for r in g)})
    ok = defaultdict(dict)
    for r in rows("dossiers/okuzini_by_layer.csv"):
        u = ok[r["unit"]]
        u.update(order=float(r["unit_depth_order"]), total=int(r["unit_total_bones"]), dated=r["date_scope"] == "this unit")
        if r["animal_group"].startswith("sheep"):
            u["sheep_goat"] = f(r["share_of_named_pct"], 1)
        if r["animal_group"] == "deer":
            u["deer"] = f(r["share_of_named_pct"], 1)
    okuzini = [dict(unit=k, **v) for k, v in sorted(ok.items(), key=lambda kv: -kv[1]["order"])]
    shub = [{"site": r["site"], "culture": r["culture"], "n": int(r["n_use_worked_out"]), "cutting": f(r["cutting_pct"], 1), "scraping": f(r["scraping_pct"], 1),
             "drilling": f(r["drilling_pct"], 1), "gloss": [int(r["n_plant_gloss"] or 0), int(r["n_checked_for_gloss"] or 0)]}
            for r in sorted(rows("dossiers/shubayqa_by_phase.csv"), key=lambda r: float(r["culture_order"] or 99)) if int(r["n_use_worked_out"] or 0) >= 30 and r["culture_order"]]
    obs = [{"period": r["aspro_period"], "label": r["aspro_label_levant"], "older": f(r["older_calBP"], 0), "younger": f(r["younger_calBP"], 0),
            "vs": r["vs_younger_dryas"], "sites": int(r["n_sites"]), "median_km": f(r["median_distance_km"], 0), "max_km": f(r["max_distance_km"], 0),
            "farthest": r["farthest_link"]} for r in rows("dossiers/obsidian_by_period.csv")]
    chal = [{k: r[k] for k in ("question_id", "theme", "question", "tables", "careless_answer", "careful_answer", "trap")} for r in rows("ai_challenge/questions.csv")]
    dump("cases.json", {"melt": melt, "laacher": laacher, "hiawatha": hiawatha, "fire": fire, "edna": edna,
                        "okuzini": okuzini, "shubayqa": shub, "obsidian": obs, "challenge": chal})


if __name__ == "__main__":
    main()
