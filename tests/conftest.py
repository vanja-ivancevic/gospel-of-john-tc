from __future__ import annotations

import os

import duckdb
import pytest

from john_tc.config import load_config


def pytest_configure(config):
    """Without a store most checks skip. Where one is expected (CI), its absence is a failure."""
    built = load_config().path("collation_db").exists() and (load_config().path("reports") / "results.json").exists()
    if os.environ.get("REQUIRE_STORE") and not built:
        pytest.exit("REQUIRE_STORE is set, and there is no store or no reports/results.json", returncode=1)


@pytest.fixture(scope="session")
def store():
    """The built store, read-only. `python -m john_tc.pipeline` makes it."""
    path = load_config().path("collation_db")
    if not path.exists():
        pytest.skip("collation store not built")
    with duckdb.connect(str(path), read_only=True) as con:
        yield con
