"""The warehouse: one DuckDB file, two schemas, and the bookkeeping tables."""

from __future__ import annotations

import pathlib

import duckdb

RAW_SCHEMA = "raw"
META_SCHEMA = "meta"

DEFAULT_PATH = "weft.duckdb"


def connect(path: str | pathlib.Path = DEFAULT_PATH) -> duckdb.DuckDBPyConnection:
    """Open the warehouse, creating it and its bookkeeping tables if needed."""
    if str(path) != ":memory:":
        pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(path))
    con.execute(f"CREATE SCHEMA IF NOT EXISTS {RAW_SCHEMA}")
    con.execute(f"CREATE SCHEMA IF NOT EXISTS {META_SCHEMA}")
    con.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {META_SCHEMA}.loads (
            source        VARCHAR NOT NULL,
            table_name    VARCHAR NOT NULL,
            sha256        VARCHAR NOT NULL,
            rows_loaded   BIGINT  NOT NULL,
            rows_rejected BIGINT  NOT NULL,
            loaded_at     TIMESTAMP NOT NULL,
            PRIMARY KEY (source)
        )
        """
    )
    con.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {META_SCHEMA}.runs (
            run_id     VARCHAR NOT NULL,
            task       VARCHAR NOT NULL,
            status     VARCHAR NOT NULL,
            attempts   INTEGER NOT NULL,
            started_at TIMESTAMP NOT NULL,
            ended_at   TIMESTAMP NOT NULL,
            detail     VARCHAR
        )
        """
    )
    return con


def table_exists(con: duckdb.DuckDBPyConnection, schema: str, name: str) -> bool:
    rows = con.execute(
        """
        SELECT 1 FROM information_schema.tables
        WHERE table_schema = ? AND table_name = ?
        """,
        [schema, name],
    ).fetchall()
    return bool(rows)


def row_count(con: duckdb.DuckDBPyConnection, schema: str, name: str) -> int:
    if not table_exists(con, schema, name):
        return 0
    return con.execute(f"SELECT count(*) FROM {schema}.{name}").fetchone()[0]
