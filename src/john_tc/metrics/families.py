"""Group labels for every witness, each earned by a list or by a measured textual profile.

family          family_source             votes?
f1              welsby_2014 / igntp_...   yes, except the 22-subgroup
f13             perrin_2018               yes
Alexandrian     manual                    yes (Sinaiticus only from 8:39 on)
Alexandrian     computed_profile          yes
Byz             computed_profile          yes
mixed           computed_profile          no: not clearly in one group
fragment        insufficient_text         no: too little text to place

The profile test: at diagnostic units, where the consensus of the IGNTP Byzantine bundle differs from
that of the early core, how often does the witness side with each? A manuscript is called Byzantine
because it reads the Byzantine text there, never because it failed to fit elsewhere. Thresholds are
in config `families`.
"""
from __future__ import annotations

import re
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from john_tc.config import load_config
from john_tc.metrics.family_lists import ALEXANDRIAN_CORE, F1_NON_VOTING, f1_subgroup, source_of


def byzantine_bundle() -> set[str]:
    """GA sigla in the IGNTP Byzantine transcription bundle.

    Membership means "selected for the Byzantine collation", and a few members (022, 038, 044) have
    a mixed text. The bundle is therefore used only through its consensus."""
    d = load_config().path("byzantine")
    out = set()
    for f in d.glob("04_*.xml"):
        s = re.sub(r"S\d*$", "", f.stem.removeprefix("04_"))
        if re.fullmatch(r"(P|L)?\d+", s):
            out.add(s)
    return out


def _consensus(codes: np.ndarray, cols: list[int], share: float, n_min: int,
               leave_out: int | None = None) -> np.ndarray:
    """Per unit: the code read by >= share of the present members, else -1."""
    use = [c for c in cols if c != leave_out]
    sub = codes[:, use]
    out = np.full(codes.shape[0], -1, dtype=np.int64)
    for i, row in enumerate(sub):
        row = row[row >= 0]
        if row.size < n_min:
            continue
        v, n = np.unique(row, return_counts=True)
        k = int(n.argmax())
        if n[k] / row.size >= share:
            out[i] = v[k]
    return out


def profiles(witnesses: list[str], codes: np.ndarray) -> pd.DataFrame:
    """byz_agree, early_agree (shares) and n_diag for each witness, always leave-one-out."""
    cfg = load_config()["families"]
    idx = {w: i for i, w in enumerate(witnesses)}
    byz = [idx[w] for w in sorted(byzantine_bundle()) if w in idx]
    early = [idx[w] for w in ALEXANDRIAN_CORE if w in idx]
    full_b = _consensus(codes, byz, *cfg["byz_consensus"])
    full_e = _consensus(codes, early, *cfg["early_consensus"])
    rows = []
    for w, i in idx.items():
        b = _consensus(codes, byz, *cfg["byz_consensus"], leave_out=i) if i in byz else full_b
        e = _consensus(codes, early, *cfg["early_consensus"], leave_out=i) if i in early else full_e
        d = (b >= 0) & (e >= 0) & (b != e) & (codes[:, i] >= 0)
        n = int(d.sum())
        rows.append(dict(base_ga=w, n_diag=n,
                         n_byz=int((codes[d, i] == b[d]).sum()),
                         n_early=int((codes[d, i] == e[d]).sum())))
    out = pd.DataFrame(rows)
    out["byz_agree"] = out.n_byz / out.n_diag.where(out.n_diag > 0)
    out["early_agree"] = out.n_early / out.n_diag.where(out.n_diag > 0)
    return out


def assign_families(db_path: Path | None = None, byz_min: float | None = None) -> pd.DataFrame:
    """One row per witness (all of them): label, provenance, subgroup, vote, profile."""
    from john_tc.metrics.genealogy import bundle, reading_matrix

    cfg = load_config()["families"]
    byz_min = byz_min if byz_min is not None else cfg["byz_min"]
    wits, codes = reading_matrix(db_path, min_units=1)
    prof = profiles(wits, codes).set_index("base_ga")
    connected = set(bundle(db_path)["witnesses"])
    con = duckdb.connect(str(db_path or load_config().path("collation_db")), read_only=True)
    every = con.execute("SELECT DISTINCT base_ga, parent_ga FROM attestation ORDER BY 1").fetchall()
    con.close()
    rows = []
    for ga, parent in every:
        p = prof.loc[ga] if ga in prof.index else None
        n = int(p.n_diag) if p is not None else 0
        fam, src = source_of(ga)
        if not fam:
            if ga not in connected or n < cfg["min_diagnostic"]:
                fam, src = "fragment", "insufficient_text"
            else:
                src = "computed_profile"
                if p.byz_agree >= byz_min:
                    fam = "Byz"
                elif (p.early_agree >= cfg["early_min"]
                      and p.early_agree - p.byz_agree >= cfg["early_margin"]):
                    fam = "Alexandrian"
                else:
                    fam = "mixed"
        votes = fam in load_config()["metrics"]["voting_groups"] and ga not in F1_NON_VOTING
        rows.append(dict(
            base_ga=ga, parent_ga=parent, family=fam, family_source=src,
            subgroup=f1_subgroup(ga) if fam == "f1" else None, votes=votes, n_diag=n,
            n_byz=int(p.n_byz) if n else 0, n_early=int(p.n_early) if n else 0,
            byz_agree=round(float(p.byz_agree), 4) if n else None,
            early_agree=round(float(p.early_agree), 4) if n else None))
    return pd.DataFrame(rows)


def write_votes(con: duckdb.DuckDBPyConnection) -> None:
    """`votes`: the scored readings of voting witnesses, minus configured block-mixture stretches."""
    skip = " ".join(
        f"AND NOT (s.base_ga='{b['ga']}' AND (u.chapter, u.verse) >= ({b['from'][0]}, {b['from'][1]})"
        f" AND (u.chapter, u.verse) <= ({b['to'][0]}, {b['to'][1]}))"
        for b in load_config()["families"]["block_mixture"])
    con.execute(f"""CREATE OR REPLACE TABLE votes AS
        SELECT s.app_id, u.chapter, u.verse, u.verse_id, s.base_ga, m.family, s.reading_group
        FROM scored s JOIN units u USING (app_id) JOIN witness_metadata m USING (base_ga)
        WHERE m.votes {skip} ORDER BY s.app_id, s.base_ga""")


def build(db_path: Path | None = None) -> dict:
    db_path = db_path or load_config().path("collation_db")
    fam = assign_families(db_path)
    con = duckdb.connect(str(db_path))
    con.register("_fam", fam)
    con.execute("""CREATE OR REPLACE TABLE witness_metadata AS
        SELECT f.*, coalesce(e.n_units, 0)::INT AS n_units, coalesce(e.n_verses, 0)::INT AS n_verses
        FROM _fam f LEFT JOIN (
            SELECT base_ga, count(*) AS n_units, count(DISTINCT verse_id) AS n_verses
            FROM pick JOIN units USING (app_id) GROUP BY 1) e USING (base_ga)
        ORDER BY f.base_ga""")
    write_votes(con)
    con.close()
    return {"witnesses": len(fam), "family_counts": fam.family.value_counts().to_dict(),
            "voting": int(fam.votes.sum())}


def main() -> None:
    res = build()
    print(f"{res['witnesses']} witnesses, {res['voting']} voting: {res['family_counts']}")


if __name__ == "__main__":
    main()
