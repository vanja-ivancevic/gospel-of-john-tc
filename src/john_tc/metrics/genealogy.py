"""Witness-to-witness agreement in John (pre-genealogical coherence) and what clusters out of it.

The INTF's Coherence-Based Genealogical Method publishes no data for John, but the full collation
holds the raw signal: how often two witnesses agree where both are extant. This module measures that
over CONTESTED units, and offers the clusterings and clade tests that check it against the published
families. Labels do not come from here (see metrics/families.py).

Readings are compared by `reading_group`, so spelling forms of one reading agree, damaged readings
count for nothing, and overlay units are left out (they repeat evidence from the units under them).
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage, to_tree
from scipy.spatial.distance import squareform

from john_tc.config import load_config
from john_tc.metrics.family_lists import CLADE_BENCHMARK


def reading_matrix(db_path: Path | None = None, min_units: int | None = None):
    """(witnesses, units x witnesses int matrix). One first-hand reading per (unit, witness)."""
    wits, codes, _texts, _apps = _reading_matrix_internal(db_path, min_units)
    return wits, codes


def _reading_matrix_internal(db_path: Path | None = None, min_units: int | None = None):
    """As reading_matrix, plus per row {code: reading_text} and the row's app_id."""
    cfg = load_config()
    if min_units is None:
        min_units = cfg["genealogy"]["min_units"]
    con = duckdb.connect(str(db_path or cfg.path("collation_db")), read_only=True)
    df = con.execute("""
        SELECT p.app_id, p.base_ga, p.reading_group, r.reading_text
        FROM pick p JOIN units u USING (app_id) JOIN readings r USING (app_id, reading_id)
        WHERE p.status='text' AND NOT u.is_overlay ORDER BY p.app_id, p.base_ga""").df()
    con.close()
    counts = df.groupby("base_ga").size()
    df = df[df.base_ga.isin(counts[counts >= min_units].index)].copy()
    # sort=True makes the codes independent of row order, hence every tie-break downstream too.
    df["code"] = pd.factorize(df["reading_group"], sort=True)[0]
    mat = df.pivot(index="app_id", columns="base_ga", values="code")
    mat = mat.sort_index().reindex(sorted(mat.columns), axis=1)
    codes = mat.fillna(-1).to_numpy().astype(np.int32)
    texts = [dict(zip(g.code, g.reading_text)) for _, g in df.groupby("app_id", sort=True)]
    return list(mat.columns), codes, texts, list(mat.index)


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
    present = (codes >= 0).astype(np.float32)
    overlap = (present.T @ present).round().astype(int)
    agree = np.zeros(overlap.shape, dtype=np.float32)
    for c in np.unique(codes[codes >= 0]):
        same = (codes == c).astype(np.float32)
        agree += same.T @ same
    with np.errstate(divide="ignore", invalid="ignore"):
        dist = 1.0 - agree.astype(float) / overlap
    dist[overlap < min_overlap] = 1.0
    np.fill_diagonal(dist, 0.0)
    np.fill_diagonal(overlap, codes.shape[0])
    return dist, overlap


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


def connected(overlap: np.ndarray, min_overlap: int) -> np.ndarray:
    """Witnesses whose MEDIAN shared evidence with the others reaches min_overlap.

    A fragment below it is at the 'no data' distance from nearly everyone; clustering would read that
    as extreme divergence and spend its first cuts splitting off scraps of papyrus."""
    o = overlap.astype(float).copy()
    np.fill_diagonal(o, np.nan)
    return np.nanmedian(o, axis=1) >= min_overlap


@lru_cache(maxsize=2)
def _bundle_cached(db_path: str, _mtime: float):
    g = load_config()["genealogy"]
    wits, codes, texts, apps = _reading_matrix_internal(db_path)
    mask = informative_mask(codes)
    _, overlap = coherence_with_overlap(wits, codes[mask])
    keep = connected(overlap, g["min_overlap"])
    wits_c, codes_c = [w for w, k in zip(wits, keep) if k], codes[:, keep]
    dist, overlap = coherence_with_overlap(wits_c, codes_c[mask])
    if ((overlap < g["min_overlap"]).sum(1) >= len(wits_c) - 1).any():
        raise ValueError("a witness with no measured distance entered the clustering")
    fragments = [w for w, k in zip(wits, keep) if not k]
    return wits_c, codes_c, mask, dist, overlap, texts, apps, fragments


def bundle(db_path: Path | None = None) -> dict:
    """The coherence computation, once per store. Treat the returned arrays as read-only."""
    p = Path(db_path or load_config().path("collation_db"))
    wits, codes, mask, dist, overlap, texts, apps, frag = _bundle_cached(str(p), _source_mtime(p))
    return {"witnesses": wits, "codes": codes, "mask": mask, "dist": dist, "overlap": overlap,
            "unit_texts": texts, "app_ids": apps, "fragments": frag}


def _source_mtime(p: Path) -> float:
    """Changes when the collation is rebuilt, not when a later stage adds a metric table."""
    con = duckdb.connect(str(p), read_only=True)
    n = con.execute("SELECT sum(hash(app_id, base_ga, reading_group) % 1000003) FROM pick").fetchone()
    con.close()
    return float(n[0])


def median_pairwise_agreement(db_path: Path | None = None) -> float:
    b = bundle(db_path)
    i, j = np.triu_indices(len(b["witnesses"]), 1)
    ok = b["overlap"][i, j] >= load_config()["genealogy"]["min_overlap"]
    return float(1.0 - np.median(b["dist"][i, j][ok]))


def linkage_tree(dist: np.ndarray) -> np.ndarray:
    return linkage(squareform(dist, checks=False), method="average")


def cut(witnesses: list[str], Z: np.ndarray, k: int) -> pd.Series:
    """Cluster id per witness at a flat cut into k clusters."""
    return pd.Series(fcluster(Z, t=k, criterion="maxclust"), index=witnesses, name="cluster")


def smallest_clade(witnesses: list[str], Z: np.ndarray, members: list[str]) -> set[str]:
    """Leaves of the smallest subtree holding every member that is present."""
    idx = {w: i for i, w in enumerate(witnesses)}
    target = {idx[m] for m in members if m in idx}
    best: set[int] = set(range(len(witnesses)))
    for node in to_tree(Z, rd=True)[1]:
        if len(target) <= node.count < len(best):
            leaves = set(node.pre_order(lambda x: x.id))
            if target <= leaves:
                best = leaves
    return {witnesses[i] for i in best}


def clade_tests(witnesses: list[str], Z: np.ndarray) -> dict[str, dict]:
    """For each benchmark family: is it an EXACT clade, and if not, who intrudes?"""
    frac = load_config()["genealogy"]["clade_compactness"]
    out = {}
    for fam, members in CLADE_BENCHMARK.items():
        present = [m for m in members if m in witnesses]
        clade = smallest_clade(witnesses, Z, present)
        out[fam] = {"present": present, "clade_size": len(clade), "exact": len(clade) == len(present),
                    "compact": len(clade) <= frac * len(witnesses),
                    "intruders": sorted(clade - set(present))}
    return out


def nearest(db_path: Path | None = None, n: int = 10) -> dict[str, list[dict]]:
    """The n closest witnesses of each witness: agreement at contested units, its 95% interval, and the
    number of units shared. Ranked by the lower end of the interval, so that a fragment with a hundred
    places does not outrank a codex with a thousand. Places in one verse are not independent, so the
    interval treats verses as the units that were sampled."""
    b = bundle(db_path)
    wits, dist, ov = b["witnesses"], b["dist"], b["overlap"]
    m = load_config()["genealogy"]["min_overlap"]
    codes = b["codes"][b["mask"]]
    verse = pd.factorize(np.array([a.split("/")[0] for a, k in zip(b["app_ids"], b["mask"]) if k]))[0]
    here = codes >= 0
    out = {}
    for i, w in enumerate(wits):
        both = here & here[:, [i]]
        same = both & (codes == codes[:, [i]])
        p = 1 - dist[i]
        resid = np.zeros((verse.max() + 1, len(wits)))
        np.add.at(resid, verse, same - both * p)            # each verse's surplus of agreement
        half = load_config()["stats"]["interval_z"] * np.sqrt((resid ** 2).sum(0)) / np.maximum(ov[i], 1)
        lo, hi = np.clip(p - half, 0, 1), np.clip(p + half, 0, 1)
        order = sorted((j for j in range(len(wits)) if j != i and ov[i, j] >= m),
                       key=lambda j: (-lo[j], wits[j]))[:n]
        out[w] = [dict(ga=wits[j], agree=round(float(p[j]), 4), lo=round(float(lo[j]), 4),
                       hi=round(float(hi[j]), 4), shared=int(ov[i, j])) for j in order]
    return out


def build(db_path: Path | None = None) -> dict:
    from john_tc.metrics.phylogeny import completed   # fills pairs too sparse to measure

    b = bundle(db_path)
    Z = linkage_tree(completed(b))
    return {"witnesses": len(b["witnesses"]), "fragments": b["fragments"],
            "informative_units": int(b["mask"].sum()), "clades": clade_tests(b["witnesses"], Z)}


def main() -> None:
    res = build()
    print(f"{res['witnesses']} witnesses over {res['informative_units']} contested units; "
          f"too fragmentary: {' '.join(res['fragments'])}")
    for fam, d in res["clades"].items():
        print(f"  {fam}: clade of {d['clade_size']} for {len(d['present'])} members, "
              f"exact={d['exact']} intruders={d['intruders']}")


if __name__ == "__main__":
    main()
