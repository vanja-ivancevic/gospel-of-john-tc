"""One command from the raw collation to every table, report and page of the site.

    uv run python -m john_tc.pipeline

Order: build the store, compute every result, check the gates, and only then write. A failed gate
stops the run with the published reports and site data untouched; the store itself is then rebuilt, and
`export` refuses to pair it with older results. Everything is seeded in config.yaml,
so two runs give identical files.
"""
from __future__ import annotations

import json
import time
from pathlib import Path


def _step(label: str, fn):
    t = time.perf_counter()
    print(f"[ ] {label} ...", flush=True)
    out = fn()
    print(f"[x] {label}  ({time.perf_counter() - t:.1f}s)", flush=True)
    return out


def build_store() -> dict:
    """Raw collation -> store with metrics. Returns the corpus counts."""
    from john_tc.ingest import apparatus, editions
    from john_tc.metrics import dates, diversity, families

    path = _step("collation store", apparatus.build_db)
    _step("groups", families.build)
    _step("dates", dates.enrich_metadata)
    _step("disagreement", diversity.build)
    _step("SBL edition", editions.build)
    return apparatus.summary(path)


def analyse(corpus: dict) -> dict:
    """Every result once. Reports and site are written from this and compute nothing themselves."""
    from john_tc.analysis import changes, confounds, stylometry
    from john_tc.ingest import editions
    from john_tc.metrics import corrections, dates, diversity
    from john_tc.validate import genealogy, interpolations, robustness, written

    known = _step("known phenomena and store checks", interpolations.run)
    return {
        "corpus": corpus,
        "disagreement": _step("gospel-wide values", diversity.summarize),
        "changes": _step("kinds of change", changes.run),
        "corrections": _step("corrections", lambda: corrections.summarize(corrections.corrections())),
        "editions": _step("editions compared", editions.compare),
        "five_four": _step("John 5:4 and the dates", dates.five_four_date_signal),
        "known": known, "elsewhere": known["pericope_adulterae"]["elsewhere"],
        "elsewhere_by_verse": known["pericope_adulterae"]["elsewhere_by_verse"],
        "genealogy": _step("groups tested", genealogy.run),
        "confounds": _step("what goes with disagreement", confounds.run),
        "robustness": _step("other choices", robustness.run),
        "stylometry": _step("register", stylometry.run),
        "written": _step("transcriptions against the collation", written.compare),
    }


def gates(results: dict) -> list[dict]:
    """The checks that must hold before anything is published."""
    from john_tc.config import load_config
    from john_tc.metrics.dates import five_four_passed
    from john_tc.validate import written

    k, g, f = results["known"], results["genealogy"], results["five_four"]
    pa, support = k["pericope_adulterae"], g["clade_support"]
    failed = [n for n, ok in g["gates"].items() if not ok]
    words, open_ = written.total(results["written"]), written.unexplained(results["written"])
    store, j54, maps = k["metric_checks"], k["john_5_4"], results["robustness"]
    added = maps["uncollated"]
    return [
        dict(name="John 7:53–8:11 is the passage most often left out", passed=bool(pa["passed"]),
             result=f"Its {pa['n_passage']} verses are the {pa['worst_rank']} most omitted of "
                    f"{pa['n_verses']}."),
        dict(name="Copies without John 5:4 are older than copies with it", passed=five_four_passed(f),
             result=f"Not testable: {f['skipped']}." if f.get("skipped") else
                    f"{f['n_omit']} omit it, {f['n_incl']} have it; permutation p = {f['p_value']:.2g}, "
                    "treating the copies as independent."),
        dict(name="John 5:4 is among the verses most often left out", passed=bool(j54["passed"]),
             result=f"Number {j54['rank']} of {j54['n_verses']}; it must be among the first "
                    f"{load_config()['validation']['known_max_rank']}."),
        dict(name="Family 1 and Family 13 come out of the data as published",
             passed=bool(g["passed"]),
             result=f"Each is an exact branch in {support['f1']['exact']:.0%} and "
                    f"{support['f13']['exact']:.0%} of {g['B']} resampled trees."
                    + (f" Failing: {', '.join(failed)}." if failed else "")),
        dict(name="The groups test fails on scrambled data",
             passed=bool(g["negative_control"]["detected"]),
             result=f"With {g['negative_control']['share']:.0%} of the readings redrawn at random, the "
                    "same checks reject the groups."),
        dict(name="The maps hold when a choice is changed", passed=bool(maps["all_robust"]),
             result=f"Lowest rank correlation {maps['min_spearman']:.2f} over {len(maps['maps'])} rebuilt "
                    f"versions; the limit is {maps['threshold']}."),
        dict(name="Added manuscripts are read as the collation reads its own", passed=bool(added["trusted"]),
             result=f"On {len(added['errors'])} manuscripts that the collation cites, the program differs at "
                    f"{added['error_varies']:.2%} of the places with variation, on {len(added['fragments'])} fragments at "
                    f"{added['error_fragments']:.1%}; the limit is {added['max_error']:.0%}."),
        dict(name="The counts match the source files", passed=all(c["passed"] for c in store.values()),
             result=f"{sum(c['passed'] for c in store.values())} of {len(store)} checks on the store hold."),
        dict(name="The words shown as written agree with the collation, or the page says why not",
             passed=not open_,
             result=f"Of {sum(words.values()):,} words in {len(results['written']['manuscripts'])} manuscripts, "
                    f"{words['different']} differ."
                    + (f" Without a reason: {'; '.join(open_)}." if open_ else " Each has its reason.")),
    ]


def run() -> None:
    from john_tc import report
    from john_tc.ingest.apparatus import fingerprint
    from john_tc.metrics import phylogeny
    from john_tc.site.export_data import export
    from john_tc.validate import early_copies, robustness, uncollated

    results = analyse(build_store())
    checks = gates(results)
    for c in checks:
        print(f"[{'x' if c['passed'] else '!'}] GATE {c['name']}: {c['result']}", flush=True)
    failed = [c["name"] for c in checks if not c["passed"]]
    if failed:
        raise SystemExit("GATES FAILED, nothing was written: " + "; ".join(failed))
    results["checks"] = checks
    results["store"] = fingerprint()
    results["findings"], results["more_findings"] = report.for_readers(results)
    results["uncollated"] = uncollated.for_readers(
        results["robustness"]["uncollated"], min(robustness.with_uncollated(results["robustness"]))) + " " + early_copies.for_readers(
        results["robustness"]["early_copies"])
    results["median_agreement"] = results["genealogy"]["median_agreement"]
    _step("tree and distance files", phylogeny.build)
    _step("reports", lambda: report.write_all(results))
    published = write_results(results)
    _step("site data", lambda: export(published))
    print("\nDone: reports/REPORT.md, reports/results.json, site/data/, site/downloads/, site/john/")


def write_results(results: dict) -> dict:
    """reports/results.json: the figures the site and the main report quote, for reuse elsewhere."""
    from john_tc.config import load_config

    keys = ("corpus", "disagreement", "changes", "corrections", "editions", "five_four", "elsewhere", "elsewhere_by_verse", "checks",
            "median_agreement", "store", "findings", "more_findings", "uncollated")
    out = json.loads(json.dumps({k: results[k] for k in keys}, default=float))
    path: Path = load_config().path("reports") / "results.json"
    path.write_text(json.dumps(_rounded(out), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return _rounded(out)


def _rounded(x):
    """Six significant digits: enough for any use, and the same on every platform."""
    if isinstance(x, float):
        return float(f"{x:.6g}")
    if isinstance(x, dict):
        return {k: _rounded(v) for k, v in x.items()}
    return [_rounded(v) for v in x] if isinstance(x, list) else x


if __name__ == "__main__":
    run()
