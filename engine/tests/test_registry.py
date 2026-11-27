import pytest

from app.__main__ import main
from app.sources import registry
from app.sources.base import RawJob, Source


def test_raw_job_hash_fields_ignore_volatile_keys():
    a = RawJob(source_slug="x", payload={"id": 1, "text": "v1"}, hash_fields=["id"])
    b = RawJob(source_slug="x", payload={"id": 1, "text": "v2"}, hash_fields=["id"])
    assert a.content_hash == b.content_hash


def test_raw_job_hash_is_stable_and_order_independent():
    a = RawJob(source_slug="x", payload={"a": 1, "b": "ż"})
    b = RawJob(source_slug="x", payload={"b": "ż", "a": 1})
    assert a.content_hash == b.content_hash
    assert a.content_hash != RawJob(source_slug="x", payload={"a": 2}).content_hash


def test_register_and_build():
    @registry.register
    class Dummy(Source):
        kind = "dummy_test"

        def fetch(self):
            return [RawJob(source_slug=self.slug, payload={"id": 1})]

        def normalize(self, raw):
            return None

    src = registry.build("dummy_test", "dummy_1", {"k": 1})
    assert src.fetch()[0].source_slug == "dummy_1"
    with pytest.raises(ValueError):
        registry.register(Dummy)
    with pytest.raises(KeyError, match="Nieznany adapter"):
        registry.build("nope", "x")


def test_cli_sources_runs(capsys):
    assert main(["sources"]) == 0
