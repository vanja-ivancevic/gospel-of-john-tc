"""Robustness of the maps: the machinery is exact, and the verdict follows the numbers."""
from __future__ import annotations

import duckdb
import numpy as np
import pytest

from john_tc.config import load_config
from john_tc.metrics.diversity import unit_table
from john_tc.validate import robustness as rb


@pytest.fixture(scope="module")
def db():
    path = load_config().path("collation_db")
    if not path.exists():
        pytest.skip("collation store not built")
    return path


@pytest.fixture(scope="module")
def r(db):
    return rb.run(db)


def test_unchanged_variant_reproduces_the_published_maps(db, tmp_path):
    """The temporary store and `maps` add nothing of their own."""
    words = rb.verse_words(db)
    con = duckdb.connect(str(db), read_only=True)
    chap = con.execute("SELECT between FROM metrics_chapter ORDER BY chapter").fetchnumpy()["between"]
    verse = con.execute("SELECT verse_id, between FROM metrics_verse").df().set_index("verse_id")
    con.close()
    c, v = rb.maps(unit_table(rb.variant_store(db, tmp_path / "same.duckdb")), words)
    assert c.to_numpy() == pytest.approx(chap)
    assert v.to_numpy() == pytest.approx(verse.between[v.index].to_numpy())


def test_every_perturbation_is_reported(r):
    cfg, m = load_config(), r["maps"]
    others = [t for t in cfg["stats"]["byz_thresholds"] if t != cfg["families"]["byz_min"]]
    assert m.kind.value_counts().to_dict() == {
        "group": len(cfg["metrics"]["voting_groups"]), "threshold": len(others),
        "lectionaries": 1, "overlays": 1, "letters": 1, "commentaries": 1, "uncollated": 1}
    rho = m[["spearman_chapter", "spearman_verse"]].to_numpy()
    assert np.isfinite(rho).all() and (np.abs(rho) <= 1 + 1e-9).all()


def test_verdict_is_the_declared_rule(r):
    low = r["maps"][["spearman_chapter", "spearman_verse"]].to_numpy().min()
    assert r["min_spearman"] == pytest.approx(low)
    assert r["all_robust"] is bool(low >= load_config()["stats"]["robust_min_spearman"])


def test_flags_at_the_published_rule(r, db):
    con = duckdb.connect(str(db), read_only=True)
    thin = con.execute("SELECT count(*) FROM metrics_verse WHERE thin").fetchone()[0]
    con.close()
    f = r["flags"]
    base = f[f.baseline]
    assert len(base) == 1 and base.flagged.iloc[0] == thin == r["n_flagged"]
    assert 0 <= r["n_group_flags"] <= r["n_flagged"]
    assert base.kept.iloc[0] == 1.0 and f.kept.between(0, 1).all()
    for _, g in f.groupby("early_date"):         # a laxer count limit never flags fewer verses
        assert g.sort_values("max_early").flagged.is_monotonic_increasing


def test_added_manuscripts_stay_out_of_everything_published(r, db):
    con = duckdb.connect(str(db), read_only=True)
    cited = {x[0] for x in con.execute("SELECT DISTINCT parent_ga FROM attestation").fetchall()}
    con.close()
    u = r["uncollated"]
    assert not cited & set(u["manuscripts"].ga)
    assert list(u["manuscripts"].ga) == load_config()["uncollated"]["manuscripts"]
    assert u["trusted"] is (max(u["error_varies"], u["error_fragments"]) <= load_config()["uncollated"]["max_error"])
    assert all(x["n_varies"] > 1000 for x in u["errors"])          # each control tests the program at many places
    assert not cited & set(r["early_copies"]["copies"].ga)
    row = r["maps"][r["maps"].kind == "uncollated"].iloc[0]
    assert rb.with_uncollated(r) == (row.spearman_chapter, row.spearman_verse)


def test_report_follows_the_verdict(r, tmp_path):
    assert 2 <= len(rb.summary_lines(r)) <= 6
    good = rb.write_report({**r, "all_robust": True}, tmp_path / "a.md").read_text(encoding="utf-8")
    bad = rb.write_report({**r, "all_robust": False, "threshold": 1.01},
                          tmp_path / "b.md").read_text(encoding="utf-8")
    assert "The maps hold" in good and "do not all hold" in bad and "Below 1.01" in bad
    assert "—" not in good
