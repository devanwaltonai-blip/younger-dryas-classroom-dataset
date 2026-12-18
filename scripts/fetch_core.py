"""Download the 'core' tier of catalog/sources.csv into raw/.

Each source gets its own folder: raw/<source_id>_<slug>/. Files that already
exist are skipped, so the script can be re-run after an interruption.
A log of every file (size, SHA-256, URL) is written to catalog/download_log.csv.

Run from anywhere:  python -I scripts/fetch_core.py
Standard library only.
"""
import csv
import hashlib
import math
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
UA = {"User-Agent": "Mozilla/5.0 (data-fetch)"}

NOAA = "https://www.ncei.noaa.gov/pub/data/paleo"
SPRINGER = "https://static-content.springer.com/esm/art%3A10.1038%2F"
PELTIER = "https://www.atmosp.physics.utoronto.ca/~peltier/datasets/Ice7G_NA_VM7"
BINFORD = "https://raw.githubusercontent.com/D-PLACE/dplace-dataset-binford/main/cldf"
ZEN_HIJMA = "https://zenodo.org/api/records/10801302/files"
WFS = ("https://drive.emodnet-geology.eu/geoserver/bgs/wfs?service=WFS&version=2.0.0"
       "&request=GetFeature&outputFormat=application/json&srsName=EPSG:4326&typeNames=bgs:")
# Most of the palaeo-coastline layer is modelled raised shorelines on land in Norway
# (about 500 MB); leave those out.
NOT_NORWAY_MODELLED = "&CQL_FILTER=" + urllib.parse.quote("fea_sub_ty <> 'Raised shorelines (Modelled)'")
WCS = ("https://ows.emodnet-bathymetry.eu/wcs?service=WCS&version=2.0.1&request=GetCoverage"
       "&coverageId=emodnet__mean&format=image/tiff")

# (source_id, folder slug, url, filename or None to take it from the url)
FILES = [
    ("CL01", "ngrip_d18o", f"{NOAA}/icecore/greenland/summit/ngrip/gicc05-60ka-20yr.txt", None),
    ("CL02", "gisp2_temperature_accumulation", f"{NOAA}/icecore/greenland/summit/gisp2/isotopes/gisp2_temp_accum_alley2000.txt", None),
    ("CL03", "ngrip_temperature", f"{NOAA}/icecore/greenland/summit/ngrip/ngrip2014temp.txt", None),
    ("CL04", "greenland_calcium_dust", f"{NOAA}/icecore/greenland/summit/ngrip/gicc05-calcium-20yr.txt", None),
    ("CL05", "wais_co2", f"{NOAA}/icecore/antarctica/wais2014co2.txt", None),
    ("CL06", "wais_ch4", f"{NOAA}/icecore/antarctica/wais2015ch4.txt", None),
    ("CL07", "epica_domec_temperature", f"{NOAA}/icecore/antarctica/epica_domec/edc3deuttemp2007.txt", None),
    ("CL08", "wais_temperature", f"{NOAA}/icecore/antarctica/buizert2021/buizert2021wdc06a-temp.txt", None),
    ("CL09", "cariaco_greyscale", f"{NOAA}/contributions_by_author/hughen2000/cariaco2000_pc56_greyscale.txt", None),
    ("CL10", "cariaco_titanium", f"{NOAA}/contributions_by_author/haug2001/cariaco_ti.txt", None),
    ("CL11", "hulu_cave", f"{NOAA}/speleothem/china/hulu_2001.txt", None),
    ("CL12", "dongge_cave", f"{NOAA}/speleothem/china/dongge_2004.txt", None),
    ("CL12", "dongge_cave", f"{NOAA}/speleothem/china/dongge2005b.txt", None),
    ("CL13", "soreq_cave", f"{NOAA}/speleothem/israel/soreq_peqiin_2003.txt", None),
    ("CL14", "jeita_cave", f"{NOAA}/speleothem/asia/lebanon/jeita2015iso.txt", None),
    ("CL15", "bermuda_rise_overturning", f"{NOAA}/contributions_by_author/mcmanus2004/mcmanus2004.txt", None),
    ("CL16", "shakun_temperature_stack", f"{SPRINGER}nature10915/MediaObjects/41586_2012_BFnature10915_MOESM60_ESM.xls", None),
    ("CL17", "lgmr_global_mean_temperature", f"{NOAA}/reconstructions/osman2021/LGMR_GMST_ens.nc", None),
    ("CL18", "lgmr_gridded_air_temperature", f"{NOAA}/reconstructions/osman2021/LGMR_SAT_climo.nc", None),
    ("CL19", "barbados_sea_level", f"{NOAA}/paleocean/relative_sea_level/barbados2006.txt", None),
    ("CL19", "barbados_sea_level", f"{NOAA}/contributions_by_author/fairbanks1990/barbados_1990.txt", None),
    ("CL20", "sea_level_stack", f"{NOAA}/contributions_by_author/spratt2016/spratt2016.txt", None),
    ("CL21", "intcal20", "https://intcal.org/curves/intcal20.14c", None),
    ("CL22", "meerfelder_maar", f"{NOAA}/paleolimnology/europe/germany/meerfelder-maar2008.txt", None),
    ("CL23", "lake_kraakenes", f"{NOAA}/paleolimnology/europe/norway/kraakenes2009.txt", None),
    ("CL24", "laacher_see_radiocarbon", f"{NOAA}/radiocarbon/laacher-see2021.xlsx", None),
    ("CL25", "gisp2_volcanic_sulfate", f"{NOAA}/icecore/greenland/summit/gisp2/chem/volcano.txt", None),
    ("CL26", "north_america_ice_margins", "https://zenodo.org/api/records/8161764/files/NADI-1%20shapefiles%20Dalton%20et%20al.%20QSR.zip/content", "NADI-1_shapefiles_Dalton_et_al_QSR.zip"),
    ("CL27", "eurasia_ice_margins", "https://store.pangaea.de/Publications/HughesA-etal_2015/DATED-1_TimeSlices_shp.zip", None),
    ("CL28", "palaeofire_charcoal", "https://researchdata.reading.ac.uk/345/6/rpd_csv_files.zip", None),
    ("HU01", "p3k14c_radiocarbon", "https://raw.githubusercontent.com/people3k/p3k14c/main/inst/p3k14c_scrubbed_fuzzed.csv", None),
    ("HU02", "near_east_radiocarbon", "https://raw.githubusercontent.com/apalmisano82/NERD/main/nerd.csv", None),
    ("HU03", "japan_radiocarbon", "https://raw.githubusercontent.com/ercrema/japan_c14db/master/output/c14db_1.3.0.csv", None),
    ("HU04", "palaeolithic_europe_radiocarbon", "https://ees.kuleuven.be/en/geography/projects/14c-palaeolithic/download/radiocarbon-palaeolithic-europe-database-v33-extract.xlsx", None),
    ("HU05", "final_palaeolithic_sites", "https://zenodo.org/api/records/13132358/files/DB_FinalPalSites_publ_red.xlsx/content", "DB_FinalPalSites_publ_red.xlsx"),
    ("HU06", "ancient_dna_metadata", "https://dataverse.harvard.edu/api/access/datafile/13994515", "AADR_v66_annotation.tsv"),
    ("HU07", "binford_foragers", f"{BINFORD}/data.csv", None),
    ("HU07", "binford_foragers", f"{BINFORD}/societies.csv", None),
    ("HU07", "binford_foragers", f"{BINFORD}/variables.csv", None),
    ("HU07", "binford_foragers", f"{BINFORD}/codes.csv", None),
    ("HU07", "binford_foragers", f"{BINFORD}/README.md", None),
    ("HU08", "north_america_megafauna", f"{SPRINGER}s41467-021-21201-8/MediaObjects/41467_2021_21201_MOESM4_ESM.xlsx", None),
    ("HU09", "south_america_megafauna_fishtail", f"{SPRINGER}s41467-021-22506-4/MediaObjects/41467_2021_22506_MOESM4_ESM.xls", None),
    ("HU10", "okuzini_cave_fauna", "https://storage.googleapis.com/opencontext-export-tables/bd3f57be-6fcb-1149-2827-c112a467ca4c--v1--full.csv", "okuzini_cave_zooarchaeology.csv"),
    ("LS03", "paleocoastlines", "https://crc806db.uni-koeln.de/data/Z/Z2/Paleocoastlines.zip", None),
    ("LS04", "ice7g_time_slices", f"{PELTIER}/I7G_NA.VM7_1deg.13.nc.gz", None),
    ("LS04", "ice7g_time_slices", f"{PELTIER}/I7G_NA.VM7_1deg.12.5.nc.gz", None),
    ("LS04", "ice7g_time_slices", f"{PELTIER}/I7G_NA.VM7_1deg.12.nc.gz", None),
    ("LS04", "ice7g_time_slices", f"{PELTIER}/I7G_NA.VM7_1deg.11.5.nc.gz", None),
    ("LS05", "emodnet_submerged_landscapes", f"{WFS}P_Archaeological_Site", "P_Archaeological_Site.geojson"),
    ("LS05", "emodnet_submerged_landscapes", f"{WFS}PL_Palaeocoastline{NOT_NORWAY_MODELLED}", "PL_Palaeocoastline_excluding_norway_modelled.geojson"),
    ("LS05", "emodnet_submerged_landscapes", f"{WFS}PL_Palaeo_Channel", "PL_Palaeo_Channel.geojson"),
    ("LS05", "emodnet_submerged_landscapes", f"{WFS}P_Submerged_Forest", "P_Submerged_Forest.geojson"),
    ("LS06", "blinkerwall_bathymetry", "https://doi.iow.de/doi/2024/data-2024-0002/data-2024-0002.zip", None),
    ("LS06", "blinkerwall_bathymetry", "https://doi.iow.de/doi/2024/data-2024-0005/data-2024-0005.zip", None),
    ("LS07", "north_sea_sea_level", f"{ZEN_HIJMA}/01.2_Doggerland_EH_SLR_HOLSEA_database.xlsx/content", "01.2_Doggerland_EH_SLR_HOLSEA_database.xlsx"),
    ("LS07", "north_sea_sea_level", f"{ZEN_HIJMA}/01.1_Doggerland_EH_SLR_HOLSEA_database_TechnicalDocumentation.pdf/content", "01.1_Doggerland_EH_SLR_HOLSEA_database_TechnicalDocumentation.pdf"),
    ("LS08", "gobekli_tepe_terrain", "https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_N37_00_E038_00_DEM/Copernicus_DSM_COG_10_N37_00_E038_00_DEM.tif", None),
    # Two full-resolution (about 115 m) EMODnet windows; the service cannot rescale.
    ("LS02", "emodnet_bathymetry", f"{WCS}&subset=Long(1.5,3.5)&subset=Lat(52.5,54.25)", "southern_north_sea_1.5E-3.5E_52.5N-54.25N.tif"),
    ("LS02", "emodnet_bathymetry", f"{WCS}&subset=Long(11.2,12.0)&subset=Lat(54.0,54.4)", "bay_of_mecklenburg_11.2E-12.0E_54.0N-54.4N.tif"),
]

# GMRT serves grids at fixed steps (metres per pixel at the equator).
GMRT_LEVELS = [122, 244, 488, 976, 1952, 3904]
GMRT_PIXEL_BUDGET = 2.5e6          # about 10 MB per box
GMRT_OVERRIDE = {"D01": 488}       # Doggerland is the flagship example


def gmrt_requests():
    out = []
    with open(ROOT / "curated" / "drowned_landscapes.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            w, s, e, n = (float(r[k]) for k in ("lon_min", "lat_min", "lon_max", "lat_max"))
            coslat = math.cos(math.radians((s + n) / 2))
            level = GMRT_OVERRIDE.get(r["landscape_id"])
            if level is None:
                for level in GMRT_LEVELS:
                    deg = level / 111320
                    if (e - w) / deg * (n - s) / deg / coslat <= GMRT_PIXEL_BUDGET:
                        break
            slug = re.sub(r"[^a-z0-9]+", "_", r["name"].lower()).strip("_")[:40]
            url = ("https://www.gmrt.org/services/GridServer?"
                   f"minlongitude={w}&maxlongitude={e}&minlatitude={s}&maxlatitude={n}"
                   f"&format=geotiff&layer=topo&mresolution={level * 1.01:.0f}")
            out.append(("LS01", "gmrt_bathymetry", url, f"{r['landscape_id']}_{slug}_{level}m.tif"))
    return out


def fetch(url, dest):
    tmp = dest.with_suffix(dest.suffix + ".part")
    last = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=180) as resp, open(tmp, "wb") as out:
                while chunk := resp.read(1 << 20):
                    out.write(chunk)
            tmp.replace(dest)
            return None
        except Exception as exc:  # noqa: BLE001
            last = f"{type(exc).__name__}: {exc}"
            tmp.unlink(missing_ok=True)
            time.sleep(5 * (attempt + 1))
    return last


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def update_log(entries):
    """Merge new entries into catalog/download_log.csv, keyed by file path."""
    path = ROOT / "catalog" / "download_log.csv"
    fields = ["source_id", "file", "bytes", "sha256", "url", "retrieved"]
    merged = {}
    if path.exists():
        with open(path, encoding="utf-8", newline="") as f:
            merged = {r["file"]: r for r in csv.DictReader(f)}
    for e in entries:
        merged[e["file"]] = e
    rows = [r for r in merged.values() if (ROOT / r["file"]).exists()]
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return rows


def log_entry(sid, dest, url):
    return {"source_id": sid, "file": dest.relative_to(ROOT).as_posix(), "bytes": dest.stat().st_size,
            "sha256": sha256(dest), "url": url, "retrieved": date.today().isoformat()}


def run(jobs):
    """Download each (source_id, slug, url, filename) job that is not already present."""
    log, failures = [], []
    for sid, slug, url, name in jobs:
        name = name or urllib.parse.unquote(url.rsplit("/", 1)[1])
        folder = RAW / f"{sid}_{slug}"
        folder.mkdir(parents=True, exist_ok=True)
        dest = folder / name
        status = "already present"
        if not dest.exists():
            err = fetch(url, dest)
            if err:
                failures.append((sid, name, err))
                print(f"FAILED {sid} {name}: {err}", flush=True)
                continue
            status = "downloaded"
            if "zenodo.org" in url:
                time.sleep(3)
        print(f"{sid} {dest.stat().st_size / 1e6:8.2f} MB  {name}  ({status})", flush=True)
        log.append(log_entry(sid, dest, url))
    rows = update_log(log)
    total = sum(int(r["bytes"]) for r in rows)
    print(f"\n{len(log)} files handled this run; raw/ now holds {len(rows)} logged files, {total / 1e6:.1f} MB; {len(failures)} failed")
    return 1 if failures else 0


def main():
    return run(FILES + gmrt_requests())


if __name__ == "__main__":
    sys.exit(main())
