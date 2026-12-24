"""Manuscripts outside the collation, read at its places: the rules, on small made-up verses."""
from __future__ import annotations

import pandas as pd
import pytest

from john_tc.config import load_config
from john_tc.validate import uncollated as uc


def _place(start, end, *readings, overlay=False):
    """The first reading is the base. A pair gives (letter, words)."""
    given = [("base", readings[0])] + [x if isinstance(x, tuple) else (chr(98 + i), x) for i, x in enumerate(readings[1:])]
    return uc.Place(f"{start}-{end}", start, end, overlay,
                    tuple(uc.Reading(f"r{i}", g, "text", tuple(w.split())) for i, (g, w) in enumerate(given)))


VERSE = [_place(2, 2, "ο"), _place(4, 4, "θεοσ", "υιοσ", "κυριοσ"), _place(5, 5, "", "δε"),
         _place(6, 8, "ειπεν αυτω", "λεγει αυτω"), _place(10, 10, "παντα")]


def _read(tokens, places=VERSE, known=frozenset()):
    own = uc.words_of(tokens)
    path, outside = uc.thread(own, places, known)
    return {f.app_id: (f.kind, f.group) for f in (uc.judge(own, *step) for step in path)}, outside


def test_each_word_finds_its_place():
    got, outside = _read(["ο", dict(t="υς", x="υιος", k="n"), "δε", "λεγει", "αυτω", "παντα"])
    assert got == {"2-2": ("text", "base"), "4-4": ("text", "b"), "5-5": ("text", "b"),
                   "6-8": ("text", "b"), "10-10": ("text", "base")}
    assert outside == 0


def test_an_empty_gap_agrees_with_the_base():
    assert _read(["ο", "θεος", "ειπεν", "αυτω", "παντα"])[0]["5-5"] == ("text", "base")


def test_spelling_and_slips_are_no_reading_of_their_own():
    got, _ = _read(["ο", "θεος", "ιπεν", "αυτω", "παντα"])
    assert got["6-8"] == ("text", "base")
    assert _read(["ο", "θεος", "ειπεν", "αυτω", "παντται"])[0]["10-10"] == ("text", "base")


def test_a_missing_or_added_or_other_word_is_new():
    got, _ = _read(["ο", "θεος", "ειπεν", "παντα"])
    assert got["6-8"] == ("new", "new:ειπεν")
    got, _ = _read(["ο", "θεος", "και", "ειπεν", "αυτω", "παντα"])
    assert got["5-5"] == ("new", "new:και") and got["4-4"] == got["6-8"] == ("text", "base")
    assert _read(["ο", "μωσης", "ειπεν", "αυτω", "παντα"])[0]["4-4"][0] == "new"


def test_a_word_where_the_collation_has_no_place_is_counted_and_not_scored():
    got, outside = _read(["ο", "θεος", "ειπεν", "αυτω", "νυν", "παντα"])
    assert outside == 1 and all(x == ("text", "base") for x in got.values())


def test_lost_letters_leave_a_place_open_unless_only_one_group_fits():
    assert _read(["ο", "[θε]ος", "ειπεν", "αυτω", "παντα"])[0]["4-4"] == ("ambiguous", None)
    assert _read(["ο", "θ[εος]", "ειπεν", "αυτω", "παντα"])[0]["4-4"] == ("text", "base")
    assert _read(["ο", "[θεος]", "ειπεν", "αυτω", "παντα"])[0]["4-4"] == ("lac", None)


def test_nothing_is_said_beside_a_gap():
    got, _ = _read(["ο", "θεος", dict(g="6 letters lost"), "παντα"])
    assert got["5-5"] == got["6-8"] == ("lac", None)
    assert got["4-4"] == got["10-10"] == ("text", "base")


def test_the_rest_of_a_reading_can_stand_in_the_gap_beside_its_words():
    got, _ = _read(["ο", dict(g="words lost"), "αυτω", "παντα"])
    assert got["6-8"] == ("ambiguous", None)


def test_a_longer_variant_beats_several_short_ones():
    places = [_place(2, 2, "α", ("b", "")), _place(2, 4, "α β", ("c", ""), overlay=True), _place(4, 4, "β", ("b", "")),
              _place(6, 6, "γαμοσ")]
    assert _read(["γαμος"], places)[0] == {"2-4": ("text", "c"), "6-6": ("text", "base")}
    assert set(_read(["α", "β", "γαμος"], places)[0]) == {"2-2", "4-4", "6-6"}


def test_letters_that_cannot_tell_two_readings_apart():
    assert _read(["μενει"], [_place(2, 2, "μενει", "μενει")])[0] == {"2-2": ("ambiguous", None)}


def test_unknown_short_form_stops():
    with pytest.raises(ValueError, match="short form"):
        uc.words_of([dict(t="ζζς", k="n")])


def test_own_readings_are_hidden_from_the_path_of_a_control(store):
    app, rid, ga = store.execute("""SELECT app_id, any_value(reading_id), any_value(base_ga) FROM attestation
        JOIN readings USING (app_id, reading_id) WHERE status='text' AND NOT is_lemma AND regexp_full_match(reading_text, '[α-ω]+')
        GROUP BY app_id, reading_id HAVING count(*) = 1 AND any_value(base_ga) = '07' ORDER BY 1 LIMIT 1""").fetchone()
    def ids(without):
        return {(p.app_id, r.id) for ps in uc.places(store, without).values() for p in ps for r in p.readings}
    assert (app, rid) in ids(None) and (app, rid) not in ids(ga)
    assert {p.app_id for ps in uc.places(store, ga).values() for p in ps} == {p.app_id for ps in uc.places(store).values() for p in ps}


def test_the_word_places_of_a_verse_never_overlap(store):
    for places in uc.places(store).values():
        plain = sorted((p.start, p.end) for p in places if not p.overlay)
        assert all(a[1] < b[0] for a, b in zip(plain, plain[1:]))


def test_wording_follows_the_numbers():
    r = dict(manuscripts=pd.DataFrame(dict(ga=["021", "0101"], votes=[True, False], family=["Byz", "fragment"])),
             errors=[1, 2], error_varies=0.0123)
    low = load_config()["stats"]["robust_min_spearman"]
    assert "hardly changes" in uc.for_readers(r, 1.0) and "1.2%" in uc.for_readers(r, 1.0)
    assert "1 in the Byzantine group and 1 in no group" in uc.for_readers(r, 1.0)
    assert "stays close" in uc.for_readers(r, low) and "differs clearly" in uc.for_readers(r, low - 0.01)
