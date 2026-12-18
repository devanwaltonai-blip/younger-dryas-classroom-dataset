"""Large files (over 100 MB each), downloaded only after explicit approval.

Run:  python -I scripts/fetch_large.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_core import NOAA, run  # noqa: E402

SISAL = f"{NOAA}/speleothem/SISAL-v3"

FILES = [
    # SISAL v3: stalagmite isotope records from 365 caves (112 MB) with its documentation
    ("CL68", "sisal_cave_records", f"{SISAL}/sisalv3_database_mysql_csv.zip", None),
    ("CL68", "sisal_cave_records", f"{SISAL}/README_SISALv3.pdf", None),
    ("CL68", "sisal_cave_records", f"{SISAL}/sisal-v3-noaa-description.txt", None),
    # Beyer et al. 2020 gridded climate and biomes, last 120,000 years, annual variables (323 MB)
    ("CL31", "beyer_climate_and_biomes",
     "https://zenodo.org/api/records/7388091/files/Beyer2020_annual_vars_v1.2.2.nc/content",
     "Beyer2020_annual_vars_v1.2.2.nc"),
    # Michalopoulos & Xue 2021 "Folklore" replication package (209 MB)
    ("HU45", "folklore_motifs", "https://dataverse.harvard.edu/api/access/datafile/5149043",
     "michalopoulos_xue_folklore_replication.zip"),
]

if __name__ == "__main__":
    run(FILES)
