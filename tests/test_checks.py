import pathlib

import pytest

from weft import checks as checks_mod
from weft import cli

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_all_checks_pass_on_the_sample(loaded):
    results = checks_mod.run(loaded, ROOT / "checks")
    assert results, "no checks were discovered"
    failed = [r for r in results if not r.ok]
    assert not failed, [(r.name, r.failures) for r in failed]


def test_a_broken_fact_table_is_caught(loaded):
    loaded.execute(
        "INSERT INTO main.fct_trips (trip_id, pickup_at, dropoff_at, total_amount, duration_minutes,"
        " pickup_location_id, pickup_borough) VALUES (999999, now(), now(), -5, 10, 1, 'Manhattan')"
    )
    results = {r.name: r for r in checks_mod.run(loaded, ROOT / "checks")}

    assert not results["fct_no_negative_totals"].ok
    assert results["fct_no_negative_totals"].failures == 1
    assert not results["quarantine_reconciles"].ok


def test_an_unknown_zone_is_caught(loaded):
    loaded.execute(
        "INSERT INTO main.fct_trips (trip_id, pickup_at, dropoff_at, total_amount, duration_minutes,"
        " pickup_location_id, pickup_borough) VALUES (999998, now(), now(), 5, 10, 99999, NULL)"
    )
    results = {r.name: r for r in checks_mod.run(loaded, ROOT / "checks")}
    assert not results["fct_pickup_zone_known"].ok


@pytest.fixture
def mixed_checks(tmp_path):
    (tmp_path / "01.sql").write_text("-- name: before\nSELECT 1 WHERE FALSE")
    (tmp_path / "02.sql").write_text("-- name: broken\nSELEC 1")
    (tmp_path / "03.sql").write_text("-- name: violations\n-- description: bad data\nSELECT 1")
    (tmp_path / "04.sql").write_text("-- name: after\nSELECT 1 WHERE FALSE")
    return tmp_path


def test_bad_sql_does_not_hide_other_check_results(con, mixed_checks):
    before, broken, violations, after = checks_mod.run(con, mixed_checks)

    assert before.ok and after.ok
    assert broken.name == "broken"
    assert not broken.ok and broken.failures == 0
    assert "SELEC" in broken.error
    assert not violations.ok and violations.failures == 1
    assert violations.error is None


def test_check_prints_the_error_and_continues(mixed_checks, capsys):
    code = cli.main(["check", "--warehouse", ":memory:", "--checks", str(mixed_checks)])
    output = capsys.readouterr()
    report = " ".join(output.out.split())

    assert code == 1
    assert output.err == ""
    assert "before ok" in report
    assert "broken FAILED" in report
    assert "SELEC" in report
    assert "violations FAILED (1 rows)" in report
    assert "after ok" in report


def test_run_names_broken_checks_and_reports_row_failures(mixed_checks, capsys):
    code = cli.main(["run", "--warehouse", ":memory:", "--checks", str(mixed_checks)])
    error = capsys.readouterr().err

    assert code == 1
    assert "run failed: check failed" in error
    assert "check broken could not run:" in error
    assert "SELEC" in error
    assert "violations (1 rows) bad data" in error
    assert "Traceback" not in error
