"""Checks that stop the build: is the store right, and does it recover what is already known?

Known cases (`run_gate`). The apparatus states which manuscripts leave a verse out, separately from
those whose page is lost. Ranked by that omission share, the Pericope Adulterae (7:53-8:11) and 5:4
must surface from all 879 verses without being pointed at. Attestation (manuscripts with text) is a
second, blunter view, because it also falls where pages are damaged.

Metric gates (`metric_gates`). The known cases would pass even if every base reading were mislabelled,
so these test the counts the published measures are built on, against the XML and against each other.
"""
from __future__ import annotations

from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from john_tc.config import load_config
from john_tc.ingest.transcriptions import passage_elsewhere


def window_scan(stats: np.ndarray, start: int, k: int, largest: bool = True) -> dict:
    """Place one window among all contiguous windows of its length.

    `stats[i]` is the statistic of the window of k verses starting at i. Every window is enumerated,
    so p = rank / windows is exact (the observed window is one of them). It assumes the series
    behaves alike along the text."""
    s = np.asarray(stats, dtype=float) * (1 if largest else -1)
    tol = 1e-9 * max(1.0, float(np.abs(s).max()))
    rank = int((s >= s[start] - tol).sum())
    apart = np.abs(np.arange(len(s)) - start) >= k
    nxt = int(np.flatnonzero(apart)[s[apart].argmax()]) if apart.any() else None
    return {"value": float(stats[start]), "rank": rank, "n_windows": len(s), "p": rank / len(s),
            "next_start": nxt, "next_value": float(stats[nxt]) if nxt is not None else None}


def _window_means(x: pd.Series, k: int) -> np.ndarray:
    return np.convolve(x.to_numpy(dtype=float), np.ones(k) / k, mode="valid")


def verse_presence(db_path: Path | None = None, continuous_only: bool = False) -> pd.DataFrame:
    """Per verse: manuscripts with text, manuscripts that leave it out, and the omission share."""
    lect = "WHERE base_ga NOT LIKE 'L%'" if continuous_only else ""
    con = duckdb.connect(str(db_path or load_config().path("collation_db")), read_only=True)
    df = con.execute(f"""
        WITH t AS (SELECT verse_id, count(DISTINCT base_ga) AS n_text
                   FROM pick JOIN units USING (app_id) {lect} GROUP BY 1),
             o AS (SELECT verse_id, count(*) AS n_omit FROM verse_omission {lect} GROUP BY 1)
        SELECT DISTINCT u.chapter, u.verse, u.verse_id, coalesce(n_text, 0) AS n_text,
               coalesce(n_omit, 0) AS n_omit
        FROM units u LEFT JOIN t USING (verse_id) LEFT JOIN o USING (verse_id)
        ORDER BY 1, 2""").df()
    con.close()
    df["omit_share"] = df.n_omit / (df.n_text + df.n_omit).clip(lower=1)
    df["rank"] = df.omit_share.rank(method="max", ascending=False).astype(int)
    return df


def _passage(df: pd.DataFrame, ids: list[str]) -> dict:
    at = df.index[df.verse_id.isin(ids)]
    k, start = len(at), int(at[0])
    if k != len(ids) or int(at[-1]) != start + k - 1:
        raise ValueError("the passage must be a run of consecutive verses present in the store")
    inside, rest = df.loc[at], df.drop(at)
    text = window_scan(_window_means(df.n_text, k), start, k, largest=False)
    text["next_verse"] = df.verse_id[text["next_start"]]
    return {"worst_rank": int(inside["rank"].max()), "n_verses": len(df), "n_passage": k,
            "omit_min": int(inside.n_omit.min()), "omit_max": int(inside.n_omit.max()),
            "share_min": float(inside.omit_share.min()), "share_max": float(inside.omit_share.max()),
            "next_share": float(rest.omit_share.max()),
            "next_verse": rest.verse_id[rest.omit_share.idxmax()],
            "omission_windows": window_scan(_window_means(df.omit_share, k), start, k),
            "target_mean": float(inside.n_text.mean()), "rest_mean": float(rest.n_text.mean()),
            "attestation_windows": text}


def run_gate(db_path: Path | None = None) -> dict:
    v = load_config()["validation"]
    ids, (five4,) = v["pericope_adulterae"], v["known_interpolations"]
    every, cont = verse_presence(db_path), verse_presence(db_path, continuous_only=True)
    pa = _passage(every, ids)
    pa["passed"] = pa["worst_rank"] == len(ids)
    pa["p_value"] = pa["omission_windows"]["p"]
    pa["continuous"] = _passage(cont, ids)
    row, crow = (d.set_index("verse_id").loc[five4] for d in (every, cont))
    j54 = {"n_omit": int(row.n_omit), "n_text": int(row.n_text), "share": float(row.omit_share),
           "rank": int(row["rank"]), "rank_continuous": int(crow["rank"]), "n_verses": len(every)}
    j54["passed"] = j54["rank"] <= v["known_max_rank"]
    others = cont[~cont.verse_id.isin(ids) & (cont.n_omit > 0)]
    top = (others.sort_values(["omit_share", "verse_id"], ascending=[False, True])
                 .head(v["known_max_rank"] - len(ids))[["verse_id", "n_omit", "n_text", "omit_share"]])
    con = duckdb.connect(str(db_path or load_config().path("collation_db")), read_only=True)
    here = {r[0] for r in con.execute("""SELECT DISTINCT base_ga FROM pick JOIN units USING (app_id)
                                         WHERE list_contains(?, verse_id)""", [ids]).fetchall()}
    con.close()
    by_verse = passage_elsewhere()
    pa["elsewhere_by_verse"] = {v: {g: at for g, at in x.items() if g in here} for v, x in by_verse.items()}
    # Replacement leaves are not counted again beside their manuscript.
    pa["elsewhere"] = {g: at for x in pa["elsewhere_by_verse"].values() for g, at in x.items() if g.isdigit()}
    return {"pericope_adulterae": pa, "john_5_4": j54, "most_omitted": top.to_dict("records"),
            "gate_passed": bool(pa["passed"] and j54["passed"])}


def _fixture_errors(con: duckdb.DuckDBPyConnection) -> list[str]:
    bad = []
    for f in load_config()["validation"]["unit_fixture"]:
        unit = f["unit"]
        reads = dict(con.execute("SELECT base_ga, reading_group FROM scored WHERE app_id=?",
                                 [unit]).fetchall())
        got = pd.Series(reads).value_counts().to_dict()
        if got != f["counts"]:
            bad.append(f"{unit}: counted {f['counts']}, store {dict(sorted(got.items()))}")
        wrong = {w: reads.get(w) for w, r in f.get("reads", {}).items() if reads.get(w) != r}
        if wrong:
            bad.append(f"{unit}: first hands read {wrong}")
        if "between" in f:
            d = con.execute("SELECT between FROM metrics_unit WHERE app_id=?", [unit]).fetchone()
            if d is None or abs(d[0] - f["between"]) > 1e-9:
                bad.append(f"{unit}: disagreement by hand {f['between']}, store {d and d[0]}")
    return bad


def metric_checks(db_path: Path | None = None) -> dict[str, dict]:
    """name -> {passed, detail} for every gate on the counts behind the published measures."""
    v = load_config()["validation"]
    con = duckdb.connect(str(db_path or load_config().path("collation_db")), read_only=True)
    n_main, n_bad = con.execute("""
        SELECT count(*), count(*) FILTER (WHERE n_base <> 1 OR n_off > 0) FROM (
            SELECT app_id, count(*) FILTER (WHERE is_lemma) AS n_base,
                   count(*) FILTER (WHERE is_lemma AND (status <> 'text'
                                    OR reading_group IS DISTINCT FROM 'base')) AS n_off
            FROM units JOIN readings USING (app_id) WHERE app_type='main' GROUP BY 1)""").fetchone()
    n_gap, gap = con.execute("""
        SELECT count(*), median(d) FROM (
            SELECT app_id, avg((s.reading_group <> 'base')::INT) AS d
            FROM scored s JOIN units u USING (app_id) WHERE u.is_gap GROUP BY 1)""").fetchone()
    # A manuscript that rewords a whole phrase is cited on the overlay and not at the single words,
    # so the witnesses of overlays across a unit count toward its coverage.
    low = con.execute("""
        WITH n AS (SELECT app_id, count(*) AS n FROM scored GROUP BY 1),
             t AS (SELECT verse_id, count(DISTINCT base_ga) AS n_text
                   FROM pick JOIN units USING (app_id) GROUP BY 1),
             few AS (SELECT u.* , n.n, t.n_text FROM units u JOIN n USING (app_id)
                     JOIN t USING (verse_id) WHERE n.n < ? * t.n_text),
             cover AS (SELECT f.app_id, p.base_ga FROM few f JOIN pick p USING (app_id)
                       UNION SELECT f.app_id, p.base_ga FROM few f
                       JOIN units o ON o.verse_id=f.verse_id AND o.is_overlay
                            AND o.app_from <= f.app_to AND o.app_to >= f.app_from
                            AND NOT f.is_overlay
                       JOIN pick p ON p.app_id=o.app_id)
        SELECT few.app_id, any_value(few.n) AS n, any_value(few.n_text) AS n_text,
               count(cover.base_ga) AS explained
        FROM few LEFT JOIN cover USING (app_id) GROUP BY 1 ORDER BY 1""",
                      [v["min_unit_coverage"]]).df()
    unexplained = low[low.explained < v["min_unit_coverage"] * low.n_text]
    n_diff = con.execute("""
        SELECT count(*) FROM metrics_unit m FULL JOIN (
            SELECT app_id, count(*) AS n, avg((reading_group <> 'base')::INT) AS d
            FROM scored GROUP BY 1) s USING (app_id)
        WHERE m.n IS DISTINCT FROM s.n OR abs(m.departure - s.d) > 1e-9""").fetchone()[0]
    # The headline measure again, in SQL that shares no code with metrics/diversity.py.
    n_between = con.execute("""
        WITH g AS (SELECT app_id, family, reading_group,
                          count(*) / sum(count(*)) OVER (PARTITION BY app_id, family) AS p
                   FROM votes GROUP BY 1, 2, 3
                   QUALIFY sum(count(*)) OVER (PARTITION BY app_id, family) >= ?),
             f AS (SELECT DISTINCT app_id, family FROM g),
             pair AS (SELECT a.app_id, a.family AS fa, b.family AS fb
                      FROM f a JOIN f b ON a.app_id=b.app_id AND a.family < b.family),
             same AS (SELECT a.app_id, a.family AS fa, b.family AS fb, sum(a.p * b.p) AS s
                      FROM g a JOIN g b ON a.app_id=b.app_id AND a.reading_group=b.reading_group
                                        AND a.family < b.family GROUP BY 1, 2, 3),
             d AS (SELECT app_id, avg(1 - coalesce(s, 0)) AS d
                   FROM pair LEFT JOIN same USING (app_id, fa, fb) GROUP BY 1)
        SELECT count(*) FROM metrics_unit m FULL JOIN d USING (app_id)
        WHERE (d.d IS NULL) <> (m.between IS NULL OR isnan(m.between))
              OR abs(m.between - d.d) > 1e-9""",
                            [load_config()["metrics"]["min_group"]]).fetchone()[0]
    n_verse = con.execute("""
        SELECT count(*) FROM metrics_verse v LEFT JOIN (
            SELECT verse_id, sum(between) FILTER (WHERE NOT isnan(between)) AS s
            FROM metrics_unit WHERE counted GROUP BY 1) u USING (verse_id)
        WHERE abs(v.between - 100 * coalesce(s, 0) / v.words) > 1e-6""").fetchone()[0]
    fixture = _fixture_errors(con)
    con.close()
    return {
        "one_base_reading": {
            "passed": n_main > 0 and n_bad == 0,
            "detail": f"{n_main - n_bad} of {n_main} main units have exactly one base reading"},
        "gaps_agree_with_base": {
            "passed": gap is not None and gap < v["gap_departure_max"],
            "detail": f"median departure {gap:.3f} at {n_gap} places where the base prints nothing "
                      f"(limit {v['gap_departure_max']})" if n_gap else "no gap units"},
        "unit_coverage": {
            "passed": unexplained.empty,
            "detail": f"{len(low)} units have under {v['min_unit_coverage']:.0%} of their verse's "
                      f"witnesses, {len(low) - len(unexplained)} of them because the others are cited "
                      f"on a longer variant"},
        "measures_match_store": {
            "passed": n_diff == 0,
            "detail": f"{n_diff} units whose published count or departure differs from a recount"},
        "disagreement_recomputed": {
            "passed": n_between == 0 and n_verse == 0,
            "detail": f"{n_between} units and {n_verse} verses whose published disagreement differs "
                      "from a second computation"},
        "hand_counted_units": {
            "passed": not fixture,
            "detail": "; ".join(fixture) or f"{len(v['unit_fixture'])} units counted from the XML "
                                            "by a separate script match exactly"},
    }


def metric_gates(db_path: Path | None = None) -> dict[str, bool]:
    return {k: bool(c["passed"]) for k, c in metric_checks(db_path).items()}


def run(db_path: Path | None = None) -> dict:
    known, checks = run_gate(db_path), metric_checks(db_path)
    return {**known, "metric_checks": checks,
            "passed": bool(known["gate_passed"] and all(c["passed"] for c in checks.values()))}


def _ref(verse_id: str) -> str:
    return verse_id.removeprefix("B04K").replace("V", ":")


def elsewhere_line(found: dict[str, str]) -> str:
    """Copies that have the passage, but not after 7:52."""
    if not found:
        return "Every manuscript with the passage has it at this place."
    at: dict[str, list[str]] = {}
    for ga, place in found.items():
        at.setdefault(place, []).append(ga)
    names = lambda x: x[0] if len(x) == 1 else ", ".join(x[:-1]) + " and " + x[-1]    # noqa: E731
    parts = [f"after {place} ({names(sorted(gas, key=int))})"
             for place, gas in sorted(at.items(), key=lambda kv: (-len(kv[1]), kv[0]))]
    return (f"{len(found)} manuscripts with the passage have it at another place: " + "; ".join(parts)
            + ". The apparatus collates them here, so they count as having it.")


def summary_lines(r: dict) -> list[str]:
    pa, j, w = r["pericope_adulterae"], r["john_5_4"], r["pericope_adulterae"]["attestation_windows"]
    checks = r["metric_checks"]
    failed = [k for k, c in checks.items() if not c["passed"]]
    k = pa["n_passage"]
    rank = (f"are the {k} most omitted of {pa['n_verses']}" if pa["passed"] else
            f"reach down to rank {pa['worst_rank']} of {pa['n_verses']} by omission")
    few = ("No other" if w["rank"] == 1 else f"{w['rank'] - 1} other")
    return [
        f"**John 7:53–8:11.** Its {k} verses {rank}: {pa['omit_min']} to {pa['omit_max']} manuscripts "
        f"leave each one out by explicit statement of the apparatus ({pa['share_min']:.0%} to "
        f"{pa['share_max']:.0%}), against {pa['next_share']:.0%} at {_ref(pa['next_verse'])}, the "
        f"highest verse outside the passage. {elsewhere_line(pa['elsewhere'])}",
        f"**Attestation.** {few} {k}-verse stretch of John is found in so few "
        f"manuscripts: {pa['target_mean']:.0f} on average, rank {w['rank']} of {w['n_windows']} "
        f"positions; the lowest separate stretch, from {_ref(w['next_verse'])}, has "
        f"{w['next_value']:.0f}.",
        f"**John 5:4.** {j['n_omit']} manuscripts leave it out ({j['share']:.0%}); rank {j['rank']} of "
        f"{j['n_verses']} verses, {j['rank_continuous']} when lectionaries are set aside.",
        f"**Counts behind the measures.** {len(checks) - len(failed)} of {len(checks)} store checks "
        f"pass" + (f"; failing: {', '.join(failed)}." if failed else
                   f", including {len(load_config()['validation']['unit_fixture'])} units counted "
                   "from the XML by a separate script."),
    ]


def write_report(result: dict | None = None, path: Path | None = None) -> Path:
    r = result or run()
    path = path or load_config().path("reports") / "analysis" / "CHECKS.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    c, w = r["pericope_adulterae"]["continuous"], r["pericope_adulterae"]["continuous"][
        "attestation_windows"]
    L = ["# Checks against known cases and against the XML", "",
         ("**Verdict: all checks pass.** The store and the counts agree with the apparatus wherever they "
          "were tested." if r["passed"] else
          "**Verdict: at least one check fails.** No number built on the store should be used until it "
          "is resolved.") + " The checks do not certify any ranking of verses or chapters.", "",
         "## Known cases", "", *[f"- {x}" for x in summary_lines(r)[:3]],
         f"- Continuous-text manuscripts only (no lectionaries): the lowest-ranked verse of the "
         f"passage is number {c['worst_rank']} by omission; mean attestation {c['target_mean']:.0f} "
         f"against {c['rest_mean']:.0f} elsewhere, rank {w['rank']} of {w['n_windows']} positions.", "",
         "The place of the passage in each codex comes from the IGNTP transcriptions, which keep the "
         "order of the copy. 69 and 124 have 7:53 at both places. Lectionaries follow the calendar and are "
         "not part of that count, nor are replacement leaves.", "",
         "Every position of the window is enumerated, so ranks and p-values are exact.", "",
         "## Other verses some manuscripts leave out", "",
         "Continuous-text manuscripts, first hands. The counts do not tell a deliberate omission from "
         "an accidental skip.", "",
         "| verse | left out by | present in | share |", "|--|--|--|--|",
         *[f"| {_ref(t['verse_id'])} | {t['n_omit']} | {t['n_text']} | {t['omit_share']:.1%} |"
           for t in r["most_omitted"]], "",
         "## Counts behind the measures", "", "| check | result | detail |", "|--|--|--|",
         *[f"| {k.replace('_', ' ')} | {'pass' if x['passed'] else 'FAIL'} | {x['detail']} |"
           for k, x in r["metric_checks"].items()], ""]
    path.write_text("\n".join(L), encoding="utf-8")
    return path


def main() -> None:
    r = run()
    print("\n".join(summary_lines(r)))
    print("PASSED" if r["passed"] else "FAILED", write_report(r))


if __name__ == "__main__":
    main()
