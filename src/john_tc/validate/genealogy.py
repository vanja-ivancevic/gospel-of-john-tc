"""Checks on the witness groups before anything is counted by group.

All of them read one matrix, the agreement of the manuscripts at contested places, so they are
complementary views of the same evidence. The gates:

  clade_support   Family 1 (13 members) and Family 13 are exact clades in enough resampled trees
  silhouette      the members of every voting group are nearer to each other than to other groups
  median_ari      flat cuts of the tree match the published labels, over a fixed range of cuts
  anchors         manuscripts of undisputed character carry a label that fits (deployed labels)
  no_fragments    every voter has measured distances to most other witnesses (deployed labels)

A negative control repeats the first three on partly scrambled readings, where at least one must fail.
"""
from __future__ import annotations

import math
from collections import Counter
from itertools import groupby
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from john_tc.config import load_config
from john_tc.metrics import genealogy, phylogeny
from john_tc.metrics.families import assign_families, byzantine_bundle
from john_tc.metrics.family_lists import (
    ALEXANDRIAN_CORE, CLADE_BENCHMARK, CLEARLY_BYZANTINE, F1_APPARATUS_ONLY, F1_NON_VOTING,
    F1_SUBGROUPS, NOT_BYZANTINE, OFFICIAL_F1, OFFICIAL_F13, WELSBY_F1_JOHN)

GROUP_NAMES = {"f1": "Family 1", "f13": "Family 13", "Byz": "Byzantine",
               "Alexandrian": "Alexandrian"}
KNOWN_PAIRS = [("P75", "03"), ("1", "1582"), ("13", "826")]


# ---------- partition agreement ----------
def adjusted_rand_index(true: list, pred: list) -> float:
    def pairs(labels) -> int:
        return sum(math.comb(v, 2) for v in Counter(labels).values())

    a, b, c = pairs(true), pairs(pred), pairs(zip(true, pred))
    total = math.comb(len(true), 2)
    exp = a * b / total if total else 0
    mx = (a + b) / 2
    return (c - exp) / (mx - exp) if (mx - exp) else 1.0


def v_measure(true: list, pred: list) -> float:
    n = len(true)

    def ent(labels) -> float:
        return -sum(v / n * math.log(v / n) for v in Counter(labels).values())

    ht, hp, joint = ent(true), ent(pred), ent(zip(true, pred))
    h = 1 - (joint - hp) / ht if ht else 1.0
    c = 1 - (joint - ht) / hp if hp else 1.0
    return max(0.0, 2 * h * c / (h + c)) if h + c > 1e-12 else 0.0


# ---------- checks on a distance matrix ----------
def silhouettes(witnesses: list[str], dist: np.ndarray, measured: np.ndarray,
                groups: dict[str, str], visitors: dict[str, str] | None = None) -> pd.DataFrame:
    """Silhouette per witness, averaging measured pairs only.

    `groups` maps the members to their groups. `visitors` are scored as if they belonged to a group
    without counting as members of it. nan where a witness has no measured pair in its own group."""
    names = sorted(set(groups.values()))
    member = np.array([[groups.get(w) == g for g in names] for w in witnesses], dtype=float)
    M = (measured & ~np.eye(len(witnesses), dtype=bool)).astype(float)
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = ((dist * M) @ member) / (M @ member)
    rows = []
    for i, w in enumerate(witnesses):
        g = groups.get(w) or (visitors or {}).get(w)
        if g is None:
            continue
        own = mean[i, names.index(g)]
        other = {n: mean[i, k] for k, n in enumerate(names) if n != g and not np.isnan(mean[i, k])}
        nearest = min(other, key=lambda n: (other[n], n)) if other else None
        s = (other[nearest] - own) / max(own, other[nearest]) if nearest else np.nan
        rows.append(dict(ga=w, group=g, member=w in groups, silhouette=s, nearest_other=nearest))
    return pd.DataFrame(rows)


def silhouette_by_group(per_member: pd.DataFrame) -> dict[str, dict]:
    d = per_member[per_member.member].dropna(subset=["silhouette"])
    return {g: {"n": len(x), "mean": float(x.silhouette.mean()), "min": float(x.silhouette.min()),
                "negative": sorted(x.ga[x.silhouette < 0])} for g, x in d.groupby("group")}


def clade_support(witnesses: list[str], codes: np.ndarray, places: np.ndarray,
                  families: dict[str, list[str]], B: int, seed: int) -> dict[str, dict]:
    """Average-linkage trees on resampled verses: how often is each family an exact clade?

    `compact` is the share of replicates in which the smallest clade holding the family covers at
    most genealogy.clade_compactness of all witnesses, members or not."""
    limit = load_config()["genealogy"]["clade_compactness"] * len(witnesses)
    size: dict[str, list[int]] = {f: [] for f in families}
    for D in phylogeny.resampled(codes, places, B, seed):
        Z = genealogy.linkage_tree(D)
        for f, members in families.items():
            size[f].append(len(genealogy.smallest_clade(witnesses, Z, members)))
    n = {f: sum(m in witnesses for m in members) for f, members in families.items()}
    return {f: {"n": n[f], "exact": float(np.mean([x == n[f] for x in s])),
                "compact": float(np.mean([x <= limit for x in s]))} for f, s in size.items()}


def ari_curve(witnesses: list[str], dist: np.ndarray, labels: dict[str, str]) -> list[dict]:
    """ARI and V-measure against `labels` at every flat cut in genealogy.k_range."""
    lo, hi = load_config()["genealogy"]["k_range"]
    Z = genealogy.linkage_tree(dist)
    known = [w for w in witnesses if w in labels]
    true = [labels[w] for w in known]
    out = []
    for k in range(lo, hi + 1):
        pred = genealogy.cut(witnesses, Z, k)[known].tolist()
        out.append(dict(k=k, ari=adjusted_rand_index(true, pred), v=v_measure(true, pred)))
    return out


def reference_labels(meta: pd.DataFrame, strict: bool = True) -> dict[str, str]:
    """Labels from published lists, our early list, and the Byzantine bundle.

    Bundle membership means "chosen for the Byzantine collation", so `strict` keeps a bundle member
    as a Byzantine reference only if it sides with the consensus of the OTHER members at
    families.byz_min of the diagnostic places."""
    byz_min = load_config()["families"]["byz_min"]
    bundle = byzantine_bundle()
    out = {}
    for r in meta.itertuples(index=False):
        if r.base_ga in OFFICIAL_F1:
            out[r.base_ga] = "f1"
        elif r.base_ga in OFFICIAL_F13:
            out[r.base_ga] = "f13"
        elif r.base_ga in ALEXANDRIAN_CORE:
            out[r.base_ga] = "Alexandrian"
        elif r.base_ga in bundle and (not strict or r.byz_agree >= byz_min):
            out[r.base_ga] = "Byz"
    return out


def evaluate(witnesses: list[str], codes: np.ndarray, places: np.ndarray, meta: pd.DataFrame,
             B: int, seed: int) -> dict:
    """The three checks that depend on the readings. `codes` holds the contested units only."""
    g = load_config()["genealogy"]
    raw, overlap = genealogy.coherence_with_overlap(witnesses, codes)
    measured = overlap >= g["min_overlap"]
    dist = phylogeny.complete(raw, measured)
    here = meta[meta.base_ga.isin(witnesses)]
    voters = dict(zip(here.base_ga[here.votes], here.family[here.votes]))
    visitors = {w: "f1" for w in F1_NON_VOTING} | {
        w: "Byz" for w in here.base_ga[here.family == "mixed"] if w in byzantine_bundle()}
    per_member = silhouettes(witnesses, raw, measured, voters, visitors)
    by_group = silhouette_by_group(per_member)
    support = clade_support(witnesses, codes, places, CLADE_BENCHMARK, B, seed)
    curve = ari_curve(witnesses, dist, reference_labels(meta))
    median = float(np.median([c["ari"] for c in curve]))
    need = g["gates"]
    gates = {
        "clade_support": all(s["exact"] >= need["clade_support"] for s in support.values()),
        "silhouette": set(by_group) == set(load_config()["metrics"]["voting_groups"]) and all(
            s["mean"] >= need["silhouette"]
            and len(s["negative"]) <= need["max_negative"] * s["n"] for s in by_group.values()),
        "median_ari": median >= need["median_ari"],
    }
    return {"dist": dist, "measured": measured, "per_member": per_member,
            "silhouette": by_group, "clade_support": support, "ari_curve": curve,
            "median_ari": median, "gates": gates}


def scramble(codes: np.ndarray, share: float, seed: int) -> np.ndarray:
    """Replace a random share of all readings by the reading of a random witness in the same unit."""
    rng = np.random.default_rng(seed)
    out = codes.copy()
    for row in out:
        here = np.flatnonzero(row >= 0)
        hit = here[rng.random(here.size) < share]
        row[hit] = rng.choice(row[here], hit.size)
    return out


# ---------- checks on the deployed labels ----------
def anchor_labels(meta: pd.DataFrame) -> dict:
    fam = dict(zip(meta.base_ga, meta.family))
    wrong = ([w for w in NOT_BYZANTINE if fam.get(w) in (None, "Byz")]
             + [w for w in CLEARLY_BYZANTINE if fam.get(w) != "Byz"])
    return {"labels": {w: fam.get(w) for w in NOT_BYZANTINE + CLEARLY_BYZANTINE}, "wrong": wrong}


def fragment_votes(meta: pd.DataFrame, witnesses: list[str], measured: np.ndarray) -> list[str]:
    """Voting witnesses whose distance to half or more of the others was never measured."""
    share = (measured.sum(1) - 1) / (len(witnesses) - 1)
    sound = {w for w, s in zip(witnesses, share) if s > 0.5}
    return sorted(set(meta.base_ga[meta.votes]) - sound)


def label_sensitivity(db_path: Path | None, witnesses: list[str], dist: np.ndarray,
                      measured: np.ndarray, deployed: pd.DataFrame) -> list[dict]:
    """The labels again at other values of families.byz_min."""
    rows = []
    for x in load_config()["genealogy"]["sensitivity"]["byz_min"]:
        same = x == load_config()["families"]["byz_min"]
        m = deployed if same else assign_families(db_path, byz_min=x)
        voters = dict(zip(m.base_ga[m.votes], m.family[m.votes]))
        s = silhouette_by_group(silhouettes(witnesses, dist, measured, voters))["Byz"]
        changed = m.set_index("base_ga").family != deployed.set_index("base_ga").family
        rows.append(dict(byz_min=x, byz=int((m.family == "Byz").sum()),
                         mixed=int((m.family == "mixed").sum()), changed=int(changed.sum()),
                         byz_silhouette=s["mean"], byz_negative=len(s["negative"]),
                         anchors_wrong=anchor_labels(m)["wrong"]))
    return rows


def clade_sensitivity(db_path: Path | None = None) -> list[dict]:
    """Exact clades again under other definitions of a contested unit and a measured pair."""
    sens = load_config()["genealogy"]["sensitivity"]
    wits, codes = genealogy.reading_matrix(db_path)
    rows = []
    for modal in sens["max_modal"]:
        contested = codes[genealogy.informative_mask(codes, max_modal=modal)]
        for need in sens["min_overlap"]:
            _, overlap = genealogy.coherence_with_overlap(wits, contested, need)
            keep = genealogy.connected(overlap, need)
            sub = [w for w, k in zip(wits, keep) if k]
            dist, overlap = genealogy.coherence_with_overlap(sub, contested[:, keep], need)
            Z = genealogy.linkage_tree(phylogeny.complete(dist, overlap >= need))
            tests = genealogy.clade_tests(sub, Z)
            rows.append(dict(max_modal=modal, min_overlap=need, units=len(contested),
                             witnesses=len(sub), **{f: t["exact"] for f, t in tests.items()}))
    return rows


# ---------- descriptions ----------
def cluster_table(witnesses: list[str], dist: np.ndarray, meta: pd.DataFrame) -> list[dict]:
    """The flat cut at genealogy.k_shown, largest cluster first."""
    k = load_config()["genealogy"]["k_shown"]
    cl = genealogy.cut(witnesses, genealogy.linkage_tree(dist), k)
    info = meta.set_index("base_ga")
    rows = [dict(members=sorted(x.index), labels=info.family[x.index].value_counts().to_dict(),
                 byz_agree=float(info.byz_agree[x.index].mean()))
            for _, x in cl.groupby(cl)]
    return sorted(rows, key=lambda r: (-len(r["members"]), r["members"]))


def block_mixture(b: dict, places: np.ndarray, B: int, seed: int) -> list[dict]:
    """Agreement of a block-mixed witness with 03, P75 and 05 inside and after its other stretch.

    Raw agreement moves with the kind of variants a stretch contains, so each figure is set against
    a baseline: the mean agreement of the other early witnesses with the same partner in the same
    stretch. `shift` is the change of that difference, with a verse-bootstrap interval."""
    need = load_config()["genealogy"]["min_overlap"]
    codes, wits = b["codes"][b["mask"]], b["witnesses"]
    at = [tuple(p) for p in places]
    out = []
    for block in load_config()["families"]["block_mixture"]:
        ga, lo, hi = block["ga"], tuple(block["from"]), tuple(block["to"])
        early = [w for w in ALEXANDRIAN_CORE if w in wits and w != ga]
        cols = [ga, *early, "05"]
        sub = codes[:, [wits.index(w) for w in cols]]
        X, row_unit = phylogeny.one_hot(sub)
        present = (sub >= 0).astype(np.float32)
        verses, verse_of = np.unique(places, axis=0, return_inverse=True)
        verse_of = verse_of.reshape(-1)
        inside = np.array([lo <= p <= hi for p in at])
        after = np.array([p > hi for p in at])

        def rates(w: np.ndarray):
            agree, shared = phylogeny.pair_counts(X, row_unit, present, w)
            return agree / np.maximum(shared, 1), shared

        rng = np.random.default_rng(seed)
        boot = []
        for _ in range(B):
            d = np.bincount(rng.integers(0, len(verses), len(verses)), minlength=len(verses))
            boot.append((rates(d[verse_of] * inside)[0], rates(d[verse_of] * after)[0]))
        (r_in, n_in), (r_after, n_after) = rates(inside), rates(after)
        for partner in ("03", "P75", "05"):
            j = cols.index(partner)
            base = [i for i, c in enumerate(cols) if c in early and c != partner
                    and min(n_in[i, j], n_after[i, j]) >= need]

            def excess(rate: np.ndarray) -> float:
                return float(rate[0, j] - rate[base, j].mean())

            lo_hi = np.percentile([excess(y) - excess(x) for x, y in boot], [2.5, 97.5])
            out.append({
                "ga": ga, "partner": partner, "from": lo, "to": hi,
                "baseline_witnesses": [cols[i] for i in base],
                **{name: {"agree": float(rate[0, j]), "baseline": float(rate[base, j].mean()),
                          "n": int(n[0, j])}
                   for name, rate, n in (("inside", r_in, n_in), ("after", r_after, n_after))},
                "shift": excess(r_after) - excess(r_in), "ci": [float(q) for q in lo_hi]})
    return out


def weighted_check(b: dict, dist: np.ndarray, measured: np.ndarray) -> dict:
    """The clades again when differing readings count as partly agreeing, by similar wording."""
    texts = [t for t, k in zip(b["unit_texts"], b["mask"]) if k]
    raw, _ = genealogy.coherence_distance_weighted(b["witnesses"], b["codes"][b["mask"]], texts)
    i, j = np.nonzero(np.triu(measured, 1))
    tests = genealogy.clade_tests(
        b["witnesses"], genealogy.linkage_tree(phylogeny.complete(raw, measured)))
    return {"r": float(np.corrcoef(dist[i, j], raw[i, j])[0, 1]),
            "exact": {f: t["exact"] for f, t in tests.items()}}


def spelling_check(db_path: Path | None, b: dict, dist: np.ndarray, measured: np.ndarray) -> dict:
    """The distances again with every spelling form counted as a reading of its own."""
    con = duckdb.connect(str(db_path or load_config().path("collation_db")), read_only=True)
    df = con.execute("""SELECT app_id, base_ga, reading_id FROM pick JOIN units USING (app_id)
                        WHERE status='text' AND NOT is_overlay""").df()
    con.close()
    df["code"] = df.groupby("app_id").reading_id.rank(method="dense").astype(int)
    codes = (df.pivot(index="app_id", columns="base_ga", values="code")
             .reindex(index=b["app_ids"], columns=b["witnesses"]).fillna(-1).to_numpy(np.int32))
    codes = codes[genealogy.informative_mask(codes)]
    raw, _ = genealogy.coherence_with_overlap(b["witnesses"], codes)
    i, j = np.nonzero(np.triu(measured, 1))
    return {"units": len(codes), "r": float(np.corrcoef(dist[i, j], raw[i, j])[0, 1])}


def cut_stability(witnesses: list[str], dist: np.ndarray) -> list[dict]:
    """ARI between the cut at genealogy.k_shown and every other cut in k_range, all witnesses."""
    g = load_config()["genealogy"]
    Z = genealogy.linkage_tree(dist)
    shown = genealogy.cut(witnesses, Z, g["k_shown"]).tolist()
    return [{"k": k, "ari": adjusted_rand_index(shown, genealogy.cut(witnesses, Z, k).tolist())}
            for k in range(g["k_range"][0], g["k_range"][1] + 1)]


def imputation_error(dist: np.ndarray, measured: np.ndarray, seed: int) -> dict:
    """Hide genealogy.impute_check measured pairs, estimate them, compare."""
    n = load_config()["genealogy"]["impute_check"]
    i, j = np.nonzero(np.triu(measured, 1))
    s = np.random.default_rng(seed).choice(i.size, min(n, i.size // 10), replace=False)
    hidden = measured.copy()
    hidden[i[s], j[s]] = hidden[j[s], i[s]] = False
    e = phylogeny.complete(dist, hidden)[i[s], j[s]] - dist[i[s], j[s]]
    return {"n": len(s), "mean_abs": float(np.abs(e).mean()), "bias": float(e.mean())}


# ---------- all of it ----------
def run(B: int | None = None, db_path: Path | None = None) -> dict:
    cfg = load_config()
    g, seed = cfg["genealogy"], cfg["seed"]
    B = B or cfg["stats"]["genealogy_bootstrap"]
    b = genealogy.bundle(db_path)
    wits, codes = b["witnesses"], b["codes"][b["mask"]]
    places = phylogeny.unit_places(b["app_ids"], db_path)[b["mask"]]
    con = duckdb.connect(str(db_path or cfg.path("collation_db")), read_only=True)
    meta = con.execute("SELECT * FROM witness_metadata ORDER BY base_ga").df()
    con.close()

    ev = evaluate(wits, codes, places, meta, B, seed)
    dist, measured = ev.pop("dist"), ev.pop("measured")
    anchors = anchor_labels(meta)
    fragment = fragment_votes(meta, wits, measured)
    gates = ev.pop("gates") | {"anchors": not anchors["wrong"], "no_fragments": not fragment}

    scrambled = scramble(codes, g["negative_control"], seed)
    noisy = evaluate(wits, scrambled, places, meta, B, seed)
    unmeasured = np.triu(~measured, 1)
    per_witness = pd.Series((~measured).sum(1), index=wits)
    all_f1 = [w for w in OFFICIAL_F1 if w in wits]
    Z = genealogy.linkage_tree(dist)
    near = genealogy.nearest(db_path, n=3)
    nj = phylogeny.tree(db_path)
    loose = reference_labels(meta, strict=False)
    strict = reference_labels(meta)
    return {
        "passed": all(gates.values()), "gates": gates, "B": B,
        "n_witnesses": len(wits), "n_units": len(codes), "n_reference": sum(w in strict for w in wits),
        "fragments": b["fragments"], "labels": meta.family.value_counts().to_dict(),
        "voting": int(meta.votes.sum()),
        "median_agreement": genealogy.median_pairwise_agreement(db_path),
        "unmeasured_pairs": int(unmeasured.sum()), "n_pairs": math.comb(len(wits), 2),
        "unmeasured_by_witness": per_witness[per_witness > 0].sort_values(
            ascending=False, kind="stable").to_dict(),
        "imputation": imputation_error(dist, measured, seed),
        **ev,
        "clades": genealogy.clade_tests(wits, Z),
        "f1_all_listed": {"n": len(all_f1), "clade": len(genealogy.smallest_clade(wits, Z, all_f1))},
        "nj_support": {"B": nj["B"], **{f: phylogeny.split_support(nj, m)
                                        for f, m in CLADE_BENCHMARK.items()}},
        "bundle_excluded": sorted(set(loose) - set(strict)),
        "median_ari_loose": float(np.median([c["ari"] for c in ari_curve(wits, dist, loose)])),
        "clusters": cluster_table(wits, dist, meta), "cut_stability": cut_stability(wits, dist),
        "known_pairs": [dict(pair=(x, y), nearest=near[x]) for x, y in KNOWN_PAIRS],
        "anchors": anchors, "fragment_votes": fragment,
        "label_sensitivity": label_sensitivity(db_path, wits, dist, measured, meta),
        "clade_sensitivity": clade_sensitivity(db_path),
        "block_mixture": block_mixture(b, places, g["block_bootstrap"], seed),
        "weighted": weighted_check(b, dist, measured),
        "spelling": spelling_check(db_path, b, dist, measured),
        "negative_control": {
            "share": g["negative_control"], "gates": noisy["gates"],
            "changed": float((scrambled != codes).sum() / (codes >= 0).sum()),
            "detected": not all(noisy["gates"].values()), "median_ari": noisy["median_ari"],
            "silhouette": {k: v["mean"] for k, v in noisy["silhouette"].items()},
            "clade_support": {k: v["exact"] for k, v in noisy["clade_support"].items()}},
    }


# ---------- report ----------
def _names(items) -> str:
    return ", ".join(items) or "none"


def _counts(labels: dict[str, int]) -> str:
    return ", ".join(f"{GROUP_NAMES.get(k, k)} {v}" for k, v in labels.items())


def _runs(curve: list[dict]) -> list[str]:
    """Table rows of the ARI curve, neighbouring cuts with equal values on one line."""
    out = []
    for (ari, v), run_ in groupby(curve, key=lambda c: (f"{c['ari']:.3f}", f"{c['v']:.3f}")):
        ks = [c["k"] for c in run_]
        out.append(f"| {ks[0]}{f' to {ks[-1]}' if len(ks) > 1 else ''} | {ari} | {v} |")
    return out


def _verdict(ok: bool) -> str:
    return "pass" if ok else "FAIL"


def _shift(row: dict) -> str:
    lo, hi = row["ci"]
    if lo > 0:
        return "rises"
    return "falls" if hi < 0 else "shows no clear change"


def _shift_sentences(rows: list[dict]) -> list[str]:
    out = []
    for r in rows:
        verse = f"{r['to'][0]}:{r['to'][1]}"
        out.append(
            f"After {verse}, the agreement of {r['ga']} with {r['partner']}, relative to the other "
            f"early witnesses, {_shift(r)} ({100 * r['shift']:+.1f} points, 95% interval "
            f"{100 * r['ci'][0]:+.1f} to {100 * r['ci'][1]:+.1f}).")
    return out


def summary_lines(res: dict) -> list[str]:
    sup, sil, nc = res["clade_support"], res["silhouette"], res["negative_control"]
    failed = [g for g, ok in res["gates"].items() if not ok]
    out = [
        ("All checks on the groups pass." if res["passed"]
         else f"Checks on the groups that fail: {_names(failed)}.")
        + f" {res['voting']} manuscripts vote in a group.",
        "Exact clade in resampled trees: " + "; ".join(
            f"{GROUP_NAMES[f]} ({s['n']} members) {s['exact']:.0%}" for f, s in sup.items())
        + f" of {res['B']} verse resamples.",
        "Mean silhouette of the voting groups: " + ", ".join(
            f"{GROUP_NAMES[g]} {s['mean']:.2f}" for g, s in sil.items())
        + f". Median adjusted Rand index against the published labels: {res['median_ari']:.2f}.",
        *_shift_sentences([r for r in res["block_mixture"] if r["partner"] in ("03", "05")]),
        f"Negative control: with {nc['share']:.0%} of the readings redrawn at random within their "
        f"place ({nc['changed']:.0%} altered), "
        + ("the checks fail, as they should." if nc["detected"]
           else "the checks still pass, so they are too weak."),
    ]
    return out


def write_report(result: dict | None = None, path: Path | None = None) -> Path:
    res = result if result is not None else run()
    cfg = load_config()
    g, need = cfg["genealogy"], cfg["genealogy"]["gates"]
    path = path or cfg.path("reports") / "genealogy" / "VALIDATION.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    sup, sil, nc = res["clade_support"], res["silhouette"], res["negative_control"]
    pm = res["per_member"]
    meaning = {
        "clade_support": f"Family 1 and Family 13 exact in at least {need['clade_support']:.0%} of "
                         "resampled trees",
        "silhouette": f"every voting group has mean silhouette of at least {need['silhouette']} and "
                      f"at most {need['max_negative']:.0%} negative members",
        "median_ari": f"median adjusted Rand index of at least {need['median_ari']}",
        "anchors": f"{_names(NOT_BYZANTINE)} are not labelled Byzantine; "
                   f"{_names(CLEARLY_BYZANTINE)} are",
        "no_fragments": "every voting manuscript has measured distances to most others",
    }
    L = ["# Validation of the manuscript groups", "",
         f"**Overall: {'PASSED' if res['passed'] else 'FAILED'}**", "",
         "| check | requirement | result |", "|--|--|--|"]
    L += [f"| {k} | {meaning[k]} | {_verdict(ok)} |" for k, ok in res["gates"].items()]
    L += ["",
          "All checks read one matrix of agreements, so they support each other less than separate "
          "sources would. The Family 1 and Family 13 labels come from published lists, and the "
          "checks ask whether this collation recovers those lists.",
          "", "## 1. Evidence", "",
          f"Agreement is measured at {res['n_units']} contested places (at least "
          f"{g['min_extant']} manuscripts extant, commonest reading below {g['max_modal']:.0%}). "
          f"{res['n_witnesses']} manuscripts share enough of them to be compared; the median pair "
          f"agrees at {res['median_agreement']:.1%}. Places where nearly all agree are left out, so "
          "these figures are lower than the agreements usually quoted for whole texts. Spelling "
          "forms of one reading count as agreement.", "",
          f"Too fragmentary to compare, although above {g['min_units']} units: "
          f"{_names(res['fragments'])}.", "",
          f"{res['unmeasured_pairs']} of {res['n_pairs']} pairs share fewer than {g['min_overlap']} "
          "contested places. Silhouettes leave them out. The trees need a value for every pair, so "
          f"there each is estimated from the {g['impute_neighbours']} closest relatives on either "
          f"side. Hiding {res['imputation']['n']} measured pairs and estimating them in the same way "
          f"gives a mean absolute error of {res['imputation']['mean_abs']:.3f} "
          f"(bias {res['imputation']['bias']:+.3f}). Manuscripts with ten or more unmeasured pairs: "
          + _names(f"{w} ({n})" for w, n in res["unmeasured_by_witness"].items() if n >= 10) + ".",
          "", "## 2. Sources of the labels", "",
          f"- **Family 1**: Welsby (PhD, Birmingham, etheses 3338; ANTF 45, 2014) for "
          f"{_names(WELSBY_F1_JOHN)}; the IGNTP family apparatus for {_names(F1_APPARATUS_ONLY)}, "
          "which were not among her manuscripts and which Post (Evangelical Textual Criticism blog, "
          "2021) places with 884. "
          "Of Welsby's 17 manuscripts, 131 and 872 are left out as weak or doubtful members, and 205 is "
          "not in this collation; 2886 is the one she cites as 205abs. Subgroups: "
          + "; ".join(f"{k} {_names(v)}" for k, v in F1_SUBGROUPS.items())
          + ". Welsby (ch. 4) derives the 22-subgroup from a lost manuscript heavily corrected to "
          "the Byzantine text; it casts no vote.",
          "- **Family 13**: Perrin (PhD, Birmingham, etheses 4482; NTTSD 58, 2018).",
          f"- **Alexandrian**: our own list of standard early witnesses "
          f"({_names(ALEXANDRIAN_CORE)}), joined by manuscripts with a matching profile. No "
          "published list for John exists.",
          "- **Byzantine**: earned by profile, that is by agreement with the consensus of the IGNTP "
          "Byzantine bundle where that consensus departs from the early witnesses.",
          "- **mixed**: not clearly in one group; many are mostly Byzantine. No vote.", "",
          "Labels: " + _counts(res["labels"])
          + f". Voting: {res['voting']}.",
          "", "## 3. Silhouettes", "",
          "A positive value means that a manuscript is nearer to its own group than to any other. "
          "Measured pairs only, labels as used in the analysis. Each manuscript is scored over the "
          "whole Gospel, and so is "
          + _names(x["ga"] for x in cfg["families"]["block_mixture"])
          + ", which votes in part of it (section 7).", "",
          "| group | manuscripts | mean | lowest | negative members |", "|--|--|--|--|--|"]
    L += [f"| {GROUP_NAMES[k]} | {s['n']} | {s['mean']:.3f} | {s['min']:.3f} | "
          f"{_names(s['negative'])} |" for k, s in sil.items()]
    L += ["", "| group | manuscript | silhouette | nearest other group |", "|--|--|--|--|"]
    shown = pm[pm.member].sort_values(["group", "silhouette", "ga"])
    lowest = shown[shown.group == "Byz"].head(10)
    for r in pd.concat([shown[shown.group != "Byz"], lowest]).itertuples():
        L.append(f"| {GROUP_NAMES[r.group]} | {r.ga} | {r.silhouette:.3f} | "
                 f"{GROUP_NAMES.get(r.nearest_other, '')} |")
    L += ["", f"For the Byzantine group the {len(lowest)} lowest values are shown.", "",
          "The next table scores manuscripts that do not vote as if they belonged to the group "
          "named: the 22-subgroup of Family 1, and members of the Byzantine bundle with a mixed "
          "text.", "",
          "| group | manuscript | silhouette | nearest other group |", "|--|--|--|--|"]
    L += [f"| {GROUP_NAMES[r.group]} | {r.ga} | {r.silhouette:.3f} | "
          f"{GROUP_NAMES.get(r.nearest_other, '')} |"
          for r in pm[~pm.member].sort_values(["group", "silhouette", "ga"]).itertuples()]
    al = res["f1_all_listed"]
    L += ["", "## 4. Clade support", "",
          f"Whole verses were drawn with replacement {res['B']} times and the average-linkage tree "
          "rebuilt. `Exact` is the share of trees in which the smallest clade holding the family "
          "contains the family alone. `Compact` is the looser share in which that clade covers at "
          f"most {g['clade_compactness']:.0%} of the manuscripts. The last column is the support of "
          f"the same split in {res['nj_support']['B']} resampled Neighbor-Joining trees.", "",
          "| family | members | exact | compact | intruders in the full tree | NJ split |",
          "|--|--|--|--|--|--|"]
    L += [f"| {GROUP_NAMES[f]} | {_names(res['clades'][f]['present'])} | {s['exact']:.0%} | "
          f"{s['compact']:.0%} | {_names(res['clades'][f]['intruders'])} | "
          f"{res['nj_support'][f]['support']:.0%} |" for f, s in sup.items()]
    L += ["", f"The smallest clade holding all {al['n']} listed members of Family 1, the "
          f"22-subgroup included, has {al['clade']} manuscripts. "
          + ("The full list is a clade as well." if al["clade"] == al["n"] else
             "The full list is no clade in this collation, which is why the benchmark uses the "
             f"{sup['f1']['n']} members outside that subgroup."),
          "", "| manuscript | expected relative | nearest three (agreement) |", "|--|--|--|"]
    L += [f"| {k['pair'][0]} | {k['pair'][1]} | "
          + ", ".join(f"{n['ga']} ({n['agree']:.1%})" for n in k["nearest"]) + " |"
          for k in res["known_pairs"]]
    hit = sum(k["nearest"][0]["ga"] == k["pair"][1] for k in res["known_pairs"])
    L += ["", f"The expected relative is the nearest in {hit} of {len(res['known_pairs'])} cases."]
    ks = [c["k"] for c in res["ari_curve"]]
    L += ["", "## 5. Flat cuts against the published labels", "",
          f"Reference labels: {res['n_reference']} manuscripts from the lists in section 2 and the "
          "Byzantine bundle. A bundle member counts as a Byzantine reference only if it sides with "
          "the consensus of the other members at "
          f"{cfg['families']['byz_min']:.0%} of the diagnostic places, which leaves out "
          f"{_names(res['bundle_excluded'])}. The tree is cut into {ks[0]} to {ks[-1]} clusters; no "
          "single cut is singled out for the check.", "",
          f"Median adjusted Rand index: **{res['median_ari']:.3f}** "
          f"({res['median_ari_loose']:.3f} with every bundle member as a reference).", "",
          "| clusters | adjusted Rand index | V-measure |", "|--|--|--|"]
    L += _runs(res["ari_curve"])
    multi = [c for c in res["clusters"] if len(c["members"]) > 1]
    single = [c["members"][0] for c in res["clusters"] if len(c["members"]) == 1]
    near = [c["ari"] for c in res["cut_stability"] if 0 < abs(c["k"] - g["k_shown"]) <= 1]
    far = min(res["cut_stability"], key=lambda c: c["ari"])
    L += ["", f"The cut into {g['k_shown']} clusters, as a description. Labels do not come from it. "
          "Compared with it over all manuscripts, the neighbouring cuts have an adjusted Rand index "
          f"of at least {min(near):.2f}; the least similar cut in the range, into {far['k']} "
          f"clusters, has {far['ari']:.2f}.",
          "", "| size | labels | mean agreement with the Byzantine consensus | manuscripts |",
          "|--|--|--|--|"]
    L += [f"| {len(c['members'])} | " + _counts(c["labels"])
          + f" | {c['byz_agree']:.0%} | {_names(c['members'])} |" for c in multi]
    L += ["", f"Standing alone: {_names(single)}.",
          "", "## 6. Labels of known manuscripts and sensitivity", "",
          "Labels given: " + ", ".join(
              f"{w} {GROUP_NAMES.get(f, f)}" for w, f in res["anchors"]["labels"].items())
          + f". Out of line: {_names(res['anchors']['wrong'])}. Voting without measured distances: "
          f"{_names(res['fragment_votes'])}.", "",
          "The threshold that earns the label Byzantine:", "",
          "| threshold | Byzantine | mixed | labels changed | Byzantine silhouette | negative | "
          "known manuscripts out of line |", "|--|--|--|--|--|--|--|"]
    L += [f"| {r['byz_min']:.2f} | {r['byz']} | {r['mixed']} | {r['changed']} | "
          f"{r['byz_silhouette']:.3f} | {r['byz_negative']} | {_names(r['anchors_wrong'])} |"
          for r in res["label_sensitivity"]]
    cs = res["clade_sensitivity"]
    ok = sum(all(r[f] for f in CLADE_BENCHMARK) for r in cs)
    L += ["", "The definition of a contested place and of a measured pair. Both families are exact "
          f"clades in {ok} of {len(cs)} settings.", "",
          "| commonest reading below | shared places needed | contested places | manuscripts | "
          "Family 1 exact | Family 13 exact |", "|--|--|--|--|--|--|"]
    L += [f"| {r['max_modal']:.0%} | {r['min_overlap']} | {r['units']} | {r['witnesses']} | "
          f"{'yes' if r['f1'] else 'no'} | {'yes' if r['f13'] else 'no'} |" for r in cs]
    L += ["", "## 7. Codex Sinaiticus before and after 8:38", "",
          "Fee (NTS 15, 1968, 23-44) showed that Sinaiticus (01) follows a different text in John "
          "1:1-8:38. Raw agreement also depends on the kind of variants in a stretch, so the "
          "baseline gives the mean agreement of the other early witnesses with the same partner in "
          "the same stretch: " + "; ".join(f"with {r['partner']}, {_names(r['baseline_witnesses'])}"
                                           for r in res["block_mixture"]) + ".", "",
          "| pair | stretch | places | agreement | baseline | difference |",
          "|--|--|--|--|--|--|"]
    for r in res["block_mixture"]:
        stretch = {"inside": f"{r['from'][0]}:{r['from'][1]}-{r['to'][0]}:{r['to'][1]}",
                   "after": f"after {r['to'][0]}:{r['to'][1]}"}
        L += [f"| {r['ga']} with {r['partner']} | {stretch[k]} | {r[k]['n']} | {r[k]['agree']:.1%} | "
              f"{r[k]['baseline']:.1%} | {100 * (r[k]['agree'] - r[k]['baseline']):+.1f} |"
              for k in ("inside", "after")]
    L += ["", *[f"- {s}" for s in _shift_sentences(res["block_mixture"])],
          "", "No group vote is counted for " + "; ".join(
              "{} in {}:{}-{}:{}".format(x["ga"], *x["from"], *x["to"])
              for x in cfg["families"]["block_mixture"]) + ".",
          "", "## 8. Dependence on the division into readings", "",
          "With every spelling form counted as a reading of its own there are "
          f"{res['spelling']['units']} contested places instead of {res['n_units']}, and the "
          f"distances correlate at {res['spelling']['r']:.3f} with those used above.", "",
          "Edmondson (PhD, Birmingham 2019) points out that agreement depends on how the collation "
          "divides readings. Here two different readings agree in part, in proportion to the "
          "similarity of their wording (Levenshtein). The distances correlate at "
          f"{res['weighted']['r']:.3f} with those used above. Exact clades: "
          + ", ".join(f"{GROUP_NAMES[f]} {'yes' if v else 'no'}"
                      for f, v in res["weighted"]["exact"].items()) + ".",
          "", "## 9. Negative control", "",
          f"{nc['share']:.0%} of the readings were replaced by the reading of a random manuscript "
          f"at the same place, which alters {nc['changed']:.0%} of all readings because the "
          "replacement often reads the same. The checks that depend on the readings were repeated.", "",
          "| check | real data | scrambled |", "|--|--|--|"]
    L += [f"| exact clade, {GROUP_NAMES[f]} | {sup[f]['exact']:.0%} | {v:.0%} |"
          for f, v in nc["clade_support"].items()]
    L += [f"| mean silhouette, {GROUP_NAMES[k]} | {sil[k]['mean']:.3f} | {v:.3f} |"
          for k, v in nc["silhouette"].items()]
    L += [f"| median adjusted Rand index | {res['median_ari']:.3f} | {nc['median_ari']:.3f} |", "",
          ("The scrambled data fail: " + _names(k for k, v in nc["gates"].items() if not v) + "."
           if nc["detected"] else "The scrambled data pass every check, so the checks are too weak."),
          f"Still passing, and so no guard against noise of this size: "
          f"{_names(k for k, v in nc['gates'].items() if v)}.",
          "", "## 10. Limits", "",
          "Agreement of this kind is what the Coherence-Based Genealogical Method calls "
          "pre-genealogical coherence (Mink). It can rule relations out and says nothing about who "
          "copied whom. John's tradition is contaminated, so the trees summarise similarity and are "
          "no stemma. The matrices and the tree with bootstrap support are exported beside this "
          "report for use in SplitsTree, PAUP* or MrBayes.", ""]
    path.write_text("\n".join(L), encoding="utf-8")
    return path


def main() -> None:
    res = run()
    print(write_report(res))
    print("\n".join(summary_lines(res)))


if __name__ == "__main__":
    main()
