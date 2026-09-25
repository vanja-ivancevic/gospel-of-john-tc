# Gospel of John — transmission-instability findings (auto-generated)

Regenerate: `uv run python -m john_tc.pipeline`. Every number below traces to the
committed ECM apparatus via the pipeline; nothing is hand-entered.


## Data foundation (real cross-witness collation)
- 10,947 substantive variation units, 1,519,503 witness attestations, 214 Greek witnesses, 879 verses.
- Source: IGNTP/INTF ECM Greek apparatus of John (positive), compared against the NA28 base text (the editorial lemma is not a manuscript and is excluded at ingest); the full ECM apparatus catalogues more witnesses than the continuous-text set collated here.

## Validation gates (must recover known phenomena in the right direction)
- **Pericope Adulterae (7:53–8:11)**: attested by 79 vs 139 MS (Δ=-60, p=0.0018) — PASS.
- **John 5:4 (date test)**: omitters median 449 CE vs includers 1049 CE (Δ=-600 yr, p=0.0001) — PASS (direction and significance; the same boolean the pipeline gates on).
- **Genealogy validation**: PASSED (silhouette + bootstrap + sensitivity; ARI reported descriptively, not gated; see reports/genealogy/VALIDATION.md).

## RQ1 — instability map (flat vs genealogy-aware)
- Most unstable chapters, flat (1 witness=1 vote): [9, 10, 13, 19, 12]
- Most unstable chapters, family-vote (Byz counts once): [9, 10, 19, 14, 13]
- Deepest between-family disagreement (branches split): [19, 9, 13, 16, 10]
- Genealogy-aware metrics separate Byzantine copying noise from deep branch-level variation; figure: reports/instability/chapter_instability_flat_vs_genealogy.png.

## RQ2 — what explains the variation? (confound-controlled, verse-level, HC3, FDR)
- Confounds explain little overall (R²=0.037) — most variation is unit-idiosyncratic.
- **Synoptic parallels → more between-family disagreement** (β=+0.031, p_fdr=0.019): harmonisation pressure; the chapter-cluster bootstrap CI (0.0019, 0.0487) excludes zero, so the effect is robust.
- **Prologue distinctively stable** across branches (β=-0.091, p_fdr=4.9e-05), robust to confounds.
- Section adds signal beyond confounds (Wald χ²=23.469, p=3.22e-05) — entirely Prologue-driven; ch21/Farewell not distinctive.

## Textual-stability map (complement of instability)
- Family-vote stability (headline, 'weighed' — one family one vote) mean = 0.963; raw consensus ('counted', every witness equal) = 0.959; 6,727/10,605 scored units (63% of the 10,947 substantive units) are near-unanimous by raw count, 8,771 have all families agreeing.
- Most stable chapters (family-vote): [15, 3, 17, 1, 5]; least stable: [19, 10, 13, 18, 6].
- Family internal homogeneity: {'f1': 0.745, 'f13': 0.83, 'Byz': 0.636, 'Alexandrian': 0.667}.

## Robustness (do the findings survive resampling/perturbation?)
- **Overall robust: True.** Leave-one-family Spearman ≥ 0.884 (map not driven by any one family).
- Prologue-stable coefficient bootstrap CI (-0.1108, -0.0737) (robustly negative: True). Synoptic CI (0.0019, 0.0487) (excludes zero under the chapter-cluster bootstrap, so the harmonisation effect is robust).
- Ch21 stays low under every family drop (True); its bootstrap CI overlaps the median, so it is 'not elevated', not 'uniquely most stable'.

## RQ4 — stylometry (function-word Burrows's Delta; register/genre only, not authorship)
- Method validated: large-sample same-author Δ=0.75 vs different-author Δ=1.30 (separates authors).
- Size-matched **permutation test** (BH-corrected over 3 sections): prologue p_fdr=0.1038; farewell p_fdr=0.0006**(seam)**; ch21 p_fdr=0.7399.
- Register-distinct sections (size-matched permutation, BH-corrected): farewell. A register signal consistent with genre; no authorship or source claim.

## Notable findings
- Chapter 21, often read as a late appendix, shows no distinctive textual instability: it was copied about as faithfully as the rest of John (mid-pack on the family-vote metric, high on the raw count), and after confound controls it is not distinctive at all.
- Stability and instability track scribal transmission, so they speak to how the text was copied, not to when or by whom it was composed.

## Scope / honesty
- This is a transmission-history study. Manuscript data records scribal copying, so the project makes no claim about composition date or authorship.
- The genealogy here is our own pre-genealogical coherence, computed from the collation and checked against the published family lists.

## Sources and prior work
- Data: IGNTP/INTF ECM apparatus of John (Parker, Morrill & Schmid 2016, CC BY-NC 2.5); INTF Kurzgefasste Liste / NTVMR (dates); NA28 base text.
- Families: IGNTP *iohannes* + Welsby 2014 (ANTF 45) for Family 1; Perrin 2018 (NTTSD 58) for Family 13.
- Genealogy/phylogenetics: CBGM (Wasserman & Gurry 2017); Edmondson 2019 (Birmingham PhD) on the ECM of John, used as the independent-method comparison; open-cbgm and teiphy (McCollum & Turnbull) for tooling.
- Pericope Adulterae: Knust & Wasserman 2019. Orientation text: World English Bible (PD).
- Methods are standard; the contribution is the reproducible, validation-gated, family-weighted stability map. Not peer-reviewed.