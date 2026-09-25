# Gospel of John — transmission-instability findings (auto-generated)

Regenerate: `uv run python -m john_tc.pipeline`. Every number below traces to the
committed ECM apparatus via the pipeline; nothing is hand-entered.


## Data foundation (real cross-witness collation)
- 10,947 substantive variation units, 1,519,503 witness attestations, 214 Greek witnesses, 879 verses.
- Source: IGNTP/INTF ECM Greek apparatus of John (positive), compared against the NA28 base text (the editorial lemma is not a manuscript and is excluded at ingest); the full ECM apparatus catalogues more witnesses than the continuous-text set collated here. Snapshot hashes: data/raw/ecm/PROVENANCE.md.

## Validation gates (must recover known phenomena in the right direction)
- **Pericope Adulterae (7:53–8:11)**: attested by 79 vs 139 MS in THIS ECM continuous-text subset (Δ=-60, p=0.0018, block permutation) — PASS; excluding the boundary verses True (p=0.0031). Whole-tradition counts run far higher (≈1,449 including vs ≈268 absent; Knust & Wasserman 2019 lineage); f1 relocates the passage after John 21:25 and f13 after Luke 21:38, so relocators count as absent at the locus (a coverage statement, not a manuscript-count claim).
- **John 5:4 (date test)**: omitters median 449 CE (IQR 349–1049) vs includers 1049 CE (IQR 949–1249); Δ=-600 yr, p=0.0001 — PASS (direction and significance; the same boolean the pipeline gates on). Liste dates are interval-censored palaeographic estimates (Orsini & Clarysse 2012); the censoring sensitivity (latest-possible dates) gives p=0.0001.
- **Genealogy validation**: PASSED (silhouette + bootstrap + sensitivity; ARI reported descriptively, not gated; see reports/genealogy/VALIDATION.md).

## RQ1 — instability map (flat vs genealogy-aware)
- Most unstable chapters, flat (1 witness=1 vote): [9, 10, 13, 19, 12]
- Most unstable chapters, family-vote (Byz counts once): [9, 10, 19, 14, 13]
- Deepest between-family disagreement (branches split): [19, 9, 13, 16, 10]
- Genealogy-aware metrics separate Byzantine copying noise from deep branch-level variation; figure: reports/instability/chapter_instability_flat_vs_genealogy.png.

## RQ2 — what explains the variation? (confound-controlled, verse-level, HC3, FDR)
- Confounds explain little overall (R²=0.037) — most variation is unit-idiosyncratic.
- **Synoptic parallels → more between-family disagreement** (β=+0.031): harmonisation pressure. Primary evidence is chapter-cluster-robust (p=0.0021; Cameron & Miller 2015) and survives the restricted wild cluster bootstrap (p=0.0296; Cameron, Gelbach & Miller 2008); the cluster-robust GLM agrees (β=+0.258, p=0.0016).
- **Prologue distinctively stable** across branches (β=-0.091, HC3-based FDR p=4.9e-05). Caveat stated plainly: the indicator is carried by a single chapter, so no cluster-level resample can independently confirm it; the HC3 bound assumes verse-level independence and is a lower bound on uncertainty. The effect is large (≈10 points of between-family disagreement) and stable under every family drop.
- Section adds signal beyond confounds (Wald χ²=23.469, HC3 p=3.22e-05, labelled independence-assuming) — entirely Prologue-driven; ch21/Farewell not distinctive.

## Textual-stability map (complement of instability)
- Family-vote stability (headline, 'weighed' — one family one vote) mean = 0.963; raw consensus ('counted', every witness equal) = 0.959; 6,727/10,605 scored units (63% of the 10,947 substantive units) are near-unanimous by raw count, 8,771 have all families agreeing.
- Most stable chapters (family-vote): [15, 3, 17, 1, 5]; least stable: [19, 10, 13, 18, 6].
- Family internal homogeneity: {'f1': 0.745, 'f13': 0.83, 'Byz': 0.636, 'Alexandrian': 0.667}.

## Robustness (do the findings survive resampling/perturbation?)
- **Overall robust: True.** Leave-one-family Spearman ≥ 0.884 (map not driven by any one family).
- Synoptic coefficient wild-cluster-bootstrap CI (0.0129, 0.0488) (excludes zero; 8+ treated chapters, so the design is sound). The Prologue coefficient gets no bootstrap CI by design: a single treated chapter makes the resample degenerate-tight (MacKinnon & Webb), so its claim rests on effect size and the single-cluster-robust t.
- Ch21 stays in the bottom third of chapters under every family drop (True); its within-chapter CI overlaps the gospel median, so it is 'not elevated', not 'statistically lowest' — the two statements are reported separately in ROBUSTNESS.md.
- Confidence flags are stable under label perturbation: reclassifying Byz/other witnesses at rate 0.05 flips only 3.19% of flags (median |Δ effective families| = 0.157).

## RQ4 — stylometry (function-word Burrows's Delta; register/genre only, not authorship)
- Method validated: large-sample same-author Δ=0.75 vs different-author Δ=1.30 (separates authors).
- Size-matched **permutation test** (BH-corrected over 3 sections): prologue p_fdr=0.1038; farewell p_fdr=0.0006**(seam)**; ch21 p_fdr=0.7399.
- Register-distinct sections (size-matched permutation, BH-corrected): farewell. Register-matched verification: the within-John narrative-to-discourse gap (0.918) sits in the same band as the control gospels' own gaps (Mt 0.847, Lk 0.778), consistent with a generic register effect; the imposter score (0.786, p=0.1099) leans toward clinging to its own book without reaching significance. Register reading retained; no authorship claim.

## Notable findings
- Chapter 21, often read as a late appendix, shows no distinctive textual instability: it was copied about as faithfully as the rest of John (mid-pack on the family-vote metric, high on the raw count), and after confound controls it is not distinctive at all.
- Stability and instability track scribal transmission, so they speak to how the text was copied, not to when or by whom it was composed.

## Method in context (what the field does, and where this sits)
- Pairwise agreement over shared variation units is the CBGM's **pre-genealogical coherence** (Mink, INTF): it yields negative genealogical statements with high objectivity and does not establish ancestry; agreement baselines run high (83–97% in Edmondson's John tables), and values are collation-dependent (Jongkind 2010; Edmondson 2019). Our contested-unit filters act as a baseline correction; distance-based claims are carried by clade/bootstrap evidence, not p-values on distances.
- **Dendrograms are not genealogies** (Thorpe 2002); ensemble trees on a contaminated tradition carry heavy homoplasy (Spencer, Wachtel & Howe 2002: RC=0.19, 10,000+ equally parsimonious trees). The clustering here isolates the Byzantine mass for labelling and is not read as a stemma.
- **Weighing vs counting** goes back to Griesbach; the quantitative precedents are Colwell & Tune's 70/10 grouping rule and the CBGM's texts-not-manuscripts counting (Wachtel 2015). The family-vote metric is reported beside the raw head-count for exactly the reason that literature gives.
- **Dependence-aware inference**: verse-level HC3 errors assume independence that adjacent verses violate (Cameron & Miller 2015); chapter-cluster covariances and the wild cluster bootstrap are primary (Cameron, Gelbach & Miller 2008), with the single-treated-chapter limitation stated for the Prologue (MacKinnon & Webb).
- **Effective number of families** is the Laakso–Taagepera (1979) inverse-Simpson index; it treats families as equally distinct (they are genealogically related) and is sensitive to membership estimates — hence the perturbation check in ROBUSTNESS.md.
- **Stylometry**: function-word Delta at 200-token windows sits below published attribution floors (Eder 2017: ~2,000 tokens for a clear signal; 500-token verification floor), so Prologue/ch21 results are reported as underpowered; Delta responds to register as much as authorship (Kilgarriff 2001; Yoffe et al. 2024), which is how the Farewell result is read.
- **Scribal-habits units**: the field quantifies singular readings per page (Colwell 1969; Royse 2008; Head 2004 for John), a different quantity from this project's departure-from-NA28 rate per variation unit; the two are not interchangeable.
## Scope / honesty
- This is a transmission-history study. Manuscript data records scribal copying, so the project makes no claim about composition date or authorship.
- The genealogy here is our own pre-genealogical coherence, computed from the collation and checked against the published family lists.

## Sources and prior work
- Data: IGNTP/INTF ECM apparatus of John (Parker, Morrill & Schmid 2016, CC BY-NC 2.5); INTF Kurzgefasste Liste / NTVMR (dates); NA28 base text.
- Families: IGNTP *iohannes* + Welsby 2014 (ANTF 45) for Family 1; Perrin 2018 (NTTSD 58) for Family 13.
- Genealogy/phylogenetics: CBGM (Wasserman & Gurry 2017); Edmondson 2019 (Birmingham PhD) on the ECM of John, used as the independent-method comparison; open-cbgm and teiphy (McCollum & Turnbull) for tooling.
- Pericope Adulterae: Knust & Wasserman 2019. Orientation text: World English Bible (PD).
- Methods are standard; the contribution is the reproducible, validation-gated, family-weighted stability map. Not peer-reviewed.