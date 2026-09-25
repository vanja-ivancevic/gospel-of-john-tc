"""Config load-time validation: a broken config.yaml must fail fast, loudly, naming the key.

config.py is the single source of constants for every stage; these tests pin that load succeeds on
the real config, unknown path keys raise a KeyError naming the key, and _validate_config rejects
out-of-range values and missing sections at load time (instead of a late crash deep in a stage).
"""
from __future__ import annotations

import copy

import pytest

from john_tc.config import _validate_config, load_config


def test_load_config_succeeds():
    cfg = load_config()
    assert isinstance(cfg["seed"], int)
    assert (cfg.root / "config.yaml").exists()


def test_unknown_path_key_raises_keyerror_naming_key():
    with pytest.raises(KeyError, match="nonexistent"):
        load_config().path("nonexistent")


def test_unmutated_raw_passes_validation():
    """Control for the mutation tests below: the shipped config's raw dict validates cleanly
    (deep-copied so an accidental in-place mutation by the validator would show up here)."""
    _validate_config(copy.deepcopy(load_config().raw))


@pytest.mark.parametrize("mutation,exc", [
    (lambda raw: raw["genealogy"].__setitem__("max_modal", 5), ValueError),
    (lambda raw: raw["stats"].__setitem__("fdr_alpha", 0), ValueError),
    (lambda raw: raw.pop("corpus"), KeyError),
])
def test_mutated_raw_fails_fast(mutation, exc):
    """max_modal=5 leaves (0, 1); fdr_alpha=0 leaves (0, 1); a deleted required section must trip
    the missing-sections check — each detected by _validate_config, not by a stage downstream."""
    raw = copy.deepcopy(load_config().raw)
    mutation(raw)
    with pytest.raises(exc):
        _validate_config(raw)
