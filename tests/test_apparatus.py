"""Ingest: parser rules on small input, and the built store against the XML read a second way."""
from __future__ import annotations

from pathlib import Path

import pytest
from lxml import etree

from john_tc.config import load_config
from john_tc.ingest import source_corrections
from john_tc.ingest.apparatus import (
    classify_reading, fits_with_damage, parse_apparatus_file, parse_verse_id)

T = "{http://www.tei-c.org/ns/1.0}"
FIXTURE = """<TEI xmlns="http://www.tei-c.org/ns/1.0">
  <app n="B04K1V1" from="2" to="10" type="main">
    <lem wit="basetext">εν αρχη</lem>
    <rdg n="a" varSeq="1" wit="01 03 basetext">εν αρχη</rdg>
    <rdg n="ao" varSeq="1" type="subreading" wit="33">εν αρχι</rdg>
    <rdg n="b" varSeq="2" type="om" wit="884 01Cca">om</rdg>
    <rdg n="bo" varSeq="2" type="subreading" wit="13">ομ</rdg>
    <rdg n="a/b" varSeq="3" wit="P5">⟨lac⟩χη</rdg>
    <rdg n="zz" type="lac" wit="P2">lac</rdg></app>
  <app n="B04K1V1" from="11" to="11" type="main">
    <lem wit="basetext">om</lem>
    <rdg n="a" varSeq="1" type="om" wit="01 03 basetext">om</rdg>
    <rdg n="b" varSeq="2" wit="884">δε</rdg></app>
  <app n="B04K1V1" type="lac"><lem wit="editorial">Whole verse</lem>
    <rdg type="lac" wit="P6">Def.</rdg><rdg type="lac" wit="L5">Om.</rdg></app></TEI>"""


@pytest.fixture
def parsed(tmp_path: Path):
    f = tmp_path / "x.xml"
    f.write_text(FIXTURE, encoding="utf-8")
    return parse_apparatus_file(f)


def test_parse_verse_id():
    assert parse_verse_id("B04K21V25") == ("B04", 21, 25)
    assert parse_verse_id("garbage") == ("", -1, -1)


def test_readings_are_grouped_by_parent_and_status(parsed):
    units, readings, attest = parsed
    word = {r["reading_label"]: (r["status"], r["reading_group"]) for r in readings
            if r["app_id"] == "B04K1V1/2-10"}
    assert word == {"a": ("text", "base"), "ao": ("text", "base"), "b": ("text", "b"),
                    "bo": ("text", "b"), "a/b": ("ambiguous", None), "zz": ("lac", None)}
    assert all(a["base_ga"] != "basetext" for a in attest)
    assert [r["status"] for r in readings if r["app_id"].endswith("_-_")] == ["lac", "omits_verse"]


def test_where_the_base_has_no_word_its_omission_is_the_base_reading(parsed):
    units, readings, _ = parsed
    gap = next(u for u in units if u["app_from"] == 11)
    assert gap["is_gap"]
    assert [r["reading_group"] for r in readings if r["app_id"] == gap["app_id"]] == ["base", "b"]


def test_a_unit_without_a_base_reading_is_refused(tmp_path):
    f = tmp_path / "x.xml"
    f.write_text(FIXTURE.replace(" basetext\"", "\""), encoding="utf-8")
    with pytest.raises(ValueError, match="basetext"):
        parse_apparatus_file(f)


def test_a_second_entry_for_the_missing_word_is_no_variant():
    assert classify_reading("c", "om", "om", "om", False, "a") == ("text", "base")


def test_damage_that_fits_the_base_is_not_a_variant():
    assert fits_with_damage("μαρτ⟨lac⟩", "μαρτυριαν")
    assert not fits_with_damage("μαρτ⟨lac⟩", "λογος")
    assert classify_reading("c", None, "μαρτ⟨lac⟩", "μαρτυριαν", False, "a") == ("ambiguous", None)


# ---- the store against the source, read with separate code ----

def test_store_has_every_unit_reading_and_citation(store):
    """A source correction can empty a reading, which then goes, or add the absence of a word."""
    n, fixes = [0, 0, 0], source_corrections.load()
    for f in load_config().path("ecm_positive").glob("*.xml"):
        for app in etree.parse(str(f)).iter(T + "app"):
            rdgs = app.findall(T + "rdg")
            n[0] += 1
            n[1] += len(rdgs)
            n[2] += sum(len(set(r.get("wit", "").split()) - {"basetext"}) for r in rdgs)
            if c := fixes.get(f"{app.get('n')}/{app.get('from')}-{app.get('to')}"):
                n[1] += bool(c.get("new")) - any(set(r.get("wit").split()) == set(c["witnesses"]) for r in rdgs)
    got = store.execute("""SELECT (SELECT count(*) FROM units), (SELECT count(*) FROM readings),
                                  (SELECT count(*) FROM attestation)""").fetchone()
    assert list(got) == n


def test_positive_and_negative_apparatus_cite_the_same_variants(store):
    """The edition publishes the collation twice. Witnesses of every non-base reading must agree."""
    neg = {}
    for f in load_config().path("ecm_negative").glob("*.xml"):
        for app in etree.parse(str(f)).iter(T + "app"):
            if app.get("type") == "main":
                key = f"{app.get('n')}/{app.get('from')}-{app.get('to')}"
                neg[key] = sum(len((r.get("wit") or "").split()) for r in app.findall(T + "rdg")
                               if (r.get("n") or "") not in ("a", "zz"))
    pos = dict(store.execute("""SELECT app_id, sum(n_wit_raw) FROM readings JOIN units USING (app_id)
        WHERE app_type='main' AND reading_label NOT IN ('a', 'zz') GROUP BY 1""").fetchall())
    shared = [k for k in pos if k in neg]
    assert len(shared) > 0.95 * len(pos)
    differ = [k for k in shared if pos[k] != neg[k]]
    assert len(differ) <= 0.01 * len(shared), differ[:10]


@pytest.mark.parametrize("verse,out", [
    ("B04K5V4", {"P66", "P75", "01", "03", "04", "05", "029", "032S", "33"}),
    ("B04K8V3", {"P66", "P75", "01", "03", "019", "029", "032", "037", "038"}),
    ("B04K12V8", {"05"}),
])
def test_known_omitters(store, verse, out):
    got = {r[0] for r in store.execute(
        "SELECT base_ga FROM verse_omission WHERE verse_id=?", [verse]).fetchall()}
    assert out <= got
    has = {r[0] for r in store.execute("""SELECT DISTINCT base_ga FROM pick JOIN units USING (app_id)
                                          WHERE verse_id=?""", [verse]).fetchall()}
    assert not got & has, "a manuscript cannot both have and leave out a verse"


def test_every_scored_unit_counts_a_manuscript_once(store):
    assert store.execute("""SELECT count(*) FROM (SELECT app_id, base_ga FROM scored
                            GROUP BY 1,2 HAVING count(*)>1)""").fetchone()[0] == 0


def test_lesson_openings_are_not_scored(store):
    n = store.execute("""SELECT count(*) FROM scored s JOIN readings r
        ON r.app_id=s.app_id AND r.reading_group=s.reading_group
        WHERE r.reading_text LIKE 'τω καιρω εκεινω%' AND r.status='text'""").fetchone()[0]
    assert n == 0
