"""Family-recovery validation: our collation must reproduce known manuscript families.

This proves the collation carries correct genealogical signal (pre-genealogical coherence),
independent of Münster's CBGM — which has not published genealogical data for John.
"""
from __future__ import annotations

import pytest

from john_tc.config import load_config
from john_tc.metrics.genealogy import build, coherence_distance, informative_mask, reading_matrix


@pytest.fixture(scope="module")
def result():
    if not load_config().path("collation_db").exists():
        pytest.skip("collation store not built")
    return build()


def test_families_recovered(result):
    v = result["validation"]
    assert v["f13"]["monophyletic"], "Family 13 should form a clean monophyletic clade"
    assert v["f1"]["recovered"], "Family 1 should form a compact clade (core + associates)"
    assert v["families_disjoint"], "f1 and f13 clades must be disjoint"
    assert v["all_passed"]


def test_core_f1_pair_is_tight():
    """ms 1 and 1582 are the textbook core f1 pair — must be near-identical."""
    if not load_config().path("collation_db").exists():
        pytest.skip("collation store not built")
    wits, codes = reading_matrix()
    dist = coherence_distance(wits, codes[informative_mask(codes)])
    i, j = wits.index("1"), wits.index("1582")
    assert dist[i][j] < 0.10, f"core f1 pair 1-1582 distance too high: {dist[i][j]:.3f}"


def test_levenshtein_similarity_known_answers():
    from john_tc.metrics.genealogy import _lev_sim
    assert _lev_sim("εν αρχη", "εν αρχη") == 1.0
    assert _lev_sim("abc", "abd") == pytest.approx(2 / 3)
    assert _lev_sim("", "abc") == 0.0


def test_weighted_distance_recovers_families():
    """The Levenshtein-weighted agreement variant (Edmondson 2019's collation-independence
    proposal) must preserve the deployed structure: high correlation with the binary distance
    and both tight family cores recovered under it."""
    if not load_config().path("collation_db").exists():
        pytest.skip("collation store not built")
    import numpy as np
    from scipy.cluster.hierarchy import linkage
    from scipy.spatial.distance import squareform

    from john_tc.metrics.family_lists import F1_CORE, OFFICIAL_F13
    from john_tc.metrics.genealogy import (
        bundle, coherence_distance_weighted)
    from john_tc.validate.genealogy import _recovered

    b = bundle()
    wits = b["witnesses"]
    codes_inf = b["codes"][b["mask"]]
    texts_inf = [t for t, keep in zip(b["unit_texts"], b["mask"]) if keep]
    dist_w, _ = coherence_distance_weighted(wits, codes_inf, texts_inf)
    tri = np.triu_indices(len(wits), 1)
    r = np.corrcoef(b["dist"][tri], dist_w[tri])[0, 1]
    assert r > 0.9, "weighted distance drifted from the binary one"
    Z = linkage(squareform(dist_w, checks=False), method="average")
    assert _recovered(wits, Z, [w for w in F1_CORE if w in wits])
    assert _recovered(wits, Z, [w for w in OFFICIAL_F13 if w in wits])


def test_edmondson_anchor_ordering():
    """Directional check against Edmondson's published John 18 pattern: the f1 core pair must
    differ far less than the outsider pair (1<->1582 << 1654<->69)."""
    if not load_config().path("collation_db").exists():
        pytest.skip("collation store not built")
    from john_tc.validate.genealogy import edmondson_anchors
    a = edmondson_anchors()
    assert a["1<->1582"]["ch18_diff"] < a["1654<->69"]["ch18_diff"]
    assert a["1<->1582"]["ch18_diff"] + a["1<->1582"]["rest_diff"] < \
        a["1654<->69"]["ch18_diff"] + a["1654<->69"]["rest_diff"]
