# Licences and reuse

This repository mixes three kinds of material, and they do not share one licence.

## 1. Tables in `classroom/` and `curated/`

These are derived from published research datasets. Each derived table inherits the terms of the sources it was built from. `classroom/tables.csv` lists the sources and their licences for every table, and `catalog/sources.csv` gives the full citation, licence and link for every source.

In summary:

- Many sources are CC BY 4.0, CC BY 3.0 or CC0, or are free-to-use NOAA palaeoclimate archives. Cite the original authors.
- The PaleoClim climate-model maps (used by the tables in `classroom/places/` and the wild-ancestor habitat tables) are CC BY-NC-SA: non-commercial, share-alike.
- Some sources are supplements to journal articles or repositories that state no licence. Tables built from them are shared here for teaching, with citation. Ask the original authors before republishing those tables elsewhere.

If you are an author of one of the sources and want a table changed or removed, please open an issue.

## 2. Raw downloads

The original files (`raw/`, about 1.3 GB) are not in this repository. The scripts `scripts/fetch_*.py` download them again from their publishers, and `catalog/download_log.csv` records the size and SHA-256 checksum of every file as it was when these tables were built.

## 3. Code, website and media

The build scripts (`scripts/`), the website (`docs/`) and the three films were made for this project. The films are drawn by `scripts/site/make_videos.py` from the dataset itself and use a synthetic narration voice (ElevenLabs). The four illustrations in `docs/img/art/` were made with Midjourney, are captioned on the site as imagined scenes, and are subject to Midjourney's terms. No licence has been chosen for this material yet; until one is added, please ask before reusing it outside a classroom.

Two website assets are derived from third-party data and carry its terms: `docs/img/blinkerwall_*.png` (Geersen et al. 2024, CC BY 4.0) and `docs/img/points/` (Hess, Matzig and Riede 2024; see `docs/data/points.json`).
