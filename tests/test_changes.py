"""Kinds of change, eye-skip, corrections, and the second edition."""
from __future__ import annotations

import pytest

from john_tc.analysis.changes import (
    between_readings, classify, omissions, skip_ending, skip_verdict, words_in_dispute)
from john_tc.ingest.editions import _slices, accented, base_text, fold, plain


@pytest.mark.parametrize("old,new,kind", [
    ("ο λογος", "λογος ο", "order"),
    ("λογος", "ο λογος", "article"),
    ("ειπεν", "ειπεν ουν", "connective"),
    ("ειπεν αυτω", "ειπεν", "pronoun"),
    ("ειπεν αυτω", "και ειπεν", "small"),
    ("λεγει", "ειπεν", "form"),             # both belong to λέγω
    ("θεος", "υιος", "word"),
    ("om", "ο ων εν τω ουρανω", "added"),
    ("ο ων εν τω ουρανω", "", "omitted"),
    ("ο αγιος του θεου", "ο χριστος ο υιος του θεου", "rewritten"),
    ("εστιν", "εστι", "spelling"),
    ("λεγουσιν", "λεγουσι", "spelling"),
    ("λεγειν", "λεγει", "form"),            # infinitive and finite verb, no movable nu
])
def test_classify(old, new, kind):
    assert classify(old, new) == kind


def test_readings_the_edition_separates_are_never_spelling():
    assert between_readings("εστιν", "εστι") == "form"
    assert fold("μέν") != fold("με") and fold("μηδέν") != fold("μηδέ")


def test_every_word_is_same_split_or_divided(store):
    d = words_in_dispute()
    assert d["same_share"] + d["split_share"] + d["divided_share"] == pytest.approx(1)
    assert d["divided_words"] > 0 and d["wording_words"] <= d["split_words"]


def test_a_finding_is_not_claimed_when_the_test_fails():
    row = dict(band="4–8", n=9, observed=.05, expected=.08, p=.97)
    assert "no clear trace" in skip_verdict(row)
    assert "fits copying slips" in skip_verdict(row | dict(observed=.3, p=.001))


def test_eye_skip_needs_a_shared_ending_or_beginning():
    words = "τον κοσμον ινα κρινη τον κοσμον αλλ".split()
    assert skip_ending(words, 2, 6, 3) == "-μον"
    assert skip_ending(words, 2, 4, 3) is None
    assert skip_ending("αυτος λεγει ταυτα λεγουσιν".split(), 1, 3, 3) == "λεγ-"


def test_omissions_have_a_chance_between_zero_and_one(store):
    om = omissions()
    assert om.words.min() >= 2 and om.chance.between(0, 1).all()
    assert "B04K13V32/2-12" in set(om[om.skip.notna()].app_id)     # εν αυτω ... εν αυτω


def test_words_are_compared_without_accents_and_movable_nu():
    assert plain("Ἐν") == "εν" and plain("λόγος") == "λογοσ"
    assert fold("ἐστίν") == fold("ἐστί") and fold("ἀλλ’") == fold("ἀλλά")


def test_edition_words_line_up_with_the_base():
    start, end = _slices(["εν", "αρχη", "ην"], ["εν", "τη", "αρχη", "ην"])
    assert (start[1], end[1]) == (2, 3)


def test_accents_never_change_a_letter(store):
    base = base_text()
    for vid, words in accented().items():
        for i, w in words.items():
            assert plain(w) == plain(base[vid][i - 1])


def test_sblgnt_reading_at_known_places(store):
    got = dict(store.execute("""SELECT s.app_id, any_value(r.reading_text) FROM sblgnt s JOIN readings r
        ON r.app_id=s.app_id AND r.reading_group=s.reading_group WHERE s.app_id IN
        ('B04K1V34/18-22', 'B04K1V18/12-12') AND r.reading_type IS DISTINCT FROM 'subreading'
        GROUP BY 1""").fetchall())
    assert got == {"B04K1V34/18-22": "εκλεκτος του θεου", "B04K1V18/12-12": "θεος"}


def test_corrections_change_the_text_and_skip_lectionaries(store):
    from john_tc.metrics.corrections import corrections
    c = corrections()
    assert (c.first_hand != c.corrected).all() and not c.base_ga.str.startswith("L").any()
    own = c[(c.base_ga == "04") & (c.app_id == "B04K1V18/12-12")]
    assert len(own) == 1 and not own.by_copyist.iloc[0]            # 04: θεος, C2: υιος
