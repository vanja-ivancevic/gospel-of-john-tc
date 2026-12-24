"""Transcriptions of the Center for New Testament Restoration (data/raw/cntr), read into the tokens of written.py.

One line per verse: book, chapter and verse as 43001050, then the words. The marks (CNTR Technical Reference, 1.2):

    %  the letter before it is damaged             ^  the letter before it is lost
    ~  the word is supplied, + by its probability  (without marks on its letters, all of it is lost)
    =  short form of a sacred name                 $  number written with letters
    \\ | /  page, column, line begins; a number after it says how many are skipped, 0 that nobody knows
    &  gap within a line                           *  words of the verse are lost here

A word with a sign this reader does not know, and any correction, stops the build.
"""
from __future__ import annotations

import re
from pathlib import Path

from john_tc.config import load_config
from john_tc.ingest.written import NU_BAR

JOHN = "43"
_DOT = "\N{COMBINING DOT BELOW}"
_GAP = dict(g="words lost")
_BREAK = r"[\\|/]\d*|&\d*|\*"
_WORD = re.compile(rf"(?P<before>(?:{_BREAK})*)(?P<vid>\+?)(?P<supplied>~?)(?P<short>[=$]?)"
                   rf"(?P<letters>(?:[α-ω{NU_BAR}][%^]?|[\\|/])*[α-ω{NU_BAR}][%^]?)(?P<after>(?:{_BREAK})*)")


def _lost(marks: str) -> bool:
    """Do words stand lost here? Yes at a gap in the verse, and where pages, columns or lines are skipped."""
    return "*" in marks or bool(re.search(r"[\\|/]\d", marks))


def _shown(letters: str, supplied: bool) -> str:
    """Letters as written.py shows them: lost ones in brackets, a dot under a damaged one."""
    parts = re.findall(rf"([α-ω{NU_BAR}])([%^]?)", letters)
    whole = supplied and not any(mark for _, mark in parts)
    parts[-1] = (parts[-1][0].replace("σ", "ς"), parts[-1][1])
    text = "".join(f"[{ch}]" if whole or mark == "^" else ch + _DOT * (mark == "%") for ch, mark in parts)
    return text.replace("][", "")


def tokens(verse: str) -> list:
    out = []
    for chunk in verse.split():
        m = _WORD.fullmatch(chunk)
        if not m:
            raise ValueError(f"unknown form in a CNTR transcription: {chunk!r}")
        if _lost(m["before"]):
            out.append(_GAP)
        text = _shown(m["letters"], bool(m["vid"] or m["supplied"]))
        if m["short"]:
            out.append(dict(t=text, k="n" if m["short"] == "=" else "d"))
        else:
            out.append(dict(t=text, x=re.sub(r"[\[\]" + _DOT + "]", "", text).replace(NU_BAR, "ν")) if NU_BAR in text else text)
        if _lost(m["after"]):
            out.append(_GAP)
    return out


def read(ga: str, folder: Path | None = None) -> dict[tuple[int, int], list[dict]]:
    """(chapter, verse) -> passages, as written.read gives them. Where the verse before or after is not there, the
    edge of the verse counts as lost, since the transcription does not always say so."""
    path = (folder or load_config().path("cntr")) / f"{ga}.txt"
    rows = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        ref, _, text = line.partition(" ")
        if ref.startswith(JOHN) and text.strip():
            rows[int(ref[2:5]), int(ref[5:8])] = tokens(text)
    out = {}
    for (c, v), found in rows.items():
        before, after = (c, v - 1) in rows or (v == 1 and any(x[0] == c - 1 for x in rows)), (c, v + 1) in rows or any(
            x == (c + 1, 1) for x in rows)
        edge = [] if before or found[0] == _GAP else [_GAP]
        rest = [] if after or found[-1] == _GAP else [_GAP]
        out[c, v] = [dict(p=None, t=edge + found + rest)]
    return out
