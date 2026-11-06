"""Batch extraction use case shared by the CLI and HTTP interfaces (P2.3)."""

import logging

from meta_images.application.services.common import error_text
from meta_images.infrastructure.extractors.registry import parse_post

LOG = logging.getLogger("meta_images.services")


def parse_batch(
    urls: list[str],
    platform: str | None = None,
) -> tuple[list[dict[str, object]], int]:
    """Parse every URL; never abort the batch on a single failure."""
    results, failures = [], 0
    for url in urls:
        try:
            results.append(parse_post(url, platform=platform).to_dict())
        except Exception as exc:
            LOG.warning("Parse failed for %s: %s", url, exc)
            failures += 1
            results.append({"url": url, "error": error_text(exc)})
    return results, failures
