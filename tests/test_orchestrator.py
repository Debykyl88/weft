import pytest

from weft.orchestrator import Task, TaskFailed, run_tasks


def test_a_task_is_retried_then_succeeds(con):
    calls = {"n": 0}

    def flaky():
        calls["n"] += 1
        if calls["n"] < 3:
            raise RuntimeError("transient")
        return "ok"

    results = run_tasks(con, [Task("flaky", flaky, retries=3, backoff=0.0)])

    assert calls["n"] == 3
    assert results[0].attempts == 3
    assert results[0].value == "ok"
    logged = con.execute("SELECT task, status, attempts FROM meta.runs").fetchall()
    assert logged == [("flaky", "ok", 3)]


def test_a_task_that_never_works_fails_the_run(con):
    def broken():
        raise RuntimeError("permanent")

    with pytest.raises(TaskFailed, match="after 2 attempt"):
        run_tasks(con, [Task("broken", broken, retries=1, backoff=0.0)])
    logged = con.execute("SELECT task, status, attempts FROM meta.runs").fetchall()
    assert logged == [("broken", "failed", 2)]


def test_a_dependency_must_run_first(con):
    with pytest.raises(TaskFailed, match="dependencies not run"):
        run_tasks(con, [Task("second", lambda: None, depends=("first",))])


def test_tasks_run_in_the_order_given(con):
    order = []
    run_tasks(
        con,
        [
            Task("a", lambda: order.append("a")),
            Task("b", lambda: order.append("b"), depends=("a",)),
        ],
    )
    assert order == ["a", "b"]
