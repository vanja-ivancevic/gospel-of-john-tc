# Gospel of John: Computational Textual Criticism

A reproducible study of where the text of John shifted as scribes copied it, built on a real
cross-witness collation: the IGNTP/INTF *Editio Critica Maior* apparatus, 214 Greek witnesses
compared against the NA28 base text.

The whole pipeline runs from one command, every number traces back to the committed apparatus, and a
public dashboard lets anyone drill from a gospel-wide map down to the manuscripts behind a single word.

## What this is

This is a transmission-history study. It maps where the manuscripts agree on John's wording and where
they diverge, across more than a thousand years of hand copying. The evidence is copying behaviour, so
the project stays silent on who wrote John and when. Manuscript variation tells you how the text was
transmitted, and that is the question here.

## How it measures stability

A manuscript earns its weight through its pedigree. This build collates 214 Greek witnesses (the full
ECM apparatus catalogues more; this is the continuous-text set in the apparatus files used here), and a
typical verse is attested by around 140, roughly three-quarters of them near-identical Byzantine copies
that descend from a shared ancestor and echo one testimony. Counting them all as independent voices
overstates the evidence by an order of magnitude.

So the headline metric weighs by family. Each manuscript family (f1, f13, Byzantine, Alexandrian, and
a residual "other") casts one plurality vote, and **stability** is the share of families that agree at
a verse, measured only where at least two families are extant. The plain head-count version is kept
alongside for comparison, because the choice to treat the Byzantine majority as one voice is the
mainstream critical-text position and serious scholars contest it. Because Byzantine witnesses dominate
almost everywhere, the effective number of independent family voices is only about 1.6 gospel-wide; the
two measures barely differ on average, yet they reshuffle which verses look firm.

Three more quantities round it out:

- **Instability** is `1 − stability`: how divided the tradition is at a verse.
- **Branch split** flags disagreement that runs *between* families, the deeper kind of variation.
- **Confidence** tracks how much early and independent evidence survives. A verse with a hundred late
  copies but only a handful of early or non-Byzantine witnesses gets flagged, because head-count alone
  hides thin attestation.

Each manuscript counts once per variation unit, so a codex's own corrector can never pull it onto two
sides of the same reading. Orthographic sub-variants count as agreement.

## What it finds

- **Known interpolations land in the right direction.** The Pericope Adulterae (John 7:53-8:11) is
  attested by ~80 witnesses against ~140 for the surrounding text (block permutation p ≈ 1e-4). John 5:4
  appears only in much later copies (median ~1049 CE) and is missing from the earliest (~449 CE,
  p ≈ 1e-4). These serve as the validation gates the whole method has to clear.
- **Chapter 21, often read as a late appendix, shows no distinctive textual instability.** It was
  copied about as faithfully as the rest of John, mid-pack on the family-vote metric and high on the
  raw count, and once confounds are controlled it is not distinctive at all. That cuts against any
  expectation that an appended ending should be textually turbulent in transmission.
- **The Farewell Discourse (John 14-17) reads as stylometrically distinct** from the narrative body in a
  size-matched permutation test. That is a register signal consistent with its genre, an extended
  monologue, and carries no claim about authorship.

Confounds (verse position, coverage, Synoptic parallels) explain only a few percent of the variance, so
most variation is unit-by-unit rather than structural; the surviving effects are small. Full numbers,
with confound controls and robustness checks, land in [`reports/REPORT.md`](reports/REPORT.md)
(auto-generated).

## Data

| Layer | Source | Notes |
|---|---|---|
| Cross-witness apparatus (core) | ECM Greek apparatus of John, positive + negative, 21 TEI-XML chapters | `data/raw/ecm/`, CC&nbsp;BY(-NC) academic |
| Per-MS transcriptions | IGNTP/ITSEE TEI transcriptions of John | `data/raw/`, CC&nbsp;BY 4.0; witness links point here |
| Manuscript dates | INTF *Kurzgefasste Liste* (NTVMR) | `data/raw/ntvmr/`, century estimates |
| Stylometry controls | MorphGNT (Matthew, Luke, John, Romans, 1 John) | function-word Burrows's Delta |
| English orientation text | World English Bible | public domain; tracks the verse for orientation, with the Greek units carrying the variation |

## Run

```bash
uv sync --extra dev
uv run python -m john_tc.pipeline          # raw ECM -> every table, figure, and reports/REPORT.md
uv run python -m john_tc.pipeline --fast   # same, but with lighter bootstrap settings
uv run pytest                              # tests + ground-truth gates
```

Pipeline stages live under `src/john_tc/`:
`ingest → metrics (instability, families, dates, genealogy, weighted) → validate → analysis → report`.

```
config.yaml              # single source of constants (corpus, seeds, thresholds, validation targets)
src/john_tc/
  ingest/apparatus.py    # ECM TEI-XML -> DuckDB collation store (units / readings / attestation)
  metrics/               # instability, families, dates, genealogy, weighted, stability
  analysis/              # confound-controlled regression, stylometry
  validate/              # interpolation gates, genealogy validation, robustness
  site/export_data.py    # precomputed JSON for the dashboard
data/raw/ecm/            # source apparatus (committed)
data/derived/            # DuckDB store (gitignored; regenerable)
```

## Dashboard

A dependency-free static site in `site/` drills from a gospel-wide stability heatmap into individual
verses, each rendered as running Greek with the variation marked inline, then into the variation units,
the competing readings, and the manuscripts behind each (named, dated, and linked to their IGNTP/ITSEE
transcription). It also carries a most-contested-verses list, jump-to-verse search, a colour-blind-safe
heatmap with a weighed/counted toggle, and the validation gates. No backend; the pipeline precomputes
`site/data/*.json`.

```bash
uv run python -m john_tc.site.export_data   # regenerate site data
cd site && python3 -m http.server 8777      # open http://localhost:8777
```

See [`site/README.md`](site/README.md) for deploy notes.

## Reproducibility and validation

The pipeline is seeded and deterministic, so a clean rebuild produces byte-identical output, and it
aborts rather than publish if a validation gate fails. Findings have to survive the interpolation gates,
confound-controlled regression (HC3 robust errors, FDR over the focal hypotheses), and robustness checks
(leave-one-family-out, cluster bootstrap intervals).

The family labels used throughout are the **published** lists (f1 and f13 from the IGNTP *iohannes*
edition, a manual Alexandrian core); the project does not claim to rediscover them from scratch. The
clade-level checks (monophyly, bootstrap support, parameter sensitivity) recover the tight f1 and f13
cores from our own collation, and silhouette scores test whether the coherence distance metric groups
each published family as a real cluster. The deployed clustering isolates the Byzantine mass for
labelling; it is not itself a family reconstruction, and its low agreement with the published labels
(ARI) is reported openly in the [validation report](reports/genealogy/VALIDATION.md). Nulls and small
effects are reported plainly.

## Methods in context

Where this project's choices sit relative to the field's published methodology:

- Pairwise agreement over shared variation units is the CBGM's **pre-genealogical coherence**
  (Mink, INTF; Wachtel 2015): good for *excluding* genealogical relations, not establishing
  them, with high agreement baselines and collation-dependent values (Jongkind 2010; Edmondson
  2019). Distance-based claims here rest on clade and bootstrap evidence, never on a p-value
  over distances, and the tree exports are for network methods (NeighborNet), following
  Spencer, Wachtel & Howe (2002, 2004) — "dendrograms are not genealogies" (Thorpe 2002).
- **Weighing vs counting** descends from Griesbach; its quantitative precedents are Colwell &
  Tune's 70/10 rule and the CBGM's texts-not-manuscripts principle (Wachtel 2015). The
  family-vote metric and the raw head-count are published side by side; the effective-family
  count is the Laakso–Taagepera (1979) inverse-Simpson index, with a label-perturbation
  sensitivity check because family memberships are themselves partly computed.
- **Inference** respects the serial structure of a gospel: chapter-cluster-robust covariances
  and a wild cluster bootstrap are primary (Cameron & Miller 2015; Cameron, Gelbach & Miller
  2008), HC3 is kept as a labelled lower bound, and single-chapter effects (the Prologue) are
  stated as such rather than dressed in pseudo-precise intervals (MacKinnon & Webb).
- **Stylometry** uses function-word Burrows's Delta with published power floors in view
  (Burrows 2002; Evert et al. 2015, 2017; Eder 2017), surface-form and window-size
  sensitivities (Gorman & Gorman 2024), a calibrated null (Kilgarriff 2001), and a
  register-framed reading of the one powered result (Yoffe et al. 2024).
- **Anchors and units**: gates are validated against the two textbook John interpolations
  (Knust & Wasserman 2019 for the Pericope Adulterae; Metzger's commentary for 5:4), and the
  instability metric is a departure-from-NA28 rate per ECM variation unit — a different
  quantity from the singular-readings-per-page scribal-habits tradition (Colwell 1969; Royse
  2008; Head 2004).

## Sources and prior work

This project is a packaging and visualisation layer over other people's scholarship and data. Credit:

- **Data.** IGNTP/INTF *Editio Critica Maior* apparatus of John (Parker, Morrill & Schmid, 2016;
  CC BY-NC 2.5) and the INTF *Kurzgefasste Liste* / NTVMR for dates. NA28 base text.
- **Manuscript families.** Family 1: Welsby, *A Textual Study of Family 1 in the Gospel of John*
  (Birmingham PhD 2011; apparatus edition ANTF 45, De Gruyter 2014; open-access,
  [etheses 3338](https://etheses.bham.ac.uk/id/eprint/3338/)) — the John-specific membership list —
  plus the IGNTP *iohannes* apparatus for four further associates (labelled separately in the
  witness metadata). Family 13: Perrin, *Family 13 in St John's Gospel* (NTTSD 58, Brill 2018);
  our list matches his continuous-text membership exactly.
- **Genealogy / phylogenetics.** Mink's CBGM via Wasserman & Gurry, *A New Approach to Textual
  Criticism* (SBL 2017). Edmondson, *An Analysis of the CBGM Using Phylogenetics* (Birmingham PhD,
  2019; [etheses 9150](https://etheses.bham.ac.uk/id/eprint/9150/)) is the closest prior work on the
  ECM of John, and our witness groupings are compared against his published results. Open tooling:
  [open-cbgm](https://github.com/jjmccollum/open-cbgm) and [teiphy](https://github.com/jjmccollum/teiphy)
  (McCollum & Turnbull, MIT).
- **Interpolations.** Knust & Wasserman, *To Cast the First Stone* (Princeton 2019) for the Pericope
  Adulterae; Metzger's *Textual Commentary* and Willker's online commentary throughout.
- **Orientation text.** World English Bible (public domain).

The methods here (pre-genealogical coherence, phylogenetics, family recovery) are standard; what is
mine is the reproducible, validation-gated, family-weighted **stability map** delivered as an open
dashboard. None of this has been peer-reviewed.
