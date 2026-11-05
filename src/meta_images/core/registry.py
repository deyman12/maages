"""Platform detection and dispatch shared by CLI and API."""

import logging
import re

from . import facebook, instagram, pinterest, threads
from .http import new_session
from .models import Post
from .validation import validate_url

LOG = logging.getLogger("meta_images.registry")

PARSERS = {"facebook": facebook, "threads": threads,
           "instagram": instagram, "pinterest": pinterest}


def detect_platform(url: str) -> str | None:
    if re.search(r"threads\.com", url, re.I):
        return "threads"
    if re.search(r"instagram\.com", url, re.I):
        return "instagram"
    if re.search(r"pinterest\.[a-z.]+|pin\.it", url, re.I):
        return "pinterest"
    if re.search(r"facebook\.com|fb\.me", url, re.I):
        return "facebook"
    return None


def parse_post(url: str, session=None, platform: str | None = None) -> Post:
    # Shape-check before spending any HTTP request on this URL.
    platform = validate_url(url, platform)
    session = session or new_session()
    LOG.info("Parsing %s post: %s", platform, url)
    return PARSERS[platform].parse(session, url)


def parse_posts(urls, platform: str | None = None) -> list[Post]:
    session = new_session()
    posts = []
    for url in urls:
        posts.append(parse_post(url, session=session, platform=platform))
    return posts
