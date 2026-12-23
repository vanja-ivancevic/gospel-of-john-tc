"""The gates pass on the real store and fail on stores broken in the ways that have happened."""
from __future__ import annotations

import shutil

import duckdb
import pytest

from john_tc.config import load_config
from john_tc.metrics.diversity import unit_table
from john_tc.metrics.families import write_votes
from john_tc.validate import interpolations as ip


@pytest.fixture(scope="module")
def db():
    path = load_config().path("collation_db")
    if not path.exists():
        pytest.skip("collation store not built; run the pipeline")
    return path


@pytest.fixture
def broken(db, tmp_path):
    """break_it(sql, ...) -> path of a copy with the statements applied and unit measures rebuilt."""
    def break_it(*statements: str):
        path = tmp_path / "broken.duckdb"
        shutil.copy(db, path)
        con = duckdb.connect(str(path))
        for s in statements:
            con.execute(s)
        write_votes(con)
        con.close()
        df = unit_table(path)
        con = duckdb.connect(str(path))
        con.register("_u", df)
        con.execute("CREATE OR REPLACE TABLE metrics_unit AS SELECT * FROM _u")
        con.close()
        return path
    return break_it


def test_known_cases_are_recovered(db):
    r = ip.run_gate(db)
    pa = r["pericope_adulterae"]
    assert r["gate_passed"] and pa["passed"] and r["john_5_4"]["passed"]
    assert pa["worst_rank"] == pa["n_passage"] == 12
    assert pa["omission_windows"]["n_windows"] == 879 - 12 + 1
    assert pa["target_mean"] < pa["rest_mean"]


def test_54_omitters_are_the_ones_the_apparatus_names(db):
    con = duckdb.connect(str(db), read_only=True)
    got = {r[0] for r in con.execute(
        "SELECT base_ga FROM verse_omission WHERE verse_id='B04K5V4'").fetchall()}
    con.close()
    assert got == {"P66", "P75", "01", "03", "04", "05", "029", "032S", "33", "157", "821", "1321",
                   "2718"}


def test_gates_pass(db):
    checks = ip.metric_checks(db)
    assert all(c["passed"] for c in checks.values()), checks
    assert ip.metric_gates(db) == dict.fromkeys(checks, True)
    assert len(load_config()["validation"]["unit_fixture"]) >= 12


def test_inverted_base_flags_fail(broken):
    path = broken(
        """UPDATE readings SET is_lemma = NOT is_lemma
           WHERE app_id IN (SELECT app_id FROM units WHERE app_type='main')""",
        """UPDATE scored SET reading_group =
           CASE WHEN reading_group='base' THEN 'x' ELSE 'base' END""")
    g = ip.metric_gates(path)
    assert not (g["one_base_reading"] or g["gaps_agree_with_base"] or g["hand_counted_units"])
    assert ip.run_gate(path)["gate_passed"]      # why the known cases alone are not enough


def test_missing_implied_support_fails(broken):
    g = ip.metric_gates(broken("DELETE FROM scored WHERE implied"))
    assert not (g["unit_coverage"] or g["hand_counted_units"])


def test_stale_measures_fail(db, tmp_path):
    path = tmp_path / "stale.duckdb"
    shutil.copy(db, path)
    con = duckdb.connect(str(path))
    con.execute("DELETE FROM scored WHERE base_ga='03'")
    con.close()
    assert not ip.metric_gates(path)["measures_match_store"]


def test_wrong_disagreement_fails(db, tmp_path):
    path = tmp_path / "wrong.duckdb"
    shutil.copy(db, path)
    con = duckdb.connect(str(path))
    con.execute("UPDATE metrics_unit SET between = 1 - between WHERE app_id='B04K11V19/2-4'")
    con.close()
    g = ip.metric_gates(path)
    assert not g["disagreement_recomputed"] and g["measures_match_store"]


def test_report_is_written_from_the_result(db, tmp_path):
    r = ip.run(db)
    text = ip.write_report(r, tmp_path / "c.md").read_text(encoding="utf-8")
    assert r["passed"] and "all checks pass" in text and "agree with the apparatus" in text
    assert "—" not in text and 2 <= len(ip.summary_lines(r)) <= 6
    r["passed"] = False
    r["metric_checks"]["unit_coverage"]["passed"] = False
    text = ip.write_report(r, tmp_path / "d.md").read_text(encoding="utf-8")
    assert "at least one check fails" in text and "agree with the apparatus" not in text
    assert "| unit coverage | FAIL |" in text
    assert "failing: unit_coverage" in ip.summary_lines(r)[-1]
