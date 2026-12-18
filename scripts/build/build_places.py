"""Climate at the places people lived: model maps sampled at sites, regional
temperature through time, and pollen-based temperature by region.

Run after build_people.py:  python -I scripts/build/build_places.py   (needs numpy, Pillow; h5py for one table)
"""
import csv
import io
import math
import statistics
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import OUT, RAW, REGIONS, ROOT, WINDOW_OLD, WINDOW_YOUNG, num, period_of, read_csv, region_of, write_table  # noqa: E402
from rasters import PERIOD_FILES, VARIABLES, all_layers  # noqa: E402

VAR_COLS = [(v, f"{d} in that period, from the PaleoClim model maps", u, 1) for v, (_, _, d, u) in VARIABLES.items()]


def site_climate():
    layers = all_layers()
    key = read_csv(ROOT / "curated" / "sites.csv")
    rows = []
    for s in key:
        lat, lon = num(s["lat"]), num(s["lon"])
        for p in PERIOD_FILES:
            r = dict(site_id=s["site_id"], site_name=s["site_name"], region_id=region_of(lat, lon), lat=lat, lon=lon,
                     yd_relation=s["yd_relation"], map_period=p, map_years=PERIOD_FILES[p][2])
            for v in VARIABLES:
                r[v] = layers[(p, v)].at(lat, lon)
            rows.append(r)
    write_table("places/key_sites_climate.csv", [
        ("site_id", "Site (see curated/sites.csv for dates, culture and evidence)", ""), ("site_name", "Site name", ""),
        ("region_id", "Region (see regions.csv)", ""), ("lat", "Latitude", "decimal degrees", 2), ("lon", "Longitude", "decimal degrees", 2),
        ("yd_relation", "Whether the site's occupation falls before, during or after the Younger Dryas (from curated/sites.csv)", ""),
        ("map_period", "Which climate map the row is read from: late_glacial, bolling_allerod, younger_dryas, early_holocene or present", ""),
        ("map_years", "Years the map averages over", ""), *VAR_COLS,
    ], rows, "Modelled climate at 69 key sites in five periods",
        "Five rows per site, one per climate map. Compare a site's Younger Dryas row with its Bolling-Allerod row to see what the model says changed there.",
        ["CL57"], "Model output on an 18 km grid, not a measurement at the site. Blank where the site falls in the sea on the model's coastline. "
        "The maps average over a whole period, so they cannot show how fast the change came.")

    sites = read_csv(OUT / "people" / "dated_sites.csv")
    rows = []
    for s in sites:
        lat, lon = num(s["lat"]), num(s["lon"])
        if lat is None:
            continue
        r = dict(site_id=s["site_id"], region_id=s["region_id"], periods_present=s["periods_present"])
        vals = {}
        for p, tag in (("bolling_allerod", "BA"), ("younger_dryas", "YD"), ("early_holocene", "EH")):
            for v, short in (("temp_annual_C", "temp"), ("temp_coldest_quarter_C", "wintertemp"), ("precip_annual_mm", "precip")):
                vals[(tag, short)] = r[f"{short}_{tag}"] = layers[(p, v)].at(lat, lon)
        if vals[("BA", "temp")] is None or vals[("YD", "temp")] is None:
            continue
        r["temp_change_into_YD"] = vals[("YD", "temp")] - vals[("BA", "temp")]
        r["wintertemp_change_into_YD"] = (vals[("YD", "wintertemp")] - vals[("BA", "wintertemp")]) if vals[("BA", "wintertemp")] is not None else None
        r["precip_change_into_YD_pct"] = 100 * (vals[("YD", "precip")] - vals[("BA", "precip")]) / vals[("BA", "precip")] if vals[("BA", "precip")] else None
        rows.append(r)
    cols = [("site_id", "Site (join to dated_sites.csv for name, position and dates)", ""), ("region_id", "Region", ""),
            ("periods_present", "Which periods have dates at the site (copied from dated_sites.csv)", "")]
    for tag, nm in (("BA", "Bolling-Allerod"), ("YD", "Younger Dryas"), ("EH", "early Holocene")):
        cols += [(f"temp_{tag}", f"Modelled mean annual temperature, {nm}", "deg C", 1),
                 (f"wintertemp_{tag}", f"Modelled mean temperature of the coldest three months, {nm}", "deg C", 1),
                 (f"precip_{tag}", f"Modelled yearly precipitation, {nm}", "mm", 0)]
    cols += [("temp_change_into_YD", "temp_YD minus temp_BA", "deg C", 2), ("wintertemp_change_into_YD", "wintertemp_YD minus wintertemp_BA", "deg C", 2),
             ("precip_change_into_YD_pct", "Change in yearly precipitation from BA to YD", "percent", 1)]
    write_table("places/dated_sites_climate.csv", cols, rows, "Modelled climate change at every dated site",
                "One row per dated site with the model's climate before, during and after the Younger Dryas. "
                "Join to dated_sites.csv to test whether sites facing bigger changes were more often abandoned.", ["CL57"],
                "Model output. Sites that share an 18 km grid cell get identical values.")
    regional_model_climate(layers)
    return layers


def regional_model_climate(layers):
    """Average each climate map over the land inside each region box."""
    import numpy as np
    rows = []
    for rid, name, x0, y0, x1, y1, _ in REGIONS:
        for p in PERIOD_FILES:
            r = dict(region_id=rid, map_period=p, map_years=PERIOD_FILES[p][2])
            for v in VARIABLES:
                L = layers[(p, v)]
                r0, r1 = int((L.north - y1) / L.res), int((L.north - y0) / L.res)
                c0, c1 = int((x0 - L.west) / L.res), int((x1 - L.west) / L.res)
                a = L.a[max(r0, 0):r1, c0:c1] / L.div
                lat = L.north - (np.arange(max(r0, 0), r1) + 0.5) * L.res
                w = np.cos(np.radians(lat))[:, None] * ~np.isnan(a)
                r[v] = float(np.nansum(a * w) / w.sum()) if w.sum() else None
                r["n_land_cells"] = int((~np.isnan(a)).sum())
            rows.append(r)
    write_table("places/regional_model_climate.csv", [
        ("region_id", "Region (see regions.csv)", ""),
        ("map_period", "late_glacial (Heinrich Stadial 1), bolling_allerod, younger_dryas, early_holocene or present", ""),
        ("map_years", "Years the map averages over", ""), *[(v, f"{d}, averaged over the land in the region's box", u, 1) for v, (_, _, d, u) in VARIABLES.items()],
        ("n_land_cells", "Land grid cells averaged (18 km cells); changes between periods because coastlines and ice sheets moved", "count"),
    ], rows, "Regional climate in five periods from the model maps",
        "A second opinion on regional climate: the PaleoClim maps (a climate model run downscaled to 18 km) averaged over each region.", ["CL57"],
        "Model output. Ice-covered ground counts as land, so regions that held ice sheets look very cold early on. The period averages hide change inside each period.")
    for rid in ("LEV_S", "EUR_N", "NAM_E"):
        print("  ", rid, [(r["map_period"][:5], round(r["temp_annual_C"], 1), round(r["precip_annual_mm"])) for r in rows if r["region_id"] == rid])


def regional_temperature():
    try:
        import h5py
        import numpy as np
    except ImportError:
        print("  h5py not installed: skipping regional_temperature_200yr.csv")
        return
    with h5py.File(RAW / "CL18_lgmr_gridded_air_temperature/LGMR_SAT_climo.nc", "r") as h:
        lat, lon, age = h["lat"][:], h["lon"][:], h["age"][:]
        sat, sd = h["sat"][:], h["sat_std"][:]
    lon180 = np.where(lon > 180, lon - 360, lon)
    rows = []
    keep = (age >= WINDOW_YOUNG) & (age <= WINDOW_OLD)
    for rid, name, x0, y0, x1, y1, _ in REGIONS:
        la, lo = (lat >= y0) & (lat < y1), (lon180 >= x0) & (lon180 < x1)
        w = np.cos(np.radians(lat[la]))[:, None] * np.ones(lo.sum())[None, :]
        t = (sat[:, la][:, :, lo] * w).sum(axis=(1, 2)) / w.sum()
        u = (sd[:, la][:, :, lo] * w).sum(axis=(1, 2)) / w.sum()
        ba = t[(age < 14650) & (age > 12850)].mean()
        for a, tv, uv in zip(age[keep], t[keep], u[keep]):
            rows.append(dict(region_id=rid, age_calBP=float(a), period=period_of(float(a)), temp_C=float(tv), temp_uncertainty_C=float(uv),
                             temp_vs_bolling_allerod_C=float(tv - ba), n_grid_cells=int(la.sum() * lo.sum())))
    rows.sort(key=lambda r: (r["region_id"], -r["age_calBP"]))
    write_table("places/regional_temperature_200yr.csv", [
        ("region_id", "Region (see regions.csv)", ""), ("age_calBP", "Midpoint of a 200-year step", "cal BP", 0), ("period", "Named period", ""),
        ("temp_C", "Mean annual air temperature averaged over the region's box", "deg C", 2),
        ("temp_uncertainty_C", "Spread (one standard deviation) across the 500 versions of the reconstruction", "deg C", 2),
        ("temp_vs_bolling_allerod_C", "temp_C minus the region's own Bolling-Allerod average: negative means colder than the warm interval before the Younger Dryas", "deg C", 2),
        ("n_grid_cells", "Grid cells averaged (each about 2.5 by 1.9 degrees)", "count"),
    ], rows, "Regional temperature through time",
        "A temperature history for every region from one consistent source, so regions can be compared. From a reconstruction that blends a climate model with ocean proxy data.",
        ["CL18"], "200-year steps blur a change that took decades. Built mostly from ocean records, so inland regions lean heavily on the model. "
        "Small regions cover only a few grid cells.")
    return rows


def pollen_temperature():
    z = zipfile.ZipFile(RAW / "CL58_pollen_climate_reconstructions/LegacyClimate_csv_files.zip")
    samples = defaultdict(list)       # site -> [(age, tjuly, tann, precip)]
    where = {}
    for part in ("asia", "europe", "north_america_east", "north_america_west"):
        rd = csv.reader(io.TextIOWrapper(z.open(f"climate_reconstruction_{part}.csv"), encoding="utf-8", errors="replace"))
        next(rd)
        for x in rd:
            age, tj, ta, pr = num(x[10]), num(x[14]), num(x[19]), num(x[24])
            lat, lon = num(x[6]), num(x[5])
            if None in (age, tj, lat, lon) or not (WINDOW_YOUNG / 1000 <= age < WINDOW_OLD / 1000):
                continue
            samples[x[3]].append((age * 1000, tj, ta, pr))
            where[x[3]] = (lat, lon)
    bins = defaultdict(lambda: defaultdict(list))
    for site, ss in samples.items():
        rid = region_of(*where[site])
        if not rid or len(ss) < 5:
            continue
        m = [statistics.fmean(v[i] for v in ss if v[i] is not None) for i in (1, 2, 3)]
        for age, tj, ta, pr in ss:
            b = int(math.floor(age / 500) * 500 + 250)
            bins[(rid, b)]["tj"].append(tj - m[0])
            bins[(rid, b)]["ta"].append((ta - m[1]) if ta is not None else None)
            bins[(rid, b)]["pr"].append(100 * (pr - m[2]) / m[2] if pr is not None and m[2] else None)
            bins[(rid, b)]["sites"].append(site)
    rows = []
    mean = lambda v: statistics.fmean([x for x in v if x is not None]) if any(x is not None for x in v) else None
    for (rid, b), d in sorted(bins.items(), key=lambda kv: (kv[0][0], -kv[0][1])):
        rows.append(dict(region_id=rid, bin500_calBP=b, period=period_of(b), july_temp_anomaly_C=mean(d["tj"]), annual_temp_anomaly_C=mean(d["ta"]),
                         precip_anomaly_pct=mean(d["pr"]), n_samples=len(d["tj"]), n_sites=len(set(d["sites"]))))
    write_table("places/pollen_climate_500yr.csv", [
        ("region_id", "Region (see regions.csv)", ""), ("bin500_calBP", "Midpoint of a 500-year bin", "cal BP"), ("period", "Named period of the midpoint", ""),
        ("july_temp_anomaly_C", "July temperature reconstructed from fossil pollen, as a difference from each site's own 16,000-8,000 average, then averaged over sites", "deg C", 2),
        ("annual_temp_anomaly_C", "The same for mean annual temperature", "deg C", 2),
        ("precip_anomaly_pct", "The same for yearly precipitation, as a percentage of each site's average", "percent", 1),
        ("n_samples", "Pollen samples averaged", "count"), ("n_sites", "Lake and bog sites contributing", "count"),
    ], rows, "Climate reconstructed from fossil pollen, by region",
        "Evidence from the ground to set beside the model: what the plants growing near each lake imply about temperature and rainfall.", ["CL58"],
        "Pollen records are dated loosely (often a few radiocarbon dates per core) and vegetation lags climate, so abrupt events are smeared. "
        "Northern Hemisphere only. Regions with few sites are unreliable: check n_sites.")
    print("  pollen sites per region:", {rid: len({s for (r, b), d in bins.items() if r == rid for s in d["sites"]}) for rid in sorted({k[0] for k in bins})})


if __name__ == "__main__":
    site_climate()
    reg = regional_temperature()
    if reg:
        for rid in ("LEV_S", "EUR_N", "NAM_E", "SAM"):
            print("  ", rid, [(int(r["age_calBP"]), round(r["temp_vs_bolling_allerod_C"], 2)) for r in reg if r["region_id"] == rid and int(r["age_calBP"]) in (14100, 13100, 12500, 12100, 11500, 10100)])
    pollen_temperature()
