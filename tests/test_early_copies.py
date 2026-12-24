"""Early copies from the Center for New Testament Restoration: the marks of their files, and what is said of them."""
from __future__ import annotations

import re

import pandas as pd
import pytest

from john_tc.config import load_config
from john_tc.ingest import cntr
from john_tc.ingest.editions import plain
from john_tc.ingest.written import NU_BAR
from john_tc.validate import early_copies as ec

GAP = dict(g="words lost")


def test_marks_on_letters():
    assert cntr.tokens("τ%ο^υ^ μισειν γονε^ι^σ^") == ["τ̣[ου]", "μισειν", "γον[εις]"]


def test_supplied_words_are_lost_unless_their_letters_are_marked():
    assert cntr.tokens("~σε +ουν +~ει ~σ^ε") == ["[σε]", "[ουν]", "[ει]", "[σ]ε"]


def test_breaks_and_gaps():
    assert cntr.tokens("/ου κοσ/μοσ") == ["ου", "κοσμος"]
    assert cntr.tokens(r"\283*ο αλλ*") == [GAP, "ο", "αλλ", GAP]
    assert cntr.tokens("|/24ουτοσ") == [GAP, "ουτος"]


def test_short_forms_and_the_bar_for_nu():
    assert cntr.tokens("=χν ανεβησα¯") == [dict(t="χν", k="n"), dict(t="ανεβησα¯", x="ανεβησαν")]


def test_unknown_marks_stop():
    for text in ("x{λογοσ}", "λογοσ?", "[λογοσ]"):
        with pytest.raises(ValueError, match="unknown form"):
            cntr.tokens(text)


def test_the_edge_beside_a_missing_verse_is_lost(tmp_path):
    (tmp_path / "X.txt").write_text("42001001 αλλο\n43001050 α\n43001051 β\n43002001 γ\n", encoding="utf-8")
    got = {k: v[0]["t"] for k, v in cntr.read("X", tmp_path).items()}
    assert got == {(1, 50): [GAP, "α"], (1, 51): ["β"], (2, 1): ["γ", GAP]}


@pytest.mark.parametrize("ga", load_config()["uncollated"]["early"])
def test_no_letter_is_lost_on_the_way(ga):
    """The files read a second way: letters only."""
    for line in (load_config().path("cntr") / f"{ga}.txt").read_text(encoding="utf-8").splitlines():
        if not line:
            continue
        shown = [t if isinstance(t, str) else t.get("t", "") for t in cntr.read(ga)[int(line[2:5]), int(line[5:8])][0]["t"]]
        letters = plain("".join(re.findall(rf"[α-ως{NU_BAR}]", "".join(shown))))
        assert letters == plain("".join(re.findall(rf"[α-ω{NU_BAR}]", line[8:])))


def test_groups_without_a_clear_reading_take_no_side():
    assert ec.leading("f1=base;f13=divided;Byz=b") == {"f1": "base", "Byz": "b"}
    assert ec.leading(None) == {}


def _result(votes: bool, after: float) -> dict:
    copies = pd.DataFrame([dict(ga="P1", dated="III", verses=2, read=9, own=0, unsure=1, outside=0, votes=votes, n_diag=1,
                                sides={"f1": [0, 1], "Byz": [1, 1]})])
    places = [dict(ga="P1", ref="1:1", text="λογοσ *", instead="", groups=["Byz"], n=3, of=9),
              dict(ga="P1", ref="1:2", text="", instead="απ αρτι", groups=[], n=1, of=9)]
    return dict(copies=copies, places=places, thin=[], lifted=[], limit=3,
                effect=dict(between=(5.0, after), within=(3.0, 3.0), all=(4.0, 4.0), chapter=0.0, leading=0, places=10))


def test_wording_follows_the_numbers():
    still, moved = _result(False, 5.0), _result(True, 5.1)
    assert "stays as it is" in ec.for_readers(still) and "from 5.00 to 5.10" in ec.for_readers(moved)
    text = "\n".join(ec.report_lines(still))
    assert "λογος […]" in text and "without απ αρτι | none" in text and "as it was" in text
    assert "goes from 5.000 to 5.100" in "\n".join(ec.report_lines(moved))
    assert "CC BY-SA 4.0" in text
