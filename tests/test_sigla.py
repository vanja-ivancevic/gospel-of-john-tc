"""The siglum grammar: who is a witness, whose hand it is, and what must never be merged."""
from __future__ import annotations

import re

import pytest
from lxml import etree

from john_tc.config import load_config
from john_tc.ingest.sigla import is_lectionary, parse_siglum


@pytest.mark.parametrize("raw,base,parent,hand", [
    ("01", "01", "01", "firsthand"), ("01*", "01", "01", "firsthand"),
    ("01Cca", "01", "01", "corrector"), ("P66C*", "P66", "P66", "corrector"),
    ("01S1", "01", "01", "corrector"), ("032S", "032S", "032", "firsthand"),
    ("1571S2", "1571S2", "1571", "firsthand"), ("05B", "05", "05", "corrector"),
    ("05secunda", "05", "05", "corrector"), ("028A", "028", "028", "alternative"),
    ("69-2", "69", "69", "firsthand"), ("L252-S1W1D2", "L252", "L252", "firsthand"),
    ("L60-M9D21b", "L60", "L60", "firsthand"),
])
def test_witness_and_hand(raw, base, parent, hand):
    s = parse_siglum(raw)
    assert (s.base_ga, s.parent_ga, s.hand) == (base, parent, hand)


def test_flags():
    assert parse_siglum("346V").videtur and not parse_siglum("346").videtur
    assert parse_siglum("13r").regularised


@pytest.mark.parametrize("raw", ["", "basetext", "01X9", "33B", "01CcaZ", "Q12"])
def test_unknown_sigla_stop_the_build(raw):
    with pytest.raises(ValueError):
        parse_siglum(raw)


def test_every_siglum_of_the_apparatus_parses():
    raw = set()
    for f in load_config().path("ecm_positive").glob("*.xml"):
        for r in etree.parse(str(f)).iter("{http://www.tei-c.org/ns/1.0}rdg"):
            raw |= set((r.get("wit") or "").split())
    raw.discard("basetext")
    parsed = [parse_siglum(w) for w in raw]
    assert len({s.parent_ga for s in parsed}) == 214       # the edition's own count
    assert len({s.base_ga for s in parsed}) == 236
    assert all(re.fullmatch(r"(P|L)?\d+", s.parent_ga) for s in parsed)
    assert is_lectionary("L17") and not is_lectionary("P66")
