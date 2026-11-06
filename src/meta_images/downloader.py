"""Parallel image downloads with asyncio (curl_cffi AsyncSession)."""

import asyncio
import hashlib
import logging

from curl_cffi.requests import AsyncSession

from .core import limits, retries
from .core.http import FETCH_ATTEMPTS
from .core.retries import FetchFailure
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


async def _fetch_bytes(session, semaphore, image: ImageRef, referer: str,
                       sleep=asyncio.sleep, rng=retries.random.random):
    """Fetch one image bytes, or (None, None, FetchFailure)."""
    last_failure = None
    for attempt in range(1, FETCH_ATTEMPTS + 1):
        try:
            async with semaphore:
                resp = await session.get(image.uri,
                                         timeout=limits.TIMEOUT_SECONDS,
                                         max_redirects=limits.MAX_REDIRECTS,
                                         headers={"Referer": referer})
        except retries.TRANSIENT_EXCEPTIONS as exc:
            last_failure = FetchFailure("transient",
                                        "{}: {}".format(type(exc).__name__,
                                                        str(exc)[:120]),
                                        attempt)
            LOG.warning("Transient download error for %s (%s)",
                        image.image_id, last_failure.reason)
            if attempt < FETCH_ATTEMPTS:
                await sleep(retries.backoff_seconds(attempt, rng))
            continue
        except Exception as exc:
            LOG.error("Download error for %s: %r", image.image_id, exc)
            return None, None, FetchFailure("unexpected",
                                            "{}: {}".format(
                                                type(exc).__name__,
                                                str(exc)[:120]), attempt)

        status = resp.status_code
        if status in retries.TRANSIENT_STATUSES:
            last_failure = FetchFailure("transient",
                                        "status {}".format(status), attempt)
            wait = (retries.retry_after_seconds(
                resp.headers.get("Retry-After"))
                    or retries.backoff_seconds(attempt, rng))
            if attempt < FETCH_ATTEMPTS:
                LOG.warning("Retryable %s for %s — waiting %.1fs", status,
                            image.image_id, wait)
                await sleep(wait)
            continue
        if status != 200:
            LOG.error("Permanent status %s for image %s", status,
                      image.image_id)
            return None, None, FetchFailure("permanent",
                                           "status {}".format(status), attempt)

        declared = resp.headers.get("Content-Length", "")
        if declared.isdigit() and int(declared) > limits.MAX_IMAGE_BYTES:
            LOG.error("Image %s declares %s bytes over the %d-byte cap",
                      image.image_id, declared, limits.MAX_IMAGE_BYTES)
            return None, None, FetchFailure("limit", "declared size",
                                            attempt)
        content = resp.content
        if len(content) > limits.MAX_IMAGE_BYTES:
            LOG.error("Image %s is %d bytes over the %d-byte cap",
                      image.image_id, len(content), limits.MAX_IMAGE_BYTES)
            return None, None, FetchFailure("limit", "actual size", attempt)
        if len(content) <= 1024:
            LOG.error("Image %s payload is only %d bytes — invalid content",
                      image.image_id, len(content))
            return None, None, FetchFailure("payload", "empty/tiny body",
                                            attempt)
        return content, resp.headers.get("Content-Type", ""), None
    LOG.error("Giving up on image %s after %d attempts", image.image_id,
              FETCH_ATTEMPTS)
    return None, None, (last_failure or
                        FetchFailure("transient", "no response",
                                     FETCH_ATTEMPTS))


async def _fetch_one(session, semaphore, image: ImageRef, directory, post):
    existing = find_existing(directory, image)
    if existing:
        LOG.info("Skip existing %s", existing.name)
        return {"file": existing.name, "id": image.image_id,
                "index": image.index, "bytes": existing.stat().st_size,
                "width": image.width, "height": image.height,
                "uri": image.uri, "skipped": True}
    content, content_type, _failure = await _fetch_bytes(
        session, semaphore, image, post.referer)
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
    images = _capped_images(post)
    semaphore = asyncio.Semaphore(workers)
    async with AsyncSession(impersonate="chrome") as session:
        results = await asyncio.gather(
            *(_fetch_one(session, semaphore, img, directory, post)
              for img in images))
    entries = [r for r in results if r]
    kept = _dedup(directory, entries)
    write_manifest(directory, post, entries, {
        "discovered": len(post.images),
        "attempted": len(images),
        "downloaded": sum(1 for e in entries if not e["skipped"]),
        "skipped_existing": sum(1 for e in entries if e["skipped"]),
        "duplicates_removed": len(entries) - len(kept),
        "failed": len(images) - len(entries),
    })
    return kept, len(post.images) - len(entries)


def _capped_images(post: Post):
    images = post.images[:limits.MAX_IMAGES_PER_POST]
    if len(images) < len(post.images):
        LOG.warning("%s: %d images over the per-post cap of %d — later "
                    "images skipped", post.slug, len(post.images),
                    limits.MAX_IMAGES_PER_POST)
    return images


def _run(coro):
    """asyncio.run() from inside a live loop would corrupt the caller's
    event loop; the async variants exist for that case."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    raise RuntimeError("downloader is synchronous inside an event loop — "
                       "await download_post_async()/collect_zip_items_async()")


async def download_post_async(post: Post, root, workers: int = 4):
    _check_workers(workers)
    return await _download_post(post, root, workers)


def download_post(post: Post, root, workers: int = 4):
    _check_workers(workers)
    return _run(_download_post(post, root, workers))


def _check_workers(workers: int) -> None:
    if not 1 <= workers <= limits.MAX_WORKERS:
        raise ValueError("workers must be between 1 and {} (got {})".format(
            limits.MAX_WORKERS, workers))


async def _collect_zip(post: Post, workers: int):
    images = _capped_images(post)
    semaphore = asyncio.Semaphore(workers)
    async with AsyncSession(impersonate="chrome") as session:
        results = await asyncio.gather(
            *(_fetch_bytes(session, semaphore, img, post.referer)
              for img in images))
    items = []
    total = 0
    slug = safe_slug(post)
    seen_names = set()
    for image, (content, content_type, _failure) in zip(images, results):
        if content is None:
            continue
        if total + len(content) > limits.MAX_TOTAL_BYTES:
            LOG.warning("%s: total byte cap %d reached — later images "
                        "dropped", post.slug, limits.MAX_TOTAL_BYTES)
            break
        total += len(content)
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


async def collect_zip_items_async(post: Post, workers: int = 4):
    _check_workers(workers)
    return await _collect_zip(post, workers)


def collect_zip_items(post: Post, workers: int = 4):
    """Fetch every image of a post into memory (for the web API)."""
    _check_workers(workers)
    return _run(_collect_zip(post, workers))
