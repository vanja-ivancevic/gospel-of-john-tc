"""The same input gives the same numbers, whatever order sets and hashes come in."""
from __future__ import annotations

import os
import subprocess
import sys


def test_results_do_not_depend_on_hash_order(store):
    code = ("import json; from john_tc.metrics import dates, corrections; from john_tc.analysis import "
            "changes; print(json.dumps([dates.five_four_date_signal(), "
            "corrections.summarize(corrections.corrections()), changes.words_in_dispute()]))")
    out = {subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True,
                          env=os.environ | {"PYTHONHASHSEED": seed}).stdout for seed in ("1", "2")}
    assert len(out) == 1
