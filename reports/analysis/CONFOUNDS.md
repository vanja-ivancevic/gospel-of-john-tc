# What does disagreement between manuscripts follow?

- **Parallels in other gospels.** Verses that Eusebius's tables pair with another gospel (230 of 879) show 0.99 more places of disagreement per 100 words than comparable verses (95% interval +0.39 to +1.61, p = 0.003; gospel mean 5.65). This clears the declared threshold (q = 0.007 over 8 tests, limit 0.05).
- **How firm that estimate is.** Comparing verses only within their chapter changes it little (+0.81), 95% interval +0.07 to +1.59; leaving out the Passion chapters changes it little (+1.11); coding whole shared episodes instead changes it little (+1.04), 95% interval +0.13 to +1.97. Sliding the whole pattern of parallels along the gospel gives an estimate at least this far from zero at 1 of 879 positions, the actual one included (p = 0.001). Shared wording cannot be separated from narrative genre or church reading in these data.
- **Prologue (1:1–18).** Disagreement between groups: 4.51 fewer places per 100 words than coverage, length, lectionary use and parallels predict. No other 18-verse stretch of John scores as low (862 positions, p = 0.001). This clears the declared threshold (q = 0.005 over 8 tests, limit 0.05).
- **Farewell discourse and chapter 21.** Chapters 13–17 show 0.37 fewer places per 100 words than comparable verses (95% interval -1.50 to +0.64, p = 0.464, q = 0.742). Chapter 21: 0.17 fewer places per 100 words than coverage, length, lectionary use and parallels predict. 738 of the 855 stretches of 25 verses lie at least as far from their expected value (p = 0.863, q = 0.959).
- **Inside the groups.** The same model for two manuscripts of one group gives parallels +0.53 (q = 0.007), chapters 13–17 +0.01 (q = 0.959), the Prologue -2.13 (q = 0.005), chapter 21 -0.35 (q = 0.755). The same terms clear the threshold for variation between and inside groups.
- **What the model leaves open.** It accounts for 11% of the variance between verses. If the same places of disagreement fell on verses at random, the variance between verses would be about 90% as large (an approximation), so little is open to any verse-level model.

## Method

One row per verse, all 879 verses. The outcome is the number of places per 100 words where two manuscripts from different groups are expected to differ; verses are weighted by their words. A second model takes the same rate for two manuscripts of one group.

Standard errors are clustered by chapter with a t(20) reference. For terms spread over several chapters the test and interval come from a restricted wild cluster bootstrap (19999 draws; Cameron, Gelbach & Miller 2008). The Prologue and chapter 21 each sit in one chapter, where cluster methods have nothing to compare, so they are placed among all stretches of John with the same number of verses. That test is exact and assumes the text behaves alike along its length. Neighbouring positions overlap: John has room for 48 separate stretches of 18 verses and 35 separate stretches of 25 verses, so the rank is a sturdier statement than the p-value.

All 8 focal tests form one Benjamini–Hochberg family.

Parallels span 20 chapters. The coding follows Eusebius's canon tables, the parallels that many gospel manuscripts carry in their margins; some pair verses by theme with little shared wording. An earlier version of this study coded whole shared episodes; that coding is kept in the last table. A group is missing in 13 verses, so the groups control mainly marks those verses.

## Disagreement between groups

Mean 5.65 places per 100 words. R² = 0.107 (adjusted 0.099; controls alone 0.071). If the same places of disagreement fell on verses at random, the variance between verses would be about 90% as large (an approximation), so little is open to any verse-level model.

| term | estimate | 95% interval | p (cluster t, 20 df) | p (test) | q |
|--|--|--|--|--|--|
| continuous-text manuscripts | -0.23 | -0.84 to +0.38 | 0.437 | control | control |
| lectionaries | -0.27 | -0.60 to +0.06 | 0.106 | control | control |
| verse length | -0.38 | -0.58 to -0.18 | <0.001 | control | control |
| groups present | -0.65 | -1.21 to -0.10 | 0.022 | control | control |
| Parallel in another gospel | +0.99 | +0.39 to +1.61 | 0.002 | 0.003 | 0.007 |
| Farewell discourse (13–17) | -0.37 | -1.50 to +0.64 | 0.378 | 0.464 | 0.742 |
| Prologue (1:1–18) | -4.61 | n/a | n/a | 0.001 | 0.005 |
| Chapter 21 | -0.58 | n/a | n/a | 0.863 | 0.959 |

Controls are per standard deviation. The test is the placement test for the Prologue and chapter 21 and the wild cluster bootstrap for the other focal terms. Cluster columns read n/a where a term varies in fewer than 3 chapters. For the Prologue and chapter 21 the estimate in the table compares them with verses outside every named section; the placement test below compares them with all other verses, so its estimates differ slightly.

- Prologue (1:1–18): 4.51 fewer places per 100 words than coverage, length, lectionary use and parallels predict. No other 18-verse stretch of John scores as low (862 positions, p = 0.001). Raw rate 1.91; lowest separate stretch from 19:40 (-2.06).
- Chapter 21: 0.17 fewer places per 100 words than coverage, length, lectionary use and parallels predict. 738 of the 855 stretches of 25 verses lie at least as far from their expected value (p = 0.863). Raw rate 5.56; lowest separate stretch from 1:1 (-3.10).

## Disagreement inside groups

Mean 3.17 places per 100 words. R² = 0.125 (adjusted 0.117; controls alone 0.094). If the same places of disagreement fell on verses at random, the variance between verses would be about 87% as large (an approximation), so little is open to any verse-level model.

| term | estimate | 95% interval | p (cluster t, 20 df) | p (test) | q |
|--|--|--|--|--|--|
| continuous-text manuscripts | -0.23 | -0.51 to +0.04 | 0.095 | control | control |
| lectionaries | -0.09 | -0.29 to +0.10 | 0.336 | control | control |
| verse length | -0.19 | -0.29 to -0.09 | <0.001 | control | control |
| groups present | -0.39 | -0.74 to -0.04 | 0.031 | control | control |
| Parallel in another gospel | +0.53 | +0.21 to +0.87 | 0.003 | 0.004 | 0.007 |
| Farewell discourse (13–17) | +0.01 | -0.47 to +0.40 | 0.956 | 0.959 | 0.959 |
| Prologue (1:1–18) | -2.13 | n/a | n/a | 0.001 | 0.005 |
| Chapter 21 | -0.35 | n/a | n/a | 0.566 | 0.755 |

Controls are per standard deviation. The test is the placement test for the Prologue and chapter 21 and the wild cluster bootstrap for the other focal terms. Cluster columns read n/a where a term varies in fewer than 3 chapters. For the Prologue and chapter 21 the estimate in the table compares them with verses outside every named section; the placement test below compares them with all other verses, so its estimates differ slightly.

- Prologue (1:1–18): 2.11 fewer places per 100 words than coverage, length, lectionary use and parallels predict. No other 18-verse stretch of John scores as low (862 positions, p = 0.001). Raw rate 1.46; lowest separate stretch from 2:25 (-1.32).
- Chapter 21: 0.28 fewer places per 100 words than coverage, length, lectionary use and parallels predict. 484 of the 855 stretches of 25 verses lie at least as far from their expected value (p = 0.566). Raw rate 3.26; lowest separate stretch from 1:1 (-1.57).

## Parallels in other gospels: other defensible choices

Outcome: disagreement between groups. Chapters that mix parallel and other verses are the only ones that inform the within-chapter estimate.

| model | verses | parallel | mixed chapters | estimate | 95% interval | p |
|--|--|--|--|--|--|--|
| main model | 879 | 230 | 20 | +0.99 | +0.39 to +1.61 | 0.003 |
| within chapters (chapter fixed effects) | 879 | 230 | 20 | +0.81 | +0.07 to +1.59 | 0.034 |
| without chapters 18–19 | 797 | 188 | 18 | +1.11 | +0.47 to +1.80 | 0.003 |
| with a term for the Passion (18–19) | 879 | 230 | 20 | +0.89 | +0.25 to +1.55 | 0.010 |
| without 7:53–8:11 and 5:4 | 866 | 229 | 20 | +1.07 | +0.49 to +1.66 | 0.002 |
| longer variants (overlays) left out | 879 | 230 | 20 | +1.00 | +0.39 to +1.63 | 0.004 |
| every verse weighted equally | 879 | 230 | 20 | +0.99 | +0.38 to +1.63 | 0.003 |
| parallels coded as whole episodes | 879 | 165 | 6 | +1.04 | +0.13 to +1.97 | 0.026 |

Sliding the whole pattern of parallels along the gospel gives an estimate at least this far from zero at 1 of 879 positions, the actual one included (p = 0.001). Controls and sections stay in place.

These checks are descriptive and carry no correction for multiple tests.

Variance inflation: continuous-text manuscripts 3.03, lectionaries 1.15, verse length 1.03, groups present 2.66, Parallel in another gospel 1.05, Farewell discourse (13–17) 1.36, Prologue (1:1–18) 1.05, Chapter 21 1.4.
