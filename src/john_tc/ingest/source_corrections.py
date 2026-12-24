"""Mistakes in the published collation that the transcriptions of the same project show.

data/curated/source_corrections.json names the place, the wrong and the right reading, and every siglum
that moves. The files in data/raw stay as published: the store is built with the sigla moved (`move`), and
the build stops if a siglum is not where the list says or if the transcription of that hand does not
have the word (`check`). The verse pages, the method page and the report say what was changed.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from lxml import etree

from john_tc.config import load_config
from john_tc.ingest.editions import plain
from john_tc.ingest.sigla import Siglum, parse_siglum
from john_tc.ingest.transcriptions import T


def path() -> Path:
    return load_config().root / "data" / "curated" / "source_corrections.json"


def load() -> dict[str, dict]:
    """app_id -> correction."""
    rows = json.loads(path().read_text(encoding="utf-8"))["corrections"]
    out = {r["unit"]: r for r in rows}
    if len(out) != len(rows):
        raise ValueError("two corrections for one place")
    return out


def hands(correction: dict) -> list[Siglum]:
    return [parse_siglum(w) for w in correction["witnesses"]]


def reference(app_id: str) -> tuple[int, int]:
    """Chapter and verse of a place."""
    c, v = re.match(r"B04K(\d+)V(\d+)/", app_id).groups()
    return int(c), int(v)


def move(app_id: str, readings: list[tuple[str, etree._Element]], correction: dict) -> None:
    """Move the listed sigla from one reading to the other. `readings`: (text, <rdg>) of the place."""
    found = {k: [r for text, r in readings if text == correction[k]] for k in ("from", "to")}
    if any(len(r) != 1 for r in found.values()):
        raise ValueError(f"{app_id}: the readings of the correction are not in the collation")
    (wrong,), (right,) = found["from"], found["to"]
    cited, listed = wrong.get("wit").split(), correction["witnesses"]
    if len(set(listed)) != len(listed) or not set(listed) <= set(cited):
        raise ValueError(f"{app_id}: not cited for {correction['from']}: {sorted(set(listed) - set(cited))}")
    wrong.set("wit", " ".join(w for w in cited if w not in listed))
    right.set("wit", " ".join([*right.get("wit").split(), *listed]))


def words_of(root: etree._Element, verse_id: str, first_hand: bool) -> set[str]:
    """Words a transcription has in a verse, without those of the other hands."""
    other = "corr" if first_hand else "orig"
    return {plain("".join(w.itertext())) for ab in root.iter(T + "ab") if ab.get("n") == verse_id
            for w in ab.iter(T + "w") if not any(a.get("type") == other for a in w.iterancestors(T + "rdg"))}


def check(corrections: dict[str, dict]) -> None:
    """Does the transcription of every hand have the word, and not the one the collation cites it for?"""
    folder = load_config().path("transcriptions")
    for app_id, c in corrections.items():
        for raw, s in zip(c["witnesses"], hands(c), strict=True):
            root = etree.parse(str(folder / f"04_{s.base_ga}.xml")).getroot()
            words = words_of(root, app_id.split("/")[0], s.hand == "firsthand")
            if plain(c["written"]) not in words or plain(c["from"]) in words:
                raise ValueError(f"{app_id}: the transcription does not bear out the correction for {raw}")
