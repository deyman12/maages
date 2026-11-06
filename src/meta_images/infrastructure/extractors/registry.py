"""Platform detection and dispatch shared by CLI and API (infrastructure).

The registry depends on the extractor contract, not on platform module
internals; URL rules live in the domain (meta_images.domain.contracts).
"""

import logging

from meta_images.domain.contracts.extractor import Extractor
from meta_images.domain.contracts.url_validation import validate_url
from meta_images.domain.models import Post
from meta_images.infrastructure.extractors.platforms import (
    facebook,
    instagram,
    pinterest,
    threads,
)
from meta_images.infrastructure.http.client import new_session

LOG = logging.getLogger("meta_images.extractors.registry")

PARSERS: dict[str, Extractor] = {
    "facebook": facebook,
    "threads": threads,
    "instagram": instagram,
    "pinterest": pinterest,
}

# Registry keys and adapter identities must agree (P2.2).
for _key, _adapter in PARSERS.items():
    if _key != _adapter.PLATFORM:  # type: ignore[attr-defined]
        raise ImportError("extractor identity mismatch: " + _key)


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
