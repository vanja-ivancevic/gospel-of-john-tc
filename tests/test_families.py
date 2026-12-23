"""Group labels: every label is earned, by a list or by a profile, and only clear members vote."""
from __future__ import annotations

import duckdb
import numpy as np
import pytest

from john_tc.config import load_config
from john_tc.metrics.families import _consensus, byzantine_bundle
from john_tc.metrics.family_lists import (
    ALEXANDRIAN_CORE, CLEARLY_BYZANTINE, F1_APPARATUS_ONLY, F1_NON_VOTING, F1_TEXT, NOT_BYZANTINE,
    OFFICIAL_F1, OFFICIAL_F13, WELSBY_F1_JOHN)


@pytest.fixture(scope="module")
def con():
    path = load_config().path("collation_db")
    if not path.exists():
        pytest.skip("collation store not built")
    with duckdb.connect(str(path), read_only=True) as c:
        yield c


@pytest.fixture(scope="module")
def meta(con):
    return con.execute("SELECT * FROM witness_metadata").df().set_index("base_ga")


def test_lists_are_consistent():
    assert set(F1_TEXT) | set(F1_NON_VOTING) == set(OFFICIAL_F1)
    assert not set(OFFICIAL_F1) & set(OFFICIAL_F13)
    assert not set(ALEXANDRIAN_CORE) & (set(OFFICIAL_F1) | set(OFFICIAL_F13))
    assert not {"205", "131", "872"} & set(OFFICIAL_F1)


def test_consensus_leaves_the_witness_out():
    codes = np.array([[0, 0, 1], [0, 1, 1], [0, -1, -1]])
    assert _consensus(codes, [0, 1, 2], 0.6, 2).tolist() == [0, 1, -1]
    assert _consensus(codes, [0, 1, 2], 0.6, 2, leave_out=0).tolist() == [-1, 1, -1]


def test_bundle_holds_sigla():
    assert {"07", "35", "18"} <= byzantine_bundle()


def test_published_lists_carry_their_source(meta):
    for members, family, source in ((WELSBY_F1_JOHN, "f1", "welsby_2014"),
                                    (F1_APPARATUS_ONLY, "f1", "igntp_iohannes_apparatus"),
                                    (OFFICIAL_F13, "f13", "perrin_2018"),
                                    (ALEXANDRIAN_CORE, "Alexandrian", "manual")):
        assert set(meta.family[members]) == {family}
        assert set(meta.family_source[members]) == {source}


def test_undisputed_manuscripts(meta):
    assert "Byz" not in set(meta.family[NOT_BYZANTINE])
    assert set(meta.family[CLEARLY_BYZANTINE]) == {"Byz"}
    assert meta.family["029"] == "Alexandrian"


def test_profile_labels_meet_their_thresholds(meta):
    f = load_config()["families"]
    computed = meta[meta.family_source == "computed_profile"]
    assert (computed.n_diag >= f["min_diagnostic"]).all()
    assert (computed.byz_agree[computed.family == "Byz"] >= f["byz_min"]).all()
    assert (computed.byz_agree[computed.family != "Byz"] < f["byz_min"]).all()
    early = computed[computed.family == "Alexandrian"]
    assert (early.early_agree >= f["early_min"]).all()


def test_only_clear_members_vote(con, meta):
    groups = set(load_config()["metrics"]["voting_groups"])
    assert set(meta.family[meta.votes]) == groups
    assert not meta.votes[F1_NON_VOTING].any()
    cast = {r[0] for r in con.execute("SELECT DISTINCT base_ga FROM votes").fetchall()}
    assert cast <= set(meta.index[meta.votes])


def test_block_mixture_is_left_out_of_the_votes(con):
    for b in load_config()["families"]["block_mixture"]:
        lo, hi = (100 * c + v for c, v in (b["from"], b["to"]))
        verses = [r[0] for r in con.execute(
            "SELECT DISTINCT 100 * chapter + verse FROM votes WHERE base_ga = ?",
            [b["ga"]]).fetchall()]
        assert verses and not [v for v in verses if lo <= v <= hi]
