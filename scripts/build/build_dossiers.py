"""Human-scale dossiers: single sites and networks, one row per bone, level, tool or link.

  1. Okuzini Cave (Turkey): every identified animal bone, and counts per layer
  2. Abu Hureyra (Syria): chipped stone counted per excavation level, and per phase
  3. Shubayqa 1 and 6 (Jordan): what each stone tool was used for, and a summary per phase
  4. Obsidian exchange (Near East): which volcano each site's obsidian came from, and how far
  5. Ancient wolves: sample list for 20,000-8,000 years ago

Nothing here is filled in from memory. Values come from the raw files; the few added
columns (everyday animal names, plain-language tool motions, distances, cal BP ages
from BC years) are listed in each table's notes.

Run:  python -I scripts/build/build_dossiers.py     (needs openpyxl)
"""
import csv
import io
import math
import statistics
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.stdout.reconfigure(encoding="ascii", errors="replace")
import openpyxl  # noqa: E402

from common import RAW, ascii_name, num, period_of, read_csv, region_of, write_table  # noqa: E402

A = ascii_name


def bp(bce):
    """Calendar year BC/BCE (positive number) to cal BP (years before AD 1950)."""
    return None if bce is None else int(round(bce + 1950))


def pct(part, whole, nd=1):
    return round(100.0 * part / whole, nd) if whole else None


# ---------------------------------------------------------------- 1. Okuzini Cave
ROMAN = {"I": 1, "V": 5, "X": 10}
# taxon as written by the analyst -> (animal group, everyday name). The everyday names are added here.
OKUZINI_TAXA = {
    "Ovis/Capra": ("sheep and goat (wild)", "wild sheep or wild goat (not told apart)"),
    "Ovis orientalis": ("sheep and goat (wild)", "wild sheep"),
    "Capra aegagrus": ("sheep and goat (wild)", "wild goat"),
    "Dama dama": ("deer", "fallow deer"),
    "Capreolus capreolus": ("deer", "roe deer"),
    "Cervus elaphus": ("deer", "red deer"),
    "Sus scrofa": ("wild boar", "wild boar"),
    "Lepus europaeus": ("hare", "brown hare"),
    "Medium artiodactyl": ("medium hoofed mammal (not identified further)", "hoofed mammal the size of a sheep, goat or deer"),
    "Small mammal (rabbit size)": ("small mammal (not identified further)", "rabbit-sized mammal"),
    "Medium bird": ("bird", "medium-sized bird"), "Large bird": ("bird", "large bird"), "Small bird": ("bird", "small bird"),
    "Alectoris chukar": ("bird", "chukar partridge"), "Anatidae": ("bird", "duck or goose family"),
    "Accipitridae": ("bird", "hawk or eagle family"),
    "Rodent": ("rodent", "rodent"), "Sciurid": ("rodent", "squirrel family"), "Citellus citellus": ("rodent", "ground squirrel"),
    "Arvicolid": ("rodent", "vole"), "Cricetus cricetus": ("rodent", "hamster"), "Hystricid": ("rodent", "porcupine family"),
    "Vulpes vulpes": ("carnivore", "red fox"), "Small carnivore": ("carnivore", "small carnivore"),
    "Martes martes": ("carnivore", "pine marten"), "Felis silvestris": ("carnivore", "wildcat"),
    "Canis lupus": ("carnivore", "wolf"), "Lynx lynx": ("carnivore", "lynx"),
    "Testudo graeca": ("tortoise", "spur-thighed tortoise"),
    "Bufonid": ("frog, toad or lizard", "toad"), "Ranid": ("frog, toad or lizard", "frog"),
    "Anoura": ("frog, toad or lizard", "frog or toad"), "Lacertid": ("frog, toad or lizard", "lizard"),
}
UNSPECIFIC = {"medium hoofed mammal (not identified further)", "small mammal (not identified further)"}
BODY_RULES = [  # first match wins, tested against the anatomical label
    ("head (skull, jaw, teeth, horn or antler)", ("tooth", "mandible", "cranium", "maxilla", "hyoid", "antler", "horn")),
    ("shell", ("carapace", "plastron")),
    ("backbone and ribs", ("vertebra", "rib", "sternum", "sacrum", "urostyle")),
    ("front leg or wing", ("scapula", "humerus", "radius", "ulna", "coracoid", "furcula", "carpometacarpus")),
    ("back leg", ("innominate", "femur", "tibi", "patella", "fibula")),
    ("foot (ankle, wrist and toe bones)", ("phalanx", "metatars", "metacarp", "metapodium", "sesamoid", "talus", "calcaneus", "tarsal", "carpal",
                                           "centroquartal", "scaphoid", "lunate", "triquetral", "pisiform", "navicular", "digit")),
]


def roman_depth(unit):
    """'VII' -> 7, 'III-IV' -> 3.5, 'VII/VIII' -> 7.5 so that units sort from top to bottom."""
    def one(s):
        total, prev = 0, 0
        for ch in reversed(s):
            v = ROMAN[ch]
            total += -v if v < prev else v
            prev = max(prev, v)
        return total
    parts = [one(p) for p in unit.replace("/", "-").split("-")]
    return sum(parts) / len(parts)


def body_region(label):
    if label == "bone":
        return "not identified to a body part"
    for name, keys in BODY_RULES:
        if any(k in label for k in keys):
            return name
    return "other"


def okuzini():
    raw = read_csv(RAW / "HU10_okuzini_cave_fauna/okuzini_cave_zooarchaeology.csv")
    whole = (min(num(r["Early Date (BCE/CE)"]) for r in raw), max(num(r["Late Date (BCE/CE)"]) for r in raw))  # widest range in the file
    rows, unmapped = [], Counter()
    for r in raw:
        unit = r["Context (3)"].strip()
        early, late = num(r["Early Date (BCE/CE)"]), num(r["Late Date (BCE/CE)"])
        own = (early, late) != whole                    # units that only repeat the whole-cave range are not dated one by one
        older, younger = bp(-early), bp(-late)
        taxon = A(r["Taxonomic Id"])
        if taxon not in OKUZINI_TAXA:
            unmapped[taxon] += 1
        group, common = OKUZINI_TAXA.get(taxon, ("other", ""))
        sq = A(r["Context (4)"]).replace("Square ", "")
        part = A(r["Has anatomical identification [Label]"])
        na = lambda v: "" if v in ("Not applicable", "Nonidentified") else v.lower()   # noqa: E731
        rows.append(dict(
            label=A(r["Label"]), unit=unit, unit_depth_order=roman_depth(unit), horizon=A(r["Archaeological Horizon"]),
            square=sq[:-1] + sq[-1:].lower(), date_early_BCE=int(-early), date_late_BCE=int(-late), older_calBP=older, younger_calBP=younger,
            date_scope="this unit" if own else "whole cave sequence only", period=period_of((older + younger) / 2) if own else "",
            taxon_as_written=taxon, taxon_linked_name=A(r["Has Biological Taxonomy [Label]"]), animal_group=group, common_name=common,
            body_part=A(r["Osteo Id"]), body_part_plain=part, body_region=body_region(part), side=na(A(r["Symmetry"])),
            n_fragments=num(r["Number Of Fragments"]), growth_end_near_body=na(A(r["Fusion Proximal"])), growth_end_far_from_body=na(A(r["Fusion Distal"])),
            sex=A(r["Sex"]).lower() if r["Sex"] in ("Male", "Female", "Possibly female") else "", record_uri=A(r["URI"])))
    rows.sort(key=lambda r: (r["unit_depth_order"], r["square"], r["label"]))
    for i, r in enumerate(rows):
        r["bone_id"] = f"OKZ{i + 1:04d}"
    if unmapped:
        print("  WARNING unmapped Okuzini taxa:", dict(unmapped))

    write_table("dossiers/okuzini_bones.csv", [
        ("bone_id", "Row identifier made here (OKZ0001 is in the top unit)", ""),
        ("label", "The excavators' bag label: grid square, digging level and a running number. A few labels are used twice", ""),
        ("unit", "Geological unit (layer) the bone came from, as a Roman numeral. Unit II is near the top of the cave fill and XII is the deepest. III-IV and VII/VIII mean the bone is from the boundary of two units", ""),
        ("unit_depth_order", "The Roman numeral as a number so the units sort from top (2) to bottom (12); boundary units get a half step. Bigger number = deeper = older", ""),
        ("horizon", "The excavators' thin digging level inside the unit, as written. Numbers rise with depth. The value 1213 is copied as it stands in the file", ""),
        ("square", "Grid square of the excavation", ""),
        ("date_early_BCE", "Start of the date range the file gives for this bone's unit", "years BC"),
        ("date_late_BCE", "End of that date range", "years BC"),
        ("older_calBP", "Start of the range in years before present (BC year + 1950)", "cal BP"),
        ("younger_calBP", "End of the range in years before present", "cal BP"),
        ("date_scope", "'this unit' if the file gives the unit its own dates (units II, III, III-IV, IV). 'whole cave sequence only' if the file just repeats the range for the whole cave (units V to XII): those units are NOT dated one by one", ""),
        ("period", "Named climate period of the middle of the date range, only where the unit has its own dates", ""),
        ("taxon_as_written", "The animal as the bone specialist recorded it (scientific name or size class)", ""),
        ("taxon_linked_name", "The standard name the archive linked it to", ""),
        ("animal_group", "A simple group added here: sheep and goat (wild), deer, wild boar, hare, bird, rodent, carnivore, tortoise, frog/toad/lizard, or one of two 'not identified further' size classes", ""),
        ("common_name", "Everyday name, added here from the scientific name", ""),
        ("body_part", "Bone or tooth as the specialist recorded it (anatomical terms, some in Latin)", ""),
        ("body_part_plain", "The same body part in the archive's standard English wording", ""),
        ("body_region", "Broad part of the body, grouped here: head, backbone and ribs, front leg or wing, back leg, foot, shell", ""),
        ("side", "left, right or central, where it could be told", ""),
        ("n_fragments", "Number of pieces counted under this record (usually 1)", "count", 0),
        ("growth_end_near_body", "Whether the growth cap at the end of the bone nearer the body had fused: fused = adult, unfused = young animal. Blank if it could not be seen", ""),
        ("growth_end_far_from_body", "The same for the end further from the body", ""),
        ("sex", "male or female, in the few cases it could be told", ""),
        ("record_uri", "Web address of the original record in the Open Context archive", ""),
    ], rows, "Okuzini Cave, Turkey: every identified animal bone",
        "One row per recorded bone or tooth from a cave in southwest Turkey that hunters used again and again between about 19,800 and 12,900 years ago. "
        "Use it to ask what people hunted and which parts of the animal they brought back.", ["HU10"],
        "The file has no columns for burning or cut marks, so those flags are absent. Only units II to IV carry their own dates in the file (about 14,450 to 13,650 cal BP, "
        "inside the warm Bolling-Allerod); units V to XII lie below them, so they should be older, but the file only gives them the range for the whole cave. "
        "None of these bones is dated to the Younger Dryas itself. animal_group, common_name, body_region and unit_depth_order were added here. "
        "A bone count is not a count of animals: one animal can leave many bones, and small fragile bones survive less often.")

    tot = Counter(r["unit"] for r in rows)
    named = Counter(r["unit"] for r in rows if r["animal_group"] not in UNSPECIFIC)
    first = {}
    for r in rows:
        first.setdefault(r["unit"], r)
    cnt, frag = Counter(), Counter()
    for r in rows:
        cnt[(r["unit"], r["animal_group"])] += 1
        frag[(r["unit"], r["animal_group"])] += r["n_fragments"] or 0
    lay = []
    for (unit, group), n in sorted(cnt.items(), key=lambda kv: (first[kv[0][0]]["unit_depth_order"], -kv[1])):
        f = first[unit]
        lay.append(dict(unit=unit, unit_depth_order=f["unit_depth_order"], older_calBP=f["older_calBP"], younger_calBP=f["younger_calBP"],
                        date_scope=f["date_scope"], period=f["period"], animal_group=group, n_bones=n, n_fragments=frag[(unit, group)],
                        unit_total_bones=tot[unit], share_of_unit_pct=pct(n, tot[unit]),
                        share_of_named_pct=None if group in UNSPECIFIC else pct(n, named[unit]),
                        small_sample="yes" if tot[unit] < 100 else "no"))
    write_table("dossiers/okuzini_by_layer.csv", [
        ("unit", "Geological unit (layer), Roman numeral. II is near the top, XII the deepest", ""),
        ("unit_depth_order", "The unit as a number for sorting: bigger = deeper = older", ""),
        ("older_calBP", "Start of the date range the file gives for the unit", "cal BP"), ("younger_calBP", "End of that range", "cal BP"),
        ("date_scope", "'this unit' if the unit has its own dates; 'whole cave sequence only' if the file just repeats the range for the whole cave", ""),
        ("period", "Named climate period, only where the unit has its own dates", ""),
        ("animal_group", "Simple animal group (see okuzini_bones.csv)", ""),
        ("n_bones", "Bone records of this group in this unit", "count"), ("n_fragments", "Pieces counted under those records", "count", 0),
        ("unit_total_bones", "All bone records in the unit", "count"),
        ("share_of_unit_pct", "n_bones as a share of all bone records in the unit", "percent", 1),
        ("share_of_named_pct", "n_bones as a share of the bones that could be put in a named animal group (leaves out the two 'not identified further' size classes). Blank for those two classes", "percent", 1),
        ("small_sample", "yes if the unit has fewer than 100 bones: its percentages can swing a lot by chance", ""),
    ], lay, "Okuzini Cave: animal groups per layer",
        "Counts and shares of each animal group in each geological unit, from the top of the cave fill (II) to the bottom (XII). "
        "Follow one group down the table to see whether the hunters' prey changed through time.", ["HU10"],
        "A group that is missing from a unit had no bones there. Units are in stratigraphic order (deeper = older); only II to IV have their own dates. "
        "Units III, III-IV, V and X have fewer than 100 bones each.")
    sg = {u: pct(cnt[(u, "sheep and goat (wild)")], named[u]) for u in tot}
    dr = {u: pct(cnt[(u, "deer")], named[u]) for u in tot}
    print("  Okuzini units (total, sheep+goat % of named, deer % of named):",
          [(u, tot[u], sg[u], dr[u]) for u in sorted(tot, key=roman_depth)])
    return rows


# ---------------------------------------------------------------- 2. Abu Hureyra
def multi(v):
    """Sum a cell that may hold several numbers joined by ';' (one per count sheet). Blank -> None."""
    v = (v or "").strip()
    if not v:
        return None
    try:
        return sum(float(x) for x in v.split(";") if x.strip())
    except ValueError:
        return None


# output column -> source columns ('<name>, Total Count'). All are counts of OBSIDIAN pieces (see notes).
AH_TYPES = [
    ("obs_blades", ["Blades"]), ("obs_knives", ["Blade And Flake Knives"]), ("obs_retouched", ["Retouched Blades", "Retouched Flakes"]),
    ("obs_notched", ["Notched"]), ("obs_arrowheads", ["Arrowheads"]), ("obs_scrapers", ["End Scrapers On Blades", "Flake Scrapers"]),
    ("obs_flakes_chips", ["Flakes", "Chips", "Splintered Pieces"]), ("obs_cores", ["Cores", "Core Tablets", "Crested Blades"]),
]
AH_ZERO = ["Sickle Blades", "Borers", "Burins", "Points", "Composite", "Denticulated", "Choppers", "Hammers", "Firestones"]


def abu_hureyra():
    raw = read_csv(RAW / "HU39_abu_hureyra_archive/abu_hureyra_excavation_records.csv")
    units = [r for r in raw if r["item category"] == "Excavation Unit"]
    bags = defaultdict(list)
    for r in raw:
        if r["item category"] == "Bulk Lithic":
            bags[r["context label"]].append(r)
    zero_check = sum((multi(r[f"{t}, Total Count"]) or 0) for r in raw for t in AH_ZERO)
    rows, bad_sum, typed_cmp = [], 0, Counter()
    for u in units:
        flint, chipped = multi(u["Total Flint Count"]), multi(u["Total Chipped Stone Count"])
        if flint is None:
            continue
        obs = multi(u["Total Obsidian Count"])
        if obs is None:
            obs = chipped - flint                       # blank obsidian cell: the two totals are equal, so 0
        if abs(flint + obs - chipped) > 0.5:
            bad_sum += 1
        mine = bags[u["context label"] + "/" + u["label"]]
        typed = {name: sum((multi(x[f"{t}, Total Count"]) or 0) for x in [u] + mine for t in src) for name, src in AH_TYPES}
        ttot = sum(typed.values())
        typed_cmp["equal" if ttot == obs else ("fewer typed" if ttot < obs else "more typed")] += 1
        ph = A(u["Phase"])
        rows.append(dict(
            trench=u["Trench"], level_number=int(u["Level Number"]), level_as_dug=A(u["Level as dug"]), phase=ph,
            phase_number=int(ph) if ph.isdigit() else None, level_type=A(u["Level Classification"]), level_description=A(u["Level description"]),
            indoors_or_outdoors=A(u["Indoors or outdoors"]).lower(), total_flint=flint, total_obsidian=obs, total_chipped_stone=chipped,
            obsidian_pct=pct(obs, chipped, 2), n_count_sheets=len([s for s in u["Data provenance sheet"].split(";") if s.strip()]),
            n_flint_bags=len(mine), obs_typed_total=ttot, **typed))
    rows.sort(key=lambda r: (r["trench"], r["phase_number"] if r["phase_number"] is not None else 99, r["level_number"]))
    for r in rows:
        r["level_id"] = f"AH-{r['trench']}-{r['level_number']:03d}"
    print(f"  Abu Hureyra: {len(units)} excavation units in file, {len(rows)} with counts; flint+obsidian != chipped in {bad_sum}; "
          f"typed obsidian vs obsidian total: {dict(typed_cmp)}; tool types recorded as 0 everywhere sum to {zero_check}")

    tcols = [
        ("obs_blades", "Obsidian blades (long narrow flakes) with no further shaping", "count", 0),
        ("obs_knives", "Obsidian 'blade and flake knives'", "count", 0),
        ("obs_retouched", "Obsidian blades or flakes with a reworked (retouched) edge", "count", 0),
        ("obs_notched", "Obsidian pieces with a notch chipped into the edge", "count", 0),
        ("obs_arrowheads", "Obsidian arrowheads", "count", 0),
        ("obs_scrapers", "Obsidian scrapers (end scrapers on blades plus flake scrapers)", "count", 0),
        ("obs_flakes_chips", "Obsidian flakes, chips and splintered pieces: waste from working the stone", "count", 0),
        ("obs_cores", "Obsidian cores and core-trimming pieces (cores, core tablets, crested blades): evidence that obsidian was worked on the spot", "count", 0),
        ("obs_typed_total", "Sum of the eight obs_ columns. Equal to total_obsidian in 172 of the 206 levels; a few fewer in 33 (not every piece was sorted by type) and a few more in one", "count", 0),
    ]
    write_table("dossiers/abu_hureyra_levels.csv", [
        ("level_id", "Row identifier made here: AH, trench letter, level number", ""),
        ("trench", "Excavation trench (B, D, E or G: the only trenches with stone counts in this file)", ""),
        ("level_number", "Level number given by the excavators. Within a trench, low numbers are near the surface and high numbers are deep", ""),
        ("level_as_dug", "The label used in the field (year/number)", ""),
        ("phase", "The excavators' building phase for this level, as written. Phases are numbered separately in each trench, from 1 at the bottom (oldest) upward. The file does not give dates for phases", ""),
        ("phase_number", "The phase as a number; blank if the level is assigned to more than one phase", ""),
        ("level_type", "What kind of deposit it was: floor, pit, hearth, mudbrick wall, burial, occupation debris and so on", ""),
        ("level_description", "The excavators' short description", ""),
        ("indoors_or_outdoors", "Whether the level was inside a building or outside; blank if not recorded", ""),
        ("total_flint", "Pieces of chipped flint counted from this level (tools and waste together)", "count", 0),
        ("total_obsidian", "Pieces of obsidian (volcanic glass brought from far away) counted from this level", "count", 0),
        ("total_chipped_stone", "Flint plus obsidian", "count", 0),
        ("obsidian_pct", "Obsidian as a share of all chipped stone", "percent", 2),
        ("n_count_sheets", "How many count sheets in the archive were added together for this level", "count"),
        ("n_flint_bags", "How many finds bags from this level are listed in the archive", "count"),
    ] + tcols, rows, "Abu Hureyra, Syria: chipped stone counted per excavation level",
        "One row per excavation level that has stone counts (206 of the 1,483 levels in the archive). "
        "Use it to compare how much flint and imported obsidian turned up in different kinds of deposit, indoors and outdoors, and from phase to phase.", ["HU39"],
        "IMPORTANT LIMITS. (1) In this export the tool-type columns count OBSIDIAN pieces only; flint, which is 98% of the stone, is given only as a total, so there are no counts of flint arrowheads, "
        "sickle blades or scrapers here. Sickle blades, borers, burins, points, composite tools, denticulates, choppers, hammers and firestones are recorded as 0 for obsidian in every level and are left out. "
        "(2) The file gives each level a phase number but does not say what the phases mean or how old they are; the only clue in the file is that Trench E "
        "'was the only trench which yielded evidence for the Abu Hureyra 1 (Epipalaeolithic) settlement' and that the whole site spans about 11,000-5,000 BC. No dates were invented. "
        "(3) Phase 5 in one trench is not the same as phase 5 in another. (4) Counts depend on how much soil was dug and sieved, which the file does not record. "
        "Where a level had several count sheets the numbers were added.")

    # per trench and phase, including phases that have no counted levels
    all_levels = Counter((u["Trench"], A(u["Phase"])) for u in units)
    grp = defaultdict(list)
    for r in rows:
        grp[(r["trench"], r["phase"])].append(r)
    ph_rows = []
    for (trench, ph), n_all in all_levels.items():
        g = grp.get((trench, ph), [])
        d = dict(trench=trench, phase=ph, phase_number=int(ph) if ph.isdigit() else None, n_levels_in_archive=n_all, n_levels_with_counts=len(g))
        if g:
            s = lambda k: sum(r[k] for r in g)   # noqa: E731
            d.update(n_indoors=sum(r["indoors_or_outdoors"] == "indoors" for r in g), n_outdoors=sum(r["indoors_or_outdoors"] == "outdoors" for r in g),
                     total_flint=s("total_flint"), total_obsidian=s("total_obsidian"), total_chipped_stone=s("total_chipped_stone"),
                     obsidian_pct=pct(s("total_obsidian"), s("total_chipped_stone"), 2), obs_typed_total=s("obs_typed_total"),
                     **{name: s(name) for name, _ in AH_TYPES})
            if s("obs_typed_total"):
                d.update(obs_blades_share_pct=pct(s("obs_blades"), s("obs_typed_total")),
                         obs_tools_share_pct=pct(s("obs_knives") + s("obs_retouched") + s("obs_notched") + s("obs_arrowheads") + s("obs_scrapers"), s("obs_typed_total")),
                         obs_waste_share_pct=pct(s("obs_flakes_chips") + s("obs_cores"), s("obs_typed_total")))
        ph_rows.append(d)
    ph_rows.sort(key=lambda d: (d["trench"], d["phase_number"] if d["phase_number"] is not None else 99, d["phase"]))
    write_table("dossiers/abu_hureyra_by_phase.csv", [
        ("trench", "Excavation trench", ""),
        ("phase", "The excavators' phase, as written. Numbered separately in each trench, 1 = lowest and oldest. 'a; b' means levels shared between phases; 'subsoil' is the natural ground below the site; blank means no phase was given", ""),
        ("phase_number", "The phase as a number; blank if not a single phase", ""),
        ("n_levels_in_archive", "All excavation levels recorded for this trench and phase", "count"),
        ("n_levels_with_counts", "How many of them have stone counts in the file. If 0, the count columns are blank", "count"),
        ("n_indoors", "Counted levels that were inside buildings", "count"), ("n_outdoors", "Counted levels that were outside", "count"),
        ("total_flint", "Chipped flint pieces in the counted levels", "count", 0), ("total_obsidian", "Obsidian pieces in the counted levels", "count", 0),
        ("total_chipped_stone", "Flint plus obsidian", "count", 0), ("obsidian_pct", "Obsidian as a share of all chipped stone", "percent", 2),
    ] + tcols + [
        ("obs_blades_share_pct", "Plain blades as a share of the obsidian pieces sorted by type", "percent", 1),
        ("obs_tools_share_pct", "Shaped tools (knives, retouched pieces, notched pieces, arrowheads, scrapers) as a share of the obsidian pieces sorted by type", "percent", 1),
        ("obs_waste_share_pct", "Working waste (flakes, chips, cores and core trimmings) as a share of the obsidian pieces sorted by type", "percent", 1),
    ], ph_rows, "Abu Hureyra: chipped stone per trench and phase",
        "Totals for each phase of each trench, with how many levels were dug and how many were counted. Shows how unevenly the counts cover the site.", ["HU39"],
        "The file does not date the phases and does not say how phases in different trenches match up, so compare phases within one trench only. "
        "Tool-type columns are obsidian only (see abu_hureyra_levels.csv). Shares based on a handful of pieces mean little: check obs_typed_total first.")
    print("  Abu Hureyra totals: flint", sum(r["total_flint"] for r in rows), "obsidian", sum(r["total_obsidian"] for r in rows),
          "| Trench E by phase (levels counted, flint, obsidian %):",
          [(d["phase"], d["n_levels_with_counts"], d.get("total_flint"), d.get("obsidian_pct")) for d in ph_rows if d["trench"] == "E" and d["n_levels_with_counts"]])
    return rows, ph_rows


# ---------------------------------------------------------------- 3. Shubayqa
def pipe_table(path):
    """Read one of the '| a | b |' text tables into a list of dicts."""
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    cells = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in lines if ln.startswith("|")]
    return [dict(zip(cells[0], r)) for r in cells[1:] if len(r) == len(cells[0])]


SHUB_SITE = {"Shub1": "Shubayqa 1", "Shub6": "Shubayqa 6"}
SHUB_ORDER = {"Early Natufian": 1, "Late Natufian": 2, "Final Natufian": 3, "Final Natufian/EPPNA": 4, "EPPNA": 5, "MPPNA": 6, "LPPNA": 7}
MOTION_PLAIN = {
    "Longitudinal": "cutting or sawing (edge moved along its own length)", "Transversal": "scraping or shaving (edge moved sideways across the material)",
    "Rotational": "drilling or boring (tool twisted)", "Projectile": "tip of a thrown or shot weapon", "Piercing": "piercing (pushed straight in)",
    "Whittling": "whittling (shaving off slivers)", "Multiple": "more than one motion (see second_motions)",
    "Undetermined": "could not be worked out", "Unused": "no traces of use",
}


def shubayqa():
    d = RAW / "HU29_shubayqa_stone_tool_wear"
    final = pipe_table(d / "Shubayqa 1 and 6 - Final interpretation.txt")
    gloss = {r["MW_id"]: r["gloss"] for r in pipe_table(d / "Article 5 - Climate resilience.txt")}
    rows = []
    for r in final:
        motion, hard = A(r["use_motion"]), A(r["contact_material"])
        if motion == "Unused":
            status = "no traces of use"
        elif motion == "Undetermined":
            status = "use not worked out"
        elif hard in ("Undetermined", ""):
            status = "motion worked out, material not"
        else:
            status = "motion and material hardness worked out"
        micro = A(r["microlith_type"])
        rows.append(dict(
            tool_id=int(r["artefact_id"]), site=SHUB_SITE.get(r["site"], A(r["site"])), culture=A(r["cultural"]), culture_order=SHUB_ORDER.get(A(r["cultural"])),
            phase_or_space=A(r["phase"]), context=A(r["context"]), context_type=A(r["context_type"]).lower(), raw_material=A(r["raw_material"]).lower(),
            blank_type=A(r["blank_type"]).lower(), tool_type=A(r["artefact_type"]), microlith_type="" if micro == "N/A" else micro.lower(),
            preservation=A(r["state_of_preservation"]).lower(), use_motion=motion.lower(), use_motion_plain=MOTION_PLAIN.get(motion, ""),
            second_motions=A(r["multiple_motions"]).strip("; ").lower(), contact_hardness="" if hard == "Unused" else hard.lower(),
            plant_gloss=A(gloss.get(r["artefact_id"], "")).lower(), recycled_or_resharpened=A(r["recycled_resharpene"]).lower(), result=status))
    rows.sort(key=lambda r: (r["culture_order"] or 99, r["site"], r["tool_id"]))
    write_table("dossiers/shubayqa_tool_use.csv", [
        ("tool_id", "The analyst's number for the stone tool", ""),
        ("site", "Shubayqa 1 or Shubayqa 6: two neighbouring sites in the Black Desert of Jordan", ""),
        ("culture", "The cultural period the tool's layer is assigned to, as written: Early, Late and Final Natufian (hunter-gatherers), then EPPNA, MPPNA and LPPNA (the excavators' labels for stages of the Pre-Pottery Neolithic A, the first farmers' period). 'Mixed' = layers that mix periods", ""),
        ("culture_order", "1 (oldest) to 7 (youngest), following the names of the periods. Blank for Mixed. An ordering only: the files give no dates", ""),
        ("phase_or_space", "The excavators' phase number (Shubayqa 1) or building space (Shubayqa 6, 'Sp'), as written", ""),
        ("context", "Number of the excavated deposit the tool came from", ""),
        ("context_type", "Kind of deposit: occupation layer, midden (rubbish heap), hearth, ash layer and so on", ""),
        ("raw_material", "flint, chalcedony or obsidian", ""),
        ("blank_type", "The kind of stone flake the tool was made on (blade, bladelet = small blade, flake, lunate = crescent-shaped piece...)", ""),
        ("tool_type", "The archaeologists' name for the tool's shape. A name describes shape, not proven use: that is what the microscope study tests", ""),
        ("microlith_type", "For very small tools (microliths): geometric or non-geometric shape. Blank for other tools", ""),
        ("preservation", "complete or broken", ""),
        ("use_motion", "How the tool was moved in use, judged from microscopic wear: longitudinal, transversal, rotational, projectile, piercing, whittling, multiple, undetermined or unused", ""),
        ("use_motion_plain", "The same in everyday words (wording added here)", ""),
        ("second_motions", "The motions involved when use_motion is 'multiple'", ""),
        ("contact_hardness", "How hard the worked material was: soft (such as meat or fresh hide), soft-medium, medium (such as wood or plants), hard (such as bone, antler or stone), or undetermined. Blank for unused tools. The files give hardness only, not the exact material; the examples in brackets are general guidance, not from the files", ""),
        ("plant_gloss", "yes if the edge has the bright 'sickle gloss' left by cutting plant stems such as cereals or reeds; no if not; blank if the tool is not in the file that records gloss", ""),
        ("recycled_or_resharpened", "yes if the tool was re-shaped or re-sharpened after first use", ""),
        ("result", "How far the microscope study got for this tool (summary made here from the two columns above)", ""),
    ], rows, "Shubayqa, Jordan: what each stone tool was used for",
        "One row per stone tool studied under the microscope for traces of use, from Natufian hunter-gatherer layers and early Neolithic layers. "
        "Use it to ask whether people did different jobs with their tools before and after the Younger Dryas.", ["HU29"],
        "Built from the 'Final interpretation' table; plant_gloss is joined from the 'Climate resilience' table by tool number. The files contain NO dates and NO confidence score: "
        "the 'undetermined' values are the analyst's own statement of doubt. The files also do not say how tools were chosen for study, so the mix of tool types may partly reflect the analyst's choices "
        "rather than what people made. For rough timing, curated/sites.csv describes Shubayqa 1 as occupied between about 14,600 and 11,600 cal BP, but it does not date these tool groups one by one.")

    grp = defaultdict(list)
    for r in rows:
        grp[(r["site"], r["culture"])].append(r)
    summ = []
    for (site, cult), g in grp.items():
        mot = Counter(r["use_motion"] for r in g)
        hard = Counter(r["contact_hardness"] for r in g)
        typ = Counter(r["tool_type"] for r in g)
        n = len(g)
        known = n - mot["undetermined"] - mot["unused"]
        hk = hard["soft"] + hard["soft-medium"] + hard["medium"] + hard["hard"]
        summ.append(dict(
            site=site, culture=cult, culture_order=SHUB_ORDER.get(cult), n_tools=n, n_use_worked_out=known,
            cutting_pct=pct(mot["longitudinal"], known), scraping_pct=pct(mot["transversal"], known), drilling_pct=pct(mot["rotational"], known),
            projectile_pct=pct(mot["projectile"], known), other_motion_pct=pct(mot["piercing"] + mot["whittling"] + mot["multiple"], known),
            n_undetermined=mot["undetermined"], n_unused=mot["unused"], n_hardness_worked_out=hk,
            soft_pct=pct(hard["soft"], hk), soft_medium_pct=pct(hard["soft-medium"], hk), medium_pct=pct(hard["medium"], hk), hard_pct=pct(hard["hard"], hk),
            n_plant_gloss=sum(r["plant_gloss"] == "yes" for r in g), n_checked_for_gloss=sum(r["plant_gloss"] != "" for r in g),
            n_sickles=typ["Sickle"], n_borers=typ["Borer"], n_lunates=typ["Lunate"] + typ["Helwan lunate"], n_el_khiam_points=typ["El-Khiam"],
            most_common_tool_type=typ.most_common(1)[0][0]))
    summ.sort(key=lambda r: (r["culture_order"] or 99, r["site"]))
    write_table("dossiers/shubayqa_by_phase.csv", [
        ("site", "Shubayqa 1 or Shubayqa 6", ""), ("culture", "Cultural period as written (see shubayqa_tool_use.csv)", ""),
        ("culture_order", "1 (oldest) to 7 (youngest), from the period names; blank for Mixed. The files give no dates", ""),
        ("n_tools", "Tools studied from this period", "count"),
        ("n_use_worked_out", "Tools whose motion of use could be worked out (leaves out 'undetermined' and 'unused'). The five percentages that follow are shares of this number", "count"),
        ("cutting_pct", "Used with a cutting or sawing motion (longitudinal)", "percent", 1), ("scraping_pct", "Used with a scraping motion (transversal)", "percent", 1),
        ("drilling_pct", "Used for drilling or boring (rotational)", "percent", 1), ("projectile_pct", "Used as weapon tips (projectile)", "percent", 1),
        ("other_motion_pct", "Piercing, whittling or several motions", "percent", 1),
        ("n_undetermined", "Tools whose use could not be worked out", "count"), ("n_unused", "Tools with no traces of use", "count"),
        ("n_hardness_worked_out", "Tools where the hardness of the worked material could be judged. The four percentages that follow are shares of this number", "count"),
        ("soft_pct", "Worked a soft material", "percent", 1), ("soft_medium_pct", "Worked a soft-to-medium material", "percent", 1),
        ("medium_pct", "Worked a medium-hard material", "percent", 1), ("hard_pct", "Worked a hard material", "percent", 1),
        ("n_plant_gloss", "Tools with plant-cutting gloss", "count"), ("n_checked_for_gloss", "Tools for which gloss was recorded yes or no", "count"),
        ("n_sickles", "Tools the archaeologists classed as sickle pieces", "count"), ("n_borers", "Tools classed as borers", "count"),
        ("n_lunates", "Crescent-shaped microliths (lunates, including Helwan lunates)", "count"), ("n_el_khiam_points", "El-Khiam points (small notched arrowheads)", "count"),
        ("most_common_tool_type", "The most frequent tool type in the sample", ""),
    ], summ, "Shubayqa: tool use summarised per period",
        "One row per site and cultural period: how the studied tools were used and how hard the worked materials were.", ["HU29"],
        "Percentages leave out tools whose use could not be worked out. Periods with few tools (Final Natufian, MPPNA) give shaky percentages. "
        "The tools were chosen by the analyst, so differences between periods can reflect what was picked for study as well as what people did.")
    print("  Shubayqa by period (n, worked out, cutting%, scraping%, drilling%, projectile%, hard%):",
          [(s["culture"], s["n_tools"], s["n_use_worked_out"], s["cutting_pct"], s["scraping_pct"], s["drilling_pct"], s["projectile_pct"], s["hard_pct"]) for s in summ])
    return rows, summ


# ---------------------------------------------------------------- 4. Obsidian exchange
OBS_ZIP = RAW / "HU35_near_east_obsidian_sourcing/DObsiSS-v2.0.zip"
# column in the database -> name(s) in its own list of source coordinates. Two names = the chemistry cannot tell them apart.
OBS_SOURCE_POINT = {
    "Agicol": ["Agicol"], "Gollu Dag East": ["Gollu Dag"], "Gollu Dag West": ["Gollu Dag"], "Nenezi Dag": ["Nenezi Dag"], "Hasan Dag": ["Hasan Dag"],
    "Pasinler": ["Pasinler"], "Sarikamis": ["Sarikamis"], "Bingol B": ["Bingol B"], "Nemrut Dag / Bingol A": ["Nemrut Dag", "Bingol A"],
    "Meydan Dag": ["Meydan Dag"], "Tendurek Dag": ["Tendurek Dag"], "Suphan Dag": ["Suphan Dag"], "Mus": ["Mus"], "Aragats / Arteni": ["Arteni"],
    "Gegham": ["Gegham"], "Sjunik": ["Sjunik"], "Gutanasar": ["Gutansar"], "Kojun Dag / Chikiani": ["Kojun Dag"], "Hatis": ["Hatis"],
}
LAST_ASPRO = 7      # keep ASPRO periods 0-7: Epipalaeolithic to the Pottery Neolithic (ends 5400 BC)


def zip_csv(z, suffix):
    name = next(n for n in z.namelist() if n.endswith(suffix))
    # the CSVs in this archive are in the old Mac Roman encoding (that is how the accented letters decode correctly)
    return list(csv.reader(io.StringIO(z.read(name).decode("mac_roman"), newline="")))


def great_circle_km(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(a))


def obsidian():
    with zipfile.ZipFile(OBS_ZIP) as z:                      # read in memory, nothing is extracted
        chron = zip_csv(z, "/chronology.csv")
        srcs = zip_csv(z, "sources/obsi_sources.csv")
        data = zip_csv(z, "/DObsiSS_2.0.csv")
    aspro = {r[0]: (num(r[1]), num(r[2]), A(r[3])) for r in chron[1:]}                 # period -> (begin BC, end BC, Levant label)
    point = {A(r[0]): (float(r[3]), float(r[2]), A(r[4])) for r in srcs[1:]}           # name -> (lat, lon, source area)
    head = data[0]
    first_src = head.index("Obsidian analyzed") + 1
    rows, skipped, kept_records = [], Counter(), 0
    for rec in data[1:]:
        r = dict(zip(head, rec))
        periods = [p for p in r["ASPRO"].replace("and", " ").replace("or", " ").split() if p.isdigit()]
        if not periods:
            skipped["no period given"] += 1
            continue
        if max(int(p) for p in periods) > LAST_ASPRO:
            skipped["later than ASPRO period 7"] += 1
            continue
        kept_records += 1
        begins = [aspro[p][0] for p in periods]
        older = None if any(b is None for b in begins) else bp(max(begins))
        younger = bp(min(aspro[p][1] for p in periods))
        if older is None or younger >= 12850:
            yd = "before"
        elif older <= 11650:
            yd = "after"
        else:
            yd = "overlaps"
        slat, slon = float(r["Latitude"]), float(r["Longitude"])
        rid = region_of(slat, slon)
        if rid == "AFR_N":          # the North Africa box also covers Cyprus; no site in this database is in Africa
            rid = ""
        counts = {h: num(r[h]) or 0 for h in head[first_src:]}
        total = sum(counts.values())
        for src, n in counts.items():
            if n <= 0:
                continue
            cands = [(nm,) + point[nm] for nm in OBS_SOURCE_POINT.get(src, [])]
            dists = sorted((great_circle_km(slat, slon, la, lo), nm, la, lo, area) for nm, la, lo, area in cands)
            d = dict(record_id=r["Site ID"], site_name=A(r["Site"]), country=A(r["Country"]), site_area=A(r["Region"]), region_id=rid,
                     site_lat=slat, site_lon=slon, aspro_period=A(r["ASPRO"]), aspro_label_levant=" / ".join(dict.fromkeys(aspro[p][2] for p in periods)),
                     period_as_written=A(r["Context"]), older_calBP=older, younger_calBP=younger, vs_younger_dryas=yd, source_name=src,
                     n_artefacts=n, n_sourced_in_record=total, share_pct=pct(n, total), n_analysed_as_written=num(r["Obsidian analyzed"]),
                     studies=A(r["Chemical Characterization"])[:160])
            if dists:
                d.update(distance_km=dists[0][0], source_point_used=dists[0][1], source_lat=dists[0][2], source_lon=dists[0][3], source_area=dists[0][4],
                         distance_km_other_candidate=dists[1][0] if len(dists) > 1 else None)
            rows.append(d)
    rows.sort(key=lambda r: ((r["older_calBP"] or 99999) * -1, r["site_name"], -r["n_artefacts"]))
    for i, r in enumerate(rows):
        r["link_id"] = f"OB{i + 1:03d}"
    write_table("dossiers/obsidian_links.csv", [
        ("link_id", "Row identifier made here", ""), ("record_id", "The database's identifier for the site-and-period record (several links can share one)", ""),
        ("site_name", "Archaeological site where the obsidian was found", ""), ("country", "Country", ""), ("site_area", "The database's own name for the site's area", ""),
        ("region_id", "Region used in this dataset (see regions.csv); blank if outside all regions (Cyprus, Armenia and two sites in eastern Turkey)", ""),
        ("site_lat", "Latitude of the site", "decimal degrees", 3), ("site_lon", "Longitude of the site", "decimal degrees", 3),
        ("aspro_period", "Period number in the ASPRO scheme used by the database (0 = oldest). '2 or 3' means the record could not be placed more exactly", ""),
        ("aspro_label_levant", "What that period is called in the Levant, from the database's chronology table. Other areas use other names (see period_as_written)", ""),
        ("period_as_written", "The layer or period as the database describes it for this site", ""),
        ("older_calBP", "Start of the ASPRO period (database's BC year + 1950). Blank for period 0, which has no stated start", "cal BP"),
        ("younger_calBP", "End of the ASPRO period", "cal BP"),
        ("vs_younger_dryas", "Whether the whole ASPRO period falls before, after, or overlaps the Younger Dryas (12,850-11,650). The periods are thousands of years long, so 'overlaps' does not mean the obsidian itself dates to the cold spell", ""),
        ("source_name", "The volcano or chemical group the obsidian was matched to, as named in the database. 'Unknown' = no match found", ""),
        ("source_area", "Area of the source volcano, from the database's source list (Cappadocia = central Turkey; Van = eastern Turkey; Northwest; Transcaucasia)", ""),
        ("source_point_used", "Which entry of the database's source list supplied the coordinates. For 'Nemrut Dag / Bingol A' (two volcanoes with matching chemistry) the nearer one is used", ""),
        ("source_lat", "Latitude of the source", "decimal degrees", 3), ("source_lon", "Longitude of the source", "decimal degrees", 3),
        ("n_artefacts", "Obsidian artefacts from this site and period matched to this source", "count", 0),
        ("n_sourced_in_record", "All artefacts in the record, added up over every source column", "count", 0),
        ("share_pct", "n_artefacts as a share of n_sourced_in_record", "percent", 1),
        ("n_analysed_as_written", "The database's own 'obsidian analyzed' figure. It differs slightly from n_sourced_in_record in a few records", "count", 0),
        ("distance_km", "Straight-line (great-circle) distance from source to site, calculated here. Blank if the source has no coordinates. People walked further than this: routes go round mountains", "km", 0),
        ("distance_km_other_candidate", "Only for 'Nemrut Dag / Bingol A': the distance if the obsidian came from the further of the two volcanoes", "km", 0),
        ("studies", "The chemical sourcing studies behind the record", ""),
    ], rows, "Obsidian exchange: which volcano each site's obsidian came from",
        "One row per link between an archaeological site (in a given period) and an obsidian source. Obsidian is volcanic glass that can be chemically matched to the volcano it came from, "
        "so each row is evidence that stone travelled, hand to hand, from that volcano to that site.", ["HU35"],
        "Filter: ASPRO periods 0 to 7 only (Epipalaeolithic to the Pottery Neolithic, ending 5400 BC = 7,350 cal BP); later periods and two undated records are left out. "
        "Ages are those of the whole ASPRO period, from the database's chronology table, not dates of the artefacts; as given there, periods 1 and 2 overlap. "
        "Counts are artefacts that were chemically analysed, not all the obsidian at a site, and old studies analysed very few pieces. "
        "Source coordinates come from the database's own list of 19 sources; 'Gollu Dag East' uses the single Gollu Dag point, 'Aragats / Arteni' the Arteni point, "
        "'Kojun Dag / Chikiani' the Kojun Dag point and 'Gutanasar' the point spelled Gutansar. Sources with no listed coordinates (West Anatolia, the Aegean islands, unnamed chemical groups, Unknown) have no distance.")

    grp = defaultdict(list)
    for r in rows:
        grp[(r["aspro_period"], r["aspro_label_levant"], r["older_calBP"], r["younger_calBP"], r["vs_younger_dryas"])].append(r)
    summ = []
    for (per, lab, older, younger, yd), g in grp.items():
        dd = [r for r in g if r.get("distance_km") is not None]
        far = max(dd, key=lambda r: r["distance_km"]) if dd else None
        nart = sum(r["n_artefacts"] for r in dd)
        area = Counter()
        for r in dd:
            area[r["source_area"]] += r["n_artefacts"]
        summ.append(dict(
            aspro_period=per, aspro_label_levant=lab, older_calBP=older, younger_calBP=younger, vs_younger_dryas=yd,
            n_sites=len({r["site_name"] for r in g}), n_links=len(g), n_artefacts=sum(r["n_artefacts"] for r in g), n_links_with_distance=len(dd),
            median_distance_km=statistics.median(r["distance_km"] for r in dd) if dd else None,
            artefact_weighted_mean_km=sum(r["distance_km"] * r["n_artefacts"] for r in dd) / nart if nart else None,
            max_distance_km=far["distance_km"] if far else None, farthest_link=f"{far['source_name']} to {far['site_name']}" if far else "",
            cappadocia_pct=pct(area["Cappadocia"], nart), van_pct=pct(area["Van"], nart), other_areas_pct=pct(nart - area["Cappadocia"] - area["Van"], nart)))
    summ.sort(key=lambda r: ((r["older_calBP"] or 99999) * -1, r["aspro_period"]))
    write_table("dossiers/obsidian_by_period.csv", [
        ("aspro_period", "ASPRO period number as written in the database", ""), ("aspro_label_levant", "Name of the period in the Levant", ""),
        ("older_calBP", "Start of the period; blank for period 0", "cal BP"), ("younger_calBP", "End of the period", "cal BP"),
        ("vs_younger_dryas", "Whole period before, after, or overlapping the Younger Dryas", ""),
        ("n_sites", "Sites with sourced obsidian", "count"), ("n_links", "Site-to-source links", "count"), ("n_artefacts", "Artefacts behind those links", "count", 0),
        ("n_links_with_distance", "Links where the source has coordinates, so a distance could be calculated", "count"),
        ("median_distance_km", "Middle value of the link distances (each link counts once)", "km", 0),
        ("artefact_weighted_mean_km", "Average distance per artefact. A single site with hundreds of analysed pieces can dominate this number", "km", 0),
        ("max_distance_km", "Longest link", "km", 0), ("farthest_link", "Source and site of the longest link", ""),
        ("cappadocia_pct", "Share of artefacts (with a located source) from the Cappadocian volcanoes of central Turkey", "percent", 1),
        ("van_pct", "Share from the volcanoes of the Lake Van area, eastern Turkey", "percent", 1),
        ("other_areas_pct", "Share from the Northwest and Transcaucasian sources", "percent", 1),
    ], summ, "Obsidian exchange summarised by period",
        "How many sites received obsidian in each period, and how far it travelled. Shows the exchange network growing from a handful of sites before farming to dozens after.", ["HU35"],
        "Built from obsidian_links.csv; distances use the nearer volcano where two cannot be told apart. More sites in later periods partly reflects more digging of later sites. "
        "The earliest periods rest on very few sites: read n_sites before trusting a median.")
    print(f"  Obsidian: kept {kept_records} of {len(data) - 1} records; skipped {dict(skipped)}")
    print("  Obsidian by period (period, yd, sites, links, artefacts, median km, max km, farthest):",
          [(s["aspro_period"], s["vs_younger_dryas"], s["n_sites"], s["n_links"], int(s["n_artefacts"]),
            None if s["median_distance_km"] is None else round(s["median_distance_km"]),
            None if s["max_distance_km"] is None else round(s["max_distance_km"]), s["farthest_link"]) for s in summ])
    return rows, summ


# ---------------------------------------------------------------- 5. Ancient wolves
def wolves():
    wb = openpyxl.load_workbook(RAW / "HU34_ancient_wolf_genomes_metadata/41586_2022_4824_MOESM4_ESM.xlsx", read_only=True, data_only=True)
    it = wb.worksheets[0].iter_rows(values_only=True)
    head = [str(h).strip() if h is not None else "" for h in next(it)]
    n_all, rows = 0, []
    for vals in it:
        r = dict(zip(head, vals))
        age = num(r["Analysis date calBP"])
        if r["Sample ID"] is None or age is None:
            continue
        n_all += 1
        if not (8000 <= age <= 20000):
            continue
        ends = [v for v in (num(r["From calBP (OxCal 4.3, IntCal 13)"]), num(r["To calB (OxCal 4.3, IntCal 13)"])) if v is not None]
        lat, lon = num(r["Lat"]), num(r["Long"])
        c14 = num(r["Date uncal BP"])
        if c14 is not None and c14 < 100:      # two rows are typed as 13.925 and 12.223: thousands written with a decimal point
            c14 = c14 * 1000
        rows.append(dict(
            sample_id=A(r["Sample ID"]), place=A(r["Location"]), world_area=A(r["Region"]), lat=lat, lon=lon, region_id=region_of(lat, lon),
            age_calBP=age, age_older_calBP=max(ends) if ends else None, age_younger_calBP=min(ends) if ends else None, period=period_of(age),
            age_basis=A(r["Analysis date type"]).lower(), c14_age=c14, c14_error=num(r["Date uncal BP Standard deviation"]),
            lab_id=A(r["Radiocarbon date ID"] or ""), bone_sampled=A(r["Sampled element"] or "").lower(), sex=A(r["Sex"] or ""),
            genome_coverage=num(r["X-fold sequencing depth"]), publication=A(r["Publication"] or "")))
    rows.sort(key=lambda r: -r["age_calBP"])
    write_table("dossiers/ancient_wolves.csv", [
        ("sample_id", "The geneticists' identifier for the wolf", ""), ("place", "Find place", ""), ("world_area", "Broad area as labelled by the study", ""),
        ("lat", "Latitude", "decimal degrees", 3), ("lon", "Longitude", "decimal degrees", 3), ("region_id", "Region used in this dataset (see regions.csv); blank if outside all regions", ""),
        ("age_calBP", "Age of the animal used in the study", "cal BP", 0),
        ("age_older_calBP", "Older end of the calibrated radiocarbon range, where given", "cal BP", 0), ("age_younger_calBP", "Younger end of that range", "cal BP", 0),
        ("period", "Named climate period of age_calBP", ""),
        ("age_basis", "How the age was obtained: a radiocarbon date on the bone, or an estimate from the DNA itself (much less exact)", ""),
        ("c14_age", "Radiocarbon age as measured, where given", "radiocarbon years BP", 0), ("c14_error", "Laboratory uncertainty of that measurement", "radiocarbon years", 0),
        ("lab_id", "Laboratory number of the radiocarbon date", ""), ("bone_sampled", "Bone or tooth the DNA came from", ""), ("sex", "Genetic sex: M or F", ""),
        ("genome_coverage", "How many times, on average, each position of the genome was read: higher = better data", "x-fold", 2),
        ("publication", "Where the genome was first published ('This study' = Bergstrom et al. 2022)", ""),
    ], rows, "Ancient wolves with sequenced genomes, 20,000-8,000 cal BP",
        "One row per ancient wolf whose genome was sequenced and whose age falls in the window. Background for asking where and when wolves became dogs.", ["HU34"],
        "Sample information only, not genomes. These are wolves, not dogs. Ages were calibrated by the study's authors with the older IntCal13 curve, "
        "so they can differ by some decades from ages elsewhere in this dataset. Two radiocarbon ages typed in the file as 13.925 and 12.223 are read as 13,925 and 12,223. Very few animals: this shows where samples exist, not where wolves lived.")
    print(f"  Wolves: {len(rows)} of {n_all} samples fall in 20,000-8,000 cal BP; by period {dict(Counter(r['period'] for r in rows))}; "
          f"by area {dict(Counter(r['world_area'] for r in rows))}")
    return rows


if __name__ == "__main__":
    okuzini()
    abu_hureyra()
    shubayqa()
    obsidian()
    wolves()
