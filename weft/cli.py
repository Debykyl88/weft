"""The command line: ingest, build, check, and the whole run with retries."""

from __future__ import annotations

import argparse
import pathlib
import sys

from . import checks as checks_mod
from . import ingest as ingest_mod
from . import models as models_mod
from .orchestrator import Task, TaskFailed, run_tasks
from .warehouse import META_SCHEMA, connect, row_count

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _connect(args: argparse.Namespace):
    return connect(args.warehouse)


def cmd_ingest(args: argparse.Namespace) -> int:
    con = _connect(args)
    for result in ingest_mod.load_all(con, force=args.force):
        state = "skipped (already loaded)" if result.skipped else "loaded"
        print(f"{result.source:<8} {state:<24} rows={result.loaded} rejected={result.rejected}")
    return 0


def cmd_build(args: argparse.Namespace) -> int:
    con = _connect(args)
    select = set(args.select) if args.select else None
    for name in models_mod.build(con, args.models, select):
        print(f"built {name} rows={row_count(con, 'main', name)}")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    con = _connect(args)
    results = checks_mod.run(con, args.checks)
    failed = 0
    for result in results:
        status = "ok" if result.ok else f"FAILED ({result.failures} rows)"
        print(f"{result.name:<28} {status}")
        if not result.ok:
            failed += 1
    return 1 if failed else 0


def cmd_run(args: argparse.Namespace) -> int:
    """The whole pipeline as one retrying run, with every attempt logged."""
    con = _connect(args)
    select = set(args.select) if args.select else None
    tasks = [
        Task("ingest", lambda: ingest_mod.load_all(con, force=args.force), retries=args.retries),
        Task("build", lambda: models_mod.build(con, args.models, select), retries=args.retries, depends=("ingest",)),
        Task("check", lambda: checks_mod.run(con, args.checks), retries=0, depends=("build",)),
    ]
    try:
        results = run_tasks(con, tasks)
    except TaskFailed as exc:
        print(f"run failed: {exc}", file=sys.stderr)
        return 1

    for result in results:
        print(f"{result.name:<8} {result.seconds:>6.2f}s  attempts={result.attempts}")
    failed = [c for c in results[-1].value if not c.ok]
    for check in failed:
        print(f"  check failed: {check.name} ({check.failures} rows) {check.description}", file=sys.stderr)
    return 1 if failed else 0


def cmd_status(args: argparse.Namespace) -> int:
    con = _connect(args)
    print("loads:")
    for row in con.execute(
        f"SELECT source, rows_loaded, rows_rejected, loaded_at FROM {META_SCHEMA}.loads ORDER BY source"
    ).fetchall():
        print(f"  {row[0]:<8} rows={row[1]} rejected={row[2]} at={row[3]}")
    print("recent runs:")
    for row in con.execute(
        f"SELECT task, status, attempts, ended_at FROM {META_SCHEMA}.runs ORDER BY ended_at DESC LIMIT 10"
    ).fetchall():
        print(f"  {row[0]:<8} {row[1]:<7} attempts={row[2]} at={row[3]}")
    return 0


def _common() -> argparse.ArgumentParser:
    """The options every subcommand takes, so they work before or after it."""
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--warehouse", default="weft.duckdb", help="path to the DuckDB file")
    common.add_argument("--models", default=str(ROOT / "models"), help="directory of model SQL")
    common.add_argument("--checks", default=str(ROOT / "checks"), help="directory of check SQL")
    return common


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="weft", description="a small ELT pipeline over trip data", parents=[_common()]
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("ingest", parents=[_common()], help="load the CSVs into the raw schema")
    p.add_argument("--force", action="store_true", help="reload even if the file is unchanged")
    p.set_defaults(func=cmd_ingest)

    p = sub.add_parser("build", parents=[_common()], help="run the SQL models in dependency order")
    p.add_argument("--select", nargs="*", help="rebuild these models and what depends on them")
    p.set_defaults(func=cmd_build)

    p = sub.add_parser("check", parents=[_common()], help="run the data checks")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("run", parents=[_common()], help="ingest, build and check as one retrying run")
    p.add_argument("--force", action="store_true")
    p.add_argument("--select", nargs="*")
    p.add_argument("--retries", type=int, default=2, help="retries per task on failure")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("status", parents=[_common()], help="what has been loaded and how recent runs went")
    p.set_defaults(func=cmd_status)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
