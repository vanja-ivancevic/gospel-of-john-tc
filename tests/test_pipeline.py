"""Gates stop the run, whichever of them fails, and wording follows the numbers."""
from __future__ import annotations

import copy

import pytest

from john_tc import pipeline, report


def _good() -> dict:
    return {
        "known": {"pericope_adulterae": {"passed": True, "n_passage": 12, "worst_rank": 12, "n_verses": 879},
                  "john_5_4": {"passed": True, "rank": 17, "n_verses": 879},
                  "metric_checks": {"a": {"passed": True}}},
        "genealogy": {"gates": {"x": True}, "passed": True, "B": 100,
                      "clade_support": {"f1": {"exact": 1.0}, "f13": {"exact": 1.0}},
                      "negative_control": {"detected": True, "share": 0.4}},
        "five_four": {"n_omit": 13, "n_incl": 132, "p_value": 0.0001, "omitters_earlier": True},
        "robustness": {"all_robust": True, "min_spearman": 0.9, "maps": [1, 2], "threshold": 0.8,
                       "uncollated": {"trusted": True, "errors": [1], "error_varies": 0.002, "fragments": [1], "error_fragments": 0.01, "max_error": 0.02}},
        "written": {"stale": [], "manuscripts": {"01": {
            "n": dict(same=9, regularised=0, damaged=0, different=1),
            "differences": [dict(ref="1:1", written="α", collation="β", why="a slip")]}}}}


def test_all_good_passes():
    assert all(c["passed"] for c in pipeline.gates(_good()))


@pytest.mark.parametrize("path,value", [
    (("known", "pericope_adulterae", "passed"), False), (("known", "john_5_4", "passed"), False),
    (("known", "metric_checks", "a", "passed"), False), (("genealogy", "passed"), False),
    (("genealogy", "negative_control", "detected"), False), (("five_four", "p_value"), 0.5),
    (("written", "manuscripts", "01", "differences", 0, "why"), None), (("written", "stale"), ["01 1:1"]),
    (("robustness", "all_robust"), False), (("robustness", "uncollated", "trusted"), False), (("five_four",), {"skipped": "too few dated witnesses"}),
])
def test_each_gate_can_fail(path, value):
    r = copy.deepcopy(_good())
    at = r
    for k in path[:-1]:
        at = at[k]
    at[path[-1]] = value
    assert sum(not c["passed"] for c in pipeline.gates(r)) == 1


def _c(more, less, up, down, each=None):
    return {"other_hands": dict(alexandrian_to_byzantine=more, byzantine_to_alexandrian=less,
                                rate_to_byzantine=up, rate_to_alexandrian=down, each=each or {},
                                dated=dict(to_byzantine=0, to_alexandrian=0))}


def _ms(a, b, x, y):
    return dict(to_byzantine=a, to_alexandrian=b, rate_to_byzantine=x, rate_to_alexandrian=y)


def test_dated_hands_are_named_with_their_direction():
    most = dict(ga="04", hand="C2", when="about the 6th century", to_byzantine=9, to_alexandrian=0)
    line = report._hands_line(dict(to_byzantine=12, to_alexandrian=3, until=699, most=most), 40, 10)
    assert "15 of these 50" in line and "by the 7th century" in line and "all toward the Byzantine" in line
    both = report._hands_line(dict(to_byzantine=12, to_alexandrian=3, until=599,
                                   most=most | dict(to_alexandrian=2)), 40, 10)
    assert "by the 6th century" in both and "in both directions" in both
    assert "undated" in report._hands_line(dict(to_byzantine=0, to_alexandrian=0), 40, 10)


def test_corrector_codes_lose_the_letters_for_spelling_and_doubt():
    from john_tc.metrics.corrections import hand_of
    assert [hand_of(*x) for x in (("01Ccar", "01"), ("P66C*V", "P66"), ("05F", "05"), ("04C2rV", "04"), ("69-2C", "69"))] \
        == ["Cca", "C*", "F", "C2", "C"]


def test_corrections_sentence_follows_the_rates():
    each = {"01": _ms(24, 13, .07, .13), "04": _ms(73, 5, .4, .1), "2561": _ms(30, 0, .3, 0),
            "9": _ms(5, 5, .1, .1)}
    line = report._corrections_line(_c(132, 23, .04, .003, each))
    assert "toward the Byzantine" in line and "come from 04." in line
    assert "the reverse in 01 (7% of" in line and "In 9 the two rates are alike" in line
    assert "toward the Alexandrian" in report._corrections_line(_c(3, 40, .003, .04, each))
    assert "run both ways" in report._corrections_line(_c(30, 30, .04, .04, each))
    assert "too few" in report._corrections_line(_c(0, 3, 0.0, .01))
    assert "too few" in report._corrections_line(_c(0, 0, None, None))


@pytest.mark.parametrize("rank,survives,coef,say", [
    (1, True, -4, "less here than in any other"), (862, True, 4, "more here than in any other"),
    (1, False, -4, "chance can produce"), (5, True, -4, "clearly lower"), (400, False, 1, "higher"),
])
def test_prologue_sentence(rank, survives, coef, say):
    r = {"confounds": {"outcomes": {"between": {"placement": {"prologue": {
        "rank_low": rank, "n_windows": 862, "coef": coef}}}},
        "family": {("between", "prologue"): {"survives": survives}}}}
    assert say in report._plain_prologue(r)


def test_editions_sentence_needs_a_clear_difference():
    e = dict(differ=53, compared=5518, at_differences=.16, elsewhere=.15, p=.6)
    assert "as much as elsewhere" in report._editions_line(e)
    assert "more than usual" in report._editions_line(e | dict(at_differences=.49, p=.0001))
