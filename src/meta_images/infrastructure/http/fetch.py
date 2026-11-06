"""Single validated image-fetch boundary (retry policy applied).

Shared by the filesystem-download and archive use cases (P1.3): callers
get (content, content_type, failure) — never a silent (None, None).
"""

import asyncio
import logging

from meta_images import config
from meta_images.domain.models import ImageRef
from meta_images.infrastructure.http import retries
from meta_images.infrastructure.http.client import FETCH_ATTEMPTS
from meta_images.infrastructure.http.retries import FetchFailure

LOG = logging.getLogger("meta_images.http.fetch")


async def fetch_bytes(
    session,
    semaphore,
    image: ImageRef,
    referer: str,
    sleep=asyncio.sleep,
    rng=retries.random.random,
):
    """Fetch one image bytes, or (None, None, FetchFailure)."""
    last_failure = None
    for attempt in range(1, FETCH_ATTEMPTS + 1):
        try:
            async with semaphore:
                resp = await session.get(
                    image.uri,
                    timeout=config.TIMEOUT_SECONDS,
                    max_redirects=config.MAX_REDIRECTS,
                    headers={"Referer": referer},
                )
        except retries.TRANSIENT_EXCEPTIONS as exc:
            last_failure = FetchFailure(
                "transient", f"{type(exc).__name__}: {str(exc)[:120]}", attempt
            )
            LOG.warning("Transient download error for %s (%s)", image.image_id, last_failure.reason)
            if attempt < FETCH_ATTEMPTS:
                await sleep(retries.backoff_seconds(attempt, rng))
            continue
        except Exception as exc:
            LOG.error("Download error for %s: %r", image.image_id, exc)
            return (
                None,
                None,
                FetchFailure("unexpected", f"{type(exc).__name__}: {str(exc)[:120]}", attempt),
            )

        status = resp.status_code
        if status in retries.TRANSIENT_STATUSES:
            last_failure = FetchFailure("transient", f"status {status}", attempt)
            wait = retries.retry_after_seconds(
                resp.headers.get("Retry-After")
            ) or retries.backoff_seconds(attempt, rng)
            if attempt < FETCH_ATTEMPTS:
                LOG.warning("Retryable %s for %s — waiting %.1fs", status, image.image_id, wait)
                await sleep(wait)
            continue
        if status != 200:
            LOG.error("Permanent status %s for image %s", status, image.image_id)
            return None, None, FetchFailure("permanent", f"status {status}", attempt)

        declared = resp.headers.get("Content-Length", "")
        if declared.isdigit() and int(declared) > config.MAX_IMAGE_BYTES:
            LOG.error(
                "Image %s declares %s bytes over the %d-byte cap",
                image.image_id,
                declared,
                config.MAX_IMAGE_BYTES,
            )
            return None, None, FetchFailure("limit", "declared size", attempt)
        content = resp.content
        if len(content) > config.MAX_IMAGE_BYTES:
            LOG.error(
                "Image %s is %d bytes over the %d-byte cap",
                image.image_id,
                len(content),
                config.MAX_IMAGE_BYTES,
            )
            return None, None, FetchFailure("limit", "actual size", attempt)
        if len(content) <= 1024:
            LOG.error(
                "Image %s payload is only %d bytes — invalid content", image.image_id, len(content)
            )
            return None, None, FetchFailure("payload", "empty/tiny body", attempt)
        return content, resp.headers.get("Content-Type", ""), None
    LOG.error("Giving up on image %s after %d attempts", image.image_id, FETCH_ATTEMPTS)
    return None, None, (last_failure or FetchFailure("transient", "no response", FETCH_ATTEMPTS))
