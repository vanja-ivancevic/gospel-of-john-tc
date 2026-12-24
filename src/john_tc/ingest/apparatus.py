"""Parse the IGNTP/INTF ECM Greek apparatus of John into a normalized collation store.

    <app n="B04K1V18" from="12" to="12" type="main">
      <lem wit="basetext">θεος</lem>
      <rdg n="a" varSeq="1" wit="P66 P75 01* 03 04* 019 basetext">θεος</rdg>
      <rdg n="b" varSeq="2" wit="02 04C 07 ...">υιος</rdg>
      ...
    </app>

A few manuscripts are listed under a reading they do not have. They are moved before anything is counted
(source_corrections.py).

Five properties of the source decide whether any count built on it is right:

1. The base reading is the one whose witness list carries the token `basetext`. At a gap between
   words (odd address) that reading is `om`: the base prints nothing, and a manuscript that also has
   nothing AGREES with it.
2. A `subreading` (label `ao`, `bo`, ...) is a spelling form of its parent reading a, b, ...; it
   agrees with the base only when the parent does.
3. A label such as `a/b` marks damaged or ambiguous text that could support either reading. It is
   evidence of damage, never of divergence.
4. Longer omissions and rewordings are encoded as an OVERLAY: a wide unit on top of the word-by-word
   units, citing only the witnesses that deviate. Everyone else reads the base there, so the base
   support has to be implied from the units underneath (`implied_base`).
5. Whole-verse absences sit in separate `lac` units with two readings: `Def.` (page lost) and `Om.`
   (verse left out). Only the second is a textual fact (`verse_omission`).

Tables: units, readings, attestation (every citation as printed), pick (one reading per manuscript
per unit), implied_base, scored (pick + implied_base: the input to every metric), verse_omission.

Run:  python -m john_tc.ingest.apparatus
"""
from __future__ import annotations

import copy
import hashlib
import re
from collections import Counter
from pathlib import Path

import duckdb
import pandas as pd
from lxml import etree

from john_tc.config import load_config
from john_tc.ingest import source_corrections
from john_tc.ingest.sigla import kind_of, parse_siglum

NS = {"t": "http://www.tei-c.org/ns/1.0"}
_VERSE_RE = re.compile(r"B(\d+)K(\d+)V(\d+)")
# The editorial base text is cited inside reading witness lists (always as this token). It marks the
# base reading and is not a manuscript, so it never enters the attestation table.
_BASETEXT_TOKEN = "basetext"
_LABEL_RE = re.compile(r"^([a-z]+?)(o\d*)?$")
# Damage marks inside a reading: ⟨lac⟩, ⟨lac rest verse⟩, [6 char], <gap 11 char>, ...
_DAMAGE_RE = re.compile(r"⟨[^⟩]*⟩|\[[^\]]*\]|<[^>]*>")


def parse_verse_id(verse_id: str) -> tuple[str, int, int]:
    """'B04K1V1' -> ('B04', 1, 1)."""
    m = _VERSE_RE.match(verse_id or "")
    if not m:
        return ("", -1, -1)
    return (f"B{m.group(1)}", int(m.group(2)), int(m.group(3)))


def _reading_text(rdg: etree._Element) -> str:
    """Text of a <rdg>, excluding any nested <wit><idno> witness listing."""
    clone = copy.deepcopy(rdg)
    for w in clone.findall("t:wit", NS):
        clone.remove(w)
    return " ".join("".join(clone.itertext()).split())


def fits_with_damage(text: str, base: str) -> bool:
    """Could the damaged `text` be the base reading? Every damage mark matches any letters."""
    if not _DAMAGE_RE.search(text) or base == "om":
        return False
    parts = [re.escape(p.replace(" ", "")) for p in _DAMAGE_RE.split(text)]
    return re.fullmatch(".*".join(parts), base.replace(" ", "")) is not None


def classify_reading(label: str, rtype: str | None, text: str, base_text: str,
                     is_base: bool, base_label: str) -> tuple[str, str | None]:
    """(status, group) of one reading in a main unit.

    status  text | ambiguous | lac
    group   'base', or the parent reading's letter; None when the reading cannot be scored
    """
    if rtype == "lac":
        return "lac", None
    if is_base:
        return "text", "base"
    if "/" in label or ("?" in label and _DAMAGE_RE.search(text)):
        return "ambiguous", None
    if text == base_text:               # a handful of readings the source splits on layout alone
        return "text", "base"
    if fits_with_damage(text, base_text):
        return "ambiguous", None
    m = _LABEL_RE.match(label.rstrip("?"))
    if not m:                           # '?': a complete text the editors left unplaced
        return "text", f"{label}:{text}"
    return "text", "base" if m[1] == base_label else m[1]


def parse_apparatus_file(path: Path, corrections: dict[str, dict] | None = None
                         ) -> tuple[list[dict], list[dict], list[dict]]:
    """Parse one ECM chapter file -> (unit_rows, reading_rows, attestation_rows).

    `corrections`: source_corrections.load(), or nothing for the collation as published."""
    wc = load_config()["witness"]
    corr_sup, lettered = tuple(wc["corrector_supplements"]), tuple(wc["lettered_correctors"])
    tree = etree.parse(str(path))
    units: list[dict] = []
    readings: list[dict] = []
    attest: list[dict] = []

    for app in tree.iter("{%s}app" % NS["t"]):
        verse_id = app.get("n") or ""
        book, chapter, verse = parse_verse_id(verse_id)
        a_from, a_to = app.get("from"), app.get("to")
        app_id = f"{verse_id}/{a_from or '_'}-{a_to or '_'}"
        app_type = app.get("type") or "main"
        lem = app.find("t:lem", NS)
        lemma_text = _reading_text(lem) if lem is not None else ""
        rdgs = app.findall("t:rdg", NS)
        if fix := (corrections or {}).get(app_id):
            source_corrections.move(app_id, [(_reading_text(r), r) for r in rdgs], fix)
            rdgs = app.findall("t:rdg", NS)
        base = [r for r in rdgs if _BASETEXT_TOKEN in (r.get("wit") or "").split()]
        if app_type == "main" and len(base) != 1:
            raise ValueError(f"{app_id}: expected one reading citing 'basetext', found {len(base)}")
        base_label = (base[0].get("n") or "") if base else ""
        base_ms = [w for r in base for w in (r.get("wit") or "").split() if w != _BASETEXT_TOKEN]
        units.append(dict(
            app_id=app_id, book=book, chapter=chapter, verse=verse, verse_id=verse_id,
            app_from=int(a_from) if a_from else None, app_to=int(a_to) if a_to else None,
            app_type=app_type, lemma_text=lemma_text, is_gap=lemma_text == "om",
            base_cited=bool(base_ms), n_readings=len(rdgs)))
        seen: set[str] = set()
        for rdg in rdgs:
            label, vseq, rtype = rdg.get("n") or "", rdg.get("varSeq"), rdg.get("type")
            # Labels repeat across <varSeq> inside one unit, so key by label + varSeq and, failing
            # that, by position: a colliding key would misattribute witnesses at every join.
            rid = f"{label}@{vseq}" if vseq else label
            if rid in seen:
                rid = f"{rid}#{len(seen)}"
            seen.add(rid)
            rtext = _reading_text(rdg)
            wits = [w for w in (rdg.get("wit") or "").split() if w != _BASETEXT_TOKEN]
            is_base = bool(base) and rdg is base[0]
            if app_type == "main":
                status, group = classify_reading(label, rtype, rtext, lemma_text, is_base,
                                                 base_label)
            else:
                status, group = ("omits_verse" if rtext.startswith("Om") else "lac"), None
            readings.append(dict(
                app_id=app_id, reading_id=rid, reading_label=label, reading_type=rtype,
                var_seq=vseq, reading_text=rtext, is_lemma=is_base, status=status,
                reading_group=group, n_wit_raw=len(wits)))
            for w in wits:
                s = parse_siglum(w, corr_sup, lettered)
                attest.append(dict(
                    app_id=app_id, reading_id=rid, witness_raw=w, base_ga=s.base_ga,
                    parent_ga=s.parent_ga, hand=s.hand, place=s.place, videtur=s.videtur,
                    regularised=s.regularised))
    return units, readings, attest


def _mark_lesson_boundaries(units: pd.DataFrame, readings: pd.DataFrame,
                            attest: pd.DataFrame, formulas: list[str]) -> pd.Series:
    """Readings that only frame a lectionary lesson (its opening formula or its cut-off point).

    A lesson replaces the narrative's opening with a rubric ("At that time...", "The Lord said...")
    and stops where the reading for the day stops. Both show up as variants of lectionaries. They say
    how the church read the passage aloud, not how scribes copied it.
    """
    cut = load_config()["witness"]["lesson_frame"]
    main = units[units.app_type == "main"][["app_id", "chapter", "verse", "app_from"]]
    r = readings[readings.app_id.isin(main.app_id) & readings.status.eq("text")
                 & readings.reading_group.ne("base")]
    a = attest.merge(main, on="app_id")
    lect = a.base_ga.str.startswith("L")
    share = a.assign(lect=lect).groupby(["app_id", "reading_id"]).lect.mean()
    la = a[lect & a.place.ne("")].copy()
    la["pos"] = la.chapter * 10**7 + la.verse * 10**4 + la.app_from
    span = la.groupby(["base_ga", "place"]).pos.agg(["min", "max"]).reset_index()
    la = la.merge(span, on=["base_ga", "place"])
    la["edge"] = (la.pos == la["min"]) | (la.pos == la["max"])
    edge = la.groupby(["app_id", "reading_id"]).edge.mean()
    key = pd.MultiIndex.from_frame(r[["app_id", "reading_id"]])
    formula = r.reading_text.apply(lambda t: any(t.startswith(f) for f in formulas)).to_numpy()
    share = share.reindex(key).fillna(0).to_numpy()
    # A stray continuous-text copy can carry a rubric from its margin (063 at 2:1); a mere cut-off
    # point only counts when lectionaries stand alone.
    framed = ((formula & (share > cut["formula_lectionaries"]))
              | ((share == 1) & (edge.reindex(key).fillna(0).to_numpy() >= cut["edge_lessons"])))
    out = pd.Series(False, index=readings.index)
    out.loc[r.index[framed]] = True
    return out


def _pick(units: pd.DataFrame, readings: pd.DataFrame, attest: pd.DataFrame) -> pd.DataFrame:
    """One reading per manuscript per main unit: what its first hand wrote.

    Correctors never stand in for the first hand. Where a manuscript is cited several times (lessons
    of a lectionary, a passage copied twice) the reading found most often wins; a tie means the
    manuscript is divided and it is not scored at that unit.
    """
    main_ids = units.loc[units.app_type == "main", "app_id"]
    r = readings[readings.app_id.isin(main_ids) & readings.status.ne("lac")]
    a = attest[attest.hand.eq("firsthand")].merge(
        r[["app_id", "reading_id", "status", "reading_group"]], on=["app_id", "reading_id"])
    a["grp"] = a.reading_group.where(a.status.eq("text"), "~" + a.status)
    a["clear"] = (~a.videtur.astype(bool)).astype(int)
    g = (a.groupby(["app_id", "base_ga", "grp"], as_index=False)
           .agg(n=("reading_id", "size"), sure=("clear", "sum"),
                reading_id=("reading_id", "min")))
    g["scorable"] = ~g.grp.str.startswith("~")
    # Any clear reading outranks a damaged or framing one; then most citations; then fewest videtur.
    g = g.sort_values(["app_id", "base_ga", "scorable", "n", "sure", "grp"],
                      ascending=[True, True, False, False, False, True])
    top = g.groupby(["app_id", "base_ga"])[["scorable", "n", "sure"]].transform("first")
    g["tied"] = (g[["scorable", "n", "sure"]] == top).all(axis=1)
    n_top = g.groupby(["app_id", "base_ga"]).tied.transform("sum")
    first = g.groupby(["app_id", "base_ga"]).head(1).copy()
    divided = (n_top.loc[first.index] > 1) & first.scorable
    first["status"] = first.grp.where(~first.scorable, "text").str.lstrip("~")
    first.loc[divided, "status"] = "divided"
    first["reading_group"] = first.grp.where(first.status.eq("text"))
    return first[["app_id", "base_ga", "reading_id", "status", "reading_group"]]


def _implied_base(units: pd.DataFrame, readings: pd.DataFrame, attest: pd.DataFrame,
                  pick: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """Base support at overlay units: (rows, is_overlay).

    An overlay cites only deviating witnesses. A manuscript that has text at the word-by-word units
    under it, and is not cited on the overlay by any hand, reads the base there.
    """
    main = units[units.app_type == "main"]
    overlay = pd.Series(False, index=units.index)
    ext: dict[str, set] = {k: set(v) for k, v in pick.groupby("app_id").base_ga}
    omits = pick.merge(readings[["app_id", "reading_id", "reading_type"]],
                       on=["app_id", "reading_id"])
    omits = omits[omits.reading_type.isin(["om", "om_verse"])]
    om_by: dict[str, set] = {k: set(v) for k, v in omits.groupby("app_id").base_ga}
    cited: dict[str, set] = {k: set(v) for k, v in attest.groupby("app_id").base_ga}
    rows = []
    for _, vu in main.groupby("verse_id", sort=False):
        full = [u for u in vu.itertuples() if u.base_cited]
        for u in vu.itertuples():
            if u.base_cited:
                continue
            under = [f for f in full if f.app_from <= u.app_to and f.app_to >= u.app_from]
            if not under:
                continue
            overlay.loc[u.Index] = True
            if not ext.get(u.app_id):
                continue                # nobody deviates: the unit records nothing
            has: set = set()
            for f in under:             # a gap agrees by having nothing, so it proves no text
                has |= ext.get(f.app_id, set()) - (set() if f.is_gap else
                                                   om_by.get(f.app_id, set()))
            rows += [(u.app_id, w) for w in sorted(has - cited.get(u.app_id, set()))]
    return pd.DataFrame(rows, columns=["app_id", "base_ga"]), overlay


def _verse_omission(units: pd.DataFrame, readings: pd.DataFrame, attest: pd.DataFrame,
                    pick: pd.DataFrame) -> pd.DataFrame:
    """Manuscripts whose first hand leaves a verse out, by explicit statement of the apparatus."""
    om = readings[readings.status.eq("omits_verse") | readings.reading_type.eq("om_verse")]
    a = (attest.merge(om[["app_id", "reading_id"]], on=["app_id", "reading_id"])
               .merge(units[["app_id", "verse_id"]], on="app_id"))
    first = a[a.hand.eq("firsthand")][["verse_id", "base_ga"]].drop_duplicates()
    r = readings[["app_id", "reading_id", "reading_type"]]
    txt = pick.merge(r, on=["app_id", "reading_id"]).merge(
        units[["app_id", "verse_id", "is_gap"]], on="app_id")
    has_text = txt[~txt.reading_type.isin(["om", "om_verse"]) & ~txt.is_gap][
        ["verse_id", "base_ga"]].drop_duplicates()
    out = first.merge(has_text, on=["verse_id", "base_ga"], how="left", indicator=True)
    out = out[out["_merge"] == "left_only"].drop(columns="_merge")
    cor = attest[attest.hand.eq("corrector")].merge(units[["app_id", "verse_id"]], on="app_id")
    cor = cor.merge(readings.loc[readings.status.eq("text"), ["app_id", "reading_id"]],
                    on=["app_id", "reading_id"])[["verse_id", "base_ga"]].drop_duplicates()
    out = out.merge(cor.assign(supplied_by_corrector=True), on=["verse_id", "base_ga"], how="left")
    out["supplied_by_corrector"] = out.supplied_by_corrector.eq(True)
    return out.sort_values(["verse_id", "base_ga"]).reset_index(drop=True)


def _check(units: pd.DataFrame, readings: pd.DataFrame, attest: pd.DataFrame,
           scored: pd.DataFrame) -> None:
    """Fail the build on a store that would silently mis-score units."""
    if readings.duplicated(subset=["app_id", "reading_id"]).any():
        raise ValueError("Duplicate (app_id, reading_id) keys after parsing")
    if attest.duplicated(subset=["app_id", "reading_id", "witness_raw"]).any():
        raise ValueError("Duplicate (app_id, reading_id, witness_raw) rows after parsing")
    if scored.duplicated(subset=["app_id", "base_ga"]).any():
        raise ValueError("A manuscript is scored twice at one unit")
    support = scored.assign(b=scored.reading_group.eq("base")).groupby("app_id").b.sum()
    orphan = support[support == 0].index
    # A unit nobody supports is legitimate only when the base text stands alone among manuscripts
    # that ARE cited there word for word. An overlay without implied support is a parsing error.
    bad = units[units.app_id.isin(orphan) & units.is_overlay]
    if len(bad):
        raise ValueError(f"overlay units without base support: {bad.app_id.head().tolist()}")


def assemble(units: pd.DataFrame, readings: pd.DataFrame, attest: pd.DataFrame
             ) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """(units, pick, implied_base, scored, verse_omission) from the citations: what every measure rests on."""
    pick = _pick(units, readings, attest)
    implied, overlay = _implied_base(units, readings, attest, pick)
    units = units.assign(is_overlay=overlay)

    s = pick[pick.status.eq("text")][["app_id", "base_ga", "reading_group"]].assign(implied=False)
    # An overlay whose only deviations are damage or lesson frames has nothing left to compare.
    live = set(s.loc[s.reading_group.ne("base"), "app_id"])
    imp = implied[implied.app_id.isin(live)].assign(reading_group="base", implied=True)
    dead = set(units.loc[units.is_overlay, "app_id"]) - live
    scored = pd.concat([s[~s.app_id.isin(dead)], imp], ignore_index=True)
    scored = scored.sort_values(["app_id", "base_ga"]).reset_index(drop=True)
    omission = _verse_omission(units, readings, attest, pick)

    n_scored = scored.groupby("app_id").base_ga.size()
    n_grp = scored.groupby("app_id").reading_group.nunique()
    n_cited = (pick[pick.status.eq("text")].groupby("app_id").reading_id.nunique())
    units["n_scored"] = units.app_id.map(n_scored).fillna(0).astype(int)
    units["varies"] = units.app_id.map(n_grp).fillna(0).astype(int) >= 2
    units["spelling_varies"] = units.app_id.map(n_cited).fillna(0).astype(int) >= 2
    units = units.astype({"app_from": "Int64", "app_to": "Int64"})     # lac rows carry no address
    _check(units, readings, attest, scored)
    return units, pick, implied, scored, omission


def fingerprint(db_path: Path | None = None) -> str:
    """Hash of every table in the store, of config.yaml and of the source corrections. Results carry it, so
    that figures from one store are never published beside data from another. The order of rows plays no part."""
    con = duckdb.connect(str(db_path or load_config().path("collation_db")), read_only=True)
    tables = [t[0] for t in con.execute("SELECT table_name FROM information_schema.tables "
                                        "ORDER BY 1").fetchall()]
    rows = [(t, *con.execute(f"SELECT count(*), sum(hash(x)::HUGEINT) FROM {t} x").fetchone())
            for t in tables]
    con.close()
    config = (load_config().root / "config.yaml").read_bytes()
    moved = source_corrections.path().read_bytes()
    return hashlib.sha256(repr(rows).encode() + config + moved).hexdigest()[:16]


def build_db(db_path: Path | None = None) -> Path:
    """Parse every chapter of the positive apparatus into a fresh DuckDB store.

    The negative apparatus leaves out the witnesses of the base reading, so it has no denominators."""
    cfg = load_config()
    src_dir = cfg.path("ecm_positive")
    db_path = db_path or cfg.path("collation_db")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    files = sorted(src_dir.glob("John_chapter_*.xml"),
                   key=lambda p: int(re.search(r"_(\d+)\.xml", p.name).group(1)))
    if not files:
        raise FileNotFoundError(f"No ECM chapter files in {src_dir}")

    corrections = source_corrections.load()
    source_corrections.check(corrections)
    all_u, all_r, all_a = [], [], []
    for f in files:
        u, r, a = parse_apparatus_file(f, corrections)
        all_u += u
        all_r += r
        all_a += a
    units, readings, attest = pd.DataFrame(all_u), pd.DataFrame(all_r), pd.DataFrame(all_a)
    if unknown := set(corrections) - set(units.app_id):
        raise ValueError(f"corrections for places the collation does not have: {sorted(unknown)}")

    framed = _mark_lesson_boundaries(units, readings, attest, cfg["witness"]["lesson_formulas"])
    readings.loc[framed, "status"] = "lesson_frame"
    readings.loc[framed, "reading_group"] = None
    units, pick, implied, scored, omission = assemble(units, readings, attest)

    if db_path.exists():
        db_path.unlink()
    con = duckdb.connect(str(db_path))
    for name, df in [("units", units), ("readings", readings), ("attestation", attest),
                     ("pick", pick), ("implied_base", implied), ("scored", scored),
                     ("verse_omission", omission)]:
        con.register("_df", df)
        con.execute(f"CREATE TABLE {name} AS SELECT * FROM _df")
        con.unregister("_df")
    con.execute("CREATE INDEX idx_u_chap ON units(chapter, verse)")
    con.execute("CREATE INDEX idx_a_app ON attestation(app_id)")
    con.close()
    return db_path


def summary(db_path: Path | None = None) -> dict:
    """Integrity counts for the built store. Statements of absence are never counted as readings."""
    cfg = load_config()
    con = duckdb.connect(str(db_path or cfg.path("collation_db")), read_only=True)
    one = lambda sql: con.execute(sql).fetchone()[0]  # noqa: E731
    out = {
        "units_main": one("SELECT count(*) FROM units WHERE app_type='main'"),
        "units_scored": one("SELECT count(*) FROM units WHERE n_scored>0"),
        "units_varying": one("SELECT count(*) FROM units WHERE varies"),
        "units_overlay": one("SELECT count(*) FROM units WHERE is_overlay"),
        "readings": one("SELECT count(*) FROM readings"),
        "citations": one("""SELECT count(*) FROM attestation a JOIN readings r
                            USING (app_id, reading_id) JOIN units u USING (app_id)
                            WHERE u.app_type='main' AND r.status<>'lac'"""),
        "observations": one("SELECT count(*) FROM pick"),
        "witnesses": one("SELECT count(DISTINCT base_ga) FROM attestation"),
        "manuscripts": one("SELECT count(DISTINCT parent_ga) FROM attestation"),
        "verses": one("SELECT count(DISTINCT verse_id) FROM units"),
        "verses_omitted_by_some": one("SELECT count(DISTINCT verse_id) FROM verse_omission"),
        "chapters": one("SELECT count(DISTINCT chapter) FROM units"),
    }
    out["supplements"] = out["witnesses"] - out["manuscripts"]
    kinds = con.execute("SELECT DISTINCT parent_ga FROM attestation").fetchall()
    con.close()
    n = Counter(kind_of(k[0]) for k in kinds)
    out |= {"papyri": n["papyrus"], "majuscules": n["majuscule"], "minuscules": n["minuscule"],
            "lectionaries": n["lectionary"]}
    return out


def main() -> None:
    db = build_db()
    print(f"Built collation store: {db}")
    for k, v in summary(db).items():
        print(f"  {k:24s} {v}")


if __name__ == "__main__":
    main()
