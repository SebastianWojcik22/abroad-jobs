"""Wspólny interfejs źródeł ofert. Każde źródło: fetch() -> list[RawJob]."""

from __future__ import annotations

import hashlib
import json
from abc import ABC, abstractmethod
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any, ClassVar

from pydantic import BaseModel, Field


class RawJob(BaseModel):
    """Surowa oferta tak, jak przyszła ze źródła (zapisywana do raw_jobs)."""

    source_slug: str
    external_id: str | None = None
    url: str | None = None
    payload: dict[str, Any]
    fetched_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    # Jeśli ustawione: hash tylko z tych kluczy payloadu (np. bez zmiennego HTML strony).
    hash_fields: list[str] | None = None

    @property
    def content_hash(self) -> str:
        data = {k: self.payload.get(k) for k in self.hash_fields} if self.hash_fields else self.payload
        canonical = json.dumps(data, sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.sha256(canonical.encode()).hexdigest()


class NormalizedJob(BaseModel):
    """Oferta w języku oryginału, zgodna z tabelą `jobs`. Nieznane = None (nie zgadujemy)."""

    dedup_hash: str
    title: str
    description: str | None = None
    employer_name: str
    country: str
    region: str | None = None
    city: str | None = None
    industry: str | None = None
    contract_type: str | None = None
    seasonality: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    application_deadline: date | None = None
    published_at: datetime | None = None
    salary_min: Decimal | None = None
    salary_max: Decimal | None = None
    salary_currency: str | None = None
    salary_period: str | None = None
    salary_type: str | None = None
    salary_raw_text: str | None = None
    accommodation: str = "unknown"
    accommodation_cost: Decimal | None = None
    accommodation_currency: str | None = None
    accommodation_cost_period: str | None = None
    meals_included: bool | None = None
    languages_required: list[dict[str, str]] | None = None
    experience_years_min: int | None = None
    drivers_license: list[str] | None = None
    job_url: str
    apply_url: str | None = None
    experience_level: str | None = None  # none / some / specialist (app.classify)
    category: str | None = None
    requirements: list[str] | None = None  # twarde wymagania (app.requirements), np. ["studia", "prawo jazdy C/CE/D"]


def make_dedup_hash(source_slug: str, external_id: str) -> str:
    return hashlib.sha256(f"{source_slug}::{external_id}".encode()).hexdigest()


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

    @abstractmethod
    def normalize(self, raw: RawJob) -> NormalizedJob | None:
        """Surowa oferta -> znormalizowana (kolumny tabeli jobs). None = pomiń (np. brak tytułu)."""
