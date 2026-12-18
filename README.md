# Younger Dryas and Early Human Societies: Exploration Dataset

A teaching dataset for one question: **what did the Younger Dryas cold snap (about 12,850 to 11,650 years ago) do to the people who lived through it?**

It pairs climate records with evidence of human life (dated sites, burials, food remains, tools, ancient DNA, drowned coastlines) so students can test claims themselves instead of being told the answer.

**Website with interactives, short films and teaching notes:** https://devanwaltonai-blip.github.io/younger-dryas-classroom-dataset/

| If you want to... | Go to |
|---|---|
| Explore without installing anything | the website above (source in `docs/`) |
| Use the cleaned tables | `classroom/`, starting with `classroom/DATA_GUIDE.md` |
| Teach with it | `docs/teachers.html` on the website |
| See how AI was used to build it | `classroom/ai_coding/README.md` |
| Test an AI assistant | `classroom/ai_challenge/questions.csv` |
| Rebuild everything from the original sources | `scripts/` (see "Rebuilding" below) |
| Check what you may reuse | `LICENSING.md` |

## How to cite

Walton, D., & Park, J. (2026). *The Cold Came Back: A classroom dataset on the Younger Dryas and early human societies* (Version 1.0.0) [Data set]. GitHub. https://github.com/devanwaltonai-blip/younger-dryas-classroom-dataset

- Devan Walton, University at Albany, State University of New York. ORCID: https://orcid.org/0009-0009-4905-7976
- Jaesung Park, University at Albany, State University of New York. ORCID: https://orcid.org/0000-0003-0975-248X

GitHub's "Cite this repository" button reads the same details from `CITATION.cff`. If you use a table, please also cite the researchers whose records it was built from (`catalog/sources.csv`).

The original downloads (`raw/`, 1.3 GB) are not in this repository; the fetch scripts get them again from their publishers.

## Start with `classroom/`

For teaching, use the cleaned tables in `classroom/`: 50 CSV files (105,000 rows, 12 MB) built from the raw sources, on one timescale, with shared region, time and site keys. Read `classroom/DATA_GUIDE.md` first; `classroom/tables.csv` and `classroom/codebook.csv` describe every table and column.

| Path | Contents |
|---|---|
| `classroom/region_period_summary.csv`, `region_timeline_100yr.csv`, `regions.csv` | The joining tables: 13 regions by four periods and by century, with climate, sea level, people and animals side by side |
| `classroom/climate/` | 37 climate records as original points and in 100-year bins |
| `classroom/places/` | Regional temperature, pollen-based climate, and modelled climate at 69 key sites and 6,235 dated sites |
| `classroom/land_and_sea/` | Sea-level markers, a 100-year sea-level curve, and land lost to the sea in 12 drowned landscapes |
| `classroom/people/` | 22,062 calibrated archaeological radiocarbon dates from seven databases, 6,491 sites, date density by region, European site lists by phase, 9,018 American stone points, 765 first-farming sites, 560 people with ancient DNA |
| `classroom/animals/` | 2,285 calibrated dates on large mammals, with counts and last appearances |
| `classroom/plants_and_prey/` | Where 18 wild ancestors of crops and herd animals live today, their climate ranges, and a simple habitat model for four periods |
| `classroom/stories/` | 2,564 story motifs tagged for catastrophe themes, and 958 peoples with counts |
| `classroom/causes/` | Case files on what caused it: meltwater tracers at two outlets, the tree rings that dated the Laacher See eruption, the dating of the Hiawatha crater, charcoal (fire) records, Arctic environmental DNA |
| `classroom/dossiers/` | Single sites up close: 6,386 animal bones from Okuzini Cave, Abu Hureyra excavation levels, stone-tool use at Shubayqa, where Near Eastern obsidian came from, ancient wolves |
| `classroom/ai_challenge/` | Twelve questions where the quick answer is wrong, each with a careless and a careful answer computed from the tables |
| `classroom/ai_coding/` | Audit trail for the four columns coded with AI help (two models as independent coders, a third AI review of disagreements; no human specialist check) |
| `scripts/build/` | The code that makes all of the above from `raw/`; `build_all.py` runs it and then 34 validation checks |
| `scripts/site/` | Packs the tables into small files for the website, prepares map layers and images, and renders the three films |
| `docs/` | The website (GitHub Pages): interactives, films, teaching notes |

## Rebuilding

1. `python -I scripts/fetch_core.py`, then `fetch_extra.py`, `fetch_large.py`, `fetch_gbif.py` and `fetch_opencontext.py` download the sources into `raw/` (about 1.3 GB).
2. `pip install -r scripts/build/requirements.txt`
3. `python -I scripts/build/build_all.py` rebuilds every table in `classroom/` and runs the checks.
4. `python -I scripts/site/build_map_assets.py` and `python -I scripts/site/build_site_data.py` refresh the website's data (the first also needs `pyshp` and `pyproj`).

5. `python -I scripts/site/make_videos.py` re-renders the three films from the same data files and the narration audio in `docs/media/` (needs an ffmpeg binary).

The AI coding is not repeated on a rebuild; the saved answers in `classroom/ai_coding/_cache/` are reused. To repeat it you need your own API keys in a `.env` file, which is never committed.

Several quantities in `classroom/` were constructed for teaching and are not published results: the 100-year sea-level curve, drowned-land areas, the habitat model, the date-density index with its constant-population comparison, and approximate ages for American point styles. Each is flagged in `classroom/tables.csv`.

## What is here now

| Path | Contents | State |
|---|---|---|
| `curated/sites.csv` | 69 key archaeological sites with location, dates, evidence types and why each matters | Written, then fact-checked (see "How far to trust the curated tables") |
| `curated/chronology.csv` | 27 climate events and cultural periods with start and end dates | Written, then fact-checked |
| `curated/hypotheses.csv` | 15 claims linking climate and culture, with evidence for and against and what students can test | Written; not independently fact-checked |
| `curated/drowned_landscapes.csv` | 16 regions that were dry land or lake shore then, with bounding boxes for map exercises | Written; not independently fact-checked |
| `catalog/sources.csv` | 154 external datasets and tools with link, format, size, licence, citation and local folder | Links checked 18 Dec 2026 |
| `raw/` | The 102 core sources as downloaded: 213 files, 1.28 GB, one folder per source named `<source_id>_<short name>` | Downloaded 18 Dec 2026 in three rounds; every file opened and checked |
| `catalog/download_log.csv` | Size, SHA-256 checksum and source link for every file in `raw/` | Written by the fetch script |
| `scripts/fetch_core.py` | Re-downloads the first 46 sources if missing from `raw/` | Standard-library Python |
| `scripts/fetch_extra.py` | Re-downloads the second-round sources | Standard-library Python |
| `scripts/fetch_large.py` | Re-downloads the three files over 100 MB (CL31, CL68, HU45) | Standard-library Python |
| `scripts/fetch_gbif.py` | Fetches modern occurrence records for 18 wild crop ancestors and game animals (BI01) | Skips species already present |
| `scripts/fetch_opencontext.py` | Builds the Abu Hureyra record table (HU39) and Paleoindian site counts (HU28) from the Open Context API | Standard-library Python |
| `scripts/convert_emedyd.py` | Converts the one R-format file (HU27) to CSV without needing R | Standard-library Python |
| `scripts/check_raw.py` | Confirms each file is real data and prints a one-line summary | Standard-library Python |

The extended and reference tiers in `catalog/sources.csv` have not been downloaded. Nothing in `raw/` has been cleaned or extracted, with three exceptions that are built rather than downloaded as-is: `emedyd_converted.csv` (HU27), the Abu Hureyra table (HU39) and the Paleoindian counts (HU28).

## Working with the raw files

- **Rebuild or verify**: run `python -I scripts/fetch_core.py`, `fetch_extra.py`, `fetch_large.py`, `fetch_gbif.py` and `fetch_opencontext.py`, then `python -I scripts/check_raw.py`.
- **Text records from NOAA** (most of the climate layer) have long descriptive headers before the numbers. Read the header: it states the units and the age scale.
- **Seafloor grids** (`raw/LS01_gmrt_bathymetry/`) are one GeoTIFF per row of `curated/drowned_landscapes.csv`. Resolution is in the file name, from 122 m for small boxes to 3.9 km for Beringia. Pixels are not square in degrees. The grids have empty cells and, in the Florida box, a handful of impossible depths below -11,000 m: mask anything outside a sensible range.
- **European detail** (`raw/LS02_emodnet_bathymetry/`) is two 115 m windows only: the southern North Sea around Leman and Ower Banks, and the Bay of Mecklenburg around the Blinkerwall.
- **Mapped European shorelines** (`raw/LS05_.../PL_Palaeocoastline_excluding_norway_modelled.geojson`) leave out about 23,700 modelled raised shorelines on land in Norway, which made the full layer 523 MB.
- **Period climate maps** (`raw/CL57_paleoclim_period_maps/`) are four zips, one per period (HS1, BA, YDS, EH), each holding 19 GeoTIFFs named `bio_1` to `bio_19`. They are model output, drawn on the coastline of each period (sea level 64 m lower for the Younger Dryas). The readme in each zip does not state units; the source paper follows the older WorldClim convention of temperature in tenths of a degree, so check the value range before use.
- **Cave records** (`raw/CL68_sisal_cave_records/`) are one zip of 22 linked CSV tables: join `sample` to `entity` to `site` by id, and take ages from `original_chronology`. 107 records at 76 caves have at least 10 samples inside the Younger Dryas.
- **Climate grids** (`raw/CL31_beyer_climate_and_biomes/`) are one NetCDF-4 file of annual variables for the last 120,000 years. It was checked by signature only, because this machine has no NetCDF reader.
- **Myth motifs** (`raw/HU45_folklore_motifs/`) unpack to 898 MB of Stata tables; start with `Motif_Master.dta` and `Motifs_Berezkin_groups.dta` and leave the 479 MB concept table alone.
- **PANGAEA files** (`.tab`) start with a metadata block between `/*` and `*/`; the table follows.
- **Species occurrences** (`raw/BI01_gbif_wild_progenitors/`) are modern records, including planted and introduced populations. Pale flax and mountain gazelle are capped at the first 9,900 records, which is not a random sample. Each record carries its own licence.
- **Lake Hula isotopes** (CL55) carry two age models that differ by thousands of years; choose one and say which.
- **Archives** (`.zip`, `.gz`) are left packed.
- **Extra Python packages needed to open some formats**: `xlrd` for `.xls`, `netCDF4` or `xarray` for `.nc`, `geopandas` for shapefiles and GeoJSON, `rasterio` for GeoTIFF (required for the 64-bit grids in HU41), `pandas` for the Stata tables in HU43, R for the `.RDS` outlines in HU32. Text, CSV and `.xlsx` files open with common tools.

## The layers

| Layer | What it answers | Main sources (ids in `catalog/sources.csv`) |
|---|---|---|
| Greenland and Antarctic ice cores | When did the cold start and stop, how fast, and was the south doing the opposite? | CL01-CL08 |
| Regional climate (caves, lakes, ocean cores) | Was it cold and dry where people actually lived: the Levant, China, the tropics, Europe? | CL09-CL15, CL22-CL23, CL39, CL43-CL49, CL51-CL53, CL55, CL63, CL68 |
| Water on the landscape | Did lakes, rivers and wetlands shrink or grow: Dead Sea, Sahara, Great Basin, world lake levels? | CL54, CL56, CL61, LS30-LS31 |
| Meltwater routes | Which way did the ice-sheet meltwater go, and does the timing fit the cooling? | CL40-CL42, CL67 |
| Glaciers | Where did glaciers regrow, and what temperature and rainfall does that imply? | CL59-CL60 |
| Global temperature and climate maps | Where was the event strong and where barely felt? | CL16-CL18, CL31, CL57 |
| Sea level, ice sheets, drowned land | Where was the coast, where was the ice, what land has since gone under? | CL19-CL20, CL26-CL27, CL50, CL64, LS01-LS07, LS29 |
| Radiocarbon dates from sites | How many dated sites exist through time, as a rough stand-in for population | HU01-HU05, HU11-HU12, HU27-HU28, HU36 |
| Population models | What do models built on recent foragers predict for the past? | HU16, HU40-HU41 |
| Start and spread of farming | Where could the wild ancestors of crops grow, when did farming begin, how fast did it spread? | BI01, HU24-HU25, HU39, HU43 |
| Stone tools and exchange | Did tool shapes, tool use or trade networks change across the boundary? | HU29-HU33, HU35, HU37-HU38 |
| Food and animals | What people hunted and gathered; when the giant animals disappeared | HU08-HU10, HU14-HU15, HU42, CL34, CL66 |
| Ancient DNA | Did populations move or get replaced? When did wolves become dogs? | HU06, HU19, HU34 |
| Oral tradition | Where are flood stories told, and do they cluster near drowned coasts? | HU45 |
| Recent foragers as analogues | How do known hunter-gatherers adjust mobility and storage to climate? | HU07 |
| Fire and vegetation | Did forests, grasslands and fire regimes shift? | CL28-CL30, CL58, CL62 |
| Elevation, lidar and sonar | Finding human-made and natural features in terrain data | LS08, LS14-LS20 |
| Contested claims | Comet impact, volcanic trigger, carved "star maps" | CL24-CL25, CL35-CL36, CL65, LS17 |

Each source has a tier:

- **core** (102 sources, 1.27 GB, downloaded to `raw/`): directly downloadable files that cover every layer. Three are over 100 MB (CL31, CL68, HU45).
- **extended** (36): large files, or ones needing an API call, an R package or a browser download.
- **reference** (16): papers, tools, or data locked inside PDFs.

## Conventions

- **Ages** are calibrated years before present (cal BP), where "present" is AD 1950. Ice-core files use "b2k" (before AD 2000): subtract 50. Radiocarbon databases give uncalibrated ages that must be calibrated with IntCal20 (CL21) before comparing with anything else.
- **Younger Dryas boundaries** used throughout: onset 12,850 and end 11,650 cal BP (Greenland ice-core definition).
- **Coordinates** are approximate (two decimals, sometimes a regional placeholder) and meant for regional maps only.
- **Encoding**: files are UTF-8. Site names in `sites.csv` are written without accents so they open cleanly in Excel.

### `curated/sites.csv` columns

| Column | Meaning |
|---|---|
| `site_id` | Prefix gives the region: L Levant and Southwest Asia, A Africa, E Europe, S East Asia, N North America, M South America, O Oceania |
| `lat`, `lon` | Approximate position, decimal degrees |
| `start_calBP`, `end_calBP` | Span of the occupation phase described, not the whole history of the site |
| `yd_relation` | Computed from the dates: `before`, `spans_onset`, `during`, `spans_end`, `after`, `spans_all` |
| `yd_boundary_ambiguous` | `yes` if a start or end date falls within 100 years of a boundary. For these 21 sites the label could flip with a small dating change |
| `evidence_types` | Semicolon-separated tags: architecture, burial, plant_remains, fauna, lithics, pottery, art_symbolic, storage, residue, aDNA, submerged, kill_site, footprints |
| `date_confidence` | high, medium or low |
| `check_note` | Anything the fact-check could not confirm |

## How far to trust the curated tables

The four curated tables were drafted by an AI assistant from general knowledge of the literature, which is exactly the kind of source students should learn to check.

`sites.csv` and `chronology.csv` were then checked against published sources. Of 96 rows, 27 needed a change or could not be confirmed: two citations named the wrong journal, about ten date ranges were off by a few centuries, and several descriptions claimed more than the source supports. Those are corrected. What the check did and did not cover:

- Coordinates were compared with a published position for nearly every site. Exceptions carry a `check_note`.
- Journal references were confirmed to exist. Books and book chapters (about 20) were not confirmed online.
- Date ranges were compared with a primary paper for roughly 30 of the 69 sites. The others showed no obvious problem but were not re-dated.
- `hypotheses.csv` and `drowned_landscapes.csv` have not been checked this way. Treat their date windows and citations as starting points.

This history is itself usable in class: give students the before-and-after and ask what kinds of errors an AI draft tends to make.

## Things this dataset cannot do

- **Lidar "burial mounds" are far too young.** Every open labelled lidar set found (Maya buildings, Scottish roundhouses, Dutch barrows) shows features at least 6,000 years younger than the Younger Dryas. They teach the detection method only. The nearest real case is sonar: the Blinkerwall stone wall on the Baltic seabed (LS06) and the Lake Huron hunting structures.
- **No open lidar covers Gobekli Tepe or the southern Levant.** The best open terrain there is 30 m (LS08).
- **No open table of Natufian burials exists.** Burial evidence is only what is summarised per site in `sites.csv`.
- **Plant and animal remains from Levantine sites are mostly locked in PDFs.** No open data file was found for el-Wad, Gobekli Tepe, Kortik Tepe, Jerf el Ahmar or the Shubayqa food remains. The gazelle isotope study (HU50) and the earliest-pottery dates (HU51) are PDF tables only. Abu Hureyra (HU39) and the Shubayqa tool-wear study (HU29) are the open exceptions.
- **Several second-round sources start after the Younger Dryas**: the land-use survey (HU24, from 10,000 years ago), Mediterranean African dates (HU36), forager pottery (HU26), Capsian tools (HU37), Lake Mirabad (in CL55). They show the aftermath, not the event.
- **Linked-data site lists are too thin.** Wikidata tags only a handful of sites with these cultures (Natufian 10, Pre-Pottery Neolithic A 4, Clovis 1), so it was not used.
- **Flood myths cannot be dated.** The motif data (HU45) can be mapped against drowned coasts, but nothing ties a story to a particular millennium.
- **Several well-known databases are closed or unreachable**: the Canadian radiocarbon database (partly inside HU01), the ADEMNES plant database, and the SPLASHCOS list of about 2,600 European underwater sites (LS05 has 213).
- **Date counts are not head counts.** Radiocarbon date density reflects where archaeologists have dug and how the calibration curve wiggles as much as how many people lived. See H15 in `hypotheses.csv`.
- **Flooding a modern seafloor map is a first guess.** Land near former ice sheets has risen or sunk by tens of metres (see D10 in `drowned_landscapes.csv`).
- **Modelled layers are not observations.** HU16, HU40 and HU41 (population) and CL31 and CL57 (climate grids) are model output.
- **Second-round descriptions rest on file headers and column names**, not on a close reading of each paper. Six sources were not opened beyond a file listing or signature: HU25, HU35, HU36, HU43, HU45 and CL31.

## Activity ideas

| Activity | Data | Skill practised |
|---|---|---|
| Find the event: detect the abrupt shifts in an ice-core series without being told the dates, then see whether cave and ocean records shift at the same time | CL01, CL09-CL14 | Change-point detection; dating uncertainty |
| The seesaw: compare Greenland and Antarctic temperature | CL03, CL07, CL08 | Lead-lag correlation |
| Drown the map: lower sea level 60 m, measure the land lost, overlay known sites | LS01, CL19-CL20, `drowned_landscapes.csv`, `sites.csv` | Raster masking; spatial joins |
| Count the people, carefully: build date-density curves by region, then simulate a constant population to see what the calibration curve alone produces | HU01-HU03, HU12, CL21 | Null models; spotting artefacts |
| Before, during, after: compare site size, buildings and burials across the boundary in the Levant | `sites.csv`, `chronology.csv`, HU02 | Categorical comparison; small-sample caution |
| Who killed the mammoths: line up last-appearance dates, human dates and temperature by region | HU08, HU09, HU01, CL18 | Competing-hypothesis testing |
| Spot the feature: train an image model on labelled lidar tiles, then try it on unlabelled terrain | LS17 or LS18, LS26, LS06, LS16 | Supervised learning; transfer failure |
| Foragers as analogues: model mobility and storage from climate in recent hunter-gatherers, then ask what the model predicts for a colder Levant | HU07, CL31 | Regression; limits of analogy |
| Genes on the move: map dated ancient individuals by genetic group through time | HU06, HU19 | Spatio-temporal visualisation |
| Claim check: have an AI assistant argue each side of a hypothesis, then verify every cited fact against the data | `hypotheses.csv`, CL24, CL35-CL36, CL65 | Evaluating AI output; source checking |
| Where could wild wheat grow: fit a habitat model to modern occurrences and today's climate, then apply it to the Younger Dryas climate maps and see whether the range shrinks around early farming sites | BI01, CL57, `sites.csv` | Species distribution modelling; extrapolation risk |
| Which way did the flood go: compare the timing of freshwater signals in the Gulf of Mexico, the St Lawrence and the Arctic with the Greenland cooling | CL40-CL42, CL67, CL01 | Testing rival explanations with timing |
| Read the snowline: turn glacier altitudes into temperature and rainfall estimates and compare with pollen-based reconstructions nearby | CL59, CL58 | Combining independent proxies |
| Sort the points: classify stone-point outlines as before or after the boundary, then ask what the model actually learned | HU31, HU32, HU38 | Image classification; confounds |
| Levant up close: build date-density curves for the southern Levant, northern Levant and Anatolia and set them beside Dead Sea level and Soreq Cave | HU27, CL61, CL13 | Regional comparison; calibration |
| Flood stories and drowned coasts: map where flood motifs are recorded against the land lost to sea-level rise, then argue about what such a pattern could and could not show | HU45, `drowned_landscapes.csv`, LS01 | Spatial association; limits of inference |
| The wave of advance: estimate how fast farming spread from site dates and distance | HU25, HU43 | Regression; model choice |

## Licences

Most sources are public domain, CC0 or CC BY. Exceptions to note before sharing files with students: HU07 and one file in CL62 are non-commercial (CC BY-NC); CL57 is non-commercial share-alike (CC BY-NC-SA); LS21 is no-derivatives; HU35 is share-alike; HU27 comes from a GPL software package; BI01 records each carry their own licence, some non-commercial; CL16, CL21, CL60, HU04, HU38, HU42, LS04, LS18, LS19 and LS31 state no licence. The `license` column in `catalog/sources.csv` has the detail. Every source asks to be cited.
