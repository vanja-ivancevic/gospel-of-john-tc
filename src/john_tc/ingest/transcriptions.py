"""Where a manuscript really has the story of the adulteress (IGNTP full transcriptions).

The apparatus collates 7:53-8:11 at its usual place even in copies that carry it somewhere else: in
Luke, at the end of John, earlier in chapter 7. The transcriptions keep the order of the codex, so the
verse written before the passage tells where it stands. An editorial note names the place in Luke.
"""
from __future__ import annotations

import re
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


if __name__ == "__main__":
    for verse, found in passage_elsewhere().items():
        print(verse, found)
