"""GroupMe bot delivery with explicit response validation."""

from __future__ import annotations

import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class DeliveryError(RuntimeError):
    """GroupMe did not accept a message."""


def send_message(bot_id: str, text: str, timeout: int = 20) -> None:
    if not bot_id:
        raise DeliveryError("GROUPME_BOT_ID is missing")
    request = Request(
        "https://api.groupme.com/v3/bots/post",
        data=json.dumps({"bot_id": bot_id, "text": text}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            if response.status != 202:
                raise DeliveryError(f"GroupMe returned HTTP {response.status}; expected 202")
    except HTTPError as exc:
        raise DeliveryError(f"GroupMe returned HTTP {exc.code}") from exc
    except (URLError, TimeoutError) as exc:
        raise DeliveryError(f"GroupMe delivery failed: {exc}") from exc
