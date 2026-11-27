"""Wspólny interfejs źródeł ofert. Każde źródło: fetch() -> list[RawJob]."""

from __future__ import annotations

import hashlib
import json
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from typing import Any, ClassVar

from pydantic import BaseModel, Field


class RawJob(BaseModel):
    """Surowa oferta tak, jak przyszła ze źródła (zapisywana do raw_jobs)."""

    source_slug: str
    external_id: str | None = None
    url: str | None = None
    payload: dict[str, Any]
    fetched_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @property
    def content_hash(self) -> str:
        canonical = json.dumps(self.payload, sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.sha256(canonical.encode()).hexdigest()


class SourceNotConfigured(RuntimeError):
    """Źródło wymaga klucza/rejestracji, której jeszcze nie ma. Komunikat mówi, co załatwić."""


class Source(ABC):
    """Bazowa klasa źródła. `slug` musi odpowiadać wierszowi w tabeli `sources`."""

    kind: ClassVar[str]  # np. 'jobtech', 'adzuna' – typ adaptera
    slug: str
    config: dict[str, Any]

    def __init__(self, slug: str, config: dict[str, Any] | None = None) -> None:
        self.slug = slug
        self.config = config or {}

    @abstractmethod
    def fetch(self) -> list[RawJob]:
        """Pobiera oferty. Rzuca SourceNotConfigured, jeśli brakuje kluczy."""
