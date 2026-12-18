"""Large-mammal radiocarbon dates (calibrated) and ancient human DNA samples.

Run:  python -I scripts/build/build_life.py     (needs numpy, openpyxl)
"""
import csv
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import openpyxl  # noqa: E402

from calib import calibrate, summarise  # noqa: E402
from common import RAW, WINDOW_OLD, WINDOW_YOUNG, ascii_name, num, period_of, region_of, write_table  # noqa: E402

FAUNA_OLD = 20000   # the animal tables reach further back so declines before the Younger Dryas are visible
COMMON = {"Bison": "bison", "Equus": "horse", "Cervus": "red deer / elk (wapiti)", "Mammuthus": "mammoth", "Rangifer": "reindeer / caribou",
          "Ursus": "bear", "Alces": "moose / European elk", "Bos": "aurochs / cattle", "Canis": "wolf / dog", "Mammut": "mastodon",
          "Megaloceros": "giant deer", "Sus": "wild boar / pig", "Coelodonta": "woolly rhinoceros", "Capreolus": "roe deer",
          "Saiga": "saiga antelope", "Panthera": "lion", "Smilodon": "sabre-toothed cat", "Aenocyon": "dire wolf", "Camelops": "western camel",
          "Ovibos": "muskox", "Odocoileus": "white-tailed / mule deer", "Megalonyx": "Jefferson's ground sloth", "Paramylodon": "Harlan's ground sloth",
          "Arctodus": "short-faced bear", "Bootherium": "helmeted muskox", "Castoroides": "giant beaver", "Platygonus": "flat-headed peccary",
          "Cervalces": "stag-moose", "Haringtonhippus": "stilt-legged horse", "Ovis": "sheep", "Capra": "goat / ibex", "Dasypus": "armadillo",
          "Procapra": "gazelle (Asian)", "Vulpes": "fox", "Castor": "beaver", "Gulo": "wolverine", "Felis": "wildcat"}


def continent(lat, lon):
    if lat is None or lon is None:
        return ""
    if lon < -30:
        return "North America"
    return "Europe" if lon < 60 else "Asia"


def bin500(age):
    return int(math.floor(age / 500.0) * 500 + 250)


def megafauna():
    ws = openpyxl.load_workbook(RAW / "HU42_holarctic_megafauna_dates/MEGA14C_holarctic_mammal_radiocarbon.xlsx",
                                read_only=True, data_only=True)["MEGA14C_formatted"]
    it = ws.iter_rows(values_only=True)
    head = list(next(it))
    rows = []
    for vals in it:
        r = dict(zip(head, vals))
        age, err = num(r["Date"]), num(r["Error"])
        if age is None or err is None or err <= 0 or not (6500 <= age <= 16800):
            continue
        if str(r["Wild_Domesticated"]) == "domesticated" or str(r["Find"]) == "marine":
            continue
        genus = str(r["Genus"] or "").strip()
        lat, lon = num(r["Latitude"]), num(r["Longitude"])
        caveat = str(r["Caveat_Reliability"])
        rows.append(dict(
            lab_id=ascii_name(r["Code"]), genus=genus, species=ascii_name(r["Genus_Species"]), common_name=COMMON.get(genus, ""),
            family=ascii_name(r["Family"]), body_size="" if str(r["Body_Size"]) == "NA" else r["Body_Size"],
            global_status="" if str(r["Global_Status"]) == "NA" else r["Global_Status"],
            c14_age=age, c14_error=err, site_name=ascii_name(r["Site"]), country=ascii_name(r["Country"]), lat=lat, lon=lon,
            continent=continent(lat, lon), region_id=region_of(lat, lon), material=ascii_name(r["Material"]).lower(),
            reliability={"UNRELIABLE": "unreliable", "CAUTION": "caution", "DATED_FRACTION": "caution",
                         "UNCONFIRMED_PRETREATMENT": "caution"}.get(caveat, "no problem flagged"),
            reliability_note="" if str(r["Caveat_Type"]) == "NA" else ascii_name(r["Caveat_Type"]),
            reference=ascii_name(r["Primary_Reference"])[:120]))
    for start in range(0, len(rows), 1500):
        chunk = rows[start:start + 1500]
        med, old, young = summarise(calibrate([r["c14_age"] for r in chunk], [r["c14_error"] for r in chunk]))
        for i, r in enumerate(chunk):
            r["cal_median_BP"], r["cal_older_BP"], r["cal_younger_BP"] = int(med[i]), int(old[i]), int(young[i])
    rows = [r for r in rows if WINDOW_YOUNG <= r["cal_median_BP"] < FAUNA_OLD]
    rows.sort(key=lambda r: (r["continent"], r["genus"], -r["cal_median_BP"]))
    for i, r in enumerate(rows):
        r["fauna_id"] = f"F{i + 1:04d}"
        r["period"] = period_of(r["cal_median_BP"])

    write_table("animals/megafauna_dates.csv", [
        ("fauna_id", "Row identifier", ""), ("genus", "Genus. 'gen.' or 'cf.' mean the bone could not be identified to genus", ""),
        ("species", "Genus and species as given", ""), ("common_name", "Everyday name for the genus (added here)", ""),
        ("family", "Zoological family", ""), ("body_size", "megafauna (adults over about 45 kg) or mesofauna", ""),
        ("global_status", "Whether the species is extinct or extant today. A genus can survive on one continent and vanish from another", ""),
        ("continent", "North America, Europe (west of 60 E) or Asia, from the coordinates", ""),
        ("region_id", "Region (see regions.csv); blank if outside all regions", ""),
        ("site_name", "Find site", ""), ("country", "Country", ""), ("lat", "Latitude", "decimal degrees", 3), ("lon", "Longitude", "decimal degrees", 3),
        ("lab_id", "Laboratory number", ""), ("c14_age", "Radiocarbon age as measured", "radiocarbon years BP", 0),
        ("c14_error", "One-sigma laboratory uncertainty", "radiocarbon years", 0),
        ("cal_median_BP", "Middle of the calibrated age distribution (IntCal20)", "cal BP"),
        ("cal_older_BP", "Older end of the 95% range", "cal BP"), ("cal_younger_BP", "Younger end of the 95% range", "cal BP"),
        ("period", "Named period of cal_median_BP (blank before 16,000 is not used: ages before 14,650 are late_glacial)", ""),
        ("material", "Bone, tooth, dung and so on", ""),
        ("reliability", "The database authors' quality flag, simplified: no problem flagged, caution, or unreliable", ""),
        ("reliability_note", "Their reason, where given", ""), ("reference", "First publication of the date", ""),
    ], rows, "Radiocarbon dates on large mammals, 20,000-8,000 cal BP",
        "Each row is one dated bone, tooth or dung sample from a wild mammal in the Northern Hemisphere. Use it to ask when each animal was last present, and where.",
        ["HU42", "CL21"], "Reaches back to 20,000 cal BP, further than the other tables. Domestic animals and marine finds are removed. "
        "The youngest date for an animal is not the moment it died out: the last survivors are almost never found.")

    ok = [r for r in rows if r["reliability"] != "unreliable" and r["continent"] and not r["genus"].startswith(("cf.", "gen."))]
    counts = Counter((r["continent"], r["genus"], bin500(r["cal_median_BP"])) for r in ok)
    status = {}
    for r in ok:
        status.setdefault((r["continent"], r["genus"]), Counter())[r["global_status"] or "unknown"] += 1
    crow = [dict(continent=c, genus=g, common_name=COMMON.get(g, ""), bin500_calBP=b, period=period_of(b), n_dates=n)
            for (c, g, b), n in sorted(counts.items(), key=lambda kv: (kv[0][0], kv[0][1], -kv[0][2]))]
    write_table("animals/megafauna_counts_500yr.csv", [
        ("continent", "North America, Europe or Asia", ""), ("genus", "Genus", ""), ("common_name", "Everyday name", ""),
        ("bin500_calBP", "Midpoint of a 500-year bin (wider than the usual 100 years because dates are few)", "cal BP"),
        ("period", "Named period of the bin midpoint", ""), ("n_dates", "Dated finds whose calibrated median falls in the bin, excluding dates flagged unreliable", "count"),
    ], crow, "Dated finds of each large mammal per 500 years",
        "Counts by continent and genus. Bins with no finds are absent. A falling count can mean fewer animals, or fewer digs.", ["HU42"])

    last = []
    by = defaultdict(list)
    for r in ok:
        by[(r["continent"], r["genus"])].append(r)
    for (c, g), rs in sorted(by.items()):
        y = min(rs, key=lambda r: r["cal_median_BP"])
        last.append(dict(continent=c, genus=g, common_name=COMMON.get(g, ""), species_status=status[(c, g)].most_common(1)[0][0], n_dates=len(rs),
                         youngest_median_BP=y["cal_median_BP"], youngest_older_BP=y["cal_older_BP"], youngest_younger_BP=y["cal_younger_BP"],
                         youngest_period=y["period"], youngest_fauna_id=y["fauna_id"],
                         dates_before_younger_dryas=sum(1 for r in rs if r["cal_median_BP"] > 12850),
                         dates_during_younger_dryas=sum(1 for r in rs if 11650 < r["cal_median_BP"] <= 12850),
                         dates_after_younger_dryas=sum(1 for r in rs if r["cal_median_BP"] <= 11650)))
    write_table("animals/megafauna_last_dates.csv", [
        ("continent", "North America, Europe or Asia", ""), ("genus", "Genus", ""), ("common_name", "Everyday name", ""),
        ("species_status", "extinct or extant: the commonest status among this genus's dated species on this continent", ""),
        ("n_dates", "Dated finds 20,000-8,000 cal BP, excluding unreliable", "count"),
        ("youngest_median_BP", "Calibrated median of the youngest date in the window", "cal BP"),
        ("youngest_older_BP", "Older end of that date's 95% range", "cal BP"), ("youngest_younger_BP", "Younger end of that date's 95% range", "cal BP"),
        ("youngest_period", "Named period of the youngest date", ""), ("youngest_fauna_id", "Row of that date in megafauna_dates.csv", ""),
        ("dates_before_younger_dryas", "Dates older than 12,850", "count"), ("dates_during_younger_dryas", "Dates in 12,850-11,650", "count"),
        ("dates_after_younger_dryas", "Dates younger than 11,650 (down to 8,000 only)", "count"),
    ], last, "Youngest dated find of each large mammal, by continent",
        "A first look at who disappeared and when. Animals still alive today show dates right up to the 8,000 cut-off.", ["HU42", "CL21"],
        "With few dates the youngest one is a poor guide: an animal known from 5 dates will seem to vanish earlier than one known from 200.")
    print("  extinct genera, youngest date:", [(r["continent"][:2], r["genus"], r["youngest_median_BP"], r["n_dates"]) for r in last if r["species_status"] == "extinct" and r["n_dates"] >= 8])


def ancient_dna():
    with open(RAW / "HU06_ancient_dna_metadata/AADR_v66_annotation.tsv", encoding="utf-8", errors="replace", newline="") as f:
        rd = csv.reader(f, delimiter="\t")
        next(rd)
        best = {}
        for x in rd:
            age = num(x[10])
            if age is None or not (WINDOW_YOUNG <= age < WINDOW_OLD):
                continue
            snps = num(x[26]) or 0
            if x[2] not in best or snps > best[x[2]][0]:
                best[x[2]] = (snps, x)
    rows = []
    clean = lambda v: "" if v in ("..", "n/a", "") else ascii_name(v)
    for ind, (snps, x) in best.items():
        lat, lon = num(x[17]), num(x[18])
        method = x[9]
        rows.append(dict(individual_id=ascii_name(ind), genetic_id=ascii_name(x[0]), group_label=ascii_name(x[14]), locality=ascii_name(x[15]),
                         country=ascii_name(x[16]), lat=lat, lon=lon, region_id=region_of(lat, lon), date_mean_BP=num(x[10]), date_sd=num(x[11]),
                         period=period_of(num(x[10])),
                         date_basis="direct radiocarbon date on the skeleton" if method.startswith("Direct") else "inferred from archaeological context",
                         sex=clean(x[30]), y_haplogroup=clean(x[35]), mt_haplogroup=clean(x[38]), snps_covered=int(snps),
                         quality=clean(x[47])[:60], publication=clean(x[6])))
    rows.sort(key=lambda r: (r["region_id"] or "ZZZ", -r["date_mean_BP"]))
    write_table("people/ancient_dna_individuals.csv", [
        ("individual_id", "Identifier of the person", ""), ("genetic_id", "Identifier of the best data set for that person in the source archive", ""),
        ("group_label", "Label given by the geneticists: place, culture and period", ""), ("locality", "Site", ""), ("country", "Country", ""),
        ("lat", "Latitude", "decimal degrees", 3), ("lon", "Longitude", "decimal degrees", 3), ("region_id", "Region (see regions.csv)", ""),
        ("date_mean_BP", "Mean age of the individual", "cal BP", 0), ("date_sd", "Uncertainty of that age", "years", 0), ("period", "Named period of date_mean_BP", ""),
        ("date_basis", "Whether the skeleton itself was dated or the age comes from its archaeological layer", ""),
        ("sex", "Genetic sex: M, F or U (unknown)", ""), ("y_haplogroup", "Paternal lineage (males only)", ""), ("mt_haplogroup", "Maternal lineage", ""),
        ("snps_covered", "How many of about 1.2 million genome positions were read: a measure of data quality", "count"),
        ("quality", "The archive's assessment of the sample", ""), ("publication", "Short code of the publication", ""),
    ], rows, "People with ancient DNA, 16,000-8,000 cal BP",
        "One row per person whose genome has been published. Lineage labels let students see which groups appear, persist or are replaced.", ["HU06"],
        "This is sample information only, not genomes. Sampling is very uneven: where and when skeletons survive and get studied.")
    print("  aDNA individuals by region:", dict(Counter(r["region_id"] or "(none)" for r in rows)))


if __name__ == "__main__":
    megafauna()
    ancient_dna()
