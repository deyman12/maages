"""Anonymous page fetching and image-URL extraction.

Relies on one observed quirk: the post page server-renders only the first
5 carousel images, while /media/set/?set=pcb.<story_fbid> embeds all of
them at full viewer resolution.
"""

import logging
import re
from html import unescape

from curl_cffi import requests

from .models import ImageRef, Post

LOG = logging.getLogger("fbimages.extract")

IMAGE_RE = re.compile(
    r'"(?:viewer_)?image":\{"height":(\d+),"width":(\d+),'
    r'"uri":"(https://scontent[^"]+)"\},"id":"(\d+)"'
)
STORY_FBID_RE = re.compile(r'"story_fbid":\[?"(\d{12,20})')
PFBID_RE = re.compile(r"(pfbid[0-9A-Za-z]+)")
SLUG_RE = re.compile(r"facebook\.com/([A-Za-z0-9._-]{3,})/posts/")
PERMALINK_SLUG_RE = re.compile(
    r'"comet_permalink_url":"https://web\.facebook\.com/([^/"]+)/posts/')
OG_TITLE_RE = re.compile(
    r'<meta property="og:title" content="([^"\']+?)\'s post"')

FETCH_ATTEMPTS = 3


def deescape(text: str) -> str:
    # Payload appears plain and double-escaped (inside JSON string args).
    return unescape(text).replace("\\/", "/").replace('\\"', '"')


def new_session() -> requests.Session:
    return requests.Session(impersonate="chrome")


def http_get(session, url, referer=None, attempts=FETCH_ATTEMPTS):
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


def extract_images(page_text: str) -> list[ImageRef]:
    images, seen = [], set()
    for height, width, uri, photo_id in IMAGE_RE.findall(page_text):
        if photo_id in seen:
            continue
        seen.add(photo_id)
        images.append(ImageRef(photo_id=photo_id, index=len(images) + 1,
                               width=int(width), height=int(height), uri=uri))
    return images


def resolve_post(session, url: str) -> Post:
    resp = http_get(session, url)
    if resp is None:
        raise RuntimeError("Could not fetch post page: " + url)
    canonical = str(resp.url)
    LOG.info("Resolved %s -> %s", url, canonical.split("?")[0])

    page = deescape(resp.text)
    story_fbid_match = STORY_FBID_RE.search(page)
    if not story_fbid_match:
        raise RuntimeError(
            "story_fbid not found — post may be unavailable/removed or "
            "Facebook changed its markup")
    story_fbid = story_fbid_match.group(1)

    slug_match = SLUG_RE.search(canonical) or PERMALINK_SLUG_RE.search(page)
    if slug_match:
        author = slug_match.group(1)
    else:
        title_match = OG_TITLE_RE.search(page)
        author = title_match.group(1) if title_match else "unknown_author"

    pfbid_match = PFBID_RE.search(canonical)
    LOG.info("Author: %s | post id: %s | pfbid: %s",
             author, story_fbid,
             pfbid_match.group(1) if pfbid_match else "n/a")

    return Post(source_url=url, canonical_url=canonical, author=author,
                post_id=story_fbid, story_fbid=story_fbid)


def collect_images(session, post: Post) -> Post:
    set_url = "https://www.facebook.com/media/set/?set=pcb." + post.story_fbid
    resp = http_get(session, set_url, referer=post.canonical_url)
    if resp is not None:
        post.images = extract_images(deescape(resp.text))
    if not post.images:
        LOG.warning("Photo-set page yielded no images; falling back to the "
                    "post page (this may only contain the first 5)")
        resp = http_get(session, post.canonical_url)
        if resp is not None:
            post.images = extract_images(deescape(resp.text))
    LOG.info("%s: found %d image(s)", post.slug, len(post.images))
    return post
