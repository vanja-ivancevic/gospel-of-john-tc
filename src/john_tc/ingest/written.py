"""What the first hand of a manuscript wrote, verse by verse, from the IGNTP transcriptions.

A verse is a list of passages, because 032 copies 6:54-55 twice. A passage is dict(p=page, t=tokens) and
a token is one of

    "κλαιο̣ντας"                    a word: [lost letters] in brackets, a dot under a damaged one
    "·"                            punctuation; it belongs to the word before it
    dict(t="θς", x="θεος", k="n")  a sacred name in its short form, and the word (missing for a slip of the pen)
    dict(t="ιβ", x=12, k="d")      a number written with letters
    dict(t="το¯", x="τον")         any other word that is not written out
    dict(g=[4, "char"])            a gap; the number can be "1-2", "rest", "part" or None (not stated)
    dict(p="f. 248r")              the page turns here; in=True if it turns inside the word before
    dict(a=[...], c=[["01Cca", [...]]])   words the first hand wrote, and what each corrector made of them

Spelling, dieresis, apostrophes and the bar for a final nu are kept as the transcription has them.
Running titles, page and section numbers, marginal signs and line breaks are left out.
"""
from __future__ import annotations

import json
import re
import unicodedata
from functools import cache
from pathlib import Path

from lxml import etree

from john_tc.config import load_config
from john_tc.ingest.transcriptions import T, page_label

NU_BAR = "¯"
_DOT = "\N{COMBINING DOT BELOW}"
_ASIDE = {T + t for t in ("fw", "note", "seg", "num", "lb", "cb", "space")}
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
                n = x.get("extent") or ""
                self.letters.append(("." * int(n) if n.isdigit() else "…", "gap"))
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
            n = x.get("extent") or ""
            if x.get("unit") == "char" and out and isinstance(out[-1], dict) and out[-1].get("k") == "n":
                out[-1].pop("x", None)                # its end is lost, so the form cannot be spelled out
            out.append(dict(g=[int(n) if n.isdigit() else None if n == "unspecified" else n, x.get("unit")]))
        elif x.tag == T + "pb":
            out.append(dict(p=page_label(x)))
        elif x.tag == T + "app":
            first = [r for r in x if r.get("type") == "orig"]
            if len(first) != 1:
                raise ValueError(f"{ga}: a correction without one first reading")
            a = _tokens(first[0], ga)
            fixed = [[siglum(ga, r.get("hand")), _tokens(r, ga)] for r in x if r.get("type") == "corr"]
            fixed = [f for f in fixed if f[1] != a]
            out += [dict(a=a, c=fixed)] if fixed else a
        elif x.tag not in _ASIDE:
            raise ValueError(f"{ga}: unexpected <{etree.QName(x).localname}> in a verse")
    return out


def read(ga: str, folder: Path | None = None) -> dict[tuple[int, int], list[dict]]:
    """(chapter, verse) -> passages, for the verses of which the transcription has words."""
    root = etree.parse(str((folder or load_config().path("transcriptions")) / f"04_{ga}.xml")).getroot()
    out: dict[tuple[int, int], list[dict]] = {}
    page = None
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
        if any(_has_letters(x) for x in t):
            out.setdefault((int(m[1]), int(m[2])), []).append(dict(p=start, t=t))
    return out


def _has_letters(token) -> bool:
    if isinstance(token, str):
        return any(c.isalpha() for c in token)
    return "t" in token or any(_has_letters(x) for x in token.get("a", [])) or any(
        _has_letters(x) for _, c in token.get("c", []) for x in c)
