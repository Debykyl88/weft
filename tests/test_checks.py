import pathlib

from weft import checks as checks_mod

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
