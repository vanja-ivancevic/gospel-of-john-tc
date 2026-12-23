"""How much do the manuscripts of John disagree, and where? One quantity, defined once.

DISAGREEMENT at a unit = the chance that two manuscripts drawn from two different groups read
differently there: the mean over pairs of voting groups (f1, f13, Byzantine, Alexandrian) of
1 - sum_r p_r q_r, with p and q the reading frequencies inside each group. A group with fewer than
`metrics.min_group` copies at the place is left out there. A verse or chapter scores
the sum over its units per 100 words of the base text, so it reads as "expected number of places per
100 words where two manuscripts from different groups differ".

It needs no base text, no winning reading and no tie rule, and unanimous words count through the
denominator. In population genetics the same quantity is nucleotide diversity between populations
(Nei 1987).

Beside it:
  within        the same chance for two manuscripts of ONE group (n/(n-1) corrected)
  all           the same chance for any two manuscripts, every manuscript counted once
  departure     share of manuscripts that differ from the printed base text. A different question:
                it is high wherever the edition prints a minority reading, however much the
                manuscripts agree with each other

Units can overlap (a phrase omitted as a whole lies on top of its words). Sums run over the
non-overlapping set of units that carries the most disagreement, so no word is counted twice.
Whole-verse absences are a separate measure (`omission_table`).
"""
from __future__ import annotations

from itertools import combinations
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from statsmodels.stats.multitest import multipletests

from john_tc.config import load_config


def _con(db_path: Path | None = None, read_only: bool = True) -> duckdb.DuckDBPyConnection:
    return duckdb.connect(str(db_path or load_config().path("collation_db")), read_only=read_only)


def between(P: dict[str, np.ndarray]) -> float:
    """Mean over group pairs of 1 - p·q; P maps group -> frequencies over the same readings."""
    pairs = [1.0 - float(P[a] @ P[b]) for a, b in combinations(sorted(P), 2)]
    return float(np.mean(pairs)) if pairs else np.nan


def unbiased(counts: np.ndarray) -> float:
    """Chance that two DIFFERENT manuscripts of one pool differ; nan below two manuscripts."""
    n = counts.sum()
    return float(n / (n - 1) * (1.0 - ((counts / n) ** 2).sum())) if n > 1 else np.nan


def group_state(counts: dict[str, np.ndarray], readings: list[str], divided_below: float) -> dict:
    """Leading reading of each group, or 'divided' when none has enough support."""
    out = {}
    for g, c in counts.items():
        top = c.max()
        clear = top / c.sum() >= divided_below and (c == top).sum() == 1
        out[g] = readings[int(c.argmax())] if clear else "divided"
    return out


def select_units(rows: list[tuple[str, int, int, float]]) -> set[str]:
    """Weighted interval scheduling: the non-overlapping units with the largest total weight.

    Rows are (app_id, from, to, weight). Ties prefer more units, so invariant words stay in."""
    rows = sorted(rows, key=lambda r: (r[2], r[1], r[0]))
    ends = [r[2] for r in rows]
    best: list[tuple[float, int]] = [(0.0, 0)]
    take: list[tuple[bool, int]] = []
    for i, (_, lo, _, w) in enumerate(rows):
        j = int(np.searchsorted(ends[:i], lo, side="left"))   # units ending before this one starts
        with_i = (round(best[j][0] + w, 12), best[j][1] + 1)
        without = best[i]
        take.append((with_i > without, j))
        best.append(max(with_i, without))
    out, i = set(), len(rows)
    while i > 0:
        used, j = take[i - 1]
        if used:
            out.add(rows[i - 1][0])
            i = j
        else:
            i -= 1
    return out


def unit_table(db_path: Path | None = None, groups: list[str] | None = None) -> pd.DataFrame:
    """One row per scored unit. `groups` restricts the voting groups (leave-one-group-out)."""
    m = load_config()["metrics"]
    groups = groups or m["voting_groups"]
    con = _con(db_path)
    allc = con.execute("""SELECT app_id, reading_group, count(*) AS n FROM scored
                          GROUP BY 1,2 ORDER BY 1,2""").df()
    grp = con.execute("""SELECT app_id, family, reading_group, count(*) AS n FROM votes
                         GROUP BY 1,2,3 ORDER BY 1,2,3""").df()
    units = con.execute("""SELECT app_id, chapter, verse, verse_id, app_from, app_to, is_gap,
                                  is_overlay FROM units WHERE n_scored>0
                           ORDER BY chapter, verse, app_from, app_to""").df()
    con.close()
    grp = grp[grp.family.isin(groups)]
    by_all = {k: g for k, g in allc.groupby("app_id")}
    by_grp = {k: g for k, g in grp.groupby("app_id")}
    rows = []
    for u in units.itertuples(index=False):
        a = by_all[u.app_id]
        readings = a.reading_group.tolist()
        pos = {r: i for i, r in enumerate(readings)}
        n_all = a.n.to_numpy(dtype=float)
        counts: dict[str, np.ndarray] = {}
        if u.app_id in by_grp:
            for f, r, n in by_grp[u.app_id][["family", "reading_group", "n"]].itertuples(index=False):
                counts.setdefault(f, np.zeros(len(readings)))[pos[r]] = n
        counts = {g: c for g, c in counts.items() if c.sum() >= m["min_group"]}   # one copy is no group
        state = group_state(counts, readings, m["divided_below"])
        clear = {v for v in state.values() if v != "divided"}
        w = [unbiased(c) for c in counts.values()]
        w = [x for x in w if not np.isnan(x)]
        n_base = float(n_all[pos["base"]]) if "base" in pos else 0.0
        n_var = n_all.sum() - n_base
        if len(clear) > 1:
            kind = "split"
        elif "divided" in state.values() and n_var > 1:
            kind = "divided"
        elif clear and "base" not in clear:
            kind = "edition"
        elif n_var > 1:
            kind = "minor"
        else:
            kind = "single" if n_var == 1 else "none"
        rows.append(dict(
            app_id=u.app_id, chapter=u.chapter, verse=u.verse, verse_id=u.verse_id,
            app_from=u.app_from, app_to=u.app_to, is_overlay=u.is_overlay,
            n=int(n_all.sum()), n_variant=int(n_var), n_groups=len(counts),
            between=between({g: c / c.sum() for g, c in counts.items()}),
            within=float(np.mean(w)) if w else np.nan, all=unbiased(n_all),
            departure=n_var / n_all.sum(), kind=kind,
            group_reading=";".join(f"{g}={state[g]}" for g in groups if g in state)))
    df = pd.DataFrame(rows)
    chosen: set[str] = set()
    for _, g in df.groupby("verse_id", sort=False):
        weight = g.between.fillna(0) + 1e-6 * g["all"].fillna(0)
        chosen |= select_units(list(zip(g.app_id, g.app_from, g.app_to, weight)))
    df["counted"] = df.app_id.isin(chosen)
    return df


def base_words(db_path: Path | None = None) -> pd.Series:
    """Words of the base text per verse (even addresses are words, odd ones the gaps between)."""
    con = _con(db_path)
    df = con.execute("""SELECT verse_id, max(app_to)::INT//2 AS words FROM units
                        WHERE app_type='main' GROUP BY 1 ORDER BY 1""").df()
    con.close()
    return df.set_index("verse_id").words


def omission_table(db_path: Path | None = None) -> pd.DataFrame:
    """Verses that some first hands leave out: n_omit, n_text, share, early omitters, by group."""
    groups = load_config()["metrics"]["voting_groups"]
    early = load_config()["dashboard"]["early_witness_max_date"]
    con = _con(db_path)
    per = con.execute("""
        WITH t AS (SELECT DISTINCT verse_id, base_ga, 0 AS om FROM pick JOIN units USING (app_id)
                   UNION ALL SELECT verse_id, base_ga, 1 FROM verse_omission)
        SELECT t.verse_id, t.base_ga, t.om, m.votes, m.family, m.date_mid
        FROM t LEFT JOIN witness_metadata m USING (base_ga) ORDER BY 1,2""").df()
    con.close()
    out = []
    for vid, g in per.groupby("verse_id"):
        n_om = int(g.om.sum())
        row = dict(verse_id=vid, n_text=int(len(g) - n_om), n_omit=n_om, omit_share=n_om / len(g),
                   n_early=int(((g.om == 0) & (g.date_mid <= early)).sum()),
                   n_early_omit=int(((g.om == 1) & (g.date_mid <= early)).sum()))
        v = g[g.votes.fillna(False).astype(bool)]
        for f in groups:
            row[f"omit_{f}"] = int(v[(v.family == f) & (v.om == 1)].shape[0])
            row[f"text_{f}"] = int(v[(v.family == f) & (v.om == 0)].shape[0])
        out.append(row)
    return pd.DataFrame(out)


def _per_100(d: pd.Series, words: pd.Series) -> float:
    return float(100 * d.sum() / words.sum())


def verse_table(units: pd.DataFrame, db_path: Path | None = None) -> pd.DataFrame:
    """One row per verse: disagreement per 100 words, its companions, and the evidence behind it."""
    dash, m = load_config()["dashboard"], load_config()["metrics"]
    c = units[units.counted]
    v = (c.groupby(["chapter", "verse", "verse_id"], as_index=False)
          .agg(sum_between=("between", "sum"), sum_within=("within", "sum"), sum_all=("all", "sum"),
               mean_departure=("departure", "mean"), n_groups=("n_groups", "max")))
    n_split = units[units.kind == "split"].groupby("verse_id").size()
    n_var = units[units.kind != "none"].groupby("verse_id").size()
    v["n_split"] = v.verse_id.map(n_split).fillna(0).astype(int)
    v["n_variable"] = v.verse_id.map(n_var).fillna(0).astype(int)
    v["words"] = v.verse_id.map(base_words(db_path)).astype(int)
    for k in ("between", "within", "all"):
        v[k] = 100 * v[f"sum_{k}"] / v.words
    v = v.merge(omission_table(db_path), on="verse_id", how="left")
    v["thin_early"] = v.n_early <= dash["thin_max_early"]
    v["thin_groups"] = v.n_groups < dash["thin_min_groups"]
    v["thin"] = v.thin_early | v.thin_groups
    v["short"] = v.words < m["min_words_ranked"]
    v["ranked"] = ~v.short & ~v.thin          # a missing group changes what the average is taken over
    return v.sort_values(["chapter", "verse"]).reset_index(drop=True)


def verse_intervals(units: pd.DataFrame, db_path: Path | None = None,
                    B: int | None = None) -> pd.DataFrame:
    """95% interval per verse from resampling manuscripts within each group.

    Answers "would another draw of manuscripts from the same groups give this value?". It says
    nothing about manuscripts of a kind that did not survive."""
    min_group = load_config()["metrics"]["min_group"]
    B = B or load_config()["metrics"]["verse_bootstrap"]
    rng = np.random.default_rng(load_config()["seed"])
    live = units[units.counted & (units.between > 0)][["app_id", "verse_id"]]
    con = _con(db_path)
    con.register("_live", live)
    df = con.execute("""SELECT v.verse_id, v.app_id, v.family, v.base_ga, v.reading_group
                        FROM votes v JOIN _live USING (app_id)
                        QUALIFY count(*) OVER (PARTITION BY v.app_id, v.family) >= ?
                        ORDER BY 1,2,3,4""", [min_group]).df()
    con.close()
    words = base_words(db_path)
    rows = []
    for vid, g in df.groupby("verse_id"):
        members = {f: np.sort(x.unique()) for f, x in g.groupby("family").base_ga}
        W = {f: rng.multinomial(len(ms), np.full(len(ms), 1 / len(ms)), size=B).astype(float)
             for f, ms in members.items()}
        total = np.zeros(B)
        for _, u in g.groupby("app_id"):
            freq: dict[str, dict[str, np.ndarray]] = {}
            for f, x in u.groupby("family"):
                col = np.searchsorted(members[f], x.base_ga.to_numpy())
                w = W[f][:, col]
                n = w.sum(1)
                with np.errstate(divide="ignore", invalid="ignore"):
                    freq[f] = {r: np.where(n > 0, w[:, (x.reading_group == r).to_numpy()].sum(1) / n,
                                           np.nan) for r in x.reading_group.unique()}
            pair = [1 - sum((freq[a][r] * freq[b][r] for r in sorted(freq[a].keys() & freq[b].keys())),
                            np.where(np.isnan(next(iter(freq[a].values()))
                                              + next(iter(freq[b].values()))), np.nan, 0.0))
                    for a, b in combinations(sorted(freq), 2)]
            if pair:
                P = np.vstack(pair)
                ok = ~np.isnan(P)
                total += np.where(ok.any(0), np.nansum(P, 0) / np.maximum(ok.sum(0), 1), 0.0)
        lo, hi = np.percentile(100 * total / words[vid], [2.5, 97.5])
        rows.append(dict(verse_id=vid, lo=float(lo), hi=float(hi)))
    return pd.DataFrame(rows)


def chapter_table(verses: pd.DataFrame, B: int | None = None) -> pd.DataFrame:
    """Per chapter: the three measures, a 95% interval and a 95% rank interval (1 = most disagreement)
    from resampling the chapter's verses, and whether it differs from the gospel-wide value once all
    chapters are compared at once (Benjamini-Hochberg at stats.fdr_alpha)."""
    B = B or load_config()["metrics"]["chapter_bootstrap"]
    rng = np.random.default_rng(load_config()["seed"])
    rows, draws = [], []
    for ch, g in verses.groupby("chapter"):
        d, w = g.sum_between.to_numpy(), g.words.to_numpy(dtype=float)
        i = rng.integers(0, len(g), size=(B, len(g)))
        boot = 100 * d[i].sum(1) / w[i].sum(1)
        draws.append(boot)
        lo, hi = np.percentile(boot, [2.5, 97.5])
        rows.append(dict(
            chapter=int(ch), n_verses=len(g), words=int(w.sum()),
            between=_per_100(g.sum_between, g.words), within=_per_100(g.sum_within, g.words),
            all=_per_100(g.sum_all, g.words), lo=float(lo), hi=float(hi),
            n_split=int(g.n_split.sum()), coverage=float(g.n_text.mean())))
    out = pd.DataFrame(rows)
    ranks = pd.DataFrame(np.vstack(draws)).rank(ascending=False).to_numpy()
    out["rank"] = out.between.rank(ascending=False).astype(int)
    out["rank_lo"], out["rank_hi"] = np.percentile(ranks, [2.5, 97.5], axis=1).round().astype(int)
    g = gospel_rate(verses)
    tail = np.array([min((b <= g).sum(), (b >= g).sum()) for b in draws])
    out["p"] = np.minimum(1.0, 2 * (tail + 1) / (B + 1))
    out["q"] = multipletests(out.p, method="fdr_bh")[1]
    clear = out.q < load_config()["stats"]["fdr_alpha"]
    out["versus_gospel"] = np.where(clear & (out.between > g), "above",
                                    np.where(clear & (out.between < g), "below", "includes"))
    return out


def gospel_rate(verses: pd.DataFrame, key: str = "between") -> float:
    return _per_100(verses[f"sum_{key}"], verses.words)


def chapter_heterogeneity(verses: pd.DataFrame, n_perm: int | None = None) -> float:
    """Permutation p: do chapter labels explain more than a random allocation of verses would?"""
    cfg = load_config()
    n_perm = n_perm or cfg["stats"]["n_permutations"]
    rng = np.random.default_rng(cfg["seed"])
    ch = pd.factorize(verses.chapter)[0]
    d, w = verses.sum_between.to_numpy(), verses.words.to_numpy(dtype=float)
    g = d.sum() / w.sum()

    def stat(d_, w_):
        W = np.bincount(ch, w_)
        return float((W * (np.bincount(ch, d_) / W - g) ** 2).sum())
    obs = stat(d, w)
    hits = 0
    for _ in range(n_perm):
        o = rng.permutation(len(d))
        hits += stat(d[o], w[o]) >= obs
    return (hits + 1) / (n_perm + 1)


def summarize(db_path: Path | None = None) -> dict:
    """Gospel-wide facts, all computed. The single source for the report and the site."""
    con = _con(db_path)
    u, v, c = (con.execute(f"SELECT * FROM {t}").df()
               for t in ("metrics_unit", "metrics_verse", "metrics_chapter"))
    con.close()
    d = u.loc[u.counted, "between"].fillna(0).sort_values(ascending=False)
    half = int((d.cumsum() < d.sum() / 2).sum()) + 1
    c = c.sort_values("chapter")
    by_rank = c.sort_values("rank").chapter.tolist()
    rest = v[(v.chapter == 1) & (v.verse > load_config()["metrics"]["prologue_end"])]
    return {
        "between": gospel_rate(v), "within": gospel_rate(v, "within"), "all": gospel_rate(v, "all"),
        "within_share": float(v.sum_within.sum() / v.sum_between.sum()),
        "n_units": len(u), "n_unanimous": int((u.kind == "none").sum()),
        "kinds": u.kind.value_counts().to_dict(), "half_units": half,
        "half_share": half / int(u.counted.sum()), "mean_departure": float(u.departure.mean()),
        "above": c[c.versus_gospel == "above"].chapter.tolist(),
        "below": c[c.versus_gospel == "below"].chapter.tolist(),
        "highest": by_rank[:2], "lowest": by_rank[-2:], "chapters_compared": len(c),
        "chapter_1": float(c[c.chapter == 1].between.iloc[0]), "chapter_1_after_prologue": gospel_rate(rest),
        "heterogeneity_p": chapter_heterogeneity(v), "n_thin": int(v.thin.sum()),
        "omitted_verses": int((v.n_omit > 0).sum()),
    }


def build(db_path: Path | None = None) -> dict:
    db_path = db_path or load_config().path("collation_db")
    u = unit_table(db_path)
    v = verse_table(u, db_path).merge(verse_intervals(u, db_path), on="verse_id", how="left")
    v[["lo", "hi"]] = v[["lo", "hi"]].fillna(0.0)   # no variation between groups, nothing to redraw
    c = chapter_table(v)
    con = _con(db_path, read_only=False)
    for name, df in [("metrics_unit", u), ("metrics_verse", v), ("metrics_chapter", c)]:
        con.register("_df", df)
        con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM _df")
        con.unregister("_df")
    con.close()
    return summarize(db_path)


def main() -> None:
    for k, v in build().items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
