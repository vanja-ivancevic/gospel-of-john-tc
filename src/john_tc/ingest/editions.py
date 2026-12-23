"""Which reading does the SBL Greek New Testament print at each unit?

The apparatus is collated against its own base text, which follows NA28 but also prints John 5:3b-4
so that those words can be collated. SBLGNT (via MorphGNT, already in data/raw/morphgnt) is a second,
independent and openly licensed edition. It is aligned to the base word by word, and the words it has
under a unit are matched to that unit's readings.
"""
from __future__ import annotations

import json
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from john_tc.config import load_config

# Spelling differences that no apparatus treats as variants: movable nu and elision. Movable nu stands
# after -σι (-ξι, -ψι), in ἐστί and after a final -ε. Words that lose their sense without the nu are kept
# whole, and so are infinitives in -ειν.
_KEEP_NU = {"μεν", "ουδεν", "μηδεν", "ουθεν", "μηθεν"}
_ELISIONS = {"αλλα": "αλλ", "δε": "δ", "απο": "απ", "υπο": "υπ", "επι": "επ", "δια": "δι",
             "κατα": "κατ", "μετα": "μετ", "παρα": "παρ", "ουδε": "ουδ", "ουχ": "ουκ", "αφ": "απ",
             "υφ": "υπ", "εφ": "επ", "καθ": "κατ", "μεθ": "μετ", "ουτως": "ουτω"}


def plain(word: str) -> str:
    """Lower case, no accents, breathings, punctuation or apostrophes; final sigma as sigma."""
    s = unicodedata.normalize("NFD", word.lower())
    return "".join(c for c in s if c.isalpha() and not unicodedata.combining(c)).replace("ς", "σ")


def fold(word: str) -> str:
    w = plain(word)
    w = _ELISIONS.get(w, w)
    movable = w == "εστιν" or w[-3:] in ("σιν", "ξιν", "ψιν") or (w[-2:] == "εν" and w not in _KEEP_NU)
    return w[:-1] if len(w) > 2 and movable else w


def sblgnt_verses() -> dict[str, list[str]]:
    path = load_config().path("morphgnt") / load_config()["stylometry"]["books"]["Jn"]
    out: dict[str, list[str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        ref, _pos, _parse, text, *_ = line.split()
        out.setdefault(f"B04K{int(ref[2:4])}V{int(ref[4:6])}", []).append(plain(text))
    return out


def _base_words(units: pd.DataFrame) -> list[str]:
    """The base text of one verse in order, read off the word-by-word units."""
    at: dict[int, str] = {}
    for u in units.itertuples():
        if not u.is_gap and u.app_from % 2 == 0 and u.app_to % 2 == 0:
            words = u.lemma_text.split()
            if len(words) == (u.app_to - u.app_from) // 2 + 1:
                at.update({u.app_from // 2 + i: w for i, w in enumerate(words)})
    return [at.get(i, "") for i in range(1, max(at, default=0) + 1)]


def base_text(db_path: Path | None = None) -> dict[str, list[str]]:
    """The base text of every verse, word by word, in order."""
    units = _units(db_path)
    order = dict.fromkeys(units.verse_id)
    by = {v: _base_words(g) for v, g in units.groupby("verse_id")}
    return {v: by[v] for v in order}


def _units(db_path: Path | None) -> pd.DataFrame:
    con = duckdb.connect(str(db_path or load_config().path("collation_db")), read_only=True)
    df = con.execute("""SELECT app_id, verse_id, app_from::INT AS app_from, app_to::INT AS app_to,
                               lemma_text, is_gap FROM units
                        WHERE app_type='main' ORDER BY chapter, verse, app_from, app_to""").df()
    con.close()
    return df


def accented(db_path: Path | None = None) -> dict[str, dict[int, str]]:
    """The collation prints no accents. verse_id -> {word number (from 1): accented form} for every base
    word SBLGNT has in the same place with the same letters. The verses it leaves out take theirs from
    data/curated/accents.json; the rest stay as they are."""
    path = load_config().path("morphgnt") / load_config()["stylometry"]["books"]["Jn"]
    words: dict[str, list[str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        ref, _pos, _parse, _text, word, *_ = line.split()
        words.setdefault(f"B04K{int(ref[2:4])}V{int(ref[4:6])}", []).append(word)
    curated = load_config().root / "data" / "curated" / "accents.json"
    for ref, text in json.loads(curated.read_text(encoding="utf-8"))["verses"].items():
        words["B04K{}V{}".format(*ref.split(":"))] = text.split()
    out: dict[str, dict[int, str]] = {}
    for vid, base in base_text(db_path).items():
        ed = words.get(vid, [])
        for a, b, n in SequenceMatcher(None, [plain(w) for w in base], [plain(w) for w in ed],
                                       autojunk=False).get_matching_blocks():
            out.setdefault(vid, {}).update({a + i + 1: ed[b + i] for i in range(n)})
    return out


def _slices(base: list[str], ed: list[str]) -> tuple[list[int], list[int]]:
    """start[i], end[i]: the edition's words standing for base word i are ed[start:end]."""
    start, end = [0] * len(base), [0] * len(base)
    ops = SequenceMatcher(None, [fold(w) for w in base], [fold(w) for w in ed],
                          autojunk=False).get_opcodes()
    for tag, i1, i2, j1, j2 in ops:
        if tag == "insert":
            continue
        for k, i in enumerate(range(i1, i2)):
            start[i] = min(j1 + k, j2)
            end[i] = j2 if i == i2 - 1 else min(j1 + k + 1, j2)
    return start, end


def printed_readings(db_path: Path | None = None) -> pd.DataFrame:
    """(app_id, reading_group, matched) for SBLGNT; group None where its wording fits no reading."""
    units = _units(db_path)
    con = duckdb.connect(str(db_path or load_config().path("collation_db")), read_only=True)
    rd = con.execute("""SELECT app_id, reading_group, reading_text, reading_type FROM readings
                        WHERE status='text' ORDER BY app_id, reading_id""").df()
    con.close()
    sbl = sblgnt_verses()
    by_app = {k: g for k, g in rd.groupby("app_id")}
    rows = []
    for vid, vu in units.groupby("verse_id"):
        if vid not in sbl:
            continue
        base, ed = _base_words(vu), sbl[vid]
        start, end = _slices(base, ed)
        for u in vu.itertuples():
            lo, hi = u.app_from // 2, u.app_to // 2        # words lo+1..hi for words; gap after lo
            if u.app_from % 2 == 0:
                lo -= 1
            if u.is_gap:
                a = end[lo - 1] if lo else 0
                b = start[lo] if lo < len(base) else len(ed)
            else:
                if hi > len(base) or lo >= hi:
                    continue
                a, b = start[lo], end[hi - 1]
            words = [fold(w) for w in ed[a:max(a, b)]]
            group = None
            for r in by_app[u.app_id].itertuples() if u.app_id in by_app else ():
                text = [] if r.reading_type in ("om", "om_verse") else r.reading_text.split()
                if [fold(w) for w in text] == words:
                    group = r.reading_group
                    break
            rows.append(dict(app_id=u.app_id, reading_group=group, matched=group is not None))
    return pd.DataFrame(rows)


def missing_verses(db_path: Path | None = None) -> list[str]:
    """Verses of the collation that SBLGNT does not print in its text."""
    con = duckdb.connect(str(db_path or load_config().path("collation_db")), read_only=True)
    ids = [r[0] for r in con.execute(
        "SELECT DISTINCT verse_id, chapter, verse FROM units ORDER BY chapter, verse").fetchall()]
    con.close()
    sbl = sblgnt_verses()
    return [v for v in ids if v not in sbl]


def compare(db_path: Path | None = None) -> dict:
    """Do the two editions part company where the manuscripts disagree most?

    p comes from moving the edition differences to random units, chapter by chapter."""
    cfg = load_config()
    con = duckdb.connect(str(db_path or cfg.path("collation_db")), read_only=True)
    df = con.execute("""SELECT u.chapter, m.between, (s.reading_group<>'base')::INT AS differs
                        FROM sblgnt s JOIN metrics_unit m USING (app_id) JOIN units u USING (app_id)
                        WHERE s.matched AND NOT u.is_overlay AND m.kind<>'none' AND m.between IS NOT NULL
                        ORDER BY s.app_id""").df()
    con.close()
    rng = np.random.default_rng(cfg["seed"])
    differs = df.differs.to_numpy(bool)
    obs = df.between[differs].mean()
    n_perm = cfg["stats"]["n_permutations"]
    total = np.zeros(n_perm)
    for ch, g in df.groupby("chapter"):
        k = int(g.differs.sum())
        if k:
            draws = rng.permuted(np.tile(g.between.to_numpy(), (n_perm, 1)), axis=1)
            total += draws[:, :k].sum(1)
    return {"compared": len(df), "differ": int(differs.sum()), "at_differences": float(obs),
            "elsewhere": float(df.between[~differs].mean()),
            "p": float(((total / differs.sum() >= obs).sum() + 1) / (n_perm + 1))}


def build(db_path: Path | None = None) -> dict:
    db_path = db_path or load_config().path("collation_db")
    df = printed_readings(db_path)
    con = duckdb.connect(str(db_path))
    con.register("_df", df)
    con.execute("CREATE OR REPLACE TABLE sblgnt AS SELECT * FROM _df")
    con.close()
    return {"units": len(df), "matched": int(df.matched.sum()),
            "differs_from_base": int((df.matched & df.reading_group.ne("base")).sum()),
            "verses_not_printed": missing_verses(db_path)}


if __name__ == "__main__":
    print(build())
