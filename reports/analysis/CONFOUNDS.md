# RQ2 — confound-controlled regression of textual instability

Controls: coverage, verse length (tokens, MorphGNT), lectionary use, **and number of families** (the between-family-split outcome mechanically rises with how many families are co-extant, so family count is a confound, not just raw coverage). Unit of analysis = verse.

**Inference under dependence.** Adjacent verses share scribes, coverage patches and discourse structure, so the PRIMARY standard errors are chapter-cluster-robust (Cameron & Miller 2015, *J. Hum. Res.* 50:317); HC3 addresses heteroskedasticity only and is kept as a labelled secondary — an independence-assuming LOWER bound on uncertainty (its p-values are smaller precisely where they assume too much). With 21 chapters the cluster asymptotics are themselves marginal, so the focal terms that span several chapters also carry a restricted wild cluster bootstrap p-value (Cameron, Gelbach & Miller 2008, *REStat* 90:414). A dummy carried by a SINGLE chapter (prologue, ch21) has a computable cluster-robust t, but it leans on that one cluster, and the wild cluster bootstrap cannot independently validate it: with one treated cluster the bootstrap t merely flips sign with that cluster's Rademacher weight (MacKinnon & Webb), so those terms are excluded from the bootstrap and read with the single-cluster caveat. BH-FDR runs over the focal hypotheses across both outcomes (independence-assuming family).

An unweighted fractional quasi-binomial logit GLM with the same cluster-robust covariance is the functional-form sensitivity check (the outcome is a bounded proportion); where it disagrees with the OLS line, that is stated rather than buried.

## DV: between_family_split  (n=866 of 879 verses; 13 excluded: no family metrics — verse not covered by any labelled family at a multi-family unit; 21 clusters)

- R² full = 0.0366, R² confounds-only = 0.0224
- Section adds signal beyond confounds? **True** (Wald χ²=23.469, HC3 p=3.225e-05; labelled independence-assuming — the CRVE Wald for this test is dominated by the single-treated-cluster prologue dummy and is not credible: χ²=204.071, p=5.6e-44)
- VIF (collinearity): {'coverage_z': 2.84, 'verse_length_z': 1.02, 'n_lectionaries_z': 2.82, 'n_families_z': 1.07, 'synoptic': 1.07}

| predictor | coef (β) | p (cluster, primary) | p (HC3, lower bound) | p (FDR, HC3 family) |
|--|--|--|--|--|
| C(section, Treatment('body'))[T.appendix] | +0.0141 | 0.3796 | 0.5492 | 0.6818 |
| C(section, Treatment('body'))[T.farewell] | +0.0064 | 0.6165 | 0.5966 | 0.6818 |
| C(section, Treatment('body'))[T.prologue] | -0.0906 | 0 | 0 | 0 |
| coverage_z | +0.0115 | 0.1695 | 0.148 | 0.2369 |
| verse_length_z | -0.0090 | 0.0343 | 0.0211 | 0.0564 |
| n_lectionaries_z | -0.0160 | 0.0382 | 0.0641 | 0.1283 |
| n_families_z | +0.0011 | 0.8111 | 0.7704 | 0.7704 |
| synoptic | +0.0311 | 0.0021 | 0.0047 | 0.0187 |

Restricted wild cluster bootstrap (B=5000, Rademacher by chapter): synoptic: p=0.02959, C(section, Treatment('body'))[T.farewell]: p=0.6543. Terms active in a single chapter (prologue, ch21) are omitted by design — see the inference note above.

GLM (fractional logit, cluster-robust) sensitivity on focal terms: synoptic: β=+0.258, p=0.0016, C(section, Treatment('body'))[T.appendix]: β=+0.110, p=0.466, C(section, Treatment('body'))[T.farewell]: β=+0.048, p=0.684, C(section, Treatment('body'))[T.prologue]: β=-1.357, p=0

## DV: family_instability  (n=866 of 879 verses; 13 excluded: no family metrics — verse not covered by any labelled family at a multi-family unit; 21 clusters)

- R² full = 0.0081, R² confounds-only = 0.004
- Section adds signal beyond confounds? **False** (Wald χ²=3.974, HC3 p=0.2643; labelled independence-assuming — the CRVE Wald for this test is dominated by the single-treated-cluster prologue dummy and is not credible: χ²=23.172, p=3.7e-05)
- VIF (collinearity): {'coverage_z': 2.84, 'verse_length_z': 1.02, 'n_lectionaries_z': 2.82, 'n_families_z': 1.07, 'synoptic': 1.07}

| predictor | coef (β) | p (cluster, primary) | p (HC3, lower bound) | p (FDR, HC3 family) |
|--|--|--|--|--|
| C(section, Treatment('body'))[T.appendix] | -0.0158 | 0.5 | 0.6071 | 0.6855 |
| C(section, Treatment('body'))[T.farewell] | +0.0147 | 0.1818 | 0.2477 | 0.6855 |
| C(section, Treatment('body'))[T.prologue] | -0.0238 | 0.0159 | 0.3198 | 0.6855 |
| coverage_z | +0.0083 | 0.4957 | 0.4135 | 0.6855 |
| verse_length_z | +0.0062 | 0.1252 | 0.1301 | 0.6855 |
| n_lectionaries_z | -0.0064 | 0.5431 | 0.4874 | 0.6855 |
| n_families_z | -0.0017 | 0.7411 | 0.6855 | 0.6855 |
| synoptic | +0.0046 | 0.7387 | 0.6786 | 0.6855 |

Restricted wild cluster bootstrap (B=5000, Rademacher by chapter): synoptic: p=0.7618, C(section, Treatment('body'))[T.farewell]: p=0.2625. Terms active in a single chapter (prologue, ch21) are omitted by design — see the inference note above.

GLM (fractional logit, cluster-robust) sensitivity on focal terms: synoptic: β=+0.028, p=0.736, C(section, Treatment('body'))[T.appendix]: β=-0.102, p=0.47, C(section, Treatment('body'))[T.farewell]: β=+0.087, p=0.187, C(section, Treatment('body'))[T.prologue]: β=-0.152, p=0.011

## Focal hypotheses — FDR across both outcomes (independence-assuming family)

| outcome | term | p (HC3) | p (FDR) | survives at α=0.05 |
|--|--|--|--|--|
| between_family_split | synoptic | 0.004663 | 0.01865 | yes |
| between_family_split | C(section, Treatment('body'))[T.appendix] | 0.5492 | 0.6786 | no |
| between_family_split | C(section, Treatment('body'))[T.farewell] | 0.5966 | 0.6786 | no |
| between_family_split | C(section, Treatment('body'))[T.prologue] | 6.173e-06 | 4.939e-05 | yes |
| family_instability | synoptic | 0.6786 | 0.6786 | no |
| family_instability | C(section, Treatment('body'))[T.appendix] | 0.6071 | 0.6786 | no |
| family_instability | C(section, Treatment('body'))[T.farewell] | 0.2477 | 0.6397 | no |
| family_instability | C(section, Treatment('body'))[T.prologue] | 0.3198 | 0.6397 | no |

Multi-chapter focal terms — cluster-robust evidence (primary): between_family_split/synoptic: p_cluster=0.0021, p_wcb=0.02959; between_family_split/C(section, Treatment('body'))[T.farewell]: p_cluster=0.6165, p_wcb=0.6543; family_instability/synoptic: p_cluster=0.7387, p_wcb=0.7618; family_instability/C(section, Treatment('body'))[T.farewell]: p_cluster=0.1818, p_wcb=0.2625
