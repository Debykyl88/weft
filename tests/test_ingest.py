import pathlib

from weft import ingest as ingest_mod


def test_load_is_idempotent(con):
    first = ingest_mod.load(con, ingest_mod.TRIPS)
    second = ingest_mod.load(con, ingest_mod.TRIPS)

    assert first.loaded == 266
    assert first.rejected == 0
    assert not first.skipped
    assert second.skipped
    assert second.loaded == 0


def test_force_reloads_an_unchanged_file(con):
    ingest_mod.load(con, ingest_mod.TRIPS)
    again = ingest_mod.load(con, ingest_mod.TRIPS, force=True)

    assert not again.skipped
    assert again.loaded == 266


def test_bad_rows_are_kept_with_a_reason(con, tmp_path):
    csv = tmp_path / "trips.csv"
    header = ",".join(ingest_mod.TRIPS.types)
    good = "1,2020-07-01 00:25:32,2020-07-01 00:33:39,1,1.5,1,N,238,75,2,8,0.5,0.5,0,0,0.3,9.3,0"
    bad = "1,not-a-time,2020-07-01 00:33:39,1,1.5,1,N,238,75,2,8,0.5,0.5,0,0,0.3,9.3,0"
    csv.write_text("\n".join([header, good, bad]) + "\n")

    source = ingest_mod.Source(
        table="trips_bad", path=csv, types=ingest_mod.TRIPS.types, required=ingest_mod.TRIPS.required
    )
    result = ingest_mod.load(con, source)

    assert result.loaded == 1
    assert result.rejected == 1
    reason = con.execute("SELECT reject_reason FROM raw.trips_bad__rejected").fetchone()[0]
    assert reason == "tpep_pickup_datetime_not_castable"


def test_manifest_records_the_file(con):
    ingest_mod.load(con, ingest_mod.ZONES)
    row = con.execute("SELECT source, rows_loaded, rows_rejected FROM meta.loads").fetchone()
    assert row == ("zones", 265, 0)
