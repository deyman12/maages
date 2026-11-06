"""Manifest serialization (schema versioned — P1.4)."""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from meta_images.domain.models import Post

LOG = logging.getLogger("meta_images.storage")

MANIFEST_NAME = "_manifest.json"
MANIFEST_VERSION = 2  # v2 adds counts{} + per-entry present flags


def write_manifest(
    directory: Path, post: Post, entries: list[dict], counts: dict | None = None
) -> None:
    """v2 semantics: `image_count` is the number of files retained on
    disk; `counts` breaks down the full pipeline; removed duplicates stay
    in `images` with `duplicate_of` and `present: false`."""
    for entry in entries:
        entry["present"] = "duplicate_of" not in entry
    manifest = {
        "manifest_version": MANIFEST_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "platform": post.platform,
        "source_url": post.source_url,
        "canonical_url": post.canonical_url.split("?")[0],
        "author": post.author,
        "post_id": post.post_id,
        "caption": post.caption,
        "likes": post.likes,
        "comments": post.comments,
        "shares": post.shares,
        "image_count": sum(1 for e in entries if e["present"]),
        "counts": counts or {},
        "images": entries,
    }
    path = directory / MANIFEST_NAME
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    LOG.debug("Manifest written: %s", path)
