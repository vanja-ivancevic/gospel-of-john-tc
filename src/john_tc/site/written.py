"""Files behind "As written in" on the verse pages: site/data/written/<number>/<chapter>.json.

Each holds the verses of one manuscript in one chapter, as ingest/written.py reads them, with the reason
wherever a word differs from the collation (validate/written.py). written/index.json lists the manuscripts.
"""
from __future__ import annotations

from john_tc.ingest.written import read
from john_tc.validate.written import total


def files(result: dict) -> dict[str, dict]:
    """name -> contents. `result` is validate.written.compare()."""
    index = dict(
        order=list(result["manuscripts"]), chapters={}, n={ga: m["n"] for ga, m in result["manuscripts"].items()},
        total=total(result))
    out: dict[str, dict] = {"written/index.json": index}
    for ga, m in result["manuscripts"].items():
        why: dict[str, list] = {}
        for d in m["differences"]:
            why.setdefault(d["ref"], []).append(dict(w=d["written"], c=d["collation"], why=d["why"]))
        for (c, v), copies in read(ga).items():
            chapter = out.setdefault(f"written/{ga}/{c}.json", dict(ga=ga, chapter=c, verses={}))
            chapter["verses"][str(v)] = row = dict(copies=copies)
            if f"{c}:{v}" in why:
                row["differs"] = why[f"{c}:{v}"]
        index["chapters"][ga] = [f["chapter"] for name, f in out.items() if name.startswith(f"written/{ga}/")]
    return out
