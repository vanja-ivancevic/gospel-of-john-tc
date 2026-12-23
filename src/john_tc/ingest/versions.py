"""Which verses of John each Latin manuscript has or lacks (IGNTP, Vetus Latina register).

This is evidence beside the Greek and never enters a Greek score: it records whether a verse stands
in the Latin copy and says nothing about which Greek wording lies behind it.

    <ab n="B04K5V4"><w>OM</w></ab>                            verse left out: the editors' marker
    <ab n="B04K8V3"><app><rdg type="orig" hand="firsthand"/>  left out by the copyist and
        <rdg type="corr" hand="corrector">...</rdg></app>     supplied by a corrector
    <gap reason="lacuna" .../>                                writing lost
    <supplied reason="unspecified">                           letters guessed to fill a hole

A verse with no <ab> at all is a lost page, a lesson that skips it, or a table that never quoted
it, so it gets no row. Only the first two patterns can make a verse `lacks`, and only when the
copyist's text of the verses directly before and after survives with no gap between. Everything
else without surviving first-hand text is deficient and gets no row either.
"""
from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

import pandas as pd
from lxml import etree

from john_tc.config import load_config

_TEI = "{http://www.tei-c.org/ns/1.0}"
_XML_SPACE = re.compile(r"\s+")
_AB_RE = re.compile(r"^B04K(\d+)V(\d+)$")
# VL 13 runs 6:57 on inside the <ab> of 6:56, with the verse number keyed as a word: |57|.
_INLINE_VERSE_RE = re.compile(r"^\|(\d+)\|$")
# Canon tables quote verses out of order, each headed by a note giving its reference. In 26 entries
# (22 of them in VL 10A) the number on the <ab> is wrong, and the note agrees with the Latin quoted.
_CANON_REF_RE = re.compile(r"^\s*John (\d+):(\d+)")
# Last verse of each chapter. Chapter 0 (the capitula) falls outside it and is dropped.
_LAST_VERSE = (51, 25, 36, 54, 47, 71, 53, 59, 41, 42, 57, 50, 38, 31, 27, 33, 26, 40, 42, 31, 25)
_VERSES = [f"B04K{c}V{v}" for c, last in enumerate(_LAST_VERSE, 1) for v in range(1, last + 1)]
_POSITION = {verse: i for i, verse in enumerate(_VERSES)}
# Not running text: editors' notes, running titles, margins, section numbers.
_SKIP = {_TEI + t for t in ("note", "fw", "seg", "num")}
_COLUMNS = ["verse_id", "siglum", "state", "supplied_by_corrector"]


def _is_guess(supplied: etree._Element) -> bool:
    """True where the editors filled a hole. Letters now illegible, or taken from an earlier editor
    who still read them (Irico and Bianchini for VL 3, Abbott for VL 14), are evidence."""
    source = supplied.get("source", "")
    if source:
        return "Conjecture" in source
    return supplied.get("reason") in ("unspecified", "lacuna")


def _surviving(e: etree._Element) -> str:
    """Text of a word without the letters the editors guessed or expanded."""
    if e.tag in (_TEI + "ex", _TEI + "note") or (e.tag == _TEI + "supplied" and _is_guess(e)):
        return ""
    return (e.text or "") + "".join(_surviving(c) + (c.tail or "") for c in e)


def _tokens(e: etree._Element) -> Iterator[tuple[str, str]]:
    """('word' | 'corrector' | 'gap', text) in document order."""
    for c in e.iterchildren(tag=etree.Element):
        if c.tag in _SKIP:
            continue
        if c.tag == _TEI + "rdg" and c.get("hand") != "firsthand":
            if any(t in ("word", "corrector") for t, _ in _tokens(c)):
                yield "corrector", ""
        elif c.tag == _TEI + "gap":
            yield "gap", ""
        elif c.tag == _TEI + "w":
            if text := _XML_SPACE.sub("", _surviving(c)):
                yield "word", text
            if c.find(f".//{_TEI}gap") is not None:
                yield "gap", ""
        else:
            yield from _tokens(c)


def _canon_ref(e: etree._Element) -> re.Match | None:
    for note in e.iter(_TEI + "note"):
        if note.get("type") == "canonRef" and (m := _CANON_REF_RE.match("".join(note.itertext()))):
            return m
    return None


def _events(root: etree._Element) -> list[tuple[str, str]]:
    """The manuscript as ('text' | 'gap' | 'omitted' | 'corrected', verse_id) in document order."""
    out: list[tuple[str, str]] = []
    for ab in root.iter(_TEI + "ab"):
        m = _canon_ref(ab) or _AB_RE.match(ab.get("n") or "")
        verse = f"B04K{m[1]}V{m[2]}" if m else ""
        tokens = list(_tokens(ab))
        words = [text for kind, text in tokens if kind == "word"]
        marked = words == ["OM"]
        if marked:
            tokens.remove(("word", "OM"))
        kinds = {kind for kind, _ in tokens}
        if kinds <= {"corrector"} and (marked or kinds):
            out.append(("corrected" if kinds else "omitted", verse))
            continue
        for kind, text in tokens:
            if m and (inline := _INLINE_VERSE_RE.match(text)):
                verse = f"B04K{m[1]}V{inline[1]}"
            elif kind != "corrector":
                out.append(("text" if kind == "word" else "gap", verse))
    return out


def _states(root: etree._Element) -> dict[str, tuple[str, bool]]:
    """verse_id -> (state, supplied_by_corrector) for one manuscript."""
    events = _events(root)
    has = {verse for kind, verse in events if kind == "text" and verse in _POSITION}
    states = {verse: ("has", False) for verse in has}
    absent = ("omitted", "corrected")
    i = 0
    while i < len(events):
        j = i
        while j < len(events) and events[j][0] in absent:
            j += 1
        run = events[i:j]
        if run and 0 < i and j < len(events):
            before, after = events[i - 1], events[j]
            # Neighbours must be the adjoining verses, so that a seam between two lessons or a leaf
            # bound out of place cannot pass for an omission.
            expected = [_POSITION.get(v) for _, v in [before, *run, after]]
            adjoining = None not in expected and all(
                b - a == 1 for a, b in zip(expected, expected[1:]))
            if before[0] == after[0] == "text" and adjoining:
                for kind, verse in run:
                    # A verse the manuscript has somewhere else is displaced, not lacking.
                    states.setdefault(verse, ("lacks", kind == "corrected"))
        i = max(j, i + 1)
    return states


def _header_text(root: etree._Element, path: str) -> str | None:
    e = root.find(f"{_TEI}teiHeader//" + path.replace("t:", _TEI))
    text = _XML_SPACE.sub(" ", "".join(e.itertext())).strip() if e is not None else ""
    return None if text in ("", "Unknown") else text


def _siglum(root: etree._Element) -> str:
    number = _header_text(root, "t:altIdentifier[@type='Vetus_Latina']/t:idno")
    if not number:
        raise ValueError("transcription header has no Vetus Latina number")
    return f"VL {number}"


def _transcriptions(folder: Path | None) -> list[tuple[str, etree._Element]]:
    folder = folder or load_config().path("latin")
    files = sorted(folder.glob("*.xml"))
    if not files:
        raise FileNotFoundError(f"no Latin transcriptions in {folder}")
    roots = [etree.parse(str(f)).getroot() for f in files]
    return sorted(((_siglum(r), r) for r in roots), key=lambda x: _siglum_order(x[0]))


def _siglum_order(siglum: str) -> tuple[int, str]:
    m = re.match(r"VL (\d+)(.*)", siglum)
    return int(m[1]), m[2]


def latin_presence(folder: Path | None = None) -> pd.DataFrame:
    """One row per manuscript and verse it has or lacks; deficient verses have no row."""
    rows = [(verse, siglum, *state)
            for siglum, root in _transcriptions(folder)
            for verse, state in sorted(_states(root).items(), key=lambda x: _POSITION[x[0]])]
    return pd.DataFrame(rows, columns=_COLUMNS)


def latin_witnesses(folder: Path | None = None) -> list[dict[str, str | bool | None]]:
    """Siglum, name, date and contents as printed in each TEI header; None where it gives none.

    `canon_table` marks tables that quote the opening words of selected verses. They can show that
    a verse was known, never that it was absent, and VL 10A is bound in the same codex as VL 10."""
    title = "t:msItem/t:title[@{http://www.w3.org/XML/1998/namespace}lang='en']"
    return [{"siglum": siglum,
             "name": _header_text(root, "t:msName"),
             "letter": _header_text(root, "t:altIdentifier[@type='GA']/t:idno"),
             "date": _header_text(root, "t:origDate"),
             "contents": _header_text(root, title),
             "canon_table": _canon_ref(root) is not None}
            for siglum, root in _transcriptions(folder)]
