"""Family-labelling tests: official lists are honoured and Byzantine is collapsed to a block."""
from __future__ import annotations

import pytest

from john_tc.config import load_config
from john_tc.metrics.families import assign_families, witness_weights


@pytest.fixture(scope="module")
def fam():
    if not load_config().path("collation_db").exists():
        pytest.skip("collation store not built")
    return witness_weights(assign_families())


def test_official_families_labelled(fam):
    lut = dict(zip(fam.base_ga, fam.family))
    src = dict(zip(fam.base_ga, fam.family_source))
    # core f1 members must carry the Welsby provenance; apparatus-only associates their own
    for w in ["1", "1582", "118", "209"]:
        assert lut.get(w) == "f1" and src.get(w) == "welsby_2014"
    for w in ["138", "357", "994", "2575"]:
        assert lut.get(w) == "f1" and src.get(w) == "igntp_iohannes_apparatus"
    for w in ["13", "826", "1689"]:
        assert lut.get(w) == "f13" and src.get(w) == "perrin_2018"
    for w in ["P75", "03"]:
        assert lut.get(w) == "Alexandrian"


def test_byzantine_is_the_block(fam):
    counts = fam.family.value_counts()
    assert counts.idxmax() == "Byz", "Byzantine should be the largest family"
    assert counts["Byz"] > counts.drop("Byz").sum() * 0.5  # it dominates the pool


def test_weights_downweight_byzantine(fam):
    # a Byzantine witness must weigh far less than any single-member family
    byz_w = fam.loc[fam.family == "Byz", "weight"].iloc[0]
    assert byz_w < 0.05  # ~1/124
    # the weight layer must agree with the vote layer: EVERY family carries exactly one
    # collective voice, including the residual 'other' (full-weight members would re-import
    # the intra-family double counting the weighing exists to remove)
    sums = fam.groupby("family")["weight"].sum()
    assert ((sums - 1.0).abs() < 1e-9).all(), sums
