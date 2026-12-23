"""The disagreement measure: definitions on small cases, then invariants of the built tables."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from john_tc.config import load_config
from john_tc.metrics import diversity as D


def test_between_is_the_chance_that_two_groups_differ():
    a, b = np.array([1.0, 0.0]), np.array([0.0, 1.0])
    assert D.between({"x": a, "y": a}) == 0
    assert D.between({"x": a, "y": b}) == 1
    assert D.between({"x": a, "y": np.array([0.5, 0.5])}) == pytest.approx(0.5)
    assert D.between({"x": a, "y": a, "z": b}) == pytest.approx(2 / 3)
    assert np.isnan(D.between({"x": a}))


def test_unbiased_equals_the_share_of_differing_pairs():
    counts = np.array([3, 2, 1])
    pool = [i for i, n in enumerate(counts) for _ in range(n)]
    pairs = [x != y for i, x in enumerate(pool) for y in pool[i + 1:]]
    assert D.unbiased(counts) == pytest.approx(np.mean(pairs))
    assert np.isnan(D.unbiased(np.array([1])))


def test_a_group_without_a_clear_majority_is_divided():
    s = D.group_state({"x": np.array([6, 4]), "y": np.array([5, 5])}, ["base", "b"], 0.6)
    assert s == {"x": "base", "y": "divided"}


def test_overlapping_places_are_never_counted_twice():
    rows = [("phrase", 2, 10, 0.5), ("w1", 2, 2, 0.1), ("w2", 4, 10, 0.2), ("next", 12, 12, 0.3)]
    assert D.select_units(rows) == {"phrase", "next"}
    rows[0] = ("phrase", 2, 10, 0.25)
    assert D.select_units(rows) == {"w1", "w2", "next"}


@pytest.fixture(scope="module")
def tables(store):
    return {t: store.execute(f"SELECT * FROM metrics_{t}").df() for t in ("unit", "verse", "chapter")}


def test_counted_units_do_not_overlap(tables):
    u = tables["unit"]
    u = u[u.counted].sort_values(["verse_id", "app_from", "app_to"])
    same = u.verse_id.eq(u.verse_id.shift())
    assert not (same & (u.app_from <= u.app_to.shift())).any()


def test_a_chapter_is_the_sum_of_its_verses(tables):
    v, c = tables["verse"], tables["chapter"].set_index("chapter")
    g = v.groupby("chapter")[["sum_between", "words"]].sum()
    pd.testing.assert_series_equal(100 * g.sum_between / g.words, c.between, check_names=False)


def test_ranges_and_words(tables):
    u, v, c = tables["unit"], tables["verse"], tables["chapter"]
    assert u.between.dropna().between(0, 1 + 1e-9).all() and u["all"].dropna().between(0, 1 + 1e-9).all()
    assert len(v) == 879 and v.words.sum() == 15669            # words of the printed base text
    assert (v.lo <= v.hi + 1e-9).all()
    assert not (v.ranked & (v.thin | v.short)).any()
    assert ((c.lo <= c.between) & (c.between <= c.hi)).all()
    assert c["rank"].is_unique and ((c.rank_lo <= c["rank"]) & (c["rank"] <= c.rank_hi)).all()


def test_a_chapter_is_called_different_only_after_correction(tables):
    c, alpha = tables["chapter"], load_config()["stats"]["fdr_alpha"]
    assert (c.q >= c.p - 1e-12).all()
    assert (c.versus_gospel.ne("includes") == (c.q < alpha)).all()


def test_one_copy_is_no_group(tables, store):
    few = {r[0] for r in store.execute("""SELECT app_id FROM votes GROUP BY app_id, family
                                          HAVING count(*) < 2""").fetchall()}
    u = tables["unit"].set_index("app_id")
    assert "B04K5V4/4-4" in few and "Alexandrian" not in u.group_reading["B04K5V4/4-4"]
    assert (u.loc[sorted(few & set(u.index)), "n_groups"] < 4).all()


def test_unanimous_places_score_zero(tables):
    u = tables["unit"]
    assert (u[u.kind == "none"][["between", "within", "departure"]].fillna(0) == 0).all().all()


def test_thin_flag_follows_its_definition(tables):
    v, d = tables["verse"], load_config()["dashboard"]
    want = (v.n_early <= d["thin_max_early"]) | (v.n_groups < d["thin_min_groups"])
    assert v.thin.eq(want).all()


def test_rebuilding_gives_the_same_numbers(tables):
    pd.testing.assert_frame_equal(D.unit_table().reset_index(drop=True), tables["unit"],
                                  check_dtype=False)
