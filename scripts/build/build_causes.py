"""What caused the Younger Dryas? Tables for testing the main ideas.

  meltwater  - sea-floor records from the two possible flood routes (St Lawrence, Mackenzie/Arctic)
  volcano    - tree-ring radiocarbon measurements that re-dated the Laacher See eruption
  impact     - the measurements that dated the Hiawatha crater in Greenland
  fire       - charcoal records: did burning change when the cold began?
  animals    - animal DNA in dated Arctic sediment samples

Run:  python -I scripts/build/build_causes.py     (needs numpy, pandas, openpyxl, xlrd)

Raw files are only read, never run. Zip archives are read in memory and never unpacked to disk.
"""
import csv
import io
import math
import re
import sys
import warnings
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.stdout.reconfigure(encoding="ascii", errors="replace")
warnings.filterwarnings("ignore", category=UserWarning)   # openpyxl complains about harmless spreadsheet extensions

import numpy as np  # noqa: E402
import openpyxl  # noqa: E402
import pandas as pd  # noqa: E402
import xlrd  # noqa: E402

from calib import calibrate, summarise  # noqa: E402
from common import BA_START, RAW, WINDOW_OLD, WINDOW_YOUNG, YD_END, YD_START, ascii_name, num, period_of, region_of, write_table  # noqa: E402

SERIES_OLD, SERIES_YOUNG = 17500, 6500      # point-by-point series are kept a little wider than the 16,000-8,000 window
ONSET_SPAN = 500                            # years either side of the Younger Dryas onset used for the "just before / just after" means


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def window_stats(points):
    """Means of a list of (age, value) in the named periods and in the 500 years either side of the onset."""
    def pick(old, young):
        return [v for a, v in points if young < a <= old]
    before, during, after = pick(BA_START, YD_START), pick(YD_START, YD_END), pick(YD_END, WINDOW_YOUNG)
    return dict(mean_before_YD=mean(before), n_before=len(before), mean_during_YD=mean(during), n_during=len(during),
                mean_after_YD=mean(after), n_after=len(after),
                mean_500yr_before_onset=mean(pick(YD_START + ONSET_SPAN, YD_START)),
                mean_500yr_after_onset=mean(pick(YD_START, YD_START - ONSET_SPAN)))


# ------------------------------------------------------------------------------------------------
# 1. Meltwater routing
# ------------------------------------------------------------------------------------------------
def read_pangaea(z, member):
    """Rows of a PANGAEA .tab file: a comment block ending in '*/', then a tab-separated table."""
    text = z.read(member).decode("utf-8", "replace").replace("\r\n", "\n")
    body = text.split("*/\n", 1)[1]
    return list(csv.DictReader(io.StringIO(body), delimiter="\t"))


def read_noaa_template(path):
    """Header lines (starting with #) and data rows of a NOAA template file."""
    head, rows, names = [], [], None
    for line in open(path, encoding="utf-8", errors="replace"):
        if line.startswith("#"):
            head.append(line.rstrip("\n"))
        elif line.strip():
            parts = [p.strip() for p in line.rstrip("\n").split("\t")]
            if names is None:
                names = parts
            else:
                rows.append(dict(zip(names, parts)))
    return head, rows


def header_value(head, key):
    for line in head:
        if line.startswith("# " + key + ":"):
            return line.split(":", 1)[1].strip()
    return ""


def meltwater():
    records, series = [], []

    def add(record_id, name, place, lat, lon, measured, unit, higher, age_scale, points, source, caveat):
        pts = sorted(((a, v) for a, v in points if a is not None and v is not None and SERIES_YOUNG <= a <= SERIES_OLD), reverse=True)
        if not pts:
            print("   no points in window for", record_id)
            return
        rec = dict(record_id=record_id, name=name, place=place, lat=lat, lon=lon, region_id=region_of(lat, lon), measured=measured, unit=unit,
                   higher_value_means=higher, age_scale=age_scale, n_points=len(pts), oldest_age_calBP=pts[0][0], youngest_age_calBP=pts[-1][0],
                   source_id=source, caveat=caveat)
        rec.update(window_stats(pts))
        records.append(rec)
        for a, v in pts:
            series.append(dict(record_id=record_id, age_calBP=a, value=v, period=period_of(a)))

    # --- CL41 Carlson et al. 2007: St Lawrence. Ages are given as "Age, Calendar KYrBP" -> x 1000 = cal BP -------------
    text = (RAW / "CL41_st_lawrence_outlet" / "carlson2007.txt").read_text(encoding="latin-1")
    cores = {m.group(1): (int(m.group(2)) + float(m.group(3)) / 60.0, -(int(m.group(4)) + float(m.group(5)) / 60.0))
             for m in re.finditer(r"Core (HU[\d-]+): (\d+)\D(\d+\.\d+)'N, (\d+)\D(\d+\.\d+)'W", text)}
    sections, cur = {}, None
    for line in text.split("DATA:", 1)[1].splitlines():
        m = re.match(r"^(\d)\.\s", line)
        if m:
            cur = int(m.group(1))
            sections[cur] = []
        elif cur and re.match(r"^\s*-?\d+\.\d+\s+\S", line):
            sections[cur].append([float(x) for x in line.split()])
    lat44, lon44 = cores["HU90031-044"]
    place44 = "Sea floor off the mouth of the St Lawrence, eastern Canada (core HU90031-044)"
    traces = ("The file calls this a tracer of where the river water came from, and does not spell out the direction. "
              "In the numbers it is higher during the Younger Dryas than before or after, which the authors read as river water from western Canada "
              "reaching the St Lawrence then.")
    carl_cav = "Only {n} measurements, each on a handful of tiny shells, so single points are noisy. Ages come from the authors' own age model and could be off by a century or more."
    add("SL_U_CA", "St Lawrence uranium/calcium", "Sea floor off the mouth of the St Lawrence, eastern Canada (cores HU90031-044 and HU90031-047)", lat44, lon44,
        "Uranium to calcium ratio (U/Ca) in the shells of floating plankton (foraminifera)", "ratio (the file does not give the unit)",
        traces, "Calendar ages given in the file", [(r[0] * 1000, r[1]) for r in sections[1]], "CL41",
        carl_cav.format(n=len(sections[1])) + " The file says the data are from two cores; the position given is that of core HU90031-044.")
    add("SL_MG_CA", "St Lawrence magnesium/calcium of sea water", place44, lat44, lon44,
        "Magnesium to calcium signal of the sea water, worked out from plankton shells (the file calls it 'D Mg/Ca (seawater)')", "mmol/mol",
        traces, "Calendar ages given in the file", [(r[0] * 1000, r[1]) for r in sections[2]], "CL41", carl_cav.format(n=len(sections[2])))
    add("SL_SR_ISO", "St Lawrence strontium isotopes", place44, lat44, lon44,
        "Strontium isotope ratio (87Sr/86Sr) in plankton shells", "ratio",
        "The file calls this a tracer of where the river water came from, and does not spell out the direction. "
        "The changes are tiny (fifth decimal place); the highest values come about 12,300 cal BP, inside the Younger Dryas, not at its start.",
        "Calendar ages given in the file", [(r[0] * 1000, r[1]) for r in sections[4]], "CL41",
        carl_cav.format(n=len(sections[4])) + " Differences between most points are about the size of the measurement error given in the file.")
    add("SL_D18O_SW", "St Lawrence oxygen isotopes of sea water", place44, lat44, lon44,
        "Oxygen isotope value of the surface sea water (delta 18O), worked out from plankton shells after allowing for temperature", "per mil",
        "LOWER means fresher surface water: river and melt water hold less of the heavy oxygen-18 than sea water does. So a drop means more fresh water arriving.",
        "Calendar ages given in the file", [(r[0] * 1000, r[3]) for r in sections[3]], "CL41",
        "A calculated value: it depends on a temperature estimate that has its own errors. About one point every 150 years.")

    # --- CL67 Sufke et al. 2021 (PANGAEA): lead isotopes with "Age [ka BP]" from the authors' age model ----------------
    zp = zipfile.ZipFile(next((RAW / "CL67_mackenzie_lead_isotopes").glob("*.zip")))
    lead_higher = ("The file does not say what a higher value means for meltwater. In general a higher ratio means lead that came from "
                   "older, uranium-rich continental rocks, so a sudden jump means the water or mud started coming from different land.")
    phases = {"authigenic": ("coatings that grew from the sea water, so it records lead dissolved in the water", "AUTH"),
              "detrital": ("the mud and rock grains themselves, so it records where the sediment came from", "DETR")}
    age_models = {}
    for core, member, depth_col, label in (("JPC15", "datasets/HLY1302-JPC15-JPC27_Isotopes.tab", "Depth comp [mcd]", "cores HLY1302 JPC15 and JPC27 joined together"),
                                           ("JPC9", "datasets/HLY1302-JPC9_Isotopes.tab", "Depth sed [m]", "core HLY1302 JPC9")):
        rows = read_pangaea(zp, member)
        # depth -> age table of this core, also used below to put the 2018 oxygen-isotope samples on the same age scale.
        # JPC15/27: the magnetic-measurement file lists an age for every centimetre. JPC9: the depths of the isotope samples themselves.
        src = read_pangaea(zp, "datasets/HLY1302-JPC15-JPC27_ARM.tab") if core == "JPC15" else rows
        by_d = defaultdict(list)
        for r in src:
            if num(r[depth_col]) is not None and num(r["Age [ka BP]"]) is not None:
                by_d[num(r[depth_col])].append(num(r["Age [ka BP]"]) * 1000)
        d = np.array(sorted(by_d))
        a = np.array([mean(by_d[x]) for x in d])
        age_models[core] = (d, a)
        print(f"   {core} age model: {len(d)} depth-age pairs, {d.min():.2f}-{d.max():.2f} m, ages increase with depth: {bool((np.diff(a) >= 0).all())}")
        if core == "JPC15":     # a few rows give an age that does not match their depth (typing slips in the file): leave them out
            ok = []
            for r in rows:
                dep, age = num(r[depth_col]), num(r["Age [ka BP]"])
                if dep is not None and age is not None and abs(float(np.interp(dep, d, a)) - age * 1000) > 100:
                    print(f"   left out {core} lead row at {dep} m: file age {age * 1000:.0f} but its depth implies {float(np.interp(dep, d, a)):.0f} ({r['Comment']})")
                else:
                    ok.append(r)
            rows = ok
        head = zp.read(member).decode("utf-8", "replace")
        m = re.search(r"LATITUDE: (-?[\d.]+) \* LONGITUDE: (-?[\d.]+)", head)
        lat, lon = float(m.group(1)), float(m.group(2))
        for phase, (what, tag) in phases.items():
            by_depth = defaultdict(list)
            for r in rows:
                if r["Comment"].startswith(phase) and num(r["206Pb/204Pb"]) is not None:
                    by_depth[(num(r[depth_col]), num(r["Age [ka BP]"]))].append(num(r["206Pb/204Pb"]))
            pts = [(age * 1000, round(mean(vs), 5)) for (_, age), vs in by_depth.items() if age is not None]
            add(f"BF_{core}_PB_{tag}", f"Beaufort Sea lead isotopes, {core}, {phase} part",
                f"Sea floor of the Beaufort Sea off the Mackenzie River, Arctic Canada ({label})", lat, lon,
                f"Lead isotope ratio (206Pb/204Pb) of the {phase} part of the sediment: {what}", "ratio", lead_higher,
                "Ages given in the file as 'Age [ka BP]' from the authors' age model (taken here to be calendar years before 1950)", pts, "CL67",
                "Repeat measurements of the same sample are averaged. Ages between dated levels are estimates and can be off by a century or more."
                + (" One measurement whose age and depth disagree in the file is left out." if core == "JPC15" and phase == "detrital" else "")
                + (" Few points: " + str(len(pts)) + " in the whole core." if phase == "detrital" else ""))

    # --- CL42 Keigwin et al. 2018: oxygen isotopes by DEPTH only. Ages are added from the CL67 age model of the same cores ---
    d18o_higher = ("LOWER means fresher surface water. The file's own summary calls the flood signal '18O-depleted water': melt water holds "
                   "less of the heavy oxygen-18. (Warmer water also lowers the value a little.)")
    for core, fname in (("JPC15", "keigwin2018-jpc15_27.txt"), ("JPC9", "keigwin2018-jpc9.txt")):
        head, rows = read_noaa_template(RAW / "CL42_mackenzie_beaufort_outlet" / fname)
        lat = mean([num(header_value(head, "Northernmost_Latitude")), num(header_value(head, "Southernmost_Latitude"))])
        lon = mean([num(header_value(head, "Easternmost_Longitude")), num(header_value(head, "Westernmost_Longitude"))])
        depths, ages = age_models[core]
        pts, outside = [], 0
        for r in rows:
            depth_m, v = num(r["depth"]) / 100.0, num(r["delta_18O_Nps"])
            if v is None:
                continue
            if not (depths.min() <= depth_m <= depths.max()):
                outside += 1
                continue
            pts.append((round(float(np.interp(depth_m, depths, ages))), v))
        print(f"   {core} oxygen isotopes: {len(pts)} samples given an age, {outside} outside the depth range of the age model")
        add(f"BF_{core}_D18O", f"Beaufort Sea oxygen isotopes, {core}",
            "Sea floor of the Beaufort Sea off the Mackenzie River, Arctic Canada (" + header_value(head, "Site_Name") + ")", lat, lon,
            "Oxygen isotope value (delta 18O) of the shells of the floating plankton Neogloboquadrina pachyderma", "per mil PDB", d18o_higher,
            "The file gives depth in the core only. Each depth was turned into an age here using the depth-to-age table published for the same core in source CL67",
            pts, "CL42",
            "The ages are our own step, not the 2018 authors': they come from a later study of the same core, so the timing of features can differ by "
            "100-300 years from the 2018 paper. Samples are 2-20 cm apart."
            + (" Only the bottom 2 m of this core was measured, so the record starts about 12,900 cal BP with a single sample older than the Younger Dryas." if core == "JPC9" else ""))

    records.sort(key=lambda r: r["record_id"])
    series.sort(key=lambda r: (r["record_id"], -r["age_calBP"]))
    write_table("causes/meltwater_records.csv", [
        ("record_id", "Short code for the record; links to meltwater_series.csv. SL = St Lawrence (eastern route), BF = Beaufort Sea (northern, Mackenzie route)", ""),
        ("name", "Plain name of the record", ""), ("place", "Where the sediment core was taken", ""),
        ("lat", "Latitude of the core", "decimal degrees", 3), ("lon", "Longitude of the core", "decimal degrees", 3),
        ("region_id", "Region (see regions.csv); blank if outside all regions. These are sea-floor cores, so the region is only the nearest land", ""),
        ("measured", "What was measured", ""), ("unit", "Unit of the values", ""),
        ("higher_value_means", "How to read the numbers: which direction means more fresh water, where the file lets us say", ""),
        ("age_scale", "Where the ages come from", ""),
        ("n_points", "Measurements between 17,500 and 6,500 cal BP", "count"),
        ("oldest_age_calBP", "Age of the oldest of those measurements", "cal BP", 0), ("youngest_age_calBP", "Age of the youngest", "cal BP", 0),
        ("mean_before_YD", "Average value in the warm period before the Younger Dryas (14,650-12,850 cal BP)", "same as unit", 5),
        ("n_before", "Measurements in that average", "count"),
        ("mean_during_YD", "Average value during the Younger Dryas (12,850-11,650 cal BP)", "same as unit", 5), ("n_during", "Measurements in that average", "count"),
        ("mean_after_YD", "Average value after the Younger Dryas (11,650-8,000 cal BP)", "same as unit", 5), ("n_after", "Measurements in that average", "count"),
        ("mean_500yr_before_onset", "Average value in the 500 years just before the cold began (13,350-12,850 cal BP)", "same as unit", 5),
        ("mean_500yr_after_onset", "Average value in the first 500 years of the cold (12,850-12,350 cal BP)", "same as unit", 5),
        ("source_id", "Source (see catalog/sources.csv)", ""), ("caveat", "The main weakness of this record", ""),
    ], records, "Meltwater records: which way did the water go?",
        "One row per sea-floor record from the two routes glacial meltwater could have taken when the Younger Dryas began: east down the St Lawrence "
        "to the Atlantic, or north down the Mackenzie River to the Arctic Ocean. Each row says what was measured, how to read it, and its average before, during and after.",
        ["CL41", "CL42", "CL67"],
        "A blank average means no measurements fall in that time. The two routes were studied by different teams who each argue for their own route; "
        "these tables let students compare the evidence but cannot settle it. Ages of sea-floor mud are uncertain by a century or more, which is as long as "
        "the events being timed. Left out: four St Lawrence series whose meaning the file does not explain well enough (carbon isotopes, sea temperature, and the "
        "raw shell values), bottom-dwelling shells and carbon isotopes from the Beaufort cores, Beaufort cores JPC2 and JPC6 (no ages in the files; one date each), "
        "and lead-isotope cores JPC19 and JPC32 (no age column in the file).")
    write_table("causes/meltwater_series.csv", [
        ("record_id", "Record code (see meltwater_records.csv)", ""),
        ("age_calBP", "Age of the sample. For the two BF_..._D18O records the age was worked out here from the sample's depth (see age_scale in meltwater_records.csv)", "cal BP", 0),
        ("value", "Measured value, in the unit given for that record in meltwater_records.csv", "see meltwater_records.csv"),
        ("period", "Named period of the age", ""),
    ], series, "Meltwater records, point by point",
        "Every measurement of every record in meltwater_records.csv between 17,500 and 6,500 cal BP, for plotting against time.",
        ["CL41", "CL42", "CL67"],
        "Records use different units, so plot each record_id on its own axis. Read higher_value_means in meltwater_records.csv before interpreting: "
        "for the oxygen-isotope records a DROP means more fresh water.")

    by = defaultdict(list)
    for s in series:
        by[s["record_id"]].append((s["age_calBP"], s["value"]))
    for r in records:
        seg = [f"{a:.0f}:{v:g}" for a, v in by[r["record_id"]] if 12400 <= a <= 13150]
        print(f"   {r['record_id']}: n={r['n_points']} before={r['mean_before_YD']} during={r['mean_during_YD']} after={r['mean_after_YD']}"
              f" | 500 before={r['mean_500yr_before_onset']} 500 after={r['mean_500yr_after_onset']}")
        print("      13,150-12,400:", " ".join(seg[:40]))


# ------------------------------------------------------------------------------------------------
# 2. Laacher See eruption
# ------------------------------------------------------------------------------------------------
def laacher_see():
    wb = openpyxl.load_workbook(RAW / "CL24_laacher_see_radiocarbon" / "laacher-see2021.xlsx", read_only=True, data_only=True)
    sheet = {ws.title.split(") ", 1)[-1]: [r for r in ws.iter_rows(values_only=True)] for ws in wb.worksheets}

    trees = {}
    for r in sheet["Supplementary Table 1"][2:]:
        if r[0] and r[1] and r[2]:
            loc = str(r[1])
            m = re.search(r"(\d+)\D(\d+)'([\d.]+)\"\s*N\D+?(\d+)\D(\d+)'([\d.]+)\"\s*E", loc)
            lat = lon = None
            if m:
                g = [float(x) for x in m.groups()]
                lat, lon = g[0] + g[1] / 60 + g[2] / 3600, g[3] + g[4] / 60 + g[5] / 3600
            place = ascii_name(loc.split("(")[0]).strip(" *") or "unknown"
            trees[str(r[0]).strip()] = dict(find_location="unknown" if place.lower().startswith("unknown") else place, lat=lat, lon=lon,
                                            material=re.sub(r"^Tree 1\W*", "", ascii_name(r[3])), buried_in=ascii_name(r[4]).strip("*? "))
    modelled = {}
    for r in sheet["Supplementary Table 8"][3:]:
        if r[2] and num(r[5]) is not None:
            modelled[str(r[2]).strip()] = (num(r[5]), num(r[6]))
    final = [r for r in sheet["Supplementary Table 8"] if r[0] and "D_Sequence" in str(r[0])]

    rows = []
    for name in ("Supplementary Table 2", "Supplementary Table 3", "Supplementary Table 4"):
        for r in sheet[name][2:]:
            if not r[0] or num(r[4]) is None:
                continue
            tree = str(r[0]).strip()
            lab = str(r[3]).strip()
            t = trees.get(tree, {})
            rows.append(dict(tree=tree, wood=tree.split()[0].lower(), find_location=t.get("find_location", ""), lat=t.get("lat"), lon=t.get("lon"),
                             region_id=region_of(t.get("lat"), t.get("lon")), material=t.get("material", ""),
                             tree_ring_number=num(r[1]), years_before_eruption=num(r[2]), rings_in_sample=num(r[6]),
                             lab_number=lab, c14_age=num(r[4]), c14_error=num(r[5]),
                             modelled_older_BP=modelled.get(lab, (None, None))[0], modelled_younger_BP=modelled.get(lab, (None, None))[1]))
    med, old, young = summarise(calibrate([r["c14_age"] for r in rows], [r["c14_error"] for r in rows]))
    for i, r in enumerate(rows):
        r["cal_median_BP"], r["cal_older_BP"], r["cal_younger_BP"] = int(med[i]), int(old[i]), int(young[i])
    rows.sort(key=lambda r: (r["tree"], -r["years_before_eruption"]))
    last = min((r for r in rows if r["modelled_older_BP"]), key=lambda r: r["years_before_eruption"])
    stated = (f"The file gives a modelled age of {last['modelled_older_BP']:.0f}-{last['modelled_younger_BP']:.0f} BP (95% range) for the last dated ring of Poplar 1, "
              f"which grew {last['years_before_eruption']:g} year before the eruption. The file does not state the eruption date itself in words, so none is given here.")
    write_table("causes/laacher_see_tree_rings.csv", [
        ("tree", "Name the researchers gave the tree. All three were buried by the eruption's ash flows", ""),
        ("wood", "Kind of tree, from its name", ""),
        ("find_location", "Where the tree was found, as far as the file says ('unknown' for Poplar 1)", ""),
        ("lat", "Latitude of the find spot (blank if unknown)", "decimal degrees", 4), ("lon", "Longitude of the find spot (blank if unknown)", "decimal degrees", 4),
        ("region_id", "Region (see regions.csv); blank if the find spot is unknown", ""),
        ("material", "What survives of the wood: charcoal, or wood with its cellulose intact", ""),
        ("tree_ring_number", "Which growth ring was sampled, counting outward from the centre of the trunk. Half numbers mean two rings were sampled together. Blank for one sample taken at the very centre (the pith)", "ring"),
        ("years_before_eruption", "How many years before the eruption this ring grew, from counting rings inward from the last one ('Yrs prior to LSE' in the file)", "years"),
        ("rings_in_sample", "Number of rings combined for this measurement (blank for the pith sample)", "count"),
        ("lab_number", "Laboratory number of the measurement (ETH = ETH Zurich)", ""),
        ("c14_age", "Radiocarbon age as measured", "radiocarbon years BP", 0), ("c14_error", "One-sigma laboratory uncertainty", "radiocarbon years", 0),
        ("cal_median_BP", "Added here: middle of the calendar-age range you get by calibrating this ONE measurement on its own (IntCal20)", "cal BP"),
        ("cal_older_BP", "Added here: older end of that 95% range", "cal BP"), ("cal_younger_BP", "Added here: younger end of that 95% range", "cal BP"),
        ("modelled_older_BP", "From the file, Poplar 1 only: older end of the 95% age range for this ring after matching the whole ring sequence to a reference tree-ring record", "BP", 0),
        ("modelled_younger_BP", "From the file, Poplar 1 only: younger end of that range", "BP", 0),
    ], rows, "Laacher See eruption: radiocarbon in the rings of trees it buried",
        "Each row is one radiocarbon measurement on one or a few growth rings of a tree killed and buried by the Laacher See volcano in Germany. "
        "This eruption was once suspected of setting off the Younger Dryas; these measurements were made to date it precisely.",
        ["CL24", "CL21"],
        "What it can show: the last ring of each tree grew just before the eruption, so dating the rings dates the eruption. One measurement alone is vague "
        "(compare cal_older_BP and cal_younger_BP: often more than a century apart). The trick is that the ring count fixes the spacing between samples exactly, "
        "so the whole wiggly series can be slid along a reference curve until it fits (see laacher_see_reference_curve.csv); that gives the narrow modelled_ ranges. "
        + stated + " Compare that with the start of the Younger Dryas used in this dataset (12,850 cal BP, itself uncertain by decades). "
        "What it cannot show: whether the eruption caused any cooling. Timing alone is not cause, and the table has no climate data. "
        "The cal_ columns were calculated here and are not the researchers' result.")
    print("   measurements per tree:", dict(Counter(r["tree"] for r in rows)), "| modelled ranges:", sum(1 for r in rows if r["modelled_older_BP"]))
    print("   file's D_Sequence row:", [x for x in final[0] if x is not None] if final else "not found")
    print("   " + stated)

    ref = []
    for r in sheet["Supplementary Table 9"]:
        if num(r[0]) is not None and num(r[1]) is not None and num(r[0]) > 5000:
            ref.append(dict(calendar_age_BP=num(r[0]), c14_age=num(r[1]), c14_error=num(r[2]), period=period_of(num(r[0]))))
    ref.sort(key=lambda r: -r["calendar_age_BP"])
    write_table("causes/laacher_see_reference_curve.csv", [
        ("calendar_age_BP", "Calendar age of the tree ring, one row per year", "BP (years before 1950)", 0),
        ("c14_age", "Radiocarbon age that a ring of this calendar age has (smoothed)", "radiocarbon years BP", 0),
        ("c14_error", "One-sigma uncertainty", "radiocarbon years", 0), ("period", "Named period of the calendar age", ""),
    ], ref, "Laacher See dating: the reference curve the buried trees were matched to",
        "Radiocarbon age against calendar age, year by year, from long-lived Swiss trees of the same time (the file's 'SWILM-14Cplus' record). "
        "Plot c14_age against calendar_age_BP, then plot a buried tree's c14_age against (a trial eruption date + years_before_eruption) and slide it until the wiggles line up.",
        ["CL24"],
        "The calendar ages of this reference were themselves worked out by the researchers, with a stated uncertainty of about 8 years; they are not counted back from today ring by ring. "
        "The curve is smoothed, as the file says (Savitzky-Golay filter).")
    print(f"   reference curve: {len(ref)} years, {ref[0]['calendar_age_BP']:.0f} to {ref[-1]['calendar_age_BP']:.0f} BP")


# ------------------------------------------------------------------------------------------------
# 3. Hiawatha crater
# ------------------------------------------------------------------------------------------------
def hiawatha():
    z = zipfile.ZipFile(next((RAW / "CL65_hiawatha_crater_dating").glob("*.zip")))
    rows = []

    # Data S1: argon-argon. Blocks headed "HW21-2016-QLnn: J = ..." then one row per laser heating step.
    ws = openpyxl.load_workbook(io.BytesIO(z.read("sciadv.abm2434_data_s1.xlsx")), read_only=True, data_only=True)["Data S1 Ar-Ar Hiawatha"]
    sample = None
    for r in ws.iter_rows(values_only=True, max_col=17):
        a = r[0]
        if isinstance(a, str) and a.startswith("HW21"):
            sample = a.split(":")[0].strip()
        elif isinstance(a, str) and re.match(r"^\d{5}-\d\d", a) and num(r[15]) is not None:
            rows.append(dict(method="argon-argon (40Ar/39Ar)", material="single grain, heated in steps with a laser", sample=sample, analysis_id=a.strip(),
                             grain_or_crystal=re.match(r"^\d{5}-\d\d", a).group(0), age_Ma=num(r[15]), age_error_Ma=num(r[16]),
                             age_type="step age: the age given by the argon gas released in one heating step",
                             laser_power_W=num(r[1]), pct_radiogenic_argon=num(r[14])))
    n_ar = len(rows)

    # Data S2: uranium-lead on zircon. The file has an .xlsx name but is in the old .xls format, so xlrd reads it.
    sh = xlrd.open_workbook(file_contents=z.read("sciadv.abm2434_data_s2_and_s3.xlsx")).sheet_by_name("Data S2 U-Pb Hiawatha")
    for i in range(sh.nrows):
        r = sh.row_values(i)
        if not (isinstance(r[0], str) and r[0].startswith("n63") and num(r[23]) is not None):
            continue
        m = re.match(r"^n\d+_(HW\d+-\d+)_@(\d+)", r[0])
        rows.append(dict(method="uranium-lead (U-Pb)", material="zircon crystal, one small spot measured with an ion beam", sample=m.group(1), analysis_id=r[0].strip(),
                         grain_or_crystal=m.group(1) + " z" + m.group(2), age_Ma=num(r[23]), age_error_Ma=num(r[24]),
                         age_type="206Pb/238U age: from uranium-238 decaying to lead-206",
                         pb207_pb206_age_Ma=num(r[25]), pb207_pb206_error_Ma=num(r[26]),
                         texture=ascii_name(r[31]), used_for_final_age=ascii_name(r[32]) or "no"))
    for i, r in enumerate(rows):
        r["measurement_id"] = f"HI{i + 1:03d}"
        r["younger_dryas_would_be_Ma"] = YD_START / 1e6
    write_table("causes/hiawatha_crater_dates.csv", [
        ("measurement_id", "Row identifier", ""), ("method", "Dating method: argon-argon or uranium-lead. Both are clocks based on slow radioactive decay", ""),
        ("material", "What was measured", ""), ("sample", "Sample label as given in the file (the file does not describe the samples further)", ""),
        ("grain_or_crystal", "The single grain or crystal measured. Argon: laboratory number without the step letter. Uranium-lead: sample plus crystal number", ""),
        ("analysis_id", "Laboratory label of this one measurement (a heating step, or a spot on a crystal)", ""),
        ("age_Ma", "Age given by this measurement", "million years (Ma)", 2), ("age_error_Ma", "One-sigma uncertainty of the age, as given in the file", "million years", 2),
        ("age_type", "Which kind of age this is", ""),
        ("laser_power_W", "Argon only: laser power of the heating step. Low-power first steps release loosely held gas and often give odd ages", "watts", 1),
        ("pct_radiogenic_argon", "Argon only: share of the argon-40 that came from radioactive decay rather than from air. Higher is more trustworthy", "%", 1),
        ("pb207_pb206_age_Ma", "Uranium-lead only: a second age from the same spot, from the ratio of two kinds of lead. Good for very old crystals; for young ones it is so imprecise that it can even come out below zero", "million years (Ma)", 1),
        ("pb207_pb206_error_Ma", "Uranium-lead only: its one-sigma uncertainty", "million years", 1),
        ("texture", "Uranium-lead only: what the crystal looks like. 'Recrystallized' and 'Porous' crystals were altered by the impact; 'Unaffected' ones kept their original structure", ""),
        ("used_for_final_age", "Uranium-lead only: whether the researchers used this spot for the 'younger' age (the impact) or the 'older' age (the original rock), in the file's words; 'no' if not marked", ""),
        ("younger_dryas_would_be_Ma", "For comparison: the start of the Younger Dryas (12,850 years ago) in the same unit", "million years (Ma)", 5),
    ], rows, "Hiawatha crater, Greenland: the measurements that dated the impact",
        "Each row is one age measurement on a mineral grain or zircon crystal collected at the Hiawatha impact crater, which lies under the Greenland ice. "
        "The crater was once proposed as the scar of an impact that set off the Younger Dryas. Students can check for themselves whether any measurement is close to 12,850 years.",
        ["CL65"],
        "Ages are in MILLIONS of years: 12,850 years is 0.01285 Ma. An impact melts and resets rock clocks, but often only partly, so ages scatter between the age of the "
        "original rock (about 1,900 million years) and the age of the impact; the youngest well-behaved group marks the impact. The file gives the individual measurements only: "
        "it does not state the final published age, so none is quoted here. The file does mark which uranium-lead spots were used for the 'younger' age. "
        "Columns that apply to one method are blank for the other. Reference-material measurements (Data S3) and the spreadsheet's plotting sheets are left out.")
    ar = np.array([r["age_Ma"] for r in rows[:n_ar]])
    young = [r for r in rows[n_ar:] if r["used_for_final_age"].startswith("Yes, younger")]
    a, e = np.array([r["age_Ma"] for r in young]), np.array([r["age_error_Ma"] for r in young])
    w = 1 / e ** 2
    print(f"   argon steps: {n_ar} on {len({r['grain_or_crystal'] for r in rows[:n_ar]})} grains; youngest {ar.min():.1f} Ma, median {np.median(ar):.1f}, "
          f"{int(((ar >= 55) & (ar <= 62)).sum())} steps between 55 and 62 Ma, {int((ar < 1).sum())} younger than 1 Ma")
    print(f"   uranium-lead spots: {len(rows) - n_ar}; {len(young)} marked 'younger concordia age': {a.min():.1f}-{a.max():.1f} Ma, "
          f"weighted mean (computed here) {float((a * w).sum() / w.sum()):.2f} +/- {float(w.sum() ** -0.5):.2f} Ma")


# ------------------------------------------------------------------------------------------------
# 4. Fire: charcoal
# ------------------------------------------------------------------------------------------------
def continent_of(lat, lon):
    """Very rough continent from coordinates, so sites outside the 13 region boxes still count."""
    if lat is None or lon is None or (isinstance(lat, float) and math.isnan(lat)):
        return ""
    if lon < -30:
        return "South America" if lat < 7 or (lat < 13 and lon > -77.5) else "North America"
    if lat < 0 and lon >= 110 or lat < 12 and lon >= 130:
        return "Oceania"
    if (lon < 34 and lat < 36) or (34 <= lon <= 52 and lat < 12):
        return "Africa"
    if lon < 60 and lat >= 36 and not (lon >= 26 and lat < 42) and not (lon >= 40 and lat < 48):
        return "Europe"
    return "Asia"


def fire():
    z = zipfile.ZipFile(RAW / "CL28_palaeofire_charcoal" / "rpd_csv_files.zip")

    def table(name):
        member = next(m for m in z.namelist() if m.startswith("rpd_csv_files/rpd_" + name + "_2022") and m.endswith(".csv"))
        return pd.read_csv(io.BytesIO(z.read(member)), encoding="utf-8-sig", low_memory=False)

    names = table("model_name_tb").set_index("ID_MODEL").model_name.to_dict()
    am = table("age_model_tb")
    print("   age-model table uses:", {names.get(k, k): int(v) for k, v in am.ID_MODEL.value_counts().items()})
    # the database's own new age models (calendar years BP). Prefer the IntCal20 one where a sample has two.
    am = am.dropna(subset=["median"]).sort_values("ID_MODEL", ascending=False).drop_duplicates("ID_SAMPLE")
    sa = table("sample_tb")
    sa["value"] = pd.to_numeric(sa.charcoal_measurement, errors="coerce")
    n_all_entities = sa.ID_ENTITY.nunique()
    sa = sa.merge(am[["ID_SAMPLE", "median"]], on="ID_SAMPLE").rename(columns={"median": "age"})
    n_aged_entities = sa.ID_ENTITY.nunique()
    sa = sa[(sa.value >= 0) & (sa.age >= WINDOW_YOUNG) & (sa.age <= WINDOW_OLD)].copy()
    n_window_entities = sa.ID_ENTITY.nunique()

    g = sa.groupby("ID_ENTITY").value
    sa["n"], sa["mu"], sa["sd"] = g.transform("size"), g.transform("mean"), g.transform("std")
    sa = sa[(sa.n >= 10) & (sa.sd > 0)].copy()
    sa["z"] = (sa.value - sa.mu) / sa.sd
    # same thing on a log scale, because charcoal counts have a few huge peaks
    minpos = sa[sa.value > 0].groupby("ID_ENTITY").value.min()
    haszero = sa.groupby("ID_ENTITY").value.min() <= 0
    shift = (minpos / 2).where(haszero.reindex(minpos.index), 0.0)
    sa["lv"] = np.log10(sa.value + sa.ID_ENTITY.map(shift))
    gl = sa.groupby("ID_ENTITY").lv
    sa["zlog"] = (sa.lv - gl.transform("mean")) / gl.transform("std")
    sa["bin"] = (np.floor(sa.age / 500.0) * 500 + 250).clip(upper=WINDOW_OLD - 250).astype(int)   # a sample exactly at 16,000 joins the oldest bin

    en = table("entity_tb")
    si = table("site_tb")[["ID_SITE", "site_name"]]
    un = table("unit_tb").set_index("ID_UNIT").UNIT.to_dict()
    en = en.merge(si, on="ID_SITE", how="left")
    en["continent"] = [continent_of(a, b) for a, b in zip(en.latitude, en.longitude)]
    en["region_id"] = [region_of(a, b) for a, b in zip(en.latitude, en.longitude)]
    sa = sa.merge(en[["ID_ENTITY", "ID_SITE", "continent", "region_id"]], on="ID_ENTITY")
    print(f"   records: {n_all_entities} in the database, {n_aged_entities} with a calendar age model, {n_window_entities} with samples in the window, "
          f"{sa.ID_ENTITY.nunique()} used (10 or more samples) at {sa.ID_SITE.nunique()} sites; {len(sa)} samples")

    # --- one row per record -----------------------------------------------------------------------
    def pmean(df, old, young, col="z"):
        s = df[(df.age <= old) & (df.age > young)][col]
        return (float(s.mean()) if len(s) else None), int(len(s))

    clean = lambda v: "" if str(v) in ("-777777", "-999999", "nan") else ascii_name(v)
    sites = []
    meta = en.set_index("ID_ENTITY")
    for eid, df in sa.groupby("ID_ENTITY"):
        m = meta.loc[eid]
        b, nb = pmean(df, BA_START, YD_START)
        d, nd = pmean(df, YD_START, YD_END)
        a, na = pmean(df, YD_END, WINDOW_YOUNG - 1)
        ob, _ = pmean(df, YD_START + ONSET_SPAN, YD_START)
        oa, _ = pmean(df, YD_START, YD_START - ONSET_SPAN)
        sites.append(dict(record_id=f"RPD{int(eid):04d}", site_name=clean(m.site_name), record_name=clean(m.entity_name), lat=float(m.latitude), lon=float(m.longitude),
                          continent=m.continent, region_id=m.region_id, deposit=clean(m.depositional_context), charcoal_measure=clean(m.TYPE),
                          unit=clean(str(un.get(m.ID_UNIT, "")).replace("\u00b5", "u").replace("\u03bc", "u")), n_samples=int(len(df)),
                          oldest_age_calBP=float(df.age.max()), youngest_age_calBP=float(df.age.min()),
                          mean_z_before_YD=b, n_before=nb, mean_z_during_YD=d, n_during=nd, mean_z_after_YD=a, n_after=na,
                          mean_z_500yr_before_onset=ob, mean_z_500yr_after_onset=oa))
    sites.sort(key=lambda r: (r["continent"], r["region_id"] or "ZZZ", r["site_name"], r["record_id"]))
    how = ("Method, exactly: (1) Ages are the database's own new age models (table rpd_age_model, median age; almost all built with the IntCal20 calibration curve, "
           "a few with IntCal13), which are in calendar years BP. Records that only have the original authors' ages were NOT used, because the files do not say whether "
           "those are calendar or radiocarbon years. That leaves about half of the database. (2) Samples dated 16,000-8,000 cal BP with a charcoal value of zero or more "
           "were kept. (3) A record needed at least 10 such samples. (4) Each record's values were turned into z-scores: subtract that record's own 16,000-8,000 average "
           "and divide by its own standard deviation. So 0 is that record's normal, +1 is one standard deviation more charcoal than normal. This is needed because records "
           "count charcoal in different ways and units.")
    write_table("causes/fire_sites.csv", [
        ("record_id", "Record identifier: RPD plus the database's entity number", ""), ("site_name", "Lake, bog or other site", ""),
        ("record_name", "Name of the core or sample series at that site (a site can have more than one)", ""),
        ("lat", "Latitude", "decimal degrees", 3), ("lon", "Longitude", "decimal degrees", 3),
        ("continent", "Continent, from the coordinates using rough boxes (Greenland and Central America count as North America; Turkey and the Near East as Asia)", ""),
        ("region_id", "Region (see regions.csv); blank if outside all regions", ""),
        ("deposit", "Kind of sediment the charcoal was in", ""), ("charcoal_measure", "How charcoal was counted: concentration, influx, raw count and so on", ""),
        ("unit", "Unit of the original values (um = micrometres)", ""),
        ("n_samples", "Samples between 16,000 and 8,000 cal BP", "count"),
        ("oldest_age_calBP", "Age of the oldest of those samples", "cal BP", 0), ("youngest_age_calBP", "Age of the youngest", "cal BP", 0),
        ("mean_z_before_YD", "Average charcoal z-score in the warm period before the Younger Dryas (14,650-12,850 cal BP)", "z-score", 2), ("n_before", "Samples in that average", "count"),
        ("mean_z_during_YD", "Average charcoal z-score during the Younger Dryas (12,850-11,650 cal BP)", "z-score", 2), ("n_during", "Samples in that average", "count"),
        ("mean_z_after_YD", "Average charcoal z-score after the Younger Dryas (11,650-8,000 cal BP)", "z-score", 2), ("n_after", "Samples in that average", "count"),
        ("mean_z_500yr_before_onset", "Average z-score in the 500 years just before the cold began (13,350-12,850 cal BP)", "z-score", 2),
        ("mean_z_500yr_after_onset", "Average z-score in the first 500 years of the cold (12,850-12,350 cal BP)", "z-score", 2),
    ], sites, "Charcoal records used for the fire index",
        "One row per charcoal record (a sediment core from a lake or bog). More charcoal in the mud means more burning nearby. Each row gives the record's average "
        "charcoal level, relative to its own normal, before, during and after the Younger Dryas.",
        ["CL28"],
        how + " A blank average means the record has no samples in that time; many records only begin after the ice age. "
        "Because 0 is each record's own average over whatever part of 16,000-8,000 it covers, a record that only covers the last few thousand years says nothing about the Younger Dryas. "
        "Sample ages are uncertain by a century or more, so a sample near 12,850 may sit on the wrong side of the line.")

    # --- 500-year bins by area: average samples within a record, then records within a site, then sites ------------
    per_rec = sa.groupby(["ID_ENTITY", "ID_SITE", "continent", "region_id", "bin"]).agg(z=("z", "mean"), zlog=("zlog", "mean"), n=("z", "size")).reset_index()
    per_site = per_rec.groupby(["ID_SITE", "continent", "region_id", "bin"]).agg(z=("z", "mean"), zlog=("zlog", "mean"), n_records=("ID_ENTITY", "nunique"), n=("n", "sum")).reset_index()
    out = []
    def area_rows(kind, area, df):
        for b, d in sorted(df.groupby("bin"), key=lambda kv: -kv[0]):
            out.append(dict(area_type=kind, area=area, bin500_calBP=int(b), period=period_of(b), charcoal_z=float(d.z.mean()), charcoal_z_log=float(d.zlog.mean()),
                            n_sites=int(len(d)), n_records=int(d.n_records.sum()), n_samples=int(d.n.sum())))
    area_rows("world", "World", per_site)
    for c, d in sorted(per_site.groupby("continent")):
        area_rows("continent", c, d)
    for rg, d in sorted(per_site[per_site.region_id != ""].groupby("region_id")):
        area_rows("region", rg, d)
    write_table("causes/fire_charcoal_500yr.csv", [
        ("area_type", "world, continent or region. The same records are counted at all three levels, so do not add them together", ""),
        ("area", "World, a continent name, or a region_id (see regions.csv). Continents use rough boxes and include sites outside the 13 regions", ""),
        ("bin500_calBP", "Midpoint of a 500-year bin: 12,750 means 13,000 to 12,500 cal BP", "cal BP"),
        ("period", "Named period of the bin midpoint. Careful: the bin 12,750 straddles the start of the Younger Dryas (12,850) and 11,750 straddles its end (11,650)", ""),
        ("charcoal_z", "Charcoal index: average z-score of the sites in this area and bin. 0 = normal for 16,000-8,000; above 0 = more burning than normal", "z-score", 3),
        ("charcoal_z_log", "The same index worked out on a log scale, which stops a few huge charcoal peaks from dominating. If the two columns disagree, trust neither", "z-score", 3),
        ("n_sites", "Sites contributing to this bin. With fewer than about 10 the index is too noisy to read", "count"),
        ("n_records", "Charcoal records contributing (a site can have more than one)", "count"), ("n_samples", "Samples contributing", "count"),
    ], out, "Fire index from charcoal, per 500 years",
        "Did burning change when the Younger Dryas began? For the world, each continent and each region: a charcoal index for every 500 years from 16,000 to 8,000 cal BP, "
        "built from hundreds of lake and bog records.",
        ["CL28"],
        how + " (5) In each 500-year bin, a record's samples were averaged, then records at the same site, then the sites in the area, so every site counts once. "
        "Bins with no sites are absent. Limits: bins are 500 years wide and do not line up with the start of the Younger Dryas, so use fire_sites.csv for a sharper before/after test. "
        "The number of sites grows from a few dozen at 16,000 to several hundred at 8,000 and most are in North America and Europe, so early bins and other continents rest on little. "
        "An index near 0 late in the window is partly built in, because most records' own averages are dominated by their many younger samples. "
        "More charcoal means more burning near the sites, not necessarily one big fire event.")

    # --- checks printed for the build log ---------------------------------------------------------
    world = [r for r in out if r["area_type"] == "world"]
    print("   world index by bin:", " ".join(f"{r['bin500_calBP']}:{r['charcoal_z']:+.2f}/{r['charcoal_z_log']:+.2f}(n={r['n_sites']})" for r in world))
    for cont in ("North America", "Europe"):
        print(f"   {cont}:", " ".join(f"{r['bin500_calBP']}:{r['charcoal_z']:+.2f}(n={r['n_sites']})" for r in out if r["area"] == cont))
    print("   records per continent:", dict(Counter(r["continent"] for r in sites)), "| per region:", dict(Counter(r["region_id"] or "(none)" for r in sites)))
    w = sa[(sa.age <= YD_START + ONSET_SPAN) & (sa.age > YD_START - ONSET_SPAN)].copy()
    w["side"] = np.where(w.age > YD_START, "before", "after")
    for col, label in (("z", "plain"), ("zlog", "log scale")):
        rec = w.pivot_table(index=["continent", "ID_SITE", "ID_ENTITY"], columns="side", values=col, aggfunc=["mean", "size"])
        rec = rec[(rec[("size", "before")] >= 2) & (rec[("size", "after")] >= 2)]
        change = (rec[("mean", "after")] - rec[("mean", "before")]).groupby(level=["continent", "ID_SITE"]).mean()
        for c, v in [("World", change)] + list(change.groupby(level="continent")):
            v = v.to_numpy()
            se = v.std(ddof=1) / math.sqrt(len(v)) if len(v) > 1 else float("nan")
            print(f"   onset test ({label}) {c}: {len(v)} sites with 2+ samples each side; mean change in index, first 500 yr of the Younger Dryas minus "
                  f"last 500 yr before: {v.mean():+.2f} +/- {se:.2f} (1 s.e.); {int((v > 0).sum())} sites up, {int((v < 0).sum())} down")


# ------------------------------------------------------------------------------------------------
# 5. Arctic environmental DNA
# ------------------------------------------------------------------------------------------------
EDNA_OLD = 20000    # like the animal bone tables, reach back to 20,000 so that declines before the Younger Dryas are visible


def arctic_edna():
    folder = RAW / "CL66_arctic_environmental_dna"

    def sheet(tag, name):
        ws = openpyxl.load_workbook(next(folder.glob(f"*MOESM{tag}_ESM.xlsx")), read_only=True, data_only=True)[name]
        rows = [r for r in ws.iter_rows(values_only=True) if any(v is not None for v in r)]
        return [dict(zip([str(h).strip() for h in rows[0]], r)) for r in rows[1:]]

    site = {int(r["Site ID"]): r for r in sheet(3, "sheet1")}
    meta = {r["Sample ID"]: r for r in sheet(4, "metadata")}
    dist = sheet(8, "distribution")
    lat_key = next(k for k in next(iter(site.values())) if k.startswith("Lat"))
    lon_key = next(k for k in next(iter(site.values())) if k.startswith("Long"))
    animals = [("Mmmoth", "mammoth"), ("Horse", "horse"), ("Woolly rhinoceros", "woolly_rhinoceros"), ("Bison", "bison"),
               ("Caribou", "reindeer"), ("Hare", "hare"), ("Wolf", "wolf"), ("Vole", "vole")]
    basis = {"C14 calibrated": "radiocarbon date on this sample, calibrated", "age-depth model": "worked out from dated levels above and below",
             "OSL": "luminescence date (time since the sand last saw light)", "Other": "other", "Surface sample": "surface sample"}
    rows, skipped = [], Counter()
    for d in dist:
        age_ka = d["Age (ka BP)"]
        if not isinstance(age_ka, (int, float)):
            skipped[str(age_ka)] += 1
            continue
        age = float(age_ka) * 1000
        if not (SERIES_YOUNG <= age <= EDNA_OLD):
            skipped["older than 20,000" if age > EDNA_OLD else "younger than 6,500"] += 1
            continue
        m = meta[d["Sample ID"]]
        s = site[int(m["Site ID"])]
        lat, lon = num(s[lat_key]), num(s[lon_key])
        r = dict(sample_id=ascii_name(d["Sample ID"]), site_code=ascii_name(m["Site abbreviation"]), site_name=ascii_name(s["Site"]), arctic_area=ascii_name(d["Region"]),
                 lat=lat, lon=lon, region_id=region_of(lat, lon), sediment=ascii_name(m["Sample type"]).lower(), age_calBP=age,
                 age_basis=basis.get(str(m["Age type"]), ascii_name(m["Age type"])), period=period_of(age))
        for col, name in animals:
            r[name] = int(d[col])
        r["n_animals_detected"] = sum(r[name] for _, name in animals)
        rows.append(r)
    rows.sort(key=lambda r: (r["arctic_area"], -r["age_calBP"]))
    write_table("causes/arctic_edna_animals.csv", [
        ("sample_id", "Sample identifier used by the researchers", ""), ("site_code", "Short code of the site", ""), ("site_name", "Site and country", ""),
        ("arctic_area", "The researchers' four areas: North Atlantic, Northwest and central Siberia, Northeast Siberia, North America", ""),
        ("lat", "Latitude of the site", "decimal degrees", 3), ("lon", "Longitude of the site", "decimal degrees", 3),
        ("region_id", "Region (see regions.csv); blank for most Arctic sites, which lie outside the 13 regions", ""),
        ("sediment", "permafrost (frozen ground) or lake sediment", ""),
        ("age_calBP", "Age of the sediment sample (the file's 'Age (ka BP)' times 1,000)", "cal BP", 0),
        ("age_basis", "How the sample was dated", ""),
        ("period", "Named period of the age (ages before 14,650 are late_glacial, back to 20,000 here)", ""),
        ("mammoth", "1 if woolly mammoth DNA was found in the sample, 0 if not", "0 or 1"), ("horse", "1 if horse DNA was found, 0 if not", "0 or 1"),
        ("woolly_rhinoceros", "1 if woolly rhinoceros DNA was found, 0 if not", "0 or 1"), ("bison", "1 if bison DNA was found, 0 if not", "0 or 1"),
        ("reindeer", "1 if reindeer (caribou) DNA was found, 0 if not", "0 or 1"), ("hare", "1 if hare DNA was found, 0 if not", "0 or 1"),
        ("wolf", "1 if wolf DNA was found, 0 if not", "0 or 1"), ("vole", "1 if vole DNA was found, 0 if not", "0 or 1"),
        ("n_animals_detected", "How many of the eight animals were found in the sample", "count"),
    ], rows, "Animal DNA in dated Arctic sediment, 20,000-6,500 cal BP",
        "Each row is one sample of frozen ground or lake mud from the Arctic, with its age and whether DNA of eight animals was found in it. "
        "Animals shed DNA into soil, so this tracks them without needing bones. Use it to ask whether mammoths, horses and others vanished at the Younger Dryas or carried on.",
        ["CL66"],
        "1 means DNA was detected; 0 means it was not detected in that sample, which is weaker than 'the animal was absent': DNA is patchy and breaks down. "
        "Old DNA can also be washed out of older ground into younger layers, so a late 'presence' needs support from several samples. Samples are few: count rows per period "
        "before comparing percentages (only about 10 samples fall in the warm period before the Younger Dryas). The source covers the last 50,000 years; samples older than 20,000 "
        "or younger than 6,500 cal BP, and samples without a number for an age ('modern', '>50'), are left out here. The file gives animal results for 495 of the study's 535 samples. "
        "Ages are taken to be calendar years BP: the file's age types are calibrated radiocarbon dates, age-depth models and a few luminescence dates. "
        "Not used: the plant table (132 plant groups), the DNA read counts, and a site-by-thousand-years table of 0s and 1s whose meaning the file does not explain.")
    print(f"   kept {len(rows)} of {len(dist)} samples; left out: {dict(skipped)}")
    print("   samples per period:", dict(Counter(r["period"] for r in rows)), "| per area:", dict(Counter(r["arctic_area"] for r in rows)),
          "| age basis:", dict(Counter(r["age_basis"] for r in rows)))
    for _, name in animals:
        parts = []
        for label, old, young in (("20-14.65k", EDNA_OLD, BA_START), ("B-A", BA_START, YD_START), ("YD", YD_START, YD_END), ("11.65-6.5k", YD_END, SERIES_YOUNG - 1)):
            sel = [r for r in rows if young < r["age_calBP"] <= old]
            parts.append(f"{label} {sum(r[name] for r in sel)}/{len(sel)}")
        youngest = min((r["age_calBP"] for r in rows if r[name]), default=None)
        print(f"   {name}: " + ", ".join(parts) + f" | youngest detection in table {youngest}")


if __name__ == "__main__":
    for step in (meltwater, laacher_see, hiawatha, fire, arctic_edna):
        print(step.__name__)
        step()
