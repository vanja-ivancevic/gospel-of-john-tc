"""Witness dates from the INTF Kurzgefasste Liste (NTVMR) — the proper fix for John 5:4.

Family alone can't isolate the 5:4 omission (it mixes early omitters with late includers).
Dates can: the angel/pool clause (5:4) is omitted by the EARLIEST witnesses and added by the
later Byzantine mass. This module joins NTVMR dates by docID (the unambiguous key — GA numbers
collide across majuscule/minuscule/papyrus/lectionary) and provides the early-omission test.

NTVMR docID convention: papyri 1xxxx, majuscules 2xxxx, minuscules 3xxxx, lectionaries 4xxxx.
`orig` is a Roman-numeral century ("XII", "VI/VII", "III (A)") or an explicit year ("948").
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

import duckdb
import numpy as np

from john_tc.config import load_config
from john_tc.ingest.apparatus import parse_verse_id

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
    'VI?'->(500,599); '948'->(948,948)."""
    if orig is None:
        return None, None
    s = re.sub(r"\(.*?\)", "", str(orig)).strip()  # drop qualifiers like "(A)"
    s = s.rstrip("?").strip()                      # drop a trailing uncertainty mark
    if not s:
        return None, None
    # explicit year (possibly "948.0")
    m = re.fullmatch(r"(\d{3,4})(?:\.0)?", s)
    if m:
        y = int(m.group(1))
        return y, y
    parts = [p.strip() for p in re.split(r"[/\-]", s)]   # 'VI/VII' and the Liste's 'X-XII' ranges
    cents = [_roman_to_int(p) for p in parts]
    cents = [c for c in cents if c]
    if not cents:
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


def enrich_metadata(db_path: Path | None = None) -> dict:
    """Add date_early/date_late/date_mid to witness_metadata from the NTVMR Liste."""
    cfg = load_config()
    db_path = db_path or cfg.path("collation_db")
    liste = load_liste()
    con = duckdb.connect(str(db_path))
    gas = [r[0] for r in con.execute("SELECT base_ga FROM witness_metadata").fetchall()]
    rows = []
    for ga in gas:
        doc = ga_to_docid(ga)
        early, late = parse_orig(liste.get(doc)) if doc else (None, None)
        mid = (early + late) // 2 if early is not None else None
        rows.append((ga, doc, early, late, mid))
    con.execute("CREATE OR REPLACE TEMP TABLE _dates(base_ga VARCHAR, docid INT, "
                "date_early INT, date_late INT, date_mid INT)")
    con.executemany("INSERT INTO _dates VALUES (?,?,?,?,?)", rows)
    con.execute("ALTER TABLE witness_metadata DROP COLUMN IF EXISTS date_early")
    con.execute("ALTER TABLE witness_metadata DROP COLUMN IF EXISTS date_late")
    con.execute("ALTER TABLE witness_metadata DROP COLUMN IF EXISTS date_mid")
    con.execute("ALTER TABLE witness_metadata DROP COLUMN IF EXISTS docid")
    con.execute("""CREATE OR REPLACE TABLE witness_metadata AS
                   SELECT m.*, d.docid, d.date_early, d.date_late, d.date_mid
                   FROM witness_metadata m LEFT JOIN _dates d USING(base_ga)""")
    n_dated = con.execute("SELECT count(*) FROM witness_metadata WHERE date_mid IS NOT NULL").fetchone()[0]
    con.close()
    return {"witnesses": len(gas), "dated": n_dated}


def five_four_date_signal(db_path: Path | None = None) -> dict:
    """Test the known truth: witnesses OMITTING John 5:4 are earlier than those including it.

    The 5:4 interpolation (the angel troubling the water) is segmented by the ECM into many
    sub-units. A witness that *transmits* the interpolation is cited with substantive readings at
    those sub-units, even if it is tagged `om` at one of them — i.e. an explicit `om` at a single
    5:4 sub-unit marks internal variation within the interpolation, NOT omission of it. The
    witnesses that genuinely lack the whole interpolation (P66, P75, 01, 03, 05, ...) are instead
    *absent* from every 5:4 sub-unit while remaining extant in the immediate context.

    So: includers = witnesses citing any substantive 5:4 text. Omitters = witnesses extant in the
    neighbourhood (5:3/5:5) yet citing no substantive 5:4 text, with witnesses explicitly lacunose
    at 5:4 removed so a damaged page is not mistaken for a deliberate omission. Reported on the date
    midpoint and, as a censoring sensitivity check, on the latest-possible date; significance by
    one-sided permutation and a tie-robust Mann–Whitney.
    """
    cfg = load_config()
    con = duckdb.connect(str(db_path or cfg.path("collation_db")), read_only=True)

    # The tested verse (+ its immediate neighbourhood) comes from config validation, not literals.
    vid = cfg["validation"]["known_interpolations"][0]
    _book, ch, v = parse_verse_id(vid)
    neighbours = [f"B04K{ch}V{v - 1}", f"B04K{ch}V{v + 1}"]

    def _wits(verse_ids, where):
        placeholders = ", ".join(f"'{x}'" for x in verse_ids)
        return set(r[0] for r in con.execute(
            f"""SELECT DISTINCT a.base_ga FROM units u JOIN readings r ON r.app_id=u.app_id
                JOIN attestation a ON a.app_id=r.app_id AND a.reading_id=r.reading_id
                WHERE u.verse_id IN ({placeholders}) AND u.app_type='main'
                      AND {where}""").fetchall())
    substantive = _wits([vid], "r.reading_type IS NULL")       # transmits genuine 5:4 text
    lac_54 = _wits([vid], "r.reading_type='lac'")              # damaged here -> exclude
    neighbourhood = _wits(neighbours, "r.reading_type IS DISTINCT FROM 'lac'")
    # Includers transmit the interpolation (incl. those tagged `om` at one sub-unit but substantive
    # elsewhere); omitters lack it entirely while extant in the surrounding text.
    includers = substantive
    omitters = (neighbourhood - substantive) - lac_54
    meta = {g: (dm, dl) for g, dm, dl in con.execute(
        "SELECT base_ga, date_mid, date_late FROM witness_metadata "
        "WHERE date_mid IS NOT NULL").fetchall()}
    con.close()

    rng = np.random.default_rng(cfg["seed"])
    n_perm = cfg["stats"]["n_permutations"]

    def _signal(field_idx):  # 0 = midpoint, 1 = latest-possible (censoring sensitivity)
        # sorted() over the witness sets: the pooled array's element order must not depend on
        # Python's per-process string-hash order (set iteration), or the positional permutation
        # shuffle — and with it the p-value — would vary between runs.
        inc = np.array([meta[g][field_idx] for g in sorted(includers) if g in meta], dtype=float)
        omt = np.array([meta[g][field_idx] for g in sorted(omitters) if g in meta], dtype=float)
        if len(omt) < 3 or len(inc) < 3:
            return None, inc, omt
        obs = np.median(omt) - np.median(inc)
        pool = np.concatenate([inc, omt])
        k = len(omt)
        count = sum(1 for _ in range(n_perm)
                    if (lambda s: np.median(s[:k]) - np.median(s[k:]))(rng.permutation(pool)) <= obs)
        return (obs, (count + 1) / (n_perm + 1)), inc, omt

    res_mid, inc, omt = _signal(0)
    if res_mid is None:
        return {"skipped": "too few dated witnesses", "n_omit": len(omt), "n_incl": len(inc)}
    obs, p = res_mid
    res_late, _, _ = _signal(1)
    try:
        from scipy.stats import mannwhitneyu
        mw_p = float(mannwhitneyu(omt, inc, alternative="less").pvalue)
    except Exception:  # pragma: no cover
        mw_p = None
    return {
        "n_omit": len(omt), "n_incl": len(inc),
        "median_omitter_date": float(np.median(omt)), "median_includer_date": float(np.median(inc)),
        # Liste dates are interval-censored palaeographic estimates (Orsini & Clarysse 2012;
        # Nongbri's redatings of P66/P75), so the IQR travels with the medians as the honest
        # precision statement -- a bare midpoint pair would be pseudo-precision.
        "omitter_iqr": [float(np.percentile(omt, 25)), float(np.percentile(omt, 75))],
        "includer_iqr": [float(np.percentile(inc, 25)), float(np.percentile(inc, 75))],
        "difference_years": float(obs), "omitters_earlier": bool(obs < 0),
        "p_value": p, "mannwhitney_p": mw_p,
        "p_value_latest_date": (res_late[1] if res_late else None),
    }


def five_four_passed(signal: dict | None = None, alpha: float | None = None) -> bool:
    """THE 5:4 gate boolean, defined once: omitters earlier AND significant at alpha.

    report.py, site/export_data.py, and the pipeline gate all consume this so the artifacts can
    never disagree about what 'PASS' means (direction alone was previously displayed while the
    pipeline enforced direction + p)."""
    cfg = load_config()
    alpha = alpha if alpha is not None else cfg["stats"]["fdr_alpha"]
    s = signal if signal is not None else five_four_date_signal()
    if s.get("skipped"):
        return False
    return bool(s.get("omitters_earlier") and (s.get("p_value") or 1) < alpha)


def main() -> None:
    print("Enriching witness_metadata with NTVMR dates:", enrich_metadata())
    s = five_four_date_signal()
    print("\nJohn 5:4 early-omission test:")
    if s.get("skipped"):
        print("  SKIPPED:", s)
        return
    print(f"  omitters (n={s['n_omit']}) median date {s['median_omitter_date']:.0f} "
          f"vs includers (n={s['n_incl']}) median {s['median_includer_date']:.0f}")
    print(f"  Δ={s['difference_years']:.0f} yrs, omitters earlier={s['omitters_earlier']}, "
          f"p={s['p_value']:.4g}")
    print(f"\n5:4 DATE SIGNAL: {'RECOVERED' if s['omitters_earlier'] and s['p_value']<0.05 else 'not found'}")


if __name__ == "__main__":
    main()
