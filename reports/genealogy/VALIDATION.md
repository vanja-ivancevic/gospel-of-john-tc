# Validation of the manuscript groups

**Overall: PASSED**

| check | requirement | result |
|--|--|--|
| clade_support | Family 1 and Family 13 exact in at least 70% of resampled trees | pass |
| silhouette | every voting group has mean silhouette of at least 0.15 and at most 10% negative members | pass |
| median_ari | median adjusted Rand index of at least 0.4 | pass |
| anchors | 05, 029, 070, 083, 33, P45 are not labelled Byzantine; 35, 18, 07, 045 are | pass |
| no_fragments | every voting manuscript has measured distances to most others | pass |

All checks read one matrix of agreements, so they support each other less than separate sources would. The Family 1 and Family 13 labels come from published lists, and the checks ask whether this collation recovers those lists.

## 1. Evidence

Agreement is measured at 1189 contested places (at least 30 manuscripts extant, commonest reading below 90%). 166 manuscripts share enough of them to be compared; the median pair agrees at 60.8%. Places where nearly all agree are left out, so these figures are lower than the agreements usually quoted for whole texts. Spelling forms of one reading count as agreement.

Too fragmentary to compare, although above 200 units: 0109, 024, 026, 050, 065, 078, 086, 1010S, L1000S, L640S, P5, P59, P6, P60.

471 of 13695 pairs share fewer than 100 contested places. Silhouettes leave them out. The trees need a value for every pair, so there each is estimated from the 5 closest relatives on either side. Hiding 400 measured pairs and estimating them in the same way gives a mean absolute error of 0.040 (bias -0.034). Manuscripts with ten or more unmeasured pairs: 0290 (70), P45 (67), 083 (61), 213S (51), L1091S (47), 05S (43), 054 (31), L1076S (28), 118S (27), 029 (25), 063 (23), 032S (22), 070 (21), 1571 (19), 869 (14), L1077 (14), L1082 (14), 2790 (13), 430 (13), 0233 (12), 1253 (12), 892S (12), 04 (11), 1571S (11), 317 (10).

## 2. Sources of the labels

- **Family 1**: Welsby (PhD, Birmingham, etheses 3338; ANTF 45, 2014) for 1, 118, 1192, 1210, 1278, 1582, 209, 2193, 22, 2372, 2713, 2886, 565, 884; the IGNTP family apparatus for 138, 357, 994, 2575, which were not among her manuscripts and which Post (Evangelical Textual Criticism blog, 2021) places with 884. Of Welsby's 17 manuscripts, 131 and 872 are left out as weak or doubtful members, and 205 is not in this collation; 2886 is the one she cites as 205abs. Subgroups: core 1, 1582, 565, 884, 2193; Venice 118, 209, 2713, 2886; catena 138, 357, 994, 2575; 22-subgroup 22, 1192, 1210, 1278, 2372. Welsby (ch. 4) derives the 22-subgroup from a lost manuscript heavily corrected to the Byzantine text; it casts no vote.
- **Family 13**: Perrin (PhD, Birmingham, etheses 4482; NTTSD 58, 2018).
- **Alexandrian**: our own list of standard early witnesses (P66, P75, 01, 03, 019, 04, 032), joined by manuscripts with a matching profile. No published list for John exists.
- **Byzantine**: earned by profile, that is by agreement with the consensus of the IGNTP Byzantine bundle where that consensus departs from the early witnesses.
- **mixed**: not clearly in one group; many are mostly Byzantine. No vote.

Labels: Byzantine 84, fragment 70, mixed 44, Family 1 18, Alexandrian 10, Family 13 10. Voting: 117.

## 3. Silhouettes

A positive value means that a manuscript is nearer to its own group than to any other. Measured pairs only, labels as used in the analysis. Each manuscript is scored over the whole Gospel, and so is 01, which votes in part of it (section 7).

| group | manuscripts | mean | lowest | negative members |
|--|--|--|--|--|
| Alexandrian | 10 | 0.378 | 0.181 | none |
| Byzantine | 84 | 0.345 | 0.155 | none |
| Family 1 | 13 | 0.481 | 0.343 | none |
| Family 13 | 10 | 0.613 | 0.417 | none |

| group | manuscript | silhouette | nearest other group |
|--|--|--|--|
| Alexandrian | 01 | 0.181 | Family 1 |
| Alexandrian | 032S | 0.314 | Family 1 |
| Alexandrian | 032 | 0.338 | Family 1 |
| Alexandrian | P66 | 0.343 | Family 1 |
| Alexandrian | 029 | 0.379 | Family 1 |
| Alexandrian | 019 | 0.396 | Family 1 |
| Alexandrian | 04 | 0.399 | Family 1 |
| Alexandrian | 083 | 0.440 | Family 1 |
| Alexandrian | P75 | 0.490 | Family 1 |
| Alexandrian | 03 | 0.503 | Family 1 |
| Family 1 | 2713 | 0.343 | Byzantine |
| Family 1 | 2193 | 0.357 | Byzantine |
| Family 1 | 2575 | 0.434 | Byzantine |
| Family 1 | 118 | 0.465 | Byzantine |
| Family 1 | 357 | 0.484 | Byzantine |
| Family 1 | 2886 | 0.497 | Byzantine |
| Family 1 | 138 | 0.499 | Byzantine |
| Family 1 | 209 | 0.508 | Byzantine |
| Family 1 | 884 | 0.516 | Byzantine |
| Family 1 | 994 | 0.521 | Byzantine |
| Family 1 | 1 | 0.535 | Alexandrian |
| Family 1 | 565 | 0.544 | Byzantine |
| Family 1 | 1582 | 0.549 | Alexandrian |
| Family 13 | 124 | 0.417 | Byzantine |
| Family 13 | 1689 | 0.499 | Byzantine |
| Family 13 | 69 | 0.507 | Byzantine |
| Family 13 | 983 | 0.590 | Byzantine |
| Family 13 | 788 | 0.628 | Byzantine |
| Family 13 | 346 | 0.655 | Byzantine |
| Family 13 | 828 | 0.692 | Byzantine |
| Family 13 | 13 | 0.698 | Byzantine |
| Family 13 | 543 | 0.717 | Byzantine |
| Family 13 | 826 | 0.729 | Byzantine |
| Byzantine | L253 | 0.155 | Family 13 |
| Byzantine | 173 | 0.175 | Family 13 |
| Byzantine | 807 | 0.183 | Family 1 |
| Byzantine | 1230 | 0.198 | Family 1 |
| Byzantine | 1253 | 0.204 | Family 13 |
| Byzantine | 377 | 0.205 | Family 1 |
| Byzantine | 1093 | 0.211 | Family 13 |
| Byzantine | 544 | 0.220 | Family 1 |
| Byzantine | 0233 | 0.220 | Family 1 |
| Byzantine | 1571S | 0.221 | Family 1 |

For the Byzantine group the 10 lowest values are shown.

The next table scores manuscripts that do not vote as if they belonged to the group named: the 22-subgroup of Family 1, and members of the Byzantine bundle with a mixed text.

| group | manuscript | silhouette | nearest other group |
|--|--|--|--|
| Byzantine | 044 | -0.157 | Alexandrian |
| Byzantine | 022 | -0.050 | Alexandrian |
| Byzantine | 038 | 0.011 | Family 1 |
| Byzantine | 02 | 0.117 | Family 1 |
| Byzantine | 041 | 0.148 | Family 1 |
| Byzantine | 0211 | 0.254 | Family 1 |
| Family 1 | 1192 | -0.258 | Byzantine |
| Family 1 | 1278 | -0.241 | Byzantine |
| Family 1 | 2372 | -0.229 | Byzantine |
| Family 1 | 1210 | -0.204 | Byzantine |
| Family 1 | 22 | -0.137 | Byzantine |

## 4. Clade support

Whole verses were drawn with replacement 100 times and the average-linkage tree rebuilt. `Exact` is the share of trees in which the smallest clade holding the family contains the family alone. `Compact` is the looser share in which that clade covers at most 12% of the manuscripts. The last column is the support of the same split in 100 resampled Neighbor-Joining trees.

| family | members | exact | compact | intruders in the full tree | NJ split |
|--|--|--|--|--|--|
| Family 1 | 1, 118, 138, 1582, 209, 2193, 2575, 2713, 2886, 357, 565, 884, 994 | 98% | 98% | none | 100% |
| Family 13 | 13, 69, 124, 346, 543, 788, 826, 828, 983, 1689 | 100% | 100% | none | 100% |

The smallest clade holding all 18 listed members of Family 1, the 22-subgroup included, has 124 manuscripts. The full list is no clade in this collation, which is why the benchmark uses the 13 members outside that subgroup.

| manuscript | expected relative | nearest three (agreement) |
|--|--|--|
| P75 | 03 | 03 (85.6%), 029 (81.9%), 04 (79.3%) |
| 1 | 1582 | 1582 (98.5%), 565 (86.9%), 209 (81.0%) |
| 13 | 826 | 826 (94.0%), 543 (93.6%), 828 (92.2%) |

The expected relative is the nearest in 3 of 3 cases.

## 5. Flat cuts against the published labels

Reference labels: 61 manuscripts from the lists in section 2 and the Byzantine bundle. A bundle member counts as a Byzantine reference only if it sides with the consensus of the other members at 80% of the diagnostic places, which leaves out 02, 0211, 022, 038, 041, 044. The tree is cut into 10 to 30 clusters; no single cut is singled out for the check.

Median adjusted Rand index: **0.745** (0.676 with every bundle member as a reference).

| clusters | adjusted Rand index | V-measure |
|--|--|--|
| 10 to 30 | 0.745 | 0.824 |

The cut into 16 clusters, as a description. Labels do not come from it. Compared with it over all manuscripts, the neighbouring cuts have an adjusted Rand index of at least 0.98; the least similar cut in the range, into 30 clusters, has 0.67.

| size | labels | mean agreement with the Byzantine consensus | manuscripts |
|--|--|--|--|
| 106 | Byzantine 82, mixed 19, Family 1 5 | 88% | 011, 0141, 017, 02, 0211, 0233, 028, 0290, 037, 041, 045, 054, 05S, 063, 07, 1009, 1010, 1014, 1029, 1079, 109, 1128, 118S, 1192, 1210, 1219, 1230, 1242, 1253, 1278, 1293, 1319, 1320, 1344, 1424, 1463, 1546, 1561, 157, 1571, 1571S, 168, 173, 1788, 1797, 18, 2106, 213S, 2192, 22, 2223, 226, 2372, 2411, 2561, 2585, 2615, 265, 2680, 2766, 2768, 2790, 295, 35, 377, 544, 597, 732, 807, 821, 841, 892, 892S, 992, L1000, L1073, L1075, L1076, L1076S, L1077, L1082, L1086, L1091, L1091S, L1096, L1100, L141, L1552, L1692, L17, L252, L253, L32, L329, L335, L387, L425, L5, L60, L638, L640, L663, L704, L735, L770, L847 |
| 14 | Family 1 13, mixed 1 | 70% | 1, 118, 138, 1582, 1654, 209, 2193, 2575, 2713, 2886, 357, 565, 884, 994 |
| 12 | Alexandrian 9, mixed 3 | 23% | 019, 029, 03, 032, 032S, 04, 044, 070, 083, 33, P66, P75 |
| 10 | Family 13 10 | 76% | 124, 13, 1689, 346, 543, 69, 788, 826, 828, 983 |
| 6 | mixed 6 | 58% | 033, 1071, 1321, 213, 799, 865 |
| 6 | mixed 6 | 66% | 249, 317, 333, 397, 430, 869 |
| 2 | mixed 2 | 48% | 038, P45 |
| 2 | Byzantine 1, mixed 1 | 78% | 1093, 382 |

Standing alone: 01, 022, 05, 1241, 2718, 2786, 579, 792.

## 6. Labels of known manuscripts and sensitivity

Labels given: 05 mixed, 029 Alexandrian, 070 mixed, 083 Alexandrian, 33 mixed, P45 mixed, 35 Byzantine, 18 Byzantine, 07 Byzantine, 045 Byzantine. Out of line: none. Voting without measured distances: none.

The threshold that earns the label Byzantine:

| threshold | Byzantine | mixed | labels changed | Byzantine silhouette | negative | known manuscripts out of line |
|--|--|--|--|--|--|--|
| 0.70 | 107 | 21 | 23 | 0.263 | 1 | none |
| 0.75 | 93 | 35 | 9 | 0.314 | 0 | none |
| 0.80 | 84 | 44 | 0 | 0.345 | 0 | none |
| 0.85 | 65 | 63 | 19 | 0.439 | 0 | none |

The definition of a contested place and of a measured pair. Both families are exact clades in 9 of 9 settings.

| commonest reading below | shared places needed | contested places | manuscripts | Family 1 exact | Family 13 exact |
|--|--|--|--|--|--|
| 85% | 50 | 880 | 167 | yes | yes |
| 85% | 100 | 880 | 160 | yes | yes |
| 85% | 200 | 880 | 152 | yes | yes |
| 90% | 50 | 1189 | 171 | yes | yes |
| 90% | 100 | 1189 | 166 | yes | yes |
| 90% | 200 | 1189 | 155 | yes | yes |
| 95% | 50 | 1836 | 176 | yes | yes |
| 95% | 100 | 1836 | 169 | yes | yes |
| 95% | 200 | 1836 | 160 | yes | yes |

## 7. Codex Sinaiticus before and after 8:38

Fee (NTS 15, 1968, 23-44) showed that Sinaiticus (01) follows a different text in John 1:1-8:38. Raw agreement also depends on the kind of variants in a stretch, so the baseline gives the mean agreement of the other early witnesses with the same partner in the same stretch: with 03, P66, P75, 019, 04, 032; with P75, P66, 03, 019, 032; with 05, P66, P75, 03, 019, 04, 032.

| pair | stretch | places | agreement | baseline | difference |
|--|--|--|--|--|--|
| 01 with 03 | 1:1-8:38 | 452 | 54.9% | 76.7% | -21.9 |
| 01 with 03 | after 8:38 | 678 | 65.6% | 76.1% | -10.5 |
| 01 with P75 | 1:1-8:38 | 445 | 53.5% | 75.6% | -22.2 |
| 01 with P75 | after 8:38 | 339 | 71.1% | 75.4% | -4.3 |
| 01 with 05 | 1:1-8:38 | 352 | 52.6% | 50.6% | +2.0 |
| 01 with 05 | after 8:38 | 554 | 47.7% | 49.5% | -1.8 |

- After 8:38, the agreement of 01 with 03, relative to the other early witnesses, rises (+11.4 points, 95% interval +5.5 to +17.4).
- After 8:38, the agreement of 01 with P75, relative to the other early witnesses, rises (+17.9 points, 95% interval +11.3 to +24.2).
- After 8:38, the agreement of 01 with 05, relative to the other early witnesses, shows no clear change (-3.8 points, 95% interval -10.2 to +2.5).

No group vote is counted for 01 in 1:1-8:38.

## 8. Dependence on the division into readings

With every spelling form counted as a reading of its own there are 1281 contested places instead of 1189, and the distances correlate at 0.992 with those used above.

Edmondson (PhD, Birmingham 2019) points out that agreement depends on how the collation divides readings. Here two different readings agree in part, in proportion to the similarity of their wording (Levenshtein). The distances correlate at 0.984 with those used above. Exact clades: Family 1 yes, Family 13 yes.

## 9. Negative control

40% of the readings were replaced by the reading of a random manuscript at the same place, which alters 15% of all readings because the replacement often reads the same. The checks that depend on the readings were repeated.

| check | real data | scrambled |
|--|--|--|
| exact clade, Family 1 | 98% | 58% |
| exact clade, Family 13 | 100% | 85% |
| mean silhouette, Alexandrian | 0.378 | 0.083 |
| mean silhouette, Byzantine | 0.345 | 0.184 |
| mean silhouette, Family 1 | 0.481 | 0.130 |
| mean silhouette, Family 13 | 0.613 | 0.164 |
| median adjusted Rand index | 0.745 | 0.725 |

The scrambled data fail: clade_support, silhouette.
Still passing, and so no guard against noise of this size: median_ari.

## 10. Limits

Agreement of this kind is what the Coherence-Based Genealogical Method calls pre-genealogical coherence (Mink). It can rule relations out and says nothing about who copied whom. John's tradition is contaminated, so the trees summarise similarity and are no stemma. The matrices and the tree with bootstrap support are exported beside this report for use in SplitsTree, PAUP* or MrBayes.
