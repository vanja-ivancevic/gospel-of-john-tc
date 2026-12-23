# Downloads

All files are UTF-8 CSV, derived from the IGNTP/INTF collation of John (version 1.0, 2016; CC BY-NC
2.5) with changes: see the Method page. Cite the collation as well as this site. Licence: CC BY-NC 4.0.

**verses.csv**: one row per verse. `between` is the expected number of places per 100 words where two
manuscripts from different groups differ, with a 95% interval; `within` is the same for two
manuscripts of one group, `all_manuscripts` for any two. `n_split`: places where groups have different
leading readings. `n_variable`: places with any substantive variation. `n_text`, `n_omit`: manuscripts
that have or leave out the verse; `n_early`, `n_early_omit`: the same for early ones. `thin`: little
early or varied evidence.

**places.csv**: one row per place of variation. `app_id` is book, chapter, verse / first-last address
(even numbers are words, odd numbers the spaces between). `base_text` is the printed text, `om` where
it has nothing. `is_overlay`: a longer stretch lying over other places. `kind`: split (groups differ),
divided (a group has no clear majority), edition (the groups agree against the printed text), minor,
single (one manuscript). `departure`: share of manuscripts that differ from the printed text.
`counted`: used in the verse score. `group_reading`: leading reading of each group.

**readings.csv**: every reading at those places. Readings with the same `reading_group` differ in
spelling only. `first_hands` lists the witnesses; for the printed reading (`a@1`) only the number is
given, and its witnesses are the manuscripts with text that appear under no other reading. On a longer
stretch (`is_overlay`) that number includes manuscripts counted from the smaller places inside it.
Lectionaries whose lessons disagree at a place are left out there.

**witnesses.csv**: one row per witness. A supplement (`032S`) is listed apart from its manuscript.
`n_byzantine_side`, `n_alexandrian_side`: how often the witness agrees with each side at the
`n_diagnostic` places where the Byzantine and early Alexandrian consensus differ.
