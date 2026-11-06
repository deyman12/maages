"""Pinterest pin extraction from the embedded Relay JSON.

Public ``/pin/<id>/`` pages (and ``pin.it`` short links, which redirect to a
``/sent/`` page carrying the same block) server-render the whole pin inside
``<script data-relay-completed-request="true">`` — no cookies or login
required. Carousel items are enumerated by 32-hex ``imageSignature``; the
original-resolution copy of any signature lives at
``i.pinimg.com/originals/<h1>/<h2>/<h3>/<sig>.jpg`` — exactly three 2-hex
segments; anything shorter is an S3 403.
"""

import base64
import json
import logging
import re
import time

from meta_images.domain.exceptions import ExtractionError
from meta_images.domain.models import ImageRef, Post
from meta_images.infrastructure.http.client import http_get, meta_content

LOG = logging.getLogger("meta_images.pinterest")


PLATFORM = "pinterest"  # Extractor contract (P2.2)
RELAY_RE = re.compile(r'<script data-relay-completed-request="true"[^>]*>(.*?)</script>', re.S)
PAYLOAD_RE = re.compile(r'\("([^"]*)",\s*(\{.*\})\);', re.S)
PIN_ID_RE = re.compile(r"pinterest\.[a-z.]+/pin/(?:[^/?#]+/)?(\d+)", re.I)
SIG_RE = re.compile(r"^[0-9a-f]{32}$")
PINIMG_PREFIX = "https://i.pinimg.com/"


def _pinimg(url):
    """Only ever hand the downloader a real pinimg URL — a hostile page
    that parses like a pin must not turn the CLI/API into a generic fetcher.
    """
    if (
        isinstance(url, str)
        and url.startswith(PINIMG_PREFIX)
        and "@" not in url
        and "://" not in url[len(PINIMG_PREFIX) :]
    ):
        return url
    return None


def _find_pin(node, depth=0):
    """Depth-first search for the Relay Pin object (``__typename == "Pin"``)."""
    if depth > 12:
        return None
    if isinstance(node, dict):
        if node.get("__typename") == "Pin" and ("images_orig" in node or "carouselData" in node):
            return node
        for value in node.values():
            found = _find_pin(value, depth + 1)
            if found:
                return found
    elif isinstance(node, list):
        for value in node:
            found = _find_pin(value, depth + 1)
            if found:
                return found
    return None


def _pin_from_html(page_text: str) -> dict | None:
    for block in RELAY_RE.findall(page_text):
        match = PAYLOAD_RE.search(block)
        if not match:
            continue
        try:
            data = json.loads(match.group(2))
        except ValueError:
            continue
        pin = _find_pin(data)
        if pin:
            return pin
    return None


def _originals_url(sig: str) -> str:
    return f"https://i.pinimg.com/originals/{sig[:2]}/{sig[2:4]}/{sig[4:6]}/{sig}.jpg"


def _images(pin: dict) -> list[ImageRef]:
    sigs = []
    for slot in (pin.get("carouselData") or {}).get("carouselSlots") or []:
        sig = slot.get("imageSignature")
        if sig and SIG_RE.match(sig) and sig not in sigs:
            sigs.append(sig)
    main = pin.get("imageSignature")
    if main and SIG_RE.match(main) and main not in sigs:
        sigs.append(main)

    images = []
    for sig in sigs:
        images.append(ImageRef(image_id=sig, index=len(images) + 1, uri=_originals_url(sig)))
    if not images:
        orig = _pinimg((pin.get("images_orig") or {}).get("url"))
        if orig:
            images.append(ImageRef(image_id=main or "image", index=1, uri=orig))
    return images


def _pin_id(source_url: str, canonical: str, pin: dict) -> str:
    for url in (canonical, source_url):
        m = PIN_ID_RE.search(url or "")
        if m:
            return m.group(1)
    entity = pin.get("entityId") or ""
    raw = pin.get("id") or ""
    if not entity:
        try:
            entity = base64.b64decode(raw).decode("utf-8", "replace")
        except Exception:
            return raw or "unknown"
    return entity.split(":")[-1] or raw


def parse_html(page_text: str, source_url: str, canonical: str) -> Post:
    post = Post(
        platform="pinterest",
        source_url=source_url,
        canonical_url=canonical,
        author="pinterest",
        post_id="unknown",
    )
    for url in (canonical, source_url):
        m = PIN_ID_RE.search(url or "")
        if m:
            post.post_id = m.group(1)
            break

    pin = _pin_from_html(page_text)
    if pin:
        post.post_id = _pin_id(source_url, canonical, pin) or post.post_id
        board_url = (pin.get("board") or {}).get("url") or ""
        segments = [s for s in board_url.split("/") if s]
        if segments:
            post.author = segments[0]
        post.caption = pin.get("description") or pin.get("title") or None
        post.shares = pin.get("repinCount")
        post.images = _images(pin)
        if pin.get("isVideo"):
            post.warning = "Video pin — only the cover image is available."

    if not post.images:
        # Last resort: og:image carries a single scaled rendition.
        og = _pinimg(meta_content(page_text, "og:image"))
        if og:
            post.images = [ImageRef(image_id=post.post_id, index=1, uri=og)]
            if pin is None:
                post.warning = "No embedded pin data found; only the preview image is available."
        else:
            post.warning = "No public image data found for this pin."

    LOG.info("%s: found %d image(s)", post.slug, len(post.images))
    return post


PAGE_ATTEMPTS = 3


def parse(session, url: str) -> Post:
    target = url
    post = None
    for attempt in range(1, PAGE_ATTEMPTS + 1):
        if attempt > 1:
            time.sleep(1.5 * attempt)
        resp = http_get(session, target, referer="https://www.pinterest.com/")
        if resp is None:
            continue
        # The relay block is plain JSON inside the HTML — raw text only.
        post = parse_html(resp.text, url, str(resp.url))
        if post.images:
            return post
        # Short links sometimes land on a client-rendered shell page without
        # the relay block; the redirect target is a valid /pin/<id>/ URL.
        m = PIN_ID_RE.search(str(resp.url)) or PIN_ID_RE.search(url)
        if m:
            target = f"https://www.pinterest.com/pin/{m.group(1)}/"
            m2 = PIN_ID_RE.search(url)
            if m2 and m2.group(1) == m.group(1) and attempt >= 2:
                target = url  # already a direct pin link, just retry it
    if post is None:
        raise ExtractionError("Could not fetch Pinterest pin: " + url)
    LOG.warning(
        "%s: relay block missing after %d page attempts — returning partial result",
        url,
        PAGE_ATTEMPTS,
    )
    return post
