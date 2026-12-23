"""What the IGNTP full transcriptions tell about each book: library, page numbers, commentary, and where
it really has the story of the adulteress.

The apparatus collates 7:53-8:11 at its usual place even in copies that carry it somewhere else: in
Luke, at the end of John, earlier in chapter 7. The transcriptions keep the order of the codex, so the
verse written before the passage tells where it stands. An editorial note names the place in Luke.
"""
from __future__ import annotations

import json
import re
from functools import cache
from pathlib import Path

from lxml import etree

from john_tc.config import load_config
from john_tc.ingest.sigla import parse_siglum

T = "{http://www.tei-c.org/ns/1.0}"


def _verses(root: etree._Element) -> list[tuple[int, int]]:
    """Verses in the order of the codex, only where the copyist wrote words."""
    out = []
    for ab in root.iter(T + "ab"):
        m = re.fullmatch(r"B04K(\d+)V(\d+)", ab.get("n") or "")
        words = any("".join(w.itertext()).strip() for w in ab.iter(T + "w"))
        if m and words and (not out or out[-1] != (int(m[1]), int(m[2]))):
            out.append((int(m[1]), int(m[2])))
    return out


def passage_elsewhere(folder: Path | None = None) -> dict[str, dict[str, str]]:
    """verse of the passage -> {manuscript: where it stands}, for continuous-text copies that have the
    verse at another place and not (also) at the usual one: 69 and 124 repeat 7:53 after 7:52.

    Lectionaries order their lessons by the calendar, so their order says nothing. Replacement leaves with
    only the end of the passage stand where their manuscript has it."""
    cfg = load_config()
    folder = folder or cfg.path("transcriptions")
    ids = cfg["validation"]["pericope_adulterae"]
    passage = {tuple(int(x) for x in re.fullmatch(r"B04K(\d+)V(\d+)", i).groups()): i for i in ids}
    first = next(iter(passage))
    usual = (first[0], first[1] - 1)
    out: dict[str, dict[str, str]] = {i: {} for i in ids}
    place: dict[str, str] = {}
    leaves = []
    for f in sorted(folder.glob("04_*.xml")):
        ga = f.stem.removeprefix("04_")
        if ga.startswith("L"):
            continue
        root = etree.parse(str(f)).getroot()
        seq = _verses(root)
        runs, i = [], 0                                     # (verses, verse ahead) of each stretch of it
        while i < len(seq):
            j = i
            while j < len(seq) and seq[j] in passage:
                j += 1
            if j > i:
                runs.append((seq[i:j], seq[i - 1] if i else None))
            i = max(j, i + 1)
        if not runs:
            continue
        if usual not in seq:                                # a lost page, or leaves with a part of it
            if not ga.isdigit() and runs[0][1] is None:
                leaves.append((ga, runs[0][0]))
            continue
        at_home = {v for verses, before in runs if before == usual for v in verses}
        notes = " ".join("".join(n.itertext()) for n in root.iter(T + "note"))
        luke = re.search(r"copied between Luke (\d+)\.(\d+)", notes)
        for verses, before in runs:
            where = (f"John {before[0]}:{before[1]}" if before else
                     f"Luke {luke[1]}:{luke[2]}" if luke else None)
            if before == usual or where is None:
                continue
            place[ga] = where
            for v in verses:
                if v not in at_home:
                    out[passage[v]][ga] = where
    for ga, verses in leaves:
        parent = parse_siglum(ga).parent_ga
        for v in verses:
            if parent in place:
                out[passage[v]][ga] = place[parent]
    return out


@cache
def holdings(folder: Path | None = None) -> dict[str, str]:
    """witness -> 'London, British Library, Royal 1 D.VIII', as the transcription headers give it.

    Headers of most minuscules and lectionaries name no library, and those get no row. Entries that are
    cut short or out of date there are set right in data/curated/holdings.json (null: say nothing)."""
    cfg = load_config()
    folder = folder or cfg.path("transcriptions")
    out: dict[str, str] = {}
    for f in sorted(folder.glob("04_*.xml")):
        head = etree.parse(str(f)).getroot().find(f".//{T}msIdentifier")
        if head is None:
            continue
        part = {t: " ".join((head.findtext(T + t) or "").split())
                for t in ("settlement", "repository", "idno")}
        if part["settlement"] and part["repository"] and "Unknown" not in part["settlement"]:
            out[f.stem.removeprefix("04_")] = ", ".join(x for x in part.values() if x)
    fixed = json.loads((cfg.root / "data/curated/holdings.json").read_text(encoding="utf-8"))["holdings"]
    return {ga: at for ga, at in (out | fixed).items() if at}


def page_label(pb: etree._Element) -> str | None:
    """`f. 247r` for a leaf, `p. 2` for a page, None where the transcription gives no number."""
    return f"{'f.' if pb.get('type') == 'folio' else 'p.'} {pb.get('n')}" if pb.get("n") else None


def books(folder: Path | None = None) -> dict[str, dict]:
    """witness -> pages: [page on which its text of each chapter begins, or None], and commentary: whether
    passages of explanation stand between the text (at least corpus.commentary_marks of them are marked).
    The numbers are those of the transcription, `f. 247r` for a leaf and `p. 2` for a page."""
    cfg = load_config()["corpus"]
    out = {}
    for f in sorted((folder or load_config().path("transcriptions")).glob("04_*.xml")):
        pages: list[str | None] = [None] * cfg["n_chapters"]
        page, marks = None, 0
        for el in etree.parse(str(f)).getroot().iter(T + "pb", T + "ab", T + "note"):
            if el.tag == T + "pb":
                page = page_label(el)
            elif el.tag == T + "note":
                marks += el.get("type") == "commentary"
            elif m := re.fullmatch(r"B04K(\d+)V\d+", el.get("n") or ""):
                c = int(m[1]) - 1
                if page and pages[c] is None and "".join(el.itertext()).strip():
                    # the first word can stand after a page break inside the verse
                    inner = next((x for x in el.iter(T + "w", T + "pb")), None)
                    new = inner is not None and inner.tag == T + "pb" and inner.get("n")
                    pages[c] = page.split()[0] + " " + inner.get("n") if new else page
        out[f.stem.removeprefix("04_")] = dict(pages=pages, commentary=marks >= cfg["commentary_marks"])
    return out


if __name__ == "__main__":
    for verse, found in passage_elsewhere().items():
        print(verse, found)
