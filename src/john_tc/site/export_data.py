"""Write the public dashboard's data: JSON for the pages, CSV for download.

site/data/
  summary.json       corpus facts, gospel-wide values, chapters, lists for the overview, checks, licences
  verses.json        one row per verse (drives the map and the verse lists)
  witnesses.json     every witness: date, group and why, profile, nearest relatives
  chapters/<n>.json  text, places of variation, readings and witnesses, verse by verse
  notes.json         editorial notes on well-known places (data/curated/notes.json)
  tree.json          layout of the manuscript tree
  places.json        the places that matter most, one row each (drives the list of places)
  search.json        words of every verse, for the search box
  known.json         who reads what at the well-known places (for the manuscript pages)
  written/           what seven manuscripts have, in their own spelling (site/written.py)
site/downloads/      the same facts as CSV, with a data dictionary

Everything shown on the site comes from these files, and every number in them from the store. Key
names are explained in site/README.md.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import shutil
from importlib.metadata import version
from pathlib import Path

import duckdb
import pandas as pd

from john_tc.config import load_config
from john_tc.ingest import source_corrections
from john_tc.analysis.changes import omissions, reading_classes
from john_tc.ingest.apparatus import fingerprint
from john_tc.ingest.editions import accented, missing_verses, plain
from john_tc.ingest.sigla import kind_of
from john_tc.ingest.transcriptions import books, holdings
from john_tc.metrics.corrections import correctors
from john_tc.metrics.dates import load_curated
from john_tc.site import verse_pages, written
from john_tc.validate.written import compare, unexplained

KIND_WITH_CARD = {"split", "divided", "edition", "minor", "single"}
LIST_LENGTH = 12        # rows in the overview lists


def _json(rel: str) -> dict:
    return json.loads((load_config().root / rel).read_text(encoding="utf-8"))


def _r(x, n: int = 2):
    return None if x is None or pd.isna(x) else round(float(x), n)


def _int(x):
    return None if x is None or pd.isna(x) else int(x)


def shown(text: str | None) -> str:
    """Reading text for display: damage and gap markers as printed editions write them."""
    s = re.sub(r"⟨lac[^⟩]*⟩", "[…]", text or "")
    return re.sub(r"\s+", " ", s).strip()


def verse_id(ref: str) -> str:
    ch, v = ref.split(":")
    return f"B04K{ch}V{v}"


# ---------------------------------------------------------------- witnesses

def witness_rows(con, nearest: dict[str, list[dict]], corrections: dict) -> list[dict]:
    idx = _json("data/raw/igntp/john_transcriptions_index.json")
    names, available = _json("data/curated/witness_names.json"), set(idx["available"])
    fam, last = load_config()["families"], load_config()["corpus"]["n_chapters"]
    per_chapter: dict[str, list[int]] = {}
    for ga, c, n in con.execute("""SELECT base_ga, chapter, count(DISTINCT verse_id) FROM pick
                                   JOIN units USING (app_id) GROUP BY 1,2 ORDER BY 1,2""").fetchall():
        per_chapter.setdefault(ga, [0] * last)[c - 1] = n
    alone: dict[str, tuple[int, int]] = {}             # readings no other copy has; how many uncertain
    for ga, n, unsure in con.execute("""
            SELECT s.base_ga, count(*), count(*) FILTER (WHERE EXISTS (
                SELECT 1 FROM attestation a JOIN pick p USING (app_id, reading_id, base_ga)
                WHERE a.app_id=s.app_id AND a.base_ga=s.base_ga AND a.hand='firsthand' AND a.videtur))
            FROM scored s JOIN units u USING (app_id)
            JOIN (SELECT app_id, reading_group FROM scored GROUP BY 1,2 HAVING count(*)=1)
                USING (app_id, reading_group)
            WHERE s.reading_group<>'base' AND NOT u.is_overlay GROUP BY 1 ORDER BY 1""").fetchall():
        alone[ga] = (n, unsure)
    dated, kept, fixed = load_curated(), holdings(), corrections["other_hands"]["each"]
    text = books()
    hands, notes = corrections["hands"], _json("data/curated/manuscript_notes.json")["notes"]
    when: dict[str, dict[str, str]] = {}               # every dated hand, also one that only supplied lost words
    for (ga, hand), k in correctors().items():
        when.setdefault(ga, {})[hand] = k["when"]
    out = []
    for m in con.execute("SELECT * FROM witness_metadata ORDER BY base_ga").df().itertuples():
        own = m.base_ga in available
        placed = _int(m.n_diag) or 0
        row = dict(
            ga=m.base_ga, name=names.get(m.base_ga), kind=kind_of(m.parent_ga),
            group=m.family, source=m.family_source,
            sub=m.subgroup if isinstance(m.subgroup, str) else None, votes=bool(m.votes),
            early=_int(m.date_early), late=_int(m.date_late), mid=_int(m.date_mid),
            of=m.parent_ga if m.parent_ga != m.base_ga else None,
            verses=int(m.n_verses), ch=per_chapter.get(m.base_ga, []),
            # Too few diagnostic places gives a percentage nobody should read, so only counts go out.
            diag=placed, byz=int(m.n_byz), alx=int(m.n_early),
            placed=placed >= fam["min_diagnostic"],
            url=idx["url_template"].format(ga=m.base_ga) if own else None,
            near=nearest.get(m.base_ga, []), alone=alone.get(m.base_ga, (0, 0))[0],
            alone_vid=alone.get(m.base_ga, (0, 0))[1])
        if m.base_ga in dated:
            d = dated[m.base_ga]
            row["dated"] = {k: d[k] for k in ("basis", "source", "url", "others") if d[k]}
        if m.base_ga == m.parent_ga:
            row["doc"] = _int(m.docid)
        if m.base_ga in text:
            row["file"] = True                         # the repository has the full transcription
            row["pages"] = text[m.base_ga]["pages"]
            if text[m.base_ga]["commentary"]:
                row["commentary"] = True
        if m.base_ga in kept or m.parent_ga in kept:
            row["kept"] = kept.get(m.base_ga) or kept[m.parent_ga]
        if m.base_ga in hands:
            row["hands"] = hands[m.base_ga]
        if m.base_ga in when:
            row["hands_when"] = when[m.base_ga]
        if m.base_ga in notes:
            row["note"] = notes[m.base_ga]
        if m.base_ga in fixed:
            row["fixed"] = [fixed[m.base_ga]["to_byzantine"], fixed[m.base_ga]["to_alexandrian"]]
        out.append(row)
    return out


# ---------------------------------------------------------------- verses

def verse_rows(con, elsewhere: dict[str, dict[str, str]]) -> list[dict]:
    not_printed = set(missing_verses(Path(con.execute("PRAGMA database_list").fetchone()[2])))
    voting = load_config()["metrics"]["voting_groups"]
    divided = dict(con.execute("""SELECT verse_id, count(*) FROM metrics_unit WHERE kind<>'split'
                                  AND contains(group_reading, '=divided') GROUP BY 1""").fetchall())
    against = dict(con.execute("""SELECT verse_id, count(*) FROM metrics_unit WHERE kind='edition'
                                  GROUP BY 1""").fetchall())
    noted = {verse_id(n["verse"]) for n in _json("data/curated/notes.json")["notes"]}
    out = []
    for v in con.execute("SELECT * FROM metrics_verse ORDER BY chapter, verse").df().itertuples():
        row = dict(id=v.verse_id, c=int(v.chapter), v=int(v.verse), words=int(v.words),
                   d=_r(v.between), lo=_r(v.lo), hi=_r(v.hi), wd=_r(v.within), all=_r(v.all),
                   split=int(v.n_split), places=int(v.n_variable), text=int(v.n_text),
                   omit=int(v.n_omit), early=int(v.n_early), early_omit=int(v.n_early_omit))
        if v.verse_id in divided:
            row["divided"] = int(divided[v.verse_id])
        if v.verse_id in against:
            row["edition"] = int(against[v.verse_id])
        if elsewhere.get(v.verse_id):
            row["elsewhere"] = elsewhere[v.verse_id]
        groups = {g: [int(getattr(v, f"omit_{g}")), int(getattr(v, f"text_{g}"))] for g in voting}
        if any(o for o, _ in groups.values()):
            row["omit_by"] = groups
        why = []
        if v.thin_early:
            why.append(f"{int(v.n_early)} early manuscript{'' if v.n_early == 1 else 's'} with text")
        if v.thin_groups:
            why.append(f"{int(v.n_groups)} of {len(voting)} groups with text")
        if why:
            row["thin"] = "; ".join(why)
        if v.short:
            row["short"] = True
        if v.verse_id in noted:
            row["note"] = True
        if v.verse_id in not_printed:
            row["not_in_sbl"] = True
        out.append(row)
    return out


# ---------------------------------------------------------------- chapters

def _readings(rd: pd.DataFrame, wits: dict, correctors: dict, implied: list[str], change: dict,
              skip: dict, doubtful: set, exact: int | None) -> list[dict]:
    """Readings of one place: base first, then by support. Spellings are listed inside their reading."""
    groups: dict[str, dict] = {}
    for r in rd.itertuples():
        w = wits.get((r.app_id, r.reading_id), [])
        c = correctors.get((r.app_id, r.reading_id), [])
        key = r.reading_group if r.status == "text" else f"{r.status}:{shown(r.reading_text)}"
        if not (w or c or key == "base"):
            continue
        g = groups.setdefault(key, dict(key=key, forms={}, c=set()))
        text = "" if r.reading_type in ("om", "om_verse") else shown(r.reading_text)
        g["forms"].setdefault(text, [set(), r.reading_type == "subreading"])[0].update(w)
        g["c"].update(c)
        if r.status != "text":
            g["note"] = {"lesson_frame": "lectionary", "ambiguous": "unclear"}.get(r.status, r.status)
    out = []
    for key, g in groups.items():
        # The edited form of a reading leads; its spellings follow by support.
        forms = sorted(g["forms"].items(), key=lambda f: (f[1][1], -len(f[1][0]), f[0]))
        everyone = set().union(*(f[1][0] for f in forms))
        if key == "base":
            everyone |= set(implied)
        row = dict(key=key, t=forms[0][0], n=len(everyone), w=sorted(everyone))
        if everyone & doubtful:
            row["vid"] = sorted(everyone & doubtful)      # letters damaged, reading probable
        if key == "base":
            row["base"] = True
            if implied:
                row["implied"] = len(implied)
                row["exact"] = exact                  # how many have the printed words throughout
        if len(forms) > 1:
            row["forms"] = [dict(t=t, w=sorted(w)) for t, (w, _) in forms if w]
        if g["c"]:
            row["c"] = sorted(g["c"])
        if "note" in g:
            row["note"] = g["note"]
        app = rd.app_id.iloc[0]
        if (app, key) in change:
            row["change"] = change[app, key]
        if not row["t"] and app in skip:
            row["skip"] = skip[app]
        out.append(row)
    return sorted(out, key=lambda r: ("note" in r, not r.get("base"), -r["n"], r["t"]))


def _exact(con, chapter: int) -> dict[str, int]:
    """Longer stretch -> manuscripts that leave it unchanged as a whole and have the printed words, whole and
    legible, at every smaller place inside it."""
    return dict(con.execute("""
        WITH big AS (SELECT * FROM units WHERE is_overlay AND app_type='main' AND chapter=?),
             whole AS (SELECT app_id, base_ga FROM implied_base JOIN big USING (app_id)
                       UNION SELECT app_id, base_ga FROM pick JOIN big USING (app_id)
                             WHERE reading_group='base' AND status='text'),
             inside AS (SELECT b.app_id, s.app_id AS part, count(*) OVER (PARTITION BY b.app_id) AS parts
                        FROM big b JOIN units s ON s.verse_id=b.verse_id AND s.app_type='main'
                             AND NOT s.is_overlay AND s.app_from>=b.app_from AND s.app_to<=b.app_to),
             kept AS (SELECT i.app_id, p.base_ga FROM inside i JOIN pick p ON p.app_id=i.part
                      WHERE p.status='text' AND p.reading_group='base'
                      GROUP BY i.app_id, p.base_ga, i.parts HAVING count(*)=i.parts)
        SELECT w.app_id, count(k.base_ga) FROM whole w
        LEFT JOIN kept k USING (app_id, base_ga) GROUP BY 1 ORDER BY 1""", [chapter]).fetchall())


def _corrected(glosses: dict, lemmas: dict[str, str]) -> dict[str, list[dict]]:
    """verse -> what was changed there against the published collation, in words, and the copies moved."""
    out: dict[str, list[dict]] = {}
    for app_id, c in source_corrections.load().items():
        hands, means = source_corrections.hands(c), glosses.get(app_id, {}).get("readings", {})
        first = [h.base_ga for h in hands if h.hand == "firsthand"]
        later = [h.base_ga for h in hands if h.hand != "firsthand"]
        named = lambda word, key: word + (f", “{means[key]}”" if key in means else "")          # noqa: E731
        who = " and ".join(x for x in (
            f"{len(first)} manuscripts" if len(first) > 1 else first[0] if first else "",
            f"the correctors of {len(later)}{' others' if first else ''}" if len(later) > 1 else
            f"the corrector of {later[0]}" if later else "") if x)
        one, absent = len(hands) == 1, source_corrections.NO_WORD
        source = f"The transcription{'' if one else 's'} by the same project ha{'s' if one else 've'} "
        each = "" if one else ", in both of them" if len(hands) == 2 else ", in every one of them"
        if c["from"] == absent:
            said = (f"without {named(c['to'], c['to'])}", f"the word: {c['written']}{each}", f"with {c['to']}")
        elif c["to"] == absent:
            said = (f"under {named(c['from'], c['from'])} in place of {lemmas[app_id]}",
                    f"{c['written']}, without {lemmas[app_id]}{each}", f"without {lemmas[app_id]}")
        else:
            said = f"under {named(c['from'], c['from'])}", named(c["written"], c["to"]) + each, f"under {c['to']}"
        text = (f"The published collation lists {who} {said[0]}. {source}{said[1]}. "
                f"This site counts {'it' if one else 'them'} {said[2]}.")
        out.setdefault(app_id.split("/")[0], []).append(
            dict(unit=app_id.split("/")[1], text=text, first=first, later=later))
    return out


def chapter_detail(con, chapter: int, english: dict, latin: dict, accents: dict, change: dict,
                   skip: dict, glosses: dict) -> dict:
    units = con.execute("""
        SELECT u.*, m.kind, m.between, m.n, m.group_reading, m.counted, s.reading_group AS sbl
        FROM units u LEFT JOIN metrics_unit m USING (app_id)
        LEFT JOIN sblgnt s ON s.app_id=u.app_id AND s.matched
        WHERE u.chapter=? AND u.app_type='main'
        ORDER BY u.verse, u.app_from, u.app_to""", [chapter]).df()
    readings = con.execute("""SELECT r.* FROM readings r JOIN units u USING (app_id)
        WHERE u.chapter=? AND u.app_type='main' AND r.status IN ('text','ambiguous','lesson_frame')
        ORDER BY r.app_id, r.reading_id""", [chapter]).df()
    wits: dict = {}
    for a, r, g in con.execute("""SELECT p.app_id, p.reading_id, p.base_ga FROM pick p
            JOIN units u USING (app_id) WHERE u.chapter=? AND p.status<>'divided'
            ORDER BY 1,2,3""", [chapter]).fetchall():
        wits.setdefault((a, r), []).append(g)
    split_lessons: dict = {}
    for a, g in con.execute("""SELECT app_id, base_ga FROM pick JOIN units USING (app_id)
                               WHERE chapter=? AND status='divided'""", [chapter]).fetchall():
        split_lessons.setdefault(a, []).append(g)
    correctors: dict = {}
    for a, r, w in con.execute("""SELECT DISTINCT a.app_id, a.reading_id, a.witness_raw
            FROM attestation a JOIN units u USING (app_id)
            WHERE u.chapter=? AND a.hand='corrector' ORDER BY 1,2,3""", [chapter]).fetchall():
        correctors.setdefault((a, r), []).append(w)
    implied: dict = {}
    for a, g in con.execute("""SELECT app_id, base_ga FROM implied_base JOIN units USING (app_id)
                               WHERE chapter=? ORDER BY 1,2""", [chapter]).fetchall():
        implied.setdefault(a, []).append(g)
    doubtful: dict = {}
    for a, g in con.execute("""SELECT DISTINCT a.app_id, a.base_ga FROM attestation a
            JOIN units USING (app_id) JOIN pick p USING (app_id, reading_id, base_ga)
            WHERE chapter=? AND a.hand='firsthand' AND a.videtur ORDER BY 1,2""", [chapter]).fetchall():
        doubtful.setdefault(a, set()).add(g)
    exact = _exact(con, chapter)
    omit: dict = {}
    for v, g, c in con.execute("""SELECT verse_id, base_ga, supplied_by_corrector FROM verse_omission
                                  ORDER BY 1,2""").fetchall():
        omit.setdefault(v, []).append((g, c))
    notes: dict = {}
    for n in _json("data/curated/notes.json")["notes"]:
        notes.setdefault(verse_id(n["verse"]), []).append(
            {k: n[k] for k in ("title", "text", "units")})
    corrected = _corrected(glosses, dict(con.execute("SELECT app_id, lemma_text FROM units").fetchall()))
    by_app = {k: g for k, g in readings.groupby("app_id")}

    verses = []
    for (no, vid), vu in units.groupby(["verse", "verse_id"]):
        present = sorted({g for a in vu.app_id for r in by_app.get(a, readings.iloc[:0]).reading_id
                          for g in wits.get((a, r), [])})
        slots, cards = [], []
        for u in vu.itertuples():
            varies = u.kind in KIND_WITH_CARD
            lesson = bool((by_app[u.app_id].status == "lesson_frame").any()) if u.app_id in by_app else False
            card = varies or (u.spelling_varies and not u.is_overlay) or (lesson and not u.is_overlay)
            if not u.is_overlay and (card or not u.is_gap):
                slots.append([_accented(u, accents.get(vid, {})), len(cards) if card else None])
            if not card:
                continue
            rd = _readings(by_app[u.app_id], wits, correctors, implied.get(u.app_id, []),
                           change, skip, doubtful.get(u.app_id, set()), exact.get(u.app_id))
            if u.is_overlay and not varies:
                continue
            names = {r.pop("key"): r["t"] for r in rd}   # one reading, one spelling to call it by
            seen = set().union(*(r["w"] for r in rd))
            c = dict(id=u.app_id.split("/")[1], lemma="" if u.is_gap else u.lemma_text,
                     kind=u.kind if varies else "lectionary" if lesson and not u.spelling_varies else "spelling",
                     n=int(u.n), d=_r(u.between, 3), r=rd)
            if u.is_overlay:
                c["over"] = True
            lessons = sorted(split_lessons.get(u.app_id, []))
            if lessons:
                c["lessons"] = lessons       # lectionaries whose lessons disagree with each other
            gone = [g for g in present if g not in seen]
            if gone:
                c["gone"] = gone             # has text in this verse, no usable reading here
            if varies and u.group_reading:
                c["lead"] = _leads(u.group_reading, names)
            if isinstance(u.sbl, str) and u.sbl != "base":
                c["sbl"] = names[u.sbl] if u.sbl in names else _text_of(by_app[u.app_id], u.sbl)
            gloss = glosses.get(u.app_id)
            if gloss:
                for r in rd:
                    if gloss["readings"].get(r["t"]) and "note" not in r:
                        r["g"] = gloss["readings"][r["t"]]
                if gloss["same"]:
                    c["same"] = True         # the readings differ in Greek and not in English
            for r in rd:                     # the base reading's witnesses are everyone else
                if r.get("base"):
                    r.pop("w")
            cards.append(c)
        row = dict(v=int(no), en=english.get(vid), slots=slots, units=cards, present=present)
        if vid in omit:
            row["omit"] = [g for g, _ in omit[vid]]
            supplied = [g for g, c in omit[vid] if c]
            if supplied:
                row["omit_supplied"] = supplied
        if vid in notes:
            row["notes"] = notes[vid]
        if vid in corrected:
            row["corrected"] = corrected[vid]
        if vid in latin:
            row["latin"] = latin[vid]
        verses.append(row)
    return dict(chapter=chapter, verses=verses)


# ---------------------------------------------------------------- places

SENSE = ("word", "added", "omitted", "rewritten")     # kinds of change that can alter the sense


def place_rows(chapters: list[dict]) -> list[dict]:
    """Every place where groups lead with different readings, are divided, or agree against the printed
    text, every place where the two modern editions differ, and every place with a note."""
    out = []
    for ch in chapters:
        for v in ch["verses"]:
            titles = {u.split("/")[1]: n["title"] for n in v.get("notes", []) for u in n["units"]}
            for u in v["units"]:
                if u["kind"] not in ("split", "divided", "edition") and u["id"] not in titles and ("sbl" not in u or u.get("over")):
                    continue                           # a stretch only repeats what its parts show
                other = [r for r in u["r"] if not r.get("base") and "note" not in r]
                if not other:
                    continue
                leads = [t for t in u.get("lead", {}).values() if t is not None and t != u["r"][0]["t"]]
                change = {r["t"]: r.get("change") for r in other}
                top = next((r for r in other if r["t"] in leads), other[0])
                row = dict(c=ch["chapter"], v=v["v"], u=u["id"], k=u["kind"], t=u["lemma"], n=u["n"],
                           nb=u["r"][0]["n"], o=top["t"], no=top["n"], ch=top.get("change"),
                           lead={g: 0 if t == u["r"][0]["t"] else 1 if t == top["t"] else None if t is None else 2
                                 for g, t in u.get("lead", {}).items()})
                # The kind of change in each group's leading reading, against the printed text.
                kinds = {g: change.get(t) for g, t in u.get("lead", {}).items() if t in leads}
                if kinds:
                    row["by"] = kinds
                # Readings the two columns do not show: a third leading one, and what the SBL edition prints.
                edition = None if u.get("over") else u.get("sbl")
                more = [r for r in other if r["t"] not in (u["r"][0]["t"], top["t"])
                        and (r["t"] in leads or r["t"] == edition)]
                if more:
                    row["more"] = [dict(t=r["t"], n=r["n"], **({"g": r["g"]} if "g" in r else {}),
                                        groups=[g for g, t in u.get("lead", {}).items() if t == r["t"]])
                                   for r in more]
                for key, r in (("g", u["r"][0]), ("go", top)):
                    if "g" in r:
                        row[key] = r["g"]
                if u.get("same"):
                    row["same"] = True
                if u.get("over"):
                    row["exact"] = u["r"][0].get("exact", u["r"][0]["n"])
                if u["id"] in titles:
                    row["title"] = titles[u["id"]]
                if "sbl" in u and not u.get("over"):
                    row["sbl"] = u["sbl"]
                out.append(row)
    return out


def known_rows(chapters: list[dict]) -> list[dict]:
    """Who reads what at the places with a note: readings with their witnesses."""
    out = []
    for ch in chapters:
        for v in ch["verses"]:
            for n in v.get("notes", []):
                for u in v["units"]:
                    if u["id"] not in {x.split("/")[1] for x in n["units"]}:
                        continue
                    other = {w for r in u["r"] for w in r.get("w", [])} | set(u.get("gone", []))
                    out.append(dict(c=ch["chapter"], v=v["v"], u=u["id"], title=n["title"], r=[
                        dict(t=r["t"], w=r["w"] if not r.get("base") else [w for w in v["present"] if w not in other],
                             **{k: r[k] for k in ("g", "vid") if k in r},
                             **({"whole": True} if r.get("exact", r["n"]) < r["n"] else {})) for r in u["r"] if "note" not in r]))
    return out


def search_rows(chapters: list[dict]) -> list[dict]:
    """Words of every verse for the search box: English, printed Greek, and the readings beside it."""
    return [dict(c=ch["chapter"], v=v["v"], en=v["en"] or "",
                 g=" ".join(plain(w) for t, _ in v["slots"] for w in t.split()),
                 x=sorted({r["t"] for u in v["units"] for r in u["r"] if r["t"] and not r.get("base")
                           and "note" not in r}))
            for ch in chapters for v in ch["verses"]]


def _accented(u, accents: dict[int, str]) -> str:
    """The unit's base words, accented where SBLGNT has the same word in the same place."""
    if u.is_gap:
        return ""
    return " ".join(accents.get(int(u.app_from) // 2 + i, w) for i, w in enumerate(u.lemma_text.split()))


def _text_of(rd: pd.DataFrame, group: str) -> str:
    """The edited text of a reading group ('' for an omission)."""
    g = rd[(rd.reading_group == group) & (rd.status == "text")]
    g = g[g.reading_type != "subreading"] if (g.reading_type != "subreading").any() else g
    first = g.iloc[0]
    return "" if first.reading_type in ("om", "om_verse") else shown(first.reading_text)


def _leads(group_reading: str, names: dict[str, str]) -> dict:
    """Leading reading text per voting group; None where the group has no clear majority."""
    pairs = (p.split("=", 1) for p in group_reading.split(";"))
    return {g: None if r == "divided" else names[r] for g, r in pairs}


# ---------------------------------------------------------------- overview

def _edition_rows(con, glosses: dict) -> list[dict]:
    """Places where the manuscripts most often differ from the printed text and agree on what to read."""
    df = con.execute("""
        SELECT m.app_id, u.chapter, u.verse, u.lemma_text, u.is_gap, m.departure, m.n, m.n_variant
        FROM metrics_unit m JOIN units u USING (app_id)
        WHERE NOT u.is_overlay ORDER BY m.departure DESC, m.app_id LIMIT ?""", [LIST_LENGTH]).df()
    out = []
    for u in df.itertuples():
        rd = con.execute("SELECT * FROM readings WHERE app_id=? ORDER BY reading_id", [u.app_id]).df()
        top, n = con.execute("""SELECT reading_group, count(*) AS n FROM scored WHERE app_id=?
            AND reading_group<>'base' GROUP BY 1 ORDER BY n DESC, 1 LIMIT 1""", [u.app_id]).fetchone()
        row = dict(c=int(u.chapter), v=int(u.verse), unit=u.app_id.split("/")[1],
                   base="" if u.is_gap else u.lemma_text, n_base=int(u.n - u.n_variant),
                   top=_text_of(rd, top), n_top=int(n), n=int(u.n))
        english = glosses.get(u.app_id, {"readings": {}})["readings"]
        out.append(row | {k: english[row[t]] for k, t in (("g", "base"), ("gt", "top")) if row[t] in english})
    return out


def _latin() -> dict:
    """Verses some Latin Gospel copies leave out. Canon tables quote openings only, so they are out.
    Copies come in the order of their Vetus Latina number."""
    from john_tc.ingest.versions import latin_presence, latin_witnesses

    known = latin_witnesses()
    tables = {w["siglum"] for w in known if w["canon_table"]}
    order = {w["siglum"]: i for i, w in enumerate(known)}
    about = {w["siglum"]: {k: w[k] for k in ("siglum", "name", "letter", "date") if w[k]} for w in known}
    df = latin_presence()
    out = {}
    for vid, g in df[~df.siglum.isin(tables)].groupby("verse_id"):
        lacks = [about[s] for s in sorted(g[g.state == "lacks"].siglum, key=order.get)]
        if lacks:
            out[vid] = dict(lacks=lacks, has=int((g.state == "has").sum()))
    return out


def summary(con, verses: list[dict], witnesses: list[dict], results: dict, glosses: dict) -> dict:
    cfg = load_config()
    dash, m, gospel = cfg["dashboard"], cfg["metrics"], results["disagreement"]["between"]
    chapters = [dict(c=int(c.chapter), verses=int(c.n_verses), words=int(c.words), d=_r(c.between),
                     lo=_r(c.lo), hi=_r(c.hi), wd=_r(c.within), all=_r(c.all), split=int(c.n_split),
                     rank=int(c.rank), rank_lo=int(c.rank_lo), rank_hi=int(c.rank_hi),
                     versus=c.versus_gospel, outside=bool(c.lo > gospel or c.hi < gospel))
                for c in con.execute("SELECT * FROM metrics_chapter ORDER BY chapter").df().itertuples()]
    ranked = sorted((v for v in verses if not v.get("short") and "thin" not in v), key=lambda v: (-v["d"], v["c"], v["v"]))
    omitted = sorted((v for v in verses if v["omit"]), key=lambda v: (-v["omit"], v["c"], v["v"]))
    groups: dict[str, dict] = {}
    for w in witnesses:
        g = groups.setdefault(w["group"], dict(n=0, votes=0))
        g["n"] += 1
        g["votes"] += w["votes"]
    ref = lambda v: dict(c=v["c"], v=v["v"])                                         # noqa: E731
    return dict(
        corpus=results["corpus"], gospel=results["disagreement"], chapters=chapters, groups=groups,
        early_until=dash["early_witness_max_date"], lost_min=dash["lost_min_verses"],
        chart=dict(early=dash["chart_early"], unplaced=dash["chart_unplaced"]),
        contested=dict(manuscripts=cfg["genealogy"]["min_extant"], most=cfg["genealogy"]["max_modal"]),
        byz_min=cfg["families"]["byz_min"], dated=sum("dated" in w for w in witnesses), heat_breaks=dash["heat_breaks"],
        omit_breaks=dash["omit_breaks"],
        min_words=m["min_words_ranked"], min_diag=cfg["families"]["min_diagnostic"],
        most=[ref(v) for v in ranked[:LIST_LENGTH]],
        omitted=[ref(v) for v in omitted[:2 * LIST_LENGTH]],
        edition=_edition_rows(con, glosses), corrections=results["corrections"], checks=results["checks"],
        changes=results["changes"],
        corrected=[dict(zip("cv", source_corrections.reference(a)), u=a.split("/")[1], n=len(c["witnesses"]))
                   for a, c in source_corrections.load().items()],
        median_agreement=results["median_agreement"], findings=results["findings"], more_findings=results["more_findings"],
        **{k: _json("data/curated/literature.json")[k] for k in ("selection", "not_covered", "dates")}, uncollated=results["uncollated"], divided_below=m["divided_below"],
        translation="World English Bible (public domain)")


# ---------------------------------------------------------------- downloads

def downloads(con, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)

    def write(name: str, sql: str) -> None:
        cur = con.execute(sql)
        with open(out / name, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow([d[0] for d in cur.description])
            for row in cur.fetchall():
                w.writerow([round(x, 4) if isinstance(x, float) else x for x in row])

    write("verses.csv", """SELECT chapter, verse, words, between, lo AS between_lo, hi AS between_hi,
        within, "all" AS all_manuscripts, n_split, n_variable, n_text, n_omit, n_early, n_early_omit,
        thin FROM metrics_verse ORDER BY chapter, verse""")
    write("places.csv", """SELECT m.app_id, m.chapter, m.verse, m.app_from::INT AS app_from,
        m.app_to::INT AS app_to, u.lemma_text AS base_text, m.is_overlay, m.n AS n_manuscripts,
        m.n_variant, m.kind, m.between AS chance_between, m.within AS chance_within, m.departure, m.counted, m.group_reading,
        s.reading_group AS sblgnt_reading
        FROM metrics_unit m JOIN units u USING (app_id) LEFT JOIN sblgnt s USING (app_id)
        WHERE m.kind<>'none' ORDER BY m.chapter, m.verse, m.app_from, m.app_to""")
    write("readings.csv", """SELECT r.app_id, r.reading_id, r.reading_group, r.status, r.reading_type,
        r.reading_text, count(p.base_ga)
            + CASE WHEN r.reading_id='a@1' THEN coalesce(any_value(i.n), 0) ELSE 0 END AS n_first_hands,
        string_agg(p.base_ga, ' ' ORDER BY p.base_ga) FILTER (WHERE r.reading_id<>'a@1') AS first_hands,
        string_agg(p.base_ga, ' ' ORDER BY p.base_ga) FILTER (WHERE v.base_ga IS NOT NULL) AS uncertain
        FROM readings r JOIN metrics_unit m ON m.app_id=r.app_id AND m.kind<>'none'
        LEFT JOIN pick p ON p.app_id=r.app_id AND p.reading_id=r.reading_id AND p.status<>'divided'
        LEFT JOIN (SELECT DISTINCT app_id, reading_id, base_ga FROM attestation
                   WHERE hand='firsthand' AND videtur) v
            ON v.app_id=p.app_id AND v.reading_id=p.reading_id AND v.base_ga=p.base_ga
        LEFT JOIN (SELECT app_id, count(*) AS n FROM implied_base GROUP BY 1) i ON i.app_id=r.app_id
        WHERE r.status IN ('text','ambiguous','lesson_frame')
        GROUP BY 1,2,3,4,5,6 ORDER BY 1,2""")
    write("witnesses.csv", """SELECT base_ga AS witness, 'GA ' || base_ga AS siglum, parent_ga AS manuscript,
        family AS "group", family_source AS group_source, subgroup, votes, date_early, date_late, n_verses,
        n_units, n_diag AS n_diagnostic, n_byz AS n_byzantine_side, n_early AS n_alexandrian_side
        FROM witness_metadata ORDER BY base_ga""")
    _add_columns(out / "witnesses.csv")
    (out / "README.md").write_text(_DICTIONARY, encoding="utf-8")


def _add_columns(path: Path) -> None:
    """Name, kind, place of keeping and the source of the date, from the curated files."""
    names, kept, dated = _json("data/curated/witness_names.json"), holdings(), load_curated()
    with open(path, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        ga, whole = r["witness"], r["manuscript"]
        r |= dict(name=names.get(ga) or names.get(whole, ""), kind=kind_of(whole),
                  kept_in=kept.get(ga) or kept.get(whole) or "",
                  date_source=dated[ga]["source"] if ga in dated else "INTF Liste" if r["date_early"] else "")
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


_DICTIONARY = """# Downloads

All tables are UTF-8 CSV, derived from the IGNTP/INTF collation of John (version 1.0, 2016; CC BY-NC
2.5) with changes: see the Method page. Manuscripts that the collation lists under a reading they do not
have, by its own project's transcriptions, are moved to the right one; the verse pages concerned say so, and
`data/curated/source_corrections.json` in the repository lists them. Cite the collation as well as this site. Licence: CC BY-NC 4.0.

Spreadsheet programs turn `01` into 1 and `10-12` into a date. Import the file with every column as text,
or use the column `siglum` (`GA 01`).

## verses.csv: one row per verse

- `chapter`, `verse`, `words`: address, and the number of words in the printed text.
- `between`: expected number of places per 100 words where two manuscripts from different groups differ;
  `between_lo`, `between_hi`: its 95% interval.
- `within`: the same for two manuscripts of one group; `all_manuscripts`: for any two.
- `n_split`: places where groups have different leading readings. `n_variable`: places with any
  substantive variation.
- `n_text`, `n_omit`: manuscripts that have or leave out the verse; `n_early`, `n_early_omit`: the same
  for early ones.
- `thin`: why there is little evidence, where that is so.

## places.csv: one row per place of variation

- `app_id`: book, chapter, verse / first-last address. `chapter`, `verse`, `app_from`, `app_to`: the same
  in parts. Even numbers are words, odd numbers the spaces between.
- `base_text`: the printed text, `om` where it has nothing.
- `is_overlay`: a longer stretch lying over other places.
- `n_manuscripts`: manuscripts compared here. `n_variant`: those that differ from the printed text.
  `departure`: their share.
- `kind`: split (groups differ), divided (a group has no clear majority), edition (the groups agree
  against the printed text), minor, single (one manuscript).
- `chance_between`, `chance_within`: chance from 0 to 1 that two manuscripts from different groups, or
  of one group, differ here.
- `counted`: whether the place enters the sums. Overlapping places are never summed together.
- `group_reading`: the leading reading of each group. `sblgnt_reading`: the reading the SBL Greek New
  Testament prints.

## readings.csv: every reading at those places

- `app_id`, `reading_id`: place and reading. Readings with the same `reading_group` differ in spelling only.
- `status`: text, ambiguous (damage that fits more than one reading), lesson_frame (opening of a church
  lesson). Only text is scored. `reading_type`: om (words left out), om_verse, subreading (a spelling), or
  empty.
- `reading_text`: the words, without accents.
- `n_first_hands`: number of manuscripts whose first hand has the reading. `first_hands` lists them. For
  the printed reading (`a@1`) only the number is given, and its witnesses are the manuscripts with text
  that appear under no other reading. On a longer stretch (`is_overlay`) that number counts the
  manuscripts that do not change the stretch as a whole. They can differ inside it, at the smaller places.
- `uncertain`: manuscripts among them whose letters are damaged, so that the reading is probable only.
- Manuscripts that have the passage more than once, with different readings, are left out there.

## witnesses.csv: one row per witness

- `witness`, `siglum`, `manuscript`: number, number with GA, and the manuscript it belongs to. A supplement
  (`032S`, replacement leaves) is listed apart from its manuscript.
- `name`, `kind`, `kept_in`: name, kind of book, and library as far as the sources give it.
- `group`, `group_source`, `subgroup`, `votes`: group, where the placing comes from (a published list or
  the test on the Method page), and whether the witness counts in group comparisons.
- `date_early`, `date_late`, `date_source`: years between which it was copied, and who says so.
- `n_verses`, `n_units`: verses and places with text.
- `n_diagnostic`: places with text where the Byzantine and early Alexandrian consensus differ.
  `n_byzantine_side`, `n_alexandrian_side`: how often it has each side's reading there.

## Tree files

- `john_witnesses.nex`: distances between manuscripts, for SplitsTree and similar programs (NEXUS).
- `john_witnesses_characters.nex`: the readings themselves, one column per place (NEXUS).
- `john_witnesses_nj.nwk`: the tree on the manuscripts page (Newick, neighbour joining).
"""


# ---------------------------------------------------------------- export

def export(results: dict, out_dir: Path | None = None, db_path: Path | None = None) -> Path:
    """Write site/data, site/downloads and the verse pages. `results` is reports/results.json (see pipeline.py)."""
    from john_tc.metrics.genealogy import nearest

    cfg = load_config()
    db_path = db_path or cfg.path("collation_db")
    if results["store"] != fingerprint(db_path):
        raise SystemExit("The store has changed since reports/results.json was written, or its checks "
                         "failed. Run `python -m john_tc.pipeline`.")
    words = compare(db_path)
    if open_ := unexplained(words):
        raise SystemExit("Words under “As written in” differ from the collation without a reason, nothing was written: "
                         + "; ".join(open_))
    out_dir = out_dir or cfg.root / "site" / "data"
    (out_dir / "chapters").mkdir(parents=True, exist_ok=True)
    english = _json("data/raw/translations/web_john.json")["verses"]
    near, latin, accents = nearest(db_path), _latin(), accented(db_path)
    change = {(r.app_id, r.reading_group): r.change for r in reading_classes(db_path).itertuples()}
    skip = {r.app_id: r.skip for r in omissions(db_path).itertuples() if isinstance(r.skip, str)}
    con = duckdb.connect(str(db_path), read_only=True)
    con.execute("SET threads=1")                       # stable order inside aggregates
    verses = verse_rows(con, results["elsewhere_by_verse"])
    witnesses = witness_rows(con, near, results["corrections"])
    glosses = _json("data/curated/glosses.json")["places"]
    chapters = [chapter_detail(con, c, english, latin, accents, change, skip, glosses)
                for c in range(1, cfg["corpus"]["n_chapters"] + 1)]
    files = {f"chapters/{ch['chapter']}.json": ch for ch in chapters}
    files |= {"verses.json": verses, "witnesses.json": witnesses, "places.json": place_rows(chapters),
              "known.json": known_rows(chapters), "search.json": search_rows(chapters),
              "notes.json": _json("data/curated/notes.json")} | written.files(words)
    top = summary(con, verses, witnesses, results, glosses)
    top["latin"] = {v: dict(lacks=len(x["lacks"]), has=x["has"]) for v, x in latin.items()}
    downloads(con, out_dir.parent / "downloads")
    con.close()

    tree = cfg.path("reports") / "genealogy" / "witness_tree.json"
    if tree.exists():
        files["tree.json"] = json.loads(tree.read_text(encoding="utf-8"))
    text = {k: json.dumps(v, ensure_ascii=False, separators=(",", ":")) for k, v in files.items()}
    digest = hashlib.sha256("".join(text[k] for k in sorted(text)).encode()).hexdigest()
    top["version"] = {"code": version("john-tc"), "data": digest[:10]}
    text["summary.json"] = json.dumps(top, ensure_ascii=False, separators=(",", ":"))
    for name, body in text.items():
        (out_dir / name).parent.mkdir(parents=True, exist_ok=True)
        (out_dir / name).write_text(body, encoding="utf-8")
    for fn in ("john_witnesses.nex", "john_witnesses_characters.nex", "john_witnesses_nj.nwk"):
        src = cfg.path("reports") / "genealogy" / fn
        if src.exists():
            shutil.copy(src, out_dir.parent / "downloads" / fn)
    verse_pages.write(out_dir.parent, chapters, verses, witnesses, top)
    return out_dir


def main() -> None:
    results = json.loads((load_config().path("reports") / "results.json").read_text(encoding="utf-8"))
    out = export(results)
    total = sum(f.stat().st_size for f in out.rglob("*.json"))
    print(f"Exported site data to {out} ({total / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
