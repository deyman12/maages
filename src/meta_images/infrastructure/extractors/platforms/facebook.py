"""Facebook photo-set extraction.

Relies on one observed quirk: the post page server-renders only the first
5 carousel images, while /media/set/?set=pcb.<story_fbid> embeds all of
them at full viewer resolution.
"""

import json
import logging
import re

from meta_images.domain.exceptions import ExtractionError
from meta_images.domain.models import ImageRef, Post
from meta_images.infrastructure.http.client import deescape, http_get, meta_content

LOG = logging.getLogger("meta_images.facebook")


PLATFORM = "facebook"  # Extractor contract (P2.2)
IMAGE_RE = re.compile(
    r'"(?:viewer_)?image":\{"height":(\d+),"width":(\d+),'
    r'"uri":"(https://scontent[^"]+)"\},"id":"(\d+)"'
)
STORY_FBID_RE = re.compile(r'"story_fbid":\[?"(\d{12,20})')
SLUG_RE = re.compile(r"facebook\.com/([A-Za-z0-9._-]{3,})/posts/")
PERMALINK_SLUG_RE = re.compile(r'"comet_permalink_url":"https://web\.facebook\.com/([^/"]+)/posts/')
ACTOR_PHOTO_RE = re.compile(r'"actor_photo"[\s\S]{0,400}?"uri":"(https://scontent[^"]+)"')
# og:description is truncated by Facebook itself (~216 chars + "...");
# the untruncated story text is embedded further down the page.
STORY_TEXT_RE = re.compile(r'"story":\{"message":\{"text":"((?:[^"\\]|\\.)*)"')


def _full_caption(page: str, fallback: str | None) -> str | None:
    m = STORY_TEXT_RE.search(page)
    if m:
        try:
            text = json.loads(f'"{m.group(1)}"')
            if text:
                return text
        except ValueError:
            pass
    return fallback


def set_url(story_fbid: str) -> str:
    return "https://www.facebook.com/media/set/?set=pcb." + story_fbid


def extract_images(page_text: str) -> list[ImageRef]:
    images, seen = [], set()
    for height, width, uri, photo_id in IMAGE_RE.findall(page_text):
        if photo_id in seen:
            continue
        seen.add(photo_id)
        images.append(
            ImageRef(
                image_id=photo_id,
                index=len(images) + 1,
                width=int(width),
                height=int(height),
                uri=uri,
            )
        )
    return images


def parse(session, url: str) -> Post:
    resp = http_get(session, url)
    if resp is None:
        raise ExtractionError("Could not fetch post page: " + url)
    canonical = str(resp.url)
    LOG.info("Resolved %s -> %s", url, canonical.split("?")[0])

    page = deescape(resp.text)
    fbid_match = STORY_FBID_RE.search(page)
    if not fbid_match:
        raise ExtractionError(
            "story_fbid not found — post may be unavailable/removed, "
            "age-restricted or Facebook changed its markup"
        )
    story_fbid = fbid_match.group(1)

    slug_match = SLUG_RE.search(canonical) or PERMALINK_SLUG_RE.search(page)
    if slug_match:
        author = slug_match.group(1)
    else:
        title = meta_content(resp.text, "og:title") or ""
        author = re.sub(r"('s post.*| on Facebook.*$)", "", title) or "unknown"

    avatar_match = ACTOR_PHOTO_RE.search(page)
    post = Post(
        platform="facebook",
        source_url=url,
        canonical_url=canonical,
        author=author,
        post_id=story_fbid,
        caption=_full_caption(page, meta_content(resp.text, "og:description")),
        avatar_url=avatar_match.group(1) if avatar_match else None,
    )

    # The photo-set page carries every image; the post page only the first 5.
    set_resp = http_get(session, set_url(story_fbid), referer=canonical)
    if set_resp is not None:
        post.images = extract_images(deescape(set_resp.text))
    if not post.images:
        LOG.warning(
            "Photo-set page yielded no images; falling back to the "
            "post page (this may only contain the first 5)"
        )
        post.images = extract_images(page)
    LOG.info("%s: found %d image(s)", post.slug, len(post.images))
    return post
