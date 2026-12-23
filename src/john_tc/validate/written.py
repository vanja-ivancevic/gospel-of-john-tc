"""Do the words shown under "As written in" agree with what the collation says the same first hand reads?

The transcriptions and the collation were published apart. Each word of the first hand is paired with a
word the collation cites for that hand in the same verse, and every pair falls under one of these:

    same         the same letters, once short forms are spelled out
    regularised  another form, where the collation marks its own reading as regularised (`r`)
    damaged      letters are missing on one side, and those that are left fit the other
    different    anything else, and any word that only one side has

A different word is published only with a reason in data/curated/written_differences.json, which the
verse page repeats. A difference without a reason, or a reason without a difference, fails the gate.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from difflib import SequenceMatcher
from functools import cache
from pathlib import Path
from typing import NamedTuple

import duckdb

from john_tc.config import load_config
from john_tc.ingest.editions import plain
from john_tc.ingest.written import NU_BAR, read, short_forms

_REASONS = "data/curated/written_differences.json"
KINDS = ("same", "regularised", "damaged", "different")
_LOST = re.compile(r"⟨[^⟩]*⟩|\[[^\]]*\]|<[^>]*>|\blac\b|\b\d+ char\b")
_COST = {"same": 0.0, "damaged": 0.2, "regularised": 0.3}
_SPAN = 8                        # a gap can stand for this many words of the other side


class Own(NamedTuple):
    """A word of the transcription. '*' stands for letters that are missing."""
    text: str                    # as shown
    words: tuple[str, ...]       # spelled out, lost letters as the editors supply them; numbers can differ
    legible: str                 # the letters that are left


class Cited(NamedTuple):
    """A word of the collation."""
    text: str                    # '*' where the collation has a gap
    regularised: bool


def _pattern(text: str) -> str:
    return re.sub(r"\*+", "*", "*".join(plain(p) for p in text.replace(NU_BAR, "ν").split("*")))


def _own(token) -> list[Own]:
    if isinstance(token, str):
        token = dict(t=token)
    if "a" in token:
        return [w for t in token["a"] for w in _own(t)]
    if "g" in token:
        return [Own("[…]", ("*",), "*")]
    text = token.get("t", "")
    if not any(c.isalpha() for c in text) and not re.search(r"\[[.…]+\]", text):
        return []                                      # punctuation
    legible = _pattern(re.sub(r"\[[^\]]*\]", "*", text))
    if token.get("k") == "d":
        words = tuple(" ".join(plain(x) for x in w.split()) for w in short_forms()["num"][plain(text)]["words"])
    else:
        words = (_pattern(re.sub(r"[.…]+", "*", token.get("x") or text)),)
    if "x" in token and "*" not in legible:
        legible = words[0]
    return [Own(text, words, legible)]


@cache
def _compatible(p: str, q: str) -> bool:
    """Is there a word that fits both patterns?"""
    if not p or not q:
        return not (p + q).strip("*")
    if p[0] == "*":
        return _compatible(p[1:], q) or _compatible(p, q[1:])
    if q[0] == "*":
        return _compatible(p, q[1:]) or _compatible(p[1:], q)
    return p[0] == q[0] and _compatible(p[1:], q[1:])


@cache
def _alike(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b, autojunk=False).ratio()


def _sound(word: str) -> str:
    """Letters that sounded alike to the copyists written alike."""
    for a, b in (("αι", "ε"), ("ει", "ι"), ("οι", "υ"), ("η", "ι"), ("ω", "ο")):
        word = word.replace(a, b)
    return word


def _kind(own: tuple[Own, ...], cited: tuple[Cited, ...]) -> str | None:
    """How words of ours answer words of the collation; None if they do not."""
    text = " ".join(c.text for c in cited)
    if len(own) == 1 and "*" not in text and text in own[0].words:
        return "same"
    theirs = "".join(c.text for c in cited)
    if "*" in theirs:
        if (len(cited) == 1 and _compatible("".join(o.legible for o in own), theirs)):
            return "damaged"
    elif len(own) == 1 and "*" in own[0].words[0] and _compatible(own[0].words[0], theirs):
        return "damaged"
    if len(own) == len(cited) == 1 and cited[0].regularised:
        a = own[0].words[0]
        if _alike(a, text) >= 0.5 or _sound(a) == _sound(text):
            return "regularised"
    return None


def pair(own: list[Own], cited: list[Cited]) -> list[tuple[str, list[Own], list[Cited]]]:
    """The cheapest pairing of the two rows of words, in order."""
    n, m = len(own), len(cited)
    best: list[list] = [[(0.0, None)] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        for j in range(m + 1):
            ways = []
            if i:                                      # a word of ours alone; a gap needs no answer
                gap = own[i - 1].legible == own[i - 1].words[0] == "*"
                ways.append((best[i - 1][j][0] + (0.1 if gap else 1.0), "damaged" if gap else "different", 1, 0))
            if j:                                      # a word of theirs alone
                gap = cited[j - 1].text == "*"
                ways.append((best[i][j - 1][0] + (0.1 if gap else 1.0), "damaged" if gap else "different", 0, 1))
            if i and j:
                missing = "*" in own[i - 1].words[0] or " " in own[i - 1].words[0]
                for b in range(1, min(j, _SPAN if missing else 1) + 1):
                    if kind := _kind((own[i - 1],), tuple(cited[j - b:j])):
                        ways.append((best[i - 1][j - b][0] + _COST[kind], kind, 1, b))
                if "*" in cited[j - 1].text:
                    for a in range(2, min(i, _SPAN) + 1):
                        if _kind(tuple(own[i - a:i]), (cited[j - 1],)):
                            ways.append((best[i - a][j - 1][0] + _COST["damaged"], "damaged", a, 1))
                like = _alike(own[i - 1].words[0], cited[j - 1].text)
                ways.append((best[i - 1][j - 1][0] + 1.9 - like, "different", 1, 1))
            if ways:
                cost, *step = min(ways, key=lambda w: w[0])
                best[i][j] = (cost, step)
    out, i, j = [], n, m
    while i or j:
        kind, a, b = best[i][j][1]
        out.append((kind, own[i - a:i], cited[j - b:j]))
        i, j = i - a, j - b
    return out[::-1]


def cited_words(con, ga: str) -> dict[tuple[int, int, str], list[Cited]]:
    """(chapter, verse, copy) -> the words the collation cites for the first hand, in order.

    A longer reading that cites the manuscript replaces the smaller places under it."""
    rows: dict[tuple[int, int, str], list] = {}
    for c, v, place, *row in con.execute("""
            SELECT u.chapter, u.verse, a.place, u.app_from::INT, u.app_to::INT, u.is_overlay, r.reading_text,
                   r.reading_type, a.regularised
            FROM attestation a JOIN readings r USING (app_id, reading_id) JOIN units u USING (app_id)
            WHERE u.app_type='main' AND a.hand='firsthand' AND a.base_ga=?
            ORDER BY u.chapter, u.verse, a.place, u.app_from, u.app_to""", [ga]).fetchall():
        rows.setdefault((c, v, place), []).append(row)
    out = {}
    for key, units in rows.items():
        wide = [(a, b) for a, b, over, *_ in units if over]
        out[key] = [Cited(_pattern(w), regular) for a, b, over, text, kind, regular in units
                    if (over or not any(x <= a and b <= y for x, y in wide))
                    and kind not in ("om", "om_verse") and text != "om"
                    for w in _LOST.sub("*", text).split()]
    return out


def _final(text: str) -> str:
    return re.sub(r"σ(?=\s|$)", "ς", text)


def differences(own: list[Own], cited: list[Cited]) -> tuple[Counter, list[tuple], list[tuple]]:
    """Words of each kind, the differences (neighbouring ones joined) and the regularised words."""
    n, found, regular = Counter(), [], []
    run: list = []
    for kind, a, b in [*pair(own, cited), ("end", [], [])]:
        if kind == "different":
            run.append((a, b))
            continue
        if run:
            found.append((" ".join(w.text for x, _ in run for w in x),
                          _final(" ".join(w.text for _, x in run for w in x))))
            n["different"] += max(sum(len(x[k]) for x in run) for k in (0, 1))
            run = []
        n[kind] += sum(w.legible != "*" or w.words[0] != "*" for w in a)
        if kind == "regularised":
            regular.append((a[0].text, _final(b[0].text), _sound(a[0].words[0]) == _sound(b[0].text)))
    del n["end"]
    return n, found, regular


def compare(db_path: Path | None = None) -> dict[str, dict]:
    """ga -> n: words of each kind; differences: [dict(ref, written, collation, why)], why None where nobody
    has given a reason; regularised: [(ref, written, collation, whether they sounded alike)]."""
    known, reasons = Counter(), {}
    given = json.loads((load_config().root / _REASONS).read_text(encoding="utf-8"))
    for p in given["places"]:
        key = tuple(p[k] for k in ("ga", "ref", "written", "collation"))
        known[key] += 1
        reasons[key] = given["reasons"].get(p["why"], p["why"])
    con = duckdb.connect(str(db_path or load_config().path("collation_db")), read_only=True)
    out = {}
    for ga in load_config()["dashboard"]["as_written"]:
        ours, theirs = read(ga), cited_words(con, ga)
        n, found, regular = Counter(), [], []
        for c, v in sorted(set(ours) | {(c, v) for c, v, _ in theirs}):
            for i, passage in enumerate(ours.get((c, v)) or [dict(t=[])]):
                own = [w for t in passage["t"] for w in _own(t)]
                cited = theirs.get((c, v, str(i + 1))) or theirs.get((c, v, ""), [])
                a, b, s = differences(own, cited)
                n += a
                regular += [(f"{c}:{v}", *x) for x in s]
                for w, t in b:
                    key = (ga, f"{c}:{v}", w, t)
                    found.append(dict(ref=key[1], written=w, collation=t, why=reasons[key] if known[key] else None))
                    known[key] = max(known[key] - 1, 0)
        out[ga] = dict(n={k: n[k] for k in KINDS}, differences=found, regularised=regular)
    con.close()
    stale = [" ".join(k) for k, left in known.items() if left]
    return dict(manuscripts=out, stale=stale)


def unexplained(result: dict) -> list[str]:
    """Differences without a reason, and reasons for a difference that is no longer there."""
    return [f"{ga} {d['ref']}: {d['written'] or 'nothing'} against {d['collation'] or 'nothing'}"
            for ga, m in result["manuscripts"].items() for d in m["differences"] if d["why"] is None
            ] + [f"reason without a difference: {x}" for x in result["stale"]]


def total(result: dict) -> dict[str, int]:
    return {k: sum(m["n"][k] for m in result["manuscripts"].values()) for k in KINDS}


def write_report(result: dict, path: Path | None = None) -> Path:
    path = path or load_config().path("reports") / "analysis" / "AS_WRITTEN.md"
    n = total(result)
    words = sum(n.values())
    out = ["# The words shown under “As written in”, against the collation", "",
           f"The verse pages show what the first hand of {len(result['manuscripts'])} manuscripts wrote, taken from "
           "the IGNTP transcriptions. Every word was compared with the reading the collation cites for the same "
           f"hand. Of {words:,} words, {n['same']:,} ({n['same'] / words:.1%}) are the same, "
           f"{n['regularised']:,} have another form where the collation says it regularised its own, "
           f"{n['damaged']:,} are damaged and fit as far as they can be read, and {n['different']:,} differ. "
           "Every difference is listed below with its reason.", "",
           "| manuscript | same | regularised | damaged | different |", "|--|--:|--:|--:|--:|"]
    out += [f"| {ga} | " + " | ".join(f"{m['n'][k]:,}" for k in KINDS) + " |"
            for ga, m in result["manuscripts"].items()]
    out += ["", "## Differences", "", "| manuscript | verse | transcription | collation | reason |", "|--|--|--|--|--|"]
    out += [f"| {ga} | {d['ref']} | {d['written'] or '(nothing)'} | {d['collation'] or '(nothing)'} | "
            f"{d['why'] or 'NOT EXPLAINED'} |" for ga, m in result["manuscripts"].items() for d in m["differences"]]
    out += ["", "## Regularised words", "",
            "The collation marks these readings with r: it gives a form it chose, and the manuscript has another. "
            "Forms that sounded alike (ει and ι, αι and ε, and so on) are only counted. The others are slips, "
            "unfinished words and other endings.", ""]
    for ga, m in result["manuscripts"].items():
        other = [x for x in m["regularised"] if not x[3]]
        out += [f"**{ga}**: {len(m['regularised']) - len(other)} sounded alike. The other {len(other)}, manuscript "
                "first: " + ", ".join(f"{ref} {a} ({b})" for ref, a, b, _ in other) + ".", ""]
    path.write_text("\n".join(out).rstrip() + "\n", encoding="utf-8")
    return path
