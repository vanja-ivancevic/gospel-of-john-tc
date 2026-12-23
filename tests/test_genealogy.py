"""Agreement between witnesses: known answers, textbook relations, and what enters the clustering."""
from __future__ import annotations

import numpy as np
import pytest

from john_tc.config import load_config
from john_tc.metrics import genealogy as G


@pytest.fixture(scope="module")
def store():
    if not load_config().path("collation_db").exists():
        pytest.skip("collation store not built")
    return G.bundle()


def test_coherence_counts_only_shared_units():
    codes = np.array([[0, 0, 1], [0, 1, -1], [2, 2, 2], [-1, 0, 0]])
    dist, overlap = G.coherence_with_overlap(["a", "b", "c"], codes, min_overlap=3)
    assert overlap[0, 1] == 3 and dist[0, 1] == pytest.approx(1 / 3)
    assert overlap[0, 2] == 2 and dist[0, 2] == 1.0            # too little shared: placeholder


def test_informative_mask_drops_unanimous_and_thin_units():
    codes = np.array([[0] * 10, [0] * 5 + [1] * 5, [0, 1] + [-1] * 8])
    assert G.informative_mask(codes, min_extant=5, max_modal=0.9).tolist() == [False, True, False]


def test_smallest_clade_known_answer():
    D = np.array([[0, 1, 4, 4], [1, 0, 4, 4], [4, 4, 0, 2], [4, 4, 2, 0]], dtype=float)
    Z = G.linkage_tree(D)
    assert G.smallest_clade(list("abcd"), Z, ["a", "b"]) == {"a", "b"}
    assert G.smallest_clade(list("abcd"), Z, ["a", "c"]) == set("abcd")


def test_levenshtein_similarity_known_answers():
    assert G._lev_sim("εν αρχη", "εν αρχη") == 1.0
    assert G._lev_sim("abc", "abd") == pytest.approx(2 / 3)
    assert G._lev_sim("", "abc") == 0.0


def test_clustered_witnesses_have_measured_distances(store):
    need = load_config()["genealogy"]["min_overlap"]
    share = (store["overlap"] >= need).mean(1)
    assert share.min() > 0.5
    assert not set(store["fragments"]) & set(store["witnesses"])


@pytest.mark.parametrize("ga,relative", [("P75", "03"), ("1", "1582"), ("13", "826")])
def test_textbook_nearest_relatives(store, ga, relative):
    assert G.nearest(n=1)[ga][0]["ga"] == relative


def test_nearest_is_ordered_by_what_the_evidence_guarantees():
    """The lower end of the interval ranks, so a scrap that agrees by luck stays below a full copy."""
    from john_tc.metrics.genealogy import nearest
    for ga, rows in nearest().items():
        low = [r["lo"] for r in rows]
        assert low == sorted(low, reverse=True), ga
        assert all(0 <= r["lo"] <= r["agree"] <= r["hi"] <= 1 for r in rows), ga
