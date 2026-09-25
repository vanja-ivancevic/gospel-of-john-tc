"""Load the single project config (config.yaml) and resolve paths."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml


def project_root() -> Path:
    """Repo root = first parent containing config.yaml."""
    here = Path(__file__).resolve()
    for p in [here, *here.parents]:
        if (p / "config.yaml").exists():
            return p
    raise FileNotFoundError("config.yaml not found above " + str(here))


# Sections every config.yaml must define; a missing one should fail at load, not deep in a stage.
_REQUIRED_SECTIONS = ("seed", "paths", "corpus", "witness", "metrics", "validation", "stats",
                      "genealogy", "stylometry", "synoptic_ranges", "stability", "dashboard")


def _validate_config(raw: dict) -> None:
    """Fail fast (and loudly) on a broken config: wrong types, missing keys, out-of-range values.

    Converts what used to be late KeyErrors deep inside pipeline stages into one clear error at
    load time; also warns on unknown top-level sections, which usually means a typo."""
    import sys

    missing = [k for k in _REQUIRED_SECTIONS if k not in raw]
    if missing:
        raise KeyError(f"config.yaml missing required sections: {missing}")
    unknown = set(raw) - set(_REQUIRED_SECTIONS)
    if unknown:
        print(f"WARNING: unknown config sections (typo?): {sorted(unknown)}", file=sys.stderr)

    if not isinstance(raw["seed"], int):
        raise ValueError("seed must be an integer")
    stats = raw["stats"]
    for key in ("fdr_alpha", "n_permutations", "n_bootstrap"):
        if key not in stats:
            raise KeyError(f"config stats.{key} missing")
    if not (0 < stats["fdr_alpha"] < 1):
        raise ValueError("stats.fdr_alpha must be in (0, 1)")
    for key in ("n_permutations", "n_bootstrap", "genealogy_bootstrap", "robustness_bootstrap",
                "stylometry_permutations"):
        if key in stats and (not isinstance(stats[key], int) or stats[key] < 1):
            raise ValueError(f"stats.{key} must be a positive integer")

    g = raw["genealogy"]
    if not (0 < g["max_modal"] < 1):
        raise ValueError("genealogy.max_modal must be in (0, 1)")
    if not (2 <= g["n_clusters"] <= g.get("validation_k_max", g["n_clusters"])):
        raise ValueError("genealogy.n_clusters must be >= 2 and <= validation_k_max")
    for key in ("min_units", "min_extant", "min_overlap", "n_clusters"):
        if not isinstance(g[key], int) or g[key] < 1:
            raise ValueError(f"genealogy.{key} must be a positive integer")

    d = raw["dashboard"]
    if not isinstance(d["early_witness_max_date"], int) or d["early_witness_max_date"] <= 0:
        raise ValueError("dashboard.early_witness_max_date must be a positive year")
    if not (0 < d["low_confidence_min_eff_families"]):
        raise ValueError("dashboard.low_confidence_min_eff_families must be > 0")
    if not (0 <= raw["stability"]["colour_floor_pct"] < 100):
        raise ValueError("stability.colour_floor_pct must be in [0, 100)")
    if not (0 < raw["stability"]["anchor_consensus"] <= 1):
        raise ValueError("stability.anchor_consensus must be in (0, 1]")


@dataclass(frozen=True)
class Config:
    raw: dict
    root: Path

    def path(self, key: str) -> Path:
        """Resolve a paths.<key> entry to an absolute path under the repo root."""
        try:
            rel = self.raw["paths"][key]
        except KeyError:
            raise KeyError(f"unknown path key {key!r} (paths has: "
                           f"{sorted(self.raw['paths'])})") from None
        return (self.root / rel).resolve()

    def __getitem__(self, key: str):
        return self.raw[key]


@lru_cache(maxsize=1)
def load_config() -> Config:
    root = project_root()
    with open(root / "config.yaml", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)
    _validate_config(raw)
    return Config(raw=raw, root=root)
