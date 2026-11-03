"""Anonymous HTTP helpers shared by every platform extractor."""

import logging
import re
from html import unescape

from curl_cffi import requests

LOG = logging.getLogger("meta_images.http")

FETCH_ATTEMPTS = 3


def deescape(text: str) -> str:
    # Payload appears plain and double-escaped (inside JSON string args).
    return unescape(text).replace("\\/", "/").replace('\\"', '"')


def new_session() -> requests.Session:
    return requests.Session(impersonate="chrome")


def http_get(session, url: str, referer: str | None = None,
             attempts: int = FETCH_ATTEMPTS):
    last_error = None
    for attempt in range(1, attempts + 1):
        try:
            LOG.debug("GET %s (attempt %d)", url, attempt)
            headers = {"Referer": referer} if referer else {}
            resp = session.get(url, timeout=30, headers=headers)
            if resp.status_code == 200 and len(resp.content) > 1024:
                return resp
            last_error = "status {}, {} bytes".format(
                resp.status_code, len(resp.content))
        except Exception as exc:
            last_error = repr(exc)
        LOG.warning("Fetch failed (%s) — retrying", last_error)
    LOG.error("Giving up on %s after %d attempts (%s)", url, attempts, last_error)
    return None


def meta_content(html: str, prop: str) -> str | None:
    m = re.search(
        r'<meta[^>]+property="' + re.escape(prop) + r'"[^>]+content="([^"]*)"',
        html, re.I)
    if not m:
        return None
    value = m.group(1)
    value = value.replace("&amp;", "&").replace("&quot;", '"')
    value = re.sub(r"&#x([0-9a-f]+);?",
                   lambda m: chr(int(m.group(1), 16)), value, flags=re.I)
    value = re.sub(r"&#(\d+);?", lambda m: chr(int(m.group(1))), value)
    return value
