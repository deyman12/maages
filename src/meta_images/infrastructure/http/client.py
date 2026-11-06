"""Anonymous HTTP helpers shared by every platform extractor."""

import logging
import re
import time
from html import unescape

from curl_cffi import requests

from meta_images.infrastructure.http import retries

LOG = logging.getLogger("meta_images.http")

FETCH_ATTEMPTS = 3
MIN_PAGE_BYTES = 1024


def deescape(text: str) -> str:
    # Payload appears plain and double-escaped (inside JSON string args).
    return unescape(text).replace("\\/", "/").replace('\\"', '"')


def new_session() -> requests.Session:
    return requests.Session(impersonate="chrome")


def http_get(
    session,
    url: str,
    referer: str | None = None,
    attempts: int = FETCH_ATTEMPTS,
    sleep=time.sleep,
    rng=retries.random.random,
):
    """Page fetch with the same typed policy as image downloads (P1.2):
    transient statuses/errors retry with backoff and honor Retry-After
    (Pinterest rate limits are the flakiness driver), permanent non-200
    responses fail fast instead of burning attempts."""
    last_error = None
    for attempt in range(1, attempts + 1):
        try:
            LOG.debug("GET %s (attempt %d)", url, attempt)
            headers = {"Referer": referer} if referer else {}
            resp = session.get(url, timeout=30, headers=headers)
        except retries.TRANSIENT_EXCEPTIONS as exc:
            last_error = f"{type(exc).__name__}: {str(exc)[:120]}"
            if attempt < attempts:
                wait = retries.backoff_seconds(attempt, rng)
                LOG.warning("Transient fetch error (%s) — retrying in %.1fs", last_error, wait)
                sleep(wait)
            continue
        except Exception as exc:
            last_error = repr(exc)
            if attempt < attempts:
                LOG.warning("Fetch failed (%s) — retrying", last_error)
                sleep(retries.backoff_seconds(attempt, rng))
            continue
        status = resp.status_code
        if status in retries.TRANSIENT_STATUSES:
            last_error = f"status {status}"
            wait = retries.retry_after_seconds(
                resp.headers.get("Retry-After")
            ) or retries.backoff_seconds(attempt, rng)
            if attempt < attempts:
                LOG.warning("Retryable %s for %s — waiting %.1fs", status, url, wait)
                sleep(wait)
            continue
        if status != 200:
            LOG.error("Giving up on %s: permanent status %s", url, status)
            return None
        if len(resp.content) <= MIN_PAGE_BYTES:
            last_error = f"status 200, {len(resp.content)} bytes"
            if attempt < attempts:
                LOG.warning("Tiny page (%s) — retrying", last_error)
                sleep(retries.backoff_seconds(attempt, rng))
            continue
        return resp
    LOG.error("Giving up on %s after %d attempts (%s)", url, attempts, last_error)
    return None


def meta_content(html: str, prop: str) -> str | None:
    m = re.search(
        r'<meta[^>]+property="' + re.escape(prop) + r'"[^>]+content="([^"]*)"', html, re.I
    )
    if not m:
        return None
    value = m.group(1)
    value = value.replace("&amp;", "&").replace("&quot;", '"')
    value = re.sub(r"&#x([0-9a-f]+);?", lambda m: chr(int(m.group(1), 16)), value, flags=re.I)
    return re.sub(r"&#(\d+);?", lambda m: chr(int(m.group(1))), value)
