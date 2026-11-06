"""Failure classification + bounded backoff for image downloads.

P1.2: retry transient connection errors and selected 5xx/429 responses
(honouring Retry-After), never permanent 4xx, and report typed failures
instead of collapsing everything into one retry-everything loop.
"""

import random
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from curl_cffi.requests import exceptions as cex

FETCH_KINDS = ("transient", "permanent", "payload", "limit", "unexpected")

# Connection-level errors worth another attempt.
TRANSIENT_EXCEPTIONS = (
    cex.Timeout, cex.ConnectTimeout, cex.ReadTimeout, cex.ConnectionError,
    cex.IncompleteRead, cex.ChunkedEncodingError, cex.DNSError,
    cex.TooManyRedirects, cex.ProxyError,
)

# HTTP statuses worth another attempt. 429 is handled with Retry-After.
TRANSIENT_STATUSES = (429, 500, 502, 503, 504)

MAX_RETRY_WAIT_SECONDS = 30


@dataclass
class FetchFailure:
    kind: str            # one of FETCH_KINDS
    reason: str          # short and safe for logs
    attempts: int = 1

    def __post_init__(self):
        if self.kind not in FETCH_KINDS:
            raise ValueError("unknown failure kind " + self.kind)


def backoff_seconds(attempt: int, rng=random.random) -> float:
    """Exponential 0.5s..4s base plus jitter, capped."""
    base = min(4.0, 0.5 * (2 ** (attempt - 1)))
    return base + rng()


def retry_after_seconds(value: str | None,
                        html_now: datetime | None = None) -> float | None:
    """Parse Retry-After (delta-seconds or HTTP date) into a bounded wait."""
    if not value:
        return None
    value = value.strip()
    try:
        seconds = float(value)
    except ValueError:
        try:
            when = parsedate_to_datetime(value)
        except (TypeError, ValueError):
            return None
        if when is None:
            return None
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        now = html_now if html_now is not None else datetime.now(timezone.utc)
        seconds = (when - now).total_seconds()
    return max(0.0, min(MAX_RETRY_WAIT_SECONDS, seconds))
