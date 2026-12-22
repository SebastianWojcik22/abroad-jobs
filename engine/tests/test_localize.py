import json
from types import SimpleNamespace

from app.localize import (
    clean_draft,
    content_status,
    draft_issues,
    localize_jobs,
    recheck_jobs,
    salary_text,
    src_hash,
)
from app.review import review_jobs

DESC = (
    "Für unser Lager in Venlo suchen wir Kommissionierer (m/w/d). Wir sind ein familiengeführtes Unternehmen "
    "mit 40 Jahren Erfahrung. Ihre Aufgaben: Kommissionieren von Bestellungen mit Handscanner, Verpacken. "
    "Wir bieten: 15,50 € brutto pro Stunde, Unterkunft für 95 € pro Woche, Arbeit im 2-Schicht-System 06:00-14:30. "
    "Start am 05.01.2027. Anforderungen: Grundkenntnisse Englisch oder Deutsch. Bewerbung an anna@firma.de."
)
GOOD = {
    "title": "Kompletowanie zamówień – magazyn w Venlo",
    "summary": "Kompletowanie zamówień ze skanerem w magazynie w Venlo. Praca na dwie zmiany, zakwaterowanie płatne.",
    "sections": [
        {"k": "offer", "items": ["15,50 € brutto za godzinę", "Zakwaterowanie za 95 € tygodniowo"]},
        {"k": "duties", "items": ["Kompletowanie zamówień ze skanerem ręcznym", "Pakowanie"]},
        {"k": "requirements", "items": ["Podstawowa znajomość angielskiego lub niemieckiego"]},
        {"k": "details", "items": ["Praca na dwie zmiany, 6:00–14:30", "Start 5 stycznia 2027"]},
        {"k": "nonsense", "items": ["x"]},
    ],
}
JOB = {"title": "Kommissionierer (m/w/d)", "description": DESC, "salary_raw_text": None}


def test_clean_draft_keeps_template_order_and_known_sections():
    d = clean_draft(GOOD)
    assert [s["k"] for s in d["sections"]] == ["duties", "requirements", "offer", "details"]


def test_good_draft_passes_code_checks():
    assert draft_issues(JOB, clean_draft(GOOD)) == []


def test_code_checks_catch_invented_numbers_money_contacts_language():
    bad = clean_draft(GOOD)
    bad["sections"][2]["items"][0] = "16,50 € brutto za godzinę"  # model „poprawił” stawkę
    assert any(i.startswith("liczby: 16,50") for i in draft_issues(JOB, bad))
    bad = clean_draft(GOOD)
    bad["summary"] = "Kompletowanie zamówień w Venlo za 15,50 € brutto na godzinę."
    assert any(i.startswith("summary:") for i in draft_issues(JOB, bad))
    bad = clean_draft(GOOD)
    bad["sections"][3]["items"].append("CV na adres anna@firma.de")
    assert any(i.startswith("kontakty:") for i in draft_issues(JOB, bad))
    bad = clean_draft(GOOD)
    bad["sections"][0]["items"] = ["Kommissionieren von Bestellungen mit Handscanner und das Verpacken der Ware"]
    bad["summary"] = "Für unser Lager in Venlo suchen wir Kommissionierer und wir bieten die Unterkunft."
    assert any(i.startswith("język:") for i in draft_issues(JOB, bad))
    bad = clean_draft(GOOD)
    bad["sections"][0]["items"] = [f"Zadanie {chr(97 + i)}" for i in range(9)]
    assert any("najwyżej 8" in i for i in draft_issues(JOB, bad))


def test_content_follows_current_ad():
    job = dict(JOB, content_tr={"src": src_hash(JOB), "pl": {**clean_draft(GOOD), "check": {"ok": True, "checks": 2}}})
    assert content_status(job) == "ok" and content_status(job, "de") == "missing"
    job["content_tr"]["pl"]["check"]["ok"] = False
    assert content_status(job) == "failed"
    job["description"] = DESC + " Neu: Fahrrad."
    assert content_status(job) == "missing"


def test_salary_text_for_checker():
    job = {"salary_min": 15.5, "salary_max": None, "salary_currency": "EUR", "salary_period": "hour",
           "salary_type": "gross"}  # fmt: skip
    assert salary_text(job) == "15.5 EUR za godz., brutto"
    assert salary_text({}) == "brak stawki w naszym systemie"


class FakeClaude:
    """Szkic: 1. podejście z wymyśloną stawką dla oferty A, 2. poprawione. Kontroler: B zawsze z błędem."""

    def __init__(self, ids):
        self.ids, self.calls = ids, []
        self.bad = {ids["b"]}  # oferty, w których kontroler znajduje błąd
        self.messages = self

    def create(self, **kw):
        payload = json.loads(kw["messages"][0]["content"])
        self.calls.append((kw["system"][:40], payload))
        # opis bez rozumowania modelu (tańszy), kontrola z rozumowaniem
        assert ("thinking" in kw) == ("kontrolerem" not in kw["system"])
        if "kontrolerem" in kw["system"]:
            items = [
                {"id": p["id"], "ok": p["id"] not in self.bad, "issues": [] if p["id"] not in self.bad
                 else ["offer: w źródle brutto, w drafcie netto"]}
                for p in payload
            ]  # fmt: skip
        else:
            items = []
            for p in payload:
                d = json.loads(json.dumps(GOOD))
                if p["id"] == self.ids["a"] and not p.get("feedback"):
                    d["sections"][0]["items"][0] = "16,50 € brutto za godzinę"
                items.append({"id": p["id"], **d})
        block = SimpleNamespace(type="text", text=json.dumps({"items": items}, ensure_ascii=False))
        usage = SimpleNamespace(input_tokens=1000, output_tokens=200)
        return SimpleNamespace(content=[block], stop_reason="end_turn", _request_id="req_t", usage=usage)


def add(cur, h, status, salary=True):
    cur.execute(
        "insert into public.jobs (dedup_hash, primary_source_id, title, employer_name, country, job_url, review_status,"
        " description, salary_min, salary_currency, salary_period, salary_type, monthly_pln)"
        " select %s, id, 'Kommissionierer (m/w/d)', 'Firma ' || %s, 'NL', 'https://ex.test/' || %s, %s, %s, %s, %s,"
        " %s, 'gross', %s from public.sources where slug = 't_src' returning id::text",
        (
            h,
            h,
            h,
            status,
            DESC,
            15.5 if salary else None,
            "EUR" if salary else None,
            "hour" if salary else None,
            11500 if salary else None,
        ),
    )
    return cur.fetchone()[0]  # fmt: skip


def get(cur, jid):
    cur.execute("select review_status, content_tr, title_tr, check_result from public.jobs where id = %s", (jid,))
    return cur.fetchone()


def test_localize_and_review_on_db(pg_conn):
    with pg_conn.cursor() as cur:
        cur.execute("insert into public.sources (slug, name, type) values ('t_src', 'T', 'api')")
        ids = {
            "a": add(cur, "a", "pending"),  # nowa oferta ze stawką
            "b": add(cur, "b", "approved"),  # zatwierdzona, kontroler znajdzie błąd
            "c": add(cur, "c", "pending", salary=False),  # bez stawki – szkoda pieniędzy na opis
            "d": add(cur, "d", "approved"),  # zatwierdzona, opis jeszcze nie powstał (limit)
        }
        cur.execute(
            "update public.jobs set title_tr = jsonb_build_object('pl', 'Kompletowanie zamówień', 'src', title)"
            " where id = %s",
            (ids["d"],),
        )
    pg_conn.commit()

    dry = localize_jobs(pg_conn, None)
    assert dry.waiting == 3 and dry.items[0]["id"] == ids["a"]  # najpierw nowe oferty

    client = FakeClaude(ids)
    res = localize_jobs(pg_conn, client, limit=2)
    assert (res.passed, res.failed, res.skipped, res.rounds) == (1, 1, 0, 2)
    assert res.usage["input_tokens"] > 0
    # oferta A wróciła do szkicu z uwagą o liczbie spoza ogłoszenia
    retry = [p for s, pl in client.calls if "kontrolerem" not in s for p in pl if p.get("feedback")]
    assert any(p["id"] == ids["a"] and p["feedback"][0].startswith("liczby: 16,50") for p in retry)
    with pg_conn.cursor() as cur:
        _, tr, title_tr, _ = get(cur, ids["a"])
        assert tr["pl"]["check"] == {**tr["pl"]["check"], "ok": True, "rounds": 2, "issues": [], "checks": 2}
        assert title_tr["pl"] == "Kompletowanie zamówień – magazyn w Venlo"  # obcy tytuł -> sprawdzony polski
        _, tr, _, _ = get(cur, ids["b"])
        assert tr["pl"]["check"]["ok"] is False and tr["pl"]["check"]["issues"]

    review_jobs(pg_conn)
    with pg_conn.cursor() as cur:
        assert get(cur, ids["a"])[0] == "approved"  # opis przeszedł -> publikacja
        st, _, _, chk = get(cur, ids["b"])
        assert st == "pending" and "pl_content_failed" in chk["fails"]  # opis z błędem -> cofnięta
        st, _, _, chk = get(cur, ids["d"])
        assert st == "pending" and chk["fails"] == ["no_pl_content"]  # bez opisu nie ma jej na stronie

    # ponowna próba opisu, który nie przeszedł (z uwagami z poprzedniej), najwyżej MAX_ATTEMPTS razy
    res = localize_jobs(pg_conn, client, limit=2)  # D (brak opisu) przed B (ponowna próba)
    assert (res.passed, res.failed) == (1, 1)
    with pg_conn.cursor() as cur:
        _, tr, _, _ = get(cur, ids["b"])
        assert tr["pl"]["check"]["attempts"] == 2
    sent = [p for s, pl in client.calls if "kontrolerem" not in s for p in pl if p["id"] == ids["b"]]
    assert sent[-2]["feedback"] == ["offer: w źródle brutto, w drafcie netto"]  # 1. podejście ponownej próby

    # ponowna kontrola opisu, który już jest na stronie: kontroler znajduje błąd -> oferta schodzi ze strony
    client.bad.add(ids["a"])
    rc = recheck_jobs(pg_conn, client, limit=10)
    assert (rc.checked, rc.failed, rc.still_ok) == (1, 1, 0)  # tylko oferty ze strony (D czeka na kontrolę ofert)
    with pg_conn.cursor() as cur:
        _, tr, _, _ = get(cur, ids["a"])
        assert tr["pl"]["check"]["ok"] is False and tr["pl"]["check"]["failed_on"] == "recheck"
    review_jobs(pg_conn)
    with pg_conn.cursor() as cur:
        st, _, _, chk = get(cur, ids["a"])
        assert st == "pending" and "pl_content_failed" in chk["fails"]


# D19: praca specjalistyczna (segment pro) dostaje tylko tytuł i wymagania; prosta praca – pełny opis jak dotąd
def test_specialist_job_gets_requirements_only():
    d = clean_draft(GOOD, "requirements")  # model był gadatliwy – nadmiar obcinamy w kodzie
    assert d["summary"] == "" and d["scope"] == "requirements"
    assert [s["k"] for s in d["sections"]] == ["requirements"]
    assert draft_issues(JOB, d) == []
    assert draft_issues(JOB, {**d, "sections": []}) == []  # ogłoszenie bez wymagań: sam tytuł
    bad = {**d, "summary": "Kompletowanie zamówień w magazynie w Venlo, praca na dwie zmiany."}
    assert any(i.startswith("summary:") for i in draft_issues(JOB, bad))
    bad = {**d, "sections": clean_draft(GOOD)["sections"]}
    assert any(i.startswith("sections:") for i in draft_issues(JOB, bad))
    full = clean_draft(GOOD)
    assert "scope" not in full and draft_issues(JOB, {**full, "sections": []})  # prosta praca: pełny opis


def test_content_status_follows_segment():
    def job(segment, loc):
        return dict(JOB, segment=segment, content_tr={"src": src_hash(JOB), "pl": loc})

    ok = {"ok": True, "checks": 2}
    full, short = clean_draft(GOOD), clean_draft(GOOD, "requirements")
    assert content_status(job("pro", {**short, "check": ok})) == "ok"
    assert content_status(job("pro", {**full, "check": ok})) == "ok"  # pełny opis, który przeszedł, zostaje
    assert content_status(job("basic", {**short, "check": ok})) == "missing"  # prosta praca potrzebuje opisu
    # pełny opis pracy specjalistycznej, który nie przeszedł -> od nowa, już tylko z wymaganiami
    assert content_status(job("pro", {**full, "check": {"ok": False, "attempts": 2}})) == "missing"
    assert content_status(job("pro", {**short, "check": {"ok": False}})) == "failed"
    assert content_status(job("basic", {**full, "check": {"ok": False}})) == "failed"


class DownClaude:
    """API nie odpowiada (np. brak środków)."""

    def __init__(self):
        self.messages, self.calls = self, 0

    def create(self, **kw):
        import anthropic
        import httpx

        self.calls += 1
        raise anthropic.APIConnectionError(request=httpx.Request("POST", "https://api.anthropic.com/v1/messages"))


def test_localize_specialist_on_db(pg_conn, monkeypatch):
    import app.localize as loc_mod

    monkeypatch.setattr(loc_mod, "CHUNK", 1)  # partie po 1 ofercie: zapis po każdej
    with pg_conn.cursor() as cur:
        cur.execute("insert into public.sources (slug, name, type) values ('t_src', 'T', 'api')")
        ids = {"a": add(cur, "a", "pending"), "b": add(cur, "b", "pending")}
        cur.execute(
            "update public.jobs set segment = 'pro', category = 'trades', published_at = now() where id = %s",
            (ids["a"],),
        )  # fach (D21): specjalista w fachu dostaje wymagania; inny specjalista – bez AI
        # B: prosta praca; A (nowsza, ale specjalistyczna) idzie po niej
        cur.execute("update public.jobs set published_at = now() - interval '1 day' where id = %s", (ids["b"],))
    pg_conn.commit()

    dry = localize_jobs(pg_conn, None)
    assert [x["id"] for x in dry.items] == [ids["b"], ids["a"]]  # proste prace najpierw

    down = DownClaude()  # API nie odpowiada: pierwsza partia bez zapisu, kolejne nawet nie pytają API
    res = localize_jobs(pg_conn, down)
    assert (res.passed, res.failed, res.skipped) == (0, 0, 2)
    with pg_conn.cursor() as cur:
        assert get(cur, ids["a"])[1] is None and get(cur, ids["b"])[1] is None
    assert down.calls == 1  # po pierwszej nieudanej partii przebieg się zatrzymuje

    client = FakeClaude({"a": "-", "b": "-"})  # kontroler bez uwag, szkic od razu dobry
    res = localize_jobs(pg_conn, client)
    assert (res.passed, res.failed) == (2, 0)
    drafts = [p for s, pl in client.calls if "kontrolerem" not in s for p in pl]
    assert {p["id"]: p.get("scope") for p in drafts} == {ids["a"]: "requirements", ids["b"]: None}
    checks = [p for s, pl in client.calls if "kontrolerem" in s for p in pl]
    assert all("scope" not in p["draft"] for p in checks)
    assert {p["id"] for p in checks if p.get("scope") == "requirements"} == {ids["a"]}
    with pg_conn.cursor() as cur:
        _, tr, _, _ = get(cur, ids["a"])
        assert tr["pl"]["scope"] == "requirements" and tr["pl"]["summary"] == ""
        assert [s["k"] for s in tr["pl"]["sections"]] == ["requirements"]
        _, tr, _, _ = get(cur, ids["b"])
        assert "scope" not in tr["pl"] and len(tr["pl"]["sections"]) == 4

    review_jobs(pg_conn)
    with pg_conn.cursor() as cur:
        assert get(cur, ids["a"])[0] == "approved" and get(cur, ids["b"])[0] == "approved"

    n = len(client.calls)
    rc = recheck_jobs(pg_conn, client, limit=10)  # ponowna kontrola też wie, że to same wymagania
    assert (rc.checked, rc.failed) == (2, 0)
    rechecks = [p for s, pl in client.calls[n:] for p in pl]
    assert {p["id"] for p in rechecks if p.get("scope") == "requirements"} == {ids["a"]}


def test_ai_scope_spends_only_on_simple_jobs():
    """20.12.2026: pełny opis tylko proste prace bez doświadczenia; specjalista bez sygnału prostej pracy – bez AI."""
    from app.localize import FULL, NO_AI, REQ_ONLY, ai_scope, scope_for

    basic = {"segment": "basic", "experience_level": "none", "title": "Lagerarbeiter"}
    assert ai_scope(basic) == FULL and scope_for(basic) is None
    assert ai_scope({**basic, "experience_level": "some"}) == REQ_ONLY
    pro = {"segment": "pro", "category": "health", "title": "Sykepleier", "description": "Autorisasjon kreves."}
    assert ai_scope(pro) == NO_AI and scope_for(pro) == REQ_ONLY
    # fach i sygnały prostej pracy: zostają z wymaganiami (siatka bezpieczeństwa)
    assert ai_scope({**pro, "category": "trades", "title": "Verkäuferin"}) == REQ_ONLY
    assert ai_scope({**pro, "title": "Kokk - sesong 2027"}) == REQ_ONLY
    assert ai_scope({**pro, "description": "Keine Erfahrung nötig, wir lernen dich an."}) == REQ_ONLY
    assert ai_scope({**pro, "title": "Junior-Chauffeur / Quereinsteiger"}) == REQ_ONLY


def test_ai_scope_switch_restores_d19(monkeypatch):
    import app.localize as loc

    monkeypatch.setattr(loc, "AI_SCOPE", False)
    assert loc.ai_scope({"segment": "pro", "category": "health", "title": "Overlege"}) == loc.REQ_ONLY
    assert loc.ai_scope({"segment": "basic", "experience_level": "some", "title": "Maurer"}) == loc.FULL


def test_translate_priority_simple_jobs_first():
    """22.12.2026: 7343 tytułów czekało przy limicie 400/dzień; limit najpierw na proste prace (D21)."""
    from app.translate import _priority

    simple = {"segment": "basic", "experience_level": "none", "title": "Cleaner", "description": ""}
    trade = {
        "segment": "pro",
        "experience_level": "specialist",
        "category": "trades",
        "title": "Koch",
        "description": "",
    }
    expert = {"segment": "pro", "experience_level": "specialist", "category": "it", "title": "Dev", "description": ""}
    assert _priority(simple) < _priority(trade) < _priority(expert)
