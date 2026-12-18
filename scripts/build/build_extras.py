"""Smaller themed tables: European site lists, American stone points, the spread
of farming, wild crop ancestors and their climate, and world myths.

Run after ai_code.py:  python -I scripts/build/build_extras.py
(needs numpy, Pillow, openpyxl, xlrd; pandas for the myth tables)
"""
import io
import math
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402

from common import CODING, RAW, REGIONS, ascii_name, norm_text, num, read_csv, region_of, write_table  # noqa: E402
from rasters import PERIOD_FILES, Layer  # noqa: E402


def coded(name):
    path = CODING / f"{name}.csv"
    return {r["text"]: r["final_label"] for r in read_csv(path)} if path.exists() else {}


def km_between(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(a))


# ------------------------------------------------------------------ Europe


def europe_sites():
    import openpyxl
    groups = coded("culture_groups")
    wb = openpyxl.load_workbook(RAW / "HU05_final_palaeolithic_sites/DB_FinalPalSites_publ_red.xlsx", read_only=True, data_only=True)
    rows = list(wb[wb.sheetnames[1]].iter_rows(values_only=True))
    h = {c: i for i, c in enumerate(rows[0])}
    out = []
    for r in rows[1:]:
        lat, lon = num(r[h["LAT"]]), num(r[h["LONG"]])
        a, y = int(num(r[h["GI-1d-a"]]) or 0), int(num(r[h["GS-1"]]) or 0)
        general = any(int(num(r[h[c]]) or 0) for c in ("GI-1d-a_GS-1", "GS-1_PB", "GI-1d-a_GS-1_PB"))
        phase = {(1, 1): "allerod and younger dryas", (1, 0): "allerod only", (0, 1): "younger dryas only"}.get((a, y), "not dated to one phase")
        out.append(dict(fp_site_id=f"FP{int(r[h['ID']]):04d}", site_name=ascii_name(r[h["SITES"]]), country=ascii_name(r[h["COUNTRY"]]),
                        province=ascii_name(r[h["PROVINCE"]]), lat=lat, lon=lon, region_id=region_of(lat, lon),
                        coordinate_precision={0: "not known", 1: "exact", 2: "nearby", 3: "nearest village"}.get(int(num(r[h["CoorPrec"]]) or 0), ""),
                        attribution=ascii_name(r[h["ATTRIBUTION"]]), culture_group=groups.get(norm_text(r[h["ATTRIBUTION"]]), ""),
                        allerod=a, younger_dryas=y, general_dating_only="yes" if general and not (a or y) else "no", phase=phase))
    write_table("people/europe_late_palaeolithic_sites.csv", [
        ("fp_site_id", "Site identifier in this table (not the same as site_id in dated_sites.csv)", ""), ("site_name", "Site name", ""),
        ("country", "Country", ""), ("province", "Province or state", ""), ("lat", "Latitude", "decimal degrees", 3), ("lon", "Longitude", "decimal degrees", 3),
        ("region_id", "Region (see regions.csv)", ""), ("coordinate_precision", "How well the position is known", ""),
        ("attribution", "Archaeological culture as written by the regional specialist", ""),
        ("culture_group", "attribution sorted into one of twelve groups by two AI models, disagreements settled by a third review (see ai_coding/README.md)", ""),
        ("allerod", "1 if the finds are assigned to the warm Allerod interval (Greenland Interstadial 1d-a, about 14,000-12,850 cal BP)", "0 or 1"),
        ("younger_dryas", "1 if the finds are assigned to the Younger Dryas (Greenland Stadial 1, about 12,850-11,650 cal BP)", "0 or 1"),
        ("general_dating_only", "yes if the site can only be placed somewhere in the Final Palaeolithic or its transition to the Holocene", ""),
        ("phase", "allerod only, younger dryas only, allerod and younger dryas, or not dated to one phase", ""),
    ], out, "Late Palaeolithic sites of western and central Europe by phase",
        "1,788 find spots assigned by regional specialists to the warm phase before the Younger Dryas, to the Younger Dryas itself, or both. "
        "Unlike the radiocarbon tables, most of these sites are dated by the style of their stone tools.", ["HU05"],
        "Coverage follows where the specialists worked: dense in Germany, the Netherlands and Poland, thin elsewhere. "
        "A site dated by tool style inherits every assumption about when that style was made.")
    print("  europe phases:", dict(Counter(r["phase"] for r in out)), "| culture groups:", dict(Counter(r["culture_group"] for r in out)))


# ------------------------------------------------------------------ North American points

POINT_GROUPS = [  # group, label, order, usual age, relation to the Younger Dryas
    ("clovis", "Clovis", 1, "about 13,300-12,800", "ends about when the Younger Dryas begins"),
    ("later_fluted", "Later fluted points (Cumberland, Redstone, Barnes, Gainey)", 2, "about 12,800-12,400", "early Younger Dryas"),
    ("unfluted_lanceolate", "Unfluted lance-shaped points (Quad, Beaver Lake, Suwannee, Simpson)", 2, "about 12,800-12,400", "early to middle Younger Dryas"),
    ("dalton_and_related", "Dalton and relatives", 3, "about 12,500-11,400", "later Younger Dryas into the first centuries of the Holocene"),
    ("early_archaic", "Early Archaic notched points", 4, "after about 11,500", "after the Younger Dryas"),
    ("fluted_untyped", "Fluted, type not given", "", "about 13,300-12,400", "Clovis or later fluted: cannot be placed"),
    ("untyped_or_unknown", "Type not given or unclear", "", "", "cannot be placed"),
]


def paleoindian_points():
    groups = coded("point_type_groups")
    order = {g: o for g, _, o, _, _ in POINT_GROUPS}
    src = read_csv(RAW / "HU38_southeast_us_fluted_points/PIDBA_SE_Attributes.csv")
    out = []

    def size(r, col, flag):
        v = num(r[col])
        return v if v and v > 0 and str(r.get(flag, "")).strip().lower() not in ("1", "true", "yes", "y", "x") else None

    for r in src:
        g = groups.get(norm_text(r["PointType"]), "") if r["PointType"].strip() else "untyped_or_unknown"
        lat, lon = num(r["Lat_CountyCentroid"]), num(r["Long_CountyCentroid"])
        out.append(dict(point_id=r["PIDB_ID"], state=r["State"], county=ascii_name(r["County"]), county_lat=lat, county_lon=lon,
                        point_type=ascii_name(r["PointType"]), database_type_group=r["PointTypeGeneral"].replace("_", " / "), point_group=g,
                        sequence_order=order.get(g, ""), raw_material=ascii_name(r["RawMaterialGeneral"]),
                        length_mm=size(r, "MaxLength", "MLIncomplete"), width_mm=size(r, "MaxWidth", "MWIncomplete"),
                        thickness_mm=size(r, "MaxThickness", "MTIncomplete"), base_width_mm=size(r, "BasalWidth", "BWIncomplete"),
                        reworked=r["Reworked"].strip()))
    write_table("people/paleoindian_points.csv", [
        ("point_id", "Identifier in the Paleoindian Database of the Americas", ""), ("state", "US state", ""), ("county", "County where the point was found", ""),
        ("county_lat", "Latitude of the county centre (exact find spots are not published)", "decimal degrees", 3),
        ("county_lon", "Longitude of the county centre", "decimal degrees", 3),
        ("point_type", "Type name as recorded", ""), ("database_type_group", "The database's own grouping, where it gives one", ""),
        ("point_group", "point_type sorted into one of seven groups by two AI models, disagreements settled by a third review (see ai_coding/README.md and paleoindian_point_groups.csv)", ""),
        ("sequence_order", "Rough order in time of the group: 1 oldest, 4 youngest; blank if it cannot be placed", ""),
        ("raw_material", "Stone the point is made of", ""),
        ("length_mm", "Length, only where the point is complete along that dimension", "mm", 1), ("width_mm", "Greatest width, where complete", "mm", 1),
        ("thickness_mm", "Greatest thickness, where complete", "mm", 1), ("base_width_mm", "Width of the base, where complete", "mm", 1),
        ("reworked", "Whether the point was resharpened or reworked, as recorded", ""),
    ], out, "Paleoindian stone points of the southeastern United States",
        "Nine thousand spear points recorded from private and museum collections. Point styles changed through the Younger Dryas, so counting styles is a way to "
        "follow people where almost nothing is radiocarbon dated.", ["HU38"],
        "Points are surface finds collected by many people: counties with keen collectors and ploughed fields have more. The styles are not dated one by one; "
        "see paleoindian_point_groups.csv for their approximate ages.")
    n = Counter(r["point_group"] for r in out)
    write_table("people/paleoindian_point_groups.csv", [
        ("point_group", "Group used in paleoindian_points.csv", ""), ("label", "Plain name", ""),
        ("sequence_order", "Rough order in time: 1 oldest", ""), ("usual_age_calBP", "Approximate age range usually given for the style in the Southeast", "cal BP"),
        ("relation_to_younger_dryas", "Where that falls relative to the Younger Dryas (12,850-11,650)", ""), ("n_points", "Points in this group", "count"),
    ], [dict(point_group=g, label=l, sequence_order=o, usual_age_calBP=a, relation_to_younger_dryas=rel, n_points=n.get(g, 0)) for g, l, o, a, rel in POINT_GROUPS],
        "Point style groups and their approximate ages",
        "A lookup for paleoindian_points.csv. Read the ages as a teaching approximation.", ["HU38"],
        "The age ranges are rounded from the general archaeological literature, not taken from the point database, and specialists disagree by centuries. "
        "Very few of these styles have been found with datable material in the Southeast. The middle groups overlap in time.")
    by = defaultdict(Counter)
    where = {}
    for r in out:
        k = (r["state"], r["county"])
        by[k][r["point_group"]] += 1
        where[k] = (r["county_lat"], r["county_lon"])
    crow = []
    for k in sorted(by):
        c = by[k]
        crow.append(dict(state=k[0], county=k[1], county_lat=where[k][0], county_lon=where[k][1], n_points=sum(c.values()),
                         **{f"n_{g}": c.get(g, 0) for g, *_ in POINT_GROUPS}))
    write_table("people/paleoindian_points_by_county.csv", [
        ("state", "US state", ""), ("county", "County", ""), ("county_lat", "Latitude of the county centre", "decimal degrees", 3),
        ("county_lon", "Longitude of the county centre", "decimal degrees", 3), ("n_points", "All recorded points", "count"),
        *[(f"n_{g}", f"Points in group: {l}", "count") for g, l, *_ in POINT_GROUPS],
    ], crow, "Paleoindian points counted by county", "The point table summed for mapping.", ["HU38"],
        "Counts depend heavily on how much collecting and recording was done in each county.")
    print("  point groups:", dict(n))


# ------------------------------------------------------------------ farming


def first_farming():
    import xlrd
    sh = xlrd.open_workbook(RAW / "HU25_first_farming_dates/pinhasi2005_table_s1_neolithic_sites.xls").sheet_by_index(0)
    origin = (35.87, 38.40)       # Abu Hureyra, on the Euphrates
    out = []
    for i in range(2, sh.nrows):
        v = sh.row_values(i)
        lat, lon, c14, cal = num(v[1]), num(v[2]), num(v[9]), num(v[11])
        if None in (lat, lon, c14, cal) or not str(v[5]).strip():
            continue
        out.append(dict(site_name=ascii_name(v[3]), country=ascii_name(v[5]), area=ascii_name(v[4]), lat=lat, lon=lon, region_id=region_of(lat, lon),
                        culture_or_period=ascii_name(v[6]), lab_id=ascii_name(v[8]), c14_age=c14, c14_error=num(v[10]), cal_BP=cal, cal_error=num(v[12]),
                        material=ascii_name(v[13]).lower(), distance_from_abu_hureyra_km=km_between(*origin, lat, lon)))
    out.sort(key=lambda r: r["distance_from_abu_hureyra_km"])
    for i, r in enumerate(out):
        r["farm_site_id"] = f"NF{i + 1:03d}"
    write_table("people/first_farming_sites.csv", [
        ("farm_site_id", "Row identifier", ""), ("site_name", "Site", ""), ("country", "Country", ""), ("area", "Broad area given by the source", ""),
        ("lat", "Latitude", "decimal degrees", 2), ("lon", "Longitude", "decimal degrees", 2), ("region_id", "Region (see regions.csv)", ""),
        ("culture_or_period", "Culture or period label from the source", ""), ("lab_id", "Laboratory number of the date", ""),
        ("c14_age", "Radiocarbon age of the earliest farming layer", "radiocarbon years BP", 0), ("c14_error", "Laboratory uncertainty", "radiocarbon years", 0),
        ("cal_BP", "Calibrated age as published by the source in 2005", "cal BP", 0), ("cal_error", "Uncertainty of the calibrated age", "years", 0),
        ("material", "What was dated", ""),
        ("distance_from_abu_hureyra_km", "Straight-line (great-circle) distance from Abu Hureyra on the Syrian Euphrates, calculated here", "km", 0),
    ], out, "Earliest farming sites from the Near East to Europe",
        "The oldest dated farming settlement at each of about 730 places. Plot age against distance to see how fast farming spread after the Younger Dryas ended.",
        ["HU25"], "Calibrated ages are the source's own (2005 calibration), so they can differ by a century or two from the IntCal20 ages elsewhere in this collection. "
        "Straight-line distance ignores seas and mountains. Abu Hureyra is one reasonable starting point, not a proven origin.")
    near = [r for r in out if r["distance_from_abu_hureyra_km"] < 300]
    far = [r for r in out if r["distance_from_abu_hureyra_km"] > 3000]
    print(f"  farming: {len(out)} sites; mean cal BP within 300 km {np.mean([r['cal_BP'] for r in near]):.0f} (n={len(near)}), beyond 3000 km {np.mean([r['cal_BP'] for r in far]):.0f} (n={len(far)})")


# ------------------------------------------------------------------ crop ancestors

SPECIES = {  # file stem -> (scientific name, common name, why it matters)
    "hordeum_spontaneum": ("Hordeum spontaneum", "wild barley", "cereal: ancestor of barley"),
    "triticum_dicoccoides": ("Triticum dicoccoides", "wild emmer wheat", "cereal: ancestor of emmer and of today's wheats"),
    "triticum_boeoticum": ("Triticum boeoticum", "wild einkorn wheat", "cereal: ancestor of einkorn"),
    "triticum_urartu": ("Triticum urartu", "red wild einkorn", "cereal: a parent of emmer and bread wheat"),
    "secale_strictum": ("Secale strictum", "wild mountain rye", "cereal: wild rye, the grain found at Abu Hureyra"),
    "secale_vavilovii": ("Secale vavilovii", "wild annual rye", "cereal: closest wild relative of cultivated rye"),
    "lens_culinaris_subsp_orientalis": ("Lens culinaris subsp. orientalis", "wild lentil", "pulse: ancestor of lentil"),
    "pisum_elatius": ("Pisum elatius", "wild pea", "pulse: ancestor of pea"),
    "pisum_fulvum": ("Pisum fulvum", "tawny pea", "pulse: wild pea of the Levant"),
    "cicer_reticulatum": ("Cicer reticulatum", "wild chickpea", "pulse: ancestor of chickpea"),
    "vicia_ervilia": ("Vicia ervilia", "bitter vetch", "pulse: early crop, grows both wild and cultivated"),
    "linum_bienne": ("Linum bienne", "pale flax", "fibre and oil: ancestor of flax"),
    "pistacia_atlantica": ("Pistacia atlantica", "Atlantic pistachio", "gathered food: nut tree of the open woodland"),
    "quercus_ithaburensis": ("Quercus ithaburensis", "Tabor oak", "gathered food: acorns, the Natufian woodland"),
    "gazella_gazella": ("Gazella gazella", "mountain gazelle", "hunted: main prey of the Natufians"),
    "gazella_subgutturosa": ("Gazella subgutturosa", "goitered gazelle", "hunted: main prey on the Syrian steppe"),
    "capra_aegagrus": ("Capra aegagrus", "wild goat (bezoar)", "herded: ancestor of the goat"),
    "ovis_gmelini": ("Ovis gmelini", "mouflon", "herded: ancestor of sheep"),
}
HOME = (20.0, 25.0, 65.0, 45.0)       # lon_min, lat_min, lon_max, lat_max: the lands these species come from
NEAR_EAST = (25.0, 27.0, 60.0, 42.0)  # box used for the suitable-area sums
ENVELOPE_VARS = ("temp_annual_C", "temp_coldest_quarter_C", "precip_annual_mm")


def crop_ancestors():
    periods = ["bolling_allerod", "younger_dryas", "early_holocene", "present"]
    layers = {(p, v): Layer(p, v) for p in periods for v in ENVELOPE_VARS}
    occ, ranges, area = [], [], []
    for stem, (sci, common, role) in SPECIES.items():
        cells = Counter()
        for r in read_csv(RAW / "BI01_gbif_wild_progenitors" / f"{stem}.csv"):
            lat, lon = num(r["decimalLatitude"]), num(r["decimalLongitude"])
            if lat is None or lon is None or (num(r["coordinateUncertaintyInMeters"]) or 0) > 20000:
                continue
            if r["establishmentMeans"].strip().lower() == "introduced":
                continue
            cells[(math.floor(lat * 6) / 6 + 1 / 12, math.floor(lon * 6) / 6 + 1 / 12)] += 1
        home_vals = defaultdict(list)
        for (lat, lon), n in sorted(cells.items()):
            home = HOME[0] <= lon <= HOME[2] and HOME[1] <= lat <= HOME[3]
            row = dict(species=sci, common_name=common, cell_lat=lat, cell_lon=lon, n_records=n, in_home_region="yes" if home else "no",
                       region_id=region_of(lat, lon))
            for p, tag in (("present", "now"), ("younger_dryas", "YD"), ("bolling_allerod", "BA")):
                for v, short in (("temp_annual_C", "temp"), ("temp_coldest_quarter_C", "wintertemp"), ("precip_annual_mm", "precip")):
                    row[f"{short}_{tag}"] = layers[(p, v)].at(lat, lon)
            if row["temp_now"] is None:
                continue
            occ.append(row)
            if home:
                for v, short in (("temp_annual_C", "temp"), ("temp_coldest_quarter_C", "wintertemp"), ("precip_annual_mm", "precip")):
                    if row[f"{short}_now"] is not None:
                        home_vals[v].append(row[f"{short}_now"])
        n_home = len(home_vals["temp_annual_C"])
        env = {v: (float(np.percentile(home_vals[v], 5)), float(np.percentile(home_vals[v], 50)), float(np.percentile(home_vals[v], 95))) for v in ENVELOPE_VARS} if n_home >= 20 else None
        r = dict(species=sci, common_name=common, role=role, n_cells=sum(1 for o in occ if o["species"] == sci), n_home_cells=n_home,
                 envelope_usable="yes" if env else "no: fewer than 20 home-region cells")
        if env:
            for v, short in (("temp_annual_C", "temp"), ("temp_coldest_quarter_C", "wintertemp"), ("precip_annual_mm", "precip")):
                r[f"{short}_low"], r[f"{short}_middle"], r[f"{short}_high"] = env[v]
        ranges.append(r)
        if not env:
            continue
        for p in periods:
            first = layers[(p, ENVELOPE_VARS[0])]
            rows = np.arange(int((first.north - NEAR_EAST[3]) / first.res), int((first.north - NEAR_EAST[1]) / first.res))
            cols = np.arange(int((NEAR_EAST[0] - first.west) / first.res), int((NEAR_EAST[2] - first.west) / first.res))
            lat_c = first.north - (rows + 0.5) * first.res
            lon_c = first.west + (cols + 0.5) * first.res
            cell_km2 = ((111.32 * first.res) ** 2 * np.cos(np.radians(lat_c)))[:, None] * np.ones(len(cols))[None, :]
            ok = np.ones((len(rows), len(cols)), dtype=bool)
            land = np.ones_like(ok)
            for v in ENVELOPE_VARS:
                L = layers[(p, v)]
                a = L.a[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1] / L.div
                land &= ~np.isnan(a)
                with np.errstate(invalid="ignore"):
                    ok &= (a >= env[v][0]) & (a <= env[v][2])
            ok &= land
            boxes = [("NEAR_EAST", *NEAR_EAST)] + [(rid, x0, y0, x1, y1) for rid, _, x0, y0, x1, y1, _ in REGIONS if rid in ("LEV_S", "LEV_N", "ANAT", "ZAGROS")]
            for rid, x0, y0, x1, y1 in boxes:
                m = ((lat_c >= y0) & (lat_c < y1))[:, None] & ((lon_c >= x0) & (lon_c < x1))[None, :]
                land_km2 = float((cell_km2 * (land & m)).sum())
                suit = float((cell_km2 * (ok & m)).sum())
                area.append(dict(species=sci, common_name=common, map_period=p, area_id=rid, suitable_area_km2=suit,
                                 share_of_land_pct=100 * suit / land_km2 if land_km2 else None))
    cols3 = []
    for tag, nm in (("now", "today (1979-2013)"), ("YD", "in the Younger Dryas (model)"), ("BA", "in the Bolling-Allerod (model)")):
        cols3 += [(f"temp_{tag}", f"Mean annual temperature of the grid cell {nm}", "deg C", 1),
                  (f"wintertemp_{tag}", f"Mean temperature of the coldest three months {nm}", "deg C", 1),
                  (f"precip_{tag}", f"Yearly precipitation {nm}", "mm", 0)]
    write_table("plants_and_prey/wild_ancestor_locations.csv", [
        ("species", "Scientific name", ""), ("common_name", "Everyday name", ""),
        ("cell_lat", "Latitude of the centre of an 18 km grid cell where the species has been recorded", "decimal degrees", 3),
        ("cell_lon", "Longitude of the cell centre", "decimal degrees", 3), ("n_records", "Records in the cell", "count"),
        ("in_home_region", "yes if the cell lies in the Near East and eastern Mediterranean (20-65 E, 25-45 N); only these cells define the comfort range", ""),
        ("region_id", "Region (see regions.csv)", ""), *cols3,
    ], occ, "Where the wild ancestors of the first crops and herds live today",
        "Modern sightings and specimens of 18 wild species, thinned to one row per grid cell, with the climate of each cell today and in two past periods.",
        ["BI01", "CL57"], "Records pile up where naturalists are active (Israel has far more than Iran or Syria). Records marked as introduced and those located to worse than 20 km are dropped. "
        "Some species also grow as weeds or escapes outside their natural range.")
    write_table("plants_and_prey/wild_ancestor_climate_ranges.csv", [
        ("species", "Scientific name", ""), ("common_name", "Everyday name", ""), ("role", "Why the species matters to the story", ""),
        ("n_cells", "Grid cells with records anywhere", "count"), ("n_home_cells", "Grid cells in the home region, used for the ranges", "count"),
        ("envelope_usable", "yes, or why no range is given", ""),
        ("temp_low", "Mean annual temperature that 95% of home cells are warmer than", "deg C", 1), ("temp_middle", "Middle (median) home cell", "deg C", 1),
        ("temp_high", "Mean annual temperature that 95% of home cells are cooler than", "deg C", 1),
        ("wintertemp_low", "The same for the coldest three months: low end", "deg C", 1), ("wintertemp_middle", "Median", "deg C", 1), ("wintertemp_high", "High end", "deg C", 1),
        ("precip_low", "The same for yearly precipitation: low end", "mm", 0), ("precip_middle", "Median", "mm", 0), ("precip_high", "High end", "mm", 0),
    ], ranges, "Climate comfort range of each wild ancestor",
        "The span of present-day climate each species lives in, from the middle 90% of its home-region grid cells. A first estimate of what it can tolerate.",
        ["BI01", "CL57"], "Where a species lives today also reflects farming, grazing and competition, not climate alone.")
    write_table("plants_and_prey/wild_ancestor_suitable_area.csv", [
        ("species", "Scientific name", ""), ("common_name", "Everyday name", ""),
        ("map_period", "bolling_allerod, younger_dryas, early_holocene or present", ""),
        ("area_id", "NEAR_EAST (25-60 E, 27-42 N) or one of the regions LEV_S, LEV_N, ANAT, ZAGROS", ""),
        ("suitable_area_km2", "Land where annual temperature, winter temperature and precipitation all fall inside the species' comfort range", "km2", 0),
        ("share_of_land_pct", "That area as a share of all land in the box", "percent", 1),
    ], area, "How much land suited each wild ancestor in each period",
        "A simple habitat model built here: take each species' comfort range from today's climate, then ask where the modelled climate of each past period fell inside it.",
        ["BI01", "CL57"], "A deliberately simple model (three climate numbers, a yes-or-no box). It ignores soils, carbon dioxide, which was about a third lower than today and limited plant growth, "
        "and how fast plants can move. Treat changes between periods as a hypothesis to test, not a result.")
    for sp in ("Hordeum spontaneum", "Secale strictum", "Gazella gazella"):
        print("  ", sp, {(a["map_period"][:5], a["area_id"]): round(a["suitable_area_km2"] / 1000) for a in area if a["species"] == sp and a["area_id"] in ("NEAR_EAST", "LEV_N")})


# ------------------------------------------------------------------ myths


def myths():
    try:
        import pandas as pd
    except ImportError:
        print("  pandas not installed: skipping the myth tables")
        return
    path = CODING / "myth_themes.csv"
    if not path.exists():
        print("  myth themes not coded yet: skipping the myth tables")
        return
    themes, motif_theme, text = [], defaultdict(dict), {}
    for r in read_csv(path):
        motif_theme[r["motif_id"]][r["theme"]] = r["final_label"]
        text[r["motif_id"]] = r["motif"]
        if r["theme"] not in themes:
            themes.append(r["theme"])
    z = zipfile.ZipFile(next((RAW / "HU45_folklore_motifs").glob("*.zip")))
    P = "Replication_Data_Folklore/"
    g = pd.read_stata(io.BytesIO(z.read(P + "Original_Files/Motifs_Berezkin_groups.dta")))
    info = pd.read_stata(io.BytesIO(z.read(P + "Replication_Tables_Figures/Berezkin_groups_Regressions_Ready.dta")),
                         columns=["oid", "language1", "continent_bere", "country_bere", "longitude_forgeo", "latitude_forgeo"])
    g = g.merge(info, on="oid", how="left")
    motif_cols = [c for c in g.columns if c in motif_theme]
    present = g[motif_cols].apply(pd.to_numeric, errors="coerce").fillna(0).to_numpy() > 0
    n_groups = dict(zip(motif_cols, present.sum(axis=0)))
    mrows = []
    for mid in motif_theme:
        title, _, desc = text[mid].partition(". ")
        mrows.append(dict(motif_id=mid, title=title, description=desc, n_groups=int(n_groups.get(mid, 0)),
                          **{t: motif_theme[mid].get(t, "") for t in themes}))
    write_table("stories/myth_motifs.csv", [
        ("motif_id", "Motif code in Berezkin's catalogue", ""), ("title", "Short title", ""), ("description", "What happens in the motif", ""),
        ("n_groups", "How many of the 958 peoples tell a story with this motif", "count"),
        *[(t, f"yes, no or unsure: {q}  Coded by two AI models; doubtful cases reviewed and some left as unsure (see ai_coding/README.md)", "") for t, q in THEME_QUESTIONS.items() if t in themes],
    ], mrows, "Story motifs from world mythology, tagged for catastrophe themes",
        "2,564 recurring story elements from a catalogue of world folklore, each tagged for whether it involves a flood, a world fire, great cold or darkness, "
        "things falling from the sky, a destroyed earlier world, or vanishing animals.", ["HU45"],
        "Stories cannot be dated. That a people tells a flood story does not show the story is 12,000 years old or records a real event. The tags are judgments about short summaries.")
    grows = []
    for i, r in g.iterrows():
        lat, lon = num(r["latitude_forgeo"]), num(r["longitude_forgeo"])
        row = dict(group=ascii_name(r["group_Berezkin"]), continent=ascii_name(r["continent_bere"]), country=ascii_name(r["country_bere"]),
                   language_family=ascii_name(r["language1"]), lat=lat, lon=lon, region_id=region_of(lat, lon),
                   n_motifs=int(present[i].sum()), n_sources=int(num(r["nmbr_title"]) or 0), first_recorded_year=int(num(r["year_firstpub"]) or 0) or None)
        for t in themes:
            k = sum(1 for c, has in zip(motif_cols, present[i]) if has and motif_theme[c].get(t) == "yes")
            row[f"n_{t}"] = k
        row["flood_share_pct"] = 100 * row["n_flood"] / row["n_motifs"] if row["n_motifs"] else None
        grows.append(row)
    write_table("stories/myth_groups.csv", [
        ("group", "People or oral tradition, as named in the catalogue", ""), ("continent", "Continent", ""), ("country", "Present-day country of the group's centre", ""),
        ("language_family", "Language family", ""), ("lat", "Latitude of the group's centre", "decimal degrees", 2), ("lon", "Longitude", "decimal degrees", 2),
        ("region_id", "Region (see regions.csv); blank for most groups", ""),
        ("n_motifs", "Motifs recorded for the group", "count"), ("n_sources", "Books and articles the group's stories were taken from", "count"),
        ("first_recorded_year", "Year of the earliest source", "year AD"),
        *[(f"n_{t}", f"Motifs the group tells that are tagged yes for: {t}", "count") for t in themes],
        ("flood_share_pct", "n_flood as a share of n_motifs", "percent", 1),
    ], grows, "Peoples of the world and how many catastrophe stories each tells",
        "958 peoples with the number of flood, fire, cold-and-dark and other catastrophe motifs in their recorded stories. Map it, then ask what would have to be true for a pattern to mean anything.",
        ["HU45"], "The more a people's stories were written down, the more motifs of every kind they show: always compare with n_motifs or n_sources. "
        "Flood stories are told almost everywhere, including far from any coast.")
    print("  myths: motifs tagged yes:", {t: sum(1 for m in mrows if m[t] == "yes") for t in themes}, "| groups with a flood motif:", sum(1 for r in grows if r["n_flood"] > 0))


THEME_QUESTIONS = {}
try:
    from ai_code import MYTH as THEME_QUESTIONS  # noqa: E402
except Exception:                                # the coding script needs nothing here; fall back to bare names
    pass


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="ascii", errors="replace")
    europe_sites()
    paleoindian_points()
    first_farming()
    crop_ancestors()
    myths()
