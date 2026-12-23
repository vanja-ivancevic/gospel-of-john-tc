"""Where manuscripts were corrected, and which way the corrections went.

A corrector's reading never counts as the manuscript's own. Compared with what the first hand wrote,
it shows the text moving: toward the reading most Byzantine manuscripts have, toward the printed base,
toward both (where those coincide), or toward neither. The apparatus separates corrections the copyist
made (`C*`) from those of other hands. The hands of four early manuscripts have published dates
(data/curated/correctors.csv). The rest can come from the workshop that made the book or from centuries
later.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

import duckdb
import pandas as pd

from john_tc.config import load_config


def correctors() -> dict[tuple[str, str], dict]:
    """(manuscript, hand) -> when, early, late, who; from the IGNTP edition of the majuscules."""
    path = load_config().root / "data" / "curated" / "correctors.csv"
    with open(path, encoding="utf-8", newline="") as fh:
        return {(r["ga"], r["hand"]): r for r in csv.DictReader(fh)}


def hand_of(raw: str, ga: str) -> str:
    """The corrector's part of a siglum, without the number of a second place (-2) and the letters for
    respelled (r) and uncertain (V)."""
    return re.sub(r"^-\d+|[rV]+$", "", raw.removeprefix(ga))


def corrections(db_path: Path | None = None) -> pd.DataFrame:
    """One row per corrected place in a continuous-text manuscript where the text itself changed."""
    con = duckdb.connect(str(db_path or load_config().path("collation_db")), read_only=True)
    df = con.execute("""
        WITH lead AS (SELECT app_id, split_part(x, '=', 1) AS family, split_part(x, '=', 2) AS g
                      FROM (SELECT app_id, unnest(string_split(group_reading, ';')) AS x FROM metrics_unit)
                      WHERE x NOT LIKE '%=divided')
        SELECT DISTINCT a.app_id, a.base_ga, a.witness_raw, a.witness_raw LIKE '%C*%' AS by_copyist,
               p.reading_group AS first_hand,
               r.reading_group AS corrected, byz.g AS byz, alx.g AS alx
        FROM attestation a
        JOIN readings r USING (app_id, reading_id)
        JOIN pick p ON p.app_id=a.app_id AND p.base_ga=a.base_ga
        LEFT JOIN lead byz ON byz.app_id=a.app_id AND byz.family='Byz'
        LEFT JOIN lead alx ON alx.app_id=a.app_id AND alx.family='Alexandrian'
        WHERE a.hand='corrector' AND r.status='text' AND p.status='text'
          AND a.base_ga NOT LIKE 'L%' AND r.reading_group<>p.reading_group
        ORDER BY 1,2,3""").df()
    con.close()
    df["hand"] = [hand_of(w, g) for w, g in zip(df.witness_raw, df.base_ga, strict=True)]
    df = df.drop(columns="witness_raw").drop_duplicates(ignore_index=True)
    to_byz, to_base = df.corrected.eq(df.byz), df.corrected.eq("base")
    df["toward"] = "neither"
    df.loc[to_byz, "toward"] = "byzantine"
    df.loc[to_base, "toward"] = "base"
    df.loc[to_byz & to_base, "toward"] = "both"
    return df


def opportunities(db_path: Path | None = None) -> pd.DataFrame:
    """Per continuous-text manuscript: places where its first hand has the leading Alexandrian (`alx`) or
    the leading Byzantine reading (`byz`) and the two differ. What a corrector could have exchanged."""
    con = duckdb.connect(str(db_path or load_config().path("collation_db")), read_only=True)
    df = con.execute("""
        WITH lead AS (SELECT app_id, split_part(x, '=', 1) AS family, split_part(x, '=', 2) AS g
                      FROM (SELECT app_id, unnest(string_split(group_reading, ';')) AS x FROM metrics_unit)
                      WHERE x NOT LIKE '%=divided')
        SELECT p.base_ga, count(*) FILTER (WHERE p.reading_group=a.g) AS alx,
               count(*) FILTER (WHERE p.reading_group=b.g) AS byz
        FROM pick p JOIN lead a ON a.app_id=p.app_id AND a.family='Alexandrian'
                    JOIN lead b ON b.app_id=p.app_id AND b.family='Byz'
        WHERE a.g<>b.g AND p.status='text' AND p.base_ga NOT LIKE 'L%'
        GROUP BY 1 ORDER BY 1""").df()
    con.close()
    return df.set_index("base_ga")


def _direction(df: pd.DataFrame, min_n: int, chances: pd.DataFrame) -> dict:
    """How often a correction ends on the Byzantine reading.

    Undoing a slip also ends there, simply because most copies share that reading. The telling
    subset is the corrections that exchange the leading Alexandrian reading for the Byzantine one or
    the reverse; it is reported apart, by count and with each manuscript weighted equally."""
    sides = df[df.byz.notna() & df.alx.notna() & df.byz.ne(df.alx)]
    to_byz = sides[sides.first_hand.eq(sides.alx) & sides.corrected.eq(sides.byz)]
    to_alx = sides[sides.first_hand.eq(sides.byz) & sides.corrected.eq(sides.alx)]
    exchanged = pd.concat([to_byz, to_alx])
    per = exchanged.corrected.eq(exchanged.byz).groupby(exchanged.base_ga).agg(["mean", "size"])
    per = per[per["size"] >= min_n]
    n = len(exchanged)
    # A copy full of Alexandrian readings offers more of them to change, so the counts alone mislead.
    alx, byz = to_byz.base_ga.value_counts(), to_alx.base_ga.value_counts()
    here = chances.reindex(sorted(df.base_ga.unique())).fillna(0)
    share = lambda a, b: float(a / b) if b else None                                 # noqa: E731
    each = {ga: dict(to_byzantine=int(alx.get(ga, 0)), to_alexandrian=int(byz.get(ga, 0)),
                     rate_to_byzantine=share(alx.get(ga, 0), here.alx[ga]),
                     rate_to_alexandrian=share(byz.get(ga, 0), here.byz[ga]))
            for ga in exchanged.base_ga.value_counts().sort_index(key=lambda i: i.astype(str)).sort_values(
                ascending=False, kind="stable").index if ga in per.index}
    return {"rate_to_byzantine": share(len(to_byz), here.alx.sum()),
            "rate_to_alexandrian": share(len(to_alx), here.byz.sum()), "each": each,
            "n": len(df), "manuscripts": int(df.base_ga.nunique()),
            "ends_on_byzantine": int(df.corrected.eq(df.byz).sum()),
            "alexandrian_to_byzantine": len(to_byz), "byzantine_to_alexandrian": len(to_alx),
            "share_to_byzantine": len(to_byz) / n if n else None,
            "share_equal_manuscripts": float(per["mean"].mean()) if len(per) else None,
            "manuscripts_weighed": len(per), "dated": _dated(to_byz, to_alx)}


def _dated(to_byz: pd.DataFrame, to_alx: pd.DataFrame) -> dict:
    """The exchanges made by hands with a published date, and the hand among them with the most."""
    known = {k: int(r["late"]) for k, r in correctors().items() if r["late"]}
    pick = lambda d: [k for k in zip(d.base_ga, d.hand, strict=True) if k in known]          # noqa: E731
    byz, alx = pick(to_byz), pick(to_alx)
    if not byz + alx:
        return {"to_byzantine": 0, "to_alexandrian": 0}
    top = max(sorted(set(byz + alx)), key=(byz + alx).count)
    return {"to_byzantine": len(byz), "to_alexandrian": len(alx), "until": max(known[k] for k in byz + alx),
            "most": dict(ga=top[0], hand=top[1], when=correctors()[top]["when"],
                         to_byzantine=byz.count(top), to_alexandrian=alx.count(top))}


def by_hand(df: pd.DataFrame) -> dict[str, list[dict]]:
    """Per manuscript, its correctors: places changed, and exchanges between the two leading readings."""
    known, out = correctors(), {}
    apart = df.byz.notna() & df.alx.notna() & df.byz.ne(df.alx)
    to_byz = apart & df.first_hand.eq(df.alx) & df.corrected.eq(df.byz)
    to_alx = apart & df.first_hand.eq(df.byz) & df.corrected.eq(df.alx)
    for (ga, hand), d in df.assign(b=to_byz, a=to_alx).groupby(["base_ga", "hand"]):
        k = known.get((ga, hand), {})
        out.setdefault(ga, []).append(dict(hand=hand, own=bool(d.by_copyist.iloc[0]), n=len(d),
                                           byz=int(d.b.sum()), alx=int(d.a.sum()),
                                           **({"when": k["when"], "who": k["who"]} if k else {})))
    return {ga: sorted(v, key=lambda r: (-r["n"], r["hand"])) for ga, v in out.items()}


def summarize(df: pd.DataFrame, db_path: Path | None = None) -> dict:
    min_n, chances = load_config()["metrics"]["min_corrections"], opportunities(db_path)
    hands = by_hand(df)
    df = df.drop_duplicates([c for c in df.columns if c != "hand"])    # two hands, one correction
    return {"min_corrections": min_n, "hands": hands,
            "copyist": _direction(df[df.by_copyist], min_n, chances),
            "other_hands": _direction(df[~df.by_copyist], min_n, chances),
            "most_corrected": {k: int(v) for k, v in df.base_ga.value_counts().head(6).items()}}


if __name__ == "__main__":
    print(summarize(corrections()))
