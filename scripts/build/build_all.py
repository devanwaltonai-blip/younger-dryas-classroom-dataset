"""Rebuild every classroom table from the files in raw/, in the right order.

Run:  python -I scripts/build/build_all.py

Needs numpy, Pillow and openpyxl. With h5py, xlrd and pandas as well, every
table is built; without them a few are skipped and the script says which.
The AI-coding step is NOT re-run here (it costs a little money and needs API
keys): the builders reuse the saved results in classroom/ai_coding/.
To redo the coding, run  python -I scripts/build/ai_code.py all  first.
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEPS = ["build_climate.py", "build_people.py", "build_life.py", "build_land_sea.py", "build_places.py",
         "build_extras.py", "build_timeline.py", "build_causes.py", "build_dossiers.py", "build_challenge.py",
         "build_docs.py", "validate.py"]

if __name__ == "__main__":
    for step in STEPS:
        print(f"== {step}")
        done = subprocess.run([sys.executable, "-I", str(HERE / step)])
        if done.returncode:
            sys.exit(f"{step} failed")
