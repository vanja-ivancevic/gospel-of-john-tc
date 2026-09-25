# RQ2 — confound-controlled regression of textual instability

Controls: coverage, verse length (tokens, MorphGNT), lectionary use, **and number of families** (the between-family-split outcome mechanically rises with how many families are co-extant, so family count is a confound, not just raw coverage). Unit of analysis = verse. OLS with HC3 robust SEs is the headline; an unweighted fractional quasi-binomial logit GLM is reported as a functional-form sensitivity check (the outcome is a bounded proportion).

## DV: between_family_split  (n=866 of 879 verses; 13 excluded: no family metrics — verse not covered by any labelled family at a multi-family unit)

- R² full = 0.0366, R² confounds-only = 0.0224
- Section adds signal beyond confounds? **True** (Wald χ²=23.469, p=3.225e-05)
- VIF (collinearity): {'coverage_z': 2.84, 'verse_length_z': 1.02, 'n_lectionaries_z': 2.82, 'n_families_z': 1.07, 'synoptic': 1.07}

| predictor | coef (β) | p | p (FDR, within model) |
|--|--|--|--|
| C(section, Treatment('body'))[T.appendix] | +0.0141 | 0.5492 | 0.6818 |
| C(section, Treatment('body'))[T.farewell] | +0.0064 | 0.5966 | 0.6818 |
| C(section, Treatment('body'))[T.prologue] | -0.0906 | 0 | 0 |
| coverage_z | +0.0115 | 0.148 | 0.2369 |
| verse_length_z | -0.0090 | 0.0211 | 0.0564 |
| n_lectionaries_z | -0.0160 | 0.0641 | 0.1283 |
| n_families_z | +0.0011 | 0.7704 | 0.7704 |
| synoptic | +0.0311 | 0.0047 | 0.0187 |

GLM (fractional logit) sensitivity on focal terms: synoptic: β=+0.258, p=0.349, C(section, Treatment('body'))[T.appendix]: β=+0.110, p=0.889, C(section, Treatment('body'))[T.farewell]: β=+0.048, p=0.885, C(section, Treatment('body'))[T.prologue]: β=-1.357, p=0.288

## DV: family_instability  (n=866 of 879 verses; 13 excluded: no family metrics — verse not covered by any labelled family at a multi-family unit)

- R² full = 0.0081, R² confounds-only = 0.004
- Section adds signal beyond confounds? **False** (Wald χ²=3.974, p=0.2643)
- VIF (collinearity): {'coverage_z': 2.84, 'verse_length_z': 1.02, 'n_lectionaries_z': 2.82, 'n_families_z': 1.07, 'synoptic': 1.07}

| predictor | coef (β) | p | p (FDR, within model) |
|--|--|--|--|
| C(section, Treatment('body'))[T.appendix] | -0.0158 | 0.6071 | 0.6855 |
| C(section, Treatment('body'))[T.farewell] | +0.0147 | 0.2477 | 0.6855 |
| C(section, Treatment('body'))[T.prologue] | -0.0238 | 0.3198 | 0.6855 |
| coverage_z | +0.0083 | 0.4135 | 0.6855 |
| verse_length_z | +0.0062 | 0.1301 | 0.6855 |
| n_lectionaries_z | -0.0064 | 0.4874 | 0.6855 |
| n_families_z | -0.0017 | 0.6855 | 0.6855 |
| synoptic | +0.0046 | 0.6786 | 0.6855 |

GLM (fractional logit) sensitivity on focal terms: synoptic: β=+0.028, p=0.907, C(section, Treatment('body'))[T.appendix]: β=-0.102, p=0.874, C(section, Treatment('body'))[T.farewell]: β=+0.087, p=0.746, C(section, Treatment('body'))[T.prologue]: β=-0.152, p=0.809

## Focal hypotheses — FDR across both outcomes (the correct test family)

| outcome | term | p | p (FDR) | survives at α=0.05 |
|--|--|--|--|--|
| between_family_split | synoptic | 0.004663 | 0.01865 | yes |
| between_family_split | C(section, Treatment('body'))[T.appendix] | 0.5492 | 0.6786 | no |
| between_family_split | C(section, Treatment('body'))[T.farewell] | 0.5966 | 0.6786 | no |
| between_family_split | C(section, Treatment('body'))[T.prologue] | 6.173e-06 | 4.939e-05 | yes |
| family_instability | synoptic | 0.6786 | 0.6786 | no |
| family_instability | C(section, Treatment('body'))[T.appendix] | 0.6071 | 0.6786 | no |
| family_instability | C(section, Treatment('body'))[T.farewell] | 0.2477 | 0.6397 | no |
| family_instability | C(section, Treatment('body'))[T.prologue] | 0.3198 | 0.6397 | no |
