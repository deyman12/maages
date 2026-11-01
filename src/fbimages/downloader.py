"""Parallel image downloads with asyncio (curl_cffi AsyncSession)."""

import asyncio
import hashlib
import logging

from curl_cffi.requests import AsyncSession

from .extract import FETCH_ATTEMPTS
from .models import ImageRef, Post
from .storage import ext_for, filename_for, post_dir, write_manifest

LOG = logging.getLogger("fbimages.downloader")

CANDIDATE_EXTS = ("jpg", "jpeg", "png", "webp", "gif")


def find_existing(directory, image: ImageRef):
    for ext in CANDIDATE_EXTS:
        path = directory / filename_for(image, ext)
        if path.exists() and path.stat().st_size > 1024:
            return path
    return None


async def _fetch_one(session, semaphore, image: ImageRef, directory):
    existing = find_existing(directory, image)
    if existing:
        LOG.info("Skip existing %s", existing.name)
        return {"file": existing.name, "photo_id": image.photo_id,
                "index": image.index, "bytes": existing.stat().st_size,
                "width": image.width, "height": image.height,
                "uri": image.uri, "skipped": True}
    path = directory / filename_for(image, ext_for("", image.uri))

    last_error = None
    for attempt in range(1, FETCH_ATTEMPTS + 1):
        try:
            async with semaphore:
                resp = await session.get(
                    image.uri, timeout=30,
                    headers={"Referer": "https://www.facebook.com/"})
            if resp.status_code != 200 or len(resp.content) <= 1024:
                raise RuntimeError("status {}, {} bytes".format(
                    resp.status_code, len(resp.content)))
            # Trust Content-Type over the CDN path (.png URLs serve JPEG)
            real_ext = ext_for(resp.headers.get("Content-Type", ""), image.uri)
            if real_ext != path.suffix.lstrip("."):
                path = path.with_suffix("." + real_ext)
            path.write_bytes(resp.content)
            LOG.info("Saved %s (%d bytes, %dx%d)", path.name,
                     len(resp.content), image.width, image.height)
            return {"file": path.name, "photo_id": image.photo_id,
                    "index": image.index, "bytes": len(resp.content),
                    "width": image.width, "height": image.height,
                    "uri": image.uri, "skipped": False}
        except Exception as exc:
            last_error = repr(exc)
            LOG.warning("Download failed for %s (%s) — retrying",
                        image.uri.split("?")[0][-40:], last_error)
    LOG.error("Giving up on image %s after %d attempts", image.photo_id,
              FETCH_ATTEMPTS)
    return None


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
            *(_fetch_one(session, semaphore, img, directory)
              for img in post.images))
    entries = [r for r in results if r]
    kept = _dedup(directory, entries)
    write_manifest(directory, post, entries)
    return kept, len(post.images) - len(results)


def download_post(post: Post, root, workers: int = 4):
    return asyncio.run(_download_post(post, root, workers))
