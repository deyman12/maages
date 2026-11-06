"""Application services shared by the CLI and HTTP interfaces (P2.3).

Use-case orchestration lives here: batch extraction and archive
creation. Routes handle HTTP parsing and response codes only; the CLI
already drives the same registry/downloader boundaries per URL.
"""

import contextlib
import json
import logging
import os
import tempfile
import zipfile
from dataclasses import dataclass, field

from .core import limits
from .core.registry import parse_post
from .downloader import collect_zip_items
from .storage import safe_slug

LOG = logging.getLogger("meta_images.services")


def error_text(exc: Exception) -> str:
    """Message safe for clients: our own ValueError texts are curated
    validation hints; anything else collapses to a generic line."""
    if isinstance(exc, ValueError):
        return str(exc)[:200]
    return "could not process this URL"


def parse_batch(urls: list[str],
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


@dataclass
class ArchiveResult:
    path: str
    size: int
    errors: list[str] = field(default_factory=list)
    done: list[tuple[str, str, int]] = field(default_factory=list)  # author,post,count


def build_archive(urls: list[str],
                  platform: str | None = None) -> ArchiveResult:
    """Stream a batch ZIP to a temp file — an in-memory buffer would grow
    with the whole batch. Caller owns cleanup of result.path."""
    fd, path = tempfile.mkstemp(prefix="maages_", suffix=".zip")
    os.close(fd)
    errors, done = [], []
    entries = images_added = total_bytes = 0
    aborted = None
    try:
        with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as zf:
            for url in dict.fromkeys(urls):  # dup URLs duplicate entries
                try:
                    post = parse_post(url, platform=platform)
                    items = collect_zip_items(post)
                    if not items:
                        errors.append(f"{url}: no images")
                    for name, content in items:
                        if entries >= limits.MAX_ZIP_ENTRIES:
                            aborted = f"archive entry cap ({limits.MAX_ZIP_ENTRIES}) reached"
                            break
                        if images_added >= limits.MAX_IMAGES_PER_BATCH:
                            aborted = f"batch image cap ({limits.MAX_IMAGES_PER_BATCH}) reached"
                            break
                        if total_bytes + len(content) > limits.MAX_TOTAL_BYTES:
                            aborted = f"total byte cap ({limits.MAX_TOTAL_BYTES}) reached"
                            break
                        zf.writestr(name, content)
                        entries += 1
                        images_added += 1
                        total_bytes += len(content)
                    if aborted:
                        break
                    manifest = {k: v for k, v in post.to_dict().items() if k != "images"}
                    zf.writestr(
                        safe_slug(post) + "/_metadata.json",
                        json.dumps(manifest, indent=2, ensure_ascii=False),
                    )
                    entries += 1
                    done.append((post.author, post.post_id, len(items)))
                except Exception as exc:
                    LOG.warning("Zip failed for %s: %s", url, exc)
                    errors.append(f"{url}: {error_text(exc)}")
    except Exception:
        unlink_quietly(path)
        raise
    if aborted:
        LOG.warning("Zip aborted: %s", aborted)
        errors.append(aborted)
    return ArchiveResult(path, os.path.getsize(path), errors, done)


def unlink_quietly(path: str | os.PathLike[str]) -> None:
    with contextlib.suppress(OSError):
        os.unlink(path)
