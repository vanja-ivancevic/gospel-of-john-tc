"""Do the chapter and verse maps survive other defensible choices?

Each perturbation rebuilds the disagreement measure and compares the map with the published one by
rank correlation (Spearman), over 21 chapters and over the verses long enough to be ranked:

  one voting group left out      is one group driving the map?
  continuous-text only           do lectionaries matter?
  Byzantine threshold            where the line between Byzantine and mixed is drawn
  overlays left out              the longer variants whose base support is implied
  damaged letters left out       readings the collation marks as probable only (videtur)
  commentaries left out          books where explanation stands between the text
  uncollated majuscules added    transcribed copies that the collation leaves out (validate/uncollated.py)

`all_robust` states that every one of these correlations reaches stats.robust_min_spearman.
The evidence flag is checked separately: how many flagged verses keep the flag when its two cut-offs
move. The store is opened read-only; variants are built in a temporary copy of the tables they need.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import duckdb
import pandas as pd

from john_tc.config import load_config
from john_tc.ingest.transcriptions import books
from john_tc.metrics.diversity import unit_table
from john_tc.metrics.families import assign_families, write_votes
from john_tc.validate import early_copies, uncollated


def _store(db_path: Path | None) -> Path:
    return Path(db_path or load_config().path("collation_db"))


def variant_store(db_path: Path, out: Path, families: pd.DataFrame | None = None,
                  continuous_only: bool = False, certain_only: bool = False,
                  without: list[str] | None = None) -> Path:
    """A store holding only what `unit_table` reads, with other witnesses or other group labels."""
    drop = []
    if continuous_only:
        drop.append("base_ga NOT LIKE 'L%'")
    if certain_only:
        drop.append("""(app_id, base_ga) NOT IN (SELECT (a.app_id, a.base_ga) FROM src.attestation a
            JOIN src.pick p USING (app_id, reading_id, base_ga) WHERE a.hand='firsthand' AND a.videtur)""")
    if without:
        drop.append(f"base_ga NOT IN ({', '.join(repr(g) for g in without)})")
    keep = "WHERE " + " AND ".join(drop) if drop else ""
    con = duckdb.connect(str(out))
    con.execute(f"ATTACH '{db_path}' AS src (READ_ONLY)")
    con.execute(f"CREATE TABLE scored AS SELECT * FROM src.scored {keep}")
    con.execute("""CREATE TABLE units AS SELECT u.* REPLACE (coalesce(n, 0) AS n_scored)
                   FROM src.units u LEFT JOIN (SELECT app_id, count(*) AS n FROM scored GROUP BY 1)
                   USING (app_id)""")
    if families is None:
        con.execute("CREATE TABLE witness_metadata AS SELECT * FROM src.witness_metadata")
    else:
        con.register("_fam", families)
        con.execute("CREATE TABLE witness_metadata AS SELECT * FROM _fam")
    write_votes(con)
    con.close()
    return out


def verse_words(db_path: Path) -> pd.Series:
    con = duckdb.connect(str(db_path), read_only=True)
    df = con.execute("SELECT verse_id, words FROM metrics_verse ORDER BY chapter, verse").df()
    con.close()
    return df.set_index("verse_id").words


def maps(units: pd.DataFrame, words: pd.Series) -> tuple[pd.Series, pd.Series]:
    """(chapter, verse) disagreement per 100 words from a unit table."""
    s = units[units.counted].groupby("verse_id").between.sum().reindex(words.index, fill_value=0.0)
    chapter = words.index.str.extract(r"K(\d+)V")[0].astype(int).to_numpy()
    return 100 * s.groupby(chapter).sum() / words.groupby(chapter).sum(), 100 * s / words


def flag_stability(db_path: Path | None = None) -> pd.DataFrame:
    """Share of the published thin-evidence flags kept as the early date and count cut-offs move."""
    cfg = load_config()
    dash, st = cfg["dashboard"], cfg["stats"]
    con = duckdb.connect(str(_store(db_path)), read_only=True)
    v = con.execute("SELECT verse_id, thin, thin_groups FROM metrics_verse ORDER BY 1").df()
    early = con.execute("""SELECT DISTINCT verse_id, base_ga, date_mid FROM pick
                           JOIN units USING (app_id) JOIN witness_metadata USING (base_ga)
                           WHERE date_mid IS NOT NULL""").df()
    con.close()
    v = v.set_index("verse_id")
    rows = []
    for date in sorted({*st["flag_early_dates"], dash["early_witness_max_date"]}):
        n = early[early.date_mid <= date].groupby("verse_id").size().reindex(v.index, fill_value=0)
        for most in sorted({*st["flag_max_early"], dash["thin_max_early"]}):
            flag = (n <= most) | v.thin_groups
            rows.append({"early_date": date, "max_early": most, "flagged": int(flag.sum()),
                         "kept": float((flag & v.thin).sum() / max(int(v.thin.sum()), 1)),
                         "baseline": date == dash["early_witness_max_date"]
                         and most == dash["thin_max_early"]})
    return pd.DataFrame(rows)


def run(db_path: Path | None = None) -> dict:
    """Keys: uncollated (see uncollated.run and .effect), early_copies (see early_copies.run), maps (perturbation, spearman_chapter, spearman_verse), n_ranked, min_spearman, weakest,
    threshold, all_robust, voting_lectionaries, lectionaries, n_flagged, n_group_flags (flagged because
    a voting group is missing), flags (early_date, max_early, flagged, kept, baseline)."""
    cfg, db = load_config(), _store(db_path)
    groups, words = cfg["metrics"]["voting_groups"], verse_words(db)
    ranked = words.index[words >= cfg["metrics"]["min_words_ranked"]]
    published = unit_table(db)
    chapters, verses = maps(published, words)
    rows = []

    def compare(kind: str, name: str, units: pd.DataFrame) -> None:
        c, v = maps(units, words)
        rows.append({"kind": kind, "perturbation": name,
                     "spearman_chapter": float(chapters.corr(c, method="spearman")),
                     "spearman_verse": float(verses[ranked].corr(v[ranked], method="spearman"))})
    for g in groups:
        compare("group", f"without {g}", unit_table(db, groups=[x for x in groups if x != g]))
    with tempfile.TemporaryDirectory() as tmp:
        compare("lectionaries", "continuous-text manuscripts only", unit_table(
            variant_store(db, Path(tmp) / "continuous.duckdb", continuous_only=True)))
        compare("letters", "readings with damaged letters left out", unit_table(
            variant_store(db, Path(tmp) / "certain.duckdb", certain_only=True)))
        explained = [ga for ga, b in books().items() if b["commentary"]]
        compare("commentaries", "commentary manuscripts left out", unit_table(
            variant_store(db, Path(tmp) / "text.duckdb", without=explained)))
        for t in cfg["stats"]["byz_thresholds"]:
            if t == cfg["families"]["byz_min"]:
                continue
            fam = assign_families(db, byz_min=t)
            n = int((fam.votes.astype(bool) & (fam.family == "Byz")).sum())
            compare("threshold", f"Byzantine from {t:.0%} agreement ({n} manuscripts)",
                    unit_table(variant_store(db, Path(tmp) / f"byz{t}.duckdb", families=fam)))
        added = uncollated.run(db, Path(tmp) / "added.duckdb")
        larger = unit_table(Path(tmp) / "added.duckdb")
        added["effect"] = uncollated.effect(published, larger, words)
        compare("uncollated", f"{len(added['manuscripts'])} majuscules added that the collation leaves out", larger)
        early = early_copies.run(db, Path(tmp) / "early.duckdb", published, words)
    # Fully cited units never overlap one another, so all of them count once overlays are gone.
    compare("overlays", "longer variants (overlays) left out",
            published[~published.is_overlay].assign(counted=True))
    table = pd.DataFrame(rows)
    low = table[["spearman_chapter", "spearman_verse"]].min(axis=1)
    flags = flag_stability(db)
    limit = cfg["stats"]["robust_min_spearman"]
    con = duckdb.connect(str(db), read_only=True)
    n_vote, n_lect = con.execute("""SELECT count(DISTINCT base_ga) FILTER (WHERE votes),
                                           count(DISTINCT base_ga)
                                    FROM witness_metadata JOIN pick USING (base_ga)
                                    WHERE base_ga LIKE 'L%'""").fetchone()
    n_group = con.execute("SELECT count(*) FROM metrics_verse WHERE thin_groups").fetchone()[0]
    con.close()
    return {"uncollated": added, "early_copies": early, "maps": table, "n_ranked": len(ranked), "min_spearman": float(low.min()),
            "weakest": table.perturbation[low.idxmin()], "threshold": limit,
            "voting_lectionaries": int(n_vote), "lectionaries": int(n_lect),
            "all_robust": bool(low.min() >= limit), "flags": flags,
            "n_flagged": int(flags.loc[flags.baseline, "flagged"].iloc[0]),
            "n_group_flags": int(n_group)}


def with_uncollated(r: dict) -> tuple[float, float]:
    """Rank correlation over chapters and over verses once the uncollated majuscules are added."""
    row = r["maps"][r["maps"].kind == "uncollated"].iloc[0]
    return float(row.spearman_chapter), float(row.spearman_verse)


def summary_lines(r: dict) -> list[str]:
    m, f = r["maps"], r["flags"]
    other = f[~f.baseline]
    kept = (f"{other.kept.min():.0%} to {other.kept.max():.0%}" if other.kept.min() < other.kept.max()
            else f"{other.kept.min():.0%}")
    most = other.loc[other.flagged.idxmax()]
    g = m[m.kind == "group"]
    lines = [
        f"**The maps {'hold' if r['all_robust'] else 'do not all hold'} under other choices.** Across "
        f"{len(m)} rebuilt versions the lowest rank correlation with the published chapter or verse map "
        f"is {r['min_spearman']:.2f} ({r['weakest']}); the declared limit is {r['threshold']}.",
        f"**One group left out.** Chapter correlations run from {g.spearman_chapter.min():.2f} to "
        f"{g.spearman_chapter.max():.2f}, verse correlations from {g.spearman_verse.min():.2f} to "
        f"{g.spearman_verse.max():.2f}.",
        uncollated.summary_line(r["uncollated"], min(with_uncollated(r))),
        f"**Evidence flag.** {r['n_flagged']} verses are flagged as thinly attested, "
        f"{r['n_group_flags']} of them because a voting group is missing, which no date or count limit "
        f"changes. Moving the early date between {f.early_date.min()} and {f.early_date.max()} CE and the "
        f"count limit between {f.max_early.min()} and {f.max_early.max()} keeps {kept} of those flags. The number flagged "
        f"runs from {other.flagged.min()} to {most.flagged}, highest with a date of {most.early_date} "
        f"and a limit of {most.max_early}."]
    return lines


def write_report(result: dict | None = None, path: Path | None = None) -> Path:
    r = result or run()
    path = path or load_config().path("reports") / "analysis" / "ROBUSTNESS.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    failing = r["maps"][r["maps"][["spearman_chapter", "spearman_verse"]].min(axis=1) < r["threshold"]]
    L = ["# Do the maps survive other choices?", "", *[f"- {x}" for x in summary_lines(r)], "",
         "## Rebuilt maps", "",
         f"Spearman rank correlation with the published map: 21 chapters, and the {r['n_ranked']} "
         f"verses with at least {load_config()['metrics']['min_words_ranked']} words.", "",
         "| change | chapters | verses |", "|--|--|--|",
         *[f"| {m.perturbation} | {m.spearman_chapter:.3f} | {m.spearman_verse:.3f} |"
           for m in r["maps"].itertuples()], "",
         (f"Every correlation reaches {r['threshold']}." if failing.empty else
          f"Below {r['threshold']}: " + "; ".join(failing.perturbation) + "."), "",
         f"{r['voting_lectionaries']} of the {r['lectionaries']} lectionaries belong to a voting group. "
         "The others cast no vote in this measure.", "",
         "Dropping a group changes the question as well as the data, since the measure averages over "
         "pairs of groups.", "",
         *uncollated.report_lines(r["uncollated"], with_uncollated(r)),
         *early_copies.report_lines(r["early_copies"]),
         "## Evidence flag", "",
         "A verse is flagged when few early manuscripts have it or a voting group is missing. The "
         f"published rule counts manuscripts dated to {load_config()['dashboard']['early_witness_max_date']} "
         f"or earlier and flags at {load_config()['dashboard']['thin_max_early']} or fewer.", "",
         "| early up to (CE) | flag at or below | flagged verses | published flags kept |",
         "|--|--|--|--|",
         *[f"| {f.early_date} | {f.max_early} | {f.flagged} | "
           f"{'published rule' if f.baseline else format(f.kept, '.0%')} |"
           for f in r["flags"].itertuples()], ""]
    path.write_text("\n".join(L), encoding="utf-8")
    return path


def main() -> None:
    r = run()
    print("\n".join(summary_lines(r)))
    print("Report:", write_report(r))


if __name__ == "__main__":
    main()
