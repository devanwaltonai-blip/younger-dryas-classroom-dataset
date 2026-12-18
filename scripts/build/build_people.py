"""Archaeological radiocarbon dates from seven databases, merged, calibrated and
summarised by site and by region.

Run:  python -I scripts/build/build_people.py     (needs numpy, openpyxl; xlrd optional)
"""
import csv
import io
import re
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402

from calib import GRID, STEP, calibrate, summarise, uncalibrate  # noqa: E402
from common import (BINS, CODING, RAW, REGIONS, WINDOW_OLD, WINDOW_YOUNG, ascii_name, bin100, norm_text, num,  # noqa: E402
                    period_of, read_csv, region_of, write_table)

C14_MIN, C14_MAX = 6500, 14300      # radiocarbon ages that can fall inside the window once calibrated
MAX_ERROR = 300                     # dates less precise than this are kept but marked unusable
PHASE_GAP = 200                     # radiocarbon years separating two occupation phases at one site

ISO2 = {"JO": "Jordan", "IL": "Israel", "PS": "Palestine", "SY": "Syria", "TR": "Turkey", "LB": "Lebanon", "IQ": "Iraq",
        "IR": "Iran", "EG": "Egypt", "CY": "Cyprus", "SA": "Saudi Arabia", "DZ": "Algeria", "MA": "Morocco", "TN": "Tunisia",
        "LY": "Libya", "KW": "Kuwait", "OM": "Oman", "AE": "United Arab Emirates", "YE": "Yemen", "QA": "Qatar", "BH": "Bahrain",
        "AM": "Armenia", "AZ": "Azerbaijan", "GE": "Georgia", "TM": "Turkmenistan", "ES": "Spain", "SD": "Sudan"}
SOURCES = {  # database label -> (source_id, priority; lower wins when the same lab number appears twice)
    "emedyd": ("HU27", 1), "NERD": ("HU02", 2), "MedAfriCarbon": ("HU36", 3), "Japan c14db": ("HU03", 4),
    "Palaeolithic Europe": ("HU04", 5), "Fishtail points": ("HU09", 6), "p3k14c": ("HU01", 7)}


def rows_from_sources():
    out = []

    def add(db, lab, site, country, lat, lon, age, err, material, taxon="", culture=""):
        age, err = num(age), num(err)
        lat, lon = num(lat), num(lon)
        if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180) or (lat == 0 and lon == 0):
            lat = lon = None          # a few source rows have typing errors in the coordinates
        if age is None or err is None or not (C14_MIN <= age <= C14_MAX) or err <= 0:
            return
        out.append(dict(source_db=db, lab_id=ascii_name(lab), site_name=ascii_name(site), country=ISO2.get(str(country).strip(), ascii_name(country)),
                        lat=lat, lon=lon, c14_age=age, c14_error=err, material=ascii_name(material).lower(),
                        taxon=ascii_name(taxon), culture_label=ascii_name(culture)))

    for r in read_csv(RAW / "HU27_east_mediterranean_yd_dates/emedyd_converted.csv"):
        add("emedyd", r["LabID"], r["SiteName"].lstrip("'"), r["Country"], r["Latitude"], r["Longitude"], r["CRA"], r["Error"], r["Material"], r["Species"])
    for r in read_csv(RAW / "HU02_near_east_radiocarbon/nerd.csv"):
        add("NERD", r["LabID"], r["SiteName"], r["Country"], r["Latitude"], r["Longitude"], r["CRA"], r["Error"], r["Material"], r["Species"])
    z = zipfile.ZipFile(RAW / "HU36_mediterranean_africa_radiocarbon/data_v1.0.3.zip")
    sites = {s["Site_ID"]: s for s in csv.DictReader(io.TextIOWrapper(z.open("siteTable.csv"), encoding="utf-8", errors="replace"))}
    for r in csv.DictReader(io.TextIOWrapper(z.open("dateTable.csv"), encoding="utf-8", errors="replace")):
        s = sites.get(r["Site_ID"], {})
        add("MedAfriCarbon", "" if r["Lab_ID"] == "NULL" else r["Lab_ID"], s.get("Site_Name", ""), s.get("Country", ""),
            s.get("Decimal_Degrees_Lat"), s.get("Decimal_Degrees_Long"), r["CRA"], r["Error"],
            "" if r["Material"] == "NULL" else r["Material"], "" if r["Species"] == "NULL" else r["Species"])
    for r in read_csv(RAW / "HU03_japan_radiocarbon/c14db_1.3.0.csv"):
        mat = " ".join(x for x in (r["Material"], r["MaterialDetails"]) if x and x != "NA")
        add("Japan c14db", r["LabCode"], r["SiteNameEn"], "Japan", r["Latitude"], r["Longitude"], r["CRA"], r["CRAError"], mat,
            "" if r["MaterialTaxa"] == "NA" else r["MaterialTaxa"])
    import openpyxl
    ws = openpyxl.load_workbook(RAW / "HU04_palaeolithic_europe_radiocarbon/radiocarbon-palaeolithic-europe-database-v33-extract.xlsx",
                                read_only=True, data_only=True)["All"]
    it = ws.iter_rows(values_only=True)
    next(it); head = [str(c).strip() if c else "" for c in next(it)]
    ix = {h: i for i, h in enumerate(head)}
    for r in it:
        if r[ix["Age"]] is None:
            continue
        add("Palaeolithic Europe", r[ix["labref"]] or "", r[ix["sitename"]] or "", r[ix["country"]] or "", r[ix["Lat"]], r[ix["Long"]],
            r[ix["Age"]], r[ix["pm"]], r[ix["sample"]] or "", culture=r[ix["Cult stage"]] or "")
    try:
        import xlrd
        sh = xlrd.open_workbook(RAW / "HU09_south_america_megafauna_fishtail/41467_2021_22506_MOESM4_ESM.xls").sheet_by_index(0)
        for i in range(2, sh.nrows):
            v = sh.row_values(i)
            add("Fishtail points", v[6], v[0], "", v[2], v[3], v[4], v[5], v[7], "fishtail point context")
    except ImportError:
        print("  xlrd not installed: skipping the South American fishtail-point dates")
    for r in read_csv(RAW / "HU01_p3k14c_radiocarbon/p3k14c_scrubbed_fuzzed.csv"):
        add("p3k14c", r["LabID"], r["SiteName"], r["Country"], r["Lat"], r["Long"], r["Age"], r["Error"], r["Material"], r["Taxa"])
    return out


def norm_lab(s):
    return re.sub(r"[^A-Z0-9]", "", s.upper())


def norm_site(s):
    s = re.sub(r"\b(tell|tel|tepe|abri|grotte|grotta|cueva|cave|site|rockshelter|rock shelter|höhle|hohle)\b", " ", s.lower())
    return re.sub(r"[^a-z0-9]", "", s)[:14]


def main():
    raw = rows_from_sources()
    print(f"  {len(raw)} dates in the radiocarbon range from {len(SOURCES)} databases:", dict(Counter(r['source_db'] for r in raw)))

    # --- drop the same measurement reported by more than one database ---
    raw.sort(key=lambda r: SOURCES[r["source_db"]][1])
    seen, dates = {}, []
    for r in raw:
        key = norm_lab(r["lab_id"])
        if len(key) >= 4 and not key.startswith(("NOLAB", "UNKNOWN", "NA")):
            k = (key, int(r["c14_age"]))
            if k in seen:
                seen[k]["n_databases"] += 1
                continue
            seen[k] = r
        r["n_databases"] = 1
        dates.append(r)
    print(f"  {len(dates)} after removing duplicates")

    # --- sites: same rounded position and similar name ---
    for r in dates:
        r["region_id"] = region_of(r["lat"], r["lon"])
        cell = (round(r["lat"], 1), round(r["lon"], 1)) if r["lat"] is not None and r["lon"] is not None else ("", "")
        r["_sitekey"] = (cell, norm_site(r["site_name"]) or r["lab_id"])
    site_ids = {k: f"S{i + 1:05d}" for i, k in enumerate(sorted({r["_sitekey"] for r in dates}, key=str))}
    for r in dates:
        r["site_id"] = site_ids[r["_sitekey"]]

    # --- material groups from the AI-assisted coding step, if it has been run ---
    groups = {}
    cache = CODING / "material_groups.csv"
    if cache.exists():
        groups = {r["text"]: r for r in read_csv(cache)}
    cultures = {}
    if (CODING / "culture_groups.csv").exists():
        cultures = {r["text"]: r["final_label"] for r in read_csv(CODING / "culture_groups.csv")}
    needs_correction = {"shell_marine": "no: marine shell needs a reservoir correction", "marine_animal": "no: sea animal needs a reservoir correction",
                        "shell_other": "no: shell of unknown or freshwater origin can date too old"}
    for r in dates:
        r["material_group"] = groups.get(norm_text(r["material"]), {}).get("final_label", "")
        r["culture_group"] = cultures.get(norm_text(r.get("culture_label", "")), "") if r.get("culture_label") else ""
        r["usable"] = "yes"
        if r["c14_error"] > MAX_ERROR:
            r["usable"] = "no: error over 300 years"
        elif r["material_group"] in needs_correction:
            r["usable"] = needs_correction[r["material_group"]]
        elif r["lat"] is None:
            r["usable"] = "no: no coordinates"

    # --- occupation phases: dates at one site within 200 radiocarbon years count once ---
    by_site = defaultdict(list)
    for r in dates:
        by_site[r["site_id"]].append(r)
    for sid, rs in by_site.items():
        rs.sort(key=lambda r: r["c14_age"])
        phase, last = 0, None
        for r in rs:
            if r["usable"] != "yes":
                r["site_phase"] = ""
                continue
            if last is None or r["c14_age"] - last > PHASE_GAP:
                phase += 1
            last = r["c14_age"]
            r["site_phase"] = f"{sid}-{phase}"
    phase_n = Counter(r["site_phase"] for r in dates if r["site_phase"])

    # --- calibrate ---
    gi = (GRID >= WINDOW_YOUNG) & (GRID < WINDOW_OLD)
    gbin = np.array([bin100(g) for g in GRID])
    region_spd = defaultdict(lambda: np.zeros(len(GRID)))
    for start in range(0, len(dates), 1500):
        chunk = dates[start:start + 1500]
        pdf = calibrate([r["c14_age"] for r in chunk], [r["c14_error"] for r in chunk])
        med, old, young = summarise(pdf)
        for i, r in enumerate(chunk):
            r["cal_median_BP"], r["cal_older_BP"], r["cal_younger_BP"] = int(med[i]), int(old[i]), int(young[i])
            if r["site_phase"] and r["region_id"]:
                region_spd[r["region_id"]] += pdf[i] / phase_n[r["site_phase"]]
    dates = [r for r in dates if WINDOW_YOUNG <= r["cal_median_BP"] < WINDOW_OLD]
    dates.sort(key=lambda r: (r["region_id"] or "ZZZ", r["site_id"], -r["cal_median_BP"]))
    for i, r in enumerate(dates):
        r["date_id"] = f"D{i + 1:05d}"
        r["period"] = period_of(r["cal_median_BP"])
    print(f"  {len(dates)} dates with a calibrated median inside the window; usable:", Counter(r['usable'].split(':')[0] for r in dates))

    # --- what a constant population would look like after calibration ---
    rng = np.random.default_rng(12850)
    true_ages = rng.uniform(6000, 18500, 40000)
    null = np.zeros(len(GRID))
    sim = uncalibrate(true_ages, rng)
    for start in range(0, len(sim), 2000):
        null += calibrate(sim[start:start + 2000], np.full(len(sim[start:start + 2000]), 50.0)).sum(axis=0)

    def to_bins(arr):
        return {b: float(arr[gbin == b].sum()) for b in BINS}
    null_b = to_bins(null)
    null_mean = sum(null_b.values()) / len(BINS)

    dens_rows = []
    med_count = Counter((r["region_id"], bin100(r["cal_median_BP"])) for r in dates if r["usable"] == "yes")
    site_count = defaultdict(set)
    for r in dates:
        if r["usable"] == "yes":
            site_count[(r["region_id"], bin100(r["cal_median_BP"]))].add(r["site_id"])
    for rid, name, *_ in REGIONS:
        b = to_bins(region_spd[rid])
        mean = sum(b.values()) / len(BINS)
        for k in BINS:
            dens_rows.append(dict(region_id=rid, bin_calBP=k, period=period_of(k), date_density=b[k],
                                  density_index=b[k] / mean if mean else None,
                                  constant_population_index=null_b[k] / null_mean,
                                  n_dates=med_count.get((rid, k), 0), n_sites=len(site_count.get((rid, k), ()))))

    # --- site table ---
    site_rows = []
    for sid, rs in by_site.items():
        rs = [r for r in rs if "date_id" in r]
        if not rs:
            continue
        ok = [r for r in rs if r["usable"] == "yes"]
        per = Counter(r["period"] for r in ok)
        pattern = "+".join(lbl for pid, lbl in (("late_glacial", "LG"), ("bolling_allerod", "BA"), ("younger_dryas", "YD"), ("early_holocene", "EH")) if per.get(pid))
        name = Counter(r["site_name"] for r in rs).most_common(1)[0][0]
        site_rows.append(dict(site_id=sid, site_name=name, country=rs[0]["country"], lat=rs[0]["lat"], lon=rs[0]["lon"], region_id=rs[0]["region_id"],
                              n_dates=len(rs), n_usable_dates=len(ok), oldest_median_BP=max(r["cal_median_BP"] for r in rs),
                              youngest_median_BP=min(r["cal_median_BP"] for r in rs),
                              n_phases=len({r["site_phase"] for r in ok}),
                              dates_late_glacial=per.get("late_glacial", 0), dates_bolling_allerod=per.get("bolling_allerod", 0),
                              dates_younger_dryas=per.get("younger_dryas", 0), dates_early_holocene=per.get("early_holocene", 0),
                              periods_present=pattern))
    site_rows.sort(key=lambda r: r["site_id"])

    src = sorted({SOURCES[r["source_db"]][0] for r in dates}) + ["CL21"]
    for r in dates:
        r["source_id"] = SOURCES[r["source_db"]][0]
    write_table("people/radiocarbon_dates.csv", [
        ("date_id", "Row identifier", ""),
        ("site_id", "Site the sample came from (see dated_sites.csv)", ""),
        ("site_name", "Site name as given by the database, accents removed", ""),
        ("country", "Country", ""),
        ("lat", "Latitude. United States and Canadian sites in p3k14c are moved to the county centre to protect them", "decimal degrees", 3),
        ("lon", "Longitude", "decimal degrees", 3),
        ("region_id", "Region (see regions.csv); blank if outside all regions", ""),
        ("lab_id", "Laboratory number of the measurement", ""),
        ("c14_age", "Radiocarbon age as measured (NOT a calendar age)", "radiocarbon years BP", 0),
        ("c14_error", "One-sigma laboratory uncertainty", "radiocarbon years", 0),
        ("cal_median_BP", "Middle of the calibrated calendar-age distribution (IntCal20)", "cal BP"),
        ("cal_older_BP", "Older end of the 95% calendar-age range", "cal BP"),
        ("cal_younger_BP", "Younger end of the 95% calendar-age range", "cal BP"),
        ("period", "Named period of cal_median_BP. If the 95% range crosses a boundary this label is uncertain", ""),
        ("material", "What was dated, as written in the database (lower case)", ""),
        ("material_group", "material sorted into one of eleven groups by two AI models, disagreements settled by a third review (see ai_coding/README.md)", ""),
        ("taxon", "Species or other label given by the database", ""),
        ("culture_label", "Archaeological culture as written in the European Palaeolithic database (blank for other databases)", ""),
        ("culture_group", "culture_label sorted into one of twelve groups by two AI models, disagreements settled by a third review (see ai_coding/README.md)", ""),
        ("site_phase", "Dates at one site within 200 radiocarbon years of each other share a phase and count once in date_density_100yr.csv", ""),
        ("usable", "yes, or the reason the date is left out of density counts", ""),
        ("source_db", "Database the row was taken from", ""),
        ("n_databases", "How many of the seven databases list this measurement", "count"),
        ("source_id", "Row in catalog/sources.csv", ""),
    ], dates, "Archaeological radiocarbon dates, 16,000-8,000 cal BP",
        "Every dated sample from an archaeological site in seven open databases whose calibrated age falls in the window. Each row is one laboratory measurement.", src,
        "Calibrated with IntCal20 for all rows, including the Southern Hemisphere, where the proper curve would make dates about 40 years younger. "
        "Sites are matched by rounded position and name, so one site can appear under two ids if databases spell it differently.")
    write_table("people/dated_sites.csv", [
        ("site_id", "Site identifier", ""), ("site_name", "Most common spelling", ""), ("country", "Country", ""),
        ("lat", "Latitude", "decimal degrees", 3), ("lon", "Longitude", "decimal degrees", 3), ("region_id", "Region (see regions.csv)", ""),
        ("n_dates", "Dates in the window", "count"), ("n_usable_dates", "Dates marked usable", "count"),
        ("oldest_median_BP", "Oldest calibrated median", "cal BP"), ("youngest_median_BP", "Youngest calibrated median", "cal BP"),
        ("n_phases", "Separate occupation phases (dates more than 200 radiocarbon years apart)", "count"),
        ("dates_late_glacial", "Usable dates with a median before 14,650", "count"),
        ("dates_bolling_allerod", "Usable dates with a median in 14,650-12,850", "count"),
        ("dates_younger_dryas", "Usable dates with a median in 12,850-11,650", "count"),
        ("dates_early_holocene", "Usable dates with a median after 11,650", "count"),
        ("periods_present", "Which periods have at least one usable date: LG, BA, YD, EH joined by +", ""),
    ], site_rows, "Dated archaeological sites",
        "One row per site, summarising its dates. Use periods_present to ask which sites were used before, during and after the Younger Dryas.", src,
        "Absence of a date is not absence of people: most sites have only a handful of dates.")
    write_table("people/date_density_100yr.csv", [
        ("region_id", "Region (see regions.csv)", ""), ("bin_calBP", "Midpoint of the 100-year bin", "cal BP"), ("period", "Named period", ""),
        ("date_density", "Summed calibrated probability of site phases in the bin: roughly, how many dated occupation phases fall in this century", "site phases", 3),
        ("density_index", "date_density divided by the region's average over the window (1 = average)", "ratio", 3),
        ("constant_population_index", "What density_index would look like if the true number of sites never changed: the bumps and dips come from the calibration curve alone", "ratio", 3),
        ("n_dates", "Usable dates whose calibrated median falls in the bin", "count"),
        ("n_sites", "Sites with at least one such date", "count"),
    ], dens_rows, "Density of dated occupation through time, by region",
        "A rough stand-in for how many people were around. Compare density_index with constant_population_index before reading any peak or dip as real.", src,
        "Date density reflects where archaeologists dig and what survives as well as how many people lived. Regions with few dates give noisy curves: check n_dates.")
    print("  dates per region:", dict(Counter(r["region_id"] or "(none)" for r in dates)))
    print("  site patterns:", Counter(r["periods_present"] for r in site_rows).most_common(10))


if __name__ == "__main__":
    main()
