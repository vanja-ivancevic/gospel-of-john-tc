"""Mistakes in the published collation that the transcriptions of the same project show.

data/curated/source_corrections.json names the place, the wrong and the right reading, and every siglum
that moves. The files in data/raw stay as published: the store is built with the sigla moved (`move`), and
the build stops if a siglum is not where the list says or if the transcription of that hand does not
have the word (`check`). The verse pages, the method page and the report say what was changed.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from lxml import etree

from john_tc.config import load_config
from john_tc.ingest.editions import plain
from john_tc.ingest.sigla import Siglum, parse_siglum
from john_tc.ingest.transcriptions import T
from john_tc.ingest.written import NU_BAR


NO_WORD = "om"


def path() -> Path:
    return load_config().root / "data" / "curated" / "source_corrections.json"


def load() -> dict[str, dict]:
    """app_id -> correction."""
    rows = json.loads(path().read_text(encoding="utf-8"))["corrections"]
    out = {r["unit"]: r for r in rows}
    if len(out) != len(rows):
        raise ValueError("two corrections for one place")
    return out


def hands(correction: dict) -> list[Siglum]:
    return [parse_siglum(w) for w in correction["witnesses"]]


def reference(app_id: str) -> tuple[int, int]:
    """Chapter and verse of a place."""
    c, v = re.match(r"B04K(\d+)V(\d+)/", app_id).groups()
    return int(c), int(v)


def move(app_id: str, readings: list[tuple[str, etree._Element]], correction: dict) -> None:
    """Move the listed sigla from one reading to the other. `readings`: (text, <rdg>) of the place.

    A reading nobody is left with goes. One the collation does not list is added where the correction says
    `new`, and only for the absence of a word."""
    if correction.get("new"):
        readings = [*readings, (NO_WORD, _add_absence(app_id, readings, correction))]
    found = {k: [r for text, r in readings if text == correction[k]] for k in ("from", "to")}
    if any(len(r) != 1 for r in found.values()):
        raise ValueError(f"{app_id}: the readings of the correction are not in the collation")
    (wrong,), (right,) = found["from"], found["to"]
    cited, listed = wrong.get("wit").split(), correction["witnesses"]
    if len(set(listed)) != len(listed) or not set(listed) <= set(cited):
        raise ValueError(f"{app_id}: not cited for {correction['from']}: {sorted(set(listed) - set(cited))}")
    wrong.set("wit", " ".join(w for w in cited if w not in listed))
    right.set("wit", " ".join([*right.get("wit").split(), *arrivals(correction)]))
    if not wrong.get("wit") and wrong.getparent() is not None:
        wrong.getparent().remove(wrong)


def arrivals(correction: dict) -> list[str]:
    """The sigla as they stand under the right reading."""
    return [correction.get("as", {}).get(w, w) for w in correction["witnesses"]]


def _add_absence(app_id: str, readings: list[tuple[str, etree._Element]], correction: dict) -> etree._Element:
    if correction["to"] != NO_WORD or any(text == NO_WORD for text, _ in readings):
        raise ValueError(f"{app_id}: not a new absence of a word")
    letters = [r.get("n") for _, r in readings if r.get("type") != "lac"]
    new = etree.Element(readings[0][1].tag, n=chr(ord(max(x[0] for x in letters)) + 1), type="om",
                        varSeq=str(len(letters) + 1), wit="")
    new.text = NO_WORD
    readings[len(letters) - 1][1].addnext(new)
    return new


def _phrase(words: list[str]) -> str:
    return " ".join(["", *(plain(w.replace(NU_BAR, "ν")) for w in words), ""])


def passages_of(root: etree._Element, verse_id: str, first_hand: bool) -> list[str]:
    """The verse as a transcription has it, once per copy, without the words of the other hands."""
    other = "corr" if first_hand else "orig"
    return [_phrase(["".join(w.itertext()) for w in ab.iter(T + "w")
                     if not any(a.get("type") == other for a in w.iterancestors(T + "rdg"))])
            for ab in root.iter(T + "ab") if ab.get("n") == verse_id]


def _borne_out(c: dict, text: list[str]) -> bool:
    """Where a word is present or absent, `written` has to show it among its neighbours."""
    has = lambda words, passage: _phrase(words.split()) in passage                              # noqa: E731
    if NO_WORD not in (c["from"], c["to"]):
        return any(has(c["written"], t) for t in text) and not any(has(c["from"], t) for t in text)
    shown = c["to"] == NO_WORD or has(c["to"], _phrase(c["written"].split()))
    return shown and len(c["written"].split()) > 1 and any(has(c["written"], t) for t in text)


def check(corrections: dict[str, dict]) -> None:
    """Does the transcription of every hand have the words, and not those the collation cites it for?"""
    folder = load_config().path("transcriptions")
    for app_id, c in corrections.items():
        for raw, s in zip(c["witnesses"], hands(c), strict=True):
            root = etree.parse(str(folder / f"04_{s.base_ga}.xml")).getroot()
            text = passages_of(root, app_id.split("/")[0], s.hand == "firsthand")
            if not _borne_out(c, text):
                raise ValueError(f"{app_id}: the transcription does not bear out the correction for {raw}")
