"""Sanity-check every file listed in catalog/download_log.csv.

Confirms each file is the kind of file its name says it is (not an error page),
and reports a one-line summary: rows, sheets, archive members or grid size.
Nothing is extracted or executed.

Run:  python -I scripts/check_raw.py
Needs only the standard library; uses numpy, Pillow and openpyxl if present.
"""
import csv
import gzip
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
csv.field_size_limit(10**9)

MAGIC = {
    ".zip": [b"PK\x03\x04"], ".xlsx": [b"PK\x03\x04"], ".xls": [b"\xd0\xcf\x11\xe0"],
    ".nc": [b"CDF", b"\x89HDF"], ".gz": [b"\x1f\x8b"], ".tif": [b"II*\x00", b"MM\x00*", b"II+\x00"],
    ".pdf": [b"%PDF"],
}


def tiff_header(path):
    """Read size and sample type straight from the TIFF tags (no pixel decoding)."""
    import struct
    b = path.read_bytes()
    e = "<" if b[:2] == b"II" else ">"
    off = struct.unpack(e + "I", b[4:8])[0]
    n = struct.unpack(e + "H", b[off:off + 2])[0]
    tags = {}
    for i in range(n):
        tag, typ, cnt, val = struct.unpack(e + "HHI4s", b[off + 2 + 12 * i: off + 14 + 12 * i])
        if cnt == 1 and typ in (3, 4):
            tags[tag] = struct.unpack(e + ("H" if typ == 3 else "I"), val[:2 if typ == 3 else 4])[0]
    kind = {1: "unsigned int", 2: "signed int", 3: "float"}.get(tags.get(339, 1), "?")
    ok = bool(tags.get(256) and tags.get(257))
    return ok, f"{tags.get(256)}x{tags.get(257)} px; {tags.get(258)}-bit {kind}; header only (needs rasterio/GDAL to read values)"


def summarise(path):
    ext = path.suffix.lower()
    head = path.read_bytes()[:2048] if path.stat().st_size < 5e8 else open(path, "rb").read(2048)
    if ext in MAGIC and not any(head.startswith(m) for m in MAGIC[ext]):
        return False, f"unexpected file signature {head[:8]!r}"
    if ext in (".txt", ".csv", ".tsv", ".14c", ".md", ".geojson") and head.lstrip()[:15].lower().startswith((b"<!doctype", b"<html")):
        return False, "looks like a web page, not data"

    if ext == ".zip":
        with zipfile.ZipFile(path) as z:
            bad = z.testzip()
            names = z.namelist()
        kinds = sorted({Path(n).suffix.lower() for n in names if not n.endswith("/")})
        return bad is None, f"{len(names)} members; types {' '.join(kinds)[:70]}"
    if ext == ".xlsx":
        try:
            import openpyxl
            wb = openpyxl.load_workbook(path, read_only=True)
            parts = [f"{ws.title} ({ws.max_row}x{ws.max_column})" for ws in wb.worksheets[:4]]
            return True, f"{len(wb.worksheets)} sheets: " + "; ".join(parts)[:90]
        except ImportError:
            return True, "xlsx (openpyxl not installed)"
    if ext == ".gz":
        with gzip.open(path, "rb") as g:
            inner = g.read(4)
        return inner.startswith((b"CDF", b"\x89HDF")), "gzip containing NetCDF"
    if ext == ".tif":
        try:
            from PIL import Image
            Image.MAX_IMAGE_PIXELS = None
            with Image.open(path) as im:
                tags = im.tag_v2
                scale, tie = tags.get(33550), tags.get(33922)
                info = f"{im.size[0]}x{im.size[1]} px"
                if scale and tie:
                    west, north = tie[3], tie[4]
                    info += (f"; pixel {scale[0]:.5f} deg; covers lon {west:.2f} to {west + scale[0] * im.size[0]:.2f},"
                             f" lat {north - scale[1] * im.size[1]:.2f} to {north:.2f}")
                try:
                    import numpy as np
                    a = np.asarray(im, dtype="float32")
                    a = a[np.isfinite(a) & (a > -20000) & (a < 20000)]
                    info += f"; elevation {a.min():.0f} to {a.max():.0f} m"
                except Exception as exc:  # noqa: BLE001
                    info += f"; values not read ({type(exc).__name__})"
            return True, info
        except ImportError:
            return True, "tiff (Pillow not installed)"
        except Exception:  # noqa: BLE001  e.g. 64-bit float rasters, which Pillow cannot decode
            return tiff_header(path)
    if ext == ".geojson":
        d = json.loads(path.read_text(encoding="utf-8"))
        return d.get("type") == "FeatureCollection", f"{len(d.get('features', []))} features"
    if ext in (".csv", ".tsv"):
        with open(path, encoding="utf-8", errors="replace", newline="") as f:
            reader = csv.reader(f, delimiter="\t" if ext == ".tsv" else ",")
            header = next(reader)
            n = sum(1 for _ in reader)
        return n > 0, f"{n} rows x {len(header)} columns"
    if ext in (".txt", ".14c", ".md"):
        text = path.read_text(encoding="utf-8", errors="replace")
        return len(text) > 200, f"{text.count(chr(10))} lines of text"
    return True, f"{ext or 'file'} signature ok"


def main():
    with open(ROOT / "catalog" / "download_log.csv", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    problems = 0
    for r in rows:
        path = ROOT / r["file"]
        try:
            ok, note = summarise(path)
        except Exception as exc:  # noqa: BLE001
            ok, note = False, f"{type(exc).__name__}: {exc}"
        problems += not ok
        print(f"{'ok ' if ok else 'BAD'} {r['source_id']} {path.name[:52]:52} {note}")
    print(f"\n{len(rows)} files checked, {problems} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
