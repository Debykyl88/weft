"""Data checks: SQL that must find nothing.

Each file in checks/ states a claim the warehouse should satisfy and returns the
rows that break it. A check passes when it returns no rows, which means the SQL
is the failure case rather than the success case, so a new check is easy to
write and easy to read.
"""

from __future__ import annotations

import pathlib
import re
from dataclasses import dataclass

import duckdb

SAMPLE_ROWS = 5

HEADER_RE = re.compile(r"^--\s*(?P<key>name|description):\s*(?P<value>.+?)\s*$")


@dataclass(frozen=True)
class Check:
    name: str
    description: str
    sql: str


@dataclass(frozen=True)
class CheckResult:
    name: str
    description: str
    failures: int
    error: str | None = None
    sample_trip_ids: tuple[int, ...] = ()

    @property
    def ok(self) -> bool:
        return self.error is None and self.failures == 0


def discover(checks_dir: str | pathlib.Path) -> list[Check]:
    checks: list[Check] = []
    for path in sorted(pathlib.Path(checks_dir).glob("*.sql")):
        name = path.stem
        description = ""
        body: list[str] = []
        for line in path.read_text().splitlines():
            match = HEADER_RE.match(line)
            if match and not body:
                if match.group("key") == "name":
                    name = match.group("value")
                else:
                    description = match.group("value")
                continue
            body.append(line)
        sql = "\n".join(body).strip().rstrip(";")
        if not sql:
            raise ValueError(f"{path}: no SQL")
        checks.append(Check(name=name, description=description, sql=sql))
    return checks


def _count_sql(sql: str) -> str:
    """Wrap a check's SQL so the database counts its rows instead of us."""
    return f"SELECT count(*) FROM ({sql}) AS failures"


def run(con: duckdb.DuckDBPyConnection, checks_dir: str | pathlib.Path) -> list[CheckResult]:
    results: list[CheckResult] = []
    for check in discover(checks_dir):
        try:
            # Count in the database, then fetch only the rows we might print. A
            # broken warehouse can make a check return a row per offending trip,
            # so fetchall() here would put the whole failure set in memory.
            failures = con.execute(_count_sql(check.sql)).fetchone()[0]
            sample: tuple[int, ...] = ()
            if failures:
                cur = con.execute(check.sql)
                rows = cur.fetchmany(SAMPLE_ROWS)
                # Keep diagnostics bounded and avoid printing arbitrary check columns.
                if cur.description and cur.description[0][0] == "trip_id":
                    sample = tuple(row[0] for row in rows if isinstance(row[0], int))
        except Exception as exc:  # noqa: BLE001 - a check that cannot run has failed
            results.append(CheckResult(check.name, check.description, 0, error=str(exc)))
        else:
            results.append(
                CheckResult(check.name, check.description, int(failures), sample_trip_ids=sample)
            )
    return results
