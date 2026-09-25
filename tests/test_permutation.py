"""Known-answer tests for the one-sided coverage permutation test (validate/interpolations).

The hard gate — the Pericope Adulterae must register as a coverage trough — rests entirely on
permutation_lower, which had no direct tests. Synthetic verses with a planted trough pin the
direction flag, the smallness of p under total separation, the block null's range/determinism
(the conservative null for contiguous targets), and the k == n edge case.
"""
from __future__ import annotations

import math

import pandas as pd
import pytest

from john_tc.config import load_config
from john_tc.validate.interpolations import permutation_lower

N_VERSES = 40
# a contiguous 12-verse block, the Pericope Adulterae's shape
TARGET = [f"B04K4V{i}" for i in range(14, 26)]
N_PERM = 1000


def _df(target_value: float, rest_value: float, noise: float = 0.0) -> pd.DataFrame:
    """40 verses of chapter 4; the target block sits at target_value, the rest at rest_value."""
    import numpy as np

    rng = np.random.default_rng(load_config()["seed"])
    vals = []
    for v in range(1, N_VERSES + 1):
        base = target_value if f"B04K4V{v}" in TARGET else rest_value
        vals.append(base + (rng.normal(0, noise) if noise else 0.0))
    return pd.DataFrame({
        "chapter": [4] * N_VERSES,
        "verse": list(range(1, N_VERSES + 1)),
        "verse_id": [f"B04K4V{v}" for v in range(1, N_VERSES + 1)],
        "extant_base_ms": vals,
    })


def test_planted_trough_is_lower_and_significant():
    """Target verses far LOWER than the rest -> direction_lower True and p at the add-one floor
    (only the exact target set reproduces the observed gap, so no draw can beat it)."""
    r = permutation_lower(TARGET, _df(0.1, 1.0), "extant_base_ms",
                          seed=load_config()["seed"], n_perm=N_PERM)
    assert r["n_target"] == len(TARGET)
    assert r["direction_lower"] is True
    assert r["p_value"] == pytest.approx(1 / (N_PERM + 1))
    assert r["difference"] < 0


def test_reversed_values_flip_direction():
    """Target verses HIGHER than the rest -> direction_lower False; every draw is less extreme,
    so p sits at the ceiling (1.0). Guards against an inverted comparison in the test statistic."""
    r = permutation_lower(TARGET, _df(1.0, 0.1), "extant_base_ms",
                          seed=load_config()["seed"], n_perm=N_PERM)
    assert r["direction_lower"] is False
    assert r["p_value"] == 1.0


@pytest.mark.parametrize("contiguous", [False, True])
def test_null_is_in_range_and_deterministic(contiguous):
    """Weak-signal data (target only slightly below rest, plus noise): neither the iid nor the
    block null has a guaranteed relation to the other here, so pin what MUST hold — p in the
    valid add-one range, and bit-identical p under the same seed (call twice)."""
    kwargs = dict(value_col="extant_base_ms", seed=load_config()["seed"],
                  n_perm=N_PERM, contiguous=contiguous)
    r1 = permutation_lower(TARGET, _df(0.9, 1.0, noise=0.15), **kwargs)
    r2 = permutation_lower(TARGET, _df(0.9, 1.0, noise=0.15), **kwargs)
    for r in (r1, r2):
        assert 1 / (N_PERM + 1) <= r["p_value"] <= 1.0
        assert r["null"] == ("block" if contiguous else "iid")
    assert r1["p_value"] == r2["p_value"]


@pytest.mark.parametrize("contiguous", [False, True])
def test_all_verses_targeted_k_equals_n(contiguous):
    """Edge case k == n: rest is EMPTY, so rest.mean() is nan, the statistic is nan, and no
    permutation can compare against it (nan comparisons are False) -> the function still returns,
    with p at the add-one floor and direction_lower False. PINNED current behavior (numpy emits
    the empty-slice RuntimeWarnings below): any drift away from this is a deliberate change."""
    df = _df(0.1, 1.0)
    all_ids = [f"B04K4V{i}" for i in range(1, N_VERSES + 1)]
    with pytest.warns(RuntimeWarning):                 # mean of empty slice
        r = permutation_lower(all_ids, df, "extant_base_ms", seed=load_config()["seed"],
                              n_perm=200, contiguous=contiguous)
    assert r["n_target"] == N_VERSES
    assert r["direction_lower"] is False
    assert r["p_value"] == pytest.approx(1 / 201)
    assert math.isnan(r["difference"])
    assert math.isnan(r["rest_mean"])
