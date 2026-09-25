# Genealogy validation

Witnesses: 169 | informative units: 1310 | labelled (ground truth): 67 | bootstrap B = 100 | median pairwise agreement over informative units: 58.6%

**VERDICT: PASSED**

> Note on the agreement figure: by construction the distance matrix lives entirely in the below-baseline tail — units where nearly everyone agrees are filtered out — so the raw baselines quoted in the CBGM literature (83-97% over all variant places) are not comparable to it.

## 0. Where the method sits in the literature
- Pairwise agreement over shared units is the CBGM's **pre-genealogical coherence** (Mink, INTF): 'negative genealogical statements with a high degree of objectivity' — it excludes relations rather than establishing them. Typical agreement baselines run 83–97% (Edmondson 2019, tables on John), and values are collation-dependent (Jongkind 2010; Edmondson 2019 ch. 9). The contested-unit filters here (≥30 extant, <90% modal, ≥100 shared units) are a baseline correction; the CBGM's own fragment exclusion (witnesses below ~50% shared places) is looser in one direction, stricter in another.
- **Dendrograms are not genealogies** (Thorpe 2002); on a contaminated tradition ensemble trees carry heavy homoplasy (Spencer, Wachtel & Howe 2002). Distances here support clade-level recovery claims only.
- The asserted labels are checked against the published John-specific lists (section 0b); the Byzantine ground truth is independent (the IGNTP Byzantine bundle).

## 0b. Family-list provenance (asserted labels vs published studies)
- **Family 1** — Welsby (Birmingham PhD 2011; apparatus edition ANTF 45, De Gruyter 2014) accepts 15 members in John. Collated here: 14; not collated (cannot vote): ['205']. The IGNTP iohannes apparatus additionally lists 138, 357, 994, 2575, which Welsby's John-specific study does not confirm; they are labelled `igntp_iohannes_apparatus` (not `welsby_2014`) in the witness metadata.
- **Family 13** — matches Perrin (NTTSD 58, 2018) exactly (10 members; his tight core 13/346/543/826/828).
- **Alexandrian** — our construction from the standard early-witness set; no published John-specific membership list exists, hence `manual`. Text-type language is avoided accordingly (cf. the abandoned 'Caesarean' hypothesis).

> **What this validates (and what it does not).** The f1/f13 ground-truth labels are the published IGNTP lists that we also use to *assign* those families, so silhouette/ARI test whether our distance metric *groups* the published families as real clusters — they do **not** independently validate the assignment (that is asserted from the lists). The Byzantine ground truth is independent (the IGNTP Byzantine bundle) and is gated via silhouette. ARI is reported at the **deployed** cut (k = genealogy.n_clusters), not the best-of-sweep, to avoid a multiple-comparisons artifact.

> **About the deployed cut.** At k = 12, 67 of 67 labelled witnesses fall in ONE cluster (ARI = 0.0, V-measure = 0.0). The deployed cut isolates the Byzantine mass for labelling ('Byz' is a proxy label: non-outlier mass, only partly verified); it is NOT a recovered family structure. The family-recovery evidence is the clade-level material: monophyly, bootstrap support, known pairs, and parameter sensitivity.

## 1. Silhouette of official families (>0 = real cluster in our distances)
- Alexandrian: +0.345
- Byz: +0.306
- f1: +0.236
- f13: +0.596
- overall: +0.334

## 2. Bootstrap clade support (fraction of resamples forming the clade)
- f1_core: 100%
- f13: 100%
- f1_full: 0%
- Byz: 0%

## 3. Known-pair nearest neighbours
- P75->nearest: [('03', 0.183), ('029', 0.209)]
- 1->nearest: [('1582', 0.031)]
- 13->nearest: [('826', 0.065)]

## 4. Cluster match vs official labels: ARI=0.0, V-measure=0.0 at deployed k=12 (descriptive best-of-sweep: ARI=0.657 at k=28)

## 5. Parameter sensitivity (f1/f13 recovered?)
| max_modal | min_overlap | n_units | f1 | f13 |
|--|--|--|--|--|
| 0.85 | 50 | 983 | True | True |
| 0.85 | 100 | 983 | True | True |
| 0.85 | 200 | 983 | True | True |
| 0.9 | 50 | 1310 | True | True |
| 0.9 | 100 | 1310 | True | True |
| 0.9 | 200 | 1310 | True | True |
| 0.95 | 50 | 1998 | True | True |
| 0.95 | 100 | 1998 | True | True |
| 0.95 | 200 | 1998 | True | True |

## 6. Independent-method comparison (Edmondson 2019)
Edmondson, *An Analysis of the CBGM Using Phylogenetics* (Birmingham PhD, 2019), ran an independent **Bayesian phylogenetic** analysis on the ECM of John. We cannot reproduce his exact tree (his John 18 input collation is not public), so this is a qualitative comparison of whether two unrelated methods recover the same structure:
- **Family 1** is a well-supported clade for him; here it recovers with 100% bootstrap support and a positive silhouette.
- **Family 13** likewise: he finds a strong f13 clade (his data even has an f13 sub-tree); here 100% bootstrap support.
- **P75 with the Alexandrian witnesses** (the classic P75–Vaticanus affinity): our nearest neighbours for P75 are [('03', 0.183), ('029', 0.209)].
An independent method recovering the same families is evidence the groupings are real and not an artifact of our coherence metric. Method and tooling: open-cbgm and teiphy (McCollum & Turnbull); our own NJ tree and NEXUS matrices are exported alongside this report for anyone wanting to rerun NeighborNet or a Bayesian analysis.

## 7. Collation-independence check (Levenshtein-weighted agreement; Edmondson 2019)
Edmondson's critique: pre-genealogical coherence is 'entirely at the mercy of the collation' — the binary same-reading/different-reading judgement. Here agreement is reweighted by normalized Levenshtein similarity between the chosen readings' texts (same reading = 1; different readings = their textual similarity), so near-identical readings count as near-agreements. Reported, not gated — the deployed metrics use the binary distance:
- Pearson r (binary vs weighted distances, upper triangle): **0.9651**.
- Clade recovery under the weighted distance: {'f1_core': True, 'f13': True}.
- Known pairs under the weighted distance: {'P75->nearest': [('03', 0.072), ('029', 0.097)], '1->nearest': [('1582', 0.013)], '13->nearest': [('826', 0.015)]}.

## 8. Unit-level anchor comparison (Edmondson's published John 18 counts)
Edmondson (ch. 5) reports, for his John 18 Bayesian input: 1<->1582 differ in 7 variant units; 69<->124 in 17; the outsider 1654 vs 69 in 33 ('a remote cousin at best'); max pairwise within f13 = 27. Our counts use the same firsthand-picked readings over our units (different input set, so compare ORDERINGS, not values):

| pair | ours ch18 diff | ours full-gospel diff | co-extant units |
|--|--|--|--|
| 1<->1582 | 2 | 62 | 9849 |
| 69<->124 | 19 | 563 | 9751 |
| 1654<->69 | 40 | 888 | 9711 |
| f13 max pairwise (69<->1689) | 28 | 591 | |

The directional claim survives if the core pairs differ far less than the outsider pair and if our f13 max stays modest, mirroring Edmondson's published pattern.