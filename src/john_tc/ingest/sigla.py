"""Total grammar for the witness sigla of the IGNTP/INTF apparatus of John.

    01        first hand                    01*       first hand, where a corrector is also cited
    01Cca     corrector (hand ca)           P66C*     correction by the first hand
    05B 05J1  Bezae's lettered correctors   05secunda second hand
    032S      supplement: replacement leaves copied later, a different text with its own date
    028A      alternative reading           69-2      second copy of the passage in one manuscript
    L5-S1W1D2 lesson (Synaxarion day)       L60-M9D21b  lesson (Menologion day, part b)
    ...r      regularised spelling          ...V      videtur: attributed with uncertainty

A supplement is its own witness (`032S`, parent `032`): it was written centuries after the leaves it
replaces, so it cannot inherit the parent's date or family. The one exception is Sinaiticus, where
S1/S2 are scriptorium correctors of the original (config witness.corrector_supplements).

`parse_siglum` fails on anything outside this grammar, so an unknown suffix stops the build instead
of being filed under "other".
"""
from __future__ import annotations

import re
from typing import NamedTuple

from john_tc.config import load_config

_SIGLUM = re.compile(
    r"^(?P<ga>P\d+|L\d+|\d+)"
    r"(?P<sup>S\d*)?"
    r"(?:-(?P<place>\d+|(?:S\d+W\d+D\d+|M\d+D\d+|R\d+|Sp\d+|Va\d+|A\d+)[a-qs-z]?(?:-\d+)?))?"
    r"(?P<hand>secunda|\*|C(?:ca|cb\d*|sm|[abcd]|\d+)?\*?A?|[A-K]\d*)?"
    r"(?P<flags>[rV]*)$"
)


class Siglum(NamedTuple):
    base_ga: str         # witness identity: GA number, plus the supplement marker if any
    parent_ga: str       # the codex
    hand: str            # firsthand | corrector | alternative
    place: str           # lesson or repeated-passage id ('' when the text is continuous)
    videtur: bool
    regularised: bool


def parse_siglum(raw: str, corrector_supplements: tuple[str, ...] = ("01S1", "01S2"),
                 lettered_correctors: tuple[str, ...] = ("05",)) -> Siglum:
    m = _SIGLUM.match(raw)
    if not m:
        raise ValueError(f"siglum outside the documented grammar: {raw!r}")
    ga, sup, hand = m["ga"], m["sup"] or "", m["hand"] or ""
    if ga + sup in corrector_supplements:
        base, kind = ga, "corrector"
    else:
        base = ga + sup
        if hand in ("", "*"):
            kind = "firsthand"
        elif hand == "A" and ga not in lettered_correctors:
            kind = "alternative"
        elif hand[0] in "BDEFGHIJK" and ga not in lettered_correctors:
            raise ValueError(f"lettered corrector on an unexpected witness: {raw!r}")
        else:
            kind = "corrector"
    flags = m["flags"]
    return Siglum(base, ga, kind, m["place"] or "", "V" in flags, "r" in flags)


def is_lectionary(base_ga: str) -> bool:
    return base_ga.startswith("L")


def kind_of(ga: str) -> str:
    """papyrus, majuscule, minuscule or lectionary: the first sign of the number, unless config knows better."""
    known = load_config()["corpus"]["kinds"].get(ga)
    return known or {"P": "papyrus", "0": "majuscule", "L": "lectionary"}.get(ga[0], "minuscule")
