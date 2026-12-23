"""The plain page of each verse says what site/data says, and leads somewhere."""
from __future__ import annotations

import json
import re
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from shutil import which
from subprocess import run
from xml.etree import ElementTree

import pytest

from john_tc.config import load_config
from john_tc.site import verse_pages as vp

VOID = {"meta", "link", "br"}


class Page(HTMLParser):
    """Links, ids and text of a page; an element closed out of turn is an error."""

    def __init__(self, html: str):
        super().__init__()
        self.links, self.ids, self.open, self.meta, self.canonical = [], [], [], {}, None
        self.feed(html)
        self.close()
        assert not self.open, self.open

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag not in VOID:
            self.open.append(tag)
        if "id" in a:
            self.ids.append(a["id"])
        if tag == "meta":
            self.meta[a.get("name") or a.get("property")] = a.get("content")
        if tag == "link" and a["rel"] == "canonical":
            self.canonical = a["href"]
        elif "href" in a:
            self.links.append(a["href"])

    def handle_endtag(self, tag):
        assert self.open.pop() == tag, tag


def _live() -> Path:
    return load_config().root / "site"


def _j(name: str):
    return json.loads((_live() / "data" / name).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def data():
    return dict(chapters=[_j(f"chapters/{c['c']}.json") for c in _j("summary.json")["chapters"]],
                verses=_j("verses.json"), witnesses=_j("witnesses.json"),
                top=_j("summary.json"))


@pytest.fixture(scope="module")
def written(data, tmp_path_factory):
    """The pages as the code writes them today from the published data."""
    out = tmp_path_factory.mktemp("pages")
    vp.write(out, **data)
    return out


@pytest.fixture(scope="module")
def pages(data, written):
    text = {(ch["chapter"], v["v"]): v for ch in data["chapters"] for v in ch["verses"]}
    out = []
    for row in data["verses"]:
        html = (written / vp.path_of(row).strip("/") / "index.html").read_text(encoding="utf-8")
        out.append((row, text[row["c"], row["v"]], html, Page(html)))
    return out


@pytest.fixture(scope="module")
def lists(written):
    """Address -> the page that lists the chapters, and those that list the verses of one."""
    out = {}
    for path in ["/john/", *(f"/john/{c}/" for c in range(1, 22))]:
        html = (written / path.strip("/") / "index.html").read_text(encoding="utf-8")
        out[path] = html, Page(html)
    return out


def _files(root: Path) -> dict[str, bytes]:
    return {str(f.relative_to(root)): f.read_bytes()
            for f in [*sorted((root / "john").rglob("*")), root / "sitemap.xml"] if f.is_file()}


def test_every_verse_has_a_page_and_nothing_else_does(data, written):
    want = {f"john/{v['c']}/{v['v']}/index.html" for v in data["verses"]}
    assert len(want) == 879
    want |= {f"john/{c}/index.html" for c in range(1, 22)} | {"john/index.html", "sitemap.xml"}
    assert set(_files(written)) == want == set(_files(_live()))


def test_pages_on_disk_are_the_ones_the_code_writes(written):
    assert _files(written) == _files(_live())


def test_each_page_has_its_own_head(pages):
    seen = {k: set() for k in ("title", "description", "canonical")}
    for row, _, html, p in pages:
        ref = f"John {row['c']}:{row['v']}"
        title = re.search("<title>(.*?)</title>", html).group(1)
        assert title.startswith(f"{ref} ") and re.search(rf"{ref}\b", p.meta["description"])
        assert p.canonical == p.meta["og:url"] and p.canonical.endswith(vp.path_of(row))
        assert p.meta["og:description"] == p.meta["description"]
        for k, x in zip(seen, (title, p.meta["description"], p.canonical)):
            seen[k].add(x)
    assert {len(x) for x in seen.values()} == {len(pages)}


def test_counts_are_those_of_the_data(pages):
    for row, verse, html, p in pages:
        where, about = (row["c"], row["v"]), p.meta["description"]
        n = [int(x) for x in re.findall(r"\d+", about.split(".")[0].replace(f"John {row['c']}:{row['v']}", ""))]
        assert n == ([row["omit"], row["text"]] if row["omit"] else [row["text"]]), where
        assert (f"differ at {vp.plural(row['places'], 'place')}" in about) == (row["places"] > 0), where
        if row["omit"]:
            gone = re.search(r"<p>Without it: (.*?)</p>", html).group(1)
            assert sorted(re.sub("<.*?>", "", gone).split()) == sorted(verse["omit"]), where
        else:
            assert "Without it" not in html and "none leaves it out" in about, where


def test_readings_and_their_manuscripts_are_those_of_the_data(pages):
    for row, verse, html, _ in pages:
        parts = dict(re.findall(r'<section class="unit" id="u([\d-]+)">(.*?)</section>', html, re.S))
        assert set(parts) == {u["id"] for u in verse["units"]}, (row["c"], row["v"])
        for u in verse["units"]:
            where = (row["c"], row["v"], u["id"])
            shown = re.findall(r'<dd class="small">(.*?)</dd>', parts[u["id"]], re.S)
            assert len(shown) == len(u["r"]), where
            for r, dd in zip(u["r"], shown):
                who = vp.witnesses_of(verse, u, r)
                assert len(who) == r["n"], where
                if not who:
                    assert dd.startswith("No first hand") and r["c"], where
                    continue
                assert int(re.match(r"\d+", dd).group()) == r["n"], where
                full = re.search(r"<summary>All \d+</summary>(.*?)</details>", dd) or \
                    re.match(r"\d+ manuscripts?: ([^\n]*?)(?=<div>|$)", dd)
                names = re.sub("<.*?>", "", full.group(1)).split()
                assert sorted(x.rstrip("?") for x in names) == sorted(who), where
                assert {x.rstrip("?") for x in names if x.endswith("?")} == set(r.get("vid", [])), where


def test_text_is_the_text_of_the_data(pages):
    for _, verse, html, _ in pages:
        assert " ".join(t for t, _ in verse["slots"] if t) in unescape(html)
        assert verse["en"] in unescape(html)
        assert all(n["text"] in unescape(html) for n in verse.get("notes", []))


def test_links_resolve(pages, lists, data):
    root, js = _live(), (_live() / "js" / "main.js").read_text(encoding="utf-8")
    verses = {(v["c"], v["v"]) for v in data["verses"]}
    own = {vp.path_of(v) for v in data["verses"]} | set(lists)
    assert all(f"/#/john/{row['c']}/{row['v']}" in p.links for row, _, _, p in pages)
    for p in [*(p for *_, p in pages), *(p for _, p in lists.values())]:
        assert len(p.ids) == len(set(p.ids))
        for x in set(p.links):
            if x.startswith("/#/"):
                path = x[3:].split("?")[0].split("/")
                if path[0] == "john":
                    c = int(path[1])
                    assert (c, int(path[2]) if len(path) > 2 else 1) in verses, x
                else:
                    assert path == [""] or f'p[0] === "{path[0]}"' in js, x
            elif x.startswith("#"):
                assert x[1:] in p.ids, x
            elif x.startswith("/"):
                assert x in own or (root / x[1:]).is_file(), x
            else:
                assert x.startswith(("https://", "data:")), x


def test_sitemap_lists_the_canonical_addresses_and_robots_names_it(pages, lists, written):
    ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    locs = [x.text for x in ElementTree.parse(written / "sitemap.xml").iter(f"{ns}loc")]
    front = re.search(r'<link rel="canonical" href="([^"]+)">',
                      (_live() / "index.html").read_text(encoding="utf-8")).group(1)
    assert locs == [front, *(p.canonical for _, p in lists.values()), *(p.canonical for *_, p in pages)]
    assert f"Sitemap: {front}sitemap.xml" in (_live() / "robots.txt").read_text().splitlines()


def test_names_are_those_of_the_interactive_pages():
    js = "".join((_live() / "js" / f).read_text(encoding="utf-8") for f in ("core.js", "text.js"))
    kinds = {k: n for k, n in vp.KIND.items() if k != "edition_base"}
    assert vp.KIND["edition_base"] in js
    for k, name in (vp.GROUP_NAME | kinds | vp.CHANGE).items():
        assert re.search(rf'\b{k}: "{re.escape(name)}"', js), k


def test_numbers_round_as_in_the_browser():
    assert [vp.num(x) for x in (0.25, 0.75, 6.12, 0.0, 1.15)] == ["0.3", "0.8", "6.1", "0.0", "1.1"]


def _parts(html):
    return dict(re.findall(r'<section class="unit" id="u([\d-]+)">(.*?)</section>', html, re.S))


def test_a_phrase_kept_only_as_a_whole_carries_no_meaning(pages):
    """Copies that keep the phrase can differ inside it. At 7:8 that is "not" against "not yet"."""
    seen = 0
    for _, verse, html, _ in pages:
        parts = _parts(html)
        for u in verse["units"]:
            first = re.search(r"<dt>.*?</dt>", parts[u["id"]], re.S).group()
            b = u["r"][0]
            partly = b.get("exact", b["n"]) < b["n"]
            assert (vp.WHOLE in first) == partly
            assert ('class="gloss"' in first) == ("g" in b and not partly)
            assert ("Spelling aside, " in parts[u["id"]]) == partly
            seen += partly and "g" in b
    assert seen                                          # the case exists, so the rule is tested


def _hands(data):
    return {w["ga"]: w["hands_when"] for w in data["witnesses"] if "hands_when" in w}


def test_correctors_are_named_in_words(data):
    hands = _hands(data)

    def say(raw):
        return vp.corrector(raw, hands)[1:]

    assert say("01S1r") == (False, f"01 (hand S1, {hands['01']['S1']})")
    assert say("05B") == (False, f"05 (hand B, {hands['05']['B']})")
    assert say("05secunda") == (False, "05 (second hand)")
    assert say("05C")[1].startswith("05 (hand C") and say("1582C") == (False, "1582")
    assert say("P66C*V") == (True, "P66 (probably)")
    assert say("032SC1") == (False, "032S (hand C1)")
    assert say("2193CAV") == (False, "2193 (probably)")
    assert say("L141-R8CV") == (False, "L141 (one lesson) (probably)")
    assert say("69-2C") == (False, "69 (one of its copies)")


def test_every_corrector_of_the_data_is_on_the_page(pages, data):
    known = {w["ga"] for w in data["witnesses"]}
    for _, verse, html, _ in pages:
        parts = _parts(html)
        for u in verse["units"]:
            shown = re.findall(r'<dd class="small">(.*?)</dd>', parts[u["id"]], re.S)
            for r, dd in zip(u["r"], shown):
                said = ", ".join(re.findall(r"<div>Corrected to this(?: by the copyist)? in (.*?)</div>", dd))
                named = {x.split(" ")[0] for x in re.split(r", (?=[PL]?\d+S?\b(?!th|–))", said) if x}
                want = {vp.corrector(raw, {})[0] for raw in r.get("c", [])}
                assert named == want and want <= known


def test_words_that_na28_leaves_out_are_called_base_text(pages):
    for row, verse, html, _ in pages:
        for u in verse["units"]:
            part, here = _parts(html)[u["id"]] if row["c"] == 5 else "", vp.base_only(row, u)
            if row["c"] != 5:
                assert not here
                continue
            assert here == (row["v"] == 4 or row["v"] == 3 and int(u["id"].split("-")[0]) >= 20)
            assert ('<span class="tag">base text</span>' in part) == here
            assert ('<span class="tag">printed</span>' in part) != here


def test_references_stand_apart_from_manuscript_numbers(pages):
    n = 0
    for row, _, html, _ in pages:
        for said in re.findall(r"have it at another place: (.*?)\.</p>", html):
            for x in said.split("; "):
                assert re.fullmatch(r"after \w+ \d+:\d+ in [\w<>/]+(, [\w<>/]+)*", x), x
            n += 1
        assert ("elsewhere" in row) >= ("at another place" in html)
    assert n == 12


def test_lists_give_the_numbers_of_the_data(lists, data):
    chapters = data["top"]["chapters"]
    rows = re.findall(r'<tr><td><a href="/john/(\d+)/">.*?</a></td><td class="n">(\d+)</td><td class="n">(\d+)</td>',
                      lists["/john/"][0])
    assert [tuple(map(int, x)) for x in rows] == [(c["c"], c["verses"], c["split"]) for c in chapters]
    for ch in chapters:
        rows = re.findall(r'<tr><td><a href="/john/(\d+)/(\d+)/">.*?</a></td>' + r'<td class="n">(\d+)</td>' * 3,
                          lists[f"/john/{ch['c']}/"][0])
        assert [tuple(map(int, x)) for x in rows] == [
            (v["c"], v["v"], v["places"], v["split"], v["omit"]) for v in data["verses"] if v["c"] == ch["c"]]
        assert ch["split"] == sum(int(x[3]) for x in rows)


def test_the_site_leads_to_the_plain_pages():
    noscript = re.search("<noscript>(.*?)</noscript>", (_live() / "index.html").read_text(encoding="utf-8"), re.S)
    assert 'href="john/"' in noscript.group(1)
    assert 'href="john/${c}/${n}/"' in (_live() / "js" / "text.js").read_text(encoding="utf-8")


def test_folds_open_in_print(pages):
    css = (_live() / "style.css").read_text(encoding="utf-8").split("@media print")[1]
    assert ".plain details::details-content{content-visibility:visible" in css
    assert all('class="plain"' in html for _, _, html, _ in pages)


_ASK_CORE_JS = """
import { readFileSync } from "node:fs";
const { core, witnesses, sigla } = JSON.parse(readFileSync(0, "utf8"));
globalThis.document = { querySelector: () => null, querySelectorAll: () => [] };
globalThis.fetch = async () => ({ ok: true, json: async () => witnesses });
const js = await import("data:text/javascript;base64," + Buffer.from(core).toString("base64"));
await js.witnesses();
console.log(JSON.stringify(sigla.map(x => { const c = js.corrector(x); return [c.ga, c.own, c.text]; })));
"""


@pytest.mark.skipif(not which("node"), reason="node is not installed")
def test_both_kinds_of_page_name_every_corrector_alike(data):
    """core.js names correctors on the interactive pages, verse_pages.py on the plain ones."""
    sigla = sorted({x for ch in data["chapters"] for v in ch["verses"] for u in v["units"] for r in u["r"]
                    for x in r.get("c", [])})
    assert sigla
    said = run(["node", "--input-type=module", "-e", _ASK_CORE_JS], capture_output=True, text=True, check=True,
               encoding="utf-8", input=json.dumps(dict(
                   core=(_live() / "js" / "core.js").read_text(encoding="utf-8"),
                   witnesses=data["witnesses"], sigla=sigla))).stdout
    there = [(ga, own, unescape(re.sub("<.*?>", "", text))) for ga, own, text in json.loads(said)]
    assert dict(zip(sigla, there)) == {x: vp.corrector(x, _hands(data)) for x in sigla}


def test_every_dated_hand_carries_its_date(data):
    """Also one that changed no scored place, such as J1 in Codex Bezae, who supplied words left out at 15:3."""
    from john_tc.metrics.corrections import correctors
    for (ga, hand), k in correctors().items():
        raw = ga + hand
        assert vp.corrector(raw, _hands(data))[2] == f"{ga} (hand {hand}, {k['when']})"
