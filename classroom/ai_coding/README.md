# How the free-text labels were coded

Four columns in the classroom tables were produced with AI help. This folder is the audit trail.

| file | what was coded | used in |
|---|---|---|
| `material_groups.csv` | what was radiocarbon dated (2,541 spellings) into 11 groups | `material_group` in `people/radiocarbon_dates.csv` |
| `culture_groups.csv` | European culture names (1,062) into 12 groups | `culture_group` in `people/radiocarbon_dates.csv` and `people/europe_late_palaeolithic_sites.csv` |
| `point_type_groups.csv` | American point type names (457) into 7 groups | `point_group` in `people/paleoindian_points.csv` |
| `myth_themes.csv` | 2,564 story motifs, six yes/no questions each | theme columns in `stories/myth_motifs.csv` |

Each `*_summary.json` holds the exact wording sent to the models (the framing sentence, the instructions and every category description) and the token counts. `_cache/` holds the raw answers, one line per call.

## Method

1. **Tidy.** Labels were lower-cased, stripped of accents and of a French translation after a semicolon, and de-duplicated.
2. **Two independent coders.** Each label was sent on its own to two "decision" models: OpenAI `gpt-6-luna` and Google `gemini-decision-2`. These models do not write text; they pick from a fixed list and return a probability. Neither saw the other's answer. For the myths, each model gave a probability for each of six yes/no questions.
3. **Agreement.** Where both chose the same category (or fell on the same side of 0.5), that was the label.
4. **Third review.** Every disagreement was read and decided by Claude, the AI assistant that assembled this collection. The decisions and reasons are in `scripts/build/review_decisions/`. **No human specialist has checked any label.**
5. **Spot check.** A random sample of labels on which the models agreed was also read (see below).

## Results

| task | labels | models agreed | decided by third review |
|---|---|---|---|
| materials | 2,541 | 2,414 (95.0%) | 127 |
| cultures | 1,062 | 860 (81.0%) | 229 (the 202 disagreements, plus 27 agreed labels changed after checks) |
| point types | 457 | 434 (95.0%) | 23 |
| myth themes | 15,384 decisions | 15,302 (99.5%) | 225 |

Counted by rows of data rather than by distinct label, agreement is higher (materials 98.8% of dates, point types 98.7% of points, cultures 94%), because the common labels are the easy ones.

**Why cultures were hardest.** Most disagreements were lists such as "Azilian, Magdalenian": one model picked the first culture named, the other chose `several_cultures`. The review applied one rule throughout: a label naming cultures from more than one group is `several_cultures`.

**Spot check of agreed labels.** Materials: 70 read, no clear errors. Point types: 50 read, no clear errors. Cultures: 70 read, 1 clear error and 4 labels handled inconsistently with the rule above. Because of that, every agreed culture label was run through a keyword check; 55 were flagged and read, and 26 were changed (plus the one clear error). Expect a few percent of culture labels still to be arguable.

**Myth themes.** Agreement was high mainly because almost every motif is an obvious "no". The review therefore read every motif that both models marked yes (73), every split decision (82) and every "no" where either model gave a probability of 0.3 or more: 225 decisions in all. Of the 73 agreed yes, 23 were changed to no or unsure (for example a comic tale in which a fool oils sun-cracked ground was not kept as a "world fire"). Where a summary only says "world catastrophe" without naming a flood, the label is `unsure`. Final yes counts: flood 15, world fire 9, cold or darkness 10, sky object falls 7, earlier world destroyed 10, animals vanish 9. These judgments rest on one- or two-sentence summaries of stories, not on the stories.

## Cost

About 13,200 calls. Input tokens billed: OpenAI 5.09 million (about $0.51 at the listed $0.10 per million); Google 3.32 million (price not shown on the documentation page consulted; check the billing console). Output is not billed for these models.

## Limits

- Both models can be wrong in the same way, and agreement does not prove correctness.
- The categories were designed for this collection. A specialist would draw some lines differently (for example Laborian and Belloisian are grouped with the Ahrensburgian tanged-point groups as "Younger Dryas cultures").
- Labels that give no usable information ("from layer 3", a sample number) are `other_or_unknown`, not guessed.
- The third reviewer is also an AI.

## Repeating it

`python -I scripts/build/ai_code.py all` re-sends anything not already in `_cache/` (delete a cache file to redo a task). It reads `OPENAI_API_KEY` and `GEMINI_API_KEY` from the `.env` file in the project folder and sends only the label text. `--merge-only` rebuilds the CSVs from the cache and the review decisions without calling either service.
