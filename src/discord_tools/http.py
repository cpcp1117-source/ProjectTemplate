"""Shared Discord REST transport."""

import json
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from .textutil import redact

_BASE_URL = "https://discord.com/api/v10"


class DiscordHTTPError(Exception):
    """Discord rejected the request."""


def request_json(
    path: str,
    token: str,
    *,
    method: str = "GET",
    body: bytes | None = None,
    content_type: str = "application/json",
) -> dict | list:
    request = Request(
        _BASE_URL + path,
        data=body,
        method=method,
        headers={
            "Authorization": f"Bot {token}",
            "User-Agent": "DiscordBot (local-sync, 1.0)",
            "Content-Type": content_type,
        },
    )
    for attempt in range(6):
        try:
            with urlopen(request, timeout=30) as response:
                return json.load(response)
        except HTTPError as error:
            with error:
                try:
                    payload = json.load(error)
                except (ValueError, UnicodeError):
                    payload = {}
            if not isinstance(payload, dict):
                payload = {}
            if error.code == 429 and attempt < 5:
                time.sleep(float(payload.get("retry_after", 0)))
                continue
            message = redact(str(payload.get("message", error.reason)), token)
            raise DiscordHTTPError(f"HTTP {error.code} {message}") from None
