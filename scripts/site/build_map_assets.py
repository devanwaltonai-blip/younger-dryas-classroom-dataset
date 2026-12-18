"""Turn raw GIS and raster files into small web-ready files for the teaching site.

Run:  python -I scripts/site/build_map_assets.py            (everything)
      python -I scripts/site/build_map_assets.py ice land   (only the named steps)

Steps: land, ice, elevation, blinkerwall, northsea, points
Needs: numpy, Pillow, pyshp, pyproj.

Writes ONLY under docs/data/ (JSON) and docs/img/ (PNG). Raw archives are read in
memory (zipfile + BytesIO); nothing is extracted to disk and nothing in raw/ is executed.
"""
import csv
import io
import json
import math
import re
import sys
import zipfile
from pathlib import Path

import numpy as np
import pyproj
import shapefile  # pyshp
from PIL import Image

Image.MAX_IMAGE_PIXELS = None

ROOT = Path(__file__).resolve().parent.parent.parent
RAW = ROOT / "raw"
DATA = ROOT / "docs" / "data"
IMG = ROOT / "docs" / "img"
EARTH_R = 6371.0088          # km, mean radius (for polygon areas)
KM_PER_DEG = 111.32          # same constant as scripts/build/build_land_sea.py

WRITTEN = []


# --------------------------------------------------------------------------- helpers
def write_json(name, obj):
    DATA.mkdir(parents=True, exist_ok=True)
    path = DATA / name
    path.write_text(json.dumps(obj, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    WRITTEN.append(path)
    print(f"  wrote {path.relative_to(ROOT)}  {path.stat().st_size / 1024:,.0f} kB")
    return path


def save_png(im, rel):
    path = IMG / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, optimize=True)
    WRITTEN.append(path)
    return path


def read_shp(zf, base):
    """Open a shapefile that lives inside an open zip, without touching the disk."""
    names = {n.lower(): n for n in zf.namelist()}
    get = lambda ext: io.BytesIO(zf.read(names[(base + ext).lower()]))
    return shapefile.Reader(shp=get(".shp"), shx=get(".shx"), dbf=get(".dbf"))


def rings_of(shape):
    """The separate rings of a pyshp polygon as (n, 2) arrays."""
    pts = np.asarray(shape.points, dtype="float64")
    parts = list(shape.parts) + [len(pts)]
    return [pts[a:b] for a, b in zip(parts[:-1], parts[1:]) if b - a >= 4]


def signed_area_deg2(r):
    x, y = r[:, 0], r[:, 1]
    return 0.5 * float(np.sum(x[:-1] * y[1:] - x[1:] * y[:-1]))


def signed_area_km2(r):
    """Area of a lon/lat ring on a sphere (sign gives winding)."""
    lon, lat = np.radians(r[:, 0]), np.radians(r[:, 1])
    return float(EARTH_R ** 2 / 2 * np.sum((lon[1:] - lon[:-1]) * (np.sin(lat[1:]) + np.sin(lat[:-1]))))


def split_outer_holes(rings, area_fn):
    """Sort rings into outer rings and holes. The largest ring of a shape is an outer ring;
    rings wound the same way are outer rings too, rings wound the other way are holes."""
    if not rings:
        return [], []
    areas = [area_fn(r) for r in rings]
    sign = math.copysign(1, areas[int(np.argmax(np.abs(areas)))])
    outer = [(r, abs(a)) for r, a in zip(rings, areas) if a * sign > 0]
    holes = [(r, abs(a)) for r, a in zip(rings, areas) if a * sign < 0]
    return outer, holes


def _dp_open(pts, tol, keep, i0, j0):
    stack = [(i0, j0)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        a, b = pts[i], pts[j]
        seg = pts[i + 1:j]
        d = b - a
        l2 = float(d @ d)
        if l2 == 0:
            dist = np.hypot(seg[:, 0] - a[0], seg[:, 1] - a[1])
        else:
            t = np.clip(((seg - a) @ d) / l2, 0, 1)
            proj = a + t[:, None] * d
            dist = np.hypot(seg[:, 0] - proj[:, 0], seg[:, 1] - proj[:, 1])
        k = int(np.argmax(dist))
        if dist[k] > tol:
            m = i + 1 + k
            keep[m] = True
            stack.append((i, m))
            stack.append((m, j))


def simplify(pts, tol, closed):
    """Douglas-Peucker. For a closed ring the first point and the point farthest from it are fixed."""
    pts = np.asarray(pts, dtype="float64")
    n = len(pts)
    if n < 4:
        return pts
    keep = np.zeros(n, dtype=bool)
    keep[0] = keep[-1] = True
    if closed:
        far = int(np.argmax(np.hypot(pts[:, 0] - pts[0, 0], pts[:, 1] - pts[0, 1])))
        keep[far] = True
        _dp_open(pts, tol, keep, 0, far)
        _dp_open(pts, tol, keep, far, n - 1)
    else:
        _dp_open(pts, tol, keep, 0, n - 1)
    return pts[keep]


def tidy(pts, nd, closed):
    """Round, drop repeated points, return a plain list (or None if nothing useful is left)."""
    out = []
    for x, y in np.round(pts, nd).tolist():
        p = [x + 0.0, y + 0.0]            # + 0.0 turns -0.0 into 0.0
        if not out or out[-1] != p:
            out.append(p)
    if closed:
        if len(out) < 4 or out[0] != out[-1]:
            return None
    elif len(out) < 2:
        return None
    return out


def point_in_ring(lon, lat, ring):
    r = np.asarray(ring)
    x, y = r[:, 0], r[:, 1]
    x1, y1, x2, y2 = x[:-1], y[:-1], x[1:], y[1:]
    cross = (y1 > lat) != (y2 > lat)
    with np.errstate(divide="ignore", invalid="ignore"):
        xi = x1 + (lat - y1) * (x2 - x1) / (y2 - y1)
    return bool(np.sum(cross & (lon < xi)) % 2)


def covered(lon, lat, polygons, holes):
    """True if the point is inside the outline (inside an odd number of rings)."""
    return sum(point_in_ring(lon, lat, r) for r in polygons + holes) % 2 == 1


def coord_range(rings):
    a = np.concatenate([np.asarray(r) for r in rings])
    return [float(a[:, 0].min()), float(a[:, 0].max()), float(a[:, 1].min()), float(a[:, 1].max())]


# --------------------------------------------------------------------------- 1. land
LAND_TOL = 0.04            # degrees, Douglas-Peucker tolerance
LAND_MIN_AREA = 0.02       # square degrees: smaller islands are dropped
LAKE_MIN_AREA = 0.5        # square degrees: only big lakes are kept


def build_land():
    print("1. world base map")
    with zipfile.ZipFile(RAW / "LS29_natural_earth_basemap" / "ne_50m_land.zip") as zf:
        prj = zf.read("ne_50m_land.prj").decode()
        assert prj.startswith("GEOGCS") and "WGS_1984" in prj, "land is not plain lon/lat"
        shapes = read_shp(zf, "ne_50m_land").shapes()
    polygons, holes, n_in, dropped = [], [], 0, 0
    for s in shapes:
        outer, inner = split_outer_holes(rings_of(s), signed_area_deg2)
        n_in += len(outer)
        for group, target, min_area in ((outer, polygons, LAND_MIN_AREA), (inner, holes, LAND_MIN_AREA)):
            for r, a in group:
                if a < min_area:
                    dropped += group is outer
                    continue
                t = tidy(simplify(r, LAND_TOL, True), 2, True)
                if t:
                    target.append(t)
    lakes = []
    with zipfile.ZipFile(RAW / "LS29_natural_earth_basemap" / "ne_50m_lakes.zip") as zf:
        for s in read_shp(zf, "ne_50m_lakes").shapes():
            outer, _ = split_outer_holes(rings_of(s), signed_area_deg2)
            for r, a in outer:
                if a >= LAKE_MIN_AREA:
                    t = tidy(simplify(r, LAND_TOL, True), 2, True)
                    if t:
                        lakes.append(t)
    polygons.sort(key=lambda r: -len(r))
    obj = {
        "source": "Natural Earth 1:50m land and lakes (LS29), public domain",
        "crs": "longitude, latitude in degrees (WGS84)",
        "note": ("polygons = outer rings of land, each a closed list of [lon, lat]. holes = inland seas cut out of the land "
                 "(for example the Caspian Sea). lakes = today's large lakes. Today's coastline, not the Ice Age one. "
                 f"Simplified to {LAND_TOL} degrees; islands under {LAND_MIN_AREA} square degrees dropped."),
        "polygons": polygons, "holes": holes, "lakes": lakes,
    }
    write_json("land.json", obj)
    print(f"  land rings in: {n_in}, kept: {len(polygons)}, tiny islands dropped: {dropped}, holes: {len(holes)}, lakes: {len(lakes)}")
    print(f"  points: {sum(len(r) for r in polygons + holes + lakes):,}; lon/lat range: {coord_range(polygons + holes + lakes)}")


# --------------------------------------------------------------------------- 2. ice
ICE_TOL = 0.05             # degrees
ICE_MIN_KM2 = 300          # ice patches smaller than this are dropped
ICE_HOLE_MIN_KM2 = 1000    # ice-free gaps smaller than this are filled
ICE_OLD, ICE_YOUNG = 17.0, 8.0


def ice_slice(shapes, to_lonlat=None):
    polygons, holes, area, n_raw = [], [], 0.0, 0
    for s in shapes:
        rings = rings_of(s)
        if to_lonlat is not None:
            rings = [np.column_stack(to_lonlat(r[:, 0], r[:, 1])) for r in rings]
        outer, inner = split_outer_holes(rings, signed_area_km2)
        n_raw += sum(len(r) for r in rings)
        area += sum(a for _, a in outer) - sum(a for _, a in inner)
        for group, target, min_area in ((outer, polygons, ICE_MIN_KM2), (inner, holes, ICE_HOLE_MIN_KM2)):
            for r, a in group:
                if a >= min_area:
                    t = tidy(simplify(r, ICE_TOL, True), 2, True)
                    if t:
                        target.append(t)
    polygons.sort(key=lambda r: -len(r))
    return polygons, holes, area, n_raw


def build_ice():
    print("2. ice sheets through time")
    slices = []

    # --- NADI-1, North America. File names carry the time scale: "13ka_cal_OPTIMAL_..." = 13,000 calendar years.
    with zipfile.ZipFile(RAW / "CL26_north_america_ice_margins" / "NADI-1_shapefiles_Dalton_et_al_QSR.zip") as zf:
        found = {}
        for n in zf.namelist():
            m = re.search(r"/([\d.]+)ka_cal_OPTIMAL_NADI-1_Dalton_etal_QSR\.shp$", n)
            if m:
                found[float(m.group(1))] = n[:-4]
        for ka in sorted(found, reverse=True):
            if not (ICE_YOUNG <= ka <= ICE_OLD):
                continue
            prj = zf.read(found[ka] + ".prj").decode()
            assert prj.startswith("GEOGCS") and "WGS_1984" in prj, "NADI-1 slice is not plain lon/lat"
            rd = read_shp(zf, found[ka])
            polygons, holes, area, n_raw = ice_slice(rd.shapes())
            listed = sum(rec[0] for rec in rd.records())           # the dataset's own Area_Km2 column
            slices.append(dict(age_calBP=int(round(ka * 1000)), age_label=f"{ka:g} ka cal", time_scale="calendar (cal BP)",
                               source="NADI-1", region="north_america", estimate="optimal", file=found[ka].split("/")[-1],
                               area_km2=round(area), polygons=polygons, holes=holes))
            print(f"  NADI-1  {ka:>5g} ka  rings {len(polygons):>3} holes {len(holes):>2}  pts {n_raw:>6} -> {sum(len(r) for r in polygons + holes):>5}"
                  f"  area {area / 1e6:6.3f} M km2 (dataset's own column: {listed / 1e6:6.3f})")

    # --- DATED-1, Eurasia. TS13_mc = time slice 13 ka, most-credible. North Pole Lambert azimuthal equal-area, metres.
    with zipfile.ZipFile(RAW / "CL27_eurasia_ice_margins" / "DATED-1_TimeSlices_shp.zip") as zf:
        names = {n.lower(): n for n in zf.namelist()}
        found = {}
        for n in zf.namelist():
            m = re.search(r"/TS(\d+)_mc\.shp$", n)
            if m:
                found[float(m.group(1))] = n[:-4]
        for ka in sorted(found, reverse=True):
            if not (ICE_YOUNG <= ka <= ICE_OLD):
                continue
            crs = pyproj.CRS.from_wkt(zf.read(names[(found[ka] + ".prj").lower()]).decode())
            tf = pyproj.Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
            rd = read_shp(zf, found[ka])
            av_time = sorted({rec["AV_Time"] for rec in rd.records()})
            assert av_time == [ka], f"DATED-1 {found[ka]}: AV_Time {av_time} does not match the file name"
            polygons, holes, area, n_raw = ice_slice(rd.shapes(), tf.transform)
            listed = sum(rec["Shape_Area"] for rec in rd.records()) / 1e6      # m2 -> km2, equal-area projection
            slices.append(dict(age_calBP=int(round(ka * 1000)), age_label=f"{ka:g} ka", time_scale="calendar (cal BP)",
                               source="DATED-1", region="eurasia", estimate="most-credible", file=found[ka].split("/")[-1],
                               area_km2=round(area), polygons=polygons, holes=holes))
            print(f"  DATED-1 {ka:>5g} ka  rings {len(polygons):>3} holes {len(holes):>2}  pts {n_raw:>6} -> {sum(len(r) for r in polygons + holes):>5}"
                  f"  area {area / 1e6:6.3f} M km2 (dataset's own column: {listed / 1e6:6.3f})")

    obj = {
        "crs": "longitude, latitude in degrees (WGS84)",
        "how_to_draw": ("Each slice: polygons = outer rings of ice, holes = ice-free gaps inside the ice. Put every ring of polygons and holes "
                        "into one path and fill with the even-odd rule."),
        "sources": {
            "NADI-1": {"citation": "Dalton et al. 2023, Quaternary Science Reviews, doi:10.1016/j.quascirev.2023.108345", "source_id": "CL26",
                       "region": "North America (Laurentide, Cordilleran, Innuitian; not the Greenland Ice Sheet)", "estimate_used": "OPTIMAL",
                       "time_scale": "calendar years: file names read '<age>ka_cal_...'", "step_ka": 0.5},
            "DATED-1": {"citation": "Hughes et al. 2016, Boreas, doi:10.1111/bor.12142", "source_id": "CL27",
                        "region": "Eurasia (Scandinavia, Britain and Ireland, Barents-Kara Sea)", "estimate_used": "most-credible (mc)",
                        "time_scale": "calendar years according to the publication; the files only carry the number (AV_Time)", "step_ka": 1.0,
                        "youngest_slice_ka": 10},
        },
        "not_included": "Greenland, Iceland, the Alps, Patagonia, Antarctica and all other ice outside these two datasets.",
        "simplification": f"Douglas-Peucker {ICE_TOL} degrees; ice patches under {ICE_MIN_KM2} km2 dropped; gaps under {ICE_HOLE_MIN_KM2} km2 filled; "
                          "area_km2 is measured on the full-detail outline before simplifying.",
        "slices": slices,
    }
    write_json("ice.json", obj)

    # --- sanity checks
    allr = [r for s in slices for r in s["polygons"] + s["holes"]]
    print(f"  lon/lat range of all ice: {coord_range(allr)}")
    by = {(s["source"], s["age_calBP"]): s for s in slices}
    checks = {"Hudson Bay centre (-85, 60)": (-85, 60), "James Bay (-80, 53)": (-80, 53), "Chicago (-87.6, 41.9)": (-87.6, 41.9), "Yellowknife (-114.4, 62.5)": (-114.4, 62.5)}
    for name, (lo, la) in checks.items():
        ages = [a for (src, a), s in sorted(by.items(), reverse=True) if src == "NADI-1" and covered(lo, la, s["polygons"], s["holes"])]
        print(f"  NADI-1 ice covers {name} at: {', '.join(f'{a / 1000:g}' for a in ages) or 'never'} ka")
    for name, (lo, la) in {"Stockholm (18.1, 59.3)": (18.1, 59.3), "Oslo (10.7, 59.9)": (10.7, 59.9), "Kebnekaise, N Sweden (18.5, 67.9)": (18.5, 67.9), "Edinburgh (-3.2, 55.9)": (-3.2, 55.9)}.items():
        ages = [a for (src, a), s in sorted(by.items(), reverse=True) if src == "DATED-1" and covered(lo, la, s["polygons"], s["holes"])]
        print(f"  DATED-1 ice covers {name} at: {', '.join(f'{a / 1000:g}' for a in ages) or 'never'} ka")
    for src in ("NADI-1", "DATED-1"):
        seq = [(a, s["area_km2"]) for (sr, a), s in sorted(by.items(), reverse=True) if sr == src]
        rising = [(a2, round((k2 - k1) / 1e3)) for (a1, k1), (a2, k2) in zip(seq[:-1], seq[1:]) if k2 > k1]
        print(f"  {src} area shrinks at every step: {not rising}" + (f"  (grows going into: {rising} thousand km2)" if rising else ""))


# --------------------------------------------------------------------------- 3. elevation grids
ELEV_IDS = ["D01", "D03", "D06", "D02"]
ELEV_FALLBACK_NAMES = {"D01": "Doggerland (southern North Sea)", "D02": "Beringia land bridge (Bering and Chukchi shelves)",
                       "D03": "Sundaland (Sunda Shelf)", "D06": "Persian (Arabian) Gulf basin"}
ELEV_MIN, ELEV_MAX, ELEV_OFFSET = -400, 600, 1000
ELEV_TARGET_W = 700


def wrap_lon(x):
    return (x + 180) % 360 - 180


def overlap_weights(n_in, n_out):
    """(n_out, n_in) matrix: how much of each input cell falls inside each output block."""
    edges = np.linspace(0, n_in, n_out + 1)
    m = np.zeros((n_out, n_in))
    for i in range(n_out):
        a, b = edges[i], edges[i + 1]
        for j in range(int(math.floor(a)), min(n_in, int(math.ceil(b)))):
            m[i, j] = max(0.0, min(b, j + 1) - max(a, j))
    return m


def block_mean(z, ok, h_out, w_out):
    """Block mean down to h_out x w_out. Blocks need not be a whole number of cells: each source cell counts in
    proportion to the part of it inside the block. Cells without data are left out; a block with none is NaN."""
    wy, wx = overlap_weights(z.shape[0], h_out), overlap_weights(z.shape[1], w_out)
    tot = wy @ np.where(ok, z, 0).astype("float64") @ wx.T
    cnt = wy @ ok.astype("float64") @ wx.T
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(cnt > 1e-9, tot / cnt, np.nan)


def encode_elevation(mean):
    """R = high byte, G = low byte of (rounded elevation clamped to -400..600) + 1000. B = 0, or 255 where there is no data."""
    nodata = ~np.isfinite(mean)
    v = (np.clip(np.rint(np.where(nodata, 0, mean)), ELEV_MIN, ELEV_MAX) + ELEV_OFFSET).astype("uint16")
    rgb = np.zeros(mean.shape + (3,), dtype="uint8")
    rgb[..., 0] = v >> 8
    rgb[..., 1] = v & 255
    rgb[nodata] = (0, 0, 255)
    return rgb


def decode_elevation(rgb):
    rgb = rgb.astype("int32")
    elev = (rgb[..., 0] * 256 + rgb[..., 1] - ELEV_OFFSET).astype("float64")
    elev[rgb[..., 2] > 0] = np.nan
    return elev


def build_elevation():
    print("3. drowned-landscape elevation grids")
    names = dict(ELEV_FALLBACK_NAMES)
    try:
        with open(ROOT / "curated" / "drowned_landscapes.csv", encoding="utf-8", newline="") as f:
            names.update({r["landscape_id"]: r["name"] for r in csv.DictReader(f) if r["landscape_id"] in ELEV_IDS})
    except OSError:
        pass
    grids = []
    for gid in ELEV_IDS:
        path = next((RAW / "LS01_gmrt_bathymetry").glob(gid + "_*.tif"))
        with Image.open(path) as im:
            scale, tie = im.tag_v2[33550], im.tag_v2[33922]
            z = np.asarray(im, dtype="float32")
        dlon, dlat, west, north = scale[0], scale[1], tie[3], tie[4]
        ok = np.isfinite(z) & (z > -9000) & (z < 9000)
        H, W = z.shape
        w = min(W, ELEV_TARGET_W)
        h = int(round(H * w / W))
        fx, fy = W / w, H / h                     # source cells per output pixel
        mean = block_mean(z, ok, h, w)
        rgb = encode_elevation(mean)
        out = save_png(Image.fromarray(rgb, "RGB"), f"elev_{gid}.png")

        # check: read the PNG back and compare with the block means
        back = decode_elevation(np.asarray(Image.open(out).convert("RGB")))
        inside = np.isfinite(mean) & (mean >= ELEV_MIN) & (mean <= ELEV_MAX)
        err = float(np.nanmax(np.abs(back[inside] - mean[inside])))
        assert err <= 0.5 + 1e-6 and np.array_equal(np.isnan(back), ~np.isfinite(mean)), f"{gid}: decode check failed ({err})"
        rng = np.random.default_rng(1)
        samples = []
        for _ in range(4):                        # the same means again, worked out cell by cell straight from the source grid
            r, c = int(rng.integers(0, h)), int(rng.integers(0, w))
            tot = area = 0.0
            for j in range(int(r * fy), min(H, int(math.ceil((r + 1) * fy)))):
                for i in range(int(c * fx), min(W, int(math.ceil((c + 1) * fx)))):
                    a = (min((r + 1) * fy, j + 1) - max(r * fy, j)) * (min((c + 1) * fx, i + 1) - max(c * fx, i))
                    if ok[j, i] and a > 0:
                        tot, area = tot + a * float(z[j, i]), area + a
            samples.append((r, c, round(tot / area, 2) if area else None, None if np.isnan(back[r, c]) else int(back[r, c])))
            if area and ELEV_MIN <= tot / area <= ELEV_MAX:
                assert abs(tot / area - back[r, c]) <= 0.5 + 1e-4, f"{gid}: sample check failed {samples[-1]}"

        east = west + W * dlon
        south = north - H * dlat
        lat_c = north - (np.arange(h) + 0.5) * fy * dlat
        row_km2 = (KM_PER_DEG * fy * dlat) * (KM_PER_DEG * fx * dlon * np.cos(np.radians(lat_c)))
        land = {str(s): round(float((((back > s) & np.isfinite(back)) * row_km2[:, None]).sum())) for s in (0, -20, -40, -60, -80, -100, -120)}
        res = re.search(r"_(\d+)m\.tif$", path.name).group(1)
        grids.append(dict(
            id=gid, name=names[gid], file=f"img/elev_{gid}.png", width=w, height=h,
            west=round(wrap_lon(west), 5), east=round(wrap_lon(east), 5), south=round(south, 5), north=round(north, 5),
            crosses_antimeridian=bool(east > 180), lon_span_deg=round(east - west, 5),
            dlon=fx * dlon, dlat=fy * dlat, source_cells_per_pixel=[round(fx, 4), round(fy, 4)], source_size=[W, H],
            source_file=path.name, source_resolution_m=int(res),
            nodata_pixels=int((~np.isfinite(mean)).sum()),
            true_elevation_min_m=round(float(np.nanmin(mean)), 1), true_elevation_max_m=round(float(np.nanmax(mean)), 1),
            pixels_clamped_low=int((mean < ELEV_MIN).sum()), pixels_clamped_high=int((mean > ELEV_MAX).sum()),
            row_km2=[round(float(v), 4) for v in row_km2],
            land_km2_above_sea_level=land,
        ))
        print(f"  {gid} {names[gid][:34]:34} {W}x{H} -> {w}x{h} (block {fx:.2f} x {fy:.2f} cells), {out.stat().st_size / 1024:,.0f} kB, "
              f"max decode error {err:.2f} m, no-data {grids[-1]['nodata_pixels']}, clamped low/high {grids[-1]['pixels_clamped_low']}/{grids[-1]['pixels_clamped_high']}")
        print(f"     lon {grids[-1]['west']}..{grids[-1]['east']}  lat {grids[-1]['south']}..{grids[-1]['north']}   (row, col, source block mean, decoded): {samples}")
        print(f"     land km2 above sea level: {land}")
    obj = {
        "encoding": {
            "formula": "elevation_m = R * 256 + G - 1000",
            "detail": ("8-bit RGB PNG. R = high byte and G = low byte of (elevation in whole metres, clamped to -400..+600) + 1000. "
                       "B = 0 for data, B = 255 where the source had no data. Pixel (0,0) is the north-west corner; rows run north to south."),
            "clamp_m": [ELEV_MIN, ELEV_MAX], "offset": ELEV_OFFSET, "nodata": "B > 0",
            "draw_tip": "Draw to a canvas with image smoothing off and never rescale before reading pixels: any blending destroys the values.",
        },
        "pixel_area": ("row_km2[row] is the area in km2 of one pixel in that row: (111.32 * dlat) * (111.32 * dlon * cos(latitude of row centre)), "
                       "row centre latitude = north - (row + 0.5) * dlat. Land area above a sea level s = sum of row_km2[row] over pixels with elevation > s."),
        "method": ("Area-weighted block mean of the GMRT grid (valid cells only) down to 700 px wide, rounded to whole metres. width and height are in pixels "
                   "(west-east, north-south). Today's seafloor, not corrected for land uplift or sediment. land_km2_above_sea_level is a check value "
                   "computed from the PNG exactly as pixel_area describes (elevation > level; enclosed basins below the level count as sea)."),
        "source": "GMRT GridServer grids (LS01), Ryan et al. 2009, CC BY 4.0",
        "grids": grids,
    }
    write_json("elevation_index.json", obj)


# --------------------------------------------------------------------------- 4. Blinkerwall
BW_AZIMUTH = 315.0          # light from the north-west
BW_OVERVIEW = dict(z_factor=12.0, altitude=40.0)     # vertical exaggeration, light height in degrees
BW_DETAIL_LIGHT = dict(z_factor=25.0, altitude=30.0)
BW_LONG_SIDE = 1600
# Detail window in source-grid pixels (col0, row0, col1, row1) and how much it is enlarged. Chosen after looking at the overview:
# the wall is a line one grid cell wide and only shows at full resolution.
BW_DETAIL = (820, 900, 1620, 1300)
BW_DETAIL_ZOOM = 2
# The faint line taken to be the wall, traced BY EYE on the full-resolution relief, in source-grid pixels (col, row), west to east.
# Not a published trace. The last point (east of col 1365) is the least certain.
BW_WALL_TRACE = [(985, 1227), (1070, 1201), (1140, 1193), (1212, 1194), (1260, 1198), (1310, 1187), (1365, 1168), (1440, 1130)]


def hillshade(z, cell, zf, az, alt):
    """Shaded relief 0..1. z may contain NaN (result is NaN there and next to it)."""
    gy, gx = np.gradient(z, cell)              # gy: change per metre going down the image (south), gx: going east
    dz_e, dz_n = gx * zf, -gy * zf
    norm = np.sqrt(dz_e ** 2 + dz_n ** 2 + 1)
    a, e = math.radians(az), math.radians(alt)
    le, ln, lu = math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)
    return np.clip((-dz_e * le - dz_n * ln + lu) / norm, 0, 1)


def shade_to_image(sh):
    """Grey + alpha image: no-data becomes transparent."""
    nod = ~np.isfinite(sh)
    g = np.where(nod, 0, np.rint(sh * 255)).astype("uint8")
    a = np.where(nod, 0, 255).astype("uint8")
    return Image.fromarray(np.dstack([g, a]), "LA")


def build_blinkerwall():
    print("4. Blinkerwall")
    with zipfile.ZipFile(RAW / "LS06_blinkerwall_bathymetry" / "data-2024-0002.zip") as zf:
        member = [n for n in zf.namelist() if n.lower().endswith(".tif")][0]
        others = [n for n in zf.namelist() if n != member]
        with Image.open(io.BytesIO(zf.read(member))) as im:
            scale, tie, geo = im.tag_v2[33550], im.tag_v2[33922], str(im.tag_v2.get(34737, ""))
            z = np.asarray(im, dtype="float32").copy()
    assert "UTM_Zone_32N" in geo, "unexpected projection: " + geo[:80]
    cell, x0, y0 = float(scale[0]), float(tie[3]), float(tie[4])
    nod = ~np.isfinite(z) | (z == 0) | (z < -1000)          # 0 fills the unsurveyed area
    z[nod] = np.nan
    H, W = z.shape
    tf = pyproj.Transformer.from_crs("EPSG:32632", "EPSG:4326", always_xy=True)

    def lonlat(col, row):
        lo, la = tf.transform(x0 + col * cell, y0 - row * cell)
        return [round(lo, 6), round(la, 6)]

    sh = hillshade(z, cell, BW_OVERVIEW["z_factor"], BW_AZIMUTH, BW_OVERVIEW["altitude"])
    f = max(1, int(math.ceil(max(H, W) / BW_LONG_SIDE)))
    oh, ow = H // f, W // f
    mean = block_mean(sh[:oh * f, :ow * f], np.isfinite(sh[:oh * f, :ow * f]), oh, ow)
    over = save_png(shade_to_image(mean), "blinkerwall_hillshade.png")
    valid = z[np.isfinite(z)]
    trace_len = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(BW_WALL_TRACE[:-1], BW_WALL_TRACE[1:])) * cell
    trace_depth = [float(z[r, c]) for c, r in BW_WALL_TRACE if np.isfinite(z[r, c])]
    obj = {
        "source": "Geersen et al. 2024, PNAS, doi:10.1073/pnas.2312008121; IOW data-2024-0002, 2 m ship multibeam grid (LS06), CC BY 4.0",
        "source_grid": {"member": member, "width": W, "height": H, "pixel_size_m": cell, "crs": "EPSG:32632 (WGS84 / UTM zone 32N)",
                        "utm_bounds_m": {"west": x0, "east": x0 + W * cell, "south": y0 - H * cell, "north": y0},
                        "corners_lonlat": {"nw": lonlat(0, 0), "ne": lonlat(W, 0), "se": lonlat(W, H), "sw": lonlat(0, H)},
                        "surveyed_fraction": round(float(np.isfinite(z).mean()), 4)},
        "depth_m": {"shallowest": round(float(valid.max()), 2), "deepest": round(float(valid.min()), 2),
                    "median": round(float(np.median(valid)), 2), "note": "negative = below sea level; 0 in the source marks unsurveyed cells and is treated as no data"},
        "hillshade": {"light_from_azimuth_deg": BW_AZIMUTH,
                      "note": "grey + alpha PNG, unsurveyed seabed is transparent; north is up (UTM grid north, within about 2.5 degrees of true north)"},
        "overview": {"file": "img/blinkerwall_hillshade.png", "width": ow, "height": oh, "pixel_size_m": cell * f,
                     "utm_bounds_m": {"west": x0, "east": x0 + ow * f * cell, "south": y0 - oh * f * cell, "north": y0},
                     "corners_lonlat": {"nw": lonlat(0, 0), "ne": lonlat(ow * f, 0), "se": lonlat(ow * f, oh * f), "sw": lonlat(0, oh * f)},
                     "light_altitude_deg": BW_OVERVIEW["altitude"], "vertical_exaggeration": BW_OVERVIEW["z_factor"],
                     "wall_ends_px": [[round(c / f, 1), round(r / f, 1)] for c, r in (BW_WALL_TRACE[0], BW_WALL_TRACE[-1])],
                     "wall_trace_px": [[round(c / f, 1), round(r / f, 1)] for c, r in BW_WALL_TRACE],
                     "wall_visible": "barely: at 4 m per pixel the wall is thinner than a pixel. Use the detail image."},
        "wall": {"status": ("Traced by eye for this site from the full-resolution relief: a faint, slightly wavy line one grid cell (2 m) wide. "
                            "It is NOT a published trace. The easternmost segment is the least certain."),
                 "trace_lonlat": [lonlat(c + 0.5, r + 0.5) for c, r in BW_WALL_TRACE],
                 "trace_source_px": [list(p) for p in BW_WALL_TRACE],
                 "trace_length_m": round(trace_len), "published_length_m": 971,
                 "depth_along_trace_m": [round(min(trace_depth), 1), round(max(trace_depth), 1)]},
        "wall_vector_in_archive": None,
        "wall_vector_note": ("Neither archive contains a vector trace of the wall or stone positions: each holds a single GeoTIFF"
                             + (" (other members: " + ", ".join(others) + ")" if others else "") + "."),
    }
    print(f"  grid {W}x{H} at {cell} m, surveyed {obj['source_grid']['surveyed_fraction']:.1%}, depth {obj['depth_m']['deepest']}..{obj['depth_m']['shallowest']} m")
    print(f"  overview {ow}x{oh} at {cell * f} m/px, {over.stat().st_size / 1024:,.0f} kB; corners {obj['source_grid']['corners_lonlat']}")
    if BW_DETAIL:
        c0, r0, c1, r1 = BW_DETAIL
        k = BW_DETAIL_ZOOM
        pad = 4                                    # shade a slightly larger window so the edges are clean
        zc = z[r0 - pad:r1 + pad, c0 - pad:c1 + pad]
        shd = hillshade(zc, cell, BW_DETAIL_LIGHT["z_factor"], BW_AZIMUTH, BW_DETAIL_LIGHT["altitude"])[pad:-pad, pad:-pad]
        gaps = int((~np.isfinite(z[r0:r1, c0:c1])).sum())
        assert gaps < 0.001 * shd.size, "detail window reaches into unsurveyed seabed"
        shd = np.where(np.isfinite(shd), shd, np.nanmedian(shd))       # a few single-cell gaps: paint them the typical grey
        big =Image.fromarray(np.rint(shd * 255).astype("uint8"), "L").resize(((c1 - c0) * k, (r1 - r0) * k), Image.BICUBIC)
        det = save_png(big, "blinkerwall_hillshade_detail.png")
        px = lambda c, r: [round((c + 0.5 - c0) * k, 1), round((r + 0.5 - r0) * k, 1)]
        obj["detail"] = {"file": "img/blinkerwall_hillshade_detail.png", "width": big.width, "height": big.height, "pixel_size_m": cell / k,
                         "note": f"full-resolution (2 m) relief enlarged {k}x with smooth interpolation; plain grey PNG; {gaps} unsurveyed cells painted mid-grey",
                         "light_altitude_deg": BW_DETAIL_LIGHT["altitude"], "vertical_exaggeration": BW_DETAIL_LIGHT["z_factor"],
                         "source_window_px": {"col0": c0, "row0": r0, "col1": c1, "row1": r1},
                         "position_in_overview_px": {"x0": c0 / f, "y0": r0 / f, "x1": c1 / f, "y1": r1 / f},
                         "utm_bounds_m": {"west": x0 + c0 * cell, "east": x0 + c1 * cell, "south": y0 - r1 * cell, "north": y0 - r0 * cell},
                         "corners_lonlat": {"nw": lonlat(c0, r0), "ne": lonlat(c1, r0), "se": lonlat(c1, r1), "sw": lonlat(c0, r1)},
                         "depth_m": {"shallowest": round(float(np.nanmax(z[r0:r1, c0:c1])), 2), "deepest": round(float(np.nanmin(z[r0:r1, c0:c1])), 2)},
                         "wall_ends_px": [px(*BW_WALL_TRACE[0]), px(*BW_WALL_TRACE[-1])],
                         "wall_trace_px": [px(c, r) for c, r in BW_WALL_TRACE]}
        print(f"  detail {big.width}x{big.height} at {cell / k} m/px, {det.stat().st_size / 1024:,.0f} kB; wall ends in detail px {obj['detail']['wall_ends_px']}, "
              f"in overview px {obj['overview']['wall_ends_px']}")
        print(f"  traced line: {trace_len:.0f} m long, depth {min(trace_depth):.1f}..{max(trace_depth):.1f} m, ends {obj['wall']['trace_lonlat'][0]} to {obj['wall']['trace_lonlat'][-1]}")
    with zipfile.ZipFile(RAW / "LS06_blinkerwall_bathymetry" / "data-2024-0005.zip") as zf:
        obj["not_used"] = ("data-2024-0005.zip holds " + ", ".join(zf.namelist()) + ": a coarse (350 m) reconstructed land surface for the "
                           "lake lowstand, not converted here.")
    write_json("blinkerwall.json", obj)


# --------------------------------------------------------------------------- 5. North Sea features
NS_BOX = (-4.0, 50.0, 10.0, 58.0)       # west, south, east, north
NS_TOL = 0.002                          # degrees (about 150-200 m)


def nd(v):
    """Empty markers in the EMODnet tables become None."""
    if v is None or (isinstance(v, str) and v.strip() in ("", "N/D", "No comment", "No comments")):
        return None
    return v.strip() if isinstance(v, str) else v


def build_northsea():
    print("5. North Sea palaeo-channels and submerged forests")
    w, s, e, n = NS_BOX
    folder = RAW / "LS05_emodnet_submerged_landscapes"
    with open(folder / "PL_Palaeo_Channel.geojson", encoding="utf-8") as f:
        ch = json.load(f)
    assert "4326" in json.dumps(ch.get("crs", "")), "channels are not in EPSG:4326"
    channels, kinds, n_all = [], {}, len(ch["features"])
    for ft in ch["features"]:
        g, p = ft.get("geometry"), ft["properties"]
        if not g:
            continue
        parts = g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]
        lines = []
        for part in parts:
            a = np.asarray(part, dtype="float64")[:, :2]
            inside = (a[:, 0] >= w) & (a[:, 0] <= e) & (a[:, 1] >= s) & (a[:, 1] <= n)
            run = []
            for pt, ok in zip(a, inside):              # keep the stretches that lie inside the box
                if ok:
                    run.append(pt)
                elif run:
                    lines.append(run); run = []
            if run:
                lines.append(run)
        lines = [t for t in (tidy(simplify(np.array(r), NS_TOL, False), 3, False) for r in lines if len(r) >= 2) if t]
        if not lines:
            continue
        kind = nd(p.get("fea_sub_ty"))
        kinds[kind] = kinds.get(kind, 0) + 1
        channels.append(dict(id=p.get("feature_id"), kind=kind, name=nd(p.get("name")), country=p.get("code"),
                             chron_yng=p.get("chron_yng") or None, chron_old=p.get("chron_old") or None, chron_desc=nd(p.get("chron_desc")),
                             confidence=p.get("conf"), lines=lines))
    with open(folder / "P_Submerged_Forest.geojson", encoding="utf-8") as f:
        fo = json.load(f)
    forests = []
    for ft in fo["features"]:
        g, p = ft.get("geometry"), ft["properties"]
        if not g or g["type"] != "Point":
            continue
        lo, la = g["coordinates"][:2]
        if w <= lo <= e and s <= la <= n:
            forests.append(dict(id=p.get("feature_id"), name=nd(p.get("name")), lon=round(lo, 3), lat=round(la, 3), kind=nd(p.get("fea_sub_ty")),
                                country=p.get("code"), chron_yng=p.get("chron_yng") or None, chron_old=p.get("chron_old") or None,
                                chron_desc=nd(p.get("chron_desc")), confidence=p.get("conf"), comments=nd(p.get("comments"))))
    obj = {
        "source": "EMODnet Geology submerged landscapes (LS05): layers PL_Palaeo_Channel and P_Submerged_Forest",
        "crs": "longitude, latitude in degrees (WGS84)",
        "bbox": {"west": w, "south": s, "east": e, "north": n},
        "note": ("channels: each has lines = list of lines, each a list of [lon, lat]. chron_yng / chron_old are copied from the source "
                 "(years before present as far as the source describes them; 0 in the source = not given, shown here as null). "
                 "kind is the source's own sub-type. forests: one point each. "
                 "CAUTION: see channel_kinds. In this box the layer holds only German-sector 'Buried tunnel valley' lines: channels cut by meltwater "
                 "under older ice sheets and now buried under sediment, which the source dates only as 'Pleistocene'. They are not the rivers of "
                 "Doggerland, and the layer has no British, Dutch, Danish or Norwegian channels in this box."),
        "channel_kinds": kinds,
        "channels": channels, "forests": forests,
    }
    write_json("north_sea_features.json", obj)
    pts = [pt for c in channels for l in c["lines"] for pt in l]
    a = np.array(pts) if pts else np.zeros((0, 2))
    print(f"  channels: {len(channels)} of {n_all} features fall in the box, {sum(len(c['lines']) for c in channels)} lines, {len(pts):,} points")
    if len(a):
        print(f"  channel lon {a[:, 0].min()}..{a[:, 0].max()}  lat {a[:, 1].min()}..{a[:, 1].max()}")
    print(f"  channel kinds: {kinds}")
    print(f"  channel countries: { {k: sum(1 for c in channels if c['country'] == k) for k in sorted({c['country'] for c in channels})} }")
    print(f"  forests: {len(forests)} of {len(fo['features'])} in the box; countries { {k: sum(1 for c in forests if c['country'] == k) for k in sorted({c['country'] for c in forests})} }")


# --------------------------------------------------------------------------- 6. stone points
PT_PER_PERIOD = 30
PT_HEIGHT = 200
PT_MAX_WIDTH = 320
PT_INK = (34, 34, 34)
PT_MIN_SOURCE_PX = 110     # prefer shapes drawn at least this tall in the scan, so the enlarged picture is not blocky
PT_TRIES = 8               # how many images of one site to look at before settling for the sharpest seen
PERIOD_BY_TYPE = {"Backed-points": "late_palaeolithic", "Microliths": "mesolithic"}   # the archive's own rule (02_Scripts/outline_extraction.R)


def natural(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def build_points():
    print("6. stone point outlines")
    out_dir = IMG / "points"
    with zipfile.ZipFile(RAW / "HU31_point_outlines_central_germany" / "Projectile_points_Hesse.zip") as zf:
        meta_rows = list(csv.DictReader(io.StringIO(zf.read("01_Data/outline_metadata_Riede_mod.csv").decode("utf-8-sig"))))
        meta = {r["IMAGE_ID"]: r for r in meta_rows}
        jpgs = sorted((n for n in zf.namelist() if n.lower().endswith(".jpg")), key=natural)
        by_period = {"late_palaeolithic": {}, "mesolithic": {}}
        unmatched = 0
        for n in jpgs:
            stem = n.split("/")[-1][:-4]
            image_id = stem.split("_prep")[0]                     # same split as the archive's own R script
            row = meta.get(image_id)
            period = PERIOD_BY_TYPE.get(row["artefact_type"]) if row else None
            if not period:
                unmatched += 1
                continue
            by_period[period].setdefault(row["site_name"], []).append((n, stem, image_id))
        counts = {p: (sum(len(v) for v in d.values()), len(d)) for p, d in by_period.items()}
        print(f"  {len(jpgs)} images, {len(meta_rows)} table rows; labelled: {counts} (images, sites); without a table row: {unmatched}")

        def shape_of(n):
            """The dark shape in one scan: grey image and bounding box (y0, y1, x0, x1)."""
            g = np.asarray(Image.open(io.BytesIO(zf.read(n))).convert("L"))
            ys, xs = np.where(g < 128)
            return g, (int(ys.min()), int(ys.max()) + 1, int(xs.min()), int(xs.max()) + 1)

        def take(queue):
            """Next image of a site, skipping (a few) shapes that were scanned too small to enlarge cleanly."""
            seen = []
            while queue and len(seen) < PT_TRIES:
                cand = queue.pop(0)
                g, box = shape_of(cand[0])
                seen.append((box[1] - box[0], cand, g, box))
                if seen[-1][0] >= PT_MIN_SOURCE_PX:
                    break
            best = max(range(len(seen)), key=lambda k: (seen[k][0] >= PT_MIN_SOURCE_PX, seen[k][0]))
            queue[:0] = [s[1] for k, s in enumerate(seen) if k != best]      # put the others back, in order
            return seen[best][1:]

        chosen = []
        for period, sites in by_period.items():                   # round-robin over sites so no site dominates
            queues = [list(sites[s]) for s in sorted(sites)]
            picked = []
            while len(picked) < PT_PER_PERIOD and any(queues):
                for q in queues:
                    if q and len(picked) < PT_PER_PERIOD:
                        picked.append((period,) + take(q))
            chosen.append(picked)
        order = [x for pair in zip(*chosen) for x in pair]          # alternate the two periods
        order += [x for c in chosen for x in c[min(map(len, chosen)):]]

        items = []
        for i, (period, (n, stem, image_id), g, (y0, y1, x0, x1)) in enumerate(order, 1):
            row = meta[image_id]
            fill = float((g[y0:y1, x0:x1] < 128).mean())
            pad = max(2, int(0.03 * max(y1 - y0, x1 - x0)))
            crop = np.full((y1 - y0 + 2 * pad, x1 - x0 + 2 * pad), 255, dtype="uint8")
            crop[pad:-pad, pad:-pad] = g[y0:y1, x0:x1]
            k = min(PT_HEIGHT / crop.shape[0], PT_MAX_WIDTH / crop.shape[1])
            size = (max(1, round(crop.shape[1] * k)), max(1, round(crop.shape[0] * k)))
            small = np.asarray(Image.fromarray(crop, "L").resize(size, Image.LANCZOS))
            rgba = np.zeros(small.shape + (4,), dtype="uint8")
            rgba[..., :3] = PT_INK
            rgba[..., 3] = 255 - small                               # dark shape, transparent background
            name = f"p{i:02d}.png"
            save_png(Image.fromarray(rgba, "RGBA"), f"points/{name}")
            m = re.search(r"_prep_([A-Za-z]+)_pseudo", stem)
            items.append(dict(
                file=f"img/points/{name}", period=period, site=row["site_name"], country=row["country"], region=row["Region"],
                lat=float(row["latitude_y"]), lon=float(row["longitude_x"]),
                artefact_type=row["artefact_type"], culture=row["archaeological_culture_name"], archaeological_period=row["archaeological_period"],
                shape_type_from_file_name=m.group(1) if m else None,
                dating_BP=row["dating_BP"], dating_method=row["dating_method"], citation=row["citation_reference"],
                image_id=image_id, source_image=stem + ".jpg", width=size[0], height=size[1],
                source_shape_px=[int(x1 - x0), int(y1 - y0)], fill_of_bounding_box=round(fill, 3),
            ))
    obj = {
        "source": "Hess, Matzig and Riede 2024, doi:10.5281/zenodo.14566780 (HU31), CC BY 4.0",
        "labels": ("period comes from the archive's table 01_Data/outline_metadata_Riede_mod.csv, joined on IMAGE_ID (the file name up to '_prep'): "
                   "artefact_type 'Backed-points' (culture 'Federmessergruppen') = late_palaeolithic, 'Microliths' (culture 'Early Mesolithic') = mesolithic. "
                   "This is the rule the archive's own script uses. Labels are per source plate (one site and reference), not judged per artefact."),
        "measurements": ("The archive gives no lengths, widths or weights and the scale file its scripts refer to is not included, so every image is "
                         "scaled to the same height: the pictures show shape, not size. source_shape_px is the size in the scanned plate (scan "
                         "resolution unknown, not comparable between plates)."),
        "dating_note": "dating_BP is copied as given; the table does not say whether these are calibrated years.",
        "image_format": f"PNG, {PT_HEIGHT} px tall (narrower if very wide), filled dark silhouette on a transparent background",
        "counts": {p: sum(1 for it in items if it["period"] == p) for p in ("late_palaeolithic", "mesolithic")},
        "points": items,
    }
    write_json("points.json", obj)
    total = sum((IMG / "points" / Path(it["file"]).name).stat().st_size for it in items)
    print(f"  wrote {len(items)} images to {out_dir.relative_to(ROOT)} ({total / 1024:,.0f} kB in total); counts {obj['counts']}")
    print(f"  sites used: {len({it['site'] for it in items})}; lowest bounding-box fill {min(it['fill_of_bounding_box'] for it in items)}; "
          f"shape height in the scans {min(it['source_shape_px'][1] for it in items)}..{max(it['source_shape_px'][1] for it in items)} px")
    for period in ("late_palaeolithic", "mesolithic"):
        per_site = {}
        for it in items:
            if it["period"] == period:
                per_site[it["site"]] = per_site.get(it["site"], 0) + 1
        print(f"  {period}: {len(per_site)} sites, images per site {sorted(per_site.values())}")


# --------------------------------------------------------------------------- main
STEPS = {"land": build_land, "ice": build_ice, "elevation": build_elevation, "blinkerwall": build_blinkerwall,
         "northsea": build_northsea, "points": build_points}


def main():
    wanted = [a for a in sys.argv[1:] if a in STEPS] or list(STEPS)
    unknown = [a for a in sys.argv[1:] if a not in STEPS]
    if unknown:
        sys.exit(f"unknown step(s): {unknown}; choose from {list(STEPS)}")
    for name in wanted:
        STEPS[name]()
    print("files written:")
    for p in WRITTEN:
        if p.parent.name != "points":
            print(f"  {p.relative_to(ROOT).as_posix():42} {p.stat().st_size:>10,} bytes")
    pts = [p for p in WRITTEN if p.parent.name == "points"]
    if pts:
        print(f"  docs/img/points/ ({len(pts)} files){'':17} {sum(p.stat().st_size for p in pts):>10,} bytes")
    print(f"this run wrote {len(WRITTEN)} files, {sum(p.stat().st_size for p in WRITTEN) / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
