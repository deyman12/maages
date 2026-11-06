"""Filesystem naming rules and path-safety primitives.

Every externally derived name (author, post id, image id, extension)
passes through `sanitize` before touching disk or an archive index;
`resolve_within` is the containment backstop.
"""

import logging
import re
from pathlib import Path

from meta_images.domain.models import ImageRef, Post

LOG = logging.getLogger("meta_images.storage")

SAFE_RE = re.compile(r"[^A-Za-z0-9._-]+")
EXT_BY_CONTENT_TYPE = {
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "image/gif": "gif",
}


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
    return f"{sanitize(post.platform)}/{sanitize(post.author)}/{sanitize(post.post_id)}"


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
    return f"{sanitize(image.image_id)}_{image.index:02d}.{ext}"
