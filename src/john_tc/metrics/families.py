"""Family labels + genealogy-aware weighting — the fix for flat 1-witness-1-vote.

The Byzantine majority is ~150 near-identical late copies; counting each as an independent
vote over-weights one late text-form and buries early/independent evidence (the John 5:4
problem). Here we attach a family to every witness and provide family-aware weights so the
Byzantine block counts as roughly one genealogical voice, not 150.

Family membership provenance is always tracked (`family_source`), naming the actual
publication behind each assertion:
  - welsby_2014             : Family 1 members accepted by Welsby's John-specific study
  - igntp_iohannes_apparatus: f1 associates listed only by the IGNTP "iohannes" apparatus
  - perrin_2018             : Family 13 members (matches Perrin's John list exactly)
  - manual                  : the (loose) Alexandrian early group — OUR construction from the
                              standard early-witness set; no published John-specific list exists
  - computed                : assigned from our own pre-genealogical clustering (Byzantine mass / other)
Asserted membership is never silently mixed with computed.

Family scholarship credited:
  - Family 1 in John: the IGNTP "iohannes" family collation; Welsby, *A Textual Study of Family 1
    in the Gospel of John* (Birmingham PhD 2011; apparatus edition ANTF 45, De Gruyter 2014;
    etheses 3338) is the definitive study and isolates the 1+1582 core and the 565+884+2193
    sub-group.
  - Family 13 in John: Perrin, *Family 13 in St John's Gospel* (NTTSD 58, Brill 2018) — our list
    matches his continuous-text membership exactly (core: 13/346/543/826/828).
"""
from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

from john_tc.config import load_config
from john_tc.metrics.family_lists import (  # noqa: F401 — re-exported for compatibility
    ALEXANDRIAN_CORE, OFFICIAL_F1, OFFICIAL_F13, source_of,
)
from john_tc.metrics.genealogy import bundle, cluster_families


def assign_families(db_path: Path | None = None) -> pd.DataFrame:
    """One row per witness: base_ga, family, family_source."""
    geneal = load_config()["genealogy"]
    b = bundle(db_path)
    assign, _ = cluster_families(b["witnesses"], b["dist"], n_clusters=geneal["n_clusters"])
    # Dominant mass = Byzantine-and-allies. Total-ordered tie-break (largest, then smallest cluster
    # id) so the label is deterministic when cluster sizes tie -> no more +/-1 family flips.
    sizes = assign.cluster.value_counts().to_dict()
    byz_cluster = sorted(sizes.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
    in_byz = set(assign.loc[assign.cluster == byz_cluster, "base_ga"])
    # Non-Byz computed clusters -> 'other'. At the deployed cut these are singletons (each its own
    # cluster); witness_weights asserts that, because a multi-member cluster labelled 'other' would
    # vote as one bloc while carrying unrelated manuscripts.
    other_clusters = assign[assign.cluster != byz_cluster]
    cluster_of = dict(zip(other_clusters.base_ga, other_clusters.cluster))
    multi = [c for c in cluster_of.values() if sizes[c] > 1]

    rows = []
    for w in b["witnesses"]:
        fam, src = source_of(w)
        if not fam:
            if w in in_byz:
                fam, src = "Byz", "computed"
            else:
                fam, src = "other", "computed"
        rows.append(dict(base_ga=w, family=fam, family_source=src))
    fam_df = pd.DataFrame(rows)
    fam_df.attrs["other_multi_member_clusters"] = sorted(set(multi))
    return fam_df


def witness_weights(fam: pd.DataFrame) -> pd.DataFrame:
    """weight = 1 / family_size, so each family contributes exactly one effective vote.

    Applies to EVERY family including the residual 'other': its members vote as one bloc in the
    family-vote metrics, so together they carry one voice here too (the previous full-weight rule
    contradicted the vote layer and, for a multi-member 'other', would have re-imported the
    intra-family double counting this weighting exists to remove).
    """
    sizes = fam.family.value_counts().to_dict()
    fam = fam.copy()
    fam["weight"] = 1.0 / fam.family.map(sizes)
    return fam


def build(db_path: Path | None = None) -> dict:
    cfg = load_config()
    db_path = db_path or cfg.path("collation_db")
    assign = assign_families(db_path)
    if multi := assign.attrs.get("other_multi_member_clusters"):
        print(f"WARNING: 'other' contains witnesses from {len(multi)} multi-member computed "
              f"cluster(s) {multi}; they vote as one bloc. Inspect the clustering.")
    fam = witness_weights(assign)
    con = duckdb.connect(str(db_path))
    con.execute("CREATE OR REPLACE TABLE witness_metadata AS SELECT * FROM fam")
    con.close()
    return {"witnesses": len(fam), "family_counts": fam.family.value_counts().to_dict()}


def family_support(verse_id: str, db_path: Path | None = None) -> pd.DataFrame:
    """For each reading of a verse: witness count vs DISTINCT-FAMILY count.

    The contrast that catches genealogically-narrow readings: a reading with many witnesses
    but only ONE family (e.g. a Byzantine-only addition) is genealogically weak despite a
    big head-count.
    """
    cfg = load_config()
    con = duckdb.connect(str(db_path or cfg.path("collation_db")), read_only=True)
    df = con.execute(
        """
        SELECT r.app_id, r.reading_id, r.reading_type, r.is_lemma,
               substr(r.reading_text,1,24) AS txt,
               count(DISTINCT a.base_ga) AS n_wit,
               count(DISTINCT m.family) FILTER (WHERE m.family IS NOT NULL) AS n_families,
               string_agg(DISTINCT m.family, ',' ORDER BY m.family) AS families
        FROM units u
        JOIN readings r ON r.app_id=u.app_id
        JOIN attestation a ON a.app_id=r.app_id AND a.reading_id=r.reading_id
        LEFT JOIN witness_metadata m ON m.base_ga=a.base_ga
        WHERE u.verse_id=? AND u.app_type='main' AND r.reading_type IS DISTINCT FROM 'lac'
        GROUP BY 1,2,3,4,5 ORDER BY r.app_id, n_wit DESC
        """,
        [verse_id],
    ).df()
    con.close()
    return df


def main() -> None:
    res = build()
    print(f"Assigned families to {res['witnesses']} witnesses:")
    for f, n in sorted(res["family_counts"].items(), key=lambda x: -x[1]):
        print(f"  {f:12s} {n}")


if __name__ == "__main__":
    main()
