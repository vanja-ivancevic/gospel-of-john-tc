"""Date integration + the John 5:4 early-omission regression test (permanent gate)."""
from __future__ import annotations

import pytest

from john_tc.metrics.dates import ga_to_docid, parse_orig


@pytest.mark.parametrize("ga,doc", [
    ("P66", 10066), ("P75", 10075), ("01", 20001), ("03", 20003),
    ("019", 20019), ("1", 30001), ("13", 30013), ("1582", 31582), ("L1000", 41000),
])
def test_ga_to_docid(ga, doc):
    assert ga_to_docid(ga) == doc


@pytest.mark.parametrize("orig,early,late", [
    ("XII", 1100, 1199),
    ("1363/4", 1363, 1364), ("1301/2", 1301, 1302), ("1099/100", 1099, 1100),
    ("XIII/XIV +XV", 1200, 1399), ("IIII/V", None, None), ("XII/?", None, None),
    ("VI/VII", 500, 699),
    ("III (A)", 200, 299),
    ("948", 948, 948),
    ("948.0", 948, 948),
    ("X/XI", 900, 1099),
    ("X-XII", 900, 1199),      # the Liste's hyphen range form
    ("VI-VII", 500, 699),
    ("VI?", 500, 599),         # trailing uncertainty mark
    ("", None, None),
    ("?", None, None),
])
def test_parse_orig(orig, early, late):
    assert parse_orig(orig) == (early, late)


@pytest.fixture(scope="module")
def signal(store):
    from john_tc.metrics.dates import five_four_date_signal
    return five_four_date_signal()


def test_john_5_4_omitters_are_earlier(signal):
    """A well-known case: the copies without the verse are the older ones."""
    assert "skipped" not in signal, signal
    assert signal["omitters_earlier"] and signal["p_value"] < 0.01
    assert signal["median_omitter_date"] < signal["median_includer_date"] - 200
    # the latest date each copy can have, and a test that does not rest on the median
    assert signal["p_value_latest_date"] < 0.05 and signal["mannwhitney_p"] < 0.05


def test_dates_reach_most_manuscripts_and_never_a_supplement_by_inheritance(store):
    n, dated = store.execute("""SELECT count(*), count(date_mid) FROM witness_metadata
                                WHERE base_ga=parent_ga""").fetchone()
    assert n == 214 and dated / n >= 0.95
    same = store.execute("""SELECT s.base_ga FROM witness_metadata s JOIN witness_metadata p
        ON p.base_ga=s.parent_ga WHERE s.base_ga<>s.parent_ga AND s.date_mid=p.date_mid""").fetchall()
    assert not same


# ---- data/curated/dates.csv

def test_curated_dates_carry_their_source(store):
    from john_tc.metrics.dates import load_curated
    known = {g for g, in store.execute("SELECT base_ga FROM witness_metadata").fetchall()}
    rows = load_curated()
    assert set(rows) <= known
    for ga, r in rows.items():
        assert 100 <= int(r["early"]) <= int(r["late"]) < 1850, ga
        assert r["basis"] in ("palaeography", "colophon", "other") and r["source"], ga
        assert r["url"].startswith("https://"), ga


def test_curated_date_wins_over_the_liste(store):
    from john_tc.metrics.dates import load_curated
    for ga, r in load_curated().items():
        assert store.execute("SELECT date_early, date_late FROM witness_metadata WHERE base_ga=?",
                             [ga]).fetchone() == (int(r["early"]), int(r["late"])), ga


def test_transcriptions_give_page_numbers_and_commentaries():
    from john_tc.ingest.transcriptions import books
    b = books()
    assert b["01"]["pages"][0] == "f. 247r" and b["P66"]["pages"][0] == "p. 1"
    assert b["0141"]["commentary"] and not b["03"]["commentary"]
