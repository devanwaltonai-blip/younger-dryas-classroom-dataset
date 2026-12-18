"""Shared settings and helpers for building the classroom tables.

Every table in classroom/ uses the same conventions, defined here:
  * ages in calibrated years before present (cal BP, present = AD 1950)
  * 100-year bins labelled by their midpoint (12,850 means 12,900 to 12,800)
  * four named periods with fixed boundaries
  * a short list of world regions defined by bounding boxes
"""
import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
RAW = ROOT / "raw"
OUT = ROOT / "classroom"
META = OUT / "_meta"
CODING = OUT / "ai_coding"

csv.field_size_limit(10**9)

# --- time ---------------------------------------------------------------
WINDOW_OLD, WINDOW_YOUNG = 16000, 8000          # cal BP
BA_START, YD_START, YD_END = 14650, 12850, 11650

PERIODS = [  # (order, short id, label, older limit, younger limit)
    (1, "late_glacial", "Late Glacial cold (before 14,650)", 99999, BA_START),
    (2, "bolling_allerod", "Bolling-Allerod warm (14,650-12,850)", BA_START, YD_START),
    (3, "younger_dryas", "Younger Dryas cold (12,850-11,650)", YD_START, YD_END),
    (4, "early_holocene", "Early Holocene warm (after 11,650)", YD_END, -99999),
]


def period_of(age):
    """Short period id for an age in cal BP."""
    for _, pid, _, old, young in PERIODS:
        if young < age <= old:
            return pid
    return ""


def bin100(age):
    """Midpoint of the 100-year bin containing this age."""
    return int(math.floor(age / 100.0) * 100 + 50)


BINS = list(range(WINDOW_OLD - 50, WINDOW_YOUNG, -100))   # 15,950 ... 8,050

# --- space --------------------------------------------------------------
# (region_id, name, lon_min, lat_min, lon_max, lat_max, note)   first match wins
REGIONS = [
    ("LEV_S", "Southern Levant", 34.0, 29.0, 37.0, 33.5, "Natufian heartland: Israel, Palestine, Jordan"),
    ("LEV_N", "Northern Levant and Upper Mesopotamia", 35.5, 33.5, 44.5, 38.6, "Lebanon, Syria, southeast Turkey, northern Iraq: Abu Hureyra, Gobekli Tepe"),
    ("ANAT", "Central and western Anatolia", 26.0, 36.0, 35.5, 41.0, "Turkey west of the Euphrates bend"),
    ("ZAGROS", "Zagros and Iranian plateau", 44.5, 29.0, 56.0, 38.6, "Western Iran and Iraqi Kurdistan"),
    ("EUR_N", "Northern Europe", -11.0, 49.0, 32.0, 62.0, "Britain to the Baltic: reindeer hunters at the edge of the ice"),
    ("EUR_S", "Southern Europe", -10.0, 36.0, 30.0, 49.0, "Iberia, France south of Paris, Italy, Balkans"),
    ("AFR_N", "North Africa and the Nile", -17.5, 12.0, 37.0, 35.9, "Maghreb, Sahara, Nile valley"),
    ("CHINA_N", "North China", 100.0, 32.0, 125.0, 45.0, "Loess Plateau and North China Plain: early pottery and millet"),
    ("JAPAN", "Japan", 128.0, 30.0, 146.5, 46.0, "Incipient Jomon pottery-making foragers"),
    ("BERINGIA", "Alaska and Yukon", -170.0, 54.0, -128.0, 72.0, "Eastern end of the Bering land bridge"),
    ("NAM_W", "Western North America", -128.0, 25.0, -95.0, 54.0, "Great Basin, Plains and Pacific coast: Clovis and Folsom"),
    ("NAM_E", "Eastern North America", -95.0, 25.0, -60.0, 54.0, "Eastern woodlands: Clovis and later fluted points"),
    ("SAM", "South America", -82.0, -56.0, -34.0, 13.0, "Andes, pampas and Patagonia: fishtail points"),
]


def region_of(lat, lon):
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError):
        return ""
    for rid, _, x0, y0, x1, y1, _ in REGIONS:
        if x0 <= lon < x1 and y0 <= lat < y1:
            return rid
    return ""


# --- output -------------------------------------------------------------
def fmt(v, nd=None):
    if v is None:
        return ""
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v):
            return ""
        if nd is not None:
            v = round(v, nd)
        if float(v).is_integer() and (nd is None or nd == 0):
            return str(int(v))
        return repr(v) if nd is None else f"{v:.{nd}f}".rstrip("0").rstrip(".")
    return str(v)


def write_table(rel_path, columns, rows, title, description, sources, notes=""):
    """Write a CSV plus a small metadata file used to build the codebook.

    columns: list of (name, description, unit, decimals or None)
    rows:    iterable of dicts
    """
    path = OUT / rel_path
    path.parent.mkdir(parents=True, exist_ok=True)
    names = [c[0] for c in columns]
    nd = {c[0]: (c[3] if len(c) > 3 else None) for c in columns}
    n = 0
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(names)
        for r in rows:
            w.writerow([fmt(r.get(k), nd[k]) for k in names])
            n += 1
    META.mkdir(parents=True, exist_ok=True)
    (META / (Path(rel_path).stem + ".json")).write_text(json.dumps({
        "file": rel_path.replace("\\", "/"), "title": title, "description": description,
        "rows": n, "sources": sources, "notes": notes,
        "columns": [{"name": c[0], "description": c[1], "unit": c[2]} for c in columns],
    }, indent=1), encoding="utf-8")
    print(f"  wrote {rel_path}: {n} rows x {len(names)} columns")
    return n


def read_csv(path, **kw):
    with open(path, encoding=kw.pop("encoding", "utf-8-sig"), errors="replace", newline="") as f:
        return list(csv.DictReader(f, **kw))


def num(x):
    try:
        v = float(str(x).replace(",", "").strip())
        return None if math.isnan(v) else v
    except (TypeError, ValueError):
        return None


def ascii_name(s):
    """Plain-ASCII version of a name so files open cleanly in spreadsheets."""
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s or ""))
    return "".join(ch for ch in s if ord(ch) < 128).strip()


def norm_text(s):
    """Tidy a free-text label before coding: plain ASCII, lower case, drop a French translation after ';', single spaces."""
    s = ascii_name(s).lower().split(";")[0]
    return " ".join(s.replace("_", " ").split())
