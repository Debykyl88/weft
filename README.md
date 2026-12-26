# weft

A small ELT pipeline over trip data, runnable with one command and no cloud
account. It loads CSV files into a DuckDB warehouse with typed, idempotent
loads, builds SQL models in dependency order, quarantines rows that break a
quality rule, and runs data checks that fail the pipeline.

```
$ python -m weft.cli run
ingest     0.19s  attempts=1
build      0.01s  attempts=1
check      0.01s  attempts=1
```

## What it does

| Command | What happens |
| --- | --- |
| `ingest` | reads each CSV as text, casts with `TRY_CAST`, writes a clean table and a rejected table with the reason each row was dropped, and records the file's SHA-256 so a rerun is a no-op |
| `build` | runs every SQL model in `models/` in dependency order, replacing its table |
| `check` | runs every SQL check in `checks/`; a check passes when it returns no rows |
| `run` | the three above as one run, with retries and every attempt logged |
| `status` | what has been loaded, and how the last runs went |

## Evidence

On the 266-row sample that ships in `data/`:

- 266 rows staged, 262 clean, 4 quarantined: 3 trips lasting over six hours and
  1 with a negative total.
- The zone dimension has 265 rows; the fact table resolves both ends of every
  trip to a known zone.
- The borough/hour mart has 10 rows; Manhattan accounts for 221 trips and
  $4,173.78 of the $5,619.85 in the sample.
- A second `run` changes nothing: the ingest is skipped and the fact table still
  holds 262 rows.

```
$ python -m pytest tests -q
................                                                         [100%]
16 passed in 2.48s
```

The tests cover the parts that are easy to get wrong: a second load of the same
bytes is skipped while `--force` reloads, a bad timestamp lands in the rejected
table with the column named, a dependency cycle is refused, `--select` rebuilds
only what the selection needs, a deliberately broken fact table fails the
checks, and a flaky task is retried until it works with every attempt logged.

## How the pieces fit

**Loading is idempotent by content, not by filename.** `meta.loads` holds the
SHA-256 of each source; the same bytes are never loaded twice, and a changed
file replaces the table in one statement rather than appending to it.

**Quality rules quarantine instead of dropping.** `trips_quarantine` holds every
trip that breaks a rule, with the rule's name, and `fct_trips` is the rest. A
check asserts that staged = clean + quarantined, so a row can never disappear
quietly: it either lands in the fact table or it is quarantined with a reason.

**Checks are SQL that must find nothing.** Each file in `checks/` returns the
rows that break its claim. That makes a new check a two-line file, and it makes
the failure message the offending rows rather than a boolean.

**Retries are explicit.** Each task has a retry budget and an exponential
backoff, and `meta.runs` records every attempt with its status and error, so a
flaky night is visible afterwards rather than only in a log.

## Layout

```
weft/            the package: warehouse, ingest, models, checks, orchestrator, cli
models/          SQL models, ordered by their `-- depends:` headers
checks/          SQL checks, each with a name and a description
data/            the sample trip file and the zone lookup
tests/           pytest tests for loading, model order, checks and retries
```

## What it does not do

- **No cloud warehouse.** It runs on a local DuckDB file. BigQuery, Snowflake
  and Spark are not wired in, and nothing here pretends to be a cluster.
- **No dbt.** The model runner is about sixty lines and the models are plain
  SQL; dbt's materialisations, macros and docs site are not here.
- **No scheduler.** `run` executes once. There is no Airflow, Dagster or Kestra
  deployment, no cron, and no backfill by partition.
- **Full refresh, not incremental.** Every model rebuilds. At this data size
  that is the right trade, and it stops a half-merged table from looking fine.
- **No streaming.** Batch files only.

## Run it

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install duckdb pytest
python -m weft.cli run --warehouse /tmp/weft.duckdb
python -m weft.cli status --warehouse /tmp/weft.duckdb
python -m pytest tests -q
```

## Licence

MIT. See [LICENSE](LICENSE).
