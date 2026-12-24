"""reports/REPORT.md and the short findings on the site, written from the results the pipeline computed.

Sentences whose sense depends on a result choose their wording from it. Numbers quoted from the
literature are in data/curated/literature.json, with their sources.
"""
from __future__ import annotations

import json
from pathlib import Path

import duckdb

from john_tc.config import load_config
from john_tc.ingest import source_corrections

ROWS = 12        # length of the ranked lists


def _names(items) -> str:
    items = [str(x) for x in items]
    return " and ".join(items) if len(items) < 3 else ", ".join(items[:-1]) + " and " + items[-1]


def _chapters_line(d: dict) -> str:
    def say(chapters, side):
        if not chapters:
            return f"none lies clearly {side} it"
        word = "chapter" if len(chapters) == 1 else "chapters"
        return f"{word} {_names(chapters)} lie{'s' if len(chapters) == 1 else ''} clearly {side} it"
    top = sorted(set(d["highest"]) - set(d["above"]))
    return (f"**Chapters.** Two manuscripts from different groups differ at {d['between']:.1f} places per "
            f"100 words. With {d['chapters_compared']} chapters compared at once, {say(d['above'], 'above')} "
            f"and {say(d['below'], 'below')}."
            + (f" Chapter{'' if len(top) == 1 else 's'} {_names(top)} score{'s' if len(top) == 1 else ''} highest, which comparing so many chapters "
               "can produce by chance." if top else "")
            + f" Chapter 1 stands at {d['chapter_1']:.1f} with the Prologue and at "
              f"{d['chapter_1_after_prologue']:.1f} without it.")


def _half_line(d: dict) -> str:
    return (f"**A few places carry most of it.** Half of all disagreement between groups sits in "
            f"{d['half_units']} of {d['n_units']:,} places ({100 * d['half_share']:.0f}%). At "
            f"{100 * d['n_unanimous'] / d['n_units']:.0f}% of them every manuscript has the same words, "
            "spelling aside.")


def century(year: float) -> str:
    n = int(year // 100) + 1
    return f"{n}{'th' if n % 100 in (11, 12, 13) else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _hands_line(d: dict, more: int, less: int) -> str:
    n, total = d["to_byzantine"] + d["to_alexandrian"], more + less
    if not n:
        return " The hands are undated."
    m = d["most"]
    text = (f" {n} of these {total} changes come from hands dated by the {century(d['until'])} century or "
            f"earlier, {m['to_byzantine'] + m['to_alexandrian']} of them from one corrector of {m['ga']} "
            f"({m['when']})")
    side = ("all toward the Byzantine text" if not m["to_alexandrian"] else
            "all toward the Alexandrian text" if not m["to_byzantine"] else "in both directions")
    return f"{text}, {side}. The other hands are undated or worked in the workshop that made the book."


def _corrections_line(c: dict) -> str:
    o, ratio = c["other_hands"], load_config()["metrics"]["alike_ratio"]
    more, less = o["alexandrian_to_byzantine"], o["byzantine_to_alexandrian"]
    up, down = o["rate_to_byzantine"], o["rate_to_alexandrian"]
    if not up or not down:
        return (f"**Corrections.** Hands other than the copyist’s exchanged the leading Alexandrian reading "
                f"for the Byzantine one {more} times and the reverse {less} times, too few to compare.")
    way = lambda a, b: 1 if a > ratio * b else -1 if b > ratio * a else 0               # noqa: E731
    main = way(up, down)
    where = {1: "run toward the Byzantine text", -1: "run toward the Alexandrian text", 0: "run both ways"}
    text = (f"**Corrections {where[main]}.** Hands other than the copyist’s exchanged the leading "
            f"Alexandrian reading for the Byzantine one {more} times and the reverse {less} times. That is "
            f"{100 * up:.1f}% of the Alexandrian readings in these manuscripts and {100 * down:.1f}% of the "
            f"Byzantine ones.{_hands_line(o['dated'], more, less)}")
    if main:
        key, total = ("to_byzantine", more) if main > 0 else ("to_alexandrian", less)
        order = sorted(o["each"], key=lambda ga: (-o["each"][ga][key], ga))
        k = next((n for n in range(1, len(order) + 1)
                  if 2 * sum(o["each"][ga][key] for ga in order[:n]) > total), None)
        if k:
            text += f" More than half of the {total} come from {_names(order[:k])}."
    rates = {ga: (x["rate_to_byzantine"] or 0, x["rate_to_alexandrian"] or 0) for ga, x in o["each"].items()}
    other = [f"{ga} ({100 * a:.0f}% of its Alexandrian readings changed to Byzantine, {100 * b:.0f}% of its "
             "Byzantine ones to Alexandrian)" for ga, (a, b) in rates.items() if main and way(a, b) == -main]
    alike = [ga for ga, (a, b) in rates.items() if main and way(a, b) == 0]
    return (text + (f" The balance is the reverse in {_names(other)}." if other else "")
            + (f" In {_names(alike)} the two rates are alike." if alike else ""))


def _five_four_line(f: dict) -> str:
    return (f"**John 5:4 and age.** {f['n_omit']} manuscripts leave out the angel at the pool. Half of the "
            f"dated ones were copied by the {century(f['median_omitter_date'])} century; for the "
            f"{f['n_incl']} that have the verse the middle date falls in the "
            f"{century(f['median_includer_date'])}.")


def _editions_line(e: dict) -> str:
    clear = e["p"] < load_config()["stats"]["fdr_alpha"]
    than = ("as much as elsewhere, as far as the numbers can tell" if not clear else
            f"{'more' if e['at_differences'] > e['elsewhere'] else 'less'} than usual")
    return (f"**Modern editions.** NA28 and the SBL edition print different words at {e['differ']} of "
            f"{e['compared']:,} places with variation compared. There the manuscripts "
            f"disagree {than}: the chance "
            f"that two groups differ is {100 * e['at_differences']:.0f}% there and "
            f"{100 * e['elsewhere']:.0f}% elsewhere (p = {e['p']:.2g}).")


def _omission_line(r: dict) -> str:
    found: dict[str, list[str]] = {}
    for ga, place in r["elsewhere"].items():
        found.setdefault(place, []).append(ga)
    return (f"**The woman taken in adultery.** {len(r['elsewhere'])} manuscripts that have 7:53–8:11 have it "
            "at another place: " + ", ".join(f"{len(g)} after {at}" for at, g in
                                             sorted(found.items(), key=lambda x: (-len(x[1]), x[0]))) + ".")


def findings(r: dict) -> list[str]:
    """The main findings of the report, with their test figures."""
    from john_tc.analysis import changes, confounds

    prologue = next(x for x in confounds.summary_lines(r["confounds"]) if x.startswith("**Prologue"))
    kinds = changes.summary_lines(r["changes"])
    return [kinds[2], _corrections_line(r["corrections"]), prologue, _half_line(r["disagreement"]),
            _chapters_line(r["disagreement"]), _five_four_line(r["five_four"])]


def _plain_prologue(r: dict) -> str:
    c = r["confounds"]
    d, ok = c["outcomes"]["between"]["placement"]["prologue"], c["family"][("between", "prologue")]["survives"]
    if ok and d["rank_low"] == d["n_windows"]:
        return "**Prologue (1:1–18).** The manuscript groups differ more here than in any other stretch of 18 verses."
    if ok and d["rank_low"] == 1:
        return ("**Prologue (1:1–18).** The manuscript groups differ less here than in any other stretch of "
                "18 verses, also when the length of the verses and the number of surviving copies are taken "
                "into account.")
    return ("**Prologue (1:1–18).** Disagreement between the groups here is "
            f"{'lower' if d['coef'] < 0 else 'higher'} than predicted, by an amount that chance can "
            "produce." if not ok else
            "**Prologue (1:1–18).** Disagreement between the groups here is clearly "
            f"{'lower' if d['coef'] < 0 else 'higher'} than predicted.")


def _plain_model(r: dict) -> list[str]:
    c = r["confounds"]
    b, fam = c["outcomes"]["between"], c["family"]
    x = b["coefficients"].loc["synoptic"].coef
    line = ("**Parallels in other gospels.** " + (
        f"Verses with a parallel in another gospel have about {abs(x):.0f} {'more' if x > 0 else 'fewer'} "
        f"place{'' if round(abs(x)) == 1 else 's'} of disagreement per 100 words than comparable verses. "
        "Copyists may have been drawn to the wording they knew from the other gospel; storytelling and "
        "church reading could have the same effect, and these data cannot tell them apart."
        if fam[("between", "synoptic")]["survives"] else
        "Verses with a parallel in another gospel do not differ measurably from other verses."))
    quiet = [name for key, name in (("farewell", "chapters 13–17"), ("ch21", "chapter 21"))
             if not fam[("between", key)]["survives"]]
    rest = ("**Farewell discourse and chapter 21.** " + (
        f"For {' and '.join(quiet)} the comparison finds no measurable difference from the rest of the Gospel. "
        "A small one cannot be ruled out." if len(quiet) == 2 else
        "At least one of the two varies measurably more or less than the rest; the report gives the figures."))
    return [line, rest]


def for_readers(r: dict) -> tuple[list[str], list[str]]:
    """(overview page, Method page): the findings without test statistics, which the report gives."""
    from john_tc.analysis import changes

    kinds, long = changes.summary_lines(r["changes"]), changes.long_omissions(r["changes"])
    e, m = r["editions"], r["robustness"]
    skip = (f"**Slips of the eye.** {100 * long['observed']:.0f}% of omissions of four to eight words fall "
            f"between two similar word endings or beginnings. Chance alone would give "
            f"{100 * long['expected']:.0f}%. " + changes.skip_verdict(long))
    more = [kinds[1], *([_omission_line(r)] if r["elsewhere"] else []), *_plain_model(r),
            f"**Modern editions.** NA28 and the SBL edition print different words at {e['differ']} of "
            f"{e['compared']:,} places with variation compared. At such places two groups differ "
            f"{100 * e['at_differences']:.0f}% of the time, elsewhere {100 * e['elsewhere']:.0f}%.",
            f"**Other choices, same map?** The map was rebuilt {len(m['maps'])} times with a group left out "
            "or a threshold moved. " + ("The order of chapters and verses stays close to the one shown."
                                        if m["all_robust"] else "Some versions differ clearly from it.")]
    return ([skip, _corrections_line(r["corrections"]), _plain_prologue(r), _half_line(r["disagreement"]),
             _chapters_line(r["disagreement"]), _five_four_line(r["five_four"])], more)


def _plain(lines: list[str]) -> list[str]:
    return [x.removeprefix("- ") for x in lines]


# ---------------------------------------------------------------- the report

def _table(head: list[str], rows: list[list]) -> list[str]:
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head),
            *("| " + " | ".join(str(c) for c in row) + " |" for row in rows)]


def _corrected() -> list[str]:
    """Where the store departs from the published collation."""
    out, say = [], lambda word: "no word" if word == source_corrections.NO_WORD else word       # noqa: E731
    for app_id, x in source_corrections.load().items():
        chapter, verse = source_corrections.reference(app_id)
        out.append(f"- {chapter}:{verse}: {', '.join(x['witnesses'])} from {say(x['from'])} to {say(x['to'])}. The transcriptions "
                   f"have {x['written']}.")
    return ["The published collation cites some hands for a reading that their IGNTP transcriptions do not have. They "
            "are counted under the one they do have:", "", *out, ""] if out else []


def build_report(r: dict, path: Path | None = None, db_path: Path | None = None) -> Path:
    from john_tc.analysis import changes, confounds, stylometry
    from john_tc.validate import genealogy, interpolations, robustness

    cfg = load_config()
    path = path or cfg.path("reports") / "REPORT.md"
    lit = json.loads((cfg.root / "data/curated/literature.json").read_text(encoding="utf-8"))
    con = duckdb.connect(str(db_path or cfg.path("collation_db")), read_only=True)
    chapters = con.execute("""SELECT chapter, between, lo, hi, within, "all", n_split, rank, rank_lo, rank_hi
                              FROM metrics_chapter ORDER BY chapter""").fetchall()
    top = con.execute("""SELECT chapter, verse, between, lo, hi, n_split, words FROM metrics_verse
                         WHERE ranked ORDER BY between DESC, chapter, verse LIMIT ?""", [ROWS]).fetchall()
    omitted = con.execute("""SELECT chapter, verse, n_omit, n_text, n_early_omit, n_early
        FROM metrics_verse WHERE NOT list_contains(?, verse_id)
        ORDER BY n_omit DESC, chapter, verse LIMIT ?""",
                          [cfg["validation"]["pericope_adulterae"], ROWS]).fetchall()
    con.close()
    c, d = r["corpus"], r["disagreement"]
    varied = d["heterogeneity_p"] < cfg["stats"]["fdr_alpha"]
    bullets = lambda lines: [f"- {x}" for x in _plain(lines)]                       # noqa: E731
    L = [
        "# Where the manuscripts of John disagree",
        "",
        "Written by `john_tc.pipeline` from the raw collation. This is a study of how the text was "
        "copied. It makes no statement about who composed the Gospel or when.",
        "",
        "## Main findings", "",
        *bullets([changes.summary_lines(r["changes"])[0], *findings(r)]),
        "",
        "## The material", "",
        f"The initial collation for the *Editio Critica Maior* of John (IGNTP/INTF, version 1.0, 2016; "
        f"revision in progress) covers {c['manuscripts']} manuscripts: {c['papyri']} papyri, "
        f"{c['majuscules']} majuscules, {c['minuscules']} minuscules and {c['lectionaries']} lectionaries. "
        f"{c['supplements']} sets of later replacement leaves are counted as witnesses of their own, which "
        f"gives {c['witnesses']}. {lit['selection']}", "",
        f"The collation compares them at {c['units_main']:,} places with {c['citations']:,} citations. "
        f"{c['units_varying']:,} places show variation beyond spelling. Each manuscript counts with its "
        "first hand; corrections, damaged readings and the formulas that open church lessons are kept "
        "and shown, and enter no score.", "", *_corrected(),
        "## Disagreement by chapter", "",
        "**Between** is the expected number of places per 100 words where two manuscripts from different "
        "groups differ, averaged over the pairs of groups (Alexandrian, Family 1, Family 13, Byzantine). "
        "**Within** is the same for two manuscripts of one group, **all** for any two. Intervals come "
        "from resampling verses.", "",
        *_table(["Chapter", "Between", "95% interval", "Within", "All", "Places where groups split",
                 "Rank (interval)"],
                [[x[0], f"{x[1]:.2f}", f"{x[2]:.2f}–{x[3]:.2f}", f"{x[4]:.2f}", f"{x[5]:.2f}", x[6],
                  f"{x[7]} ({x[8]}–{x[9]})"] for x in chapters]),
        "", f"Gospel: between {d['between']:.2f}, within {d['within']:.2f}, all {d['all']:.2f}. "
        f"Differences among chapters {'exceed' if varied else 'do not exceed'} what a random allocation of "
        f"verses gives (p = {d['heterogeneity_p']:.2g}).", "",
        "## Verses with the most disagreement", "",
        f"Verses with at least {cfg['metrics']['min_words_ranked']} words and all four groups. Word order and small words "
        "count, so a high value does not by itself mean a difference in sense.", "",
        *_table(["Verse", "Between", "95% interval", "Places where groups split", "Words"],
                [[f"{x[0]}:{x[1]}", f"{x[2]:.1f}", f"{x[3]:.1f}–{x[4]:.1f}", x[5], x[6]] for x in top]),
        "", "## Verses some manuscripts leave out", "",
        *bullets(interpolations.summary_lines(r["known"])),
        f"- {lit['pericope_adulterae']}", "",
        "Outside 7:53–8:11:", "",
        *_table(["Verse", "Leave it out", "Have it", "Early, without it", "Early, with it"],
                [[f"{x[0]}:{x[1]}", *x[2:]] for x in omitted]),
        "", "## What kind of change", "", *bullets(changes.summary_lines(r["changes"])),
        f"- {_editions_line(r['editions'])}",
        "", "Details: [CHANGES.md](analysis/CHANGES.md).", "",
        "## What goes with disagreement", "", *bullets(confounds.summary_lines(r["confounds"])),
        "", "Details: [CONFOUNDS.md](analysis/CONFOUNDS.md).", "",
        "## The groups", "", *bullets(genealogy.summary_lines(r["genealogy"])),
        "", "Details: [VALIDATION.md](genealogy/VALIDATION.md).", "",
        "## Other choices, same map?", "", *bullets(robustness.summary_lines(r["robustness"])),
        "", "Details: [ROBUSTNESS.md](analysis/ROBUSTNESS.md).", "",
        "## Style and register", "", *bullets(stylometry.summary_lines(r["stylometry"])),
        "", "Details: [STYLOMETRY.md](analysis/STYLOMETRY.md).", "",
        "## Checks that must hold before anything is written", "",
        *_table(["Check", "Result"], [[x["name"], x["result"]] for x in r["checks"]]),
        "", "## Limits", "",
        "- Few copies are older than the fifth century, and most of those are damaged.",
        f"- {lit['dates']}",
        "- Copies made from one another are not independent evidence. p-values that treat them as separate "
        "describe a contrast and overstate the evidence for it.",
        "- Agreement between manuscripts shows likeness. It does not show which was copied from which "
        "(Thorpe 2002; Wasserman and Gurry 2017).",
        "- Greek only, apart from a table of verses that Latin Gospel manuscripts lack. Coptic, Syriac and "
        "patristic evidence is not used.",
        f"- Not every manuscript is covered. {lit['not_covered']}",
        "- The work has not been peer reviewed.",
        "", "## References", "", *(f"- {x}" for x in lit["references"]), "",
    ]
    path.write_text("\n".join(L), encoding="utf-8")
    return path


def write_all(r: dict) -> list[Path]:
    """The main report and the detailed ones beside it."""
    from john_tc.analysis import changes, confounds, stylometry
    from john_tc.validate import genealogy, interpolations, robustness, written

    return [genealogy.write_report(r["genealogy"]), interpolations.write_report(r["known"]),
            changes.write_report(r["changes"]), confounds.write_report(r["confounds"]),
            robustness.write_report(r["robustness"]), stylometry.write_report(r["stylometry"]),
            written.write_report(r["written"]), build_report(r)]
