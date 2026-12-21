from app.judge import compare_rows, parse_items, payload_for


def test_parse_plain_json():
    t = '{"items": [{"id": "1", "experience": "none", "qualification": "none", "simple_job": true, "quote": ""}]}'
    assert parse_items(t)[0]["id"] == "1"


def test_parse_think_and_fence():
    t = (
        "<think>hmm</think>\n```json\n"
        '{"items": [{"id": "2", "experience": "required", "qualification": "none", "simple_job": false,'
        ' "quote": "Du har erfaring"}]}\n```'
    )
    assert parse_items(t)[0]["experience"] == "required"


def test_parse_normalizes_country_and_pay():
    t = '{"items": [{"id": "4", "experience": "none", "qualification": "none", "simple_job": true, "quote": "",'
    t += ' "work_country": "ch ", "pay_stated": true}, {"id": "5", "experience": "none", "qualification": "none",'
    t += ' "simple_job": true, "quote": "", "work_country": "Schweiz"}]}'
    a, b = parse_items(t)
    assert (a["work_country"], a["pay_stated"]) == ("CH", True)
    assert (b["work_country"], b["pay_stated"]) == ("", False)


def test_schema_requires_new_fields_and_keeps_exp_audit_schema():
    from app.exp_audit import SCHEMA as EXP
    from app.judge import SCHEMA

    assert "work_country" in SCHEMA["properties"]["items"]["items"]["required"]
    assert "work_country" not in EXP["properties"]["items"]["items"]["properties"]


def test_parse_rejects_bad_values_and_garbage():
    assert parse_items("nie wiem") == []
    t = '{"items": [{"id": "3", "experience": "maybe", "qualification": "none", "simple_job": true, "quote": ""}]}'
    assert parse_items(t) == []


def test_payload_cuts_description():
    p = payload_for([{"id": 1, "title": "T", "description": "x" * 10000}])
    assert len(p[0]["text"]) == 3500 and p[0]["id"] == "1"


def _row(jid, model, exp, quote_ok=True, quote="q"):
    return {"job_id": jid, "title": "Lagerarbetare", "model": model, "experience": exp, "qualification": "none",
            "quote": quote, "quote_ok": quote_ok}  # fmt: skip


def test_compare_counts_agreement_and_differences():
    rows = [
        _row("a", "haiku", "none"), _row("a", "local", "none"),
        _row("b", "haiku", "required"), _row("b", "local", "none"),
        _row("c", "haiku", "none"), _row("c", "local", "required"),
        _row("d", "haiku", "required", quote_ok=False), _row("d", "local", "none"),  # zmyślony cytat się nie liczy
        _row("e", "haiku", "none"),  # tylko jeden model – pominięta
    ]  # fmt: skip
    res = compare_rows(rows, "haiku", "local")
    assert res["stats"] == {"both": 4, "a_flags": 1, "b_flags": 1, "agree": 2, "only_a": 1, "only_b": 1}
    assert {d["id"] for d in res["differences"]} == {"b", "c"}


def test_load_dotenv_does_not_override(tmp_path, monkeypatch):
    from app.config import load_dotenv

    f = tmp_path / ".env"
    f.write_text('# komentarz\nJUDGE_MODEL="gemma"\nDATABASE_URL=z_pliku\n', encoding="utf-8")
    monkeypatch.delenv("JUDGE_MODEL", raising=False)
    monkeypatch.setenv("DATABASE_URL", "z_env")
    load_dotenv(str(f))
    import os

    assert os.environ["JUDGE_MODEL"] == "gemma" and os.environ["DATABASE_URL"] == "z_env"
    monkeypatch.delenv("JUDGE_MODEL")


class _FakeJudge:
    batch = 1
    model = "fake:1b"

    def __init__(self):
        self.calls = 0

    def judge(self, payload, usage):
        self.calls += 1
        jid = payload[0]["id"]
        return [{"id": jid, "experience": "required", "qualification": "none", "simple_job": False,
                 "quote": "Du har erfaring", "work_country": "NO", "pay_stated": True}]  # fmt: skip


def test_run_file_writes_verdicts_and_resumes(tmp_path):
    import json

    from app.judge import run_file

    inp, out = tmp_path / "in.jsonl", tmp_path / "out.jsonl"
    rows = [{"id": str(i), "title": "T", "description": "Krav: Du har erfaring fra lager.", "stratum": "s"}
            for i in range(3)]  # fmt: skip
    inp.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    j = _FakeJudge()
    res = run_file(j, str(inp), str(out), limit=2)
    assert res["stats"]["judged"] == 2
    res = run_file(j, str(inp), str(out))  # wznowienie: tylko brakująca oferta
    assert res["to_judge"] == 1 and j.calls == 3
    got = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert len(got) == 3 and all(g["quote_ok"] and g["work_country"] == "NO" for g in got)


def test_export_all_scope_and_order(tmp_path):
    import json as _json

    from app.judge import SCOPES, export_all

    seen = {}

    class Cur:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, q, p):
            seen["q"], seen["p"] = q, p

        def fetchall(self):
            return [{"id": "a", "title": "T", "description": "x" * 300, "stratum": "strona_none"}]

    class Conn:
        def cursor(self, row_factory=None):
            return Cur()

    out = tmp_path / "all.jsonl"
    assert export_all(Conn(), str(out), "none") == 1
    assert SCOPES["none"] in seen["q"] and "review_status in ('approved', 'pending')" in seen["q"]
    assert seen["q"].index("approved' then 0") < seen["q"].index("order by") + 200
    assert _json.loads(out.read_text(encoding="utf-8"))["stratum"] == "strona_none"
