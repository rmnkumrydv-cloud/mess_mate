"""Small limits for a public link. Counts are kept in memory, per server process.

They protect the shared Groq quota from one busy or broken client. They are not a
defence against a determined attacker, who can change address.
"""

import time
from collections import defaultdict, deque

from fastapi import Request

from app.config import get_settings
from app.services.errors import TooManyRequests

WINDOW_SECONDS = 60
WRONG_TICKETS_PER_MINUTE = 20
MAX_TRACKED = 10_000

_hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)


def _count(kind: str, request: Request, limit: int) -> None:
    now = time.monotonic()
    if len(_hits) > MAX_TRACKED:
        _hits.clear()  # crude, but memory can never grow without end
    address = request.client.host if request.client else "unknown"
    hits = _hits[(kind, address)]
    while hits and hits[0] <= now - WINDOW_SECONDS:
        hits.popleft()
    if len(hits) >= limit:
        wait = int(hits[0] + WINDOW_SECONDS - now) + 1
        raise TooManyRequests(
            "Too many requests from this network. Wait a minute and try again.",
            headers={"Retry-After": str(wait)},
        )
    hits.append(now)


def count_chat(request: Request) -> None:
    _count("chat", request, get_settings().chat_requests_per_minute)


def count_wrong_ticket(request: Request) -> None:
    _count("wrong ticket", request, WRONG_TICKETS_PER_MINUTE)


def reset() -> None:
    """For tests."""
    _hits.clear()
