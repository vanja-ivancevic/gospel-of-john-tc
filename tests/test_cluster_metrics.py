"""Known-answer tests for the hand-rolled adjusted Rand index and V-measure (validate/genealogy).

The family-recovery gate leans on these two numbers; a silent regression in the pair-counting or
entropy arithmetic would corrupt every reported ARI/V. Small examples with hand-checkable answers
pin the implementations. Note the cross-partition answer: a naive expectation is ARI == 0, but the
Hubert–Arabie formula gives -1/2 there — observed co-assignment (0 agreeing pairs) sits BELOW its
chance expectation (2/3). ARI == 0 means agreement at exactly the chance level.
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
    """Relabelling clusters must not move ARI (it counts pairs, not label identities) — and a
    fully anticorrelated-looking relabel of an identical partition is still perfect agreement."""
    assert adjusted_rand_index([0, 0, 1, 1], [1, 1, 0, 0]) == 1.0


def test_ari_anticorrelated_is_negative():
    """A pairing where NO pair is co-assigned in both partitions must score below chance (ARI<0):
    this is the 'worse than random' regime the gate should never enter."""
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
