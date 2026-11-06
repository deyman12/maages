"""Instagram post extraction from embedded JSON.

Non-age-restricted ``/p/<code>/`` pages embed the full media object inside
``<script type="application/json">`` blocks, including every carousel item.
Carousel candidates only carry a ``url`` key; the first candidate is the
original-resolution rendition (no scale suffix, ``stp=dst-jpg_e35_tt6``).
"""

import json
import logging
import re

from meta_images.domain.exceptions import ExtractionError
from meta_images.domain.models import ImageRef, Post
from meta_images.infrastructure.http.client import http_get, meta_content

LOG = logging.getLogger("meta_images.instagram")


PLATFORM = "instagram"  # Extractor contract (P2.2)
SCRIPT_RE = re.compile(r'<script[^>]+type="application/json"[^>]*>(.*?)</script>', re.S)
CODE_RE = re.compile(r"instagram\.com/(?:p|reel|reels)/([A-Za-z0-9_-]+)")


def _find_post(obj):
    """Depth-first search for the media object owning the carousel/images."""
    stack = [obj]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            if ("carousel_media" in node or "image_versions2" in node) and (
                node.get("__typename", "").endswith("Media") or "code" in node
            ):
                return node
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
    return None


def _caption_text(post: dict):
    caption = post.get("caption") or {}
    text = caption.get("text") if isinstance(caption, dict) else caption
    return text or None


def _images(post: dict) -> list[ImageRef]:
    items = post.get("carousel_media")
    if not items:
        items = [post]
    images = []
    for i, item in enumerate(items, start=1):
        candidates = (item.get("image_versions2") or {}).get("candidates") or []
        url = candidates[0].get("url") if candidates else None
        if not url:
            continue
        images.append(
            ImageRef(
                image_id=str(item.get("pk") or item.get("code") or post.get("code") or "image"),
                index=i,
                width=item.get("original_width") or 0,
                height=item.get("original_height") or 0,
                uri=url,
            )
        )
    return images


def parse_html(page_text: str, source_url: str, canonical: str) -> Post:
    code_match = CODE_RE.search(canonical) or CODE_RE.search(source_url)
    code = code_match.group(1) if code_match else "unknown"

    post = Post(
        platform="instagram",
        source_url=source_url,
        canonical_url=canonical,
        author="unknown",
        post_id=code,
    )

    media = None
    for block in SCRIPT_RE.findall(page_text):
        if "image_versions2" not in block:
            continue
        try:
            data = json.loads(block)
        except ValueError:
            continue
        media = _find_post(data)
        if media:
            break

    if media:
        user = media.get("user") or {}
        post.author = user.get("username") or media.get("username") or post.author
        post.caption = _caption_text(media)
        post.likes = media.get("like_count")
        post.comments = media.get("comment_count")
        post.avatar_url = user.get("profile_pic_url") or media.get("profile_picture_url")
        post.images = _images(media)
    if not post.images:
        # Last resort: og:image only ever carries the first (scaled) image.
        og = meta_content(page_text, "og:image")
        if og:
            post.images = [ImageRef(image_id=code, index=1, uri=og)]
            post.warning = (
                "Full carousel not embedded (age-restricted posts only expose the first image)."
            )
        else:
            post.warning = "No public image data found for this post."
    if post.author == "unknown":
        title = meta_content(page_text, "og:title") or ""
        m = re.search(r"^(.+?) on Instagram", title)
        if m:
            post.author = m.group(1)

    LOG.info("%s: found %d image(s)", post.slug, len(post.images))
    return post


def parse(session, url: str) -> Post:
    # Strip tracking/query noise; some variants redirect to a login wall.
    clean = re.sub(r"\?.*$", "", url)
    resp = http_get(session, clean)
    if resp is None:
        raise ExtractionError("Could not fetch Instagram post: " + url)
    # Script blocks are plain JSON — pass the raw text, not deescaped HTML.
    return parse_html(resp.text, url, str(resp.url))
