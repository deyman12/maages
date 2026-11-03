"""Platform detection and dispatch shared by CLI and API."""

import logging
import re

from . import facebook, instagram, threads
from .http import new_session
from .models import Post

LOG = logging.getLogger("meta_images.registry")

PARSERS = {"facebook": facebook, "threads": threads, "instagram": instagram}


def detect_platform(url: str) -> str | None:
    if re.search(r"threads\.com", url, re.I):
        return "threads"
    if re.search(r"instagram\.com", url, re.I):
        return "instagram"
    if re.search(r"facebook\.com|fb\.me", url, re.I):
        return "facebook"
    return None


def parse_post(url: str, session=None, platform: str | None = None) -> Post:
    session = session or new_session()
    platform = platform or detect_platform(url)
    if not platform:
        raise ValueError("Unsupported URL (not a Facebook/Threads/Instagram post): " + url)
    LOG.info("Parsing %s post: %s", platform, url)
    return PARSERS[platform].parse(session, url)


def parse_posts(urls, platform: str | None = None) -> list[Post]:
    session = new_session()
    posts = []
    for url in urls:
        posts.append(parse_post(url, session=session, platform=platform))
    return posts
