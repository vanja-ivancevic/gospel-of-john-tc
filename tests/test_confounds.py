"""Regression of disagreement on ordinary drivers: coding, inference and wording."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from john_tc.analysis import confounds as cf
from john_tc.config import load_config


def test_section_assignment():
    cases = {(1, 1): "prologue", (1, 18): "prologue", (1, 19): "body", (13, 1): "farewell",
             (17, 26): "farewell", (18, 1): "body", (21, 1): "ch21"}
    assert {k: cf.section(*k) for k in cases} == cases


def test_parallels_follow_the_canon_tables():
    ranges = load_config()["synoptic_ranges"]["eusebius"]
    assert cf._in_ranges(6, 10, ranges)          # feeding of the five thousand, Canon I
    assert cf._in_ranges(12, 2, ranges)          # anointing at Bethany, Canons I and IV
    assert not cf._in_ranges(3, 16, ranges)      # Canon X, John alone
    assert not cf._in_ranges(19, 34, ranges)     # the piercing, Canon X
    assert ranges == sorted(ranges) and all(a <= b for _, a, b in ranges)


# ---- inference, on synthetic data -------------------------------------------------------------

def _panel(effect: float, seed: int = 1, G: int = 21, n: int = 20) -> tuple:
    rng = np.random.default_rng(seed)
    g = np.repeat(np.arange(G), n)
    x = (rng.random(G * n) < 0.3).astype(float)
    z = rng.normal(size=G * n)
    w = rng.integers(5, 40, G * n).astype(float)
    y = 2 + effect * x + 0.5 * z + rng.normal(0, 0.7, G)[g] + rng.normal(0, 1, G * n)
    return y, pd.DataFrame({"intercept": 1.0, "z": z, "x": x}), w, g


def _signs(G: int, B: int = 999) -> np.ndarray:
    return np.random.default_rng(7).choice([-1.0, 1.0], size=(B, G))


def test_cluster_fit_matches_statsmodels():
    import statsmodels.api as sm

    y, X, w, g = _panel(0.4)
    ours = cf.ClusterFit(y, X, w, g)
    ref = sm.WLS(y, X, weights=w).fit(cov_type="cluster", cov_kwds={"groups": g}, use_t=True)
    t = ours.table()
    assert t.coef.to_numpy() == pytest.approx(ref.params.to_numpy())
    assert t.se.to_numpy() == pytest.approx(ref.bse.to_numpy())
    assert t.p_cluster.to_numpy() == pytest.approx(ref.pvalues.to_numpy())
    assert (ours.r2, ours.r2_adj) == pytest.approx((ref.rsquared, ref.rsquared_adj))


def test_wild_bootstrap_matches_refitting_every_draw():
    """The closed form against the textbook loop: impose the null, flip clusters, refit."""
    y, X, w, g = _panel(0.3)
    fit, V = cf.ClusterFit(y, X, w, g), _signs(21, 199)
    null = cf.ClusterFit(y, X.drop(columns="x"), w, g)
    fitted, resid = (y - null.e / np.sqrt(w)), null.e / np.sqrt(w)

    def t(yy):
        f = cf.ClusterFit(yy, X, w, g)
        return abs(f.b[2] / f.se[2])
    hits = sum(t(fitted + resid * v[g]) >= t(y) * (1 - 1e-12) for v in V)
    assert fit.wild_bootstrap("x", V)["p"] == pytest.approx((hits + 1) / (len(V) + 1))


@pytest.mark.parametrize("effect", [0.0, 0.15, 0.25, 1.0])
def test_interval_and_test_agree(effect):
    """The interval inverts the test, so it leaves out zero exactly when p is below alpha."""
    y, X, w, g = _panel(effect)
    fit, V = cf.ClusterFit(y, X, w, g), _signs(21)
    r = fit.wild_bootstrap("x", V)
    assert r["lo"] < fit.b[2] < r["hi"]
    assert (r["lo"] <= 0 <= r["hi"]) == (r["p"] > 0.05)
    for end in (r["lo"], r["hi"]):               # moving the outcome to an end puts p at alpha
        p = cf.ClusterFit(y - end * X["x"], X, w, g).wild_bootstrap("x", V)["p"]
        assert p == pytest.approx(0.05, abs=0.01)


def test_wild_bootstrap_keeps_its_size_under_the_null():
    V = _signs(21, 399)
    ps = [cf.ClusterFit(y, X, w, g).wild_bootstrap("x", V)["p"]
          for y, X, w, g in (_panel(0.0, seed=s) for s in range(100, 220))]
    assert np.mean(np.array(ps) <= 0.05) < 0.12


def test_chance_share_separates_noise_from_signal():
    rng = np.random.default_rng(3)
    verse = np.repeat(np.arange(300), 10)
    base = {"verse": verse, "span": 0, "words": 15.0}
    noise = pd.DataFrame({**base, "value": rng.random(3000) < 0.1})
    rate = np.repeat(rng.choice([0.0, 0.6], 300), 10)
    signal = pd.DataFrame({**base, "value": rng.random(3000) < rate})
    assert cf.chance_share(noise, 100) == pytest.approx(1, abs=0.15)
    assert cf.chance_share(signal, 100) < 0.4


def _verses(low: slice | None = None, n: int = 200) -> pd.DataFrame:
    rng = np.random.default_rng(5)
    df = pd.DataFrame({"chapter": 1, "verse": np.arange(1, n + 1), "words": 20.0,
                       "between": rng.normal(5, 1, n), "synoptic": rng.random(n) < 0.3,
                       "n_split": 1, "n_variable": 2, "prologue": 0.0})
    df["synoptic"] = df.synoptic.astype(float)
    df["verse_id"] = [f"B04K1V{v}" for v in df.verse]
    for c in cf.CONTROLS:
        df[f"{c}_z"] = rng.normal(size=n)
    df.loc[40:57, "prologue"] = 1.0
    if low:
        df.loc[low, "between"] -= 4
    df["sum_between"] = df.between * df.words / 100
    return df


def test_placement_finds_a_planted_stretch():
    r = cf.placement(_verses(slice(40, 57)), "between", "prologue")
    assert (r["n_verses"], r["n_windows"], r["rank_low"]) == (18, 183, 1)
    assert r["p"] == pytest.approx(1 / 183) and r["coef"] == pytest.approx(-4, abs=1)
    elsewhere = cf.placement(_verses(slice(120, 137)), "between", "prologue")
    assert elsewhere["rank_low"] > 1 and elsewhere["next_verse"] == "B04K1V121"


def test_shift_test_finds_planted_parallels_only():
    df = _verses()
    df[list(cf.SECTIONS)] = 0.0
    null = cf.shift_test(df, "between")
    df["between"] += 3 * df.synoptic
    r = cf.shift_test(df, "between")
    assert (r["rank_far"], r["n_shifts"]) == (1, 200) and r["p"] == pytest.approx(1 / 200)
    assert r["coef"] == pytest.approx(null["coef"] + 3) and null["rank_far"] > 1
    X = cf._design(df, ["synoptic", *cf.SECTIONS])
    assert r["coef"] == pytest.approx(cf.ClusterFit(df.between, X, df.words, df.verse // 10)
                                      .b[list(X.columns).index("synoptic")])


# ---- wording follows the numbers ---------------------------------------------------------------

def test_sentences_have_both_branches():
    yes, no = ({"q": q, "survives": s} for q, s in ((0.01, True), (0.4, False)))
    assert "This clears" in cf.verdict(yes, 8) and "does not clear" in cf.verdict(no, 8)
    said = [cf.shift_sentence(1.0, x, "It") for x in (-0.5, 0.4, 0.9, 1.6)]
    assert [w in s for w, s in zip(("reverses", "shrinks it to 40%", "changes it little",
                                    "raises it to 160%"), said)] == [True] * 4
    assert "at least as large" in cf.chance_sentence(1.1)
    assert "sizeable" in cf.chance_sentence(0.3) and "little" in cf.chance_sentence(0.95)
    d = {"n_verses": 18, "n_windows": 100, "coef": -2.0, "p": 0.01, "rank_low": 1, "rank_far": 1}
    assert "as low" in cf.placement_sentence("X", d)
    assert "as high" in cf.placement_sentence("X", {**d, "coef": 2.0, "rank_low": 100})
    assert "40 of the 100" in cf.placement_sentence("X", {**d, "rank_low": 30, "rank_far": 40})


def test_family_correction():
    q = cf.bh_family({("a", "x"): 0.01, ("a", "y"): 0.20, ("b", "x"): 0.04, ("b", "y"): 0.80})
    assert q[("a", "x")]["q"] == pytest.approx(0.04) and q[("a", "x")]["survives"]
    assert q[("b", "x")]["q"] == pytest.approx(0.08) and not q[("b", "x")]["survives"]


# ---- the real store: structure only, never the direction of a finding --------------------------

@pytest.fixture(scope="module")
def res():
    if not load_config().path("collation_db").exists():
        pytest.skip("collation store not built")
    return cf.run()


def test_every_verse_enters_the_model(res):
    df, v = cf.build_verse_table(), load_config()["validation"]
    assert len(df) == res["n"] == 879
    assert set(v["pericope_adulterae"] + v["known_interpolations"]) <= set(df.verse_id)
    assert (df.words > 0).all() and not df[list(cf.CONTROLS)].isna().any().any()
    assert not df.duplicated(["chapter", "verse"]).any()


def test_result_structure(res):
    focal = {"synoptic", "farewell", "prologue", "ch21"}
    assert set(res["family"]) == {(y, t) for y in cf.OUTCOMES for t in focal}
    for o in res["outcomes"].values():
        c = o["coefficients"]
        assert c.loc[["prologue", "ch21"], ["p_cluster", "lo", "hi"]].isna().all().all()
        assert c.loc[["synoptic", "farewell"], ["p_cluster", "lo", "hi", "p_test"]].notna().all().all()
        assert {t: p["n_verses"] for t, p in o["placement"].items()} == {"prologue": 18, "ch21": 25}
        assert 0 <= o["r2_controls"] <= o["r2"] <= 1 and o["chance_share"] > 0
    for (y, t), d in res["family"].items():
        assert d["q"] >= d["p"] and d["survives"] == (d["q"] < load_config()["stats"]["fdr_alpha"])


def test_sensitivity_rows(res):
    s = res["sensitivity"]
    assert s.loc["main model", "coef"] == pytest.approx(
        res["outcomes"]["between"]["coefficients"].loc["synoptic", "coef"])
    assert res["shift"]["coef"] == pytest.approx(s.loc["main model", "coef"])
    assert res["shift"]["n_shifts"] == res["n"]
    assert (s.lo < s.coef).all() and (s.coef < s.hi).all()
    assert s.loc["without 7:53–8:11 and 5:4", "n"] == res["n"] - 13


def test_report_is_written_from_the_result(res, tmp_path):
    text = cf.write_report(res, tmp_path / "c.md").read_text(encoding="utf-8")
    assert all(line in text for line in cf.summary_lines(res))
    assert 2 <= len(cf.summary_lines(res)) <= 6 and "nan" not in text and "—" not in text
