import json

import httpx
import respx

from app.config import Settings
from app.localize import src_hash
from app.review import decide, review_jobs
from app.sources.http import PoliteClient
from app.spotcheck import judge, spot_check, title_on_page

TITLE = "Pracownik magazynu Venlo"


def content(desc, ok=True):
    """Opis po polsku, który przeszedł (albo nie) kontrolę – dla obecnej wersji ogłoszenia."""
    loc = {
        "title": TITLE,
        "summary": "Praca w magazynie w Venlo przy kompletowaniu zamówień.",
        "sections": [{"k": "duties", "items": ["Kompletowanie zamówień"]}],
        "check": {"ok": ok, "checks": 2},
    }
    return {"src": src_hash({"title": TITLE, "description": desc}), "pl": loc}


def add_job(
    cur,
    h,
    status,
    *,
    employer="Firma",
    salary=None,
    desc="",
    manual=False,
    check=None,
    url="https://ex.test/o/1",
    tr=None,
):
    cur.execute(
        "insert into public.jobs (dedup_hash, primary_source_id, title, employer_name, country, job_url,"
        " review_status, review_manual, description, salary_min, salary_currency, salary_period, check_result,"
        " content_tr, monthly_pln)"
        " select %s, id, %s, %s, 'NL', %s, %s, %s, %s, %s, %s, %s, %s, %s, case when %s then 11500 end"
        " from public.sources where slug = 't_src' returning id",
        (
            h, TITLE, employer, url, status, manual, desc, salary,
            "EUR" if salary else None, "hour" if salary else None,
            json.dumps(check) if check else None, json.dumps(tr) if tr else None, salary is not None,
        ),
    )  # fmt: skip
    return cur.fetchone()[0]


def status(cur, jid):
    cur.execute("select review_status, check_result from public.jobs where id = %s", (jid,))
    return cur.fetchone()


def test_decide():
    assert decide("pending", False, []) == "approved"
    assert decide("pending", False, ["no_salary"]) == "pending"
    assert decide("approved", False, ["no_salary"]) == "pending"
    assert decide("approved", True, ["no_salary"]) == "approved"
    assert decide("pending", True, []) == "pending"
    # sam brak opisu w języku strony blokuje nowe oferty, ale nie cofa zatwierdzonych
    assert decide("pending", False, ["no_pl_content"]) == "pending"
    assert decide("approved", False, ["no_pl_content"]) == "pending"  # na stronie tylko po pełnej kontroli
    assert decide("approved", False, ["pl_content_failed"]) == "pending"


def test_review_on_db(pg_conn):
    with pg_conn.cursor() as cur:
        cur.execute("insert into public.sources (slug, name, type) values ('t_src', 'T', 'api')")
        ok = add_job(
            cur, "a", "pending", salary=15.5, desc="Stawka 15,50 € brutto/h.", tr=content("Stawka 15,50 € brutto/h.")
        )
        nosal = add_job(cur, "b", "approved", employer="Firma B")
        manual = add_job(cur, "c", "approved", employer="Firma C", manual=True)
        spot = add_job(
            cur,
            "d",
            "pending",
            employer="Firma D",
            salary=15.5,
            desc="Stawka 15,50 €/h",
            check={"fails": ["spot_salary_missing"]},
        )
    pg_conn.commit()

    dry = review_jobs(pg_conn, apply=False)
    assert (dry.approved, dry.demoted) == (1, 1)
    with pg_conn.cursor() as cur:
        assert status(cur, ok)[0] == "pending"  # próba nic nie zapisuje

    res = review_jobs(pg_conn)
    assert (res.checked, res.approved, res.demoted, res.manual_skipped) == (4, 1, 1, 1)
    with pg_conn.cursor() as cur:
        st, chk = status(cur, ok)
        assert st == "approved" and chk["ok"] is True
        st, chk = status(cur, nosal)
        assert st == "pending" and chk["fails"] == ["no_pl_content", "no_salary"]
        assert status(cur, manual)[0] == "approved"
        st, chk = status(cur, spot)
        assert st == "pending" and chk["fails"] == ["no_pl_content", "spot_salary_missing"]
        cur.execute("select kind, stats, items from public.review_runs")
        kind, stats, items = cur.fetchone()
        assert kind == "auto" and stats["approved"] == 1 and items[0]["result"] == ["no_pl_content", "no_salary"]


def test_title_on_page_and_judge():
    page = "Pracownik magazynu – Venlo. Wynagrodzenie: 15,50 € brutto za godzinę. Aplikuj."
    assert title_on_page("Pracownik magazynu Venlo (m/k)", page)
    assert not title_on_page("Kierowca CE", page)
    job = {"title": "Pracownik magazynu Venlo", "salary_min": 15.5, "salary_raw_text": None}
    assert judge(job, page) == "ok"
    assert judge(job, page.replace("15,50", "14,00")) == "salary_missing"
    assert judge({**job, "title": "Spawacz TIG"}, page) == "unverifiable"
    # strona-skorupa (treść ogłoszenia ładowana skryptem): nie oceniamy
    assert judge({**job, "desc_len": 3000}, page.replace("15,50", "14,00")) == "unverifiable"


@respx.mock
def test_spot_check_on_db(pg_conn):
    respx.get("https://ex.test/robots.txt").mock(return_value=httpx.Response(200, text="User-agent: *\nDisallow:\n"))
    respx.get("https://ex.test/o/1").mock(
        return_value=httpx.Response(200, text="<h1>Pracownik magazynu Venlo</h1><p>Stawka 15,50 € brutto/h</p>")
    )
    respx.get("https://ex.test/o/2").mock(
        return_value=httpx.Response(200, text="<h1>Pracownik magazynu Venlo</h1><p>Stawka 13,00 €/h</p>")
    )
    respx.get("https://ex.test/o/3").mock(return_value=httpx.Response(404))
    with pg_conn.cursor() as cur:
        cur.execute("insert into public.sources (slug, name, type) values ('t_src', 'T', 'api')")
        good = add_job(cur, "a", "approved", salary=15.5, url="https://ex.test/o/1")
        changed = add_job(cur, "b", "approved", salary=15.5, url="https://ex.test/o/2")
        gone = add_job(cur, "c", "approved", salary=15.5, url="https://ex.test/o/3")
    pg_conn.commit()

    client = PoliteClient(Settings.from_env(), delay_s=0)
    res = spot_check(pg_conn, client, n=30)
    assert res.counts == {"ok": 1, "salary_missing": 1, "gone": 1}
    with pg_conn.cursor() as cur:
        assert status(cur, good)[0] == "approved"
        st, chk = status(cur, changed)
        assert st == "pending" and chk["fails"] == ["spot_salary_missing"]
        assert status(cur, gone)[0] == "expired"
        cur.execute("select last_verified_at is not null from public.jobs where id = %s", (good,))
        assert cur.fetchone()[0]
        cur.execute("select stats from public.review_runs where kind = 'spot'")
        assert cur.fetchone()[0]["checked"] == 3

    # strona-skorupa (ogłoszenie ładowane skryptem): blokada zdjęta, rano decyduje kontrola
    respx.get("https://ex.test/o/2").mock(return_value=httpx.Response(200, text="<h1>Pracownik magazynu Venlo</h1>"))
    with pg_conn.cursor() as cur:
        cur.execute("update public.jobs set description = repeat('opis ', 200) where id = %s", (changed,))
        cur.execute("update public.jobs set review_status = 'expired' where id = %s", (good,))
    pg_conn.commit()
    res = spot_check(pg_conn, client, n=30)
    assert res.counts == {"unverifiable": 1}
    with pg_conn.cursor() as cur:
        st, chk = status(cur, changed)
        assert st == "pending" and chk["ok"] and chk["fails"] == []


def test_duplicate_keeps_the_copy_that_passes():
    """Kopia bez stawki (zatwierdzona dawniej) nie może zablokować dobrej kopii tej samej oferty."""
    from app.review import duplicate_ids

    jobs = [
        {"id": 1, "title": "Magazynier", "employer_name": "X", "country": "NL", "review_status": "approved"},
        {"id": 2, "title": "Kopia - Magazynier", "employer_name": "X", "country": "NL", "review_status": "pending"},
    ]
    assert duplicate_ids(jobs) == {"2"}
    assert duplicate_ids(jobs, ok_ids={"2"}) == {"1"}
