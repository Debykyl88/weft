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


def test_reconciliation_finds_missing_and_double_counted_trips(loaded, monkeypatch, capsys):
    missing, both = loaded.execute("SELECT min(trip_id), max(trip_id) FROM main.fct_trips").fetchone()
    loaded.execute("DELETE FROM main.fct_trips WHERE trip_id = ?", [missing])
    loaded.execute(
        "INSERT INTO main.trips_quarantine (trip_id, reason) VALUES (?, 'negative_total')", [both]
    )

    check = next(c for c in checks_mod.discover(ROOT / "checks") if c.name == "quarantine_reconciles")
    assert loaded.execute(check.sql).fetchall() == [(missing, 1, 0, 0), (both, 1, 1, 1)]

    monkeypatch.setattr(cli, "_connect", lambda args: loaded)
    assert cli.main(["check"]) == 1
    report = " ".join(capsys.readouterr().out.split())
    assert f"quarantine_reconciles FAILED (2 rows) trip_id: {missing}, {both}" in report


def test_reconciliation_catches_duplicate_and_unstaged_ids(loaded):
    first, last = loaded.execute("SELECT min(trip_id), max(trip_id) FROM main.fct_trips").fetchone()
    loaded.execute("DELETE FROM main.fct_trips WHERE trip_id = ?", [first])
    loaded.execute("INSERT INTO main.fct_trips SELECT * FROM main.fct_trips WHERE trip_id = ?", [last])
    loaded.execute("UPDATE main.trips_quarantine SET trip_id = trip_id + 1000000")

    result = next(r for r in checks_mod.run(loaded, ROOT / "checks") if r.name == "quarantine_reconciles")
    quarantined = loaded.execute("SELECT count(*) FROM main.trips_quarantine").fetchone()[0]
    assert result.failures == 2 + 2 * quarantined
    assert len(result.sample_trip_ids) == 5


def test_run_reports_trip_ids_without_dumping_other_columns(tmp_path, capsys):
    (tmp_path / "example.sql").write_text("SELECT 42 AS trip_id, 'other data' AS detail")

    assert cli.main(["run", "--warehouse", ":memory:", "--checks", str(tmp_path)]) == 1
    error = capsys.readouterr().err
    assert "example (1 rows) trip_id: 42" in error
    assert "other data" not in error


def test_check_runner_counts_in_the_database_and_samples_five_rows(tmp_path):
    (tmp_path / "many.sql").write_text("SELECT i AS trip_id FROM range(1000) t(i)")

    class CountingCursor:
        def __init__(self, cur, owner):
            self._cur, self._owner = cur, owner
            self.description = cur.description

        def fetchone(self):
            row = self._cur.fetchone()
            self._owner.rows_fetched += 1 if row is not None else 0
            return row

        def fetchmany(self, count):
            rows = self._cur.fetchmany(count)
            self._owner.rows_fetched += len(rows)
            return rows

        def fetchall(self):
            rows = self._cur.fetchall()
            self._owner.rows_fetched += len(rows)
            return rows

    class CountingConnection:
        def __init__(self, con):
            self._con, self.rows_fetched = con, 0

        def execute(self, sql):
            return CountingCursor(self._con.execute(sql), self)

    import duckdb

    counting = CountingConnection(duckdb.connect())
    results = checks_mod.run(counting, tmp_path)

    assert len(results) == 1
    assert results[0].failures == 1000
    assert results[0].sample_trip_ids == (0, 1, 2, 3, 4)
    assert counting.rows_fetched <= 6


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
