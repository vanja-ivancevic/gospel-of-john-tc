# Licences of the source files

The licence at the top of this repository covers the project's own work. Each folder here keeps the
terms its makers gave it. The files are unchanged copies unless a row says otherwise. Mistakes in `ecm/` are put
right when the store is built, from `data/curated/source_corrections.json`.

| Folder | What | Made by | Licence | How we know |
|---|---|---|---|---|
| `ecm/` | Collation of John, positive and negative apparatus, version 1.0 (2016) | D. C. Parker, B. Morrill, U. Schmid, © International Greek New Testament Project | CC BY-NC 2.5 | [eprint 3277](https://epapers.bham.ac.uk/id/eprint/3277/) |
| `IGNTP_greek_john_transcriptions/` | Transcriptions of Greek manuscripts | IGNTP | CC BY 4.0 | file headers |
| `Latin_john_transcriptions/` | Transcriptions of Latin manuscripts (Vetus Latina register) | IGNTP | CC BY 4.0 | file headers |
| `coptic_transcriptions_john/` | Transcriptions of Coptic manuscripts; not used | IGNTP | CC BY 4.0 | file headers |
| `Byzantine_john_transcriptions/` | Transcriptions for the Byzantine collation | IGNTP | CC BY-NC-SA, version not stated | file headers |
| `Family1_greek_john_transcriptions/` | Transcriptions of Family 1; not used | IGNTP | CC BY-NC-SA, version not stated | file headers |
| `cntr/` | Transcriptions of P134 and 0323, two early copies the collation does not have. Only `validate/early_copies.py` reads them | Alan Bunning, Center for New Testament Restoration | CC BY-SA 4.0 | `cntr/SOURCE.md` |
| `morphgnt/` | SBLGNT text with word classes and dictionary forms | SBLGNT: Society of Biblical Literature and Logos; MorphGNT: J. K. Tauber | word classes CC BY-SA 3.0; text under the SBLGNT licence, since given as CC BY 4.0 by its publisher | `morphgnt/SOURCE.txt` |
| `ntvmr/liste.csv` | Manuscript dates | INTF Münster, *Kurzgefasste Liste* | not stated in the file | |
| `igntp/` | Index of links to transcriptions | compiled for this project | as this repository | |
| `translations/web_john.json` | World English Bible, John | eBible.org | public domain | |

`data/curated/` is this project's own work. Its facts come from the sources each file names: dates from
published studies, the Digital Corpus of Literary Papyri (CC BY 3.0), Pinakes (IRHT) and library catalogues
(`dates.csv`, one source per row); dates of correctors from the IGNTP edition of the majuscules
(`correctors.csv`). `site/data/written/` holds the words of seven IGNTP transcriptions (CC BY 4.0),
rearranged by verse, with short forms spelled out from `short_forms.json`. The English
meanings in `glosses.json` were drafted and checked by an AI model, which also wrote `short_forms.json` and
`written_differences.json`.

CC BY-NC material makes everything derived from it here non-commercial, including `site/data/`.
