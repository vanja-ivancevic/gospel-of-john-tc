"""Manuscripts that are transcribed but not cited in the collation, read at the places of the collation.

The first hand of each verse is threaded through the readings of that verse. A path starts before the first
word and picks one reading at every place, or one longer reading (an overlay) on top of several places. Each
word that does not fit costs something (config.yaml, uncollated.costs), and the cheapest path wins. Then

    text        the words fit a reading, or sound like it, or show a slip that is no word of its own
    new         they fit none: a reading of this manuscript alone, or shared with others added here
    ambiguous   the letters, or those that are left, fit readings of more than one group
    lac         nothing is left at the place, or a gap stands where the reading has no words

Words between two places, where the collation records no variation, are counted and not scored.

How far to trust this is measured on manuscripts the collation does cite (`errors`). Readings that no other
manuscript has are hidden from their paths first, since the added manuscripts get no such help.

`enlarged_store` cites the added manuscripts beside the others and assembles the store by the same code as the
published one. It serves validate/robustness.py. No published count or map contains these manuscripts.
"""
from __future__ import annotations

import heapq
import re
from collections import Counter, defaultdict
from itertools import count
from pathlib import Path
from typing import NamedTuple

import duckdb
import pandas as pd

from john_tc.config import load_config
from john_tc.ingest.apparatus import assemble
from john_tc.ingest.editions import plain
from john_tc.ingest.written import NU_BAR, bare, read, short_forms
from john_tc.metrics.families import assign_families, write_votes
from john_tc.validate.written import Own, _alike, _compatible, _own, _slip, _sound, vocabulary


_NAMES = dict(Byz="Byzantine", Alexandrian="Alexandrian")      # groups the profile test can give


class Reading(NamedTuple):
    id: str
    group: str                   # base, or the letter of the parent reading
    status: str                  # text | lesson_frame
    words: tuple[str, ...]       # none where the reading leaves the words out


class Place(NamedTuple):
    app_id: str
    start: int
    end: int
    overlay: bool
    readings: tuple[Reading, ...]


class Found(NamedTuple):
    """What a manuscript has at one place."""
    app_id: str
    overlay: bool
    kind: str                    # text | new | ambiguous | lac | lesson_frame
    group: str | None
    reading_id: str | None
    text: str                    # words of the manuscript, short forms spelled out


def places(con, without: str | None = None) -> dict[tuple[int, int], list[Place]]:
    """(chapter, verse) -> places in order. `without`: hide readings that only this manuscript has."""
    hide = set()
    if without:
        hide = set(con.execute("""SELECT app_id, reading_id FROM attestation JOIN readings r USING (app_id, reading_id)
            WHERE NOT r.is_lemma GROUP BY 1, 2 HAVING bool_and(parent_ga = ?)""", [without]).fetchall())
    rows: dict[tuple, list[Reading]] = {}
    for c, v, app, a, b, over, rid, group, status, text in con.execute("""
            SELECT u.chapter, u.verse, app_id, u.app_from::INT, u.app_to::INT, u.is_overlay, r.reading_id,
                   r.reading_group, r.status, r.reading_text
            FROM units u JOIN readings r USING (app_id)
            WHERE u.app_type='main' AND r.status IN ('text', 'lesson_frame')
            ORDER BY u.chapter, u.verse, u.app_from, u.app_to, r.is_lemma DESC, r.reading_id""").fetchall():
        known = rows.setdefault((c, v, app, a, b, over), [])
        if (app, rid) in hide or not all(ch.isalpha() or ch in " '’" for ch in text):
            continue                                    # damaged readings are no model for another copy
        known.append(Reading(rid, group or rid, status,
                             () if text == "om" else tuple(plain(w) for w in text.split())))
    out: dict[tuple[int, int], list[Place]] = {}
    for (c, v, *place), readings in rows.items():
        out.setdefault((c, v), []).append(Place(*place, tuple(readings)))
    return out


def _spelled(token):
    """The token with its short form spelled out from the longer list, where the shorter one lacks it."""
    if not isinstance(token, dict):
        return [token]
    if "a" in token:
        return [x for t in token["a"] for x in _spelled(t)]
    if token.get("k") != "n" or "x" in token:
        return [token]
    form = bare(token["t"]).replace(NU_BAR, "ν")
    words = short_forms()["more_nomSac"].get(form, short_forms()["nomSac"].get(form))
    if words is None:
        if "[" in token["t"]:                           # damaged: only the letters that are left count
            return [dict(token, x=re.sub(r"\[[^\]]*\]", "…", token["t"]))]
        raise ValueError(f"short form not in data/curated/short_forms.json: {token['t']}")
    return [dict(token, x=words)]


def words_of(tokens: list) -> list[Own]:
    """The first hand's words, spelled out."""
    out = []
    for t in (x for token in tokens for x in _spelled(token)):
        if isinstance(t, dict) and isinstance(t.get("x"), list):
            forms = [_own(dict(t, x=x))[0] for x in t["x"]]
            out.append(forms[0]._replace(words=tuple(f.words[0] for f in forms)))
        else:
            out += _own(t)
    return out


def _gap(own: Own) -> bool:
    return own.words == ("*",)


def _step(own: Own, word: str, known: frozenset[str], costs: dict) -> tuple[int, bool]:
    """(cost, does it fit) of one word against one word of a reading."""
    if word in own.words:
        return 0, True
    first = own.words[0]
    if "*" in first:
        return (costs["lost"], True) if _compatible(first, word) else (costs["different"][1], False)
    if alike := [_alike(w, word) for w in own.words if _sound(w) == _sound(word)]:
        near, far = costs["sound"]
        return round(far - (far - near) * max(alike)), True
    if _slip(first, word, known):
        return costs["slip"], True
    like, (near, far) = _alike(first, word), costs["different"]
    return round(far - (far - near) * like), like >= load_config()["uncollated"]["taken_as_slip"]


def thread(own: list[Own], units: list[Place], known: frozenset[str]
           ) -> tuple[list[tuple[Place, Reading, int, int, bool]], int]:
    """The cheapest path: ([(place, reading, first word, word after the last, fits)], words between places)."""
    costs = load_config()["uncollated"]["costs"]
    at = defaultdict(list)
    for u in units:
        at[u.start].append(u)
    single = {p for u in units if not u.overlay for p in range(u.start, u.end + 1)}
    end, n = max(u.end for u in units) + 1, len(own)
    # A state is (address, words used) between places, or (address, words used, place, reading, words of the
    # reading used, words used before the place) within one. `order` settles ties by first come.
    order, start = count(), (1, 0)
    heap = [(0, next(order), start, None, True)]
    came: dict[tuple, tuple] = {}
    while heap:
        cost, _, state, before, fits = heapq.heappop(heap)
        if state in came:
            continue
        came[state] = (before, fits)
        p, k = state[:2]
        if state == (end, n):
            break

        def go(more: int, to: tuple, ok: bool = True) -> None:
            if to not in came:
                heapq.heappush(heap, (cost + more, next(order), to, state, ok))
        if len(state) == 2:
            if k < n:                                   # a word that belongs to no place
                here = costs["word"] + (2 * costs["departure"] if p in single else 0)
                go(0 if _gap(own[k]) else here, (p, k + 1), _gap(own[k]))
            if p < end and p not in single:
                go(0, (p + 1, k))
            for ui, u in enumerate(at[p]):
                for ri, r in enumerate(u.readings):
                    if u.overlay and r.group == "base":
                        continue                        # nothing longer to report: the places under it speak
                    go(0 if r.group == "base" else costs["departure"], (p, k, (p, ui), ri, 0, k))
            continue
        _, _, (_, ui), ri, j, k0 = state
        u = at[p][ui]
        text = u.readings[ri].words

        def inside(a: int, b: int) -> tuple:
            return (p, k + a, (p, ui), ri, j + b, k0)
        if j == len(text):
            go(0, (u.end + 1, k))
        else:
            gap = (k < n and _gap(own[k])) or (k and _gap(own[k - 1]))
            go(costs["lost"] if gap else costs["word"], inside(0, 1), bool(gap))
        if k == n:
            continue
        edge = costs["departure"] if text and j in (0, len(text)) else 0      # a gap takes an extra word first
        go(0 if _gap(own[k]) else costs["word"] + edge, inside(1, 0), _gap(own[k]))
        if j < len(text) and not _gap(own[k]):
            step, ok = _step(own[k], text[j], known, costs)
            go(step, inside(1, 1), ok)
            for w in own[k].words:                      # a number for several words, or words run together
                several = w.split()
                if len(several) > 1 and tuple(several) == text[j:j + len(several)]:
                    go(0, inside(1, len(several)))
                if j + 1 < len(text) and w == text[j] + text[j + 1]:
                    go(costs["joined"], inside(1, 2))
            if k + 1 < n and own[k].words[0] + own[k + 1].words[0] == text[j]:
                go(costs["joined"], inside(2, 1))
    found, outside, state, last, fits_all = [], 0, (end, n), n, True
    while state != start:
        before, fits = came[state]
        if len(state) == 2 and len(before) == 2:
            outside += not fits
        elif len(state) == 2:                           # a place has been left: look at it from its end
            fits_all = True
        else:
            fits_all &= fits
        if len(state) > 2 and len(before) == 2:
            _, k0, (p, ui), ri, _, _ = state
            found.append((at[p][ui], at[p][ui].readings[ri], k0, last, fits_all))
        if len(state) == 2:
            last = state[1]
        state = before
    return found[::-1], outside


def judge(own: list[Own], place: Place, reading: Reading, a: int, b: int, fits: bool) -> Found:
    """What the words a..b of the manuscript say at a place whose reading on the path is `reading`."""
    span = own[a:b]
    text = " ".join(w.words[0] for w in span)

    def found(kind: str, group: str | None = None, rid: str | None = None) -> Found:
        return Found(place.app_id, place.overlay, kind, group, rid, text)
    beside = own[max(a - 1, 0):a] + own[b:b + 1]
    if all(w.legible == "*" for w in span) and (span or any(w.legible == "*" for w in beside)):
        return found("lac")
    left = "".join(w.legible for w in span)
    if len(span) < len(reading.words):                  # words of the reading can stand in a gap beside these
        left = "*" * (a > 0 and _gap(own[a - 1])) + left + "*" * (b < len(own) and _gap(own[b]))
    if "*" in left:
        others = {r.group for r in place.readings if r.words and _compatible(left, "".join(r.words))}
        if not fits or others - {reading.group}:
            return found("ambiguous")
    if not fits:
        return found("new", f"new:{text or 'om'}")
    if reading.status != "text":
        return found("lesson_frame")
    if {r.group for r in place.readings if r.words == reading.words} != {reading.group}:
        return found("ambiguous")                       # 14:17: only the accent tells μένει from μενεῖ
    return found("text", reading.group, reading.id)


def align(con, ga: str, hide_own: bool = False, known: frozenset[str] | None = None, passages: dict | None = None
          ) -> tuple[list[Found], int]:
    """(what the manuscript has at each place, words between places). `passages`: its verses, if they are not
    those of the IGNTP."""
    known = known or vocabulary(con)
    units, found, outside = places(con, ga if hide_own else None), [], 0
    for verse, copies in sorted((passages or read(ga)).items()):
        if len(copies) != 1:
            raise ValueError(f"{ga} copies {verse[0]}:{verse[1]} twice, and there is no rule for that")
        own = words_of(copies[0]["t"])
        path, more = thread(own, units[verse], known)
        found += [judge(own, *step) for step in path]
        outside += more
    return found, outside


def support(found: list[Found]) -> dict[str, str]:
    """place -> reading group, counted as in the table `scored`: a manuscript with words under a longer
    reading that it does not have reads the base there."""
    return {f.app_id: f.group for f in found if f.kind in ("text", "new")}


def _under(con) -> dict[str, list[str]]:
    """longer reading -> the word-by-word places under it that are no gaps."""
    out: dict[str, list[str]] = {}
    for wide, small in con.execute("""SELECT o.app_id, u.app_id FROM units o JOIN units u USING (verse_id)
            WHERE o.is_overlay AND o.n_scored > 0 AND u.app_type='main' AND NOT u.is_overlay AND NOT u.is_gap
              AND u.app_from <= o.app_to AND u.app_to >= o.app_from ORDER BY 1, 2""").fetchall():
        out.setdefault(wide, []).append(small)
    return out


def errors(con, ga: str, known: frozenset[str] | None = None) -> dict:
    """How far the path of a cited manuscript differs from its citations. A reading of its own counts as
    right if the path finds one there too. `places` lists what differs: (place, path, collation)."""
    found, outside = align(con, ga, hide_own=True, known=known)
    ours = support(found)
    text = {f.app_id for f in found if f.kind in ("text", "new") and f.text}
    for wide, small in _under(con).items():
        if wide not in ours and any(s in text for s in small):
            ours[wide] = "base"
    alone = set(con.execute("""SELECT app_id FROM scored JOIN (SELECT app_id, reading_group FROM scored
        GROUP BY 1, 2 HAVING count(*) = 1) USING (app_id, reading_group)
        WHERE base_ga = ? AND reading_group <> 'base'""", [ga]).fetchall())
    theirs = {app: (group, varies) for app, group, varies in con.execute("""SELECT app_id, reading_group, varies
        FROM scored JOIN units USING (app_id) WHERE base_ga = ?""", [ga]).fetchall()}
    both = sorted(set(ours) & set(theirs))
    wrong = [(a, ours[a], theirs[a][0]) for a in both if ours[a] != theirs[a][0]
             and not ((a,) in alone and ours[a].startswith("new:"))]
    return dict(ga=ga, n=len(both), wrong=len(wrong), n_varies=sum(theirs[a][1] for a in both),
                wrong_varies=sum(theirs[a][1] for a, *_ in wrong), only_collation=len(set(theirs) - set(ours)),
                only_path=len(set(ours) - set(theirs)), outside=outside, places=wrong,
                missed=sorted(set(theirs) - set(ours)), extra=sorted(set(ours) - set(theirs)))


def _write(con, name: str, df: pd.DataFrame) -> None:
    con.register("_df", df)
    con.execute(f"CREATE TABLE {name} AS SELECT * FROM _df")
    con.unregister("_df")


def enlarged_store(db_path: Path, out: Path, added: dict[str, list[Found]]) -> pd.DataFrame:
    """A store with the added manuscripts cited beside the others. Returns their rows of witness_metadata.

    The profile test that labels the published manuscripts labels the added ones, and the published labels
    stay (`relabelled` counts those that the larger store would change)."""
    src = duckdb.connect(str(db_path), read_only=True)
    units, readings, attest, metadata = (src.execute(f"SELECT * FROM {t}").df() for t in (
        "units", "readings", "attestation", "witness_metadata"))
    src.close()
    new, cites = {}, []
    for ga, found in added.items():
        for f in found:
            if f.kind not in ("text", "new"):
                continue
            rid = f.reading_id or f"+{f.group}"
            if f.kind == "new":
                new[f.app_id, rid] = dict(
                    app_id=f.app_id, reading_id=rid, reading_label="+", reading_type=None if f.text else "om",
                    reading_text=f.text or "om", is_lemma=False, status="text", reading_group=f.group, n_wit_raw=0)
            cites.append(dict(app_id=f.app_id, reading_id=rid, witness_raw=ga, base_ga=ga, parent_ga=ga,
                              hand="firsthand", place="", videtur=False, regularised=False))
    readings = pd.concat([readings, pd.DataFrame(list(new.values()), columns=readings.columns)], ignore_index=True)
    attest = pd.concat([attest, pd.DataFrame(cites)], ignore_index=True)
    units, pick, _, scored, _ = assemble(units, readings, attest)
    con = duckdb.connect(str(out))
    for name, df in (("units", units), ("readings", readings), ("attestation", attest), ("pick", pick),
                     ("scored", scored)):
        _write(con, name, df)
    con.close()
    labels = assign_families(out)
    ours = labels[labels.base_ga.isin(list(added))].reset_index(drop=True)
    both = metadata[["base_ga", "family"]].merge(labels[["base_ga", "family"]], on="base_ga")
    ours.attrs["relabelled"] = both[both.family_x != both.family_y].base_ga.tolist()
    con = duckdb.connect(str(out))
    _write(con, "witness_metadata", pd.concat([metadata, ours], ignore_index=True)[list(metadata.columns)])
    write_votes(con)
    con.close()
    return ours


def run(db_path: Path, out: Path) -> dict:
    """The enlarged store at `out`, and what stands behind it.

    manuscripts  per added manuscript: verses, places read, readings of its own, places left open, label, vote
    errors       per control: see `errors`; error, error_varies: shares over all controls
    fragments    the same for damaged copies; error_fragments: their share at places with variation"""
    cfg = load_config()["uncollated"]
    con = duckdb.connect(str(db_path), read_only=True)
    known = vocabulary(con)
    cited = {r[0] for r in con.execute("SELECT DISTINCT parent_ga FROM attestation").fetchall()}
    if twice := cited & set(cfg["manuscripts"]):
        raise ValueError(f"the collation cites these already: {sorted(twice)}")
    checks = [errors(con, ga, known) for ga in cfg["controls"]]
    scraps = [errors(con, ga, known) for ga in cfg["fragments"]]
    added, rows = {}, []
    for ga in cfg["manuscripts"]:
        added[ga], outside = align(con, ga, known=known)
        n = Counter(f.kind for f in added[ga])
        verses = {f.app_id.split("/")[0] for f in added[ga] if f.kind in ("text", "new") and f.text}
        rows.append(dict(ga=ga, verses=len(verses), read=n["text"] + n["new"], own=n["new"],
                         unsure=n["ambiguous"] + n["lac"], outside=outside))
    con.close()
    labels = enlarged_store(db_path, out, added)
    table = pd.DataFrame(rows).merge(labels[["base_ga", "family", "votes", "n_diag", "byz_agree"]].rename(
        columns=dict(base_ga="ga")), on="ga", validate="one_to_one")

    def share(done: list[dict], part: str = "") -> float:
        return sum(e["wrong" + part] for e in done) / sum(e["n" + part] for e in done)
    rates = dict(error=share(checks), error_varies=share(checks, "_varies"), error_fragments=share(scraps, "_varies"))
    return dict(manuscripts=table, errors=checks, fragments=scraps, **rates, max_error=cfg["max_error"],
                trusted=max(rates["error_varies"], rates["error_fragments"]) <= cfg["max_error"], relabelled=labels.attrs["relabelled"])


def effect(before: pd.DataFrame, after: pd.DataFrame, words: pd.Series) -> dict:
    """What the added manuscripts do to the values. `before` and `after`: tables of diversity.unit_table.
    between, within, all: (published, enlarged) for the whole Gospel, per 100 words; chapter: the largest change of a
    chapter; leading: places where the leading reading of a group is another one, or is no longer clear."""
    def values(units: pd.DataFrame) -> pd.DataFrame:
        return units[units.counted].groupby("chapter")[["between", "within", "all"]].sum()
    b, a = values(before), values(after)
    of_chapter = words.groupby(words.index.str.extract(r"K(\d+)V")[0].astype(int).to_numpy()).sum()
    lead = before[["app_id", "group_reading"]].merge(after[["app_id", "group_reading"]], on="app_id")
    return {k: (float(100 * b[k].sum() / words.sum()), float(100 * a[k].sum() / words.sum()))
            for k in ("between", "within", "all")} | dict(
        chapter=float((100 * (a.between - b.between) / of_chapter).abs().max()),
        leading=int((lead.group_reading_x != lead.group_reading_y).sum()), places=len(lead))


def verdict(rho: float) -> str:
    """How much a map changed, from its rank correlation with the published one."""
    cfg = load_config()
    if rho >= cfg["uncollated"]["nearly_the_same"]:
        return "hardly changes"
    return "stays close to the one shown" if rho >= cfg["stats"]["robust_min_spearman"] else "differs clearly from the one shown"


def _list(names: list[str]) -> str:
    return f"{', '.join(names[:-1])} and {names[-1]}" if len(names) > 1 else "".join(names)


def _labels(table: pd.DataFrame) -> str:
    voting = table[table.votes.astype(bool)].family.value_counts()
    rest = len(table) - int(voting.sum())
    return _list([f"{n} in the {_NAMES[g]} group" for g, n in voting.items()] + ([f"{rest} in no group"] if rest else []))


def for_readers(r: dict, rho: float) -> str:
    """The Method page's sentences on the test. rho: the lower of the two rank correlations."""
    return (f"The same project transcribed {len(r['manuscripts'])} more majuscules that the collation does not cite: "
            f"{_list(list(r['manuscripts'].ga))}. No other number on this site includes them. To test the results, a program read "
            f"them at the places of the collation and added them. The test described under “The groups” puts {_labels(r['manuscripts'])}. "
            f"With them the map {verdict(rho)}. On {len(r['errors'])} manuscripts that the collation does cite, the "
            f"program differed from it at {r['error_varies']:.1%} of the places with variation.")


def summary_line(r: dict, rho: float) -> str:
    e = r["effect"]
    return (f"**Manuscripts the collation does not cite.** With {len(r['manuscripts'])} transcribed majuscules added "
            f"({_labels(r['manuscripts'])}), the map {verdict(rho)} (lower rank correlation {rho:.4f}). "
            f"Disagreement between groups goes from {e['between'][0]:.2f} to {e['between'][1]:.2f} per 100 words. The alignment behind "
            f"this differs from the collation at {r['error_varies']:.2%} of the places with variation, measured on "
            f"{len(r['errors'])} cited manuscripts.")


def report_lines(r: dict, rho: tuple[float, float]) -> list[str]:
    """The section of ROBUSTNESS.md. rho: rank correlation over chapters and over verses."""
    m, e, n = r["manuscripts"], r["effect"], sum(x["n_varies"] for x in r["errors"])
    wrong = sum(x["wrong_varies"] for x in r["errors"])
    voting = m[m.votes.astype(bool)]
    moved = _list(sorted({_NAMES[g] for g in voting.family}))
    return [
        "## Manuscripts the collation does not cite", "",
        f"The IGNTP transcribed {len(m)} majuscules that the collation leaves out. Their first hands were lined up with "
        "the places of the collation and added beside the others, and the maps were rebuilt. The published counts and maps "
        "do not contain them.", "",
        "### How far the alignment can be trusted", "",
        f"The same program read {len(r['errors'])} manuscripts that the collation does cite, without the readings that only "
        f"they have. It differs from their citations at {wrong} of {n:,} places with variation ({r['error_varies']:.2%}) and at "
        f"{r['error']:.2%} of all places. The limit, set beforehand, is {r['max_error']:.0%} of the places with variation. A reading "
        "of one manuscript alone counts as right if the program finds an unlisted reading there. Some differences are mistakes of the program. Others are "
        "choices of the editors, who count a form under a reading where the program follows the letters. "
        "The rules were set on other manuscripts, named in config.yaml.", "",
        "| manuscript | places compared | differ | with variation | differ | only in the collation | only in the program |",
        "|--|--:|--:|--:|--:|--:|--:|",
        *[f"| {x['ga']} | {x['n']:,} | {x['wrong']} | {x['n_varies']:,} | {x['wrong_varies']} | {x['only_collation']} | "
          f"{x['only_path']} |" for x in r["errors"]], "",
        f"Those {len(r['errors'])} are well preserved. On {len(r['fragments'])} fragments the program differs at "
        f"{sum(x['wrong_varies'] for x in r['fragments'])} of {sum(x['n_varies'] for x in r['fragments']):,} places with variation "
        f"({r['error_fragments']:.1%}). There it also gives no reading at {sum(x['only_collation'] for x in r['fragments'])} places where the "
        f"collation cites one, against {sum(x['n'] for x in r['fragments']):,} compared: it leaves damaged words open more often than the "
        "editors do.", "",
        "### The added manuscripts", "",
        "Own readings are those that fit none in the collation. Open places have lost letters or text that fits readings of more than "
        "one group, and are not scored. Words outside stand where the collation has no place.", "",
        "| manuscript | verses | places read | own readings | open | words outside | group | Byzantine side |",
        "|--|--:|--:|--:|--:|--:|--|--:|",
        *[f"| {x.ga} | {x.verses} | {x.read:,} | {x.own} | {x.unsure} | {x.outside} | {x.family}{'' if x.votes else ' (no vote)'} | "
          f"{x.byz_agree:.0%} of {x.n_diag} |" for x in m.itertuples()], "",
        "### What changes", "",
        f"The rank correlation with the published map is {rho[0]:.4f} over chapters and {rho[1]:.4f} over verses: the map "
        f"{verdict(min(rho))}. No chapter moves by more than {e['chapter']:.3f} places per 100 words. At {e['leading']} of {e['places']:,} "
        "places a group gets another leading reading, or gains or loses a clear one.", "",
        "| per 100 words | published | with the added manuscripts |", "|--|--:|--:|",
        *[f"| {name} | {e[k][0]:.3f} | {e[k][1]:.3f} |" for k, name in (
            ("between", "between groups"), ("within", "within groups"), ("all", "any two manuscripts"))], "",
        f"The reach of this test is small. Each group keeps one weight, so {len(voting)} more voting copies can move only the "
        f"{moved} side. The test says nothing about lost or untranscribed copies of another kind.",
        *([""] + [f"With the added copies in the consensus, the profile test would place {_list(r['relabelled'])} under another label. "
                  "Their published labels were kept here."] if r["relabelled"] else []), ""]
