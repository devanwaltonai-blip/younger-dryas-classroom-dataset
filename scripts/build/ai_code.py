"""Sort messy free-text labels into fixed categories with two AI models.

Each label is sent, on its own, to two "decision" models (one from OpenAI, one
from Google). Each returns a category and a confidence. Where the two agree the
label is accepted. Where they disagree, a third review decides: the files in
review_decisions/ hold those decisions, which were made by Claude, the AI assistant
that assembled this collection, reading each label. No human specialist has
checked the labels. Everything is logged so students can audit it.

Run:   python -I scripts/build/ai_code.py <task> [--limit N]
       python -I scripts/build/ai_code.py all
       python -I scripts/build/ai_code.py <task> --merge-only     (no API calls)

API keys are read from the .env file in the project folder at run time and are
never written anywhere. Only public text from the source databases is sent.
"""
import csv
import io
import json
import sys
import threading
import time
import urllib.error
import urllib.request
import zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CODING, OUT, RAW, ROOT, ascii_name, norm_text, read_csv  # noqa: E402

CACHE = CODING / "_cache"
HAND = Path(__file__).resolve().parent / "review_decisions"
OPENAI_MODEL, GEMINI_MODEL = "gpt-6-luna", "gemini-decision-2"
LOCK = threading.Lock()

# ---------------------------------------------------------------- tasks

MATERIAL = {
    "charcoal": "Charcoal or charred wood of any kind, including 'charbon', hearth charcoal and unspecified 'charred material'.",
    "wood": "Uncharred wood, bark, twigs, branches, roots, wooden objects.",
    "short_lived_plant": "Seeds, grains, cereals, nuts and nutshell, fruit stones, grass, reeds, leaves, tubers and other plant parts that grew in a single year, charred or not. Includes named crop or wild food plants.",
    "plant_other": "Other or unspecified plant matter: plant remains, macrofossils, fibres, textile, cordage, basketry, matting, resin.",
    "human_bone": "Bone, tooth or collagen stated to be human (Homo sapiens, burial, skeleton, cranium of a person).",
    "animal_bone": "Bone, tooth, antler, horn, ivory or collagen from an animal or of unstated origin, including burnt bone, bone tools and land or freshwater animals. Fish and marine mammals go under marine_animal.",
    "marine_animal": "Bone or tissue of sea animals: whale, seal, walrus, narwhal, sea fish, sea birds.",
    "shell_marine": "Shell of marine molluscs (marine shell, mussel, oyster, limpet, Dentalium, named sea shells), or coral.",
    "shell_other": "Land-snail shell, freshwater shell, ostrich or other eggshell, or shell with no indication of where it came from.",
    "sediment": "Soil, sediment, peat, gyttja, humic acids, organic mud, bulk organic matter, carbonate, tufa, ash layers.",
    "other_or_unknown": "Anything else or not stated: blank, unknown, pottery residue or food crust, dung, coprolite, feces, hair, hide, organic residue, mixed materials.",
}
CULTURE = {
    "magdalenian": "Magdalenian of any stage (Middle, Upper, Late, Final), including Badegoulian-to-Magdalenian labels where Magdalenian is the main one.",
    "hamburgian_creswellian": "Hamburgian (including Havelte) or Creswellian: the first reindeer and horse hunters of the north European plain and Britain after the ice retreated.",
    "federmesser_azilian": "Federmesser, Azilian, Tjongerian, arch-backed point (ABP) or curved-backed point groups, Rueckenspitzen: the forest-adapted hunters of the warm Allerod interval.",
    "bromme": "Brommean, Bromme or Lyngby: large tanged points of Denmark and the western Baltic.",
    "ahrensburgian_swiderian": "Ahrensburgian, Swiderian, Swidry, Desna, Belloisian, long-blade industries, Laborian: tanged-point and related groups of the Younger Dryas cold period.",
    "epigravettian": "Epigravettian of any stage (Italy, the Balkans, eastern Europe).",
    "mesolithic": "Mesolithic of any kind, Sauveterrian, Maglemosian, Beuronian, Tardenoisian, Castelnovian, Epi-Ahrensburgian, Asturian.",
    "neolithic_or_later": "Neolithic, pottery-using farmers, Bronze Age or anything later.",
    "earlier_palaeolithic": "Clearly older cultures: Gravettian, Solutrean, Badegoulian, Aurignacian, Mousterian, Middle Palaeolithic.",
    "generic_late_palaeolithic": "A general period label with no named culture: Late, Final or Upper Palaeolithic, Epipalaeolithic, Spaetpalaeolithikum, Endpalaeolithikum, Tardiglacial, 'Palaeolithic art'.",
    "several_cultures": "Two or more different named cultures from the list above given equal weight (for example 'Magdalenian, Azilian, Laborian'), where no single one is clearly the main attribution.",
    "unknown_or_other": "Blank, 'unspecified', a question mark, a culture from outside Europe, or anything that fits none of the groups.",
}
POINT = {
    "clovis": "Clovis points and Clovis preforms, including possible or variant Clovis and regional names for Clovis (Ross County).",
    "later_fluted": "Fluted points that come after Clovis: Cumberland, Redstone, Barnes, Gainey, Folsom, Crowfield.",
    "unfluted_lanceolate": "Named unfluted lance-shaped points of the middle Paleoindian period: Quad, Beaver Lake, Suwannee, Simpson, Coldwater, Hinds, Wheeler, Arkabutla, Santa Fe, Pelican, Plainview.",
    "dalton_and_related": "Dalton in any form (lanceolate, fluted, side notched), Greenbrier, Harpeth River, San Patrice, Hardaway-Dalton and close relatives: late Paleoindian.",
    "early_archaic": "Early Archaic notched or stemmed points: Hardaway Side Notched, Big Sandy, Kirk, Palmer, Bolen, Taylor, Lost Lake, Thebes, Decatur, Hardin.",
    "fluted_untyped": "Described only as fluted, a fluted preform or a fluted lanceolate, with no type name.",
    "untyped_or_unknown": "Blank, undetermined, 'Paleo', 'lanceolate' with no type name, a preform with no type, or a label that fits no group.",
}
MYTH = {   # yes/no questions asked about every story motif
    "flood": "Does this story motif involve a great flood, deluge or rising water that covers the land or the world, or people surviving such a flood?",
    "world_fire": "Does this story motif involve a great fire that burns the world or the land (a world conflagration), or the sun or heat scorching the earth?",
    "cold_or_darkness": "Does this story motif involve a long or endless winter, great cold, snow or ice covering the world, or a long darkness in which the sun disappears, is stolen or stops shining?",
    "sky_object_falls": "Does this story motif involve something falling from the sky to the earth, such as a star, the sky itself, stones or fire from the sky, or an extra sun or moon being shot down?",
    "earlier_world_destroyed": "Does this story motif describe an earlier world, age or race of people being destroyed or replaced before the present one?",
    "animals_vanish": "Does this story motif involve game animals disappearing, being hidden away, withheld or released, or giant animals of the past dying out?",
}


def material_items():
    c = Counter(norm_text(r["material"]) for r in read_csv(OUT / "people" / "radiocarbon_dates.csv"))
    return [(t, n) for t, n in c.most_common() if t]


def culture_items():
    import openpyxl
    c = Counter(norm_text(r["culture_label"]) for r in read_csv(OUT / "people" / "radiocarbon_dates.csv") if r["culture_label"])
    wb = openpyxl.load_workbook(RAW / "HU05_final_palaeolithic_sites/DB_FinalPalSites_publ_red.xlsx", read_only=True, data_only=True)
    rows = list(wb[wb.sheetnames[1]].iter_rows(values_only=True))
    k = rows[0].index("ATTRIBUTION")
    c.update(norm_text(r[k]) for r in rows[1:] if r[k])
    return [(t, n) for t, n in c.most_common() if t]


def point_items():
    c = Counter(norm_text(r["PointType"]) for r in read_csv(RAW / "HU38_southeast_us_fluted_points/PIDBA_SE_Attributes.csv"))
    return [(t, n) for t, n in c.most_common() if t]


def motif_items():
    import pandas as pd
    z = zipfile.ZipFile(next((RAW / "HU45_folklore_motifs").glob("*.zip")))
    mm = pd.read_stata(io.BytesIO(z.read("Replication_Data_Folklore/Original_Files/Motif_Master.dta")))
    out = []
    for _, r in mm.iterrows():
        title, desc = ascii_name(r["title_english"]).strip(), ascii_name(r["desc_eng"]).strip()
        if not desc:
            desc = ascii_name(r["desc_english_googleAPI"]).strip()
        out.append((f"{r['motif_id']} | {title}. {desc}", 1))
    return out


TASKS = {
    "material_groups": dict(kind="choice", items=material_items, choices=MATERIAL, question="material_group",
        frame="What was radiocarbon dated, as written in an archaeological database: \"{}\"",
        instructions="Sort the dated material into one group. Go by what the sample physically is, not by where it was found."),
    "culture_groups": dict(kind="choice", items=culture_items, choices=CULTURE, question="culture_group",
        frame="Archaeological culture label for a European site at the end of the last ice age: \"{}\"",
        instructions="Sort this culture label into one group. Labels may be in English, German, French or Spanish and may be misspelled. "
                     "Ignore question marks and words like 'probably'."),
    "point_type_groups": dict(kind="choice", items=point_items, choices=POINT, question="point_group",
        frame="Type name given to a Paleoindian stone projectile point from the southeastern United States: \"{}\"",
        instructions="Sort this point type name into one group. Ignore words describing the fragment (base, tip, midsection, preform) and ignore capital letters. "
                     "If two types are named, use the first."),
    "myth_themes": dict(kind="yesno", items=motif_items, questions=MYTH,
        frame="A recurring story motif from a world catalogue of myths and folktales. Code, title and description: {}"),
}

# ---------------------------------------------------------------- the two APIs


def load_keys():
    keys = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8", errors="replace").splitlines():
        name, _, value = line.strip().partition("=")
        if name.strip() in ("OPENAI_API_KEY", "GEMINI_API_KEY"):
            keys[name.strip()] = value.strip().strip('"').strip("'")
    return keys


def post(url, headers, body, tries=6):
    data = json.dumps(body).encode("utf-8")
    for attempt in range(tries):
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", "User-Agent": "classroom-dataset-builder/1.0", **headers})
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", errors="replace")[:300]
            if e.code in (429, 500, 502, 503, 504) and attempt < tries - 1:
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(f"HTTP {e.code}: {detail}") from None
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt < tries - 1:
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(f"network error: {e}") from None


def ask_openai(task, text, key):
    if task["kind"] == "choice":
        qs = [{"type": "choice", "name": task["question"], "instructions": task["instructions"],
               "choices": [{"value": v, "description": d} for v, d in task["choices"].items()]}]
    else:
        qs = [{"type": "predicate", "name": n, "instructions": q} for n, q in task["questions"].items()]
    r = post("https://api.openai.com/v1/decisions", {"Authorization": "Bearer " + key},
             {"model": OPENAI_MODEL, "input": task["frame"].format(text), "questions": qs})
    out = {}
    for a in r["answers"]:
        if a["type"] == "choice":
            out[a["name"]] = {"label": a["choice"], "confidence": a.get("confidence")}
        elif a["type"] == "predicate":
            out[a["name"]] = {"p": a["probability"]}
        else:
            out[a["name"]] = {"label": "", "refused": True}
    return out, r.get("usage", {}).get("input_tokens", 0)


def ask_gemini(task, text, key):
    if task["kind"] == "choice":
        qs = {task["question"]: {"type": "choice", "instructions": task["instructions"], "criteria": dict(task["choices"])}}
    else:
        qs = {n: {"type": "noul", "instructions": q} for n, q in task["questions"].items()}
    r = post("https://generativelanguage.googleapis.com/v1beta/decisions", {"x-goog-api-key": key},
             {"model": GEMINI_MODEL, "input": task["frame"].format(text), "questions": qs})
    out = {}
    for name, a in r["answers"].items():
        if a.get("type") == "choice":
            out[name] = {"label": a["choice"], "confidence": a.get("confidence")}
        elif a.get("type") == "noul":
            out[name] = {"p": a["noul"]}
        else:
            out[name] = {"label": "", "refused": True}
    return out, r.get("usage", {}).get("total_input_tokens", 0)


PROVIDERS = {"openai": (ask_openai, "OPENAI_API_KEY", OPENAI_MODEL), "gemini": (ask_gemini, "GEMINI_API_KEY", GEMINI_MODEL)}


def load_cache(name):
    done = {}
    path = CACHE / f"{name}.jsonl"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                done[(r["provider"], r["text"])] = r
    return done


def run(name, limit=None):
    task = TASKS[name]
    CACHE.mkdir(parents=True, exist_ok=True)
    items = task["items"]()[:limit]
    done, keys = load_cache(name), load_keys()
    todo = [(p, t) for t, _ in items for p in PROVIDERS if (p, t) not in done]
    print(f"  {name}: {len(items)} labels, {len(todo)} calls to make")
    errors = Counter()

    def one(job):
        provider, text = job
        fn, keyname, model = PROVIDERS[provider]
        try:
            ans, tokens = fn(task, text, keys[keyname])
        except Exception as e:                       # keep going; the label stays uncoded for this model
            with LOCK:
                errors[f"{provider}: {str(e)[:160]}"] += 1
            return
        rec = {"provider": provider, "model": model, "text": text, "answers": ans, "input_tokens": tokens}
        with LOCK:
            done[(provider, text)] = rec
            with open(CACHE / f"{name}.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps(rec) + "\n")

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(one, todo))
    for e, n in errors.most_common(5):
        print(f"    {n} failed: {e}")
    return items, done


def merge(name, items=None, done=None):
    """Combine the two models' answers and any hand checks into one lookup table."""
    task = TASKS[name]
    items = items or task["items"]()
    done = done or load_cache(name)
    hand = {}
    if (HAND / f"{name}.csv").exists():
        hand = {(r["text"], r.get("question", "")): r for r in read_csv(HAND / f"{name}.csv")}
    CODING.mkdir(parents=True, exist_ok=True)
    rows, stats = [], Counter()
    tokens = Counter()
    for (p, _), r in done.items():
        tokens[p] += r.get("input_tokens") or 0
    for text, n in items:
        a, b = done.get(("openai", text), {}).get("answers", {}), done.get(("gemini", text), {}).get("answers", {})
        if task["kind"] == "choice":
            q = task["question"]
            la, lb = a.get(q, {}).get("label", ""), b.get(q, {}).get("label", "")
            ca, cb = a.get(q, {}).get("confidence"), b.get(q, {}).get("confidence")
            h = hand.get((text, ""))
            if h:
                final, how = h["final_label"], "third review"
            elif la and la == lb:
                final, how = la, "both models agree"
            elif la and lb:
                final, how = (la if (ca or 0) >= (cb or 0) else lb), "models disagree: more confident model used, not hand checked"
            else:
                final, how = la or lb, "only one model answered" if (la or lb) else "not coded"
            stats[how] += 1
            rows.append(dict(text=text, n_rows=n, openai_label=la, openai_confidence=ca, gemini_label=lb, gemini_confidence=cb,
                             models_agree="yes" if la and la == lb else "no", final_label=final, decided_by=how,
                             review_note=h.get("note", "") if h else ""))
        else:
            mid, _, rest = text.partition(" | ")
            for q in task["questions"]:
                pa, pb = a.get(q, {}).get("p"), b.get(q, {}).get("p")
                h = hand.get((mid, q))
                if h:
                    final, how = h["final_label"], "third review"
                elif pa is None or pb is None:
                    final, how = "", "not coded"
                elif pa >= 0.5 and pb >= 0.5:
                    final, how = "yes", "both models agree"
                elif pa < 0.5 and pb < 0.5:
                    final, how = "no", "both models agree"
                else:
                    final, how = "unsure", "models disagree, not hand checked"
                stats[how] += 1
                rows.append(dict(motif_id=mid, motif=rest, theme=q, openai_probability=pa, gemini_probability=pb,
                                 models_agree="yes" if how == "both models agree" or (h and pa is not None and pb is not None and (pa >= 0.5) == (pb >= 0.5)) else "no",
                                 final_label=final, decided_by=how, review_note=h.get("note", "") if h else ""))
    with open(CODING / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows:
            for k in ("openai_confidence", "gemini_confidence", "openai_probability", "gemini_probability"):
                if isinstance(r.get(k), float):
                    r[k] = f"{r[k]:.3f}"
            w.writerow(r)
    summary = dict(task=name, labels=len(items), decisions=len(rows), how_decided=dict(stats), input_tokens=dict(tokens),
                   models={"openai": OPENAI_MODEL, "gemini": GEMINI_MODEL},
                   prompt=task["frame"], instructions=task.get("instructions", ""), categories=task.get("choices") or task.get("questions"))
    (CODING / f"{name}_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(f"  {name}: {dict(stats)}  tokens {dict(tokens)}")
    return rows


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="ascii", errors="replace")
    args = sys.argv[1:]
    names = list(TASKS) if args and args[0] == "all" else args[:1]
    limit = int(args[args.index("--limit") + 1]) if "--limit" in args else None
    for nm in names:
        if "--merge-only" in args:
            merge(nm)
        else:
            merge(nm, *run(nm, limit))
