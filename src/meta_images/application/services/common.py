"""Shared helpers for the application services."""

import asyncio
import contextlib
import os
from collections.abc import Awaitable
from typing import TypeVar

T = TypeVar("T")


def error_text(exc: Exception) -> str:
    """Message safe for clients: our own ValueError texts are curated
    validation hints; anything else collapses to a generic line."""
    if isinstance(exc, ValueError):
        return str(exc)[:200]
    return "could not process this URL"


def unlink_quietly(path: str | os.PathLike[str]) -> None:
    with contextlib.suppress(OSError):
        os.unlink(path)


def run_sync(coro: Awaitable[T]) -> T:
    """asyncio.run() from inside a live loop would corrupt the caller's
    event loop; the async variants exist for that case."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    raise RuntimeError(
        "service is synchronous inside an event loop — "
        "await download_post_async()/collect_zip_items_async()"
    )
