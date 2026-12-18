"""Climate records: one metadata table, one long table at native resolution,
one long table in shared 100-year bins.

Each record is read from its raw file with no smoothing or gap filling.
Run:  python -I scripts/build/build_climate.py
"""
import re
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (BINS, RAW, WINDOW_OLD, WINDOW_YOUNG, bin100, period_of, region_of, write_table)

NUM = re.compile(r"^\s*-?\d")
PAD = 1500   # keep this many years either side of the window in the native-resolution table


def block(rel, start_re, age_col, val_col, sep=None, occurrence=1, need_cols=None, tab_file=False):
    """Numeric rows that follow the nth line matching start_re."""
    lines = (RAW / rel).read_text(encoding="utf-8", errors="replace").splitlines()
    hits = [i for i, l in enumerate(lines) if re.search(start_re, l.strip())]
    if len(hits) < occurrence:
        raise ValueError(f"{rel}: pattern {start_re!r} found {len(hits)} times")
    out, started = [], False
    for line in lines[hits[occurrence - 1] + 1:]:
        if not line.strip():
            if started and not tab_file:
                break
            continue
        if not NUM.match(line) and sep is None:
            if started:
                break
            continue
        parts = line.split(sep) if sep else line.split()
        if need_cols and len([p for p in parts if p.strip()]) != need_cols:
            started = True
            continue
        try:
            a, v = float(parts[age_col]), float(parts[val_col])
        except (ValueError, IndexError):
            if started and sep is None:
                continue
            started = started or False
            continue
        started = True
        if a == a and v == v:
            out.append((a, v))
    return out


# id, source, file, reader arguments, age multiplier, age offset, name, lat, lon, archive,
# variable, unit, what a higher value means, caveat
R = []


def rec(rid, src, rel, args, mult, add, name, lat, lon, archive, variable, unit, higher, caveat=""):
    R.append(dict(record_id=rid, source_id=src, rel=rel, args=args, mult=mult, add=add, record_name=name,
                  lat=lat, lon=lon, archive=archive, variable=variable, unit=unit, higher_value_means=higher,
                  caveat=caveat))


T = "\t"
rec("ngrip_d18o", "CL01", "CL01_ngrip_d18o/gicc05-60ka-20yr.txt", dict(start_re=r"^Column 4", age_col=0, val_col=2), 1, -50,
    "NGRIP ice core oxygen isotopes", 75.10, -42.32, "ice core", "d18O of ice", "per mil", "warmer air over Greenland",
    "The reference record that defines the Younger Dryas. Original ages are before AD 2000; 50 years subtracted.")
rec("gisp2_temperature", "CL02", "CL02_gisp2_temperature_accumulation/gisp2_temp_accum_alley2000.txt",
    dict(start_re=r"^Age\s+Temperature", age_col=0, val_col=1), 1000, 0,
    "GISP2 ice core temperature", 72.58, -38.46, "ice core", "air temperature at the summit", "deg C", "warmer air over Greenland",
    "One site on top of an ice sheet, not a global temperature.")
rec("greenland_dust", "CL04", "CL04_greenland_calcium_dust/gicc05-calcium-20yr.txt", dict(start_re=r"^\s*11 : GISP2", age_col=0, val_col=4), 1, -50,
    "NGRIP ice core calcium (dust)", 75.10, -42.32, "ice core", "calcium concentration", "ppb", "dustier, windier, drier source regions in Asia",
    "Record starts at 11,570 cal BP, so it shows the Younger Dryas and earlier but not the Holocene.")
rec("co2", "CL05", "CL05_wais_co2/wais2014co2.txt", dict(start_re=r"^depth_m\tage_calBP", age_col=1, val_col=2, sep=T), 1, 0,
    "Atmospheric carbon dioxide (WAIS Divide)", -79.47, -112.09, "ice core", "CO2 in trapped air", "ppm", "more CO2 in the global atmosphere", "Global signal measured in Antarctic ice.")
rec("methane", "CL06", "CL06_wais_ch4/wais2015ch4.txt", dict(start_re=r"^Depth_m\tAge_calyrBP", age_col=1, val_col=3, sep=T), 1, 0,
    "Atmospheric methane (WAIS Divide)", -79.47, -112.09, "ice core", "CH4 in trapped air", "ppb", "more methane, mostly from wetter and warmer tropical and northern wetlands", "Global signal measured in Antarctic ice.")
rec("antarctica_epica_temperature", "CL07", "CL07_epica_domec_temperature/edc3deuttemp2007.txt", dict(start_re=r"^Bag\s+ztop", age_col=2, val_col=4, need_cols=5), 1, 0,
    "EPICA Dome C temperature", -75.10, 123.35, "ice core", "temperature difference from the last 1,000 years", "deg C", "warmer air over East Antarctica",
    "Antarctica warmed while Greenland was cold: the bipolar seesaw.")
rec("antarctica_wais_temperature", "CL08", "CL08_wais_temperature/buizert2021wdc06a-temp.txt", dict(start_re=r"^age_yrBP1950", age_col=0, val_col=1, sep=T), 1, 0,
    "WAIS Divide temperature", -79.47, -112.09, "ice core", "surface temperature", "deg C", "warmer air over West Antarctica", "")
rec("cariaco_greyscale", "CL09", "CL09_cariaco_greyscale/cariaco2000_pc56_greyscale.txt", dict(start_re=r"^Cariaco grey age", age_col=0, val_col=1, sep=T), 1, 0,
    "Cariaco Basin sediment colour", 10.70, -65.17, "ocean sediment", "grey scale (0-255)", "grey level", "lighter sediment: WEAKER trade winds and upwelling. Darker (lower) values are the pattern seen when the North Atlantic is cold",
    "Near-annual resolution. Ends about 15,000 cal BP.")
rec("cariaco_titanium", "CL10", "CL10_cariaco_titanium/cariaco_ti.txt", dict(start_re=r"^Age\tTi", age_col=0, val_col=1, sep=T), 1, 0,
    "Cariaco Basin titanium", 10.70, -65.17, "ocean sediment", "titanium content", "percent", "more river runoff: wetter northern South America",
    "Ends about 14,300 cal BP.")
rec("cariaco_sst", "CL49", "CL49_cariaco_sea_surface_temperature/cariaco_2003.txt", dict(start_re=r"^Depth cm\s+Age yr", age_col=1, val_col=3, need_cols=4), 1, 0,
    "Cariaco Basin sea-surface temperature", 10.70, -64.94, "ocean sediment", "sea-surface temperature from Mg/Ca", "deg C", "warmer tropical Atlantic surface water", "Stated error about 0.7 deg C.")
rec("bermuda_overturning", "CL15", "CL15_bermuda_rise_overturning/mcmanus2004.txt", dict(start_re=r"^Age\s+Pa/Th238", age_col=0, val_col=1), 1000, 0,
    "Bermuda Rise Pa/Th (Atlantic overturning)", 33.70, -57.58, "ocean sediment", "231Pa/230Th ratio", "ratio", "WEAKER Atlantic overturning circulation (less heat carried north)",
    "Higher is weaker: the direction is the opposite of what students may expect.")
rec("hulu_cave_d18o", "CL11", "CL11_hulu_cave/hulu_2001.txt", dict(start_re=r"^Depth\(mm\)\s+Age\(yr\.?BP\)", age_col=1, val_col=2, occurrence=5), 1, 0,
    "Hulu Cave stalagmite H82", 32.50, 119.17, "cave", "d18O of calcite", "per mil", "WEAKER East Asian summer monsoon (drier summers in China)",
    "Less negative means weaker monsoon. One of five stalagmites in the file.")
rec("dongge_cave_d18o", "CL12", "CL12_dongge_cave/dongge2005b.txt", dict(start_re=r"^Years\s+delta 18O", age_col=0, val_col=1), 1, 0,
    "Dongge Cave stalagmite D4", 25.28, 108.08, "cave", "d18O of calcite", "per mil", "WEAKER Asian summer monsoon", "Less negative means weaker monsoon.")
rec("soreq_cave_d18o", "CL13", "CL13_soreq_cave/soreq_peqiin_2003.txt", dict(start_re=r"^Age \(ky\)\s+d18O", age_col=0, val_col=1, occurrence=2), 1000, 0,
    "Soreq Cave stalagmites", 31.76, 35.02, "cave", "d18O of calcite", "per mil", "less rainfall and/or cooler conditions in the southern Levant",
    "The signal mixes rainfall amount, temperature and changes in Mediterranean sea water. Dating points are sparse near the Younger Dryas.")
rec("jeita_cave_d18o", "CL14", "CL14_jeita_cave/jeita2015iso.txt", dict(start_re=r"^sampleID\tdepth_mm", age_col=2, val_col=3, sep=T), 1, 0,
    "Jeita Cave stalagmites", 33.95, 35.65, "cave", "d18O of calcite", "per mil", "drier conditions in the northern Levant", "Several stalagmites combined in the file.")
rec("sofular_cave_d13c", "CL39", "CL39_sofular_cave/sofular2009-noaa.txt", dict(start_re=r"^depth_mm\tage_calBP", age_col=1, val_col=2, sep=T), 1, 0,
    "Sofular Cave stalagmites", 41.42, 31.93, "cave", "d13C of calcite", "per mil", "sparser vegetation and less soil activity above the cave: colder and drier",
    "Carbon isotopes are used because they follow Greenland closely at this site.")
rec("meerfelder_varve_thickness", "CL22", "CL22_meerfelder_maar/meerfelder-maar2008.txt", dict(start_re=r"^VarveAge\s+VarveThickness", age_col=0, val_col=1), 1, 0,
    "Meerfelder Maar annual layers", 50.10, 6.76, "lake sediment", "thickness of each yearly layer", "mm", "more wind-driven mixing and erosion: stormier winters in western Germany",
    "Counted year by year, so it pins the onset of the Younger Dryas to within a few years. Covers about 13,000 to 11,000 cal BP only.")
rec("nordic_seas_sst", "CL23", "CL23_lake_kraakenes/kraakenes2009.txt", dict(start_re=r"^Age\tSST", age_col=0, val_col=1, sep=T), 1000, 0,
    "Nordic Seas sea-surface temperature", 62.4, -1.0, "ocean sediment", "sea-surface temperature", "deg C", "warmer Atlantic water reaching Norway",
    "Coordinates approximate (core off western Norway).")
rec("orca_basin_meltwater", "CL40", "CL40_orca_basin_meltwater/williams2012.txt", dict(start_re=r"^Depth-cm\s+Age-ka", age_col=1, val_col=5, need_cols=7), 1000, 0,
    "Orca Basin sea-water isotopes", 26.95, -91.35, "ocean sediment", "d18O of sea water, ice-volume corrected", "per mil", "LESS ice-sheet meltwater reaching the Gulf of Mexico (saltier surface water)",
    "Lower values mean more meltwater from the Mississippi. Ends about 10,700 cal BP.")
rec("northwest_africa_sst", "CL43", "CL43_northwest_africa_sst_odp658/demenocal2000-noaa.txt", dict(start_re=r"^age_calBP\tdepth_cm", age_col=0, val_col=2, sep=T), 1, 0,
    "ODP 658C sea-surface temperature", 20.75, -18.58, "ocean sediment", "warm-season sea-surface temperature", "deg C", "warmer water off Mauritania", "")
rec("tanganyika_temperature", "CL44", "CL44_lake_tanganyika/tanganyika2008-khcomptex-noaa.txt", dict(start_re=r"^age_calBP\tTEX86", age_col=0, val_col=2, sep=T), 1, 0,
    "Lake Tanganyika temperature", -6.70, 29.83, "lake sediment", "lake-surface temperature from TEX86", "deg C", "warmer lake water in tropical East Africa", "")
rec("tanganyika_rainfall", "CL44", "CL44_lake_tanganyika/tanganyika2008-khcompiso-noaa.txt", dict(start_re=r"^age_calBP\tdD_c28", age_col=0, val_col=1, sep=T), 1, 0,
    "Lake Tanganyika leaf-wax hydrogen isotopes", -6.70, 29.83, "lake sediment", "dD of leaf waxes", "per mil", "DRIER conditions in tropical East Africa", "Less negative means drier.")
rec("challa_rainfall", "CL53", "CL53_lake_challa/challa2011.txt", dict(start_re=r"^Depth\s+YearBP", age_col=1, val_col=3), 1, 0,
    "Lake Challa leaf-wax hydrogen isotopes", -3.32, 37.70, "lake sediment", "dD of leaf waxes, ice-volume corrected", "per mil", "DRIER conditions in equatorial East Africa", "Less negative means drier.")
rec("gulf_of_guinea_runoff", "CL48", "CL48_gulf_of_guinea_monsoon/weldeab2007-noaa.txt", dict(start_re=r"^depth_cm\tage_calkaBP", age_col=1, val_col=3, sep=T), 1000, 0,
    "Gulf of Guinea Ba/Ca (river runoff)", 2.50, 9.38, "ocean sediment", "Ba/Ca in plankton shells", "umol/mol", "more river water: stronger West African monsoon", "")
rec("chile_margin_sst", "CL46", "CL46_chile_margin_sst/kaiser2005.txt", dict(start_re=r"^Depth\s+Age\s+SST", age_col=1, val_col=2), 1000, 0,
    "Chile margin sea-surface temperature (ODP 1233)", -41.00, -74.45, "ocean sediment", "sea-surface temperature from alkenones", "deg C", "warmer water off southern Chile",
    "Southern Hemisphere: compare its timing with Antarctica, not Greenland.")
rec("gulf_of_alaska_d18o", "CL47", "CL47_gulf_of_alaska/praetorius2014-composite-gbull.txt", dict(start_re=r"^Core\tage_tuned", age_col=1, val_col=2, sep=T), 1000, 0,
    "Gulf of Alaska plankton isotopes", 59.56, -144.15, "ocean sediment", "d18O of G. bulloides shells", "per mil", "COLDER and/or saltier surface water",
    "Lower values mean warmer or fresher water. The age scale was tuned to Greenland, so matching timing is partly built in.")
rec("sajama_d18o", "CL51", "CL51_sajama_ice_core/sc1-100a.txt", dict(start_re=r"^kyr BP'50\s+d18O", age_col=0, val_col=1), 1000, 0,
    "Sajama ice cap oxygen isotopes", -18.10, -68.88, "ice core", "d18O of ice, 100-year averages", "per mil", "warmer and/or drier conditions on the Bolivian Altiplano",
    "The age scale below the Holocene was matched to Greenland.")
rec("huascaran_d18o", "CL52", "CL52_huascaran_ice_core/hs2-100a.txt", dict(start_re=r"^Yrs\. BP\s+O-18", age_col=0, val_col=1), 1, 0,
    "Huascaran ice cap oxygen isotopes", -9.11, -77.61, "ice core", "d18O of ice, 100-year averages", "per mil", "warmer conditions in the Peruvian Andes", "Age scale is approximate below the Holocene.")
rec("eski_acigol_d18o", "CL55", "CL55_near_east_lake_isotopes/eski-acigol2008d18o.txt", dict(start_re=r"^depth_m\tage_calBP", age_col=1, val_col=2, sep=T), 1, 0,
    "Eski Acigol crater lake isotopes", 38.55, 34.54, "lake sediment", "d18O of lake carbonate", "per mil", "more evaporation relative to rainfall: drier central Anatolia", "")
rec("lake_van_d18o", "CL55", "CL55_near_east_lake_isotopes/van2008d18o.txt", dict(start_re=r"^age_orig\tage_adj", age_col=1, val_col=2, sep=T), 1, 0,
    "Lake Van isotopes", 38.60, 42.90, "lake sediment", "d18O of lake carbonate", "per mil", "more evaporation relative to rainfall: drier eastern Anatolia", "Uses the adjusted age scale in the file.")
rec("zeribar_d18o", "CL55", "CL55_near_east_lake_isotopes/zeribar2008d18o.txt", dict(start_re=r"^depth_m\tage_calBP", age_col=1, val_col=2, sep=T), 1, 0,
    "Lake Zeribar isotopes", 35.53, 46.12, "lake sediment", "d18O of lake carbonate", "per mil", "drier conditions or a shift in rainfall season in the Zagros", "Only a few points per thousand years.")
# The Dead Sea level curve (CL61) is left out: it has no points between 16,000 and 10,500 cal BP.
rec("suigetsu_temperature", "CL63", "CL63_lake_suigetsu/suigetsu_climate_reconstruction_PANGAEA_874227.tab", dict(start_re=r"^Age \[ka BP\]\tMAT", age_col=0, val_col=1, sep=T, tab_file=True), 1000, 0,
    "Lake Suigetsu pollen-based temperature", 35.58, 135.88, "lake sediment", "mean annual temperature from pollen", "deg C", "warmer conditions in central Japan",
    "Covers 13,000 to 11,400 cal BP only. A statistical reconstruction, not a direct measurement.")
rec("volcanic_sulfate", "CL25", "CL25_gisp2_volcanic_sulfate/volcano.txt", dict(start_re=r"^age \(yr\)\ttotal sulfate", age_col=0, val_col=2, sep=T), 1, 0,
    "GISP2 volcanic sulfate", 72.58, -38.46, "ice core", "sulfate from volcanic eruptions", "ppb", "larger or nearer volcanic eruptions",
    "Mostly zero with spikes. The 100-year bin mean hides single eruptions: use the native-resolution table.")


def extra_reconstructions():
    """Global temperature reconstructions that need extra readers (h5py, xlrd)."""
    out = {}
    try:
        import h5py
        import numpy as np
        with h5py.File(RAW / "CL17_lgmr_global_mean_temperature/LGMR_GMST_ens.nc", "r") as h:
            age, g = h["age"][:], h["gmst"][:]
        out["global_temperature_lgmr"] = (list(zip(age.tolist(), np.median(g, axis=0).tolist())), dict(
            source_id="CL17", record_name="Global mean surface temperature (LGMR)", lat="", lon="", archive="reconstruction",
            variable="global mean surface temperature, median of 500 estimates", unit="deg C", higher_value_means="a warmer planet on average",
            caveat="A model blended with ocean proxy data, in 200-year steps. The Younger Dryas barely shows: it was a regional event, not a global one."))
    except ImportError:
        print("  h5py not installed: skipping LGMR global temperature")
    try:
        import xlrd
        sh = xlrd.open_workbook(RAW / "CL16_shakun_temperature_stack/41586_2012_BFnature10915_MOESM60_ESM.xls").sheet_by_name("TEMPERATURE STACKS")
        for col, rid, nm in ((1, "global_temperature_shakun", "Global"), (4, "northern_hemisphere_temperature_shakun", "Northern Hemisphere"),
                             (7, "southern_hemisphere_temperature_shakun", "Southern Hemisphere")):
            pts = [(sh.cell_value(r, 0) * 1000, sh.cell_value(r, col)) for r in range(1, sh.nrows)
                   if isinstance(sh.cell_value(r, 0), float) and isinstance(sh.cell_value(r, col), float)]
            out[rid] = (pts, dict(source_id="CL16", record_name=f"{nm} temperature stack (Shakun 2012)", lat="", lon="", archive="reconstruction",
                                  variable="temperature difference from the early Holocene, average of 80 proxy records", unit="deg C",
                                  higher_value_means="warmer", caveat="An average of 80 records weighted by area, in 100-year steps."))
    except ImportError:
        print("  xlrd not installed: skipping Shakun temperature stacks")
    return out


def main():
    meta_rows, native_rows, bin_rows = [], [], []
    series = {}
    for r in R:
        pts = [(a * r["mult"] + r["add"], v) for a, v in block(r["rel"], **r["args"])]
        series[r["record_id"]] = (pts, r)
    for rid, (pts, m) in extra_reconstructions().items():
        series[rid] = (pts, dict(record_id=rid, **m))

    for rid, (pts, m) in series.items():
        pts = sorted(p for p in pts if WINDOW_YOUNG - PAD <= p[0] <= WINDOW_OLD + PAD)
        inwin = [p for p in pts if WINDOW_YOUNG <= p[0] < WINDOW_OLD]
        bins = {}
        for a, v in inwin:
            bins.setdefault(bin100(a), []).append(v)
        means = {b: statistics.fmean(v) for b, v in bins.items()}
        mu = statistics.fmean(means.values()) if means else float("nan")
        sd = statistics.pstdev(means.values()) if len(means) > 1 else float("nan")

        def pmean(pid):
            v = [x for b, x in means.items() if period_of(b) == pid]
            return statistics.fmean(v) if v else None
        ba, yd, eh = pmean("bolling_allerod"), pmean("younger_dryas"), pmean("early_holocene")
        span = (inwin[-1][0] - inwin[0][0]) if len(inwin) > 1 else 0
        meta_rows.append(dict(
            record_id=rid, record_name=m["record_name"], archive=m["archive"], lat=m["lat"], lon=m["lon"],
            region_id=region_of(m["lat"], m["lon"]) if m["lat"] != "" else "", variable=m["variable"], unit=m["unit"],
            higher_value_means=m["higher_value_means"], n_points_in_window=len(inwin),
            oldest_age_in_window=max((p[0] for p in inwin), default=None), youngest_age_in_window=min((p[0] for p in inwin), default=None),
            typical_spacing_years=(span / (len(inwin) - 1)) if len(inwin) > 1 else None, bins_with_data=len(means),
            mean_bolling_allerod=ba, mean_younger_dryas=yd, mean_early_holocene=eh,
            change_into_younger_dryas=(yd - ba) if ba is not None and yd is not None else None,
            source_id=m["source_id"], caveat=m["caveat"]))
        for a, v in pts:
            native_rows.append(dict(record_id=rid, age_calBP=a, value=v, period=period_of(a)))
        for b in BINS:
            if b in means:
                bin_rows.append(dict(record_id=rid, bin_calBP=b, period=period_of(b), value=means[b], n_points=len(bins[b]),
                                     z_score=(means[b] - mu) / sd if sd and sd == sd else None))

    src = sorted({m["source_id"] for m in meta_rows})
    write_table("climate/climate_records.csv", [
        ("record_id", "Short name used to join the three climate tables", ""),
        ("record_name", "Full name of the record", ""),
        ("archive", "What the record was measured in: ice core, cave, lake sediment, lake level, ocean sediment, or reconstruction", ""),
        ("lat", "Latitude of the site (blank for global reconstructions)", "decimal degrees", 2),
        ("lon", "Longitude of the site", "decimal degrees", 2),
        ("region_id", "Region the site falls in, if any (see regions.csv)", ""),
        ("variable", "What was measured", ""),
        ("unit", "Unit of the value column", ""),
        ("higher_value_means", "Plain-language reading of a HIGHER value. Capitals mark records where higher means colder, drier or weaker", ""),
        ("n_points_in_window", "Measurements between 16,000 and 8,000 cal BP", "count"),
        ("oldest_age_in_window", "Oldest measurement inside the window", "cal BP", 0),
        ("youngest_age_in_window", "Youngest measurement inside the window", "cal BP", 0),
        ("typical_spacing_years", "Average gap between measurements inside the window", "years", 0),
        ("bins_with_data", "How many of the eighty 100-year bins contain at least one measurement", "count"),
        ("mean_bolling_allerod", "Mean of the binned values, 14,650-12,850 cal BP", "record unit", 3),
        ("mean_younger_dryas", "Mean of the binned values, 12,850-11,650 cal BP", "record unit", 3),
        ("mean_early_holocene", "Mean of the binned values, 11,650-8,000 cal BP", "record unit", 3),
        ("change_into_younger_dryas", "mean_younger_dryas minus mean_bolling_allerod", "record unit", 3),
        ("source_id", "Row in catalog/sources.csv with the citation and licence", ""),
        ("caveat", "What to keep in mind when using this record", ""),
    ], meta_rows, "Climate records: what each one is",
        "One row per climate record. Start here to choose records and to learn which way each one reads.", src)
    write_table("climate/climate_series.csv", [
        ("record_id", "Record (see climate_records.csv)", ""),
        ("age_calBP", "Age of the measurement", "cal BP", 1),
        ("value", "Measured value in the record's own unit", "see climate_records.csv", 4),
        ("period", "Named period the age falls in", ""),
    ], native_rows, "Climate records at their original resolution",
        "Every measurement between 17,500 and 6,500 cal BP, unsmoothed. Use this to study how abrupt the changes were.", src,
        "Records differ hugely in spacing, from yearly to one point per thousand years.")
    write_table("climate/climate_100yr.csv", [
        ("record_id", "Record (see climate_records.csv)", ""),
        ("bin_calBP", "Midpoint of the 100-year bin", "cal BP"),
        ("period", "Named period the bin falls in", ""),
        ("value", "Mean of the measurements in the bin", "see climate_records.csv", 4),
        ("n_points", "Measurements averaged", "count"),
        ("z_score", "Value minus the record's mean over 16,000-8,000, divided by its standard deviation: lets records in different units share an axis", "standard deviations", 3),
    ], bin_rows, "Climate records in shared 100-year bins",
        "The same records averaged into the bins every other table uses. Bins with no measurement are absent, not filled in.", src,
        "A z-score keeps each record's own direction: check higher_value_means before comparing.")

    print(f"\n  {'record':38} {'n':>5} {'BA':>9} {'YD':>9} {'EH':>9}")
    for m in meta_rows:
        f = lambda x: f"{x:9.2f}" if x is not None else "        -"
        print(f"  {m['record_id']:38} {m['n_points_in_window']:5d} {f(m['mean_bolling_allerod'])} {f(m['mean_younger_dryas'])} {f(m['mean_early_holocene'])}")


if __name__ == "__main__":
    main()
