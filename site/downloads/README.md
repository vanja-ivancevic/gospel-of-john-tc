# Downloads

All tables are UTF-8 CSV, derived from the IGNTP/INTF collation of John (version 1.0, 2016; CC BY-NC
2.5) with changes: see the Method page. Manuscripts that the collation lists under a reading they do not
have, by its own project's transcriptions, are moved to the right one; the verse pages concerned say so, and
`data/curated/source_corrections.json` in the repository lists them. Cite the collation as well as this site. Licence: CC BY-NC 4.0.

Spreadsheet programs turn `01` into 1 and `10-12` into a date. Import the file with every column as text,
or use the column `siglum` (`GA 01`).

## verses.csv: one row per verse

- `chapter`, `verse`, `words`: address, and the number of words in the printed text.
- `between`: expected number of places per 100 words where two manuscripts from different groups differ;
  `between_lo`, `between_hi`: its 95% interval.
- `within`: the same for two manuscripts of one group; `all_manuscripts`: for any two.
- `n_split`: places where groups have different leading readings. `n_variable`: places with any
  substantive variation.
- `n_text`, `n_omit`: manuscripts that have or leave out the verse; `n_early`, `n_early_omit`: the same
  for early ones.
- `thin`: why there is little evidence, where that is so.

## places.csv: one row per place of variation

- `app_id`: book, chapter, verse / first-last address. `chapter`, `verse`, `app_from`, `app_to`: the same
  in parts. Even numbers are words, odd numbers the spaces between.
- `base_text`: the printed text, `om` where it has nothing.
- `is_overlay`: a longer stretch lying over other places.
- `n_manuscripts`: manuscripts compared here. `n_variant`: those that differ from the printed text.
  `departure`: their share.
- `kind`: split (groups differ), divided (a group has no clear majority), edition (the groups agree
  against the printed text), minor, single (one manuscript).
- `chance_between`, `chance_within`: chance from 0 to 1 that two manuscripts from different groups, or
  of one group, differ here.
- `counted`: whether the place enters the sums. Overlapping places are never summed together.
- `group_reading`: the leading reading of each group. `sblgnt_reading`: the reading the SBL Greek New
  Testament prints.

## readings.csv: every reading at those places

- `app_id`, `reading_id`: place and reading. Readings with the same `reading_group` differ in spelling only.
- `status`: text, ambiguous (damage that fits more than one reading), lesson_frame (opening of a church
  lesson). Only text is scored. `reading_type`: om (words left out), om_verse, subreading (a spelling), or
  empty.
- `reading_text`: the words, without accents.
- `n_first_hands`: number of manuscripts whose first hand has the reading. `first_hands` lists them. For
  the printed reading (`a@1`) only the number is given, and its witnesses are the manuscripts with text
  that appear under no other reading. On a longer stretch (`is_overlay`) that number counts the
  manuscripts that do not change the stretch as a whole. They can differ inside it, at the smaller places.
- `uncertain`: manuscripts among them whose letters are damaged, so that the reading is probable only.
- Manuscripts that have the passage more than once, with different readings, are left out there.

## witnesses.csv: one row per witness

- `witness`, `siglum`, `manuscript`: number, number with GA, and the manuscript it belongs to. A supplement
  (`032S`, replacement leaves) is listed apart from its manuscript.
- `name`, `kind`, `kept_in`: name, kind of book, and library as far as the sources give it.
- `group`, `group_source`, `subgroup`, `votes`: group, where the placing comes from (a published list or
  the test on the Method page), and whether the witness counts in group comparisons.
- `date_early`, `date_late`, `date_source`: years between which it was copied, and who says so.
- `n_verses`, `n_units`: verses and places with text.
- `n_diagnostic`: places with text where the Byzantine and early Alexandrian consensus differ.
  `n_byzantine_side`, `n_alexandrian_side`: how often it has each side's reading there.

## Tree files

- `john_witnesses.nex`: distances between manuscripts, for SplitsTree and similar programs (NEXUS).
- `john_witnesses_characters.nex`: the readings themselves, one column per place (NEXUS).
- `john_witnesses_nj.nwk`: the tree on the manuscripts page (Newick, neighbour joining).
