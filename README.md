# Unstable John

Where do the Greek manuscripts of the Gospel of John read differently, and which manuscripts stand
behind each reading? This project works from the word-by-word collation of 214 manuscripts made for
the *Editio Critica Maior* and turns it into measurements, a report and a public site:
**[gospel-of-john-tc.vercel.app](https://gospel-of-john-tc.vercel.app)**.

It is a study of copying. Differences between copies say nothing about who composed the Gospel or
when, and the project makes no claim about either.

## Results

The current figures are in [`reports/REPORT.md`](reports/REPORT.md), written by the pipeline. In short:

- All the main groups of manuscripts share one leading reading for about four words in every five.
- Half of all disagreement between groups sits in a small share of the places compared.
- The Prologue (1:1–18) varies less than any other stretch of its length. Chapter 21 shows no
  measurable difference from the rest.
- Verses with a parallel in another gospel vary somewhat more than comparable verses.
- About three in ten omissions of four to eight words fall between similar word endings or beginnings,
  nearly four times the share expected by chance. That fits slips of the eye.
- Hands other than the copyist’s changed Alexandrian readings into Byzantine ones far more often than the
  reverse.

## Method in brief

**Disagreement between groups** is the chance that two manuscripts drawn from two different groups
read differently at a place, summed over the places in a verse or chapter and given per 100 words. It
needs no decision about which reading is right, and it gives each group the same weight, so many
similar late copies cannot outvote a few early ones. In population genetics the same quantity is
nucleotide diversity between populations (Nei 1987).

**Groups.** Family 1 follows Welsby (2014), Family 13 follows Perrin (2018). The Byzantine and
Alexandrian groups are placed by a test at the places where the two texts differ. A manuscript that
sides clearly with neither is called mixed and casts no group vote. The groups are then checked
against the data: exact branches in resampled trees, silhouettes, and a control on scrambled readings.

**Counting.** Each manuscript counts with its first hand. Corrections, damaged readings, spelling and
the formulas that open church lessons are shown and not scored. Later replacement leaves are witnesses
of their own. A verse counts as left out only where the collation says so.

**Checks before publishing.** The pipeline stops, and leaves reports and site as they were, unless
7:53–8:11 comes out as the most omitted passage, 5:4 is among the most omitted verses and missing from
the older copies, Family 1 and Family 13 are recovered, the scrambled control fails, the maps hold when
a group is left out, and the counts match the source files.

## Limits

- The editors of the collation left out most ordinary Byzantine copies (Houghton et al. 2020), so the
  tradition as a whole is more uniform than these numbers suggest.
- The collation is version 1.0 of 2016. Its editors are revising it. Manuscripts it lists under a reading
  their transcriptions do not have are moved; `data/curated/source_corrections.json` lists them.
- Few copies are older than the fifth century. Dates are mostly palaeographic and good to a
  century, and some are disputed by more (P66, P75). They belong to the copy. Its text can be older.
- Manuscripts copied from each other are not independent evidence.
- Greek only, except for a table of verses that Latin Gospel manuscripts lack.
- Not peer reviewed.

## Run it

```bash
uv sync --extra dev
uv run python -m john_tc.pipeline    # raw collation -> store, reports, site data (a few minutes)
uv run pytest
cd site && python3 -m http.server 8777    # then open http://localhost:8777
```

The run is seeded. Two runs on one machine give identical files; other systems have not been compared.

```
config.yaml              thresholds, seeds and passages (group lists: metrics/family_lists.py)
data/raw/                sources, unchanged; licences in data/raw/LICENSES.md
data/curated/            names, dates, correctors, notes, English meanings and quoted literature, each with its source
src/john_tc/ingest/      collation, sigla, SBL edition, Latin manuscripts
src/john_tc/metrics/     groups, dates, disagreement, corrections, tree
src/john_tc/analysis/    kinds of change, regression, style
src/john_tc/validate/    checks on the groups, the known passages and the choices made
reports/                 generated: REPORT.md, detailed reports, results.json
site/                    static site; site/data and site/downloads are generated
```

## Sources and credit

| Source | Used for | Licence |
|---|---|---|
| Parker, Morrill & Schmid, [*An Apparatus of the Greek Manuscripts for the Editio Critica Maior of the Gospel of John*](https://epapers.bham.ac.uk/id/eprint/3277/) (2016), © IGNTP | everything | CC BY-NC 2.5 |
| IGNTP transcriptions, Greek and Latin | the text of seven manuscripts on the verse pages, links, Latin evidence, Byzantine reference set | CC BY 4.0; the Byzantine and Family 1 sets CC BY-NC-SA |
| [MorphGNT / SBLGNT](https://github.com/morphgnt/sblgnt) | accents, word classes, style, second edition | see `data/raw/LICENSES.md` |
| INTF *Kurzgefasste Liste* | manuscript dates | INTF |
| Orsini and Clarysse 2012, Orsini 2019, DCLP, Pinakes, library catalogues | finer dates, one source per row in `data/curated/dates.csv` | the authors named there |
| World English Bible | English text | public domain |

The base text of the collation is NA28 (© 2012 Deutsche Bibelgesellschaft), with 5:3b–4 added by the
editors of the collation. Full references are at the end of the report.

The code and derived data are licensed [CC BY-NC 4.0](LICENSE). The files in `data/raw/` keep their own
licences. To cite this project, see [`CITATION.cff`](CITATION.cff), and cite the collation too.
