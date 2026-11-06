"""Filesystem download use case: parallel image fetch + persist + manifest.

ZIP assembly is the sibling service (archive.py); both share the single
validated fetch boundary in the HTTP layer (P1.3).
"""

import asyncio
import hashlib
import logging

from curl_cffi.requests import AsyncSession

from meta_images import config
from meta_images.application.services.common import run_sync
from meta_images.domain.models import ImageRef, Post
from meta_images.infrastructure.http.fetch import fetch_bytes
from meta_images.infrastructure.storage import (
    ext_for,
    filename_for,
    post_dir,
    resolve_within,
    write_manifest,
)

LOG = logging.getLogger("meta_images.downloader")

CANDIDATE_EXTS = ("jpg", "jpeg", "png", "webp", "gif")


def find_existing(directory, image: ImageRef):
    for ext in CANDIDATE_EXTS:
        path = directory / filename_for(image, ext)
        if path.exists() and path.stat().st_size > 1024:
            return path
    return None


async def _fetch_one(session, semaphore, image: ImageRef, directory, post):
    existing = find_existing(directory, image)
    if existing:
        LOG.info("Skip existing %s", existing.name)
        return {
            "file": existing.name,
            "id": image.image_id,
            "index": image.index,
            "bytes": existing.stat().st_size,
            "width": image.width,
            "height": image.height,
            "uri": image.uri,
            "skipped": True,
        }
    content, content_type, _failure = await fetch_bytes(session, semaphore, image, post.referer)
    if content is None:
        return None
    ext = ext_for(content_type, image.uri)
    path = resolve_within(directory, filename_for(image, ext))
    if path is None:
        LOG.error("Refusing to write image %s outside %s", image.image_id, directory)
        return None
    path.write_bytes(content)
    LOG.info("Saved %s (%d bytes, %dx%d)", path.name, len(content), image.width, image.height)
    return {
        "file": path.name,
        "id": image.image_id,
        "index": image.index,
        "bytes": len(content),
        "width": image.width,
        "height": image.height,
        "uri": image.uri,
        "skipped": False,
    }


def _dedup(directory, entries):
    """Drop byte-identical images within the post (md5, no database)."""
    by_hash = {}
    for entry in entries:
        path = directory / entry["file"]
        digest = hashlib.md5(path.read_bytes()).hexdigest()
        first = by_hash.get(digest)
        if first:
            path.unlink()
            entry["duplicate_of"] = first["file"]
            LOG.info("Duplicate of %s — removed %s", first["file"], entry["file"])
        else:
            by_hash[digest] = entry
    return [e for e in entries if "duplicate_of" not in e]


def capped_images(post: Post):
    images = post.images[: config.MAX_IMAGES_PER_POST]
    if len(images) < len(post.images):
        LOG.warning(
            "%s: %d images over the per-post cap of %d — later images skipped",
            post.slug,
            len(post.images),
            config.MAX_IMAGES_PER_POST,
        )
    return images


def check_workers(workers: int) -> None:
    if not 1 <= workers <= config.MAX_WORKERS:
        raise ValueError(f"workers must be between 1 and {config.MAX_WORKERS} (got {workers})")


async def _download_post(post: Post, root, workers: int):
    directory = post_dir(root, post)
    directory.mkdir(parents=True, exist_ok=True)
    images = capped_images(post)
    semaphore = asyncio.Semaphore(workers)
    async with AsyncSession(impersonate="chrome") as session:
        results = await asyncio.gather(
            *(_fetch_one(session, semaphore, img, directory, post) for img in images)
        )
    entries = [r for r in results if r]
    kept = _dedup(directory, entries)
    write_manifest(
        directory,
        post,
        entries,
        {
            "discovered": len(post.images),
            "attempted": len(images),
            "downloaded": sum(1 for e in entries if not e["skipped"]),
            "skipped_existing": sum(1 for e in entries if e["skipped"]),
            "duplicates_removed": len(entries) - len(kept),
            "failed": len(images) - len(entries),
        },
    )
    return kept, len(post.images) - len(entries)


async def download_post_async(post: Post, root, workers: int = 4):
    check_workers(workers)
    return await _download_post(post, root, workers)


def download_post(post: Post, root, workers: int = 4):
    check_workers(workers)
    return run_sync(_download_post(post, root, workers))
