"""Tree, layout and matrix exports: known answers on small trees, structure on the real store."""
from __future__ import annotations

import json
import re

import numpy as np
import pytest

from john_tc.config import load_config
from john_tc.metrics import phylogeny as P
from john_tc.metrics.genealogy import bundle

B = 5


@pytest.fixture(scope="module")
def store():
    if not load_config().path("collation_db").exists():
        pytest.skip("collation store not built")
    return bundle()


def _additive(n: int, seed: int):
    """Distances along a random binary tree with positive branches, and the tree's splits."""
    rng = np.random.default_rng(seed)
    parent, length, ids, new = [-1] * (2 * n - 2), np.zeros(2 * n - 2), list(range(n)), n
    while len(ids) > 3:
        for _ in range(2):
            v = ids.pop(int(rng.integers(len(ids))))
            parent[v], length[v] = new, rng.uniform(0.05, 1)
        ids.append(new)
        new += 1
    for v in ids:
        parent[v], length[v] = new, rng.uniform(0.05, 1)
    D = np.zeros((n, n))
    for i in range(n):
        up, d, v = {}, 0.0, i
        while v != -1:
            up[v] = d
            d, v = d + length[v], parent[v]
        for j in range(n):
            d, v = 0.0, j
            while v not in up:
                d, v = d + length[v], parent[v]
            D[i, j] = d + up[v]
    return D, parent, length


@pytest.mark.parametrize("seed", range(4))
def test_nj_recovers_an_additive_tree(seed):
    D, parent, length = _additive(12, seed)
    got, got_length = P.neighbor_joining(D)
    assert set(P.splits(got).values()) == set(P.splits(parent).values())
    assert sum(got_length) == pytest.approx(length.sum())


def test_nj_matches_biopython_on_noisy_distances():
    from Bio.Phylo.TreeConstruction import DistanceMatrix, DistanceTreeConstructor

    D, _, _ = _additive(15, 9)
    noise = np.random.default_rng(1).normal(0, 0.1, D.shape)
    D = np.abs(D + noise + noise.T)
    np.fill_diagonal(D, 0)
    names = [str(i) for i in range(15)]
    other = DistanceTreeConstructor().nj(
        DistanceMatrix(names, [[float(D[i, j]) for j in range(i + 1)] for i in range(15)]))
    full = (1 << 15) - 1
    masks = set()
    for c in other.get_nonterminals():
        m = sum(1 << int(t.name) for t in c.get_terminals())
        m = m ^ full if m & 1 else m
        if 1 < bin(m).count("1") < 14:
            masks.add(m)
    assert masks == set(P.splits(P.neighbor_joining(D)[0]).values())


def test_complete_keeps_measurements_and_fills_the_rest():
    D, _, _ = _additive(20, 3)
    measured = np.ones(D.shape, dtype=bool)
    for i, j in ((0, 1), (4, 9), (0, 7)):
        measured[i, j] = measured[j, i] = False
    raw = np.where(measured, D, 1.0)          # 1.0 is the placeholder of coherence_with_overlap
    out = P.complete(raw, measured)
    assert np.array_equal(out[measured], raw[measured])
    assert np.array_equal(out, out.T)
    assert np.all(np.diag(out) == 0)
    assert D[D > 0].min() <= out[0, 1] <= D.max()


def test_complete_refuses_a_witness_without_measurements():
    D, _, _ = _additive(8, 3)
    measured = np.ones(D.shape, dtype=bool)
    measured[2, :] = measured[:, 2] = False
    with pytest.raises(ValueError):
        P.complete(D, measured)


def test_pair_counts_equal_the_direct_count():
    codes = np.random.default_rng(0).integers(-1, 4, (60, 5))
    w = np.random.default_rng(1).integers(0, 3, 60)
    X, row_unit = P.one_hot(codes)
    agree, shared = P.pair_counts(X, row_unit, (codes >= 0).astype(np.float32), w)
    both = (codes[:, 1] >= 0) & (codes[:, 3] >= 0)
    assert shared[1, 3] == w[both].sum()
    assert agree[1, 3] == w[both & (codes[:, 1] == codes[:, 3])].sum()


def test_layout_is_drawable(store):
    out = P.tree_layout(B=B)
    nodes = out["nodes"]
    assert [n["id"] for n in nodes] == list(range(len(nodes)))
    assert sorted(n["ga"] for n in nodes if "ga" in n) == sorted(store["witnesses"])
    assert sum(n["parent"] is None for n in nodes) == 1
    assert "unrooted" in out["note"].lower()
    for n in nodes:
        assert 0 <= n["x"] <= 1000 and 0 <= n["y"] <= 1000
        assert n.get("support") is None or 0 <= n["support"] <= 100
        assert n["length"] >= 0
        if n["parent"] is not None:            # drawn length is proportional to branch length
            p = nodes[n["parent"]]
            drawn = np.hypot(n["x"] - p["x"], n["y"] - p["y"])
            assert drawn == pytest.approx(n["length"] * 10 * out["scale"], abs=2.0)


def test_exports_are_deterministic(store, tmp_path):
    for f in (P.export_newick, P.export_tree_json):
        P._tree.cache_clear()
        a = f(tmp_path / "a", B=B).read_bytes()
        P._tree.cache_clear()
        assert f(tmp_path / "b", B=B).read_bytes() == a
    assert json.loads(a)["nodes"]


def test_newick_has_the_witnesses_and_support_only(store, tmp_path):
    from Bio import Phylo

    tree = Phylo.read(str(P.export_newick(tmp_path / "a.nwk", B=B)), "newick")
    assert sorted(t.name for t in tree.get_terminals()) == sorted(store["witnesses"])
    inner = tree.get_nonterminals()
    assert all(c.name is None for c in inner)
    assert sum(c.confidence is None for c in inner) == 1       # the arbitrary starting node


def _matrix_rows(text: str) -> list[list[str]]:
    body = text.split("MATRIX", 1)[1].split("\n  ;", 1)[0]
    return [ln.split() for ln in body.strip().splitlines()]


def test_distance_nexus(store, tmp_path):
    n = len(store["witnesses"])
    text = P.export_nexus(tmp_path / "d.nex").read_text(encoding="utf-8")
    rows = _matrix_rows(text)
    assert f"ntax={n};" in text
    assert len(rows) == n and all(len(r) == n + 1 for r in rows)
    assert not any(r[0].isdigit() for r in rows)               # NEXUS taxon names need a letter
    assert max(float(x) for r in rows for x in r[1:]) < 1      # no placeholder left


def test_character_nexus(store, tmp_path):
    text = P.export_character_nexus(tmp_path / "c.nex").read_text(encoding="utf-8")
    ntax, nchar = map(int, re.search(r"DIMENSIONS ntax=(\d+) nchar=(\d+)", text).groups())
    symbols = re.search(r'symbols="(\w+)"', text).group(1)
    rows = _matrix_rows(text)
    assert ntax == len(rows) == len(store["witnesses"])
    assert nchar == int(store["mask"].sum())
    for _name, seq in rows:
        assert len(seq) == nchar and set(seq) <= set(symbols) | {"?"}
