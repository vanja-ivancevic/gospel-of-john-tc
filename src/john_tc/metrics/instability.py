"""Witness-normalized transmission-instability metrics (RQ1) and coverage (RQ3).

Every metric is normalized by the witnesses *actually attesting* each unit (extant =
not lacunose), so a single heavily-corrected codex cannot inflate it.

Definitions (per substantive variation unit, app_type='main'):
  extant    = distinct base manuscripts citing a non-lacunose reading
  lemma     = distinct base manuscripts supporting the NA28 base reading
  diverge   = distinct base manuscripts supporting a substantive non-lemma reading
              (reading_type NULL or 'om'/'om_verse'; orthographic 'subreading' excluded)
  instability = |diverge| / |extant|        (proportion of witnesses departing from NA28)

Coverage (per verse): how many base manuscripts attest (are extant for) the verse.
A localized trough = an editorially omitted unit (e.g. the Pericope Adulterae).
"""
from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

from john_tc.config import load_config
from john_tc.metrics import _sql

# One reading per (unit, witness) via the shared canonical pick (_sql.PICK_CTE): firsthand hand
# wins over the codex's own corrector, so a codex cannot count on both sides of a reading.
_UNIT_SQL = f"""
WITH {_sql.PICK_CTE},
one AS (SELECT app_id, base_ga, is_lemma, reading_type FROM pick WHERE rn = 1),
ext AS (SELECT app_id, count(*) AS n_extant FROM one GROUP BY 1),
lem AS (SELECT app_id, count(*) AS n_lemma FROM one
        WHERE {_sql.agrees()} GROUP BY 1),
div AS (SELECT app_id, count(*) AS n_diverge FROM one
        WHERE {_sql.diverges()} GROUP BY 1)
SELECT u.app_id, u.verse_id, u.chapter, u.verse,
       coalesce(ext.n_extant, 0) AS n_extant,
       coalesce(lem.n_lemma, 0)  AS n_lemma,
       coalesce(div.n_diverge, 0) AS n_diverge
FROM units u
LEFT JOIN ext ON ext.app_id = u.app_id
LEFT JOIN lem ON lem.app_id = u.app_id
LEFT JOIN div ON div.app_id = u.app_id
WHERE u.app_type = 'main'
"""


def _con(db_path: Path | None = None) -> duckdb.DuckDBPyConnection:
    cfg = load_config()
    return duckdb.connect(str(db_path or cfg.path("collation_db")))


def unit_instability(db_path: Path | None = None) -> pd.DataFrame:
    con = _con(db_path)
    df = con.execute(_UNIT_SQL).df()
    con.close()
    df["instability"] = df["n_diverge"] / df["n_extant"].where(df["n_extant"] > 0)
    return df


def verse_metrics(db_path: Path | None = None) -> pd.DataFrame:
    """Per-verse: mean instability (witness-normalized) + coverage (extant base MS)."""
    u = unit_instability(db_path)
    g = u.groupby(["chapter", "verse", "verse_id"], as_index=False).agg(
        n_units=("app_id", "count"),
        instability=("instability", "mean"),
        n_diverge_sum=("n_diverge", "sum"),
        n_extant_mean=("n_extant", "mean"),
    )
    # Coverage = distinct real manuscripts extant in the verse (basetext never enters attestation;
    # it is the editorial NA28 text, not a witness). Genealogical-depth confidence (effective
    # independent witnesses / family breadth / early support) is derived later in the dashboard
    # export, once family + date metadata exist; raw coverage alone overstates evidence (witnesses
    # are weighed, not counted).
    con = _con(db_path)
    cov = con.execute(
        """
        WITH att AS (
            SELECT u.verse_id, a.base_ga
            FROM units u
            JOIN readings r ON r.app_id = u.app_id
            JOIN attestation a ON a.app_id = r.app_id AND a.reading_id = r.reading_id
            WHERE u.app_type = 'main' AND r.reading_type IS DISTINCT FROM 'lac'
            GROUP BY 1, 2)
        SELECT verse_id, count(*) AS extant_base_ms FROM att GROUP BY 1
        """
    ).df()
    con.close()
    out = g.merge(cov, on="verse_id", how="left").sort_values(["chapter", "verse"])
    return out.reset_index(drop=True)


def chapter_metrics(db_path: Path | None = None) -> pd.DataFrame:
    v = verse_metrics(db_path)
    return v.groupby("chapter", as_index=False).agg(
        n_verses=("verse_id", "count"),
        n_units=("n_units", "sum"),
        instability=("instability", "mean"),
        coverage_mean=("extant_base_ms", "mean"),
    )


def build_metric_tables(db_path: Path | None = None) -> dict[str, int]:
    """Persist unit/verse/chapter metrics back into the DuckDB store."""
    cfg = load_config()
    db_path = db_path or cfg.path("collation_db")
    u, v, c = unit_instability(db_path), verse_metrics(db_path), chapter_metrics(db_path)
    con = duckdb.connect(str(db_path))
    for name, df in [("metrics_unit", u), ("metrics_verse", v), ("metrics_chapter", c)]:
        con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM df")
    con.close()
    return {"units": len(u), "verses": len(v), "chapters": len(c)}


def main() -> None:
    n = build_metric_tables()
    c = chapter_metrics()
    print("Metric tables built:", n)
    print(c.to_string(index=False))


if __name__ == "__main__":
    main()
