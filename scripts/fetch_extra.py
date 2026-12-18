"""Second collection round: regional climate records, base maps and other additions.

Same conventions as fetch_core.py (one folder per source under raw/, shared log).
Run:  python -I scripts/fetch_extra.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_core import NOAA, run  # noqa: E402

AUTH = f"{NOAA}/contributions_by_author"
LAKES = f"{NOAA}/paleolimnology"
NE = "https://naciscdn.org/naturalearth"
PCLIM = "http://sdmtoolbox.org/paleoclim.org/data"
PANG = "https://doi.pangaea.de/10.1594/PANGAEA"
PMC = "https://pmc-oa-opendata.s3.amazonaws.com"
DVN = "https://dataverse.harvard.edu/api/access/datafile"
PLOS = "https://journals.plos.org"
NEOTOMA = "https://api.neotomadb.org/v2.0/data/downloads"
SPR = "https://static-content.springer.com/esm/art%3A10.1038%2F"


def zen(record, name):
    return f"https://zenodo.org/api/records/{record}/files/{name}/content"

FILES = [
    # --- climate where people lived, and tests of the meltwater explanation ---
    ("CL39", "sofular_cave", f"{NOAA}/speleothem/asia/turkey/sofular2009-noaa.txt", None),
    ("CL40", "orca_basin_meltwater", f"{AUTH}/williams2012/williams2012.txt", None),
    ("CL41", "st_lawrence_outlet", f"{AUTH}/carlson2007/carlson2007.txt", None),
    ("CL42", "mackenzie_beaufort_outlet", f"{AUTH}/keigwin2018-ng/keigwin2018-jpc15_27.txt", None),
    ("CL42", "mackenzie_beaufort_outlet", f"{AUTH}/keigwin2018-ng/keigwin2018-jpc2.txt", None),
    ("CL42", "mackenzie_beaufort_outlet", f"{AUTH}/keigwin2018-ng/keigwin2018-jpc6.txt", None),
    ("CL42", "mackenzie_beaufort_outlet", f"{AUTH}/keigwin2018-ng/keigwin2018-jpc9.txt", None),
    ("CL43", "northwest_africa_sst_odp658", f"{AUTH}/demenocal2000/demenocal2000-noaa.txt", None),
    ("CL43", "northwest_africa_sst_odp658", f"{AUTH}/demenocal2000/658_sst.txt", None),
    ("CL43", "northwest_africa_sst_odp658", f"{AUTH}/demenocal2000/readme_demenocal2000.txt", None),
    ("CL44", "lake_tanganyika", f"{LAKES}/eastafrica/tanganyika2008-khcompiso-noaa.txt", None),
    ("CL44", "lake_tanganyika", f"{LAKES}/eastafrica/tanganyika2008-khcomptex-noaa.txt", None),
    ("CL53", "lake_challa", f"{LAKES}/eastafrica/challa2011.txt", None),
    ("CL54", "sahara_sahel_hydrology", f"{LAKES}/africa/sahara-sahel2011hydro.txt", None),
    ("CL55", "near_east_lake_isotopes", f"{LAKES}/asia/israel/hula2008d18o.txt", None),
    ("CL55", "near_east_lake_isotopes", f"{LAKES}/asia/turkey/eski-acigol2008d18o.txt", None),
    ("CL55", "near_east_lake_isotopes", f"{LAKES}/asia/turkey/van2008d18o.txt", None),
    ("CL55", "near_east_lake_isotopes", f"{LAKES}/asia/iran/zeribar2008d18o.txt", None),
    ("CL55", "near_east_lake_isotopes", f"{LAKES}/asia/iran/mirabad2008d18o.txt", None),
    ("CL56", "oxford_lake_levels", f"{LAKES}/lakelevels/oxford/oxford_lldb_levels-noaa.txt", None),
    ("CL56", "oxford_lake_levels", f"{LAKES}/lakelevels/oxford/oxford_lldb_14C-noaa.txt", None),
    ("CL56", "oxford_lake_levels", f"{LAKES}/lakelevels/oxford/readme_oxford_lldb.txt", None),
    ("CL45", "santa_barbara_basin", f"{AUTH}/hendy2002/hendy2002.txt", None),
    ("CL46", "chile_margin_sst", f"{AUTH}/kaiser2005/kaiser2005.txt", None),
    ("CL47", "gulf_of_alaska", f"{AUTH}/praetorius2014/praetorius2014-composite-gbull.txt", None),
    ("CL47", "gulf_of_alaska", f"{AUTH}/praetorius2014/praetorius2014-composite-nps.txt", None),
    ("CL47", "gulf_of_alaska", f"{AUTH}/praetorius2014/praetorius2014-agecontrol.txt", None),
    ("CL48", "gulf_of_guinea_monsoon", f"{AUTH}/weldeab2007/weldeab2007-noaa.txt", None),
    ("CL49", "cariaco_sea_surface_temperature", f"{AUTH}/lea2003/cariaco_2003.txt", None),
    ("CL50", "tahiti_sea_level", f"{NOAA}/paleocean/relative_sea_level/tahiti/bard1996.txt", None),
    ("CL51", "sajama_ice_core", f"{NOAA}/icecore/trop/sajama/sc1-100a.txt", None),
    ("CL51", "sajama_ice_core", f"{NOAA}/icecore/trop/sajama/readme_sajama.txt", None),
    ("CL52", "huascaran_ice_core", f"{NOAA}/icecore/trop/huascaran/hs2-100a.txt", None),
    ("CL52", "huascaran_ice_core", f"{NOAA}/icecore/trop/huascaran/readme_huascaran.txt", None),
    # --- base map layers (public domain) ---
    ("LS29", "natural_earth_basemap", f"{NE}/50m/physical/ne_50m_land.zip", None),
    ("LS29", "natural_earth_basemap", f"{NE}/50m/physical/ne_50m_coastline.zip", None),
    ("LS29", "natural_earth_basemap", f"{NE}/50m/physical/ne_50m_rivers_lake_centerlines.zip", None),
    ("LS29", "natural_earth_basemap", f"{NE}/50m/physical/ne_50m_lakes.zip", None),
    ("LS29", "natural_earth_basemap", f"{NE}/110m/cultural/ne_110m_admin_0_countries.zip", None),
    # --- ready-made climate maps for the Younger Dryas and the periods either side ---
    ("CL57", "paleoclim_period_maps", f"{PCLIM}/HS1/HS1_v1_10m.zip", None),
    ("CL57", "paleoclim_period_maps", f"{PCLIM}/BA/BA_v1_10m.zip", None),
    ("CL57", "paleoclim_period_maps", f"{PCLIM}/YDS/YDS_v1_10m.zip", None),
    ("CL57", "paleoclim_period_maps", f"{PCLIM}/EH/EH_v1_10m.zip", None),
    ("CL57", "paleoclim_period_maps", f"{PCLIM}/chelsa_cur/CHELSA_cur_V1_2B_r10m.zip", None),   # present day (1979-2013), for comparison
    # --- site-level climate reconstructions and glacier evidence ---
    ("CL58", "pollen_climate_reconstructions", "https://download.pangaea.de/reference/111444/attachments/LegacyClimate_csv_files.zip", None),
    ("CL59", "younger_dryas_glaciers_europe", f"{PMC}/PMC7732201.1/aba4844_Data_file_S1.xlsx", None),
    ("CL59", "younger_dryas_glaciers_europe", f"{PMC}/PMC7732201.1/aba4844_Data_file_S2.xlsx", None),
    ("CL59", "younger_dryas_glaciers_europe", f"{PMC}/PMC7732201.1/aba4844_Data_file_S3.xlsx", None),
    ("CL59", "younger_dryas_glaciers_europe", f"{PMC}/PMC7732201.1/aba4844_Data_file_S4.xlsx", None),
    ("CL59", "younger_dryas_glaciers_europe", f"{PMC}/PMC7732201.1/aba4844_Data_file_S5.xlsx", None),
    ("CL60", "glacial_exposure_ages", "https://expage.github.io/data/expage/expage-202610.txt", None),
    ("CL60", "glacial_exposure_ages", "https://expage.github.io/data/expage/expage-202610-refs.txt", None),
    # --- Levant, Anatolia, Zagros and Japan ---
    ("CL61", "dead_sea_lake_level", f"{PANG}.964546?format=textfile", "dead_sea_level_compilation_PANGAEA_964546.tab"),
    ("CL61", "dead_sea_lake_level", f"{PANG}.833266?format=textfile", "dead_sea_level_PANGAEA_833266.tab"),
    ("CL62", "near_east_pollen", f"{PANG}.738918?format=textfile", "zeribar_pollen_PANGAEA_738918.tab"),
    ("CL62", "near_east_pollen", f"{NEOTOMA}/4548", "zeribar_neotoma_4548.json"),
    ("CL62", "near_east_pollen", f"{NEOTOMA}/45165", "lake_van_neotoma_45165.json"),
    ("CL62", "near_east_pollen", f"{NEOTOMA}/4103", "huleh_neotoma_4103.json"),
    ("CL63", "lake_suigetsu", f"{PANG}.874227?format=textfile", "suigetsu_climate_reconstruction_PANGAEA_874227.tab"),
    ("CL63", "lake_suigetsu", f"{PANG}.985388?format=textfile", "suigetsu_pollen_chronology_PANGAEA_985388.tab"),
    ("CL64", "sunda_shelf_sea_level", f"{PANG}.400944?format=textfile", "sunda_shelf_sea_level_PANGAEA_400944.tab"),
    # --- contested claims and meltwater routing ---
    ("CL65", "hiawatha_crater_dating", f"{PMC}/PMC8906741.1/sciadv.abm2434_data_s1_to_s3.zip", None),
    ("CL66", "arctic_environmental_dna", f"{PMC}/PMC8636272.1/41586_2021_4016_MOESM3_ESM.xlsx", None),
    ("CL66", "arctic_environmental_dna", f"{PMC}/PMC8636272.1/41586_2021_4016_MOESM4_ESM.xlsx", None),
    ("CL66", "arctic_environmental_dna", f"{PMC}/PMC8636272.1/41586_2021_4016_MOESM7_ESM.xlsx", None),
    ("CL66", "arctic_environmental_dna", f"{PMC}/PMC8636272.1/41586_2021_4016_MOESM8_ESM.xlsx", None),
    ("CL66", "arctic_environmental_dna", f"{PMC}/PMC8636272.1/41586_2021_4016_MOESM10_ESM.xlsx", None),
    ("CL67", "mackenzie_lead_isotopes", f"{PANG}.932646?format=zip", "mackenzie_lead_isotopes_PANGAEA_932646.zip"),
    # --- ancient lakes of the American West ---
    ("LS30", "great_basin_pleistocene_lakes", "https://pubs.usgs.gov/mf/1999/mf-2323/mf2323_shp.zip", None),
    ("LS31", "lake_bonneville_extent", "https://opendata.arcgis.com/api/v3/datasets/fb95503ddf904428af3f308eca0eff6e_0/downloads/data?format=shp&spatialRefId=3857&where=1%3D1", "utah_historic_lake_bonneville_shp.zip"),
    # --- people: land use, spread of farming, pottery, dates ---
    ("HU24", "archaeoglobe_land_use", f"{DVN}/3332506?format=original", "archaeoglobe_all_responses.csv"),
    ("HU24", "archaeoglobe_land_use", f"{DVN}/3442650?format=original", "archaeoglobe_regional_consensus.csv"),
    ("HU24", "archaeoglobe_land_use", f"{DVN}/3332499?format=original", "archaeoglobe_regional_median.csv"),
    ("HU24", "archaeoglobe_land_use", f"{DVN}/3354433", "archaeoglobe_regions_simplified_shp.zip"),
    ("HU25", "first_farming_dates", f"{PLOS}/plosbiology/article/file?type=supplementary&id=10.1371/journal.pbio.0030410.st001", "pinhasi2005_table_s1_neolithic_sites.xls"),
    ("HU25", "first_farming_dates", f"{PLOS}/plosbiology/article/file?type=supplementary&id=10.1371/journal.pbio.0030410.st002", "pinhasi2005_table_s2_discarded_sites.xls"),
    ("HU25", "first_farming_dates", f"{PLOS}/plosone/article/file?type=supplementary&id=10.1371/journal.pone.0051106.s001", "isern2012_table_s1_neolithic_sites.xls"),
    ("HU26", "hunter_gatherer_pottery", zen(6619101, "SitePP.csv"), "SitePP.csv"),
    ("HU26", "hunter_gatherer_pottery", zen(6619101, "Ceramic_decor.csv"), "Ceramic_decor.csv"),
    ("HU26", "hunter_gatherer_pottery", zen(6619101, "Ceramic_tech.csv"), "Ceramic_tech.csv"),
    ("HU26", "hunter_gatherer_pottery", zen(6619101, "Ceramic_morph.csv"), "Ceramic_morph.csv"),
    ("HU26", "hunter_gatherer_pottery", zen(6619101, "cscape.csv"), "cscape.csv"),
    ("HU27", "east_mediterranean_yd_dates", "https://raw.githubusercontent.com/ahb108/rcarbon/master/data/emedyd.rda", None),
    ("HU36", "mediterranean_africa_radiocarbon", zen(3689716, "data_v1.0.3.zip"), "data_v1.0.3.zip"),
    ("HU43", "climate_volatility_and_farming", f"{DVN}/2491805", "ashraf_michalopoulos_replication.zip"),
    # --- people: stone tools, exchange, animals ---
    ("HU31", "point_outlines_central_germany", zen(14566780, "Projectile_points_Hesse.zip"), "Projectile_points_Hesse.zip"),
    ("HU32", "tanged_point_outlines_europe", zen(4560744, "yesdavid/designspace_culttax_article_2021-0.1.0.zip"), "designspace_culttax_article_2021-0.1.0.zip"),
    ("HU33", "clovis_point_landmarks", f"{PLOS}/plosone/article/file?type=supplementary&id=10.1371/journal.pone.0289489.s003", "thulman2023_s003.zip"),
    ("HU33", "clovis_point_landmarks", f"{PLOS}/plosone/article/file?type=supplementary&id=10.1371/journal.pone.0289489.s005", "thulman2023_s005.zip"),
    ("HU34", "ancient_wolf_genomes_metadata", f"{SPR}s41586-022-04824-9/MediaObjects/41586_2022_4824_MOESM4_ESM.xlsx", None),
    ("HU35", "near_east_obsidian_sourcing", zen(55848, "DObsiSS-v2.0.zip"), "DObsiSS-v2.0.zip"),
    ("HU37", "capsian_microlith_metrics", zen(13971254, "FILE0006%20-%20Segments.xlsx"), "FILE0006 - Segments.xlsx"),
    ("HU37", "capsian_microlith_metrics", zen(13971254, "FILE0005%20-%20Triangles%20and%20trapezes.xlsx"), "FILE0005 - Triangles and trapezes.xlsx"),
    ("HU38", "southeast_us_fluted_points", "https://raw.githubusercontent.com/syerka/PIDBA-SE_attributes/master/PIDBA_SE_Attributes.csv", None),
    ("HU40", "european_forager_population_model", f"{SPR}s41467-022-32750-x/MediaObjects/41467_2022_32750_MOESM4_ESM.xlsx", None),
    ("HU41", "forager_density_and_environment", zen(1167852, "Tallavaara_Dataset_4.xls"), "Tallavaara_Dataset_4.xls"),
    ("HU41", "forager_density_and_environment", zen(1167852, "Tallavaara_Dataset_1.tif"), "Tallavaara_Dataset_1.tif"),
    ("HU41", "forager_density_and_environment", zen(1167852, "Tallavaara_Dataset_2.tif"), "Tallavaara_Dataset_2.tif"),
    ("HU41", "forager_density_and_environment", zen(1167852, "Tallavaara_Dataset_3.tif"), "Tallavaara_Dataset_3.tif"),
    ("HU41", "forager_density_and_environment", zen(1167852, "Tallavaara_Data_analyses.pdf"), "Tallavaara_Data_analyses.pdf"),
    ("HU42", "holarctic_megafauna_dates", "https://ndownloader.figshare.com/files/60368048", "MEGA14C_holarctic_mammal_radiocarbon.xlsx"),
    # --- a Jordanian site occupied before, during and after the Younger Dryas; a Clovis point in 3D ---
    ("HU29", "shubayqa_stone_tool_wear", zen(7624776, "abbreviations.txt"), "abbreviations.txt"),
    ("HU29", "shubayqa_stone_tool_wear", zen(7624776, "Article%202%20-%20Hunting%20technology.txt"), "Article 2 - Hunting technology.txt"),
    ("HU29", "shubayqa_stone_tool_wear", zen(7624776, "Article%205%20-%20Climate%20resilience.txt"), "Article 5 - Climate resilience.txt"),
    ("HU29", "shubayqa_stone_tool_wear", zen(7624776, "Shubayqa%201%20and%206%20-%20Final%20interpretation.txt"), "Shubayqa 1 and 6 - Final interpretation.txt"),
    ("HU29", "shubayqa_stone_tool_wear", zen(7624776, "Shubayqa%201%20and%206%20-%20General%20information.txt"), "Shubayqa 1 and 6 - General information.txt"),
    ("HU29", "shubayqa_stone_tool_wear", zen(7624776, "Shubayqa%201%20and%206%20-%20Low-power%20analysis.txt"), "Shubayqa 1 and 6 - Low-power analysis.txt"),
    ("HU29", "shubayqa_stone_tool_wear", zen(7624776, "Shubayqa%201%20and%206%20-%20High-power%20analysis.txt"), "Shubayqa 1 and 6 - High-power analysis.txt"),
    ("HU30", "clovis_point_3d_model", zen(10227945, "f2dcf16a0a174d4bbec20da522098ff2.glb"), "clovis_point_NC-117_a5.glb"),
]

if __name__ == "__main__":
    sys.exit(run(FILES))
