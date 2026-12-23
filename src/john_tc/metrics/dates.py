"""Witness dates from the INTF Kurzgefasste Liste (NTVMR), and the John 5:4 date test.

Dates join by NTVMR docID, the unambiguous key (GA numbers collide across papyri, majuscules,
minuscules and lectionaries): papyri 1xxxx, majuscules 2xxxx, minuscules 3xxxx, lectionaries 4xxxx.
`orig` is a Roman-numeral century ("XII", "VI/VII", "III (A)") or an explicit year ("948").

Supplements are later replacement leaves and never inherit the date of their codex. The few with a
date in the literature are in data/raw/ntvmr/supplement_dates.csv; the rest stay undated.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

import duckdb
import numpy as np

from john_tc.config import load_config

_ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}


def ga_to_docid(ga: str) -> int | None:
    """Map a Gregory-Aland siglum to the NTVMR docID (disambiguates type by leading form)."""
    try:
        if ga.startswith("P"):
            return 10000 + int(ga[1:])
        if ga.startswith("L"):
            return 40000 + int(ga[1:])
        if ga[0] == "0":           # majuscule: leading zero (01, 022, 0141)
            return 20000 + int(ga)
        return 30000 + int(ga)     # minuscule (1, 13, 1582)
    except ValueError:
        return None


def _roman_to_int(s: str) -> int | None:
    s = s.strip().upper()
    if not s or any(c not in _ROMAN for c in s):
        return None
    total, prev = 0, 0
    for c in reversed(s):
        v = _ROMAN[c]
        total += -v if v < prev else v
        prev = max(prev, v)
    # fail closed: reject non-canonical numerals (e.g. "IIII", "VV") rather than returning a
    # plausible-but-wrong century — a malformed Liste entry should be dropped, not mis-dated.
    if _int_to_roman(total) != s:
        return None
    return total


def _int_to_roman(n: int) -> str:
    if n <= 0:
        return ""
    vals = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
            (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = []
    for v, sym in vals:
        while n >= v:
            out.append(sym)
            n -= v
    return "".join(out)


def parse_orig(orig: str) -> tuple[int | None, int | None]:
    """'XII'->(1100,1199); 'VI/VII'->(500,699); 'X-XII'->(900,1199); 'III (A)'->(200,299);
    'VI?'->(500,599); '948'->(948,948); '1363/4'->(1363,1364); 'XIII/XIV +XV'->(1200,1399),
    because '+' adds the date of later leaves.

    An entry with any part that cannot be read gives (None, None)."""
    if orig is None:
        return None, None
    s = re.sub(r"\(.*?\)", "", str(orig)).strip()  # drop qualifiers like "(A)"
    s = s.split("+")[0].strip().rstrip("?").strip()  # drop later leaves and a trailing uncertainty mark
    if not s:
        return None, None
    # explicit year (possibly "948.0")
    m = re.fullmatch(r"(\d{3,4})(?:\.0)?", s)
    if m:
        y = int(m.group(1))
        return y, y
    m = re.fullmatch(r"(\d{3,4})/(\d{1,4})", s)     # '1363/4', '1099/100': the end repeats only what changes
    if m:
        a, tail = m.groups()
        first, last = int(a), int(a[:max(0, len(a) - len(tail))] + tail)
        return (first, last) if first <= last else (None, None)
    parts = [p.strip() for p in re.split(r"[/\-]", s)]  # 'VI/VII' and the Liste's 'X-XII' ranges
    cents = [_roman_to_int(p) for p in parts]
    if not all(cents):
        return None, None
    return (min(cents) - 1) * 100, max(cents) * 100 - 1


def load_liste(path: Path | None = None) -> dict[int, str]:
    cfg = load_config()
    path = path or cfg.root / "data/raw/ntvmr/liste.csv"
    out: dict[int, str] = {}
    with open(path, encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            doc = row.get("manuscripts.manuscript.docID", "")
            try:
                docid = int(float(doc))
            except (ValueError, TypeError):
                continue
            out[docid] = row.get("manuscripts.manuscript.orig", "")
    return out


def load_supplement_dates() -> dict[str, tuple[int, int]]:
    path = load_config().root / "data/raw/ntvmr/supplement_dates.csv"
    with open(path, encoding="utf-8") as fh:
        return {r["siglum"]: (int(r["early"]), int(r["late"])) for r in csv.DictReader(fh)}


def enrich_metadata(db_path: Path | None = None) -> dict:
    """Add docid and date_early/date_late/date_mid to witness_metadata."""
    db_path = db_path or load_config().path("collation_db")
    liste, supp = load_liste(), load_supplement_dates()
    con = duckdb.connect(str(db_path))
    rows = []
    for ga, parent in con.execute(
            "SELECT base_ga, parent_ga FROM witness_metadata ORDER BY 1").fetchall():
        doc = ga_to_docid(parent)
        early, late = supp.get(ga, (None, None)) if ga != parent else parse_orig(liste.get(doc))
        entry = (liste.get(doc) or "").strip()
        if ga == parent and entry and early is None:
            raise ValueError(f"{ga}: the Liste date {entry!r} cannot be read; extend parse_orig")
        mid = (early + late) // 2 if early is not None else None
        rows.append((ga, doc, early, late, mid))
    con.execute("CREATE OR REPLACE TEMP TABLE _dates(base_ga VARCHAR, docid INT, "
                "date_early INT, date_late INT, date_mid INT)")
    con.executemany("INSERT INTO _dates VALUES (?,?,?,?,?)", rows)
    for col in ("docid", "date_early", "date_late", "date_mid"):
        con.execute(f"ALTER TABLE witness_metadata DROP COLUMN IF EXISTS {col}")
    con.execute("""CREATE OR REPLACE TABLE witness_metadata AS
                   SELECT m.*, d.docid, d.date_early, d.date_late, d.date_mid
                   FROM witness_metadata m LEFT JOIN _dates d USING (base_ga) ORDER BY m.base_ga""")
    con.close()
    return {"witnesses": len(rows), "dated": sum(r[4] is not None for r in rows)}


def five_four_date_signal(db_path: Path | None = None) -> dict:
    """Are the witnesses that omit John 5:4 older than those that include it?

    Omitters: first hands the apparatus lists as leaving the verse out (`verse_omission`). Includers:
    first hands with text there. Reported on the date midpoint and, because Liste dates are
    interval-censored palaeographic estimates, on the latest possible date. Manuscripts are related
    by copying, so the p-values describe the contrast and overstate the independent evidence.
    """
    from scipy.stats import mannwhitneyu

    cfg = load_config()
    vid = cfg["validation"]["known_interpolations"][0]
    con = duckdb.connect(str(db_path or cfg.path("collation_db")), read_only=True)
    omitters = [r[0] for r in con.execute(
        "SELECT base_ga FROM verse_omission WHERE verse_id=? ORDER BY 1", [vid]).fetchall()]
    includers = [r[0] for r in con.execute(
        "SELECT DISTINCT base_ga FROM pick JOIN units USING (app_id) WHERE verse_id=? ORDER BY 1",
        [vid]).fetchall()]
    meta = {g: (m, late) for g, m, late in con.execute(
        "SELECT base_ga, date_mid, date_late FROM witness_metadata "
        "WHERE date_mid IS NOT NULL").fetchall()}
    con.close()
    n_perm = cfg["stats"]["n_permutations"]

    def signal(field: int):
        inc = np.array([meta[g][field] for g in includers if g in meta], dtype=float)
        omt = np.array([meta[g][field] for g in omitters if g in meta], dtype=float)
        rng = np.random.default_rng(cfg["seed"])
        pool, k = np.concatenate([inc, omt]), len(omt)
        obs = np.median(omt) - np.median(inc)
        draws = rng.permuted(np.tile(pool, (n_perm, 1)), axis=1)
        null = np.median(draws[:, :k], axis=1) - np.median(draws[:, k:], axis=1)
        return float(obs), float((np.sum(null <= obs) + 1) / (n_perm + 1)), inc, omt

    if min(sum(g in meta for g in omitters), sum(g in meta for g in includers)) < 3:
        return {"skipped": "too few dated witnesses", "omitters": omitters}
    obs, p, inc, omt = signal(0)
    return {
        "omitters": omitters, "n_omit": len(omitters), "n_incl": len(includers),
        "n_omit_dated": len(omt), "n_incl_dated": len(inc),
        "median_omitter_date": float(np.median(omt)), "median_includer_date": float(np.median(inc)),
        "omitter_iqr": [float(x) for x in np.percentile(omt, [25, 75])],
        "includer_iqr": [float(x) for x in np.percentile(inc, [25, 75])],
        "difference_years": obs, "omitters_earlier": bool(obs < 0), "p_value": p,
        "mannwhitney_p": float(mannwhitneyu(omt, inc, alternative="less").pvalue),
        "p_value_latest_date": signal(1)[1],
    }


def five_four_passed(signal: dict | None = None, alpha: float | None = None) -> bool:
    """The 5:4 check, defined once for the pipeline, the report and the site."""
    alpha = alpha if alpha is not None else load_config()["stats"]["fdr_alpha"]
    s = signal if signal is not None else five_four_date_signal()
    return bool(not s.get("skipped") and s["omitters_earlier"] and s["p_value"] < alpha)


def main() -> None:
    print(enrich_metadata())
    print(five_four_date_signal())


if __name__ == "__main__":
    main()
