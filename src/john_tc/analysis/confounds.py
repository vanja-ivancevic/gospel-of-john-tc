"""Does disagreement between manuscripts follow the ordinary drivers of variation, or the section?

Outcome: `between`, the disagreement between groups in places per 100 words, one value per verse.
The same model is fitted to `within`, the disagreement inside groups, to see whether both kinds of
variation answer to the same things. Weighted least squares with weights = words, because the rate of
a long verse is measured on more text.

Controls  continuous-text manuscripts and lectionaries that have the verse, its length, groups present
Focal     synoptic (parallel in another gospel), farewell (13-17), prologue (1:1-18), ch21

Verses of one chapter are not independent, so standard errors are clustered by chapter with a
t(20) reference. Twenty-one clusters are few: the test that counts for a term spread over several
chapters is the restricted wild cluster bootstrap (Cameron, Gelbach & Miller 2008), and its interval
comes from inverting that same test. A term that lives in one chapter has no between-chapter
replication, so neither applies; the prologue and chapter 21 are compared with every other stretch of
John of the same length instead.

The data describe copying. Nothing here bears on who wrote a section or when.
"""
from __future__ import annotations

from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy import stats as sps
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.outliers_influence import variance_inflation_factor

from john_tc.config import load_config
from john_tc.validate.interpolations import window_scan

OUTCOMES = {"between": "between groups", "within": "inside groups"}
CONTROLS = {"n_continuous": "continuous-text manuscripts", "n_lectionaries": "lectionaries",
            "words": "verse length", "n_groups": "groups present"}
SECTIONS = {"farewell": "Farewell discourse (13–17)", "prologue": "Prologue (1:1–18)",
            "ch21": "Chapter 21"}
LABELS = {"synoptic": "Parallel in another gospel", **SECTIONS, **CONTROLS}
PASSION = (18, 19)


def _in_ranges(chapter: int, verse: int, ranges: list) -> bool:
    return any(c == chapter and a <= verse <= b for c, a, b in ranges)


def section(chapter: int, verse: int) -> str:
    if chapter == 1 and verse <= 18:
        return "prologue"
    if 13 <= chapter <= 17:
        return "farewell"
    return "ch21" if chapter == 21 else "body"


def build_verse_table(db_path: Path | None = None) -> pd.DataFrame:
    """One row per verse, in text order: outcomes, controls (z = standardised) and indicators."""
    con = duckdb.connect(str(db_path or load_config().path("collation_db")), read_only=True)
    df = con.execute("""
        WITH l AS (SELECT verse_id, count(DISTINCT base_ga) AS n_lectionaries
                   FROM pick JOIN units USING (app_id) WHERE base_ga LIKE 'L%' GROUP BY 1),
             c AS (SELECT verse_id, sum(between) AS cited_between
                   FROM metrics_unit WHERE NOT is_overlay GROUP BY 1)
        SELECT v.chapter, v.verse, v.verse_id, v.between, v.within, v.sum_between, v.sum_within,
               v.words, v.n_text, v.n_groups, v.n_split, v.n_variable,
               coalesce(n_lectionaries, 0) AS n_lectionaries,
               v.n_text - coalesce(n_lectionaries, 0) AS n_continuous,
               100 * coalesce(cited_between, 0) / v.words AS cited_between
        FROM metrics_verse v LEFT JOIN l USING (verse_id) LEFT JOIN c USING (verse_id)
        ORDER BY v.chapter, v.verse""").df()
    con.close()
    for c in CONTROLS:
        df[f"{c}_z"] = (df[c] - df[c].mean()) / (df[c].std(ddof=0) or 1.0)
    where = list(zip(df.chapter, df.verse))
    for name, ranges in load_config()["synoptic_ranges"].items():
        df[name] = [float(_in_ranges(c, v, ranges)) for c, v in where]
    df["synoptic"] = df.eusebius
    for s in SECTIONS:
        df[s] = [float(section(c, v) == s) for c, v in where]
    df["passion"] = df.chapter.isin(PASSION).astype(float)
    return df


class ClusterFit:
    """Weighted least squares with a cluster-robust covariance and t(G-1) reference."""

    def __init__(self, y, X: pd.DataFrame, w, cluster):
        r = np.sqrt(np.asarray(w, dtype=float))
        self.names = list(X.columns)
        self.y, self.X = np.asarray(y, dtype=float) * r, X.to_numpy(dtype=float) * r[:, None]
        codes = pd.factorize(np.asarray(cluster))[0]
        self.D = np.eye(codes.max() + 1)[codes]             # verse x cluster membership
        self.A = np.linalg.pinv(self.X.T @ self.X) @ self.X.T
        self.b = self.A @ self.y
        self.e = self.y - self.X @ self.b
        n, k, G = len(self.y), np.linalg.matrix_rank(self.X), self.D.shape[1]
        self.df = G - 1
        scores = self.D.T @ (self.A.T * self.e[:, None])    # cluster x coefficient
        self.se = np.sqrt(G / (G - 1) * (n - 1) / (n - k) * (scores ** 2).sum(0))
        self._se_raw = np.sqrt((scores ** 2).sum(0))
        yc = self.y - r * (r @ self.y) / (r @ r)
        self.r2 = float(1 - self.e @ self.e / (yc @ yc))
        self.r2_adj = float(1 - (1 - self.r2) * (n - 1) / (n - k))

    def table(self) -> pd.DataFrame:
        p = 2 * sps.t.sf(np.abs(self.b / self.se), self.df)
        q = sps.t.ppf(0.975, self.df)
        return pd.DataFrame({"coef": self.b, "se": self.se, "p_cluster": p,
                             "lo": self.b - q * self.se, "hi": self.b + q * self.se},
                            index=self.names)

    def wild_bootstrap(self, term: str, signs: np.ndarray, alpha: float = 0.05) -> dict:
        """Restricted wild cluster bootstrap: p for 'no effect' and the interval that inverts it.

        `signs` (draws x clusters of ±1) is one fixed matrix for every candidate value, so p is a
        steady function of the candidate and bisection finds the ends of the interval."""
        j = self.names.index(term)
        a, x = self.A[j], self.X[:, j]
        Xr = np.delete(self.X, j, axis=1)
        Q = np.linalg.pinv(Xr)

        def parts(v):
            """Per cluster h: what flipping its restricted residuals does to b_j and to its scores."""
            E = (v - Xr @ (Q @ v))[:, None] * self.D
            return a @ E, self.D.T @ (a[:, None] * (E - self.X @ (self.A @ E)))
        (by, Cy), (bx, Cx) = parts(self.y), parts(x)

        def p(b0: float) -> float:
            b, C = by - b0 * bx, Cy - b0 * Cx
            t = np.abs(signs @ b) / np.sqrt(((signs @ C.T) ** 2).sum(1))
            obs = abs(self.b[j] - b0) / self._se_raw[j]
            return float((1 + (t >= obs * (1 - 1e-12)).sum()) / (len(signs) + 1))

        def edge(side: int) -> float:
            step = self.se[j]
            inner, outer = self.b[j], self.b[j] + side * 2 * step
            while p(outer) > alpha:
                step *= 2
                if step > 1e4 * self.se[j]:
                    return side * np.inf
                inner, outer = outer, outer + side * step
            for _ in range(40):
                mid = (inner + outer) / 2
                inner, outer = (mid, outer) if p(mid) > alpha else (inner, mid)
            return float((inner + outer) / 2)
        return {"p": p(0.0), "lo": edge(-1), "hi": edge(1)}


def _design(df: pd.DataFrame, terms: list[str]) -> pd.DataFrame:
    X = df[[f"{c}_z" for c in CONTROLS] + terms].rename(columns={f"{c}_z": c for c in CONTROLS})
    X.insert(0, "intercept", 1.0)
    return X


def _signs(n_clusters: int) -> np.ndarray:
    cfg = load_config()
    rng = np.random.default_rng(cfg["seed"])
    return rng.choice([-1.0, 1.0], size=(cfg["stats"]["wcb_bootstrap"], n_clusters))


def chance_share(units: pd.DataFrame, draws: int) -> float:
    """How much of the verse-to-verse variance would appear if places fell on verses at random.

    `units` has verse, span (addresses covered), value and words (of its verse). Values are shuffled
    among units of the same span, so each verse keeps its units and their lengths and only the
    question of which places disagree is left to chance. Mean variance over draws / observed."""
    rng = np.random.default_rng(load_config()["seed"])
    code, W = pd.factorize(units.verse)[0], units.groupby("verse", sort=False).words.first().to_numpy()
    pools = [np.asarray(i) for i in units.reset_index(drop=True).groupby("span").indices.values()]
    d = units.value.to_numpy(dtype=float)
    mean = d.sum() / W.sum()

    def spread(x):
        return float((W * (np.bincount(code, x) / W - mean) ** 2).sum())
    total = 0.0
    for _ in range(draws):
        x = np.empty_like(d)
        for i in pools:
            x[i] = d[rng.permutation(i)]
        total += spread(x)
    return total / draws / spread(d)


def _units(db_path: Path | None, outcome: str) -> pd.DataFrame:
    con = duckdb.connect(str(db_path or load_config().path("collation_db")), read_only=True)
    df = con.execute(f"""SELECT u.verse_id AS verse, app_to - app_from AS span, v.words,
                                coalesce(u.{outcome}, 0) AS value
                         FROM metrics_unit u JOIN metrics_verse v USING (verse_id)
                         WHERE counted ORDER BY u.chapter, u.verse, app_from""").df()
    con.close()
    return df


def placement(df: pd.DataFrame, outcome: str, term: str) -> dict:
    """Exact placement test: the section against every stretch of the same number of verses.

    For each position, the coefficient of an indicator for that stretch with the controls and the
    parallels partialled out. Two-sided p = share of positions at least as far from zero."""
    r = np.sqrt(df.words.to_numpy(dtype=float))
    X = _design(df, ["synoptic"]).to_numpy() * r[:, None]
    at = np.flatnonzero(df[term].to_numpy())
    k, start, n = len(at), int(at[0]), len(df)
    W = np.zeros((n, n - k + 1))
    for i in range(n - k + 1):
        W[i:i + k, i] = r[i:i + k]
    y = df[outcome].to_numpy() * r
    P = np.linalg.pinv(X)
    ry, RW = y - X @ (P @ y), W - X @ (P @ W)
    coef = RW.T @ ry / (RW ** 2).sum(0)
    low, far = window_scan(coef, start, k, largest=False), window_scan(np.abs(coef), start, k)
    inside = df.iloc[at]
    return {"coef": float(coef[start]), "p": far["p"], "rank_low": low["rank"],
            "rank_far": far["rank"], "n_windows": low["n_windows"], "n_verses": k,
            "next_verse": df.verse_id.iloc[low["next_start"]], "next_coef": low["next_value"],
            "rate": float(100 * inside[f"sum_{outcome}"].sum() / inside.words.sum()),
            "n_split": int(inside.n_split.sum()), "n_variable": int(inside.n_variable.sum())}


def shift_test(df: pd.DataFrame, outcome: str) -> dict:
    """Slide the whole pattern of parallels along the gospel, wrapping at the end, and refit each time.

    Every shift keeps how the parallels cluster and leaves controls and sections in place, so this
    checks the parallel estimate without treating chapters as the independent units."""
    r = np.sqrt(df.words.to_numpy(dtype=float))
    X = _design(df, list(SECTIONS)).to_numpy() * r[:, None]
    code, y, P = df.synoptic.to_numpy(dtype=float), df[outcome].to_numpy() * r, np.linalg.pinv(X)
    W = np.column_stack([np.roll(code, i) for i in range(len(df))]) * r[:, None]
    RW = W - X @ (P @ W)
    coef = RW.T @ y / (RW ** 2).sum(0)
    far = window_scan(np.abs(coef), 0, 1)
    return {"coef": float(coef[0]), "rank_far": far["rank"], "n_shifts": len(coef), "p": far["p"]}


def _sensitivity(df: pd.DataFrame, signs: np.ndarray) -> pd.DataFrame:
    """The parallel-passage estimate for disagreement between groups under other defensible choices."""
    focal = ["synoptic", *SECTIONS]
    fixed = pd.get_dummies(df.chapter, prefix="ch").astype(float)
    fe = pd.concat([_design(df, ["synoptic"]).drop(columns="intercept"), fixed], axis=1)
    aside = df.verse_id.isin(sum((load_config()["validation"][k] for k in
                                  ("pericope_adulterae", "known_interpolations")), []))
    d = df.drop(columns="synoptic")
    runs = {
        "main model": ("between", df, _design(df, focal), df.words),
        "within chapters (chapter fixed effects)": ("between", df, fe, df.words),
        "without chapters 18–19": ("between", *_keep(df, ~df.chapter.isin(PASSION), focal)),
        "with a term for the Passion (18–19)": (
            "between", df, _design(df, [*focal, "passion"]), df.words),
        "without 7:53–8:11 and 5:4": ("between", *_keep(df, ~aside, focal)),
        "longer variants (overlays) left out": (
            "cited_between", df, _design(df, focal), df.words),
        "every verse weighted equally": (
            "between", df, _design(df, focal), np.ones(len(df))),
        "parallels coded as whole episodes": (
            "between", df, _design(d.rename(columns={"episodes": "synoptic"}), focal), df.words),
    }
    rows = []
    for name, (y, sub, X, w) in runs.items():
        fit = ClusterFit(sub[y], X, w, sub.chapter)
        code = X["synoptic"]
        rows.append({"model": name, "n": len(sub), "coef": fit.b[fit.names.index("synoptic")],
                     **fit.wild_bootstrap("synoptic", signs[:, :fit.D.shape[1]]),
                     "n_parallel": int(code.sum()),
                     "n_mixed_chapters": int(code.groupby(sub.chapter).nunique().eq(2).sum())})
    return pd.DataFrame(rows).set_index("model")


def _keep(df: pd.DataFrame, mask: pd.Series, focal: list[str]) -> tuple:
    sub = df[mask]
    return sub, _design(sub, focal), sub.words


def bh_family(p: dict) -> dict:
    """Benjamini-Hochberg over every focal test of both outcomes: {key: {p, q, survives}}."""
    alpha = load_config()["stats"]["fdr_alpha"]
    q = multipletests(list(p.values()), method="fdr_bh")[1]
    return {k: {"p": float(v), "q": float(x), "survives": bool(x < alpha)}
            for (k, v), x in zip(p.items(), q)}


def run(db_path: Path | None = None) -> dict:
    """Keys: n, n_clusters, n_parallel, n_short_groups, treated_chapters, outcomes, family,
    sensitivity, shift, vif.

    outcomes[between|within] -> coefficients (coef, se, p_cluster, lo, hi, p_test), placement, r2,
    r2_adj, r2_controls, chance_share, mean. family -> {(outcome, term): {p, q, survives}}."""
    df, cfg = build_verse_table(db_path), load_config()["stats"]
    focal = ["synoptic", *SECTIONS]
    signs = _signs(df.chapter.nunique())
    treated = {t: int(df[df[t] == 1].chapter.nunique()) for t in focal}
    treated["n_groups"] = int(df[df.n_groups < df.n_groups.max()].chapter.nunique())
    local = [t for t, n in treated.items() if n < cfg["min_treated_chapters"]]
    outcomes, tests = {}, {}
    for y in OUTCOMES:
        full = ClusterFit(df[y], _design(df, focal), df.words, df.chapter)
        table = full.table()
        table["p_test"] = np.nan
        table.loc[local, ["se", "p_cluster", "lo", "hi"]] = np.nan
        placed = {}
        for t in focal:
            if t not in local:
                b = full.wild_bootstrap(t, signs)
                table.loc[t, ["lo", "hi", "p_test"]] = b["lo"], b["hi"], b["p"]
            else:
                placed[t] = placement(df, y, t)
                table.loc[t, "p_test"] = placed[t]["p"]
            tests[(y, t)] = float(table.loc[t, "p_test"])
        outcomes[y] = {
            "coefficients": table.drop(index="intercept"), "placement": placed, "r2": full.r2,
            "r2_adj": full.r2_adj,
            "r2_controls": ClusterFit(df[y], _design(df, []), df.words, df.chapter).r2,
            "chance_share": chance_share(_units(db_path, y), cfg["chance_draws"]),
            "mean": float(100 * df[f"sum_{y}"].sum() / df.words.sum())}
    X = _design(df, focal)
    return {"n": len(df), "n_clusters": int(df.chapter.nunique()), "treated_chapters": treated,
            "n_parallel": int(df.synoptic.sum()), "outcomes": outcomes, "family": bh_family(tests),
            "sensitivity": _sensitivity(df, signs), "shift": shift_test(df, "between"),
            "n_short_groups": int((df.n_groups < df.n_groups.max()).sum()),
            "vif": {c: round(float(variance_inflation_factor(X.to_numpy(), i)), 2)
                    for i, c in enumerate(X.columns) if c != "intercept"}}


def _p(p: float) -> str:
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}"


def _cell(p: float) -> str:
    return "n/a" if pd.isna(p) else "<0.001" if p < 0.001 else f"{p:.3f}"


def _places(x: float) -> str:
    return f"{abs(x):.2f} {'more' if x >= 0 else 'fewer'}"


def _ref(verse_id: str) -> str:
    return verse_id.removeprefix("B04K").replace("V", ":")


def chance_sentence(share: float) -> str:
    size = "at least as large" if share >= 1 else f"about {share:.0%} as large"
    slack = load_config()["stats"]["little_change"]
    return (f"If the same places of disagreement fell on verses at random, the variance between verses "
            f"would be {size} (an approximation), so {'little' if share > 1 - slack else 'a sizeable part'} is open to any verse-level model.")


def verdict(d: dict, n_tests: int) -> str:
    """The one sentence that says whether a focal test counts as a finding."""
    alpha = load_config()["stats"]["fdr_alpha"]
    return (f"This {'clears' if d['survives'] else 'does not clear'} the declared threshold "
            f"(q = {d['q']:.3f} over {n_tests} tests, limit {alpha}).")


def placement_sentence(name: str, d: dict, q: float | None = None) -> str:
    k, n, p = d["n_verses"], d["n_windows"], _p(d["p"]) + (f", q = {q:.3f}" if q is not None else "")
    if d["rank_low"] == 1:
        rank = f"No other {k}-verse stretch of John scores as low ({n} positions, {p})"
    elif d["rank_low"] == n:
        rank = f"No other {k}-verse stretch of John scores as high ({n} positions, {p})"
    else:
        rank = (f"{d['rank_far']} of the {n} stretches of {k} verses lie at least as far from their "
                f"expected value ({p})")
    return (f"{name}: {_places(d['coef'])} places per 100 words than coverage, length, lectionary use "
            f"and parallels predict. {rank}.")


def shift_sentence(main: float, other: float, name: str) -> str:
    """How an estimate moves under another choice, worded from its size and sign."""
    share, slack = other / main if main else np.nan, load_config()["stats"]["little_change"]
    if share < 0:
        how = "reverses its sign"
    elif share < 1 - slack:
        how = f"shrinks it to {share:.0%} of its size"
    elif share <= 1 + slack:
        how = "changes it little"
    else:
        how = f"raises it to {share:.0%} of its size"
    return f"{name} {how} ({other:+.2f})"


def shift_line(d: dict) -> str:
    return (f"Sliding the whole pattern of parallels along the gospel gives an estimate at least this "
            f"far from zero at {d['rank_far']} of {d['n_shifts']} positions, the actual one included "
            f"({_p(d['p'])}).")


def same_sentence(fam: dict) -> str:
    """Do the two outcomes agree on which terms count?"""
    sets = [{t for (o, t), d in fam.items() if o == y and d["survives"]} for y in OUTCOMES]
    if sets[0] == sets[1]:
        return ("The same terms clear the threshold for variation between and inside groups."
                if sets[0] else "No term clears the threshold for either kind of variation.")
    names = ", ".join(LABELS[t] for t in sorted(sets[0] ^ sets[1]))
    return f"Variation between and inside groups differ here: only one of them follows {names}."


def summary_lines(r: dict) -> list[str]:
    b, fam, s = r["outcomes"]["between"], r["family"], r["sensitivity"]
    n, w = len(fam), r["outcomes"]["within"]["coefficients"]
    syn, far = b["coefficients"].loc["synoptic"], b["coefficients"].loc["farewell"]
    ep, wi = (s.loc[k] for k in ("parallels coded as whole episodes",
                                 "within chapters (chapter fixed effects)"))
    lines = [
        f"**Parallels in other gospels.** Verses that Eusebius's tables pair with another gospel "
        f"({r['n_parallel']} of {r['n']}) show {_places(syn.coef)} places of disagreement per 100 words "
        f"than comparable verses (95% interval {syn.lo:+.2f} to {syn.hi:+.2f}, {_p(syn.p_test)}; gospel "
        f"mean {b['mean']:.2f}). {verdict(fam[('between', 'synoptic')], n)}",
        "**How firm that estimate is.** "
        + shift_sentence(syn.coef, wi.coef, "Comparing verses only within their chapter")
        + f", 95% interval {wi.lo:+.2f} to {wi.hi:+.2f}; " + shift_sentence(syn.coef, s.loc["without chapters 18–19", "coef"],
                                "leaving out the Passion chapters")
        + "; " + shift_sentence(syn.coef, ep.coef, "coding whole shared episodes instead")
        + f", 95% interval {ep.lo:+.2f} to {ep.hi:+.2f}. " + shift_line(r["shift"])
        + " Shared wording cannot be separated from narrative genre or church reading in these data.",
        "**Prologue (1:1–18).** " + placement_sentence("Disagreement between groups",
                                                       b["placement"]["prologue"])
        + " " + verdict(fam[("between", "prologue")], n),
        f"**Farewell discourse and chapter 21.** Chapters 13–17 show {_places(far.coef)} places per 100 "
        f"words than comparable verses (95% interval {far.lo:+.2f} to {far.hi:+.2f}, {_p(far.p_test)}, "
        f"q = {fam[('between', 'farewell')]['q']:.3f}). "
        + placement_sentence("Chapter 21", b["placement"]["ch21"], fam[("between", "ch21")]["q"]),
        "**Inside the groups.** The same model for two manuscripts of one group gives "
        + ", ".join(f"{name} {w.loc[t, 'coef']:+.2f} (q = {fam[('within', t)]['q']:.3f})"
                    for t, name in (("synoptic", "parallels"), ("farewell", "chapters 13–17"),
                                    ("prologue", "the Prologue"), ("ch21", "chapter 21")))
        + ". " + same_sentence(fam)]
    lines.append(f"**What the model leaves open.** It accounts for {b['r2']:.0%} of the variance "
                 f"between verses. {chance_sentence(b['chance_share'])}")
    return lines


def write_report(result: dict | None = None, path: Path | None = None) -> Path:
    r = result or run()
    path = path or load_config().path("reports") / "analysis" / "CONFOUNDS.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    cfg = load_config()["stats"]
    L = ["# What does disagreement between manuscripts follow?", "",
         *[f"- {x}" for x in summary_lines(r)], "",
         "## Method", "",
         f"One row per verse, all {r['n']} verses. The outcome is the number of places per 100 words "
         "where two manuscripts from different groups are expected to differ; verses are weighted by "
         "their words. A second model takes the same rate for two manuscripts of one group.", "",
         f"Standard errors are clustered by chapter with a t({r['n_clusters'] - 1}) reference. For terms "
         "spread over several chapters the test and interval come from a restricted wild cluster "
         f"bootstrap ({cfg['wcb_bootstrap']} draws; Cameron, Gelbach & Miller 2008). The Prologue and "
         "chapter 21 each sit in one chapter, where cluster methods have nothing to compare, so they "
         "are placed among all stretches of John with the same number of verses. That test is exact "
         "and assumes the text behaves alike along its length. Neighbouring positions overlap: John has "
         "room for "
         + " and ".join(f"{r['n'] // d['n_verses']} separate stretches of {d['n_verses']} verses"
                        for d in r["outcomes"]["between"]["placement"].values())
         + ", so the rank is a sturdier statement than the p-value.", "",
         f"All {len(r['family'])} focal tests form one Benjamini–Hochberg family.", "",
         f"Parallels span {r['treated_chapters']['synoptic']} chapters. The coding follows Eusebius's "
         "canon tables, the parallels that many gospel manuscripts carry in their margins; some pair "
         "verses by theme with little shared wording. An earlier version of this study coded whole shared "
         "episodes; that coding is kept in the last table. A group is missing "
         f"in {r['n_short_groups']} verses, so the groups control mainly marks those verses.", ""]
    for y, label in OUTCOMES.items():
        o = r["outcomes"][y]
        L += [f"## Disagreement {label}", "",
              f"Mean {o['mean']:.2f} places per 100 words. R² = {o['r2']:.3f} (adjusted "
              f"{o['r2_adj']:.3f}; controls alone {o['r2_controls']:.3f}). "
              + chance_sentence(o["chance_share"]), "",
              f"| term | estimate | 95% interval | p (cluster t, {r['n_clusters'] - 1} df) | p (test) | "
              "q |", "|--|--|--|--|--|--|"]
        for t, c in o["coefficients"].iterrows():
            q = r["family"].get((y, t))
            ci = "n/a" if pd.isna(c.lo) else f"{c.lo:+.2f} to {c.hi:+.2f}"
            test, qv = (_cell(c.p_test), _cell(q["q"])) if q else ("control", "control")
            L.append(f"| {LABELS[t]} | {c.coef:+.2f} | {ci} | {_cell(c.p_cluster)} | {test} | {qv} |")
        L += ["", "Controls are per standard deviation. The test is the placement test for the Prologue "
              "and chapter 21 and the wild cluster bootstrap for the other focal terms. Cluster columns "
              f"read n/a where a term varies in fewer than {cfg['min_treated_chapters']} chapters. For the "
              "Prologue and chapter 21 the estimate in the table compares them with verses outside every "
              "named section; the placement test below compares them with all other verses, so its "
              "estimates differ slightly.", ""]
        for t, d in o["placement"].items():
            L.append(f"- {placement_sentence(SECTIONS[t], d)} Raw rate {d['rate']:.2f}; lowest separate "
                     f"stretch from {_ref(d['next_verse'])} ({d['next_coef']:+.2f}).")
        L.append("")
    L += ["## Parallels in other gospels: other defensible choices", "",
          "Outcome: disagreement between groups. Chapters that mix parallel and other verses are the "
          "only ones that inform the within-chapter estimate.", "",
          "| model | verses | parallel | mixed chapters | estimate | 95% interval | p |",
          "|--|--|--|--|--|--|--|"]
    for name, s in r["sensitivity"].iterrows():
        L.append(f"| {name} | {s.n:.0f} | {s.n_parallel:.0f} | {s.n_mixed_chapters:.0f} | "
                 f"{s.coef:+.2f} | {s.lo:+.2f} to {s.hi:+.2f} | {_cell(s.p)} |")
    L += ["", shift_line(r["shift"]) + " Controls and sections stay in place.", "",
          "These checks are descriptive and carry no correction for multiple tests.", "",
          "Variance inflation: " + ", ".join(f"{LABELS[k]} {v}" for k, v in r["vif"].items()) + ".", ""]
    path.write_text("\n".join(L), encoding="utf-8")
    return path


def main() -> None:
    r = run()
    print("\n".join(summary_lines(r)))
    print("Report:", write_report(r))


if __name__ == "__main__":
    main()
