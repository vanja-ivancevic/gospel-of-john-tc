"""NJ tree + NEXUS exports — the Newick is the deterministic, citable artifact, so it gets tests.

These exports were previously untested; a silently broken tree file would poison every downstream
SplitsTree / parsimony comparison. Guards: byte-identical rebuilds (determinism), a Newick that
parses and carries exactly the coherence bundle's witnesses, NEXUS headers/rows consistent with
that count, and a character matrix whose declared DIMENSIONS match its actual rows.
"""
from __future__ import annotations

import re

import pytest

from john_tc.config import load_config
from john_tc.metrics.genealogy import bundle


def _require_store() -> None:
    if not load_config().path("collation_db").exists():
        pytest.skip("collation store not built")


@pytest.fixture(scope="module")
def n_witnesses() -> int:
    _require_store()
    return len(bundle()["witnesses"])


@pytest.fixture(scope="module")
def newick_files(tmp_path_factory) -> tuple[bytes, bytes]:
    """Two independent export_newick runs — byte equality IS the determinism check."""
    _require_store()
    from john_tc.metrics.phylogeny import export_newick

    d = tmp_path_factory.mktemp("newick")
    a = export_newick(d / "a.nwk")
    b = export_newick(d / "b.nwk")
    return a.read_bytes(), b.read_bytes()


@pytest.fixture(scope="module")
def nexus_paths(tmp_path_factory):
    _require_store()
    from john_tc.metrics.phylogeny import export_character_nexus, export_nexus

    d = tmp_path_factory.mktemp("nexus")
    return export_nexus(d / "dist.nex"), export_character_nexus(d / "chars.nex")


def _matrix_rows(text: str) -> list[str]:
    """Rows between the MATRIX keyword and the terminating '  ;'."""
    body = text.split("MATRIX", 1)[1].split("\n  ;", 1)[0]
    return [ln.strip() for ln in body.strip().splitlines() if ln.strip()]


def test_newick_export_is_deterministic(newick_files):
    """Same store, two exports -> identical bytes. The published tree must be reproducible."""
    a, b = newick_files
    assert a == b


def test_newick_parses_and_tip_count_matches_bundle(newick_files, n_witnesses, tmp_path):
    """The Newick must parse with Bio.Phylo and carry one tip per witness in the bundle — a
    dropped or duplicated witness here would invalidate every tree-based comparison."""
    from Bio import Phylo

    a, _ = newick_files
    p = tmp_path / "a.nwk"
    p.write_bytes(a)
    tree = Phylo.read(str(p), "newick")
    tips = {t.name for t in tree.get_terminals()}
    assert len(tips) == n_witnesses
    assert tips == set(bundle()["witnesses"])


def test_nexus_distance_header_and_rows(nexus_paths, n_witnesses):
    """Distances NEXUS: header declares the right ntax and MATRIX has one row per taxon."""
    dist_nex, _ = nexus_paths
    text = dist_nex.read_text(encoding="utf-8")
    assert f"ntax={n_witnesses};" in text
    rows = _matrix_rows(text)
    assert len(rows) == n_witnesses
    for row in rows:                                   # taxon label + one distance per witness
        assert len(row.split()) == n_witnesses + 1


def test_nexus_character_matrix_dimensions_and_rows(nexus_paths, n_witnesses):
    """Character NEXUS: DIMENSIONS ntax/nchar parse, every row has exactly nchar states, and the
    states are Standard-datatype symbols or the missing marker — what MrBayes/PAUP expect."""
    from john_tc.metrics.phylogeny import _SYMBOLS

    _, chars_nex = nexus_paths
    text = chars_nex.read_text(encoding="utf-8")
    m = re.search(r"DIMENSIONS ntax=(\d+) nchar=(\d+)", text)
    assert m, "DIMENSIONS line missing"
    ntax, nchar = int(m.group(1)), int(m.group(2))
    assert ntax == n_witnesses
    assert nchar > 0
    rows = _matrix_rows(text)
    assert len(rows) == ntax
    lengths = set()
    for row in rows:
        name, seq = row.split()
        lengths.add(len(seq))
        assert set(seq) <= set(_SYMBOLS) | {"?"}
    assert lengths == {nchar}
