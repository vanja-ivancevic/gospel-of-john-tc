"""Corrections of the published collation: only what the transcriptions bear out, and always said."""
from __future__ import annotations

import copy
import json
from html import unescape

import pytest
from lxml import etree

from john_tc.config import load_config
from john_tc.ingest import source_corrections as sc
from john_tc.ingest.apparatus import _reading_text

T = "{http://www.tei-c.org/ns/1.0}"


@pytest.fixture(scope="module")
def corrections():
    return sc.load()


@pytest.fixture(scope="module")
def published(corrections):
    """app_id -> text -> sigla, from the untouched files."""
    out = {}
    for f in load_config().path("ecm_positive").glob("*.xml"):
        for app in etree.parse(str(f)).iter(T + "app"):
            key = f"{app.get('n')}/{app.get('from')}-{app.get('to')}"
            if key in corrections:
                out[key] = {_reading_text(r): set(r.get("wit").split()) - {"basetext"} for r in app.findall(T + "rdg")}
    return out


def test_every_transcription_bears_the_correction_out(corrections):
    sc.check(corrections)


def test_the_check_refuses_a_hand_that_has_the_other_word(corrections):
    """01 itself wrote the word the others are wrongly cited for."""
    wrong = copy.deepcopy(corrections)
    wrong["B04K6V15/26-26"]["witnesses"].append("01*")
    with pytest.raises(ValueError, match="01"):
        sc.check(wrong)


def test_the_store_differs_from_the_files_only_by_the_moves(corrections, published, store):
    for app_id, c in corrections.items():
        got: dict[str, set] = {}
        for text, raw in store.execute("""SELECT reading_text, witness_raw FROM attestation
                JOIN readings USING (app_id, reading_id) WHERE app_id=?""", [app_id]).fetchall():
            got.setdefault(text, set()).add(raw)
        want = {k: set(v) for k, v in published[app_id].items()}
        want[c["from"]] -= set(c["witnesses"])
        assert (c["to"] not in want) == bool(c.get("new"))
        want.setdefault(c["to"], set()).update(sc.arrivals(c))
        assert got == {k: v for k, v in want.items() if v}


def test_a_siglum_that_is_not_there_stops_the_build():
    rdg = lambda wit: etree.Element(T + "rdg", wit=wit)                              # noqa: E731
    readings = [("α", rdg("01 basetext")), ("β", rdg("03r 05"))]
    fix = {"from": "β", "to": "α", "witnesses": ["03r"]}
    sc.move("x", readings, fix)
    assert [r.get("wit") for _, r in readings] == ["01 basetext 03r", "05"]
    with pytest.raises(ValueError, match="03r"):
        sc.move("x", readings, fix)
    with pytest.raises(ValueError, match="not in the collation"):
        sc.move("x", readings, fix | {"from": "γ"})


def test_the_absence_of_a_word_needs_its_neighbours():
    text = [" ειπεν ουν ισ τω πετρω "]
    assert sc._borne_out({"from": "om", "to": "ουν", "written": "ειπεν ουν"}, text)
    assert not sc._borne_out({"from": "om", "to": "ουν", "written": "ουν"}, text)
    assert not sc._borne_out({"from": "om", "to": "ουν", "written": "τω πετρω"}, text)
    assert sc._borne_out({"from": "ουν", "to": "om", "written": "ουν ις"}, text)
    assert not sc._borne_out({"from": "ουν", "to": "om", "written": "ουν ο ις"}, text)


def test_only_an_absence_can_be_added_and_an_empty_reading_goes():
    app = etree.Element(T + "app")
    rdg = lambda n, text, wit, **k: etree.SubElement(app, T + "rdg", n=n, wit=wit, **k)          # noqa: E731
    rows = [("ο", rdg("a", "ο", "01 basetext")), ("ουν", rdg("b", "ουν", "P66V 109")),
            ("lac", rdg("zz", "lac", "0290", type="lac"))]
    fix = {"from": "ουν", "to": "om", "new": True, "witnesses": ["P66V", "109"]}
    with pytest.raises(ValueError, match="new absence"):
        sc.move("x", rows, fix | {"to": "και"})
    sc.move("x", rows, fix)
    assert [(r.get("n"), r.get("type"), r.get("wit")) for r in app] == [
        ("a", None, "01 basetext"), ("c", "om", "P66V 109"), ("zz", "lac", "0290")]


def test_every_correction_is_said_on_both_pages(corrections):
    root = load_config().root / "site"
    for app_id, c in corrections.items():
        chapter, verse = sc.reference(app_id)
        rows = json.loads((root / f"data/chapters/{chapter}.json").read_text(encoding="utf-8"))["verses"]
        said = [x for x in next(v for v in rows if v["v"] == verse)["corrected"] if x["unit"] == app_id.split("/")[1]]
        assert len(said) == 1
        assert len(said[0]["first"] + said[0]["later"]) == len(c["witnesses"])
        html = unescape((root / f"john/{chapter}/{verse}/index.html").read_text(encoding="utf-8"))
        assert said[0]["text"] in html
    top = json.loads((root / "data/summary.json").read_text(encoding="utf-8"))
    assert [(x["c"], x["v"], x["n"]) for x in top["corrected"]] == [
        (*sc.reference(a), len(c["witnesses"])) for a, c in corrections.items()]
