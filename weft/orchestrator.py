"""Orchestration: a task graph with retries, and a log of every attempt.

Small on purpose. The interesting parts of a pipeline are the retry policy and
the run log, so those are here in full rather than hidden inside a scheduler.
"""

from __future__ import annotations

import datetime as dt
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable

import duckdb

from .warehouse import META_SCHEMA


class TaskFailed(Exception):
    """A task used up its attempts."""


@dataclass
class Task:
    name: str
    fn: Callable[[], Any]
    retries: int = 0
    backoff: float = 0.05
    depends: tuple[str, ...] = field(default=())


@dataclass(frozen=True)
class TaskResult:
    name: str
    attempts: int
    value: Any
    seconds: float


def _log(
    con: duckdb.DuckDBPyConnection,
    run_id: str,
    task: str,
    status: str,
    attempts: int,
    started: dt.datetime,
    detail: str | None = None,
) -> None:
    con.execute(
        f"INSERT INTO {META_SCHEMA}.runs VALUES (?, ?, ?, ?, ?, ?, ?)",
        [run_id, task, status, attempts, started, dt.datetime.now(), detail],
    )


def run_tasks(con: duckdb.DuckDBPyConnection, tasks: list[Task], run_id: str | None = None) -> list[TaskResult]:
    """Run tasks in the order given, retrying each one before giving up on it.

    Order is explicit rather than derived: a pipeline of five tasks is easier to
    read as a list than as a graph, and the retry behaviour is what callers
    actually need to reason about.
    """
    run_id = run_id or uuid.uuid4().hex[:12]
    done: set[str] = set()
    results: list[TaskResult] = []

    for task in tasks:
        missing = set(task.depends) - done
        if missing:
            raise TaskFailed(f"{task.name}: dependencies not run: {', '.join(sorted(missing))}")

        started = dt.datetime.now()
        started_clock = time.monotonic()
        attempts = 0
        while True:
            attempts += 1
            try:
                value = task.fn()
                _log(con, run_id, task.name, "ok", attempts, started)
                results.append(
                    TaskResult(task.name, attempts, value, round(time.monotonic() - started_clock, 3))
                )
                done.add(task.name)
                break
            except Exception as exc:  # noqa: BLE001 - retried, then logged and raised
                if attempts > task.retries:
                    _log(con, run_id, task.name, "failed", attempts, started, str(exc)[:400])
                    raise TaskFailed(f"{task.name} failed after {attempts} attempt(s): {exc}") from exc
                time.sleep(task.backoff * (2 ** (attempts - 1)))
    return results
