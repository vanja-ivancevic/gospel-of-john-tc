# Do the maps survive other choices?

- **The maps hold under other choices.** Across 12 rebuilt versions the lowest rank correlation with the published chapter or verse map is 0.87 (without Alexandrian); the declared limit is 0.8.
- **One group left out.** Chapter correlations run from 0.87 to 0.99, verse correlations from 0.88 to 0.98.
- **Manuscripts the collation does not cite.** With 13 transcribed majuscules added (9 in the Byzantine group and 4 in no group), the map hardly changes (lower rank correlation 0.9998). Disagreement between groups goes from 5.65 to 5.63 per 100 words. The alignment behind this differs from the collation at 0.16% of the places with variation, measured on 5 cited manuscripts.
- **Evidence flag.** 13 verses are flagged as thinly attested, 13 of them because a voting group is missing, which no date or count limit changes. Moving the early date between 400 and 600 CE and the count limit between 2 and 4 keeps 100% of those flags. The number flagged runs from 13 to 368, highest with a date of 400 and a limit of 4.

## Rebuilt maps

Spearman rank correlation with the published map: 21 chapters, and the 876 verses with at least 6 words.

| change | chapters | verses |
|--|--|--|
| without f1 | 0.987 | 0.962 |
| without f13 | 0.919 | 0.925 |
| without Byz | 0.974 | 0.980 |
| without Alexandrian | 0.868 | 0.880 |
| continuous-text manuscripts only | 1.000 | 0.999 |
| readings with damaged letters left out | 0.999 | 0.998 |
| commentary manuscripts left out | 0.994 | 0.994 |
| Byzantine from 70% agreement (107 manuscripts) | 1.000 | 0.999 |
| Byzantine from 75% agreement (93 manuscripts) | 1.000 | 1.000 |
| Byzantine from 85% agreement (65 manuscripts) | 0.999 | 0.999 |
| 13 majuscules added that the collation leaves out | 1.000 | 1.000 |
| longer variants (overlays) left out | 0.995 | 0.999 |

Every correlation reaches 0.8.

32 of the 38 lectionaries belong to a voting group. The others cast no vote in this measure.

Dropping a group changes the question as well as the data, since the measure averages over pairs of groups.

## Manuscripts the collation does not cite

The IGNTP transcribed 13 majuscules that the collation leaves out. Their first hands were lined up with the places of the collation and added beside the others, and the maps were rebuilt. The published counts and maps do not contain them.

### How far the alignment can be trusted

The same program read 5 manuscripts that the collation does cite, without the readings that only they have. It differs from their citations at 48 of 30,896 places with variation (0.16%) and at 0.11% of all places. The limit, set beforehand, is 2% of the places with variation. A reading of one manuscript alone counts as right if the program finds an unlisted reading there. Some differences are mistakes of the program. Others are choices of the editors, who count a form under a reading where the program follows the letters. The rules were set on other manuscripts, named in config.yaml.

| manuscript | places compared | differ | with variation | differ | only in the collation | only in the program |
|--|--:|--:|--:|--:|--:|--:|
| 07 | 10,510 | 7 | 6,245 | 6 | 21 | 0 |
| 011 | 9,997 | 15 | 5,948 | 13 | 19 | 6 |
| 017 | 10,518 | 14 | 6,253 | 12 | 24 | 2 |
| 028 | 10,500 | 8 | 6,241 | 6 | 21 | 1 |
| 045 | 10,447 | 14 | 6,209 | 11 | 43 | 7 |

Those 5 are well preserved. On 25 fragments the program differs at 17 of 2,524 places with variation (0.7%). There it also gives no reading at 326 places where the collation cites one, against 4,352 compared: it leaves damaged words open more often than the editors do.

### The added manuscripts

Own readings are those that fit none in the collation. Open places have lost letters or text that fits readings of more than one group, and are not scored. Words outside stand where the collation has no place.

| manuscript | verses | places read | own readings | open | words outside | group | Byzantine side |
|--|--:|--:|--:|--:|--:|--|--:|
| 09 | 473 | 5,003 | 13 | 107 | 5 | Byz | 98% of 251 |
| 013 | 816 | 9,071 | 16 | 63 | 4 | Byz | 98% of 430 |
| 021 | 879 | 9,799 | 18 | 28 | 16 | Byz | 91% of 470 |
| 030 | 878 | 9,846 | 19 | 9 | 3 | Byz | 93% of 476 |
| 031 | 310 | 3,064 | 4 | 232 | 1 | Byz | 98% of 131 |
| 034 | 847 | 9,449 | 10 | 30 | 2 | Byz | 95% of 462 |
| 036 | 878 | 9,824 | 16 | 12 | 7 | Byz | 97% of 472 |
| 039 | 875 | 9,806 | 37 | 10 | 9 | Byz | 94% of 472 |
| 047 | 723 | 7,824 | 55 | 55 | 20 | Byz | 93% of 372 |
| 0101 | 4 | 39 | 0 | 12 | 0 | fragment (no vote) | 100% of 2 |
| 0105 | 47 | 438 | 0 | 8 | 0 | fragment (no vote) | 90% of 20 |
| 0286 | 5 | 38 | 0 | 18 | 0 | fragment (no vote) | 100% of 5 |
| 0306 | 65 | 562 | 6 | 117 | 0 | fragment (no vote) | 100% of 28 |

### What changes

The rank correlation with the published map is 1.0000 over chapters and 0.9998 over verses: the map hardly changes. No chapter moves by more than 0.032 places per 100 words. At 23 of 10,548 places a group gets another leading reading, or gains or loses a clear one.

| per 100 words | published | with the added manuscripts |
|--|--:|--:|
| between groups | 5.647 | 5.630 |
| within groups | 3.174 | 3.151 |
| any two manuscripts | 4.237 | 4.151 |

The reach of this test is small. Each group keeps one weight, so 9 more voting copies can move only the Byzantine side. The test says nothing about lost or untranscribed copies of another kind.

With the added copies in the consensus, the profile test would place 0233, 0290 and 1253 under another label. Their published labels were kept here.

## Early copies the collation does not have

The collation does not have P134 and 0323. Their transcription comes from the Center for New Testament Restoration (Alan Bunning, CC BY-SA 4.0). Only words with letters left on the page are read. Words that the transcription supplies count as lost.

| manuscript | century in the Liste | verses | places read | own readings | open | places where groups are told apart |
|--|--|--:|--:|--:|--:|--:|
| P134 | III/IV | 3 | 9 | 0 | 27 | 1 |
| 0323 | IV/V | 13 | 94 | 0 | 35 | 7 |

No copy among them has enough text to be placed in a group, and only copies in a group count towards the maps. Adding them leaves the disagreement between and within groups as it was.

They have none of the verses that are flagged because 3 or fewer early copies have them.

### Which side they take

Places where the clear leading readings of the groups differ, and how often each copy has the leading reading of a group. The numbers are too small to call a copy a member of any group.

| manuscript | Family 1 | Family 13 | Byzantine | Alexandrian |
|--|--:|--:|--:|--:|
| P134 | 0 of 1 | 0 of 1 | 0 of 1 | 1 of 1 |
| 0323 | 4 of 9 | 6 of 11 | 8 of 11 | 6 of 10 |

The places themselves, with those where the groups agree against the printed text:

| manuscript | verse | words | groups that lead with it | copies in the collation with it |
|--|--|--|--|--:|
| P134 | 1:51 | without απ αρτι | Alexandrian | 11 of 140 |
| 0323 | 7:8 | ταυτην | Family 13, Byzantine | 81 of 142 |
| 0323 | 7:8 | ουπω | Family 1, Family 13, Byzantine, Alexandrian | 101 of 119 |
| 0323 | 7:8 | ο εμος καιρος | Family 13, Alexandrian | 45 of 143 |
| 0323 | 7:9 | ειπων αυτοις | Family 13, Byzantine | 100 of 143 |
| 0323 | 7:15 | γραμματα […] | Family 13, Byzantine, Alexandrian | 121 of 144 |
| 0323 | 9:17 | τι συ λεγεις | Alexandrian | 9 of 146 |
| 0323 | 9:17 | ηνεωξεν | Family 13 | 25 of 146 |
| 0323 | 9:18 | οτι τυφλος ην και ανεβλεψεν | Family 1, Family 13, Byzantine | 126 of 146 |
| 0323 | 9:18 | αυτου του αναβλεψαντος | Family 13, Byzantine, Alexandrian | 122 of 147 |
| 0323 | 9:20 | δε | Byzantine | 62 of 146 |
| 0323 | 9:20 | αυτοις οι γονεις αυτου και ειπαν | Family 1, Byzantine | 100 of 147 |
| 0323 | 9:22 | συνετεθειντο | Family 1, Byzantine, Alexandrian | 107 of 142 |
| 0323 | 9:23 | οι γονεις αυτου […] | Family 1, Byzantine, Alexandrian | 119 of 142 |

## Evidence flag

A verse is flagged when few early manuscripts have it or a voting group is missing. The published rule counts manuscripts dated to 500 or earlier and flags at 3 or fewer.

| early up to (CE) | flag at or below | flagged verses | published flags kept |
|--|--|--|--|
| 400 | 2 | 14 | 100% |
| 400 | 3 | 51 | 100% |
| 400 | 4 | 368 | 100% |
| 450 | 2 | 13 | 100% |
| 450 | 3 | 16 | 100% |
| 450 | 4 | 117 | 100% |
| 500 | 2 | 13 | 100% |
| 500 | 3 | 13 | published rule |
| 500 | 4 | 16 | 100% |
| 550 | 2 | 13 | 100% |
| 550 | 3 | 13 | 100% |
| 550 | 4 | 15 | 100% |
| 600 | 2 | 13 | 100% |
| 600 | 3 | 13 | 100% |
| 600 | 4 | 13 | 100% |
