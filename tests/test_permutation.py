"""Known answers for the exact window scan behind the passage and section placement tests."""
from __future__ import annotations

import numpy as np
import pytest

from john_tc.validate.interpolations import window_scan


def _means(x, k):
    return np.convolve(x, np.ones(k) / k, mode="valid")


def test_planted_trough_is_the_single_lowest_window():
    x = np.ones(40)
    x[13:25] = 0.1
    r = window_scan(_means(x, 12), 13, 12, largest=False)
    assert (r["rank"], r["n_windows"]) == (1, 29)
    assert r["p"] == pytest.approx(1 / 29) and r["value"] == pytest.approx(0.1)
    assert abs(r["next_start"] - 13) >= 12 and r["next_value"] > r["value"]


def test_direction_matters():
    x = np.ones(40)
    x[13:25] = 0.1
    assert window_scan(_means(x, 12), 13, 12, largest=True)["rank"] == 29


def test_ties_count_against_the_window():
    r = window_scan(np.ones(10), 4, 2)
    assert (r["rank"], r["p"]) == (10, 1.0)


def test_one_position_has_nothing_to_compare():
    r = window_scan(np.array([3.0]), 0, 5)
    assert (r["rank"], r["p"], r["next_start"]) == (1, 1.0, None)
