"""Small JSON HTTP client using only the Python standard library."""

from __future__ import annotations

import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


USER_AGENT = "LPC-Lifelines-Monitor/0.1 (La Plata County OEM situational awareness)"


class FeedError(RuntimeError):
    """A required public data feed could not be used safely."""


def get_json(url: str, timeout: int = 20) -> Any:
    request = Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/geo+json, application/json"},
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                raise FeedError(f"GET {url} returned HTTP {response.status}")
            return json.load(response)
    except HTTPError as exc:
        raise FeedError(f"GET {url} returned HTTP {exc.code}") from exc
    except (URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise FeedError(f"GET {url} failed: {exc}") from exc


def get_text(url: str, timeout: int = 30) -> str:
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/plain"})
    try:
        with urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                raise FeedError(f"GET {url} returned HTTP {response.status}")
            return response.read().decode("utf-8", errors="replace")
    except HTTPError as exc:
        raise FeedError(f"GET {url} returned HTTP {exc.code}") from exc
    except (URLError, TimeoutError) as exc:
        raise FeedError(f"GET {url} failed: {exc}") from exc
