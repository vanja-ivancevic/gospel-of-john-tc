"""Shared SQL fragments — ONE canonical definition of the per-witness reading pick.

Every metric module (instability, stability, weighted, genealogy, robustness) must select the
same single reading per (unit, witness) and use the same substantive/orthographic boundary.
These fragments are assembled from config.yaml so the vocabulary lives in one place:

  pick precedence  hand_precedence (firsthand first), then the lemma-agreeing reading, then the
                   (unique) reading key — a total order, so picks are row-order independent
  substantive      reading_type IS NULL or in omission_reading_types ('om', 'om_verse')
  non-substantive  reading_type in nonsubstantive_reading_types ('subreading') -> folded into
                   agreement, never counted as divergence
  lacunose         reading_type in lacuna_reading_types ('lac') -> not extant

The editorial NA28 'basetext' never reaches attestation (excluded at ingest), so no filter here.
"""
from __future__ import annotations

from john_tc.config import load_config


def _in_list(types: list[str]) -> str:
    return "(" + ", ".join(f"'{t}'" for t in types) + ")"


def nonsubstantive_list() -> str:
    return _in_list(load_config()["metrics"]["nonsubstantive_reading_types"])


def omission_list() -> str:
    return _in_list(load_config()["metrics"]["omission_reading_types"])


def hand_rank_sql() -> str:
    """Total order over hand classes from config witness.hand_precedence."""
    order = load_config()["witness"]["hand_precedence"]
    arms = " ".join(f"WHEN '{h}' THEN {i}" for i, h in enumerate(order))
    return f"CASE hand {arms} ELSE {len(order)} END"


# Canonical per-(unit, witness) pick: one row out, deterministic under any input row order.
# Callers are expected to continue the CTE chain (one/ext/lem/...), so this exposes `pick`
# with the columns (app_id, base_ga, is_lemma, reading_type, reading_id).
PICK_CTE = f"""
att AS (
  SELECT r.app_id, r.reading_id, r.is_lemma, r.reading_type, a.base_ga, a.hand
  FROM readings r
  JOIN attestation a ON a.app_id=r.app_id AND a.reading_id=r.reading_id
  JOIN units u ON u.app_id=r.app_id
  WHERE u.app_type='main' AND r.reading_type IS DISTINCT FROM 'lac'),
pick AS (
  SELECT app_id, base_ga, is_lemma, reading_type, reading_id,
    row_number() OVER (PARTITION BY app_id, base_ga
      ORDER BY {hand_rank_sql()},
               (is_lemma OR reading_type IN {nonsubstantive_list()}) DESC,
               reading_id) AS rn
  FROM att)
"""


def agrees() -> str:
    """SQL boolean: the picked reading counts as agreement with the NA28 base."""
    return f"(is_lemma OR reading_type IN {nonsubstantive_list()})"


def diverges() -> str:
    """SQL boolean: the picked reading is substantive divergence from the NA28 base."""
    return f"(NOT is_lemma AND (reading_type IS NULL OR reading_type IN {omission_list()}))"
