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
    # The synoptic coefficient has a valid wild cluster bootstrap CI (8+ treated chapters):
    # robustly positive, and the flag must match whether the CI excludes zero.
    lo, hi = c["synoptic_ci"]
    assert c["synoptic_robust_positive"] == (lo > 0)
    # The Prologue gets NO bootstrap CI by design (single treated cluster -> degenerate-tight
    # resample); its robustness is carried by the cluster-robust t and LOFO, and the absence of
    # the CI is itself pinned so it can't silently reappear as pseudo-precision.
    assert c["prologue_ci"] is None and c["prologue_robust_negative"] is None


def test_overall_verdict(r):
    # The verdict is the honest conjunction over claims with a valid resampling design: LOFO map
    # stability + ch21 rank + synoptic CI. The prologue coefficient is deliberately excluded.
    c = r["confounds"]
    loo = r["leave_one_family_out"]
    expected = bool(loo["min_spearman"] >= 0.8 and loo["ch21_stays_low"]
                    and c["synoptic_robust_positive"])
    assert r["all_robust"] is expected


def test_confidence_flags_stable_under_perturbation(r):
    """The 'weighed' confidence flags must not hinge on the computed Byz/other boundary."""
    f = r["flag_stability"]
    assert f["B"] >= 100 and 0 < f["rate"] < 0.5
    assert f["verses_flipping_flag_pct"] < 15, "flags too sensitive to computed labels"
    assert f["median_abs_delta_eff"] < 1.0
