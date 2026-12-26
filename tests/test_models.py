import pathlib

import pytest

from weft import models as models_mod

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_dependencies_decide_the_order():
    models = models_mod.discover(ROOT / "models")
    order = models_mod.order(models)

    assert order.index("stg_trips") < order.index("trips_quarantine")
    assert order.index("trips_quarantine") < order.index("fct_trips")
    assert order.index("dim_zones") < order.index("fct_trips")
    assert order.index("fct_trips") < order.index("agg_borough_hourly")


def test_a_cycle_is_refused():
    models = {
        "a": models_mod.Model("a", pathlib.Path("a.sql"), ("b",), "select 1"),
        "b": models_mod.Model("b", pathlib.Path("b.sql"), ("a",), "select 1"),
    }
    with pytest.raises(models_mod.ModelError, match="cycle"):
        models_mod.order(models)


def test_a_missing_dependency_is_refused():
    models = {"a": models_mod.Model("a", pathlib.Path("a.sql"), ("nope",), "select 1")}
    with pytest.raises(models_mod.ModelError, match="does not exist"):
        models_mod.order(models)


def test_select_rebuilds_what_the_selection_needs(loaded):
    ran = models_mod.build(loaded, ROOT / "models", select={"fct_trips"})
    assert ran[-1] == "fct_trips"
    assert set(ran) >= {"stg_trips", "dim_zones", "trips_quarantine", "fct_trips"}
    assert "agg_borough_hourly" not in ran


def test_models_produce_the_expected_grain(loaded):
    staged = loaded.execute("SELECT count(*) FROM main.stg_trips").fetchone()[0]
    clean = loaded.execute("SELECT count(*) FROM main.fct_trips").fetchone()[0]
    quarantined = loaded.execute("SELECT count(*) FROM main.trips_quarantine").fetchone()[0]

    assert staged == 266
    assert clean + quarantined == staged
    assert quarantined == 4
    reasons = dict(
        loaded.execute("SELECT reason, count(*) FROM main.trips_quarantine GROUP BY 1").fetchall()
    )
    assert reasons == {"duration_over_six_hours": 3, "negative_total": 1}
