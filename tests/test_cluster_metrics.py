"""Known answers for the adjusted Rand index and the V-measure in validate/genealogy.

Zero means chance agreement. The crossed partition scores -1/2 because no pair agrees where chance
would give 2/3 of one.
"""
from __future__ import annotations

import pytest

from john_tc.validate.genealogy import adjusted_rand_index, v_measure


@pytest.mark.parametrize("true,pred,expected", [
    ([0, 0, 1, 1, 2, 2], [0, 0, 1, 1, 2, 2], 1.0),                    # identical partitions
    ([0, 0, 1, 1], [0, 1, 0, 1], -0.5),                # classic 2x2 cross: hand-computed below
    ([0, 0, 1, 1, 2, 2, 3, 3], [0, 1, 0, 1, 2, 3, 2, 3], -1 / 6),     # anticorrelated split-pairing
])
def test_ari_known_answers(true, pred, expected):
    """Cross example by hand: c=0 agreeing pairs, a=b=2, total=C(4,2)=6, exp=4/6, max=2 ->
    (0 - 2/3) / (2 - 2/3) = -1/2. Split-pairing: c=0, a=b=4, total=28, exp=16/28 -> -1/6."""
    assert adjusted_rand_index(true, pred) == pytest.approx(expected, abs=1e-12)


def test_ari_is_label_permutation_invariant():
    """Relabelling clusters must not move ARI, which counts pairs."""
    assert adjusted_rand_index([0, 0, 1, 1], [1, 1, 0, 0]) == 1.0


def test_ari_anticorrelated_is_negative():
    """A pairing where NO pair is co-assigned in both partitions scores below chance."""
    ari = adjusted_rand_index([0, 0, 1, 1, 2, 2, 3, 3], [0, 1, 0, 1, 2, 3, 2, 3])
    assert ari < 0


def test_v_measure_identical_partitions_is_one():
    assert v_measure([0, 0, 1, 1, 2, 2], [0, 0, 1, 1, 2, 2]) == 1.0


@pytest.mark.parametrize("true,pred", [
    ([0, 0, 1, 1], [0, 1, 0, 1]),                      # maximally mixed cross partition
    ([0, 0, 1, 1], [5, 5, 5, 5]),                      # constant single-cluster prediction
])
def test_v_measure_known_zeros(true, pred):
    assert v_measure(true, pred) == 0.0


def test_v_measure_is_symmetric():
    """V-measure is the harmonic mean of homogeneity and completeness -> symmetric in its args."""
    true = [0, 0, 1, 1, 2, 2, 3, 3]
    pred = [0, 1, 0, 1, 2, 3, 2, 3]
    assert v_measure(true, pred) == pytest.approx(v_measure(pred, true), abs=1e-12)
