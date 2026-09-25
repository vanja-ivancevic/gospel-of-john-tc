"""Outputs must not depend on unstable sorts or hash-order iteration.

Ties are common at the metric extremes, and several functions iterate Python sets whose order
depends on per-process string hashes; before the canonical-order fixes, published rankings and
p-values could flip between runs. Each test calls its function twice in one process and demands
identical results.
"""
from __future__ import annotations

import pytest

from john_tc.config import load_config


def _require_store() -> None:
    if not load_config().path("collation_db").exists():
        pytest.skip("collation store not built")


def test_summarize_rankings_stable():
    """stability.summarize() twice -> identical most-stable / most-fluid verse lists. Ties at the
    stability extremes are frequent, so an unstable sort (or hash-order set iteration upstream)
    would eventually flip the published rankings."""
    _require_store()
    from john_tc.metrics.stability import summarize

    s1, s2 = summarize(), summarize()
    assert s1["most_stable_verses"] == s2["most_stable_verses"]
    assert s1["most_fluid_verses"] == s2["most_fluid_verses"]
    assert s1["most_stable_chapters"] == s2["most_stable_chapters"]
    assert s1["least_stable_chapters"] == s2["least_stable_chapters"]


def test_five_four_signal_reproducible():
    """dates.five_four_date_signal() twice -> identical p and medians. The test iterates witness
    SETS; if the pooled date array's element order depended on set iteration, the positional
    permutation shuffle — and with it the p-value — would vary between runs."""
    _require_store()
    from john_tc.metrics.dates import five_four_date_signal

    r1, r2 = five_four_date_signal(), five_four_date_signal()
    assert "skipped" not in r1, r1
    assert r1 == r2


def test_unit_instability_reproducible():
    """instability.unit_instability() twice -> df.equals: the pick's total order (hand class, then
    lemma, then reading_id) must make the metric table byte-stable across calls."""
    _require_store()
    from john_tc.metrics.instability import unit_instability

    assert unit_instability().equals(unit_instability())
