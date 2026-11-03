"""Filesystem layout, naming and manifest handling."""

import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path

from .core.models import ImageRef, Post

LOG = logging.getLogger("meta_images.storage")

SAFE_RE = re.compile(r"[^A-Za-z0-9._-]+")
EXT_BY_CONTENT_TYPE = {
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "image/gif": "gif",
}
MANIFEST_NAME = "_manifest.json"


def sanitize(name: str) -> str:
    cleaned = SAFE_RE.sub("_", name).strip("._-")
    return cleaned[:80] or "unknown"


def ext_for(content_type: str, uri: str) -> str:
    content_type = (content_type or "").split(";")[0].strip().lower()
    if content_type in EXT_BY_CONTENT_TYPE:
        return EXT_BY_CONTENT_TYPE[content_type]
    # CDN URL extensions lie (dst-jpg renditions still end in .png)
    tail = uri.split("?")[0].rsplit(".", 1)[-1].lower()
    return tail if tail in ("jpg", "jpeg", "png", "webp", "gif") else "jpg"


def post_dir(root: Path, post: Post) -> Path:
    return root / post.platform / sanitize(post.author) / sanitize(post.post_id)


def filename_for(image: ImageRef, ext: str) -> str:
    return "{}_{:02d}.{}".format(image.image_id, image.index, ext)


def write_manifest(directory: Path, post: Post, entries: list[dict]) -> None:
    manifest = {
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
        "image_count": len(entries),
        "images": entries,
    }
    path = directory / MANIFEST_NAME
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False),
                    encoding="utf-8")
    LOG.debug("Manifest written: %s", path)
