"""One plain HTML page per verse, for search engines, link previews and readers without JavaScript.

site/john/<chapter>/<verse>/index.html   Greek, English, the readings and their manuscripts
site/sitemap.xml                         the front page and every verse page

The pages are written from the rows `export_data` has just made for site/data. They count nothing anew:
a number here is a number there. Address, menu, icon and credits come from site/index.html, so each has one
home. The names of groups, kinds and changes are those of site/js (a test compares them).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from html import escape
from pathlib import Path

from john_tc.config import load_config

GROUP_NAME = {"Alexandrian": "Alexandrian", "f1": "Family 1", "f13": "Family 13", "Byz": "Byzantine"}
KIND = {
    "split": "Groups read differently",
    "divided": "A group is divided",
    "edition": "The groups agree against the printed text",
    "minor": "Minority readings",
    "single": "One manuscript differs",
    "spelling": "Spelling only",
    "lectionary": "Opening of a church lesson",
}
CHANGE = {
    "order": "word order", "article": "article", "connective": "connective", "pronoun": "pronoun",
    "small": "small words", "form": "form of a word", "word": "another word", "added": "words added",
    "omitted": "words left out", "rewritten": "rewritten",
}
NOTE = {"lectionary": "opening formula", "unclear": "damaged"}
MAIN = ("split", "divided", "edition", "minor")       # shown open; the other kinds are folded
SHORT_LIST = 14                                       # longer lists of manuscripts are folded
WHOLE = "<i>phrase not changed as a whole</i>"


# ---------------------------------------------------------------- small pieces

def plural(n: int, one: str, many: str | None = None) -> str:
    return f"{n} {one if n == 1 else many or one + 's'}"


def num(x: float) -> str:
    """One decimal, halves up, as the interactive pages round."""
    return str(Decimal(x).quantize(Decimal("0.1"), ROUND_HALF_UP))


def by_siglum(ga: str) -> tuple:
    """Papyri, majuscules, minuscules, lectionaries, each by number."""
    first = {"P": 0, "0": 1, "L": 3}.get(ga[0], 2)
    return first, int(re.search(r"\d+", ga).group()), ga


def witnesses_of(verse: dict, unit: dict, reading: dict) -> list[str]:
    """The printed reading lists no witnesses in site/data: they are those present and listed nowhere else."""
    if "w" in reading:
        return reading["w"]
    other = set(unit.get("gone", [])) | {w for r in unit["r"] for w in r.get("w", [])}
    return [w for w in verse["present"] if w not in other]


def greek(text: str) -> str:
    lost = re.sub(r"\[(\d+(?:-\d+)?)(?: char)?\]", r"[about \1 letters lost]", escape(text))
    return f'<span class="gk" lang="grc">{lost}</span>'


def gloss(text: str) -> str:
    """English meaning; square brackets hold context from the verse."""
    return re.sub(r"\[(.+?)\]", r"<i>\1</i>", escape(text))


def _partly(reading: dict) -> bool:
    """A longer phrase that copies keep as a whole while some change words inside it."""
    return bool(reading.get("base")) and reading.get("exact", reading["n"]) < reading["n"]


def _words(text: str, unit: dict) -> str:
    return greek(text) if text else f"<i>{'left out' if unit['lemma'] else 'no word here'}</i>"


@dataclass(frozen=True)
class Shell:
    """What every page takes from site/index.html."""
    address: str
    icon: str
    menu: str
    credits: str

    @classmethod
    def read(cls, index: Path) -> Shell:
        html = index.read_text(encoding="utf-8")

        def part(pattern: str) -> str:
            m = re.search(pattern, html, re.S)
            if not m:
                raise ValueError(f"{index} has nothing that matches {pattern}")
            return m.group(1).replace('href="#/', 'href="/#/')

        credits = part(r"(<footer>.*?</footer>)")
        return cls(part(r'<link rel="canonical" href="([^"]+)/">'), part(r'(<link rel="icon"[^\n]+>)'),
                   part(r'(<nav aria-label="Main">.*?</nav>)'),
                   re.sub(r'\s*<span id="version"></span>', "", credits))


# ---------------------------------------------------------------- one verse

def path_of(row: dict) -> str:
    return f"/john/{row['c']}/{row['v']}/"


def describe(verse: dict, row: dict) -> str:
    """The sentence search engines and link previews show."""
    ref = f"John {row['c']}:{row['v']}"
    out = verse.get("omit", [])
    if out:
        lessons = all(g[0] == "L" for g in out)        # a lesson may simply stop before the verse
        who = plural(len(out), "Greek lectionary", "Greek lectionaries") if lessons else \
            plural(len(out), "Greek manuscript")
        have = plural(row["text"], "manuscript") if lessons else row["text"]
        s = [f"{who} {'leaves' if len(out) == 1 else 'leave'} out {ref}; {have} "
             f"{'has' if row['text'] == 1 else 'have'} it."]
    else:
        s = [f"{plural(row['text'], 'Greek manuscript')} {'has' if row['text'] == 1 else 'have'} {ref}, "
             "and none leaves it out."]
    if row["places"]:
        s.append(f"Copies differ at {plural(row['places'], 'place')}"
                 + (f", and groups of manuscripts read differently at {row['split']}." if row["split"] else "."))
    else:
        s.append("No difference in wording is recorded.")
    if verse.get("notes"):
        s.append(f"Well-known question: {', '.join(n['title'] for n in verse['notes'])}.")
    return " ".join(s)


def _list(ga: list[str], unsure: set[str], early: set[str]) -> str:
    return " ".join((f"<b>{w}</b>" if w in early else w) + ("?" if w in unsure else "")
                    for w in sorted(ga, key=by_siglum))


def _manuscripts(ga: list[str], early: set[str], until: int, unsure: set[str] = frozenset()) -> str:
    """How many and which; in a long list the early ones stand in front of the fold."""
    names = _list(ga, unsure, early)
    count = plural(len(ga), "manuscript")
    if len(ga) <= SHORT_LIST:
        return f"{count}: {names}"
    old = [g for g in ga if g in early]
    first = f"Copied by {until}: {_list(old, unsure, early)}" if old else f"None copied by {until}"
    return f"{count}. {first}.<details><summary>All {len(ga)}</summary>{names}</details>"


def _reading(verse: dict, unit: dict, r: dict, early: set[str], until: int) -> str:
    who, unsure = witnesses_of(verse, unit, r), set(r.get("vid", []))
    tags = ["printed"] if r.get("base") else []
    tags += [NOTE[r["note"]]] if "note" in r else []
    tags += [CHANGE[r["change"]]] if "change" in r else []
    more = []
    if _partly(r):
        exact = r["exact"]
        more.append(f"{exact or 'None'} of them {'has' if exact < 2 else 'have'} exactly the printed words"
                    + ("; the others differ or are damaged inside the phrase." if exact else "."))
    if "forms" in r:
        more.append(f"<details><summary>{plural(len(r['forms']), 'spelling')}</summary>" + "<br>".join(
            f"{_words(f['t'], unit)} {len(f['w'])}: {_list(f['w'], unsure, early)}" for f in r["forms"])
            + "</details>")
    if "c" in r:
        more.append("Corrected to this: " + " ".join(escape(c) for c in r["c"]))
    return (f"<dt>{WHOLE if _partly(r) else _words(r['t'], unit)}"
            + "".join(f'<span class="tag">{t}</span>' for t in tags)
            + (f'<span class="gloss">{gloss(r["g"])}</span>' if "g" in r else "") + "</dt>\n"
            + f'<dd class="small">{_manuscripts(who, early, until, unsure) if who else "No first hand has it."}'
            + "".join(f"<div>{m}</div>" for m in more) + "</dd>")


def _place(verse: dict, unit: dict, early: set[str], until: int) -> str:
    lemma = greek(unit["lemma"]) if unit["lemma"] else "Words added here"
    phrase = ' <span class="tag">whole phrase</span>' if unit.get("over") else ""
    s = [f'<section class="unit" id="u{unit["id"]}"><header><h3>{lemma}{phrase}</h3>'
         f'<span class="kind {unit["kind"]}">{KIND[unit["kind"]]}</span></header>']
    if unit["kind"] in ("split", "divided") and "lead" in unit:
        whole = _partly(unit["r"][0])
        s.append('<div class="lead"><span>Most copies of each group read:</span>' + "".join(
            f'<span><span class="grp"><i class="g-{g}"></i>{GROUP_NAME[g]}</span> '
            + ("<i>divided</i>" if t is None else WHOLE if whole and t == unit["r"][0]["t"] else _words(t, unit))
            + "</span>" for g, t in sorted(unit["lead"].items(), key=lambda x: list(GROUP_NAME).index(x[0])))
            + "</div>")
    s.append("<dl>" + "\n".join(_reading(verse, unit, r, early, until) for r in unit["r"]) + "</dl>")
    if unit.get("same"):
        s.append('<p class="small quiet">The Greek differs here in a way English does not show.</p>')
    if "lessons" in unit:
        s.append('<p class="small quiet">Counted under no reading, because their lessons differ here: '
                 f'{_list(unit["lessons"], set(), early)}.</p>')
    if "sbl" in unit:
        s.append('<p class="small quiet">The SBL Greek New Testament prints '
                 f'{greek(unit["sbl"]) if unit["sbl"] else "nothing"} here.</p>')
    return "".join(s) + "</section>"


def _left_out(verse: dict, row: dict, early: set[str], until: int) -> str:
    out = verse.get("omit", [])
    if not out:
        return ""
    s = [f'<div class="banner"><strong>{plural(len(out), "manuscript")} '
         f'{"leaves" if len(out) == 1 else "leave"} this verse out</strong>',
         f"<p>{row['text']} {'has' if row['text'] == 1 else 'have'} it."
         + (" All of those without it are lectionaries, where a lesson may simply stop before it."
            if all(g[0] == "L" for g in out) else "") + "</p>",
         f"<p>Without it: {_list(out, set(), early)}</p>"]
    at: dict[str, list[str]] = {}
    for ga, place in row.get("elsewhere", {}).items():
        if ga in verse["present"]:
            at.setdefault(place, []).append(ga)
    if at:
        s.append(f"<p>{sum(map(len, at.values()))} of those that have it have it at another place: " + "; ".join(
            f"after {place} {_list(ga, set(), early)}"
            for place, ga in sorted(at.items(), key=lambda x: (-len(x[1]), x[0]))) + ".</p>")
    if "omit_supplied" in verse:
        s.append(f"<p>A corrector added it in {_list(verse['omit_supplied'], set(), early)}.</p>")
    return "\n".join(s) + "</div>"


def _latin(verse: dict) -> str:
    if "latin" not in verse:
        return ""
    lacks, has = verse["latin"]["lacks"], verse["latin"]["has"]
    names = "; ".join(f"{escape(x.get('name') or x['siglum'])} ({escape(x['siglum'])})" for x in lacks)
    return (f"<h2>In Latin</h2>\n<p>{len(lacks)} of {len(lacks) + has} Latin Gospel manuscripts whose text runs on "
            f"before and after this verse lack it: {names}.</p>")


def page(shell: Shell, verse: dict, row: dict, prev: dict | None, following: dict | None, early: set[str],
         until: int) -> str:
    ref, address = f"John {row['c']}:{row['v']}", shell.address + path_of(row)
    title, about = f"{ref} in the Greek manuscripts", escape(describe(verse, row))
    live = f"/#/john/{row['c']}/{row['v']}"
    steps = "".join(f'<a rel="{rel}" href="{path_of(x)}">{text.format(x["c"], x["v"])}</a>' for x, rel, text in
                    ((prev, "prev", "← John {}:{}"), (following, "next", "John {}:{} →")) if x)
    places = sorted(verse["units"], key=lambda u: (int(u["id"].split("-")[0]), not u.get("over")))
    kinds: dict[str, list[str]] = {"main": [], "single": [], "rest": []}
    for u in places:
        kind = "main" if u["kind"] in MAIN else "single" if u["kind"] == "single" else "rest"
        kinds[kind].append(_place(verse, u, early, until))
    one, rest = len(kinds["single"]), len(kinds["rest"])
    fold = "<details><summary>{}</summary>{}</details>"
    body = [
        f'<div class="crumb"><span><a href="/#/">Map</a> / <a href="/#/john/{row["c"]}">John {row["c"]}</a></span>'
        f'<nav aria-label="Previous and next verse">{steps}</nav></div>',
        f"<h1>{ref}</h1>",
        f'<p class="text" lang="grc">{escape(" ".join(t for t, _ in verse["slots"] if t))}</p>',
        f'<p class="en">{escape(verse["en"])}</p>' if verse["en"] else "",
        '<p class="small quiet">Greek: the printed text of the collation. English: World English Bible, which '
        "follows the later majority text and can differ from the Greek above.</p>",
        '<p class="small quiet">The SBL Greek New Testament leaves this verse out.</p>' if row.get("not_in_sbl")
        else "",
        f'<p><a href="{live}">Open {ref} in the interactive edition</a> to see each reading by group and look up '
        "the manuscripts.</p>",
        *(f'<aside class="note"><strong>{escape(n["title"])}</strong><p>{escape(n["text"])}</p></aside>'
          for n in verse.get("notes", [])),
        _left_out(verse, row, early, until),
        "<h2>Readings</h2>",
        f"<p>{plural(row['text'], 'manuscript')} {'has' if row['text'] == 1 else 'have'} this verse, {row['early']} "
        f"of them copied by {until}. The groups read differently at {row['split']} of "
        f"{plural(row['places'], 'place')} with variation. Two manuscripts from different groups differ about "
        f"{num(row['d'])} times per 100 words (95% interval {num(row['lo'])}–{num(row['hi'])})."
        + (f" Little evidence: {escape(row['thin'])}." if "thin" in row else "") + "</p>",
        '<p class="small quiet">Counts follow the first hand of each manuscript. Those copied by '
        f"{until} are in bold. A question mark (P75?) means damaged letters and a probable reading. C "
        "after a number marks a corrector (04C2), C* the copyist’s own correction, S replacement leaves (032S). "
        'English meanings are this project’s <a href="/#/method?s=english">working translations</a>. P and a '
        "number is a papyrus, 0 and a number a book in capital letters, a plain number a later one in small "
        "letters, L a book of church lessons.</p>",
        *(kinds["main"] or ["<p>No reading here is shared by two or more manuscripts against the printed text.</p>"]),
        fold.format(f"{plural(one, 'place')} where one manuscript differs", "\n".join(kinds["single"])) if one else "",
        fold.format(f"{plural(rest, 'place')} with spelling differences or lesson openings only",
                    "\n".join(kinds["rest"])) if rest else "",
        _latin(verse),
    ]
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · Unstable John</title>
<meta name="description" content="{about}">
<link rel="canonical" href="{address}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{about}">
<meta property="og:type" content="article">
<meta property="og:url" content="{address}">
<meta property="og:image" content="{shell.address}/preview.png">
<meta name="twitter:card" content="summary_large_image">
{shell.icon}
<link rel="stylesheet" href="/style.css">
</head>
<body>
<a class="skip" href="#app">Skip to content</a>
<header class="top"><a class="brand" href="/#/">Unstable John</a>
{shell.menu}</header>
<main id="app" tabindex="-1">
{chr(10).join(x for x in body if x)}
</main>
{shell.credits}
</body>
</html>
"""


# ---------------------------------------------------------------- all of them

def sitemap(shell: Shell, verses: list[dict]) -> str:
    urls = "\n".join(f"<url><loc>{shell.address}{p}</loc></url>" for p in ["/", *map(path_of, verses)])
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}\n</urlset>\n')


def write(site: Path, chapters: list[dict], verses: list[dict], witnesses: list[dict], until: int) -> None:
    """Every page and the sitemap. `chapters`, `verses` and `witnesses` are the rows of site/data; `until` is
    the last year that counts as early."""
    shell = Shell.read(load_config().root / "site" / "index.html")
    early = {w["ga"] for w in witnesses if w["mid"] is not None and w["mid"] <= until}
    text = {(ch["chapter"], v["v"]): v for ch in chapters for v in ch["verses"]}
    for prev, row, following in zip([None, *verses], verses, [*verses[1:], None]):
        out = site / path_of(row).strip("/") / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(page(shell, text[row["c"], row["v"]], row, prev, following, early, until), encoding="utf-8")
    (site / "sitemap.xml").write_text(sitemap(shell, verses), encoding="utf-8")
