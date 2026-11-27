"""Uprzejmy klient HTTP dla źródeł: uczciwy User-Agent, robots.txt, odstępy, retry."""

from __future__ import annotations

import time
import urllib.robotparser
from urllib.parse import urlsplit

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.config import Settings


class RobotsDisallowed(RuntimeError):
    pass


class PoliteClient:
    def __init__(self, settings: Settings, delay_s: float = 2.0, client: httpx.Client | None = None) -> None:
        self.ua = settings.user_agent
        self.delay_s = delay_s
        self.client = client or httpx.Client(
            timeout=settings.http_timeout_s, headers={"User-Agent": self.ua}, follow_redirects=True
        )
        self._robots: dict[str, urllib.robotparser.RobotFileParser] = {}
        self._last: float = 0.0

    def _robots_for(self, url: str) -> urllib.robotparser.RobotFileParser:
        parts = urlsplit(url)
        base = f"{parts.scheme}://{parts.netloc}"
        if base not in self._robots:
            rp = urllib.robotparser.RobotFileParser()
            try:
                r = self.client.get(f"{base}/robots.txt")
                rp.parse(r.text.splitlines() if r.status_code == 200 else [])
            except httpx.HTTPError:
                rp.parse([])
            self._robots[base] = rp
        return self._robots[base]

    def allowed(self, url: str) -> bool:
        return self._robots_for(url).can_fetch(self.ua, url)

    @retry(
        retry=retry_if_exception_type(httpx.TransportError),
        stop=stop_after_attempt(3),
        wait=wait_exponential(min=1, max=10),
        reraise=True,
    )
    def get(self, url: str, **kw) -> httpx.Response:
        if not self.allowed(url):
            raise RobotsDisallowed(f"robots.txt zabrania: {url}")
        wait = self.delay_s - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.monotonic()
        resp = self.client.get(url, **kw)
        resp.raise_for_status()
        return resp

    def close(self) -> None:
        self.client.close()
