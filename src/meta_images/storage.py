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
    cleaned = SAFE_RE.sub("_", str(name)).strip("._-")
    return cleaned[:80] or "unknown"


def resolve_within(directory: Path, name: str) -> Path:
    """Path for `name` inside `directory`, or None if it would escape.

    `name` components are already sanitized; this is the belt-and-braces
    check against traversal (incl. absolute paths and .. sequences).
    """
    candidate = (directory / name).resolve()
    root = directory.resolve()
    return candidate if root in candidate.parents else None


def safe_slug(post: "Post") -> str:
    """Traversal-proof slug for filesystem dirs and ZIP entry names."""
    return "{}/{}/{}".format(sanitize(post.platform), sanitize(post.author),
                             sanitize(post.post_id))


def ext_for(content_type: str, uri: str) -> str:
    content_type = (content_type or "").split(";")[0].strip().lower()
    if content_type in EXT_BY_CONTENT_TYPE:
        return EXT_BY_CONTENT_TYPE[content_type]
    # CDN URL extensions lie (dst-jpg renditions still end in .png)
    tail = uri.split("?")[0].rsplit(".", 1)[-1].lower()
    return tail if tail in ("jpg", "jpeg", "png", "webp", "gif") else "jpg"


def post_dir(root: Path, post: Post) -> Path:
    directory = root
    for part in safe_slug(post).split("/"):
        directory = directory / part
    return directory


def filename_for(image: ImageRef, ext: str) -> str:
    return "{}_{:02d}.{}".format(sanitize(image.image_id), image.index, ext)


MANIFEST_VERSION = 2  # v2 adds counts{} + per-entry present flags


def write_manifest(directory: Path, post: Post, entries: list[dict],
                   counts: dict | None = None) -> None:
    """v2 semantics: `image_count` is the number of files retained on
    disk; `counts` breaks down the full pipeline; removed duplicates stay
    in `images` with `duplicate_of` and `present: false`."""
    for entry in entries:
        entry["present"] = "duplicate_of" not in entry
    manifest = {
        "manifest_version": MANIFEST_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(
            timespec="seconds"),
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
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False),
                    encoding="utf-8")
    LOG.debug("Manifest written: %s", path)
