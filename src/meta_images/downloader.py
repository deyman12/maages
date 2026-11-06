"""Parallel image downloads with asyncio (curl_cffi AsyncSession)."""

import asyncio
import hashlib
import logging

from curl_cffi.requests import AsyncSession

from .core.http import FETCH_ATTEMPTS
from .core.models import ImageRef, Post
from .storage import (ext_for, filename_for, post_dir, resolve_within,
                      safe_slug, write_manifest)

LOG = logging.getLogger("meta_images.downloader")

CANDIDATE_EXTS = ("jpg", "jpeg", "png", "webp", "gif")


def find_existing(directory, image: ImageRef):
    for ext in CANDIDATE_EXTS:
        path = directory / filename_for(image, ext)
        if path.exists() and path.stat().st_size > 1024:
            return path
    return None


async def _fetch_bytes(session, semaphore, image: ImageRef, referer: str):
    last_error = None
    for attempt in range(1, FETCH_ATTEMPTS + 1):
        try:
            async with semaphore:
                resp = await session.get(image.uri, timeout=30,
                                         headers={"Referer": referer})
            if resp.status_code != 200 or len(resp.content) <= 1024:
                raise RuntimeError("status {}, {} bytes".format(
                    resp.status_code, len(resp.content)))
            content_type = resp.headers.get("Content-Type", "")
            return resp.content, content_type
        except Exception as exc:
            last_error = repr(exc)
            LOG.warning("Download failed for %s (%s) — retrying",
                        image.uri.split("?")[0][-40:], last_error)
    LOG.error("Giving up on image %s after %d attempts", image.image_id,
              FETCH_ATTEMPTS)
    return None, None


async def _fetch_one(session, semaphore, image: ImageRef, directory, post):
    existing = find_existing(directory, image)
    if existing:
        LOG.info("Skip existing %s", existing.name)
        return {"file": existing.name, "id": image.image_id,
                "index": image.index, "bytes": existing.stat().st_size,
                "width": image.width, "height": image.height,
                "uri": image.uri, "skipped": True}
    content, content_type = await _fetch_bytes(session, semaphore, image,
                                               post.referer)
    if content is None:
        return None
    ext = ext_for(content_type, image.uri)
    path = resolve_within(directory, filename_for(image, ext))
    if path is None:
        LOG.error("Refusing to write image %s outside %s", image.image_id,
                  directory)
        return None
    path.write_bytes(content)
    LOG.info("Saved %s (%d bytes, %dx%d)", path.name, len(content),
             image.width, image.height)
    return {"file": path.name, "id": image.image_id, "index": image.index,
            "bytes": len(content), "width": image.width,
            "height": image.height, "uri": image.uri, "skipped": False}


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
            LOG.info("Duplicate of %s — removed %s", first["file"],
                     entry["file"])
        else:
            by_hash[digest] = entry
    return [e for e in entries if "duplicate_of" not in e]


async def _download_post(post: Post, root, workers: int):
    directory = post_dir(root, post)
    directory.mkdir(parents=True, exist_ok=True)
    semaphore = asyncio.Semaphore(workers)
    async with AsyncSession(impersonate="chrome") as session:
        results = await asyncio.gather(
            *(_fetch_one(session, semaphore, img, directory, post)
              for img in post.images))
    entries = [r for r in results if r]
    kept = _dedup(directory, entries)
    write_manifest(directory, post, entries)
    return kept, len(post.images) - len(entries)


def download_post(post: Post, root, workers: int = 4):
    return asyncio.run(_download_post(post, root, workers))


async def _collect_zip(post: Post, workers: int):
    semaphore = asyncio.Semaphore(workers)
    async with AsyncSession(impersonate="chrome") as session:
        results = await asyncio.gather(
            *(_fetch_bytes(session, semaphore, img, post.referer)
              for img in post.images))
    items = []
    slug = safe_slug(post)
    seen_names = set()
    for image, (content, content_type) in zip(post.images, results):
        if content is None:
            continue
        ext = ext_for(content_type, image.uri)
        base = filename_for(image, ext)
        name = "{}/{}".format(slug, base)
        dup = 0
        while name in seen_names:  # never silently overwrite an entry
            dup += 1
            name = "{}/{}.dup{}.{}".format(slug, base.rsplit(".", 1)[0], dup,
                                           ext)
        seen_names.add(name)
        items.append((name, content))
    return items


def collect_zip_items(post: Post, workers: int = 4):
    """Fetch every image of a post into memory (for the web API)."""
    return asyncio.run(_collect_zip(post, workers))
