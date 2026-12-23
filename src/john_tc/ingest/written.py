"""What the first hand of a manuscript wrote, verse by verse, from the IGNTP transcriptions.

A verse is a list of passages, because 032 copies 6:54-55 twice. A passage is dict(p=page, t=tokens) and
a token is one of

    "κλαιο̣ντας"                    a word: [lost letters] in brackets, a dot under a damaged one
    "·"                            punctuation; it belongs to the word before it
    dict(t="θς", x="θεος", k="n")  a sacred name in its short form, and the word (missing for a slip of the pen)
    dict(t="ιβ", x=12, k="d")      a number written with letters
    dict(t="το¯", x="τον")         any other word that is not written out
    dict(g="4 letters lost")       a gap between words, in words; gaps side by side are one
    dict(p="f. 248r")              the page turns here; in=True if it turns inside the word before
    dict(a=[...], c=[["01Cca", [...]], ["01Ccb2"]])   words the first hand wrote, and what each corrector made
                                   of them, in order; one without words went back to the first hand's text

Spelling, dieresis, apostrophes and the bar for a final nu are kept as the transcription has them.
Running titles, page and section numbers, marginal signs and line breaks are left out.
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from functools import cache
from itertools import groupby
from pathlib import Path

from lxml import etree

from john_tc.config import load_config
from john_tc.ingest.editions import sblgnt_verses
from john_tc.ingest.transcriptions import T, page_label

NU_BAR = "¯"
_DOT = "\N{COMBINING DOT BELOW}"
_ASIDE = {T + t for t in ("fw", "note", "seg", "num", "lb", "cb", "space")}
_UNITS = {"char": "letter", "word": "word", "line": "line", "verse": "verse"}
# Hands as the transcriptions name them -> as the collation cites them.
_HANDS = {"firsthand": "C*", "corrector": "C", "corrector1": "C1", "corrector2": "C2", "correctorca": "Cca",
          "correctorcb": "Ccb", "correctorcb2": "Ccb2", "secunda_manu": "Csm", "S1": "S1", "S2": "S2"}


@cache
def short_forms() -> dict:
    """Sacred names and number signs with the words they stand for (data/curated/short_forms.json)."""
    path = load_config().root / "data" / "curated" / "short_forms.json"
    return json.loads(path.read_text(encoding="utf-8"))


def siglum(ga: str, hand: str) -> str:
    """The corrector's siglum in the collation: 01 and correctorca -> 01Cca. Bezae's hands have letters."""
    if hand not in _HANDS and not re.fullmatch(r"[A-L]\d?", hand):
        raise ValueError(f"unknown hand {hand!r} in {ga}")
    return ga + _HANDS.get(hand, hand)


def _gap(el: etree._Element) -> tuple[str, str]:
    """(how much, unit) of a <gap>: a number, a range, 'rest', 'part' or 'unspecified'. ('end', '') where the
    manuscript breaks off. An unknown kind stops the build."""
    n, unit = el.get("extent") or "", el.get("unit") or ""
    if el.get("reason") == "witnessEnd" and not n and not unit:
        return "end", ""
    if unit not in _UNITS or not re.fullmatch(r"\d+(-\d+)?|rest|part|unspecified", n):
        raise ValueError(f"unknown kind of gap: {dict(el.attrib)}")
    return n, unit


def gap_words(run: list[tuple[str, str]], where: str = "middle") -> str:
    """Gaps of one kind side by side, in words. `where` in the verse they stand: start, middle or end."""
    unit = run[0][1]
    if not unit:
        return "the manuscript breaks off here"
    if unit == "verse":
        return {"start": "beginning of the verse lost", "end": "rest of the verse lost"}.get(where, "part of the verse lost")
    sizes = [[int(x) for x in n.split("-")] for n, _ in run if n[0].isdigit()]
    low, high = sum(s[0] for s in sizes), sum(s[-1] for s in sizes)
    parts, name = len(run) - len(sizes), _UNITS[unit]
    whole = f"{low}–{high} {name}s" if low != high else f"{low} {name}{'' if low == 1 else 's'}"
    if any(n == "unspecified" for n, _ in run):
        return f"{name}s lost"
    if not parts:
        return f"{whole} lost"
    if not high:
        return f"part of a {name} lost" if parts == 1 else f"parts of {parts} {name}s lost"
    return f"{whole} and part{'' if parts == 1 else 's'} of {'another' if parts == 1 else 'others'} lost"


def _settle(tokens: list, whole_verse: bool) -> list:
    """Join gaps that stand side by side and put them in words. A verse gap takes in the lines beside it."""
    words = [i for i, t in enumerate(tokens) if _survives(t)]
    out, i = [], 0
    while i < len(tokens):
        run = []
        while i + len(run) < len(tokens) and "g" in _dict(tokens[i + len(run)]):
            run.append(tokens[i + len(run)]["g"])
        if not run:
            out.append(tokens[i])
            i += 1
            continue
        where = "middle" if not whole_verse else "end" if not words or i > words[-1] else (
            "start" if i < words[0] else "middle")
        big = [g for g in run if g[1] == "verse"]
        for _, same in groupby(big[:1] + [g for g in run if g[1] in ("", "char", "word")] if big else run, key=lambda g: g[1]):
            out.append(dict(g=gap_words(list(same), where)))
        i += len(run)
    return out


def _dict(token) -> dict:
    return token if isinstance(token, dict) else {}


def _survives(token) -> bool:
    """Has letters of the first hand."""
    if isinstance(token, str):
        return any(c.isalpha() for c in token)
    return "t" in token or any(_survives(x) for x in token.get("a", []))


class _Word:
    """Letters of one <w> with their state, collected in the order of the page."""

    def __init__(self) -> None:
        self.letters: list[tuple[str, str]] = []      # (letter, '' | 'lost' | 'damaged' | 'gap')
        self.full = ""                                # with the letters the editors spell out
        self.short = False                            # some of them are not on the page
        self.kind = None                              # nomSac | num
        self.turns: list[str] = []                    # pages that begin inside the word

    def add(self, text: str | None, state: str, silent: bool) -> None:
        for ch in unicodedata.normalize("NFC", re.sub(r"\s+", "", text or "")):
            self.full += ch
            if silent:
                self.short = True
                continue
            if unicodedata.combining(ch) and self.letters:
                self.letters[-1] = (self.letters[-1][0] + ch, self.letters[-1][1])
            else:
                self.letters.append((ch, state))

    def walk(self, el: etree._Element, state: str = "", silent: bool = False) -> None:
        self.add(el.text, state, silent)
        for x in el:
            if x.tag == T + "pb":
                self.turns.append(page_label(x))
            elif x.tag == T + "gap":
                n, unit = _gap(x)
                self.letters.append(("." * int(n) if n.isdigit() and unit == "char" else "…", "gap"))
                self.full += self.letters[-1][0]
            elif x.tag == T + "supplied":
                self.walk(x, "lost", silent)
            elif x.tag == T + "unclear":
                self.walk(x, state or "damaged", silent)
            elif x.tag == T + "ex":
                self.walk(x, state, True)
            elif x.tag in (T + "abbr", T + "hi", T + "w"):
                self.kind = x.get("type") if x.tag == T + "abbr" else self.kind
                self.walk(x, state, silent)
            elif x.tag not in _ASIDE:
                raise ValueError(f"unexpected <{etree.QName(x).localname}> inside a word")
            self.add(x.tail, state, silent)

    @property
    def text(self) -> str:
        out, open_ = "", False
        for ch, state in self.letters:
            lost = state in ("lost", "gap")
            if lost != open_:
                out += "[" if lost else "]"
                open_ = lost
            out += ch + (_DOT if state == "damaged" and ch.isalpha() else "")
        return out + ("]" if open_ else "")

    @property
    def bare(self) -> str:
        return "".join(ch for ch, _ in self.letters)

    def token(self) -> str | dict | None:
        if not self.letters:
            return None
        if self.kind:
            forms, form = short_forms(), bare(self.bare)
            if form in forms["not_short"]:            # a whole word under the bar of a sacred name
                return self.text
            if self.kind == "num":
                return dict(t=self.text, x=forms["num"][form]["n"], k="d")
            row = dict(t=self.text, k="n")
            return row | dict(x=forms["nomSac"][form]) if form in forms["nomSac"] else row
        if self.short or NU_BAR in self.full:
            return dict(t=self.text, x=self.full.replace(NU_BAR, "ν"))
        return self.text


def bare(text: str) -> str:
    """Lower-case letters without dots, dieresis or brackets."""
    s = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in s if c.isalpha() or c in "…." or c == NU_BAR)


def _tokens(el: etree._Element, ga: str) -> list:
    out: list = []
    if el.tag == T + "rdg" and (el.text or "").strip():        # two corrections stand without <w>
        out.append(unicodedata.normalize("NFC", el.text.strip()))
    for x in el:
        if x.tag == T + "w":
            w = _Word()
            w.walk(x)
            if (t := w.token()) is not None:
                out.append(t)
            out += [dict(p=p, **{"in": True}) for p in w.turns]
        elif x.tag == T + "pc":
            out.append("".join(x.itertext()).strip())
        elif x.tag == T + "gap":
            if x.get("unit") == "char" and out and _dict(out[-1]).get("k") == "n":
                out[-1].pop("x", None)                # its end is lost, so the form cannot be spelled out
            out.append(dict(g=_gap(x)))
        elif x.tag == T + "pb":
            out.append(dict(p=page_label(x)))
        elif x.tag == T + "app":
            first = [r for r in x if r.get("type") == "orig"]
            if len(first) != 1:
                raise ValueError(f"{ga}: a correction without one first reading")
            a = _settle(_tokens(first[0], ga), False)
            fixed = [(siglum(ga, r.get("hand")), _settle(_tokens(r, ga), False)) for r in x if r.get("type") == "corr"]
            if all(to == a for _, to in fixed):       # only the line or the writing changed
                out += a
            else:
                out.append(dict(a=a, c=[[who] if to == a else [who, to] for who, to in fixed]))
        elif x.tag not in _ASIDE:
            raise ValueError(f"{ga}: unexpected <{etree.QName(x).localname}> in a verse")
    return out


def read(ga: str, folder: Path | None = None) -> dict[tuple[int, int], list[dict]]:
    """(chapter, verse) -> passages, for the verses of which the transcription has words."""
    root = etree.parse(str((folder or load_config().path("transcriptions")) / f"04_{ga}.xml")).getroot()
    out: dict[tuple[int, int], list[dict]] = {}
    page, before, left = None, None, None          # the verse before, and the page on which its words end
    carried: dict[tuple, tuple] = {}               # verses that begin on that page
    for el in root.iter(T + "pb", T + "ab"):
        if el.tag == T + "pb":
            page = page_label(el)
            continue
        m = re.fullmatch(r"B04K(\d+)V(\d+)", el.get("n") or "")
        if not m:
            continue
        t = _tokens(el, ga)
        start = page
        while t and isinstance(t[0], dict) and "p" in t[0]:    # the page turned before the first word
            start = t.pop(0)["p"]
        while t and isinstance(t[-1], dict) and "p" in t[-1] and "in" not in t[-1]:
            t.pop()
        if any(_survives(x) or "c" in _dict(x) for x in t):
            verse = int(m[1]), int(m[2])
            passage = dict(p=start, t=_settle(t, True))
            out.setdefault(verse, []).append(passage)
            if before and start == left:
                carried[verse] = before
            before, left = verse, next((x["p"] for x in reversed(t) if "p" in _dict(x)), start)
    # Where more verses are missing than a page of this book holds, whole leaves are lost. A verse that then
    # opens with a gap began on a lost page, and the page before the loss is not its page.
    held = Counter(p["p"] for passages in out.values() for p in passages)
    for verse, last in carried.items():
        first = out[verse][0]
        if "g" in _dict(first["t"][0]) and _between(last, verse) > max(held.values()):
            first["p"] = None
    return out


@cache
def _lengths() -> dict[int, int]:
    """Verses in each chapter."""
    out: dict[int, int] = {}
    for vid in sblgnt_verses():
        c, v = (int(x) for x in re.fullmatch(r"B04K(\d+)V(\d+)", vid).groups())
        out[c] = max(out.get(c, 0), v)
    return out


def _between(a: tuple[int, int], b: tuple[int, int]) -> int:
    """How many verses stand between two."""
    def place(c: int, v: int) -> int:
        return sum(n for k, n in _lengths().items() if k < c) + v
    return place(*b) - place(*a) - 1
