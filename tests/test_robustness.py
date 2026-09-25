"""Robustness stress-test — the headline findings must survive resampling/perturbation."""
from __future__ import annotations

import pytest

from john_tc.config import load_config


@pytest.fixture(scope="module")
def r():
    if not load_config().path("collation_db").exists():
        pytest.skip("collation store not built")
    from john_tc.validate.robustness import run
    return run(B=80)


def test_map_not_driven_by_one_family(r):
    loo = r["leave_one_family_out"]
    assert loo["min_spearman"] >= 0.8
    assert loo["ch21_stays_low"]


def test_confound_effects_are_robust(r):
    # The Prologue-stability effect must be robustly negative under the chapter-cluster bootstrap.
    c = r["confounds"]
    assert c["prologue_robust_negative"], f"prologue CI {c['prologue_ci']} not robustly negative"
    # The synoptic (harmonisation) effect is point-positive and survives verse-level FDR, but its
    # chapter-cluster bootstrap CI includes zero since the design-consistent bootstrap replaced
    # the i.i.d. resample (plus the corrected synoptic verse list and token verse lengths). It is
    # reported as suggestive, so robustness here is NOT asserted — only that it is honestly
    # flagged (robust_positive must match whether the CI excludes zero).
    lo, hi = c["synoptic_ci"]
    assert c["synoptic_robust_positive"] == (lo > 0)


def test_overall_verdict(r):
    # The verdict is the honest conjunction, not a blanket "robust": with the synoptic CI
    # including zero it is False, and that must propagate (a False verdict is a finding).
    c = r["confounds"]
    loo = r["leave_one_family_out"]
    expected = bool(loo["min_spearman"] >= 0.8 and loo["ch21_stays_low"]
                    and c["prologue_robust_negative"] and c["synoptic_robust_positive"])
    assert r["all_robust"] is expected
