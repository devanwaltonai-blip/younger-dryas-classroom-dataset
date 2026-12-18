"""The joining tables: one row per region per century, and one row per region per period.

Run last:  python -I scripts/build/build_timeline.py
"""
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402

from common import BINS, OUT, PERIODS, REGIONS, bin100, num, period_of, read_csv, write_table  # noqa: E402

# Nearest well-resolved climate record to each region, and the sign that turns its
# 100-year z-score into "positive = milder (warmer or wetter)".
LOCAL = {
    "LEV_S": ("soreq_cave_d18o", -1), "LEV_N": ("jeita_cave_d18o", -1), "ANAT": ("sofular_cave_d13c", -1), "ZAGROS": ("zeribar_d18o", -1),
    "EUR_N": ("meerfelder_varve_thickness", -1), "AFR_N": ("northwest_africa_sst", 1), "CHINA_N": ("hulu_cave_d18o", -1),
    "JAPAN": ("suigetsu_temperature", 1), "BERINGIA": ("gulf_of_alaska_d18o", -1), "SAM": ("cariaco_sst", 1),
}


def main():
    clim = defaultdict(dict)
    for r in read_csv(OUT / "climate/climate_100yr.csv"):
        clim[r["record_id"]][int(r["bin_calBP"])] = (num(r["value"]), num(r["z_score"]))
    recs = {r["record_id"]: r for r in read_csv(OUT / "climate/climate_records.csv")}
    temp = defaultdict(list)
    for r in read_csv(OUT / "places/regional_temperature_200yr.csv"):
        temp[r["region_id"]].append((num(r["age_calBP"]), num(r["temp_C"]), num(r["temp_vs_bolling_allerod_C"])))
    pollen = {(r["region_id"], int(r["bin500_calBP"])): r for r in read_csv(OUT / "places/pollen_climate_500yr.csv")}
    sea = {int(r["bin_calBP"]): r for r in read_csv(OUT / "land_and_sea/sea_level_100yr.csv")}
    dens = {(r["region_id"], int(r["bin_calBP"])): r for r in read_csv(OUT / "people/date_density_100yr.csv")}
    dates = read_csv(OUT / "people/radiocarbon_dates.csv")
    fauna = read_csv(OUT / "animals/megafauna_dates.csv")
    adna = read_csv(OUT / "people/ancient_dna_individuals.csv")
    fa = Counter()
    for r in fauna:
        if r["region_id"] and r["reliability"] != "unreliable":
            fa[(r["region_id"], bin100(num(r["cal_median_BP"])), r["global_status"] or "unknown")] += 1

    rows = []
    for rid, *_ in REGIONS:
        t = sorted(temp.get(rid, []))
        for b in BINS:
            d = dens[(rid, b)]
            row = dict(region_id=rid, bin_calBP=b, period=period_of(b),
                       greenland_temp_C=clim["gisp2_temperature"].get(b, (None,))[0], greenland_d18o=clim["ngrip_d18o"].get(b, (None,))[0])
            if t:
                row["regional_temp_C"] = float(np.interp(b, [x[0] for x in t], [x[1] for x in t]))
                row["regional_temp_vs_BA_C"] = float(np.interp(b, [x[0] for x in t], [x[2] for x in t]))
            p = pollen.get((rid, int(math.floor(b / 500) * 500 + 250)))
            if p and int(p["n_sites"]) >= 5:
                row["pollen_july_temp_anomaly_C"], row["pollen_n_sites"] = num(p["july_temp_anomaly_C"]), int(p["n_sites"])
            if rid in LOCAL:
                rec, sign = LOCAL[rid]
                z = clim[rec].get(b, (None, None))[1]
                row["local_record_id"], row["local_climate_index"] = rec, (sign * z if z is not None else None)
            row["sea_level_m"], row["sea_rise_this_century_m"] = num(sea[b]["sea_level_m"]), num(sea[b]["rise_this_century_m"])
            row.update(date_density=num(d["date_density"]), density_index=num(d["density_index"]),
                       constant_population_index=num(d["constant_population_index"]), n_dates=int(d["n_dates"]), n_sites=int(d["n_sites"]),
                       n_fauna_dates_extinct=fa.get((rid, b, "extinct"), 0), n_fauna_dates_surviving=fa.get((rid, b, "extant"), 0))
            rows.append(row)
    write_table("region_timeline_100yr.csv", [
        ("region_id", "Region (see regions.csv)", ""), ("bin_calBP", "Midpoint of the 100-year bin", "cal BP"), ("period", "Named period", ""),
        ("greenland_temp_C", "Temperature on the Greenland ice sheet (GISP2 ice core): the same for every region, the pacemaker of the North Atlantic", "deg C", 1),
        ("greenland_d18o", "Oxygen-isotope ratio of Greenland ice (NGRIP): higher means warmer; the same for every region", "per mil", 2),
        ("regional_temp_C", "Mean annual temperature of the region from the LGMR reconstruction, interpolated from 200-year steps", "deg C", 2),
        ("regional_temp_vs_BA_C", "regional_temp_C minus the region's Bolling-Allerod average", "deg C", 2),
        ("pollen_july_temp_anomaly_C", "July temperature from fossil pollen relative to each site's average; one value per 500 years, repeated; blank if fewer than 5 sites", "deg C", 2),
        ("pollen_n_sites", "Pollen sites behind that value", "count"),
        ("local_record_id", "The nearest detailed climate record (see climate/climate_records.csv); blank where the collection has none nearby", ""),
        ("local_climate_index", "That record's 100-year value as a z-score, flipped where needed so that positive always means milder (warmer or wetter) and negative harsher", "standard deviations", 2),
        ("sea_level_m", "Global sea level relative to today: the same for every region", "m", 1),
        ("sea_rise_this_century_m", "Rise since the previous bin", "m per 100 years", 2),
        ("date_density", "Dated occupation phases in the century (see people/date_density_100yr.csv)", "site phases", 3),
        ("density_index", "date_density relative to the region's average (1 = average)", "ratio", 3),
        ("constant_population_index", "What density_index would do with no change in population at all", "ratio", 3),
        ("n_dates", "Usable archaeological dates with a median in the bin", "count"), ("n_sites", "Sites with such a date", "count"),
        ("n_fauna_dates_extinct", "Dated finds of large mammals of species now extinct, in the region", "count"),
        ("n_fauna_dates_surviving", "Dated finds of large mammals of species that survive today, in the region", "count"),
    ], rows, "Everything by region and century",
        "The table that ties the collection together: for each of 13 regions and each century from 16,000 to 8,000 cal BP, the climate, the sea, the people and the animals side by side.",
        ["CL01", "CL02", "CL18", "CL58", "CL19", "CL50", "CL21", "HU01", "HU02", "HU03", "HU04", "HU27", "HU36", "HU42"],
        "regional_temp_C comes from a smooth reconstruction that mutes the Younger Dryas; compare it with greenland_temp_C, the pollen column and local_climate_index. "
        "Each column has its own resolution and its own dating error; lining them up in 100-year rows makes them look more exact than they are. "
        "A dip in people at the same time as a dip in temperature is a starting point for a question, not proof of cause.")

    # ---- regions.csv
    site_n, date_n = Counter(), Counter()
    seen = set()
    for r in dates:
        if r["usable"] == "yes" and r["region_id"]:
            date_n[r["region_id"]] += 1
            if r["site_id"] not in seen:
                seen.add(r["site_id"]); site_n[r["region_id"]] += 1
    rrows = []
    for rid, name, x0, y0, x1, y1, note in REGIONS:
        rrows.append(dict(region_id=rid, region_name=name, lon_min=x0, lat_min=y0, lon_max=x1, lat_max=y1, why_included=note,
                          n_usable_dates=date_n[rid], n_dated_sites=site_n[rid],
                          n_fauna_dates=sum(1 for r in fauna if r["region_id"] == rid), n_adna_individuals=sum(1 for r in adna if r["region_id"] == rid),
                          climate_records_inside="; ".join(k for k, v in recs.items() if v["region_id"] == rid),
                          local_record_id=LOCAL.get(rid, ("",))[0]))
    write_table("regions.csv", [
        ("region_id", "Short code used in every table", ""), ("region_name", "Name", ""),
        ("lon_min", "Western edge of the box", "decimal degrees"), ("lat_min", "Southern edge", "decimal degrees"),
        ("lon_max", "Eastern edge", "decimal degrees"), ("lat_max", "Northern edge", "decimal degrees"),
        ("why_included", "What makes the region interesting for the Younger Dryas", ""),
        ("n_usable_dates", "Usable archaeological radiocarbon dates, 16,000-8,000 cal BP", "count"), ("n_dated_sites", "Sites they come from", "count"),
        ("n_fauna_dates", "Large-mammal dates in the region", "count"), ("n_adna_individuals", "People with ancient DNA", "count"),
        ("climate_records_inside", "Climate records located inside the box", ""),
        ("local_record_id", "Record used for local_climate_index in region_timeline_100yr.csv (may lie just outside the box)", ""),
    ], rrows, "The thirteen study regions",
        "Rectangular boxes used to group every table. A place belongs to the first box that contains it.", [],
        "The boxes are a convenience chosen for this collection, not natural or cultural units. Places outside every box have a blank region_id.")

    # ---- one row per region per period
    by_site = defaultdict(lambda: defaultdict(set))
    for r in dates:
        if r["usable"] == "yes" and r["region_id"]:
            by_site[r["region_id"]][r["period"]].add(r["site_id"])
    order = [p[1] for p in PERIODS]
    maps = {(r["region_id"], r["map_period"]): r for r in read_csv(OUT / "places/regional_model_climate.csv")}
    prow = []
    for rid, name, *_ in REGIONS:
        for i, (_, pid, label, old, young) in enumerate(PERIODS):
            sub = [r for r in rows if r["region_id"] == rid and r["period"] == pid]
            mean = lambda k: float(np.mean([r[k] for r in sub if r.get(k) is not None])) if any(r.get(k) is not None for r in sub) else None
            here = by_site[rid][pid]
            before = by_site[rid][order[i - 1]] if i else set()
            prow.append(dict(region_id=rid, period=pid, older_limit_calBP=min(old, 16000), younger_limit_calBP=max(young, 8000),
                             centuries=len(sub), regional_temp_C=mean("regional_temp_C"), regional_temp_vs_BA_C=mean("regional_temp_vs_BA_C"),
                             model_map_temp_C=num(maps[(rid, pid)]["temp_annual_C"]), model_map_winter_temp_C=num(maps[(rid, pid)]["temp_coldest_quarter_C"]),
                             model_map_precip_mm=num(maps[(rid, pid)]["precip_annual_mm"]),
                             pollen_july_temp_anomaly_C=mean("pollen_july_temp_anomaly_C"), local_climate_index=mean("local_climate_index"),
                             sea_level_m=mean("sea_level_m"), density_index=mean("density_index"), constant_population_index=mean("constant_population_index"),
                             n_dates=sum(r["n_dates"] for r in sub), dates_per_century=sum(r["n_dates"] for r in sub) / len(sub) if sub else None,
                             n_sites=len(here), sites_also_dated_in_previous_period=len(here & before) if i else None,
                             share_of_previous_sites_still_dated_pct=100 * len(here & before) / len(before) if i and before else None,
                             n_fauna_dates_extinct=sum(r["n_fauna_dates_extinct"] for r in sub), n_fauna_dates_surviving=sum(r["n_fauna_dates_surviving"] for r in sub)))
    write_table("region_period_summary.csv", [
        ("region_id", "Region (see regions.csv)", ""), ("period", "late_glacial, bolling_allerod, younger_dryas or early_holocene", ""),
        ("older_limit_calBP", "Start of the period within the study window", "cal BP"), ("younger_limit_calBP", "End of the period within the study window", "cal BP"),
        ("centuries", "Length of the period in 100-year bins: periods differ in length, so compare rates, not totals", "count"),
        ("regional_temp_C", "Average regional temperature (LGMR)", "deg C", 2), ("regional_temp_vs_BA_C", "The same relative to the Bolling-Allerod", "deg C", 2),
        ("model_map_temp_C", "Mean annual temperature of the region from the PaleoClim model map for the period (a second opinion; see places/regional_model_climate.csv)", "deg C", 1),
        ("model_map_winter_temp_C", "Mean temperature of the coldest three months from the same map", "deg C", 1),
        ("model_map_precip_mm", "Yearly precipitation from the same map", "mm", 0),
        ("pollen_july_temp_anomaly_C", "Average pollen-based July temperature anomaly", "deg C", 2),
        ("local_climate_index", "Average of the local record's index (positive = milder)", "standard deviations", 2),
        ("sea_level_m", "Average global sea level", "m", 1),
        ("density_index", "Average density of dated occupation (1 = the region's average over the whole window)", "ratio", 3),
        ("constant_population_index", "What that would be with no change in population", "ratio", 3),
        ("n_dates", "Usable dates with a median in the period", "count"), ("dates_per_century", "n_dates divided by centuries", "dates per 100 years", 1),
        ("n_sites", "Sites with a usable date in the period", "count"),
        ("sites_also_dated_in_previous_period", "How many of those sites also have a date in the period before", "count"),
        ("share_of_previous_sites_still_dated_pct", "Of the sites dated in the previous period, the share that also have a date in this one", "percent", 1),
        ("n_fauna_dates_extinct", "Dated finds of now-extinct large mammal species", "count"), ("n_fauna_dates_surviving", "Dated finds of surviving large mammal species", "count"),
    ], prow, "Before, during and after: each region in four periods",
        "The simplest way in: 13 regions by 4 periods. Start here, then open region_timeline_100yr.csv to see what the averages hide.",
        ["CL18", "CL57", "CL58", "CL21", "HU01", "HU02", "HU03", "HU04", "HU27", "HU36", "HU42"],
        "The temperature columns disagree with each other about the Younger Dryas, and that is real: the LGMR reconstruction is smooth (200-year steps, built mostly from ocean records) "
        "and shows a pause in warming where ice cores, pollen and the model maps show a return to cold. Working out which to trust, and why, is part of the exercise. "
        "Averages over periods of very different length (the early Holocene part is three times as long as the Younger Dryas). Site continuity is a floor: a site can be lived in without leaving a date.")
    for rid in ("LEV_S", "EUR_N", "NAM_E"):
        print("  ", rid, [(r["period"][:5], round(r["regional_temp_vs_BA_C"] or 0, 2), round(r["density_index"], 2), r["n_sites"], r["sites_also_dated_in_previous_period"]) for r in prow if r["region_id"] == rid])


if __name__ == "__main__":
    main()
