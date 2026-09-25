"""RQ4 stylometry — method validity + the size-controlled (honest) section result."""
from __future__ import annotations

import pytest

from john_tc.config import load_config


def test_load_book_parses():
    from john_tc.analysis.stylometry import load_book
    jn = load_book("Jn")
    assert len(jn) > 14000
    assert {"chapter", "verse", "pos", "tok"}.issubset(jn.columns)
    assert (jn.chapter == 1).any()
    jn_f = load_book("Jn", feature="form")
    assert not (jn_f.tok == jn.tok).all(), "form mode must differ from lemma mode"


@pytest.fixture(scope="module")
def res():
    if not (load_config().root / "data/raw/morphgnt/64-Jn-morphgnt.txt").exists():
        pytest.skip("MorphGNT data not present")
    from john_tc.analysis.stylometry import run
    return run()


def test_method_separates_authors_at_scale(res):
    """Function-word Delta must clearly separate authors when samples are large (power)."""
    assert res["large_sample_separates"]
    assert res["large_sample"]["diff_author"] > res["large_sample"]["same_author"]


def test_old_prologue_ch21_claims_do_not_survive(res):
    """Size-matched permutation test (the headline): the Prologue/ch21 'distinct'
    claims are NOT significant. (The Farewell Discourse may register-differ — a genre signal,
    reported honestly, not an authorship claim.)"""
    t = res["section_tests"]
    assert t["prologue"]["seam"] is False
    assert t["ch21"]["seam"] is False
    # every section gets a permutation p with BH correction (a real test, not an eyeballed band)
    for v in t.values():
        assert 0 <= v["p"] <= 1 and "p_fdr" in v


def test_power_and_sensitivities_reported(res):
    """The referee-driven additions: sections with <3 windows are flagged underpowered, the
    window-size and feature-mode sensitivities exist, and the permutation null is calibrated
    (pseudo-sections from the body must NOT pile up at small p)."""
    toks = res["section_tokens"]
    assert toks["prologue"] < 500 and toks["ch21"] < 1000  # below published attribution floors
    w2 = res["section_tests_window_sensitivity"]
    form = res["section_tests_form_features"]
    assert w2 and form and set(w2) == {"prologue", "farewell", "ch21"}
    calib = res["null_calibration"]
    assert calib["share_below_05"] <= 0.15, "null anti-conservative: too many small p-values"


def test_register_verification_structure(res):
    """Register-matched verification: control-gospel register gaps exist, the imposter score is
    a fraction, and both permutation p-values are in the valid add-one range."""
    reg = res["register_verification"]
    gaps = reg["register_gaps"]
    assert {"Jn(farewell|body)", "Mt(disc|narr)", "Lk(disc|narr)"} == set(gaps)
    assert all(0 < v < 2 for v in gaps.values())
    assert reg["n_discourse_windows"]["Mt"] > 5 and reg["n_discourse_windows"]["Lk"] > 5
    assert 0 <= reg["imposter_score"] <= 1
    assert 0 < reg["p_imposter"] <= 1 and 0 < reg["p_register_gap"] <= 1
