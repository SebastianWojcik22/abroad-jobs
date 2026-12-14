"""Przebiegi ingest: nie zostają jako 'running' po przerwaniu; źródło zablokowane przez robots.txt się wyłącza."""

import pytest

from app.pipeline import close_stale_runs, run_ingest
from app.sources.http import RobotsDisallowed

SLUG = "ab_job_service_nl"


class _Src:
    def __init__(self, exc: BaseException):
        self.exc = exc

    def fetch(self):
        raise self.exc


def _enable(conn):
    with conn.cursor() as cur:
        cur.execute("update public.sources set is_enabled = true where slug = %s", (SLUG,))
    conn.commit()


def test_robots_disallowed_disables_source(pg_conn):
    _enable(pg_conn)
    r = run_ingest(pg_conn, [SLUG], build=lambda k, s, c: _Src(RobotsDisallowed("robots.txt zabrania: x")))
    assert r.status == "failed" and "RobotsDisallowed" in r.sources[0].error
    with pg_conn.cursor() as cur:
        cur.execute("select is_enabled, robots_ok, last_error from public.sources where slug = %s", (SLUG,))
        enabled, robots_ok, err = cur.fetchone()
    assert not enabled and robots_ok is False and "Wyłączone automatycznie" in err


def test_interrupted_run_is_marked_failed(pg_conn):
    _enable(pg_conn)
    with pytest.raises(KeyboardInterrupt):
        run_ingest(pg_conn, [SLUG], build=lambda k, s, c: _Src(KeyboardInterrupt()))
    with pg_conn.cursor() as cur:
        cur.execute("select status, completed_at is not null, errors ? '_przebieg' from public.ingest_runs")
        assert cur.fetchall() == [("failed", True, True)]


def test_stale_running_runs_are_closed(pg_conn):
    with pg_conn.cursor() as cur:
        cur.execute(
            "insert into public.ingest_runs (trigger, status, started_at) values "
            "('manual', 'running', now() - interval '7 hours'), ('manual', 'running', now() - interval '10 minutes')"
        )
    pg_conn.commit()
    assert close_stale_runs(pg_conn) == 1
    with pg_conn.cursor() as cur:
        cur.execute("select status from public.ingest_runs order by started_at")
        assert [r[0] for r in cur.fetchall()] == ["failed", "running"]
