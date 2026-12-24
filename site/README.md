# The site

Static files, no build step and no dependencies. Serve the folder:

```bash
cd site && python3 -m http.server 8777    # http://localhost:8777
```

`data/`, `downloads/`, `john/` and `sitemap.xml` are written by `uv run python -m john_tc.pipeline`. To rewrite them from the
last results, if the store is still the one they came from: `uv run python -m john_tc.site.export_data`.

| File | Contents |
|---|---|
| `js/main.js` | addresses and navigation |
| `js/core.js` | loading, names of groups and kinds, references, dates in words, bars, tables |
| `js/tip.js` | the one tooltip: anything with `data-tip`, and the nearest mark of a chart |
| `js/dates.js` | the chart of dates and Byzantine readings |
| `js/written.js` | “As written in” on the verse pages |
| `js/overview.js`, `text.js`, `places.js`, `verses.js`, `manuscripts.js`, `method.js`, `find.js` | the pages |
| `preview.png` | picture for shared links: the verse map |
| `john/5/4/index.html` | plain page of one verse, one for each, without scripts |
| `john/5/index.html`, `john/index.html` | the verses of a chapter, the chapters |
| `sitemap.xml` | the front page and every page under `john/`; `robots.txt` names it |

Addresses: `#/`, `#/john/5`, `#/john/5/4?u=2-10`, `#/john/1/18?w=01`, `#/verses?show=omit`, `#/manuscripts?group=f1`,
`#/ms/01?c=8&with=03`, `#/places?show=wording&c=5`, `#/find?q=love`, `#/method?s=dates`. Addresses from before the redesign redirect.

## Verse pages

Search engines and link previews see one page behind all `#` addresses, so each verse also has a plain page
at `/john/5/4/`. `src/john_tc/site/verse_pages.py` writes them from the rows that go into `data/`. The site
address, menu, icon and credits come from `index.html`: after changing those, run the export again. Links in
these pages start at the root (`/style.css`), so serve the folder itself and not its parent.

## Keys in `data/`

**verses.json** `d` disagreement between groups per 100 words, `lo` `hi` its 95% interval, `wd` within
groups, `all` any two manuscripts, `split` places where groups differ, `places` places with variation,
`divided` places where a group is divided, `edition` places where all groups differ from the printed
text, `text` `omit` manuscripts that have or leave out the verse, `elsewhere` copies that have 7:53–8:11 at
another place, `early` `early_omit` the same for early ones,
`omit_by` per group [leave out, have], `thin` why the evidence is thin, `short` too short to rank.

**chapters/N.json** per verse: `slots` the base text as [words, index of its place or null], `present`
witnesses with text, `omit` witnesses that leave the verse out, `latin`, `notes`, `corrected` manuscripts moved
from a reading they do not have (`first` hands, `later` ones), and `units`:
`id` first-last address, `lemma` printed text ('' where it has nothing), `kind`, `n` manuscripts, `d`
disagreement, `over` a longer stretch lying over other places, `gone` present but unusable here, `lessons`
witnesses that have the passage more than once with different readings (mostly lectionaries), `lead`
leading reading per group (null: divided), `sbl` what SBLGNT prints if it differs, and `r` readings:
`t` text ('' left out), `n`, `w` witnesses, `base`, `forms` spellings, `c` corrected to this in, `change`
kind of change, `skip` letters shared by an eye-skip, `implied` manuscripts counted from smaller places,
`exact` how many of them have the printed words, spelling aside, throughout a longer stretch, `vid` witnesses with damaged
letters and a probable reading, `g` its meaning in English. `same` on a place: the readings mean the same.
The printed reading has no `w`: its witnesses are those in `present` and in no other list.

**witnesses.json** `ga` number, `of` parent codex of replacement leaves, `group` `source` `sub` `votes`,
`early` `late` `mid` dates, `diag` places that tell the groups apart, `byz` `alx` how often it takes each
side, `placed` enough of them, `verses`, `ch` verses per chapter, `near` closest witnesses with an interval
`lo` `hi`, `dated` source of a curated date, `alone` readings no other copy has and `alone_vid` how many of
them are uncertain, `hands` correctors, `hands_when` the published dates of hands, `fixed` exchanges by other hands [to Byzantine, to Alexandrian],
`kept` library, `doc` INTF number, `file` transcription in this repository, `pages` where each chapter
begins, `commentary`, `note`.

**places.json** one row per place on the Places page: `c` `v` `u` address, `k` kind, `t` `g` printed reading
and its meaning, `o` `go` the main other reading, `n` `nb` `no` manuscripts, `ch` kind of change, `lead` per
group 0 printed, 1 other, 2 a third, null divided, `exact` as above, `title` of the note, `sbl`.

**known.json** the places with a note: readings with their witnesses. **search.json** words of every verse:
`en` English, `g` printed Greek, `x` other readings.

**written/index.json** the manuscripts of “As written in”: `order`, `chapters` with a file, and `n` and `total` words by how they
compare with the collation: `same`, `regularised` (the collation says it chose another form), `damaged`,
`different`.

**written/01/1.json** one manuscript and chapter, loaded when a reader picks the manuscript. `verses` by
number: `copies` of the verse (032 has 6:54–55 twice), each with its page `p` (null where whole leaves before it are lost) and its tokens `t`, and
`differs` with `w` the transcription, `c` the collation, `why`. A verse that is missing is lost or left out:
see `omit` in the chapter file. A token is a word (`[lost letters]`, a dot under a damaged one) or
punctuation as text, or an object: `t` `x` a short form and its full word, with `k` `n` for a sacred name or
`d` for a number; `g` a gap in words; `p` the page that begins here, `in` if inside the word before;
`a` words of the first hand with `c` corrections in order [siglum of the corrector, tokens], or the
siglum alone where that hand went back to the first hand's text.
Source: IGNTP transcriptions, CC BY 4.0.
