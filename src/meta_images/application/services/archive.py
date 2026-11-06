"""Archive-creation use case: collect a post's images and build a batch ZIP."""

import asyncio
import json
import logging

from curl_cffi.requests import AsyncSession

from meta_images import config
from meta_images.application.dto import ArchiveResult
from meta_images.application.services.common import error_text, run_sync, unlink_quietly
from meta_images.application.services.downloading import capped_images, check_workers
from meta_images.domain.models import Post
from meta_images.infrastructure.archives import ZipArchive
from meta_images.infrastructure.extractors.registry import parse_post
from meta_images.infrastructure.http.fetch import fetch_bytes
from meta_images.infrastructure.storage import ext_for, filename_for, safe_slug

LOG = logging.getLogger("meta_images.services")


async def _collect_zip(post: Post, workers: int) -> list[tuple[str, bytes]]:
    images = capped_images(post)
    semaphore = asyncio.Semaphore(workers)
    async with AsyncSession(impersonate="chrome") as session:
        results = await asyncio.gather(
            *(fetch_bytes(session, semaphore, img, post.referer) for img in images)
        )
    items = []
    total = 0
    slug = safe_slug(post)
    seen_names = set()
    for image, (content, content_type, _failure) in zip(images, results, strict=True):
        if content is None:
            continue
        if total + len(content) > config.MAX_TOTAL_BYTES:
            LOG.warning(
                "%s: total byte cap %d reached — later images dropped",
                post.slug,
                config.MAX_TOTAL_BYTES,
            )
            break
        total += len(content)
        ext = ext_for(content_type, image.uri)
        base = filename_for(image, ext)
        name = f"{slug}/{base}"
        dup = 0
        while name in seen_names:  # never silently overwrite an entry
            dup += 1
            name = "{}/{}.dup{}.{}".format(slug, base.rsplit(".", 1)[0], dup, ext)
        seen_names.add(name)
        items.append((name, content))
    return items


async def collect_zip_items_async(post: Post, workers: int = 4) -> list[tuple[str, bytes]]:
    check_workers(workers)
    return await _collect_zip(post, workers)


def collect_zip_items(post: Post, workers: int = 4) -> list[tuple[str, bytes]]:
    """Fetch every image of a post into memory (for the web API)."""
    check_workers(workers)
    return run_sync(_collect_zip(post, workers))


def build_archive(urls: list[str], platform: str | None = None) -> ArchiveResult:
    """Stream a batch ZIP to a temp file — an in-memory buffer would grow
    with the whole batch. Caller owns cleanup of result.path."""
    arc = ZipArchive()
    errors, done = [], []
    images_added = 0
    aborted = None
    try:
        for url in dict.fromkeys(urls):  # dup URLs duplicate entries
            try:
                post = parse_post(url, platform=platform)
                items = collect_zip_items(post)
                if not items:
                    errors.append(f"{url}: no images")
                for name, content in items:
                    if arc.entries >= config.MAX_ZIP_ENTRIES:
                        aborted = f"archive entry cap ({config.MAX_ZIP_ENTRIES}) reached"
                        break
                    if images_added >= config.MAX_IMAGES_PER_BATCH:
                        aborted = f"batch image cap ({config.MAX_IMAGES_PER_BATCH}) reached"
                        break
                    if arc.total_bytes + len(content) > config.MAX_TOTAL_BYTES:
                        aborted = f"total byte cap ({config.MAX_TOTAL_BYTES}) reached"
                        break
                    arc.add(name, content)
                    images_added += 1
                if aborted:
                    break
                manifest = {k: v for k, v in post.to_dict().items() if k != "images"}
                arc.add(
                    safe_slug(post) + "/_metadata.json",
                    json.dumps(manifest, indent=2, ensure_ascii=False),
                )
                done.append((post.author, post.post_id, len(items)))
            except Exception as exc:
                LOG.warning("Zip failed for %s: %s", url, exc)
                errors.append(f"{url}: {error_text(exc)}")
    except Exception:
        arc.close()
        unlink_quietly(arc.path)
        raise
    arc.close()
    if aborted:
        LOG.warning("Zip aborted: %s", aborted)
        errors.append(aborted)
    return ArchiveResult(arc.path, arc.size(), errors, done)
