"""Early copies that the collation does not have (config uncollated.early), read as uncollated.py reads the others.

They come from another project under another licence (data/raw/cntr, data/raw/LICENSES.md), so nothing of them enters
the store or the site data. ROBUSTNESS.md says what they do to the published values, which side they take where the
groups go apart, and which thinly attested verses they reach. Lost words count as lost, also where the
transcription supplies them.
"""
from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import duckdb
import pandas as pd

from john_tc.config import load_config
from john_tc.ingest import cntr
from john_tc.metrics.dates import ga_to_docid, load_liste, parse_orig
from john_tc.metrics.diversity import unit_table
from john_tc.validate import uncollated as uc
from john_tc.validate.written import vocabulary

UNCLEAR = "divided"


def leading(text: str | None) -> dict[str, str]:
    """'f1=base;Byz=divided' -> {'f1': 'base'}: the groups with a clear leading reading."""
    pairs = (x.split("=", 1) for x in (text or "").split(";") if x)
    return {g: r for g, r in pairs if r != UNCLEAR}


def _reference(app_id: str) -> str:
    c, v = app_id.split("/")[0].split("K")[1].split("V")
    return f"{c}:{v}"


def run(db_path: Path, out: Path, published: pd.DataFrame, words: pd.Series) -> dict:
    """copies  ga, dated, verses, read, own, unsure, outside, votes; sides: {group: (agrees, places)}
    places   where a copy can be read and the clear leading readings of the groups differ, or agree against the printed
             text: ga, ref, text, instead (what most copies have where this one has no word), groups, n, of
    effect   see uncollated.effect; thin: verses flagged for few early copies that a copy has; lifted: those above the limit with it"""
    cfg = load_config()
    dash, con = cfg["dashboard"], duckdb.connect(str(db_path), read_only=True)
    known, liste = vocabulary(con), load_liste()
    cited = {r[0] for r in con.execute("SELECT DISTINCT parent_ga FROM attestation").fetchall()}
    if twice := cited & set(cfg["uncollated"]["early"]):
        raise ValueError(f"the collation cites these already: {sorted(twice)}")
    lead = {a: leading(g) for a, g in zip(published.app_id, published.group_reading)}
    have = Counter()
    total = Counter()
    for app, group, n in con.execute("SELECT app_id, reading_group, count(*) FROM scored GROUP BY 1, 2").fetchall():
        have[app, group] = n
        total[app] += n
    usual = dict(con.execute("""SELECT app_id, arg_max(reading_text, n_wit_raw) FROM readings
        WHERE status='text' AND reading_text <> 'om' GROUP BY 1""").fetchall())
    early = dict(con.execute("SELECT verse_id, n_early FROM metrics_verse").fetchall())
    flagged = {v for v, n in early.items() if n <= dash["thin_max_early"]}
    added, rows, places, more = {}, [], [], Counter()
    for ga in cfg["uncollated"]["early"]:
        added[ga], outside = uc.align(con, ga, known=known, passages=cntr.read(ga))
        n = Counter(f.kind for f in added[ga])
        verses = {f.app_id.split("/")[0] for f in added[ga] if f.kind in ("text", "new") and f.text}
        dated = liste[ga_to_docid(ga)]
        if sum(parse_orig(dated)) / 2 <= dash["early_witness_max_date"]:
            more.update(verses)
        sides = {g: [0, 0] for g in cfg["metrics"]["voting_groups"]}
        for f in added[ga]:
            groups = lead.get(f.app_id, {})
            differ = len(set(groups.values())) > 1
            if f.kind not in ("text", "new") or not (differ or groups and "base" not in groups.values()):
                continue
            for g, reading in groups.items() if differ else ():
                sides[g][0] += reading == f.group
                sides[g][1] += 1
            places.append(dict(ga=ga, ref=_reference(f.app_id), text=f.text, instead=usual.get(f.app_id, ""), groups=[g for g, r in groups.items() if r == f.group],
                               n=have[f.app_id, f.group], of=total[f.app_id]))
        rows.append(dict(ga=ga, dated=dated, verses=len(verses), read=n["text"] + n["new"], own=n["new"],
                         unsure=n["ambiguous"] + n["lac"], outside=outside, sides=sides))
    con.close()
    labels = uc.enlarged_store(db_path, out, added)
    table = pd.DataFrame(rows).merge(labels[["base_ga", "votes", "n_diag"]].rename(columns=dict(base_ga="ga")), on="ga", validate="one_to_one")
    reached = sorted(flagged & set(more))
    return dict(copies=table, places=places, effect=uc.effect(published, unit_table(out), words), thin=reached,
                lifted=[v for v in reached if early[v] + more[v] > dash["thin_max_early"]], limit=dash["thin_max_early"])


def _names(groups: list[str]) -> str:
    return ", ".join({"f1": "Family 1", "f13": "Family 13", "Byz": "Byzantine"}.get(g, g) for g in groups) or "none"


def _words(p: dict) -> str:
    text = re.sub(r"σ(?=\s|$)", "ς", p["text"]).replace("*", "[…]")
    return text or f"without {p['instead']}"


def _unmoved(r: dict) -> bool:
    e = r["effect"]
    return e["between"][0] == e["between"][1] and e["within"][0] == e["within"][1] and not e["leading"]


def for_readers(r: dict) -> str:
    """The Method page's sentence on them."""
    names, voting = list(r["copies"].ga), int(r["copies"].votes.astype(bool).sum())
    return (f"{' and '.join(names)} were read the same way, from the transcriptions of the Center for New Testament Restoration. "
            + ("They are too short to be placed in a group, and the map stays as it is." if not voting and _unmoved(r) else
               f"{voting} of them can be placed in a group, and disagreement between groups goes from {r['effect']['between'][0]:.2f} to "
               f"{r['effect']['between'][1]:.2f} per 100 words."))


def report_lines(r: dict) -> list[str]:
    m, e = r["copies"], r["effect"]
    voting = m[m.votes.astype(bool)]
    groups = list(m.sides.iloc[0])
    reading = (f"{'No copy among them has' if voting.empty else 'Not all of them have'} enough text to be placed in a group, and only copies in "
               "a group count towards the maps. " if len(voting) < len(m) else "")
    return [
        "## Early copies the collation does not have", "",
        f"The collation does not have {' and '.join(m.ga)}. Their transcription comes from the Center for New Testament "
        "Restoration (Alan Bunning, CC BY-SA 4.0). Only words with letters left on the page are read. Words that the transcription supplies count as lost.", "",
        "| manuscript | century in the Liste | verses | places read | own readings | open | places where groups are told apart |",
        "|--|--|--:|--:|--:|--:|--:|",
        *[f"| {x.ga} | {x.dated} | {x.verses} | {x.read} | {x.own} | {x.unsure} | {x.n_diag} |" for x in m.itertuples()], "",
        reading + ("Adding them leaves the disagreement between and within groups as it was." if _unmoved(r) else
                   f"With them the disagreement between groups goes from {e['between'][0]:.3f} to {e['between'][1]:.3f} per 100 words, and "
                   f"{e['leading']} leading readings of groups change."), "",
        (f"They have {len(r['thin'])} of the verses that" if r["thin"] else "They have none of the verses that")
        + f" are flagged because {r['limit']} or fewer early copies have them" + (f". With them, {len(r['lifted'])} would pass that limit: {', '.join(_reference(v) for v in r['lifted'])}." if r["lifted"] else
           ", and none would pass that limit with them." if r["thin"] else "."), "",
        "### Which side they take", "",
        "Places where the clear leading readings of the groups differ, and how often each copy has the leading reading of a group. "
        "The numbers are too small to call a copy a member of any group.", "",
        "| manuscript | " + " | ".join(_names([g]) for g in groups) + " |", "|--|" + "--:|" * len(groups),
        *[f"| {x.ga} | " + " | ".join(f"{a} of {n}" for a, n in x.sides.values()) + " |" for x in m.itertuples()], "",
        "The places themselves, with those where the groups agree against the printed text:", "",
        "| manuscript | verse | words | groups that lead with it | copies in the collation with it |", "|--|--|--|--|--:|",
        *[f"| {p['ga']} | {p['ref']} | {_words(p)} | {_names(p['groups'])} | {p['n']} of {p['of']} |" for p in r["places"]], ""]
