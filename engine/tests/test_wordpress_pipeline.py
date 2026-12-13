import json
from decimal import Decimal
from pathlib import Path

import httpx
import respx

from app.config import Settings
from app.pipeline import run_ingest
from app.sources.http import PoliteClient
from app.sources.wordpress import WordPressSource

FIX = Path(__file__).parent / "fixtures"
LIST = json.loads((FIX / "wp_abpraca_list.json").read_text())
DETAIL = (FIX / "wp_abpraca_detail_wozek.html").read_text()
CONFIG = {
    "adapter": "wp_rest",
    "base_url": "https://abpraca.pl",
    "post_type": "oferta-pracy",
    "country": "NL",
    "employer_name": "Klient AB",
    "detail": True,
    "delay_s": 0,
    "labels": {"city": "Lokalizacja", "start_date": "Start pracy", "salary": "Stawka", "pairs": "Dla par"},
    "content_end": ["Oferta Pracy Tymczasowej", "Udostępnij:"],
}


def mock_site(robots: str = "User-agent: *\nDisallow:\n"):
    respx.get("https://abpraca.pl/robots.txt").mock(return_value=httpx.Response(200, text=robots))
    respx.get(url__startswith="https://abpraca.pl/wp-json/").mock(
        return_value=httpx.Response(200, json=LIST, headers={"X-WP-TotalPages": "1"})
    )
    respx.get(url__startswith="https://abpraca.pl/oferta-pracy/").mock(return_value=httpx.Response(200, text=DETAIL))


def source():
    return WordPressSource("ab_job_service_nl", CONFIG, client=PoliteClient(Settings.from_env(), delay_s=0))


@respx.mock
def test_fetch_and_normalize():
    mock_site()
    src = source()
    raws = src.fetch()
    assert len(raws) == 3
    job = src.normalize(raws[1])
    assert job.country == "NL" and job.city == "Barneveld"
    assert (job.salary_min, job.salary_currency, job.salary_period) == (Decimal("17.33"), "EUR", "hour")
    assert job.salary_type == "gross"  # z opisu: "17,33 € brutto/h"
    assert job.start_date.isoformat() == "2026-12-07"
    # z opisu: "zakwaterowanie certyfikowane SNF (€129/tydz., ...)"
    assert (job.accommodation, job.accommodation_cost, job.accommodation_cost_period) == (
        "paid",
        Decimal("129"),
        "week",
    )
    assert "Zakres obowiązków" in job.description and "Udostępnij" not in job.description
    assert job.job_url.startswith("https://abpraca.pl/oferta-pracy/")


@respx.mock
def test_robots_disallow_skips_detail_but_keeps_listing():
    mock_site(robots="User-agent: *\nDisallow: /oferta-pracy/\n")
    raws = source().fetch()
    assert len(raws) == 3
    assert all(r.payload["fields"] == {} for r in raws)


@respx.mock
def test_pipeline_idempotent_and_isolates_failures(pg_conn):
    mock_site()

    class Broken(WordPressSource):
        def fetch(self):
            raise RuntimeError("źródło padło")

    with pg_conn.cursor() as cur:
        cur.execute(
            "insert into public.sources (slug, name, type, config) values ('broken_x', 'Broken', 'api', %s)",
            (json.dumps({"adapter": "wp_rest", "base_url": "https://x", "post_type": "p", "country": "NL"}),),
        )
    pg_conn.commit()

    def build(kind, slug, config):
        return Broken(slug, config) if slug == "broken_x" else source()

    slugs = ["ab_job_service_nl", "broken_x"]
    r1 = run_ingest(pg_conn, slugs, build=build)
    assert r1.status == "partial"
    ok = next(s for s in r1.sources if s.slug == "ab_job_service_nl")
    assert (ok.fetched, ok.created) == (3, 3)

    r2 = run_ingest(pg_conn, ["ab_job_service_nl"], build=build)
    assert r2.sources[0].created == 0 and r2.sources[0].updated == 3 and r2.sources[0].new_raw == 0

    with pg_conn.cursor() as cur:
        cur.execute("select count(*), count(*) filter (where review_status = 'pending') from public.jobs")
        assert cur.fetchone() == (3, 3)
        cur.execute("select last_error from public.sources where slug = 'broken_x'")
        assert "źródło padło" in cur.fetchone()[0]
        cur.execute("select status, jobs_created from public.ingest_runs order by started_at limit 1")
        assert cur.fetchone() == ("partial", 3)


@respx.mock
def test_changed_content_takes_approved_offer_off_site(pg_conn):
    mock_site()
    run_ingest(pg_conn, ["ab_job_service_nl"], build=lambda k, s, c: source())
    with pg_conn.cursor() as cur:
        cur.execute("select id from public.jobs order by title")
        a, b, c = (r[0] for r in cur.fetchall())
        cur.execute(
            "update public.jobs set review_status = 'approved', content_tr = '{\"pl\": {}}'::jsonb,"
            " review_manual = (id = %s) where id = any(%s)",
            (b, [a, b, c]),
        )
        # a i b: treść w bazie różni się od źródła (zmiana po stronie źródła); c bez zmian
        cur.execute("update public.jobs set description = 'stara treść' where id = any(%s)", ([a, b],))
    pg_conn.commit()
    run_ingest(pg_conn, ["ab_job_service_nl"], build=lambda k, s, c: source())
    with pg_conn.cursor() as cur:
        cur.execute("select id, review_status, content_tr is null from public.jobs")
        got = {r[0]: (r[1], r[2]) for r in cur.fetchall()}
    assert got[a] == ("pending", True)  # zmieniona treść: zdjęta ze strony, opis do napisania od nowa
    assert got[b] == ("approved", True)  # status ustawiony ręcznie zostaje
    assert got[c] == ("approved", False)  # bez zmian


@respx.mock
def test_scoring_on_db(pg_conn):
    from app.scoring import score_jobs

    mock_site()
    run_ingest(pg_conn, ["ab_job_service_nl"], build=lambda k, s, c: source())
    with pg_conn.cursor() as cur:
        cur.execute(
            "insert into public.fx_rates (rate_date, from_currency, to_currency, rate) "
            "values ('2026-11-27', 'EUR', 'PLN', 4.4673)"
        )
    pg_conn.commit()
    assert score_jobs(pg_conn) == 3
    with pg_conn.cursor() as cur:
        cur.execute(
            "select count(*) from public.jobs where pay_score between 0 and 1 and quality_score between 0 and 1"
        )
        assert cur.fetchone()[0] == 3


@respx.mock
def test_offer_removed_at_source_expires(pg_conn):
    mock_site()
    run_ingest(pg_conn, ["ab_job_service_nl"], build=lambda k, sl, c: source())
    # agencja zdjęła jedną ofertę z listy
    respx.get(url__startswith="https://abpraca.pl/wp-json/").mock(
        return_value=httpx.Response(200, json=LIST[:2], headers={"X-WP-TotalPages": "1"})
    )
    r = run_ingest(pg_conn, ["ab_job_service_nl"], build=lambda k, sl, c: source())
    assert r.sources[0].expired == 1
    with pg_conn.cursor() as cur:
        cur.execute("select count(*) filter (where review_status = 'expired'), count(*) from public.jobs")
        assert cur.fetchone() == (1, 3)
        cur.execute("update public.jobs set application_deadline = current_date - 1 where review_status = 'pending'")
    pg_conn.commit()
    from app.pipeline import expire_past_deadline

    assert expire_past_deadline(pg_conn) == 2


@respx.mock
def test_no_open_transaction_while_waiting_for_claude(pg_conn):
    """Otwarta transakcja w czasie zapytania do Claude blokowała migracje bazy (statement timeout)."""
    from types import SimpleNamespace

    from psycopg.pq import TransactionStatus

    from app.translate import translate_titles

    mock_site()
    run_ingest(pg_conn, ["ab_job_service_nl"], build=lambda k, s, c: source())
    pg_conn.execute(
        "update public.jobs set review_status = 'pending', title = 'Warehouse worker for the night shift',"
        " title_tr = null, description = 'We are looking for a warehouse worker and you will pick orders.'"
    )
    pg_conn.commit()
    seen = []

    class Fake:
        messages = None

        def create(self, **kw):
            seen.append(pg_conn.info.transaction_status)
            ids = [p["id"] for p in json.loads(kw["messages"][0]["content"])]
            items = [{"id": i, "pl": "Pracownik magazynu"} for i in ids]
            block = SimpleNamespace(type="text", text=json.dumps({"items": items}))
            return SimpleNamespace(content=[block], stop_reason="end_turn", _request_id="r", usage=None)

    fake = Fake()
    fake.messages = fake
    translate_titles(pg_conn, client=fake)
    assert seen and all(s == TransactionStatus.IDLE for s in seen)
