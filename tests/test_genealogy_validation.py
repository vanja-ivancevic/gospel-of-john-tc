"""The checks on the groups: known answers, the gates on the real store, and a negative control."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from john_tc.config import load_config
from john_tc.metrics.family_lists import CLADE_BENCHMARK
from john_tc.validate import genealogy as V


@pytest.fixture(scope="module")
def res():
    if not load_config().path("collation_db").exists():
        pytest.skip("collation store not built")
    return V.run(B=20)


def test_silhouette_uses_measured_pairs_only():
    wits = list("abcd")
    dist = np.array([[0, .1, .5, 1.], [.1, 0, .5, .5], [.5, .5, 0, .1], [1., .5, .1, 0]])
    measured = np.ones((4, 4), dtype=bool)
    measured[0, 3] = measured[3, 0] = False
    s = V.silhouettes(wits, dist, measured, dict(a="x", b="x", c="y", d="y")).set_index("ga")
    assert s.silhouette["a"] == pytest.approx((.5 - .1) / .5)
    assert s.nearest_other["a"] == "y"


def test_visitors_do_not_count_as_members():
    wits = list("abc")
    dist = np.array([[0, .2, .2], [.2, 0, .4], [.2, .4, 0]])
    measured = np.ones((3, 3), dtype=bool)
    s = V.silhouettes(wits, dist, measured, dict(a="x", b="y"), {"c": "x"}).set_index("ga")
    assert not s.member["c"] and s.silhouette["c"] == pytest.approx(0.5)
    assert np.isnan(s.silhouette["a"])         # no other member, so nothing to compare with


def test_scramble_stays_within_units_and_is_seeded():
    codes = np.random.default_rng(0).integers(-1, 5, (40, 30))
    out = V.scramble(codes, 0.4, seed=1)
    assert np.array_equal(out, V.scramble(codes, 0.4, seed=1))
    assert np.array_equal(out < 0, codes < 0)
    assert all(set(a) <= set(b) for a, b in zip(out, codes))
    assert (out != codes).any()


def test_anchor_check_catches_a_wrong_label():
    fam = {w: "mixed" for w in V.NOT_BYZANTINE} | {w: "Byz" for w in V.CLEARLY_BYZANTINE}
    meta = pd.DataFrame({"base_ga": list(fam), "family": list(fam.values())})
    assert V.anchor_labels(meta)["wrong"] == []
    meta.loc[meta.base_ga == "05", "family"] = "Byz"
    assert V.anchor_labels(meta)["wrong"] == ["05"]


def test_all_gates_pass(res):
    assert res["gates"] == dict.fromkeys(res["gates"], True)
    assert res["passed"] is True


def test_gates_fail_on_scrambled_readings(res):
    nc = res["negative_control"]
    assert nc["detected"] and not all(nc["gates"].values())


def test_support_counts_exact_clades(res):
    for f, members in CLADE_BENCHMARK.items():
        s = res["clade_support"][f]
        assert s["n"] == len(members) and 0 <= s["exact"] <= s["compact"] <= 1


def test_curve_covers_the_configured_range(res):
    lo, hi = load_config()["genealogy"]["k_range"]
    assert [c["k"] for c in res["ari_curve"]] == list(range(lo, hi + 1))


def test_clusters_partition_the_witnesses(res):
    members = [w for c in res["clusters"] for w in c["members"]]
    assert len(members) == len(set(members)) == res["n_witnesses"]
    assert len(res["clusters"]) <= load_config()["genealogy"]["k_shown"]


def test_report_and_summary(res, tmp_path):
    text = V.write_report(res, tmp_path / "v.md").read_text(encoding="utf-8")
    assert "\u2014" not in text and "nan" not in text.lower().split()
    assert 2 <= len(V.summary_lines(res)) <= 6


def test_report_says_so_when_checks_fail(res, tmp_path):
    bad = res | {
        "passed": False, "gates": res["gates"] | {"anchors": False},
        "anchors": res["anchors"] | {"wrong": ["05"]},
        "negative_control": res["negative_control"] | {
            "detected": False, "gates": dict.fromkeys(res["negative_control"]["gates"], True)}}
    text = V.write_report(bad, tmp_path / "v.md").read_text(encoding="utf-8")
    for phrase in ("**Overall: FAILED**", "Out of line: 05", "the checks are too weak"):
        assert phrase in text
    lines = "\n".join(V.summary_lines(bad))
    assert "that fail: anchors" in lines and "too weak" in lines and "All checks" not in lines


def test_shift_wording_follows_the_interval():
    row = {"ga": "01", "partner": "03", "to": (8, 38), "shift": 0.1}
    assert V._shift(row | {"ci": [0.05, 0.2]}) == "rises"
    assert V._shift(row | {"ci": [-0.2, -0.05]}) == "falls"
    assert V._shift(row | {"ci": [-0.1, 0.3]}) == "shows no clear change"
