"""What the pages rely on, and what a reader must be able to see."""
from __future__ import annotations

import csv
import json
import re
import shutil
from pathlib import Path

import duckdb
import pytest

from john_tc.config import load_config


@pytest.fixture(scope="module")
def site(store, tmp_path_factory):
    results = load_config().path("reports") / "results.json"
    if not results.exists():
        pytest.skip("run the pipeline first")
    from john_tc.site.export_data import export
    out = tmp_path_factory.mktemp("site") / "data"
    export(json.loads(results.read_text(encoding="utf-8")), out)
    return out


def _j(site, name):
    return json.loads((site / name).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def chapters(site):
    return {c: _j(site, f"chapters/{c}.json") for c in range(1, 22)}


def _verse(chapters, c, v):
    return next(x for x in chapters[c]["verses"] if x["v"] == v)


def _wits(verse, unit, reading):
    if "w" in reading:
        return reading["w"]
    assert set(unit.get("lessons", [])) <= set(unit.get("gone", []))
    other = set(unit.get("gone", [])) | {w for r in unit["r"] for w in r.get("w", [])}
    return [w for w in verse["present"] if w not in other]


def test_every_place_has_one_printed_reading_and_consistent_counts(chapters):
    for ch in chapters.values():
        for v in ch["verses"]:
            for u in v["units"]:
                base = [r for r in u["r"] if r.get("base")]
                assert len(base) == 1 and u["r"][0] is base[0], (ch["chapter"], v["v"], u["id"])
                for r in u["r"]:
                    assert r["n"] == len(_wits(v, u, r)), (ch["chapter"], v["v"], u["id"])
                seen = [w for r in u["r"] for w in _wits(v, u, r)]
                assert len(seen) == len(set(seen)), "a manuscript under two readings"


def test_slots_spell_the_base_text_and_point_to_their_place(chapters, store):
    from john_tc.ingest.editions import base_text, plain
    base = base_text()
    for c, ch in chapters.items():
        for v in ch["verses"]:
            words = " ".join(t for t, _ in v["slots"] if t).split()
            assert [plain(w) for w in words] == [plain(w) for w in base[f"B04K{c}V{v['v']}"]]
            for t, i in v["slots"]:
                assert i is None or plain(v["units"][i]["lemma"]) == plain(t)


def test_famous_omissions_are_on_the_page(chapters):
    assert {"P66", "P75", "01", "03"} <= set(_verse(chapters, 5, 4)["omit"])
    assert {"P66", "P75", "01", "03"} <= set(_verse(chapters, 7, 53)["omit"])
    v = _verse(chapters, 1, 18)
    u = next(u for u in v["units"] if u["id"] == "12-12")
    assert {"P66", "P75", "01", "03"} <= set(_wits(v, u, u["r"][0]))
    assert u["kind"] == "split" and u["lead"]["Byz"] == "υιος"
    v = _verse(chapters, 19, 14)
    u = next(u for u in v["units"] if u["id"] == "18-18")
    assert "L735" in u["lessons"]                          # sixth hour in one lesson, third in another


def test_passage_at_another_place(site):
    v = {x["id"]: x for x in _j(site, "verses.json")}
    at = v["B04K8V4"]["elsewhere"]
    assert "69" in at and "69" not in v["B04K7V53"]["elsewhere"]      # 69 repeats 7:53 after 7:52
    assert v["B04K8V11"]["elsewhere"]["1582S"] == "John 21:25"
    assert at["13"] == "Luke 21:38" and at["1"] == at["1582"] == "John 21:25" and at["1128"] == "John 7:36"
    assert not {"1689", "05", "2193"} & set(at) and "elsewhere" not in v["B04K5V4"]


def test_notes_name_places_that_exist(chapters):
    for n in json.loads((load_config().root / "data/curated/notes.json").read_text())["notes"]:
        c, v = map(int, n["verse"].split(":"))
        ids = {u["id"] for u in _verse(chapters, c, v)["units"]}
        assert {u.split("/")[1] for u in n["units"]} <= ids, n["verse"]


def test_all_witnesses_are_listed_and_percentages_need_enough_places(site):
    w = _j(site, "witnesses.json")
    assert len(w) == 236 and {"P52", "032S"} <= {x["ga"] for x in w}
    assert all(x["placed"] == (x["diag"] >= load_config()["families"]["min_diagnostic"]) for x in w)
    known = {x["ga"] for x in w}
    assert all(n["ga"] in known for x in w for n in x["near"])


def test_summary_lists(site):
    s = _j(site, "summary.json")
    assert len(s["chapters"]) == 21 and all(c["passed"] for c in s["checks"])
    assert len(s["version"]["data"]) == 10 and "chapters" in str(s["findings"]).lower()
    assert not {"nan", "None"} & set(re.findall(r"\w+", " ".join(s["findings"] + s["more_findings"])))


def test_downloads_match_their_dictionary(site):
    d = site.parent / "downloads"
    words = (d / "README.md").read_text(encoding="utf-8")
    for name, n in (("verses.csv", 879), ("witnesses.csv", 236)):
        rows = list(csv.DictReader(open(d / name, encoding="utf-8")))
        assert len(rows) == n and name in words
    places = {r["app_id"]: int(r["n_manuscripts"]) for r in csv.DictReader(open(d / "places.csv", encoding="utf-8"))}
    total = dict.fromkeys(places, 0)
    for r in csv.DictReader(open(d / "readings.csv", encoding="utf-8")):
        if r["status"] == "text":
            total[r["app_id"]] += int(r["n_first_hands"])
    assert total == places
    assert (d / "readings.csv").stat().st_size > 0 and (d / "places.csv").stat().st_size > 0


def test_export_refuses_results_from_another_store(site):
    from john_tc.site.export_data import export
    r = json.loads((load_config().path("reports") / "results.json").read_text(encoding="utf-8"))
    copy = site.parent / "copy.duckdb"
    shutil.copy(load_config().path("collation_db"), copy)
    with duckdb.connect(str(copy)) as con:
        con.execute("UPDATE metrics_verse SET thin=NOT thin WHERE verse_id='B04K3V16'")
    with pytest.raises(SystemExit, match="store has changed"):
        export(r, site.parent / "never", copy)
    assert not (site.parent / "never").exists()


def test_site_on_disk_is_the_exported_one(site):
    """site/data here is what the code writes today. In CI the pipeline has just written it; whether the
    committed files match is a separate step there."""
    live = load_config().root / "site" / "data"
    for f in sorted(site.rglob("*.json")):
        assert f.read_bytes() == (live / f.relative_to(site)).read_bytes(), f.name


def test_pages_use_only_fields_the_export_writes(site):
    """Every group and kind in the data has a label on the site."""
    core = (load_config().root / "site/js/core.js").read_text(encoding="utf-8")
    kinds = {u["kind"] for c in range(1, 22) for v in _j(site, f"chapters/{c}.json")["verses"]
             for u in v["units"]}
    for k in kinds | set(_j(site, "summary.json")["groups"]):
        assert re.search(rf"\b{k}: ", core), k


def test_page_scripts_are_all_referenced():
    root = load_config().root / "site"
    text = "".join(p.read_text(encoding="utf-8") for p in [root / "index.html", *(root / "js").glob("*.js")])
    for p in Path(root / "js").glob("*.js"):
        assert p.name in text
