"""Cross-module pick identity: every consumer must read the SAME one-reading-per-(unit, witness).

A review found instability, weighted_instability and genealogy each carrying their own pick SQL
with different tie rules; they now share the canonical pick in metrics._sql.PICK_CTE. These tests
pin that the persisted metric tables, the genealogy reading matrix and the ingest invariants all
agree with that one pick — so no module can silently drift back to a private variant.
"""
from __future__ import annotations

import duckdb
import pandas as pd
import pytest

from john_tc.config import load_config
from john_tc.metrics import _sql


def _q(sql: str) -> pd.DataFrame:
    """Fresh read-only connection per query: metric functions open their own (read-write)
    connections, and DuckDB refuses concurrent connections with mixed configurations."""
    if not load_config().path("collation_db").exists():
        pytest.skip("collation store not built")
    con = duckdb.connect(str(load_config().path("collation_db")), read_only=True)
    try:
        return con.execute(sql).df()
    finally:
        con.close()


def test_metrics_unit_n_extant_matches_canonical_pick():
    """metrics_unit.n_extant must equal the count of rn=1 canonical picks per unit (chapter 1 as a
    deterministic sample): if instability's pick ever drifts from PICK_CTE, this count mismatches."""
    df = _q(
        f"""
        WITH {_sql.PICK_CTE}, picks AS (
          SELECT app_id, count(*) AS n_pick FROM pick WHERE rn=1 GROUP BY 1)
        SELECT count(*) FILTER (WHERE m.n_extant <> p.n_pick) AS n_bad, count(*) AS n
        FROM metrics_unit m JOIN picks p ON p.app_id = m.app_id
        WHERE m.chapter = 1
        """
    )
    assert df.n.iloc[0] > 0, "no chapter-1 units with picks — sample is vacuous"
    assert df.n_bad.iloc[0] == 0, "n_extant disagrees with the canonical pick"


def test_reading_matrix_codes_match_canonical_pick():
    """genealogy.reading_matrix must encode exactly the canonical pick's (unit, witness) readings:
    cell codes are checked against the rn=1 reading_id mapping for chapter 1 (global factorize
    order, sorted rows/cols replicated from the same pick)."""
    from john_tc.metrics.genealogy import reading_matrix

    wits, codes = reading_matrix()
    cfg = load_config()
    df = _q(f"WITH {_sql.PICK_CTE} "
            "SELECT app_id, base_ga, reading_id FROM pick WHERE rn=1")
    counts = df.groupby("base_ga").size()
    keep = counts[counts >= cfg["genealogy"]["min_units"]].index
    df = df[df.base_ga.isin(keep)]
    # replicate reading_matrix's fixed orders: codes by sorted reading_id, rows/cols sorted
    code_of = {rid: i for i, rid in enumerate(sorted(df["reading_id"].unique()))}
    row_of = {aid: i for i, aid in enumerate(sorted(df["app_id"].unique()))}
    assert list(wits) == sorted(keep), "reading_matrix columns must be the sorted kept witnesses"

    ch1 = set(_q("SELECT app_id FROM units WHERE chapter=1")["app_id"])
    sample = df[df.app_id.isin(ch1)].head(500)
    assert len(sample) > 0, "no chapter-1 picks — sample is vacuous"
    for r in sample.itertuples(index=False):
        assert codes[row_of[r.app_id]][wits.index(r.base_ga)] == code_of[r.reading_id]


def test_ingest_invariants():
    """Two store-level invariants everything downstream relies on: reading_id is UNIQUE per app_id
    (the 'label@varSeq' format), and the editorial 'basetext' never reaches attestation."""
    dup = _q("SELECT count(*) AS n FROM (SELECT app_id, reading_id FROM readings "
             "GROUP BY 1, 2 HAVING count(*) > 1)").n.iloc[0]
    assert dup == 0
    base = _q("SELECT count(*) AS n FROM attestation WHERE base_ga = 'basetext'").n.iloc[0]
    assert base == 0


def test_chapter_comparison_shape_ranges_and_unit_means():
    """weighted_instability.chapter_comparison: all 21 chapters present; flat/family/split each in
    [0, 1]; and n_units equals the family-metric row count per chapter — the proof that all three
    series are means over the SAME unit population (not verses, not a different denominator)."""
    from john_tc.metrics.weighted_instability import chapter_comparison

    chap = chapter_comparison()
    assert list(chap.chapter) == list(range(1, 22))
    for col in ("flat_instability", "family_instability", "between_family_split"):
        assert chap[col].between(0, 1).all(), f"{col} out of [0, 1]"

    fam_counts = _q("SELECT chapter, count(*) AS n_stored FROM metrics_unit_family GROUP BY 1")
    merged = chap.merge(fam_counts, on="chapter")
    assert (merged.n_units == merged.n_stored).all()
