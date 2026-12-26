import pathlib
import sys

import duckdb
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from weft import ingest as ingest_mod  # noqa: E402
from weft import models as models_mod  # noqa: E402
from weft.warehouse import connect  # noqa: E402


@pytest.fixture(autouse=True)
def in_repo_root(monkeypatch):
    """The sample sources are addressed relative to the repository root."""
    monkeypatch.chdir(ROOT)


@pytest.fixture
def con():
    connection = connect(":memory:")
    yield connection
    connection.close()


@pytest.fixture
def loaded(con):
    ingest_mod.load_all(con)
    models_mod.build(con, ROOT / "models")
    return con
