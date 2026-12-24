# AGENTS.md

Computational textual criticism of the **Gospel of John**.

## What this project is (and is NOT)

A **transmission-history** study: where the manuscripts of John disagree, which ones, and what goes with
it. Built on the word-by-word collation for the ECM of John (IGNTP/INTF, version 1.0, 2016): 214 Greek
manuscripts, 236 witnesses with later replacement leaves counted apart.

It is **NOT** an authorship or composition-dating project. Manuscript variation records *scribal
copying*, not *authorial composition*. Do not introduce claims like "variant density = compositional
age"; the data cannot support them.

## Commands

```bash
uv sync --extra dev
uv run python -m john_tc.pipeline    # raw collation -> store, reports, site data (a few minutes)
uv run pytest                        # needs the store and reports/results.json
uv run ruff check src tests
```

## Architecture (`src/john_tc/`)

Raw XML → DuckDB store → results (computed once, in `pipeline.analyse`) → gates → reports and site.
Reports and the site compute nothing themselves.

| Module | Role |
|---|---|
| `config.py` | loads `config.yaml`, the single source of thresholds, seeds and lists |
| `ingest/sigla.py` | grammar of witness sigla; an unknown form stops the build |
| `ingest/apparatus.py` | TEI → tables `units readings attestation pick scored verse_omission` |
| `ingest/source_corrections.py` | mistakes of the published collation, moved before the store is built |
| `ingest/editions.py` | base text word by word, SBLGNT reading at each place, accents |
| `ingest/versions.py` | verses that Latin Gospel manuscripts have or lack |
| `ingest/written.py` | what the first hand of a manuscript wrote, verse by verse, from its transcription |
| `ingest/transcriptions.py` | copies that have 7:53–8:11 at another place; libraries, page numbers, commentaries |
| `metrics/family_lists.py`, `families.py` | published lists; profile test; `witness_metadata`, `votes` |
| `metrics/dates.py` | curated dates (`data/curated/dates.csv`), else the Liste; the John 5:4 date test |
| `metrics/diversity.py` | **the** disagreement measure: `metrics_unit`, `_verse`, `_chapter` |
| `metrics/genealogy.py`, `phylogeny.py` | agreement matrix, clades, nearest witnesses; tree and NEXUS files |
| `metrics/corrections.py` | which way correctors changed the text; dated hands (`data/curated/correctors.csv`) |
| `analysis/changes.py` | kinds of change, words in dispute, eye-skip test |
| `analysis/confounds.py` | regression and placement tests (parallels, sections) |
| `analysis/stylometry.py` | register, and how far it depends on the manuscript |
| `validate/` | gates: known passages and store counts, groups, robustness of the maps |
| `ingest/cntr.py`, `validate/early_copies.py` | P134 and 0323, which the collation lacks, from another project’s files; only in ROBUSTNESS.md |
| `validate/written.py`, `site/written.py` | those words against the collation; the files of “As written in” |
| `validate/uncollated.py` | transcribed majuscules the collation does not cite, lined up with its places; only for `robustness.py`, never in a published count |
| `report.py`, `site/export_data.py`, `pipeline.py` | writing and order of work |

## How the store reads the apparatus (get these right)

- The **base reading** is the one that cites `basetext`. Where the base has no word (`is_gap`), its
  reading is "om", and a manuscript without the word agrees with it.
- **Source corrections** (`data/curated/source_corrections.json`): sigla the collation files under a reading
  their transcriptions do not have. `data/raw` stays as published; the build checks every transcription.
- **Subreadings** (`ao`, `bf`) belong to their parent letter. They are spelling and never scored.
- **Overlays**: a phrase omitted or reworded as a whole cites only the manuscripts that deviate. The
  others are filled in from the smaller places beneath it (`implied_base`). Overlapping places are
  never summed: `diversity.select_units`.
- `a/b` readings and damage that would fit the base are `ambiguous`; lesson openings are
  `lesson_frame`. Both are shown and not scored.
- **First hands only.** Correctors never stand in. **Supplements** (`032S`) are their own witnesses and
  never inherit a date or group.
- **`V` (videtur)** marks damaged letters and a probable reading. It is scored, shown with a question mark,
  and tested in `validate/robustness.py`.
- A longer phrase kept "as a whole" can still differ inside. `exact` counts the copies with the printed words;
  never call the rest "printed".
- A verse is **left out** only where the apparatus says `Om.`; `Def.` means the page is lost.

## Conventions (keep these)

- **Config-driven.** No magic constants in code; put them in `config.yaml` (group lists:
  `metrics/family_lists.py`).
- **One definition per quantity**, in one module. Site and reports quote it.
- **Generated text.** No finding is typed by hand: wording branches on the result. The site gets plain
  versions (`report.for_readers`), the report the test figures. Quoted literature figures live in `data/curated/literature.json` with their source.
- **Provenance over assertion.** Group labels carry `family_source`. Never mix listed and computed.
- **Gates before claims.** No report or site file is written if a gate fails, and `export` refuses a store
  that `results.json` was not computed from, or a word that differs from the collation without a reason. Report nulls and small effects.
- **Weigh, don't count.** The headline measure gives each group the same weight.
- **Tests check rules and sources, not findings.** A test may not pin a result the data could change.
- **Determinism.** Everything seeded; a rebuild is byte-identical. The store (`data/derived/`) is
  regenerable and never committed.

## Site (`site/`)

Static, no dependencies, no build: `index.html`, `style.css`, `js/*.js` (ES modules). `site/data/` and
`site/downloads/` are generated. Key names: `site/README.md`. Colours are CSS variables at the top of
`style.css`, light and dark. Labels for groups, kinds and changes sit in `js/core.js` and `js/text.js`.

## Writing (public-facing text)

README, site copy and reports go through the `humanizer` and `stop-slop` skills. State claims
affirmatively (avoid the "not X, it's Y" cadence), drop em dashes and adverb crutches, vary sentence
length, keep a neutral register. Vocabulary: *group* (Family 1 and 13 keep their names), *place of
variation*, *leading reading*, *leave out*, *disagreement between groups / within groups*.

## Data sources

`data/raw/LICENSES.md` lists every folder, its makers and its licence. The core is `ecm/positive`
(every witness cited at every reading); `ecm/negative` serves as a cross-check in the tests.

## Key documents

- `reports/REPORT.md`: findings. `reports/results.json`: the same figures for machines.
- `reports/genealogy/VALIDATION.md`, `reports/analysis/*.md`: detailed results.
- `AUDIT_2026/`: internal working notes; gitignored.
