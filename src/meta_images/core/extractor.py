"""The extractor contract every platform adapter satisfies (P2.2).

Actual common surface of the four current parsers — nothing speculative:
 * PLATFORM — the supported platform identity,
 * parse(session, url) -> normalized Post.

Failure behavior (as implemented today, kept stable):
 * ValueError  — URL shape rejected by validation before any request,
 * RuntimeError — upstream could not be fetched or produced no post.
Adapters stay separate modules; the registry depends on this contract,
not on platform module internals.
"""

from typing import Protocol, runtime_checkable

from .models import Platform, Post


@runtime_checkable
class Extractor(Protocol):
    PLATFORM: Platform

    def parse(self, session: object, url: str) -> Post: ...
