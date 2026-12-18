# Younger Dryas classroom data: guide

Fifty cleaned tables about one question: **what did an abrupt climate change 12,850 years ago do to the people, animals and landscapes of the time?**

Every number comes from published research data (ice cores, cave deposits, lake mud, radiocarbon-dated archaeological sites, fossil bones, seafloor maps). The tables have been tidied, put on a common timescale and given shared keys so they can be joined, but they are still real data: patchy, uncertain and sometimes in disagreement with each other. Finding out why is part of the work.

- `tables.csv` lists every table with its size, sources, licence and a "read this first" caveat.
- `codebook.csv` explains every column in every table, with units and an example value.
- All files are plain CSV, the largest about 4 MB (27,000 rows), so they open in a spreadsheet, load in a notebook, or can be handed to an AI assistant.

## Five things to know first

1. **Ages are in cal BP**: calendar years before AD 1950. Bigger numbers are older. The window is 16,000 to 8,000 cal BP.
2. **Four periods** (column `period`):

   | period | cal BP | what was happening |
   |---|---|---|
   | `late_glacial` | 16,000-14,650 | cold end of the ice age |
   | `bolling_allerod` | 14,650-12,850 | abrupt warming, forests spread |
   | `younger_dryas` | 12,850-11,650 | abrupt return to cold around the North Atlantic, for about 1,200 years |
   | `early_holocene` | 11,650-8,000 | abrupt warming again; the climate we know |

3. **Thirteen regions** (column `region_id`, defined in `regions.csv`): rectangles such as `LEV_S` (southern Levant), `EUR_N` (northern Europe), `NAM_W` (western North America), `JAPAN`. They are a convenience for grouping, not cultural units. Places outside every box have a blank `region_id`.
4. **Time bins**: `bin_calBP` is the midpoint of a 100-year bin (15,950 down to 8,050). A few sparse tables use 200- or 500-year steps and say so in the column name.
5. **A radiocarbon age is not a calendar age.** `c14_age` is what the laboratory measured; `cal_median_BP` with `cal_older_BP` and `cal_younger_BP` is what it means in calendar years (calibrated here with the IntCal20 curve; the method is in `scripts/build/calib.py`, about 50 lines). During the Younger Dryas the 95% range is often 300-500 years wide.

## The tables

**Start here**

| file | rows | what one row is |
|---|---|---|
| `region_period_summary.csv` | 52 | a region in one of the four periods: climate, sea level, people, animals |
| `region_timeline_100yr.csv` | 1,040 | a region in one century: the same things, century by century |
| `regions.csv` | 13 | a region |

**Earth systems**

| file | rows | what one row is |
|---|---|---|
| `climate/climate_records.csv` | 37 | a climate record (ice core, cave, lake, ocean core): where it is, what it measures, what "higher" means |
| `climate/climate_100yr.csv` | 2,116 | a record in one century, with a z-score for comparing records |
| `climate/climate_series.csv` | 27,554 | one original measurement |
| `places/regional_temperature_200yr.csv` | 520 | a region every 200 years (a global temperature reconstruction) |
| `places/regional_model_climate.csv` | 65 | a region in one of five climate-model maps |
| `places/pollen_climate_500yr.csv` | 154 | a region every 500 years (temperature and rain inferred from fossil pollen) |
| `land_and_sea/sea_level_points.csv` | 152 | a dated drowned coral or mangrove |
| `land_and_sea/sea_level_100yr.csv` | 80 | global sea level in one century |
| `land_and_sea/exposed_land_by_sea_level.csv` | 324 | a drowned landscape at one sea level |
| `land_and_sea/drowned_land_100yr.csv` | 960 | a drowned landscape in one century |

**Human systems**

| file | rows | what one row is |
|---|---|---|
| `people/radiocarbon_dates.csv` | 22,062 | one dated sample from an archaeological site |
| `people/dated_sites.csv` | 6,491 | a site, with which periods it has dates from |
| `people/date_density_100yr.csv` | 1,040 | a region in one century: how much dated human activity |
| `people/europe_late_palaeolithic_sites.csv` | 1,788 | a European site assigned to the warm phase, the cold phase, or both |
| `people/paleoindian_points.csv` (+ `_by_county`, `_point_groups`) | 9,018 | one stone spear point from the south-eastern USA |
| `people/first_farming_sites.csv` | 765 | the earliest farming village at a place |
| `people/ancient_dna_individuals.csv` | 560 | a person whose genome has been read |
| `stories/myth_motifs.csv`, `stories/myth_groups.csv` | 2,564 / 958 | a story motif / a people and the catastrophe stories they tell |

**Where the two meet**

| file | rows | what one row is |
|---|---|---|
| `places/key_sites_climate.csv` | 345 | one of 69 key sites in one of five climate maps |
| `places/dated_sites_climate.csv` | 6,235 | a dated site with modelled climate before, during and after |
| `animals/megafauna_dates.csv` (+ `_counts_500yr`, `_last_dates`) | 2,285 | one dated bone of a large mammal |
| `plants_and_prey/wild_ancestor_locations.csv` | 6,505 | a grid cell where a wild ancestor of a crop or herd animal lives today |
| `plants_and_prey/wild_ancestor_climate_ranges.csv` | 18 | a species and the climate it tolerates |
| `plants_and_prey/wild_ancestor_suitable_area.csv` | 320 | a species in a period: how much land suited it |

**What caused it? (case files)**

| file | rows | what one row is |
|---|---|---|
| `causes/meltwater_records.csv`, `causes/meltwater_series.csv` | 10 / 448 | a freshwater tracer in a sea-floor core off the St Lawrence or in the Beaufort Sea / one measurement |
| `causes/laacher_see_tree_rings.csv` (+ `_reference_curve`) | 151 | one radiocarbon measurement on a tree buried by the Laacher See eruption |
| `causes/hiawatha_crater_dates.csv` | 509 | one age measurement on a grain from the Hiawatha crater in Greenland |
| `causes/fire_charcoal_500yr.csv`, `causes/fire_sites.csv` | 271 / 304 | charcoal in lake mud, by area and 500 years / one charcoal record |
| `causes/arctic_edna_animals.csv` | 169 | one dated Arctic sediment sample and the animals whose DNA is in it |

**Single sites, up close**

| file | rows | what one row is |
|---|---|---|
| `dossiers/okuzini_bones.csv`, `dossiers/okuzini_by_layer.csv` | 6,386 / 89 | one animal bone from Okuzini Cave, Turkey / an animal group in one layer |
| `dossiers/abu_hureyra_levels.csv`, `dossiers/abu_hureyra_by_phase.csv` | 206 / 79 | an excavation level at Abu Hureyra, Syria, with counts of flint and obsidian |
| `dossiers/shubayqa_tool_use.csv`, `dossiers/shubayqa_by_phase.csv` | 1,054 / 8 | one stone tool from Shubayqa, Jordan, and how it was used |
| `dossiers/obsidian_links.csv`, `dossiers/obsidian_by_period.csv` | 284 / 11 | obsidian at one site from one volcano, with the distance it travelled |
| `dossiers/ancient_wolves.csv` | 17 | an ancient wolf with a sequenced genome |

**Testing an AI assistant**

| file | rows | what one row is |
|---|---|---|
| `ai_challenge/questions.csv` | 12 | a question where the quick answer is wrong, with a careless and a careful answer |

## How the tables join

| key | links |
|---|---|
| `region_id` | almost everything to `regions.csv` and to the two timeline tables |
| `bin_calBP` | `climate_100yr`, `sea_level_100yr`, `drowned_land_100yr`, `date_density_100yr`, `region_timeline_100yr` |
| `period` | every table that has ages |
| `site_id` | `radiocarbon_dates`, `dated_sites`, `dated_sites_climate` (S00001...); the 69 key sites use their own ids from `curated/sites.csv` |
| `record_id` | the three climate tables, and `local_record_id` in the timeline |
| `landscape_id` | the land-and-sea tables and `curated/drowned_landscapes.csv` |
| `species` | the three wild-ancestor tables |
| `motif_id` | `myth_motifs` and the AI-coding log |
| `source_id` | every table to `catalog/sources.csv` (citation, licence, link) |

## Investigations

Each of these crosses from an earth system to a human one, and each has a trap that the data will spring on anyone, human or AI, who is not careful.

1. **How do we know it happened, and where?** Plot five records from `climate_100yr.csv` on different continents. Which show the Younger Dryas, which show nothing, and which (Antarctica) go the other way? *Trap:* read `higher_value_means` first; for half the records "up" means colder or drier.
2. **Which thermometer do you trust?** For northern Europe compare `greenland_temp_C`, `regional_temp_C`, `pollen_july_temp_anomaly_C` and `local_climate_index` in the timeline. They disagree about the Younger Dryas. *Trap:* the regional reconstruction is smooth by construction; an abrupt event can vanish from an average.
3. **Did people leave?** In `date_density_100yr.csv` compare `density_index` with `constant_population_index` for `EUR_N`, `LEV_S`, `NAM_W` and `JAPAN`. *Trap:* a bump or dip also present in the constant-population curve was made by the radiocarbon calibration curve, not by people; and regions are dated because archaeologists dug there.
4. **Who stayed and who moved?** `region_period_summary.csv` gives the share of sites that carry on from one period to the next (about 78% in the northern Levant against about 25% in northern Europe across the start of the Younger Dryas). Use `dated_sites_climate.csv` to test whether sites facing a bigger modelled change were less likely to carry on. *Trap:* no date is not the same as no people.
5. **New tools for a new world?** Map `allerod` against `younger_dryas` sites and their `culture_group` in `europe_late_palaeolithic_sites.csv`, or count `point_group` by county in the American point table. *Trap:* styles are dated by assumption; the argument can become circular.
6. **Where did the giants go?** In `megafauna_dates.csv` compare extinct and surviving animals through time in North America and Europe. *Trap:* the last dated bone is never the last animal; rare animals appear to vanish early simply because they have few dates.
7. **How fast did the coast move?** Combine `sea_level_100yr.csv` with `drowned_land_100yr.csv` for Doggerland, Sundaland or the Persian Gulf. When was land lost fastest, and what did the Younger Dryas do to the rate? *Trap:* near old ice sheets the land itself rose and sank.
8. **Could the wild cereals cope?** `wild_ancestor_suitable_area.csv` suggests land suiting wild barley shrank by about a fifth in the Younger Dryas. Does that support the idea that scarcity pushed people toward cultivation? *Trap:* the habitat model uses three numbers and ignores carbon dioxide, which was a third lower than today.
9. **After the cold: how fast did farming spread?** Plot `cal_BP` against `distance_from_abu_hureyra_km` in `first_farming_sites.csv` and fit a line. *Trap:* a straight line hides the pauses at seas and mountains.
10. **Do stories remember?** About a third of the 958 peoples in `myth_groups.csv` tell a story with a flood motif. Is that more common near drowned coasts? *Trap:* peoples with more recorded stories have more of every motif; and stories cannot be dated.
11. **Which way did the water go?** Line up the freshwater signals in `causes/meltwater_series.csv` against the start of the cold. Both outlets freshen. Which came first? *Trap:* each core has its own clock, and the clocks can be 300 years out; the Beaufort ages were worked out from depth for this collection.
12. **Did the world burn?** If an impact set a continent alight, `causes/fire_charcoal_500yr.csv` should show it at 12,850. North America has a small bump inside a long rise. *Trap:* charcoal climbs through the whole period as forests return; compare the bump with the trend and count the sites.
13. **What was for dinner?** In `dossiers/okuzini_by_layer.csv`, wild sheep and goat fall from about 80% of named bones in the lower layers to under 60% at the top while deer rise. *Trap:* only the top four layers are dated on their own, and none dates to the Younger Dryas.

## Where AI was used to build these tables, and how to check it

Four free-text fields were too messy to use as they came: what was radiocarbon dated (2,541 different spellings), European culture names (1,062), American point type names (457) and 2,564 story summaries. Each label was sent separately to two AI "decision" models (one from OpenAI, one from Google), which chose from a fixed list and reported a confidence. Where they agreed the label was accepted; where they disagreed a third review decided. That review was done by Claude, the AI assistant that assembled the collection. **No human specialist has checked these labels.**

The affected columns are `material_group`, `culture_group`, `point_group` and the theme columns of `myth_motifs.csv`; the codebook marks each one. The original text is always kept beside the coded column. Everything needed for an audit is in `ai_coding/`: the exact question asked, every label, both models' answers and confidences, and how each was decided. See `ai_coding/README.md`.

A good first activity: take 30 labels at random, code them yourself, and work out how often you agree with each model and with the final label.

## Known limits

- **Coverage follows research, not people.** Europe, Japan and the USA are densely dated; Africa, South and East Asia hardly at all. A blank is usually "nobody looked".
- **One calibration curve everywhere.** Southern Hemisphere dates would be about 40 years younger with the proper curve. Marine and shell dates are kept but marked unusable, because they need local corrections.
- **Sites are matched by name and position**, so one site can appear under two `site_id`s when databases spell it differently, and North American sites in one source are deliberately moved to county centres.
- **Model maps are not measurements.** The climate maps are one model run sharpened to 18 km; ice-covered ground counts as very cold land.
- **The case files and dossiers hold less than their titles suggest.** Abu Hureyra has counts for 206 of 1,483 levels and no dates for its phases; Okuzini has no Younger Dryas layer; Shubayqa does not say how tools were chosen for study. Each table's note says what is missing.
- **Several teaching quantities were made here**, not published: the 100-year sea-level curve, the drowned-land areas, the habitat model, the date-density index and its constant-population comparison, and the approximate ages of the American point styles. Each says so in `tables.csv`.
- **Radiocarbon measures time, not cause.** Two curves that dip together are the beginning of an argument.

## Rebuilding

`python -I scripts/build/build_all.py` rebuilds every table from `raw/` and then runs 34 checks (`validate.py`). It needs Python 3.10+ with numpy, Pillow and openpyxl, plus h5py, xlrd and pandas for some tables (`scripts/build/requirements.txt`). The AI coding is not repeated on a rebuild; the saved answers are reused.

## Credit

Every table lists its sources in `tables.csv`; full citations and licences are in `catalog/sources.csv`. Some sources carry non-commercial or share-alike terms (the climate maps are CC BY-NC-SA), and a few state no licence, so check before publishing anything derived from them.
