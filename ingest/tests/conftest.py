import os
import uuid
from pathlib import Path

import psycopg
import pytest

_LOCAL_TESSDATA = Path(__file__).resolve().parents[2] / ".tessdata"
if (_LOCAL_TESSDATA / "spa.traineddata").exists() and "TESSDATA_PREFIX" not in os.environ:
    os.environ["TESSDATA_PREFIX"] = str(_LOCAL_TESSDATA)

TEST_DSN = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://postgres:postgres@localhost:5433/observatorio"
)


def _with_search_path(dsn: str, schema: str) -> str:
    sep = "&" if "?" in dsn else "?"
    return f"{dsn}{sep}options=-csearch_path%3D{schema},public"


@pytest.fixture
def pg_dsn():
    """A fresh, empty Postgres schema per test, dropped afterwards."""
    schema = f"t_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(TEST_DSN, autocommit=True) as conn:
        conn.execute("create extension if not exists vector schema public")
        conn.execute(f"create schema {schema}")
    try:
        yield _with_search_path(TEST_DSN, schema)
    finally:
        with psycopg.connect(TEST_DSN, autocommit=True) as conn:
            conn.execute(f"drop schema {schema} cascade")


@pytest.fixture
def repo(pg_dsn):
    from observatorio.db.repo import Repo

    r = Repo(pg_dsn)
    r.apply_schema()
    return r
