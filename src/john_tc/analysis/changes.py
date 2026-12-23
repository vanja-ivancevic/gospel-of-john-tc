"""What kind of change separates two readings, and do omissions look like slips of the eye?

Classes describe the surface of a change: word order, small words (article, connective, pronoun), the
form of a word, another word, words added, words left out, a rewritten phrase. They do not judge what
a change means.

EYE-SKIP. A copyist whose eye jumps from one word to a similar one nearby loses everything between
them. Such an omission leaves a trace: the last lost word ends like the word before the gap, or the
first lost word begins like the word after it. Greek endings repeat, so the trace also appears by
chance; the control is every stretch of the same length in the same verse.
"""
from __future__ import annotations

from collections import Counter
from functools import lru_cache
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from john_tc.config import load_config
from john_tc.ingest.editions import base_text, fold, plain
from john_tc.metrics.genealogy import _lev_sim

LABEL = {"spelling": "spelling", "order": "word order", "article": "articles",
         "connective": "connectives", "pronoun": "pronouns", "small": "small words", "form": "form of a word",
         "word": "another word", "added": "words added", "omitted": "words left out",
         "rewritten": "rewritten phrases"}
SMALL = {"order", "article", "connective", "pronoun", "small", "spelling"}


@lru_cache(maxsize=1)
def _lexicon() -> tuple[dict[str, str], dict[str, set[str]]]:
    """Unaccented form -> its commonest word class, and -> the dictionary forms it can belong to."""
    cfg = load_config()
    kinds = {tag: k for k in ("article", "connective", "pronoun") for tag in cfg["changes"][k]}
    tags: dict[str, Counter] = {}
    lemmas: dict[str, set[str]] = {}
    for path in (cfg.path("morphgnt") / f for f in cfg["changes"]["lexicon"]):
        for line in path.read_text(encoding="utf-8").splitlines():
            _ref, pos, _parse, text, *_, lemma = line.split()
            w = fold(text)
            tags.setdefault(w, Counter())[kinds.get(pos, "content")] += 1
            lemmas.setdefault(w, set()).add(lemma)
    return {w: c.most_common(1)[0][0] for w, c in tags.items()}, lemmas


def classify(old: str, new: str) -> str:
    """Class of the change from one reading to another ('' or 'om' is an omission)."""
    a = [fold(w) for w in old.split() if old != "om"]
    b = [fold(w) for w in new.split() if new != "om"]
    if a == b:
        return "spelling"
    gone, come = list((Counter(a) - Counter(b)).elements()), list((Counter(b) - Counter(a)).elements())
    if not gone and not come:
        return "order"
    kind, lemmas = _lexicon()
    touched = {kind.get(w, "content") for w in gone + come}
    if "content" not in touched:
        return touched.pop() if len(touched) == 1 else "small"
    if not gone:
        return "added"
    if not come:
        return "omitted"
    if len(gone) == len(come) == 1:
        x, y = gone[0], come[0]
        same = lemmas.get(x, set()) & lemmas.get(y, set())
        near = _lev_sim(x, y) >= load_config()["changes"]["same_word_similarity"]
        return "form" if same or (near and not (x in lemmas and y in lemmas)) else "word"
    return "rewritten"


def between_readings(old: str, new: str) -> str:
    """`classify` for two readings the edition keeps apart, so never mere spelling."""
    kind = classify(old, new)
    return "form" if kind == "spelling" else kind


def _edited(db_path: Path | None) -> pd.DataFrame:
    """One edited text per reading group, with the manuscripts behind it."""
    con = duckdb.connect(str(db_path or load_config().path("collation_db")), read_only=True)
    df = con.execute("""
        WITH t AS (SELECT app_id, reading_group, reading_text, reading_type,
                     row_number() OVER (PARTITION BY app_id, reading_group
                       ORDER BY (reading_type IS NOT DISTINCT FROM 'subreading'), reading_id) AS k
                   FROM readings WHERE status='text'),
             s AS (SELECT app_id, reading_group, count(*) AS n FROM scored GROUP BY 1,2)
        SELECT t.app_id, t.reading_group, s.n,
               CASE WHEN t.reading_type IN ('om','om_verse') THEN '' ELSE t.reading_text END AS text
        FROM t JOIN s USING (app_id, reading_group) WHERE k=1 ORDER BY 1,2""").df()
    con.close()
    return df


def reading_classes(db_path: Path | None = None) -> pd.DataFrame:
    """(app_id, reading_group, n, change) for every non-base reading a first hand has."""
    df = _edited(db_path)
    con = duckdb.connect(str(db_path or load_config().path("collation_db")), read_only=True)
    base = {a: "" if gap else t for a, t, gap in con.execute(
        "SELECT app_id, lemma_text, is_gap FROM units WHERE app_type='main'").fetchall()}
    con.close()
    df = df[df.reading_group != "base"].copy()
    df["change"] = [between_readings(base[r.app_id], r.text) for r in df.itertuples()]
    return df[["app_id", "reading_group", "n", "change"]].reset_index(drop=True)


def words_in_dispute(db_path: Path | None = None) -> dict:
    """Where the words of the base text stand: all groups with one leading reading, groups with different
    ones, or a group divided. Every word of a place counts, also those its readings share. Words that
    some groups add between two base words are no base words, so those places are counted apart."""
    text = {(r.app_id, r.reading_group): r.text for r in _edited(db_path).itertuples()}
    con = duckdb.connect(str(db_path or load_config().path("collation_db")), read_only=True)
    split = con.execute("""SELECT app_id, verse_id, app_from::INT, app_to::INT, group_reading
                           FROM metrics_unit WHERE kind='split' ORDER BY 1""").fetchall()
    unsure = con.execute("""SELECT verse_id, app_from::INT, app_to::INT FROM metrics_unit
        WHERE kind<>'split' AND contains(group_reading, '=divided') ORDER BY 1,2,3""").fetchall()
    total = con.execute("SELECT sum(words)::INT FROM metrics_verse").fetchone()[0]
    con.close()
    every, wording, kinds, added = set(), set(), Counter(), 0
    for app, vid, lo, hi, leads in split:
        groups = sorted({p.split("=", 1)[1] for p in leads.split(";")} - {"divided"})
        found = {between_readings(text[app, a], text[app, b])
                 for i, a in enumerate(groups) for b in groups[i + 1:]}
        words = {(vid, i) for i in range(lo, hi + 1) if i % 2 == 0}
        every |= words
        added += not words
        if not found <= SMALL | {"form"}:
            wording |= words
        found = {"added or left out" if k in ("added", "omitted") else k for k in found}
        kinds[min(found) if len(found) == 1 else "several"] += 1
    divided = {(vid, i) for vid, lo, hi in unsure for i in range(lo, hi + 1) if i % 2 == 0} - every
    return {"words": total, "divided_words": len(divided), "divided_share": len(divided) / total,
            "same_share": 1 - (len(every) + len(divided)) / total, "added_units": added,
            "split_units": len(split), "split_words": len(every),
            "wording_words": len(wording), "split_share": len(every) / total,
            "wording_share": len(wording) / total, "split_kinds": dict(sorted(kinds.items()))}


# ---------------------------------------------------------------- eye-skip

def skip_ending(words: list[str], lo: int, hi: int, k: int) -> str | None:
    """The shared letters if omitting words[lo:hi] looks like a skip, else None."""
    if lo > 0 and min(len(words[hi - 1]), len(words[lo - 1])) >= k \
            and words[hi - 1][-k:] == words[lo - 1][-k:]:
        return "-" + words[lo - 1][-k:]
    if hi < len(words) and min(len(words[lo]), len(words[hi])) >= k and words[lo][:k] == words[hi][:k]:
        return words[lo][:k] + "-"
    return None


def omissions(db_path: Path | None = None) -> pd.DataFrame:
    """Each distinct stretch of two or more base words that a first hand leaves out, with its trace and
    the chance of that trace for a stretch of the same length placed anywhere in the same verse."""
    k = load_config()["changes"]["skip_letters"]
    con = duckdb.connect(str(db_path or load_config().path("collation_db")), read_only=True)
    rows = con.execute("""
        SELECT u.app_id, u.verse_id, u.chapter, u.app_from::INT, u.app_to::INT, s.n
        FROM units u JOIN readings r ON r.app_id=u.app_id AND r.reading_type='om' AND r.status='text'
        JOIN (SELECT app_id, reading_group, count(*) AS n FROM scored GROUP BY 1,2) s
          ON s.app_id=u.app_id AND s.reading_group=r.reading_group
        WHERE u.app_type='main' AND NOT u.is_gap AND r.reading_group<>'base'
        ORDER BY u.chapter, u.verse, u.app_from, u.app_to""").fetchall()
    con.close()
    verses = {v: [plain(w) for w in ws] for v, ws in base_text(db_path).items()}
    running: list[str] = []
    start = {}
    for v, ws in verses.items():            # neighbours can stand in the next or previous verse
        start[v] = len(running)
        running += ws
    out = []
    for app, vid, chapter, lo, hi, n in rows:
        i, j = (lo + 1) // 2 - 1, hi // 2            # words i..j-1 of the verse
        length = j - i
        if length < 2:
            continue
        s, size = start[vid], len(verses[vid])
        chance = np.mean([skip_ending(running, s + a, s + a + length, k) is not None
                          for a in range(size - length + 1)])
        out.append(dict(app_id=app, verse_id=vid, chapter=chapter, words=length, n=int(n),
                        skip=skip_ending(running, s + i, s + j, k), chance=float(chance)))
    return pd.DataFrame(out).drop_duplicates(["verse_id", "app_id"]).reset_index(drop=True)


def skip_test(om: pd.DataFrame) -> list[dict]:
    """Observed share with the trace against the same-verse expectation, by length of the omission."""
    cfg = load_config()
    B, rng = cfg["stats"]["n_bootstrap"], np.random.default_rng(cfg["seed"])
    bands = [("all", om)] + [(f"{a}–{b}" if b < 99 else f"{a} or more", om[om.words.between(a, b)])
                             for a, b in cfg["changes"]["skip_bands"]]
    bands.append(("two or more manuscripts", om[om.n >= 2]))
    rows = []
    for name, d in bands:
        hit, chance = d.skip.notna().to_numpy(float), d.chance.to_numpy()
        null = (rng.random((B, len(d))) < chance).mean(1)
        verse = pd.factorize(d.verse_id)[0]
        size = np.bincount(verse).astype(float)
        gap = np.bincount(verse, hit - chance)
        i = rng.integers(0, len(size), size=(B, len(size)))
        lo, hi = np.percentile(gap[i].sum(1) / size[i].sum(1), [2.5, 97.5])
        rows.append(dict(band=name, n=len(d), observed=float(hit.mean()), expected=float(chance.mean()),
                         excess_lo=float(lo), excess_hi=float(hi),
                         p=float(((null >= hit.mean()).sum() + 1) / (B + 1))))
    return rows


# ---------------------------------------------------------------- report

def run(db_path: Path | None = None) -> dict:
    cls, om = reading_classes(db_path), omissions(db_path)
    real = cls[cls.change != "spelling"]
    share = real.change.value_counts(normalize=True)
    return {"readings": len(real), "single": float((real.n == 1).mean()),
            "classes": {k: float(share.get(k, 0)) for k in LABEL if k != "spelling"},
            "dispute": words_in_dispute(db_path), "skip": skip_test(om)}


def long_omissions(r: dict) -> dict:
    s = {x["band"]: x for x in r["skip"]}
    return s.get("4–8", s["all"])


def skip_verdict(x: dict) -> str:
    if x["p"] < load_config()["stats"]["fdr_alpha"] and x["observed"] > x["expected"]:
        return "That fits copying slips; it cannot rule out deliberate shortening at any one place."
    return "Slips of the eye leave no clear trace here."


def summary_lines(r: dict) -> list[str]:
    d = r["dispute"]
    top = sorted(r["classes"].items(), key=lambda kv: -kv[1])[:3]
    long = long_omissions(r)
    return [
        f"**How much is in dispute.** For {100 * d['same_share']:.0f} of every 100 words, all the "
        f"manuscript groups have the same leading reading. At {100 * d['split_share']:.0f} the groups "
        f"lead with different readings, and at {100 * d['divided_share']:.0f} a group is itself divided. "
        f"At {100 * d['wording_share']:.0f} in 100 the groups differ by more than word order, small words "
        "or the form of a word.",
        f"**What scribes changed.** The commonest differences from the printed text are "
        f"{', '.join(f'{LABEL[k]} ({100 * v:.0f}%)' for k, v in top)}. "
        f"{100 * r['single']:.0f}% of all divergent readings stand in a single manuscript.",
        f"**Slips of the eye.** {100 * long['observed']:.0f}% of omissions of four to eight words sit "
        f"between similar word endings or beginnings, against {100 * long['expected']:.0f}% expected for a "
        f"stretch of the same length in the same verse (n = {long['n']}, p = {long['p']:.2g}). "
        + skip_verdict(long),
    ]


def write_report(result: dict | None = None, path: Path | None = None) -> Path:
    r = result or run()
    path = path or load_config().path("reports") / "analysis" / "CHANGES.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    d = r["dispute"]
    lines = ["# What kind of change", "", (__doc__ or "").split("\n\n", 1)[1].strip(), "",
             "## Readings that differ from the printed text", "",
             f"{r['readings']:,} readings with first-hand support; spelling is left out.", "",
             "| Change | Share |", "|---|---|"]
    lines += [f"| {LABEL[k]} | {100 * v:.1f}% |" for k, v in sorted(r["classes"].items(), key=lambda x: -x[1])]
    lines += ["", "## Words where the groups differ", "",
              f"The base text has {d['words']:,} words. {d['split_words']:,} ({100 * d['split_share']:.1f}%) "
              f"stand in a place where the leading readings of the groups differ, "
              f"{d['wording_words']:,} ({100 * d['wording_share']:.1f}%) where the difference goes beyond "
              f"word order, small words and the form of a word. A further {d['divided_words']:,} "
              f"({100 * d['divided_share']:.1f}%) stand where a group has no clear leading reading. Every "
              "word of such a place is counted, also those the readings share. At "
              f"{d['added_units']} more places some groups add words between two words of the base text; "
              "these have no share in the count.", "",
              "## Omissions and similar endings", "",
              "| Words left out | Omissions | With the trace | Expected | Excess, 95% interval | p |",
              "|---|---|---|---|---|---|"]
    lines += [f"| {x['band']} | {x['n']} | {100 * x['observed']:.1f}% | {100 * x['expected']:.1f}% | "
              f"{100 * x['excess_lo']:.1f} to {100 * x['excess_hi']:.1f} points | {x['p']:.2g} |"
              for x in r["skip"]]
    lines += ["", "Each stretch counts once, however many manuscripts lack it. The interval resamples verses.",
              "The classes come from a rule and have not been checked by hand.", ""]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


if __name__ == "__main__":
    print("\n".join(summary_lines(run())))
