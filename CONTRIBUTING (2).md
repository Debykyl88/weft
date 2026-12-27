# Contributing

Issues are small and labelled on purpose: pick one, say you are taking it, and
open a PR.

## Ground rules

- Every pipeline claim needs a test behind it. If you change ingest, model
  ordering, checks or the orchestrator, `python -m pytest tests -q` has to stay
  green, and a new behaviour needs a test that fails without your change.
- The pipeline has to run end to end, twice, on the sample data. That is what CI
  does: `weft run` into a fresh warehouse, then `weft run` again to prove the
  second pass is a no-op.
- Keep the record honest. `meta.loads` and `meta.runs` are what the pipeline says
  it did, so a retried task should leave a trace rather than only a log line.
- A red test is a real regression, not a flake, unless you can show the same
  failure on `main`.

## Build and test

Python 3.10 or newer. DuckDB is the only runtime dependency.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

python -m pytest tests -q      # the suite CI runs
weft run                       # the sample pipeline, end to end
weft run && weft status        # the second pass must change nothing
weft ui                        # the console on http://127.0.0.1:8765
make test                      # same as pytest
```

There is no linter configured. The gate is the test suite plus the two pipeline
runs, so a change that passes the tests but breaks a real run still fails CI.

## Layout

- `weft/ingest.py` loads the CSVs into `raw` and records each file's SHA-256 in
  `meta.loads`.
- `models/*.sql` are the models, one file each. Order comes from the
  `-- depends: a, b` header at the top of a file, not from file names.
- `checks/*.sql` are the checks. A check returns the offending rows and passes
  when it returns none; `-- name:` and `-- description:` at the top of the file
  are what the CLI and the UI print.
- `weft/orchestrator.py` runs the tasks and writes `meta.runs`, `weft/ui.py` is
  the standard-library web console, `weft/cli.py` the command line.
- `data/` is the sample data the tests and the demo run on.

## A good first issue

Something contained in one model, one check or one function, with the symptom
already written down: a check whose SQL compares the wrong thing, a row cap
applied after the rows are already in memory, a query that reads more than it
needs. The issue should name the file and the behaviour, and the fix should come
with the test that shows it.
