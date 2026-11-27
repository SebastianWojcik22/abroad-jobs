"""Rejestr adapterów źródeł: typ adaptera -> klasa. Nowe źródło = nowa klasa + @register."""

from __future__ import annotations

from typing import Any

from app.sources.base import Source

_REGISTRY: dict[str, type[Source]] = {}


def register(cls: type[Source]) -> type[Source]:
    if cls.kind in _REGISTRY:
        raise ValueError(f"Adapter '{cls.kind}' już zarejestrowany")
    _REGISTRY[cls.kind] = cls
    return cls


def adapter_kinds() -> list[str]:
    return sorted(_REGISTRY)


def build(kind: str, slug: str, config: dict[str, Any] | None = None) -> Source:
    try:
        cls = _REGISTRY[kind]
    except KeyError as e:
        raise KeyError(f"Nieznany adapter '{kind}'. Dostępne: {adapter_kinds()}") from e
    return cls(slug=slug, config=config)
