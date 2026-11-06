"""Pydantic request/response contracts for the HTTP API (P2.5).

Keeping the schemas here gives the Python <-> TS contract surface a single
importable home; routes.py consumes them, app.py stays a pure factory.
"""

from pydantic import BaseModel, Field, field_validator

from ..core import limits
from ..core.models import Platform


class UrlsRequest(BaseModel):
    urls: list[str] = Field(min_length=1,
                             max_length=limits.MAX_URLS_PER_REQUEST)
    source: Platform | None = None

    @field_validator("urls")
    @classmethod
    def _urls_are_clean(cls, value):
        cleaned = []
        for item in value:
            item = item.strip()
            if not item or len(item) > 2048 or any(ord(c) < 32 for c in item):
                raise ValueError("each entry must be a printable URL "
                                 "(max 2048 chars)")
            cleaned.append(item)
        return cleaned
