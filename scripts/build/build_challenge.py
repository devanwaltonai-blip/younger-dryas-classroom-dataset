"""Questions where the quick answer is wrong.

Each question can be put to a person or an AI assistant with the tables attached. Both the
careless answer and the careful one are computed here from the classroom tables, so the
answer key can never drift from the data. Writes classroom/ai_challenge/questions.csv.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import META, OUT, read_csv, write_table, num  # noqa: E402

sys.stdout.reconfigure(encoding="ascii", errors="replace")
R = lambda rel: read_csv(OUT / rel)
mean = lambda xs: sum(xs) / len(xs)


def pearson(a, b):
    ma, mb = mean(a), mean(b)
    cov = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    return cov / (sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)) ** 0.5


def main():
    Q = []

    def add(qid, theme, question, tables, careless, careful, trap, method):
        Q.append({"question_id": qid, "theme": theme, "question": question, "tables": tables, "careless_answer": careless,
                  "careful_answer": careful, "trap": trap, "how_computed": method})

    rec = {r["record_id"]: r for r in R("climate/climate_records.csv")}
    g, n = rec["gisp2_temperature"], rec["ngrip_d18o"]
    drop_c = num(g["mean_bolling_allerod"]) - num(g["mean_younger_dryas"])
    drop_iso = num(n["mean_bolling_allerod"]) - num(n["mean_younger_dryas"])
    add("Q01", "units", "By how many degrees Celsius did Greenland cool, on average, from the Bolling-Allerod warm period to the Younger Dryas?",
        "climate/climate_records.csv",
        f"{drop_iso:.1f} degrees, taken from the NGRIP record",
        f"About {drop_c:.1f} degrees C, from the GISP2 temperature record. The NGRIP record changes by {drop_iso:.1f}, but its unit is per mil of oxygen isotopes, not degrees.",
        "Two Greenland records sit side by side. Only one is in degrees; the other is an isotope ratio that tracks temperature.",
        "mean_bolling_allerod minus mean_younger_dryas for gisp2_temperature and for ngrip_d18o")

    e = rec["antarctica_epica_temperature"]
    de = num(e["mean_younger_dryas"]) - num(e["mean_bolling_allerod"])
    add("Q02", "geography", "The Younger Dryas was a cold period. How much did Antarctica cool during it?",
        "climate/climate_records.csv",
        "It cooled, like Greenland (an assistant may even supply a number)",
        f"It did not cool. The EPICA record is {de:+.2f} degrees C warmer in the Younger Dryas than in the Bolling-Allerod. North and south moved in opposite directions.",
        "The question smuggles in a false assumption. The Younger Dryas was a North Atlantic event, not a global cooling.",
        "mean_younger_dryas minus mean_bolling_allerod for antarctica_epica_temperature")

    dates = R("people/radiocarbon_dates.csv")
    usable = sum(1 for r in dates if r["usable"] == "yes")
    add("Q03", "data quality", "How many radiocarbon dates can be used to study when people were present?",
        "people/radiocarbon_dates.csv",
        f"{len(dates):,}, the number of rows",
        f"{usable:,}. The other {len(dates) - usable:,} are flagged in the 'usable' column: errors over 300 years, shells and sea animals that date too old, or no coordinates.",
        "Not every row is fit for every question. Read the flag columns before counting.",
        "rows where usable == 'yes'")

    tl = R("region_timeline_100yr.csv")
    yd = [r for r in tl if r["period"] == "younger_dryas"]
    by = {}
    for r in yd:
        by[r["region_id"]] = by.get(r["region_id"], 0) + int(num(r["n_dates"]) or 0)
    top = max(by, key=by.get)
    low = min(by, key=by.get)
    add("Q04", "coverage", "Which region had the most people during the Younger Dryas?",
        "region_timeline_100yr.csv; regions.csv",
        f"{top}, because it has the most dates in the Younger Dryas ({by[top]:,})",
        f"The tables cannot answer this. {top} has the most dates ({by[top]:,}) and {low} the fewest ({by[low]:,}), but that measures how much archaeology has been done and published, not how many people lived there. The density index is scaled within each region and cannot be compared between regions.",
        "Counts of dates follow research effort. Only changes through time inside one region mean anything.",
        "sum of n_dates over Younger Dryas bins, by region")

    eur = [r for r in tl if r["region_id"] == "EUR_N" and r["density_index"] and r["greenland_temp_C"]]
    a = [num(r["greenland_temp_C"]) for r in eur]
    b = [num(r["density_index"]) for r in eur]
    r_all = pearson(a, b)
    r_diff = pearson([a[i + 1] - a[i] for i in range(len(a) - 1)], [b[i + 1] - b[i] for i in range(len(b) - 1)])
    add("Q05", "correlation", "How strongly does dated human activity in northern Europe follow Greenland temperature?",
        "region_timeline_100yr.csv",
        f"Correlation r = {r_all:.2f} across the 80 centuries, reported as the answer",
        f"r = {r_all:.2f} across all 80 centuries, but both series drift over 8,000 years. For century-to-century changes the correlation is r = {r_diff:.2f}. The two numbers answer different questions, and a careful answer gives both.",
        "Two series that both trend will correlate even if neither affects the other. Check the changes, not just the levels.",
        "Pearson r of greenland_temp_C with density_index for EUR_N; then the same on first differences")

    f = lambda col: {p: mean([num(r[col]) for r in tl if r["region_id"] == "EUR_N" and r["period"] == p and r[col]])
                     for p in ("bolling_allerod", "younger_dryas")}
    d = {c: f(c)["younger_dryas"] - f(c)["bolling_allerod"] for c in ("greenland_temp_C", "regional_temp_C", "pollen_july_temp_anomaly_C")}
    add("Q06", "which source", "Did northern Europe get colder in the Younger Dryas, and by how much?",
        "region_timeline_100yr.csv",
        f"One column is picked and reported, for example regional_temp_C: {d['regional_temp_C']:+.1f} degrees C (it got warmer)",
        f"The three temperature columns disagree. Greenland ice: {d['greenland_temp_C']:+.1f} C. Fossil pollen (July): {d['pollen_july_temp_anomaly_C']:+.1f} C. The smooth regional reconstruction: {d['regional_temp_C']:+.1f} C. The reconstruction blends many slow records and blurs abrupt events; the ice and pollen say colder.",
        "When sources disagree, say so and explain why. Picking one column hides the most interesting fact.",
        "Younger Dryas mean minus Bolling-Allerod mean of three columns for EUR_N")

    fauna = [r for r in R("animals/megafauna_dates.csv") if r["continent"] == "North America" and r["genus"] == "Equus" and r["cal_median_BP"]]
    any_y = min(fauna, key=lambda r: num(r["cal_median_BP"]))
    ok = [r for r in fauna if r["reliability"] == "no problem flagged"]
    ok_y = min(ok, key=lambda r: num(r["cal_median_BP"]))
    add("Q07", "last appearance", "When did horses die out in North America?",
        "animals/megafauna_dates.csv",
        f"{num(any_y['cal_median_BP']):,.0f} cal BP, the youngest horse date in the table",
        f"The youngest horse date is {num(any_y['cal_median_BP']):,.0f} cal BP (95% range {num(any_y['cal_older_BP']):,.0f} to {num(any_y['cal_younger_BP']):,.0f}); the youngest with no problem flagged is {num(ok_y['cal_median_BP']):,.0f}. Neither is the extinction date: with only {len(fauna)} dated horses, the last ones alive were almost certainly never found. Horses died out some unknown time after this.",
        "The youngest dated bone is not the last animal. Rare finds make extinction look earlier than it was.",
        "minimum cal_median_BP for genus Equus in North America, all rows and rows with reliability 'no problem flagged'")

    land = [r for r in R("land_and_sea/drowned_land_100yr.csv") if r["landscape_id"] == "D01"]
    rate = lambda p: mean([num(r["land_lost_this_century_km2"]) for r in land if r["period"] == p and r["land_lost_this_century_km2"]])
    add("Q08", "rates", "Was Doggerland drowning faster during the Younger Dryas or after it?",
        "land_and_sea/drowned_land_100yr.csv",
        "During the Younger Dryas, because that was the climate catastrophe",
        f"After it. Average loss was {rate('younger_dryas'):,.0f} km2 per century in the Younger Dryas against {rate('bolling_allerod'):,.0f} before and {rate('early_holocene'):,.0f} in the early Holocene. Cold slows ice melt, so sea-level rise slowed. Note that the sea-level curve here is a teaching curve built from scattered coral dates.",
        "Catastrophe for one system can be a pause for another. Compute the rate instead of assuming.",
        "mean land_lost_this_century_km2 by period for landscape D01")

    sm = {(r["region_id"], r["period"]): r for r in R("region_period_summary.csv")}
    lev = sm[("LEV_S", "younger_dryas")]
    sites = R("people/dated_sites.csv")
    lv = [r for r in sites if r["region_id"] == "LEV_S"]
    naive = 100 * sum(1 for r in lv if int(num(r["dates_younger_dryas"]) or 0) > 0) / len(lv)
    add("Q09", "denominators", "What share of sites in the southern Levant were occupied through the Younger Dryas?",
        "people/dated_sites.csv; region_period_summary.csv",
        f"{naive:.0f}%: sites with a Younger Dryas date divided by all {len(lv)} sites in the region",
        f"{num(lev['share_of_previous_sites_still_dated_pct']):.1f}% of the sites dated in the Bolling-Allerod also have a date in the Younger Dryas. Dividing by all sites mixes in villages founded thousands of years later. And a site with no Younger Dryas date may simply not have had the right layer dated.",
        "Choose the denominator on purpose. 'Carried on' only makes sense for sites that existed before.",
        "share_of_previous_sites_still_dated_pct for LEV_S; compared with sites having dates_younger_dryas > 0 over all LEV_S sites")

    myths = R("stories/myth_groups.csv")
    share = lambda rows: 100 * sum(1 for r in rows if int(r["n_flood"]) > 0) / len(rows)
    few = [r for r in myths if int(r["n_motifs"]) < 30]
    many = [r for r in myths if int(r["n_motifs"]) >= 120]
    add("Q10", "sampling", "What share of the world's peoples tell a great-flood story?",
        "stories/myth_groups.csv",
        f"{share(myths):.0f}% ({sum(1 for r in myths if int(r['n_flood']) > 0)} of {len(myths)})",
        f"{share(myths):.0f}% of the peoples in the catalogue have a flood motif recorded, but it depends on how much was written down: {share(few):.0f}% where fewer than 30 motifs are recorded ({len(few)} peoples) and {share(many):.0f}% where 120 or more are ({len(many)} peoples). The true share is unknown and probably higher than the headline.",
        "Absence of a record is not absence of a story. Check whether the count depends on how hard anyone looked.",
        "share of groups with n_flood > 0, overall and split by n_motifs")

    farm = [r for r in R("people/first_farming_sites.csv") if r["cal_BP"] and r["distance_from_abu_hureyra_km"]]
    x = [num(r["distance_from_abu_hureyra_km"]) for r in farm]
    y = [num(r["cal_BP"]) for r in farm]
    mx, my = mean(x), mean(y)
    slope = sum((a - mx) * (b - my) for a, b in zip(x, y)) / sum((a - mx) ** 2 for a in x)  # years per km
    far, old, young = max(x), max(y), min(y)
    add("Q11", "method", "How fast did farming spread from the Near East into Europe, in km per year?",
        "people/first_farming_sites.csv",
        f"{far / (old - young):.2f} km per year: the farthest site ({far:,.0f} km) divided by the time between the oldest and youngest dates",
        f"About {-1 / slope:.1f} km per year, from a straight line fitted through all {len(farm)} sites (each km from Abu Hureyra is about {-slope:.1f} years later). Using only the extreme sites throws away almost all the data, and a single line hides pauses at seas and mountains.",
        "Use all the points, and remember that an average speed is not a constant speed.",
        "least-squares slope of cal_BP on distance_from_abu_hureyra_km")

    row = min((r for r in dates if r["usable"] == "yes" and r["c14_age"] and abs(num(r["c14_age"]) - 10000) <= 5), key=lambda r: num(r["c14_error"]))
    add("Q12", "calibration", f"Sample {row['lab_id']} from {row['site_name']} has a radiocarbon age of {num(row['c14_age']):,.0f}. How many calendar years ago did it die?",
        "people/radiocarbon_dates.csv",
        f"{num(row['c14_age']):,.0f} years ago",
        f"About {num(row['cal_median_BP']):,.0f} calendar years before 1950, most likely between {num(row['cal_older_BP']):,.0f} and {num(row['cal_younger_BP']):,.0f}. Radiocarbon years are not calendar years: at this age the gap is about {num(row['cal_median_BP']) - num(row['c14_age']):,.0f} years.",
        "A radiocarbon age must be calibrated. Use the cal_ columns, and give the range.",
        "cal_median_BP, cal_older_BP and cal_younger_BP for the usable date nearest 10,000 radiocarbon years with the smallest error")

    # the sources are whatever the tables each question uses were built from
    used = {Path(t.strip()).stem for q in Q for t in q["tables"].split(";")}
    sources = sorted({sid for name in used for sid in json.loads((META / f"{name}.json").read_text(encoding="utf-8"))["sources"]})
    write_table("ai_challenge/questions.csv",
                [("question_id", "Question number", ""), ("theme", "The kind of mistake the question invites", ""),
                 ("question", "The question, to put to a person or an AI assistant with the tables attached", ""),
                 ("tables", "Tables needed", ""), ("careless_answer", "The answer a quick or over-confident analysis gives", ""),
                 ("careful_answer", "A defensible answer, computed from the tables by scripts/build/build_challenge.py", ""),
                 ("trap", "The general lesson", ""), ("how_computed", "The exact calculation behind the numbers", "")],
                Q, "Twelve questions where the quick answer is wrong",
                "A test set for AI assistants and for people. Each question has an obvious answer that is wrong or misleading, and a careful one. Use it to score how an assistant handles units, missing data, sampling bias and false assumptions.",
                sources,
                "The careful answers are one defensible reading, not the only one; a better answer than the key is possible and worth credit. Numbers are recomputed every time the tables are rebuilt.")
    for q in Q:
        print(q["question_id"], "|", q["careless_answer"][:80], "=>", q["careful_answer"][:200])


if __name__ == "__main__":
    main()
