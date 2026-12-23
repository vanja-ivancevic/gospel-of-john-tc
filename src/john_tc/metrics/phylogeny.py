"""Neighbor-Joining tree of the witnesses, with bootstrap support, and matrices for other software.

Files under reports/genealogy/:

  witness_tree.json                 the tree with a precomputed unrooted layout, for the website
  john_witnesses_nj.nwk             the same tree as Newick; internal labels are bootstrap percentages
  john_witnesses.nex                distances (SplitsTree, NeighborNet)
  john_witnesses_characters.nex     contested units as characters (PAUP*, MrBayes, SplitsTree)

Only connected witnesses enter (genealogy.bundle). NJ needs a distance for every pair, and some pairs
share too few contested units to be measured; `complete` estimates those from the two witnesses'
closest relatives, so that missing evidence is never read as extreme divergence.

The tree summarises similarity. It is unrooted, and John's tradition is contaminated, so it is no
stemma: position on the page carries neither direction nor date.
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

import duckdb
import numpy as np

from john_tc.config import load_config
from john_tc.metrics import genealogy

_SYMBOLS = "0123456789ABCDEFGHIJKLMN"      # the 24 character states MrBayes accepts
NOTE = ("Unrooted similarity tree (Neighbor-Joining on agreement at contested places). Position on "
        "the page carries no direction and no date. Support is the percentage of verse-resampled "
        "trees that contain the same split.")


# ---------- distances ----------
def one_hot(codes: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(rows x witnesses 0/1 matrix with one row per unit and reading, unit index of each row)."""
    unit, wit = np.nonzero(codes >= 0)
    key = unit * (int(codes.max()) + 1) + codes[unit, wit]
    uniq, row = np.unique(key, return_inverse=True)
    X = np.zeros((uniq.size, codes.shape[1]), dtype=np.float32)
    X[row, wit] = 1
    return X, uniq // (int(codes.max()) + 1)


def pair_counts(X: np.ndarray, row_unit: np.ndarray, present: np.ndarray, w: np.ndarray):
    """(agreements, shared units) of every witness pair, unit u counted w[u] times."""
    w = w.astype(np.float32)
    agree = (X * w[row_unit, None]).T @ X
    shared = (present * w[:, None]).T @ present
    return agree.astype(float), shared.astype(float)


def complete(dist: np.ndarray, measured: np.ndarray) -> np.ndarray:
    """`dist` with every unmeasured pair estimated.

    The estimate for (i, j) averages the measured distances from j to the closest relatives of i and
    from i to the closest relatives of j."""
    k = load_config()["genealogy"]["impute_neighbours"]
    measured = measured & ~np.eye(len(dist), dtype=bool)
    out = np.where(measured, dist, 0.0)
    order = np.argsort(np.where(measured, dist, np.inf), axis=1, kind="stable")
    for i, j in np.argwhere(np.triu(~measured, 1)):
        near = [[c for c in order[a] if measured[a, c] and measured[b, c]][:k]
                for a, b in ((i, j), (j, i))]
        if not near[0]:
            raise ValueError("two witnesses share no measured relative; exclude fragments first")
        out[i, j] = out[j, i] = (dist[near[0], j].mean() + dist[near[1], i].mean()) / 2
    return out


def completed(b: dict) -> np.ndarray:
    """The complete distance matrix of a genealogy bundle."""
    return complete(b["dist"], b["overlap"] >= load_config()["genealogy"]["min_overlap"])


def unit_places(app_ids: list[str], db_path: Path | None = None) -> np.ndarray:
    """(chapter, verse) of each unit, in the order given."""
    con = duckdb.connect(str(db_path or load_config().path("collation_db")), read_only=True)
    lut = {a: (c, v) for a, c, v in
           con.execute("SELECT app_id, chapter, verse FROM units").fetchall()}
    con.close()
    return np.array([lut[a] for a in app_ids])


def resampled(codes: np.ndarray, places: np.ndarray, B: int, seed: int):
    """Yield B complete distance matrices, each from whole verses drawn with replacement.

    Which pairs count as measured is settled once, on the collation itself."""
    rng = np.random.default_rng(seed)
    verses, block = np.unique(places, axis=0, return_inverse=True)
    block = block.reshape(-1)
    X, row_unit = one_hot(codes)
    present = (codes >= 0).astype(np.float32)
    measured = present.T @ present >= load_config()["genealogy"]["min_overlap"]
    for _ in range(B):
        draws = np.bincount(rng.integers(0, len(verses), len(verses)), minlength=len(verses))
        agree, shared = pair_counts(X, row_unit, present, draws[block])
        yield complete(1.0 - agree / np.maximum(shared, 1), measured)


# ---------- the tree ----------
def neighbor_joining(D: np.ndarray) -> tuple[list[int], list[float]]:
    """Saitou & Nei's NJ. Returns (parent, branch length) per node.

    Leaves are 0..n-1, internal nodes follow, and the last node (three neighbours) has parent -1.
    A negative length is set to zero and its sibling keeps the pair's distance."""
    n = D.shape[0]
    parent, length = [-1] * (2 * n - 2), [0.0] * (2 * n - 2)
    D, ids, new = D.astype(float).copy(), list(range(n)), n

    def attach(node: int, to: int, value: float) -> None:
        parent[node], length[node] = to, max(0.0, float(value))

    while len(ids) > 3:
        m = len(ids)
        r = D.sum(1)
        Q = np.round((m - 2) * D - r[:, None] - r[None, :], 9)   # rounding makes ties exact
        Q[np.tril_indices(m)] = np.inf
        i, j = divmod(int(Q.argmin()), m)
        li = min(max(D[i, j] / 2 + (r[i] - r[j]) / (2 * (m - 2)), 0.0), D[i, j])
        attach(ids[i], new, li)
        attach(ids[j], new, D[i, j] - li)
        row = (D[i] + D[j] - D[i, j]) / 2
        row[i] = 0.0
        D[i], D[:, i], ids[i] = row, row, new
        D = np.delete(np.delete(D, j, 0), j, 1)
        ids.pop(j)
        new += 1
    a, b, c = D[0, 1], D[0, 2], D[1, 2]
    for node, value in zip(ids, ((a + b - c) / 2, (a + c - b) / 2, (b + c - a) / 2)):
        attach(node, new, value)
    return parent, length


def splits(parent: list[int]) -> dict[int, int]:
    """Internal node -> its split of the leaves, as a bit mask that leaves out leaf 0."""
    n = (len(parent) + 2) // 2
    below = [1 << i if i < n else 0 for i in range(len(parent))]
    for node in range(len(parent) - 1):      # a parent always has a higher index than its children
        below[parent[node]] |= below[node]
    full = (1 << n) - 1
    return {v: below[v] ^ full if below[v] & 1 else below[v] for v in range(n, len(parent) - 1)}


@lru_cache(maxsize=2)
def _tree(db_path: str, _stamp: float, B: int) -> dict:
    b = genealogy.bundle(Path(db_path))
    codes = b["codes"][b["mask"]]
    places = unit_places(b["app_ids"], Path(db_path))[b["mask"]]
    parent, length = neighbor_joining(completed(b))
    count: dict[int, int] = {}
    for D in resampled(codes, places, B, load_config()["seed"]):
        for s in splits(neighbor_joining(D)[0]).values():
            count[s] = count.get(s, 0) + 1
    support = {v: round(100 * count.get(s, 0) / B) for v, s in splits(parent).items()}
    return {"witnesses": b["witnesses"], "parent": parent, "length": length, "support": support,
            "count": count, "B": B}


def tree(db_path: Path | None = None, B: int | None = None) -> dict:
    """The NJ tree with split support, computed once per store: witnesses, parent, length, support."""
    p = Path(db_path or load_config().path("collation_db"))
    return _tree(str(p), genealogy._source_mtime(p),
                 B or load_config()["stats"]["genealogy_bootstrap"])


def split_support(t: dict, members: list[str]) -> dict:
    """Is `members` exactly one side of a branch, and in what share of the resampled trees?"""
    s = sum(1 << i for i, w in enumerate(t["witnesses"]) if w in members)
    if s & 1:
        s ^= (1 << len(t["witnesses"])) - 1
    return {"exact": s in splits(t["parent"]).values(), "support": t["count"].get(s, 0) / t["B"]}


def _children(parent: list[int]) -> list[list[int]]:
    out: list[list[int]] = [[] for _ in parent]
    for v, p in enumerate(parent[:-1]):
        out[p].append(v)
    return out


# ---------- layout ----------
def _equal_angle(parent: list[int], length: np.ndarray, children: list[list[int]]) -> np.ndarray:
    """Felsenstein's equal-angle layout: each subtree gets a wedge in proportion to its leaves."""
    leaves = [0 if c else 1 for c in children]
    for v, p in enumerate(parent[:-1]):
        leaves[p] += leaves[v]
    xy = np.zeros((len(parent), 2))
    start = [0.0] * len(parent)
    for v in range(len(parent) - 1, -1, -1):
        a = start[v]
        for c in sorted(children[v], key=lambda c: (leaves[c], c)):
            wedge = 2 * math.pi * leaves[c] / leaves[-1]
            mid = a + wedge / 2
            xy[c] = xy[v] + length[c] * np.array([math.cos(mid), math.sin(mid)])
            start[c] = a
            a += wedge
    return xy


def _daylight(parent: list[int], xy: np.ndarray, children: list[list[int]], rounds: int) -> None:
    """Equal-daylight improvement in place: around each node, even out the gaps between subtrees."""
    neighbours = [c + ([p] if p >= 0 else []) for c, p in zip(children, parent)]
    n = (len(parent) + 2) // 2

    def turn(a: float) -> float:
        return (a + math.pi) % (2 * math.pi) - math.pi

    def span(v: int, first: int):
        """Nodes beyond `first` seen from v, with the angles their outline covers."""
        x0, y0 = xy[v]
        base = math.atan2(xy[first][1] - y0, xy[first][0] - x0)
        lo = hi = 0.0
        stack, nodes = [(first, v, base, 0.0)], []
        while stack:
            node, came, angle, total = stack.pop()
            nodes.append(node)
            lo, hi = min(lo, total), max(hi, total)
            for nb in neighbours[node]:
                if nb != came:
                    a = math.atan2(xy[nb][1] - y0, xy[nb][0] - x0)
                    stack.append((nb, node, a, total + turn(a - angle)))
        return base, lo, hi, nodes

    for _ in range(rounds):
        for v in range(len(parent) - 1, n - 1, -1):
            seen = [span(v, nb) for nb in neighbours[v]]
            fixed = seen.pop()                                  # the parent side stays in place
            gap = (2 * math.pi - sum(s[2] - s[1] for s in [*seen, fixed])) / (len(seen) + 1)
            if gap <= 0:
                continue
            edge = fixed[0] + fixed[2]
            for base, lo, hi, nodes in sorted(
                    seen, key=lambda s: (s[0] + s[1] - edge) % (2 * math.pi)):
                angle = edge + gap - (base + lo)
                c, s = math.cos(angle), math.sin(angle)
                xy[nodes] = (xy[nodes] - xy[v]) @ np.array([[c, s], [-s, c]]) + xy[v]
                edge += gap + hi - lo


def tree_layout(db_path: Path | None = None, B: int | None = None) -> dict:
    """The tree ready to draw: one line per node to its parent, coordinates within [0, 1000].

    {"nodes": [{id, parent, length, x, y, ga | support}], "scale": drawing units per 0.1 of distance,
    "note"}. `parent` is null for the arbitrary starting node, `support` a percentage or null."""
    t = tree(db_path, B)
    parent, children = t["parent"], _children(t["parent"])
    length = np.array(t["length"])
    xy = _equal_angle(parent, np.maximum(length, 1e-4), children)   # no two nodes may coincide
    _daylight(parent, xy, children, load_config()["genealogy"]["daylight_rounds"])
    size = np.ptp(xy, axis=0)
    unit = 1000 / size.max()
    xy = (xy - xy.min(0)) * unit + (1000 - size * unit) / 2
    nodes = []
    for v, p in enumerate(parent):
        node = {"id": v, "parent": p if p >= 0 else None, "length": round(float(length[v]), 4),
                "x": round(float(xy[v, 0]), 1), "y": round(float(xy[v, 1]), 1)}
        if children[v]:
            node["support"] = t["support"].get(v)
        else:
            node["ga"] = t["witnesses"][v]
        nodes.append(node)
    return {"note": NOTE, "scale": round(float(unit) / 10, 1), "nodes": nodes}


# ---------- files ----------
def _out(path: Path | None, name: str) -> Path:
    path = path or load_config().path("reports") / "genealogy" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _taxon(ga: str) -> str:
    """NEXUS forbids taxon names made of digits only, so numbers get the prefix GA_."""
    return ga if ga[0].isalpha() else f"GA_{ga}"


def export_tree_json(path: Path | None = None, db_path: Path | None = None,
                     B: int | None = None) -> Path:
    path = _out(path, "witness_tree.json")
    path.write_text(json.dumps(tree_layout(db_path, B), separators=(",", ":")) + "\n",
                    encoding="utf-8")
    return path


def export_newick(path: Path | None = None, db_path: Path | None = None,
                  B: int | None = None) -> Path:
    t = tree(db_path, B)
    children = _children(t["parent"])

    def write(v: int) -> str:
        if not children[v]:
            return f"{t['witnesses'][v]}:{t['length'][v]:.5f}"
        inner = "(" + ",".join(write(c) for c in children[v]) + ")"
        return inner if v not in t["support"] else f"{inner}{t['support'][v]}:{t['length'][v]:.5f}"

    path = _out(path, "john_witnesses_nj.nwk")
    path.write_text(write(len(children) - 1) + ";\n", encoding="utf-8")
    return path


def export_nexus(path: Path | None = None, db_path: Path | None = None) -> Path:
    """Distances NEXUS, unmeasured pairs estimated (see `complete`) and counted in a comment."""
    b = genealogy.bundle(db_path)
    names = [_taxon(w) for w in b["witnesses"]]
    m = load_config()["genealogy"]["min_overlap"]
    missing = int(np.triu(b["overlap"] < m, 1).sum())
    lines = ["#NEXUS",
             f"[Distance = 1 - agreement at contested places. {missing} pairs share fewer than {m} "
             "such places; their distances are estimated from the closest relatives.]",
             "BEGIN taxa;", f"  DIMENSIONS ntax={len(names)};",
             "  TAXLABELS " + " ".join(names) + ";", "END;", "",
             "BEGIN distances;", "  FORMAT triangle=both diagonal labels;", "  MATRIX"]
    lines += [f"  {name} " + " ".join(f"{d:.4f}" for d in row)
              for name, row in zip(names, completed(b))]
    path = _out(path, "john_witnesses.nex")
    path.write_text("\n".join([*lines, "  ;", "END;", ""]), encoding="utf-8")
    return path


def export_character_nexus(path: Path | None = None, db_path: Path | None = None) -> Path:
    """Character NEXUS: contested units as characters, reading groups as states, '?' where absent.

    Spelling forms of one reading share a state. A unit with more readings than there are symbols
    keeps the commonest ones; the rest become '?', and a comment in the file counts them."""
    b = genealogy.bundle(db_path)
    names = [_taxon(w) for w in b["witnesses"]]
    columns, n_states, dropped = [], 0, 0
    for unit in b["codes"][b["mask"]]:
        present, n = np.unique(unit[unit >= 0], return_counts=True)
        kept = np.sort(present[np.argsort(-n, kind="stable")[:len(_SYMBOLS)]])
        dropped += int((~np.isin(unit[unit >= 0], kept)).sum())
        n_states = max(n_states, kept.size)
        state = {int(c): _SYMBOLS[k] for k, c in enumerate(kept)}
        columns.append([state.get(int(c), "?") for c in unit])
    width = max(map(len, names))
    body = "\n".join(f"  {name.ljust(width)}  {''.join(row)}"
                     for name, row in zip(names, zip(*columns)))
    path = _out(path, "john_witnesses_characters.nex")
    path.write_text(
        f"#NEXUS\n[{dropped} rare readings beyond {len(_SYMBOLS)} states in a unit are written "
        f"as missing.]\n\nBEGIN data;\n  DIMENSIONS ntax={len(names)} nchar={len(columns)};\n"
        f'  FORMAT datatype=Standard symbols="{_SYMBOLS[:n_states]}" gap=- missing=?;\n'
        f"  MATRIX\n{body}\n  ;\nEND;\n", encoding="utf-8")
    return path


def build(db_path: Path | None = None, B: int | None = None) -> dict[str, Path]:
    """Write all four files."""
    return {"tree_json": export_tree_json(db_path=db_path, B=B),
            "newick": export_newick(db_path=db_path, B=B),
            "distances": export_nexus(db_path=db_path),
            "characters": export_character_nexus(db_path=db_path)}


def main() -> None:
    for name, path in build().items():
        print(f"{name}: {path}")


if __name__ == "__main__":
    main()
