"""The plain page of each verse says what site/data says, and leads somewhere."""
from __future__ import annotations

import json
import re
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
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
                until=_j("summary.json")["early_until"])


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


def _files(root: Path) -> dict[str, bytes]:
    return {str(f.relative_to(root)): f.read_bytes()
            for f in [*sorted((root / "john").rglob("*")), root / "sitemap.xml"] if f.is_file()}


def test_every_verse_has_a_page_and_nothing_else_does(data, written):
    want = {f"john/{v['c']}/{v['v']}/index.html" for v in data["verses"]} | {"sitemap.xml"}
    assert len(want) == 879 + 1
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


def test_links_resolve(pages, data):
    root, js = _live(), (_live() / "js" / "main.js").read_text(encoding="utf-8")
    verses = {(v["c"], v["v"]) for v in data["verses"]}
    own = {vp.path_of(v) for v in data["verses"]}
    for row, _, _, p in pages:
        assert len(p.ids) == len(set(p.ids))
        assert f"/#/john/{row['c']}/{row['v']}" in p.links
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


def test_sitemap_lists_the_canonical_addresses_and_robots_names_it(pages, written):
    ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    locs = [x.text for x in ElementTree.parse(written / "sitemap.xml").iter(f"{ns}loc")]
    front = re.search(r'<link rel="canonical" href="([^"]+)">',
                      (_live() / "index.html").read_text(encoding="utf-8")).group(1)
    assert locs == [front, *(p.canonical for *_, p in pages)]
    assert f"Sitemap: {front}sitemap.xml" in (_live() / "robots.txt").read_text().splitlines()


def test_names_are_those_of_the_interactive_pages():
    js = "".join((_live() / "js" / f).read_text(encoding="utf-8") for f in ("core.js", "text.js"))
    for k, name in (vp.GROUP_NAME | vp.KIND | vp.CHANGE).items():
        assert re.search(rf'\b{k}: "{re.escape(name)}"', js), k


def test_numbers_round_as_in_the_browser():
    assert [vp.num(x) for x in (0.25, 0.75, 6.12, 0.0, 1.15)] == ["0.3", "0.8", "6.1", "0.0", "1.1"]
