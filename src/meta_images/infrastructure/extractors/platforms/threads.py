"""Threads post extraction from the server-rendered payload.

The carousel lives in a doubly-escaped JSON blob near the thread's
``"code":"<id>"`` anchor; image candidates carry original resolution.
"""

import json
import logging
import re

from meta_images.domain.exceptions import ExtractionError
from meta_images.domain.models import ImageRef, Post
from meta_images.infrastructure.http.client import deescape, http_get, meta_content

LOG = logging.getLogger("meta_images.threads")


PLATFORM = "threads"  # Extractor contract (P2.2)
CODE_RE = re.compile(r'"thread_id":"gid://ig/([A-Za-z0-9]+)')
USERNAME_RE = re.compile(r'"username":"([^"]+)')
LIKE_RE = re.compile(r'"like_count":(\d+)')
QUOTE_RE = re.compile(r'"quote_count":(\d+)')
AVATAR_RE = re.compile(r'"profile_pic_url":"([^"]+)')
CAPTION_RE = re.compile(r'"caption":\{"text":"((?:[^"\\]|\\.)*)"')


def _extract_json_array(text: str, key: str, from_index: int = 0):
    """Balanced-bracket JSON array extraction for `key` (`"..."` included)."""
    idx = text.find(key, from_index)
    if idx < 0:
        return None
    start = text.find("[", idx + len(key) - 1)
    if start < 0:
        return None
    depth, i, in_str, esc = 0, start, False, False
    while i < len(text):
        c = text[i]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
        elif c == "[":
            depth += 1
        elif c == "]":
            depth -= 1
            if depth == 0:
                break
        i += 1
    try:
        return json.loads(text[start : i + 1])
    except ValueError:
        return None


def _pick_best(candidates):
    best = None
    for c in candidates or []:
        url, width = c.get("url"), c.get("width")
        if not url or not width:
            continue
        if not best or width * (c.get("height") or 0) > best[0] * best[1]:
            best = (width, c.get("height") or 0, url)
    return best


def _image_id(item: dict, uri: str, index: int) -> str:
    if item.get("pk"):
        return str(item["pk"])
    if item.get("code"):
        return str(item["code"])
    m = re.search(r"/v/([^/?]+)", uri)
    return re.sub(r"[^\w.-]+", "_", m.group(1)) if m else f"image{index}"


def parse_html(page_text: str, source_url: str, canonical: str) -> Post:
    text = deescape(page_text)
    code_match = re.search(
        r"/post/([A-Za-z0-9]+)", meta_content(page_text, "og:url") or ""
    ) or CODE_RE.search(text)
    code = code_match.group(1) if code_match else None

    post = Post(
        platform="threads",
        source_url=source_url,
        canonical_url=canonical,
        author="unknown",
        post_id=code or "unknown",
    )

    anchor = text.find(f'"code":"{code}"') if code else -1
    if anchor < 0:
        post.warning = "Thread payload not found — post may be removed."
        return post
    # carousel_media can sit ~40k chars before the code anchor
    window = text[max(0, anchor - 120000) : anchor + 60000]

    m = USERNAME_RE.search(window)
    if m:
        post.author = m.group(1)
        post.post_id = code
    likes = LIKE_RE.search(window)
    post.likes = int(likes.group(1)) if likes else None
    quotes = QUOTE_RE.search(window)
    post.shares = int(quotes.group(1)) if quotes else None
    avatar = AVATAR_RE.search(window)
    post.avatar_url = avatar.group(1) if avatar else None
    cap = CAPTION_RE.search(window)
    if cap:
        try:
            post.caption = json.loads(f'"{cap.group(1)}"')
        except ValueError:
            post.caption = cap.group(1)

    images = []
    carousel = _extract_json_array(window, '"carousel_media":[')
    items = carousel or []
    if not carousel:
        iv = window.find('"image_versions2"')
        if iv >= 0:
            cands = _extract_json_array(window, '"candidates":[', iv)
            items = [{"image_versions2": {"candidates": cands}}] if cands else []
    for i, item in enumerate(items, start=1):
        cands = (item.get("image_versions2") or {}).get("candidates")
        best = _pick_best(cands)
        if not best:
            continue
        width, height, url = best
        images.append(
            ImageRef(image_id=_image_id(item, url, i), index=i, width=width, height=height, uri=url)
        )
    post.images = images
    LOG.info("%s: found %d image(s)", post.slug, len(images))
    return post


def parse(session, url: str) -> Post:
    resp = http_get(session, url)
    if resp is None:
        raise ExtractionError("Could not fetch Threads post: " + url)
    return parse_html(resp.text, url, str(resp.url))
