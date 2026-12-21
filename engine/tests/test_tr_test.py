import json

import httpx

from app.tr_test import OpenAICompatMessages, compare, run

JOB = {
    "id": "j1",
    "title": "Lagerarbetare",
    "country": "SE",
    "segment": "basic",
    "experience_level": "none",
    "category": "logistics",
    "description": "Vi söker lagerarbetare till vårt lager i Malmö. Du plockar och packar varor. Heltid, dagtid.",
    "salary_min": None,
    "salary_max": None,
    "salary_currency": None,
    "salary_period": None,
    "salary_raw_text": None,
    "content_tr": None,
}

DRAFT = {
    "id": "j1",
    "title": "Pracownik magazynu",
    "summary": "Praca w magazynie w Malmö: kompletowanie i pakowanie towarów, pełny etat w dzień.",
    "sections": [{"k": "duties", "items": ["Kompletowanie i pakowanie towarów"]}],
}


def _client(content: str) -> OpenAICompatMessages:
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert body["response_format"]["type"] == "json_schema"
        assert body["messages"][0]["role"] == "system"
        return httpx.Response(
            200,
            json={
                "id": "x",
                "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            },
        )

    c = OpenAICompatMessages("http://test/v1", "m")
    c.http = httpx.Client(base_url="http://test/v1", transport=httpx.MockTransport(handler))
    return c


def test_run_and_compare(tmp_path):
    src, out, md = tmp_path / "in.jsonl", tmp_path / "out.jsonl", tmp_path / "p.md"
    src.write_text(json.dumps(JOB) + "\n", encoding="utf-8")
    content = "<think>x</think>```json\n" + json.dumps({"items": [DRAFT]}, ensure_ascii=False) + "\n```"
    res = run(_client(content), str(src), str(out))
    assert res["no_answer"] == 0
    row = json.loads(out.read_text(encoding="utf-8"))
    assert row["draft"]["title"] == "Pracownik magazynu"
    # wznowienie: oferta już oceniona nie idzie drugi raz
    res2 = run(_client("zepsute"), str(src), str(out))
    assert res2["ok"] + res2["issues"] + res2["no_answer"] == 0
    assert compare(str(src), str(out), str(md)) == 1
    assert "Pracownik magazynu" in md.read_text(encoding="utf-8")


def test_unreadable_answer(tmp_path):
    src, out = tmp_path / "in.jsonl", tmp_path / "out.jsonl"
    src.write_text(json.dumps(JOB) + "\n", encoding="utf-8")
    res = run(_client("to nie jest json"), str(src), str(out))
    assert res["no_answer"] == 1


def test_export_uses_dict_rows(tmp_path):
    from app.tr_test import export

    seen = {}

    class Cur:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, q, p):
            pass

        def fetchall(self):
            return [dict(JOB, id=f"j{i}", country="SE" if i < 6 else "NO") for i in range(10)]

    class Conn:
        def cursor(self, row_factory=None):
            seen["rf"] = row_factory
            return Cur()

    n = export(Conn(), str(tmp_path / "o.jsonl"), n=20)
    assert seen["rf"] is not None
    assert n == 8  # najwyżej 4 z jednego kraju


def test_no_think_keeps_prompt_and_disables_reasoning():
    from app.judge import no_think

    body = {"messages": [{"role": "system", "content": "S"}, {"role": "user", "content": "U"}]}
    no_think(body)
    assert body["think"] is False and body["reasoning_effort"] == "none"
    assert body["messages"][0]["content"] == "S"
    assert body["messages"][1]["content"] == "U\n/no_think"
