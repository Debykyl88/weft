.PHONY: run test clean

run:
	python3 -m weft.cli run --warehouse /tmp/weft.duckdb

test:
	python3 -m pytest tests -q

clean:
	rm -f weft.duckdb /tmp/weft.duckdb
	rm -rf .pytest_cache **/__pycache__
