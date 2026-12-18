"""Read values from the PaleoClim climate maps (CL57) at given places.

Each period is a zip of GeoTIFFs. Temperatures are stored as tenths of a degree.
"""
import io
import zipfile

import numpy as np
from PIL import Image

from common import RAW

Image.MAX_IMAGE_PIXELS = None
FOLDER = RAW / "CL57_paleoclim_period_maps"
# period id used in the classroom tables -> (zip file, folder inside the zip, years covered)
PERIOD_FILES = {
    "late_glacial": ("HS1_v1_10m.zip", "", "17,000-14,700 cal BP (Heinrich Stadial 1)"),
    "bolling_allerod": ("BA_v1_10m.zip", "", "14,700-12,900 cal BP"),
    "younger_dryas": ("YDS_v1_10m.zip", "", "12,900-11,700 cal BP"),
    "early_holocene": ("EH_v1_10m.zip", "", "11,700-8,300 cal BP"),
    "present": ("CHELSA_cur_V1_2B_r10m.zip", "10min/", "AD 1979-2013"),
}
# variable name used in the tables -> (PaleoClim layer, divide by, description, unit)
VARIABLES = {
    "temp_annual_C": ("bio_1", 10.0, "Mean annual temperature", "deg C"),
    "temp_warmest_quarter_C": ("bio_10", 10.0, "Mean temperature of the warmest three months", "deg C"),
    "temp_coldest_quarter_C": ("bio_11", 10.0, "Mean temperature of the coldest three months", "deg C"),
    "precip_annual_mm": ("bio_12", 1.0, "Total yearly precipitation", "mm"),
    "precip_driest_quarter_mm": ("bio_17", 1.0, "Precipitation of the driest three months", "mm"),
}


class Layer:
    def __init__(self, period, variable):
        zname, sub, _ = PERIOD_FILES[period]
        layer, self.div, _, _ = VARIABLES[variable]
        with zipfile.ZipFile(FOLDER / zname) as z:
            im = Image.open(io.BytesIO(z.read(f"{sub}{layer}.tif")))
            self.a = np.asarray(im).astype("float64")
            scale, tie, nodata = im.tag_v2[33550], im.tag_v2[33922], im.tag_v2.get(42113)
        self.res, self.west, self.north = scale[0], tie[3], tie[4]
        bad = {-32768.0, 65535.0}
        try:
            bad.add(float(nodata))
        except (TypeError, ValueError):
            pass
        for b in bad:
            self.a[self.a == b] = np.nan

    def at(self, lat, lon):
        """Value at a point, or None over sea, ice-free gaps or outside the map."""
        if lat is None or lon is None:
            return None
        row, col = int((self.north - lat) / self.res), int((lon - self.west) / self.res)
        if not (0 <= row < self.a.shape[0] and 0 <= col < self.a.shape[1]):
            return None
        v = self.a[row, col]
        if np.isnan(v):                      # coastal sites often fall just off the land mask: try the neighbours
            win = self.a[max(0, row - 1):row + 2, max(0, col - 1):col + 2]
            if np.isnan(win).all():
                return None
            v = np.nanmean(win)
        return float(v) / self.div


def all_layers(periods=None, variables=None):
    return {(p, v): Layer(p, v) for p in (periods or PERIOD_FILES) for v in (variables or VARIABLES)}
