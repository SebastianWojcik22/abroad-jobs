import json
from types import SimpleNamespace

import httpx
import respx

from app.summary import clean_summary, needs_summary, src_hash, summarize_batch, summarize_jobs, summary_for

DESC = (
    "Szukamy osób do kompletowania zamówień w centrum dystrybucyjnym Jumbo w Raalte. Praca na dwie zmiany, "
    "zakwaterowanie w domu pracowniczym, dojazd busem firmowym. Wymagana podstawowa znajomość angielskiego."
)
GOOD = "Kompletowanie zamówień w centrum dystrybucyjnym Jumbo w Raalte. Praca na dwie zmiany, dojazd busem firmowym."


class FakeMessages:
    def __init__(self, reply, stop="end_turn"):
        self.reply, self.stop, self.calls = reply, stop, []

    def create(self, **kw):
        self.calls.append(kw)
        block = SimpleNamespace(type="text", text=json.dumps(self.reply, ensure_ascii=False))
        return SimpleNamespace(content=[block], stop_reason=self.stop, _request_id="req_test")


def fake_client(reply, stop="end_turn"):
    return SimpleNamespace(beta=SimpleNamespace(messages=FakeMessages(reply, stop)))


def test_clean_summary_rejects_amounts_contacts_and_junk():
    assert clean_summary(f"  „{GOOD}”  ") == GOOD
    assert clean_summary("Za krótko.") is None
    assert clean_summary("Kompletowanie zamówień w Raalte, stawka 15,90 € brutto za godzinę.") is None
    assert clean_summary("Kompletowanie zamówień w Raalte, płaca EUR 16 za godzinę pracy.") is None
    assert clean_summary("Praca w magazynie w Oslo, 200 kr za godzinę, od zaraz w pełnym wymiarze.") is None
    assert clean_summary("Praca w magazynie, zgłoszenia na adres praca@firma.nl do końca miesiąca.") is None
    assert clean_summary("Praca w magazynie, telefon +31 6 1234 5678, zgłoszenia od zaraz.") is None
    # liczby bez waluty są w porządku
    assert clean_summary("Praca w 5 krajach Beneluksu, 40 godzin tygodniowo, prawo jazdy kat. C.")
    assert clean_summary("x" * 300) is None


def test_summary_follows_current_ad():
    job = {"title": "Order picker", "description": DESC}
    job["summary_tr"] = {"pl": GOOD, "src": src_hash(job)}
    assert summary_for(job) == GOOD and not needs_summary(job)
    assert summary_for(job, "de") is None  # inny język strony – jeszcze brak
    job["description"] = DESC + " Start od poniedziałku."
    assert summary_for(job) is None and needs_summary(job)
    assert not needs_summary({"title": "Kierowca", "description": "Krótko."})  # nie ma czego streszczać


def test_summarize_batch_keeps_only_known_ids_and_clean_text():
    jobs = [
        {"id": "a", "title": "Order picker", "country": "NL", "description": DESC},
        {"id": "b", "title": "Chauffeur", "country": "NL", "description": DESC},
    ]
    client = fake_client({"items": [
        {"id": "a", "summary": GOOD}, {"id": "b", "summary": "Stawka 16 € brutto/h."}, {"id": "zzz", "summary": GOOD},
    ]})  # fmt: skip
    assert summarize_batch(client, jobs) == {"a": GOOD}
    call = client.beta.messages.calls[0]
    assert "po polsku" in call["system"]
    assert call["fallbacks"] == "default"
    assert call["output_config"]["format"]["schema"]["properties"]["items"]["items"]["required"] == ["id", "summary"]


def test_summarize_batch_refusal_returns_nothing():
    client = fake_client({"items": [{"id": "a", "summary": GOOD}]}, stop="refusal")
    assert summarize_batch(client, [{"id": "a", "title": "X", "country": "NL", "description": DESC}]) == {}


def test_summarize_jobs_on_db(pg_conn):
    with pg_conn.cursor() as cur:
        cur.execute("insert into public.sources (slug, name, type) values ('t_src', 'T', 'api')")
        cur.execute(
            "insert into public.jobs (dedup_hash, primary_source_id, title, employer_name, country, job_url,"
            " review_status, description, salary_min)"
            " select h, s.id, 'Order picker', 'Firma', 'NL', 'https://ex.test/' || h, st, %s, sal"
            " from public.sources s, (values ('a', 'approved', null::numeric), ('b', 'pending', 15.9),"
            " ('c', 'pending', null), ('d', 'rejected', 15.9)) v(h, st, sal) where s.slug = 't_src'",
            (DESC,),
        )
        cur.execute("select id::text, dedup_hash from public.jobs")
        ids = {h: i for i, h in cur.fetchall()}
    pg_conn.commit()

    dry = summarize_jobs(pg_conn, None)
    assert dry.waiting == 2 and dry.written == 0  # zatwierdzona + czekająca ze stawką

    client = fake_client({"items": [{"id": ids["a"], "summary": GOOD}, {"id": ids["b"], "summary": "Stawka 16 €."}]})
    res = summarize_jobs(pg_conn, client)
    assert (res.written, res.failed) == (1, 1)
    with pg_conn.cursor() as cur:
        cur.execute("select summary_tr from public.jobs where id = %s", (ids["a"],))
        tr = cur.fetchone()[0]
    assert tr["pl"] == GOOD and tr["src"] == src_hash({"title": "Order picker", "description": DESC})
    assert summarize_jobs(pg_conn, None).waiting == 1


@respx.mock
def test_changed_ad_drops_summary(pg_conn):
    from app.pipeline import run_ingest
    from tests.test_wordpress_pipeline import DETAIL, mock_site, source

    mock_site()
    run_ingest(pg_conn, ["ab_job_service_nl"], build=lambda k, s, c: source())
    with pg_conn.cursor() as cur:
        cur.execute("""update public.jobs set summary_tr = '{"pl": "Stare", "src": "x"}'""")
    pg_conn.commit()

    def summaries():
        with pg_conn.cursor() as cur:
            cur.execute("select count(summary_tr) from public.jobs")
            return cur.fetchone()[0]

    run_ingest(pg_conn, ["ab_job_service_nl"], build=lambda k, s, c: source())
    assert summaries() == 3  # ogłoszenie bez zmian – podsumowanie zostaje
    changed = DETAIL.replace("</h1>", "</h1><p>Nowe zdanie w ogłoszeniu.</p>", 1)
    respx.get(url__startswith="https://abpraca.pl/oferta-pracy/").mock(return_value=httpx.Response(200, text=changed))
    run_ingest(pg_conn, ["ab_job_service_nl"], build=lambda k, s, c: source())
    assert summaries() == 0
