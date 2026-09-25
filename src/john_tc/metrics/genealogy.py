"""Recover manuscript families from the collation itself (pre-genealogical coherence).

The discipline's tool for this is the INTF Coherence-Based Genealogical Method (CBGM),
but its published genealogical data covers Mark/Acts/Catholic Letters/Revelation — NOT
John (ECM John unpublished). We don't have to wait: the full ECM collation already
contains the signal. This module computes **pre-genealogical coherence** — pairwise
agreement between witnesses over the units where both are extant — then clusters it into
families and validates the clusters against textbook groups (Family 1, Family 13,
the Alexandrian witnesses).

Why it matters: our coverage/instability metrics currently count witnesses as a flat pool,
which over-weights the numerous Byzantine manuscripts (this is why John 5:4's early-witness
omission was missed). Family structure lets us weight/stratify by text-type instead.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import squareform

from john_tc.config import load_config
from john_tc.metrics import _sql
# Benchmark cores (single source of truth in family_lists): subsets of the published lists used
# ONLY by the clade-level tests, so gate and labels cannot drift apart.
from john_tc.metrics.family_lists import KNOWN_FAMILIES  # noqa: F401 (re-exported)


def reading_matrix(db_path: Path | None = None, min_units: int | None = None):
    """(witnesses, units x witnesses int matrix). One firsthand reading per (unit, witness)."""
    wits, codes, _texts = _reading_matrix_internal(db_path, min_units)
    return wits, codes


def _reading_matrix_internal(db_path: Path | None = None, min_units: int | None = None):
    """As reading_matrix, but also returns per-unit reading texts: a list (one entry per matrix
    row, BEFORE the informative mask) of {code: reading_text}. Needed for the
    Levenshtein-weighted agreement variant (Edmondson 2019)."""
    cfg = load_config()
    if min_units is None:
        min_units = cfg["genealogy"]["min_units"]
    con = duckdb.connect(str(db_path or cfg.path("collation_db")), read_only=True)
    df = con.execute(
        f"""
        WITH {_sql.PICK_CTE}
        SELECT pick.app_id, pick.base_ga, pick.reading_id, r.reading_text
        FROM pick JOIN readings r
          ON r.app_id=pick.app_id AND r.reading_id=pick.reading_id
        WHERE rn=1
        ORDER BY pick.app_id, pick.base_ga
        """
    ).df()
    con.close()
    # drop sparse witnesses
    counts = df.groupby("base_ga").size()
    keep = counts[counts >= min_units].index
    df = df[df.base_ga.isin(keep)].copy()
    # Determinism: DuckDB's parallel scan has no stable row order, and factorize-by-appearance +
    # pivot "first" + linkage tie-breaks all depend on it (the source of the +/-1 family flips).
    # GLOBAL factorize with sort=True assigns codes by sorted reading_id value (order-independent);
    # the same reading_id maps to the same code everywhere, so within a unit (row) two witnesses
    # sharing a reading compare equal. Then fix a canonical row/column order before clustering.
    df["code"] = pd.factorize(df["reading_id"], sort=True)[0]
    mat = df.pivot_table(index="app_id", columns="base_ga", values="code", aggfunc="first")
    mat = mat.sort_index().reindex(sorted(mat.columns), axis=1)
    arr = mat.to_numpy(dtype=float)
    codes = np.where(np.isnan(arr), -1, arr).astype(np.int32)  # missing -> -1
    # per-unit {code -> reading text}, aligned with the matrix row order (sorted app_id)
    texts = [dict(zip(g.code, g.reading_text))
             for _, g in df.groupby("app_id", sort=True)]
    return list(mat.columns), codes, texts


def informative_mask(codes: np.ndarray, min_extant: int | None = None,
                     max_modal: float | None = None):
    """Keep only genuinely contested units: well-attested AND not near-unanimous.

    Units where ~everyone reads the base text carry no family signal and, en masse, drown
    the discriminating units. Restricting to contested units is the pre-genealogical
    analogue of collating only at points of variation.
    """
    g = load_config()["genealogy"]
    if min_extant is None:
        min_extant = g["min_extant"]
    if max_modal is None:
        max_modal = g["max_modal"]
    keep = np.zeros(codes.shape[0], dtype=bool)
    for i in range(codes.shape[0]):
        row = codes[i]
        present = row[row >= 0]
        if present.size < min_extant:
            continue
        _, cnts = np.unique(present, return_counts=True)
        if cnts.max() / present.size < max_modal:
            keep[i] = True
    return keep


def coherence_with_overlap(witnesses: list[str], codes: np.ndarray,
                           min_overlap: int | None = None):
    """Pairwise distance = 1 - (agreement over co-extant units), plus the co-extant counts.

    Returns (dist, overlap). Pairs with overlap < min_overlap keep the initialization value 1.0
    in `dist` — indistinguishable from maximal divergence BY DESIGN for tree export, where a
    finite value is required — so consumers that must not confuse 'no data' with 'maximally
    distant' (e.g. within-family homogeneity means) use `overlap` to mask those pairs.
    """
    if min_overlap is None:
        min_overlap = load_config()["genealogy"]["min_overlap"]
    W = len(witnesses)
    dist = np.ones((W, W), dtype=float)
    overlap = np.zeros((W, W), dtype=int)
    np.fill_diagonal(dist, 0.0)
    np.fill_diagonal(overlap, codes.shape[0])
    present = codes >= 0  # units x W boolean
    for i in range(W):
        ai = codes[:, i]
        pi = present[:, i]
        for j in range(i + 1, W):
            both = pi & present[:, j]
            n = int(both.sum())
            overlap[i, j] = overlap[j, i] = n
            if n < min_overlap:
                continue
            agree = (ai[both] == codes[both, j]).mean()
            d = 1.0 - agree
            dist[i, j] = dist[j, i] = d
    return dist, overlap


def coherence_distance(witnesses: list[str], codes: np.ndarray, min_overlap: int | None = None):
    """Pairwise distance = 1 - (agreement over co-extant units). Returns (W x W) array.

    Pairs with insufficient co-extant overlap stay at 1.0 (see coherence_with_overlap)."""
    return coherence_with_overlap(witnesses, codes, min_overlap)[0]


def _lev_sim(a: str, b: str) -> float:
    """Normalized Levenshtein similarity in [0,1] (1 = identical). Short texts, plain DP."""
    if a == b:
        return 1.0
    la, lb = len(a), len(b)
    if la == 0 or lb == 0:
        return 0.0
    prev = list(range(lb + 1))
    for i in range(1, la + 1):
        cur = [i] + [0] * lb
        ca = a[i - 1]
        for j in range(1, lb + 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1,
                         prev[j - 1] + (ca != b[j - 1]))
        prev = cur
    return 1.0 - prev[lb] / max(la, lb)


def coherence_distance_weighted(witnesses: list[str], codes: np.ndarray,
                                unit_texts: list[dict], min_overlap: int | None = None):
    """Agreement weighted by READING SIMILARITY (Edmondson 2019's collation-independence
    proposal): two witnesses choosing the same reading agree fully; different readings agree
    partially, by normalized Levenshtein similarity of the two readings' texts. Reduces the
    arbitrary gulf between 'same reading' and 'different reading' when readings are near-identical
    (orthographic variants, subreadings that escaped the type filter).

    Similarity between two specific readings is computed once per (unit, code-pair) and reused
    across witness pairs. Returns (dist, overlap) as in coherence_with_overlap."""
    if min_overlap is None:
        min_overlap = load_config()["genealogy"]["min_overlap"]
    W = len(witnesses)
    dist = np.ones((W, W), dtype=float)
    overlap = np.zeros((W, W), dtype=int)
    np.fill_diagonal(dist, 0.0)
    np.fill_diagonal(overlap, codes.shape[0])
    present = codes >= 0
    # Levenshtein similarities keyed by (unit, code-pair): codes are unit-local, so the unit
    # index MUST be in the key. Each distinct differing pair is computed once and reused.
    pair_sim_cache: dict[tuple[int, int, int], float] = {}
    for i in range(W):
        ai = codes[:, i]
        pi = present[:, i]
        for j in range(i + 1, W):
            both = pi & present[:, j]
            n = int(both.sum())
            overlap[i, j] = overlap[j, i] = n
            if n < min_overlap:
                continue
            bi = codes[:, j]
            agree = 0.0
            for u in np.flatnonzero(both):
                ci, cj = int(ai[u]), int(bi[u])
                if ci == cj:
                    agree += 1.0
                    continue
                key = (u, ci, cj) if ci < cj else (u, cj, ci)
                s = pair_sim_cache.get(key)
                if s is None:
                    s = _lev_sim(unit_texts[u].get(ci, ""), unit_texts[u].get(cj, ""))
                    pair_sim_cache[key] = s
                agree += s
            d = 1.0 - agree / n
            dist[i, j] = dist[j, i] = d
    return dist, overlap


@lru_cache(maxsize=2)
def _bundle_cached(db_path: str, min_units: int | None):
    wits, codes, texts = _reading_matrix_internal(db_path, min_units=min_units)
    mask = informative_mask(codes)
    dist, overlap = coherence_with_overlap(wits, codes[mask])
    return wits, codes, mask, dist, overlap, texts


def bundle(db_path: Path | None = None) -> dict:
    """The coherence pipeline computed ONCE per store (it is ~O(W^2 x units) in pure Python and
    was previously recomputed ~5x per run by families/stability/phylogeny/genealogy). All
    consumers must take their matrix from here so they can never see different distances.
    Treat the returned arrays as read-only (they are shared)."""
    p = str(db_path or load_config().path("collation_db"))
    wits, codes, mask, dist, overlap, texts = _bundle_cached(p, None)
    return {"witnesses": wits, "codes": codes, "mask": mask, "dist": dist, "overlap": overlap,
            "unit_texts": texts}


def median_pairwise_agreement(db_path: Path | None = None) -> float:
    """The agreement BASELINE the informative signal lives below: pre-genealogical coherence
    values run high (83-97% in Edmondson's John tables), so report the median alongside the
    metric (Mink's framing: coherence makes NEGATIVE genealogical statements with high
    objectivity)."""
    b = bundle(db_path)
    W = len(b["witnesses"])
    tri = b["dist"][np.triu_indices(W, 1)]
    return float(1.0 - np.median(tri))


def cluster_families(witnesses, dist, n_clusters: int | None = None):
    """Average-linkage hierarchical clustering of the coherence distance."""
    if n_clusters is None:
        n_clusters = load_config()["genealogy"]["n_clusters"]
    condensed = squareform(dist, checks=False)
    Z = linkage(condensed, method="average")
    labels = fcluster(Z, t=n_clusters, criterion="maxclust")
    return pd.DataFrame({"base_ga": witnesses, "cluster": labels}), Z


def family_monophyly(witnesses: list[str], Z: np.ndarray) -> dict:
    """Monophyly test: does each known family form its own clean subtree?

    For a family, find the smallest subtree (clade) containing all its present members and
    measure purity = members / clade-size. A genuine family is (near-)monophyletic: its
    minimal clade contains few or no non-members. This is robust to the Byzantine trunk that
    defeats flat `maxclust` cutting — f1/f13 are shallow but real clades.
    """
    from scipy.cluster.hierarchy import to_tree

    g = load_config()["genealogy"]
    purity_thr, compact_frac = g["monophyly_purity"], g["clade_compactness"]
    _, nodes = to_tree(Z, rd=True)
    idx = {w: i for i, w in enumerate(witnesses)}
    out = {}
    clades = {}
    for fam, members in KNOWN_FAMILIES.items():
        present = [m for m in members if m in idx]
        if len(present) < 2:
            out[fam] = {"present": present, "passed": None}
            continue
        target = {idx[m] for m in present}
        best = None
        for node in nodes:
            if node.is_leaf():
                continue
            leafset = set(node.pre_order(lambda x: x.id))
            if target.issubset(leafset) and (best is None or len(leafset) < len(best)):
                best = leafset
        purity = len(target) / len(best)
        intruders = sorted(witnesses[i] for i in (best - target))
        clades[fam] = best
        # "Recovered" = either (near-)monophyletic OR a compact clade: the family's common
        # ancestor spans a small, distinct slice of the tree (core + textual associates),
        # not the whole Byzantine trunk. Compactness threshold = 12% of all witnesses.
        compact = len(best) <= compact_frac * len(witnesses)
        out[fam] = {
            "present": present, "clade_size": len(best), "purity": round(purity, 3),
            "intruders": intruders[:12],
            "monophyletic": bool(purity >= purity_thr), "compact": bool(compact),
            "recovered": bool(purity >= purity_thr or compact),
        }
    # Separation: the families' minimal clades must be disjoint.
    fams = list(clades)
    disjoint = all(clades[a].isdisjoint(clades[b])
                   for i, a in enumerate(fams) for b in fams[i + 1:])
    out["families_disjoint"] = bool(disjoint)
    out["all_passed"] = bool(
        disjoint and all(v["recovered"] for v in out.values()
                         if isinstance(v, dict) and "recovered" in v)
    )
    return out


def build(db_path: Path | None = None, n_clusters: int | None = None) -> dict:
    cfg = load_config()
    db_path = db_path or cfg.path("collation_db")
    b = bundle(db_path)
    wits, dist = b["witnesses"], b["dist"]
    assign, Z = cluster_families(wits, dist, n_clusters=n_clusters)
    sizes = assign.cluster.value_counts().sort_index()
    return {
        "witnesses": len(wits), "informative_units": int(b["mask"].sum()),
        "total_units": len(b["mask"]),
        "cluster_sizes": sizes.to_dict(), "validation": family_monophyly(wits, Z),
    }


def main() -> None:
    res = build()
    print(f"Clustered {res['witnesses']} witnesses over {res['informative_units']} "
          f"informative units (of {res['total_units']}).")
    print(f"Cluster sizes: {res['cluster_sizes']}")
    v = res["validation"]
    for fam in KNOWN_FAMILIES:
        d = v[fam]
        if d.get("recovered") is None:
            print(f"  {fam:12s} insufficient members: {d['present']}")
        else:
            tag = "MONOPHYLETIC" if d["monophyletic"] else ("COMPACT-CLADE" if d["compact"]
                                                            else "NOT-CLEAN")
            extra = f" +associates={d['intruders']}" if d["intruders"] else ""
            print(f"  {fam:12s} clade={d['clade_size']} purity={d['purity']:.0%} {tag}{extra}")
    print(f"  families_disjoint: {v['families_disjoint']}")
    print(f"\nFAMILY RECOVERY: {'PASSED' if v['all_passed'] else 'FAILED'}")


if __name__ == "__main__":
    main()
