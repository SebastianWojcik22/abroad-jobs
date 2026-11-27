import os
import subprocess
from pathlib import Path

import psycopg
import pytest
from psycopg.conninfo import make_conninfo

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def pg_conn():
    """Świeża baza z migracjami. Wymaga TEST_DATABASE_URL (CI: serwis postgres); inaczej test pomijany."""
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("brak TEST_DATABASE_URL")
    admin = psycopg.connect(url, autocommit=True)
    admin.execute("drop database if exists engine_test")
    admin.execute("create database engine_test")
    test_url = make_conninfo(url, dbname="engine_test")
    files = [ROOT / "supabase/tests/00_auth_stub.sql", *sorted((ROOT / "supabase/migrations").glob("*.sql"))]
    for f in files:
        subprocess.run(["psql", test_url, "-v", "ON_ERROR_STOP=1", "-q", "-f", str(f)], check=True)
    with psycopg.connect(test_url) as conn:
        yield conn
    admin.close()
