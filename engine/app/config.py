"""Konfiguracja z env. Sekrety tylko z env (GitHub Actions / .env lokalnie)."""

from __future__ import annotations

import os
from dataclasses import dataclass

USER_AGENT_DEFAULT = "abroad-jobs-bot/0.1 (+kontakt w README projektu)"


def load_dotenv(path: str = ".env") -> None:
    """Lokalnie (komputer właściciela): KEY=VALUE z pliku .env do środowiska; nie nadpisuje istniejących."""
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


@dataclass(frozen=True)
class Settings:
    database_url: str | None
    anthropic_api_key: str | None
    adzuna_app_id: str | None
    adzuna_app_key: str | None
    nav_api_token: str | None
    kraz_api_key: str | None
    user_agent: str
    http_timeout_s: float

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            database_url=os.getenv("DATABASE_URL"),
            anthropic_api_key=os.getenv("ANTHROPIC_API_KEY"),
            adzuna_app_id=os.getenv("ADZUNA_APP_ID"),
            adzuna_app_key=os.getenv("ADZUNA_APP_KEY"),
            nav_api_token=os.getenv("NAV_API_TOKEN"),
            kraz_api_key=os.getenv("KRAZ_API_KEY"),
            user_agent=os.getenv("SCRAPER_USER_AGENT", USER_AGENT_DEFAULT),
            http_timeout_s=float(os.getenv("HTTP_TIMEOUT_S", "20")),
        )
