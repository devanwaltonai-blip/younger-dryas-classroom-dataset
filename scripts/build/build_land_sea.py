"""Sea level through time and how much land each drowned landscape lost.

Run:  python -I scripts/build/build_land_sea.py     (needs numpy, Pillow)
"""
import math
import re
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from common import BINS, RAW, ROOT, period_of, read_csv, write_table  # noqa: E402

Image.MAX_IMAGE_PIXELS = None
LEVELS = list(range(0, -135, -5))


def sea_level_points():
    pts = []
    pat = re.compile(r"^(\S+)\s+(Barbados)\s+(.+?)\s+(-?\d+\.\d+)\s+(-?\d+\.\d+)\s+(\d+)\s+(\d+)\s*$")
    for line in (RAW / "CL19_barbados_sea_level/barbados2006.txt").read_text(encoding="utf-8", errors="replace").splitlines():
        m = pat.match(line)
        if m:
            crest = m.group(3).strip().lower().startswith("a. palm")
            pts.append(dict(place="Barbados", sample=m.group(1), indicator="coral " + m.group(3).strip(), age_calBP=float(m.group(6)),
                            age_error=float(m.group(7)), sea_level_m=float(m.group(5)), dating="uranium-thorium",
                            used_in_curve="yes" if crest else "no",
                            reading=("Depth of a reef-crest coral (Acropora palmata, lives within about 5 m of the surface), corrected for the island's slow uplift. "
                                     "Sea level stood at or a few metres above this.") if crest else
                                    "A coral species that can live 20 m or more down, corrected for uplift. Sea level was somewhere above this, possibly far above.",
                            source_id="CL19"))
    lines = (RAW / "CL50_tahiti_sea_level/bard1996.txt").read_text(encoding="utf-8", errors="replace").splitlines()
    start = next(i for i, l in enumerate(lines) if "RSL Tahiti" in l)
    for line in lines[start + 1:]:
        p = line.split()
        if len(p) == 2 and p[0].isdigit():
            pts.append(dict(place="Tahiti", sample="", indicator="coral", age_calBP=float(p[0]), age_error=None, sea_level_m=float(p[1]),
                            dating="uranium-thorium", used_in_curve="yes", reading="Sea level relative to today as reconstructed from reef cores.", source_id="CL50"))
    lines = (RAW / "CL64_sunda_shelf_sea_level/sunda_shelf_sea_level_PANGAEA_400944.tab").read_text(encoding="utf-8", errors="replace").splitlines()
    i = next(k for k, l in enumerate(lines) if l.startswith("*/")) + 1
    head = lines[i].split("\t")
    ix = {h.split(" [")[0]: n for n, h in enumerate(head)}
    for line in lines[i + 1:]:
        p = line.split("\t")
        try:
            elev, depth = float(p[ix["Elevation"]]), float(p[ix["Depth sed"]])
            age = float(p[ix["Cal age"]]) * 1000
            hi, lo = float(p[ix["Cal age max"]]) * 1000, float(p[ix["Cal age min"]]) * 1000
        except (ValueError, IndexError):
            continue
        pts.append(dict(place="Sunda Shelf", sample=p[ix["Sample label"]], indicator=f"{p[ix['Facies']]}: {p[ix['Dated material']]}",
                        age_calBP=age, age_error=abs(hi - lo) / 2, sea_level_m=elev - depth, dating="radiocarbon (calibrated by the authors in 2000)",
                        used_in_curve="no",
                        reading="Depth of dated shoreline, mangrove or lagoon sediment below today's sea level (water depth plus depth in the core).",
                        source_id="CL64"))
    pts = [p for p in pts if 6000 <= p["age_calBP"] <= 21000]
    pts.sort(key=lambda p: (p["place"], -p["age_calBP"]))
    return pts


def teaching_curve(pts):
    """One smooth global curve from the Barbados and Tahiti corals: median of points within 400 years, then never falling toward the present."""
    corals = [(p["age_calBP"], p["sea_level_m"]) for p in pts if p["used_in_curve"] == "yes"]
    grid = list(range(17050, 6950, -100))
    raw = {}
    for g in grid:
        near = [v for a, v in corals if abs(a - g) <= 300]
        if near:
            raw[g] = statistics.median(near)
    known = sorted(raw)
    curve = {g: float(np.interp(g, known, [raw[k] for k in known])) for g in grid}
    level = -1e9
    for g in grid:                       # old to young: sea level only rises
        level = max(level, curve[g])
        curve[g] = level
    out = {}
    for g in grid:                       # light smoothing over 300 years
        out[g] = statistics.fmean(curve[x] for x in (g - 100, g, g + 100) if x in curve)
    return out


def stack_curve():
    rows = []
    for line in (RAW / "CL20_sea_level_stack/spratt2016.txt").read_text(encoding="utf-8", errors="replace").splitlines():
        p = line.split("\t")
        if p and p[0].strip().isdigit():
            try:
                rows.append((float(p[0]) * 1000, float(p[1])))
            except ValueError:
                pass
    a, v = zip(*sorted(rows))
    return lambda age: float(np.interp(age, a, v))


def grid_areas(path):
    """Land area above each sea level for one seafloor grid."""
    with Image.open(path) as im:
        scale, tie = im.tag_v2[33550], im.tag_v2[33922]
        z = np.asarray(im, dtype="float32")
    dlon, dlat, north = scale[0], scale[1], tie[4]
    lats = north - (np.arange(z.shape[0]) + 0.5) * dlat
    cell = (111.32 * dlat) * (111.32 * dlon * np.cos(np.radians(lats)))          # km2 per cell in each row
    ok = np.isfinite(z) & (z > -9000) & (z < 9000)
    return [float((((z > s) & ok) * cell[:, None]).sum()) for s in LEVELS], float((ok * cell[:, None]).sum())


def main():
    pts = sea_level_points()
    write_table("land_and_sea/sea_level_points.csv", [
        ("place", "Barbados, Tahiti or Sunda Shelf", ""), ("sample", "Sample name", ""), ("indicator", "What was dated", ""),
        ("age_calBP", "Age", "cal BP", 0), ("age_error", "Age uncertainty where given (one sigma, or half the calibrated range)", "years", 0),
        ("sea_level_m", "Height of the indicator relative to today's sea level (negative = below)", "m", 1),
        ("dating", "Dating method", ""), ("used_in_curve", "yes if the point feeds the curve in sea_level_100yr.csv", ""), ("reading", "How to turn the indicator into a sea level", ""), ("source_id", "Row in catalog/sources.csv", ""),
    ], pts, "Dated sea-level markers", "The raw evidence for how fast the sea rose: drowned corals and mangroves with their ages and depths.",
        ["CL19", "CL50", "CL64"], "Each kind of marker sits at a different height relative to the sea surface. The three places also moved vertically by different amounts.")

    curve, stack = teaching_curve(pts), stack_curve()
    rows = []
    for b in BINS:
        rise = (curve[b] - curve[b + 100]) if (b + 100) in curve else None
        rows.append(dict(bin_calBP=b, period=period_of(b), sea_level_m=curve[b], rise_this_century_m=rise, sea_level_stack_m=stack(b)))
    write_table("land_and_sea/sea_level_100yr.csv", [
        ("bin_calBP", "Midpoint of the 100-year bin", "cal BP"), ("period", "Named period", ""),
        ("sea_level_m", "Global sea level relative to today, from a curve fitted here through shallow-water corals from Barbados and Tahiti", "m", 1),
        ("rise_this_century_m", "Rise since the previous (older) bin", "m per 100 years", 2),
        ("sea_level_stack_m", "For comparison: a published stack of ocean-sediment records, which has only one value per 1,000 years, interpolated", "m", 1),
    ], rows, "Sea level in 100-year steps",
        "One global curve for joining to the other tables. The Younger Dryas shows as a slowdown in the rise.", ["CL19", "CL50", "CL20"],
        "sea_level_m is a teaching curve built here (median of shallow-water corals within 300 years, forced never to fall, lightly smoothed), not a published reconstruction. "
        "The two columns differ by several metres: that gap is a fair picture of the real uncertainty.")

    land = read_csv(ROOT / "curated" / "drowned_landscapes.csv")
    files = {p.name[:3]: p for p in (RAW / "LS01_gmrt_bathymetry").glob("*.tif")}
    by_level, through = [], []
    for d in land:
        if d["type"] != "marine_shelf" or d["landscape_id"] not in files:
            continue
        areas, box = grid_areas(files[d["landscape_id"]])
        res = re.search(r"_(\d+)m\.tif$", files[d["landscape_id"]].name).group(1)
        for s, a in zip(LEVELS, areas):
            by_level.append(dict(landscape_id=d["landscape_id"], landscape=d["name"], sea_level_m=s, land_area_km2=a, extra_land_km2=a - areas[0],
                                 share_of_box_land_pct=100 * a / box, grid_resolution_m=res))
        extra = [a - areas[0] for a in areas]
        for b in BINS:
            e = float(np.interp(-curve[b], [-s for s in LEVELS], extra))
            older = float(np.interp(-curve[b + 100], [-s for s in LEVELS], extra)) if (b + 100) in curve else None
            through.append(dict(landscape_id=d["landscape_id"], landscape=d["name"], bin_calBP=b, period=period_of(b), sea_level_m=curve[b],
                                extra_land_km2=e, land_lost_this_century_km2=(older - e) if older is not None else None))
        print(f"  {d['landscape_id']} {d['name'][:38]:38} extra land at -60 m: {extra[LEVELS.index(-60)]:>10,.0f} km2   at -100 m: {extra[LEVELS.index(-100)]:>10,.0f}")
    write_table("land_and_sea/exposed_land_by_sea_level.csv", [
        ("landscape_id", "Drowned landscape (see curated/drowned_landscapes.csv)", ""), ("landscape", "Name", ""),
        ("sea_level_m", "A sea level relative to today, in 5 m steps", "m"),
        ("land_area_km2", "Area inside the landscape's box that lies above that sea level", "km2", 0),
        ("extra_land_km2", "land_area_km2 minus the land area at today's sea level: the ground that has since drowned", "km2", 0),
        ("share_of_box_land_pct", "Land as a share of the whole box", "percent", 1),
        ("grid_resolution_m", "Cell size of the seafloor grid used", "m"),
    ], by_level, "How much land each landscape gains as the sea drops",
        "Made by counting seafloor-grid cells above each sea level. Lets students turn any sea level into an area of lost land.", ["LS01"],
        "Today's seafloor is used as if it had not moved. Near former ice sheets (North Sea, Hecate Strait, Beringia) the land has risen or sunk by tens of metres since, "
        "and rivers have buried old surfaces, so these areas are first estimates. Basins below sea level that were never connected to the ocean count as sea here.")
    write_table("land_and_sea/drowned_land_100yr.csv", [
        ("landscape_id", "Drowned landscape", ""), ("landscape", "Name", ""), ("bin_calBP", "Midpoint of the 100-year bin", "cal BP"), ("period", "Named period", ""),
        ("sea_level_m", "Sea level from sea_level_100yr.csv", "m", 1),
        ("extra_land_km2", "Land above the sea then that is under water now", "km2", 0),
        ("land_lost_this_century_km2", "Land drowned since the previous (older) bin", "km2 per 100 years", 0),
    ], through, "Land lost to the rising sea, century by century",
        "The two tables above combined: for each landscape, how much now-drowned land was still dry in each century and how fast it was going.",
        ["LS01", "CL19", "CL50"], "Inherits every caveat of the sea-level curve and of the land-area table. Only open-ocean shelves are included: the Black Sea, Baltic, "
        "Lake Huron and Lake Agassiz rows in drowned_landscapes.csv were lakes with their own water levels.")
    print("  curve vs stack:", [(b, round(curve[b], 1), round(stack(b), 1)) for b in (15950, 14050, 13050, 12050, 11050, 10050, 9050, 8050)])
    print("  points:", {pl: sum(1 for p in pts if p["place"] == pl) for pl in ("Barbados", "Tahiti", "Sunda Shelf")})


if __name__ == "__main__":
    main()
