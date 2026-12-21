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
