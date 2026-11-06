"""The extractor contract every platform adapter satisfies (P2.2).

Actual common surface of the four current parsers — nothing speculative:
 * PLATFORM — the supported platform identity,
 * parse(session, url) -> normalized Post.

Failure behavior (as implemented today, kept stable):
 * ValidationError(ValueError) — URL shape rejected before any request,
 * ExtractionError(RuntimeError) — upstream could not be fetched or
   produced no post.
Adapters stay separate modules; the registry depends on this contract,
not on platform module internals.
"""

from typing import Protocol, runtime_checkable

from meta_images.domain.enums import Platform
from meta_images.domain.models import Post


@runtime_checkable
class Extractor(Protocol):
    PLATFORM: Platform

    def parse(self, session: object, url: str) -> Post: ...
