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


def _table(path):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def test_downloads_match_their_dictionary(site):
    """Every column of every table is explained, under the heading of its file, and no other name is."""
    d = site.parent / "downloads"
    words = (d / "README.md").read_text(encoding="utf-8")
    for name, n in (("verses.csv", 879), ("witnesses.csv", 236), ("places.csv", None), ("readings.csv", None)):
        rows = _table(d / name)
        assert rows and n in (None, len(rows))
        part = words.split(f"## {name}")[1].split("\n## ")[0]
        assert not [c for c in rows[0] if f"`{c}`" not in part], name
    assert not [f.name for f in d.iterdir() if f.name != "README.md" and f.name not in words]
    places = {r["app_id"]: int(r["n_manuscripts"]) for r in _table(d / "places.csv")}
    total = dict.fromkeys(places, 0)
    for r in _table(d / "readings.csv"):
        if r["status"] == "text":
            total[r["app_id"]] += int(r["n_first_hands"])
    assert total == places
    assert all(r["siglum"] == f"GA {r['witness']}" for r in _table(d / "witnesses.csv"))


# ---- curated material

def _curated(name):
    return json.loads((load_config().root / "data/curated" / name).read_text(encoding="utf-8"))


def test_every_english_meaning_belongs_to_a_reading(chapters):
    places = {f"B04K{c}V{v['v']}/{u['id']}": u for c, ch in chapters.items() for v in ch["verses"]
              for u in v["units"]}
    glosses = _curated("glosses.json")
    assert "AI" in glosses["about"]                       # who made them stays on record
    for app, g in glosses["places"].items():
        texts = {r["t"] for r in places[app]["r"]}
        assert g["readings"] and set(g["readings"]) <= texts, app
        assert all(x.strip() for x in g["readings"].values()), app


def test_places_that_differ_in_wording_have_english(site, chapters):
    """Where groups lead with another word, added, omitted or rewritten words, and at every place with a
    note, the main readings carry a meaning; an empty reading needs none."""
    bare = [(r["c"], r["v"], r["u"]) for r in _j(site, "places.json")
            if ("title" in r or (r["k"] == "split" and r["ch"] in ("word", "added", "omitted", "rewritten")))
            and ((r["t"] and "g" not in r) or (r["o"] and "go" not in r))]
    assert not bare


def test_manuscripts_named_in_a_note_have_the_reading(chapters):
    for n in _curated("notes.json")["notes"]:
        c, v = map(int, n["verse"].split(":"))
        verse = _verse(chapters, c, v)
        for ga, want in n.get("names", {}).items():
            if want is None:
                assert ga in verse["omit"], (n["verse"], ga)
                continue
            at = [r["t"] for u in verse["units"] if u["id"] in {x.split("/")[1] for x in n["units"]}
                  for r in u["r"] if ga in _wits(verse, u, r)]
            assert at == [want], (n["verse"], ga, at)


def test_curated_accents_change_no_letter():
    from john_tc.ingest.editions import base_text, plain
    base = base_text()
    for ref, text in _curated("accents.json")["verses"].items():
        assert [plain(w) for w in text.split()] == [
            plain(w) for w in base["B04K{}V{}".format(*ref.split(":"))]], ref


def test_curated_sigla_exist(site):
    known = {w["ga"] for w in _j(site, "witnesses.json")}
    assert set(_curated("holdings.json")["holdings"]) <= known
    assert set(_curated("manuscript_notes.json")["notes"]) <= known
    assert all(n["text"] and n["source"] for n in _curated("manuscript_notes.json")["notes"].values())


def test_dated_correctors_occur_in_the_collation(store):
    from john_tc.metrics.corrections import correctors, hand_of
    seen = {(g, hand_of(w, g)) for g, w in store.execute(
        "SELECT DISTINCT base_ga, witness_raw FROM attestation WHERE hand='corrector'").fetchall()}
    table = correctors()
    assert set(table) <= seen
    assert all(r["when"] and r["who"] and int(r["early"] or 0) <= int(r["late"] or 0) for r in table.values())


# ---- longer phrases, damaged letters, search

def test_exact_words_of_a_phrase_are_counted_from_its_parts(chapters, store):
    """A copy counts as having a printed phrase only if it has the printed words at every smaller place
    inside. Counted here copy by copy in Python; the export counts in SQL."""
    picks = {}
    for a, g, k, st in store.execute("SELECT app_id, base_ga, reading_group, status FROM pick").fetchall():
        picks.setdefault(a, {})[g] = st == "text" and k == "base"
    parts = {}
    for vid, a, x, y in store.execute("""SELECT verse_id, app_id, app_from::INT, app_to::INT FROM units
                                         WHERE app_type='main' AND NOT is_overlay""").fetchall():
        parts.setdefault(vid, []).append((a, x, y))
    seen = 0
    for c, ch in chapters.items():
        for v in ch["verses"]:
            vid = f"B04K{c}V{v['v']}"
            for u in v["units"]:
                r = u["r"][0]
                if "exact" in r:
                    a, b = map(int, u["id"].split("-"))
                    inside = [p for p, x, y in parts[vid] if a <= x and y <= b]
                    full = [w for w in _wits(v, u, r) if all(picks[p].get(w) for p in inside)]
                    assert r["exact"] == len(full), (vid, u["id"])
                    seen += 1
    assert seen > 100


def test_uncertain_readings_are_marked(chapters):
    u = next(x for x in _verse(chapters, 1, 34)["units"] if x["id"] == "18-22")
    r = next(x for x in u["r"] if x["t"] == "εκλεκτος του θεου")
    assert r["vid"] == ["P106", "P5"] and "01" in r["w"]
    for ch in chapters.values():
        for v in ch["verses"]:
            assert all(set(r["vid"]) <= set(_wits(v, u, r)) for u in v["units"] for r in u["r"] if "vid" in r)


def test_places_agree_with_the_count_of_differing_editions(site):
    res = json.loads((load_config().path("reports") / "results.json").read_text(encoding="utf-8"))
    assert sum("sbl" in r for r in _j(site, "places.json")) == res["editions"]["differ"]


def test_places_show_every_leading_reading(site):
    for r in _j(site, "places.json"):
        third = {g for g, x in r["lead"].items() if x == 2}
        assert third == {g for m in r.get("more", []) for g in m["groups"]}, (r["c"], r["v"], r["u"])
        assert set(r.get("by", {})) == {g for g, x in r["lead"].items() if x in (1, 2)}
        if "sbl" in r:
            assert r["sbl"] in {r["t"], r["o"], *(m["t"] for m in r.get("more", []))}


def test_kind_of_book_is_decided_once(site):
    kinds = {w["ga"]: w["kind"] for w in _j(site, "witnesses.json")}
    corpus = _j(site, "summary.json")["corpus"]
    own = [k for ga, k in kinds.items() if not re.search(r"S\d*$", ga)]
    assert kinds["0141"] == "minuscule" and own.count("majuscule") == corpus["majuscules"]
    assert {r["witness"]: r["kind"] for r in _table(site.parent / "downloads/witnesses.csv")} == kinds


def test_search_covers_every_verse(site):
    rows = _j(site, "search.json")
    assert len(rows) == 879 and "love" in next(r for r in rows if (r["c"], r["v"]) == (3, 16))["en"]


def test_files_named_by_the_page_exist():
    root = load_config().root / "site"
    html = (root / "index.html").read_text(encoding="utf-8")
    for name in re.findall(r'(?:href|src|content)="(?:https://gospel-of-john-tc\.vercel\.app/)?([\w/.-]+\.\w+)"', html):
        assert (root / name).exists(), name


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


def test_export_refuses_a_difference_without_a_reason(site, monkeypatch):
    from john_tc.site import export_data
    r = json.loads((load_config().path("reports") / "results.json").read_text(encoding="utf-8"))
    open_ = {"stale": [], "manuscripts": {"05": {"differences": [dict(ref="20:28", written="θς", collation="", why=None)]}}}
    monkeypatch.setattr(export_data, "compare", lambda db: open_)
    with pytest.raises(SystemExit, match="05 20:28: θς against nothing"):
        export_data.export(r, site.parent / "never")
    assert not (site.parent / "never").exists()


def test_site_on_disk_is_the_exported_one(site):
    """site/data here is what the code writes today. In CI the pipeline has just written it; whether the
    committed files match is a separate step there."""
    live = load_config().root / "site" / "data"
    for f in sorted(site.rglob("*.json")):
        assert f.read_bytes() == (live / f.relative_to(site)).read_bytes(), f.name
    pages = [*(site.parent / "john").rglob("*.html"), site.parent / "sitemap.xml"]
    assert len(pages) == 902                            # tests/test_verse_pages.py looks inside them
    for f in pages:
        assert f.read_bytes() == (live.parent / f.relative_to(site.parent)).read_bytes(), f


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
